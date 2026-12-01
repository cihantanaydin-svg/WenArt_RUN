"""Collinear pieces of one wall joined again (round G2, G2-3, 1 Dec 2026; the bench's causes W13 / W14: a drawn wall
read as two or more walls of its own, split at an opening's edge or at a crossing wall, 176 extra pieces in 40
buildings before round G1, 249 in 55 after it).

What: ``join_collinear`` is the reader's last wall consolidation of a level (page metres, after every wall pass of the
core): two drawn walls are one wall when they lie on one axis (direction within ``ANGLE_DEG``, each end within
``LATERAL_M`` of the other's line), have one thickness within ``THICKNESS_M``, carry the same layer (the same role),
and are contiguous: they touch or overlap (within ``TOUCH_M``), or the stretch between them is spanned by an opening
read on their line (a door, window or doorless opening covering ``OPENING_COVER`` of it) or filled by a wall crossing
it (a junction). They are never joined across a thickness step (a real one over 3 cm, or the 1.1-3 cm steps the
truth convention keeps apart: ``THICKNESS_M`` is 1 cm, the convention's own merge tolerance), across walls of other
layers or roles, across a stretch that holds nothing (a passage, two walls on one line), or when either is inferred
(a bridge, an outline closure, a glazed facade) or was split on purpose (a thinner wall lining one face:
``corrected_by_ai``). The joined wall keeps the line, the extent of both, the openings on it (every one stays on its
band) and every junction (a crossing wall still crosses it). Every join is a ``wall_join`` record in the Milestone 14
decision log and a page note; a near miss kept apart by a 1-3 cm step is a record too.

Why: one drawn wall read as several walls is an extra wall in the reading and in the build; the gap reader joins the
pieces of one run only across the gaps it classified, and later passes leave pieces that touch. How: pure geometry.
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
CROSS_TOL_M = 0.02              # ... whose band covers the stretch within this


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
    wall crossing it (a junction); None for a stretch that holds nothing."""
    a, u, _L = frame
    half = max(a_w.thickness, b_w.thickness) / 2.0
    for o in openings:
        if getattr(o, "virtual", False) or not getattr(o, "center", None):
            continue
        s, d = _proj(a, u, o.center)
        if abs(d) <= half + 0.01 and lo - 0.05 <= s <= hi + 0.05:
            if min(hi, s + o.width / 2) - max(lo, s - o.width / 2) >= OPENING_COVER * (hi - lo):
                return f"the {o.kind} read on their line ({o.width:.2f} m)"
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
        if sc - th <= lo + CROSS_TOL_M and sc + th >= hi - CROSS_TOL_M and min(d0, d1) <= half and max(d0, d1) >= -half:
            return f"the wall {w.entity} crossing their line (a junction)"
    return None


def _pair(a_w, b_w, openings, walls) -> tuple[Optional[str], Optional[str]]:
    """``(how, kept)``: how two walls are one (None when they are not) and, for a near miss kept apart by a 1-3 cm
    thickness step, the reason (the record)."""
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


INSIDE_SHARE = 0.5              # a piece lying this share inside another wall's band is that wall read twice


def _inside_other(w, pair, walls) -> bool:
    """A piece lying ``INSIDE_SHARE`` or more inside the bands of the other walls (not the pair): wall material read
    twice (a face pair inside a thicker wall, a nub in a crossing wall), never joined into a wall of its own."""
    from shapely.ops import unary_union
    from wenart.ingest.generic import topology as TP
    poly = TP.wall_polygon(w)
    if poly.is_empty or poly.area <= 0:
        return False
    others = [TP.wall_polygon(o) for o in walls if o is not pair[0] and o is not pair[1]
              and TP.wall_polygon(o).intersects(poly)]
    if not others:
        return False
    return unary_union(others).intersection(poly).area >= INSIDE_SHARE * poly.area


def _joined(a_w, b_w, how: str):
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
    box = [min(a_w.box[0], b_w.box[0]), min(a_w.box[1], b_w.box[1]), max(a_w.box[2], b_w.box[2]),
           max(a_w.box[3], b_w.box[3])] if len(a_w.box or []) == 4 and len(b_w.box or []) == 4 else list(a_w.box or [])
    return dataclasses.replace(a_w, start=start, end=end, thickness=t, entity=entity, evidence=ev, box=box,
                               exterior=a_w.exterior or b_w.exterior)


def join_collinear(walls: list, openings: list, notes: Optional[list] = None, where: str = "",
                   decisions=None) -> list:
    """The walls with every pair of collinear pieces of one wall joined (the module docstring), repeated until none
    is left; one page note per join and one ``wall_join`` decision record per join and per near miss."""
    from wenart.ingest.generic import decisions as DEC
    out = list(walls)
    kept_seen = set()
    changed = True
    while changed:
        changed = False
        for i in range(len(out)):
            for j in range(i + 1, len(out)):
                how, kept = _pair(out[i], out[j], openings, out)
                if how is None:
                    key = (str(out[i].entity), str(out[j].entity))
                    if kept and key not in kept_seen and decisions is not None:
                        kept_seen.add(key)
                        _record(decisions, out[i], out[j], "x5_step_kept", "notation", kept)
                    continue
                new = _joined(out[i], out[j], how)
                if notes is not None:
                    notes.append(f"{where}: walls {out[i].entity} and {out[j].entity} joined into one wall: {how} "
                                 f"(rule w13_join, round G2)")
                if decisions is not None:
                    _record(decisions, out[i], out[j], "w13_join_opening" if "read on their line" in how else
                            "w14_join_crossing" if "crossing" in how else "w13_join_touch", "wall", how)
                out[i] = new
                del out[j]
                changed = True
                break
            if changed:
                break
    return out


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
