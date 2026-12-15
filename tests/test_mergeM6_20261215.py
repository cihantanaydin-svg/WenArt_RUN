"""Merge fix of 15 Dec 2026 (looks round L6 on real03's 14 levels): the neighbour storey range of a tall block is never
inverted, so ``neighbour_houses`` never takes a modulo by an empty span."""
from wenart.blender import site as S


def test_a_tall_block_gets_neighbours_of_the_cap_not_an_inverted_range():
    lo, hi = S.storey_range(14)
    assert (lo, hi) == (6, 6)
    assert S.storey_range(20) == (6, 6)
    assert S.storey_range(12) == (6, 6)


def test_the_span_is_at_least_one_for_every_building_height():
    for own in range(1, 61):
        lo, hi = S.storey_range(own)
        assert 1 <= lo <= hi <= S.NEIGHBOUR_HOUSES["storeys_max"] or (lo, hi) == (1, 2), own


def test_the_documented_ranges_are_kept():
    assert S.storey_range(None) == (1, 2)
    assert S.storey_range(2) == (1, 2)
    assert S.storey_range(3) == (2, 4)
    assert S.storey_range(4) == (2, 5)
    assert S.storey_range(5) == (3, 6)
