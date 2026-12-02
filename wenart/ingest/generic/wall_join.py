"""Collinear pieces of one wall joined again (round G2, G2-3, 1 Dec 2026; the bench's causes W13 / W14: a drawn wall
read as two or more walls of its own, split at an opening's edge or at a crossing wall, 176 extra pieces in 40
buildings before round G1, 249 in 55 after it).

What: ``join_collinear`` is the reader's last wall consolidation of a level (page metres, after every wall pass of the
core): two drawn walls are one wall when they lie on one axis (direction within ``ANGLE_DEG``, each end within
``LATERAL_M`` of the other's line), have one thickness within ``THICKNESS_M``, carry the same layer (the same role),
and are contiguous: they touch or overlap (within ``TOUCH_M``), or the stretch between them is spanned by an opening
read on their line (a door, window or doorless opening covering ``OPENING_COVER`` of it) or crossed by a wall that runs
on past both faces of their line (an X junction: one crossing wall, or two meeting it from either side; G2 review: a
wall that only ends at their line, a T, is a corner or a party wall and joins nothing, probe W14-5). They are never
joined across a thickness step (a real one over 3 cm, or the 1.1-3 cm steps the truth convention keeps apart:
``THICKNESS_M`` is 1 cm, the convention's own merge tolerance), across walls of other layers or roles, across a stretch
that holds nothing (a passage, two walls on one line), when either is inferred (a bridge, an outline closure, a glazed
facade) or was split on purpose (a thinner wall lining one face: ``corrected_by_ai``), or when they are facets of a
curved wall (``arc_facets``: a chain of pieces touching end to end, each turning the same way by
``ARC_TURN_DEG``; G2 review, probe W13-7). The joined wall keeps the line, the extent of both, the openings on it
(every one stays on its band) and every junction (a crossing wall still crosses it). Every join is a ``wall_join``
record in the Milestone 14 decision log and a page note; a near miss kept apart by a 1-3 cm step is a record too.

How (G2 review: the pairwise rescan took 52 s for 2020 walls): the walls are grouped by line first (pieces that may
join: direction and offset within the tolerances, found through a spatial index), then each group is joined in one
pass ordered along its line, repeated until no group changes; the checks look only at the walls and openings near the
pair. The result is the pairwise rescan's (a test compares the two).

Why: one drawn wall read as several walls is an extra wall in the reading and in the build; the gap reader joins the
pieces of one run only across the gaps it classified, and later passes leave pieces that touch. Pure geometry.
"""
from __future__ import annotations

import dataclasses
import math
from typing import Optional

ANGLE_DEG = 0.5                 # one direction within this
LATERAL_M = 0.02                # each end within this of the other's line (the gap reader's ``RUN_OFFSET_M``)
THICKNESS_M = 0.01              # one thickness within this (the truth convention merges within 1.1 cm, splits beyond)
STEP_RECORD_M = 0.03            # a step up to this is recorded as kept apart (the X5 convention); beyond it a real step
TOUCH_M = 0.005                 # touching or overlapping
GAP_MAX_M = 3.0                 # the stretch between two pieces at most this (``openings.GAP_MAX_M``)
OPENING_COVER = 0.9             # an opening on the line covering this share of the stretch spans it
CROSS_ANGLE_DEG = 3.0           # a crossing wall within this of square to the axis ...
CROSS_TOL_M = 0.02              # ... whose band covers the stretch within this ...
CROSS_REACH_M = 0.05            # ... running on this far past a face of the line (both faces: an X, not a T)
ARC_TURN_DEG = (0.05, 15.0)     # pieces touching end to end that turn the same way by this much: facets of a curve
INSIDE_SHARE = 0.5              # a piece lying this share inside another wall's band is that wall read twice


def _frame(w):
    a, b = w.start, w.end
    L = math.dist(a, b)
    if L < 1e-9:
        return None
    return a, ((b[0] - a[0]) / L, (b[1] - a[1]) / L), L


