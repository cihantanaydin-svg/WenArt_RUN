"""Looks round L1 commit 1 (13 Dec 2026, user: "Terrible renders continues you need to fix them"): the white point.

Cause (pod 9cptbj0ife95m0, real13): ``wb_camera_order`` sorted the cameras by name, so ``cam_r_L-3_otopark_2`` (a car park under
three storeys, incident p50 0.0108, 157 times less light than real19's pick) came before ``cam_r_L0_...`` and set 2,890.7 K; every
exterior view took that project white point and came out blue-cyan (brightest whites B/R 1.21-1.37), and the record stayed locked
from the 9 Dec pod. Rule: the interior meter orders by storey, a candidate needs a minimum of light and a daylight reading inside
a Kelvin range, a stored record that fails that is metered again, and an exterior view takes the scene's own daylight.

These tests fail on the commit before (no ``wb_candidate_verdict``, no ``exterior_daylight_record``, the stored 2,890.7 K kept)
and pass after. The last one renders a tiny scene in Blender (an off-white box on a lawn under the exterior world).
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from wenart.blender import cli
from wenart.blender import render as R
from wenart.schema import contracts as K

ROOT = Path(__file__).resolve().parents[1]
BLENDER = cli.find_blender()

# real13's record of the 9 Dec and 13 Dec pods (render_manifest.json, white_balance_project, shortened)
REAL13 = {"whitepoint": [1.851575, 0.818008, 0.295235], "from_camera": "cam_r_L-3_otopark_2", "residual": 0.35,
          "source": "metered on cam_r_L-3_otopark_2 (daylight only: 108 rig objects hidden; the most incident light of 3 candidates)",
          "metered_on": "cam_r_L-3_otopark_2", "daylight_only": True, "kelvin": 2890.7,
          "candidates": [{"camera": "cam_r_L-2_wc_1", "incident_p50": 7e-06, "kelvin": 5177.6},
                         {"camera": "cam_r_L-3_otopark_1", "incident_p50": 0.001699, "kelvin": 3063.4},
                         {"camera": "cam_r_L-3_otopark_2", "incident_p50": 0.010763, "kelvin": 2890.7}]}
# real19's record of the same pod (the pick that gave exteriors with B/R 0.96-1.08)
REAL19 = {"whitepoint": [1.134093, 0.977155, 0.831453], "from_camera": "cam_r_L0_oda_2_1", "residual": 0.35,
          "source": "metered on cam_r_L0_oda_2_1 (daylight only: 88 rig objects hidden; the most incident light of 3 candidates)",
          "metered_on": "cam_r_L0_oda_2_1", "daylight_only": True, "kelvin": 5434.2,
          "candidates": [{"camera": "cam_r_L0_oda_1", "incident_p50": 1.183103, "kelvin": 5495.8},
                         {"camera": "cam_r_L0_oda_2_1", "incident_p50": 1.692024, "kelvin": 5434.2},
                         {"camera": "cam_r_L0_oda_3_1", "incident_p50": 1.145146, "kelvin": 5535.4}]}


def test_order_is_by_storey_not_by_name():
    # real13: '-' sorts before '0', so the basement cameras came first
    cams = [("cam_r_L-3_otopark_2", "interior", "r_L-3_otopark", -8.0), ("cam_r_L-2_wc_1", "interior", "r_L-2_wc", -5.0),
            ("cam_r_L0_salon_1", "interior", "r_L0_salon", 1.4), ("cam_r_L1_salon_1", "interior", "r_L1_salon", 4.2),
            ("cam_r_L1_banyo_1", "interior", "r_L1_banyo", 4.2), ("ext_1", "exterior", None, 1.6)]
    daylight = {"r_L-3_otopark", "r_L-2_wc", "r_L0_salon", "r_L1_salon"}
    sunlit = {"r_L-3_otopark", "r_L1_salon"}
    order = R.wb_camera_order(cams, daylight, sunlit)
    # above the ground first; sun-facing glass before the other windowed rooms before the windowless; then the storey
    # nearest the ground; under the ground the highest storey first; the exterior view last
    assert order == ["cam_r_L1_salon_1", "cam_r_L0_salon_1", "cam_r_L1_banyo_1", "cam_r_L-3_otopark_2", "cam_r_L-2_wc_1",
                     "ext_1"]
    assert R.project_wb_camera(cams, daylight, sunlit) == "cam_r_L1_salon_1"
    # the storey nearest the ground first within a rank: the ground floor before the first floor
    same = [("cam_a1", "interior", "ra", 4.2), ("cam_b0", "interior", "rb", 1.4), ("cam_c-1", "interior", "rc", -1.4),
            ("cam_d-2", "interior", "rd", -4.1)]
    assert R.wb_camera_order(same, {"ra", "rb", "rc", "rd"}) == ["cam_b0", "cam_a1", "cam_c-1", "cam_d-2"]
    # a camera without a height counts as above the ground (the stand-ins of the older tests)
    assert R.wb_camera_order([("b", "interior", None), ("a", "interior", None)]) == ["a", "b"]


def test_candidate_verdict_minimum_light_and_range():
    ok = {"camera": "c", "whitepoint": [1.1, 1.0, 0.9], "incident_p50": 1.69, "kelvin": 5434.2}
    assert R.wb_candidate_verdict(ok) is None
    dark = dict(ok, incident_p50=0.0108, kelvin=5000.0)
    assert "under the minimum" in R.wb_candidate_verdict(dark)
    cold = dict(ok, kelvin=2890.7)
    assert "outside the daylight range" in R.wb_candidate_verdict(cold) and "2891 K" in R.wb_candidate_verdict(cold)
    assert "no light" in R.wb_candidate_verdict(dict(ok, whitepoint=None))
    assert R.wb_candidate_verdict(dict(ok, incident_p50=None)) is not None
    assert R.wb_candidate_verdict(dict(ok, kelvin=None)) is None          # not read: not judged by the range
    assert R.wb_candidate_verdict(dict(ok, kelvin=6500.0)) is None and R.wb_candidate_verdict(dict(ok, kelvin=6501.0))
    assert R.wb_candidate_verdict(dict(ok, kelvin=4500.0)) is None and R.wb_candidate_verdict(dict(ok, kelvin=4499.0))
    # real13's three candidates of the 13 Dec pod: none qualifies
    rows = [{"camera": c["camera"], "daylight": True, "incident_p50": c["incident_p50"], "kelvin": c["kelvin"],
             "whitepoint": [1.0, 1.0, 1.0]} for c in REAL13["candidates"]]
    assert R.pick_wb_candidate(rows) is None
    # real19's: the most light, name order on a tie, as before
    rows = [{"camera": c["camera"], "daylight": True, "incident_p50": c["incident_p50"], "kelvin": c["kelvin"],
             "whitepoint": [1.0, 1.0, 1.0]} for c in REAL19["candidates"]]
    assert R.pick_wb_candidate(rows)["camera"] == "cam_r_L0_oda_2_1"
    # a dark room does not win a pick it used to win by being first: the dimmer qualifying candidate is taken
    rows = [{"camera": "dark", "daylight": True, "incident_p50": 0.9, "kelvin": 5200.0, "whitepoint": [1.0, 1.0, 1.0]},
            {"camera": "dim", "daylight": True, "incident_p50": 0.15, "kelvin": 5300.0, "whitepoint": [1.0, 1.0, 1.0]},
            {"camera": "black", "daylight": True, "incident_p50": 0.08, "kelvin": 5300.0, "whitepoint": [1.0, 1.0, 1.0]}]
    assert R.pick_wb_candidate(rows)["camera"] == "dark" and R.pick_wb_candidate(rows[1:])["camera"] == "dim"
    assert R.pick_wb_candidate(rows[2:]) is None


def test_minimum_light_follows_the_scenes_sun():
    # 1e-4 per W/m2: 0.1 under the 1000 W/m2 sun (real19's pick 1.69 passes by 17x, the car park 0.0108 fails by 9x)
    assert R.wb_min_incident(1000.0) == pytest.approx(0.1) and R.wb_min_incident(None) == pytest.approx(0.1)
    assert R.wb_min_incident(0.0) == pytest.approx(0.1) and R.wb_min_incident(float("nan")) == pytest.approx(0.1)
    # an older scene under a 3 W/m2 sun meters 330 times less light in every room and is judged by its own sun
    assert R.wb_min_incident(3.0) == pytest.approx(3.0e-4)
    row = {"camera": "c", "whitepoint": [1.1, 1.0, 0.9], "incident_p50": 0.002, "kelvin": 5300.0}
    assert R.wb_candidate_verdict(row, R.wb_min_incident(3.0)) is None
    assert R.wb_candidate_verdict(row, R.wb_min_incident(1000.0)) is not None
    assert R.previous_whitepoint_usable(dict(REAL19, candidates=[{"camera": "cam_r_L0_oda_2_1", "incident_p50": 0.002}]),
                                        R.wb_min_incident(3.0))


def test_kelvin_window_follows_the_scenes_sun_and_mood():
    # centres measured in Blender 5.2.2 (render.Look: sun lamp colour -> whitepoint_from(residual) -> whitepoint_kelvin):
    # warm daylight 5,200 K sun, residual 0.35: about 5,600 K; golden evening 3,200 K, residual 0.5: 4,311 K; overcast 6,900 K, 0
    for centre, inside, outside in ((5600.0, (4800.0, 5434.2, 6502.0, 7600.0), (2890.7, 3063.4, 9500.0)),
                                    (4311.0, (3600.0, 4311.0, 5200.0), (6000.0, 2890.7)),
                                    (6900.0, (5600.0, 6900.0, 8200.0), (4300.0, 2890.7))):
        lo, hi = R.wb_kelvin_window(centre)
        assert lo < centre < hi
        for k in inside:
            assert lo <= k <= hi, (centre, k, lo, hi)
        for k in outside:
            assert not lo <= k <= hi, (centre, k, lo, hi)
        row = {"camera": "c", "whitepoint": [1.1, 1.0, 0.9], "incident_p50": 1.5, "kelvin": inside[1]}
        assert R.wb_candidate_verdict(row, 0.1, (lo, hi)) is None
    # the width is the same in mired on both sides; no sun lamp: the named range
    lo, hi = R.wb_kelvin_window(5600.0)
    assert 1e6 / lo - 1e6 / 5600.0 == pytest.approx(R.WB_KELVIN_MIRED_TOLERANCE, abs=0.2)
    assert 1e6 / 5600.0 - 1e6 / hi == pytest.approx(R.WB_KELVIN_MIRED_TOLERANCE, abs=0.2)
    assert R.wb_kelvin_window(None) == R.WB_KELVIN_RANGE and R.wb_kelvin_window(float("nan")) == R.WB_KELVIN_RANGE
    # a cool-sun scene never gets a window past Blender's 100,000 K
    assert R.wb_kelvin_window(90000.0)[1] <= 100000.0
    # a stored record: judged by the window it was set under, and a record set from the daylight is judged by the window too (not by the light minimum)
    golden = dict(REAL19, kelvin=4300.0, candidates=[{"camera": "cam_r_L0_oda_2_1", "incident_p50": 1.7, "kelvin": 4300.0}])
    assert not R.previous_whitepoint_usable(golden)                                      # the fixed range would refuse it
    assert R.previous_whitepoint_usable(golden, kelvin_range=R.wb_kelvin_window(4311.0))
    from_daylight = dict(REAL13, metered_on=None, from_camera=None, kelvin=4311.0, decision="no interior candidate qualified",
                         source="the scene's own daylight (the light of 6 exterior view(s))")
    assert not R.previous_whitepoint_usable(from_daylight)                              # 4,311 K is outside the fallback range
    # review pass 2: judged by the current mood's window, not by the light minimum; a mood change re-sets it
    golden_window, overcast_window = R.wb_kelvin_window(4311.0), R.wb_kelvin_window(6900.0)
    assert R.previous_whitepoint_usable(from_daylight, 5.0, golden_window)               # the scene is still the golden evening
    assert not R.previous_whitepoint_usable(from_daylight, 5.0, overcast_window)         # rebuilt as overcast: set again
    assert R.previous_whitepoint_usable(dict(from_daylight, kelvin=6900.0), 5.0, overcast_window)
    assert not R.previous_whitepoint_usable(dict(from_daylight, kelvin=6900.0), 5.0, golden_window)
    assert R.previous_whitepoint_usable({k: v for k, v in from_daylight.items() if k != "kelvin"}, 5.0, overcast_window)

def test_stored_record_outside_the_rule_is_measured_again():
    assert not R.previous_whitepoint_usable(REAL13)                         # 2,890.7 K from a car park at 0.0108
    assert R.previous_whitepoint_usable(REAL19)
    assert not R.previous_whitepoint_usable(dict(REAL19, kelvin=3500.0))    # out of range
    dim = dict(REAL19, candidates=[{"camera": "cam_r_L0_oda_2_1", "incident_p50": 0.01, "kelvin": 5434.2}])
    assert not R.previous_whitepoint_usable(dim)                            # in range but metered on a dark camera
    assert R.previous_whitepoint_usable({k: v for k, v in REAL19.items() if k not in ("kelvin", "candidates")})
    # the user's own lock is kept whatever its value
    assert R.previous_whitepoint_usable({"whitepoint": [1.7, 1.0, 0.4], "source": "kelvin:3200", "kelvin": 3200.0})
    assert not R.previous_whitepoint_usable(dict(REAL19, daylight_only=False))
    # a record that breaks the contract is not kept (a candidate without a camera name; a whitepoint of zeros)
    assert not R.previous_whitepoint_usable(dict(REAL19, candidates=[{"incident_p50": 1.7}]))
    assert not R.previous_whitepoint_usable(dict(REAL19, exterior_daylight={"whitepoint": [1.0, 1.0], "source": "x"}))
    # real19's record has no `decision` (an older run wrote it) and is still kept
    assert "decision" not in REAL19 and R.previous_whitepoint_usable(REAL19)


def test_exterior_daylight_record():
    ill = [[300.0, 320.0, 340.0], [100.0, 110.0, 120.0], None]
    rec = R.exterior_daylight_record(ill, 0.35, [1.1, 1.0, 0.87], 5200.0, ["ext_1", "ext_2"])
    assert rec["metered_on"] == ["ext_1", "ext_2"] and "2 exterior view" in rec["source"].replace("(s)", "")
    # the sum of the two illuminants, raised as whitepoint_from does
    assert rec["whitepoint"] == R.whitepoint_from([400.0, 430.0, 460.0], 0.35)
    assert rec["sun_lamp_kelvin"] == 5200.0 and rec["sun_lamp_whitepoint"] == R.whitepoint_from([1.1, 1.0, 0.87], 0.35)
    # no exterior light: the sun lamp's own colour, and the record says so
    lamp = R.exterior_daylight_record([None], 0.35, [1.1, 1.0, 0.87], 5200.0, [])
    assert lamp["whitepoint"] == R.whitepoint_from([1.1, 1.0, 0.87], 0.35) and lamp["metered_on"] == []
    assert "sun lamp" in lamp["source"] and "5200 K" in lamp["source"]
    # nothing at all: no record (the exterior views keep the project white point)
    assert R.exterior_daylight_record([], 0.35) is None
    assert R.exterior_daylight_record([[0.0, 1.0, 1.0]], 0.35) is None
    # the cast of the mood's residual: 0 corrects fully, 1 leaves the light's own colour
    full = R.exterior_daylight_record([[1.2, 1.0, 0.8]], 0.0)["whitepoint"]
    none = R.exterior_daylight_record([[1.2, 1.0, 0.8]], 1.0)["whitepoint"]
    assert none[0] / none[1] == pytest.approx(1.0, abs=1e-5) and full[0] / full[1] == pytest.approx(1.2, abs=1e-4)


def test_render_key_follows_the_daylight_white_point():
    base = dict(samples=128, resolution=[1920, 1080], denoiser="OPENIMAGEDENOISE", exposure_mode="auto",
                exposure_value=None, target=0.9, wb_mode="project", wb_fixed=None, hidden=[], plugged=[],
                project_whitepoint=[1.1, 1.0, 0.8])
    k0 = R.render_key(R.key_settings(**base))
    k1 = R.render_key(R.key_settings(**base, daylight_whitepoint=[1.07, 0.99, 0.92]))
    k2 = R.render_key(R.key_settings(**base, daylight_whitepoint=[1.08, 0.99, 0.92]))
    assert len({k0, k1, k2}) == 3
    assert R.render_key(R.key_settings(**base, daylight_whitepoint=None)) == k0


def test_thresholds_are_in_defaults_yaml_and_the_builtin():
    import yaml

    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["looks"]
    for key, value in R.LOOKS_BUILTIN.items():
        assert data[key] == value, key
    assert R.WB_MIN_INCIDENT_PER_WM2 == data["wb_min_incident_per_wm2"] and list(R.WB_KELVIN_RANGE) == data["wb_kelvin_range"]
    assert R.WB_METER_MAX_TRIES >= R.WB_METER_MAX_CAMERAS


def test_contract_of_the_white_balance_record():
    good = dict(REAL19, decision="cam_r_L0_oda_2_1 gave the most light",
                exterior_daylight={"whitepoint": [1.07, 0.99, 0.92], "source": "the light of 4 exterior view(s)"},
                exterior_daylight_views=["ext_1", "ext_2"])
    assert K.check_white_balance_project(good) == []
    assert K.check_white_balance_project({"whitepoint": None, "source": "no light to meter"}) == []
    bad = dict(good, whitepoint=[1.0, 0.0, 1.0], exterior_daylight={"whitepoint": [1.0, 1.0], "source": ""})
    problems = K.check_white_balance_project(bad)
    assert any("whitepoint" in p and "three positive" in p for p in problems)
    assert any("exterior_daylight" in p for p in problems)
    assert any("no decision" in p for p in K.check_white_balance_project({k: v for k, v in good.items() if k != "decision"}))
    assert K.check_white_balance_project({k: v for k, v in good.items() if k != "decision"}, require_decision=False) == []
    assert any("rejected" in p for p in K.check_white_balance_project(dict(good, candidates=[{"camera": "c", "rejected": 3}])))
    assert any("views" in p for p in K.check_white_balance_project(dict(good, exterior_daylight_views="ext_1")))
    with pytest.raises(K.ContractError):
        K.enforce(K.check_white_balance_project(bad), "white_balance_project")


@pytest.mark.skipif(BLENDER is None, reason="no Blender binary (WENART_BLENDER, /workspace/tools/blender, PATH)")
def test_tiny_render_exterior_takes_the_daylight_white_point(tmp_path):
    """An off-white box on a lawn under the exterior world, locked with real13's stored 2,890.7 K car-park record:
    the record is metered again, the exterior view takes the scene's own daylight, and its sunlit wall is neutral
    (B/R about 1) where the stored white point made it B/R 2.2 and the lawn teal (red 0)."""
    out = tmp_path / "out.json"
    script = ROOT / "tests" / "fixtures" / "looks_tiny_exterior.py"
    proc = subprocess.run([BLENDER, "-b", "--python", str(script), "--", str(ROOT), str(out), str(tmp_path / "w")],
                          capture_output=True, text=True, timeout=600)
    assert out.exists(), proc.stdout[-2000:] + proc.stderr[-2000:]
    res = json.loads(out.read_text())
    # the stored record failed today's rule and the dark car park was left out with its reason
    assert "failed today's rule" in res["decision"] and "no interior candidate qualified" in res["decision"]
    assert res["candidates"] and res["candidates"][0]["rejected"]
    assert 5000.0 < res["project_kelvin"] < 6800.0
    assert res["exterior_daylight"]["metered_on"] == ["ext_1"]
    before, after = res["views"]["before"], res["views"]["after"]
    assert after["daylight_view"] and "scene's own daylight" in after["wb_view_rule"]
    assert before["wall_b_over_r"] > 1.5 and before["lawn_srgb"][0] < 5.0         # the cyan exterior of the pod
    assert 0.9 <= after["wall_b_over_r"] <= 1.1                                     # a neutral sunlit wall
    r, g, b = after["lawn_srgb"]
    assert g > r and g > 1.5 * b                                                    # a green lawn


@pytest.mark.skipif(BLENDER is None, reason="no Blender binary (WENART_BLENDER, /workspace/tools/blender, PATH)")
def test_a_good_stored_record_is_reused_and_passes_the_contract(tmp_path):
    """Review pass 1, finding 1: real19's stored record (5,434.2 K at incident 1.69, no `decision`) is kept by today's rule, but the reuse
    branch wrote no `decision` and `check_white_balance_project` raised ContractError, so the render stopped. Run through
    ``Look.lock_project_whitepoint`` in Blender: the record is reused, says why, carries the scene's daylight and passes the contract."""
    out = tmp_path / "out.json"
    script = ROOT / "tests" / "fixtures" / "looks_tiny_exterior.py"
    proc = subprocess.run([BLENDER, "-b", "--python", str(script), "--", str(ROOT), str(out), str(tmp_path / "w"), "reuse"],
                          capture_output=True, text=True, timeout=600)
    assert out.exists(), proc.stdout[-2000:] + proc.stderr[-2000:]
    res = json.loads(out.read_text())
    rec = res["record"]
    assert res["usable"] is True
    assert rec["whitepoint"] == REAL19["whitepoint"] and rec["source"].startswith("previous manifest")
    assert "passes today's rule" in rec["decision"] and "reused" in rec["decision"] and "cam_r_L0_oda_2_1" in rec["decision"]
    assert rec["exterior_daylight"]["whitepoint"] and rec["exterior_daylight"]["metered_on"] == ["ext_1"]
    assert K.check_white_balance_project(rec) == []
