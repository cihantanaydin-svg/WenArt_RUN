"""Round D2, review pass 3 (14 Dec 2026), part b: a moved record carries its own label.

CLAUDE.md: every change keeps ``drawn_*`` and is labelled ``adjusted_by_ai`` with the reason. A piece or a door that a split
moves to the new room says so itself ("moved to <new room> by the outline split of <room>"), not only the room's list.
"""
from __future__ import annotations

from wenart import robust as RB

from test_d2_review2b_20261214 import pinched


def test_a_moved_piece_and_a_moved_door_are_labelled_with_the_reason():
    b = pinched()
    RB.sanitise_room_outlines(b, "reading.end")
    bed, wardrobe = b["furniture"]
    d1, d2 = b["openings"]
    for rec, field in ((bed, "room_id"), (d1, "swing_side")):
        label = rec["adjusted_by_ai"]
        assert label["by"] == "code" and label["rule"] == RB.RULE_MOVED
        assert label["reason"] == f"{rec['id']}: moved to r1_part2 by the outline split of r1"
        assert label["changed"] == {field: "r1"} and rec[f"drawn_{field}"] == "r1"
    assert "adjusted_by_ai" not in wardrobe and "adjusted_by_ai" not in d2            # what stayed is not labelled


def test_a_piece_with_a_label_keeps_it_and_adds_ours():
    b = pinched()
    b["furniture"][0]["adjusted_by_ai"] = {"by": "code", "rule": "snap_to_wall", "reason": "f1: snapped",
                                           "changed": {"center": [6.0, 3.7]}}
    RB.sanitise_room_outlines(b, "reading.end")
    label = b["furniture"][0]["adjusted_by_ai"]
    assert label["rule"] == "snap_to_wall" and label["reason"] == "f1: snapped"
    assert label["rules"] == ["snap_to_wall", RB.RULE_MOVED]
    assert label["move_reason"] == "moved to r1_part2 by the outline split of r1"
    assert label["changed"]["room_id"] == "r1" and label["changed"]["center"] == [6.0, 3.7]
