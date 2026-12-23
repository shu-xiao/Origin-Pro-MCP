"""The legend auto-fallback decision: corner when a corner is clear, outside
the frame when every corner still overlaps data. Validated visually against
real Origin 2020 (the outside-right LabTalk recipe); these tests pin the
decision logic without COM."""
import origin_pro_mcp.tools.style_helpers as sh


def test_clear_corner_uses_corner(monkeypatch):
    calls = []
    monkeypatch.setattr(sh, "choose_legend_corner_overlap",
                        lambda g, p=None: ("top-left", 0))
    monkeypatch.setattr(sh, "_place_legend",
                        lambda g, c: calls.append(("corner", g, c)))
    monkeypatch.setattr(sh, "_place_legend_outside",
                        lambda g: calls.append(("outside", g)) or True)
    result = sh.place_legend_avoiding_data("Graph1")
    assert result == "top-left"
    assert calls == [("corner", "Graph1", "top-left")]


def test_all_corners_overlap_falls_back_outside(monkeypatch):
    calls = []
    monkeypatch.setattr(sh, "choose_legend_corner_overlap",
                        lambda g, p=None: ("top-right", 4))
    monkeypatch.setattr(sh, "_place_legend",
                        lambda g, c: calls.append(("corner", g, c)))
    monkeypatch.setattr(sh, "_place_legend_outside",
                        lambda g: calls.append(("outside", g)) or True)
    result = sh.place_legend_avoiding_data("Graph1")
    assert result == "outside-right"
    assert calls == [("outside", "Graph1")]


def test_outside_unavailable_falls_back_to_corner(monkeypatch):
    # If geometry can't be read, outside-placement returns False and we still
    # place at the least-bad corner rather than leaving the legend unplaced.
    calls = []
    monkeypatch.setattr(sh, "choose_legend_corner_overlap",
                        lambda g, p=None: ("bottom-left", 3))
    monkeypatch.setattr(sh, "_place_legend",
                        lambda g, c: calls.append(("corner", g, c)))
    monkeypatch.setattr(sh, "_place_legend_outside", lambda g: False)
    result = sh.place_legend_avoiding_data("Graph1")
    assert result == "bottom-left"
    assert calls == [("corner", "Graph1", "bottom-left")]


def _outside(monkeypatch, legend_w, title=(7200.0, 300.0), nlayers=2.0):
    """Run the outside placement on a 10000-wide page: plot box from 15 to 70 %,
    right axis title at `title` (left, width). As on Origin
    2018 the right axis' layer has unit 7 and reads 0 and 100 %. Returns the layer width
    (None if refused) and the legend's left edge."""
    scripts, active = [], [1]
    values = {
        "page.width": 10000.0, "page.height": 8000.0, "layer.left": 15.0,
        "layer.top": 10.0, "layer.width": 55.0, "layer.height": 70.0,
        "legend.width": legend_w, "legend.height": 1000.0, "page.nlayers": nlayers,
    }
    if title:
        values.update(zip(("yr.left", "yr.width"), title))
    layer2 = {"layer.unit": 7.0, "layer.left": 0.0, "layer.width": 100.0}
    read = {}

    def execute(script):
        scripts.append(script)
        if script.startswith("__mcp_"):
            name, expr = script.rstrip(";").split(" = ")
            if expr not in values and expr not in layer2:
                return False
            read[name] = {**values, **(layer2 if active[0] == 2 else {})}[expr]
        elif script.startswith("page.active = "):
            active[0] = int(script.rstrip(";").split(" = ")[1])
        return True

    monkeypatch.setattr(sh, "execute_labtalk", execute)
    monkeypatch.setattr(sh, "get_lt_var", read.get)
    placed = sh._place_legend_outside("Graph1")
    joined = " ".join(scripts)
    width = joined.split("layer.width = ")[-1].split(";")[0] if placed else None
    left = joined.split("legend.left = ")[-1].split(";")[0] if placed else None
    return width and float(width), left and float(left)


def test_outside_legend_clears_the_right_axis(monkeypatch):
    """It lay on the right axis' title and tick labels (Origin 2018)."""
    width, left = _outside(monkeypatch, legend_w=1500.0)
    edge = (15.0 + width) * 100
    # The title ends 500 beyond the plot box.
    assert left >= edge + 500 + 100
    assert left + 1500 <= 10000


def test_outside_legend_without_room_beside_the_right_axis(monkeypatch):
    assert _outside(monkeypatch, legend_w=4500.0) == (None, None)


def test_wide_legend_does_not_reach_back_over_the_plot(monkeypatch):
    width, left = _outside(monkeypatch, legend_w=4000.0, nlayers=1.0)
    assert left >= (15.0 + width) * 100 and left + 4000 <= 10000
    assert _outside(monkeypatch, legend_w=6000.0, nlayers=1.0) == (None, None)


def test_unreadable_right_axis_title_still_gets_room(monkeypatch):
    width, left = _outside(monkeypatch, legend_w=1500.0, title=None)
    assert left >= (15.0 + width) * 100 + 1400


def test_leftover_legend_of_the_new_layer_is_removed(fake_origin):
    from fakes import FakeGraph

    fake_origin.graphs = [FakeGraph("Graph1", plot_names=["Book1_B"])]
    fake_origin.legend_text = "\\l(1) %(1)"  # still there after `label -r`
    sh.remove_layer_legend("Graph1", 2)
    assert "label -r legend;" in fake_origin.executed
    assert "legend.show = 0;" in fake_origin.executed
    assert fake_origin.executed[-1] == "page.active = 1;"

    fake_origin.executed.clear()
    fake_origin.legend_text = "legend.text$"  # how Origin reads a missing legend
    sh.remove_layer_legend("Graph1", 2)
    assert "legend.show = 0;" not in fake_origin.executed
