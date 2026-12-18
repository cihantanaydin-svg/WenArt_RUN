"""Heights from a vector section (docs/milestone10.md §3.1 item 7).

What: ``read_section(region, mpu) -> SectionGeometry`` finds what a section draws (slab bands, outer wall faces,
roof lines, ground lines, level marks); ``heights(sections, levels, reference_extent, brief, file_of) -> (dict,
conflicts, warnings)`` turns it into the ``heights`` block of ``sheets.json``: floor levels, ceiling heights, floor
to floor, slabs, the ground per side and the roof (eaves, ridge, pitches, overhang, thickness, knee wall, profile).

Why: plans give no heights. real02's only height source is one section; every value it gives carries the slab line
or mark it was measured from; values no drawing gives are ``assumed`` (the brief's ``ceiling_height`` and
``slab_thickness``) and listed.

How (source units, y up; metres = units x metres per unit):
- straight pieces of the region's strokes are horizontal (within 0.5 deg), vertical or sloped (5-85 deg);
- outer wall faces: the outermost vertical lines at least 2 m long; the building width is their distance;
- slab bands: horizontal lines that cover >= 50 % of the building width, taken bottom-up in pairs 0.05-0.6 m apart
  (one band = one slab: its top is the floor above, its bottom the ceiling below);
- roof: the upper envelope of the sloped lines (>= 0.5 m long) above the top band, simplified to its corners (the
  profile); pitches = the slopes of its sides from the eaves up; eaves = its lowest end, ridge = its highest point,
  overhang = from the outer wall face to the eaves end; roof thickness = the distance to the parallel line under the
  first slope; the knee wall = the roof underside above the top floor at the inner face of the outer wall;
- ground lines: horizontal lines outside the wall faces that reach within 1 m of them (the upper one per side is
  the terrain, others are listed);
- level marks: ``units_check.mark_texts`` / ``mark_point`` (the triangle apex under ``43.00``). The mark at the
  ground floor's slab top is the datum (building z = 0); a mark whose value and the height of the point it marks
  differ by more than 5 cm is a ``level_mark_mismatch`` (geometry wins).
- Bands map to the plan levels bottom-up (n bands = n levels; n + 1 = a flat roof slab on top). The section width
  must match the reference plan's extent along one axis within 1 % or 5 cm: that axis is the cut direction.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from wenart.sheets import units_check as UC

H_TOL_DEG = 0.5
SLOPE_DEG = (5.0, 85.0)
WALL_MIN_M = 2.0
BAND_COVER = 0.5
BAND_M = (0.05, 0.6)
ROOF_MIN_M = 0.5
GROUND_REACH_M = 1.0
GROUND_MIN_M = 1.0                     # a ground line is at least 1 m long (not a slab or eaves end)
STOREY_MIN_M = 2.0                     # 4 Nov 2026: storey marks rise at least this much a storey
GROUND_OVERHANG_M = 3.0                # 4 Nov 2026 (real10): a ground line runs on under upper floors this far out ...
GROUND_TOUCH_M = 0.05                  # ... to a wall face it ends on (within this)
GROUND_MARK_TOL_M = 0.20               # a level mark up to this far above a ground line stands on it (real10: its point
                                       # 0.144 m above the line, as every mark of that section)
MARK_TOL_M = 0.05
ROOF_MARK_SNAP_M = 0.15          # 27 Nov 2026 (round 5b, R07 d): a printed mark this close snaps the eaves or ridge
BAND_MATCH_M = 0.10                    # 24 Nov 2026: a slab band's top this close to a storey's floor mark is its slab
SLAB_MIN_M = 0.12                      # ... and a band thinner than this is a finish's lines, no slab's thickness
BAND_REFINE_M = 0.25                   # ... the bands' frame set on the band tops nearest the floor marks within this
SECTION_WIDTH_TOL = (0.01, 0.05)       # 1 % or 5 cm
PROFILE_TOL_M = 0.01
ROOF_THICKNESS_M = (0.05, 0.6)
FLOOR_TO_FLOOR_M = 3.00                # no section: floor to floor (assumed, docs/milestone10.md §1.6b row 6)


@dataclass
class Line:
    a: tuple[float, float]
    b: tuple[float, float]
    id: str
    key: str = ""             # unique per straight piece: the edges of one closed polyline share the entity id

    @property
    def length(self) -> float:
        return math.dist(self.a, self.b)

    @property
    def angle(self) -> float:
        return math.degrees(math.atan2(self.b[1] - self.a[1], self.b[0] - self.a[0])) % 180.0


@dataclass
class SectionGeometry:
    region: object
    mpu: Optional[float]
    walls: Optional[tuple[float, float]] = None          # x of the outer wall faces (left, right)
    wall_ids: tuple = (None, None)
    wall_inner: Optional[tuple[float, float]] = None     # x of the inner faces of the outer walls
    bands: list = field(default_factory=list)            # [(y_bottom, y_top, id_bottom, id_top)]
    profile: list = field(default_factory=list)          # [(x, y)] outer roof line, left to right
    profile_ids: list = field(default_factory=list)
    underside: list = field(default_factory=list)        # [Line] sloped lines under the outer roof line
    roof_lines: int = 0
    ground: list = field(default_factory=list)           # [(side, y, id)]
    marks: list = field(default_factory=list)            # [(Txt, value, (x, y), how)]
    frame_lines: int = 0                                 # lines of a drawing frame round it, left out (24 Nov 2026)

    @property
    def width(self) -> Optional[float]:
        return None if self.walls is None else self.walls[1] - self.walls[0]

    def features(self) -> dict:
        return {"slab_bands": len(self.bands), "roof_lines": self.roof_lines, "level_marks": len(self.marks),
                "ground_lines": len(self.ground), "outer_walls": self.walls is not None}


def _lines(region) -> list[Line]:
    out = []
    for k, (a, b, st) in enumerate(UC.segments(region.strokes())):
        out.append(Line(tuple(a), tuple(b), st.id, f"{st.id}#{k}"))
    return out


def _metres(units: float, mpu: Optional[float], fallback_rel: float, ref: float) -> float:
    """``units`` of a length given in metres, or a share of ``ref`` when the unit is unknown."""
    return units / mpu if mpu else fallback_rel * ref


# 24 Nov 2026 (real17's section r8 sits in a drawing frame of three nested rectangles: its sides were read as the
# outer walls (the building 21.5 m wide, the frame's width) and its double lines as slab bands, the bottom one mapped to
# the basement and every storey one band low): a frame line lies within this share of the region box's side from the
# box edge and spans at least this share of it; the frame is left out when such lines close all four sides
FRAME_EDGE_SHARE = 0.02
FRAME_SPAN_SHARE = 0.9
FRAME_TOUCH_SHARE = 0.05


def frame_keys(lines: list, box) -> set:
    """The keys of ``lines`` that draw a frame around the region (the constants above; pure): empty unless frame
    lines stand on all four sides of ``box``."""
    w, h = max(box[2] - box[0], 1e-9), max(box[3] - box[1], 1e-9)
    sides: dict[str, set] = {"left": set(), "right": set(), "bottom": set(), "top": set()}
    for ln in lines:
        a = ln.angle
        if abs(a - 90.0) <= H_TOL_DEG and ln.length >= FRAME_SPAN_SHARE * h:
            x = (ln.a[0] + ln.b[0]) / 2.0
            if x - box[0] <= FRAME_EDGE_SHARE * w:
                sides["left"].add(ln.key)
            elif box[2] - x <= FRAME_EDGE_SHARE * w:
                sides["right"].add(ln.key)
        elif min(a, 180.0 - a) <= H_TOL_DEG and ln.length >= FRAME_SPAN_SHARE * w:
            y = (ln.a[1] + ln.b[1]) / 2.0
            if y - box[1] <= FRAME_EDGE_SHARE * h:
                sides["bottom"].add(ln.key)
            elif box[3] - y <= FRAME_EDGE_SHARE * h:
                sides["top"].add(ln.key)
    if not all(sides.values()):
        return set()
    keys = set().union(*sides.values())
    # review of f706c8a1: a tightly cropped section with no frame has its outer faces, raft or parapet at the box's
    # edges, and the section's own lines run into them; a frame stands free: at most FRAME_TOUCH_SHARE of the other
    # lines end within the edge band of a frame line
    frame = [ln for ln in lines if ln.key in keys]
    others = [ln for ln in lines if ln.key not in keys]
    if others:
        band = FRAME_EDGE_SHARE * min(w, h)
        touching = 0
        for ln in others:
            if any(min(_dist_to(ln.a, f), _dist_to(ln.b, f)) <= band for f in frame):
                touching += 1
        if touching > FRAME_TOUCH_SHARE * len(others):
            return set()
    return keys


FRAME_HOLD_SHARE = 0.5             # 27 Nov 2026: a drawn frame holds at least this share of the region's entity centres


def drawn_frame_box(region) -> Optional[tuple]:
    """The box of the largest closed axis-aligned rectangle of ``region`` that holds at least ``FRAME_HOLD_SHARE`` of
    its other entities' centres (a sheet frame drawn round the drawing), else None (pure)."""
    ents = getattr(region, "ents", None) or []
    rects = [e for e in ents if getattr(e, "rect", None) is not None]
    if not rects or len(ents) < 4:
        return None
    for e in sorted(rects, key=lambda e: -((e.rect[2] - e.rect[0]) * (e.rect[3] - e.rect[1]))):
        r = e.rect
        inside = sum(1 for o in ents if o is not e and r[0] <= o.centre[0] <= r[2] and r[1] <= o.centre[1] <= r[3])
        if inside >= FRAME_HOLD_SHARE * (len(ents) - 1):
            return r
        break                                   # only the largest rectangle can be the frame
    return None


