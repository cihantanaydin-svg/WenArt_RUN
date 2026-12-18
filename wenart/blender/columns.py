"""The drawn columns' solids (15 Dec 2026, structure round S12; ``wenart.ingest.columns`` reads them, this builds them).

What: ``build_columns(building, level, collection, library, style, manifest_objects, assumed, warnings, whole)`` makes one
box per ``building.columns`` item of the level, standing on the floor and running to the slab above (as the walls do:
``slab_above.z_top`` minus ``shell.WALL_UNDER_FLOOR_GAP``; the item's ``height`` where there is no slab above; under a
roof it is clipped by the roof's underside). Its faces take the facade look where they face outside the storey's outline
(a column at a set-back facade's corner) and the inside wall look elsewhere. The object has kind ``column`` and the item's
id, and a manifest entry with the evidence and the label (``from_documents`` or ``inferred``). A wall piece the wall
reader made of the same drawn square (``wall.replaced_by_column``) is not built (``shell.build_walls`` leaves it out), so
the square is one solid.

Why: a drawn column the walls do not end on was not in the scene, and one that walls end on stood as a part-thickness wall
stub with no record of its own (real19's four 0.5 m corner squares under the 1.5 m overhang were already built as such stubs,
24 of them in the four storeys: the column replaces them and adds no solid there that was missing).

How: ``geom2d.box`` and ``common.new_mesh_object``; no boolean, no AI. ``footprint_polygon`` and ``top_height`` are pure.
"""
from __future__ import annotations

import math


def footprint_polygon(col: dict) -> list:
    """The four corners of a column item's footprint (building metres, counter-clockwise; pure)."""
    fp = col["footprint"]
    cx, cy = float(fp["center"][0]), float(fp["center"][1])
    w, d = float(fp["size"][0]), float(fp["size"][1])
    a = math.radians(float(fp.get("rotation_deg") or 0.0))
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + ca * x - sa * y, cy + sa * x + ca * y) for x, y in
            ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]


def top_height(col: dict, floor_z: float, slab_above=None, gap: float = 0.003, roof_cut=None) -> float:
    """The column's height above its floor: up to the next floor's slab minus ``gap`` where one lies over it, else the
    item's ``height``; under a roof the box runs up past the ridge (the roof's planes clip it; pure)."""
    if roof_cut is not None and roof_cut.get("planes"):
        return float(roof_cut["top"]) + 0.5 - floor_z
    if slab_above is not None:
        return float(slab_above["z_top"]) - floor_z - gap
    return float(col["height"])


def build_columns(building: dict, level: dict, collection, library, style: dict, manifest_objects: list,
                  assumed: list, warnings: list, whole=None) -> list:
    """The solids of the level's column items (the module docstring); the objects."""
    from wenart.blender import common, geom2d, shell

    cols = [c for c in building.get("columns") or [] if c.get("level_id") == level["id"]]
    if not cols:
        return []
    floor_z = float(level["elevation"])
    wall_mat = shell.look_material(library, shell.wall_face_material(style, None))
    slots = [wall_mat]
    outline = (whole or {}).get("outline")
    if whole:
        slots.append(shell.look_material(library, shell.facade_look(whole["looks"])))
    slab_above = (whole or {}).get("slab_above")
    roof_cut = (whole or {}).get("roof_cut")
    objects = []
    for col in cols:
        poly = footprint_polygon(col)
        fp = col["footprint"]
        height = top_height(col, floor_z, slab_above, shell.WALL_UNDER_FLOOR_GAP, roof_cut)
        cx, cy = fp["center"][0], fp["center"][1]
        verts, faces = geom2d.box((cx, cy, floor_z + height / 2.0), (float(fp["size"][0]), float(fp["size"][1]), height),
                                  float(fp.get("rotation_deg") or 0.0))
        if roof_cut is not None and roof_cut.get("planes"):
            verts, faces = geom2d.clip_solid_below(verts, faces, roof_cut["planes"])
        if not verts:
            warnings.append(f"{col['id']}: the roof underside lies below the floor: no column built")
            assumed.append({"object": col["id"], "field": "not_built", "value": True,
                            "reason": "the roof underside lies below the floor of the level at the column"})
            continue
        idx = []
        outside_faces = 0
        for f in faces:
            pts = [verts[i] for i in f]
            n = _normal(pts)
            c = tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
            if outline and whole and shell.outside_face(c, n, outline):
                idx.append(1)
                outside_faces += 1
            else:
                idx.append(0)
        ob = common.new_mesh_object(col["id"], verts, faces, collection=collection, wenart_id=col["id"], kind="column",
                                    status=col.get("status", "verified"), materials=slots, face_material_indices=idx)
        objects.append(ob)
        manifest_objects.append({
            "name": col["id"], "wenart_id": col["id"], "kind": "column", "status": col.get("status", "verified"),
            "level_id": level["id"], "element_id": col["id"], "evidence": col.get("evidence", []),
            "material": wall_mat.name, "textured": library.textured(wall_mat), "pass_index": None, "assumed": {},
            "label": col.get("label"), "footprint": [[round(x, 4), round(y, 4)] for x, y in poly],
            "height": round(height, 4), "faces_outside": outside_faces,
            "replaces_walls": list(col.get("replaces_walls") or []),
        })
        if col.get("label") == "inferred":
            assumed.append({"object": col["id"], "field": "column", "value": True,
                            "reason": (col.get("inference") or {}).get("reason") or "an inferred column"})
    return objects


def _normal(pts) -> tuple:
    """The unit normal of a (planar) face from its first three corners."""
    (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = pts[0], pts[1], pts[2]
    ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
    vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
    n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    length = math.sqrt(sum(c * c for c in n)) or 1.0
    return tuple(c / length for c in n)
