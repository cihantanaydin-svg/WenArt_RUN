"""Looks round L5 (14 Dec 2026): a sunny day in every exterior view.

The user: every exterior view reads as an overcast winter afternoon (a grey or stormy sky, flat light, a hard green horizon
under the sky). CPU tests of the general rules: the exterior sky is chosen from a CLASS (clear / few clouds) and never an
overcast layer by default, the HDRI's sun and the lamp agree, the sun models the facades the views show, the horizon is
broken and hazed, the exposure of a small sunlit facade view is not pulled to grey. A pod must show the rest (the list is
in docs/progress.md, "Looks round L5")."""
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from wenart.blender import materials as M

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# 1. the sky class
# --------------------------------------------------------------------------

def test_the_yaml_block_and_the_builtin_copy_are_one():
    assert DEFAULTS["exterior_sky"] == M.EXTERIOR_SKY_LOOK


def test_every_sky_has_a_class_and_the_measured_share_agrees_with_it():
    for hid, e in M.PURESKY_HDRIS.items():
        assert hid.endswith("_puresky") and e["class"] in M.SKY_CLASSES, hid
        if e["class"] in ("clear", "few_clouds", "partly_cloudy", "broken"):
            assert e["cloud_share"] is not None and e["sun_deg"] is not None, hid
            assert M.sky_class_of(e["cloud_share"]) == e["class"], hid      # the class is the measure's, not a label
    assert M.sky_class_of(None) is None
    assert [M.sky_class_of(x) for x in (0.0, 0.049, 0.05, 0.19, 0.2, 0.39, 0.4, 1.0)] == \
        ["clear", "clear", "few_clouds", "few_clouds", "partly_cloudy", "partly_cloudy", "broken", "broken"]


def test_a_daylight_mood_gets_a_clear_or_few_clouds_sky_never_the_grey_layer():
    for mood, elevation in (("warm daylight", 35), ("cool daylight", 55), ("bright noon", 65), ("studio sun", 40)):
        choice = M.exterior_cloud_sky({"mood": mood, "sun_elevation_deg": elevation})
        assert choice["hdri"] is not None and choice["class"] in ("clear", "few_clouds"), mood
        assert choice["class"] in choice["classes"] and choice["inferred"] is True
        assert choice["hdri"] != "kloofendal_38d_partly_cloudy_puresky"          # the grey altocumulus of every old render
        assert abs(choice["sun_offset_deg"]) <= M.EXTERIOR_SKY_LOOK["sun_elevation_tol_deg"], mood
    default = M.exterior_cloud_sky({"mood": "warm daylight", "sun_elevation_deg": 35})
    assert default["hdri"] == "kloofendal_48d_partly_cloudy_puresky" and default["class"] == "few_clouds"
    assert M.exterior_cloud_sky({"mood": "bright noon", "sun_elevation_deg": 65})["class"] == "clear"


def test_an_overcast_hdri_is_refused_for_the_default_mood_and_allowed_for_a_named_overcast_mood():
    classes = M.exterior_cloud_sky({"mood": "warm daylight", "sun_elevation_deg": 35})["classes"]
    for hid in ("overcast_soil_puresky", "kloofendal_overcast_puresky", "kloppenheim_07_puresky",
                "kloofendal_38d_partly_cloudy_puresky", "qwantani_sunset_puresky"):
        reason = M.sky_refusal(hid, classes)
        assert reason and "refused" in reason, hid
    assert M.sky_refusal("kloofendal_48d_partly_cloudy_puresky", classes) is None
    assert "not a known pure sky" in M.sky_refusal("made_up_puresky", classes)
    # the overcast moods are named by the brief: their own overcast sky stays
    over = M.exterior_cloud_sky({"mood": "overcast", "sun_elevation_deg": 45})
    assert over["class"] == "overcast" and M.sky_refusal(over["hdri"], over["classes"]) is None
    # ... and the cloud layer itself refuses a wrong-class sky that a caller hands it (no bpy needed: refused first)
    choice = {"hdri": "overcast_soil_puresky", "classes": classes, "reason": "x"}
    out = M.exterior_sky_clouds({}, {"name": M.EXTERIOR_WORLD}, "/nowhere/x.hdr", choice)
    assert out["clouds"]["used"] is False and "refused" in out["clouds"]["reason"]
    assert out["exterior_sky"] == M.EXTERIOR_SKY_PHYSICAL


def test_no_sky_of_the_class_near_the_lamp_keeps_the_physical_sky_and_names_the_missing_one():
    table = {"a_puresky": {"class": "overcast", "sun_deg": None}, "b_puresky": {"class": "clear", "sun_deg": 80.0}}
    got = M.pick_pure_sky(("few_clouds", "clear"), 35.0, table=table)
    assert got["hdri"] is None and "few_clouds/clear" in got["missing"] and "35" in got["missing"]
    # the same through the mood: a lamp at 5 degrees has no sunny pure sky within the window (a missing sky, a finding)
    low = M.exterior_cloud_sky({"mood": "warm daylight", "sun_elevation_deg": 3})
    assert low["hdri"] is None and "physical sky with the sun disc" in low["reason"] and "missing" in low["reason"]


def test_the_nearest_sun_in_the_first_class_that_has_one_is_chosen():
    table = {"f1_puresky": {"class": "few_clouds", "sun_deg": 48.0}, "f2_puresky": {"class": "few_clouds", "sun_deg": 38.0},
             "c1_puresky": {"class": "clear", "sun_deg": 35.0}}
    assert M.pick_pure_sky(("few_clouds", "clear"), 35.0, table=table)["hdri"] == "f2_puresky"
    assert M.pick_pure_sky(("clear", "few_clouds"), 35.0, table=table)["hdri"] == "c1_puresky"
    # a class with nothing inside the window gives way to the next one; none inside any window: no sky
    tight = {"sun_elevation_tol_deg": 5.0}
    far_only = {k: v for k, v in table.items() if k != "f2_puresky"}
    assert M.pick_pure_sky(("few_clouds", "clear"), 35.0, tight, table=far_only)["hdri"] == "c1_puresky"
    assert M.pick_pure_sky(("few_clouds",), 35.0, tight, table=far_only)["hdri"] is None


