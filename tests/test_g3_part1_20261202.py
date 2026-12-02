"""Round G3, part 1 (2 Dec 2026): generated cases with known answers, every probe turned and mirrored (the user's rule of
30 Nov, lesson UL600; UL610: look-alikes and the answer already present). The expected outcome of each case is computed
from its generator, never from the code under test. Pure, CPU only.

- Item 0, the tie rule of the main wall part (rooms.tied_parts_order; the review of d652ae43 and 2eaaf1dc): parts tie
  only within the reading's own precision and only with one outline; the tie set by single linkage; the other levels'
  footprints decide only by a real margin and only from levels whose registration holds; then more room labels, the
  room names, the face areas, each a winner by margin (the same answer in every order and orientation); a tie nothing
  breaks is a question for the architect. Labels fed in the pipeline's order.
"""
from __future__ import annotations

import itertools
import math
import random

import pytest
from shapely.geometry import Point, Polygon, box

from test_g2_rereview_20261202 import _g0_9_case
from test_g2_review_20261201 import _MSheet, _read
from test_g2_generality_20261201 import _built


# ================================================================ item 0: the tie rule
def _order(sh, stack=None, info=None):
    """The parts of a sheet's wall union in the tie rule's order (rooms.tied_parts_order as union_parts_wings calls it)."""
    from wenart.ingest import rooms as R
    parts = R.union_parts(R.drop_inner_pieces(R.wall_union(sh.walls)))

    def ring_labels(part):
        own = [Polygon(r) for r in part.interiors]
        return [k for k, q in enumerate(sh.points) if any(r.contains(Point(q)) for r in own)]
    return R.tied_parts_order(parts, ring_labels, stack,
                              names_of=lambda idx: sorted(R._fold_label(sh.labels[k].text) for k in idx), info=info)


def _holds(part, pts) -> bool:
    filled = Polygon(part.exterior)
    return all(filled.contains(Point(q)) for q in pts)


@pytest.mark.parametrize("scale", (1.0, 0.5))
@pytest.mark.parametrize("variant", ("equal", "second part", "other levels over the second part",
                                     "other levels, too little more"))
@pytest.mark.parametrize("mirror", (False, True))
def test_t0_every_whole_degree_gives_the_same_main_part(scale, variant, mirror):
    """Every whole degree, plain and mirrored, at two sizes (86 m2 and 23 m2 parts, where the 1 mm snap of the corners
    moves the areas up to 4.8e-4 apart): the tie rule always heads the same part, the one the generator says."""
    bad = []
    for deg in range(360):
        sh, a, b, stack, main, other = _g0_9_case((float(deg), mirror), variant, scale)
        parts = _order(sh, stack)
        if not _holds(parts[0], main):
            bad.append(deg)
    assert not bad, bad[:20]


@pytest.mark.parametrize("variant", ("equal", "second part", "other levels over the second part",
                                     "other levels, too little more"))
@pytest.mark.parametrize("mirror", (False, True))
def test_t0_end_to_end_every_fifth_degree(variant, mirror):
    """derive_rooms (the whole part decision) every 5 degrees, plain and mirrored: the main part built, the other not."""
    bad = []
    for deg in range(0, 360, 5):
        sh, a, b, stack, main, other = _g0_9_case((float(deg), mirror), variant)
        res = _read(sh, stack=stack)
        if not (len(_built(res, main)) == len(main) and not _built(res, other)):
            bad.append(deg)
    assert not bad, bad


def _sq(x, area, w=10.0):
    """A part ``w`` m wide of the given filled area with one room ring inside."""
    h = area / w
    return box(x, 0, x + w, h).difference(box(x + 0.2, 0.2, x + w - 0.2, h - 0.2))


@pytest.mark.parametrize("order", list(itertools.permutations(range(3))))
def test_t0_the_tie_set_is_single_linkage_and_order_free(order):
    """Probe p8: A, B = A - 0.45 tol, C = A - 1.4 tol (tol of the reading's precision): one tie set by single linkage,
    whatever order rounding gives; C holds the most labels and heads it in every order."""
    from wenart.ingest import rooms as R
    a0 = 100.0
    tol = R.part_tie_tol(_sq(0, a0), _sq(0, a0))
    parts = [_sq(0, a0), _sq(20, a0 - 0.45 * tol), _sq(40, a0 - 1.4 * tol)]
    labs = {0: [5], 1: [3], 2: [0, 1, 2]}
    ordered = [parts[k] for k in order]
    out = R.tied_parts_order(ordered, lambda p: labs[next(k for k, q in enumerate(parts) if q is p)])
    assert out[0] is parts[2]


@pytest.mark.parametrize("area", (4.0, 23.0, 86.0, 427.0))
@pytest.mark.parametrize("share", (0.01, 0.02))
def test_t0_a_real_one_percent_difference_never_ties(area, share):
    """A part 1 % (or 2 %) larger is the larger, however many labels the other holds."""
    from wenart.ingest import rooms as R
    w = math.sqrt(area)
    big = _sq(0, area * (1.0 + share), w=w)
    small = _sq(3 * w, area, w=w)
    out = R.tied_parts_order([big, small], lambda p: [0, 1, 2, 3] if p is small else [9])
    assert out[0] is big
    assert R.part_tie_tol(big, small) < share * area


