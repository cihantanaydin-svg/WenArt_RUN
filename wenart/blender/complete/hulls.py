"""F1 item 4: the outer hull closed along the drawn lines (switch ``f1_hull_closed``, lesson UL722).

An outer wall of a storey that ends in the air a short way from another outer wall's end, with no door, window or passage
symbol in that gap and no open-air room (balcony, terrace, porch ...) beside it, is a gap the drawing does not explain: a
wall line the reader lost, not an opening. The build closes it with a wall on the straight line between the two ends (the
two ends are drawn; the line between them is the inferred part), of the thickness and the height of the walls it joins,
labelled ``inferred`` with the two wall ids, the gap's length and the rule (``completions`` kind ``hull_wall``). A gap longer
than ``hull_gap_max_m``, one whose line crosses a wall, one with an opening symbol within ``hull_open_m`` of its line and one
beside an open-air room stay as drawn. A drawn wall is never moved or deleted. Pure (shapely); no AI; no project name."""
from __future__ import annotations

import math
from typing import Optional

from shapely.geometry import LineString, Point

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


def free_ends(walls: list, tol: float) -> list:
    """``[(wall, which, point)]``: ends of outer walls that touch no other wall of the storey (``tol`` plus half the
    other wall's thickness)."""
    segs = [(w, _seg(w)) for w in walls]
    out = []
    for w, s in segs:
        if s is None or not w.get("exterior"):
            continue
        for which, pt in (("start", s.coords[0]), ("end", s.coords[-1])):
            p = Point(pt)
            if not any(o is not w and so is not None
                       and so.distance(p) <= tol + float(o.get("thickness") or 0.2) / 2.0 for o, so in segs):
                out.append((w, which, pt))
    return out


def gaps(building: dict, p: Optional[dict] = None) -> list:
    """The unexplained gaps in the outer hull of every storey: ``[{"level_id", "a", "b", "wall_a", "wall_b", "length"}]``."""
    from wenart.blender import outdoor as OD

    p = p or C.params()
    tol = float(p["hull_join_m"])
    out = []
    for lv in building.get("levels") or []:
        lid = lv.get("id")
        walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
        ends = free_ends(walls, tol)
        if len(ends) < 2:
            continue
        opens = [o for o in building.get("openings") or [] if o.get("level_id") == lid and o.get("center")]
        air = [r for r in building.get("rooms") or [] if r.get("level_id") == lid and OD.open_air_room(r)
               and len(r.get("polygon") or []) >= 3]
        from shapely.geometry import Polygon
        air_polys = []
        for r in air:
            try:
                air_polys.append(Polygon(r["polygon"]).buffer(float(p["hull_open_m"])))
            except (TypeError, ValueError):
                continue
        segs = [(w, _seg(w)) for w in walls]
        inner = []                  # the rooms shrunk by a wall's half thickness: a wall on the hull cuts none of them
        for r in building.get("rooms") or []:
            if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3:
                try:
                    q = Polygon(r["polygon"]).buffer(-float(p["hull_inset_m"]))
                except (TypeError, ValueError):
                    continue
                if not q.is_empty:
                    inner.append(q)
        best = {}
        for i, (wa, _, pa) in enumerate(ends):
            near = [(math.hypot(pa[0] - pb[0], pa[1] - pb[1]), j) for j, (wb, _, pb) in enumerate(ends)
                    if j != i and wb is not wa]
            if near:
                best[i] = min(near)
        for i, (d, j) in sorted(best.items()):
            if i > j or best.get(j, (None, None))[1] != i or not (tol < d <= float(p["hull_gap_max_m"])):
                continue
            wa, _, pa = ends[i]
            wb, _, pb = ends[j]
            line = LineString([pa[:2], pb[:2]])
            if any(so is not None and so is not None and o is not wa and o is not wb and line.crosses(so)
                   for o, so in segs):
                continue
            if any(Point(o["center"][:2]).distance(line) <= float(p["hull_open_m"]) for o in opens):
                continue
            if any(ap.intersects(line) for ap in air_polys):
                continue
            if any(q.intersection(line).length > 0.05 for q in inner):
                continue
            out.append({"level_id": lid, "a": [round(pa[0], 4), round(pa[1], 4)], "b": [round(pb[0], 4), round(pb[1], 4)],
                        "wall_a": wa["id"], "wall_b": wb["id"], "length": round(d, 3)})
    return out


def complete(vb: dict, p: Optional[dict] = None) -> list:
    """Close the unexplained gaps of the outer hull (in place on ``vb``: ``vb["walls"]`` is replaced by a longer list)."""
    p = p or C.params()
    made = []
    rows = gaps(vb, p)
    if not rows:
        return made
    walls = list(vb.get("walls") or [])
    byid = {w["id"]: w for w in walls}
    for g in rows:
        wa, wb = byid[g["wall_a"]], byid[g["wall_b"]]
        n = sum(1 for w in walls if str(w.get("id", "")).startswith(f"w_{g['level_id']}_f1_")) + 1
        reason = (f"the outer hull of {g['level_id']} is open {g['length']:.2f} m between the ends of {g['wall_a']} and "
                  f"{g['wall_b']}, with no door, window or passage symbol and no open-air room beside it: a wall is completed "
                  f"on the straight line between the two ends, as thick and as high as the walls it joins ({RULE})")
        wid = f"w_{g['level_id']}_f1_{n}"
        new = {"id": wid, "level_id": g["level_id"], "start": g["a"], "end": g["b"],
               "thickness": float(wa.get("thickness") or wb.get("thickness") or 0.2),
               "height": wa.get("height") or wb.get("height"), "exterior": True, "status": "unverified", "inferred": True,
               "inference": {"rule": RULE, "reason": reason, "wall_a": g["wall_a"], "wall_b": g["wall_b"],
                             "length_m": g["length"]},
               "evidence": [C.evidence(RULE, reason)]}
        if new["height"] is None:
            del new["height"]
        walls.append(new)
        made.append(C.record(vb, RULE, "hull_wall", g["level_id"], [wid], reason, {"length_m": g["length"]}))
    vb["walls"] = walls
    return made
