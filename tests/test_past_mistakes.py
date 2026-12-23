"""Mistakes made while using and developing this server, kept from coming back.

Each test names one mistake. Those that already had a regression test in
another file are not repeated here. No Origin is needed.
"""
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from fakes import FakeBook, FakeColumn, FakeGraph, FakeSheet

from origin_pro_mcp.labtalk_safe import non_repeatable_command, split_labtalk_statements
from origin_pro_mcp.tools.labtalk import run_labtalk

TESTS = Path(__file__).resolve().parent
SRC = TESTS.parent / "src" / "origin_pro_mcp"


# --- run_labtalk: what happens after a script fails ------------------------ #


def test_for_loop_header_is_not_split():
    # Was cut into `for(i=1;`, `i<=3;` and `i++){...};`: three broken pieces.
    script = "a=1; for(i=1;i<=3;i++){b=i;}; c=2;"
    assert [s.strip() for s in split_labtalk_statements(script)] == [
        "a=1;", "for(i=1;i<=3;i++){b=i;};", "c=2;",
    ]


def test_stray_closing_bracket_does_not_stop_the_splitting():
    assert len(split_labtalk_statements("a=1); b=2; c=3;")) == 3


@pytest.mark.parametrize("command", [
    "newsheet cols:=2;",
    "newbook name:=Data;",
    'impasc fname:="a.txt";',
    'impCSV fname:="a.csv";',
    "plotxy iy:=(1,2) plot:=200;",
    "win -t plot;",
    "win -d;",
    "layer -n;",
    "wks.addCol(X);",
    "total += 1;",
    "n++;",
])
def test_failed_script_is_not_replayed_when_that_duplicates_things(fake_origin, command):
    # The replay ran such commands twice: duplicate sheets, graphs and curves.
    fake_origin.execute_results = {"": False}
    script = f"{command} bad.property=1;"
    result = run_labtalk(script)
    assert fake_origin.executed == [script]
    assert "Not retried" in result and "list_worksheets" in result


def test_skipped_replay_is_reported_with_capture(fake_origin):
    fake_origin.execute_results = {"": False}
    payload = json.loads(run_labtalk("newsheet; a=1;", capture=["a"]))
    assert payload["status"] == "error"
    assert "newsheet" in payload["retry_skipped"]
    assert "statement_results" not in payload


@pytest.mark.parametrize("script", [
    "layer.x.from=1; layer.x.to=5;",
    "for(i=1;i<=3;i++){col(A)[i]=i;}; b=2;",
    'xb.text$="newsheet += plotxy"; b=2; // win -t',
    "impedance=5; plotmax=2;",
    "win -a Graph1; layer -g; range rr=[Book1]Sheet1!2;",
])
def test_repeatable_scripts_are_still_replayed(script):
    assert non_repeatable_command(script) == ""


# --- tools that disagreed with each other or with their own docs ----------- #


def test_import_accepts_the_same_delimiters_as_export(fake_origin, tmp_path):
    # import_data refused the word "tab" that export_worksheet asks for.
    from origin_pro_mcp.tools.worksheet import _EXPORT_DELIMITERS, import_data

    path = tmp_path / "data.txt"
    path.write_text("1\t2\n", encoding="utf-8")
    sent = {}
    for delimiter in _EXPORT_DELIMITERS:
        fake_origin.executed.clear()
        import_data(str(path), format="csv", delimiter=delimiter)
        sent[delimiter] = next(s for s in fake_origin.executed if s.startswith("impasc"))
    assert sent["tab"] == sent["\t"] != sent[","]


def test_refused_load_names_unsaved_changes_and_both_ways_out(fake_origin, tmp_path):
    # Origin 2018 refuses to replace a modified project; the error blamed the file.
    from origin_pro_mcp.tools.project import load_project

    path = tmp_path / "p.opju"
    path.write_bytes(b"x")
    fake_origin.load_result = False
    with pytest.raises(ValueError) as err:
        load_project(str(path))
    for part in ("unsaved changes", "save_project", "doc -s"):
        assert part in str(err.value)
    # Dropping the user's changes must stay their decision.
    assert not any("doc -s" in s for s in fake_origin.executed)


# --- known bug, still open -------------------------------------------------- #


def _graph_with_named_column(fake_origin):
    column = FakeColumn("B", long_name="Resistance")
    fake_origin.books = [FakeBook("Book1", [FakeSheet("Sheet1", [FakeColumn("A"), column])])]
    fake_origin.graphs = [FakeGraph("Graph1", plot_names=["Book1_B"])]
    return column


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "open bug: legend text is stored in the column's Long Name, which also "
    "changes axis titles built from it; the fix needs checking on a real Origin"))
