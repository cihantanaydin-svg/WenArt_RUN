"""Top-down views of every level with the ceilings off (user request of 25 Oct 2026: "I want a top down view of all
the floor with the ceiling off that I can take a look and tell what is wrong").

What: ``blender -b <scene.blend> -P wenart/blender/topdown.py -- --out <dir> [--levels L-1,L0] [--res 1600]
[--samples 24] [--device CPU|GPU] [--tilt 35] [--azimuth 225]`` renders ``top_<level>.png`` per level and
``top_<level>.png.frame.json`` (the view's frame); ``python -m wenart.report.topdown_labels`` writes the room names
on them (``top_<level>_plan.jpg``, the name the pod job's results copy takes). ``scripts/jobs/full.sh`` makes them
after every run (``RUN_TOPDOWN=0`` skips it).

How: the views are angled (25 Oct 2026, user: "make the top down view a bit angled"): an orthographic camera
``TILT_DEG`` from straight down; since the user's note of 25 Oct 2026 ("a better angle from right up to left down and
halved the walls preventing the views") it stands at the plan's upper right (north-east) and looks to the lower left
(``AZIMUTH_DEG`` 225: south-west). The walls, doors, windows and railings (``CUT_KINDS``) crossing ``WALL_CUT_M``
over the floor are cut there by a Boolean difference (``section_cut``: an architect's cutaway at half the earlier
1.2 m) and the ones above it are hidden; the furniture stays whole (only what lies above ``CUT_M``: ceilings, slabs,
upper floors, the roof, ceiling lights, is hidden), and so are the building copies, trees, hedges and grass (they
cover the plan); the camera frames the level's walls with ``PAD_M`` around them up to ``CUT_M``; a sun from nearly
overhead lights it. ``topdown_labels`` draws the windows (blue, with their ids) where the cut walls hide them.
"""
import argparse
import json
import sys
from typing import Optional

CUT_M = 2.2
PAD_M = 1.0
TILT_DEG = 35.0                 # 25 Oct 2026: the views are a bit angled (the walls and furniture show their height)
AZIMUTH_DEG = 225.0             # 25 Oct 2026 (user): from the upper right (north-east) to the lower left (south-west)
WALL_CUT_M = 0.6                # 25 Oct 2026 (user: "halved the walls"): an angled view cuts the walls here (was 1.2)
# 29 Oct 2026 (UL112): the switches and sockets are cut with their walls. 2 Nov 2026 (real04 run 20261101-093151-full:
# 2 critical Q3 "the stairwell opening has no guard rail" on the top-down views, the 1.0 m glass guards built: the
# 0.6 m cut took their cap rail and left a low strip of clear glass): railings stay whole (guards are thin, they hide
# no room)
CUT_KINDS = {"wall", "door", "window", "facade_detail", "splashback", "light_well", "wall_plate", "column"}
# 26 Nov 2026 (re-render of real17, pod 23367e58pfhcq9: the handrails of the stair from L1 up to L2 hung over the L1 hall
# as black lines, the stair being furniture and so never cut): a stair is cut as an architect's plan cuts it, at
# ``STAIR_CUT_M`` over the level's floor (its first flight shows, the rest of it and its rails are cut away; the flight
# arriving from below stays whole under the floor)
STAIR_TYPES = {"stair", "stairs"}
STAIR_CUT_M = 1.2
HIDE_KINDS = {"ceiling", "roof", "site_decor", "site_decor_part", "vegetation_card", "atmosphere", "building_copy",
              "site_hedge", "site_grass", "light"}
# 31 Oct 2026 (user on real04 run 20261030-181158-full, the L-1 view: "There seems to be something wrong in the marked
# area find what is wrong and fix it": the garden behind the house lies 2.3 m above the basement floor and, seen at an
# angle, its lawn and paths hid the back rooms as if grass covered them): the angled views cut the ground and every
# outdoor surface at the walls' cut height too (a section through the earth), so nothing outside above the cut hides a
# room of the level
SITE_CUT_KINDS = {"terrain", "site_area", "site_platform", "site_steps", "site_wall", "site_pool", "site_boundary",
                  "site_handrail", "site_bank", "site_lawn"}


