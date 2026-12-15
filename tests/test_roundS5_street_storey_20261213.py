"""Round S5 (13 Dec 2026): the ground comes from the drawing's marks, thresholds and section, not from a title word.

A generated two-storey building (a lower storey at -3.0 m with a street door, a storey titled 'ground' at 0.0 m with a
balcony door; the same rectangle on both) with generated mark sets:
- the plan-floor mark: a ground mark on the upper plan that equals that plan's own floor is no ground;
- the canopy mark: a mark at an outdoor space's label on a plan above the street storey is that space's level;
- the street door under the pavement: the street storey is the one whose door lies at the printed ±0.00; the terrain the
  marks make never stands over its threshold (a pin), the plinth ends at its floor;
- a project with a drawn ground line keeps it; a building whose titled storey carries the street door is unchanged.
Words of no project, layer, block or language are in the code under test; the labels below are the vocabulary table's."""
import copy

import pytest

from tests import _levels_fixture as F
from wenart.blender import build as BB
from wenart.blender import site as S
from wenart.levels import model as M
from wenart.schema import contracts as C


def two_storeys(upper_door_z_title="Zemin Kat", lower_title="Bodrum"):
    """L-1 at -3.0 with a street door on the south wall, L0 ('ground' by title) at 0.0 with a door on the north wall
    (a balcony door), the same walls on both."""
    b = F.building(label=upper_door_z_title)
    low = copy.deepcopy(b)
    for key in ("walls", "openings", "rooms"):
        for rec in low[key]:
            rec["id"] = rec["id"].replace("_", "_m1_", 1) if key != "rooms" else "r_m1" + rec["id"][1:]
            rec["level_id"] = "L-1"
            if "wall_id" in rec:
                rec["wall_id"] = rec["wall_id"].replace("_", "_m1_", 1)
    b["levels"].insert(0, {"id": "L-1", "label": lower_title, "order": -1, "elevation": -3.0, "ceiling_height": 2.7,
                           "ceiling_height_source": "assumed_default", "evidence": [dict(F.EV)]})
    for key in ("walls", "openings", "rooms"):
        b[key] = low[key] + b[key]
    # the upper storey's door is a balcony door on the north wall (no street door on the titled ground storey)
    up_door = next(o for o in b["openings"] if o["id"] == "d_front")
    up_door["wall_id"] = "w_3"
    up_door["center"] = [5.0, 8.0]
    b["roof"] = {"type": "flat", "kind": "flat_cut", "over_level_id": "L0", "inferred": True,
                 # merge M8 (15 Dec 2026): since round S8 an inferred roof carries its inference (contracts.check_roof)
                 "inference": {"rule": "f1_roof_cover", "reason": "the levels fixture's flat lid (nothing drawn gives a roof)"}}
    return b


def with_marks(*marks, areas=None, b=None):
    b = b or two_storeys()
    b["level_marks"] = list(marks)
    if areas:
        b["site"] = {"boundary_walls": [], "areas": areas, "decor": [], "openings": []}
    return b


PAVEMENT = [F.mark("lm_p1", 0.0, kind="ground_finished", point=(2.0, -4.0), level="L-1", raw="+-0.00", z=-2.5),
            F.mark("lm_p2", 0.0, kind="ground_finished", point=(9.0, -4.0), level="L-1", raw="+-0.00", z=-2.5),
            F.mark("lm_p3", 0.0, kind="ground_finished", point=(5.0, 12.0), level="L-1", raw="+-0.00", z=-2.5),
            # a drive down to the garage side: a mark under the street door keeps the gate (R01 e) from refusing them all
            F.mark("lm_p4", -1.5, kind="ground_finished", point=(-4.0, -4.0), level="L-1", raw="-1.50", z=-4.0)]


def door_terrain(b, door_id):
    levels, outlines = M.base_levels(b), M.outlines_of(b)
    outline = BB.ground_outline(b, outlines)
    tm = M.terrain_for(b, levels, outline, outlines)
    d = next(x for x in M.outside_doors(b, levels, outline, outlines) if x["id"] == door_id)
    return S.ground_z(tm, d["face"][0] + d["outward"][0] * 0.3, d["face"][1] + d["outward"][1] * 0.3), d["threshold"]


def test_the_street_storey_is_the_one_whose_door_lies_at_the_pavement_not_the_title():
    b = M.infer_levels(with_marks(*PAVEMENT))
    st = b["level_inference"]["street_storey"]
    assert st["id"] == "L-1" and st["title_id"] == "L0" and st["changed"] and st["by"] == "pavement"
    assert st["pavement_z"] == [-2.5] and [d["id"] for d in st["doors"]] == ["d_m1_front"]
    assert b["level_inference"]["ground_floor"] == "L-1" and M.ground_level(b)["id"] == "L-1"
    assert any(i["item"] == "ground floor" and i["value"] == "L-1" for i in b["level_inference"]["inferred"])
    assert not C.check_street_storey(b) and not C.check_building(b)


