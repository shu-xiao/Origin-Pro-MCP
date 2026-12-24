import json

from ..app import mcp
from ..origin_connection import activate_window, execute_labtalk, get_lt_var, get_lt_str
from ..labtalk_safe import (
    labtalk_name, labtalk_variable, classify_labtalk_script, non_repeatable_command,
    split_labtalk_statements,
)

# Origin's numeric sentinel for a missing/unreadable property (observed on
# opposite-axis x2/y2 reads as -1.23456789e-300, P9-confirmed) is a TINY
# near-zero magnitude, not a huge negative number. The threshold sits ~18
# orders of magnitude below float64's normal minimum (~2.2e-308), i.e. deep in
# the denormal/underflow regime, so any real captured quantity (axis props,
# fit params, stats) is far larger — the only values it catches are Origin's
# sentinels. It is a magnitude heuristic (not an exact-bit-pattern match), so
# in principle a genuine sub-1e-290 result would also read as "missing"; no
# such value arises in practice. Translate it instead of leaking the raw float.
_MISSING_SENTINEL_ABS_MAX = 1e-290


def _translate_missing(value):
    try:
        if isinstance(value, (int, float)) and 0 < abs(value) < _MISSING_SENTINEL_ABS_MAX:
            return "missing"
    except TypeError:
        pass
    return value


@mcp.tool()
def run_labtalk(script: str, confirm: bool = False, capture: list[str] | None = None,
                timeout: float = 0.0, window: str = "") -> str:
    """Execute a LabTalk script in Origin — for operations no typed tool covers.

    LabTalk is Origin's built-in scripting language. Most commands run freely.
    Commands that can touch files, the project, or the system (e.g. `doc -s`/
    `doc -n`, `del`/`delete`, `win -c`/`-cd`/`-ct`, `system.`/`system(`,
    `run.section`/`run -*`, `dll`, `dde`, `getfilename`, `getsavename`,
    `label -r`, `python.`, `pip`, or a statement that starts with `%A`/`%(...)`/
    `$(...)`) need `confirm=True`; without it the script is NOT executed and
    the message names the command. Text in strings and comments never counts.

    Reading values: `type`/`print` output cannot be read back. Assign the value
    to an (untyped) variable and name it in `capture`, with a `$` suffix for
    strings: `run_labtalk("stats col(1); mean = stats.mean;", capture=["mean"])`.

    If a script with 2+ top-level statements fails as a whole, it is retried
    statement by statement and each outcome is reported, so it CAN be partially
    applied, and statements that already ran run again (harmless for
    `layer.x.from=1`). A script with a command that adds something on every run
    (`newsheet`, `impasc`, `plotxy`, `win -t`, `+=`, ...) is NOT retried: check
    what the first pass created before sending the rest again.

    Traps (Origin 2020; read `get_skill('labtalk-gotchas')` before a non-trivial
    script):
      * `layer.*`, `col()`, `%C` act on the ACTIVE window. Pass `window=<name>`,
        or use a typed tool.
      * NEVER combine `-flag`s in one `set` command (e.g. `-c` + `-cf`): it
        silently corrupts the plot (black color or blank symbol).
      * NEVER write `layer.x2.majorTicks` / `layer.y2.majorTicks`: it wipes the
        number labels on ALL FOUR axes.
      * Line width `-w` and error-bar `-erw`/`-erwc` (points) use different units.
      * The first 1-3 raw `set`/`layer.*` commands after `create_graph`/`plotxy`
        can silently do nothing: prefer a typed tool, or retry.

    Args:
        script: LabTalk script to execute
        confirm: True runs a script that uses a gated command
        capture: Variable names to read back after the script. The result is
                 then JSON {"status", "script", "values"}; a value Origin cannot
                 supply is "missing".
        timeout: Seconds allowed for this call, even when the global dispatch
                 timeout is off; on overrun the stuck session is reset and an
                 error returned. 0 (default) = the configured dispatch timeout.
        window: Window to activate first (works on loaded graphs too, unlike
                bare `win -a`). "" (default) = whatever is active.

    Returns:
        Success/failure message, or the JSON described under `capture`. A
        statement-level retry report is appended to the message, or added as
        "statement_results" in the JSON.
    """
    if window:
        safe_window = labtalk_name(window, "window")
        activate_window(safe_window, "window")
    _ok, requires_confirm, reason = classify_labtalk_script(script)
    if requires_confirm and not confirm:
        return (
            f"NOT EXECUTED. This script uses a gated command token ('{reason}') "
            "that can affect files, the project, or the system. Review it, then "
            "re-call run_labtalk with confirm=True to run it anyway.\n"
            f"Script: {script}"
        )
    success = execute_labtalk(script)
    statement_results: list[dict] | None = None
    retry_skipped = ""
    if not success:
        statements = split_labtalk_statements(script)
        repeat_risk = non_repeatable_command(script)
        if len(statements) >= 2 and repeat_risk:
            retry_skipped = (
                f"Not retried statement by statement: '{repeat_risk}' may already "
                "have run, and running it twice would duplicate its effect. Check "
                "the project (list_worksheets), then send only what is missing."
            )
        elif len(statements) >= 2:
            statement_results = [
                {
                    "index": idx,
                    "status": "OK" if execute_labtalk(stmt) else "FAILED",
                    "statement": stmt.strip(),
                }
                for idx, stmt in enumerate(statements, start=1)
            ]
    status = "ok" if success else "error"
    if not capture:
        msg = f"Executed {'successfully' if success else 'with errors'}: {script}"
        if statement_results:
            report = " / ".join(
                f"{r['index']} {r['status']} `{r['statement']}`" for r in statement_results
            )
            msg += f"\nStatement-level retry: {report}"
        if retry_skipped:
            msg += f"\n{retry_skipped}"
        return msg
    values: dict = {}
    for raw_name in capture:
        safe_name = labtalk_variable(raw_name, "capture")
        if safe_name.endswith("$"):
            values[safe_name] = get_lt_str(safe_name)
        else:
            values[safe_name] = _translate_missing(get_lt_var(safe_name))
    result = {"status": status, "script": script, "values": values}
    if statement_results:
        result["statement_results"] = statement_results
    if retry_skipped:
        result["retry_skipped"] = retry_skipped
    return json.dumps(result)

