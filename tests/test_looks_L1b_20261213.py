"""Looks round L1 commit 2 (13 Dec 2026): the exposure and the sky of the exterior views.

Pod 9cptbj0ife95m0: a sunlit off-white wall displayed at 168-173 sRGB (EXPOSURE_TARGET 0.9 is an interior target and the facade
median meters a shaded wall), the camera sky was 4.7 stops under the sunlit wall (a navy slab), and real13 ext_6's lawn bank
(nz under GROUND_NZ_MIN 0.9) was no ground, so its ground cap never applied (lawn median 0.72, saturation 0.25).
Rule: the facade exposure aims the sunlit wall (the 0.9 quantile of the facade blocks) at EXTERIOR_TARGET, the lawn is judged by its
own target and a green lawn on a bank is ground by its material, the camera sky is set 2.5 stops under the sunlit wall (camera rays
only). These tests fail on the commit before and pass after; the last renders a tiny scene in Blender.
"""
import json
import math
import subprocess
from pathlib import Path

import numpy as np
import pytest

from wenart.blender import cli
from wenart.blender import render as R

ROOT = Path(__file__).resolve().parents[1]
BLENDER = cli.find_blender()


def _scene(bank_albedo=(0.1, 0.22, 0.05), bank_nz=0.7):
    """16 x 16 px, 4 x 4 blocks: the top half a facade (8 blocks, 2 sunlit at 100, 6 shaded at 20), the bottom half a lawn bank
    of ``bank_albedo`` facing ``bank_nz`` (light 50)."""
    h = w = 16
    light = np.zeros((h, w, 3))
    albedo = np.full((h, w, 3), 0.5)
    nz = np.zeros((h, w))
    index = np.zeros((h, w))
    depth = np.ones((h, w))
    block_light = np.array([[100.0, 100.0, 20.0, 20.0], [20.0, 20.0, 20.0, 20.0]])
    light[:8] = np.kron(block_light, np.ones((4, 4)))[..., None]
    light[8:] = 50.0
    albedo[8:] = bank_albedo
    nz[8:] = bank_nz
    return light, albedo, index, depth, nz


def test_ground_is_picked_by_material_not_by_slope():
    light, albedo, index, depth, nz = _scene()
    s = R.meter_stats(light, albedo, index, depth, set(), blocks_across=4, normal_z=nz)
    assert s["metered"] == "facade" and s["ground_p50"] == pytest.approx(50.0) and s["ground_blocks_used"] == 8
    # a bank that is not green (grey stone) is no ground; a green one steeper than the bank limit is none either
    light, albedo, index, depth, nz = _scene(bank_albedo=(0.4, 0.4, 0.4))
    assert R.meter_stats(light, albedo, index, depth, set(), blocks_across=4, normal_z=nz)["ground_p50"] is None
    light, albedo, index, depth, nz = _scene(bank_nz=0.4)
    assert R.meter_stats(light, albedo, index, depth, set(), blocks_across=4, normal_z=nz)["ground_p50"] is None
    # flat ground of any material still counts, as before
    light, albedo, index, depth, nz = _scene(bank_albedo=(0.4, 0.4, 0.4), bank_nz=1.0)
    assert R.meter_stats(light, albedo, index, depth, set(), blocks_across=4, normal_z=nz)["ground_p50"] == pytest.approx(50.0)
    assert R.GROUND_BANK_NZ_MIN == 0.5 and R.GROUND_NZ_MIN == 0.9


def test_the_sunlit_wall_is_the_high_quantile_of_the_facade():
    light, albedo, index, depth, nz = _scene()
    s = R.meter_stats(light, albedo, index, depth, set(), blocks_across=4, normal_z=nz)
    assert s["incident_p50"] == pytest.approx(20.0)            # the median is a shaded wall
    assert s["incident_hi"] == pytest.approx(100.0)            # the sunlit wall
    assert "incident_hi" not in R.meter_stats(light, albedo, index, depth, set(), blocks_across=4)     # interior views: none


def test_exterior_exposure_judges_the_lawn_by_its_own_target():
    limits = (-8.0, 3.0)
    # no ground target: the old rule, unchanged
    old = R.exterior_exposure(19.0, 265.0, 0.9, limits)
    assert R.exterior_exposure(19.0, 265.0, 0.9, limits, ground_target=None)[:3] == old[:3]
    # the sunlit wall (incident 240) aimed at EXTERIOR_TARGET: -5.0 EV; the lawn (215) judged against 0.9 caps at -6.25
    ev, raw, at_limit, rec = R.exterior_exposure(240.0, 215.0, R.EXTERIOR_TARGET, limits, ground_target=0.9)
    assert rec["ev_facade"] == pytest.approx(math.log2(R.EXTERIOR_TARGET / 240.0), abs=0.09)
    assert rec["ground_cap"] is True and rec["ground_target"] == 0.9
    assert raw == pytest.approx(math.log2(0.9 / 215.0) + R.EXTERIOR_GROUND_HEADROOM_STOPS, abs=1e-3)
    assert ev == pytest.approx(-6.3333, abs=0.01) and rec["stops_capped"] > 1.0
    # with no ground in view the wall alone decides
    ev2, _raw, _lim, rec2 = R.exterior_exposure(240.0, None, R.EXTERIOR_TARGET, limits, ground_target=0.9)
    assert ev2 == pytest.approx(math.log2(R.EXTERIOR_TARGET / 240.0), abs=0.09) and rec2["ground_cap"] is False


