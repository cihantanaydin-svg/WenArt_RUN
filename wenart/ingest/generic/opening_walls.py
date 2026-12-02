"""Walls made mostly of openings (round G2, G2-2, 1 Dec 2026; the bench's cause W4: 272 walls of 71 buildings with
nothing read, their doors and windows lost and the rooms behind them merged).

What: a stretch of wall between two pieces of wall material (wall ends, piers, the walls it meets) that holds a drawn
door or window across its whole width, with no wall piece read on its own axis: a balcony front of a door and a window
between two piers, a window between a pier block and a corner, a partition holding one door between two junctions. The
drawing shows the wall only as its jambs and the symbol between them, so the wall reader (which builds walls from wall
lines and fill) finds no piece on that axis, the gap reader (which looks between pieces of one axis) never looks there,
and the opening is lost. ``jamb_stubs`` finds each such symbol and gives it a jamb stub at each end, a short piece of
its axis reaching into the material it stands against; the gap reader's classifier reads the gap between the two stubs
like any other run gap (its door or window by the drawn symbol), and the wall from stub to stub hosts it. Neighbouring
openings on one line share the material between them (a door, a pier, a window; G2 re-review: also two spans whose
stretch between them is a drawn pier outline): one wall. The page is read twice where such walls are found
(``core.extract``'s ``ring``; the coordinator's W4 side effects on f3a74622 and the G2 re-review: W4's main case, a
facade of window, pier, window that the wide-gap bridge closed as one untyped gap). Early: the stubs (``stubs``: the
wall less its openings' gaps) are pieces of the gap reader's runs, which then read their openings and the spans beside
them on their line. Late: the stubs never enter the runs and the walls are put in only after the page's outer ring and
its bridges are decided (``openings.w4_place_all``, ``core.opening_walls_after``): a wall of openings is added where no
wall holds its spans and none along its line overlaps it, or its openings replace the untyped gaps a wall read there
holds between its jambs (or an opening that read its very symbol on another wall). The early reading is kept only when,
against the reading without W4, nothing changes beyond the spans and the runs they joined (``core.w4_early_check``:
every wall, opening and face element by element; a part comes back from the site only when it closes a labelled room),
else the late one; either way its rule tag survives every later pass (the W13 join carries it), every face it closes or
splits is a note, and no face before it, labelled or not, loses its identity. A
door's wall is the band its own line shows (its swing is drawn at a face, so its chord is no axis): the same line's wall
beyond a jamb (a partition going on past the side wall the door stands against), else a jamb along the axis (a pier or
wall end of its line) or the cut through a material outline at the end; never the length of a wall across the axis (G2
review: b18033, b535, b2440 took a side wall piece's length as the band); a door between walls that run on past it
shows no band and is left. A window keeps its lines' spread, or the band of the same line's wall beyond a jamb that
holds them.

The symbols: a door swing (an arc of a door's size and sweep on a layer a swing may be drawn on) with its leaf by the
end-point rule (the closed side, hinge to the arc's other end, is the span), or a window band (two or more lines of a
window or glass layer along one axis, of one extent, the band 5-60 cm wide). A span is used only when:

- no wall piece is read on its axis there, nor touches either end on its axis (the run and end gaps read those);
- each end lies on wall material of another piece (within ``JAMB_TOL_M``), that material reaching past the end;
- nothing stands along it: no wall piece runs beside the span over ``ALONG_SHARE`` of it (a counter, a wardrobe front,
  a sliding track or a radiator against a wall stands along it; a wall made of openings has material only at its ends);
- its lines are on no furniture, sanitary, stair, finish or hatch layer and in no furniture block, and no railing,
  counter or cupboard word names their layer; a window band is no run of treads or slats (no further lines of its
  extent beside the band, ``TREAD_LINES``);
- the gap reader, asked first on the two stubs, reads the very symbol there (a door for a swing, a window for a band);
- its line does not go on within ``FACADE_RUN_M`` as joinery the rule cannot close (a glazed facade, synthetic-10) with
  no wall piece and no pier outline filling the stretch between them (G2 review, probe W4-7: a pier drawn as an outline
  separates two spans).

Every span considered is an ``opening_wall`` record in the Milestone 14 decision log (its rule: the stubs made or the
reason they were not), and every stub carries its rule and reason in its evidence. Why: G1 review lesson UL609 (b208's
balcony front) and the bench's W4 cause. How: pure geometry in the gap reader's aligned frame.
"""
from __future__ import annotations

import dataclasses
import math
from typing import Optional

from wenart.ingest.model import WallItem

JAMB_TOL_M = 0.05               # a span's end lies this close to the wall material it stands against
OWN_END_M = 0.10                # a piece of the span's own line ending this close to it: the run and end gaps read it
STUB_REACH_M = 0.60             # a stub runs into that material up to this far (to its far side when nearer)
STUB_MIN_M = 0.05               # ... and at least this far (material beyond the end)
SPAN_MIN_M = 0.40               # a door or window span at least this wide ...
SPAN_MAX_M = 3.0                # ... and at most this (``openings.GAP_MAX_M``)
BAND_T_M = (0.05, 0.60)         # a window band (its lines' spread) of a wall's thickness
LINE_END_M = 0.03               # the lines of one window band end within this of each other
AXIS_TOL_DEG = 3.0              # a span along a plan axis within this
ALONG_SHARE = 0.3               # wall material beside the span over this share of it: it stands along a wall
ALONG_REACH_M = 0.05            # ... beside: within this of the span's band
WINDOW_LINES_MAX = 4            # a window band draws at most this many lines (frames and glass); more: slats, treads
TREAD_LINES = 2                 # this many more lines of the band's extent just beside it: treads, slats, a hatch
TREAD_REACH_M = 0.60            # ... within this beyond the band
MATERIAL_ROLES = frozenset(("wall", "plaster", "structure"))   # closed outlines of these layers are jamb material ...
MATERIAL_MIN_M2 = 0.005         # ... of at least this area
ANCHOR_M = 0.05                 # one jamb is a wall piece read, or drawn material this close to one (else no stubs)
JOIN_M = 0.01                   # a wall of openings reaches this far into a jamb that is a wall piece (it touches it)
FACADE_RUN_M = 3.5              # a made span this near a refused symbol of its line (no wall between): a glazed facade
FACADE_RUN_WHY = ("no wall material", "neither end is a wall", "no jamb shows", "the gap reader reads")
PARALLEL_MIN_M = 0.05           # a wall piece more than this off the span's line (not its own line) ...
PARALLEL_REACH_M = 0.30         # ... within half the two thicknesses plus this across ...
PARALLEL_COVER = 0.5            # ... running on behind the span over this share of it (the symbol drawn in front of
                                # it: real17's French window in a bay), or ...
