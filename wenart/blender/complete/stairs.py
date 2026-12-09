"""F1 item 2: a stair arrives on a floor and starts on one (switch ``f1_stair_arrival``, lesson UL720).

The build's stair check (``stair_access.fix_arrivals``) names a stair "open" when an end of it (the step-off at the top,
the step-on at the foot) does not lead into the main floor of its storey: the end lies in a room that has no door to the
rest of the floor (a stair hall, a lobby, a terrace), or on no floor at all (the storey draws nothing there), or on the
foot of the next stair. A refusal is no answer: the architect completes the stair, and says so. In this order (each step is
measured on the walk graph, a step stays only when the end then leads into the main floor, nothing else moves):

1. the stair continues: the arrival lies on the foot of the stair that goes on up from there (the area of its footprint
   covers ``stair_continue_share`` of the arrival): the visitor walks straight on; the foot of that stair is judged in its
   own row. Nothing is built, the continuation is recorded (``kind: stair_continues``).
2. a landing: the storey draws no floor at the end (less than ``STEP_OFF_M2`` of it): a room of room type ``stair`` is
   added that covers the end's area (``stair_patch_margin_m`` wider, outside the rooms and walls drawn) and a strip of
   the passage width towards the nearest main floor (at most ``stair_bridge_max_m`` away); ``kind: stair_landing``; the slab
   completion (``f1_slab_cover``) gives it a floor.
3. a passage: the end's floor is cut off from the main floor by a wall: an opening of ``stair_door_width_m`` is put in
   the nearest wall (within ``stair_door_search_m`` of the end) that has the end's floor on one side and a main floor on the
   other, clear of the openings drawn (``stair_wall_gap_m``); it is a passage (``type: opening``), ``inferred`` with the
   stair, the end and the rule (``kind: stair_passage``).

4. a floor of its own: no wall position within reach joins the end's floor to the main floor, and that floor is large
   (``stair_floor_min_m2``) or has an entrance door to the outside (a stair hall, a storage hall, a terrace with its own
   access): it is judged a floor of its own (``kind: stair_own_floor``), the way a twin house's floor is. This builds
   nothing: it is a judgement, not a fix. The build's row of a stair that only got this judgement says
   ``arrives_on_floor`` (review of 8 Dec 2026), never ``fixed``, and its reason names the area of the floor.

A drawn wall is never moved or deleted; a passage cuts an opening in it, the way a door does. A change that does not lead
the end into the main floor is not kept. No project, layer or block name; no AI. Pure (shapely)."""
from __future__ import annotations

import math
from typing import Optional

from shapely.geometry import LineString
from shapely.ops import unary_union

from wenart.blender import complete as C

RULE = "f1_stair_arrival"
ENDS = ("arrival", "start")


def _sa():
    from wenart.blender import stair_access as SA
    return SA


def _graph(SA, b: dict, level: dict, items: list, end: str):
    """The walk graph of the storey an end of the stair lies on (``assess``'s own call)."""
    if end == "arrival":
        up = SA.level_above(b, level)
        return up, SA.walk_graph(b, up, tops=SA._tops(items))
    return level, SA.walk_graph(b, level, items=items)


def continues(SA, b: dict, level: dict, rec: dict, p: dict) -> Optional[str]:
    """The id of the stair that goes on from the arrival of this one (its footprint covers ``stair_continue_share`` of the
    arrival area), or None."""
    area = (rec.get("ends") or {}).get("arrival")
    up = SA.level_above(b, level)
    if area is None or up is None or area.area <= 0:
        return None
    for it in SA.planned(b, up):
        if not it.get("plan"):
            continue
        a2 = SA.stair_area(it["plan"])
        if a2 is not None and a2.intersection(area).area >= float(p["stair_continue_share"]) * area.area:
            return it["piece"].get("id")
    return None


