"""load_project warns when another program has the file locked, and a failed
save says who holds it. The Windows checks run against a real locked file."""
import os
import subprocess
import sys

import pytest

from origin_pro_mcp import winproc
from origin_pro_mcp.tools import project
from origin_pro_mcp.tools.project import load_project, save_project

OWN_PID = 4321
OTHER = (777, "Origin 2018")


@pytest.fixture
def blocked(monkeypatch):
    """Set what the Windows checks answer: ``blocked(kind, holders)``."""
    monkeypatch.setattr(project.time, "sleep", lambda _s: None)
    monkeypatch.setattr(project, "_session_origin_pid", lambda: OWN_PID)

    def answer(kind, holders=()):
        monkeypatch.setattr(winproc, "write_blocked", lambda _p: kind)
        monkeypatch.setattr(winproc, "file_holders", lambda _p: list(holders))

    return answer


@pytest.fixture
def study(tmp_path):
    path = tmp_path / "study.opju"
    path.write_bytes(b"DATA" * 1000)
    return str(path)


def test_load_warns_and_names_the_program(fake_origin, study, blocked):
    blocked("in_use", [OTHER])
    out = load_project(study)
    assert out.startswith(f"Loaded project: {study}")
    assert "WARNING" in out and "Origin 2018 (PID 777)" in out


def test_load_warns_when_the_program_is_unknown(fake_origin, study, blocked):
    blocked("in_use")
    assert "in use by another program" in load_project(study)


@pytest.mark.parametrize("kind", [None, "denied"])
def test_load_is_silent_when_not_in_use(fake_origin, study, blocked, kind):
    blocked(kind, [OTHER])
    assert "WARNING" not in load_project(study)


def test_load_ignores_a_lock_that_goes_away(fake_origin, study, blocked, monkeypatch):
    blocked("in_use", [OTHER])
    answers = iter(["in_use", None])
    monkeypatch.setattr(winproc, "write_blocked", lambda _p: next(answers))
    assert "WARNING" not in load_project(study)


def test_reload_does_not_blame_this_sessions_origin(fake_origin, study, blocked):
    blocked(None)
    load_project(study)
    blocked("in_use", [(OWN_PID, "Origin 2018")])
    assert "WARNING" not in load_project(study)
    blocked("in_use", [(OWN_PID, "Origin 2018"), OTHER])
    out = load_project(study)
    assert "PID 777" in out and str(OWN_PID) not in out


def test_reload_is_silent_when_own_pid_is_unknown(
        fake_origin, study, blocked, monkeypatch):
    blocked(None)
    load_project(study)
    monkeypatch.setattr(project, "_session_origin_pid", lambda: None)
    blocked("in_use", [OTHER])
    assert "WARNING" not in load_project(study)


def test_only_one_warning_with_a_ledger_collision(
        fake_origin, study, blocked, monkeypatch):
    monkeypatch.setattr(project, "check_project_collision",
                        lambda _p: "WARNING: from the ledger")
    blocked("in_use", [OTHER])
    out = load_project(study)
    assert out.count("WARNING") == 1 and "PID 777" in out
    blocked(None)
    assert "from the ledger" in load_project(study)


def test_failed_load_names_the_program(fake_origin, study, blocked):
    blocked("in_use", [OTHER])
    fake_origin.load_result = False
    with pytest.raises(ValueError, match=r"in use by Origin 2018 \(PID 777\)"):
        load_project(study)


@pytest.mark.parametrize("in_place", [True, False])
def test_failed_save_names_the_program(fake_origin, study, blocked, in_place):
    blocked("in_use", [OTHER])
    load_project(study)
    fake_origin.save_result = False
    with pytest.raises(ValueError, match="could not save") as err:
        save_project("" if in_place else study)
    assert "in use by Origin 2018 (PID 777)" in str(err.value)
    assert "new file" in str(err.value)


def test_failed_save_without_permission(fake_origin, study, blocked):
    load_project(study)
    blocked("denied")
    fake_origin.save_result = False
    with pytest.raises(ValueError, match="read-only or you have no permission") as err:
        save_project()
    assert "in use" not in str(err.value)


@pytest.mark.parametrize("holders", [[], [(OWN_PID, "Origin 2018")]])
def test_failed_save_does_not_guess(fake_origin, study, blocked, holders):
    load_project(study)
    blocked("in_use", holders)
    fake_origin.save_result = False
    with pytest.raises(ValueError, match="could not save") as err:
        save_project()
    assert "in use" not in str(err.value)


def test_a_failing_check_never_breaks_a_load(fake_origin, study, blocked, monkeypatch):
    blocked(None)

    def boom(_path):
        raise OSError("no such API")

    monkeypatch.setattr(winproc, "write_blocked", boom)
    assert load_project(study) == f"Loaded project: {study}"


# --- the real Windows checks ------------------------------------------------ #

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows file API")

# Holds argv[1] open, sharing reads only, until its stdin closes.
_HOLD = """
import ctypes, sys
from ctypes import wintypes
create = ctypes.WinDLL("kernel32").CreateFileW
create.restype = wintypes.HANDLE
create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                   ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
handle = create(sys.argv[1], 0x80000000, 1, None, 3, 0, None)
print("held" if handle != ctypes.c_void_p(-1).value else "failed", flush=True)
sys.stdin.read()
"""


@windows_only
def test_locked_file_is_traced_to_its_process(tmp_path):
    path = tmp_path / "圖 1.opju"
    path.write_bytes(b"DATA" * 1000)
    before = (path.read_bytes(), path.stat().st_mtime_ns)
    assert winproc.write_blocked(str(path)) is None
    # sys._base_executable: a venv's python.exe starts the real one as a child.
    holder = subprocess.Popen(
        [getattr(sys, "_base_executable", sys.executable), "-c", _HOLD, str(path)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        assert winproc.write_blocked(str(path)) == "in_use"
        assert holder.pid in [pid for pid, _name in winproc.file_holders(str(path))]
    finally:
        holder.communicate("")
    assert winproc.write_blocked(str(path)) is None
    assert winproc.file_holders(str(path)) == []
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before


@windows_only
def test_read_only_file_is_denied_not_in_use(tmp_path):
    path = tmp_path / "study.opju"
    path.write_bytes(b"DATA")
    os.chmod(path, 0o444)
    try:
        assert winproc.write_blocked(str(path)) == "denied"
    finally:
        os.chmod(path, 0o666)


def test_missing_file_is_not_blocked(tmp_path):
    assert winproc.write_blocked(str(tmp_path / "none.opju")) is None
