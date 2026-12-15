"""Tests of the whole building (docs/milestone10.md §3.2, §3.3, §1.6): the pure parts on the CPU (slab plan,
corners, the outside looks, sills, railings, ``build.prepare``) and, with ``WENART_BLENDER``, the build of
``docs/examples/building_m10.example.json`` for both variants (object counts per kind, slab, roof, wall and
ceiling z ranges against the contract's numbers, the terrace without roof or ceiling, the site, the ``ext_*``
cameras, the manifest's variant and assumed entries) and one small CPU render of an exterior camera."""
import copy
import json
import math
import textwrap
from pathlib import Path

import pytest

from wenart import geometry as G
from wenart import views as V
from wenart.blender import build as B
from wenart.blender import cli, geom2d, schemas, shell
from wenart.blender import exterior as E

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = ROOT / "docs" / "examples" / "building_m10.example.json"
EXAMPLE = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
STYLE = ROOT / "tests" / "fixtures" / "blender_style.json"
ALT = "l-1b-acik-mutfak"
BLENDER = cli.find_blender()
needs_blender = pytest.mark.skipif(BLENDER is None, reason="no Blender binary (WENART_BLENDER, /workspace/tools/blender, "
                                                           "/opt/wenart/blender, PATH)")


# --------------------------------------------------------------------------
# Pure parts (CPU)
# --------------------------------------------------------------------------

def test_slab_plan_of_the_example():
    vb = V.variant_building(EXAMPLE, "base")
    plan = shell.slab_plan(vb, vb["levels"], 0.20, True)
    slabs = {s["id"]: s for s in plan["slabs"]}
    assert list(slabs) == ["sl_L-1", "sl_L0", "sl_L1"] and not plan["warnings"] and not plan["assumed"]
    assert [(s["z_top"], s["thickness"]) for s in slabs.values()] == [(-3.0, 0.2), (0.0, 0.2), (3.0, 0.2)]
    assert slabs["sl_L0"]["stairs"] == ["f_L-1_001"] and len(slabs["sl_L0"]["voids"]) == 1
    assert slabs["sl_L1"]["stairs"] == ["f_L0_001"]
    assert plan["by_level"]["L0"]["under"]["id"] == "sl_L0" and plan["by_level"]["L0"]["above"]["id"] == "sl_L1"
    assert plan["by_level"]["L1"]["above"] is None
    verts, faces = shell.slab_solid(slabs["sl_L0"])
    zs = [v[2] for v in verts]
    assert (min(zs), max(zs)) == pytest.approx((-0.2 + shell.SLAB_FACE_GAP, -shell.SLAB_FACE_GAP))
    tops = [f for f in faces if geom2d.face_normal(verts, f)[2] > 0.9]
    area = sum(abs(G.polygon_signed_area([verts[i][:2] for i in f])) for f in tops)
    inset = 10.25 - 2 * shell.SLAB_EDGE_INSET, 8.25 - 2 * shell.SLAB_EDGE_INSET
    assert area == pytest.approx(inset[0] * inset[1] - 1.1 * 3.1, abs=1e-6)        # minus the stair opening


def test_missing_slabs_and_openings_are_derived_and_assumed():
    b = copy.deepcopy(EXAMPLE)
    b["slabs"] = [s for s in b["slabs"] if s["id"] != "sl_L1"]
    for s in b["slabs"]:
        if s["id"] == "sl_L0":
            s["openings"] = []                     # no opening drawn over the basement stair
            s["thickness"] = None
    vb = V.variant_building(b, "base")
    plan = shell.slab_plan(vb, vb["levels"], 0.20, True)
    slabs = {s["id"]: s for s in plan["slabs"]}
    assert slabs["sl_L1"]["source"] == "derived" and slabs["sl_L1"]["status"] == "assumed"
    assert slabs["sl_L1"]["thickness"] == 0.20 and slabs["sl_L1"]["z_top"] == 3.0
    assert slabs["sl_L0"]["thickness"] == 0.20 and len(slabs["sl_L0"]["voids"]) == 1
    assert any("no opening over stair f_L-1_001" in w for w in plan["warnings"])
    reasons = " ".join(a["reason"] for a in plan["assumed"])
    assert "slab_thickness" in reasons and "derived from the wall outline" in reasons
    assert "opening for stair f_L-1_001 added" in reasons


def test_a_stair_arriving_outside_the_opening_is_a_warning():
    plan = {"flights": [{"start": [9.35, 4.5], "end": [9.35, 7.5]}]}
    void = [[8.8, 4.45], [9.9, 4.45], [9.9, 7.55], [8.8, 7.55]]
    assert shell.stair_arrivals(plan, [void]) == []
    assert shell.stair_arrivals({"flights": [{"start": [2, 1], "end": [2, 3]}]}, [void])[0].startswith("arrives at")


def test_corner_joins_close_the_outer_corners():
    walls = [w for w in EXAMPLE["walls"] if w["level_id"] == "L0"]
    ext = shell.corner_extensions(walls)
    assert ext["w_L0_001"] == {"start": [0.0, 0.125], "end": [10.25, 0.125]}      # to the outer wall faces
    assert ext["w_L0_004"] == {"start": [0.125, 8.25], "end": [0.125, 0.0]}
    assert "w_L0_005" not in ext                   # a T-join (its ends meet no wall end) stays as drawn
    trims = shell.trim_wall_overlaps([dict(w, **ext.get(w["id"], {})) for w in walls])
    rects = []
    for w in walls:
        if w["exterior"]:
            quad = G.centerline_to_rectangle(trims[w["id"]]["start"], trims[w["id"]]["end"], w["thickness"])
            xs, ys = [p[0] for p in quad], [p[1] for p in quad]
            rects.append((min(xs), min(ys), max(xs), max(ys)))
    loops = geom2d.rect_union_outline(rects)
    outer = max(loops, key=G.polygon_area)
    assert G.polygon_area(outer) == pytest.approx(10.25 * 8.25)    # the four corners are closed


