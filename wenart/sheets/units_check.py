"""The unit check of a DXF/DWG before any wall is read (docs/milestone10.md §3.1 item 6; user decision 8 of §9).

What: ``check_units(insunits, regions, file_rel) -> UnitResult``: the drawing unit of a CAD document from what is
drawn, compared with the ``$INSUNITS`` header.

Why: real02's header says millimetres while its geometry is in centimetres (its section's slab lines are 300 units
apart where the level marks read 40.00 and 43.00); read at 1 mm per unit the building was 1 m wide and no wall rule
could fire. A header is used only when what is drawn does not contradict it.

How: five candidate units (mm, cm, m, in, ft) are scored by independent checks; each check decides one unit or
none (``unit: null``: too few samples, or two units fit equally well, e.g. cm and inch for a 15-unit text):

- ``area_labels``: room-area labels (``SALON 46M2``) vs the area they label: the closed outline they sit in alone
  (0.75-1.25 of it) and the sum of a region's labels vs its box (0.35-1.05 of it, when it holds >= 2 labels);
- ``level_marks``: pairs of level marks (``43.00``, ``±0.00``) vs the distance between the levels they point at
  (the apex of the mark triangle under the text), within 15 %;
- ``door_widths``: quarter arcs with a door leaf line from their centre to one end (door swings): radius 0.6-1.2 m;
- ``wall_thickness``: the distance of each long straight stroke to its nearest parallel neighbour (face pairs):
  0.08-0.6 m;
- ``text_height``: the median height of the texts on the drawings: 0.08-0.6 m (only when one unit alone fits);
- ``dimensions``: DIMENSION entities with a printed length vs their measured span, within 15 %.

A check decides the unit with the highest share of passing samples when that share is >= 0.5 and every other unit's
share is lower by >= 0.3. The header is used when no check decides another unit (``dxf_insunits``). When >= 2 checks
agree on another unit and none supports the header, that unit is used (``unit_check``) and ``unit_mismatch`` is
listed. When checks contradict the header without that agreement, the document needs review (``needs_review``). A
header without a unit (``$INSUNITS`` 0) takes the agreed unit of >= 2 checks; otherwise the scale is left to the
dimension texts of the generic core (M7).

Round G1 (30 Nov 2026, B1: five bench drawings read nothing): a weak check deciding a unit the dimensions rule out is
set aside (logged) when two physical checks agree on an allowed unit and one decides it strongly (``set_aside``); a
paper-scale drawing with no dimension or level mark is decided by >= 3 agreeing physical checks, one of them strong
(``scaled_by_physical``); a header that every check with samples contradicts is never kept (``header_contradicted``).
"""
from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass, field
from typing import Optional

from wenart import building as B
from wenart import units as U
from wenart.sheets import titles as T

UNITS = {"mm": 0.001, "cm": 0.01, "m": 1.0, "in": 0.0254, "ft": 0.3048}
INSUNITS_NAME = {1: "in", 2: "ft", 4: "mm", 5: "cm", 6: "m"}
NAME_INSUNITS = {v: k for k, v in INSUNITS_NAME.items()}
DECIDE_SHARE = 0.5
DECIDE_MARGIN = 0.3
RATIO_TOL = 1.15                    # level marks and dimensions: within 15 % (units differ by >= 2.54 x)
ROOM_AREA = (0.75, 1.25)            # label / outline area of the closed outline a label sits in alone
REGION_AREA = (0.35, 1.05)          # sum of a region's labels / its box area
DOOR_RADIUS_M = (0.6, 1.2)
QUARTER_SPAN_DEG = (80.0, 100.0)
LEAF_TOL = 0.08                     # leaf line ends within 8 % of the radius of the arc centre and an arc end
LEAF_LENGTH = (0.85, 1.15)          # leaf length / radius
WALL_M = (0.08, 0.6)
WALL_STROKE_REL = 0.02              # long strokes: >= 2 % of the region diagonal
WALL_OVERLAP = 0.5
TEXT_HEIGHT_M = (0.08, 0.6)
MIN_SAMPLES = {"area_labels": 1, "level_marks": 1, "door_widths": 3, "wall_thickness": 5, "text_height": 3,
               "dimensions": 2}
MARK_REACH = 6.0                    # the mark's apex lies within 6 text heights of the text
# Scaled drawings (real06, 24 Oct 2026): the whole drawing scaled from a plain unit, e.g. drawn in metres and shrunk to
# 1:50 paper size (1 unit = 50 m). Candidates '<base> 1:<n>' = base unit x n; values a plain unit has are left out.
DRAWING_SCALES = (2, 5, 10, 20, 25, 50, 75, 100, 200, 250, 500, 1000)
SCALED_BASES = ("m", "cm", "mm")
PRECISE_CHECKS = ("level_marks", "dimensions", "dimension_texts")
DIM_TEXT_TOL = 1.02                 # a dimension text fits a unit within 2 % (its drawn span is exact)
# Round G1 (B1, 30 Nov 2026): the physical checks (sizes of drawn things) and their use without a precise check
PHYSICAL_CHECKS = ("door_widths", "wall_thickness", "area_labels", "text_height")
PHYSICAL_MIN = 3                    # a scaled unit from physical checks alone: this many fit it (drawing size counts)
CONTRA_SHARE = 0.2                  # a check with at most this share of its samples fitting a unit contradicts it


@dataclass
class Check:
    check: str
    unit: Optional[str]
    score: Optional[float]
    samples: int
    note: Optional[str] = None
    shares: dict = field(default_factory=dict)
    values: list = field(default_factory=list)    # the raw samples in source units (``scaled_unit`` re-scores them)

    def to_json(self) -> dict:
        return {"check": self.check, "unit": self.unit, "score": None if self.score is None else round(self.score, 3),
                "samples": self.samples, "note": self.note}