def _proj(a, u, p):
    return ((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1], -(p[0] - a[0]) * u[1] + (p[1] - a[1]) * u[0])


def _drawn(w) -> bool:
    ev = w.evidence or {}
    return not getattr(w, "inferred", False) and ev.get("method") != "inferred" \
        and not getattr(w, "corrected_by_ai", None)


def _role(w) -> Optional[str]:
    from wenart.ingest.generic import layer_names as LN
    layer = (w.evidence or {}).get("layer")
    return LN.layer_role(layer) if layer else None


def _spanned(a_w, b_w, frame, lo: float, hi: float, openings, walls) -> Optional[str]:
    """What spans the stretch ``lo``..``hi`` along ``frame`` between the two pieces: an opening read on the line, or a
    junction crossing it (walls whose bands cover the stretch running on past both faces of the line: one crossing
    wall, or one from each side); None for a stretch that holds nothing or only a wall ending at the line (a T)."""
    a, u, _L = frame
    half = max(a_w.thickness, b_w.thickness) / 2.0
    for o in openings:
        if getattr(o, "virtual", False) or not getattr(o, "center", None):
            continue
        s, d = _proj(a, u, o.center)
        if abs(d) <= half + 0.01 and lo - 0.05 <= s <= hi + 0.05:
            if min(hi, s + o.width / 2) - max(lo, s - o.width / 2) >= OPENING_COVER * (hi - lo):
                return f"the {o.kind} read on their line ({o.width:.2f} m)"
    below = above = None
    for w in walls:
        if w is a_w or w is b_w:
            continue
        f = _frame(w)
        if f is None:
            continue
        cos = abs(f[1][0] * u[0] + f[1][1] * u[1])
        if cos > math.sin(math.radians(CROSS_ANGLE_DEG)):
            continue
        s0, d0 = _proj(a, u, w.start)
        s1, d1 = _proj(a, u, w.end)
        sc, th = (s0 + s1) / 2.0, w.thickness / 2.0
        if not (sc - th <= lo + CROSS_TOL_M and sc + th >= hi - CROSS_TOL_M):
            continue
        dlo, dhi = min(d0, d1), max(d0, d1)
        if dlo > half or dhi < -half:
            continue                                     # it does not reach the line
        if dlo <= -half - CROSS_REACH_M:
            below = below or w
        if dhi >= half + CROSS_REACH_M:
            above = above or w
        if below is not None and above is not None:
            if below is above:
                return f"the wall {w.entity} crossing their line (a junction)"
            return f"the walls {below.entity} and {above.entity} meeting their line from both sides (a junction)"
    return None


def _key(w) -> tuple:
    """A wall's order key (its end points sorted, its thickness): the pair test and the join read two walls in one
    order whichever comes first (G2 re-review)."""
    ends = sorted([(round(float(w.start[0]), 6), round(float(w.start[1]), 6)),
                   (round(float(w.end[0]), 6), round(float(w.end[1]), 6))])
    return (ends[0], ends[1], round(float(w.thickness), 6), str(w.entity))


