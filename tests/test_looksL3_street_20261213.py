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
    from wenart.blender import exterior as EX
    body = inspect.getsource(S) + inspect.getsource(EX)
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


# ------------------------------------------------------------------------------------- neighbour fences and the cameras
def _box_plan(monkeypatch):
    from wenart.blender import exterior as E
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    b = _box()
    outline, _ = geom2d.wall_outline(b["walls"])
    plan = S.site_plan(b, b["levels"], outline, "full", options=O.site_options(b, "auto"))
    model = E.build_model(b, b["levels"], None, plan)
    plans, dropped = E.plan_exterior(model, b, b["levels"], plan["plot"], variant="base", main=plan["main_facade"])
    return plan, model, plans, dropped


def test_no_neighbour_plot_or_fence_lies_in_the_view_corridor(monkeypatch):
    plan, _m, _p, _d = _box_plan(monkeypatch)
    corridor = Polygon(S.view_corridor(geom2d.wall_outline(_box()["walls"])[0], plan["main_facade"]["direction"]))
    assert plan["neighbours"]
    for nb in plan["neighbours"]:
        assert Polygon(nb["polygon"]).intersection(corridor).area < 0.01
        assert all(not corridor.intersects(__import__("shapely.geometry", fromlist=["LineString"]).LineString(
            [s["start"], s["end"]])) for s in nb["fence"])


def test_no_camera_stands_in_a_neighbour_plot_and_no_fence_crosses_its_sight_line(monkeypatch):
    from shapely.geometry import LineString
    plan, model, plans, _d = _box_plan(monkeypatch)
    near = S.INFERRED_STREET["fence_sight_clear_m"]
    assert model.neighbour_fences and model.neighbour_plots and plans
    for p in plans:
        pos = (p["position"][0], p["position"][1])
        if p["view"] != "aerial":
            assert not any(Polygon(nb["polygon"]).contains(Point(pos)) for nb in plan["neighbours"]), p["name"]
            line = LineString([pos, tuple(p["target"][:2])])
            for nb in plan["neighbours"]:
                for sgm in nb["fence"]:
                    hit = line.intersection(LineString([sgm["start"], sgm["end"]]))
                    assert hit.is_empty or Point(pos).distance(hit) > near, (p["name"], nb["id"], sgm["kind"])
    # the model refuses a camera in a plot and a view with a fence in front
    nb = plan["neighbours"][0]
    c = Polygon(nb["polygon"]).representative_point()
    assert model.inside((c.x, c.y, S.ground_z(model.terrain, c.x, c.y) + 1.45)) in ("neighbour plot", "neighbour")
    assert model.inside((c.x, c.y, S.ground_z(model.terrain, c.x, c.y) + 30.0)) not in ("neighbour plot", "neighbour")   # an aerial view is over it
    seg = nb["fence"][0]
    mid = G.segment_midpoint(seg["start"], seg["end"])
    out_pt = (mid[0] + 2.0, mid[1] + 2.0)
    assert model.fence_on_sight(out_pt, (mid[0] - 3.0, mid[1] - 3.0)) is not None


# ----------------------------------------------------------------------- the reading's door level against the terrain (S1)
def _record(door="d_L-1_001", z=2.5, main=True):
    return {"door_id": door, "level_id": "L-1", "centre": [2.125, 0.125], "outward": [0.0, -1.0], "width": 1.0,
            "main": main, "main_reason": "named as the building entrance", "rise": 0.0, "solution": "none",
            "ground_z": z, "threshold_z": z}


