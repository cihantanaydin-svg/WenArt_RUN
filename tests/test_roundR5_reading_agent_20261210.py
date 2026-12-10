"""Round R5 (10 Dec 2026): what the readers could not say in round 4 (phase 2).

One section per cause of ``docs/progress.md`` "Round R5"; each test has the wrong case that failed on the code of round R4.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

import test_roundR4_reading_agent_20261210 as R4


# ------------------------------------------------------------------------------------------------------ cause 1: a room closes from the walls of its own round
HULL = {"id": "ph", "kind": "completion", "points_at": ["ib_L0_001"], "answer": {"completion": "hull_wall"}, "reason": "the north wall is drawn", "confidence": 0.8}


def test_cause1_a_hull_wall_completion_on_a_drawn_line_is_a_wall_of_the_round_and_comes_before_the_room():
    from wenart.reading_agent import order as OD
    from wenart.reading_agent import verify as VF

    cx = R4._cx_file(R4._open_box())
    assert VF.tier_of(HULL, cx) == 1 and VF.tier_of(R4.ROOM, cx) == 2
    assert OD.tier_of_rec(HULL) == 2, "no resolver: nothing is known of what it points at, it stays in the rest (a level or a room is no line)"
    done = VF.verify_all(cx, [R4.ROOM, HULL])                      # the room is listed BEFORE the wall it rests on
    assert done[1]["verdict"] != VF.REJECTED and done[1]["effect"]["op"] == "line_role" and done[1]["effect"]["completion"] == "hull_wall", done[1]["message"]
    assert done[0]["verdict"] == VF.INFERRED and done[0]["effect"]["op"] == "room_add", done[0]["message"]
    rest = done[0]["effect"]["rests_on"]
    assert [x["proposal"] for x in rest] == ["ph"] and "rests on the accepted proposal(s) ph" in done[0]["message"]
    # the apply side agrees: the verdict's effect is a wall of a wall role (tier 1)
    assert OD.tier_of_effect(done[1]["effect"]) == 1


def test_cause1_without_that_wall_the_room_is_still_rejected_and_the_message_names_the_open_ends():
    from wenart.reading_agent import verify as VF

    alone = VF.verify_all(R4._cx_file(R4._open_box()), [R4.ROOM])
    assert alone[0]["verdict"] == VF.REJECTED and "no closed face" in alone[0]["message"]
    assert "free wall ends near the label" in alone[0]["message"], alone[0]["message"]
    assert "(0, 5)" in alone[0]["message"] and "(5, 5)" in alone[0]["message"], "the two ends the north wall would join are named"


def test_cause1_the_open_end_threshold_is_named_in_the_defaults_and_in_the_builtin_set():
    from wenart.reading_agent import BUILTIN, params

    p = params()
    for k in ("room_open_end_reach_m", "room_open_end_count"):
        assert k in BUILTIN and p[k] == BUILTIN[k]
