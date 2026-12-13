"""Tiny exterior scene of the looks rounds (13 Dec 2026): an off-white box on a lawn under the pipeline's exterior world (a
5,200 K, 1,000 W/m2 sun lamp at 35 degrees, azimuth 225, the physical sky matched to it), one exterior camera on the sunlit
corner and one dark room under the ground with a window portal (a car park three storeys down). Run inside Blender:
``blender -b --python looks_tiny_exterior.py -- <repo root> <out.json> <work dir>``. It locks the project white point on that
scene (``Look.lock_project_whitepoint``, with the record real13's 9 Dec and 13 Dec pods stored: 2,890.7 K metered on a car
park) and renders the exterior view twice at 192 x 108 with 24 samples (about 6 s on a CPU): with the stored white point (the
renders as they were) and with the one the view takes now; the JSON gives the display values (sRGB 0-255) of the sunlit
wall, the sky and the lawn, the exposure record and the project record."""
import argparse, json, math, sys
import bpy
from pathlib import Path

_args = sys.argv[sys.argv.index("--") + 1:]
root, out_json, work = _args[:3]
MODE = _args[3] if len(_args) > 3 else "render"      # "render" (real13's stored record), "reuse" (real19's, lock only)
sys.path.insert(0, root)
from wenart.blender import lighting as L, materials as M, render as R   # noqa: E402
import numpy as np                                                       # noqa: E402

WORK = Path(work)
WORK.mkdir(parents=True, exist_ok=True)
RES = (192, 108)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"