PARALLEL_ALONG_M = 0.60         # ... its pieces ending this near both ends of the span, leaving it open: that wall's
                                # gap, whose opening the symbol is (drawn off the wall's line)
REFUSE_ROLES = frozenset(("furniture", "sanitary", "stair", "finish", "hatch", "dimension", "axis", "text", "site"))
REFUSE_WORDS = frozenset(("KORKULUK", "RAILING", "RAIL", "GUARD", "PARAPET", "TEZGAH", "COUNTER", "DOLAP", "GARDIROP",
                          "WARDROBE", "CUPBOARD", "CABINET", "RAY", "TRACK", "PERVAZ", "SKIRTING", "SUPURGELIK",
                          "ESIK", "THRESHOLD", "BASAMAK", "TREAD", "RADYATOR", "RADIATOR", "PETEK"))
RULE_MADE = "w4_jamb_stubs"


def _layer_refused(st) -> Optional[str]:
    from wenart.ingest.generic import layer_names as LN
    from wenart.ingest.generic import openings as O
    roles = LN.layer_roles(getattr(st, "layer", None)) | ({LN.layer_role(st.layer)} if st.layer else set())
    bad = roles & REFUSE_ROLES
    if bad:
        return f"layer '{st.layer}' ({sorted(bad)[0]})"
    words = LN._words(st.layer or "") | {w for part in (st.block or "").split("/") for w in LN._words(part)}
    hit = words & REFUSE_WORDS
    if hit:
        return f"'{sorted(hit)[0]}' in its layer or block"
    if O.furniture_line(st):
        return f"a line of the furniture block '{O.furniture_line(st)}'"
    return None


def _door_spans(index, owned: set) -> list[dict]:
    """Door swings with their leaf (the end-point rule of ``openings._continuous_symbols``, or a thin shape leaf) as
    spans ``{kind, axis, c, lo, hi, t, ids, note}`` in the aligned frame (closed side: hinge to the arc's other end)."""
    from wenart.ingest.generic import openings as O
    out = []
    for it, arc in O._arcs_in(index.items):
        if it.st.id in owned or not O.swing_layer_ok(it.st):
            continue
        r = arc["radius"]
        lo_r = O.CONTINUOUS_RADIUS_M[0] if O._on_door_layer(it.st) else O.CONTINUOUS_RADIUS_ANY_M
        if not (lo_r <= r <= O.CONTINUOUS_RADIUS_M[1] and O.SWEEP_DEG[0] <= arc["sweep"] <= O.SWEEP_DEG[1]):
            continue
        hinge = arc["center"]
        found, best = None, None
        for tip, other in ((arc["end"], arc["start"]), (arc["start"], arc["end"])):
            tol = O.END_POINT_TOL_M
            for leaf in index.query((tip[0] - tol, tip[1] - tol, tip[0] + tol, tip[1] + tol)):
                if leaf is it or leaf.st.id in owned or len(leaf.pts) < 2:
                    continue
                for a, b in ((leaf.pts[0], leaf.pts[-1]), (leaf.pts[-1], leaf.pts[0])):
                    if math.dist(a, tip) > tol:
                        continue
                    w = math.dist(b, a)
                    if w <= 0 or abs(math.dist(b, other) - w) > 2 * tol:
                        continue
                    err = math.dist(b, hinge) + math.dist(a, tip) + abs(math.dist(b, other) - w)
                    if best is None or err < best - 1e-9:
                        best, found = err, (leaf, b, other, [it.st.id, leaf.st.id])
        if found is None:
            shape, ids = O._shape_leaf(it, arc, index, owned)
            if shape:
                found = (shape[0], shape[1], shape[3], [it.st.id] + list(ids))
        if found is None:
            continue
        leaf, hinge_pt, closed, ids = found
        why = _layer_refused(it.st) if not O._on_door_layer(it.st) else None
        span = _axis_span(hinge_pt, closed)
        if span is None:
            continue
        mid = O._arc_mid(arc)                           # the side the leaf swings to (the room, not the wall)
        off = (mid[1] if span["axis"] == "h" else mid[0]) - span["c"]
        span["swing"] = 1 if off > 0.02 else -1 if off < -0.02 else 0
        span.update(kind="door", ids=ids, refused=why, strokes=[it.st, leaf.st],
                    note=f"a door swing of {r:.2f} m with its leaf ({it.st.layer})")
        out.append(span)
    # a double door: two swings whose closed sides meet on one line are one span
    out.sort(key=lambda s: (s["axis"], round(s["c"], 2), s["lo"]))
    merged = []
    for s in out:
        m = merged[-1] if merged else None
        if m and m["axis"] == s["axis"] and abs(m["c"] - s["c"]) <= 0.03 and abs(s["lo"] - m["hi"]) <= JAMB_TOL_M \
                and s["hi"] - m["lo"] <= SPAN_MAX_M:
            m["hi"] = max(m["hi"], s["hi"])
            m["ids"] = m["ids"] + s["ids"]
            m["strokes"] = m["strokes"] + s["strokes"]
            m["refused"] = m["refused"] or s["refused"]
            m["note"] = "a double door: " + m["note"] + " and " + s["note"]
            continue
        merged.append(s)
    return merged


