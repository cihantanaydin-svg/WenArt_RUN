"""Registration of the plan regions into one building frame (docs/milestone10.md §3.1 item 5).

What: ``register(plans, reference, conflict, warnings)`` sets ``transform_to_building`` and ``registration`` of
every plan region: the affine ``[a, b, c, d, e, f]`` from source units to building metres and how it was found
(reference, outline ICP, columns), its rotation, shift, residual and whether the stairs of adjacent levels overlap.

Why: on one sheet the plans are drawn side by side; each level must sit over the one below. A difference is never
"fixed": a residual over 5 cm is a ``registration_residual`` conflict and every level is built as drawn.

How (metres):
- the outline of a plan is the outer boundary of its long straight strokes (>= 0.5 m), each grown by ``GROW_M``
  (0.75 m: an opening up to 1.5 m wide in walls drawn as face lines is bridged), merged, holes filled and shrunk back
  (the walls' outer faces; furniture and tiles inside do not matter); a closed outline that encloses all other strokes
  with a margin (the roof outline on an attic plan) and the section cut line (layers ``KESİT``, ``SECTION``,
  ``SCHNITT``, ``COUPE``, ``CUT``) are left out;
- the reference is the base ground-floor plan (else the lowest base plan); its frame: x right, y up, origin at the
  min corner of its outline (transform ``[s, 0, -s x0, 0, s, -s y0]``; the pipeline moves the origin to the min corner
  of the reference's outer walls once the core has read them, docs/milestone10.md §1.6b row 1);
- ``registration.shift_m`` / ``rotation_deg`` map a region's drawing onto the reference drawing, both in metres
  (``p_ref = R(rotation) (p metres_per_unit) + shift_m``); ``transform_to_building`` is that map followed by the
  reference's origin step;
- 2 Nov 2026 (real10: the outline fit turned the first basement 90 degrees and the terrace plan 180 degrees, though
  every plan of the sheet carries the same axis grid, 1-16 and A-H): a plan that shares at least ``GRID_MIN_AXES``
  labelled axes in each direction with the reference (``grid_axes``: the bubbles, a label in a circle, two of each
  axis at its ends) is registered by the grid (``grid_fit``, method ``axis_grid``): the rotation and the shift that put
  every axis of the same label on the reference's, the residual their RMS; outlines of different floors may differ
  (terraces, balconies), the grid does not. Without a shared grid the outline fit below keeps the sheet's
  orientation (0 degrees) unless another rotation fits clearly better (``SAME_ORIENTATION_SHARE``);
- every other plan: candidates at 0/90/180/270 degrees, started from its outline box aligned to the reference's at
  the centre and at each corner, refined by trimmed ICP (the 80 % nearest outline points, translation only); the
  lowest trimmed RMS wins (0 degrees on ties). Columns (closed squares 0.15-0.8 m) that match within 0.10 m refine the
  shift when >= 3 match (method ``columns``). The residual is the RMS distance of all outline points to the
  reference outline; ``matched`` counts those within 5 cm;
- 3 Nov 2026 (real09: the attic plan has no axis bubbles and no lift; its outline fit put it 3.70 m off the duplex
  floor below, while its three stairs, the core's and the two flats' inner ones, are drawn on layer 'merdiven' on both):
  a plan with neither a shared grid nor a core is placed by its stairs drawn on a stair layer or block when they lie
  on the stairs of a level already placed by a reference, grid, core or stair (``stair_layer_fit``, method
  ``stair_layer``): the stair lines sampled every ``STAIR_SAMPLE_M``, the shift that lays most of them on the placed
  level's (a cross-correlation of the two rasters, then nearest-point refinement), kept when at least
  ``STAIR_LAYER_SHARE`` of them lie within ``MATCH_M`` and no shift ``STAIR_LAYER_FAR_M`` away fits nearly as well
  (a mirrored twin stair); the adjacent levels first;
- stairs (blocks or layers named ``merdiven``, ``stair``, ``treppe``, ``escalier``) of adjacent levels must overlap
  (``stairs_aligned``; a stair on one level only is listed, no stairs on either gives null).
"""
from __future__ import annotations

import math
import re
from typing import Callable, Optional

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import unary_union

from wenart.ingest.generic import layer_names as LN
from wenart.sheets import classify as SC
from wenart.sheets import titles as TI
from wenart.sheets import units_check as UC
from wenart.sheets.model import box_union, point_box_distance

SEGMENT_MIN_M = 0.5
GROW_M = 0.75
CUT_LAYER_RE = re.compile(r"KESIT|SECTION|SCHNITT|COUPE|\bCUT\b")
SAMPLE_M = 0.10
TRIM = 0.8
ICP_ITERS = 40
RESIDUAL_MAX_M = 0.05
MATCH_M = 0.05
COLUMN_MATCH_M = 0.10
COLUMNS_MIN = 3
ROOF_MARGIN_M = (0.2, 2.0)
# 2 Nov 2026 (the module docstring): the axis grid
GRID_LABEL_RE = re.compile(r"^(?:[A-Z]{1,2}|\d{1,3})['\u2032]?$")
GRID_BUBBLE_M = (0.25, 2.0)       # an axis bubble's diameter
GRID_ALIGN_M = 0.10               # the bubbles of one axis: their cross coordinate within this ...
GRID_SPAN_M = 3.0                 # ... and at least this far apart along the axis
GRID_MIN_AXES = 2                 # shared labelled axes needed in each direction
GRID_RESIDUAL_MAX_M = 0.05
SAME_ORIENTATION_SHARE = 0.5      # another rotation than the sheet's wins only at under half its trimmed RMS
# 2 Nov 2026 (user: "Shaft is the good place to align the floors", "align according to shaft"): the lift shaft
LIFT_RE = re.compile(r"ASANSOR|ELEVATOR|\bLIFT\b|AUFZUG|ASCENSEUR|ASCENSOR")   # on folded (ASCII, upper) text
CORE_RADIUS_M = 4.0               # the core's walls around the lift label: the shaft, its lobby, the stair
CORE_SEGMENT_MIN_M = 0.3
CORE_RESIDUAL_MAX_M = 0.10        # the core fit's trimmed RMS
CORE_GRID_AGREE_M = 0.10          # the shaft and the axis grid agree: the grid's exact shift is used
# 2 Nov 2026 (user: "Shaft on the terras, top flow is different than the rest"): the lift machine room on the top
# floor is larger than the shaft below, so its walls pulled the core fit 0.60 / 1.26 m off; the stair runs on
# unchanged: the same set of concentric arcs (a spiral stair's eye, its newel) on two plans places them exactly
STAIR_REACH_M = 6.0               # concentric arcs this close to the lift label (the core's stair)
STAIR_RADII_M = (0.05, 1.5)
STAIR_COMMON_MIN = 3              # radii two arc sets share (within 1 cm) to be the same stair
# 3 Nov 2026 (the module docstring): the stairs drawn on a stair layer place a plan with no grid and no core
STAIR_SAMPLE_M = 0.05             # the stair lines sampled this often (and rastered at this cell)
STAIR_LAYER_MIN_POINTS = 60       # about 3 m of stair lines at least
STAIR_LAYER_SHARE = 0.5           # the share of them within MATCH_M of the placed level's stair lines
STAIR_LAYER_FAR_M = 1.0           # another shift this far away (a mirrored twin stair) ...
STAIR_LAYER_UNIQUE = 0.8          # ... fitting at least this share of the best one's raster score: ambiguous
STAIR_LAYER_REFINE_M = 0.15       # nearest-point refinement: pairs within this
AGENT_METHOD = "agent_anchor"      # round R2 (9 Dec 2026): a level the reasoning reader's accepted stacking anchor placed (``pin_level``)
PLACED_METHODS = ("reference", "stair", "stair_grid", "stair_layer", "shaft", "shaft_grid", "axis_grid", AGENT_METHOD)


def enclosing_outlines(region, mpu: Optional[float], max_margin_m: Optional[float] = None) -> list:
    """Closed outlines that enclose every other stroke of the region with a margin of at least 0.2 m on every side
    (and at most ``max_margin_m``): a roof outline drawn on the top plan (0.2-2 m), a page border. Their entity
    ids; such an outline is never a wall."""
    geom = region.geometry_box
    out = []
    lo = ROOF_MARGIN_M[0] / mpu if mpu else 0.0
    hi = max_margin_m / mpu if (mpu and max_margin_m is not None) else float("inf")
    for e in region.ents:
        if e.rect is None and not (len(e.strokes) == 1 and e.strokes[0].closed and len(e.strokes[0].pts) >= 4):
            continue
        b = e.box
        if b != geom:                    # 13 Dec 2026 (S1 review pass 4): test the cheap condition first; the others' list is O(n) per entity
            continue
        # Lines that end on the outline (a ridge or hip line drawn up to the eaves) do not count for the margin.
        others = [o.box for o in region.ents if o is not e and o.box != b and not _ends_on(o, b)]
        if not others:
            continue
        ob = box_union(others)
        margins = [ob[0] - b[0], ob[1] - b[1], b[2] - ob[2], b[3] - ob[3]]
        if all(lo <= m <= hi and m > 0 for m in margins):
            out.append(e.id)
    return out


def encloses_all(ent, ents) -> bool:
    """True when ``ent``'s box holds the box of every other entity of ``ents`` strictly inside (the union of the others, leaving out
    the entities with the same box and the lines that end on its boundary, has a margin above 0 on every side) and there is at
    least one other (pure; leaves at the first entity outside, so a frame test over n entities is O(n), not O(n^2))."""
    b = ent.box
    n = 0
    for o in ents:
        if o is ent or o.box == b:
            continue
        ob = o.box
        inside = ob[0] > b[0] and ob[1] > b[1] and b[2] > ob[2] and b[3] > ob[3]
        if _ends_on(o, b):
            continue
        if not inside:
            return False
        n += 1
    return n > 0


def _ends_on(ent, box, rel: float = 0.005) -> bool:
    """A single straight line inside ``box`` with an end on its boundary."""
    if len(ent.strokes) != 1 or ent.strokes[0].closed or len(ent.strokes[0].pts) != 2:
        return False
    tol = rel * max(box[2] - box[0], box[3] - box[1])
    for x, y in ent.strokes[0].pts:
        if not (box[0] - tol <= x <= box[2] + tol and box[1] - tol <= y <= box[3] + tol):
            return False
    return any(min(abs(x - box[0]), abs(x - box[2]), abs(y - box[1]), abs(y - box[3])) <= tol
               for x, y in ent.strokes[0].pts)


def cut_line_entities(region) -> set:
    """Entities on a section cut-line layer (``A-A`` with its arms and arrows): never part of the outline."""
    from wenart.sheets import titles as T
    return {e.id for e in region.ents if e.layer and CUT_LAYER_RE.search(T.fold(e.layer))}


CUT_MIN_M = 1.0                  # the cut line itself is at least 1 m long
CUT_CROSS_TOL_M = 0.05           # 28 Nov 2026 (round 5b4, M2): a crossing this far from both segments' ends ...
CUT_CROSS_MIN = 2                # ... with at least this many lines of the plan: the line crosses the building
# 29 Nov 2026 (round 5b5, M2: walls on a cut-named layer with two grid lines, a grid line with its bubbles, a dimension
# line with its extension lines, a closed hatch boundary and a counter line made cut lines): the strict cut line test
# (``cut_line_form``)
CUT_LINE_ROLES = ("section", "text")   # the only drawing roles a cut line's layer name may hold
CUT_END_ZONE = 0.02              # the share of the line's length at each end that holds its marks ...
CUT_END_ZONE_M = 0.3             # ... at least this long
CUT_DIM_SHARE = 0.5              # strokes of the cut-line layers shorter than this share of the line ...
CUT_DIM_MIN = 2                  # ... at least this many running across its inside: a dimension's extension lines, ticks
CUT_ACROSS_DEG = 30.0            # a stroke this far off the line's direction or more runs across it
CUT_TICK_SIDE_M = 0.05           # a stroke through an end reaching this far to both sides of the line: a grid tick
CUT_BUBBLE_ON_LINE = 0.25        # a bubble centred within this share of its size of the line at an end: the line's own
CUT_COLLINEAR_M = 0.02           # a line lying on other drawn lines (within this, parallel within ...
CUT_COLLINEAR_DEG = 3.0          # ... this) ...
CUT_COLLINEAR_SHARE = 0.5        # ... for this share of its length is a wall or a grid line drawn twice


def _ends(a, b, p) -> tuple:
    """``(t, d)``: the point ``p`` along the segment ``a``-``b`` (0 at a, 1 at b; beyond them below 0 or over 1) and its
    signed distance across it (pure)."""
    ux, uy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(ux, uy)
    if n <= 0:
        return 0.0, 0.0
    vx, vy = p[0] - a[0], p[1] - a[1]
    return (vx * ux + vy * uy) / (n * n), (ux * vy - uy * vx) / n


def _round_closed(st, mpu: float) -> Optional[tuple]:
    """``(centre, size)`` of a closed round stroke of an axis bubble's size (``GRID_BUBBLE_M``): a circle, or a closed
    polyline of eight corners or more in a square box (pure); None otherwise."""
    if not getattr(st, "closed", False) or len(st.pts) < 8:
        return None
    x0, y0, x1, y1 = st.bbox()
    size = max(x1 - x0, y1 - y0)
    if size <= 0 or abs((x1 - x0) - (y1 - y0)) > 0.15 * size:
        return None
    return (((x0 + x1) / 2.0, (y0 + y1) / 2.0), size) if GRID_BUBBLE_M[0] <= size * mpu <= GRID_BUBBLE_M[1] else None


