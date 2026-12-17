"""The roof of the whole building (docs/milestone10.md §3.2 items 2-3, §1.6a).

What:

- ``planes_for(roof, building)`` derives the roof planes (3D polygons of the outer roof surface, the
  ``roof.planes`` format of the building schema) from the roof type, the eaves outline, the eaves and
  ridge heights, the pitches, the ridge lines and (mansard, gambrel) the closed break line. The pipeline
  leaves ``roof.planes`` empty; the builder records what it used in the scene manifest.
- ``roof_model(roof, building)`` decides what the scene builds: the drawn planes when the building has
  them, else the derived ones, the thickness, the roof terraces (``roof.openings``) and every value no
  drawing gives (``assumed``, with the reason).
- The mesh helpers turn the model into the roof solid (``roof_solid``: covering on top, soffit under it,
  fascia on the edges, terraces cut out), the walls under the roof into knee walls and gable ends
  (``clip_solid_below``: a wall box cut by the roof underside) and the ceilings of the rooms under it into
  sloped faces (``ceiling_faces``).
- ``build_roof`` (bpy) makes the roof object.

Why: Milestone 10 builds the whole building: real02 has a mansard roof (two pitches, about 40 and 13
degrees, eaves 0.50 m above the attic floor and 0.50 m outside the wall, a closed break line on the attic
plan) with roof terraces cut into it; the example building a gable roof with a terrace.

How: every roof plane is ``z = a x + b y + c`` (``plane_from_points``). The roof types derived here are
convex, so the outer roof surface is the lowest plane at every point (``surface_z``) and the region where
one plane is the lowest is convex: clipping a convex piece of the outline by the half-planes ``plane_i <=
plane_j`` gives that plane's face, and the same for the underside (each plane lowered by
``thickness / cos(slope)``) and for the attic ceilings (the underside 1 mm lower, and the flat ceiling of
the level where the section shows one: ``level.ceiling_height``). Rectangular roofs are derived on the
outline's smallest enclosing rectangle (``geom2d.oriented_rectangle``); another outline is simplified to that
rectangle and the simplification is listed as assumed. Plane names follow the downhill direction in the
building frame (+Y = north): ``rp_south`` slopes down to -Y. Pure Python (Blender's Python has no shapely or
numpy needs here), tested on the CPU (tests/test_blender_roof.py).

Conventions of the contract (building.schema.json ``roof``, docs/milestone10.md §1.6b rows 1 and 13): planes,
``eaves_height`` and ``ridge_height`` are the top surface in building z; ``thickness`` is measured square to the
slope; ``overhang`` is used only without a drawn outline; ``knee_wall`` (the top surface at the outer wall face
minus the attic floor; the example: eaves 3.65 + 0.5 m x tan 35 = 4.00 = floor 3.00 + 1.00) is a cross-check
(``knee_wall_check``), and only fills the eaves when no eaves height is given; ``aspect_deg`` is the downhill
direction in degrees counter-clockwise from +X (downhill -Y = 270), not a compass bearing; roof terrace
openings reach over the outer walls to the outline, and their ``parapet_wall_ids`` (else the outer walls under
the opening) end at the parapet height there (``parapet_cuts``). Without any roof evidence the pipeline writes
``roof: null`` and the build makes an assumed flat roof over the top level (``flat_roof``).

The drawn section (``roof.profile``, review #22): when it peaks inside, the ridge runs across the cut through
its peak (``section_profile``; assumed ``ridge_direction``: one section), and a mansard or gambrel takes its tiers
from it (``_profile_tiers``: the drawn slopes, break and ridge heights; a mansard's two uncut sides take the lower
pitch and run up to the ridge, assumed ``mansard_ends``); the plan's break line, pitches and eaves are
cross-checks (warnings), and every derived roof is compared with its section (``profile_check``). Without
ridge line or section the long-axis ridge of a gable or gambrel is assumed (``ridge_direction``).

A hip roof over a drawn outline that steps (27 Oct 2026; a roof plan's eaves loop around a balcony wing, an L, a T):
``hip_parts`` builds it as the roof every eaves edge makes at one pitch, the highest of the hip roofs over the
outline's maximal rectangles (``parts``; each part convex, the roof the highest part at every point: ``top_z``,
``underside_z``); its faces (one per eaves edge, ``merged_faces``) make the covering, the soffit and the ridge and hip
tiles (no tiles in the valleys); every wall under it is cut, stretch by stretch, by the part over it (``wall_cut``'s
``wall_spans``, ``shell.wall_pieces``). Its ceilings stay flat (``convex`` is False; a ceiling that would reach over
its underside is a warning). An assumed outline (the walls + overhang) keeps the enclosing rectangle.

The roof follows its drawn section (26 Oct 2026, ``follow_section``; CLAUDE.md evidence rules: source geometry
outranks a pitch text, a default and an un-drawn ridge direction): when the built roof's ridge (the highest point of its
planes) or, for a reliable profile (``section_reliability``: one-to-one with the plan, one roof surface), its silhouette
(``profile_diffs``) differs from the drawing by more than ``SECTION_TOL``, an un-drawn ridge direction is turned or the
pitch is solved so the ridge meets the drawn height; the eaves and the outline stay. The record is ``section_fit``.
"""
from __future__ import annotations

import math
from typing import Optional, Sequence

from wenart import geometry as G
from wenart.blender import geom2d

Plane = tuple[float, float, float]           # z = a x + b y + c

ROOF_TYPES = ("flat", "gable", "hip", "mansard", "gambrel", "shed", "vault", "other")
DEFAULTS = {
    "pitch_deg": 30.0,           # no pitch and no ridge height drawn
    "shed_pitch_deg": 10.0,
    "overhang": 0.50,            # only used when the outline is not drawn, or for the knee-wall eaves
    "thickness": 0.25,           # the roof is one line in most sections
    "knee_wall": 1.00,           # an attic without eaves height and knee wall
    "parapet": 1.00,             # a roof terrace without a drawn parapet
    "terrace_parapet_min": 0.30,  # a pitched roof's terrace wall stops at the eaves line when that is this high or more
    "flat_thickness": 0.30,      # a flat roof slab
    "flat_cut_parapet": 0.30,    # Milestone 12: the parapet of a flat_cut roof (a single drawn ground floor)
    "parapet_thickness": 0.20,
}
EAVES_JOG_MAX_M = 0.60           # 26 Oct 2026: facade jogs shallower than this run under one straight eaves line
EAVES_MIN_COVER_M = 0.15         # ... and every wall face keeps at least this much roof over it
# 26 Oct 2026 (Argus on real06; CLAUDE.md evidence rules: a drawn section is source geometry and outranks a pitch text
# or a default): the built roof follows the drawn section's heights within SECTION_TOL (``follow_section``).
SECTION_TOL = 0.25               # m: the built ridge / the section's points may differ this much from the drawing
SECTION_LIST_TOL = 0.05          # m: a smaller difference is not listed (a warning above it, within SECTION_TOL too)
SECTION_SPAN_TOL = 0.30          # m: a profile whose ends lie further from the outline is not compared point by point
SECTION_PITCH_DEG = (5.0, 60.0)  # the pitch that meets the drawn heights must lie in this range, else the roof is kept
SILHOUETTE_STEP = 0.05           # m: the roof's silhouette across the outline (what a section draws) is sampled so
CEILING_GAP = 0.001              # attic ceilings stay this far under the roof underside (no coplanar faces)
CONVEX_TOL = 0.01                # drawn planes: a plane more than this above another at its own corners -> not convex
SAME_TOL = 0.02                  # equivalent planes: corners within 2 cm
MIN_PIECE_AREA = geom2d.MIN_PIECE_AREA


# --------------------------------------------------------------------------
# Planes
# --------------------------------------------------------------------------

def plane_from_points(points: Sequence[Sequence[float]]) -> Optional[Plane]:
    """``(a, b, c)`` of ``z = a x + b y + c`` through a planar 3D polygon (Newell normal); None for a vertical
    or degenerate one."""
    pts = [(float(p[0]), float(p[1]), float(p[2])) for p in points]
    if len(pts) < 3:
        return None
    nx, ny, nz = geom2d.face_normal(pts, list(range(len(pts))))
    if abs(nz) < 1e-9:
        return None
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    cz = sum(p[2] for p in pts) / len(pts)
    a, b = -nx / nz, -ny / nz
    return (a, b, cz - a * cx - b * cy)


plane_z = geom2d.plane_z
surface_z = geom2d.surface_z
plane_regions = geom2d.plane_regions


def slope_aspect(plane: Plane) -> tuple[float, Optional[float]]:
    """``(slope_deg, aspect_deg)``: the slope and the downhill direction, degrees counter-clockwise from +X
    (downhill -Y = 270; None for a flat plane)."""
    a, b = plane[0], plane[1]
    g = math.hypot(a, b)
    slope = math.degrees(math.atan(g))
    if g < 1e-9:
        return round(slope, 4), None
    return round(slope, 4), round(math.degrees(math.atan2(-b, -a)) % 360.0, 4)


def lowered(plane: Plane, thickness: float) -> Plane:
    """The plane ``thickness`` metres (measured square to it) below: ``c - t / cos(slope)``."""
    a, b, c = plane
    return (a, b, c - float(thickness) * math.sqrt(1.0 + a * a + b * b))


def _ramp(base: Sequence[float], inward: Sequence[float], z0: float, tan_pitch: float) -> Plane:
    """The plane that is ``z0`` on the line through ``base`` square to ``inward`` and rises along ``inward``
    by ``tan_pitch`` per metre."""
    ix, iy = float(inward[0]), float(inward[1])
    a, b = tan_pitch * ix, tan_pitch * iy
    return (a, b, z0 - a * float(base[0]) - b * float(base[1]))


