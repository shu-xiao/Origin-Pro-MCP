import filecmp
import os
import shutil
import sys
import threading
import time

from ..app import mcp
from ..autosave import reloads_open_project
from ..origin_connection import (
    _close_instance,
    _connection_alive,
    _same_path,
    activate_window,
    check_project_collision,
    drop_session_origin,
    execute_labtalk,
    get_origin,
    get_remembered_project_path,
    graph_names,
    open_project_file,
    peek_session_origin,
    release_session_origin,
    remember_project_path,
    require_graph,
    save_project_file,
    session_origin_is_shared,
)
from ..labtalk_safe import (
    allowed_write_roots, is_writable_path, labtalk_choice, labtalk_name,
    require_writable_path, windows_path, writable_path,
)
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


def _current_project_location(o):
    """Where an in-place ``Save("")`` would write: the open project's file, else
    Origin's ``%X`` (project folder). None if unknown."""
    path = _in_place_target(o)
    if path:
        return path
    try:
        folder = o.LTStr("%X")
    except Exception:
        folder = ""
    return folder or None


def _require_current_location_writable(o, action: str) -> None:
    """With ORIGIN_PRO_MCP_ALLOWED_ROOTS set, refuse an in-place save of a
    project whose file is outside the allowed folders (e.g. an original on
    OneDrive) — or whose location cannot be determined."""
    loc = _current_project_location(o)
    if loc is None:
        if not allowed_write_roots():  # unrestricted -> nothing to check
            return
        msg = (f"Refusing to {action}: the project's file location is unknown and "
               "writes are restricted to ORIGIN_PRO_MCP_ALLOWED_ROOTS. Use "
               "save_project(file_path=...) inside an allowed folder instead.")
        raise ValueError(msg)
    require_writable_path(loc, "the project's current file")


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
    load was followed by two saves).

    The next session replaces ``.bak``. Before that happens for the first time,
    the older copy is kept as ``<path>.first.bak``, which is never overwritten:
    otherwise a file edited over several days would lose its original."""
    bak = path + ".bak"
    first = path + ".first.bak"
    key = os.path.normcase(os.path.abspath(path))
    done = _backed_up_this_session()
    if key in done and os.path.isfile(bak):
        return bak
    try:
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            if (os.path.isfile(bak) and not os.path.exists(first)
                    and not filecmp.cmp(path, bak, shallow=False)):
                os.replace(bak, first)
            shutil.copy2(path, bak)
            done.add(key)
            return bak
    except OSError:
        pass
    return None


def _backup_note(existed: bool, bak) -> str:
    """How a save message ends: where the backup is, or that there is none."""
    if bak:
        return f" (backup: {bak})"
    if existed:
        return (" WARNING: the previous version could NOT be backed up (is the "
                ".bak file locked or the disk full?), so it cannot be restored.")
    return ""


def _forget_backups() -> None:
    """A new project starts a new backup cycle (used by new_project/tests)."""
    _backed_up_this_session().clear()


def _in_place_target(o):
    """Full path of the project's own on-disk file, or None if it has none.

    ``Save("")`` is unreliable for this: on Origin 2020 it does not save, and on
    Origin 2018 it saves but returns False ("no file location"). Saving to the
    explicit full path is still in place (no rename), so use that — the same
    approach autosave.save_in_place takes."""
    return open_project_file(o, get_remembered_project_path())


def _file_block(path: str, own_file: bool):
    """Why ``path`` cannot be written, as ``(kind, holder)``, or None.

    ``kind`` is :func:`~.winproc.write_blocked`'s answer; ``holder`` names the
    program using the file. ``own_file``: ``path`` is the project open in this
    session, so this session's own Origin may be what holds it. That is never
    reported, and neither is a holder that cannot be told apart from it."""
    from ..winproc import file_holders, write_blocked

    try:
        kind = write_blocked(path)
        for _ in range(2):  # a virus scan or cloud sync lets go quickly
            if kind != "in_use":
                break
            time.sleep(0.2)
            kind = write_blocked(path)
        if kind != "in_use":
            return (kind, "") if kind else None
        own_pid = _session_origin_pid()
        holders = file_holders(path)
    except Exception:  # noqa: BLE001 - only explains; must never fail the call
        return None
    others = [(pid, name) for pid, name in holders if pid != own_pid]
    if own_file and (own_pid is None or not others):
        return None
    if holders and not others:
        return None
    who = ", ".join(f"{name or 'a program'} (PID {pid})" for pid, name in others)
    return kind, who or "another program (it could not be identified)"


def _save_failure_reason(o, path: str) -> str:
    """The sentence a failed save adds when the file itself is the cause."""
    own = _in_place_target(o)
    block = _file_block(path, own_file=bool(own and _same_path(own, path)))
    if block is None:
        return ""
    kind, holder = block
    if kind == "denied":
        return (" The file is marked read-only or you have no permission to "
                "change it. Save to a new file with save_project(file_path=...).")
    return (f" The file is in use by {holder}. Save to a new file with "
            "save_project(file_path=...). Closing the other program and saving "
            "here again would overwrite any changes saved there.")


def _save_in_place(o, action: str):
    """Save the open project over its own file. Returns ``(path, note)``, the
    note saying where the backup is or that there is none.

    Raises ValueError when the project has no file yet or Origin reports a
    failure that the file's modification time confirms."""
    path = _in_place_target(o)
    if path is None:
        msg = (f"Origin could not {action}: the project has no file location yet, or it "
               "cannot be determined. "
               "Pass file_path to save_project to save it somewhere.")
        raise ValueError(msg)
    require_writable_path(path, "the project's current file")
    bak = _backup_existing(path)
    if not save_project_file(o, path):
        msg = f"Origin could not save the project to {path}."
        msg += _save_failure_reason(o, path)
        if bak:
            msg += f" A backup is kept at {bak}."
        raise ValueError(msg)
    remember_project_path(path, o)
    return path, _backup_note(True, bak)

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
    The oldest backup of all is kept as ``<file>.first.bak``.
    Refuses to save an empty project (no workbooks, graphs, or matrices) over
    a real one, and refuses paths outside ORIGIN_PRO_MCP_ALLOWED_ROOTS when
    that variable is set. If the file is locked, the error names the program
    using it.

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
        # Check the FINAL path: an allowed folder "out" passes on its own, but
        # with the extension it becomes "out.opju", a file next to that folder.
        require_writable_path(path, "file_path")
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
        existed = os.path.isfile(path) and os.path.getsize(path) > 0
        bak = _backup_existing(path)  # safety net before overwriting
        own = _in_place_target(o)
        if existed and not bak and not (own and _same_path(own, path)):
            msg = (f"Refusing to save: {path} is another project's file and could "
                   "not be backed up first, so its content would be lost for good. "
                   "Save to a new file name instead.")
            raise ValueError(msg)
        if not save_project_file(o, path):
            msg = f"Origin could not save the project to {path}."
            msg += _save_failure_reason(o, path)
            if bak:
                msg += f" A pre-save backup was kept at {bak}."
            raise ValueError(msg)
        remember_project_path(path, o)
        return f"Project saved to: {path}" + _backup_note(existed, bak)
    # No path -> save to the project's current location.
    if _project_page_count(o) == 0:
        msg = (
            "Refusing to save: the current Origin project is empty; saving to its "
            "existing location could overwrite real data. Pass an explicit "
            "file_path if you really mean to save an empty project elsewhere."
        )
        raise ValueError(msg)
    _require_current_location_writable(o, "save in place")
    path, note = _save_in_place(o, "save")
    return f"Project saved to: {path}{note}"

