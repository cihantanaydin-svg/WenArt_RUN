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
