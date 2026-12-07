"""One wall read twice (29 Oct 2026, user on real06 run 20261028-154514-full: "I am not understanding this scene is there a
door behind it?").

What: two walls of one level that lie in each other (parallel within ``ANGLE_DEG``, the centre line of one inside the
other's thickness, overlapping along at least ``OVERLAP_SHARE`` of the shorter) are one wall read twice (the wall
faces paired twice, e.g. real06's w_L0_009 and w_L0_010 between the kitchen and the living room, 2.5 cm apart). The
shorter one (else the thinner, else the higher id) is not built when it is a copy (at least ``MIN_COPY_M`` long and no
thicker than the kept wall: a short, thicker block in a wall is a column or a pier, kept): it goes to
``building["walls_merged"]`` with the
reason (``corrected_by_ai`` by code, CLAUDE.md: "a duplicated wall" is a clear error); its openings move onto the kept
wall, projected on its centre line, unless an opening of the kept wall already covers at least ``SAME_OPENING_SHARE``
of them (one opening read twice: it goes to ``building["openings_merged"]``; 12 Nov 2026: a door on the copy outranks a
plain gap of the kept wall when it is drawn (``_drawn``), the gap is merged into it; 26 Nov 2026, R27: when it is typed
(``typed_door``: a swing, sliding leaves on a door layer, a door block, a size tag), keeping its width); every other
``wall_id`` that names it names the kept wall.

Why: real06's 2.9 m gap between the kitchen and the living room was read on both walls; the architect then made one
copy a serving hatch over the counter and the other a 1.95 m double door "of the room no door reached": a wooden double
door stood in the hatch, behind the counter.
"""
from __future__ import annotations

import copy
import math
from typing import Callable, Optional
from wenart.ingest import structure_type as ST  # noqa: E402  (G3 second fix round, S3: the structure type)
from wenart.drawn import keep_drawn

ANGLE_DEG = 3.0
OVERLAP_SHARE = 0.8
SAME_OPENING_SHARE = 0.5
MIN_COPY_M = 1.0          # a shorter piece in a wall is a pier or a column (real06: 0.1-0.75 m KOLON blocks)
THICKER_TOL_M = 0.01
RULE = "reading.twin_walls"
# 20 Nov 2026 (pre-pod check R09-11, real09 L0-L2: a 0.23 m wall paired from the outer plaster line and a plaster line
# through the middle of the 0.40 m piers lay inside the 0.46 m front walls w_006 / w_007 (55 % and 41 % of it each, so
# no single wall made it a copy); its 2.9 m gaps became 2.9 m windows cut through the real wall beside the drawn 1.5 m
# ones): a thinner wall whose two faces lie inside the band of thicker parallel walls (within ``BAND_FACE_TOL_M``) that
# together cover ``OVERLAP_SHARE`` of its length is no wall of its own either
BAND_FACE_TOL_M = 0.02
# 30 Nov 2026 (round 5c-B, B3; real14 L1-L6: a 0.26 m 'wall' w_L1_039 paired from the 0.10 m wall's face line and the
# far edge of an X-crossed box block drawn beside it lay over the drawn 0.14 m wall w_L1_037 along 2.8 m; the 'Y.banyo'
# rooms began at its false face and their drawn trays stood 25 % outside them): a thicker wall lying over a thinner one
# (``twin_of``) with one face beyond the thinner wall's band is one wall with it unless the drawing draws that face: a
# straight stroke of a non-notation layer along it (``FACE_TOL_M``) over ``FACE_DRAWN_SHARE`` of the stretch they share
# (the openings on them left out). The thicker one then goes like any copy, and the rooms that stood on its false face
# reach the kept wall's face. A real thick stretch (both faces drawn), a twin wall, a party wall and a cavity wall (no
# overlap) are left as they are; without the drawing's strokes (a raster page) nothing changes. Only a copy that cut a
# room short goes: a room's edge stands on its false face (``FACE_ROOM_EDGE_M``); with no room there nothing was cut
# short and the wall stays as read (the bench's swiss-b1141: its 0.265 m wall beside an undrawn shaft, no room read).
# 30 Nov 2026 (the round's review, 1: real19's and real17's lift-shaft walls drawn inside the lift block, a stair-core
# wall on the stair layer, a face drawn dashed were folded): what draws a face is any straight stroke along it, plain or
# in a block, on any layer but a pure notation one (``FACE_NOTATION_ROLES``), except the strokes of a box lying in the
# band between the two faces (a duct, a radiator or a shelf drawn against the wall: the copy's own source, real14's
# X-boxes); collinear pieces with gaps up to ``FACE_DASH_GAP_M`` draw one line (dashes, a line in pieces); a wall
# abutting the face from beyond, like an opening, leaves its band out of the share; and only the undrawn stretch goes:
# a drawn stretch of ``FACE_REAL_MIN_M`` or more, and any part beyond the thinner wall's ends, stays thick.
FACE_TOL_M = 0.03
FACE_DRAWN_SHARE = 0.6
FACE_BEYOND_M = 0.04          # a face this far or farther beyond the thinner wall's band is a face of its own
FACE_ANGLE_DEG = 3.0
FACE_WALL_MAX_M = 0.60        # a thicker 'wall' is no wall of the drawing's (walls.PAIR_WIDTH_M): left as it is
FACE_ROOM_EDGE_M = 0.30       # a room's edge on the false face along this much of the stretch: the copy cut it short
FACE_NOTATION_ROLES = frozenset({"dimension", "axis", "text", "section", "site"})   # layers that never draw a face
FACE_DASH_GAP_M = 0.25        # collinear pieces along the face with gaps up to this ...
FACE_DASH_MIN = 3             # ... at least this many: one drawn line (dashed, or drawn in pieces)
FACE_PIECE_MIN_M = 0.005      # a piece of a stroke shorter than this draws nothing
FACE_BOX_FILL = 0.6           # a box whose strokes all lie in the band and span this share of its depth: no face
FACE_ABUT_ANGLE_DEG = 60.0    # a wall at this angle or more to the thinner wall ...
FACE_ABUT_MIN_M = 0.10        # ... reaching this far beyond the face abuts it (its band: neither drawn nor undrawn)
FACE_REAL_MIN_M = 0.30        # a drawn stretch this long or longer stays thick (only the undrawn stretch goes)
# a piece's line (a furniture, sanitary, stair, door or window layer) draws the face only along this much at once: a
# fixture block's short inner lines that happen to lie on the face (real14's shower tray 'aqz', 0.29 m) do not
FACE_PIECE_ROLES = frozenset({"furniture", "sanitary", "stair", "door", "window", "glass", "finish", "sill"})
FACE_PIECE_LINE_MIN_M = 0.50


