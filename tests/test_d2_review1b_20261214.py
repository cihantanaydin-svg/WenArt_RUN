"""Round D2, review pass 1 (14 Dec 2026), part b: a part of an outline over the suspect share is kept, never lost.

CLAUDE.md: where the documents are silent or illogical the AI infers and completes, labelled inferred; a drawn thing
is removed only when it is clearly not what it was read as. A room outline read as one that is two parts (a pinch, a
footprint line through a room) keeps its largest part as the room and every other part of a room's size as a second
room labelled ``inferred`` ("part of <room> read as one room"); both rooms carry ``adjusted_by_ai`` by code and
``drawn_polygon``; the building is not stopped.
"""
from __future__ import annotations

import itertools
from types import SimpleNamespace

import pytest
from shapely.geometry import Polygon

from wenart import robust as RB

from test_d2_multipolygon_20261214 import building, room
from test_d2_review1a_20261214 import pinch


def pinched_room():
    ring = [list(p) for p in pinch(3.0, 3.0).exterior.coords][:-1]
    return room("r_pinch", ring, area_computed=18.0, evidence=[{"file": "p.dxf", "page": 1, "layer": "WALL",
                                                                 "method": "vector", "confidence": 0.9}])


def test_a_pinched_outline_keeps_its_second_part_as_an_inferred_room():
    b = building([pinched_room()])
    out = RB.sanitise_room_outlines(b, "test")
    assert [x["room_id"] for x in out] == ["r_pinch", "r_pinch_part2"]
    a, c = b["rooms"]
    assert Polygon(a["polygon"]).is_valid and Polygon(c["polygon"]).is_valid
    assert Polygon(a["polygon"]).area == pytest.approx(9.0) and Polygon(c["polygon"]).area == pytest.approx(9.0)
    assert c["inferred"] is True and c["part_of"] == "r_pinch" and c["status"] == "unverified"
    assert c["label"] == a["label"] and c["room_type"] == a["room_type"]
    ev = c["evidence"][0]
    assert ev["method"] == "inferred" and ev["file"] == "p.dxf" and ev["parts_m2"] == [9.0, 9.0]
    assert ev["plan_crop"]["room_id"] == "r_pinch" and "part of r_pinch read as one room" in ev["reason"]
    for r in (a, c):
        assert r["adjusted_by_ai"]["by"] == "code" and r["drawn_polygon"] and r["outline_reduced"]["level"] == "split"
    assert a["outline_reduced"]["second_rooms"] == ["r_pinch_part2"]
    assert a["adjusted_by_ai"]["rule"] == "d2_outline_split"
    assert all("room outline" in w or "outline" in w for w in b["warnings"]) and len(b["warnings"]) == 2


def test_a_part_under_the_share_is_dropped_and_recorded_not_kept():
    ring = [list(p) for p in pinch(10 ** 0.5, 1.0).exterior.coords][:-1]
    b = building([room("r_a", ring)])
    out = RB.sanitise_room_outlines(b, "test")
    assert len(b["rooms"]) == 1 and out[0]["level"] == "part" and out[0]["dropped_m2"] == pytest.approx(1.0)
    assert "part dropped" in b["rooms"][0]["outline_reduced"]["reason"]


def _cut(room_poly, foot_poly):
    from wenart.ingest import ground_floor as GF
    cnt = itertools.count(1)
    build = SimpleNamespace(ids=SimpleNamespace(next=lambda kind, lid=None: f"w_new_{next(cnt)}"),
                            warn=lambda t: None, review=lambda t: None)
    walls = [{"id": f"w{i}", "level_id": "L0", "start": s, "end": e, "thickness": 0.2, "exterior": True, "height": 2.7}
             for i, (s, e) in enumerate(zip(room_poly, room_poly[1:] + room_poly[:1]))]
    r = {"id": "r_A", "level_id": "L0", "label": "Room", "room_type": "living", "polygon": room_poly,
         "status": "verified", "evidence": [{"file": "p.dxf", "method": "vector", "confidence": 1.0}]}
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}], "walls": walls, "openings": [], "rooms": [r],
         "furniture": [], "warnings": []}
    return b, GF.cut(build, b, "L0", {"polygon": foot_poly}, "test")


def test_a_footprint_line_through_a_room_keeps_both_halves_as_rooms():
    # 10 x 4 room, footprint without a 1 m strip across its middle: two halves of about 17 m2 inside the footprint
    foot = Polygon([(0, 0), (4.5, 0), (4.5, 4), (5.5, 4), (5.5, 0), (10, 0), (10, 6), (0, 6)])
    b, rec = _cut([[0, 0], [10, 0], [10, 4], [0, 4]], foot)
    assert len(b["rooms"]) == 2 and rec["rooms_cut"] == ["r_A"] and rec["rooms_split"] == ["r_A_part2"]
    a, c = b["rooms"]
    assert Polygon(a["polygon"]).area > 16.0 and Polygon(c["polygon"]).area > 16.0
    assert Polygon(a["polygon"]).is_valid and Polygon(c["polygon"]).is_valid
    assert c["inferred"] and c["part_of"] == "r_A" and c["adjusted_by_ai"]["rule"] == "d2_outline_split"
    assert a["adjusted_by_ai"]["rules"] == ["ground_cut", "d2_outline_split"] and a["drawn_polygon"]
    assert [x["room_id"] for x in b["outline_reductions"]] == ["r_A", "r_A_part2"]
    assert all(x["where"] == "ground_floor.cut" and x["level"] == "split" for x in b["outline_reductions"])
    assert any("r_A_part2" in w for w in b["warnings"])


def test_a_cut_that_leaves_one_part_is_unchanged():
    foot = Polygon([(0, 0), (10, 0), (10, 2.4), (0, 2.4)])
    b, rec = _cut([[0, 0], [10, 0], [10, 4], [0, 4]], foot)
    assert len(b["rooms"]) == 1 and rec.get("rooms_split") is None and not b.get("outline_reductions")