@mcp.tool()
def close_origin(save: bool = False, confirm: bool = False) -> str:
    """Close THIS session's Origin window.

    Only the Origin instance this MCP session launched is closed — never
    another session's, and never a window the user opened themselves (attach
    mode / in-process mode) unless ``confirm=True``. Use this instead of
    ``run_labtalk("exit")``, which can reach the wrong instance after a daemon
    restart. The next tool call starts a fresh, empty Origin.

    Args:
        save: True saves the project to its current file first (fails if it
              has none — call save_project(file_path=...) first). False
              (default) DISCARDS unsaved changes without a prompt.
        confirm: Required to close an Origin the user opened themselves.

    Returns:
        What was closed and whether changes were saved or discarded.
    """
    o = peek_session_origin()
    if o is None:
        drop_session_origin()
        return "No Origin window is open for this session; nothing to close."
    if session_origin_is_shared() and not confirm:
        msg = (
            "Refusing to close: this session is using an Origin window the user "
            "opened (attach mode or in-process mode), so closing it would close "
            "THEIR Origin. Re-call with confirm=True only if the user explicitly "
            "asked to close it."
        )
        raise ValueError(msg)
    if save:
        if _project_page_count(o) == 0:
            msg = ("Refusing to save: the project is empty. Close with save=False, "
                   "or load/create content first.")
            raise ValueError(msg)
        _require_current_location_writable(o, "save before closing")
        try:
            _save_in_place(o, "save before closing")
        except ValueError as exc:
            msg = (f"{exc} Call save_project(file_path=...) first, or close with "
                   "save=False.")
            raise ValueError(msg) from exc
        outcome = "changes saved"
    else:
        # Mark the project clean so Exit closes without a "Save changes?" modal
        # (which would block the session until someone clicks it).
        try:
            o.Execute("doc -s;")
        except Exception:  # noqa: BLE001, S110 - best-effort COM guard
            pass
        outcome = "unsaved changes discarded"
    # The PID is only trusted for an isolated instance this session launched;
    # an attached/shared Origin is never force-killed.
    pid = None if session_origin_is_shared() else _session_origin_pid()
    _close_instance(o)
    if pid is None:
        # Without a PID the only proof of exit is the COM proxy dying, so the
        # proxy must be kept until then.
        closed = _wait_closed(o, pid, timeout=10.0)
        _forget_session_origin_pid()
        drop_session_origin()
        if not closed:
            return (f"Exit sent to this session's Origin ({outcome}), but it has "
                    "not exited yet — a dialog may be open in that window.")
        return f"Closed this session's Origin ({outcome})."
    # Origin 2018 ignores Exit on a -Embedding instance while this client still
    # holds a COM reference, and tells the user it is "controlled by another
    # program". So release every reference first, then confirm by PID; next
    # ask its main window to close (WM_CLOSE, as the close button does — the
    # project is already clean or saved, so no prompt); force-kill only last.
    del o
    release_session_origin()
    how = None
    if _wait_closed(None, pid, timeout=6.0):
        how = "exit"
    elif _post_wm_close(pid) and _wait_closed(None, pid, timeout=6.0):
        how = "window"
    else:
        try:
            _terminate_pid(pid)
        except Exception:  # noqa: BLE001, S110 - best-effort process guard
            pass
        if _wait_closed(None, pid, timeout=3.0):
            how = "forced"
    _forget_session_origin_pid()
    if how is None:
        return (f"Exit sent to this session's Origin ({outcome}), but it has not "
                "exited yet — a dialog may be open in that window.")
    if how == "forced":
        return (f"Closed this session's Origin ({outcome}); it ignored Exit and "
                f"WM_CLOSE, so its process (PID {pid}) was terminated.")
    if how == "window":
        return (f"Closed this session's Origin ({outcome}) by closing its "
                "window after Exit was ignored.")
    return f"Closed this session's Origin ({outcome})."


