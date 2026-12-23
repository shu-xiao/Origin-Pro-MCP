"""Idle release: an idle session lets go of its Origin so the user can close
the window with X, and the next tool call finds its way back.

No real Origin or process is touched: PIDs, liveness and the reconnect are
faked. ``refs`` checks through a weakref that the proxy is really released.
"""
import threading
import time
import weakref

import pytest

from fakes import FakeOrigin
from origin_pro_mcp import daemon as d
from origin_pro_mcp import origin_connection as oc
from origin_pro_mcp.autosave import AutosavePolicy

IDLE = 0.15


class Proxy(FakeOrigin):
    """A client-side proxy; ``app`` is the Origin process it talks to."""

    def __init__(self, app):
        super().__init__()
        self.app = app

    def Execute(self, script):
        name, sep, value = script.partition('="')
        if sep and name.startswith("string "):
            self.app.strings[name[7:]] = value.rstrip('";')
        return True

    def LTStr(self, name):
        return self.app.strings.get(name, "")

    def Load(self, path):
        self.app.loaded.append(path)
        return True

    def Save(self, path=""):
        self.app.saves.append(path)
        return True


class App:
    def __init__(self, pid):
        self.pid, self.running = pid, True
        self.strings, self.loaded, self.saves = {}, [], []


class World:
    """The fake machine: Origin processes, and the live proxies to them."""

    def __init__(self):
        self.apps, self.refs, self.watchdogs = [], [], []
        self.captured = "untouched"
        self.other_open = False
        self.dialog_open = lambda: False
        self.connect_to = None      # what ApplicationSI attaches to

    def _proxy(self, app):
        p = Proxy(app)
        self.refs.append(weakref.ref(p))
        return p

    def launch(self):
        self.apps.append(App(7000 + len(self.apps)))
        return self._proxy(self.apps[-1])

    def connect(self, _pid):
        return self._proxy(self.connect_to or self.apps[0])

    def held(self):
        return sum(r() is not None for r in self.refs)

    def watchdog(self, pid, _record):
        world = self

        class W:
            def start(self):
                world.watchdogs.append(pid)

            def stop(self):
                world.watchdogs.remove(pid)

            def showing(self):
                return world.dialog_open()
        return W()


def _capture(world, pid):
    world.captured = pid


@pytest.fixture
def world():
    return World()


@pytest.fixture
def make(world, monkeypatch):
    monkeypatch.delenv("ORIGIN_PRO_MCP_REAP_CLOSE", raising=False)
    sessions = []

    def _make(attached=False, get_pid=lambda i: i.app.pid, idle=IDLE, policy=None):
        tools = {
            "touch": lambda: oc.get_origin().app.pid,
            "remember": lambda path: oc.remember_project_path(path),
            "no_origin": lambda: "ok",
            "create_worksheet": lambda: "made",
        }
        s = d.Session(
            "s", world.launch, tools, get_pid=get_pid, autosave_policy=policy,
            dialog_watchdog_factory=world.watchdog,
            terminate_process=lambda pid: None,
            process_running=lambda pid: any(
                a.pid == pid and a.running for a in world.apps),
            idle_release_after=idle,
            reconnector=d.OriginReconnector(
                connect=world.connect, others=lambda pid: world.other_open,
                adopt=lambda pid: _capture(world, pid),
                forget=lambda: _capture(world, None)))
        s.attached = attached
        s._exit_wait = 0.3
        s._settle = 0.01
        s.start(ready_timeout=5)
        sessions.append(s)
        return s

    yield _make
    for s in sessions:
        s.stop()


def call(s, name, **kwargs):
    box, done = {}, threading.Event()
    s.submit("r", name, kwargs, lambda m: (box.update(m), done.set()))
    assert done.wait(5)
    return box


def wait_released(s):
    end = time.monotonic() + 5
    while s._released is None or s.instance is not None:
        assert time.monotonic() < end, "never released"
        time.sleep(0.01)
    time.sleep(0.05)


def test_idle_session_drops_every_reference_and_the_pid(make, world):
    s = make()
    call(s, "touch")
    wait_released(s)
    assert world.held() == 0            # nothing keeps Origin "controlled"
    assert s.pid is None and world.captured is None
    assert world.watchdogs == []        # must not dismiss the user's Save prompt
    assert world.apps[0].running


def test_next_call_returns_to_the_same_origin(make, world):
    s = make()
    wait_released(s)
    r = call(s, "touch")
    assert (r["ok"], r["result"]) == (True, "7000")
    assert "notice" not in r
    assert len(world.apps) == 1
    assert s.pid == 7000 and world.captured == 7000
    assert world.watchdogs == [7000]


def test_can_release_again_after_reconnecting(make, world):
    s = make()
    for _ in range(2):
        wait_released(s)
        assert call(s, "touch")["ok"]
    wait_released(s)
    assert world.held() == 0


def test_window_closed_by_user_relaunches_reopens_and_says_so(make, world, tmp_path):
    proj = tmp_path / "p.opju"
    proj.write_bytes(b"x")
    s = make()
    call(s, "remember", path=str(proj))
    wait_released(s)
    world.apps[0].running = False
    r = call(s, "touch")
    assert r["result"] == "7001"
    assert world.apps[1].loaded == [str(proj)]
    assert "closed" in r["notice"] and str(proj) in r["notice"]
    assert "notice" not in call(s, "touch")


def test_window_closed_by_user_is_not_relaunched_without_need(make, world):
    s = make()
    wait_released(s)
    world.apps[0].running = False
    assert call(s, "no_origin")["ok"]
    assert len(world.apps) == 1


