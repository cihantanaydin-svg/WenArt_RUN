"""Generality round G2 (1 Dec 2026): generated-variation tests for every rule the round adds or changes (the user's rule
of 30 Nov, lesson UL600; the G1 review's lesson UL610: every family holds look-alikes and inputs where the right answer
is already present, and its expected outcome is computed from the generator, never from the code under test). Each
family is seeded and parametric: positions, angles, thicknesses, gaps, layouts and words vary. Pure, CPU only."""
from __future__ import annotations

import math
import random
from types import SimpleNamespace

import pytest

N = 60


def _rot(p, ang, origin=(0.0, 0.0)):
    c, s = math.cos(ang), math.sin(ang)
    return (round(origin[0] + p[0] * c - p[1] * s, 6), round(origin[1] + p[0] * s + p[1] * c, 6))


# ================================================================ G2-0: twin flats, cores and the stacked main part
FLAT_WORDS = ["SALON", "MUTFAK", "YATAK ODASI", "BANYO", "HOL", "ODA"]


class _Sheet:
    """Walls and room labels of a level in building metres, drawn in a local frame turned by ``ang`` about ``origin``."""

    def __init__(self, ang, origin):
        self.ang, self.origin = ang, origin
        self.walls, self.labels, self.points, self.stairs = [], [], [], []

    def p(self, q):
        return _rot(q, self.ang, self.origin)

    def wall(self, a, b, t):
        from wenart.ingest.model import WallItem
        self.walls.append(WallItem(start=self.p(a), end=self.p(b), thickness=t, box=[],
                                   entity=f"LINE:{len(self.walls)}", evidence={}))

    def label(self, text, q):
        from wenart.ingest.model import TextItem
        p = self.p(q)
        self.labels.append(TextItem(text=text, start=p, box=[p[0], p[1], p[0] + 1, p[1] + 0.2], rotation_deg=0.0,
                                    entity=f"TEXT:{len(self.labels)}", height=0.15, role="room_label"))
        self.points.append(p)
        return p

    def stair(self, q, run=2.8, risers=None):
        """A storey's stair at ``q`` (G2 re-review: a core by its flight's run along its walking direction, here y,
        or by its risers), or outside steps when ``run`` is short and ``risers`` few."""
        flight = {"start": self.p((q[0], q[1] - run / 2)), "end": self.p((q[0], q[1] + run / 2)), "width": 1.1,
                  "lines": risers or max(2, int(run / 0.28))}
        self.stairs.append(SimpleNamespace(center=self.p(q), type="stair", size=(1.1, run),
                                           details={"stair": {"flights": [flight]}}))

    def flat(self, x0, y0, ws, hs, tk_out, tp, words=FLAT_WORDS):
        """A flat of rooms (columns ``ws`` left to right, rows ``hs``) whose outer wall centre lines start at (x0, y0);
        returns its room label points."""
        W, H = sum(ws), sum(hs)
        for a, b in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
            self.wall((x0 + a[0], y0 + a[1]), (x0 + b[0], y0 + b[1]), tk_out)
        xs = [sum(ws[:i]) for i in range(len(ws) + 1)]
        ys = [sum(hs[:j]) for j in range(len(hs) + 1)]
        for x in xs[1:-1]:
            self.wall((x0 + x, y0), (x0 + x, y0 + H), tp)
        for y in ys[1:-1]:
            self.wall((x0, y0 + y), (x0 + W, y0 + y), tp)
        out, k = [], 0
        for i in range(len(ws)):
            for j in range(len(hs)):
                out.append(self.label(words[k % len(words)], (x0 + (xs[i] + xs[i + 1]) / 2,
                                                              y0 + (ys[j] + ys[j + 1]) / 2)))
                k += 1
        return out


TWIN_KINDS = ("mirror", "turned", "copy", "symmetric")
CORE_KINDS = (None, "stair", "MERDİVEN", "KAT HOLÜ", "IŞIKLIK", "ASANSÖR", "BAHÇE", "GİRİŞ", "GALERİ")
NO_CORE = (None, "BAHÇE", "GİRİŞ", "GALERİ")   # no core: a garden, an entrance (the way to one door), a void


def _twin_case(seed):
    """A flat and its repeat beside it across a gap of 0.1-13 m (outer face to outer face): mirrored, turned half a
    turn, a plain copy shifted beside it, or a flat symmetric in itself; with nothing between, a stair drawn between, a
    stair, floor hall, light well or lift label between, or a garden, entrance or void label (no core: G2 review).
    Turned and moved; wall thickness noise. The expected answer from the generator: a twin flat (built) when the gap is a
    party wall's joint (<= 0.30 m), a common core lies between (gap <= 12 m; every repeat here lands on the flat face by
    face), or the repeat is a mirror or a half turn of an asymmetric flat within the wing distance (max(1 m, 0.3 x the
    flat's shorter outline side)); otherwise not built and listed."""
    rnd = random.Random(9100 + seed)
    kind = TWIN_KINDS[seed % len(TWIN_KINDS)]
    core = CORE_KINDS[(seed // len(TWIN_KINDS)) % len(CORE_KINDS)]
    gap = rnd.choice((0.1, 0.2, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.5, 7.5, 9.0, 11.5, 13.0))
    sh = _Sheet(math.radians(rnd.uniform(0, 360)), (rnd.uniform(-60, 60), rnd.uniform(-60, 60)))
    tk = round(rnd.uniform(0.18, 0.32), 3)
    tp = round(rnd.uniform(0.08, 0.14), 3)
    if kind == "symmetric":
        a = round(rnd.uniform(3.0, 4.5), 2)
        ws = [a, round(rnd.uniform(2.6, 3.4), 2), a]
    else:                                                # each column 1.5 times its left neighbour: no mirror of itself
        base = round(rnd.uniform(2.8, 3.2), 2)
        ws = [base, round(base * rnd.uniform(1.5, 1.7), 2)]
        if rnd.random() < 0.5:
            ws.append(round(ws[1] * rnd.uniform(1.3, 1.4), 2))
    hs = [round(rnd.uniform(3.2, 4.0), 2), round(rnd.uniform(4.4, 5.4), 2)]
    W, H = sum(ws), sum(hs)
    main = sh.flat(0.0, 0.0, ws, hs, tk + rnd.uniform(-0.004, 0.004), tp)
    x1 = W + tk + gap                                     # the repeat's outer wall centre line
    if kind == "mirror":
        twin = sh.flat(x1, 0.0, list(reversed(ws)), hs, tk, tp, words=_mirrored_words(len(ws), len(hs)))
    elif kind == "turned":
        twin = sh.flat(x1, 0.0, list(reversed(ws)), list(reversed(hs)), tk, tp,
                       words=_turned_words(len(ws), len(hs)))
    else:
        twin = sh.flat(x1, 0.0, ws, hs, tk, tp)
    mid = W + tk / 2 + gap / 2
    if core == "stair":
        sh.stair((mid, H / 2))
    elif core is not None:
        sh.label(core, (mid, H / 2))
    is_core = core not in NO_CORE and gap <= 12.0         # a twin matched face by face across a common core
    reach = max(1.0, 0.3 * (min(W, H) + tk))
    asym = kind in ("mirror", "turned")
    expect = gap <= 0.30 or is_core or (asym and gap <= reach)
    return sh, main, twin, expect, dict(kind=kind, core=core, gap=gap, reach=reach)


def _mirrored_words(nc, nr):
    """The room words of a flat mirrored left to right (column i of the main flat is column nc - 1 - i)."""
    grid = [[FLAT_WORDS[(i * nr + j) % len(FLAT_WORDS)] for j in range(nr)] for i in range(nc)]
    return [grid[nc - 1 - i][j] for i in range(nc) for j in range(nr)]


def _turned_words(nc, nr):
    grid = [[FLAT_WORDS[(i * nr + j) % len(FLAT_WORDS)] for j in range(nr)] for i in range(nc)]
    return [grid[nc - 1 - i][nr - 1 - j] for i in range(nc) for j in range(nr)]


def _built(res, points):
    from shapely.geometry import Point, Polygon
    polys = [Polygon(r["polygon"]) for r in res.rooms]
    return [p for p in points if sum(1 for poly in polys if poly.contains(Point(p))) == 1]


@pytest.mark.parametrize("seed", range(4 * len(CORE_KINDS) * 3))
def test_g2_0_a_twin_flat_beside_the_main_part_is_built(seed):
    """G2-0 (a): a repeat of the main flat next to it (a party wall's joint, a core between, or a mirror within the wing
    distance) is a twin flat of the same floor and is built; a plain copy shifted beside it, a symmetric flat with
    nothing between and a repeat farther away are listed for the architect, never built; a garden label is no core."""
    from wenart.ingest import rooms as R

    sh, main, twin, expect, info = _twin_case(seed)
    res = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs)
    b_main, b_twin = _built(res, main), _built(res, twin)
    if len(b_main) != len(main):                       # the two parts are equal: either may be the main one
        b_main, b_twin, main, twin = b_twin, b_main, twin, main
    assert len(b_main) == len(main), info
    rules = [d["rule"] for d in res.part_decisions]
    assert rules[0] == "r1_main_largest", rules
    if expect:
        assert len(b_twin) == len(twin), (info, res.warnings)
        assert not res.unbuilt_parts and "r1_twin_flat" in rules, (info, rules)
        assert any("a twin flat of the same floor" in w for w in res.warnings)
    else:
        assert b_twin == [], (info, res.warnings)
        assert len(res.unbuilt_parts) == 1 and res.unbuilt_parts[0]["question"], info
        assert rules[-1] in ("r1_copy_beside", "r1_far_repeat"), (info, rules)
    assert len(res.part_decisions) == 2
    for d in res.part_decisions:                         # every decision is a full decision-log record
        assert d["kind"] == "wall_part" and d["rule_confidence"] > 0 and d["place"] and d["decided_by"] == "rule"


@pytest.mark.parametrize("seed", range(N))
def test_g2_0_the_answer_already_present_changes_nothing(seed):
    """G2-0, UL610: the same twin flats joined by their drawn party wall (one wall part): every room is built and no
    part decision is made; a single flat with a stair drawn beside it likewise."""
    from wenart.ingest import rooms as R

    rnd = random.Random(9300 + seed)
    sh = _Sheet(math.radians(rnd.uniform(0, 360)), (rnd.uniform(-60, 60), rnd.uniform(-60, 60)))
    tk = round(rnd.uniform(0.18, 0.32), 3)
    tp = round(rnd.uniform(0.08, 0.14), 3)
    ws = [3.0, round(rnd.uniform(4.4, 5.2), 2)]
    hs = [3.6, round(rnd.uniform(4.4, 5.4), 2)]
    W = sum(ws)
    a = sh.flat(0.0, 0.0, ws, hs, tk, tp)
    b = sh.flat(W, 0.0, list(reversed(ws)), hs, tk, tp, words=_mirrored_words(2, 2)) if seed % 2 else []
    if not b:
        sh.stair((W + 1.5, 2.0))
    res = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs)
    assert len(_built(res, a + b)) == len(a + b)
    assert res.part_decisions == [] and res.unbuilt_parts == []
    assert not any("rule R1" in w for w in res.warnings)


