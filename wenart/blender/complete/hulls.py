"""F1 item 4: the outer hull closed along the drawn lines (switch ``f1_hull_closed``, lesson UL722; rebuilt after the review
of 8 Dec 2026: the first version closed free diagonals).

Two outer walls of a storey that end in the air a short way from each other (``free_ends``) leave a gap. The gap is closed
only along a drawn line, never on a free diagonal:

- ``line``: the end of wall B lies within ``hull_line_angle_deg`` of the line of wall A, ahead of A's free end: one wall on A's
  line from A's end to B's end (or the same from B's side);
- ``corner``: the lines of the two walls (at least ``hull_corner_min_deg`` apart) cross at a point ahead of both free ends,
  each end at most ``hull_gap_max_m`` from it and the two together at most that: both walls are extended to the crossing (an
  L corner), one inferred wall per extension.

A gap is NOT closed (it is explained, or it is not a hull gap) when: a free end is a column (a wall piece of at most
``hull_column_max_m``, or a drawn column) or an overshoot tip (its wall crosses another wall within ``hull_overshoot_m`` of
the end); a parallel wall already backs the new line (within ``hull_back_m``, over half its length: the facade behind two
stubs); an opening of the storey (read, merged or unverified), a drawn door or window symbol lies within ``hull_open_m``
of it; an open-air room (balcony, terrace, porch, garage, carport, parking, entrance ...) lies beside it; a wall crosses
it; or it cuts a room. Every closure is labelled ``inferred`` (the two wall ids, the kind, the length, the rule), listed as
``hull_wall`` in ``building["completions"]``; a drawn wall is never moved or deleted. ``gaps(building, p, rejects=None)``
appends ``{level_id, wall_a, wall_b, reason}`` to ``rejects`` for every candidate pair it leaves open. Pure (shapely); no
AI; no project name."""
from __future__ import annotations

import math
from typing import Optional

from shapely.geometry import LineString, MultiPoint, Point, Polygon

from wenart.blender import complete as C

RULE = "f1_hull_closed"


def _seg(w: dict) -> Optional[LineString]:
    try:
        a, b = w["start"][:2], w["end"][:2]
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6:
            return None
        return LineString([tuple(a), tuple(b)])
    except (KeyError, TypeError, IndexError):
        return None


def _length(w: dict) -> float:
    s = _seg(w)
    return 0.0 if s is None else s.length


def made_by_a_decision(w: dict) -> bool:
    """A wall the reasoning reader's decision made (``made_by``: ``wenart.ingest.agent_build``)."""
    return bool(w.get("made_by"))


def free_ends(walls: list, tol: float, made_ok: bool = False, angle_deg: float = 5.0) -> list:
    """``[(wall, which, point, outward unit vector)]``: ends of outer walls that touch no other wall of the storey
    (``tol`` plus half the other wall's thickness). Round S6: with ``made_ok`` a wall a decision made counts as an outer wall too (the
    reader built it as the building's edge; its ``exterior`` flag is the build's, set after)."""
    segs = [(w, _seg(w)) for w in walls]
    out = []
    for w, s in segs:
        if s is None or not (w.get("exterior") or (made_ok and made_by_a_decision(w))):
            continue
        (x0, y0), (x1, y1) = s.coords[0], s.coords[-1]
        ln = s.length
        u = ((x1 - x0) / ln, (y1 - y0) / ln)
        for which, pt, d in (("start", (x0, y0), (-u[0], -u[1])), ("end", (x1, y1), u)):
            p = Point(pt)
            if not any(o is not w and so is not None
                       and so.distance(p) <= tol + float(o.get("thickness") or 0.2) / 2.0
                       and not (made_ok and _stack_end(w, pt, d, so, tol, angle_deg)) for o, so in segs):
                out.append((w, which, pt, d))
    return out


def _stack_end(w: dict, pt, d, so, tol: float, angle_deg: float = 5.0) -> bool:
    """Round S6: the other wall ``so`` lies along ``w`` (parallel within ``hull_line_angle_deg``) and ends where ``w`` ends: a pier laid on the end of a wall, two
    pieces of one run stacked. It touches the end but joins nothing past it, so the end is still the run's free end."""
    (x0, y0), (x1, y1) = so.coords[0], so.coords[-1]
    ln = math.hypot(x1 - x0, y1 - y0)
    if ln < 1e-6 or abs(d[0] * (y1 - y0) - d[1] * (x1 - x0)) / ln > math.sin(math.radians(angle_deg)):
        return False                       # not parallel: a corner or a T joins the end
    return max((qx - pt[0]) * d[0] + (qy - pt[1]) * d[1] for qx, qy in ((x0, y0), (x1, y1))) <= tol     # nothing of it reaches past the end


