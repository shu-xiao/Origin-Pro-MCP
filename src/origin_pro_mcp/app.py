import os
import sys

from mcp.server.fastmcp import FastMCP

from .settings import load_settings
from .skills import SERVER_INSTRUCTIONS, compact_schemas

mcp = FastMCP("origin-pro", log_level="ERROR", instructions=SERVER_INSTRUCTIONS)

# Cutover flag: Phase 3d FLIPPED this to True — the daemon-backed shim is now the
# default entrypoint (auto-spawn + orphan self-cleanup). Force the legacy
# in-process server with ORIGIN_PRO_MCP_USE_DAEMON=0.
USE_DAEMON_DEFAULT = True


def use_daemon() -> bool:
    """Whether ``main()`` should run the daemon-backed shim instead of the
    in-process server. Reads ``ORIGIN_PRO_MCP_USE_DAEMON`` (default OFF)."""
    flag = os.environ.get("ORIGIN_PRO_MCP_USE_DAEMON")
    if flag is None:
        return USE_DAEMON_DEFAULT
    return flag.strip().lower() in ("1", "true", "yes", "on")


def require_windows() -> None:
    """Exit off Windows when ``ORIGIN_PRO_MCP_REQUIRE_WINDOWS`` is on.

    The Claude plugin sets it: an account plugin also loads in cloud (Linux)
    sessions, where these tools could never reach an Origin and would only
    shadow the ones running on the user's PC.
    """
    flag = os.environ.get("ORIGIN_PRO_MCP_REQUIRE_WINDOWS", "")
    if flag.strip().lower() in ("1", "true", "yes", "on") and sys.platform != "win32":
        sys.exit("origin-pro-mcp: Origin runs only on Windows, so this server "
                 f"does not start on {sys.platform}.")


def main():
    """Entry point for uvx / console_scripts."""
    require_windows()
    load_settings()
    if use_daemon():
        from .shim import run_stdio

        run_stdio()
        return
    from . import server  # noqa: F401 — registers all tools
    compact_schemas(mcp)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    # Run as ``python -m origin_pro_mcp.app`` this file is ``__main__``, a
    # second copy of the module: the tools register on
    # ``origin_pro_mcp.app.mcp``, not on this copy's ``mcp``. Delegate to the
    # real module so the server that runs is the one the tools are on (this
    # matters in in-process mode, ORIGIN_PRO_MCP_USE_DAEMON=0).
    from origin_pro_mcp.app import main as _package_main

    _package_main()
