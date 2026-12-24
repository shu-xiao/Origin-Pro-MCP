import math
import re
import time
from contextlib import contextmanager
from contextvars import ContextVar

from ..labtalk_safe import (
    labtalk_choice, labtalk_label, labtalk_name, labtalk_string, literal_percent,
    validate_text_escapes,
)
from ..origin_connection import (
    activate_window, execute_labtalk, get_lt_str, get_lt_var, get_origin, graph_names,
    set_lt_str, sheet_names,
)

# COM Column.Type designation codes (Origin 2020 type library)
_COM_COLTYPE_Y_ERROR = 2
_COM_COLTYPE_X = 3
_COM_COLTYPE_X_ERROR = 6


def _find_layer_com(o, safe_graph_name: str):
    """A FRESH Layer1 COM handle for a graph, via a fallback chain.

    1. ``FindGraphLayer("[name]Layer1")`` — the direct route.
    2. Walk the ``GraphPages`` collection for the page by name and take its
       first layer.

    Never caches — a stale handle is exactly what freezes graphs loaded from a
    project file. Returns the layer or None. The second path is LIVE-UNVERIFIED
    (defensive backstop for loaded pages that don't resolve through
    ``FindGraphLayer``)."""
    gl = o.FindGraphLayer(f"[{safe_graph_name}]Layer1")
    if gl is not None:
        return gl
    try:
        pages = o.GraphPages
        count = pages.Count
    except Exception:
        return None
    for i in range(count):
        try:
            page = pages.Item(i)
            if str(page.Name).casefold() != safe_graph_name.casefold():
                continue
            layers = page.Layers
            if layers.Count:
                return layers.Item(0)
        except Exception:
            continue
    return None


def acquire_graph_layer(graph_name: str, *, activate: bool = True):
    """THE single fresh-handle acquisition path for every graph-targeting op.

    Given a graph name it (1) activates the page (``win -a``), then (2) takes a
    FRESH Layer1 COM handle (never cached) through ``_find_layer_com``. The
    activation is what un-freezes graphs loaded from a ``.opju``: their layer
    reports zero DataPlots and silently no-ops ``layer.*`` / per-plot commands
    until the page is the active window, and only a handle taken AFTER
    activation sees the real plots. Raises ValueError (with the open-graph
    list) if the graph can't be resolved — never returns a dead handle a caller
    would silently no-op against.
    """
    safe_graph_name = labtalk_name(graph_name, "graph_name")
    o = get_origin()
    if activate:
        # Raises with the open-window list on a real Origin if the name is
        # unknown; a fresh handle is then taken against the now-active page.
        activate_window(safe_graph_name, "graph_name")
    gl = _find_layer_com(o, safe_graph_name)
    if gl is None:
        graphs = ", ".join(graph_names()) or "(none)"
        msg = (
            f"Could not acquire a graph layer for '{safe_graph_name}'. "
            f"Open graphs: {graphs}."
        )
        raise ValueError(msg)
    return gl


def _plot_names_from_layer(gl) -> list:
    out: list = []
    try:
        dp = gl.DataPlots
        count = dp.Count
    except Exception:
        return out
    for i in range(count):
        try:
            out.append(dp.Item(i).Name)
        except Exception:
            continue  # isolate a plot whose name can't be read
    return out


def get_plot_names(graph_name: str) -> list:
    """Names of the data plots on a graph's first layer, in plot order.

    Acquires the layer through ``acquire_graph_layer`` — the page is activated
    and a fresh handle taken FIRST. On a graph loaded from a ``.opju`` the
    DataPlots collection reports zero until its page is active, so enumerating
    without activating is exactly what returned an empty (frozen) plot list and
    made per-curve edits silently no-op.
    """
    gl = acquire_graph_layer(graph_name)
    return _plot_names_from_layer(gl)


def _com_book_sheet_names(o, book: str) -> list:
    """Isolated COM fallback for sheet names of one book — used only when the
    LabTalk enumeration yields nothing (test fakes / odd COM builds). Bounded to
    the matching book and isolates each item, so it cannot abort the caller."""
    names: list = []
    try:
        pages = o.WorksheetPages
        count = pages.Count
    except Exception:
        return names
    for i in range(count):
        try:
            page = pages.Item(i)
            if str(page.Name).casefold() != book.casefold():
                continue
            layers = page.Layers
            for j in range(layers.Count):
                try:
                    names.append(layers.Item(j).Name)
                except Exception:
                    continue
        except Exception:
            continue
    return names


# What the current tool call has already read from the source sheets, or None
# when nothing is kept. See read_sources_once.
_sources: ContextVar[dict | None] = ContextVar("origin_plot_sources", default=None)


@contextmanager
def read_sources_once():
    """Within this block, read the columns and data of each source sheet once.

    Finding the column behind a plot reads every column of its sheet over COM,
    about 2 s a time on a real Origin, and styling needs it several times per
    curve. Nested blocks share what the outermost one has read, and nothing is
    kept after it. Use it only where the sheets' columns and data do not change
    (long names may). Also works as a decorator."""
    if _sources.get() is not None:
        yield
        return
    token = _sources.set({})
    try:
        yield
    finally:
        _sources.reset(token)


def _read_once(key: tuple, read):
    """``read()``, or what it returned earlier in this read_sources_once block."""
    kept = _sources.get()
    if kept is None:
        return read()
    if key not in kept:
        kept[key] = read()
    return kept[key]


