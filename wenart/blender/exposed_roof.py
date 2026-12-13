"""The roof finish of an exposed flat slab (looks round L4, 13 Dec 2026; user: "Terrible renders continues you need to fix
them").

What: ``plan(building, levels, slab_plan, outlines)`` finds, for every slab with a storey below it, the part of the slab no
storey above stands on (the roof of the lower storey where the upper one is set back), and ``build(...)`` lays the style's
flat roof covering on it (gravel on the membrane unless the style names a flat covering) with a parapet and a coping on its
free edges. Before this round that part of the slab was the slab's own plaster: a bare white plate in the top-down views and
the exterior.

Rule (general, no project, layer or style word): exposed = slab outline - the outline and the rooms of the storey that stands
on it - the open-air rooms of the storey below - the platforms and outdoor spaces of the storey above (a balcony keeps its own
deck and guard) - what a roof model covers (its outline less the terrace openings: it always stands over the top storey), within the outline of the storey below plus
``exposed_below_reach_m``. The parapet stands only on the edges of that area that border no wall, balcony or roof (an edge
the width filter makes is no building edge). Not roofed, and listed in ``left`` with the reason: strips narrower than
``exposed_min_width_m`` (their area per slab), pieces under ``exposed_min_area_m2``, a basement below, a piece inside the walls
of the storey above with almost no free edge and no courtyard recorded. Every piece is ``inferred`` with its reason (not drawn: the
documents draw no roof of a lower storey), in the scene manifest (``whole_building.exposed_roofs``) and in ``assumed``.

How: shapely on the slab's polygon (pure, ``plan`` and ``parts``); ``build`` makes one object per part (cover, parapet,
coping) of kind ``KIND`` (``exposed_roof``: not ``roof``, which the top-downs hide and the roof checks read) in the collection
of the storey above (the slab's own collection).
"""
from __future__ import annotations

from typing import Optional

from wenart.blender import finish_rules as FR
from wenart.blender import geom2d
from wenart.levels.rules import is_basement          # the one rule (merge round M2); pure, in the build's import closure

FILE = "wenart.blender.exposed_roof"
KIND = "exposed_roof"            # the kind of its objects (common.KINDS): the top-downs show it, the roof checks leave it alone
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


def _spaces(building: dict, platforms) -> list[dict]:
    """The outdoor spaces and platforms of the site (``site.outdoor_spaces``, ``site.platforms``, the built site's
    ``platforms``), one record per id with a polygon: ``{"id", "level_id", "z", "poly"}`` (pure). A ``roof_only`` record (a
    canopy over a door, a roof surface; round S7) has no slab of its own and is never one of them: an exposed-roof surface is
    owned by this module (round M1), so such a record neither stops the roof finish nor counts as a platform."""
    from wenart.blender import site as SITE

    seen, out = set(), []
    site = building.get("site") or {}
    recs = SITE.ground_platforms(site.get("outdoor_spaces") or []) + SITE.ground_platforms(site.get("platforms") or []) \
        + SITE.ground_platforms(platforms or [])
    for rec in recs:
        if not isinstance(rec, dict) or len(rec.get("polygon") or []) < 3 or rec.get("id") in seen:
            continue
        poly = _poly(rec["polygon"])
        if poly is None:
            continue
        seen.add(rec.get("id"))
        z = rec.get("z")
        out.append({"id": str(rec.get("id")), "level_id": rec.get("level_id"),
                    "z": float(z) if isinstance(z, (int, float)) and not isinstance(z, bool) else None, "poly": poly})
    return out


