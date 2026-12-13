"""R5 cause 3: the doors a drawing leaves out are completed from the twin (switch ``r5_door_from_twin``, lesson UL789).

Some plans draw no interior door at all (no swing arc, no door block, no gap): the drafter left the doors to the reader. The room
check then finds every room without a way in. This rule reads that as a CONVENTION of the plan, measured, never as a fact of the
building: a level with at least ``door_twin_rooms_min`` rooms and no drawn door or gap (``draws_door``: a door with a swing arc or
a block, a gap; a size tag alone, a lift's landing door and a door a rule inferred are no symbol) draws no doors. Each room of
such a level that needs one (the reading check's own ``DOOR_TYPES`` rule) and has none gets its way in from its TWIN: a room of
another level that draws doors, of the same type (or the same label) whose outline lies on this one in one of the eight frames
(repeated, mirrored about x or y, turned by a quarter, a half or three quarters) with an overlap of at least ``door_twin_iou_min``
and an area within ``door_twin_area_tol``. Each drawn door of the twin that touches it is carried over the frame to this level; it
is cut into the wall of this level that lies within ``door_twin_wall_reach_m`` of the carried place (and of this room), as wide
and as high as the twin's door, clear of the openings already there. The openings are ``inferred`` (rule, twin room, twin door,
frame and overlap as evidence), listed as ``door_from_twin`` in ``building["completions"]``.

Never on a level that draws its interior doors (one drawn interior door or gap is enough: the drawing then says where the doors are, and a
room without one is a finding for the reader, not a convention). Round R8 (cause 3): the ENTRANCE doors of the flats (a door onto the common
space, a stair or lift hall, or from a room through an outer wall to the outside, ``interior_doors``) are no interior doors: a plan that
draws them and no other door still draws no interior door, and completes from the twin flat's interior doors (carried only from a level that
draws interior doors); never for a room with no twin; never over an opening or on a wall too short.
A twin matches in PLACE: the frame of a source level is found for the whole flat (the offset that puts at least ``door_twin_votes_min`` of its
rooms on rooms of this level, ``level_frames``), and a room has a twin only where the carried source room lies on it. A carried door is cut only into an
INTERIOR wall: the room is on one side and a room of the same kind as the twin's neighbour on the other (never an outer wall, never a door to the
void); it is never cut over a window or another opening. The reasoning reader may propose the completion for one room (``v_completion``
kind ``door_from_twin`` pointing at the room id): the same function measures it, ``apply`` cuts the doors into the reading.
Pure (shapely); no AI. Not done: a balcony door where the plan has no twin (no drawn place to copy: the convention would be an
invented position)."""
from __future__ import annotations

import math
from typing import Optional

from shapely.geometry import LineString, Point, Polygon

from wenart.blender import complete as C

RULE = "r5_door_from_twin"
KIND = "door_from_twin"

# the eight frames of a plan: (name, matrix of (x, y) -> (a*x + b*y, c*x + d*y)); the first four keep the axes
FRAMES = (("repeat", (1, 0, 0, 1)), ("mirror_x", (-1, 0, 0, 1)), ("mirror_y", (1, 0, 0, -1)), ("turn_180", (-1, 0, 0, -1)),
          ("turn_90", (0, -1, 1, 0)), ("turn_270", (0, 1, -1, 0)), ("mirror_diagonal", (0, 1, 1, 0)), ("mirror_antidiagonal", (0, -1, -1, 0)))


def _poly(points) -> Optional[Polygon]:
    try:
        p = Polygon([(float(q[0]), float(q[1])) for q in points or []])
    except (TypeError, ValueError, IndexError):
        return None
    if len(p.exterior.coords) < 4:
        return None
    p = p if p.is_valid else p.buffer(0)
    return p if p.geom_type == "Polygon" and not p.is_empty else None


def _walls(vb: dict, lid: str) -> list:
    return [w for w in vb.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]


def _seg_dist(pt, a, b) -> float:
    return LineString([tuple(a[:2]), tuple(b[:2])]).distance(Point(pt[0], pt[1]))