def _drawn(o: dict) -> bool:
    """The door is read from its drawn swing (operation swing, or double: review B2 CB-3), with an evidence of method
    vector or raster and none inferred; not from leaf lines alone (real06: the 1.95 m 'sliding door' of six parallel
    lines in the kitchen's 2.9 m gap, user, 29 Oct 2026: "is there a door behind it?")."""
    ev = o.get("evidence") or []
    ev = ev if isinstance(ev, list) else [ev]
    return o.get("operation") in ("swing", "double") and \
        any(isinstance(e, dict) and e.get("method") in ("vector", "raster") for e in ev) and \
        not any(isinstance(e, dict) and e.get("method") == "inferred" for e in ev)


NO_SWING_OPERATIONS = ("sliding", "pocket", "folding")
TAG_RULES = ("size_tag", "size_tag_jamb", "size_tag_leaf_door")
BLOCK_NAME_NOTE = "door by its block name"


def typed_door(o: dict) -> Optional[str]:
    """26 Nov 2026 (R27, UL395; the user's C0100 on real06, "sliding door", which settles C0065's question): why a door
    is a typed opening that outranks an unclassified gap read over it when two readings of one opening merge, or None
    (pure): its drawn swing (``_drawn``); sliding (pocket, folding) leaves drawn on a door layer or in a door block
    (``openings._opening``: evidence ``door_layer``, or a door block by its name), read from vector or raster
    geometry and none inferred; or a door size tag (evidence rule ``size_tag*``). Leaf lines on no door layer (a frame's
    or a counter's lines can read so) are not enough: the gap stays."""
    if _drawn(o):
        return "its drawn swing"
    ev = o.get("evidence") or []
    ev = [e for e in (ev if isinstance(ev, list) else [ev]) if isinstance(e, dict)]
    if any(e.get("rule") in TAG_RULES for e in ev):
        return "its door size tag"
    if o.get("operation") in NO_SWING_OPERATIONS and any(e.get("method") in ("vector", "raster") for e in ev) \
            and not any(e.get("method") == "inferred" for e in ev):
        if any(e.get("door_layer") for e in ev):
            layer = next((e.get("layer") for e in ev if e.get("layer")), None)
            return f"its {o['operation']} leaves drawn on the door layer" + (f" '{layer}'" if layer else "")
        if any(str(e.get("note") or "").startswith(BLOCK_NAME_NOTE) for e in ev):
            return "its door block"
    return None


def _axis(w: dict) -> Optional[tuple]:
    (x0, y0), (x1, y1) = [float(v) for v in w["start"][:2]], [float(v) for v in w["end"][:2]]
    length = math.hypot(x1 - x0, y1 - y0)
    if length <= 1e-6:
        return None
    return (x0, y0), ((x1 - x0) / length, (y1 - y0) / length), length


def _t(axis: tuple, p) -> float:
    (x0, y0), (ux, uy), _ = axis
    return (float(p[0]) - x0) * ux + (float(p[1]) - y0) * uy


def _off(axis: tuple, p) -> float:
    (x0, y0), (ux, uy), _ = axis
    return abs(-(float(p[0]) - x0) * uy + (float(p[1]) - y0) * ux)


def twin_of(a: dict, b: dict) -> bool:
    """Whether walls ``a`` and ``b`` are one wall read twice (pure; module docstring)."""
    if a.get("level_id") != b.get("level_id"):
        return False
    ax, bx = _axis(a), _axis(b)
    if ax is None or bx is None:
        return False
    if abs(ax[1][0] * bx[1][1] - ax[1][1] * bx[1][0]) > math.sin(math.radians(ANGLE_DEG)):
        return False
    half = max(float(a.get("thickness") or 0.0), float(b.get("thickness") or 0.0)) / 2.0
    mid = [(float(b["start"][i]) + float(b["end"][i])) / 2.0 for i in (0, 1)]
    if _off(ax, mid) > half + 1e-6:
        return False
    t0, t1 = sorted((_t(ax, b["start"]), _t(ax, b["end"])))
    overlap = min(ax[2], t1) - max(0.0, t0)
    return overlap >= OVERLAP_SHARE * min(ax[2], bx[2]) - 1e-6


def _soff(axis: tuple, p) -> float:
    (x0, y0), (ux, uy), _ = axis
    return -(float(p[0]) - x0) * uy + (float(p[1]) - y0) * ux


def _no_face(layer) -> bool:
    """A layer whose lines are never a wall's face: one whose every role is notation (``FACE_NOTATION_ROLES``). A
    hatch's boundary (a wall drawn filled), a stair, furniture or sanitary line along the face draws it (a piece stands
    against the wall's face)."""
    from wenart.ingest.generic import layer_names as LN
    try:
        roles = LN.layer_roles(str(layer or ""))
    except Exception:  # noqa: BLE001 - an unknown layer name says nothing
        return False
    return bool(roles) and roles <= FACE_NOTATION_ROLES


def _piece_layer(layer) -> bool:
    """A layer of pieces (``FACE_PIECE_ROLES``) and of no wall role: its lines draw a face only when long."""
    from wenart.ingest.generic import layer_names as LN
    try:
        roles = LN.layer_roles(str(layer or ""))
    except Exception:  # noqa: BLE001
        return False
    return bool(roles & FACE_PIECE_ROLES) and not roles & {"wall", "plaster", "structure"}


def _group_key(st) -> str:
    """The drawn thing a stroke belongs to: its block instance (``INSERT:<handle>``, nested blocks to their outer
    instance) or the stroke itself."""
    sid = str(getattr(st, "id", "") or "")
    if sid.startswith("INSERT:"):
        return sid.split("/", 1)[0]
    return sid or f"#{id(st)}"


def _groups(drawn) -> dict:
    g = getattr(drawn, "_face_groups", None)
    if g is None:
        g = {}
        for st in drawn.strokes:
            g.setdefault(_group_key(st), []).append(st)
        try:
            drawn._face_groups = g
        except AttributeError:
            pass
    return g


def _box_in_band(drawn, st, ka: tuple, band: tuple) -> bool:
    """Whether the stroke's drawn thing (its block instance, or itself) lies wholly in the band ``band`` (offsets from
    the thinner wall's axis) and spans ``FACE_BOX_FILL`` of its depth: a box drawn against the wall (a duct, a radiator,
    a shelf), the copy's own source, not the wall's face."""
    from wenart import geometry as _G
    lo, hi = band
    offs = [_soff(ka, _G.apply_affine(drawn.m6, p)) for s in _groups(drawn).get(_group_key(st), [st])
            for p in s.pts]
    if not offs:
        return False
    return min(offs) >= lo - FACE_TOL_M and max(offs) <= hi + FACE_TOL_M and \
        max(offs) - min(offs) >= FACE_BOX_FILL * (hi - lo)