def _roof_cover(roof: Optional[dict]):
    """The polygon a roof model covers (its outline less its roof openings: the terrace cut-outs), else None (pure). A roof
    model always stands over the top storey, whatever its eaves height, so a lower slab under its outline is under that roof
    (a low eaves line is no reason to build a roof finish through the roof)."""
    if not isinstance(roof, dict) or not roof.get("equations") or len(roof.get("outline") or []) < 3:
        return None
    cover = _poly(roof["outline"])
    if cover is None:
        return None
    for o in roof.get("openings") or []:
        hole = _poly(o.get("polygon") or []) if isinstance(o, dict) and len(o.get("polygon") or []) >= 3 else None
        if hole is not None:
            cover = cover.difference(hole)
    return None if cover.is_empty else cover


def _extend(line, fixed, tol: float):
    """``line`` with each end pushed on by ``tol`` where it meets ``fixed`` (a wall, a deck: the parapet runs into it)."""
    from shapely.geometry import LineString, Point

    pts = list(line.coords)
    if fixed is None or len(pts) < 2:
        return line
    for end, nxt, at in ((0, 1, 0), (-1, -2, len(pts))):
        (x, y), (x2, y2) = pts[end], pts[nxt]
        d = ((x - x2) ** 2 + (y - y2) ** 2) ** 0.5
        if d > 1e-9 and fixed.distance(Point(x, y)) <= tol * 2.0:
            new = (x + (x - x2) / d * tol, y + (y - y2) / d * tol)
            pts.insert(0, new) if at == 0 else pts.append(new)
    return LineString(pts)


def _lines(geom):
    """The line strings of a shapely geometry that are longer than a few cm."""
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "LineString":
        return [geom] if geom.length > 0.03 else []
    return [g for sub in getattr(geom, "geoms", []) for g in _lines(sub)]