def cut_line_form(region, mpu: float, a, b, st, ids: set, arms: list, title_name: Optional[str] = None) -> tuple:
    """29 Nov 2026 (round 5b5, M2, the coordinator's strict cut line test): whether the segment ``a``-``b`` of stroke
    ``st`` on the cut-line layers (``ids``; ``arms`` its arms' ``(far end, stroke id)``) is a section's cut line, by its
    form (pure). Returns ``(None, letters)`` when it is (``letters`` ``{end: [(word, distance, on a cut layer)]}``), else
    ``(why not, {})``. A cut line is
    - an open line on a layer whose name holds no drawing role but the section's (``CUT_LINE_ROLES``: a dimension, axis,
      hatch or furniture word says what the layer draws); a closed hatch boundary is none;
    - no dimension line: fewer than ``CUT_DIM_MIN`` short strokes of the cut-line layers run across its inside (extension
      lines, ticks);
    - no grid line: no bubble centred on it at an end (``CUT_BUBBLE_ON_LINE``) and no tick through an end reaching both
      sides, unless an arrowhead (a triangle or a filled hatch of a mark's size) marks that end;
    - not drawn on other lines (``CUT_COLLINEAR_SHARE`` of it lying on parallel strokes of other layers: a wall or grid
      line drawn twice);
    - across the building: at least ``CUT_CROSS_MIN`` proper crossings with the plan's drawn lines (without the cut-line
      layers, axis lines, dimensions and dimension or axis layers), both ends outside the building drawn by the
      wall-named layers (else by those lines);
    - marked at both ends: a letter (``CUT_MARK_RE``, or the title's cut name) or an arrowhead within
      ``CUT_MARK_REACH_M`` of the end or of an arm's far end; a letter in a bubble without an arrowhead is a grid label.
    """
    from wenart.sheets import titles as T
    length = math.dist(a, b)
    pts = list(st.pts)
    if getattr(st, "closed", False) or (len(pts) > 2 and math.dist(pts[0], pts[-1]) <= 1e-9):
        return "a closed outline (a hatch boundary), not an open line", {}
    roles = LN.layer_roles(st.layer or "") - set(CUT_LINE_ROLES)
    if roles:
        return f"its layer names another drawing role ({', '.join(sorted(roles))})", {}
    zone = max(CUT_END_ZONE * length, CUT_END_ZONE_M / mpu) / length
    tol = CUT_CROSS_TOL_M / mpu
    reach = CUT_MARK_REACH_M / mpu
    side = (CUT_MARK_SIDE_M[0] / mpu, CUT_MARK_SIDE_M[1] / mpu)
    cos_across = math.cos(math.radians(CUT_ACROSS_DEG))
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    fam = [(c, d, s) for e in region.ents if e.id in ids for c, d, s in UC.segments(e.strokes)
           if not getattr(s, "closed", False) and (c, d) != (a, b) and (d, c) != (a, b)]
    # dimension: short strokes of the cut-line layers running across the line's inside (touching or crossing it)
    across_inside = set()
    for c, d, s in fam:
        m = math.dist(c, d)
        if m <= 0 or m >= CUT_DIM_SHARE * length or abs(((d[0] - c[0]) * ux + (d[1] - c[1]) * uy) / m) > cos_across:
            continue
        (tc, dc), (td, dd) = _ends(a, b, c), _ends(a, b, d)
        if dc * dd < 0 or min(abs(dc), abs(dd)) <= tol:
            t = tc + (td - tc) * (abs(dc) / (abs(dc) + abs(dd))) if dc * dd < 0 else (tc if abs(dc) <= abs(dd) else td)
            if zone <= t <= 1.0 - zone:
                across_inside.add(s.id)
    if len(across_inside) >= CUT_DIM_MIN:
        return f"a dimension line ({len(across_inside)} extension lines or ticks across it)", {}
    strokes = region.strokes()
    closed = [s for s in strokes if getattr(s, "closed", False)]
    near_segs = [(c, d, s) for c, d, s in UC.segments(strokes)
                 if min(math.dist(c, q) for q in (a, b)) <= 2 * reach or min(math.dist(d, q) for q in (a, b)) <= 2 * reach]
    arm_ends = {0: [a], 1: [b]}
    for q, _sid in arms:
        arm_ends[0 if _ends(a, b, q)[0] < 0.5 else 1].append(q)

    def arrowhead(k: int) -> bool:
        for p in arm_ends[k]:
            if _triangles_near(p, near_segs, closed, reach, side):
                return True
            for e in region.ents:
                if e.kind == "HATCH" and side[0] <= max(e.box[2] - e.box[0], e.box[3] - e.box[1]) <= side[1] \
                        and point_box_distance(p, e.box) <= reach:
                    return True
        return False

    heads = {k: arrowhead(k) for k in (0, 1)}
    # grid: a bubble centred on the line at an end, a tick through an end reaching both sides
    for k, p in ((0, a), (1, b)):
        if heads[k]:
            continue
        for s in closed:
            rc = _round_closed(s, mpu)
            if rc is None:
                continue
            (t, dist), size = _ends(a, b, rc[0]), rc[1]
            along = (-t if k == 0 else t - 1.0) * length
            if abs(dist) <= CUT_BUBBLE_ON_LINE * size and -0.5 * size <= along <= 1.5 * size:
                return "a grid line (a bubble centred on it at an end)", {}
        for c, d, s in fam:
            m = math.dist(c, d)
            if m <= 0 or m >= CUT_DIM_SHARE * length or abs(((d[0] - c[0]) * ux + (d[1] - c[1]) * uy) / m) > cos_across:
                continue
            (tc, dc), (td, dd) = _ends(a, b, c), _ends(a, b, d)
            if dc * dd < 0 and min(abs(dc), abs(dd)) * mpu >= CUT_TICK_SIDE_M:
                t = tc + (td - tc) * (abs(dc) / (abs(dc) + abs(dd)))
                if (k == 0 and abs(t) <= zone) or (k == 1 and abs(t - 1.0) <= zone):
                    return "a grid line (a tick through an end)", {}
    # drawn on other lines
    others = [(c, d) for e in region.ents if e.id not in ids for c, d, _s in UC.segments(e.strokes)
              if max(c[0], d[0]) >= min(a[0], b[0]) - tol and min(c[0], d[0]) <= max(a[0], b[0]) + tol
              and max(c[1], d[1]) >= min(a[1], b[1]) - tol and min(c[1], d[1]) <= max(a[1], b[1]) + tol]
    cos_par = math.cos(math.radians(CUT_COLLINEAR_DEG))
    par = []
    for c, d in others:
        m = math.dist(c, d)
        if m > 0 and abs(((d[0] - c[0]) * ux + (d[1] - c[1]) * uy) / m) >= cos_par:
            par.append(LineString([c, d]))
    if par:
        n_s = 20
        on = sum(1 for i in range(n_s) if any(
            ln.distance(Point(a[0] + (b[0] - a[0]) * (i + 0.5) / n_s, a[1] + (b[1] - a[1]) * (i + 0.5) / n_s))
            <= CUT_COLLINEAR_M / mpu for ln in par))
        if on >= CUT_COLLINEAR_SHARE * n_s:
            return "drawn on other lines (a wall or a grid line)", {}
    # across the building
    axes = axis_strokes(region)
    names: dict = {}
    for e in region.ents:
        if e.layer not in names:
            names[e.layer] = _name_roles(e.layer)
    cross_ents = []
    for e in region.ents:
        if e.id in ids or e.dim is not None or e.kind == "DIMENSION":
            continue
        r_roles, wall = names[e.layer]
        if r_roles & set(SURE_ANNOTATION_ROLES) and not wall:
            continue
        cross_ents.append(e)
    n_cross = 0
    for e in cross_ents:
        for c, d, s in UC.segments(e.strokes):
            if s.id in axes and not names[e.layer][1]:
                continue
            (tc, dc), (td, dd) = _ends(a, b, c), _ends(a, b, d)
            m = math.dist(c, d)
            if dc * dd >= 0 or m <= 2 * tol or min(abs(dc), abs(dd)) <= tol * abs(
                    ((d[0] - c[0]) * uy - (d[1] - c[1]) * ux) / m):
                continue
            t = tc + (td - tc) * (abs(dc) / (abs(dc) + abs(dd)))
            if tol / length <= t <= 1.0 - tol / length:
                n_cross += 1
    if n_cross < CUT_CROSS_MIN:
        return f"crosses {n_cross} of the plan's lines (under {CUT_CROSS_MIN}): not across the building", {}
    walls = {e.id for e in cross_ents if names[e.layer][1]}
    body_ids = walls or {e.id for e in cross_ents}
    poly = outline(region, mpu, {e.id for e in region.ents if e.id not in body_ids})
    if poly is not None and not poly.is_empty and any(poly.contains(Point(q)) for q in (a, b)):
        return "an end inside the building's outline", {}
    # marked at both ends
    letters: dict = {0: [], 1: []}
    for t_ in region.texts:
        word = T.fold(t_.text).strip()
        if not (CUT_MARK_RE.match(word) or (title_name and word == title_name)):
            continue
        for k in (0, 1):
            dmin = min(math.dist(t_.point, p) for p in arm_ends[k])
            if dmin > reach:
                continue
            if not heads[k] and _in_bubble(t_.point, closed, mpu):
                continue                                # a grid label
            on_cut = bool(t_.layer and CUT_LAYER_RE.search(T.fold(t_.layer)))
            letters[k].append((word, dmin * mpu, on_cut))
    for k in (0, 1):
        if not letters[k] and not heads[k]:
            return f"no cut letter or arrowhead at its {'first' if k == 0 else 'second'} end", {}
    return None, letters


def _cut_letter(letters: dict, title_name: Optional[str]) -> Optional[str]:
    """The cut's letter from the letters at its two ends (``cut_line_form``) (pure): the title's cut name when an end
    holds it, else one both ends hold, a letter on a cut-named layer first, then the nearest; else the best of either
    end."""
    both = {w for w, _d, _c in letters.get(0, [])} & {w for w, _d, _c in letters.get(1, [])}
    every = letters.get(0, []) + letters.get(1, [])
    if title_name and any(w == title_name for w, _d, _c in every):
        return title_name
    pool = [x for x in every if x[0] in both] or every
    return min(pool, key=lambda x: (not x[2], x[1]))[0] if pool else None


def cut_line(plans: list, section) -> Optional[dict]:
    """The section's cut line drawn on a registered plan (``A-A``: a long line on a cut-line layer with two short
    arms at its ends pointing the way the viewer looks, letters at the ends). Returns ``{axis, at, flipped, view,
    region, entities, letter}`` in the building frame: ``axis`` the building axis the section's width runs along (the
    cut line's direction), ``at`` the building coordinate of the line on the other axis, ``flipped`` True when the
    viewer's left (the section's left end) is the max end along ``axis``. A line whose letter does not appear in the
    section's title is not used when the title names one; None when no plan draws a cut line. 29 Nov 2026 (round 5b5,
    M2): the line must pass the strict cut line test (``cut_line_form``)."""
    from wenart.sheets import titles as T
    title = T.fold((section.title or {}).get("text") or "") if section is not None else ""
    named = re.match(r"^\s*([A-Z0-9]{1,2})\s*-\s*\1\b", title)
    for r in plans:
        tf, mpu = r.transform_to_building, r.metres_per_unit
        if tf is None or not mpu:
            continue
        # 28 Nov 2026 (round 5b3, C10: walls on 'KESIT_DUVAR', or every wall on a layer named 'SECTION', made a cut
        # line of the longest wall and its end walls): a layer whose name also names a wall draws walls cut by the
        # plan, never the section's cut line. 28 Nov 2026 (round 5b4, M2: a cap on the arms' length lost real cut lines
        # with 2.5-4.5 m arms): a cut line is told by its form: an open line that crosses the plan's walls (``_crosses``;
        # a wall meets other walls at its ends and at T-junctions, it crosses none), with its arms at the ends
        on_cut = cut_line_entities(r)          # round 5b5: once per plan (it was asked once per entity)
        ids = {e.id for e in r.ents if e.id in on_cut and not _wall_layer(e.layer)}
        if not ids:
            continue
        segs = [(a, b, st) for e in r.ents if e.id in ids for a, b, st in UC.segments(e.strokes)]
        if not segs:
            continue
        a, b, st = max(segs, key=lambda s: math.dist(s[0], s[1]))
        length = math.dist(a, b)
        if length * mpu < CUT_MIN_M or not _crosses(r, mpu, a, b, ids):
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        tol = 0.02 * length
        arms = []
        for c, d, other in segs:
            if (c, d) == (a, b):
                continue
            for p, q in ((c, d), (d, c)):
                if min(math.dist(p, a), math.dist(p, b)) <= tol and math.dist(p, q) > 0:
                    vx, vy = q[0] - p[0], q[1] - p[1]
                    n = math.hypot(vx, vy)
                    if abs(vx / n * ux + vy / n * uy) <= 0.2:            # perpendicular to the cut line
                        arms.append((vx / n, vy / n, other.id, q))
        if not arms:
            continue
        why, found = cut_line_form(r, mpu, a, b, st, ids, [(q, i) for _x, _y, i, q in arms],
                                   named.group(1) if named else None)
        if why is not None:
            continue
        vx = sum(x for x, _, _, _ in arms) / len(arms)
        vy = sum(y for _, y, _, _ in arms) / len(arms)
        letter = _cut_letter(found, named.group(1) if named else None)
        if named and letter and letter != named.group(1):
            continue
        # Building frame: the linear part of the region's transform.
        bux, buy = tf[0] * ux + tf[1] * uy, tf[3] * ux + tf[4] * uy
        bvx, bvy = tf[0] * vx + tf[1] * vy, tf[3] * vx + tf[4] * vy
        axis = "x" if abs(bux) >= abs(buy) else "y"
        mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        mx, my = tf[0] * mid[0] + tf[1] * mid[1] + tf[2], tf[3] * mid[0] + tf[4] * mid[1] + tf[5]
        at = my if axis == "x" else mx
        left = (-bvy, bvx)                                  # the viewer's left: the view turned 90 deg ccw
        flipped = (left[0] if axis == "x" else left[1]) > 0
        # 28 Nov 2026 (round 5b4): the cut line's two ends in the building frame (the roof's section judgement cuts the
        # plan's roof along it)
        line = [[round(tf[0] * q[0] + tf[1] * q[1] + tf[2], 4) + 0.0, round(tf[3] * q[0] + tf[4] * q[1] + tf[5], 4) + 0.0]
                for q in (a, b)]
        return {"axis": axis, "at": round(at, 4) + 0.0, "flipped": bool(flipped),
                "view": [round(bvx, 4) + 0.0, round(bvy, 4) + 0.0], "region": r.id,
                "entities": sorted({st.id} | {i for _, _, i, _ in arms}), "letter": letter, "line": line}
    # 27 Nov 2026 (audit fix round 4, R06): no cut line on a cut-line layer: the cut marks found by their geometry on
    # any layer (the same letter on both sides of the building, each with its triangle)
    return _cut_from_marks(plans, named.group(1) if named else None)


CUT_MARK_REACH_M = 1.0           # 27 Nov 2026 (R06): a section mark's arrow or triangle lies this close to its letter ...
CUT_MARK_SIDE_M = (0.05, 1.0)    # ... its sides this long
CUT_MARK_ALIGN = 0.03            # the two letters of a cut lie on one line across the plan (this share of their distance)
CUT_MARK_JOG = 0.25              # 27 Nov 2026 (round 5b, R22): a jogged cut's two letters lie at most this share apart
CUT_MARK_BEYOND_M = 1.0          # ... each at most this far inside the building outline's box on its side
CUT_MARK_RE = re.compile(r"^[A-Z0-9]{1,2}$")


