"""Item 1 of round F1 (rule ``f1_slab_cover``): a slab under every room, balcony and terrace of every built level.

What (pure; shapely): the floor slab under a level (``building["slabs"]`` entry whose ``above_level_id`` is the level, else
the one the slab plan would derive from the level's walls) is grown to the rooms it leaves off. A room needs a slab when it
is a floor: any room with at least ``slab_room_min_m2`` of area that is not open to the floors below by type (``slab_no_types``:
void, light well, air shaft, lift shaft) or by its label. A room whose floor lies more than ``slab_tol_m`` outside the slab's
outline by ``slab_piece_min_m2`` or more adds its whole outline to the slab (a balcony, a terrace, a room a wall outline
left out, a level whose drawn slab belongs to another storey of the drawing). The opening of a stair, a void or a light well
stays: the slab's own ``openings`` are never filled, and a ring that the added rooms close round a court is a new opening.

What does not change: the drawn or derived outline stays in the record (``outline_before``), nothing is removed from it. The
slab record carries ``completed`` (the rule, the rooms, the area added, the reason) and ``evidence`` with a ``method:
inferred`` entry; ``building["completions"]`` has the record of the change (``wenart.blender.complete.record``).

Where the grown outline is not one polygon (a terrace beside the storey, a level far from its drawn slab), the largest part is
the slab's ``outline`` and the others its ``extra_outlines`` (``shell.slab_plan`` builds each as a slab piece of its own).

``slab_gaps(building)``: the check the pre-flight and the replay run on the built building: the rooms whose floor lies
outside every slab piece of their level (empty after the completion; a stair well or a void never counts).
"""
from __future__ import annotations

import copy
from typing import Optional

from shapely.geometry import Polygon
from shapely.ops import unary_union

from wenart import textfold as TF
from wenart.blender import complete as CO
from wenart.blender import outdoor as OD

RULE = "f1_slab_cover"


def _poly(points) -> Optional[Polygon]:
    try:
        p = Polygon([(float(q[0]), float(q[1])) for q in points])
    except (TypeError, ValueError, IndexError):
        return None
    if not p.is_valid:
        p = p.buffer(0)
    if p.is_empty:
        return None
    if p.geom_type != "Polygon":
        parts = [g for g in getattr(p, "geoms", []) if g.geom_type == "Polygon"]
        p = max(parts, key=lambda g: g.area) if parts else None
    return p if p is not None and p.area > 1e-6 else None


def _parts(geom) -> list:
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    return [g for g in getattr(geom, "geoms", []) if g.geom_type == "Polygon" and not g.is_empty]


def _ring(poly: Polygon) -> list:
    return [[round(float(x), 4), round(float(y), 4)] for x, y in list(poly.exterior.coords)[:-1]]


def _fold(text) -> str:
    from wenart import textfold

    return textfold.fold_ascii(str(text or "")).lower()


def is_open_to_floors(room: dict, p: dict) -> bool:
    """True for a room that is no floor: its type is in ``slab_no_types`` or its label means a void or a light well."""
    kind = _fold(room.get("room_type")).replace(" ", "_")
    if kind in {_fold(t) for t in p["slab_no_types"]}:
        return True
    sub = _fold(room.get("room_subtype")).replace(" ", "_")
    if sub in {_fold(t) for t in p["slab_no_types"]}:
        return True
    # R19, one check for voids (review of 8 Dec 2026): the architect's (``outdoor.is_void``: light wells and air shafts by
    # type or label) and the reading's (``textfold.is_void_label``: a gallery, a bosluk, 'open to below', 'double height',
    # 'vide'; a lift's shaft is none), the two that the slab plan and the sheets reader use too
    return bool(OD.is_void(room) or TF.is_void_label(room.get("label")))


