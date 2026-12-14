"""A curved roof read from the drawings: the barrel or segmental vault (round S8, 14 Dec 2026).

What: ``curves(region, mpu)`` finds the curved roof lines of a section or an elevation (a circular ARC, a SPLINE or
ELLIPSE that a circle fits, a polyline with bulges: the generic DXF reader gives every one of them a stroke with
``arc``; any other smooth curve is a ``curve`` stroke of points), ``vault_roof(...)`` turns the section's and the
elevations' curves into one roof record (``vault``: chord, rise, eaves and apex heights, the thickness, the axis it
spans, a profile of ``roof_curve_segments`` named segments), every value with its evidence.

Why: a section and elevations may draw a segmental vault (rise 0.14 of the chord; a barrel only from 0.45) over the
building (level marks at the eaves and the apex, an attic word under it); a reader that only knows straight roof lines saw no
roof, and the terrace plan's title made it flat (the user, 14 Dec 2026: "why the roofs are missing why?"; the test case was one
real project).

How: the rules are general (no project, layer or block name):
- an arc counts as a roof curve when its radius is at least ``curve_radius_min_m``, it sweeps at least
  ``curve_sweep_min_deg``, it bulges upward (its topmost point, at 90 degrees, lies on it) and its chord is at least
  ``curve_chord_min_m`` with a rise of at least ``curve_rise_min_m``; arcs with one centre (within
  ``curve_family_tol`` of the radius) are one roof (the layers of its shell: top surface, plaster, the stair house's
  piece of it): the arc that spans most is the profile, the larger radii give the thickness (at most
  ``curve_thickness_max_m``); the highest family that spans most is the roof;
- the drawing's y is put on building z by the level marks printed in the same region: every mark votes for the offset
  ``value - y x metres_per_unit``, the largest cluster (at least ``curve_marks_min`` marks of two values) is the frame;
  the curve's ends and apex snap to a printed mark within ``curve_mark_tol_m``;
- the section gives the axis it spans (its cut axis); an elevation that draws the same curve (chord within
  ``curve_elevation_chord_tol`` of the section's, rise within ``roof_profile_tol_m``) confirms it across the other axis
  (its facade runs along the span axis); one that disagrees is listed;
- without a section, an elevation's curve decides (decision (c) of the roof type order).
Pure (math); the thresholds are ``BUILTIN``, a copy of the ``roof:`` block of ``wenart/defaults.yaml`` (a test pins it).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import Optional

from wenart.sheets import titles as T
from wenart.sheets import units_check as UC

def line_y_at(line, x: float) -> Optional[float]:
    """The height of a polyline ``[(x, y)]`` (a roof line, left to right) at ``x``, None outside its x range (pure)."""
    pts = sorted((float(a), float(b)) for a, b in line)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1 and x1 > x0:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return None


def under_roof_line(point, line, tol: float = 0.0) -> bool:
    """True when ``point`` lies under the roof line (a polyline of the drawing's units) and over its lowest end less ``tol``: in
    the space between the eaves and the roof (pure)."""
    if len(line) < 2:
        return False
    y = line_y_at(line, float(point[0]))
    if y is None:
        return False
    low = min(float(q[1]) for q in (min(line, key=lambda q: q[0]), max(line, key=lambda q: q[0])))
    return low - tol <= float(point[1]) <= y


def attic_words(region, roof_line=None, tol: float = 0.0) -> list[dict]:
    """The words of a region's texts that say a space lies under the roof: a level title or section label of an attic (the shared
    level table, ``levels.level_of``: ``kind == "attic"``; ``levels.SECTION_TOP_RE``) or an attic-space word
    (``titles.roof_words``, class ``attic_space``). With ``roof_line`` (the roof's line in the region's units, left to right) a
    word counts only when it stands in the space under it (``under_roof_line``; the labels of a plan or an elevation drawn
    beside the section do not): review 1 (S3). ``[{"text", "id", "word"}]`` (pure; no word list of its own)."""
    from wenart.sheets import levels as LV

    out = []
    for t in getattr(region, "texts", None) or []:
        lw = LV.level_of(t.text)
        m = LV.SECTION_TOP_RE.search(T.fold(t.text))
        space = [w for w in T.roof_words(t.text) if w["class"] == "attic_space"]
        word = lw.word if lw is not None and lw.kind == "attic" else (m.group(0).strip("( ") if m else (space[0]["word"] if space else None))
        if word and (roof_line is None or under_roof_line(t.point, roof_line, tol)):
            out.append({"text": t.text, "id": t.id, "word": word})
    return out


def shape_words(region) -> list[dict]:
    """The vault words of a region's texts (``titles.roof_words``, class ``vault_shape``): they name the roof's shape, never a
    space under it (``[{"text", "id", "word"}]``; pure)."""
    return [{"text": t.text, "id": t.id, "word": w["word"]} for t in getattr(region, "texts", None) or []
            for w in T.roof_words(t.text) if w["class"] == "vault_shape"][:4]


# A copy of the ``roof:`` block of wenart/defaults.yaml (a test pins it): the code runs where PyYAML is missing.
BUILTIN = {
    "roof_curve_segments": 12,
    "roof_profile_tol_m": 0.30,
    "curve_radius_min_m": 4.0,
    "curve_sweep_min_deg": 15.0,
    "curve_chord_min_m": 4.0,
    "curve_rise_min_m": 0.30,
    "curve_family_tol": 0.01,
    "curve_thickness_max_m": 0.60,
    "curve_marks_min": 3,
    "curve_mark_tol_m": 0.05,
    "curve_mark_cluster_m": 0.03,
    "curve_elevation_chord_tol": 0.08,
    "curve_free_turn_deg": 35.0,
    "curve_free_points_min": 8,
    "vault_overhang_max_m": 1.5,
    "vault_barrel_rise_share": 0.45,
    "curve_apex_snap_m": 0.05,
    "vault_base_gap_m": 0.5,
    "attic_tol_m": 0.30,
    "attic_roof_width_share": 0.5,
    "vault_chord_footprint_share": 0.5,
    "facade_axis_tol_deg": 10.0,
    "vault_north_default_deg": 0.0,
    "vault_covering": "standing_seam",
}


def params() -> dict:
    """The thresholds (``BUILTIN`` over ``defaults.yaml``'s ``roof:`` block where PyYAML and the file are there)."""
    out = copy.deepcopy(BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        block = data.get("roof") or {}
        out.update({k: copy.deepcopy(v) for k, v in block.items() if k in BUILTIN})
    except (ImportError, OSError):
        pass
    return out


@dataclass
class Curve:
    """One roof curve of a drawing, in drawing units (y up), left end first."""
    region_id: str
    kind: str                                   # arc | curve
    ids: list = field(default_factory=list)     # entity ids (the profile first, then the shell's other layers)
    pts: list = field(default_factory=list)     # the profile sampled at ``n`` equal steps, left to right
    x0: float = 0.0
    x1: float = 0.0
    y_end0: float = 0.0
    y_end1: float = 0.0
    y_apex: float = 0.0
    x_apex: float = 0.0
    radius: Optional[float] = None              # drawing units (arcs)
    sweep_deg: Optional[float] = None
    thickness: Optional[float] = None           # drawing units (the shell's other radii), None when not drawn

    @property
    def chord(self) -> float:
        return self.x1 - self.x0

    @property
    def y_eaves(self) -> float:
        return min(self.y_end0, self.y_end1)

    @property
    def rise(self) -> float:
        return self.y_apex - self.y_eaves


# --------------------------------------------------------------------------
# Finding the curves
# --------------------------------------------------------------------------

def _arc_span(arc: dict) -> Optional[tuple[float, float]]:
    """``(right-end angle, sweep)`` in degrees of an arc that runs counter-clockwise from ``start_deg`` to ``end_deg``
    and holds the 90 degrees (its topmost point), else None."""
    start, end = float(arc["start_deg"]), float(arc["end_deg"])
    sweep = (end - start) % 360.0
    if sweep <= 0.0:
        return None
    if (90.0 - start) % 360.0 > sweep:
        return None
    return start, sweep


def _sample_arc(arc: dict, n: int) -> list[tuple[float, float]]:
    cx, cy = arc["center"]
    r = float(arc["radius"])
    start, sweep = _arc_span(arc)
    left = start + sweep                           # the left end has the larger angle
    return [(cx + r * math.cos(math.radians(left - sweep * k / n)), cy + r * math.sin(math.radians(left - sweep * k / n)))
            for k in range(n + 1)]


def _arc_candidates(region, mpu: float, p: dict) -> list[tuple[dict, object]]:
    out = []
    for ent in region.ents:
        for st in ent.strokes:
            arc = getattr(st, "arc", None)
            if not arc or st.closed or st.kind == "circle":
                continue
            r = float(arc.get("radius") or 0.0)
            if r * mpu < p["curve_radius_min_m"]:
                continue
            span = _arc_span(arc)
            if span is None or span[1] < p["curve_sweep_min_deg"]:
                continue
            out.append((arc, st))
    return out


def _free_curves(region, mpu: float, p: dict, n: int) -> list[Curve]:
    """Smooth curve strokes that no circle fits (a spline or an ellipse): one point profile each."""
    out = []
    for ent in region.ents:
        for st in ent.strokes:
            if getattr(st, "arc", None) or st.closed or st.kind != "curve" or len(st.pts) < p["curve_free_points_min"]:
                continue
            pts = sorted(st.pts)
            xs = [q[0] for q in pts]
            chord = (xs[-1] - xs[0]) * mpu
            if chord < p["curve_chord_min_m"]:
                continue
            ys = [q[1] for q in pts]
            apex = max(range(len(pts)), key=lambda k: ys[k])
            rise = (ys[apex] - min(ys[0], ys[-1])) * mpu
            if rise < p["curve_rise_min_m"] or apex in (0, len(pts) - 1):
                continue
            turns = []
            for a, b, c in zip(pts, pts[1:], pts[2:]):
                a1 = math.atan2(b[1] - a[1], b[0] - a[0])
                a2 = math.atan2(c[1] - b[1], c[0] - b[0])
                turns.append(abs(math.degrees((a2 - a1 + math.pi) % (2 * math.pi) - math.pi)))
            if turns and max(turns) > p["curve_free_turn_deg"]:
                continue
            # sampled at ``n`` equal steps of the arc length
            seg = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
            total = sum(seg)
            sampled, k, acc = [pts[0]], 0, 0.0
            for j in range(1, n):
                target = total * j / n
                while k < len(seg) - 1 and acc + seg[k] < target:
                    acc += seg[k]
                    k += 1
                t = (target - acc) / seg[k] if seg[k] > 0 else 0.0
                sampled.append((pts[k][0] + (pts[k + 1][0] - pts[k][0]) * t, pts[k][1] + (pts[k + 1][1] - pts[k][1]) * t))
            sampled.append(pts[-1])
            out.append(Curve(region_id=region.id, kind="curve", ids=[ent.id], pts=sampled, x0=xs[0], x1=xs[-1],
                             y_end0=ys[0], y_end1=ys[-1], y_apex=ys[apex], x_apex=xs[apex]))
    return out


def curves(region, mpu: Optional[float], p: Optional[dict] = None, n: Optional[int] = None) -> list[Curve]:
    """The roof curves of a section or elevation region, the roof first (the family that spans most, then the
    highest). Arcs with one centre are one family; see the module text."""
    p = p or params()
    n = int(n or p["roof_curve_segments"])
    if not mpu:
        return []
    found: list[Curve] = []
    cands = _arc_candidates(region, mpu, p)
    families: list[list] = []
    for arc, st in cands:
        cx, cy = arc["center"]
        r = float(arc["radius"])
        for fam in families:
            fa = fam[0][0]
            if math.hypot(cx - fa["center"][0], cy - fa["center"][1]) <= p["curve_family_tol"] * max(r, float(fa["radius"])):
                fam.append((arc, st))
                break
        else:
            families.append([(arc, st)])
    for fam in families:
        def span(a):
            s = _arc_span(a[0])
            r = float(a[0]["radius"])
            return 2.0 * r * math.sin(math.radians(s[1]) / 2.0) if s[1] < 180.0 else 2.0 * r
        prof_arc, prof_st = max(fam, key=span)
        arc = prof_arc
        pts = _sample_arc(arc, n)
        x0, x1 = pts[0][0], pts[-1][0]
        cx, cy = arc["center"]
        r = float(arc["radius"])
        chord = (x1 - x0) * mpu
        rise = (cy + r - min(pts[0][1], pts[-1][1])) * mpu
        if chord < p["curve_chord_min_m"] or rise < p["curve_rise_min_m"]:
            continue
        radii = sorted({round(float(a["radius"]), 3) for a, _st in fam})
        bigger = [rr for rr in radii if rr > r + 1e-6]
        thick = None
        if bigger and (bigger[-1] - r) * mpu <= p["curve_thickness_max_m"]:
            thick = bigger[-1] - r
        found.append(Curve(region_id=region.id, kind="arc", ids=[prof_st.id] + [st.id for a, st in fam if st is not prof_st],
                           pts=pts, x0=x0, x1=x1, y_end0=pts[0][1], y_end1=pts[-1][1], y_apex=cy + r, x_apex=cx,
                           radius=r, sweep_deg=_arc_span(arc)[1], thickness=thick))
    found += _free_curves(region, mpu, p, n)
    found.sort(key=lambda c: (-round(c.chord * mpu, 1), -c.y_apex))
    return found


# --------------------------------------------------------------------------
# The marks: drawing y -> level
# --------------------------------------------------------------------------

def mark_frame(region, mpu: float, p: Optional[dict] = None) -> Optional[dict]:
    """The level marks printed in ``region`` as one frame: ``z_printed = y x mpu + offset`` (``frame``: ``relative`` or
    ``absolute``), from the largest cluster of the marks' offsets; None when fewer than ``curve_marks_min`` marks of two
    values agree. ``marks``: ``[{"text", "id", "value", "y"}]`` of the marks in the cluster."""
    p = p or params()
    segs = UC.segments(region.strokes())
    rows = []
    for t, rec in UC.mark_records(region.texts):
        mp = UC.mark_point(t, segs)
        if mp is None:
            continue
        frame = "relative" if rec.get("relative") else "absolute"
        rows.append((frame, float(rec["value"]), mp[1], t))
    best = None
    for frame in ("relative", "absolute"):
        pts = sorted(((v - y * mpu, v, y, t) for f, v, y, t in rows if f == frame), key=lambda q: q[0])
        i = 0
        while i < len(pts):
            j = i
            while j + 1 < len(pts) and pts[j + 1][0] - pts[i][0] <= p["curve_mark_cluster_m"]:
                j += 1
            group = pts[i:j + 1]
            values = {round(g[1], 2) for g in group}
            if len(group) >= p["curve_marks_min"] and len(values) >= 2 and (best is None or len(group) > len(best[1])):
                best = (frame, group)
            i += 1
    if best is None:
        return None
    frame, group = best
    offs = sorted(g[0] for g in group)
    offset = offs[len(offs) // 2]
    return {"frame": frame, "offset": offset, "mpu": mpu,
            "marks": [{"text": g[3].text, "id": g[3].id, "value": g[1], "y": g[2]} for g in group]}


def z_of(frame: dict, y: float) -> float:
    return y * frame["mpu"] + frame["offset"]


def snap_to_mark(frame: dict, y: float, tol_m: float) -> tuple[float, Optional[dict]]:
    """``(printed level, mark)`` for the drawing height ``y``: the printed value of a mark of the frame within ``tol_m``
    of it, else the level the frame gives (and None)."""
    z = z_of(frame, y)
    near = [m for m in frame["marks"] if abs(m["value"] - z) <= tol_m]
    if near:
        m = min(near, key=lambda q: abs(q["value"] - z))
        return m["value"], m
    return z, None


# --------------------------------------------------------------------------
# The roof record
# --------------------------------------------------------------------------

def _ev(region, entity, rule: str, text: Optional[str] = None, confidence: float = 1.0) -> dict:
    ev = {"file": region.file, "page": region.sheet.page, "layer": None, "entity": entity, "method": "vector",
          "confidence": confidence, "rule": rule, "region_id": region.id}
    if text is not None:
        ev["text"] = text
    return ev


def _read(region, mpu: float, p: dict) -> Optional[dict]:
    """The best roof curve of ``region`` with its heights in the printed frame, or None."""
    found = curves(region, mpu, p)
    if not found:
        return None
    frame = mark_frame(region, mpu, p)
    c = found[0]
    out = {"region": region, "curve": c, "frame": frame, "chord_m": c.chord * mpu, "mpu": mpu}
    if frame is None:
        out["rise_m"] = c.rise * mpu
        return out
    eaves_z, m_e = snap_to_mark(frame, c.y_eaves, p["curve_mark_tol_m"])
    apex_z, m_a = snap_to_mark(frame, c.y_apex, p["curve_mark_tol_m"])
    out.update(eaves_z=eaves_z, apex_z=apex_z, eaves_mark=m_e, apex_mark=m_a, rise_m=apex_z - eaves_z)
    return out


def vault_roof(sections: list, elevations: list, cut: Optional[dict], datum: Optional[dict], elevation_axis,
               warnings: list, p: Optional[dict] = None, top_floor_z: Optional[float] = None,
               footprint_m: Optional[float] = None) -> Optional[dict]:
    """The vault the drawings show, as a record for ``exterior.roof`` (None when no drawing shows a curved roof).

    ``sections`` / ``elevations``: regions; ``cut``: the section's cut line (``register.cut_line``: ``axis``, ``flipped``);
    ``datum``: ``{"relative": printed level of building z 0, "value": absolute ...}`` or None (a printed ``+0.00`` is then
    z 0, listed); ``elevation_axis``: ``f(region) -> 'x' | 'y' | None``, the horizontal axis of an elevation's facade in
    building coordinates. Every value is a ``{value, method, confidence, evidence}`` entry.
    Review 1 (S4): a curve is a roof vault only at the top of the building: its base (building z) lies at or above the top
    storey's floor (``top_floor_z``) less ``vault_base_gap_m``, and its chord is at least ``vault_chord_footprint_share`` of the
    footprint's shorter side (``footprint_m``); an arch over a door or a window of a lower storey is neither (listed)."""
    p = p or params()
    reads = []
    for r in sections:
        mpu = r.metres_per_unit
        if mpu:
            rd = _read(r, mpu, p)
            if rd:
                rd["role"] = "section"
                reads.append(rd)
    for r in elevations:
        mpu = r.metres_per_unit
        if mpu:
            rd = _read(r, mpu, p)
            if rd:
                rd["role"] = "elevation"
                reads.append(rd)
    reads = [rd for rd in reads if rd.get("eaves_z") is not None]

    def building_z(rd, z_printed: float) -> tuple[float, Optional[str]]:
        frame = rd["frame"]
        if frame["frame"] == "relative" and isinstance(datum, dict) and datum.get("relative") is not None:
            return z_printed - float(datum["relative"]), None
        if frame["frame"] == "absolute" and isinstance(datum, dict) and datum.get("value") is not None:
            return z_printed - float(datum["value"]), None
        return z_printed, (f"no datum in the frame of the {rd['role']} {rd['region'].id}'s marks: a printed "
                           f"+0.00 is taken as building z 0 (assumed)")

    at_top = []
    for rd in reads:
        base = building_z(rd, rd["eaves_z"])[0]
        why = None
        if top_floor_z is not None and base < float(top_floor_z) - p["vault_base_gap_m"]:
            why = (f"its base {base:+.2f} lies {float(top_floor_z) - base:.2f} m under the top storey's floor "
                   f"{float(top_floor_z):+.2f}: an arch of a lower storey, not at the top of the building")
        elif footprint_m and rd["chord_m"] < p["vault_chord_footprint_share"] * float(footprint_m):
            why = (f"its chord {rd['chord_m']:.2f} m is under {round(100 * p['vault_chord_footprint_share'])} % of the "
                   f"footprint's {float(footprint_m):.2f} m: no roof over the building")
        if why:
            warnings.append(f"roof: the curve of {rd['role']} {rd['region'].id} is no roof vault: {why}")
        else:
            at_top.append(rd)
    reads = at_top
    if not reads:
        return None
    # the drawing that decides: the first section, else the first elevation (decision order b, c)
    lead = next((rd for rd in reads if rd["role"] == "section"), None) or reads[0]
    notes = []
    eaves_z, why = building_z(lead, lead["eaves_z"])
    apex_z, _ = building_z(lead, lead["apex_z"])
    if why:
        notes.append(why)
    c = lead["curve"]
    chord_m, rise_m = lead["chord_m"], apex_z - eaves_z
    mpu = lead["mpu"]
    axis, axis_source = None, None
    if lead["role"] == "section" and cut is not None and cut.get("axis") in ("x", "y"):
        axis, axis_source = cut["axis"], "section cut line"
    seen = [{"region_id": lead["region"].id, "role": lead["role"], "chord_m": round(chord_m, 3),
             "rise_m": round(rise_m, 3), "agrees": True}]
    conflicts = []
    for rd in reads:
        if rd is lead:
            continue
        rz_e, _ = building_z(rd, rd["eaves_z"])
        rz_a, _ = building_z(rd, rd["apex_z"])
        same = abs(rd["chord_m"] - chord_m) <= p["curve_elevation_chord_tol"] * chord_m + p["roof_profile_tol_m"] and \
            abs((rz_a - rz_e) - rise_m) <= p["roof_profile_tol_m"] and abs(rz_a - apex_z) <= p["roof_profile_tol_m"]
        ax = elevation_axis(rd["region"]) if rd["role"] == "elevation" and elevation_axis else None
        seen.append({"region_id": rd["region"].id, "role": rd["role"], "chord_m": round(rd["chord_m"], 3),
                     "rise_m": round(rz_a - rz_e, 3), "agrees": bool(same), "facade_axis": ax})
        if not same:
            conflicts.append(f"{rd['role']} {rd['region'].id} draws a curve {rd['chord_m']:.2f} m wide and "
                             f"{rz_a - rz_e:.2f} m high (apex {rz_a:+.2f}), the {lead['role']} {lead['region'].id} "
                             f"{chord_m:.2f} m and {rise_m:.2f} m (apex {apex_z:+.2f})")
        elif ax is not None:
            if axis is None:
                axis, axis_source = ax, f"elevation {rd['region'].id}'s facade"
            elif ax != axis:
                conflicts.append(f"elevation {rd['region'].id} draws the curve along {ax}, the {axis_source} says the "
                                 f"vault spans {axis}")
    n = int(p["roof_curve_segments"])
    half = chord_m / 2.0
    prof = []
    for k, (x, y) in enumerate(c.pts):
        z_pr = z_of(lead["frame"], y)
        zb, _ = building_z(lead, z_pr)
        prof.append([round((x - (c.x0 + c.x1) / 2.0) * mpu, 3) + 0.0, round(zb, 3) + 0.0])
    # the ends and the apex are the printed marks
    prof[0][1] = prof[-1][1] = round(eaves_z, 3) + 0.0
    top = max(range(len(prof)), key=lambda k: prof[k][1])
    prof[top][1] = max(prof[top][1], round(apex_z, 3) + 0.0) if abs(prof[top][1] - apex_z) <= p["curve_apex_snap_m"] else prof[top][1]
    reg = lead["region"]
    ev = [_ev(reg, i, "roof_curve") for i in c.ids[:3]]
    mark_ev = []
    for key, m in (("eaves", lead.get("eaves_mark")), ("apex", lead.get("apex_mark"))):
        if m is not None:
            mark_ev.append(_ev(reg, m["id"], "level_mark", m["text"]))
    kind = "barrel" if rise_m >= p["vault_barrel_rise_share"] * chord_m else "segmental"
    roof_ev = ev + mark_ev + [_ev(s["region"], s["curve"].ids[0], "roof_curve_seen")
                              for s in reads if s is not lead and any(q["region_id"] == s["region"].id and q["agrees"] for q in seen)]
    thick = None
    if c.thickness is not None:
        thick = {"value": round(c.thickness * mpu, 3), "method": "vector", "confidence": 0.8, "evidence": ev[:1],
                 "note": "the shell's outer arc less the profile arc (concentric)"}
    vault = {
        "kind": kind, "segments": n, "span_axis": axis, "axis_source": axis_source,
        "chord_m": round(chord_m, 3), "rise_m": round(rise_m, 3),
        "radius_m": round(c.radius * mpu, 3) if c.radius else None,
        "sweep_deg": round(c.sweep_deg, 2) if c.sweep_deg is not None else None,
        "eaves_z": round(eaves_z, 3) + 0.0, "apex_z": round(apex_z, 3) + 0.0,
        "thickness_m": thick, "profile": prof, "profile_note": f"{n} named segments, u from the chord's centre, z building z",
        "segment_names": [f"segment_{k + 1}" for k in range(n)],
        "seen_in": seen, "registration": "the chord's centre on the roof footprint's centre along the span axis",
        "source_region": reg.id, "notes": notes, "conflicts": conflicts,
    }
    for line in conflicts:
        warnings.append(f"roof: the curved roof: {line}")
    warnings.append(f"roof: a {kind} vault from the {lead['role']} {reg.id}: chord {chord_m:.2f} m, rise {rise_m:.2f} m, "
                    f"eaves {eaves_z:+.2f}, apex {apex_z:+.2f}"
                    + (f"; spans {axis} ({axis_source})" if axis else "; span axis not known")
                    + f"; also drawn in {', '.join(s['region_id'] for s in seen[1:] if s['agrees']) or 'no other drawing'}")
    words = attic_words(reg, c.pts, p["attic_tol_m"] / mpu)
    if words:
        vault["attic_words"] = words[:6]
    shape = shape_words(reg)
    if shape:
        vault["shape_words"] = shape
    return {"vault": vault, "evidence": roof_ev, "role": lead["role"],
            "eaves_height": {"value": vault["eaves_z"], "method": "vector", "confidence": 0.9,
                             "evidence": ev[:1] + mark_ev[:1], "note": "the vault's ends on the drawing's printed mark"},
            "ridge_height": {"value": vault["apex_z"], "method": "vector", "confidence": 0.9,
                             "evidence": ev[:1] + mark_ev[1:2], "note": "the vault's apex on the drawing's printed mark"}}
