"""CPU tests of phase 3 of the polish (round P1, 14 Dec 2026; docs/roadmap_structure.md phase 3).

The ladder 0.75 / 0.6 / 0.5 and its sigma tail arithmetic, the switch back to the Milestone 13 ladder, the runner with a
fake gate that holds the walls and openings only, the exterior hold that phase 3 lifts, the prompts with the site context and
the negative list, and the A/B options (every rung made, the region overlay recorded). The gate region itself is tested in
tests/test_gate_region.py.
"""
import json

import numpy as np
import pytest
from test_polish_run import (FakeBackend, FakeExpected, FakeGate, W, H, fake_decide, gate_models, make_deps,
                             make_project, view_of)

from wenart.polish import config as PC
from wenart.polish import schedule as S
from wenart.polish.__main__ import main
from wenart.polish.runner import Deps, PolishRun, run_polish
from wenart.polish.schema import validate_manifest
from test_polish_phase3_prompts import LOOKS


@pytest.fixture(autouse=True)
def _no_env_switch(monkeypatch):
    monkeypatch.delenv(PC.PHASE3_ENV, raising=False)


# --------------------------------------------------------------------------
# Ladder, arithmetic, switch
# --------------------------------------------------------------------------

def test_the_phase3_ladder_is_0_75_0_625_0_5_with_geometry_then_depth():
    cfg = PC.load_config()
    assert PC.phase3_on(cfg) is True                         # the default of round P1
    ladder = PC.ladder(cfg)
    assert [(a["role"], a["strength"], a["control"], a["scale"], a["mode"]) for a in ladder] == [
        ("ladder", 0.75, "geometry", 1.0, "plain"), ("ladder", 0.625, "depth", 0.95, "plain"),
        ("ladder", 0.5, "depth", 0.9, "plain")]
    assert all(0.9 <= a["scale"] or a["strength"] < 0.75 for a in ladder) and ladder[0]["scale"] == 1.0
    assert "phase3" in cfg["grids"] and all(0.9 <= a["scale"] <= 1.0 for a in PC.grid(cfg, "phase3"))
    assert 0.6 not in [a["strength"] for a in ladder + PC.grid(cfg, "phase3")]      # the "0.6" rung runs as 0.625: it says so
    probe = PC.probe_attempt(cfg)
    assert (probe["role"], probe["strength"], probe["control"], probe["scale"]) == ("presumed_bad", 0.75, None, None)
    assert PC.probe_attempt({**cfg, "phase3": {**cfg["phase3"], "probe": {"enabled": False}}}) is None


def test_sigma_tail_arithmetic_at_0_75_0_6_and_0_5_with_8_steps():
    """strength is in step units: t_start = int(8 - min(8 * strength, 8)); the tail always ends on the schedule's last sigma
    (0.125, shifted 0.3) and then 0, so no extra step is needed. 0.6 acts as 0.625 (int(3.2) = 3), so the yaml says 0.625."""
    base = S.default_sigmas(8)
    assert [round(v, 4) for v in base] == [1.0, 0.875, 0.75, 0.625, 0.5, 0.375, 0.25, 0.125]
    for strength, t0, forwards, sigma0 in ((0.75, 2, 6, 0.9), (0.6, 3, 5, 0.8333), (0.5, 4, 4, 0.75)):
        sched = S.schedule(8, strength)
        assert (sched["t_start"], sched["forwards"]) == (t0, forwards)
        assert sched["sigmas"][-1] == 0.125 and sched["shifted"][-1] == pytest.approx(0.3, abs=1e-6)
        assert sched["sigma0"] == pytest.approx(sigma0, abs=1e-4)          # the shifted noise level the latents start at
        assert sched["sigmas"] == [round(v, 6) for v in base[t0:]]
    assert S.t_start(8, 0.75) == 2 and S.scheduler_sigmas(S.sigma_tail(8, 0.75))[-1] == 0.0


def test_a_rung_with_too_few_forwards_is_refused():
    cfg = PC.load_config()
    PC.check_forwards(PC.ladder(cfg), 8, int(cfg["phase3"]["min_forwards"]))
    with pytest.raises(ValueError, match="forwards"):
        PC.check_forwards([{"strength": 0.25}], 8, 4)
    broken = {**cfg, "ladder_phase3": [{"strength": 0.25, "control": "depth", "scale": 0.9, "size": "native",
                                        "mode": "plain"}]}
    with pytest.raises(ValueError, match="forwards"):
        PC.ladder(broken)
    assert PC.ladder(broken, phase3=False)                   # the old ladder is not checked by the phase-3 rule