def test_track_f_look_wrappers_give_the_m9_looks():
    # docs/milestone10.md §1.6b row 20: shell.py calls these; until wenart/blender/looks.py (track F) exists they
    # return the style slots as the M3-M9 shell used them
    style = json.loads(STYLE.read_text(encoding="utf-8"))
    assert shell.wall_face_material(style) == {"material": "plaster_white", "asset": "white_plaster_02", "tint": None}
    assert shell.wet_wall_look(style, {"room_type": "bathroom"})["material"] == "tiles_light"
    assert shell.wet_wall_look({"walls": {"material": "plaster_white"}})["material"] == "plaster_white"
    # 28 Oct 2026 (looks.family_accent): a style with no accent of its own takes its family's accent colour
    acc = shell.accent_walls(EXAMPLE, EXAMPLE["levels"][0], style)
    assert all(look["accent"] and "assumed" in look["reason"] for per in acc.values() for look in per.values())
    assert shell.accent_walls(EXAMPLE, EXAMPLE["levels"][0], dict(style, wall_accent="none")) == {}
    door = shell.door_look(style, {"id": "d", "type": "door"})
    assert (door["material"], door["asset"]) == shell.door_leaf_material(style["door"])
    assert shell.window_frame_look(style, {"id": "w"})["material"] == "painted_metal_white"
    looks = E.resolve_looks(EXAMPLE, style)
    assert shell.facade_look(looks, EXAMPLE["walls"][0]) is looks["facade"]
    from wenart.style import colours                                    # track C's cited table (Milestone 10)
    assert shell.colour_rgb("greige") == pytest.approx(colours.linear_rgb("greige"), abs=1e-3)   # shell rounds to 4
    assert shell.colour_rgb("not a colour") is None


def test_facade_faces_go_to_the_walls_of_their_side():
    vb = V.variant_building(EXAMPLE, "base")
    outlines = {lv["id"]: geom2d.wall_outline([w for w in vb["walls"] if w["level_id"] == lv["id"]])[0]
                for lv in vb["levels"]}
    faces, warnings = B.facade_faces(vb, outlines)
    assert list(faces) == ["w_L-1_001"] and not warnings                 # the south wall of the basement only
    assert faces["w_L-1_001"][0]["direction"] == pytest.approx([0.0, -1.0])
    b = copy.deepcopy(vb)
    b["facade"]["faces"] = [dict(vb["facade"]["faces"][0], side="all", level_id=None, z_range=None),
                            dict(vb["facade"]["faces"][0], side="west", level_id="L0"),
                            dict(vb["facade"]["faces"][0], side="north", level_id="L9")]
    faces, warnings = B.facade_faces(b, outlines)
    outer = {w["id"] for w in b["walls"] if shell.outward_side(w, outlines[w["level_id"]],
                                                              G.segment_midpoint(w["start"], w["end"]))}
    assert set(faces) == outer                                            # side "all": every outer wall
    assert faces["w_L0_004"][-1]["side"] == "west" and faces["w_L0_004"][0]["direction"] is None
    assert sum(len(v) for v in faces.values()) == len(outer) + 1 and not warnings     # L9 is not built


def test_outside_sill_and_balcony_railing():
    wall = next(w for w in EXAMPLE["walls"] if w["id"] == "w_L0_001")
    win = next(o for o in EXAMPLE["openings"] if o["id"] == "win_L0_001")
    level = next(lv for lv in EXAMPLE["levels"] if lv["id"] == "L0")
    verts, _faces, info = shell.sill_box(win, wall, level, True, (0.0, -1.0))
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    assert min(ys) == pytest.approx(0.0 - shell.SILL["projection"])           # proud of the facade (y = 0)
    assert max(ys) == pytest.approx(0.125 - 0.041)                            # from the frame's outer edge
    assert max(zs) == pytest.approx(0.9 + shell.SILL["rise"]) and info["width"] == pytest.approx(1.6 + 0.06)
    balcony = {"id": "r_b", "level_id": "L0", "room_type": "balcony",
               "polygon": [[0.25, -1.375], [3.125, -1.375], [3.125, 0.0], [0.25, 0.0]]}
    walls = [w for w in EXAMPLE["walls"] if w["level_id"] == "L0"]
    edges = shell.railing_edges(balcony, walls)
    assert len(edges) == 3                       # the outer edge and both free sides; the facade side is closed
    lengths = sorted(round(G.distance(p, q), 2) for p, q in edges)
    assert lengths[-1] == pytest.approx(2.875, abs=0.01)
    assert all(max(p[1], q[1]) < 0.0 - 0.04 for p, q in edges)        # nothing along the wall face


