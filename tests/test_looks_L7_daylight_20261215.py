"""Looks round L7 (15 Dec 2026): the hour of day and the sky turned per exterior view (wenart/blender/daylight.py).

The user (14 Dec): "Terrible renders", a sunny day was promised in every exterior view. Round L5 gave every view one sky class and
one sun azimuth; the views that look to the sun's side or at a hazy part of the sky stayed grey. CPU tests of the general rules: the
hour is chosen per view so the sun stands behind the camera (a view that cannot have it gets the nearest hour and a note), the
sky is turned to show its blue part without a second sun, the meter separates a sunny sky from a pale or hazy one on today's live
views, the records have contracts. A pod must show the renders (docs/progress.md, "Looks round L7")."""
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from wenart.blender import daylight as DL
from wenart.blender import materials as M
from wenart.blender import sunny as SU

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
RENDERS = os.environ.get("WENART_POD_RENDERS", "")


def _facades(*pairs):
    return [{"normal_az": az, "share": sh} for az, sh in pairs]


# --------------------------------------------------------------------------
# the numbers
# --------------------------------------------------------------------------

def test_the_yaml_block_and_the_builtin_copy_are_one_and_the_names_agree_with_the_world_nodes():
    assert DEFAULTS["daylight"] == DL.BUILTIN
    assert DL.NODE_SKY_CAMERA == M.SKY_CAMERA_TEXTURE and DL.NODE_SKY_LIGHTING == M.SKY_LIGHTING_TEXTURE
    assert DL.NODE_MAPPING == M.CLOUD_NODE_PREFIX + "mapping" and DL.NODE_ENV == M.CLOUD_NODE_PREFIX + "hdri"
    assert DL.NODE_CLIP == M.CLOUD_NODE_PREFIX + "clip" and DL.NODE_GAIN == M.CLOUD_NODE_PREFIX + "gain"
    assert DL.NODE_BG_CLOUD_LIGHTING == M.CLOUD_NODE_PREFIX + "lighting"
    from wenart.blender import render as R

    assert DL.SKY_MEDIAN_SUNNY_MAX < R.SKY_PULL_MEDIAN_MAX and DL.SKY_SATURATION_SUNNY_MIN > R.SKY_PULL_SAT_MIN
    assert DL.SUN_ELEVATION_MAX_DEG == SU.ELEVATION_DEG[1] and DL.preferred_elevation() == M.EXTERIOR_SKY_LOOK["default_elevation_deg"]
    assert R.RENDER_CODE_VERSION == "m13.10"
    # review L7 F10: two numbers are read from their sources (None in the block), two decision numbers have names
    assert DL.BUILTIN["sky_band_deg"][0] is None and DL.BUILTIN["sun_elevation_preferred_deg"] is None
    assert DL.sky_band()[0] == M.EXTERIOR_CLOUDS["fade_deg"][1] == 6.0 and DL.sky_band()[1] == 45.0
    assert DL.sky_band({"sky_band_deg": [8.0, 40.0]}) == (8.0, 40.0) and DL.preferred_elevation({"sun_elevation_preferred_deg": 30.0}) == 30.0
    assert DEFAULTS["daylight"]["share_bin"] == DL.BUILTIN["share_bin"] == 0.05 and DEFAULTS["daylight"]["median_miss_weight"] == 4.0


def test_the_sun_path_is_the_textbook_one():
    noon = DL.solar_position(12.0, 50.0, 0.0)
    assert noon["azimuth_deg"] == pytest.approx(180.0) and noon["elevation_deg"] == pytest.approx(40.0)
    solstice = DL.solar_position(12.0, 50.0, 23.44)
    assert solstice["elevation_deg"] == pytest.approx(63.44, abs=0.01)
    morning, afternoon = DL.solar_position(9.0, 50.0, 0.0), DL.solar_position(15.0, 50.0, 0.0)
    assert 90.0 < morning["azimuth_deg"] < 180.0 < afternoon["azimuth_deg"] < 270.0           # east of south, then west
    assert morning["azimuth_deg"] + afternoon["azimuth_deg"] == pytest.approx(360.0, abs=0.01)
    assert morning["elevation_deg"] == pytest.approx(afternoon["elevation_deg"], abs=0.01)
    assert DL.solar_position(6.0, 50.0, 0.0)["azimuth_deg"] == pytest.approx(90.0, abs=0.01)  # an equinox sun rises in the east
    path = DL.sun_path(50.0)
    assert [p["hour"] for p in path][0] == 9.0 and path[-1]["hour"] == 17.0 and len(path) == 17
    assert DL.latitude_of("mediterranean")[0] == 40.0 and DL.latitude_of("temperate")[0] == 50.0
    assert DL.latitude_of(None)[0] == DL.LATITUDE_DEG and "default" in DL.latitude_of("tropical")[1]
    assert DL.clock_text(14.5) == "14:30"


# --------------------------------------------------------------------------
# 1. the hour
# --------------------------------------------------------------------------

def _view(az):
    """A view looking along ``az``: the facade it sees faces back at it."""
    return {"facades": _facades(((az + 180.0) % 360.0, 1.0)), "view_az": float(az)}


@pytest.mark.parametrize("view_az", [0.0, 90.0, 270.0])
def test_a_camera_facing_north_east_or_west_gets_a_sun_behind_it(view_az):
    res = DL.choose_project({"v": _view(view_az)}, 0.0, True, 50.0)
    h = res["views"]["v"]
    assert h["feasible"] is True and h["note"] is None and h["decided_by"] == "code" and h["inferred"] is True
    assert h["behind_deg"] <= DL.SUN_BEHIND_CAMERA_MAX_DEG
    assert SU.angle_diff_deg(h["azimuth_deg"], view_az + 180.0) <= DL.SUN_BEHIND_CAMERA_MAX_DEG
    assert DL.SUN_ELEVATION_MIN_DEG <= h["elevation_deg"] <= DL.SUN_ELEVATION_MAX_DEG
    assert 9.0 <= h["hour"] <= 17.0 and h["modelled_share"] > 0.0 and "behind the camera" in h["rule"]
    assert SU.modelling_record(_view(view_az)["facades"], view_az, h["azimuth_deg"])["ok"] is True


def test_a_camera_facing_south_cannot_have_the_sun_behind_it_and_gets_the_nearest_hour_with_a_note():
    res = DL.choose_project({"v": _view(180.0)}, 0.0, True, 50.0)
    h = res["views"]["v"]
    assert h["feasible"] is False and h["note"] and "nearest hour" in h["note"] and h["clock"] in h["note"]
    assert h["behind_deg"] > DL.SUN_BEHIND_CAMERA_MAX_DEG
    every = DL.hour_candidates(180.0, _view(180.0)["facades"], DL.sun_path(50.0), 0.0)
    assert h["behind_deg"] == min(r["behind_deg"] for r in every if r["elevation_ok"])      # no other hour is nearer
    assert not any(r["feasible"] for r in every) and res["feasible_views"] == []
    # the sun is never a low one when a higher one is as near: 17:00 stands 9.6 degrees up and is not taken
    assert h["elevation_deg"] >= DL.SUN_ELEVATION_MIN_DEG