def _dist_to(p, ln) -> float:
    """Distance from point ``p`` to the segment of ``ln`` (pure)."""
    (ax, ay), (bx, by) = ln.a, ln.b
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def read_section(region, mpu: Optional[float]) -> SectionGeometry:
    g = SectionGeometry(region=region, mpu=mpu)
    lines = _lines(region)
    if not lines:
        return g
    box = region.geometry_box
    framed = frame_keys(lines, box)
    fbox = drawn_frame_box(region)
    if not framed and fbox is not None:
        # 27 Nov 2026 (audit fix round 4, R06: a section's level lines ran 30 m past its sheet frame, so the frame's
        # sides stood far inside the region's box and were read as the outer walls, 39.9 m apart): the frame drawn as
        # one closed rectangle round most of the region is found by its own box
        framed = frame_keys(lines, fbox)
    if framed:
        lines = [ln for ln in lines if ln.key not in framed]
        g.frame_lines = len(framed)
    height = max(box[3] - box[1], 1e-9)
    horiz, vert, slope = [], [], []
    for ln in lines:
        a = ln.angle
        if min(a, 180.0 - a) <= H_TOL_DEG:
            horiz.append(ln)
        elif abs(a - 90.0) <= H_TOL_DEG:
            vert.append(ln)
        elif SLOPE_DEG[0] <= min(a, 180.0 - a) <= SLOPE_DEG[1]:
            slope.append(ln)
    wall_min = _metres(WALL_MIN_M, mpu, 0.25, height)
    walls = [ln for ln in vert if ln.length >= wall_min]
    if len(walls) < 2:
        return g
    left = min(walls, key=lambda ln: ln.a[0])
    right = max(walls, key=lambda ln: ln.a[0])
    x0, x1 = left.a[0], right.a[0]
    if x1 - x0 <= 0:
        return g
    g.walls = (x0, x1)
    g.wall_ids = (left.id, right.id)
    inner_l = [ln.a[0] for ln in walls if x0 < ln.a[0] <= x0 + _metres(0.6, mpu, 0.05, x1 - x0)]
    inner_r = [ln.a[0] for ln in walls if x1 - _metres(0.6, mpu, 0.05, x1 - x0) <= ln.a[0] < x1]
    g.wall_inner = (min(inner_l) if inner_l else x0, max(inner_r) if inner_r else x1)
    width = x1 - x0

    # Slab bands.
    rows: dict[float, list[Line]] = {}
    for ln in horiz:
        rows.setdefault(round((ln.a[1] + ln.b[1]) / 2.0, 6), []).append(ln)
    covering = []
    for y, lns in rows.items():
        spans = sorted((max(min(ln.a[0], ln.b[0]), x0), min(max(ln.a[0], ln.b[0]), x1)) for ln in lns)
        covered, cur = 0.0, None
        for s0, s1 in spans:
            if s1 <= s0:
                continue
            if cur is None or s0 > cur[1]:
                if cur is not None:
                    covered += cur[1] - cur[0]
                cur = [s0, s1]
            else:
                cur[1] = max(cur[1], s1)
        if cur is not None:
            covered += cur[1] - cur[0]
        if covered >= BAND_COVER * width:
            covering.append((y, max(lns, key=lambda ln: ln.length).id))
    covering.sort()
    lo, hi = (_metres(BAND_M[0], mpu, 0.0, height), _metres(BAND_M[1], mpu, 0.05, height))
    i = 0
    while i < len(covering) - 1:
        (ya, ida), (yb, idb) = covering[i], covering[i + 1]
        if lo <= yb - ya <= hi:
            g.bands.append((ya, yb, ida, idb))
            i += 2
        else:
            i += 1

    # Level marks (Milestone 12: every form of wenart.levels.marks; the record keeps relative / absolute apart).
    segs = UC.segments(region.strokes())
    for t, rec in UC.mark_records(region.texts):
        mp = UC.mark_point(t, segs)
        if mp is not None:
            g.marks.append((t, rec["value"], (mp[0], mp[1]), mp[2], rec))

    # Roof: the upper envelope of the long sloped lines above the top band.
    # 27 Nov 2026 (audit fix round 4b, defect 6: real13's section, its frame left out, had no slab bands, and every
    # sloped line of the region, stair flights, a lift's arched top and a terrace plan, became a 24-point 'gambrel'
    # profile of a flat roof): with no slab band a roof line stands above the highest storey mark the section prints
    # (``top_storey_mark_y``: a value printed in two columns, both sides of the cut); with none, every sloped line
    # counts, as before. Outer walls with nothing read over them give a flat roof (``exterior.roof_from_section``)
    top = g.bands[-1][1] if g.bands else top_storey_mark_y(g.marks)
    if top is None:
        top = box[1]
    roof_min = _metres(ROOF_MIN_M, mpu, 0.05, width)
    roof = [ln for ln in slope if ln.length >= roof_min and min(ln.a[1], ln.b[1]) >= top - 1e-6]
    g.roof_lines = len(roof)
    if roof:
        g.profile, g.profile_ids, outer = _envelope(roof, _metres(PROFILE_TOL_M, mpu, 0.001, width))
        g.underside = [ln for ln in roof if ln.key not in outer]

    # Ground lines: horizontal lines outside the walls that reach within 1 m of them; a level mark's own line (a line
    # that starts at the mark's apex and runs to the wall) is no ground line; a mark standing on a ground line is.
    # The line across the top of a mark's triangle, between the apex and the text (real06: 0.24 m above every apex,
    # under the text), is the mark's own too.
    reach = _metres(GROUND_REACH_M, mpu, 0.1, width)
    min_ground = _metres(GROUND_MIN_M, mpu, 0.1, width)
    on_tol = _metres(0.01, mpu, 0.001, width)
    apexes = [m[2] for m in g.marks]
    symbols = [(m[2][0], m[2][1], m[0].point[1] + m[0].height) for m in g.marks]
    overhang = _metres(GROUND_OVERHANG_M, mpu, 0.15, width)
    touch = _metres(GROUND_TOUCH_M, mpu, 0.005, width)

    def _on_face(x: float, y: float) -> bool:
        return any(abs(w.a[0] - x) <= touch and min(w.a[1], w.b[1]) - touch <= y <= max(w.a[1], w.b[1]) + touch
                   for w in walls)
    for ln in horiz:
        lx0, lx1 = sorted((ln.a[0], ln.b[0]))
        if lx1 - lx0 < min_ground:
            continue
        if any(min(abs(px - lx0), abs(px - lx1)) <= on_tol and abs(py - ln.a[1]) <= on_tol for px, py in apexes):
            continue
        if any(py + on_tol < ln.a[1] <= top_y and lx0 - on_tol <= px <= lx1 + on_tol for px, py, top_y in symbols):
            continue
        if lx1 <= x0 + 1e-6 and x0 - lx1 <= reach:
            g.ground.append(("left", ln.a[1], ln.id))
        elif lx0 >= x1 - 1e-6 and lx0 - x1 <= reach:
            g.ground.append(("right", ln.a[1], ln.id))
        # 4 Nov 2026 (real10, user: "is there a reason for the elevations in real10?": section A-A draws the ground at
        # the 1st basement's floor, the floors above standing 1.6 and 2.3 m out past the basement walls; the line ran
        # under them to the basement wall, no ground was read and the ground was assumed 0.15 m under the ground floor):
        # a line from outside the outermost face that ends on a wall face under the floors above is the ground too.
        elif lx0 < x0 - 1e-6 and x0 < lx1 <= x0 + overhang and _on_face(lx1, ln.a[1]):
            g.ground.append(("left", ln.a[1], ln.id))
        elif lx1 > x1 + 1e-6 and x1 - overhang <= lx0 < x1 and _on_face(lx0, ln.a[1]):
            g.ground.append(("right", ln.a[1], ln.id))
    return g


STOREY_MARK_COLUMNS = 2               # 27 Nov 2026 (round 4b): a storey mark is printed in this many columns or more


def top_storey_mark_y(marks: list) -> Optional[float]:
    """27 Nov 2026 (audit fix round 4b, defect 6): the drawing y of the highest level mark a section prints in at least
    ``STOREY_MARK_COLUMNS`` columns (its x positions more than three text heights apart: the storey marks on both sides
    of the cut, not a ridge or chimney mark printed once), or None (pure)."""
    by: dict = {}
    for t, value, (x, y), *_rest in marks:
        by.setdefault(round(float(value), 2), []).append((x, y, max(float(getattr(t, "height", 0.0) or 0.0), 1e-9)))
    best = None
    for v, pts in by.items():
        cols: list = []
        for x, _y, h in sorted(pts):
            if not cols or x - cols[-1] > 3.0 * h:
                cols.append(x)
        if len(cols) >= STOREY_MARK_COLUMNS and (best is None or v > best[0]):
            best = (v, max(y for _x, y, _h in pts))
    return best[1] if best else None


def _envelope(lines: list[Line], tol: float) -> tuple[list[tuple[float, float]], list[str], set]:
    """Upper envelope of sloped lines, as corner points left to right, the entity ids of the lines it runs on and
    their keys (the edges of one closed roof polyline are told apart by their keys)."""
    xs = sorted({ln.a[0] for ln in lines} | {ln.b[0] for ln in lines})
    x_min, x_max = xs[0], xs[-1]
    n = 2000
    samples = []
    for k in range(n + 1):
        x = x_min + (x_max - x_min) * k / n
        best = None
        for ln in lines:
            (ax, ay), (bx, by) = sorted((ln.a, ln.b))
            if ax - 1e-9 <= x <= bx + 1e-9 and bx > ax:
                y = ay + (by - ay) * (x - ax) / (bx - ax)
                if best is None or y > best[0]:
                    best = (y, ln.key or ln.id)
        if best is not None:
            samples.append((x, best[0], best[1]))
    if not samples:
        return [], [], set()
    # Corners: where the supporting line changes; the corner is the intersection of the two lines.
    by_id = {(ln.key or ln.id): ln for ln in lines}
    pts = [(samples[0][0], samples[0][1])]
    ids = [samples[0][2]]
    step = (x_max - x_min) / n
    for (xa, ya, ia), (xb, yb, ib) in zip(samples, samples[1:]):
        if ib != ia:
            p = _intersect(by_id[ia], by_id[ib])
            if p is None or not (xa - step <= p[0] <= xb + step):
                p = (xb, yb)              # nearly parallel lines meet far away (real06): the sample is the corner
            if math.dist(p, pts[-1]) > tol:
                pts.append(p)
            ids.append(ib)
    pts.append((samples[-1][0], samples[-1][1]))
    out = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, out[-1]) > tol:
            out.append(p)
    keys = list(dict.fromkeys(ids))
    return out, list(dict.fromkeys(by_id[k].id for k in keys)), set(keys)


def _intersect(l1: Line, l2: Line) -> Optional[tuple[float, float]]:
    (x1, y1), (x2, y2) = l1.a, l1.b
    (x3, y3), (x4, y4) = l2.a, l2.b
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(den) < 1e-12:
        return None
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
    return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))


def _y_on(ln: Line, x: float) -> Optional[float]:
    (ax, ay), (bx, by) = sorted((ln.a, ln.b))
    if bx - ax <= 0 or not (ax - 1e-9 <= x <= bx + 1e-9):
        return None
    return ay + (by - ay) * (x - ax) / (bx - ax)


# --------------------------------------------------------------------------
# Heights
# --------------------------------------------------------------------------

def _ev(file_rel: str, entity: Optional[str], rule: str, region_id: str, text: Optional[str] = None,
        confidence: float = 1.0, method: str = "vector") -> dict:
    ev = {"file": file_rel, "page": 1, "layer": None, "entity": entity, "method": method, "confidence": confidence,
          "rule": rule, "region_id": region_id}
    if text is not None:
        ev["text"] = text
    return ev


def _value(v: Optional[float], method: str, evidence: list, confidence: float = 1.0, note: Optional[str] = None,
           nd: int = 3) -> dict:
    out = {"value": None if v is None else round(float(v), nd) + 0.0, "method": method,
           "confidence": confidence if method != "assumed" else 0.0, "evidence": evidence}
    if note is not None:
        out["note"] = note
    return out


def assumed(v: Optional[float], note: str) -> dict:
    return _value(v, "assumed", [], 0.0, note)


CUT_SKEW_DEG = 1.0               # 28 Nov 2026 (round 5b4): a cut line this far off its axis keeps its ends (``cut_line``)