def _sheet_columns(o, target: str):
    """({short name: (index, column object)}, [X column indexes]) of a sheet, or
    None when the sheet can't be read. A corrupt column is left out."""
    ws = o.FindWorksheet(target)
    if ws is None:
        return None
    try:
        cols = ws.Columns
        ncols = cols.Count
    except Exception:
        return None
    by_name, x_cols = {}, []
    for k in range(ncols):
        try:
            col = cols.Item(k)
            name = col.Name
            ctype = col.Type
        except Exception:
            continue  # isolate a corrupt/unreadable column
        by_name[name] = (k, col)
        if ctype == _COM_COLTYPE_X:
            x_cols.append(k)
    return by_name, x_cols


def _plot_sheet(graph_name: str, number: int) -> str:
    """Sheet of the data behind plot ``number`` of the first layer, or ''.

    The plot's name does not say: ``Book1_B@2`` ends in an internal number, not
    the sheet's position, and a first sheet that was moved keeps names without
    one."""
    def read():
        set_lt_str("_opm_ps$", "")
        if not execute_labtalk(f"range -w _opm_pr = [{graph_name}]1!{number}; "
                               "_opm_ps$ = _opm_pr.getlayer()$;"):
            return ""
        match = re.fullmatch(r"\[[^\]]+\](.+)!", str(get_lt_str("_opm_ps$") or ""))
        return match.group(1).strip('"') if match else ""

    return _read_once(("plot sheet", graph_name, number), read)


def _find_source_column(o, book: str, short: str, sheet: str = ""):
    """Locate a plot's source column ``<book>_<short>`` WITHOUT the deep
    all-pages + page.Layers COM traversal that can crash Origin on heavy
    projects. With ``sheet`` (see ``_plot_sheet``) only that sheet is searched,
    else the first one that has the column. Uses the crash-safe shared ``sheet_names`` (LabTalk) + direct
    ``FindWorksheet``, isolating each column read.

    ``x_index`` is the X column the plot uses: the nearest one to the LEFT of
    the Y column (X1,Y1,X2,Y2 sheets), else the first one to its right.

    Returns (sheet_name, y_index, x_index, col_object) or None.
    """
    if sheet:
        names, short = [sheet], short.split("@")[0]
    else:
        names = _read_once(
            ("sheets", book), lambda: sheet_names(book) or _com_book_sheet_names(o, book))
    for sheet in names:
        target = f"[{book}]{sheet}"
        columns = _read_once(("columns", target), lambda: _sheet_columns(o, target))
        if columns is None or short not in columns[0]:
            continue
        by_name, x_cols = columns
        y_idx, col_obj = by_name[short]
        left = [k for k in x_cols if k < y_idx]
        x_idx = (left or x_cols[:1] or [None])[-1]
        return sheet, y_idx, x_idx, col_obj
    return None


def find_plot_column(plot_name: str, sheet: str = ""):
    """COM Column object backing a plot named '<book>_<col short name>'.

    Returns None when the plot name doesn't follow that pattern or no
    matching column exists.
    """
    parts = plot_name.rsplit("_", 1)
    if len(parts) != 2:
        return None
    book, short_name = parts
    found = _find_source_column(get_origin(), book, short_name, sheet)
    return found[3] if found is not None else None


def settle_new_plots(graph_name: str, expected_min_plots: int, timeout_s: float = 4.0) -> None:
    """Settle barrier for a freshly-plotted graph page.

    A graph page immediately after ``CreatePage``/``plotxy``/
    ``add_plot_to_graph`` can silently ignore or partially apply the FIRST
    styling/read/export command issued against it — no exception, just a
    no-op (probe-confirmed; distinct from the loaded-.opju freeze that
    ``require_data_plots`` guards). Polls ``get_plot_info`` until at least
    ``expected_min_plots`` plots enumerate (cheap/instant against fakes, so
    this never slows the WSL test suite), then adds a short fixed settle
    tail. The tail is SKIPPED when the plots were already there on the very
    first poll (the page was already settled) to keep the common case cheap.
    Call this once, right after building/rebuilding a page's plots, before
    the first styling command touches it.
    """
    import time

    start = time.monotonic()
    first = True
    while True:
        try:
            infos = get_plot_info(graph_name)
        except Exception:
            # Graph not resolvable at all — not a timing issue, so polling
            # longer won't help (this is what a freshly CreatePage'd page
            # unknown to a test double hits; a real graph always resolves).
            return
        if len(infos) >= expected_min_plots:
            if not first:
                time.sleep(0.3)
            return
        first = False
        if time.monotonic() - start >= timeout_s:
            return
        time.sleep(0.1)


def _read_bar_owners(graph_name: str) -> dict:
    """{error plot: its data plot} as noted by ``note_bar_owner``."""
    set_lt_str("_opm_bo$", "")
    if not execute_labtalk(f"win -a {graph_name}; _opm_bo$ = page.tree.opm.bars$;"):
        return {}
    pairs = (p.split("=") for p in str(get_lt_str("_opm_bo$") or "").split("|"))
    return {p[0]: p[1] for p in pairs if len(p) == 2}