def test_a_drawn_north_turns_the_path_and_an_undrawn_one_is_searched_once_for_the_project():
    # the building's +Y axis points to compass 90: a view along building +Y looks east; its sun is behind it, in the west
    res = DL.choose_project({"v": _view(0.0)}, 90.0, True, 50.0)
    h = res["views"]["v"]
    assert res["north_turn_deg"] == 0.0 and h["feasible"] and SU.angle_diff_deg(h["compass_azimuth_deg"], 270.0) <= 60.0
    assert SU.angle_diff_deg(h["azimuth_deg"], 180.0) <= 60.0                      # in the building frame: behind the camera
    # no north drawn: the south-facing view has no hour, so the path is turned; the project has ONE turn for every view
    views = {"a": _view(180.0), "b": _view(0.0)}
    drawn = DL.choose_project(views, 0.0, True, 50.0)
    assert drawn["feasible_views"] == ["b"] and drawn["north_turn_deg"] == 0.0
    free = DL.choose_project(views, 0.0, False, 50.0)
    assert set(free["feasible_views"]) == {"a", "b"} and free["north_turn_deg"] != 0.0
    assert abs(free["north_turn_deg"]) <= DL.NORTH_TURN_MAX_DEG
    # the least turn: with a smaller cap the two views no longer both get an hour
    capped = DL.choose_project(views, 0.0, False, 50.0, cfg={"north_turn_max_deg": abs(free["north_turn_deg"]) - 15.0})
    assert len(capped["feasible_views"]) < 2 or abs(capped["north_turn_deg"]) < abs(free["north_turn_deg"])
    assert free["views"]["a"]["decided_by"] == "code" and free["frame_offset_deg"] == pytest.approx(free["north_turn_deg"] % 360.0)


def test_the_sunlit_check_of_the_model_can_refuse_an_hour_and_the_next_is_taken():
    view = _view(0.0)
    seen = []

    def accept(name, cand):
        seen.append(cand["clock"])
        return "shaded by a neighbour" if len(seen) == 1 else None

    res = DL.choose_project({"v": view}, 0.0, True, 50.0, accept=accept)
    h = res["views"]["v"]
    assert len(seen) == 2 and h["clock"] == seen[1] and h["refused"] == [{"hour": 10.0, "why": "shaded by a neighbour"}]


def test_when_every_tried_hour_is_refused_the_sun_of_round_l5_or_the_next_hour_not_refused_is_kept_with_a_note():
    """Review L7 R2: the first refused hour was used as a clean, feasible choice with no note."""
    view = _view(0.0)
    l5 = {"azimuth_deg": 160.0, "elevation_deg": 35.0}
    res = DL.choose_project({"v": view}, 0.0, True, 50.0, accept=lambda n, c: "shaded (sunlit share 0.1)", held=l5)
    h = res["views"]["v"]
    assert h["fallback"] == "refused" and h["hour"] is None and h["clock"] == "L5 sun" and h["azimuth_deg"] == 160.0
    assert len(h["refused"]) == DL.VERIFY_TRIES and "refused" in h["note"] and "round L5's sun is kept" in h["note"]
    assert h["decided_by"] == "code" and h["inferred"] is True and h["note"] and "L5" in h["rule"]
    assert h["feasible"] is True and h["behind_deg"] == pytest.approx(SU.angle_diff_deg(160.0, 180.0))
    # no L5 sun to keep: the next hour down the list that is not refused is taken
    seen = []

    def accept(name, cand):
        seen.append(cand["clock"])
        return "shaded" if len(seen) <= DL.VERIFY_TRIES else None

    h = DL.choose_project({"v": view}, 0.0, True, 50.0, accept=accept)["views"]["v"]
    assert h["fallback"] == "next_hour" and h["clock"] == seen[DL.VERIFY_TRIES] and len(h["refused"]) == DL.VERIFY_TRIES
    assert "next hour it does not refuse" in h["note"] and h["hour"] is not None
    # every hour refused and no L5 sun: the first is kept, said so
    h = DL.choose_project({"v": view}, 0.0, True, 50.0, accept=lambda n, c: "shaded")["views"]["v"]
    assert h["fallback"] == "refused" and "unchecked" in h["note"] and len(h["refused"]) == len(DL.sun_path(50.0))
    # an hour that stands is not a fallback and has no note
    h = DL.choose_project({"v": view}, 0.0, True, 50.0, accept=lambda n, c: None)["views"]["v"]
    assert h["fallback"] is None and h["note"] is None


def test_of_equal_hours_the_sun_nearest_the_preferred_elevation_wins_not_the_noon_sun():
    # at latitude 40 the equinox noon sun stands 50 degrees up; 35 is the pipeline's sun: the hour with the lower sun is taken
    res = DL.choose_project({"v": _view(0.0)}, 0.0, True, 40.0)
    h = res["views"]["v"]
    every = [r for r in DL.hour_candidates(0.0, _view(0.0)["facades"], DL.sun_path(40.0), 0.0) if r["feasible"] and r["modelled_share"] >= h["modelled_share"] - 0.05]
    assert abs(h["elevation_deg"] - 35.0) == min(abs(r["elevation_deg"] - 35.0) for r in every)
    assert h["hour"] != 12.0


def test_the_hour_range_the_step_and_the_elevation_floor_are_obeyed():
    path = DL.sun_path(50.0, {"hour_range": [10.0, 14.0], "hour_step": 1.0})
    assert [p["hour"] for p in path] == [10.0, 11.0, 12.0, 13.0, 14.0]
    high = DL.hour_candidates(0.0, _view(0.0)["facades"], DL.sun_path(50.0), 0.0, {"sun_elevation_min_deg": 35.0})
    assert all(r["elevation_deg"] >= 35.0 for r in high if r["feasible"])
    assert DL.choose_project({}, 0.0, True, 50.0)["views"] == {}


# --------------------------------------------------------------------------
# 2. the sky turned
# --------------------------------------------------------------------------

def _sky(w=128, h=64, blue_cols=(0, 32), haze_deg=6.0):
    """A synthetic equirectangular sky (row 0 straight down): grey-white everywhere, blue over ``blue_cols`` above ``haze_deg``,
    a white band at the horizon below it, one bright sun pixel at column 100 (45 degrees up)."""
    import numpy as np

    a = np.full((h, w, 3), 0.8, np.float64)
    elev = ((np.arange(h) + 0.5) / h - 0.5) * 180.0
    up = elev > haze_deg
    a[np.ix_(up, np.arange(blue_cols[0], blue_cols[1]))] = (0.2, 0.4, 0.9)
    a[(elev > 0.0) & (elev <= haze_deg)] = (0.9, 0.9, 0.9)               # the hazy white band at the horizon
    a[(elev <= 0.0)] = (0.3, 0.3, 0.3)
    j = int(np.argmin(np.abs(elev - 45.0)))
    a[j, 100] = 5000.0
    return a


def test_the_band_measure_sees_blue_above_the_haze_not_the_white_horizon_band():
    sky = _sky()
    above = DL.sky_profile(sky, [8.0, 45.0])
    low = DL.sky_profile(sky, [1.0, 5.0])
    assert above[:32].mean() > 0.7 and above[40:90].mean() < 0.01              # blue only where it is, none in the grey part
    assert low.max() < 0.01                                                    # the horizon band is white: no blue at all
    assert DL.blue_amount([[0.2, 0.4, 0.9]])[0] == pytest.approx((0.9 - 0.2) / 0.9)
    assert DL.blue_amount([[0.9, 0.9, 0.9]])[0] == 0.0 and DL.blue_amount([[0.9, 0.5, 0.2]])[0] == 0.0
    small = DL.downsample(sky, (32, 16))
    assert small.shape == (16, 32, 3) and DL.downsample(sky, (256, 128)).shape == (64, 128, 3)


