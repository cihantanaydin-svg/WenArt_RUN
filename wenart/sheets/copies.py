"""A storey drawn twice, and two storeys under one label (round S1, 6 Dec 2026).

What: ``lines(region)`` (the long drawn lines of a plan region, metres), ``coincidence(a, b)`` (how much of one plan's
lines lie on the other's, both ways, after the best shift), ``verdict(co)`` (``identical`` | ``revision`` |
``different``), ``judge(base, copies)`` (the records of the copies of one level) and ``split_storeys(plans, conflict,
warnings)`` (two plain plans with one label and two level marks a storey apart are two storeys).

Why: real14.dwg holds its whole drawing set twice, and every plan title carries its level mark in a bracket
('(+3.50) 1. KAT PLANI'). The mark was read as an alternative's name, so the second copy of each storey became an
alternative and the two terraces ('(+21.50) TERAS KAT PLANI', '(+24.00) TERAS KAT PLANI', one label) became one level
with three alternatives: 18 levels for a tower of 8 storeys and a roof. A storey drawn twice is one storey; two storeys
with one label are two.

How: the long straight strokes of a plan (``LINE_MIN_M`` and longer; on the layers the reader's vocabulary names as
walls when they carry ``WALL_LAYER_MIN_M`` of line, else on every layer; never a dimension, hatch, axis, cut-line or
frame entity, nor a layer that is sure to annotate: ``register.annotation_split``) are the plan's drawn walls. Two plans
are laid on each other by the shift most of their line ends agree on (a vote, 1 cm bins; both plans are drawn at one
scale and orientation on one sheet), and the share of one plan's line points (every ``SAMPLE_M``) within ``TOL_M`` of
the other's lines is the coincidence, taken both ways: ``a_on_b`` and ``b_on_a``.
- At least ``SAME_MIN`` both ways: the same drawing (``identical``). Lower: a revision (a wall moved, a room changed);
  the copy is still the same storey. Both are logged, listed in the sheets report and recorded on the level
  (``levels[].copies``); the building stage compares the walls the reader built (``wall_check``) and names the walls
  that differ in a ``plan_copies_differ`` conflict.
- Two level marks (the marks of the titles, ``titles.marks_of``) at least ``STOREY_GAP_M`` apart on plans of one label
  are two storeys, unless the plans' lines coincide at least ``SAME_MIN`` both ways (one drawing under two marks: one
  storey, a ``level_mark_conflict``, the first mark kept). Two marks less than a storey apart are one storey with a
  ``level_mark_conflict`` too. The lines are no measure of "another storey" alone: a stair house stands on the terrace,
  so the terrace plan and the roof plan above it share their walls (real14: 0.58 / 0.83).
Geometry comes only from the drawings; every copy, revision and split is logged and listed in the sheets report.
"""
from __future__ import annotations

import math
import re
from typing import Callable, Optional

import numpy as np

from wenart import building as B

LINE_MIN_M = 0.5            # a drawn wall line is at least this long (furniture, hatch and symbol strokes are shorter)
SAMPLE_M = 0.05             # line points every 5 cm
TOL_M = 0.08                # a point is on the other plan's lines within 8 cm
SAME_MIN = 0.97             # at least this both ways: the same drawing
DIFFERENT_MAX = 0.5         # under this in one direction: not the same drawing
MARK_TOL_M = 0.05           # two level marks within 5 cm are one mark
STOREY_GAP_M = 1.0          # two level marks less than this apart are one storey's (a storey is higher than a metre)
VOTE_A, VOTE_B = 400, 1500  # line ends sampled for the shift vote (plan A against plan B)
SHIFT_BIN_M = 0.01
WALL_LAYER_MIN_M = 20.0     # a plan whose wall-named layers carry this much line is read on those layers only
WALL_MIN_M = 0.5            # a built wall shorter than this is no evidence in the wall check
LISTED = 5                  # walls named in a ``plan_copies_differ`` conflict