def test_prepare_the_whole_building():
    prep = B.prepare(EXAMPLE, "base")
    assert prep["whole"] and [lv["id"] for lv in prep["building"]["levels"]] == ["L-1", "L0", "L1"]
    attic = prep["building"]["levels"][-1]
    assert len(attic["ceiling_planes"]) == 3 and attic["ceiling_planes"][-1] == [0.0, 0.0, 5.4]
    assert prep["open_rooms"] == {"r_L1_teras"} and prep["site"]["mode"] == "full"
    assert list(prep["faces"]) == ["w_L-1_001"] and prep["faces"]["w_L-1_001"][0]["material"] == "stone_cladding"
    assert G.polygon_area(prep["ground_outline"]) == pytest.approx(10.25 * 8.25)
    assert prep["brief"]["site"] == {"value": "full", "assumed": False}               # the building's stored brief
    assert prep["brief"]["slab_thickness"] == {"value": 0.20, "assumed": True}
    assert prep["site"]["terrain"]["changes"][0]["opening_ids"] == ["d_L-1_001"]      # the basement door's side
    alt = B.prepare(EXAMPLE, ALT)
    assert alt["faces"]["w_L-1b_001"][0]["level_moved_from"] == "L-1" and alt["views"]["exterior"] is False
    ground = B.prepare(EXAMPLE, "base", {"values": {"site": "ground", "slab_thickness": 0.25}, "assumed": []})
    assert ground["site"]["mode"] == "ground" and ground["brief"]["slab_thickness"]["value"] == 0.25
    legacy = {k: v for k, v in EXAMPLE.items() if k not in ("slabs", "roof", "variants")}
    assert B.prepare(legacy)["whole"] is False
    with pytest.raises(KeyError):
        B.prepare(EXAMPLE, "nope")
    # no roof evidence (roof: null): the region's roof over the top level (round S8, 14 Dec 2026: a hipped tile roof, no flat lid)
    flat = B.prepare(dict(EXAMPLE, roof=None), "base")
    assert flat["roof"]["type"] == "hip" and flat["roof"]["over_level_id"] == "L1"
    # round F1 (8 Dec 2026, f1_roof_cover): the default roof is a completion, labelled inferred, no longer a bare warning
    assert any("hip clay tile roof at 30 %" in w and "f1_roof_cover" in w for w in flat["warnings"])
    assert [c["kind"] for c in flat["completions"] if c["rule"] == "f1_roof_cover"] == ["roof_default"]
    assert B.interior_camera_fields({"name": "c"}, ALT) == {"name": "c", "kind": "interior", "variant": ALT,
                                                             "view": None, "sides": [], "region_id": None,
                                                             "dropped_reason": None}


def test_an_opening_drawn_above_the_knee_wall_is_a_warning():
    from wenart.blender import roof as R

    prep = B.prepare(EXAMPLE, "base")
    attic = prep["building"]["levels"][-1]
    cut = R.wall_cut(prep["roof"])
    assert B.openings_through_roof(prep["building"], attic, cut) == []        # the gable window fits
    b = copy.deepcopy(prep["building"])
    for o in b["openings"]:
        if o["id"] == "win_L1_001":
            o["wall_id"], o["center"] = "w_L1_001", [3.0, 0.125]             # moved onto the 0.87 m knee wall
    assert any(w.startswith("win_L1_001: its top") for w in B.openings_through_roof(b, attic, cut))
    # a 2.1 m wardrobe against the knee wall shows through the sloped ceiling: listed
    b["furniture"].append({"id": "f_L1_w", "level_id": "L1", "room_id": "r_L1_oyun_odasi", "type": "wardrobe",
                           "source": "added_by_ai", "height": 2.1, "status": "verified", "evidence": [],
                           "footprint": {"center": [3.0, 0.6], "size": [1.8, 0.6], "rotation_deg": 0.0}})
    # a wall cabinet hung at 1.45 m (mount_bottom_m) reaches 2.15 m: under the flat part it fits, at the knee wall not
    b["furniture"].append({"id": "f_L1_c", "level_id": "L1", "room_id": "r_L1_oyun_odasi", "type": "wall_cabinet",
                           "source": "added_by_ai", "height": 0.7, "mount_bottom_m": 1.45, "status": "verified",
                           "evidence": [], "footprint": {"center": [3.0, 4.0], "size": [1.0, 0.35],
                                                         "rotation_deg": 0.0}})
    assert B.pieces_above_ceiling(prep["building"], attic) == []
    assert [w.split(":")[0] for w in B.pieces_above_ceiling(b, attic)] == ["f_L1_w"]
    b["furniture"][-1]["footprint"]["center"] = [3.0, 0.45]
    assert [w.split(":")[0] for w in B.pieces_above_ceiling(b, attic)] == ["f_L1_w", "f_L1_c"]


