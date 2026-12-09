"""The reasoning reader's decisions that ADD or REMOVE building records on the finished reading (round R2, item 6).

What: three appliers, called by ``agent_reading.apply_building`` for the ops the harness verified (``wenart.reading_agent.verify``):

| op | what it does | when it changes nothing |
|---|---|---|
| ``line_role`` | ``wall``: a wall is built on the drawn pair the wall reader recorded as notation (its decision record: centre line, width, stroke ids); ``notation`` (or ``frame``, ``stair_edge``, ``furniture``): the wall that is only that pair is removed, with its record kept in ``building["agent_removed_walls"]`` | a wall stands there already (confirmed); a room needs the wall, an opening stands in it, or it carries more than that pair (failed: nothing is removed) |
| ``room_add`` | a room: its label from the text the reader pointed at, its outline the closed face of the level's walls round that text, its area inside the named range | a room covers the text already (confirmed); the face is gone or out of range (failed) |
| ``opening_add`` | a door or a window in the wall at a gap decision (or drawn symbol) the reader pointed at | an opening stands there already (confirmed or retyped); no wall within reach (failed) |

Every record carries its evidence (``method`` from the drawn lines or ``inferred``, the model, the round, the reason) and the label of its
decision (``from_documents`` | ``inferred``). A drawn wall the checks confirm is never removed by a notation decision. No project, layer or
block name; no model API.

Why: the harness measured these proposals in round R1 and only recorded them; the rule reader's own pair vote and room closing stay as
they are (the reading score gates them), and the agent's decisions act on its finished reading where code can check them.
"""
from __future__ import annotations

import math
from typing import Optional

from wenart.ingest import agent_reading as AR

NON_WALL = ("notation", "frame", "stair_edge", "furniture")


def _p() -> dict:
    from wenart.reading_agent import params

    return params()


def _seg_dist(pt, a, b) -> float:
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    n = dx * dx + dy * dy
    t = 0.0 if n <= 1e-12 else max(0.0, min(1.0, ((pt[0] - ax) * dx + (pt[1] - ay) * dy) / n))
    return math.hypot(pt[0] - (ax + t * dx), pt[1] - (ay + t * dy))


def _along(line, wall, tol: float) -> float:
    """The share of the line's length that lies within ``tol`` of the wall's centre line (sampled)."""
    (x0, y0), (x1, y1) = line[0], line[1]
    n = 12
    hits = sum(1 for i in range(n + 1) if _seg_dist((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n), wall["start"], wall["end"]) <= tol)
    return hits / float(n + 1)


def _record(decisions, level: str, rid) -> Optional[dict]:
    rows = (decisions or {}).get(level) or []
    return next((r for r in rows if r.get("id") == rid and (r.get("line") or r.get("place"))), None)


def _wall_length(w: dict) -> float:
    return math.hypot(w["end"][0] - w["start"][0], w["end"][1] - w["start"][1])


def room_needing(building: dict, wall: dict, p: dict) -> Optional[str]:
    """The id of a room of the wall's level whose outline runs along the wall over ``line_notation_room_share`` of its length (within
    ``line_notation_room_need_m``): that room is bounded by it, so it stays."""
    from shapely.geometry import LineString, Polygon

    seg = LineString([tuple(wall["start"]), tuple(wall["end"])])
    reach = max(p["line_notation_room_need_m"], float(wall.get("thickness") or 0.0) / 2.0 + p["line_wall_pad_m"])
    for r in building.get("rooms") or []:
        if r.get("level_id") != wall.get("level_id") or len(r.get("polygon") or []) < 3:
            continue
        g = Polygon(r["polygon"])
        if not g.is_valid:
            g = g.buffer(0)
        if seg.length > 0 and g.exterior.buffer(reach).intersection(seg).length / seg.length >= p["line_notation_room_share"]:
            return r.get("id")
    return None