def heights(section: Optional[SectionGeometry], levels: list[dict], reference_extent: Optional[tuple[float, float]],
            brief_values: dict, file_rel: Optional[str], conflict,
            cut: Optional[dict] = None) -> tuple[dict, list[str]]:
    """The ``heights`` block. ``levels``: the base plan levels bottom-up ``[{id, order, kind}]``;
    ``reference_extent``: (width, height) in metres of the reference plan's outline (cut-axis check); ``conflict``:
    a callable ``(kind, regions, description, resolution) -> id`` that lists a conflict."""
    warnings: list[str] = []
    ceiling_default = float(brief_values.get("ceiling_height", 2.70))
    slab_default = float(brief_values.get("slab_thickness", 0.20))
    out = {"section_regions": [], "cut_axis": None, "cut_at": None, "flipped": None, "datum": None, "levels": [],
           "slabs": [], "ground": [],
           "roof": {"eaves_z": None, "ridge_z": None, "pitches_deg": [], "knee_wall": None, "overhang": None,
                    "thickness": None, "profile": []}}
    usable = section is not None and section.mpu and section.bands and section.walls is not None and levels
    if not usable:
        why = ("no section drawing" if section is None else
               "the section has no unit" if not section.mpu else
               "no slab bands found in the section" if not section.bands else
               "no outer walls found in the section" if section.walls is None else
               "no plan level known to map the slab bands to")
        _assumed_levels(out, levels, ceiling_default, slab_default, why)
        warnings.append(f"heights assumed ({why}): ceiling {ceiling_default:.2f} m, slab {slab_default:.2f} m, "
                        f"floor to floor {FLOOR_TO_FLOOR_M:.2f} m")
        return out, warnings
    s = float(section.mpu)
    r = section.region
    rid = r.id
    out["section_regions"] = [rid]
    if getattr(section, "frame_lines", 0):
        warnings.append(f"section {rid}: {section.frame_lines} lines of a drawing frame round it left out (no outer "
                        f"walls, no slab bands)")
    bands = section.bands
    n = len(levels)
    if len(bands) == n or len(bands) == n + 1:
        mapped = list(zip(levels, bands[:n]))
        roof_band = bands[n] if len(bands) == n + 1 else None
    else:
        k = min(len(bands), n)
        mapped = list(zip(levels[:k], bands[:k]))
        roof_band = None
        warnings.append(f"section {rid}: {len(bands)} slab bands for {n} plan levels: the lowest {k} levels "
                        f"mapped bottom-up, the rest assumed")
        conflict("other", [rid], f"section {rid} draws {len(bands)} slab bands, the plans {n} levels",
                 "bands mapped bottom-up; unmatched levels assumed")
    by_level = {lv["id"]: band for lv, band in mapped}
    ground_level = next((lv for lv, _ in mapped if lv.get("order") == 0), None)
    zero_y = by_level[ground_level["id"]][1] if ground_level else mapped[0][1][1]
    if ground_level is None:
        warnings.append(f"section {rid}: no ground-floor plan; building z = 0 at the floor of the lowest level")

    def z(y: float) -> float:
        return (y - zero_y) * s

    # Datum and marks. Milestone 12: a mark is relative (``+3.15``, ``±0.00``) or absolute (``43.00``), a pair
    # (``±0.00 = 43.00``) both; a mark is compared with the datum mark in a frame both have (``mark_z``).
    marks = []
    for t, value, (mx, my), how, *rest in section.marks:
        rec = rest[0] if rest else {"value": value, "relative": True, "absolute": None}
        marks.append({"t": t, "value": value, "y": my, "how": how,
                      "rel": rec["value"] if rec.get("relative") else None,
                      "abs": rec.get("absolute") if rec.get("absolute") is not None else
                      (None if rec.get("relative") else rec["value"])})
    # 4 Nov 2026 (real10): the relative marks with the slab-band z they point at, for ``apply_storey_marks``
    out["_mark_frame"] = [(float(m["rel"]), z(m["y"])) for m in marks if m["rel"] is not None]
    # 24 Nov 2026 (review of f706c8a1): the slab bands in this frame, for ``apply_storey_marks`` (by height, not order)
    out["_bands"] = [(z(yb), z(yt), idb, idt) for yb, yt, idb, idt in bands]
    datum = None
    if marks:
        near = min(marks, key=lambda m: abs(m["y"] - zero_y))
        if abs(near["y"] - zero_y) * s <= MARK_TOL_M:
            datum = near
            out["datum"] = _value(near["abs"] if near["abs"] is not None else near["value"], "vector",
                                  [_ev(file_rel, near["t"].id, "level_mark", rid, near["t"].text)],
                                  note="absolute level of the ground floor (building z = 0) from the level mark")
            # 26 Oct 2026: the printed relative value of the ground floor (real06: "+0,50"): the plan's relative
            # marks are read in the same frame (wenart.levels.read.relative_zero), else a +0,50 room floor is built
            # 0.5 m over a floor the section put at z 0 (doors 0.5 m up)
            if near["rel"] is not None:
                out["datum"]["relative"] = round(float(near["rel"]), 3) + 0.0

    def mark_z(m: dict) -> Optional[float]:
        """The building z a mark gives: its value minus the datum mark's, in a frame both have."""
        if datum is None:
            return None
        if m["rel"] is not None and datum["rel"] is not None:
            return m["rel"] - datum["rel"]
        if m["abs"] is not None and datum["abs"] is not None:
            return m["abs"] - datum["abs"]
        return None

    if datum is not None:
        for m in marks:
            if m is datum:
                continue
            value_z = mark_z(m)
            if value_z is None:
                warnings.append(f"section {rid}: the level mark {m['t'].text} ({m['t'].id}) and the datum mark "
                                f"{datum['t'].text} are in different frames (relative / absolute): not compared")
                continue
            drawn_z = z(m["y"])
            if abs(value_z - drawn_z) > MARK_TOL_M:
                what = _what_at(section, m["y"])
                cid = conflict("level_mark_mismatch", [rid],
                               f"section {rid}: the level mark {m['t'].text} ({m['t'].id}) gives {value_z:+.2f} m but "
                               f"points at {drawn_z:+.2f} m{what} ({abs(value_z - drawn_z):.2f} m apart)",
                               "geometry wins: slab tops from the slab lines")
                m["conflict"] = cid
    elif marks:
        warnings.append(f"section {rid}: no level mark at the ground floor's slab top: marks used as cross-checks of "
                        f"differences only")

    # Levels and slabs.
    for idx, (lv, (yb, yt, idb, idt)) in enumerate(mapped):
        entry = {"level_id": lv["id"]}
        entry["floor_z"] = _value(z(yt), "vector", [_ev(file_rel, idt, "slab_bands", rid)])
        above = mapped[idx + 1][1] if idx + 1 < len(mapped) else roof_band
        if above is not None:
            entry["ceiling_height"] = _value((above[0] - yt) * s, "vector",
                                             [_ev(file_rel, above[2], "slab_bands", rid)])
            entry["floor_to_floor"] = _value((above[1] - yt) * s, "vector",
                                             [_ev(file_rel, above[3], "slab_bands", rid)])
        elif lv.get("kind") == "attic" and section.profile:
            top = _underside_max(section)
            if top is not None:
                entry["ceiling_height"] = _value((top[0] - yt) * s, "vector",
                                                 [_ev(file_rel, top[1], "roof_underside", rid)],
                                                 note="sloped: the roof underside, highest under the ridge")
            else:
                entry["ceiling_height"] = assumed(ceiling_default, "no roof underside found (brief ceiling_height)")
            entry["floor_to_floor"] = None
        else:
            entry["ceiling_height"] = assumed(ceiling_default, "nothing drawn above the top level (brief "
                                                               "ceiling_height)")
            entry["floor_to_floor"] = None
        mark = None
        if datum is not None:
            mark = next((m for m in marks if mark_z(m) is not None and abs(mark_z(m) - z(yt)) <= MARK_TOL_M),
                        None) or \
                next((m for m in marks if mark_z(m) is not None and abs(m["y"] - yt) * s <= MARK_TOL_M), None)
        if mark is not None:
            ev = [_ev(file_rel, mark["t"].id, "level_mark", rid, mark["t"].text)]
            entry["level_mark"] = _value(mark_z(mark), "vector", ev,
                                         note=f"printed {mark['t'].text} - datum {datum['t'].text}")
            entry["level_mark_target_z"] = _value(z(mark["y"]), "vector", ev,
                                                  note=f"the line the mark points at{_what_at(section, mark['y'])}")
        else:
            entry["level_mark"] = None
            entry["level_mark_target_z"] = None
        out["levels"].append(entry)
        below = mapped[idx - 1][0]["id"] if idx > 0 else None
        out["slabs"].append({"between": [below, lv["id"]],
                             "thickness": _value((yt - yb) * s, "vector", [_ev(file_rel, idb, "slab_bands", rid)]),
                             "z_top": _value(z(yt), "vector", [_ev(file_rel, idt, "slab_bands", rid)])})
    for lv in levels[len(mapped):]:
        _assumed_level(out, lv, ceiling_default, slab_default, "not in the section")
    if roof_band is not None:
        top_id = mapped[-1][0]["id"]
        out["slabs"].append({"between": [top_id, None],
                             "thickness": _value((roof_band[1] - roof_band[0]) * s, "vector",
                                                 [_ev(file_rel, roof_band[2], "slab_bands", rid)]),
                             "z_top": _value(z(roof_band[1]), "vector", [_ev(file_rel, roof_band[3], "slab_bands",
                                                                                rid)])})

    # Ground per side: the upper line is the terrain; others are listed.
    for side in ("left", "right"):
        lines = sorted((g for g in section.ground if g[0] == side), key=lambda g: -g[1])
        if not lines:
            continue
        top_line = lines[0]
        note = None
        if len(lines) > 1:
            others = ", ".join(f"{z(g[1]):+.2f} m ({g[2]})" for g in lines[1:])
            note = f"upper of {len(lines)} ground lines; also drawn: {others}"
            warnings.append(f"section {rid}: {len(lines)} horizontal lines outside the {side} wall; the upper one "
                            f"({z(top_line[1]):+.2f} m) is read as the terrain, the others ({others}) are not")
        out["ground"].append({"side": side, "z": _value(z(top_line[1]), "vector",
                                                         [_ev(file_rel, top_line[2], "ground_line", rid)],
                                                         note=note)})
        # 13 Nov 2026 (review S1F-POD-P03, R04): every line read on the side, for the completion's check of the ground
        # against the doors at grade (``wenart.ingest.ground_lines``)
        out["ground"][-1]["z"]["lines"] = [{"side": side, "z": round(z(g[1]), 3), "entity": g[2]} for g in lines]

    # Cut axis.
    width_m = section.width * s
    out["section_width_m"] = round(width_m, 3) + 0.0      # 27 Nov 2026 (round 4b): for the ridge's place (exterior)
    if reference_extent is not None:
        # One (width, height) or several: the outline's box and the extent most of the outline reaches.
        extents = [reference_extent] if isinstance(reference_extent[0], (int, float)) else list(reference_extent)
        reference_extent = extents[0]
        fits = []
        for ext_xy in extents:
            for axis, ext in zip(("x", "y"), ext_xy):
                tol = max(SECTION_WIDTH_TOL[0] * ext, SECTION_WIDTH_TOL[1])
                if abs(width_m - ext) <= tol:
                    fits.append((abs(width_m - ext), axis))
        if fits:
            out["cut_axis"] = min(fits)[1]
            if cut is not None and cut["axis"] != out["cut_axis"]:
                warnings.append(f"section {rid}: its width fits the {out['cut_axis']} extent but the cut line on "
                                f"{cut['region']} runs along {cut['axis']}: the cut line wins")
                out["cut_axis"] = cut["axis"]
        elif cut is not None:
            out["cut_axis"] = cut["axis"]
            warnings.append(f"section {rid}: {width_m:.2f} m wide, no outline extent fits; the cut line on "
                            f"{cut['region']} gives the axis {cut['axis']}")
        else:
            conflict("section_width_mismatch", [rid],
                     f"section {rid} is {width_m:.2f} m wide between its outer walls; the reference plan's outline is "
                     f"{reference_extent[0]:.2f} x {reference_extent[1]:.2f} m",
                     "unresolved: heights kept, cut direction unknown")

    # Roof.
    roof = out["roof"]
    prof = section.profile
    top_floor_y = mapped[-1][1][1] if mapped else None
    if prof and len(prof) >= 2:
        ids = section.profile_ids
        ev = [_ev(file_rel, i, "roof_line", rid) for i in ids]
        ends = [prof[0], prof[-1]]
        eave = min(ends, key=lambda p: p[1])
        ridge = max(prof, key=lambda p: p[1])
        roof["eaves_z"] = _value(z(eave[1]), "vector", ev[:1],
                                 note=None if top_floor_y is None else
                                 f"{(eave[1] - top_floor_y) * s:.2f} m above the top floor")
        # 20 Nov 2026 (pre-pod check, R09-10): the eaves' rise over the section's own top floor line, for the frame
        # guard of the roof (``to_building.roof_frame_guard``)
        roof["eaves_rise_m"] = None if top_floor_y is None else round((eave[1] - top_floor_y) * s, 3)
        roof["ridge_z"] = _value(z(ridge[1]), "vector", ev,
                                 note=None if top_floor_y is None else
                                 f"{(ridge[1] - top_floor_y) * s:.2f} m above the top floor")
        # 27 Nov 2026 (audit fix round 5b, R07 d): the eaves and the ridge snap to the section's own printed level mark
        # when one stands at them (its value and the height it points at within ``ROOF_MARK_SNAP_M``)
        if datum is not None:
            for key, y_pt in (("eaves_z", eave[1]), ("ridge_z", ridge[1])):
                zl = z(y_pt)
                near = [m for m in marks if mark_z(m) is not None and abs(mark_z(m) - zl) <= ROOF_MARK_SNAP_M
                        and abs(z(m["y"]) - zl) <= ROOF_MARK_SNAP_M]
                if not near:
                    continue
                m = min(near, key=lambda q: abs(mark_z(q) - zl))
                if abs(mark_z(m) - zl) < 0.005:
                    continue
                roof[key] = _value(mark_z(m), "vector", list(roof[key]["evidence"]) + [
                    _ev(file_rel, m["t"].id, "level_mark", rid, m["t"].text)],
                    note=f"snapped to the section's printed mark {m['t'].text} ({mark_z(m):+.2f}; the roof line gives "
                         f"{zl:+.2f}, {abs(mark_z(m) - zl) * 100:.0f} cm off)")
                warnings.append(f"section {rid}: the roof's {key.replace('_z', '')} {zl:+.2f} snapped to the printed "
                                f"mark {m['t'].text} ({mark_z(m):+.2f})")
        pitches = []
        for (ax, ay), (bx, by) in zip(prof, prof[1:]):
            if bx - ax <= 0:
                continue
            ang = math.degrees(math.atan2(abs(by - ay), bx - ax))
            if SLOPE_DEG[0] <= ang <= SLOPE_DEG[1] and not any(abs(ang - p) <= 0.5 for p in pitches):
                pitches.append(ang)
        left_side = [p for p in prof if p[0] <= ridge[0]]
        order = []
        for (ax, ay), (bx, by) in zip(left_side, left_side[1:]):
            if bx - ax > 0:
                order.append(math.degrees(math.atan2(abs(by - ay), bx - ax)))
        pitches.sort(key=lambda a: min((k for k, o in enumerate(order) if abs(o - a) <= 0.5), default=99))
        roof["pitches_deg"] = [_value(p, "vector", ev, nd=1) for p in pitches]
        x0, x1 = section.walls
        over = [x0 - prof[0][0], prof[-1][0] - x1]
        if all(o > 0 for o in over):
            roof["overhang"] = _value(min(over) * s, "vector", [_ev(file_rel, section.wall_ids[0], "roof_line", rid)],
                                      note=f"left {over[0] * s:.2f} m, right {over[1] * s:.2f} m")
        thick = _roof_thickness(section)
        if thick is not None:
            roof["thickness"] = _value(thick[0] * s, "vector", [_ev(file_rel, thick[1], "roof_line", rid)],
                                       note="perpendicular to the first slope")
        else:
            roof["thickness"] = assumed(None, "not drawn: the roof is one line in the section")
        knee = _knee(section, top_floor_y)
        if knee is not None:
            under = _underside_at(section, section.walls[0])
            under_note = "" if under is None or top_floor_y is None else \
                f"; the underside meets the outer face {(under - top_floor_y) * s:.2f} m above the floor"
            roof["knee_wall"] = _value(knee[0] * s, "vector", [_ev(file_rel, knee[1], "roof_line", rid)],
                                       note="the roof's top surface at the outer face of the outer wall above the top "
                                            f"floor (a cross-check){under_note}")
        # s along cut_axis, 0 at the building's min outer face along the axis: the section's left outer wall face,
        # or its right one when the cut line says the section is seen flipped.
        if cut is not None and cut["flipped"]:
            roof["profile"] = [[round((x1 - x) * s, 3) + 0.0, round(z(y), 3) + 0.0] for x, y in reversed(prof)]
        else:
            roof["profile"] = [[round((x - x0) * s, 3) + 0.0, round(z(y), 3) + 0.0] for x, y in prof]
    if cut is not None:
        out["cut_at"], out["flipped"] = cut["at"], cut["flipped"]
        # 28 Nov 2026 (round 5b4): a straight cut line more than CUT_SKEW_DEG off its axis keeps its two ends (the roof's
        # section judgement follows it; ``roof.cut_map``)
        line = cut.get("line")
        if isinstance(line, list) and len(line) == 2 and not cut.get("jogged"):
            dx, dy = line[1][0] - line[0][0], line[1][1] - line[0][1]
            k = 0 if cut["axis"] == "x" else 1
            n = math.hypot(dx, dy)
            if n > 1e-9 and abs((dx, dy)[k]) / n < math.cos(math.radians(CUT_SKEW_DEG)):
                out["cut_line"] = [list(line[0]), list(line[1])]
        if cut["flipped"]:
            for g in out["ground"]:
                g["side"] = {"left": "right", "right": "left"}[g["side"]]
    elif section.profile or out["ground"]:
        warnings.append(f"section {rid}: no cut line on the plans: the section's left end is taken as the building's "
                        f"min side along the cut axis (flipped unknown)")
    _name_ground_sides(out, rid, warnings)
    return out, warnings


