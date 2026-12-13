"""Structure round S7, review pass 1 (13 Dec 2026): a roof only (a canopy, the roof surface of a space labelled as not
walkable) is no landing, no surface a path arrives at, no stand for plants, no apron or well platform, no hedge side
(generated buildings; no project word)."""
import copy

import pytest

from wenart.blender import facade as FA
from wenart.blender import site as S
from wenart.levels import model as M
from tests.test_outdoor_spaces_20261026 import _area, _box_building


def _rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _canopy_site():
    b = _box_building()
    b["site"]["areas"] = [_area("Entrance canopy", (8.0, -1.0))]
    n = M.infer_levels(b)
    return n, next(s for s in n["site"]["outdoor_spaces"] if s["kind"] == "canopy"), S.platforms(n["site"])


def _centre(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def test_a_roof_only_space_and_its_platform_are_no_landing():
    n, c, pfs = _canopy_site()
    pf = next(p for p in pfs if p["id"] == c["id"])
    assert c["roof_only"] and pf["roof_only"]
    probe = _centre(c["polygon"])
    assert S.landing_at(n, "L0", probe, c["z"], pfs) is None          # neither the record nor its platform
    # the same records without the mark land (the test would pass for any other reason otherwise)
    ground = copy.deepcopy(n)
    for s in ground["site"]["outdoor_spaces"]:
        s.pop("roof_only", None)
    assert S.landing_at(ground, "L0", probe, c["z"], [])["id"] == c["id"]
    assert S.landing_at(n, "L0", probe, c["z"], [dict(pf, roof_only=False)])["id"] == c["id"]


def _guard_building(roof_only):
    return {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "order": 0},
                       {"id": "L1", "elevation": 3.0, "ceiling_height": 2.7, "order": 1}],
            "rooms": [{"id": "r_L1_oda", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(0, 0, 4, 4)}],
            "site": {"outdoor_spaces": [{"id": "os_roof", "kind": "terrace", "level_id": "L1", "z": 3.0,
                                         "roof_only": roof_only, "polygon": _rect(4.1, 0, 6, 4)}]}}


def test_a_door_at_the_height_of_a_roof_surface_gets_a_guard_not_a_landing():
    b = _guard_building(True)
    rec = {"opening": {"id": "d1", "type": "door", "width": 0.9}, "level": b["levels"][1], "centre": (4.05, 2.0),
           "outward": (1.0, 0.0), "bottom": 3.0, "top": 5.1, "half_t": 0.1}
    need = FA.guard_need(b, rec, lambda x, y: -0.5)
    assert need["landing"] is None and need["need"], need
    assert not FA.guard_need(_guard_building(False), rec, lambda x, y: -0.5)["need"]     # a floor: a landing, no guard


def test_a_roof_only_is_no_surface_for_paths_plants_wells_or_hedges():
    n, c, pfs = _canopy_site()
    assert S.ground_platforms(pfs) == [p for p in pfs if not p.get("roof_only")]
    # a path leaving the facade 2 m east of the door along it, 0.8 m out: it passes under the canopy (a roof 2 m up)
    stops = [{"kind": "surface", "id": pf["id"], "polygon": pf["polygon"]} for pf in S.ground_platforms(pfs)
             if not pf.get("elevated") and len(pf.get("polygon") or []) >= 3]
    end, hit = S.path_stop((11.0, -0.8), (-1.0, 0.0), 0.0, 10.0, 0.6, stops)
    assert hit is None and end == pytest.approx(10.0)
    # plants and hedges
    terrain = {"kind": "flat", "z": 0.0}
    assert "stand" not in S.stand_terrain(terrain, pfs)
    c_ = _centre(c["polygon"])
    well = {"id": "w1", "polygon": [[c_[0] - .3, c_[1] - .3], [c_[0] + .3, c_[1] - .3], [c_[0] + .3, c_[1] + .3]],
            "sill_z": 0.5, "source": "assumed"}
    kept, dropped = S.wells_on_platforms([well], pfs)
    assert dropped == [] and kept[0].get("platform_id") is None
    hedge = {"id": "h1", "polyline": [[c_[0] - 0.5, c_[1]], [c_[0] + 0.5, c_[1]]], "width_m": 0.6}
    out, assumed = S.fit_hedges([hedge], pfs, [])
    assert assumed == [] and out[0]["polyline"] == hedge["polyline"]


