"""Round D2, review pass 3 (14 Dec 2026), part c: guard walls move with a split; records in a dropped part are not silent.

A guard wall names its space in ``guard_of`` (not ``room_id``): it moves with the part like a piece. A record of the room that
stands in a part that was dropped (no room) keeps the room and is listed in the reduction (``in_dropped_part``), named in the
reading check's finding and in the report, so the reduction leaves nothing silent.
"""
from __future__ import annotations

import json

from shapely.geometry import MultiPolygon, Polygon, box

from wenart import reading_check
from wenart import robust as RB

from test_d2_multipolygon_20261214 import building, room
from test_d2_review2b_20261214 import pinched


def test_a_guard_wall_in_the_second_part_moves_with_it():
    b = pinched()
    b["walls"] = [{"id": "g1", "guard_of": "r1", "start": [5.0, 4.9], "end": [7.0, 4.9], "parapet": True},
                  {"id": "g2", "guard_of": "r1", "start": [1.0, 0.1], "end": [3.0, 0.1], "parapet": True},
                  {"id": "w9", "guard_of": "r9", "start": [5.0, 4.9], "end": [7.0, 4.9]}]
    RB.sanitise_room_outlines(b, "reading.end")
    g1, g2, w9 = b["walls"]
    assert g1["guard_of"] == "r1_part2" and g1["drawn_guard_of"] == "r1" and g1["adjusted_by_ai"]["rule"] == RB.RULE_MOVED
    assert g2["guard_of"] == "r1" and w9["guard_of"] == "r9"
    new = next(r for r in b["rooms"] if r["id"] == "r1_part2")
    assert new["outline_reduced"]["moved_here"]["walls"] == ["g1"]


def _room_with_a_thin_part():
    """A 10 x 4 room read together with a 10 x 0.6 m strip: no room (0.6 m wide), so it is dropped."""
    b = building([room("r_a", [[0, 0], [10, 0], [10, 4], [0, 4]])])
    b["furniture"] = [{"id": "f_in", "room_id": "r_a", "type": "table", "footprint": {"center": [5.0, 5.3], "size": [0.4, 0.4], "rotation_deg": 0}},
                      {"id": "f_main", "room_id": "r_a", "type": "sofa", "footprint": {"center": [5.0, 2.0], "size": [2.0, 0.9], "rotation_deg": 0}}]
    b["openings"] = [{"id": "d_strip", "type": "door", "swing_side": "r_a", "center": [2.0, 5.3]}]
    RB.reduce_room(b, b["rooms"][0], MultiPolygon([box(0, 0, 10, 4), box(0, 5, 10, 5.6)]), "test")
    return b


def test_the_records_in_a_dropped_part_are_listed_and_keep_their_room():
    b = _room_with_a_thin_part()
    assert [r["id"] for r in b["rooms"]] == ["r_a"]
    x = b["outline_reductions"][0]
    assert x["level"] == "part" and x["in_dropped_part"] == {"furniture": ["f_in"], "openings": ["d_strip"]}
    assert b["rooms"][0]["outline_reduced"]["in_dropped_part"] == x["in_dropped_part"]
    assert b["furniture"][0]["room_id"] == "r_a" and b["furniture"][1]["room_id"] == "r_a"        # nothing is moved to no room


def test_the_finding_and_the_report_name_the_stranded_records(tmp_path):
    b = _room_with_a_thin_part()
    (tmp_path / "building.json").write_text(json.dumps(b), encoding="utf-8")
    got = [f for f in reading_check.check(tmp_path)["findings"] if f.get("claim") == "outline_part_dropped"]
    assert len(got) == 1 and "f_in" in got[0]["message"] and "d_strip" in got[0]["message"] and "f_main" not in got[0]["message"]
    from wenart.ingest import pipeline as PL
    text = "\n".join(PL._reading_section(b))
    assert "f_in" in text and "d_strip" in text


def test_a_reduction_with_nothing_stranded_has_no_such_key():
    b = building([room("r_a", [[0, 0], [10, 0], [10, 4], [0, 4]])])
    RB.reduce_room(b, b["rooms"][0], MultiPolygon([box(0, 0, 10, 4), box(0, 5, 10, 5.6)]), "test")
    assert "in_dropped_part" not in b["outline_reductions"][0]


def test_a_record_on_the_edge_of_a_dropped_part_is_listed_too():
    # the reviewer's bench: the centre lies exactly on the edge of the dropped strip (y 5.0 .. 5.6)
    b = building([room("r_a", [[0, 0], [10, 0], [10, 4], [0, 4]])])
    b["furniture"] = [{"id": "f_edge", "room_id": "r_a", "type": "bench", "footprint": {"center": [5.0, 5.0], "size": [1.0, 0.4], "rotation_deg": 0}},
                      {"id": "f_main", "room_id": "r_a", "type": "sofa", "footprint": {"center": [5.0, 2.0], "size": [2.0, 0.9], "rotation_deg": 0}}]
    RB.reduce_room(b, b["rooms"][0], MultiPolygon([box(0, 0, 10, 4), box(0, 5, 10, 5.6)]), "test")
    assert b["outline_reductions"][0]["in_dropped_part"] == {"furniture": ["f_edge"]}
    assert "f_edge" in RB.stranded_text(b["outline_reductions"][0])


def test_a_record_on_the_edge_of_a_kept_part_moves_with_it():
    from test_d2_review2b_20261214 import pinched
    b = pinched()
    b["furniture"] = [{"id": "f_edge", "room_id": "r1", "type": "bench", "footprint": {"center": [6.0, 5.0], "size": [1.0, 0.4], "rotation_deg": 0}}]
    RB.sanitise_room_outlines(b, "reading.end")                  # (6, 5) is on the outer edge of the second part
    assert b["furniture"][0]["room_id"] == "r1_part2"