def _face_spans(drawn, strip, ka: tuple, face: float, t0: float, t1: float, band: Optional[tuple] = None) -> list:
    """The spans along ``ka`` (``t``) that the drawing's straight strokes draw on the line at offset ``face`` within
    ``strip``: every straight piece of a stroke, plain or in a block (not on a pure notation layer, ``_no_face``; not of
    a box lying in ``band``, ``_box_in_band``), parallel within ``FACE_ANGLE_DEG`` and within ``FACE_TOL_M`` of the line,
    clipped to the strip (a long line passing through counts where it passes)."""
    from shapely.geometry import LineString as _LS
    from wenart import geometry as _G
    (ux, uy) = ka[1]
    spans = []
    for st in drawn._candidates(strip):
        if getattr(st, "arc", None):
            continue
        if _no_face(getattr(st, "layer", None)):
            continue
        if band is not None and _box_in_band(drawn, st, ka, band):
            continue
        piece_min = FACE_PIECE_LINE_MIN_M if _piece_layer(getattr(st, "layer", None)) else FACE_PIECE_MIN_M
        pts = [_G.apply_affine(drawn.m6, p) for p in st.pts]
        for a, c in zip(pts, pts[1:]):
            length = math.dist(a, c)
            if length < piece_min:
                continue
            if abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux) > math.sin(math.radians(FACE_ANGLE_DEG)) * length:
                continue
            piece = _LS([a, c]).intersection(strip)
            if piece.is_empty:
                continue
            for g in getattr(piece, "geoms", [piece]):
                cs = list(getattr(g, "coords", []))
                if len(cs) < 2 or max(abs(_soff(ka, q) - face) for q in cs) > FACE_TOL_M:
                    continue
                lo, hi = sorted((_t(ka, cs[0]), _t(ka, cs[-1])))
                lo, hi = max(lo, t0), min(hi, t1)
                if hi > lo:
                    spans.append((lo, hi))
    return spans


def _union(iv: list) -> list:
    out: list = []
    for a, c in sorted((float(a), float(c)) for a, c in iv if c > a):
        if out and a <= out[-1][1] + 1e-9:
            out[-1][1] = max(out[-1][1], c)
        else:
            out.append([a, c])
    return [(a, c) for a, c in out]


def _minus(iv: list, cut: list) -> list:
    out = []
    for a, c in _union(iv):
        parts = [(a, c)]
        for x, y in _union(cut):
            parts = [q for p in parts for q in ((p[0], min(p[1], x)), (max(p[0], y), p[1])) if q[1] - q[0] > 1e-9]
        out.extend(parts)
    return out


def _length(iv: list) -> float:
    return sum(c - a for a, c in _union(iv))


def _bridge(spans: list) -> list:
    """The drawn intervals of a face: the spans, and a run of ``FACE_DASH_MIN`` or more pieces whose gaps are at most
    ``FACE_DASH_GAP_M`` drawn whole (a dashed line, a line drawn in pieces)."""
    pieces = _union(spans)
    out, run = [], []
    for p in pieces + [None]:
        if p is not None and run and p[0] - run[-1][1] <= FACE_DASH_GAP_M:
            run.append(p)
            continue
        if run:
            out.extend([(run[0][0], run[-1][1])] if len(run) >= FACE_DASH_MIN else run)
        run = [p] if p is not None else []
    return _union(out)


def _abutting(ka: tuple, side: int, face: float, t0: float, t1: float, walls: list, skip: tuple) -> list:
    """The bands along the face (``t`` intervals) where a wall beyond it abuts it: at ``FACE_ABUT_ANGLE_DEG`` or more to
    the thinner wall, one end at the face (or nearer the wall) and reaching ``FACE_ABUT_MIN_M`` beyond it."""
    out = []
    for w in walls or []:
        if not isinstance(w, dict) or w.get("id") in skip or w.get("start") is None or w.get("end") is None:
            continue
        aw = _axis(w)
        if aw is None or abs(aw[1][0] * ka[1][1] - aw[1][1] * ka[1][0]) < math.sin(math.radians(FACE_ABUT_ANGLE_DEG)):
            continue
        sa, sb = side * _soff(ka, w["start"]), side * _soff(ka, w["end"])
        fs = side * face
        if min(sa, sb) > fs + FACE_TOL_M or max(sa, sb) < fs + FACE_ABUT_MIN_M:
            continue
        # where its axis crosses the face line
        pa, pb = (w["start"], w["end"]) if sa <= sb else (w["end"], w["start"])
        k = (fs - min(sa, sb)) / max(abs(sb - sa), 1e-9)
        q = [float(pa[i]) + (float(pb[i]) - float(pa[i])) * max(0.0, min(1.0, k)) for i in (0, 1)]
        tc, hw = _t(ka, q), float(w.get("thickness") or 0.0) / 2.0
        if tc + hw < t0 or tc - hw > t1:
            continue
        out.append((max(t0, tc - hw), min(t1, tc + hw)))
    return out