def draws_door(o: dict) -> bool:
    """True when the opening ``o`` is DRAWN as a door or a gap: a door with a swing arc, a door block, door leaves, or an opening read
    from a drawn gap (method vector). A door size tag alone, a lift's landing door, a separator, an opening or door a rule inferred
    (a split hall, an inferred door) and the doors this rule makes are no drawn door."""
    if o.get("virtual") or o.get("lift_door") or o.get("type") not in ("door", "opening"):
        return False
    ev = [e for e in o.get("evidence") or [] if isinstance(e, dict)]
    if o.get("completed_by") == RULE or any(e.get("rule") == RULE for e in ev):
        return False
    if o.get("type") == "door":
        from wenart.blender import architect_actions as AA

        why = AA.drawn_door_evidence(o)
        return bool(why) and "size tag" not in why
    return not o.get("inferred") and any(e.get("method") == "vector" for e in ev)


def draws_door_sign(o: dict) -> bool:
    """Round R8 review (finding 4): the ONE definition of "the plan draws a door" for the reader's waivers: a drawn door or gap (``draws_door``), a
    door that only carries its size tag, a door read from a frame line that has a size tag. A lift's landing door, a virtual separator and an
    opening a rule inferred are none. ``door_from_twin`` itself keeps ``draws_door`` (a tag alone does not stop a completion: lesson UL789)."""
    if draws_door(o):
        return True
    return (o.get("type") in ("door", "opening") and bool(o.get("size_tag")) and not o.get("inferred") and not o.get("lift_door")
            and not o.get("virtual") and o.get("completed_by") != RULE)


def level_draws_doors(vb: dict, lid: str) -> int:
    """How many drawn doors or gaps the level has (``draws_door``)."""
    return sum(1 for o in vb.get("openings") or [] if o.get("level_id") == lid and draws_door(o))


def _centre(poly: Polygon) -> tuple:
    c = poly.centroid
    return (c.x, c.y)


def through_stairs(vb: dict, lid: str, p: dict) -> list:
    """Round R8 review (finding 1): ``[(id, Polygon)]``, the stair pieces of ``lid`` that run through the building: a stair whose footprint stands at
    the same place (centre within ``door_twin_through_stair_m``) on at least ``door_twin_through_stair_levels`` other storeys. A duplex or a house
    stair of one flat joins two storeys at most and is none of them. Limit (review of R8, P2-5): stacked duplexes, or a house stair over three storeys, pass
    this test too; only the private-door guard of ``common_rooms`` keeps their hall private (a hall with a door to a bedroom, bathroom or kitchen)."""
    from wenart.reading_check import sense as S

    here = [(i, q) for i, q in S.stairs_of(vb, lid)]
    others = [S.stairs_of(vb, lv.get("id")) for lv in vb.get("levels") or [] if lv.get("id") != lid]
    tol, need = float(p["door_twin_through_stair_m"]), int(p["door_twin_through_stair_levels"])
    out = []
    for i, q in here:
        c = _centre(q)
        n = sum(1 for lst in others if any(math.hypot(c[0] - _centre(o)[0], c[1] - _centre(o)[1]) <= tol for _, o in lst))
        if n >= need:
            out.append((i, q))
    return out


def common_rooms(vb: dict, lid: str, p: dict, links: Optional[list] = None) -> set:
    """Round R8 (cause 3, reviewed): the ids of the rooms of a level that are the building's COMMON space, not a flat's: a room of a core or
    open-air type (``sense.CORE_TYPES``, ``sense.OPEN_TO_SKY_TYPES``), a room that holds ``door_twin_stair_share`` of a THROUGH stair
    (``through_stairs``) or that a lift's landing door opens into, when no door joins it to a room of a private type
    (``door_twin_private_types``: a bedroom, bathroom or kitchen: a flat's own hall has such a door, a stair hall has none). A room is never
    common because it holds a stair that serves one flat (a duplex or house stair). A door onto a common room is a flat's way in from the common
    space or the outside, never one of its interior doors. ``links`` is ``sense.opening_rooms(vb, lid)`` when the caller has it."""
    from wenart.reading_check import sense as S

    rooms = {r["id"]: r for r in vb.get("rooms") or [] if r.get("level_id") == lid}
    polys = {k: q for k, q in ((k, _poly(r.get("polygon"))) for k, r in rooms.items()) if q is not None}
    kinds = set(S.CORE_TYPES) | set(S.OPEN_TO_SKY_TYPES)
    out = {rid for rid in polys if rooms[rid].get("room_type") in kinds or S.sense_type(rooms[rid]) in kinds}
    links = links if links is not None else S.opening_rooms(vb, lid)
    private = set(p["door_twin_private_types"])

    def _private(rid) -> bool:
        return rooms[rid].get("room_type") in private or S.sense_type(rooms[rid]) in private

    joined_private = {rid for o, _w, touched in links if o.get("type") in ("door", "opening") and not o.get("lift_door")
                      for rid in touched if rid in polys and any(x != rid and x in polys and _private(x) for x in touched)}
    share = float(p["door_twin_stair_share"])
    cand = set()
    for _sid, sp in through_stairs(vb, lid, p):
        if sp.area > 0:
            cand |= {rid for rid, q in polys.items() if q.intersection(sp).area >= share * sp.area}
    for o, _wall, touched in links:
        if o.get("lift_door"):
            cand |= {rid for rid in touched if rid in polys}
    return out | {rid for rid in cand if rid not in joined_private and not _private(rid)}