def test_the_plinth_ends_at_the_street_storeys_floor():
    b = M.infer_levels(with_marks(*PAVEMENT))
    assert b["site"]["plinth"]["top_z"] == -3.0           # before: 0.0, the stone base over the whole lower storey


def test_a_street_door_under_the_pavement_is_not_buried_by_the_terrain_of_the_marks():
    b = M.infer_levels(with_marks(*PAVEMENT))
    terrain, threshold = door_terrain(b, "d_m1_front")
    assert threshold == -3.0 and terrain == pytest.approx(-3.0, abs=0.15)      # before: -2.5, 0.5 m of earth over it
    pins = [p for p in b["site"]["ground"]["points"] if p.get("pinned_by")]
    assert [p["pinned_by"] for p in pins] == ["d_m1_front"] and pins[0]["z"] == -3.0 and pins[0]["used"]
    assert pins[0]["evidence"][0]["rule"] == "entrance_pin" and pins[0]["inferred"] is True
    assert any("pinned to its threshold" in w for w in b["level_inference"]["warnings"])


def test_pavement_marks_alone_over_the_street_door_give_the_ground_at_its_threshold_by_the_pin():
    b = M.infer_levels(with_marks(*PAVEMENT[:3]))
    terrain, threshold = door_terrain(b, "d_m1_front")
    # the printed +-0.00 is the pavement the door opens onto: the gate does not refuse it, the pin holds the door
    assert b["level_inference"]["street_storey"]["id"] == "L-1" and "ground_gate" not in b["level_inference"]
    assert b["site"]["ground"]["source"] == "marks"
    assert terrain == pytest.approx(threshold, abs=0.15)


def test_a_mark_that_equals_its_own_plans_floor_is_no_ground_above_the_street_storey():
    plan_floor = F.mark("lm_029", 2.5, kind="ground_finished", point=(5.0, 11.0), level="L0", raw="+2.50", z=0.0)
    b = M.infer_levels(with_marks(*PAVEMENT, plan_floor))
    g = b["site"]["ground"]
    row = next(p for p in g["points"] if p["mark_id"] == "lm_029")
    assert row["used"] is False and "floor of its own plan L0" in row["refused"]
    m = next(x for x in b["level_marks"] if x["id"] == "lm_029")
    assert m["kind"] == "unknown" and m["not_ground"]["rule"] == "S5" and m["not_ground"]["kind_was"] == "ground_finished"
    terrain, threshold = door_terrain(b, "d_m1_front")
    assert terrain == pytest.approx(threshold, abs=0.15)                        # before: 2.6 m of earth over the door


def test_a_mark_at_a_canopy_label_above_the_street_storey_is_that_spaces_level_not_ground():
    area = {"id": "sa_L0_canopy", "level_id": "L0", "label": "GİRİŞ SAÇAĞI", "label_raw": "GİRİŞ SAÇAĞI",
            "polygon": None, "anchor": [5.0, 11.0], "kind": "other"}
    canopy = F.mark("lm_030", 2.8, kind="ground_finished", point=(5.2, 11.3), level="L0", raw="+2.80", z=0.3)
    b = M.infer_levels(with_marks(*PAVEMENT, canopy, areas=[area]))
    row = next(p for p in b["site"]["ground"]["points"] if p["mark_id"] == "lm_030")
    assert row["used"] is False and "GİRİŞ SAÇAĞI" in row["refused"]
    # the same mark far from any label stays a ground mark (a hillside's ground behind the house may stand there)
    far = F.mark("lm_031", 2.8, kind="ground_finished", point=(5.0, 14.0), level="L0", raw="+2.80", z=0.3)
    b2 = M.infer_levels(with_marks(*PAVEMENT, far, areas=[area]))
    assert next(p for p in b2["site"]["ground"]["points"] if p["mark_id"] == "lm_031")["used"] is True


def test_the_street_storeys_own_plan_and_a_site_plan_mark_stay_ground():
    own = F.mark("lm_040", 0.0, kind="ground_finished", point=(5.0, -5.0), level="L-1", raw="-0.50", z=-3.0)
    site_plan = F.mark("lm_041", 2.5, kind="ground_finished", point=(5.0, 12.5), level="L0", raw="+2.50", z=0.0,
                       site_plan=True)
    b = M.infer_levels(with_marks(*PAVEMENT, own, site_plan))
    used = {p["mark_id"]: p["used"] for p in b["site"]["ground"]["points"]}
    assert used["lm_040"] is True and used["lm_041"] is True


