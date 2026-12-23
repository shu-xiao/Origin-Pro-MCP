"""Guards against silent data loss: the oldest backup, the active sheet, the
column loop, window-name case, and commands the confirm gate could not see."""
import pytest

from origin_pro_mcp import origin_connection
from origin_pro_mcp.labtalk_safe import classify_labtalk_script
from origin_pro_mcp.tools import project, worksheet


# --- .first.bak ------------------------------------------------------------- #


def _session(path, content):
    """One session: back the file up as it is, then save ``content`` over it."""
    project._forget_backups()
    project._backup_existing(str(path))
    path.write_bytes(content)


def test_oldest_backup_survives_later_sessions(tmp_path):
    real = tmp_path / "study.opju"
    real.write_bytes(b"day0")
    for day in (b"day1", b"day2", b"day3"):
        _session(real, day)
    assert (tmp_path / "study.opju.first.bak").read_bytes() == b"day0"
    assert (tmp_path / "study.opju.bak").read_bytes() == b"day2"


def test_no_second_backup_while_the_file_is_unchanged(tmp_path):
    real = tmp_path / "study.opju"
    real.write_bytes(b"same")
    for _ in range(2):
        _session(real, b"same")
    assert not (tmp_path / "study.opju.first.bak").exists()


# --- active sheet ----------------------------------------------------------- #


@pytest.fixture
def two_sheets(fake_origin):
    """The switch reports success, but another sheet stays active."""
    fake_origin.lt_strs["wks.name$"] = "Raw"
    fake_origin.lt_vars["wks.ncols"] = 3
    return fake_origin


@pytest.mark.parametrize("call", [
    lambda: worksheet._delete_columns_impl("Book1", "Fit", 2),
    lambda: worksheet.sort_worksheet("Book1", "Fit", 1),
    lambda: worksheet._set_column_formula_impl("Book1", "Fit", 2, "col(1)"),
    lambda: worksheet._add_columns_impl("Book1", "Fit"),
])
def test_nothing_runs_in_the_wrong_sheet(two_sheets, monkeypatch, call):
    monkeypatch.setattr(worksheet, "require_worksheet", lambda *_: "")
    with pytest.raises(ValueError, match="could not switch to sheet 'Fit'.*'Raw'"):
        call()
    assert two_sheets.executed[-1] == 'page.active$ = "Fit";'


def test_a_refused_switch_raises(fake_origin):
    fake_origin.execute_results["page.active$"] = False
    with pytest.raises(ValueError, match="could not switch"):
        origin_connection.activate_sheet("Book1", "Fit")


def test_sheet_names_match_in_any_case(fake_origin):
    fake_origin.lt_strs["wks.name$"] = "Fit"
    origin_connection.activate_sheet("Book1", "fit")


# --- column loop ------------------------------------------------------------ #


@pytest.fixture
def small_sheet(fake_origin, monkeypatch):
    monkeypatch.setattr(worksheet, "require_worksheet", lambda *_: "")
    fake_origin.lt_vars["wks.ncols"] = 3
    return fake_origin


def test_a_mistyped_column_number_adds_nothing(small_sheet):
    with pytest.raises(ValueError, match="at most 1000"):
        worksheet._set_column_formula_impl("Book1", "Sheet1", 40000, "col(1)")
    assert "wks.addCol();" not in small_sheet.executed


def test_a_failed_add_stops_at_once(small_sheet):
    small_sheet.execute_results["wks.addCol"] = False
    with pytest.raises(ValueError, match="could not add a column"):
        worksheet._set_column_formula_impl("Book1", "Sheet1", 5, "col(1)")
    assert small_sheet.executed.count("wks.addCol();") == 1


def test_missing_columns_are_added(small_sheet):
    worksheet._set_column_formula_impl("Book1", "Sheet1", 5, "col(1)")
    assert small_sheet.executed.count("wks.addCol();") == 2


# --- confirm gate ----------------------------------------------------------- #


@pytest.mark.parametrize("script", [
    'a$ = "delete col(2)"; %(a$);',
    '%A = "delete col(2)"; %A;',
    "if (x > 1) %(a$);",
    "{%B}",
    'Python.Exec("print(1)");',
    "py.myfuncs.sort(col(1));",
    "pip install numpy;",
])
def test_hidden_commands_need_confirmation(script):
    assert classify_labtalk_script(script)[1] is True


@pytest.mark.parametrize("script", [
    '%A = "Sample 1";',
    "%H!col(2) = 1;",
    "type %(a$);",
    "win -a %H;",
    "pip_count = 2;",
    "x = $(y);",
    'label -s "python.";',
])
def test_ordinary_substitution_stays_free(script):
    assert classify_labtalk_script(script)[1] is False


# --- window names in any case (Origin 2018 takes the fallback routes) ------- #


def test_window_names_match_in_any_case():
    from types import SimpleNamespace

    from origin_pro_mcp.tools import style_helpers

    def pages(name, layer):
        layers = SimpleNamespace(Count=1, Item=lambda _i: layer)
        page = SimpleNamespace(Name=name, Layers=layers)
        return SimpleNamespace(Count=1, Item=lambda _i: page)

    sheet = SimpleNamespace(Name="Sheet1")
    layer = object()
    o = SimpleNamespace(FindGraphLayer=lambda _n: None, GraphPages=pages("Graph1", layer),
                        WorksheetPages=pages("Book1", sheet))
    assert style_helpers._find_layer_com(o, "graph1") is layer
    assert style_helpers._com_book_sheet_names(o, "book1") == ["Sheet1"]
    assert worksheet._find_workbook_page(o, "book1").Name == "Book1"


def test_a_sheet_is_added_to_the_open_book_in_any_case(fake_origin, monkeypatch):
    import json

    monkeypatch.setattr(worksheet, "workbook_names", lambda: ["Book1"])
    monkeypatch.setattr(worksheet, "_sheet_names", lambda *_: ["Sheet1"])
    out = json.loads(worksheet.create_worksheet("book1", "Fit"))
    assert out["name"] == "Book1" and out["added_to_existing_book"] is True
