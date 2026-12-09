"""F1 item 6: a door above the ground gets what it steps onto (switch ``f1_door_landing``, lessons UL723 and UL725).

A DRAWN door (swing arc, door block or leaves: ``architect_actions.drawn_door_evidence``) of an upper storey that has nothing
outside to step onto (no balcony or terrace of its storey, not the roof of the storey under it:
``reading_check.structure.doors_into_air``, the reading check's own rule 1), whose width lies inside the door range
(``landing_door_min_m`` to ``landing_door_max_m``), may get a landing: a room of type ``balcony`` outside the door,
``landing_depth_m`` deep from the wall's outer face and the door's width plus ``landing_side_m`` on each side wide, cut back to
the free ground outside the walls and rooms of the storey (a landing that would hold less than ``landing_min_m2``, or whose
door is outside no outline, is not built).

It is the architect's option ``door_landing`` of question E1 (review of 8 Dec 2026: the build never lands a door on its own):
E1 asks and decides first (a window, a French window with a guard, a landing, keep), the build carries the answer out, and
``complete.run(vb, out, "landing_slabs")`` gives the new room its floor. A door without drawn evidence (a gap, a door the
reading or a rule inferred) is never given a landing; neither is a door too narrow or too wide for a door. The room is
``inferred`` with the door id, the rule and the reason, listed as ``door_landing`` in ``building["completions"]``. A drawn
wall, door or room is never changed. A door at the ground (its threshold over the terrain: steps and plinth come from the
level marks, the build's own terrain rule) is not touched. Pure (shapely); no AI."""
from __future__ import annotations

import math
from typing import Optional

from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from wenart.blender import complete as C

RULE = "f1_door_landing"


def _poly(points) -> Optional[Polygon]:
    try:
        p = Polygon([(float(x), float(y)) for x, y, *_ in points])
    except (TypeError, ValueError):
        return None
    return p if p.is_valid else p.buffer(0)


def door_range(o: dict, p: dict) -> Optional[str]:
    """Why the width of ``o`` is no door's (None when it lies inside the door range)."""
    w = float(o.get("width") or 0.0)
    lo, hi = float(p["landing_door_min_m"]), float(p["landing_door_max_m"])
    if w < lo - 1e-9 or w > hi + 1e-9:
        return f"{o.get('id')} is {w:.2f} m wide: outside the door range {lo:.2f} to {hi:.2f} m"
    return None


