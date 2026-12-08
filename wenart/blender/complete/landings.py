"""F1 item 6: a door above the ground gets what it steps onto (switch ``f1_door_landing``, lesson UL723).

A door in an outer wall of an upper storey that has nothing outside to step onto (no balcony or terrace of its storey, not the
roof of the storey under it: ``reading_check.structure.doors_into_air``, the reading check's own rule 1) is a French window or
a balcony door whose balcony the drawing does not show. The build completes a landing: a room of type ``balcony`` outside the
door, ``landing_depth_m`` deep from the wall's outer face and the door's width plus ``landing_side_m`` on each side wide, cut
back to the free ground outside the walls and rooms of the storey (a landing that would hold less than ``landing_min_m2``,
or whose door is outside no outline, is not built). It is ``inferred`` with the door id, the rule and the reason, listed as
``door_landing`` in ``building["completions"]``; the slab completion (``f1_slab_cover``, run after it) gives it a floor and the
balcony machinery its guard. A drawn wall, door or room is never changed. A door at the ground (its threshold over the terrain:
steps and plinth come from the level marks, the build's own terrain rule) is not touched. Pure (shapely); no AI."""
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


def complete(vb: dict, p: Optional[dict] = None) -> list:
    """Add a landing room outside every door of an upper storey that steps onto nothing (in place on ``vb``)."""
    from wenart.reading_check import structure as S

    p = p or C.params()
    made = []
    try:
        found = S.doors_into_air(vb)
    except Exception:  # noqa: BLE001 - a building the check cannot read has no door to complete
        return made
    if not found:
        return made
    rooms = list(vb.get("rooms") or [])
    walls = {w["id"]: w for w in vb.get("walls") or [] if w.get("id")}
    byid = {o["id"]: o for o in vb.get("openings") or []}
    depth, side, floor = float(p["landing_depth_m"]), float(p["landing_side_m"]), float(p["landing_min_m2"])
    for f in found:
        o = byid.get((f.get("element_ids") or [None])[0])
        w = walls.get((o or {}).get("wall_id"))
        pl = f.get("place")
        if o is None or w is None or not pl:
            continue
        lid = o["level_id"]
        (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
        length = math.hypot(x1 - x0, y1 - y0)
        if length < 1e-9:
            continue
        u = ((x1 - x0) / length, (y1 - y0) / length)
        n = (-u[1], u[0])
        c = o["center"]
        if (pl[0] - c[0]) * n[0] + (pl[1] - c[1]) * n[1] < 0:        # the side the door opens to (outside the outline)
            n = (-n[0], -n[1])
        half_t = float(w.get("thickness") or 0.2) / 2.0
        hw = float(o.get("width") or 0.9) / 2.0 + side
        a0 = (c[0] + n[0] * half_t, c[1] + n[1] * half_t)
        a1 = (c[0] + n[0] * (half_t + depth), c[1] + n[1] * (half_t + depth))
        zone = Polygon([(a0[0] - u[0] * hw, a0[1] - u[1] * hw), (a0[0] + u[0] * hw, a0[1] + u[1] * hw),
                        (a1[0] + u[0] * hw, a1[1] + u[1] * hw), (a1[0] - u[0] * hw, a1[1] - u[1] * hw)])
        cut = [q for q in (_poly(r.get("polygon") or []) for r in rooms if r.get("level_id") == lid) if q is not None]
        cut += [LineString([tuple(ww["start"][:2]), tuple(ww["end"][:2])]).buffer(float(ww.get("thickness") or 0.2) / 2.0,
                                                                                   cap_style=2)
                for ww in walls.values() if ww.get("level_id") == lid and ww.get("start") and ww.get("end")
                and ww["id"] != w["id"]]
        cut = [q for q in cut if q is not None and not q.is_empty]
        geom = zone.difference(unary_union(cut)) if cut else zone
        parts = [g for g in ([geom] if geom.geom_type == "Polygon" else list(getattr(geom, "geoms", [])))
                 if g.geom_type == "Polygon" and g.area > 1e-6]
        if not parts:
            continue
        front = Polygon([(c[0] + n[0] * (half_t + 0.05) - u[0] * 0.2, c[1] + n[1] * (half_t + 0.05) - u[1] * 0.2),
                         (c[0] + n[0] * (half_t + 0.05) + u[0] * 0.2, c[1] + n[1] * (half_t + 0.05) + u[1] * 0.2),
                         (c[0] + n[0] * (half_t + 0.35) + u[0] * 0.2, c[1] + n[1] * (half_t + 0.35) + u[1] * 0.2),
                         (c[0] + n[0] * (half_t + 0.35) - u[0] * 0.2, c[1] + n[1] * (half_t + 0.35) - u[1] * 0.2)])
        best = max(parts, key=lambda g: g.intersection(front).area)
        if best.area < floor or best.intersection(front).area < 0.02:
            continue
        ring = [[round(x, 3), round(y, 3)] for x, y in list(best.exterior.coords)[:-1]]
        k = sum(1 for r in rooms if str(r.get("id", "")).startswith(f"r_{lid}_landing")) + 1
        reason = (f"door {o['id']} on {lid} opens to nothing to step onto (no balcony or terrace drawn there, not the roof of "
                  f"the storey below): a landing of {best.area:.2f} m2 is completed outside it, {depth:.1f} m deep ({RULE})")
        room = {"id": f"r_{lid}_landing_{k}", "level_id": lid, "label": "Landing", "polygon": ring,
                "area_computed": round(best.area, 3), "room_type": "balcony", "has_documented_furniture": False,
                "status": "unverified", "inferred": True,
                "inference": {"rule": RULE, "door": o["id"], "reason": reason},
                "evidence": [C.evidence(RULE, reason)]}
        rooms.append(room)
        made.append(C.record(vb, RULE, "door_landing", lid, [room["id"], o["id"]], reason, {"area_m2": round(best.area, 3)}))
    if made:
        vb["rooms"] = rooms
    return made