def note_bar_owner(graph_name: str, err_plot: str, data_plot: str) -> bool:
    """Write into the graph which data plot the bars ``err_plot`` belong to.

    Origin lists bars attached later after all other plots, can't move them,
    and has no way to read whose bars they are. The note is saved with the
    project."""
    owners = {**_read_bar_owners(graph_name), err_plot: data_plot}
    text = "|".join(f"{err}={data}" for err, data in owners.items())
    return set_lt_str("_opm_bo$", text) and bool(execute_labtalk(
        f"win -a {graph_name}; page.tree.opm.bars$ = _opm_bo$;"))


@read_sources_once()
def get_plot_info(graph_name: str) -> list:
    """[{"name", "is_error", "sheet", "axis", "owner"}] for each plot in Layer1,
    in plot order.

    Error-bar plots appear in DataPlots like normal plots; they are
    recognized by their source column's Y- or X-Error designation. ``axis`` is
    "y" or "x" for them and ``owner`` the name of their data plot: the noted one
    (see ``note_bar_owner``), else the data plot before them, which is where
    create_graph/add_plot_to_graph with y_error_col put them.
    """
    infos = []
    for number, pname in enumerate(get_plot_names(graph_name), 1):
        sheet = _plot_sheet(graph_name, number)
        col = find_plot_column(pname, sheet)
        axis = {_COM_COLTYPE_Y_ERROR: "y", _COM_COLTYPE_X_ERROR: "x"}.get(
            col.Type if col is not None else None, "")
        infos.append({"name": pname, "is_error": bool(axis), "sheet": sheet,
                      "axis": axis, "owner": ""})
    if any(p["is_error"] for p in infos):
        noted = _read_bar_owners(graph_name)
        data_names, previous = {p["name"] for p in infos if not p["is_error"]}, ""
        for info in infos:
            if not info["is_error"]:
                previous = info["name"]
            elif noted.get(info["name"]) in data_names:
                info["owner"] = noted[info["name"]]
            else:
                info["owner"] = previous
    return infos


@read_sources_once()
def find_plot_name(graph_name: str, book: str, sheet: str, col: int) -> str:
    """Name of the last plot in Layer1 that shows this column, or ''."""
    name = ""
    for info in get_plot_info(graph_name):
        plot_book, _, short = info["name"].rpartition("_")
        if plot_book.casefold() != book.casefold():
            continue
        found = _find_source_column(get_origin(), plot_book, short, info.get("sheet", ""))
        if found and found[0].casefold() == sheet.casefold() and found[1] == col - 1:
            name = info["name"]
    return name


def require_data_plots(graph_name: str) -> tuple[list, list]:
    """(all plot infos, data-plot names) for a graph, RAISING if it has no
    editable data plots once its page has been activated.

    The anti-silent-no-op guard for per-curve edits: a multi-series graph
    loaded from a ``.opju`` can report zero DataPlots (and quietly ignore every
    style command) until its page is activated and a fresh handle taken — which
    ``get_plot_info`` now does. If plots are STILL zero we refuse instead of
    returning a fake success.
    """
    infos = get_plot_info(graph_name)
    data_names = [p["name"] for p in infos if not p["is_error"]]
    if not data_names:
        msg = (
            f"No editable data plots found on '{graph_name}' — its layer "
            f"reports zero plots even after activating the window. This graph "
            f"was most likely loaded from a project file (.opju) in a state "
            f"Origin will not expose over COM. Recreate it in-session "
            f"(create_graph / plotxy) or reopen the project fresh; refusing to "
            f"report success on an edit that would silently do nothing."
        )
        raise ValueError(msg)
    return infos, data_names


def graph_layer_execute(graph_name: str, script: str) -> bool:
    """Run a LabTalk script against a graph's Layer1 COM object.

    Routes through ``acquire_graph_layer`` so the page is activated and a
    FRESH layer handle is taken before every call — this is what unfreezes
    ``layer.*`` and per-plot commands on graphs loaded from a project file.
    """
    gl = acquire_graph_layer(graph_name)
    return gl.Execute(script)


def read_layer_value(graph_name: str, expr: str):
    """Read a numeric ``layer.*`` property back through a fresh layer handle.

    Returns a float, or None when the read-back is unavailable (so callers do
    not raise a false alarm). Used to confirm a mutation actually took effect.
    """
    var = "__mcp_rb"
    if not graph_layer_execute(graph_name, f"{var} = {expr};"):
        return None
    try:
        return float(get_lt_var(var))
    except Exception:
        return None


def verify_layer_value(graph_name: str, prop: str, expected: float, label: str) -> None:
    """Read ``prop`` back after setting it and raise if it did not change.

    Turns the loaded-graph silent no-op into a loud, actionable failure. A tiny
    relative+absolute tolerance absorbs float round-trip noise. If the property
    can't be read back at all, this is a no-op (preconditions still guard the
    freeze case)."""
    got = read_layer_value(graph_name, prop)
    if got is None:
        return
    tol = max(1e-6, abs(expected) * 1e-6)
    if abs(got - expected) > tol:
        msg = (
            f"{label} did not take effect on '{graph_name}' (set {expected}, "
            f"read back {got}). The layer ignored the change — the graph was "
            f"most likely loaded from a .opju in a state Origin freezes over "
            f"COM; recreate it in-session with create_graph / plotxy."
        )
        raise ValueError(msg)


# A legend line: \\l(n) draws the symbol of plot n, or of plot n in layer m as
# \\l(m.n). Error-bar plots have a number too, but no line.
_LEGEND_LINE_RE = re.compile(r"\s*\\l\((\d+(?:\.\d+)?)\)\s*(.*)", re.IGNORECASE)


