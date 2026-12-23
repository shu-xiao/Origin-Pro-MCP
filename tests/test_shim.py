"""Rigorous, COM-free shim tests.

Two daemon lanes are exercised, both on WSL:

* an *in-process* :class:`Daemon` started with an injected :class:`FakeOrigin`
  factory over real loopback sockets (connect-existing / forward / reconnect /
  heartbeat), exactly like ``test_daemon.py``;
* the *auto-spawn* lane drives ``ensure_daemon`` to spawn a detached
  ``python -m origin_pro_mcp.daemon`` process whose in-package fake origin is
  selected via ``ORIGIN_PRO_MCP_FAKE_ORIGIN=1`` — proving the spawn path end to
  end without COM.
"""
from __future__ import annotations

import inspect
import os
import socket
import threading
import time

import pytest

from fakes import FakeOrigin

from origin_pro_mcp import shim
from origin_pro_mcp.daemon import Daemon, default_terminate_process, read_lockfile, write_lockfile


# --------------------------------------------------------------------------- #
# Helpers / fixtures                                                           #
# --------------------------------------------------------------------------- #


class FakeFactory:
    """Hands out a fresh FakeOrigin (with a unique fake pid) on each call."""

    def __init__(self):
        self.created: list[FakeOrigin] = []
        self._next_pid = 80000
        self._lock = threading.Lock()

    def __call__(self) -> FakeOrigin:
        with self._lock:
            fake = FakeOrigin()
            fake.fake_pid = self._next_pid
            self._next_pid += 1
            self.created.append(fake)
            return fake

    @staticmethod
    def get_pid(instance) -> int:
        return instance.fake_pid


def _real_registry() -> dict:
    from origin_pro_mcp import server  # noqa: F401 — registers all tools
    from origin_pro_mcp.app import mcp

    return {name: tool.fn for name, tool in mcp._tool_manager._tools.items()}


@pytest.fixture
def in_process_daemon(tmp_path):
    """Factory that starts (and tears down) in-process daemons on one lockfile."""
    daemons: list[Daemon] = []
    lockfile = str(tmp_path / "daemon.json")

    def make(max_size: int = 3):
        factory = FakeFactory()
        daemon = Daemon()
        ok = daemon.start(
            origin_factory=factory,
            registry=_real_registry(),
            max_size=max_size,
            host="127.0.0.1",
            port=0,
            get_pid=FakeFactory.get_pid,
            lockfile_path=lockfile,
        )
        assert ok is True
        daemons.append(daemon)
        return daemon, factory, lockfile

    try:
        yield make
    finally:
        for daemon in daemons:
            daemon.stop()


def _forwarder(client: shim.ShimClient, name: str):
    server = shim.build_shim_server(client)
    return server._tool_manager._tools[name].fn


def _kill_lockfile_daemon(lockfile: str) -> None:
    try:
        data = read_lockfile(lockfile)
    except (OSError, ValueError):
        return
    pids = [data.get("pid"), *list(data.get("child_pids", []))]
    for pid in pids:
        if not pid:
            continue
        try:
            # SIGKILL on POSIX, TerminateProcess on Windows (no SIGKILL there).
            default_terminate_process(int(pid))
        except (OSError, ProcessLookupError):
            pass


# --------------------------------------------------------------------------- #
# SCHEMA EQUALITY — all 37 tools                                               #
# --------------------------------------------------------------------------- #


def test_shim_schema_is_byte_identical_for_all_tools():
    from origin_pro_mcp import server  # noqa: F401 — registers all tools
    from origin_pro_mcp.app import mcp as real_mcp
    from origin_pro_mcp.skills import compact_schemas

    compact_schemas(real_mcp)  # as app.main() does before it serves
    real_tools = real_mcp._tool_manager._tools
    # A client that never connects (heartbeat off) — schema build is offline.
    client = shim.ShimClient(heartbeat_interval=0)
    shim_server = shim.build_shim_server(client)
    shim_tools = shim_server._tool_manager._tools

    # Same exact set of tool names, and exactly 46 of them: 44 Origin
    # forwarders (incl. close_origin) + list_skills + get_skill (skill tools are served locally by
    # the shim, not forwarded, but must still be schema-identical to the
    # in-process server).
    assert set(shim_tools) == set(real_tools)
    assert len(shim_tools) == 46

    for name, real in real_tools.items():
        fwd = shim_tools[name].fn
        assert inspect.signature(fwd) == inspect.signature(real.fn), name
        assert fwd.__doc__ == real.fn.__doc__, name
        assert fwd.__name__ == real.fn.__name__, name
        # The registered JSON input schema must be byte-identical.
        assert shim_tools[name].parameters == real.parameters, name
        assert shim_tools[name].description == real.description, name