def test_the_rotation_puts_the_blue_part_behind_the_view_without_a_second_sun():
    sky = _sky()
    stats = M.puresky_stats(sky)
    assert stats["sun_px"][0] == 100
    prof = DL.sky_profile(sky, [8.0, 45.0])
    # the sun (lamp) stands at 200 and the view looks along 20 (the sun behind it), a wide-angle field of 90 degrees
    win = {"view_az": 20.0, "fov_h_deg": 90.0, "band_deg": [8.0, 45.0]}
    res = DL.choose_rotation(prof, stats["sun_u"], 200.0, win)
    assert res["consistent"] is False and res["score"] > res["consistent_score"] + DL.ROTATION_GAIN_MIN
    # the chosen turn shows the blue columns in the field: the compass azimuth of the blue block's middle is near the view's
    az = DL.column_azimuth_deg(128, res["rotation_deg"])
    blue_mid = float(az[16])
    assert SU.angle_diff_deg(blue_mid, 20.0) <= 45.0
    assert DL.window_score(prof, 20.0, 90.0, res["rotation_deg"]) == pytest.approx(res["score"], abs=1e-3)
    # one sun: the HDRI's own sun is outside the field (and its margin), or at the lamp's azimuth
    off = SU.angle_diff_deg(res["hdri_sun_azimuth_deg"], win["view_az"])
    assert off > win["fov_h_deg"] / 2.0 + DL.HDRI_SUN_CLEAR_DEG - 1e-6 or \
        SU.angle_diff_deg(res["hdri_sun_azimuth_deg"], 200.0) <= M.EXTERIOR_SKY_LOOK["sun_azimuth_tol_deg"]
    # the same sky when the view looks into the sun's side and the blue block is there: the sun-consistent turn already shows it
    cons = DL.choose_rotation(prof, stats["sun_u"], 200.0, dict(win, view_az=200.0 + 180.0))
    assert SU.angle_diff_deg(M.hdri_sun_world_azimuth_deg(stats["sun_u"], cons["rotation_deg"]), 200.0) <= 15.0 or cons["consistent"] is False
    # a turn that gains nothing is not made: a uniformly grey sky stays at the consistent rotation
    import numpy as np

    flat = np.full((64, 128, 3), 0.7)
    flat[20, 100] = 5000.0
    st = M.puresky_stats(flat)
    r = DL.choose_rotation(DL.sky_profile(flat, [8.0, 45.0]), st["sun_u"], 130.0, win)
    assert r["consistent"] is True and r["rotation_deg"] == r["consistent_rotation_deg"]


def test_a_rotation_that_puts_the_hdri_sun_into_the_field_away_from_the_lamp_is_never_chosen():
    sky = _sky(blue_cols=(88, 112))                       # the blue block is the sun's own part of the sky
    stats = M.puresky_stats(sky)
    prof = DL.sky_profile(sky, [8.0, 45.0])
    for view_az in (0.0, 60.0, 130.0, 250.0):
        win = {"view_az": view_az, "fov_h_deg": 90.0, "band_deg": [8.0, 45.0]}
        res = DL.choose_rotation(prof, stats["sun_u"], 200.0, win)
        in_view = SU.angle_diff_deg(res["hdri_sun_azimuth_deg"], view_az) <= 45.0 + DL.HDRI_SUN_CLEAR_DEG
        at_lamp = SU.angle_diff_deg(res["hdri_sun_azimuth_deg"], 200.0) <= M.EXTERIOR_SKY_LOOK["sun_azimuth_tol_deg"]
        assert (not in_view) or at_lamp, (view_az, res)


def test_the_view_window_follows_the_lens_and_the_pitch():
    plan = {"position": [0.0, 0.0, 1.25], "target": [0.0, 30.0, 6.0], "lens_mm": 18.0}
    win = DL.view_sky_window(plan)
    assert win["view_az"] == pytest.approx(0.0) and win["fov_h_deg"] == pytest.approx(90.0, abs=0.01)
    assert win["fov_v_deg"] == pytest.approx(2 * math.degrees(math.atan(36.0 * 9 / 16 / 36.0)), abs=0.01)
    assert win["band_deg"][0] == DL.sky_band()[0] and win["band_deg"][0] < win["band_deg"][1] <= DL.sky_band()[1]
    down = DL.view_sky_window({"position": [0.0, 0.0, 30.0], "target": [0.0, 30.0, 0.0], "lens_mm": 24.0})
    assert down["band_deg"][1] == pytest.approx(down["band_deg"][0] + 1.0) and down["pitch_deg"] < 0.0


@pytest.mark.parametrize("lens,shift,old_top,top", [(26.0, 0.2083, 28.0, 34.1), (35.0, 0.2079, 22.8, 26.7), (32.0, 0.1457, 22.2, 25.7)])
def test_the_view_window_top_follows_the_lens_shift_in_units_of_the_sensor_width(lens, shift, old_top, top):
    """Review L7 R4: the level cameras of today's views (real19 ext_6, ext_2, real13 ext_6: the axis is level, the shift lifts the
    frame). The old formula added atan(shift x aspect) to the pitch and half the field: 28.0, 22.8 and 22.2 degrees."""
    plan = {"position": [0.0, 0.0, 1.25], "target": [0.0, 30.0, 1.25], "lens_mm": lens, "shift_y": shift}
    win = DL.view_sky_window(plan)
    assert win["pitch_deg"] == pytest.approx(0.0, abs=1e-6) and win["fov_v_deg"] == pytest.approx(
        2 * math.degrees(math.atan(36.0 * 9 / 16 / (2 * lens))), abs=0.01)
    assert win["top_deg"] == pytest.approx(top, abs=0.1) and win["band_deg"][1] == pytest.approx(top, abs=0.1)
    assert top - old_top > 3.0                             # what the old formula missed
    # no shift: the top is the pitch plus half the field; a pitched axis adds its pitch
    assert DL.view_sky_window(dict(plan, shift_y=0.0))["top_deg"] == pytest.approx(win["fov_v_deg"] / 2.0, abs=0.01)
    up = DL.view_sky_window(dict(plan, target=[0.0, 30.0, 1.25 + 30.0 * math.tan(math.radians(3.0))]))
    assert up["pitch_deg"] == pytest.approx(3.0, abs=0.01) and up["top_deg"] == pytest.approx(top + 3.0, abs=0.1)


def test_the_named_numbers_and_the_two_read_sources_are_followed(monkeypatch):
    """Review L7 F10: the share bin and the median-miss weight act; the band floor and the preferred elevation follow their sources."""
    miss = DL.sunny_meter(0.72, 0.2, 0.4)                          # 0.04 over the median ceiling
    base = DL.meter_score(miss)
    heavy = DL.meter_score(DL.sunny_meter(0.72, 0.2, 0.4, cfg={"median_miss_weight": 8.0}))
    assert miss["targets"]["median_miss_weight"] == 4.0 and heavy < base and base == pytest.approx(0.2 / 0.16 - 0.04 * 4.0, abs=1e-3)
    path = DL.sun_path(50.0)
    view = _view(0.0)
    fine = DL.hour_candidates(0.0, view["facades"], path, 0.0, {"share_bin": 1e-6})
    coarse = DL.hour_candidates(0.0, view["facades"], path, 0.0, {"share_bin": 10.0})
    assert [r["hour"] for r in fine] != [r["hour"] for r in coarse]            # a coarse bin ranks by elevation alone
    first = [r for r in coarse if r["feasible"]][0]
    assert abs(first["elevation_deg"] - DL.preferred_elevation()) == min(abs(r["elevation_deg"] - DL.preferred_elevation())
                                                                         for r in coarse if r["feasible"] and r["in_l5_band"])
    monkeypatch.setitem(M.EXTERIOR_CLOUDS, "fade_deg", (0.5, 9.0))
    monkeypatch.setitem(M.EXTERIOR_SKY_LOOK, "default_elevation_deg", 41.0)
    assert DL.sky_band() == (9.0, 45.0) and DL.preferred_elevation() == 41.0
    win = DL.view_sky_window({"position": [0.0, 0.0, 1.25], "target": [0.0, 30.0, 1.25], "lens_mm": 26.0, "shift_y": 0.2})
    assert win["band_deg"][0] == 9.0


