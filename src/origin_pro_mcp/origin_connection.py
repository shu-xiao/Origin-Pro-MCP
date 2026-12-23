import gc
import os
import threading
import time

from .labtalk_safe import labtalk_name
from .origin_install import require_origin

# Per-thread COM proxy store. Each thread (e.g. a daemon session worker) holds
# its own Origin instance, so the cached proxy never leaks across threads.
_state = threading.local()
_MAINWND_SHOW = 1

# How long get_origin waits for an unreachable but still running Origin. Origin
# 2018 takes about 10 s to exit after the user closes its window.
UNREACHABLE_WAIT = 15.0


class OriginUnreachableError(RuntimeError):
    """This session's Origin is running, but COM calls to it fail."""


def _connection_alive(origin) -> bool:
    """Ping the cached COM proxy — stale proxies raise after Origin closes.

    Retries once on a transient error so a momentarily-busy (but still alive)
    Origin isn't mistaken for dead — a false negative would spawn a redundant
    instance and orphan the live one."""
    for attempt in range(2):
        try:
            origin.Visible
            return True
        except AttributeError:
            return True  # non-COM stand-in (tests) without a Visible property
        except Exception:
            if attempt == 0:
                time.sleep(0.25)
                continue
            return False
    return False


def _close_instance(inst) -> None:
    """Best-effort close of an Origin instance (COM). Used before relaunching a
    dead/stale proxy so a still-alive process isn't left orphaned."""
    for closer in ("Exit", "Close"):
        fn = getattr(inst, closer, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass
            break


def set_session_origin(origin, factory=None, session_id=None) -> None:
    """Bind a COM proxy to the current thread (daemon worker / test injection).

    ``factory`` (daemon sessions) is the zero-arg callable that launched this
    session's OWN isolated instance. If the proxy later dies (e.g. the user
    closes the window), ``get_origin`` re-runs it to relaunch a fresh isolated
    instance — instead of falling back to the shared ``ApplicationSI``, which
    could silently attach the agent to a DIFFERENT or user-opened Origin and
    modify the user's work.

    ``session_id`` (daemon sessions) is stashed thread-locally so
    project-path changes on this worker can be reported to the daemon's session
    ledger without origin_connection importing the daemon (avoids a cycle).
    """
    _state.origin = origin
    if factory is not None:
        _state.factory = factory
    if session_id is not None:
        _state.session_id = session_id


def clear_session_origin() -> None:
    """Drop the current thread's proxy and factory (full session teardown)."""
    for attr in ("origin", "factory", "project_path", "project_id", "session_id",
                 "attached", "release_hook", "running_check", "unreachable_at"):
        if hasattr(_state, attr):
            delattr(_state, attr)


def mark_session_attached(attached: bool) -> None:
    """Record whether this thread's Origin is the USER's own window (attach
    mode) rather than an isolated instance this session launched."""
    _state.attached = bool(attached)


def session_origin_is_shared() -> bool:
    """True when closing this thread's Origin could close a window the user
    opened: attach mode, or in-process mode (no factory -> the shared
    ``Origin.ApplicationSI``)."""
    return bool(getattr(_state, "attached", False)) or getattr(_state, "factory", None) is None


def peek_session_origin():
    """This thread's current proxy WITHOUT relaunching a dead one (unlike
    :func:`get_origin`). ``None`` if nothing is bound or it is dead."""
    origin = getattr(_state, "origin", None)
    if origin is None or not _connection_alive(origin):
        return None
    return origin


def drop_session_origin() -> None:
    """Forget this thread's proxy and remembered project after an INTENTIONAL
    close. The factory is kept, so the next tool call launches a fresh, EMPTY
    instance — the closed project is deliberately not auto-reopened."""
    for attr in ("origin", "project_path", "project_id"):
        if hasattr(_state, attr):
            delattr(_state, attr)
    _notify_session_context(None)


def set_session_release_hook(fn) -> None:
    """Register (per thread) a callable that drops every OTHER reference this
    worker keeps to its Origin proxy (the daemon's ``Session.instance``).
    :func:`release_session_origin` calls it."""
    _state.release_hook = fn


def set_session_running_check(fn) -> None:
    """Register (per thread) a callable that says whether the process of this
    session's Origin is running: True, False, or None if that is unknown.
    :func:`get_origin` relaunches only when it is not True."""
    _state.running_check = fn


def _origin_process_running():
    check = getattr(_state, "running_check", None)
    if check is None:
        return None
    try:
        return check()
    except Exception:  # noqa: BLE001 - unknown
        return None


def _recovered(origin) -> bool:
    """Whether ``origin``, which just failed its ping, can be used again.

    False means its process is gone (or cannot be checked), so the caller may
    launch a new one. A failed COM call alone does not prove that: launching
    another Origin on every such error piles up windows. While the process still
    runs, wait for it to answer or exit, then raise
    :class:`OriginUnreachableError` and leave the window alone."""
    # One tool call asks for Origin several times; wait only the first time.
    last = getattr(_state, "unreachable_at", None)
    waited = last is not None and time.monotonic() - last < 5.0
    deadline = time.monotonic() + (0.0 if waited else UNREACHABLE_WAIT)
    while _origin_process_running():
        if time.monotonic() >= deadline:
            _state.unreachable_at = time.monotonic()
            msg = (
                "This session's Origin is still running, but Windows cannot reach "
                "it, so this call failed. No new Origin was opened. Retry once. If "
                "it fails again, ask the user to save their work in this session's "
                "Origin window and close it; the next call then starts a new one. "
                "If that does not help either, ask them to quit and reopen the AI "
                "app.")
            raise OriginUnreachableError(msg)
        time.sleep(0.5)
        if _connection_alive(origin):
            return True
    return False


def release_session_origin() -> None:
    """Drop ALL of this thread's references to its Origin proxy, then collect.

    Origin 2018 ignores ``Exit`` on a ``-Embedding`` (automation) instance while
    a client still holds a COM reference, and keeps telling the user it is
    "controlled by another program". Releasing the last reference lets the
    automation server shut itself down (or at least become closable). The
    factory is kept, as in :func:`drop_session_origin`."""
    drop_session_origin()
    hook = getattr(_state, "release_hook", None)
    if callable(hook):
        try:
            hook()
        except Exception:  # noqa: BLE001, S110 - best-effort teardown
            pass
    gc.collect()


def park_session_origin() -> None:
    """Drop this thread's proxy but KEEP the remembered project and factory.

    Used by the daemon's idle release: the Origin window stays open, and the
    session expects to come back to it (or, if the user closed it meanwhile, to
    reopen the remembered project in a fresh instance via :func:`get_origin`)."""
    if hasattr(_state, "origin"):
        del _state.origin
    gc.collect()


# --------------------------------------------------------------------------- #
# Session-ledger seam (registered by the daemon; None in in-process mode)      #
# --------------------------------------------------------------------------- #
# The daemon registers callbacks here so project-path changes and load-time
# collision checks can consult its ledger WITHOUT origin_connection importing
# daemon (which would be a cycle). Both are no-ops until registered.
_session_context_writer = None
_session_collision_reader = None


def set_session_context_writer(fn) -> None:
    """Register (or clear with ``None``) the ledger writer the daemon uses to
    record this thread's session -> project-path changes."""
    global _session_context_writer
    _session_context_writer = fn


def set_session_collision_reader(fn) -> None:
    """Register (or clear with ``None``) the ledger reader load_project uses to
    detect another live Origin holding the same project."""
    global _session_collision_reader
    _session_collision_reader = fn


def _notify_session_context(path) -> None:
    """Report this thread's (session_id, path) to the ledger writer if wired."""
    fn = _session_context_writer
    sid = getattr(_state, "session_id", None)
    if fn is None or sid is None:
        return
    try:
        fn(sid, path)
    except Exception:
        pass


def check_project_collision(path):
    """Ask the ledger whether another live Origin holds ``path`` (or None)."""
    fn = _session_collision_reader
    sid = getattr(_state, "session_id", None)
    if fn is None or sid is None:
        return None
    try:
        return fn(sid, path)
    except Exception:
        return None


def _reported_project(origin):
    """(folder, name) Origin itself gives for the open project (its ``%X`` and
    ``%G`` string registers), or None if they cannot be read."""
    try:
        return (origin.LTStr("%X") or "", origin.LTStr("%G") or "")
    except Exception:
        return None


def _file_stamp(path):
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


def save_project_file(origin, path) -> bool:
    """``origin.Save(path)``; True if the file was written. Origin 2018 can
    return False although it wrote the file, so a changed file counts too."""
    before = _file_stamp(path)
    if origin.Save(path):
        return True
    after = _file_stamp(path)
    return after is not None and after != before


def _same_path(a, b) -> bool:
    return (os.path.normcase(os.path.abspath(a))
            == os.path.normcase(os.path.abspath(b)))


def open_project_file(origin, remembered=None):
    """The file on disk of the project open in ``origin`` NOW, or None.

    ``remembered`` is the path of this session's last load or save. The user, or
    run_labtalk, may have opened another project since; saving to that path would
    then replace one project's file with another's. So it is used only while
    Origin still reports the project it reported at that load or save."""
    reported = _reported_project(origin)
    folder, name = reported or ("", "")
    stem = os.path.splitext(name)[0] if name.lower().endswith((".opj", ".opju")) else name
    if remembered:
        known = getattr(_state, "project_id", None)
        if known is not None and remembered == get_remembered_project_path():
            same = reported is None or reported == known
        else:  # nothing recorded to compare with: go by the file name
            own_folder, own_name = os.path.split(remembered)
            same = not stem or (
                stem.lower() == os.path.splitext(own_name)[0].lower()
                and (not folder or _same_path(folder, own_folder)))
        if same:
            return remembered if os.path.isfile(remembered) else None
    if folder and stem:
        found = [path for path in (os.path.join(folder, stem + ext)
                                   for ext in (".opju", ".opj"))
                 if os.path.isfile(path)]
        if len(found) == 1:  # with both, do not guess which one is open
            return found[0]
    return None


def remember_project_path(path, origin=None) -> None:
    """Record the last project this thread loaded/saved, so a relaunch after a
    crash (dead COM proxy) can auto-reopen it. Falsy value forgets it (e.g.
    after ``new_project``). Also reports the change to the session ledger.

    Pass the ``origin`` that just loaded or saved it, so that
    :func:`open_project_file` can tell when another project is opened later."""
    for attr in ("project_path", "project_id"):
        if hasattr(_state, attr):
            delattr(_state, attr)
    if path:
        _state.project_path = path
        if origin is not None:
            _state.project_id = _reported_project(origin)
    _notify_session_context(path if path else None)


def get_remembered_project_path():
    return getattr(_state, "project_path", None)


def _reopen_remembered_project(origin) -> None:
    """Best-effort: reopen the remembered on-disk project into a freshly
    relaunched instance. A crash/close still drops unsaved edits, but the last
    saved project comes back instead of an empty session. Fully guarded."""
    path = getattr(_state, "project_path", None)
    if not path or not os.path.isfile(path):
        return
    try:
        if origin.Load(path):
            _state.project_id = _reported_project(origin)
    except Exception:
        pass


def get_origin():
    origin = getattr(_state, "origin", None)
    if (origin is not None and not _connection_alive(origin)
            and not _recovered(origin)):
        # Only an Origin whose process cannot be checked may still be alive
        # here. Ask it to exit, so the relaunch below does not orphan it, but
        # never the user's own window.
        if not session_origin_is_shared():
            _close_instance(origin)
        origin = None  # Origin was closed or restarted; reconnect below
        if hasattr(_state, "origin"):
            del _state.origin  # keep the factory so a daemon session can relaunch
    if origin is None:
        factory = getattr(_state, "factory", None)
        if factory is not None:
            # Daemon session: relaunch THIS session's own isolated instance.
            # Never fall through to ApplicationSI — that could hijack the user's
            # open Origin or another session's instance.
            origin = factory()
            _state.origin = origin
            # Recovery: if this thread had a project loaded before the proxy
            # died, reopen it into the fresh instance (best-effort). On the
            # first launch nothing is remembered yet, so this is a no-op.
            _reopen_remembered_project(origin)
            return origin
        try:
            import win32com.client
            import pywintypes
        except ModuleNotFoundError as exc:
            msg = (
                "Origin Pro COM automation requires Windows Python with pywin32. "
                "Run this MCP server on Windows, not WSL/Linux."
            )
            raise RuntimeError(msg) from exc
        require_origin()
        try:
            origin = win32com.client.Dispatch("Origin.ApplicationSI")
        except pywintypes.com_error as exc:
            msg = (
                "Could not connect to Origin via COM (Origin.ApplicationSI). "
                "Check that Origin/OriginPro is installed and licensed on this "
                "machine. If it is, run Origin once as administrator to "
                "re-register its Automation Server."
            )
            raise RuntimeError(msg) from exc
        try:
            origin.Visible = _MAINWND_SHOW
        except (AttributeError, pywintypes.com_error):
            pass
        set_session_origin(origin)
    return origin

def execute_labtalk(script: str) -> bool:
    o = get_origin()
    return o.Execute(script)

def get_lt_var(name: str) -> float:
    return get_origin().LTVar(name)

def get_lt_str(name: str) -> str:
    return get_origin().LTStr(name)


def set_lt_str(name: str, value: str) -> bool:
    """Set a LabTalk string variable over COM, creating it if needed, and say
    whether it reads back the same. Unlike an assignment in a script the value
    may hold line breaks, and Origin does not replace ``%(1)`` in it. LTStr is a
    property with an argument, which late-bound COM can only set this way."""
    origin = get_origin()
    try:
        com = origin._oleobj_
        property_put = 4  # DISPATCH_PROPERTYPUT
        com.Invoke(com.GetIDsOfNames("LTStr"), 0, property_put, 0, name, value)
        return origin.LTStr(name) == value
    except Exception:
        return False

# ASCII record separator — cannot appear in an Origin window/sheet name, so it
# is a safe delimiter for the LabTalk-built name list.
_ENUM_DELIM = "\x1e"


def safe_page_names(pages) -> list:
    """Top-level names of a COM page collection, isolating a bad/corrupt entry
    so one unreadable window can't abort the whole enumeration (which, on a
    heavy project, is what can wedge/crash the COM bridge)."""
    names: list = []
    try:
        count = pages.Count
    except Exception:
        return names
    for i in range(count):
        try:
            names.append(pages.Item(i).Name)
        except Exception:
            continue
    return names


def sheet_names(book_name: str) -> list:
    """Sheet (layer) names of a workbook via LabTalk's internal ``layer$(k)``
    loop — never the deep ``page.Layers.Item(j).Name`` COM traversal, which
    instantiates a proxy per sheet and can HARD-CRASH Origin on heavy projects.
    Crash-safe (verified on Origin 2020). Returns [] on any failure."""
    o = get_origin()
    try:
        o.Execute(
            f'string _opm_sh$="";win -a {book_name};'
            f'for(int _opmk=1;_opmk<=page.nlayers;_opmk++)'
            f'{{_opm_sh$=_opm_sh$+layer$(_opmk).name$+"{_ENUM_DELIM}";}}'
        )
        raw = o.LTStr("_opm_sh$") or ""
        return [s for s in raw.split(_ENUM_DELIM) if s]
    except Exception:
        return []


def workbook_names() -> list:
    """Names of all open workbooks (per-item isolated)."""
    return safe_page_names(get_origin().WorksheetPages)


def graph_names() -> list:
    """Names of all open graph windows (per-item isolated)."""
    return safe_page_names(get_origin().GraphPages)


def matrix_names() -> list:
    """Names of all open matrix books (per-item isolated)."""
    return safe_page_names(get_origin().MatrixPages)

def require_matrix(book: str, sheet: str = "MSheet1") -> str:
    """Return the [book]sheet matrix reference, or raise with open matrices."""
    target = f"[{book}]{sheet}"
    if get_origin().FindMatrixSheet(target) is None:
        mats = ", ".join(matrix_names()) or "(none)"
        msg = f"Matrix {target} not found. Open matrices: {mats}."
        raise ValueError(msg)
    return target

def require_worksheet(book: str, sheet: str) -> str:
    """Return the [book]sheet reference, or raise with the open workbooks."""
    target = f"[{book}]{sheet}"
    if get_origin().FindWorksheet(target) is None:
        books = ", ".join(workbook_names()) or "(none)"
        msg = f"Worksheet {target} not found. Open workbooks: {books}."
        raise ValueError(msg)
    return target

def require_graph(graph_name: str):
    """Return the graph's Layer1, or raise with the list of open graphs."""
    o = get_origin()
    layer = o.FindGraphLayer(f"[{graph_name}]Layer1")
    if layer is None:
        # Origin 2018 (9.5): FindGraphLayer rejects "[Page]Layer1" and only
        # accepts the bare page name; walk GraphPages as a version-safe fallback.
        # Origin window names are case-insensitive, so match the same way.
        wanted = graph_name.casefold()
        try:
            pages = o.GraphPages
            for i in range(pages.Count):
                page = pages.Item(i)
                if str(page.Name).casefold() == wanted and page.Layers.Count:
                    layer = page.Layers.Item(0)
                    break
        except Exception:  # noqa: BLE001 - best-effort COM guard
            layer = None
    if layer is None:
        graphs = ", ".join(graph_names()) or "(none)"
        msg = f"Graph '{graph_name}' not found. Open graphs: {graphs}."
        raise ValueError(msg)
    return layer

def activate_window(name: str, field: str = "window") -> None:
    """Activate a window by name, or raise with the list of open windows.

    Origin's `win -a` silently returns False for unknown windows, and any
    follow-up command would then hit whatever window happens to be active —
    so every tool must go through this guard before window-scoped commands.
    """
    safe_name = labtalk_name(name, field)
    if not execute_labtalk(f"win -a {safe_name};"):
        books = ", ".join(workbook_names()) or "(none)"
        graphs = ", ".join(graph_names()) or "(none)"
        msg = (
            f"Window '{safe_name}' not found. "
            f"Open workbooks: {books}. Open graphs: {graphs}."
        )
        raise ValueError(msg)


def activate_sheet(book: str, sheet: str) -> None:
    """Make ``sheet`` the active sheet of ``book``, or raise.

    ``wks.*`` and ``col()`` act on whatever sheet is active. If the switch fails
    unnoticed, the next command changes or deletes data in another sheet, so
    every tool must go through this guard before such commands."""
    from .labtalk_safe import labtalk_string

    activate_window(book, "book_name")
    ok = execute_labtalk(f'page.active$ = {labtalk_string(sheet, "sheet_name")};')
    active = get_lt_str("wks.name$") if ok else ""
    # An empty name means it could not be read, which proves nothing.
    if not ok or (active and active.casefold() != sheet.casefold()):
        now = f" ('{active}' is active)" if active else ""
        msg = (f"Origin could not switch to sheet '{sheet}' of '{book}'{now}, so "
               "nothing was done there. Try again.")
        raise ValueError(msg)
