"""A failing COM connection must not pile up Origin windows.

Seen with Origin 2018: calls to a running Origin failed with "the interface is
unknown" (0x800706B5), and every failure opened one more Origin. A new Origin is
launched only once the old process is gone, and one that does not answer is
ended again. No real process is touched: PID, liveness and kill are faked.
"""
import gc
import sys
import threading
import types
import weakref

import pytest

from fakes import FakeOrigin
from origin_pro_mcp import daemon, origin_connection as oc
from origin_pro_mcp.daemon import Session


class Origin(FakeOrigin):
    def __init__(self, pid, answers):
        super().__init__()
        self.pid = pid
        self.answers = answers
        self.running = True
        self.exit_calls = 0

    @property
    def Visible(self):
        if not self.answers:
            raise OSError(-2147023179, "The interface is unknown.")
        return True

    def Exit(self):  # ignored while a client is connected, as in Origin 2018
        self.exit_calls += 1


class World:
    """Every Origin the session launched; ``answers`` applies to new ones."""

    def __init__(self):
        self.made = []
        self.answers = True
        self.known_pids = True

    def factory(self):
        self.made.append(Origin(7000 + len(self.made), self.answers))
        return self.made[-1]

    def find(self, pid):
        return next(o for o in self.made if o.pid == pid)

    def kill(self, pid):
        self.find(pid).running = False

    def session(self, **kwargs):
        return Session("s", self.factory, {"touch": lambda: oc.get_origin().pid},
                       get_pid=lambda o: o.pid if self.known_pids else None,
                       terminate_process=self.kill,
                       process_running=lambda pid: self.find(pid).running, **kwargs)

    @property
    def windows(self):
        return [o.pid for o in self.made if o.running]


@pytest.fixture
def world(monkeypatch):
    monkeypatch.setattr(oc, "UNREACHABLE_WAIT", 0.0)
    return World()


@pytest.fixture
def session(world):
    s = world.session()
    s.start(ready_timeout=5)
    yield s
    for o in world.made:
        o.answers = True
    s.stop()


def call(session):
    done, box = threading.Event(), {}
    session.submit("r", "touch", {}, lambda r: (box.update(r), done.set()))
    assert done.wait(20), "tool call did not finish"
    return box


def test_unreachable_but_running_origin_opens_no_window(world, session):
    world.made[0].answers = False
    for _ in range(3):
        box = call(session)
        assert box["ok"] is False
        assert "OriginUnreachableError" in box["error"]
    assert world.windows == [7000]
    assert world.made[0].exit_calls == 0  # it may hold unsaved work


def test_same_origin_is_used_again_once_it_answers(world, session):
    world.made[0].answers = False
    assert call(session)["ok"] is False
    world.made[0].answers = True
    assert call(session)["result"] == "7000"
    assert len(world.made) == 1


def test_waits_for_a_closing_origin_and_then_relaunches(world, session, monkeypatch):
    monkeypatch.setattr(oc, "UNREACHABLE_WAIT", 15.0)
    world.made[0].answers = False
    threading.Timer(1.5, world.kill, [7000]).start()
    assert call(session)["result"] == "7001"
    assert world.windows == [7001]


def test_relaunched_origin_that_does_not_answer_is_ended(world, session):
    world.made[0].answers = False
    world.kill(7000)
    world.answers = False
    for _ in range(3):
        assert "OriginUnreachableError" in call(session)["error"]
    assert world.windows == []
    world.answers = True
    assert call(session)["ok"] is True
    assert len(world.windows) == 1


def test_first_origin_that_does_not_answer_is_ended(world):
    world.answers = False
    with pytest.raises(oc.OriginUnreachableError):
        world.session().start(ready_timeout=5)
    assert len(world.made) == 1
    assert world.windows == []


def test_unknown_pid_is_asked_to_exit_but_never_killed(world):
    world.answers = world.known_pids = False
    with pytest.raises(oc.OriginUnreachableError):
        world.session().start(ready_timeout=5)
    assert world.made[0].exit_calls == 1
    assert world.windows == [7000]


def test_users_own_origin_is_never_ended(world):
    world.answers = False
    world.known_pids = False  # as in attach mode
    s = world.session()
    s.attached = True
    s.start(ready_timeout=5)
    try:
        assert world.windows == [7000]
        call(s)  # connects again
        assert [o.exit_calls for o in world.made] == [0, 0]
        assert world.windows == [7000, 7001]
    finally:
        world.made[0].answers = True
        s.stop()


def test_origin_reference_is_dropped_before_com_is_uninitialized(monkeypatch):
    alive_at_uninit = []
    refs = []

    def factory():
        origin = FakeOrigin()
        refs.append(weakref.ref(origin))
        return origin

    monkeypatch.setattr(Session, "_com_initialize", staticmethod(lambda: True))
    monkeypatch.setattr(Session, "_com_uninitialize", staticmethod(
        lambda: alive_at_uninit.append(refs[0]() is not None)))
    s = Session("s", factory, {})
    s.start(ready_timeout=5)
    done = threading.Event()
    s.submit_reap(".", None, on_done=done.set)
    assert done.wait(5)
    s._thread.join(5)
    gc.collect()
    assert alive_at_uninit == [False]


@pytest.mark.parametrize("new, expected", [({11}, 11), ({11, 12}, None)])
def test_pid_is_unknown_when_two_origins_appeared(monkeypatch, new, expected):
    scans = iter([{1}, {1} | new])
    client = types.ModuleType("win32com.client")
    client.DispatchEx = lambda _progid: types.SimpleNamespace(Visible=0)
    package = types.ModuleType("win32com")
    package.client = client
    monkeypatch.setitem(sys.modules, "win32com", package)
    monkeypatch.setitem(sys.modules, "win32com.client", client)
    monkeypatch.setattr(daemon.origin_install, "require_origin", lambda: None)
    monkeypatch.setattr(daemon, "_origin_process_pids", lambda: next(scans))
    monkeypatch.setattr(daemon, "record_spawned_pid", lambda pid: None)
    daemon._real_origin_factory()
    assert daemon._real_origin_get_pid(None) == expected