def test_the_sky_candidates_follow_the_class_order_and_the_views_sun_elevation():
    few = DL.sky_choices(["few_clouds", "clear"], 34.0, 16.0)
    assert few[0]["hdri"] == "kloofendal_48d_partly_cloudy_puresky" and few[0]["class"] == "few_clouds"
    assert [c["class"] for c in few] == sorted((c["class"] for c in few), key=["few_clouds", "clear"].index)
    low = DL.sky_choices(["few_clouds", "clear"], 27.0, 16.0)                     # the 48 degree sky is 21 off: only clear skies
    assert low and all(c["class"] == "clear" for c in low) and low[0]["sun_offset_deg"] <= 2.0
    assert DL.sky_choices(["few_clouds"], 10.0, 16.0) == []
    cands = [{"hdri": "a", "score": 0.30}, {"hdri": "b", "score": 0.6}, {"hdri": "c", "score": 0.5}, {"hdri": "d", "score": 0.4}]
    ranked = DL.rank_candidates(cands)
    assert [c["hdri"] for c in ranked] == ["b", "c", "d", "a"]               # the sky_blue_min ones in class order, then by score
    assert len(DL.rank_candidates(cands * 5)) == DL.MAX_CANDIDATES


def test_a_measured_pure_sky_has_blue_to_turn_to_when_the_file_is_there():
    import importlib.util

    folder = os.environ.get("WENART_PURESKY_DIR", "")
    hdr = Path(folder) / "kloofendal_48d_partly_cloudy_puresky.hdr" if folder else None
    if hdr is None or not hdr.exists():
        pytest.skip("no pure sky sample (set WENART_PURESKY_DIR to a folder of Poly Haven 1k *_puresky.hdr files)")
    pytest.importorskip("cv2")
    spec = importlib.util.spec_from_file_location("measure_puresky", ROOT / "scripts" / "measure_puresky.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pix = mod.read_hdr(hdr)
    stats = M.puresky_stats(pix)
    prof = DL.sky_profile(DL.downsample(pix), [6.0, 45.0])
    horizon = DL.sky_profile(DL.downsample(pix), [0.5, 5.0])
    assert prof.mean() > 0.4 and prof.mean() > horizon.mean() + 0.1          # the haze band at the horizon is the least blue part
    win = {"view_az": 20.0, "fov_h_deg": 90.0, "band_deg": [6.0, 45.0]}
    res = DL.choose_rotation(prof, stats["sun_u"], 200.0, win)
    assert res["score"] >= res["consistent_score"] and res["score"] >= DL.SKY_BLUE_MIN


# --------------------------------------------------------------------------
# 3. the meter
# --------------------------------------------------------------------------

def _manifest(project):
    path = Path(RENDERS) / project / "render_manifest.json"
    if not RENDERS or not path.exists():
        pytest.skip("no pod renders (set WENART_POD_RENDERS to a run's results/renders)")
    return {e["camera"]: e for e in json.loads(path.read_text(encoding="utf-8"))["renders"]}


def test_the_sunny_meter_separates_sunny_and_pale_or_hazy_skies_on_the_numbers_of_the_live_views():
    # (median, saturation, share) of the sky pulls of the live views of 15 Dec 2026 (render_manifest.json): the numbers AFTER the pull
    # (``median_after`` / ``saturation_after``), the ones ``render.sunny_meter_of`` reads. real13 ext_4 before the pull was 0.6275 /
    # 0.1084 (grey); the pull took it down 1 stop to 0.4846 / 0.1608: its saturation passes (by 0.0008), the median floor catches it
    good = {"real13 ext_3": (0.5662, 0.1739, 0.4024), "real13 ext_6": (0.6046, 0.1676, 0.6429), "real19 ext_6": (0.643, 0.1765, 0.2559)}
    bad = {"real19 ext_2": (0.7209, 0.152, 0.2683), "real13 ext_4": (0.4846, 0.1608, 0.3669)}
    dark = {"real13 ext_6 on 14 Dec": (0.3443, 0.1959, 0.6438)}                    # the stormy dark sky of before round L5
    for name, v in good.items():
        assert DL.sunny_meter(*v)["ok"] is True, name
    for name, v in {**bad, **dark}.items():
        m = DL.sunny_meter(*v)
        assert m["ok"] is False and m["applies"] is True and m["reason"], name
    ext4 = DL.sunny_meter(*bad["real13 ext_4"])
    assert "dark sky" in ext4["reason"] and "saturation" not in ext4["reason"]                # caught by the median floor only, 0.015 under
    assert "grey or hazy" in DL.sunny_meter(0.6275, 0.1084, 0.3669)["reason"]                 # the same view before the pull: the saturation floor
    assert "dark" in DL.sunny_meter(*dark["real13 ext_6 on 14 Dec"])["reason"]
    assert "median 0.7209 over 0.68" in DL.sunny_meter(*bad["real19 ext_2"])["reason"]
    aerial = DL.sunny_meter(0.6541, 0.0782, 0.1613)                              # real13 ext_5: a sliver of hazy horizon
    assert aerial["applies"] is False and aerial["ok"] is True
    score = {n: DL.meter_score(DL.sunny_meter(*v)) for n, v in {**good, **bad}.items()}
    assert score["real13 ext_3"] > score["real13 ext_4"] > score["real19 ext_2"]       # ext_4 after the pull misses the median by 0.015 only
    assert score["real19 ext_2"] > DL.meter_score(DL.sunny_meter(0.6275, 0.1084, 0.3669))    # the grey sky before the pull scores lowest


def test_the_meter_classifies_todays_live_views_from_the_render_manifests():
    from wenart.blender import render as R

    m13, m19 = _manifest("real13"), _manifest("real19")
    ok = {n: R.sunny_meter_of(e)["ok"] for n, e in {**{f"real13 {k}": v for k, v in m13.items()}, **{f"real19 {k}": v for k, v in m19.items()}}.items()}
    assert ok["real13 ext_3"] is True and ok["real13 ext_6"] is True and ok["real19 ext_6"] is True
    assert ok["real19 ext_2"] is False and ok["real13 ext_4"] is False
    assert ok["real13 ext_5"] is True and ok["real19 ext_5"] is True                  # aerials: not judged
    assert R.sunny_meter_of({})["applies"] is False and R.sunny_meter_of({})["ok"] is True


def test_the_meter_classifies_the_previews_known_good_and_known_bad():
    """The known-good real13 ext_3 and the known-bad real19 ext_2 as images: the sky box of each (fractions of the frame, left
    and top clear of the building) measured with the pipeline's own ``masked_median`` / ``masked_saturation``."""
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    from wenart.blender import render as R

    if not RENDERS:
        pytest.skip("no pod renders (set WENART_POD_RENDERS to a run's results/renders)")
    boxes = {("real13", "ext_3"): (0.72, 0.0, 1.0, 0.45), ("real19", "ext_2"): (0.0, 0.0, 0.12, 0.55)}
    got = {}
    for (proj, cam), (x0, y0, x1, y1) in boxes.items():
        f = Path(RENDERS) / proj / f"{cam}_preview.jpg"
        if not f.exists():
            pytest.skip(f"{f} is not there")
        im = cv2.imread(str(f))[:, :, ::-1]
        h, w, _ = im.shape
        crop = im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        mask = np.ones(crop.shape[:2], bool)
        got[(proj, cam)] = DL.sunny_meter(R.masked_median(crop, mask), R.masked_saturation(crop, mask), 0.3)
    assert got[("real13", "ext_3")]["ok"] is True, got
    assert got[("real19", "ext_2")]["ok"] is False, got
    assert got[("real13", "ext_3")]["saturation"] > DL.SKY_SATURATION_SUNNY_MIN > got[("real19", "ext_2")]["saturation"]


def test_a_view_that_misses_the_targets_is_tried_again_with_the_next_candidate_and_every_try_is_recorded():
    """The render loop's decision, on the pure parts: ``daylight_view_for`` reads the view's record, ``sunny_meter_of`` judges a
    manifest entry, the best try is the one the score names."""
    from wenart.blender import render as R

    day = {"sun": {"azimuth_deg": 100.0, "elevation_deg": 33.0, "hour": 10.0, "clock": "10:00"},
           "sky": {"candidates": [{"hdri": "a", "rotation_deg": 0.0}, {"hdri": "b", "rotation_deg": 30.0}]}}
    look = {"sky": {"shown": "x", "used": True, "reason": "r"}, "sun": {"inferred": True}, "views": {"ext_1": {"daylight": day}},
            "haze": {"density_per_m": 0.1, "reach_m": 10.0, "transmittance_over_reach": 0.5}, "inferred": True}
    props = {"wenart_world_exterior": "W", "wenart_exterior_light": json.dumps(look)}
    assert R.daylight_view_for(props, "exterior", "ext_1") == day
    assert R.daylight_view_for(props, "interior", "ext_1") is None and R.daylight_view_for(props, "exterior", "ext_9") is None
    assert R.daylight_view_for({"wenart_world_exterior": "W"}, "exterior", "ext_1") is None
    entry = {"sky_pull": {"median_after": 0.72, "saturation_after": 0.15, "sky_share": 0.3}}
    miss = R.sunny_meter_of(entry)
    entry2 = {"sky_pull": {"median_after": 0.6, "saturation_after": 0.2, "sky_share": 0.3}}
    assert miss["ok"] is False and R.sunny_meter_of(entry2)["ok"] is True
    assert DL.meter_score(R.sunny_meter_of(entry2)) > DL.meter_score(miss)


def test_the_project_count_names_the_views_that_have_an_hour_and_those_that_kept_l5s_sun():
    """Review pass 2 N1: a view that fell back to L5's sun has no hour; it is not counted as a view with an hour."""
    views = {"a": _view(0.0), "b": _view(90.0), "c": _view(270.0)}
    l5 = {"azimuth_deg": 160.0, "elevation_deg": 35.0}
    res = DL.choose_project(views, 0.0, True, 50.0, accept=lambda n, c: "shaded" if n != "a" else None, held=l5)
    assert res["feasible_views"] == ["a"] and res["held_views"] == ["b", "c"]
    none = DL.choose_project(views, 0.0, True, 50.0, accept=lambda n, c: "shaded", held=l5)
    assert none["feasible_views"] == [] and none["held_views"] == ["a", "b", "c"]


def test_the_build_summary_counts_only_views_with_an_hour_and_says_how_many_kept_l5s_sun(box_model, monkeypatch):
    b, m, plans, style, sunny, _ = _built(box_model)
    monkeypatch.setattr(E, "sun_view_record", lambda model, plan, sun: {"status": "shaded", "sunlit_share": 0.0, "offset_deg": 0.0})
    rec = B.apply_daylight(m, plans, style, b, None, sunny)
    assert rec["feasible_views"] == [] and sorted(rec["held_views"]) == sorted(rec["views"])
    assert "0 of %d view(s) have an hour" % len(plans) in rec["reason"] and "%d kept round L5's sun" % len(plans) in rec["reason"]


def test_the_try_folder_lives_under_stale_and_a_leftover_of_a_stopped_run_is_swept(tmp_path):
    from wenart.blender import render as R

    old = tmp_path / ".daylight_tries_ext_1"
    new = tmp_path / "stale" / ".daylight_tries_ext_2"
    other = tmp_path / "stale" / "ext_9.png"
    for d in (old, new):
        d.mkdir(parents=True)
        (d / "x.png").write_bytes(b"x")
    other.write_bytes(b"keep")
    lines = R.sweep_try_stashes(tmp_path)
    assert len(lines) == 2 and not old.exists() and not new.exists() and other.read_bytes() == b"keep"
    assert all("leftover try folder" in t for t in lines) and R.sweep_try_stashes(tmp_path) == []
    assert R.sweep_try_stashes(tmp_path / "nowhere") == []


def test_the_best_try_keeps_its_files_and_its_entry_and_no_render_is_repeated(tmp_path, monkeypatch):
    """Review L7 F7: three tries miss the targets; the best one is not the last: its files and entry are put back, no 4th render, and
    the warnings are those of the kept try only (F9)."""
    from wenart.blender import render as R

    scores = [(0.60, 0.13), (0.62, 0.155), (0.72, 0.10)]       # (median, saturation) per try: try 2 is the nearest to the targets
    calls = []

    class Scene(dict):
        pass

    class Cam(dict):
        name = "ext_1"

    class Look:
        def room_type(self, cam):
            return None

    class Stub:
        out = tmp_path
        rendered = 0
        ctx = type("C", (), {"scene": Scene(), "look": Look()})()
        entries: dict = {}
        warnings: list = []
        manifest_writes = 0

        def files(self, name):
            return {"png": tmp_path / f"{name}.png", "exr": tmp_path / f"{name}_passes.exr", "alt_preview": tmp_path / f"{name}_alt.jpg"}

        def write_manifest(self):
            self.manifest_writes += 1

        def _render_view(self, cam, key, why):
            k = len(calls)
            calls.append(why)
            for name, p in self.files(cam.name).items():
                if name != "alt_preview" or k == 2:               # only the last try writes an alternative preview
                    p.write_bytes(f"{name} of try {k + 1}".encode())
            med, sat = scores[k]
            self.entries[cam.name] = {"camera": cam.name, "sky_pull": {"median_after": med, "saturation_after": sat, "sky_share": 0.4},
                                      "exterior_light": {"sky": {}}, "try_written": k + 1}
            self.warnings.append(f"ext_1: exposure at the limit (try {k + 1})")

    day = {"sun": {"azimuth_deg": 100.0, "elevation_deg": 33.0, "hour": 10.0, "clock": "10:00"},
           "sky": {"candidates": [{"hdri": h, "rotation_deg": 0.0} for h in "abc"]}}
    monkeypatch.setattr(R, "daylight_view_for", lambda *a, **k: day)
    monkeypatch.setattr(DL, "apply_view", lambda scene, rec, k: {"measured": {"k": k}})
    monkeypatch.setattr(DL, "restore_view", lambda scene, saved: None)
    stashes = []
    real_stash = R.stash_try_files
    monkeypatch.setattr(R, "stash_try_files", lambda files, stash: (stashes.append(stash), real_stash(files, stash))[1])
    run = Stub()
    run.entries, run.warnings = {}, ["earlier warning"]
    R.RenderRun.render(run, Cam(), "key", "first")
    assert len(calls) == 3 and run.rendered == 1                          # three renders, not four
    entry = run.entries["ext_1"]
    assert entry["try_written"] == 2                                      # the best try: closest to the targets
    assert (tmp_path / "ext_1.png").read_bytes() == b"png of try 2" and (tmp_path / "ext_1_passes.exr").read_bytes() == b"exr of try 2"
    assert not (tmp_path / "ext_1_alt.jpg").exists()                      # try 3's alternative preview is not the kept try's
    da = entry["exterior_light"]["daylight_applied"]
    assert da["chosen_try"] == 2 and da["candidate"] == 1 and da["hdri"] == "b" and len(da["tries"]) == 3
    from wenart.schema import contracts as K

    assert K.check_daylight_applied(da) == [] and run.warnings == ["earlier warning", "ext_1: exposure at the limit (try 2)"]
    assert K.check_daylight_applied(dict(da, chosen_try=9)) and K.check_daylight_applied(dict(da, tries=[])) and K.check_daylight_applied("x")
    assert stashes and all(st == tmp_path / "stale" / ".daylight_tries_ext_1" for st in stashes)    # not among the renders (review N2)
    assert not any(p.name.startswith(".daylight_tries") for p in tmp_path.iterdir())     # the stash is gone
    assert not (tmp_path / "stale" / ".daylight_tries_ext_1").exists()
    # the pure parts
    t = [{"try": 1, "score": 0.5, "meter": {"ok": False}}, {"try": 2, "score": 0.5, "meter": {"ok": False}}, {"try": 3, "score": 0.9, "meter": {"ok": True}}]
    assert R.best_try(t)["try"] == 3 and R.best_try(t[:2])["try"] == 1 and R.best_try([]) is None


def test_the_views_manifest_sun_is_the_sun_it_was_rendered_under_and_the_report_names_the_hour():
    """Review L7 F11: ``exterior_light.sun`` of a timed view shows its own sun (the project's stays as ``project_sun``); the final report
    has a row and a line per exterior view with its hour, the tries and the sky as rendered."""
    from types import SimpleNamespace

    from wenart.blender import render as R
    from wenart.report import final as F
    from wenart.schema import contracts as K

    day = {"sun": {"azimuth_deg": 100.0, "elevation_deg": 33.0, "hour": 10.0, "clock": "10:00"}, "feasible": True,
           "hour": {"rule": "r", "note": None, "behind_deg": 12.0}, "decided_by": "code", "inferred": True,
           "sky": {"candidates": [{"hdri": "a", "rotation_deg": 0.0, "score": 0.5, "consistent": True}]}}
    mod = {"ok": True, "camera_side": True, "modelled_share": 0.9, "facades": []}
    look = {"sky": {"shown": "x", "used": True, "reason": "r"}, "sun": {"azimuth_deg": 135.0, "elevation_deg": 35.0, "inferred": True},
            "views": {"ext_1": dict(mod, daylight=day), "ext_2": dict(mod)},
            "haze": {"density_per_m": 0.1, "reach_m": 10.0, "transmittance_over_reach": 0.5}, "inferred": True}
    assert K.check_exterior_light_record(look) == []
    props = {"wenart_world_exterior": "W", "wenart_exterior_light": json.dumps(look)}
    one = R.exterior_light_for(props, "exterior", "ext_1")
    assert one["sun"]["azimuth_deg"] == 100.0 and one["sun"]["elevation_deg"] == 33.0 and one["sun"]["clock"] == "10:00"
    assert one["sun"]["project_sun"] == {"azimuth_deg": 135.0, "elevation_deg": 35.0} and one["sun"]["inferred"] is True
    two = R.exterior_light_for(props, "exterior", "ext_2")                       # not timed: the project's sun
    assert two["sun"]["azimuth_deg"] == 135.0 and "project_sun" not in two["sun"]
    # the report
    entry = dict(exterior_light=dict(one, daylight_applied={"hdri": "b", "chosen_try": 2, "meter": {"ok": False, "reason": "median 0.72"},
                                                           "tries": [{"try": 1}, {"try": 2}, {"try": 3}]}))
    inp = SimpleNamespace(entries={"ext_1": entry, "ext_2": {"exterior_light": two}})
    rows = F.daylight_views(inp, [{"camera": "ext_1"}, {"camera": "ext_2"}, {"camera": "bed_1"}])
    assert [r["camera"] for r in rows] == ["ext_1"] and rows[0]["clock"] == "10:00" and rows[0]["tries"] == 3 and rows[0]["chosen_try"] == 2
    text = "\n".join(F.lighting_lines({"lighting": {"views": [], "daylight": rows}}))
    assert "Sun and sky of the exterior views" in text and "10:00" in text and "3 (2)" in text and "missed: median 0.72" in text
    assert "Sun and sky" not in "\n".join(F.lighting_lines({"lighting": {"views": []}}))


# --------------------------------------------------------------------------
# 4. the build and the records
# --------------------------------------------------------------------------

from wenart.blender import build as B          # noqa: E402
from wenart.blender import exterior as E       # noqa: E402
from wenart.blender import geom2d              # noqa: E402
from wenart.blender import site as S           # noqa: E402


def _box(length=20.0, depth=12.0, ceiling=2.8, levels=3):
    pts = [(0, 0), (length, 0), (length, depth), (0, depth)]
    lvs = [{"id": f"L{k}", "elevation": round(k * (ceiling + 0.3), 3), "ceiling_height": ceiling} for k in range(levels)]
    walls = [{"id": f"w{k}_{i}", "level_id": lv["id"], "start": list(pts[i]), "end": list(pts[(i + 1) % 4]),
              "thickness": 0.25, "exterior": True} for k, lv in enumerate(lvs) for i in range(4)]
    site = {"ground": {"levels": [{"side": "all", "z": {"value": 0.0, "method": "vector"}}]}, "decor": [], "boundary_walls": []}
    return {"levels": lvs, "walls": walls, "openings": [], "rooms": [], "slabs": [], "site": site, "facade": {}}


@pytest.fixture(scope="module")
def box_model():
    b = _box()
    outline, _ = geom2d.wall_outline([w for w in b["walls"] if w["level_id"] == b["levels"][0]["id"]])
    plan = S.site_plan(b, b["levels"], outline, "full")
    return b, E.build_model(b, b["levels"], None, plan), plan


def _built(box_model, style_extra=None, sun_applied=None):
    b, m, plan = box_model
    plans, _d = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun={"azimuth_deg": 225.0, "elevation_deg": 35.0}, log={})
    style = {"lighting": {"sun_azimuth_deg": 225.0, "sun_elevation_deg": 35.0, "mood": "warm daylight", "sun_strength": 3.0,
                          "mood_source": "default", **(style_extra or {})}}
    style, elev = B.apply_sun_elevation(style)
    style, sunny = B.apply_sun_modelling(m, plans, style, b)
    return b, m, plans, style, dict(sunny, elevation=elev), sun_applied