def test_the_azimuth_is_computed_from_the_image_and_the_node_not_from_the_plan():
    """Review pass 1 item 10: the sun's world azimuth comes from the image's sun column and the Mapping's rotation (what the built
    node holds); the plan's rotation puts it on the lamp, a rotation that is off by more than the tolerance does not."""
    tol = M.EXTERIOR_SKY_LOOK["sun_azimuth_tol_deg"]
    stats = {"band_mean": 2.0, "sun_phi_deg": -36.035, "sun_u": 0.6, "sun_elevation_deg": 48.0, "clip": 10.0, "band_deg": [2.0, 30.0]}
    stats["sun_phi_deg"] = (0.5 - stats["sun_u"]) * 360.0
    for az in (0.0, 45.0, 210.0, 225.0, 299.5):
        plan = M.exterior_cloud_plan({"sun_elevation_deg": 35.0, "sun_azimuth_deg": az}, stats)
        at = M.hdri_sun_world_azimuth_deg(stats["sun_u"], plan["rotation_deg"])
        assert M.azimuth_error_deg(at, az) <= tol and at == pytest.approx(az % 360.0, abs=1e-3)
        assert M.azimuth_error_deg(M.hdri_sun_world_azimuth_deg(stats["sun_u"], plan["rotation_deg"] + 5.0), az) == pytest.approx(5.0, abs=1e-3)
    assert plan["sun_elevation_offset_deg"] == pytest.approx(13.0)
    assert M.azimuth_error_deg(359.0, 1.0) == pytest.approx(2.0)



@pytest.mark.skipif(shutil.which("blender") is None and not os.environ.get("WENART_BLENDER"),
                    reason="no Blender binary (WENART_BLENDER or PATH)")
def test_the_cloud_layers_sun_stands_at_the_lamps_azimuth_in_a_real_render_and_a_wrong_turn_is_refused(tmp_path):
    """Review pass 1 item 10, in the Blender binary: an equirectangular camera renders the exterior world with and without the
    cloud layer of a synthetic pure sky (one sun blob); the brightest direction of the difference is at the lamp's azimuth
    (30, 135, 300) within 1 degree plus the render's pixel; the guard's own measurement agrees; a layer turned 10 degrees off is
    refused with the world left as it was."""
    binary = os.environ.get("WENART_BLENDER") or shutil.which("blender")
    out = tmp_path / "az.json"
    script = ROOT / "tests" / "fixtures" / "looks_cloud_azimuth.py"
    proc = subprocess.run([binary, "-b", "--python", str(script), "--", str(ROOT), str(out), str(tmp_path / "w")],
                          capture_output=True, text=True, timeout=900)
    assert out.exists(), proc.stdout[-2000:] + proc.stderr[-2000:]
    res = json.loads(out.read_text())
    for az in ("30", "135", "300"):
        r = res[az]
        assert r["used"] is True, r
        assert M.azimuth_error_deg(r["render_azimuth_deg"], float(az)) <= 1.5, r        # the render's pixel is 1.4 degrees
        assert r["measured_error_deg"] <= M.EXTERIOR_SKY_LOOK["sun_azimuth_tol_deg"]
    wrong = res["wrong"]
    assert wrong["used"] is False and wrong["sky"] == "physical" and wrong["error"] > 5.0
    assert "degrees from the lamp's azimuth" in wrong["reason"] and wrong["camera_colour_from"] == M.SKY_CAMERA_TEXTURE


# --------------------------------------------------------------------------
# 2. the sun on the seen facades
# --------------------------------------------------------------------------

from wenart.blender import build as B          # noqa: E402
from wenart.blender import exterior as E       # noqa: E402
from wenart.blender import geom2d              # noqa: E402
from wenart.blender import site as S           # noqa: E402
from wenart.blender import sunny as SU         # noqa: E402


def test_the_sunny_block_and_the_builtin_copy_are_one():
    assert DEFAULTS["sunny"] == SU.BUILTIN
    assert SU.ELEVATION_DEG == (30.0, 50.0) and SU.MODELLING_DEG == (30.0, 60.0)


def test_a_facade_state_follows_the_angle_between_the_sun_and_its_normal():
    assert SU.facade_offset_deg(45.0, 0.0) == 45.0 and SU.facade_offset_deg(350.0, 10.0) == 20.0
    states = [(SU.facade_state(o)) for o in (0, 29.9, 30, 45, 60, 60.1, 89.9, 90, 135, 180)]
    assert states == ["frontal", "frontal", "modelled", "modelled", "modelled", "grazing", "grazing", "behind", "behind",
                      "behind"]


def test_the_sun_elevation_is_moved_into_the_band_only_where_the_brief_named_no_mood():
    assert SU.sun_elevation(35.0, False)["changed"] is False and SU.sun_elevation(35.0, False)["in_band"]
    moved = SU.sun_elevation(65.0, False)
    assert moved["changed"] and moved["elevation_deg"] == 50.0 and moved["from_deg"] == 65.0 and moved["inferred"]
    assert SU.sun_elevation(12.0, False)["elevation_deg"] == 30.0
    named = SU.sun_elevation(65.0, True)
    assert named["changed"] is False and named["elevation_deg"] == 65.0 and not named["in_band"] and "names the mood" in named["reason"]
    # the build's step: a default mood is moved, a named one and a sunless one are not
    style = {"lighting": {"mood": "bright noon", "sun_elevation_deg": 65, "sun_strength": 5.0, "mood_source": "family"}}
    assert B.mood_is_default(style) is True
    moved_style, rec = B.apply_sun_elevation(style)
    assert moved_style["lighting"]["sun_elevation_deg"] == 50.0 and rec["changed"] and rec["mood_named"] is False
    named_style = {"lighting": {"mood": "bright noon", "sun_elevation_deg": 65, "sun_strength": 5.0, "mood_source": "brief"}}
    same, rec = B.apply_sun_elevation(named_style)
    assert same is named_style and rec["changed"] is False and rec["mood_named"] is True
    old_style = {"lighting": {"mood": "bright noon", "sun_elevation_deg": 65, "sun_strength": 5.0}}    # stored before L5: named
    assert B.mood_is_default(old_style) is False
    night = {"lighting": {"mood": "night", "sun_elevation_deg": -10, "sun_strength": 0.0, "mood_source": "default"}}
    assert B.apply_sun_elevation(night) == (night, None)


def test_the_mood_source_is_typed_by_the_profile_not_read_from_a_warning():
    """Review pass 1, item 13: the profile writes ``lighting.mood_source`` (brief / family / default); the build reads it."""
    from wenart.style import profile as P

    named = P.profile_from_text("modern flat, bright noon light")
    family = P.profile_from_text("a mediterranean villa with terracotta floors")
    default = P.profile_from_text("a flat")
    assert named["lighting"]["mood_source"] == "brief" and B.mood_is_default(named) is False
    assert family["lighting"]["mood"] == "golden evening" and family["lighting"]["mood_source"] == "family"
    assert default["lighting"]["mood_source"] in ("default", "family") and B.mood_is_default(default) is True


