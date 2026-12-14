"""Looks round L5, review pass 1 item 10: where the cloud layer's sun really stands in the render. Run inside Blender:
``blender -b --python looks_cloud_azimuth.py -- <repo root> <out.json> <work dir>``. A synthetic 128 x 64 pure sky (a blue
sky, one bright sun blob at a known column and elevation) is turned onto the lamp's azimuth by ``materials.exterior_sky_clouds``
for three lamp azimuths; an equirectangular camera at the origin, looking at compass 0 (+Y), renders the world with the cloud layer
and without it (the physical sky); the brightest direction of the difference is the HDRI's sun, as the render shows it. The JSON
gives, per lamp azimuth, that direction (compass degrees), the guard's own measurement, and the record."""
import json, math, sys
import bpy
from pathlib import Path

_args = sys.argv[sys.argv.index("--") + 1:]
root, out_json, work = _args[:3]
sys.path.insert(0, root)
from wenart.blender import materials as M   # noqa: E402
import numpy as np                           # noqa: E402

WORK = Path(work)
WORK.mkdir(parents=True, exist_ok=True)
RES = (256, 128)
HDRI = "kloofendal_48d_partly_cloudy_puresky"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 8
scene.cycles.use_denoising = False
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "Standard"

# the synthetic sky: blue everywhere, a 3 x 3 px sun blob at column 20 (u = 0.164) and row 48 (about 46 degrees up)
w, h = 128, 64
img = bpy.data.images.new("sky", w, h, float_buffer=True)
px = np.zeros((h, w, 4), np.float32)
px[...] = (0.3, 0.45, 0.8, 1.0)
px[47:50, 19:22, :3] = 20000.0
px[48, 20, :3] = 30000.0                    # the one brightest pixel (the stats take it as the sun)
img.pixels.foreach_set(px.ravel())
path = WORK / "sky.hdr"
img.filepath_raw = str(path)
img.file_format = "HDR"
img.save()

cam_data = bpy.data.cameras.new("pano")
cam_data.type = "PANO"
cam_data.panorama_type = "EQUIRECTANGULAR"
cam = bpy.data.objects.new("pano", cam_data)
cam.location = (0.0, 0.0, 0.0)
cam.rotation_euler = (math.pi / 2.0, 0.0, 0.0)          # looking along +Y: compass 0
scene.collection.objects.link(cam)
scene.camera = cam


def render(name):
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.filepath = str(WORK / f"{name}.exr")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(WORK / f"{name}.exr"))
    im.colorspace_settings.name = "Non-Color"
    a = np.array(im.pixels[:], dtype=np.float64).reshape(im.size[1], im.size[0], 4)[..., :3]
    return a @ np.array([0.2126, 0.7152, 0.0722])


def peak_azimuth(diff):
    """The compass azimuth of the brightest blob (the centroid of the pixels above half the peak; the image centre is compass 0 and
    the columns turn clockwise to the right, so the azimuth is (u - 0.5) x 360)."""
    top = diff >= 0.5 * diff.max()
    rows, cols = np.nonzero(top)
    u = (cols.mean() + 0.5) / diff.shape[1]
    return (((u - 0.5) * 360.0) + 360.0) % 360.0


out = {}
for az in (30.0, 135.0, 300.0):
    lighting = {"mood": "warm daylight", "sun_azimuth_deg": az, "sun_elevation_deg": 35.0}
    scene.world = bpy.data.worlds.new(f"interior_{int(az)}")
    for old in [wd for wd in bpy.data.worlds if wd.name == M.EXTERIOR_WORLD]:
        bpy.data.worlds.remove(old)
    rec = M.exterior_world_nodes(scene, lighting, sun_disc=False, sun_elevation_deg=35.0, sun_azimuth_deg=az,
                                 sun_wm2=1000.0, disc_camera_only=True)
    scene.world = bpy.data.worlds[M.EXTERIOR_WORLD]
    plain = render(f"plain_{int(az)}")
    rec2 = M.exterior_sky_clouds(scene, rec, str(path), M.exterior_cloud_sky(lighting) | {"hdri": HDRI})
    clouds = rec2["clouds"]
    if not clouds["used"]:
        out[str(int(az))] = {"used": False, "reason": clouds["reason"], "clouds": {k: clouds.get(k) for k in ("azimuth_error_deg",)}}
        continue
    with_clouds = render(f"clouds_{int(az)}")
    diff = np.abs(with_clouds - plain)
    out[str(int(az))] = {"used": True, "lamp_azimuth_deg": az, "render_azimuth_deg": peak_azimuth(diff),
                         "measured_azimuth_deg": clouds["azimuth_measured_deg"], "measured_error_deg": clouds["azimuth_error_deg"],
                         "rotation_node_deg": clouds["rotation_node_deg"], "plan_rotation_deg": clouds["plan"]["rotation_deg"],
                         "sun_u": clouds["stats"]["sun_u"] if "stats" in clouds else None}

# a layer that is turned 10 degrees off (the plan's rotation wrong) is refused by the guard on the built node, the world stays
lighting = {"mood": "warm daylight", "sun_azimuth_deg": 135.0, "sun_elevation_deg": 35.0}
for old in [wd for wd in bpy.data.worlds if wd.name == M.EXTERIOR_WORLD]:
    bpy.data.worlds.remove(old)
rec = M.exterior_world_nodes(scene, lighting, sun_disc=False, sun_elevation_deg=35.0, sun_azimuth_deg=135.0, sun_wm2=1000.0)
real_plan = M.exterior_cloud_plan
M.exterior_cloud_plan = lambda r, s, cfg=None: dict(real_plan(r, s, cfg), rotation_deg=real_plan(r, s, cfg)["rotation_deg"] + 10.0)
rec3 = M.exterior_sky_clouds(scene, rec, str(path), M.exterior_cloud_sky(lighting) | {"hdri": HDRI})
M.exterior_cloud_plan = real_plan
tree = bpy.data.worlds[M.EXTERIOR_WORLD].node_tree
out["wrong"] = {"used": rec3["clouds"]["used"], "reason": rec3["clouds"]["reason"], "error": rec3["clouds"].get("azimuth_error_deg"),
                "sky": rec3["exterior_sky"], "camera_colour_from": tree.nodes["wenart_sky_camera"].inputs["Color"].links[0].from_node.name}
Path(out_json).write_text(json.dumps(out))