def _overshoot_tip(w: dict, pt, d, segs: list, p: dict) -> bool:
    """The end ``pt`` of ``w`` (outward ``d``) lies within ``hull_overshoot_m`` past a wall that ``w`` crosses."""
    s = _seg(w)
    far = (pt[0] - d[0] * (s.length), pt[1] - d[1] * (s.length))
    ray = LineString([far, pt])
    reach = float(p["hull_overshoot_m"])
    for o, so in segs:
        if o is w or so is None or not ray.crosses(so):
            continue
        x = ray.intersection(so)
        if x.geom_type == "Point" and math.hypot(x.x - pt[0], x.y - pt[1]) <= reach:
            return True
    return False


_OPEN_TYPES = ("garage", "porch")
_OPEN_WORDS = ("carport", "garaj", "otopark", "parking", "park yeri", "porch", "sundurma", "veranda", "entrance",
               "terrace", "teras", "balcony", "balkon", "loggia", "patio", "garage")


def _open_air(room: dict) -> bool:
    from wenart.blender import outdoor as OD
    from wenart.textfold import fold_ascii

    if OD.open_air_room(room) or str(room.get("room_type") or "").lower() in _OPEN_TYPES:
        return True
    label = " " + " ".join(fold_ascii(str(room.get("label") or room.get("label_raw") or "")).split()) + " "
    return any(f" {w}" in label for w in _OPEN_WORDS)


def _symbol_points(building: dict, lid: str) -> list:
    """Where the drawing shows an opening of the storey: read openings, merged ones, unverified candidates and the door and
    window symbols of the reading."""
    pts = []
    for key in ("openings", "openings_merged"):
        for o in building.get(key) or []:
            if o.get("level_id") == lid and isinstance(o.get("center"), (list, tuple)) and len(o["center"]) >= 2:
                pts.append((float(o["center"][0]), float(o["center"][1])))
    for s in building.get("symbols") or []:
        if s.get("level_id") == lid and str(s.get("kind") or "") in ("door_arc", "window", "opening", "door", "door_swing"):
            c = (s.get("footprint") or {}).get("center")
            if isinstance(c, (list, tuple)) and len(c) >= 2:
                pts.append((float(c[0]), float(c[1])))
    return pts


def _column_points(building: dict, lid: str) -> list:
    pts = []
    for f in building.get("furniture") or []:
        if f.get("level_id") == lid and str(f.get("type") or "") in ("column", "pillar"):
            c = (f.get("footprint") or {}).get("center")
            if isinstance(c, (list, tuple)) and len(c) >= 2:
                pts.append((float(c[0]), float(c[1])))
    for s in building.get("symbols") or []:
        if s.get("level_id") == lid and str(s.get("kind") or "") in ("column", "pillar"):
            c = (s.get("footprint") or {}).get("center")
            if isinstance(c, (list, tuple)) and len(c) >= 2:
                pts.append((float(c[0]), float(c[1])))
    return pts


def _recess(line, wa, wb, segs: list, p: dict, made_ok: bool = False) -> bool:
    """Another wall ends at the line, inside its span (a niche's side wall): the gap is a drawn recess. Round S6: a wall a decision made (the reader
    built it as part of the edge it now asks to close) is no niche wall (``made_ok``)."""
    if made_ok:
        segs = [(o, so) for o, so in segs if not made_by_a_decision(o)]
    reach, widen = float(p["hull_recess_m"]), float(p["hull_overshoot_m"])
    (x0, y0), (x1, y1) = line.coords[0], line.coords[-1]
    ln = math.hypot(x1 - x0, y1 - y0)
    if ln < 1e-6:
        return False
    u = ((x1 - x0) / ln, (y1 - y0) / ln)
    for o, so in segs:
        if o is wa or o is wb or so is None:
            continue
        for q in (so.coords[0], so.coords[-1]):
            if line.distance(Point(q)) <= reach and line.distance(Point(q)) > 0.0:
                t = (q[0] - x0) * u[0] + (q[1] - y0) * u[1]
                if -widen <= t <= ln + widen:
                    return True
    return False