# ------------------------------------------------------------------------------------------------------ the lines
def lines(region) -> np.ndarray:
    """``(n, 2, 2)`` array of the plan's long drawn lines (metres, the region's own frame), cached on the region.
    Empty for a raster region or one with no drawing unit."""
    cached = getattr(region, "_s1_lines", None)
    if cached is not None:
        return cached
    out = np.zeros((0, 2, 2))
    mpu = getattr(region, "metres_per_unit", None)
    if mpu and getattr(region, "kind", "drawing") != "raster" and getattr(region, "ents", None):
        from wenart.sheets import register as RG
        from wenart.sheets import units_check as UC

        try:
            _ann, sure = RG.annotation_split(region, mpu)
            skip = set(sure) | set(RG.enclosing_outlines(region, mpu)) | RG.cut_line_entities(region)
            axes = RG.axis_strokes(region)
        except Exception:  # noqa: BLE001 - a region whose annotation cannot be split keeps every entity
            skip, axes = set(), set()
        mine = []
        for e in region.ents:
            if e.id in skip or e.dim is not None or e.kind in ("DIMENSION", "HATCH"):
                continue
            for a, b, st in UC.segments(e.strokes):
                if getattr(st, "id", None) not in axes and math.dist(a, b) * mpu >= LINE_MIN_M:
                    mine.append((e.layer, ((a[0] * mpu, a[1] * mpu), (b[0] * mpu, b[1] * mpu))))
        walls = [seg for layer, seg in mine if RG._wall_layer(layer)]
        rows = walls if sum(math.dist(*s) for s in walls) >= WALL_LAYER_MIN_M else [seg for _l, seg in mine]
        if rows:
            out = np.array(rows, dtype=float)
    region._s1_lines = out
    return out


def sample(segs: np.ndarray, step: float = SAMPLE_M) -> np.ndarray:
    """Points every ``step`` metres along ``(n, 2, 2)`` segments (their ends included)."""
    if not len(segs):
        return np.zeros((0, 2))
    out = []
    for (x0, y0), (x1, y1) in segs:
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        t = np.linspace(0.0, 1.0, n + 1)
        out.append(np.stack([x0 + (x1 - x0) * t, y0 + (y1 - y0) * t], axis=1))
    return np.vstack(out)


def length_of(segs: np.ndarray) -> float:
    return float(np.hypot(segs[:, 1, 0] - segs[:, 0, 0], segs[:, 1, 1] - segs[:, 0, 1]).sum()) if len(segs) else 0.0


