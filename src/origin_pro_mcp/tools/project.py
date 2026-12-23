import os
import shutil
import threading

from ..app import mcp
from ..origin_connection import (
    activate_window,
    check_project_collision,
    execute_labtalk,
    get_origin,
    get_remembered_project_path,
    graph_names,
    remember_project_path,
    require_graph,
)
from ..labtalk_safe import labtalk_choice, labtalk_name, windows_path
from .graph import EXPORT_FORMATS, export_graph_to_file

PROJECT_EXTENSIONS = {".opj", ".opju"}

# A real .opju is kilobytes; a blank/empty project is tiny. Used to guard
# against N5: an empty project silently overwriting a real one.
_MIN_REAL_PROJECT_BYTES = 2048


def _project_page_count(o) -> int:
    """Total open windows (workbooks + graphs + matrices), or -1 if it can't be
    read (unknown -> never used to justify a destructive action)."""
    try:
        return (o.WorksheetPages.Count + o.GraphPages.Count + o.MatrixPages.Count)
    except Exception:
        return -1


_backup_state = threading.local()


def _backed_up_this_session() -> set:
    done = getattr(_backup_state, "paths", None)
    if done is None:
        done = _backup_state.paths = set()
    return done


def _backup_existing(path: str):
    """Copy an existing non-empty project file to ``<path>.bak`` before it may be
    overwritten (N5 safety net). Returns the backup path, or None.

    A file is backed up at most ONCE per session (daemon worker thread): the
    first load/save keeps the file as it was before this session touched it.
    Later saves in the same session keep that backup instead of overwriting it
    with an already-edited copy (which used to destroy the only original when a
    load was followed by two saves)."""
    bak = path + ".bak"
    key = os.path.normcase(os.path.abspath(path))
    done = _backed_up_this_session()
    if key in done:
        return bak if os.path.isfile(bak) else None
    try:
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            shutil.copy2(path, bak)
            done.add(key)
            return bak
    except OSError:
        pass
    return None


def _forget_backups() -> None:
    """A new project starts a new backup cycle (used by new_project/tests)."""
    _backed_up_this_session().clear()


def _in_place_target(o):
    """Full path of the OPEN project's own file, or None if it has none.

    ``Save("")`` is unreliable for this: on Origin 2020 it does not save, and on
    Origin 2018 it saves but returns False ("no file location"). Saving to the
    explicit full path is still in place (no rename), so use that.

    Origin's own ``%X`` (folder) and ``%G`` (name) decide which file that is.
    The path remembered from the last load/save goes stale when the user or a
    LabTalk script opens another project, and saving there would overwrite the
    first project with the second. It only supplies the extension, which
    ``%G`` lacks, or stands in when Origin reports nothing."""
    remembered = get_remembered_project_path()
    try:
        folder, name = o.LTStr("%X"), o.LTStr("%G")
    except Exception:
        folder = name = ""
    if not (folder and name):
        return remembered if remembered and os.path.isfile(remembered) else None

    def key(path):
        return os.path.normcase(os.path.abspath(path))

    found = [path for path in (os.path.join(folder, name + ext) for ext in (".opju", ".opj"))
             if os.path.isfile(path)]
    if remembered and key(remembered) in map(key, found):
        return remembered
    # Both study.opju and study.opj exist: do not guess which one is open.
    return found[0] if len(found) == 1 else None