def _name_ground_sides(out: dict, rid: str, warnings: list) -> None:
    """Section sides -> ``$defs/side``: along x the left end is ``left`` (-X), along y ``front`` (-Y) (not flipped).
    With the cut axis unknown, one level for both sides is ``all``; two different ones keep left/right (listed)."""
    names = {"x": {"left": "left", "right": "right"}, "y": {"left": "front", "right": "back"}}.get(out["cut_axis"])
    if names is not None:
        for g in out["ground"]:
            g["side"] = names[g["side"]]
        return
    zs = {round(float(g["z"]["value"]), 2) for g in out["ground"]}
    if len(out["ground"]) == 2 and len(zs) == 1:
        first = out["ground"][0]
        first["side"] = "all"
        first["z"]["evidence"] = first["z"]["evidence"] + out["ground"][1]["z"]["evidence"]
        if "lines" in first["z"] or "lines" in out["ground"][1]["z"]:
            first["z"]["lines"] = (first["z"].get("lines") or []) + (out["ground"][1]["z"].get("lines") or [])
        out["ground"] = [first]
    elif out["ground"]:
        warnings.append(f"section {rid}: the cut direction is unknown: the ground levels keep the section's left/right")


def _what_at(section: SectionGeometry, y: float) -> str:
    for yb, yt, _, _ in section.bands:
        if abs(y - yb) <= 1e-6 * max(1.0, abs(y)) + 1e-6:
            return " (the bottom of a slab)"
        if abs(y - yt) <= 1e-6 * max(1.0, abs(y)) + 1e-6:
            return " (the top of a slab)"
    return ""


def _underside_max(section: SectionGeometry) -> Optional[tuple[float, str]]:
    """Highest point of the roof underside: the highest end of the sloped lines under the outer roof line."""
    if not section.underside:
        return None
    best = None
    for ln in section.underside:
        for p in (ln.a, ln.b):
            if best is None or p[1] > best[0]:
                best = (p[1], ln.id)
    return best


def _roof_thickness(section: SectionGeometry) -> Optional[tuple[float, str]]:
    prof = section.profile
    if len(prof) < 2 or not section.underside:
        return None
    (ax, ay), (bx, by) = prof[0], prof[1]
    length = math.hypot(bx - ax, by - ay)
    if length <= 0:
        return None
    ang = math.degrees(math.atan2(by - ay, bx - ax)) % 180.0
    nx, ny = -(by - ay) / length, (bx - ax) / length
    best = None
    lo, hi = (ROOF_THICKNESS_M[0] / section.mpu, ROOF_THICKNESS_M[1] / section.mpu)
    for ln in section.underside:
        if abs((ln.angle - ang + 90.0) % 180.0 - 90.0) > 1.0:
            continue
        d = abs((ln.a[0] - ax) * nx + (ln.a[1] - ay) * ny)
        if lo <= d <= hi and (best is None or d < best[0]):
            best = (d, ln.id)
    return best


def _knee(section: SectionGeometry, top_floor_y: Optional[float]) -> Optional[tuple[float, str]]:
    """The roof's top surface (the profile) at the left outer wall face, above the top floor (units, line id)."""
    if top_floor_y is None or section.walls is None or len(section.profile) < 2:
        return None
    x = section.walls[0]
    for (ax, ay), (bx, by), lid in zip(section.profile, section.profile[1:], section.profile_ids or [None] * 99):
        if ax <= x <= bx and bx > ax:
            return ay + (by - ay) * (x - ax) / (bx - ax) - top_floor_y, lid
    return None