def test_a_family_golden_evening_keeps_its_low_sun_and_its_sunset_sky_and_a_daylight_default_is_moved():
    """Review pass 1, item 3: the mediterranean family brings the golden evening with no light word; the sun stays at 12 degrees
    and the exterior sky is the mood's own (no 30-degree lamp under a sunset layer chosen for 12)."""
    from wenart.style import profile as P

    prof = P.profile_from_text("a mediterranean villa with terracotta floors")
    assert prof["lighting"]["mood"] == "golden evening" and prof["lighting"]["mood_source"] == "family"
    kept, rec = B.apply_sun_elevation(prof)
    assert kept["lighting"]["sun_elevation_deg"] == prof["lighting"]["sun_elevation_deg"] < 30.0 and rec["changed"] is False
    assert "sky of its own" in rec["reason"]
    sky = M.exterior_cloud_sky(kept["lighting"])
    assert sky["hdri"] == M.EXTERIOR_CLOUD_SKIES["golden evening"]
    daylight = {"lighting": {"mood": "warm daylight", "sun_elevation_deg": 12.0, "sun_strength": 5.0, "mood_source": "default"}}
    moved, rec = B.apply_sun_elevation(daylight)
    assert moved["lighting"]["sun_elevation_deg"] == 30.0 and rec["changed"]


def _facades(*pairs):
    return [{"normal_az": az, "share": sh} for az, sh in pairs]


def test_a_sun_behind_the_seen_facade_is_turned_into_the_band():
    """The brief's wrong case: a view looks north (azimuth 0) at a south-facing wall (normal 180). A sun at 300 is 120 degrees
    off that normal (behind: the facade is in shade); where the north is not drawn the sun is inferred and turns the whole way
    (60 degrees, to 240: 60 off the normal, the edge of the band), on the camera's side."""
    views = {"ext_1": {"facades": _facades((180.0, 1.0)), "view_az": 0.0}}
    behind = 300.0
    assert SU.facade_state(SU.facade_offset_deg(behind, 180.0)) == "behind"
    res = SU.turn_sun(views, behind, north_drawn=False)
    assert res["turned"] is True and res["ok_views"] == ["ext_1"] and res["max_turn_deg"] == 90.0
    assert res["azimuth_deg"] == 240.0 and SU.angle_diff_deg(res["azimuth_deg"], behind) == 60.0
    assert SU.facade_state(SU.facade_offset_deg(res["azimuth_deg"], 180.0)) == "modelled"
    assert res["views"]["ext_1"]["camera_side"] is True
    # a sun 170 off the normal needs 110 degrees: beyond the cap, it stays
    far = SU.turn_sun(views, 10.0, north_drawn=False)
    assert far["turned"] is False and "no turn of at most 90" in far["reason"]
    # a drawn north keeps the sun exactly (the rule of round L2; the cap is the named threshold, 0): neither a behind nor a
    # grazing sun is turned, and the reason names the drawn north
    assert SU.TURN_MAX_DEG_NORTH_DRAWN == 0.0
    for az in (behind, 100.0):
        drawn = SU.turn_sun(views, az, north_drawn=True)
        assert drawn["turned"] is False and drawn["azimuth_deg"] == az and drawn["max_turn_deg"] == 0.0
        assert "north is drawn" in drawn["reason"] and "keeps its weight" in drawn["reason"]
    # a cap above 0 (the user's decision, a named threshold) turns a grazing sun within it, and the reason names north and cap
    grazing = SU.turn_sun(views, 100.0, north_drawn=True, max_turn=30.0)      # 80 off the normal: a 20 degree turn is enough
    assert grazing["turned"] is True and SU.angle_diff_deg(grazing["azimuth_deg"], 100.0) <= 30.0
    assert "north drawn" in grazing["reason"] and "at most 30" in grazing["reason"] and grazing["max_turn_deg"] == 30.0
    stuck = SU.turn_sun(views, behind, north_drawn=True, max_turn=30.0)
    assert stuck["turned"] is False and "north drawn" in stuck["reason"] and "no turn of at most 30" in stuck["reason"]
    # an agent's azimuth is never turned (logged only)
    locked = SU.turn_sun(views, behind, north_drawn=False, locked_by="the agent's sun azimuth")
    assert locked["turned"] is False and locked["azimuth_deg"] == behind and "keeps its weight" in locked["reason"]
    assert all(r["inferred"] is True for r in locked["views"].values())


def test_a_candidate_the_sunlit_guard_refuses_does_not_stop_the_search():
    views = {"ext_1": {"facades": _facades((180.0, 1.0)), "view_az": 0.0}}
    asked = []

    def guard(az):
        asked.append(az)
        return "ext_9 would no longer be sunlit" if az == 240.0 else None
    res = SU.turn_sun(views, 300.0, False, accept=guard)
    assert asked[0] == 240.0 and res["turned"] is True and res["azimuth_deg"] != 240.0 and res["azimuth_deg"] == asked[-1]
    assert res["refused"] == [{"azimuth_deg": 240.0, "why": "ext_9 would no longer be sunlit"}]
    assert SU.angle_diff_deg(res["azimuth_deg"], 180.0) <= 60.0 and "refused" in res["reason"]
    none = SU.turn_sun(views, 300.0, False, accept=lambda az: "no")
    assert none["turned"] is False and none["refused"] and "refused" in none["reason"]


def test_a_turn_never_puts_a_view_into_the_sun_or_the_sun_behind_the_camera_side():
    # the wall faces 180; the view looks along 130 (an oblique view): the candidate sun az 130+-45 would be into the sun
    views = {"ext_1": {"facades": _facades((180.0, 1.0)), "view_az": 130.0}}
    res = SU.turn_sun(views, 100.0, False)
    for az in (res["azimuth_deg"],):
        assert SU.angle_diff_deg(az, 130.0) > 45.0 or res["turned"] is False
    rec = SU.modelling_record(views["ext_1"]["facades"], 130.0, 140.0)
    assert rec["camera_side"] is False and rec["ok"] is False      # a sun 10 degrees off the view looks into it
    far = SU.modelling_record(views["ext_1"]["facades"], 0.0, 130.0)
    assert far["camera_side"] is True and far["modelled_share"] == 1.0 and far["ok"] is True


def test_the_facade_groups_share_the_wall_rays_and_ignore_nothing_else():
    rays = [(0.0, -1.0)] * 6 + [(1.0, 0.0)] * 3 + [(0.0, 0.0)]            # south x6, east x3, a vertical hit
    g = SU.facade_groups(rays)
    assert [x["normal_az"] for x in g] == [180.0, 90.0] and g[0]["share"] == 0.6 and g[1]["share"] == 0.3
    assert SU.facade_groups([]) == []


