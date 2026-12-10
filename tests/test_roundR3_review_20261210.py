"""Review of 10 Dec 2026: fixes of round R3 (the reviewer's verdict "merge after fixes"). One test per fix, with the wrong case."""
from __future__ import annotations

import pytest

from tests import test_roundR3_reading_agent_20261209 as R3
from wenart.reading_agent import source as SR


def _core_cx(extra_rooms=()):
    cx = R3._cx3(sc=[{"check": "RC14", "rule": "core_continuity", "level": "L0", "message": "the lift r_L0_lift on L0 has no lift above it on L1",
                      "element_ids": ["r_L0_lift"], "place": [7.0, 1.0], "other_level": "L1", "where": "above"}])
    for r in extra_rooms:
        cx.src.rooms[r["id"]] = r
    return cx


# ---- B1: the RC14 rule measures the lift on the other storey, in the pinned registration
def test_b1_a_lift_that_overlaps_on_the_other_storey_refutes_a_missing_core_and_the_own_lift_does_not():
    cx = _core_cx()
    verdict, msg, checks, effect, changes = R3._v3(cx, "sc001", ["r_L1_lift"])
    assert verdict != "rejected" and effect["fit_rule"] == "RC14:core_continuity", msg
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L0_lift"])               # the finding's own lift: the shortcut by element id is gone
    assert verdict == "rejected" and "not L1" in msg, msg


def test_b1_a_lift_1_9_m_off_with_5_percent_overlap_is_no_continuation():
    off = {"id": "r_L1_lift_off", "level_id": "L1", "room_type": "shaft", "label": "Lift", "polygon": R3._sq(7.9, 0, 9.9, 2)}
    cx = _core_cx([off])
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L1_lift_off"])
    assert verdict == "rejected" and "overlaps the lift by" in msg, msg
    cx = _core_cx([off])
    cx.pins = {"L1": (-1.9, 0.0)}                                      # the file's anchors lay L1 1.9 m west: the same shaft after all
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L1_lift_off"])
    assert verdict != "rejected", msg
    cx = _core_cx([dict(off, id="r_L1_lift_off2", polygon=R3._sq(6.0, 0, 8.0, 2))])
    cx.pins = {"L1": (-1.9, 0.0)}                                      # and a lift that overlapped unpinned is off once pinned
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L1_lift_off2"])
    assert verdict == "rejected", msg


# ---- B2: an entrance door is wider than the level's interior door class, or leads into a different flat
def _hall_house(side_a=(4, 0, 10, 6), side_b=(-8, 0, 0, 6), w=0.9, lift=True):
    def room(rid, lab, rtype, box):
        return {"id": rid, "level_id": "L0", "room_type": rtype, "label": lab, "polygon": R3._sq(*box)}

    def door(oid, c, width, **kw):
        o = {"id": oid, "level_id": "L0", "type": "door", "center": c, "width": width, "size_tag": {"text": f"{int(width * 100)}/210", "w": width}}
        o.update(kw)
        return o
    ops = [door("d_1", [4.0, 2.0], w), door("d_2", [0.0, 2.0], w)] + [door(f"d_i{k}", [40.0, 2.0 * k], 0.9) for k in (1, 2, 3)]
    if lift:
        ops.append(door("d_lift", [2.0, 0.0], 1.4, lift_door=True))
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "walls": [], "level_marks": [], "documents": [], "furniture": [], "site": {},
            "rooms": [room("hall", "Hall", "hall", (0, 0, 4, 4)), room("fa", "Living", "living", side_a), room("fb", "Living", "living", side_b)],
            "openings": ops}


def _landing(b):
    from wenart.reading_agent import fit as FT

    cx = R3._cx5(b)
    return FT.landing_reason(cx, next(r for r in b["rooms"] if r["id"] == "hall")), cx


def test_b2_two_interior_doors_make_no_landing_and_two_doors_into_two_flats_do():
    why, _ = _landing(_hall_house())                                    # 0.9 m doors (the level's class) into two flats of 36 and 48 m2
    assert why and why.startswith("a landing: the lift door d_lift and 2 flat entrance doors"), why
    why, _ = _landing(_hall_house(side_a=(4, 0, 7, 3), side_b=(-3, 0, 0, 3)))   # the same two 0.9 m doors into two 9 m2 rooms of one flat
    assert why is None, "a room with two 90/210 interior doors is no landing"
    why, _ = _landing(_hall_house(lift=False))
    assert why is None, "no lift door and no stair: no landing"


