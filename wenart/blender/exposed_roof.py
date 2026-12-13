"""The roof finish of an exposed flat slab (looks round L4, 13 Dec 2026; user: "Terrible renders continues you need to fix
them").

What: ``plan(building, levels, slab_plan, outlines)`` finds, for every slab with a storey below it, the part of the slab no
storey above stands on (the roof of the lower storey where the upper one is set back: a flat roof 2 m wide on both long
sides of real19's ground floor), and ``build(...)`` lays the style's flat roof covering on it (gravel on the membrane unless
the style names a flat covering) with a parapet and a coping on every free edge (none along a wall). Before this round that
part of the slab was the slab's own plaster: a bare white plate in the top-down views and the exterior.

Rule (general, no project, layer or style word): exposed = slab outline - the outline and the rooms of the storey that stands
on it - the open-air rooms of the storey below (a terrace keeps its own floor), within the outline of the storey below plus
``exposed_below_reach_m``; a piece under ``exposed_min_area_m2`` or narrower than ``exposed_min_width_m`` is a sliver and is
left (and listed). A basement below is skipped (its top is the ground's business). Every piece is ``inferred`` with its reason
(not drawn: the documents draw no roof of a lower storey), in the scene manifest (``whole_building.exposed_roofs``) and in
``assumed``.

How: shapely on the slab's polygon (pure, ``plan`` and ``parts``); ``build`` makes one object per part (cover, parapet,
coping) in the collection of the storey above (the slab's own collection, so the top-down of that storey shows it).
"""
from __future__ import annotations

from typing import Optional

from wenart.blender import finish_rules as FR
from wenart.blender import geom2d

FILE = "wenart.blender.exposed_roof"
SLAB_EDGE_INSET = 0.01            # shell.SLAB_EDGE_INSET: the slab edge stands this far inside the wall faces
FACE_GAP = 0.001                  # shell.SLAB_FACE_GAP


def _poly(points):
    from shapely.geometry import Polygon

    try:
        p = Polygon([(float(x), float(y)) for x, y in points])
    except (TypeError, ValueError):
        return None
    if not p.is_valid:
        p = p.buffer(0)
    return None if p.is_empty else p


def _parts_of(geom):
    """The polygons of a shapely geometry (Polygon, MultiPolygon, collection)."""
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    return [g for sub in getattr(geom, "geoms", []) for g in _parts_of(sub)]


def _room_type(room: dict) -> str:
    return str(room.get("room_type") or room.get("type") or "").lower()


def covered_by(building: dict, level_id: str, outlines: dict):
    """The footprint of the storey standing on a slab: its outline, its rooms and (no outline known) its walls' outline."""
    from shapely.ops import unary_union

    parts = []
    outline = (outlines or {}).get(level_id)
    if outline and len(outline) >= 3 and _poly(outline) is not None:
        parts.append(_poly(outline))
    for r in building.get("rooms") or []:
        if isinstance(r, dict) and r.get("level_id") == level_id and len(r.get("polygon") or []) >= 3:
            p = _poly(r["polygon"])
            if p is not None:
                parts.append(p)
    if not parts:
        walls = [w for w in building.get("walls") or [] if w.get("level_id") == level_id]
        if walls:
            pts, _method = geom2d.wall_outline(walls)
            if len(pts) >= 3 and _poly(pts) is not None:
                parts.append(_poly(pts))
    return unary_union(parts) if parts else None