def _box(length=20.0, depth=12.0, ceiling=2.8, levels=3):
    pts = [(0, 0), (length, 0), (length, depth), (0, depth)]
    lvs = [{"id": f"L{k}", "elevation": round(k * (ceiling + 0.3), 3), "ceiling_height": ceiling} for k in range(levels)]
    walls = [{"id": f"w{k}_{i}", "level_id": lv["id"], "start": list(pts[i]), "end": list(pts[(i + 1) % 4]),
              "thickness": 0.25, "exterior": True} for k, lv in enumerate(lvs) for i in range(4)]
    site = {"ground": {"levels": [{"side": "all", "z": {"value": 0.0, "method": "vector"}}]}, "decor": [],
            "boundary_walls": []}
    return {"levels": lvs, "walls": walls, "openings": [], "rooms": [], "slabs": [], "site": site, "facade": {}}


@pytest.fixture(scope="module")
def box_model():
    b = _box()
    outline, _ = geom2d.wall_outline([w for w in b["walls"] if w["level_id"] == b["levels"][0]["id"]])
    plan = S.site_plan(b, b["levels"], outline, "full")
    return b, E.build_model(b, b["levels"], None, plan), plan


def test_the_facades_of_a_real_view_and_the_build_step_on_a_box(box_model):
    b, m, plan = box_model
    sun = {"azimuth_deg": 225.0, "elevation_deg": 35.0}
    plans, _dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=sun, log={})
    assert plans
    for p in plans:
        fac = SU.view_facades(m, p)
        assert fac and abs(sum(f["share"] for f in fac) - 1.0) < 0.35 and all(0 <= f["normal_az"] < 360 for f in fac)
    style = {"lighting": {"sun_azimuth_deg": 225.0, "sun_elevation_deg": 35.0, "mood": "warm daylight", "sun_strength": 3.0}}
    out_style, rec = B.apply_sun_modelling(m, plans, style, b)
    assert rec["inferred"] is True and rec["north_drawn"] is False and set(rec["views"]) == {p["name"] for p in plans}
    assert rec["sun"]["elevation_deg"] == 35.0 and rec["bands"]["modelling_deg"] == [30.0, 60.0]
    assert rec["ok_views"], "a set chosen with a sun 45 degrees off the main facade shows a facade the sun models"
    assert rec["turn"]["turned"] is False and out_style["lighting"]["sun_azimuth_deg"] == 225.0
    for r in rec["views"].values():
        assert {"modelled_share", "camera_side", "ok", "facades", "status", "inferred"} <= set(r)


def test_a_view_that_already_looks_into_the_sun_does_not_stop_a_turn_for_the_others():
    views = {"ext_1": {"facades": _facades((180.0, 1.0)), "view_az": 0.0},          # models at 120, not at 100
             "ext_2": {"facades": _facades((90.0, 1.0)), "view_az": 95.0}}           # looks 5 degrees off the sun at 100 (exempt)
    res = SU.turn_sun(views, 100.0, False)
    assert res["turned"] is True and "ext_1" in res["ok_views"]
    # a candidate that would put the exempt view's neighbour into the sun is still refused
    views2 = {"ext_1": {"facades": _facades((180.0, 1.0)), "view_az": 0.0},
              "ext_3": {"facades": _facades((0.0, 1.0)), "view_az": 200.0}}          # 100 off the sun now; 80 at 120 is fine
    assert SU.turn_sun(views2, 100.0, False)["turned"] is True
    views3 = {"ext_1": {"facades": _facades((180.0, 1.0)), "view_az": 0.0},
              "ext_3": {"facades": _facades((0.0, 1.0)), "view_az": 165.0}}          # 65 off the sun now; 45 at 120: refused
    res3 = SU.turn_sun(views3, 100.0, False)
    assert res3["turned"] is False or SU.angle_diff_deg(res3["azimuth_deg"], 165.0) > 45.0


# --------------------------------------------------------------------------
# Section 3: aerial perspective and the horizon
# --------------------------------------------------------------------------

def test_the_aerial_block_and_the_builtin_copy_are_one():
    block = dict(DEFAULTS["aerial"])
    for k in ("far_cluster", "far_gap"):
        block[k] = tuple(block[k])
    assert block == S.AERIAL


def test_the_haze_density_follows_the_named_transmittance_over_the_reach():
    d = S.haze_density(S.AERIAL["reach_transmittance"], S.HAZE["reach_m"])
    assert S.HAZE["density"] == pytest.approx(d)
    assert math.exp(-S.HAZE["density"] * S.HAZE["reach_m"]) == pytest.approx(S.AERIAL["reach_transmittance"])
    # a far tree is visibly hazed (the old 0.0003 left 70 %), but the band stays below the white-grey one of 2 Nov (0.0009)
    assert 0.0003 < S.HAZE["density"] < 0.0009


def test_the_far_ring_is_sized_from_the_camera_distance_and_breaks_the_horizon():
    near, far = S.far_ring_spec(30.0), S.far_ring_spec(120.0)
    assert far["from_m"] > near["from_m"] >= 350.0                        # a larger building: a farther line
    assert far["from_m"] <= S.AERIAL["far_max_reach_share"] * S.HAZE["reach_m"]
    for ring in (near, far):
        lo, hi = ring["height_m"]
        assert math.degrees(math.atan2(lo, ring["from_m"])) >= S.AERIAL["far_min_angle_deg"] - 0.01
        assert hi == pytest.approx(max(lo * S.AERIAL["far_height_spread"], 20.0), rel=0.01)
    assert S.far_ring_spec(5000.0)["from_m"] <= S.AERIAL["far_max_reach_share"] * S.HAZE["reach_m"]       # capped


