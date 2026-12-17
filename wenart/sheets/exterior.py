"""Exterior evidence (docs/milestone10.md §3.1 item 8): the roof type, facade materials, openings seen from outside,
the site and the north arrow.

What: ``exterior(top_plan, section, elevations, sites, reference_outline, heights, conflict, warnings) -> dict``,
the ``exterior`` block of ``sheets.json``.

Why: the builder (track E) needs the roof type, outline and break line, and the facade only where a drawing says
it; everything else is ``assumed`` later and listed.

How:
- roof from the top plan's roof lines: a closed outline around everything else of the plan (``register.roof_outlines``)
  and a closed outline inside it covering >= 30 % of it (the line where the slope changes) mean a **mansard**
  (``type_source: plan_roof_lines``); the break line is compared with the section's slope change (a difference is a
  warning). Without plan lines a roof plan whose slope texts all give one slope (real06, 24 Oct 2026: ``EĞİM%33``
  ten times, with hip lines) is a **hip** roof at that slope (``type_source: roof_plan``; the pitch goes first in
  ``pitches_deg``); else the section's profile decides: one slope per side ``gable`` (the hip/gable choice across
  the section is assumed), two slopes per side ``gambrel``, no slope and a slab on top ``flat``;
- 27 Oct 2026: the roofs a roof plan draws (``roof_plan_outline``, ``roof.plan_outline`` in the roof plan's own
  metres): the eaves loop the hip and valley lines end on, the drawn wall line inside it (the overhang), and every
  other roof drawn beside it (a lower roof over a veranda or a porch, a canopy); the building registers them on the
  top level's walls (``to_building.roof_outline_record``);
- facades: elevation regions (side from their title: GÜNEY / SOUTH / SÜD / SUD = south ...), materials from
  labels (``SIVA``, ``TAŞ KAPLAMA``, ``AHŞAP``, ``TUĞLA``, render, stone, timber, brick) and hatches; window- and
  door-sized rectangles counted per facade (positions along the facade);
- site plans: the plot (the largest closed outline), labelled areas (parking, garden, paving ...), trees (circles) and
  the north arrow (an ``N`` / ``K`` text: north points from the arrow's centre to it; ``north`` = the compass
  bearing of the drawing's +Y).
- Milestone 13 (docs/milestone13.md §13.2, track T6; CLAUDE.md vegetation rules): ``hedge_rows`` turns rows of tree
  symbols into hedges: >= ``HEDGE_MIN_COUNT`` circles of equal radius (within ``HEDGE_RADIUS_TOL_M``) at most
  ``HEDGE_MAX_RADIUS_M`` at a pitch <= ``HEDGE_PITCH_FACTOR`` x their diameter along a line or a gentle polyline
  (turns <= ``HEDGE_MAX_TURN_DEG`` between steps). ``site_of`` writes them as ``hedges`` (the building's
  ``site.hedges``: id, polyline, width, height by class, species null, inferred, the symbols as evidence); the
  symbols of a hedge are no longer single trees (real04: 101 symbols of r 0.359 m in four rows, 42 / 45 / 7 / 7,
  became 100 four-metre trees in Milestone 12).
"""
from __future__ import annotations

import bisect
import math
import re
from typing import Callable, Optional

from shapely.geometry import Point, Polygon

from wenart.sheets import register as RG
from wenart.sheets import titles as T
from wenart.sheets import units_check as UC

BREAK_MIN_SHARE = 0.30
SIDE_WORDS = [
    ("south", r"\bGUNEY\b|\bSOUTH\b|\bSUD\b|\bSUED\b"), ("north", r"\bKUZEY\b|\bNORTH\b|\bNORD\b"),
    ("east", r"\bDOGU\b|\bEAST\b|\bOST\b|\bEST\b"), ("west", r"\bBATI\b|\bWEST\b|\bOUEST\b"),
    ("front", r"\bON\b|\bFRONT\b|\bVORDER"), ("back", r"\bARKA\b|\bBACK\b|\bREAR\b|\bRUECK|\bRUCK"),
    ("left", r"\bSOL\b|\bLEFT\b"), ("right", r"\bSAG\b|\bRIGHT\b"),
]
MATERIAL_WORDS = [
    ("stone_cladding", r"\bTAS KAPLAMA\b|\bTAS\b|\bSTONE\b|\bNATURSTEIN\b|\bPIERRE\b"),
    ("wood_cladding", r"\bAHSAP\b|\bTIMBER\b|\bWOOD\b|\bHOLZ\b|\bBOIS\b"),
    ("brick", r"\bTUGLA\b|\bBRICK\b|\bKLINKER\b|\bBRIQUE\b"),
    ("render", r"\bSIVA\b|\bRENDER\b|\bPUTZ\b|\bENDUIT\b|\bSTUCCO\b"),
    ("fibre_cement", r"\bKOMPOZIT\b|\bFIBRE CEMENT\b|\bFIBER CEMENT\b"),
]
# Roof coverings named on an elevation or roof plan (exterior vocabulary slugs, never a colour).
COVERING_WORDS = [
    ("concrete_tiles", r"\bBETON KIREMIT\b|\bCONCRETE TILES?\b|\bBETONDACHSTEIN\b|\bTUILES? BETON\b"),
    ("clay_tiles", r"\bKIREMIT\b|\bCLAY TILES?\b|\bROOF TILES?\b|\bDACHZIEGEL\b|\bZIEGEL\b|\bTUILES?\b"),
    ("slate", r"\bARDUAZ\b|\bSLATE\b|\bSCHIEFER\b|\bARDOISE\b"),
    ("standing_seam", r"\bTRAPEZ\b|\bSTANDING SEAM\b|\bSTEHFALZ\b|\bJOINT DEBOUT\b"),
    ("green_roof", r"\bYESIL CATI\b|\bGREEN ROOF\b|\bGRUNDACH\b|\bGRUENDACH\b|\bTOITURE VEGETALE\b"),
]
TREE_BLOCK_RE = re.compile(r"AGAC|TREE|BAUM|ARBRE|ARBOL")

# Milestone 13 (T6): the hedge-row detector lives in wenart.blender.vegetation (pure, no shapely: the Blender build
# runs it too); the sheets stage re-exports it so ``hedge_rows`` is the sheets API (docs/milestone13.md §13.2).
from wenart.blender.vegetation import (HEDGE_CLASS_RADIUS_M, HEDGE_HEIGHT_M, HEDGE_MAX_RADIUS_M,  # noqa: E402,F401
                                       HEDGE_MAX_TURN_DEG, HEDGE_MIN_COUNT, HEDGE_PITCH_FACTOR,
                                       HEDGE_RADIUS_TOL_M, HEDGE_SIMPLIFY_M, hedge_height_class, hedge_rows)


def hedge_records(trees: list, region_id: Optional[str] = None) -> tuple[list[dict], list]:
    """``(hedges, single_trees)`` of the sheets reader's tree list (pure): the hedges of ``hedge_rows`` as
    ``site.hedges`` records (``id``, ``polyline``, ``width_m``, ``height_m``, ``height_class``, ``species`` null,
    ``inferred`` true, ``evidence`` = the symbols' evidence with ``rule: site_hedge_symbol``, ``symbol_count``,
    ``pitch_m``) and the trees that are in no row."""
    rows = hedge_rows(trees)
    taken = set()
    hedges = []
    for k, row in enumerate(rows):
        ev = []
        for i in row["symbol_indices"]:
            taken.add(i)
            for e in (trees[i].get("evidence") or [])[:1]:
                ev.append(dict(e, rule="site_hedge_symbol"))
        hedges.append({"id": f"hedge_{k + 1:03d}", "polyline": row["polyline"], "width_m": row["width_m"],
                       "height_m": row["height_m"], "height_class": row["height_class"], "species": None,
                       "inferred": True, "symbol_count": row["count"], "pitch_m": row["pitch_m"],
                       "length_m": row["length_m"], "symbol_ids": row["symbol_ids"], "evidence": ev,
                       "reason": f"{row['count']} tree symbols of radius {row['radius_m']:.2f} m at a pitch of "
                                 f"{row['pitch_m']:.2f} m in one row: a {row['height_class']} hedge "
                                 f"{row['height_m']:.1f} m high (height assumed; species not drawn)"})
    singles = [t for i, t in enumerate(trees) if i not in taken]
    return hedges, singles
NORTH_BLOCK_RE = re.compile(r"KUZEY|NORTH|NORD")
PLOT_WALL_M = (0.05, 0.6)            # site plan: two closed rings this far apart inside the plot are a plot wall
WINDOW_M = ((0.4, 3.0), (0.4, 2.6))
DOOR_M = ((0.7, 3.0), (1.9, 2.8))
# 4 Nov 2026 (real10's elevations are loose LINEs): rectangles assembled from separate lines (``frame_rects``);
# 5 Nov 2026 (review of the R5 branch): runs of collinear pieces, wall piers, railings and grids, the left end
RECT_JOIN_M = 0.03                 # two line ends this close (metres) meet at a corner; collinear pieces this close chain
RUN_GAP_M = 0.06                   # collinear pieces this close chain into one run (a head broken at a 4 cm mullion)
RECT_SIDE_M = (0.3, 3.2)           # the sides of an opening-sized rectangle (metres)
RECT_AXIS_SHARE = 0.01             # a line this little off level or plumb (share of its length) is horizontal / vertical
RECT_SKIP_KINDS = ("HATCH", "DIMENSION")
OPENING_LAYER_ROLES = ("window", "door", "glass")
WALL_LAYER_ROLES = ("wall", "plaster", "structure")
RECT_OVERLAP_SHARE = 0.3           # a rectangle sharing more of its area with a larger one kept is the same opening
RECT_INNER_SHARE = 0.7             # a frame's inner line runs this share of its side (a second frame line, a mullion)
RECT_PART_EMPTY_M = 0.12           # a part of a rectangle (between full-height inner lines) wider than this with
RECT_PART_LINE_M = 0.1             # ... no line of at least this length inside it is a wall pier, not glazing
PART_ALIKE_SHARE = 0.1            # parts of a rectangle this alike (or symmetric) are the leaves of one window
BAND_OVERSHOOT_M = 0.15            # head and sill running this far past both corners are band lines
BALUSTER_PITCH_M = 0.25            # posts closer than this are balusters
BOARD_MIN_ROWS = 2                 # this many evenly spaced full-width inner horizontals (real06: 2 board lines)
BOARD_DOUBLE_M = 0.05             # board joint lines this close are one joint
BOARD_PITCH_M = 0.35               # ... closer than this, with no inner vertical, are boards or siding
GRID_MIN_POSTS = 3                 # this many evenly spaced inner verticals and no inner horizontal: a railing grid
GRID_SPACING_SHARE = 0.2           # evenly spaced: every gap within this share of the mean gap
INNER_H_MIN_M = 0.2                # an inner horizontal piece at least this long (a sash, a transom) makes no grid
RAILING_PANEL_M = 1.3              # a panel lower than this standing on a slab line (overshooting both sides) ...
SLAB_OVERSHOOT_M = 0.3             # ... by at least this, with no inner horizontal, is a railing panel
SPANDREL_OVERLAP_M = 0.1           # a rectangle overlapping a larger kept one of its column this much vertically is a
#                                    spandrel piece between two windows
RAILING_BLOCK_RE = re.compile(r"KORKULUK|PARAPET|RAILING|BALUSTRAD|BALUSTER|GELAENDER|GELANDER|GARDE.?CORPS")
LEFT_END_WALL_M = 2.0              # the facade's left end: a wall line at least this long ...
LEFT_END_PLINTH_M = 0.6            # ... whose lower end reaches the ground line or this far below it (the plinth)
LEFT_END_MIN_M = 1.0               # never a line shorter than this
LEFT_END_ABOVE_M = 0.3             # a wall's foot may stand this far over the ground line (on its plinth)
LEFT_END_MEET_M = 0.05             # a horizontal line ending at or crossing a candidate within this meets it ...
LEFT_END_MEETS = 2                 # ... and a corner line of the facade has at least this many
GROUND_BELOW_M = 0.6               # a frame this far under the ground reference is neither at the ground nor dropped
LEFT_END_OUTLINE_M = 2.0           # a closed outline standing on the ground at least this wide is the wall outline


def _railing_block(e) -> bool:
    names = [e.block or ""] + [st.block or "" for st in e.strokes[:1]]
    return any(RAILING_BLOCK_RE.search(T.fold(n)) for n in names if n)


def _runs(pieces: list, gap: float, across_tol: float) -> list:
    """Collinear pieces ``(lo, hi, across, entity, on opening layer, stroke key)`` chained into runs where they meet,
    overlap or stop within ``gap`` of each other (a head or sill drawn as one piece per leaf, broken at the mullions;
    real10 r3: leaf heads 4 cm apart); pieces on one line lie within ``across_tol`` across. Returns ``(lo, hi, across,
    entities, on opening layer, joints, pieces)``; the joints are the inner piece ends (the mullion positions)."""
    lines: list[list] = []
    for p in sorted(pieces, key=lambda p: p[2]):
        if lines and p[2] - lines[-1][0][2] <= across_tol:
            lines[-1].append(p)
        else:
            lines.append([p])
    out = []
    for line in lines:
        across = sum(p[2] for p in line) / len(line)
        cur = None
        for p in sorted(line, key=lambda p: p[0]):
            if cur is not None and p[0] <= cur[1] + gap:
                if p[0] > cur[0] + across_tol:
                    cur[5].append(p[0])
                cur[1] = max(cur[1], p[1])
                cur[3].append(p[3])
                cur[4] = cur[4] or p[4]
                cur[6].append(p)
            else:
                if cur is not None:
                    out.append(tuple(cur))
                cur = [p[0], p[1], across, [p[3]], p[4], [], [p]]
        if cur is not None:
            out.append(tuple(cur))
    return out


