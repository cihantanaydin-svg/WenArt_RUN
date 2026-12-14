"""A band round the top storey's rooms that no text names is its terrace (13 Dec 2026, structure round S2, review pass 2).

Why: round S2 builds a wall on its drawn angle, so the stepped pieces of a wall that left a 2 cm gap at a corner now
meet: an outer band the drawing draws round the rooms of the top storey (between their walls and a drawn outer line,
a parapet or a railing) was open to the outside in the old reading and is closed now, a 40 m2 room 'Alan' the reading
took for indoor space. Its walls to the bedroom beside it turned interior, the bedroom's window moved to the band's
outer wall, and two checks (daylight, window on the wrong elevation) fired. The band is no room: nothing names it,
nothing stands in it, no window or door of the drawing is in its outer wall, and nothing lies above it.

Rule (every project; ``apply`` on the building, before the completion rules): a room of the top storey (the level with
the highest ``order``)

- no text names (``room_names.unnamed``) and no type (``edge_guards.UNTYPED``), with no typed piece of furniture in it
  (the small untyped symbols a terrace holds, planters and lamps, are no furniture),
- that is a band: no point of it farther than ``HALF_WIDTH_MAX_M`` from its edge (a disc of that radius does not fit),
  filling at most ``FILL_MAX`` of its convex hull, with at least ``WRAPS_MIN`` other room of the storey inside that
  hull (it runs round rooms, it is no room beside them),
- whose outer edge (the stretches no other room of the storey lies beside, within ``OPENING_NEAR_M``, that lie on the
  storey's outer outline, the rooms closed over their walls) is at least ``OUTER_SHARE_MIN`` of its perimeter: a band
  that has the outside along a good part of its length, not a corridor between rooms with one short end on the facade
  (when round S3's drawn outer line is merged, the outer edge is that line; until then it is the outline),
- whose outer edge holds no window and no door of the drawing (a facade with drawn openings is indoor space; the
  openings between the band and a room do not count: they are the room's own),

is an open space the storey does not use as a floor, and the roof model decides which (trust order: the vector section
draws the roof, the plan draws the band): when a closed roof lies over at least ``ROOF_COVER_MIN`` of the band (inside
the roof's outline, in no roof opening: ``edge_guards.roof_cover``) it is an **eaves void**, ``room_type: void`` (the
type ``slab_no_types`` and the completion already treat as no floor: no floor area, no furniture, no guards; its outer
walls stay full walls that the roof cuts to knee walls and gable ends); otherwise (a roof opening over it, no roof over
it, no roof model of the storey) it is a **terrace**, ``room_type: terrace``: open air, its open edges are guards
(``edge_guards``), the bedroom beside it looks onto a balcony face. Either way: ``type_inferred`` (method ``open_ring``,
the decision, the roof cover and the measures), an ``inferred`` evidence item, ``room_type_drawn``, and a record in
``level_inference.open_ring``; the switch is the rule ``open_ring`` (``rule_guards``). A level that is not the top, a
band with a drawn window in its facade, or a corridor with little outer edge, is left as read.

Residual risk: a windowless, unnamed 1.2 m corridor along the whole facade (no other room beside its outer side) cannot
be told from a terrace or an eaves void by its shape; only a drawn window or door in its outer wall, or a text, protects
it (inferred windows do not count). The records name every band typed, so a review sees it.

How: pure on the building JSON, shapely only; no AI.
"""
from __future__ import annotations

from typing import Optional

from shapely.geometry import Point, Polygon

HALF_WIDTH_MAX_M = 1.5          # a band: no disc of this radius fits in it
FILL_MAX = 0.5                  # a band fills at most this share of its convex hull ...
WRAPS_MIN = 1                   # ... and runs round at least this many other rooms of the storey
OPENING_NEAR_M = 0.35           # an opening this near an edge is on it (a wall's half thickness and the reading's slack)
WRAP_SHARE = 0.5                # a room is inside the hull when this share of it is
OUTER_SHARE_MIN = 0.3           # the band's outer edge is at least this share of its perimeter ...
OUTLINE_CLOSE_M = 0.3           # ... on the storey's outline (the rooms closed over walls up to twice this thick)
BAND_FACE_MIN = 0.8             # a wall is exterior when the band is its face over at least this share of its length (a wall
                                # that is half the band's wall and half a terrace's keeps its flag)
ROOM_SIDE_MIN_M = 0.5           # a wall with an indoor room on one side and an open-air room (a terrace, a balcony) on the other along
                                # at least this length is that room's wall, never flagged (a terrace parapet is not a room's wall)
ROOF_COVER_MIN = 0.5            # a closed roof over at least this share of the band: an eaves void; else a terrace
                                # (the value of ``edge_guards.ROOF_COVER_MIN``: one number for the guards and for this)
RULE = "open_ring"
TERRACE = "terrace"
VOID = "void"


def _poly(room: dict) -> Optional[Polygon]:
    from wenart.ingest import completion as CP
    return CP._poly(room.get("polygon"))


