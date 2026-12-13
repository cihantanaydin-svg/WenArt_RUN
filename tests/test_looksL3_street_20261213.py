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
def main_of(axis, ids=("d1",), by="entrance_doors", source="entrance doors"):
    return {"axis": axis, "direction": S.AXES[axis], "source": source, "opening_ids": list(ids), "decided_by": by,
            "reason": "test"}


@pytest.mark.parametrize("axis,edge_check", [
    ("-y", lambda a, b: a[1] == b[1] == -8.0),
    ("+y", lambda a, b: a[1] == b[1] == 14.0),
    ("-x", lambda a, b: a[0] == b[0] == -6.0),
    ("+x", lambda a, b: a[0] == b[0] == 16.0),
])
def test_the_street_edge_is_the_one_in_front_of_the_main_facade(axis, edge_check):
    plot = rect(-6.0, -8.0, 16.0, 14.0)
    st = S.street_side(main_of(axis), OUTLINE, plot)
    assert st["axis"] == axis and st["edge"] is not None and edge_check(st["edge_a"], st["edge_b"])
    assert st["decided_by"] == "entrance_doors" and K.check_inferred_street(st) == []


def test_street_edge_on_a_plot_that_is_no_rectangle():
    plot = [(-6.0, -8.0), (16.0, -8.0), (20.0, 2.0), (16.0, 14.0), (-6.0, 14.0)]       # a bent east side
    st = S.street_side(main_of("+x"), OUTLINE, plot)
    assert {tuple(st["edge_a"]), tuple(st["edge_b"])} in ({(20.0, 2.0), (16.0, 14.0)}, {(16.0, -8.0), (20.0, 2.0)})


def test_the_main_facade_is_the_one_decision_and_street_side_does_not_decide_again(monkeypatch):
    calls = []
    monkeypatch.setattr(S, "main_facade", lambda *a, **k: calls.append(1))
    S.street_side(main_of("-y"), OUTLINE, rect(-6.0, -8.0, 16.0, 14.0))
    assert calls == []                                       # street_side takes the record it is given
    monkeypatch.undo()
    plan = plan_of(house(plot=rect(-6.0, -8.0, 16.0, 14.0)))
    assert plan["main_facade"] is plan["inferred"]["main"]    # the site plan decides once; inferred_site takes it
    assert any(a["field"] == "main_facade" and plan["main_facade"]["decided_by"] in a["reason"] for a in plan["assumed"])


# ------------------------------------------------------------------------------------------- the main facade, one decision
def ent(oid, axis, rise=0.0, main=False, solution="none", onto=None):
    rec = {"main": main, "solution": solution, **({"onto": onto} if onto else {}),
           **({"main_reason": "named as the building entrance"} if main else {})}
    return {"opening_id": oid, "level_id": "L0", "centre": (0.0, 0.0), "outward": S.AXES[axis], "axis": axis, "width": 0.9,
            "bottom": rise, "ground_z": 0.0, "rise": rise, "half_t": 0.1, "record": rec}


def decide(monkeypatch, ents, openings=(), outline=None):
    monkeypatch.setattr(S, "entrances", lambda *a, **k: ents)
    monkeypatch.setattr(S, "outer_openings", lambda *a, **k: [{"axis": ax, "opening": {"id": i}} for i, ax in openings])
    return S.main_facade({}, [], {}, outline or OUTLINE, None)


def test_the_readings_main_entrance_decides_first(monkeypatch):
    m = decide(monkeypatch, [ent("a", "-y"), ent("b", "-y"), ent("c", "+y", main=True)])
    assert m["axis"] == "+y" and m["decided_by"] == "reading_main_entrance" and m["opening_ids"] == ["c"]
    assert "named as the building entrance" in m["reason"] and K.check_main_facade(m) == []


def test_a_door_high_over_the_ground_with_no_flight_does_not_count(monkeypatch):
    balcony = ent("b1", "-y", rise=2.97, onto="a balcony")
    assert not S.reaches_ground(balcony) and S.reaches_ground(ent("s", "-y", rise=2.97, solution="steps"))
    assert S.reaches_ground(ent("g", "-y", rise=0.0))
    m = decide(monkeypatch, [balcony, ent("b2", "-y", rise=3.0), ent("c", "+y")])
    assert m["axis"] == "+y" and m["decided_by"] == "entrance_doors" and "b1" in m["reason"] and "do not count" in m["reason"]


