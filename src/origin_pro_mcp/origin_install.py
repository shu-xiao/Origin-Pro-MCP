"""Say clearly why Origin cannot be used: not installed, too old, or not starting.

Without this check the shim starts a daemon, the daemon tries to launch Origin,
and the user gets a raw COM error such as ``(-2147221005, 'Invalid class
string')``. The check reads Origin's COM registration, never starts anything,
and is repeated on every launch, so installing Origin needs no server restart.

It only blocks when Origin is clearly absent or clearly too old. Any doubt lets
the launch go ahead, so a working Origin is never refused. A version nobody has
tested runs, with a note to the agent.
"""
from __future__ import annotations

import contextlib
import ntpath
import os
import re
import sys
from typing import Optional

PROGIDS = ("Origin.Application", "Origin.ApplicationSI")

# COM errors that mean "there is no such program here".
_NOT_REGISTERED_HRESULTS = frozenset({
    -2147221005,  # CO_E_CLASSSTRING: the ProgID is unknown
    -2147221164,  # REGDB_E_CLASSNOTREG: the class is not registered
    -2147024894,  # ERROR_FILE_NOT_FOUND: the registered program is gone
    -2147024893,  # ERROR_PATH_NOT_FOUND
})

# OriginLab documents plotxy, which every graph tool relies on, as needing
# Origin 8 SR0: https://docs.originlab.com/x-function/ref/plotxy/
MINIMUM_VERSION = (8, 0)
# .opju projects came with Origin 2018:
# https://docs.originlab.com/quick-help/convert-opju-project-file-format-to-older-opj/
OPJU_VERSION = (9, 5)
TESTED_VERSIONS = ((9, 5), (9, 7))
_TESTED = "Origin 2018 (9.5) and Origin 2020 (9.7)"

_ADVICE = (
    "Nothing was started or changed, and retrying will not help. Tell the user "
    "that this server needs a Windows computer with a licensed Origin/OriginPro."
)


class OriginNotInstalledError(RuntimeError):
    """Origin cannot be launched because this computer does not have it."""


class OriginVersionError(RuntimeError):
    """Origin is installed, but its version is known not to work."""


class OriginLaunchError(RuntimeError):
    """Origin is installed, but Windows could not start or reach it."""


def _not_windows() -> OriginNotInstalledError:
    return OriginNotInstalledError(
        "Origin is not available on this computer: it only runs on Windows, and "
        f"this server is running on {sys.platform!r}. {_ADVICE}")


def _not_installed(detail: str) -> OriginNotInstalledError:
    return OriginNotInstalledError(
        f"Origin is not installed on this computer ({detail}). {_ADVICE} "
        "If Origin is installed here, run it once as administrator to register "
        "its Automation Server, then retry.")


def executable_from_command(command: str) -> str:
    """The program path in a ``LocalServer32`` command line."""
    command = command.strip()
    if command.startswith('"'):
        return command[1:].split('"', 1)[0]
    match = re.match(r"(.*?\.exe)(?=\s|$)", command, re.IGNORECASE)
    if match:
        return match.group(1)
    return command.split(" -", 1)[0].split(" /", 1)[0].strip()


def registered_commands() -> tuple[bool, list[str]]:
    """``(registered, commands)`` from Origin's COM registration.

    ``registered`` is False only when Windows says neither ProgID exists.
    ``commands`` holds the ``LocalServer32`` value of each ProgID that has one.
    Raises ``ImportError`` off Windows.
    """
    import winreg

    registered = False
    commands: list[str] = []
    views = (0, getattr(winreg, "KEY_WOW64_32KEY", 0), getattr(winreg, "KEY_WOW64_64KEY", 0))
    for progid in PROGIDS:
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid + "\\CLSID") as key:
                clsid = winreg.QueryValue(key, None)
        except FileNotFoundError:
            continue
        except OSError:
            registered = True  # unreadable is not the same as absent
            continue
        registered = True
        for view in views:
            try:
                with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,
                                    f"CLSID\\{clsid}\\LocalServer32", 0,
                                    winreg.KEY_READ | view) as key:
                    commands.append((winreg.QueryValue(key, None) or "").strip())
            except OSError:
                continue
            break
    return registered, commands


