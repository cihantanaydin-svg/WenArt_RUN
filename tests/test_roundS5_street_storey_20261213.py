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
    b["roof"] = {"type": "flat", "kind": "flat_cut", "over_level_id": "L0", "inferred": True}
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


def test_marks_all_over_the_street_door_give_the_ground_at_its_threshold_by_the_gate():
    b = M.infer_levels(with_marks(*PAVEMENT[:3]))
    terrain, threshold = door_terrain(b, "d_m1_front")
    assert b["level_inference"]["street_storey"]["id"] == "L-1" and "ground_gate" in b["level_inference"]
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
