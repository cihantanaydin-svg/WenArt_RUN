"""The openings' cut lines (round C1, 5 Dec 2026; the coordinator's diagnosis of real17's shower doors, UL-C1).

What: some drawings mark every door and window opening with two "cut lines" along the wall, one on each face line,
exactly from jamb to jamb (real17: layer 'duvar-kesim', 56 of its 58 strokes, the 20 doors and 9 windows). The wall
reader joins such a layer to the walls (a wall layer by its name), so a pair of cut lines that stands where no gap is
read (a sliding door drawn as a leaf beside the wall: nothing inside the span) is read as a piece of wall and closes
the opening. This module learns the convention from the drawing and reads the lone pairs as the openings they are.

How (``read_spans``, pure, after the openings are read):

1. Census. The straight pieces of the wall strokes (the strokes the wall reader took as wall material) on the plan's
   axes are paired per layer: two parallel pieces of one layer 0.04-0.60 m apart whose ends agree within 0.12 m. A pair
   *stands on an opening* when its ends are within 0.12 m of the jambs of a read opening (door, window, opening) whose
   line runs between the two pieces' offsets. A layer with at least ``MIN_PAIRS`` pairs on openings and at least
   ``MIN_SHARE`` of its strokes (>= 0.25 m long) in such pairs is the page's *opening cut-line layer*. The census is
   written to the level's notes and report (layer, pairs on openings, pairs elsewhere, strokes, share).
2. For such a layer, every remaining pair that stands on no opening, lies in a wall of the reading (the wall's band
   round its line, along its length), is the only wall material of its span (no other layer's wall piece runs along it
   or crosses it) and is closed at both ends (a wall piece of another layer runs on from the end, or a wall piece
   crosses the band within 0.10 m of it) is an opening span, not a wall. The wall stays; the span goes through the
   normal gap typing (``openings.classify_gap`` on a gap of the span, the pair's strokes owned: swing, named door,
   window lines, sliding leaves ...); a leaf on a door layer beside the wall, thin, parallel, overlapping the span (up
   to 1.6 x its width: a sliding leaf drawn half open is longer than the opening it closes) is a sliding door; a door
   word or door block near the span makes it an unverified door; else an unclassified opening (low confidence, an RC7
   place). Width = the span.
   Refused pairs (each one a note with its stroke ids and the reason, and an entry of ``Result.refused``): the host
   wall's thickness is not the pair's spacing within 0.03 m or a line is off its face (a niche, a pilaster); a stroke
   of the cut layer itself crosses the band at an end or inside the span (a closed box: a column or a pier drawn on
   the cut layer); a span nothing types (no gap type, leaf, door word or block) under 0.60 m, or on an outer wall (a
   point 0.30 m past a face lies outside the walls' filled outline), which is listed for review, never built.
   The evidence of an opening carries ``census_share`` (the layer's share of strokes in pairs on openings); it is no
   margin between candidates and the rule has none: the census is a gate, not a ranking.
3. The rule opens nothing without such a pair; nothing under ``MIN_PAIRS`` or ``MIN_SHARE``; a layer the drawing uses
   for walls elsewhere (its pairs are partitions: low share) is never touched; the decision is per page.

Why: UL262 (a layer word is a feature, never the only evidence): the layer is joined by its name AND found by what it
draws. The switch is ``rule_guards`` key ``cut_line_openings`` (audit id RC1-CUTLINE).

Everything in the aligned frame of the walls (the dominant direction); walls at other angles pass untouched.
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field
from typing import Optional

from wenart.ingest.generic import layer_names as LN
from wenart.ingest.generic import openings as O

KEY = "cut_line_openings"
RULE_ID = "RC1-CUTLINE"
MIN_PAIRS = 4                    # pairs on read openings that make a layer the page's cut-line layer ...
MIN_SHARE = 0.80                 # ... and the share of its strokes that stand in such pairs
END_TOL_M = 0.12                 # a pair's ends are this close to its opening's jambs (and to each other)
FACE_GAP_M = (0.04, 0.60)        # the two pieces of a pair lie this far apart (a wall's thickness)
SPAN_M = (O.GAP_MIN_M, O.GAP_MAX_M)   # an opening span (the gap reader's range)
CLOSE_M = 0.10                   # a wall piece closes a span's end within this
BAND_M = 0.05                    # a piece runs "along" the band within this of the pair's faces
HOST_SLACK_M = 0.06              # the pair lies in the host wall within half its thickness plus this
FACE_TOL_M = 0.03                # fix C1-2: the pair's spacing is the host wall's thickness and its lines lie on the faces
BOX_COVER = 0.80                 # a stroke across the pair covers this share of the wall's thickness (cut_span_door's jamb figure)
UNTYPED_MIN_M = 0.60             # fix C1-3: a span nothing types (no gap type, leaf, door word or block) is a door's width at least
EXTERIOR_PROBE_M = 0.30          # ... and on an outer wall (a point this far past a face lies outside the outline) it is not built
LEAF_LEN = (0.45, 1.60)          # a sliding leaf beside the span: x its width (half open: longer than the gap)
AXIS_TOL_DEG = 3.0
# layers of these roles never draw wall material (a door's leaf, a window's lines, furniture, texts ...)
NOT_WALL_ROLES = frozenset({"door", "window", "glass", "sill", "furniture", "sanitary", "dimension", "axis", "stair",
                            "text", "section", "site", "finish"})
OPENING_KINDS = ("door", "window", "opening")


@dataclass
class Seg:
    layer: str
    axis: str            # "h" | "v" in the aligned frame
    off: float           # across (y for h, x for v)
    a: float             # along, a < b
    b: float
    sid: str


@dataclass
class Pair:
    layer: str
    axis: str
    o0: float
    o1: float
    a: float
    b: float
    ids: tuple
    on: Optional[object] = None      # the opening it stands on (census), else None


@dataclass
class Result:
    openings: Optional[list] = None  # the openings with the new ones added, None when nothing was opened
    census: list = field(default_factory=list)     # one dict per layer with pairs on openings
    notes: list = field(default_factory=list)
    opened: list = field(default_factory=list)     # one dict per opened span (for the report)
    owned: set = field(default_factory=set)        # stroke ids the new openings own
    refused: list = field(default_factory=list)    # lone pairs left as walls, with the reason


def _segments(strokes, wall_ids, theta: float) -> list[Seg]:
    out = []
    tol = math.sin(math.radians(AXIS_TOL_DEG))
    for st in strokes:
        if (wall_ids is not None and st.id not in wall_ids) or st.arc or len(st.pts) < 2:
            continue
        pts = [O._rot(p, -theta) for p in st.pts]
        if st.closed and len(pts) > 2:
            pts = pts + [pts[0]]
        for p, q in zip(pts, pts[1:]):
            d = math.dist(p, q)
            if d < 0.05:
                continue
            dx, dy = q[0] - p[0], q[1] - p[1]
            if abs(dy) <= d * tol:
                a, b = sorted((p[0], q[0]))
                out.append(Seg(str(st.layer), "h", (p[1] + q[1]) / 2.0, a, b, st.id))
            elif abs(dx) <= d * tol:
                a, b = sorted((p[1], q[1]))
                out.append(Seg(str(st.layer), "v", (p[0] + q[0]) / 2.0, a, b, st.id))
    return out


def _pairs(segs: list[Seg]) -> tuple[list[Pair], set]:
    """Pairs of one layer's pieces: parallel, ``FACE_GAP_M`` apart, ends within ``END_TOL_M`` of each other (greedy,
    nearest offset first, a piece in one pair). Also the indices of the pieces paired."""
    pairs, used = [], set()
    for axis in ("h", "v"):
        mine = sorted((i for i, s in enumerate(segs) if s.axis == axis and s.b - s.a >= SPAN_M[0]),
                      key=lambda i: segs[i].off)
        offs = [segs[i].off for i in mine]
        for n, i in enumerate(mine):
            if i in used:
                continue
            s = segs[i]
            best = None
            j = n + 1
            while j < len(mine) and offs[j] - s.off <= FACE_GAP_M[1]:
                k = mine[j]
                t = segs[k]
                gap = t.off - s.off
                if k not in used and gap >= FACE_GAP_M[0] and abs(t.a - s.a) <= END_TOL_M \
                        and abs(t.b - s.b) <= END_TOL_M and (best is None or gap < best[0]):
                    best = (gap, k)
                j += 1
            if best is not None:
                k = best[1]
                t = segs[k]
                used.update((i, k))
                pairs.append(Pair(s.layer, axis, s.off, t.off, (s.a + t.a) / 2.0, (s.b + t.b) / 2.0, (s.sid, t.sid)))
    return pairs, used


def _opening_index(openings: list, theta: float) -> dict:
    """``{axis: ([along centres], [(along, across, width, opening)])}`` of the read openings in the aligned frame."""
    out: dict = {"h": [], "v": []}
    for o in openings:
        if getattr(o, "virtual", False) or o.kind not in OPENING_KINDS or not float(o.width or 0.0):
            continue
        ang = (float(o.rotation_deg) - theta) % 180.0
        if min(ang, 180.0 - ang) <= AXIS_TOL_DEG * 2:
            axis = "h"
        elif abs(ang - 90.0) <= AXIS_TOL_DEG * 2:
            axis = "v"
        else:
            continue
        c = O._rot(o.center, -theta)
        out[axis].append((c[0] if axis == "h" else c[1], c[1] if axis == "h" else c[0], float(o.width), o))
    return {ax: (sorted(v, key=lambda r: r[0])) for ax, v in out.items()}


def _on_opening(p: Pair, index: dict):
    rows = index.get(p.axis) or []
    alongs = [r[0] for r in rows]
    mid = (p.a + p.b) / 2.0
    lo = bisect.bisect_left(alongs, mid - SPAN_M[1])
    hi = bisect.bisect_right(alongs, mid + SPAN_M[1])
    for along, across, width, o in rows[lo:hi]:
        if abs(p.a - (along - width / 2.0)) <= END_TOL_M and abs(p.b - (along + width / 2.0)) <= END_TOL_M \
                and abs(across - (p.o0 + p.o1) / 2.0) <= (p.o1 - p.o0) / 2.0 + 0.10:
            return o
    return None


def census(strokes, wall_ids, openings: list, theta: float):
    """``(rows, lone, segs_by_layer)``: the census of every layer that has pairs standing on read openings (a dict per
    layer: ``layer``, ``pairs_on_openings``, ``pairs_elsewhere``, ``strokes_on``, ``strokes_elsewhere``, ``share``,
    ``is_cut_layer``) and the pairs standing on no opening of the layers that qualify (pure)."""
    segs = _segments(strokes, wall_ids, theta)
    by_layer: dict = {}
    for s in segs:
        by_layer.setdefault(s.layer, []).append(s)
    index = _opening_index(openings, theta)
    rows, lone = [], []
    for layer, ls in sorted(by_layer.items()):
        pairs, used = _pairs(ls)
        for p in pairs:
            p.on = _on_opening(p, index)
        on = [p for p in pairs if p.on is not None]
        if not on:
            continue
        off = [p for p in pairs if p.on is None]
        s_on = 2 * len(on)
        s_off = sum(1 for s in ls if s.b - s.a >= SPAN_M[0]) - s_on
        share = s_on / max(s_on + s_off, 1)
        ok = len(on) >= MIN_PAIRS and share >= MIN_SHARE
        rows.append({"layer": LN.base_layer(layer) or layer, "pairs_on_openings": len(on),
                     "pairs_elsewhere": len(off), "strokes_on": s_on, "strokes_elsewhere": max(s_off, 0),
                     "share": round(share, 3), "is_cut_layer": ok})
        if ok:
            lone.extend(off)
    return rows, lone, by_layer


def _other_material(by_layer: dict, layer: str) -> list[Seg]:
    out = []
    for name, ls in by_layer.items():
        if name == layer or LN.layer_roles(name) & NOT_WALL_ROLES:
            continue
        out.extend(ls)
    return out


def _end_closed(p: Pair, end: float, which: str, material: list[Seg]) -> Optional[str]:
    """How the span's end (``which``: "a" | "b" at along position ``end``) is closed by a wall piece of another layer,
    or None: a piece along a face that ends there, or a piece across the band within ``CLOSE_M`` of it."""
    lo, hi = p.o0 - BAND_M, p.o1 + BAND_M
    for s in material:
        if s.axis == p.axis:
            if (abs(s.off - p.o0) <= BAND_M or abs(s.off - p.o1) <= BAND_M) and s.b - s.a > 0.05:
                near = s.b if which == "a" else s.a
                far = s.a if which == "a" else s.b
                outward = far < near - 0.05 if which == "a" else far > near + 0.05
                if abs(near - end) <= CLOSE_M and outward:
                    return f"{s.sid} runs on from it"
        elif abs(s.off - end) <= CLOSE_M and s.a <= hi and s.b >= lo:
            return f"{s.sid} crosses the band"
    return None


def _only_material(p: Pair, material: list[Seg]) -> Optional[str]:
    """The id of another layer's wall piece that runs along the span or crosses its inside, else None."""
    lo, hi = p.o0 - BAND_M, p.o1 + BAND_M
    for s in material:
        if s.axis == p.axis:
            if lo <= s.off <= hi and min(s.b, p.b) - max(s.a, p.a) > 0.05:
                return s.sid
        elif p.a + CLOSE_M < s.off < p.b - CLOSE_M and s.a <= hi and s.b >= lo:
            return s.sid
    return None