def plan(building: dict, levels, slab_plan: Optional[dict], outlines: Optional[dict], params: Optional[dict] = None,
         platforms=None, roof: Optional[dict] = None) -> dict:
    """``{"pieces": [record], "left": [{"slab", "reason"}]}`` (pure). A record: ``id``, ``slab_id``, ``level_id`` (the storey
    standing on the slab), ``below_level_id``, ``z_top``, ``polygon`` (outer ring), ``holes``, ``area_m2``, ``parapet_m``
    (length of the free edges), ``free_edges`` (those edges as lines: the parapet stands on them only), ``subtracted`` (the
    outdoor spaces taken out of the slab), ``inferred`` True, ``reason`` (contract: ``contracts.check_exposed_roof``).

    Taken out of the exposed area: the storey above (outline and rooms), the open-air rooms of the storey below, the platforms and
    outdoor spaces of the storey above (its ``level_id``, or a floor within ``exposed_platform_z_tol_m`` of the slab top: a
    balcony keeps its own deck and guard), and what a roof model covers from above the slab. Everything left out is listed:
    ``left`` names the slivers the width filter dropped and every piece that is no roof, with the reason."""
    from shapely.geometry import MultiLineString
    from shapely.ops import linemerge, unary_union

    P = params or FR.params()
    kinds = {lv["id"]: str(lv.get("kind") or "floor") for lv in levels or []}
    # merge round M2 (finding 3): a basement is a titled basement BELOW the street storey (``levels.rules.is_basement``, the one
    # rule ``levels.model._basements`` takes too); round S5 makes real13's titled basement L-1 the street storey
    li = (building or {}).get("level_inference")
    basement = {lv["id"] for lv in levels or [] if isinstance(lv, dict) and lv.get("id") and is_basement(lv, levels, li)}
    outlines = outlines or {}
    spaces = _spaces(building, platforms)
    tol = float(P["exposed_wall_tol_m"])
    pieces, left = [], []
    for rec in (slab_plan or {}).get("slabs") or []:
        above, below = rec.get("above_level_id"), rec.get("below_level_id")
        if not below or len(rec.get("outline") or []) < 3:
            continue
        if below in basement or kinds.get(above) in ("roof", "site", "terrain"):
            left.append({"slab": rec["id"], "reason": f"storey {below} is a basement (or {above} no storey): no roof finish"})
            continue
        slab = _poly(geom2d.offset_polygon(rec["outline"], SLAB_EDGE_INSET))
        if slab is None:
            continue
        z_top = float(rec["z_top"])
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
        # the balconies and terraces of the storey above (site platforms / outdoor spaces) keep their own deck and guard
        fixed = [covered] if covered is not None else []
        taken = []
        for sp in spaces:
            same_level = sp["level_id"] == above
            same_floor = sp["z"] is not None and abs(sp["z"] - z_top) <= float(P["exposed_platform_z_tol_m"])
            if (same_level or same_floor) and exposed.intersection(sp["poly"]).area > 0.05:
                exposed = exposed.difference(sp["poly"])
                taken.append(sp)
                fixed.append(sp["poly"])
        cover = _roof_cover(roof)
        if cover is not None and exposed.intersection(cover).area > 0.05:
            left.append({"slab": rec["id"], "reason": f"{exposed.intersection(cover).area:.1f} m2 lie under the roof model "
                                                      f"(its outline, less the terrace openings, is over the slab): not open sky"})
            exposed = exposed.difference(cover)
            fixed.append(cover)
        base = covered_by(building, below, outlines)
        if base is not None:
            exposed = exposed.intersection(base.buffer(float(P["exposed_below_reach_m"])))
        raw = exposed
        n_before = len(pieces)
        fixed_zone = unary_union(fixed).buffer(tol) if fixed else None
        free_line = raw.boundary if fixed_zone is None else raw.boundary.difference(fixed_zone)
        w = float(P["exposed_min_width_m"])
        kept = raw.buffer(-w / 2.0, join_style=2).buffer(w / 2.0, join_style=2)
        dropped = float(raw.area) - float(kept.area)
        if dropped > 0.01:
            left.append({"slab": rec["id"], "reason": f"{dropped:.2f} m2 of strips narrower than {w} m left as the plain slab "
                                                      f"(the width filter)"})
        for k, piece in enumerate(sorted(_parts_of(kept), key=lambda g: -g.area), start=1):
            if piece.area < float(P["exposed_min_area_m2"]):
                left.append({"slab": rec["id"], "reason": f"a piece of {piece.area:.2f} m2 is under "
                                                          f"{P['exposed_min_area_m2']} m2: a sliver of the outlines"})
                continue
            # the parapet stands on the edges of the raw exposed area that border no wall, balcony or roof; an edge the
            # width filter made is no building edge
            free = piece.boundary.intersection(free_line.buffer(0.03)) if not free_line.is_empty else None
            free_lines = _lines(free) if free is not None else []
            merged = linemerge(MultiLineString([list(g.coords) for g in free_lines])) if free_lines else None
            fixed_all = unary_union(fixed) if fixed else None
            free_lines = [_extend(g, fixed_all, tol) for g in (_lines(merged) if merged is not None else [])]
            free_len = float(sum(g.length for g in free_lines))
            share = free_len / float(piece.boundary.length) if piece.boundary.length > 0 else 0.0
            if covered is not None and share <= float(P["exposed_enclosed_share_max"]) \
                    and piece.within(covered.convex_hull.buffer(tol)):
                court = [r for r in building.get("rooms") or [] if isinstance(r, dict) and r.get("level_id") in (above, below)
                         and _room_type(r) in P["exposed_courtyard_types"] and len(r.get("polygon") or []) >= 3
                         and _poly(r["polygon"]) is not None and _poly(r["polygon"]).intersection(piece).area > 0.5]
                if not court:
                    left.append({"slab": rec["id"], "reason": f"a piece of {piece.area:.1f} m2 with {free_len:.1f} m of free edge "
                                                              f"lies inside the walls of {above} and no courtyard is recorded: "
                                                              f"not open sky"})
                    continue
            near = [sp["id"] for sp in taken if sp["poly"].intersects(piece.buffer(0.05))]
            ring = [(round(x, 4), round(y, 4)) for x, y in list(piece.exterior.coords)[:-1]]
            holes = [[(round(x, 4), round(y, 4)) for x, y in list(h.coords)[:-1]] for h in piece.interiors]
            pieces.append({
                "id": f"{rec['id']}_roof{k}", "slab_id": rec["id"], "level_id": above, "below_level_id": below,
                "z_top": round(z_top, 4), "polygon": ring, "holes": holes,
                "area_m2": round(float(piece.area), 3), "parapet_m": round(free_len, 3),
                "free_edges": [[(round(x, 4), round(y, 4)) for x, y in g.coords] for g in free_lines],
                "subtracted": near, "inferred": True,
                "reason": (f"the part of slab {rec['id']} no storey above stands on ({piece.area:.1f} m2 over {below}, "
                           f"{free_len:.1f} m of free edge): a flat roof, not drawn; the style's flat covering with a "
                           f"{P['exposed_parapet_m']:.2f} m parapet on the free edges (looks round L4)"
                           + (f"; balconies / terraces left out: {', '.join(near)}" if near else ""))})
        if taken and len(pieces) == n_before:
            left.append({"slab": rec["id"], "reason": f"no roof piece remains: the balconies / terraces "
                                                      f"{', '.join(sp['id'] for sp in taken)} took the exposed area (no open slab is left)"})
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
    top; the parapet stands on it along the piece's ``free_edges`` only (no wall, balcony or roof side, no edge the width
    filter made); the coping caps the parapet, wider by ``exposed_coping_over_m``."""
    from shapely.geometry import MultiLineString, Polygon

    P = params or FR.params()
    z = float(piece["z_top"])
    cover_t, par_h = float(P["exposed_cover_m"]), float(P["exposed_parapet_m"])
    t, cop_h, over = float(P["exposed_parapet_thick_m"]), float(P["exposed_coping_m"]), float(P["exposed_coping_over_m"])
    poly = Polygon(piece["polygon"], piece.get("holes") or [])
    out = {"cover": _merge([_solid(poly, z, z + cover_t)]), "parapet": None, "coping": None}
    edges = [e for e in piece.get("free_edges") or [] if len(e) >= 2]
    if not edges:
        return out
    ring = poly.difference(poly.buffer(-t, join_style=2))
    ring = ring.intersection(MultiLineString(edges).buffer(t * 1.01, cap_style=2, join_style=2))
    covered = covered_by(building, piece["level_id"], outlines)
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
            ob = common.new_mesh_object(oid, geo[0], geo[1], collection=col, wenart_id=oid, kind=KIND,
                                        status="assumed", materials=[mats[name]])
            zs = [v[2] for v in geo[0]]
            manifest_objects.append({
                "name": ob.name, "wenart_id": oid, "kind": KIND, "status": "assumed", "level_id": piece["level_id"],
                "element_id": piece["id"], "pass_index": None, "detail": "exposed_slab_roof", "part": name,
                "inferred": True, "material": mats[name].name, "textured": False,
                "evidence": [{"file": FILE, "method": "inferred", "confidence": 0.6, "rule": "exposed_slab_roof",
                              "note": piece["reason"]}],
                "assumed": {"detail": "exposed_slab_roof", "reason": piece["reason"], "inferred": True},
                "z_range": [round(min(zs), 4), round(max(zs), 4)],
                "exposed_roof": {k: piece[k] for k in ("id", "slab_id", "level_id", "below_level_id", "area_m2",
                                                       "parapet_m", "z_top", "subtracted")},
                "finish": {"material": looks[name].get("material"), "colour": looks[name].get("colour")}})
            made.append(oid)
        assumed.append({"object": piece["id"], "field": "exposed_slab_roof", "value": piece["area_m2"],
                        "reason": piece["reason"], "kind": "exposed_slab_roof", "parent": piece["slab_id"]})
    return {"pieces": xplan.get("pieces") or [], "left": xplan.get("left") or [], "objects": made,
            "covering": covering.get("material"), "parapet": facade.get("material"), "coping": coping.get("material")}