def test_attic_decor_stays_under_the_roof():
    # real02's exterior views: attic plants (1.6 m, next to the knee wall) stood through the roof and ceiling lights
    # placed at the flat ceiling height (center[2]) floated above it.
    prep = B.prepare(EXAMPLE, "base")
    attic = prep["building"]["levels"][-1]
    b = copy.deepcopy(prep["building"])
    room = "r_L1_oyun_odasi"
    b["decor"] = [
        {"id": "dec_plant_knee", "type": "plant_large", "level_id": "L1", "room_id": room, "host_id": None,
         "center": [3.0, 0.6], "size": [0.6, 0.6, 1.6]},                       # at the 0.87 m knee wall
        {"id": "dec_plant_flat", "type": "plant_large", "level_id": "L1", "room_id": room, "host_id": None,
         "center": [3.0, 4.0], "size": [0.6, 0.6, 1.6]},                       # under the flat part: fits
        {"id": "dec_light_low", "type": "ceiling_light", "level_id": "L1", "room_id": room, "host_id": None,
         "center": [3.0, 2.4, attic["ceiling_height"] - 0.12], "size": [0.4, 0.4, 0.12]},   # slope 2.23 m
        {"id": "dec_light_flat", "type": "ceiling_light", "level_id": "L1", "room_id": room, "host_id": None,
         "center": [3.0, 4.0, attic["ceiling_height"] - 0.12], "size": [0.4, 0.4, 0.12]},
        {"id": "dec_cushion", "type": "cushion", "level_id": "L1", "host_id": "f_x", "center": [3.0, 0.6]},
    ]
    before = copy.deepcopy(b["decor"])
    decor, warnings, not_built = B.decor_under_roof(b, attic)
    assert b["decor"] == before                                               # the building is not changed
    ids = [d["id"] for d in decor]
    assert ids == ["dec_plant_flat", "dec_light_low", "dec_light_flat", "dec_cushion"]
    assert [n["id"] for n in not_built] == ["dec_plant_knee"] and "through the roof" in not_built[0]["reason"]
    low = next(d for d in decor if d["id"] == "dec_light_low")
    assert low["center"] == [3.0, 2.4]                     # no height: the builder hangs it flush under the slope
    assert next(d for d in decor if d["id"] == "dec_light_flat")["center"][2] == pytest.approx(attic["ceiling_height"] - 0.12)
    assert sorted(w.split(":")[0] for w in warnings) == ["dec_light_low", "dec_plant_knee"]
    # a level without a roof over it keeps its decor as it is
    ground = next(lv for lv in prep["building"]["levels"] if lv["id"] == "L0")
    assert B.decor_under_roof(b, ground) == (b["decor"], [], [])


def test_a_roof_terrace_floor_is_the_outside_paving():
    # real02: the roof terraces (rooms open to the sky) got the interior oak parquet (with the unverified stripes it
    # read as an orange band on the roof). The open rooms take the exterior paving look; the others keep the style.
    style = json.loads(STYLE.read_text(encoding="utf-8"))
    prep = B.prepare(EXAMPLE, "base")
    looks = E.resolve_looks(prep["building"], style)
    terrace = next(r for r in prep["building"]["rooms"] if r["id"] in prep["open_rooms"])
    slot, wet = shell.floor_style(terrace, style, looks["paving"])
    assert (slot["material"], wet) == (looks["paving"]["material"], False) and slot["material"] != style["floor"]["material"]
    assert slot.get("asset") == looks["paving"].get("asset")
    assert shell.floor_style(terrace, style) == shell.floor_style(terrace, style, None)          # no look: the style
    assert shell.floor_style(terrace, style, {})[0] == style["floor"]


def test_camera_headroom_under_a_sloped_ceiling():
    from wenart.blender import camsearch

    prep = B.prepare(EXAMPLE, "base")
    attic = prep["building"]["levels"][-1]
    assert camsearch.headroom_ok(attic, (3.0, 4.0))            # under the flat part
    assert not camsearch.headroom_ok(attic, (3.0, 0.5))        # next to the knee wall
    room = next(r for r in prep["building"]["rooms"] if r["id"] == "r_L1_oyun_odasi")
    points, _ = camsearch.candidate_positions(room, prep["building"])
    assert points and all(camsearch.headroom_ok(attic, p) for p in points)


# --------------------------------------------------------------------------
# Blender: the example building, both variants
# --------------------------------------------------------------------------

DUMP = textwrap.dedent("""
    import bpy, json, sys
    out = sys.argv[sys.argv.index("--") + 1]
    rows = {}
    for ob in bpy.data.objects:
        row = {"type": ob.type, "kind": ob.get("wenart_kind"), "status": ob.get("wenart_status"),
               "camera_kind": ob.get("wenart_camera_kind")}
        if ob.type == "MESH" and len(ob.data.vertices):
            mw = ob.matrix_world
            zs = [(mw @ v.co).z for v in ob.data.vertices]
            row["z"] = [min(zs), max(zs)]
            row["faces"] = [{"c": list(mw @ p.center), "n": list(p.normal),
                             "m": ob.data.materials[p.material_index].name if ob.data.materials else None}
                            for p in ob.data.polygons]
        if ob.type == "CAMERA":
            row["shift_y"] = ob.data.shift_y
            row["lens"] = ob.data.lens
            row["location"] = list(ob.location)
        rows[ob.name] = row
    json.dump(rows, open(out, "w"))
""")


@pytest.fixture(scope="module")
def example_builds(tmp_path_factory):
    """Both variants built as the scheduler would: the explicit --out of each (§1.6b row 9); the alternative with
    a brief whose exterior words name the window frames (dark bronze aluminium)."""
    tmp = tmp_path_factory.mktemp("m10e")
    out = tmp / "outputs" / "example" / "scene"
    brief = tmp / "brief.json"
    brief.write_text(json.dumps({"values": {"exterior": {"window_frame": "dark bronze aluminium"}}, "assumed": []}),
                     encoding="utf-8")
    built = {}
    (tmp / "dump.py").write_text(DUMP, encoding="utf-8")
    example = tmp / EXAMPLE_PATH.name          # a copy: the build writes its architect seed beside the building it builds,
    example.write_text(EXAMPLE_PATH.read_text(encoding="utf-8"), encoding="utf-8")   # never beside the committed example
    for variant in ("base", ALT):
        path = cli.build(example, cli.variant_path(out, variant), style=STYLE, no_textures=True,
                         preview_samples=1, camera_policy="search", variant=variant,
                         brief=brief if variant == ALT else None)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        dump = tmp / f"objects_{variant}.json"
        cli.run_blender(tmp / "dump.py", [str(dump)], blend=str(path.parent / "scene.blend"))
        built[variant] = {"path": path, "manifest": manifest, "objects": json.loads(dump.read_text(encoding="utf-8"))}
    built["tmp"] = tmp
    return built