def test_ground_conflict_names_both_levels_and_ignores_a_door_that_fits_the_terrain():
    b = house(plot=rect(-6.0, -8.0, 16.0, 14.0))
    terrain = S.terrain_model(b, OUTLINE, 0.0)
    flush = {"opening_id": "d", "centre": (2.125, 0.125), "outward": (0.0, -1.0), "half_t": 0.125, "bottom": 2.5,
             "ground_z": 2.5, "rise": 0.0, "width": 1.0, "record": {"main": True}}
    c = S.ground_conflict(flush, terrain)
    tz = S.ground_z(terrain, 2.125, -0.3)
    assert c and c["gap"] == pytest.approx(abs(2.5 - tz), abs=0.01) and "threshold" in c["reason"] and "ground marks" in c["reason"]
    assert S.ground_conflict(dict(flush, ground_z=tz, bottom=tz), terrain) is None             # it fits
    assert S.ground_conflict(dict(flush, rise=2.0), terrain) is None                          # steps bridge their own height
    assert S.ground_conflict({k: v for k, v in flush.items() if k != "record"}, terrain) is None   # no record: no claim
    assert S.ground_conflict(flush, None) is None
    assert not S.reaches_ground(flush, terrain) and S.reaches_ground(flush)


def test_a_main_entrance_in_conflict_with_the_terrain_decides_nothing_and_is_a_finding(monkeypatch):
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    b = house(plot=rect(-6.0, -8.0, 16.0, 14.0))
    b["site"]["entrances"] = [_record()]
    plan = plan_of(b)
    assert plan["main_facade"]["decided_by"] != "reading_main_entrance"
    assert "conflict with the terrain" in plan["main_facade"]["reason"]
    inf = plan["inferred"]
    assert [c["opening_id"] for c in inf["conflicts"]] == ["d_L-1_001"]
    assert any("reading conflict" in w and "ground marks" in w for w in plan["warnings"])
    assert any(a["field"] == "entrance_conflict:d_L-1_001" for a in plan["assumed"])
    assert not any("d_L-1_001" in p["opening_ids"] for p in inf["paths"])               # no path is built to it


def test_no_forecourt_is_inferred_to_a_door_in_conflict_with_the_terrain():
    b = house()
    b["site"]["entrances"] = [_record()]
    terrain = S.terrain_model(b, OUTLINE, 0.0)
    plot = S.inferred_plot(OUTLINE)
    assert S.inferred_forecourt(b, b["levels"], terrain, OUTLINE, None, plot) is None
    b["site"]["entrances"] = [_record(z=S.ground_z(terrain, 2.125, -0.3))]
    assert S.inferred_forecourt(b, b["levels"], terrain, OUTLINE, None, plot) is not None


# --------------------------------------------------------------------------- the streets the drawing names (S3)
def _named(axis, name, at, k=1):
    return {"id": f"street_{axis}_{k}", "side": axis, "name": name, "at": list(at), "source": "documents",
            "evidence": [{"file": "plan.dwg", "page": 1, "layer": "T", "entity": f"TEXT:{k}", "method": "vector",
                          "confidence": 1.0}]}


def test_street_texts_become_the_plot_sides_they_lie_on():
    from wenart.ingest import facades as FC
    outline = Polygon(OUTLINE)
    items = [{"text": "a", "at": (5.0, -8.0)}, {"text": "b", "at": (5.0, 20.0)}, {"text": "c", "at": (20.0, 4.0)},
             {"text": "d", "at": (-5.0, 4.0)}, {"text": "e", "at": (5.0, 4.0)}]
    sides = [(ax, it["text"]) for ax, it in FC.street_sides(outline, items)]
    assert sides == [("-y", "a"), ("+y", "b"), ("+x", "c"), ("-x", "d")]            # the text inside the box has no side
    assert FC.street_sides(None, items) == []