def _pair(a_w, b_w, openings, walls) -> tuple[Optional[str], Optional[str]]:
    """``(how, kept)``: how two walls are one (None when they are not) and, for a near miss kept apart by a 1-3 cm
    thickness step, the reason (the record). ``walls`` and ``openings``: the ones that may span or hold the pair (all of
    them, or those near it). G2 re-review (swiss-b1060 L1: two angled pieces joined in one order and not in the other,
    an end 2.85 cm off the first one's line): symmetric, as said: each end of each wall within ``LATERAL_M`` of the
    other's line, and the two read in one order (``_key``) whichever is given first."""
    if _key(b_w) < _key(a_w):
        a_w, b_w = b_w, a_w
    fa, fb = _frame(a_w), _frame(b_w)
    if fa is None or fb is None:
        return None, None
    a, u, La = fa
    cos = abs(u[0] * fb[1][0] + u[1] * fb[1][1])
    if cos < math.cos(math.radians(ANGLE_DEG)):
        return None, None
    s0, d0 = _proj(a, u, b_w.start)
    s1, d1 = _proj(a, u, b_w.end)
    if max(abs(d0), abs(d1)) > LATERAL_M:
        return None, None
    if max(abs(_proj(fb[0], fb[1], p)[1]) for p in (a_w.start, a_w.end)) > LATERAL_M:
        return None, None
    blo, bhi = sorted((s0, s1))
    if blo >= La:
        lo, hi = La, blo
    elif bhi <= 0:
        lo, hi = bhi, 0.0
    else:
        lo = hi = 0.0                                    # overlapping
    gap = hi - lo
    if gap > GAP_MAX_M:
        return None, None
    how = "they touch" if gap <= TOUCH_M else None
    if how is None:
        what = _spanned(a_w, b_w, fa, lo, hi, openings, walls)
        if what is None:
            return None, None                            # a stretch that holds nothing: two walls on one line
        how = f"{what} spans the {gap:.2f} m between them"
    dt = abs(float(a_w.thickness) - float(b_w.thickness))
    if dt > THICKNESS_M:
        if dt <= STEP_RECORD_M:
            return None, (f"kept apart: a {dt * 100:.1f} cm thickness step ({a_w.thickness:.3f} / {b_w.thickness:.3f} m) "
                          f"where {how}")
        return None, None
    if (a_w.evidence or {}).get("layer") != (b_w.evidence or {}).get("layer") or _role(a_w) != _role(b_w):
        return None, None
    if not (_drawn(a_w) and _drawn(b_w)):
        return None, None
    if _inside_other(a_w, (a_w, b_w), walls) or _inside_other(b_w, (a_w, b_w), walls):
        return None, None                                # wall material read twice: the other passes fold it
    return how, None


def _inside_other(w, pair, walls) -> bool:
    """A piece lying ``INSIDE_SHARE`` or more inside the bands of the other walls (not the pair): wall material read
    twice (a face pair inside a thicker wall, a nub in a crossing wall), never joined into a wall of its own."""
    from shapely.ops import unary_union
    from wenart.ingest.generic import topology as TP
    poly = TP.wall_polygon(w)
    if poly.is_empty or poly.area <= 0:
        return False
    others = []
    for o in walls:
        if o is pair[0] or o is pair[1]:
            continue
        op = TP.wall_polygon(o)
        if op.intersects(poly):
            others.append(op)
    if not others:
        return False
    return unary_union(others).intersection(poly).area >= INSIDE_SHARE * poly.area


def _turn(a_w, b_w) -> Optional[float]:
    """The signed turn in degrees from ``a_w`` to ``b_w`` where an end of one touches an end of the other (within
    ``TOUCH_M``), walking from ``a_w`` into ``b_w``; None when no ends touch."""
    for pa, qa in ((a_w.end, a_w.start), (a_w.start, a_w.end)):
        for pb, qb in ((b_w.start, b_w.end), (b_w.end, b_w.start)):
            if math.dist(pa, pb) <= TOUCH_M:
                u = (pa[0] - qa[0], pa[1] - qa[1])
                v = (qb[0] - pb[0], qb[1] - pb[1])
                if math.hypot(*u) < 1e-9 or math.hypot(*v) < 1e-9:
                    return None
                return math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))
    return None


