"""A computer without Origin gets one clear error and nothing is started."""
import sys
import types

import pytest

from origin_pro_mcp import daemon, origin_connection, origin_install, shim
from origin_pro_mcp.origin_install import (
    OriginLaunchError,
    OriginNotInstalledError,
    OriginVersionError,
)
from test_origin_image_names import QUOTED, SHORT_83, _fake_winreg


@pytest.fixture
def windows(monkeypatch):
    """Pretend to be Windows with the given registry; no Origin by default."""
    def _set(progids=None, servers=None):
        reg = _fake_winreg(progids or {}, servers or {})
        monkeypatch.setitem(sys.modules, "winreg", reg)
        return reg

    monkeypatch.setattr(origin_install.sys, "platform", "win32")
    monkeypatch.delenv("ORIGIN_PRO_MCP_FAKE_ORIGIN", raising=False)
    monkeypatch.delenv("ORIGIN_PRO_MCP_ORIGIN_FACTORY", raising=False)
    _set()
    return _set


@pytest.fixture
def no_file(monkeypatch):
    def _stat(path, *_a, **_k):
        raise FileNotFoundError(path)

    monkeypatch.setattr(origin_install, "os", types.SimpleNamespace(
        path=origin_install.os.path, environ=origin_install.os.environ, stat=_stat))


# --- the check itself ------------------------------------------------------ #


def test_not_registered_is_not_installed(windows):
    with pytest.raises(OriginNotInstalledError, match="not installed on this computer"):
        origin_install.require_origin()


def test_not_windows_says_so(monkeypatch):
    monkeypatch.setattr(origin_install.sys, "platform", "linux")
    with pytest.raises(OriginNotInstalledError, match="only runs on Windows"):
        origin_install.require_origin()


@pytest.mark.parametrize("command", [SHORT_83, SHORT_83 + " -Embedding", QUOTED])
def test_leftover_registration_of_removed_origin(windows, no_file, command):
    windows({"Origin.Application": "{A}"}, {"{A}": command})
    with pytest.raises(OriginNotInstalledError, match="no longer exists"):
        origin_install.require_origin()


def test_installed_origin_passes(windows, monkeypatch):
    windows({"Origin.Application": "{A}"}, {"{A}": QUOTED})
    monkeypatch.setattr(origin_install, "_is_missing", lambda _c: False)
    origin_install.require_origin()


def test_one_working_registration_is_enough(windows, monkeypatch):
    windows({"Origin.Application": "{A}", "Origin.ApplicationSI": "{B}"},
            {"{A}": SHORT_83, "{B}": QUOTED})
    monkeypatch.setattr(origin_install, "_is_missing", lambda c: c == SHORT_83)
    origin_install.require_origin()


@pytest.mark.parametrize("command", ["", "Origin64.exe", r"C:\Origin\launcher"])
def test_unclear_command_is_not_called_missing(windows, no_file, command):
    windows({"Origin.Application": "{A}"}, {"{A}": command})
    origin_install.require_origin()


def test_unreadable_program_is_not_called_missing(windows, monkeypatch):
    windows({"Origin.Application": "{A}"}, {"{A}": QUOTED})

    def denied(path, *_a, **_k):
        raise PermissionError(path)

    monkeypatch.setattr(origin_install, "os", types.SimpleNamespace(
        path=origin_install.os.path, environ=origin_install.os.environ, stat=denied))
    origin_install.require_origin()


def test_unreadable_registry_lets_the_launch_decide(windows):
    reg = windows()

    def denied(*_a, **_k):
        raise PermissionError("access denied")

    reg.OpenKey = denied
    origin_install.require_origin()


def test_com_not_registered_error_is_explained():
    with pytest.raises(OriginNotInstalledError, match="0x800401f3"):
        with origin_install.explain_launch_failure():
            raise RuntimeError(-2147221005, "Invalid class string", None, None)


def test_other_errors_pass_through():
    with pytest.raises(ValueError, match="a bug"):
        with origin_install.explain_launch_failure():
            raise ValueError("a bug")


# --- installed, but the wrong version or not starting ---------------------- #


@pytest.fixture
def installed(windows, monkeypatch):
    """An installed Origin whose program reports the given version."""
    def _set(version):
        windows({"Origin.Application": "{A}"}, {"{A}": QUOTED})
        monkeypatch.setattr(origin_install, "_is_missing", lambda _c: False)
        monkeypatch.setattr(origin_install, "_file_version", lambda _p: version)

    return _set


def test_too_old_is_not_reported_as_missing(installed):
    installed((7, 5))
    with pytest.raises(OriginVersionError, match=r"Origin 7\.5 is installed.*too old"):
        origin_install.require_origin()


@pytest.mark.parametrize("version", [(8, 0), (9, 5), (10, 2), (1, 0), None])
def test_other_versions_may_run(installed, version):
    installed(version)
    origin_install.require_origin()


@pytest.mark.parametrize("version", [(9, 5), (9, 7), None])
def test_tested_or_unknown_version_gets_no_note(installed, version):
    installed(version)
    assert origin_install.version_note() is None


def test_untested_version_gets_a_note(installed):
    installed((10, 2))
    note = origin_install.version_note()
    assert "Origin 2025 (10.2)" in note and ".opju" not in note
    installed((9, 3))
    note = origin_install.version_note()
    assert "Origin 2016 (9.3)" in note and "use .opj" in note