def _blocks_case(seed):
    """Four equal blocks (a site of repeated buildings) 6-14 m apart on one level, and the other levels' footprint over
    one of them (or over two equally, or over none): the expected main block from the generator."""
    rnd = random.Random(9500 + seed)
    sh = _Sheet(math.radians(rnd.uniform(0, 360)), (rnd.uniform(-60, 60), rnd.uniform(-60, 60)))
    tk = round(rnd.uniform(0.18, 0.32), 3)
    tp = round(rnd.uniform(0.08, 0.14), 3)
    ws = [3.0, round(rnd.uniform(4.4, 5.2), 2), 3.6]
    hs = [3.6, round(rnd.uniform(4.4, 5.4), 2)]
    W, H = sum(ws), sum(hs)
    step = W + tk + rnd.uniform(6.0, 14.0)
    blocks = [sh.flat(k * step, 0.0, ws, hs, tk, tp) for k in range(4)]
    mode = ("one", "one", "two", "none", "small", "large")[seed % 6]
    target = rnd.randrange(4)
    from shapely.geometry import Polygon

    def foot(k, dx=0.0, dy=0.0, sx=1.0):
        x0, y0 = k * step - tk / 2 + dx, -tk / 2 + dy
        pts = [(x0, y0), (x0 + (W + tk) * sx, y0), (x0 + (W + tk) * sx, y0 + H + tk), (x0, y0 + H + tk)]
        return Polygon([sh.p(q) for q in pts])

    if mode == "one":                                    # the upper levels over one block (a smaller or larger floor)
        stack = [foot(target, rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), rnd.uniform(0.8, 1.1))]
        expect = target
    elif mode == "two":                                  # over two blocks alike: no clear stack, the largest part
        stack = [foot(target), foot((target + 1) % 4)]
        expect = None
    elif mode == "small":                                # over a small annex (under half a block), not a block
        sh.flat(-step, 0.0, [3.0], [3.0], tk, tp, words=["DEPO"])
        stack = [Polygon([sh.p(q) for q in ((-step - tk / 2, -tk / 2), (-step + 3.0 + tk / 2, -tk / 2),
                                             (-step + 3.0 + tk / 2, 3.0 + tk / 2), (-step - tk / 2, 3.0 + tk / 2))])]
        expect = "small"
    elif mode == "large":                                # over an annex of over half a block's area
        aw, ah = round(W * rnd.uniform(0.75, 0.9), 2), round(H * rnd.uniform(0.75, 0.9), 2)
        sh.flat(-step, 0.0, [aw / 2, aw / 2], [ah], tk, tp, words=["GARAJ", "ATOLYE"])
        stack = [Polygon([sh.p(q) for q in ((-step - tk / 2, -tk / 2), (-step + aw + tk / 2, -tk / 2),
                                             (-step + aw + tk / 2, ah + tk / 2), (-step - tk / 2, ah + tk / 2))])]
        expect = "annex"
    else:
        stack = None
        expect = None
    return sh, blocks, stack, expect, dict(mode=mode, target=target)


@pytest.mark.parametrize("seed", range(N))
def test_g2_0_the_main_part_is_the_one_the_other_levels_stack_on(seed):
    """G2-0 (b): of four equal blocks the main part is the one the other levels' footprint lies on (the levels
    registered to each other); with no clear stack (two blocks alike, or no other level) the largest part stays the
    main one; an annex of over half a block's area the levels stack on becomes the main part, a smaller one does not (G2
    review, probe G0-5: a studio over a detached garage): the largest stays the main part and the architect is asked
    about the annex, the question saying the levels stack on it. G2 re-review (probe G0-11): a stack decision never
    drops the largest part: with the annex main, the largest block is built beside it. The far repeats are never
    built."""
    from wenart.ingest import rooms as R

    sh, blocks, stack, expect, info = _blocks_case(seed)
    res = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs, stack=stack)
    built = [k for k, b in enumerate(blocks) if len(_built(res, b)) == len(b)]
    first = res.part_decisions[0]
    if expect is None:
        assert first["rule"] == "r1_main_largest" and len(built) == 1, (info, built)
    elif expect == "small":
        assert first["rule"] == "r1_main_largest" and len(built) == 1, (info, built)
        asked = [u for u in res.unbuilt_parts if "the other levels stack on it" in u["why"]]
        assert len(asked) == 1 and "the other levels stack on it" in asked[0]["question"], res.unbuilt_parts
        assert any("the architect is asked about part" in w for w in res.warnings)
    elif expect == "annex":
        assert first["rule"] == "r1_main_stacked" and len(built) == 1, (info, built)
        assert [d["rule"] for d in res.part_decisions].count("r1_largest_kept") == 1
    else:
        assert first["rule"] == "r1_main_stacked" and built == [expect], (info, built, res.warnings)
    assert all(d["rule"] in ("r1_far_repeat", "r1_far", "r1_main_largest", "r1_main_stacked", "r1_largest_kept")
               for d in res.part_decisions), [d["rule"] for d in res.part_decisions]
    kept = [d["rule"] for d in res.part_decisions].count("r1_largest_kept")
    assert len(res.unbuilt_parts) == len(res.part_decisions) - 1 - kept