def arc_facets(walls: list) -> set:
    """The indices of the walls that are facets of a curved wall: a piece touching a neighbour at each end (end to
    end), both turning the same way by ``ARC_TURN_DEG``, with those neighbours (pure; a spatial index on the ends)."""
    from shapely.geometry import Point
    from shapely.strtree import STRtree
    if len(walls) < 3:
        return set()
    ends = []
    owner = []
    for k, w in enumerate(walls):
        for p in (w.start, w.end):
            ends.append(Point(p))
            owner.append(k)
    tree = STRtree(ends)
    out = set()
    for k, w in enumerate(walls):
        sides = []
        for p in (w.start, w.end):
            hits = set()
            for i in tree.query(Point(p).buffer(TOUCH_M)):
                j = owner[int(i)]
                if j != k and math.dist(p, (ends[int(i)].x, ends[int(i)].y)) <= TOUCH_M:
                    hits.add(j)
            sides.append(hits)
        for j0 in sides[0]:
            t0 = _turn(walls[j0], w)
            if t0 is None or not (ARC_TURN_DEG[0] <= abs(t0) <= ARC_TURN_DEG[1]):
                continue
            for j1 in sides[1]:
                if j1 == j0:
                    continue
                t1 = _turn(w, walls[j1])
                if t1 is not None and ARC_TURN_DEG[0] <= abs(t1) <= ARC_TURN_DEG[1] and (t0 > 0) == (t1 > 0):
                    out.update((j0, k, j1))
    return out


def _joined(a_w, b_w, how: str):
    if _key(b_w) < _key(a_w):
        a_w, b_w = b_w, a_w              # one joined wall whichever of the two is given first (G2 re-review)
    a, u, La = _frame(a_w)
    Lb = math.dist(b_w.start, b_w.end)
    ss = [0.0, La] + [_proj(a, u, b_w.start)[0], _proj(a, u, b_w.end)[0]]
    off = (_proj(a, u, b_w.start)[1] + _proj(a, u, b_w.end)[1]) / 2.0 * Lb / (La + Lb)
    n = (-u[1], u[0])
    lo, hi = min(ss), max(ss)
    start = (round(a[0] + u[0] * lo + n[0] * off, 4), round(a[1] + u[1] * lo + n[1] * off, 4))
    end = (round(a[0] + u[0] * hi + n[0] * off, 4), round(a[1] + u[1] * hi + n[1] * off, 4))
    t = round((a_w.thickness * La + b_w.thickness * Lb) / (La + Lb), 4)
    ents = [e for e in str(a_w.entity).split(",") + str(b_w.entity).split(",") if e]
    entity = ",".join(dict.fromkeys(ents))
    old = (a_w.evidence or {}).get("note")
    note = f"G2-3 (W13/W14): joined with the collinear piece {b_w.entity} ({how}): one wall"
    ev = dict(a_w.evidence or {}, entity=entity, note=(old + "; " if old else "") + note)
    # G2 coordinator (the W4 side effects): every piece's rule survives the join (a wall made of openings keeps its
    # rule tag w4_jamb_stubs whichever piece comes first)
    rules = set()
    for w in (a_w, b_w):
        e = w.evidence or {}
        rules |= {r for r in [e.get("rule")] + list(e.get("joined_rules") or []) if r}
        if e.get("opening_wall"):
            ev["opening_wall"] = e["opening_wall"]
    if len(rules) > 1 or (rules and rules != {ev.get("rule")}):
        ev["joined_rules"] = sorted(rules)
    if "w4_jamb_stubs" in rules:
        ev["opening_wall"] = "w4_jamb_stubs"
    box = [min(a_w.box[0], b_w.box[0]), min(a_w.box[1], b_w.box[1]), max(a_w.box[2], b_w.box[2]),
           max(a_w.box[3], b_w.box[3])] if len(a_w.box or []) == 4 and len(b_w.box or []) == 4 else list(a_w.box or [])
    return dataclasses.replace(a_w, start=start, end=end, thickness=t, entity=entity, evidence=ev, box=box,
                               exterior=a_w.exterior or b_w.exterior)


def _rule(how: str) -> str:
    return "w13_join_opening" if "read on their line" in how else "w14_join_crossing" if "junction" in how \
        else "w13_join_touch"