# ------------------------------------------------------------------------------------------------ the canopy's height
from tests import _levels_fixture as F
from tests.test_outdoor_spaces_20261026 import _two_levels


def _canopy_with(marks, label_at=(8.0, -1.0)):
    b = _box_building()
    b["site"]["areas"] = [_area("Entrance canopy", label_at)]
    b["level_marks"] = marks
    return M.infer_levels(b)


def _the(n):
    return next(s for s in n["site"]["outdoor_spaces"] if s["kind"] == "canopy")


def test_a_level_mark_at_the_canopy_label_gives_its_height_before_the_plan_floor_and_the_door_head():
    plain = _the(_canopy_with([]))
    assert plain["roof"]["top_z"] == pytest.approx(2.1 + 0.10 + 0.18)                  # head + gap + slab
    one = _the(_canopy_with([F.mark("lm_a", 3.4, kind="ground_finished", point=(8.2, -0.9))]))
    assert one["roof"]["top_z"] == pytest.approx(3.4) and "level mark" in one["z_source"]
    two = _the(_canopy_with([F.mark("lm_a", 3.0, kind="ground_finished", point=(8.2, -0.9)),
                             F.mark("lm_b", 3.2, kind="ground_finished", point=(7.8, -1.2))]))
    assert two["roof"]["top_z"] == pytest.approx(3.2) and two["roof"]["thickness"] == pytest.approx(0.2)
    assert two["z"] == pytest.approx(3.0) and "underside" in two["z_source"]
    assert two["canopy"]["marks"] == ["lm_a", "lm_b"]


def test_a_level_mark_far_from_the_label_or_of_another_plan_or_under_the_door_head_is_not_its_level():
    far = _the(_canopy_with([F.mark("lm_a", 3.4, kind="ground_finished", point=(8.2, -4.0))]))
    other = _the(_canopy_with([F.mark("lm_a", 3.4, kind="ground_finished", point=(8.2, -0.9), level="L9")]))
    low = _the(_canopy_with([F.mark("lm_a", 1.0, kind="ground_finished", point=(8.2, -0.9))]))
    thr = _the(_canopy_with([F.mark("lm_a", 3.4, kind="threshold", point=(8.2, -0.9))]))
    for c in (far, other, thr):
        assert c["roof"]["top_z"] == pytest.approx(2.38), c["z_source"]
    assert low["roof"]["top_z"] == pytest.approx(2.38) and "not taken" in low["z_source"]


def test_the_canopy_mark_reach_is_a_named_threshold_a_brief_may_set():
    b = _box_building()
    b["site"]["areas"] = [_area("Entrance canopy", (8.0, -1.0))]
    b["level_marks"] = [F.mark("lm_a", 3.4, kind="ground_finished", point=(8.2, -2.5))]
    assert _the(M.infer_levels(copy.deepcopy(b)))["roof"]["top_z"] == pytest.approx(2.38)
    b["project"]["brief"] = {"levels": {"canopy_mark_reach_m": 2.0}}
    assert _the(M.infer_levels(b))["roof"]["top_z"] == pytest.approx(3.4)


# ------------------------------------------------------------------------------------------------ two labels, one door
def _two_labels(mark_on):
    b = _two_levels()
    b["site"]["areas"] = [_area("GİRİŞ SAÇAĞI", (8.0, -1.0), level="L0"), _area("GİRİŞ SAÇAĞI", (8.0, -1.0), level="L1")]
    b["level_marks"] = [F.mark("lm_a", 3.0, kind="ground_finished", point=(8.1, -0.9), level=mark_on)]
    return M.infer_levels(b)


def test_of_two_labels_of_one_door_the_one_with_the_drawing_wins_the_order_of_plans_only_breaks_a_tie():
    tie = _two_labels("L9")
    c = [s for s in tie["site"]["outdoor_spaces"] if s["kind"] == "canopy"]
    assert len(c) == 1 and c[0]["level_id"] == "L0"                                 # a tie: the lower storey's label
    n = _two_labels("L1")                                                           # the mark is on the upper plan
    c = [s for s in n["site"]["outdoor_spaces"] if s["kind"] == "canopy"]
    assert len(c) == 1 and c[0]["level_id"] == "L1" and c[0]["roof"]["top_z"] == pytest.approx(3.0)
    ref = next(a for a in n["site"]["areas"] if a["level_id"] == "L0")
    assert "more of the drawing stands behind it" in ref["space"]["reason"]


