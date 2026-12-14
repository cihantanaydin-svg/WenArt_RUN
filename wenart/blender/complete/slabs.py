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

Round M3 (13 Dec 2026, rule ``m3_storey_cover``, ``storey_cover``): the other half of "a slab under every part": a part of a storey's
outline that the storey above does not cover has no slab over it (the slab under the storey above is that storey's own outline:
the street storey of real13 is larger than the ground floor, and its protruding parts stood open to the sky). The slab record
under the storey above grows to the union of its outline and the uncovered part, labelled ``inferred`` with its reason; the exposed
roof pass (``wenart.blender.exposed_roof``) then finds the part as a slab surface under the open sky. What covers a part instead
leaves it out: the storey above (its outline and rooms), the slab already under it, a terrace or balcony of the storey above, a
roof surface that carries its own slab, an open-air room of the storey itself and the roof model over the top storey.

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
RULE_COVER = "m3_storey_cover"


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


def _court_openings(entry: dict, parts: list, level_id: str, p: dict, tag: str) -> None:
    """A ring the grown slab closes round a court is an opening of the slab, never filled (``sv_<level>_<tag><n>``)."""
    court = [Polygon(r) for g in parts for r in g.interiors]
    for k, ring in enumerate(court):
        if ring.area >= p["slab_piece_min_m2"] and not any(
                isinstance(o, dict) and o.get("polygon") and _poly(o["polygon"]) is not None
                and _poly(o["polygon"]).intersection(ring).area > 0.5 * ring.area for o in entry.get("openings") or []):
            entry.setdefault("openings", []).append(
                {"id": f"sv_{level_id}_{tag}{k + 1}", "kind": "void", "room_id": None, "polygon": _ring(ring),
                 "source": "inferred", "reason": "a court the grown slab closes round: left open"})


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
        _court_openings(entry, parts, lv["id"], p, "f1")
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