def test_a_titled_ground_storey_whose_door_lies_at_the_pavement_is_unchanged():
    b = F.building()
    b["level_marks"] = [F.mark("lm_001", 0.0, kind="ground_finished", point=(8.0, -3.0), raw="+-0.00", z=-0.15),
                        F.mark("lm_002", 0.0, kind="ground_finished", point=(-3.0, -3.0), raw="+-0.00", z=-0.15),
                        F.mark("lm_003", 0.0, kind="ground_finished", point=(-3.0, 11.0), raw="+-0.00", z=-0.15)]
    out = M.infer_levels(b)
    st = out["level_inference"]["street_storey"]
    assert st["id"] == "L0" and st["changed"] is False and st["by"] == "pavement"
    assert out["level_inference"]["ground_floor"] == "L0" and not C.check_street_storey(out)


def test_a_drawn_ground_line_is_kept():
    b = two_storeys()
    b["site"] = {"boundary_walls": [], "areas": [], "decor": [], "openings": [],
                 "ground": {"levels": [{"side": "all", "azimuth_deg": None,
                                        "z": {"value": -3.0, "method": "vector", "confidence": 1.0,
                                              "evidence": [{"file": "t.dxf", "method": "vector", "confidence": 1.0}],
                                              "note": "section ground line"}}]}}
    b["level_marks"] = list(PAVEMENT) + [F.mark("lm_029", 2.5, kind="ground_finished", point=(5.0, 11.0), level="L0",
                                                raw="+2.50", z=0.0)]
    out = M.infer_levels(b)
    g = out["site"]["ground"]
    line = g["levels"][0]
    assert line["z"]["value"] == -3.0 and line["z"]["method"] == "vector" and line["z"]["note"] == "section ground line"
    assert not line.get("from_mark")                                   # the drawn line stays, no mark's level replaces it
    assert [p for p in g["points"] if p["mark_id"] == "lm_029"][0]["used"] is False      # the plan-floor mark is no ground
    assert out["level_inference"]["street_storey"]["id"] == "L-1"


def test_without_a_pavement_mark_the_titled_storey_stays_unless_it_has_no_outside_door():
    b = two_storeys()
    assert M.infer_levels(b)["level_inference"]["street_storey"]["id"] == "L0"          # it has its balcony door
    b = two_storeys()
    b["openings"] = [o for o in b["openings"] if o["id"] != "d_front"]                 # no outside door on L0 at all
    st = M.infer_levels(b)["level_inference"]["street_storey"]
    assert st["id"] == "L-1" and st["by"] == "doors" and st["changed"] and not st["pavement_z"]


def test_infer_levels_with_a_street_storey_is_idempotent_and_the_input_unchanged():
    b0 = with_marks(*PAVEMENT, F.mark("lm_029", 2.5, kind="ground_finished", point=(5.0, 11.0), level="L0",
                                      raw="+2.50", z=0.0))
    before = copy.deepcopy(b0)
    once = M.infer_levels(b0)
    assert b0 == before
    twice = M.infer_levels(once)
    assert twice["level_inference"]["street_storey"] == once["level_inference"]["street_storey"]
    assert twice["site"]["ground"]["points"] == once["site"]["ground"]["points"]
    assert twice["site"]["plinth"] == once["site"]["plinth"]


def test_the_contract_names_the_faults_of_a_street_storey_record():
    b = M.infer_levels(with_marks(*PAVEMENT))
    bad = copy.deepcopy(b)
    bad["level_inference"]["street_storey"].update(id="L9", changed=False, by="title word", reason="")
    problems = C.check_street_storey(bad)
    assert len(problems) >= 4 and all(p.startswith("level_inference/street_storey") for p in problems)


def test_the_new_thresholds_are_in_the_builtin_and_the_yaml():
    from wenart.levels.rules import BUILTIN_PARAMS
    assert BUILTIN_PARAMS["street_door_tol_m"] == 1.0 and BUILTIN_PARAMS["entrance_pin_reach_m"] == 0.3


# ---- review pass 1 of S5 (13 Dec 2026): one rule for the ground floor, the titled storey's own doors, the pavement mark ----

def _title_door_front(b):
    """the titled storey's door back on the south wall (the street side), like the lower storey's"""
    d = next(o for o in b["openings"] if o["id"] == "d_front")
    lo = next(o for o in b["openings"] if o["id"] == "d_m1_front")
    d["wall_id"] = lo["wall_id"].replace("_m1_", "_", 1)
    d["center"] = list(lo["center"])
    return b


def test_without_a_pavement_the_titled_storeys_ramp_door_keeps_the_title():
    b = _title_door_front(two_storeys())
    b["site"] = {"boundary_walls": [], "areas": [], "decor": [], "openings": [],
                 "drawn_ramps": [{"door_id": "d_front", "text": "RAMP", "point": [5.0, -1.5]}]}
    assert M.infer_levels(b)["level_inference"]["street_storey"]["id"] == "L0"