def _passage(lines: list, rooms: list, marks: list, p: dict) -> bool:
    """Round S6: a closure LINE (or leg of an L) with a room or an unplaced room label on BOTH of its sides is a passage inside the storey, not
    the outer edge: the outside lies on one side of a hull wall. A side is occupied by a room that holds the point ``hull_side_probe_m`` off the
    line's middle, or by a label within ``hull_label_m`` of the line that lies on that side (the caller passes only the labels inside the storey's outline)."""
    probe, reach = float(p["hull_side_probe_m"]), float(p["hull_label_m"])
    for line in lines:
        (x0, y0), (x1, y1) = line.coords[0], line.coords[-1]
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln < 1e-6:
            continue
        nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
        mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        occupied = 0
        for sign in (1.0, -1.0):
            q = Point(mx + sign * nx * probe, my + sign * ny * probe)
            held = any(r.contains(q) for r in rooms) or any(
                line.distance(Point(m)) <= reach and ((m[0] - mx) * nx + (m[1] - my) * ny) * sign > 0.0 for m in marks)
            occupied += 1 if held else 0
        if occupied == 2:
            return True
    return False


def _closures(wa, pa, da, wb, pb, db, p: dict) -> list:
    """Candidate closures between two free ends: ``[(kind, [points], length)]`` (a polyline from ``pa`` to ``pb``)."""
    out = []
    line_tol = float(p["hull_line_tol_m"])
    ab = (pb[0] - pa[0], pb[1] - pa[1])
    dist = math.hypot(*ab)
    tan = math.tan(math.radians(float(p["hull_line_angle_deg"])))
    for (w1, p1, d1, p2) in ((wa, pa, da, pb), (wb, pb, db, pa)):
        v = (p2[0] - p1[0], p2[1] - p1[1])
        ahead = v[0] * d1[0] + v[1] * d1[1]
        side = abs(v[0] * d1[1] - v[1] * d1[0])
        if ahead > 0 and side <= ahead * tan:           # an angle, not a length: a 0.1 m side on a 0.2 m gap is no line
            # the wall goes on along its own line to the foot of the other end, never a chamfer off the line
            out.append(("line", [list(p1), [p1[0] + d1[0] * ahead, p1[1] + d1[1] * ahead]], ahead))
            break
    # an L corner: the two lines cross ahead of both ends
    cross = da[0] * db[1] - da[1] * db[0]
    if abs(cross) >= math.sin(math.radians(float(p["hull_corner_min_deg"]))):
        # pa + s*da = pb + t*db
        rx, ry = pb[0] - pa[0], pb[1] - pa[1]
        s = (rx * db[1] - ry * db[0]) / cross
        t = (rx * da[1] - ry * da[0]) / cross
        gap = float(p["hull_gap_max_m"])
        if s >= -line_tol and t >= -line_tol and s + t <= gap:
            x = (pa[0] + da[0] * s, pa[1] + da[1] * s)
            pts = [list(pa)] + ([[x[0], x[1]]] if s > line_tol or t > line_tol else []) + [list(pb)]
            out.append(("corner", pts, s + t))
    return out