def test_g2_0_level_footprints_only_for_registered_levels():
    """G2-0 (b): only levels in the registered building frame give footprints (a level in its own frame cannot be laid
    on the others: real16's levels), and a level without footprints gets no stack."""
    from wenart.ingest import pipeline as P

    sh = _Sheet(0.0, (0.0, 0.0))
    sh.flat(0.0, 0.0, [3.0, 4.0], [3.5, 4.5], 0.25, 0.1)

    def work(registered):
        ex = SimpleNamespace(source_kind="dxf", walls=list(sh.walls), report={"frame_registered": registered})
        return SimpleNamespace(rank=0, extraction=ex)

    build = SimpleNamespace(level_footprints={})
    P._level_footprints(build, {"L0": [work(True)], "L1": [work(False)], "L2": [work(True)]})
    assert sorted(build.level_footprints) == ["L0", "L2"]
    assert all(len(v) == 1 and v[0].area > 50 for v in build.level_footprints.values())


# ================================================================ G2-1: the bench scorer's empty-kind weight
def _kind_stats(rnd, truth_zero=("openings",)):
    from wenart.reading_check import score as SC
    out = {}
    for kind in SC.WEIGHTS:
        if kind in truth_zero:
            continue
        nt = rnd.randint(1, 80) if kind != "stairs" else rnd.randint(0, 2)
        nm = rnd.randint(0, nt)
        nr = nm + rnd.randint(0, 10) if nt else 0         # a kind with no truth and no read stays out
        out[kind] = SC._stats(nt, nr, nm)
    return out


@pytest.mark.parametrize("seed", range(N))
def test_g2_1_an_empty_kind_costs_in_proportion_to_its_false_reads(seed):
    """G2-1: a kind the truth holds none of (the bench's doorless openings) costs nothing when nothing of it is read
    (the answer already present: the old total), never raises the total, falls with every further false read about as
    much as a false read among N truth elements, and approaches the old full penalty (weight w, F1 0) with many."""
    from wenart.datasets import bench as BE
    from wenart.reading_check import score as SC

    rnd = random.Random(9700 + seed)
    stats = _kind_stats(rnd)
    n = rnd.randint(20, 600)
    base = BE.bench_total(dict(stats), n)
    assert base == SC.total(stats)                       # no kind without truth read: the old total exactly
    prev = base
    for r in (1, 2, 5, 20, 200, 10 ** 6):
        st = dict(stats, openings=SC._stats(0, r, 0))
        t = BE.bench_total(st, n)
        assert t <= prev + 1e-9                           # monotone: never raises the total
        prev = t
        assert st["openings"]["empty_kind"] == {"false_reads": r, "truth_elements": n,
                                                "weight_share": round(r / (r + 2.0 * n), 4)}
        assert st["openings"]["f1"] == 0.0                # the kind's own numbers stay as they are
    old = SC.total(dict(stats, openings=SC._stats(0, 10 ** 6, 0)))
    assert abs(prev - old) < 0.011                        # many false reads: the old full penalty
    one = BE.bench_total(dict(stats, openings=SC._stats(0, 1, 0)), n)
    den = sum(w for k, w in SC.WEIGHTS.items() if k in stats and stats[k]["truth"])
    # one false read costs at most the total times w / (2N) / den (the per-element bound), far below the old cliff
    assert base - one <= base * SC.WEIGHTS["openings"] / (2.0 * n) / den + 0.011
    if base > 0:
        assert base - one < base - SC.total(dict(stats, openings=SC._stats(0, 1, 0)))


def test_g2_1_truth_elements_counts_every_element_kind_once():
    """G2-1: N counts the positives of every element kind on every truth level (absent entries left out)."""
    from wenart.datasets import bench as BE
    truth = {"levels": [{"id": "L0"}, {"id": "L1"}],
             "per_level": {"L0": {"walls": [{}] * 5, "doors": [{}] * 2, "rooms": [{}, {"absent": True}]},
                           "L1": {"windows": [{}] * 3, "openings": []}, "L9": {"walls": [{}] * 100}}}
    assert BE.truth_elements(truth) == 5 + 2 + 1 + 3


# ================================================================ G2-2: walls made mostly of openings (W4)
_SID = {"n": 0}


def _st(pts, layer, closed=False, kind=None, block=None, arc=None):
    from wenart.ingest.generic.model import Stroke
    _SID["n"] += 1
    pts = [tuple(map(float, p)) for p in pts]
    kind = kind or ("line" if len(pts) == 2 and not closed else "polyline")
    return Stroke(id=f"g2s:{_SID['n']}", kind=kind, pts=pts, closed=closed, layer=layer, block=block, arc=arc)


def _wall(a, b, t, k):
    from wenart import building as B
    from wenart.ingest.model import WallItem
    return WallItem(start=tuple(a), end=tuple(b), thickness=t, box=[], entity=f"W:{k}",
                    evidence=B.evidence("plan.dxf", "vector", 0.95, page=1, entity=f"W:{k}"))


class _Plan:
    """Walls and strokes in a local frame (x along the stretch, y across), turned by ``ang`` about ``o`` (and mirrored
    across the x axis when ``mirror``) into page metres."""

    def __init__(self, rnd):
        self.ang = math.radians(rnd.choice((0.0, 0.0, 90.0, rnd.uniform(0, 360))))
        self.o = (rnd.uniform(-30, 30), rnd.uniform(-30, 30))
        self.mirror = rnd.random() < 0.3
        self.walls, self.strokes, self.wall_strokes = [], [], []

    def p(self, q):
        q = (q[0], -q[1]) if self.mirror else q
        return _rot(q, self.ang, self.o)

    def wall(self, a, b, t):
        self.walls.append(_wall(self.p(a), self.p(b), t, len(self.walls)))

    def line(self, a, b, layer, block=None):
        self.strokes.append(_st([self.p(a), self.p(b)], layer, block=block))
        return self.strokes[-1]

    def box(self, x0, y0, x1, y1, layer, material=False):
        st = _st([self.p(q) for q in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], layer, closed=True)
        (self.wall_strokes if material else self.strokes).append(st)
        return st

    def door(self, hinge, closed_end, layer, block=None, side=1.0):
        """A swing hinged at ``hinge`` whose closed leaf lies along x to ``closed_end`` (local), opened 90 degrees to
        ``side`` (+y or -y), with its leaf line from the hinge to the arc's open end."""
        r = abs(closed_end[0] - hinge[0])
        sgn = 1.0 if closed_end[0] > hinge[0] else -1.0
        pts = []
        for i in range(25):
            a = math.radians(90.0 * i / 24)
            pts.append((hinge[0] + sgn * r * math.cos(a), hinge[1] + side * r * math.sin(a)))
        self.strokes.append(_st([self.p(q) for q in pts], layer, kind="curve", block=block,
                                arc={"center": self.p(hinge), "radius": r}))
        tip = (hinge[0], hinge[1] + side * r)
        self.line(hinge, tip, layer, block=block)

    def window(self, x0, x1, c, t, n, layer):
        """``n`` lines across the band (its two faces and glass between), or two glass lines inset (n = 2)."""
        ys = [c - t / 4, c + t / 4] if n == 2 else [c - t / 2 + t * k / (n - 1) for k in range(n)]
        for y in ys:
            self.line((x0, y), (x1, y), layer)