# ---------------------------------------------------------------------------------------------------------- round M3
def _elevation(lv: dict) -> float:
    try:
        return float(lv.get("elevation") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _storey_groups(levels: list, p: dict) -> list:
    """The storeys of a building bottom up: ``[[elevation, [level, ...]]]`` (levels whose floors lie within ``cover_rise_min_m``
    of each other are one storey: the blocks of one floor)."""
    groups: list = []
    for lv in sorted(levels, key=_elevation):
        if groups and _elevation(lv) - groups[-1][0] < float(p["cover_rise_min_m"]):
            groups[-1][1].append(lv)
        else:
            groups.append([_elevation(lv), [lv]])
    return groups


def _level_shape(vb: dict, level_id: str, p: Optional[dict] = None):
    """The footprint of a level (its wall outline and its rooms, ``exposed_roof.covered_by``), less its rooms that are open to the
    floors (``is_open_to_floors``: a void, an eaves void, a light well, an air or lift shaft), or None. A void is no floor: it covers
    nothing below it, and what stays open through both storeys (a light well) is no part of the storey below that needs a cover."""
    from wenart.blender import exposed_roof as ER
    from wenart.blender import geom2d

    p = p or CO.params()
    walls = [w for w in vb.get("walls") or [] if w.get("level_id") == level_id and w.get("start") and w.get("end")]
    outline = []
    if walls:
        try:
            outline, _method = geom2d.wall_outline(walls)
        except Exception:  # noqa: BLE001 - an outline that cannot be traced: the rooms stand for the footprint
            outline = []
    voids, rooms = [], []
    for r in vb.get("rooms") or []:
        if not isinstance(r, dict) or r.get("level_id") != level_id:
            rooms.append(r)
        elif is_open_to_floors(r, p):
            g = _poly(r.get("polygon") or []) if len(r.get("polygon") or []) >= 3 else None
            if g is not None:
                voids.append(g)
        else:
            rooms.append(r)
    shape = ER.covered_by(dict(vb, rooms=rooms), level_id, {level_id: outline} if len(outline or []) >= 3 else {})
    if shape is not None and voids:
        shape = shape.difference(unary_union(voids)).buffer(0)
        if shape.is_empty:
            return None
    return shape


def _covers_of_storey_above(vb: dict, group: list, z_top: float, top: bool, shape_of) -> list:
    """What covers the part of a storey that sticks out under the storey above: ``[(shape, what)]``. The storey above (its
    footprint and the slab under it), its terraces, balconies and platforms (a site platform or outdoor space of the level, or
    whose floor lies at the slab top), a roof surface that carries its own slab (round S7) and, when the storey above is the top
    one, the roof model's outline less its openings. A roof surface over the storey (S7, ``own_slab`` false) is no cover: the slab
    this rule makes is the one it stands on."""
    from wenart.blender import exposed_roof as ER
    from wenart.blender import finish_rules as FR

    P = FR.params()
    out: list = []
    ids = {lv["id"] for lv in group}
    for lv in group:
        shape = shape_of(lv["id"])
        if shape is not None:
            out.append((shape, f"the storey above ({lv['id']})"))
        slab = cover_of(slab_of(vb, lv["id"]))
        if slab is not None:
            out.append((slab, f"the slab under {lv['id']}"))
    tol = float(P["exposed_platform_z_tol_m"])
    try:
        spaces = ER._spaces(vb, None)
    except Exception:  # noqa: BLE001 - a site record that cannot be read leaves no cover (the part gets its slab)
        spaces = []
    for sp in spaces:
        if sp["level_id"] in ids or (sp["z"] is not None and abs(sp["z"] - z_top) <= tol):
            out.append((sp["poly"], f"the terrace or platform {sp['id']}"))
    for sp in ((vb.get("site") or {}).get("outdoor_spaces") or []) if isinstance(vb.get("site"), dict) else []:
        z = sp.get("z") if isinstance(sp, dict) else None
        at_top = sp.get("level_id") in ids if isinstance(sp, dict) else False
        if isinstance(z, (int, float)) and not isinstance(z, bool) and abs(float(z) - z_top) <= tol:
            at_top = True
        if isinstance(sp, dict) and at_top and sp.get("roof_only") and isinstance(sp.get("roof"), dict) \
                and sp["roof"].get("own_slab") is True and len(sp.get("polygon") or []) >= 3 and _poly(sp["polygon"]) is not None:
            out.append((_poly(sp["polygon"]), f"the roof surface {sp.get('id')} (it carries its own slab)"))
    roof = vb.get("roof")
    if top and isinstance(roof, dict) and len(roof.get("outline") or []) >= 3 and _poly(roof["outline"]) is not None:
        cover = _poly(roof["outline"])
        for o in roof.get("openings") or []:
            hole = _poly(o.get("polygon") or []) if isinstance(o, dict) and len(o.get("polygon") or []) >= 3 else None
            if hole is not None:
                cover = cover.difference(hole)
        if not cover.is_empty:
            out.append((cover, "the roof model"))
    return out


def storey_cover(vb: dict, p: Optional[dict] = None) -> list:
    """Rule ``m3_storey_cover`` (module docstring), in place on the build's building ``vb``; returns the new completion records.

    For each pair of storeys (the one below, the one above): the part of the lower storey's footprint that nothing above covers
    (``_covers_of_storey_above``) and that is no open-air room of the lower storey gets a slab: the slab record under the storey
    above (``sl_<level above>``) grows to the union of its outline and the part, labelled ``inferred`` with the rule and the reason
    "no storey above this part of <L>: its roof" (the exposed roof pass finds it as a slab surface under the open sky). A part
    under ``cover_min_area_m2``, a strip thinner than ``cover_min_width_m`` is not built and is noted in
    ``level_inference.storey_cover.noted`` (a strip beside a built part is joined to it by closing gaps of up to the minimum width). A
    basement below the street, a storey with no storey above it and a storey whose outline the storey above covers fully get
    nothing. Every part built is a record of ``level_inference.storey_cover.built`` (``level_id``, ``above_level_id``, ``slab``,
    ``area_m2``, ``polygon``, ``covered_by``). Nothing is removed from or moved in a drawn slab (``outline_before`` is kept)."""
    from shapely.geometry import MultiPolygon
    from wenart.levels.rules import is_basement

    p = p or CO.params()
    levels = [lv for lv in vb.get("levels") or [] if isinstance(lv, dict) and lv.get("id")]
    if len(levels) < 2:
        return []
    li = vb.get("level_inference")
    no_storey = ("roof", "site", "terrain")
    groups = _storey_groups([lv for lv in levels if lv.get("kind") not in no_storey], p)
    shapes: dict = {}

    def shape_of(level_id: str):
        if level_id not in shapes:
            shapes[level_id] = _level_shape(vb, level_id, p)
        return shapes[level_id]

    from wenart.blender import finish_rules as FR
    open_air = {str(t).lower() for t in FR.params()["exposed_open_air_types"]}
    slabs = copy.deepcopy([s for s in vb.get("slabs") or [] if isinstance(s, dict)])
    built: list = []
    noted: list = []
    made: list = []
    changed = False
    min_a, min_w = float(p["cover_min_area_m2"]), float(p["cover_min_width_m"])
    for (_z0, lower), (z_up, upper) in zip(groups, groups[1:]):
        lower = [lv for lv in lower if not is_basement(lv, levels, li)]
        if not lower:
            continue
        shape = None
        lower_shapes = [shape_of(lv["id"]) for lv in lower]
        lower_shapes = [g for g in lower_shapes if g is not None]
        if not lower_shapes:
            continue
        shape = unary_union(lower_shapes).buffer(0)
        for lv in lower:                              # an open-air room of the storey itself (a balcony, a terrace) is no roof
            for r in vb.get("rooms") or []:
                if r.get("level_id") == lv["id"] and str(r.get("room_type") or r.get("type") or "").lower() in open_air \
                        and len(r.get("polygon") or []) >= 3 and _poly(r["polygon"]) is not None:
                    shape = shape.difference(_poly(r["polygon"]))
        covers = _covers_of_storey_above(vb, upper, z_up, groups[-1][1] is upper, shape_of)
        if not covers:
            continue
        raw = shape.difference(unary_union([g.buffer(0) for g, _ in covers]).buffer(0))
        if raw.is_empty:
            continue
        kept = raw.buffer(-min_w / 2.0, join_style=2).buffer(min_w / 2.0, join_style=2)
        pieces, small = [], []
        lower_ids = ", ".join(lv["id"] for lv in lower)
        for g in sorted(_parts(kept), key=lambda x: -x.area):
            (small if g.area < min_a else pieces).append(g)
        thin = [g for g in _parts(raw.difference(kept.buffer(min_w, join_style=2)))      # strips not beside a built part
                if g.area >= 0.01 and g.buffer(-min_w / 2.0, join_style=2).is_empty]
        for gs, why in ((small, f"under cover_min_area_m2 {min_a} m2"), (thin, f"thinner than cover_min_width_m {min_w} m")):
            if gs:       # one row per kind and storey pair: the bits of an outline that does not match its storey above to the cm
                big = max(gs, key=lambda x: x.area)
                noted.append({"level_id": lower[0]["id"], "above_level_id": upper[0]["id"],
                              "area_m2": round(sum(g.area for g in gs), 3), "parts": len(gs), "largest_m2": round(big.area, 3),
                              "polygon": _ring(big),
                              "reason": f"{len(gs)} part(s) of {lower_ids}, {sum(g.area for g in gs):.2f} m2 together (the largest "
                                        f"{big.area:.2f} m2), that no storey above covers are {why}: no slab built"})
        if not pieces:
            continue
        # every piece goes to the slab of the level above that lies nearest to it
        owners = {}
        for g in pieces:
            best = None
            for lv in upper:
                base = cover_of(slab_of({"slabs": slabs}, lv["id"]))
                if base is None:
                    outline = _derived_outline(vb, lv["id"])
                    base = _poly(outline) if outline else None
                if base is None:
                    continue
                d = base.distance(g)
                if best is None or d < best[0]:
                    best = (d, lv)
            if best is None:
                noted.append({"level_id": lower[0]["id"], "above_level_id": upper[0]["id"], "area_m2": round(g.area, 3),
                              "polygon": _ring(g), "reason": f"a part of {g.area:.2f} m2 of {lower_ids}: no slab outline under "
                                                             f"{', '.join(lv['id'] for lv in upper)} to grow, no slab built"})
                continue
            owners.setdefault(best[1]["id"], (best[1], []))[1].append(g)
        for lid, (lv, gs) in owners.items():
            entry = None
            for s in slabs:
                if s.get("above_level_id") == lid:
                    entry = s
            derived = entry is None
            if derived:
                lower0 = max(lower, key=_elevation)
                entry = _new_entry(vb, lv, lower0, _derived_outline(vb, lid), p)
                entry["evidence"] = [CO.evidence(RULE_COVER, f"no slab under this level in the building: the level's wall outline, "
                                                             f"grown over the storey below")]
            base = cover_of(entry)
            add = unary_union(gs).buffer(0)
            union = unary_union(([base.buffer(0)] if base is not None else []) + [add]).buffer(0)
            # a strip between the slab and a new part that is thinner than the minimum width is closed (the part is joined)
            half = min_w / 2.0
            closed = union.buffer(half, join_style=2).buffer(-half, join_style=2)
            union = unary_union([union, closed.intersection(add.buffer(min_w, join_style=2))]).buffer(0)
            parts = sorted(_parts(union), key=lambda x: -x.area)
            if not parts:
                continue
            added_m2 = max(0.0, union.area - (base.area if base is not None else 0.0))
            near = unary_union(gs).buffer(float(p["cover_tol_m"]), join_style=2)
            names = sorted({w for g, w in covers if g.intersects(near)})
            reason = (f"no storey above this part of {lower_ids}: its roof ({added_m2:.1f} m2 of {lower_ids} outside "
                      f"{', '.join(v['id'] for v in upper)} and outside {', '.join(names[:4])}"
                      f"{', ...' if len(names) > 4 else ''}): the slab under {lid} grows to it")
            if not derived:
                entry.setdefault("outline_before", [list(pt) for pt in entry.get("outline") or []])
            entry["outline"] = _ring(parts[0])
            entry["extra_outlines"] = [_ring(g) for g in parts[1:]]
            _court_openings(entry, parts, lid, p, "m3")
            entry.setdefault("completed", []).append({"rule": RULE_COVER, "rooms": [], "added_m2": round(added_m2, 2),
                                                      "reason": reason})
            entry["inferred"] = True
            entry.setdefault("evidence", []).append(CO.evidence(RULE_COVER, reason))
            if derived:
                slabs.append(entry)
            changed = True
            rec = CO.record(vb, RULE_COVER, "slab_cover", lower[0]["id"], [entry["id"]], reason,
                            measured={"slab": entry["id"], "above_level_id": lid, "parts": len(gs),
                                      "added_m2": round(added_m2, 2), "derived_entry": derived,
                                      "areas_m2": [round(g.area, 2) for g in gs]})
            made.append(rec)
            for k, g in enumerate(sorted(gs, key=lambda x: -x.area), start=1):
                built.append({"id": f"sc_{lower[0]['id']}_{len(built) + 1}", "level_id": lower[0]["id"], "above_level_id": lid,
                              "slab": entry["id"], "area_m2": round(g.area, 3), "polygon": _ring(g),
                              "covered_by": names, "rule": RULE_COVER, "method": "inferred", "completion": rec["id"],
                              "reason": f"no storey above this part of {lower_ids}: its roof"})
    if changed:
        vb["slabs"] = slabs
    if built or noted:
        info = dict(li) if isinstance(li, dict) else {}
        info["storey_cover"] = {"rule": RULE_COVER, "built": built, "noted": noted}
        vb["level_inference"] = info
    return made