def frame_rects(ents: list, mpu: float, ground: Optional[float] = None) -> list[dict]:
    """Axis-aligned rectangles drawn by straight pieces (a closed outline's edges, a polyline's, or separate LINEs),
    each side ``RECT_SIDE_M`` long: ``{"box" (source units), "entity" (a side's entity), "entities", "sides" (the
    entities of the left, right, bottom and top sides), "assembled": True, "opening_layer", "framed", "inner",
    "why_not" (why it is no opening, or None)}``.

    What / why (4 Nov 2026, real10: its four elevations are 25,000-57,000 LINE entities, no polyline and no block, so
    the elevation reader saw no window; user's goal "some AI or something else to give the feedbacks by itself instead
    of me" needs the elevation's windows to compare with the plans; 5 Nov 2026 review: multi-leaf windows, band
    lines, railings). How: two parallel pieces whose ends lie level within ``RECT_JOIN_M`` (two vertical frame sides
    from the same bottom to the same top), with a perpendicular run covering each pair of ends (a run chains collinear
    pieces meeting within ``RECT_JOIN_M``: a head drawn per leaf; it meets the corner or runs on: a sill or band line).
    Both ways round. A rectangle is a frame when one stroke draws three or four of its sides (a closed outline, a
    door's three-sided outline on the ground) or when an inner line runs most of a side (a second frame line, a
    mullion). It is no opening (``why_not``) when a part between its full-height inner lines is empty (it spans a wall
    pier: a band line pairing the frames of two windows), when its inner lines are only evenly spaced verticals (a
    railing's posts), when it is a low panel standing on a slab line, or when a railing block draws it (its name:
    ``RAILING_BLOCK_RE``). The pieces are indexed on a grid of ``RECT_JOIN_M`` cells: 50,000 lines take well under a
    second. The layer is not required (real10 draws its window frames on layer 0)."""
    from wenart.ingest.generic import layer_names as LN

    if not mpu:
        return []
    tol = RECT_JOIN_M / mpu
    lo, hi = RECT_SIDE_M[0] / mpu - tol, RECT_SIDE_M[1] / mpu + tol
    hs, vs = [], []                    # (along_lo, along_hi, across, entity, on opening layer, stroke key)
    for e in ents:
        if e.kind in RECT_SKIP_KINDS or _railing_block(e):
            continue
        on_layer = LN.layer_role(e.layer) in OPENING_LAYER_ROLES
        for a, b, st in UC.segments(e.strokes):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            if length < RECT_PART_LINE_M / mpu:
                continue
            skey = (e.id, st.id)
            if abs(dy) <= RECT_AXIS_SHARE * length:
                hs.append((min(a[0], b[0]), max(a[0], b[0]), (a[1] + b[1]) / 2.0, e.id, on_layer, skey))
            elif abs(dx) <= RECT_AXIS_SHARE * length:
                vs.append((min(a[1], b[1]), max(a[1], b[1]), (a[0] + b[0]) / 2.0, e.id, on_layer, skey))
    h_runs, v_runs = _runs(hs, RUN_GAP_M / mpu, tol), _runs(vs, RUN_GAP_M / mpu, tol)
    seen, out = {}, []
    for pieces, runs, swap in ((vs, h_runs, False), (hs, v_runs, True)):
        by_ends: dict = {}
        for p in pieces:
            if lo <= p[1] - p[0] <= hi:
                by_ends.setdefault((round(p[0] / tol), round(p[1] / tol)), []).append(p)
        by_across: dict = {}
        for c in runs:
            by_across.setdefault(round(c[2] / tol), []).append(c)

        def covered(at: float, s0: float, s1: float):
            k = round(at / tol)
            return next((c for d in (-1, 0, 1) for c in by_across.get(k + d, ())
                         if abs(c[2] - at) <= tol and c[0] - tol <= s0 and s1 <= c[1] + tol), None)

        for (k0, k1), group in by_ends.items():
            others = [p for d0 in (-1, 0, 1) for d1 in (-1, 0, 1) for p in by_ends.get((k0 + d0, k1 + d1), ())]
            for p in group:
                for q in others:
                    gap = q[2] - p[2]
                    if not lo <= gap <= hi or abs(q[0] - p[0]) > tol or abs(q[1] - p[1]) > tol:
                        continue
                    s0, s1 = (p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0
                    c0 = covered(s0, p[2], q[2])
                    c1 = covered(s1, p[2], q[2]) if c0 is not None else None
                    if c1 is None:
                        continue
                    box = (s0, p[2], s1, q[2]) if swap else (p[2], s0, q[2], s1)
                    key = tuple(round(v / tol) for v in box)
                    # the strokes drawing each side: the pair's pieces, and the pieces of each covering run that span
                    # that edge (a closed outline's edge chained with a band piece still counts for its outline)
                    side_strokes = [{p[5]}, {q[5]}, _edge_strokes(c0, p[2], q[2], tol),
                                    _edge_strokes(c1, p[2], q[2], tol)]
                    if key in seen:
                        old = seen[key]
                        for k in range(4):
                            old["side_strokes"][k] |= side_strokes[k]
                        continue
                    if swap:
                        sides = [c0[3][0], c1[3][0], p[3], q[3]]
                        band = 0.0
                    else:
                        sides = [p[3], q[3], c0[3][0], c1[3][0]]
                        # both covers running past both corners: head and sill are band lines
                        band = min(box[0] - c0[0], c0[1] - box[2], box[0] - c1[0], c1[1] - box[2])
                    rect = {"box": box, "entity": sides[2], "entities": sorted({p[3], q[3], *c0[3], *c1[3]}),
                            "sides": {"left": sides[0], "right": sides[1], "bottom": sides[2], "top": sides[3]},
                            "assembled": True, "opening_layer": any(x[4] for x in (p, q, c0, c1)),
                            "side_strokes": side_strokes, "band": band,
                            "overshoot": _overshoot(box, (None, None, c0, None) if not swap else (None,) * 4, swap)}
                    seen[key] = rect
                    out.append(rect)
    _judge(out, hs, vs, tol, mpu, ground)
    return out


def _edge_strokes(run, e0: float, e1: float, tol: float) -> set:
    """The stroke keys of a run's pieces that span the edge from ``e0`` to ``e1`` (within ``tol``)."""
    return {pc[5] for pc in run[6] if pc[0] <= e0 + tol and pc[1] >= e1 - tol}


def _overshoot(box, covers, swap) -> float:
    """How far the bottom run (``covers[2]``) reaches past the rectangle on both sides (the smaller of the two);
    0.0 when the rectangle was paired the other way round."""
    c = covers[2]
    if c is None:
        return 0.0
    return min(box[0] - c[0], c[1] - box[2])


def _parts(edges: list) -> list:
    return [(a, b) for a, b in zip(edges, edges[1:])]


def _alike(widths: list, share: float) -> bool:
    if not widths:
        return True
    mean = sum(widths) / len(widths)
    return all(abs(w - mean) <= share * mean for w in widths)


def _symmetric(widths: list, share: float) -> bool:
    return all(abs(a - b) <= share * max(a, b) for a, b in zip(widths, reversed(widths)))


def _judge(rects: list, hs: list, vs: list, tol: float, mpu: float, ground: Optional[float] = None) -> None:
    """Sets ``inner``, ``framed``, ``panelled`` and ``why_not`` of each rectangle (``frame_rects``).

    5 Nov 2026 (round 3 of the review): the parts between full-height inner lines decide between one window and a
    wall pier read across two windows: parts alike (within ``PART_ALIKE_SHARE``) or symmetric (0.61 / 0.70 / 0.61) are
    the leaves of one window; an empty part (no line inside, no head or sill piece of its own, no frame line across)
    is a pier when the rectangle's head and sill are band lines running past both corners and the part differs from
    the other parts' median, or when every other part is sashed. Evenly spaced posts are a railing only when low, as
    close as balusters or standing on a slab line; evenly spaced inner horizontals at board pitch with no inner vertical
    are siding (a panelled door when door-sized on the ground)."""
    v_sorted = sorted(vs, key=lambda v: v[2])
    h_sorted = sorted(hs, key=lambda h: h[2])
    v_keys = [v[2] for v in v_sorted]
    h_keys = [h[2] for h in h_sorted]

    def inside(lines, keys, a0, a1, s0, s1) -> list:
        return [ln for ln in lines[bisect.bisect_right(keys, a0 + tol):bisect.bisect_left(keys, a1 - tol)]
                if ln[0] >= s0 - tol and ln[1] <= s1 + tol]

    def edge_lines(y) -> list:
        return h_sorted[bisect.bisect_left(h_keys, y - tol):bisect.bisect_right(h_keys, y + tol)]

    for r in rects:
        x0, y0, x1, y1 = r["box"]
        w, h = x1 - x0, y1 - y0
        iv = inside(v_sorted, v_keys, x0, x1, y0, y1)
        ih = inside(h_sorted, h_keys, y0, y1, x0, x1)
        long_v = [ln for ln in iv if ln[1] - ln[0] >= RECT_INNER_SHARE * h]
        long_h = [ln for ln in ih if ln[1] - ln[0] >= RECT_INNER_SHARE * w]
        r["inner"] = bool(long_v or long_h)
        sides = r.pop("side_strokes")
        strokes = [k for side in sides for k in side]
        one = max((sum(1 for side in sides if k in side) for k in strokes), default=0)
        r["framed"] = one >= 3 or r["inner"]
        r["why_not"] = None
        r["panelled"] = False
        band = r.pop("band") * mpu
        overshoot = r.pop("overshoot") * mpu
        # parts between full-height inner verticals
        full = sorted({round(ln[2], 9) for ln in iv if ln[1] - ln[0] >= 0.9 * h})
        edges = [x0] + [x for x in full if x0 + tol < x < x1 - tol] + [x1]
        own_h = edge_lines(y0) + edge_lines(y1)
        parts, empty, sashed = [], [], []
        for a, b in _parts(edges):
            if (b - a) * mpu <= RECT_PART_EMPTY_M:
                continue                                   # a mullion's or a frame's thickness
            lines = any(a + tol < ln[2] < b - tol and ln[1] - ln[0] >= RECT_PART_LINE_M / mpu for ln in iv) or \
                any(ln[0] >= a - tol and ln[1] <= b + tol and ln[1] - ln[0] >= RECT_PART_LINE_M / mpu for ln in ih)
            own = any(abs(ln[0] - a) <= 2 * tol and abs(ln[1] - b) <= 2 * tol for ln in own_h)
            across = any(y0 + tol < ln[2] < y1 - tol and ln[0] <= a + tol and ln[1] >= b - tol for ln in ih)
            parts.append(b - a)
            if lines:
                sashed.append(b - a)
            if not (lines or own or across):
                empty.append(b - a)
        if empty and len(parts) > 1:
            median = sorted(parts)[len(parts) // 2]
            odd = [e for e in empty if abs(e - median) > PART_ALIKE_SHARE * median]
            if band >= BAND_OVERSHOOT_M and odd:
                r["why_not"] = f"spans a wall pier ({max(odd) * mpu:.2f} m between band lines, unlike its neighbours)"
            elif not (_alike(parts, PART_ALIKE_SHARE) or _symmetric(parts, PART_ALIKE_SHARE)) \
                    and len(sashed) == len(parts) - len(empty) and len(sashed) >= 2:
                r["why_not"] = f"spans a wall pier ({max(empty) * mpu:.2f} m with no line, between sashed parts)"
        if r["why_not"] is None:
            posts = sorted({round(ln[2], 9) for ln in long_v if x0 + tol < ln[2] < x1 - tol})
            inner_h = [ln for ln in ih if y0 + tol < ln[2] < y1 - tol and (ln[1] - ln[0]) * mpu >= INNER_H_MIN_M]
            if len(posts) >= GRID_MIN_POSTS and not inner_h:
                gaps = [b - a for a, b in zip([x0] + posts, posts + [x1])]
                mean = sum(gaps) / len(gaps)
                even = all(abs(g - mean) <= GRID_SPACING_SHARE * mean for g in gaps)
                # a slab line under it counts only below door height (a sliding door stands on the ground line)
                if even and (h * mpu < RAILING_PANEL_M or mean * mpu < BALUSTER_PITCH_M
                             or (overshoot >= SLAB_OVERSHOOT_M and h * mpu < DOOR_M[1][0])):
                    r["why_not"] = f"a railing grid ({len(posts)} evenly spaced posts, no rail or sash between)"
            if r["why_not"] is None and h * mpu < RAILING_PANEL_M and overshoot >= SLAB_OVERSHOOT_M \
                    and not inner_h:
                r["why_not"] = f"a railing panel ({h * mpu:.2f} m high standing on a slab line)"
        if r["why_not"] is None:
            # boards: evenly spaced full-width inner horizontals at board pitch, no inner vertical
            rows = []
            for y in sorted({round(ln[2], 9) for ln in long_h if y0 + tol < ln[2] < y1 - tol}):
                if rows and (y - rows[-1][-1]) * mpu <= BOARD_DOUBLE_M:
                    rows[-1].append(y)                     # a board joint drawn as two lines 2 cm apart
                else:
                    rows.append([y])
            rows = [sum(r_) / len(r_) for r_ in rows]
            if len(rows) >= BOARD_MIN_ROWS and not long_v:
                gaps = [b - a for a, b in zip([y0] + rows, rows + [y1])]
                mean = sum(gaps) / len(gaps)
                if mean * mpu < BOARD_PITCH_M and all(abs(g - mean) <= GRID_SPACING_SHARE * mean for g in gaps[1:-1]):
                    on_ground = ground is not None and abs(y0 - ground) * mpu <= 0.3
                    if on_ground and DOOR_M[1][0] <= h * mpu <= DOOR_M[1][1] and DOOR_M[0][0] <= w * mpu <= DOOR_M[0][1]:
                        r["panelled"] = True               # a panelled door
                        r["framed"] = True
                    else:
                        r["why_not"] = f"boards or siding ({len(rows)} rows {mean * mpu:.2f} m apart, no glazing bar)"
    # a rectangle inside a railing, a railing panel or boards is part of it (a sub-panel between two board lines)
    blockers = [r["box"] for r in rects if r["why_not"] and not r["why_not"].startswith("spans")]
    for r in rects:
        if r["why_not"]:
            continue
        b = r["box"]
        if any(o[0] - tol <= b[0] and o[1] - tol <= b[1] and b[2] <= o[2] + tol and b[3] <= o[3] + tol and o != b
               for o in blockers):
            r["why_not"] = "inside a railing or boards"


def outermost(cands: list, tol: float) -> list:
    """The candidates ``(kind, box, rect)`` not inside another, larger candidate's box (within ``tol``) and not
    covering more than ``RECT_OVERLAP_SHARE`` of their own area with a larger one kept: a window frame drawn as two or
    three nested rectangles, a door leaf inside its frame, or a glazed grid read as overlapping cells, is counted once
    (4 Nov 2026, real10). 5 Nov 2026: a candidate that overlaps a larger kept one of the same column by more than
    ``SPANDREL_OVERLAP_M`` vertically is a spandrel piece between two windows, dropped."""
    def area(b) -> float:
        return max(b[2] - b[0], 0.0) * max(b[3] - b[1], 0.0)

    def inside(a, b) -> bool:
        return (b[0] - tol <= a[0] and b[1] - tol <= a[1] and a[2] <= b[2] + tol and a[3] <= b[3] + tol
                and area(b) > area(a))

    def shared(a, b) -> float:
        return area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))

    unit_m = RECT_JOIN_M / tol if tol else 1.0            # metres per drawing unit

    def spandrel(c, k) -> bool:
        # two openings of one column never overlap in height: the smaller one is a spandrel or railing piece read
        # between them, with or without inner lines of its own (real10 r2: a 0.67 m piece over each balcony door)
        a, b = c[1], k[1]
        x_share = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) / max(min(a[2] - a[0], b[2] - b[0]), 1e-9)
        if x_share < 0.5:
            return False
        overlap = (min(a[3], b[3]) - max(a[1], b[1])) * unit_m
        # overlapping in height, or touching it while much smaller (a band piece between a window's head and the
        # next floor's sill; a fanlight over its door); equal cells of a glazed strip stay for ``drop_strips``
        return overlap > SPANDREL_OVERLAP_M or (overlap > -SPANDREL_OVERLAP_M and area(a) <= 0.5 * area(b))
    order = sorted(cands, key=lambda c: -area(c[1]))
    kept: list = []
    for c in order:
        if not any(inside(c[1], k[1]) or shared(c[1], k[1]) > RECT_OVERLAP_SHARE * area(c[1]) or spandrel(c, k)
                   for k in kept):
            kept.append(c)
    return sorted(kept, key=lambda c: (c[1][0], c[1][1]))


def facade_left_end(ents: list, ground: float, mpu: float, geometry_box) -> tuple[float, str]:
    """(x, rule) of the facade's left end as drawn (seen from outside), in source units (5 Nov 2026 review: a door
    jamb, a 0.10 m circle, a sheet frame and a level-mark leader had been taken). Candidates: vertical lines at least
    ``LEFT_END_MIN_M`` long whose foot lies between ``LEFT_END_PLINTH_M`` under the ground and ``LEFT_END_ABOVE_M`` over
    it, with at least ``LEFT_END_MEETS`` horizontal lines meeting them (a head, a sill, a band or the ground line
    ending at or crossing the line within 5 cm): a lone vertical is a leader or a dimension line. The leftmost of
    the candidates at least ``LEFT_END_WALL_M`` long (``wall_line`` on a wall layer, else ``standing_line``) and the
    closed outlines standing on the ground at least ``LEFT_END_OUTLINE_M`` wide (``outline``) wins; else the leftmost
    shorter candidate (``ground_line``); else the drawing's left edge (``geometry_box``). Lines and outlines as wide
    as the drawing less 1 m (the sheet frame), arcs and circles never count."""
    from wenart.ingest.generic import layer_names as LN

    g_tol = 0.05 / mpu
    meet = LEFT_END_MEET_M / mpu
    below, above = LEFT_END_PLINTH_M / mpu, LEFT_END_ABOVE_M / mpu
    frame_len = (geometry_box[2] - geometry_box[0]) - 1.0 / mpu
    outlines, verticals, horizontals = [], [], []
    for e in ents:
        if e.kind in RECT_SKIP_KINDS:
            continue
        wall = LN.layer_role(e.layer) in WALL_LAYER_ROLES
        for st in e.strokes:
            if st.arc is not None:
                continue
            if st.closed and len(st.pts) >= 4:
                b = st.bbox()
                if abs(b[1] - ground) <= g_tol and (b[2] - b[0]) * mpu >= LEFT_END_OUTLINE_M \
                        and (b[2] - b[0]) < frame_len:
                    outlines.append(b)
        for a, b, _st in UC.segments([st for st in e.strokes if st.arc is None]):
            dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
            if dx <= RECT_AXIS_SHARE * dy:
                low = min(a[1], b[1])
                if ground - below <= low <= ground + above and dy * mpu >= LEFT_END_MIN_M:
                    verticals.append(((a[0] + b[0]) / 2.0, low, max(a[1], b[1]), dy * mpu, wall))
            elif dy <= RECT_AXIS_SHARE * max(dx, 1e-12):
                horizontals.append((min(a[0], b[0]), max(a[0], b[0]), (a[1] + b[1]) / 2.0))
    hs = sorted(horizontals, key=lambda h: h[2])
    keys = [h[2] for h in hs]

    def meets(v) -> int:
        x, lo, hi = v[0], v[1], v[2]
        n = 0
        for h in hs[bisect.bisect_left(keys, lo - meet):bisect.bisect_right(keys, hi + meet)]:
            if h[0] - meet <= x <= h[1] + meet:
                n += 1
                if n >= LEFT_END_MEETS:
                    break
        return n

    cands = [v for v in verticals if meets(v) >= LEFT_END_MEETS]
    best = []
    long_ = [v for v in cands if v[3] >= LEFT_END_WALL_M]
    if long_:
        v = min(long_, key=lambda v: v[0])
        best.append((v[0], "wall_line" if v[4] else "standing_line"))
    if outlines:
        best.append((min(b[0] for b in outlines), "outline"))
    if best:
        return min(best, key=lambda t: t[0])
    if cands:
        return min(v[0] for v in cands), "ground_line"
    return geometry_box[0], "geometry_box"