def _landing(SA, b: dict, side: dict, graph: dict, area, p: dict, pid: str, end: str, why: str) -> Optional[dict]:
    """A room of type ``stair`` over the end's area where no room is drawn (None when it would hold under STEP_OFF)."""
    lid = side["id"]
    cut = [pg for pg in graph["rooms"].values()]
    cut += [SA._wall_poly(w) for w in b.get("walls") or [] if w.get("level_id") == lid]
    cut = [c for c in cut if c is not None]
    zone = area.buffer(float(p["stair_patch_margin_m"]), join_style=2)
    mains = graph.get("mains") or ({graph["main"]} if graph.get("main") is not None else set())
    near = [op for i, op in enumerate(graph["opened"]) if graph["group"][i] in mains]
    if near:                    # a way of the stair's width to the nearest main floor: the landing reaches its walls
        from shapely.ops import nearest_points
        a, c = nearest_points(area, unary_union(near))
        if 0.0 < a.distance(c) <= float(p["stair_bridge_max_m"]):
            zone = zone.union(LineString([(a.x, a.y), (c.x, c.y)]).buffer(float(p["stair_door_width_m"]) / 2.0,
                                                                          cap_style=2))
    if cut:
        zone = zone.difference(unary_union(cut))
    parts = [g for g in SA._parts(zone) if g.intersection(area).area > 1e-6]
    if not parts:
        return None
    geom = max(parts, key=lambda g: g.intersection(area).area)
    if geom.intersection(area).area < SA.STEP_OFF_M2:
        return None
    ring = [[round(x, 3), round(y, 3)] for x, y in list(geom.exterior.coords)[:-1]]
    n = sum(1 for r in b.get("rooms") or [] if str(r.get("id", "")).startswith(f"r_{lid}_stair_landing")) + 1
    reason = (f"stair {pid}: {why}; no floor is drawn at its {end} on {lid}: a landing of {geom.area:.2f} m2 is completed "
              f"there ({RULE})")
    return {"id": f"r_{lid}_stair_landing_{n}", "level_id": lid, "label": "Stair landing", "polygon": ring,
            "area_computed": round(geom.area, 3), "room_type": "stair", "has_documented_furniture": False,
            "status": "unverified", "inferred": True,
            "inference": {"rule": RULE, "stair": pid, "end": end, "reason": reason},
            "evidence": [C.evidence(RULE, reason)]}