def plan(building: dict, levels, slab_plan: Optional[dict], outlines: Optional[dict], params: Optional[dict] = None) -> dict:
    """``{"pieces": [record], "left": [{"slab", "reason"}]}`` (pure). A record: ``id``, ``slab_id``, ``level_id`` (the storey
    standing on the slab), ``below_level_id``, ``z_top``, ``polygon`` (outer ring), ``holes``, ``area_m2``, ``parapet_m``
    (length of the free edges), ``inferred`` True, ``reason`` (contract: ``contracts.check_exposed_roof``)."""
    from shapely.geometry import MultiLineString

    P = params or FR.params()
    kinds = {lv["id"]: str(lv.get("kind") or "floor") for lv in levels or []}
    outlines = outlines or {}
    pieces, left = [], []
    for rec in (slab_plan or {}).get("slabs") or []:
        above, below = rec.get("above_level_id"), rec.get("below_level_id")
        if not below or len(rec.get("outline") or []) < 3:
            continue
        if kinds.get(below) in ("basement",) or kinds.get(above) in ("roof", "site", "terrain"):
            left.append({"slab": rec["id"], "reason": f"storey {below} is a basement (or {above} no storey): no roof finish"})
            continue
        slab = _poly(geom2d.offset_polygon(rec["outline"], SLAB_EDGE_INSET))
        if slab is None:
            continue
        covered = covered_by(building, above, outlines)
        exposed = slab
        for v in rec.get("voids") or []:
            vp = _poly(v)
            if vp is not None:
                exposed = exposed.difference(vp)
        if covered is not None:
            exposed = exposed.difference(covered)
        open_air = [_poly(r["polygon"]) for r in building.get("rooms") or []
                    if isinstance(r, dict) and r.get("level_id") == below and len(r.get("polygon") or []) >= 3
                    and _room_type(r) in P["exposed_open_air_types"]]
        for oa in [o for o in open_air if o is not None]:
            exposed = exposed.difference(oa)
        base = covered_by(building, below, outlines)
        if base is not None:
            exposed = exposed.intersection(base.buffer(float(P["exposed_below_reach_m"])))
        w = float(P["exposed_min_width_m"])
        exposed = exposed.buffer(-w / 2.0, join_style=2).buffer(w / 2.0, join_style=2)
        for k, piece in enumerate(sorted(_parts_of(exposed), key=lambda g: -g.area), start=1):
            if piece.area < float(P["exposed_min_area_m2"]):
                left.append({"slab": rec["id"], "reason": f"a piece of {piece.area:.2f} m2 is under "
                                                          f"{P['exposed_min_area_m2']} m2: a sliver of the outlines"})
                continue
            wall_zone = piece.boundary.intersection(covered.buffer(float(P["exposed_wall_tol_m"]))) \
                if covered is not None else None
            free = piece.boundary if wall_zone is None or wall_zone.is_empty else piece.boundary.difference(
                wall_zone.buffer(float(P["exposed_wall_tol_m"]) / 2.0))
            free_len = float(free.length) if free is not None and not free.is_empty else 0.0
            ring = [(round(x, 4), round(y, 4)) for x, y in list(piece.exterior.coords)[:-1]]
            holes = [[(round(x, 4), round(y, 4)) for x, y in list(h.coords)[:-1]] for h in piece.interiors]
            pieces.append({
                "id": f"{rec['id']}_roof{k}", "slab_id": rec["id"], "level_id": above, "below_level_id": below,
                "z_top": round(float(rec["z_top"]), 4), "polygon": ring, "holes": holes,
                "area_m2": round(float(piece.area), 3), "parapet_m": round(free_len, 3), "inferred": True,
                "reason": (f"the part of slab {rec['id']} no storey above stands on ({piece.area:.1f} m2 over {below}, "
                           f"{free_len:.1f} m of free edge): a flat roof, not drawn; the style's flat covering with a "
                           f"{P['exposed_parapet_m']:.2f} m parapet on the free edges (looks round L4)")})
    from wenart.schema import contracts as CT

    CT.enforce([x for piece in pieces for x in CT.check_exposed_roof(piece)], "exposed roof pieces")
    return {"pieces": pieces, "left": left}


def _solid(poly, z0: float, z1: float):
    """``(verts, faces)`` of a prism of a shapely polygon (holes allowed) from ``z0`` to ``z1`` (pure)."""
    outline = [(float(x), float(y)) for x, y in list(poly.exterior.coords)[:-1]]
    holes = [geom2d.ccw([(float(x), float(y)) for x, y in list(h.coords)[:-1]]) for h in poly.interiors]
    faces = [(geom2d.lift(p, (0.0, 0.0, z1), True), 0) for p in geom2d.convex_pieces(outline, holes)]
    faces += [(geom2d.lift(p, (0.0, 0.0, z0), False), 0) for p in geom2d.convex_pieces(outline, holes)]
    top, bottom = [(0.0, 0.0, z1)], [(0.0, 0.0, z0)]
    for p, q in geom2d.region_boundary(outline, holes):
        faces += [(f, 0) for f in geom2d.segment_side_faces(p, q, top, bottom)]
    verts, fs, _slots = geom2d.mesh_from_faces(faces)
    return verts, fs


def _merge(solids):
    verts, faces = [], []
    for v, f in solids:
        base = len(verts)
        verts += v
        faces += [[i + base for i in face] for face in f]
    return verts, faces


