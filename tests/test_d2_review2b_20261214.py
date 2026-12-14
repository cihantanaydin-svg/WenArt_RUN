"""Round D2, review pass 2 (14 Dec 2026), part b: a split moves the links with the part.

A room read as one that is two parts keeps its largest part as the room and the other part as a second room
(``<id>_part2``). Every record that names the room and stands in the second part (a drawn piece, a text, a mark) gets the
new room id, a door whose swing side lies in the part opens into the new room, ``drawn_room_id`` / ``drawn_swing_side`` keep
what was read, and ``has_documented_furniture`` of both rooms is computed from the furniture each holds.
"""
from __future__ import annotations

import pytest
from shapely.geometry import Point, Polygon

from wenart import robust as RB

RING = [(0, 0), (4, 0), (4, 2.5), (8, 2.5), (8, 5), (4, 5), (4, 2.5), (0, 2.5)]        # two 10 m2 halves pinched at (4, 2.5)


def pinched():
    return {"rooms": [{"id": "r1", "level_id": "L0", "label": "Bedroom", "room_type": "bedroom", "polygon": [list(p) for p in RING],
                       "has_documented_furniture": True,
                       "evidence": [{"file": "a.dwg", "page": 1, "method": "vector", "confidence": 1.0}]}],
            "furniture": [{"id": "f1", "room_id": "r1", "type": "bed", "footprint": {"center": [6.0, 3.75], "size": [1.6, 2.0], "rotation_deg": 0}},
                          {"id": "f2", "room_id": "r1", "type": "wardrobe", "footprint": {"center": [1.0, 1.0], "size": [1.0, 0.6], "rotation_deg": 0}}],
            "openings": [{"id": "d1", "type": "door", "swing_side": "r1", "center": [6.0, 2.5]},
                         {"id": "d2", "type": "door", "swing_side": "r1", "center": [2.0, 0.0]}],
            "furniture_texts": [{"id": "t1", "room_id": "r1", "text": "bed", "at": [7.0, 4.0]}],
            "warnings": []}


def test_a_split_moves_the_piece_the_door_and_the_text_into_the_new_room():
    b = pinched()
    RB.sanitise_room_outlines(b, "reading.end")
    polys = {r["id"]: Polygon(r["polygon"]) for r in b["rooms"]}
    assert set(polys) == {"r1", "r1_part2"}
    bed, wardrobe = b["furniture"]
    assert bed["room_id"] == "r1_part2" and bed["drawn_room_id"] == "r1"
    assert polys[bed["room_id"]].contains(Point(bed["footprint"]["center"]))
    assert wardrobe["room_id"] == "r1" and "drawn_room_id" not in wardrobe
    d1, d2 = b["openings"]
    assert d1["swing_side"] == "r1_part2" and d1["drawn_swing_side"] == "r1" and d2["swing_side"] == "r1"
    assert b["furniture_texts"][0]["room_id"] == "r1_part2"
    new = next(r for r in b["rooms"] if r["id"] == "r1_part2")
    assert new["has_documented_furniture"] is True and new["outline_reduced"]["moved_here"]["furniture"] == ["f1"]
    assert next(r for r in b["rooms"] if r["id"] == "r1")["has_documented_furniture"] is True


def test_the_parent_that_keeps_no_piece_is_no_longer_a_furnished_room():
    b = pinched()
    b["furniture"] = b["furniture"][:1]                       # only the bed, which lies in the second part
    RB.sanitise_room_outlines(b, "reading.end")
    rooms = {r["id"]: r for r in b["rooms"]}
    assert rooms["r1_part2"]["has_documented_furniture"] is True and rooms["r1"]["has_documented_furniture"] is False


def test_a_second_part_without_furniture_is_not_a_furnished_room():
    b = pinched()
    b["furniture"] = b["furniture"][1:]                       # only the wardrobe, in the room that stays
    RB.sanitise_room_outlines(b, "reading.end")
    rooms = {r["id"]: r for r in b["rooms"]}
    assert rooms["r1_part2"]["has_documented_furniture"] is False and rooms["r1"]["has_documented_furniture"] is True


def test_the_ground_floor_cut_moves_the_links_too():
    import itertools
    from types import SimpleNamespace

    from wenart.ingest import ground_floor as GF
    cnt = itertools.count(1)
    build = SimpleNamespace(ids=SimpleNamespace(next=lambda kind, lid=None: f"w_new_{next(cnt)}"), warn=lambda t: None,
                            review=lambda t: None)
    ring = [[0, 0], [10, 0], [10, 4], [0, 4]]
    walls = [{"id": f"w{i}", "level_id": "L0", "start": s, "end": e, "thickness": 0.2, "exterior": True, "height": 2.7}
             for i, (s, e) in enumerate(zip(ring, ring[1:] + ring[:1]))]
    r = {"id": "r_A", "level_id": "L0", "label": "Room", "room_type": "living", "polygon": ring, "status": "verified",
         "has_documented_furniture": True, "evidence": [{"file": "p.dxf", "method": "vector", "confidence": 1.0}]}
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}], "walls": walls, "rooms": [r], "warnings": [],
         "openings": [{"id": "d1", "type": "door", "swing_side": "r_A", "center": [8.0, 0.0]}],
         "furniture": [{"id": "f1", "room_id": "r_A", "type": "sofa", "footprint": {"center": [8.0, 2.0], "size": [2.0, 0.9], "rotation_deg": 0}}]}
    foot = Polygon([(0, 0), (4.5, 0), (4.5, 4), (5.5, 4), (5.5, 0), (10, 0), (10, 6), (0, 6)])
    GF.cut(build, b, "L0", {"polygon": foot}, "test")
    assert b["furniture"][0]["room_id"] == "r_A_part2" and b["openings"][0]["swing_side"] == "r_A_part2"
    new = next(x for x in b["rooms"] if x["id"] == "r_A_part2")
    assert new["has_documented_furniture"] is True