def _host(pieces: list, p: Pair):
    """``(wall piece, None)`` that carries the pair, else ``(None, why)``: ``"none"`` no wall of the reading runs there;
    ``"niche"`` a wall runs there but the pair is no section of it (its spacing is not the wall's thickness within
    ``FACE_TOL_M`` or a line is off a face: a niche's face line and its recessed back line, a pilaster)."""
    mid = (p.o0 + p.o1) / 2.0
    best = None
    for w in pieces:
        if w.axis != p.axis:
            continue
        if abs(w.c - mid) <= w.t / 2.0 + HOST_SLACK_M and w.a - 0.05 <= p.a and p.b <= w.b + 0.05:
            if best is None or abs(w.c - mid) < abs(best.c - mid):
                best = w
    if best is None:
        return None, "none"
    if abs((p.o1 - p.o0) - best.t) > FACE_TOL_M or abs(p.o0 - (best.c - best.t / 2.0)) > FACE_TOL_M \
            or abs(p.o1 - (best.c + best.t / 2.0)) > FACE_TOL_M:
        return None, "niche"
    return best, None


def _closed_box(p: Pair, same: list) -> Optional[str]:
    """The id of a stroke of the cut layer itself that crosses the pair's band at an end of the span or inside it: the
    pair is then two sides of a closed box (a column or a pier drawn on the cut layer), not an opening's jamb-to-jamb
    marks (pure)."""
    need = BOX_COVER * (p.o1 - p.o0)
    for s in same:
        # (a stroke may hold both sides of the pair and a cross side: a column drawn as one closed polyline; the axis
        # test leaves out the pair's own sides, so the stroke id is no test)
        if s.axis != p.axis and p.a - CLOSE_M <= s.off <= p.b + CLOSE_M \
                and min(s.b, p.o1) - max(s.a, p.o0) >= need:
            return s.sid
    return None