W4_JAMBS = ("walls", "piers", "columns", "mixed")
W4_SYMBOLS = ("door", "window", "door+window", "window+window")
DOOR_LAYERS = ("KAPI", "kapi", "A-DOOR", "DOORS", "0-KAPILAR")
WINDOW_LAYERS = ("PENCERE", "DOGRAMA", "A-GLAZ", "WINDOW", "pencere-dograma")
WALL_LAYERS = ("DUVAR", "A-WALL", "duvar-kesim")
COLUMN_LAYERS = ("KOLON", "S-COLS", "BETONARME")


def _w4_case(seed):
    """A room whose top side (y = H, local frame) is a stretch made of openings between two pieces of material: the
    side walls (the stretch ends at their faces), pier blocks or columns drawn as closed outlines (no wall piece), or
    one of each; holding a door, a window, a door and a window with a pier between, or two windows with a pier between.
    Real proportions; thickness noise; turned, moved and mirrored; layer names vary. The expected answer from the
    generator: one wall on the stretch's axis (its band the windows' lines, or the jambs' thickness) covering every
    opening, each opening read once on it; a lone door between two side walls (no jamb shows its band): no stubs."""
    rnd = random.Random(9900 + seed)
    pl = _Plan(rnd)
    jambs = W4_JAMBS[seed % 4]
    sym = W4_SYMBOLS[(seed // 4) % 4]
    t = round(rnd.uniform(0.12, 0.32), 3)
    H = round(rnd.uniform(3.0, 4.5), 2)
    widths = {"door": [round(rnd.uniform(0.7, 1.0), 2)], "window": [round(rnd.uniform(0.8, 2.4), 2)],
              "door+window": [round(rnd.uniform(0.8, 1.0), 2), round(rnd.uniform(1.0, 2.0), 2)],
              "window+window": [round(rnd.uniform(0.9, 1.6), 2), round(rnd.uniform(0.9, 1.6), 2)]}[sym]
    pier = round(rnd.uniform(0.25, 0.6), 2)
    span = sum(widths) + pier * (len(widths) - 1)
    wl, dl, cl = rnd.choice(WALL_LAYERS), rnd.choice(DOOR_LAYERS), rnd.choice(COLUMN_LAYERS)
    x0 = 0.0
    x1 = x0 + span
    tw = round(rnd.uniform(0.15, 0.3), 3)                # the side walls and the bottom wall
    left_kind = {"walls": "wall", "piers": "pier", "columns": "column", "mixed": "wall"}[jambs]
    right_kind = {"walls": "wall", "piers": "pier", "columns": "column", "mixed": "pier"}[jambs]
    exp_t = t
    for side, kind in (("left", left_kind), ("right", right_kind)):
        sx = x0 if side == "left" else x1
        out = -1.0 if side == "left" else 1.0
        if kind == "wall":                               # a side wall whose inner face is the stretch's end
            cx = sx + out * tw / 2
            pl.wall((cx, 0.0), (cx, H + t / 2), tw)
        else:
            d = round(rnd.uniform(0.25, 0.45), 2)
            lo_, hi_ = sorted((sx, sx + out * d))
            pl.box(lo_, H - t / 2, hi_, H + t / 2, cl if kind == "column" else wl, material=(kind == "pier"))
            cx = sx + out * (d + tw / 2)
            pl.wall((cx, 0.0), (cx, H + t / 2), tw)       # the wall beyond the pier, along the side
            pl.wall((sx + out * d, H), (sx + out * (d + 1.0), H), t)   # the facade going on past the pier
    pl.wall((x0 - tw, 0.0), (x1 + tw, 0.0), tw)
    if left_kind != "wall" or right_kind != "wall":
        exp_t = t
    elif sym == "door":
        exp_t = None                                     # a door between two walls: the default thickness
    opens = []
    x = x0
    for k, w in enumerate(widths):
        kind = sym.split("+")[k] if "+" in sym else sym
        if kind == "door":
            side = rnd.choice((1.0, -1.0))
            hinge = (x, H) if rnd.random() < 0.5 else (x + w, H)
            other = (x + w, H) if hinge[0] == x else (x, H)
            pl.door(hinge, other, dl, block=rnd.choice((None, "KAPI90", "DOOR_SINGLE")), side=side)
        else:                                            # two glass lines inset need a jamb that shows the band
            walls_both = left_kind == "wall" and right_kind == "wall" and len(widths) == 1
            pl.window(x, x + w, H, t, rnd.choice((3, 4) if walls_both else (2, 3, 4)), rnd.choice(WINDOW_LAYERS))
        opens.append((kind, x + w / 2, w))
        x += w
        if k < len(widths) - 1:
            pl.box(x, H - t / 2, x + pier, H + t / 2, cl if rnd.random() < 0.5 else wl,
                   material=rnd.random() < 0.5)
            x += pier
    if sym in ("door", "door+window") and left_kind == "wall" and right_kind == "wall" and len(widths) == 1:
        exp_t = None
    return pl, (x0, x1, H), opens, exp_t, dict(jambs=jambs, sym=sym, t=t, widths=widths)


def _on_axis(pl, w, H, x0, x1, tol=0.03):
    """The wall's extent along the local stretch axis when it lies on it (both ends within ``tol`` of y = H)."""
    inv = []
    for q in (w.start, w.end):
        d = (q[0] - pl.o[0], q[1] - pl.o[1])
        c, s = math.cos(-pl.ang), math.sin(-pl.ang)
        loc = (d[0] * c - d[1] * s, d[0] * s + d[1] * c)
        loc = (loc[0], -loc[1]) if pl.mirror else loc
        inv.append(loc)
    if all(abs(p[1] - H) <= tol for p in inv):
        return sorted(p[0] for p in inv)
    return None


@pytest.mark.parametrize("seed", range(64))
def test_g2_2_a_wall_made_of_openings_is_built_between_its_jambs(seed):
    """G2-2 (W4): a door, a window, a door and a window, or two windows between material at both ends (side walls,
    pier blocks or columns drawn as outlines) with no wall piece on the stretch's axis: one wall on the axis covering
    every opening, each opening read on it once; the stubs carry their rule and reason."""
    from wenart.ingest.generic import openings as O

    pl, (x0, x1, H), opens, exp_t, info = _w4_case(seed)
    walls, openings, log, owned = O.gaps_and_openings(pl.walls, pl.strokes, "plan.dxf", 1,
                                                      wall_strokes=pl.wall_strokes)
    if exp_t is None:                                    # a door between two walls running on: no jamb shows its band
        made = [e for e in log if e.get("kind") == "opening_wall" and e.get("made")]
        assert made == [] and any("no jamb shows the wall's band" in e["note"] for e in log
                                  if e.get("kind") == "opening_wall"), info
        return
    on = [(w, _on_axis(pl, w, H, x0, x1)) for w in walls]
    on = [(w, ext) for w, ext in on if ext is not None]
    assert on, (info, [e for e in log if e.get("kind") == "opening_wall"])
    cover = [w for w, ext in on if ext[0] <= x0 + 0.01 and ext[1] >= x1 - 0.01]
    assert len(cover) == 1, (info, [ext for _w, ext in on])
    w = cover[0]
    assert abs(w.thickness - exp_t) <= 0.012, (info, w.thickness)
    for kind, xc, width in opens:
        c = pl.p((xc, H))
        hits = [o for o in openings if math.dist(o.center, c) <= 0.06]
        assert len(hits) == 1 and hits[0].kind == kind and abs(hits[0].width - width) <= 0.03, (info, kind, hits)
    # every span is a wall of openings made, or left because the gap reader reads its symbol already (an end gap from
    # a wall beyond its pier): the walls and openings above hold either way (the coordinator's W4 invariants)
    w4 = [e for e in log if e.get("kind") == "opening_wall"]
    assert w4 and all(e["note"].startswith("stubs made") or "read already" in e["note"] for e in w4), w4


W4_LOOKALIKES = ("counter", "railing", "curtain", "wardrobe", "track", "slats", "read", "furniture_block",
                 "inset_lines", "treads", "alone", "offaxis", "glazed_run")


def _w4_neg_case(seed):
    """Look-alikes of a wall made of openings, and the answer already present: a kitchen counter (two lines on a
    counter or furniture layer) between two walls against a wall; a railing on a railing layer between two wall ends; a
    curtain wall of window lines with no material at its ends; a wardrobe front (doors on a furniture layer) against a
    wall; a sliding door's track along a wall; slats (window-layer lines repeated beside the band, a brise-soleil); the
    wall already read on the axis with its window in a run gap; window-layer lines inside a furniture block. Expected:
    no stub; nothing changes on the axis but what the existing readers make (the run gap's window for 'read')."""
    rnd = random.Random(9950 + seed)
    pl = _Plan(rnd)
    kind = W4_LOOKALIKES[seed % len(W4_LOOKALIKES)]
    tw = round(rnd.uniform(0.15, 0.3), 3)
    L = round(rnd.uniform(1.6, 2.8), 2)
    H = round(rnd.uniform(3.0, 4.0), 2)
    # a room: two side walls and a back wall at y = H (drawn and read)
    pl.wall((-tw / 2, 0.0), (-tw / 2, H + tw / 2), tw)
    pl.wall((L + tw / 2, 0.0), (L + tw / 2, H + tw / 2), tw)
    pl.wall((-tw, H), (L + tw, H), tw)
    pl.wall((-tw, 0.0), (L + tw, 0.0), tw)
    y = H - tw / 2                                       # the back wall's inner face
    if kind == "counter":
        pl.line((0.0, y - 0.6), (L, y - 0.6), rnd.choice(("TEZGAH", "MUTFAK TEZGAH", "COUNTER", "TEFRIS")))
        pl.line((0.0, y - 0.62), (L, y - 0.62), rnd.choice(("TEZGAH", "COUNTER", "PENCERE")))
    elif kind == "railing":
        pl.walls.pop(2)                                  # no back wall: a balcony's open side ...
        pl.line((0.0, H - 0.03), (L, H - 0.03), rnd.choice(("KORKULUK", "RAILING", "A-RAIL")))
        pl.line((0.0, H + 0.03), (L, H + 0.03), rnd.choice(("KORKULUK", "RAILING", "A-RAIL")))
    elif kind == "curtain":
        for k in range(3):                               # a glazing run standing free (no wall at either end)
            pl.line((L + 3.0, H + 2.0 + 0.05 * k), (L + 5.5, H + 2.0 + 0.05 * k), rnd.choice(WINDOW_LAYERS))
    elif kind == "wardrobe":
        layer = rnd.choice(("DOLAP", "GARDIROP", "TEFRIS", "WARDROBE"))
        d = 0.6
        pl.line((0.0, y - d), (L, y - d), layer)
        for k in range(2):
            hx = k * L / 2
            pl.door((hx, y - d), (hx + L / 2, y - d), layer, side=-1.0)
    elif kind == "track":
        layer = rnd.choice(("RAY", "SURGU RAY", "KAPI"))
        pl.line((0.0, y - 0.03), (L, y - 0.03), layer)
        pl.line((0.0, y - 0.06), (L, y - 0.06), layer)
    elif kind == "slats":
        pl.walls.pop(2)
        for k in range(6):
            pl.line((0.0, H - 0.3 + 0.12 * k), (L, H - 0.3 + 0.12 * k), rnd.choice(WINDOW_LAYERS))
    elif kind == "read":
        pl.walls.pop(2)
        a = round(rnd.uniform(0.3, 0.6), 2)
        pl.wall((-tw, H), (a, H), tw)
        pl.wall((L - a, H), (L + tw, H), tw)
        pl.window(a, L - a, H, tw, 3, rnd.choice(WINDOW_LAYERS))
    elif kind == "furniture_block":
        pl.walls.pop(2)
        for k in range(3):
            pl.line((0.0, H - tw / 2 + tw * k / 2), (L, H - tw / 2 + tw * k / 2), "PENCERE",
                    block=rnd.choice(("YATAK 160", "GARDOLAP 2", "KOMODIN")))
    elif kind == "treads":                               # a flight between the side walls: treads at 0.28 m
        pl.walls.pop(2)
        for k in range(8):
            pl.line((0.0, H - 2.0 + 0.28 * k), (L, H - 2.0 + 0.28 * k), rnd.choice(("MERDIVEN", "STAIR", "PENCERE")))
    elif kind == "offaxis":                              # a window's lines drawn 0.2-0.3 m in front of its wall's gap
        pl.walls.pop(2)
        a = round(rnd.uniform(0.3, 0.5), 2)
        pl.wall((-tw, H), (a, H), tw)
        pl.wall((L - a, H), (L + tw, H), tw)
        off = rnd.uniform(0.2, 0.3)
        pl.wall((a + 0.06, H - tw / 2 - off - 0.3), (a + 0.06, H), 0.12)         # returns the frame lines stop at
        pl.wall((L - a - 0.06, H - tw / 2 - off - 0.3), (L - a - 0.06, H), 0.12)
        pl.window(a + 0.12, L - a - 0.12, H - tw / 2 - off, 0.12, 3, rnd.choice(WINDOW_LAYERS))
    elif kind == "glazed_run":                           # a glazed facade: a window between a wall and a mullion box,
        pl.walls.pop(2)                                  # then frames on the line with no material at their far end
        w1 = round(rnd.uniform(0.8, 1.4), 2)
        pl.box(w1, H - tw / 2, w1 + 0.06, H + tw / 2, rnd.choice(COLUMN_LAYERS))
        pl.window(0.0, w1, H, tw, 3, rnd.choice(WINDOW_LAYERS))
        x2 = w1 + 0.06 + rnd.uniform(0.3, 1.5)
        pl.window(x2, x2 + rnd.uniform(0.6, 1.0), H, tw, 3, rnd.choice(WINDOW_LAYERS))
    elif kind == "alone":                                # a window between two drawn piers far from every wall read
        x0 = L + 4.0
        pl.box(x0 - 0.3, H + 3.0 - tw / 2, x0, H + 3.0 + tw / 2, rnd.choice(WALL_LAYERS), material=True)
        pl.box(x0 + 1.4, H + 3.0 - tw / 2, x0 + 1.7, H + 3.0 + tw / 2, rnd.choice(COLUMN_LAYERS))
        pl.window(x0, x0 + 1.4, H + 3.0, tw, 3, rnd.choice(WINDOW_LAYERS))
    else:                                                # two inset lines between two walls: the band is not shown
        pl.walls.pop(2)
        pl.window(0.0, L, H, tw, 2, rnd.choice(WINDOW_LAYERS))
    return pl, kind, (L, H, tw)


@pytest.mark.parametrize("seed", range(64))
def test_g2_2_no_stub_for_a_look_alike_or_a_wall_already_read(seed):
    """G2-2 (W4), UL610: counters, railings, a free curtain wall, wardrobe fronts, sliding tracks, slats, lines of a
    furniture block, two inset lines whose band nothing shows, a window between two drawn piers far from every wall read
    (its wall would stand alone and go to the site), a window drawn in front of its wall's gap (real17's French
    windows), a window of a glazed facade whose line goes on as frames with no material (synthetic-10) and a wall
    already read with its window never get stubs;
    the wall already read reads as before (one wall, its window in the run gap)."""
    from wenart.ingest.generic import openings as O

    pl, kind, (L, H, tw) = _w4_neg_case(seed)
    walls, openings, log, owned = O.gaps_and_openings(pl.walls, pl.strokes, "plan.dxf", 1,
                                                      wall_strokes=pl.wall_strokes)
    made = [e for e in log if e.get("kind") == "opening_wall" and e.get("made")]
    assert made == [], (kind, made)
    assert not any("w4_jamb_stubs" == (w.evidence or {}).get("rule") for w in walls)
    if kind == "read":
        assert [o.kind for o in openings] == ["window"]
        walls2, openings2, _l, _o = O.gaps_and_openings(pl.walls, pl.strokes, "plan.dxf", 1,
                                                        wall_strokes=pl.wall_strokes)
        assert [(w.start, w.end) for w in walls2] == [(w.start, w.end) for w in walls]


# ================================================================ G2-3: collinear pieces of one wall joined (W13/W14)
W13_KINDS = ("touch", "overlap", "opening", "crossing", "chain", "step_x5", "step_real", "nothing", "layer", "inferred",
             "lined", "offset", "single", "read_twice")


def _w13_case(seed):
    """Two (or three) pieces on one wall line (local frame x along it), turned and moved: touching, overlapping, across
    an opening read on their line, across a crossing wall, a chain of three; and the pieces that must stay apart: a
    1.1-3 cm thickness step (the truth convention's split, X5), a real step over 3 cm, a stretch that holds nothing,
    another layer, an inferred piece, a piece split on purpose (a lining), a 5 cm offset; and a single wall (the answer
    already present). Expected joins from the generator: one wall for the first five kinds, the input for the rest."""
    from wenart import building as B
    from wenart.ingest.model import OpeningItem, WallItem
    rnd = random.Random(10100 + seed)
    kind = W13_KINDS[seed % len(W13_KINDS)]
    ang = math.radians(rnd.uniform(0, 360))
    o = (rnd.uniform(-40, 40), rnd.uniform(-40, 40))
    t = round(rnd.uniform(0.1, 0.3), 3)
    layer = rnd.choice(("DUVAR", "A-WALL", "duvar-kesim", None))

    def wall(x0, x1, tt=t, lay=layer, y=0.0, method="vector", k=0):
        ev = B.evidence("plan.dxf", method, 0.9, page=1, entity=f"W:{k}", layer=lay)
        return WallItem(start=_rot((x0, y), ang, o), end=_rot((x1, y), ang, o), thickness=tt, box=[],
                        entity=f"W:{k}", evidence=ev)
    a = round(rnd.uniform(1.0, 3.0), 2)
    gap = round(rnd.uniform(0.7, 1.6), 2)
    b0 = a + gap
    L2 = round(rnd.uniform(1.0, 3.0), 2)
    noise = rnd.uniform(-0.004, 0.004)
    walls, openings, expect = [], [], 1
    if kind == "touch":
        walls = [wall(0.0, a, k=1), wall(a, a + L2, t + noise, k=2)]
    elif kind == "overlap":
        walls = [wall(0.0, a + 0.1, k=1), wall(a - 0.05, a + L2, t + noise, k=2)]
    elif kind == "opening":
        walls = [wall(0.0, a, k=1), wall(b0, b0 + L2, t + noise, k=2)]
        openings = [OpeningItem(kind=rnd.choice(("door", "window", "opening")), width=gap,
                                center=_rot((a + gap / 2, 0.0), ang, o), rotation_deg=0.0, box=[], entity="O:1",
                                evidence={})]
    elif kind == "crossing":
        tc = round(rnd.uniform(0.1, 0.25), 3)
        walls = [wall(0.0, a, k=1), wall(a + tc, a + tc + L2, t + noise, k=2)]
        cx = a + tc / 2
        walls.append(WallItem(start=_rot((cx, -2.0), ang, o), end=_rot((cx, 2.0), ang, o), thickness=tc, box=[],
                              entity="W:9", evidence=B.evidence("plan.dxf", "vector", 0.9, page=1, entity="W:9")))
        expect = 2
    elif kind == "chain":
        walls = [wall(0.0, a, k=1), wall(a, a + L2, t + noise, k=2), wall(a + L2, a + 2 * L2, t - noise, k=3)]
    elif kind == "step_x5":
        walls = [wall(0.0, a, k=1), wall(a, a + L2, t + rnd.choice((-1, 1)) * rnd.uniform(0.012, 0.03), k=2)]
        expect = 2
    elif kind == "step_real":
        walls = [wall(0.0, a, k=1), wall(a, a + L2, t + rnd.uniform(0.04, 0.1), k=2)]
        expect = 2
    elif kind == "nothing":
        walls = [wall(0.0, a, k=1), wall(b0, b0 + L2, t + noise, k=2)]
        expect = 2
    elif kind == "layer":
        walls = [wall(0.0, a, lay="DUVAR", k=1), wall(a, a + L2, lay=rnd.choice(("KOLON", "SIVA", "PERDE")), k=2)]
        expect = 2
    elif kind == "inferred":
        walls = [wall(0.0, a, k=1), wall(a, a + L2, method="inferred", k=2)]
        expect = 2
    elif kind == "lined":
        walls = [wall(0.0, a, k=1), wall(a, a + L2, k=2)]
        walls[1].corrected_by_ai = {"by": "code", "rule": "lined_gap", "reason": "a thinner wall lines one face"}
        expect = 2
    elif kind == "offset":
        walls = [wall(0.0, a, k=1), wall(a, a + L2, y=rnd.choice((-1, 1)) * rnd.uniform(0.04, 0.08), k=2)]
        expect = 2
    elif kind == "read_twice":                           # two touching pieces inside a thicker wall's band
        walls = [wall(0.0, a, tt=0.12, y=0.04, k=1), wall(a, a + L2, tt=0.12, y=0.04, k=2),
                 wall(-0.2, a + L2 + 0.2, tt=0.32, k=3)]
        expect = 3
    else:
        walls = [wall(0.0, a + L2, k=1)]
    return kind, walls, openings, expect, (ang, o, t)


@pytest.mark.parametrize("seed", range(4 * len(W13_KINDS)))
def test_g2_3_collinear_pieces_of_one_wall_are_joined(seed):
    """G2-3 (W13/W14): touching, overlapping and chained pieces of one wall, and pieces across an opening read on their
    line or a crossing wall, become one wall (the openings stay on its band, the crossing wall stays); a 1.1-3 cm step
    (the truth's own split), a real step, an empty stretch, another layer, an inferred or lined piece and an offset line
    stay apart, as do two pieces lying inside a thicker wall's band (material read twice); a single wall is left as it
    is. Every join and every 1-3 cm near miss is a decision record."""
    from wenart.ingest.generic import decisions as DEC
    from wenart.ingest.generic import wall_join as WJ

    kind, walls, openings, expect, (ang, o, t) = _w13_case(seed)
    log = DEC.DecisionLog("L0")
    notes = []
    out = WJ.join_collinear(walls, openings, notes, "L0", log)
    assert len(out) == expect, (kind, [(w.start, w.end, w.thickness) for w in out])
    joins = [r for r in log.fill_records if r["kind"] == "wall_join" and r["rule_answer"] == "wall"]
    if kind in ("touch", "overlap", "opening", "crossing", "chain"):
        assert joins and len(notes) == len(joins)
        main = next(w for w in out if "W:1" in str(w.entity).split(","))
        assert math.dist(main.start, main.end) >= max(math.dist(w.start, w.end) for w in walls if w.entity != "W:9")
        for op in openings:                              # every opening stays on the joined wall's band
            a, b = main.start, main.end
            u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
            d = abs(-(op.center[0] - a[0]) * u[1] + (op.center[1] - a[1]) * u[0])
            s = (op.center[0] - a[0]) * u[0] + (op.center[1] - a[1]) * u[1]
            assert d <= main.thickness / 2 and 0 <= s <= math.dist(a, b)
        if kind == "crossing":
            assert any(w.entity == "W:9" for w in out)   # the junction stays
        assert "G2-3" in main.evidence["note"]
    else:
        assert joins == [] and notes == []
        assert [(w.start, w.end) for w in out] == [(w.start, w.end) for w in walls]
        if kind == "step_x5":
            assert [r["rule"] for r in log.fill_records] == ["x5_step_kept"]


# ================================================================ G2-4: empty gaps bridged (W3)
W3_KINDS = ("corridor", "corridor", "free_ends", "door", "window_sill", "arch", "t_ends", "one_crossing")


def _w3_case(seed):
    """A wall line (local x) in two pieces with a 0.9-2.4 m gap, turned, moved and mirrored: both gap ends on walls
    crossing the line (a corridor running through it) with nothing drawn; and the look-alikes: a doorless opening
    between free wall ends, a door drawn in the crossing gap, a window with its sill line, an arch (its lintel drawn
    dashed in the gap), walls meeting the line from one side only (T-junctions), one crossing wall and a free end.
    Expected from the generator: two walls and no opening for the corridor; one wall with its opening (door, window or
    doorless opening) for the rest."""
    rnd = random.Random(10300 + seed)
    pl = _Plan(rnd)
    kind = W3_KINDS[seed % len(W3_KINDS)]
    t = round(rnd.uniform(0.12, 0.3), 3)
    tc = round(rnd.uniform(0.12, 0.25), 3)
    a = round(rnd.uniform(1.5, 3.0), 2)
    gap = round(rnd.uniform(0.9, 2.4), 2)
    b0 = a + gap
    L = b0 + round(rnd.uniform(1.5, 3.0), 2)
    pl.wall((-1.0, 0.0), (a, 0.0), t)
    pl.wall((b0, 0.0), (L + 1.0, 0.0), t)
    pl.wall((-1.0, -3.0), (-1.0, 3.0), 0.2)
    pl.wall((L + 1.0, -3.0), (L + 1.0, 3.0), 0.2)
    expect = "opening"
    if kind in ("corridor", "door", "window_sill", "arch"):
        pl.wall((a + tc / 2, -3.0), (a + tc / 2, 3.0), tc)        # the crossing walls: their faces are the gap ends
        pl.wall((b0 - tc / 2, -3.0), (b0 - tc / 2, 3.0), tc)
        expect = "two_walls" if kind == "corridor" else expect
    elif kind == "t_ends":
        pl.wall((a + tc / 2, -3.0), (a + tc / 2, -t / 2), tc)     # walls ending at the line from one side
        pl.wall((b0 - tc / 2, -3.0), (b0 - tc / 2, -t / 2), tc)
    elif kind == "one_crossing":
        pl.wall((a + tc / 2, -3.0), (a + tc / 2, 3.0), tc)
    lo, hi = (a + tc, b0 - tc) if kind in ("corridor", "door", "window_sill", "arch") else (a, b0)
    if kind == "door":
        pl.door((lo, 0.0), (hi, 0.0) if hi - lo <= 1.1 else (lo + 1.0, 0.0), rnd.choice(DOOR_LAYERS),
                side=rnd.choice((1.0, -1.0)))
        expect = "door"
    elif kind == "window_sill":
        pl.window(lo, hi, 0.0, t, 3, rnd.choice(WINDOW_LAYERS))
        pl.line((lo, t / 2 + 0.05), (hi, t / 2 + 0.05), rnd.choice(("DENIZLIK", "SILL")))
        expect = "window"
    elif kind == "arch":
        for k in range(int((hi - lo) / 0.2)):
            x = lo + 0.05 + k * 0.2
            pl.line((x, t / 2), (min(x + 0.1, hi - 0.02), t / 2), rnd.choice(("KEMER", "LENTO", "0")))
        expect = "not_two"
    return pl, kind, (a, b0, lo, hi, t), expect


def _local_x(pl, q):
    d = (q[0] - pl.o[0], q[1] - pl.o[1])
    c, s = math.cos(-pl.ang), math.sin(-pl.ang)
    loc = (d[0] * c - d[1] * s, d[0] * s + d[1] * c)
    return (loc[0], -loc[1]) if pl.mirror else loc


@pytest.mark.parametrize("seed", range(64))
def test_g2_4_an_empty_gap_between_crossing_walls_is_two_walls(seed):
    """G2-4 (W3 a): nothing drawn in a gap whose two ends lie on walls crossing the line: two walls, no doorless opening
    across it, and a separator candidate in the log; a doorless opening between free ends, a door, a window with its
    sill, an arch, T-junction ends and one crossing wall keep the one wall with their opening."""
    from wenart.ingest.generic import openings as O

    pl, kind, (a, b0, lo, hi, t), expect = _w3_case(seed)
    walls, openings, log, owned = O.gaps_and_openings(pl.walls, pl.strokes, "plan.dxf", 1,
                                                      wall_strokes=pl.wall_strokes)
    line = []
    for w in walls:
        p0, p1 = _local_x(pl, w.start), _local_x(pl, w.end)
        if abs(p0[1]) <= 0.03 and abs(p1[1]) <= 0.03:
            line.append(sorted((p0[0], p1[0])))
    across = [e for e in line if e[0] <= lo + 0.01 and e[1] >= hi - 0.01]
    on_gap = [o for o in openings if not o.virtual and lo - 0.05 <= _local_x(pl, o.center)[0] <= hi + 0.05
              and abs(_local_x(pl, o.center)[1]) <= 0.05]
    corridor = [e for e in log if e.get("kind") == "corridor"]
    if expect == "two_walls":
        assert across == [] and on_gap == [], (kind, line, on_gap)
        assert len(corridor) <= 1 and all("rule G2-4" in e["note"] for e in corridor)
        if not corridor:                                 # the reader already keeps them apart (its runs differ)
            orig = O._corridor_gap
            try:
                O._corridor_gap = lambda *a, **k: None
                walls2, _o2, _l, _w = O.gaps_and_openings(pl.walls, pl.strokes, "plan.dxf", 1,
                                                          wall_strokes=pl.wall_strokes)
            finally:
                O._corridor_gap = orig
            assert [(w.start, w.end) for w in walls2] == [(w.start, w.end) for w in walls]
    else:                                                # the rule changes nothing: as read with it switched off
        assert corridor == [], (kind, corridor)
        orig = O._corridor_gap
        try:
            O._corridor_gap = lambda *a, **k: None
            walls2, openings2, _l, _o = O.gaps_and_openings(pl.walls, pl.strokes, "plan.dxf", 1,
                                                            wall_strokes=pl.wall_strokes)
        finally:
            O._corridor_gap = orig
        assert [(w.start, w.end) for w in walls2] == [(w.start, w.end) for w in walls]
        assert [(o.kind, o.center) for o in openings2] == [(o.kind, o.center) for o in openings]
        if expect in ("door", "window"):
            assert any(o.kind == expect for o in on_gap), (kind, [(o.kind, o.width) for o in on_gap])


@pytest.mark.parametrize("seed", range(N))
def test_g2_4_an_empty_facade_gap_is_a_window_only_where_no_window_is_drawn(seed, monkeypatch):
    """G2-4 (W3 b): an empty gap in an outside wall high over the ground with no balcony or terrace outside is typed a
    window only on a level that draws no window of its own or when a room label names the face behind it (a room one
    lives in is lit: synthetic-34's kitchen); an unnamed face's gap (a hall, a court) on a level with a drawn window
    stays an opening (a note says why); a gap with unreadable lines in it (real10's) is typed as before; a level with
    no empty gap changes nothing (the answer already present)."""
    from wenart.levels import model as M
    from wenart.blender import site as S

    rnd = random.Random(10500 + seed)
    drawn = seed % 4
    named = (seed // 4) % 2 == 1                         # the face behind the gap carries a room label
    room = {"id": "r1", "level_id": "L1", "room_type": "bedroom" if named else "hall",
            "label_raw": rnd.choice(("YATAK ODASI", "MUTFAK", "SALON")) if named else None}
    sides = {"outside": [True, False], "normal": (0.0, 1.0), "centre": (0.0, 0.0), "half_t": 0.1,
             "rooms": [None, room]}
    monkeypatch.setattr(M, "opening_sides", lambda *a, **k: sides)
    monkeypatch.setattr(M, "room_floor_z", lambda *a, **k: 3.0)
    monkeypatch.setattr(M, "entrance_mark", lambda *a, **k: None)
    monkeypatch.setattr(S, "ground_z", lambda *a, **k: 0.0)
    gap = {"id": "o_L1_001", "type": "opening", "level_id": "L1", "wall_id": "w1", "center": [1.0, 0.0],
           "width": round(rnd.uniform(0.6, 2.5), 2), "evidence": [{"method": "derived", "note": "empty gap"}]}
    if drawn == 3:
        gap["type_raw"] = "unclassified gap content"
    ops = [gap] if drawn != 2 else []
    if drawn in (1, 3):
        ops.append({"id": "win_L1_001", "type": "window", "level_id": "L1", "wall_id": "w2", "center": [9.0, 0.0],
                    "width": 1.2, "sill_height": 0.9, "height": 1.2,
                    "evidence": [{"method": "vector", "entity": "LINE:1"}]})
    b = {"openings": ops, "rooms": [sides["rooms"][1]]}
    out = M.facade_gaps(b, [{"id": "L1"}], None, {}, [], {}, {"flush_max": 0.4})
    if drawn in (0, 3) or (drawn == 1 and named):
        assert gap["type"] == "window" and out and out[0]
    elif drawn == 1:
        assert gap["type"] == "opening" and not out
        assert "rule G2-4" in gap["evidence"][0]["note"]
    else:
        assert out == [] and [o["type"] for o in ops] == []


# ================================================================ G2-5: a decided door never over another opening
G25_KINDS = ("drawn_door", "decided_door", "drawn_window", "gap_stronger", "gap_weaker", "gap_equal", "apart",
             "other_line", "none")


def _g25_case(seed):
    """A wall (turned, moved) holding a gap and, by kind: a drawn door, a door a decision made, a drawn window or another
    gap (stronger, weaker or as strong) overlapping its stretch by 0.05-1.5 m; the same opening 0.05-0.4 m apart (no
    overlap); a door at the same place on a parallel wall 0.6-1.5 m away (another wall line); or nothing (the answer
    already present). Expected from the generator: the gap is made a door only when nothing it overlaps is to be kept
    (no door, no window, no gap drawn more strongly; of two gaps alike the lower id); otherwise refused and merged
    into the one kept."""
    rnd = random.Random(10700 + seed)
    kind = G25_KINDS[seed % len(G25_KINDS)]
    ang = math.radians(rnd.uniform(0, 360))
    o = (rnd.uniform(-30, 30), rnd.uniform(-30, 30))
    t = round(rnd.uniform(0.1, 0.3), 3)

    def p(x, y=0.0):
        return list(_rot((x, y), ang, o))
    walls = [{"id": "w1", "level_id": "L0", "start": p(0.0), "end": p(9.0), "thickness": t, "height": 2.7}]
    gw = round(rnd.uniform(0.8, 2.6), 2)
    gx = 3.0
    conf = round(rnd.uniform(0.3, 0.8), 2)
    gap = {"id": "o_L0_001", "type": "opening", "level_id": "L0", "wall_id": "w1", "center": p(gx), "width": gw,
           "evidence": [{"method": "derived", "confidence": conf}]}
    ops = [gap]
    ow = round(rnd.uniform(0.7, 1.6), 2)
    ov = round(rnd.uniform(0.05, min(1.5, gw, ow) - 0.01), 3)
    cx = gx + gw / 2 + ow / 2 - ov                       # the other's centre: ``ov`` of the two stretches overlap
    keep = None
    if kind == "drawn_door":
        ops.append({"id": "d_L0_001", "type": "door", "level_id": "L0", "wall_id": "w1", "center": p(cx), "width": ow,
                    "evidence": [{"method": "vector", "confidence": 0.95}]})
        keep = "d_L0_001"
    elif kind == "decided_door":
        ops.append({"id": "o_L0_002", "type": "door", "drawn_type": "opening", "level_id": "L0", "wall_id": "w1",
                    "center": p(cx), "width": ow, "evidence": [{"method": "derived", "confidence": 0.5}],
                    "corrected_by_ai": {"by": "architect", "answer_key": "O2", "answer_by": "architect"}})
        keep = "o_L0_002"
    elif kind == "drawn_window":
        ops.append({"id": "win_L0_001", "type": "window", "level_id": "L0", "wall_id": "w1", "center": p(cx),
                    "width": ow, "evidence": [{"method": "vector", "confidence": 0.9}]})
        keep = "win_L0_001"
    elif kind.startswith("gap_"):
        c2 = {"gap_stronger": conf + 0.1, "gap_weaker": conf - 0.1, "gap_equal": conf}[kind]
        w2 = ow if kind != "gap_equal" else gw           # as strong and as wide: the lower id is kept (this gap)
        if kind == "gap_equal":
            cx = gx + gw - ov
        ops.append({"id": "o_L0_002", "type": "opening", "level_id": "L0", "wall_id": "w1", "center": p(cx),
                    "width": w2, "evidence": [{"method": "derived", "confidence": round(c2, 2)}]})
        keep = None if kind in ("gap_weaker", "gap_equal") else "o_L0_002"
    elif kind == "apart":
        cx = gx + gw / 2 + ow / 2 + rnd.uniform(0.05, 0.4)
        ops.append({"id": "d_L0_001", "type": "door", "level_id": "L0", "wall_id": "w1", "center": p(cx), "width": ow,
                    "evidence": [{"method": "vector", "confidence": 0.95}]})
    elif kind == "other_line":
        off = rnd.uniform(0.6, 1.5)
        walls.append({"id": "w2", "level_id": "L0", "start": p(0.0, off), "end": p(9.0, off), "thickness": t,
                      "height": 2.7})
        ops.append({"id": "d_L0_001", "type": "door", "level_id": "L0", "wall_id": "w2", "center": p(gx, off),
                    "width": ow, "evidence": [{"method": "vector", "confidence": 0.95}]})
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}], "walls": walls, "openings": ops,
         "rooms": []}
    return kind, b, keep