def test_wrong_origin_is_refused_and_released_then_retry_works(make, world):
    s = make()
    wait_released(s)
    world.connect_to = App(9999)        # the user's own window answers
    r = call(s, "touch")
    assert r["ok"] is False and "7000" in r["error"]
    assert world.held() == 0
    assert len(world.apps) == 1         # no second copy of the project opened
    world.connect_to = None
    assert call(s, "touch")["result"] == "7000"


@pytest.mark.parametrize("why", ["other", "attached", "no_pid", "disabled"])
def test_not_released_when_unsafe_or_off(make, world, why):
    world.other_open = why == "other"
    s = make(attached=why == "attached", idle=0 if why == "disabled" else IDLE,
             **({"get_pid": lambda i: None} if why == "no_pid" else {}))
    time.sleep(IDLE * 3)
    assert s._released is None and world.held() == 1


def test_released_once_the_other_origin_is_gone(make, world):
    world.other_open = True
    s = make()
    time.sleep(IDLE * 2)
    world.other_open = False
    wait_released(s)


def test_calls_keep_postponing_the_release(make, world):
    s = make(idle=0.5)
    for _ in range(8):
        time.sleep(0.1)
        call(s, "no_origin")
        assert s._released is None


def test_autosaves_before_release_and_not_while_released(make, world, tmp_path):
    proj = tmp_path / "p.opju"
    proj.write_bytes(b"x")
    s = make(policy=AutosavePolicy())
    call(s, "remember", path=str(proj))
    call(s, "create_worksheet")
    wait_released(s)
    assert world.apps[0].saves == [str(proj)]
    s.submit_snapshot()
    time.sleep(0.05)
    assert len(world.apps) == 1 and s._released is not None


def test_call_during_origin_shutdown_counts_as_closed(make, world):
    s = make()
    wait_released(s)
    world.connect_to = App(9999)        # the exiting Origin no longer answers
    threading.Timer(0.1, lambda: setattr(world.apps[0], "running", False)).start()
    r = call(s, "touch")
    assert r["result"] == "7001" and "closed" in r["notice"]


REFUSED = {"title": "OriginPro 2018", "dismissed": True, "close_refused": True}


def test_pressing_x_releases_at_once_even_with_idle_release_off(make, world):
    world.other_open = True
    s = make(idle=0)
    s.record_dialog_event(dict(REFUSED))
    wait_released(s)
    assert world.held() == 0 and world.watchdogs == []
    assert call(s, "touch")["result"] == "7000"     # not closed after all


def test_pressing_x_retries_while_the_message_still_blocks_com(make, world, monkeypatch):
    s = make(idle=0)
    fails = iter([True, True])
    real = Proxy.Execute

    def busy(self, script):
        if next(fails, False):
            raise OSError("call was rejected by callee")
        return real(self, script)

    monkeypatch.setattr(Proxy, "Execute", busy)
    s.record_dialog_event(dict(REFUSED))
    wait_released(s)


def test_pressing_x_waits_until_the_message_is_gone(make, world):
    s = make(idle=0)
    up = [True]
    world.dialog_open = lambda: up[0]
    s.record_dialog_event(dict(REFUSED))
    time.sleep(0.3)
    assert s._released is None and world.held() == 1
    up[0] = False
    wait_released(s)


def test_other_dialogs_do_not_release(make, world):
    s = make(idle=0)
    s.record_dialog_event({"title": "Import", "dismissed": True})
    time.sleep(0.1)
    assert s._released is None


def test_pressing_x_does_not_autosave(make, world, tmp_path):
    proj = tmp_path / "p.opju"
    proj.write_bytes(b"x")
    s = make(idle=0, policy=AutosavePolicy())
    call(s, "remember", path=str(proj))
    call(s, "create_worksheet")
    s.record_dialog_event(dict(REFUSED))
    wait_released(s)
    assert world.apps[0].saves == []


@pytest.mark.parametrize("text, refused", [
    ("OK\nOrigin cannot be closed because it is being controlled by another application", True),
    ("Yes\nNo\nSave changes to UNTITLED?", False),
    ("", False),
])
def test_watchdog_recognizes_the_refusal(text, refused):
    events = []
    wd = d.DialogWatchdog(1, events.append, find_dialogs=lambda pid: [11],
                          get_title=lambda h: "OriginPro 2018", close=lambda h: None,
                          autodismiss=True, get_text=lambda h: text)
    wd.poll_once()
    assert bool(events[0].get("close_refused")) is refused


def test_session_end_reconnects_to_close_an_empty_origin(make, world, monkeypatch):
    s = make()
    wait_released(s)
    seen = []
    monkeypatch.setattr(s, "_close_if_empty", lambda: seen.append(s.pid))
    done = threading.Event()
    s.submit_reap("unused", None, done.set)
    assert done.wait(5)
    assert seen == [7000]


def test_env(monkeypatch):
    monkeypatch.delenv("ORIGIN_PRO_MCP_IDLE_RELEASE", raising=False)
    assert d._idle_release_from_env() == 120.0
    for raw, want in (("off", 0), ("0", 0), ("30", 30), ("junk", 120), ("-5", 0)):
        monkeypatch.setenv("ORIGIN_PRO_MCP_IDLE_RELEASE", raw)
        assert d._idle_release_from_env() == want


def test_only_the_real_factory_gets_a_reconnector():
    assert d.resolve_reconnector(FakeOrigin) is None
    assert d.resolve_reconnector(d._real_origin_factory) is not None