def _axis_span(p, q) -> Optional[dict]:
    """A span from ``p`` to ``q`` (aligned frame) along a plan axis within ``AXIS_TOL_DEG``, else None."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy)
    if L < SPAN_MIN_M or L > SPAN_MAX_M:
        return None
    ang = math.degrees(math.atan2(dy, dx)) % 180.0
    if min(ang, 180.0 - ang) <= AXIS_TOL_DEG:
        lo, hi = sorted((p[0], q[0]))
        return {"axis": "h", "c": (p[1] + q[1]) / 2.0, "lo": lo, "hi": hi, "t": None}
    if abs(ang - 90.0) <= AXIS_TOL_DEG:
        lo, hi = sorted((p[1], q[1]))
        return {"axis": "v", "c": (p[0] + q[0]) / 2.0, "lo": lo, "hi": hi, "t": None}
    return None


def _window_spans(index, owned: set) -> list[dict]:
    """Window bands: two or more lines of a window or glass layer along one axis whose ends agree within
    ``LINE_END_M``, their offsets spread ``BAND_T_M`` (the band: its outer lines), as spans in the aligned frame."""
    from wenart.ingest.generic import layer_names as LN
    rows = []
    for it in index.items:
        st = it.st
        if st.id in owned or getattr(st, "arc", None) or len(it.pts) < 2:
            continue
        if not (LN.layer_roles(st.layer) & {"window", "glass"}) or "door" in LN.layer_roles(st.layer):
            continue
        pts = list(it.pts) + ([it.pts[0]] if st.closed and len(it.pts) > 2 else [])
        for a, b in zip(pts, pts[1:]):
            span = _axis_span(a, b)
            if span is not None:
                rows.append((span["axis"], span["lo"], span["hi"], span["c"], st))
    out = []
    used = set()
    rows.sort(key=lambda r: (r[0], r[1], r[2], r[3]))
    for i, (axis, lo, hi, c, st) in enumerate(rows):
        if i in used:
            continue
        group = [i]
        for j in range(i + 1, len(rows)):
            ax2, lo2, hi2, c2, _st2 = rows[j]
            if ax2 != axis or lo2 > lo + LINE_END_M:
                break
            if j in used or abs(hi2 - hi) > LINE_END_M or abs(c2 - c) > BAND_T_M[1]:
                continue
            group.append(j)
        offs = sorted({round(rows[k][3], 3) for k in group})
        if len(offs) < 2 or not (BAND_T_M[0] <= offs[-1] - offs[0] <= BAND_T_M[1]):
            continue
        if len(offs) > WINDOW_LINES_MAX:                # five or more lines of one extent: slats, treads, a hatch
            used.update(group)
            continue
        used.update(group)
        strokes = list({id(rows[k][4]): rows[k][4] for k in group}.values())
        why = next((w for w in (_layer_refused(s) for s in strokes) if w), None)
        out.append({"kind": "window", "axis": axis, "c": (offs[0] + offs[-1]) / 2.0, "t": offs[-1] - offs[0],
                    "lo": min(rows[k][1] for k in group), "hi": max(rows[k][2] for k in group),
                    "ids": [s.id for s in strokes], "strokes": strokes, "refused": why, "offsets": offs,
                    "note": f"a window band of {len(offs)} lines ({strokes[0].layer})"})
    return out


def _along(p, axis: str) -> tuple[float, float]:
    """``(along lo, along hi)`` of a piece's rectangle on ``axis``."""
    x0, y0, x1, y1 = p.rect()
    return (x0, x1) if axis == "h" else (y0, y1)


def _across(p, axis: str) -> tuple[float, float]:
    x0, y0, x1, y1 = p.rect()
    return (y0, y1) if axis == "h" else (x0, x1)


class _Mat:
    """Drawn wall material that is no wall piece (a pier block, a column, a wall end drawn as a closed outline on a
    wall, plaster or structure layer), seen as the jamb a span stands against: ``rect()`` is the stub's stretch along
    the axis by the material's section across it at the jamb."""

    def __init__(self, st, poly):
        self.st, self.poly = st, poly
        self.wall = WallItem(start=(0.0, 0.0), end=(0.0, 0.0), thickness=0.0, box=[], entity=str(st.id),
                             evidence={"layer": st.layer})
        self.axis, self._rect = "m", (0.0, 0.0, 0.0, 0.0)

    def rect(self):
        return self._rect


def materials(index, wall_strokes, theta: float) -> list[_Mat]:
    """The closed outlines of wall, plaster and structure layers (the page's strokes and the wall primitives' strokes)
    as polygons in the aligned frame: the jamb material a span may stand against when no wall piece is read there."""
    from shapely.geometry import Polygon
    from wenart.ingest.generic import layer_names as LN
    from wenart.ingest.generic import openings as O
    out, seen = [], set()
    items = [(it.st, it.pts) for it in index.items] + [(st, [O._rot(p, -theta) for p in st.pts])
                                                       for st in wall_strokes or ()]
    for st, pts in items:
        if st.id in seen or not st.closed or len(pts) < 3 or not (LN.layer_roles(st.layer) & MATERIAL_ROLES):
            continue
        seen.add(st.id)
        poly = Polygon(pts)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty or poly.area < MATERIAL_MIN_M2:
            continue
        out.append(_Mat(st, poly))
    return out