def side_name(aspect: Optional[float]) -> str:
    """The plane name's word for a downhill direction (counter-clockwise from +X) in the building frame,
    +Y read as north: ``south`` = down to -Y (270), ``east`` = +X (0)."""
    if aspect is None:
        return "flat"
    return ("east", "north", "west", "south")[int(((aspect + 45.0) % 360.0) // 90.0)]


def _region_polygons(planes: Sequence[Plane], outline: Sequence[Sequence[float]]) -> list[list]:
    """Per plane its face polygon on the outline (the outline clipped by its half-planes; a concave outline
    clipped the Sutherland-Hodgman way keeps its area)."""
    out = []
    for i, pi in enumerate(planes):
        poly = geom2d.ccw(outline)
        for j, pj in enumerate(planes):
            if j == i or not poly:
                continue
            poly = geom2d.clip_half_plane(poly, pi[0] - pj[0], pi[1] - pj[1], pi[2] - pj[2] - (1e-9 if j < i else 0.0))
        # clipping through a corner can repeat it: drop repeated points (closing one included)
        poly = [p for k, p in enumerate(poly) if G.distance(p, poly[k - 1]) > 1e-6] if len(poly) > 1 else poly
        poly = geom2d._drop_collinear(poly, 1e-7) if len(poly) > 3 else poly
        out.append(poly if len(poly) >= 3 and G.polygon_area(poly) > MIN_PIECE_AREA else [])
    return out


def planes_from_equations(planes: Sequence[Plane], outline: Sequence[Sequence[float]], names: Sequence[str],
                          source: str = "derived") -> list[dict]:
    """``roof.planes`` entries of plane equations on an outline (planes with no face there are left out)."""
    out = []
    used: dict[str, int] = {}
    for plane, poly, name in zip(planes, _region_polygons(planes, outline), names):
        if not poly:
            continue
        slope, aspect = slope_aspect(plane)
        pid = name
        if pid in used:
            used[pid] += 1
            pid = f"{name}_{used[name]}"
        else:
            used[pid] = 1
        out.append({"id": pid, "points": [[round(x, 4), round(y, 4), round(plane_z(plane, x, y), 4)] for x, y in poly],
                    "slope_deg": round(slope, 3), "aspect_deg": None if aspect is None else round(aspect, 3),
                    "source": source})
    return out


def equivalent_planes(a: Sequence[dict], b: Sequence[dict], tol: float = SAME_TOL) -> tuple[bool, str]:
    """``(same, why not)``: two plane lists describe the same roof surface: one-to-one, the same slope
    (0.5 degree) and downhill direction (1 degree) and every corner of each polygon within ``tol`` of a corner
    of the other (vertex order and start do not matter)."""
    if len(a) != len(b):
        return False, f"{len(a)} planes vs {len(b)}"
    free = list(b)

    def near(p, q):
        return math.dist([float(v) for v in p[:3]], [float(v) for v in q[:3]]) <= tol

    for pa in a:
        sa, aa = slope_aspect(plane_from_points(pa["points"]) or (0.0, 0.0, 0.0))
        hit = None
        for pb in free:
            sb, ab = slope_aspect(plane_from_points(pb["points"]) or (0.0, 0.0, 0.0))
            if abs(sa - sb) > 0.5 or (aa is None) != (ab is None):
                continue
            if aa is not None and abs((aa - ab + 180.0) % 360.0 - 180.0) > 1.0:
                continue
            pts_a, pts_b = pa["points"], pb["points"]
            if all(any(near(p, q) for q in pts_b) for p in pts_a) and all(any(near(q, p) for p in pts_a) for q in pts_b):
                hit = pb
                break
        if hit is None:
            return False, f"no plane like {pa.get('id')} (slope {sa}, aspect {aa})"
        free.remove(hit)
    return True, ""


# --------------------------------------------------------------------------
# Deriving the planes (planes_for)
# --------------------------------------------------------------------------

def _value(entry) -> Optional[float]:
    if isinstance(entry, dict):
        v = entry.get("value")
        return None if v is None else float(v)
    if isinstance(entry, (int, float)) and not isinstance(entry, bool):
        return float(entry)
    return None


def _is_assumed(entry) -> bool:
    return isinstance(entry, dict) and entry.get("method") == "assumed"


def over_level(roof: dict, building: dict) -> Optional[dict]:
    """The level the roof covers: ``over_level_id``, else the highest level."""
    levels = building.get("levels") or []
    lid = roof.get("over_level_id")
    found = next((lv for lv in levels if lv["id"] == lid), None) if lid else None
    if found is None and levels:
        found = max(levels, key=lambda lv: float(lv.get("elevation") or 0.0))
    return found


def section_profile(roof: dict, rect: dict) -> Optional[dict]:
    """The drawn section of the roof (``roof.profile``, §1.6b row 13: ``cut_axis`` and the top surface as ``[s,
    z]`` points, ``s`` the building coordinate along the cut) read for its ridge and tiers (pure), or None
    when it gives no single ridge: fewer than 3 points, a cut not along an axis of the outline rectangle, the
    highest point at an end, or a flat top. Returns ``{"cut": unit vector of the cut, "ridge_dir": the
    ridge direction (across the cut), "eaves": [(s, z) of both ends], "peak": (s, z), "sides": [[(s, z), ...]
    from each eaves point to the peak], "cut_at"}``."""
    prof = roof.get("profile") if isinstance(roof.get("profile"), dict) else None
    if not prof or prof.get("cut_axis") not in ("x", "y"):
        return None
    pts = sorted((float(p[0]), float(p[1])) for p in prof.get("points") or []
                 if isinstance(p, (list, tuple)) and len(p) >= 2)
    if len(pts) < 3:
        return None
    cut = (1.0, 0.0) if prof["cut_axis"] == "x" else (0.0, 1.0)
    if max(abs(rect["u"][0] * cut[0] + rect["u"][1] * cut[1]), abs(rect["v"][0] * cut[0] + rect["v"][1] * cut[1])) < 0.999:
        return None
    k = max(range(len(pts)), key=lambda i: pts[i][1])
    if k in (0, len(pts) - 1) or any(abs(p[1] - pts[k][1]) < 1e-3 for i, p in enumerate(pts) if i != k):
        return None
    return {"cut": cut, "ridge_dir": (-cut[1], cut[0]), "eaves": [pts[0], pts[-1]], "peak": pts[k],
            "sides": [pts[:k + 1], pts[k:][::-1]], "cut_at": prof.get("cut_at")}


def _ridge_axis(rect: dict, roof: dict) -> tuple[tuple[float, float], tuple[float, float], float, float,
                                                  Optional[float], str]:
    """``(r, across, half_along, half_across, ridge_half_length, source)`` of a rectangle: the ridge
    direction from the longest drawn ridge line (snapped to the nearer rectangle axis), else across the cut of
    the drawn section when it peaks inside (``section_profile``: source ``profile``), else the long axis."""
    u, v = rect["u"], rect["v"]
    a, b = rect["half"]
    lines = [ln for ln in roof.get("ridge_lines") or [] if isinstance(ln, (list, tuple)) and len(ln) == 2]
    if lines:
        p, q = max(lines, key=lambda ln: G.distance(ln[0], ln[1]))
        length = G.distance(p, q)
        if length > 1e-6:
            d = ((q[0] - p[0]) / length, (q[1] - p[1]) / length)
            if abs(d[0] * u[0] + d[1] * u[1]) >= abs(d[0] * v[0] + d[1] * v[1]):
                return u, v, a, b, length / 2.0, "ridge_lines"
            return v, (-v[1], v[0]), b, a, length / 2.0, "ridge_lines"
        return u, v, a, b, 0.0, "ridge_lines"
    prof = section_profile(roof, rect)
    if prof is not None:
        d = prof["ridge_dir"]
        if abs(d[0] * u[0] + d[1] * u[1]) >= abs(d[0] * v[0] + d[1] * v[1]):
            return u, v, a, b, None, "profile"
        return v, (-v[1], v[0]), b, a, None, "profile"
    return u, v, a, b, None, "long axis"


def _profile_tiers(prof: dict, outline: Sequence[Sequence[float]], rtype: str, eaves: Optional[float],
                   break_line: Optional[Sequence[Sequence[float]]] = None) -> tuple[list[Plane], list[str], dict]:
    """The mansard or gambrel tiers of a drawn section (``section_profile``; pure): on both sides of the cut the
    lower plane from the eaves point to the break point and the upper plane from the break point to the peak,
    their slopes as drawn; the upper planes meet in the ridge across the cut at the peak. A mansard also gets
    planes on the two sides the section does not cut (``eaves`` at the outline edges; assumed). Milestone 11
    (docs/milestone11.md §1.1 E7): with the plan's closed ``break_line`` the lower plane there rises from the
    eaves to the break line, at the section's break height (the mean of its two breaks), and an upper plane rises
    from the break line at the section's upper pitch, steeper when that cannot reach the section's ridge height
    (the hip then meets the ridge, so the roof still matches its section); without a break line the M10 rule:
    the mean drawn lower slope up to the ridge. Returns ``(planes, tier names, info)`` with ``info`` =
    ``{"breaks": [(s, z) per side], "lower_deg", "upper_deg", "notes", "ends"}`` (``ends``: how the uncut sides
    were made, None for a gambrel)."""
    cut, ridge_dir = prof["cut"], prof["ridge_dir"]
    s_p, z_p = prof["peak"]
    planes, names, notes, breaks, lower_deg, upper_deg = [], [], [], [], [], []
    for side, pts in zip((1.0, -1.0), prof["sides"]):
        (s_e, z_e), (s_b, z_b) = pts[0], pts[1] if len(pts) > 2 else pts[-1]
        if len(pts) > 3:
            notes.append(f"the section has {len(pts) - 2} slope breaks on one side: the lower slope to the first, the "
                         f"upper slope from the last")
        inward = (cut[0] * side, cut[1] * side)
        base = (cut[0] * s_e, cut[1] * s_e)
        tan_low = (z_b - z_e) / abs(s_b - s_e) if abs(s_b - s_e) > 1e-6 else 0.0
        planes.append(_ramp(base, inward, z_e, tan_low))
        names.append("lower")
        lower_deg.append(math.degrees(math.atan(tan_low)))
        if len(pts) > 2:
            s_u, z_u = pts[-2]
            tan_up = (z_p - z_u) / abs(s_p - s_u) if abs(s_p - s_u) > 1e-6 else 0.0
            planes.append(_ramp((cut[0] * s_u, cut[1] * s_u), inward, z_u, tan_up))
            names.append("upper")
            upper_deg.append(math.degrees(math.atan(tan_up)))
        breaks.append((s_b, z_b))
    ends = None
    if rtype == "mansard":
        t_side = math.tan(math.radians(sum(lower_deg) / len(lower_deg)))
        z0 = eaves if eaves is not None else sum(e[1] for e in prof["eaves"]) / 2.0
        proj = [x * ridge_dir[0] + y * ridge_dir[1] for x, y in outline]
        brk = geom2d.ccw(break_line or [])
        bproj = [x * ridge_dir[0] + y * ridge_dir[1] for x, y in brk]
        inside = len(brk) >= 3 and min(proj) + 1e-3 < min(bproj) < max(bproj) < max(proj) - 1e-3
        if inside:
            # E7: the plan's break line on the uncut sides (a four-sided mansard as the attic plan draws it).
            z_b = sum(b[1] for b in breaks) / len(breaks)
            half = (max(bproj) - min(bproj)) / 2.0
            tan_up = math.tan(math.radians(sum(upper_deg) / len(upper_deg))) if upper_deg else 0.0
            tan_end = max(tan_up, (z_p - z_b) / half) if half > 1e-6 else tan_up
            lows = []
            for side, w, wb in ((1.0, min(proj), min(bproj)), (-1.0, max(proj), max(bproj))):
                inward = (ridge_dir[0] * side, ridge_dir[1] * side)
                tan_low = (z_b - z0) / abs(wb - w)
                planes.append(_ramp((ridge_dir[0] * w, ridge_dir[1] * w), inward, z0, tan_low))
                names.append("lower")
                planes.append(_ramp((ridge_dir[0] * wb, ridge_dir[1] * wb), inward, z_b, tan_end))
                names.append("upper")
                lows.append(math.degrees(math.atan(tan_low)))
            ends = {"source": "break_line", "lower_deg": [round(d, 2) for d in lows],
                    "upper_deg": round(math.degrees(math.atan(tan_end)), 2), "break_z": round(z_b, 4),
                    "steepened": tan_end > tan_up + 1e-9}
        else:
            for side, w in ((1.0, min(proj)), (-1.0, max(proj))):
                planes.append(_ramp((ridge_dir[0] * w, ridge_dir[1] * w), (ridge_dir[0] * side, ridge_dir[1] * side),
                                    z0, t_side))
                names.append("lower")
            ends = {"source": "section lower pitch", "lower_deg": [round(math.degrees(math.atan(t_side)), 2)] * 2,
                    "upper_deg": None, "break_z": None, "steepened": False}
    return planes, names, {"breaks": breaks, "lower_deg": lower_deg, "upper_deg": upper_deg, "notes": notes,
                           "ends": ends}


def profile_points(prof: dict) -> list[tuple[float, float]]:
    """The ``[(s, z)]`` points of a ``section_profile`` from one eaves end to the other."""
    return list(prof["sides"][0]) + list(prof["sides"][1][::-1][1:])


def roof_silhouette(planes: Sequence[Plane], outline: Sequence[Sequence[float]], cut: Sequence[float],
                    ridge_dir: Sequence[float], s: float, step: float = SILHOUETTE_STEP,
                    parts: Optional[Sequence[dict]] = None) -> Optional[float]:
    """The highest point of the roof surface over the outline on the line across the cut at ``s`` (pure): what a
    section's roof line draws (the cut and the roof seen beyond it; the middle line for a symmetric roof). ``s``
    within ``SECTION_SPAN_TOL`` outside the outline is read at its edge (a longer drawn overhang); None further out.
    ``parts``: a stepped hip roof's parts (``hip_parts``; the surface is the highest part, ``parts_z``)."""
    along = [x * cut[0] + y * cut[1] for x, y in outline]
    proj = [x * ridge_dir[0] + y * ridge_dir[1] for x, y in outline]
    lo, hi = min(along), max(along)
    if s < lo - SECTION_SPAN_TOL or s > hi + SECTION_SPAN_TOL:
        return None
    s = min(max(s, lo), hi)
    t0, t1 = min(proj), max(proj)
    n = max(1, int(math.ceil((t1 - t0) / step)))
    best = None
    for k in range(n + 1):
        t = t0 + (t1 - t0) * k / n
        x, y = cut[0] * s + ridge_dir[0] * t, cut[1] * s + ridge_dir[1] * t
        if G.point_in_polygon((x, y), outline):
            z = (parts_z(parts, x, y) if parts else None)
            z = surface_z(planes, x, y) if z is None else z
            best = z if best is None or z > best else best
    return best


def profile_diffs(planes: Sequence[Plane], prof: dict, outline: Sequence[Sequence[float]],
                  parts: Optional[Sequence[dict]] = None) -> list[tuple[float, float, float]]:
    """``[(s, built z, drawn z)]`` of every profile point of a drawn section (pure): the roof's silhouette across the
    outline at the point's ``s`` (``roof_silhouette``) against the drawn height; points with no roof under them are
    left out (``section_reliability`` names them)."""
    out = []
    for s, z in profile_points(prof):
        got = roof_silhouette(planes, outline, prof["cut"], prof["ridge_dir"], s, parts=parts)
        if got is not None:
            out.append((s, got, z))
    return out


def profile_check(planes: Sequence[Plane], prof: dict, outline: Sequence[Sequence[float]],
                  tol: float = SECTION_LIST_TOL, parts: Optional[Sequence[dict]] = None) -> list[str]:
    """Where the roof surface of ``planes`` differs from the drawn section by more than ``tol`` (pure;
    ``profile_diffs``). Returns warnings (empty when the roof matches its section)."""
    return [f"roof vs the drawn section at s {s:.2f} m: {got:.3f} m built, {z:.3f} m drawn ({(got - z) * 100:+.0f} cm)"
            for s, got, z in profile_diffs(planes, prof, outline, parts) if abs(got - z) > tol]


def section_reliability(prof: dict, outline: Sequence[Sequence[float]],
                        axis: Optional[str] = None) -> tuple[bool, list[str]]:
    """Whether a drawn section's profile (``section_profile``) can be compared with the roof point by point (pure;
    26 Oct 2026, real06): its two eaves ends lie within ``SECTION_SPAN_TOL`` of the roof outline's ends along the cut
    (else the section and the plan do not run one-to-one: a porch, a wider cut), and it is one roof surface: from each
    eaves end up to its highest point it never drops more than ``SECTION_TOL`` (else other lines are drawn with the
    roof: trusses, trims, a dormer or a chimney). Returns ``(ok, reasons)``. An unreliable profile still gives its eaves
    and ridge heights (the highest roof line); only its shape is not followed."""
    pts = profile_points(prof)
    cut = prof["cut"]
    along = [x * cut[0] + y * cut[1] for x, y in outline]
    lo, hi = min(along), max(along)
    reasons = []
    off = max(abs(pts[0][0] - lo), abs(pts[-1][0] - hi))
    if off > SECTION_SPAN_TOL:
        reasons.append(f"its ends at s {pts[0][0]:.2f} / {pts[-1][0]:.2f} m and the roof outline's at {lo:.2f} / "
                       f"{hi:.2f} m along {axis or 'the cut'} are up to {off:.2f} m apart (over {SECTION_SPAN_TOL:.2f} "
                       f"m: the section does not run one-to-one with the plan)")
    dip, at = 0.0, None
    for side in prof["sides"]:                       # each from its eaves point up to the peak
        top = None
        for s, z in side:
            if top is not None and top - z > dip:
                dip, at = top - z, s
            top = z if top is None else max(top, z)
    if dip > SECTION_TOL:
        reasons.append(f"its roof line drops {dip:.2f} m at s {at:.2f} m on the way up to its highest point (trusses, "
                       f"trims or another roof drawn with it: not one roof surface)")
    return not reasons, reasons


def _rect_planes(centre, r, across, half_along: float, half_across: float, z0: float, tan_side: float,
                 ends: str, ridge_half: Optional[float], base: str) -> tuple[list[Plane], list[str], list[str]]:
    """Planes over a rectangle (``centre``, ridge direction ``r``, ``across`` = ``r`` turned 90 degrees):
    two sides rising from the long edges at ``tan_side`` to the ridge, and ``ends``: ``gable`` (none: the
    gable walls close the ends) or ``hip`` (rising from the short edges; with ``ridge_half`` the drawn ridge
    half-length sets their pitch, else the side pitch). Returns ``(planes, names, notes)``."""
    cx, cy = centre
    planes, names, notes = [], [], []
    for sgn in (1.0, -1.0):
        edge = (cx + across[0] * half_across * sgn, cy + across[1] * half_across * sgn)
        planes.append(_ramp(edge, (-across[0] * sgn, -across[1] * sgn), z0, tan_side))
        names.append(base)
    if ends == "hip":
        rise = half_across * tan_side
        if ridge_half is not None and ridge_half < half_along - 1e-3:
            inset = half_along - max(0.0, ridge_half)
            tan_end = rise / inset
            notes.append(f"hip ends from the drawn ridge length {2 * ridge_half:.2f} m "
                         f"({math.degrees(math.atan(tan_end)):.1f} degrees)")
        elif ridge_half is not None:
            tan_end = None
            notes.append("the drawn ridge runs the full length: gable ends")
        else:
            tan_end = tan_side
        if tan_end is not None:
            for sgn in (1.0, -1.0):
                edge = (cx + r[0] * half_along * sgn, cy + r[1] * half_along * sgn)
                planes.append(_ramp(edge, (-r[0] * sgn, -r[1] * sgn), z0, tan_end))
                names.append(base)
    return planes, names, notes


def _named(planes: Sequence[Plane], names: Sequence[str]) -> list[str]:
    return [f"rp_{side_name(slope_aspect(p)[1])}" + (f"_{n}" if n else "") for p, n in zip(planes, names)]


def _turned(axis: tuple) -> tuple:
    """A ``_ridge_axis`` result with the ridge turned 90 degrees (the other axis of the rectangle)."""
    r, across, half_along, half_across, ridge_half, source = axis
    return across, (-across[1], across[0]), half_across, half_along, None, source


# --------------------------------------------------------------------------
# Hip roofs over a stepped outline (27 Oct 2026)
# --------------------------------------------------------------------------
# 27 Oct 2026 (real06; user: "In the plan roof is covering this balcony also"): the roof plan draws the hip roof over
# the first-floor balcony too, a 3.8 m wide wing 2.0 m out of the main roof with its own hip end and the valleys where
# it meets the main roof. A hip roof over a drawn outline that is no rectangle (an L, a T, a wing over a balcony) is
# the roof every eaves edge of that outline makes at one pitch: every eaves edge at the eaves height, every slope at
# the pitch, valleys at the inner corners (the straight skeleton the drawn hip and valley lines draw). For an outline
# whose edges all run along two square axes that roof is the highest of the hip roofs over the outline's maximal
# rectangles (a point's height is set by the largest square around it that fits in the outline): ``hip_parts``. Each
# part is a convex hip roof (the lowest of its four planes), so the roof is the highest part at every point
# (``parts_z``), and the covering is cut into the cells where one part is the highest (``part_pieces``). The
# enclosing rectangle of before stays for an outline at other angles and for the walls' own outline (assumed).
HIP_PARTS = {
    "axis_tol_deg": 0.5,          # every outline edge within this of one of the two axes (drafting: 9 mm per metre)
    "snap_m": 0.01,               # outline coordinates a centimetre apart along an axis are one line (drafting
                                  # noise, far under any facade jog)
    "max_parts": 12,              # more maximal rectangles than a stepped house has (a courtyard, many piers): the
                                  # enclosing rectangle (listed)
    "contain_tol_m": 1e-6,        # numerical: a point this close to a part's rectangle is in it
}


def orthogonal_outline(outline: Sequence[Sequence[float]], u: Sequence[float],
                       tol_deg: float = HIP_PARTS["axis_tol_deg"]) -> bool:
    """True when every edge of ``outline`` runs along ``u`` or square to it (within ``tol_deg``; pure)."""
    pts = geom2d.clean_polygon(outline)
    if len(pts) < 4:
        return False
    for i in range(len(pts)):
        p, q = pts[i], pts[(i + 1) % len(pts)]
        length = G.distance(p, q)
        if length < 1e-9:
            continue
        cosu = abs(((q[0] - p[0]) * u[0] + (q[1] - p[1]) * u[1]) / length)
        if min(cosu, math.sqrt(max(0.0, 1.0 - cosu * cosu))) > math.sin(math.radians(tol_deg)):
            return False
    return True


def _grid(values: Sequence[float], snap: float) -> list[float]:
    """The distinct coordinates of ``values``: values within ``snap`` are one (their mean)."""
    out: list[list[float]] = []
    for v in sorted(values):
        if out and v - out[-1][-1] <= snap:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(g) / len(g) for g in out]


def maximal_rectangles(outline: Sequence[Sequence[float]], u: Sequence[float],
                       snap: float = HIP_PARTS["snap_m"]) -> list[tuple[float, float, float, float]]:
    """The maximal rectangles inside an outline whose edges run along ``u`` and ``v`` (``u`` turned 90 degrees
    counter-clockwise; pure): ``[(s0, s1, t0, t1)]`` in the frame ``s = p . u``, ``t = p . v``, largest first. The grid
    of the outline's coordinates (``snap``) splits it into cells; a rectangle of cells that are all inside and that
    no row or column of inside cells extends is maximal."""
    v = (-u[1], u[0])
    pts = geom2d.clean_polygon(outline)
    st = [(x * u[0] + y * u[1], x * v[0] + y * v[1]) for x, y in pts]
    xs, ys = _grid([p[0] for p in st], snap), _grid([p[1] for p in st], snap)
    nx, ny = len(xs) - 1, len(ys) - 1
    if nx < 1 or ny < 1:
        return []
    inside = [[G.point_in_polygon(((xs[i] + xs[i + 1]) / 2.0, (ys[j] + ys[j + 1]) / 2.0), st) for j in range(ny)]
              for i in range(nx)]
    # prefix sums: the inside cells of any block of cells in O(1)
    acc = [[0] * (ny + 1) for _ in range(nx + 1)]
    for i in range(nx):
        for j in range(ny):
            acc[i + 1][j + 1] = acc[i][j + 1] + acc[i + 1][j] - acc[i][j] + (1 if inside[i][j] else 0)

    def full(i0, i1, j0, j1) -> bool:              # cells i0..i1-1 x j0..j1-1 all inside
        if i0 < 0 or j0 < 0 or i1 > nx or j1 > ny or i0 >= i1 or j0 >= j1:
            return False
        return acc[i1][j1] - acc[i0][j1] - acc[i1][j0] + acc[i0][j0] == (i1 - i0) * (j1 - j0)

    out = []
    for i0 in range(nx):
        for i1 in range(i0 + 1, nx + 1):
            for j0 in range(ny):
                for j1 in range(j0 + 1, ny + 1):
                    if not full(i0, i1, j0, j1):
                        break
                    if full(i0 - 1, i1, j0, j1) or full(i0, i1 + 1, j0, j1) or full(i0, i1, j0 - 1, j1) \
                            or full(i0, i1, j0, j1 + 1):
                        continue
                    out.append((xs[i0], xs[i1], ys[j0], ys[j1]))
    return sorted(out, key=lambda r: -(r[1] - r[0]) * (r[3] - r[2]))


def hip_parts(outline: Sequence[Sequence[float]], u: Sequence[float], eaves: float,
              tan_pitch: float) -> Optional[list[dict]]:
    """The parts of a hip roof over a stepped outline (pure; section comment above): one convex hip roof per maximal
    rectangle (``maximal_rectangles``), its eaves at ``eaves`` on all four sides, every slope at ``tan_pitch``, the
    ridge along its longer side. ``[{"rect": its corners counter-clockwise, "frame": (s0, s1, t0, t1), "u",
    "equations": its four planes}]``, largest first; None when the outline is no stepped outline along ``u`` or has
    more than ``HIP_PARTS["max_parts"]`` maximal rectangles."""
    if not orthogonal_outline(outline, u):
        return None
    rects = maximal_rectangles(outline, u)
    if not rects or len(rects) > HIP_PARTS["max_parts"]:
        return None
    v = (-u[1], u[0])
    out = []
    for s0, s1, t0, t1 in rects:
        sc, tc = (s0 + s1) / 2.0, (t0 + t1) / 2.0
        centre = (u[0] * sc + v[0] * tc, u[1] * sc + v[1] * tc)
        hs, ht = (s1 - s0) / 2.0, (t1 - t0) / 2.0
        if hs >= ht:
            r, across, half_along, half_across = u, v, hs, ht
        else:
            r, across, half_along, half_across = v, (-v[1], v[0]), ht, hs
        eqs, _names, _notes = _rect_planes(centre, r, across, half_along, half_across, eaves, tan_pitch, "hip",
                                           None, "")
        corners = [(u[0] * s + v[0] * t, u[1] * s + v[1] * t) for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
        out.append({"rect": geom2d.ccw(corners), "frame": (s0, s1, t0, t1), "u": (float(u[0]), float(u[1])),
                    "equations": eqs})
    return out


# --------------------------------------------------------------------------
# Multi-part pitched roofs (30 Nov 2026, round 5c-A, A3 a, lessons UL561, UL572)
# --------------------------------------------------------------------------
# On an L, a T or a multi-part outline the builder made one gable over the outline's enclosing rectangle and cut it to
# the outline: its ridge stood over the rectangle's middle, far over the wings (the case table's L with a 6.40 mark
# built 8.65). A gable roof over such an outline is now one roof per part: every maximal rectangle of the outline (the
# parts the outline is made of, as ``hip_parts`` takes them; their union is the outline) is a pitched roof with its
# eaves at the roof's eaves, its slopes at the roof's pitch and its ridge along its own long axis (a drawn ridge line
# lying in the part decides), so its ridge rises over its own half width. An end of a part is a gable where the
# outline's edge there is the part's own end (the outline turns at both of its corners: a gable wall stands under it);
# where the outline runs on past a corner (the end meets the eaves of another part) or the end lies inside the
# outline, the end is hipped down to the eaves, so no gable rises over a neighbour's eaves. The roof is the highest
# part over every point (``parts_z``): the valleys where a wing meets the main part, the main roof over a narrower
# wing's end. (Separate roofs split by drawn gutter or valley lines, each at its own height, wait for the reading to
# write those lines; round 5c-A.)
# Round 5c-A review (D4, D3, m7; lesson UL581; the reviewer's probes: a 2.5 x 1.2 m corner notch of an 11 x 9 m roof made
# crossing gables, a 4 x 2 m entrance recess hipped the drawn west gable down from 7.45 to 5.95 m): only real wings
# split the roof: every part other than the largest stands out past it by a wing's depth (``MULTI_PARTS``: 2.5 m, or a
# quarter of the largest part's width when that is more) and is at least ``min_width_m`` wide; an outline with a
# shallower step anywhere (a notch, a recess, a bay) keeps the one roof and its drawn gable ends. Slits narrower than
# ``slit_m`` (a courtyard drawn as one loop) are closed before the outline is cut into its parts. A drawn ridge line
# votes for the one part it lies in most (never for a part it only crosses), and a drawn ridge line that reaches an end
# of its part at the outline's edge makes that end a gable (the drawing over the outline's turn).
MULTI_PARTS = {
    "wing_depth_m": 2.5,          # a wing stands out past the largest part at least this far ...
    "wing_depth_share": 0.25,     # ... or this share of the largest part's width, when that is more
    "min_width_m": 2.0,           # every part at least this wide (a narrower one is a facade jog, not a wing)
    "slit_m": 0.05,               # outline lines closer than this are one line (a slit is closed)
    "probe_m": 0.05,              # how far past an end's corner the outline is probed (gable or hip)
}


def _probe_outside(poly, x: float, y: float) -> bool:
    return not G.point_in_polygon((x, y), poly)


def part_end_kind(outline: Sequence[Sequence[float]], u: Sequence[float], frame: tuple, axis: str, end: int,
                  ridge_reaches: bool = False) -> str:
    """``gable`` or ``hip`` for one end of a part (pure; section comment above): ``frame`` ``(s0, s1, t0, t1)`` in the
    frame ``s = p . u``, ``t = p . v``; ``axis`` the part's ridge axis (``s`` or ``t``); ``end`` 0 (the low end) or 1.
    A gable when the outline's edge is the part's own end: just outside the end line is outside the outline along the
    whole end, and just past each of its corners, inside the end line, too; or (``ridge_reaches``: a drawn ridge line of
    the part reaches this end) when the end lies on the outline's edge whatever the outline does past its corners."""
    v = (-u[1], u[0])
    s0, s1, t0, t1 = frame
    e = MULTI_PARTS["probe_m"]

    def xy(s, t):
        return (u[0] * s + v[0] * t, u[1] * s + v[1] * t)
    poly = [(float(p[0]), float(p[1])) for p in outline]
    if axis == "s":
        sl, out = (s0, -1.0) if end == 0 else (s1, 1.0)
        samples = [xy(sl + out * e, t0 + (t1 - t0) * k / 8.0) for k in range(1, 8)]
        corners = [xy(sl - out * e, t0 - e), xy(sl - out * e, t1 + e)]
    else:
        tl, out = (t0, -1.0) if end == 0 else (t1, 1.0)
        samples = [xy(s0 + (s1 - s0) * k / 8.0, tl + out * e) for k in range(1, 8)]
        corners = [xy(s0 - e, tl - out * e), xy(s1 + e, tl - out * e)]
    if all(_probe_outside(poly, *q) for q in samples) and (
            ridge_reaches or all(_probe_outside(poly, *q) for q in corners)):
        return "gable"
    return "hip"


def _line_share(frame: tuple, u: Sequence[float], ln) -> float:
    """The share of a drawn line's length that lies in the part ``frame`` (sampled; pure)."""
    v = (-u[1], u[0])
    s0, s1, t0, t1 = frame
    (ax, ay), (bx, by) = ln[0][:2], ln[1][:2]
    k = 40
    inside = 0
    for i in range(k + 1):
        x, y = ax + (bx - ax) * i / k, ay + (by - ay) * i / k
        s, t = x * u[0] + y * u[1], x * v[0] + y * v[1]
        inside += s0 - 0.05 <= s <= s1 + 0.05 and t0 - 0.05 <= t <= t1 + 0.05
    return inside / (k + 1)


def ridge_votes(frames: Sequence[tuple], u: Sequence[float], ridge_lines: Sequence) -> dict:
    """``{part index: [drawn ridge lines]}`` (pure; round 5c-A review, D3): each drawn ridge line (at least 1 m long)
    votes for the one part it lies in most, and only when at least half of it lies there; a line that only crosses a
    part (the main ridge drawn on to the far gable, through a wing's end) never sets that part's direction."""
    out: dict = {}
    for ln in ridge_lines or ():
        if not (isinstance(ln, (list, tuple)) and len(ln) == 2):
            continue
        (ax, ay), (bx, by) = ln[0][:2], ln[1][:2]
        if math.hypot(bx - ax, by - ay) < 1.0:
            continue
        shares = [(_line_share(f, u, ln), -k) for k, f in enumerate(frames)]
        share, neg_k = max(shares)
        if share >= 0.5:
            out.setdefault(-neg_k, []).append(ln)
    return out


def _part_axis(frame: tuple, u: Sequence[float], ridge_lines: Sequence) -> str:
    """The ridge axis of a part: the longest drawn ridge line voting for it (``ridge_votes``; along ``u`` or square to
    it) decides, else its long side (``s`` on a tie)."""
    s0, s1, t0, t1 = frame
    best = None
    for ln in ridge_lines or ():
        (ax, ay), (bx, by) = ln[0][:2], ln[1][:2]
        n = math.hypot(bx - ax, by - ay)
        along = abs(((bx - ax) * u[0] + (by - ay) * u[1]) / n)
        if best is None or n > best[0]:
            best = (n, "s" if along >= math.sqrt(0.5) else "t")
    if best is not None:
        return best[1]
    return "s" if (s1 - s0) >= (t1 - t0) - 1e-9 else "t"


def _ridge_reaches(frame: tuple, u: Sequence[float], axis: str, end: int, lines: Sequence) -> bool:
    """True when one of the part's drawn ridge lines (along its axis) ends within ``GABLE_END_TOL_M`` of the part's end
    ``end`` (pure)."""
    v = (-u[1], u[0])
    s0, s1, t0, t1 = frame
    edge = (s0 if end == 0 else s1) if axis == "s" else (t0 if end == 0 else t1)
    d = u if axis == "s" else v
    for ln in lines or ():
        for q in ln:
            if abs(q[0] * d[0] + q[1] * d[1] - edge) <= GABLE_END_TOL_M:
                return True
    return False


def wing_steps(rects: Sequence[tuple], min_depth: Optional[float] = None) -> list[float]:
    """How far each maximal rectangle but the largest (``rects[0]``) stands out past the largest (pure; round 5c-A
    review, D4): the largest of its four reaches past the largest rectangle's sides."""
    s0, s1, t0, t1 = rects[0]
    return [max(r[1] - s1, s0 - r[0], r[3] - t1, t0 - r[2], 0.0) for r in rects[1:]]


def multi_part_layout(outline: Sequence[Sequence[float]], u: Sequence[float], ridge_lines: Sequence = ()
                      ) -> Optional[list[dict]]:
    """The parts of a pitched roof over a clearly multi-part outline (pure; section comment above): ``[{"frame",
    "u", "axis", "ends": (low end, high end)}]``, largest first; None for an outline that is no stepped outline along
    ``u``, has more than ``HIP_PARTS["max_parts"]`` maximal rectangles, or is not clearly multi-part (``MULTI_PARTS``)."""
    if not orthogonal_outline(outline, u):
        return None
    rects = maximal_rectangles(outline, u, snap=MULTI_PARTS["slit_m"])       # m7: slits closed
    if len(rects) < 2 or len(rects) > HIP_PARTS["max_parts"]:
        return None
    if min(min(r[1] - r[0], r[3] - r[2]) for r in rects) < MULTI_PARTS["min_width_m"]:
        return None
    main = rects[0]
    depth = max(MULTI_PARTS["wing_depth_m"], MULTI_PARTS["wing_depth_share"] * min(main[1] - main[0], main[3] - main[2]))
    if min(wing_steps(rects)) < depth - 1e-6:
        return None                                  # D4: a shallow step (a notch, a recess, a bay): one roof
    votes = ridge_votes(rects, u, ridge_lines)
    out = []
    for k, frame in enumerate(rects):
        lines = votes.get(k) or []
        axis = _part_axis(frame, u, lines)
        along = [ln for ln in lines if _part_axis(frame, u, [ln]) == axis]
        ends = tuple(part_end_kind(outline, u, frame, axis, e, _ridge_reaches(frame, u, axis, e, along))
                     for e in (0, 1))
        out.append({"frame": tuple(float(x) for x in frame), "u": (float(u[0]), float(u[1])), "axis": axis,
                    "ends": ends})
    return out


# 30 Nov 2026 (round 5c-A, A3 c, lesson UL574; real17: the roof plan draws hips to the west, east and south, the north end a
# gable, and the roof was built as a plain gable): a rectangular roof whose record names the ends the roof plan draws
# hipped (``roof["hip_ends"]``: compass words of the ends, +Y north, or ``"all"``) is one part with those ends hipped down
# to the eaves at the roof's pitch and the other end(s) of its ridge gables. The reading writes ``hip_ends`` from the roof
# plan's hip lines (round 5c-A: the build reads it; the reading does not write it yet for real17).
COMPASS = (("east", (1.0, 0.0)), ("north", (0.0, 1.0)), ("west", (-1.0, 0.0)), ("south", (0.0, -1.0)))


def compass_of(d: Sequence[float]) -> str:
    """The compass word nearest to the plan direction ``d`` (+Y north; pure)."""
    return max(COMPASS, key=lambda kv: kv[1][0] * d[0] + kv[1][1] * d[1])[0]


def end_layout(rect: dict, roof: dict) -> Optional[list[dict]]:
    """The one-part layout of a rectangular roof with the ends ``roof["hip_ends"]`` names hipped (pure; section comment
    above); the ridge direction from ``_ridge_axis``. None when it names no end of the ridge."""
    names = roof.get("hip_ends")
    names = [str(n).strip().lower() for n in (names if isinstance(names, (list, tuple)) else [names]) if n]
    if not names:
        return None
    u = (float(rect["u"][0]), float(rect["u"][1]))
    v = (-u[1], u[0])
    a, b = rect["half"]
    cs = rect["center"][0] * u[0] + rect["center"][1] * u[1]
    ct = rect["center"][0] * v[0] + rect["center"][1] * v[1]
    frame = (cs - a, cs + a, ct - b, ct + b)
    r = _ridge_axis(rect, roof)[0]
    axis = "s" if abs(r[0] * u[0] + r[1] * u[1]) >= abs(r[0] * v[0] + r[1] * v[1]) else "t"
    d = u if axis == "s" else v
    lows = (compass_of((-d[0], -d[1])), compass_of(d))
    ends = tuple("hip" if ("all" in names or w in names) else "gable" for w in lows)
    if "hip" not in ends:
        return None
    return [{"frame": frame, "u": u, "axis": axis, "ends": ends, "named": sorted(names)}]


def layout_rise(layout: Sequence[dict], p: Sequence[float]) -> float:
    """How far the roof of ``layout`` has risen over the plan point ``p`` from its eaves, in plan metres (pure): the
    highest part over it, each part its own half width less the point's distance from its ridge, and less its distance
    from a hipped end; 0 outside every part."""
    best = 0.0
    for part in layout:
        u = part["u"]
        s = p[0] * u[0] + p[1] * u[1]
        t = -p[0] * u[1] + p[1] * u[0]
        s0, s1, t0, t1 = part["frame"]
        if not (s0 - 1e-6 <= s <= s1 + 1e-6 and t0 - 1e-6 <= t <= t1 + 1e-6):
            continue
        a, lo, hi, b_lo, b_hi = (t, t0, t1, s - s0, s1 - s) if part["axis"] == "s" else (s, s0, s1, t - t0, t1 - t)
        d = min(a - lo, hi - a)
        if part["ends"][0] == "hip":
            d = min(d, b_lo)
        if part["ends"][1] == "hip":
            d = min(d, b_hi)
        best = max(best, d)
    return max(0.0, best)


def layout_parts(layout: Sequence[dict], eaves: float, tan_pitch: float) -> list[dict]:
    """The convex parts of ``layout`` (``part_pieces`` and ``parts_z`` read them; pure): per part its two slopes
    rising from its long edges and a hip plane rising from each hipped end, all at ``tan_pitch`` from ``eaves``."""
    out = []
    for part in layout:
        u = part["u"]
        v = (-u[1], u[0])
        s0, s1, t0, t1 = part["frame"]

        def xy(s, t):
            return (u[0] * s + v[0] * t, u[1] * s + v[1] * t)
        sc, tc = (s0 + s1) / 2.0, (t0 + t1) / 2.0
        if part["axis"] == "s":
            eqs = [_ramp(xy(sc, t0), v, eaves, tan_pitch), _ramp(xy(sc, t1), (-v[0], -v[1]), eaves, tan_pitch)]
            if part["ends"][0] == "hip":
                eqs.append(_ramp(xy(s0, tc), u, eaves, tan_pitch))
            if part["ends"][1] == "hip":
                eqs.append(_ramp(xy(s1, tc), (-u[0], -u[1]), eaves, tan_pitch))
        else:
            eqs = [_ramp(xy(s0, tc), u, eaves, tan_pitch), _ramp(xy(s1, tc), (-u[0], -u[1]), eaves, tan_pitch)]
            if part["ends"][0] == "hip":
                eqs.append(_ramp(xy(sc, t0), v, eaves, tan_pitch))
            if part["ends"][1] == "hip":
                eqs.append(_ramp(xy(sc, t1), (-v[0], -v[1]), eaves, tan_pitch))
        corners = [xy(s, t) for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
        out.append({"rect": geom2d.ccw(corners), "frame": (s0, s1, t0, t1), "u": (float(u[0]), float(u[1])),
                    "equations": eqs, "axis": part["axis"], "ends": list(part["ends"])})
    return out


def _in_part(part: dict, x: float, y: float, tol: float = HIP_PARTS["contain_tol_m"]) -> bool:
    u = part["u"]
    s, t = x * u[0] + y * u[1], -x * u[1] + y * u[0]
    s0, s1, t0, t1 = part["frame"]
    return s0 - tol <= s <= s1 + tol and t0 - tol <= t <= t1 + tol


def parts_z(parts: Sequence[dict], x: float, y: float, drop: float = 0.0) -> Optional[float]:
    """The roof of ``parts`` at ``(x, y)``: the highest part over the point (each part the lowest of its planes),
    ``drop`` lower; None when no part is over it (pure)."""
    best = None
    for part in parts:
        if _in_part(part, x, y):
            z = min(plane_z(e, x, y) for e in part["equations"])
            best = z if best is None or z > best else best
    return None if best is None else best - drop


def _line_through(p, q) -> Optional[tuple[float, float, float]]:
    """``(a, b, c)`` of the line ``a x + b y + c = 0`` through ``p`` and ``q`` (unit normal, a fixed sign), None for
    a point."""
    a, b = q[1] - p[1], p[0] - q[0]
    n = math.hypot(a, b)
    if n < 1e-12:
        return None
    a, b = a / n, b / n
    c = -(a * p[0] + b * p[1])
    if a < -1e-12 or (abs(a) <= 1e-12 and b < 0):
        a, b, c = -a, -b, -c
    return (a, b, c)


def _split_cells(cells: list, line: tuple[float, float, float]) -> list:
    """The convex ``cells`` split by ``line`` (a cell it does not cross stays whole)."""
    a, b, c = line
    out = []
    for cell in cells:
        ds = [a * x + b * y + c for x, y in cell]
        if min(ds) >= -1e-9 or max(ds) <= 1e-9:
            out.append(cell)
            continue
        for piece in (geom2d.clip_half_plane(cell, a, b, c), geom2d.clip_half_plane(cell, -a, -b, -c)):
            if len(piece) >= 3 and G.polygon_area(piece) > MIN_PIECE_AREA:
                out.append(piece)
    return out


def part_pieces(parts: Sequence[dict]) -> tuple[list[Plane], list[tuple[int, list]]]:
    """``(planes, pieces)`` of a roof of ``parts`` (pure): ``planes`` the distinct planes of the parts, ``pieces``
    ``[(plane index, convex polygon)]`` covering the parts' union once, each on the plane that is the roof there. Each
    part's rectangle is cut by the lines where its planes meet the planes of a part it overlaps and by that part's
    edges; a cell is kept by the part that is highest at its centre (ties to the first part); a kept cell is split
    where each of its part's planes is the lowest (``plane_regions``)."""
    planes: list[Plane] = []
    index: dict = {}

    def gid(e) -> int:
        key = tuple(round(float(v), 7) + 0.0 for v in e)
        if key not in index:
            index[key] = len(planes)
            planes.append((float(e[0]), float(e[1]), float(e[2])))
        return index[key]

    def overlap(p: dict, q: dict) -> bool:
        a, b = p["frame"], q["frame"]
        if p["u"] != q["u"]:
            return True
        return min(a[1], b[1]) - max(a[0], b[0]) > 1e-9 and min(a[3], b[3]) - max(a[2], b[2]) > 1e-9

    pieces: list[tuple[int, list]] = []
    for k, part in enumerate(parts):
        others = [(m, q) for m, q in enumerate(parts) if m != k and overlap(part, q)]
        lines = set()
        for _m, q in others:
            rc = q["rect"]
            for i in range(len(rc)):
                ln = _line_through(rc[i], rc[(i + 1) % len(rc)])
                if ln is not None:
                    lines.add(tuple(round(v, 9) for v in ln))
            for ei in part["equations"]:
                for ej in q["equations"]:
                    ln = _line_through_planes(ei, ej)
                    if ln is not None:
                        lines.add(tuple(round(v, 9) for v in ln))
        cells = [list(part["rect"])]
        for ln in sorted(lines):
            cells = _split_cells(cells, ln)
        for cell in cells:
            cx = sum(p[0] for p in cell) / len(cell)
            cy = sum(p[1] for p in cell) / len(cell)
            zk = min(plane_z(e, cx, cy) for e in part["equations"])
            won = True
            for m, q in others:
                if not _in_part(q, cx, cy):
                    continue
                zq = min(plane_z(e, cx, cy) for e in q["equations"])
                if zq > zk + 1e-7 or (abs(zq - zk) <= 1e-7 and m < k):
                    won = False
                    break
            if not won:
                continue
            for i, poly in plane_regions(part["equations"], cell):
                pieces.append((gid(part["equations"][i]), poly))
    return planes, pieces


def _line_through_planes(p: Plane, q: Plane) -> Optional[tuple[float, float, float]]:
    """The plan line where two planes meet (``(a, b, c)``, unit normal), None for parallel planes."""
    a, b, c = p[0] - q[0], p[1] - q[1], p[2] - q[2]
    n = math.hypot(a, b)
    if n < 1e-9:
        return None
    a, b, c = a / n, b / n, c / n
    if a < -1e-12 or (abs(a) <= 1e-12 and b < 0):
        a, b, c = -a, -b, -c
    return (a, b, c)


def merged_faces(pieces: Sequence[tuple[int, list]]) -> list[list]:
    """``[[plane index, face]]``: the pieces of one plane joined into its faces (``geom2d.polygon_union_outline``;
    counter-clockwise, JSON lists; the pieces themselves when a join fails; pure). A hip roof's face is the region of
    one eaves edge: one face per edge, fewer mesh faces and ridge segments than the cells it was cut from."""
    by_plane: dict[int, list] = {}
    for g, poly in pieces:
        by_plane.setdefault(g, []).append(poly)
    out = []
    for g in sorted(by_plane):
        polys = by_plane[g]
        loops = [lp for lp in geom2d.polygon_union_outline(polys) if G.polygon_signed_area(lp) > 0]
        joined = sum(G.polygon_area(lp) for lp in loops)
        if not loops or abs(joined - sum(G.polygon_area(p) for p in polys)) > 1e-4 * max(1.0, joined):
            loops = polys                           # a join that loses or adds area: the pieces as they are
        for lp in loops:
            if G.polygon_area(lp) > MIN_PIECE_AREA:
                out.append([g, [[float(x), float(y)] for x, y in geom2d.ccw(lp)]])
    return out


def planes_from_faces(planes: Sequence[Plane], faces: Sequence[Sequence], source: str = "derived") -> list[dict]:
    """``roof.planes`` entries of a roof made of ``faces`` (``merged_faces``), one entry per face (pure)."""
    out = []
    used: dict[str, int] = {}
    for g, lp in faces:
        slope, aspect = slope_aspect(planes[g])
        name = f"rp_{side_name(aspect)}"
        used[name] = used.get(name, 0) + 1
        pid = name if used[name] == 1 else f"{name}_{used[name]}"
        out.append({"id": pid, "points": [[round(x, 4), round(y, 4), round(plane_z(planes[g], x, y), 4)]
                                          for x, y in lp],
                    "slope_deg": round(slope, 3), "aspect_deg": None if aspect is None else round(aspect, 3),
                    "source": source})
    return out


FULL_STOREY_SLAB_M = 0.20        # 27 Nov 2026 (R07 e): a full storey's eaves stand on its ceiling and this slab
# 27 Nov 2026 (audit fix round 5b, R07 g, the main session's default): a written pitch against the pitch the drawn eaves
# and ridge give: within PITCH_AGREE_DEG they agree; else the drawn heights win (vector geometry > text) unless the pitch
# they give is under the plausible minimum of the roof's covering (a tiled pitched roof under 10 degrees), then the
# written pitch wins with the drawn ridge; the conflict is listed either way
PITCH_AGREE_DEG = 2.0
EAVES_CEILING_TOL_M = 0.30       # eaves this far under a full storey's ceiling still stand on it (the eaves edge drops)
PITCH_MIN_DEG = {"tiled": 10.0, "metal": 3.0, "membrane": 1.0}
METAL_COVER_WORDS = ("metal", "sheet", "seam", "steel", "zinc", "copper", "aluminium", "sandwich", "trapez", "panel", "sac")
MEMBRANE_COVER_WORDS = ("membrane", "bitum", "epdm", "pvc", "felt", "membran")


def covering_kind(roof: dict) -> str:
    """'tiled' (the default of a pitched roof), 'metal' or 'membrane' from the roof's drawn covering (pure)."""
    text = str(roof.get("covering") or roof.get("covering_default") or "").lower().replace("_", " ")
    if any(w in text for w in MEMBRANE_COVER_WORDS):
        return "membrane"
    if any(w in text for w in METAL_COVER_WORDS):
        return "metal"
    return "tiled"


PROFILE_SLOPE_RUN_M = 1.0        # 28 Nov 2026 (round 5b fix-up): a profile segment this long is a drawn rafter
PROFILE_SLOPE_DEG = (5.0, 60.0)  # ... at this angle (a trim, a gutter or a wall is no rafter)
RIDGE_MARKS_AGREE_M = 0.30       # the roof plan's ridge mark and the section's ridge agree within this


def _sides_of(pts: list) -> list:
    """The two sides of a profile from each eaves end up to its highest point (pure)."""
    if len(pts) < 3:
        return []
    k = max(range(len(pts)), key=lambda i: pts[i][1])
    if k in (0, len(pts) - 1):
        return []
    return [pts[:k + 1], pts[k:][::-1]]


def one_surface(sides: list) -> bool:
    """A profile is one roof surface: from each eaves end up to its highest point it never drops more than
    ``SECTION_TOL`` (``section_reliability``'s surface test; pure)."""
    for side in sides:
        top = None
        for _s, z in side:
            if top is not None and top - z > SECTION_TOL:
                return False
            top = z if top is None else max(top, z)
    return bool(sides)


def drawn_roof_evidence(roof: dict) -> dict:
    """28 Nov 2026 (audit fix round 5b fix-up, SECTIONS-1/-2): what the drawings themselves say about the pitch and the
    span of a roof, before a written pitch is judged against heights (pure). 28 Nov 2026 (round 5b2, ROOFSEC2-1/-2):
    ``rafters`` the angles of the eaves-side rafter on each side of the peak (the first segment of at least
    ``PROFILE_SLOPE_RUN_M`` past a flat eaves trim, within ``PROFILE_SLOPE_DEG``: a dormer or a trim higher up never
    votes); ``run`` the profile's own run and ``section_pitch`` the pitch of its peak over that run, both only when the
    profile is one roof surface (``one_surface``); ``section_ridge`` its peak, ``plan_ridge`` the roof plan's ridge mark
    (evidence rule ``roof_plan_mark``); ``slopes`` every rafter-like segment (listed only); ``surface`` whether the
    profile is one roof surface (None without a profile). 28 Nov 2026 (round 5b3, C6: the run went from the low end to
    the first point of a flat or off-centre peak, 4 m of an 11 m section, and its 32.5 degrees were built against the
    drawn ridge): the run is half the profile's width, eaves end to eaves end (the roof built is symmetric about its
    ridge: the same half width on both sides), ``width`` that width. 28 Nov 2026 (round 5b4: a hip roof cut along its
    ridge, a trapezoid, read as a compound roof): ``side_pitches`` the pitch of each side from its eaves end to the first
    point at the peak's height (a flat ridge seen along is no flatter upper roof), the section's own shape; the span
    over which the drawn heights are judged no longer comes from the section's run (``section_judgement``)."""
    prof = roof.get("profile") if isinstance(roof.get("profile"), dict) else {}
    pts = sorted((float(q[0]), float(q[1])) for q in prof.get("points") or [] if len(q) >= 2)
    slopes = []
    for (s0, z0), (s1, z1) in zip(pts, pts[1:]):
        ds = abs(s1 - s0)
        if ds >= PROFILE_SLOPE_RUN_M:
            ang = math.degrees(math.atan2(abs(z1 - z0), ds))
            if PROFILE_SLOPE_DEG[0] <= ang <= PROFILE_SLOPE_DEG[1]:
                slopes.append(round(ang, 2))
    sides = _sides_of(pts)
    rafters = []
    for side in sides:
        for (s0, z0), (s1, z1) in zip(side, side[1:]):
            ds = abs(s1 - s0)
            ang = math.degrees(math.atan2(z1 - z0, ds)) if ds > 1e-9 else 90.0
            if ang < PROFILE_SLOPE_DEG[0]:
                continue                               # a flat eaves trim or soffit before the rafter
            if ds >= PROFILE_SLOPE_RUN_M and ang <= PROFILE_SLOPE_DEG[1]:
                rafters.append(round(ang, 2))
            break                                       # only the eaves-side rafter votes
    surface = one_surface(sides) if sides else None
    run, section_ridge, section_pitch, width, low_z = None, None, None, None, None
    side_pitches = []
    if sides and surface:
        top = max(z for _s, z in pts)
        for side in sides:
            s_end, z_end = side[0]
            first = next(q for q in side if q[1] >= top - 0.01)
            if abs(first[0] - s_end) > 1e-6:
                side_pitches.append(round(math.degrees(math.atan2(top - z_end, abs(first[0] - s_end))), 2))
    if sides:
        peak = sides[0][-1]
        low = min((pts[0], pts[-1]), key=lambda q: q[1])
        section_ridge, low_z = peak[1], low[1]
        width = abs(pts[-1][0] - pts[0][0])
        if surface and width > 1e-6:
            run = width / 2.0
            section_pitch = round(math.degrees(math.atan2(peak[1] - low[1], run)), 2)
    rh = roof.get("ridge_height") if isinstance(roof.get("ridge_height"), dict) else {}
    plan_ridge = _value(rh) if any((e or {}).get("rule") == "roof_plan_mark" for e in rh.get("evidence") or []) \
        else None
    return {"slopes": slopes, "rafters": rafters, "run": run, "section_pitch": section_pitch, "side_pitches": side_pitches,
            "section_ridge": section_ridge, "plan_ridge": plan_ridge, "surface": surface, "width": width,
            "low": low_z}


GABLE_END_TOL_M = 0.5             # 28 Nov 2026 (round 5b4): a drawn ridge line ending this close to an edge makes it a gable end
JUDGE_STEP_M = 0.05               # the cut is sampled this finely for where it runs inside the roof's outline
JUDGE_MIN_FEATURES = 2            # a candidate is judged on at least this many features of the drawn section


def cut_map(roof: dict):
    """28 Nov 2026 (round 5b4): ``s -> (x, y)``: where a profile point lies in plan along the section's registered cut
    line (``profile.cut``: ``at``, the building coordinate across the cut axis, and ``line``, the cut line's two ends;
    s is the building coordinate along the cut axis, 0 at the building's min outer face), or None when the section is
    not registered to the plan (no cut line found) (pure). A cut line within 60 degrees of its axis is followed along
    its own direction (s then runs along the line from where it passes axis coordinate 0)."""
    prof = roof.get("profile") if isinstance(roof.get("profile"), dict) else {}
    cut = prof.get("cut") if isinstance(prof.get("cut"), dict) else None
    axis = prof.get("cut_axis")
    if not cut or axis not in ("x", "y") or cut.get("at") is None:
        return None
    k = 0 if axis == "x" else 1
    line = cut.get("line")
    if isinstance(line, (list, tuple)) and len(line) == 2:
        (x0, y0), (x1, y1) = [(float(q[0]), float(q[1])) for q in line]
        n = math.hypot(x1 - x0, y1 - y0)
        if n > 1e-9:
            u = ((x1 - x0) / n, (y1 - y0) / n)
            if u[k] < 0.0:
                u = (-u[0], -u[1])
            if abs(u[k]) >= 0.5:
                t0 = -(x0, y0)[k] / u[k]
                base = (x0 + u[0] * t0, y0 + u[1] * t0)
                return lambda s_: (base[0] + u[0] * s_, base[1] + u[1] * s_)
    at = float(cut["at"])
    return (lambda s_: (s_, at)) if axis == "x" else (lambda s_: (at, s_))


def _seg_dist(p, a, b) -> float:
    ax, ay = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + ay * ay
    t = 0.0 if L2 <= 1e-18 else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L2))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


def eaves_edges(outline: Sequence[Sequence[float]], rtype: str, ridge_lines: Sequence, ridge_dir) -> list:
    """28 Nov 2026 (round 5b4): the outline's edges a roof of ``rtype`` rises from (pure): every edge of a hip roof; of
    a gable roof every edge but its gable ends: an edge a drawn ridge line ends on (within ``GABLE_END_TOL_M``, across
    it), or, without ridge lines, an edge across the roof's ridge direction."""
    pts = [(float(q[0]), float(q[1])) for q in outline]
    edges = [(a, b) for a, b in zip(pts, pts[1:] + pts[:1]) if math.dist(a, b) > 1e-9]
    if rtype == "hip":
        return edges

    def across(e, d) -> bool:
        ex, ey = e[1][0] - e[0][0], e[1][1] - e[0][1]
        n = math.hypot(ex, ey) * math.hypot(d[0], d[1])
        return n > 0 and abs(ex * d[0] + ey * d[1]) / n <= math.cos(math.radians(60.0))

    lines = [ln for ln in ridge_lines or [] if isinstance(ln, (list, tuple)) and len(ln) == 2]
    out = []
    for e in edges:
        if lines:
            gable = any(across(e, (ln[1][0] - ln[0][0], ln[1][1] - ln[0][1]))
                        and min(_seg_dist(ln[0], *e), _seg_dist(ln[1], *e)) <= GABLE_END_TOL_M for ln in lines)
        else:
            gable = ridge_dir is not None and across(e, ridge_dir)
        if not gable:
            out.append(e)
    return out


def section_judgement(roof: dict, outline: Sequence[Sequence[float]], rtype: str, ridge_dir, eaves: float,
                      ridge: Optional[float], p_w: Optional[float], ev: dict) -> Optional[dict]:
    """28 Nov 2026 (round 5b4, the user's coordinator: "rework R07 g's section-against-plan-mark judgement as
    predict-and-compare"): the drawn section against the candidate roofs, cut along the section's registered cut line
    (``cut_map``) (pure). A candidate is a roof of uniform pitch over this outline (its surface the eaves height plus the
    pitch times the distance to the nearest eaves edge, ``eaves_edges``): ``mark`` the roof plan's ridge mark is its
    highest point (``ridge`` with ``ev["plan_ridge"]``), ``written`` the written pitch from the drawn eaves, ``section``
    the section's own heights (its eaves where the cut enters the outline, its peak). Each is compared with the drawn
    profile on its features: the eaves where the cut crosses the outline, the peak, and the eaves-side rafter of each
    side (heights within ``SECTION_TOL``, slopes within ``PITCH_AGREE_DEG``); a candidate fits when every feature it
    can be compared on agrees, on at least ``JUDGE_MIN_FEATURES``. Returns None when the section is not registered or
    gives fewer than three points; ``{"crosses": False}`` when its cut line crosses no part of this roof; else
    ``{"crosses": True, "fits": {name: bool}, "misfit": {name: [why]}, "pick", "d_part", "d_main", "section_peak",
    "section_eaves"}`` (``pick`` the first fitting of mark, written, section, or None; ``d_part`` the roof part's half
    width at the drawn peak; ``section_peak`` the section's own drawn peak, never carried beyond it: 29 Nov 2026, round
    5b5). The verdict is listed, never built: the candidate surface is not the builder's geometry (UL560, UL561)."""
    pmap = cut_map(roof)
    prof = roof.get("profile") if isinstance(roof.get("profile"), dict) else {}
    pts = sorted((float(q[0]), float(q[1])) for q in prof.get("points") or [] if len(q) >= 2)
    if pmap is None or len(pts) < 3 or len(outline) < 3:
        return None
    poly = [(float(q[0]), float(q[1])) for q in outline]
    edges = eaves_edges(poly, rtype, roof.get("ridge_lines") or [], ridge_dir)
    if not edges:
        return None

    def inside(q) -> bool:
        return G.point_in_polygon(q, poly) or min(_seg_dist(q, a, b) for a, b in zip(poly, poly[1:] + poly[:1])) <= 0.02

    def dist(q) -> float:
        return min(_seg_dist(q, a, b) for a, b in edges)

    s_lo, s_hi = pts[0][0], pts[-1][0]

    def drawn(s_) -> Optional[float]:
        if s_ < s_lo - 1e-9 or s_ > s_hi + 1e-9:
            return None
        for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
            if a0 - 1e-9 <= s_ <= a1 + 1e-9:
                return z0 if a1 - a0 <= 1e-9 else z0 + (z1 - z0) * (s_ - a0) / (a1 - a0)
        return None

    n = max(2, int(math.ceil((s_hi - s_lo + 2 * SECTION_SPAN_TOL) / JUDGE_STEP_M)))
    samples = [s_lo - SECTION_SPAN_TOL + (s_hi - s_lo + 2 * SECTION_SPAN_TOL) * i / n for i in range(n + 1)]
    flags = [inside(pmap(x)) for x in samples]
    if not any(flags[i] for i, x in enumerate(samples) if s_lo <= x <= s_hi):
        return {"crosses": False}
    crossings = [(samples[i] + samples[i + 1]) / 2.0 for i in range(n) if flags[i] != flags[i + 1]]
    crossings = [x for x in crossings if s_lo - JUDGE_STEP_M <= x <= s_hi + JUDGE_STEP_M]
    peak_z = max(z for _s, z in pts)
    top = [x for x, z in pts if z >= peak_z - 0.01]
    s_peak = (min(top) + max(top)) / 2.0
    peak_in = inside(pmap(s_peak))
    d_part = dist(pmap(s_peak)) if peak_in else None
    rafters = []
    for side in _sides_of(pts):
        for (a0, z0), (a1, z1) in zip(side, side[1:]):
            ds = abs(a1 - a0)
            ang = math.degrees(math.atan2(z1 - z0, ds)) if ds > 1e-9 else 90.0
            if ang < PROFILE_SLOPE_DEG[0]:
                continue
            if ds >= PROFILE_SLOPE_RUN_M and ang <= PROFILE_SLOPE_DEG[1]:
                rafters.append(((a0 + a1) / 2.0, (z1 - z0) / (a1 - a0), ds))
            break
    # the roof's highest point (where the roof plan's mark stands): on a drawn ridge line, else over the outline
    lines = [ln for ln in roof.get("ridge_lines") or [] if isinstance(ln, (list, tuple)) and len(ln) == 2]
    probes = []
    for ln in lines:
        for i in range(11):
            q = (ln[0][0] + (ln[1][0] - ln[0][0]) * i / 10.0, ln[0][1] + (ln[1][1] - ln[0][1]) * i / 10.0)
            if inside(q):
                probes.append(q)
    if not probes:
        xs, ys = [q[0] for q in poly], [q[1] for q in poly]
        step = max(0.25, max(max(xs) - min(xs), max(ys) - min(ys)) / 60.0)
        nx, ny = int((max(xs) - min(xs)) / step) + 1, int((max(ys) - min(ys)) / step) + 1
        probes = [(min(xs) + i * step, min(ys) + j * step) for i in range(nx + 1) for j in range(ny + 1)]
        probes = [q for q in probes if G.point_in_polygon(q, poly)]
    d_main = max((dist(q) for q in probes), default=0.0)
    ends = [drawn(x) for x in crossings if drawn(x) is not None]
    e_s = sum(ends) / len(ends) if ends else eaves
    cands = {}
    if ridge is not None and ev.get("plan_ridge") is not None and d_main > 1e-6:
        cands["mark"] = (eaves, (ridge - eaves) / d_main)
    if p_w is not None:
        cands["written"] = (eaves, math.tan(math.radians(p_w)))
    if d_part and d_part > 1e-6:
        cands["section"] = (e_s, (peak_z - e_s) / d_part)
    fits, misfit = {}, {}
    for name, (e_c, t_c) in cands.items():
        why, checked = [], 0
        for x in crossings:
            z = drawn(x)
            if z is not None:
                checked += 1
                if abs(z - e_c) > SECTION_TOL:
                    why.append(f"eaves at s {x:.2f} m: {z:.2f} m drawn, {e_c:.2f} m")
        if peak_in:
            checked += 1
            z_c = e_c + t_c * d_part
            if abs(peak_z - z_c) > SECTION_TOL:
                why.append(f"peak at s {s_peak:.2f} m: {peak_z:.2f} m drawn, {z_c:.2f} m")
        for s_m, slope, ds in rafters:
            h = min(0.25, ds / 4.0)
            q1, q2 = pmap(s_m - h), pmap(s_m + h)
            if inside(q1) and inside(q2):
                checked += 1
                pred = t_c * (dist(q2) - dist(q1)) / (2.0 * h)
                da = abs(math.degrees(math.atan(slope)) - math.degrees(math.atan(pred)))
                if da > PITCH_AGREE_DEG:
                    why.append(f"rafter at s {s_m:.2f} m: {math.degrees(math.atan(slope)):.1f} degrees drawn, "
                               f"{math.degrees(math.atan(pred)):.1f}")
        fits[name] = checked >= JUDGE_MIN_FEATURES and not why
        misfit[name] = why if checked >= JUDGE_MIN_FEATURES else ["too few features to compare"]
    pick = next((c for c in ("mark", "written", "section") if fits.get(c)), None)
    # 29 Nov 2026 (round 5b5, D1: the section candidate, fitted to the section's own eaves and peak, was carried to the
    # roof's highest point with one pitch and built 8.50 under a correct 7.60 mark): the section's own peak only
    return {"crosses": True, "fits": fits, "misfit": misfit, "pick": pick, "d_part": d_part, "d_main": d_main,
            "section_peak": peak_z, "section_eaves": e_s}


def written_pitch(roof: dict) -> Optional[float]:
    """The first pitch when it comes from a slope text (evidence rule ``roof_slope_text``), else None (pure)."""
    for p in roof.get("pitches_deg") or []:
        if isinstance(p, dict) and any((e or {}).get("rule") == "roof_slope_text" for e in p.get("evidence") or []):
            return _value(p)
        return None
    return None
ATTIC_TITLE_RE = r"\bCATI\s+KAT|\bCATI\s+ARASI|(?<![A-Z])C\s*\.\s*A\s*\.\s*P\b|\bATTIC\b|\bLOFT\b|\bDACHGESCHOSS\b|\bCOMBLES\b"
ROOF_WINDOW_WORDS = ("roof_window", "skylight", "dormer")


def attic_level(level: Optional[dict]) -> bool:
    """27 Nov 2026 (audit fix round 4, R07 e): a level the drawings name an attic (its kind, its title or label: ÇATI
    KATI, ÇATI ARASI, Ç.A.P., attic) or whose openings are roof windows (pure)."""
    import re as _re

    if not isinstance(level, dict):
        return False
    if level.get("kind") == "attic":
        return True
    texts = [str(level.get("label") or "")] + [str(e.get("text") or "") for e in level.get("evidence") or []
                                               if isinstance(e, dict)]
    fold = str.maketrans("ÇĞİÖŞÜçğıöşü", "CGIOSUcgiosu")     # Blender's Python: no wenart.building here
    return any(_re.search(ATTIC_TITLE_RE, t.translate(fold).upper()) for t in texts)


OPENING_EAVES_GAP_M = 0.05       # an opening's head stays this far under the roof underside (OPENING_ROOF_GAP)
EAVES_WALL_DEG = 15.0            # (kept for callers) a wall within this of the ridge direction runs under an eaves


def roof_rise_distance(p: Sequence[float], frame: dict) -> float:
    """27 Nov 2026 (audit fix round 4b, defects 7 and 8): how far the roof surface over plan point ``p`` has risen from
    its eaves edge, in plan metres (the surface there is ``eaves + tan(pitch) * distance``; pure). ``frame``: ``center``,
    ``r`` (the ridge direction actually built, turned or not), ``across``, ``half_along``, ``half_across``, ``hip``
    (a hip roof: its ends rise too) and ``outline`` (a stepped hip roof: the distance to the outline's edges). Never
    under 0."""
    if frame.get("layout"):                     # round 5c-A (A3 a): a multi-part roof rises from its parts' eaves
        return layout_rise(frame["layout"], p)
    if frame.get("stepped") and len(frame.get("outline") or []) >= 3:
        poly = frame["outline"]
        return max(0.0, geom2d.distance_to_polygon_edges(p, poly)) if G.point_in_polygon(tuple(p[:2]), poly) else 0.0
    cx, cy = frame["center"]
    dx, dy = p[0] - cx, p[1] - cy
    ax, ay = frame["across"]
    d = frame["half_across"] - abs(dx * ax + dy * ay)
    if frame.get("hip"):
        rx, ry = frame["r"]
        d = min(d, frame["half_along"] - abs(dx * rx + dy * ry))
    return max(0.0, d)


def opening_needs(building: dict, level: dict, tan_pitch: float, frame: dict) -> list[tuple[float, str, bool]]:
    """27 Nov 2026 (audit fix round 4b, defects 7-9): ``[(eaves needed, "door d_x", drawn)]`` for every door and window
    of ``level`` in an outer wall (pure): the lowest eaves under which its head keeps ``OPENING_EAVES_GAP_M`` under the
    roof underside (the roof's assumed thickness) at its own wall face: both head corners at both faces of its wall, the
    roof's height there from ``roof_rise_distance`` (a wall set back under the roof, a terrace door 3 m in, needs no
    raise; a window on a gable end is checked at the slope over its corners, not skipped). ``drawn``: its head comes from
    drawn heights (no default filled its sill or height)."""
    from wenart.blender import shell
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") == level.get("id")}
    cos_p = 1.0 / math.sqrt(1.0 + tan_pitch * tan_pitch)
    thick = DEFAULTS["thickness"] / max(cos_p, 1e-6)
    out = []
    for o in building.get("openings") or []:
        if o.get("level_id") != level.get("id") or o.get("type") not in ("door", "window") or o.get("virtual") \
                or str(o.get("kind") or "") in ROOF_WINDOW_WORDS:
            continue
        w = walls.get(o.get("wall_id"))
        if w is None or not w.get("start") or not w.get("end") or w.get("exterior") is not True:
            continue
        try:
            _bottom, top, flags = shell.opening_vertical(o, level, False)
            c = (float(o["center"][0]), float(o["center"][1]))
            half = float(o.get("width") or 0.0) / 2.0
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            out.append((None, f"{o.get('type')} {o.get('id')}: not checked ({type(exc).__name__}: {exc})", False))
            continue
        ux, uy = _unit(w)
        t2 = float(w.get("thickness") or 0.0) / 2.0
        pts = [(c[0] + s1 * half * ux + s2 * t2 * -uy, c[1] + s1 * half * uy + s2 * t2 * ux)
               for s1 in (-1.0, 1.0) for s2 in (-1.0, 1.0)]
        d = min(roof_rise_distance(q, frame) for q in pts)
        need = float(top) + OPENING_EAVES_GAP_M + thick - tan_pitch * d
        drawn = not any(k in (flags or {}) for k in ("height", "sill_height"))
        out.append((need, f"{o.get('type')} {o.get('id')}", drawn))
    return out


def opening_eaves(building: dict, level: dict, overhang: float, tan_pitch: float,
                  ridge_dir: Optional[Sequence[float]], frame: Optional[dict] = None) -> tuple[Optional[float], str]:
    """27 Nov 2026 (audit fix round 4, R07 f): the lowest eaves height under which every door and window of ``level``
    keeps its head under the roof underside, and the opening that sets it (pure). 27 Nov 2026 (round 4b): measured at
    each opening's own wall face (``opening_needs``); without a ``frame``, the roof over the walls' outline grown by
    ``overhang`` (``ridge_dir`` None: a hip roof)."""
    if frame is None:
        wl = [w for w in building.get("walls") or [] if w.get("level_id") == level.get("id")]
        line, _how = geom2d.wall_outline(wl)
        if len(line) < 3:
            return None, ""
        outline = geom2d.ccw(geom2d.offset_polygon(line, -overhang) if overhang > 0 else line)
        rect = geom2d.oriented_rectangle(outline)
        u, v = rect["u"], rect["v"]
        a, b = rect["half"]
        if ridge_dir is not None and abs(ridge_dir[0] * v[0] + ridge_dir[1] * v[1]) > abs(ridge_dir[0] * u[0]
                                                                                           + ridge_dir[1] * u[1]):
            u, v, a, b = v, (-v[1], v[0]), b, a
        frame = {"center": rect["center"], "r": u, "across": v, "half_along": a, "half_across": b,
                 "hip": ridge_dir is None}
    needs = [n for n in opening_needs(building, level, tan_pitch, frame) if n[0] is not None]
    if not needs:
        return None, ""
    best = max(needs, key=lambda n: n[0])
    return best[0], best[1]


# 30 Nov 2026 (round 5c-A review, D2, lesson UL582; the reviewer's attic probe: an L-shaped attic under a two-part gable
# roof got its flat ceiling at 5.50 m through a roof whose underside was 4.03 m, so its doors were not lowered and the
# decor ran through the slope): the sloped ceilings of a level follow a convex roof only (``ceiling_planes``); an attic
# whose flat ceiling would cross the underside of a multi-part roof, or any level whose flat ceiling would sink at
# least ``CEILING_CLASH_DEEP_M`` into it, is covered by the one roof over the outline's rectangle instead (its sloped
# ceilings, as before round 5c-A), and the roof records it (``parts_refused``, a critical finding of the model review:
# M31), never silently. A shallower clash of a full storey keeps the parts and is a finding too (``ceiling_clash``).
SINGLE_ROOF_KEY = "_single_roof"
CEILING_CLASH_TOL_M = 0.05       # a flat ceiling this close under the roof underside does not cross it
CEILING_CLASH_DEEP_M = 0.30      # a flat ceiling this far into the roof hits doors, lamps and decor: one roof


def parts_ceiling_clash(der: dict, roof: dict, building: dict) -> Optional[dict]:
    """``{"level_id", "flat", "underside", "attic", "parts", "ridge"}`` when the flat ceiling of the level under a
    multi-part roof (``der``: a derivation with ``parts``) reaches over the parts' underside over its rooms' corners
    (else its walls' ends) and the level is an attic or the clash is deep (section comment), else None (pure)."""
    level = over_level(roof, building)
    if level is None or level.get("ceiling_height") is None:
        return None
    flat = float(level.get("elevation") or 0.0) + float(level["ceiling_height"])
    thickness = _value(roof.get("thickness")) or DEFAULTS["thickness"]
    drop = max((float(thickness) * math.sqrt(1.0 + e[0] * e[0] + e[1] * e[1]) for e in der.get("equations") or []),
               default=float(thickness))
    pts = [tuple(p[:2]) for r in building.get("rooms") or [] if r.get("level_id") == level.get("id")
           for p in r.get("polygon") or []]
    if not pts:
        pts = [tuple(w[k][:2]) for w in building.get("walls") or [] if w.get("level_id") == level.get("id")
               for k in ("start", "end") if w.get(k)]
    zs = [z for z in (parts_z(der["parts"], float(x), float(y), drop) for x, y in pts) if z is not None]
    if not zs or min(zs) >= flat - CEILING_CLASH_TOL_M:
        return None
    if not attic_level(level) and min(zs) > flat - CEILING_CLASH_DEEP_M:
        return None                                  # a full storey's shallow clash: the parts stay (ceiling_clash)
    return {"level_id": level.get("id"), "flat": round(flat, 3), "underside": round(min(zs), 3),
            "attic": attic_level(level), "parts": len(der["parts"]),
            "ridge": round(float(der.get("ridge_z") or 0.0), 3)}


# 30 Nov 2026 (the round 5c-B review, follow-up a; the reading's ``roof.eaves_from_elevation``, ``sheets.elevation_data``:
# real17's elevations print the attic's parapet at +13.00 = z 12.80, its section draws the eaves at 12.30): the build
# takes the elevations' eaves only where the roof has no drawn eaves height (none, or an assumed one); where both are
# drawn and differ by more than ``EAVES_ELEVATION_TOL_M`` the drawn eaves (plan or section) are kept and the conflict is
# listed (the default: a section or a mark that disagrees only lists the conflict)
EAVES_ELEVATION_TOL_M = 0.30


def elevation_eaves(roof: dict) -> tuple[dict, Optional[dict]]:
    """``(roof, note)``: the roof with the elevations' eaves where it has no drawn eaves height, and the listing
    (``{"field", "value", "reason"}``) of what was done, or ``(roof, None)`` (pure; comment above)."""
    ev = roof.get("eaves_from_elevation") if isinstance(roof, dict) else None
    v = _value(ev)
    if v is None:
        return roof, None
    drawn = _value(roof.get("eaves_height"))
    decided = bool(ev.get("decided"))                # review S13 pass 1 R3: the reader decided for the elevation over the drawn eaves
    if drawn is None or _is_assumed(roof.get("eaves_height")) or decided:
        entry = {"value": round(v, 3), "method": "inferred" if ev.get("inferred") else "vector", "confidence": 0.8, "source": "elevation",
                 "evidence": list(ev.get("evidence") or [])[:4],
                 "note": f"the elevations' {ev.get('kind')} mark '{ev.get('mark')}' (roof.eaves_from_elevation)"}
        text = (f"eaves {v:.3f} m from the elevations ({ev.get('kind')} '{ev.get('mark')}'): the roof had no drawn "
                f"eaves height" + (f" (the assumed {drawn:.3f} m)" if drawn is not None and not decided else "")
                if not (decided and drawn is not None and not _is_assumed(roof.get("eaves_height"))) else
                f"eaves {v:.3f} m from the elevations ({ev.get('kind')} '{ev.get('mark')}'): the reader decided for it over the drawn eaves {drawn:.3f} m")
        return dict(roof, eaves_height=entry), {"field": "eaves_from_elevation", "value": round(v, 3), "reason": text}
    if abs(v - drawn) > EAVES_ELEVATION_TOL_M:
        text = (f"conflict: the elevations print the eaves at {v:.3f} m ({ev.get('kind')} '{ev.get('mark')}'), the "
                f"drawn eaves height is {drawn:.3f} m: the drawn value is kept (listed; roof.eaves_from_elevation)")
        return roof, {"field": "conflict", "value": "eaves_from_elevation", "reason": text}
    return roof, None


VAULT_OVERHANG_MAX_M = 1.5               # a copy of defaults.yaml roof.vault_overhang_max_m (a test pins it)


def vault_fit(roof: dict, building: dict, level: Optional[dict]) -> Optional[dict]:
    """The overhang that puts the vault's chord on the walls under it (pure): ``{"overhang", "levels", "extent", "axis"}`` or
    None. The footprint is the roof level's walls and, when the storey directly under it is wider along the span and fits the
    chord, that storey's too (an attic set back under a vault that spans the whole building); the overhang is half the chord
    less the footprint's outer extent along the span axis, kept when it lies within 0 and ``VAULT_OVERHANG_MAX_M``."""
    vault = roof.get("vault") or {}
    axis, chord = vault.get("span_axis"), vault.get("chord_m")
    if level is None or axis not in ("x", "y") or not chord:
        return None
    k = 0 if axis == "x" else 1

    def reach(lid):
        ws = [w for w in building.get("walls") or [] if w.get("level_id") == lid]
        line, _how = geom2d.wall_outline(ws) if ws else ([], "")
        return (max(p[k] for p in line) - min(p[k] for p in line)) if len(line) >= 3 else 0.0

    ids, extent = [level["id"]], reach(level["id"])
    elev = float(level.get("elevation") or 0.0)
    below = [lv for lv in building.get("levels") or [] if not lv.get("base_level_id") and lv.get("id") != level["id"]
             and float(lv.get("elevation") or 0.0) < elev]
    under = max(below, key=lambda lv: float(lv.get("elevation") or 0.0)) if below else None
    if under is not None:
        wide = reach(under["id"])
        if extent < wide <= float(chord) + 1e-6:
            ids, extent = [level["id"], under["id"]], wide
    ov = (float(chord) - extent) / 2.0
    if extent <= 0.0 or not 0.0 <= ov <= VAULT_OVERHANG_MAX_M:
        return None
    return {"overhang": round(ov, 3), "levels": ids, "extent": round(extent, 3), "axis": axis}


def _vault_outline(roof: dict, building: dict, level: Optional[dict], overhang: float, overhang_assumed: bool,
                   assumed: list, notes: list, level_ids: Optional[Sequence[str]] = None) -> list:
    """The vault's outline: the drawn one, else the roof level's walls grown by the overhang (as ``_derive``)."""
    outline = geom2d.ccw(roof.get("outline") or [])
    if len(outline) >= 3:
        return outline
    lids = {level["id"]} if level else set()
    lids |= {str(i) for i in (level_ids if level_ids is not None else roof.get("footprint_levels") or [])}
    walls = [w for w in building.get("walls") or [] if w.get("level_id") in lids]
    wall_line, method = geom2d.wall_outline(walls)
    if len(wall_line) < 3:
        return []
    wall_line, closed = geom2d.close_jogs(wall_line, EAVES_JOG_MAX_M, inward_max=max(0.0, overhang - EAVES_MIN_COVER_M))
    outline = geom2d.ccw(geom2d.offset_polygon(wall_line, -overhang) if overhang > 0 else wall_line)
    from wenart.blender import party_eaves as PE
    outline, cut_notes = PE.clip(outline, building, level["id"] if level else None)
    notes.extend(cut_notes)
    assumed.append({"field": "outline", "value": [[round(x, 4), round(y, 4)] for x, y in outline],
                    "reason": f"no roof outline drawn: the walls' outline ({method}) grown by the "
                              f"{'assumed ' if overhang_assumed else ''}overhang {overhang:.2f} m"})
    return outline


# Round S8 (review 1, B1 and B2): a vault is cut by the top storey's open areas and its ends are closed. A copy of the
# ``roof:`` block of defaults.yaml (a test pins it).
VAULT_BUILTIN = {
    "roof_cutout_min_m2": 1.0,        # an open area of the top storey cuts the roof when at least this much of it lies under the outline
    "vault_end_wall_t_m": 0.20,       # the closed ends of a vault (in the facade's look) are this thick
    "vault_springing_flat_tol_m": 0.02,    # pass 5: the underside along an edge differs by at most this: constant
    "vault_end_wall_toe_m": 0.02,     # pass 5 (B1): the end face is closed down to the springing, to where the underside stands this much over the floor (no minimum height)
    "vault_end_wall_step_m": 0.25,    # the end wall follows the curve at this pitch along the edge
    "vault_chord_note_tol_m": 0.05,   # the footprint and the vault's chord differ by more than this: noted
    "vault_end_parallel_deg": 20.0,   # a drawn wall within this angle of an outline edge stands along it (it closes the end)
    "vault_end_opening_margin_m": 0.30,  # an end wall keeps this far from a drawn door or window (beside its width)
    "vault_notch_margin_m": 0.35,     # an open area within the overhang and this much of the outline's edge (a wall's thickness) is a notch
    "vault_end_wall_min_run_m": 0.30,    # an end wall run shorter than this is a sliver and not built
    "vault_end_cover_behind_m": 0.6,     # pass 4 (B1): an end piece is dropped only when a drawn wall of the storey stands this far behind it, whole length, up to the underside
    "vault_raise_wall_min_h_m": 1.80,    # a drawn wall this high or higher under the roof is raised to the underside (a railing is not)
    "vault_end_confidence": 0.5,      # the confidence written on an end wall's inference
}


def vault_params() -> dict:
    """The thresholds of a vault's cut-outs and ends (``VAULT_BUILTIN`` over ``defaults.yaml``'s ``roof:`` block)."""
    out = dict(VAULT_BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        block = (yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("roof") or {}
        out.update({k: float(v) for k, v in block.items() if k in VAULT_BUILTIN})
    except (ImportError, OSError, ValueError, TypeError):
        pass
    return out


def roof_cutouts(building: dict, level: Optional[dict], outline: Sequence[Sequence[float]], min_m2: float) -> list[dict]:
    """The open areas of the roof's storey that lie under ``outline`` (pure; round S8, review B1): the outdoor spaces of that level
    (``site.outdoor_spaces``) that carry no cover or roof of their own and are no ``roof_only`` record. Each is
    ``{"id", "kind", "level_id", "polygon" (clipped to the outline), "area_m2", "share_under", "evidence"}``; an area with less than
    ``min_m2`` under the outline is left out (a sliver). A roof is never built over the terraces of its own storey."""
    if level is None or len(outline) < 3:
        return []
    from shapely.geometry import Polygon

    full = Polygon(outline).buffer(0)
    out = []
    for s in (building.get("site") or {}).get("outdoor_spaces") or []:
        if not isinstance(s, dict) or s.get("roof_only") or str(s.get("level_id")) != str(level.get("id")):
            continue
        if s.get("cover") or s.get("roof") or len(s.get("polygon") or []) < 3:
            continue
        sp = Polygon([tuple(p[:2]) for p in s["polygon"]]).buffer(0)
        part = sp.intersection(full)
        if part.is_empty or sp.area <= 0.0:
            continue
        geoms = [g for g in getattr(part, "geoms", [part]) if g.geom_type == "Polygon" and g.area >= min_m2]
        for k, g in enumerate(sorted(geoms, key=lambda q: -q.area)):
            out.append({"id": str(s.get("id")) + (f"_{k + 1}" if k else ""), "kind": str(s.get("kind") or "terrace"),
                        "level_id": str(level.get("id")),
                        "polygon": [[round(x, 4), round(y, 4)] for x, y in list(g.exterior.coords)[:-1]],
                        "area_m2": round(g.area, 3), "share_under": round(g.area / sp.area, 3),
                        "evidence": list(s.get("evidence") or [])[:3]})
    return out


def cut_outline(outline: Sequence[Sequence[float]], cutouts: Sequence[dict], reach: float = 0.0
                ) -> tuple[list, list[dict], list[str]]:
    """``(outline, holes, notes)``: ``outline`` less the cut-outs (pure). A cut-out that reaches the outline, or stands within
    ``reach`` of it (the overhang: the band over the facade, round S8 pass 2, B1), is a notch: it is cut before the outline is
    grown, so no strip of roof stays over its outer side; one further inside is a hole (its record, kept for ``roof.openings``);
    when the cuts split the outline the largest part is kept and the loss noted."""
    from shapely.affinity import translate
    from shapely.geometry import MultiPoint, Polygon
    from shapely.ops import nearest_points, unary_union

    full = Polygon(outline).buffer(0)
    notches, holes = [], []
    for c in cutouts:
        poly = Polygon([tuple(p) for p in c["polygon"]]).buffer(0)
        gap = poly.distance(full.exterior) if full.buffer(-1e-3).contains(poly) else 0.0
        if gap > reach:
            holes.append((c, poly))
            continue
        if gap > 0.0:                                          # sweep it to every edge of the outline within reach: no strip of roof stays outside it
            from shapely.geometry import LineString

            ring = list(full.exterior.coords)
            base = poly
            for e0, e1 in zip(ring, ring[1:]):
                edge = LineString([e0, e1])
                if base.distance(edge) > reach or base.distance(edge) <= 0.0:
                    continue
                a, b = nearest_points(base, edge)
                d = (b.x - a.x, b.y - a.y)
                n = math.hypot(*d) or 1.0
                moved = translate(base, d[0] + d[0] / n * 1e-3, d[1] + d[1] / n * 1e-3)
                poly = poly.union(MultiPoint(list(base.exterior.coords) + list(moved.exterior.coords)).convex_hull).buffer(0)
        notches.append((c, poly))
    notes: list[str] = []
    res = full.difference(unary_union([p for _c, p in notches])) if notches else full
    if res.geom_type == "MultiPolygon":
        parts = sorted(res.geoms, key=lambda g: -g.area)
        lost = sum(g.area for g in parts[1:])
        notes.append(f"the open areas split the roof's outline in {len(parts)} parts: the largest is kept ({lost:.1f} m2 not roofed)")
        res = parts[0]
    ring = geom2d.ccw([tuple(q) for q in list(res.exterior.coords)[:-1]])
    ring = geom2d._drop_collinear(ring, 1e-7) if len(ring) > 3 else ring
    return ring, [c for c, _p in holes], notes


def _wall_close(pt, walls, direction, extra, prm) -> bool:
    """True when a drawn wall stands along ``direction`` within ``extra`` + its thickness (and its half) of ``pt`` (pure)."""
    cos_min = math.cos(math.radians(prm["vault_end_parallel_deg"]))
    for w in walls:
        (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
        length = math.hypot(x1 - x0, y1 - y0)
        if length < 1e-6:
            continue
        if abs(((x1 - x0) * direction[0] + (y1 - y0) * direction[1]) / length) < cos_min:
            continue
        # the wall closes the end where it stands: ``pt`` must lie along its length (a wall's end does not close the stretch beyond it)
        along = ((pt[0] - x0) * (x1 - x0) + (pt[1] - y0) * (y1 - y0)) / length
        if -0.05 <= along <= length + 0.05 and G.point_segment_distance(pt, (x0, y0), (x1, y1)) <= extra + float(w.get("thickness") or 0.2):
            return True
    return False


def _opening_rays(outer, openings, walls, overhang, prm) -> list:
    """The outward ray of every drawn opening of the roof storey (pure; round S8 pass 3, S1): ``[(centre, end, half_width)]``, from the
    opening's centre along its wall's normal to the roof outline's boundary on the side that reaches it first (the facade's own side);
    an opening that stands outside the outline, or whose wall is not known, gets a short stub (the overhang) both ways."""
    from shapely.geometry import LineString, Point, Polygon

    poly = Polygon([tuple(q[:2]) for q in outer])
    by_id = {w.get("id"): w for w in walls}
    out = []
    for o in openings:
        c = o.get("center")
        if not c:
            continue
        c = (float(c[0]), float(c[1]))
        half = float(o.get("width") or 1.0) / 2.0 + prm["vault_end_opening_margin_m"]
        w = by_id.get(o.get("wall_id"))
        if not w:
            out.append((c, c, half))
            continue
        (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln < 1e-6:
            out.append((c, c, half))
            continue
        n = (-(y1 - y0) / ln, (x1 - x0) / ln)
        far = max(poly.bounds[2] - poly.bounds[0], poly.bounds[3] - poly.bounds[1]) * 2.0 + 10.0
        dist = []
        for sgn in (1.0, -1.0):
            ray = LineString([c, (c[0] + sgn * n[0] * far, c[1] + sgn * n[1] * far)])
            hit = ray.intersection(poly.boundary)
            d = ray.project(hit.centroid) if not hit.is_empty and poly.contains(Point(c)) else None
            if d is not None:
                # the nearest crossing of the boundary
                parts = list(getattr(hit, "geoms", [hit]))
                d = min(ray.project(pp) for pp in parts)
            dist.append((d, sgn))
        known = [(d, sgn) for d, sgn in dist if d is not None]
        if not known:
            for sgn in (1.0, -1.0):
                out.append((c, (c[0] + sgn * n[0] * overhang, c[1] + sgn * n[1] * overhang), half))
            continue
        d, sgn = min(known)
        out.append((c, (c[0] + sgn * n[0] * d, c[1] + sgn * n[1] * d), half))
    return out


def _on_opening_ray(pt, rays) -> bool:
    """True when ``pt`` lies within an opening's half width (and margin) of its outward ray (pure)."""
    return any(G.point_segment_distance(pt, c, e) <= half for c, e, half in rays)


def _drop_covered_pieces(runs: list, walls: Sequence[dict], floor_z: float, overhang: float, prm: dict, skipped: list) -> list:
    """The end pieces that close nothing new (pure; pass 4, B1): an ``end`` piece is dropped only when a drawn wall of the storey stands
    behind it along its whole length, within ``vault_end_cover_behind_m`` (and its thickness) of the end line (the outline moved in by the overhang), parallel to it and
    reaching the roof's underside there. A piece across a span of the end that no such wall covers is never dropped, whatever its
    length or whether its ends meet a wall. Dropped pieces are appended to ``skipped`` as ``{"id", "length", "reason"}``."""
    cos_min = math.cos(math.radians(prm["vault_end_parallel_deg"]))
    reach = prm["vault_end_cover_behind_m"]
    out = []
    for r in runs:
        if r["kind"] != "end" or not walls:
            out.append(r)
            continue
        px, py = r["path"][0][0], r["path"][0][1]
        qx, qy = r["path"][-1][0], r["path"][-1][1]
        ln = math.hypot(qx - px, qy - py) or 1.0
        d = ((qx - px) / ln, (qy - py) / ln)
        cover = []
        for w in walls:
            (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
            wl = math.hypot(x1 - x0, y1 - y0)
            if wl < 1e-6 or abs(((x1 - x0) * d[0] + (y1 - y0) * d[1]) / wl) < cos_min:
                continue
            cover.append((tuple(w["start"][:2]), tuple(w["end"][:2]), float(w.get("thickness") or 0.2), floor_z + float(w.get("height") or 0.0)))
        def stands_behind(pt, a, b2, t, top):
            wl = math.hypot(b2[0] - a[0], b2[1] - a[1])
            along = ((pt[0] - a[0]) * (b2[0] - a[0]) + (pt[1] - a[1]) * (b2[1] - a[1])) / wl     # the wall's end covers nothing beyond it
            return -0.05 <= along <= wl + 0.05 and G.point_segment_distance(pt[:2], a, b2) <= reach + t and top >= pt[2] - 0.05

        covered = all(any(stands_behind(pt, a, b2, t, top) for a, b2, t, top in cover) for pt in r["path"]) if cover else False
        if covered:
            skipped.append({"id": r["id"], "length": r["length"],
                            "reason": "a drawn wall of the storey stands behind it along its whole length up to the underside"})
        else:
            out.append(r)
    return out


def _refine_points(model: dict, pts: list, ok) -> list:
    """``pts`` (``[(x, y, underside z)]`` along an edge) with, between two samples where ``ok(pt)`` changes, the last point that is still
    ``ok`` found by bisection (pure; pass 5, B1): an end run then reaches the springing, a drawn wall or an opening's margin and not
    only the last sample before it (the 0.25 m step leaves no wedge open)."""
    out = [pts[0]] if pts else []
    for a, b in zip(pts, pts[1:]):
        if ok(a) != ok(b):
            lo, hi = (a, b) if ok(a) else (b, a)                  # lo: ok, hi: not ok
            for _ in range(24):
                m = ((lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0)
                try:
                    pm = (m[0], m[1], underside_z(model, m[0], m[1]))
                except (KeyError, TypeError, ValueError):
                    break
                lo, hi = (pm, hi) if ok(pm) else (lo, pm)
            out.append(lo)
        out.append(b)
    return out


def vault_end_walls(model: dict, floor_z: float, params: Optional[dict] = None, walls: Optional[Sequence[dict]] = None,
                    openings: Optional[Sequence[dict]] = None, skipped: Optional[list] = None) -> list[dict]:
    """The closed ends of a vault (pure; round S8, review B2, pass 2 B1): along the edges of the roof's outline (its boundary less
    the cut-outs of the storey's open areas) the wall from the storey's floor (``floor_z``) up to the roof's underside,
    ``vault_end_wall_t_m`` thick, standing on the line of the outline's edge moved in by the overhang. It is built only where the
    drawings leave the end open: where a drawn wall of the storey (``walls``: its walls, any height) stands along the edge within the
    overhang and its thickness, that wall closes the end, and where it stands lower than the underside it is raised to it (kind
    ``raised``, the drawn height kept, ``vault_raise_wall_min_h_m``); no end wall crosses the outward ray of a drawn door or window
    (``openings``: from its centre along its wall's normal to the outline, its half width and ``vault_end_opening_margin_m`` to each side)
    and none on the edge of an open area (a terrace is open to the sky, its edge is a drawn wall or a railing). An edge along which the underside is
    constant (``vault_springing_flat_tol_m``: a springing line) gets none only where the skin's own edge (the outline's edge) stands within
    ``vault_end_wall_toe_m`` of the floor (listed in ``skipped``); otherwise its low board is built, and a drawn wall closes it where one stands
    (pass 6, S1). The end face is closed down to the springing (pass 5, B1): an edge on which the underside varies has no
    minimum height, a run follows the underside to where it stands
    ``vault_end_wall_toe_m`` over the floor, and to a drawn wall's end (found between two samples by bisection, so the last
    ``vault_end_wall_step_m`` is not left open); a run shorter than ``vault_end_wall_min_run_m`` is a sliver and gets none. A piece is dropped (and listed in ``skipped``) only when a drawn wall of the storey stands behind it along its whole length up
    to the underside (``_drop_covered_pieces``); a piece across a span nothing covers is never dropped, whatever its length. Each run is ``{"id", "kind": "end"|"raised", "path": [(x, y, z_top)], "z0", "t",
    "inset", "normal", "length", "max_h", "wall_id"}``."""
    prm = dict(vault_params(), **(params or {}))
    t, toe, step = prm["vault_end_wall_t_m"], prm["vault_end_wall_toe_m"], prm["vault_end_wall_step_m"]
    if model.get("type") != "vault" or not model.get("equations"):
        return []
    walls = [w for w in walls or [] if w.get("start") and w.get("end")]
    openings = list(openings or [])
    outer = geom2d.ccw(model["outline"])
    holes = [o["polygon"] for o in model.get("openings") or []]
    cut_polys = [c["polygon"] for c in model.get("cutouts") or []]
    overhang = float(model.get("overhang") or 0.0)
    rays = _opening_rays(outer, openings, walls, overhang, prm)
    runs = []
    n = 0

    def add(kind, run, z0, thick, inset, normal, wall_id=None):
        nonlocal n
        n += 1
        runs.append({"id": f"vault_end_{n}", "kind": kind,
                     "path": [(round(a, 4), round(b, 4), round(c, 4)) for a, b, c in run], "z0": float(z0), "t": thick,
                     "inset": round(inset, 3), "normal": normal,
                     "length": round(G.distance(run[0][:2], run[-1][:2]), 3),
                     "max_h": round(max(c for _a, _b, c in run) - z0, 3), "wall_id": wall_id})

    for p, q in geom2d.region_boundary(outer, holes):
        length = G.distance(p, q)
        if length < 1e-6:
            continue
        mid = ((p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0)
        if any(G.point_segment_distance(mid, a, b) < 0.05 for poly in cut_polys for a, b in zip(poly, list(poly[1:]) + [poly[0]])):
            continue                                            # the edge of an open area: the drawn wall or railing there is all
        ux, uy = (q[0] - p[0]) / length, (q[1] - p[1]) / length
        nx, ny = -uy, ux                                         # the region is on the left of a boundary edge: the way in
        k = max(1, int(math.ceil(length / step)))
        pts = []
        for i in range(k + 1):
            x, y = p[0] + ux * length * i / k + nx * overhang, p[1] + uy * length * i / k + ny * overhang
            pts.append((x, y, underside_z(model, x, y)))
        flat = max(c for _a, _b, c in pts) - min(c for _a, _b, c in pts) <= prm["vault_springing_flat_tol_m"]
        if flat:
            # a springing line (the underside is constant along the edge): nothing to close only where the skin's own edge, the outline's
            # edge, stands on the floor; otherwise the low board is built (that a facade stands there is never assumed: a drawn wall
            # closes it through ``_wall_close`` anyway)
            try:
                edge_z = underside_z(model, mid[0] + nx * 0.001, mid[1] + ny * 0.001)
            except (KeyError, TypeError, ValueError):
                edge_z = pts[0][2]
            if edge_z - floor_z <= toe:
                if skipped is not None:
                    skipped.append({"id": f"springing_edge_{len(skipped) + 1}", "length": round(length, 3),
                                    "reason": f"a springing line whose skin edge stands on the floor ({edge_z - floor_z:.3f} m over it, at most "
                                              f"{toe:.2f} m): the roof meets the floor there"})
                continue
        def open_here(pt):
            return pt[2] - floor_z >= toe - 1e-9 and not _wall_close(pt[:2], walls, (ux, uy), overhang, prm) \
                and not _on_opening_ray(pt[:2], rays)

        pts = _refine_points(model, pts, open_here)
        run: list = []
        for pt in pts + [None]:
            if pt is not None and open_here(pt):
                run.append(pt)
                continue
            if len(run) >= 2 and G.distance(run[0][:2], run[-1][:2]) >= prm["vault_end_wall_min_run_m"]:
                add("end", run, floor_z, t, overhang, (nx, ny))
            run = []
    # a drawn wall of the storey that stands along the outline's boundary and is lower than the roof's underside is raised to it
    from shapely.geometry import LineString, Point

    edges = [LineString(list(loop) + [loop[0]]) for loop in [outer] + [h for h in holes if len(h) >= 3]]
    for w in walls:
        h = float(w.get("height") or 0.0)
        if not w.get("exterior") or h < prm["vault_raise_wall_min_h_m"]:
            continue
        (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
        length = math.hypot(x1 - x0, y1 - y0)
        if length < 1e-6:
            continue
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        nx, ny = -uy, ux
        wt = float(w.get("thickness") or 0.2)
        k = max(1, int(math.ceil(length / step)))
        top = floor_z + h
        run = []
        for i in range(k + 1):
            x, y = x0 + ux * length * i / k, y0 + uy * length * i / k
            ok = False
            if edges and min(e.distance(Point(x, y)) for e in edges) <= overhang + wt:
                try:
                    z = underside_z(model, x, y) if covers(model, x, y) else None
                except (KeyError, TypeError, ValueError):
                    z = None
                ok = z is not None and z - top > 0.05
            if ok:
                run.append((x - nx * wt / 2.0, y - ny * wt / 2.0, z))
                continue
            if len(run) >= 2 and G.distance(run[0][:2], run[-1][:2]) >= prm["vault_end_wall_min_run_m"]:
                add("raised", run, top, wt, 0.0, (nx, ny), w.get("id"))
            run = []
        if len(run) >= 2 and G.distance(run[0][:2], run[-1][:2]) >= prm["vault_end_wall_min_run_m"]:
            add("raised", run, top, wt, 0.0, (nx, ny), w.get("id"))
    return _drop_covered_pieces(runs, walls, floor_z, overhang, prm, skipped if skipped is not None else [])


def end_wall_solid(runs: Sequence[dict]) -> tuple[list, list]:
    """``(verts, faces)`` of the end walls: per run a prism, the outer face on the path, the inner face ``t`` further in (pure)."""
    verts: list = []
    faces: list = []
    for r in runs:
        nx, ny = r["normal"]
        t, z0 = r["t"], r["z0"]
        base = len(verts)
        for x, y, z in r["path"]:
            verts += [(x, y, z0), (x, y, z), (x + nx * t, y + ny * t, z0), (x + nx * t, y + ny * t, z)]
        m = len(r["path"])
        for i in range(m - 1):
            a, b = base + 4 * i, base + 4 * (i + 1)
            faces += [[a, b, b + 1, a + 1], [a + 2, a + 3, b + 3, b + 2], [a + 1, b + 1, b + 3, a + 3]]
        e = base + 4 * (m - 1)
        faces += [[base, base + 1, base + 3, base + 2], [e, e + 2, e + 3, e + 1]]
    return verts, faces


def vault_axis(rect: dict, span_axis: Optional[str]) -> tuple[tuple[float, float], str]:
    """``(unit vector the vault spans along, how it was chosen)``: the drawn span axis (x or y, snapped to the
    footprint's rectangle axis nearest to it when the footprint is turned), else the rectangle's shorter side."""
    u, v = rect["u"], rect["v"]
    if span_axis in ("x", "y"):
        want = (1.0, 0.0) if span_axis == "x" else (0.0, 1.0)
        best = max((u, v), key=lambda d: abs(d[0] * want[0] + d[1] * want[1]))
        if abs(best[0] * want[0] + best[1] * want[1]) >= 0.9999:
            return want, f"the drawn span axis {span_axis}"
        sign = 1.0 if best[0] * want[0] + best[1] * want[1] >= 0 else -1.0
        return (best[0] * sign, best[1] * sign), (f"the drawn span axis {span_axis}, turned onto the footprint's axis "
                                                  f"nearest to it")
    return v, "the shorter side of the footprint (the drawings do not say which way the vault spans)"


def vault_planes(profile: Sequence[Sequence[float]], axis: tuple[float, float], centre_s: float) -> list[Plane]:
    """The planes of a vault's facets: segment ``k`` of the profile ``[(u, z)]`` (``u`` from the chord's centre, which
    stands at ``centre_s`` along ``axis``) is ``z = z_k + m (s - centre_s - u_k)`` with ``s = x ax + y ay``."""
    out = []
    for (u0, z0), (u1, z1) in zip(profile, profile[1:]):
        if u1 - u0 <= 1e-9:
            continue
        m = (z1 - z0) / (u1 - u0)
        out.append((m * axis[0], m * axis[1], z0 - m * (centre_s + u0)))
    return out


def vault_profile_eaves(prof: list, eaves: float) -> tuple:
    """``(profile, text)``: the vault's drawn profile with its lowest points at the eaves height the reader decided for and its apex kept (pure;
    review S13 pass 1 R3). An eaves at or above the apex less the tolerance is not built (the text says so)."""
    lo = min(z for _u, z in prof)
    hi = max(z for _u, z in prof)
    if eaves >= hi - EAVES_ELEVATION_TOL_M:
        return prof, (f"the elevations' eaves {eaves:.3f} m stand at the vault's apex {hi:.3f} m: not built, the drawn profile is kept")
    k = (hi - eaves) / (hi - lo)                       # the profile is squeezed toward its apex: the lowest points land on the eaves, the order of the heights holds
    out = [(u, hi - (hi - z) * k) for u, z in prof]
    return out, (f"the vault's eaves are {eaves:.3f} m (the reader decided for the elevations' mark over the drawn {lo:.3f} m); the profile is squeezed "
                 f"toward its apex, which stays at {hi:.3f} m")


def _derive_vault(roof: dict, building: dict) -> dict:
    """The derivation of a vault roof (round S8): the drawn profile (``roof["vault"]["profile"]``, ``roof_curve_segments``
    named segments, building z) spans along the drawn axis over the footprint, its chord's centre on the footprint's
    centre; every segment is a plane (the roof is the lowest plane everywhere: a convex roof for every wall, ceiling
    and mesh helper). Same record as ``_derive``."""
    vault = roof["vault"]
    assumed: list[dict] = []
    warnings: list[str] = []
    notes: list[str] = []
    prof = [(float(u), float(z)) for u, z in vault.get("profile") or []]
    ee = roof.get("eaves_from_elevation") if isinstance(roof.get("eaves_from_elevation"), dict) else None
    if ee and ee.get("decided") and _value(ee) is not None and prof:       # review S13 pass 1 R3: only a decided spring changes a drawn vault
        prof, eaves_text = vault_profile_eaves(prof, float(_value(ee)))
        notes.append(eaves_text)
        if "not built" not in eaves_text:
            assumed.append({"field": "eaves_from_elevation", "value": round(float(_value(ee)), 3), "reason": eaves_text})
    level = over_level(roof, building)
    overhang = _value(roof.get("overhang"))
    overhang_assumed = overhang is None or _is_assumed(roof.get("overhang"))
    if overhang is None:
        overhang = DEFAULTS["overhang"]
    fit = vault_fit(roof, building, level) if vault.get("overhang_from_chord") else None
    if fit is not None:
        # the walls the roof stands on are read in the pipeline's later stages too (closed outlines, completed walls): the
        # overhang is fitted again to the walls of the build, so the chord lands on the outer faces
        overhang, overhang_assumed = fit["overhang"], False
        notes.append(f"the overhang {fit['overhang']:.2f} m puts the chord {vault['chord_m']:.2f} m on the walls' outer extent "
                     f"{fit['extent']:.2f} m along {fit['axis']} ({', '.join(fit['levels'])})")
    outline = _vault_outline(roof, building, level, overhang, overhang_assumed, assumed, notes,
                             fit["levels"] if fit is not None else None)
    if len(prof) < 3 or len(outline) < 3:
        return {"planes": [], "equations": [], "outline": outline, "eaves_z": None, "ridge_z": None, "pitches": [],
                "assumed": assumed, "warnings": ["a vault roof with no profile or no outline: no roof"], "notes": notes,
                "_ctx": {"fit": None}}
    rect = geom2d.oriented_rectangle(outline)           # the rectangle and the centre come from the whole footprint, before the cuts
    full_outline = outline
    prm = vault_params()
    cutouts = roof_cutouts(building, level, outline, prm["roof_cutout_min_m2"])
    cut_holes: list = []
    if cutouts:
        outline, cut_holes, cut_notes = cut_outline(outline, cutouts, overhang + prm["vault_notch_margin_m"])
        notes.extend(cut_notes)
        notes.append("the roof is cut by the open areas of its storey: " + ", ".join(
            f"{c['id']} ({c['kind']}, {c['area_m2']:.1f} m2, {round(100 * c['share_under'])} % of it under the vault)" for c in cutouts))
        assumed.append({"field": "roof_cutouts", "value": [{"id": c["id"], "kind": c["kind"], "area_m2": c["area_m2"]} for c in cutouts],
                        "reason": "a roof is not built over the open terraces of its own storey: the outline is cut by "
                                  "site.outdoor_spaces of the roof's level that carry no cover"})
    axis, how = vault_axis(rect, vault.get("span_axis"))
    if not vault.get("span_axis"):
        assumed.append({"field": "vault_span_axis", "value": [round(axis[0], 4), round(axis[1], 4)],
                        "reason": f"the drawings do not say which way the vault spans: {how}"})
    elif "turned" in how:
        notes.append(how)
    cs = rect["center"][0] * axis[0] + rect["center"][1] * axis[1]
    eqs = vault_planes(prof, axis, cs)
    names = [f"vault_segment_{k + 1}" for k in range(len(eqs))]
    planes = planes_from_equations(eqs, outline, names)
    s_vals = [x * axis[0] + y * axis[1] for x, y in full_outline]
    ext = (min(s_vals) - cs, max(s_vals) - cs)
    chord = (prof[0][0], prof[-1][0])
    tol_c = prm["vault_chord_note_tol_m"]
    if ext[0] < chord[0] - tol_c or ext[1] > chord[1] + tol_c:
        notes.append(f"the footprint ({ext[0]:.2f} to {ext[1]:.2f} m from its centre along the span) reaches beyond the "
                     f"vault's chord ({chord[0]:.2f} to {chord[1]:.2f} m): the end segments run on")
    elif ext[0] > chord[0] + tol_c or ext[1] < chord[1] - tol_c:
        notes.append(f"the footprint ({ext[0]:.2f} to {ext[1]:.2f} m from its centre along the span) is narrower than the "
                     f"vault's chord ({chord[0]:.2f} to {chord[1]:.2f} m): the vault is cut at the outline")
    top = max((plane_z(eq, x, y) for eq, poly in zip(eqs, _region_polygons(eqs, outline)) for x, y in poly),
              default=max(z for _u, z in prof))
    low = min((plane_z(eq, x, y) for eq, poly in zip(eqs, _region_polygons(eqs, outline)) for x, y in poly),
              default=min(z for _u, z in prof))
    slope = [slope_aspect(eq)[0] for eq in eqs]
    assumed.append({"field": "vault_registration", "value": round(cs, 4),
                    "reason": "the chord's centre stands on the footprint's centre along the span axis (the drawings' "
                              "registration of the section onto the plan is not used)"})
    return {"planes": planes, "equations": eqs, "outline": outline, "eaves_z": low, "ridge_z": top,
            "pitches": [max(slope)] if slope else [], "assumed": assumed, "warnings": warnings, "notes": notes,
            "cutouts": cutouts, "openings": [{"id": f"cut_{c['id']}", "kind": "terrace", "room_id": None, "polygon": c["polygon"],
                                              "note": "an open area of the roof's storey (site.outdoor_spaces)"} for c in cut_holes],
            "overhang": overhang,
            "vault": {"axis": [round(axis[0], 6), round(axis[1], 6)], "centre_s": round(cs, 4), "axis_how": how,
                      "chord": [round(chord[0], 3), round(chord[1], 3)], "extent": [round(ext[0], 3), round(ext[1], 3)]},
            "_ctx": {"fit": None, "rect": rect, "rtype": "vault", "ridge_source": "vault profile", "turned": False,
                     "layout": False, "pitch": None, "why_fixed": "a vault is the drawn profile"}}


def derive(roof: dict, building: dict) -> dict:
    """The derivation behind ``planes_for``: ``{"planes": [...], "equations": [(a, b, c)], "outline",
    "eaves_z", "ridge_z", "pitches", "assumed": [{"field", "value", "reason"}], "warnings", "notes",
    "section_fit", "follows_section"}``. ``ridge_z`` is the highest point of the built planes. The derived roof
    then follows its drawn section (``follow_section``, 26 Oct 2026). 28 Nov 2026 (round 5b2, ROOFSEC2-2): R07 g's
    listing of a verdict on the drawn heights (one roof over several drawn roofs, a misread ridge mark) is written after
    the section fit, with the values actually built (``r07g_listing``). 28 Nov 2026 (round 5b3, C6): so is its pitch
    conflict (the drawn heights win, the written pitch wins, a ridge mark under the storey's ceiling). 29 Nov 2026
    (round 5b5): a registered section that disagrees with the ridge mark is listed beside it as an open point (both
    heights, the candidate the section fits), never a change of the roof. 30 Nov 2026: the elevations' eaves
    (``elevation_eaves``) where the roof has no drawn eaves height; a disagreement with a drawn one is listed."""
    if roof.get("type") == "vault" and isinstance(roof.get("vault"), dict):
        return _derive_vault(roof, building)         # round S8: a curved roof is the drawn profile, not a pitch
    roof, eaves_note = elevation_eaves(roof)
    base = _derive(roof, building)
    refused = None
    if base.get("parts") and (base.get("_ctx") or {}).get("layout"):
        refused = parts_ceiling_clash(base, roof, building)
        if refused is not None:
            roof = dict(roof, **{SINGLE_ROOF_KEY: True})     # every derivation below (follow_section's too): one roof
            base = _derive(roof, building)
    ctx = base.get("_ctx") or {}
    found = [x for x in (ctx.get("r07g_open"), ctx.get("r07g")) if x]
    out = follow_section(roof, building, base)
    if refused is not None:
        text = (f"the {refused['parts']}-part roof over the outline is not built: the level {refused['level_id']} under "
                f"it needs a sloped ceiling (its flat ceiling at {refused['flat']:.2f} m would cross the parts' underside "
                f"at {refused['underside']:.2f} m), which the build makes only under one roof: one roof over the "
                f"outline's rectangle is built instead (ridge {out['ridge_z']:.2f} m, the parts' {refused['ridge']:.2f} "
                f"m); review it (UL582)")
        out["warnings"] = list(out.get("warnings") or []) + [text]
        out["parts_refused"] = dict(refused, built_ridge=round(float(out["ridge_z"]), 3), reason=text)
    for r07g in found:
        text = r07g_listing(r07g, out)
        value = {"multi_part": "multi_part_roof", "ridge_mark_open": "ridge_mark_open"}.get(r07g["kind"], "pitch")
        out["warnings"] = list(out.get("warnings") or []) + [text]
        out["assumed"] = list(out.get("assumed") or []) + [{"field": "conflict", "value": value, "reason": text}]
    if eaves_note is not None:
        out["warnings"] = list(out.get("warnings") or []) + [eaves_note["reason"]]
        out["assumed"] = list(out.get("assumed") or []) + [eaves_note]
    return out


def r07g_listing(r07g: dict, built: dict) -> str:
    """The text of R07 g's verdict with the roof as built (pure)."""
    pb = (built.get("pitches") or [None])[0]
    bz = f"eaves {built.get('eaves_z'):.3f} m, ridge {built.get('ridge_z'):.3f} m" + \
        (f", pitch {pb:.1f} degrees" if pb is not None else "")
    if r07g["kind"] == "ridge_mark_open":
        # 29 Nov 2026 (round 5b5): the predict-and-compare verdict, listed only: the drawn mark and eaves are built
        what = (f"the written pitch {r07g['written']:.1f} degrees from the drawn eaves" if r07g.get("pick") == "written"
                else "its own eaves and peak only")
        miss = "; ".join((r07g.get("misfit") or [])[:2])
        kept = abs(float(built["ridge_z"]) - r07g["mark"]) <= SECTION_TOL
        how = ("the drawn mark and eaves are built" if kept else
               "the roof is built by the pitch rules (not by the section), the mark itself is not")
        return (f"open point: the roof plan's ridge mark {r07g['mark']:.3f} m against the drawn section's peak "
                f"{r07g['section_peak']:.3f} m (cut along its registered cut line): the section fits {what}, not the "
                f"mark" + (f" ({miss})" if miss else "") + f"; the section changes nothing: {how} ({bz}); the "
                f"architect and the user decide (R07 g)")
    if r07g["kind"] == "pitch":
        # 28 Nov 2026 (round 5b3, C6): the pitch conflict with the roof as built
        w, pd, e0, r0 = r07g["written"], r07g["p_d"], r07g["eaves"], r07g["ridge"]
        what = (f"the written pitch {w:.1f} degrees against the drawn eaves {e0:.3f} m and ridge {r0:.3f} m, which give "
                f"{pd:.1f} degrees over the roof's half width {r07g['span']:.2f} m")
        if r07g.get("case") == "storey":
            return (f"conflict: {what} (under the {r07g['low']:.0f} degrees a {r07g['covering']} {r07g['rtype']} roof "
                    f"needs); with the drawn ridge the written pitch would put the eaves at {r07g['low_eaves']:.3f} m, "
                    f"under the full storey {r07g['storey']}'s ceiling ({r07g['storey_top']:.3f} m), which the drawn "
                    f"eaves confirm: the ridge mark is the wrong reading (another roof part, a chimney or a vent top); "
                    f"the written pitch and the drawn eaves are kept; built {bz} (R07 g)")
        if r07g.get("case") == "pitch_wins":
            return (f"conflict: {what} (under the {r07g['low']:.0f} degrees a {r07g['covering']} {r07g['rtype']} roof "
                    f"needs): the written pitch wins with the drawn ridge; built {bz} (R07 g)")
        return f"conflict: {what}: the drawn heights win (vector geometry over text); built {bz} (R07 g)"
    return (f"one roof over several drawn roofs (multi-part roofs not built): the written pitch {r07g['written']:.1f} "
            f"degrees and the drawn eaves {r07g['eaves']:.3f} m / ridge {r07g['ridge']:.3f} m give "
            f"{r07g['p_d']:.1f} degrees over this one roof's span, but {r07g['why']}: the span is the wrong reading, "
            f"not the ridge or the pitch; the one roof built keeps the drawn heights ({bz}) (R07 g)")


def _derive(roof: dict, building: dict, pitch: Optional[float] = None, turn: bool = False) -> dict:
    """One derivation of the roof (``derive``). ``pitch`` replaces the pitch the drawn section may set (the pitch of a
    gable, hip or shed, the upper pitch of a mansard or gambrel without section tiers); ``turn`` turns a ridge
    direction no ridge line draws by 90 degrees. The private ``_ctx`` says what ``follow_section`` may change."""
    rtype = str(roof.get("type") or "other")
    assumed: list[dict] = []
    warnings: list[str] = []
    notes: list[str] = []
    level = over_level(roof, building)
    floor_z = float(level["elevation"]) if level else 0.0
    if not roof.get("over_level_id"):
        assumed.append({"field": "over_level_id", "value": level["id"] if level else None,
                        "reason": "not given: the roof covers the highest level"})

    overhang = _value(roof.get("overhang"))
    overhang_assumed = overhang is None or _is_assumed(roof.get("overhang"))
    if overhang is None:
        overhang = 0.0 if rtype == "flat" else DEFAULTS["overhang"]

    outline = geom2d.ccw(roof.get("outline") or [])
    if len(outline) < 3:
        walls = [w for w in building.get("walls") or [] if level and w.get("level_id") == level["id"]]
        wall_line, method = geom2d.wall_outline(walls)
        if len(wall_line) < 3:
            return {"planes": [], "equations": [], "outline": [], "eaves_z": None, "ridge_z": None, "pitches": [],
                    "assumed": assumed, "warnings": ["no roof outline and no walls under the roof: no roof"],
                    "notes": notes, "_ctx": {"fit": None}}
        # The walls' own outline grown by the overhang (review #26: an L-shaped level keeps its notch open; the
        # planes are derived on the enclosing rectangle and cut to it, listed as outline_rectangle below).
        # 26 Oct 2026 (user: "why there is that many rain gutters in real06"): a pitched roof's eaves run straight
        # past the shallow jogs of the facade (piers, pilasters, shallow recesses): they are closed first, so the
        # gutter is one line per facade, not one per pier (real06: 70 outline points, 27 gutters, 20 downpipes)
        closed = 0
        if rtype != "flat":
            wall_line, closed = geom2d.close_jogs(wall_line, EAVES_JOG_MAX_M,
                                                  inward_max=max(0.0, overhang - EAVES_MIN_COVER_M))
        outline = geom2d.ccw(geom2d.offset_polygon(wall_line, -overhang) if overhang > 0 else wall_line)
        from wenart.blender import party_eaves as PE   # 12 Nov 2026 (R46): no eaves over a party side
        outline, cut_notes = PE.clip(outline, building, level["id"] if level else None)
        notes.extend(cut_notes)
        assumed.append({"field": "outline", "value": [[round(x, 4), round(y, 4)] for x, y in outline],
                        "reason": f"no roof outline drawn: the walls' outline ({method}) grown by the "
                                  f"{'assumed ' if overhang_assumed else ''}overhang {overhang:.2f} m"
                                  + (f"; {closed} facade jog(s) shallower than {EAVES_JOG_MAX_M:.2f} m closed "
                                     f"under the eaves (one eaves line per facade)" if closed else "")})
        overhang_used = True
    else:
        overhang_used = False
    rect = geom2d.oriented_rectangle(outline)
    # 27 Oct 2026 (real06's roof plan: the hip roof reaches over the balcony): a drawn hip outline that is no rectangle
    # but runs along two square axes is built as the hip roof of every eaves edge (``hip_parts``); its ridge rises over
    # the widest part of it (the largest square that fits), not over the enclosing rectangle
    axis_u = rect["u"]
    # round 5c-A (A3 a): a multi-part gable roof; review D2: not where the level under it needs a sloped ceiling
    multi = rtype in ("gable", "other") and rect["fill"] < 0.98 and not roof.get(SINGLE_ROOF_KEY)
    if ((rtype == "hip" and not overhang_used) or multi) and rect["fill"] < 0.98 \
            and not orthogonal_outline(outline, axis_u):
        # the smallest enclosing rectangle of an L may lie along its hull's diagonal: the longest edge gives the axes
        p, q = geom2d.longest_edge(outline)
        n = G.distance(p, q)
        if n > 1e-9 and orthogonal_outline(outline, ((q[0] - p[0]) / n, (q[1] - p[1]) / n)):
            axis_u = geom2d._axis_tidy(((q[0] - p[0]) / n, (q[1] - p[1]) / n))
    rects = (maximal_rectangles(outline, axis_u) if rtype == "hip" and not overhang_used and rect["fill"] < 0.98
             and orthogonal_outline(outline, axis_u) else [])
    # 30 Nov 2026 (round 5c-A, A3 a, lesson UL572): one pitched roof per part of a clearly multi-part outline
    layout = multi_part_layout(outline, axis_u, roof.get("ridge_lines") or []) if multi else None
    if not layout and rtype in ("gable", "hip") and rect["fill"] >= 0.98 and roof.get("hip_ends"):
        layout = end_layout(rect, roof)            # round 5c-A (A3 c): the ends the roof plan draws hipped
    if layout:
        rects = [part["frame"] for part in layout]
    stepped = 0 < len(rects) <= HIP_PARTS["max_parts"]
    if rtype not in ("flat",) and rect["fill"] < 0.98 and not stepped:
        assumed.append({"field": "outline_rectangle", "value": round(rect["fill"], 3),
                        "reason": f"the {len(outline)}-point outline is not a rectangle: the {rtype} planes are "
                                  f"derived on its smallest enclosing rectangle and cut to the outline"
                                  + (f" (its {len(rects)} maximal rectangles are more than "
                                     f"{HIP_PARTS['max_parts']})" if rects else "")})

    pitches = [_value(p) for p in roof.get("pitches_deg") or []]
    pitches = [p for p in pitches if p is not None]
    eaves = _value(roof.get("eaves_height"))
    ridge = _value(roof.get("ridge_height"))
    knee = _value(roof.get("knee_wall"))
    axis0 = _ridge_axis(rect, roof)
    turn = turn and axis0[5] != "ridge_lines" and not stepped     # a drawn ridge line is never turned
    r, across, half_along, half_across, ridge_half, ridge_source = _turned(axis0) if turn else axis0
    fit = "pitch" if rtype in ("gable", "hip", "other", "shed") else None
    # the ridge of a stepped hip roof rises over its widest part: half the shorter side of its largest square fit
    rise_half = max(min(q[1] - q[0], q[3] - q[2]) / 2.0 for q in rects) if stepped else half_across
    if layout:                                   # each part's ridge over its own half width (its ridge axis)
        rise_half = max(((pt["frame"][3] - pt["frame"][2]) if pt["axis"] == "s" else
                         (pt["frame"][1] - pt["frame"][0])) / 2.0 for pt in layout)

    # 27 Nov 2026 (audit fix round 5b, R07 g): a written pitch against the drawn eaves and ridge (module constants).
    # 28 Nov 2026 (fix-up, SECTIONS-1/-2: the rule threw away drawn ridges and rafters for a text pitch spread over the
    # outline's rectangle): the drawings are asked first: when the section's own rafters agree with the written pitch,
    # or the roof plan's ridge mark and the section's ridge agree, the one roof's span is the wrong reading (one roof
    # over several drawn roofs), never the ridge or the pitch: the drawn eaves and ridge stay, listed; a pitch from the
    # heights is taken over the rectangle only when the outline fills it (the roof the builder makes; round 5b5)
    eaves_from_pitch = False
    ridge_wrong = False
    r07g = None
    r07g_open = None
    p_w = written_pitch(roof)
    if p_w is not None and pitch is None and rtype in ("gable", "hip") and eaves is not None and ridge is not None \
            and not _is_assumed(roof.get("eaves_height")) and not _is_assumed(roof.get("ridge_height")) \
            and rise_half > 0 and ridge > eaves:
        ev = drawn_roof_evidence(roof)
        # 28 Nov 2026 (round 5b2, ROOFSEC2-1/-2): only the eaves-side rafters vote, on both sides of the peak; a profile
        # that is not one roof surface leaves the span unknown
        agree_slope = list(ev["rafters"]) if ev["rafters"] and all(abs(a - p_w) <= PITCH_AGREE_DEG
                                                                    for a in ev["rafters"]) else []
        sec_agrees = bool(ev["side_pitches"]) and all(abs(a - p_w) <= PITCH_AGREE_DEG for a in ev["side_pitches"])
        marks_agree = ev["plan_ridge"] is not None and ev["section_ridge"] is not None and \
            abs(ev["plan_ridge"] - ev["section_ridge"]) <= RIDGE_MARKS_AGREE_M
        rect_ok = stepped or rect["fill"] >= 0.98
        one_roof = math.degrees(math.atan2(ridge - eaves, rise_half))       # the pitch the one roof built needs
        # 28 Nov 2026 (round 5b4, predict and compare; the user's coordinator: "no more threshold patches"): a section
        # registered to the plan is compared with the candidate roofs cut along its cut line (``section_judgement``):
        # the one that matches its drawn eaves, peak and rafters is named and the others are listed (round 5b5: listed
        # only, never built); a section that is not registered, crosses no part of this roof or matches no candidate
        # never calls the ridge mark wrong (listed)
        judge = section_judgement(roof, outline, rtype, r, eaves, ridge, p_w, ev)
        fitted = bool(judge and judge.get("pick"))
        if judge is None and ev["plan_ridge"] is not None and ev["section_ridge"] is not None:
            notes.append(f"the drawn section is not registered to the plan (no cut line found): it never calls the roof "
                         f"plan's ridge mark {ridge:.3f} m wrong (its peak {ev['section_ridge']:.3f} m) (R07 g)")
        elif judge is not None and not judge.get("crosses"):
            notes.append("the drawn section's cut line crosses no part of this roof: it judges nothing here (R07 g)")
        elif judge is not None and not fitted:
            notes.append("the drawn section matches none of this roof's candidates (" + "; ".join(
                f"{k}: {', '.join(v[:2])}" for k, v in (judge.get("misfit") or {}).items()) +
                "): another roof part or another reading; it judges nothing here (R07 g)")
        # the span the drawn heights are judged over: the roof's own half width where the outline fills its rectangle
        # (the roof the builder makes), else unknown; a profile that draws several roofs gives none. 29 Nov 2026 (round
        # 5b5, D2: the section part's half width paired with the mark's ridge made a false pitch conflict)
        if ev["surface"] is False:
            span = None                                # a profile that draws several roofs: the span is unknown
        else:
            span = rise_half if rect_ok else None
        p_d = math.degrees(math.atan2(ridge - eaves, span)) if span else None
        pick = judge.get("pick") if fitted else None
        # 29 Nov 2026 (round 5b5, the coordinator: "A section that disagrees with the plan's ridge mark never changes the
        # built roof"; D1, D3, D5): the drawn mark and the drawn eaves are built; the judgement lists the conflict with
        # both values, the candidate that fits and why the mark does not, as an open point for the architect and the
        # user. Two heights within RIDGE_MARKS_AGREE_M agree. It may act again only when it predicts with the roof
        # builder's own geometry (lesson UL561)
        if judge is not None and ev["plan_ridge"] is not None and pick in ("written", "section") \
                and judge.get("section_peak") is not None \
                and abs(judge["section_peak"] - ridge) > RIDGE_MARKS_AGREE_M:
            r07g_open = {"kind": "ridge_mark_open", "mark": ridge, "pick": pick, "written": p_w,
                         "section_peak": judge["section_peak"], "misfit": (judge.get("misfit") or {}).get("mark")}
        if not fitted:
            # a section that is not registered to the plan: the section's own compound shape (eaves-side rafters that
            # draw the text, a peak over its own run that does not) or a ridge two sources agree on, with the one roof
            # built needing another pitch: one roof over several drawn roofs (listed; the drawn heights stay). 29 Nov
            # 2026 (round 5b5: the judgement never builds, and a registered section that no candidate explains, or
            # whose cut line crosses no part of this roof, lost this listing once its cut line was found): also when
            # the registered section fits no candidate
            several = (
                (agree_slope and ev["side_pitches"] and not sec_agrees
                 and abs((p_d if p_d is not None else one_roof) - p_w) > PITCH_AGREE_DEG)
                or (marks_agree and p_d is not None and abs(p_d - p_w) > PITCH_AGREE_DEG)
                or (p_d is None and ev["surface"] is False and agree_slope and marks_agree
                    and abs(one_roof - p_w) > PITCH_AGREE_DEG))
            if several:
                pitches = [one_roof] + list(pitches[1:])
                why = []
                if agree_slope:
                    why.append(f"the section's own eaves-side rafters draw {', '.join(f'{a:.1f}' for a in agree_slope)} "
                               f"degrees")
                if marks_agree:
                    why.append(f"the roof plan's ridge mark ({ev['plan_ridge']:.2f} m) and the section's ridge "
                               f"({ev['section_ridge']:.2f} m) agree")
                r07g = {"kind": "multi_part", "written": p_w, "p_d": p_d if p_d is not None else one_roof,
                        "eaves": eaves, "ridge": ridge, "why": " and ".join(why)}
                p_d = None
                span = rise_half
        if p_d is None and r07g is None and span is None:
            notes.append(f"the written pitch {p_w:.1f} degrees is not judged against the drawn heights: the roof's span "
                         f"is unknown (" + ("its drawn profile is not one roof surface" if ev["surface"] is False else
                                            "the outline does not fill its rectangle" if ev["surface"] else
                                            "no drawn profile, an outline that does not fill its rectangle") + ") (R07 g)")
        if p_d is not None and abs(p_d - p_w) > PITCH_AGREE_DEG:
            # 28 Nov 2026 (round 5b3, C6): the verdict is listed after the section fit with the values built
            # (``r07g_listing``), never with a pitch the roof does not get
            kind = covering_kind(roof)
            low = PITCH_MIN_DEG.get(kind, 10.0)
            low_eaves = ridge - span * math.tan(math.radians(p_w))
            storey_top = (floor_z + float(level.get("ceiling_height") or 2.70)) \
                if level is not None and not attic_level(level) else None
            r07g = {"kind": "pitch", "written": p_w, "p_d": p_d, "eaves": eaves, "ridge": ridge, "span": span,
                    "low": low, "covering": kind, "rtype": rtype}
            if p_d < low and storey_top is not None and low_eaves < storey_top - EAVES_CEILING_TOL_M <= eaves:
                # one reading is wrong: the drawn eaves stand on the full top storey's ceiling and slab, so the eaves
                # the written pitch and the ridge give (under that ceiling) cannot be: the ridge mark is the wrong
                # reading (a mark of another roof part, a chimney or a vent top); the written pitch and the drawn eaves
                # stay, the ridge follows them
                pitches = [p_w] + list(pitches[1:])
                ridge_wrong = True
                r07g.update(case="storey", low_eaves=low_eaves, storey=level["id"], storey_top=storey_top)
            elif p_d < low:
                eaves = low_eaves
                eaves_from_pitch = True
                r07g.update(case="pitch_wins")
            else:
                pitches = [p_d] + list(pitches[1:])
                r07g.update(case="heights_win")

    def first_pitch() -> float:
        if pitch is not None and fit == "pitch":
            notes.append(f"pitch {pitch:.2f} degrees: the roof follows the drawn section's heights")
            return float(pitch)
        if pitches:
            return pitches[0]
        if ridge is not None and eaves is not None and rtype in ("gable", "hip") and rise_half > 0:
            p = math.degrees(math.atan2(ridge - eaves, rise_half))
            notes.append(f"pitch {p:.2f} degrees from the eaves and ridge heights")
            sp = _value(roof.get("section_pitch_deg"))
            if sp is not None and abs(p - sp) > PITCH_AGREE_DEG:
                # round S17 review R3: a pitch read across one section's cut is a record; the drawn eaves and ridge decide the roof
                # and the pitch follows over the outline built: the difference is listed, never silent
                implied = (ridge - eaves) / math.tan(math.radians(sp))
                text = (f"conflict (inferred): the section's roof run draws {sp:.1f} degrees, the roof built over the outline has "
                        f"{p:.1f}: the drawn eaves {eaves:.3f} m and ridge {ridge:.3f} m are kept (they rise {ridge - eaves:.2f} m), so "
                        f"the half width over which they rise is the outline's {rise_half:.1f} m, where the section's pitch needs "
                        f"{implied:.1f} m; the section is not registered to the plan (follow-up), the outline's width is inferred")
                warnings.append(text)
                assumed.append({"field": "conflict", "value": f"pitch {p:.1f} vs {sp:.1f} degrees", "inferred": True,
                                "reason": text, "built_pitch_deg": round(p, 2), "section_pitch_deg": round(float(sp), 2),
                                "built_half_width_m": round(rise_half, 2), "implied_half_width_m": round(implied, 2)})
            return p
        p = DEFAULTS["shed_pitch_deg"] if rtype == "shed" else DEFAULTS["pitch_deg"]
        assumed.append({"field": "pitch", "value": p, "reason": "no pitch and no ridge height drawn"})
        return p

    if rtype == "flat":
        z = eaves if eaves is not None else ridge
        if z is None:
            top = floor_z + float(level["ceiling_height"]) if level else 0.0
            z = top + DEFAULTS["flat_thickness"]
            assumed.append({"field": "eaves_height", "value": round(z, 4),
                            "reason": "flat roof without a height: the top level's ceiling + an assumed "
                                      f"{DEFAULTS['flat_thickness']} m roof slab"})
        eq = [(0.0, 0.0, z)]
        planes = planes_from_equations(eq, outline, ["rp_flat"])
        return {"planes": planes, "equations": eq, "outline": outline, "eaves_z": z, "ridge_z": z, "pitches": [0.0],
                "assumed": assumed, "warnings": warnings, "notes": notes,
                "_ctx": {"fit": None, "rect": rect, "rtype": rtype, "why_fixed": "a flat roof has no pitch"}}

    p1 = first_pitch()
    t1 = math.tan(math.radians(p1))
    if eaves is None:
        if knee is not None:
            eaves = floor_z + knee - overhang * t1      # the eaves edge is `overhang` outside the wall face
            notes.append(f"eaves {eaves:.3f} m from the knee wall {knee:.2f} m at the outer wall face and the "
                         f"overhang {overhang:.2f} m")
            if overhang_assumed and not overhang_used:
                assumed.append({"field": "overhang", "value": overhang,
                                "reason": "not drawn: used to bring the knee wall to the eaves"})
        elif ridge is not None and rtype in ("gable", "hip"):
            eaves = ridge - rise_half * t1
            notes.append(f"eaves {eaves:.3f} m from the ridge height and the pitch")
        elif attic_level(level):
            knee_a = DEFAULTS["knee_wall"]
            eaves = floor_z + knee_a - overhang * t1
            assumed.append({"field": "eaves_height", "value": round(eaves, 4),
                            "reason": f"no eaves height, knee wall or ridge height drawn: an assumed knee wall of "
                                      f"{knee_a} m at the outer wall face (the drawings name {level['id']} an attic)"})
        else:
            # 27 Nov 2026 (audit fix round 4, R07 e; a full first floor got the attic's 1.0 m knee wall, its windows
            # clipped to 0.40 m and its doors run into the roof): the eaves of a full storey stand on its ceiling and
            # slab; the knee-wall default is only for a level the drawings name an attic
            ceiling = float(level.get("ceiling_height") or 2.70) if level else 2.70
            eaves = floor_z + ceiling + FULL_STOREY_SLAB_M
            assumed.append({"field": "eaves_height", "value": round(eaves, 4),
                            "reason": f"no eaves height, knee wall or ridge height drawn: the eaves of a full storey "
                                      f"({level['id'] if level else 'top level'} is no attic): its floor "
                                      f"{floor_z:.2f} + ceiling {ceiling:.2f} + slab {FULL_STOREY_SLAB_M:.2f} m"})
    if rtype != "flat" and level is not None and not attic_level(level) \
            and (eaves_from_pitch or not any(_value(roof.get(k)) is not None and not _is_assumed(roof.get(k))
                                             for k in ("eaves_height", "knee_wall"))):
        # 27 Nov 2026 (audit fix round 4b): every opening at its own wall face under the roof actually built (the turned
        # ridge, ``r``, defect 7; a wall set back from the eaves, defect 8); only drawn opening heights move a drawn
        # ridge height, an opening whose head is a default never does (defect 9: it is clipped, the conflict listed)
        frame = {"center": rect["center"], "r": r, "across": across, "half_along": half_along,
                 "half_across": half_across, "hip": rtype == "hip", "stepped": stepped, "outline": outline,
                 "layout": layout}
        needs = opening_needs(building, level, t1, frame)
        for n in needs:
            if n[0] is None:
                warnings.append(f"the roof is not checked against {n[1]} of the top storey {level['id']}")
        needs = [n for n in needs if n[0] is not None]
        ridge_drawn = ridge is not None and not _is_assumed(roof.get("ridge_height"))
        movers = [n for n in needs if n[2] or not ridge_drawn]
        mover = max(movers, key=lambda n: n[0]) if movers else None
        target = mover[0] if mover is not None else None
        kept_out = [n for n in needs if not n[2] and ridge_drawn and n[0] > max(eaves, target or eaves) + 1e-3]
        for need, who, _drawn in sorted(kept_out, key=lambda n: -n[0])[:5]:
            text = (f"conflict: the roof clips {who} of the full storey {level['id']} (it needs the eaves at "
                    f"{need:.3f} m, the drawn ridge {ridge:.3f} m puts them at {eaves:.3f} m); its head height is not "
                    f"drawn (a default): the drawn ridge is kept and the opening is clipped to the roof")
            warnings.append(text)
            assumed.append({"field": "conflict", "value": who, "reason": text})
        if target is not None and target > eaves + 1e-3:
            who = mover[1]
            raised = math.ceil((target - eaves) / SLOPE_RAISE_STEP_M - 1e-9) * SLOPE_RAISE_STEP_M
            warnings.append(f"the roof would clip {who} of the top storey {level['id']} (a full storey): the eaves "
                            f"rise {raised:.2f} m from {eaves:.3f} m (R07 f; the drawn openings are kept)")
            assumed.append({"field": "eaves_raise", "value": round(raised, 3),
                            "reason": f"refused a roof that clips {who} of the full storey {level['id']}: the eaves "
                                      f"rise from {eaves:.3f} to {eaves + raised:.3f} m (logged, R07 f)"})
            if ridge_drawn:
                text = (f"conflict: the drawn ridge height {ridge:.3f} m is not kept: the drawn head of {who} of the "
                        f"full storey {level['id']} needs the eaves at {target:.3f} m (drawn against drawn: the "
                        f"opening's heights win, the roof rises {raised:.2f} m)")
                warnings.append(text)
                assumed.append({"field": "conflict", "value": who, "reason": text})
            eaves += raised
            if ridge is not None:
                notes.append(f"the drawn ridge height {ridge:.3f} m is not kept: the eaves rose for the top storey's "
                             f"openings")

    eqs: list[Plane] = []
    tiers: list[str] = []
    parts, faces = None, None
    if rtype == "hip" and stepped and not layout:
        # 27 Oct 2026: the hip roof of every eaves edge of the drawn outline (section "Hip roofs over a stepped
        # outline"): the highest of the hip roofs over its maximal rectangles, cut into one face per eaves edge
        parts = hip_parts(outline, axis_u, eaves, t1)
    elif layout:
        # 30 Nov 2026 (round 5c-A, A3 a): one pitched roof per part of the multi-part outline (gable or hipped ends)
        parts = layout_parts(layout, eaves, t1)
        if rtype == "other":                         # review m3: the assumption is listed as for one roof
            assumed.append({"field": "type", "value": "gable",
                            "reason": "roof type 'other': built as gable roofs, one per part of the outline"})
    if parts:
        eqs, pieces = part_pieces(parts)
        faces = merged_faces(pieces)
        tiers = [""] * len(eqs)
        if layout:
            ends = sum(1 for pt in layout for e in pt["ends"] if e == "gable")
            notes.append(f"{rtype} roof over the {len(outline)}-corner outline: one roof per part ({len(layout)} parts, "
                         f"each ridge over its own half width, {ends} gable end(s), the other ends hipped to the eaves), "
                         f"every eaves edge at {eaves:.3f} m, every slope at {p1:.2f} degrees ({len(faces)} faces, "
                         f"valleys where the parts meet) (UL572)")
        else:
            notes.append(f"hip roof over the drawn {len(outline)}-corner outline: every eaves edge at {eaves:.3f} m, "
                         f"every slope at {p1:.2f} degrees, the highest of the hip roofs over its {len(parts)} maximal "
                         f"rectangles ({len(faces)} faces, valleys at the inner corners)")
        top = eaves + rise_half * t1
    elif rtype in ("gable", "hip", "other"):
        if rtype == "other":
            assumed.append({"field": "type", "value": "gable",
                            "reason": "roof type 'other': built as a gable roof along the ridge"})
        ends = "hip" if rtype == "hip" else "gable"
        eqs, tiers, more = _rect_planes(rect["center"], r, across, half_along, half_across, eaves, t1, ends,
                                        ridge_half, "")
        notes += more
        if turn:
            from_ = "the section peak" if ridge_source == "profile" else "the long side"
            assumed.append({"field": "ridge_direction",
                            "value": "along the section cut" if ridge_source == "profile" else "along the short side",
                            "reason": f"no ridge line drawn ({from_} gave the other direction): turned so the drawn "
                                      f"pitch and the drawn section's heights meet (follow_section)"})
        elif ridge_source == "long axis" and rtype != "hip":
            assumed.append({"field": "ridge_direction", "value": "along the long side",
                            "reason": "no ridge line and no section peak drawn: the ridge along the long side of the "
                                      "outline"})
        elif ridge_source == "profile" and rtype != "hip":
            assumed.append({"field": "ridge_direction", "value": "across the section cut",
                            "reason": f"read from one section profile (cut along {roof['profile']['cut_axis']}): the "
                                      f"ridge runs across the cut"})
        top = eaves + half_across * t1
    elif rtype == "shed":
        lines = [ln for ln in roof.get("ridge_lines") or [] if isinstance(ln, (list, tuple)) and len(ln) == 2]
        cx, cy = rect["center"]
        if lines:
            mid = G.segment_midpoint(*max(lines, key=lambda ln: G.distance(ln[0], ln[1])))
            side = 1.0 if (mid[0] - cx) * across[0] + (mid[1] - cy) * across[1] >= 0 else -1.0
        else:
            side = 1.0
            assumed.append({"field": "shed_direction", "value": "high edge on the +across side",
                            "reason": "no ridge line drawn for the shed roof"})
        low = (cx - across[0] * half_across * side, cy - across[1] * half_across * side)
        eqs, tiers = [_ramp(low, (across[0] * side, across[1] * side), eaves, t1)], [""]
        top = eaves + 2.0 * half_across * t1
    elif rtype in ("mansard", "gambrel") and section_profile(roof, rect) is not None:
        # The drawn section gives the tiers along its cut (slopes, break and ridge heights, the ridge across the
        # cut at its peak: real02's party wall); the plan's break line is a cross-check (§1.6b row 13).
        prof = section_profile(roof, rect)
        fit = None                                   # the tiers are the section's own slopes and heights
        eaves_drawn = sum(z for _s, z in prof["eaves"]) / 2.0
        if any(abs(z - eaves) > 0.05 for _s, z in prof["eaves"]):
            warnings.append(f"eaves height {eaves:.3f} m vs the section's "
                            f"{', '.join(f'{z:.3f}' for _s, z in prof['eaves'])} m: the section is kept")
        eaves = eaves_drawn
        eqs, tiers, info = _profile_tiers(prof, outline, rtype, eaves, roof.get("break_line"))
        notes += info["notes"]
        top = prof["peak"][1]
        notes.append(f"tiers from the drawn section ({rtype}): lower "
                     f"{', '.join(f'{d:.1f}' for d in info['lower_deg'])} degrees, upper "
                     f"{', '.join(f'{d:.1f}' for d in info['upper_deg'])} degrees, break at z "
                     f"{', '.join(f'{z:.3f}' for _s, z in info['breaks'])} m, ridge {top:.3f} m across the cut at "
                     f"s {prof['peak'][0]:.3f} m")
        assumed.append({"field": "ridge_direction", "value": "across the section cut",
                        "reason": f"read from one section profile (cut along {roof['profile']['cut_axis']}): the ridge "
                                  f"runs across the cut through its highest point"})
        ends = info.get("ends") or {}
        if rtype == "mansard" and ends.get("source") == "break_line":
            assumed.append({"field": "mansard_ends", "value": {"lower_deg": ends["lower_deg"],
                                                               "upper_deg": ends["upper_deg"]},
                            "reason": f"the section does not cut the two other sides: their lower slopes rise from "
                                      f"the eaves to the plan's break line at the section's break height "
                                      f"{ends['break_z']:.3f} m, the upper slopes from there "
                                      + ("at the pitch that reaches the section's ridge height (its upper pitch "
                                         "would stay under it)" if ends["steepened"]
                                         else "at the section's upper pitch")
                                      + " (docs/milestone11.md §1.1 E7)"})
        elif rtype == "mansard":
            assumed.append({"field": "mansard_ends", "value": round(sum(info["lower_deg"]) / len(info["lower_deg"]), 2),
                            "reason": "the section does not cut the two other sides: their lower slopes take the "
                                      "section's lower pitch from the eaves height and, with no upper slope drawn "
                                      "there (and no closed break line on the plan), run up to the ridge"})
        for drawn, got, what in ((pitches[0] if pitches else None, info["lower_deg"], "lower"),
                                 (pitches[1] if len(pitches) > 1 else None, info["upper_deg"], "upper")):
            if drawn is not None and got and max(abs(g - drawn) for g in got) > 0.5:
                warnings.append(f"{what} pitch {drawn:.1f} degrees vs the section's "
                                f"{', '.join(f'{g:.1f}' for g in got)}: the section is kept")
        brk = geom2d.ccw(roof.get("break_line") or [])
        if len(brk) >= 3:
            proj = [x * prof["cut"][0] + y * prof["cut"][1] for x, y in brk]
            for (s_b, _z), s_d in zip(info["breaks"], (min(proj), max(proj))):
                if abs(s_b - s_d) > 0.05:
                    warnings.append(f"break line: the section breaks at s {s_b:.2f} m, the plan's break line at "
                                    f"{s_d:.2f} m ({(s_b - s_d) * 100:+.0f} cm): the section is kept")
        pitches = pitches or [info["lower_deg"][0], *info["upper_deg"][:1]]
    elif rtype in ("mansard", "gambrel"):
        brk = geom2d.ccw(roof.get("break_line") or [])
        fit = "upper_pitch"
        p2 = float(pitch) if pitch is not None else pitches[1] if len(pitches) > 1 else None
        if pitch is not None:
            notes.append(f"upper pitch {p2:.2f} degrees: the roof follows the drawn section's heights")
        if rtype == "gambrel" and ridge_source == "long axis" and not turn:
            assumed.append({"field": "ridge_direction", "value": "along the long side",
                            "reason": "no ridge line and no section peak drawn: the gambrel's ridge along the long "
                                      "side of the outline"})
        if len(brk) < 3:
            inset = min(half_across, half_along) * 0.3
            brk = geom2d.rectangle_corners(rect, -inset)
            assumed.append({"field": "break_line", "value": [[round(x, 4), round(y, 4)] for x, y in brk],
                            "reason": f"no break line drawn: the outline rectangle {inset:.2f} m in"})
        brect = geom2d.oriented_rectangle(brk)
        # Offsets of the break line from the outline, per side of the outline rectangle.
        offs = []
        cx, cy = rect["center"]
        for axis, half in ((r, half_along), (across, half_across)):
            proj = [(x - cx) * axis[0] + (y - cy) * axis[1] for x, y in brk]
            offs.append((half - max(proj), half + min(proj)))
        across_offs = offs[1]
        along_offs = offs[0]
        sides = list(across_offs) + ([] if rtype == "gambrel" else list(along_offs))
        mean_off = sum(sides) / len(sides)
        z_break = eaves + mean_off * t1
        lower: list[Plane] = []
        for (axis, half), (o_pos, o_neg) in zip(((r, half_along), (across, half_across)), (along_offs, across_offs)):
            if rtype == "gambrel" and axis is r:
                continue
            for sgn, off in ((1.0, o_pos), (-1.0, o_neg)):
                edge = (cx + axis[0] * half * sgn, cy + axis[1] * half * sgn)
                tan_i = (z_break - eaves) / off if off > 1e-6 else t1
                if abs(math.degrees(math.atan(tan_i)) - p1) > 0.5:
                    notes.append(f"lower slope {math.degrees(math.atan(tan_i)):.1f} degrees on one side: the break "
                                 f"line is {off:.2f} m in there (level break line at {z_break:.3f} m)")
                lower.append(_ramp(edge, (-axis[0] * sgn, -axis[1] * sgn), eaves, tan_i))
        # Upper tier over the break line: across the ridge at p2 (else from the ridge height, else assumed).
        b_axis = _ridge_axis(brect, roof)
        b_r, b_across, b_half_along, b_half_across, b_ridge_half, _ = _turned(b_axis) if turn else b_axis
        if turn:
            assumed.append({"field": "ridge_direction", "value": "turned 90 degrees",
                            "reason": "no ridge line drawn: turned so the drawn pitches and the drawn section's "
                                      "heights meet (follow_section)"})
        if p2 is None:
            if ridge is not None and b_half_across > 0:
                p2 = math.degrees(math.atan2(max(0.0, ridge - z_break), b_half_across))
                notes.append(f"upper pitch {p2:.2f} degrees from the ridge height")
            else:
                p2 = 15.0
                assumed.append({"field": "upper_pitch", "value": p2, "reason": "no second pitch and no ridge "
                                                                             "height drawn"})
        t2 = math.tan(math.radians(p2))
        upper, _names, more = _rect_planes(brect["center"], b_r, b_across, b_half_along, b_half_across, z_break, t2,
                                           "gable" if rtype == "gambrel" else "hip", b_ridge_half, "")
        notes += more
        eqs = lower + upper
        tiers = ["lower"] * len(lower) + ["upper"] * len(upper)
        top = z_break + b_half_across * t2
        notes.append(f"break line at z {z_break:.3f} m")
    else:
        return {"planes": [], "equations": [], "outline": outline, "eaves_z": eaves, "ridge_z": ridge, "pitches": pitches,
                "assumed": assumed, "warnings": [f"unknown roof type {rtype!r}: no roof"], "notes": notes,
                "_ctx": {"fit": None}}

    if faces is not None:
        planes = planes_from_faces(eqs, faces)
        top = max((plane_z(eqs[g], x, y) for g, lp in faces for x, y in lp), default=top)
    else:
        planes = planes_from_equations(eqs, outline, _named(eqs, tiers))
        # 26 Oct 2026 (real06): the ridge is the highest point of the planes as built. ``eaves + half_across x tan`` is
        # that only when the ridge runs along the long side; a hip whose axis came from the section's peak reported
        # 8.53 m for a roof built 7.61 m high (its four equal slopes meet over the short half-width whatever the axis).
        top = max((plane_z(eq, x, y) for eq, poly in zip(eqs, _region_polygons(eqs, outline)) for x, y in poly),
                  default=top)
    if pitch is not None and fit == "pitch":
        pitches = [float(pitch)] + pitches[1:]
    elif pitch is not None and fit == "upper_pitch":
        pitches = (pitches[:1] or [p1]) + [float(pitch)] + pitches[2:]
    out = {"planes": planes, "equations": eqs, "outline": outline, "eaves_z": eaves, "ridge_z": top,
           "pitches": pitches or [p1], "assumed": assumed, "warnings": warnings, "notes": notes,
           "_ctx": {"fit": fit, "rect": rect, "rtype": rtype,
                    # a stepped hip roof has no ridge direction to turn: it follows its outline
                    "ridge_source": "outline" if parts else axis0[5], "turned": turn, "layout": bool(layout),
                    "pitch": p2 if fit == "upper_pitch" else p1 if fit == "pitch" else None,
                    "why_fixed": None if fit else
                    "the mansard / gambrel tiers are the section's own slopes and heights"}}
    if eaves_from_pitch or ridge_wrong:
        # 27 Nov 2026 (round 5b, R07 g): the written pitch won over the drawn heights: the section does not solve it back
        out["_ctx"].update(fit=None, why_fixed="the written pitch wins over the drawn eaves and ridge heights, whose "
                                               "pitch no roof of this covering has (R07 g)")
    if r07g_open is not None:
        out["_ctx"]["r07g_open"] = r07g_open
    if r07g is not None:
        out["_ctx"]["r07g"] = r07g
    if parts:
        out["parts"], out["faces"] = parts, faces
    return out


def _pitch_for_ridge(roof: dict, building: dict, target: float, turn: bool) -> tuple[Optional[dict], Optional[str]]:
    """The derivation whose ridge meets ``target`` by its pitch (pure; bisection: the ridge rises or falls steadily
    with the pitch while the eaves stay). ``(derivation, None)`` or ``(None, why not)`` when no pitch in
    ``SECTION_PITCH_DEG`` reaches it."""
    lo, hi = SECTION_PITCH_DEG
    d_lo, d_hi = _derive(roof, building, pitch=lo, turn=turn), _derive(roof, building, pitch=hi, turn=turn)
    f_lo, f_hi = d_lo["ridge_z"] - target, d_hi["ridge_z"] - target
    if abs(f_hi - f_lo) < 1e-6:
        return None, "the ridge does not move with the pitch (the eaves are taken from the drawn ridge height)"
    if f_lo * f_hi > 0:
        return None, (f"no pitch from {lo:g} to {hi:g} degrees reaches the drawn ridge {target:.3f} m (the ridge would "
                      f"run from {d_lo['ridge_z']:.3f} to {d_hi['ridge_z']:.3f} m)")
    best = d_lo if abs(f_lo) <= abs(f_hi) else d_hi
    for _ in range(40):
        mid = (lo + hi) / 2.0
        d = _derive(roof, building, pitch=mid, turn=turn)
        f = d["ridge_z"] - target
        if abs(f) < abs(best["ridge_z"] - target):
            best = d
        if abs(f) < 1e-4:
            break
        if (f > 0) == (f_hi > 0):
            hi, f_hi = mid, f
        else:
            lo = mid
    return best, None


def _section_evidence(roof: dict) -> list[dict]:
    """Where the drawn section's heights come from: the profile's region and the ridge height's evidence."""
    out = []
    prof = roof.get("profile") if isinstance(roof.get("profile"), dict) else {}
    if prof.get("region_id"):
        out.append({"region_id": prof["region_id"], "rule": "section_profile", "cut_axis": prof.get("cut_axis"),
                    "points": len(prof.get("points") or []), "method": prof.get("method") or "vector"})
    ridge = roof.get("ridge_height")
    for e in (ridge.get("evidence") or [])[:3] if isinstance(ridge, dict) else []:
        out.append({k: e.get(k) for k in ("file", "region_id", "entity", "rule", "method") if e.get(k) is not None})
    return out


def follow_section(roof: dict, building: dict, base: dict) -> dict:
    """The derived roof made to follow its drawn section (pure; 26 Oct 2026, Argus on real06; CLAUDE.md evidence rules:
    a drawn section is source geometry, it outranks a pitch text, a default and a ridge direction no line draws).

    Targets: the drawn ridge height (``ridge_height`` read from a drawing: vector, OCR or a dimension, from a section or
    an elevation), else the peak of a reliable section profile; and the profile's points when ``section_reliability``
    says the profile runs one-to-one with the plan as one roof surface. When the built roof (``ridge_z``: the highest
    point of its planes; the profile's silhouette, ``profile_diffs``) differs from a target by more than
    ``SECTION_TOL``, the roof follows the section, trying in this order and taking the first that brings every target
    within ``SECTION_TOL`` without making the profile fit worse: (1) the ridge turned when no ridge line draws its
    direction (every drawn value kept), (2) the pitch that meets the drawn ridge (``_pitch_for_ridge``; the upper pitch
    of a mansard or gambrel without section tiers), (3) both. Else the candidate closest to the section (it must meet
    the ridge, not worsen the profile and be better than the derived roof); else the derived roof is kept and the log
    says why (no pitch in ``SECTION_PITCH_DEG`` reaches the ridge, the tiers already are the section's, a flat roof). The
    eaves height and the outline never change: the roof still closes over every wall and the knee walls follow from
    the same eaves line. Every difference over ``SECTION_LIST_TOL`` stays listed; the record is ``section_fit``:
    ``{"status": within_tolerance | followed | followed_closest | kept_derived | not_compared, "follows_section",
    "region_id", "tolerance_m", "derived", "drawn", "used", "change", "misfit_m", "points_compared", "reasons",
    "evidence"}``."""
    ctx = base.pop("_ctx", None) or {}
    out = dict(base, section_fit=None, follows_section=False)
    if not base.get("planes") or not ctx.get("rect"):
        return out
    prof_raw = roof.get("profile") if isinstance(roof.get("profile"), dict) else {}
    axis = prof_raw.get("cut_axis")
    rid = prof_raw.get("region_id")
    if rid is None and isinstance(roof.get("ridge_height"), dict):
        rid = next((e["region_id"] for e in roof["ridge_height"].get("evidence") or []
                    if isinstance(e, dict) and e.get("region_id")), None)
    where = f"the drawn section {rid}" if rid else "the drawn section"
    prof = section_profile(roof, ctx["rect"])
    points_ok, reasons = section_reliability(prof, base["outline"], axis) if prof is not None else (False, [])
    ridge_drawn = _value(roof.get("ridge_height")) if _drawn(roof.get("ridge_height")) else None
    target = ridge_drawn if ridge_drawn is not None else prof["peak"][1] if prof is not None and points_ok else None
    if target is None and not points_ok:
        if prof is not None:
            out["section_fit"] = {"status": "not_compared", "follows_section": False, "region_id": rid,
                                  "tolerance_m": SECTION_TOL, "points_compared": False, "reasons": reasons,
                                  "evidence": _section_evidence(roof)}
            out["warnings"] = list(base["warnings"]) + [f"{where} is not checked against the roof: "
                                                        f"{'; '.join(reasons)}; it draws no ridge height either"]
        return out

    def misfit(d: dict) -> tuple[float, float, list]:
        diffs = profile_diffs(d["equations"], prof, d["outline"], d.get("parts")) if points_ok else []
        return abs(d["ridge_z"] - target), max((abs(b - z) for _s, b, z in diffs), default=0.0), diffs

    def summary(d: dict, c: dict) -> dict:
        return {"ridge_z": round(d["ridge_z"], 4),
                "pitch_deg": None if c.get("pitch") is None else round(c["pitch"], 3),
                "ridge_turned": bool(c.get("turned"))}

    r0, p0, _ = misfit(base)
    chosen, chosen_ctx, change, why = base, ctx, None, None
    if r0 <= SECTION_TOL and p0 <= SECTION_TOL:
        status = "within_tolerance"
    elif ctx.get("fit") is None:
        status, why = "kept_derived", ctx.get("why_fixed") or "the roof type has no pitch to follow the section with"
    else:
        tried, why_not = [], []
        fixed_axis = ctx.get("ridge_source") in ("ridge_lines", "outline")    # drawn, or a stepped hip's own
        if not fixed_axis:
            tried.append(("ridge_direction", _derive(roof, building, turn=True)))
        for turn, name in ((False, "pitch"), (True, "pitch+ridge_direction")):
            if turn and fixed_axis:
                continue
            d, no = _pitch_for_ridge(roof, building, target, turn)
            if d is None:
                why_not.append(f"with the ridge turned: {no}" if turn else no)
            else:
                tried.append((name, d))
        scored = [(name, d, *misfit(d)[:2]) for name, d in tried]
        ok = [s for s in scored if s[2] <= SECTION_TOL and s[3] <= SECTION_TOL]
        closest = sorted((s for s in scored if s[2] <= SECTION_TOL and s[3] <= p0 + 1e-6
                          and max(s[2], s[3]) < max(r0, p0) - 1e-6), key=lambda s: max(s[2], s[3]))
        pick = ok[0] if ok else closest[0] if closest else None
        if pick is None:
            status = "kept_derived"
            why = "; ".join(why_not) or (f"no ridge direction or pitch brings the roof within {SECTION_TOL:.2f} m of "
                                         f"the section without making its fit worse")
        else:
            change, chosen = pick[0], pick[1]
            chosen_ctx = chosen.pop("_ctx", None) or {}
            status = "followed" if ok else "followed_closest"
    r1, p1, diffs = misfit(chosen)
    warnings = list(chosen["warnings"])
    if prof is not None and not points_ok:
        warnings.append(f"{where} is not checked point by point against the roof: "
                        f"{'; '.join(reasons)}; only its ridge height {target:.3f} m is followed")
    warnings += [f"roof vs the drawn section at s {s:.2f} m: {b:.3f} m built, {z:.3f} m drawn "
                 f"({(b - z) * 100:+.0f} cm)" for s, b, z in diffs if abs(b - z) > SECTION_LIST_TOL]
    if change is not None:
        what = []
        if "pitch" in change:
            word = "upper pitch" if chosen_ctx.get("fit") == "upper_pitch" else "pitch"
            what.append(f"{word} {ctx['pitch']:.1f} -> {chosen_ctx['pitch']:.1f} degrees")
        if "ridge_direction" in change:
            what.append("the ridge turned 90 degrees (no ridge line drawn)")
        rest = "" if status == "followed" else f"; the section's shape still differs by up to {p1:.2f} m"
        warnings.append(f"roof adjusted to follow {where}: {', '.join(what)}; ridge {chosen['ridge_z']:.3f} m (drawn "
                        f"{target:.3f} m; derived {base['ridge_z']:.3f} m, {(base['ridge_z'] - target) * 100:+.0f} cm)"
                        + rest)
    if abs(chosen["ridge_z"] - target) > SECTION_LIST_TOL:
        d_cm = (chosen["ridge_z"] - target) * 100
        kept = "" if change and "pitch" in change else ", the pitches are kept"
        tail = (f"within the {SECTION_TOL:.2f} m tolerance{kept}" if r1 <= SECTION_TOL
                else f"the pitches are kept: {why}")
        warnings.append(f"roof ridge {chosen['ridge_z']:.3f} m built vs the drawn ridge height {target:.3f} m "
                        f"({d_cm:+.0f} cm): {tail}")
    fit = {"status": status, "follows_section": status in ("within_tolerance", "followed"), "region_id": rid,
           "tolerance_m": SECTION_TOL,
           "derived": summary(base, ctx),
           "drawn": {"ridge_z": round(target, 4),
                     "ridge_source": "ridge_height" if ridge_drawn is not None else "profile peak",
                     "eaves_z": _value(roof.get("eaves_height")),
                     "profile_points": len(profile_points(prof)) if prof is not None else 0},
           "used": summary(chosen, chosen_ctx), "change": change,
           "misfit_m": {"before": round(max(r0, p0), 4), "after": round(max(r1, p1), 4)},
           "points_compared": bool(points_ok), "reasons": ([why] if why else []) + ([] if points_ok else reasons),
           "evidence": _section_evidence(roof)}
    # 28 Nov 2026 (round 5b fix-up): the derived roof's R07 g listing (one roof over several drawn roofs, a pitch
    # conflict) stays when the roof follows its section
    keep = [w for w in base.get("warnings") or [] if "(R07 g)" in str(w) and w not in warnings]
    warnings = warnings + keep
    assumed_out = list(chosen.get("assumed") or [])
    assumed_out += [a for a in base.get("assumed") or [] if a.get("field") == "conflict"
                    and "(R07 g)" in str(a.get("reason")) and a not in assumed_out]
    out = dict(chosen, warnings=warnings, assumed=assumed_out, section_fit=fit,
               follows_section=fit["follows_section"])
    out.pop("_ctx", None)
    # 28 Nov 2026 (round 5b3): so do its notes (the span unknown, a section of another roof part)
    keep_notes = [n for n in base.get("notes") or [] if "(R07 g)" in str(n) and n not in (out.get("notes") or [])]
    if change is not None:
        out["notes"] = list(chosen["notes"]) + [f"adjusted to follow {where} ({change}): see section_fit"]
    if keep_notes:
        out["notes"] = list(out.get("notes") or []) + keep_notes
    return out


def planes_for(roof: dict, building: dict) -> list:
    """The roof planes derived from the roof's type, outline, heights, pitches, ridge lines and break line
    (pure; docs/milestone10.md §1.6a): ``[{"id", "points": [[x, y, z], ...], "slope_deg", "aspect_deg",
    "source": "derived"}]`` on the outer roof surface, counter-clockwise seen from above. Used when the
    pipeline leaves ``roof.planes`` empty; ``derive`` gives the assumptions behind them."""
    return derive(roof, building)["planes"]


# --------------------------------------------------------------------------
# The model the scene builds
# --------------------------------------------------------------------------

def is_convex(planes: Sequence[dict], tol: float = CONVEX_TOL) -> bool:
    """True when every plane is the lowest one at its own corners (the roof surface is the lowest plane
    everywhere: what the mesh, wall and ceiling helpers need)."""
    eqs = [plane_from_points(p["points"]) for p in planes]
    if any(e is None for e in eqs):
        return False
    for i, p in enumerate(planes):
        for x, y, *_ in p["points"]:
            zi = plane_z(eqs[i], x, y)
            if any(plane_z(e, x, y) < zi - tol for j, e in enumerate(eqs) if j != i):
                return False
    return True


def roof_model(roof: Optional[dict], building: dict) -> Optional[dict]:
    """What the scene builds for ``building.roof`` (None without a roof).

    ``{"type", "over_level_id", "planes", "planes_source": "building" | "derived", "equations", "outline",
    "openings": [{"id", "kind", "room_id", "polygon", "parapet_height", "parapet_source"}], "thickness",
    "eaves_z", "ridge_z", "convex", "covering", "assumed": [{"field", "value", "reason"}], "warnings", "notes",
    "derived_check"}``. Drawn planes are used as they are and compared with the derivation (a difference is a
    note, not a change); the roof's own ``assumed`` list is carried over."""
    if not isinstance(roof, dict):
        return None
    der = derive(roof, building)
    level = over_level(roof, building)
    drawn = [p for p in roof.get("planes") or [] if isinstance(p, dict) and len(p.get("points") or []) >= 3]
    assumed = [{"field": "roof", "value": a, "reason": "listed as assumed in the building JSON"}
               for a in roof.get("assumed") or []]
    notes = list(der["notes"])
    if drawn:
        planes, source = drawn, "building"
        same, why = equivalent_planes(drawn, der["planes"]) if der["planes"] else (False, "nothing derived")
        check = {"equivalent": same, "why": why}
        outline = geom2d.ccw(roof.get("outline") or []) or geom2d.convex_hull(
            [(p[0], p[1]) for pl in drawn for p in pl["points"]])
        eaves = _value(roof.get("eaves_height"))
        if eaves is None:
            eaves = min(float(p[2]) for pl in drawn for p in pl["points"])
        ridge = max(float(p[2]) for pl in drawn for p in pl["points"])
    else:
        planes, source = der["planes"], "derived"
        check = None
        outline, eaves, ridge = der["outline"], der["eaves_z"], der["ridge_z"]
        assumed += der["assumed"]
    parts = der.get("parts") if source == "derived" else None
    eqs = [plane_from_points(p["points"]) for p in planes]
    eqs = [e for e in eqs if e is not None]
    thickness = _value(roof.get("thickness"))
    if thickness is None or thickness <= 0:
        thickness = DEFAULTS["thickness"]
        assumed.append({"field": "thickness", "value": thickness, "reason": "roof thickness not drawn"})
    elif _is_assumed(roof.get("thickness")):
        assumed.append({"field": "thickness", "value": thickness,
                        "reason": (roof.get("thickness") or {}).get("note") or "assumed in the building JSON"})
    openings = []
    for o in list(roof.get("openings") or []) + (list(der.get("openings") or []) if source == "derived" else []):
        poly = geom2d.ccw(o.get("polygon") or [])
        if len(poly) < 3:
            continue
        ph = o.get("parapet_height")
        height = _value(ph)
        psource = "drawn" if height is not None and not _is_assumed(ph) else "assumed"
        if height is None:
            height = DEFAULTS["parapet"]
        guard = None
        knee = (float(eaves) - float(level["elevation"])) if level is not None and eaves is not None else None
        if psource == "assumed" and roof.get("type") not in ("flat", None) and knee is not None \
                and DEFAULTS["terrace_parapet_min"] <= knee < height - 0.05:
            # 24 Oct 2026 (real04): a 1.0 m parapet rose 0.4 m over the eaves and the terrace ends read as white boxes
            # stuck on the roof; the wall stops at the eaves line and a railing makes the guard height
            guard, height = height, round(knee, 3)
        if psource == "assumed":
            assumed.append({"field": f"parapet_height:{o.get('id')}", "value": height,
                            "reason": ((ph or {}).get("note") if isinstance(ph, dict) and ph.get("note")
                                       else "parapet height not drawn")
                            + (f"; the wall stops at the eaves line ({height:.2f} m over the terrace floor) and a "
                               f"railing reaches the {guard:.2f} m guard height" if guard else "")})
        openings.append({"id": o.get("id"), "kind": o.get("kind") or "other", "room_id": o.get("room_id"),
                         "polygon": poly, "parapet_height": height, "parapet_source": psource,
                         "parapet_wall_ids": list(o.get("parapet_wall_ids") or []), "guard_height": guard})
    # 27 Oct 2026: a stepped hip roof (``parts``) is the highest of its convex parts, not the lowest of its planes: the
    # helpers of a convex roof do not hold for its planes, ``top_z`` / ``wall_cut`` / ``roof_solid`` follow its parts
    convex = False if parts else is_convex(planes)
    warnings = list(der["warnings"])
    if not convex and not parts:
        warnings.append("the roof planes are not convex (a valley or a raised part): walls keep their level "
                        "height and attic ceilings stay flat under this roof")
    model = {"type": roof.get("type"), "over_level_id": level["id"] if level else None, "planes": planes,
             "planes_source": source, "equations": eqs, "outline": outline, "openings": openings,
             "thickness": thickness, "eaves_z": eaves, "ridge_z": ridge, "convex": convex,
             "covering": roof.get("covering"), "covering_colour": roof.get("covering_colour"),
             "covering_source": roof.get("covering_source"), "covering_default": roof.get("covering_default"),
             "assumed": assumed, "warnings": warnings,
             "notes": notes, "derived_check": check, "profile": roof.get("profile"),
             "kind": roof.get("kind"), "parapet": 0.0,
             # 26 Oct 2026: how the derived roof follows its drawn section (follow_section; drawn planes stay as drawn)
             "section_fit": der.get("section_fit") if source == "derived" else None,
             "follows_section": bool(der.get("follows_section")) if source == "derived" else False}
    if der.get("parts_refused") and source == "derived":
        model["parts_refused"] = der["parts_refused"]           # round 5c-A review (D2)
    if roof.get("type") == "vault" and source == "derived":
        # round S8 (review 1): the cut-outs of the storey's open areas and the closed ends of the vault
        model["cutouts"], model["overhang"] = der.get("cutouts") or [], der.get("overhang")
        floor = float(level["elevation"]) if level is not None else float(eaves or 0.0)
        lid = level["id"] if level is not None else None
        top_walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid]
        top_openings = [o for o in building.get("openings") or [] if o.get("level_id") == lid]
        skipped: list = []
        model["end_walls"] = vault_end_walls(model, floor, None, top_walls, top_openings, skipped)
        model["end_walls_skipped"] = skipped
        prm = vault_params()
        thick = prm["vault_end_wall_t_m"]
        arc = [e for e in roof.get("evidence") or [] if isinstance(e, dict) and e.get("entity")][:1]
        model["end_wall_evidence"] = [{"file": (arc[0].get("file") if arc else None) or "roof", "method": "inferred",
                                       "rule": "vault_end_wall", "confidence": prm["vault_end_confidence"],
                                       "entity": arc[0].get("entity") if arc else None,
                                       "note": "the section's profile arc, the wall under it is not drawn"}]
        for r in model["end_walls"]:
            raised = r["kind"] == "raised"
            assumed.append({"field": f"end_wall:{r['id']}", "value": {"length": r["length"], "max_h": r["max_h"], "t": r["t"]},
                            "reason": (f"the drawn wall {r.get('wall_id')} is raised from its drawn height to the roof's underside"
                                       if raised else
                                       f"the vault's end is closed by a wall {thick:.2f} m thick from the storey's floor to the "
                                       f"roof's underside, where no drawn wall of the storey stands along it")
                            + " (inferred: the drawings show the roof's profile, not the wall under it)"})
        for sk in skipped:
            assumed.append({"field": f"end_wall_skipped:{sk['id']}", "value": {"length": sk["length"]},
                            "reason": f"an end wall piece of {sk['length']:.2f} m is not built: {sk['reason']}"})
    if parts:
        model["parts"], model["faces"] = parts, der["faces"]
        low = _flat_ceiling_clash(model, building, level)
        if low is not None:
            warnings.append(f"the flat ceiling of {level['id']} ({low[1]:.2f} m) reaches over the underside of the "
                            f"stepped roof ({low[0]:.2f} m at its outer walls): the attic ceilings stay flat under "
                            f"this roof (sloped ceilings follow a convex roof only)")
            # round 5c-A review (D2): a finding of the model review (M31), never only a warning
            if low[1] - low[0] >= CEILING_CLASH_TOL_M - 1e-9:
                model["ceiling_clash"] = {"level_id": level["id"], "flat": round(low[1], 3),
                                          "underside": round(low[0], 3)}
    if roof.get("kind") == "flat_cut" or (roof.get("type") == "flat" and _value(roof.get("parapet_height")) is not None):
        # round S8 pass 2 (S5): a flat roof whose record carries a parapet height (the default roof's) is built with its parapet
        # Milestone 12 (docs/milestone12.md §3.4, U2): a single drawn ground floor ends with a flat roof slab and a
        # low parapet on its outer walls (inferred, "upper floors not drawn").
        ph = _value(roof.get("parapet_height"))
        model["parapet"] = DEFAULTS["flat_cut_parapet"] if ph is None else max(0.0, ph)
        pnote = roof.get("parapet_height", {}).get("note") if isinstance(roof.get("parapet_height"), dict) else None
        assumed.append({"field": "flat_cut" if roof.get("kind") == "flat_cut" else "flat_parapet", "value": model["parapet"],
                        "reason": roof.get("note") or pnote or "upper floors not drawn: a flat roof slab with a parapet"})
    # 31 Oct 2026: the dormers the build raised (dormers.raise_dormers keeps them on the building's roof record, so a
    # check that rebuilds the roof from building_built.json sees them; a new plan starts from the bare roof again)
    if isinstance(roof.get("dormers"), list) and model["convex"]:
        model["dormers"] = [d for d in roof["dormers"] if isinstance(d, dict) and len(d.get("hole") or []) >= 3
                            and d.get("top") and d.get("under")]
    model["knee_wall_check"] = knee_wall_check(model, roof, building)
    if model["knee_wall_check"] and abs(model["knee_wall_check"]["difference"]) > 0.05:
        warnings.append(f"knee wall {model['knee_wall_check']['drawn']:.2f} m drawn, "
                        f"{model['knee_wall_check']['derived']:.2f} m from the roof planes at the outer wall face: "
                        f"the planes are kept")
    return model


# 1 Nov 2026 (lesson UL234, the user's choice for real04's attic bathroom doors: "Raise knee wall slightly"): the roof
# keeps its pitches; only the slopes over a drawn door that cannot stand under them rise, each parallel to itself, by just
# what the door needs (``build.raise_slopes_for_doors``; the user then chose "North slopes, 2.0 m doors": the knee wall
# and the upper slope on that side may both rise). The facade's gutters follow each eaves at its own height.
SLOPE_RAISE_STEP_M = 0.05         # a raise is rounded up to this


def raise_slope(model: dict, index: int, delta: float, reason: str) -> dict:
    """In place: plane ``index`` of the roof model rises by ``delta`` (its ``c``; its pitch stays), recorded in
    ``model["slopes_raised"]`` (``{"plane", "delta", "reason"}``, the larger raise of a plane kept); returns the
    record. ``eaves_z`` stays the lowest eaves (the facade finds each eaves at its own height)."""
    delta = math.ceil(max(0.0, float(delta)) / SLOPE_RAISE_STEP_M - 1e-9) * SLOPE_RAISE_STEP_M
    recs = model.setdefault("slopes_raised", [])
    old = next((r for r in recs if r["plane"] == index), None)
    done = float(old["delta"]) if old else 0.0
    if delta > done + 1e-9:
        a, b, c = model["equations"][index]
        model["equations"][index] = (a, b, c + (delta - done))
        if old:
            old.update(delta=round(delta, 3), reason=reason)
        else:
            recs.append({"plane": index, "delta": round(delta, 3), "reason": reason})
        outline = geom2d.ccw(model.get("outline") or [])
        if outline:                                   # the highest point of the roof may have risen with the plane
            xs, ys = [q[0] for q in outline], [q[1] for q in outline]
            grid = [(min(xs) + (max(xs) - min(xs)) * i / 40.0, min(ys) + (max(ys) - min(ys)) * j / 40.0)
                    for i in range(41) for j in range(41)]
            top = max(surface_z(model["equations"], x, y) for x, y in grid if G.point_in_polygon((x, y), outline))
            model["ridge_z"] = round(max(float(model.get("ridge_z") or 0.0), top), 4)
    return next(r for r in recs if r["plane"] == index)


def plane_over(model: dict, x: float, y: float) -> Optional[int]:
    """The index of the roof plane whose underside is the ceiling over ``(x, y)`` (the lowest there; pure)."""
    if not model or not model.get("equations"):
        return None
    under = underside(model)
    zs = [(a * x + b * y + c, i) for i, (a, b, c) in enumerate(under)]
    return min(zs)[1] if zs else None


def knee_wall_check(model: dict, roof: dict, building: dict) -> Optional[dict]:
    """The knee wall cross-check (§1.6b row 13): the roof's top surface at the outer face of the outer walls
    of the level under it, minus its floor, the lowest along those faces (sampled at the wall midpoints),
    against the drawn ``knee_wall``. None without a drawn knee wall or planes."""
    drawn = _value(roof.get("knee_wall"))
    level = over_level(roof, building)
    if drawn is None or level is None or not model["equations"] or not (model["convex"] or model.get("parts")):
        return None
    walls = [w for w in building.get("walls") or [] if w.get("level_id") == level["id"] and w.get("exterior")]
    outline, _ = geom2d.wall_outline([w for w in building.get("walls") or [] if w.get("level_id") == level["id"]])
    heights = []
    for w in walls:
        mid = G.segment_midpoint(w["start"], w["end"])
        nx, ny = G.unit_normal_left(w["start"], w["end"])
        half = float(w["thickness"]) / 2.0
        for s in (1.0, -1.0):
            p = (mid[0] + s * nx * half, mid[1] + s * ny * half)
            q = (mid[0] + s * nx * (half + 0.05), mid[1] + s * ny * (half + 0.05))
            if outline and not G.point_in_polygon(q, outline):
                heights.append(top_z(model, *p) - float(level["elevation"]))
    if not heights:
        return None
    derived = min(heights)
    return {"drawn": drawn, "derived": round(derived, 4), "difference": round(derived - drawn, 4)}


TERRACE_MODES = ("auto", "cut", "closed")


def terrace_decisions(roof: dict, building: dict, mode: str = "auto") -> tuple[dict, list[dict], list[str]]:
    """Which roof terraces are cut into the roof (pure; docs/milestone11.md §1.1 E6, decision D5, brief
    ``roof_terraces``): ``cut`` keeps every terrace opening, ``closed`` drops them (the roof runs over the terrace
    rooms; their outer walls become knee walls), ``auto`` cuts a terrace when the plan of its level draws it as a
    room with a door to it (``cameras.room_openings``: a door on the room's edge), else keeps the roof closed.
    The section is vector geometry and the terrace a label (trust order): when the roof has a drawn section
    (``profile``) that runs over the terrace, the conflict is listed either way. Returns ``(roof, decisions,
    warnings)``: a copy of the roof with the kept openings, ``[{"opening_id", "room_id", "decision": cut |
    closed, "reason", "doors", "conflict"}]`` and one warning per conflict."""
    from wenart.blender import cameras

    mode = mode if mode in TERRACE_MODES else "auto"
    rooms = {r["id"]: r for r in building.get("rooms") or []}
    kept, decisions, warnings = [], [], []
    prof = roof.get("profile") if isinstance(roof.get("profile"), dict) else None
    for o in roof.get("openings") or []:
        if o.get("kind") == "light_well":
            kept.append(o)            # 6 Nov 2026: the roof is open over a light well; it is no terrace to decide
            continue
        room = rooms.get(o.get("room_id"))
        doors = []
        if room is not None and len(room.get("polygon") or []) >= 3:
            doors = [x["id"] for x in cameras.room_openings(room, [tuple(p[:2]) for p in room["polygon"]], building)
                     if x.get("type") == "door"]
        if mode == "cut":
            cut, why = True, "brief roof_terraces: cut"
        elif mode == "closed":
            cut, why = False, "brief roof_terraces: closed"
        elif doors:
            cut, why = True, (f"brief roof_terraces: auto: the plan draws {o.get('room_id')} as a room with a door to "
                              f"it ({', '.join(doors)})")
        else:
            cut, why = False, (f"brief roof_terraces: auto: {o.get('room_id') or 'the terrace'} has no door on the "
                               f"plan: the roof stays closed")
        conflict = None
        if prof is not None:
            conflict = (f"roof terrace {o.get('id')} ({o.get('room_id')}): the plan labels a terrace, the section "
                        f"{prof.get('region_id') or ''} draws the roof closed over it; "
                        + ("cut into the roof" if cut else "the roof is kept closed") + f" ({why})")
            warnings.append(conflict)
        decisions.append({"opening_id": o.get("id"), "room_id": o.get("room_id"), "decision": "cut" if cut else "closed",
                          "reason": why, "doors": doors, "conflict": conflict})
        if cut:
            kept.append(o)
    out = dict(roof, openings=kept)
    return out, decisions, warnings


# The roof keys the agent may change (docs/milestone11.md §17.3 ``agent_overrides.exterior.roof``).
OVERRIDE_TYPES = ("flat", "gable", "hip", "mansard", "gambrel", "shed")


def override_of(building: dict) -> Optional[dict]:
    """The agent's roof override of a building (``agent_overrides.exterior.roof``, §17.3), None without one. Here
    (not only in ``overrides``) so the gate's import closure stays roof.py (wenart/run/stages.py GATE_CODE)."""
    ov = building.get("agent_overrides") if isinstance(building, dict) else None
    ext = ov.get("exterior") if isinstance(ov, dict) and isinstance(ov.get("exterior"), dict) else {}
    r = ext.get("roof")
    return r if isinstance(r, dict) and r else None


def apply_override(roof: Optional[dict], override: Optional[dict]) -> tuple[Optional[dict], list[dict]]:
    """The roof with the agent's ``exterior.roof`` override on top (pure; §17.3: ``{type, pitch_deg, overhang_m}``,
    every key optional): ``type`` replaces the type; ``pitch_deg`` the first pitch; ``overhang_m`` the overhang,
    and the roof outline is then grown from the walls (a drawn outline fixes the overhang). Each change is
    ``{"field", "value", "was", "reason"}`` (method ``ai`` on the value). No override: the roof unchanged. A key
    whose value the drawing gives (``_drawn``, ``_drawn_type``, ``_drawn_outline``) is refused: the roof lists it in
    ``override_refused`` (24 Oct 2026)."""
    if not isinstance(override, dict) or not override or roof is None:
        return roof, []
    out = dict(roof)
    changes = []
    note = "agent override (docs/milestone11.md §17.3)"
    # 24 Oct 2026 (real04: the agent's 45 degree, 0.8 m override replaced the drawn 32.5 / 11.3 degree mansard, its
    # outline and its 5.8 m ridge: the roof stood 1.35 m too high). CLAUDE.md evidence rules: the drawn geometry is
    # the anchor; an override of a drawn value is refused and listed (``override_refused``), the rest applies.
    refused = []
    override = dict(override)
    for key, drawn in (("type", _drawn_type(roof)), ("pitch_deg", _drawn((roof.get("pitches_deg") or [None])[0])),
                       ("overhang_m", _drawn(roof.get("overhang")) or _drawn_outline(roof))):
        if key in override and drawn and not (key == "type" and override[key] == roof.get("type")):
            refused.append({"field": key, "value": override.pop(key), "kept": drawn,
                            "reason": f"{note}: refused, the drawing gives {key} ({drawn}); the drawn geometry is "
                                      f"the anchor (CLAUDE.md evidence rules)"})
    if refused:
        out["override_refused"] = refused
    if override.get("type") in OVERRIDE_TYPES:
        changes.append({"field": "type", "value": override["type"], "was": roof.get("type"), "reason": note})
        out["type"], out["type_source"] = override["type"], "agent"
    if isinstance(override.get("pitch_deg"), (int, float)) and not isinstance(override.get("pitch_deg"), bool):
        p = float(override["pitch_deg"])
        old = [dict(x) if isinstance(x, dict) else x for x in roof.get("pitches_deg") or []]
        new = {"value": p, "method": "ai", "confidence": 1.0, "evidence": [], "note": note}
        out["pitches_deg"] = [new] + old[1:]
        changes.append({"field": "pitch_deg", "value": p, "was": _value(old[0]) if old else None, "reason": note})
        if out.get("profile"):        # the section's own pitch would win over the plan's pitch: the agent's wins
            out["profile"] = None
            changes.append({"field": "profile", "value": None, "was": "section profile",
                            "reason": note + ": the agent's pitch replaces the section's tiers"})
        out["ridge_height"] = None
    if isinstance(override.get("overhang_m"), (int, float)) and not isinstance(override.get("overhang_m"), bool):
        h = float(override["overhang_m"])
        changes.append({"field": "overhang_m", "value": h, "was": _value(roof.get("overhang")), "reason": note})
        out["overhang"] = {"value": h, "method": "ai", "confidence": 1.0, "evidence": [], "note": note}
        out["outline"] = None
        out["openings"] = [dict(o) for o in roof.get("openings") or []]
    return out, changes


DRAWN_METHODS = ("vector", "ocr", "dimension")


def _drawn(entry) -> Optional[str]:
    """``"<method> <value>"`` when a roof value is drawn (method vector / ocr / dimension, confidence 0.9 or more),
    else None."""
    if isinstance(entry, dict) and entry.get("method") in DRAWN_METHODS and entry.get("value") is not None \
            and float(entry.get("confidence") or 0.0) >= 0.9:
        return f"{entry['method']} {entry['value']}"
    return None


def _drawn_type(roof: dict) -> Optional[str]:
    """The roof type when the drawing gives it (``type_source`` a drawing rule, not assumed / agent / default)."""
    src = str(roof.get("type_source") or "")
    if roof.get("type") in (None, "other") or src in ("", "assumed", "agent", "default", "inferred", "brief"):
        return None
    return f"{src} {roof['type']}"


# 27 Oct 2026: the eaves outline read from a roof plan (``wenart.sheets.exterior.roof_plan_outline``) is drawn too
DRAWN_OUTLINE_RULES = ("roof_outline", "roof_plan_outline")


def _drawn_outline(roof: dict) -> Optional[str]:
    if len(roof.get("outline") or []) >= 3 and any(isinstance(e, dict) and e.get("rule") in DRAWN_OUTLINE_RULES
                                                   for e in roof.get("evidence") or []):
        return "drawn roof outline"
    return None


OPENING_ROOF_GAP = 0.05          # an opening with an assumed height stops this far under the roof underside
MIN_OPENING_HEIGHT = {"window": 0.4, "door": 1.6}


def clip_openings_to_roof(building: dict, level: dict, model: Optional[dict]) -> list[dict]:
    """E8 (docs/milestone11.md §1.1): the doors and windows of the level under the roof whose height is not drawn
    (assumed: ``null`` or listed in the opening's ``assumed``) and whose top would reach over the roof underside
    at their wall are clipped ``OPENING_ROOF_GAP`` under it (pure). The underside is sampled at both ends of the
    opening on both wall faces (the lowest counts). A window whose clipped height is under
    ``MIN_OPENING_HEIGHT`` also lowers an assumed sill. Returns ``[{"opening_id", "height", "sill_height",
    "was", "underside_z", "reason", "fits"}]``; ``apply_clips`` writes them into a building copy. A drawn
    height is never changed (``build.openings_through_roof`` warns about it)."""
    from wenart.blender import shell

    walls = {w["id"]: w for w in building.get("walls") or [] if level is not None and w.get("level_id") == level["id"]}
    cut = wall_cut(model, list(walls.values())) if model else None
    if not cut or level is None or model.get("over_level_id") != level["id"]:
        return []
    out = []
    floor_z = float(level["elevation"])
    for o in building.get("openings") or []:
        wall = walls.get(o.get("wall_id"))
        if o.get("level_id") != level["id"] or wall is None or o.get("type") not in ("door", "window"):
            continue
        listed = o.get("assumed") or ()
        height_assumed = o.get("height") is None or "height" in listed
        if not height_assumed:
            continue
        bottom, top, _ = shell.opening_vertical(o, level, False)
        cx, cy, _ = shell.opening_centre_on_wall(o, wall)
        ux, uy = _unit(wall)
        nx, ny = -uy, ux
        half_w, half_t = float(o["width"]) / 2.0, float(wall["thickness"]) / 2.0
        corners = [(cx + ux * a + nx * b, cy + uy * a + ny * b) for a in (-half_w, half_w) for b in (-half_t, half_t)]
        under = min(surface_z(cut_planes_for(cut, wall["id"], wall, p), *p) for p in corners)
        limit = under - OPENING_ROOF_GAP
        if top <= limit + 1e-6:
            continue
        sill = bottom - floor_z
        height = limit - bottom
        sill_assumed = o["type"] == "window" and (o.get("sill_height") is None or "sill_height" in listed)
        minimum = MIN_OPENING_HEIGHT[o["type"]]
        if height < minimum and sill_assumed:
            sill = max(0.0, limit - floor_z - minimum)
            height = limit - floor_z - sill
        fits = height >= minimum - 1e-6
        reason = (f"{o['type']} height not drawn: its top {top - floor_z:.2f} m above the floor would reach over the "
                  f"roof underside ({under - floor_z:.2f} m) at its wall; clipped {OPENING_ROOF_GAP:.2f} m under it "
                  f"(docs/milestone11.md §1.1 E8)" + ("" if fits else "; still lower than a usable "
                                                        f"{o['type']} (needs a dormer: review)"))
        out.append({"opening_id": o["id"], "height": round(max(height, 0.05), 4), "sill_height": round(sill, 4),
                    "was": {"height": round(top - bottom, 4), "sill_height": round(bottom - floor_z, 4)},
                    "underside_z": round(under, 4), "reason": reason, "fits": fits})
    return out


def opening_head_limit(model: Optional[dict], level: Optional[dict], wall: dict, opening: dict) -> Optional[float]:
    """How high over the floor an opening's head may reach under the roof at its wall (the lowest roof underside at
    its two ends on both wall faces, ``OPENING_ROOF_GAP`` under it, as ``clip_openings_to_roof`` clips); None when
    the roof is not over this level (pure). The architect's answers size windows with it (25 Oct 2026)."""
    from wenart.blender import shell

    cut = wall_cut(model, [wall]) if model else None
    if not cut or level is None or model.get("over_level_id") != level["id"]:
        return None
    cx, cy, _ = shell.opening_centre_on_wall(opening, wall)
    ux, uy = _unit(wall)
    nx, ny = -uy, ux
    half_w, half_t = float(opening["width"]) / 2.0, float(wall.get("thickness") or 0.2) / 2.0
    corners = [(cx + ux * a + nx * b, cy + uy * a + ny * b) for a in (-half_w, half_w) for b in (-half_t, half_t)]
    under = min(surface_z(cut_planes_for(cut, wall.get("id"), wall, p), *p) for p in corners)
    return under - OPENING_ROOF_GAP - float(level["elevation"])


def _unit(wall: dict) -> tuple[float, float]:
    (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
    n = math.hypot(x1 - x0, y1 - y0) or 1.0
    return (x1 - x0) / n, (y1 - y0) / n


def apply_clips(building: dict, clips: Sequence[dict]) -> dict:
    """A copy of ``building`` with the clipped openings of ``clip_openings_to_roof`` (height, and a lowered sill,
    both listed in the opening's ``assumed``)."""
    if not clips:
        return building
    by_id = {c["opening_id"]: c for c in clips}
    openings = []
    for o in building.get("openings") or []:
        c = by_id.get(o.get("id"))
        if c is None:
            openings.append(o)
            continue
        listed = list(o.get("assumed") or [])
        new = dict(o, height=c["height"], clipped_by_roof=c["reason"])
        if "height" not in listed:
            listed.append("height")
        if o.get("type") == "window" and abs(c["sill_height"] - c["was"]["sill_height"]) > 1e-6:
            new["sill_height"] = c["sill_height"]
            if "sill_height" not in listed:
                listed.append("sill_height")
        new["assumed"] = listed
        openings.append(new)
    return dict(building, openings=openings)


def flat_roof(building: dict) -> dict:
    """The roof of a building whose pipeline found no roof (``roof: null``, §1.6b row 13): a flat roof over
    the top level on its walls' outline, its height and thickness assumed (``derive``)."""
    levels = building.get("levels") or []
    top = max(levels, key=lambda lv: float(lv.get("elevation") or 0.0)) if levels else None
    return {"type": "flat", "type_source": "assumed", "over_level_id": top["id"] if top else None, "outline": None,
            "planes": [], "openings": [], "evidence": [],
            "assumed": ["no roof evidence: a flat roof over the top level (height, outline and thickness assumed)"]}


def underside(model: dict) -> list[Plane]:
    """The roof underside planes (each plane lowered by the roof thickness, square to it)."""
    return [lowered(e, model["thickness"]) for e in model["equations"]]


def ceiling_planes(model: dict, level: dict) -> list[Plane]:
    """The ceiling of the rooms under the roof: the underside ``CEILING_GAP`` lower, and the level's flat
    ceiling (``elevation + ceiling_height``, where the section shows a flat part; an attic whose ceiling
    height reaches the roof keeps the sloped faces only)."""
    flat = float(level["elevation"]) + float(level["ceiling_height"])
    return [(a, b, c - CEILING_GAP) for a, b, c in underside(model)] + [(0.0, 0.0, flat)]


def in_opening(model: dict, x: float, y: float) -> bool:
    return any(G.point_in_polygon((x, y), o["polygon"]) for o in model.get("openings") or [])


def covers(model: dict, x: float, y: float) -> bool:
    """True when the roof is over ``(x, y)``: inside the outline and in no roof opening."""
    return G.point_in_polygon((x, y), model["outline"]) and not in_opening(model, x, y)


# --------------------------------------------------------------------------
# Meshes (pure)
# --------------------------------------------------------------------------

# The plane-surface helpers live in geom2d (shell.py uses them for slabs, sloped ceilings and knee walls).
surface_pieces = geom2d.surface_pieces
lift = geom2d.lift
edge_breaks = geom2d.edge_breaks
side_faces = geom2d.side_faces
_mesh = geom2d.mesh_from_faces
clip_solid_below = geom2d.clip_solid_below

SLOT_COVERING, SLOT_SOFFIT, SLOT_FASCIA = 0, 1, 2


def roof_solid(model: dict) -> tuple[list, list, list[int]]:
    """``(verts, faces, slots)`` of the roof: the covering on top (slot 0), the soffit under it (slot 1)
    and the edges (slot 2: eaves fascia and the sides of the roof terraces cut into it). 31 Oct 2026: the roof is
    cut cleanly where a dormer sits (``model["dormers"]``' ``hole``, ``dormers.py``; a dormer on its facade cuts the
    overhang in front of it down to the eaves, whose cut edges get the fascia)."""
    top = list(model["equations"])
    bottom = underside(model)
    holes = [o["polygon"] for o in model.get("openings") or []]
    holes += [d["hole"] for d in model.get("dormers") or [] if len(d.get("hole") or []) >= 3]
    outer = geom2d.ccw(model["outline"])
    if model.get("parts"):
        return _parts_solid(model, outer, holes, top, bottom)
    faces = [(lift(poly, top[i], True), SLOT_COVERING) for i, poly in surface_pieces(outer, holes, top)]
    faces += [(lift(poly, bottom[i], False), SLOT_SOFFIT) for i, poly in surface_pieces(outer, holes, bottom)]
    # Terrace openings reach over the eaves (§1.6b row 13): only the edges of what is left get a fascia.
    for p, q in geom2d.region_boundary(outer, holes):
        faces += [(f, SLOT_FASCIA) for f in geom2d.segment_side_faces(p, q, top, bottom)]
    for verts, idx in parapet_ring(model):           # Milestone 12: flat_cut
        faces += [([verts[i] for i in f], SLOT_FASCIA) for f in idx]
    return _mesh(faces)


def _boundary_runs(p, q, faces: Sequence[Sequence], tol: float = 1e-6) -> list[tuple[tuple, tuple]]:
    """The edge ``p``-``q`` split at every face corner on it (the roof is one plane along each run; pure)."""
    length = G.distance(p, q)
    if length < 1e-9:
        return []
    ts = {0.0, 1.0}
    for _g, lp in faces:
        for c in lp:
            if G.point_segment_distance(c, p, q) <= tol:
                t = ((c[0] - p[0]) * (q[0] - p[0]) + (c[1] - p[1]) * (q[1] - p[1])) / (length * length)
                if 1e-9 < t < 1.0 - 1e-9:
                    ts.add(t)
    ts = sorted(ts)
    pt = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in ts]
    return [(a, b) for a, b in zip(pt, pt[1:]) if G.distance(a, b) > 1e-7]


def _parts_solid(model: dict, outer, holes, top: Sequence[Plane], bottom: Sequence[Plane]
                 ) -> tuple[list, list, list[int]]:
    """``roof_solid`` of a stepped hip roof (27 Oct 2026, pure): every face (``merged_faces``) on its plane, the
    soffit on its lowered plane, the fascia along the outline and the terrace edges between the roof's top and its
    underside (``parts_z``), split where a face corner meets the edge."""
    faces = []
    for g, lp in model["faces"]:
        for piece in geom2d.convex_pieces(lp, [h for h in holes if len(h) >= 3]):
            faces.append((lift(piece, top[g], True), SLOT_COVERING))
            faces.append((lift(piece, bottom[g], False), SLOT_SOFFIT))
    parts = model["parts"]
    drop = max(float(model["thickness"]) * math.sqrt(1.0 + e[0] * e[0] + e[1] * e[1]) for e in top)
    for p, q in geom2d.region_boundary(outer, holes):
        for a, b in _boundary_runs(p, q, model["faces"]):
            za, zb = parts_z(parts, *a), parts_z(parts, *b)
            if za is None or zb is None:
                continue
            faces.append(([(a[0], a[1], za - drop), (b[0], b[1], zb - drop), (b[0], b[1], zb), (a[0], a[1], za)],
                          SLOT_FASCIA))
    return _mesh(faces)


RIDGE_CAP = {"radius": 0.13, "segments": 8, "sink": 0.04, "min_length": 0.4, "break_cos": 0.7}


def ridge_lines(model: dict) -> list[tuple[tuple, tuple]]:
    """The ridges and hips of a pitched roof (pure; 24 Oct 2026): the 3D edges two roof planes share on the covering
    (``surface_pieces`` of the top equations; the outer surface is the lowest plane, so every shared edge is a
    ridge, a hip or a break line) but the break lines (both planes falling the same way, ``break_cos``). [] for a
    flat roof."""
    if model.get("type") in ("flat", None, "vault") or model.get("kind") == "flat_cut" or not model.get("equations"):
        return []                                        # round S8: a vault's facets are one curved sheet, no ridge tiles
    top = list(model["equations"])
    holes = [o["polygon"] for o in model.get("openings") or []]
    parts = model.get("parts")
    # 27 Oct 2026: a stepped hip roof's faces (one per eaves edge) meet in ridges, hips and valleys
    pieces = [(g, lp) for g, lp in model["faces"]] if parts else \
        geom2d.surface_pieces(geom2d.ccw(model["outline"]), holes, top)

    segs = []                                            # (plane, a, b) of every piece edge
    for i, poly in pieces:
        n = len(poly)
        for k in range(n):
            a, b = poly[k], poly[(k + 1) % n]
            if G.distance(a, b) >= 1e-6:
                segs.append((i, (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))))
    tol = 1e-3
    found: dict = {}
    for x in range(len(segs)):
        i, a, b = segs[x]
        length = G.distance(a, b)
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        for y in range(x + 1, len(segs)):
            j, c, d = segs[y]
            if j == i:
                continue
            # collinear: c and d on the line through a, b; then the overlap of the two along it
            if abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux) > tol or abs((d[0] - a[0]) * uy - (d[1] - a[1]) * ux) > tol:
                continue
            tc = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
            td = (d[0] - a[0]) * ux + (d[1] - a[1]) * uy
            t0, t1 = max(0.0, min(tc, td)), min(length, max(tc, td))
            if t1 - t0 < RIDGE_CAP["min_length"]:
                continue
            p0 = (round(a[0] + ux * t0, 4), round(a[1] + uy * t0, 4))
            p1 = (round(a[0] + ux * t1, 4), round(a[1] + uy * t1, 4))
            found[tuple(sorted((p0, p1)))] = (min(i, j), max(i, j))
    out = []
    for (a, b), (i, j) in sorted(found.items()):
        grads = [(top[i][0], top[i][1]), (top[j][0], top[j][1])]
        norms = [math.hypot(*g) for g in grads]
        if min(norms) > 1e-6 and (grads[0][0] * grads[1][0] + grads[0][1] * grads[1][1]) / (norms[0] * norms[1]) \
                > RIDGE_CAP["break_cos"]:
            continue                                     # a break line (mansard, gambrel): both planes fall one way
        if parts and _valley(parts, a, b):
            continue                                     # a valley takes no ridge tiles
        if parts and in_opening(model, *G.segment_midpoint(a, b)):
            continue                                     # the faces run on under a roof terrace: no tiles there
        za = min(geom2d.plane_z(top[k], *a) for k in (i, j))
        zb = min(geom2d.plane_z(top[k], *b) for k in (i, j))
        out.append(((a[0], a[1], za), (b[0], b[1], zb)))
    return out


def _valley(parts: Sequence[dict], a, b, step: float = 0.05) -> bool:
    """True when the crease ``a``-``b`` of a stepped hip roof is a valley: its middle lies lower than the roof on both
    sides of it (a ridge or a hip lies higher; pure)."""
    m = G.segment_midpoint(a, b)
    nx, ny = G.unit_normal_left(a, b)
    zm = parts_z(parts, *m)
    zl = parts_z(parts, m[0] + nx * step, m[1] + ny * step)
    zr = parts_z(parts, m[0] - nx * step, m[1] - ny * step)
    if zm is None or zl is None or zr is None:
        return False
    return zm < (zl + zr) / 2.0 - 1e-6


def ridge_caps(model: dict) -> tuple[list, list]:
    """``(verts, faces)`` of the ridge and hip caps (pure): a half-round tile line of ``RIDGE_CAP["radius"]`` along
    every ``ridge_lines`` edge, sunk ``sink`` into the covering, closed at both ends."""
    r, seg, sink = RIDGE_CAP["radius"], RIDGE_CAP["segments"], RIDGE_CAP["sink"]
    verts: list = []
    faces: list = []
    for a, b in ridge_lines(model):
        d = [b[i] - a[i] for i in range(3)]
        length = math.sqrt(sum(c * c for c in d))
        if length < 1e-6:
            continue
        u = [c / length for c in d]
        side = [u[1], -u[0], 0.0]                          # horizontal, square to the edge
        sl = math.hypot(side[0], side[1]) or 1.0
        side = [side[0] / sl, side[1] / sl, 0.0]
        up = [side[1] * u[2] - side[2] * u[1], side[2] * u[0] - side[0] * u[2], side[0] * u[1] - side[1] * u[0]]
        if up[2] < 0:
            up = [-c for c in up]
        base = len(verts)
        for end in (a, b):
            for k in range(seg + 1):
                t = math.pi * k / seg
                c, s_ = math.cos(t) * r, math.sin(t) * r - sink
                verts.append(tuple(end[i] + side[i] * c + up[i] * s_ for i in range(3)))
        m = seg + 1
        for k in range(seg):
            faces.append([base + k, base + k + 1, base + m + k + 1, base + m + k])
        faces.append([base + k for k in range(m)][::-1])
        faces.append([base + m + k for k in range(m)])
    return verts, faces


def parapet_ring(model: dict) -> list[tuple[list, list]]:
    """The parapet of a ``flat_cut`` roof (Milestone 12, pure): one box per outline edge, ``parapet_thickness``
    inside the outline, from the roof top up by ``model["parapet"]``; [] for any other roof."""
    h = float(model.get("parapet") or 0.0)
    if h <= 0 or not model.get("equations") or not (model.get("kind") == "flat_cut" or model.get("type") == "flat"):
        return []
    t = DEFAULTS["parapet_thickness"]
    pts = geom2d.ccw(model["outline"])
    out = []
    for i in range(len(pts)):
        p, q = pts[i], pts[(i + 1) % len(pts)]
        length = G.distance(p, q)
        if length < 1e-6:
            continue
        ux, uy = (q[0] - p[0]) / length, (q[1] - p[1]) / length
        nx, ny = -uy, ux                                     # counter-clockwise: left of the edge is inside
        mid = G.segment_midpoint(p, q)
        z0 = min(geom2d.plane_z(e, *mid) for e in model["equations"])
        out.append(geom2d.box((mid[0] + nx * t / 2.0, mid[1] + ny * t / 2.0, z0 + h / 2.0), (length, t, h),
                              math.degrees(math.atan2(uy, ux))))
    return out


def ceiling_faces(polygon, holes, planes: Sequence[Plane]) -> tuple[list, list]:
    """``(verts, faces)`` of a room ceiling under a roof: the room minus ``holes`` on the lowest of ``planes``
    (``ceiling_planes``), facing down."""
    return geom2d.sloped_faces(polygon, holes, planes, facing_up=False)


def wall_cut(model: dict, walls: Optional[Sequence[dict]] = None) -> Optional[dict]:
    """What the walls under the roof are cut with (``shell.build_walls``): ``{"planes": the roof underside,
    "top": the ridge}``; None for a roof that is not convex (its walls keep their level height). A stepped hip roof
    (``parts``, 27 Oct 2026) also gives ``wall_planes``: per wall of ``walls`` the underside of the part over it
    (``cut_planes_for``). 31 Oct 2026: under a dormer (``model["dormers"]``, ``dormers.py``) a wall of ``walls`` is
    cut by the dormer's underside along its stretch inside the dormer (``wall_spans``: the wall rises to the dormer's
    ceiling there; a facade wall under a dormer on its facade is the dormer's front face), so its doors and windows
    keep their height (``clip_openings_to_roof``, ``opening_head_limit`` read the same spans); ``dormers`` (their inner
    region and underside) lets ``cut_planes_for`` find a dormer over a point of a wall not in ``walls``."""
    if not model or not model.get("equations"):
        return None
    if model.get("parts"):
        return _parts_wall_cut(model, walls or [])
    if not model.get("convex"):
        return None
    cut = {"planes": underside(model), "top": max([float(p[2]) for pl in model["planes"] for p in pl["points"]]
                                                  + [float(model.get("ridge_z") or 0.0)]),   # UL234: a raised slope
           "outline": model.get("outline")}
    if model.get("dormers"):
        cut["dormers"] = [{"id": d.get("id"), "inner": d["inner"], "under": tuple(d["under"])}
                          for d in model["dormers"] if len(d.get("inner") or []) >= 3 and d.get("under")]
        if walls:
            from wenart.blender import dormers as DM

            spans = DM.wall_spans(walls, model["dormers"], cut["planes"])
            if spans:
                cut["wall_spans"] = spans
    return cut


WALL_SAMPLE_M = 0.05             # a wall under a stepped roof is followed this fine for the part over it ...
WALL_SPLIT_M = 0.001             # ... and each change of part found to a millimetre


def _wall_spans(parts: Sequence[dict], unders: Sequence[Sequence[Plane]], eaves_under: Plane, wall: dict
                ) -> list[dict]:
    """``[{"t0", "t1", "planes"}]`` along a wall's centre line (``t`` 0..1 from its start; pure): the stretches where
    one part of a stepped hip roof is the highest over it, each with that part's underside planes (a stretch under no
    part ends at the eaves' underside, ``eaves_under``). A part that ties with the current one keeps it (no
    flicker between two parts sharing an eaves line)."""
    (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
    length = math.hypot(x1 - x0, y1 - y0)

    def best(t: float, keep: Optional[int]) -> Optional[int]:
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        vals = [(min(plane_z(e, x, y) for e in unders[k]), k) for k, p in enumerate(parts) if _in_part(p, x, y)]
        if not vals:
            return None
        top = max(v for v, _k in vals)
        tied = [k for v, k in vals if v >= top - 1e-7]
        return keep if keep in tied else tied[0]

    n = max(2, int(math.ceil(length / WALL_SAMPLE_M)))
    spans, t_start, cur = [], 0.0, best(0.0, None)
    prev = 0.0
    for i in range(1, n + 1):
        t = i / n
        k = best(t, cur)
        if k != cur:
            lo, hi = prev, t
            while (hi - lo) * length > WALL_SPLIT_M:
                mid = (lo + hi) / 2.0
                if best(mid, cur) == cur:
                    lo = mid
                else:
                    hi = mid
            spans.append((t_start, (lo + hi) / 2.0, cur))
            t_start, cur = (lo + hi) / 2.0, k
        prev = t
    spans.append((t_start, 1.0, cur))
    return [{"t0": round(a, 9), "t1": round(b, 9), "planes": list(unders[k]) if k is not None else [eaves_under]}
            for a, b, k in spans if b - a > 1e-9]


def _parts_wall_cut(model: dict, walls: Sequence[dict]) -> dict:
    """``wall_cut`` of a stepped hip roof (pure): per wall the stretches along it under each part
    (``_wall_spans``): ``wall_spans`` when the part over it changes along it (the wall is built as pieces side by
    side, ``shell.wall_pieces``), and ``wall_planes`` (the planes of its longest stretch). A wall under no part ends at
    the eaves' underside. ``planes`` are the largest part's (a caller without the wall's id)."""
    t = float(model["thickness"])
    parts = model["parts"]
    unders = [[lowered(e, t) for e in p["equations"]] for p in parts]
    eaves_under = (0.0, 0.0, float(model["eaves_z"]) - t)
    per: dict = {}
    spans: dict = {}
    for w in walls:
        try:
            got = _wall_spans(parts, unders, eaves_under, w)
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        if not got:
            continue
        per[w["id"]] = max(got, key=lambda s: s["t1"] - s["t0"])["planes"]
        if len(got) > 1:
            spans[w["id"]] = got
    return {"planes": unders[0], "top": max(float(p[2]) for pl in model["planes"] for p in pl["points"]),
            "wall_planes": per, "wall_spans": spans}


def cut_planes_for(cut: Optional[dict], wall_id, wall: Optional[dict] = None, at=None) -> Optional[list]:
    """The underside planes that cut the wall ``wall_id`` (``wall_cut``: under a stepped hip roof the stretch of the
    wall at the point ``at`` when ``wall`` is given, else its own; else the roof's); None without a cut (pure)."""
    if not cut:
        return None
    spans = (cut.get("wall_spans") or {}).get(wall_id)
    if spans and wall is not None and at is not None:
        (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
        den = (x1 - x0) ** 2 + (y1 - y0) ** 2
        if den > 1e-18:
            t = ((at[0] - x0) * (x1 - x0) + (at[1] - y0) * (y1 - y0)) / den
            for s in spans:
                if s["t0"] - 1e-9 <= t <= s["t1"] + 1e-9:
                    return s["planes"]
    elif cut.get("dormers") and at is not None:
        # 31 Oct 2026: a wall ``wall_cut`` was not given: the dormer over the point (on the wall's centre line, as
        # ``wall_spans`` measures it) cuts it there (dormers.py)
        px, py = float(at[0]), float(at[1])
        if wall is not None:
            (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
            den = (x1 - x0) ** 2 + (y1 - y0) ** 2
            if den > 1e-18:
                t = ((px - x0) * (x1 - x0) + (py - y0) * (y1 - y0)) / den
                px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        for d in cut["dormers"]:
            if G.point_in_polygon((px, py), d["inner"]):
                return [tuple(d["under"])]
    return (cut.get("wall_planes") or {}).get(wall_id) or cut["planes"]


def base_top_z(model: dict, x: float, y: float) -> float:
    """The main roof's top surface at ``(x, y)``, without its dormers (pure): a stepped hip roof's highest part over
    the point (``parts_z``), else the lowest plane (a convex roof)."""
    if model.get("parts"):
        z = parts_z(model["parts"], x, y)
        if z is not None:
            return z
    return surface_z(model["equations"], x, y)


def _dormer_z(model: dict, x: float, y: float, key: str, poly_key: str) -> Optional[float]:
    """The highest dormer surface ``key`` (``top`` / ``under``) whose ``poly_key`` region holds ``(x, y)``; None."""
    best = None
    for d in model.get("dormers") or ():
        poly = d.get(poly_key) or []
        if len(poly) >= 3 and d.get(key) and G.point_in_polygon((x, y), poly):
            z = plane_z(d[key], x, y)
            best = z if best is None else max(best, z)
    return best


def top_z(model: dict, x: float, y: float) -> float:
    """The roof's top surface at ``(x, y)`` (pure): a stepped hip roof's highest part over the point (``parts_z``),
    else the lowest plane (a convex roof). 31 Oct 2026: a dormer's roof where it stands over the main roof
    (``model["dormers"]``' ``roof_poly``, ``dormers.py``)."""
    z = base_top_z(model, x, y)
    dz = _dormer_z(model, x, y, "top", "roof_poly")
    return z if dz is None else max(z, dz)


def underside_z(model: dict, x: float, y: float) -> float:
    """The roof's underside at ``(x, y)`` (pure; ``top_z`` the roof thickness lower, square to the slope). 31 Oct
    2026: under a dormer (its ``footprint``) the dormer roof's underside."""
    dz = _dormer_z(model, x, y, "under", "footprint")
    if model.get("parts"):
        drop = max(float(model["thickness"]) * math.sqrt(1.0 + e[0] * e[0] + e[1] * e[1])
                   for e in model["equations"])
        z = parts_z(model["parts"], x, y, drop)
        if z is not None:
            return z if dz is None else max(z, dz)
    z = surface_z(underside(model), x, y)
    return z if dz is None else max(z, dz)


def _flat_ceiling_clash(model: dict, building: dict, level: Optional[dict]) -> Optional[tuple[float, float]]:
    """``(lowest underside over the level's rooms, the level's flat ceiling)`` when the flat ceiling reaches over the
    underside of a stepped hip roof at a room corner (its ceilings stay flat), else None (pure)."""
    if level is None or level.get("ceiling_height") is None:
        return None
    flat = float(level["elevation"]) + float(level["ceiling_height"])
    pts = [tuple(p[:2]) for r in building.get("rooms") or [] if r.get("level_id") == level["id"]
           for p in r.get("polygon") or [] if covers(model, float(p[0]), float(p[1]))]
    if not pts:
        return None
    low = min(underside_z(model, x, y) for x, y in pts)
    return (low, flat) if low < flat - 1e-3 else None


# --------------------------------------------------------------------------
# Roof terraces: parapets
# --------------------------------------------------------------------------

def segment_inside(a, b, polygon) -> list[tuple[float, float]]:
    """``[(t0, t1)]``: the stretches of the segment ``a``-``b`` (parameters 0..1) inside ``polygon`` (its
    convex pieces clip the segment; touching stretches are joined)."""
    spans = []
    ax, ay, bx, by = float(a[0]), float(a[1]), float(b[0]), float(b[1])
    for piece in geom2d.convex_pieces(polygon):
        t0, t1 = 0.0, 1.0
        n = len(piece)
        for i in range(n):
            p, q = piece[i], piece[(i + 1) % n]
            nx, ny = G.unit_normal_left(p, q)                 # into the counter-clockwise piece
            da = (ax - p[0]) * nx + (ay - p[1]) * ny
            db = (bx - p[0]) * nx + (by - p[1]) * ny
            if da < -1e-9 and db < -1e-9:
                t0, t1 = 1.0, 0.0
                break
            if abs(da - db) > 1e-12:
                t = da / (da - db)
                if da < 0:
                    t0 = max(t0, t)
                elif db < 0:
                    t1 = min(t1, t)
        if t1 - t0 > 1e-6:
            spans.append((t0, t1))
    spans.sort()
    joined: list[list[float]] = []
    for t0, t1 in spans:
        if joined and t0 <= joined[-1][1] + 1e-6:
            joined[-1][1] = max(joined[-1][1], t1)
        else:
            joined.append([t0, t1])
    return [(round(a0, 9), round(a1, 9)) for a0, a1 in joined]


def _outer_walls_outline(walls) -> list:
    """The outer outline of a level's outer walls (``geom2d.wall_outline``; [] when there is none)."""
    ext = [w for w in walls if w.get("exterior") and w.get("start") and w.get("end")]
    if not ext:
        return []
    try:
        loop, _method = geom2d.wall_outline(ext)
    except (KeyError, TypeError, ValueError):
        return []
    return [tuple(q[:2]) for q in loop] if len(loop) >= 3 else []


def parapet_cuts(model: dict, building: dict, level: dict) -> dict[str, list[dict]]:
    """Where the walls under a roof terrace end at the parapet (pure; §1.6b row 13): per wall id the
    stretches of its centre line under a roof opening, ``{"t0", "t1", "z_top", "opening_id", "source"}`` (t
    from the wall's start). The walls are the opening's ``parapet_wall_ids``, else the outer walls of the level
    whose centre line runs under the opening; their top there is the terrace floor + the parapet height
    (drawn or assumed): no roof is over them."""
    floor_z = float(level["elevation"])
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") == level["id"]}
    out: dict[str, list[dict]] = {}
    outer = None                                     # the level's outer wall outline, when a gable closure asks
    for o in model.get("openings") or []:
        ids = [i for i in o.get("parapet_wall_ids") or [] if i in walls]
        source = "parapet_wall_ids"
        poly_of = {}
        if not ids and o.get("kind") == "light_well":
            # 20 Nov 2026 (pre-pod review BP-05: the walls round real21's light wells have their centre lines 5 cm
            # outside the opening, so no parapet was built: six unguarded holes in the roof): the walls whose centre
            # line runs along the light well's edge (within half their thickness and 5 cm) are its parapet
            from shapely.geometry import Polygon as _Poly

            base = _Poly(o["polygon"])
            for w in walls.values():
                grown = base.buffer(float(w.get("thickness") or 0.15) / 2.0 + 0.05, join_style=2)
                if grown.geom_type != "Polygon":
                    continue
                ring = [list(c) for c in list(grown.exterior.coords)[:-1]]
                length = math.dist(w["start"][:2], w["end"][:2])
                spans = [(a, c) for a, c in segment_inside(w["start"], w["end"], ring) if (c - a) * length >= 0.3]
                if spans:
                    ids.append(w["id"])
                    poly_of[w["id"]] = ring
            source = "walls along the light well's edge"
        if not ids:
            ids = [w["id"] for w in walls.values() if w.get("exterior")
                   and segment_inside(w["start"], w["end"], o["polygon"])]
            source = "outer walls under the opening"
        for wid in ids:
            w = walls[wid]
            length = math.dist(w["start"][:2], w["end"][:2])
            for t0, t1 in segment_inside(w["start"], w["end"], poly_of.get(wid, o["polygon"])):
                if wid in poly_of and (t1 - t0) * length < 0.3:
                    continue
                rec = {"t0": t0, "t1": t1, "z_top": floor_z + float(o["parapet_height"]), "opening_id": o["id"],
                       "source": source}
                if o.get("kind") != "light_well":
                    if outer is None:
                        outer = _outer_walls_outline(walls.values())
                    rec.update(gable_closure(model, w, t0, t1, floor_z, rec["z_top"], outer or None) or {})
                out.setdefault(wid, []).append(rec)
    return out


# 30 Nov 2026 (round 5c-A, A3 b, lesson UL573; real17's street facade: the attic's terrace ro_001 lies at the south end
# of the gable roof, the roof is cut over it and its facade wall ended at the 1.00 m parapet, so the gable triangle
# over the terrace stood open, the roof's edge hanging over nothing: a torn gable): a parapet stretch of an outer wall
# whose roof underside rises along it (a gable end, not an eaves line) keeps the gable over the terrace: the wall stands
# again up to the roof's underside from a lintel at the head height over the terrace floor, lowered so it stays
# ``lintel_m`` under the lowest underside along the stretch, never under the parapet top; between the parapet and the
# lintel the terrace stays open to the facade (a loggia in the gable), and where the roof is too low for one the gable is
# closed down to the parapet. An eaves wall (its underside level along it) or a hip end keeps its parapet only.
# Round 5c-A review (m1, m2; lesson UL581): the gable is closed only where the roof is still there over the wall: just
# outside its outer face (``probe_m``) the roof covers the verge (a terrace cut over the whole gable end, overhang and
# all, leaves no roof to close up to: the parapet only); the closure covers that stretch of the wall only
# (``gable_t0``-``gable_t1``). An opening between the parapet and the lintel lower than ``open_min_m`` is a slot, not a
# loggia: the gable is closed down to the parapet.
GABLE_CLOSE = {"head_m": 2.10,          # the lintel at most this high over the terrace floor (a door head)
               "lintel_m": 0.30,        # ... and at least this far under the lowest roof underside along the stretch
               "vary_m": 0.30,          # the roof underside rises at least this much along the stretch: a gable end
               "min_m": 0.20,           # a closure lower than this under the roof is not built
               "step_m": 0.10,          # the underside is sampled this finely along the stretch
               "probe_m": 0.05,         # the verge is probed this far outside the wall's outer face
               "min_span_m": 0.30,      # a covered stretch shorter than this gets no closure
               "open_min_m": 0.40}      # a band open to the facade lower than this is closed (no slot)


def _verge_covered(model: dict, wall: dict, t: float, outer: Optional[Sequence]) -> bool:
    """True when the roof covers the verge just outside the outer face of ``wall`` at ``t`` along it (pure; m1): the
    probe ``probe_m`` outside the face on the side outside ``outer`` (the level's outer wall outline; with none, or
    when it does not tell the sides apart, either side's probe covered)."""
    (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
    nx, ny = G.unit_normal_left((x0, y0), (x1, y1))
    d = float(wall.get("thickness") or 0.2) / 2.0 + GABLE_CLOSE["probe_m"]
    x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
    probes = [(x + nx * d, y + ny * d), (x - nx * d, y - ny * d)]
    if outer:
        out = [q for q in probes if not G.point_in_polygon(q, outer)]
        if len(out) == 1:
            probes = out
    return any(covers(model, qx, qy) for qx, qy in probes)


def gable_closure(model: dict, wall: dict, t0: float, t1: float, floor_z: float, parapet_top: float,
                  outer: Optional[Sequence] = None) -> Optional[dict]:
    """``{"gable_from", "gable_to", "gable_t0", "gable_t1", "gable_reason"}`` for the parapet stretch ``t0``-``t1``
    of an outer ``wall`` at a gable end of the roof (pure; section comment above), else None. ``outer``: the level's
    outer wall outline (which side of the wall is outside); the closure covers the longest run of the stretch over
    which the roof still covers the verge (``gable_t0``-``gable_t1``)."""
    if not wall.get("exterior") or not model.get("equations"):
        return None
    (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
    length = math.hypot(x1 - x0, y1 - y0)
    span = (t1 - t0) * length
    if span < GABLE_CLOSE["min_span_m"]:
        return None
    n = max(2, int(math.ceil(span / GABLE_CLOSE["step_m"])))
    runs, run = [], []
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        try:
            z = underside_z(model, x, y) if _verge_covered(model, wall, t, outer) else None
        except (KeyError, TypeError, ValueError):
            return None
        if z is None:
            if run:
                runs.append(run)
            run = []
        else:
            run.append((t, z))
    if run:
        runs.append(run)
    if not runs:
        return None
    best = max(runs, key=lambda r: (r[-1][0] - r[0][0], -r[0][0]))
    g0, g1 = best[0][0], best[-1][0]
    if (g1 - g0) * length < GABLE_CLOSE["min_span_m"] - 1e-9:
        return None
    # the run reaches the stretch's own ends when its first or last sample does
    g0 = t0 if best[0][0] <= t0 + 1e-9 else g0
    g1 = t1 if best[-1][0] >= t1 - 1e-9 else g1
    zs = [z for _t, z in best]
    if len(zs) < 2 or max(zs) - min(zs) < GABLE_CLOSE["vary_m"]:
        return None
    start = max(parapet_top, min(floor_z + GABLE_CLOSE["head_m"], min(zs) - GABLE_CLOSE["lintel_m"]))
    if start - parapet_top < GABLE_CLOSE["open_min_m"]:
        start = parapet_top                          # m2: a slot under the lintel is closed down to the parapet
    if max(zs) - start < GABLE_CLOSE["min_m"]:
        return None
    open_band = start - parapet_top > 1e-3
    return {"gable_from": round(start, 4), "gable_to": round(max(zs), 4), "gable_t0": g0, "gable_t1": g1,
            "gable_reason": f"{wall['id']}: the roof's gable over the terrace is kept: the wall stands again from "
                            f"{start - floor_z:.2f} m over the terrace floor up to the roof's underside (up to "
                            f"{max(zs) - floor_z:.2f} m)" + (", the terrace open to the facade under it" if open_band
                                                             else ", closed down to the parapet (the roof is low there)")
                            + " (UL573)"}


# --------------------------------------------------------------------------
# Blender
# --------------------------------------------------------------------------

def build_roof(model: dict, collection, materials: Sequence, manifest_objects: list, assumed: list,
               end_wall_material=None) -> object:
    """The roof object (``roof``, kind ``roof``; status ``assumed`` when its planes were derived, else
    ``verified``) with the covering, soffit and fascia materials (``materials``, three slots). Its manifest
    entry lists the planes, their source and the z range; every assumption goes to ``assumed``."""
    from wenart.blender import common

    verts, faces, slots = roof_solid(model)
    status = "verified" if model["planes_source"] == "building" else "assumed"
    ob = common.new_mesh_object("roof", verts, faces, collection=collection, wenart_id="roof", kind="roof",
                                status=status, materials=list(materials), face_material_indices=slots)
    zs = [v[2] for v in verts] or [0.0]
    manifest_objects.append({
        "name": ob.name, "wenart_id": "roof", "kind": "roof", "status": status,
        "level_id": model.get("over_level_id"), "element_id": "roof", "evidence": [],
        "material": materials[0].name if materials else None, "textured": False, "pass_index": None,
        "assumed": {a["field"]: a["value"] for a in model["assumed"]},
        "roof_type": model.get("type"), "planes_source": model["planes_source"],
        "planes": model["planes"], "thickness": model["thickness"],
        "openings": [{"id": o["id"], "kind": o["kind"], "room_id": o["room_id"]} for o in model["openings"]],
        "z_range": [round(min(zs), 4), round(max(zs), 4)], "faces": len(faces),
        # 31 Oct 2026: the dormers cut into it (dormers.build_dormers makes them, one object each)
        "dormers": [d["id"] for d in model.get("dormers") or []],
    })
    for a in model["assumed"]:
        assumed.append({"object": "roof", "field": a["field"], "value": a["value"], "reason": a["reason"]})
    ev, ef = end_wall_solid(model.get("end_walls") or [])
    if ef:                                       # round S8 (review 1): the closed ends of a vault, in the facade's look
        reason = ("the ends of the vault are closed by a wall under its profile, from the storey's floor to the roof's underside "
                  "(inferred: the drawings show the roof's profile, not the wall under it)")
        mat = end_wall_material if end_wall_material is not None else (materials[2] if len(materials) > 2 else None)
        walls = common.new_mesh_object("roof_end_walls", ev, ef, collection=collection, wenart_id="roof_end_walls", kind="roof",
                                       status="assumed", materials=[mat] if mat is not None else [])
        manifest_objects.append({
            "name": walls.name, "wenart_id": "roof_end_walls", "kind": "roof", "status": "assumed",
            "level_id": model.get("over_level_id"), "element_id": "roof", "method": "inferred",
            "evidence": list(model.get("end_wall_evidence") or []),
            "material": getattr(mat, "name", None), "textured": False, "pass_index": None,
            "assumed": {"detail": "vault_end_walls", "reason": reason}, "end_walls": [
                dict({k: r[k] for k in ("id", "kind", "length", "max_h", "t", "inset")},
                     evidence=list(model.get("end_wall_evidence") or []), wall_id=r.get("wall_id"))
                for r in model["end_walls"]]})
        assumed.append({"object": walls.name, "field": "vault_end_walls", "value": len(model["end_walls"]), "reason": reason,
                        "parent": "roof", "kind": "vault_end_walls"})
    cv, cf = ridge_caps(model)
    if cf:                                       # 24 Oct 2026: the ridge and hip tiles (not drawn)
        caps = common.new_mesh_object("roof_ridges", cv, cf, collection=collection, wenart_id="roof_ridges",
                                      kind="roof", status="assumed", materials=[materials[0]] if materials else [])
        reason = "ridge and hip caps along the roof's ridges and hips (not drawn; a tiled roof has them)"
        manifest_objects.append({
            "name": caps.name, "wenart_id": "roof_ridges", "kind": "roof", "status": "assumed",
            "level_id": model.get("over_level_id"), "element_id": "roof", "evidence": [],
            "material": materials[0].name if materials else None, "textured": False, "pass_index": None,
            "assumed": {"detail": "ridge_caps", "reason": reason}, "ridges": len(ridge_lines(model))})
        assumed.append({"object": caps.name, "field": "ridge_caps", "value": len(ridge_lines(model)),
                        "reason": reason, "parent": "roof", "kind": "ridge_caps"})
    return ob