def test_openings_then_the_longest_facade_are_inside_main_facade(monkeypatch):
    m = decide(monkeypatch, [ent("b1", "-y", rise=3.0)], openings=[("w1", "+x"), ("w2", "+x"), ("w3", "-x")])
    assert m["axis"] == "+x" and m["decided_by"] == "outside_openings" and m["source"].startswith("most outside openings")
    wide = rect(0.0, 0.0, 20.0, 8.0)                               # long sides face +-y: the front one
    m = decide(monkeypatch, [], outline=wide)
    assert m["axis"] == "-y" and m["decided_by"] == "longest_facade" and "longest facade" in m["source"] and not m["opening_ids"]
    tall = rect(0.0, 0.0, 8.0, 20.0)                               # long sides face +-x: the plus one on a tie
    assert decide(monkeypatch, [], outline=tall)["axis"] == "+x"
    assert S.main_facade({}, [], {}, [], None)["decided_by"] == "drawing_front"


def _box():
    pts = [(0, 0), (30, 0), (30, 16), (0, 16)]
    walls = [{"id": f"w{i}", "level_id": "L0", "start": list(pts[i]), "end": list(pts[(i + 1) % 4]), "thickness": 0.25,
              "exterior": True} for i in range(4)]
    doors = [{"id": "dd", "type": "door", "wall_id": "w0", "level_id": "L0", "center": [15.0, 0.0], "width": 1.0,
              "height": 2.1, "sill_height": 0.0}]
    site = {"ground": {"levels": [{"side": "all", "z": {"value": 0.0, "method": "vector"}}]}, "decor": [],
            "boundary_walls": []}
    return {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.8}], "walls": walls, "openings": doors,
            "rooms": [], "slabs": [], "site": site, "facade": {}}


def _cameras(street_on, monkeypatch, corridor=None):
    from wenart.blender import exterior as E
    if corridor is not None:
        monkeypatch.setitem(S.INFERRED_STREET, "view_corridor_m", corridor)
    monkeypatch.setitem(S.INFERRED_STREET, "enabled", street_on)
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)      # real19: no door at grade, no forecourt
    b = _box()
    outline, _ = geom2d.wall_outline(b["walls"])
    plan = S.site_plan(b, b["levels"], outline, "full", options=O.site_options(b, "auto"))
    model = E.build_model(b, b["levels"], None, plan)
    plans, _dropped = E.plan_exterior(model, b, b["levels"], plan["plot"], variant="base", main=plan["main_facade"])
    return plan, {p["name"] for p in plans}


def test_inferring_a_street_never_shrinks_the_exterior_camera_set(monkeypatch):
    # L3 lost real19's frontal view (ext_6): a neighbour house stood where the camera stood
    _p, off = _cameras(False, monkeypatch)
    monkeypatch.undo()
    plan, on = _cameras(True, monkeypatch)
    assert plan["inferred"]["street"] is not None and plan["neighbour_houses"]["houses"]
    assert off <= on and "ext_6" in on
    monkeypatch.undo()
    _p, bare = _cameras(True, monkeypatch, corridor=0.0)                    # the test sees what the corridor prevents
    assert "ext_6" not in bare


def test_neighbour_houses_stay_out_of_the_strip_in_front_of_the_main_facade(monkeypatch):
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    plan = plan_of(house())
    main = plan["main_facade"]
    corridor = Polygon(S.view_corridor(OUTLINE, main["direction"]))
    assert corridor.area > 100.0 and plan["neighbour_houses"]["houses"]
    for h in plan["neighbour_houses"]["houses"]:
        assert Polygon(h["footprint"]).intersection(corridor).area < 0.01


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
    assert 60.0 <= S.INFERRED_STREET["street_half_length_m"] <= 100.0                  # the neighbour ring and a plot more
    import inspect
    body = inspect.getsource(S)
    for key in S.INFERRED_STREET:                                                       # every named value is read
        assert f'["{key}"]' in body.replace('INFERRED_STREET["' + key + '"] =', ""), key