def mesh_bbox(o):
    """The world box of a mesh object's own vertices (no modifier, so no Boolean cutter in it)."""
    mw = o.matrix_world
    pts = [mw @ v.co for v in o.data.vertices] if o.type == "MESH" and len(o.data.vertices) else None
    if not pts:
        return bbox(o)
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def bbox(o):
    from mathutils import Vector
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def section_cut(z: float, kinds=None, types=None, cutter_name: str = "topdown_cutter") -> int:
    """Cut every rendered wall, door, window and railing (``CUT_KINDS``) that crosses height ``z`` with a Boolean
    difference of a box over ``z`` (the angled views: an architect's cutaway; full-height walls hid the rooms behind
    them); the furniture is never cut. The fast solver gives up on some meshes (real04's L1 outer wall stayed whole):
    those get the exact solver, and a mesh still standing above ``z`` is cut by a plane (``bisect_top``). ``types``
    keeps only the objects of these ``wenart_type`` values (the stairs: ``STAIR_TYPES``); a second cut at another height
    takes its own cutter (``cutter_name``), as a Boolean follows its cutter wherever it moves."""
    import bpy

    cutter = bpy.data.objects.get(cutter_name)
    if cutter is None:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        cutter = bpy.context.active_object
        cutter.name = cutter_name
    cutter.scale = (2000.0, 2000.0, 1000.0)
    cutter.location = (0.0, 0.0, z + 500.0)
    cutter.hide_render = True
    cutter.display_type = "WIRE"
    cut = []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render or o is cutter or o.name.startswith("topdown_") \
                or str(o.get("wenart_kind")) not in (CUT_KINDS if kinds is None else kinds) \
                or (types is not None and str(o.get("wenart_type")) not in types):
            continue
        lo, hi = bbox(o)
        if lo[2] < z < hi[2]:
            m = o.modifiers.new("topdown_section", "BOOLEAN")
            m.operation = "DIFFERENCE"
            m.solver = "FLOAT" if "FLOAT" in {i.identifier for i in m.bl_rna.properties["solver"].enum_items} \
                else "FAST"
            m.object = cutter
            cut.append(o)
    for solver in ("EXACT", None):
        dg = bpy.context.evaluated_depsgraph_get()
        left = [o for o in cut if (evaluated_top(o, dg) or 0.0) > z + 0.02]
        for o in left:
            m = o.modifiers.get("topdown_section")
            if solver and m is not None:
                m.solver = solver
                if hasattr(m, "use_hole_tolerant"):
                    m.use_hole_tolerant = True
            elif not solver:
                if m is not None:
                    o.modifiers.remove(m)
                bisect_top(o, z)
        if not left:
            break
    return len(cut)


def evaluated_top(o, dg):
    ev = o.evaluated_get(dg)
    zs = [(ev.matrix_world @ v.co).z for v in ev.data.vertices]
    return max(zs) if zs else None


CAP_MAX_THICK_M = 0.8           # a cut loop this thin (area / half its perimeter) is a wall's section, never a floor


def _edge_loops(edges) -> list:
    """The cut edges grouped into connected loops (pure bmesh)."""
    left, loops = set(edges), []
    while left:
        start = left.pop()
        loop, todo = [start], [start]
        while todo:
            e = todo.pop()
            for v in e.verts:
                for f in v.link_edges:
                    if f in left:
                        left.discard(f)
                        loop.append(f)
                        todo.append(f)
        loops.append(loop)
    return loops


def _loop_thickness(loop, mw) -> float:
    """Area / half perimeter of a loop of edges in plan (world metres): about a wall's thickness for its section."""
    pts, per = {}, 0.0
    for e in loop:
        a, b = (mw @ e.verts[0].co), (mw @ e.verts[1].co)
        per += ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5
        for v, w in ((e.verts[0], a), (e.verts[1], b)):
            pts[v.index] = (w.x, w.y)
    if per <= 0 or len(pts) < 3:
        return 0.0
    # the loop's polygon area: order the points by walking the edges
    adj: dict = {}
    for e in loop:
        i, j = e.verts[0].index, e.verts[1].index
        adj.setdefault(i, []).append(j)
        adj.setdefault(j, []).append(i)
    start = next(iter(adj))
    order, prev, cur = [start], None, start
    for _ in range(len(adj)):
        nxt = next((k for k in adj[cur] if k != prev and k not in order[1:]), None)
        if nxt is None or nxt == start:
            break
        order.append(nxt)
        prev, cur = cur, nxt
    poly = [pts[k] for k in order]
    area = abs(sum(poly[k][0] * poly[(k + 1) % len(poly)][1] - poly[(k + 1) % len(poly)][0] * poly[k][1]
                   for k in range(len(poly)))) / 2.0
    return area / (per / 2.0)