def material(name, rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    m.diffuse_color = (*rgb, 1.0)
    return m


def mesh(kind, name, loc, scale, mat, index):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(size=1.0, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    ob.pass_index = index
    return ob


# the wall albedo of the pipeline's off-white render (materials.render: 0.392 x tint 2.5 = 0.91) and a green lawn
mesh("plane", "lawn", (0, 0, 0), (120, 120, 1), material("lawn", (0.10, 0.22, 0.05)), 1)
mesh("cube", "box", (0, 0, 2.0), (6, 6, 4), material("wall", (0.91, 0.91, 0.91)), 2)

# the sun as lighting.build_lighting makes it
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 1000.0
sun.angle = math.radians(0.53)
sun.use_temperature = True
sun.temperature = 5200.0
sun_ob = bpy.data.objects.new("sun", sun)
from mathutils import Vector                                             # noqa: E402
d = Vector(L.sun_direction(35.0, 225.0))
sun_ob.location = d * 30.0
sun_ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(sun_ob)
sun_ob["wenart_id"] = "sun"

interior = bpy.data.worlds.new("interior")
interior.use_nodes = True
scene.world = interior
M.exterior_world_nodes(scene, {"mood": "warm daylight"}, sun_disc=True, sun_elevation_deg=35.0, sun_azimuth_deg=225.0,
                       sun_wm2=1000.0)
scene["wenart_mood"] = "warm daylight"

cam_data = bpy.data.cameras.new("ext_1")
cam_data.lens = 26.0
cam = bpy.data.objects.new("ext_1", cam_data)
scene.collection.objects.link(cam)
cam.location = (-17.0, -17.0, 1.6)
cam.rotation_euler = (Vector((0, 0, 2.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam["wenart_camera_kind"] = "exterior"
scene.camera = cam

# a car park under the ground: a closed room with a window portal on its roof and next to no light (real13's otopark)
mesh("cube", "otopark", (60.0, 0.0, -9.0), (6, 6, 3), material("concrete", (0.4, 0.4, 0.4)), 3)
portal_data = bpy.data.lights.new("portal", "AREA")
portal_data.size = 1.0
portal_data.cycles.is_portal = True
portal = bpy.data.objects.new("portal", portal_data)
portal.location = (60.0, 0.0, -7.6)
portal.rotation_euler = (math.pi, 0.0, 0.0)               # the emission axis (local -Z) points into the room
scene.collection.objects.link(portal)
portal["wenart_room"] = "r_L-3_otopark"
dark_data = bpy.data.cameras.new("cam_r_L-3_otopark_1")
dark = bpy.data.objects.new("cam_r_L-3_otopark_1", dark_data)
scene.collection.objects.link(dark)
dark.location = (58.5, -2.5, -8.0)
dark.rotation_euler = (Vector((61.0, 2.0, -8.5)) - dark.location).to_track_quat("-Z", "Y").to_euler()
dark["wenart_camera_kind"] = "interior"
dark["wenart_room"] = "r_L-3_otopark"

# the pod's world had its camera sky band 4.7 stops under the sunlit wall (a navy slab): dim this one to the same distance
# (the physical sky of this tiny scene without clouds is only 1.9 under), so the rule is measured where it has work to do
POD_SKY_DIM = 1.0 / 6.5
_bg = bpy.data.worlds[scene["wenart_world_exterior"]].node_tree.nodes["wenart_sky_camera"]
_bg.inputs["Strength"].default_value = _bg.inputs["Strength"].default_value * POD_SKY_DIM

device = R.configure_device(scene, "cpu")
R.configure_render(scene, 24, RES, device, False)
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = R.VIEW_TRANSFORM
scene.view_settings.look = R.LOOK

args = argparse.Namespace(exposure="auto", exposure_target=R.EXPOSURE_TARGET, white_balance="project", ev_offset=0.0)
look = R.Look(scene, args, "warm daylight", set(), None, None, limits=R.EXPOSURE_LIMITS)
look.sun_wm2 = R.scene_sun_wm2(scene)
look.floor_shift = R.sun_floor_shift(look.sun_wm2)
look.haze = set()

# the stored record of real13's 9 Dec / 13 Dec pods: metered on a car park under three storeys
previous = {"whitepoint": [1.851575, 0.818008, 0.295235], "from_camera": "cam_r_L-3_otopark_2",
            "source": "metered on cam_r_L-3_otopark_2 (daylight only: 108 rig objects hidden; the most incident light of 3 candidates)",
            "residual": 0.35, "metered_on": "cam_r_L-3_otopark_2", "daylight_only": True, "kelvin": 2890.7,
            "candidates": [{"camera": "cam_r_L-3_otopark_2", "room_id": "r", "daylight": True, "sunlit": True,
                            "incident_p50": 0.010763, "kelvin": 2890.7}]}
if MODE == "reuse":
    # real19's record of the pod (5,434.2 K from a room at incident 1.69, no `decision`: an older run wrote it): a record that passes today's rule
    previous = {"whitepoint": [1.134093, 0.977155, 0.831453], "from_camera": "cam_r_L0_oda_2_1", "residual": 0.35,
                "source": "metered on cam_r_L0_oda_2_1 (daylight only: 88 rig objects hidden; the most incident light of 3 candidates)",
                "metered_on": "cam_r_L0_oda_2_1", "daylight_only": True, "kelvin": 5434.2, "tint": 4.8, "tried": ["cam_r_L0_oda_1"],
                "candidates": [{"camera": "cam_r_L0_oda_2_1", "room_id": "r", "daylight": True, "sunlit": True,
                                "incident_p50": 1.692024, "kelvin": 5434.2}]}
record = look.lock_project_whitepoint([cam, dark], WORK, RES, previous)
if MODE == "reuse":
    Path(out_json).write_text(json.dumps({"record": record, "usable": R.previous_whitepoint_usable(previous, R.wb_min_incident(1000.0))},
                                         default=str))
    sys.exit(0)


def read(path):
    im = bpy.data.images.load(str(path))
    im.colorspace_settings.name = "Non-Color"          # the PNG's own values, no conversion
    px = np.array(im.pixels[:], dtype=np.float64).reshape(im.size[1], im.size[0], 4)[::-1, :, :3] * 255.0
    bpy.data.images.remove(im)
    return px


def render(tag, whitepoint=None, ev=None):
    R.select_world(scene, cam)                         # as RenderRun.render does before it decides
    rec = look.decide(cam, WORK, RES)
    if whitepoint is not None:
        rec["whitepoint"] = whitepoint
    if ev is not None:
        rec["ev"] = ev
    look.apply(rec)
    scene.camera = cam                                 # metering leaves the last metered camera in place
    path = WORK / f"{tag}.png"
    R.set_output(scene, "PNG")
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return rec, read(path)


def region(img, y0, y1, x0, x1):
    return img[int(y0 * RES[1]):int(y1 * RES[1]), int(x0 * RES[0]):int(x1 * RES[0])].reshape(-1, 3).mean(axis=0)


def luma(rgb):
    return float(0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2])


def sat(rgb):
    return float((max(rgb) - min(rgb)) / max(max(rgb), 1e-9))


def measure(img):
    wall = region(img, 0.40, 0.56, 0.36, 0.64)
    sky = region(img, 0.02, 0.08, 0.1, 0.9)
    lawn = region(img, 0.9, 0.98, 0.1, 0.9)
    return {"wall_srgb": [round(float(v), 1) for v in wall], "wall_luma": round(luma(wall), 1),
            "wall_b_over_r": round(float(wall[2] / wall[0]), 3), "sky_srgb": [round(float(v), 1) for v in sky],
            "lawn_srgb": [round(float(v), 1) for v in lawn], "lawn_saturation": round(sat(lawn), 3)}


def linear_ratio(tag):
    """The camera sky against the sunlit wall in scene-linear light (view transform Raw at EV -8, no white balance): stops
    between the wall and the sky band of the image's upper left (above the horizon, left of the box), and the wall's own value."""
    vs = scene.view_settings
    saved = (vs.view_transform, vs.look, vs.exposure, vs.use_white_balance)
    vs.view_transform, vs.look, vs.exposure, vs.use_white_balance = "Raw", "None", -8.0, False
    R.select_world(scene, cam)
    scene.camera = cam
    R.set_output(scene, "PNG")
    scene.render.filepath = str(WORK / f"{tag}_raw.png")
    bpy.ops.render.render(write_still=True)
    px = read(WORK / f"{tag}_raw.png") / 255.0
    vs.view_transform, vs.look, vs.exposure, vs.use_white_balance = saved
    wall = luma(region(px, 0.40, 0.56, 0.36, 0.64))
    sky = luma(region(px, 0.10, 0.40, 0.02, 0.12))
    lawn = luma(region(px, 0.9, 0.98, 0.1, 0.9))
    return {"wall_linear": round(wall, 5), "sky_linear": round(sky, 5), "lawn_linear": round(lawn, 5),
            "stops_sky_under_wall": round(math.log2(wall / sky), 3) if sky > 0 else None}


result = {"candidates": record.get("candidates"), "tried": record.get("tried"), "daylight_rooms": record.get("daylight_rooms"),
          "record_source": record["source"], "decision": record.get("decision"), "project_kelvin": record.get("kelvin"),
          "exterior_daylight": record.get("exterior_daylight"), "exterior_sky": record.get("exterior_sky"), "views": {}}

world = bpy.data.worlds[scene["wenart_world_exterior"]]
bg = world.node_tree.nodes["wenart_sky_camera"]
sky_strength = float(bg.inputs["Strength"].default_value)
base_strength = float(world["wenart_camera_sky_base_strength"])

# the exposure as the pod's code before this round decided it: the facade median against the interior target, the ground
# (flat only) cap; one metering of the scene gives its inputs
R.select_world(scene, cam)
m = R.meter_camera(scene, cam, WORK, RES, set(), set())
old_ev = R.exterior_exposure(m["incident_p50"], m["ground_p50"], R.EXPOSURE_TARGET, look.view_limits())[0]

cases = (("before", previous["whitepoint"], old_ev, base_strength),       # the stored white point, the old exposure, the world's own sky
         ("after", None, None, sky_strength),                             # the scene's own daylight, the new exposure and sky
         ("facade_ev", None, "ev_facade", sky_strength))                  # the same, at the EV the sunlit wall alone asks for
for tag, wp, ev, strength in cases:
    bg.inputs["Strength"].default_value = strength
    if ev == "ev_facade":
        ev = result["views"]["after"]["exposure"]["ev_facade"]
    rec, img = render(tag, wp, ev)
    keep = ("ev", "ev_facade", "ev_ground", "ground_cap", "ground_rule", "target", "facade_basis", "incident_hi", "incident_p50",
            "ground_p50", "wall_display_srgb", "stops_capped")
    result["views"][tag] = dict(measure(img), ev=rec["ev"], wb_view_rule=rec.get("wb_view_rule"), kelvin=rec["wb_temperature"],
                                daylight_view=look.daylight_whitepoint_for("ext_1"), camera_sky_strength=strength,
                                exposure={k: rec.get(k) for k in keep})
for tag, strength in (("lin_base", base_strength), ("lin_after", sky_strength)):
    bg.inputs["Strength"].default_value = strength
    result["views"][tag] = linear_ratio(tag)
Path(out_json).write_text(json.dumps(result, indent=1, default=str))