@pytest.mark.parametrize("seed", range(24))
def test_t0_two_outlines_of_one_area_do_not_tie(seed):
    """Two flats of different outlines whose areas agree within the precision (probe p5, seed 37): the larger as read
    stays the main one; the tie needs one outline."""
    from wenart.ingest import rooms as R
    rnd = random.Random(seed)
    w1 = rnd.uniform(4.0, 6.0)
    h1 = rnd.uniform(9.0, 12.0)
    area = w1 * h1
    w2 = w1 * rnd.uniform(0.85, 0.95)
    h2 = area / w2 * (1.0 - 1e-4)                    # 0.01 % smaller: within the tolerance, another outline
    a = box(0, 0, w1, h1).difference(box(0.2, 0.2, w1 - 0.2, h1 - 0.2))
    b = box(20, 0, 20 + w2, h2).difference(box(20.2, 0.2, 20 + w2 - 0.2, h2 - 0.2))
    assert not R.one_outline(a, b)
    out = R.tied_parts_order([a, b], lambda p: [0, 1, 2] if p is b else [])
    assert out[0] is a


@pytest.mark.parametrize("turn", (0.0, 37.0, 180.0, 251.0))
def test_t0_a_sliver_of_another_level_never_beats_the_labels(turn):
    """Probe p3 (a): another level's footprint nicks the one-label block by 0.02 m2: the six-label block stays main."""
    sh = _MSheet(turn, False, (0.0, 0.0))
    ws, hs = [3.4, 3.6, 3.2], [3.8, 4.2]
    a = sh.flat(0.0, 0.0, ws, hs, 0.25, 0.1)
    n0 = len(sh.labels)
    b = sh.flat(14.0, 0.0, ws, hs, 0.25, 0.1)
    for k in range(len(sh.labels) - 1, n0, -1):          # the second block keeps one label
        del sh.labels[k]
        del sh.points[k]
    b = b[:1]
    sliver = [Polygon([sh.p(q) for q in ((13.875, 2.0), (13.895, 2.0), (13.895, 3.0), (13.875, 3.0))])]
    res = _read(sh, stack=sliver)
    assert len(_built(res, a)) == len(a) and not _built(res, b)


def test_t0_three_blocks_with_slivers_give_one_head_in_every_order():
    """Probe p3 (b): three equal blocks (labels 3, 2, 1) with slivers of other levels on two of them: one head in every
    input order (no cycle): the block with three labels."""
    from wenart.ingest import rooms as R
    sh = _MSheet(0.0, False, (0.0, 0.0))
    ws, hs = [3.4, 3.6, 3.2], [3.8, 4.2]
    for x0, keep in ((0.0, 3), (14.0, 2), (28.0, 1)):
        n0 = len(sh.labels)
        sh.flat(x0, 0.0, ws, hs, 0.25, 0.1)
        for k in range(len(sh.labels) - 1, n0 + keep - 1, -1):
            del sh.labels[k]
            del sh.points[k]
    parts = sorted(R.union_parts(R.drop_inner_pieces(R.wall_union(sh.walls))), key=lambda p: p.bounds[0])
    tol = R.part_tie_tol(parts[0], parts[1])
    stack = [Polygon([(13.875, 2.0), (13.875 + 0.6 * tol, 2.0), (13.875 + 0.6 * tol, 3.0), (13.875, 3.0)]),
             Polygon([(27.875, 2.0), (27.875 + 1.2 * tol, 2.0), (27.875 + 1.2 * tol, 3.0), (27.875, 3.0)])]

    def ring_labels(part):
        own = [Polygon(r) for r in part.interiors]
        return [k for k, q in enumerate(sh.points) if any(r.contains(Point(q)) for r in own)]
    heads = {R.tied_parts_order(list(perm), ring_labels, stack)[0].bounds[0] for perm in itertools.permutations(parts)}
    assert heads == {parts[0].bounds[0]}


@pytest.mark.parametrize("turn", ((0.0, False), (90.0, True), (180.0, False), (270.0, True)))
def test_t0_a_tie_nothing_breaks_is_asked(turn):
    """Two blocks alike in everything (outline, labels, names, faces): the first as read is main, the decision says the
    margin is 0, a warning says so and the other block's question asks which of them is this floor."""
    sh = _MSheet(turn[0], turn[1], (2.0, 1.0))
    ws, hs = [3.4, 3.6, 3.2], [3.8, 4.2]
    sh.flat(0.0, 0.0, ws, hs, 0.25, 0.1)
    sh.flat(16.0, 0.0, ws, hs, 0.25, 0.1)
    res = _read(sh)
    assert res.part_decisions[0]["features"].get("tie_margin") == 0
    assert any("nothing tells apart" in w for w in res.warnings)
    assert res.unbuilt_parts and "which of them is this floor" in res.unbuilt_parts[0]["question"]


@pytest.mark.parametrize("reg,holds", (
    (None, True), ({"method": "reference", "residual_m": 0.0}, True), ({"method": "outline", "residual_m": 0.03}, True),
    ({"method": "outline", "residual_m": 5.63}, False), ({"method": "columns", "residual_m": 22.75}, False),
    ({"method": "shaft", "residual_m": 0.4}, True), ({"method": "axis_grid", "residual_m": 0.2}, True),
    ({"method": "outline", "residual_m": None}, False)))
def test_t0_only_levels_whose_registration_holds_stack(reg, holds):
    """real16's L1 (5.63 m) and L-1 (22.75 m) were laid on the ground floor though their registration failed: only the
    reference, a level its core, stairs or grid placed, or an outline fit within the sheets stage's residual stack."""
    from wenart.ingest import pipeline as PL
    assert PL.registration_holds(reg) is holds