def area_kind(label: str) -> Optional[str]:
    """What a site label names (``wenart.ingest.generic.labels.area_kind``: parking, garden, paving, pool, terrace;
    None = not a site word)."""
    from wenart.ingest.generic.labels import area_kind as kind_of
    return kind_of(label)


def side_of(title: Optional[str]) -> Optional[str]:
    """The side an elevation's title names (``$defs/side``), or None."""
    folded = T.fold(title or "")
    for side, pattern in SIDE_WORDS:
        if re.search(pattern, folded):
            return side
    return None


COMPASS_DEG = {"north": 0.0, "east": 90.0, "south": 180.0, "west": 270.0}
LOCAL_NORMAL_DEG = {"right": 0.0, "back": 90.0, "left": 180.0, "front": 270.0}     # ccw from +X


def normal_deg(side: Optional[str], north_deg: Optional[float]) -> Optional[float]:
    """The outward normal of a side in the building frame, degrees counter-clockwise from +X (None for ``all`` or a
    compass side without a north). ``north_deg`` = compass bearing of the building's +Y."""
    if side in LOCAL_NORMAL_DEG:
        return LOCAL_NORMAL_DEG[side]
    if side in COMPASS_DEG and north_deg is not None:
        return round((90.0 - (COMPASS_DEG[side] - north_deg)) % 360.0, 3) + 0.0
    return None


def view_bearing_deg(side: Optional[str], north_deg: Optional[float]) -> Optional[float]:
    """The direction the viewer of an elevation looks (towards the building), degrees counter-clockwise from +X."""
    n = normal_deg(side, north_deg)
    return None if n is None else round((n + 180.0) % 360.0, 3) + 0.0


def compass_of(normal: float, north_deg: float) -> tuple[str, float]:
    """(nearest compass side, compass bearing) of an outward normal given ccw from +X."""
    bearing = (north_deg + 90.0 - normal) % 360.0
    side = min(COMPASS_DEG, key=lambda k: min(abs(COMPASS_DEG[k] - bearing), 360.0 - abs(COMPASS_DEG[k] - bearing)))
    return side, round(bearing, 3) + 0.0


def _apply(tf: list, p) -> tuple[float, float]:
    return (round(tf[0] * p[0] + tf[1] * p[1] + tf[2], 4) + 0.0, round(tf[3] * p[0] + tf[4] * p[1] + tf[5], 4) + 0.0)


def _closed_pts(e) -> Optional[list]:
    if len(e.strokes) != 1 or not e.strokes[0].closed or len(e.strokes[0].pts) < 3:
        return None
    pts = list(e.strokes[0].pts)
    # 11 Oct 2026 (real04): a closed polyline whose last vertex repeats the first a little off (0.45 units on the
    # pools) closes into a tiny bow-tie that shapely calls invalid; the near-duplicate is dropped
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    diag = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
    if len(pts) > 3 and math.dist(pts[0], pts[-1]) <= 1e-3 * diag:
        pts = pts[:-1]
    return pts


def _ev(region, entity: Optional[str], rule: str, text: Optional[str] = None, confidence: float = 1.0) -> dict:
    ev = {"file": region.file, "page": region.sheet.page, "layer": None, "entity": entity, "method": "vector",
          "confidence": confidence, "rule": rule, "region_id": region.id}
    if text is not None:
        ev["text"] = text
    return ev


def roof_from_plan(top, warnings: list, section=None) -> Optional[dict]:
    """Roof outline and break line drawn on the top plan (building metres), or None."""
    if top is None or top.transform_to_building is None or not top.metres_per_unit:
        return None
    mpu = top.metres_per_unit
    ids = RG.roof_outlines(top, mpu)
    if not ids:
        return None
    outline_ent = next(e for e in top.ents if e.id == ids[0])
    pts = _closed_pts(outline_ent)
    if pts is None:
        return None
    opoly = Polygon(pts)
    inner = []
    for e in top.ents:
        if e is outline_ent:
            continue
        ip = _closed_pts(e)
        if ip is None or len(ip) < 4:
            continue
        poly = Polygon(ip)
        if poly.is_valid and opoly.contains(poly) and poly.area >= BREAK_MIN_SHARE * opoly.area:
            inner.append((poly.area, e, ip))
    # 20 Nov 2026 (R13, review R20-01 / BP-03): a sheet frame is never a roof; a break line stands inside the walls
    from wenart.sheets import roof_frame as RF
    why = RF.reject(top, mpu, outline_ent, opoly, [e for _a, e, _ip in inner])
    if why:
        warnings.append(f"roof: {why}")
        return None
    inner = [x for x in inner if RF.break_inside(top, mpu, outline_ent, x[1], Polygon(x[2]))]
    tf = top.transform_to_building
    out = {"outline": [list(_apply(tf, p)) for p in pts], "break_line": None, "type": None,
           "evidence": [_ev(top, outline_ent.id, "roof_outline")]}
    w = (opoly.bounds[2] - opoly.bounds[0]) * mpu
    h = (opoly.bounds[3] - opoly.bounds[1]) * mpu
    out["note"] = f"roof outline {w:.2f} x {h:.2f} m on {top.id}"
    if inner:
        _, e, ip = max(inner, key=lambda x: x[0])
        out["break_line"] = [list(_apply(tf, p)) for p in ip]
        out["type"] = "mansard"
        out["evidence"].append(_ev(top, e.id, "roof_break_line"))
        bb = Polygon(ip).bounds
        out["note"] += f"; closed line inside it {(bb[2] - bb[0]) * mpu:.2f} x {(bb[3] - bb[1]) * mpu:.2f} m " \
                       f"({e.id}): the slope changes there (mansard)"
        if section is not None and section.profile and len(section.profile) >= 4 and section.mpu:
            prof = section.profile
            change = (prof[-2][0] - prof[1][0]) * section.mpu
            widths = ((bb[2] - bb[0]) * mpu, (bb[3] - bb[1]) * mpu)
            nearest = min(widths, key=lambda v: abs(v - change))
            if abs(nearest - change) > 0.05:
                warnings.append(f"roof: the break line on {top.id} ({e.id}) is {nearest:.2f} m wide along the cut, the "
                                f"section's slope changes {change:.2f} m apart ({abs(nearest - change):.2f} m); both "
                                f"kept as drawn")
    return out


# 27 Nov 2026 (audit fix round 4, R07 a): the one shared slope pattern (``titles.SLOPE_PCT_RE``: the number before or
# after the word)
SLOPE_PCT_RE = T.SLOPE_PCT_RE
SAME_SLOPE_PCT = 1.0               # slope texts within this (per cent) give one slope
# 27 Nov 2026 (audit fix round 4b, defect 3: four gutter falls '%1 EĞİM' outvoted two '%35 EĞİM' and gave a hip roof at
# 0.6 degrees): a roof's pitch lies in this range (per cent); a fall for drainage (a gutter, a terrace, a pipe) or a
# ramp is no roof pitch, neither is a slope text written with or next to a drain or ramp word
ROOF_SLOPE_PCT = (10.0, 150.0)
DRAIN_WORD_RE = re.compile(r"\b(?:DERE|OLUK|BUZ|RAMPA|GIDER|SUZGEC|YAGMUR|DRAIN|GUTTER|RAMP|PIPE)\b")
DRAIN_REACH_H = 3.0                # a drain word this many text heights from a slope text stands next to it


def _drain_text(t, texts: list) -> bool:
    """A slope text written with a drain or ramp word, or with one in a text within ``DRAIN_REACH_H`` of its
    height (pure)."""
    if DRAIN_WORD_RE.search(T.fold(t.text or "")):
        return True
    reach = DRAIN_REACH_H * max(float(getattr(t, "height", 0.0) or 0.0), 1e-9)
    for o in texts:
        if o is t or not DRAIN_WORD_RE.search(T.fold(o.text or "")):
            continue
        if math.dist(o.point, t.point) <= reach + max(o.box[2] - o.box[0], t.box[2] - t.box[0]) / 2.0:
            return True
    return False


def plan_mark_conflict(key: str, m: dict, heights: dict, section, region, conflict: Callable) -> Optional[str]:
    """27 Nov 2026 (audit fix round 4b; real07: the roof plan's +8.65 replaced the section profile's 9.10, a vent or a
    chimney top, and nothing was listed; the section itself prints 'MAHYA KOTU +8.65'): a roof plan's ridge or eaves
    mark (``m``, ``roof_plan_marks``) that replaces the section's profile height by more than ``RIDGE_CONFLICT_M`` is a
    listed conflict (the roof plan's mark still wins: it is the main roof's own height). Returns the conflict id."""
    sec_roof = heights.get("roof") or {}
    was = sec_roof.get(f"{key}_z") if isinstance(sec_roof.get(f"{key}_z"), dict) else {}
    if was.get("value") is None or abs(float(was["value"]) - float(m["z"])) <= RIDGE_CONFLICT_M:
        return None
    same = [mm[0].text for mm in (getattr(section, "marks", None) or [])
            if len(mm) > 4 and isinstance(mm[4], dict) and mm[4].get("relative")
            and abs(float(mm[4]["value"]) - float(m["value"])) <= 0.005]
    regions = [getattr(region, "id", None)] + ([section.region.id] if section is not None
                                                and getattr(section, "region", None) is not None else [])
    return conflict("other", [r for r in regions if r],
                    f"roof {key}: the roof plan's mark {m['text']} gives z {float(m['z']):.2f}, the section's roof "
                    f"profile {float(was['value']):.2f} ({float(was['value']) - float(m['z']):+.2f} m)"
                    + (f"; the section prints the same mark ({same[0]}) itself" if same else ""),
                    f"the roof plan's mark wins (the main roof's {key}; the section's top may be a chimney, a vent or "
                    f"a stair house)")


def ground_floor_mark(plans: list, warnings: Optional[list] = None) -> tuple[float, str]:
    """27 Nov 2026 (audit fix round 4b): the relative mark at building z 0 when no section gives a datum: the ground
    floor plan's own floor mark (``levels.floor_mark``), else ±0.00 (assumed). Returns ``(mark, how)``; a plan whose
    marks cannot be read is logged (pure but for ``warnings``)."""
    from wenart.sheets import levels as LV
    gp = next((r for r in plans if (getattr(r, "level", None) or {}).get("order") == 0), None)
    if gp is not None:
        try:
            m0 = LV.floor_mark(gp)
        except Exception as exc:  # noqa: BLE001 - logged: ±0.00 is taken
            m0 = None
            if warnings is not None:
                warnings.append(f"the floor mark of the ground floor plan {gp.id} could not be read "
                                f"({type(exc).__name__}: {exc})")
        if m0 is not None:
            return float(m0), (f"the ground floor plan {gp.id}'s own floor mark {float(m0):+.2f} is building z 0 (the "
                               f"relative marks' frame)")
    return 0.0, "no ground floor mark either: ±0.00 is taken as building z 0 (assumed)"