def _daemon_pid_stores() -> list:
    """The daemon's thread-local PID store(s).

    The daemon runs as ``python -m origin_pro_mcp.daemon``, so inside that
    process its module is ``__main__``; ``import origin_pro_mcp.daemon`` would
    load a SECOND, empty copy. Check both, never importing a new copy.
    """
    stores = []
    for name in ("__main__", "origin_pro_mcp.daemon"):
        mod = sys.modules.get(name)
        tls = getattr(mod, "_real_pid_tls", None) if mod is not None else None
        if tls is not None and all(tls is not s for s in stores):
            stores.append(tls)
    return stores


def _session_origin_pid():
    """PID of the Origin this daemon worker launched (captured by the daemon's
    factory on this thread), or None (in-process mode / capture failed)."""
    for tls in _daemon_pid_stores():
        pid = getattr(tls, "pid", None)
        if isinstance(pid, int) and pid > 0:
            return pid
    return None


def _forget_session_origin_pid() -> None:
    """Clear the captured PID so a later force-kill can never hit a reused PID."""
    for tls in _daemon_pid_stores():
        try:
            tls.pid = None
        except Exception:  # noqa: BLE001, S110 - best-effort COM guard
            pass


def _terminate_pid(pid: int) -> None:
    for name in ("__main__", "origin_pro_mcp.daemon"):
        fn = getattr(sys.modules.get(name), "default_terminate_process", None)
        if callable(fn):
            fn(pid)
            return