def test_the_reading_writes_the_streets_the_drawing_names_with_their_evidence():
    from wenart.ingest import completion as C
    b = copy.deepcopy(EXAMPLE)
    lid = b["levels"][0]["id"]
    xs = [p[0] for p in OUTLINE]
    side = {lid: [{"kind": "street", "text": "  Elm   Street ", "at": [5.0, -9.0], "entity": "TEXT:1", "layer": "T"},
                  {"kind": "street", "text": "Elm Street", "at": [6.0, -9.5], "entity": "TEXT:2", "layer": "T"},
                  {"kind": "party", "text": "party", "at": [20.0, 4.0]},
                  {"kind": "street", "text": "Oak Road", "at": [max(xs) + 12.0, 4.0], "entity": "TEXT:3", "layer": "T"}]}
    recs = C._street_records(b, side, {lid: {"id": "r1", "file": "plan.dwg", "page": 1}})
    assert [(r["side"], r["name"]) for r in recs] == [("-y", "Elm Street"), ("+x", "Oak Road")]    # one per side and name
    assert K.check_site_streets(recs) == [] and recs[0]["evidence"][0]["file"] == "plan.dwg"
    assert any("evidence" in p for p in K.check_site_streets([dict(recs[0], evidence=[])]))
    # the reader's rule: a street word outside the drawing's own box is no street (classify.street_word_texts)
    box = [0.0, 0.0, 100.0, 100.0]
    side2 = {lid: [{"kind": "street", "text": "Elm Street", "at": [5.0, -9.0], "point": [50.0, 50.0], "entity": "T1"},
                   {"kind": "street", "text": "Stray Road", "at": [max(xs) + 12.0, 4.0], "point": [150.0, 50.0],
                    "entity": "T2"}]}
    recs = C._street_records(b, side2, {lid: {"id": "r1", "file": "plan.dwg", "page": 1, "box": box}})
    assert [(r["side"], r["name"]) for r in recs] == [("-y", "Elm Street")]
    assert any("side" in p for p in K.check_site_streets([dict(recs[0], side="north")]))


def _txt(text, point, i):
    from types import SimpleNamespace as NS
    return NS(id=f"T{i}", text=text, point=point, layer="TXT", evidence={"entity": f"E{i}", "layer": "TXT"}, height=0.0,
              box=None, rotation_deg=0.0)


def _region(texts, box=(0.0, 0.0, 100.0, 100.0), gbox=(10.0, 10.0, 90.0, 90.0), shared=None):
    from types import SimpleNamespace as NS
    return NS(file="plan.dwg", box=box, geometry_box=gbox, metres_per_unit=0.01, texts=texts,
              sheet=NS(_text_regions=shared or {}), features={"room_labels": 4, "door_swings": 5, "site_words": False})


def test_the_street_text_verdict_is_the_readers_and_the_completion_applies_it():
    """Review pass 3 of L3, S1: a legend or title-block address inside the region's box is no street; nor is a text that
    three regions of the sheet carry; ``place`` travels on the side text, ``_street_records`` obeys it."""
    from wenart.ingest import completion as C
    from wenart.sheets import classify as CL
    from wenart.sheets import storeys as ST
    from wenart.sheets import titles as T
    inside = _txt("Elm Street", (50.0, 5.0), 1)                  # inside the box, outside the outline: a legend / caption
    near = _txt("Oak Road", (50.0, 50.0), 2)
    addr = _txt("Pine Avenue", (50.0, 60.0), 3)
    shared = {T.fold("Pine Avenue"): CL.SHEET_TEXT_REGIONS}
    reg = _region([inside, near, addr], shared=shared)
    assert [CL.street_text_place(reg, t, True) for t in (inside, near, addr)] == ["outside_outline", "keep", "sheet_text"]
    assert CL.street_text_place(reg, addr, False) == "keep"      # a key drawing: the sheet-text rule is off
    kept, excluded = CL.street_word_texts(reg, True)
    assert excluded.get("outside_outline") == ["Elm Street"] and excluded.get("sheet_text") == ["Pine Avenue"]
    rows = ST.side_texts(reg, [(t, "plan.dwg") for t in (inside, near, addr)])
    assert {r["text"]: r.get("place") for r in rows if r["kind"] == "street"} == {
        "Elm Street": "outside_outline", "Oak Road": "keep", "Pine Avenue": "sheet_text"}
    # an address (a number word and a number) inside the outline is no street either: the title block's office address
    from wenart.textfold import has_house_number
    assert all(has_house_number(t) for t in ("Marmara Cad. 1. Erenler Merkezi No:22/78", "HALIL ORMAN CAD.NO:101", "Elm St Nr. 4"))
    assert not any(has_house_number(t) for t in ("Elm Street", "Nora Street", "Anno Road", "Number Road", "Sokak 12"))
    shared_addr = _txt("Elm Street No: 5", (50.0, 70.0), 5)
    reg_sh = _region([shared_addr], shared={T.fold("Elm Street No: 5"): CL.SHEET_TEXT_REGIONS})
    assert ST.side_texts(reg_sh, [(shared_addr, "plan.dwg")])[0]["place"] == "address"         # also when repeated
    adr = _txt("Elm Street No: 22", (50.0, 52.0), 4)
    got = ST.side_texts(_region([adr]), [(adr, "plan.dwg")])
    assert [(r["text"], r["place"]) for r in got] == [("Elm Street No: 22", "address")]
    b = copy.deepcopy(EXAMPLE)
    lid = b["levels"][0]["id"]
    side = {lid: [dict(r, at=[5.0, -9.0 - i]) for i, r in enumerate(rows) if r["kind"] == "street"]}
    recs = C._street_records(b, side, {lid: {"id": "r1", "file": "plan.dwg", "page": 1}})
    assert [r["name"] for r in recs] == ["Oak Road"]            # the one the reader keeps
    assert C._street_records(b, {lid: [dict(r, at=[5.0, -9.0]) for r in rows[:1]]}, {lid: {}}) == []


