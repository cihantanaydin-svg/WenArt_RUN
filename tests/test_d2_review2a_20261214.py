"""Round D2, review pass 2 (14 Dec 2026), part a: area alone does not make a part a room; zero-area noise is no part.

One keep rule (``robust.keep_part``) for the ground-floor cut and the reading's net: a part becomes a room only with
``outline_part_min_m2`` AND ``outline_part_min_width_m``; every other part is recorded as "part dropped" with its area and
width. A part of 1e-6 m2 or less is a GEOS artefact: no record.
"""
from __future__ import annotations

import pytest
from shapely.geometry import MultiPolygon, Polygon, box

from wenart import robust as RB

from test_d2_multipolygon_20261214 import building, room
from test_d2_review1a_20261214 import pinch
from test_d2_review1b_20261214 import _cut


def test_the_width_of_a_part_is_twice_its_largest_inscribed_disc():
    assert RB.part_width(box(0, 0, 10, 0.2)) == pytest.approx(0.2, abs=0.01)
    assert RB.part_width(box(0, 0, 4, 4)) == pytest.approx(4.0, abs=0.01)
    assert RB.part_width(Polygon()) == 0.0


def test_a_cut_leaving_a_thin_strip_drops_it_and_says_why():
    # 10 x 4 room, a 0.3 m slot across the footprint leaves a 0.2 m wide strip of 2 m2 (more than a room's area)
    foot = Polygon([(-1, 0), (10, 0), (10, 0.4), (0, 0.4), (0, 0.7), (10, 0.7), (10, 4), (-1, 4)])
    b, rec = _cut([[0, 0], [10, 0], [10, 4], [0, 4]], foot)
    assert [r["id"] for r in b["rooms"]] == ["r_A"] and rec.get("rooms_split") is None
    red = b["rooms"][0]["outline_reduced"]
    assert red["level"] == "part" and not red["suspect"] and not red["kept_rings"]
    assert red["dropped_parts"] == [{"area_m2": 2.0, "width_m": pytest.approx(0.2, abs=0.01)}]
    assert "part dropped" in red["reason"] and "2.00 m2, 0.20 m wide" in red["reason"] and "0.9 m of width" in red["reason"]
    assert b["outline_reductions"][0]["where"] == "ground_floor.cut"


def test_a_part_with_a_rooms_area_and_a_rooms_width_is_a_room_in_the_cut_and_the_net():
    foot = Polygon([(0, 0), (4.5, 0), (4.5, 4), (5.5, 4), (5.5, 0), (10, 0), (10, 6), (0, 6)])
    b, _rec = _cut([[0, 0], [10, 0], [10, 4], [0, 4]], foot)
    assert [r["id"] for r in b["rooms"]] == ["r_A", "r_A_part2"]
    b2 = building([room("r_p", [list(p) for p in pinch(3.0, 3.0).exterior.coords][:-1])])
    RB.sanitise_room_outlines(b2, "test")
    assert [r["id"] for r in b2["rooms"]] == ["r_p", "r_p_part2"]


def test_a_small_lobe_of_the_net_is_dropped_with_its_area_and_width():
    # a 1.0 m2 room with a 0.2 m2 lobe (17 % of the outline: over the share, under a room's area)
    ring = [list(p) for p in pinch(1.0, 0.2 ** 0.5).exterior.coords][:-1]
    b = building([room("r_lobe", ring)])
    out = RB.sanitise_room_outlines(b, "test")
    assert [r["id"] for r in b["rooms"]] == ["r_lobe"] and out[0]["level"] == "part" and not out[0]["kept_rings"]
    assert "0.20 m2, 0.45 m wide" in out[0]["reason"] and "part dropped" in out[0]["reason"]


def test_a_wide_enough_but_thin_second_part_is_a_part_not_a_second_room():
    # 40 m2 and a 10 x 0.6 m part (6 m2, 13 % of the outline: area and share pass, the width of 0.6 m does not)
    best, rec = RB.valid_outline(MultiPolygon([box(0, 0, 10, 4), box(0, 5, 10, 5.6)]))
    assert best.area == pytest.approx(40.0) and rec["level"] == "part" and not rec["kept_rings"]
    assert rec["dropped_parts"][0]["width_m"] == pytest.approx(0.6, abs=0.01)


def test_zero_area_noise_is_no_part_and_no_record():
    ghost = MultiPolygon([box(0, 0, 10, 4), box(20, 0, 20.0001, 0.0001)])      # 1e-8 m2: GEOS noise
    best, rec = RB.valid_outline(ghost)
    assert rec is None and best.area == pytest.approx(40.0)
    b = building([room("r_n", [[0, 0], [10, 0], [10, 4], [0, 4]])])
    assert RB.reduce_room(b, b["rooms"][0], ghost, "test") is None
    assert not b.get("outline_reductions") and "outline_reduced" not in b["rooms"][0]
    # the real20 shape: a noise part next to a real hairline is a sliver of the real part only
    _best, rec2 = RB.valid_outline(MultiPolygon([box(0, 0, 10, 4), box(20, 0, 20.01, 0.01), box(30, 0, 30.0001, 0.0001)]))
    assert rec2["level"] == "sliver" and rec2["parts_m2"] == [40.0, 0.0001]