def _legend_lines(graph_name: str) -> list:
    """[(plot number as text, text)] of the legend, [] if it can't be read.
    Leaves the first layer active: ``legend`` is the active layer's legend."""
    if not execute_labtalk(f"win -a {graph_name}; page.active = 1;"):
        return []
    set_lt_str("_opm_lg$", "")
    if not execute_labtalk("_opm_lg$ = legend.text$;"):
        return []
    lines = (get_lt_str("_opm_lg$") or "").splitlines()
    return [m.groups() for m in map(_LEGEND_LINE_RE.fullmatch, lines) if m]


def _legend_plot_name(names: list, number: str):
    """Name of the first-layer plot a legend line stands for, or None."""
    layer, _, index = number.rpartition(".")
    if layer not in ("", "1") or not 1 <= int(index) <= len(names):
        return None
    return names[int(index) - 1]


# Key prefix, before the plot number, for a legend line of a plot in another
# layer. No plot name starts with it.
_OTHER_LAYER = "@"


def read_legend_texts(graph_name: str) -> dict:
    """{plot name: legend text} for the texts that are not Origin's default,
    and {"@m.n": text} for each line that stands for a plot in another layer.

    Origin drops them when a plot is added or removed. Read them before that,
    then hand them to ``rebuild_legend``."""
    names = get_plot_names(graph_name)
    kept = {}
    for number, text in _legend_lines(graph_name):
        name = _legend_plot_name(names, number)
        if name is None:
            kept[_OTHER_LAYER + number] = text  # `legend -r` leaves it out
        elif text != f"%({number})":
            # "%(#" stands for the plot's own number, which can change.
            kept[name] = text.replace(f"%({number}", "%(#")
    return kept


@read_sources_once()
def rebuild_legend(
    graph_name: str, kept: dict | None = None, entries: list | None = None,
    bold: bool = False,
) -> bool:
    """Rebuild the legend and write its texts into the legend itself, so that
    the columns' Long Names stay as they are.

    Each line gets, in this order: its text from ``entries`` (one per data plot,
    the first layer first), its text from ``kept`` (see ``read_legend_texts``), or
    the column's Long Name, in bold if ``bold`` or if all kept texts are. The
    lines ``kept`` holds for other layers follow, so a graph with a right axis
    has one legend.
    Returns False when Origin did not take the texts."""
    safe_graph_name = labtalk_name(graph_name, "graph_name")
    kept, entries = kept or {}, list(entries or [])
    own = [t for key, t in kept.items() if not key.startswith(_OTHER_LAYER)]
    bold = bold or bool(own) and all(t.startswith("\\b(") for t in own)
    # With a right axis its layer may be active, and the rebuild would then
    # make a second legend there.
    execute_labtalk(f"win -a {safe_graph_name}; page.active = 1; legend -r;")
    if not (kept or entries or bold):
        return True
    time.sleep(0.3)
    infos = get_plot_info(safe_graph_name)
    names = [p["name"] for p in infos]
    sheets = {p["name"]: p.get("sheet", "") for p in infos}
    numbers = [number for number, _text in _legend_lines(safe_graph_name)] or [
        str(n) for n, p in enumerate(infos, 1) if not p["is_error"]]
    numbers += [key[1:] for key in kept
                if key.startswith(_OTHER_LAYER) and key[1:] not in numbers]
    lines = []
    for number in numbers:
        name = _legend_plot_name(names, number)
        if entries:
            text = literal_percent(entries.pop(0))
        elif name in kept:
            text = kept[name].replace("%(#", f"%({number}")
        elif kept.get(_OTHER_LAYER + number, f"%({number})") != f"%({number})":
            text = kept[_OTHER_LAYER + number]
        else:
            text = f"%({number})"
            col = find_plot_column(name, sheets.get(name, "")) if name else None
            # Older versions wrote the markup into the Long Name itself.
            if bold and not (col is not None and str(col.LongName).startswith("\\b(")):
                text = f"\\b({text})"
        lines.append(f"\\l({number}) {text}")
    if not lines:
        return False
    return (set_lt_str("_opm_lt$", "\r\n".join(lines))
            and bool(execute_labtalk("legend.text$ = _opm_lt$;")))


def set_legend_entries(graph_name: str, entries: list) -> None:
    """Set the legend texts of the data plots, in plot order. Error-bar plots
    are skipped so entries line up with data series."""
    for entry in entries:
        validate_text_escapes(entry, "legend entry")
        labtalk_string(entry, "legend entry")
    kept = read_legend_texts(labtalk_name(graph_name, "graph_name"))
    if not rebuild_legend(graph_name, kept, entries, bold=True):
        msg = (f"Origin did not accept the legend entries on {graph_name}. "
               "The legend shows the columns' Long Names instead.")
        raise ValueError(msg)


def _read_legend_geometry(graph_name: str):
    """Axes ranges + legend box size/center, or None when unavailable."""
    execute_labtalk(f"win -a {graph_name};")
    values = {}
    reads = {
        "x_from": "layer.x.from",
        "x_to": "layer.x.to",
        "y_from": "layer.y.from",
        "y_to": "layer.y.to",
        "dx": "legend.dx",
        "dy": "legend.dy",
        "cx": "legend.x",
        "cy": "legend.y",
    }
    for key, expr in reads.items():
        if not execute_labtalk(f"__mcp_{key} = {expr};"):
            return None  # no legend or no axes — nothing to position
        values[key] = get_lt_var(f"__mcp_{key}")
    return values