def undrawn_face(dup: dict, keep: dict, drawn, openings: list = (), walls: list = ()) -> Optional[dict]:
    """30 Nov 2026 (round 5c-B, B3; module constants ``FACE_*``): when the thicker wall ``dup`` lying over ``keep``
    has exactly one face beyond ``keep``'s band and the drawing (``drawn``: ``wenart.ingest.drawn_strokes.Drawn`` of
    the level) draws no wall line along that face over ``FACE_DRAWN_SHARE`` of the stretch they share (its openings and
    the walls abutting the face, ``walls``, left out), ``{"side", "face", "keep_face", "t0", "t1", "drawn_share",
    "fold": [(t, t)], "keep_parts": [(t, t)]}`` (offsets from ``keep``'s axis, metres; the stretch along it; the
    intervals of ``dup`` along ``keep``'s axis that go and that stay thick: the drawn stretches of ``FACE_REAL_MIN_M`` or
    more and the parts beyond ``keep``'s ends), else None (pure)."""
    if drawn is None:
        return None
    ka = _axis(keep)
    if ka is None:
        return None
    tk, td = float(keep.get("thickness") or 0.0), float(dup.get("thickness") or 0.0)
    if td > FACE_WALL_MAX_M:
        return None                                  # no wall: a slab, a terrace band or a block read as one
    if dup.get("exterior") or keep.get("exterior"):
        return None                                  # a facade: its leaves are the double-leaf rules' (C0086, UL362)
    od = (_soff(ka, dup["start"]) + _soff(ka, dup["end"])) / 2.0
    hi_d, lo_d = od + td / 2.0, od - td / 2.0
    up, down = hi_d > tk / 2.0 + FACE_BEYOND_M, lo_d < -tk / 2.0 - FACE_BEYOND_M
    if up == down:                                   # no face beyond, or both: a band round the wall (plaster), left
        return None
    near_ok = (lo_d >= -tk / 2.0 - BAND_FACE_TOL_M) if up else (hi_d <= tk / 2.0 + BAND_FACE_TOL_M)
    if not near_ok:
        return None
    face, keep_face = (hi_d, tk / 2.0) if up else (lo_d, -tk / 2.0)
    d0, d1 = sorted((_t(ka, dup["start"]), _t(ka, dup["end"])))
    t0, t1 = max(d0, 0.0), min(d1, ka[2])
    if t1 - t0 < MIN_COPY_M:
        return None
    (x0, y0), (ux, uy), _ = ka
    nx, ny = -uy, ux

    def pt(t, o):
        return (x0 + ux * t + nx * o, y0 + uy * t + ny * o)
    from shapely.geometry import Polygon
    strip = Polygon([pt(t0, face - FACE_TOL_M), pt(t1, face - FACE_TOL_M), pt(t1, face + FACE_TOL_M),
                     pt(t0, face + FACE_TOL_M)])
    side = 1 if up else -1
    band = (min(face, keep_face), max(face, keep_face))
    drawn_iv = _bridge(_face_spans(drawn, strip, ka, face, t0, t1, band))
    neutral = []
    for o in openings or []:
        if o.get("wall_id") in (dup.get("id"), keep.get("id")) and o.get("center") is not None:
            tc, hw = _t(ka, o["center"]), float(o.get("width") or 0.0) / 2.0
            if tc + hw > t0 and tc - hw < t1:
                neutral.append((max(t0, tc - hw), min(t1, tc + hw)))
    neutral += _abutting(ka, side, face, t0, t1, walls, (dup.get("id"), keep.get("id")))
    neutral = _union(neutral)
    judged = _length([(t0, t1)]) - _length(neutral)
    share = _length(_minus(drawn_iv, neutral)) / max(judged, 1e-6)
    if share >= FACE_DRAWN_SHARE:
        return None
    # the stretches that stay thick: the drawn ones of FACE_REAL_MIN_M or more, a neutral band (an opening, an abutting
    # wall) joining them only where drawn runs stand on both its sides (an opening in a drawn stretch); a band at the
    # end of a drawn run goes with the undrawn stretch
    runs = _union(drawn_iv)
    real = list(runs)
    for x, y in neutral:
        left = any(abs(c - x) <= FACE_DASH_GAP_M or (a <= x <= c) for a, c in runs)
        right = any(abs(a - y) <= FACE_DASH_GAP_M or (a <= y <= c) for a, c in runs)
        if left and right:
            real.append((x, y))
    real = [iv for iv in _union(real) if iv[1] - iv[0] >= FACE_REAL_MIN_M]
    fold = [iv for iv in _minus([(t0, t1)], real) if iv[1] - iv[0] >= FACE_PIECE_MIN_M]
    if _length(fold) < MIN_COPY_M / 2.0:
        return None                                  # what is undrawn is too short to be a copy: left as read
    keep_parts = [iv for iv in _union(real + [(d0, t0), (t1, d1)]) if iv[1] - iv[0] >= FACE_REAL_MIN_M]
    return {"side": side, "face": face, "keep_face": keep_face, "t0": t0, "t1": t1, "drawn_share": round(share, 3),
            "fold": [(round(a, 4), round(c, 4)) for a, c in fold],
            "keep_parts": [(round(a, 4), round(c, 4)) for a, c in keep_parts]}


def _face_edges(b: dict, keep: dict, info: dict) -> list:
    """``[(room, polygon, t from, t to)]``: the rooms of ``keep``'s level whose edge stands on the false face
    (``undrawn_face``) along ``FACE_ROOM_EDGE_M`` or more of the stretch (pure)."""
    from shapely.geometry import LineString, Polygon
    ka = _axis(keep)
    (x0, y0), (ux, uy), _ = ka
    nx, ny = -uy, ux

    def pt(t, o):
        return (x0 + ux * t + nx * o, y0 + uy * t + ny * o)
    line = LineString([pt(info["t0"], info["face"]), pt(info["t1"], info["face"])])
    out = []
    for r in b.get("rooms") or []:
        if r.get("level_id") != keep.get("level_id") or len(r.get("polygon") or []) < 3:
            continue
        try:
            poly = Polygon(r["polygon"]).buffer(0)
        except (ValueError, TypeError):
            continue
        edge = poly.boundary.intersection(line.buffer(FACE_TOL_M / 2.0, cap_style=2))
        if edge.is_empty or edge.length < FACE_ROOM_EDGE_M:
            continue
        ts = []
        for g in getattr(edge, "geoms", [edge]):
            for q in getattr(g, "coords", []):
                if abs(_soff(ka, q) - info["face"]) <= FACE_TOL_M:
                    ts.append(_t(ka, q))
        if len(ts) < 2:
            continue
        a, c = max(min(ts), info["t0"]), min(max(ts), info["t1"])
        if c - a >= FACE_ROOM_EDGE_M:
            out.append((r, poly, a, c))
    return out


def _rooms_to_face(b: dict, keep: dict, info: dict) -> list:
    """The rooms of ``keep``'s level that stood on the false face (``undrawn_face``) reach ``keep``'s face: each room's
    polygon takes the strip between the two faces along the stretch its edge on the false face covers, when no other
    room holds that strip (in place; the ids of the rooms changed)."""
    from shapely.geometry import Polygon
    ka = _axis(keep)
    (x0, y0), (ux, uy), _ = ka
    nx, ny = -uy, ux

    def pt(t, o):
        return (x0 + ux * t + nx * o, y0 + uy * t + ny * o)
    lo, hi = sorted((info["face"], info["keep_face"]))
    rooms = [r for r in b.get("rooms") or [] if r.get("level_id") == keep.get("level_id")
             and len(r.get("polygon") or []) >= 3]
    changed = []
    for r, poly, a, c in _face_edges(b, keep, info):
        strip = Polygon([pt(a, lo), pt(c, lo), pt(c, hi), pt(a, hi)])
        if any(o is not r and Polygon(o["polygon"]).buffer(0).intersection(strip).area > 0.01 for o in rooms):
            continue
        grown = poly.union(strip.buffer(0.001, join_style=2)).buffer(-0.001, join_style=2).simplify(0.002)
        if grown.geom_type != "Polygon" or grown.area <= poly.area + 0.01:
            continue
        old = [list(p) for p in r["polygon"]]
        r["polygon"] = [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in list(grown.exterior.coords)[:-1]]
        r.setdefault("corrected_by_ai", {"by": "code", "rule": RULE,
                                         "reason": f"its edge stood on the false face of a wall read over "
                                                   f"{keep['id']}: it reaches {keep['id']}'s face",
                                         "changed": {"polygon": old}})
        if isinstance(r.get("area"), (int, float)):
            r["area"] = round(grown.area, 3)
        changed.append(r["id"])
    return changed