def test_the_build_chooses_an_hour_per_view_logs_it_and_the_record_holds_its_contract(box_model):
    from wenart.schema import contracts as K

    b, m, plans, style, sunny, sun_applied = _built(box_model)
    rec = B.apply_daylight(m, plans, style, b, sun_applied, sunny)
    assert rec["applied"] is True and rec["enabled"] is True and set(rec["views"]) == {p["name"] for p in plans}
    assert rec["north_drawn"] is False and rec["latitude_deg"] == 50.0 and rec["north_turn_deg"] == rec["north_turn_deg"]
    for name, v in rec["views"].items():
        assert v["decided_by"] == "code" and v["inferred"] is True and {"azimuth_deg", "elevation_deg", "hour", "clock"} <= set(v["sun"])
        assert v["window"]["band_deg"][0] == DL.sky_band()[0] and v["sunlit"]["status"] in ("sunlit", "shaded", "into_sun")
        assert v["feasible"] or v["hour"]["note"]
    assert rec["feasible_views"], "a box with views on every side: the free north gives at least one view a sun behind it"
    log = dict(sunny, daylight=rec)
    assert K.check_exterior_light(log) == []
    look = B.exterior_light_record(log, {"clouds": {"used": False, "reason": "no pure sky"}, "exterior_sky": "physical"})
    assert K.check_exterior_light_record(look) == [] and K.check_exterior_light_record(json.loads(json.dumps(look, default=str))) == []
    assert set(look["views"][next(iter(rec["views"]))]) >= {"daylight", "ok", "facades"} and look["daylight"]["applied"] is True and "views" not in look["daylight"]
    assert any("EXTERIOR_DAYLIGHT" in line for line in B.daylight_lines(rec))
    # a broken record fails
    name = next(iter(rec["views"]))
    broken = json.loads(json.dumps(rec, default=str))
    broken["views"][name]["decided_by"] = "ai"
    assert K.check_exterior_light(dict(sunny, daylight=broken))
    broken = json.loads(json.dumps(rec, default=str))
    broken["views"][name]["feasible"] = False
    broken["views"][name]["hour"]["note"] = None
    assert any("needs a note" in t for t in K.check_exterior_light(dict(sunny, daylight=broken)))
    assert K.check_exterior_light(dict(sunny, daylight={"enabled": True}))
    assert K.check_exterior_light(dict(sunny, daylight="x"))