def _place_legend(graph_name: str, position: str) -> None:
    """Place the legend fully inside the frame at the given corner.

    legend.x/y are the box CENTER in data coordinates, so the box size
    (legend.dx/dy) is read back to keep the whole box inside the axes
    with a small padding — otherwise wide legends cover the tick labels.
    """
    pad = 0.03
    values = _read_legend_geometry(graph_name)
    if values is None:
        return
    x_range = values["x_to"] - values["x_from"]
    y_range = values["y_to"] - values["y_from"]
    if "left" in position:
        cx = values["x_from"] + pad * x_range + values["dx"] / 2
    else:
        cx = values["x_to"] - pad * x_range - values["dx"] / 2
    if "top" in position:
        cy = values["y_to"] - pad * y_range - values["dy"] / 2
    else:
        cy = values["y_from"] + pad * y_range + values["dy"] / 2
    execute_labtalk(f"legend.x = {cx}; legend.y = {cy};")


def keep_legend_in_frame(graph_name: str) -> None:
    """Place the legend anew if its box now reaches below the X axis, as it does
    when new lines are added at the bottom. One beside the plot stays; one above
    it gets a higher strip."""
    if _legend_is_above(graph_name):
        _place_legend_above(graph_name)
        return
    values = _read_legend_geometry(graph_name)
    if (values is not None and values["x_from"] <= values["cx"] <= values["x_to"]
            and values["cy"] - values["dy"] / 2 < values["y_from"]):
        place_legend_avoiding_data(graph_name)


def position_legend(graph_name: str, position: str) -> None:
    safe_graph_name = labtalk_name(graph_name, "graph_name")
    safe_position = labtalk_choice(
        position, {"top-left", "top-right", "bottom-left", "bottom-right"}, "position"
    )
    _place_legend(safe_graph_name, safe_position)