def _mat_jamb(span: dict, end: str, mats) -> Optional[tuple]:
    """``(material, stub_from, stub_to)`` from drawn material (``materials``): a closed outline within ``JAMB_TOL_M``
    of the point just past the span's end on its axis (a swing's chord drawn on the outline's face or just outside it,
    G2 review), not holding the span's middle, and reaching past the end by ``STUB_MIN_M``; its section across the axis
    there (the cut through the outline) is the stub's band (``rect()``)."""
    from shapely.geometry import LineString, Point
    axis, c = span["axis"], span["c"]
    x = span["lo"] if end == "lo" else span["hi"]
    sgn = -1.0 if end == "lo" else 1.0
    mid = (span["lo"] + span["hi"]) / 2.0

    def pt(al, ac):
        return (al, ac) if axis == "h" else (ac, al)
    best = None
    x3 = x + sgn * 0.03
    for m in mats:
        if m.poly.distance(Point(pt(x3, c))) > JAMB_TOL_M or m.poly.contains(Point(pt(mid, c))):
            continue
        # the section across the axis just past the end, then the reach measured on the line through it nearest the
        # span's line (the span's line itself when it crosses the outline)
        cut = LineString([pt(x3, c - BAND_T_M[1] - JAMB_TOL_M), pt(x3, c + BAND_T_M[1] + JAMB_TOL_M)]).intersection(m.poly)
        sec = [g for g in getattr(cut, "geoms", [cut]) if not g.is_empty and g.length > 0
               and g.distance(Point(pt(x3, c))) <= JAMB_TOL_M]
        if not sec:
            continue
        b = min(sec, key=lambda g: g.distance(Point(pt(x3, c)))).bounds
        c0, c1 = (b[1], b[3]) if axis == "h" else (b[0], b[2])
        cc = min(max(c, c0 + min(0.005, (c1 - c0) / 2.0)), c1 - min(0.005, (c1 - c0) / 2.0))
        line = LineString([pt(x, cc), pt(x + sgn * STUB_REACH_M, cc)]).intersection(m.poly)
        parts = [g for g in getattr(line, "geoms", [line]) if not g.is_empty and g.length > 0]
        near = [g for g in parts if g.distance(Point(pt(x, cc))) <= JAMB_TOL_M]
        if not near:
            continue
        reach = max(g.length for g in near)
        if reach < STUB_MIN_M:
            continue
        f, t = (x - reach, x) if end == "lo" else (x, x + reach)
        m._rect = (f, c0, t, c1) if axis == "h" else (c0, f, c1, t)
        if best is None or reach > best[2]:
            best = (m, (m, f, t), reach)
    return None if best is None else best[1]


def _jamb(span: dict, end: str, pieces, mats=()) -> Optional[tuple]:
    """``(piece, stub_from, stub_to)``: the wall material of another axis line the span's ``end`` stands against (its
    rectangle holds the end point within ``JAMB_TOL_M`` and reaches past it by ``STUB_MIN_M``), and the stub's extent
    along the axis (from the span end into the material, up to ``STUB_REACH_M``); else drawn material that is no wall
    piece (``_mat_jamb``)."""
    axis, c = span["axis"], span["c"]
    x = span["lo"] if end == "lo" else span["hi"]
    best = None
    for p in pieces:
        if p.axis == axis and abs(p.c - c) <= max(p.t, span["t"] or 0.0) / 2.0 + 0.02:
            continue                                    # a piece of the span's own line: not a jamb (see the caller)
        a0, a1 = _along(p, axis)
        c0, c1 = _across(p, axis)
        if not (c0 - JAMB_TOL_M <= c <= c1 + JAMB_TOL_M):
            continue
        if end == "lo":
            if not (a0 - JAMB_TOL_M <= x <= a1 + JAMB_TOL_M) or a0 > x - STUB_MIN_M:
                continue
            reach = x - max(a0, x - STUB_REACH_M)
        else:
            if not (a0 - JAMB_TOL_M <= x <= a1 + JAMB_TOL_M) or a1 < x + STUB_MIN_M:
                continue
            reach = min(a1, x + STUB_REACH_M) - x
        if best is None or reach > best[1]:
            best = (p, reach)
    if best is None:
        return _mat_jamb(span, end, mats) if mats else None
    p, reach = best
    return (p, x - reach, x) if end == "lo" else (p, x, x + reach)


def _beyond(s: dict, jambs, pieces):
    """The wall of the span's own line beyond one of its jambs (G2 review, probe W4-8): a piece along the axis whose band
    holds the span's line (within ``JAMB_TOL_M`` of its faces; for a door, the band may lie behind its chord on the
    wall's side, away from the swing, by up to its own thickness: a chord drawn on the wall's other face, b2440's chords
    in front of the wall; G2 re-review: derived from the band, no fixed reach) and that starts
    inside the jamb, at its far side or farther on (within ``STUB_REACH_M``), on either side; the nearest such piece
    whose band holds the line best, else None. A partition that goes on past the side wall a door stands against shows
    the door wall's line and thickness."""
    axis, c, lo, hi = s["axis"], s["c"], s["lo"], s["hi"]
    swing = s.get("swing") or 0
    best = None
    for (j, _f, _t), end in ((jambs[0], "lo"), (jambs[1], "hi")):
        if getattr(j, "axis", None) == "m":
            b = j.poly.bounds
            a0, a1 = (b[0], b[2]) if axis == "h" else (b[1], b[3])
        else:
            a0, a1 = _along(j, axis)
        for p in pieces:
            if p is jambs[0][0] or p is jambs[1][0] or p.axis != axis or p.b - p.a < STUB_MIN_M:
                continue
            if not (BAND_T_M[0] <= p.t <= BAND_T_M[1]):
                continue
            off = abs(p.c - c) - p.t / 2.0               # from the chord to the band's near face (<= 0: inside it)
            behind = s["kind"] == "door" and swing and (p.c - c) * swing < 0
            if off > (p.t if behind else JAMB_TOL_M):
                continue
            if end == "lo":
                gap = a0 - p.b
                ok = p.b <= lo + JAMB_TOL_M
            else:
                gap = p.a - a1
                ok = p.a >= hi - JAMB_TOL_M
            if not ok or gap > STUB_REACH_M:
                continue
            key = (max(off, 0.0), gap)
            if best is None or key < best[0]:
                best = (key, p)
    return None if best is None else best[1]