def test_without_a_pavement_the_titled_storeys_garage_door_keeps_the_title():
    b = _title_door_front(two_storeys())
    d = next(o for o in b["openings"] if o["id"] == "d_front")
    d["garage"] = True
    d["kind"] = "garage"
    d["width"] = 2.5
    for r in b["rooms"]:
        if r["level_id"] == "L0":
            r["room_type"] = "garage"
    assert M.infer_levels(b)["level_inference"]["street_storey"]["id"] == "L0"


def test_a_lower_storeys_ramp_door_is_street_evidence_its_garage_door_is_not():
    b = with_marks(*PAVEMENT)
    b["site"] = {"boundary_walls": [], "areas": [], "decor": [], "openings": [],
                 "drawn_ramps": [{"door_id": "d_m1_front", "text": "RAMP", "point": [5.0, -1.5]}]}
    st = M.infer_levels(b)["level_inference"]["street_storey"]
    assert st["id"] == "L-1" and [d["id"] for d in st["doors"]] == ["d_m1_front"]       # the ramp's door counts
    assert not any(p.get("pinned_by") for p in M.infer_levels(b)["site"]["ground"]["points"])   # ... but is not pinned
    g = with_marks(*PAVEMENT)
    door = next(o for o in g["openings"] if o["id"] == "d_m1_front")
    door["garage"] = True
    door["kind"] = "garage"
    door["width"] = 2.5
    for r in g["rooms"]:
        if r["level_id"] == "L-1":
            r["room_type"] = "garage"
    assert M.infer_levels(g)["level_inference"]["street_storey"]["id"] == "L0"           # a garage door is no street


def test_an_outdoor_space_of_the_titled_storey_over_the_street_storey_is_upper_with_no_steps_to_the_ground():
    area = {"id": "sa_L0_teras", "level_id": "L0", "label": "TERAS", "label_raw": "TERAS", "polygon": None,
            "anchor": [5.0, 9.5], "kind": "terrace"}
    b = M.infer_levels(with_marks(*PAVEMENT, areas=[area]))
    assert b["level_inference"]["street_storey"]["id"] == "L-1"
    sp = next(s for s in b["site"]["outdoor_spaces"] if s["id"] == "os_L0_teras")
    assert sp["elevated"] is True and not sp.get("steps")             # before: "ground-floor space over a slope", steps 2.5 m down


def test_every_module_takes_the_ground_floor_from_one_rule():
    from wenart.blender import site as BS
    from wenart.reading_check import critic_checks as CC, structure as ST
    from wenart.levels.rules import ground_floor_of
    b = M.infer_levels(with_marks(*PAVEMENT))
    assert ground_floor_of(b["levels"], b["level_inference"])["id"] == "L-1" == M.ground_level(b)["id"]
    assert ground_floor_of(b["levels"], None)["id"] == "L0"            # no record: the title's rule
    assert CC._ground(b["levels"], b["level_inference"]) == -3.0 and CC.building_facts(b)["ground"] == -3.0
    assert ST.ground_elevation(b["levels"], b["level_inference"]) == -3.0
    wells, _w = BS.light_wells(b, M.base_levels(b), M.terrain_for(b, M.base_levels(b), BB.ground_outline(b, M.outlines_of(b)), M.outlines_of(b)),
                               BB.ground_outline(b, M.outlines_of(b)), M.outlines_of(b))
    assert not any(w["level_id"] == "L-1" for w in wells)               # the street storey's windows are no basement's


def test_the_pavement_mark_is_no_outlier_and_no_gate_victim_and_pins_the_street_doors():
    # plot side lengths read as ground marks (a median far under the floors) must not refuse the printed +-0.00
    junk = [F.mark(f"lm_j{i}", z + 2.5, kind="ground_finished", point=(15.0 + i, 20.0), level="L-1",
                   raw=f"--{-z:.2f}--", z=z) for i, z in enumerate((-30.0, -50.0, -70.0))]
    b = M.infer_levels(with_marks(*PAVEMENT[:3], *junk))
    rows = {p["mark_id"]: p for p in b["site"]["ground"]["points"]}
    assert all(rows[f"lm_p{i}"]["used"] is True for i in (1, 2, 3)) and all(not rows[f"lm_j{i}"]["used"] for i in range(3))
    assert rows["pin_d_m1_front"]["used"] is True and rows["pin_d_m1_front"]["z"] == -3.0
    terrain, threshold = door_terrain(b, "d_m1_front")
    assert terrain == pytest.approx(threshold, abs=0.15)


def test_the_readers_skip_the_ground_rows_a_run_refused():
    from wenart.blender import site as BS
    site = {"ground": {"points": [{"x": 4.0, "y": 2.0, "z": 9.0, "kind": "ground_finished", "mark_id": "lm_1",
                                   "used": False, "refused": "a canopy's level"}], "levels": []},
            "paving": [{"id": "sp_001", "polygon": [[0, 0], [8, 0], [8, 5], [0, 5]], "source": "site_plan", "build": True,
                        "area_id": "sa_terrace"}], "parking": [], "pools": []}
    p = next(x for x in BS.platforms(site) if x["id"] == "sp_001")
    assert p["z_source"] != "level marks" and not p["marks"]
    site["ground"]["points"][0]["used"] = True
    assert next(x for x in BS.platforms(site) if x["id"] == "sp_001")["marks"] == ["lm_1"]