def bisect_top(o, z: float) -> None:
    """Cut ``o`` at world height ``z`` with a plane: the part above goes, the cut is closed (a copy of the mesh: the
    original data comes back for the next level, ``restore_meshes``)."""
    import bmesh
    from mathutils import Vector

    if "topdown_orig_mesh" not in o:
        o["topdown_orig_mesh"] = o.data.name
    me = o.data.copy()
    me.name = f"topdown_cut_{o.name}"
    bm = bmesh.new()
    bm.from_mesh(me)
    mw = o.matrix_world
    co = mw.inverted() @ Vector((0.0, 0.0, z))
    no = (mw.to_3x3().transposed() @ Vector((0.0, 0.0, 1.0))).normalized()
    res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=co,
                                 plane_no=no, clear_outer=True)
    edges = [e for e in res.get("geom_cut", []) if isinstance(e, bmesh.types.BMEdge)]
    if edges:
        # 4 Nov 2026 (real07, user: "2nd floor not modeled properly check it"): the walls under a roof are one mesh of
        # pieces; filling every hole of the cut closed the loop round the whole floor and the view showed a solid
        # block. Only a wall's own section is closed: a loop no thicker than CAP_MAX_THICK_M (area / half perimeter)
        for loop in _edge_loops(edges):
            if _loop_thickness(loop, mw) <= CAP_MAX_THICK_M:
                bmesh.ops.holes_fill(bm, edges=loop, sides=0)
    bm.to_mesh(me)
    bm.free()
    o.data = me


COVER_AREA_M2 = 25.0             # a visible object this large in plan standing above the cut may hide the level


def carve_footprint(box, z0: float, z1: float) -> int:
    """3 Nov 2026 (real10's L-1 view: the earth's section at the cut covered the basement, its terrain solid across
    the building's footprint): the ground and outdoor surfaces (``SITE_CUT_KINDS``) lose the level's footprint ``box``
    (its walls' box) from ``z0`` (just under the level's floor) to ``z1`` by a Boolean difference, so the earth stands
    around the level, not over it; a surface the Boolean leaves over the footprint is hidden for the view."""
    import bpy

    cutter = bpy.data.objects.get("topdown_footprint")
    if cutter is None:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        cutter = bpy.context.active_object
        cutter.name = "topdown_footprint"
    cutter.scale = (max(box[2] - box[0], 0.1), max(box[3] - box[1], 0.1), max(z1 - z0, 0.1))
    cutter.location = ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0, (z0 + z1) / 2.0)
    cutter.hide_render = True
    cutter.display_type = "WIRE"
    carved = []
    before: dict = {}
    dg0 = bpy.context.evaluated_depsgraph_get()
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render or o is cutter or o.name.startswith("topdown_") \
                or str(o.get("wenart_kind")) not in SITE_CUT_KINDS:
            continue
        lo, hi = mesh_bbox(o)
        if hi[0] < box[0] or lo[0] > box[2] or hi[1] < box[1] or lo[1] > box[3] or hi[2] <= z0:
            continue
        # 26 Nov 2026 (audit rule R14): the object's box as it stands before the carve (its section cut included)
        before[o.name] = evaluated_box(o, dg0) or (lo, hi)
        m = o.modifiers.new("topdown_footprint", "BOOLEAN")
        m.operation = "DIFFERENCE"
        m.object = cutter
        if "EXACT" in {i.identifier for i in m.bl_rna.properties["solver"].enum_items}:
            m.solver = "EXACT"
        carved.append(o)
    if carved:
        dg = bpy.context.evaluated_depsgraph_get()
        cx, cy = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
        for o in carved:
            ev = o.evaluated_get(dg)
            mw = ev.matrix_world
            inside = [(mw @ v.co) for v in ev.data.vertices]
            # 26 Nov 2026 (audit rule R14, real17 L0 and real06 L1: the Boolean of an open surface, the terrain or a
            # veranda's pitched roof, kept the cutter's box faces and its top rose to the cutter's top, a plate over the
            # whole floor): a carve may only remove geometry; an object it made taller or wider is hidden for the view
            grew = carve_grew(before.get(o.name), inside)
            if grew:
                o.hide_render = True
                print(f"TOPDOWN_COVER: '{o.name}' (kind {o.get('wenart_kind')}) {grew} after the footprint carve "
                      f"(an open surface keeps the cutter's faces): hidden for the view")
                continue
            # a vertex left well inside the footprint above the level's floor: the Boolean did not carve it
            if any(abs(q.x - cx) < (box[2] - box[0]) / 2.0 - 0.5 and abs(q.y - cy) < (box[3] - box[1]) / 2.0 - 0.5
                   and q.z > z0 + 0.3 for q in inside):
                o.hide_render = True
                print(f"TOPDOWN_COVER: '{o.name}' (kind {o.get('wenart_kind')}) not carved over the footprint: hidden")
    return len(carved)