def test_a_text_the_count_rule_calls_sheet_text_is_a_site_note_when_it_repeats_in_the_building_frame(monkeypatch):
    """Coordinator's decision after review pass 3: a text in >= SHEET_TEXT_REGIONS regions is sheet text when it stands at one
    place in the SHEET frame (a stamp); a street name that stands at one place in the BUILDING frame beside each storey's plan
    (the regions' sheet points differ, each plan's own transform brings them together) is a repeated site annotation, kept with
    its evidence; with a house number it is an address."""
    from wenart.ingest import completion as C
    from wenart.sheets import classify as CL

    class Lvl:
        def __init__(self, b, lid, texts=None):
            self.outline = Polygon(OUTLINE)
    monkeypatch.setattr(C, "Level", Lvl)
    mirror = lambda ox: {"transform_to_building": [-0.01, 0.0, ox, 0.0, 0.01, 0.0]}
    lids = ["L1", "L2", "L3"]

    def case(points, at, place="sheet_text", text="Elm Street"):
        side = {l: [{"kind": "street", "text": text, "point": list(p), "at": list(at), "place": place, "entity": "E", "layer": "T"}]
                for l, p in zip(lids, points)}
        regs = {l: dict({"id": f"r{k}", "file": "plan.dwg", "page": 1}, **mirror(100.0 * (k + 1))) for k, l in enumerate(lids)}
        return C._street_records({"levels": []}, side, regs)
    below = (5.0, -9.0)                                           # beside the outline, in the building frame
    # sheet-frame repeat: one sheet point in the three regions (a stamp): stays sheet text, no street
    same = [(3000.0, 4000.0)] * 3
    assert case(same, below) == []
    # building-frame repeat: three different sheet points, the same building point: a street, with the evidence
    recs = case([(9500.0, 10.0), (19500.0, 10.0), (29500.0, 10.0)], below)
    assert [(r["side"], r["name"]) for r in recs] == [("-y", "Elm Street")]
    ev = recs[0]["evidence"][0]
    assert ev["decided_by"] == "repeated_site_note" and ev["regions"] == 3 and ev["spread_m"] == 0.0 and K.check_site_streets(recs) == []
    # the same with a house number: an address (the reader's verdict), never a street
    assert case([(9500.0, 10.0), (19500.0, 10.0), (29500.0, 10.0)], below, place="address", text="Elm Street No: 4") == []
    # texts of the three regions that do not agree in the building frame: sheet text; one plan region only: no repeat to speak of
    far = {l: [{"kind": "street", "text": "Elm Street", "point": [9500.0 * (k + 1), 10.0], "at": [5.0 + 9.0 * k, -9.0],
                "place": "sheet_text"}] for k, l in enumerate(lids)}
    assert C._street_records({"levels": []}, far, {l: {"id": f"r{k}"} for k, l in enumerate(lids)}) == []
    rows = [{"region": f"r{k}", "point": [1000.0 * k, 5.0], "at": [5.0, -9.0], "scale": 0.01} for k in range(1)]
    assert CL.site_note_verdict(rows) is None
    v = CL.site_note_verdict(rows + [{"region": "r2", "point": [2000.0, 5.0], "at": [5.5, -9.0], "scale": 0.01}])
    assert v["verdict"] == "site_note" and v["regions"] == 2 and v["spread_m"] == 0.5
    two = case([(9500.0, 10.0), (19500.0, 10.0)], below)       # two plans show it (a section carries the third): enough
    assert [r["evidence"][0]["regions"] for r in two] == [2]
    assert case([(3000.0, 4000.0)] * 2, below) == []            # two plans, one sheet place: a stamp
    # a text farther from the outline than the street reach is no street beside the plot
    assert case([(9500.0, 10.0), (19500.0, 10.0), (29500.0, 10.0)], (5.0, -9.0 - CL.SITE_NOTE["reach_m"] - 1.0)) == []