def test_a_pin_never_takes_the_side_of_a_drawn_mark_the_mark_keeps_it_and_the_disagreement_is_reported():
    # one drawn ground mark on the door's side (one level per side): the pin is an inference, the mark is drawn
    pav = F.mark("lm_p1", 0.0, kind="ground_finished", point=(8.0, -2.0), level="L-1", raw="+-0.00", z=-2.5)
    b = M.infer_levels(with_marks(pav))
    g = b["site"]["ground"]
    levels = g["levels"]
    assert [lv["from_mark"] for lv in levels] == ["lm_p1"]                      # before: the pin's -3.00 took the side
    assert levels[0]["z"]["value"] == -2.5 and levels[0]["z"]["method"] == "vector" and levels[0]["z"]["confidence"] == 1.0
    rows = {p["mark_id"]: p for p in g["points"]}
    assert rows["lm_p1"]["used"] is True and rows["pin_d_m1_front"]["used"] is False
    assert "holds the drawn ground mark lm_p1" in rows["pin_d_m1_front"]["not_used"]
    conflict = [c for c in b["level_inference"]["conflicts"] if c["kind"] == "level_mark_mismatch"
                and "d_m1_front" in c["element_ids"] and "lm_p1" in c["element_ids"]]
    assert len(conflict) == 1 and "-3.00" in conflict[0]["description"] and "-2.50" in conflict[0]["description"]


def test_a_pin_on_a_free_side_is_labelled_inferred_with_the_door_not_drawn():
    # a drawn mark at the back, the door at the front: the pin takes the free front side, as an inference
    pav = F.mark("lm_p1", 0.0, kind="ground_finished", point=(5.0, 12.0), level="L-1", raw="+-0.00", z=-2.5)
    b = M.infer_levels(with_marks(pav))
    levels = {lv["side"]: lv for lv in b["site"]["ground"]["levels"]}
    pin = [lv for lv in levels.values() if str(lv.get("from_mark", "")).startswith("pin_")]
    assert len(pin) == 1 and levels and len(levels) == 2
    z = pin[0]["z"]
    assert z["method"] == "inferred" and z["confidence"] == 0.8 and "d_m1_front" in z["note"] and z["value"] == -3.0
    drawn = next(lv for lv in levels.values() if lv["from_mark"] == "lm_p1")
    assert drawn["z"]["method"] == "vector" and drawn["z"]["confidence"] == 1.0


def test_a_surface_with_pins_counts_marks_and_pins_apart_and_is_inferred():
    b = M.infer_levels(with_marks(*PAVEMENT))
    surface = b["site"]["ground"]["surface"]
    assert surface["kind"] in ("planar", "tin") and surface["inferred"] is True
    assert "4 ground marks and 1 entrance pins" in surface["reason"]            # before: "5 ground marks", inferred False
    # no pin: the surface is as drawn (three drawn marks over the threshold of the door: no pin, a flat-free surface)
    low = [F.mark(f"lm_q{i}", 0.0, kind="ground_finished", point=pt, level="L-1", raw="+-0.00", z=-3.0)
           for i, pt in enumerate(((2.0, -4.0), (9.0, -4.0), (5.0, 12.0)))]
    b2 = M.infer_levels(with_marks(*low))
    g2 = b2["site"]["ground"]
    assert not any(p.get("pinned_by") for p in g2["points"])                    # the case really has no pin
    s2 = g2["surface"]
    assert s2["kind"] in ("planar", "tin") and s2["inferred"] is False and "entrance pins" not in s2["reason"]


def _ramp_door_on_a_porch_under_the_ground():
    area = {"id": "sa_L-1_giris", "level_id": "L-1", "label": "GIRIS PORCH", "label_raw": "GIRIS PORCH", "polygon": None,
            "anchor": [5.0, -1.2], "kind": "porch"}
    b = with_marks(*PAVEMENT, areas=[area])
    b["site"]["drawn_ramps"] = [{"door_id": "d_m1_front", "text": "RAMPA", "point": [5.0, -1.5]}]
    return M.infer_levels(b)


def test_a_door_on_a_porch_under_the_ground_stays_below_the_ground_with_its_true_rise():
    b = _ramp_door_on_a_porch_under_the_ground()
    e = next(x for x in b["site"]["entrances"] if x["door_id"] == "d_m1_front")
    assert e.get("onto") and e["threshold_z"] == -3.0 and e["ground_z"] == pytest.approx(-2.5, abs=0.15)
    assert e["below_ground"] is True and e["rise"] < -0.3 and "below the ground in front" in e["reason"]   # before: False, 0