def test_the_sun_stays_where_the_agent_the_brief_or_the_mood_fixed_it(box_model):
    b, m, plans, style, sunny, _ = _built(box_model)
    agent = B.apply_daylight(m, plans, style, b, {"azimuth_deg": 100.0}, sunny)
    assert agent["applied"] is False and "agent" in agent["reason"] and agent["views"] == {}
    named = dict(style, lighting=dict(style["lighting"], mood="bright noon", sun_elevation_deg=65.0, mood_source="brief"))
    assert B.apply_daylight(m, plans, named, b, None, sunny)["applied"] is False
    assert "keeps its own sun" in B.apply_daylight(m, plans, named, b, None, sunny)["reason"]
    # the real projects' style: "warm daylight" at 35 degrees, mood_source brief: a sunny day, re-timed
    warm = dict(style, lighting=dict(style["lighting"], mood_source="brief"))
    assert B.apply_daylight(m, plans, warm, b, None, sunny)["applied"] is True
    assert B.apply_daylight(m, plans, dict(style, lighting=dict(warm["lighting"], mood="studio sun")), b, None, sunny)["applied"] is False
    evening = dict(style, lighting=dict(style["lighting"], mood="golden evening", mood_source="family"))
    assert "sky of its own" in B.apply_daylight(m, plans, evening, b, None, sunny)["reason"]
    night = dict(style, lighting=dict(style["lighting"], sun_elevation_deg=-5.0))
    assert B.apply_daylight(m, plans, night, b, None, sunny)["applied"] is False
    old = DL.BUILTIN["enabled"]
    try:
        DL.ENABLED = False
        assert "daylight.enabled" in B.apply_daylight(m, plans, style, b, None, sunny)["reason"]
    finally:
        DL.ENABLED = old
    from wenart.schema import contracts as K

    assert K.check_exterior_light(dict(sunny, daylight=agent)) == []