FACE_CUT_M = (0.005, 0.05)      # the cut through drawn material at the jamb face, and one a little deeper
STEP_MIN_M = 0.02               # ... the face's section a step: narrower than the deeper one by at least this
OWN_STEP_M = 0.04               # G3: a door wall's own end this much thinner than the wall beyond the jamb: a wall of its own


def _cuts(axis: str, c: float, x: float, mats) -> list[tuple[float, float]]:
    """The sections ``(c0, c1)`` across the axis at ``x`` of every material outline (``materials``) near the line
    ``c`` (each outline on its own, never merged)."""
    from shapely.geometry import LineString
    reach = BAND_T_M[1] + JAMB_TOL_M
    seg = LineString([(x, c - reach), (x, c + reach)] if axis == "h" else [(c - reach, x), (c + reach, x)])
    out = []
    for m in mats:
        g = m.poly.intersection(seg)
        for q in getattr(g, "geoms", [g]):
            if q.is_empty or q.length <= 0:
                continue
            b = q.bounds
            out.append((b[1], b[3]) if axis == "h" else (b[0], b[2]))
    return out


def _face_step(s: dict, mats) -> Optional[tuple[float, float, float]]:
    """``(width, c0, c1)``: the door wall's band drawn as a step of the material at a jamb face (G2 review: b18033,
    b535): the section of a material outline ``FACE_CUT_M[0]`` past an end, of a wall's thickness (``BAND_T_M``),
    lying against the chord's line on the wall's side (away from the swing: the leaf opens into the room) and narrower
    by ``STEP_MIN_M`` than the material a little deeper in (the jamb itself: a pier or the wall the door meets); the
    narrower of the two ends; None when no end shows one (the cut runs along a wall across the axis: its length is no
    band)."""
    axis, c = s["axis"], s["c"]
    best = None
    for end in ("lo", "hi"):
        x = s["lo"] if end == "lo" else s["hi"]
        sg = -1.0 if end == "lo" else 1.0
        deep = _cuts(axis, c, x + sg * FACE_CUT_M[1], mats)
        for c0, c1 in _cuts(axis, c, x + sg * FACE_CUT_M[0], mats):
            w = c1 - c0
            if not BAND_T_M[0] <= w <= BAND_T_M[1]:
                continue
            if abs(c0 - c) <= JAMB_TOL_M and c1 > c:
                side = 1
            elif abs(c1 - c) <= JAMB_TOL_M and c0 < c:
                side = -1
            elif c0 < c < c1:
                side = 0
            else:
                continue
            if side and s.get("swing") == side:
                continue                                 # on the swing's side: the room the leaf opens into
            if not any(d0 <= c0 + 0.005 and d1 >= c1 - 0.005 and d1 - d0 >= w + STEP_MIN_M for d0, d1 in deep):
                continue                                 # no step: the cut runs along the jamb's own material
            if best is None or w < best[0]:
                best = (w, c0, c1)
    return best


def _sections(s: dict, jambs) -> list[tuple]:
    """``(width, c0, c1)`` of the jambs that show the wall's band across the axis: a jamb piece along the span's axis
    (a pier or a wall end of its line, its thickness) or drawn material (the cut through its outline at the end),
    holding the span's line within ``JAMB_TOL_M``; never a piece across the axis (its length is no band: G2 review)."""
    axis, c = s["axis"], s["c"]
    out = []
    for p, _f, _t in jambs:
        if getattr(p, "axis", None) not in (axis, "m"):
            continue
        c0, c1 = _across(p, axis)
        if BAND_T_M[0] <= c1 - c0 <= BAND_T_M[1] and c0 - JAMB_TOL_M <= c <= c1 + JAMB_TOL_M:
            out.append((c1 - c0, c0, c1))
    return out