def test_the_side_texts_of_a_mirrored_plan_land_where_the_region_maps_them():
    """Review pass 3 of L3, B2: ``point`` is in the sheet's units, the frame of the region record; a mirrored plan has a
    negative scale in the region's ``transform_to_building`` that the extraction's transform does not carry."""
    from wenart.ingest import completion as C
    info = {"side_texts": [{"kind": "street", "text": "Elm Street", "point": [10.0, 20.0]},
                           {"kind": "party", "text": "party", "point": [-5.0, 8.0]}]}
    extraction_frame = lambda ex, pt: (pt[0] * 0.01 + 1.0, pt[1] * 0.01 + 2.0)       # the unmirrored one
    mirrored = {"transform_to_building": [-0.01, 0.0, 3.0, 0.0, 0.01, 4.0]}
    got = C._side_points(info, mirrored, None, extraction_frame)
    assert [tuple(round(v, 4) for v in g["at"]) for g in got] == [(2.9, 4.2), (3.05, 4.08)]
    assert got[0]["point"] == [10.0, 20.0] and got[0]["kind"] == "street"          # the sheet point stays
    swapped = {"transform_to_building": [0.0, 0.01, 1.0, -0.01, 0.0, 2.0]}          # a rotated one
    assert tuple(round(v, 4) for v in C._side_points(info, swapped, None, extraction_frame)[0]["at"]) == (1.2, 1.9)
    plain = C._side_points(info, {}, None, extraction_frame)                       # no transform: the extraction's
    assert tuple(round(v, 4) for v in plain[0]["at"]) == (1.1, 2.2)
    assert C._side_points(None, mirrored, None, extraction_frame) == []


