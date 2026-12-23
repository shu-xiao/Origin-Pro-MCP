"""Out-of-band process and file-lock checks on Windows (no COM).

Shared by the daemon (confirming an empty Origin exited after Exit), by
``close_origin`` (confirming this session's Origin is gone), and by
``load_project``/``save_project`` (finding who has a project file open).
"""
from __future__ import annotations

import os

SYNCHRONIZE = 0x00100000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
WAIT_TIMEOUT = 0x102
ERROR_ACCESS_DENIED = 5
ERROR_SHARING_VIOLATION = 32
ERROR_MORE_DATA = 234


def process_running(pid: int) -> bool:
    """True while process ``pid`` exists and has not exited. Windows only.

    A process that exited but whose handle someone still holds counts as NOT
    running (its handle is signalled). When the process cannot be opened, the
    error decides: access denied means it exists but belongs to someone else
    (e.g. an elevated Origin), so it is reported as running — never as "gone",
    which would wrongly tell the caller an Exit took. Any other failure (no
    such process) means it is not running.
    """
    if not pid:
        return False
    import ctypes
    from ctypes import wintypes

    # A private WinDLL instance: setting argtypes on the shared ctypes.windll
    # object would change them for every other caller in the process.
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.WaitForSingleObject.restype = wintypes.DWORD
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL

    handle = k32.OpenProcess(
        SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return ctypes.get_last_error() == ERROR_ACCESS_DENIED
    try:
        return k32.WaitForSingleObject(handle, 0) == WAIT_TIMEOUT
    finally:
        k32.CloseHandle(handle)


def post_close_to_main_windows(pid: int) -> int:
    """Post WM_CLOSE to every visible, unowned top-level window of ``pid``.

    The polite way to ask an application to quit, as if the user clicked the
    window's close button. Returns how many windows were asked. Windows only.
    """
    if not pid:
        return 0
    import ctypes
    from ctypes import wintypes

    u32 = ctypes.WinDLL("user32", use_last_error=True)
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u32.EnumWindows.argtypes = [enum_proc, wintypes.LPARAM]
    u32.EnumWindows.restype = wintypes.BOOL
    u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u32.GetWindowThreadProcessId.restype = wintypes.DWORD
    u32.IsWindowVisible.argtypes = [wintypes.HWND]
    u32.IsWindowVisible.restype = wintypes.BOOL
    u32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    u32.GetWindow.restype = wintypes.HWND
    u32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    u32.PostMessageW.restype = wintypes.BOOL
    GW_OWNER = 4
    WM_CLOSE = 0x0010
    targets = []

    def _cb(hwnd, _lparam):
        owner_pid = wintypes.DWORD(0)
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner_pid))
        if (owner_pid.value == int(pid) and u32.IsWindowVisible(hwnd)
                and not u32.GetWindow(hwnd, GW_OWNER)):
            targets.append(hwnd)
        return True

    u32.EnumWindows(enum_proc(_cb), 0)
    sent = 0
    for hwnd in targets:
        if u32.PostMessageW(hwnd, WM_CLOSE, 0, 0):
            sent += 1
    return sent


def write_blocked(path: str):
    """Why the existing file ``path`` cannot be opened for writing now.

    ``"in_use"``: another handle does not share write access. ``"denied"``: the
    read-only attribute or missing permission. ``None``: it can be written, or
    the reason is unknown (no such file, not on Windows).

    Opens the file, sharing everything, and closes it at once: its content and
    modification time do not change.
    """
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    GENERIC_READ_WRITE = 0x80000000 | 0x40000000
    SHARE_READ_WRITE_DELETE = 0x1 | 0x2 | 0x4
    OPEN_EXISTING = 3
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL

    handle = k32.CreateFileW(path, GENERIC_READ_WRITE, SHARE_READ_WRITE_DELETE,
                             None, OPEN_EXISTING, 0, None)
    if handle != INVALID_HANDLE_VALUE:
        k32.CloseHandle(handle)
        return None
    return {ERROR_SHARING_VIOLATION: "in_use",
            ERROR_ACCESS_DENIED: "denied"}.get(ctypes.get_last_error())


def file_holders(path: str) -> list:
    """``(pid, name)`` of each process that has ``path`` open, as reported by
    the Windows Restart Manager. Empty when none is known, e.g. when the file is
    held from another computer."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    class ProcessInfo(ctypes.Structure):  # RM_PROCESS_INFO
        _fields_ = [
            ("pid", wintypes.DWORD),
            ("start_time", wintypes.FILETIME),
            ("app_name", wintypes.WCHAR * 256),
            ("service_name", wintypes.WCHAR * 64),
            ("app_type", ctypes.c_int),
            ("app_status", wintypes.ULONG),
            ("ts_session", wintypes.DWORD),
            ("restartable", wintypes.BOOL),
        ]

    rm = ctypes.WinDLL("rstrtmgr")
    rm.RmStartSession.argtypes = [
        ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, wintypes.LPWSTR]
    rm.RmRegisterResources.argtypes = [
        wintypes.DWORD, wintypes.UINT, ctypes.POINTER(wintypes.LPCWSTR),
        wintypes.UINT, ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p]
    rm.RmGetList.argtypes = [
        wintypes.DWORD, ctypes.POINTER(wintypes.UINT),
        ctypes.POINTER(wintypes.UINT), ctypes.c_void_p,
        ctypes.POINTER(wintypes.DWORD)]
    rm.RmEndSession.argtypes = [wintypes.DWORD]
    for fn in (rm.RmStartSession, rm.RmRegisterResources, rm.RmGetList,
               rm.RmEndSession):
        fn.restype = wintypes.DWORD

    session = wintypes.DWORD(0)
    key = ctypes.create_unicode_buffer(33)  # CCH_RM_SESSION_KEY + 1
    if rm.RmStartSession(ctypes.byref(session), 0, key):
        return []
    try:
        files = (wintypes.LPCWSTR * 1)(path)
        if rm.RmRegisterResources(session, 1, files, 0, None, 0, None):
            return []
        room = 8
        for _ in range(3):  # the list can grow between two calls
            infos = (ProcessInfo * room)()
            needed, count = wintypes.UINT(0), wintypes.UINT(room)
            reasons = wintypes.DWORD(0)
            error = rm.RmGetList(session, ctypes.byref(needed),
                                 ctypes.byref(count), infos,
                                 ctypes.byref(reasons))
            if error == 0:
                return [(info.pid, info.app_name) for info in infos[:count.value]]
            if error != ERROR_MORE_DATA:
                return []
            room = needed.value + 4
        return []
    finally:
        rm.RmEndSession(session)