def test_b2_a_door_wider_than_the_levels_door_class_is_an_entrance_even_into_a_small_room():
    why, cx = _landing(_hall_house(side_a=(4, 0, 7, 3), side_b=(-3, 0, 0, 3), w=1.1))
    assert why and "2 flat entrance doors" in why, why
    from wenart.reading_agent import fit as FT

    assert FT.door_class(cx, "L0") == pytest.approx(0.9)
    few = _hall_house(lift=False)
    few["openings"] = few["openings"][:2]
    assert FT.door_class(R3._cx5(few), "L0") is None, "too few doors drawn to measure a class"


# ---- B3: what ends a stair on the top storey is measured: the roof covers the footprint, the rooms are drawn rooms of a flat
def _top3(rooms=(), completions=(), roof=None, extra_stairs=(), regions=None):
    cx = R3._topmost(rooms=rooms, completions=completions, roof=roof)
    for f in extra_stairs:
        cx.src.stairs[f["id"]] = f
        cx.src.levels.setdefault(f["level_id"], {"id": f["level_id"], "order": -1, "elevation": -3.0})
    if regions:
        cx.src.regions.update(regions)
    return R3._stairs_t()._top(cx)


_ROOF = {"id": "cp_roof_001", "kind": "roof_flat", "level": "L1", "items": ["roof"]}


def test_b3_the_roof_branch_measures_that_the_roof_covers_the_stair_and_no_roof_plan_draws_a_stair_over_it():
    from wenart.reading_agent import verify as VF

    verdict, msg, checks, effect, _ = _top3(completions=[_ROOF], roof=R3._sq(0, 0, 10, 10))
    assert verdict == VF.FROM_DOCUMENTS and effect["top_of_measured"]["top_storey"]["roof_share"] >= 0.99, msg
    verdict, msg, *_ = _top3(completions=[_ROOF], roof=R3._sq(20, 20, 30, 30))      # a roof that lies elsewhere covers nothing of the stair
    assert verdict == VF.REJECTED and "covers only 0%" in msg, msg
    roofstair = {"id": "f_R_001", "level_id": "LR", "type": "stair", "footprint": {"center": [5.0, 5.0], "size": [2.6, 2.6], "rotation_deg": 0.0},
                 "evidence": [{"region_id": "r_roof", "method": "vector"}]}
    verdict, msg, *_ = _top3(completions=[_ROOF], roof=R3._sq(0, 0, 10, 10), extra_stairs=[roofstair], regions={"r_roof": {"id": "r_roof", "class": "roof_plan"}})
    assert verdict == VF.REJECTED and "roof-plan region draws the stair f_R_001" in msg, msg
    verdict, msg, *_ = _top3(completions=[_ROOF], roof=R3._sq(0, 0, 10, 10), extra_stairs=[roofstair], regions={"r_roof": {"id": "r_roof", "class": "floor_plan"}})
    assert verdict == VF.FROM_DOCUMENTS, "a stair of another floor plan is no roof stair"


def test_b3_the_duplex_branch_counts_only_rooms_a_drawn_label_types():
    from wenart.reading_agent import verify as VF

    ok = R3._flat_room()
    assert _top3(rooms=[ok])[0] == VF.FROM_DOCUMENTS
    for what, change in (("a role-named hall", {"room_type": "hall", "label": "Hall", "label_role": True}),
                         ("a hall by its type", {"room_type": "hall", "label": "Hall"}),
                         ("a name inferred from a neighbour", {"label_inferred": {"method": "open_neighbour"}}),
                         ("an inferred terrace", {"room_type": "balcony", "label": "Terrace", "inferred": True,
                                                   "evidence": [{"method": "inferred", "rule": "roof_terrace_floor"}]}),
                         ("an inferred room of a living type", {"evidence": [{"method": "inferred"}]}),
                         ("a room with no label", {"label": ""})):
        verdict, msg, *_ = _top3(rooms=[dict(ok, **change)])
        assert verdict == VF.REJECTED, what


def test_b3_the_common_stair_core_that_runs_through_the_storeys_is_no_duplex_floor():
    from wenart.reading_agent import verify as VF

    ok = R3._flat_room()
    # a stair on each of two other storeys stands in the room: it is the core of the building, not the upper floor of a flat
    s0 = {"id": "f_L0_x", "level_id": "L0", "type": "stair", "footprint": {"center": [5.0, 5.0], "size": [2.6, 2.6], "rotation_deg": 0.0}}
    s2 = dict(s0, id="f_B_x", level_id="LB")
    verdict, msg, *_ = _top3(rooms=[ok], extra_stairs=[s2])               # f_L0_001 is already one storey below: with LB that is two
    assert verdict == VF.REJECTED, msg