def test_the_far_trees_never_fall_under_the_old_heights_and_never_pass_the_cap():
    """Review pass 1, item 7: the first L5 sizing gave 9.8-17.6 m trees for a small house (weaker than the old 12-20 m) and
    37-44 m ones for a large one (no context species grows that tall). Pin both ends: clear 50 and clear 200."""
    old_lo, old_hi = [r for r in S.HORIZON_CONTEXT["rings"] if r["name"] == "far"][0]["height_m"]
    cap = S.AERIAL["far_max_tree_m"]
    assert cap == 30.0
    small, large = S.far_ring_spec(50.0), S.far_ring_spec(200.0)
    assert small["height_m"][0] >= old_lo and small["height_m"][1] >= old_hi and small["pulled_in_from_m"] is None
    assert large["height_m"][1] <= cap and large["height_m"][0] <= cap
    for clear in (20.0, 50.0, 66.0, 100.0, 150.0, 200.0, 240.0, 400.0, 2000.0):
        ring = S.far_ring_spec(clear)
        lo, hi = ring["height_m"]
        assert old_lo <= lo <= hi <= cap, clear
        farthest = ring["from_m"] + (ring["rows"] - 1) * ring["row_m"] + ring["jitter_m"]
        assert math.degrees(math.atan2(lo, farthest)) >= S.AERIAL["far_min_angle_deg"] - 0.05, clear     # still breaks the horizon
    # the cap pulls the line in where the angle floor would need taller trees
    tall = S.far_ring_spec(5000.0, aerial={"far_max_tree_m": 20.0})
    assert tall["pulled_in_from_m"] and tall["from_m"] < tall["pulled_in_from_m"] and tall["height_m"][1] <= 20.0
    assert "pulled in" in tall["reason"]
    outline = [(0.0, 0.0), (20.0, 0.0), (20.0, 12.0), (0.0, 12.0)]
    near = [(-30.0, -30.0), (50.0, -30.0), (50.0, 42.0), (-30.0, 42.0)]
    terrain = {"kind": "flat", "z": {"+x": 0.0, "-x": 0.0, "+y": 0.0, "-y": 0.0}, "marks": [], "warnings": [], "assumed": []}
    ctx = S.horizon_context(outline, near, terrain, "temperate", 9.0)
    assert all(old_lo <= t["height"] <= cap for t in ctx["trees"] if t["ring"] == "far")


def test_the_ground_reaches_beyond_the_far_ring_and_the_ring_stands_on_it():
    for clear in (20.0, 60.0, 150.0, 400.0):
        ring = S.far_ring_spec(clear)
        reach = S.horizon_reach_m(clear)
        outer = ring["from_m"] + (ring["rows"] - 1) * ring["row_m"]
        assert S.HORIZON_M <= reach <= S.AERIAL["max_reach_m"]
        assert reach >= min(outer + S.AERIAL["edge_margin_m"], S.AERIAL["max_reach_m"])


def test_the_horizon_ring_exists_at_the_terrains_edge_in_a_built_context():
    outline = [(0.0, 0.0), (20.0, 0.0), (20.0, 12.0), (0.0, 12.0)]
    near = [(-30.0, -30.0), (50.0, -30.0), (50.0, 42.0), (-30.0, 42.0)]
    terrain = {"kind": "flat", "z": {"+x": 0.0, "-x": 0.0, "+y": 0.0, "-y": 0.0}, "marks": [], "warnings": [], "assumed": []}
    ctx = S.horizon_context(outline, near, terrain, "temperate", 9.0)
    far = [t for t in ctx["trees"] if t["ring"] == "far"]
    spec = ctx["far_ring"]
    assert far and ctx["far_ring"]["from_m"] >= 350.0
    cx, cy = ctx["centre"]
    reach = S.horizon_reach_m(ctx["clear_m"])
    half = [r for r in ctx["rings"] if r["name"] == "far"][0]
    lo = spec["height_m"][0]
    for t in far:
        d = max(abs(t["center"][0] - cx), abs(t["center"][1] - cy))
        assert d >= spec["from_m"] - 3.0 - spec["jitter_m"]
        assert d <= reach                                                  # on the ground, not beyond its edge
        assert t["height"] >= lo - 0.01
        angle = math.degrees(math.atan2(t["height"], d))             # along a side (the corners stand farther out)
        assert angle >= S.AERIAL["far_min_angle_deg"] - 0.05
    assert half["outer_half_m"][0] > half["half_m"][0]                      # two rows
    assert ctx["count"] == len(ctx["trees"]) <= S.HORIZON_CONTEXT["max_trees"]


# --------------------------------------------------------------------------
# Section 4: the per-view record in the render manifest
# --------------------------------------------------------------------------

def test_the_exterior_light_record_names_the_sky_the_sun_and_the_haze_all_inferred():
    """The world record in the shape the build makes it (``exterior_sky_clouds`` with the choice and no file): the class and the
    wanted HDRI stay in the record, ``shown`` is the physical sky."""
    from wenart.style import vocabulary as V

    style = {"lighting": dict(V.LIGHTING["warm daylight"], mood="warm daylight")}
    choice, _path = B.exterior_sky_file({}, "/nowhere", style)
    rec = {"name": M.EXTERIOR_WORLD, "sun_elevation_deg": 35.0, "sun_azimuth_deg": 210.0, "sun_disc": True}
    world = M.exterior_sky_clouds({}, rec, None, choice)
    sunny = {"sun": {"azimuth_deg": 120.0, "elevation_deg": 35.0}, "turn": {"turned": False, "accepted": False},
             "north_drawn": False, "elevation": {"elevation_deg": 35.0, "changed": False, "reason": "inside the band"},
             "views": {"ext_1": {"ok": True, "modelled_share": 0.6}}}
    look = B.exterior_light_record(sunny, world)
    assert look["inferred"] and look["sun"]["inferred"] and look["sun"]["elevation_deg"] == 35.0
    assert look["views"]["ext_1"]["ok"] and look["haze"]["density_per_m"] == S.HAZE["density"]
    sky = look["sky"]
    assert sky["class"] == "few_clouds" and sky["hdri"] == "kloofendal_48d_partly_cloudy_puresky"
    assert sky["shown"] == "physical" and sky["used"] is False and sky["classes"] and sky["sun_deg"] == 48
    assert "not available" in sky["reason"] and "kloofendal_48d" in sky["reason"]          # names the missing HDRI
    # a refused layer keeps its class too (the overcast layer under a sunny mood)
    refused = M.exterior_sky_clouds({}, rec, "/x", {"hdri": "overcast_soil_puresky", "classes": ["clear"], "class": "overcast"})
    assert refused["clouds"]["class"] == "overcast" and refused["exterior_sky"] == "physical"


def test_render_reads_the_record_per_exterior_camera_and_not_under_the_interior_world():
    import json

    from wenart.blender import render as R

    assert "wenart_exterior_light" in R.WORLD_PROPS
    raw = json.dumps({"sky": {"hdri": "x", "class": "few_clouds"}, "sun": {"elevation_deg": 35.0},
                      "views": {"ext_1": {"ok": True}, "ext_2": {"ok": False}}, "inferred": True})
    props = {"wenart_world_exterior": "WorldExt", "wenart_world_interior": "WorldInt", "wenart_exterior_light": raw}
    a = R.exterior_light_for(props, "exterior", "ext_2")
    assert a["view"] == {"ok": False} and a["sky"]["class"] == "few_clouds" and "views" not in a and a["inferred"]
    assert R.exterior_light_for(props, "interior", "room_1") is None
    assert R.exterior_light_for({k: v for k, v in props.items() if k != "wenart_exterior_light"}, "exterior", "ext_1") is None
    assert R.exterior_light_for(dict(props, wenart_exterior_light="{not json"), "exterior", "ext_1") is None


