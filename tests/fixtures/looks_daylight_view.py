"""Looks round L7: ``daylight.apply_view`` / ``restore_view`` in the Blender binary. Run inside Blender:
``blender -b --python looks_daylight_view.py -- <repo root> <out.json> <work dir>``. The production exterior world (the physical sky
with a camera-only sun disc, the cloud layer of a synthetic pure sky) is built for a lamp at 210 degrees / 35 degrees up; a view's
daylight record (sun 100 degrees / 33 up, the world numbers of that elevation, a candidate turned off the sun-consistent rotation) is
applied; an equirectangular camera renders the sky: the brightest direction (the disc) must stand at the view's sun. The JSON gives the
brightest azimuth and elevation before, under the view and after the restore, the lamp's direction, the node values read back and
what ``restore_view`` put back."""
import json, math, sys
import bpy
from pathlib import Path

_args = sys.argv[sys.argv.index("--") + 1:]
root, out_json, work = _args[:3]
sys.path.insert(0, root)
from wenart.blender import daylight as DL    # noqa: E402
from wenart.blender import lighting as LI    # noqa: E402
from wenart.blender import materials as M    # noqa: E402
import numpy as np                           # noqa: E402

WORK = Path(work)
WORK.mkdir(parents=True, exist_ok=True)
RES = (256, 128)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 8
scene.cycles.use_denoising = False
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "Standard"

w, h = 128, 64
img = bpy.data.images.new("sky", w, h, float_buffer=True)
px = np.zeros((h, w, 4), np.float32)
px[...] = (0.3, 0.45, 0.8, 1.0)
px[47:50, 19:22, :3] = 20000.0
px[48, 20, :3] = 30000.0
img.pixels.foreach_set(px.ravel())
path = WORK / "sky.hdr"
img.filepath_raw = str(path)
img.file_format = "HDR"
img.save()
stats = M.puresky_stats(px.reshape(h, w, 4))

cam_data = bpy.data.cameras.new("pano")
cam_data.type = "PANO"
cam_data.panorama_type = "EQUIRECTANGULAR"
cam = bpy.data.objects.new("pano", cam_data)
cam.rotation_euler = (math.pi / 2.0, 0.0, 0.0)          # looking along +Y: compass 0
scene.collection.objects.link(cam)
scene.camera = cam

lighting = {"mood": "warm daylight", "sun_azimuth_deg": 210.0, "sun_elevation_deg": 35.0, "sun_strength": 3.0}
interior = bpy.data.worlds.new("interior")
scene.world = interior
rec = M.exterior_world_nodes(scene, lighting, sun_disc=True, sun_elevation_deg=35.0, sun_azimuth_deg=210.0, sun_wm2=1000.0)
rec = M.exterior_sky_clouds(scene, rec, str(path), M.exterior_cloud_sky(lighting) | {"hdri": "kloofendal_48d_partly_cloudy_puresky"})
assert rec["clouds"]["used"], rec["clouds"]["reason"]
scene.world = bpy.data.worlds[M.EXTERIOR_WORLD]

sun = bpy.data.lights.new("sun", "SUN")
lamp = bpy.data.objects.new("sun", sun)
lamp["wenart_id"] = "sun"
d0 = LI.sun_direction(35.0, 210.0)
from mathutils import Vector                  # noqa: E402
v0 = Vector(d0)
lamp.location = v0 * 30.0
lamp.rotation_euler = (-v0).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(lamp)


def lamp_dir():
    bpy.context.view_layer.update()
    return [round(c, 4) for c in (lamp.matrix_world.to_3x3() @ Vector((0, 0, 1)))]


def brightest(name):
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.filepath = str(WORK / f"{name}.exr")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(WORK / f"{name}.exr"))
    im.colorspace_settings.name = "Non-Color"
    a = np.array(im.pixels[:], dtype=np.float64).reshape(im.size[1], im.size[0], 4)[..., :3]
    lum = a @ np.array([0.2126, 0.7152, 0.0722])
    top = lum >= 0.5 * lum.max()
    rows, cols = np.nonzero(top)
    u = (cols.mean() + 0.5) / lum.shape[1]
    v = (rows.mean() + 0.5) / lum.shape[0]
    return {"azimuth_deg": (((u - 0.5) * 360.0) + 360.0) % 360.0, "elevation_deg": (v - 0.5) * 180.0}


def nodes():
    n = bpy.data.worlds[M.EXTERIOR_WORLD].node_tree.nodes
    return {"cam_rot": round(n[DL.NODE_SKY_CAMERA].sun_rotation, 5), "cam_el": round(n[DL.NODE_SKY_CAMERA].sun_elevation, 5),
            "light_rot": round(n[DL.NODE_SKY_LIGHTING].sun_rotation, 5), "intensity": round(n[DL.NODE_SKY_CAMERA].sun_intensity, 5),
            "bg_cam": round(n[DL.NODE_BG_CAMERA].inputs["Strength"].default_value, 5),
            "bg_light": round(n[DL.NODE_BG_LIGHTING].inputs["Strength"].default_value, 5),
            "mapping": round(math.degrees(n[DL.NODE_MAPPING].inputs["Rotation"].default_value[2]), 4),
            "gain": round(n[DL.NODE_GAIN].inputs["Scale"].default_value, 5)}


plan = M.exterior_cloud_plan(dict(rec, sun_elevation_deg=33.0, sun_azimuth_deg=100.0), stats)
cal = M.exterior_sky_strength(1000.0, 33.0, rec["sky_calibration"]["mood_strength"], rec["sky_calibration"]["mood_factor"])
day = {"sun": {"azimuth_deg": 100.0, "elevation_deg": 33.0},
       "world": {"strength": cal["strength"], "sun_intensity": M.sky_sun_intensity(1000.0, world_strength=cal["strength"])},
       "sky": {"candidates": [{"hdri": "kloofendal_48d_partly_cloudy_puresky", "rotation_deg": 40.0, "file": str(path),
                               "clip": plan["clip"], "gain": plan["gain"], "sun_u": stats["sun_u"]}]}}
from wenart.blender import build as B        # noqa: E402
loaded = B.load_pure_sky(str(path))
sample_ok = loaded["sample"].shape == (64, 128, 3) and loaded["stats"]["sun_u"] == stats["sun_u"] and loaded["file"] == str(path)
out = {"load_pure_sky_ok": bool(sample_ok), "lamp_before": lamp_dir(), "nodes_before": nodes(), "bright_before": brightest("before")}
saved = DL.apply_view(scene, day, 0)
out.update(lamp_under=lamp_dir(), nodes_under=nodes(), bright_under=brightest("under"), measured=saved["measured"],
           expect_strength=day["world"]["strength"], expect_intensity=day["world"]["sun_intensity"], expect_gain=plan["gain"],
           expect_lamp=[round(c, 4) for c in LI.sun_direction(33.0, 100.0)], expect_cam_rot=round(M.sky_sun_rotation_rad(100.0), 5),
           expect_el=round(math.radians(33.0), 5))
DL.restore_view(scene, saved)
out.update(lamp_after=lamp_dir(), nodes_after=nodes(), bright_after=brightest("after"))
Path(out_json).write_text(json.dumps(out))