def roof_from_roof_plan(roof_plans: list) -> Optional[dict]:
    """A hip roof from a roof plan with slope texts (>= 2, ``EĞİM%33``, ``%30 EĞİM``) and hip lines (>= 2) that
    run from the corners: ``{"type": "hip", "pitch_deg", "slope_pct", "evidence", "note"}``, or None.
    27 Nov 2026 (audit fix round 4, R07 b; a plan with '%30' over one block and '%33' over another gave up): slopes that
    differ give the main pitch the slope most texts give (ties: the steeper). 27 Nov 2026 (audit fix round 4b, defect 3
    and item 4): only roof pitches vote (``ROOF_SLOPE_PCT``; a drain or ramp text never), and when the roof plan's
    eaves loop is read (``roof_plan_outline``) only the texts inside it; the other slopes are listed in the note:
    one pitch per roof part is not built yet (the whole roof takes the main pitch; multi-part roofs are a later
    round)."""
    for r in roof_plans:
        slopes, left, bare = [], [], set()
        for t in r.texts:
            rd = T.slope_reading(t.text, roof=True)   # round 5b (R07 f): degrees and bare numbers too
            if rd is None:
                continue
            v = rd["pct"]
            if rd["form"] == "bare angle":
                # 28 Nov 2026 (fix-up, SECTIONS-7): a bare angle is a pitch only off a dimension layer and (below) only
                # inside the eaves loop
                if t.layer and DIM_LAYER_RE.search(T.fold(t.layer)):
                    left.append(f"'{t.text}' (an angle on a dimension layer)")
                    continue
                bare.add(id(t))
            if not ROOF_SLOPE_PCT[0] <= v <= ROOF_SLOPE_PCT[1]:
                left.append(f"'{t.text}' ({v:g} %, no roof pitch)")
            elif _drain_text(t, r.texts):
                left.append(f"'{t.text}' (a drain or ramp fall)")
            else:
                slopes.append((v, t))
        if len(slopes) < 2:
            continue
        if "hip_lines" not in (r.features or {}):
            # 27 Nov 2026 (audit fix round 4, R07 a): a roof plan its title classed has no hip count yet
            from wenart.sheets import classify as CL
            r.features = dict(r.features or {}, hip_lines=CL.hip_line_count(r))
        if r.features.get("hip_lines", 0) < 2:
            continue
        mpu = r.metres_per_unit or 0.0
        voting = slopes
        loop_rec = roof_plan_outline(r)[0] if mpu else None
        if loop_rec is not None and len(loop_rec.get("points") or []) >= 3:
            loop = Polygon(loop_rec["points"])
            x0, y0 = r.geometry_box[0], r.geometry_box[1]
            grown = loop.buffer(RIDGE_MARK_INSIDE_M) if loop.is_valid else None
            inside = [(v, t) for v, t in slopes if grown is not None and grown.contains(
                Point((t.point[0] - x0) * mpu, (t.point[1] - y0) * mpu))]
            if inside:
                ids = {id(t) for _v, t in inside}
                left += [f"'{t.text}' (outside the main roof's eaves loop)" for _v, t in slopes if id(t) not in ids]
                voting = inside
            elif bare:
                left += [f"'{t.text}' (a bare angle outside the main roof's eaves loop)" for _v, t in slopes
                         if id(t) in bare]
                voting = [(v, t) for v, t in slopes if id(t) not in bare]
        elif bare:
            left += [f"'{t.text}' (a bare angle and no eaves loop read)" for _v, t in slopes if id(t) in bare]
            voting = [(v, t) for v, t in slopes if id(t) not in bare]
        groups: list = []
        for v, t in sorted(voting, key=lambda x: x[0]):
            if groups and v - groups[-1][0][0] <= SAME_SLOPE_PCT:
                groups[-1].append((v, t))
            else:
                groups.append([(v, t)])
        if not groups:
            continue
        main = max(groups, key=lambda g: (len(g), g[0][0]))
        vals = sorted(v for v, _ in main)
        pct = vals[len(vals) // 2]
        pitch = math.degrees(math.atan(pct / 100.0))
        note = (f"{len(voting)} slope texts on {r.id} give {pct:g} % ({pitch:.1f} degrees), "
                f"{r.features.get('hip_lines')} hip lines: a hip roof")
        if len(groups) > 1:
            note = (f"{len(voting)} slope texts on {r.id} give {len(groups)} slopes ("
                    + ", ".join(f"{sorted(v for v, _ in g)[len(g) // 2]:g} % x {len(g)}" for g in groups)
                    + f"): the main roof takes {pct:g} % ({pitch:.1f} degrees, the slope most texts give); one pitch "
                      f"per roof part is not built yet (the whole roof takes it); {r.features.get('hip_lines')} hip "
                      f"lines: a hip roof")
        if left:
            note += "; not counted: " + ", ".join(left[:6]) + (f" and {len(left) - 6} more" if len(left) > 6 else "")
        return {"type": "hip", "pitch_deg": pitch, "slope_pct": pct,
                "evidence": [_ev(r, t.id, "roof_slope_text", text=t.text) for _, t in main[:3]],
                "note": note}
    return None


DIM_LAYER_RE = re.compile(r"DIM|OLCU|COTE|COTA|BEMASS")   # 28 Nov 2026 (fix-up, SECTIONS-7): dimension layers
RIDGE_MARK_INSIDE_M = 0.5          # 27 Nov 2026 (R07 c): a roof plan's mark this far inside its eaves loop is a ridge's
# 27 Nov 2026 (round 4b): a mark beside such a word (this many text heights) or inside a closed outline of this size on
# the roof is a stair house's, a lift room's, a chimney's or a tank's top, never the main ridge
ROOF_TOP_WORD_RE = re.compile(r"\b(?:MERDIVEN|MERD|ASANSOR|MAKINE|MAKINA|BACA|KULE|DEPO|DEPOSU|TANK|CHIMNEY|STAIR|"
                              r"LIFT|ELEVATOR|VENT|HAVALANDIRMA|KAPAK|HATCH)\b")
ROOF_TOP_WORD_REACH_H = 4.0
ROOF_TOP_BOX_M2 = (1.0, 40.0)
RIDGE_CONFLICT_M = 0.10            # a roof plan's ridge mark this far off the section's ridge is a listed conflict
ROOF_MARK_OVER_FLOOR_M = 1.8       # ... and a main roof's mark stands at least this far over the top storey's floor


def roof_plan_marks(region, plan_outline: Optional[dict], datum_rel: Optional[float]) -> Optional[dict]:
    """27 Nov 2026 (audit fix round 4, R07 c): the level marks a roof plan prints are the heights of the roof part they
    sit in: inside the main eaves loop farther than ``RIDGE_MARK_INSIDE_M`` from it a ridge's (the highest is the main
    ridge), on the loop its eaves'. Read in the building's height frame (the R01 frame: the printed value less the
    relative mark at building z 0, ``datum_rel``). Returns ``{"ridge": {...} | None, "eaves": {...} | None, "marks":
    [...]}`` (each with ``value`` the printed mark, ``z``, ``text``, ``entity``), or None without marks, a loop or a
    frame (pure)."""
    from shapely.geometry import Point
    if region is None or not plan_outline or not plan_outline.get("points") or datum_rel is None:
        return None
    mpu = region.metres_per_unit
    if not mpu:
        return None
    x0, y0 = region.geometry_box[0], region.geometry_box[1]
    loop = Polygon(plan_outline["points"])
    if not loop.is_valid or loop.area <= 0:
        return None
    others = []
    for o in plan_outline.get("others") or []:
        if len(o.get("points") or []) >= 3:
            g = Polygon(o["points"])
            if g.is_valid and g.area > 0:
                others.append(g)
    boxes = []                                        # small closed rectangles on the roof: a stair house, a lift room
    for st in region.strokes():
        pts = list(st.pts)
        if len(pts) >= 2 and math.dist(pts[0], pts[-1]) <= 1e-9:
            pts = pts[:-1]
        if not st.closed or len(pts) != 4 or st.fill is not None:
            continue                                  # a hip face's hatch (a triangle, a trapezoid) is no such box
        g = Polygon([((q[0] - x0) * mpu, (q[1] - y0) * mpu) for q in pts])
        if g.is_valid and ROOF_TOP_BOX_M2[0] <= g.area <= ROOF_TOP_BOX_M2[1] \
                and g.area >= 0.95 * g.minimum_rotated_rectangle.area and loop.contains(g.representative_point()):
            boxes.append(g)
    marks = []
    for t, rec in UC.mark_records(region.texts):
        if not rec.get("relative") or not re.search(r"[+±\-]\s*\d", str(t.text)):
            continue                                  # a signed relative mark only (a bare number may be a dimension)
        q = Point((t.point[0] - x0) * mpu, (t.point[1] - y0) * mpu)
        why_not = None
        reach = ROOF_TOP_WORD_REACH_H * max(float(getattr(t, "height", 0.0) or 0.0), 1e-9)
        if any(ROOF_TOP_WORD_RE.search(T.fold(o.text or "")) and math.dist(o.point, t.point) <= reach
               + max(o.box[2] - o.box[0], t.box[2] - t.box[0]) / 2.0 for o in region.texts):
            why_not = "beside a stair house, lift, chimney or tank word"
        elif any(g.contains(q) for g in others):
            why_not = "on a lower roof"
        elif any(g.contains(q) for g in boxes):
            why_not = "inside a small closed outline on the roof (a stair house, a lift room, a chimney)"
        marks.append({"value": round(float(rec["value"]), 3), "z": round(float(rec["value"]) - float(datum_rel), 3),
                      "text": t.text, "entity": t.id, "inside": bool(loop.contains(q)),
                      "edge_m": round(loop.exterior.distance(q), 3), "not_main": why_not})
    if not marks:
        return None
    # 27 Nov 2026 (audit fix round 4b): the main ridge is the highest mark inside the eaves loop that stands on no lower
    # roof, in no small closed outline and beside no stair house, lift, chimney or tank word (their tops stand higher)
    ridge = max((m for m in marks if m["inside"] and m["edge_m"] > RIDGE_MARK_INSIDE_M and not m["not_main"]),
                key=lambda m: m["value"], default=None)
    eaves = min((m for m in marks if m["edge_m"] <= RIDGE_MARK_INSIDE_M), key=lambda m: m["value"], default=None)
    return {"ridge": ridge, "eaves": eaves, "marks": marks}


# 27 Oct 2026 (real06; user: "In the plan roof is covering this balcony also and there is a small roof on top of the
# rest of the veranda", "The project needs to find these kind of things by itself"): a roof plan draws the roof's
# outline, not only its type. The hip roof was built over the outer walls + overhang (assumed) while the roof plan drew
# the eaves around the first-floor balcony too, and a lower roof beside it over the rest of the veranda. Every
# tolerance below has a physical reason; none is a value of one drawing.
ROOF_PLAN = {
    # a hip or valley runs from an eaves corner up to the ridge: at least a metre on any roof over a room (a 1.5 m
    # wing at 45 degrees has 1.06 m hips); slope arrows and tile hatching are shorter
    "hip_min_m": 1.0,
    # hips and valleys of equal pitches meet the eaves at 45 degrees (unequal pitches lean, rarely past 20-70)
    "hip_angle_deg": (20.0, 70.0),
    # a roof line drawn up to 2 cm short of the next one still closes the loop (a drafting gap, far under any edge)
    "join_m": 0.02,
    # a hip ends on the eaves loop when its end lies this close to it (under a gutter's width)
    "end_tol_m": 0.05,
    # a closed loop smaller than a small room is no roof over the building (a downpipe box, a chimney cap)
    "min_roof_m2": 4.0,
    # an exploded hatch pattern (tiles, gravel, colour fills) draws many strokes shorter than half a metre; a roof's
    # eaves, gutter and ridge lines run metres
    "hatch_min_lines": 50, "hatch_short_m": 0.5, "hatch_share": 0.9,
    # a layer whose texts are mostly bare numbers holds dimension chains (their lines are no roof edges)
    "dim_text_share": 0.5,
    # the eaves stand 0.1-1.5 m outside the walls under them: a closed line inside the eaves loop at a constant offset
    # in this range (within 5 cm all round) is the drawn wall line ("lower building line")
    "wall_offset_m": (0.1, 1.5), "offset_tol_m": 0.05,
    # a separate roof (a lower roof, a canopy over a door or a porch) is at least a canopy's size and wider than a
    # gutter band between two eaves lines
    "other_min_m2": 1.0, "other_min_width_m": 0.3,
    # it joins the main roof when it lies within a gutter and its fascia of the eaves loop; a roof drawn apart from
    # the main one is a roof when it has hips of its own (a box, a legend or a plot line drawn apart has none)
    "touch_m": 0.4, "apart_min_hips": 2,
}
_BARE_NUMBER_RE = re.compile(r"^[\s\d.,+\-/x×]+$")


def _hip_like(a, b, cfg: dict = ROOF_PLAN) -> bool:
    ang = abs(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))) % 90.0
    return cfg["hip_angle_deg"][0] <= ang <= cfg["hip_angle_deg"][1] and math.dist(a, b) >= cfg["hip_min_m"]


def _annotation_layers(region, mpu: float, cfg: dict = ROOF_PLAN) -> tuple[set, set]:
    """``(dimension layers, hatch layers)`` of a region (pure): layers whose texts are mostly bare numbers, and layers
    of many short strokes (an exploded hatch pattern)."""
    texts: dict = {}
    for t in region.texts:
        n = texts.setdefault(t.layer, [0, 0])
        n[0] += 1
        n[1] += bool(_BARE_NUMBER_RE.match(t.text or ""))
    dims = {k for k, (n, num) in texts.items() if n and num >= cfg["dim_text_share"] * n}
    strokes: dict = {}
    for e in region.ents:
        for a, b, _st in UC.segments(e.strokes):
            n = strokes.setdefault(e.layer, [0, 0])
            n[0] += 1
            n[1] += math.dist(a, b) * mpu < cfg["hatch_short_m"]
    hatch = {k for k, (n, short) in strokes.items() if n >= cfg["hatch_min_lines"] and short >= cfg["hatch_share"] * n}
    return dims, hatch


def _loops(segments: list, join: float) -> tuple[list, list]:
    """``(faces, rings)`` of straight segments ``(a, b, entity)`` (metres): the faces they close (each segment
    lengthened by ``join`` at both ends, so a corner drawn short still closes) and every distinct closed ring among
    the faces' outer and inner rings and the outer rings of their union (pure, shapely)."""
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union

    lines = []
    for a, b, _e in segments:
        d = math.dist(a, b)
        ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
        lines.append(LineString([(a[0] - ux * join, a[1] - uy * join), (b[0] + ux * join, b[1] + uy * join)]))
    if not lines:
        return [], []
    faces = [f for f in polygonize(unary_union(lines)) if f.area > 0]
    rings = []
    union = unary_union(faces) if faces else None
    for g in getattr(union, "geoms", [union]) if union is not None else []:
        rings.append(Polygon(g.exterior))
    for f in faces:
        rings.append(Polygon(f.exterior))
        rings += [Polygon(h) for h in f.interiors]
    out = []
    for p in rings:
        if p.is_valid and not any(abs(p.area - q.area) < 1e-6 * max(1.0, p.area) and p.symmetric_difference(q).area
                                  < 1e-4 for q in out):
            out.append(p)
    return faces, out


def _ring_pts(poly) -> list:
    """The corners of a polygon's outer ring, counter-clockwise, collinear points dropped (1 cm), as lists."""
    from shapely.geometry.polygon import orient
    p = orient(poly.simplify(0.01, preserve_topology=True), 1.0)
    return [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in list(p.exterior.coords)[:-1]]


BREAK_LOOP_MIN_M = 1.5          # an inner loop of a roof plan farther in than an overhang is a slope's break line


def convex_corner_hips(poly, lines: list, tol: float) -> int:
    """24 Nov 2026 (review of f706c8a1): how many of ``lines`` (a, b) end at a convex corner of the eaves loop ``poly``
    (a hip; a line ending at a reflex corner is a valley, as a T or U cross gable draws them) (pure)."""
    from shapely.geometry.polygon import orient

    ring = list(orient(poly, 1.0).exterior.coords)[:-1]
    n = len(ring)
    count = 0
    for a, b in lines:
        end = min((a, b), key=lambda q: poly.exterior.distance(Point(q)))
        k = min(range(n), key=lambda i: math.dist(ring[i], end))
        if math.dist(ring[k], end) > tol:
            continue
        (px, py), (cx, cy), (nx, ny) = ring[k - 1], ring[k], ring[(k + 1) % n]
        if (cx - px) * (ny - cy) - (cy - py) * (nx - cx) > 0:
            count += 1
    return count


# 30 Nov 2026 (the round 5c-B review, follow-up c; real17: the roof plan draws two hip lines from the south corners to the
# ridge's south end, the north end a gable, and the roof was built as a plain gable): the ends of a pitched roof the
# roof plan draws hipped, ``roof["hip_ends"]`` (compass words, +Y north; ``wenart.blender.roof.end_layout`` builds
# them): two diagonal lines (``HIP_ANGLE_DEG``) of a roof plan, each at least ``HIP_MIN_M`` long, meeting at one point
# (``HIP_MEET_M``), whose far ends lie on one square line (an eaves edge, at least ``HIP_BASE_MIN_M`` long) at about half
# its length from the meeting point (``HIP_RISE_SHARE``: equal pitches): that end is hipped, its compass word the
# direction from the meeting point to the eaves edge. Slope arrows are too short; a valley meets no eaves edge so.
HIP_ANGLE_DEG = (20.0, 70.0)
HIP_MIN_M = 2.0
HIP_MEET_M = 0.20
HIP_BASE_MIN_M = 3.0
HIP_SQUARE_TOL = 0.05        # the eaves edge's run across its direction, as a share of its length
HIP_RISE_SHARE = (0.35, 0.70)


def hip_ends_of(roof_plans: list) -> Optional[dict]:
    """``{"names": [compass words], "region_id", "evidence", "note"}`` of the ends the first roof plan that draws any
    draws hipped (module comment above), or None (pure)."""
    for r in roof_plans or []:
        mpu = getattr(r, "metres_per_unit", None)
        if not mpu:
            continue
        segs = []
        for a, b, st in UC.segments(r.strokes()):
            ang = abs(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))) % 90.0
            if HIP_ANGLE_DEG[0] <= ang <= HIP_ANGLE_DEG[1] and math.dist(a, b) * mpu >= HIP_MIN_M:
                segs.append(((a[0] * mpu, a[1] * mpu), (b[0] * mpu, b[1] * mpu), st))
        names, ev = [], []
        for i, (a1, b1, s1) in enumerate(segs):
            for a2, b2, s2 in segs[i + 1:]:
                pair = next(((p, q1, q2) for p, q1 in ((a1, b1), (b1, a1)) for p2, q2 in ((a2, b2), (b2, a2))
                             if math.dist(p, p2) <= HIP_MEET_M), None)
                if pair is None:
                    continue
                apex, q1, q2 = pair
                dx, dy = q2[0] - q1[0], q2[1] - q1[1]
                base = math.hypot(dx, dy)
                if base < HIP_BASE_MIN_M or min(abs(dx), abs(dy)) > HIP_SQUARE_TOL * base:
                    continue
                mid = ((q1[0] + q2[0]) / 2.0, (q1[1] + q2[1]) / 2.0)
                rise = math.dist(apex, mid)
                if not HIP_RISE_SHARE[0] * base <= rise <= HIP_RISE_SHARE[1] * base:
                    continue
                d = ((mid[0] - apex[0]) / max(rise, 1e-9), (mid[1] - apex[1]) / max(rise, 1e-9))
                word = max((("east", (1.0, 0.0)), ("north", (0.0, 1.0)), ("west", (-1.0, 0.0)),
                            ("south", (0.0, -1.0))), key=lambda kv: kv[1][0] * d[0] + kv[1][1] * d[1])[0]
                if word not in names:
                    names.append(word)
                    ev += [{"file": getattr(r, "file", None) or "", "page": 1, "layer": getattr(s, "layer", None),
                            "entity": getattr(s, "id", None), "method": "vector", "confidence": 0.85,
                            "rule": "roof_plan_hip_line", "region_id": r.id} for s in (s1, s2)]
        if names:
            return {"names": sorted(names), "region_id": r.id, "evidence": ev,
                    "note": f"the roof plan {r.id} draws hip lines from the corners to the ridge's "
                            f"{', '.join(sorted(names))} end(s): hipped there, the other end(s) gables"}
    return None