def test_a_drawn_ramp_that_no_solution_builds_is_a_finding_with_the_door_the_threshold_and_the_ground():
    b = _ramp_door_on_a_porch_under_the_ground()
    f = [c for c in b["level_inference"]["conflicts"] if c.get("rule") == "S5" and "drawn ramp not built" in c["description"]]
    assert len(f) == 1 and f[0]["element_ids"][0] == "d_m1_front"
    assert "RAMPA" in f[0]["description"] and "threshold -3.00 m" in f[0]["description"] and "ground mark" in f[0]["description"]
    assert any("drawn ramp RAMPA" in w and "not built" in w for w in b["level_inference"]["warnings"])


def test_a_below_ground_main_entrance_with_a_drawn_ramp_stays_main_and_says_how_it_is_reached():
    b = _ramp_door_on_a_porch_under_the_ground()
    e = next(x for x in b["site"]["entrances"] if x["door_id"] == "d_m1_front")
    assert e["below_ground"] is True and e["reached_by"] == "ramp" and e["drawn"] is True
    assert e["main"] is True and "a drawn ramp leads to it" in e["reason"]
    f = [c for c in b["level_inference"]["conflicts"] if c.get("rule") == "S5" and "drawn ramp not built" in c["description"]]
    assert len(f) == 1 and "main entrance" in f[0]["resolution"]
    # the consumers keep it as the main entrance
    from wenart.blender import door_states, opening_models
    assert door_states.main_entrance(b) == "d_m1_front"


def test_a_below_ground_door_with_no_drawn_way_down_is_no_main_entrance_and_gets_a_finding():
    area = {"id": "sa_L-1_giris", "level_id": "L-1", "label": "GIRIS PORCH", "label_raw": "GIRIS PORCH", "polygon": None,
            "anchor": [5.0, -1.2], "kind": "porch"}
    pav = F.mark("lm_p1", 0.0, kind="ground_finished", point=(8.0, -2.0), level="L-1", raw="+-0.00", z=-2.5)
    b = M.infer_levels(with_marks(pav, areas=[area]))              # one drawn mark holds the side: no pin lowers it
    e = next(x for x in b["site"]["entrances"] if x["door_id"] == "d_m1_front")
    assert e.get("onto") and e["below_ground"] is True and not e.get("reached_by") and e["main"] is False
    f = [c for c in b["level_inference"]["conflicts"] if c.get("rule") == "S5" and "no way down drawn" in c["description"]]
    assert len(f) == 1 and f[0]["element_ids"][0] == "d_m1_front" and "excluded from the main entrance" in f[0]["description"]
    from wenart.blender import door_states
    assert door_states.main_entrance(b) != "d_m1_front"


def test_a_canopy_word_in_front_of_a_buried_ramp_door_is_a_roof_and_the_door_is_still_reached_by_its_ramp():
    """Rounds S5 and S7 together (merge of 13 Dec 2026): a canopy label (saçak) is a roof over the door, never a floor the door
    opens onto; the buried door then takes the no-space branch: below the ground, reached by its drawn ramp, still the main entrance."""
    area = {"id": "sa_L-1_giris", "level_id": "L-1", "label": "GIRIS SACAK", "label_raw": "GIRIS SACAK", "polygon": None,
            "anchor": [5.0, -1.2], "kind": "porch"}
    b = with_marks(*PAVEMENT, areas=[area])
    b["site"]["drawn_ramps"] = [{"door_id": "d_m1_front", "text": "RAMPA", "point": [5.0, -1.5]}]
    b = M.infer_levels(b)
    sp = [x for x in b["site"]["outdoor_spaces"] if x["id"] == "os_L-1_giris"]
    assert len(sp) == 1 and sp[0]["kind"] == "canopy" and sp[0]["roof_only"] is True and sp[0]["doors"] == []
    e = next(x for x in b["site"]["entrances"] if x["door_id"] == "d_m1_front")
    assert not e.get("onto") and e["below_ground"] is True and e["rise"] < -0.3
    assert e["reached_by"] == "ramp" and e["drawn"] is True and e["main"] is True


import pytest as _pytest


def _levels_tm(b):
    levels, outlines = M.base_levels(b), M.outlines_of(b)
    outline = BB.ground_outline(b, outlines)
    return levels, M.terrain_for(b, levels, outline, outlines), outline, outlines