@needs_blender
def test_example_manifest_validates_and_lands_in_the_variant_folders(example_builds):
    base, alt = example_builds["base"], example_builds[ALT]
    assert base["path"].parent.name == "scene" and base["path"].parent.parent.name == "example"
    assert alt["path"].parent == example_builds["tmp"] / "outputs" / "example" / "variants" / ALT / "scene"
    for b in (base, alt):
        schemas.validate_scene_manifest(b["manifest"])
        assert (b["path"].parent / "scene.blend").is_file() and b["manifest"]["build_args"]["variant"] in ("base", ALT)
    # the brief: the stored one for the base, the --brief file for the alternative (its values in the fingerprint)
    assert base["manifest"]["build_args"]["brief"]["exterior"]["assumed"] is True
    assert alt["manifest"]["build_args"]["brief"]["exterior"]["value"]["window_frame"] == "dark bronze aluminium"
    assert (alt["path"].parent / cli.BRIEF_FILE).is_file()
    assert cli.build_fingerprint(str(EXAMPLE_PATH), str(STYLE), None, None, True, 1, False, "search", None, ALT,
                                 cli.load_brief_arg(example_builds["tmp"] / "brief.json")) == \
        alt["manifest"]["build_fingerprint"]


@needs_blender
def test_example_object_counts_per_kind(example_builds):
    m = example_builds["base"]["manifest"]
    kinds = {}
    for o in m["objects"]:
        kinds.setdefault(o["kind"], set()).add(o["wenart_id"])
    levels = {"L-1", "L0", "L1"}
    assert kinds["wall"] >= {w["id"] for w in EXAMPLE["walls"] if w["level_id"] in levels}
    assert not any(w["wenart_id"].startswith("w_L-1b") for w in m["objects"] if w["kind"] == "wall")
    assert kinds["slab"] == {"sl_L-1", "sl_L0", "sl_L1"} and kinds["roof"] == {"roof"}
    # §1.6b row 11: the site kinds
    assert kinds["terrain"] == {"ground"} and kinds["site_wall"] == {"sw_L0_001", "sw_L0_002", "sw_L0_003", "sw_L0_004"}
    # Milestone 11 (docs/milestone11.md §1.1 E11): inferred paths from the drawn plot's edge to the two entrances;
    # the drawn plot keeps its walls (no hedge) and its drawn tree (no inferred trees)
    assert kinds["site_area"] == {"sp_001", "spk_001", "path_d_L-1_001", "path_d_L0_001"}
    assert kinds["site_decor"] == {"tree_sd_L0_001"} and "site_boundary" not in kinds
    assert "site" not in kinds and "light_well" not in kinds          # the south side is open: no light well
    sills = [o for o in m["objects"] if o["name"].endswith("_sill")]
    windows = {o["id"] for o in EXAMPLE["openings"] if o["type"] == "window" and o["level_id"] in levels}
    assert {o["wenart_id"] for o in sills} == windows and all(o["status"] == "assumed" for o in sills)
    ceilings = {o["wenart_id"] for o in m["objects"] if o["kind"] == "ceiling"}
    rooms = {r["id"] for r in EXAMPLE["rooms"] if r["level_id"] in levels}
    assert ceilings == rooms - {"r_L1_teras"}                        # the roof terrace is open to the sky
    floor = next(o for o in m["objects"] if o["kind"] == "floor" and o["wenart_id"] == "r_L1_teras")
    assert floor.get("open_to_sky") is True
    assert floor["material"].split("__")[0] == m["exterior_looks"]["paving"]["material"]     # outside paving, not parquet
    parking = next(o for o in m["objects"] if o["wenart_id"] == "spk_001")
    assert parking["area_id"] == "sa_L0_otopark" and parking["slug"] == "paving" and parking["colour"] == "grey"


@needs_blender
def test_example_z_ranges_against_the_contract(example_builds):
    objs = example_builds["base"]["objects"]
    gap = shell.SLAB_FACE_GAP
    for sid, z_top in (("sl_L-1", -3.0), ("sl_L0", 0.0), ("sl_L1", 3.0)):
        assert objs[sid]["z"] == pytest.approx([z_top - 0.2 + gap, z_top - gap], abs=1e-4)
    assert objs["roof"]["z"] == pytest.approx([3.65 - 0.25 / math.cos(math.radians(35.0)), 6.888], abs=2e-3)
    # walls of the lower levels run to the next floor; the attic walls end at the roof underside
    assert objs["w_L-1_001"]["z"] == pytest.approx([-3.0, 0.0], abs=1e-4)
    assert objs["w_L0_002"]["z"] == pytest.approx([0.0, 3.0], abs=1e-4)
    under_ridge = 6.888 - 0.25 / math.cos(math.radians(35.0))
    assert objs["w_L1_002"]["z"] == pytest.approx([3.0, under_ridge], abs=2e-3)       # gable end
    # the south attic wall: a 0.87 m knee wall, under the roof terrace a 1.00 m parapet (§1.6b row 13)
    south = objs["w_L1_001"]["faces"]
    knee = [f for f in south if f["n"][2] > 0.1 and f["c"][0] < 6.0]
    parapet = [f for f in south if f["n"][2] > 0.9 and f["c"][0] > 6.3]
    assert knee and all(f["c"][2] < 3.0 + 0.870 + 0.01 for f in knee)
    assert parapet and all(f["c"][2] == pytest.approx(4.0, abs=1e-4) for f in parapet)
    entry = next(o for o in example_builds["base"]["manifest"]["objects"] if o["name"] == "w_L1_001")
    assert [p["z_top"] for p in entry["parapet"]] == [4.0]
    # floors at the level elevations; the hall above the basement stair is cut by the opening
    assert objs["r_L0_hol_floor"]["z"] == pytest.approx([0.0, 0.0], abs=2e-3)
    void = next(s for s in B.prepare(EXAMPLE)["slabs"]["slabs"] if s["id"] == "sl_L0")["voids"][0]
    x0, y0, x1, y1 = G.bbox(void)
    hall = objs["r_L0_hol_floor"]["faces"]
    assert not any(x0 < f["c"][0] < x1 and y0 < f["c"][1] < y1 for f in hall)
    assert "f_L-1_001_void" not in objs and "f_L0_001_void" not in objs              # no capped shaft
    # the site: the ground from the basement floor (south, the basement door's side) to 0.00
    assert objs["ground"]["z"] == pytest.approx([-3.0, 0.0], abs=1e-4)
    assert objs["sw_L0_001"]["z"][0] == pytest.approx(-3.1, abs=1e-4)