@pytest.mark.parametrize("version, name", [
    ((8, 6), "Origin 8.6"), ((9, 1), "Origin 9.1"), ((9, 2), "Origin 2015 (9.2)"),
    ((9, 5), "Origin 2018 (9.5)"), ((9, 9), "Origin 2022 (9.9)"),
    ((10, 0), "Origin 2023 (10.0)"), ((10, 4), "Origin 2027 (10.4)"),
])
def test_release_names(version, name):
    assert origin_install.version_name(version) == name


@pytest.mark.parametrize("minor, expected", [(5, 5), (50, 5), (20, 2), (0, 0)])
def test_file_version_minor(monkeypatch, minor, expected):
    api = types.ModuleType("win32api")
    api.GetFileVersionInfo = lambda _p, _q: {"FileVersionMS": (9 << 16) | minor}
    monkeypatch.setitem(sys.modules, "win32api", api)
    assert origin_install._file_version("x.exe") == (9, expected)


def test_failed_start_names_the_version(installed):
    installed((10, 2))
    with pytest.raises(OriginLaunchError) as err:
        with origin_install.explain_launch_failure():
            raise RuntimeError(-2146959355, "Server execution failed", None, None)
    text = str(err.value)
    assert "Origin 2025 (10.2) is installed" in text
    assert "0x80080005: Server execution failed" in text and "untested" in text


def test_daemon_passes_the_version_note_on_once(tmp_path):
    lockfile = str(tmp_path / "daemon.json")
    d = daemon.Daemon()
    assert d.start(origin_factory=object, registry={"ping": lambda: "pong"},
                   lockfile_path=lockfile, version_note=lambda: "Note: untested")
    client = shim.ShimClient(lockfile_path=lockfile, heartbeat_interval=0,
                             allow_spawn=False)
    try:
        assert client.call("ping", {}) == "pong\n\n[origin-mcp] Note: untested"
        assert client.call("ping", {}) == "pong"
    finally:
        client.close()
        d.stop()


@pytest.mark.skipif(sys.platform != "win32", reason="needs a real Windows program")
def test_reads_a_real_program_version():
    version = origin_install._file_version(sys.executable)
    assert version is not None and version[0] == 3


# --- where it is applied --------------------------------------------------- #


@pytest.fixture
def no_spawn(monkeypatch):
    def _spawn(*_a, **_k):
        raise AssertionError("a daemon was started on a computer without Origin")

    monkeypatch.setattr(shim, "_spawn_daemon", _spawn)


def test_tool_call_is_stopped_before_a_daemon_starts(windows, no_spawn, tmp_path):
    client = shim.ShimClient(lockfile_path=str(tmp_path / "daemon.json"),
                             heartbeat_interval=0)
    with pytest.raises(OriginNotInstalledError, match="not installed"):
        client.call("list_worksheets", {})
    assert list(tmp_path.iterdir()) == []


def test_installing_origin_needs_no_restart(windows, monkeypatch, tmp_path):
    spawned = []
    monkeypatch.setattr(shim, "_spawn_daemon", lambda *_a, **_k: spawned.append(1))
    monkeypatch.setattr(origin_install, "_is_missing", lambda _c: False)
    lockfile = str(tmp_path / "daemon.json")
    with pytest.raises(OriginNotInstalledError):
        shim.ensure_daemon(lockfile)
    windows({"Origin.Application": "{A}"}, {"{A}": QUOTED})
    with pytest.raises(RuntimeError, match="Timed out"):
        shim.ensure_daemon(lockfile, spawn_timeout=0.05)
    assert spawned == [1]


@pytest.mark.parametrize("factory", ["_real_origin_factory", "_attach_origin_factory"])
def test_daemon_factories_refuse(windows, factory):
    with pytest.raises(OriginNotInstalledError):
        getattr(daemon, factory)()


def test_running_daemon_reports_it_and_keeps_serving(windows, tmp_path):
    lockfile = str(tmp_path / "daemon.json")
    d = daemon.Daemon()
    assert d.start(origin_factory=daemon._real_origin_factory, registry={},
                   lockfile_path=lockfile)
    client = shim.ShimClient(lockfile_path=lockfile, heartbeat_interval=0,
                             allow_spawn=False)
    try:
        for _ in range(2):
            with pytest.raises(RuntimeError, match="Origin is not installed"):
                client.call("list_worksheets", {})
    finally:
        client.close()
        d.stop()


def test_in_process_server_refuses(windows, monkeypatch):
    com = types.ModuleType("win32com")
    com.client = types.ModuleType("win32com.client")
    monkeypatch.setitem(sys.modules, "win32com", com)
    monkeypatch.setitem(sys.modules, "win32com.client", com.client)
    monkeypatch.setitem(sys.modules, "pywintypes", types.ModuleType("pywintypes"))
    origin_connection.clear_session_origin()
    with pytest.raises(OriginNotInstalledError):
        origin_connection.get_origin()


@pytest.mark.skipif(sys.platform != "win32", reason="needs the real Windows registry")
def test_real_windows_without_origin(monkeypatch, no_spawn, tmp_path):
    """Runs for real on a Windows CI machine, which has no Origin."""
    if origin_install.registered_commands()[0]:
        pytest.skip("Origin is installed here")
    monkeypatch.delenv("ORIGIN_PRO_MCP_FAKE_ORIGIN", raising=False)
    monkeypatch.delenv("ORIGIN_PRO_MCP_ORIGIN_FACTORY", raising=False)
    with pytest.raises(OriginNotInstalledError, match="no registration"):
        shim.ensure_daemon(str(tmp_path / "daemon.json"))

    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    try:
        with pytest.raises(OriginNotInstalledError, match="COM error"):
            with origin_install.explain_launch_failure():
                win32com.client.DispatchEx("Origin.Application")
    finally:
        pythoncom.CoUninitialize()