def test_the_contracts_name_what_is_missing():
    rec = {"rule": S.INFERRED_STREET_RULE, "edge": 0, "edge_a": [0, 0], "edge_b": [1, 0], "direction": [0.0, -1.0],
           "axis": "-y", "source": "entrance doors", "decided_by": "entrance_doors", "opening_ids": [], "reason": "x"}
    assert K.check_inferred_street(rec) == []
    assert any("reason" in p for p in K.check_inferred_street(dict(rec, reason="")))
    assert any("unit vector" in p for p in K.check_inferred_street(dict(rec, direction=[0.0, -2.0])))
    assert any("axis" in p for p in K.check_inferred_street(dict(rec, axis="north")))
    assert any("rule" in p for p in K.check_inferred_street(dict(rec, rule="other")))
    path = {"opening_ids": ["d1"], "polygon": rect(0, 0, 1, 1), "route": [[0, 0], [1, 1]], "length": 1.4, "width": 1.2,
            "outward": [0, -1], "routed": True,
            "areas": [{"id": "path_access_street_d1_0", "kind": "path", "polygon": rect(0, 0, 1, 1)}]}
    assert K.check_routed_path(path) == []
    assert any("route" in p for p in K.check_routed_path(dict(path, route=[[0, 0]])))
    assert any("routed" in p for p in K.check_routed_path(dict(path, routed=False)))
    assert any("areas" in p for p in K.check_routed_path(dict(path, areas=[])))
    assert any("decided_by" in p for p in K.check_main_facade({"axis": "-y", "direction": [0, -1], "opening_ids": [],
                                                                "source": "x", "reason": "y"}))


# ------------------------------------------------------------------------------------------- length, drawn drive, slopes
def test_the_inferred_street_is_as_long_as_the_named_half_length_says(monkeypatch):
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    plot = [(-6.0, -8.0), (16.0, -8.0), (16.0, 14.0), (-6.0, 14.0)]
    half = S.INFERRED_STREET["street_half_length_m"]
    street, line, eu, _eo = S._edge_street(plot, 0, half)                  # the edge's middle +- half, not 1000 m
    xs = [p[0] for p in street.exterior.coords]
    assert max(xs) - min(xs) == pytest.approx(2.0 * half) and (max(xs) + min(xs)) / 2.0 == pytest.approx(5.0)
    assert S._edge_street(plot, 0)[0].bounds[2] - S._edge_street(plot, 0)[0].bounds[0] > 1500.0   # a drive's street: as before
    monkeypatch.setitem(S.INFERRED_STREET, "street_half_length_m", 12.0)    # shorter than the ground extent: it shows
    plan = plan_of(house(plot=rect(-6.0, -8.0, 16.0, 14.0)))
    px = [p[0] for a in roads(plan) for p in a["polygon"]]
    assert max(px) - min(px) <= 24.0 + 1e-6 and plan["streets"]["lamps"]
    assert len(plan["streets"]["lamps"]) <= 2 * int(24.0 / 10.0) + 4


def test_a_drawn_drive_that_stops_short_of_the_plot_points_the_street_at_its_edge():
    plot = rect(-6.0, -8.0, 40.0, 14.0)                                 # the drive ends 18 m short of the east edge
    plan = plan_of(house(plot=plot, drive=rect(10.4, 2.0, 22.0, 5.0)))
    st = plan["inferred"]["street"]
    assert st is not None and st["decided_by"] == "drawn_drive" and st["axis"] == "+x"
    assert st["edge_a"][0] == st["edge_b"][0] == 40.0 and "points at this edge" in st["source"]
    assert not st["opening_ids"] and K.check_inferred_street(st) == []
    # the main facade itself is still decided once, by the doors
    assert plan["main_facade"]["decided_by"] != "drawn_drive"


def test_a_drive_that_reaches_the_edge_is_joined_and_no_street_is_inferred():
    plan = plan_of(house(plot=rect(-6.0, -8.0, 16.0, 14.0), drive=rect(11.0, -8.0, 14.0, -1.0)))
    assert plan["inferred"]["street"] is None and roads(plan)


def _slope(a, b):
    from wenart.levels import terrain as T
    surf = T.fit_surface([(x, y, a * x + b * y) for x, y in ((-40, -40), (40, -40), (40, 40), (-40, 40))])
    return {"kind": "planar", "surface": surf, "z": {}, "rect": [0, 0, 10, 8]}