@pytest.mark.parametrize("seed", range(6 * len(G25_KINDS)))
def test_g2_5_a_gap_to_door_decision_never_makes_a_door_over_another_opening(seed):
    """G2-5 (real10's check pod, M12): a gap the architect's O2 default or the AI's gap_to_door would make a door is
    refused, and logged merged into the opening kept, when another opening of its wall line covers part of its stretch
    and is to be kept (a drawn or decided door, a drawn window, a gap drawn as strongly or more); a weaker gap beside it,
    an opening apart, a door on a parallel wall and a wall with nothing else let it be a door; no drawn door changes;
    the reading self-check (sense rule openings_overlap) lists every overlapping pair, and no other."""
    import copy

    from wenart.blender import architect_actions as AA
    from wenart.reading_check import sense as SN

    kind, b, keep = _g25_case(seed)
    before = copy.deepcopy(b)
    found = SN.openings_overlap(b)
    overlapping = kind in ("drawn_door", "decided_door", "drawn_window", "gap_stronger", "gap_weaker", "gap_equal")
    assert len(found) == (1 if overlapping else 0), (kind, found)
    plan = AA.Plan(b)
    ok, text = AA.act_gap_to_door(plan, "O2", {"by": "architect", "answer": "gap_to_door"}, "o_L0_001")
    gap = b["openings"][0]
    if keep is None:
        assert ok and gap["type"] == "door" and not gap.get("merged_into"), (kind, text)
    else:
        assert not ok and gap["type"] == "opening", (kind, text)
        assert gap["merged_into"] == keep and "rule G2-5" in text      # an id, as every merge writes it
        assert gap["merged_detail"]["overlap_m"] > 0 and "rule G2-5" in gap["merged_detail"]["reason"]
    for x, y in zip(before["openings"][1:], b["openings"][1:]):
        assert x == y                                    # the other openings (drawn doors among them) as they were