@needs_blender
def test_example_attic_ceiling_slopes_the_plinth_is_stone_and_the_frames(example_builds):
    objs = example_builds["base"]["objects"]
    ceiling = objs["r_L1_oyun_odasi_ceiling"]
    nz = [f["n"][2] for f in ceiling["faces"]]
    assert all(n < 0 for n in nz) and any(n > -0.99 for n in nz) and any(n < -0.999 for n in nz)
    assert ceiling["z"][1] == pytest.approx(5.4, abs=1e-4) and ceiling["z"][0] < 4.0
    hall = objs["r_L0_hol_ceiling"]
    assert all(f["n"][2] < -0.999 for f in hall["faces"])         # a floor below the roof keeps a flat ceiling
    # the south basement wall: stone cladding from -3 to -2 (facade.faces: side south, z_range), render above
    south = [f for f in objs["w_L-1_001"]["faces"] if f["n"][1] < -0.9]
    # Track F: an exterior material with a colour is named <slug>__<colour> (render__white); compare the slugs.
    low = {f["m"].split(".")[0].split("__")[0] for f in south if f["c"][2] < -2.0}
    high = {f["m"].split(".")[0].split("__")[0] for f in south if f["c"][2] > -2.0}
    assert low == {"stone_cladding"} and high == {"render"}
    west = [f for f in objs["w_L-1_004"]["faces"] if f["n"][0] < -0.9]  # another side: no plinth
    assert west and {f["m"].split(".")[0].split("__")[0] for f in west} == {"render"}
    # the wall between the attic hall and the roof terrace shows the facade on the terrace side
    terrace_side = [f for f in objs["w_L1_006"]["faces"] if f["n"][1] < -0.9 and 6.3 < f["c"][0] < 10.0]
    assert terrace_side and {f["m"].split(".")[0].split("__")[0] for f in terrace_side} == {"render"}
    # window frames: the base has no outside look of its own (the fallback "interior"); the alternative's brief
    # names dark bronze aluminium, on the outer faces only
    m = example_builds["base"]["manifest"]
    assert m["whole_building"]["outside"]["frames_outside"] == 0
    assert m["exterior_looks"]["window_frame"]["source"] == "fallback"
    alt = example_builds[ALT]
    look = alt["manifest"]["exterior_looks"]["window_frame"]
    # Track C's frame words: dark bronze aluminium is the dark bronze metal look (its colour is the material's).
    assert (look["material"], look["colour"], look["source"]) == ("dark_bronze", None, "brief")
    frame = alt["objects"]["win_L0_001_frame"]["faces"]
    out = {f["m"].split(".")[0].split("__")[0] for f in frame if f["n"][1] < -0.5}
    inside = {f["m"].split(".")[0].split("__")[0] for f in frame if f["n"][1] > 0.5}
    assert out == {"dark_bronze"} and "dark_bronze" not in inside


@needs_blender
def test_example_cameras_per_variant(example_builds):
    base, alt = example_builds["base"]["manifest"], example_builds[ALT]["manifest"]
    ext = [c for c in base["cameras"] if c.get("kind") == "exterior"]
    assert len(ext) >= 5 and all(c["name"].startswith("ext_") for c in ext)
    assert all(c["variant"] == "base" and c["dropped_reason"] is None for c in base["cameras"])
    assert {c["region_id"] for c in ext if c["view"] == "elevation"} == {"r7", "r8"}
    inside = [c for c in base["cameras"] if c.get("kind") == "interior"]
    assert {c["room_id"] for c in inside} == {r["id"] for r in EXAMPLE["rooms"] if r["level_id"] in ("L-1", "L0", "L1")}
    assert all(c["view"] is None and c["sides"] == [] for c in inside)
    objs = example_builds["base"]["objects"]
    for c in ext:
        assert objs[c["name"]]["camera_kind"] == "exterior" and objs[c["name"]]["shift_y"] == pytest.approx(c["shift_y"])
    dropped = base["cameras_dropped"]
    assert len(ext) + len(dropped) == 7 and all(d["dropped_reason"] for d in dropped)
    assert not {d["name"] for d in dropped} & set(objs)                  # no camera object for a dropped view
    assert base["whole_building"]["exterior_cameras"]["dropped"] == [d["name"] for d in dropped]
    # the alternative renders only its changed room and lists the base views for the rest
    assert {c["room_id"] for c in alt["cameras"]} == {"r_L-1b_salon_acik_mutfak"}
    assert all(c["variant"] == ALT for c in alt["cameras"])
    assert alt["variant"]["rooms_changed"] == ["r_L-1b_salon_acik_mutfak"] and alt["variant"]["exterior_changed"] is False
    reasons = {r["room_id"]: r["reason"] for r in alt["rooms_without_view"]}
    assert reasons["r_L-1b_hol"] == "same as r_L-1_hol" and reasons["r_L0_hol"] == "unchanged in variant"
    assert alt["whole_building"]["exterior_cameras"]["planned"] == [] and alt["cameras_dropped"] == []
    assert alt["whole_building"]["exterior_cameras"]["from"] == "base"
    assert [v["id"] for v in base["variants"]] == ["base", ALT]
    assert not any(n.startswith("w_L-1_") for n in example_builds[ALT]["objects"])