# ------------------------------------------------------------------------------------------------ the canopy's size
def _wings_building(wings=True):
    b = _box_building()
    if wings:                                              # two wings of the door's storey, 1.5 m out of the facade
        b["rooms"] += [F._room("r_w_west", [(5.0, -1.5), (6.5, -1.5), (6.5, 0.0), (5.0, 0.0)], "storage", label="Depo"),
                       F._room("r_w_east", [(9.5, -1.5), (11.0, -1.5), (11.0, 0.0), (9.5, 0.0)], "storage", label="Depo")]
    b["site"]["areas"] = [_area("Entrance canopy", (8.0, -1.0))]
    return M.infer_levels(b)


def test_a_door_between_two_wings_gets_a_canopy_from_wall_to_wall_and_the_default_is_a_finding():
    c = _the(_wings_building())
    xs = [p[0] for p in c["polygon"]]
    assert c["method"] == "canopy spanning its inner corner"
    assert min(xs) == pytest.approx(6.5, abs=0.05) and max(xs) == pytest.approx(9.5, abs=0.05)     # wing to wing
    assert c["canopy"]["shape_read"] is False
    assert c["canopy"]["finding"]["rule"] == "S7-canopy-shape" and "drawn shape not read" in c["canopy"]["finding"]["reason"]


def test_a_door_in_a_plain_facade_keeps_the_door_wide_default_and_logs_it_as_a_finding():
    c = _the(_wings_building(wings=False))
    xs = [p[0] for p in c["polygon"]]
    assert c["method"] == "canopy over its door" and max(xs) - min(xs) == pytest.approx(2.0, abs=0.05)
    assert "default rectangle, drawn shape not read" in c["canopy"]["finding"]["reason"]


def test_a_drawn_face_is_read_as_the_shape_and_logs_no_finding():
    b = _box_building()
    area = _area("Entrance canopy", (8.0, -1.0))
    area["polygon"] = [[6.0, -0.1], [10.0, -0.1], [10.0, -2.0], [6.0, -2.0]]
    b["site"]["areas"] = [area]
    c = _the(M.infer_levels(b))
    assert c["canopy"]["shape_read"] is True and "finding" not in c["canopy"] and c["method"] == "drawn face"


# ------------------------------------------------------------------------------------------------ the door probe
def test_a_door_in_a_thick_wall_still_faces_the_space_outside_it():
    from shapely.geometry import Polygon

    from wenart.ingest import outdoor_checks as OC

    b = F.building()
    wall = next(w for w in b["walls"] if w["id"] == "w_1")
    wall["thickness"] = 0.8                                               # the wall's inner face at y = 0.4
    b["rooms"] = [F._room("r_hall", [(6.1, 0.4), (9.9, 0.4), (9.9, 7.9), (6.1, 7.9)], "hall", label="Hol")]
    door = next(o for o in b["openings"] if o["id"] == "d_front")
    outside = Polygon([(7.0, -0.4), (9.0, -0.4), (9.0, -3.0), (7.0, -3.0)])
    assert OC.faces_outdoors(b, door, outside), "both probes fell in the wall: the door was no landing"
    inside = Polygon([(7.0, 1.0), (9.0, 1.0), (9.0, 3.0), (7.0, 3.0)])
    assert not OC.faces_outdoors(b, door, inside)                          # a space on the room's side is not outside it


# ------------------------------------------------------------------------------------------------ a roof surface and what is under it
from wenart.levels import outdoor as OD


def _storeys():
    levels = [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "order": 0},
              {"id": "L1", "elevation": 3.0, "ceiling_height": 2.7, "order": 1}]
    outlines = {"L0": _rect(0, 0, 10, 8), "L1": _rect(0, 0, 6, 8)}
    building = {"rooms": [{"id": "r0", "level_id": "L0", "room_type": "living", "polygon": _rect(0.1, 0.1, 9.9, 7.9)}]}
    return levels, outlines, building


def _surface(x0, x1):
    return {"id": "os_L1_t", "z": 3.0, "polygon": _rect(x0, 2, x1, 4), "area_m2": 2.0 * (x1 - x0)}