def _material_between(axis: str, c: float, a0: float, a1: float, mats) -> bool:
    """Drawn wall material (a pier drawn as a closed outline, ``materials``) on the line ``c`` that separates two spans
    of it, ``a0`` to ``a1`` between them: outlines crossing the line (within ``JAMB_TOL_M``) that fill that stretch,
    short of ``JAMB_TOL_M`` at each end (a pier between two windows; posts with a door frame between them are joinery
    of a glazed facade, not a pier) (pure)."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    lo, hi = min(a0, a1), max(a0, a1)
    if hi - lo <= 2 * JAMB_TOL_M:                        # the spans meet: material across the point between them
        lo, hi = (lo + hi) / 2.0 - JAMB_TOL_M / 2.0, (lo + hi) / 2.0 + JAMB_TOL_M / 2.0
        need = hi - lo
    else:
        need = hi - lo - 2 * JAMB_TOL_M
    seg = LineString([(lo, c), (hi, c)] if axis == "h" else [(c, lo), (c, hi)])
    cuts = [m.poly.buffer(JAMB_TOL_M / 5.0).intersection(seg) for m in mats if m.poly.distance(seg) <= JAMB_TOL_M]
    cuts = [g for g in cuts if not g.is_empty]
    return bool(cuts) and unary_union(cuts).length >= need - 1e-9


def _anchored(j, pieces) -> bool:
    """A jamb that ties the stretch to the walls read: a wall piece, or drawn material within ``ANCHOR_M`` of one."""
    if getattr(j, "axis", None) != "m":
        return True
    from shapely.geometry import box as sbox
    return any(j.poly.distance(sbox(*p.rect())) <= ANCHOR_M for p in pieces)


def _tread_run(span: dict, index) -> bool:
    """Further lines of the band's extent beside it (``TREAD_LINES`` within ``TREAD_REACH_M``): treads, slats, a
    hatch, never one window."""
    axis, lo, hi = span["axis"], span["lo"], span["hi"]
    half = (span["t"] or 0.0) / 2.0
    c = span["c"]
    rect = (lo - 0.05, c - half - TREAD_REACH_M, hi + 0.05, c + half + TREAD_REACH_M) if axis == "h" else \
        (c - half - TREAD_REACH_M, lo - 0.05, c + half + TREAD_REACH_M, hi + 0.05)
    offs = set()
    for it in index.query(rect):
        pts = list(it.pts)
        for a, b in zip(pts, pts[1:]):
            s = _axis_span(a, b)
            if s is None or s["axis"] != axis or abs(s["lo"] - lo) > LINE_END_M or abs(s["hi"] - hi) > LINE_END_M:
                continue
            if abs(s["c"] - c) > half + 0.01:
                offs.add(round(s["c"], 2))
    return len(offs) >= TREAD_LINES


def jamb_stubs(walls: list, pieces: list, index, owned: set, theta: float, file_rel: str, page_no,
               units_to_m: Optional[float] = None, decisions=None, wall_strokes=()) -> tuple[list[dict], list[dict]]:
    """``(walls made, log)``: the walls made of openings (the module docstring), one per line of made spans, each
    ``{"wall": WallItem (page metres, stub to stub), "stubs": [WallItem], "members": [{"gap", "ids", "entry",
    "record", "kind"}]}`` (the jamb stubs: the wall less its openings' gaps; the gap each opening is read from, its
    strokes, its log entry and decision record), and one log entry per span considered. ``pieces`` and ``index`` are the
    gap reader's (aligned frame). The stubs enter the gap reader's runs only in the page's early reading (G2
    coordinator: the W4 side effects; G2 re-review: ``core.w4_early_check``)."""
    from wenart import building as B
    from wenart.ingest import rule_guards as RG
    from wenart.ingest.generic import decisions as DEC
    from wenart.ingest.generic import openings as O
    spans = _door_spans(index, owned) + _window_spans(index, owned)
    mats = materials(index, wall_strokes, theta) if spans else []
    log: list[dict] = []
    taken: list[dict] = []
    results: list[dict] = []
    k0 = len(walls)
    for s in spans:
        axis, c, lo, hi = s["axis"], s["c"], s["lo"], s["hi"]
        why, made = s.get("refused"), None
        own = [p for p in pieces if p.axis == axis and abs(p.c - c) <= p.t / 2.0 + 0.02]
        if why is None:
            cover = sum(max(0.0, min(p.b, hi) - max(p.a, lo)) for p in own)
            if cover > 0.5 * (hi - lo):
                why = "a wall is read on its axis there (its gap reader reads it)"
            elif any(p.a <= hi + OWN_END_M and p.b >= lo - OWN_END_M for p in own):
                why = "a wall piece of its own axis ends at it (the run and end gaps read it)"
        if why is not None and why.startswith("a wall"):
            continue                                    # no candidate: a span on a wall read (no record)
        jambs = None
        if why is None:
            jl, jh = _jamb(s, "lo", pieces, mats), _jamb(s, "hi", pieces, mats)
            if jl is None or jh is None:
                why = f"no wall material at its {'two ends' if jl is None and jh is None else 'other end'}"
            elif not any(_anchored(j[0], pieces) for j in (jl, jh)):
                # its wall would stand alone, apart from every wall read (the level's walls there are not read): it
                # would go to the site and take the symbol's lines with it
                why = "neither end is a wall read or drawn material touching one: its wall would stand alone"
            else:
                jambs = (jl, jh)
        if why is None:
            # the band (G2 review): the wall of the span's own line beyond a jamb (a partition going on past the side
            # wall a door stands against), else for a door the step its wall's end draws in the material at a jamb
            # face (``_face_step``), else the jambs' section across the axis (a pier or a wall end of its line, the
            # cut through a material outline) holding the span's line; never a piece across the axis, whose length
            # is no band. A door takes that line and width (its swing is drawn at a face, so its own line is no axis),
            # and with nothing showing it the door's wall is not known; a window takes the wall beyond when its lines
            # lie in that wall's band, else keeps its lines' middle and takes the wider of the section and their spread
            far = _beyond(s, jambs, pieces)
            step = _face_step(s, mats) if s["t"] is None else None
            secs = _sections(s, jambs)
            if s["t"] is None:
                own = (step is not None and far is not None and far.t - step[0] >= OWN_STEP_M
                       and RG.active("w4_own_band"))
                if own:
                    # G3 (item 5; swiss-b6316 L0-L2): the door stands in a wall of its own, thinner than the wall of its
                    # line beyond the jamb (a 6.5 cm partition set 3 cm off a 14.5 cm wall's line): it keeps the band
                    # its own wall's end draws at the jamb, so the two stay apart, each with its drawn thickness and line
                    s["t"], s["c"] = step[0], (step[1] + step[2]) / 2.0
                    c = s["c"]
                    s["own_band"] = True
                elif far is not None:
                    s["t"], s["c"] = far.t, far.c
                    c = s["c"]
                elif step is not None:                   # the door wall's own end drawn at the jamb face
                    s["t"], s["c"] = step[0], (step[1] + step[2]) / 2.0
                    c = s["c"]
                elif not secs:
                    why = ("no jamb shows the wall's band (a door between walls running on past it): the wall's line "
                           "and thickness are not drawn")
                else:
                    w_, c0, c1 = min(secs)
                    s["t"], s["c"] = w_, (c0 + c1) / 2.0
                    c = s["c"]
            elif far is not None and abs(far.c - c) + s["t"] / 2.0 <= far.t / 2.0 + 0.02:
                s["t"], s["c"] = far.t, far.c
                c = s["c"]
            elif secs and min(secs)[0] >= s["t"] - 0.01:
                s["t"] = min(secs)[0]
        if why is None:
            half = s["t"] / 2.0
            beside = 0.0
            for p in pieces:
                if p is jambs[0][0] or p is jambs[1][0] or p.axis != axis:
                    continue
                c0, c1 = _across(p, axis)
                if c1 < c - half - ALONG_REACH_M or c0 > c + half + ALONG_REACH_M:
                    continue
                beside += max(0.0, min(p.b, hi) - max(p.a, lo))
            if beside > ALONG_SHARE * (hi - lo):
                why = f"wall material runs beside it over {beside:.2f} m: it stands along a wall (a counter, a front)"
        if why is None:
            # a wall read on a parallel line right beside the span (its pieces near it, not its own line): the symbol is
            # that wall's opening drawn off its line (real17 L1: a French window's frame lines 0.28 m in front of the
            # wall whose gap holds it), never a second wall
            near = [p for p in pieces if p.axis == axis and p is not jambs[0][0] and p is not jambs[1][0]
                    and PARALLEL_MIN_M < abs(p.c - c) <= (p.t + s["t"]) / 2.0 + PARALLEL_REACH_M
                    and p.a <= hi + PARALLEL_ALONG_M and p.b >= lo - PARALLEL_ALONG_M]
            lines: dict = {}                                 # the near pieces by line (centres within 3 cm)
            for p in sorted(near, key=lambda q: q.c):
                key = next((k for k in lines if abs(p.c - k) <= 0.03), p.c)
                lines.setdefault(key, []).append(p)
            for pc, ps in lines.items():
                mid = (lo + hi) / 2.0
                behind = sum(max(0.0, min(p.b, hi) - max(p.a, lo)) for p in ps)
                open_there = not any(p.a <= mid <= p.b for p in ps)
                before = any(lo - PARALLEL_ALONG_M <= p.b <= lo + JAMB_TOL_M for p in ps)
                after = any(hi - JAMB_TOL_M <= p.a <= hi + PARALLEL_ALONG_M for p in ps)
                if behind >= PARALLEL_COVER * (hi - lo):
                    why = (f"a wall on a parallel line {abs(pc - c):.2f} m beside it runs on behind it: the symbol is "
                           f"drawn in front of that wall (a bay, a frame), not a wall of its own")
                    break
                if open_there and before and after:
                    why = (f"a wall on a parallel line {abs(pc - c):.2f} m beside it has a gap there: the symbol is "
                           f"that wall's opening drawn off its line, not a wall of its own")
                    break
        if why is None and s["kind"] == "window" and _tread_run(s, index):
            why = "further lines of its extent beside the band: treads, slats or a hatch"
        if why is None and any(t["axis"] == axis and abs(t["c"] - c) <= 0.05 and min(t["hi"], hi) - max(t["lo"], lo)
                               > 0.5 * min(t["hi"] - t["lo"], hi - lo) for t in taken):
            why = "the same place as another span already given stubs"
        if why is None:
            (pl, a0, a1), (ph, b0, b1) = jambs
            p = O.Piece(k0, axis, c, s["t"], a0, a1, pl.wall)
            q = O.Piece(k0 + 1, axis, c, s["t"], b0, b1, ph.wall)
            g = O.Gap("run", axis, c, s["t"], lo, hi, [p, q], run_len=b1 - a0)
            O.classify_gap(g, index, set(owned), None)
            want = s["kind"]
            if g.cls != want:
                why = f"the gap reader reads a {g.cls or 'nothing'} between the stubs, not the {want} drawn"
            else:
                # the wall from stub to stub: into drawn material (a pier outline: the stub is its wall) the whole
                # stub; into a wall piece only to touch it (``JOIN_M``): a wall of openings never swallows the drawn
                # wall it stands against (G2 coordinator, the W4 side effects: b2294's returns went as read twice)
                f0 = a0 if getattr(pl, "axis", None) == "m" else min(lo, _along(pl, axis)[1]) - JOIN_M
                t1 = b1 if getattr(ph, "axis", None) == "m" else max(hi, _along(ph, axis)[0]) + JOIN_M
                made = [{"gap": g, "a0": f0, "b1": t1, "t": s["t"], "c": c, "jambs": (pl, ph)}]
                taken.append(s)
        results.append({"s": s, "why": why, "made": made or [], "lo": lo, "hi": hi, "c": c, "axis": axis})
    # a facade of joinery the rule cannot close (a glazed facade: frames and mullions with no wall material between
    # them; synthetic-10): a span made beside another symbol of its line refused for want of material or of its band,
    # with no wall piece of that line between them within ``FACADE_RUN_M``, is given up too, so the whole run stays
    # for the glazed-facade reader (a stretch built alone left the rest to a wide-gap bridge that lost its door)
    changed = True
    while changed:
        changed = False
        for r in results:
            if not r["made"]:
                continue
            for q in results:
                if q is r or q["made"] or q["axis"] != r["axis"] or abs(q["c"] - r["c"]) > 0.05 \
                        or not str(q["why"] or "").startswith(FACADE_RUN_WHY):
                    continue
                a0, a1 = (r["hi"], q["lo"]) if q["lo"] >= r["hi"] else (q["hi"], r["lo"])
                if a1 - a0 > FACADE_RUN_M:
                    continue
                if any(p.axis == r["axis"] and abs(p.c - r["c"]) <= p.t / 2.0 + 0.02 and p.b > a0 + 0.05
                       and p.a < a1 - 0.05 for p in pieces):
                    continue                             # a wall piece of the line between them: two stretches
                if _material_between(r["axis"], r["c"], a0, a1, mats):
                    continue                             # a pier drawn as an outline between them (G2 review, W4-7)
                r["made"] = []
                r["why"] = (f"its line goes on {max(0.0, a1 - a0):.2f} m away as joinery the rule cannot close (a "
                            f"{q['s']['kind']} with no stubs: {q['why']}): the whole run is left to the glazed-facade "
                            f"reader")
                changed = True
                break
    cands: list[dict] = []
    for r in results:
        s, why, made, lo, hi, c, axis = r["s"], r["why"], r["made"], r["lo"], r["hi"], r["c"], r["axis"]
        mid = ((lo + hi) / 2.0, c) if axis == "h" else (c, (lo + hi) / 2.0)
        ends = [(lo, c), (hi, c)] if axis == "h" else [(c, lo), (c, hi)]
        entry = {"kind": "opening_wall", "symbol": s["kind"], "width": round(hi - lo, 4),
                 "center": [round(v, 4) for v in O._rot(mid, theta)], "strokes": list(s["ids"])[:8],
                 "made": bool(made), "note": (f"stubs made: {s['note']}" if made else f"no stubs: {why}")}
        log.append(entry)
        rec = None
        if decisions is not None:
            pa, pb = O._rot(ends[0], theta), O._rot(ends[1], theta)
            rule = RULE_MADE if made else "w4_refused"
            rec = decisions.add_fill({"kind": DEC.KIND_OPENING_WALL, "id": f"w4_{len(log)}", "rule": rule,
                                      "rule_answer": "wall" if made else "notation",
                                      "rule_confidence": DEC.rule_confidence(rule), "final_answer": None,
                                      "decided_by": DEC.DECIDED_RULE, "reason": entry["note"],
                                      "features": {"width": DEC._num(hi - lo), "thickness": DEC._num(s["t"] or 0.0),
                                                   "door": s["kind"] == "door", "window": s["kind"] == "window",
                                                   "lines": len(s.get("offsets") or [])},
                                      "place_page": [round(v, 4) for v in O._rot(mid, theta)],
                                      "line_page": [[round(pa[0], 4), round(pa[1], 4)],
                                                    [round(pb[0], 4), round(pb[1], 4)]]})
        if made:
            cands.append(dict(made[0], s=s, entry=entry, record=rec, axis=axis))
    # G2 coordinator (the W4 side effects): each line's made spans (a door and a window sharing a pier) are one wall
    # from its first stub to its last, given back with the gap each opening is read from and its stubs, for the caller
    # to add after the outer ring's decisions (late) or to put in the gap reader's runs (early), the early reading kept
    # only when it changes nothing beyond the spans (a stub joined to pieces of its line far beyond the span once
    # changed their gaps' openings: ``openings.gaps_and_openings_frame``, ``w4_out``, ``core.w4_early_check``)
    out: list[dict] = []
    for cand in sorted(cands, key=lambda m: (m["axis"], m["a0"])):
        # G2 re-review (swiss-b3005: two windows' walls ending inside the pier between them left it a 0.9 m gap of
        # the runs): spans of one line whose stretch between them is drawn material (``_material_between``) are one
        # wall too
        grp = next((g for g in out if g["axis"] == cand["axis"] and abs(g["c"] - cand["c"]) <= 0.02
                    and abs(g["t"] - cand["t"]) <= 0.02
                    and ((cand["a0"] <= g["b1"] + JAMB_TOL_M and cand["b1"] >= g["a0"] - JAMB_TOL_M)
                         or (cand["a0"] > g["b1"] and _material_between(cand["axis"], cand["c"], g["b1"], cand["a0"],
                                                                         mats)))), None)
        if grp is not None:
            grp["a0"], grp["b1"] = min(grp["a0"], cand["a0"]), max(grp["b1"], cand["b1"])
            grp["t"] = max(grp["t"], cand["t"])
            grp["members"].append(cand)
            continue
        out.append({"axis": cand["axis"], "c": cand["c"], "t": cand["t"], "a0": cand["a0"], "b1": cand["b1"],
                    "members": [cand]})
    groups = []
    for grp in out:
        axis, c, t, f, to = grp["axis"], grp["c"], grp["t"], grp["a0"], grp["b1"]
        pa, pb = ((f, c), (to, c)) if axis == "h" else ((c, f), (c, to))
        sa, sb = O._rot(pa, theta), O._rot(pb, theta)
        half = t / 2.0
        corners = [O._rot(q2, theta) for q2 in ([(f, c - half), (to, c + half)] if axis == "h"
                                                 else [(c - half, f), (c + half, to)])]
        box = [min(x for x, _ in corners), min(y for _, y in corners), max(x for x, _ in corners),
               max(y for _, y in corners)]
        if units_to_m:
            box = [v / units_to_m for v in box]
        jambs = [str(j.wall.entity) for m in grp["members"] for j in m["jambs"]]
        ids = [i for m in grp["members"] for i in m["s"]["ids"]]
        ev = B.evidence(file_rel, "vector", 0.7, page=page_no, entity=",".join(list(dict.fromkeys(jambs)) + ids),
                        rule=RULE_MADE)
        ev["note"] = ("G2-2 (W4): a wall made of openings: " + "; ".join(
            f"{m['s']['note']} spans {m['s']['hi'] - m['s']['lo']:.2f} m" for m in grp["members"])
            + f", between wall material at both ends ({', '.join(dict.fromkeys(jambs))}) with no wall piece on its "
              f"axis; its jamb stubs reach into that material (the wall {to - f:.2f} m from stub to stub)")
        wall = WallItem(start=(round(sa[0], 4), round(sa[1], 4)), end=(round(sb[0], 4), round(sb[1], 4)),
                        thickness=round(t, 4), box=box, entity="w4:" + ",".join(dict.fromkeys(jambs)), evidence=ev)
        stubs = []
        cuts = sorted((m["gap"].a, m["gap"].b) for m in grp["members"])
        pos = f
        for ga, gb in cuts + [(to, to)]:
            if ga - pos > 1e-4:
                qa, qb = ((pos, c), (ga, c)) if axis == "h" else ((c, pos), (c, ga))
                ra, rb = O._rot(qa, theta), O._rot(qb, theta)
                stubs.append(dataclasses.replace(wall, start=(round(ra[0], 4), round(ra[1], 4)),
                                                 end=(round(rb[0], 4), round(rb[1], 4)), evidence=dict(ev)))
            pos = max(pos, gb)
        groups.append({"wall": wall, "stubs": stubs,
                       "members": [{"gap": m["gap"], "ids": list(m["s"]["ids"]), "entry": m["entry"],
                                    "record": m["record"], "kind": m["s"]["kind"]} for m in grp["members"]]})
    return groups, log