def level_rooms(building: dict, level_id: str, p: dict) -> list:
    """``[(room, polygon)]``: the rooms of the level that need a slab under them."""
    out = []
    veto, force = agent_slabs(building, level_id)
    for r in building.get("rooms") or []:
        if r.get("level_id") != level_id or len(r.get("polygon") or []) < 3:
            continue
        g = _poly(r["polygon"])
        if g is None or r.get("id") in veto:
            continue                                                       # the reasoning reader's veto of one room (round R1)
        if is_open_to_floors(r, p):
            continue                                                       # a void is never floored, forced or not
        if r.get("id") not in force and level_id not in force and g.area < p["slab_room_min_m2"]:
            continue
        out.append((r, g))
    return out


def agent_slabs(building: dict, level_id: str) -> tuple:
    """``(veto, force)``: the targets (a room id or the level's id) the reasoning reader's accepted decisions (``building
    ["agent_completions"]``, ``wenart.ingest.agent_reading``, round R1) take out of the slab rule, and the targets they force a slab
    under (a room, or every room of a level, whatever its size; never a room open to the floors); a veto names one room only
    (``verify`` refuses a veto of a level); empty without a file."""
    veto, force = set(), set()
    for row in building.get("agent_completions") or []:
        if not isinstance(row, dict) or row.get("level") not in (None, level_id):
            continue
        if row.get("action") == "none":
            veto.add(row.get("target"))
        elif row.get("action") == "slab":
            force.add(row.get("target"))
    return veto, force


def slab_of(building: dict, level_id: str) -> Optional[dict]:
    """The slab entry that lies under the level (``above_level_id``), the last one as ``shell.slab_plan`` takes it."""
    hit = None
    for s in building.get("slabs") or []:
        if isinstance(s, dict) and s.get("above_level_id") == level_id:
            hit = s
    return hit


def cover_of(slab: Optional[dict]):
    """The shapely shape a slab record covers (its outline and its extra outlines; the openings are no gap)."""
    if not isinstance(slab, dict):
        return None
    shapes = [_poly(slab.get("outline") or [])] + [_poly(x) for x in slab.get("extra_outlines") or []]
    shapes = [g for g in shapes if g is not None]
    return unary_union(shapes) if shapes else None


def slab_gaps(building: dict, params: Optional[dict] = None) -> list:
    """The rooms of a whole building whose floor lies outside every slab piece of their level: ``[{"level_id", "room_id",
    "room_type", "off_m2", "area_m2"}]``. A room counts when ``slab_piece_min_m2`` or more of it lies more than
    ``slab_tol_m`` from the slab's cover; a level with rooms and no slab at all counts every room."""
    p = params or CO.params()
    out = []
    levels = [lv for lv in building.get("levels") or [] if isinstance(lv, dict) and lv.get("id")]
    for lv in levels:
        rooms = level_rooms(building, lv["id"], p)
        cover = cover_of(slab_of(building, lv["id"]))
        grown = cover.buffer(p["slab_tol_m"], join_style=2) if cover is not None else None
        for r, g in rooms:
            off = g.area if grown is None else g.difference(grown).area
            if off >= p["slab_piece_min_m2"]:
                out.append({"level_id": lv["id"], "room_id": r.get("id"), "room_type": r.get("room_type"),
                            "off_m2": round(off, 2), "area_m2": round(g.area, 2)})
    return out


def _derived_outline(building: dict, level_id: str) -> list:
    """The outline the slab plan derives for a level without a slab entry (the level's wall outline)."""
    from wenart.blender import geom2d

    walls = [w for w in building.get("walls") or [] if w.get("level_id") == level_id and w.get("start") and w.get("end")]
    if not walls:
        return []
    loop, _method = geom2d.wall_outline(walls)
    return [[round(float(x), 4), round(float(y), 4)] for x, y in loop] if len(loop) >= 3 else []


def _new_entry(building: dict, level: dict, below: Optional[dict], outline: list, p: dict) -> dict:
    return {"id": f"sl_{level['id']}", "below_level_id": below["id"] if below else None, "above_level_id": level["id"],
            "z_top": float(level.get("elevation") or 0.0), "thickness": p["slab_thickness_m"],
            "thickness_source": "assumed_default", "outline": outline, "openings": [], "variants": [],
            "status": "assumed", "inferred": True,
            "evidence": [CO.evidence(RULE, "no slab under this level in the building: the level's wall outline, grown to "
                                           "its rooms")]}