def test_a_roof_surface_over_the_storey_below_rests_on_its_slab_and_builds_none_of_its_own():
    levels, outlines, building = _storeys()
    sup = OD.roof_surface_support(_surface(6.5, 9.0), building, levels, outlines)
    assert sup["slab_under"] and sup["owner"] == "exposed_roof" and sup["level_id"] == "L0" and sup["fraction"] == 1.0
    rec = dict(_surface(6.5, 9.0), roof_only=True)
    rec["roof"] = OD.roof_surface(rec, "t")
    rec["roof"]["own_slab"] = False
    pf = {"roof": rec["roof"], "posts": []}
    assert S.cover_parts(pf) == []                                  # no coplanar slab of its own


def test_a_roof_surface_with_nothing_under_it_gets_a_slab_and_a_parapet_in_the_facade_look():
    levels, outlines, building = _storeys()
    sup = OD.roof_surface_support(_surface(11.0, 13.0), building, levels, outlines)
    assert not sup["slab_under"] and sup["owner"] == "space" and sup["covered_m2"] == 0.0 and "nothing holds it up" in sup["reason"]
    rec = dict(_surface(11.0, 13.0), roof_only=True)
    rec["roof"] = OD.roof_surface(rec, "t")
    rec["roof"].update(own_slab=True, parapet=OD.roof_surface_parapet(rec, outlines["L0"]))
    para = rec["roof"]["parapet"]
    assert para["look"] == "facade" and para["height_m"] == pytest.approx(OD.SPACE["roof_surface_parapet_m"]) and len(para["edges"]) == 4
    parts = {q["part"]: q for q in S.cover_parts({"roof": rec["roof"], "posts": []})}
    assert set(parts) == {"roof", "parapet"}
    zs = [v[2] for v in parts["parapet"]["verts"]]
    assert max(zs) == pytest.approx(3.0 + para["height_m"]) and min(zs) == pytest.approx(3.0)


def test_the_levels_stage_marks_a_not_walkable_space_for_the_exposed_roof_and_finds_what_holds_it():
    n = M.infer_levels(_l_building_nonwalk())
    t = n["site"]["outdoor_spaces"][0]
    assert t["roof_surface"] is True and t["roof_support"]["rule"] == "S7-roof-surface"
    assert t["roof_support"]["slab_under"] is False and t["roof"]["own_slab"] is True and t["roof"]["parapet"]["edges"]
    assert t["finding"]["rule"] == "S7-roof-surface" and "nothing holds it up" in t["finding"]["reason"]


def _l_building_nonwalk():
    from tests.test_outdoor_spaces_20261026 import _l_building
    return _l_building(label="NON-WALKABLE TERRACE")


# ------------------------------------------------------------------------------------------------ the facade gaps follow the spaces
def test_a_typing_the_facade_gap_step_made_earlier_is_made_again_from_the_drawn_opening():
    b = _box_building()
    gap = F._opening("o_gap", "opening", "w_1", (2.0, 0.0), 1.0)
    typed = dict(copy.deepcopy(gap), type="window", drawn_type="opening", drawn_sill_height=None, drawn_height=None,
                 sill_height=0.9, height=1.2, type_inferred={"method": "facade_gap", "reason": "an earlier run"})
    b["openings"].append(typed)
    n = M.infer_levels(b)
    o = next(x for x in n["openings"] if x["id"] == "o_gap")
    assert o["type"] == "opening" and "type_inferred" not in o and "drawn_type" not in o, o   # nothing outside makes it a window
    b2 = _box_building()
    b2["openings"].append(copy.deepcopy(typed))
    b2["openings"][-1]["type_inferred"] = {"method": "reading_agent", "reason": "not this step's"}   # another stage's typing stays
    n2 = M.infer_levels(b2)
    assert next(x for x in n2["openings"] if x["id"] == "o_gap")["type"] == "window"


# ------------------------------------------------------------------------------------------------ the ground under a roof only
def _plan_of(n):
    return {"platforms": S.platforms(n["site"]), "outline": [[0, 0], [10, 0], [10, 8], [0, 8]], "terrain": None, "wells": [],
            "pools": [], "copy_holes": [], "areas": [], "site": {}}


