"""Live (Windows + Origin) checks of releasing Origin so the user can close it.

    pytest -m requires_origin tests/test_live_idle_release.py -v -s

Close every Origin first: reconnecting uses ``Origin.ApplicationSI``, so the
tests skip when an Origin is already running. Only Origins started here are
closed or killed. The close button is pressed by posting SC_CLOSE.
"""
import threading
import time

import pytest

from origin_pro_mcp import daemon as d
from origin_pro_mcp import origin_connection as oc

pytestmark = pytest.mark.requires_origin

WM_SYSCOMMAND, SC_CLOSE, WM_COMMAND, IDNO = 0x0112, 0xF060, 0x0111, 7


def _running(pid):
    return pid in d._origin_process_pids()


def _until(cond, timeout, what):
    end = time.monotonic() + timeout
    while not cond():
        assert time.monotonic() < end, f"timed out: {what}"
        time.sleep(0.2)


def _press_x(pid):
    import win32gui
    import win32process

    found = []

    def cb(h, _):
        if (win32gui.IsWindowVisible(h) and not win32gui.GetWindow(h, 4)
                and win32process.GetWindowThreadProcessId(h)[1] == pid
                and win32gui.GetClassName(h) != "#32770"):
            found.append(h)
        return True

    win32gui.EnumWindows(cb, None)
    assert found, "no main window"
    for h in found:
        win32gui.PostMessage(h, WM_SYSCOMMAND, SC_CLOSE, 0)


def _call(s, name, **kwargs):
    box, done = {}, threading.Event()
    s.submit("r", name, kwargs, lambda m: (box.update(m), done.set()))
    assert done.wait(60), f"{name} did not answer"
    return box


@pytest.fixture
def closed_by_us(monkeypatch):
    """HWNDs the server itself asked to close. Checking this, not whether the
    prompt is still up, keeps a stray key press by whoever is using the PC (the
    prompt takes the focus) from looking like an auto-dismiss."""
    hwnds, real = [], d._close_window
    monkeypatch.setattr(d, "_close_window", lambda h: (hwnds.append(h), real(h)))
    return hwnds


@pytest.fixture
def make(closed_by_us):
    if d._origin_process_pids():
        pytest.skip("close every Origin first")
    sessions, started = [], set()

    def factory():
        o = d._real_origin_factory()
        started.add(d._real_origin_get_pid(o))
        return o

    def _make(idle):
        def fill():
            o = oc.get_origin()
            o.CreatePage(2, "LiveBook", "Origin")
            return o.WorksheetPages.Count

        s = d.Session(
            f"live{len(sessions)}", factory,
            {"fill": fill,
             "save": lambda path: oc.get_origin().Save(path),
             "books": lambda: ",".join(oc.workbook_names())},
            d._real_origin_get_pid,
            dialog_watchdog_factory=d._make_dialog_watchdog,
            idle_release_after=idle,
            reconnector=d.resolve_reconnector(d._real_origin_factory))
        s.start(ready_timeout=60)
        sessions.append(s)
        assert s.pid
        return s

    yield _make
    for s in sessions:
        s.stop()
    for pid in d._origin_process_pids() & started:
        d.default_terminate_process(pid)
    time.sleep(2)


def test_idle_release_reconnect_then_close_with_save_prompt(make, closed_by_us):
    s = make(idle=6)
    pid = s.pid
    assert _call(s, "fill")["ok"]
    _until(lambda: s._released, 30, "idle release")
    r = _call(s, "books")
    assert r["ok"] and "LiveBook" in r["result"] and s.pid == pid
    _until(lambda: s._released, 30, "second idle release")
    _press_x(pid)
    end, prompt = time.monotonic() + 20, []
    while _running(pid) and not prompt and time.monotonic() < end:
        prompt = d._find_origin_dialogs(pid)
        time.sleep(0.2)
    print("save prompt:", [d._window_text(h) for h in prompt])
    if prompt:
        time.sleep(5)                       # nobody may dismiss it for the user
        print("prompt still up:", d._find_origin_dialogs(pid) == prompt,
              "closed by us:", closed_by_us)
        assert not set(prompt) & set(closed_by_us)
        import win32gui

        win32gui.PostMessage(prompt[0], WM_COMMAND, IDNO, 0)
    _until(lambda: not _running(pid), 30, "exit after X")
    r = _call(s, "books")
    assert r["ok"] and s.pid != pid and "closed" in r["notice"]


def test_idle_release_keeps_a_saved_project_open(make, tmp_path):
    s = make(idle=6)
    pid = s.pid
    assert _call(s, "fill")["ok"]
    assert _call(s, "save", path=str(tmp_path / "live.opju"))["ok"]
    assert (tmp_path / "live.opju").exists()
    _until(lambda: s._released, 30, "idle release")
    time.sleep(20)
    assert _running(pid)
    r = _call(s, "books")
    assert r["ok"] and "LiveBook" in r["result"] and s.pid == pid


def test_empty_origin_closes_after_one_x(make):
    s = make(idle=0)
    pid = s.pid
    _press_x(pid)
    _until(lambda: not _running(pid), 40, "exit after X")
    r = _call(s, "books")
    assert r["ok"] and s.pid != pid and "closed" in r["notice"]


@pytest.mark.parametrize("unsaved", [False, True])
def test_pressing_x_twice_closes_while_connected(make, unsaved, tmp_path, closed_by_us):
    s = make(idle=0)
    pid = s.pid
    assert _call(s, "fill")["ok"]
    if not unsaved:
        assert _call(s, "save", path=str(tmp_path / "live.opju"))["ok"]
        assert (tmp_path / "live.opju").exists()
    t0 = time.monotonic()
    _press_x(pid)
    _until(lambda: s._released, 15, "release after the first X")
    print(f"released {time.monotonic() - t0:.1f} s after the first X")
    time.sleep(5)                           # the first X must not close it
    assert _running(pid) and not d._find_origin_dialogs(pid)
    _press_x(pid)
    if unsaved:
        import win32gui

        _until(lambda: d._find_origin_dialogs(pid), 20, "save prompt")
        prompt = d._find_origin_dialogs(pid)
        print("save prompt:", [d._window_text(h) for h in prompt])
        time.sleep(5)                       # nobody may dismiss it for the user
        print("prompt still up:", d._find_origin_dialogs(pid) == prompt,
              "closed by us:", closed_by_us)
        assert not set(prompt) & set(closed_by_us)
        win32gui.PostMessage(prompt[0], WM_COMMAND, IDNO, 0)
    else:
        time.sleep(3)
        print("dialogs:", [d._window_text(h) for h in d._find_origin_dialogs(pid)])
    _until(lambda: not _running(pid), 30, "exit after the second X")


def test_reconnect_with_another_session_open_never_uses_the_wrong_one(make):
    other, s = make(idle=0), make(idle=0)   # the released one started SECOND
    pid = s.pid
    assert _call(s, "fill")["ok"]
    _press_x(pid)
    _until(lambda: s._released, 15, "release after X")
    s._exit_wait = 1.0
    time.sleep(2)
    print("dialogs:", [d._window_text(h) for h in d._find_origin_dialogs(pid)])
    r = _call(s, "books")
    print("reconnect beside another session:", r["ok"], r["error"] or r["result"])
    if r["ok"]:
        assert s.pid == pid and "LiveBook" in r["result"]
    assert other.pid and _call(other, "books")["ok"]