def _triangles_near(p, segs: list, closed: list, reach: float, side: tuple) -> list:
    """The triangles drawn within ``reach`` of point ``p`` (pure): closed strokes of three corners, and three segments
    whose ends meet (within 2 % of the side limit); each ``(vertices, entity id)``."""
    out = []
    for st in closed:
        pts = list(st.pts)
        if len(pts) >= 2 and math.dist(pts[0], pts[-1]) <= 1e-9:
            pts = pts[:-1]
        if len(pts) == 3 and all(math.dist(q, p) <= reach for q in pts) \
                and all(side[0] <= math.dist(a, b) <= side[1] for a, b in zip(pts, pts[1:] + pts[:1])):
            out.append((pts, st.id))
    near = [(a, b, st) for a, b, st in segs if math.dist(a, p) <= reach and math.dist(b, p) <= reach
            and side[0] <= math.dist(a, b) <= side[1]]
    if len(near) > 40:
        return out
    tol = 0.02 * side[1]
    for i in range(len(near)):
        for j in range(i + 1, len(near)):
            for k in range(j + 1, len(near)):
                ends = [near[i][0], near[i][1], near[j][0], near[j][1], near[k][0], near[k][1]]
                verts: list = []
                for q in ends:
                    hit = next((v for v in verts if math.dist(v[0], q) <= tol), None)
                    if hit is None:
                        verts.append([q, 1])
                    else:
                        hit[1] += 1
                if len(verts) == 3 and all(v[1] == 2 for v in verts):
                    out.append(([tuple(v[0]) for v in verts], near[i][2].id))
    return out


CUT_MARK_BASE_DEG = 20.0         # 27 Nov 2026 (round 4b): a mark's side within this of the cut line is its base ...
CUT_MARK_BASE_GAP_DEG = 15.0     # ... when the next side lies at least this much more across it (not an arrow along it)
CUT_MARK_ACROSS_SHARE = 0.5      # an arrowhead says the way only when it points at least this much across the line


def _arrow_dir(tri: list, line_p, line_u) -> Optional[tuple]:
    """The way a triangle points across a cut line along ``line_u`` (pure; ``line_p`` is kept for the callers).
    27 Nov 2026 (audit fix round 4b, defect 2: the centroid was measured against the line through the two LETTERS, so the
    same mark read the other way when its letter stood above the triangle; real09's section was read mirrored): the side
    that lies along the cut line (within ``CUT_MARK_BASE_DEG``, the next side ``CUT_MARK_BASE_GAP_DEG`` more across) is
    the base and the corner opposite it gives the way (a flag standing on the cut line, an equilateral or a wide
    triangle, a narrow arrowhead across the line); else an arrowhead points from its clearly shortest side to its apex,
    when that points across the line (``CUT_MARK_ACROSS_SHARE``; an arrow along the line says nothing). None when the
    triangle says nothing."""
    ux, uy = line_u
    nx, ny = -uy, ux
    sides = []
    for k in range(3):
        a, b = tri[(k + 1) % 3], tri[(k + 2) % 3]
        n = math.dist(a, b)
        if n > 1e-12:
            cos = min(1.0, abs((b[0] - a[0]) * ux + (b[1] - a[1]) * uy) / n)
            sides.append((math.degrees(math.acos(cos)), n, k))
    if len(sides) < 3:
        return None
    by_angle = sorted(sides)
    if by_angle[0][0] <= CUT_MARK_BASE_DEG and by_angle[1][0] - by_angle[0][0] >= CUT_MARK_BASE_GAP_DEG:
        k = by_angle[0][2]
    else:
        short = sorted(sides, key=lambda x: x[1])
        if short[0][1] >= 0.9 * short[1][1]:
            return None
        k = short[0][2]
    base = ((tri[(k + 1) % 3][0] + tri[(k + 2) % 3][0]) / 2.0, (tri[(k + 1) % 3][1] + tri[(k + 2) % 3][1]) / 2.0)
    vx, vy = tri[k][0] - base[0], tri[k][1] - base[1]
    d = vx * nx + vy * ny
    if abs(d) <= 1e-9 or abs(d) < CUT_MARK_ACROSS_SHARE * math.hypot(vx, vy):
        return None
    return (nx, ny) if d > 0 else (-nx, -ny)


def _in_bubble(p, closed: list, mpu: float) -> bool:
    """A text inside a closed stroke of an axis bubble's size (``GRID_BUBBLE_M``) whose box is about square: a grid
    label (pure). 27 Nov 2026 (audit fix round 4b): a circle, but also a hexagon or a square (grid bubbles drawn as
    polygons slipped past the old round-only check); a triangle (a section mark's own) is never a bubble."""
    for st in closed:
        pts = list(st.pts)
        if len(pts) >= 2 and math.dist(pts[0], pts[-1]) <= 1e-9:
            pts = pts[:-1]
        if len(pts) < 4:
            continue
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        w, h = (max(xs) - min(xs)) * mpu, (max(ys) - min(ys)) * mpu
        if GRID_BUBBLE_M[0] <= w <= GRID_BUBBLE_M[1] and abs(w - h) <= 0.15 * max(w, h) \
                and min(xs) <= p[0] <= max(xs) and min(ys) <= p[1] <= max(ys):
            return True
    return False


def cut_marks(region, letter: Optional[str] = None) -> Optional[dict]:
    """27 Nov 2026 (audit fix round 4, R06; real cut marks drawn on a generic layer, the letters 'A' at both ends with a
    triangle each, were never found and the section's cut direction stayed unknown): a section's cut marks found by
    their geometry on any layer: the same letter (``letter`` when the section's title names one) at two points on one
    line across the plan (``CUT_MARK_ALIGN``), on opposite sides at or beyond the building outline's box
    (``CUT_MARK_BEYOND_M``), each with a triangle or arrowhead within ``CUT_MARK_REACH_M``; never an axis bubble's
    label. Returns ``{"a", "b", "letter", "view", "entities"}`` in source units (``view`` the way the triangles point,
    None when they disagree or lie on the line), or None."""
    from wenart.sheets import titles as T
    mpu = region.metres_per_unit
    if not mpu:
        return None
    strokes = region.strokes()
    segs = UC.segments(strokes)
    closed = [st for st in strokes if st.closed]
    excl = set(enclosing_outlines(region, mpu)) | cut_line_entities(region) | frame_stack_ids(region)
    poly = outline(region, mpu, excl, wall_axes=True)   # 28 Nov 2026 (ROOFSEC2-3): walls on a wall-named axis layer count
    cut_ids = cut_line_entities(region)
    if cut_ids:
        # 28 Nov 2026 (round 5b3, C10): a layer named for the section cut that takes the outline under half when it is
        # left out draws the walls (its strokes stay in the outline; the body test treats them as unsure annotation)
        whole = outline(region, mpu, excl - cut_ids, wall_axes=True)
        if whole is not None and not whole.is_empty and (poly is None or poly.area < TIGHT_MIN_SHARE * whole.area):
            excl, poly = excl - cut_ids, whole
    if poly is None:
        return None
    bx = poly.bounds
    beyond = CUT_MARK_BEYOND_M / mpu
    reach = CUT_MARK_REACH_M / mpu
    side = (CUT_MARK_SIDE_M[0] / mpu, CUT_MARK_SIDE_M[1] / mpu)
    cands: dict = {}
    for t in region.texts:
        word = T.fold(t.text).strip()
        if not CUT_MARK_RE.match(word) or (letter and word != letter):
            continue
        if _in_bubble(t.point, closed, mpu):
            continue
        tris = _triangles_near(t.point, segs, closed, reach, side)
        if tris:
            cands.setdefault(word, []).append((t, tris))
    cache: dict = {}

    def tight():
        """The building's outline without its annotation layers (dimensions, axes, texts, hatches): the letters of a cut
        stand outside it (round 5b fix-up, SECTIONS-3). 28 Nov 2026 (round 5b2, ROOFSEC2-3): a layer annotates by the
        words of its name (``annotation_roles``, the reader's layer vocabulary), and when leaving out the layers that
        may still draw walls takes the outline under half of the outline without the sure ones alone
        (``TIGHT_MIN_SHARE``), those layers held the walls: that outline stands in. 28 Nov 2026 (round 5b3, C4 and C5:
        a dimension chain on 'DIM_WALL' and a closed frame on 'DIMH' or a site-paving hatch boundary on 'TARAMA' stayed
        in the body and real cuts were lost): ``annotation_split`` says which entities annotate and which of them surely
        never draw a wall; a long closed line has no exception any more (the half-outline test keeps a wall's)."""
        if "p" not in cache:
            ann, sure = annotation_split(region, mpu)
            # round 5b3 (C10): the cut-line layers are section layers (unsure annotation): the outline the body is
            # checked against keeps them, so walls drawn on such a layer still make the building
            ex = excl - cut_ids
            body = outline(region, mpu, ex | ann, wall_axes=True)
            base = outline(region, mpu, ex | sure, wall_axes=True) if ann - sure else body

            def ok(g) -> bool:
                return g is not None and not g.is_empty

            if ok(base) and (not ok(body) or body.area < TIGHT_MIN_SHARE * base.area):
                body = base
            cache["p"] = body if ok(body) else None
        return cache["p"]

    best = None
    for jog in (False, True):
        # 27 Nov 2026 (audit fix round 5b, R22: real10's 'A' marks stand 2.4 m apart across the cut, a jogged cut line,
        # and the section's direction stayed unknown): a pair offset across the cut by up to CUT_MARK_JOG of its distance
        # is a jogged cut when no straight pair exists and every triangle of both marks points the same way across it
        for word, items in cands.items():
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    (ta, tra), (tb, trb) = items[i], items[j]
                    pa, pb = ta.point, tb.point
                    d = math.dist(pa, pb)
                    if d <= 0:
                        continue
                    dx, dy = abs(pb[0] - pa[0]), abs(pb[1] - pa[1])
                    if min(dx, dy) > (CUT_MARK_JOG if jog else CUT_MARK_ALIGN) * d:
                        continue
                    if jog and min(dx, dy) <= CUT_MARK_ALIGN * d:
                        continue                      # a straight pair: found in the first pass
                    axis = 0 if dx >= dy else 1
                    lo, hi = sorted((pa[axis], pb[axis]))
                    if (lo > bx[axis] + beyond or hi < bx[axis + 2] - beyond) and \
                            not _outside_both(poly, pa, pb, axis, beyond, tight() or poly):
                        continue                          # not on both sides of the building
                    if jog:
                        sgn = 1.0 if pb[axis] >= pa[axis] else -1.0
                        u = (sgn, 0.0) if axis == 0 else (0.0, sgn)
                    else:
                        u = ((pb[0] - pa[0]) / d, (pb[1] - pa[1]) / d)
                    raw = [_arrow_dir(tri, pa, u) for tri, _i in tra + trb]
                    dirs = [v for v in raw if v is not None]
                    view = dirs[0] if dirs and all(abs(v[0] - dirs[0][0]) + abs(v[1] - dirs[0][1]) < 1e-6
                                                   for v in dirs) else None
                    if jog and (view is None or len(dirs) < 2 or not any(_arrow_dir(tri, pa, u) for tri, _i in tra)
                                or not any(_arrow_dir(tri, pa, u) for tri, _i in trb)):
                        continue                      # a jogged cut needs both marks pointing the same way
                    rec = {"a": pa, "b": pb, "letter": word, "view": view,
                           "entities": sorted({ta.id, tb.id} | {i for _t, i in tra + trb})}
                    if jog:
                        rec["jogged"] = True
                    key = (view is not None, d)
                    if best is None or key > best[0]:
                        best = (key, rec)
        if best is not None:
            break
    return best[1] if best else None


CUT_MARK_SPAN_SHARE = 0.8        # 27 Nov 2026 (round 5b): ... or apart along the cut by this share of the outline's extent


ANNOTATION_ROLES = ("dimension", "axis", "text", "hatch", "section")   # layer roles (layer_names.ROLES) that annotate
SURE_ANNOTATION_ROLES = ("dimension", "axis")    # ... of them the roles that never draw a wall
LEVEL_MARK_WORDS = ("KOT", "KOTLAR")             # level marks; 'LEVEL' also names a floor's own layers ('LEVEL_01')
TIGHT_MIN_SHARE = 0.5           # an outline without the unsure annotation layers under this share: those held the walls


def _name_roles(layer) -> tuple:
    """``(annotation roles of the layer name's words, whether a word of it names a wall)`` (pure): the reader's layer
    vocabulary (``layer_names.layer_roles``), ``level`` for a level-mark word."""
    if not layer:
        return set(), False
    from wenart.ingest.generic import layer_names as LN
    from wenart.textfold import fold_ascii
    roles = LN.layer_roles(layer)
    out = roles & set(ANNOTATION_ROLES)
    if set(re.findall(r"[A-Z]+", fold_ascii(str(layer)).upper())) & set(LEVEL_MARK_WORDS):
        out.add("level")
    return out, bool(roles & set(LN.WALL_ROLES))


def annotation_roles(layer) -> set:
    """28 Nov 2026 (round 5b2, ROOFSEC2-3): the annotation roles of a layer by the words of its name (the reader's layer
    vocabulary: 'DIMH', 'OLCU', 'AKS NO', 'TEXT', 'kesit'), ``level`` for a level-mark word ('KOT_1'); empty for a
    layer whose name also names a wall ('AKS_DUVAR', 'DUVAR_KOT0': ``mixed_layer``) and for a floor's own layer
    ('LEVEL_01')."""
    roles, wall = _name_roles(layer)
    return set() if wall else roles


def annotation_layer(layer) -> bool:
    """A layer whose name annotates (``annotation_roles``)."""
    return bool(annotation_roles(layer))


def mixed_layer(layer) -> bool:
    """28 Nov 2026 (round 5b3, C4): a layer whose name has both an annotation word and a wall word ('DIM_WALL',
    'A-WALL-DIMS', 'OLCU_DUVAR', 'HATCH_BETON', 'AKS_DUVAR'): its content decides (``layer_content``)."""
    roles, wall = _name_roles(layer)
    return bool(roles) and wall