def _top_level(b: dict) -> Optional[str]:
    """The storey nothing lies above: the highest ``order`` among the levels that hold rooms."""
    with_rooms = {r.get("level_id") for r in b.get("rooms") or []}
    levels = [lv for lv in b.get("levels") or [] if lv.get("id") in with_rooms and lv.get("order") is not None]
    return max(levels, key=lambda lv: lv["order"])["id"] if levels else None


def measures(p: Polygon, others: list) -> dict:
    """What makes a band of ``p`` (the shape tests of the module docstring), with the numbers."""
    hull = p.convex_hull
    wrapped = [q for q in others if q.area > 0 and q.intersection(hull).area >= WRAP_SHARE * q.area]
    return {"disc_fits": not p.buffer(-HALF_WIDTH_MAX_M).is_empty,
            "fill": round(p.area / hull.area, 3) if hull.area > 0 else 1.0, "wraps": len(wrapped),
            "area_m2": round(p.area, 2), "half_width_max_m": HALF_WIDTH_MAX_M}


def outer_share(p: Polygon, rooms: list) -> float:
    """The share of ``p``'s perimeter that is outer edge: no room of ``rooms`` (every other room of the storey) within
    ``OPENING_NEAR_M``, and within ``OPENING_NEAR_M`` of the storey's outline (``p`` and ``rooms`` closed over their walls)."""
    from shapely.ops import unary_union

    closed = unary_union([p] + list(rooms)).buffer(OUTLINE_CLOSE_M, join_style=2).buffer(-OUTLINE_CLOSE_M, join_style=2)
    rings = [g.exterior for g in getattr(closed, "geoms", [closed]) if g.geom_type == "Polygon"]
    if not rings or p.length <= 0:
        return 0.0
    edge = p.boundary.intersection(unary_union(rings).buffer(OPENING_NEAR_M))
    if rooms:
        edge = edge.difference(unary_union(rooms).buffer(OPENING_NEAR_M))
    return round(edge.length / p.length, 3)


def is_band(p: Polygon, others: list, rooms: Optional[list] = None) -> bool:
    """The shape tests; ``rooms`` (every other room of the storey) adds the outer-edge share when given."""
    m = measures(p, others)
    if m["disc_fits"] or m["fill"] > FILL_MAX or m["wraps"] < WRAPS_MIN:
        return False
    return rooms is None or outer_share(p, rooms) >= OUTER_SHARE_MIN


def _drawn_on_outer_edge(b: dict, lid: str, p: Polygon, others: list) -> list:
    """The drawn windows and doors on the band's edge that no other room of the storey shares (its outer edge)."""
    out = []
    for o in b.get("openings") or []:
        if o.get("level_id") != lid or o.get("inferred") or not o.get("center"):
            continue
        c = Point(o["center"][:2])
        if p.boundary.distance(c) <= OPENING_NEAR_M and all(q.boundary.distance(c) > OPENING_NEAR_M for q in others):
            out.append(o.get("id"))
    return out