# --------------------------------------------------------------------------
# Review pass 1, item 2: an agent's sun keeps its weight; the fetch follows the build
# --------------------------------------------------------------------------

def test_an_agents_sun_elevation_and_azimuth_are_both_kept():
    from wenart.blender import overrides as O
    from wenart.style import vocabulary as V

    profile = {"lighting": dict(V.LIGHTING["warm daylight"], mood="warm daylight", mood_source="default")}
    building = {"agent_overrides": {"exterior": {"sun": {"elevation_deg": 20.0, "azimuth_deg": 100.0}}}}
    style, applied = O.apply_sun(profile, building)
    assert style["lighting"]["sun_source"] == "agent" and set(applied) == {"elevation_deg", "azimuth_deg"}
    kept, rec = B.apply_sun_elevation(style, applied)
    assert kept["lighting"]["sun_elevation_deg"] == 20.0 and rec["changed"] is False and "agent" in rec["reason"]
    moved, rec = B.apply_sun_elevation(style, None)                 # without the agent the default mood is moved into the band
    assert moved["lighting"]["sun_elevation_deg"] == 30.0 and rec["changed"]
    only_az = {"azimuth_deg": {"value": 100.0, "was": 210}}
    moved, rec = B.apply_sun_elevation(style, only_az)              # an agent azimuth alone does not hold the elevation
    assert rec["changed"]


def test_the_fetch_holds_the_sky_the_build_picks_for_an_agent_elevation():
    from wenart.assets import fetch
    from wenart.style import vocabulary as V

    light = dict(V.LIGHTING["warm daylight"], mood="warm daylight", mood_source="default", sun_elevation_deg=20.0)
    build_pick = M.exterior_cloud_sky(light)["hdri"]              # the agent's 20 degrees kept: what the build picks
    assert build_pick == "qwantani_puresky"
    ids = [r[1] for r in fetch.hdri_plan({"lighting": dict(V.LIGHTING["warm daylight"], mood="warm daylight")})]
    assert build_pick in ids
    for mood in ("warm daylight", "cool daylight", "bright noon"):
        base = dict(V.LIGHTING[mood], mood=mood)
        ids = {r[1] for r in fetch.hdri_plan({"lighting": base})}
        for k in range(0, 181):                       # the lamp's elevation on a 0.5 degree grid, 0-90: the pick is always fetched
            e = k * 0.5
            pick = M.exterior_cloud_sky(dict(base, sun_elevation_deg=e))["hdri"]
            assert pick is None or pick in ids, (mood, e, pick)
    # the case of review pass 2: bright noon at 40.5-41.9 degrees picks qwantani_afternoon (41)
    noon = dict(V.LIGHTING["bright noon"], mood="bright noon", sun_elevation_deg=41.2)
    assert M.exterior_cloud_sky(noon)["hdri"] == "qwantani_afternoon_puresky"
    assert "qwantani_afternoon_puresky" in {r[1] for r in fetch.hdri_plan({"lighting": dict(noon, sun_elevation_deg=35.0)})}
    # no overcast, broken or sunset sky is ever fetched for a daylight mood, and the list stays small
    allowed = {h for h, e in M.PURESKY_HDRIS.items() if e["class"] in ("clear", "few_clouds")}
    assert set(M.exterior_sky_candidates(noon)) <= allowed and len(M.exterior_sky_candidates(noon)) <= 9
    # the build fingerprint names the same list: a lamp moved by the elevation step or an agent is fingerprinted with the sky it shows
    ref = set(B.referenced_asset_ids({}, {"lighting": noon}))
    assert set(M.exterior_sky_candidates(noon)) <= ref and "qwantani_afternoon_puresky" in ref


def test_an_agents_sun_azimuth_is_never_turned_by_the_modelling_step(box_model):
    b, m, plan = box_model
    sun = {"azimuth_deg": 225.0, "elevation_deg": 35.0}
    plans, _d = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=sun, log={})
    style = {"lighting": {"sun_azimuth_deg": 180.0, "sun_elevation_deg": 35.0, "mood": "warm daylight", "sun_strength": 3.0}}
    free_style, free = B.apply_sun_modelling(m, plans, style, b)
    assert free["turn"]["accepted"] is True                                  # a free sun of 180 degrees is turned (the box, measured)
    kept_style, kept = B.apply_sun_modelling(m, plans, style, b, {"azimuth_deg": {"value": 180.0, "was": 210.0}})
    assert kept["turn"]["accepted"] is False and kept["agent_sun"] is True
    assert kept_style["lighting"]["sun_azimuth_deg"] == 180.0 and "agent" in kept["turn"]["reason"]


def test_a_drawn_north_keeps_the_sun_in_the_build_step_and_says_so(box_model):
    """Review pass 2, item 1: with a drawn north the sun that models no view is not turned (round L2: the drawn sun keeps its weight);
    the same sun with no north drawn is turned. The reason names the drawn north."""
    import copy

    b, m, plan = box_model
    drawn_b = dict(copy.deepcopy(b), site=dict(b.get("site") or {}, north_deg={"value": 0.0, "method": "vector"}))
    assert not S.north_deg(drawn_b)[1].startswith("assumed") and S.north_deg(b)[1].startswith("assumed")
    for az in (180.0, 250.0):
        style = {"lighting": {"sun_azimuth_deg": az, "sun_elevation_deg": 35.0, "mood": "warm daylight", "sun_strength": 3.0}}
        plans, _d = E.plan_exterior(m, drawn_b, drawn_b["levels"], plan["plot"], variant="base",
                                    sun={"azimuth_deg": az, "elevation_deg": 35.0}, log={})
        kept_style, kept = B.apply_sun_modelling(m, plans, style, drawn_b)
        assert kept["north_drawn"] is True and kept["turn"]["accepted"] is False and kept["turn"]["max_turn_deg"] == 0.0
        assert kept_style["lighting"]["sun_azimuth_deg"] == az and "north is drawn" in kept["turn"]["reason"]
    style = {"lighting": {"sun_azimuth_deg": 180.0, "sun_elevation_deg": 35.0, "mood": "warm daylight", "sun_strength": 3.0}}
    plans, _d = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun={"azimuth_deg": 180.0, "elevation_deg": 35.0}, log={})
    _s, free = B.apply_sun_modelling(m, plans, style, b)
    assert free["north_drawn"] is False and free["turn"]["accepted"] is True