CARVE_GROW_TOL_M = 0.02          # R14: a carved object whose box grows more than this grew in the carve


def evaluated_box(o, dg):
    """The world box of ``o``'s evaluated mesh (its modifiers applied), or None for an empty one."""
    ev = o.evaluated_get(dg)
    mw = ev.matrix_world
    pts = [mw @ v.co for v in ev.data.vertices]
    if not pts:
        return None
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def carve_grew(box_before, points, tol: float = CARVE_GROW_TOL_M) -> str:
    """How a carve made an object grow (pure: ``box_before`` ``(lo, hi)``, ``points`` the evaluated vertices after the
    carve as anything with ``x``, ``y``, ``z`` or a 3-sequence): its top rose, or a vertex lies outside its old plan
    box; "" when it only lost geometry (R14: a carve may only remove geometry)."""
    if not box_before or not points:
        return ""
    (lo, hi) = box_before
    xs, ys, zs = [], [], []
    for q in points:
        x, y, z = (q.x, q.y, q.z) if hasattr(q, "x") else (q[0], q[1], q[2])
        xs.append(x)
        ys.append(y)
        zs.append(z)
    if max(zs) > float(hi[2]) + tol:
        return f"rose from {float(hi[2]):.2f} to {max(zs):.2f} m"
    if min(xs) < float(lo[0]) - tol or max(xs) > float(hi[0]) + tol or min(ys) < float(lo[1]) - tol \
            or max(ys) > float(hi[1]) + tol:
        return "spread past its own plan box"
    return ""


def _report_covers(level_id: str, z: float, box=None) -> list:
    """3 Nov 2026 (real10 structure run 20261103-094348-full: the L-1 view showed only a lawn): the visible meshes still
    reaching more than 0.3 m above the cut whose plan box is over ``COVER_AREA_M2`` are printed to the build log
    (``TOPDOWN_COVER``), so a view a surface hides names what hides it."""
    import bpy

    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render or o.name.startswith("topdown_"):
            continue
        lo, hi = bbox(o)
        if (hi[0] - lo[0]) * (hi[1] - lo[1]) < COVER_AREA_M2:
            continue
        top = evaluated_top(o, dg)
        if top is not None and top > z + 0.3:
            out.append((o.name, str(o.get("wenart_kind")), round(lo[2], 2), round(top, 2)))
    for name, kind, lo_z, top in out[:12]:
        print(f"TOPDOWN_COVER {level_id}: '{name}' (kind {kind}) from z {lo_z} to {top} stands above the cut at "
              f"{z:.2f} m and spans over {COVER_AREA_M2:.0f} m2")
    return out


# 24 Nov 2026 (structure pod of 24 Nov: real17 L2/L3, real06 L1, real15 L1 and real10 L-1 showed one dark plate over the
# whole floor at the cut height, only tall fixtures poking through; real21 L4 on 20 Nov): the section cut caps an open
# site surface (the ground, its backdrop ring) with one large face, and the footprint carve tests vertices only, which
# that face has none of inside the footprint. Nothing may cover a level in its own view: a visible mesh with up-facing
# faces at least COVER_RISE_M over the floor that hold sample points of the level's footprint box (3 x 3 at 1/6, 1/2,
# 5/6) in two rows and two columns (a surface, never one long wall's cut top) is a cover; a cut wall, door or window is
# cut again by a plane (its own section only), anything else is hidden for the view; each is printed (TOPDOWN_COVER)
# so the log names it.
COVER_RISE_M = 0.3
# the kinds the build gives objects that may stand over the floor in a room (furniture holds the stairs too)
COVER_KEEP_KINDS = {"floor", "furniture", "furniture_proxy", "decor", "railing", "light", "camera", "splashback",
                    "wall_plate", "opening", "exposed_roof"}


