"""The Blender side of ``wenart.review3d views`` (runs inside Blender: ``blender -b scene.blend -P blender_views.py --
--jobs jobs.json``). It only looks at the built scene; it changes nothing in it.

Job kinds (``jobs.json`` is a list):

| kind | what |
|---|---|
| ``plan`` | a level straight from above, walls cut at ``cut_m`` over the floor, the picture's frame and size given (``topdown.render_level``) |
| ``ortho`` | an orthographic view along ``-n`` (``n`` points from the building to the camera): a facade, or a section when ``clip_d`` is set (everything nearer to the camera than the plane ``dot(p, n) = clip_d`` is clipped) |
| ``bird`` | the whole building from a corner, ``tilt`` degrees from straight down, seen from ``azimuth`` (compass degrees of the viewing direction) |

Every job writes ``out`` (PNG) and ``out + ".frame.json"`` (what was rendered).
"""
import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2]))

# what an exterior or section view leaves out: the sky dressing, the lights, the copies of the building and the trees
# and the plot fence (a tree or a fence in front of a facade hides it)
EXTERIOR_HIDE = {"atmosphere", "light", "building_copy", "vegetation_card", "site_decor", "site_decor_part", "site_boundary"}


def prepare_light(sc, sun_dir=(0.45, 0.2, 0.0), sun=3.5, world=0.9):
    """A flat, readable light: a grey world and one sun (the views are for reading, not for looks)."""
    import bpy

    w = sc.world or bpy.data.worlds.new("review3d_world")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.82, 0.84, 0.88, 1.0)
    bg.inputs["Strength"].default_value = world
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    s = bpy.data.objects.get("topdown_sun")
    if s is None:
        s = bpy.data.objects.new("topdown_sun", bpy.data.lights.new("topdown_sun", "SUN"))
        sc.collection.objects.link(s)
    s.data.energy = sun
    s.rotation_euler = sun_dir
    s.hide_render = False
    return s


def prepare_cycles(sc, samples, res_xy):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.use_border = False
    sc.render.resolution_x, sc.render.resolution_y = int(res_xy[0]), int(res_xy[1])
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.exposure = 0.0


def show_exterior():
    """Everything visible except ``EXTERIOR_HIDE`` and the tree and copy collections."""
    import bpy

    from wenart.blender import topdown as TD

    TD.restore_meshes()
    for col in bpy.data.collections:
        col.hide_render = col.name in ("building_copies", "building_instance") or col.name.startswith("veg_")
    for o in bpy.data.objects:
        if o.name.startswith("topdown_"):
            continue
        if o.type == "LIGHT":
            o.hide_render = True
        elif o.type in ("MESH", "EMPTY", "CURVE"):
            o.hide_render = str(o.get("wenart_kind")) in EXTERIOR_HIDE


def scene_box():
    """The world box of the visible meshes of the building (walls, slabs, roofs) in metres: ``(lo, hi)``."""
    import bpy

    from wenart.blender import topdown as TD

    los, his = [], []
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.hide_render and str(o.get("wenart_kind")) in ("wall", "slab", "roof", "exposed_roof"):
            lo, hi = TD.mesh_bbox(o)
            los.append(lo)
            his.append(hi)
    return [min(v[i] for v in los) for i in range(3)], [max(v[i] for v in his) for i in range(3)]


def ortho_camera(name, location, rotation, scale, clip_start, clip_end=1000.0):
    import bpy

    sc = bpy.context.scene
    cam = bpy.data.objects.get(name)
    if cam is None:
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        sc.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = scale
    cam.data.clip_start = clip_start
    cam.data.clip_end = clip_end
    cam.location = location
    cam.rotation_euler = rotation
    sc.camera = cam
    return cam


def render(out, frame):
    import bpy

    bpy.context.scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    Path(out + ".frame.json").write_text(json.dumps(frame), encoding="utf-8")