def _on_outer_wall(walls: list, host, mid: float, theta: float) -> bool:
    """Whether a point ``EXTERIOR_PROBE_M`` past either face of the host wall, at ``mid`` along it, lies outside the
    filled outline of the walls (the outer ring of every connected wall part; courtyards and rooms are inside)."""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union

    polys = [LineString([w.start, w.end]).buffer(w.thickness / 2.0, cap_style=2, join_style=2)
             for w in walls if not getattr(w, "virtual", False)]
    if not polys:
        return False
    union = unary_union(polys).buffer(0.002, join_style=2).buffer(-0.002, join_style=2)
    filled = [part.exterior for part in getattr(union, "geoms", [union])]
    from shapely.geometry import Polygon
    filled = [Polygon(r) for r in filled]
    for sign in (-1.0, 1.0):
        d = host.c + sign * (host.t / 2.0 + EXTERIOR_PROBE_M)
        q = O._rot((mid, d) if host.axis == "h" else (d, mid), theta)
        if not any(f.contains(Point(q)) for f in filled):
            return True
    return False


def _door_hint(hints: list, centre, reach: float = O.SLIDING_TEXT_REACH_M) -> Optional[str]:
    best = None
    for c, what in hints or []:
        d = math.dist(c, centre)
        if d <= reach and (best is None or d < best[0]):
            best = (d, what)
    return f"{best[1]} {best[0]:.2f} m away" if best else None