def _rank(w: dict) -> tuple:
    ax = _axis(w)
    return (ax[2] if ax else 0.0, float(w.get("thickness") or 0.0), "".join(chr(255 - ord(c)) for c in str(w["id"])))


def _rename(node, old: str, new: str) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "wall_id" and v == old:
                node[k] = new
            else:
                _rename(v, old, new)
    elif isinstance(node, list):
        for v in node:
            _rename(v, old, new)


STAIR_WALL_EMBED_M = 0.03       # 13 Nov 2026: a wall face this deep inside a stair's flight is a reading error ...
STAIR_WALL_MIN_T_M = 0.05       # ... the wall keeps at least this thickness once its face is moved to the flight's side
STAIR_WALL_ALONG_M = 0.10       # ... running at least this far along the flight (real10's 0.14-0.29 m pairing stubs)
STAIR_WALL_DEEP = 0.25          # ... and only a face reaching a quarter of the flight in (the walking line runs half way in;
#                                 a flight read a little too wide is no reason to move a wall)


LEAFLESS_NOTE = "swing arc without a drawn leaf"     # ``openings._opening``: a door from an arc alone
ONE_DOOR_RULE = "reading.one_door_per_gap"


SLIDING_LINES_NOTE = "drawn parallel to the wall without a swing arc"   # ``openings._opening``: a door from lines alone
SECOND_LEAF_MIN_M = 0.30            # the rest of a door's frame beside its swung leaf this wide is a second leaf


def _leafless(o: dict) -> bool:
    ev = o.get("evidence") or []
    return any(isinstance(e, dict) and e.get("note") == LEAFLESS_NOTE for e in (ev if isinstance(ev, list) else [ev]))


def _lines_only(o: dict) -> bool:
    """A sliding door read from lines parallel to its wall, no swing arc (a frame's lines can read so)."""
    ev = o.get("evidence") or []
    return o.get("operation") == "sliding" and any(
        isinstance(e, dict) and SLIDING_LINES_NOTE in str(e.get("note") or "") for e in (ev if isinstance(ev, list) else [ev]))


def one_door_per_gap(b: dict, warn: Callable[[str], None] = lambda _m: None) -> list[str]:
    """19 Nov 2026 (review A3, M5: real09 L-1..L2, one bedroom door read as two in one gap: d_L0_020 from its own arc
    and leaf, d_L0_014 from the arc ARC:82D alone, which is the swing of the flat's entrance door in the cross wall): two
    doors on one wall covering at least ``SAME_OPENING_SHARE`` of the narrower are one door read twice when one of them is
    read from a swing arc alone (``LEAFLESS_NOTE``) and the other from its drawn swing with its leaf (``_drawn``): the
    arc-only door goes to ``openings_merged`` (``corrected_by_ai``, merged into the other). Mutates ``b``; returns the
    merged ids.

    19 Nov 2026 (review A3, A3FC-3: real13's main entrance, one 150 cm double door in its KAPI-KASA frame, read as a
    1.50 m sliding door from the frame lines of the 100 cm leaf and a 0.91 m swing door inside it): a sliding door read
    from lines alone (``_lines_only``) over which a drawn swing door stands is that door's frame: the swing door takes
    the frame's span, a double door when the rest beside its leaf is a leaf wide (``SECOND_LEAF_MIN_M``), and the
    sliding door goes to ``openings_merged``."""
    walls = {w["id"]: w for w in b.get("walls") or [] if isinstance(w, dict) and w.get("id")}
    doors = [o for o in b.get("openings") or [] if isinstance(o, dict) and o.get("type") == "door"
             and o.get("wall_id") in walls and o.get("center")]
    gone: list[str] = []
    for o in doors:
        if o["id"] in gone or not _lines_only(o):
            continue
        ax = _axis(walls[o["wall_id"]])
        if ax is None:
            continue
        t, half = _t(ax, o["center"]), float(o.get("width") or 0.0) / 2.0
        for p in doors:
            if p is o or p["id"] in gone or p.get("wall_id") != o["wall_id"] or not _drawn(p) or _leafless(p):
                continue
            tp, hp = _t(ax, p["center"]), float(p.get("width") or 0.0) / 2.0
            cover = min(t + half, tp + hp) - max(t - half, tp - hp)
            if cover < SAME_OPENING_SHARE * max(min(2 * half, 2 * hp), 1e-6) or 2 * hp > 2 * half + 0.05:
                continue
            lo, hi = min(t - half, tp - hp), max(t + half, tp + hp)
            rest = (hi - lo) - 2 * hp
            (x0, y0), (ux, uy), _ = ax
            before = {"center": list(p["center"]), "width": p.get("width"), "operation": p.get("operation")}
            p["center"] = [round(x0 + ux * (lo + hi) / 2.0, 4), round(y0 + uy * (lo + hi) / 2.0, 4)]
            p["width"] = round(hi - lo, 4)
            if rest >= SECOND_LEAF_MIN_M:
                p["operation"], p["operation_source"] = "double", "geometry"
            reason = (f"the sliding door {o['id']} ({2 * half:.2f} m) is read from lines alone where the swing door "
                      f"{p['id']} ({2 * hp:.2f} m) stands: the lines are its frame; the door takes the frame's "
                      f"{hi - lo:.2f} m" + (f", the {rest:.2f} m beside its leaf a second leaf (double door)"
                                             if rest >= SECOND_LEAF_MIN_M else ""))
            p["corrected_by_ai"] = {"by": "code", "rule": ONE_DOOR_RULE, "reason": reason, "before": before,
                                    "evidence": [o["id"]]}
            b["openings"] = [x for x in b["openings"] if x is not o]
            b.setdefault("openings_merged", []).append(dict(copy.deepcopy(o), merged_into=p["id"], corrected_by_ai={
                "by": "code", "rule": ONE_DOOR_RULE, "reason": reason, "evidence": [p["id"]]}))
            gone.append(o["id"])
            warn(f"one door per gap: {reason}")
            break
    for o in doors:
        if o["id"] in gone or not _leafless(o):
            continue
        ax = _axis(walls[o["wall_id"]])
        if ax is None:
            continue
        t, half = _t(ax, o["center"]), float(o.get("width") or 0.0) / 2.0
        for p in doors:
            if p is o or p["id"] in gone or p.get("wall_id") != o["wall_id"] or _leafless(p) or not _drawn(p):
                continue
            tp, hp = _t(ax, p["center"]), float(p.get("width") or 0.0) / 2.0
            cover = min(t + half, tp + hp) - max(t - half, tp - hp)
            if cover < SAME_OPENING_SHARE * max(min(2 * half, 2 * hp), 1e-6):
                continue
            arcs = ", ".join(str(e.get("entity")) for e in o.get("evidence") or [] if isinstance(e, dict)
                             and e.get("entity"))
            reason = (f"{o['id']} ({float(o.get('width') or 0):.2f} m) is read from a swing arc alone ({arcs}) in the gap "
                      f"the door {p['id']} fills with its own arc and leaf: one door read twice, the arc another "
                      f"door's swing")
            b["openings"] = [x for x in b["openings"] if x is not o]
            b.setdefault("openings_merged", []).append(dict(copy.deepcopy(o), merged_into=p["id"], corrected_by_ai={
                "by": "code", "rule": ONE_DOOR_RULE, "reason": reason, "evidence": [p["id"]]}))
            gone.append(o["id"])
            warn(f"one door per gap: {reason}")
            break
    return gone


