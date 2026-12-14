"""Round D2, review pass 1 (14 Dec 2026), part d: the two sites the first pass left unguarded (a ring read as one polygon).

- ``blender.stair_access._ring(_poly(ring))``: ``_poly`` is ``buffer(0)`` of a ring, a MultiPolygon when the ring pinches;
- ``synthetic.generate`` took ``.exterior`` of the union of the wall polygons, several polygons when the walls do not touch.
"""
from __future__ import annotations

import pytest
from shapely.geometry import box

from test_d2_review1a_20261214 import pinch


def test_stair_access_ring_of_a_pinched_ring_is_its_largest_part():
    from wenart.blender import stair_access as SA
    ring = [list(p) for p in pinch(3.0, 2.0).exterior.coords][:-1]
    poly = SA._poly(ring)
    assert poly.geom_type == "MultiPolygon"                      # the premise: buffer(0) of a pinch
    got = SA._ring(poly)                                          # AttributeError before the round
    assert abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(got, got[1:] + got[:1])) / 2.0) == pytest.approx(9.0)


def test_the_synthetic_generator_takes_the_outer_ring_of_separate_wall_polygons():
    from wenart import robust as RB
    from shapely.ops import unary_union
    walls = [box(0, 0, 5, 0.2), box(0, 4, 5, 4.2)]               # two walls that do not touch
    assert unary_union(walls).geom_type == "MultiPolygon"
    assert RB.largest_polygon(unary_union(walls)).exterior is not None
    import inspect, wenart.synthetic.generate as gen
    assert "RB.largest_polygon(unary_union(wall_polys))" in inspect.getsource(gen)