@mcp.tool()
def get_labtalk_variable(name: str) -> str:
    """Get the value of a LabTalk variable.

    Gotcha: a variable declared with a type (e.g. `int x = 5`) is
    script-local — it vanishes when the script ends. Use untyped assignment
    (`x = 5`) in run_labtalk if you want to read the value back later.

    Args:
        name: Variable name. Use $ suffix for strings (e.g., 'str$')

    Returns:
        Variable value as string

    Raises:
        ValueError: if a numeric variable is not defined (checked via
            LabTalk's `exist()`, since an undefined numeric variable would
            otherwise read back as an indistinguishable 0).

    Note:
        The `exist()` guard above only applies to numeric variables. For a
        string variable ($ suffix), an undefined variable reads back as ""
        — indistinguishable from a defined-but-empty string.
    """
    safe_name = labtalk_variable(name, "name")
    if safe_name.endswith("$"):
        return get_lt_str(safe_name)
    if not execute_labtalk(f"_opm_lt_exist = exist({safe_name});"):
        msg = f"Could not check whether LabTalk variable '{safe_name}' exists."
        raise ValueError(msg)
    if get_lt_var("_opm_lt_exist") == 0:
        msg = (
            f"LabTalk variable '{safe_name}' is not defined. Note: a "
            "variable declared with a type (e.g. `int x = 5`) is "
            "script-local and vanishes when the script ends — use untyped "
            "assignment (`x = 5`) in run_labtalk if you want to read it "
            "back later."
        )
        raise ValueError(msg)
    return str(get_lt_var(safe_name))