def stair_side_walls(b: dict, warn: Callable[[str], None] = lambda _m: None) -> list[str]:
    """13 Nov 2026 (review BLD-05: real10's stairwell plaster faces were paired with the stairs' walking lines, drawn on
    the same layer, into walls 0.57-0.71 m thick standing across half of each flight): a wall running along a stair's
    flight whose face lies more than ``STAIR_WALL_EMBED_M`` inside the flight while its other face lies outside it has
    that face moved to the flight's side (its thickness and centre line follow); the wall is labelled
    ``corrected_by_ai`` (by code) with its drawn line and thickness. Walls across a flight, or wholly inside it, are left
    as read. Mutates ``b["walls"]``; returns one line per wall."""
    notes = []
    walls = b.get("walls") or []
    for f in b.get("furniture") or []:
        st = f.get("stair") or {}
        if not ST.is_stair(f) or not st.get("flights"):
            continue
        for fl in st["flights"]:
            try:
                s0, e0, fw = tuple(fl["start"][:2]), tuple(fl["end"][:2]), float(fl["width"])
            except (KeyError, TypeError, ValueError):
                continue
            length = math.dist(s0, e0)
            if length < 0.3 or fw <= 0:
                continue
            u = ((e0[0] - s0[0]) / length, (e0[1] - s0[1]) / length)
            n = (-u[1], u[0])
            for w in walls:
                if w.get("level_id") != f.get("level_id") or w.get("start") == w.get("end"):
                    continue
                a, c = tuple(w["start"][:2]), tuple(w["end"][:2])
                wl = math.dist(a, c)
                wu = ((c[0] - a[0]) / wl, (c[1] - a[1]) / wl)
                if abs(u[0] * wu[1] - u[1] * wu[0]) > 0.05:
                    continue                                         # not along the flight
                ta = sorted(((q[0] - s0[0]) * u[0] + (q[1] - s0[1]) * u[1]) for q in (a, c))
                if min(ta[1], length) - max(ta[0], 0.0) < min(STAIR_WALL_ALONG_M, length / 2.0):
                    continue
                off = (a[0] - s0[0]) * n[0] + (a[1] - s0[1]) * n[1]
                t = float(w.get("thickness") or 0.0) / 2.0
                lo, hi = off - t, off + t
                deep = max(STAIR_WALL_EMBED_M, STAIR_WALL_DEEP * fw)
                if off >= 0 and lo < fw / 2.0 - deep and hi > fw / 2.0 + 0.02:
                    nlo, nhi = fw / 2.0, hi
                elif off < 0 and hi > -fw / 2.0 + deep and lo < -fw / 2.0 - 0.02:
                    nlo, nhi = lo, -fw / 2.0
                else:
                    continue
                if nhi - nlo < STAIR_WALL_MIN_T_M:
                    continue
                shift = (nlo + nhi) / 2.0 - off
                before = {"start": list(w["start"]), "end": list(w["end"]), "thickness": w.get("thickness")}
                w["start"] = [round(a[0] + n[0] * shift, 4), round(a[1] + n[1] * shift, 4)]
                w["end"] = [round(c[0] + n[0] * shift, 4), round(c[1] + n[1] * shift, 4)]
                w["thickness"] = round(nhi - nlo, 4)
                reason = (f"its face stood {abs((lo if off >= 0 else hi) - (fw / 2.0 if off >= 0 else -fw / 2.0)):.2f} m "
                          f"inside the flight of stair {f.get('id')} (a stair line paired with the stairwell's face): "
                          f"the face moved to the flight's side")
                w["corrected_by_ai"] = {"by": "code", "rule": "stair_side_wall", "reason": reason, "before": before}
                notes.append(f"{w.get('id')}: {before['thickness']} -> {w['thickness']} m thick, {reason}")
                warn(f"stair side wall: {notes[-1]}")
    return notes


def in_band(d: dict, walls: list) -> list:
    """The thicker walls (``THICKER_TOL_M``) parallel to ``d`` (``ANGLE_DEG``) whose band holds both of ``d``'s faces
    (within ``BAND_FACE_TOL_M``) along part of its length, when together they cover ``OVERLAP_SHARE`` of it; else []
    (pure; R09-11)."""
    ad = _axis(d)
    if ad is None or ad[2] < MIN_COPY_M:
        return []
    td = float(d.get("thickness") or 0.0)
    spans, hosts = [], []
    for c in walls:
        if c is d or c.get("level_id") != d.get("level_id"):
            continue
        ac = _axis(c)
        tc = float(c.get("thickness") or 0.0)
        if ac is None or tc <= td + THICKER_TOL_M:
            continue
        if abs(ad[1][0] * ac[1][1] - ad[1][1] * ac[1][0]) > math.sin(math.radians(ANGLE_DEG)):
            continue
        if max(_off(ac, d["start"]), _off(ac, d["end"])) + td / 2.0 > tc / 2.0 + BAND_FACE_TOL_M:
            continue
        t0, t1 = sorted((_t(ad, c["start"]), _t(ad, c["end"])))
        lo, hi = max(0.0, t0), min(ad[2], t1)
        if hi > lo:
            spans.append((lo, hi))
            hosts.append(c)
    covered, end = 0.0, None
    for lo, hi in sorted(spans):
        if end is None or lo > end:
            covered += hi - lo
            end = hi
        elif hi > end:
            covered += hi - end
            end = hi
    return hosts if covered >= OVERLAP_SHARE * ad[2] - 1e-6 else []


