"""Unit tests for tool-level guards using a fake Origin COM object.

These run anywhere (no Windows/pywin32/Origin needed) and lock in the
fail-loudly behavior: tools must raise friendly errors instead of
returning success messages when Origin reports failure.
"""
import json

import pytest

from origin_pro_mcp import origin_connection

from conftest import FakeColumn, FakeSheet, FakeBook, FakeGraph


def test_activate_window_raises_with_open_windows(fake_origin):
    fake_origin.execute_results["win -a Nope"] = False
    with pytest.raises(ValueError, match="Open workbooks: Book1"):
        origin_connection.activate_window("Nope")


def test_load_project_missing_file_never_reaches_origin(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project

    with pytest.raises(ValueError, match="not found"):
        load_project(str(tmp_path / "missing.opju"))
    # Load must not be called: a failed Load can clear the open project
    assert fake_origin.load_result is True


def test_save_project_reports_origin_failure(fake_origin):
    from origin_pro_mcp.tools.project import save_project

    fake_origin.save_result = False
    with pytest.raises(ValueError, match="no file location"):
        save_project()


def test_save_project_rejects_wrong_extension(fake_origin):
    from origin_pro_mcp.tools.project import save_project

    with pytest.raises(ValueError, match=".opj"):
        save_project("C:\\data\\project.png")


def test_windows_path_converts_wsl_style():
    from origin_pro_mcp.labtalk_safe import windows_path

    assert windows_path("/mnt/c/Users/me/fig.png", "p") == "C:\\Users\\me\\fig.png"
    assert windows_path("C:\\Users\\me\\fig.png", "p") == "C:\\Users\\me\\fig.png"


def test_windows_path_rejects_bare_posix_on_windows(monkeypatch):
    # On the real (Windows) daemon a bare POSIX path resolves against the
    # current drive (C:\tmp\...) and would report success at a path the
    # WSL-side agent can never see. It must be rejected upfront there
    # (when no WSL distro is known to auto-map to \\wsl.localhost).
    import sys

    from origin_pro_mcp.labtalk_safe import windows_path

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("ORIGIN_PRO_MCP_WSL_DISTRO", raising=False)
    monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
    with pytest.raises(ValueError, match="Windows process"):
        windows_path("/tmp/fig.png", "p")
    # /mnt/<drive>/ paths keep translating fine on Windows too.
    assert windows_path("/mnt/d/out/fig.png", "p") == "D:\\out\\fig.png"


def test_windows_path_translates_bare_posix_to_wsl_localhost_unc(monkeypatch):
    """Issue #13 (P7 confirmed live: Origin's expGraph CAN write to
    \\\\wsl.localhost\\<distro>\\... and the file genuinely lands on the WSL
    side): a bare POSIX path is translated to that UNC form when a distro
    name is known, instead of being rejected."""
    from origin_pro_mcp.labtalk_safe import windows_path

    import sys

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("ORIGIN_PRO_MCP_WSL_DISTRO", "Ubuntu")
    assert windows_path("/tmp/fig.png", "p") == "\\\\wsl.localhost\\Ubuntu\\tmp\\fig.png"


def test_windows_path_falls_back_to_inherited_wsl_distro_name(monkeypatch):
    """When ORIGIN_PRO_MCP_WSL_DISTRO is not set, fall back to WSL_DISTRO_NAME
    if the daemon happened to inherit it."""
    import sys

    from origin_pro_mcp.labtalk_safe import windows_path

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("ORIGIN_PRO_MCP_WSL_DISTRO", raising=False)
    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu")
    assert windows_path("/home/me/fig.png", "p") == "\\\\wsl.localhost\\Ubuntu\\home\\me\\fig.png"


def test_windows_path_explicit_distro_var_overrides_inherited(monkeypatch):
    import sys

    from origin_pro_mcp.labtalk_safe import windows_path

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("ORIGIN_PRO_MCP_WSL_DISTRO", "MyDistro")
    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu")
    assert windows_path("/tmp/fig.png", "p") == "\\\\wsl.localhost\\MyDistro\\tmp\\fig.png"


def test_windows_path_rejection_hint_mentions_distro_env(monkeypatch):
    import sys

    from origin_pro_mcp.labtalk_safe import windows_path

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("ORIGIN_PRO_MCP_WSL_DISTRO", raising=False)
    monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
    with pytest.raises(ValueError, match="ORIGIN_PRO_MCP_WSL_DISTRO"):
        windows_path("/tmp/fig.png", "p")


def test_get_worksheet_data_handles_hresult_return(fake_origin):
    from origin_pro_mcp.tools.worksheet import get_worksheet_data

    with pytest.raises(ValueError, match="not found") as exc_info:
        get_worksheet_data("NoBook", "NoSheet")
    assert "Book1" in str(exc_info.value)


def test_set_worksheet_data_rejects_bad_json(fake_origin):
    from origin_pro_mcp.tools.worksheet import set_worksheet_data

    with pytest.raises(ValueError, match="JSON array of arrays"):
        set_worksheet_data("Book1", "Sheet1", "not json")


def test_set_worksheet_data_rejects_non_numeric(fake_origin):
    from origin_pro_mcp.tools.worksheet import set_worksheet_data

    with pytest.raises(ValueError, match="non-numeric"):
        set_worksheet_data("Book1", "Sheet1", '[["a","b"]]')


def test_set_worksheet_data_accepts_flat_array(fake_origin):
    from origin_pro_mcp.tools.worksheet import set_worksheet_data

    msg = set_worksheet_data("Book1", "Sheet1", "[1,2,3]")
    assert "1 columns x 3 rows" in msg


def test_set_worksheet_data_unknown_book_lists_open_ones(fake_origin):
    from origin_pro_mcp.tools.worksheet import set_worksheet_data

    with pytest.raises(ValueError, match="Open workbooks: Book1"):
        set_worksheet_data("Ghost", "Sheet1", "[[1,2]]")


def test_list_worksheets_returns_books_sheets_graphs(fake_origin):
    from origin_pro_mcp.tools.worksheet import list_worksheets

    result = json.loads(list_worksheets())
    assert result["workbooks"] == [{"name": "Book1", "sheets": ["Sheet1"]}]
    assert result["graphs"] == ["Graph1"]
    assert result["matrices"] == []


def test_create_graph_unknown_worksheet(fake_origin):
    from origin_pro_mcp.tools.graph import create_graph

    with pytest.raises(ValueError, match="Worksheet \\[Ghost\\]Sheet1 not found"):
        create_graph("Fig1", "Ghost", "Sheet1", 1, 2)


def test_create_graph_cleans_up_when_plot_fails(fake_origin):
    from origin_pro_mcp.tools.graph import create_graph

    fake_origin.execute_results["plotxy"] = False
    with pytest.raises(ValueError, match="Could not plot"):
        create_graph("Fig1", "Book1", "Sheet1", 1, 2)
    assert any(s.startswith("win -cd Fig1") for s in fake_origin.executed)


def test_add_plot_unknown_graph_lists_open_graphs(fake_origin):
    from origin_pro_mcp.tools.graph import add_plot_to_graph

    with pytest.raises(ValueError, match="Open graphs: Graph1"):
        add_plot_to_graph("Ghost", "Book1", "Sheet1", 1, 2)


def test_import_csv_missing_file(fake_origin, tmp_path):
    from origin_pro_mcp.tools.worksheet import import_data

    with pytest.raises(ValueError, match="File not found"):
        import_data(str(tmp_path / "missing.csv"))


def test_export_graph_unknown_graph(fake_origin, tmp_path):
    from origin_pro_mcp.tools.graph import export_graph

    with pytest.raises(ValueError, match="Open graphs: Graph1"):
        export_graph("Ghost", str(tmp_path / "fig.png"))


def test_export_all_graphs_empty_project(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import export_all_graphs

    fake_origin.graphs = []
    assert "No graphs" in export_all_graphs(str(tmp_path))


def test_curve_fit_unknown_function_lists_options(fake_origin):
    from origin_pro_mcp.tools.fitting import curve_fit

    with pytest.raises(ValueError, match="function must be one of"):
        curve_fit("Book1", "Sheet1", 1, 2, function="quadratic")


def test_curve_fit_nlbegin_failure_is_reported(fake_origin):
    from origin_pro_mcp.tools.fitting import curve_fit

    fake_origin.execute_results["nlbegin"] = False
    with pytest.raises(ValueError, match="Could not start the 'gauss' fit"):
        curve_fit("Book1", "Sheet1", 1, 2, function="gauss")
    assert any(s.startswith("nlend") for s in fake_origin.executed)


def test_curve_fit_plot_on_unknown_graph(fake_origin):
    from origin_pro_mcp.tools.fitting import curve_fit

    with pytest.raises(ValueError, match="Open graphs: Graph1"):
        curve_fit("Book1", "Sheet1", 1, 2, function="gauss", plot_on_graph="Ghost")


def _book_with_error_column():
    sheet = FakeSheet(
        "Sheet1",
        columns=[
            FakeColumn("A", col_type=3),  # X
            FakeColumn("B", col_type=0),  # Y data
            FakeColumn("C", col_type=2),  # Y error
        ],
    )
    return FakeBook("Book1", sheets=[sheet])


def test_get_plot_info_classifies_error_plots(fake_origin):
    from origin_pro_mcp.tools.style_helpers import get_plot_info

    fake_origin.books = [_book_with_error_column()]
    fake_origin.graphs = [FakeGraph("Graph1", plot_names=["Book1_B", "Book1_C"])]

    infos = get_plot_info("Graph1")
    assert infos == [
        {"name": "Book1_B", "is_error": False, "sheet": "", "axis": "", "owner": ""},
        {"name": "Book1_C", "is_error": True, "sheet": "", "axis": "y", "owner": "Book1_B"},
    ]


def test_set_legend_entries_skips_error_plots(fake_origin):
    from origin_pro_mcp.tools.style_helpers import set_legend_entries

    book = _book_with_error_column()
    fake_origin.books = [book]
    fake_origin.graphs = [FakeGraph("Graph1", plot_names=["Book1_B", "Book1_C"])]

    set_legend_entries("Graph1", ["Pristine"])
    columns = book.sheets[0].columns
    assert fake_origin.legend_text == "\\l(1) Pristine"
    assert [c.LongName for c in columns[1:]] == ["", ""]


def test_position_legend_keeps_box_inside_frame(fake_origin):
    from origin_pro_mcp.tools.style_helpers import position_legend

    fake_origin.lt_vars = {
        "__mcp_x_from": 0.0,
        "__mcp_x_to": 10.0,
        "__mcp_y_from": 0.0,
        "__mcp_y_to": 2.0,
        "__mcp_dx": 4.0,
        "__mcp_dy": 0.5,
    }
    position_legend("Graph1", "top-left")
    # center = from + 3% padding + half the box size, so the box edge
    # never covers the axis or tick labels
    assert "legend.x = 2.3; legend.y = 1.69;" in fake_origin.executed


def test_apply_publication_style_rejects_bad_legend_position(fake_origin):
    from origin_pro_mcp.tools.style import apply_publication_style

    # Invalid legend_position must fail fast, before any styling commands
    # mutate the graph.
    with pytest.raises(ValueError, match="legend_position"):
        apply_publication_style("Graph1", legend_position="center")
    assert not any(s.startswith("xb.text$") for s in fake_origin.executed)


def test_create_graph_contour_requires_z_col(fake_origin):
    from origin_pro_mcp.tools.graph import create_graph

    with pytest.raises(ValueError, match="requires z_col"):
        create_graph("G", "Book1", "Sheet1", 1, 2, plot_type="contour")


def test_create_graph_histogram_plots_single_column(fake_origin):
    from origin_pro_mcp.tools.graph import create_graph

    msg = create_graph("G", "Book1", "Sheet1", 1, 2, plot_type="histogram")
    assert "histogram" in msg
    # Y-range plot: a single column, with the corrected histogram ID 219
    assert any("col(2)" in s and "plot:=219" in s for s in fake_origin.executed)


def test_create_graph_uses_corrected_area_id(fake_origin):
    from origin_pro_mcp.tools.graph import create_graph

    create_graph("G", "Book1", "Sheet1", 1, 2, plot_type="area")
    assert any("plot:=204" in s for s in fake_origin.executed)  # 204 = Area


def test_add_plot_rejects_non_xy_type(fake_origin):
    from origin_pro_mcp.tools.graph import add_plot_to_graph

    with pytest.raises(ValueError, match="only X,Y"):
        add_plot_to_graph("Graph1", "Book1", "Sheet1", 1, 2, plot_type="histogram")


# --- publication-figure quality rules ----------------------------------------

def test_nice_increment_caps_at_six_ticks():
    from origin_pro_mcp.tools.style import _nice_increment

    # Every non-None increment must yield at most 5 intervals (<= 6 major ticks).
    for lo, hi in [(0, 10), (0, 5), (0, 1), (0, 100), (-5, 5), (0, 8), (0, 60), (0, 0.4)]:
        inc = _nice_increment(lo, hi)
        if inc is not None:
            intervals = abs(hi - lo) / inc
            assert intervals <= 5 + 1e-9, (lo, hi, inc, intervals)


def test_nice_increment_tighter_than_old_eight_interval_cap():
    from origin_pro_mcp.tools.style import _nice_increment

    # span 60: the old 3-8 rule picked inc=10 (6 intervals); the capped rule
    # must give <= 5 intervals.
    inc = _nice_increment(0, 60)
    assert inc is not None
    assert (60 / inc) <= 5


def test_apply_publication_style_tightens_axes_to_data(fake_origin, monkeypatch):
    from origin_pro_mcp.tools import style

    monkeypatch.setattr(style, "_collect_xy",
                        lambda g: ([0.0, 5.0, 10.0], [2.0, 8.0, 20.0]))
    scripts = []
    monkeypatch.setattr(style, "graph_layer_execute",
                        lambda g, s: scripts.append(s) or True)

    style.apply_publication_style("Graph1")
    joined = " ".join(scripts)
    # Tight to the data extent: no padding before/after the data.
    assert "layer.x.from = 0.0;" in joined
    assert "layer.x.to = 10.0;" in joined
    assert "layer.x.inc" in joined
    assert "layer.y.from = 2.0;" in joined
    assert "layer.y.to = 20.0;" in joined
    assert "layer.y.inc" in joined
    # Minor ticks reduced to 1 (not 4) so ticks are not dense.
    assert "layer.x.minor = 1;" in joined
    assert "layer.y.minor = 1;" in joined


def test_apply_publication_style_uses_explicit_axis_bounds(fake_origin, monkeypatch):
    from origin_pro_mcp.tools import style

    monkeypatch.setattr(style, "_collect_xy",
                        lambda g: ([0.0, 10.0], [0.0, 100.0]))
    scripts = []
    monkeypatch.setattr(style, "graph_layer_execute",
                        lambda g, s: scripts.append(s) or True)
    checked = []
    monkeypatch.setattr(style, "verify_layer_value",
                        lambda g, prop, value, label: checked.append((prop, value)))

    style.apply_publication_style("Graph1", x_min=1.0, x_max=9.0)
    assert checked == [("layer.x.from", 1.0), ("layer.x.to", 9.0)]
    joined = " ".join(scripts)
    # Explicit bounds win over the data extent.
    assert "layer.x.from = 1.0;" in joined
    assert "layer.x.to = 9.0;" in joined
    # Y still tightens to the data.
    assert "layer.y.from = 0.0;" in joined
    assert "layer.y.to = 100.0;" in joined


def test_apply_publication_style_skips_axis_when_data_unreadable(fake_origin, monkeypatch):
    from origin_pro_mcp.tools import style

    def _boom(_g):
        raise RuntimeError("cannot read data")

    monkeypatch.setattr(style, "_collect_xy", _boom)
    scripts = []
    monkeypatch.setattr(style, "graph_layer_execute",
                        lambda g, s: scripts.append(s) or True)

    # Best-effort: an unreadable graph must not raise, and no from/to is set.
    style.apply_publication_style("Graph1")
    joined = " ".join(scripts)
    assert "layer.x.from" not in joined
    assert "layer.y.from" not in joined


def test_apply_publication_style_never_combines_flags_in_one_set_call(fake_origin):
    """P8 hard rule regression guard: apply_publication_style used to batch
    multiple `-flag`s into ONE `set` command (its own version of the issue #6
    color-wipe bug) — every flag must now be its own `set <ds> -flag val;`
    call, so no single executed string may combine -c/-cf or -k/-kf/-z."""
    from origin_pro_mcp.tools.style import apply_publication_style

    fake_origin.books = [FakeBook("PB", sheets=[FakeSheet("Sheet1", columns=[
        FakeColumn("A"), FakeColumn("B"), FakeColumn("C", col_type=2),
    ])])]
    fake_origin.graphs = [FakeGraph("PB", plot_names=["PB_B", "PB_C"])]
    fake_origin.lt_vars["__mcpk"] = 1  # PB_B reports as a symbol plot

    apply_publication_style("PB")
    layer = origin_connection.get_origin()._graph_layers["[PB]Layer1"]
    set_cmds = [s for s in layer.executed if s.strip().startswith("set ")]
    assert set_cmds  # sanity: styling commands were actually issued
    for cmd in set_cmds:
        flag_count = cmd.count(" -")
        assert flag_count <= 1, f"multiple flags in one `set` call: {cmd!r}"


def _pub_graph_with_one_plot(fake_origin):
    """A single-data-plot graph 'PB' so apply_publication_style reaches its
    label-verification return (data_index > 0) instead of the no-plots early
    return."""
    fake_origin.books = [FakeBook("PB", sheets=[FakeSheet("Sheet1", columns=[
        FakeColumn("A"), FakeColumn("B"),
    ])])]
    fake_origin.graphs = [FakeGraph("PB", plot_names=["PB_B"])]
    fake_origin.lt_vars["__mcpk"] = 1  # PB_B reports as a symbol plot


def test_apply_publication_style_labels_verified_when_readback_matches(fake_origin):
    """Item 27: the label step now READS xb/yl.text$ back — when the read-back
    contains the label words, the return says the labels are verified and the
    write was actually issued."""
    from origin_pro_mcp.tools.style import apply_publication_style

    _pub_graph_with_one_plot(fake_origin)
    fake_origin.LTStr = lambda name: {
        "xb.text$": "\\b(Temperature (K))",
        "yl.text$": "\\b(Signal (a.u.))",
    }.get(name, "")

    msg = apply_publication_style(
        "PB", x_label="Temperature (K)", y_label="Signal (a.u.)"
    )
    assert "verified" in msg
    assert "WARNING" not in msg
    assert any(s.startswith("xb.text$") for s in fake_origin.executed)
    assert any(s.startswith("yl.text$") for s in fake_origin.executed)


def test_apply_publication_style_warns_when_label_readback_fails(fake_origin, monkeypatch):
    """Item 27: when the title reads back as the %(?X) placeholder (the live
    label-drop bug), the return must NOT claim the label was set — it warns."""
    import time as _time
    monkeypatch.setattr(_time, "sleep", lambda *_a, **_k: None)
    from origin_pro_mcp.tools.style import apply_publication_style

    _pub_graph_with_one_plot(fake_origin)
    fake_origin.LTStr = lambda name: (
        "%(?X)" if name in ("xb.text$", "yl.text$") else ""
    )

    msg = apply_publication_style("PB", x_label="Temperature (K)")
    assert "WARNING" in msg
    assert "could NOT be verified" in msg
    assert "x-axis" in msg


def test_delete_graph_closes_window(fake_origin):
    from origin_pro_mcp.tools.graph import delete_graph

    msg = delete_graph("Graph1")
    assert "Deleted graph 'Graph1'." == msg
    assert any(s.startswith("win -cd Graph1") for s in fake_origin.executed)


def test_delete_graph_unknown_lists_open_graphs(fake_origin):
    from origin_pro_mcp.tools.graph import delete_graph

    with pytest.raises(ValueError, match="Open graphs: Graph1"):
        delete_graph("Ghost")


# --- axis ranges come from the drawn data ------------------------------------ #


def _sheet(fake_origin, types, rows, plot):
    from fakes import FakeBook, FakeColumn, FakeGraph, FakeSheet

    columns = [FakeColumn(chr(65 + i), col_type=t) for i, t in enumerate(types)]
    fake_origin.books = [FakeBook("Book1", [FakeSheet("Sheet1", columns)])]
    fake_origin.graphs = [FakeGraph("Graph1", plot_names=[f"Book1_{plot}"])]
    fake_origin.worksheet_data = rows


def test_empty_cells_do_not_stretch_the_axes(fake_origin):
    from origin_pro_mcp.tools.style_helpers import _collect_xy

    _sheet(fake_origin, [3, 0], [
        (1.0, 5.0), (2.0, -1.23456789e-300), (3.0, 1.7e308), (None, 6.0),
        (1.7e308, 6.0), (4.0, 0.0), (5.0,)], "B")
    assert _collect_xy("Graph1") == ([1.0, 4.0], [5.0, 0.0])


@pytest.mark.parametrize("plot, xs", [("B", [1.0]), ("D", [100.0])])
def test_each_curve_uses_its_own_x_column(fake_origin, plot, xs):
    from origin_pro_mcp.tools.style_helpers import _collect_xy

    _sheet(fake_origin, [3, 0, 3, 0], [(1.0, 2.0, 100.0, 200.0)], plot)
    assert _collect_xy("Graph1")[0] == xs


def test_log_axis_range_stays_positive(fake_origin, monkeypatch):
    from origin_pro_mcp.tools import style

    monkeypatch.setattr(style, "_collect_xy", lambda g: ([0.0, 5.0], [-1.0, 0.0, 10.0, 900.0]))
    monkeypatch.setattr(style, "_is_log_axis", lambda g, axis: axis == "y")
    cmds = " ".join(style._tight_axis_cmds("Graph1", None, None, None, None))
    assert "layer.y.from = 10.0; layer.y.to = 900.0;" in cmds
    assert "layer.y.inc" not in cmds and "layer.x.inc" in cmds
    with pytest.raises(ValueError, match="logarithmic"):
        style.apply_publication_style("Graph1", y_min=0.0)


def test_refused_axis_range_is_reported(fake_origin):
    from fakes import FakeGraph
    from origin_pro_mcp.tools.style import apply_publication_style

    fake_origin.graphs = [FakeGraph("Graph1", frozen=True)]
    with pytest.raises(ValueError, match="x_max did not take effect"):
        apply_publication_style("Graph1", x_max=9.0)


def test_color_names_match_origins_color_list():
    # https://docs.originlab.com/labtalk/ref/list-of-colors/
    from origin_pro_mcp.tools.style import COLOR_MAP

    assert (COLOR_MAP["orange"], COLOR_MAP["purple"], COLOR_MAP["gray"]) == (15, 10, 20)


# --- exported files ---------------------------------------------------------- #


@pytest.mark.parametrize("name, given, written, fmt", [
    ("fig.pdf", "", "fig.pdf", "pdf"),
    ("fig", "", "fig.png", "png"),
    ("fig", "eps", "fig.eps", "eps"),
    ("fig.JPEG", "", "fig.jpg", "jpg"),
    ("sample_1.5K", "", "sample_1.5K.png", "png"),
])
def test_export_format_follows_the_file_name(name, given, written, fmt):
    from origin_pro_mcp.tools.graph import _export_target

    assert _export_target(f"C:\\x\\{name}", given) == (f"C:\\x\\{written}", fmt)


def test_export_rejects_a_format_that_contradicts_the_name():
    from origin_pro_mcp.tools.graph import _export_target

    with pytest.raises(ValueError, match="ends in .pdf but format is 'png'"):
        _export_target("C:\\x\\fig.pdf", "png")


def test_export_worksheet_writes_text_files_only(fake_origin, tmp_path):
    from origin_pro_mcp.tools.worksheet import export_worksheet

    with pytest.raises(ValueError, match="must end in .csv"):
        export_worksheet("Book1", "Sheet1", str(tmp_path / "run.bat"))
    assert list(tmp_path.iterdir()) == []


def test_graph_title_is_text_above_the_plot(fake_origin):
    """`label -n title -s "TITLE"` showed `-s "TITLE"`, and title.x/title.y are
    axis values, so the title was missing from the exported graph."""
    from origin_pro_mcp.tools.graph import create_graph

    create_graph("Graph1", "Book1", "Sheet1", 1, 2, title="My title")
    done = "\n".join(fake_origin.executed)
    assert 'title.text$ = "My title";' in done
    assert "title.top = layer.top" in done and "title.left = (layer.left" in done
    assert "-s " not in done and "title.x" not in done
    # The data workbook is active after plotting: the title went into it.
    label = fake_origin.executed.index("label -n title T;")
    assert fake_origin.executed[label - 1] == "win -a Graph1;"


def test_curves_from_one_sheet_read_it_once(fake_origin):
    """Every curve used to fetch the whole sheet again."""
    from origin_pro_mcp.tools.style_helpers import _collect_xy

    _sheet(fake_origin, [3, 0], [(1.0, 4.0), (2.0, 5.0)], "B")
    fake_origin.graphs[0].plot_names *= 5
    assert len(_collect_xy("Graph1")[1]) == 10
    assert len(fake_origin.get_worksheet_calls) == 1


def test_refused_reload_does_not_suggest_saving(fake_origin, tmp_path):
    """Following "call save_project" would write the deletion into the file the
    caller wants to go back to."""
    from origin_pro_mcp.origin_connection import remember_project_path
    from origin_pro_mcp.tools.project import load_project

    project, other = tmp_path / "p.opju", tmp_path / "other.opju"
    project.write_bytes(b"x")
    other.write_bytes(b"y")
    fake_origin.load_result = False
    remember_project_path(str(project), fake_origin)
    try:
        with pytest.raises(ValueError, match="Do NOT call save_project"):
            load_project(str(project))
        with pytest.raises(ValueError, match="call save_project to keep them"):
            load_project(str(other))
    finally:
        remember_project_path(None)


def test_styling_reads_the_source_sheet_once(fake_origin, monkeypatch):
    """Each lookup of a plot's column reads the whole sheet over COM. Ten curves
    needed 60 of them and ran past the 90 s limit on a real Origin."""
    from origin_pro_mcp.tools import style, style_helpers

    _sheet(fake_origin, [3] + [0] * 10, [tuple(range(11)), tuple(range(1, 12))], "B")
    columns = fake_origin.books[0].sheets[0].columns
    fake_origin.graphs[0].plot_names = [f"Book1_{c.Name}" for c in columns[1:]]
    for col in columns:
        col.LongName = f"Curve {col.Name}"
    monkeypatch.setattr("time.sleep", lambda s: None)
    reads = []
    real = style_helpers._sheet_columns
    monkeypatch.setattr(style_helpers, "_sheet_columns",
                        lambda o, target: reads.append(target) or real(o, target))

    assert "10 data plots styled" in style.apply_publication_style("Graph1")
    assert reads == ["[Book1]Sheet1"]
    assert len(fake_origin.get_worksheet_calls) == 1
    assert [c.LongName for c in columns[1:3]] == ["Curve B", "Curve C"]
    assert fake_origin.legend_text.startswith("\\l(1) \\b(%(1))\r\n\\l(2) \\b(%(2))")


def test_the_next_call_sees_changed_columns_and_data(fake_origin):
    from fakes import FakeColumn
    from origin_pro_mcp.tools.style_helpers import _collect_xy

    _sheet(fake_origin, [3, 0], [(1.0, 4.0)], "B")
    assert _collect_xy("Graph1") == ([1.0], [4.0])
    fake_origin.books[0].sheets[0].columns.insert(1, FakeColumn("Z", col_type=3))
    fake_origin.worksheet_data = [(1.0, 7.0, 9.0)]
    assert _collect_xy("Graph1") == ([7.0], [9.0])


def test_styling_does_not_wait_for_every_curve(fake_origin, monkeypatch):
    from origin_pro_mcp.tools import style

    waits = {}
    for curves in (1, 10):
        _sheet(fake_origin, [3] + [0] * 10, [tuple(range(11)), tuple(range(1, 12))], "B")
        names = [c.Name for c in fake_origin.books[0].sheets[0].columns[1:]]
        fake_origin.graphs[0].plot_names = [f"Book1_{n}" for n in names[:curves]]
        slept = []
        monkeypatch.setattr("time.sleep", slept.append)
        style.apply_publication_style("Graph1")
        waits[curves] = sum(slept)
    assert waits[10] == waits[1]


def _error_sheet(fake_origin):
    """x 1..5, y 2..15 with error 3 on the last point (12 to 18)."""
    _sheet(fake_origin, [3, 0, 2], [(1.0, 2.0, 0.5), (3.0, 8.0, None), (5.0, 15.0, 3.0)], "B")
    fake_origin.graphs[0].plot_names = ["Book1_B", "Book1_C"]


def test_error_bars_and_edge_points_stay_inside_the_frame(fake_origin):
    """The axes ended exactly at the data: the first and last symbol were cut
    in half and the last error bar lay outside the graph (Origin 2018)."""
    from origin_pro_mcp.tools import style

    _error_sheet(fake_origin)
    cmds = " ".join(style._tight_axis_cmds("Graph1", None, None, None, None))
    assert "layer.x.from = 0.84; layer.x.to = 5.16;" in cmds
    assert "layer.y.from = 0.84; layer.y.to = 18.66;" in cmds


def test_symbols_get_a_margin_and_lines_do_not(fake_origin):
    from origin_pro_mcp.tools import style

    _sheet(fake_origin, [3, 0], [(0.0, 0.0), (10.0, 100.0)], "B")
    line = " ".join(style._tight_axis_cmds("Graph1", None, None, None, None))
    assert "layer.x.from = 0.0; layer.x.to = 10.0;" in line
    fake_origin.lt_vars["__mcpk"] = 2.0  # the plot has symbols
    symbols = " ".join(style._tight_axis_cmds("Graph1", None, None, None, None))
    assert "layer.x.from = -0.4; layer.x.to = 10.4;" in symbols


def test_a_limit_the_caller_gave_gets_no_margin(fake_origin):
    from origin_pro_mcp.tools import style

    _error_sheet(fake_origin)
    cmds = " ".join(style._tight_axis_cmds("Graph1", 0.0, None, 0.0, 20.0))
    assert "layer.x.from = 0.0; layer.x.to = 5.2;" in cmds
    assert "layer.y.from = 0.0; layer.y.to = 20.0;" in cmds


def test_log_margin_stays_positive():
    from origin_pro_mcp.tools.style_helpers import pad_range

    lo, hi = pad_range(1.0, 1e5, 0.04, True)
    assert 0.5 < lo < 1.0 and 1e5 < hi < 2e5


def _three_curves(fake_origin):
    """Data, error, data, data: the curves are plots 1, 3 and 4."""
    _sheet(fake_origin, [3, 0, 2, 0, 0], [(1.0,) * 5, (2.0,) * 5], "B")
    fake_origin.graphs[0].plot_names = [f"Book1_{c}" for c in "BCDE"]
    return fake_origin.books[0].sheets[0].columns


def test_legend_entries_skip_the_error_bar_number(fake_origin):
    from origin_pro_mcp.tools.style import set_legend

    _three_curves(fake_origin)
    set_legend("Graph1", entries="One,at.%Al")
    assert fake_origin.legend_text.split("\r\n") == [
        "\\l(1) \\b(One)", "\\l(3) \\b(at.\\v(%)Al)", "\\l(4) \\b(%(4))"]


def test_later_legend_changes_keep_the_entries(fake_origin):
    from origin_pro_mcp.tools.style import apply_publication_style, set_legend

    _three_curves(fake_origin)
    set_legend("Graph1", entries="One,Two,Three")
    before = fake_origin.legend_text
    set_legend("Graph1", position="top-left")
    assert fake_origin.legend_text == before
    apply_publication_style("Graph1")
    assert fake_origin.legend_text == before


def test_legend_text_follows_its_curve_to_a_new_number(fake_origin):
    """Origin drops custom texts when a plot is added or removed."""
    from origin_pro_mcp.tools.style_helpers import read_legend_texts, rebuild_legend

    _three_curves(fake_origin)
    fake_origin.legend_text = "\\l(1) \\b(%(1))\r\n\\l(3) \\b(%(3))\r\n\\l(4) \\b(Three)"
    kept = read_legend_texts("Graph1")
    fake_origin.graphs[0].plot_names = ["Book1_D", "Book1_E", "Book1_F"]
    rebuild_legend("Graph1", kept)
    assert fake_origin.legend_text.split("\r\n") == [
        "\\l(1) \\b(%(1))", "\\l(2) \\b(Three)", "\\l(3) \\b(%(3))"]


def test_default_legend_is_left_alone_when_a_plot_is_added(fake_origin):
    from origin_pro_mcp.tools.graph import add_plot_to_graph

    _three_curves(fake_origin)
    fake_origin.legend_text = "\\l(1) %(1)"
    add_plot_to_graph("Graph1", "Book1", "Sheet1", 1, 2)
    assert not any("legend -r" in s for s in fake_origin.executed)


def test_markup_from_an_older_version_is_not_made_bold_twice(fake_origin):
    from origin_pro_mcp.tools.style import apply_publication_style

    _three_curves(fake_origin)[1].LongName = "\\b(R1)"
    apply_publication_style("Graph1")
    assert fake_origin.legend_text.split("\r\n")[:2] == ["\\l(1) %(1)", "\\l(3) \\b(%(3))"]


def test_refused_legend_entries_are_reported(fake_origin):
    from origin_pro_mcp.tools.style import set_legend

    _three_curves(fake_origin)
    fake_origin.execute_results["legend.text$ ="] = False
    with pytest.raises(ValueError, match="did not accept the legend entries"):
        set_legend("Graph1", entries="One")


def test_second_y_axis_joins_the_one_legend(fake_origin):
    """The right-axis curve got a second legend, labelled with the text of the
    first curve (Origin 2018)."""
    from origin_pro_mcp.tools.graph import add_second_y_axis
    from origin_pro_mcp.tools.style import apply_publication_style, set_legend

    _three_curves(fake_origin)
    set_legend("Graph1", entries="One,Two,Three")
    fake_origin.lt_vars["page.nlayers"] = 2.0
    add_second_y_axis("Graph1", "Book1", "Sheet1", 1, 2)
    with_right_axis = ["\\l(1) \\b(One)", "\\l(3) \\b(Two)", "\\l(4) \\b(Three)",
                       "\\l(2.1) \\b(%(2.1))"]
    assert fake_origin.legend_text.split("\r\n") == with_right_axis
    rebuilds = [s for s in fake_origin.executed if "legend -r" in s]
    assert all("page.active = 1; legend -r" in s for s in rebuilds)
    apply_publication_style("Graph1")
    assert fake_origin.legend_text.split("\r\n") == with_right_axis
    set_legend("Graph1", entries="A,B,C,Right")
    assert fake_origin.legend_text.endswith("\\l(4) \\b(C)\r\n\\l(2.1) \\b(Right)")


def test_legend_corner_avoids_error_bars(fake_origin, monkeypatch):
    from origin_pro_mcp.tools import style_helpers

    _error_sheet(fake_origin)
    monkeypatch.setattr(style_helpers, "_read_legend_geometry", lambda g: {
        "x_from": 0.8, "x_to": 5.2, "y_from": 0.0, "y_to": 19.0,
        "dx": 1.0, "dy": 2.0, "cx": 3.0, "cy": 9.0})
    # The point at (5, 15) is clear of the top right box; its bar, to 18, is not.
    assert style_helpers.choose_legend_corner_overlap("Graph1", "top-right") == ("top-left", 0)


@pytest.mark.parametrize("center, moved", [((3.0, 0.5), True), ((3.0, 9.0), False),
                                           ((6.0, 0.5), False)])
def test_legend_that_grew_below_the_frame_is_placed_again(monkeypatch, center, moved):
    from origin_pro_mcp.tools import style_helpers

    monkeypatch.setattr(style_helpers, "_read_legend_geometry", lambda g: {
        "x_from": 0.0, "x_to": 5.0, "y_from": 0.0, "y_to": 19.0,
        "dx": 1.0, "dy": 2.0, "cx": center[0], "cy": center[1]})
    monkeypatch.setattr(style_helpers, "_legend_is_above", lambda g: False)
    placed = []
    monkeypatch.setattr(style_helpers, "place_legend_avoiding_data", placed.append)
    style_helpers.keep_legend_in_frame("Graph1")
    assert placed == (["Graph1"] if moved else [])
