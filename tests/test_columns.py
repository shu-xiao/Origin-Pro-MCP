"""Column plots: side by side, whole at both ends, from 0.

Origin draws column series added one by one on top of each other until the layer
is grouped (Origin 2018)."""
import pytest
from conftest import FakeBook, FakeColumn, FakeGraph, FakeSheet

from origin_pro_mcp.tools import graph, style, style_helpers


@pytest.fixture
def columns(fake_origin, monkeypatch):
    """Two series of three; the type code is what `get -pt` gives."""
    fake_origin.books = [FakeBook("Book1", sheets=[FakeSheet("Sheet1", columns=[
        FakeColumn("A", col_type=3), FakeColumn("B", col_type=0),
        FakeColumn("C", col_type=0)])])]
    fake_origin.graphs = [FakeGraph("Graph1", plot_names=["Book1_B", "Book1_C"])]
    fake_origin.lt_vars["__mcppt"] = 203.0
    monkeypatch.setattr(fake_origin, "GetWorksheet",
                        lambda *_a: [(1, 4, 5), (2, 6, 7), (3, 8, 10)])
    monkeypatch.setattr(style_helpers, "get_lt_var",
                        lambda n: fake_origin.lt_vars.get(n, 0.0))
    return fake_origin


@pytest.mark.parametrize(("values", "axis", "expected"), [
    ([1, 2, 3], "x", (0.5, 3.5)), ([10, 30, 20, 10], "x", (5.0, 35.0)),
    ([5], "x", (4.5, 5.5)), ([4, 10], "y", (0.0, 10.4)),
    ([-10, -4], "y", (-10.4, 0.0)), ([-5, 5], "y", (-5.4, 5.4)), ([0, 0], "y", (0, 0))])
def test_column_range(values, axis, expected):
    assert style_helpers.column_range(values, axis) == pytest.approx(expected)


def test_mixed_plots_are_not_columns(columns, monkeypatch):
    assert style_helpers.column_plots("Graph1") == ["Book1_B", "Book1_C"]
    columns.lt_vars["__mcppt"] = 200.0
    assert style_helpers.column_plots("Graph1") == []


def test_axes_show_the_columns_whole(columns):
    cmds = " ".join(style._tight_axis_cmds("Graph1", None, None, None, None))
    assert "layer.x.from = 0.5; layer.x.to = 3.5;" in cmds
    assert "layer.y.from = 0.0; layer.y.to = 10.4;" in cmds


def test_asked_range_wins(columns):
    cmds = " ".join(style._tight_axis_cmds("Graph1", 0, None, 2, None))
    assert "layer.x.from = 0; layer.x.to = 3.5;" in cmds
    assert "layer.y.from = 2; layer.y.to = 10.4;" in cmds


def test_second_series_is_put_beside_the_first(columns, monkeypatch):
    monkeypatch.setattr(graph, "settle_new_plots", lambda *a, **k: None)
    graph.add_plot_to_graph("Graph1", "Book1", "Sheet1", 1, 3, plot_type="column")
    done = " ".join(columns.executed)
    assert done.index("plotxy") < done.index("layer -g;") < done.rindex("legend -r")


def test_lines_are_never_grouped(columns, monkeypatch):
    columns.lt_vars["__mcppt"] = 200.0
    monkeypatch.setattr(graph, "settle_new_plots", lambda *a, **k: None)
    graph.add_plot_to_graph("Graph1", "Book1", "Sheet1", 1, 3, plot_type="line")
    style.set_plot_style("Graph1", 1, color="red")
    assert not any("layer -g" in s for s in columns.executed)


def test_colour_is_set_while_ungrouped(columns, monkeypatch):
    order = []
    monkeypatch.setattr(style_helpers, "execute_labtalk",
                        lambda s: order.append(s) or True)
    monkeypatch.setattr(style, "graph_layer_execute",
                        lambda _g, s: order.append(s) or True)
    assert "WARNING" not in style.set_plot_style("Graph1", 1, color="red")
    at = [next(i for i, s in enumerate(order) if part in s)
          for part in ("layer -gu;", "set Book1_B -cf", "layer -g;")]
    assert at == sorted(at)
    # Only a named colour on the first series survives the grouping.
    assert "WARNING" in style.set_plot_style("Graph1", 2, color="red")
    assert "WARNING" in style.set_plot_style("Graph1", 1, rgb="255,140,0")


def test_bar_owners_are_noted_before_grouping(columns, monkeypatch):
    """Grouping lists the bars after all columns."""
    done = []
    monkeypatch.setattr(style_helpers, "execute_labtalk", lambda s: done.append(s) or True)
    monkeypatch.setattr(style_helpers, "_read_bar_owners", lambda _g: {"E2": "Book1_C"})
    monkeypatch.setattr(style_helpers, "note_bar_owner",
                        lambda _g, err, data: done.append((err, data)))
    infos = [{"name": n, "is_error": bool(owner), "owner": owner} for n, owner in (
        ("Book1_B", ""), ("E1", "Book1_B"), ("Book1_C", ""), ("E2", "Book1_C"))]
    with style_helpers.ungrouped_columns("Graph1", infos):
        pass
    assert [d for d in done if isinstance(d, tuple)] == [("E1", "Book1_B")]
    assert done.index(("E1", "Book1_B")) < done.index("win -a Graph1; layer -g;")