# --------------------------------------------------------------------------- #
# END-TO-END FORWARD (in-process daemon, fake factory)                        #
# --------------------------------------------------------------------------- #


def test_forward_round_trips_to_fake_origin(in_process_daemon):
    _daemon, factory, lockfile = in_process_daemon(max_size=3)
    client = shim.ShimClient(lockfile_path=lockfile, heartbeat_interval=0,
                             call_timeout=5.0, allow_spawn=False)
    run = _forwarder(client, "run_labtalk")
    try:
        result = run(script="myvar = 7;")
        assert "Executed successfully" in result
        assert result.endswith("myvar = 7;")
        # The session's OWN FakeOrigin recorded the command (forward -> daemon
        # -> session worker -> real tool body -> fake).
        assert len(factory.created) == 1
        assert factory.created[0].executed == ["myvar = 7;"]
    finally:
        client.close()


def test_forward_surfaces_tool_errors(in_process_daemon):
    _daemon, _factory, lockfile = in_process_daemon(max_size=3)
    client = shim.ShimClient(lockfile_path=lockfile, heartbeat_interval=0,
                             call_timeout=5.0, allow_spawn=False)
    run = _forwarder(client, "run_labtalk")
    try:
        # A gated token without confirm is NOT executed -> actionable message.
        result = run(script="doc -s;")
        assert "NOT EXECUTED" in result
    finally:
        client.close()


# --------------------------------------------------------------------------- #
# AUTO-SPAWN (detached daemon, env-var fake seam)                             #
# --------------------------------------------------------------------------- #


def test_ensure_daemon_auto_spawns_and_reuses(tmp_path, monkeypatch):
    lockfile = str(tmp_path / "daemon.json")
    monkeypatch.setenv("ORIGIN_PRO_MCP_FAKE_ORIGIN", "1")
    assert not os.path.exists(lockfile)

    try:
        host, port, token = shim.ensure_daemon(lockfile, spawn_timeout=25.0)
        assert os.path.exists(lockfile)
        data = read_lockfile(lockfile)
        assert (host, port, token) == ("127.0.0.1", data["port"], data["token"])

        # A real forward over the spawned daemon succeeds.
        client = shim.ShimClient(lockfile_path=lockfile, heartbeat_interval=0,
                                 call_timeout=5.0, allow_spawn=False)
        try:
            run = _forwarder(client, "run_labtalk")
            assert "Executed successfully" in run(script="spawned = 1;")
        finally:
            client.close()

        # A SECOND ensure reuses the same daemon — no second spawn.
        host2, port2, token2 = shim.ensure_daemon(lockfile, spawn=False)
        assert (host2, port2, token2) == (host, port, token)
        assert read_lockfile(lockfile)["pid"] == data["pid"]
    finally:
        _kill_lockfile_daemon(lockfile)


def test_no_spawn_env_suppresses_autospawn(tmp_path, monkeypatch):
    """ORIGIN_PRO_MCP_NO_SPAWN keeps a killed daemon stopped: ensure_daemon
    refuses to auto-respawn and returns an actionable error instead."""
    lockfile = str(tmp_path / "daemon.json")
    monkeypatch.setenv("ORIGIN_PRO_MCP_NO_SPAWN", "1")
    assert not os.path.exists(lockfile)
    with pytest.raises(RuntimeError, match="auto-spawn is disabled"):
        shim.ensure_daemon(lockfile)  # spawn defaults True, but env forces off
    assert not os.path.exists(lockfile)  # nothing was spawned


# --------------------------------------------------------------------------- #
# RECONNECT / NO-HANG                                                          #
# --------------------------------------------------------------------------- #


