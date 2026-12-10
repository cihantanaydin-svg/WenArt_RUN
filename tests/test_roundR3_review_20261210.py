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