def test_the_ground_mesh_has_no_hole_under_a_canopy_or_a_roof_surface():
    for n in (_canopy_site()[0], M.infer_levels(_l_building_nonwalk_p2())):
        plan = _plan_of(n)
        roofs = [pf for pf in plan["platforms"] if pf.get("roof_only")]
        assert roofs
        holes = S.ground_holes(plan)
        for pf in roofs:
            assert pf["polygon"] not in holes, f"the ground is cut open under {pf['id']}"
    walk = M.infer_levels(_l_building_nonwalk_p2(label="TERAS"))
    plan = _plan_of(walk)
    flat = [pf for pf in plan["platforms"] if not pf.get("sloped") and not pf.get("roof_only")]
    assert flat and all(pf["polygon"] in S.ground_holes(plan) for pf in flat)           # a walked terrace still holds its hole


def _l_building_nonwalk_p2(label="NON-WALKABLE TERRACE"):
    from tests.test_outdoor_spaces_20261026 import _l_building
    return _l_building(label=label)


# ------------------------------------------------------------------------------------------------ a roof only has its own kind
def test_a_roof_only_platform_has_its_own_kind_and_gets_no_access_answer_and_no_flight_cut():
    from wenart.blender import architect as A
    for n in (_canopy_site()[0], M.infer_levels(_l_building_nonwalk_p2())):
        roofs = [pf for pf in S.platforms(n["site"]) if pf.get("roof_only")]
        assert roofs and all(pf["kind"] in ("canopy", "roof_surface") for pf in roofs)
        assert {pf["kind"] for pf in roofs} <= {"canopy", "roof_surface"} and all(pf["kind"] not in ("terrace", "pool") for pf in roofs)
        prep = {"site": {"platforms": roofs, "terrain": None, "areas": []}}
        q = A.review_access(prep, [])
        assert not q.get("answers"), q
        assert all("outside_access" not in pf for pf in roofs)
        assert [] == [p for p in A.site_keep_out(prep["site"], "x") if p in [r["polygon"] for r in roofs]]
    sq = [[0, 0], [4, 0], [4, 4], [0, 4]]
    flight = {"footprint": [[1, 1], [3, 1], [3, 3], [1, 3]]}
    deck = {"id": "deck", "kind": "terrace", "polygon": [[1, 1], [3, 1], [3, 3], [1, 3]], "flight": flight, "z": 1.0}
    roof = {"id": "roof", "kind": "canopy", "roof_only": True, "polygon": sq, "z": 2.5}
    ground = {"id": "ground", "kind": "terrace", "polygon": sq, "z": 0.0}
    assert S.cut_flights([deck, roof]) == [] and not roof.get("cuts")
    assert len(S.cut_flights([deck, ground])) == 1 and ground["cuts"]


# ------------------------------------------------------------------------------------------------ the span has a limit
def _u_building(gap_w, gap_e):
    """A door (x = 8) between two wings of the door's storey, 1.5 m out of the facade, their faces ``gap_w`` and ``gap_e`` m
    from the door's middle."""
    b = _box_building()
    b["rooms"] += [F._room("r_w_west", [(8.0 - gap_w - 1.5, -1.5), (8.0 - gap_w, -1.5), (8.0 - gap_w, 0.0), (8.0 - gap_w - 1.5, 0.0)], "storage", label="Depo"),
                   F._room("r_w_east", [(8.0 + gap_e, -1.5), (8.0 + gap_e + 1.5, -1.5), (8.0 + gap_e + 1.5, 0.0), (8.0 + gap_e, 0.0)], "storage", label="Depo")]
    b["site"]["areas"] = [_area("Entrance canopy", (8.0, -1.0))]
    return b


def test_a_canopy_spans_an_inner_corner_only_up_to_the_named_width_wider_gets_the_door_default():
    c = _the(M.infer_levels(_u_building(7.5, 7.5)))                        # wings 15 m apart: no canopy runs so wide
    xs = [p[0] for p in c["polygon"]]
    assert c["method"] == "canopy over its door" and max(xs) - min(xs) == pytest.approx(2.0, abs=0.05)
    assert c["canopy"]["finding"]["rule"] == "S7-canopy-shape" and "canopy_span_max_m" in c["canopy"]["reason"]
    c = _the(M.infer_levels(_u_building(3.0, 3.0)))                        # 6 m: within a real canopy
    assert c["method"] == "canopy spanning its inner corner"
    assert OD.SPACE["canopy_span_max_m"] == 7.0
    b = _u_building(3.0, 3.0)
    b["project"]["brief"] = {"levels": {"canopy_span_max_m": 4.0}}         # a brief may set it
    assert _the(M.infer_levels(b))["method"] == "canopy over its door"