def gaps(building: dict, p: Optional[dict] = None, rejects: Optional[list] = None, levels: Optional[list] = None,
         made_ok: bool = False, anchors: Optional[dict] = None) -> list:
    """The closable gaps in the outer hull of every storey (of ``levels`` when given): ``[{"level_id", "kind", "points", "wall_a", "wall_b",
    "length"}]`` (module docstring).

    Round S6 (the reader's accepted ``hull_wall`` completion is applied, ``wenart.ingest.agent_hull``): with ``made_ok`` the walls a decision made
    count as outer walls, are never columns by their length (``hull_column_max_m`` is for a wall piece nobody built on purpose) and are no recess
    walls; ``anchors`` (``{level id: [[x, y], ...]}``: the places of the room labels that lie in no closed face) count as a room behind the line when
    one lies within ``hull_label_m`` of it: the closure may be what closes that label's face (the caller measures that it does)."""
    p = p or C.params()
    tol = float(p["hull_join_m"])
    gap_max = float(p["hull_gap_max_m"])
    open_m = float(p["hull_open_m"])
    out = []

    def reject(lid, wa, wb, why, kind=None):
        if rejects is not None:
            rejects.append({"level_id": lid, "wall_a": wa["id"], "wall_b": wb["id"], "reason": why, **({"kind": kind} if kind else {})})

    for lv in building.get("levels") or []:
        lid = lv.get("id")
        if levels is not None and lid not in levels:
            continue
        walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
        ends = free_ends(walls, tol, made_ok, float(p["hull_line_angle_deg"]))
        marks = [tuple(a[:2]) for a in (anchors or {}).get(lid) or []]
        if len(ends) < 2:
            continue
        segs = [(w, _seg(w)) for w in walls]
        symbols = _symbol_points(building, lid)
        columns = _column_points(building, lid)
        air = []
        for r in building.get("rooms") or []:
            if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3 and _open_air(r):
                try:
                    air.append(Polygon(r["polygon"]).buffer(open_m))
                except (TypeError, ValueError):
                    continue
        inner = []
        for r in building.get("rooms") or []:
            if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3:
                try:
                    q = Polygon(r["polygon"]).buffer(-float(p["hull_inset_m"]))
                except (TypeError, ValueError):
                    continue
                if not q.is_empty:
                    inner.append(q)
        # review 2 (C1): a label counts as a room on a side of a closure line only when it lies inside the storey's outline (the hull of its walls'
        # ends, grown by the side probe): a label outside a facade is no room behind it
        outline = MultiPoint([pt for w in walls for pt in (tuple(w["start"][:2]), tuple(w["end"][:2]))]).convex_hull.buffer(float(p["hull_side_probe_m"]))
        shells = []
        for r in building.get("rooms") or []:
            if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3 and not _open_air(r):
                try:
                    shells.append(Polygon(r["polygon"]))
                except (TypeError, ValueError):
                    continue
        usable = []
        for w, which, pt, d in ends:
            col = (_length(w) <= float(p["hull_column_max_m"]) and not (made_ok and made_by_a_decision(w))) \
                or any(math.hypot(pt[0] - c[0], pt[1] - c[1]) <= 0.3 for c in columns)
            usable.append((w, which, pt, d, "column" if col else ("overshoot" if _overshoot_tip(w, pt, d, segs, p) else None)))
        cands = []
        for i, (wa, _, pa, da, ta) in enumerate(usable):
            for j, (wb, _, pb, db, tb) in enumerate(usable):
                if j <= i or wb is wa or math.hypot(pa[0] - pb[0], pa[1] - pb[1]) > gap_max:
                    continue
                if ta or tb:
                    reject(lid, wa, wb, f"an end is a {ta or tb} ({'column or stub' if (ta or tb) == 'column' else 'overshoot tip'})", ta or tb)
                    continue
                cl = _closures(wa, pa, da, wb, pb, db, p)
                if not cl:
                    reject(lid, wa, wb, "no line of either wall closes it (a free diagonal is never built)")
                    continue
                # an L corner (both walls extended to where their lines cross) wins over a line closure when both are found
                kind, pts, length = min(cl, key=lambda c: (c[0] != "corner", c[2]))
                cands.append((length, i, j, wa, wb, kind, pts))
        used = set()
        for length, i, j, wa, wb, kind, pts in sorted(cands, key=lambda c: c[0]):
            if i in used or j in used:
                continue
            lines = [LineString([tuple(a), tuple(b)]) for a, b in zip(pts, pts[1:]) if math.hypot(a[0] - b[0], a[1] - b[1]) > 1e-6]
            why = None
            for line in lines:
                if any(so is not None and o is not wa and o is not wb and line.crosses(so) for o, so in segs):
                    why = "a wall crosses the gap"
                elif any(line.distance(Point(sx, sy)) <= open_m for sx, sy in symbols):
                    why = "an opening symbol of the drawing lies in the gap"
                elif any(ap.intersects(line) for ap in air):
                    why = "an open-air room (balcony, terrace, porch, garage, carport ...) lies beside the gap"
                elif any(q.intersection(line).length > 0.05 for q in inner):
                    why = "the line would cut a room"
                elif _recess(line, wa, wb, segs, p, made_ok):
                    why = "a recess: other walls run into the gap and stop at it (a drawn niche, kept open)"
                elif not (any(
                        line.distance(Polygon(r["polygon"])) <= float(p["hull_room_m"]) for r in building.get("rooms") or []
                        if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3 and not _open_air(r))
                        or any(line.distance(Point(m)) <= float(p["hull_label_m"]) for m in marks)):
                    why = "no room lies behind the line (a wall that closes nothing)"
                elif made_ok and _passage(lines, shells, [m for m in marks if outline.contains(Point(m))], p):
                    why = "a room or a room label lies on both sides of the line: a passage inside the storey, not its outer edge"
                else:
                    for o, so in segs:
                        if o is wa or o is wb or so is None:
                            continue
                        dx, dy = so.coords[-1][0] - so.coords[0][0], so.coords[-1][1] - so.coords[0][1]
                        lx, ly = line.coords[-1][0] - line.coords[0][0], line.coords[-1][1] - line.coords[0][1]
                        sin = abs(dx * ly - dy * lx) / max(1e-9, math.hypot(dx, dy) * math.hypot(lx, ly))
                        if sin <= math.sin(math.radians(float(p["hull_line_angle_deg"]))) and so.distance(line) <= float(p["hull_back_m"]) \
                                and so.buffer(float(p["hull_back_m"]), cap_style="flat" if made_ok else "round").intersection(line).length >= 0.5 * line.length:
                            why = f"the facade behind it ({o['id']}) already backs the line"
                            break
                if why:
                    break
            if why:
                reject(lid, wa, wb, why)
                continue
            used.update((i, j))
            out.append({"level_id": lid, "kind": kind, "points": pts, "wall_a": wa["id"], "wall_b": wb["id"],
                        "length": round(length, 3)})
    return out