def test_the_exterior_sun_log_follows_an_accepted_turn_and_holds_its_contract(box_model):
    """Review pass 1, item 4: ``whole_building.exterior_sun`` (the L2 log the inspector prints) names the sun the views were
    chosen with; after the turn it names the new one, with the kept views' offsets and shares under it."""
    from wenart.schema import contracts as K

    b, m, plan = box_model
    log: dict = {}
    plans, _d = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base",
                                sun={"azimuth_deg": 180.0, "elevation_deg": 35.0}, log=log)
    assert log and K.check_exterior_sun(log) == []
    style = {"lighting": {"sun_azimuth_deg": 180.0, "sun_elevation_deg": 35.0, "mood": "warm daylight", "sun_strength": 3.0}}
    _style, rec = B.apply_sun_modelling(m, plans, style, b)
    assert rec["turn"]["accepted"] is True
    old = log["sun"]["azimuth_deg"]
    B.update_exterior_sun_log(log, rec, plans)
    assert log["sun"]["azimuth_deg"] == rec["sun"]["azimuth_deg"] != old and log["sun_before_turn"] == old
    assert log["sun"]["direction"] == [round(float(c), 4) for c in E.sun_vector(log["sun"])]
    assert set(log["views_after_turn"]) <= set(log["kept"]) and log["views_after_turn"]
    for name, v in log["views_after_turn"].items():
        p = next(q for q in plans if q["name"] == name)
        assert v["offset_deg"] == p["sun"]["offset_deg"] and v["sunlit_share"] == p["sun"]["sunlit_share"]
    assert any("looks round L5: the sun turned" in n for n in log["notes"]) and K.check_exterior_sun(log) == []
    broken = dict(log, views_after_turn={"ext_1": {"offset_deg": "x"}})
    assert K.check_exterior_sun(broken)
    # no accepted turn: the log stays as it is
    before = dict(log)
    assert B.update_exterior_sun_log(log, {"turn": {"accepted": False}}, plans) == before


# --------------------------------------------------------------------------
# Review pass 1, item 5: the HDRI measurement is in the repository
# --------------------------------------------------------------------------

def _synthetic_sky(h=90, w=180, patch=None, grey=False):
    """Row 0 straight down; a blue sky (B/R 5), the sun a bright pixel at 40 degrees up, azimuth 90; ``patch`` = (el0, el1, az0,
    az1) in degrees: a grey-white cloud."""
    import numpy as np

    img = np.empty((h, w, 3))
    img[:] = (0.2, 0.4, 1.0)
    if grey:
        img[:] = (0.8, 0.8, 0.8)
    el = ((np.arange(h) + 0.5) / h - 0.5) * 180.0
    az = ((np.arange(w) + 0.5) / w) * 360.0
    if patch:
        rows = (el >= patch[0]) & (el < patch[1])
        cols = (az >= patch[2]) & (az < patch[3])
        img[np.ix_(rows, cols)] = (0.8, 0.8, 0.8)
    j = int(np.argmin(abs(el - 40.0)))
    i = int(np.argmin(abs(az - 90.0)))
    img[j, i] = (500.0, 450.0, 400.0)
    return img


def test_the_pure_sky_measurement_finds_the_sun_and_the_cloud_share_of_a_synthetic_sky():
    clear = M.puresky_cloud_share(_synthetic_sky())
    assert clear["cloud_share"] == 0.0 and abs(clear["sun_elevation_deg"] - 40.0) <= 1.0 and abs(clear["sun_azimuth_deg"] - 90.0) <= 2.0
    # a grey patch over 30-60 degrees up, a quarter of the azimuths (far from the sun): (sin 60 - sin 30) / (sin 75 - sin 8) / 4
    patch = M.puresky_cloud_share(_synthetic_sky(patch=(30.0, 60.0, 180.0, 270.0)))
    expect = (math.sin(math.radians(60)) - math.sin(math.radians(30))) / (math.sin(math.radians(75)) - math.sin(math.radians(8))) / 4.0
    assert patch["cloud_share"] == pytest.approx(expect, abs=0.02)
    assert M.puresky_cloud_share(_synthetic_sky(grey=True))["cloud_share"] > 0.95            # an overcast dome
    # the class the share gives (the thresholds of the yaml)
    cap = M.EXTERIOR_SKY_LOOK["cloud_share_max"]
    assert clear["cloud_share"] <= cap["clear"] < patch["cloud_share"] <= cap["few_clouds"]
    # a patch at the sun does not count (the sun's own 20 degrees are left out)
    near = M.puresky_cloud_share(_synthetic_sky(patch=(30.0, 50.0, 80.0, 100.0)))
    assert near["cloud_share"] < 0.1