def layer_content(region, mpu: float) -> dict:
    """28 Nov 2026 (round 5b3, C4): ``{layer: "dimension" | "hatch" | "strokes"}`` by what each layer of ``region``
    holds (pure): DIMENSION entities at least as many as its other entities, or number texts making a share of its
    content: dimension; HATCH entities at least as many as its other entities, or many short strokes (an exploded
    hatch pattern): hatch; else plain strokes. 28 Nov 2026 (round 5b4, M3: one level mark '+0.00' on a wall layer made
    it a dimension layer and its walls left the building): the texts count by their share, the rule the reader uses
    for a layer's role from its content (``layer_geometry``: at least ``TEXT_MIN`` texts, ``TEXT_SHARE`` of the
    layer's items, ``NUMERIC_SHARE`` of them numbers)."""
    from wenart.ingest.generic import layer_geometry as LG
    from wenart.sheets import exterior as EX
    _dims_t, hatch_s = EX._annotation_layers(region, mpu)
    count: dict = {}
    for e in region.ents:
        c = count.setdefault(e.layer, [0, 0, 0])
        c[0 if (e.dim is not None or e.kind == "DIMENSION") else 1 if e.kind == "HATCH" else 2] += 1
    texts: dict = {}
    for t in region.texts:
        n = texts.setdefault(t.layer, [0, 0])
        n[0] += 1
        n[1] += bool(LG.NUMERIC_RE.match(LG.B.fold_ascii(str(t.text or "")).strip().upper()))
    out = {}
    for layer, (nd, nh, no) in count.items():
        nt, num = texts.get(layer, (0, 0))
        numbers = nt >= LG.TEXT_MIN and nt >= LG.TEXT_SHARE * (nt + nd + nh + no) and num >= LG.NUMERIC_SHARE * nt
        if (nd and nd >= no) or numbers:
            out[layer] = "dimension"
        elif (nh and nh >= no) or layer in hatch_s:
            out[layer] = "hatch"
        else:
            out[layer] = "strokes"
    return out


def annotation_split(region, mpu: float) -> tuple:
    """28 Nov 2026 (round 5b3, C4, C5): ``(annotation entity ids, the sure ones)`` of a region for the cut letters'
    body (pure). Sure (left out of the body and of the outline it is checked against): an entity on a layer whose name
    is a dimension or axis word only, a HATCH entity on a layer that names no wall (a fill: its boundary is no wall
    line, a site-paving hatch round the house), and the entities of a mixed-name layer (``mixed_layer``) that holds
    dimensions (``layer_content``). Unsure (left out of the body; the outline without them stands in when the body
    then shrinks under ``TIGHT_MIN_SHARE`` of it: they held the walls): the entities of a text, hatch, section or
    level-mark layer and of a mixed-name layer that holds hatches or plain strokes."""
    content = None
    ann, sure = set(), set()
    for e in region.ents:
        roles, wall = _name_roles(e.layer)
        if e.kind == "HATCH" and not wall:
            ann.add(e.id)
            sure.add(e.id)
        elif roles and not wall:
            ann.add(e.id)
            if roles & set(SURE_ANNOTATION_ROLES):
                sure.add(e.id)
        elif roles and wall:
            if content is None:
                content = layer_content(region, mpu)
            ann.add(e.id)
            if content.get(e.layer) == "dimension":
                sure.add(e.id)
    return ann, sure


def _wall_layer(layer) -> bool:
    """A layer whose name holds a wall word (the reader's wall roles: wall, plaster, structure) (pure)."""
    if not layer:
        return False
    from wenart.ingest.generic import layer_names as LN
    return bool(LN.layer_roles(layer) & set(LN.WALL_ROLES))


def _outside_both(poly, pa, pb, axis: int, beyond: float = 0.0, body=None) -> bool:
    """27 Nov 2026 (audit fix round 5b, R22: real10's bottom 'A' stands at its facade line, inside the outline's box that
    a pointed bay, steps and balconies widen): two letters stand on both sides of the building also when they lie on
    opposite sides of the outline's centre along the cut, at least ``CUT_MARK_SPAN_SHARE`` of the outline's extent apart.
    28 Nov 2026 (fix-up, SECTIONS-3: two 'WC' labels inside a plan made a cut): each letter lies outside the building's
    body (``body``: the caller's outline without annotation layers, else ``poly``) or within ``beyond`` of its boundary
    (pure; the caller asks for their triangles too)."""
    try:
        c = poly.centroid
        b = poly.bounds
        ext = b[axis + 2] - b[axis]
        ca = (c.x, c.y)[axis]
        da, db = pa[axis] - ca, pb[axis] - ca
        if not (ext > 0 and da * db < 0 and abs(pb[axis] - pa[axis]) >= CUT_MARK_SPAN_SHARE * ext):
            return False
        inner = body if body is not None else poly
        for q in (pa, pb):
            pt = Point(q)
            if inner.contains(pt) and inner.exterior.distance(pt) > beyond:
                return False
        return True
    except Exception:  # noqa: BLE001 - a broken outline gives no cut (the box rule decides)
        return False


def _crosses(region, mpu: float, a, b, skip: set) -> bool:
    """28 Nov 2026 (round 5b4, M2): the segment ``a``-``b`` crosses the plan: it properly crosses at least
    ``CUT_CROSS_MIN`` segments of the entities not in ``skip`` (the crossing ``CUT_CROSS_TOL_M`` or more from the ends of
    both) (pure). A section's cut line runs across the building's walls; a wall meets the others at its ends and at
    T-junctions and crosses none."""
    tol = CUT_CROSS_TOL_M / mpu
    ax, ay = b[0] - a[0], b[1] - a[1]
    L = math.hypot(ax, ay)
    if L <= 2 * tol:
        return False
    n = 0
    for e in region.ents:
        if e.id in skip:
            continue
        for c, d, _st in UC.segments(e.strokes):
            cx, cy = d[0] - c[0], d[1] - c[1]
            den = ax * cy - ay * cx
            if abs(den) <= 1e-12:
                continue
            t = ((c[0] - a[0]) * cy - (c[1] - a[1]) * cx) / den
            u = ((c[0] - a[0]) * ay - (c[1] - a[1]) * ax) / den
            M = math.hypot(cx, cy)
            if tol / L <= t <= 1.0 - tol / L and M > 2 * tol and tol / M <= u <= 1.0 - tol / M:
                n += 1
                if n >= CUT_CROSS_MIN:
                    return True
    return False


def _cut_from_marks(plans: list, letter: Optional[str]) -> Optional[dict]:
    """``cut_line``'s record from the cut marks (``cut_marks``) of the first registered plan that draws them."""
    for r in plans:
        tf, mpu = r.transform_to_building, r.metres_per_unit
        if tf is None or not mpu:
            continue
        m = cut_marks(r, letter)
        if m is None:
            continue
        a, b = m["a"], m["b"]
        length = math.dist(a, b)
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        bux, buy = tf[0] * ux + tf[1] * uy, tf[3] * ux + tf[4] * uy
        axis = "x" if abs(bux) >= abs(buy) else "y"
        mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        mx, my = tf[0] * mid[0] + tf[1] * mid[1] + tf[2], tf[3] * mid[0] + tf[4] * mid[1] + tf[5]
        at = my if axis == "x" else mx
        flipped, view = None, None
        if m["view"] is not None:
            vx, vy = m["view"]
            bvx, bvy = tf[0] * vx + tf[1] * vy, tf[3] * vx + tf[4] * vy
            n = math.hypot(bvx, bvy) or 1.0
            bvx, bvy = bvx / n, bvy / n
            left = (-bvy, bvx)
            flipped = bool((left[0] if axis == "x" else left[1]) > 0)
            view = [round(bvx, 4) + 0.0, round(bvy, 4) + 0.0]
        rec = {"axis": axis, "at": round(at, 4) + 0.0, "flipped": flipped, "view": view, "region": r.id,
               "entities": m["entities"], "letter": m["letter"], "method": "cut_marks",
               "line": [[round(tf[0] * q[0] + tf[1] * q[1] + tf[2], 4) + 0.0,
                         round(tf[3] * q[0] + tf[4] * q[1] + tf[5], 4) + 0.0] for q in (a, b)]}
        if m.get("jogged"):
            # 27 Nov 2026 (round 5b): 'at' is the middle of the two marks; each half of the cut runs at its own mark
            rec["jogged"] = True
            ends = []
            for q in (a, b):
                qx, qy = tf[0] * q[0] + tf[1] * q[1] + tf[2], tf[3] * q[0] + tf[4] * q[1] + tf[5]
                ends.append([round(qx if axis == "x" else qy, 4) + 0.0, round(qy if axis == "x" else qx, 4) + 0.0])
            rec["ends"] = sorted(ends)            # [[along the axis, across it (the cut's place there)], ...]
        return rec
    return None


def roof_outlines(region, mpu: float) -> list:
    """Closed outlines around the whole top plan with a 0.2-2 m margin (the roof outline drawn on it)."""
    return enclosing_outlines(region, mpu, ROOF_MARGIN_M[1])


def axis_strokes(region) -> set:
    """The ids of the region's axis lines (``generic.axes``: a grid layer, a centre / dash-dot linetype or a bubble at
    their end; 2 Nov 2026): never part of an outline or a core."""
    from wenart.ingest.generic import axes as AX
    return AX.axis_line_ids([st for e in region.ents for st in e.strokes], region.texts)


def outline(region, mpu: float, exclude: set, wall_axes: bool = False) -> Optional[Polygon]:
    """The plan's outline polygon in source units (None when nothing long enough is drawn). 2 Nov 2026: without the
    axis lines (``axis_strokes``). 28 Nov 2026 (round 5b2, ROOFSEC2-3): ``wall_axes``: an "axis" stroke on a layer that
    also names a wall ('AKS_DUVAR') stays (the cut letters' body test)."""
    lines = []
    min_len = SEGMENT_MIN_M / mpu
    axes = axis_strokes(region)
    for e in region.ents:
        if e.id in exclude or e.dim is not None:
            continue
        for a, b, st in UC.segments(e.strokes):
            if getattr(st, "id", None) in axes and not (wall_axes and _wall_layer(getattr(st, "layer", None))):
                continue
            if math.dist(a, b) >= min_len:
                lines.append(LineString([a, b]))
    if not lines:
        return None
    grow = GROW_M / mpu
    merged = unary_union([ln.buffer(grow, cap_style="square", join_style="mitre") for ln in lines])
    polys = list(merged.geoms) if isinstance(merged, MultiPolygon) else [merged]
    best = max(polys, key=lambda p: p.area)
    filled = Polygon(best.exterior).buffer(-grow, join_style="mitre")
    if filled.is_empty:
        return None
    if isinstance(filled, MultiPolygon):
        filled = max(filled.geoms, key=lambda p: p.area)
    return filled


def _points(poly: Polygon, scale: float) -> np.ndarray:
    ring = shapely.segmentize(LineString(np.asarray(poly.exterior.coords) * scale), SAMPLE_M)
    return np.asarray(ring.coords)[:-1]


def _rot(theta_deg: float) -> np.ndarray:
    t = math.radians(theta_deg)
    return np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])


def _nearest(ring: LineString, pts: np.ndarray) -> np.ndarray:
    geoms = shapely.points(pts)
    d = shapely.line_locate_point(ring, geoms)
    q = shapely.line_interpolate_point(ring, d)
    return shapely.get_coordinates(q)


def icp(moving: np.ndarray, ring: LineString, shift: np.ndarray) -> tuple[np.ndarray, float]:
    """Trimmed translation-only ICP; returns the shift and the trimmed RMS."""
    t = shift.copy()
    rms = math.inf
    for _ in range(ICP_ITERS):
        p = moving + t
        q = _nearest(ring, p)
        d = np.hypot(*(q - p).T)
        keep = np.argsort(d)[: max(3, int(TRIM * len(d)))]
        step = (q[keep] - p[keep]).mean(axis=0)
        t = t + step
        rms = float(np.sqrt(np.mean(d[keep] ** 2)))
        if np.hypot(*step) < 1e-5:
            break
    return t, rms


def _is_bubble(e, mpu: float) -> bool:
    """A circle of an axis bubble's size (``GRID_BUBBLE_M``): a CIRCLE, or one closed stroke in a square box."""
    w, h = (e.box[2] - e.box[0]) * mpu, (e.box[3] - e.box[1]) * mpu
    if not (GRID_BUBBLE_M[0] <= w <= GRID_BUBBLE_M[1] and abs(w - h) <= 0.15 * max(w, h)):
        return False
    if e.kind == "CIRCLE":
        return True
    return len(e.strokes) == 1 and bool(getattr(e.strokes[0], "closed", False)) and e.rect is None


def grid_axes(region, mpu: Optional[float]) -> dict:
    """``{label: ("v", x) | ("h", y)}`` in metres of the region's frame (source units x ``mpu``): the labelled axes of
    its grid (the module docstring): a label (``GRID_LABEL_RE``) inside a bubble (``_is_bubble``); an axis needs two
    bubbles of its label at least ``GRID_SPAN_M`` apart along it, their cross coordinates within ``GRID_ALIGN_M`` (the
    largest such group of the label: a section marker of the same letter does not count)."""
    if not mpu:
        return {}
    bubbles = [e for e in region.ents if _is_bubble(e, mpu)]
    if not bubbles:
        return {}
    by_label: dict = {}
    for t in region.texts:
        label = str(t.text or "").strip().upper()
        if not GRID_LABEL_RE.match(label):
            continue
        p = t.point
        host = next((b for b in bubbles if b.box[0] <= p[0] <= b.box[2] and b.box[1] <= p[1] <= b.box[3]), None)
        if host is not None:
            by_label.setdefault(label, []).append((host.centre[0] * mpu, host.centre[1] * mpu))
    out = {}
    for label, pts in by_label.items():
        best = None
        for orient, cross, along in (("v", 0, 1), ("h", 1, 0)):
            for p in pts:
                group = [q for q in pts if abs(q[cross] - p[cross]) <= GRID_ALIGN_M]
                span = max(q[along] for q in group) - min(q[along] for q in group)
                if len(group) >= 2 and span >= GRID_SPAN_M and (best is None or len(group) > best[0]):
                    best = (len(group), orient, sum(q[cross] for q in group) / len(group))
        if best is not None:
            out[label] = (best[1], best[2])
    return out


def _turn_axis(orient: str, c: float, theta: float) -> tuple[str, float]:
    """An axis line (``v`` at x = c, ``h`` at y = c) turned by ``theta`` (0/90/180/270 degrees) about the origin."""
    k = int(round(theta / 90.0)) % 4
    if orient == "v":
        return [("v", c), ("h", c), ("v", -c), ("h", -c)][k]
    return [("h", c), ("v", -c), ("h", -c), ("v", c)][k]