def test_reconnect_failure_raises_actionable_error_no_hang(in_process_daemon):
    daemon, _factory, lockfile = in_process_daemon(max_size=3)
    client = shim.ShimClient(lockfile_path=lockfile, heartbeat_interval=0,
                             call_timeout=2.0, allow_spawn=False)
    run = _forwarder(client, "run_labtalk")
    try:
        assert "Executed successfully" in run(script="a = 1;")

        # Kill the daemon mid-session (removes the lockfile too).
        daemon.stop()

        started = time.monotonic()
        with pytest.raises(RuntimeError) as exc:
            run(script="b = 2;")
        elapsed = time.monotonic() - started
        assert elapsed < 10.0, f"call hung for {elapsed:.1f}s"
        # The message is actionable, not a bare socket error.
        assert "Origin daemon" in str(exc.value)
    finally:
        client.close()


def test_reconnect_succeeds_after_daemon_restart(in_process_daemon):
    daemon, _factory, lockfile = in_process_daemon(max_size=3)
    client = shim.ShimClient(lockfile_path=lockfile, heartbeat_interval=0,
                             call_timeout=2.0, allow_spawn=False)
    run = _forwarder(client, "run_labtalk")
    try:
        run(script="a = 1;")
        daemon.stop()

        # A fresh daemon on the same lockfile path -> the next call reconnects.
        _daemon2, factory2, _lockfile = in_process_daemon(max_size=3)
        result = run(script="b = 2;")
        assert "Executed successfully" in result
        assert any("b = 2;" in e
                   for f in factory2.created for e in f.executed)
    finally:
        client.close()


# --------------------------------------------------------------------------- #
# HEARTBEAT NON-CORRUPTION                                                     #
# --------------------------------------------------------------------------- #


def test_concurrent_forwards_with_heartbeats_correlate(in_process_daemon):
    _daemon, _factory, lockfile = in_process_daemon(max_size=3)
    # Aggressive heartbeats fire continuously during the forwards.
    client = shim.ShimClient(lockfile_path=lockfile, heartbeat_interval=0.01,
                             call_timeout=10.0, allow_spawn=False)
    run = _forwarder(client, "run_labtalk")

    results: dict[int, str] = {}
    errors: list = []
    lock = threading.Lock()

    def worker(i: int):
        try:
            r = run(script=f"hb{i} = {i};")
            with lock:
                results[i] = r
        except Exception as exc:  # pragma: no cover - failure path
            with lock:
                errors.append((i, exc))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(24)]
    try:
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=20.0)
        assert not any(t.is_alive() for t in threads), "a forward hung"
        assert not errors, errors
        assert len(results) == 24
        # Each forward got back ITS OWN response (correct request_id correlation
        # despite heartbeats sharing the socket).
        for i, r in results.items():
            assert r.endswith(f"hb{i} = {i};"), (i, r)
    finally:
        client.close()


# --------------------------------------------------------------------------- #
# ROBUSTNESS — the shim routes its registry through the guarded accessor       #
# --------------------------------------------------------------------------- #


def test_shim_registry_fails_loud_on_renamed_internals(monkeypatch):
    """shim._real_registry must raise (not return {}) if FastMCP relocates its
    private tool registry, so the shim never comes up forwarding zero tools."""
    import origin_pro_mcp.app as app_mod
    import origin_pro_mcp.shim as shim_mod

    class RenamedInternals:  # no ``_tool_manager``
        pass

    # _real_registry re-imports app.mcp at call time, so patching it here takes.
    monkeypatch.setattr(app_mod, "mcp", RenamedInternals())
    with pytest.raises(RuntimeError):
        shim_mod._real_registry()


# --------------------------------------------------------------------------- #
# A CALL IS NEVER RUN TWICE                                                    #
# --------------------------------------------------------------------------- #


class _ScriptedConn:
    """Records what is sent; ``reply`` is an exception or a result."""

    def __init__(self, reply="ok", closed=False, send_error=None):
        self.reply, self.closed, self.send_error = reply, closed, send_error
        self.sent, self.timeouts, self.was_closed = [], [], False

    def settimeout(self, value):
        self.timeouts.append(value)

    def peer_closed(self):
        return self.closed

    def send_frame(self, frame):
        if self.send_error:
            raise self.send_error
        self.sent.append(frame)

    def recv_frame(self):
        if isinstance(self.reply, Exception):
            raise self.reply
        return {"type": "response", "request_id": self.sent[-1]["request_id"],
                "ok": True, "result": self.reply}

    def close(self):
        self.was_closed = True