def test_a_plot_with_two_named_sides_gets_two_streets_and_neighbours_only_on_the_other_sides(monkeypatch):
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    plot = rect(-6.0, -8.0, 16.0, 14.0)
    b = house(plot=plot)
    b["site"]["streets"] = [_named("-y", "Elm Street", (5.0, -10.0)), _named("+x", "Oak Road", (30.0, 4.0), 2)]
    plan = plan_of(b)
    streets = plan["inferred"]["streets"]
    assert sorted(x["axis"] for x in streets) == ["+x", "-y"] and all(x["decided_by"] == "drawn_street" for x in streets)
    assert plan["inferred"]["street"]["axis"] == plan["main_facade"]["axis"] == "-y"        # the entrance's street first
    assert plan["inferred"]["street"]["name"] == "Elm Street" and "Elm Street" in plan["inferred"]["street"]["source"]
    ring = Polygon(plot)
    for x in streets:
        assert K.check_inferred_street(x) == [] and x["evidence"]
    road = [Polygon(a["polygon"]) for a in plan["areas"] if a["kind"] == "road"]
    mid = S.STREET["pave_m"] + S.ROADS["street_w_m"] / 2.0
    assert any(q.contains(Point(5.0, -8.0 - mid)) for q in road)                                   # one south of the plot
    assert any(q.contains(Point(16.0 + mid, 4.0)) for q in road)                                   # one east of it
    assert all(q.intersection(ring).area < 0.01 for q in road)
    assert all(a["source"] == "documents" and not a["inferred"] for a in plan["areas"] if a["kind"] in ("road", "pavement"))
    assert plan["neighbours"], "the other sides keep their neighbours"
    depth = 2 * S.STREET["pave_m"] + S.ROADS["street_w_m"]                  # a named street with its two pavements
    across = {"-y": [], "+x": []}
    surfaces = [Polygon(a["polygon"]) for a in plan["areas"] if a["kind"] in ("road", "pavement")]
    for nb in plan["neighbours"]:
        poly = Polygon(nb["polygon"])
        c = poly.centroid
        assert all(q.distance(poly) >= S.NEIGHBOURS["verge_m"] - 1e-6 for q in surfaces), nb["id"]      # none on the street
        if c.y < -8.0:
            across["-y"].append(c.y)
        if c.x > 16.0:
            across["+x"].append(c.x)
    # review pass 3 of L3, S3: a named side is not left empty, its plots stand across the street and its pavements
    assert across["-y"] and max(across["-y"]) < -8.0 - depth and across["+x"] and min(across["+x"]) > 16.0 + depth
    for h in plan["neighbour_houses"]["houses"]:
        assert not any(q.intersects(Polygon(h["footprint"])) for q in surfaces)
    assert any(a["field"] == "street_side:+x" for a in plan["assumed"])


def test_streets_on_every_side_close_a_ring_that_never_fills_the_plot(monkeypatch):
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    plot = rect(-6.0, -8.0, 16.0, 14.0)
    b = house(plot=plot)
    b["site"]["streets"] = [_named("-y", "A", (5.0, -10.0), 1), _named("+y", "B", (5.0, 20.0), 2),
                            _named("+x", "C", (30.0, 4.0), 3), _named("-x", "D", (-20.0, 4.0), 4)]
    plan = plan_of(b)
    assert len(plan["inferred"]["streets"]) == 4 and plan["neighbours"], "the plots across the ring stay"
    assert all(Polygon(n["polygon"]).distance(Polygon(plot)) > 2 * S.STREET["pave_m"] + S.ROADS["street_w_m"]
               for n in plan["neighbours"])
    centre = Point(5.0, 3.0)
    for a in plan["areas"]:
        if a["kind"] in ("road", "pavement"):
            assert len(a["polygon"]) >= 3 and not Polygon(a["polygon"]).contains(centre), a["id"]
            assert Polygon(a["polygon"]).intersection(Polygon(plot)).area < 0.05, a["id"]


def test_a_drawn_drive_that_makes_a_street_keeps_it_over_the_named_streets(monkeypatch):
    plot = rect(-6.0, -8.0, 16.0, 14.0)
    b = house(plot=plot, drive=rect(11.0, -8.0, 14.0, -1.0))
    b["site"]["streets"] = [_named("+y", "B", (5.0, 20.0))]
    plan = plan_of(b)
    assert plan["inferred"]["street"] is None and plan["inferred"]["streets"] == []