class _Near:
    """The walls and openings near a place: a spatial index over the original walls (each mapped to the wall it is
    now part of) and over the openings' centres. A joined wall covers at most ``GAP_MAX_M`` between its pieces, so a
    query padded by half of it reaches every wall whose band covers the place."""

    def __init__(self, walls, openings):
        from shapely.geometry import Point, box
        from shapely.strtree import STRtree
        self.box = box
        self.cur = list(walls)                          # current wall of each original index (None: joined away)
        self.root = list(range(len(walls)))             # the original index whose slot holds the joined wall
        boxes = []
        for w in walls:
            xs, ys = (w.start[0], w.end[0]), (w.start[1], w.end[1])
            h = w.thickness / 2.0
            boxes.append(box(min(xs) - h, min(ys) - h, max(xs) + h, max(ys) + h))
        self.tree = STRtree(boxes) if boxes else None
        self.openings = [o for o in openings if not getattr(o, "virtual", False) and getattr(o, "center", None)]
        self.otree = STRtree([Point(o.center) for o in self.openings]) if self.openings else None

    def find(self, i: int) -> int:
        while self.root[i] != i:
            self.root[i] = self.root[self.root[i]]
            i = self.root[i]
        return i

    def walls_near(self, bounds, pad: float = GAP_MAX_M / 2.0 + 0.1) -> list:
        if self.tree is None:
            return []
        x0, y0, x1, y1 = bounds
        seen, out = set(), []
        for i in self.tree.query(self.box(x0 - pad, y0 - pad, x1 + pad, y1 + pad)):
            r = self.find(int(i))
            if r not in seen and self.cur[r] is not None:
                seen.add(r)
                out.append(self.cur[r])
        return out

    def openings_near(self, bounds, pad: float = 2.0) -> list:
        if self.otree is None:
            return []
        x0, y0, x1, y1 = bounds
        return [self.openings[int(i)] for i in self.otree.query(self.box(x0 - pad, y0 - pad, x1 + pad, y1 + pad))]


def _bounds(*ws):
    xs = [p[0] for w in ws for p in (w.start, w.end)]
    ys = [p[1] for w in ws for p in (w.start, w.end)]
    h = max(w.thickness for w in ws)
    return (min(xs) - h, min(ys) - h, max(xs) + h, max(ys) + h)


def _groups(walls: list, arcs: set) -> list[list[int]]:
    """The indices of the walls that may join, grouped by line: pieces within ``GAP_MAX_M`` of each other whose
    directions agree within twice ``ANGLE_DEG`` and whose ends lie within twice ``LATERAL_M`` of the other's line
    (looser than ``_pair``: a joined wall's line moves a little), linked into groups (pure)."""
    from shapely.geometry import box
    from shapely.strtree import STRtree
    n = len(walls)
    root = list(range(n))

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i
    frames = [_frame(w) for w in walls]
    boxes = []
    for w in walls:
        xs, ys = (w.start[0], w.end[0]), (w.start[1], w.end[1])
        boxes.append(box(min(xs) - GAP_MAX_M, min(ys) - GAP_MAX_M, max(xs) + GAP_MAX_M, max(ys) + GAP_MAX_M))
    tree = STRtree(boxes) if boxes else None
    cos_min = math.cos(math.radians(2 * ANGLE_DEG))
    for i, w in enumerate(walls):
        if frames[i] is None:
            continue
        a, u, _L = frames[i]
        for j in tree.query(boxes[i]):
            j = int(j)
            if j <= i or frames[j] is None:
                continue
            v = frames[j][1]
            if abs(u[0] * v[0] + u[1] * v[1]) < cos_min:
                continue
            o = walls[j]
            if max(abs(_proj(a, u, o.start)[1]), abs(_proj(a, u, o.end)[1])) > 2 * LATERAL_M:
                continue
            root[find(j)] = find(i)
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return [g for g in groups.values() if len(g) > 1]


