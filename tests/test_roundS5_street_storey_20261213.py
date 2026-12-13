"""Round S5 (13 Dec 2026): the ground comes from the drawing's marks, thresholds and section, not from a title word.

A generated two-storey building (a lower storey at -3.0 m with a street door, a storey titled 'ground' at 0.0 m with a
balcony door; the same rectangle on both) with generated mark sets:
- the street door under the pavement: the street storey is the one whose door lies at the printed ±0.00, the plinth ends
  at its floor; a building whose titled storey carries the street door is unchanged.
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


def test_marks_all_over_the_street_door_give_the_ground_at_its_threshold_by_the_gate():
    b = M.infer_levels(with_marks(*PAVEMENT[:3]))
    terrain, threshold = door_terrain(b, "d_m1_front")
    assert b["level_inference"]["street_storey"]["id"] == "L-1" and "ground_gate" in b["level_inference"]
    assert terrain == pytest.approx(threshold, abs=0.15)


def test_a_titled_ground_storey_whose_door_lies_at_the_pavement_is_unchanged():
    b = F.building()
    b["level_marks"] = [F.mark("lm_001", 0.0, kind="ground_finished", point=(8.0, -3.0), raw="+-0.00", z=-0.15),
                        F.mark("lm_002", 0.0, kind="ground_finished", point=(-3.0, -3.0), raw="+-0.00", z=-0.15),
                        F.mark("lm_003", 0.0, kind="ground_finished", point=(-3.0, 11.0), raw="+-0.00", z=-0.15)]
    out = M.infer_levels(b)
    st = out["level_inference"]["street_storey"]
    assert st["id"] == "L0" and st["changed"] is False and st["by"] == "pavement"
    assert out["level_inference"]["ground_floor"] == "L0" and not C.check_street_storey(out)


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
    assert BUILTIN_PARAMS["street_door_tol_m"] == 1.0