def _plan_contains(poly, x: float, y: float) -> bool:
    inside = False
    n = len(poly)
    for k in range(n):
        (x0, y0), (x1, y1) = poly[k], poly[(k + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / ((y1 - y0) or 1e-12):
            inside = not inside
    return inside


def covering_faces(o, dg, elevation: float, samples) -> set:
    """The indices of ``samples`` (plan points, row by row of three) that a flat face (up or down: ``|normal.z|`` over
    0.5, R14) of ``o``'s evaluated mesh, standing at least ``COVER_RISE_M`` over ``elevation``, holds."""
    ev = o.evaluated_get(dg)
    me = ev.data
    mw = ev.matrix_world
    rot = mw.to_3x3()
    held = set()
    for p in me.polygons:
        if len(held) == len(samples):
            break
        # 26 Nov 2026 (audit rule R14, real06 L1: the cover's big face pointed down, the box of a Boolean on an open
        # surface): a flat face covers the level whichever way it faces
        if abs((rot @ p.normal).z) <= 0.5:
            continue
        pts = [mw @ me.vertices[i].co for i in p.vertices]
        if min(q.z for q in pts) < elevation + COVER_RISE_M:
            continue
        xs, ys = [q.x for q in pts], [q.y for q in pts]
        poly = [(q.x, q.y) for q in pts]
        for k, (sx, sy) in enumerate(samples):
            if k not in held and min(xs) <= sx <= max(xs) and min(ys) <= sy <= max(ys) and _plan_contains(poly, sx, sy):
                held.add(k)
    return held


def covers(held: set) -> bool:
    """Held sample points (``covering_faces``) in two rows and two columns of the 3 x 3: a surface over the level."""
    return len({k // 3 for k in held}) >= 2 and len({k % 3 for k in held}) >= 2


def nominal_elevation(level_id: str, elevation: float) -> float:
    """The level's own floor height: the top of its slab (a sunken room's floor lies lower), else ``elevation``."""
    import bpy

    col = bpy.data.collections.get(f"level_{level_id}")
    tops = [bbox(o)[1][2] for o in (col.all_objects if col else []) if o.type == "MESH"
            and str(o.get("wenart_kind")) == "slab"]
    return max(tops) if tops else elevation


def drop_covering_faces(o, dg, nominal: float, samples) -> bool:
    """A site surface keeps everything but its faces that cover the level (a copy of its evaluated mesh, given back by
    ``restore_meshes``); False when the object carries other modifiers (then it is hidden instead)."""
    import bmesh
    import bpy

    if any(m.name not in ("topdown_section", "topdown_footprint") for m in o.modifiers):
        return False
    ev = o.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    me.name = f"topdown_drop_{o.name}"
    mw = o.matrix_world
    rot = mw.to_3x3()
    bm = bmesh.new()
    bm.from_mesh(me)
    kill = []
    for f in bm.faces:
        if abs((rot @ f.normal).z) <= 0.5:          # R14: a face facing down covers too
            continue
        pts = [mw @ v.co for v in f.verts]
        if min(q.z for q in pts) < nominal + COVER_RISE_M:
            continue
        poly = [(q.x, q.y) for q in pts]
        if any(_plan_contains(poly, sx, sy) for sx, sy in samples):
            kill.append(f)
    if kill:
        bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(me)
    bm.free()
    if "topdown_orig_mesh" not in o:
        o["topdown_orig_mesh"] = o.data.name
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    o.data = me
    return True


def hide_covers(level_id: str, elevation: float, wall_cut: float, box) -> list:
    """The covers of the level's view (the comment above): cut again, stripped of the covering faces or hidden; the
    level's own slab never counts and the height is measured from the level's own floor (``nominal_elevation``);
    returns their names."""
    import bpy

    x0, y0, x1, y1 = box
    samples = [(x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy) for fx in (1 / 6, 0.5, 5 / 6) for fy in (1 / 6, 0.5, 5 / 6)]
    nominal = nominal_elevation(level_id, elevation)
    col = bpy.data.collections.get(f"level_{level_id}")
    own = {o.name for o in (col.all_objects if col else []) if str(o.get("wenart_kind")) == "slab"}
    dg = bpy.context.evaluated_depsgraph_get()
    found = []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render or o.name.startswith("topdown_") or o.name in own:
            continue
        kind = str(o.get("wenart_kind"))
        if kind in COVER_KEEP_KINDS:
            continue
        lo, hi = bbox(o)
        if hi[0] < x0 or lo[0] > x1 or hi[1] < y0 or lo[1] > y1 or hi[2] < nominal + COVER_RISE_M:
            continue
        if not covers(covering_faces(o, dg, nominal, samples)):
            continue
        if kind in CUT_KINDS:
            # a wall, door or window is never hidden: cut again by a plane, it keeps its own section only
            m = o.modifiers.get("topdown_section")
            if m is not None:
                o.modifiers.remove(m)
            bisect_top(o, wall_cut)
            what = "cut again by a plane (its own section only)"
        elif kind in SITE_CUT_KINDS and drop_covering_faces(o, dg, nominal, samples):
            what = "its faces over the level removed (the rest of it kept)"
        else:
            o.hide_render = True
            what = "hidden"
        dg = bpy.context.evaluated_depsgraph_get()
        print(f"TOPDOWN_COVER {level_id}: '{o.name}' (kind {kind}) covered the level's footprint above its floor: "
              f"{what}")
        found.append(o.name)
    return found


def covers_qa(level_id: str, elevation: float, wall_cut: float, box, reported: list) -> dict:
    """The view's cover QA (26 Nov 2026, audit rule R14): every mesh ``_report_covers`` names that still covers the
    footprint box (``covers(covering_faces(...))``, faces facing up or down) is hidden for the view, unless it is the
    level's own slab or a kept kind (``COVER_KEEP_KINDS``); a wall, door or window is never hidden (``hide_covers`` cut
    it by a plane) and, still covering, is left: ``{"covers_hidden", "covers_left"}``, printed (``TOPDOWN_QA``)."""
    import bpy

    x0, y0, x1, y1 = box
    samples = [(x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy) for fx in (1 / 6, 0.5, 5 / 6) for fy in (1 / 6, 0.5, 5 / 6)]
    nominal = nominal_elevation(level_id, elevation)
    col = bpy.data.collections.get(f"level_{level_id}")
    own = {o.name for o in (col.all_objects if col else []) if str(o.get("wenart_kind")) == "slab"}
    dg = bpy.context.evaluated_depsgraph_get()
    hidden, left = [], []
    for name, kind, _lo, _top in reported or []:
        o = bpy.data.objects.get(name)
        if o is None or o.hide_render or o.name in own or kind in COVER_KEEP_KINDS:
            continue
        if not covers(covering_faces(o, dg, nominal, samples)):
            continue
        if kind in CUT_KINDS:
            left.append(name)
            continue
        o.hide_render = True
        hidden.append(name)
    for name in hidden:
        print(f"TOPDOWN_QA {level_id}: '{name}' still covered the footprint after the carve: hidden for the view")
    for name in left:
        print(f"TOPDOWN_QA {level_id}: '{name}' still covers the footprint (a cut wall): the view fails its QA")
    return {"covers_hidden": hidden, "covers_left": left}


def restore_meshes() -> None:
    """The meshes ``bisect_top`` replaced get their own data back."""
    import bpy

    for o in bpy.data.objects:
        name = o.get("topdown_orig_mesh") if o.type == "MESH" else None
        if name and bpy.data.meshes.get(name) is not None:
            o.data = bpy.data.meshes[name]
            del o["topdown_orig_mesh"]


def render_level(level_id: str, elevation: float, out: str, res: int, samples: int, device: str,
                 tilt: float = 0.0, azimuth: float = 0.0, *, cutaway: Optional[bool] = None,
                 wall_cut_m: Optional[float] = None, frame_m=None, res_xy=None) -> dict:
    """One level's view. ``cutaway`` (default: ``tilt > 0``) cuts the walls at ``wall_cut_m`` over the floor (default
    ``WALL_CUT_M``); ``frame_m`` ``(x0, y0, x1, y1)`` metres and ``res_xy`` ``(w, h)`` pixels fix the picture's frame
    (``wenart.review3d``: the same frame and scale as a drawn plan, straight above, ``tilt`` 0, ``azimuth`` 0)."""
    import bpy
    from mathutils import Vector  # noqa: F401  (bbox)

    sc = bpy.context.scene
    cutaway = tilt > 0 if cutaway is None else cutaway
    cut = elevation + CUT_M
    wall_cut = elevation + ((WALL_CUT_M if wall_cut_m is None else wall_cut_m) if cutaway else CUT_M)
    restore_meshes()
    for col in bpy.data.collections:
        col.hide_render = col.name in ("building_copies", "building_instance") or col.name.startswith("veg_")
    for o in bpy.data.objects:
        if o.name.startswith("topdown_"):
            continue
        if o.type == "LIGHT":
            o.hide_render = True
            continue
        if o.type not in ("MESH", "EMPTY", "CURVE"):
            continue
        kind = str(o.get("wenart_kind"))
        hide = kind in HIDE_KINDS
        if not hide and o.type == "MESH":
            hide = bbox(o)[0][2] >= (wall_cut if kind in CUT_KINDS | (SITE_CUT_KINDS if cutaway else set())
                                     else cut) - 0.01
        o.hide_render = hide
        for m in [m for m in o.modifiers if m.name in ("topdown_section", "topdown_footprint")] \
                if o.type == "MESH" else []:
            o.modifiers.remove(m)
    # 3 Nov 2026 (real10 structure run 20261103-094348-full: the L-1 view showed a lawn with every room number at one
    # point: the frame was measured after the section cut, from boxes a Boolean against the 2000 m cutter had blown
    # up): the frame comes from the walls' own vertices, before anything is cut
    col = bpy.data.collections.get(f"level_{level_id}")
    walls = [o for o in (col.all_objects if col else []) if o.type == "MESH" and str(o.get("wenart_kind")) == "wall"]
    if not walls:
        return {}
    los, his = zip(*[mesh_bbox(o) for o in walls])
    x0, y0 = min(v[0] for v in los) - PAD_M, min(v[1] for v in los) - PAD_M
    x1, y1 = max(v[0] for v in his) + PAD_M, max(v[1] for v in his) + PAD_M
    if cutaway:
        section_cut(wall_cut, CUT_KINDS | SITE_CUT_KINDS)
        section_cut(elevation + STAIR_CUT_M, {"furniture"}, types=STAIR_TYPES, cutter_name="topdown_stair_cutter")
        carve_footprint((x0 + PAD_M, y0 + PAD_M, x1 - PAD_M, y1 - PAD_M), elevation - 0.05, wall_cut + 1.0)
        hide_covers(level_id, elevation, wall_cut, (x0 + PAD_M, y0 + PAD_M, x1 - PAD_M, y1 - PAD_M))
        reported = _report_covers(level_id, wall_cut, (x0 + PAD_M, y0 + PAD_M, x1 - PAD_M, y1 - PAD_M))
        # 26 Nov 2026 (audit rule R14, real17 L0: _report_covers named the terrain over the footprint and nothing
        # acted on it): a reported cover still over the footprint is acted on before the render, never shipped
        qa = covers_qa(level_id, elevation, wall_cut, (x0 + PAD_M, y0 + PAD_M, x1 - PAD_M, y1 - PAD_M), reported)
    else:
        qa = {"covers_hidden": [], "covers_left": []}
    import math
    from mathutils import Euler, Vector

    # 25 Oct 2026 (user: "make the top down view a bit angled"): an axonometric view, tilted ``tilt`` degrees from
    # straight down, looking toward ``azimuth`` (0 = north); the frame covers the level's box up to the cut height
    t, az = math.radians(tilt), math.radians(azimuth)
    view = Vector((math.sin(az) * math.sin(t), math.cos(az) * math.sin(t), -math.cos(t))).normalized()
    target = Vector(((x0 + x1) / 2.0, (y0 + y1) / 2.0, elevation))
    # straight down the view direction is parallel to Z (no track axis): the camera is turned about Z only
    rot = view.to_track_quat("-Z", "Y") if t > 0 else Euler((0.0, 0.0, -az)).to_quaternion()
    right, up = rot @ Vector((1.0, 0.0, 0.0)), rot @ Vector((0.0, 1.0, 0.0))
    corners = [Vector((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (elevation, cut)]
    if frame_m is not None:
        fx0, fy0, fx1, fy1 = frame_m
        corners = [Vector((x, y, elevation)) for x in (fx0, fx1) for y in (fy0, fy1)]
    us = [(c - target).dot(right) for c in corners]
    vs = [(c - target).dot(up) for c in corners]
    umin, umax, vmin, vmax = min(us), max(us), min(vs), max(vs)
    w, h = umax - umin, vmax - vmin
    cam = bpy.data.objects.get("topdown_camera")
    if cam is None:
        cam = bpy.data.objects.new("topdown_camera", bpy.data.cameras.new("topdown_camera"))
        sc.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(w, h)
    cam.data.clip_end = 500.0
    centre = target + right * ((umin + umax) / 2.0) + up * ((vmin + vmax) / 2.0)
    cam.location = centre - view * 60.0
    cam.rotation_euler = rot.to_euler()
    sc.camera = cam
    sc.render.resolution_x = res if w >= h else int(res * w / h)
    sc.render.resolution_y = int(res * h / w) if w >= h else res
    if res_xy is not None:
        sc.render.resolution_x, sc.render.resolution_y = int(res_xy[0]), int(res_xy[1])
    sun = bpy.data.objects.get("topdown_sun")
    if sun is None:
        sun = bpy.data.objects.new("topdown_sun", bpy.data.lights.new("topdown_sun", "SUN"))
        sc.collection.objects.link(sun)
    sun.data.energy = 4.0
    sun.rotation_euler = (0.35, 0.25, 0.0)
    sun.hide_render = False
    sc.render.engine = "CYCLES"
    sc.cycles.device = device
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.use_border = False
    sc.view_settings.exposure = 0.0
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    if frame_m is not None:
        x0, y0, x1, y1 = frame_m
    frame = {"level_id": level_id, "elevation": elevation, "x0": x0, "y0": y0, "x1": x1, "y1": y1,
             "w": sc.render.resolution_x, "h": sc.render.resolution_y, "tilt_deg": tilt, "azimuth_deg": azimuth,
             "wall_cut_m": round(wall_cut - elevation, 3),
             # R14: the covers the view's QA hid before the render, and any left (the view then failed its QA)
             "covers_hidden": qa["covers_hidden"], "covers_left": qa["covers_left"],
             "qa": "failed: a cover is left over the footprint" if qa["covers_left"] else "ok",
             "target": list(target), "right": list(right), "up": list(up),
             "umin": umin, "umax": umax, "vmin": vmin, "vmax": vmax}
    with open(out + ".frame.json", "w", encoding="utf-8") as f:
        json.dump(frame, f)
    return frame


def built_levels(wanted=()) -> list:
    """``[(level_id, floor z)]`` of the levels the scene holds that have a floor, lowest first."""
    import bpy

    levels = []
    for col in bpy.data.collections:
        if col.name.startswith("level_"):
            lid = col.name[len("level_"):]
            floors = [o for o in col.all_objects if o.type == "MESH" and str(o.get("wenart_kind")) == "floor"]
            if floors and (not wanted or lid in wanted):
                levels.append((lid, min(bbox(o)[0][2] for o in floors)))
    return sorted(levels, key=lambda x: x[1])


def main(argv) -> int:
    import bpy

    ap = argparse.ArgumentParser(description="top-down views of every level, ceilings off")
    ap.add_argument("--out", required=True)
    ap.add_argument("--levels", default="")
    ap.add_argument("--res", type=int, default=1600)
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--device", default="CPU")
    ap.add_argument("--tilt", type=float, default=TILT_DEG, help="degrees from straight down (0 = a plan)")
    ap.add_argument("--azimuth", type=float, default=AZIMUTH_DEG,
                    help="the view's direction, degrees from north (225: from the north-east to the south-west)")
    a = ap.parse_args(argv)
    from pathlib import Path
    Path(a.out).mkdir(parents=True, exist_ok=True)
    if a.device.upper() != "CPU":                  # the pod: OPTIX, then CUDA (render.configure_device)
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from wenart.blender.render import configure_device
        a.device = "GPU" if configure_device(bpy.context.scene, "auto") != "CPU" else "CPU"
    wanted = [x for x in a.levels.split(",") if x]
    for lid, elev in built_levels(wanted):
        frame = render_level(lid, round(elev, 3), str(Path(a.out) / f"top_{lid}.png"), a.res, a.samples, a.device,
                             a.tilt, a.azimuth)
        print(f"TOPDOWN {lid} {frame.get('w')}x{frame.get('h')}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))