def grid_fit(ref_axes: dict, axes: dict) -> Optional[dict]:
    """The rotation (0/90/180/270) and shift (metres) that put ``axes`` on ``ref_axes`` by label (pure; the module
    docstring): ``{"rotation_deg", "shift": [dx, dy], "residual_m", "axes": {"v": n, "h": n}}`` (``p_ref = R p +
    shift``), the rotation with the lowest RMS of the labels' offsets (0 degrees on ties), at least ``GRID_MIN_AXES``
    shared axes in each direction; None without."""
    best = None
    for theta in (0.0, 90.0, 180.0, 270.0):
        dx, dy = [], []
        for label, (orient, c) in axes.items():
            if label not in ref_axes:
                continue
            o2, c2 = _turn_axis(orient, c, theta)
            ro, rc = ref_axes[label]
            if o2 == ro:
                (dx if ro == "v" else dy).append(rc - c2)
        if len(dx) < GRID_MIN_AXES or len(dy) < GRID_MIN_AXES:
            continue
        tx, ty = float(np.median(dx)), float(np.median(dy))
        res = float(np.sqrt(np.mean([(d - tx) ** 2 for d in dx] + [(d - ty) ** 2 for d in dy])))
        key = (round(res, 4), theta != 0.0)
        if best is None or key < best[0]:
            best = (key, {"rotation_deg": theta, "shift": [_r(tx), _r(ty)], "residual_m": round(res, 4),
                          "axes": {"v": len(dx), "h": len(dy)}})
    return best[1] if best else None


def lift_anchor(region) -> Optional[tuple[float, float]]:
    """The point of the region's lift label (``LIFT_RE``: asansör, elevator, lift, Aufzug, ascenseur; a lift machine
    room above the shaft too), in source units; the one nearest the region's centre when there are several.

    19 Nov 2026 (review A3, OA3-10: real13 L-2 was registered 1.32 m off on its 'ASANSÖR MAKİNA HİDROLİK' beside the
    shaft, its 'ASANSÖR BOŞLUĞU' over it): the shaft's own labels first, a machine room's (``building.machine_room``)
    only when the region has no other."""
    from wenart import building as B
    from wenart.sheets import titles as T
    labels = [t.point for t in region.texts if LIFT_RE.search(T.fold(t.text or ""))]
    if not labels:
        return None
    shaft = [t.point for t in region.texts if LIFT_RE.search(T.fold(t.text or "")) and not B.machine_room(t.text)]
    labels = shaft or labels
    b = region.geometry_box
    c = ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
    return min(labels, key=lambda p: math.dist(p, c))


def core_segments(region, mpu: float, centre, exclude: set) -> list:
    """The straight strokes (metres, the region's frame) of the core around ``centre`` (source units): every segment
    of at least ``CORE_SEGMENT_MIN_M`` whose middle lies within ``CORE_RADIUS_M`` of it; no dimension, no cut line."""
    cx, cy = centre[0] * mpu, centre[1] * mpu
    out = []
    axes = axis_strokes(region)
    for e in region.ents:
        if e.id in exclude or e.dim is not None:
            continue
        for a, b, st in UC.segments(e.strokes):
            if getattr(st, "id", None) in axes:
                continue
            a_m, b_m = (a[0] * mpu, a[1] * mpu), (b[0] * mpu, b[1] * mpu)
            if math.dist(a_m, b_m) < CORE_SEGMENT_MIN_M:
                continue
            mid = ((a_m[0] + b_m[0]) / 2.0, (a_m[1] + b_m[1]) / 2.0)
            if math.dist(mid, (cx, cy)) <= CORE_RADIUS_M:
                out.append((a_m, b_m))
    return out


def stair_eyes(region, mpu: float, centre) -> list:
    """``[((cx, cy) metres, radii)]``: the sets of concentric arcs (a spiral stair's eye and newel) within
    ``STAIR_REACH_M`` of ``centre`` (source units): arcs and circles of ``STAIR_RADII_M`` grouped by their centre
    (1 cm), each set with at least two radii (rounded to 1 cm)."""
    if centre is None:
        return []
    groups: dict = {}
    for e in region.ents:
        for st in e.strokes:
            arc = getattr(st, "arc", None)
            if not arc:
                continue
            cx, cy = float(arc["center"][0]) * mpu, float(arc["center"][1]) * mpu
            r = float(arc["radius"]) * mpu
            if not (STAIR_RADII_M[0] <= r <= STAIR_RADII_M[1]):
                continue
            if math.dist((cx, cy), (centre[0] * mpu, centre[1] * mpu)) > STAIR_REACH_M:
                continue
            key = (round(cx, 2), round(cy, 2))
            g = groups.setdefault(key, {"radii": set(), "pts": []})
            g["radii"].add(round(r, 2))
            g["pts"].append((cx, cy))
    return [((sum(p[0] for p in g["pts"]) / len(g["pts"]), sum(p[1] for p in g["pts"]) / len(g["pts"])), g["radii"])
            for g in groups.values() if len(g["radii"]) >= 2]


def stair_fit(ref_eyes: list, eyes: list, theta: float) -> Optional[dict]:
    """The shift (metres, ``p_ref = R(theta) p + shift``) that puts a stair's eye on the reference's same stair: the
    pair of arc sets sharing the most radii (at least ``STAIR_COMMON_MIN``); None without one (pure)."""
    best = None
    rot = _rot(theta)
    for c0, r0 in ref_eyes:
        for c1, r1 in eyes:
            common = len({round(r, 2) for r in r0} & {round(r, 2) for r in r1})
            if common < STAIR_COMMON_MIN:
                continue
            p = np.asarray(c1) @ rot.T
            shift = [_r(c0[0] - p[0]), _r(c0[1] - p[1])]
            if best is None or common > best["common"]:
                best = {"shift": shift, "common": common, "centre_ref": [round(c0[0], 3), round(c0[1], 3)]}
    return best


def core_fit(ref_segs: list, ref_anchor, segs: list, anchor, theta: float) -> Optional[dict]:
    """The shift (metres; ``p_ref = R(theta) p + shift``) that puts the core's walls on the reference core's (pure;
    2 Nov 2026, user: "align according to shaft"): translation-only trimmed ICP of the core's sampled strokes onto the
    reference core's strokes, started from the lift labels on each other. ``{"shift", "rms_m", "points"}``; None
    without strokes on either side."""
    if not ref_segs or not segs:
        return None
    ref_geom = shapely.MultiLineString([list(s) for s in ref_segs])
    pts = []
    for a, b in segs:
        line = shapely.segmentize(LineString([a, b]), SAMPLE_M)
        pts.extend(np.asarray(line.coords).tolist())
    pts = np.asarray(pts, dtype=float) @ _rot(theta).T
    an = np.asarray(anchor, dtype=float) @ _rot(theta).T
    t = np.asarray(ref_anchor, dtype=float) - an
    rms = math.inf
    for _ in range(ICP_ITERS):
        p = pts + t
        q = shapely.get_coordinates(shapely.shortest_line(ref_geom, shapely.points(p)))[0::2]
        d = np.hypot(*(q - p).T)
        keep = d <= np.quantile(d, TRIM)
        step = (q[keep] - p[keep]).mean(axis=0)
        t = t + step
        new = float(np.sqrt(np.mean(d[keep] ** 2)))
        if abs(rms - new) < 1e-6 and float(np.hypot(*step)) < 1e-6:
            rms = new
            break
        rms = new
    return {"shift": [_r(t[0]), _r(t[1])], "rms_m": round(rms, 4), "points": int(len(pts))}


def stair_segments(region, mpu: float) -> tuple[np.ndarray, list]:
    """``(segments, layers)``: the line segments of the stairs drawn on a stair layer or block (``classify.stairs_of``'s
    names), an ``(m, 2, 2)`` array in the drawing's metres (source units x ``mpu``), and the layer names."""
    out, layers = [], set()
    for e in region.ents:
        name = TI.fold(" ".join(x for x in (e.block or "", e.layer or "") if x))
        if not (SC.STAIR_RE.search(name) or LN.geometry_role(e.layer) == "stair"):      # 22 Nov 2026 (S5)
            continue
        layers.add(e.block or e.layer)
        for st in e.strokes:
            pts = np.asarray(getattr(st, "pts", []) or [], dtype=float).reshape(-1, 2) * mpu
            if len(pts) >= 2:
                out.append(np.stack([pts[:-1], pts[1:]], axis=1))
    return (np.vstack(out) if out else np.zeros((0, 2, 2))), sorted(x for x in layers if x)


def sample_segments(segs: np.ndarray) -> np.ndarray:
    """Points every ``STAIR_SAMPLE_M`` along the segments (their ends included)."""
    out = []
    for a, b in segs:
        n = max(1, int(float(np.hypot(*(b - a))) / STAIR_SAMPLE_M))
        out.append(a + (b - a) * (np.arange(n + 1)[:, None] / n))
    return np.vstack(out) if out else np.zeros((0, 2))


def _nearest_on_segments(pts: np.ndarray, segs: np.ndarray, chunk: int = 800) -> tuple[np.ndarray, np.ndarray]:
    """For each point: the distance to the nearest segment and the nearest point on it. 3 Nov 2026: points matched to
    points sampled along lines alias (a line parallel to the shift "matches" one sample along), so the refinement and
    the share use the segments themselves."""
    a, b = segs[:, 0, :], segs[:, 1, :]
    ab = b - a
    ll = np.maximum((ab ** 2).sum(-1), 1e-12)
    d = np.empty(len(pts))
    q = np.empty((len(pts), 2))
    for i in range(0, len(pts), chunk):
        p = pts[i:i + chunk, None, :]
        t = np.clip(((p - a[None]) * ab[None]).sum(-1) / ll[None], 0.0, 1.0)
        c = a[None] + t[..., None] * ab[None]
        dd = ((p - c) ** 2).sum(-1)
        k = dd.argmin(1)
        r = np.arange(len(k))
        d[i:i + chunk] = np.sqrt(dd[r, k])
        q[i:i + chunk] = c[r, k]
    return d, q


def _raster(pts: np.ndarray, origin: np.ndarray, shape: tuple) -> np.ndarray:
    g = np.zeros(shape)
    ij = np.floor((pts - origin) / STAIR_SAMPLE_M).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < shape[0]) & (ij[:, 1] < shape[1])
    g[ij[ok, 0], ij[ok, 1]] = 1.0
    return g


def stair_layer_fit(target: np.ndarray, moving: np.ndarray) -> Optional[dict]:
    """The shift (metres) that lays the ``moving`` stair points (the plan's, rotated, ``sample_segments``) on the
    ``target`` stair segments (a placed level's, building metres, ``(m, 2, 2)``): the best cross-correlation of the two
    rasters (the target's grown by one cell), refined by the nearest points on the target's segments (translation
    only). ``{"shift", "share", "score", "second"}`` (``share``: the moving points within ``MATCH_M`` of a target
    segment after the refinement; ``second``: the best raster score of a shift ``STAIR_LAYER_FAR_M`` away, as a share
    of the best one's) or None (too few points) (pure)."""
    tpts = sample_segments(target) if len(target) else np.zeros((0, 2))
    if len(moving) < STAIR_LAYER_MIN_POINTS or len(tpts) < STAIR_LAYER_MIN_POINTS:
        return None
    tmin, mmin = tpts.min(0), moving.min(0)
    size = (np.ceil((tpts.max(0) - tmin) / STAIR_SAMPLE_M) + np.ceil((moving.max(0) - mmin) / STAIR_SAMPLE_M)
            + 3).astype(int)
    shape = (int(size[0]), int(size[1]))
    g = _raster(tpts, tmin, shape)
    grown = g.copy()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            grown = np.maximum(grown, np.roll(np.roll(g, dx, 0), dy, 1))
    h = _raster(moving, mmin, shape)
    corr = np.real(np.fft.ifft2(np.fft.fft2(grown) * np.conj(np.fft.fft2(h)))) / max(h.sum(), 1.0)

    def shift_of(k: int) -> np.ndarray:
        i, j = np.unravel_index(k, corr.shape)
        i = i - shape[0] if i > shape[0] // 2 else i
        j = j - shape[1] if j > shape[1] // 2 else j
        return tmin - mmin + np.array([i, j], dtype=float) * STAIR_SAMPLE_M

    flat = corr.ravel()
    order = np.argsort(flat)[::-1]
    best = shift_of(int(order[0]))
    score = float(flat[order[0]])
    second = 0.0
    for k in order[1:20000]:
        if float(np.hypot(*(shift_of(int(k)) - best))) > STAIR_LAYER_FAR_M:
            second = float(flat[k]) / score if score > 0 else 0.0
            break
    t = best.copy()
    for _ in range(60):
        d, q = _nearest_on_segments(moving + t, target)
        keep = d < STAIR_LAYER_REFINE_M
        if keep.sum() < 10:
            break
        step = (q[keep] - (moving[keep] + t)).mean(0)
        t = t + step
        if float(np.hypot(*step)) < 1e-6:
            break
    d, _ = _nearest_on_segments(moving + t, target)
    return {"shift": [_r(t[0]), _r(t[1])], "share": round(float((d <= MATCH_M).mean()), 4),
            "score": round(score, 4), "second": round(second, 4)}


def _stair_layer(r, mpu: float, placed: list, cache: dict) -> Optional[dict]:
    """The stair-layer placement of plan ``r`` (``stair_layer_fit``) onto the best of the ``placed`` plans, the
    adjacent levels first, at the sheet's orientation, else another rotation; None without a clear one."""
    segs, layers = stair_segments(r, mpu)
    pts = sample_segments(segs)
    if len(pts) < STAIR_LAYER_MIN_POINTS:
        return None
    order = (r.level or {}).get("order")

    def target_of(p) -> np.ndarray:
        if p.id not in cache:
            ts, _ = stair_segments(p, p.metres_per_unit)
            tf = p.transform_to_building
            u = ts / p.metres_per_unit
            cache[p.id] = np.stack([tf[0] * u[..., 0] + tf[1] * u[..., 1] + tf[2],
                                    tf[3] * u[..., 0] + tf[4] * u[..., 1] + tf[5]], axis=-1) if len(ts) else ts
        return cache[p.id]

    def near(p) -> bool:
        o = (p.level or {}).get("order")
        return order is not None and o is not None and abs(o - order) == 1

    for group in ([p for p in placed if near(p)], [p for p in placed if not near(p)]):
        found = []
        for theta in (0.0, 90.0, 180.0, 270.0):
            moving = pts @ _rot(theta).T
            for p in group:
                fit = stair_layer_fit(target_of(p), moving)
                if fit is None or fit["share"] < STAIR_LAYER_SHARE or fit["second"] >= STAIR_LAYER_UNIQUE:
                    continue
                found.append(dict(fit, rotation_deg=theta, target=p.id, target_level=(p.level or {}).get("id"),
                                  layers=layers, points=int(len(pts))))
            if found and theta == 0.0:
                break                                      # the sheet's orientation fits: no other rotation is tried
        if found:
            return max(found, key=lambda f: (f["share"], f["rotation_deg"] == 0.0))
    return None


