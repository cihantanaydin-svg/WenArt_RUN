"""Facades of glass and joinery (3 Nov 2026; user: "go ahead with the glazed facades").

What: ``close_rooms(walls, strokes, anchors)`` -> the faces of rooms whose walls do not close, closed along their
glazed facades, and ``facade_walls(walls, faces)`` -> the inferred walls on the parts of those faces where no wall
stands (the caller reads the windows and doors drawn across them with ``openings.openings_on_walls``: nothing is
invented).

- *Material*: the walls and the lines of the window, door and glass layers (``layer_names``; no swing arcs), each line
  a band ``BAND_M`` wide (a frame stands in a wall's place); 21 Nov 2026: a line standing in a drawn wall's line takes
  that wall's band (``facade_band``), so the inferred facade wall lies on the drawn facade line.
- *Links*: from each open room's label ``RAYS`` rays are cast; a run of rays that escapes (no material within
  ``REACH_M``) leaves through a gap; the two hit points beside the run bound it, and a gap of at most ``LINK_M`` is
  linked by a band (a piece of wall the drawing shows on another layer, or not at all, between two frames). Rounds
  repeat until the label is closed in or nothing more links (``ROUNDS``).
- *Face*: the hole of material and links holding the label. A face larger than ``MAX_FACE_M2`` is no room.
- *Walls*: each straight piece of a face's boundary that lies on no drawn wall (and on no other closed face's wall
  already made) becomes an inferred wall, its face side on the boundary, ``thickness`` that of the drawn walls the face
  touches (median), evidence of the nearest drawn wall with method ``inferred``, rule ``glazed_facade``.

Why: real09, real11, real13, real14: the living rooms' facades are runs of windows and balcony doors on 'kapı-pencere'
/ 'KAPI-GOR', a column and short wall pieces on layers that are no wall layer: no wall face, so the walls never
closed and every floor was left out. Bridging one gap at a time (``wide_gaps``) cannot follow a facade of frames,
doors and short pieces; a dilate-and-erode closing bridges straight gaps along the axes only (an L-shaped gap between a
balcony door and a window stays open).

How: pure geometry in page metres.
"""
from __future__ import annotations

import math
import statistics
from typing import Optional

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

from wenart.ingest import rule_guards as RG
from wenart.ingest.generic import topology as TP

JOINERY_ROLES = ("window", "door", "glass")
BAND_M = 0.24                   # a frame line as a band this wide
MIN_LINE_M = 0.15               # shorter joinery lines (hinge ticks, handles) are left out
LEAF_END_M = 0.05               # a line ending this close to a swing arc's end is a door leaf
AXIS_TOL_DEG = 5.0              # frame lines run along or across the plan's walls within this
RAYS = 360
REACH_M = 30.0
LINK_M = 1.6                    # a gap a room's rays escape through is linked up to this wide
LINK_BAND_M = 0.2
SLIT_M = 0.12                   # slits narrower than twice this (a frame stopping short of a wall) are closed
ROUNDS = 4
MAX_FACE_M2 = 400.0             # a closed face larger than this is no room (a courtyard, the whole site)
ON_WALL_M = 0.06                # a face edge this close to a drawn wall lies on it
MIN_PIECE_M = 0.25              # a free stretch of a face's edge shorter than this makes no wall ...
MIN_SEGMENT_M = 0.02            # ... but within a longer stretch every segment does (no gap is left at a step)
SIMPLIFY_M = 0.06
DEFAULT_T_M = 0.2


def plan_dirs(walls: list, building: Optional[dict] = None):
    """The wall directions the frames of a facade may run along (degrees): the plan's dominant direction, and (round G3,
    W2, rule ``angled_facades``) every direction off it that the walls read hold at least ``openings.
    ANGLED_FRAME_MIN_M`` of (``openings.angled_frames``: a wing or a bay drawn at an angle has its windows along its own
    walls). None without walls; a float when the rule is off (as before)."""
    from wenart.ingest import rule_guards as RG
    from wenart.ingest.generic import openings as O

    if not walls:
        return None
    theta = O.dominant_angle(walls)
    if not RG.active("angled_facades", building):
        return theta
    out = _Dirs([theta] + [float(a) for a in O.angled_frames(walls, theta)])
    for t in out[1:]:
        out.walls[t] = [w for w in walls if math.dist(w.start, w.end) > 1e-9 and abs(
            (math.degrees(math.atan2(w.end[1] - w.start[1], w.end[0] - w.start[0])) - t + 45.0) % 90.0 - 45.0)
            <= AXIS_TOL_DEG]
    return out


class _Dirs(list):
    """The plan's wall directions (``plan_dirs``) with the read walls of each direction off the plan's frame."""

    def __init__(self, items):
        super().__init__(items)
        self.walls: dict = {}


ANGLED_LINE_M = 0.5            # a frame line along a direction off the plan's frame lies this near the line of a wall of
                               # that direction (its facade; a casement drawn open lies in a room)