def test_a_routed_path_on_a_slope_is_straight_legs_that_the_grading_steps_and_pins():
    from wenart.blender import grading as GR
    terrain = _slope(0.05, 0.06)
    gz = lambda x, y: S.ground_z(terrain, x, y)
    plot = rect(-6, -8, 16, 14)
    street = {"edge_a": [-6.0, -8.0], "edge_b": [16.0, -8.0], "direction": [0.0, -1.0], "rule": S.INFERRED_STREET_RULE}
    e = {"opening_id": "d1", "centre": (10.1, 4.0), "outward": (1.0, 0.0), "ground_z": gz(10.1, 4.0)}
    steps = {"d1": {"end": 0.0, "face": (10.1, 4.0)}}
    dropped: list = []
    paths = S.street_paths([e], steps, plot, street, [rect(0, 0, 10, 8)], dropped=dropped, terrain=terrain)
    assert len(paths) == 1 and not dropped and paths[0]["routed"] and len(paths[0]["areas"]) >= 3   # legs and landings
    legs = [a for a in paths[0]["areas"] if not a.get("landing")]
    assert len(legs) >= 2 and K.check_routed_path(paths[0]) == []
    for leg in legs:
        rec = GR.path_plan(leg, gz)
        assert "not a straight strip" not in (rec.get("reason") or ""), rec.get("reason")
        assert GR.strip_frame(leg["polygon"]) is not None
    assert any(GR.path_plan(leg, gz)["graded"] for leg in legs)             # the slope is real: some leg is stepped or sloped


def test_a_path_whose_start_is_far_from_the_threshold_is_dropped_with_a_finding():
    terrain = _slope(0.0, 0.0)
    plot = rect(-6, -8, 16, 14)
    street = {"edge_a": [-6.0, -8.0], "edge_b": [16.0, -8.0], "direction": [0.0, -1.0], "rule": S.INFERRED_STREET_RULE}
    e = {"opening_id": "d1", "centre": (10.1, 4.0), "outward": (1.0, 0.0), "ground_z": 2.97}      # a balcony door
    dropped: list = []
    paths = S.street_paths([e], {"d1": {"end": 0.0, "face": (10.1, 4.0)}}, plot, street, [rect(0, 0, 10, 8)],
                           dropped=dropped, terrain=terrain)
    assert paths == [] and len(dropped) == 1 and dropped[0]["finding"] is True
    assert "2.97" in dropped[0]["reason"] and str(S.INFERRED_STREET["start_mismatch_m"]) in dropped[0]["reason"] \
        or "bridge" in dropped[0]["reason"]
    near = dict(e, ground_z=0.4)                                         # within the tolerance: kept
    ok = S.street_paths([near], {"d1": {"end": 0.0, "face": (10.1, 4.0)}}, plot, street, [rect(0, 0, 10, 8)],
                        terrain=terrain)
    assert len(ok) == 1


def test_a_street_side_entrance_that_cannot_be_reached_is_a_finding_not_silence(monkeypatch):
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    b = house(plot=rect(-6.0, -8.0, 16.0, 14.0))
    plain = plan_of(copy.deepcopy(b))
    assert plain["inferred"]["street"] is not None
    # the reading says the doors on the street side open high over the ground and no flight reaches them
    b["site"]["entrances"] = [{"door_id": "d_L-1_001", "level_id": "L-1", "centre": [2.125, 0.125],
                               "outward": [0.0, -1.0], "width": 1.0, "main": True,
                               "main_reason": "named as the building entrance", "rise": 3.0, "solution": "none",
                               "onto": "a balcony", "ground_z": -3.2, "threshold_z": -0.2}]
    plan = plan_of(b)
    inf = plan["inferred"]
    assert inf.get("unreachable"), "the street side has no entrance that reaches the ground"
    assert any("visitor check Q9" in (a.get("reason") or "") and str(a["field"]).startswith("entrance_unreachable")
               for a in plan["assumed"])
    assert plan["main_facade"]["decided_by"] == "reading_main_entrance"
    assert any("balcony" in w and "cannot be reached" in w for w in plan["warnings"])


def test_a_street_facing_door_whose_path_is_stopped_by_a_drawn_surface_is_a_finding(monkeypatch):
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    b = house(plot=rect(-6.0, -8.0, 16.0, 14.0))
    b["site"]["paving"] = [{"id": "sp_canopy", "polygon": [list(p) for p in rect(0.8, -3.0, 3.5, -1.7)], "z": 0.0,
                            "material": None, "colour": None, "area_id": None, "source": "site_plan", "build": True,
                            "evidence": []}]
    plan = plan_of(b)
    gone = plan["inferred"]["paths_dropped"]
    assert gone and all(d["finding"] for d in gone)
    assert any("faces the street and no path leads" in w and "visitor check Q9" in w for w in plan["warnings"])