def test_switch_off_gives_the_milestone_13_ladder_by_config_environment_and_argument(monkeypatch):
    cfg = PC.load_config()
    old = [(0.375, "geometry"), (0.25, "canny"), (0.125, "depth")]
    assert [(a["strength"], a["control"]) for a in PC.ladder(cfg, phase3=False)] == old
    off = {**cfg, "phase3": {**cfg["phase3"], "enabled": False}}
    assert PC.phase3_on(off) is False and [(a["strength"], a["control"]) for a in PC.ladder(off)] == old
    monkeypatch.setenv(PC.PHASE3_ENV, "off")
    assert PC.phase3_on(cfg) is False and [a["strength"] for a in PC.ladder(cfg)] == [0.375, 0.25, 0.125]
    assert PC.phase3_on(cfg, True) is True                   # an argument beats the environment
    monkeypatch.delenv(PC.PHASE3_ENV)
    bare = {k: v for k, v in cfg.items() if k != "ladder_phase3"}
    with pytest.warns(UserWarning, match="ladder_phase3"):   # a config without the phase-3 ladder: off, said
        assert PC.phase3_on(bare) is False
    monkeypatch.setenv(PC.PHASE3_ENV, "off")
    monkeypatch.setenv(PC.PHASE3_ENV, "maybe")
    with pytest.raises(ValueError):
        PC.phase3_on(cfg)


def test_the_yaml_block_and_the_builtin_copy_are_equal():
    import yaml
    cfg = yaml.safe_load(open(PC.CONFIG_PATH, encoding="utf-8"))
    assert cfg["phase3"] == PC.PHASE3_BUILTIN and "enabled" in cfg["phase3"] and cfg["phase3"]["gate"] == {}
    assert True not in cfg["phase3"]                         # YAML 1.1 would turn a bare `on:` key into True
    assert [a["strength"] for a in cfg["ladder_m13"]] == [0.375, 0.25, 0.125]


# --------------------------------------------------------------------------
# The runner
# --------------------------------------------------------------------------

class Phase3Gate(FakeGate):
    """A fake gate with the phase-3 interface: ``configure_structure``, ``thresholds_for`` and a structure record."""

    def __init__(self, thresholds=None, key="gate-key-p3"):
        super().__init__(thresholds, key)
        self.configured = []
        self.base_thresholds = self.thresholds

    def configure_structure(self, region_params, overlay=None):
        self.configured.append((region_params, overlay))

    def thresholds_for(self, metrics):
        return self.thresholds

    def compare(self, ref, test_rgb):
        res = super().compare(ref, test_rgb)
        res["metrics"]["structure_region"] = {
            "mode": "walls_and_openings", "reason": None, "kinds": ["walls", "openings", "slanted", "ceiling"],
            "image_px": W * H, "region_px": 900, "grown_px": 1000, "region_share": round(1000 / (W * H), 4),
            "walls_px": 600, "openings_px": 300, "dropped_px": 0, "valid_px": W * H, "valid_in_region_px": 1000,
            "opening_ids": ["win_1"], "walls_kept_share": 1.0, "params": {},
            "compared": {"regions": ["struct:walls", "win_1"], "edges_ref_px": 10}}
        return res


def exterior_project(tmp_path):
    out = make_project(tmp_path)
    path = out / "scene" / "scene_manifest.json"
    scene = json.loads(path.read_text(encoding="utf-8"))
    scene["cameras"][2] = {"name": "cam_c", "kind": "exterior", "view": "corner", "lens_mm": 26.0}
    scene["exterior_looks"] = LOOKS
    path.write_text(json.dumps(scene), encoding="utf-8")
    return out


def held_exterior(project_out):
    return {"decision": "not_validated", "polish_allowed": False, "reasons": ["no calibration for the exterior"]}


class ProbeBackend(FakeBackend):
    """The fake polish; a polish with no control image (the presumed-bad probe) redraws far more than a controlled one."""

    def generate(self, image, control, **kw):
        out, meta = super().generate(image, control, **kw)
        if control is None:
            out = np.clip(out.astype(np.int16) + PROBE_REDRAW, 0, 255).astype(np.uint8)
        return out, meta