def _along_angled_wall(a, b, t: float, walls: list) -> bool:
    """Round G3 (W2, ``angled_facades``): whether the frame line ``a``-``b`` runs along a read wall of the direction ``t``
    (parallel to it, not across) with its middle within ``ANGLED_LINE_M`` of that wall's line and reaching the wall's
    extent grown by ``LINK_M`` (a window between two pieces of an angled facade)."""
    ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0
    mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    for w in walls:
        L = math.dist(w.start, w.end)
        ux, uy = (w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L
        d = abs(ang - math.degrees(math.atan2(uy, ux)) % 180.0) % 180.0
        if min(d, 180.0 - d) > AXIS_TOL_DEG:
            continue                                       # across this wall: a jamb or a casement, not its facade
        rx, ry = mid[0] - w.start[0], mid[1] - w.start[1]
        off = abs(rx * uy - ry * ux)
        ends = [(q[0] - w.start[0]) * ux + (q[1] - w.start[1]) * uy for q in (a, b)]
        if off <= ANGLED_LINE_M + float(w.thickness) / 2.0 and min(ends) <= L + LINK_M and max(ends) >= -LINK_M:
            return True
    return False


def _dirs(theta) -> list:
    if theta is None:
        return []
    return [float(t) for t in theta] if isinstance(theta, (list, tuple)) else [float(theta)]


def joinery_lines(strokes: list, theta=None) -> list:
    """The frame lines of the window, door and glass layers, page metres: no swing arcs, no door leaf (a straight
    line from the end of a swing arc), and, given the plan's dominant wall direction ``theta`` (degrees; or a list of
    the plan's wall directions, ``plan_dirs``), only lines along or across one of them within ``AXIS_TOL_DEG`` (a
    casement drawn open stands at an angle into the room)."""
    from wenart.ingest.generic import layer_names as LN

    joinery = [st for st in strokes or [] if LN.layer_role(getattr(st, "layer", None)) in JOINERY_ROLES]
    arc_ends = []
    for st in joinery:
        pts = getattr(st, "pts", None) or []
        if getattr(st, "arc", None) and len(pts) >= 2:
            arc_ends += [tuple(pts[0]), tuple(pts[-1])]
    out = []
    for st in joinery:
        if getattr(st, "arc", None):
            continue
        pts = [tuple(p) for p in (getattr(st, "pts", None) or [])]
        if len(pts) < 2:
            continue
        line = LineString(pts)
        if line.length < MIN_LINE_M:
            continue
        a, b = pts[0], pts[-1]
        if any(math.dist(a, q) <= LEAF_END_M or math.dist(b, q) <= LEAF_END_M for q in arc_ends):
            continue                                       # a door leaf
        if theta is not None:
            ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            dirs = _dirs(theta)
            if abs((ang - dirs[0] + 45.0) % 90.0 - 45.0) > AXIS_TOL_DEG:
                walls_of = getattr(theta, "walls", {})
                if not any(abs((ang - t + 45.0) % 90.0 - 45.0) <= AXIS_TOL_DEG
                           and _along_angled_wall(a, b, t, walls_of.get(t, [])) for t in dirs[1:]):
                    continue                               # a leaf drawn open
        out.append(line)
    return out


# 21 Nov 2026 (the RC18 reader fix round, user OK; RC18 found real09's salon 2.88 m across against about 3.2 m drawn):
# a frame line's band of ``BAND_M`` centred on the line put the room's face ``BAND_M / 2`` inside the frames, and the
# inferred facade wall grew outwards from there: 0.1-0.27 m inside the drawn facade, the room short of its windows. A
# frame line standing in the line of a drawn wall (parallel, within the wall's half thickness plus ``FRAME_IN_WALL_M``
# of its axis, its end within ``FRAME_LINE_REACH_M`` along the line) takes that wall's band: the facade's inner and
# outer faces are the drawn wall's, so the inferred wall continues the drawn facade.
FRAME_IN_WALL_M = BAND_M / 2.0
# Built off in the RC18 round (21 Nov 2026): the truth record C0001 (the user's "go ahead with the glazed facades") held
# real09's walls where the machine had located them on the old reading, 0.1-0.27 m inside the drawn facade. Switched ON
# the same day (user OK, after seeing the salon with the rule on: "Yes, use the right one"): C0001's walls were moved onto
# the drawn facade line with `truth move` (logged in the record, the user's words kept). RC17
# ``inferred_wall_off_facade`` still names any inferred wall standing into the room off the drawn face.
FACADE_LINE_SNAP = True
FRAME_LINE_REACH_M = 0.30         # the frames stand between or next to the drawn wall pieces of that line: a wall further
                                  # along is another wall (real09 L3: a door frame snapped to a wall 1.25 m away left a
                                  # 3 cm crack at the room's corner and the room open)


def _wall_frames(walls: list) -> list:
    """``[(a, u, length, half thickness)]`` of the drawn walls (page metres)."""
    out = []
    for w in walls:
        (x0, y0), (x1, y1) = tuple(w.start)[:2], tuple(w.end)[:2]
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-6:
            continue
        out.append(((x0, y0), ((x1 - x0) / L, (y1 - y0) / L), L, float(w.thickness or 0.0) / 2.0))
    return out


def _band_candidates(line, frames: list) -> list:
    """``[(gap, offset, wall index, (t0, t1))]``: the drawn walls (``frames``) in whose line a frame line stands
    (parallel or across within ``AXIS_TOL_DEG``, both ends within the wall's half thickness plus ``FRAME_IN_WALL_M`` of
    its axis), with the gap along the axis from the wall's extent and the line's extent along it (pure)."""
    cs = list(line.coords)
    p, q = cs[0], cs[-1]
    out = []
    for k, (a, u, L, h) in enumerate(frames):
        if h <= 0.0:
            continue
        perp = [(c[0] - a[0]) * -u[1] + (c[1] - a[1]) * u[0] for c in (p, q)]
        if max(abs(d) for d in perp) > h + FRAME_IN_WALL_M + 1e-9:
            continue
        lu = ((q[0] - p[0]), (q[1] - p[1]))
        ln = math.hypot(*lu)
        along = ln < 1e-9 or abs(lu[0] * u[1] - lu[1] * u[0]) / ln <= math.sin(math.radians(AXIS_TOL_DEG))
        across = ln >= 1e-9 and abs(lu[0] * u[0] + lu[1] * u[1]) / ln <= math.sin(math.radians(AXIS_TOL_DEG))
        if not (along or across):
            continue
        ts = sorted((c[0] - a[0]) * u[0] + (c[1] - a[1]) * u[1] for c in (p, q))
        out.append((max(0.0, ts[0] - L, -ts[1]), abs(sum(perp) / 2.0), k, (ts[0], ts[1])))
    return sorted(out)


def _band_rect(frame, ts):
    a, u, _L, h = frame
    t0, t1 = ts[0] - BAND_M / 2.0, ts[1] + BAND_M / 2.0
    n = (-u[1], u[0])
    return Polygon([(a[0] + u[0] * t + n[0] * s, a[1] + u[1] * t + n[1] * s)
                    for t, s in ((t0, -h), (t1, -h), (t1, h), (t0, h))])


def facade_band(line, frames: list):
    """The band of the drawn wall whose line a frame line stands in, its end within ``FRAME_LINE_REACH_M`` along the
    line: a rectangle along the wall's axis over the line's extent (``BAND_M / 2`` beyond each end, a frame's jamb)
    and across the wall's thickness; None when the line stands in no drawn wall's line (pure). ``facade_bands`` also
    lets a run of frames reach the wall through each other."""
    for gap, _off, k, ts in _band_candidates(line, frames):
        if gap <= FRAME_LINE_REACH_M:
            return _band_rect(frames[k], ts)
    return None


def facade_bands(lines: list, frames: list) -> list:
    """``facade_band`` of every line, a run of frames chained (pure; 21 Nov 2026): a line within ``FRAME_LINE_REACH_M``
    along of a line already in a wall's band, in that wall's line too, takes the same band (real09 L-1: a window and a
    terrace door with a 0.2 m pier between them, the window 1 m from the drawn wall piece that continues the facade)."""
    cands = [_band_candidates(ln, frames) for ln in lines]
    got: dict = {}
    for i, cs in enumerate(cands):
        for gap, _off, k, ts in cs:
            if gap <= FRAME_LINE_REACH_M:
                got[i] = (k, ts)
                break
    changed = True
    while changed:
        changed = False
        for i, cs in enumerate(cands):
            if i in got:
                continue
            for _gap, _off, k, ts in cs:
                if any(kj == k and ts[0] <= tj[1] + FRAME_LINE_REACH_M and tj[0] <= ts[1] + FRAME_LINE_REACH_M
                       for kj, tj in got.values()):
                    got[i] = (k, ts)
                    changed = True
                    break
    return [_band_rect(frames[got[i][0]], got[i][1]) if i in got else None for i in range(len(lines))]


def material(walls: list, lines: list, snap: Optional[bool] = None) -> list:
    """The pieces of material: the wall rectangles and the joinery bands (a frame in a drawn wall's line takes that
    wall's band, ``facade_bands``, unless ``snap`` is False)."""
    polys = [TP.wall_polygon(w) for w in walls]
    snap = FACADE_LINE_SNAP if snap is None else snap
    bands = facade_bands(lines, _wall_frames(walls)) if snap else [None] * len(lines)
    for ln, band in zip(lines, bands):
        polys.append(band if band is not None else ln.buffer(BAND_M / 2.0, cap_style=3, join_style=2))  # square ends
    return [p for p in polys if p is not None and not p.is_empty]


def _hit(tree, pieces, origin, angle) -> Optional[tuple[float, tuple]]:
    ox, oy = origin
    ray = LineString([origin, (ox + REACH_M * math.cos(angle), oy + REACH_M * math.sin(angle))])
    best = None
    for i in tree.query(ray, predicate="intersects"):
        inter = ray.intersection(pieces[int(i)])
        for g in getattr(inter, "geoms", [inter]):
            for c in getattr(getattr(g, "exterior", g), "coords", []):
                d = math.hypot(c[0] - ox, c[1] - oy)
                if best is None or d < best[0]:
                    best = (d, (c[0], c[1]))
    return best


def _axis_link(p1, p2, anchor, theta: Optional[float]):
    """The link of a gap: straight when it runs along or across the walls; else an L along the walls' two directions
    with its corner on the side away from the room (``anchor``): the facade turns a corner there."""
    if theta is None:
        return LineString([p1, p2])
    dirs = _dirs(theta)
    ang = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
    if any(abs((ang - d + 45.0) % 90.0 - 45.0) <= AXIS_TOL_DEG for d in dirs[1:]):
        return LineString([p1, p2])                         # along or across a wall direction off the plan's (G3 W2)
    t = math.radians(dirs[0])
    c, s = math.cos(t), math.sin(t)
    to = lambda p: (p[0] * c + p[1] * s, -p[0] * s + p[1] * c)          # noqa: E731 - into the walls' frame
    back = lambda q: (q[0] * c - q[1] * s, q[0] * s + q[1] * c)         # noqa: E731
    a, b = to(p1), to(p2)
    dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
    if min(dx, dy) <= math.tan(math.radians(AXIS_TOL_DEG)) * max(dx, dy):
        return LineString([p1, p2])
    corners = [back((a[0], b[1])), back((b[0], a[1]))]
    corner = max(corners, key=lambda q: math.dist(q, anchor))
    return LineString([p1, corner, p2])


def gap_links(pieces: list, anchor, theta: Optional[float] = None) -> list:
    """The links of the gaps the rays from ``anchor`` escape through (the module docstring)."""
    if not pieces:
        return []
    tree = STRtree(pieces)
    if any(pieces[int(i)].contains(Point(anchor)) for i in tree.query(Point(anchor))):
        return []                                          # the label stands in material
    hits = [_hit(tree, pieces, anchor, 2.0 * math.pi * k / RAYS) for k in range(RAYS)]
    if all(h is None for h in hits) or all(h is not None for h in hits):
        return []
    links = []
    k0 = next(k for k in range(RAYS) if hits[k] is not None)
    k = k0
    seen = 0
    while seen < RAYS:
        j = (k + 1) % RAYS
        if hits[k] is not None and hits[j] is None:
            # an escape run starts after k; it ends before the next ray with a hit
            m = j
            steps = 0
            while hits[m] is None and steps < RAYS:
                m = (m + 1) % RAYS
                steps += 1
            p1, p2 = hits[k][1], hits[m][1]
            if math.dist(p1, p2) <= LINK_M:
                links.append(_axis_link(p1, p2, anchor, theta))
        k = j
        seen += 1
    return links


def face_of(pieces: list, anchor) -> Optional[Polygon]:
    """The hole of the material holding ``anchor`` (None when the label is in no hole or the hole is no room).
    Slits narrower than twice ``SLIT_M`` between pieces in line are closed with square joins; when no hole holds the
    anchor, the material is grown with square joins and shrunk with cut corners, which also closes a slit between two
    pieces whose corners are offset (a wall turned off the plan's axes next to a frame, R26-D): only where the first
    closing found no face."""
    u0 = unary_union(pieces)
    u = unary_union([u0, u0.buffer(SLIT_M, join_style=2).buffer(-SLIT_M, join_style=2)])   # slits a ray cannot see
    pt = Point(anchor)
    for closed in (u, None):
        if closed is None:
            closed = unary_union([u, u0.buffer(SLIT_M, join_style=2).buffer(-SLIT_M, join_style=3)])
        for part in getattr(closed, "geoms", [closed]):
            if part.geom_type != "Polygon":
                continue
            for ring in part.interiors:
                hole = Polygon(ring)
                if hole.contains(pt):
                    return hole if hole.area <= MAX_FACE_M2 else None
    return None


def close_rooms(walls: list, strokes: list, anchors: list, snap: Optional[bool] = None) -> tuple[dict, list]:
    """``({anchor index: face}, links)``: the faces of the open rooms the links close and the link lines (the module
    docstring); ``snap`` False: the frames' own bands only (``material``)."""
    from wenart.ingest.generic import openings as O

    theta = plan_dirs(walls)
    lines = joinery_lines(strokes, theta)
    pieces = material(walls, lines, snap=snap)
    faces: dict = {}
    links_all: list = []
    for k, anchor in enumerate(anchors):
        local = list(pieces)
        face = face_of(local, anchor)
        rounds = 0
        while face is None and rounds < ROUNDS:
            links = gap_links(local, anchor, theta)
            if not links:
                break
            local += [ln.buffer(LINK_BAND_M / 2.0, cap_style=2, join_style=2) for ln in links]
            links_all += links
            face = face_of(local, anchor)
            rounds += 1
        if face is not None:
            faces[k] = face
    return faces, links_all


def _straight_pieces(line) -> list:
    """The straight segments of a (simplified) boundary piece."""
    simple = line.simplify(SIMPLIFY_M)
    coords = list(simple.coords)
    return [(coords[i], coords[i + 1]) for i in range(len(coords) - 1)]


def facade_walls(walls: list, faces: list, openings: list = ()) -> list[dict]:
    """``[{"start", "end", "thickness", "near"}]``: the inferred walls on the parts of the faces' boundaries where no
    drawn wall or opening stands (the module docstring); ``near`` = the index of the nearest drawn wall (its
    evidence)."""
    if not walls or not faces:
        return []
    polys = [TP.wall_polygon(w) for w in walls]
    drawn = TP.bridged_union(walls, openings).buffer(ON_WALL_M, join_style=2)
    tree = STRtree(polys)
    out: list[dict] = []
    made = []
    for face in faces:
        touching = [float(walls[int(i)].thickness) for i in tree.query(face.buffer(ON_WALL_M), predicate="intersects")]
        t = statistics.median(touching) if touching else DEFAULT_T_M
        t = min(max(t, 0.1), 0.35)
        free = LineString(face.exterior.coords).difference(drawn)
        for g in getattr(free, "geoms", [free]):
            if g.is_empty or g.length < MIN_PIECE_M:
                continue
            for a, b in _straight_pieces(g):
                L = math.dist(a, b)
                if L < MIN_SEGMENT_M:
                    continue
                ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                nx, ny = -uy, ux
                mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
                if face.contains(Point(mid[0] + nx * 0.02, mid[1] + ny * 0.02)):
                    nx, ny = -nx, -ny                       # the normal pointing out of the room
                off = t / 2.0
                ext = ON_WALL_M + t / 2.0                    # into the neighbouring walls (and over the corners)
                s = (a[0] + nx * off - ux * ext, a[1] + ny * off - uy * ext)
                e = (b[0] + nx * off + ux * ext, b[1] + ny * off + uy * ext)
                seg = LineString([s, e])
                if any(m.distance(seg) < t / 2.0 and m.buffer(t).contains(seg.interpolate(0.5, normalized=True))
                       for m in made):
                    continue                                # the neighbouring room made this wall already
                near = min(range(len(polys)), key=lambda i: polys[i].distance(Point(mid)))
                out.append({"start": (round(s[0], 4), round(s[1], 4)), "end": (round(e[0], 4), round(e[1], 4)),
                            "thickness": round(t, 3), "near": near, "length": round(L, 3)})
                made.append(seg)
    return out


def to_walls(walls: list, rows: list[dict]) -> list:
    """The inferred ``WallItem``s of ``facade_walls`` rows."""
    from wenart.ingest.model import WallItem

    out = []
    for n, r in enumerate(rows, start=1):
        a = walls[r["near"]]
        ev = dict(a.evidence or {})
        ev.update(method="inferred", confidence=0.6, rule="glazed_facade",
                  reason=(f"the room's walls did not close: its facade is drawn as window, door and glass frames and "
                          f"short pieces on other layers; a {r['length']:.2f} m wall inferred where the frames stand"))
        out.append(WallItem(start=r["start"], end=r["end"], thickness=float(r["thickness"]), box=list(a.box),
                            entity=f"inferred:glazed_facade:{n}", evidence=ev, exterior=True, status="unverified",
                            inferred=True))
    return out


FRAME_COVER_M = 0.6             # frames along a facade wall covering this much (and no symbol read) make a window
DOOR_RADIUS_M = (0.75, 1.3)     # ... a door when a swing of this radius on a door / window layer (a casement's
                                # swing is 0.4-0.7 m: real09) ...
SWING_REACH_M = 0.35            # ... is hinged within this of the wall band and of the frames' extent
FRAME_RUN_GAP_M = 0.10          # frames apart by more than this along a wall (a pier) are separate openings
SWING_HINGE_M = 0.15            # ``swing_doors``: a door's hinge within this of a jamb (and of the wall band) ...
SWING_LEAF_M = (0.25, 0.15)     # ... its radius the opening's width less up to the frames, or a little more
SWING_DOOR_RADIUS_M = (0.5, 1.3)  # ... any door leaf's radius (the width test above is the stricter one)


def door_swings(strokes: list, radius=DOOR_RADIUS_M) -> list:
    """``[(hinge, radius)]``: the swing arcs on the door, window and glass layers of a door's radius (``radius``)."""
    from wenart.ingest.generic import layer_names as LN

    return [(tuple(st.arc["center"]), float(st.arc["radius"])) for st in strokes or []
            if getattr(st, "arc", None) and LN.layer_role(getattr(st, "layer", None)) in JOINERY_ROLES
            and radius[0] <= float(st.arc["radius"]) <= radius[1]]


def swing_doors(new_walls: list, strokes: list, read: list) -> list:
    """21 Nov 2026 (the facade-line rule on; real13 L0: a 'K2 90/210' door drawn closed with its swing, in the line of
    the drawn wall, now inside the inferred wall's band, its handle strokes read as a window's lines): a window the
    openings reader read on an inferred facade wall where a door's swing (``door_swings``) is hinged at one of its jambs
    (``SWING_HINGE_M``) with a radius of its width (``SWING_LEAF_M``) is that door: a drawn swing beats strokes that
    look like glass. Returns ``read`` with those windows made doors (in place)."""
    swings = door_swings(strokes, SWING_DOOR_RADIUS_M)      # the opening's own width decides below (a 0.71 m leaf of
    if not swings:                                          # a 90 cm door, real13)
        return read
    for o in read:
        if o.kind != "window":
            continue
        w = min(new_walls, key=lambda x: LineString([tuple(x.start), tuple(x.end)]).distance(Point(o.center)),
                default=None)
        if w is None or LineString([tuple(w.start), tuple(w.end)]).distance(Point(o.center)) > float(w.thickness):
            continue
        (x0, y0), (x1, y1) = tuple(w.start), tuple(w.end)
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-9:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        c = (o.center[0] - x0) * ux + (o.center[1] - y0) * uy
        width = float(o.width)
        lo, hi = c - width / 2.0, c + width / 2.0
        reach = float(w.thickness) / 2.0 + SWING_HINGE_M
        # the door's own swing: hinged at one of the opening's jambs, as wide as the opening (a door beside a window,
        # hinged past a pier, or a casement's small swing, is not this opening's)
        if not any(abs(-(q[0] - x0) * uy + (q[1] - y0) * ux) <= reach
                   and min(abs((q[0] - x0) * ux + (q[1] - y0) * uy - e) for e in (lo, hi)) <= SWING_HINGE_M
                   and width - SWING_LEAF_M[0] <= r <= width + SWING_LEAF_M[1]
                   for q, r in swings):
            continue
        o.kind = "door"
        o.height, o.sill = 2.1, None
        o.assumed = ["height"]
        o.operation, o.operation_source = "swing", "geometry"
        ev = dict(o.evidence or {})
        ev["note"] = ((ev.get("note") + "; ") if ev.get("note") else "") + (
            "a door swing is hinged on the inferred facade wall within this opening: a door, not a window (its lines "
            "are the door's)")
        o.evidence = ev
    return read


def frame_windows(new_walls: list, strokes: list, read: list, walls: list) -> list:
    """Unverified windows on the inferred facade walls where frame lines run along them and the openings reader read no
    door or window symbol there: the frames' extent along the wall (at least ``FRAME_COVER_M``)."""
    from wenart.ingest.generic import openings as O
    from wenart.ingest.model import OpeningItem

    from wenart.ingest.generic import layer_names as LN

    lines = joinery_lines(strokes, plan_dirs(walls))
    swings = [(tuple(st.arc["center"]), float(st.arc["radius"])) for st in strokes or []
              if getattr(st, "arc", None) and LN.layer_role(getattr(st, "layer", None)) in JOINERY_ROLES
              and DOOR_RADIUS_M[0] <= float(st.arc["radius"]) <= DOOR_RADIUS_M[1]]
    out = []
    for n, w in enumerate(new_walls, start=1):
        (x0, y0), (x1, y1) = tuple(w.start), tuple(w.end)
        L = math.hypot(x1 - x0, y1 - y0)
        if L < FRAME_COVER_M:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        band = LineString([(x0, y0), (x1, y1)]).buffer(float(w.thickness) / 2.0 + BAND_M / 2.0, cap_style=2)
        spans = []
        for ln in lines:
            part = ln.intersection(band)
            if part.is_empty or part.length < MIN_LINE_M:
                continue
            for g in getattr(part, "geoms", [part]):
                cs = list(getattr(g, "coords", []))
                if len(cs) < 2:
                    continue
                ts = [(c[0] - x0) * ux + (c[1] - y0) * uy for c in cs]
                if abs(max(ts) - min(ts)) >= 0.8 * g.length:          # along the wall
                    spans.append((max(0.0, min(ts)), min(L, max(ts))))
        if not spans:
            continue
        mine = LineString([(x0, y0), (x1, y1)]).buffer(float(w.thickness))
        if any(mine.contains(Point(o.center)) for o in read):
            continue                                       # the reader read this wall's opening
        # 21 Nov 2026 (the RC18 fix round; real09 L-1: a 1.2 m window and a 0.8 m terrace door with a 0.2 m pier between
        # them became one 2.15 m window once the facade wall lay straight on the drawn line): frames in runs apart by
        # more than ``FRAME_RUN_GAP_M`` (a pier, a wall piece) are separate openings
        runs = []
        for a, b in sorted(spans):
            # (with the facade line only: a straight wall then carries frames that stepped walls kept apart)
            if runs and (not FACADE_LINE_SNAP or a <= runs[-1][1] + FRAME_RUN_GAP_M):
                runs[-1][1] = max(runs[-1][1], b)
            else:
                runs.append([a, b])
        for lo, hi in runs:
            if hi - lo < FRAME_COVER_M:
                continue
            c = ((lo + hi) / 2.0)
            # a swing hinged on the wall within the frames' extent: a door (a balcony door), else a window
            reach = float(w.thickness) / 2.0 + SWING_REACH_M
            door = any(abs(-(q[0] - x0) * uy + (q[1] - y0) * ux) <= reach
                       and lo - SWING_REACH_M <= (q[0] - x0) * ux + (q[1] - y0) * uy <= hi + SWING_REACH_M
                       for q, _r in swings)
            kind = "door" if door else "window"
            ev = dict(w.evidence or {})
            ev.update(rule="glazed_facade", reason=(f"{'door' if door else 'window'} frames drawn along the inferred "
                                                    f"facade wall{' with a door swing hinged on it' if door else ''}, "
                                                    f"no symbol the openings reader knows: an unverified {kind} as "
                                                    f"wide as the frames"))
            out.append(OpeningItem(kind=kind, width=round(hi - lo, 3),
                                   center=(round(x0 + ux * c, 4), round(y0 + uy * c, 4)),
                                   rotation_deg=math.degrees(math.atan2(uy, ux)), box=list(w.box),
                                   entity=f"inferred:glazed_facade_{kind}:{n}", evidence=ev, status="unverified",
                                   type_raw=f"{kind} frames on an inferred facade wall (rule glazed_facade)",
                                   assumed=["height"] if door else ["height", "sill_height"],
                                   operation="swing" if door else None, operation_source="geometry" if door else None))
    return out


RULE = "glazed_facade"
MIN_REGION_M2 = 0.01            # wall-region slivers smaller than this are left out
SLIVER_SHARE = 0.7              # ... and strips thinner than this share of the wall thickness
MITRE = 2


def facade_wall_items(walls: list, faces: list, openings: list, file_rel: str, page_no: Optional[int],
                      units_to_m: Optional[float] = None, rule: str = None, why=None) -> list:
    """The inferred facade walls of the closed faces as ``WallItem``s, cut from a wall region the way the room
    outlines' walls are (``outlines.infer_walls``): each face grown by the thickness of the drawn walls it touches
    (median), less the faces and the drawn walls and openings; ``walls.walls_from_mask`` cuts the region into wall
    rectangles whose faces snap to its edges (no gap at a step, no tilted wall). 19 Nov 2026 (review A4, A4FC-5: the
    walls a room's own outline closed said 'glazed_facade'): ``rule`` (default ``RULE``) and ``why(wall middle, t)`` ->
    ``(note, entity)`` name the step that made them."""
    from wenart import building as B
    from wenart.ingest.generic import walls as W

    if not walls or not faces:
        return []
    polys = [TP.wall_polygon(w) for w in walls]
    tree = STRtree(polys)
    touching = [float(walls[int(i)].thickness) for f in faces
                for i in tree.query(f.buffer(ON_WALL_M), predicate="intersects")]
    t_touch = statistics.median(touching) if touching else DEFAULT_T_M
    t, t_from = t_touch, "the median of the drawn walls the room touches"
    drawn = TP.bridged_union(walls, openings)
    if RG.active("rb3_facade_thickness"):
        # round B3 (RB3-FACADE-T): the walls that continue the facade (on its line, the room on the same side), else
        # the level's outer walls; partitions meeting the facade end-on never pull its thickness down
        t_cont, t_from_c = facade_thickness(walls, polys, faces, drawn)
        if t_cont is not None:
            t, t_from = t_cont, t_from_c
    t = min(max(t, 0.1), 0.35)
    t_touch = min(max(t_touch, 0.1), 0.35)
    rooms = unary_union(faces)
    # 4 Dec 2026 (R1, rule r1_overlay_snap): on a turned drawing GEOS found a non-noded intersection between the grown
    # faces and the drawn walls (swiss-b1479 in millimetres, mirrored, turned 37 degrees): made again snapped to 1 µm
    from wenart import robust as RB
    region = RB.overlay("difference", RB.overlay("difference", rooms.buffer(t, join_style=MITRE), rooms), drawn)
    # a strip thinner than ``SLIVER_SHARE`` of the wall lies along a drawn wall (a door frame standing proud of it
    # put the face's edge inside the room): no wall of its own (real09: twin walls along the bedrooms' walls)
    r = SLIVER_SHARE * t / 2.0
    region = region.buffer(-r, join_style=MITRE).buffer(r, join_style=MITRE)
    parts = [g for g in getattr(region, "geoms", [region]) if g.geom_type == "Polygon" and g.area >= MIN_REGION_M2]
    if not parts:
        return []
    rings = [list(g.exterior.coords)[:-1] for g in parts] + [list(r.coords)[:-1] for g in parts for r in g.interiors]
    edges = [(ring[k], ring[(k + 1) % len(ring)]) for ring in rings for k in range(len(ring))]
    rule = rule or RULE
    prim = W.WallPrim(kind="inferred", entity=rule, stroke_ids=[], method="inferred", confidence=0.6,
                      polygons=rings, faces=edges)
    mask = W.wall_mask(None, [prim], 1.0)
    new, _info = W.walls_from_mask(mask, [], file_rel, page_no, units_to_m=units_to_m)
    out = []
    for w in new:
        if float(w.thickness) < 0.05:
            continue                                        # a sliver along a drawn wall's face
        mid = ((w.start[0] + w.end[0]) / 2.0, (w.start[1] + w.end[1]) / 2.0)
        near = min(range(len(polys)), key=lambda i: polys[i].distance(Point(mid)))
        src = dict(walls[near].evidence or {})
        told = why(mid, t) if why is not None else None
        ev = B.evidence(src.get("file") or file_rel, "inferred", 0.6, page=page_no,
                        entity=told[1] if told and told[1] else src.get("entity"), layer=src.get("layer"), rule=rule)
        ev["note"] = told[0] if told else (
            "the room's walls did not close: its facade is drawn as window and door frames and short "
            "pieces on other layers; the wall is inferred where the frames stand (thickness "
            f"{t:.2f} m, {t_from})")
        if abs(t - t_touch) > 0.005:
            # round B3 (RB3-FACADE-T): the thickness the median of the touching walls would have given (the census)
            ev["thickness_touching_m"] = round(t_touch, 3)
            ev["thickness_from"] = t_from
        w.evidence = ev
        w.entity = f"inferred:{rule}"
        w.status = "unverified"
        w.inferred = True
        w.exterior = True
        out.append(w)
    return out


CONT_ANGLE_SIN = math.sin(math.radians(AXIS_TOL_DEG))   # round B3: a wall continuing a facade runs along it ...
CONT_FACE_M = 0.05              # ... its room-side face on the facade's line within this ...
CONT_REACH_M = 3.0              # ... and starts within this of the facade's free stretch along that line
OUTER_SHARE = 0.5               # a wall with this share of its length on the building's outline is an outer wall
OUTER_MIN_M = 1.0               # ... when it is at least this long


def _weighted_median(pairs: list) -> Optional[float]:
    """The median of ``(value, weight)`` pairs by weight (the smaller middle value on a tie; pure)."""
    pairs = sorted((float(v), float(w)) for v, w in pairs if w > 0)
    if not pairs:
        return None
    half, acc = sum(w for _v, w in pairs) / 2.0, 0.0
    for v, w in pairs:
        acc += w
        if acc >= half - 1e-12:
            return v
    return pairs[-1][0]


def facade_thickness(walls: list, polys: list, faces: list, drawn) -> tuple:
    """Round B3 (RB3-FACADE-T): ``(thickness or None, where from)`` of the inferred facade walls of ``faces``: the
    drawn walls that continue a free stretch of a face's outline (parallel within ``AXIS_TOL_DEG``, their face on the
    room's side on the stretch's line within ``CONT_FACE_M``, their body outside the room, starting within
    ``CONT_REACH_M`` of it along the line), weighted by length; else the level's outer walls (``OUTER_SHARE`` of their
    length on the convex hull of the drawn walls: an open facade leaves the union's own outline running round the
    inner walls), weighted by length; else None. A wall meeting the facade end-on
    (a partition between two rooms of the facade) is neither (pure)."""
    pairs: list = []
    grown = drawn.buffer(ON_WALL_M, join_style=2) if drawn is not None and not drawn.is_empty else None
    for face in faces:
        ring = LineString(face.exterior.coords)
        free = ring.difference(grown) if grown is not None else ring
        for g in getattr(free, "geoms", [free]):
            if g.is_empty or g.length < MIN_PIECE_M:
                continue
            for a, b in _straight_pieces(g):
                L = math.dist(a, b)
                if L < MIN_PIECE_M:
                    continue
                ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                nx, ny = -uy, ux
                mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
                if face.contains(Point(mid[0] + nx * 0.02, mid[1] + ny * 0.02)):
                    nx, ny = -nx, -ny                       # the normal pointing out of the room
                s0 = a[0] * ux + a[1] * uy
                s1 = b[0] * ux + b[1] * uy
                off = a[0] * nx + a[1] * ny
                for w in walls:
                    (x0, y0), (x1, y1) = w.start, w.end
                    wl = math.hypot(x1 - x0, y1 - y0)
                    if wl < 1e-6:
                        continue
                    wx, wy = (x1 - x0) / wl, (y1 - y0) / wl
                    if abs(wx * uy - wy * ux) > CONT_ANGLE_SIN:
                        continue
                    t = float(w.thickness)
                    c_off = ((x0 + x1) / 2.0) * nx + ((y0 + y1) / 2.0) * ny - off
                    if abs(c_off - t / 2.0) > CONT_FACE_M:
                        continue                            # not flush with the facade line, room side inside
                    w0, w1 = sorted((x0 * ux + y0 * uy, x1 * ux + y1 * uy))
                    gap = max(w0 - s1, s0 - w1, 0.0)
                    if gap > CONT_REACH_M:
                        continue
                    pairs.append((t, min(wl, 2.0 * CONT_REACH_M)))
    t = _weighted_median(pairs)
    if t is not None:
        return t, "the drawn walls that continue the facade on its line"
    outer = None
    try:
        hull = unary_union(polys).convex_hull
        if hull.geom_type == "Polygon":
            outer = hull.exterior.buffer(ON_WALL_M)
    except Exception:  # noqa: BLE001 - a degenerate union: no outer-wall evidence
        outer = None
    if outer is not None:
        pairs = []
        for w, pg in zip(walls, polys):
            wl = math.dist(w.start, w.end)
            if wl < OUTER_MIN_M or pg.is_empty:
                continue
            if pg.exterior.intersection(outer).length >= OUTER_SHARE * wl:
                pairs.append((float(w.thickness), wl))
        t = _weighted_median(pairs)
        if t is not None:
            return t, "the level's outer walls"
    return None, ""


MIRROR_SHARE = 0.6              # walls mirrored about the axis overlap this share of themselves: a mirrored plan
# 3 Nov 2026 (the regression set: real01, a nearly symmetric house (83 %), got five mirrored walls and lost 8 of its 9
# rooms): the steps that add or change walls, openings, room seeds or outdoor spaces from the mirror need two mirrored
# halves (real09: 93-100 %); naming a room after its mirror twin keeps ``MIRROR_SHARE``
MIRROR_FIX_SHARE = 0.9
MIRROR_NEAR_M = 0.05
SEED_CLEAR_M = 1.0              # a mirrored seed with a label this close is that label's room (no seed)


def mirror_axis(walls: list, min_share: float = MIRROR_SHARE) -> Optional[tuple[str, float]]:
    """The axis of a plan of two mirrored halves (the flats of an apartment floor): the vertical or horizontal line
    through the middle of the walls' extent about which the walls overlap themselves the most, when they overlap at
    least ``min_share`` (``MIRROR_SHARE``, ``MIRROR_FIX_SHARE`` for the steps that change the model); None
    otherwise."""
    from shapely import affinity

    polys = [TP.wall_polygon(w) for w in walls]
    if len(polys) < 4:
        return None
    u = unary_union(polys)
    if u.area <= 0:
        return None
    x0, y0, x1, y1 = u.bounds
    best = None
    for axis, v in (("x", (x0 + x1) / 2.0), ("y", (y0 + y1) / 2.0)):
        m = affinity.scale(u, xfact=-1.0 if axis == "x" else 1.0, yfact=-1.0 if axis == "y" else 1.0,
                           origin=(v, 0.0) if axis == "x" else (0.0, v))
        share = u.intersection(m.buffer(MIRROR_NEAR_M, join_style=2)).area / u.area
        if share >= min_share and (best is None or share > best[0]):
            best = (share, axis, v)
    return (best[1], best[2]) if best else None


def mirror_seeds(walls: list, labelled: list, open_test, axis="halves") -> list:
    """3 Nov 2026 (real09: the drafter named the rooms of one flat only; the other flat's living room, its facade
    of frames like its twin's, stayed open and out of the model): the mirrors of the labelled rooms' anchors about the
    plan's mirror axis (``mirror_axis``) that stand in an open area (``open_test``) with no label near them; the
    closed faces become rooms the mirror-label rule names after their twins (``twins.mirror_labels``). ``axis``: the
    level's mirror decision (``core._halves``), by default ``mirror.halves_axis`` of ``walls``."""
    if axis == "halves":
        from wenart.ingest.generic import mirror as MR
        axis = MR.halves_axis(walls)[0]
    if axis is None:
        return []
    out = []
    for a in labelled:
        q = (2.0 * axis[1] - a[0], a[1]) if axis[0] == "x" else (a[0], 2.0 * axis[1] - a[1])
        if any(math.dist(q, b) <= SEED_CLEAR_M for b in labelled):
            continue
        if open_test(q):
            out.append(q)
    return out