@dataclass
class UnitResult:
    insunits: Optional[int]
    metres_per_unit: Optional[float]
    method: str                       # dxf_insunits | unit_check | none
    unit: Optional[str]
    checks: list[Check]
    conflict: Optional[str] = None
    review: Optional[str] = None
    warnings: list[str] = field(default_factory=list)
    scaled: Optional[dict] = None     # a scaled drawing: {"unit": "m 1:50", "base": "m", "scale": 50, "inferred": True}

    def to_json(self) -> dict:
        out = {"insunits": self.insunits, "metres_per_unit": self.metres_per_unit, "method": self.method,
               "checks": [c.to_json() for c in self.checks], "conflict": self.conflict}
        if self.scaled:
            out["scaled"] = dict(self.scaled)
        return out


# --------------------------------------------------------------------------
# Decision rule
# --------------------------------------------------------------------------

def _decide(name: str, passed: dict[str, int], samples: int, note: Optional[str] = None) -> Check:
    """One check's unit from per-unit pass counts."""
    if samples < MIN_SAMPLES.get(name, 1):
        return Check(name, None, None, samples, note or f"{samples} sample(s), fewer than {MIN_SAMPLES.get(name, 1)}")
    shares = {u: passed.get(u, 0) / samples for u in UNITS}
    best = max(UNITS, key=lambda u: (shares[u], -list(UNITS).index(u)))
    others = [shares[u] for u in UNITS if u != best]
    if shares[best] >= DECIDE_SHARE and all(s <= shares[best] - DECIDE_MARGIN for s in others):
        return Check(name, best, shares[best], samples, note, shares)
    fitting = [u for u in UNITS if shares[u] >= DECIDE_SHARE]
    why = (f"{' and '.join(fitting)} fit equally well" if len(fitting) > 1 else
           f"no unit fits {DECIDE_SHARE:.0%} of the samples")
    return Check(name, None, shares[best], samples, (note + "; " if note else "") + why, shares)


def _with_values(check: Check, values: list) -> Check:
    check.values = list(values)
    return check


def _in(v: float, lo_hi: tuple[float, float]) -> bool:
    return lo_hi[0] <= v <= lo_hi[1]


def _ratio_ok(mpu: float, unit_m: float) -> bool:
    return mpu > 0 and abs(math.log(mpu / unit_m)) <= math.log(RATIO_TOL)


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

def area_label_texts(texts) -> list[tuple[object, float]]:
    """(text, m²) of the room-area labels among ``texts`` (titles such as ``ZEMİN KAT PLANI BRÜT 92M2`` excluded)."""
    out = []
    for t in texts:
        if T.class_of(t.text) is not None or T.level_of(t.text) is not None:
            continue
        _, area = B.parse_area_label(t.text)
        if area is not None and area > 0:
            out.append((t, float(area)))
    return out


def _polygon_area(pts) -> float:
    a = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        a += x0 * y1 - x1 * y0
    return abs(a) / 2.0


def _point_in_polygon(p, pts) -> bool:
    x, y = p
    inside = False
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        if (y0 > y) != (y1 > y):
            xi = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if xi > x:
                inside = not inside
    return inside


def check_area_labels(regions) -> Check:
    samples: list[tuple[str, float, float]] = []      # (kind, label m², area in units²)
    for r in regions:
        labels = area_label_texts(r.texts)
        if not labels:
            continue
        outlines = []
        for st in r.strokes():
            if st.closed and len(st.pts) >= 3 and st.fill is None:
                a = _polygon_area(list(st.pts))
                if a > 0:
                    outlines.append((a, list(st.pts)))
        for t, m2 in labels:
            holders = [o for o in outlines if _point_in_polygon(t.point, o[1])]
            if not holders:
                continue
            area, pts = min(holders, key=lambda o: o[0])
            if sum(1 for t2, _ in labels if _point_in_polygon(t2.point, pts)) == 1:
                samples.append(("room", m2, area))
        if len(labels) >= 2:
            b = r.geometry_box
            area = (b[2] - b[0]) * (b[3] - b[1])
            if area > 0:
                samples.append(("region", sum(m2 for _, m2 in labels), area))
    passed = {u: 0 for u in UNITS}
    for kind, m2, area in samples:
        for u, f in UNITS.items():
            ratio = m2 / (area * f * f)
            if _in(ratio, ROOM_AREA if kind == "room" else REGION_AREA):
                passed[u] += 1
    rooms = sum(1 for s in samples if s[0] == "room")
    note = f"{rooms} labels alone in a closed outline, {len(samples) - rooms} regions with >= 2 labels"
    return _with_values(_decide("area_labels", passed, len(samples), note), samples)


def _straight(st) -> Optional[tuple[tuple[float, float], tuple[float, float]]]:
    if st.arc is not None or len(st.pts) < 2:
        return None
    a, b = st.pts[0], st.pts[-1]
    length = math.dist(a, b)
    if length <= 0:
        return None
    if len(st.pts) > 2:
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        if any(abs((p[0] - a[0]) * uy - (p[1] - a[1]) * ux) > 1e-3 * length for p in st.pts[1:-1]):
            return None
    return a, b


def segments(strokes) -> list[tuple[tuple[float, float], tuple[float, float], object]]:
    """Straight pieces of the strokes: open straight strokes, and each edge of polylines and closed outlines."""
    out = []
    for st in strokes:
        if st.arc is not None or len(st.pts) < 2:
            continue
        s = _straight(st)
        if s is not None and not st.closed:
            out.append((s[0], s[1], st))
            continue
        pts = list(st.pts) + ([st.pts[0]] if st.closed else [])
        for a, b in zip(pts, pts[1:]):
            if a != b:
                out.append((a, b, st))
    return out


def mark_records(texts) -> list[tuple[object, dict]]:
    """(text, mark record) of the level-mark texts (Milestone 12, B10: ``wenart.levels.marks.read_mark`` with bare
    values allowed, since the caller only keeps a mark whose symbol ``mark_point`` finds: ``43.00``, ``+3.00``,
    ``±0.00``, ``-3,00``, ``+-0.00``, ``KOT: +0.15``, ``T.Z. -0.45``, ``±0.00 = 43.00``)."""
    from wenart.levels import marks as LM

    out = []
    for t in texts:
        rec = LM.read_mark(t.text, bare=True)
        if rec is not None:
            out.append((t, rec))
    return out


