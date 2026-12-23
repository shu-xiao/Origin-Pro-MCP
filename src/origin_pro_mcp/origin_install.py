"""Stop a tool call early, with a clear message, when Origin is not installed.

Without this check the shim starts a daemon, the daemon tries to launch Origin,
and the user gets a raw COM error such as ``(-2147221005, 'Invalid class
string')``. The check reads Origin's COM registration, never starts anything,
and is repeated on every launch, so installing Origin needs no server restart.

It only blocks when Origin is clearly absent. Any other registry problem lets
the launch go ahead, so a working Origin is never refused.
"""
from __future__ import annotations

import contextlib
import ntpath
import os
import re
import sys

PROGIDS = ("Origin.Application", "Origin.ApplicationSI")

# COM errors that mean "there is no such program here".
_NOT_REGISTERED_HRESULTS = frozenset({
    -2147221005,  # CO_E_CLASSSTRING: the ProgID is unknown
    -2147221164,  # REGDB_E_CLASSNOTREG: the class is not registered
    -2147024894,  # ERROR_FILE_NOT_FOUND: the registered program is gone
    -2147024893,  # ERROR_PATH_NOT_FOUND
})

_ADVICE = (
    "Nothing was started or changed, and retrying will not help. Tell the user "
    "that this server needs a Windows computer with a licensed Origin/OriginPro."
)


class OriginNotInstalledError(RuntimeError):
    """Origin cannot be launched because this computer does not have it."""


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


def uses_custom_factory() -> bool:
    """Whether the environment replaces the real Origin (tests, integrations)."""
    return bool(os.environ.get("ORIGIN_PRO_MCP_ORIGIN_FACTORY")) or (
        os.environ.get("ORIGIN_PRO_MCP_FAKE_ORIGIN") == "1")


@contextlib.contextmanager
def explain_missing_origin():
    """Turn COM's own "no such program" errors into the clear message."""
    try:
        yield
    except Exception as exc:
        code = exc.args[0] if exc.args else None
        if isinstance(code, int) and code in _NOT_REGISTERED_HRESULTS:
            raise _not_installed(f"COM error {code & 0xFFFFFFFF:#010x}") from exc
        raise