def _beside_leaf(g: "O.Gap", index: "O.StrokeIndex", owned: set) -> list:
    """Thin shapes on a door layer (or in a door block) beside the wall, parallel to the span, overlapping it by
    ``SLIDING_OVERLAP`` of its width, within ``SLIDING_REACH_M`` of a face, ``LEAF_LEN`` x its width long: the leaf of
    a sliding door drawn half open (pure)."""
    out = []
    for it in index.query(g.rect(grow_face=O.SLIDING_REACH_M + 0.02)):
        if it.st.id in owned or not O._on_door_layer(it.st) or len(it.pts) < 2:
            continue
        xs, ys = [q[0] for q in it.pts], [q[1] for q in it.pts]
        along = (max(xs) - min(xs)) if g.axis == "h" else (max(ys) - min(ys))
        across = (max(ys) - min(ys)) if g.axis == "h" else (max(xs) - min(xs))
        lo, hi = (min(xs), max(xs)) if g.axis == "h" else (min(ys), max(ys))
        mid = ((min(ys) + max(ys)) / 2.0 - g.c) if g.axis == "h" else ((min(xs) + max(xs)) / 2.0 - g.c)
        if across > O.LEAF_WIDTH_M or not LEAF_LEN[0] * g.width <= along <= LEAF_LEN[1] * g.width:
            continue
        if min(hi, g.b) - max(lo, g.a) < O.SLIDING_OVERLAP * g.width or abs(mid) > g.t / 2.0 + O.SLIDING_REACH_M:
            continue
        out.append(it)
    return out