def _passage(SA, b: dict, side: dict, graph: dict, area, p: dict, pid: str, end: str, why: str) -> Optional[dict]:
    """The nearest wall position where an opening joins the end's floor to a main floor (None when none does)."""
    from wenart.blender import architect_actions as AA

    lid = side["id"]
    cores = [i for i, op in enumerate(graph["opened"]) if op.intersection(area).area >= SA.TOUCH_M2]
    if not cores:
        return None
    mine = {graph["group"][i] for i in cores}
    mains = set(graph.get("mains") or ({graph["main"]} if graph["main"] is not None else set()))
    targets = mains - mine
    if not targets:
        return None
    plan = AA.Plan(b)
    width = float(p["stair_door_width_m"])
    half = max(float(p["stair_probe_half_min_m"]), width / 2.0 - float(p["stair_probe_inset_m"]))
    extra, reach = float(p["stair_wall_extra_m"]), float(p["stair_wall_reach_m"])
    thick, edge = float(p["stair_wall_thickness_m"]), float(p["stair_door_edge_m"])
    search = float(p["stair_door_search_m"])
    step = float(p["stair_door_step_m"])
    gap = float(p["stair_wall_gap_m"])
    centre = area.centroid
    best = None
    opened = graph["opened"]
    for w in b.get("walls") or []:
        if w.get("level_id") != lid:
            continue
        a, u, length = AA.Plan.axis(w)
        if length < width + extra:
            continue
        ax, ay = a
        bx, by = ax + u[0] * length, ay + u[1] * length
        # distance of the area from the wall's line
        dx, dy = bx - ax, by - ay
        t0 = max(0.0, min(length, ((centre.x - ax) * u[0] + (centre.y - ay) * u[1])))
        if math.hypot(centre.x - (ax + u[0] * t0), centre.y - (ay + u[1] * t0)) > search + reach:
            continue
        n = (-u[1], u[0])
        face = float(w.get("thickness") or thick) / 2.0
        near = [o for o in b.get("openings") or [] if o.get("wall_id") == w.get("id")]
        t = width / 2.0 + edge
        while t <= length - width / 2.0 - edge:
            c = (ax + u[0] * t, ay + u[1] * t)
            d = math.hypot(c[0] - centre.x, c[1] - centre.y)
            if d <= search and all(abs(plan.t_of(w, o["center"]) - t) >= (float(o.get("width") or p["fallback_opening_width_m"]) + width) / 2.0 + gap
                                   for o in near if o.get("center")):
                groups = []
                for sgn in (1.0, -1.0):
                    p0 = (c[0] + n[0] * sgn * face, c[1] + n[1] * sgn * face)
                    p1 = (c[0] + n[0] * sgn * (face + SA.DOOR_APPROACH_M), c[1] + n[1] * sgn * (face + SA.DOOR_APPROACH_M))
                    rect = SA._poly([(p0[0] - u[0] * half, p0[1] - u[1] * half), (p0[0] + u[0] * half, p0[1] + u[1] * half),
                                     (p1[0] + u[0] * half, p1[1] + u[1] * half), (p1[0] - u[0] * half, p1[1] - u[1] * half)])
                    groups.append({graph["group"][i] for i, op in enumerate(opened)
                                   if rect is not None and op.intersection(rect).area >= SA.TOUCH_M2})
                if (groups[0] & mine and groups[1] & targets) or (groups[1] & mine and groups[0] & targets):
                    if best is None or d < best[0]:
                        best = (d, w, t, c)
            t += step
    if best is None:
        return None
    d, w, t, c = best
    reason = (f"stair {pid}: {why}; its {end} floor on {lid} is cut off from the main floor by wall {w['id']}: a passage "
              f"of {width:.2f} m is completed in it, {d:.1f} m from the stair ({RULE})")
    n = sum(1 for o in b.get("openings") or [] if str(o.get("id", "")).startswith(f"o_{lid}_f1_")) + 1
    return {"id": f"o_{lid}_f1_{n}", "type": "opening", "level_id": lid, "wall_id": w["id"],
            "center": [round(c[0], 4), round(c[1], 4)], "width": round(width, 3),
            "height": float(p["stair_door_height_m"]), "sill_height": None, "swing_side": None, "status": "unverified",
            "assumed": ["width", "height"], "inferred": True,
            "inference": {"rule": RULE, "stair": pid, "end": end, "reason": reason},
            "evidence": [C.evidence(RULE, reason)]}


def own_floor(SA, graph: dict, area, p: dict) -> Optional[str]:
    """Why the end's floor needs no way to the main floor (None when it does): it is a floor of its own, a large one
    (``stair_floor_min_m2`` of walkable floor in the cores it joins by doors) or one with an entrance door to the outside
    (a door whose other side is no room)."""
    cores = [i for i, op in enumerate(graph["opened"]) if op.intersection(area).area >= SA.TOUCH_M2]
    if not cores:
        return None
    mine = {graph["group"][i] for i in cores}
    m2 = sum(op.area for i, op in enumerate(graph["opened"]) if graph["group"][i] in mine)
    if m2 >= float(p["stair_floor_min_m2"]):
        return f"a floor of its own of {m2:.0f} m2 (at least {float(p['stair_floor_min_m2']):.0f} m2)"
    for d in graph["doors"]:
        if d.get("type") == "door" and None in d["rooms"] and any(graph["group"][i] in mine for s in d["touch"] for i in s):
            return f"a floor of its own with an entrance door to the outside ({d['id']})"
    return None


