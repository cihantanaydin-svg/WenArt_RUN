"""Round D2 (14 Dec 2026): a code rule never crashes on a room whose outline is (or becomes) a MultiPolygon.

Cases: real20 (the ground floor cut at the footprint line leaves ``r_L0_oda_2`` with a hairline spike that folds over
itself when rounded to 4 decimals; ``Polygon.buffer(0)`` of that ring is a MultiPolygon, and ``placer.room_context``
read ``.exterior`` on it) and real26 (a room shrunk by its inset is several parts; ``drawn_strokes._candidates`` read
``.exterior`` on it). One test per consumer; each failed with ``AttributeError: 'MultiPolygon' object has no attribute
'exterior'`` before the round.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from shapely.geometry import MultiPolygon, Polygon, box

from wenart import robust as RB

# real20 r_L0_oda_2, as the fresh reading wrote it (14 Dec 2026): a self-crossing ring
BOWTIE = [[11.322, 5.584], [13.5736, 5.584], [13.9, 5.4914], [13.9, 5.2595], [14.4025, 5.2595], [14.3519, 3.48],
          [14.3518, 3.48], [14.4001, 5.175], [14.2121, 5.1804], [14.1638, 3.48], [11.322, 3.48]]


def room(rid="r_L0_oda_2", poly=None, **kw):
    return dict({"id": rid, "level_id": "L0", "label": "Oda", "room_type": "bedroom", "polygon": poly or BOWTIE,
                 "area_computed": 5.9, "has_documented_furniture": False, "status": "verified", "evidence": []}, **kw)


def building(rooms=None, **kw):
    return dict({"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}], "walls": [], "openings": [],
                 "rooms": rooms if rooms is not None else [room()], "furniture": []}, **kw)


def test_the_real20_ring_really_is_a_multipolygon_after_buffer0():
    p = Polygon(BOWTIE)
    assert not p.is_valid
    assert p.buffer(0).geom_type == "MultiPolygon"       # the premise of the crash


def multi():
    """Two parts, as a room shrunk by an inset or cut by a stair box."""
    return box(0, 0, 4, 3).union(box(5, 0, 6, 1))


# -- the helpers ----------------------------------------------------------------------------------------------------

def test_largest_polygon_and_parts():
    m = multi()
    assert m.geom_type == "MultiPolygon"
    assert RB.largest_polygon(m).equals(box(0, 0, 4, 3))
    assert len(RB.polygon_parts(m)) == 2
    assert RB.largest_polygon(None).is_empty and RB.largest_polygon(Polygon()).is_empty
    assert len(RB.exterior_coords(m)) == 8
    assert RB.exterior_distance(m, box(10, 0, 11, 1).centroid) > 4.0


def test_valid_outline_reports_the_dropped_part():
    best, rec = RB.valid_outline(Polygon(BOWTIE))
    assert best.geom_type == "Polygon" and best.is_valid
    assert rec["kind"] == "invalid" and rec["dropped_m2"] < 0.01 and not rec["suspect"] and rec["level"] == "sliver"
    assert rec["reason"] and len(rec["parts_m2"]) >= 2
    best, rec = RB.valid_outline(multi())
    assert best.area == 12.0 and rec["kind"] == "multipolygon" and rec["dropped_m2"] == 1.0
    assert rec["suspect"] is False                                   # 1 of 13 m2 is under the share
    assert RB.valid_outline(box(0, 0, 1, 1))[1] is None


def test_two_rooms_read_as_one_is_flagged_suspect():
    two = Polygon([(0, 0), (4, 4), (4, 0), (0, 4)])                  # a bowtie of two equal triangles
    best, rec = RB.valid_outline(two)
    assert rec["suspect"] and rec["level"] == "split" and "second room labelled inferred" in rec["reason"]
    assert rec["kept_rings"] and Polygon(rec["kept_rings"][0]).area == pytest.approx(4.0)


def test_round_outline_is_valid_after_rounding():
    ring, rec = RB.round_outline(Polygon([(0, 0), (4, 0), (4, 3), (0, 3)]), 4)
    assert len(ring) == 4 and rec is None
    # the real20 spike: valid at full precision, folded over itself once rounded to 4 decimals
    p = Polygon([(0, 0), (2, 0), (2.00004, 1), (2.00001, 1), (2.00003, 0.5), (3, 0.5), (3, 2), (0, 2)])
    ring, rec = RB.round_outline(p, 4)
    assert Polygon(ring).is_valid and Polygon(ring).area > 5.0


def test_sanitise_room_outlines_records_the_reduction_on_the_room():
    b = building()
    out = RB.sanitise_room_outlines(b, "test")
    assert len(out) == 1 and out[0]["room_id"] == "r_L0_oda_2"
    r = b["rooms"][0]
    assert Polygon(r["polygon"]).is_valid and r["drawn_polygon"] == BOWTIE
    assert r["adjusted_by_ai"]["by"] == "code" and "dropped" in r["adjusted_by_ai"]["reason"]
    assert out[0]["where"] == "test"
    assert r["outline_reduced"]["dropped_m2"] < 0.01 and b["outline_reductions"][0]["room_id"] == "r_L0_oda_2"
    assert RB.sanitise_room_outlines(b, "again") == []               # idempotent


def test_sanitise_keeps_an_existing_adjustment_and_adds_the_rule():
    b = building([room(adjusted_by_ai={"by": "code", "rule": "ground_cut", "reason": "cut"})])
    RB.sanitise_room_outlines(b, "test")
    a = b["rooms"][0]["adjusted_by_ai"]
    assert a["rule"] == "ground_cut" and a["rules"] == ["ground_cut", "d2_outline_largest_part"] and a["outline_reason"]


# -- one test per consumer -------------------------------------------------------------------------------------------

def test_placer_room_context_on_the_real20_room():
    from wenart.furniture import placer
    ctx = placer.room_context(building(), room())
    assert ctx.polygon.geom_type == "Polygon" and ctx.polygon.is_valid and ctx.polygon.area > 5.5
    assert ctx.segments


def test_decor_plant_position_on_the_real20_room():
    from wenart.furniture import decor
    center, why = decor.plant_position(room(), [], building())     # the stage of the real20 crash
    assert center is None or len(center) == 2


def test_infer_room_poly_and_ring():
    from wenart.furniture import infer
    assert infer._room_poly(room()).geom_type == "Polygon"
    assert infer._room_ring(room()).geom_type == "LinearRing"


def test_wet_fixtures_room_context():
    from wenart.furniture import wet_fixtures as WF
    ctx = WF.room_context(building(), room(), [])
    assert ctx.room_poly is not None and ctx.room_poly.geom_type == "Polygon"
    d = WF.side_distances({"center": [12.0, 4.0], "size": [0.6, 0.4], "rotation_deg": 0.0}, ctx.room_poly)
    assert len(d) == 2


def test_program_width_helpers_take_several_parts():
    from wenart.furniture import program
    assert program.longest_wall(multi()) == 4.0
    assert program.min_width(multi()) > 0.0


def test_bakeoff_room_polygon():
    from wenart.agent import bakeoff
    assert bakeoff.room_polygon(room()).geom_type == "Polygon"


def test_party_eaves_clip_on_a_multipart_outline():
    from wenart.blender import party_eaves
    b = building([], level_inference={"rules_staged": {"party_eaves": True}})
    b["walls"] = [{"id": "w1", "level_id": "L0", "start": [14.0, 0.0], "end": [14.0, 8.0], "thickness": 0.2,
                   "party_wall": {"internal": False}}]
    out, notes = party_eaves.clip([tuple(p) for p in BOWTIE], b, "L0")
    assert len(out) >= 3 and Polygon(out).is_valid


def test_agent_build_room_needing_with_a_bowtie_room():
    from wenart.ingest import agent_build
    p = {"line_notation_room_need_m": 0.3, "line_wall_pad_m": 0.05, "line_notation_room_share": 0.5}
    wall = {"id": "w1", "level_id": "L0", "start": [11.3, 5.58], "end": [13.5, 5.58], "thickness": 0.2}
    assert agent_build.room_needing(building(), wall, p) == "r_L0_oda_2"


def test_void_fit_with_a_bowtie_soft_room():
    from wenart.sheets import to_building
    soft = room(room_type="storage")
    got = to_building.void_fit([[12.0, 4.0], [13.0, 4.0], [13.0, 5.0], [12.0, 5.0]], "L0", [soft])
    assert "stacks" in got


def test_twins_exterior_distance_over_parts():
    from shapely.geometry import Point
    assert RB.exterior_distance(multi(), Point(5.5, 0.5)) == pytest.approx(0.5)