def _underside_at(section: SectionGeometry, x: float) -> Optional[float]:
    """The highest roof underside line's y at ``x`` (None when no underside line passes over ``x``)."""
    ys = [y for ln in section.underside for y in [_y_on(ln, x)] if y is not None]
    return max(ys) if ys else None


def _assumed_level(out: dict, lv: dict, ceiling: float, slab: float, why: str) -> None:
    order = lv.get("order") or 0
    out["levels"].append({"level_id": lv["id"],
                          "floor_z": assumed(round(order * FLOOR_TO_FLOOR_M, 3), f"{why}: order x "
                                                                                 f"{FLOOR_TO_FLOOR_M:.2f} m"),
                          "ceiling_height": assumed(ceiling, f"{why}: brief ceiling_height"),
                          "floor_to_floor": assumed(FLOOR_TO_FLOOR_M, f"{why}: {FLOOR_TO_FLOOR_M:.2f} m (above the "
                                                                      f"ceiling and slab: an assumed plenum)"),
                          "level_mark": None, "level_mark_target_z": None})


STOREY_MAX_M = 8.0                     # 4 Nov 2026: a storey (floor to floor, a ceiling) at most this high


def implausible(out: dict, levels: list[dict]) -> Optional[str]:
    """4 Nov 2026 (real07: its section's slab bands put L1 35.66 m over L0, a 35.46 m ceiling): why the heights a
    section gave are no storeys (a ceiling or a floor-to-floor step outside ``STOREY_MIN_M``-``STOREY_MAX_M`` a
    storey), or None."""
    order = {lv["id"]: lv.get("order") or 0 for lv in levels}
    rows = []
    for e in out.get("levels") or []:
        fz, ch = e.get("floor_z") or {}, e.get("ceiling_height") or {}
        if ch.get("method") == "vector" and ch.get("value") is not None \
                and not 1.8 <= float(ch["value"]) <= STOREY_MAX_M:
            return f"{e['level_id']} ceiling {float(ch['value']):.2f} m"
        if fz.get("method") == "vector" and fz.get("value") is not None and e["level_id"] in order:
            rows.append((order[e["level_id"]], float(fz["value"]), e["level_id"]))
    rows.sort()
    for (o1, z1, a), (o2, z2, b) in zip(rows, rows[1:]):
        if o2 == o1:
            continue
        step = (z2 - z1) / (o2 - o1)
        if not STOREY_MIN_M <= step <= STOREY_MAX_M:
            return f"{a} -> {b} {z2 - z1:+.2f} m"
    return None


def _assumed_levels(out: dict, levels: list[dict], ceiling: float, slab: float, why: str) -> None:
    prev = None
    for lv in levels:
        _assumed_level(out, lv, ceiling, slab, why)
        order = lv.get("order") or 0
        out["slabs"].append({"between": [prev, lv["id"]], "thickness": assumed(slab, f"{why}: brief slab_thickness"),
                             "z_top": assumed(round(order * FLOOR_TO_FLOOR_M, 3), f"{why}: the level's floor")})
        prev = lv["id"]


PITCH_RULE = "dwg_block_marks"


def apply_pitch(out: dict, levels: list[dict], pitch: float, slab_default: float, file_rel: Optional[str],
                source: str, rule: str = PITCH_RULE, evidence: Optional[list] = None) -> list[str]:
    """20 Nov 2026 (pre-pod review R03-01: real03's floors stood 3.00 m apart, the DWG's unused sections mark them every
    3.20 m): the floors the heights only assume take the storey pitch another document of the same building gives
    (``storeys.dwg_rung``): every level at and above the ground floor at its order times the pitch, its floor to floor the
    pitch, its ceiling the pitch less the slab (method ``derived``, its evidence ``derived`` as the sheets schema allows, rule ``PITCH_RULE``; the level's
    ``elevation_inference`` marks it inferred)."""
    if not pitch or not 2.2 <= float(pitch) <= STOREY_MAX_M:
        return []
    by_id = {e["level_id"]: e for e in out.get("levels") or []}
    ev = [_ev(file_rel or "", None, rule, "", text=f"{float(pitch):.2f} m a storey", confidence=0.6,
              method="derived")]
    done = []
    for lv in levels:
        order = lv.get("order") or 0
        e = by_id.get(lv["id"])
        if order < 0 or e is None or (e.get("floor_z") or {}).get("method") not in (None, "assumed"):
            continue
        if any(isinstance(x, dict) and x.get("rule") == PITCH_MARKS_RULE for x in (e.get("floor_z") or {}).get("evidence") or []):
            continue            # 15 Dec 2026 (round S11): a floor the plans' title marks placed is not overwritten by the sections' pitch
        ev = [_ev(file_rel or "", None, rule, "", text=f"{float(pitch):.2f} m a storey", confidence=0.6,
                  method="derived")] + [dict(x, method="derived") for x in (evidence or [])]
        e["floor_z"] = _value(order * float(pitch), "derived", ev, 0.6, note=f"order x {float(pitch):.2f} m ({source})")
        e["floor_to_floor"] = _value(float(pitch), "derived", ev, 0.6, note=source)
        ceil = e.get("ceiling_height") or {}
        if ceil.get("method") in (None, "assumed"):
            e["ceiling_height"] = assumed(round(float(pitch) - slab_default, 3),
                                          f"floor to floor {float(pitch):.2f} m less the slab {slab_default:.2f} m")
        done.append(lv["id"])
    for sl in out.get("slabs") or []:
        between = sl.get("between") or []
        upper = next((lv for lv in levels if len(between) > 1 and lv["id"] == between[1]), None)
        if upper is not None and upper["id"] in done:
            sl["z_top"] = _value((upper.get("order") or 0) * float(pitch), "derived", ev, 0.6,
                                 note=f"the floor of {upper['id']} ({source})")
    if not done:
        return []
    return [f"heights: {len(done)} floor(s) {float(pitch):.2f} m a storey ({source}; inferred): "
            + ", ".join(f"{lid} z {next(lv.get('order') or 0 for lv in levels if lv['id'] == lid) * float(pitch):+.2f}"
                        for lid in done[:14])]