def complete_ends(building: dict, piece: dict, level: dict, items: list, why: str, p: Optional[dict] = None) -> dict:
    """Complete the ends of one open stair (module docstring), in place on ``building`` when it succeeds. Returns ``{"ok",
    "reason", "rec", "records"}``: ``ok`` true when both ends then lead into the floors (``rec`` the new ``assess``); a
    failure changes nothing."""
    SA = _sa()
    p = p or C.params()
    pid = piece.get("id")
    b = dict(building)
    b["rooms"] = list(building.get("rooms") or [])
    b["openings"] = list(building.get("openings") or [])
    rec = SA.assess(b, piece, level, items)
    if not rec.get("judged"):
        return {"ok": False, "reason": rec.get("note") or "not judged", "rec": rec, "records": []}
    steps = []                          # (kind, ids, reason)
    cont = None
    owned: set = set()
    # round R2 (item 4): the reasoning reader's accepted vetoes of this stair's completions (``agent_completions``): a vetoed kind is
    # skipped, the reason goes to the build log (``skipped``); the drawing is kept as it is
    vetoes = C.agent_vetoes(building, stair_id=pid)
    vetoed = {k: row for row in vetoes for k in row.get("kinds") or []}
    skipped: list = []

    def skip(kind: str, end: str) -> bool:
        row = vetoed.get(kind)
        if row is not None:
            skipped.append({"kind": kind, "stair": pid, "end": end, "veto": row.get("id"), "reason": C.veto_line(row, f"{kind} of stair {pid}")})
        return row is not None

    for end in ENDS:
        if rec[end]["ok"] is not False:
            continue
        if end == "arrival":
            if "stair_continues" in vetoed and continues(SA, b, level, rec, p) and skip("stair_continues", end):
                continue
            cont = continues(SA, b, level, rec, p)
            if cont:
                steps.append(("stair_continues", [pid, cont],
                              f"stair {pid}: its arrival lies on the foot of stair {cont}: the stair continues up there "
                              f"({RULE}); the foot of {cont} is judged in its own row"))
                continue
        side, graph = _graph(SA, b, level, items, end)
        area = rec["ends"][end]
        if rec[end]["floor_m2"] < SA.STEP_OFF_M2:
            if skip("stair_landing", end):
                continue
            room = _landing(SA, b, side, graph, area, p, pid, end, why)
            if room is None:
                continue
            b["rooms"].append(room)
            steps.append(("stair_landing", [room["id"]], room["inference"]["reason"]))
            rec = SA.assess(b, piece, level, items)
            if rec[end]["ok"] is not False:
                continue
            side, graph = _graph(SA, b, level, items, end)
            area = rec["ends"][end]
        if skip("stair_passage", end):
            continue
        o = _passage(SA, b, side, graph, area, p, pid, end, why)
        if o is None:
            own = own_floor(SA, graph, area, p)
            if own and not skip("stair_own_floor", end):
                owned.add(end)
                steps.append(("stair_own_floor", [pid], f"stair {pid}: {why}; no wall position within "
                              f"{float(p['stair_door_search_m']):.1f} m joins its {end} floor to the main floor, and it is "
                              f"{own}: it is judged a floor of its own, not a pocket ({RULE})"))
            continue
        b["openings"].append(o)
        steps.append(("stair_passage", [o["id"]], o["inference"]["reason"]))
        rec = SA.assess(b, piece, level, items)
    ok = all(rec[e]["ok"] is not False or (e == "arrival" and cont) or e in owned for e in ENDS)
    if skipped:
        building.setdefault("agent_completion_skips", []).extend(s_ for s_ in skipped if s_ not in building.get("agent_completion_skips", []))
    if not ok or not steps:
        return {"ok": False, "reason": "; ".join(sorted({s_["reason"] for s_ in skipped})), "rec": rec, "records": [], "skipped": skipped}
    building["rooms"] = b["rooms"]
    building["openings"] = b["openings"]
    wall_of = {o.get("id"): o.get("wall_id") for o in b["openings"]}
    records = [C.record(building, RULE, kind, level["id"], ids, reason,
                        {"stair": pid, **({"wall": wall_of.get(ids[0])} if kind == "stair_passage" else {})})
               for kind, ids, reason in steps]       # a passage names the drawn wall it is cut in (K4 asks about it)
    return {"ok": True, "reason": "; ".join(r["reason"] for r in records), "rec": rec, "records": records,
            "own_floor_only": all(kind == "stair_own_floor" for kind, _ids, _reason in steps), "skipped": skipped}