def complete(vb: dict, p: Optional[dict] = None) -> list:
    """The rule (module docstring), in place on the build's building ``vb``; returns the new completion records."""
    p = p or CO.params()
    levels = sorted([lv for lv in vb.get("levels") or [] if isinstance(lv, dict) and lv.get("id")],
                    key=lambda lv: float(lv.get("elevation") or 0.0))
    slabs = copy.deepcopy([s for s in vb.get("slabs") or [] if isinstance(s, dict)])
    made: list = []
    changed = False
    for i, lv in enumerate(levels):
        rooms = level_rooms(vb, lv["id"], p)
        if not rooms:
            continue
        entry = None
        for s in slabs:
            if s.get("above_level_id") == lv["id"]:
                entry = s
        derived = False
        if entry is None:
            outline = _derived_outline(vb, lv["id"])
            entry = _new_entry(vb, lv, levels[i - 1] if i else None, outline, p)
            derived = True
        base = cover_of(entry)
        grown = base.buffer(p["slab_tol_m"], join_style=2) if base is not None else None
        add = []
        for r, g in rooms:
            off = g.area if grown is None else g.difference(grown).area
            if off >= p["slab_piece_min_m2"]:
                add.append((r, g, off))
        if not add:                    # nothing to grow (a level with no slab entry gets the one the slab plan derives)
            continue
        # the rooms that are added close over the walls between them (a wall's thickness) into one piece
        half = float(p["slab_close_m"]) / 2.0
        added = unary_union([g.buffer(0) for _, g, _ in add]).buffer(half, join_style=2).buffer(-half, join_style=2)
        union = unary_union(([base.buffer(0)] if base is not None else []) + [added]).buffer(0)
        parts = sorted(_parts(union), key=lambda g: -g.area)
        if not parts:
            continue
        before = [list(pt) for pt in entry.get("outline") or []]
        main = parts[0]
        added_m2 = max(0.0, union.area - (base.area if base is not None else 0.0))
        reason = (f"{len(add)} room(s) of {lv['id']} lie off the slab under it ({', '.join(str(r.get('id')) for r, _, _ in add[:5])}"
                  f"{', ...' if len(add) > 5 else ''}; {sum(o for _, _, o in add):.1f} m2): the slab grows to them, "
                  f"{added_m2:.1f} m2 added" + ("; no slab in the building under this level, the wall outline stands "
                                                "for it" if derived else ""))
        if not derived:
            entry.setdefault("outline_before", before)
        entry["outline"] = _ring(main)
        entry["extra_outlines"] = [_ring(g) for g in parts[1:]]
        # a ring the added rooms close round a court is an opening, never filled
        court = [Polygon(r) for g in parts for r in g.interiors]
        for k, ring in enumerate(court):
            if ring.area >= p["slab_piece_min_m2"] and not any(
                    isinstance(o, dict) and o.get("polygon") and _poly(o["polygon"]) is not None
                    and _poly(o["polygon"]).intersection(ring).area > 0.5 * ring.area for o in entry.get("openings") or []):
                entry.setdefault("openings", []).append(
                    {"id": f"sv_{lv['id']}_f1{k + 1}", "kind": "void", "room_id": None, "polygon": _ring(ring),
                     "source": "inferred", "reason": "a court the grown slab closes round: left open"})
        entry.setdefault("completed", []).append({"rule": RULE, "rooms": [r.get("id") for r, _, _ in add],
                                                  "added_m2": round(added_m2, 2), "reason": reason})
        entry["inferred"] = True
        entry.setdefault("evidence", []).append(CO.evidence(RULE, reason))
        if derived:
            slabs.append(entry)
        changed = True
        made.append(CO.record(vb, RULE, "slab_piece" if not derived else "slab", lv["id"], [entry["id"]], reason,
                              measured={"rooms": len(add), "off_m2": round(sum(o for _, _, o in add), 2),
                                        "added_m2": round(added_m2, 2), "pieces": len(parts),
                                        "slab": entry["id"], "derived_entry": derived}))
    if changed:
        vb["slabs"] = slabs
    return made