def _pid_alive(pid: int) -> bool:
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    from ..winproc import process_running

    return process_running(pid)


def _post_wm_close(pid: int) -> int:
    """Ask process ``pid``'s main window(s) to close; returns how many."""
    if os.name != "nt":
        return 0
    from ..winproc import post_close_to_main_windows

    try:
        return post_close_to_main_windows(pid)
    except Exception:  # noqa: BLE001 - best-effort Win32 guard
        return 0


def _wait_closed(o, pid, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        alive = _pid_alive(pid) if pid is not None else _connection_alive(o)
        if not alive:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.25)

@mcp.tool()
def load_project(file_path: str) -> str:
    """Open an Origin project file, replacing the current project.

    Save the current project first if it matters: Origin 2020 discards its
    unsaved changes, while Origin 2018 refuses to open another file until they
    are saved or dropped (the error then says how). Reopening the file that is
    already open goes back to its last saved state, so it is not autosaved first
    (any other open project is). Before opening,
    the file is copied to ``<file>.bak`` (once per session per file), so the
    on-disk original stays recoverable whatever later saves do. When
    ORIGIN_PRO_MCP_ALLOWED_ROOTS is set, a file outside those folders is
    opened without a backup: nothing is written next to it, and this server
    cannot overwrite it either. Origin
    sometimes reports success but loads nothing; the tool then raises and
    asks for a retry. If another program has the file locked, or another
    session's Origin has it open, a warning is appended: Origin may have opened
    it read-only, and saving from both would overwrite each other.

    Args:
        file_path: Path to a .opj or .opju file (Windows or WSL style)

    Returns:
        "Loaded project: <path>", plus any file-in-use warning.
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
    # a later save/autosave does in a crash-recovery sequence. The backup is a
    # WRITE next to the file, so it obeys ORIGIN_PRO_MCP_ALLOWED_ROOTS: a file
    # outside the allowed folders is not backed up — and needs no backup,
    # because no tool of this server may overwrite it either.
    if is_writable_path(path):
        _backup_existing(path)
    reopening = reloads_open_project(o, get_remembered_project_path(), path)
    # Before Load: afterwards this session's own Origin may hold the file too.
    block = _file_block(path, own_file=reopening)
    holder = block[1] if block and block[0] == "in_use" else ""
    in_use = f" The file is in use by {holder}." if holder else ""
    if not o.Load(path):
        if _project_page_count(o) == 0:  # the failed load dropped the old project
            remember_project_path(None)
        if reopening:
            msg = (
                f"Origin did not reopen {path}. It is the project that is open "
                "now, and Origin 2018 refuses to reload it over unsaved "
                "changes. To go back to the saved file, drop them with "
                "run_labtalk('doc -s;', confirm=True) and load again. Do NOT "
                "call save_project for this: it would write the current state, "
                "including anything just deleted, into that file. Without "
                "unsaved changes, the file may be damaged." + in_use
            )
            raise ValueError(msg)
        msg = (
            f"Origin could not open the project file: {path}. If the current "
            "project has unsaved changes, Origin 2018 refuses to replace it: "
            "call save_project to keep them, or run_labtalk('doc -s;', "
            "confirm=True) to drop them for good, then load again. Otherwise "
            "the file may be damaged or from a newer Origin." + in_use
        )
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
        remember_project_path(None)  # whatever was open before is gone
        msg = (
            f"Origin reported success but the loaded project is empty "
            f"(no worksheets/graphs/matrices). This is the flaky empty-load; "
            f"retry load_project('{file_path}')." + in_use
        )
        raise ValueError(msg)
    remember_project_path(path, o)
    message = f"Loaded project: {path}"
    # Warn (never block) if the file is locked, or if the session ledger says
    # another live Origin still holds it — saving from both would clobber.
    if holder:
        warning = (
            f"WARNING: this file is in use by {holder}, so Origin may have opened "
            "it read-only and saving over it may fail. Close it there and call "
            "load_project again before editing, or save to a new file with "
            "save_project(file_path=...).")
    else:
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
    out_dir = writable_path(output_dir, "output_dir")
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
    # Check the final path, as in save_project.
    path = require_writable_path(root + ext, "file_path")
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