def roof_plan_outline(region, cfg: dict = ROOF_PLAN) -> tuple[Optional[dict], str]:
    """The roofs a roof plan draws, in the region's own metres (``(x - x0, y - y0) * metres_per_unit`` from the
    region's geometry box corner; ``to_building.roof_outline_record`` registers them on the walls). Returns ``(record,
    why)``; the record is None when nothing could be read (``why`` says why).

    How (any outline shape, any number of separate roofs):

    - the roof's lines: hip and valley lines (``_hip_like``) tell the layers the roof is drawn on (each with two or
      more of them; else every layer holding one); dimension layers, hatch patterns, the section cut line, texts and
      arcs never count (``_annotation_layers``);
    - the eaves loop of the main roof: among the closed loops of the roof's lines (``_loops``), the one most hip and
      valley lines end on (their other end inside it), at least two, at least ``min_roof_m2`` (ties: the larger);
    - the wall line: a closed loop of the roof's lines without its hips, inside the eaves loop at a constant offset of
      ``wall_offset_m`` (the drawn "lower building line"); its offset is the drawn overhang;
    - the other roofs (a lower roof over a veranda or a porch, a canopy, another hipped roof): the closed faces of the
      lines outside the main roof (on any layer but the annotation ones), joined where they touch, each at least
      ``other_min_m2`` and ``other_min_width_m`` wide (a gutter band between two eaves lines is no roof), smaller than
      the main roof and not around it, and either joining it (``touch_m``) or with hips of its own
      (``apart_min_hips``).

    Record: ``{"region_id", "frame": {"origin_units", "metres_per_unit"}, "points", "area_m2", "size_m", "hip_lines",
    "layers", "entities", "wall_line", "overhang_m", "others": [{"points", "area_m2", "size_m", "layers", "entities",
    "touches_main", "hip_lines"}], "evidence", "note"}``."""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union

    mpu = region.metres_per_unit
    if not mpu:
        return None, f"roof plan {region.id}: no drawing unit"
    x0, y0 = region.geometry_box[0], region.geometry_box[1]
    dims, hatch = _annotation_layers(region, mpu, cfg)
    segs = []
    for e in region.ents:
        if e.dim is not None or e.kind in ("HATCH", "DIMENSION") or e.layer in dims or e.layer in hatch \
                or RG.CUT_LAYER_RE.search(T.fold(e.layer or "")):
            continue
        for a, b, _st in UC.segments(e.strokes):
            am = ((a[0] - x0) * mpu, (a[1] - y0) * mpu)
            bm = ((b[0] - x0) * mpu, (b[1] - y0) * mpu)
            if math.dist(am, bm) >= cfg["join_m"]:
                segs.append((am, bm, e))
    hips = [s for s in segs if _hip_like(s[0], s[1], cfg)]
    if len(hips) < 2:
        return None, f"roof plan {region.id}: fewer than two hip or valley lines (the eaves loop cannot be told)"
    per_layer: dict = {}
    for s in hips:
        per_layer[s[2].layer] = per_layer.get(s[2].layer, 0) + 1
    layers = {k for k, n in per_layer.items() if n >= 2} or set(per_layer)
    roof_segs = [s for s in segs if s[2].layer in layers]
    _faces, rings = _loops(roof_segs, cfg["join_m"])
    roof_hips = [s for s in hips if s[2].layer in layers]
    best = None
    for poly in rings:
        if poly.area < cfg["min_roof_m2"]:
            continue
        ring, grown = poly.exterior, poly.buffer(cfg["end_tol_m"])
        on = []
        for a, b, e in roof_hips:
            da, db = ring.distance(Point(a)), ring.distance(Point(b))
            if min(da, db) <= cfg["end_tol_m"] + cfg["join_m"] and grown.contains(Point(b if da <= db else a)) \
                    and max(da, db) > cfg["end_tol_m"] + cfg["join_m"]:
                on.append(e.id)
        key = (len(on), poly.area)
        if len(on) >= 2 and (best is None or key > best[0]):
            best = (key, poly, on)
    if best is None:
        return None, (f"roof plan {region.id}: no closed loop of its roof lines "
                      f"({', '.join(sorted(map(str, layers)))}) that two or more hip or valley lines end on")
    (_n, _a), main, on = best
    pts = _ring_pts(main)
    ring = main.exterior
    tol = cfg["end_tol_m"]
    hip_corners = convex_corner_hips(main, [(a, b) for a, b, e in roof_hips if e.id in on], tol + cfg["join_m"])
    ents = sorted({e.id for a, b, e in roof_segs if ring.distance(Point(a)) <= tol and ring.distance(Point(b)) <= tol
                   and LineString([a, b]).length > 0})
    # the wall line: the roof's lines without the hips and valleys, a loop inside at a constant offset
    _f2, rings2 = _loops([s for s in roof_segs if not _hip_like(s[0], s[1], cfg)], cfg["join_m"])
    wall, offset = None, None
    for poly in sorted(rings2, key=lambda p: -p.area):
        if poly.area >= main.area - 1e-6 or not main.buffer(1e-6).contains(poly):
            continue
        cs = list(poly.exterior.coords)
        mids = [((p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0) for p, q in zip(cs, cs[1:])]
        ds = sorted(ring.distance(Point(m)) for m in mids)
        d = ds[len(ds) // 2]
        if not cfg["wall_offset_m"][0] <= d <= cfg["wall_offset_m"][1]:
            continue
        shrunk = main.buffer(-d, join_style=2)
        if shrunk.is_empty or shrunk.geom_type != "Polygon" \
                or shrunk.exterior.hausdorff_distance(poly.exterior) > cfg["offset_tol_m"]:
            continue
        wall, offset = poly, d
        break
    # the other roofs: the closed faces of the lines outside the main roof, joined where they touch
    inner = main.buffer(-cfg["join_m"])
    outside = [s for s in segs if not inner.contains(LineString([s[0], s[1]]))]
    faces3, _r3 = _loops(outside, cfg["join_m"])
    # a face around the main roof (a plot, a site or a frame line: the main roof is its hole) or larger than it is
    # no other roof and must not join the faces inside it
    keep = [f for f in faces3 if not main.contains(f.representative_point()) and f.area >= 0.25 * cfg["other_min_m2"]
            and not f.buffer(-cfg["other_min_width_m"] / 2.0).is_empty
            and not Polygon(f.exterior).contains(main.representative_point()) and f.area <= main.area]
    others = []
    joined = unary_union(keep) if keep else None
    for g in getattr(joined, "geoms", [joined]) if joined is not None else []:
        if g.geom_type != "Polygon" or g.area < cfg["other_min_m2"]:
            continue
        g = Polygon(g.exterior)
        # a loop around the main roof (a plot, a site or a frame line) or larger than it is no other roof
        if g.contains(main.representative_point()) or g.area > main.area:
            continue
        touches = g.distance(main) <= cfg["touch_m"]
        n_hips = sum(1 for a, b, _e in hips if g.buffer(tol).contains(LineString([a, b])))
        if not touches and n_hips < cfg["apart_min_hips"]:
            continue
        edge_ents = sorted({e.id for a, b, e in outside if g.exterior.distance(Point(a)) <= tol
                            and g.exterior.distance(Point(b)) <= tol})
        gb = g.bounds
        others.append({"points": _ring_pts(g), "area_m2": round(g.area, 3),
                       "size_m": [round(gb[2] - gb[0], 3), round(gb[3] - gb[1], 3)],
                       "layers": sorted({str(e.layer) for e in region.ents if e.id in set(edge_ents)}),
                       "entities": edge_ents, "touches_main": touches, "hip_lines": n_hips})
    mb = main.bounds
    ev = [_ev(region, eid, "roof_plan_outline") for eid in ents[:6]]
    note = (f"the eaves loop of the roof lines of {region.id} ({', '.join(sorted(map(str, layers)))}): {len(pts)} "
            f"corners, {mb[2] - mb[0]:.2f} x {mb[3] - mb[1]:.2f} m, {main.area:.2f} m2; {len(on)} hip or valley lines "
            f"end on it")
    if wall is not None:
        note += f"; the drawn wall line runs {offset:.2f} m inside it (the overhang)"
    if others:
        note += "; " + ", ".join(f"another roof of {o['area_m2']:.2f} m2" + (" beside it" if o["touches_main"] else "")
                                 for o in others)
    return {"region_id": region.id, "frame": {"origin_units": [x0, y0], "metres_per_unit": mpu},
            "points": pts, "area_m2": round(main.area, 3), "size_m": [round(mb[2] - mb[0], 3), round(mb[3] - mb[1], 3)],
            "hip_lines": len(on), "hip_corners": hip_corners, "layers": sorted(map(str, layers)), "entities": ents,
            "wall_line": _ring_pts(wall) if wall is not None else None,
            "overhang_m": round(offset, 3) if offset is not None else None, "others": others,
            "evidence": ev, "note": note}, ""


SAME_PITCH_DEG = 2.0            # rising pieces of a roof profile within this of each other are one slope


def roof_from_section(section) -> Optional[tuple[str, list[str]]]:
    """(type, assumed) from the section profile alone."""
    if section is None or not section.profile:
        # 27 Nov 2026 (audit fix round 4b, defect 6): a section with outer walls and nothing sloped over them draws a
        # flat roof, slab bands found or not (real13: its frame left out, no band was found)
        if section is not None and (len(section.bands) >= 1 or section.walls is not None) and not section.roof_lines:
            return "flat", []
        return None
    prof = section.profile
    ridge_k = max(range(len(prof)), key=lambda k: prof[k][1])
    left = [p for p in prof[: ridge_k + 1]]
    # 24 Nov 2026 (real17: its 40 % gable was read in three pieces, the overhang, the eaves under the parapet and the
    # slope, every one at 21.8 deg, and built as a gambrel): rising pieces of one pitch (within SAME_PITCH_DEG) are one
    # slope; a gambrel changes its pitch
    angles = [math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) for a, b in zip(left, left[1:])
              if b[0] > a[0] and b[1] > a[1]]
    slopes_left = sum(1 for k, ang in enumerate(angles) if k == 0 or abs(ang - angles[k - 1]) > SAME_PITCH_DEG)
    if slopes_left <= 1:
        return "gable", ["hip/gable choice across the section (no roof plan or elevation)"]
    return "gambrel", ["mansard/gambrel choice across the section (no roof plan or elevation)"]


def gable_end(region) -> Optional[str]:
    """The entity id of a closed wall outline of an elevation that peaks in the middle (a gable end: two equal eaves
    corners and one higher point between them), else None."""
    for e in region.ents:
        for st in e.strokes:
            if not st.closed or len(st.pts) < 5:
                continue
            xs = [p[0] for p in st.pts]
            ys = [p[1] for p in st.pts]
            top = max(range(len(st.pts)), key=lambda k: ys[k])
            w = max(xs) - min(xs)
            if w <= 0 or abs(xs[top] - (min(xs) + max(xs)) / 2.0) > 0.05 * w:
                continue
            below = sorted(ys)[-3:-1]                         # the two eaves corners under the peak
            if abs(below[0] - below[1]) <= 0.01 * w and ys[top] - below[1] > 0.05 * w:
                return e.id
    return None


def elevation_z(region, datum: Optional[float], ground_z: Optional[float]) -> Optional[dict]:
    """How an elevation's y maps to building z: ``z = (y - y_ref) * metres_per_unit + z_ref``.

    A level mark wins (``43.00`` with the section's datum 43.00 is z 0; a mark more than 30 m from the datum, or a
    small mark without a datum, is read as relative to the ground floor: ``±0.00`` is z 0). An absolute mark (over
    30 m) without a datum is read against the elevation's own ground: the mark on the ground line (else the lowest
    mark) is taken as the ground's z (assumed, with a ``warning``). Else the lowest horizontal line spanning half the
    drawing is the ground (z of the section's ground line, else 0.0 assumed); else None."""
    mpu = region.metres_per_unit
    if not mpu:
        return None
    segs = UC.segments([st for e in region.ents for st in e.strokes])
    gb = region.geometry_box
    width = gb[2] - gb[0]
    flat = [(min(a[1], b[1]), st) for a, b, st in segs
            if abs(a[1] - b[1]) <= 1e-6 * max(1.0, abs(a[1])) + 1e-9 and abs(b[0] - a[0]) >= 0.5 * width]
    marks = [(t, value, mp) for t, value in UC.mark_texts(region.texts) for mp in [UC.mark_point(t, segs)]
             if mp is not None]
    if marks:
        # 24 Nov 2026 (real17: its elevations print the absolute levels 161.64 / 160.64 first and the relative storey
        # marks after them; only the first mark was tried, so the elevation fell back to its lowest mark -3.60 as the
        # ground, 3.9 m off): the first mark in the datum's frame wins, else the first relative one
        near = [m for m in marks if datum is not None and abs(m[1] - datum) <= 30.0]
        small = [m for m in marks if abs(m[1]) <= 30.0]
        if near:
            t, value, mp = near[0]
            return {"y_ref": mp[1], "z_ref": round(value - datum, 4), "method": "vector",
                    "evidence": [_ev(region, t.id, "level_mark", t.text)],
                    "note": f"level mark {t.text} - datum {datum:.2f}"}
        if small:
            t, value, mp = small[0]
            return {"y_ref": mp[1], "z_ref": round(value, 4), "method": "vector",
                    "evidence": [_ev(region, t.id, "level_mark", t.text)],
                    "note": f"level mark {t.text} read relative to the ground floor"}
        # Absolute marks and no datum: the elevation's own ground mark is the ground (assumed).
        g_tol = 0.02 / mpu
        ground_y = min(f[0] for f in flat) if flat else None
        on_ground = [m for m in marks if ground_y is not None and abs(m[2][1] - ground_y) <= g_tol]
        gt, _, gmp = on_ground[0] if on_ground else min(marks, key=lambda m: m[2][1])
        gz = ground_z if ground_z is not None else 0.0
        where = "on its ground line" if on_ground else "the lowest"
        note = f"no section datum: the elevation's mark {gt.text} ({where}) taken as z {gz:.2f} (assumed)"
        return {"y_ref": gmp[1], "z_ref": round(gz, 4), "method": "derived",
                "evidence": [_ev(region, gt.id, "level_mark", gt.text, confidence=0.5)], "note": note,
                "warning": f"elevation {region.id}: {note}"}
    if flat:
        y, st = min(flat, key=lambda f: f[0])
        z_ref = ground_z if ground_z is not None else 0.0
        note = ("the lowest long horizontal line is the ground (the section's ground level)" if ground_z is not None
                else "the lowest long horizontal line is the ground, taken as z 0.00 (assumed)")
        return {"y_ref": y, "z_ref": z_ref, "method": "derived",
                "evidence": [_ev(region, getattr(st, "id", None), "ground_line", confidence=0.6)], "note": note}
    return None


def facade_of(region, zmap: Optional[dict] = None, north_deg: Optional[float] = None,
              warnings: Optional[list] = None) -> tuple[list[dict], dict]:
    """(facade entries, openings seen) of one elevation region. ``zmap``: ``elevation_z`` (z ranges in building z)."""
    titled = side_of(region.title["text"] if region.title else None)
    side = titled or "all"
    if titled is None and warnings is not None:
        warnings.append(f"elevation {region.id}: no side in its title: its facade entries are listed for side 'all' "
                        f"(not mapped onto a side)")
    mpu = region.metres_per_unit or 0.0

    def zr(y0: float, y1: float) -> Optional[list]:
        if zmap is None or not mpu:
            return None
        return [round((y - zmap["y_ref"]) * mpu + zmap["z_ref"], 3) + 0.0 for y in (y0, y1)]

    entries = []
    for t in region.texts:
        folded = T.fold(t.text)
        for slug, pattern in MATERIAL_WORDS:
            if re.search(pattern, folded):
                entries.append({"region": region.id, "side": side, "z_range": None, "colour": None, "material": slug,
                                "source": "label", "evidence": [_ev(region, t.id, "facade_label", t.text)]})
                break
    segs = UC.segments([st for e in region.ents for st in e.strokes])
    for e in region.ents:
        if e.kind == "HATCH" and mpu:
            b = e.box
            band = zr(b[1], b[3])
            if band is not None and band[1] <= 0.01:
                # Below the ground floor's level: terrain or a foundation, not a facade (listed).
                if warnings is not None:
                    warnings.append(f"elevation {region.id}: hatch {e.id} lies below the ground floor's level "
                                    f"(z {band[0]:.2f} to {band[1]:.2f} m): terrain or foundation, not a facade")
                continue
            label = _label_in(region, b) or _label_by_leader(region, b, segs)
            entry = {"region": region.id, "side": side, "z_range": zr(b[1], b[3]), "colour": None,
                     "material": label[0] if label else "hatched", "source": "hatch",
                     "evidence": [_ev(region, e.id, "facade_hatch", confidence=0.6)]}
            if label:
                entry["evidence"].append(_ev(region, label[1].id, "facade_label", label[1].text))
                entries = [x for x in entries if x["evidence"][0]["entity"] != label[1].id]
            if zmap is None:
                entry["note"] = "z range unknown (no level mark or ground line on the elevation): whole height"
            entries.append(entry)
    windows, doors, positions = 0, 0, []

    def zy(y: float) -> float:
        """Building z of a drawing y (metres above the drawing's ground without a level mark or ground line)."""
        if zmap is not None:
            return round((y - zmap["y_ref"]) * mpu + zmap["z_ref"], 3) + 0.0
        return round((y - region.geometry_box[1]) * mpu, 3) + 0.0

    if mpu:
        # The drawing y of the ground floor's level (building z 0) when the z mapping is known: a terrain hatch or a
        # foundation drawn below the ground line never moves it.
        ground = zmap["y_ref"] - zmap["z_ref"] / mpu if zmap is not None else region.geometry_box[1]
        # The facade's left end (seen from outside, as drawn): ``facade_left_end`` (5 Nov 2026: the wall silhouette,
        # never a jamb, a circle or the sheet frame); the rule that gave it is recorded
        rects = [r for r in frame_rects(region.ents, mpu, ground) if r["framed"] and not r["why_not"]]

        def sized(b) -> bool:
            w, h = (b[2] - b[0]) * mpu, (b[3] - b[1]) * mpu
            return (WINDOW_M[0][0] <= w <= WINDOW_M[0][1] and WINDOW_M[1][0] <= h <= WINDOW_M[1][1]) or \
                (DOOR_M[0][0] <= w <= DOOR_M[0][1] and DOOR_M[1][0] <= h <= DOOR_M[1][1])

        # 5 Nov 2026 (round 3, real09: the ground reference at the top storey after a level move): when more than a
        # third of the opening-sized frames lie more than GROUND_BELOW_M under the reference, the reference is wrong:
        # the lowest long horizontal line is the ground (warned)
        opening_sized = [r for r in rects if sized(r["box"])]
        below = [r for r in opening_sized if (ground - r["box"][1]) * mpu > GROUND_BELOW_M]
        if opening_sized and len(below) * 3 > len(opening_sized):
            gb = region.geometry_box
            long_h = [min(a[1], b[1]) for e in region.ents if e.kind not in RECT_SKIP_KINDS
                      for a, b, _st in UC.segments(e.strokes)
                      if abs(a[1] - b[1]) <= RECT_AXIS_SHARE * abs(a[0] - b[0]) and abs(a[0] - b[0]) >= 0.5 * (gb[2] - gb[0])]
            if long_h and min(long_h) < ground:
                if warnings is not None:
                    warnings.append(f"elevation {region.id}: {len(below)} of {len(opening_sized)} opening-sized frames lie "
                                    f"under the ground reference (z {zy(ground):.2f}): the lowest long line is taken as "
                                    f"the ground for the door / window choice")
                ground = min(long_h)
        x_left, left_rule = facade_left_end(region.ents, ground, mpu, region.geometry_box)
        # 4 Nov 2026 (real10: every elevation drawn as loose LINEs, so no closed rectangle and no opening was seen):
        # the rectangles are assembled from the straight pieces of every stroke (``frame_rects``), closed outlines
        # included; of nested frames only the outermost opening-sized one counts.
        cands = []
        for rect in rects:
            b = rect["box"]
            w, h = (b[2] - b[0]) * mpu, (b[3] - b[1]) * mpu
            under = (ground - b[1]) * mpu > GROUND_BELOW_M
            at_ground = abs(b[1] - ground) * mpu <= 0.3
            door_sized = DOOR_M[0][0] <= w <= DOOR_M[0][1] and DOOR_M[1][0] <= h <= DOOR_M[1][1]
            window_sized = WINDOW_M[0][0] <= w <= WINDOW_M[0][1] and WINDOW_M[1][0] <= h <= WINDOW_M[1][1]
            kind = None
            if (at_ground or under or rect.get("panelled")) and door_sized:
                kind = "door"
            elif not at_ground and window_sized:
                kind = "window"
            if kind:
                if under:
                    rect = dict(rect, under_ground_reference=True)
                cands.append((kind, b, rect))
        for kind, b, rect in outermost(cands, RECT_JOIN_M / mpu):
            if kind == "door":
                doors += 1
            else:
                windows += 1
            # x: the centre from the facade's left end; sill and head in building z.
            positions.append({"kind": kind, "x": round(((b[0] + b[2]) / 2.0 - x_left) * mpu, 3) + 0.0,
                              "x_left": round((b[0] - x_left) * mpu, 3) + 0.0, "width": round((b[2] - b[0]) * mpu, 3),
                              "sill": zy(b[1]), "head": zy(b[3]), "entity": rect["entity"],
                              "sides": rect.get("sides"), "assembled": bool(rect.get("assembled")),
                              **({"under_ground_reference": True} if rect.get("under_ground_reference") else {}),
                              **({"panelled": True} if rect.get("panelled") else {})})
    seen = {"region": region.id, "side": side, "view_bearing_deg": view_bearing_deg(side, north_deg),
            "windows": windows, "doors": doors, "positions_m": sorted(positions, key=lambda p: (p["x"], p["sill"])),
            "plan_check": None}
    if mpu:
        seen["left_end_rule"] = left_rule
    if region.title:
        seen["title"] = region.title["text"]
    return entries, seen


def _label_by_leader(region, box, segs) -> Optional[tuple[str, object]]:
    """A material label whose leader (a straight line starting next to the label) ends inside ``box``."""
    for t in region.texts:
        folded = T.fold(t.text)
        slug = next((s for s, pattern in MATERIAL_WORDS if re.search(pattern, folded)), None)
        if slug is None:
            continue
        reach = 1.5 * max(t.height, 1e-9)
        for a, b, _ in segs:
            for near, far in ((a, b), (b, a)):
                if _point_box_gap(near, t.box) <= reach and box[0] <= far[0] <= box[2] and box[1] <= far[1] <= box[3]:
                    return slug, t
    return None


def _point_box_gap(p, box) -> float:
    dx = max(box[0] - p[0], 0.0, p[0] - box[2])
    dy = max(box[1] - p[1], 0.0, p[1] - box[3])
    return math.hypot(dx, dy)


def covering_of(regions: list) -> Optional[dict]:
    """The roof covering named by a label on an elevation or roof plan (``KİREMİT`` -> ``clay_tiles``), or None."""
    for r in regions:
        for t in r.texts:
            folded = T.fold(t.text)
            for slug, pattern in COVERING_WORDS:
                if re.search(pattern, folded):
                    return {"covering": slug, "source": "elevation" if r.cls == "elevation" else "roof_plan",
                            "evidence": [_ev(r, t.id, "roof_covering_label", t.text)]}
    return None


def _label_in(region, box) -> Optional[tuple[str, object]]:
    """A material label inside a hatch's box: (slug, text)."""
    for t in region.texts:
        if box[0] <= t.point[0] <= box[2] and box[1] <= t.point[1] <= box[3]:
            folded = T.fold(t.text)
            for slug, pattern in MATERIAL_WORDS:
                if re.search(pattern, folded):
                    return slug, t
    return None


SITE_TARGET = {"paving": "paving", "garden": "grass", "parking": "parking", "pool": "pools", "terrace": "paving"}


LABEL_REACH_M = 1.5                  # 11 Oct 2026 (real04): a label's estimated box may lie just outside its tilted area
LABEL_MIN_AREA_M2 = {"pool": 4.0, "parking": 10.0, "paving": 2.0, "terrace": 2.0, "garden": 4.0}
LABEL_MAX_AREA_M2 = {"pool": 150.0, "parking": 1500.0, "paving": 400.0, "terrace": 200.0, "garden": 3000.0}
LABEL_AREA_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*M2\b")


def label_holder(t, closed: list, kind: str, mpu: float):
    """``(entity, points)`` of the closed outline a site label names (source units), or ``(None, None)``: the outlines
    that hold the label's point or lie within ``LABEL_REACH_M`` of it (the label's box is estimated without its
    rotation), at least ``LABEL_MIN_AREA_M2`` of its kind; an area written in the label (``24M2 HAVUZ``) picks the
    outline whose area is nearest to it (within 25 %); else the smallest outline that holds the point and is no
    larger than ``LABEL_MAX_AREA_M2`` of its kind (the building setback line around several areas never takes a
    label from its own area); else the smallest near one."""
    pt = Point(t.point)
    reach = LABEL_REACH_M / mpu
    cands = [(a * mpu * mpu, e, p) for a, e, p in closed
             if a * mpu * mpu >= LABEL_MIN_AREA_M2.get(kind, 1.0) and Polygon(p).distance(pt) <= reach]
    if not cands:
        return None, None
    m = LABEL_AREA_RE.search(T.fold(t.text))
    if m:
        want = float(m.group(1).replace(",", "."))
        near = [c for c in cands if abs(c[0] - want) <= 0.25 * want]
        if near:
            _, e, p = min(near, key=lambda c: (abs(c[0] - want), Polygon(c[2]).distance(pt)))
            return e, p
    inside = [c for c in cands if c[0] <= LABEL_MAX_AREA_M2.get(kind, 2000.0) and Polygon(c[2]).contains(pt)]
    _, e, p = min(inside or cands, key=lambda c: (c[0], Polygon(c[2]).distance(pt)))
    return e, p


def site_of(region, warnings: list) -> Optional[dict]:
    """Site evidence in building metres (the region must be registered, ``register.register_site``): the plot (the
    largest closed outline), the closed outlines holding a parking / garden / paving label, the trees (circles) and
    every site label. Unregistered: the labels only, without positions (listed)."""
    mpu = region.metres_per_unit
    if not mpu:
        return None
    out = {"region": region.id, "registered": region.transform_to_building is not None, "plot": None,
           "plot_walls": [], "paving": [], "grass": [], "parking": [], "pools": [], "trees": [], "hedges": [],
           "labels": [], "evidence": []}
    tf = region.transform_to_building
    building = set((region.registration or {}).get("outline_entities") or [])
    closed = [(Polygon(p).area, e, p) for e in region.ents for p in [_closed_pts(e)] if p and len(p) >= 3
              and Polygon(p).is_valid and e.id not in building]
    labels = []
    for t in region.texts:
        kind = area_kind(t.text)
        if kind:
            labels.append((kind, t))
            out["labels"].append({"label": t.text, "kind": kind,
                                  "point": list(_apply(tf, t.point)) if tf else None,
                                  "evidence": [_ev(region, t.id, "site_label", t.text)]})
    if tf is None:
        warnings.append(f"site plan {region.id}: not registered onto the building (no outline of the building's size "
                        f"found): its plot, areas and trees are not used; labels listed")
        out["note"] = "not registered: no positions"
        return out
    # Milestone 12 (docs/milestone12.md §3.1, track L): the site plan's level marks (spot heights, KOT), placed in
    # building metres; the pipeline's level step reads them (wenart.ingest.generic.levels).
    from wenart.levels import marks as LM
    # 11 Oct 2026 (real04): a mark attribute's bare value (BDK 44.00) is a mark too; on a site plan it is a spot height
    # of the ground (``site_ground``), whatever its tag says.
    out["marks"] = [{"text": t.text, "point": list(_apply(tf, t.point)), "entity": t.id, "site_ground": True,
                     "attrib_tag": (t.evidence or {}).get("attrib_tag"),
                     "evidence": [_ev(region, t.id, "level_mark", t.text)]}
                    for t in region.texts
                    if LM.read_mark(t.text, bare=LM.is_mark_tag((t.evidence or {}).get("attrib_tag"))) is not None]
    if closed:
        area, e, pts = max(closed, key=lambda c: c[0])
        out["plot"] = [list(_apply(tf, p)) for p in pts]
        out["evidence"].append(_ev(region, e.id, "site_plot"))
        closed = [c for c in closed if c[1] is not e]
    for kind, t in labels:
        target = SITE_TARGET.get(kind)
        if target is None:
            continue
        e, pts = label_holder(t, closed, kind, mpu)
        if e is None:
            continue
        out[target].append({"polygon": [list(_apply(tf, p)) for p in pts], "label": t.text,
                            "evidence": [_ev(region, e.id, f"site_{target}"), _ev(region, t.id, "site_label", t.text)]})
    for e in region.ents:
        block = T.fold(e.block or "")
        if block and NORTH_BLOCK_RE.search(block):
            continue
        circles = [st for st in e.strokes if st.kind == "circle" and st.arc is not None]
        if not circles:
            continue
        # A tree: a block or a layer that names one (AĞAÇ, TREE, BAUM, ARBRE). Any other lone circle (a north arrow's
        # ring, a manhole, a round column) is listed, never built as a tree.
        if not (TREE_BLOCK_RE.search(block) or TREE_BLOCK_RE.search(T.fold(e.layer or ""))):
            if not e.block and len(e.strokes) == 1:
                warnings.append(f"site plan {region.id}: circle {e.id} on layer {e.layer!r} is not read as a tree "
                                f"(neither its layer nor a block names one)")
            continue
        crown = max(circles, key=lambda st: st.arc["radius"])            # the crown; a trunk circle inside is not
        (cx, cy), r = crown.arc["center"], crown.arc["radius"]
        ev = dict(_ev(region, e.id, "site_tree"), layer=e.layer)
        out["trees"].append({"points": [list(_apply(tf, (cx, cy)))], "radius_m": round(r * mpu, 3), "evidence": [ev]})
    # Milestone 13 (T6): rows of equal small symbols are hedges; their symbols are no longer single trees.
    out["hedges"], out["trees"] = hedge_records(out["trees"], region.id)
    for h in out["hedges"]:
        warnings.append(f"site plan {region.id}: {h['symbol_count']} tree symbols in a row ({h['length_m']:.1f} m): "
                        f"read as the hedge {h['id']} ({h['height_class']}, {h['height_m']:.1f} m assumed), not as trees")
    if out["plot"]:
        out["plot_walls"] = _plot_walls(region, closed, tf, mpu)
    return out


def _plot_walls(region, closed: list, tf: list, mpu: float) -> list:
    """Two closed rings inside the plot, one inside the other at a constant 0.05-0.6 m: a plot wall; its centre
    line's edges are the walls (building metres)."""
    rings = sorted(((a, e, p) for a, e, p in closed), key=lambda c: -c[0])
    out = []
    used = set()
    for i, (area_o, e_o, p_o) in enumerate(rings):
        if e_o.id in used:
            continue
        po = Polygon(p_o)
        for area_i, e_i, p_i in rings[i + 1:]:
            if e_i.id in used:
                continue
            pi = Polygon(p_i)
            if not po.contains(pi):
                continue
            bo, bi = po.bounds, pi.bounds
            gaps = [(bi[0] - bo[0]) * mpu, (bi[1] - bo[1]) * mpu, (bo[2] - bi[2]) * mpu, (bo[3] - bi[3]) * mpu]
            if max(gaps) - min(gaps) > 0.01 or not (PLOT_WALL_M[0] <= min(gaps) <= PLOT_WALL_M[1]):
                continue
            t = sum(gaps) / 4.0
            mid = po.buffer(-t / 2.0 / mpu, join_style="mitre")
            if mid.is_empty or mid.geom_type != "Polygon":
                continue
            pts = [_apply(tf, p) for p in list(mid.exterior.coords)[:-1]]
            ev = [_ev(region, e_o.id, "site_plot_wall"), _ev(region, e_i.id, "site_plot_wall")]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                out.append({"start": list(a), "end": list(b), "thickness": round(t, 3), "kind": "plot",
                            "evidence": ev})
            used |= {e_o.id, e_i.id}
            break
    return out


def north_of(region) -> Optional[dict]:
    """North from an ``N`` / ``K`` text next to an arrow: the bearing of the drawing's +Y axis. The arrow is the
    entity nearest to the letter; its tip is its farthest non-circle point from its centre on the letter's side (the
    way it points); without such a point the direction from the arrow's centre to the letter is used."""
    for t in region.texts:
        if T.fold(t.text) not in ("N", "K", "KUZEY", "NORTH", "NORD"):
            continue
        h = max(t.height, 1e-9)
        near = [e for e in region.ents if math.dist(e.centre, t.point) <= 8 * h and e.dim is None]
        if not near:
            continue
        arrow = min(near, key=lambda e: math.dist(e.centre, t.point))
        cx, cy = arrow.centre
        tx, ty = t.point[0] - cx, t.point[1] - cy
        if math.hypot(tx, ty) <= 0.5 * h:
            continue
        tips = [p for st in arrow.strokes if st.kind not in ("circle", "arc") for p in st.pts
                if (p[0] - cx) * tx + (p[1] - cy) * ty > 0]
        tip = max(tips, key=lambda p: math.dist(p, (cx, cy)), default=None)
        nx, ny = (tip[0] - cx, tip[1] - cy) if tip is not None and math.dist(tip, (cx, cy)) > 0 else (tx, ty)
        bearing = (math.degrees(math.atan2(ny, nx)) - 90.0) % 360.0
        if round(bearing, 1) >= 360.0:
            bearing = 0.0
        return {"value": round(bearing, 1) + 0.0, "method": "vector", "confidence": 0.8,
                "evidence": [_ev(region, arrow.id, "north_arrow", confidence=0.8),
                             _ev(region, t.id, "north_arrow", t.text, 0.8)],
                "note": "north points from the arrow's centre to its tip, next to the N; value = compass bearing of +Y"}
    return None


def ridge_lines(roof: dict, heights: dict, reference_outline, building_outline=None,
                notes: Optional[list] = None) -> list:
    """A gable read from the section: the ridge runs across the cut, at the profile's top (s along the cut axis from
    the outline's min side, building metres), over the roof outline (else the reference outline). 27 Nov 2026 (audit
    fix round 4, R06): ``building_outline`` (the reference plan's building outline without a drawn sheet frame, in
    building metres) gives the min side and the ridge's length when the registered outline holds a frame. 27 Nov 2026
    (audit fix round 4b: real17's section is 15.09 m wide, its building 13.72 m, and the ridge stood 0.68 m off the
    centre): when the section's width (``heights.section_width_m``) is not the building's extent along the cut
    (``heights.SECTION_WIDTH_TOL``), the ridge keeps its share of the section's width (a note says so)."""
    from wenart.sheets import heights as HT
    axis = heights.get("cut_axis")
    prof = (heights.get("roof") or {}).get("profile") or []
    if axis is None or len(prof) < 3:
        return []
    s_ridge = max(prof, key=lambda p: p[1])[0]

    def fit(s_val: float, b) -> float:
        bw = (b[2] - b[0]) if axis == "x" else (b[3] - b[1])
        sw = heights.get("section_width_m")
        if not sw or bw <= 0 or abs(float(sw) - bw) <= max(HT.SECTION_WIDTH_TOL[0] * bw, HT.SECTION_WIDTH_TOL[1]):
            return s_val
        out = s_val * bw / float(sw)
        if notes is not None:
            notes.append(f"the section is {float(sw):.2f} m wide, the building {bw:.2f} m along {axis}: the ridge "
                         f"keeps its share of the section's width ({s_val:.2f} m of {float(sw):.2f} -> {out:.2f} m)")
        return out
    if building_outline is not None and not roof.get("outline"):
        b = building_outline.bounds
        s_b = fit(s_ridge, b)
        if axis == "x":
            x = round(b[0] + s_b, 4) + 0.0
            return [[[x, round(b[1], 4) + 0.0], [x, round(b[3], 4) + 0.0]]]
        y = round(b[1] + s_b, 4) + 0.0
        return [[[round(b[0], 4) + 0.0, y], [round(b[2], 4) + 0.0, y]]]
    if roof.get("outline"):
        xs = [p[0] for p in roof["outline"]]
        ys = [p[1] for p in roof["outline"]]
        b = (min(xs), min(ys), max(xs), max(ys))
    elif reference_outline is not None:
        b = reference_outline.bounds
        s_ridge = round(fit(s_ridge, b), 4) + 0.0
    else:
        return []
    if axis == "x":
        return [[[s_ridge, round(b[1], 4) + 0.0], [s_ridge, round(b[3], 4) + 0.0]]]
    return [[[round(b[0], 4) + 0.0, s_ridge], [round(b[2], 4) + 0.0, s_ridge]]]


def facade_axis(region, north_deg: Optional[float]) -> Optional[str]:
    """The horizontal axis of an elevation's facade in building coordinates: ``x`` when its facade looks along y, ``y``
    when it looks along x, from the side its title names and the north (None when either is unknown or the facade is
    skewed by more than ``roof.facade_axis_tol_deg``)."""
    side = side_of(region.title["text"] if getattr(region, "title", None) else None)
    n = normal_deg(side, north_deg)
    if n is None:
        return None
    n = n % 180.0
    tol = _roof_curve_params()["facade_axis_tol_deg"]
    if min(n, 180.0 - n) <= tol:
        return "y"
    if abs(n - 90.0) <= tol:
        return "x"
    return None


def _roof_curve_params() -> dict:
    from wenart.sheets import roof_curve as RC

    return RC.params()


def vault_decision(roof: Optional[dict], plan_roof: Optional[dict], sections: list, elevations: list,
                   cut: Optional[dict], heights: dict, north_deg: Optional[float], section, warnings: list,
                   conflict: Callable, cover: Optional[dict], roof_hint: Optional[dict] = None,
                   footprint_m: Optional[float] = None) -> Optional[dict]:
    """Round S8: the roof of a building whose section or elevation draws a curve over it. The order (logged in
    ``roof.decision``): (a) a roof plan, (b) the section's profile, (c) the elevations' top outline, (c2) the section and elevation block definitions no layout inserts (lower confidence, inferred), (d) a terrace plan of
    the top storey decides only that the terrace is open, never that the roof is flat, (e) the top storey's parapet evidence
    (its parapet walls make ``roof_default_parapet_share`` of its outer walls: flat), (f) the region's convention for a
    roof nothing draws (``blender.complete.roofs``). A roof the roof plan gave (type_source roof_plan or plan_roof_lines)
    stays, the curve is listed; a straight section profile whose ridge stands higher than the curve's apex stays
    (listed); else the vault is the roof."""
    from wenart.sheets import roof_curve as RC

    north_assumed = north_deg is None
    if north_assumed:
        # review 1 (M3): no north is drawn, so no elevation's compass side gave a facade axis and the curve an elevation draws
        # could not confirm the span; the plan's up is taken as north (the drawing convention), assumed and listed
        north_deg = float(RC.params()["vault_north_default_deg"])
    try:
        floors = [float(lv["floor_z"]["value"]) for lv in heights.get("levels") or []
                  if isinstance(lv.get("floor_z"), dict) and lv["floor_z"].get("value") is not None]
        found = RC.vault_roof(sections, elevations, cut, heights.get("datum"), lambda r: facade_axis(r, north_deg),
                              warnings, top_floor_z=max(floors) if floors else None, footprint_m=footprint_m)
    except Exception as exc:  # noqa: BLE001 - logged: the roof keeps what the straight reader found
        warnings.append(f"roof: the curved-roof reader failed ({type(exc).__name__}: {exc}): no curve used")
        return roof
    if found is None:
        return roof
    vault = found["vault"]
    for e in vault.get("seen_in") or []:
        if e.get("facade_axis"):
            e["north_source"] = "assumed" if north_assumed else "drawn"      # pass 2 (m2): the facade axis was read against this north
    from wenart.sheets.roof_hint import DECISION_ORDER as order
    source = found["role"]
    ridge = ((heights.get("roof") or {}).get("ridge_z") or {}).get("value")
    if roof is not None and roof.get("type_source") in ("roof_plan", "plan_roof_lines"):
        conflict("other", [vault["source_region"]],
                 f"roof type: {vault['source_region']} draws a curved roof (chord {vault['chord_m']:.2f} m, rise "
                 f"{vault['rise_m']:.2f} m), the roof plan gives {roof.get('type')}",
                 "the roof plan wins (decision order: a roof plan first); the curve is listed")
        roof.setdefault("assumed", []).append(f"a curved roof is drawn in {vault['source_region']}: not used, the roof plan decides")
        return roof
    if roof is not None and roof.get("type") in ("gable", "gambrel", "mansard", "hip") and ridge is not None \
            and float(ridge) > vault["apex_z"] + RC.params()["roof_profile_tol_m"]:
        conflict("other", [vault["source_region"]],
                 f"roof type: the section's straight profile rises to {float(ridge):+.2f}, the curve to "
                 f"{vault['apex_z']:+.2f}", "the section's straight profile wins (it stands higher); the curve is listed")
        return roof
    out = {"type": "vault", "type_source": source, "outline": (plan_roof or {}).get("outline"), "break_line": None,
           "ridge_lines": [], "covering": None, "evidence": list(found["evidence"]) + list((plan_roof or {}).get("evidence") or []),
           "assumed": [], "eaves_height": found["eaves_height"], "ridge_height": found["ridge_height"],
           "pitches_deg": [], "vault": vault}
    if vault.get("thickness_m"):
        out["thickness"] = vault["thickness_m"]
    if not vault.get("span_axis"):
        out["assumed"].append("the axis the vault spans (no cut line and no compass-sided elevation: the builder spans "
                              "the shorter side of the roof's footprint)")
    out["assumed"].append("the vault's place along its span (the chord's centre on the footprint's centre)")
    if north_assumed and any(e.get("facade_axis") for e in vault.get("seen_in") or []):
        out["assumed"].append("no north is drawn: the plan's up is read as north for the compass sides of the elevations "
                              "(the facade axis that confirms the vault's span)")
    if cover is not None:
        out["covering"], out["covering_source"] = cover["covering"], cover["source"]
        out["evidence"] += cover["evidence"]
    top_terrace = bool(vault.get("attic_words"))
    inside = [x for x in (roof_hint or {}).get("regions") or []
              if {"roof_plan_title", "ridge_mark"} & set(x.get("words") or {}) and x.get("cls") != "roof_plan"]
    plan_text = "no roof plan split out"
    if inside:
        plan_text = (f"a roof plan is drawn inside {', '.join(x['region_id'] for x in inside[:2])} "
                     f"({'; '.join(t for x in inside[:2] for ws in x['words'].values() for t in ws[:1])[:80]}), not split out as a "
                     f"sheet of its own: its slopes are not read, the vault's cut-outs come from the top storey's open areas")
    out["decision"] = {"order": order, "chosen": source,
                       "reason": f"the {source} {vault['source_region']} draws a {vault['kind']} vault "
                                 f"(chord {vault['chord_m']:.2f} m, rise {vault['rise_m']:.2f} m): {plan_text}"
                                 + ("; an attic word under it (" + ", ".join(w["text"] for w in vault["attic_words"][:2])
                                    + "): the roof is built over the attic, a terrace plan of the top storey only "
                                      "says that its terrace is open" if top_terrace else "")}
    out["roof_over_attic"] = top_terrace
    warnings.append(f"roof: decision {out['decision']['reason']}")
    return out


def attic_over_roof(roof: Optional[dict], section, warnings: list) -> Optional[dict]:
    """Round S8 (review S3): the attic decision of every roof type (the vault's has its own): an attic word of the section that
    stands under the section's roof line, over its eaves, says the roof is built over a storey (``roof_over_attic``: a
    terrace plan of the top storey then only says that its terrace is open). The roof line must span at least
    ``attic_roof_width_share`` of the section's width: a stair house or a lift housing on a flat roof is a small volume, no
    storey; such a word is listed (``attic_words_ignored``, a warning), never dropped silently."""
    from wenart.sheets import roof_curve as RC

    if roof is None or section is None or roof.get("type") in (None, "flat", "vault") or len(section.profile or []) < 3 \
            or not section.mpu:
        return roof
    p = RC.params()
    words = RC.attic_words(section.region, section.profile, p["attic_tol_m"] / section.mpu)
    if not words:
        return roof
    xs = [q[0] for q in section.profile]
    span, width = max(xs) - min(xs), section.width
    if width and span < p["attic_roof_width_share"] * width:
        roof["attic_words_ignored"] = words[:3]
        warnings.append(f"roof: the attic word '{words[0]['text']}' stands under a roof line {round(100 * span / width)} % of the "
                        f"section's width (less than {round(100 * p['attic_roof_width_share'])} %): a housing on the roof, not a storey")
        return roof
    roof["attic_words"], roof["roof_over_attic"] = words[:6], True
    roof.setdefault("assumed", []).append(f"an attic word under the roof line ({words[0]['text']}): the roof is built over the storey")
    return roof


def _bounds_of(o) -> Optional[tuple]:
    """``(x0, y0, x1, y1)`` of an outline: a shapely geometry (``bounds``), a list of points, or a dict of those (the union), else None (pure)."""
    if o is None:
        return None
    if isinstance(o, dict):
        parts = [x for x in (_bounds_of(v) for v in o.values()) if x]
        return (min(q[0] for q in parts), min(q[1] for q in parts), max(q[2] for q in parts), max(q[3] for q in parts)) if parts else None
    b = getattr(o, "bounds", None)
    if b is not None:
        try:
            return tuple(float(v) for v in b) if len(b) == 4 and not getattr(o, "is_empty", False) else None
        except (TypeError, ValueError):
            return None
    try:
        pts = [(float(p[0]), float(p[1])) for p in o if isinstance(p, (list, tuple)) and len(p) >= 2]
    except TypeError:
        return None
    if len(pts) < 3:
        return None
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _footprint_short_m(*outlines) -> Optional[float]:
    """The shorter side of the bounding box of the first outline (building metres) that has one, else None (pure; round S8 pass 2, S2:
    the outlines the sheets stage holds are shapely geometries, not point lists, so the chord-share rule never ran). An outline may be
    a dict of the storeys' outlines (their union)."""
    for o in outlines:
        b = _bounds_of(o)
        if b is not None and (b[2] - b[0] > 0.0 or b[3] - b[1] > 0.0):
            return min(b[2] - b[0], b[3] - b[1])
    return None


def sloped_top_of(sections: list, heights_section) -> Optional[dict]:
    """Round S17: the sloped top of the best section of the project (``roof_top.sloped_top``), the heights section first; the record
    plus ``geometry`` (the section's ``SectionGeometry``), or None. The longest run of one pitch wins among several sections."""
    from wenart.sheets import roof_top as RT

    geoms = [g for g in [heights_section] + [getattr(s, "_section", None) for s in sections or []] if g is not None]
    seen, found = set(), []
    for g in geoms:
        if id(g) in seen:
            continue
        seen.add(id(g))
        rec = RT.sloped_top(g)
        if rec is not None:
            found.append(dict(rec, geometry=g))
    return max(found, key=lambda r: r["run"]["span_m"]) if found else None


def roof_from_sloped_top(roof: dict, top_read: dict, heights: dict, warnings: list) -> None:
    """Round S17 (in place): what a section's sloped top says about the roof record: the form is inferred (``inferred``, the rule
    ``sloped_section_top``), the pitch is the run's, the eaves and the ridge heights are the printed marks in building z (the
    ground floor's printed mark is z 0, ``heights.datum.relative``), each with its evidence."""
    g = top_read["geometry"]
    rid = top_read["region_id"]
    datum = heights.get("datum")
    rel = datum.get("relative") if isinstance(datum, dict) else None
    ridge, eaves = top_read["ridge_mark"], top_read["eaves_mark"]
    roof["inferred"] = True
    roof["inference"] = {"rule": "sloped_section_top", "reason": top_read["reason"], "model": None, "round": "S17"}
    # the run's pitch is a drawn fact of ONE section's cut; the building's roof rises over its own half width, so the pitch is kept
    # as a record (``section_pitch_deg``) and not as the roof's ``pitches_deg``: the builder then keeps the drawn eaves and ridge
    # heights and derives the pitch from them over the outline it builds (the printed heights win over a pitch read across a cut)
    roof["section_pitch_deg"] = {"value": top_read["pitch_deg"], "method": "vector", "confidence": 0.8,
                                 "evidence": [_ev(g.region, i, "roof_line") for i in top_read["run"]["line_ids"][:2]],
                                 "note": f"the run of one pitch in the roof profile of section {rid}"}
    roof["roof_top"] = {k: v for k, v in top_read.items() if k != "geometry"}
    if rel is None:
        roof.setdefault("assumed", []).append("eaves and ridge heights (no ground-floor mark gives the frame of the printed marks)")
        warnings.append(f"roof: section {rid} draws a sloped top but no ground-floor mark gives its marks' frame: no heights")
        return
    for key, field, m in (("eaves", "eaves_height", eaves), ("ridge", "ridge_height", ridge)):
        if m is None:
            roof.setdefault("assumed", []).append(f"{key} height (no printed mark at it)")
            continue
        z = round(float(m["value"]) - float(rel), 3) + 0.0
        roof[field] = {"value": z, "method": "vector", "confidence": 0.8,
                       "evidence": [_ev(g.region, m["entity"], "section_roof_mark", text=m["text"])],
                       "note": f"the printed mark {m['text']} of section {rid} ({key} of the sloped top) less the ground floor's "
                               f"{float(rel):+.2f}"}
    others = [m["text"] for m in top_read["marks_above"] if m["role"] == "ridge_candidate" and m is not ridge]
    if others:
        roof.setdefault("assumed", []).append(f"the ridge is the lowest of the marks {', '.join([ridge['text']] + others)} (the others are listed)")
    warnings.append(f"roof: {top_read['reason']}")


def roof_features(roof: Optional[dict], roof_hint: Optional[dict], seen: list, roof_storey: Optional[dict],
                  file_rel: Optional[str] = None) -> list:
    """Round S17 (17 Dec 2026, D21 row 26-2): what stands on or in the roof that the roof's own record does not carry, as listed
    records (nothing is built from them: no footprint is read where the roof plan is not split out): a housing the drawings name
    (the roof-housing class of ``titles.ROOF_WORDS``: a lift or stair tower), with the highest line-drawn mark over the sloped
    top as its top when the section's roof was read; the windows an elevation draws over the roof storey's floor (the dormers
    of the facade: their count per elevation). Each record: ``{"kind", "status": "listed", "reason", "evidence", ...}``; pure."""
    out = []
    top = (roof or {}).get("roof_top") or {}
    lines = [m for m in top.get("marks_above") or [] if m.get("on_line") and m.get("repeated")]
    for x in (roof_hint or {}).get("regions") or []:
        words = (x.get("words") or {}).get("roof_housing")
        if not words:
            continue
        top_mark = max(lines, key=lambda m: m["value"]) if lines else None
        out.append({"kind": "housing", "status": "listed", "text": words[0], "region_id": x.get("region_id"),
                    "top_mark": top_mark["value"] if top_mark else None, "footprint": None,
                    "evidence": [{"file": file_rel or "", "page": 1, "layer": None, "entity": None, "method": "vector", "confidence": 0.8,
                                  "rule": "roof_housing_word", "region_id": x.get("region_id"), "text": words[0]}],
                    "reason": f"'{words[0]}' names a housing on the roof"
                              + (f"; the section draws a line at the mark {top_mark['text']}, the highest of the roof" if top_mark else "")
                              + ": its plan footprint is not read, so it is listed and not built"})
    floor_z = (roof_storey or {}).get("floor_z")
    # dormers are listed only while no plan of the roof storey is read: a plan's own openings build them (``blender/dormers.py``)
    if isinstance(floor_z, (int, float)) and (roof_storey or {}).get("status") != "from_plan":
        for s in seen or []:
            ws = [w for w in s.get("positions_m") or [] if w.get("kind") == "window" and isinstance(w.get("sill"), (int, float))
                  and w["sill"] >= float(floor_z) - 0.05]
            if ws:
                out.append({"kind": "dormer_group", "status": "listed", "region_id": s.get("region"), "side": s.get("side"),
                            "count": len(ws), "sill": round(min(w["sill"] for w in ws), 3),
                            "head": round(max(w["head"] for w in ws if isinstance(w.get("head"), (int, float))), 3)
                            if any(isinstance(w.get("head"), (int, float)) for w in ws) else None,
                            "footprint": None,
                            "evidence": [e for w in ws[:3] for e in w.get("evidence") or []][:3]
                            or [{"file": file_rel or "", "page": 1, "layer": None, "entity": None, "method": "vector", "confidence": 0.8,
                                 "rule": "elevation_opening", "region_id": s.get("region")}],
                            "reason": f"elevation {s.get('region')} draws {len(ws)} window(s) over the roof storey's floor "
                                      f"({float(floor_z):+.2f} m): dormers or roof windows; the dormer model builds one over an "
                                      f"opening of the roof storey's own plan, so they are listed here and built from that plan"})
    return out


def exterior(top_plan, section, elevations: list, sites: list, reference_outline, conflict: Callable,
             warnings: list, reference=None, heights: Optional[dict] = None, plans: Optional[list] = None,
             outlines: Optional[dict] = None, roof_plans: Optional[list] = None, building_outline=None,
             sections: Optional[list] = None, cut: Optional[dict] = None, roof_hint: Optional[dict] = None) -> dict:
    """The ``exterior`` block. ``reference``: the reference plan region (site plans register onto it);
    ``heights``: the ``heights`` block (datum, ground, cut axis, roof profile); ``plans`` / ``outlines``: the read
    plans and their outlines in building metres (11 Oct 2026: every copy of the building on a site plan,
    ``buildings.site_buildings``)."""
    heights = heights or {}
    out = {"roof": None, "facade": [], "openings_seen": [], "site": None, "north": None, "balconies": [],
           "chimneys": []}
    plan_roof = roof_from_plan(top_plan, warnings, section)
    sec_type = roof_from_section(section)
    if plan_roof is not None and plan_roof["type"] == "mansard" and sec_type is not None and sec_type[0] == "gable":
        # The section shows one slope per side: the closed line inside the roof outline is no slope break (an outer
        # wall face, a room outline). The section wins; the line is listed.
        line = next((e["entity"] for e in plan_roof["evidence"] if e.get("rule") == "roof_break_line"), None)
        conflict("other", [top_plan.id, section.region.id],
                 f"roof type: the closed line {line} inside the roof outline on {top_plan.id} reads as a mansard "
                 f"break line, the section {section.region.id} shows one slope per side (gable)",
                 "the section wins: gable; the closed line is not used as a break line")
        plan_roof = dict(plan_roof, type=None, break_line=None,
                         evidence=[e for e in plan_roof["evidence"] if e.get("rule") != "roof_break_line"])
    roof = None
    hip = roof_from_roof_plan(roof_plans or []) if not (plan_roof is not None and plan_roof["type"]) else None
    if hip is not None:
        ev = hip["evidence"][0]
        roof = {"type": "hip", "type_source": "roof_plan", "outline": plan_roof["outline"] if plan_roof else None,
                "break_line": None, "ridge_lines": [], "covering": None,
                "evidence": hip["evidence"] + (plan_roof["evidence"] if plan_roof else []), "note": hip["note"],
                "pitches_deg": [{"value": round(hip["pitch_deg"], 1), "method": "derived", "confidence": 0.9,
                                 "evidence": [ev], "note": f"atan({hip['slope_pct']:g} %)"}]}
        if sec_type is not None and sec_type[0] != "gable":
            warnings.append(f"roof: the roof plan {ev['region_id']} gives a hip roof at {hip['slope_pct']:g} %; the "
                            f"section's profile reads as {sec_type[0]} (its outline also draws trusses and trims): "
                            f"the roof plan wins")
    elif plan_roof is not None and plan_roof["type"]:
        roof = {"type": plan_roof["type"], "type_source": "plan_roof_lines", "outline": plan_roof["outline"],
                "break_line": plan_roof["break_line"], "ridge_lines": [], "covering": None,
                "evidence": plan_roof["evidence"], "note": plan_roof["note"]}
        if section is not None and section.profile:
            roof["evidence"] += [_ev(section.region, i, "roof_line") for i in section.profile_ids]
    elif sec_type is not None:
        kind, assumed = sec_type
        evid = section
        top_read = None
        if kind == "flat":
            # round S17 (17 Dec 2026, D21 row 26-2): 'flat' is read only from a section whose top is flat. The one section the
            # heights are read from may draw no roof at all (a region that holds three drawings: real26's A-A); another section
            # of the project that draws a sloped top (``roof_top.sloped_top``) gives a pitched roof
            top_read = sloped_top_of(sections or [], section)
            if top_read is not None:
                evid = top_read["geometry"]
                kind, assumed = "hip", [f"hip/gable choice across the section ({top_read['reason']}; no roof plan read)"]
        roof = {"type": kind, "type_source": "section", "outline": plan_roof["outline"] if plan_roof else None,
                "break_line": None, "ridge_lines": [], "covering": None,
                "evidence": [_ev(evid.region, i, "roof_line") for i in evid.profile_ids]
                + (plan_roof["evidence"] if plan_roof else []), "assumed": assumed}
        if top_read is not None:
            roof_from_sloped_top(roof, top_read, heights, warnings)
    if roof is not None and roof["type"] == "gable" and roof["type_source"] == "section":
        ends = [(r, e) for r in elevations for e in [gable_end(r)] if e is not None]
        if ends:
            # An elevation draws a gable end (a wall outline peaking in the middle): the choice is drawn.
            roof["assumed"] = [a for a in roof.get("assumed") or [] if not a.startswith("hip/gable")]
            roof["also_seen_in"] = ["elevation"]
            roof["evidence"] = roof["evidence"] + [_ev(r, e, "gable_end") for r, e in ends[:1]]
        rl_notes: list = []
        roof["ridge_lines"] = ridge_lines(roof, heights, reference_outline, building_outline, rl_notes)
        if rl_notes:
            roof.setdefault("assumed", []).extend(rl_notes)
            warnings.extend(f"roof: {n}" for n in rl_notes)
        if not roof["ridge_lines"]:
            roof.setdefault("assumed", []).append("ridge direction (the section's cut direction is unknown)")
        if roof["ridge_lines"]:
            roof.setdefault("assumed", []).append("the ridge runs across the cut (a gable read from one section)")
    if roof is not None:
        cover = covering_of(elevations)                 # only a drawn covering (§1.6b rows 12, 13)
        if cover is not None:
            roof["covering"], roof["covering_source"] = cover["covering"], cover["source"]
            roof["evidence"] = roof["evidence"] + cover["evidence"]
    if roof is not None and roof_plans and roof.get("type") in ("gable", "hip"):
        # 30 Nov 2026 (the round 5c-B review, follow-up c): the ends the roof plan draws hipped (``hip_ends_of``)
        he = hip_ends_of(roof_plans)
        if he is not None:
            roof["hip_ends"] = he["names"]
            roof["hip_ends_source"] = {"region_id": he["region_id"], "note": he["note"], "method": "vector"}
            roof["evidence"] = roof["evidence"] + he["evidence"][:4]
            warnings.append(f"roof: {he['note']} (roof.hip_ends)")
    if roof is not None and roof_plans:
        # 27 Oct 2026: the roofs the roof plan draws (``roof_plan_outline``), in the roof plan's own metres; the
        # building registers them on the top level's walls (``to_building.roof_outline_record``)
        first = (hip or {}).get("evidence", [{}])[0].get("region_id") if hip else None
        ordered = sorted(roof_plans, key=lambda r: r.id != first)
        reasons = []
        for r in ordered:
            rec, why = roof_plan_outline(r)
            if rec is not None:
                roof["plan_outline"] = rec
                break
            reasons.append(why)
        if roof.get("plan_outline") is None:
            roof["plan_outline"] = None
            roof["plan_outline_note"] = "; ".join(reasons)
            warnings.append(f"roof: the outline of the roof plan is not read: {'; '.join(reasons)}")
        po = roof.get("plan_outline") or {}
        # 27 Nov 2026 (audit fix round 4, R07 c): the roof plan's level marks are the main roof's ridge (and eaves)
        # heights in the building's height frame
        po_region = next((r for r in ordered if r.id == po.get("region_id")), None)
        datum = heights.get("datum")
        datum_rel = datum.get("relative") if isinstance(datum, dict) and datum.get("relative") is not None else None
        if datum_rel is None and isinstance(datum, dict) and datum.get("value") is not None:
            datum_rel = None                          # an absolute datum: the relative marks have no frame
        elif datum_rel is None and datum is None and any((e.get("floor_z") or {}).get("method") == "vector"
                                                          for e in heights.get("levels") or []):
            # 27 Nov 2026 (audit fix round 4b: '±0.00 is building z 0' put the ridge 0.5 m too high over a ground floor
            # at +0.50): with no datum the ground floor's own floor mark (its plan's) is building z 0; ±0.00 only when
            # the ground plan prints none (assumed, listed)
            datum_rel, how = ground_floor_mark(plans or [], warnings)
            if po:
                warnings.append(f"roof: no datum: {how}")
        rm = roof_plan_marks(po_region, po, datum_rel) if po else None
        top_floor = max((float((e.get("floor_z") or {}).get("value") or 0.0) for e in heights.get("levels") or []),
                        default=0.0)
        for key in ("ridge", "eaves"):
            # a mark under the top storey's ceiling (a terrace's, a lower roof's floor) is no height of the main roof
            if rm is not None and rm.get(key) is not None and rm[key]["z"] < top_floor + ROOF_MARK_OVER_FLOOR_M:
                rm[key] = None
        if rm is not None and (rm.get("ridge") or rm.get("eaves")):
            roof["plan_marks"] = rm
            for key, field in (("ridge", "ridge_height"), ("eaves", "eaves_height")):
                m = rm.get(key)
                if m is None:
                    continue
                plan_mark_conflict(key, m, heights, section, po_region, conflict)
                roof[field] = {"value": m["z"], "method": "vector", "confidence": 0.9,
                               "evidence": [_ev(po_region, m["entity"], "roof_plan_mark", text=m["text"])],
                               "note": f"the roof plan's level mark {m['text']} ({key} of the main roof) less the "
                                       f"relative mark {float(datum_rel):+.2f} at building z 0"}
            warnings.append("roof: the roof plan's marks give the main roof "
                            + ", ".join(f"{k} {rm[k]['text']} (z {rm[k]['z']:.2f})" for k in ("ridge", "eaves")
                                        if rm.get(k)) + f" ({len(rm['marks'])} marks read)")
        # 24 Nov 2026 (real07: once its section's drawing frame was left out, the section gave a profile, read as a
        # gambrel, and the roof plan's hip roof was lost; review of f706c8a1: valleys of a T or U cross gable and a
        # mansard's hips are no hip roof): a section tells the slopes across one cut, never hip from gable; the roof
        # plan's hips at two or more convex corners of its eaves loop outrank a section-only flat or gable, and a
        # gambrel when the plan draws no break loop (no break line on the top plan, the inner loop no farther in than
        # an overhang)
        conv = po.get("hip_corners")
        conv = (po.get("hip_lines") or 0) if conv is None else conv
        broken = bool((plan_roof or {}).get("break_line")) or \
            float(po.get("overhang_m") or 0.0) > BREAK_LOOP_MIN_M
        st = roof.get("type")
        if roof.get("type_source") == "section" and conv >= 2 and (st in ("flat", "gable")
                                                                   or (st == "gambrel" and not broken)):
            # 4 Nov 2026 (real07, user: "also why didn't you use this to model the roof"): the roof plan draws hip and
            # valley lines; a section with no roof profile (read as flat) does not outrank it: a hip roof
            was = roof.get("type")
            kept = [a for a in roof.get("assumed") or [] if "choice across the section" not in str(a)]
            roof = dict(roof, type="hip", type_source="roof_plan",
                        evidence=list(roof.get("evidence") or []) + list(po.get("evidence") or []),
                        note=f"the roof plan {po.get('region_id')} draws hips at {conv} convex corners of its eaves "
                             f"loop: a hip roof (the section alone read {was})",
                        assumed=kept + ["pitch (the roof plan gives no slope)"])
            warnings.append(f"roof: the roof plan draws {po['hip_lines']} hip or valley lines: a hip roof, not the "
                            f"section's {was} reading")
    out["roof"] = roof

    # Site plans (registered onto the reference through the building's outline) and the north.
    # The site plan with the most evidence first (11 Oct 2026, real04: four drawings of the plot; one has the marks).
    sites = sorted(sites, key=lambda r: -(len(r.texts) + len(r.ents)))
    for r in sites:
        copies = None
        if reference is not None and reference_outline is not None and r.metres_per_unit:
            from wenart.sheets import buildings as BLD
            w_one, w_copies = [], []
            one = RG.register_site(r, reference, reference_outline, w_one)
            reg_one = (r.transform_to_building, r.registration)
            copies = BLD.site_buildings(r, plans or [reference], outlines or {reference.id: reference_outline},
                                        w_copies)
            if copies is None or (len(copies) < 2 and one):
                r.transform_to_building, r.registration = reg_one     # one building: the outline fit stays
                copies = None
                warnings.extend(w_one)
            else:
                warnings.extend(w_copies)
        site = site_of(r, warnings)
        if site is not None and copies:
            from wenart.sheets import buildings as BLD
            site["buildings"] = copies
            site["datum"] = BLD.site_datum(copies, heights)
            if len(copies) > 1:
                warnings.append(f"site plan {r.id}: {len(copies)} buildings on the plot ("
                                + ", ".join(f"{c['id']}: turned {c['rotation_deg']:.1f} deg, dz {c['dz']:+.2f} m"
                                            for c in copies) + ")")
        if site is not None and out["site"] is None:
            out["site"] = site
        north = north_of(r)
        if north is None or out["north"] is not None:
            continue
        reg = r.registration or {}
        if r.transform_to_building is None:
            warnings.append(f"site plan {r.id}: north arrow drawn but the site plan is not registered: north unknown")
            continue
        rot = float(reg.get("rotation_deg") or 0.0)
        north["value"] = round((north["value"] + rot) % 360.0, 1) + 0.0
        north["note"] = (f"north points from the arrow's centre to its N; value = compass bearing of the building's +Y "
                         f"(the site plan turned {rot:.0f} deg onto the building)")
        out["north"] = north

    # Elevations: z in building z (level mark or ground line), the viewer's direction from the side and the north.
    datum = (heights.get("datum") or {}).get("value")
    grounds = [g["z"]["value"] for g in heights.get("ground") or [] if g["z"].get("value") is not None]
    ground_z = sum(grounds) / len(grounds) if grounds else None
    north_deg = (out["north"] or {}).get("value")
    # Round S8 (14 Dec 2026): a curved roof the section or an elevation draws (decision order b, c, d of the roof type)
    out["roof"] = vault_decision(out["roof"], plan_roof, sections or ([section.region] if section is not None else []),
                                 elevations, cut, heights, north_deg, section, warnings, conflict,
                                 covering_of(elevations), roof_hint, _footprint_short_m(building_outline, reference_outline, outlines))
    out["roof"] = attic_over_roof(out["roof"], section, warnings)
    from wenart.sheets import elevation_sizes as ESZ
    # round S14: a region that holds several titled views (four elevations side by side) is read one view at a time
    views = [(parent, v) for parent in elevations for v in ESZ.split_views(parent)]
    for parent, r in views:
        zmap = elevation_z(r, datum, ground_z)
        if zmap is not None and zmap.get("warning"):
            warnings.append(zmap["warning"])
        entries, seen = facade_of(r, zmap, north_deg, warnings)
        # 30 Nov 2026 (round 5c-B, B4, audit rule R11): the elevation as data: its level marks (what each marks, in
        # building z) and an evidence per opening it draws
        from wenart.sheets import elevation_data as ED
        try:
            seen["marks"] = ED.marks(r, zmap)
        except Exception as exc:  # noqa: BLE001 - listed: the elevation keeps its openings
            warnings.append(f"elevation {r.id}: level marks not read ({type(exc).__name__}: {exc})")
        ED.with_evidence(seen, r)
        # review R8: the record keeps the drawn region's id; the view is its own field (``view``: the side word, ``view_box``: its page box)
        view = None if r.id == parent.id else r.id[len(parent.id) + 1:]
        for rec in (seen, entries):
            ESZ.to_parent(rec, r.id, parent.id, view)
        if view is not None:
            seen["view"], seen["view_box"] = view, [round(float(v), 3) for v in r.geometry_box]
        out["facade"].extend(entries)
        out["openings_seen"].append(seen)
    return out
