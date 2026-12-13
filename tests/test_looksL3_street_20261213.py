"""Looks round L3 (13 Dec 2026): every plot gets an inferred street and neighbours. The renders of real13 and real19 were a
flat lawn with a hedge rectangle and trees to the horizon: a street was built only from the dead end of a drawn drive
(``outside_roads``). Where no drive and no street are drawn, a street with its pavement runs along the plot edge in front
of the main facade, the neighbouring plots with their fences and houses stand around, and a path leads from the street
to each entrance at grade (``site.street_side``, ``outside_roads(seeds=...)``, ``site.street_paths``)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml
from shapely.geometry import Point, Polygon

from wenart import geometry as G
from wenart import views as V
from wenart.blender import geom2d, overrides as O
from wenart.blender import site as S
from wenart.schema import contracts as K

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = json.loads((ROOT / "docs" / "examples" / "building_m10.example.json").read_text(encoding="utf-8"))
OUTLINE = geom2d.ccw(EXAMPLE["slabs"][0]["outline"])          # 0 .. 10.25 x 0 .. 8.25


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def house(plot=None, drive=None):
    """The example house with a generated site: no plot, no paving, no parking unless given (a plot case)."""
    b = V.variant_building(EXAMPLE, "base")
    b = copy.deepcopy(b)
    site = b["site"]
    site["paving"], site["parking"] = [], []
    site["boundary_walls"] = []
    if plot is None:
        site.pop("plot", None)
    else:
        site["plot"] = {"id": "plot", "polygon": [list(p) for p in plot], "z": None, "material": None,
                        "source": "site_plan", "build": True, "evidence": []}
    if drive is not None:
        site["parking"] = [{"id": "spk_drive", "polygon": [list(p) for p in drive], "z": 0.0, "material": None,
                            "colour": None, "area_id": None, "source": "site_plan", "build": True, "evidence": []}]
    return b


def plan_of(b):
    return S.site_plan(b, b["levels"], OUTLINE, "full", options=O.site_options(b, "auto"))


def roads(plan):
    return [a for a in plan["areas"] if a["kind"] == "road"]


# --------------------------------------------------------------------------------------------- the rule on a plot case
def test_no_drive_no_street_drawn_a_street_runs_along_the_main_facade_with_pavement_and_neighbours(monkeypatch):
    # no plot drawn and no forecourt (real13's entrance opens onto a balcony, real19 has no door at grade: the forecourt
    # of UL252 is None there): the street of this round
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    plan = plan_of(house())
    inf = plan["inferred"]
    st = inf["street"]
    assert st is not None and st["rule"] == S.INFERRED_STREET_RULE and "inferred" in st["reason"]
    assert st["axis"] == inf["main"]["axis"] == "-y"                    # the entrance doors are on the -y side
    ring = geom2d.ccw(inf["plot"])
    a, b = st["edge_a"], st["edge_b"]
    assert a[1] == b[1] == min(p[1] for p in ring)                       # the plot's -y edge
    streets = roads(plan)
    assert streets and all(x["material"] == "asphalt" and x["inferred"] for x in streets)
    assert "main facade" in streets[0]["reason"] and "looks round L3" in streets[0]["reason"]
    street = Polygon(streets[0]["polygon"])
    plot = Polygon(ring)
    assert street.intersection(plot).area < 0.01                        # outside the plot
    pave = S.STREET["pave_m"]
    mid_x = (a[0] + b[0]) / 2.0
    assert street.contains(Point(mid_x, a[1] - pave - S.ROADS["street_w_m"] / 2.0))
    # the pavement lies between the plot edge and the carriageway
    walks = [x for x in plan["areas"] if x["kind"] == "pavement"]
    assert walks and any(Polygon(w["polygon"]).contains(Point(mid_x, a[1] - pave / 2.0)) for w in walks)
    # section parts: kerbs, a dashed centre line, lamps (UL196) and the fenced neighbours with their houses (UL172)
    assert plan["streets"]["kerbs"] and plan["streets"]["dashes"] and plan["streets"]["lamps"]
    assert len(plan["neighbours"]) >= 4 and plan["neighbour_houses"]["houses"]
    for nb in plan["neighbours"]:
        pn = Polygon(nb["polygon"])
        assert pn.intersection(plot).area < 0.01 and pn.intersection(street).area < 0.01 and nb["fence"]
    # everything inferred is listed
    fields = {x["field"] for x in plan["assumed"]}
    assert "street_side" in fields and any(f.startswith("road:street_") for f in fields)
    assert any(f.startswith("neighbour_house:") for f in fields)


def test_a_drawn_plot_keeps_its_edge_and_the_street_follows_it():
    plot = rect(-4.0, -9.0, 15.0, 13.0)
    plan = plan_of(house(plot=plot))
    inf = plan["inferred"]
    assert inf["plot_inferred"] is False
    st = inf["street"]
    assert st["edge_a"][1] == st["edge_b"][1] == -9.0                    # the drawn plot's -y edge, not a margin
    assert plan["plot_source"] != "none"
    street = Polygon(roads(plan)[0]["polygon"])
    assert street.contains(Point(5.0, -9.0 - S.STREET["pave_m"] - 1.0))


def test_a_drive_drawn_keeps_winning_no_street_is_inferred():
    # a strip from the plot's south edge to the house: its south end is the dead end that meets the street (UL162)
    plot = rect(-6.0, -8.0, 16.0, 14.0)
    plan = plan_of(house(plot=plot, drive=rect(11.0, -8.0, 14.0, -1.0)))
    assert plan["inferred"]["street"] is None                            # the drive made the street
    streets = roads(plan)
    assert streets and all("the drive joins" in x["reason"] for x in streets)
    assert not any(f["field"] == "street_side" for f in plan["assumed"])
    # the drive grew to the street (the link), as before
    assert any(f["field"].startswith("road:road_link_") for f in plan["assumed"])


def test_the_switch_off_is_the_rule_of_before(monkeypatch):
    monkeypatch.setitem(S.INFERRED_STREET, "enabled", False)
    plan = plan_of(house(plot=rect(-6.0, -8.0, 16.0, 14.0)))
    assert plan["inferred"]["street"] is None and not roads(plan) and not plan["neighbours"]


def test_a_shown_street_does_not_cross_the_house_plot():
    plan = plan_of(house(plot=rect(-6.0, -8.0, 16.0, 14.0)))
    plot = Polygon(geom2d.ccw(plan["inferred"]["plot"]))
    for a in plan["areas"]:
        if a["kind"] in ("road", "pavement"):
            assert Polygon(a["polygon"]).intersection(plot).area < 0.01


# ------------------------------------------------------------------------------------------- which side the street is on
@pytest.mark.parametrize("axis,direction,edge_check", [
    ("-y", (0.0, -1.0), lambda a, b: a[1] == b[1] == -8.0),
    ("+y", (0.0, 1.0), lambda a, b: a[1] == b[1] == 14.0),
    ("-x", (-1.0, 0.0), lambda a, b: a[0] == b[0] == -6.0),
    ("+x", (1.0, 0.0), lambda a, b: a[0] == b[0] == 16.0),
])
def test_the_street_edge_is_the_one_in_front_of_the_main_facade(monkeypatch, axis, direction, edge_check):
    monkeypatch.setattr(S, "main_facade", lambda *a, **k: {"axis": axis, "direction": direction, "source": "entrance doors",
                                                           "opening_ids": ["d1"]})
    plot = rect(-6.0, -8.0, 16.0, 14.0)
    st = S.street_side({}, [], {}, OUTLINE, None, plot)
    assert st["axis"] == axis and st["edge"] is not None and edge_check(st["edge_a"], st["edge_b"])
    assert K.check_inferred_street(st) == []


def test_street_edge_on_a_plot_that_is_no_rectangle(monkeypatch):
    monkeypatch.setattr(S, "main_facade", lambda *a, **k: {"axis": "+x", "direction": (1.0, 0.0), "source": "entrance doors",
                                                           "opening_ids": ["d1"]})
    plot = [(-6.0, -8.0), (16.0, -8.0), (20.0, 2.0), (16.0, 14.0), (-6.0, 14.0)]       # a bent east side
    st = S.street_side({}, [], {}, OUTLINE, None, plot)
    assert {tuple(st["edge_a"]), tuple(st["edge_b"])} == {(20.0, 2.0), (16.0, 14.0)} or \
        {tuple(st["edge_a"]), tuple(st["edge_b"])} == {(16.0, -8.0), (20.0, 2.0)}


def test_no_opening_at_all_the_longest_facade_decides(monkeypatch):
    monkeypatch.setattr(S, "main_facade", lambda *a, **k: {"axis": "-y", "direction": (0.0, -1.0),
                                                           "source": "assumed: the drawing's front (no outside opening)",
                                                           "opening_ids": []})
    wide = rect(0.0, 0.0, 20.0, 8.0)                                  # long sides face +-y: the front one
    st = S.street_side({}, [], {}, wide, None, rect(-6.0, -6.0, 26.0, 14.0))
    assert st["axis"] == "-y" and "longest facade" in st["source"]
    tall = rect(0.0, 0.0, 8.0, 20.0)                                  # long sides face +-x: the plus one on a tie
    st = S.street_side({}, [], {}, tall, None, rect(-6.0, -6.0, 14.0, 26.0))
    assert st["axis"] == "+x" and "longest facade" in st["source"]


# ------------------------------------------------------------------------------------------- the path to each entrance
def test_a_door_facing_away_from_the_street_gets_a_path_round_the_building(monkeypatch):
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    plan = plan_of(house())
    inf = plan["inferred"]
    routed = [p for p in inf["paths"] if p.get("routed")]
    assert routed, "the example's d_L0_001 faces +x: its way to the -y street goes round the house"
    house_poly = Polygon(OUTLINE)
    ring = Polygon(geom2d.ccw(inf["plot"]))
    for p in routed:
        poly = Polygon(p["polygon"])
        assert poly.intersection(house_poly).area < 0.01                 # never through the building
        assert ring.buffer(0.05).contains(poly)                          # inside the plot
        assert K.check_routed_path(p) == []
        end = p["route"][-1]
        assert end[1] == pytest.approx(inf["street"]["edge_a"][1], abs=0.01)   # ends on the street's plot edge ...
        assert abs(p["route"][-1][0] - p["route"][-2][0]) < 1e-6        # ... square to it (last stretch straight)
        assert p["length"] > G.distance(p["route"][0], p["route"][-1])   # longer than the straight line: it goes round
    # the hedge opens where the path meets the edge, and the path is listed with its reason
    gap_x = [q[0] for q in routed[0]["polygon"] if abs(q[1] - inf["street"]["edge_a"][1]) < 0.01]
    south = [s for s in inf["boundary"] if abs(s["start"][1] - inf["street"]["edge_a"][1]) < 0.01
             and abs(s["end"][1] - inf["street"]["edge_a"][1]) < 0.01]
    assert south and not any(s["start"][0] < min(gap_x) + 0.01 and s["end"][0] > max(gap_x) - 0.01 for s in south)
    assert any(f["field"].startswith("path:") and "street's pavement" in f["reason"] for f in plan["assumed"])
    # a door that faces the street keeps its straight path
    assert any(not p.get("routed") and p["outward"] == [0.0, -1.0] for p in inf["paths"])


def test_street_route_and_a_blocked_route():
    plot = Polygon(rect(-6, -8, 16, 14))
    box = Polygon(rect(0, 0, 10, 8)).buffer(1.0, join_style=2)
    route = S.street_route((10.3, 4.0), (1.0, 0.0), (5.0, -8.0), (0.0, -1.0), box, plot)
    assert route is not None and route[0] == (10.3, 4.0) and route[-1] == (5.0, -8.0)
    from shapely.geometry import LineString
    assert LineString(route[1:]).intersection(box.buffer(-1e-3)).length < 1e-6      # after its first stretch out
    assert route[-2][0] == pytest.approx(5.0) and route[-2][1] == pytest.approx(-7.0)    # the last metre is square
    # an obstacle that fills the plot leaves no way
    assert S.street_route((10.3, 4.0), (1.0, 0.0), (5.0, -8.0), (0.0, -1.0), plot.buffer(2.0), plot) is None


def test_a_path_that_would_arrive_at_another_surface_ends_there_and_a_short_one_is_dropped():
    plot = rect(-6, -8, 16, 14)
    street = {"edge_a": [-6.0, -8.0], "edge_b": [16.0, -8.0], "direction": [0.0, -1.0], "rule": S.INFERRED_STREET_RULE}
    e = {"opening_id": "d1", "centre": (10.1, 4.0), "outward": (1.0, 0.0)}
    steps = {"d1": {"end": 0.0, "face": (10.1, 4.0)}}
    dropped: list = []
    whole = S.street_paths([e], steps, plot, street, [rect(0, 0, 10, 8)], dropped=dropped)
    assert len(whole) == 1 and not dropped and "ends_at" not in whole[0]
    terrace = {"kind": "surface", "id": "terrace_1", "polygon": rect(10.9, -6.0, 13.0, 1.0)}
    cut = S.street_paths([e], steps, plot, street, [rect(0, 0, 10, 8)], stops=[terrace], dropped=dropped)
    assert len(cut) == 1 and cut[0]["ends_at"]["id"] == "terrace_1" and cut[0]["length"] < whole[0]["length"]
    far = {"opening_id": "d2", "centre": (11.5, 4.0), "outward": (1.0, 0.0)}          # its steps end clear of the house
    near = {"kind": "surface", "id": "terrace_2", "polygon": rect(11.4, 2.5, 12.0, 3.5)}
    S.street_paths([far], {"d2": {"end": 0.0, "face": (11.5, 4.0)}}, plot, street, [rect(0, 0, 10, 8)], stops=[near],
                   dropped=dropped)
    assert dropped and dropped[0]["stop"] == "terrace_2" and "UL129" in dropped[0]["reason"]


def test_boundary_gap_of_a_routed_path_is_only_where_its_end_meets_the_edge():
    plot = geom2d.ccw(rect(0, 0, 20, 10))
    poly = [(8.0, -0.0), (9.2, 0.0), (9.2, 4.0), (16.0, 4.0), (16.0, 5.2), (8.0, 5.2)]
    # a path that leaves the edge at x 8-9.2 and runs on inside along y 4-5.2 to x 16
    routed = {"polygon": poly, "routed": True}
    plain = {"polygon": poly}
    gap = lambda segs: sum(S.G.distance(s["start"], s["end"]) for s in segs if abs(s["start"][1]) < 1e-6 and abs(s["end"][1]) < 1e-6)
    long_edge = 20.0
    assert long_edge - gap(S.boundary_segments(plot, [routed], "hedge")) == pytest.approx(1.2 + S.INFERRED["gate_gap"], abs=0.01)
    assert long_edge - gap(S.boundary_segments(plot, [plain], "hedge")) > 1.2 + S.INFERRED["gate_gap"] + 5.0   # the old rule: the whole span


# ------------------------------------------------------------------------------------ thresholds and contracts
def test_named_thresholds_are_pinned_between_defaults_yaml_and_the_module():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["inferred_street"] == S.INFERRED_STREET
    assert S.INFERRED_STREET["street_w_m"] == S.ROADS["street_w_m"] and S.INFERRED_STREET["pave_m"] == S.STREET["pave_m"]
    assert S.INFERRED_STREET["plot_margin_m"] == S.INFERRED["plot_margin"]


def test_the_contracts_name_what_is_missing():
    rec = {"rule": S.INFERRED_STREET_RULE, "edge": 0, "edge_a": [0, 0], "edge_b": [1, 0], "direction": [0.0, -1.0],
           "axis": "-y", "source": "entrance doors", "opening_ids": [], "reason": "x"}
    assert K.check_inferred_street(rec) == []
    assert any("reason" in p for p in K.check_inferred_street(dict(rec, reason="")))
    assert any("unit vector" in p for p in K.check_inferred_street(dict(rec, direction=[0.0, -2.0])))
    assert any("axis" in p for p in K.check_inferred_street(dict(rec, axis="north")))
    assert any("rule" in p for p in K.check_inferred_street(dict(rec, rule="other")))
    path = {"opening_ids": ["d1"], "polygon": rect(0, 0, 1, 1), "route": [[0, 0], [1, 1]], "length": 1.4, "width": 1.2,
            "outward": [0, -1], "routed": True}
    assert K.check_routed_path(path) == []
    assert any("route" in p for p in K.check_routed_path(dict(path, route=[[0, 0]])))
    assert any("routed" in p for p in K.check_routed_path(dict(path, routed=False)))