def _wall_faces_band(w: dict, p: Polygon, rooms: list, indoor: Optional[list] = None, open_air: Optional[list] = None) -> bool:
    """True when wall ``w`` stands between the band ``p`` and a room of the storey over at least ``BAND_FACE_MIN`` of its
    length: the band's face of it is the weather side. The rule under the share: a wall with an indoor room (``indoor``)
    on one side and an open-air room (``open_air``: a terrace, a balcony) on the other over ``ROOM_SIDE_MIN_M`` or more is
    that room's wall, never flagged whatever the band's share of it (the share is the second guard)."""
    (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
    length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    if length < 2 * OPENING_NEAR_M:
        return False
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    reach = float(w.get("thickness") or 0.2) / 2.0 + 0.05
    k = max(3, int(length / 0.25))
    hit = room_side = 0
    for i in range(k):
        t = length * (i + 0.5) / k
        cx, cy = x0 + ux * t, y0 + uy * t
        a, c = Point(cx - uy * reach, cy + ux * reach), Point(cx + uy * reach, cy - ux * reach)
        if (p.contains(a) and any(q.contains(c) for q in rooms)) or (p.contains(c) and any(q.contains(a) for q in rooms)):
            hit += 1
        if indoor and open_air and ((any(q.contains(a) for q in indoor) and any(q.contains(c) for q in open_air))
                                    or (any(q.contains(c) for q in indoor) and any(q.contains(a) for q in open_air))):
            room_side += 1
    if room_side * (length / k) >= ROOM_SIDE_MIN_M:
        return False
    return hit >= BAND_FACE_MIN * k


def _reopen_terraces(b: dict, lid: str, changed: set) -> list:
    """The roof's terrace openings of level ``lid`` whose room has a wall in ``changed``, derived again with the walls' new
    flags (``to_building.terrace_opening``: a wall that became exterior is a parapet of the opening); the records."""
    roof = b.get("roof") if isinstance(b.get("roof"), dict) else None
    if not roof or not changed:
        return []
    from wenart.sheets import to_building as TB
    walls = [w for w in b.get("walls") or [] if w.get("level_id") == lid]
    out = []
    for o in roof.get("openings") or []:
        room = next((r for r in b.get("rooms") or [] if r.get("id") == o.get("room_id")), None)
        if o.get("kind") != "terrace" or room is None or room.get("level_id") != lid:
            continue
        polygon, parapets = TB.terrace_opening(room, walls, roof.get("outline"))
        if parapets != list(o.get("parapet_wall_ids") or []) or polygon != o.get("polygon"):
            out.append({"opening": o["id"], "room": room["id"], "parapet_wall_ids": [list(o.get("parapet_wall_ids") or []), parapets]})
            o["polygon"], o["parapet_wall_ids"] = polygon, parapets
    return out


def apply(b: dict, warn=None) -> list:
    """Type the top storey's bands (module docstring), in place; one record per room, also in ``level_inference``."""
    from wenart.ingest import completion as CP, edge_guards as EG, room_names as RN, rule_guards as RG

    lid = _top_level(b)
    if lid is None:
        return []
    rooms = [r for r in b.get("rooms") or [] if r.get("level_id") == lid and _poly(r) is not None]
    typed = {f.get("room_id") for f in b.get("furniture") or []
             if f.get("level_id") == lid and str(f.get("type") or "") not in EG.UNTYPED}
    out = []
    model = EG.roof_model_of(b, warn, "open_ring")
    for r in rooms:
        if not RN.unnamed(r) or str(r.get("room_type") or "") not in EG.UNTYPED or r["id"] in typed:
            continue
        p = _poly(r)
        others = [_poly(x) for x in rooms if x is not r and str(x.get("room_type") or "") not in CP.OPEN_AIR]
        every = [_poly(x) for x in rooms if x is not r]
        if not is_band(p, others, every):
            continue
        drawn = _drawn_on_outer_edge(b, lid, p, others)
        if drawn or RG.blocked("open_ring", b, {"level_id": lid, "room": r["id"]}):
            continue
        m = measures(p, others)
        m["outer_share"] = outer_share(p, every)
        cover = EG.roof_cover(b, lid, p, model)
        m["roof_cover"] = cover
        void = cover is not None and cover >= ROOF_COVER_MIN
        kind = VOID if void else TERRACE
        what = (f"an eaves void: a closed roof lies over {cover:.0%} of it (the roof model of {lid}, no roof opening "
                f"over it), so the storey has no floor there and its outer walls stay full walls the roof cuts" if void else
                "the storey's terrace, open air" + (f" (the roof covers {cover:.0%} of it)" if cover is not None else
                                                    " (no roof over it in the roof model)"))
        why = (f"{r['id']} ({m['area_m2']} m2) is a band round {m['wraps']} room(s) of the top storey {lid} (no disc "
               f"of {HALF_WIDTH_MAX_M} m fits, it fills {m['fill']:.2f} of its hull, {m['outer_share']:.0%} of its "
               f"perimeter is the storey's outer edge), no text names it, nothing typed stands in it, no window or door "
               f"of the drawing is in its outer edge: {what}, no indoor room (inferred)")
        r["room_type_drawn"] = r.get("room_type")
        r["room_type"] = kind
        r["type_inferred"] = {"method": "open_ring", "decision": "eaves_void" if void else "terrace", "reason": why, **m}
        r.setdefault("evidence", []).append({"file": (r.get("evidence") or [{}])[0].get("file"), "method": "inferred",
                                             "confidence": 0.6, "rule": RULE, "text": why})
        flagged = set()
        open_air = [_poly(x) for x in rooms if x is not r and str(x.get("room_type") or "") in CP.OPEN_AIR]
        for w in b.get("walls") or []:
            if w.get("level_id") == lid and not w.get("exterior") and w.get("start") and w.get("end") \
                    and _wall_faces_band(w, p, every, others, open_air):
                w["drawn_exterior"] = bool(w.get("exterior"))
                w["exterior"] = True
                earlier = w.get("adjusted_by_ai") if isinstance(w.get("adjusted_by_ai"), dict) else None
                w["adjusted_by_ai"] = {"by": "code", "rule": RULE, "changed": {"exterior": False},
                                       "reason": f"{w['id']} stands between {r['id']} ({kind}, open to the outside) and a room: "
                                                 f"the weather side is on the band's face, so the wall is exterior (inferred)"}
                if earlier:                         # the convention of the other stages: the earlier record is kept under ``previous``
                    w["adjusted_by_ai"]["previous"] = list(earlier.get("previous") or []) + [
                        {k: v for k, v in earlier.items() if k != "previous"}]
                flagged.add(w["id"])
        reopened = _reopen_terraces(b, lid, flagged)
        out.append({"room": r["id"], "level_id": lid, "decision": r["type_inferred"]["decision"], "reason": why,
                    "walls_exterior": sorted(flagged), "terrace_openings_redone": reopened, **m})
        if warn is not None:
            warn("open ring: " + why + (f"; {len(flagged)} wall(s) facing it are exterior ({', '.join(sorted(flagged))})"
                                        if flagged else ""))
    if out:
        b.setdefault("level_inference", {}).setdefault(RULE, []).extend(out)
    return out