@needs_blender
def test_example_assumed_entries(example_builds):
    m = example_builds["base"]["manifest"]
    fields = {(a["object"], a["field"]) for a in m["assumed"]}
    assert ("roof", "thickness") in fields and ("roof", "parapet_height:ro_001") in fields
    assert ("w_L1_001,w_L1_002", "parapet") in fields
    assert ("site", "terrain_slope") in fields and ("site", "ground:-y") in fields       # the basement door's side
    assert ("sw_L0_001", "height") in fields and ("tree_sd_L0_001", "tree") in fields
    assert ("exterior", "facade") in fields and ("exterior", "roof") in fields          # the fallback looks
    assert any(a["field"] == "sill" for a in m["assumed"])
    roof = m["whole_building"]["roof"]
    assert roof["planes_source"] == "building" and roof["derived_check"]["equivalent"] is True
    assert set(roof["parapets"]) == {"w_L1_001", "w_L1_002"} and roof["knee_wall_check"]["drawn"] == 1.0
    assert m["site"]["built"] is True and m["site"]["terrain"]["kind"] == "sides"
    assert m["site"]["terrain"]["changes"][0]["opening_ids"] == ["d_L-1_001"] and m["site"]["light_wells"] == []
    assert m["exterior_looks"]["facade"]["material"] == "render" and m["brief"]["site"]["value"] == "full"
    sun = next(o for o in m["objects"] if o["name"] == "sun")
    assert sun["assumed"]["north_deg"] == 0.0 and sun["assumed"]["azimuth_building_deg"] == pytest.approx(210.0)


@needs_blender
def test_small_cpu_render_of_an_exterior_camera(example_builds):
    m = example_builds["base"]["manifest"]
    cam = next(c["name"] for c in m["cameras"] if c.get("kind") == "exterior" and c["view"] == "corner")
    scene = example_builds["base"]["path"].parent / "scene.blend"
    out = example_builds["tmp"] / "outputs" / "example" / "renders"
    manifest_path = cli.render(scene, out, cameras=cam, samples=8, res="320x180", device="cpu")
    rm = json.loads(manifest_path.read_text(encoding="utf-8"))
    schemas.validate_render_manifest(rm)
    entry = next(e for e in rm["renders"] if e["camera"] == cam)
    assert entry["room_id"] is None and entry["level_id"] is None
    assert entry["exposure"]["meter"]["metered"] == "facade" and entry["exposure"]["ev"] < 0.0
    from PIL import Image

    with Image.open(out / f"{cam}.png") as img:
        assert img.size == (320, 180)
        lo, hi = img.convert("L").getextrema()
        assert hi - lo > 40                     # a picture, not a flat frame


def _low_eaves_building() -> dict:
    """One 4 x 3 m room under a gable roof whose eaves lie 0.30 m below its floor (review #23): the south and
    north walls stand wholly above the roof underside."""
    ev = [{"file": "x.dxf", "method": "vector", "confidence": 1.0}]

    def wall(wid, start, end):
        return {"id": wid, "level_id": "L0", "start": start, "end": end, "thickness": 0.2, "exterior": True,
                "status": "verified", "evidence": ev}

    return {"schema_version": "0.1", "status": "ok", "project": {"id": "low", "brief": {}}, "documents": [],
            "levels": [{"id": "L0", "label": "L0", "order": 0, "elevation": 0.0, "ceiling_height": 2.4,
                        "evidence": ev}],
            "walls": [wall("w_s", [-0.2, -0.1], [4.2, -0.1]), wall("w_n", [-0.2, 3.1], [4.2, 3.1]),
                      wall("w_w", [-0.1, -0.2], [-0.1, 3.2]), wall("w_e", [4.1, -0.2], [4.1, 3.2])],
            "openings": [{"id": "win_1", "type": "window", "level_id": "L0", "wall_id": "w_s", "center": [2.0, -0.1],
                          "width": 1.0, "height": 1.0, "sill_height": 0.9, "status": "verified", "evidence": ev}],
            "rooms": [{"id": "r_1", "level_id": "L0", "label": "Room", "room_type": "living",
                       "polygon": [[0.0, 0.0], [4.0, 0.0], [4.0, 3.0], [0.0, 3.0]], "area_computed": 12.0,
                       "status": "verified", "evidence": ev}],
            "furniture": [], "decor": [], "conflicts": [], "unverified": [], "warnings": [],
            "roof": {"type": "gable", "type_source": "section", "over_level_id": "L0",
                     "outline": [[-0.5, -0.5], [4.5, -0.5], [4.5, 3.5], [-0.5, 3.5]],
                     "ridge_lines": [[[-0.5, 1.5], [4.5, 1.5]]], "eaves_height": {"value": -0.3, "method": "vector"},
                     "pitches_deg": [{"value": 35.0, "method": "vector"}], "planes": [], "evidence": []}}