def test_a_measured_sample_agrees_with_its_stored_row_when_the_file_is_there():
    import importlib.util
    import os

    folder = os.environ.get("WENART_PURESKY_DIR", "")
    hdr = Path(folder) / "kloofendal_48d_partly_cloudy_puresky.hdr" if folder else None
    if hdr is None or not hdr.exists():
        pytest.skip("no pure sky sample (set WENART_PURESKY_DIR to a folder of Poly Haven 1k *_puresky.hdr files)")
    pytest.importorskip("cv2")
    spec = importlib.util.spec_from_file_location("measure_puresky", Path(__file__).resolve().parent.parent / "scripts" / "measure_puresky.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    got = M.puresky_cloud_share(mod.read_hdr(hdr))
    row = M.PURESKY_HDRIS["kloofendal_48d_partly_cloudy_puresky"]
    assert got["sun_elevation_deg"] == pytest.approx(row["sun_deg"], abs=1.0) and got["cloud_share"] == pytest.approx(row["cloud_share"], abs=0.02)


def test_the_backdrop_rim_stays_inside_the_clip_end_whatever_the_ground_reach():
    """Review pass 1, item 14: 1800 m of backdrop beyond a ground of 1185-1500 m put its outer rim past ``exterior.CLIP_END`` along a
    view's axis (pass 2: along the diagonals the square rim stands further out, as it did before; not claimed here)."""
    assert S.AERIAL["clip_end_m"] == E.CLIP_END
    for clear in (30.0, 66.0, 150.0, 240.0, 400.0):
        reach = S.horizon_reach_m(clear)
        half = 30.0 + reach
        rect = [(-half, -half), (half, -half), (half, half), (-half, half)]
        wide = S.backdrop_reach_m(rect, clear)
        assert S.AERIAL["backdrop_min_m"] <= wide <= S.AERIAL["backdrop_reach_m"]
        if wide > S.AERIAL["backdrop_min_m"]:
            assert half + wide + clear <= E.CLIP_END - S.AERIAL["clip_margin_m"] + 1e-6, clear       # along a view's axis
    small = [(-1030.0, -1030.0), (1030.0, -1030.0), (1030.0, 1030.0), (-1030.0, 1030.0)]
    assert S.backdrop_reach_m(small, 66.0) == S.AERIAL["backdrop_reach_m"]                         # the old 1800 m where it fits
    wide_rect = [(-1215.0, -1215.0), (1215.0, -1215.0), (1215.0, 1215.0), (-1215.0, 1215.0)]
    assert S.backdrop_reach_m(wide_rect, 200.0) < S.AERIAL["backdrop_reach_m"]


# --------------------------------------------------------------------------
# Review pass 1, item 8: the contracts of the exterior light records
# --------------------------------------------------------------------------

def test_the_exterior_light_records_have_contracts_and_a_broken_record_fails(box_model):
    from wenart.schema import contracts as K
    from wenart.style import vocabulary as V

    b, m, plan = box_model
    plans, _d = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base",
                                sun={"azimuth_deg": 180.0, "elevation_deg": 35.0}, log={})
    style = {"lighting": {"sun_azimuth_deg": 180.0, "sun_elevation_deg": 35.0, "mood": "warm daylight", "sun_strength": 3.0,
                          "mood_source": "default"}}
    style, elev = B.apply_sun_elevation(style)
    _style, rec = B.apply_sun_modelling(m, plans, style, b)
    sunny = dict(rec, elevation=elev)
    assert K.check_exterior_light(sunny) == [] and K.check_exterior_light({}) == [] and K.check_exterior_light(None) == []
    choice, _p = B.exterior_sky_file({}, "/nowhere", {"lighting": dict(V.LIGHTING["warm daylight"], mood="warm daylight")})
    world = M.exterior_sky_clouds({}, {"name": M.EXTERIOR_WORLD}, None, choice)
    look = B.exterior_light_record(sunny, world)
    assert K.check_exterior_light_record(look) == []
    # the record the render reads is JSON: the same record after a round trip still holds
    import json
    assert K.check_exterior_light_record(json.loads(json.dumps(look, default=str))) == []
    # broken records fail, each for its own reason
    assert K.check_exterior_light(dict(sunny, turn={"turned": "yes"}))
    assert K.check_exterior_light(dict(sunny, north_drawn=None))
    assert K.check_exterior_light(dict(sunny, views={"ext_1": {"ok": 1}}))
    assert K.check_exterior_light("x")
    assert K.check_exterior_light_record(dict(look, haze={"density_per_m": 0.0, "reach_m": 1200.0, "transmittance_over_reach": 0.5}))
    assert K.check_exterior_light_record(dict(look, haze=dict(look["haze"], transmittance_over_reach=1.4)))
    assert K.check_exterior_light_record(dict(look, sky=dict(look["sky"], shown=None)))
    assert K.check_exterior_light_record(dict(look, inferred=False))
    assert K.check_exterior_light_record(dict(look, sun={"azimuth_deg": 1.0}))
    with pytest.raises(K.ContractError):
        K.enforce(K.check_exterior_light_record({}), "wenart_exterior_light")
    # the record is not the scene manifest's exterior_looks (the facade claddings)
    assert "exterior_looks" not in look and "exterior_look" not in look


def test_the_elevation_tolerance_lies_in_the_window_its_two_named_ends_give():
    """Review pass 1 item 11: derived, not fitted. At least the offset of the preferred class's nearest sun to the default lamp (the
    default daylight mood is served by its first class), under the width of the sunny band (the offset at which a sun in the band
    cannot be told from its other end)."""
    from wenart.blender import sunny

    tol = M.EXTERIOR_SKY_LOOK["sun_elevation_tol_deg"]
    lamp = M.EXTERIOR_SKY_LOOK["default_elevation_deg"]
    first = M.EXTERIOR_SKY_CLASSES_BY_MOOD["warm daylight"][0]
    suns = [e["sun_deg"] for e in M.PURESKY_HDRIS.values() if e["class"] == first and e["sun_deg"] is not None]
    low = min(abs(s - lamp) for s in suns)
    high = sunny.ELEVATION_DEG[1] - sunny.ELEVATION_DEG[0]
    assert low <= tol < high, (low, tol, high)
    assert M.exterior_cloud_sky({"mood": "warm daylight", "sun_elevation_deg": lamp})["class"] == first


def test_the_class_order_and_the_default_elevation_are_named_thresholds_pinned_to_the_yaml():
    """Review pass 1 item 12: the class order of a mood, the lamp's default elevation and the camera-side offset are in the yaml and
    the builtin copy; the dead EXTERIOR_CLOUD_DEFAULT is gone."""
    from wenart.blender import sunny as SU

    assert DEFAULTS["exterior_sky"]["classes_by_mood"] == M.EXTERIOR_SKY_LOOK["classes_by_mood"]
    assert M.EXTERIOR_SKY_CLASSES_BY_MOOD["bright noon"] == ("clear", "few_clouds")
    assert DEFAULTS["exterior_sky"]["default_elevation_deg"] == M.EXTERIOR_SKY_LOOK["default_elevation_deg"] == 35.0
    assert DEFAULTS["sunny"]["camera_side_min_offset_deg"] == SU.BUILTIN["camera_side_min_offset_deg"] == SU.CAMERA_SIDE_MIN_OFFSET_DEG
    assert not hasattr(M, "EXTERIOR_CLOUD_DEFAULT")
    # no elevation given: the default one picks the sky
    assert M.exterior_cloud_sky({"mood": "warm daylight"})["sun_deg"] == M.pick_pure_sky(("few_clouds", "clear"), 35.0)["sun_deg"]


def test_the_exterior_light_contract_is_enforced_where_the_record_is_written():
    """Review pass 2, item 4: ``whole_info["exterior_light"]`` is checked at the line that writes it, on every whole build, not only
    where a world is built (the record check stays where the scene property is written)."""
    src = (ROOT / "wenart" / "blender" / "build.py").read_text(encoding="utf-8")
    write = src.index('whole_info["exterior_light"] = sunny_log')
    check = src.rindex('K.enforce(K.check_exterior_light(sunny_log), "exterior_light")', 0, write)
    assert write - check < 300 and src.count('K.check_exterior_light(sunny_log)') == 1
    assert src.count("K.check_exterior_light_record(look_rec)") == 1