def test_camera_sky_strength_sets_the_distance_under_the_sunlit_wall():
    plan = R.camera_sky_strength(200.0, 7.75, 1.0)
    # target = 0.91 x 200 / 2^2.5 = 32.2; strength = target / the band at strength 1
    assert plan["band_target"] == pytest.approx(0.91 * 200.0 / 2 ** 2.5, rel=1e-4)
    assert plan["strength"] == pytest.approx(plan["band_target"] / 7.75, rel=1e-4) and plan["gain"] == pytest.approx(plan["strength"])
    assert plan["clamped"] is False
    # the sky that the pod showed (4.7 stops under the wall) needs +2.2 stops
    pod = R.camera_sky_strength(198.7, 7.75, 1.0)
    assert math.log2(pod["band_target"] / 7.75) > 0.0
    assert pod["gain"] > 1.0
    # a base of 2 halves the gain; the gain stays in its range
    assert R.camera_sky_strength(200.0, 7.75, 2.0)["gain"] == pytest.approx(plan["gain"] / 2, rel=1e-4)
    big = R.camera_sky_strength(1e9, 7.75, 1.0)
    assert big["clamped"] and big["gain"] == R.EXTERIOR_SKY_GAIN_RANGE[1]
    assert R.camera_sky_strength(None, 7.75, 1.0) is None and R.camera_sky_strength(100.0, 0.0, 1.0) is None


def test_render_key_carries_the_camera_sky():
    base = dict(samples=128, resolution=[1920, 1080], denoiser="OPENIMAGEDENOISE", exposure_mode="auto",
                exposure_value=None, target=0.9, wb_mode="project", wb_fixed=None, hidden=[], plugged=[])
    k0 = R.render_key(R.key_settings(**base))
    assert R.render_key(R.key_settings(**base, camera_sky=None)) == k0
    k1, k2 = (R.render_key(R.key_settings(**base, camera_sky=v)) for v in (4.9, 5.0))
    assert len({k0, k1, k2}) == 3


def test_thresholds_of_part_two_are_in_defaults_yaml_and_the_builtin():
    import yaml

    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["looks"]
    for key, value in R.LOOKS_BUILTIN.items():
        assert data[key] == value, key
    assert 225.0 <= R.EXTERIOR_WALL_DISPLAY_SRGB <= 235.0 and R.EXTERIOR_SKY_STOPS_UNDER_WALL == 2.5
    assert R.EXTERIOR_GROUND_TARGET == R.EXPOSURE_TARGET and R.RENDER_CODE_VERSION == "m13.8"


@pytest.mark.skipif(BLENDER is None, reason="no Blender binary (WENART_BLENDER, /workspace/tools/blender, PATH)")
def test_tiny_render_sunlit_wall_sky_and_lawn(tmp_path):
    """An off-white box on a lawn under the pipeline's exterior world whose camera sky is 4.3 stops under the sunlit wall (the pod's
    navy slab). Before: the wall at luma 160, the sky near black. After: the facade exposure puts the sunlit wall at 225-235 where
    it can, the lawn cap holds the view at saturation >= 0.3 (wall about 205), the camera sky is about 2.2-2.5 stops under the
    wall (measured on a strip of the image) and the lighting did not change (the wall's and the lawn's linear light)."""
    out = tmp_path / "out.json"
    script = ROOT / "tests" / "fixtures" / "looks_tiny_exterior.py"
    proc = subprocess.run([BLENDER, "-b", "--python", str(script), "--", str(ROOT), str(out), str(tmp_path / "w")],
                          capture_output=True, text=True, timeout=900)
    assert out.exists(), proc.stdout[-2000:] + proc.stderr[-2000:]
    res = json.loads(out.read_text())
    v = res["views"]
    sky = res["exterior_sky"]
    assert sky["applied"] and sky["stops_under_wall"] == 2.5 and sky["gain"] > 1.0 and not sky["clamped"]
    # the exposure record says what was measured
    ex = v["after"]["exposure"]
    assert ex["facade_basis"].startswith("sunlit wall") and ex["incident_hi"] > ex["incident_p50"] and ex["wall_display_srgb"] == 230.0
    # the sunlit wall at the EV it alone asks for: the named display value
    assert 225.0 <= v["facade_ev"]["wall_luma"] <= 235.0 and v["facade_ev"]["ev"] == ex["ev_facade"]
    # at the EV the lawn allows: brighter than before, the lawn still green
    assert ex["ground_cap"] is True and ex["stops_capped"] > 0.5
    assert v["after"]["wall_luma"] > v["before"]["wall_luma"] + 25.0 and v["after"]["wall_luma"] >= 195.0
    assert v["after"]["lawn_saturation"] >= 0.3
    # the sky
    assert v["lin_base"]["stops_sky_under_wall"] > 3.8
    assert 1.8 <= v["lin_after"]["stops_sky_under_wall"] <= 2.8
    assert v["after"]["sky_srgb"][2] > v["before"]["sky_srgb"][2] + 60 and v["after"]["sky_srgb"][2] > v["after"]["sky_srgb"][0] + 40
    # camera rays only: the lawn's and the wall's linear light are what they were
    assert v["lin_after"]["lawn_linear"] == pytest.approx(v["lin_base"]["lawn_linear"], rel=0.01)
    assert v["lin_after"]["wall_linear"] == pytest.approx(v["lin_base"]["wall_linear"], rel=0.04)