def _cell_number(value):
    """A worksheet cell as a float, or None if it is empty or not a number.
    Empty cells arrive as None or as Origin's missing-value markers (about
    -1.23e-300, or 1e100 and up)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or abs(number) >= 1e100 or 0 < abs(number) < 1e-290:
        return None
    return number


@read_sources_once()
def _collect_xy(graph_name: str):
    """(x, y) points of every non-error data plot, for legend placement.

    Returns two parallel lists. Points whose X is unknown are dropped.
    Best-effort: silently skips plots whose source columns can't be read.
    """
    o = get_origin()
    xs, ys = [], []
    for info in get_plot_info(graph_name):
        if info["is_error"]:
            continue
        parts = info["name"].rsplit("_", 1)
        if len(parts) != 2:
            continue
        book, short = parts
        found = _find_source_column(o, book, short, info.get("sheet", ""))
        if found is None:
            continue
        sheet_name, y_idx, x_idx, _col = found
        if y_idx is None:
            continue
        target = f"[{book}]{sheet_name}"
        data = _read_once(("data", target), lambda: o.GetWorksheet(target))
        if not isinstance(data, (list, tuple)):
            continue
        for row in data:
            y = _cell_number(row[y_idx]) if y_idx < len(row) else None
            if y is None:
                continue
            x = None
            if x_idx is not None:
                x = _cell_number(row[x_idx]) if x_idx < len(row) else None
                if x is None:
                    continue  # Origin does not draw a point without its X
            xs.append(x)
            ys.append(y)
    return xs, ys


def _plot_has_symbols(plot_name: str) -> bool:
    """True when a plot renders symbols (scatter, line+symbol, area).

    Read via `get -k`: symbol plots report >= 1, column/bar/line report 0.
    Symbol commands (-k/-z) must never reach bar-type plots — they
    corrupt the bars' pattern (observed on Origin 2020).
    """
    if not execute_labtalk(f"__mcpk = 0; get {plot_name} -k __mcpk;"):
        return False
    return get_lt_var("__mcpk") >= 1


_COLUMN_PLOT = 203


def column_plots(graph_name: str, infos: list | None = None) -> list:
    """Names of the data plots if all of them are (vertical) columns, else []."""
    if infos is None:
        infos = get_plot_info(graph_name)
    names = [p["name"] for p in infos if not p["is_error"]]
    for name in names:
        if not execute_labtalk(f"__mcppt = 0; get {name} -pt __mcppt;"):
            return []
        if get_lt_var("__mcppt") != _COLUMN_PLOT:
            return []
    return names


@contextmanager
def ungrouped_columns(graph_name: str, infos: list | None = None):
    """Ungroup column series for the block, then put them side by side again.
    Yields True if there are several. Origin draws ungrouped ones on top of each
    other, and while they are grouped it ignores colours. After grouping only the
    first series keeps its own; Origin picks the others."""
    if infos is None:
        infos = get_plot_info(graph_name)
    several = len(column_plots(graph_name, infos)) > 1
    if several:
        # Grouping lists the error bars after all columns, so the order no longer
        # tells whose they are.
        noted = _read_bar_owners(graph_name)
        for info in infos:
            if info["is_error"] and info["owner"] and noted.get(info["name"]) != info["owner"]:
                note_bar_owner(graph_name, info["name"], info["owner"])
        execute_labtalk(f"win -a {graph_name}; layer -gu;")
    try:
        yield several
    finally:
        if several:
            execute_labtalk(f"win -a {graph_name}; layer -g;")


def column_range(values: list, axis: str) -> tuple:
    """(lo, hi) of a linear axis that shows columns whole: half a step beyond the
    first and last X, and Y from 0."""
    lo, hi = min(values), max(values)
    if axis == "x":
        xs = sorted(set(values))
        half = min((b - a for a, b in zip(xs, xs[1:])), default=1.0) / 2
        return lo - half, hi + half
    lo, hi = min(lo, 0.0), max(hi, 0.0)
    if lo == hi:
        return lo, hi
    padded = pad_range(lo, hi, _EDGE_MARGIN, False)
    return (padded[0] if lo < 0 else 0.0), (padded[1] if hi > 0 else 0.0)


# Share of the axis length left free beyond the first and last symbol.
_EDGE_MARGIN = 0.04


@read_sources_once()
def _error_bars(graph_name: str, axis: str = "y") -> list:
    """(x or None, low, high) of every Y error bar, or (y, low, high) of every
    X error bar. Best-effort, like ``_collect_xy``."""
    o = get_origin()
    bars, sources = [], {}
    infos = get_plot_info(graph_name)
    for info in sorted(infos, key=lambda p: p["is_error"]):  # data plots first
        book, _, short = info["name"].rpartition("_")
        found = (_find_source_column(o, book, short, info.get("sheet", ""))
                 if book else None)
        source = (f"[{book}]{found[0]}", found[1], found[2]) if found else None
        if not info["is_error"]:
            sources[info["name"]] = source
            continue
        if info.get("axis", "y") != axis:
            continue
        y_source = sources.get(info.get("owner"))
        if source is None or y_source is None or source[0] != y_source[0]:
            continue
        target, err_idx = source[:2]
        _target, y_idx, x_idx = y_source
        data = _read_once(("data", target), lambda: o.GetWorksheet(target))
        if not isinstance(data, (list, tuple)):
            continue
        for row in data:
            if max(err_idx, y_idx) >= len(row):
                continue
            y, err = _cell_number(row[y_idx]), _cell_number(row[err_idx])
            x = None
            if x_idx is not None and x_idx < len(row):
                x = _cell_number(row[x_idx])
            across, along = (x, y) if axis == "y" else (y, x)
            if along is not None and err is not None:
                bars.append((across, along - abs(err), along + abs(err)))
    return bars


def error_bar_ends(graph_name: str, axis: str = "y") -> list:
    """Values at both ends of every error bar along ``axis``."""
    return [end for _at, low, high in _error_bars(graph_name, axis) for end in (low, high)]


def edge_margin(graph_name: str) -> float:
    """Share of the axis to leave free at each end: 0 for lines alone, which
    may touch the frame, else enough for a symbol."""
    infos = get_plot_info(graph_name)
    if any(p["is_error"] for p in infos) or any(
            _plot_has_symbols(p["name"]) for p in infos):
        return _EDGE_MARGIN
    return 0.0


def pad_range(lo: float, hi: float, margin: float, is_log: bool) -> tuple:
    """(lo, hi) widened at both ends by ``margin`` of the axis length."""
    if not margin:
        return lo, hi
    if is_log:
        factor = (hi / lo) ** margin
        return lo / factor, hi * factor
    pad = (hi - lo) * margin
    # Without the rounding 1.2 - 0.04 * 3 reads 1.0799999999999998 in Origin.
    digits = 3 - math.floor(math.log10(abs(pad)))
    return round(lo - pad, digits), round(hi + pad, digits)


def _corner_rect(values: dict, corner: str, pad: float = 0.03):
    """Data-coordinate rectangle the legend box occupies at a corner."""
    x_range = values["x_to"] - values["x_from"]
    y_range = values["y_to"] - values["y_from"]
    box_w = pad * x_range + values["dx"]
    box_h = pad * y_range + values["dy"]
    if "left" in corner:
        rx0, rx1 = values["x_from"], values["x_from"] + box_w
    else:
        rx0, rx1 = values["x_to"] - box_w, values["x_to"]
    if "top" in corner:
        ry0, ry1 = values["y_to"] - box_h, values["y_to"]
    else:
        ry0, ry1 = values["y_from"], values["y_from"] + box_h
    return rx0, rx1, ry0, ry1


def choose_legend_corner_overlap(
    graph_name: str, preferred: str | None = None
) -> tuple[str, int]:
    """(emptiest corner, how many data points its legend box still covers).

    An overlap count of 0 means that corner is clean. When geometry or data
    can't be read, returns (fallback, 0) — i.e. assume clear, preserving the
    old corner-placement behavior.
    """
    fallback = preferred or "top-right"
    values = _read_legend_geometry(graph_name)
    if values is None:
        return fallback, 0
    xs, ys = _collect_xy(graph_name)
    points = [(x, y) for x, y in zip(xs, ys) if x is not None]
    if not points:
        return fallback, 0
    bars, x_bars = _error_bars(graph_name), _error_bars(graph_name, "x")
    corners = ["top-right", "top-left", "bottom-right", "bottom-left"]
    counts = {}
    for corner in corners:
        rx0, rx1, ry0, ry1 = _corner_rect(values, corner)
        counts[corner] = sum(
            1 for x, y in points if rx0 <= x <= rx1 and ry0 <= y <= ry1
        ) + sum(
            1 for x, low, high in bars
            if x is not None and rx0 <= x <= rx1 and low <= ry1 and high >= ry0
        ) + sum(
            1 for y, low, high in x_bars
            if y is not None and ry0 <= y <= ry1 and low <= rx1 and high >= rx0
        )
    fewest = min(counts.values())
    order = ([preferred] if preferred else []) + corners
    for corner in order:
        if counts.get(corner) == fewest:
            return corner, fewest
    return fallback, fewest


def choose_legend_corner(graph_name: str, preferred: str | None = None) -> str:
    """Pick the corner whose legend box overlaps the fewest data points."""
    return choose_legend_corner_overlap(graph_name, preferred)[0]


def _read_page_layout(graph_name: str):
    """Page size + plot-box geometry + legend size, or None when unavailable.

    `page.width/height` and `legend.left/top/width/height` are in page units;
    `layer.left/top/width/height` are in % of the page (layer.unit == 1).
    """
    execute_labtalk(f"win -a {graph_name};")
    reads = {
        "page_w": "page.width",
        "page_h": "page.height",
        "layer_left": "layer.left",
        "layer_top": "layer.top",
        "layer_w": "layer.width",
        "layer_h": "layer.height",
        "legend_w": "legend.width",
        "legend_h": "legend.height",
        "legend_top": "legend.top",
    }
    vals = {}
    for key, expr in reads.items():
        if not execute_labtalk(f"__mcp_{key} = {expr};"):
            return None
        vals[key] = get_lt_var(f"__mcp_{key}")
    if vals["page_w"] <= 0 or vals["layer_w"] <= 0:
        return None
    return vals


def set_graph_title(graph_name: str, title: str) -> None:
    """Write ``title`` centred just above the active layer of ``graph_name``.

    ``label -n title -s "..."`` made the option part of the text, and
    ``title.x``/``title.y`` are axis values, so the title often landed off the
    page. The text is set like an axis label, and the place in page units."""
    # After create_graph the data workbook is still active; without this the
    # title would be written into it.
    activate_window(graph_name, "graph_name")
    # The placeholder (re)creates the object, so a second title replaces the first.
    if not (execute_labtalk("label -n title T;")
            and execute_labtalk(f"title.text$ = {labtalk_label(title, 'title')};")):
        msg = "Could not set the graph title."
        raise ValueError(msg)
    execute_labtalk("title.attach = 1;")  # 1 = page: stays put when the axes change
    place = (
        "title.left = (layer.left + layer.width / 2) / 100 * page.width - title.width / 2; "
        "title.top = layer.top / 100 * page.height - title.height - page.height / 100;"
    )
    # Twice: Origin can clamp the first move (see _place_legend_outside).
    if not (execute_labtalk(place) and execute_labtalk(place)):
        msg = "The graph title was set, but could not be placed above the plot."
        raise ValueError(msg)
    if _legend_is_above(graph_name):  # make room for both
        _place_legend_above(graph_name)


_OUTSIDE_RIGHT_EDGE_PCT = 66.0  # plot-box right edge after shrinking, % of page
_RIGHT_AXIS_ROOM_PCT = 14.0  # tick labels + title, when the title can't be read


def remove_layer_legend(graph_name: str, layer: int) -> None:
    """Remove the legend Origin makes for the curves of an added layer."""
    execute_labtalk(f"win -a {graph_name}; page.active = {layer};")
    execute_labtalk("label -r legend;")
    set_lt_str("_opm_lg$", "")
    # Without a legend Origin takes the property's name for its text.
    if execute_labtalk("_opm_lg$ = legend.text$;") and get_lt_str(
            "_opm_lg$") not in ("", "legend.text$"):
        execute_labtalk("legend.show = 0;")
    execute_labtalk("page.active = 1;")


def _read_numbers(reads: dict):
    """{key: value} of LabTalk expressions, or None if one can't be read."""
    vals = {}
    for key, expr in reads.items():
        if not execute_labtalk(f"__mcp_{key} = {expr};"):
            return None
        vals[key] = get_lt_var(f"__mcp_{key}")
    return vals