def test_a_drawn_north_keeps_round_l5s_sun_unless_the_hour_is_freed_and_the_sky_and_the_meter_still_act(box_model):
    """Review L7 R1: ``sunny.turn_max_deg_north_drawn`` 0 says a drawn north keeps the sun; the hour moved it 7-67 degrees."""
    from wenart.schema import contracts as K

    assert DEFAULTS["daylight"]["retime_north_drawn"] is False and DL.BUILTIN["retime_north_drawn"] is False
    assert SU.TURN_MAX_DEG_NORTH_DRAWN == 0
    b, m, plans, style, sunny, _ = _built(box_model)
    drawn = dict(b, site=dict(b["site"], north_deg={"value": 30.0, "method": "vector"}))
    style, sunny = B.apply_sun_modelling(m, plans, style, drawn)
    l5 = sunny["sun"]
    rec = B.apply_daylight(m, plans, style, drawn, None, sunny)
    assert rec["applied"] is True and rec["north_drawn"] is True and rec["retimed"] is False and rec["north_turn_deg"] == 0.0
    assert "keeps round L5's sun" in rec["reason"] and "retime_north_drawn" in rec["reason"]
    assert set(rec["views"]) == {p["name"] for p in plans}
    for name, v in rec["views"].items():
        assert v["sun"]["azimuth_deg"] == pytest.approx(l5["azimuth_deg"], abs=1e-3)       # the sun did not move
        assert v["sun"]["elevation_deg"] == pytest.approx(l5["elevation_deg"]) and v["sun"]["hour"] is None
        assert v["hour"]["fallback"] == "north_drawn" and v["hour"]["note"] and v["window"]["band_deg"]
    assert K.check_exterior_light(dict(sunny, daylight=rec)) == []
    assert any("keeps round L5's sun" in line for line in B.daylight_lines(rec))
    assert B.daylight_warnings(rec) == []                  # a kept sun is a decision, not a warning
    # the sky candidates still act on the kept sun
    world = {"clouds": {"used": False, "reason": "no pure sky"}, "sun_lamp_wm2": 700.0}
    B.apply_daylight_skies(rec, world, {"classes": ["clear"]}, {}, None, loader=lambda path: None)
    assert all(v["world"]["elevation_deg"] == pytest.approx(l5["elevation_deg"]) for v in rec["views"].values())
    # the key frees the hour: the sun moves per view again
    free = B.apply_daylight(m, plans, style, drawn, None, sunny, cfg={"retime_north_drawn": True})
    assert free["retimed"] is True and all(v["hour"].get("fallback") in (None, "refused", "next_hour") for v in free["views"].values())
    assert any(abs(SU.angle_diff_deg(v["sun"]["azimuth_deg"], l5["azimuth_deg"])) > 1.0 for v in free["views"].values())
    assert K.check_exterior_light(dict(sunny, daylight=free)) == []


def test_a_view_whose_hours_were_all_refused_is_a_build_warning(box_model):
    b, m, plans, style, sunny, _ = _built(box_model)
    rec = B.apply_daylight(m, plans, style, b, None, sunny)
    name = next(iter(rec["views"]))
    h = DL.held_hour(0.0, _view(0.0)["facades"], 160.0, 35.0, "the sunlit check on the model refused the hours tried: kept", "refused",
                     refused=[{"hour": 10.0, "why": "shaded"}])
    rec["views"][name] = dict(rec["views"][name], hour=h, sun=dict(rec["views"][name]["sun"], hour=None, clock="L5 sun"), feasible=h["feasible"])
    warned = B.daylight_warnings(rec)
    assert any(name in t and "refused" in t for t in warned)
    from wenart.schema import contracts as K

    assert K.check_exterior_light(dict(sunny, daylight=rec)) == []
    rec["views"][name]["hour"] = dict(h, note=None)
    assert any("needs a note" in t for t in K.check_exterior_light(dict(sunny, daylight=rec)))