def best_shift(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """The shift (metres) that moves plan A's lines onto plan B's: the most voted difference between line ends of A
    and of B (1 cm bins, the 3 x 3 neighbours summed). (0, 0) when either has no line."""
    if not len(a) or not len(b):
        return 0.0, 0.0
    ea = a.reshape(-1, 2)
    eb = b.reshape(-1, 2)
    ea = ea[np.linspace(0, len(ea) - 1, min(len(ea), VOTE_A)).astype(int)]
    eb = eb[np.linspace(0, len(eb) - 1, min(len(eb), VOTE_B)).astype(int)]
    d = (eb[None, :, :] - ea[:, None, :]).reshape(-1, 2)
    k = np.round(d / SHIFT_BIN_M).astype(np.int64)
    uniq, counts = np.unique(k, axis=0, return_counts=True)
    votes = {(int(u[0]), int(u[1])): int(c) for u, c in zip(uniq, counts)}
    best, best_n = (0, 0), -1
    for (i, j), c in votes.items():
        if c * 9 < best_n:
            continue
        n = sum(votes.get((i + di, j + dj), 0) for di in (-1, 0, 1) for dj in (-1, 0, 1))
        if n > best_n or (n == best_n and abs(i) + abs(j) < abs(best[0]) + abs(best[1])):
            best, best_n = (i, j), n
    return best[0] * SHIFT_BIN_M, best[1] * SHIFT_BIN_M


def share(pts: np.ndarray, other: np.ndarray, tol: float = TOL_M) -> float:
    """The share of ``pts`` within ``tol`` of a point of ``other`` (``other`` sampled finely enough)."""
    if not len(pts) or not len(other):
        return 0.0
    from shapely import STRtree, points

    hit = STRtree(points(other)).query(points(pts), predicate="dwithin", distance=tol)
    return float(len(set(hit[0].tolist()))) / len(pts)


def coincide(la: np.ndarray, lb: np.ndarray, tol: float = TOL_M, shift: bool = True) -> dict:
    """``{"a_on_b", "b_on_a", "shift_m", "lines": (na, nb), "length_m": (la, lb)}`` for two sets of ``(n, 2, 2)``
    segments in metres (``shift``: A is first moved by the best shift onto B; else laid as it is)."""
    dx, dy = best_shift(la, lb) if shift else (0.0, 0.0)
    pa = sample(la + np.array([dx, dy]))
    pb = sample(lb)
    return {"a_on_b": round(share(pa, pb, tol), 3), "b_on_a": round(share(pb, pa, tol), 3),
            "shift_m": [round(dx, 3), round(dy, 3)], "lines": [len(la), len(lb)],
            "length_m": [round(length_of(la), 1), round(length_of(lb), 1)]}


def coincidence(a, b, tol: float = TOL_M) -> dict:
    """``coincide`` of two plan regions' drawn lines, cached on the first region."""
    cache = getattr(a, "_s1_pairs", None)
    if cache is None:
        cache = a._s1_pairs = {}
    if id(b) not in cache:
        cache[id(b)] = coincide(lines(a), lines(b), tol)
    return cache[id(b)]


def verdict(co: dict) -> str:
    """``identical`` (both ways at least ``SAME_MIN``), ``different`` (one way under ``DIFFERENT_MAX``) or ``revision``."""
    lo = min(co["a_on_b"], co["b_on_a"])
    if lo >= SAME_MIN:
        return "identical"
    return "different" if lo < DIFFERENT_MAX else "revision"


def coincidence_text(co: dict) -> str:
    return f"{co['a_on_b']:.2f} / {co['b_on_a']:.2f}"


# --------------------------------------------------------------------------------------------------- level marks
def mark_of(region) -> Optional[float]:
    """The one level mark of a plan's title (its first), or None."""
    from wenart.sheets import titles as T

    marks = T.marks_of((region.title or {}).get("text") if getattr(region, "title", None) else None)
    return marks[0] if marks else None


def mark_text(v: float) -> str:
    return f"{v:+.2f}"


def _rank_key(r) -> tuple:
    """Trust order of a plan region (``variants._rank``): CAD before PDF, then document, then reading order."""
    page = r.sheet.generic_page if getattr(r, "sheet", None) is not None else None
    cad = 0 if page is not None and page.source_kind == "dxf" else 1
    return (cad, r.file, int(re.sub(r"\D", "", r.id) or 0))


# --------------------------------------------------------------------------------------------- copies of one storey
def judge(base, copies: list, chosen_by: str = "trust order") -> list[dict]:
    """The record of every copy of a level's base plan: ``{"region", "a_on_b", "b_on_a", "verdict", "shift_m",
    "lines", "chosen_by"}`` (``a`` the base, ``b`` the copy; the lines of both drawn plans, not the built walls). A
    raster or unit-less plan has no lines: its record has verdict ``unmeasured``."""
    out = []
    for r in copies:
        if not len(lines(base)) or not len(lines(r)):
            out.append({"region": r.id, "verdict": "unmeasured", "chosen_by": chosen_by})
            continue
        co = coincidence(base, r)
        out.append({"region": r.id, "a_on_b": co["a_on_b"], "b_on_a": co["b_on_a"], "verdict": verdict(co),
                    "shift_m": co["shift_m"], "lines": co["lines"], "base": base.id, "chosen_by": chosen_by})
    return out


def copy_text(level_id: str, rec: dict) -> str:
    """The log line of one copy record."""
    if rec["verdict"] == "unmeasured":
        return f"plan_copy: {rec['region']} is a copy of {level_id} (not measured: no drawn lines)"
    if rec["verdict"] == "identical":
        return (f"plan_copy: identical: {rec['region']} is {rec['base']} drawn again (level {level_id}; lines coincide "
                f"{rec['a_on_b']:.2f} / {rec['b_on_a']:.2f})")
    if rec["verdict"] == "different":
        return (f"plan_copy: different: {rec['region']} carries the label of {rec['base']} (level {level_id}) but the "
                f"lines coincide only {rec['a_on_b']:.2f} / {rec['b_on_a']:.2f}; it may be another storey with the same "
                f"label (review); {rec['base']} is read (chosen by {rec['chosen_by']})")
    return (f"plan_copy: revision: {rec['region']} is {rec['base']} drawn again with differences (level {level_id}; lines "
            f"coincide {rec['a_on_b']:.2f} / {rec['b_on_a']:.2f}); {rec['base']} is read (chosen by "
            f"{rec['chosen_by']}); the brief's plan_copies may name the other")


def wall_check(master: list, copy: list) -> dict:
    """The building-stage measure (pure): the walls of the base level and of its copy, each ``(start, end)`` in the
    building frame (metres), laid on each other by the best shift. ``{"a_on_b", "b_on_a", "shift_m", "verdict",
    "only_base": [(length, start, end)], "only_copy": [...]}`` where ``only_*`` are the longest walls at least
    ``WALL_MIN_M`` long of which under ``DIFFERENT_MAX`` lie on the other's walls (up to ``LISTED``), with the total
    length of all of them in ``only_*_m``."""
    la = np.array([[s, e] for s, e in master], dtype=float).reshape(-1, 2, 2)
    lb = np.array([[s, e] for s, e in copy], dtype=float).reshape(-1, 2, 2)
    co = coincide(la, lb)
    co["verdict"] = verdict(co)
    dx, dy = co["shift_m"]

    def off(segs: np.ndarray, other: np.ndarray, move: np.ndarray) -> list:
        pts_other = sample(other)
        res = []
        for seg in segs + move:
            length = float(math.hypot(*(seg[1] - seg[0])))
            if length < WALL_MIN_M:
                continue
            if share(sample(seg[None]), pts_other) < DIFFERENT_MAX:
                res.append((round(length, 2), [round(float(v), 3) for v in seg[0]], [round(float(v), 3) for v in seg[1]]))
        return sorted(res, reverse=True)

    only_base = off(la, lb, np.array([dx, dy]))
    only_copy = off(lb, la, np.array([-dx, -dy]))
    co["only_base"], co["only_copy"] = only_base[:LISTED], only_copy[:LISTED]
    co["only_base_m"], co["only_copy_m"] = round(sum(w[0] for w in only_base), 2), round(sum(w[0] for w in only_copy), 2)
    co["only_base_n"], co["only_copy_n"] = len(only_base), len(only_copy)
    return co


# ------------------------------------------------------------------------------------------- two storeys, one label
def _clusters(group: list, conflict: Callable, records: list) -> list[list]:
    """The plans of one level order grouped by storey: plans whose marks lie within ``MARK_TOL_M`` are one storey; two
    marks less than ``STOREY_GAP_M`` apart, or whose plans' lines coincide (at least ``SAME_MIN`` both ways), are one
    storey with two marks (a ``level_mark_conflict``, the first in trust order keeps its mark). Clusters by mark."""
    clusters: list[list] = []
    for r in sorted(group, key=lambda r: (mark_of(r), _rank_key(r))):
        for cl in clusters:
            if abs(mark_of(cl[0]) - mark_of(r)) <= MARK_TOL_M:
                cl.append(r)
                break
        else:
            clusters.append([r])
    merged = True
    while merged and len(clusters) > 1:
        merged = False
        for k in range(len(clusters) - 1):
            lo, hi = clusters[k], clusters[k + 1]
            a, b = sorted(lo, key=_rank_key)[0], sorted(hi, key=_rank_key)[0]
            gap = abs(mark_of(b) - mark_of(a))
            co = coincidence(a, b)
            if gap >= STOREY_GAP_M and verdict(co) != "identical":
                continue
            why = (f"the marks are {gap:.2f} m apart, less than a storey ({STOREY_GAP_M:.1f} m)" if gap < STOREY_GAP_M
                   else f"their drawn lines coincide {coincidence_text(co)}")
            keep = sorted(lo + hi, key=_rank_key)[0]
            cid = conflict("level_mark_conflict", [a.id, b.id],
                           f"level {a.level['id']}: {a.id} is titled {mark_text(mark_of(a))} and {b.id} "
                           f"{mark_text(mark_of(b))}: {why}, so one storey with two level marks",
                           f"one storey; the mark of {keep.id} ({mark_text(mark_of(keep))}) is kept, the other plan is "
                           f"its copy")
            for r in (a, b):
                r.conflicts.append(cid)
            records.append({"kind": "level_mark_conflict", "level": a.level["id"], "regions": [a.id, b.id],
                            "marks": [mark_of(a), mark_of(b)], "coincidence": co, "why": why})
            clusters[k:k + 2] = [lo + hi]
            merged = True
            break
    return clusters


def split_storeys(plans: list, conflict: Callable, warnings: list, needs_review: Optional[list] = None) -> list[dict]:
    """Plain plans of one level order with two level marks at least a storey apart are two storeys, unless their lines
    coincide (``_clusters``): the lowest mark keeps the level, the next stands one order above, each labelled with
    its mark ('Teras Katı (+24.00)'; ``level["split_from"]``, ``level["mark"]``); every other plan of a mark follows
    its storey. Only above the top level of the project can a storey be added without moving the storeys above it
    (the section's storey names and the typical copies count from them): below the top, the plans of the other marks
    stay alternatives named by their marks (``region.mark_alternative``), listed. Returns the records (logged in the
    sheets report; the coincidences are measured on the plans' drawn lines, not on the walls: a stair house stands on
    the terrace, so the terrace plan and the roof plan above it share walls). A split is decided by the marks, a rule
    (``decided_by: rule``; its ``margin`` is the smallest distance of a pair's lower coincidence under ``SAME_MIN``, its
    ``mark_gap_m`` the smallest gap of the marks); where neither direction of a pair reaches ``SAME_MIN`` (neither plan
    repeats the other: a plan above may legitimately show a part of the one below, so one direction near 1 is not
    in doubt) the split is listed in ``needs_review`` for the user's eye (``needs_review``: the sheets stage's list)."""
    from wenart.sheets import titles as T

    records: list[dict] = []
    by_order: dict[int, list] = {}
    for r in plans:
        if r.level is not None and r.use == "read" and r.cls != "furniture_plan" and r.title \
                and T.alternative_of(r.title["text"]) is None and mark_of(r) is not None \
                and not (r.level or {}).get("typical"):
            by_order.setdefault(r.level["order"], []).append(r)
    top = max((r.level["order"] for r in plans if r.level is not None and r.use == "read"), default=0)
    for order in sorted(by_order):
        group = by_order[order]
        if len({round(mark_of(r) / MARK_TOL_M) for r in group}) < 2:
            continue
        clusters = _clusters(group, conflict, records)
        if len(clusters) < 2:
            continue
        clusters.sort(key=lambda cl: mark_of(sorted(cl, key=_rank_key)[0]))
        base_id = B.level_id(order)
        label = group[0].level["label"]
        marks = [mark_of(sorted(cl, key=_rank_key)[0]) for cl in clusters]
        cos = [coincidence(sorted(a, key=_rank_key)[0], sorted(b, key=_rank_key)[0])
               for a, b in zip(clusters, clusters[1:])]
        lens = "; ".join(f"{mark_text(marks[k])} on {mark_text(marks[k + 1])} {coincidence_text(co)}"
                         for k, co in enumerate(cos))
        if order != top:
            for cl in clusters[1:]:
                for r in cl:
                    r.mark_alternative = mark_text(mark_of(sorted(cl, key=_rank_key)[0]))
            cid = conflict("level_mark_conflict", [r.id for cl in clusters for r in cl],
                           f"level {base_id}: plans {', '.join(r.id for r in group)} carry {len(marks)} level marks "
                           f"({', '.join(mark_text(m) for m in marks)}; lines coincide {lens}), but storeys stand above "
                           f"it, so no storey is added",
                           f"the plan at {mark_text(marks[0])} is the level; the others stay alternatives named by their "
                           f"marks (review)")
            for r in group:
                r.conflicts.append(cid)
            records.append({"kind": "level_mark_alternatives", "level": base_id, "regions": [r.id for r in group],
                            "marks": marks, "coincidence": cos})
            continue
        for k, cl in enumerate(clusters):
            for r in cl:
                r.level.update({"order": order + k, "id": B.level_id(order + k),
                                "label": f"{label} ({mark_text(marks[k])})", "split_from": base_id, "mark": marks[k]})
        names = ", ".join(f"{B.level_id(order + k)} {sorted(cl, key=_rank_key)[0].id} ({mark_text(marks[k])})"
                          for k, cl in enumerate(clusters))
        warnings.append(f"level {base_id} '{label}': {len(group)} plans with {len(marks)} level marks at least a storey "
                        f"apart whose lines do not coincide ({lens}) are {len(marks)} storeys, ordered by their marks: "
                        f"{names}")
        margin = round(min(SAME_MIN - min(co["a_on_b"], co["b_on_a"]) for co in cos), 2)
        records.append({"kind": "storeys_split", "level": base_id, "regions": [r.id for r in group], "marks": marks,
                        "levels": [B.level_id(order + k) for k in range(len(clusters))], "coincidence": cos,
                        "decided_by": "rule", "margin": margin,
                        "mark_gap_m": round(min(b - a for a, b in zip(marks, marks[1:])), 2)})
        unclear = [k for k, co in enumerate(cos) if max(co["a_on_b"], co["b_on_a"]) < SAME_MIN]
        if unclear and needs_review is not None:
            first = sorted(clusters[0], key=_rank_key)[0]
            needs_review.append({"region": first.id, "file": first.file,
                                 "reason": f"level {base_id} '{label}' was split into {len(marks)} storeys by the marks "
                                           f"({', '.join(mark_text(m) for m in marks)}) while neither plan repeats the "
                                           f"other ({lens}): check that these are {len(marks)} storeys and not one "
                                           f"storey drawn in two versions"})
    return records