def partition_m(vb: dict, p: dict) -> float:
    """Round R8 review (P3-1): the thickness of the building's partitions, measured on the reading itself: the median outline gap of the pairs of
    non-common rooms that a door, gap or separator joins (so certainly one flat), over all levels, gaps within ``door_twin_partition_range_m``. A building
    with no such pair gets ``door_twin_partition_default_m``. No cache (review of R8, P4-1: a key on the building's id and counts returned stale values): it is
    computed once per call of a rule and passed down (``partition=`` of ``flats_of``, ``interior_doors`` and ``level_draws_interior_doors``)."""
    from wenart.reading_check import sense as S

    lo, hi = (float(x) for x in p["door_twin_partition_range_m"])
    gaps = []
    for lv in vb.get("levels") or []:
        lid = lv.get("id")
        links = S.opening_rooms(vb, lid)
        common = common_rooms(vb, lid, p, links)
        polys = {r["id"]: _poly(r.get("polygon")) for r in vb.get("rooms") or [] if r.get("level_id") == lid and r["id"] not in common}
        polys = {k: q for k, q in polys.items() if q is not None}
        for o, _w, touched in links:
            if o.get("lift_door") or o.get("type") not in ("door", "opening"):
                continue
            t = sorted(rid for rid in touched if rid in polys)
            for i, a in enumerate(t):
                for c in t[i + 1:]:
                    d = float(polys[a].distance(polys[c]))
                    if lo <= d <= hi:
                        gaps.append(d)
    gaps.sort()
    out = (gaps[len(gaps) // 2] if len(gaps) % 2 else (gaps[len(gaps) // 2 - 1] + gaps[len(gaps) // 2]) / 2.0) if gaps else float(p["door_twin_partition_default_m"])
    return out


def flats_of(vb: dict, lid: str, p: dict, common: set, links: Optional[list] = None, partition: Optional[float] = None) -> int:
    """The number of flats of a level (round R8 review, P2-1 and P3-1): the groups of its rooms that are not common. Two rooms are in one flat when a door,
    gap or separator joins them, or when only a partition stands between them: their outline gap is at most the building's own partition thickness
    (``partition_m``, measured from the door-joined pairs) plus ``door_twin_partition_tol_m``; a thicker wall is a party wall and separates them unless a door
    joins them. Limits (named for the next round): a group with no habitable room counts as a flat, and one hall misread as private joins every flat."""
    from wenart.reading_check import sense as S

    polys = {r["id"]: _poly(r.get("polygon")) for r in vb.get("rooms") or [] if r.get("level_id") == lid and r["id"] not in common}
    polys = {k: q for k, q in polys.items() if q is not None}
    gap, parent = (partition if partition is not None else partition_m(vb, p)) + float(p["door_twin_partition_tol_m"]), {k: k for k in polys}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for o, _w, touched in links if links is not None else S.opening_rooms(vb, lid):
        if o.get("lift_door") or o.get("type") not in ("door", "opening"):
            continue
        t = [rid for rid in touched if rid in polys]
        for x in t[1:]:
            parent[find(x)] = find(t[0])
    ids = sorted(polys)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if polys[a].distance(polys[b]) <= gap:
                parent[find(a)] = find(b)
    return len({find(k) for k in polys})


def _entrance_storey(vb: dict, lid: str) -> bool:
    """The storey whose floor is nearest the ground (z 0): the one a building is entered from."""
    levels = [lv for lv in vb.get("levels") or [] if lv.get("id")]

    def z(lv):
        v = lv.get("elevation")
        v = v.get("value") if isinstance(v, dict) else v
        return abs(float(v)) if isinstance(v, (int, float)) else float("inf")
    best = min(levels, key=z, default=None)
    return bool(best) and best.get("id") == lid


def door_kinds(vb: dict, lid: str, p: dict, signs: bool = False, links: Optional[list] = None, common: Optional[set] = None) -> list:
    """Round R8 review (P3-2): ``[(opening, wall, [room ids], kind)]`` for the DRAWN doors of a level (``draws_door``, ``signs``: ``draws_door_sign``), ``kind``:
    ``balcony`` (a door from a flat's room onto an open-air room, ``door_twin_open_air_types``, or onto a drawn balcony outline: never an entrance and never
    interior), ``entrance`` (a door onto a common room, or to the outside from a room of ``door_twin_entrance_room_types`` or on the entrance storey),
    ``outer`` (any other door to the outside: neither), ``interior`` (the rest)."""
    from wenart.reading_check import sense as S

    links = links if links is not None else S.opening_rooms(vb, lid)
    common = common if common is not None else common_rooms(vb, lid, p, links)
    rooms = {r["id"]: r for r in vb.get("rooms") or [] if r.get("level_id") == lid}
    air, ent_types = set(p["door_twin_open_air_types"]), set(p["door_twin_entrance_room_types"])

    def _is(rid, kinds) -> bool:
        r = rooms.get(rid) or {}
        return r.get("room_type") in kinds or S.sense_type(r) in kinds

    outdoor = [q for _o, q in S._outdoor_of(vb, lid)]
    walls = {w["id"]: w for w in _walls(vb, lid)}
    out = []
    for o, wall, touched in links:
        if not (draws_door_sign(o) if signs else draws_door(o)) or not o.get("center"):
            continue
        outside = len(touched) < 2 and (wall is None or wall.get("exterior"))
        if any(_is(rid, air) for rid in touched):
            kind = "balcony"
        elif outside and outdoor and any(q.distance(Point(o["center"][:2])) <= float((wall or walls.get(o.get("wall_id")) or {}).get("thickness") or 0.1) / 2.0
                                         + S.DOOR_AIR_PROBE_M + S.OUTDOOR_REACH_M for q in outdoor):
            kind = "balcony"
        elif any(rid in common for rid in touched):
            kind = "entrance"
        elif outside:
            kind = "entrance" if (any(_is(rid, ent_types) for rid in touched) or _entrance_storey(vb, lid)) else "outer"
        else:
            kind = "interior"
        out.append((o, wall, touched, kind))
    return out


def entrance_doors(vb: dict, lid: str, p: dict, signs: bool = False) -> list:
    """Round R8 (cause 3, reviewed): ``[(opening, [room ids])]``, the DRAWN doors of a level that are a way in (``door_kinds`` ``entrance``): a door onto a
    common room, or from a hall or on the entrance storey through an outer wall to the outside. Not a flat's interior doors, not a balcony door."""
    return [(o, t) for o, _w, t, k in door_kinds(vb, lid, p, signs) if k == "entrance"]


def interior_doors(vb: dict, lid: str, p: dict, signs: bool = False, partition: Optional[float] = None) -> list:
    """Round R8 (cause 3, reviewed): ``[(opening, [room ids])]``, the DRAWN doors of a level that are a flat's own (``door_kinds`` ``interior``). The
    entrance doors of a level cannot be more than its flats (``flats_of`` x ``door_twin_entrance_per_flat``), the doors from the outside into the common space
    left out; when they are more, the plan draws interior doors that the reading took for entrances: every drawn door but the balcony and outer ones is
    then counted as one. ``signs``: as ``entrance_doors``."""
    from wenart.reading_check import sense as S

    links = S.opening_rooms(vb, lid)
    common = common_rooms(vb, lid, p, links)
    kinds = door_kinds(vb, lid, p, signs, links, common)
    own = [o for o, wall, t, k in kinds if k == "entrance" and not (wall is not None and wall.get("exterior") and any(rid in common for rid in t))]
    if len(own) > flats_of(vb, lid, p, common, links, partition) * int(p["door_twin_entrance_per_flat"]):
        return [(o, t) for o, _w, t, k in kinds if k in ("entrance", "interior")]
    return [(o, t) for o, _w, t, k in kinds if k == "interior"]


def level_draws_interior_doors(vb: dict, lid: str, p: Optional[dict] = None, signs: bool = False, partition: Optional[float] = None) -> int:
    """How many interior doors or gaps the level draws (``interior_doors``). A plan that draws only the entrance doors of its flats draws no
    interior door: it leaves them to the reader (round R8, cause 3)."""
    return len(interior_doors(vb, lid, p if p is not None else C.params(), signs, partition))


def no_door_levels(vb: dict, p: dict) -> list:
    """The levels that draw no interior door and hold at least ``door_twin_rooms_min`` rooms: ``[{"level", "rooms", "drawn_doors"}]``
    (``drawn_doors``: the entrance doors it draws, round R8 cause 3)."""
    out = []
    part = partition_m(vb, p)                 # once for the call, not per level
    for lv in vb.get("levels") or []:
        lid = lv.get("id")
        rooms = [r for r in vb.get("rooms") or [] if r.get("level_id") == lid and _poly(r.get("polygon")) is not None]
        if len(rooms) >= int(p["door_twin_rooms_min"]) and level_draws_interior_doors(vb, lid, p, partition=part) == 0:
            out.append({"level": lid, "rooms": len(rooms), "drawn_doors": level_draws_doors(vb, lid)})
    return out


def _needs_door(vb: dict, lid: str, room: dict, access: dict) -> bool:
    """The reading check's own rule 5 test of a room that cannot be entered (``sense.room_needs_door``)."""
    from wenart.reading_check import sense as S

    lv = next((x for x in vb.get("levels") or [] if x.get("id") == lid), {})
    return S.room_needs_door(room, lv, access, [sp for _, sp in S.stairs_of(vb, lid)])


def _name(room: dict) -> str:
    return str(room.get("label") or room.get("label_raw") or "").strip().casefold()


def _same_kind(a: dict, b: dict) -> bool:
    ta, tb = a.get("room_type"), b.get("room_type")
    if ta and tb and ta == tb and ta != "unknown":
        return True
    return bool(_name(a)) and _name(a) == _name(b)


def twin_sources(vb: dict, p: dict) -> list:
    """The rooms of the levels that DRAW doors, with the drawn doors that touch them: ``[{"room", "level", "poly", "doors"}]``."""
    from wenart.reading_check import sense as S

    out = []
    part = partition_m(vb, p)                 # once for the call, not per level
    for lv in vb.get("levels") or []:
        lid = lv.get("id")
        inner = {o["id"] for o, _t in interior_doors(vb, lid, p, partition=part)}       # round R8 (cause 3): only a flat's interior doors are carried
        if not inner:
            continue
        rooms = {r["id"]: r for r in vb.get("rooms") or [] if r.get("level_id") == lid and _poly(r.get("polygon")) is not None}
        touching: dict = {rid: [] for rid in rooms}
        sides: dict = {}                      # a drawn door -> the rooms it touches (review 1.5: a door is carried only between the same two kinds of room)
        for o, _wall, touched in S.opening_rooms(vb, lid):
            if o.get("id") not in inner:
                continue
            sides[o["id"]] = [rid for rid in touched if rid in rooms]
            for rid in touched:
                if rid in touching:
                    touching[rid].append(o)
        for rid, r in rooms.items():
            if touching[rid]:
                nb = {o["id"]: [rooms[x].get("room_type") for x in sides.get(o["id"], []) if x != rid] for o in touching[rid]}
                out.append({"room": r, "level": lid, "poly": _poly(r["polygon"]), "doors": touching[rid], "neighbours": nb})
    return out


def _carry(pt, frame: tuple, c_from, c_to) -> tuple:
    a, b, c, d = frame
    x, y = pt[0] - c_from[0], pt[1] - c_from[1]
    return (a * x + b * y + c_to[0], c * x + d * y + c_to[1])


def _moved(poly: Polygon, frame: tuple, c_from, c_to) -> Polygon:
    out = Polygon([_carry(q, frame, c_from, c_to) for q in poly.exterior.coords])
    return out if out.is_valid else out.buffer(0)


def _iou(a: Polygon, b: Polygon) -> float:
    union = a.union(b).area
    return a.intersection(b).area / union if union > 0 else 0.0


def _alike(a: dict, pa: Polygon, b: dict, pb: Polygon, p: dict) -> bool:
    return _same_kind(a, b) and abs(pb.area - pa.area) <= float(p["door_twin_area_tol"]) * max(pa.area, pb.area)


def level_frames(target_rooms: list, sources: list, p: dict) -> dict:
    """``{source level: (frame name, matrix, offset)}``: the ONE frame in which a level that draws doors lies on the target level (a flat is repeated or
    mirrored as a whole: a square room lies on its twin in every frame, the rest of the flat says which). For each frame and each offset that
    puts a room of the source on a room of the target of its kind, the rooms of the target that find a room of the source on them
    (overlap ``door_twin_iou_min``) are counted; the most rooms win, then the highest overlap, then the order of ``FRAMES`` (repeat first).
    The offset is kept (review 1.5): the frame is the flat's, a source room is carried by it, never by its own centroid. A frame needs at least
    ``door_twin_votes_min`` rooms of the target on rooms of the source: one lone room that happens to look like a room of the block is no flat.
    A source level with no room on the target level has no frame."""
    out: dict = {}
    tgt = [(r, _poly(r.get("polygon"))) for r in target_rooms]
    tgt = [(r, q) for r, q in tgt if q is not None and q.area > 0]
    floor = float(p["door_twin_iou_min"])
    for lid in sorted({s["level"] for s in sources}):
        srcs = [s for s in sources if s["level"] == lid]
        best = None
        for order, (name, frame) in enumerate(FRAMES):
            offsets = set()
            for a, pa in tgt:
                for s in srcs:
                    if _alike(a, pa, s["room"], s["poly"], p):
                        cb, ca = s["poly"].centroid, pa.centroid
                        mx, my = _carry((cb.x, cb.y), frame, (0.0, 0.0), (0.0, 0.0))
                        offsets.add((round(ca.x - mx, 2), round(ca.y - my, 2)))
            for off in sorted(offsets):
                moved = [(s, _moved(s["poly"], frame, (0.0, 0.0), off)) for s in srcs]
                score, total = 0, 0.0
                for a, pa in tgt:
                    ious = [_iou(m, pa) for s, m in moved if _alike(a, pa, s["room"], s["poly"], p)]
                    top = max(ious, default=0.0)
                    if top + 1e-9 >= floor:
                        score, total = score + 1, total + top
                key = (-score, -round(total, 6), order)
                if score >= int(p["door_twin_votes_min"]) and (best is None or key < best[0]):
                    best = (key, name, frame, off)
        if best is not None:
            out[lid] = (best[1], best[2], best[3])
    return out


def best_twin(room: dict, sources: list, p: dict, frames: Optional[dict] = None) -> Optional[dict]:
    """The twin of ``room`` among ``sources``: ``{"source", "frame", "iou"}``: a room of a level that draws doors, of the room's kind, that
    lies on it in the frame of its level (``level_frames``: the flat's frame and offset) by ``door_twin_iou_min`` with an area within
    ``door_twin_area_tol``; the best overlap wins, ties go to the lower level id, then the room id. None when there is none."""
    pa = _poly(room.get("polygon"))
    if pa is None or pa.area <= 0:
        return None
    frames = frames if frames is not None else level_frames([room], sources, p)
    best = None
    for s in sources:
        if s["room"]["id"] == room["id"] or s["level"] == room.get("level_id") or s["level"] not in frames or not _alike(room, pa, s["room"], s["poly"], p):
            continue
        name, frame, off = frames[s["level"]]
        iou = _iou(_moved(s["poly"], frame, (0.0, 0.0), off), pa)
        if iou + 1e-9 < float(p["door_twin_iou_min"]):
            continue
        key = (-round(iou, 6), str(s["level"]), str(s["room"]["id"]))
        if best is None or key < best["key"]:
            best = {"source": s, "frame": name, "matrix": frame, "offset": off, "iou": round(iou, 4), "key": key}
    return best


def cut_doors(vb: dict, room: dict, twin: dict, p: dict) -> tuple:
    """``(openings, skipped)``: the twin's drawn doors carried onto ``room``'s level and cut into its walls (opening records, not yet
    added to ``vb``); ``skipped`` lists the reason of every door that found no place."""
    lid = room["level_id"]
    pa = _poly(room["polygon"])
    off = twin["offset"]
    walls = _walls(vb, lid)
    level_rooms = [(r, _poly(r.get("polygon"))) for r in vb.get("rooms") or [] if r.get("level_id") == lid]
    level_rooms = [(r, q) for r, q in level_rooms if q is not None]
    probe = float(p["door_twin_side_probe_m"])
    reach = float(p["door_twin_wall_reach_m"])
    margin = float(p["door_twin_margin_m"])
    existing = [o for o in vb.get("openings") or [] if o.get("level_id") == lid and o.get("center")]
    made: list = []
    skipped: list = []
    for od in twin["source"]["doors"]:
        kinds = [k for k in (twin["source"].get("neighbours") or {}).get(od["id"], []) if k and k != "unknown"]
        if not kinds:
            skipped.append(f"{od['id']}: the twin's door joins {twin['source']['room']['id']} to no room of a known kind (a door to the outside): not carried")
            continue
        at = _carry(od["center"], twin["matrix"], (0.0, 0.0), off)
        scored = [(_seg_dist(at, w["start"], w["end"]), w) for w in walls]
        if not scored:
            skipped.append(f"{od['id']}: {lid} has no wall")
            continue
        dist, wall = min(scored, key=lambda t: t[0])
        half = float(wall.get("thickness") or p["fallback_wall_thickness_m"]) / 2.0
        if dist > half + reach or pa.distance(Point(at)) > half + reach:
            skipped.append(f"{od['id']}: no wall of {lid} within {half + reach:.2f} m of the carried place {at[0]:.2f}, {at[1]:.2f} on {room['id']}")
            continue
        (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
        ln = math.hypot(x1 - x0, y1 - y0)
        width = float(od.get("width") or p["fallback_opening_width_m"])
        if ln < width + 2 * margin:
            skipped.append(f"{od['id']}: {wall['id']} is {ln:.2f} m long, a door of {width:.2f} m does not fit")
            continue
        t = ((at[0] - x0) * (x1 - x0) + (at[1] - y0) * (y1 - y0)) / (ln * ln)
        t = min(max(t, (width / 2 + margin) / ln), 1 - (width / 2 + margin) / ln)
        centre = [round(x0 + (x1 - x0) * t, 4), round(y0 + (y1 - y0) * t, 4)]
        nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
        behind = []
        for sgn in (1.0, -1.0):
            pt = Point(centre[0] + sgn * nx * (half + probe), centre[1] + sgn * ny * (half + probe))
            behind.append([r for r, q in level_rooms if q.distance(pt) <= 0.05])
        mine = [i for i, side in enumerate(behind) if any(r["id"] == room["id"] for r in side)]
        if not mine:
            skipped.append(f"{od['id']}: {wall['id']} has {room['id']} on neither side at the carried place")
            continue
        other = [r for r in behind[1 - mine[0]] if r["id"] != room["id"]]
        if not other:
            skipped.append(f"{od['id']}: {wall['id']} is an outer wall of {room['id']} (no room behind it): a door there leads into the void")
            continue
        if not any(r.get("room_type") in kinds for r in other):
            skipped.append(f"{od['id']}: behind {wall['id']} lies {other[0]['id']} ({other[0].get('room_type')}), the twin's door joins a room of kind "
                           f"{'/'.join(sorted(set(kinds)))}")
            continue
        clash = next((o for o in existing + made if math.hypot(o["center"][0] - centre[0], o["center"][1] - centre[1])
                      < (float(o.get("width") or 0.0) + width) / 2.0 + margin and (o.get("wall_id") == wall["id"] or o in made)), None)
        if clash is not None:
            skipped.append(f"{od['id']}: {clash.get('id')} stands there already")
            continue
        n = sum(1 for o in vb.get("openings") or [] if str(o.get("id", "")).startswith(f"o_{lid}_dt")) + len(made) + 1
        reason = (f"{lid} draws no interior door or gap: {room['id']} takes the way in of its twin {twin['source']['room']['id']} on "
                  f"{twin['source']['level']} ({twin['frame']}, overlap {twin['iou']:.0%}), door {od['id']}")
        made.append({"id": f"o_{lid}_dt{n}", "type": od.get("type") or "door", "level_id": lid, "wall_id": wall["id"], "center": centre,
                     "width": round(width, 3), "height": float(od.get("height") or p["stair_door_height_m"]), "sill_height": 0.0,
                     "swing_side": None, "status": "unverified", "inferred": True, "completed_by": RULE,
                     "assumed": ["position", "width", "height", "sill_height"],
                     "evidence": [C.evidence(RULE, reason, twin_room=twin["source"]["room"]["id"], twin_door=od["id"],
                                             frame=twin["frame"], overlap=twin["iou"], offset=[round(off[0], 3), round(off[1], 3)],
                                             neighbour=sorted(set(kinds)))]})
    return made, skipped


def room_doors(vb: dict, room: dict, p: dict, sources: Optional[list] = None, frames: Optional[dict] = None) -> dict:
    """``{"room", "twin", "frame", "iou", "openings", "skipped", "why"}``: what the twin gives ``room`` (nothing is added to ``vb``).
    ``why`` says why there is no door: the level draws doors, no twin, no place for the twin's doors."""
    lid = room.get("level_id")
    out = {"room": room["id"], "twin": None, "frame": None, "iou": None, "openings": [], "skipped": [], "why": ""}
    drawn = level_draws_interior_doors(vb, lid, p)
    if drawn:
        out["why"] = f"{lid} draws {drawn} door(s) or gap(s) inside its flats (interior): the drawing says where its doors are, nothing is completed"
        return out
    sources = sources if sources is not None else twin_sources(vb, p)
    if frames is None:
        frames = level_frames([r for r in vb.get("rooms") or [] if r.get("level_id") == lid], sources, p)
    twin = best_twin(room, sources, p, frames)
    if twin is None:
        out["why"] = f"no room of a level that draws doors lies on {room['id']} (same type, overlap {float(p['door_twin_iou_min']):.0%}, " \
                     f"area within {float(p['door_twin_area_tol']):.0%})"
        return out
    out.update(twin=twin["source"]["room"]["id"], frame=twin["frame"], iou=twin["iou"])
    out["openings"], out["skipped"] = cut_doors(vb, room, twin, p)
    if not out["openings"]:
        out["why"] = f"the doors of the twin {out['twin']} find no place on {room['id']}: " + "; ".join(out["skipped"][:3])
    return out


def add_doors(vb: dict, room: dict, found: dict) -> Optional[dict]:
    """Add the openings of ``found`` (``room_doors``) to ``vb`` and record the completion; None when there is none."""
    if not found["openings"]:
        return None
    vb.setdefault("openings", []).extend(found["openings"])
    ids = [o["id"] for o in found["openings"]]
    reason = (f"{room['level_id']} draws no interior door: {room['id']} gets {len(ids)} door(s) of its twin {found['twin']} ({found['frame']}, "
              f"overlap {found['iou']:.0%}): {', '.join(ids)}")
    return C.record(vb, RULE, KIND, room["level_id"], ids, reason,
                    measured={"room": room["id"], "twin": found["twin"], "frame": found["frame"], "iou": found["iou"],
                              "skipped": list(found["skipped"])})


def complete(vb: dict, p: dict) -> list:
    """The rule: every room of a level that draws no interior door (``no_door_levels``) that cannot be entered gets the doors of its twin."""
    from wenart.reading_check import sense as S

    made: list = []
    levels = no_door_levels(vb, p)
    if not levels:
        return made
    sources = twin_sources(vb, p)
    for item in levels:
        lid = item["level"]
        frames = level_frames([r for r in vb.get("rooms") or [] if r.get("level_id") == lid], sources, p)
        for room in [r for r in vb.get("rooms") or [] if r.get("level_id") == lid]:
            access = S.room_access(vb, lid, ways_in=True)[0]
            if not _needs_door(vb, lid, room, access):
                continue
            rec = add_doors(vb, room, room_doors(vb, room, p, sources, frames))
            if rec is not None:
                made.append(rec)
    return made