def apply_storey_marks(out: dict, levels: list[dict], storey_el: dict, slab_default: float, file_rel: Optional[str],
                       region_id: Optional[str], rule: str = "section_storey_marks",
                       source: str = "the storeys the sections name at their floor marks") -> list[str]:
    """3 Nov 2026 (real09, user: "You can understand this by checking the other sections in the drawing like this one";
    its A-A section's slab bands mapped 2 of 5 levels, a datum in another frame put the 1st basement at -8.60): when the
    sections name the storeys at their floor marks (``levels.storey_elevations``) for at least two levels, every such
    level's floor z is its mark (the ground floor's at 0 when it is named, else the lowest named storey's) and its
    floor-to-floor height the next storey's mark less its own (the top storey's from ``top``); a ceiling height without
    a drawn one is that less the slab. Returns the warning lines."""
    orders = {lv["order"]: lv["id"] for lv in levels}
    known = {o: float(e) for o, e in storey_el.items() if o != "top" and o in orders}
    top_order = max(orders) if orders else None
    if "top" in storey_el and top_order is not None and top_order not in known \
            and all(float(storey_el["top"]) > e for e in known.values()):
        known[top_order] = float(storey_el["top"])          # the section's top storey (ÇATI KAT) is the top level
    if len(known) < 2:
        return []
    # 4 Nov 2026 (real07 structure run 20261104-122605-full: its section named the ground floor and the 1st floor at the
    # same mark -34.23, L1 stood on L0, L0's walls were -0.20 m high and the build stopped): the marks must rise with
    # the storeys, at least ``STOREY_MIN_M`` a storey, or they are no storey frame (the slab bands' heights stay)
    seq0 = sorted(known)
    rises = [known[b] - known[a] for a, b in zip(seq0, seq0[1:])]
    if any(r < STOREY_MIN_M * (b - a) for r, (a, b) in zip(rises, zip(seq0, seq0[1:]))):
        return [f"{source} do not rise by at least {STOREY_MIN_M:.1f} m a "
                f"storey ({', '.join(f'{orders[o]} {known[o]:+.2f}' for o in seq0)}): not used, the slab bands' "
                f"heights stay"]
    base = known[0] if 0 in known else min(known.items())[1]
    seq = sorted(known)
    top_mark = storey_el.get("top")
    by_id = {e["level_id"]: e for e in out.get("levels") or []}
    lines = []
    # 24 Nov 2026 (review of f706c8a1, real07: '4 slab bands for 2 plan levels' were mapped by their order): a named
    # storey takes the slab band whose top lies at its floor mark (``BAND_MATCH_M``, in the marks' frame), by height;
    # its ceiling is the next named storey's band bottom; a storey with no band at its floor, or a band thinner than
    # ``SLAB_MIN_M``, keeps assumed values
    bands = out.pop("_bands", None) or []
    shift0 = _frame_shift(out.get("_mark_frame") or [], base) or 0.0
    if bands:
        # the marks' symbols stand a little over their lines (real10: 0.144 m): the bands' frame is set on the band
        # tops nearest the storeys' floor marks (their median offset within BAND_REFINE_M)
        res = []
        for o in seq:
            zf = known[o] - base
            d = min((zf - (zt + shift0) for _zb, zt, _a, _b in bands), key=abs)
            if abs(d) <= BAND_REFINE_M:
                res.append(d)
        if res:
            shift0 += sorted(res)[len(res) // 2]

    def band_at(zf: float):
        hits = [(abs(zt + shift0 - zf), zb + shift0, zt + shift0, idb, idt) for zb, zt, idb, idt in bands
                if abs(zt + shift0 - zf) <= BAND_MATCH_M]
        return min(hits)[1:] if hits else None
    unmatched = []
    for k, o in enumerate(seq):
        lid = orders[o]
        entry = by_id.get(lid)
        if entry is None:
            entry = {"level_id": lid, "level_mark": None, "level_mark_target_z": None}
            out.setdefault("levels", []).append(entry)
        ev = [_ev(file_rel or "", None, rule, region_id or "", text=f"{known[o]:+.2f}")]
        # 19 Nov 2026 (review A3, A3FC-5): the note says where the mark is printed (a section or a plan's title)
        entry["floor_z"] = _value(known[o] - base, "vector", ev,
                                  note="the floor mark of the storey the section names" if rule == "section_storey_marks"
                                  else "its plan's floor mark, printed on the section" if rule == PLAN_MARKS_RULE
                                  else f"the floor mark its plan's title prints ({rule})")
        nxt = known[seq[k + 1]] if k + 1 < len(seq) else (float(top_mark) if top_mark is not None and
                                                           float(top_mark) > known[o] + 0.5 else None)
        if nxt is not None:
            ftf = nxt - known[o]
            entry["floor_to_floor"] = _value(ftf, "vector", ev, note="the next storey's floor mark less this one")
            ceil = entry.get("ceiling_height") or {}
            if bands and rule == "section_storey_marks":
                above = band_at(nxt - base)
                if above is not None and 0 < above[0] - (known[o] - base) < ftf:
                    entry["ceiling_height"] = _value(above[0] - (known[o] - base), "vector",
                                                     [_ev(file_rel or "", above[2], "slab_bands", region_id or "")],
                                                     note="to the slab band at the next storey's floor mark")
                else:
                    entry["ceiling_height"] = assumed(round(ftf - slab_default, 3),
                                                      f"floor to floor {ftf:.2f} m less the slab {slab_default:.2f} m "
                                                      f"(no slab band at the next storey's floor mark)")
            elif ceil.get("method") != "vector" or not (0 < float(ceil.get("value") or 0) < ftf):
                entry["ceiling_height"] = assumed(round(ftf - slab_default, 3),
                                                  f"floor to floor {ftf:.2f} m less the slab {slab_default:.2f} m")
        if bands and rule == "section_storey_marks":
            mine = band_at(known[o] - base)
            sl = next((x for x in out.get("slabs") or [] if (x.get("between") or [None, None])[1] == lid), None)
            if mine is None or mine[1] - mine[0] < SLAB_MIN_M:
                unmatched.append(lid)
                if sl is not None:
                    sl["thickness"] = assumed(slab_default, "no slab band of a slab's thickness at its floor mark "
                                                            "(brief slab_thickness)")
            elif sl is not None:
                sl["thickness"] = _value(mine[1] - mine[0], "vector",
                                         [_ev(file_rel or "", mine[2], "slab_bands", region_id or "")],
                                         note="the slab band at its floor mark")
        lines.append(f"{lid}: floor {known[o]:+.2f} m ({'section' if rule in ('section_storey_marks', PLAN_MARKS_RULE) else 'title'} "
                     f"mark) -> z {known[o] - base:+.2f} m")
    if unmatched:
        lines.append(f"no slab band of a slab's thickness at the floor mark of {', '.join(unmatched)}: their slab "
                     f"thickness assumed (the bands are matched to the storeys by height, not by order)")
    if abs(base) > 0.005 and out.get("datum") is None:
        # 3 Nov 2026 (real10, user: "this should be the main entrance to the building"): the ground floor's printed
        # floor mark (+2.50) is building z 0, so every printed relative mark of the plans and elevations is read in
        # the same frame (``levels.read.relative_zero``, ``exterior.elevation_z``); without it the front door's
        # threshold mark '-0.50' (the 1st basement's floor, z -3.00) read 2.50 m above that floor: "a door into
        # the air", and the building's front door was never its main entrance
        ev = [_ev(file_rel or "", None, rule, region_id or "", text=f"{base:+.2f}")]
        out["datum"] = _value(base, "vector", ev, note=f"the printed floor mark of the storey at building z 0 "
                                                       f"({source}): the plans' relative marks are read in this frame")
        out["datum"]["relative"] = round(float(base), 3) + 0.0
    for sl in out.get("slabs") or []:
        between = sl.get("between") or []
        upper = between[1] if len(between) > 1 else None
        hit = next((o for o in seq if orders[o] == upper), None)
        if hit is not None:
            ev = [_ev(file_rel or "", None, rule, region_id or "", text=f"{known[hit]:+.2f}")]
            sl["z_top"] = _value(known[hit] - base, "vector", ev, note="the floor mark of the storey above")
    lines = [f"heights from {source}: " + "; ".join(lines)]
    frame = out.pop("_mark_frame", None) or []
    shift = _frame_shift(frame, base)
    if shift is not None and abs(shift) > MARK_TOL_M:
        # 4 Nov 2026 (real10, user: "is there a reason for the elevations in real10?"): the slab bands mapped the
        # levels one storey off (the 2nd basement's floor is no band), so the ground line drawn at the 1st basement's
        # floor read -6.00; the section's own level marks put it in the storeys' frame (-0.50 -> z -3.00)
        for g in out.get("ground") or []:
            zv = g.get("z") or {}
            if zv.get("method") == "vector" and zv.get("value") is not None:
                # a mark standing on the ground line gives it (real10: '-0.50' -> z -3.00); else the median shift
                on = sorted(((zb - float(zv["value"]), rel) for rel, zb in frame
                             if -MARK_TOL_M <= zb - float(zv["value"]) <= GROUND_MARK_TOL_M))
                on = [rel for _d, rel in on]
                new_z = (on[0] - base) if on else float(zv["value"]) + shift
                how = f"the level mark {on[0]:+.2f} on the line" if on else \
                    f"moved {shift:+.2f} m (the median of the section's level marks)"
                zv["value"] = round(new_z, 3)
                zv["note"] = ((zv.get("note") + "; ") if zv.get("note") else "") + \
                    f"in the storey marks' frame: {how}"
                for ln in zv.get("lines") or []:          # 13 Nov 2026 (R04): every line read, in the same frame
                    on = sorted((zb - ln["z"], rel) for rel, zb in frame if -MARK_TOL_M <= zb - ln["z"] <= GROUND_MARK_TOL_M)
                    ln["z"] = round((on[0][1] - base) if on else ln["z"] + shift, 3)
        lines.append(f"ground moved {shift:+.2f} m into the storey marks' frame (the section's level marks)")
        # 20 Nov 2026 (pre-pod check, R09-10: real09's A-A mapped 2 slab bands over 5 levels, the datum stayed the
        # 2.Normal's 8,50 and the roof was built 6 m low, in front of the L2 windows): everything else the section read
        # in the slab bands' frame moves into the storey marks' frame too (roof eaves, ridge and profile, the slabs
        # and levels no storey mark set), and the datum is the frame's base (the plans and elevations read their
        # relative marks in it)
        moved = []
        roof = out.get("roof") or {}
        for key in ("eaves_z", "ridge_z"):
            zv = roof.get(key) or {}
            if zv.get("method") == "vector" and zv.get("value") is not None:
                zv["value"] = round(float(zv["value"]) + shift, 3)
                zv["note"] = ((zv.get("note") + "; ") if zv.get("note") else "") + \
                    f"moved {shift:+.2f} m into the storey marks' frame"
                moved.append(key)
        if roof.get("profile"):
            roof["profile"] = [[q[0], round(float(q[1]) + shift, 3) + 0.0] for q in roof["profile"]]
            moved.append("roof profile")
        named = {orders[o] for o in seq}
        for e in out.get("levels") or []:
            fz = e.get("floor_z") or {}
            if e.get("level_id") not in named and fz.get("method") == "vector" and fz.get("value") is not None:
                fz["value"] = round(float(fz["value"]) + shift, 3)
                fz["note"] = ((fz.get("note") + "; ") if fz.get("note") else "") + \
                    f"moved {shift:+.2f} m into the storey marks' frame"
                moved.append(f"{e['level_id']} floor")
            if e.get("level_mark_target_z") is not None and e.get("level_id") not in named:
                e["level_mark_target_z"] = round(float(e["level_mark_target_z"]) + shift, 3)
        for sl in out.get("slabs") or []:
            zt = sl.get("z_top") or {}
            between = sl.get("between") or []
            if (len(between) < 2 or between[1] not in named) and zt.get("method") == "vector" \
                    and zt.get("value") is not None:
                zt["value"] = round(float(zt["value"]) + shift, 3)
                moved.append(f"slab {'/'.join(str(x or '-') for x in between)}")   # a roof slab: between [Lx, None]
        old = out.get("datum") or {}
        if abs(base) > 0.005 and (not old or abs(float(old.get("value") or 0.0) - base) > MARK_TOL_M):
            ev = [_ev(file_rel or "", None, rule, region_id or "", text=f"{base:+.2f}")]
            out["datum"] = _value(base, "vector", ev, note=f"the printed floor mark of the storey at building z 0 "
                                                           f"({source}): the plans' relative marks are read in this frame"
                                                           + (f"; it replaces {float(old.get('value') or 0):+.2f}, the "
                                                              f"slab bands' frame" if old else ""))
            out["datum"]["relative"] = round(float(base), 3) + 0.0
            moved.append(f"datum {float(old.get('value') or 0):+.2f} -> {base:+.2f}" if old else f"datum {base:+.2f}")
        if moved:
            lines.append(f"into the storey marks' frame too ({shift:+.2f} m): " + ", ".join(moved))
    return lines


TITLE_STEP_M = (1.0, 6.0)              # 6 Dec 2026 (round S1): a storey the title mark places stands this far above the one below


def fill_title_marks(out: dict, levels: list[dict], title_el: dict, file_rel: Optional[str],
                     region_of: dict) -> list[str]:
    """6 Dec 2026 (round S1, real14: the roof plan '(+24.00) TERAS KAT PLANI' was no storey the section prints, its floor
    stood at the assumed pitch): a level whose floor the heights only assume, with a level mark in its plan's title
    (``title_el``: order -> mark) and a level below it whose floor is read (vector) and whose own title mark is known,
    takes its floor at that level's z plus the difference of the two marks, when that step lies within
    ``TITLE_STEP_M`` (the marks are printed in one frame by one drawing). Rule ``plan_title_marks`` (the level's
    ``elevation_source`` is then ``level_mark``, as for the plans' titles that set every floor). Returns the log
    lines."""
    by_id = {e["level_id"]: e for e in out.get("levels") or []}
    orders = {lv["order"]: lv["id"] for lv in levels}
    lines = []
    for o in sorted(title_el):
        entry = by_id.get(orders.get(o))
        if entry is None or (entry.get("floor_z") or {}).get("method") != "assumed":
            continue
        read = [b for b in sorted(title_el) if b < o and orders.get(b) in by_id
                and (by_id[orders[b]].get("floor_z") or {}).get("method") not in (None, "assumed")
                and by_id[orders[b]]["floor_z"].get("value") is not None]
        if not read:
            continue
        b = read[-1]
        step = float(title_el[o]) - float(title_el[b])
        if not TITLE_STEP_M[0] <= step <= TITLE_STEP_M[1]:
            continue
        z = float(by_id[orders[b]]["floor_z"]["value"]) + step
        ev = [_ev(file_rel or "", None, "plan_title_marks", region_of.get(o, ""), text=f"{float(title_el[o]):+.2f}")]
        entry["floor_z"] = _value(z, "vector", ev, note=f"the floor mark its plan's title prints ({float(title_el[o]):+.2f}), "
                                                        f"{step:.2f} m above {orders[b]}'s ({float(title_el[b]):+.2f})")
        lines.append(f"{orders[o]}: floor {float(title_el[o]):+.2f} m (title mark) -> z {z:+.2f} m, {step:.2f} m above "
                     f"{orders[b]} (the heights assumed it)")
    return lines


# The thresholds of ``place_unmarked_storeys`` (round S11): ``STOREY_MARKS_BUILTIN`` is a copy of the ``storey_marks:`` block of
# wenart/defaults.yaml (a test pins the two); ``storey_marks_params`` reads the file over it where PyYAML and the file are there.
STOREY_MARKS_BUILTIN = {
    "title_storey_min_m": 2.0,    # title marks stand at least this far a storey apart (else they are no frame: nothing is placed)
    "title_storey_max_m": 6.0,    # ... and at most this far (``sheets.TITLE_STOREY_M``)
    "placed_ceiling_min_m": 1.8,  # a placed storey's ceiling follows its floor to floor only while it stays above this
    "placed_confidence": 0.6,     # the confidence of the evidence of a placed floor (an inference, not a printed mark)
    "ground_frame_pitch_tol_m": 1.0,   # the +-0.00 frame holds only while the ground floor's step per storey to its nearest marked storey is this close to the marks' pitch
}


def storey_marks_params() -> dict:
    out = dict(STOREY_MARKS_BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        out.update((yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("storey_marks") or {})
    except (ImportError, OSError):
        pass
    return out


PITCH_MARKS_RULE = "pitch_between_marks"   # 15 Dec 2026 (round S11): a storey no title prints a mark for takes the measured pitch


def place_unmarked_storeys(out: dict, levels: list[dict], title_el: dict, slab_default: float, file_rel: Optional[str],
                           region_of: dict) -> list[str]:
    """15 Dec 2026 (round S11: "a storey whose plan carries a level mark takes that elevation; storeys without a mark are placed
    by the storey height measured between marked storeys, inferred"): the floors the heights still only assume, where the plans'
    titles print a mark for two or more storeys (``title_el``: order -> mark, one frame) and at least one storey is left
    without a floor of its own. The storey height is the median step per storey between neighbouring marked storeys (every step
    within ``title_storey_min_m`` to ``title_storey_max_m``, else the marks are no frame and nothing is placed: the caller lists that
    refusal). With a read floor among the marked storeys (``fill_title_marks`` or the marks of the ground floor), an unmarked
    storey between two read floors is placed at the same share of the span, one outside them at the measured height from the
    nearest read floor. With no read floor (the ground floor prints no mark, so the marks have no z 0) three frames are tried
    in this order and the first whose every storey step lies in the range is taken: (1) the marks are printed in the ground
    floor's frame (its own mark is +-0.00: z is the printed mark, the ground floor 0), accepted only while the ground floor's step per
    storey to its nearest marked storey is within ``ground_frame_pitch_tol_m`` of the marks' pitch; (2) the ground floor lies between two
    marked storeys: it stands at the same share of their span in the printed frame and z is the printed mark less that; (3) the
    ground floor lies outside the marked ones: the lowest marked storey stands the measured height times its order from it. The
    marked storeys always keep their printed differences. A floor the heights read is never moved. Every storey placed stays an
    assumed floor (the levels model's own floor marks may still move it) with the rule ``PITCH_MARKS_RULE``, the marks and the frame
    in its evidence (its level's ``elevation_inference`` says so); its floor to floor and its slab follow. Returns the log
    lines."""
    prm = storey_marks_params()
    lo_m, hi_m = float(prm["title_storey_min_m"]), float(prm["title_storey_max_m"])
    conf = float(prm["placed_confidence"])
    by_id = {e["level_id"]: e for e in out.get("levels") or []}
    orders = {lv["order"]: lv["id"] for lv in levels if lv.get("order") is not None}
    marked = sorted(o for o in title_el if orders.get(o) in by_id)
    if len(marked) < 2:
        return []

    def rises(zz: dict) -> bool:          # every step between neighbouring storeys of ``zz`` is a storey's height
        ks = sorted(zz)
        return all(lo_m - 1e-9 <= (zz[c] - zz[a]) / max(1, c - a) <= hi_m + 1e-9 for a, c in zip(ks, ks[1:]))
    steps = []
    for a, c in zip(marked, marked[1:]):
        step = (float(title_el[c]) - float(title_el[a])) / max(1, c - a)
        if not lo_m <= step <= hi_m:
            return []
        steps.append(step)
    pitch = sorted(steps)[len(steps) // 2] if len(steps) % 2 else sum(sorted(steps)[len(steps) // 2 - 1:len(steps) // 2 + 1]) / 2.0

    def read(o):
        e = by_id.get(orders.get(o))
        fz = (e or {}).get("floor_z") or {}
        return fz.get("value") if fz.get("method") not in (None, "assumed") and fz.get("value") is not None else None
    z: dict = {}
    frame = "the difference of its title mark from the marked storeys"
    read_orders = sorted(o for o in orders if read(o) is not None)
    if read_orders:
        for o in read_orders:
            z[o] = float(read(o))
        anchors = [o for o in read_orders if o in title_el]
        for o in marked:                     # a marked storey keeps its printed difference from the nearest read marked one
            if o not in z and anchors:
                a = min(anchors, key=lambda k: (abs(k - o), k))
                z[o] = z[a] + float(title_el[o]) - float(title_el[a])
    else:
        t = {o: float(title_el[o]) for o in marked}
        trial = dict(t)
        trial[0] = 0.0 if 0 not in t else t[0]
        below = [o for o in marked if o < 0]
        above = [o for o in marked if o > 0]
        near = min(marked, key=lambda o: (abs(o), o))
        ground_step = abs(t[near]) / max(1, abs(near))     # the ground floor's step per storey to the nearest marked storey, in that frame
        if 0 not in t and rises(trial) and abs(ground_step - pitch) <= float(prm["ground_frame_pitch_tol_m"]) + 1e-9:
            # (1) the marks are printed in the ground floor's +-0.00 frame (its step is a storey of the marks' pitch)
            z, frame = trial, "its title mark, printed in the ground floor's frame (+-0.00)"
        elif 0 not in t and below and above:              # (2) the ground floor between two marked storeys: the same share
            a, c = below[-1], above[0]
            g = t[a] + (t[c] - t[a]) * (0 - a) / (c - a)
            zz = {o: t[o] - g for o in marked}
            zz[0] = 0.0
            if not rises(zz):
                return []
            z, frame = zz, f"its title mark less {g:+.2f}, the mark the ground floor would print at the same share between {orders[a]} and {orders[c]}"
        else:                                             # (3) the ground floor outside the marked storeys: the measured height
            anchor = min(marked, key=lambda o: abs(o))
            base0 = 0.0 if anchor == 0 else anchor * pitch
            zz = {o: base0 + t[o] - t[anchor] for o in marked}
            zz.setdefault(0, 0.0)
            if not rises(zz):
                return []
            z, frame = zz, f"its title mark, the ground floor {pitch:.2f} m a storey from {orders[anchor]}"
    lo_known = sorted(z)
    lines, changed = [], []
    for o in sorted(orders):
        e = by_id.get(orders[o])
        if e is None or (e.get("floor_z") or {}).get("method") not in (None, "assumed") or o in read_orders:
            continue
        if o in z:
            nz = z[o]
            how = frame if o in marked else "the ground floor, building z 0 (its title prints no mark)"
        else:
            below = [k for k in lo_known if k < o]
            above = [k for k in lo_known if k > o]
            if below and above:
                a, c = below[-1], above[0]
                nz = z[a] + (z[c] - z[a]) * (o - a) / (c - a)
                how = f"between {orders[a]} and {orders[c]} at the same share of their {z[c] - z[a]:.2f} m"
            elif below:
                nz, how = z[below[-1]] + pitch * (o - below[-1]), f"{pitch:.2f} m a storey above {orders[below[-1]]}"
            elif above:
                nz, how = z[above[0]] - pitch * (above[0] - o), f"{pitch:.2f} m a storey below {orders[above[0]]}"
            else:
                continue
        marks_txt = ", ".join(f"{orders[k]} {float(title_el[k]):+.2f}" for k in marked)
        ev = [_ev(file_rel or "", None, PITCH_MARKS_RULE, region_of.get(o, ""), text=marks_txt, confidence=conf,
                  method="derived")]
        old = float((e.get("floor_z") or {}).get("value") or 0.0)
        e["floor_z"] = _value(nz, "assumed", ev, 0.0, note=f"{how}; the storey height {pitch:.2f} m is the median step of the "
                                                           f"plans' title marks ({marks_txt})")
        e["floor_z"]["inferred"] = True
        z[o] = nz
        changed.append(o)
        if abs(nz - old) > MARK_TOL_M:
            lines.append(f"{orders[o]}: floor {nz:+.2f} m, placed by the storey height {pitch:.2f} m the plans' title marks "
                         f"give ({how}; the heights assumed {old:+.2f}; inferred)")
    if not changed:
        return []
    for o in sorted(orders):                               # the floor to floor of every storey whose own or next floor moved
        e = by_id.get(orders[o])
        nxt = by_id.get(orders.get(o + 1))
        if e is None or nxt is None or not (o in changed or (o + 1) in changed):
            continue
        z0, z1 = (e.get("floor_z") or {}).get("value"), (nxt.get("floor_z") or {}).get("value")
        if z0 is None or z1 is None or (e.get("floor_to_floor") or {}).get("method") not in (None, "assumed"):
            continue
        ftf = float(z1) - float(z0)
        ev = [_ev(file_rel or "", None, PITCH_MARKS_RULE, region_of.get(o, ""), confidence=conf, method="derived")]
        e["floor_to_floor"] = _value(ftf, "assumed", ev, 0.0, note="the next storey's floor less this one (placed by the measured storey height)")
        if (e.get("ceiling_height") or {}).get("method") in (None, "assumed") and ftf - slab_default > float(prm["placed_ceiling_min_m"]):
            e["ceiling_height"] = assumed(round(ftf - slab_default, 3), f"floor to floor {ftf:.2f} m less the slab {slab_default:.2f} m")
    for sl in out.get("slabs") or []:
        between = sl.get("between") or []
        up = by_id.get(between[1]) if len(between) > 1 else None
        if up is not None and any(orders.get(o) == between[1] for o in changed):
            sl["z_top"] = _value(float(up["floor_z"]["value"]), "assumed", [], 0.0,
                                 note=f"the floor of {between[1]} (placed by the measured storey height)")
    return lines


PLAN_MARKS_RULE = "section_plan_marks"  # 27 Nov 2026: the plans' floor marks the section prints set the storeys
HOUSE_STOREY_MAX_M = 5.0               # 27 Nov 2026 (audit fix round 4, R06): a house storey (floor to floor) at most this
HOUSE_STOREYS_MAX = 3                  # ... in a building of at most this many storeys at and above the ground
PLAN_MARK_TOL_M = 0.02                 # a plan's floor mark printed on the section within this is its storey's floor
CEILING_SLAB_M = (0.12, 0.50)          # a section mark this far under the next storey's floor is the ceiling under it


def marks_in_datum_frame(out: dict, section) -> list[float]:
    """27 Nov 2026 (audit fix round 4b, defect 4): the building z of every level mark of ``section`` in the datum's own
    frame (pure): with a relative datum (``datum.relative``) the relative marks less it, with an absolute datum (no
    ``relative``) the absolute marks less its value; [] without a datum (the marks have no z 0)."""
    datum = out.get("datum") if isinstance(out.get("datum"), dict) else None
    if datum is None or section is None:
        return []
    recs = [m[4] for m in (getattr(section, "marks", None) or []) if len(m) > 4 and isinstance(m[4], dict)]
    if datum.get("relative") is not None:
        return [float(r["value"]) - float(datum["relative"]) for r in recs if r.get("relative")]
    if datum.get("value") is None:
        return []
    out_z = []
    for r in recs:
        if r.get("relative"):
            continue
        v = r.get("absolute") if r.get("absolute") is not None else r.get("value")
        if isinstance(v, (int, float)):
            out_z.append(float(v) - float(datum["value"]))
    return out_z


def tall_storeys(out: dict, levels: list[dict], section) -> list[tuple[str, float]]:
    """27 Nov 2026 (audit fix round 4b, defect 4): ``[(level id, floor to floor)]`` of the storeys whose drawn (vector)
    floor-to-floor step is over ``HOUSE_STOREY_MAX_M`` in a building of at most ``HOUSE_STOREYS_MAX`` storeys at and
    above the ground while no level mark of the section, read in the datum's own frame (``marks_in_datum_frame``),
    stands at the floor above (pure)."""
    above = sum(1 for lv in levels if (lv.get("order") or 0) >= 0)
    if above > HOUSE_STOREYS_MAX:
        return []
    zs = marks_in_datum_frame(out, section)
    found = []
    for e in out.get("levels") or []:
        ftf = e.get("floor_to_floor") or {}
        fz = e.get("floor_z") or {}
        if ftf.get("method") != "vector" or ftf.get("value") is None or float(ftf["value"]) <= HOUSE_STOREY_MAX_M:
            continue
        upper = float(fz.get("value") or 0.0) + float(ftf["value"])
        if not any(abs(z - upper) <= MARK_TOL_M for z in zs):
            found.append((e["level_id"], float(ftf["value"])))
    return found


def marks_first_reasons(out: dict, levels: list[dict], section, bands_mismatch: bool) -> list[str]:
    """27 Nov 2026 (audit fix round 4, R06): why a section's slab bands must not set the storeys before its level
    marks (pure): the heights are no storeys (``implausible``), its bands do not match the plans' levels, or a
    floor-to-floor step of the bands is over ``HOUSE_STOREY_MAX_M`` in a building of at most ``HOUSE_STOREYS_MAX``
    storeys at and above the ground while no level mark of the section stands at the upper floor (``tall_storeys``;
    27 Nov 2026, round 4b: the marks read in the datum's own frame, relative or absolute)."""
    why = []
    bad = implausible(out, levels)
    if bad:
        why.append(f"the slab bands give no storeys ({bad})")
    if bands_mismatch:
        why.append("the slab bands do not match the plans' levels")
    for lid, ftf in tall_storeys(out, levels, section):
        why.append(f"{lid} floor to floor {ftf:.2f} m (over {HOUSE_STOREY_MAX_M:.1f} m, no level mark at the floor "
                   f"above)")
    return why


def reject_roof(out: dict, why: str) -> Optional[str]:
    """27 Nov 2026 (audit fix round 5b, R07 e; real16: the section's storey heights were no storeys, every floor was
    assumed, and its roof, eaves 13.62 and ridge 15.74 in the same section frame, was built about 8 m over the top
    ceiling): when a section's storey heights are rejected its roof heights are rejected too, in place: the eaves, the
    ridge, the knee wall, the overhang (measured from the same outer walls) and the profile become assumed (no value;
    the build derives them from the top storey); the pitches (angles of the drawn lines) and the thickness stay. Returns
    the line to log, or None when the section gave no roof height (pure but for ``out``)."""
    roof = out.get("roof") or {}
    keys = ("eaves_z", "ridge_z", "knee_wall", "overhang")
    old = {k: roof[k]["value"] for k in keys if isinstance(roof.get(k), dict) and roof[k].get("method") == "vector"
           and roof[k].get("value") is not None}
    if not old and not roof.get("profile"):
        return None
    note = f"{why}: the section's roof heights stand in the same rejected frame (not used)"
    for k in old:
        roof[k] = assumed(None, note)
    had_profile = bool(roof.get("profile"))
    roof["profile"] = []
    roof["rejected"] = {"why": why, **{k: round(float(v), 3) for k, v in old.items()}}
    out["roof"] = roof
    return (f"{why}: the section's roof heights are rejected too ("
            + ", ".join(f"{k.replace('_z', '')} {float(v):.2f}" for k, v in old.items())
            + (", its profile" if had_profile else "") + "): the build derives the roof from the top storey")


def refuse_storeys(out: dict, levels: list[dict], refused: list[str], ceiling: float, slab: float,
                   why: str) -> list[str]:
    """27 Nov 2026 (audit fix round 4b, defect 4: one 5.60 m top storey no mark confirmed made every level's drawn
    heights assumed): only the storeys that fail and the storeys above them (their floors stand on the refused height)
    take assumed heights, in place: the lowest refused storey keeps its floor (the storey under it is drawn) and takes
    the assumed ceiling and floor to floor; every storey above is stacked on it at ``FLOOR_TO_FLOOR_M`` a storey; the
    storeys below keep their drawn heights. Returns the ids of the storeys made assumed."""
    order = {lv["id"]: lv.get("order") or 0 for lv in levels}
    ks = [order[lid] for lid in refused if lid in order]
    if not ks:
        return []
    k0 = min(ks)
    by_id = {e["level_id"]: e for e in out.get("levels") or []}
    first = by_id.get(next((lid for lid, o in order.items() if o == k0), None))
    z0 = float(((first or {}).get("floor_z") or {}).get("value") or k0 * FLOOR_TO_FLOOR_M)
    done = []
    for lv in sorted(levels, key=lambda x: x.get("order") or 0):
        o = lv.get("order") or 0
        e = by_id.get(lv["id"])
        if o < k0 or e is None:
            continue
        if o > k0:
            z = round(z0 + (o - k0) * FLOOR_TO_FLOOR_M, 3)
            e["floor_z"] = assumed(z, f"{why}: stacked on {first['level_id'] if first else 'the storey below'} at "
                                      f"{FLOOR_TO_FLOOR_M:.2f} m a storey")
            for sl in out.get("slabs") or []:
                if (sl.get("between") or [None, None])[-1] == lv["id"]:
                    sl["z_top"] = assumed(z, f"{why}: the level's floor")
        e["ceiling_height"] = assumed(ceiling, f"{why}: brief ceiling_height")
        e["floor_to_floor"] = assumed(FLOOR_TO_FLOOR_M, f"{why}: {FLOOR_TO_FLOOR_M:.2f} m (above the ceiling and slab: "
                                                        f"an assumed plenum)")
        done.append(lv["id"])
    return done


def plan_marks_on_section(section, plan_marks: dict) -> dict:
    """``{order: floor mark}`` of the plans whose own floor mark (``levels.floor_mark``) the section prints as a
    relative level mark (within ``PLAN_MARK_TOL_M``), pure. Two or more storeys are needed (else {})."""
    rel = [float(m[4]["value"]) for m in (getattr(section, "marks", None) or [])
           if len(m) > 4 and m[4].get("relative")] if section is not None else []
    out = {o: float(v) for o, v in plan_marks.items()
           if v is not None and any(abs(float(v) - r) <= PLAN_MARK_TOL_M for r in rel)}
    return out if len(out) >= 2 else {}


def ceilings_from_marks(out: dict, levels: list[dict], section, storey_el: dict, file_rel: Optional[str],
                        region_id: Optional[str]) -> list[str]:
    """The ceiling of every storey under another named one from the section's level mark a slab's thickness
    (``CEILING_SLAB_M``) under the next storey's floor mark (vector, rule ``level_mark``), in place; the lines."""
    marks = [(float(m[4]["value"]), m[0]) for m in (getattr(section, "marks", None) or [])
             if len(m) > 4 and m[4].get("relative")] if section is not None else []
    orders = {lv["order"]: lv["id"] for lv in levels}
    seq = sorted(o for o in storey_el if o in orders)
    by_id = {e["level_id"]: e for e in out.get("levels") or []}
    lines = []
    for a, c in zip(seq, seq[1:]):
        e = by_id.get(orders[a])
        if e is None:
            continue
        lo, hi = float(storey_el[c]) - CEILING_SLAB_M[1], float(storey_el[c]) - CEILING_SLAB_M[0]
        cands = [(v, t) for v, t in marks if lo <= v <= hi]
        if not cands:
            continue
        v, t = max(cands, key=lambda x: x[0])
        ch = v - float(storey_el[a])
        if ch < 1.8:
            continue
        e["ceiling_height"] = _value(ch, "vector", [_ev(file_rel or "", t.id, "level_mark", region_id or "", t.text)],
                                     note=f"the section's level mark {t.text} under the next storey's floor mark")
        lines.append(f"{orders[a]} ceiling {ch:.2f} m (the level mark {t.text})")
    return lines


GROUND_HIGH_SHARE = 0.75               # 24 Nov 2026: a ground line over this share of the ground floor's ceiling


def high_ground(out: dict, levels: list[dict]) -> list[str]:
    """24 Nov 2026 (review of f706c8a1, real07: once the section's frame was left out, a line at +2.86 m left of the
    house, near the first floor, was read as the terrain while the plans' ground marks lie at -1.90..0.00): on each
    side the terrain is the highest line drawn there at most ``GROUND_HIGH_SHARE`` of the ground floor's ceiling over
    its floor (a line higher up is a canopy, a balcony or a terrace over the ground); when every line stands higher the
    upper one stays (a hillside). Returns the warning lines (pure)."""
    ground_id = next((lv["id"] for lv in levels if lv.get("order") == 0), None)
    entry = next((e for e in out.get("levels") or [] if e.get("level_id") == ground_id), None)
    if entry is None:
        return []
    floor = float((entry.get("floor_z") or {}).get("value") or 0.0)
    ceil = float((entry.get("ceiling_height") or {}).get("value") or 2.7)
    limit = floor + GROUND_HIGH_SHARE * ceil
    lines = []
    for g in out.get("ground") or []:
        zv = g.get("z") or {}
        if zv.get("value") is None or float(zv["value"]) <= limit:
            continue
        low = sorted((ln for ln in zv.get("lines") or [] if ln.get("z") is not None and float(ln["z"]) <= limit),
                     key=lambda ln: -float(ln["z"]))
        if not low:
            continue
        was = float(zv["value"])
        zv["value"] = round(float(low[0]["z"]), 3)
        zv["note"] = ((zv.get("note") + "; ") if zv.get("note") else "") + \
            f"the line at {was:+.2f} m stands over {limit:+.2f} m (3/4 of the ground floor's ceiling): no terrain"
        lines.append(f"section ground {g.get('side')}: the line at {was:+.2f} m stands over {GROUND_HIGH_SHARE:.2f} of "
                     f"the ground floor's ceiling ({limit:+.2f} m): a canopy, balcony or terrace line; the terrain is "
                     f"the line at {zv['value']:+.2f} m ({low[0].get('entity')})")
    return lines


def _frame_shift(frame: list, base: float) -> Optional[float]:
    """4 Nov 2026: how far the slab-band frame lies from the storey marks' frame: the median of (mark - base) less the
    band z the mark points at, over the section's relative marks, when most of them agree within ``MARK_TOL_M``."""
    if not frame:
        return None
    d = sorted(rel - base - zb for rel, zb in frame)
    med = d[len(d) // 2]
    agree = sum(1 for v in d if abs(v - med) <= MARK_TOL_M)
    return med if agree >= max(2, (len(d) + 1) // 2) else None
