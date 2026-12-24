"""Plots of data on a later sheet of the book.

Origin 2018 names them ``Book1_B@2``. The number is internal, so the sheet has
to be asked for."""
import pytest
from conftest import FakeBook, FakeColumn, FakeGraph, FakeSheet

from origin_pro_mcp.tools import graph, style_helpers


def _columns(err_type=0):
    return [FakeColumn("A", col_type=3), FakeColumn("B", col_type=0),
            FakeColumn("C", col_type=err_type)]


@pytest.fixture
def two_sheets(fake_origin, monkeypatch):
    """Sheet1 and Later have the same columns; only on Later is C an error."""
    fake_origin.books = [FakeBook("Book1", sheets=[
        FakeSheet("Sheet1", columns=_columns()),
        FakeSheet("Later", columns=_columns(err_type=2))])]
    fake_origin.graphs = [FakeGraph(
        "Graph1", plot_names=["Book1_B", "Book1_B@2", "Book1_C@2"])]
    monkeypatch.setattr(style_helpers, "_plot_sheet",
                        lambda _g, n: "Sheet1" if n == 1 else "Later")
    return fake_origin


@pytest.mark.parametrize(("answer", "sheet"), [
    ("[Book1]Later!", "Later"), ("[Book1]my data!", "my data"),
    ('[Book1]"my data"!', "my data"), ("", ""), ("nonsense", "")])
def test_plot_sheet_reads_the_range(monkeypatch, answer, sheet):
    ran = []
    monkeypatch.setattr(style_helpers, "set_lt_str", lambda *_a: True)
    monkeypatch.setattr(style_helpers, "execute_labtalk", lambda s: ran.append(s) or True)
    monkeypatch.setattr(style_helpers, "get_lt_str", lambda _n: answer)
    assert style_helpers._plot_sheet("Graph1", 2) == sheet
    assert "[Graph1]1!2;" in ran[0]


def test_plot_sheet_unknown_when_origin_refuses(monkeypatch):
    monkeypatch.setattr(style_helpers, "set_lt_str", lambda *_a: True)
    monkeypatch.setattr(style_helpers, "execute_labtalk", lambda _s: False)
    assert style_helpers._plot_sheet("Graph1", 2) == ""


def test_plot_info_looks_at_the_plots_own_sheet(two_sheets):
    infos = style_helpers.get_plot_info("Graph1")
    assert [(p["sheet"], p["is_error"]) for p in infos] == [
        ("Sheet1", False), ("Later", False), ("Later", True)]


def test_find_plot_name_tells_sheets_apart(two_sheets):
    find = style_helpers.find_plot_name
    assert find("Graph1", "Book1", "Sheet1", 2) == "Book1_B"
    assert find("Graph1", "book1", "later", 2) == "Book1_B@2"
    assert find("Graph1", "Book1", "Later", 3) == "Book1_C@2"
    assert find("Graph1", "Book1", "Sheet1", 3) == ""


def test_points_come_from_the_plots_own_sheet(two_sheets, monkeypatch):
    data = {"[Book1]Sheet1": [(1, 10, 0)], "[Book1]Later": [(2, 20, 5)]}
    monkeypatch.setattr(two_sheets, "GetWorksheet", lambda t, *_a: data[t])
    assert style_helpers._collect_xy("Graph1") == ([1, 2], [10, 20])
    assert style_helpers._error_bars("Graph1") == [(2, 15, 25)]


def test_error_bars_refused_when_y_is_not_plotted(two_sheets):
    two_sheets.graphs[0].plot_names[:] = ["Book1_B"]
    with pytest.raises(ValueError, match="is not plotted on Graph1"):
        graph.set_error_bars("Graph1", "Book1", "Later", y_col=2, err_col=3)
    assert not any("plotxy" in s for s in two_sheets.executed)


@pytest.fixture
def two_curves(fake_origin):
    """Curves B and C; bars D (Y), then E (X), listed after both curves."""
    columns = [FakeColumn("A", col_type=3), FakeColumn("B", col_type=0),
               FakeColumn("C", col_type=0), FakeColumn("D", col_type=2),
               FakeColumn("E", col_type=6)]
    fake_origin.books = [FakeBook("Book1", sheets=[FakeSheet("Sheet1", columns=columns)])]
    fake_origin.graphs = [FakeGraph(
        "Graph1", plot_names=["Book1_B", "Book1_C", "Book1_D", "Book1_E"])]
    return fake_origin


def _owners():
    return {p["name"]: (p["axis"], p["owner"])
            for p in style_helpers.get_plot_info("Graph1") if p["is_error"]}


def test_bars_without_a_note_belong_to_the_curve_before(two_curves):
    assert _owners() == {"Book1_D": ("y", "Book1_C"), "Book1_E": ("x", "Book1_C")}


def test_noted_owner_wins_unless_it_is_gone(two_curves, monkeypatch):
    monkeypatch.setattr(style_helpers, "_read_bar_owners",
                        lambda _g: {"Book1_D": "Book1_B", "Book1_E": "Book1_Z"})
    assert _owners() == {"Book1_D": ("y", "Book1_B"), "Book1_E": ("x", "Book1_C")}


def test_bars_are_measured_from_their_own_curve(two_curves, monkeypatch):
    monkeypatch.setattr(style_helpers, "_read_bar_owners",
                        lambda _g: {"Book1_D": "Book1_B", "Book1_E": "Book1_B"})
    monkeypatch.setattr(two_curves, "GetWorksheet", lambda *_a: [(1, 10, 99, 2, 0.5)])
    assert style_helpers.error_bar_ends("Graph1") == [8, 12]
    assert style_helpers.error_bar_ends("Graph1", "x") == [0.5, 1.5]


def test_note_bar_owner_keeps_the_other_notes(monkeypatch):
    stored = {"_opm_bo$": ""}
    tree = {"bars": "Book1_D=Book1_B"}

    def execute(script):
        if "_opm_bo$ = page.tree" in script:
            stored["_opm_bo$"] = tree["bars"]
        else:
            tree["bars"] = stored["_opm_bo$"]
        return True

    monkeypatch.setattr(style_helpers, "execute_labtalk", execute)
    monkeypatch.setattr(style_helpers, "set_lt_str",
                        lambda n, v: stored.update({n: v}) or True)
    monkeypatch.setattr(style_helpers, "get_lt_str", stored.get)
    assert style_helpers.note_bar_owner("Graph1", "Book1_E@2", "Book1_C@2")
    assert style_helpers._read_bar_owners("Graph1") == {
        "Book1_D": "Book1_B", "Book1_E@2": "Book1_C@2"}