@needs_blender
def test_walls_wholly_above_the_roof_underside_are_listed_not_a_crash(tmp_path):
    # review #23: the roof underside below the floor along a whole wall: no wall, a warning and an assumed entry
    path = tmp_path / "low.json"
    path.write_text(json.dumps(_low_eaves_building()), encoding="utf-8")
    m = json.loads(cli.build(path, tmp_path / "scene", no_textures=True, preview_samples=1).read_text(encoding="utf-8"))
    walls = {o["wenart_id"] for o in m["objects"] if o["kind"] == "wall"}
    assert {"w_w", "w_e"} <= walls and not {"w_s", "w_n"} & walls
    assert any(w.startswith("w_s: the roof underside lies below the floor") and "win_1" in w for w in m["warnings"])
    assert {("w_s", "not_built"), ("w_n", "not_built")} <= {(a["object"], a["field"]) for a in m["assumed"]}


def _two_attic_rooms() -> dict:
    """A 4 x 4 m attic under a gable roof (eaves 1.00 m at y -0.5, ridge along x at y 2.0, 35 degrees): a narrow
    windowless room along the eaves (y 0..1) listed before a windowless room under the ridge (review #28)."""
    b = _low_eaves_building()
    ev = b["walls"][0]["evidence"]

    def wall(wid, start, end):
        return {"id": wid, "level_id": "L0", "start": start, "end": end, "thickness": 0.2, "exterior": True,
                "status": "verified", "evidence": ev}

    b["walls"] = [wall("w_s", [-0.2, -0.1], [4.2, -0.1]), wall("w_n", [-0.2, 4.1], [4.2, 4.1]),
                  wall("w_w", [-0.1, -0.2], [-0.1, 4.2]), wall("w_e", [4.1, -0.2], [4.1, 4.2])]
    b["openings"] = []
    room = b["rooms"][0]
    b["rooms"] = [dict(room, id="r_low", polygon=[[0.0, 0.0], [4.0, 0.0], [4.0, 1.0], [0.0, 1.0]], area_computed=4.0),
                  dict(room, id="r_high", polygon=[[0.0, 1.0], [4.0, 1.0], [4.0, 4.0], [0.0, 4.0]], area_computed=12.0)]
    b["roof"] = dict(b["roof"], outline=[[-0.5, -0.5], [4.5, -0.5], [4.5, 4.5], [-0.5, 4.5]],
                     ridge_lines=[[[-0.5, 2.0], [4.5, 2.0]]], eaves_height={"value": 1.0, "method": "vector"})
    return b


@needs_blender
def test_each_attic_room_light_hangs_under_its_own_ceiling(tmp_path):
    from wenart.blender import lighting
    from wenart.blender import roof as R

    b = _two_attic_rooms()
    path = tmp_path / "attic.json"
    path.write_text(json.dumps(b), encoding="utf-8")
    m = json.loads(cli.build(path, tmp_path / "scene", no_textures=True, preview_samples=1).read_text(encoding="utf-8"))
    level = dict(b["levels"][0])
    planes = R.ceiling_planes(R.roof_model(b["roof"], b), level)
    lights = {o["element_id"]: o["center"] for o in m["objects"] if o["kind"] == "light" and o.get("element_id")}
    assert set(lights) == {"r_low", "r_high"}
    sizes = {o["element_id"]: o["size"] for o in m["objects"] if o["kind"] == "light" and o.get("element_id")}

    def at(_level, px, py):
        return min(float(a) * px + float(bb) * py + float(c) for a, bb, c in planes)

    for rid, (x, y, z) in lights.items():
        # Milestone 11 (track C): the whole light square stays under the slope (the lowest of its centre and
        # corners; the centre alone let the downhill half rise through the roof of real02)
        own = lighting.light_ceiling(at, level, (x, y), sizes[rid], 99.0)
        assert z == pytest.approx(own - lighting.AREA_LIGHT_CEILING_GAP, abs=2e-3), rid
    assert lights["r_high"][2] > lights["r_low"][2] + 0.3      # (0.5 with the centre-only rule of M10)


def test_a_ceiling_light_under_a_very_low_slope_is_not_built():
    """M11 pod G2b (real02 attic bathroom, sloped ceiling 1.45 m): the light hung flush under the slope hung at eye
    height in front of the camera. A light whose bottom would be under 2.0 m is not built (listed)."""
    prep = B.prepare(EXAMPLE, "base")
    attic = prep["building"]["levels"][-1]
    b = copy.deepcopy(prep["building"])
    b["decor"] = [{"id": "dec_low_light", "type": "ceiling_light", "level_id": "L1", "room_id": "r_L1_oyun_odasi",
                   "host_id": None, "center": [3.0, 0.3, attic["ceiling_height"] - 0.12], "size": [0.4, 0.4, 0.12]}]
    decor, warnings, not_built = B.decor_under_roof(b, attic)
    assert decor == [] and [n["id"] for n in not_built] == ["dec_low_light"] and "< 2.0 m" in not_built[0]["reason"]