def _split_copy(b: dict, walls: list, dropped: dict, false_face: dict, dup_id: str) -> None:
    """A thicker wall whose false face is undrawn only in part (``false_face[dup_id]["fold"]``): its stretches that
    stay (``keep_parts``, ``FACE_REAL_MIN_M`` or more; shorter ones go with the fold) are built as walls of their own (the
    longest keeps its id, the others ``<id>_<n>``), each undrawn stretch is a copy of its own (``<id>_f<n>``) that goes
    into the thinner wall; the openings follow the stretch their centre stands on (in place)."""
    info = false_face[dup_id]
    stay = [iv for iv in info["keep_parts"] if iv[1] - iv[0] >= FACE_REAL_MIN_M]
    if not stay:
        false_face[dup_id] = dict(info, keep_parts=[])         # nothing long enough stays: the whole wall goes
        return
    false_face.pop(dup_id)
    keep_id = dropped.pop(dup_id)
    by_id = {w["id"]: w for w in walls}
    dup, keep = by_id[dup_id], by_id[keep_id]
    ka = _axis(keep)
    ts, te = _t(ka, dup["start"]), _t(ka, dup["end"])
    fold = _union(list(info["fold"]) + [iv for iv in info["keep_parts"] if iv[1] - iv[0] < FACE_REAL_MIN_M])

    def at(t):
        k = (t - ts) / (te - ts) if abs(te - ts) > 1e-9 else 0.0
        return [round(float(dup["start"][i]) + (float(dup["end"][i]) - float(dup["start"][i])) * k, 4) + 0.0
                for i in (0, 1)]

    def piece(iv, pid, note):
        lo, hi = iv
        s, e = (at(lo), at(hi)) if te >= ts else (at(hi), at(lo))
        w = dict(copy.deepcopy(dup), id=pid, start=s, end=e)
        w["corrected_by_ai"] = {"by": "code", "rule": RULE, "reason": note,
                                "changed": {"start": list(dup["start"]), "end": list(dup["end"]), "id": dup_id}}
        return w
    stay.sort(key=lambda iv: iv[0] - iv[1])                      # the longest first: it keeps the id
    new_stay = [piece(iv, dup_id if k == 0 else f"{dup_id}_{k + 1}",
                      f"the stretch of {dup_id} whose face the drawing draws ({iv[1] - iv[0]:.2f} m) stays "
                      f"{float(dup.get('thickness') or 0):.2f} m thick; its undrawn stretch goes into {keep_id}")
                for k, iv in enumerate(stay)]
    new_fold = [piece(iv, f"{dup_id}_f{k + 1}", f"the undrawn stretch of {dup_id} over {keep_id}")
                for k, iv in enumerate(fold)]
    parts = [(iv, w) for iv, w in zip(stay, new_stay)] + [(iv, w) for iv, w in zip(fold, new_fold)]
    for o in b.get("openings") or []:
        if isinstance(o, dict) and o.get("wall_id") == dup_id and o.get("center") is not None:
            t = _t(ka, o["center"])
            iv, w = min(parts, key=lambda p: 0.0 if p[0][0] <= t <= p[0][1] else min(abs(t - p[0][0]),
                                                                                      abs(t - p[0][1])))
            o["wall_id"] = w["id"]
    k = next(i for i, w in enumerate(walls) if w["id"] == dup_id)
    walls[k:k + 1] = new_stay + new_fold
    bw = b.get("walls") or []
    k = next(i for i, w in enumerate(bw) if isinstance(w, dict) and w.get("id") == dup_id)
    bw[k:k + 1] = new_stay + new_fold
    for iv, w in zip(fold, new_fold):
        dropped[w["id"]] = keep_id
        false_face[w["id"]] = dict(info, t0=iv[0], t1=iv[1], fold=[iv], keep_parts=[], split_of=dup_id,
                                   kept=[x["id"] for x in new_stay])