def complete(vb: dict, p: Optional[dict] = None, levels: Optional[list] = None, made_ok: bool = False, anchors: Optional[dict] = None,
             rows: Optional[list] = None, by: str = "complete", extra: Optional[dict] = None) -> list:
    """Close the closable gaps of the outer hull (in place on ``vb``: ``vb["walls"]`` is replaced by a longer list). Round S6: ``levels``,
    ``made_ok`` and ``anchors`` are ``gaps``' (the reader's applied hull completion); ``rows`` are gaps the caller measured already; ``by`` names the
    maker of the record; ``extra`` is merged into every new wall (the decision's maker, evidence) and into the record's ``measured``."""
    p = p or C.params()
    made = []
    rows = gaps(vb, p, None, levels, made_ok, anchors) if rows is None else rows
    if not rows:
        return made
    walls = list(vb.get("walls") or [])
    byid = {w["id"]: w for w in walls}
    for g in rows:
        wa, wb = byid[g["wall_a"]], byid[g["wall_b"]]
        where = ("on the line of one of them" if g["kind"] == "line" else "by extending both to the corner where their lines cross")
        reason = (f"the outer hull of {g['level_id']} is open {g['length']:.2f} m between the ends of {g['wall_a']} and "
                  f"{g['wall_b']}, with no opening symbol, column, open-air room or wall behind it: it is closed {where}, as "
                  f"thick and as high as the walls it joins ({RULE})")
        ids = []
        for a, b in zip(g["points"], g["points"][1:]):
            if math.hypot(a[0] - b[0], a[1] - b[1]) <= 1e-6:
                continue
            n = sum(1 for w in walls if str(w.get("id", "")).startswith(f"w_{g['level_id']}_f1_")) + 1
            wid = f"w_{g['level_id']}_f1_{n}"
            ta, tb = wa, wb
            if made_ok:
                # round S6 (review 1, S9): each leg is as thick and as high as the wall whose end it extends (a pier's 0.45 m does not thicken the
                # leg that goes on along a 0.30 m wall)
                def _near(w, pts=(a, b)):
                    return min(math.hypot(q[0] - e[0], q[1] - e[1]) for q in pts for e in (w["start"][:2], w["end"][:2]))
                ta = tb = wa if _near(wa) <= _near(wb) else wb
            new = {"id": wid, "level_id": g["level_id"], "start": [round(a[0], 4), round(a[1], 4)],
                   "end": [round(b[0], 4), round(b[1], 4)],
                   "thickness": float(ta.get("thickness") or tb.get("thickness") or p["fallback_wall_thickness_m"]),
                   "height": ta.get("height") or tb.get("height"), "exterior": True, "status": "unverified",
                   "inferred": True,
                   "inference": {"rule": RULE, "reason": reason, "wall_a": g["wall_a"], "wall_b": g["wall_b"],
                                 "kind": g["kind"], "length_m": g["length"], **({"extends": ta["id"]} if made_ok else {})},
                   "evidence": [C.evidence(RULE, reason)]}
            if new["height"] is None:
                del new["height"]
            if extra:
                new.update({k: v for k, v in extra.items() if k not in ("evidence", "measured")})
                new["evidence"] = new["evidence"] + list(extra.get("evidence") or [])
            walls.append(new)
            ids.append(wid)
        if ids:
            made.append(C.record(vb, RULE, "hull_wall", g["level_id"], ids, reason, {"length_m": g["length"], "kind": g["kind"], **dict(extra or {}).get("measured", {})},
                                 by=by))
    vb["walls"] = walls
    return made