def mark_texts(texts) -> list[tuple[object, float]]:
    """(text, value in metres) of level-mark texts (``mark_records``): the relative value of a relative mark (a
    pair ``±0.00 = 43.00`` gives 0.0), else the printed absolute level."""
    return [(t, rec["value"]) for t, rec in mark_records(texts)]


def mark_point(t, segs) -> Optional[tuple[float, float, str]]:
    """The point a level mark points at: the apex of the mark triangle (two short sloped strokes meeting at their
    lowest point) below the text within ``MARK_REACH`` text heights; else the nearest horizontal line below it
    whose x-range holds the text. (x, y, how) or None."""
    h = max(t.height, 1e-9)
    px, py = t.point
    ends: dict[tuple, list] = {}
    for a, b, st in segs:
        length = math.dist(a, b)
        if length > 4 * h or length <= 0:
            continue
        ang = abs(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))) % 180.0
        if not (20.0 <= ang <= 70.0 or 110.0 <= ang <= 160.0):
            continue
        low, high = (a, b) if a[1] <= b[1] else (b, a)
        ends.setdefault((round(low[0] / (h * 0.02)), round(low[1] / (h * 0.02))), []).append((low, high))
    best = None
    for key, pairs in ends.items():
        if len(pairs) < 2:
            continue
        lows = [p[0] for p in pairs]
        highs = [p[1] for p in pairs]
        if not (any(hh[0] < lows[0][0] for hh in highs) and any(hh[0] > lows[0][0] for hh in highs)):
            continue                                # one stroke goes up-left, the other up-right: a V
        ax, ay = lows[0]
        if ay > py or py - ay > MARK_REACH * h or abs(ax - px) > MARK_REACH * h:
            continue
        d = math.hypot(ax - px, ay - py)
        if best is None or d < best[0]:
            best = (d, ax, ay)
    if best is not None:
        return best[1], best[2], "triangle"
    lines = []
    for a, b, st in segs:
        if abs(a[1] - b[1]) > 1e-6 * max(1.0, abs(a[1])) or a[1] > py or py - a[1] > 3 * h:
            continue
        if min(a[0], b[0]) - 2 * h <= px <= max(a[0], b[0]) + 2 * h:
            lines.append((py - a[1], a[1]))
    if lines:
        return px, min(lines)[1], "line"
    return None


def check_level_marks(regions) -> tuple[Check, list[dict]]:
    pairs = []
    found = []
    for r in regions:
        marks = mark_texts(r.texts)
        if len(marks) < 2:
            continue
        segs = segments(r.strokes())
        pts = []
        for t, value in marks:
            mp = mark_point(t, segs)
            if mp is not None:
                pts.append((t, value, mp))
                found.append({"region": r.id, "text": t.text, "entity": t.id, "value": value, "y": mp[1],
                              "how": mp[2]})
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                dv = abs(pts[i][1] - pts[j][1])
                dy = abs(pts[i][2][1] - pts[j][2][1])
                if dv > 0 and dy > 0:
                    pairs.append(dv / dy)
    passed = {u: sum(1 for m in pairs if _ratio_ok(m, f)) for u, f in UNITS.items()}
    note = (f"{len(pairs)} mark pair(s): " + ", ".join(f"{m:.4g} m/unit" for m in pairs[:4])) if pairs else None
    return _with_values(_decide("level_marks", passed, len(pairs), note), pairs), found