def test_legend_text_leaves_the_data_column_alone(fake_origin):
    from origin_pro_mcp.tools.style_helpers import set_legend_entries

    column = _graph_with_named_column(fake_origin)
    set_legend_entries("Graph1", ["Sample 1"])
    assert column.LongName == "Resistance"


# --- commands this server must never send ----------------------------------- #


def _code_strings(path: Path):
    """(line, text) of each string in the code; docstrings are left out and
    an f-string's {fields} become `X`."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            skip.add(id(node.value))
        if isinstance(node, ast.JoinedStr):
            skip.update(id(v) for v in node.values)
            yield node.lineno, "".join(
                str(v.value) if isinstance(v, ast.Constant) else "X" for v in node.values)
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and id(node) not in skip):
            yield node.lineno, node.value


_FORBIDDEN = {
    "two flags in one `set` turn the curve black":
        re.compile(r"\bset\s+\S+\s+-[a-z]+\s[^;]*\s-[a-z]+\s", re.I),
    "writing majorTicks wipes the numbers on all four axes":
        re.compile(r"layer\.\w+\.majorTicks\s*=", re.I),
}


def _forbidden_in(path: Path) -> list[str]:
    return [f"{path.name}:{line}: {why}: {text}"
            for line, text in _code_strings(path)
            for why, pattern in _FORBIDDEN.items() if pattern.search(text)]


def test_no_tool_sends_a_command_known_to_damage_graphs():
    assert [hit for p in sorted(SRC.rglob("*.py")) for hit in _forbidden_in(p)] == []


def test_the_command_scan_sees_the_old_mistakes(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text('run(f"set {p} -c {c} -cf {c};")\nrun(f"layer.{ax}2.majorTicks=0;")\n',
                   encoding="utf-8")
    assert len(_forbidden_in(bad)) == 2


# --- tests must not touch the Origin the user has open ---------------------- #


def _reaches_users_origin(path: Path) -> list[str]:
    hits = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "attr", getattr(node.func, "id", ""))
        texts = [n.value for a in node.args for n in ast.walk(a)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        attaches = (name in {"Dispatch", "EnsureDispatch", "GetActiveObject"}
                    and any("origin" in t.lower() for t in texts))
        shared = name == "DispatchEx" and any("ApplicationSI" in t for t in texts)
        kills = (name in {"run", "Popen", "call", "check_call", "check_output", "system"}
                 and any("taskkill" in t.lower() for t in texts))
        if attaches or shared or kills:
            hits.append(f"{path.name}:{node.lineno}: {name}")
    return hits


def test_live_tests_use_only_an_origin_they_started():
    live = [p for p in sorted(TESTS.glob("test_*.py"))
            if "requires_origin" in p.read_text(encoding="utf-8") and p != Path(__file__)]
    assert len(live) > 5
    assert [hit for p in live for hit in _reaches_users_origin(p)] == []


def test_the_live_test_scan_sees_the_old_mistakes(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text('EnsureDispatch("Origin.ApplicationSI")\n'
                   'subprocess.run(["taskkill", "/IM", "Origin95_64.exe"])\n',
                   encoding="utf-8")
    assert len(_reaches_users_origin(bad)) == 2


# --- the installed server really offers its tools --------------------------- #

_LIST_TOOLS = """
import asyncio, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client

async def main():
    env = {**get_default_environment(), "ORIGIN_PRO_MCP_USE_DAEMON": "0"}
    server = StdioServerParameters(command=sys.executable, args=["-m", sys.argv[1]], env=env)
    async with stdio_client(server) as (r, w), ClientSession(r, w) as session:
        await session.initialize()
        print("TOOLS", len((await session.list_tools()).tools))

asyncio.run(main())
"""


@pytest.mark.parametrize("module", ["origin_pro_mcp", "origin_pro_mcp.app"])
def test_server_process_lists_every_tool(module):
    # `python -m origin_pro_mcp.app` once started normally and offered 0 tools.
    import origin_pro_mcp.server  # noqa: F401 — registers every tool
    from origin_pro_mcp.app import mcp

    expected = len(mcp._tool_manager.list_tools())
    assert expected > 40
    done = subprocess.run([sys.executable, "-c", _LIST_TOOLS, module],
                          capture_output=True, text=True, timeout=90, env=dict(os.environ))
    assert f"TOOLS {expected}" in done.stdout, done.stderr[-2000:]


# --- traps only a real Origin shows: at least keep them written down -------- #


@pytest.mark.parametrize("trap", [
    "%($(i))", "rescale:=0", "layer -gu", "newsheet", "sparkline", "set %C -b/-e",
    "pe_cd", "ONE script", "rngTemp", "%(?Y)", "majorTicks", "settle",
])
def test_gotchas_skill_keeps_each_trap(trap):
    text = (SRC / "skills" / "labtalk-gotchas.md").read_text(encoding="utf-8")
    assert trap in text