def _is_missing(command: str) -> bool:
    """True only if ``command`` names a full .exe path that does not exist."""
    exe = os.path.expandvars(executable_from_command(command))
    if not (ntpath.splitdrive(exe)[0] and ntpath.isabs(exe)
            and exe.lower().endswith(".exe")):
        return False
    try:
        os.stat(exe)
    except FileNotFoundError:
        return True
    except OSError:
        pass  # e.g. access denied: it may well be there
    return False


def require_origin() -> None:
    """Raise :class:`OriginNotInstalledError` if this computer has no Origin."""
    if sys.platform != "win32":
        raise _not_windows()
    try:
        registered, commands = registered_commands()
    except Exception:  # noqa: BLE001 - cannot tell, so let the launch decide
        return
    if not registered:
        raise _not_installed("Windows has no registration for it")
    if commands and all(_is_missing(c) for c in commands):
        exe = executable_from_command(commands[0])
        raise _not_installed(f"its registered program {exe} no longer exists")
    version = installed_version()
    # Below 4 is not a real Origin version number, so it proves nothing.
    if version is not None and (4, 0) <= version < MINIMUM_VERSION:
        raise OriginVersionError(
            f"{version_name(version)} is installed on this computer, but it is "
            "too old for this server, which needs Origin 8 or newer (tested with "
            f"{_TESTED}). Nothing was started or changed, and retrying will not "
            "help. Tell the user that Origin is installed but has to be a newer "
            "version.")


def _file_version(path: str) -> Optional[tuple[int, int]]:
    """``(major, minor)`` from the program's version resource, else None."""
    try:
        import win32api

        number = win32api.GetFileVersionInfo(path, "\\")["FileVersionMS"]
        major, minor = (number >> 16) & 0xFFFF, number & 0xFFFF
        # Origin writes 9.5 also as 9.50 (seen in its uninstall entry).
        return major, minor // 10 if minor >= 10 else minor
    except Exception:  # noqa: BLE001 - an unknown version never blocks
        return None


def installed_version() -> Optional[tuple[int, int]]:
    """Version of the Origin that COM would launch, read without starting it."""
    try:
        _, commands = registered_commands()
    except Exception:  # noqa: BLE001
        return None
    if not commands:
        return None
    return _file_version(os.path.expandvars(executable_from_command(commands[0])))


def version_name(version: tuple[int, int]) -> str:
    """``(9, 3)`` -> ``Origin 2016 (9.3)``; the year names start at 9.2."""
    major, minor = version
    number = f"{major}.{minor}"
    if (9, 2) <= version <= (9, 9):
        return f"Origin {2013 + minor} ({number})"
    if major == 10:
        return f"Origin {2023 + minor} ({number})"
    return f"Origin {number}"


def version_note() -> Optional[str]:
    """What to tell the agent about an untested Origin version, or None."""
    version = installed_version()
    if version is None or version in TESTED_VERSIONS:
        return None
    note = (f"Note: this computer has {version_name(version)}, which this server "
            f"has not been tested with (tested: {_TESTED}). If a tool fails or a "
            "graph looks wrong, tell the user the Origin version may be the cause.")
    if version < OPJU_VERSION:
        note += " It cannot open or save .opju projects; use .opj."
    return note


def uses_custom_factory() -> bool:
    """Whether the environment replaces the real Origin (tests, integrations)."""
    return bool(os.environ.get("ORIGIN_PRO_MCP_ORIGIN_FACTORY")) or (
        os.environ.get("ORIGIN_PRO_MCP_FAKE_ORIGIN") == "1")


@contextlib.contextmanager
def explain_launch_failure():
    """Turn a raw COM error from a launch into "not installed" or "installed,
    but could not be started", with the version."""
    try:
        yield
    except Exception as exc:
        code = exc.args[0] if exc.args else None
        if isinstance(code, int) and code in _NOT_REGISTERED_HRESULTS:
            raise _not_installed(f"COM error {code & 0xFFFFFFFF:#010x}") from exc
        if not isinstance(code, int) or code >= 0:
            raise  # not a COM error
        version = installed_version()
        name = version_name(version) if version else "Origin"
        text = str(exc.args[1]).strip() if len(exc.args) > 1 else "no description"
        msg = (f"{name} is installed on this computer, but Windows could not start "
               f"it (COM error {code & 0xFFFFFFFF:#010x}: {text}). Ask the user to "
               "open Origin by hand and check that it starts without a license or "
               "other error, then retry.")
        if version is not None and version not in TESTED_VERSIONS:
            msg += f" This version is also untested with this server (tested: {_TESTED})."
        raise OriginLaunchError(msg) from exc