def _right_axis_room(page_w: float, layer_left: float, layer_w: float) -> float:
    """Page units that the tick labels and title of a right Y axis take up
    beside the plot; 0 without one. Leaves the first layer active."""
    pages = _read_numbers({"nlayers": "page.nlayers"})
    room = 0.0
    for layer in range(2, int(pages["nlayers"]) + 1 if pages else 2):
        execute_labtalk(f"page.active = {layer};")
        box = _read_numbers(
            {"l2_unit": "layer.unit", "l2_left": "layer.left", "l2_w": "layer.width"})
        # A right axis lies on the same box as the first layer; a panel does not.
        # Unit 7 is % of the linked layer, 1 is % of the page.
        same = (0.0, 100.0) if box and box["l2_unit"] == 7 else (layer_left, layer_w)
        if box is None or abs(box["l2_left"] - same[0]) > 1 or abs(box["l2_w"] - same[1]) > 1:
            continue
        title = _read_numbers({"yr_left": "yr.left", "yr_w": "yr.width"})
        plot_right = (layer_left + layer_w) / 100.0 * page_w
        needed = _RIGHT_AXIS_ROOM_PCT / 100.0 * page_w
        if title is not None and title["yr_left"] > plot_right:
            needed = title["yr_left"] + title["yr_w"] - plot_right
        room = max(room, needed)
    execute_labtalk("page.active = 1;")
    return room


