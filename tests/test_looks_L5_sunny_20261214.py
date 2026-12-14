"""Looks round L5 (14 Dec 2026): a sunny day in every exterior view.

The user: every exterior view reads as an overcast winter afternoon (a grey or stormy sky, flat light, a hard green horizon
under the sky). CPU tests of the general rules: the exterior sky is chosen from a CLASS (clear / few clouds) and never an
overcast layer by default, the HDRI's sun and the lamp agree, the sun models the facades the views show, the horizon is
broken and hazed, the exposure of a small sunlit facade view is not pulled to grey. A pod must show the rest (the list is
in docs/progress.md, "Looks round L5")."""
import math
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


def test_the_hdri_sun_and_the_lamp_agree_in_azimuth_within_the_named_tolerance():
    tol = M.EXTERIOR_SKY_LOOK["sun_azimuth_tol_deg"]
    stats = {"band_mean": 2.0, "sun_phi_deg": -36.035, "sun_elevation_deg": 48.0, "clip": 10.0, "band_deg": [2.0, 30.0]}
    for az in (0.0, 45.0, 210.0, 225.0, 299.5):
        plan = M.exterior_cloud_plan({"sun_elevation_deg": 35.0, "sun_azimuth_deg": az}, stats)
        assert plan["azimuth_error_deg"] <= tol and plan["azimuth_error_deg"] == pytest.approx(0.0, abs=1e-4)
        assert plan["hdri_sun_world_azimuth_deg"] == pytest.approx(az % 360.0, abs=1e-4)
    assert plan["sun_elevation_offset_deg"] == pytest.approx(13.0)