def _scripted_client(monkeypatch, *conns):
    queue = list(conns)
    monkeypatch.setattr(shim, "ensure_daemon", lambda *a, **k: ("h", 1, "t"))
    monkeypatch.setattr(shim.transport, "connect", lambda *a, **k: queue.pop(0))
    return shim.ShimClient(heartbeat_interval=0, call_timeout=1.0)


@pytest.mark.parametrize("failure", [
    TimeoutError("timed out"), ConnectionResetError("reset"), shim.FrameError("cut"),
])
def test_call_is_not_sent_again_once_sent(monkeypatch, failure):
    first, second = _ScriptedConn(failure), _ScriptedConn()
    client = _scripted_client(monkeypatch, first, second)
    with pytest.raises(RuntimeError, match="before calling it again"):
        client.call("import_data", {"file_path": "a.csv"})
    assert len(first.sent) == 1
    assert second.sent == []
    # Closing after a timeout would end the session of a call still running.
    assert first.was_closed is not isinstance(failure, TimeoutError)


@pytest.mark.parametrize("dead", [
    {"closed": True}, {"send_error": BrokenPipeError("gone")},
])
def test_call_that_was_never_sent_reconnects(monkeypatch, dead):
    second = _ScriptedConn("done")
    client = _scripted_client(monkeypatch, _ScriptedConn(**dead), second)
    assert client.call("import_data", {}) == "done"
    assert len(second.sent) == 1


def test_run_labtalk_timeout_extends_the_wait(monkeypatch):
    monkeypatch.setenv("ORIGIN_PRO_MCP_DISPATCH_TIMEOUT", "10")
    monkeypatch.setenv("ORIGIN_PRO_MCP_DISPATCH_KILL_GRACE", "20")
    conn = _ScriptedConn()
    client = _scripted_client(monkeypatch, conn)
    client.call("run_labtalk", {"script": "a=1;", "timeout": 600})
    assert conn.timeouts[-1] == 635
    client.call("run_labtalk", {"script": "a=1;"})
    assert conn.timeouts[-1] == 45


# --------------------------------------------------------------------------- #
# DISCOVERY AND SPAWN                                                          #
# --------------------------------------------------------------------------- #


def test_lockfile_pointing_at_another_program_is_ignored(tmp_path):
    lockfile = str(tmp_path / "daemon.json")
    with socket.create_server(("127.0.0.1", 0)) as other:  # accepts, says nothing
        port = other.getsockname()[1]
        write_lockfile(lockfile, port=port, token="t", pid=1, child_pids=[])
        assert shim._try_existing(lockfile, connect_timeout=0.2) is None


def test_running_daemon_answers_the_probe(in_process_daemon):
    daemon, _factory, lockfile = in_process_daemon()
    assert shim._try_existing(lockfile, 2.0) == ("127.0.0.1", daemon.port, daemon.token)


def test_daemon_does_not_start_in_the_temp_folder(tmp_path, monkeypatch):
    started = {}
    monkeypatch.setattr(shim.subprocess, "Popen", lambda args, **kw: started.update(kw))
    monkeypatch.setattr(shim, "_in_job_object", lambda: False)
    folder = tmp_path / "private"
    shim._spawn_daemon(str(folder / "daemon.json"))
    assert started["cwd"] == str(folder) and folder.is_dir()
    assert started["env"]["PYTHONSAFEPATH"] == "1"


def test_calls_carry_the_clients_write_limit(monkeypatch):
    monkeypatch.setenv("ORIGIN_PRO_MCP_ALLOWED_ROOTS", "C:\\out")
    conn = _ScriptedConn()
    _scripted_client(monkeypatch, conn).call("save_project", {})
    assert conn.sent[0]["allowed_roots"] == "C:\\out"


def test_lockfile_setting_is_used_to_find_the_daemon(tmp_path, monkeypatch):
    seen = []
    lockfile = str(tmp_path / "other.json")
    monkeypatch.setenv("ORIGIN_PRO_MCP_LOCKFILE", lockfile)
    monkeypatch.setattr(shim, "_try_existing",
                        lambda path, timeout: seen.append(path) or ("h", 1, "t"))
    assert shim.ensure_daemon() == ("h", 1, "t")
    assert seen == [lockfile]