def register(plans: list, reference, conflict: Callable, warnings: list) -> dict:
    """Registers ``plans`` (regions with ``metres_per_unit``) onto ``reference``. Returns ``{region id: outline
    polygon in building metres}`` for the outline cross-checks."""
    outlines: dict[str, Polygon] = {}
    ref_mpu = reference.metres_per_unit
    excl = set(enclosing_outlines(reference, ref_mpu)) | cut_line_entities(reference)
    ref_poly = outline(reference, ref_mpu, excl)
    if ref_poly is None:
        for r in plans:
            r.registration = {"reference": None, "method": "none", "rotation_deg": 0.0, "shift_m": [0.0, 0.0],
                              "residual_m": None, "matched": 0, "stairs_aligned": None,
                              "note": "the reference plan has no outline"}
        warnings.append(f"registration: the reference plan {reference.id} has no outline; plans not registered")
        return outlines
    x0, y0 = ref_poly.bounds[0], ref_poly.bounds[1]
    ref_t = np.array([-x0 * ref_mpu, -y0 * ref_mpu])
    reference.transform_to_building = [ref_mpu, 0.0, _r(ref_t[0]), 0.0, ref_mpu, _r(ref_t[1])]
    reference.registration = {"reference": None, "method": "reference", "rotation_deg": 0.0,
                              "shift_m": [0.0, 0.0], "residual_m": 0.0, "matched": 0,
                              "stairs_aligned": None, "note": None}
    ref_m = affinity.affine_transform(ref_poly, [ref_mpu, 0, 0, ref_mpu, ref_t[0], ref_t[1]])
    outlines[reference.id] = ref_m
    ring = LineString(ref_m.exterior.coords)
    ref_cols = np.array([(c[0] * ref_mpu + ref_t[0], c[1] * ref_mpu + ref_t[1])
                         for c in SC.columns_of(reference, ref_mpu)]).reshape(-1, 2)
    rb = ref_m.bounds
    ref_axes = grid_axes(reference, ref_mpu)
    ref_lift = lift_anchor(reference)
    ref_core = core_segments(reference, ref_mpu, ref_lift, excl) if ref_lift is not None else []
    ref_eyes = stair_eyes(reference, ref_mpu, ref_lift)
    # 3 Nov 2026: the plans placed by a grid or a core first, so a plan without either can lay its stairs on theirs
    placed, stair_cache = [reference], {}
    anchored = {r.id: lift_anchor(r) is not None or bool(ref_axes and r.metres_per_unit
                                                          and grid_axes(r, r.metres_per_unit)) for r in plans}
    for r in sorted(plans, key=lambda x: not anchored.get(x.id)):
        if r is reference:
            continue
        mpu = r.metres_per_unit
        poly = outline(r, mpu, set(enclosing_outlines(r, mpu)) | cut_line_entities(r))
        if poly is None:
            r.registration = {"reference": reference.id, "method": "none", "rotation_deg": 0.0, "shift_m": [0.0, 0.0],
                              "residual_m": None, "matched": 0, "stairs_aligned": None, "note": "no outline"}
            warnings.append(f"registration: {r.file} {r.id} has no outline; not registered")
            continue
        pts0 = _points(poly, mpu)
        grid = grid_fit(ref_axes, grid_axes(r, mpu)) if ref_axes else None
        grid_ok = grid is not None and grid["residual_m"] <= GRID_RESIDUAL_MAX_M
        # 2 Nov 2026 (user: "align according to shaft"): the lift shaft first: the core's walls on the reference
        # core's, at the grid's rotation (else the sheet's, 0 degrees); the grid's exact shift when the two agree
        shaft = None
        walls_shift = arcs_shift = None            # round R2: the other placements, kept in ``registration["candidates"]``
        lift = lift_anchor(r)
        if ref_core and lift is not None:
            theta_s = grid["rotation_deg"] if grid_ok else 0.0
            excl_r = set(enclosing_outlines(r, mpu)) | cut_line_entities(r)
            shaft = core_fit(ref_core, (ref_lift[0] * ref_mpu, ref_lift[1] * ref_mpu),
                             core_segments(r, mpu, lift, excl_r), (lift[0] * mpu, lift[1] * mpu), theta_s)
            if shaft is not None:
                shaft["rotation_deg"] = theta_s
                if grid_ok:
                    shaft["grid_gap_m"] = round(float(math.dist(shaft["shift"], grid["shift"])), 4)
            if shaft is not None and shaft["rms_m"] > CORE_RESIDUAL_MAX_M:
                warnings.append(f"registration: {r.id}: the lift core fits the reference's with an RMS of "
                                f"{shaft['rms_m']:.3f} m (over {CORE_RESIDUAL_MAX_M} m): not used")
                shaft = None
            if shaft is not None:
                walls_shift = list(shaft["shift"])
            # the core's stair, where both plans draw the same one, places the level exactly (the top floor's lift
            # machine room differs from the shaft below; the stair does not)
            stair = stair_fit(ref_eyes, stair_eyes(r, mpu, lift), theta_s) if ref_eyes else None
            if stair is not None:
                arcs_shift = list(stair["shift"])
                gap = round(float(math.dist(stair["shift"], shaft["shift"])), 4) if shaft is not None else None
                shaft = dict(shaft or {"rms_m": None, "points": 0}, shift=stair["shift"], rotation_deg=theta_s,
                             stair=dict(stair, walls_gap_m=gap), method="stair")
                if grid_ok:
                    shaft["grid_gap_m"] = round(float(math.dist(shaft["shift"], grid["shift"])), 4)
        method = None
        stair_layer = None
        if shaft is not None:
            theta = shaft["rotation_deg"]
            core = "stair" if shaft.get("stair") else "shaft"
            if grid_ok and shaft["grid_gap_m"] <= CORE_GRID_AGREE_M:
                t = np.array(grid["shift"], dtype=float) + ref_t
                method = f"{core}_grid"
            else:
                t = np.array(shaft["shift"], dtype=float) + ref_t   # the reference's raw metres -> the building frame
                method = core
                if grid_ok:
                    cid = conflict("shaft_grid_mismatch", [r.id, reference.id],
                                   f"{r.file} {r.id}: the lift shaft and the axis grid place the level "
                                   f"{shaft['grid_gap_m']:.3f} m apart", "the lift shaft is used (user rule)")
                    r.conflicts.append(cid)
        elif grid_ok:
            theta = grid["rotation_deg"]
            t = np.array(grid["shift"], dtype=float) + ref_t       # the reference's raw metres -> the building frame
            method = "axis_grid"
        elif (stair_layer := _stair_layer(r, mpu, placed, stair_cache)) is not None:
            theta = stair_layer["rotation_deg"]
            t = np.array(stair_layer["shift"], dtype=float)        # fitted in the building frame already
            method = "stair_layer"
        else:
            per_theta: dict = {}
            for theta in (0.0, 90.0, 180.0, 270.0):
                rot = _rot(theta)
                pts = pts0 @ rot.T
                mb = (pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())
                inits = [((rb[0] + rb[2]) / 2 - (mb[0] + mb[2]) / 2, (rb[1] + rb[3]) / 2 - (mb[1] + mb[3]) / 2),
                         (rb[0] - mb[0], rb[1] - mb[1]), (rb[2] - mb[2], rb[1] - mb[1]),
                         (rb[0] - mb[0], rb[3] - mb[3]), (rb[2] - mb[2], rb[3] - mb[3])]
                for init in inits:
                    t, rms = icp(pts, ring, np.array(init, dtype=float))
                    if theta not in per_theta or round(rms, 4) < round(per_theta[theta][1], 4):
                        per_theta[theta] = (t, rms)
            # 2 Nov 2026: the sheet's orientation (0 degrees) unless another rotation fits clearly better
            theta = min(per_theta, key=lambda th: (round(per_theta[th][1], 4), th != 0.0))
            if theta != 0.0 and 0.0 in per_theta and per_theta[theta][1] > SAME_ORIENTATION_SHARE * per_theta[0.0][1]:
                theta = 0.0
            t, rms = per_theta[theta]
        rot = _rot(theta)
        pts = pts0 @ rot.T + t
        method = method or "outline_icp"
        cols = np.array([np.asarray(c) * mpu @ rot.T + t for c in SC.columns_of(r, mpu)]).reshape(-1, 2)
        matched_cols = []
        if len(cols) and len(ref_cols):
            for c in cols:
                d = np.hypot(*(ref_cols - c).T)
                k = int(np.argmin(d))
                if d[k] <= COLUMN_MATCH_M:
                    matched_cols.append(ref_cols[k] - c)
        note = None
        if method == "stair_layer":
            matched_cols = []                  # the stairs place the level: the columns do not move it
            note = (f"the stairs drawn on {', '.join(repr(x) for x in stair_layer['layers'][:3])}: "
                    f"{stair_layer['share']:.0%} of their lines within {MATCH_M * 100:.0f} cm of the stairs of "
                    f"{stair_layer['target']} ({stair_layer['target_level']}); the next best shift "
                    f"{STAIR_LAYER_FAR_M:.1f} m away scores {stair_layer['second']:.0%} of it")
        if method in ("stair", "stair_grid", "shaft", "shaft_grid", "axis_grid"):
            matched_cols = []                  # the shaft or the grid places the level: the columns do not move it
            parts = []
            if shaft is not None and shaft.get("stair"):
                st = shaft["stair"]
                parts.append(f"the core's stair: {st['common']} concentric arcs on the reference's"
                             + (f" ({st['walls_gap_m']:.3f} m from the shaft walls' fit)" if st.get("walls_gap_m")
                                is not None else ""))
            elif shaft is not None:
                parts.append(f"lift shaft: core RMS {shaft['rms_m']:.3f} m over {shaft['points']} points")
            if grid_ok:
                parts.append(f"axis grid: {grid['axes']['v'] + grid['axes']['h']} shared axes, RMS "
                             f"{grid['residual_m']:.3f} m" + (f", {shaft['grid_gap_m']:.3f} m from the shaft's"
                                                               if shaft is not None else ""))
            note = "; ".join(parts)
        if len(matched_cols) >= COLUMNS_MIN:
            t = t + np.mean(matched_cols, axis=0)
            pts = pts0 @ rot.T + t
            method = "columns"
            note = f"{len(matched_cols)} columns matched"
        q = _nearest(ring, pts)
        d = np.hypot(*(q - pts).T)
        residual = float(np.sqrt(np.mean(d ** 2)))
        matched = int((d <= MATCH_M).sum())
        a = mpu * math.cos(math.radians(theta))
        b = mpu * math.sin(math.radians(theta))
        r.transform_to_building = [_r(a), _r(-b), _r(t[0]), _r(b), _r(a), _r(t[1])]
        r.registration = {"reference": reference.id, "method": method, "rotation_deg": theta,
                          "shift_m": [_r(t[0] - ref_t[0]), _r(t[1] - ref_t[1])], "residual_m": round(residual, 4),
                          "matched": matched, "stairs_aligned": None, "note": note}
        outlines[r.id] = affinity.affine_transform(poly, [a, -b, b, a, t[0], t[1]])
        cands = {}
        if grid_ok:
            cands["grid"] = {"shift_m": [_r(grid["shift"][0]), _r(grid["shift"][1])], "rotation_deg": grid["rotation_deg"]}
        if walls_shift is not None:
            cands["shaft_walls"] = {"shift_m": [_r(walls_shift[0]), _r(walls_shift[1])], "rotation_deg": shaft["rotation_deg"]}
        if arcs_shift is not None:
            cands["stair_arcs"] = {"shift_m": [_r(arcs_shift[0]), _r(arcs_shift[1])], "rotation_deg": shaft["rotation_deg"]}
        if stair_layer is not None:
            cands["stair_layer"] = {"shift_m": [_r(stair_layer["shift"][0] - ref_t[0]), _r(stair_layer["shift"][1] - ref_t[1])],
                                    "rotation_deg": stair_layer["rotation_deg"]}
        if cands:
            r.registration["candidates"] = cands
        if grid_ok:
            r.registration["grid_residual_m"] = grid["residual_m"]
            r.registration["grid_axes"] = grid["axes"]
        if shaft is not None:
            r.registration["shaft"] = shaft
        if method == "stair_layer":
            r.registration["stair_layer"] = {k: stair_layer[k] for k in ("target", "share", "second", "points")}
        if method in PLACED_METHODS:
            placed.append(r)
        # a level placed by its shaft, its stairs or the grid whose outline differs (terraces, balconies, a smaller
        # basement, an attic under its roof) is no conflict: the core says where it stands
        if residual > RESIDUAL_MAX_M and method not in PLACED_METHODS:
            cid = conflict("registration_residual", [r.id, reference.id],
                           f"{r.file} {r.id} ({(r.level or {}).get('id')}) registered onto {reference.id} "
                           f"({(reference.level or {}).get('id')}) with an RMS outline distance of {residual:.3f} m "
                           f"({matched} of {len(d)} outline points within {MATCH_M * 100:.0f} cm; outlines "
                           f"{_size(outlines[r.id])} vs {_size(ref_m)})",
                           "unresolved: each level is built as drawn")
            r.conflicts.append(cid)
    return outlines


def building_point(region, p) -> Optional[tuple]:
    """A point of the region's drawing (source units) in the registered building frame (metres); None without a transform."""
    tf = getattr(region, "transform_to_building", None)
    if not tf or p is None:
        return None
    return (tf[0] * p[0] + tf[1] * p[1] + tf[2], tf[3] * p[0] + tf[4] * p[1] + tf[5])


TURN_NOT_APPLIED = ("recorded only: the ingest refuses a rotated registration (pipeline._region_origin), so the level is moved by the "
                    "shift alone")


def anchor_rotation(pa0, pb0, pa1, pb1, q: dict) -> tuple:
    """``(degrees or None, note)``: the turn a second stacking anchor gives (round R2). The anchors are two places of the lower storey
    (``pa0``, ``pa1``) and the two places of the upper storey that are the same things (``pb0``, ``pb1``), all in building metres. None
    (with the reason) when the second anchor is under ``anchor_pair_min_m`` from the first, when the two distances differ by more
    than ``anchor_pair_length_tol`` (no rigid pair), or when the turn is over ``anchor_rotation_max_deg``. Pure; the verifier measures
    the drawn walls against the turn, the pipeline applies it only when that measure held."""
    va, vb = (pa1[0] - pa0[0], pa1[1] - pa0[1]), (pb1[0] - pb0[0], pb1[1] - pb0[1])
    la, lb = math.hypot(*va), math.hypot(*vb)
    if min(la, lb) < q["anchor_pair_min_m"]:
        return None, f"; a second anchor {min(la, lb):.2f} m from the first gives no rotation (under {q['anchor_pair_min_m']:.1f} m)"
    if abs(la - lb) > q["anchor_pair_length_tol"] * max(la, lb):
        return None, f"; the two anchors are {la:.2f} m and {lb:.2f} m apart on the two storeys: no rigid pair, no rotation"
    ang = math.degrees(math.atan2(va[1], va[0]) - math.atan2(vb[1], vb[0]))
    ang = (ang + 180.0) % 360.0 - 180.0
    if abs(ang) > q["anchor_rotation_max_deg"]:
        return None, f"; the two anchors turn the storey {ang:+.2f} degrees (over {q['anchor_rotation_max_deg']:.1f}): no rotation"
    return ang, ""