def door_arcs(strokes) -> list[float]:
    """Radii (source units) of door swings: quarter arcs with a straight leaf from the arc centre to one arc end."""
    arcs = []
    lines = []
    for st in strokes:
        if st.arc is not None and st.kind == "arc":
            span = (st.arc["end_deg"] - st.arc["start_deg"]) % 360.0
            if _in(span, QUARTER_SPAN_DEG):
                arcs.append(st)
        elif st.arc is None and len(st.pts) >= 2:
            lines.append(st)
    arcs = [a for a in arcs if a.arc["radius"] > 0]
    if not arcs:
        return []
    cell = max(LEAF_TOL * a.arc["radius"] for a in arcs) or 1.0
    grid: dict[tuple, list] = {}
    for a, b, st in segments(lines):
        for p, q in ((a, b), (b, a)):
            grid.setdefault((int(p[0] // cell), int(p[1] // cell)), []).append((p, q))
    radii = []
    for st in arcs:
        c = st.arc["center"]
        r = st.arc["radius"]
        tol = LEAF_TOL * r
        ends = (st.pts[0], st.pts[-1])
        gx, gy = int(c[0] // cell), int(c[1] // cell)
        hit = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for p, q in grid.get((gx + dx, gy + dy), []):
                    if not _in(math.dist(p, q) / r, LEAF_LENGTH):
                        continue
                    if math.dist(p, c) <= tol and any(math.dist(q, e) <= tol for e in ends):
                        hit = True
                        break
                if hit:
                    break
            if hit:
                break
        if hit:
            radii.append(r)
    return radii


def check_door_widths(regions) -> Check:
    radii = [r for reg in regions for r in door_arcs(reg.strokes())]
    passed = {u: sum(1 for r in radii if _in(r * f, DOOR_RADIUS_M)) for u, f in UNITS.items()}
    note = f"median door radius {statistics.median(radii):.4g} units" if radii else None
    return _with_values(_decide("door_widths", passed, len(radii), note), radii)


def face_pair_distances(strokes, diag: float) -> list[float]:
    """Distance of each long straight stroke to its nearest parallel neighbour that overlaps it by >= 50 %."""
    segs = []
    for a, b, _ in segments(strokes):
        length = math.dist(a, b)
        if length < WALL_STROKE_REL * diag:
            continue
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0
        segs.append((ang, a, b, length))
    by_bucket: dict[int, list] = {}
    for s in segs:
        by_bucket.setdefault(int(round(s[0])) % 180, []).append(s)
    out = []
    reach = 0.05 * diag
    for bucket, items in by_bucket.items():
        t = math.radians(bucket)
        ux, uy = math.cos(t), math.sin(t)
        proj = []
        for ang, a, b, length in items:
            o = -a[0] * uy + a[1] * ux
            t0, t1 = sorted((a[0] * ux + a[1] * uy, b[0] * ux + b[1] * uy))
            proj.append((o, t0, t1))
        proj.sort()
        for i, (o, t0, t1) in enumerate(proj):
            for j in range(i + 1, len(proj)):
                o2, s0, s1 = proj[j]
                d = o2 - o
                if d > reach:
                    break
                if d <= 1e-9 * max(1.0, abs(o)):
                    continue
                overlap = min(t1, s1) - max(t0, s0)
                if overlap >= WALL_OVERLAP * min(t1 - t0, s1 - s0):
                    out.append(d)
                    break
    return out


def check_wall_thickness(regions) -> Check:
    ds = []
    for r in regions:
        b = r.geometry_box
        diag = math.hypot(b[2] - b[0], b[3] - b[1])
        ds.extend(face_pair_distances(r.strokes(), diag))
    passed = {u: sum(1 for d in ds if _in(d * f, WALL_M)) for u, f in UNITS.items()}
    note = f"median face-pair distance {statistics.median(ds):.4g} units" if ds else None
    return _with_values(_decide("wall_thickness", passed, len(ds), note), ds)


def check_text_height(regions) -> Check:
    hs = [t.height for r in regions for t in r.texts
          if t.height > 0 and T.class_of(t.text) is None and T.level_of(t.text) is None]
    if len(hs) < MIN_SAMPLES["text_height"]:
        return Check("text_height", None, None, len(hs), f"{len(hs)} text(s)", values=hs)
    median = statistics.median(hs)
    fitting = [u for u, f in UNITS.items() if _in(median * f, TEXT_HEIGHT_M)]
    note = f"median text height {median:.4g} units"
    if len(fitting) == 1:
        return Check("text_height", fitting[0], 1.0, len(hs), note, values=hs)
    return Check("text_height", None, None, len(hs),
                 note + ("; " + " and ".join(fitting) + " fit equally well" if fitting else "; no unit fits"),
                 values=hs)


BARE_INT_RE = re.compile(r"^\d{2,5}$")
BARE_INT_UNITS = (0.01, 0.001)       # a bare whole-number dimension text in cm or mm


def check_dimensions(regions) -> Check:
    """DIMENSION entities: the printed length (the text override, or, 21 Nov 2026, the measurement as the drawing
    prints it, ``DimensionPrim.printed``) over the drawn span. A dimension printing its own measurement as a bare whole
    number says the drawing unit is the dimension's text unit, cm or mm (never m): the check fits both and decides
    neither (``dimension_unit`` lets the physical checks choose)."""
    ratios, bare = [], []
    for r in regions:
        for e in r.ents:
            d = e.dim
            text = (d.text or getattr(d, "printed", None)) if d is not None else None
            if d is None or not text or d.measured_units <= 0:
                continue
            length = U.parse_length(text)
            if length is not None and length.metres > 0:
                ratios.append(length.metres / d.measured_units)
                bare.append(bool(BARE_INT_RE.match(text.strip())))
    # 2 Nov 2026 (real13): a bare whole number ("315") is read as metres by parse_length, but plans write centimetres
    # (Turkish, German, French) or millimetres that way; such a text says the drawing is in its unit, cm or mm, never m
    passed = {u: sum(1 for m, b in zip(ratios, bare)
                     if (any(_ratio_ok(m * k, f) for k in BARE_INT_UNITS) if b else _ratio_ok(m, f)))
              for u, f in UNITS.items()}
    return _with_values(_decide("dimensions", passed, len(ratios)), ratios)


def check_dimension_texts(regions) -> Check:
    """Dimension texts with their dimension line in each drawing region (the generic core's ``find_dimensions``, which
    reads bare integers in the one plausible metric unit): printed length / measured span. Scaled drawings only."""
    from wenart.ingest.generic import scale as SC
    from wenart.ingest.generic.model import GenericPage
    from wenart.sheets.model import top_entity

    ratios = []
    for r in regions:
        page = r.sheet.generic_page
        ids = {t.id for t in r.texts}
        if page is None or not ids:
            continue
        runs = [t for t in page.texts if (top_entity(t.id) if t.id.startswith("MTEXT:") else t.id) in ids]
        sub = GenericPage(file=page.file, page=page.page, source_kind=page.source_kind, units=page.units,
                          units_to_m=None, size=page.size, strokes=r.strokes(), texts=runs)
        ratios.extend(d.ratio for d in SC.find_dimensions(sub)
                      if d.how != "dimension_entity" and d.measured_units > 0 and d.length.metres > 0)
    note = (f"{len(ratios)} dimension text(s) with a dimension line, median {statistics.median(ratios):.4g} m/unit"
            if ratios else "no dimension text with a dimension line")
    return Check("dimension_texts", None, None, len(ratios), note, values=ratios)


def scaled_units() -> dict[str, float]:
    """The scaled candidate units, '<base> 1:<n>' -> metres per unit (a value a plain unit or an earlier candidate
    has is left out: cm 1:100 is m)."""
    out: dict[str, float] = {}
    seen = {round(math.log10(f), 6) for f in UNITS.values()}
    for n in DRAWING_SCALES:
        for base in SCALED_BASES:
            mpu = UNITS[base] * n
            key = round(math.log10(mpu), 6)
            if key not in seen:
                seen.add(key)
                out[f"{base} 1:{n}"] = mpu
    return out


def share_at(check: Check, mpu: float) -> Optional[float]:
    """The share of a check's samples that fit ``mpu`` metres per unit (text height: 1 or 0 for its median); None
    without samples."""
    vals = check.values
    if not vals:
        return None
    name = check.check
    if name == "text_height":
        return 1.0 if _in(statistics.median(vals) * mpu, TEXT_HEIGHT_M) else 0.0
    if name in ("level_marks", "dimensions"):
        ok = sum(1 for m in vals if _ratio_ok(m, mpu))
    elif name == "dimension_texts":
        ok = sum(1 for m in vals if m > 0 and abs(math.log(m / mpu)) <= math.log(DIM_TEXT_TOL))
    elif name == "door_widths":
        ok = sum(1 for r in vals if _in(r * mpu, DOOR_RADIUS_M))
    elif name == "wall_thickness":
        ok = sum(1 for d in vals if _in(d * mpu, WALL_M))
    elif name == "area_labels":
        ok = sum(1 for kind, m2, area in vals
                 if area > 0 and _in(m2 / (area * mpu * mpu), ROOM_AREA if kind == "room" else REGION_AREA))
    else:
        return None
    return ok / len(vals)


def _decide_scaled(check: Check, cands: dict[str, float]) -> Optional[str]:
    """A check's scaled unit: the one candidate with the most fitting samples (>= 50 %) when every candidate outside
    twice its tolerance has >= 0.3 less and no candidate within it fits too. G1 review (1 Dec 2026, B1: door swings fit
    1:20 and 1:25 alike, 1:200 and 1:250 alike, and the first in the table won): two candidates the check cannot tell
    apart that both fit, or a tie, decide nothing."""
    if check.samples < max(MIN_SAMPLES.get(check.check, 2), 2):
        return None
    shares = {u: share_at(check, v) or 0.0 for u, v in cands.items()}
    top = max(shares.values())
    best_of = [u for u in cands if shares[u] == top]
    if top < DECIDE_SHARE or len(best_of) != 1:
        return None                                     # nothing fits, or a tie (never the table's order)
    best = best_of[0]
    tol = math.log(DIM_TEXT_TOL if check.check == "dimension_texts" else RATIO_TOL)
    for u, v in cands.items():
        if u == best:
            continue
        if abs(math.log(v / cands[best])) <= 2 * tol:
            if shares[u] >= DECIDE_SHARE:
                return None                             # a near candidate fits as well: the check cannot tell them
        elif shares[u] > top - DECIDE_MARGIN:
            return None
    return best


def scaled_by_physical(checks: list[Check], drawings=None) -> Optional[tuple[str, float, list[Check]]]:
    """Round G1 (B1, 30 Nov 2026; the bench: three paper-scale drawings, 1 unit = 50 m, read nothing: no dimension or
    level mark to give a precise check): a scaled unit decided by the physical checks alone. A physical check with
    ``STRONG_SAMPLES`` or more samples (door swings, wall pairs, area labels) decides one scaled candidate
    (``_decide_scaled``: >= 50 % of its samples fit, every candidate outside the tolerance band has >= 0.3 less and
    none inside it fits too), no
    other physical check decides another one, and >= ``PHYSICAL_MIN`` physical checks fit it in all (the deciding ones,
    every other physical check with >= 50 % of its samples fitting, the text height's median, the median drawing
    region's size: ``drawing_size_fit``); a physical check with ``STRONG_SAMPLES`` samples of which at most
    ``CONTRA_SHARE`` fit vetoes it. (unit, metres per unit, supporting checks) or None."""
    cands = scaled_units()
    decided: dict[str, list[Check]] = {}
    for c in checks:
        if c.check in PHYSICAL_CHECKS and c.check != "text_height" and c.samples >= STRONG_SAMPLES:
            unit = _decide_scaled(c, cands)
            if unit is not None:
                decided.setdefault(unit, []).append(c)
    if len(decided) != 1:
        return None
    unit, support = next(iter(decided.items()))
    mpu = cands[unit]
    support = list(support)
    for c in checks:
        if c in support or c.check not in PHYSICAL_CHECKS or c.samples < MIN_SAMPLES.get(c.check, 1):
            continue
        share = share_at(c, mpu)
        if share is None:
            continue
        if share >= DECIDE_SHARE:
            support.append(c)
        elif c.samples >= STRONG_SAMPLES and c.check != "text_height" and share <= CONTRA_SHARE:
            return None                                 # a strong physical check contradicts it
    fits = len(support)
    if drawings is not None:
        sides = [max(r.geometry_box[2] - r.geometry_box[0], r.geometry_box[3] - r.geometry_box[1]) for r in drawings
                 if len(getattr(r, "ents", []) or []) >= DRAWING_MIN_ENTS]
        if len(sides) >= 2:
            if _in(statistics.median(sides) * mpu, DRAWING_SIDE_M):
                fits += 1
                support.append(Check("drawing_size", unit, 1.0, len(sides),
                                     f"median drawing side {statistics.median(sides) * mpu:.1f} m"))
            else:
                return None                             # a drawing no building's size at that scale
    if fits < PHYSICAL_MIN:
        return None
    return unit, mpu, support


def scaled_unit(checks: list[Check], drawings=None) -> Optional[tuple[str, float, list[Check]]]:
    """A drawing scaled as a whole: the scaled unit that a precise check (level marks, dimensions, dimension texts)
    decides, with no precise check deciding another one, and that >= 2 checks support in all (the deciding ones plus
    every other check with >= 50 % of its samples fitting). (unit, metres per unit, supporting checks) or None. Round
    G1: with no precise check deciding any scaled unit, the physical checks may decide one (``scaled_by_physical``)."""
    cands = scaled_units()
    decided: dict[str, list[Check]] = {}
    for c in checks:
        if c.check in PRECISE_CHECKS:
            unit = _decide_scaled(c, cands)
            if unit is not None:
                decided.setdefault(unit, []).append(c)
    if not decided:
        # G1 review (1 Dec 2026, B1): the physical checks decide only a drawing with no precise sample at all (no level
        # mark, no dimension, no dimension text: UL605); precise samples that decide nothing (two dimension texts that
        # disagree) leave the drawing undecided, never to the door swings
        if any(c.samples > 0 for c in checks if c.check in PRECISE_CHECKS):
            return None
        return scaled_by_physical(checks, drawings)
    if len(decided) != 1:
        return None
    unit, support = next(iter(decided.items()))
    mpu = cands[unit]
    for c in checks:
        if c in support or c.samples < MIN_SAMPLES.get(c.check, 1):
            continue
        share = share_at(c, mpu)
        if share is not None and share >= DECIDE_SHARE:
            support.append(c)
    if len(support) < 2:
        return None
    return unit, mpu, support


def _use_scaled(result: UnitResult, drawings, file_rel: str) -> bool:
    """When no plain unit holds: try the scaled units (``scaled_unit``, with the dimension texts as one more check).
    Sets the result (``unit_check``, ``scaled`` marked inferred) and returns True when one is found."""
    checks = result.checks + [check_dimension_texts(drawings)]
    found = scaled_unit(checks, drawings)
    if found is None:
        return False
    unit, mpu, support = found
    base, n = unit.split(" 1:")
    for c in support:
        if c.check != "drawing_size":
            c.unit, c.score = unit, share_at(c, mpu)
    result.checks = checks
    result.unit, result.metres_per_unit, result.method, result.review = unit, mpu, "unit_check", None
    result.scaled = {"unit": unit, "base": base, "scale": int(n), "inferred": True}
    names = ", ".join(f"{c.check} {(share_at(c, mpu) if c.check != 'drawing_size' else c.score) or 0:.0%}"
                      for c in support)
    physical = not any(c.check in PRECISE_CHECKS for c in support)
    if physical:
        # round G1 (B1): decided by the physical checks alone (no dimension or level mark): recorded as such
        result.scaled["by"] = "physical_checks"
        result.checks = checks + [c for c in support if c.check == "drawing_size"]
    header = INSUNITS_NAME.get(int(result.insunits)) if result.insunits is not None else None
    text = (f"the drawing is scaled: drawn in {base} at 1:{n} ({mpu:g} m per unit), inferred from {len(support)} "
            f"agreeing checks ({names})" + (" with no dimension or level mark to measure (physical checks alone)"
                                            if physical else "") + "; no plain unit fits")
    if header is not None:
        result.conflict = f"$INSUNITS {result.insunits} says {header}, but {text}: {mpu:g} m per unit used"
    else:
        result.warnings.append(f"{file_rel}: $INSUNITS {result.insunits} names no unit; {text}")
    return True


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

DRAWING_SIDE_M = (4.0, 300.0)       # the median drawing region's longer side is a building's or a site's size
DRAWING_MIN_ENTS = 50                # ... over the regions with this many entities (not a title box or a stamp)
TIE_MIN = 3                          # a tie-break unit fits at least this many checks ...
TIE_MARGIN = 2                       # ... this many more than any other decided unit, and more than any other unit
STRONG_SHARE = 0.9                   # 3 Nov 2026: ... or as many as a unit no check decides, when a check decides it
STRONG_SAMPLES = 20                  # ... with this share of at least this many samples


def drawing_size_fit(drawings) -> set:
    """The units at which the median drawing region's longer side is a building's or a site's size."""
    sides = [max(r.geometry_box[2] - r.geometry_box[0], r.geometry_box[3] - r.geometry_box[1]) for r in drawings
             if len(getattr(r, "ents", []) or []) >= DRAWING_MIN_ENTS]
    if len(sides) < 2:
        return set()
    med = statistics.median(sides)
    return {u for u, f in UNITS.items() if _in(med * f, DRAWING_SIDE_M)}


def tie_break(checks: list[Check], drawings) -> Optional[tuple[str, dict]]:
    """2 Nov 2026 (real13: no unit in the header, the level marks said cm from 26471 mark pairs, the dimensions m from
    19 bare-number texts): the units each check finds plausible (its decided unit and every unit passing
    ``DECIDE_SHARE`` of its samples; the text height's fitting units; the median drawing size) are counted; a decided
    unit fitting ``TIE_MIN`` checks, ``TIE_MARGIN`` more than any other decided unit and more than any other unit is
    used. ``(unit, {check: units})`` or None."""
    fits: dict[str, set] = {}
    for c in checks:
        f = {u for u, v in (c.shares or {}).items() if v >= DECIDE_SHARE}
        if c.unit:
            f.add(c.unit)
        if c.check == "text_height" and not c.unit and len(c.values) >= MIN_SAMPLES["text_height"]:
            med = statistics.median(c.values)
            f = {u for u, k in UNITS.items() if _in(med * k, TEXT_HEIGHT_M)}
        if f:
            fits[c.check] = f
    size = drawing_size_fit(drawings)
    if size:
        fits["drawing_size"] = size
    score = {u: sum(1 for f in fits.values() if u in f) for u in UNITS}
    decided = {c.unit for c in checks if c.unit}
    if not decided:
        return None
    best = max(decided, key=lambda u: (score[u], -list(UNITS).index(u)))
    # 3 Nov 2026 (real20: no unit in the header; the door widths say cm from 47 swings (share 0.98); the text height,
    # the drawing size and a wall thickness share of 0.55 fit inches as well): a unit a check decides strongly
    # (``STRONG_SHARE`` of ``STRONG_SAMPLES`` or more) wins a tie with a unit no check decides
    strong = any(c.unit == best and (c.shares or {}).get(best, 0.0) >= STRONG_SHARE and c.samples >= STRONG_SAMPLES
                 for c in checks)
    if score[best] < TIE_MIN or any(score[u] + TIE_MARGIN > score[best] for u in decided - {best}) \
            or any(score[u] > score[best] or (score[u] == score[best] and (u in decided or not strong))
                   for u in UNITS if u != best):
        return None
    return best, fits


def fitting_units(check: Check) -> set:
    """The units a check finds plausible: its decided unit and every unit passing ``DECIDE_SHARE`` of its samples (the
    text height: the units its median fits)."""
    f = {u for u, v in (check.shares or {}).items() if v >= DECIDE_SHARE}
    if check.unit:
        f.add(check.unit)
    if check.check == "text_height" and not check.unit and len(check.values) >= MIN_SAMPLES["text_height"]:
        med = statistics.median(check.values)
        f = {u for u, k in UNITS.items() if _in(med * k, TEXT_HEIGHT_M)}
    return f


def dimension_unit(checks: list[Check]) -> Optional[tuple[str, list[Check], list[Check]]]:
    """21 Nov 2026 (dataset bench: 21 cm drawings, 15 with no unit header and 6 with a mm header, whose DIMENSIONs
    print their own measurement as bare whole numbers): the dimensions narrow the unit to the few they fit (cm or mm);
    the physical checks choose among them. A unit is used when a check decides it, >= 2 checks fit it alone among the
    dimensions' units, and no check fits another of them alone or decides a unit the dimensions rule out (then the
    sources disagree and nothing is chosen here). ``(unit, choosing checks, dimension checks)`` or None."""
    dims = [c for c in checks if c.check == "dimensions" and c.samples >= MIN_SAMPLES["dimensions"]]
    if not dims:
        return None
    allowed = set(UNITS)
    for c in dims:
        allowed &= fitting_units(c)
    if len(allowed) < 2:
        return None                                     # none, or one the check decides on its own
    alone: dict[str, list[Check]] = {}
    ruled_out = []
    for c in checks:
        if c in dims or c.samples < MIN_SAMPLES.get(c.check, 1):
            continue
        if c.unit and c.unit not in allowed:
            ruled_out.append(c)                         # a check decides a unit the dimensions rule out
            continue
        fit = fitting_units(c) & allowed
        if len(fit) == 1:
            alone.setdefault(next(iter(fit)), []).append(c)
    if len(alone) != 1:
        return None
    unit, choosing = next(iter(alone.items()))
    if len(choosing) < 2 or not any(c.unit == unit for c in choosing):
        return None
    if ruled_out and not set_aside(ruled_out, choosing, unit):
        return None                                     # the sources disagree: no guess
    return unit, choosing, dims


def weak_check(c: Check) -> bool:
    """Round G1 (B1): a check too weak to veto: the text height (one median of every text, tags and titles alike), or
    a non-precise check with fewer than ``STRONG_SAMPLES`` samples or less than ``STRONG_SHARE`` of them fitting its
    unit. A precise check (level marks, dimensions, dimension texts) is never weak."""
    if c.check in PRECISE_CHECKS:
        return False
    if c.check == "text_height":
        return True
    return c.samples < STRONG_SAMPLES or (c.shares or {}).get(c.unit, 0.0) < STRONG_SHARE


def set_aside(ruled_out: list[Check], choosing: list[Check], unit: str) -> bool:
    """Round G1 (B1, 30 Nov 2026; the bench's swiss-b3306 and b18207 read nothing: the door swings said cm from 69 and
    28 swings, the wall pairs fit cm alone among the dimensions' cm and mm, but the text height's median (the 9 cm door
    tags) or 4 area labels said inch, which the dimensions rule out): checks deciding a unit the dimensions rule out
    are set aside (logged) when every one of them is weak (``weak_check``) and the choosing side has two or more
    physical checks, one of them deciding ``unit`` strongly (``STRONG_SHARE`` of ``STRONG_SAMPLES`` or more samples)."""
    physical = [c for c in choosing if c.check in PHYSICAL_CHECKS]
    strong = [c for c in physical if c.unit == unit and c.check != "text_height" and c.samples >= STRONG_SAMPLES
              and (c.shares or {}).get(unit, 0.0) >= STRONG_SHARE]
    return len(physical) >= 2 and bool(strong) and all(weak_check(c) for c in ruled_out)


def header_contradicted(checks: list[Check], header: str) -> list[Check]:
    """Round G1 (B1): the checks contradicting a header unit when every check with samples does (each has at most
    ``CONTRA_SHARE`` of its samples fitting it; the text height: its median fits no unit's range), at least two of them
    and one with ``STRONG_SAMPLES`` or more samples, and no precise check (level marks, dimensions, dimension texts) has
    samples; else []. With precise samples the header stays as before: the hard gate of round G1 (real08 and real12,
    whose headers every check contradicts, are read at their dimension texts' scale; their unit decision must not
    change)."""
    sampled = [c for c in checks if c.samples >= MIN_SAMPLES.get(c.check, 1) and c.values]
    if any(c.check in PRECISE_CHECKS for c in sampled):
        return []
    mpu = UNITS[header]
    shares = [(c, share_at(c, mpu)) for c in sampled]
    shares = [(c, s) for c, s in shares if s is not None]
    if len(shares) < 2 or not any(c.samples >= STRONG_SAMPLES for c, _s in shares):
        return []
    if all(s <= CONTRA_SHARE for _c, s in shares):
        return [c for c, _s in shares]
    return []


def dimension_disagreement(checks: list[Check]) -> Optional[str]:
    """When the dimensions print bare whole numbers (cm or mm) but the physical checks do not agree on one of them:
    what each check says, for the report (the unit is then never chosen from the dimensions: no guess)."""
    dims = [c for c in checks if c.check == "dimensions" and c.samples >= MIN_SAMPLES["dimensions"]]
    if not dims:
        return None
    allowed = set.intersection(*(fitting_units(c) for c in dims))
    if len(allowed) < 2:
        return None
    says = [f"{c.check} {c.unit or ' or '.join(sorted(fitting_units(c))) or 'nothing'}" for c in checks
            if c not in dims and c.samples >= MIN_SAMPLES.get(c.check, 1) and (c.unit or fitting_units(c))]
    return (f"the {dims[0].samples} dimension(s) print their lengths in {' or '.join(sorted(allowed))}, but the checks "
            f"do not agree on one of them ({'; '.join(says) or 'no check decides'}): no unit chosen from them")


def check_units(insunits: Optional[int], regions, file_rel: str) -> UnitResult:
    """The unit of one CAD document from its drawing regions (strays excluded)."""
    drawings = [r for r in regions if r.kind == "drawing"]
    marks_check, _ = check_level_marks(drawings)
    checks = [check_area_labels(drawings), marks_check, check_door_widths(drawings),
              check_wall_thickness(drawings), check_text_height(drawings), check_dimensions(drawings)]
    header = INSUNITS_NAME.get(int(insunits)) if insunits is not None else None
    found = dimension_unit(checks)
    note = None if found is not None else dimension_disagreement(checks)
    if found is not None and found[0] != header:
        unit, choosing, dims = found
        result = UnitResult(insunits=insunits, metres_per_unit=UNITS[unit], method="unit_check", unit=unit,
                            checks=checks)
        allowed_set = set.intersection(*(fitting_units(c) for c in dims))
        allowed = " or ".join(sorted(allowed_set, key=lambda u: UNITS[u]))
        text = (f"the {dims[0].samples} dimension(s) print their lengths in {allowed} and "
                f"{', '.join(c.check for c in choosing)} agree on {unit}")
        aside = [c for c in checks if c not in dims and c.unit and c.unit not in allowed_set
                 and c.samples >= MIN_SAMPLES.get(c.check, 1)]
        if aside:
            # round G1 (B1): the weak checks the dimensions contradict, set aside (never silently)
            text += (" (set aside as weak checks the dimensions contradict: "
                     + ", ".join(f"{c.check} says {c.unit} from {c.samples} sample(s)" for c in aside) + ")")
        if header is not None:
            result.conflict = f"$INSUNITS {insunits} says {header}, but {text}: {unit} used"
        else:
            result.warnings.append(f"{file_rel}: $INSUNITS {insunits} names no unit; {text}: {unit} used")
        return result
    decided = [c for c in checks if c.unit is not None]
    support = [c for c in decided if c.unit == header]
    against = [c for c in decided if c.unit != header]
    votes: dict[str, list[Check]] = {}
    for c in against:
        votes.setdefault(c.unit, []).append(c)
    top = max(votes.items(), key=lambda kv: len(kv[1]), default=(None, []))
    result = UnitResult(insunits=insunits, metres_per_unit=UNITS.get(header) if header else None,
                        method="dxf_insunits" if header else "none", unit=header, checks=checks)
    if note:
        result.warnings.append(f"{file_rel}: {note}")
    names = lambda cs: ", ".join(c.check for c in cs)  # noqa: E731 - a short local formatter
    if header is not None and not against:
        if not support:
            if _use_scaled(result, drawings, file_rel):
                return result
            contra = header_contradicted(checks, header)
            if contra:
                # round G1 (B1, 30 Nov 2026; the bench's swiss-b5490: $INSUNITS mm on a paper-scale drawing, every
                # check failing at mm): a header that every check with samples contradicts is never kept
                result.review = (f"{file_rel}: unit check: $INSUNITS {insunits} says {header}, but every check with "
                                 f"samples contradicts it (" + ", ".join(
                                     f"{c.check} {share_at(c, UNITS[header]):.0%} of {c.samples} fit {header}"
                                     for c in contra) + "); no unit decided")
                result.metres_per_unit, result.method, result.unit = None, "none", None
                result.warnings.append(result.review)
                return result
            result.warnings.append(f"{file_rel}: no unit check could decide (too few samples); $INSUNITS "
                                   f"{insunits} ({header}) used")
        return result
    if len(top[1]) >= 2 and not support and len(votes) == 1:
        unit = top[0]
        result.unit, result.metres_per_unit, result.method = unit, UNITS[unit], "unit_check"
        if header is not None:
            result.conflict = (f"$INSUNITS {insunits} says {header}, but {len(top[1])} independent checks "
                               f"({names(top[1])}) agree on {unit} and none supports {header}: {unit} used")
        else:
            result.warnings.append(f"{file_rel}: $INSUNITS {insunits} names no unit; {len(top[1])} checks "
                                   f"({names(top[1])}) agree on {unit}: {unit} used")
        return result
    if not decided and _use_scaled(result, drawings, file_rel):
        return result
    if header is None:
        tie = tie_break(checks, drawings)
        if tie is not None:
            unit, fits = tie
            result.unit, result.metres_per_unit, result.method = unit, UNITS[unit], "unit_check"
            result.warnings.append(f"{file_rel}: $INSUNITS {insunits} names no unit and the checks do not agree on one "
                                   f"({names(decided)}); {unit} fits most checks ("
                                   + ", ".join(k for k, f in fits.items() if unit in f) + "): " + unit + " used")
            return result
        result.warnings.append(f"{file_rel}: $INSUNITS {insunits} names no unit and the checks do not agree on one "
                               f"({names(decided) or 'none decided'}); the scale is left to the dimension texts")
        return result
    if support:
        result.warnings.append(f"{file_rel}: $INSUNITS {insunits} ({header}) used: {names(support)} support it, "
                               f"{names(against)} " + ", ".join(f"say {c.unit}" for c in against))
        return result
    tie = tie_break(checks + [Check("header", header, 1.0, 1)], drawings)
    if tie is not None and tie[0] != header:
        # 2 Nov 2026 (real14: $INSUNITS mm, the door widths cm from 514 swings, the text height and the drawing size
        # cm or inch): a header the checks contradict gives way to the unit that fits most checks when it clearly
        # leads (the header counts as one check)
        unit, fits = tie
        result.unit, result.metres_per_unit, result.method = unit, UNITS[unit], "unit_check"
        result.conflict = (f"$INSUNITS {insunits} says {header}, but {unit} fits most checks ("
                           + ", ".join(k for k, f in fits.items() if unit in f) + f"): {unit} used")
        return result
    result.review = (f"{file_rel}: unit check: $INSUNITS {insunits} says {header}, "
                     + ", ".join(f"{c.check} says {c.unit}" for c in against)
                     + "; no two independent checks agree on one unit")
    result.metres_per_unit, result.method, result.unit = None, "none", None
    return result