def read_spans(walls2: list, openings: list, strokes_m: list, wall_ids, owned, file_rel: str, page_no: int,
               units_to_m: Optional[float], door_hints: Optional[list] = None,
               building: Optional[dict] = None) -> Result:
    """The module docstring's rule on one page: ``Result.openings`` is the openings with the opened spans added, or
    None when nothing was opened (pure; the walls are never changed). ``door_hints``: ``[(point, what)]``, the door
    words and door blocks of the page (``core._door_evidence``), page metres. ``building``: the building dict the rule
    switch looks in (the brief's ``rules_off``, ``level_inference.rules_off``), None when there is none yet."""
    from wenart.ingest import rule_guards as RG

    res = Result()
    if not RG.active("cut_line_openings", building) or not walls2 or not wall_ids:
        return res
    theta = O.dominant_angle(walls2)
    rows, lone, by_layer = census(strokes_m, wall_ids, openings, theta)
    res.census = rows
    cut_layers = [r for r in rows if r["is_cut_layer"]]
    for r in rows:
        if r["pairs_on_openings"] < MIN_PAIRS:
            continue                       # (the report holds every layer; the notes name the layers that came near)
        res.notes.append(
            f"cut-line census of '{r['layer']}': {r['pairs_on_openings']} pair(s) on the spans of read openings, "
            f"{r['pairs_elsewhere']} elsewhere ({r['strokes_on']} of {r['strokes_on'] + r['strokes_elsewhere']} "
            f"strokes, share {r['share']:.2f}): " + (f"the page's opening cut-line layer ({RULE_ID})" if r["is_cut_layer"]
                                                     else f"not one (needs >= {MIN_PAIRS} pairs and share >= "
                                                          f"{MIN_SHARE:.2f}): its pairs stay wall"))
    if not cut_layers or not lone:
        return res
    pieces, _others = O.pieces_of(walls2, theta)
    index = None
    same_layer = None
    ctx = O._Ctx(file_rel, page_no, units_to_m, theta, False)
    out = list(openings)
    owned_all = set(owned or ())
    for p in sorted(lone, key=lambda q: (q.axis, q.o0, q.a)):
        where = f"the pair {p.ids[0]} + {p.ids[1]} ({p.b - p.a:.2f} m)"
        row = next(r for r in cut_layers if r["layer"] == (LN.base_layer(p.layer) or p.layer))

        def refuse(why: str, review: bool = False, _p=p, _where=where) -> None:
            """Every pair left as wall is logged: the refusal list of the report and a note with the strokes."""
            res.refused.append({"pair": list(_p.ids), "why": why, **({"review": True} if review else {})})
            res.notes.append(f"{_where} left as wall: {why}")

        if not SPAN_M[0] <= p.b - p.a <= SPAN_M[1]:
            refuse(f"its length is no opening's ({SPAN_M[0]:.2f}-{SPAN_M[1]:.1f} m)")
            continue
        host, why_host = _host(pieces, p)
        if host is None and why_host == "niche":
            refuse("a wall runs there but the pair is no section of it (its spacing is not the wall's thickness, or a "
                   "line is off a face): a niche or a pilaster, not an opening")
            continue
        if host is None:
            refuse("no wall of the reading carries it: nothing to cut")
            continue
        if same_layer is None:                  # every stroke of the layer, wall material or not: a column's sides are short
            same_layer = {}
            for sg in _segments(strokes_m, None, theta):
                same_layer.setdefault(sg.layer, []).append(sg)
        box = _closed_box(p, same_layer.get(p.layer) or [])
        if box:
            refuse(f"a stroke of the cut layer itself ({box}) crosses the band at its end or inside it: a closed box "
                   f"(a column or a pier drawn on the cut layer)")
            continue
        material = _other_material(by_layer, p.layer)
        blocker = _only_material(p, material)
        if blocker:
            refuse(f"wall material of another layer runs along or across it ({blocker}): the wall continues")
            continue
        ends = (_end_closed(p, p.a, "a", material), _end_closed(p, p.b, "b", material))
        if not all(ends):
            refuse("it stands between no two wall ends of another layer")
            continue
        mid = (p.a + p.b) / 2.0
        c_page = O._rot((mid, host.c) if host.axis == "h" else (host.c, mid), theta)
        if any(not o.virtual and o.kind in OPENING_KINDS and _same_line(o, host, theta)
               and abs(_along(o, host, theta) - mid) < (float(o.width) + (p.b - p.a)) / 2.0 - 0.05 for o in out):
            refuse("an opening is read there already")
            continue
        if index is None:
            index = O.StrokeIndex(strokes_m, theta)
        g = O.Gap(kind="run", axis=host.axis, c=host.c, t=host.t, a=p.a, b=p.b, pieces=[host])
        g.run_len = host.b - host.a
        pair_ids = set(p.ids)
        O.classify_gap(g, index, owned_all | pair_ids)
        how, low = None, False
        if g.cls in ("closed", "open"):
            refuse(f"the gap reader reads its span as {g.cls}: the wall continues")
            continue
        hint = _door_hint(door_hints, c_page)
        if g.cls in ("empty", "unclassified"):
            leaves = _beside_leaf(g, index, owned_all | pair_ids)
            if leaves:
                g.cls = "door"
                g.found = {"arcs": [], "arc": [], "hinges": [], "leaves": leaves, "leaf": True, "swing": 0.0,
                           "radius": None, "double": False, "sliding": True}
                how = (f"a leaf on a door layer ({', '.join(it.st.id for it in leaves[:3])}) lies beside the wall "
                       f"over the span (a sliding door drawn half open)" + (f"; {hint}" if hint else ""))
        if how is None and g.cls in ("empty", "unclassified") and not hint:
            # fix C1-3: a span nothing types is no door's width under 0.60 m, and on an outer wall it is never built
            # (a hole in the facade): it is listed for review
            if p.b - p.a < UNTYPED_MIN_M:
                refuse(f"nothing types it (no symbol, leaf, door word or block) and it is under {UNTYPED_MIN_M:.2f} m: "
                       f"no opening's width")
                continue
            if _on_outer_wall(walls2, host, mid, theta):
                refuse("a span of the drawing's cut lines on an outer wall with no symbol: a window not read? "
                       "(listed for review, not built)", review=True)
                continue
        item = O._opening(g, ctx, lambda corners: False)
        if how is None and g.cls in ("empty", "unclassified"):
            if hint:
                item = _hinted_door(item, g, ctx, hint)
                how = f"{hint}: a door (its leaf is not drawn)"
            else:
                item.status = "unverified"
                how = "no symbol is drawn in or beside it: an unclassified opening"
            low = True
        if how is None:
            how = f"the span read by the gap rules as a {item.kind}" + (f" ({item.operation})" if item.operation else "")
        res_ev = dict(item.evidence or {})
        share = float(row["share"])
        res_ev.update(rule="cut_line_opening", rule_id=RULE_ID, decided_by="rule", census_share=share,
                      confidence=round(min(float(res_ev.get("confidence") or share), share, 0.5 if low else 1.0), 3),
                      cut_lines=list(p.ids), cut_line_layer=row["layer"],
                      census={k: row[k] for k in ("pairs_on_openings", "pairs_elsewhere", "share")},
                      reason=(f"the pair of cut lines {p.ids[0]} + {p.ids[1]} on '{row['layer']}' ({p.b - p.a:.2f} m, "
                              f"jamb to jamb along the wall) is the opening's mark on this drawing ({row['pairs_on_openings']} "
                              f"of its {row['pairs_on_openings'] + row['pairs_elsewhere']} pairs stand on read "
                              f"openings, share {share:.2f}); no wall of another layer runs along it and both ends "
                              f"are wall ends ({ends[0]}; {ends[1]}): {how}"))
        note = str(res_ev.get("note") or "")
        res_ev["note"] = (note + "; " if note else "") + how
        item.evidence = res_ev
        out.append(item)
        used = pair_ids | {it.st.id for it in (g.found.get("leaves") or [])}
        res.owned |= used
        owned_all |= used
        res.opened.append({"pair": list(p.ids), "kind": item.kind, "width": round(float(item.width), 3),
                           "operation": getattr(item, "operation", None), "status": item.status,
                           "centre": [round(c, 4) for c in item.center], "how": how})
        res.notes.append(f"{where} opened: {item.kind} {float(item.width):.2f} m ({how})")
    if res.opened:
        res.openings = out
    return res


def _along(o, host, theta: float) -> float:
    c = O._rot(o.center, -theta)
    return c[0] if host.axis == "h" else c[1]


def _same_line(o, host, theta: float) -> bool:
    c = O._rot(o.center, -theta)
    across = c[1] if host.axis == "h" else c[0]
    ang = (float(o.rotation_deg) - ((0.0 if host.axis == "h" else 90.0) + theta) + 90.0) % 180.0 - 90.0
    return abs(across - host.c) <= host.t / 2.0 + O.BAND_SLACK_M and abs(ang) <= 10.0


def _hinted_door(item, g, ctx, hint: str):
    """The span typed a door by a door word or a door block near it, no leaf drawn: an unverified door without a swing
    (the gap reader's ranker door, ``openings._opening``)."""
    import dataclasses

    ev = dict(item.evidence or {})
    ev["note"] = (str(ev.get("note") or "") + f"; {hint}").lstrip("; ")
    return dataclasses.replace(item, kind="door", status="unverified", evidence=ev, type_raw=None,
                               height=O.DOOR_HEIGHT_M, sill=None, assumed=["height"])