# ------------------------------------------------------------------------------------------------ pass 2 cosmetics
def test_one_parapet_height_for_a_roof_nobody_walks():
    assert OD.SPACE["roof_surface_parapet_m"] == pytest.approx(0.30)
    t = M.infer_levels(_l_building_nonwalk_p2())["site"]["outdoor_spaces"][0]
    assert t["roof"]["parapet"]["height_m"] == pytest.approx(0.30)


def test_a_roof_surface_keeps_both_findings_when_the_rectangle_check_fires_too(monkeypatch):
    from wenart.ingest import outdoor_checks as OC
    real = OC.verdict
    monkeypatch.setattr(OC, "verdict", lambda *a, **k: (lambda r: (r[0], "its rectangle fallback is a guess"))(real(*a, **k)))
    t = M.infer_levels(_l_building_nonwalk_p2())["site"]["outdoor_spaces"][0]
    assert [f["rule"] for f in t["findings"]] == [OC.ROOF_SURFACE_RULE, OC.RULE]
    assert "nothing holds it up" in t["finding"]["reason"] and "its rectangle fallback is a guess" in t["finding"]["reason"]


def test_the_winning_canopy_record_says_code_decided_and_shows_both_evidence_tuples():
    n = _two_labels("L1")
    c = next(s for s in n["site"]["outdoor_spaces"] if s["kind"] == "canopy")
    ev = c["canopy"]["evidence_compared"]
    assert ev["decided_by"] == "code" and ev["fields"] == ["drawn_face", "closed_strokes", "level_marks", "stated_area"]
    assert ev["winner"]["area"] == c["area_id"] and ev["winner"]["evidence"][2] == 1
    assert len(ev["others"]) == 1 and ev["others"][0]["evidence"][2] == 0
    solo = _the(_canopy_site()[0])
    assert "evidence_compared" not in solo["canopy"]


def test_a_path_never_arrives_at_runs_around_or_edges_across_a_roof_only():
    from wenart.blender import grading as GR
    for n in (_canopy_site()[0], M.infer_levels(_l_building_nonwalk_p2())):
        plan = _plan_of(n)
        roofs = [pf for pf in plan["platforms"] if pf.get("roof_only")]
        assert roofs
        gz = (lambda x, y: 0.0)
        assert not [s for s in GR.walk_surfaces(plan, gz, None) if str(s["id"]).startswith("platform:") and s["id"].split(":", 1)[1] in {r["id"] for r in roofs}]
        assert all(r["polygon"] not in GR.walkable(plan) for r in roofs)
    walk = _plan_of(M.infer_levels(_l_building_nonwalk_p2(label="TERAS")))
    flat = [pf for pf in walk["platforms"] if not pf.get("roof_only")]
    assert flat and all(pf["polygon"] in GR.walkable(walk) for pf in flat)


# ------------------------------------------------------------------------------------------------ pass 3: nobody sits on a roof
def test_a_roof_surface_gets_no_outdoor_set_and_a_walked_terrace_still_does():
    from wenart.furniture import outdoor_sets as OS
    roof = M.infer_levels(_l_building_nonwalk_p2())
    assert roof["site"]["outdoor_spaces"][0]["roof_only"] and roof["site"]["outdoor_spaces"][0]["area_m2"] >= OS.MIN_AREA_M2
    out, notes = OS.furnish(roof)
    assert not [f for f in out["furniture"] if f.get("outdoor_space")]
    assert f"{roof['site']['outdoor_spaces'][0]['id']}: no outdoor set: a roof nobody walks" in notes
    walk = M.infer_levels(_l_building_nonwalk_p2(label="TERAS"))
    out, _notes = OS.furnish(walk)
    assert [f for f in out["furniture"] if f.get("outdoor_space")]
    cano = _canopy_site()[0]
    assert not [f for f in OS.furnish(cano)[0]["furniture"] if f.get("outdoor_space")]
