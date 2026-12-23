"""Out-of-band process checks on Windows (no COM).

Shared by the daemon (confirming an empty Origin exited after Exit) and by
``close_origin`` (confirming this session's Origin is gone).
"""
from __future__ import annotations

SYNCHRONIZE = 0x00100000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
WAIT_TIMEOUT = 0x102
ERROR_ACCESS_DENIED = 5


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