def join_collinear(walls: list, openings: list, notes: Optional[list] = None, where: str = "",
                   decisions=None) -> list:
    """The walls with every pair of collinear pieces of one wall joined (the module docstring), repeated until none
    is left; one page note per join and one ``wall_join`` decision record per join and per near miss. Each group of
    pieces on one line is joined in one pass ordered along the line; the order of the walls is kept (a joined wall takes
    the place of its first piece)."""
    walls = list(walls)
    if len(walls) < 2:
        return walls
    arcs = arc_facets(walls)
    near = _Near(walls, openings)
    groups = _groups(walls, arcs)
    kept_seen = set()
    changed = True
    while changed:
        changed = False
        for g in groups:
            ids = sorted({near.find(i) for i in g if near.cur[near.find(i)] is not None})
            if len(ids) < 2:
                continue
            a0, u0, _L = _frame(walls[g[0]])
            ids.sort(key=lambda r: min(_proj(a0, u0, near.cur[r].start)[0], _proj(a0, u0, near.cur[r].end)[0]))
            joined_any = True
            while joined_any:                           # the group's pieces in order along the line, joined in a pass
                joined_any = False
                for x in range(len(ids)):
                    for y in range(x + 1, len(ids)):
                        i, j = ids[x], ids[y]
                        wi, wj = near.cur[i], near.cur[j]
                        if (i in arcs or j in arcs) and _turn(wi, wj) is not None \
                                and abs(_turn(wi, wj)) >= ARC_TURN_DEG[0]:
                            continue                     # facets of a curved wall stay apart
                        bnd = _bounds(wi, wj)
                        how, kept = _pair(wi, wj, near.openings_near(bnd), near.walls_near(bnd))
                        if how is None:
                            key = (str(wi.entity), str(wj.entity))
                            if kept and key not in kept_seen and decisions is not None:
                                kept_seen.add(key)
                                _record(decisions, wi, wj, "x5_step_kept", "notation", kept)
                            continue
                        lo_, hi_ = (i, j) if i < j else (j, i)
                        first, second = (wi, wj) if i < j else (wj, wi)
                        new = _joined(first, second, how)
                        if notes is not None:
                            notes.append(f"{where}: walls {first.entity} and {second.entity} joined into one wall: "
                                         f"{how} (rule w13_join, round G2)")
                        if decisions is not None:
                            _record(decisions, first, second, _rule(how), "wall", how)
                        near.cur[lo_] = new
                        near.cur[hi_] = None
                        near.root[hi_] = lo_
                        if i in arcs or j in arcs:
                            arcs.add(lo_)
                        ids = [r for r in ids if r != hi_]
                        joined_any = changed = True
                        break
                    if joined_any:
                        break
    return [w for w in near.cur if w is not None]


def _record(decisions, a_w, b_w, rule: str, answer: str, reason: str) -> None:
    from wenart.ingest.generic import decisions as DEC
    pts = [a_w.start, a_w.end, b_w.start, b_w.end]
    a, u, _L = _frame(a_w)
    ss = sorted(pts, key=lambda p: _proj(a, u, p)[0])
    mid = ((ss[0][0] + ss[-1][0]) / 2.0, (ss[0][1] + ss[-1][1]) / 2.0)
    decisions.add_fill({"kind": DEC.KIND_WALL_JOIN, "id": f"join_{a_w.entity}|{b_w.entity}"[:120], "rule": rule,
                        "rule_answer": answer, "rule_confidence": DEC.rule_confidence(rule), "final_answer": None,
                        "decided_by": DEC.DECIDED_RULE, "reason": reason,
                        "features": {"dt": DEC._num(abs(a_w.thickness - b_w.thickness)),
                                     "length": DEC._num(math.dist(ss[0], ss[-1]))},
                        "place_page": [round(mid[0], 4), round(mid[1], 4)],
                        "line_page": [[round(ss[0][0], 4), round(ss[0][1], 4)], [round(ss[-1][0], 4),
                                                                                round(ss[-1][1], 4)]]})
