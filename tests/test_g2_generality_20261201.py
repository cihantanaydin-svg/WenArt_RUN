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

    def stair(self, q):
        self.stairs.append(SimpleNamespace(center=self.p(q), type="stair"))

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
CORE_KINDS = (None, "stair", "MERDİVEN", "KAT HOLÜ", "IŞIKLIK", "ASANSÖR", "BAHÇE")   # BAHÇE: no core (a look-alike)


def _twin_case(seed):
    """A flat and its repeat beside it across a gap of 0.1-9 m (outer face to outer face): mirrored, turned half a turn,
    a plain copy shifted beside it, or a flat symmetric in itself; with nothing between, a stair drawn between, a core,
    hall, light well or lift label between, or a garden label (no core). Turned and moved; wall thickness noise. The
    expected answer from the generator: a twin flat (built) when the gap is a party wall's joint (<= 0.30 m), a core
    lies between (gap <= 8 m), or the repeat is a mirror or a half turn of an asymmetric flat within the wing distance
    (max(1 m, 0.3 x the flat's shorter outline side)); otherwise not built and listed."""
    rnd = random.Random(9100 + seed)
    kind = TWIN_KINDS[seed % len(TWIN_KINDS)]
    core = CORE_KINDS[(seed // len(TWIN_KINDS)) % len(CORE_KINDS)]
    gap = rnd.choice((0.1, 0.2, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.5, 7.5, 9.0))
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
    is_core = core is not None and core != "BAHÇE" and gap <= 8.0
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
    mode = ("one", "one", "one", "two", "none", "small")[seed % 6]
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
    elif mode == "small":                                # over a small annex, not one of the blocks
        sh.flat(-step, 0.0, [3.0], [3.0], tk, tp, words=["DEPO"])
        stack = [foot(-1, 0.0, 0.0, (3.0 + tk) / (W + tk))]
        expect = "annex"
    else:
        stack = None
        expect = None
    return sh, blocks, stack, expect, dict(mode=mode, target=target)


@pytest.mark.parametrize("seed", range(N))
def test_g2_0_the_main_part_is_the_one_the_other_levels_stack_on(seed):
    """G2-0 (b): of four equal blocks the main part is the one the other levels' footprint lies on (the levels
    registered to each other); with no clear stack (two blocks alike, or no other level) the largest part stays the
    main one; a small annex the levels stack on becomes the main part. The far repeats are never built."""
    from wenart.ingest import rooms as R

    sh, blocks, stack, expect, info = _blocks_case(seed)
    res = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs, stack=stack)
    built = [k for k, b in enumerate(blocks) if len(_built(res, b)) == len(b)]
    first = res.part_decisions[0]
    if expect is None:
        assert first["rule"] == "r1_main_largest" and len(built) == 1, (info, built)
    elif expect == "annex":
        assert first["rule"] == "r1_main_stacked" and built == [], (info, built)
    else:
        assert first["rule"] == "r1_main_stacked" and built == [expect], (info, built, res.warnings)
    assert all(d["rule"] in ("r1_far_repeat", "r1_far", "r1_main_largest", "r1_main_stacked")
               for d in res.part_decisions), [d["rule"] for d in res.part_decisions]
    assert len(res.unbuilt_parts) == len(res.part_decisions) - 1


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