def _place_legend_outside(graph_name: str) -> bool:
    """Shrink the plot and park the legend in the freed strip to the RIGHT.

    Used when no inside corner is clear. The plot box is shrunk to a fixed
    right edge (so repeated calls converge to the same layout — idempotent),
    then the legend is moved just past that edge and vertically centered.
    `legend.attach = 1` plus setting `legend.left` TWICE is required: Origin
    clamps the first assignment back inside the frame, and only the second
    escapes it (confirmed against Origin 2020). Returns True on success, False
    if geometry is unavailable or there isn't room (caller falls back to a
    corner).
    """
    vals = _read_page_layout(graph_name)
    if vals is None:
        return False
    page_w, page_h = vals["page_w"], vals["page_h"]
    legend_w, legend_h = vals["legend_w"], vals["legend_h"]
    axis_room = _right_axis_room(page_w, vals["layer_left"], vals["layer_w"])
    # The legend goes beyond a right axis. A wide one makes the plot narrower.
    edge_pct = min(_OUTSIDE_RIGHT_EDGE_PCT,
                   97.0 - (axis_room + legend_w) / page_w * 100.0)
    new_w = edge_pct - vals["layer_left"]
    if new_w < 35.0:  # too cramped to free a usable strip
        return False
    execute_labtalk(f"win -a {graph_name}; layer.width = {new_w};")
    plot_right = edge_pct / 100.0 * page_w
    left = plot_right + axis_room + 0.02 * page_w
    left = min(left, page_w - legend_w - 0.01 * page_w)  # keep on the page
    top = (vals["layer_top"] + vals["layer_h"] / 2.0) / 100.0 * page_h - legend_h / 2.0
    # First left-set clamps inside the frame; the second escapes it.
    execute_labtalk(f"legend.attach = 1; legend.left = {left};")
    execute_labtalk(f"legend.left = {left}; legend.top = {top};")
    return True


def _legend_is_above(graph_name: str) -> bool:
    """True when the legend's top edge is above the plot frame."""
    vals = _read_page_layout(graph_name)
    return vals is not None and vals["legend_h"] > 0 and (
        vals["legend_top"] < (vals["layer_top"] - 1.0) / 100.0 * vals["page_h"])


def _place_legend_above(graph_name: str) -> bool:
    """Lower the top of the plot and put the legend in the freed strip above it,
    under the graph title if there is one.

    For a legend too wide for the strip on the right. The bottom of the plot
    stays where it is, so repeated calls give the same layout. Returns False if
    the legend does not fit there either."""
    vals = _read_page_layout(graph_name)
    if vals is None:
        return False
    page_w, page_h = vals["page_w"], vals["page_h"]
    legend_w, legend_h = vals["legend_w"], vals["legend_h"]
    if page_h <= 0:
        return False
    # Else a graph without a title gives the value of the graph read before.
    execute_labtalk("__mcp_title_h = 0; __mcp_title_top = 0;")
    title = _read_numbers({"title_top": "title.top", "title_h": "title.height"})
    # Without a title Origin fails or gives 0 or its missing value (-1.23e-300).
    title_h = title["title_h"] if title and title["title_h"] > 1 else 0.0
    if title_h and title["title_top"] >= vals["layer_top"] / 100.0 * page_h:
        title_h = 0.0  # placed somewhere else on purpose
    title_room = title_h / page_h * 100.0 + 1.0 if title_h else 0.0
    top_pct = max(vals["layer_top"], legend_h / page_h * 100.0 + title_room + 4.0)
    new_h = vals["layer_top"] + vals["layer_h"] - top_pct
    if new_h < 35.0 or legend_w > 0.98 * page_w:
        return False
    execute_labtalk(f"win -a {graph_name}; layer.top = {top_pct}; layer.height = {new_h};")
    left = (vals["layer_left"] + vals["layer_w"] / 2.0) / 100.0 * page_w - legend_w / 2.0
    left = max(0.01 * page_w, min(left, 0.99 * page_w - legend_w))
    top = (top_pct - 2.0) / 100.0 * page_h - legend_h
    # The first assignment clamps inside the frame; the second escapes it.
    execute_labtalk(f"legend.attach = 1; legend.left = {left}; legend.top = {top};")
    execute_labtalk(f"legend.left = {left}; legend.top = {top};")
    if title_h:
        title_top = top - title_h - 0.01 * page_h
        execute_labtalk(f"title.top = {title_top};")
        execute_labtalk(f"title.top = {title_top};")
    return True


def place_legend_avoiding_data(graph_name: str, preferred: str | None = None) -> str:
    """Place the legend so it never covers data.

    Prefers the emptiest inside corner; when every corner still overlaps data,
    falls back to placing the legend OUTSIDE the frame on the right (shrinking
    the plot to make room), or above it when the legend is too wide for that.
    Returns the placement used ("top-right", …, "outside-right" or "outside-top").
    """
    safe_graph_name = labtalk_name(graph_name, "graph_name")
    corner, overlap = choose_legend_corner_overlap(safe_graph_name, preferred)
    if overlap > 0 and _place_legend_outside(safe_graph_name):
        return "outside-right"
    if overlap > 0 and _place_legend_above(safe_graph_name):
        return "outside-top"
    _place_legend(safe_graph_name, corner)
    return corner