def _main_door_of_each_consumer(name, b):
    from wenart.blender import architect_actions as AA, door_states as DS, facade as FA, site as SS
    from wenart.levels import rules as R
    levels, tm, outline, outlines = _levels_tm(b)
    if name == "rules.main_entrance_of":
        return R.main_entrance_of(b)["door_id"]
    if name == "architect_actions.main_entrance_id":
        return AA.main_entrance_id(b)
    if name == "door_states.main_entrance":
        return DS.main_entrance(b)
    if name == "facade.main_entrance":
        return FA.main_entrance(b, levels)["id"]
    if name == "reading_check.score._main_entrance":
        from wenart.reading_check import score
        return score._main_entrance(dict(b))
    if name == "room_details.intercoms":
        from wenart.furniture import room_details as RD
        n = iter(range(100))
        got = RD.intercoms(b, lambda *a, **k: f"x{next(n)}", None) or {}
        return "d_m1_front" if any("beside d_m1_front" in t for v in got.values() for t in v) else None
    if name == "site.entrances":
        ents = {e["opening_id"]: e for e in SS.entrances(b, levels, tm, outline, outlines)}
        return "d_m1_front" if ents.get("d_m1_front", {}).get("way_down_unbuilt") is True else None
    raise AssertionError(name)


@_pytest.mark.parametrize("name", ["rules.main_entrance_of", "architect_actions.main_entrance_id", "door_states.main_entrance",
                                   "facade.main_entrance", "reading_check.score._main_entrance", "room_details.intercoms",
                                   "site.entrances"])
def test_a_below_ground_main_entrance_with_a_drawn_ramp_is_the_main_entrance_for_every_consumer(name):
    b = _ramp_door_on_a_porch_under_the_ground()
    assert next(e for e in b["site"]["entrances"] if e["door_id"] == "d_m1_front")["main"] is True
    assert _main_door_of_each_consumer(name, b) == "d_m1_front"


def test_the_main_facade_counts_the_below_ground_main_entrance_with_a_drawn_way_down():
    from wenart.blender import site as SS
    b = _ramp_door_on_a_porch_under_the_ground()
    levels, tm, outline, outlines = _levels_tm(b)
    ents = {e["opening_id"]: e for e in SS.entrances(b, levels, tm, outline, outlines)}
    assert ents["d_m1_front"]["way_down_unbuilt"] is True and ents["d_m1_front"]["axis"] == "-y"
    mf = SS.main_facade(b, levels, tm, outline, outlines)
    assert "d_m1_front" in mf["opening_ids"] and mf["axis"] == "-y"             # before: no entrance door, the outside openings
    # a below-ground door with no drawn way down is no entrance: the facade does not count it
    area = {"id": "sa_L-1_giris", "level_id": "L-1", "label": "GIRIS PORCH", "label_raw": "GIRIS PORCH", "polygon": None,
            "anchor": [5.0, -1.2], "kind": "porch"}
    pav = F.mark("lm_p1", 0.0, kind="ground_finished", point=(8.0, -2.0), level="L-1", raw="+-0.00", z=-2.5)
    b2 = M.infer_levels(with_marks(pav, areas=[area]))
    levels, tm, outline, outlines = _levels_tm(b2)
    assert "d_m1_front" not in [e["opening_id"] for e in SS.entrances(b2, levels, tm, outline, outlines)]


def test_a_below_ground_door_with_a_drawn_ramp_and_no_space_in_front_is_reached_by_the_ramp_with_its_signed_rise():
    b = with_marks(*PAVEMENT)
    b["site"] = {"boundary_walls": [], "areas": [], "decor": [], "openings": [],
                 "drawn_ramps": [{"door_id": "d_m1_front", "text": "RAMPA", "point": [5.0, -1.5]}]}
    pav = F.mark("lm_p0", 0.0, kind="ground_finished", point=(8.0, -2.0), level="L-1", raw="+-0.00", z=-2.5)
    b = M.infer_levels(with_marks(pav, b=b))                    # one drawn mark holds the side: the door stays under it
    e = next(x for x in b["site"]["entrances"] if x["door_id"] == "d_m1_front")
    assert e["below_ground"] is True and e["rise"] == pytest.approx(-0.5, abs=0.05)      # before: 0.0 (clamped)
    assert e["reached_by"] == "ramp" and e["drawn"] is True and e["main"] is True
    assert any(c.get("rule") == "S5" and "drawn ramp not built" in c["description"] for c in b["level_inference"]["conflicts"])


def test_the_report_table_names_the_drawn_way_down_of_a_below_ground_entrance():
    from wenart.report import m10
    b = _ramp_door_on_a_porch_under_the_ground()
    lines = m10.level_lines(m10.level_summary(b))
    assert any("d_m1_front" in line and "below the ground, reached by a drawn ramp (not built)" in line for line in lines)


def _no_space_ramp_door():
    b = with_marks(*PAVEMENT)
    b["site"] = {"boundary_walls": [], "areas": [], "decor": [], "openings": [],
                 "drawn_ramps": [{"door_id": "d_m1_front", "text": "RAMPA", "point": [5.0, -1.5]}]}
    pav = F.mark("lm_p0", 0.0, kind="ground_finished", point=(8.0, -2.0), level="L-1", raw="+-0.00", z=-2.5)
    return M.infer_levels(with_marks(pav, b=b))