# ------------------------------------------------------------ a drawn elevation's sight line is kept free like the frontal one
def _elevation_cameras(monkeypatch, strips_main_only=False):
    from wenart.blender import exterior as E
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    b = _box()
    b["facade"] = {"elevations": [{"region_id": "r9", "side": "east", "view_bearing_deg": 180.0}]}   # looks -x at the +x face
    if strips_main_only:
        monkeypatch.setattr(S, "view_strips", lambda building, outline, main: [S.view_corridor(outline, main["direction"])])
    outline, _ = geom2d.wall_outline(b["walls"])
    plan = S.site_plan(b, b["levels"], outline, "full", options=O.site_options(b, "auto"))
    model = E.build_model(b, b["levels"], None, plan)
    plans, dropped = E.plan_exterior(model, b, b["levels"], plan["plot"], variant="base", main=plan["main_facade"])
    return plan, outline, plans, dropped


def test_a_drawn_elevation_keeps_its_distance_and_lens_when_a_neighbour_plot_would_stand_on_its_line(monkeypatch):
    plan, outline, plans, _d = _elevation_cameras(monkeypatch, strips_main_only=True)
    east = Polygon(S.view_corridor(outline, (1.0, 0.0)))
    assert any(Polygon(nb["polygon"]).intersection(east).area > 1.0 for nb in plan["neighbours"]), \
        "without the rule a neighbour plot stands in the elevation's strip"
    monkeypatch.undo()
    plan, outline, plans, dropped = _elevation_cameras(monkeypatch)
    east = Polygon(S.view_corridor(outline, (1.0, 0.0)))
    for nb in plan["neighbours"]:
        assert Polygon(nb["polygon"]).intersection(east).area < 0.01
        assert not any(east.intersects(LineString_([s["start"], s["end"]])) for s in nb["fence"])
    for h in plan["neighbour_houses"]["houses"]:
        assert Polygon(h["footprint"]).intersection(east).area < 0.01
    ev = next(p for p in plans if p["view"] == "elevation")
    assert ev["lens_mm"] >= S.INFERRED_STREET["elevation_lens_min_mm"] and "moved" not in (ev["warning"] or "")
    assert ev["placement"].startswith(f"{ev['placement'].split(' ')[0]} m in front of")


def LineString_(pts):
    from shapely.geometry import LineString
    return LineString(pts)


def test_an_elevation_never_goes_below_the_policys_lens_to_fit(monkeypatch):
    from wenart.blender import exterior as E
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    b = _box()
    b["facade"] = {"elevations": [{"region_id": "r9", "side": "east", "view_bearing_deg": 180.0}]}
    outline, _ = geom2d.wall_outline(b["walls"])
    plan = S.site_plan(b, b["levels"], outline, "full", options=O.site_options(b, "auto"))
    model = E.build_model(b, b["levels"], None, plan)
    monkeypatch.setitem(S.INFERRED_STREET, "elevation_lens_min_mm", 40.0)      # no candidate fits at 40 mm
    plans, dropped = E.plan_exterior(model, b, b["levels"], plan["plot"], variant="base", main=plan["main_facade"])
    ev = next(p for p in plans if p["view"] == "elevation")                     # a finding, never a shorter lens
    assert ev["lens_mm"] == 40.0 and "does not fit at 40 mm" in ev["warning"] and "finding" in ev["warning"]


def test_a_drawn_elevation_opposite_the_main_facade_keeps_distance_and_lens_with_neighbours_on(monkeypatch):
    monkeypatch.setattr(S, "inferred_forecourt", lambda *a, **k: None)
    from wenart.blender import exterior as E
    b = _box()                                                                 # the door is on -y: the main facade
    b["facade"] = {"elevations": [{"region_id": "r9", "side": "north", "view_bearing_deg": -90.0}]}   # looks -y at the +y face
    outline, _ = geom2d.wall_outline(b["walls"])
    plan = S.site_plan(b, b["levels"], outline, "full", options=O.site_options(b, "auto"))
    assert plan["main_facade"]["axis"] == "-y" and plan["neighbours"]
    north = Polygon(S.view_corridor(outline, (0.0, 1.0)))
    assert all(Polygon(nb["polygon"]).intersection(north).area < 0.01 for nb in plan["neighbours"])
    model = E.build_model(b, b["levels"], None, plan)
    plans, _d = E.plan_exterior(model, b, b["levels"], plan["plot"], variant="base", main=plan["main_facade"])
    ev = next(p for p in plans if p["view"] == "elevation")
    assert ev["lens_mm"] >= S.INFERRED_STREET["elevation_lens_min_mm"] and not ev["warning"]
    assert ev["position"][1] > 16.0 + 10.0                                     # well in front of the +y face, as without neighbours