def anchor_flip(pa0, pb0, pa1, pb1, q: dict) -> tuple:
    """``(flip record or None, note)``: the reflection two stacking anchors can demand (round R5, cause 2). The anchors are two places of the
    lower storey (``pa0``, ``pa1``) and the two places of the upper storey that are the same things (``pb0``, ``pb1``), all in building metres. A
    rotation maps the one pair on the other when the second pair lies on the same side; a storey drawn as the MIRROR IMAGE of the one below
    lands its second pair on the wrong side after the shift (and the turn that would fix it is the 180 degrees of a mirror about an axis along the
    pair). The reflection that lays ``pb1 - pb0`` on ``pa1 - pa0`` is about the axis at ``phi = (angle(va) + angle(vb)) / 2``; it is a candidate
    when the two distances differ by at most ``stacking_flip_tol_m`` (the second pair lands within it) and the pair is at least
    ``anchor_pair_min_m`` long. ``{"axis_deg", "kind": "x" | "y" | None, "residual_m", "snapped_residual_m", "pivot", "shift"}`` (``snapped_residual_m``: how far the second anchor lies off its partner under the reflection about the drawing's own axis, the one the pin applies; None for another axis): ``kind`` ``x`` is a mirror in x
    (``x -> -x``: the axis is vertical), ``y`` one in y; any other axis is None (the pipeline mirrors a drawing about its own axes only). Pure; the
    verifier measures the drawn walls against it and the pipeline applies it only when that measure held."""
    va, vb = (pa1[0] - pa0[0], pa1[1] - pa0[1]), (pb1[0] - pb0[0], pb1[1] - pb0[1])
    la, lb = math.hypot(*va), math.hypot(*vb)
    if min(la, lb) < q["anchor_pair_min_m"]:
        return None, f"; a second anchor {min(la, lb):.2f} m from the first gives no reflection (under {q['anchor_pair_min_m']:.1f} m)"
    resid = abs(la - lb)
    if resid > q["stacking_flip_tol_m"]:
        return None, (f"; the two anchors are {la:.2f} m and {lb:.2f} m apart on the two storeys: the second pair lands {resid:.2f} m off a "
                      f"reflection (over {q['stacking_flip_tol_m']:.2f} m)")
    phi = math.degrees((math.atan2(va[1], va[0]) + math.atan2(vb[1], vb[0])) / 2.0) % 180.0
    kind = None
    for name, ref in (("y", 0.0), ("x", 90.0)):
        if min(abs(phi - ref), abs(phi - ref - 180.0), abs(phi - ref + 180.0)) <= q["stacking_flip_axis_tol_deg"]:
            kind = name
    snapped = None
    if kind:                                                  # round R9 (finding 3): the pin applies the SNAPPED axis (90 or 0 degrees), not the bisector
        r = reflection_matrix(90.0 if kind == "x" else 0.0) @ np.asarray(vb, dtype=float)
        snapped = round(float(math.hypot(r[0] - va[0], r[1] - va[1])), 4)
    return {"axis_deg": round(phi, 4), "kind": kind, "residual_m": round(resid, 4), "snapped_residual_m": snapped,
            "pivot": [round(float(pb0[0]), 4), round(float(pb0[1]), 4)],
            "shift": [round(float(pa0[0] - pb0[0]), 4), round(float(pa0[1] - pb0[1]), 4)]}, ""


def reflection_matrix(axis_deg: float):
    """The 2 x 2 matrix of the reflection about the axis at ``axis_deg`` through the origin."""
    t = math.radians(2.0 * float(axis_deg))
    return np.array([[math.cos(t), math.sin(t)], [math.sin(t), -math.cos(t)]])


class Pin(tuple):
    """How a stacking anchor moves a storey in building metres (review 1.2): the tuple ``(dx, dy)`` is the shift (as before), and a storey drawn as the
    MIRROR IMAGE of the one below also carries ``flip_axis_deg`` and ``pivot`` (the reflection about the axis through ``pivot``, then the shift): the full
    transform of ``pin_level`` is ``p -> reflect(p - pivot) + pivot + shift``. Anything a verdict holds in the unpinned frame (a drawn line, an outline,
    a place) is moved by ``pin_point``, never by the shift alone."""

    def __new__(cls, dx, dy, flip_axis_deg=None, pivot=None):
        o = super().__new__(cls, (float(dx), float(dy)))
        o.flip_axis_deg = None if flip_axis_deg is None else float(flip_axis_deg)
        o.pivot = None if pivot is None else (float(pivot[0]), float(pivot[1]))
        return o

    def __getnewargs__(self):
        return (self[0], self[1], self.flip_axis_deg, self.pivot)

    @staticmethod
    def to_record(pin) -> dict:
        """The pin as a record to log or store (JSON would dump a ``Pin`` as ``[dx, dy]`` and lose the reflection): ``{"shift_m"}`` and, for a mirrored
        storey, ``flip_axis_deg`` and ``pivot``. A plain ``(dx, dy)`` is a shift-only pin."""
        out: dict = {"shift_m": [round(float(pin[0]), 3), round(float(pin[1]), 3)]}
        if getattr(pin, "flip_axis_deg", None) is not None:
            out.update(flip_axis_deg=round(pin.flip_axis_deg, 4), pivot=[round(pin.pivot[0], 4), round(pin.pivot[1], 4)])
        return out

    @staticmethod
    def from_record(rec: dict):
        """The pin of a record of ``to_record`` (or of an outcome's ``changed``: ``shift_m``, ``flip_axis_deg``, ``pivot``)."""
        sh = rec.get("shift_m") or (0.0, 0.0)
        if rec.get("flip_axis_deg") is not None and rec.get("pivot"):
            return Pin(sh[0], sh[1], rec["flip_axis_deg"], rec["pivot"])
        return Pin(sh[0], sh[1])

    def __reduce__(self):
        return (Pin, self.__getnewargs__())


def pin_point(pin, p) -> list:
    """The image of the point ``p`` (building metres of the unpinned frame) under ``pin`` (a ``Pin`` or a plain ``(dx, dy)``)."""
    flip = getattr(pin, "flip_axis_deg", None)
    if flip is None:
        return [float(p[0]) + float(pin[0]), float(p[1]) + float(pin[1])]
    pv = np.asarray(pin.pivot, dtype=float)
    x = reflection_matrix(flip) @ (np.asarray(p[:2], dtype=float) - pv) + pv + np.asarray(pin[:2], dtype=float)
    return [float(x[0]), float(x[1])]


def pin_unpoint(pin, p) -> list:
    """The point that ``pin`` carries onto ``p`` (the inverse of ``pin_point``; a reflection is its own inverse)."""
    flip = getattr(pin, "flip_axis_deg", None)
    if flip is None:
        return [float(p[0]) - float(pin[0]), float(p[1]) - float(pin[1])]
    pv = np.asarray(pin.pivot, dtype=float)
    x = reflection_matrix(flip) @ (np.asarray(p[:2], dtype=float) - np.asarray(pin[:2], dtype=float) - pv) + pv
    return [float(x[0]), float(x[1])]


def pin_level(r, reference, outlines: dict, d_theta_deg: float, pivot, shift, agent: dict, flip_axis_deg: Optional[float] = None) -> dict:
    """Round R2 (9 Dec 2026, phase 2 of ``docs/roadmap_structure.md``): moves the registered region ``r`` as the reasoning reader's
    accepted stacking anchor says, through this module's own registration records: its drawing turned by ``d_theta_deg`` about
    ``pivot`` (building metres) and moved by ``shift`` (metres). ``transform_to_building``, ``registration`` (method
    ``agent_anchor``; ``rotation_deg``, ``shift_m``, the outline ``residual_m`` and ``matched`` measured again against the
    reference's outline; the placement before it in ``registration["agent"]["was"]``) and ``outlines`` change. Returns the record
    ``registration["agent"]``. Pure arithmetic over what the rule reader registered; the decision and its checks are the caller's."""
    tf = r.transform_to_building
    m = np.array([[tf[0], tf[1]], [tf[3], tf[4]]], dtype=float)
    t = np.array([tf[2], tf[5]], dtype=float)
    th = math.radians(d_theta_deg)
    rot = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    if flip_axis_deg is not None:                      # round R5 (cause 2): a storey drawn as the mirror image of the one below
        rot = reflection_matrix(flip_axis_deg)
    pv = np.asarray(pivot, dtype=float)
    m2 = rot @ m
    t2 = rot @ (t - pv) + pv + np.asarray(shift, dtype=float)
    reg = dict(r.registration or {})
    was = {k: reg.get(k) for k in ("method", "rotation_deg", "shift_m", "residual_m", "matched")}
    r.transform_to_building = [_r(m2[0, 0]), _r(m2[0, 1]), _r(t2[0]), _r(m2[1, 0]), _r(m2[1, 1]), _r(t2[1])]
    ref_t = np.array([reference.transform_to_building[2], reference.transform_to_building[5]], dtype=float)
    poly = outlines.get(r.id)
    if poly is not None:
        if flip_axis_deg is not None:
            poly = affinity.affine_transform(poly, [rot[0, 0], rot[0, 1], rot[1, 0], rot[1, 1],
                                                    float(pv[0] - rot[0, 0] * pv[0] - rot[0, 1] * pv[1]), float(pv[1] - rot[1, 0] * pv[0] - rot[1, 1] * pv[1])])
        else:
            poly = affinity.rotate(poly, d_theta_deg, origin=tuple(pv))
        poly = affinity.translate(poly, float(shift[0]), float(shift[1]))
        outlines[r.id] = poly
        ref_poly = outlines.get(reference.id)
        if ref_poly is not None:
            pts = _points(poly, 1.0)
            d = np.hypot(*(_nearest(LineString(ref_poly.exterior.coords), pts) - pts).T)
            reg["residual_m"], reg["matched"] = round(float(np.sqrt(np.mean(d ** 2))), 4), int((d <= MATCH_M).sum())
    reg.update({"method": AGENT_METHOD, "reference": reference.id,
                "rotation_deg": round((float(was["rotation_deg"] or 0.0) + d_theta_deg) % 360.0, 4),
                "shift_m": [_r(t2[0] - ref_t[0]), _r(t2[1] - ref_t[1])]})
    if flip_axis_deg is not None:
        reg["mirrored"] = True
        reg["flip_axis_deg"] = round(float(flip_axis_deg), 4)
        reg["inferred"] = "mirrored"
        # round R8 (cause 4): the flip kind of the pair of anchors (x: about the vertical axis) is measured in the BUILDING frame, against the
        # registration the storey had before the pin (``was``: a turn of 180 degrees puts the drawing upside down); the transform a page keeps is
        # relative to the DRAWING, so the two kinds differ by that turn (x mirror after a 180 degree turn is a reflection in y of the drawing)
        from wenart.ingest.generic import page_mirror as PMR

        reg["net_reflection"] = PMR.kind_of([float(m2[0, 0]), float(m2[0, 1]), 0.0, float(m2[1, 0]), float(m2[1, 1]), 0.0])      # the one rule of the page record
        reg["pre_pin_rotation_deg"] = was.get("rotation_deg")
    rec = dict(agent, decided_by="agent", was=was, shift_m=[_r(float(shift[0])), _r(float(shift[1]))],
               rotation_deg=round(float(d_theta_deg), 4))
    if flip_axis_deg is not None:
        rec["flip_axis_deg"] = round(float(flip_axis_deg), 4)
    reg["agent"] = rec
    reg["note"] = ("placed by the reasoning reader's stacking anchor " + ", ".join(str(a) for a in agent.get("anchors") or [])
                   + f": moved ({float(shift[0]):+.3f}, {float(shift[1]):+.3f}) m"
                   + (f", turned {d_theta_deg:+.3f} degrees" if abs(d_theta_deg) > 1e-9 else "")
                   + (f", MIRRORED about the axis at {float(flip_axis_deg):.1f} degrees (the storey is drawn as the mirror image of the one it stands on; inferred)"
                      if flip_axis_deg is not None else "")
                   + (f" (was {was['method']})" if was.get("method") else ""))
    r.registration = reg
    return rec


def anchor_measured(effect: dict, q: dict) -> Optional[bool]:
    """Review of 9 Dec 2026 (S1): whether the verifier measured the anchor on the drawn walls: ``effect["measured"]``, else the drawn
    wall counts of its two levels against ``anchor_walls_min``; None where the decision says nothing about it (a file of an earlier round)."""
    m = (effect or {}).get("measured")
    if isinstance(m, bool):
        return m
    counts = ((effect or {}).get("wall_overlap") or {}).get("drawn_walls") or {}
    n = [int(counts[lv]["drawn"]) for lv in (effect or {}).get("levels") or []
         if isinstance(counts.get(lv), dict) and counts[lv].get("drawn") is not None]
    return min(n) >= q["anchor_walls_min"] if len(n) == 2 else None


def anchor_state(shift, measured: Optional[bool], upper_is_reference: bool, q: dict, name: str = "the storey") -> tuple:
    """Pass 2 of the review of 9 Dec 2026 (B1): the ONE rule for "is this stacking anchor applied, and by how much", used by
    ``agent_reading.pin_registration`` (which moves the regions) and by ``verify.compose_pins`` (which tells the stair vetoes where the
    levels will stand): ``(state, why)`` with ``state`` ``recorded`` (an anchor the drawn walls did not measure: nothing moves),
    ``failed`` (the upper plan is the reference, which never moves, or the move is over ``anchor_shift_max_m``), ``confirmed`` (the move
    is within ``anchor_confirm_m``: nothing moves) or ``applied``. ``shift`` is the move the region gets in the frames as they stand
    when it is pinned (the anchor's own shift plus what the plan it rests on moved); None tests only what needs no shift."""
    import math

    if upper_is_reference:
        return "failed", f"{name} is the reference plan: it never moves (pin the other storey onto it)"
    if measured is False:
        return "recorded", (f"not measured: fewer than {q['anchor_walls_min']} drawn walls on a storey of the pair, so the overlap of the drawn "
                            f"walls says nothing about this shift; the anchor is recorded and {name} is not moved")
    if shift is None:
        return "applied", ""
    mag = math.hypot(shift[0], shift[1])
    if mag > q["anchor_shift_max_m"]:
        return "failed", f"the anchors lie {mag:.2f} m apart (over {q['anchor_shift_max_m']:.0f} m): no registration error"
    if mag <= q["anchor_confirm_m"]:
        return "confirmed", f"{name} stands on its anchor already ({mag:.3f} m)"
    return "applied", ""