def test_no_forecourt_or_path_is_laid_against_a_below_ground_door_whose_way_down_is_not_built():
    from wenart.blender import site as SS
    b = _no_space_ramp_door()
    e = next(x for x in b["site"]["entrances"] if x["door_id"] == "d_m1_front")
    assert e["below_ground"] and e["reached_by"] == "ramp" and e.get("onto") is None       # no labelled space in front
    levels, tm, outline, outlines = _levels_tm(b)
    # before: a paved forecourt at the ground (-2.50) started at the door face, 0.5 m up its leaf
    assert SS.inferred_forecourt(b, levels, tm, outline, outlines, SS.inferred_plot(outline)) is None
    prep = BB.prepare_once(b)
    inf = prep["site"].get("inferred") or {}
    assert not any(a.get("id") == "forecourt_inferred" for a in prep["site"].get("areas") or [])
    assert not any("d_m1_front" in (p.get("opening_ids") or []) for p in inf.get("paths") or [])
    assert any("d_m1_front" in w and "not built" in w and "S5" in w
               for w in (inf.get("warnings") or []) + (prep["site"].get("warnings") or []))


def test_the_sense_rule_counts_a_door_with_a_drawn_way_down_as_a_way_in():
    from wenart.reading_check import sense
    b = _no_space_ramp_door()
    for o in b["openings"]:
        if o.get("type") == "door" and o["id"] != "d_m1_front":
            o["entrance_refused"] = True
    b["site"]["entrances"] = [e for e in b["site"]["entrances"] if e["door_id"] == "d_m1_front"]
    d = next(o for o in b["openings"] if o["id"] == "d_m1_front")
    d["entrance_refused"] = True                        # no outer door of the storeys is left: only the record is a way in
    assert sense.no_entrance(b) == []
    for e in b["site"]["entrances"]:
        e.pop("reached_by")                             # a buried door with no drawn way is no way in
    assert sense.no_entrance(b)


def test_a_ramp_override_is_allowed_for_the_door_whose_drawn_ramp_is_not_built():
    from wenart.levels import edits
    b = _no_space_ramp_door()
    meta = {"model": "t", "round": 1}
    got = edits._set_entrance(b, {"door_id": "d_m1_front", "solution": "ramp", "reason": "the drawn RAMPA answers it"}, meta)
    assert got == ["d_m1_front"]
    with pytest.raises(Exception):
        edits._set_entrance(b, {"door_id": "d_m1_front", "solution": "steps", "reason": "x"}, meta)


def test_the_agents_ramp_on_a_door_with_a_drawn_unbuilt_ramp_is_recorded_and_builds_nothing():
    from wenart.blender import site as SS
    from wenart.levels import edits
    b = _no_space_ramp_door()
    edits._set_entrance(b, {"door_id": "d_m1_front", "solution": "ramp", "reason": "the drawn RAMPA answers it"},
                        {"model": "t", "round": 1})
    b = M.infer_levels(b)                                  # the override is applied by the next levels run
    e = next(x for x in b["site"]["entrances"] if x["door_id"] == "d_m1_front")
    assert e["solution"] == "ramp" and e["ramp"]["ratio"] == "1:14" and e["ramp"]["length"] == pytest.approx(7.0, abs=0.1)
    assert e["adjusted_by_ai"]["reason"] == "the drawn RAMPA answers it" and e["below_ground"] and e["reached_by"] == "ramp"
    assert any("d_m1_front" in w and "agent's ramp" in w and "not done yet" in w for w in b["level_inference"]["warnings"])
    levels, tm, outline, outlines = _levels_tm(b)
    ent = next(x for x in SS.entrances(b, levels, tm, outline, outlines) if x["opening_id"] == "d_m1_front")
    assert ent["way_down_unbuilt"] is True                 # the entrance still has no built way down
    inf = BB.prepare_once(b)["site"].get("inferred") or {}
    assert not any(s.get("opening_id") == "d_m1_front" for s in inf.get("steps") or [])      # nothing is built for it


def test_x3_and_x4_report_an_entrance_whose_drawn_ramp_is_not_built_as_minor_findings():
    from wenart.blender import exterior_checks as XC
    b = _no_space_ramp_door()
    prep = BB.prepare_once(b)
    out3, out4 = [], []
    XC._x3(b, prep, out3)
    XC._x4(b, prep, None, out4)
    x3 = [v for v in out3 if "d_m1_front" in str(v) and "drawn ramp is not built (S5)" in str(v)]
    x4 = [v for v in out4 if "d_m1_front" in str(v) and "drawn ramp is not built (S5)" in str(v)]
    assert len(x3) == 1 and len(x4) == 1
    assert all("minor" in str(v) for v in x3 + x4)