def land_door(vb: dict, door_id: str, p: Optional[dict] = None, answer: str = "") -> tuple:
    """``(record, reason)``: the landing room outside the door ``door_id`` (added to ``vb["rooms"]``, a new list) and its
    record; ``(None, why)`` when none is built: no such door, no drawn door evidence, a width outside the door range, a
    door that steps onto something or at the ground, a zone with no free ground."""
    from wenart.blender import architect_actions as AA
    from wenart.ingest import rule_guards as RG
    from wenart.reading_check import structure as S

    p = p or C.params()
    if not RG.active("f1_door_landing", vb):
        return None, "the rule f1_door_landing is switched off"
    o = next((x for x in vb.get("openings") or [] if x.get("id") == door_id), None)
    if o is None or o.get("type") != "door":
        return None, f"no door {door_id}"
    veto = C.agent_vetoes(vb, door_id=door_id)           # round R2 (item 4): the reasoning reader's veto of this door's landing
    if any("door_landing" in (v.get("kinds") or []) for v in veto):
        row = next(v for v in veto if "door_landing" in (v.get("kinds") or []))
        vb.setdefault("agent_completion_skips", []).append({"kind": "door_landing", "door": door_id, "veto": row.get("id"),
                                                            "reason": C.veto_line(row, f"landing of door {door_id}")})
        return None, C.veto_line(row, f"landing of door {door_id}")
    drawn = AA.drawn_door_evidence(o)
    if not drawn:
        return None, f"{door_id} has no drawn door evidence (no swing arc, block or leaves): it is never given a landing"
    why = door_range(o, p)
    if why:
        return None, why
    try:
        found = [f for f in S.doors_into_air(vb) if (f.get("element_ids") or [None])[0] == door_id]
    except Exception as exc:  # noqa: BLE001 - a building the check cannot read has no door to complete
        return None, f"the reading check could not read the building: {type(exc).__name__}"
    if not found:
        return None, f"{door_id} does not open into the air (something is outside to step onto, or it is at the ground)"
    f = found[0]
    rooms = list(vb.get("rooms") or [])
    walls = {w["id"]: w for w in vb.get("walls") or [] if w.get("id")}
    w = walls.get(o.get("wall_id"))
    pl = f.get("place")
    if w is None or not pl:
        return None, f"{door_id} has no wall or no outside side"
    depth, side, floor = float(p["landing_depth_m"]), float(p["landing_side_m"]), float(p["landing_min_m2"])
    lid = o["level_id"]
    (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
    length = math.hypot(x1 - x0, y1 - y0)
    if length < 1e-9:
        return None, f"the wall of {door_id} has no length"
    u = ((x1 - x0) / length, (y1 - y0) / length)
    n = (-u[1], u[0])
    c = o["center"]
    if (pl[0] - c[0]) * n[0] + (pl[1] - c[1]) * n[1] < 0:        # the side the door opens to (outside the outline)
        n = (-n[0], -n[1])
    half_t = float(w.get("thickness") or p["fallback_wall_thickness_m"]) / 2.0
    hw = float(o.get("width") or p["fallback_opening_width_m"]) / 2.0 + side
    a0 = (c[0] + n[0] * half_t, c[1] + n[1] * half_t)
    a1 = (c[0] + n[0] * (half_t + depth), c[1] + n[1] * (half_t + depth))
    zone = Polygon([(a0[0] - u[0] * hw, a0[1] - u[1] * hw), (a0[0] + u[0] * hw, a0[1] + u[1] * hw),
                    (a1[0] + u[0] * hw, a1[1] + u[1] * hw), (a1[0] - u[0] * hw, a1[1] - u[1] * hw)])
    cut = [q for q in (_poly(r.get("polygon") or []) for r in rooms if r.get("level_id") == lid) if q is not None]
    cut += [LineString([tuple(ww["start"][:2]), tuple(ww["end"][:2])]).buffer(float(ww.get("thickness") or p["fallback_wall_thickness_m"]) / 2.0,
                                                                               cap_style=2)
            for ww in walls.values() if ww.get("level_id") == lid and ww.get("start") and ww.get("end")
            and ww["id"] != w["id"]]
    cut = [q for q in cut if q is not None and not q.is_empty]
    geom = zone.difference(unary_union(cut)) if cut else zone
    parts = [g for g in ([geom] if geom.geom_type == "Polygon" else list(getattr(geom, "geoms", [])))
             if g.geom_type == "Polygon" and g.area > 1e-6]
    if not parts:
        return None, f"no free ground outside {door_id}"
    front = Polygon([(c[0] + n[0] * (half_t + 0.05) - u[0] * 0.2, c[1] + n[1] * (half_t + 0.05) - u[1] * 0.2),
                     (c[0] + n[0] * (half_t + 0.05) + u[0] * 0.2, c[1] + n[1] * (half_t + 0.05) + u[1] * 0.2),
                     (c[0] + n[0] * (half_t + 0.35) + u[0] * 0.2, c[1] + n[1] * (half_t + 0.35) + u[1] * 0.2),
                     (c[0] + n[0] * (half_t + 0.35) - u[0] * 0.2, c[1] + n[1] * (half_t + 0.35) - u[1] * 0.2)])
    best = max(parts, key=lambda g: g.intersection(front).area)
    if best.area < floor or best.intersection(front).area < 0.02:
        return None, f"the free ground outside {door_id} is {best.area:.2f} m2: under the {floor:.2f} m2 a landing needs"
    ring = [[round(x, 3), round(y, 3)] for x, y in list(best.exterior.coords)[:-1]]
    k = sum(1 for r in rooms if str(r.get("id", "")).startswith(f"r_{lid}_landing")) + 1
    reason = (f"door {o['id']} on {lid} ({drawn}, {float(o.get('width') or 0):.2f} m) opens to nothing to step onto (no "
              f"balcony or terrace drawn there, not the roof of the storey below): a landing of {best.area:.2f} m2 is "
              f"completed outside it, {depth:.1f} m deep ({RULE}" + (f", the answer {answer}" if answer else "") + ")")
    room = {"id": f"r_{lid}_landing_{k}", "level_id": lid, "label": "Landing", "polygon": ring,
            "area_computed": round(best.area, 3), "room_type": "balcony", "has_documented_furniture": False,
            "status": "unverified", "inferred": True,
            "inference": {"rule": RULE, "door": o["id"], "reason": reason},
            "evidence": [C.evidence(RULE, reason)]}
    vb["rooms"] = rooms + [room]
    return C.record(vb, RULE, "door_landing", lid, [room["id"], o["id"]], reason, {"area_m2": round(best.area, 3)}), room["id"]


def complete(vb: dict, p: Optional[dict] = None, doors: tuple = ()) -> list:
    """Land the doors ``doors`` (ids; in place on ``vb``): the architect's answers carried out. None is landed on its own."""
    made = []
    for d in doors:
        rec, _why = land_door(vb, d, p)
        if rec:
            made.append(rec)
    return made