PROBE_REDRAW = 60                      # delta of a ladder rung: strength * 40 (30 at 0.75); of the probe: 30 + 60
DISCRIMINATING = {"default": [0.0, 50.0]}


def phase3_deps(gate=None, backend=None, exterior=held_exterior):
    deps, backend, gate = make_deps(backend=backend or ProbeBackend(), gate=gate or Phase3Gate(DISCRIMINATING))
    deps.exterior_polish = exterior
    return deps, backend, gate


def test_phase3_run_uses_the_new_ladder_configures_the_gate_and_lifts_the_exterior_hold(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    m = run_polish(out, "run", deps=deps)
    assert validate_manifest(m) == []
    assert m["phase3"]["on"] is True and m["phase3"]["ladder"] == "ladder_phase3"
    assert m["phase3"]["forwards"] == [6, 5, 4] and m["phase3"]["region"]["grow_px"] == 4
    assert [a["strength"] for a in m["attempt_list"]] == [0.75, 0.625, 0.5]
    assert gate.configured and gate.configured[0][1] == {}                    # colour.global_max is not withdrawn
    assert gate.configured[0][0]["kinds"] == ["walls", "openings", "slanted", "ceiling"]
    assert m["phase3"]["control_region"]["drop_object_kinds"] == ["furniture", "decor", "unknown"]
    ext = view_of(m, "cam_c")
    assert ext["view_kind"] == "exterior" and ext["final"] == "polished"       # the hold is lifted
    assert m["exterior_gate"]["decision"] == "phase3_structure_gate" and m["exterior_gate"]["polish_allowed"] is True
    assert m["exterior_gate"]["legacy"]["decision"] == "not_validated" and m["exterior_gate"]["held"] == []
    assert "street" in ext["prompt"] and ext["prompt_words"]["negative_applied"] is False
    assert ext["prompt_words"]["negative"]
    first = ext["attempts"][0]
    assert first["strength"] == 0.75 and first["gate"]["metrics"]["structure_region"]["mode"] == "walls_and_openings"
    assert "daylight" in view_of(m, "cam_a")["prompt"]


def test_the_exterior_hold_stays_when_phase3_is_off(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    m = run_polish(out, "run", deps=deps, phase3=False)
    assert m["phase3"]["on"] is False and m["phase3"]["ladder"] == "ladder_m13"
    assert [a["strength"] for a in m["attempt_list"]] == [0.375, 0.25, 0.125]
    assert not gate.configured and "phase3_probe" not in view_of(m, "cam_c")
    ext = view_of(m, "cam_c")
    assert (ext["final"], ext["reason"]) == ("cycles", "gate") and m["exterior_gate"]["held"] == ["cam_c"]
    assert "street" not in ext["prompt"] and "negative" not in ext["prompt_words"]


def test_all_rungs_makes_and_gates_every_rung_and_the_final_is_the_first_accepted(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    m = run_polish(out, "run", deps=deps, all_rungs=True)
    for cam in ("cam_a", "cam_b", "cam_c"):
        v = view_of(m, cam)
        assert [r["k"] for r in v["attempts"] if r["role"] == "ladder"] == [1, 2, 3]
        assert (v["final"], v["final_attempt"]) == ("polished", 1)
    assert m["phase3"]["all_rungs"] is True
    plain = run_polish(exterior_project(tmp_path / "again"), "run", deps=phase3_deps()[0])
    assert [r["k"] for r in view_of(plain, "cam_a")["attempts"]] == [1]


def test_geometry_control_of_the_first_rung_is_restricted_to_the_region(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    run = PolishRun(out, "run", deps=deps)
    run._load_project()
    run._load_views()
    job = run.jobs[0]
    mask = run._region_mask(job)
    assert mask is not None and mask.dtype == bool and mask.shape == (H, W)
    assert run._regions[job.view.camera]["record"]["mode"] in ("walls_and_openings", "whole_image")
    off = PolishRun(out, "run", deps=deps, phase3=False)
    assert off._region_mask(job) is None


def test_the_cli_takes_phase3_and_all_rungs(tmp_path, monkeypatch, capsys):
    from wenart.polish import __main__ as M
    seen = {}

    class Spy:
        def __init__(self, project_out, kind="run", **kw):
            seen.update(kw, kind=kind)

        def execute(self):
            return {"views": [], "warnings": [], "incomplete": False, "kind": "run", "project": "toy",
                    "attempt_list": [], "rooms": {}, "exterior_gate": None}

    monkeypatch.setattr(M, "run_polish", lambda project_out, kind="run", **kw: Spy(project_out, kind, **kw).execute())
    try:
        main(["run", "--project-out", str(tmp_path), "--phase3", "off", "--all-rungs"])
    except SystemExit:
        pass
    assert seen.get("phase3") is False and seen.get("all_rungs") is True


# --------------------------------------------------------------------------
# Sheets and report
# --------------------------------------------------------------------------

def overlay_writer(ref, test_rgb, result, path):
    from PIL import Image
    Image.fromarray(np.concatenate([ref.rgb, test_rgb], axis=1)).save(path, "JPEG", quality=80)
    over = path.with_name(path.stem + "_overlay.jpg")
    Image.fromarray((ref.rgb // 3).astype(np.uint8)).save(over, "JPEG", quality=80)
    return path


def test_ab_sheets_show_cycles_polished_and_the_overlay_with_the_verdict(tmp_path):
    from PIL import Image
    from wenart.polish.sheets import SHEET_W, chosen_attempt, write_sheets
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    deps.debug_writer = overlay_writer
    m = run_polish(out, "run", deps=deps, all_rungs=True)
    cam = view_of(m, "cam_c")
    assert all(a.get("overlay_jpg") == f"cam_c_a{a['k']}_gate_overlay.jpg" for a in cam["attempts"])
    sheets = write_sheets(out / "polish" / "polish_manifest.json")
    assert sorted(p.name for p in sheets) == ["cam_a_ab_preview.jpg", "cam_b_ab_preview.jpg", "cam_c_ab_preview.jpg"]
    for p in sheets:
        assert p.stat().st_size <= 300 * 1024
        with Image.open(p) as img:
            assert img.width <= SHEET_W and img.height > img.width // 8
    assert chosen_attempt(cam)[1] == "polished a1"
    # the copy rule of the pod job takes *_preview.jpg: the sheet names must match it
    assert all(p.name.endswith("_preview.jpg") for p in sheets)


def test_a_view_with_no_accepted_rung_shows_its_first_rung_as_rejected(tmp_path):
    from wenart.polish.sheets import chosen_attempt
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps(gate=Phase3Gate({"default": [0.0, 0.0001]}))
    m = run_polish(out, "run", deps=deps, all_rungs=True)
    v = view_of(m, "cam_a")
    assert v["final"] == "cycles" and [a["k"] for a in v["attempts"]] == [1, 2, 3]
    rec, label = chosen_attempt(v)
    assert rec["k"] == 1 and label.startswith("REJECTED")


def test_report_has_the_phase3_section_and_the_negative_list(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    m = run_polish(out, "run", deps=deps)
    text = (out / "polish" / "polish_report.md").read_text(encoding="utf-8")
    assert "## Phase 3 (building-shell gate)" in text and "ladder_phase3" in text
    assert "Negative list" in text and "cartoon" in text
    assert "phase3_structure_gate" not in text and "old calibration said `not_validated`" in text
    off = run_polish(exterior_project(tmp_path / "off"), "run", deps=phase3_deps()[0], phase3=False)
    assert "Phase 3" not in (tmp_path / "off" / "outputs" / "toy" / "polish" / "polish_report.md").read_text(encoding="utf-8")


def test_reused_attempts_are_decided_again_with_the_limits_of_their_mode(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps(gate=Phase3Gate({"default": [0.0, 1e9]}))
    run_polish(out, "run", deps=deps)
    calls = len(backend.calls)
    asked = []
    gate2 = Phase3Gate({"default": [0.0, 1e9]})
    gate2.thresholds_for = lambda metrics: (asked.append(metrics.get("structure_region", {}).get("mode")) or gate2.thresholds)
    deps2, backend2, _ = phase3_deps(gate=gate2)
    m = run_polish(out, "run", deps=deps2)
    assert not backend2.calls and calls > 0                  # every attempt reused
    assert asked and set(asked) == {"walls_and_openings"}
    assert validate_manifest(m) == []


def test_views_exterior_takes_the_exterior_cameras_only(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    m = run_polish(out, "run", deps=deps, views="exterior")
    assert [v["camera"] for v in m["views"]] == ["cam_c"]
    plain = make_project(tmp_path / "plain")
    with pytest.raises(Exception, match="no exterior camera"):
        run_polish(plain, "run", deps=phase3_deps()[0], views="exterior")


# --------------------------------------------------------------------------
# Review pass 1: the exterior hold, the presumed-bad probe, the sweep grid, the written control
# --------------------------------------------------------------------------

def flat_exterior_project(tmp_path, monkeypatch):
    """The toy project whose exterior view cam_c shows nothing the region can hold (a floor-only pass: region < 1 %)."""
    import test_polish_run as R
    real = R.passes

    def passes(camera):
        rgb, index, depth, normal = real(camera)
        if camera == "cam_c":
            index = np.zeros_like(index)
            depth = np.full_like(depth, 4000)
            normal = np.zeros_like(normal)
            normal[:] = [0, 0, 1]
        return rgb, index, depth, normal

    monkeypatch.setattr(R, "passes", passes)
    return exterior_project(tmp_path)


def test_an_exterior_view_with_a_region_under_min_share_keeps_the_old_hold(tmp_path, monkeypatch):
    out = flat_exterior_project(tmp_path, monkeypatch)
    deps, backend, gate = phase3_deps()
    m = run_polish(out, "run", deps=deps)
    ext = view_of(m, "cam_c")
    assert (ext["final"], ext["reason"]) == ("cycles", "gate") and not ext["attempts"]
    assert ext["structure_region"]["mode"] == "whole_image" and ext["structure_region"]["region_share"] < 0.01
    eg = m["exterior_gate"]
    assert eg["held"] == ["cam_c"] and eg["legacy"]["decision"] == "not_validated"
    assert eg["held_reasons"]["cam_c"] == ("phase 3: region under min_share, the whole-image gate is not validated on "
                                           "exteriors")
    assert any("phase 3: region under min_share" in n for n in ext["notes"])
    assert any("cam_c" in w and "min_share" in w for w in m["warnings"])      # the fallback is a run warning
    assert "cam_c" not in {c for c in backend.calls and gate.compared}       # no polish of the view was gated
    assert view_of(m, "cam_a")["final"] == "polished"                        # the rooms are not touched
    text = (out / "polish" / "polish_report.md").read_text(encoding="utf-8")
    assert "| reason |" in text and "region share" in text and "kept Cycles (phase 3: region under min_share" in text


def test_the_presumed_bad_probe_is_rejected_then_the_exterior_ladder_runs(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    m = run_polish(out, "run", deps=deps)
    ext = view_of(m, "cam_c")
    probes = [r for r in ext["attempts"] if r["role"] == "presumed_bad"]
    assert len(probes) == 1 and probes[0]["control"] is None and probes[0]["strength"] == 0.75
    assert probes[0]["gate"]["decision"] == "reject"
    assert ext["phase3_probe"]["discriminates"] is True and ext["phase3_probe"]["decision"] == "reject"
    assert ext["final"] == "polished" and ext["final_attempt"] == 1
    assert "phase3_probe" in view_of(m, "cam_c") and view_of(m, "cam_a").get("phase3_probe") is None   # exteriors only
    assert not any(r["role"] == "presumed_bad" for r in view_of(m, "cam_a")["attempts"])
    assert validate_manifest(m) == []


def test_a_probe_the_gate_accepts_holds_the_exterior_view(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps(gate=Phase3Gate({"default": [0.0, 1e9]}))      # a gate that accepts everything
    m = run_polish(out, "run", deps=deps)
    ext = view_of(m, "cam_c")
    assert ext["phase3_probe"]["discriminates"] is False
    assert (ext["final"], ext["reason"], ext["final_attempt"]) == ("cycles", "gate", None)
    assert any("phase3_gate_not_discriminating" in n for n in ext["notes"])
    assert any("phase3_gate_not_discriminating" in w for w in m["warnings"])
    assert [r["role"] for r in ext["attempts"]] == ["presumed_bad"]                  # the ladder did not run
    assert view_of(m, "cam_a")["final"] == "polished"
    text = (out / "polish" / "polish_report.md").read_text(encoding="utf-8")
    assert "gate not discriminating" in text and "A/B material, not finals" in text
    allr = run_polish(exterior_project(tmp_path / "all"), "run", deps=phase3_deps(gate=Phase3Gate(
        {"default": [0.0, 1e9]}))[0], all_rungs=True)
    ext = view_of(allr, "cam_c")
    assert [r["k"] for r in ext["attempts"] if r["role"] == "ladder"] == [1, 2, 3]     # the A/B still gets every rung
    assert (ext["final"], ext["reason"]) == ("cycles", "gate")


def test_the_probe_can_be_switched_off(tmp_path):
    out = exterior_project(tmp_path)
    cfg = PC.load_config()
    cfg["phase3"] = {**cfg["phase3"], "probe": {"enabled": False}}
    deps, backend, gate = phase3_deps(gate=Phase3Gate({"default": [0.0, 1e9]}))
    m = run_polish(out, "run", deps=deps, cfg=cfg)
    ext = view_of(m, "cam_c")
    assert ext["phase3_probe"] is None and ext["final"] == "polished"
    assert not any(r["role"] == "presumed_bad" for r in ext["attempts"])


def test_the_written_geometry_control_is_cut_to_the_building(tmp_path):
    from wenart import views as V
    from wenart.polish import controls as CT
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    run_polish(out, "run", deps=deps)
    import test_polish_run as R
    for cam in ("cam_a", "cam_c"):
        rgb, index, depth, normal = R.passes(cam)
        full = CT.make_control("geometry", rgb, index, depth, V.encode_normal(normal, V.normal_hit(normal)))
        cut = V.read_rgb(out / "polish" / f"{cam}_control_geometry.png")
        assert (cut > 0).sum() < (full > 0).sum(), cam                         # the furniture edges are gone from the file
        assert (cut > 0).sum() > 0


def test_a_sweep_with_the_phase3_grid_is_decided_by_the_region_gate(tmp_path):
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps()
    m = run_polish(out, "sweep", deps=deps, grid_name="phase3")
    assert gate.configured and m["phase3"]["on"] is True and m["phase3"]["ladder"] == "grid:phase3"
    assert all(v["attempts"][0]["gate"]["metrics"]["structure_region"]["mode"] == "walls_and_openings" for v in m["views"])
    deps2, backend2, gate2 = phase3_deps()
    m2 = run_polish(exterior_project(tmp_path / "plain"), "sweep", deps=deps2)       # the default grid keeps the whole image
    assert not gate2.configured and m2["phase3"]["on"] is False


def test_a_bad_switch_value_is_an_error_not_a_silent_default(tmp_path, monkeypatch):
    from wenart.polish.runner import PolishError
    monkeypatch.setenv(PC.PHASE3_ENV, "maybe")
    with pytest.raises(PolishError, match="phase 3 switch"):
        PolishRun(exterior_project(tmp_path), "run", deps=phase3_deps()[0])


def test_a_config_without_the_phase3_ladder_runs_the_old_ladder_and_says_so(tmp_path):
    cfg = PC.load_config()
    cfg.pop("ladder_phase3")
    deps, backend, gate = phase3_deps()
    m = run_polish(exterior_project(tmp_path), "run", deps=deps, cfg=cfg)
    assert m["phase3"]["on"] is False and any("ladder_phase3" in w for w in m["warnings"])


def test_a_probe_that_could_not_be_judged_warns_and_holds_the_view_unless_all_rungs(tmp_path):
    """Review pass 2, finding 4: no verdict on the presumed-bad polish is no proof that the gate discriminates."""
    class NoProbeBackend(ProbeBackend):
        def generate(self, image, control, **kw):
            if control is None:
                raise RuntimeError("probe generation failed")
            return super().generate(image, control, **kw)

    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps(backend=NoProbeBackend())
    m = run_polish(out, "run", deps=deps)
    ext = view_of(m, "cam_c")
    assert ext["phase3_probe"]["discriminates"] is None and ext["phase3_probe"]["error"]
    assert (ext["final"], ext["reason"], ext["final_attempt"]) == ("cycles", "gate", None)
    assert [r["role"] for r in ext["attempts"]] == ["presumed_bad"]
    assert any("phase3_probe_not_judged" in n for n in ext["notes"])
    assert any("phase3_probe_not_judged" in w for w in m["warnings"])
    assert view_of(m, "cam_a")["final"] == "polished"
    allr_out = exterior_project(tmp_path / "all")
    allr = run_polish(allr_out, "run", deps=phase3_deps(backend=NoProbeBackend())[0], all_rungs=True)
    ext = view_of(allr, "cam_c")
    assert [r["k"] for r in ext["attempts"] if r["role"] == "ladder"] == [1, 2, 3]   # the A/B still gets every rung
    assert ext["final"] == "polished" and any("phase3_probe_not_judged" in w for w in allr["warnings"])
    # the sheet follows the final: a polished final is not "HELD" (review pass 3, finding 2)
    from wenart.polish.sheets import chosen_attempt, held, sheet_for
    rec, label = chosen_attempt(ext)
    assert rec["k"] == ext["final_attempt"] and label.startswith(f"polished a{rec['k']} (probe a")
    assert "not judged" in label and "HELD" not in label and not held(ext)
    assert sheet_for(allr_out / "polish", ext) is not None
    held_view = {**ext, "final": "cycles", "final_attempt": None}                      # the same view, if it had been held
    assert held(held_view) and chosen_attempt(held_view)[1].startswith("HELD: probe a")


def test_ab_sheet_of_a_view_the_probe_held_never_shows_the_probe_as_the_polish(tmp_path):
    """Review pass 2, finding 2: the probe image is in the view's attempts; the sheet must not call it the polish."""
    from PIL import Image
    from wenart.polish.sheets import attempt_line, chosen_attempt, sheet_for, write_sheets
    out = exterior_project(tmp_path)
    deps, backend, gate = phase3_deps(gate=Phase3Gate({"default": [0.0, 1e9]}))        # accepts the probe
    deps.debug_writer = overlay_writer
    m = run_polish(out, "run", deps=deps)
    ext = view_of(m, "cam_c")
    probe_rec = next(r for r in ext["attempts"] if r["role"] == "presumed_bad")
    assert probe_rec["gate"]["decision"] == "accept" and ext["final"] == "cycles"
    rec, label = chosen_attempt(ext)
    assert rec is None and label.startswith("HELD: gate not discriminating") and f"a{probe_rec['k']}" in label
    assert "PROBE" in attempt_line(probe_rec) and "presumed bad" in attempt_line(probe_rec)
    sheets = write_sheets(out / "polish" / "polish_manifest.json")
    assert "cam_c_ab_preview.jpg" in [p.name for p in sheets]
    img = sheet_for(out / "polish", ext)
    assert img is not None and img.shape[1] == 3 * 640
    # the middle panel is the Cycles render, not the probe image
    cycles = np.asarray(Image.open(out / "renders" / "cam_c.png").convert("RGB").resize((640, 640 * H // W)))
    assert np.abs(img[24:24 + cycles.shape[0], 640:1280].astype(float) - cycles.astype(float)).mean() < 2.0
    # a view the probe did not hold shows its final rung, not the probe
    deps2, _b, _g = phase3_deps()
    m2 = run_polish(exterior_project(tmp_path / "ok"), "run", deps=deps2)
    rec2, label2 = chosen_attempt(view_of(m2, "cam_c"))
    assert rec2["role"] == "ladder" and label2 == "polished a1"
    # with every rung made, the held view shows its first rung, labelled as not final
    allr = run_polish(exterior_project(tmp_path / "all"), "run", all_rungs=True,
                      deps=phase3_deps(gate=Phase3Gate({"default": [0.0, 1e9]}))[0])
    rec3, label3 = chosen_attempt(view_of(allr, "cam_c"))
    assert rec3["role"] == "ladder" and label3.startswith("HELD: gate not discriminating") and "not final" in label3


def test_the_probe_is_counted_in_the_polish_time_estimate():
    """Review pass 2, finding 3: one more generation per exterior view in the scheduler's estimate."""
    from types import SimpleNamespace
    from wenart.run import scheduler as SC
    from wenart.run import stages as ST
    assert ST.est_polish(10) == 10 * ST.EST_POLISH_PER_VIEW_S
    assert ST.est_polish(10, 6) == 10 * ST.EST_POLISH_PER_VIEW_S + 6 * ST.EST_PROBE_PER_VIEW_S
    assert ST.EST_PROBE_PER_VIEW_S >= ST.EST_POLISH_PER_VIEW_S
    assert ST.EST_PROBE_PER_VIEW_S == 45.0            # review pass 3: 6 forwards + the gate, docs/milestone5.md line 739 (35 s an attempt)
    o = SC.Orchestrator.__new__(SC.Orchestrator)
    asked = []
    o.can_start = lambda seconds: asked.append(seconds) or False
    o.not_started = lambda pr, stage: None
    o.probe_views = lambda pr: 6
    SC.Orchestrator.stage_polish(o, SimpleNamespace(views=10))
    assert asked == [ST.est_polish(10, 6)]