def anchor_state_flipped(shift, measured: Optional[bool], upper_is_reference: bool, q: dict, name: str = "the storey", flipped: bool = False) -> tuple:
    """Review pass 3 of round R5: ``anchor_state`` plus the one exception both readers of a stacking anchor share
    (``agent_reading.pin_registration`` and ``verify.compose_pins``): a storey drawn as the mirror image of the one below that already
    stands on its anchor (``confirmed``) still has to be mirrored, so it is ``applied`` (the reflection is the move). A shift within
    ``anchor_confirm_m`` therefore never drops a reflection in one reader and keeps it in the other."""
    state, why = anchor_state(shift, measured, upper_is_reference, q, name)
    if state == "confirmed" and flipped:
        return "applied", ""
    return state, why


def follow_level(r, outlines: dict, shift, target_id: str, flip=None) -> None:
    """Review of 9 Dec 2026 (B3): moves region ``r``, which the rule reader laid on the stairs of plan ``target_id``
    (``stair_layer``), by the ``shift`` (metres) that plan was pinned by. The registration keeps its method and its
    outline residual (both plans moved together); ``registration["followed"]`` records it."""
    tf = list(r.transform_to_building)
    poly = outlines.get(r.id)
    if flip is not None:                       # round R5 (cause 2): the plan it follows was mirrored about ``(axis degrees, pivot)``: it is too
        fm, pv = reflection_matrix(flip[0]), np.asarray(flip[1], dtype=float)
        m2 = fm @ np.array([[tf[0], tf[1]], [tf[3], tf[4]]], dtype=float)
        t2 = fm @ (np.array([tf[2], tf[5]], dtype=float) - pv) + pv + np.asarray(shift, dtype=float)
        tf = [_r(m2[0, 0]), _r(m2[0, 1]), _r(t2[0]), _r(m2[1, 0]), _r(m2[1, 1]), _r(t2[1])]
        if poly is not None:
            outlines[r.id] = affinity.translate(affinity.affine_transform(
                poly, [fm[0, 0], fm[0, 1], fm[1, 0], fm[1, 1], float(pv[0] - fm[0, 0] * pv[0] - fm[0, 1] * pv[1]),
                       float(pv[1] - fm[1, 0] * pv[0] - fm[1, 1] * pv[1])]), float(shift[0]), float(shift[1]))
    else:
        tf[2], tf[5] = _r(tf[2] + float(shift[0])), _r(tf[5] + float(shift[1]))
        if poly is not None:
            outlines[r.id] = affinity.translate(poly, float(shift[0]), float(shift[1]))
    r.transform_to_building = tf
    reg = dict(r.registration or {})
    old = reg.get("shift_m") or [0.0, 0.0]
    reg["shift_m"] = [_r(old[0] + float(shift[0])), _r(old[1] + float(shift[1]))]
    reg["followed"] = {"target": target_id, "shift_m": [_r(float(shift[0])), _r(float(shift[1]))]}
    reg["note"] = (str(reg.get("note") or "") + f"; moved ({float(shift[0]):+.3f}, {float(shift[1]):+.3f}) m with {target_id}, "
                   "which the reasoning reader's anchor pinned").lstrip("; ")
    r.registration = reg


def fit_ring(moving: Polygon, reference: Polygon, rotations=(0.0, 90.0, 180.0, 270.0)) -> dict:
    """The rotation (``rotations``, degrees) and shift that put the ring of ``moving`` on the ring of ``reference``
    (both metres; pure): the same trimmed ICP as ``register`` (the 80 % nearest points: a part of one ring the other
    does not draw, a balcony a roof plan covers, does not pull it), started from the boxes' centres and corners; the
    lowest trimmed RMS wins (0 degrees on ties). ``{"rotation_deg", "shift": [dx, dy], "rms_m", "within_m":
    {0.05: share, 0.10: share}}``: ``p_ref = R(rotation) p + shift``."""
    ring = LineString(reference.exterior.coords)
    rb = reference.bounds
    pts0 = _points(moving, 1.0)
    best = None
    for theta in rotations:
        pts = pts0 @ _rot(theta).T
        mb = (pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())
        inits = [((rb[0] + rb[2]) / 2 - (mb[0] + mb[2]) / 2, (rb[1] + rb[3]) / 2 - (mb[1] + mb[3]) / 2),
                 (rb[0] - mb[0], rb[1] - mb[1]), (rb[2] - mb[2], rb[1] - mb[1]),
                 (rb[0] - mb[0], rb[3] - mb[3]), (rb[2] - mb[2], rb[3] - mb[3])]
        for init in inits:
            t, rms = icp(pts, ring, np.array(init, dtype=float))
            key = (round(rms, 4), theta != 0.0)
            if best is None or key < best[0]:
                best = (key, theta, t, rms)
    _, theta, t, rms = best
    pts = pts0 @ _rot(theta).T + t
    d = np.hypot(*(_nearest(ring, pts) - pts).T)
    return {"rotation_deg": float(theta), "shift": [_r(t[0]), _r(t[1])], "rms_m": round(float(rms), 4),
            "within_m": {0.05: round(float((d <= 0.05).mean()), 4), 0.10: round(float((d <= 0.10).mean()), 4)}}


def _size(poly) -> str:
    b = poly.bounds
    return f"{b[2] - b[0]:.2f} x {b[3] - b[1]:.2f} m"


def _r(v: float) -> float:
    return round(float(v), 6) + 0.0


def stairs_check(plans: list, conflict: Callable, warnings: list) -> None:
    """``stairs_aligned`` of each plan with the plan of the level below in the same variant (base levels with base
    levels, an alternative with the base levels next to it); the lowest level is checked against the level above."""
    def boxes(r) -> list:
        tf = r.transform_to_building
        if tf is None:
            return []
        out = []
        for b in SC.stairs_of(r):
            pts = [(tf[0] * x + tf[1] * y + tf[2], tf[3] * x + tf[4] * y + tf[5]) for x, y in
                   ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3]))]
            out.append(Polygon(pts))
        return out

    by_order: dict[int, list] = {}
    for r in plans:
        if r.level is not None and r.registration is not None:
            by_order.setdefault(r.level["order"], []).append(r)
    for order, regions in by_order.items():
        below = [b for b in by_order.get(order - 1, []) if b.variant in ("base", None)]
        if not below and order - 1 not in by_order:
            below = [b for b in by_order.get(order + 1, []) if b.variant in ("base", None)]
        if not below:
            continue
        for r in regions:
            mine = boxes(r)
            theirs = [s for b in below for s in boxes(b)]
            if not mine and not theirs:
                continue
            if not mine or not theirs:
                r.registration["stairs_aligned"] = False
                warnings.append(f"registration: {r.id} ({r.level['id']}): stairs drawn on "
                                f"{'the level next to it only' if theirs else 'this level only'}")
                continue
            ok = any(a.intersects(b) for a in mine for b in theirs)
            r.registration["stairs_aligned"] = ok
            if not ok:
                cid = conflict("stair_alignment", [r.id] + [b.id for b in below],
                               f"{r.id} ({r.level['id']}): its stairs do not overlap the stairs of the level "
                               f"next to it",
                               "unresolved: each level is built as drawn")
                r.conflicts.append(cid)


SITE_SIZE_TOL = (0.05, 0.30)          # a site plan's building outline: within 5 % or 0.30 m of the reference's size
SITE_RESIDUAL_MAX_M = 0.30            # site plans are drawn coarser (1/200, 1/500)


CHORD_SHARE = 0.8                     # wall_extent: the chord length most cross-sections reach
CHORD_SAMPLES = 41


FRAME_COVER_SHARE = 0.9          # 27 Nov 2026: a closed rectangle this much of the region's box on both axes is a frame


def frame_stack_ids(region) -> set:
    """27 Nov 2026 (audit fix round 4, R06: a plan drawn in a frame of three nested rectangles 10-15 cm apart gave the
    'building outline' 25.39 x 28.90 m, the frame): the closed rectangles that cover at least ``FRAME_COVER_SHARE`` of
    the region's geometry box on both axes (a sheet frame and its inner lines), never part of the building (pure)."""
    geom = region.geometry_box
    w, h = max(geom[2] - geom[0], 1e-9), max(geom[3] - geom[1], 1e-9)
    return {e.id for e in region.ents if e.rect is not None
            and (e.rect[2] - e.rect[0]) >= FRAME_COVER_SHARE * w and (e.rect[3] - e.rect[1]) >= FRAME_COVER_SHARE * h}


def building_outline_m(region) -> Optional[Polygon]:
    """27 Nov 2026 (audit fix round 4, R06): the plan's building outline (its long strokes without the axis lines, the
    cut line, an enclosing roof outline and a drawn sheet frame, ``frame_stack_ids``) in building metres (through the
    region's transform; metres from the source origin without one), or None."""
    mpu = region.metres_per_unit
    if not mpu:
        return None
    excl = set(enclosing_outlines(region, mpu)) | cut_line_entities(region) | frame_stack_ids(region)
    poly = outline(region, mpu, excl)
    if poly is None:
        return None
    tf = region.transform_to_building or [mpu, 0.0, 0.0, 0.0, mpu, 0.0]
    return affinity.affine_transform(poly, [tf[0], tf[1], tf[3], tf[4], tf[2], tf[5]])


def building_extent(region) -> Optional[list]:
    """27 Nov 2026 (audit fix round 4, R06): ``[(width, height), wall_extent]`` in metres of the plan's building outline
    (``building_outline_m``), the reference extent of the section's cut-axis check; None without one."""
    poly_m = building_outline_m(region)
    if poly_m is None:
        return None
    b = poly_m.bounds
    return [(b[2] - b[0], b[3] - b[1]), wall_extent(poly_m)]


def wall_extent(outline_m: Polygon) -> tuple[float, float]:
    """(x, y) extent of the outline that most of it reaches: per axis, the 80th-percentile chord length over 41
    cross-sections. A protrusion along less than 20 % of the other side (entrance steps, a stair, a terrace edge
    line) does not count, unlike in the box of the outline."""
    b = outline_m.bounds
    out = []
    for axis in ("x", "y"):
        lo, hi = (b[1], b[3]) if axis == "x" else (b[0], b[2])
        chords = []
        for k in range(CHORD_SAMPLES):
            c = lo + (hi - lo) * (k + 0.5) / CHORD_SAMPLES
            ray = LineString([(b[0] - 1.0, c), (b[2] + 1.0, c)] if axis == "x" else [(c, b[1] - 1.0), (c, b[3] + 1.0)])
            chords.append(ray.intersection(outline_m).length)
        chords.sort()
        out.append(chords[min(len(chords) - 1, int(CHORD_SHARE * len(chords)))])
    return out[0], out[1]


def register_site(region, reference, reference_outline: Polygon, warnings: list) -> bool:
    """Registers a site plan onto the reference plan through the building's outline drawn on it (``site_outline``):
    a closed polyline of the reference outline's size (either way round), fitted at 0/90/180/270 degrees by the
    same trimmed ICP. Sets ``transform_to_building`` and ``registration`` (``outline_entities`` names the outline);
    False (listed) when no such outline fits within 0.30 m. A symmetric outline cannot tell an angle from the one
    180 degrees away: the lower angle is kept and listed."""
    mpu = region.metres_per_unit
    ref_tf = reference.transform_to_building
    if not mpu or ref_tf is None:
        return False
    rb = reference_outline.bounds
    rw, rh = rb[2] - rb[0], rb[3] - rb[1]
    ring = LineString(reference_outline.exterior.coords)

    def fits(a: float, b: float) -> bool:
        return abs(a - b) <= max(SITE_SIZE_TOL[0] * b, SITE_SIZE_TOL[1])

    tried = []
    for e in region.ents:
        if len(e.strokes) != 1 or not e.strokes[0].closed or len(e.strokes[0].pts) < 4:
            continue
        poly = Polygon(e.strokes[0].pts)
        if not poly.is_valid or poly.area <= 0:
            continue
        b = poly.bounds
        w, h = (b[2] - b[0]) * mpu, (b[3] - b[1]) * mpu
        if not ((fits(w, rw) and fits(h, rh)) or (fits(w, rh) and fits(h, rw))):
            continue
        pts0 = _points(poly, mpu)
        for theta in (0.0, 90.0, 180.0, 270.0):
            pts = pts0 @ _rot(theta).T
            mb = (pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())
            init = np.array([(rb[0] + rb[2]) / 2 - (mb[0] + mb[2]) / 2, (rb[1] + rb[3]) / 2 - (mb[1] + mb[3]) / 2])
            t, rms = icp(pts, ring, init)
            tried.append(((round(rms, 4), theta), theta, t, e, pts0))
    best = min(tried, key=lambda x: x[0]) if tried else None
    if best is None or best[0][0] > SITE_RESIDUAL_MAX_M:
        found = "" if best is None else f" (best fit {best[0][0]:.2f} m)"
        warnings.append(f"site plan {region.id}: no closed outline of the building's size ({rw:.2f} x {rh:.2f} m) "
                        f"fits{found}: not registered")
        region.registration = {"reference": reference.id, "method": "none", "rotation_deg": 0.0,
                               "shift_m": [0.0, 0.0], "residual_m": None, "matched": 0, "stairs_aligned": None,
                               "note": "no building outline of the reference's size"}
        return False
    _, theta, t, e, pts0 = best
    pts = pts0 @ _rot(theta).T + t
    d = np.hypot(*(_nearest(ring, pts) - pts).T)
    residual = float(np.sqrt(np.mean(d ** 2)))
    a = mpu * math.cos(math.radians(theta))
    b = mpu * math.sin(math.radians(theta))
    region.transform_to_building = [_r(a), _r(-b), _r(t[0]), _r(b), _r(a), _r(t[1])]
    region.registration = {"reference": reference.id, "method": "site_outline", "rotation_deg": theta,
                           "shift_m": [_r(t[0] - ref_tf[2]), _r(t[1] - ref_tf[5])], "residual_m": round(residual, 4),
                           "matched": int((d <= MATCH_M).sum()), "stairs_aligned": None,
                           "note": f"the building outline {e.id} on the site plan", "outline_entities": [e.id]}
    twin = [x for x in tried if x[3] is e and x[1] == (theta + 180.0) % 360.0 and x[0][0] - best[0][0] <= 0.01]
    if twin:
        warnings.append(f"site plan {region.id}: its building outline {e.id} fits at {theta:.0f} and "
                        f"{(theta + 180.0) % 360.0:.0f} deg alike (symmetric): {theta:.0f} deg kept")
    return True
