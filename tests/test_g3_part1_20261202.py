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
    assert any("no evidence tells apart" in w and "undecided" in w for w in res.warnings)
    assert res.unbuilt_parts and "which of them is this floor" in res.unbuilt_parts[0]["question"]


@pytest.mark.parametrize("turn", ((0.0, False), (37.0, True), (90.0, False), (180.0, True), (251.0, False)))
@pytest.mark.parametrize("n", (3, 5))
def test_t0_of_blocks_alike_in_everything_the_middle_one_is_main(turn, n):
    """real16 (four equal blocks, the same rooms): of parts alike in outline, labels and faces, the one nearest the
    middle of them all is built as the main one, in every turn and mirror (an odd row has one); G3 fix round (F4): a
    choice by geometry alone is undecided (margin 0, the architect asked); an even, symmetric row stays a tie that is
    asked (test_t0_a_tie_nothing_breaks_is_asked)."""
    sh = _MSheet(turn[0], turn[1], (3.0, -1.0))
    ws, hs = [3.4, 3.6, 3.2], [3.8, 4.2]
    blocks = [sh.flat(14.0 * k, 0.0, ws, hs, 0.25, 0.1) for k in range(n)]
    res = _read(sh)
    mid = blocks[n // 2]
    assert len(_built(res, mid)) == len(mid), res.part_decisions[:2]
    assert res.part_decisions[0]["features"].get("tie_margin", 0) == 0
    assert res.part_decisions[0]["features"].get("tie_undecided") is True
    assert any("undecided" in w and "the middle of the tied parts" in w for w in res.warnings)


@pytest.mark.parametrize("reg,holds", (
    (None, True), ({"method": "reference", "residual_m": 0.0}, True), ({"method": "outline", "residual_m": 0.03}, True),
    ({"method": "outline", "residual_m": 5.63}, False), ({"method": "columns", "residual_m": 22.75}, False),
    ({"method": "shaft", "residual_m": 0.4}, True), ({"method": "axis_grid", "residual_m": 0.2}, True),
    ({"method": "shaft", "residual_m": 22.7539}, False),
    ({"method": "outline", "residual_m": None}, False)))
def test_t0_only_levels_whose_registration_holds_stack(reg, holds):
    """real16's L1 (5.63 m) and L-1 (22.75 m) were laid on the ground floor though their registration failed: only the
    reference, a level its core, stairs or grid placed, or an outline fit within the sheets stage's residual stack."""
    from wenart.ingest import pipeline as PL
    assert PL.registration_holds(reg) is holds


# ================================================================ item 1: W7 thin partitions (thin_walls)
W7_PART_LAYERS = ("DUVAR", "duvar-kesim", "BOLME", "0", "A-WALL-PRTN", "7")
G4_KEYS = "g4_thin_drafted,g4_thin_door,g4_thin_passage,g4_thin_narrow,g4_thin_window,g4_thin_edge"   # round G4
W7_TURNS = ((0.0, False), (37.0, False), (90.0, True), (143.0, True), (200.0, False), (311.0, True))


class _W7Page:
    """A DXF-like page (metres) turned by ``turn[0]`` degrees about ``origin`` and mirrored when ``turn[1]``: outer walls
    as a wall-layer hatch, partitions and look-alikes as plain lines."""

    def __init__(self, turn, origin=(30.0, -12.0)):
        self.ang, self.mirror, self.origin = math.radians(turn[0]), turn[1], origin
        self.strokes, self.texts, self.k = [], [], 0

    def p(self, q):
        x, y = q
        y = -y if self.mirror else y
        c, s = math.cos(self.ang), math.sin(self.ang)
        return (self.origin[0] + x * c - y * s, self.origin[1] + x * s + y * c)

    def add(self, pts, layer, closed=False, fill=None, sid=None):
        from wenart.ingest.generic.model import Stroke
        self.k += 1
        pts = [self.p(q) for q in pts]
        kind = "line" if len(pts) == 2 and not closed else "polyline"
        self.strokes.append(Stroke(id=sid or f"LINE:{self.k}", kind=kind, pts=pts, closed=closed, fill=fill,
                                   layer=layer))

    def hatch(self, rings, layer="DUVAR"):
        self.k += 1
        base = f"HATCH:{self.k}"
        for j, r in enumerate(rings):
            self.add(r, layer, closed=True, fill=(0.2, 0.2, 0.2), sid=f"{base}#{j}")
            self.add(r, layer, closed=True)                        # the drawn outline of the hatch

    def pair(self, a, b, t, layer):
        """Two face lines ``t`` apart along the centre line a-b."""
        (ax, ay), (bx, by) = a, b
        L = math.hypot(bx - ax, by - ay)
        nx, ny = -(by - ay) / L * t / 2, (bx - ax) / L * t / 2
        self.add([(ax + nx, ay + ny), (bx + nx, by + ny)], layer)
        self.add([(ax - nx, ay - ny), (bx - nx, by - ny)], layer)

    def label(self, word, q):
        from wenart.ingest.generic.model import TextRun
        c = self.p(q)
        self.texts.append(TextRun(id=f"TEXT:{len(self.texts)}", text=word, box=(c[0], c[1], c[0] + 0.1 * len(word),
                                                                                c[1] + 0.15), height=0.15))

    def page(self):
        from wenart.ingest.generic.model import GenericPage
        return GenericPage(file="plan.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=1.0,
                           size=(300.0, 300.0), strokes=self.strokes, texts=self.texts, wall_hint_layers=("DUVAR",))


def _w7_shell(sh, W=12.0, H=8.0, to=0.25):
    """The outer walls as one hatched ring (outer faces at 0..W, 0..H)."""
    sh.hatch([[(0, 0), (W, 0), (W, H), (0, H)], [(to, to), (W - to, to), (W - to, H - to), (to, H - to)]])
    return W, H, to


def _w7_candidates(sh):
    from wenart.ingest.generic import thin_walls as TW
    from wenart.ingest.generic import walls as W
    page = sh.page()
    prims = W.wall_primitives(page, 1.0)
    return TW.candidates(page, 1.0, prims)


@pytest.mark.parametrize("turn", W7_TURNS)
@pytest.mark.parametrize("t", (0.05, 0.08, 0.10, 0.12, 0.20, 0.25))
@pytest.mark.parametrize("layer", W7_PART_LAYERS)
def test_w7_a_partition_between_walls_is_a_candidate(turn, t, layer):
    """Probe W7-1 (real17 L-1, generated): a thin double line from wall to wall parting two labelled rooms, on any layer
    whose name does not refuse it, unfilled, is one candidate of its drawn thickness meeting walls at both ends."""
    sh = _W7Page(turn)
    W, H, to = _w7_shell(sh)
    sh.pair((5.0, to), (5.0, H - to), t, layer)
    sh.label("DEPO", (2.5, 4.0))
    sh.label("DEPO", (8.5, 4.0))
    bands, refused = _w7_candidates(sh)
    assert len(bands) == 1, [(b.width, b.length, b.reason) for b in refused]
    b = bands[0]
    assert abs(b.width - t) <= 0.002
    assert b.length >= H - 2 * to - 1e-6
    assert b.ends == {"lo": "axis", "hi": "axis"}


@pytest.mark.parametrize("turn", W7_TURNS)
@pytest.mark.parametrize("gap", (0.0, 0.07, 0.13, 0.19))
def test_w7_a_drafting_gap_at_an_end_is_closed(turn, gap):
    """Probe W7-2 (real17's WC walls stop 7-13 cm short of the outer wall's face): an end up to 20 cm short of a wall
    runs on to it; 25 cm short is a free end."""
    sh = _W7Page(turn)
    W, H, to = _w7_shell(sh)
    sh.pair((5.0, to + gap), (5.0, H - to), 0.10, "DUVAR")
    sh.label("SALON", (2.5, 4.0))
    sh.label("BANYO", (8.5, 4.0))
    bands, refused = _w7_candidates(sh)
    assert len(bands) == 1 and bands[0].length >= H - 2 * to - 1e-6
    sh = _W7Page(turn)
    _w7_shell(sh)
    sh.pair((5.0, to + 0.25), (5.0, H - to), 0.10, "DUVAR")
    sh.label("SALON", (2.5, 4.0))
    sh.label("BANYO", (8.5, 4.0))
    bands, refused = _w7_candidates(sh)
    assert not bands and any(b.reason == "w7_free_end" for b in refused)


@pytest.mark.parametrize("turn", W7_TURNS)
@pytest.mark.parametrize("corner", ("open_square", "outer_lines"))
def test_w7_an_enclosure_of_two_thin_walls_closes_its_corner(turn, corner):
    """Probe W7-3 (real17's WCs): a WC in a corner of the outer walls closed by two thin walls whose corner square
    neither pair draws (each pair stops at the other's face line) or that only the outer lines draw: both walls, the
    corner square filled."""
    sh = _W7Page(turn)
    W, H, to = _w7_shell(sh)
    x0, y1, t = W - to - 1.6, H - to - 1.1, 0.10        # the WC: x0..W-to, y1..H-to
    sh.add([(x0 + t / 2, y1 - t / 2), (W - to, y1 - t / 2)], "DUVAR")      # bottom wall: lower and upper face
    sh.add([(x0 + t / 2, y1 + t / 2), (W - to, y1 + t / 2)], "DUVAR")
    sh.add([(x0 - t / 2, y1 + t / 2), (x0 - t / 2, H - to)], "duvar-kesim")   # left wall: outer and inner face
    sh.add([(x0 + t / 2, y1 + t / 2), (x0 + t / 2, H - to)], "duvar-kesim")
    if corner == "outer_lines":
        sh.add([(x0 - t / 2, y1 - t / 2), (x0 + t / 2, y1 - t / 2)], "DUVAR")
        sh.add([(x0 - t / 2, y1 - t / 2), (x0 - t / 2, y1 + t / 2)], "DUVAR")
    sh.label("WC", (x0 + 0.8, y1 + 0.55))
    sh.label("DEPO", (4.0, 3.0))
    bands, refused = _w7_candidates(sh)
    assert len(bands) == 2, [(b.width, b.length, b.reason) for b in refused]
    from shapely.ops import unary_union
    u = unary_union([b.polygon() for b in bands])
    assert u.buffer(1e-6).contains(Point(sh.p((x0, y1)))), "the corner square is filled"


@pytest.mark.parametrize("turn", W7_TURNS)
@pytest.mark.parametrize("look", ("counter", "sliding_wardrobe", "shelf_along_wall", "railing_layer",
                                  "furniture_layer", "free_end", "hatch_layer", "filled_already", "dimension_layer",
                                  "dashed", "in_a_block", "hatch_boundary"))
def test_w7_look_alikes_are_no_candidates(turn, look):
    """UL610 look-alikes: a counter (0.6 m), a wardrobe's sliding doors (3 cm), a shelf along a wall, a railing or
    furniture layer, a half wall with a free end, a hatch layer's edges, a partition already filled (the answer
    present), dimension lines, a dashed line, lines inside a block: no candidate."""
    sh = _W7Page(turn)
    W, H, to = _w7_shell(sh)
    sh.label("SALON", (2.5, 4.0))
    sh.label("YATAK ODASI", (8.5, 4.0))
    x = 5.0
    if look == "counter":
        sh.pair((x, to), (x, H - to), 0.60, "0")
    elif look == "sliding_wardrobe":
        sh.pair((x, to), (x, H - to), 0.03, "0")
    elif look == "shelf_along_wall":
        sh.pair((2.0, to + 0.15), (4.0, to + 0.15), 0.30, "0")
    elif look == "railing_layer":
        sh.pair((x, to), (x, H - to), 0.06, "KORKULUK")
    elif look == "furniture_layer":
        sh.pair((x, to), (x, H - to), 0.10, "MOBILYA")
    elif look == "free_end":
        sh.pair((x, to), (x, H - to - 1.5), 0.10, "DUVAR")
    elif look == "hatch_layer":
        sh.pair((x, to), (x, H - to), 0.10, "TARAMA")
    elif look == "filled_already":
        sh.pair((x, to), (x, H - to), 0.10, "DUVAR")
        sh.hatch([[(x - 0.05, to), (x + 0.05, to), (x + 0.05, H - to), (x - 0.05, H - to)]])
    elif look == "dimension_layer":
        sh.pair((x, to), (x, H - to), 0.10, "OLCU")
    elif look == "dashed":
        sh.pair((x, to), (x, H - to), 0.10, "DUVAR")
        for st in sh.strokes[-2:]:
            st.linetype = "HIDDEN"
    elif look == "in_a_block":
        sh.pair((x, to), (x, H - to), 0.10, "0")
        for st in sh.strokes[-2:]:
            st.block = "DOLAP_120"
    elif look == "hatch_boundary":                          # a floor's or threshold's hatch outline (real13)
        sh.pair((x, to), (x, H - to), 0.10, "0")
        for k, st in enumerate(sh.strokes[-2:]):
            st.id = f"HATCH:9F3A{k}#0"
    bands, _refused = _w7_candidates(sh)
    assert bands == [], [(b.layer, b.width, b.length) for b in bands]


@pytest.mark.parametrize("turn", W7_TURNS)
@pytest.mark.parametrize("door", ("swing", "none", "small_arc", "far_arc"))
@pytest.mark.parametrize("gap", (0.8, 0.95))
def test_w7_a_partition_ending_at_a_door_is_a_candidate(turn, door, gap, monkeypatch):
    """A partition that stops at a door: wall material across its axis a door's width beyond its end and the door's
    swing drawn in the gap (hinged at the band's end, its radius the gap): a candidate ending at the door; no swing, a
    swing of half the gap or one hinged elsewhere: a free end. (G3's rule alone: round G4's open passage and door of
    two leaves are switched off here; ``tests/test_g4_thin_20261203.py`` holds them.)"""
    from wenart.ingest.generic.model import Stroke
    monkeypatch.setenv("WENART_RULES_OFF", G4_KEYS)
    sh = _W7Page(turn)
    W, H, to = _w7_shell(sh)
    y1 = H - to - gap                               # the band's end; the door gap from y1 to the outer wall's face
    sh.pair((5.0, to), (5.0, y1), 0.10, "DUVAR")
    sh.label("SALON", (2.5, 4.0))
    sh.label("BANYO", (8.5, 4.0))
    if door != "none":
        r = gap if door in ("swing", "far_arc") else gap / 2
        hinge = (5.0, y1) if door != "far_arc" else (5.0 + 1.5, y1)
        pts = [(hinge[0] + r * math.cos(math.radians(a)), hinge[1] + r * math.sin(math.radians(a)))
               for a in range(0, 91, 5)]
        sh.k += 1
        sh.strokes.append(Stroke(id=f"ARC:{sh.k}", kind="curve", pts=[sh.p(q) for q in pts], layer="KAPI",
                                 arc={"center": sh.p(hinge), "radius": r}))
    bands, refused = _w7_candidates(sh)
    if door == "swing":
        assert len(bands) == 1 and sorted(bands[0].ends.values()) == ["axis", "door"], \
            [(b.reason, b.ends) for b in bands + refused]
    else:
        assert not bands and any(b.reason == "w7_free_end" for b in refused)


@pytest.mark.parametrize("turn", W7_TURNS)
@pytest.mark.parametrize("kind", ("dxf", "pdf"))
def test_w7_one_wide_stroke_counts_only_in_a_cad_drawing(turn, kind):
    """One straight stroke as wide as a partition (a CAD polyline's geometric width) between walls parting two labelled
    rooms is a candidate; in a PDF a line's width is a pen's, never a wall."""
    import dataclasses as DC
    from wenart.ingest.generic import thin_walls as TW
    from wenart.ingest.generic import walls as W
    from wenart.ingest.generic.model import Stroke
    sh = _W7Page(turn)
    W_, H, to = _w7_shell(sh)
    sh.k += 1
    sh.strokes.append(Stroke(id=f"LWPOLYLINE:{sh.k}", kind="line", pts=[sh.p((5.0, to)), sh.p((5.0, H - to))],
                             width=0.10, layer="BOLME"))
    sh.label("SALON", (2.5, 4.0))
    sh.label("BANYO", (8.5, 4.0))
    page = sh.page()
    if kind == "pdf":
        page = DC.replace(page, source_kind="pdf", file="plan.pdf")
    bands, _r = TW.candidates(page, 1.0, W.wall_primitives(page, 1.0))
    assert (len(bands) == 1 and bands[0].kind == "line" and abs(bands[0].width - 0.10) <= 0.002) == (kind == "dxf"), \
        [(b.kind, b.width) for b in bands]


@pytest.mark.parametrize("change", ("none", "wall_far", "opening_far", "ring", "wall_near", "door_closed_near",
                                    "door_added_near"))
def test_w7_the_reading_with_partitions_changes_nothing_beyond_them(change):
    """thin_walls.breaks (real13, real18, real19 in the first version: walls re-cut, a door read as a window and the
    outer ring closed by inferred walls far from any partition): the reading with the partitions may differ from the
    one without them only near them; a wall or an opening changed beyond them, or more of the outer ring closed by
    inferred walls, refuses them."""
    from types import SimpleNamespace as NS
    from wenart.ingest.generic import thin_walls as TW
    from wenart.ingest.model import WallItem

    def wall(a, b, t=0.2, rule=None):
        return WallItem(start=a, end=b, thickness=t, box=[], entity="w", evidence={"rule": rule} if rule else {})
    base = [wall((0, 0), (10, 0)), wall((10, 0), (10, 8)), wall((10, 8), (0, 8)), wall((0, 8), (0, 0))]
    band = TW.Band("DUVAR", (0.0, 1.0), (-1.0, 0.0), 0.1, 7.9, -5.05, -4.95, ["x"])        # a partition at x = 5
    ops0 = [NS(kind="window", width=1.2, center=(2.0, 0.0))]
    walls1, ops1 = list(base) + [wall((5, 0.1), (5, 7.9), 0.1)], list(ops0)
    if change == "wall_far":
        walls1[1] = wall((10, 0), (10, 7.5))
    elif change == "opening_far":
        ops1 = [NS(kind="door", width=1.2, center=(2.0, 0.0))]
    elif change == "ring":
        walls1.append(wall((10, 7.5), (10, 8), rule="outline_closure"))
    elif change == "wall_near":
        walls1.append(wall((5.2, 3.0), (5.4, 3.0), 0.1))
    elif change == "door_closed_near":                    # a partition never closes a door read without it (real13)
        ops0 = ops0 + [NS(kind="door", width=0.8, center=(5.3, 6.0))]
    elif change == "door_added_near":                     # ... it may open one in itself (real17's WC doors)
        ops1 = ops1 + [NS(kind="door", width=0.8, center=(5.0, 6.0))]
    got0 = {"bwalls": base, "b_openings": ops0}
    got1 = {"bwalls": walls1, "b_openings": ops1}
    why = TW.breaks([], [], [], None, None, got0, got1, [band])
    assert (why is None) == (change in ("none", "wall_near", "door_added_near")), why


@pytest.mark.parametrize("turn", W7_TURNS)
def test_w7_one_label_parts_nothing(turn, monkeypatch):
    """A page with one room label gives no candidate (a partition parts labelled rooms; G3's rule alone: round G4's
    drafting evidence needs no label)."""
    monkeypatch.setenv("WENART_RULES_OFF", G4_KEYS)
    sh = _W7Page(turn)
    W, H, to = _w7_shell(sh)
    sh.pair((5.0, to), (5.0, H - to), 0.10, "DUVAR")
    sh.label("DEPO", (2.5, 4.0))
    bands, _r = _w7_candidates(sh)
    assert bands == []


def _faces_of_split(sh, xs, H, to, W):
    """The faces of a building split at ``xs`` (page frame), for the judge."""
    out = []
    edges = [to] + list(xs) + [W - to]
    for a, b in zip(edges, edges[1:]):
        out.append(Polygon([sh.p(q) for q in ((a + 0.05, to), (b - 0.05, to), (b - 0.05, H - to), (a + 0.05, H - to))]))
    return out


@pytest.mark.parametrize("turn", W7_TURNS)
@pytest.mark.parametrize("labels", ("both", "one_side", "same_face"))
def test_w7_the_judge_keeps_a_partition_only_between_two_labelled_rooms(turn, labels):
    """thin_walls.judge: kept when its two sides are two faces that each hold a room label; one side unlabelled (a
    closet nobody named) or the same face on both sides (a line inside one room) refuses it."""
    from wenart.ingest.generic import thin_walls as TW
    sh = _W7Page(turn)
    W, H, to = _w7_shell(sh)
    sh.pair((5.0, to), (5.0, H - to), 0.10, "DUVAR")
    sh.label("DEPO", (2.5, 4.0))
    sh.label("DEPO", (8.5, 4.0))
    bands, _r = _w7_candidates(sh)
    assert len(bands) == 1
    faces = _faces_of_split(sh, [] if labels == "same_face" else [5.0], H, to, W)
    anchors = [sh.p((2.5, 4.0))] + ([sh.p((8.5, 4.0))] if labels != "one_side" else [])
    kept, refused = TW.judge(bands, faces, anchors)
    assert (len(kept) == 1) == (labels == "both")


# ================================================================ item 4: copied storeys (typical_copies)
def _copied_building(n, ground_rooms=None, seed=0):
    """A typical floor L0 and its copies L1..L(n-1) (``typical_of``), each with its rooms (names, areas) and pieces; the
    ground floor's rooms ``ground_rooms`` when given (real10: one room fewer)."""
    rnd = random.Random(seed)
    rooms = [("SALON", 24.0), ("MUTFAK", 9.5), ("YATAK ODASI", 13.2), ("BANYO", 4.1), ("HOL", 6.0)]
    levels = [{"id": "L0", "elevation": 0.0}] + [{"id": f"L{k}", "elevation": 3.0 * k, "typical_of": "L0"}
                                                 for k in range(1, n)]
    b = {"levels": levels, "rooms": [], "furniture": [], "decor": []}
    for lv in levels:
        lid = lv["id"]
        mine = ground_rooms if (lid == "L0" and ground_rooms is not None) else rooms
        for j, (name, area) in enumerate(mine):
            b["rooms"].append({"id": f"r_{lid}_{j}", "level_id": lid, "label": name,
                               "area_computed": round(area + rnd.uniform(-0.02, 0.02), 3)})
        b["furniture"] += [
            {"id": f"f_{lid}_001", "level_id": lid, "type": "toilet", "source": "from_documents", "room_id": f"r_{lid}_3"},
            {"id": f"f_{lid}_002", "level_id": lid, "type": "stairs"},
            {"id": f"f_{lid}_003", "level_id": lid, "type": "sofa", "source": "added_by_ai", "room_id": f"r_{lid}_0"}]
        b["decor"].append({"id": f"dec_{lid}_001", "level_id": lid, "host_id": f"f_{lid}_003"})
    return b


@pytest.mark.parametrize("n", (3, 5, 7))
@pytest.mark.parametrize("seed", range(3))
def test_t4_a_ground_floor_with_other_rooms_is_not_the_copies_typical_floor(n, seed):
    """real10: L0 (one room fewer) is no typical floor of L1..: L1 is (the lowest of the floors that agree), L2.. copy
    it, L0 is furnished on its own; the answer computed from the rooms drawn."""
    from wenart.blender import typical_copies as TC
    ground = [("SALON", 24.0), ("MUTFAK", 9.5), ("YATAK ODASI", 13.2), ("HOL", 6.0)]       # no BANYO
    b = _copied_building(n, ground_rooms=ground, seed=seed)
    bases, own = TC.copy_bases(b)
    assert bases == {f"L{k}": "L1" for k in range(2, n)}
    assert set(own) == {"L0"} and "other rooms" in own["L0"]
    recs = TC.furnish_typical_copies(b)
    assert any(r["object"] == "level_L0" and r["value"] == "own" for r in recs)
    assert not any(f.get("typical_copy_of", "").startswith("f_L0") for f in b["furniture"])


@pytest.mark.parametrize("n", (3, 5, 7))
@pytest.mark.parametrize("seed", range(3))
def test_t4_floors_with_the_same_rooms_copy_their_typical_floor(n, seed):
    """The answer already present: every floor has the typical floor's rooms (areas within 2 cm2 of noise): all copy
    L0, as before G3."""
    from wenart.blender import typical_copies as TC
    b = _copied_building(n, seed=seed)
    bases, own = TC.copy_bases(b)
    assert bases == {f"L{k}": "L0" for k in range(1, n)} and own == {}


@pytest.mark.parametrize("n", (3, 5, 7))
def test_t4_the_build_record_names_every_piece_a_copy_left_out(n):
    """real10's pod: conservation C1 listed the copied floors' pieces as lost after the build (222): the building as
    built names each copy's left-out and copied pieces and its stairs (``typical_copies``), so C1 reads a record: no
    critical or major C1 for the copies' furniture, every left-out id named."""
    import copy
    from wenart.audit import conservation as CV
    from wenart.blender import typical_copies as TC
    final = _copied_building(n)
    built = copy.deepcopy(final)
    TC.furnish_typical_copies(built)
    rows = {r["object"]: r for r in built.get("typical_copies") or []}
    assert set(rows) == {f"level_L{k}" for k in range(1, n)}
    for k in range(1, n):
        r = rows[f"level_L{k}"]
        assert f"f_L{k}_002" in r["kept_stairs"]
        gone = {f["id"] for f in final["furniture"] if f["level_id"] == f"L{k}"} - \
            {f["id"] for f in built["furniture"] if f["level_id"] == f"L{k}"}
        assert gone <= set(r["left_out"])
    finds = CV.between("final", final, "build", built)
    bad = [f for f in finds if f["check"] == "C1" and f["severity"] in ("critical", "major")
           and (f.get("evidence") or {}).get("collection") in ("furniture", "decor")]
    assert not bad, bad[:3]



# ================================================================ item 5: W4 own band (staged)
def test_t5_the_own_band_rule_is_staged_and_switchable(monkeypatch):
    """Item 5 (w4_own_band): right on swiss-b6316 L0 (the door keeps its 6.5 cm wall, the 14.5 cm wall its drawn end),
    refused on its L1 and L2 by the early W4 check (the door read on the cross wall moves into the span): staged, off
    unless switched on, for the next round."""
    from wenart.ingest import rule_guards as RG
    monkeypatch.delenv("WENART_RULES_ON", raising=False)
    assert not RG.active("w4_own_band")
    monkeypatch.setenv("WENART_RULES_ON", "w4_own_band")
    assert RG.active("w4_own_band")


# ================================================================ items 2 and 3: enclosures, structure without vision
def _carve_case(turn, piece_type, type_method, faces_drawn, t_face=0.10):
    """A storeroom 8 x 6 m (local frame) with a WC label standing on a drawn 1.6 x 1.1 m outline in its corner (the
    piece); the piece's type and how it was typed; the storey's drawn wall faces around the WC when ``faces_drawn``
    (the inner face on the outline, the outer face ``t_face`` beyond it)."""
    ang, mirror = math.radians(turn[0]), turn[1]

    def P(x, y):
        y = -y if mirror else y
        return (round(10.0 + x * math.cos(ang) - y * math.sin(ang), 6), round(-4.0 + x * math.sin(ang) + y * math.cos(ang), 6))
    room = {"id": "r_L0_depo", "level_id": "L0", "label": "Depo", "room_type": "storage",
            "polygon": [list(P(*q)) for q in ((0, 0), (8, 0), (8, 6), (0, 6))],
            "sub_spaces": [{"anchor": list(P(7.2, 5.45)), "type": "wc", "label": "WC"}]}
    rot = turn[0] % 360.0                 # (a mirror keeps the rectangle's long side along the turned x axis)
    piece = {"id": "f_L0_001", "level_id": "L0", "type": piece_type, "type_method": type_method,
             "footprint": {"center": list(P(7.2, 5.45)), "size": [1.6, 1.1], "rotation_deg": rot}}
    faces = None
    if faces_drawn:
        x0, y0 = 6.4, 4.9
        segs = [((x0, y0), (8.0, y0)), ((x0, y0), (x0, 6.0)),
                ((x0 - t_face, y0 - t_face), (8.0, y0 - t_face)), ((x0 - t_face, y0 - t_face), (x0 - t_face, 6.0))]
        faces = {"L0": [(P(*a), P(*b)) for a, b in segs]}
    return room, piece, faces


@pytest.mark.parametrize("turn", ((0.0, False), (37.0, False), (90.0, True), (215.0, True)))
@pytest.mark.parametrize("how", (("unknown", "none"), ("toilet", "ai_two_pass"), ("bathtub", "ai_two_pass"),
                                 ("toilet", "block_name")))
def test_t3_a_vision_typed_outline_still_carves_its_small_room(turn, how):
    """Item 3 (real17's pod): the WC's drawn outline typed by the vision models (a toilet, a bathtub) still gives the WC
    (structure_type reads it untyped); typed by code (a block name) it is a piece, no room (as before)."""
    from wenart.ingest import twins as TW
    room, piece, faces = _carve_case(turn, *how, faces_drawn=False)
    rooms, walls = [room], []
    TW.carve_sub_spaces(rooms, [piece], walls, faces)
    carved = [r for r in rooms if r["id"] != "r_L0_depo"]
    assert bool(carved) == (how[1] != "block_name"), (how, [r["id"] for r in rooms])


@pytest.mark.parametrize("turn", ((0.0, False), (37.0, False), (90.0, True), (215.0, True)))
@pytest.mark.parametrize("t_face", (0.10, 0.15))
def test_t2_a_carved_enclosure_stands_on_its_drawn_faces(turn, t_face):
    """Item 2: the WC's sides towards the storeroom stand between the drawn wall faces, of their drawn thickness, not
    inferred; with no faces drawn they are inferred (0.10 m, as before)."""
    from wenart.ingest import twins as TW
    for drawn in (True, False):
        room, piece, faces = _carve_case(turn, "unknown", "none", drawn, t_face)
        rooms, walls = [room], []
        TW.carve_sub_spaces(rooms, [piece], walls, faces)
        assert len(rooms) == 2 and walls
        if drawn:                   # its two sides towards the storeroom (a float sliver at the outer corner aside)
            own = [w for w in walls if not w["inferred"]]
            assert len(own) == 2, walls
            assert all(abs(w["thickness"] - t_face) <= 0.005 and w["evidence"][0]["rule"] == "enclosure_wall_faces"
                       for w in own)
        else:
            assert all(w["inferred"] and w["evidence"][0]["method"] == "inferred" for w in walls)


def test_t3_structure_type_reads_only_the_codes_type(monkeypatch):
    from wenart.ingest import twins as TW
    assert TW.structure_type({"type": "toilet", "type_method": "ai_two_pass"}) == "unknown"
    assert TW.structure_type({"type": "toilet", "type_method": "block_name"}) == "toilet"
    assert TW.structure_type({"type": "stair", "type_method": "rule"}) == "stair"
    monkeypatch.setenv("WENART_RULES_OFF", "g3_structure_without_vision")
    assert TW.structure_type({"type": "toilet", "type_method": "ai_two_pass"}) == "toilet"


@pytest.mark.parametrize("deg", (0.0, 37.0, 90.0, 215.0, 271.0))
@pytest.mark.parametrize("where", ("on_line", "on_line_flipped", "crossing", "far", "virtual", "narrow", "threshold",
                                   "beside_far"))
def test_w7_a_band_across_a_read_opening_is_no_partition(deg, where):
    """real18 (first version): the frame, sill or leaf lines of a door between two labelled rooms paired into a thin
    band across the door's gap; joined in, they moved two doors and re-cut two walls of that level. real13: a threshold
    strip on the room side of a 17 cm wall, across its door. A band that holds a door or window the reading read on its
    own line (either swing) or lies within the strip its wall draws across the gap is refused; one an opening only
    crosses, one beyond the strip, one far from it, a virtual separator or a gap under 0.4 m is not."""
    from types import SimpleNamespace as NS
    from wenart.ingest.generic import thin_walls as TW
    from wenart.ingest.model import WallItem
    a = math.radians(deg)
    u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    c = (5.0, 4.0)
    sc, oc = u[0] * c[0] + u[1] * c[1], n[0] * c[0] + n[1] * c[1]
    band = TW.Band("DUVAR", u, n, sc - 0.45, sc + 0.45, oc - 0.03, oc + 0.03, ["x"])

    def at(s, o):
        return (s * u[0] + o * n[0], s * u[1] + o * n[1])
    rot, centre, width, virtual = deg, c, 0.9, False
    if where == "on_line_flipped":
        rot = deg + 180.0
    elif where == "crossing":
        rot = deg + 90.0
    elif where == "far":
        centre = at(sc, oc + 1.0)
    elif where == "virtual":
        virtual = True
    elif where == "narrow":
        width = 0.3
    walls = []
    if where in ("threshold", "beside_far"):                 # the door in a 17 cm wall; the band on its room side
        off = 0.12 if where == "threshold" else 0.30
        band = TW.Band("tar", u, n, sc - 0.42, sc + 0.42, oc + off - 0.05, oc + off + 0.05, ["HATCHLESS"])
        walls = [WallItem(start=at(sc - 2.0, oc), end=at(sc + 2.0, oc), thickness=0.17, box=[], entity="w",
                          evidence={})]
    op = NS(kind="door", width=width, center=centre, rotation_deg=rot, virtual=virtual)
    why = TW.across_opening(band, [op], walls)
    assert (why is not None) == (where in ("on_line", "on_line_flipped", "threshold")), why


def _turned_blocks(deg: float, mirror: bool, xs=(0.0, 30.0, 77.0, 107.0), w=14.0, h=30.0):
    """Equal blocks along x (``xs`` their left sides), each with one room ring, turned by ``deg`` (mirrored first)
    about the origin; returns the parts and a function that maps a point the same way."""
    from shapely import affinity
    parts = [box(x, 0, x + w, h).difference(box(x + 0.25, 0.25, x + w - 0.25, h - 0.25)) for x in xs]

    def move(g):
        if mirror:
            g = affinity.scale(g, xfact=-1.0, yfact=1.0, origin=(0, 0))
        return affinity.rotate(g, deg, origin=(0, 0))
    return [move(p) for p in parts], (lambda q: tuple(move(Point(q)).coords[0]))


@pytest.mark.parametrize("deg", (0.0, 37.0, 90.0, 180.0, 270.0))
@pytest.mark.parametrize("mirror", (False, True))
@pytest.mark.parametrize("order", ((0, 1, 2, 3), (3, 2, 1, 0), (2, 0, 3, 1)))
@pytest.mark.parametrize("case", ("title_under_one", "title_between_two", "no_title", "switched_off"))
def test_t0_the_level_title_keeps_its_own_drawing_at_the_top(deg, mirror, order, case, monkeypatch):
    """real16 (its L0 page held the two normal-floor blocks beside its two ground-floor blocks, four equal blocks; the
    middle key took a normal-floor block) and synthetic-14 (a plan titled only by its elevation under the titled ground
    floor; the room names key took the upper floor): of tied parts those nearest the level's own title stay at the top.
    Title 1 m under block 3: block 3 heads; centred under blocks 2 and 3: the labels decide between them (block 3, its
    37 labels against 36); no title or the switch off: the keys after it (blocks 1 and 3 hold 37 labels, block 1 lies
    nearer the middle of the row). Every order, turned and mirrored."""
    from wenart.ingest import rooms as R
    if case == "switched_off":
        monkeypatch.setenv("WENART_RULES_OFF", "g3_tie_title")
    parts, move = _turned_blocks(deg, mirror)
    labs = {0: list(range(36)), 1: list(range(37)), 2: list(range(36)), 3: list(range(37))}
    title = None
    if case in ("title_under_one", "switched_off"):
        title = move((114.0, -1.0))
    elif case == "title_between_two":
        title = move((99.0, -1.5))
    ordered = [parts[k] for k in order]
    info: dict = {}
    out = R.tied_parts_order(ordered, lambda p: labs[next(k for k, q in enumerate(parts) if q is p)],
                             names_of=lambda idx: ["ODA"] * len(idx), info=info, title=title)
    head = next(k for k, q in enumerate(parts) if q is out[0])
    if case == "title_under_one":
        assert head == 3 and info["decided_by"] == "the level's title", (head, info)
    elif case == "title_between_two":
        assert head == 3 and info["decided_by"] == "room labels", (head, info)
    else:
        # G3 fix round (F4): past the evidence keys the choice by geometry alone is undecided (margin 0)
        assert head == 1 and info["decided_by"] is None and info["chosen_by"] == "the middle of the tied parts" \
            and info["margin"] == 0, (head, info)


def test_t0_the_level_title_reaches_the_rooms_from_the_region_record():
    """The sheets region's title box becomes the record's ``region_title_box`` and the extraction's
    ``level_title_at`` (its centre, page units), which the rooms read in the building frame."""
    from wenart.ingest import classify as C
    import inspect
    src = inspect.getsource(C)
    assert "region_title_box" in src
    from wenart.ingest import pipeline as PL
    assert "level_title_at" in inspect.getsource(PL._generic_rooms)


@pytest.mark.parametrize("regions", ("one_titled", "two_titled", "untitled"))
def test_t0_a_single_plan_page_takes_the_title_of_its_one_plan_read(regions):
    """synthetic-14 (one page read whole: the titled ground floor and a plan titled only by its elevation): the title of
    the page's one plan read is the level's title; two titled plans read, or none titled, give none (no guess)."""
    from wenart.ingest import classify as C
    rec = C.PageRecord(file="plan.dxf", page=1, format="dxf", kind="vector")
    regs = [{"id": "r1", "file": "plan.dxf", "page": 1, "use": "read",
             "title": {"text": "ZEMIN KAT PLANI", "box": [1360.0, 2450.0, 1840.0, 2500.0]}},
            {"id": "r2", "file": "plan.dxf", "page": 1, "use": "ignored",
             "title": {"text": "+3.00 KOTU KAT PLANI", "box": [1280.0, 850.0, 1920.0, 900.0]}}]
    if regions == "two_titled":
        regs[1]["use"] = "read"
    elif regions == "untitled":
        regs[0]["title"] = None
    C.single_plan_units([rec], {"multi_region": False, "regions": regs, "documents": []})
    want = [1360.0, 2450.0, 1840.0, 2500.0] if regions == "one_titled" else None
    assert rec.region_title_box == want