def _file_stamp(path: str):
    """(mtime, size) of a file, or None if it does not exist.

    The size is part of the stamp because Windows advances a file's mtime in
    system-timer steps (often ~15 ms): two writes within one step can leave
    the mtime unchanged, and the mtime alone would then report a real save
    as "nothing written"."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def _save_and_confirm(o, path: str) -> bool:
    """``o.Save(path)``, trusting the file over the return value: Origin 2018
    can return False even though it wrote the file."""
    before = _file_stamp(path)
    if o.Save(path):
        return True
    after = _file_stamp(path)
    return after is not None and after != before


def _save_in_place(o):
    """Save the open project over its own file. Returns ``(path, backup)``.

    Raises ValueError when the project has no file yet or Origin reports a
    failure that the file on disk confirms."""
    path = _in_place_target(o)
    if path is None:
        msg = ("Origin could not save: the project has no file location yet, or "
               "it cannot be determined. Pass file_path to save_project.")
        raise ValueError(msg)
    bak = _backup_existing(path)
    if not _save_and_confirm(o, path):
        msg = f"Origin could not save the project to {path}."
        if bak:
            msg += f" A backup is kept at {bak}."
        raise ValueError(msg)
    remember_project_path(path)
    return path, bak

@mcp.tool()
def new_project() -> str:
    """Create a new empty Origin project (closes current without saving)."""
    o = get_origin()
    o.NewProject()
    remember_project_path(None)  # a fresh project has no on-disk path to recover
    _forget_backups()
    return "New project created"

@mcp.tool()
def save_project(file_path: str = "") -> str:
    """Save the current Origin project.

    With ``file_path``, saves to that path. Without it, saves over the
    project's own file (the path it was loaded from or last saved to), and
    fails if the project has never been saved. The first time a session
    overwrites an existing file, the file as it was is copied to
    ``<file>.bak``; later saves in the same session keep that backup.
    Refuses to save an empty project (no workbooks, graphs, or matrices) over
    a real one.

    Args:
        file_path: Output path for the .opj/.opju file (Windows or WSL style).
                   ".opju" is appended when no extension is given.
                   If empty, saves over the project's current file.

    Returns:
        "Project saved to: <path>", plus the backup path when one exists.
    """
    o = get_origin()
    if file_path:
        path = windows_path(file_path, "file_path")
        ext = os.path.splitext(path)[1].lower()
        if not ext:
            path = f"{path}.opju"
        elif ext not in PROJECT_EXTENSIONS:
            msg = f"file_path must end in .opj or .opju, got '{ext}'."
            raise ValueError(msg)
        # N5 guard: NEVER let an empty project silently overwrite a real one.
        pages = _project_page_count(o)
        if (pages == 0 and os.path.isfile(path)
                and os.path.getsize(path) > _MIN_REAL_PROJECT_BYTES):
            msg = (
                f"Refusing to save: the current Origin project is EMPTY (no "
                f"worksheets/graphs/matrices) but '{path}' already holds a real "
                f"project ({os.path.getsize(path)} bytes). Saving would destroy "
                f"it. Load the project first, or save to a different path."
            )
            raise ValueError(msg)
        out_dir = os.path.dirname(path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        bak = _backup_existing(path)  # safety net before overwriting
        if not _save_and_confirm(o, path):
            msg = f"Origin could not save the project to {path}."
            if bak:
                msg += f" A pre-save backup was kept at {bak}."
            raise ValueError(msg)
        remember_project_path(path)
        return f"Project saved to: {path}" + (f" (backup: {bak})" if bak else "")
    # No path -> save to the project's current location.
    if _project_page_count(o) == 0:
        msg = (
            "Refusing to save: the current Origin project is empty; saving to its "
            "existing location could overwrite real data. Pass an explicit "
            "file_path if you really mean to save an empty project elsewhere."
        )
        raise ValueError(msg)
    path, bak = _save_in_place(o)
    return f"Project saved to: {path}" + (f" (backup: {bak})" if bak else "")

@mcp.tool()
def load_project(file_path: str) -> str:
    """Open an Origin project file. Replaces the current project.

    Args:
        file_path: Path to a .opj or .opju file (Windows or WSL style)

    Returns:
        Success message
    """
    o = get_origin()
    path = windows_path(file_path, "file_path")
    # Check before calling Load: a failed Load can still discard the
    # currently open project, so a typo must not reach Origin.
    if not os.path.isfile(path):
        msg = f"Project file not found: {path}"
        raise ValueError(msg)
    # Keep one pre-load backup of the target (N5 safety net). o.Load is
    # read-only, but a backup guarantees the file is recoverable no matter what
    # a later save/autosave does in a crash-recovery sequence.
    _backup_existing(path)
    if not o.Load(path):
        msg = f"Origin could not open the project file: {path}"
        raise ValueError(msg)
    # Verify the load actually took: Origin sometimes returns success while the
    # attached instance stays empty (the "success but list_worksheets empty"
    # case). Surface it as a failure so the caller can retry, and don't
    # remember an empty session as the recovery target.
    try:
        pages = (o.WorksheetPages.Count + o.GraphPages.Count
                 + o.MatrixPages.Count)
    except Exception:
        pages = -1  # can't introspect (odd COM build) -> don't false-fail
    if pages == 0:
        msg = (
            f"Origin reported success but the loaded project is empty "
            f"(no worksheets/graphs/matrices). This is the flaky empty-load; "
            f"retry load_project('{file_path}')."
        )
        raise ValueError(msg)
    remember_project_path(path)
    message = f"Loaded project: {path}"
    # Warn (never block) if another live Origin still holds this same project —
    # saving from both would clobber. Pure string append from the session ledger.
    warning = check_project_collision(path)
    if warning:
        message += "\n" + warning
    return message

@mcp.tool()
def export_all_graphs(
    output_dir: str,
    format: str = "png",
    width: int = 0,
) -> str:
    """Export every graph in the project to image files (one per graph).

    Uses the same clipboard-free export as export_graph (Origin's expGraph
    X-Function), so the user's clipboard is preserved.

    Args:
        output_dir: Output directory (Windows or WSL style). Created if missing.
        format: Output format. Raster: png, jpg, tif, bmp. Vector: pdf, eps, emf
        width: Output raster pixel WIDTH. 0 (default) = auto ~1200px wide. Any
            value > 0 is applied to every exported graph (height follows each
            graph's aspect ratio; Origin's expGraph cannot set an independent
            height). Ignored for vector formats (resolution-independent).

    Returns:
        Per-graph list of exported files
    """
    from .graph import _export_via_expgraph

    safe_format = labtalk_choice(format.lower(), EXPORT_FORMATS, "format")
    out_dir = windows_path(output_dir, "output_dir")
    os.makedirs(out_dir, exist_ok=True)

    names = graph_names()
    if not names:
        return "No graphs found in the current project."

    exported = []
    failed = []
    for name in names:
        path = os.path.join(out_dir, f"{name}.{safe_format}")
        try:
            if width > 0:
                exported.append(_export_via_expgraph(
                    name, path, width=width, format=safe_format
                ))
            else:
                exported.append(export_graph_to_file(name, path, format=safe_format))
        except (ValueError, RuntimeError) as exc:
            failed.append(f"{name}: {exc}")

    lines = [f"Exported {len(exported)} of {len(names)} graphs to {out_dir}:"]
    lines.extend(f"  {p}" for p in exported)
    if failed:
        lines.append("Failed:")
        lines.extend(f"  {f}" for f in failed)
    return "\n".join(lines)


@mcp.tool()
def save_graph_template(
    graph_name: str,
    file_path: str,
    old_format: bool = False
) -> str:
    """Save a graph as a reusable Origin template (.otpu/.otp).

    Args:
        graph_name: Graph to save as a template
        file_path: Output path (Windows or WSL style). The extension is
                   forced to .otpu (or .otp when old_format=True).
        old_format: Save the legacy .otp format (loadable in Origin 2017
                    and earlier) instead of the modern .otpu

    Returns:
        Path to the saved template
    """
    safe_graph = labtalk_name(graph_name, "graph_name")
    require_graph(safe_graph)
    activate_window(safe_graph, "graph_name")
    path = windows_path(file_path, "file_path")
    ext = ".otp" if old_format else ".otpu"
    root = os.path.splitext(path)[0]
    path = root + ext
    out_dir = os.path.dirname(path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    flag = "-tj" if old_format else "-t"
    if not execute_labtalk(f'save {flag} {safe_graph} "{path}";'):
        msg = f"Origin could not save the template for {safe_graph}."
        raise ValueError(msg)
    if not os.path.exists(path):
        msg = f"Template save reported success but {path} was not created."
        raise ValueError(msg)
    return f"Saved template: {path} ({os.path.getsize(path)} bytes)"
