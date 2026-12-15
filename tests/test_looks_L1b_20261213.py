"""Looks round L1 commit 2 (13 Dec 2026, review pass 1): the exposure of the exterior views.

Pod 9cptbj0ife95m0: a sunlit off-white wall displayed at 168-173 sRGB (EXPOSURE_TARGET 0.9 is an interior target and the facade
median meters a shaded wall), and real13 ext_6's lawn bank (nz under GROUND_NZ_MIN 0.9) was no ground, so its ground cap never
applied (lawn median 0.72, saturation 0.25).
Rule: the facade exposure aims the sunlit wall (the 0.9 quantile of the facade blocks, only when the view has at least
EXTERIOR_WALL_MIN_BLOCKS of them, else the median is kept and labelled) at EXTERIOR_TARGET, the lawn is judged by its own target,
and a green lawn on a bank of the terrain (no pass index) is ground by its material.
Review pass 1 measured the pod's real sky against its wall (docs/progress.md): the sky is not under-exposed, so there is no sky rule.
These tests fail on the commit before and pass after; the last renders a tiny scene in Blender.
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
TERRAIN = 32766                    # site.TERRAIN_PASS_INDEX, the terrain's reserved pass index
BLENDER = cli.find_blender()


def _scene(bank_albedo=(0.1, 0.22, 0.05), bank_nz=0.7, n=12, bank_index=TERRAIN):
    """A (4n x 4n) px frame of n x n blocks of 4 px: the top half a facade (n * n / 2 blocks, the first quarter of them sunlit at 100,
    the rest shaded at 20), the bottom half a lawn bank of ``bank_albedo`` facing ``bank_nz`` (light 50), pass index ``bank_index``."""
    h = w = 4 * n
    light = np.zeros((h, w, 3))
    albedo = np.full((h, w, 3), 0.5)
    nz = np.zeros((h, w))
    index = np.zeros((h, w))
    depth = np.ones((h, w))
    rows = np.full((n // 2, n), 20.0)
    rows.flat[:rows.size // 4] = 100.0
    light[:h // 2] = np.kron(rows, np.ones((4, 4)))[..., None]
    light[h // 2:] = 50.0
    albedo[h // 2:] = bank_albedo
    nz[h // 2:] = bank_nz
    index[h // 2:] = bank_index
    return light, albedo, index, depth, nz


def _facade_blocks(k, n=12, own=None):
    """A frame of n x n blocks (4 px each) with exactly ``k`` facade blocks (the first quarter of them sunlit at 100, the rest
    at 20: row-major from the top left), no lawn, the rest of the frame sky (depth at the background). ``own``: the pass index of
    the facade blocks (default 0)."""
    h = w = 4 * n
    light = np.zeros((h, w, 3))
    albedo = np.full((h, w, 3), 0.5)
    nz = np.zeros((h, w))
    index = np.zeros((h, w))
    depth = np.full((h, w), 1e10)
    for b in range(k):
        r, c = divmod(b, n)
        sl = (slice(4 * r, 4 * r + 4), slice(4 * c, 4 * c + 4))
        depth[sl] = 1.0
        light[sl] = 100.0 if b < max(1, k // 4) else 20.0
        index[sl] = 0 if own is None else own
    return light, albedo, index, depth, nz


def _stats(scene, n=12, **kw):
    light, albedo, index, depth, nz = scene
    return R.meter_stats(light, albedo, index, depth, set(), blocks_across=n, normal_z=nz, terrain_indices={TERRAIN}, **kw)


def test_ground_is_picked_by_material_not_by_slope():
    s = _stats(_scene())
    assert s["metered"] == "facade" and s["ground_p50"] == pytest.approx(50.0) and s["ground_blocks_used"] == 72
    assert s["ground_basis"] == {"flat_px": 0, "lawn_bank_px": 24 * 48}          # which rule picked the ground is recorded
    # a bank that is not green (grey stone) is no ground; a green one steeper than the bank limit is none either
    assert _stats(_scene(bank_albedo=(0.4, 0.4, 0.4)))["ground_p50"] is None
    assert _stats(_scene(bank_nz=0.4))["ground_p50"] is None
    # flat ground of any material still counts, as before
    flat = _stats(_scene(bank_albedo=(0.4, 0.4, 0.4), bank_nz=1.0))
    assert flat["ground_p50"] == pytest.approx(50.0) and flat["ground_basis"]["lawn_bank_px"] == 0
    assert R.GROUND_BANK_NZ_MIN == 0.5 and R.GROUND_NZ_MIN == 0.9


def test_a_green_canopy_or_hedge_top_is_no_ground():
    """Review passes 1 and 2: only the terrain's reserved index makes a green bank a lawn. A tree crown, a hedge top, a car or a
    plot wall keep pass index 0 in the build (only windows, openings, furniture, the haze and now the terrain carry indices), so
    a green surface at index 0 must stay out however it faces."""
    crown = _scene(bank_index=0)                                 # a "tree": green, index 0, facing 0.7
    assert _stats(crown)["ground_p50"] is None and _stats(crown)["ground_basis"] == {"flat_px": 0, "lawn_bank_px": 0}
    light, albedo, index, depth, nz = crown
    normal = np.stack([np.zeros_like(nz), np.zeros_like(nz), nz], axis=-1)
    assert not R.lawn_mask(albedo, normal, depth, index=index, terrain_indices={TERRAIN}).any()
    light, albedo, index, depth, nz = _scene()                   # the terrain's bank
    normal = np.stack([np.zeros_like(nz), np.zeros_like(nz), nz], axis=-1)
    assert R.lawn_mask(albedo, normal, depth, index=index, terrain_indices={TERRAIN})[24:].all()
    assert not R.lawn_mask(albedo, normal, depth)[24:].any()                       # no index given: the old flat-only rule
    assert R.lawn_mask(albedo, normal, depth, index=index)[24:].all()               # the default is the reserved terrain index
    assert not R.lawn_mask(albedo, normal, depth, index=index, terrain_indices=())[24:].any()     # none known: no bank


def test_ground_basis_is_counted_after_the_haze_shell_cut():
    light, albedo, index, depth, nz = _scene(bank_nz=1.0)
    shell = 31000
    index[24:28, :] = shell                                       # a haze shell hit on 4 rows of the ground, at depth 1
    depth[24:28, :] = 1.0
    depth[28:, :] = 5.0                                           # the ground behind the shell
    s = R.meter_stats(light, albedo, index, depth, set(), blocks_across=12, normal_z=nz, haze_indices={shell},
                      terrain_indices={TERRAIN})
    assert s["ground_basis"]["flat_px"] == 0 and s["ground_p50"] is None      # everything of the ground is at or behind the shell


def test_the_sunlit_wall_is_the_high_quantile_of_a_facade_of_enough_blocks():
    s = _stats(_scene())
    assert s["incident_p50"] == pytest.approx(20.0)            # the median is a shaded wall
    assert s["incident_hi"] == pytest.approx(100.0) and s["incident_hi_blocks"] == 72
    light, albedo, index, depth, nz = _scene()
    assert "incident_hi" not in R.meter_stats(light, albedo, index, depth, set(), blocks_across=12)     # interior views: none


def test_a_facade_of_a_few_blocks_has_no_sunlit_wall_quantile():
    """Review pass 1: a quantile of a sliver (a fence, a leaf in the sun) is no wall: below EXTERIOR_WALL_MIN_BLOCKS: None.
    Looks round L5: the limit is 8 (was 20): real13 ext_6's facade view of 13 blocks fell to the interior target and came out
    1.6 stops dark, so a small facade view now has its sunlit wall; a few-block sliver still has none."""
    assert R.EXTERIOR_WALL_MIN_BLOCKS == 8
    few = _stats(_scene(n=2), n=2)                             # 2 facade blocks
    assert few["metered"] == "facade" and few["blocks_used"] == 2 and few["incident_p50"] == pytest.approx(20.0)
    assert few["incident_hi"] is None and few["incident_hi_blocks"] == 2
    for real in (13, 15):                                      # the size of real13 ext_6 (13 blocks) and ext_1 (15): measured on the run
        small = _stats(_facade_blocks(real))
        assert small["metered"] == "facade" and small["blocks_used"] == real and small["incident_hi"] == pytest.approx(100.0), real
        assert small["incident_p50"] < small["incident_hi"]
    assert _stats(_facade_blocks(7))["incident_hi"] is None    # a sliver of 7 blocks: no sunlit wall


def test_a_small_facade_view_is_exposed_by_its_sunlit_wall_not_by_the_interior_target():
    """Looks round L5: the facade median (a shaded wall) against the interior target 0.9 put real13 ext_6 at EV -7.8; the sunlit wall
    against EXTERIOR_TARGET (the ground cap decides where the lawn is lower) keeps a sunny facade out of grey."""
    p50, hi = 60.0, 240.0                                      # a shaded-wall median and the sunlit wall of a small facade view
    limits = (-8.0, 3.0)
    ev_old, *_ = R.exterior_exposure(p50, None, R.EXPOSURE_TARGET, limits)
    ev_new, _raw, _lim, rec = R.exterior_exposure(hi, None, R.EXTERIOR_TARGET, limits, ground_target=R.EXTERIOR_GROUND_TARGET)
    assert ev_new == pytest.approx(math.log2(R.EXTERIOR_TARGET / hi), abs=0.09) and rec["ground_cap"] is False
    assert ev_new > ev_old + 0.9                               # the sunlit wall keeps the view a stop brighter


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


def test_thresholds_of_part_two_are_in_defaults_yaml_and_the_builtin():
    import yaml

    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["looks"]
    for key, value in R.LOOKS_BUILTIN.items():
        assert data[key] == value, key
    assert 225.0 <= R.EXTERIOR_WALL_DISPLAY_SRGB <= 235.0 
    assert R.EXTERIOR_GROUND_TARGET == R.EXPOSURE_TARGET and R.RENDER_CODE_VERSION == "m13.10"


@pytest.mark.skipif(BLENDER is None, reason="no Blender binary (WENART_BLENDER, /workspace/tools/blender, PATH)")
def test_tiny_render_sunlit_wall_and_lawn(tmp_path):
    """An off-white box on a lawn under the pipeline's exterior world as built (its own sky strength). Before: the wall at luma
    about 168 (the facade median, the interior target), the lawn at saturation 1.0 under the stored white point. After: the sunlit
    wall is the exposure's basis (28 facade blocks), the view is as bright as the lawn cap lets it (wall luma >= 195, lawn
    saturation >= 0.3), the sunlit wall alone would sit at 225-235, the white wall is neutral (B/R about 1), the lighting did not
    change."""
    out = tmp_path / "out.json"
    script = ROOT / "tests" / "fixtures" / "looks_tiny_exterior.py"
    proc = subprocess.run([BLENDER, "-b", "--python", str(script), "--", str(ROOT), str(out), str(tmp_path / "w")],
                          capture_output=True, text=True, timeout=900)
    assert out.exists(), proc.stdout[-2000:] + proc.stderr[-2000:]
    res = json.loads(out.read_text())
    v = res["views"]
    # the exposure record says what was measured
    ex = v["after"]["exposure"]
    assert ex["facade_basis"].startswith("sunlit wall") and ex["incident_hi"] > ex["incident_p50"] and ex["wall_display_srgb"] == 230.0
    assert ex["ground_basis"]["flat_px"] > 0
    assert res["meter"]["facade_scope"] == "own building"           # looks round L5: the box is the build's own wall (kind wall)
    # the sunlit wall at the EV it alone asks for: the named display value
    assert 225.0 <= v["facade_ev"]["wall_luma"] <= 235.0 and v["facade_ev"]["ev"] == ex["ev_facade"]
    # at the EV the lawn allows: brighter than before, the lawn still green
    assert ex["ground_cap"] is True and ex["stops_capped"] > 0.5
    assert v["after"]["wall_luma"] > v["before"]["wall_luma"] + 25.0 and v["after"]["wall_luma"] >= 195.0
    assert v["after"]["lawn_saturation"] >= 0.3
    assert 0.9 <= v["after"]["wall_b_over_r"] <= 1.1 and v["before"]["wall_b_over_r"] > 1.3


def test_running_pass_indices_stay_below_the_reserved_terrain_index():
    """Review pass 3: the build asserts that no running pass index reaches the terrain's (or the haze's) reserved one."""
    from wenart.blender import site

    assert site.TERRAIN_PASS_INDEX < site.HAZE_PASS_INDEX
    site.check_running_pass_indices({"win_a": 1, "proxy:b": 20000, "d_c": site.BUILDING_METER_INDEX - 1})   # L5: the metering index is reserved too
    site.check_running_pass_indices({})
    for bad in (site.BUILDING_METER_INDEX, site.TERRAIN_PASS_INDEX, site.HAZE_PASS_INDEX):
        with pytest.raises(ValueError, match="win_x"):
            site.check_running_pass_indices({"win_a": 1, "win_x": bad})


def test_the_sunlit_wall_is_the_own_buildings_wall_never_a_fence_or_a_neighbours_wall():
    """Looks round L5, review pass 1 item 9: at 8-19 blocks the p90 is close to the brightest block, which a fence, a plot wall or a
    neighbouring house's sunlit wall (index 0, like every other object that is not the own building) must not be. The metering
    pre-render gives the own walls ``site.BUILDING_METER_INDEX``; the facade is those."""
    from wenart.blender import site

    own = site.BUILDING_METER_INDEX
    light, albedo, index, depth, nz = _facade_blocks(16)
    index[:, :] = 0
    # the first 12 blocks are the own building's wall (shaded at 20 but for one sunlit block 100), the last 4 a bright fence (300)
    own_mask = np.zeros(depth.shape, bool)
    for b in range(12):
        r, c = divmod(b, 12)
        own_mask[4 * r:4 * r + 4, 4 * c:4 * c + 4] = True
    fence = (depth < 1e9) & ~own_mask
    light[own_mask] = 20.0
    light[:4, :4] = 100.0
    light[fence] = 300.0
    index[own_mask] = own
    plain = R.meter_stats(light, albedo, index, depth, set(), blocks_across=12, normal_z=nz, terrain_indices={TERRAIN})
    scoped = R.meter_stats(light, albedo, index, depth, set(), blocks_across=12, normal_z=nz, terrain_indices={TERRAIN},
                           building_indices=(own,))
    assert plain["incident_hi"] > 150.0 and plain["facade_scope"] == "vertical surfaces"        # the fence is the sunlit wall
    assert scoped["facade_scope"] == "own building" and scoped["blocks_used"] == 12
    assert scoped["incident_hi"] == pytest.approx(20.0, abs=1e-6) or scoped["incident_hi"] < 100.0
    assert scoped["incident_hi"] < 150.0                                                         # never the fence's 300
    # too little of the own wall in view (under FACADE_MIN_SHARE of the frame): every vertical surface, as before
    light2, albedo2, index2, depth2, nz2 = _facade_blocks(16)
    index2[:4, :4] = own
    thin = R.meter_stats(light2, albedo2, index2, depth2, set(), blocks_across=12, normal_z=nz2, terrain_indices={TERRAIN},
                         building_indices=(own,))
    assert thin["facade_scope"] == "vertical surfaces" and thin["blocks_used"] == 16
    assert site.BUILDING_METER_INDEX < site.TERRAIN_PASS_INDEX < site.HAZE_PASS_INDEX