# --------------------------------------------------------------------------- an entrance through a merge (S2)
def _merge_scenario(site, typ="door"):
    from wenart.ingest import agent_build as AB
    b = {"levels": [{"id": "L0"}], "walls": [{"id": "w0", "level_id": "L0", "start": [0.0, 0.0], "end": [10.0, 0.0]}],
         "openings": [{"id": "win_a", "type": "window", "level_id": "L0", "wall_id": "w0", "center": [2.0, 0.0], "width": 1.0,
                       "height": 2.2, "sill_height": 0.0, "evidence": []},
                      {"id": "d_b", "type": "door", "level_id": "L0", "wall_id": "w0", "center": [3.0, 0.0], "width": 0.9,
                       "height": 2.2, "sill_height": 0.0, "evidence": []}],
         "site": site}
    dec = {"id": "p1", "model": "m", "round": 1, "label": "from_documents", "reason": "one double door",
           "effect": {"op": "opening_merge", "targets": ["win_a", "d_b"], "width": 1.9, "type": typ, "level": "L0",
                      "tags": ["100/220", "90/220"]}}
    out = AB.merge_openings(b, dec, {})
    return b, out


def test_an_entrance_of_a_merged_door_follows_the_merged_opening_and_keeps_main():
    """Review pass 3 of L3, S2: the entrance record named the id that the merge removed; ``main`` was lost on the next run."""
    site = {"entrances": [{"door_id": "d_b", "level_id": "L0", "main": True, "main_reason": "named BINA GIRISI"},
                          {"door_id": "d_other", "level_id": "L0", "main": False}]}
    b, out = _merge_scenario(site)
    assert out["outcome"] == "applied", out
    merged = next(o["id"] for o in b["openings"] if o.get("merged_from"))
    ents = {e["door_id"]: e for e in b["site"]["entrances"]}
    assert merged in ents and "d_b" not in ents and ents[merged]["main"] is True
    assert ents[merged]["main_reason"] == "named BINA GIRISI" and ents[merged]["merged_from"] == ["win_a", "d_b"]
    assert [p for p in K.check_site_entrances(b) if "d_other" not in p] == []      # only the made-up second record is off
    # both leaves had a record: one stays, the main one
    b, _ = _merge_scenario({"entrances": [{"door_id": "win_a", "level_id": "L0", "main": False},
                                         {"door_id": "d_b", "level_id": "L0", "main": True}]})
    assert [e["door_id"] for e in b["site"]["entrances"]] == [next(o["id"] for o in b["openings"] if o.get("merged_from"))]
    assert b["site"]["entrances"][0]["main"] is True
    # a merge that is no door is no entrance
    b, _ = _merge_scenario({"entrances": [{"door_id": "d_b", "level_id": "L0", "main": True}]}, typ="window")
    assert b["site"]["entrances"] == [] and b["site"]["entrances_removed"][0]["removed_by"] == "opening_merge"
    assert K.check_site_entrances(b) == []


def test_the_contract_every_entrance_door_id_is_an_opening_id():
    b = {"openings": [{"id": "o1"}], "site": {"entrances": [{"door_id": "o1", "main": True}, {"door_id": "gone"}]}}
    problems = K.check_site_entrances(b)
    assert len(problems) == 1 and "gone" in problems[0]
    assert any("main" in p for p in K.check_site_entrances(
        {"openings": [{"id": "a"}, {"id": "b"}], "site": {"entrances": [{"door_id": "a", "main": True},
                                                                         {"door_id": "b", "main": True}]}}))
    assert K.check_site_entrances({"openings": [], "site": {}}) == [] and any("gone" in p for p in K.check_building(b))