def parts(piece: dict, building: dict, outlines: dict, params: Optional[dict] = None) -> dict:
    """``{"cover", "parapet", "coping"}``: each ``(verts, faces)`` or None (pure). The cover is the covering laid on the slab
    top; the parapet stands on it along the free edges (no wall side); the coping caps the parapet, wider by
    ``exposed_coping_over_m``."""
    from shapely.geometry import Polygon

    P = params or FR.params()
    z = float(piece["z_top"])
    cover_t, par_h = float(P["exposed_cover_m"]), float(P["exposed_parapet_m"])
    t, cop_h, over = float(P["exposed_parapet_thick_m"]), float(P["exposed_coping_m"]), float(P["exposed_coping_over_m"])
    poly = Polygon(piece["polygon"], piece.get("holes") or [])
    out = {"cover": _merge([_solid(poly, z, z + cover_t)]), "parapet": None, "coping": None}
    covered = covered_by(building, piece["level_id"], outlines)
    ring = poly.difference(poly.buffer(-t, join_style=2))
    if covered is not None:
        wall_line = poly.boundary.intersection(covered.buffer(float(P["exposed_wall_tol_m"])))
        if not wall_line.is_empty:
            ring = ring.difference(wall_line.buffer(t * 1.01, cap_style=2, join_style=2))
    bits = [g for g in _parts_of(ring) if g.area > t * t]
    if bits:
        z0 = z + cover_t
        out["parapet"] = _merge([_solid(g, z0, z0 + par_h) for g in bits])
        caps = []
        for g in bits:
            c = g.buffer(over, join_style=2)
            if covered is not None:
                c = c.difference(covered)
            caps += _parts_of(c)
        if caps:
            out["coping"] = _merge([_solid(g, z0 + par_h, z0 + par_h + cop_h) for g in caps if g.area > t * t])
    return out


def build(xplan: dict, collections: dict, building: dict, outlines: dict, covering: dict, facade: dict, coping: dict,
          make_material, manifest_objects: list, assumed: list, params: Optional[dict] = None) -> dict:
    """One object per part of every piece (kind ``roof``, detail ``exposed_slab_roof``), in the collection of the storey
    above the slab. Returns the summary for ``whole_building.exposed_roofs``."""
    from wenart.blender import common

    P = params or FR.params()
    mats = {"cover": make_material(covering), "parapet": make_material(facade), "coping": make_material(coping)}
    looks = {"cover": covering, "parapet": facade, "coping": coping}
    made = []
    for piece in xplan.get("pieces") or []:
        col = collections.get(piece["level_id"])
        if col is None:
            continue
        got = parts(piece, building, outlines, P)
        for name, geo in got.items():
            if geo is None or not geo[0] or not geo[1]:
                continue
            oid = f"{piece['id']}_{name}"
            ob = common.new_mesh_object(oid, geo[0], geo[1], collection=col, wenart_id=oid, kind="roof",
                                        status="assumed", materials=[mats[name]])
            zs = [v[2] for v in geo[0]]
            manifest_objects.append({
                "name": ob.name, "wenart_id": oid, "kind": "roof", "status": "assumed", "level_id": piece["level_id"],
                "element_id": piece["id"], "pass_index": None, "detail": "exposed_slab_roof", "part": name,
                "inferred": True, "material": mats[name].name, "textured": False,
                "evidence": [{"file": FILE, "method": "inferred", "confidence": 0.6, "rule": "exposed_slab_roof",
                              "note": piece["reason"]}],
                "assumed": {"detail": "exposed_slab_roof", "reason": piece["reason"], "inferred": True},
                "z_range": [round(min(zs), 4), round(max(zs), 4)],
                "exposed_roof": {k: piece[k] for k in ("id", "slab_id", "level_id", "below_level_id", "area_m2",
                                                       "parapet_m", "z_top")},
                "finish": {"material": looks[name].get("material"), "colour": looks[name].get("colour")}})
            made.append(oid)
        assumed.append({"object": piece["id"], "field": "exposed_slab_roof", "value": piece["area_m2"],
                        "reason": piece["reason"], "kind": "exposed_slab_roof", "parent": piece["slab_id"]})
    return {"pieces": xplan.get("pieces") or [], "left": xplan.get("left") or [], "objects": made,
            "covering": covering.get("material"), "parapet": facade.get("material"), "coping": coping.get("material")}