def do_ortho(job, samples):
    """A facade or a section: ``n`` (camera side), ``u_range`` and ``z_range`` metres (``u`` = ``(-n_y, n_x)`` of absolute
    coordinates), ``res_xy`` pixels; ``clip_d`` the section plane."""
    import bpy
    from mathutils import Vector

    sc = bpy.context.scene
    show_exterior()
    n = Vector((job["n"][0], job["n"][1], 0.0)).normalized()
    u = Vector((-n.y, n.x, 0.0))
    (u0, u1), (z0, z1) = job["u_range"], job["z_range"]
    w, h = u1 - u0, z1 - z0
    lo, hi = scene_box()
    nmax = max((Vector((x, y, 0.0)).dot(n)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]))
    dist = 50.0                                     # the camera stands this far in front of the nearest point
    cam_n = nmax + dist
    pos = u * ((u0 + u1) / 2.0) + n * cam_n + Vector((0.0, 0.0, (z0 + z1) / 2.0))
    rot = (-n).to_track_quat("-Z", "Y").to_euler()
    clip = 0.05 if job.get("clip_d") is None else max(0.05, cam_n - float(job["clip_d"]))
    ortho_camera("review3d_camera", pos, rot, max(w, h), clip)
    prepare_cycles(sc, samples, job["res_xy"])
    # the sun from the camera side, a little from above and from the left
    az = math.atan2(n.y, n.x)
    prepare_light(sc, sun_dir=(math.radians(40.0), 0.0, az + math.radians(90.0) - math.radians(25.0)))
    render(job["out"], {"id": job["id"], "n": [n.x, n.y], "u": [u.x, u.y], "u_range": [u0, u1], "z_range": [z0, z1],
                        "res_xy": job["res_xy"], "clip_d": job.get("clip_d"), "w": job["res_xy"][0], "h": job["res_xy"][1]})


def do_plan(job, samples):
    from wenart.blender import topdown as TD

    sc = bpy_scene()
    prepare_cycles(sc, samples, job["res_xy"])
    levels = dict(TD.built_levels())
    if job["level_id"] not in levels:
        print(f"REVIEW3D {job['id']}: level {job['level_id']} has no floor in the scene")
        return
    # one sun, the same light for every level; render_level sets its own sun and the Cycles settings
    frame = TD.render_level(job["level_id"], round(levels[job["level_id"]], 3), job["out"], max(job["res_xy"]), samples,
                            "CPU", 0.0, 0.0, cutaway=True, wall_cut_m=job.get("cut_m", 1.2), frame_m=job["frame_m"],
                            res_xy=job["res_xy"])
    print(f"REVIEW3D {job['id']} {frame.get('w')}x{frame.get('h')} qa {frame.get('qa')}")


def bpy_scene():
    import bpy

    return bpy.context.scene


def do_bird(job, samples):
    import bpy
    from mathutils import Vector

    sc = bpy.context.scene
    show_exterior()
    lo, hi = scene_box()
    t, az = math.radians(job.get("tilt", 40.0)), math.radians(job["azimuth"])
    view = Vector((math.sin(az) * math.sin(t), math.cos(az) * math.sin(t), -math.cos(t))).normalized()
    rot = view.to_track_quat("-Z", "Y")
    right, up = rot @ Vector((1.0, 0.0, 0.0)), rot @ Vector((0.0, 1.0, 0.0))
    centre = Vector(((lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0, (lo[2] + hi[2]) / 2.0))
    corners = [Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    us = [(c - centre).dot(right) for c in corners]
    vs = [(c - centre).dot(up) for c in corners]
    w, h = (max(us) - min(us)) * 1.12, (max(vs) - min(vs)) * 1.12
    res = int(job.get("res", 1600))
    res_xy = (res, max(64, int(res * h / w))) if w >= h else (max(64, int(res * w / h)), res)
    pos = centre + right * ((max(us) + min(us)) / 2.0) + up * ((max(vs) + min(vs)) / 2.0) - view * 200.0
    ortho_camera("review3d_camera", pos, rot.to_euler(), max(w, h), 1.0, 600.0)
    prepare_cycles(sc, samples, res_xy)
    prepare_light(sc, sun_dir=(math.radians(45.0), 0.0, math.radians(job["azimuth"]) + math.radians(145.0)))
    render(job["out"], {"id": job["id"], "azimuth_deg": job["azimuth"], "tilt_deg": job.get("tilt", 40.0),
                        "w": res_xy[0], "h": res_xy[1], "m_per_px": max(w, h) / max(res_xy)})


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--samples", type=int, default=16)
    a = ap.parse_args(argv)
    jobs = json.loads(Path(a.jobs).read_text(encoding="utf-8"))
    for job in jobs:
        Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
        try:
            {"plan": do_plan, "ortho": do_ortho, "bird": do_bird}[job["kind"]](job, a.samples)
        except Exception as exc:  # noqa: BLE001 - one view that fails is named, the others go on
            import traceback
            print(f"REVIEW3D_FAILED {job.get('id')}: {type(exc).__name__}: {exc}")
            traceback.print_exc()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))