def set_line_role(building: dict, dec: dict, params: dict, decisions=None) -> dict:
    """``line_role`` applied (module docstring)."""
    p = _p()
    e = dec["effect"]
    lid, role, was = e.get("level"), e.get("role"), e.get("was")
    walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
    if role == "wall" and was != "wall":
        rec = _record(decisions, lid, e.get("entities"))
        if rec is None or not rec.get("line"):
            return AR.outcome(dec, "recorded", f"{e.get('target')}: the wall reader's pair record is not in this run (a stored reading holds "
                                              f"none); the decision is recorded")
        line = rec["line"]
        if math.hypot(line[1][0] - line[0][0], line[1][1] - line[0][1]) <= 1e-6:
            return AR.outcome(dec, "failed", f"{e.get('target')}: the pair has no length")
        width = float((rec.get("features") or {}).get("width") or p["line_wall_thickness_m"][0])
        thick = round(min(max(width, p["line_wall_thickness_m"][0]), p["line_wall_thickness_m"][1]), 3)
        for w in walls:
            if _along(line, w, max(thick, float(w.get("thickness") or 0.0)) / 2.0 + p["line_wall_confirm_pad_m"]) >= p["line_wall_overlap_share"]:
                return AR.outcome(dec, "confirmed", f"{w['id']} stands on {e.get('target')} already")
        heights = sorted(float(w["height"]) for w in walls if w.get("height"))
        n = sum(1 for w in building.get("walls") or [] if str(w.get("id", "")).startswith(f"w_{lid}_a")) + 1
        wid = f"w_{lid}_a{n}"
        ev = AR.evidence(dec, "reading_agent_line_role")
        # review of 9 Dec 2026 (S4): the method is where the geometry comes from: strokes drawn on a layer of the file are ``vector``
        # whatever the decision's label says (the label says how sure the reading of them is, ``inferred`` on the wall)
        ev.update(method="vector" if rec.get("layer") and rec.get("id") else "inferred", entity=rec.get("id"), layer=rec.get("layer"),
                  note=f"the drawn pair {rec.get('id')} (layer {rec.get('layer')}, {width:.2f} m apart) that the wall reader left as "
                       f"{was or 'notation'} ({rec.get('rule')}): {dec.get('reason')}")
        new = {"id": wid, "level_id": lid, "start": [round(line[0][0], 4), round(line[0][1], 4)], "end": [round(line[1][0], 4), round(line[1][1], 4)],
               "thickness": thick, "exterior": False, "status": "unverified", "inferred": dec.get("label") == "inferred", "evidence": [ev],
               "adjusted_by_ai": AR.adjusted(dec, "reading_agent_line_role", {"role": [was, "wall"]})}
        if heights:
            new["height"] = heights[len(heights) // 2]
        building.setdefault("walls", []).append(new)
        return AR.outcome(dec, "applied", f"{wid}: a wall of {thick:.2f} m on the drawn pair {rec.get('id')} ({e.get('target')})",
                          {"role": [was, "wall"], "wall": wid})
    if role in NON_WALL and was == "wall":
        target = next((w for w in walls if w.get("id") == e.get("target")), None)
        if target is None:
            rec = _record(decisions, lid, e.get("entities"))
            line = (rec or {}).get("line")
            if line:
                match = [w for w in walls if _along(line, w, max(p["line_wall_thickness_min_m"], float(w.get("thickness") or 0.0)) / 2.0 + p["line_wall_pad_m"]) >= p["line_wall_overlap_share"]]
                target = match[0] if len(match) == 1 else None
        if target is None:
            return AR.outcome(dec, "not_found", f"no wall of {lid} stands on {e.get('target')}")
        rid = room_needing(building, target, p)
        if rid:
            return AR.outcome(dec, "failed", f"{target['id']} bounds the room {rid}: a room needs it, it stays a wall")
        on = [o["id"] for o in building.get("openings") or [] if o.get("wall_id") == target["id"]]
        if on:
            return AR.outcome(dec, "failed", f"{target['id']} carries the opening(s) {', '.join(on[:3])}: it stays a wall")
        # review of 9 Dec 2026 (S4): only the wall that is that pair is removed; a wall that runs on beyond the pair carries more
        rec = _record(decisions, lid, e.get("entities"))
        pair = (rec or {}).get("line")
        if not pair:
            return AR.outcome(dec, "recorded", f"{target['id']}: the wall reader's pair record is not in this run, so it cannot be shown that the "
                                               f"wall is only that pair; the decision is recorded")
        tol = max(p["line_wall_thickness_min_m"], float(target.get("thickness") or 0.0), float((rec.get("features") or {}).get("width") or 0.0)) / 2.0 \
            + p["line_wall_pad_m"]
        share = _along([tuple(target["start"]), tuple(target["end"])], {"start": pair[0], "end": pair[1]}, tol)
        if share < p["line_wall_overlap_share"]:
            return AR.outcome(dec, "failed", f"{target['id']} runs on beyond the drawn pair {rec.get('id')} (only {share:.0%} of it lies on the pair, "
                                             f"at least {p['line_wall_overlap_share']:.0%}): it carries more than that pair, it stays a wall")
        building["walls"] = [w for w in building["walls"] if w is not target]
        building.setdefault("agent_removed_walls", []).append({"wall": target, "role": role, "decision": dec.get("id"), "model": dec.get("model"),
                                                              "round": dec.get("round"), "label": dec.get("label"),
                                                              "reason": str(dec.get("reason") or "")[:300]})
        return AR.outcome(dec, "applied", f"{target['id']} is {role}, no room needs it: removed (its record is kept in agent_removed_walls)",
                          {"role": ["wall", role], "wall": target["id"]})
    return AR.outcome(dec, "confirmed", f"{e.get('target')} is {was or 'a wall'} already: nothing to change")


# ------------------------------------------------------------------------------------------------------ room_add
def room_face(building: dict, lid: str, point, lo: float, hi: float, p: dict) -> tuple:
    """``(polygon ring, area, why)``: the closed face of the level's walls round ``point`` (the wall centre lines noded and polygonized, the
    face cut back by half the walls' thickness), with its area inside ``[lo, hi]`` m2; ``(None, None, why)`` otherwise."""
    from shapely.geometry import LineString, Point
    from shapely.ops import polygonize, unary_union

    walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
    if not walls:
        return None, None, f"{lid} has no wall to close a room with"
    thick = sorted(float(w.get("thickness") or p["build_wall_thickness_m"]) for w in walls)[len(walls) // 2]
    faces = list(polygonize(unary_union([LineString([tuple(w["start"]), tuple(w["end"])]) for w in walls])))
    pt = Point(point[0], point[1])
    hit = [f for f in faces if f.contains(pt)]
    if not hit:
        return None, None, "no closed face of the walls holds the label"
    face = min(hit, key=lambda f: f.area).buffer(-thick / 2.0)
    if face.is_empty or face.geom_type != "Polygon":
        return None, None, "the face of the walls round the label is too thin to hold a room"
    if not lo <= face.area <= hi:
        return None, round(face.area, 3), f"the closed face round the label is {face.area:.1f} m2, outside {lo:.1f} to {hi:.1f} m2"
    ring = [[round(x, 4), round(y, 4)] for x, y in list(face.exterior.coords)[:-1]]
    return ring, round(face.area, 3), None


def add_room(building: dict, dec: dict, params: dict) -> dict:
    """``room_add`` applied (module docstring)."""
    from shapely.geometry import Point, Polygon

    from wenart import building as B

    p = _p()
    e = dec["effect"]
    lid, at = e.get("level"), e.get("at")
    if not lid or not at:
        return AR.outcome(dec, "failed", "the label has no place in the building frame")
    rooms = [r for r in building.get("rooms") or [] if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3]
    for r in rooms:
        g = Polygon(r["polygon"])
        if g.is_valid and g.contains(Point(at[0], at[1])):
            return AR.outcome(dec, "confirmed", f"{r['id']} ({r.get('label')}) covers the label of {e.get('target')} already")
    lo, hi = p[f"room_{e['size']}_m2"]
    ring, area, why = room_face(building, lid, at, lo, hi, p)
    if ring is None:
        return AR.outcome(dec, "failed", f"{e.get('target')}: {why}")
    g = Polygon(ring)
    for r in rooms:
        o = Polygon(r["polygon"])
        if o.is_valid and g.intersection(o).area > p["room_overlap_max"] * g.area:
            return AR.outcome(dec, "failed", f"the face round {e.get('target')} overlaps the room {r['id']}: not added")
    n = sum(1 for r in building.get("rooms") or [] if str(r.get("id", "")).startswith(f"r_{lid}_a")) + 1
    label = str(e.get("label") or "").strip()
    ev = AR.evidence(dec, "reading_agent_room")
    ev.update(entity=e.get("target"), text=label, note=f"the label {label!r} ({e.get('target')}) inside the closed face of the walls of {lid}: "
                                                      f"{area:.1f} m2 ({e['size']}); {dec.get('reason')}")
    room = {"id": f"r_{lid}_a{n}", "level_id": lid, "label": label.title(), "label_raw": label, "room_type": B.room_type_for(label, area),
            "polygon": ring, "area_computed": area, "area_label": None, "status": "unverified", "inferred": True, "evidence": [ev],
            "adjusted_by_ai": AR.adjusted(dec, "reading_agent_room", {"added": [None, f"r_{lid}_a{n}"]})}
    building.setdefault("rooms", []).append(room)
    return AR.outcome(dec, "applied", f"{room['id']}: {label!r}, {area:.1f} m2 on {lid} (the closed face round the label)", {"room": room["id"]})


# ------------------------------------------------------------------------------------------------------ opening_add
def add_opening(building: dict, dec: dict, params: dict) -> dict:
    """``opening_add`` applied (module docstring)."""
    p = _p()
    e = dec["effect"]
    lid, at, kind = e.get("level"), e.get("place"), e.get("type")
    if not lid or not at:
        return AR.outcome(dec, "failed", "the gap has no place in the building frame")
    ops = [o for o in building.get("openings") or [] if o.get("level_id") == lid and o.get("center")]
    near = min(ops, key=lambda o: math.hypot(o["center"][0] - at[0], o["center"][1] - at[1]), default=None)
    if near is not None and math.hypot(near["center"][0] - at[0], near["center"][1] - at[1]) <= AR.params()["place_tol_m"]:
        if near.get("type") == kind:
            return AR.outcome(dec, "confirmed", f"{near['id']} is a {kind} there already")
        return AR.retype_opening(building, dict(dec, effect=dict(e, op="opening_type", target=near["id"])), AR.params())
    walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
    wall = min(walls, key=lambda w: _seg_dist(at, w["start"], w["end"]), default=None)
    if wall is None or _seg_dist(at, wall["start"], wall["end"]) > float(wall.get("thickness") or p["build_wall_thickness_m"]) / 2.0 + p["opening_wall_reach_m"]:
        return AR.outcome(dec, "failed", f"no wall of {lid} lies within {p['opening_wall_reach_m']:.1f} m of {e.get('target')}: nothing to cut it in")
    (x0, y0), (x1, y1) = wall["start"], wall["end"]
    ln = _wall_length(wall)
    t = max(0.0, min(1.0, ((at[0] - x0) * (x1 - x0) + (at[1] - y0) * (y1 - y0)) / (ln * ln)))
    centre = [round(x0 + (x1 - x0) * t, 4), round(y0 + (y1 - y0) * t, 4)]
    width = float(e.get("width") or p["opening_width_door_m" if kind == "door" else "opening_width_window_m"])
    wmin = p["build_opening_width_min_m"]
    width = round(min(max(width, wmin), max(wmin, ln - p["build_opening_margin_m"])), 3)
    h = float(wall.get("height") or p["build_wall_height_m"])
    rp = AR.params()
    n = sum(1 for o in building.get("openings") or [] if str(o.get("id", "")).startswith(f"o_{lid}_a")) + 1
    ev = AR.evidence(dec, "reading_agent_opening")
    ev.update(entity=e.get("target"), note=f"the {kind} at {e.get('target')} (a gap or drawn symbol the reader pointed at): {dec.get('reason')}")
    o = {"id": f"o_{lid}_a{n}", "type": kind, "level_id": lid, "wall_id": wall["id"], "center": centre, "width": width,
         "height": min(rp["window_height_m"], h - rp["window_sill_m"]) if kind == "window" else min(rp["door_height_m"], h),
         "sill_height": rp["window_sill_m"] if kind == "window" else 0.0, "swing_side": None, "status": "unverified", "inferred": True,
         "assumed": ["height", "sill_height"] + (["width"] if not e.get("width") else []), "evidence": [ev],
         "adjusted_by_ai": AR.adjusted(dec, "reading_agent_opening", {"added": [None, f"o_{lid}_a{n}"]})}
    building.setdefault("openings", []).append(o)
    return AR.outcome(dec, "applied", f"{o['id']}: a {kind} of {width:.2f} m in {wall['id']} at {e.get('target')}", {"opening": o["id"]})