def merge_twin_walls(b: dict, warn: Callable[[str], None] = lambda _m: None,
                     drawn_by_level: Optional[dict] = None) -> list[str]:
    """Drop every wall read twice (mutates ``b``; module docstring) and every thinner wall inside the band of thicker
    collinear walls (``in_band``, R09-11: its openings go to the host wall they stand on). Returns the dropped wall
    ids. ``drawn_by_level`` (``{level id: Drawn}``, 30 Nov 2026, B3): a thicker wall over a thinner one whose own face
    the drawing does not draw is a copy too (``undrawn_face``)."""
    walls = [w for w in b.get("walls") or [] if isinstance(w, dict) and w.get("id")]
    dropped: dict[str, str] = {}
    hosts_of: dict[str, list] = {}
    false_face: dict[str, dict] = {}
    for i, a in enumerate(walls):
        for c in walls[i + 1:]:
            if a["id"] in dropped or c["id"] in dropped or not twin_of(a, c):
                continue
            keep, dup = (a, c) if _rank(a) >= _rank(c) else (c, a)
            if _axis(dup)[2] < MIN_COPY_M:
                continue                       # a column or a pier in the wall, not a copy of it
            if float(dup.get("thickness") or 0.0) > float(keep.get("thickness") or 0.0) + THICKER_TOL_M:
                info = undrawn_face(dup, keep, (drawn_by_level or {}).get(dup.get("level_id")), b.get("openings") or [],
                                    walls)
                if info is None:
                    continue                   # a thicker stretch the drawing draws, or no strokes to tell
                # only the stretches a room stood on go (nothing else was cut short); the rest stays thick
                fold = [iv for iv in info["fold"] if _face_edges(b, keep, dict(info, t0=iv[0], t1=iv[1]))]
                if not fold:
                    continue                   # no room stood on the false face: nothing cut short, left as read
                info = dict(info, fold=fold, keep_parts=[iv for iv in _union(
                    list(info["keep_parts"]) + [iv for iv in info["fold"] if iv not in fold]) if iv[1] - iv[0] > 1e-6])
                false_face[dup["id"]] = info
            dropped[dup["id"]] = keep["id"]
    for dup_id, info in list(false_face.items()):
        if info.get("keep_parts"):
            _split_copy(b, walls, dropped, false_face, dup_id)
    for d in walls:
        if d["id"] in dropped:
            continue
        hosts = [c for c in in_band(d, [w for w in walls if w["id"] not in dropped])]
        if hosts:
            ad = _axis(d)

            def along(c):
                t0, t1 = sorted((_t(ad, c["start"]), _t(ad, c["end"])))
                return min(ad[2], t1) - max(0.0, t0)
            dropped[d["id"]] = max(hosts, key=along)["id"]
            hosts_of[d["id"]] = [c["id"] for c in hosts]
    if not dropped:
        return []
    by_id = {w["id"]: w for w in walls}
    ops = [o for o in b.get("openings") or [] if isinstance(o, dict)]
    for dup_id, keep_id in dropped.items():
        while keep_id in dropped:                      # a chain of copies ends at the kept one
            keep_id = dropped[keep_id]
        dup, keep = by_id[dup_id], by_id[keep_id]
        ax = _axis(keep)
        if dup_id in hosts_of:
            reason = (f"{dup_id} ({float(dup.get('thickness') or 0):.2f} m) lies with both faces inside the band of the "
                      f"thicker parallel wall(s) {', '.join(hosts_of[dup_id])}, which cover "
                      f"{OVERLAP_SHARE:.0%} or more of it: a line inside the wall read as a wall; {dup_id} is not built")
        elif dup_id in false_face:
            ff = false_face[dup_id]
            what = (f"the stretch {dup_id} of {ff['split_of']}" if ff.get("split_of") else dup_id)
            reason = (f"{what} ({float(dup.get('thickness') or 0):.2f} m) lies over {keep_id} "
                      f"({float(keep.get('thickness') or 0):.2f} m) along {ff['t1'] - ff['t0']:.2f} m with one face "
                      f"{abs(ff['face'] - ff['keep_face']):.2f} m beyond it that the drawing does not draw (a wall line "
                      f"along {ff['drawn_share']:.0%} of it, under {FACE_DRAWN_SHARE:.0%}), and a room stood on that "
                      f"face: a wall built over another wall is one wall; {dup_id} is not built"
                      + (f" (the drawn stretch(es) {', '.join(ff['kept'])} stay)" if ff.get("kept") else ""))
        else:
            reason = (f"{dup_id} lies in {keep_id} ({_off(ax, [(float(dup['start'][i]) + float(dup['end'][i])) / 2.0 for i in (0, 1)]):.3f} m "
                      f"apart, parallel, overlapping): one wall read twice; {dup_id} is not built")
        moved, merged = [], []
        for o in [o for o in ops if o.get("wall_id") == dup_id]:
            host_id = keep_id
            if dup_id in hosts_of:
                # R09-11: the opening goes to the host wall it stands on (the nearest along its line)
                def gap(c, o=o):
                    ac = _axis(c)
                    t = _t(ac, o["center"])
                    return max(0.0, -t, t - ac[2])
                host_id = min(hosts_of[dup_id], key=lambda cid: gap(by_id[cid]))
                while host_id in dropped:
                    host_id = dropped[host_id]
            ax = _axis(by_id[host_id])
            keep_here = host_id
            t = _t(ax, o["center"])
            half = float(o.get("width") or 0.0) / 2.0
            same = None
            for p in ops:
                if p is o or p.get("wall_id") != keep_here:
                    continue
                tp, hp = _t(ax, p["center"]), float(p.get("width") or 0.0) / 2.0
                cover = min(t + half, tp + hp) - max(t - half, tp - hp)
                if cover >= SAME_OPENING_SHARE * max(min(2 * half, 2 * hp), 1e-6):
                    same = p
                    break
            why = typed_door(o) if same is not None and o.get("type") == "door" and same.get("type") == "opening" \
                and not same.get("virtual") else None
            if why:
                # 12 Nov 2026 (real07 C0047, the user's correction: the Kat Kal. door read on the copy, a 1.56 m gap read
                # over it on the kept wall; the door was merged into the gap and lost): a drawn door outranks a gap
                # read over it, the gap is merged into the door. 26 Nov 2026 (R27, UL395, the user's C0100 on real06:
                # "sliding door"): any typed door does (``typed_door``: a swing, sliding leaves on a door layer, a door
                # block, a size tag); it keeps its own width, the rest of the gap is the wall's (the drawn piers)
                b["openings"] = [x for x in b["openings"] if x is not same]
                ops = [x for x in ops if x is not same]
                b.setdefault("openings_merged", []).append(dict(copy.deepcopy(same), merged_into=o["id"], corrected_by_ai={
                    "by": "code", "rule": RULE, "reason": f"{same['id']} ({float(same.get('width') or 0):.2f} m) of "
                                                           f"{keep_here} is the door {o['id']} "
                                                           f"({float(o.get('width') or 0):.2f} m) on {dup_id} read "
                                                           f"twice; the door is typed by {why}, the gap is not, so the "
                                                           f"door stays with its width and the rest of the gap is "
                                                           f"wall ({reason})"}))
                merged.append(f"{same['id']} -> {o['id']}")
                same = None
            if same is not None:
                b["openings"] = [x for x in b["openings"] if x is not o]
                ops = [x for x in ops if x is not o]
                b.setdefault("openings_merged", []).append(dict(copy.deepcopy(o), merged_into=same["id"], corrected_by_ai={
                    "by": "code", "rule": RULE, "reason": f"{o['id']} on {dup_id} is {same['id']} of {keep_here} read "
                                                           f"twice ({reason})"}))
                merged.append(f"{o['id']} -> {same['id']}")
                continue
            (x0, y0), (ux, uy), _ = ax
            keep_drawn(o, "center", list(o["center"]))
            o["center"] = [round(x0 + ux * t, 4), round(y0 + uy * t, 4)]
            o["wall_id"] = keep_here
            o["corrected_by_ai"] = {"by": "code", "rule": RULE, "reason": f"moved onto {keep_here}: {reason}",
                                    "changed": {"wall_id": dup_id}}
            moved.append(o["id"])
        b["walls"] = [w for w in b["walls"] if w.get("id") != dup_id]
        _rename(b, dup_id, keep_id)
        grown = _rooms_to_face(b, keep, false_face[dup_id]) if dup_id in false_face else []
        extra = {}
        if dup_id in false_face:
            ff = false_face[dup_id]
            extra["false_face"] = {"drawn_share": ff["drawn_share"], "length_m": round(ff["t1"] - ff["t0"], 3),
                                   "thickness_after": float(keep.get("thickness") or 0.0),
                                   **({"split_of": ff["split_of"], "kept": ff["kept"]} if ff.get("split_of") else {})}
        b.setdefault("walls_merged", []).append(dict(copy.deepcopy(dup), merged_into=keep_id, corrected_by_ai={
            "by": "code", "rule": RULE, "reason": reason, "evidence": list(dup.get("evidence") or [])
            + list(keep.get("evidence") or [])}, **({"rooms_to_face": grown} if grown else {}), **extra))
        warn(f"{dup_id}: {reason}" + (f"; openings moved: {', '.join(moved)}" if moved else "")
             + (f"; openings read twice, merged: {', '.join(merged)}" if merged else "")
             + (f"; rooms reaching {keep_id}'s face: {', '.join(grown)}" if grown else ""))
    return sorted(dropped)