def test_the_skies_of_a_view_are_measured_turned_ranked_and_carry_the_numbers_of_its_sun(box_model):
    import numpy as np

    from wenart.blender import render as R

    b, m, plans, style, sunny, _ = _built(box_model)
    rec = B.apply_daylight(m, plans, style, b, None, sunny)
    stats_sky = _sky()

    def loader(path):
        return {"stats": M.puresky_stats(stats_sky), "sample": DL.downsample(stats_sky), "file": path}

    world = M.exterior_world({"mood": "warm daylight", "sun_strength": 3.0}, sun_disc=True, sun_elevation_deg=35.0,
                             sun_azimuth_deg=225.0, sun_wm2=1000.0)
    world = dict(world, clouds={"used": True, "hdri": "kloofendal_48d_partly_cloudy_puresky"}, exterior_sky="x")
    hdris = {}
    import wenart.blender.build as BB

    orig = BB.hdri_file
    BB.hdri_file = lambda hd, assets, st: f"/volume/{st['lighting']['hdri']}.hdr"
    try:
        B.apply_daylight_skies(rec, world, {"classes": ["few_clouds", "clear"], "hdri": "x"}, hdris, "/volume", loader=loader)
    finally:
        BB.hdri_file = orig
    for name, v in rec["views"].items():
        cands = v["sky"]["candidates"]
        el = v["sun"]["elevation_deg"]
        assert cands and len(cands) <= DL.MAX_CANDIDATES and all(abs(c["sun_offset_deg"]) <= 16.0 + 1e-6 for c in cands), name
        assert cands[0]["class"] in ("few_clouds", "clear") and all(isinstance(c["rotation_deg"], float) for c in cands)
        # the world numbers are those of THIS view's sun elevation (the sky/sun pair of its elevation)
        pair = M.exterior_sky_strength(1000.0, el, world["sky_calibration"]["mood_strength"], world["sky_calibration"]["mood_factor"])
        assert v["world"]["strength"] == pair["strength"] and v["world"]["sun_intensity"] == M.sky_sun_intensity(1000.0, world_strength=pair["strength"])
        for c in cands:
            at = M.hdri_sun_world_azimuth_deg(c["sun_u"], c["rotation_deg"])
            assert at == pytest.approx(c["hdri_sun_azimuth_deg"], abs=0.01) or c["consistent"]
    from wenart.schema import contracts as K

    assert K.check_exterior_light(dict(sunny, daylight=rec)) == []
    look = B.exterior_light_record(dict(sunny, daylight=rec), world)
    assert K.check_exterior_light_record(look) == []
    # a world without the cloud layer: the sun's numbers, no candidates
    rec2 = B.apply_daylight(m, plans, style, b, None, sunny)
    B.apply_daylight_skies(rec2, dict(world, clouds={"used": False, "reason": "file missing"}), {"classes": ["clear"]}, hdris, "/volume", loader=loader)
    assert all(v["sky"]["candidates"] == [] and "physical sky" in v["sky"]["reason"] and v["world"]["strength"] > 0 for v in rec2["views"].values())
    assert K.check_exterior_light(dict(sunny, daylight=rec2)) == []


def test_the_contract_of_a_view_record_rejects_what_the_render_cannot_use():
    from wenart.schema import contracts as K

    good = {"sun": {"azimuth_deg": 100.0, "elevation_deg": 33.0, "hour": 10.0, "clock": "10:00"}, "feasible": True,
            "hour": {"rule": "r", "note": None}, "decided_by": "code", "inferred": True,
            "sky": {"candidates": [{"hdri": "h", "rotation_deg": 10.0, "score": 0.5, "consistent": False}]}}
    assert K._check_daylight_view("ext_1", good, "x") == []
    for broken in (dict(good, sun={"azimuth_deg": "east"}), dict(good, feasible=None), dict(good, inferred=False),
                   dict(good, sky={"candidates": [{"hdri": "h"}]}), dict(good, hour={"rule": ""}), "x"):
        assert K._check_daylight_view("ext_1", broken, "x"), broken


# --------------------------------------------------------------------------
# 5. the world in Blender
# --------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("blender") is None and not os.environ.get("WENART_BLENDER"),
                    reason="no Blender binary (WENART_BLENDER or PATH)")
def test_a_views_daylight_moves_the_lamp_the_sky_and_the_clouds_and_the_restore_puts_them_back(tmp_path):
    """In the Blender binary (3 s): the production exterior world with the cloud layer, a view's record applied: the lamp stands at the
    view's sun, both sky textures and the disc follow it (the render's brightest direction is the disc, at the view's azimuth and
    elevation), the Background strengths, the disc intensity and the cloud gain are those of the view's elevation, the cloud
    layer is turned to the candidate's rotation; after ``restore_view`` every value and the render are as before."""
    binary = os.environ.get("WENART_BLENDER") or shutil.which("blender")
    out = tmp_path / "view.json"
    script = ROOT / "tests" / "fixtures" / "looks_daylight_view.py"
    proc = subprocess.run([binary, "-b", "--python", str(script), "--", str(ROOT), str(out), str(tmp_path / "w")],
                          capture_output=True, text=True, timeout=600)
    assert out.exists(), proc.stdout[-2000:] + proc.stderr[-2000:]
    r = json.loads(out.read_text())
    assert r["load_pure_sky_ok"] is True            # build.load_pure_sky reads the image the way the cloud layer does
    assert M.azimuth_error_deg(r["bright_under"]["azimuth_deg"], 100.0) <= 2.0 and abs(r["bright_under"]["elevation_deg"] - 33.0) <= 2.5
    assert r["lamp_under"] == pytest.approx(r["expect_lamp"], abs=1e-3)
    n = r["nodes_under"]
    assert n["cam_rot"] == pytest.approx(r["expect_cam_rot"], abs=1e-4) == pytest.approx(n["light_rot"], abs=1e-4)
    assert n["cam_el"] == pytest.approx(r["expect_el"], abs=1e-4)
    assert n["bg_cam"] == pytest.approx(r["expect_strength"], abs=1e-3) == pytest.approx(n["bg_light"], abs=1e-3)
    assert n["intensity"] == pytest.approx(r["expect_intensity"], abs=1e-4) and n["gain"] == pytest.approx(r["expect_gain"], abs=1e-3)
    assert n["mapping"] == pytest.approx(40.0, abs=1e-3)
    assert r["measured"]["rotation_node_deg"] == pytest.approx(40.0, abs=1e-3)
    assert r["lamp_after"] == pytest.approx(r["lamp_before"], abs=1e-4) and r["nodes_after"] == r["nodes_before"]
    assert M.azimuth_error_deg(r["bright_after"]["azimuth_deg"], r["bright_before"]["azimuth_deg"]) <= 0.5
    assert n != r["nodes_before"]
    # review L7 F12: a swap to a DIFFERENT sky file: its image, clip and gain are set, and all is put back
    sw = r["nodes_swapped"]
    assert sw["image"] == "sky_two" and sw["image"] != r["nodes_before"]["image"]
    assert sw["clip"] == pytest.approx(r["expect_clip_two"], abs=1e-4) and sw["clip"] != r["nodes_before"]["clip"]
    assert sw["gain"] == pytest.approx(r["expect_gain_two"], abs=1e-4) and sw["mapping"] == pytest.approx(75.0, abs=1e-3)
    assert r["nodes_after_swap"] == r["nodes_before"] and r["lamp_after_swap"] == pytest.approx(r["lamp_before"], abs=1e-4)
    # an image that was None is put back as None
    assert r["nodes_none_before_ok"] is True and r["image_none_swapped"] == "sky_two" and r["image_none_restored"] is None
    # apply_view that raises half-way leaves the scene as it was
    assert r["raised"] == "ValueError"
    assert r["nodes_after_failure"] == r["nodes_before_failure"] and r["lamp_after_failure"] == pytest.approx(r["lamp_before_failure"], abs=1e-4)
