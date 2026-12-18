"""CPU tests of the first look 1A (Milestone 16): the ladder, the prompt, the view list, the volume inventory, the view
rule (passes or render), the gate for a view without passes, the run with fakes (fail fast, measured only, interleaved order,
deadline) and the sheets."""
import json
import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from test_gate import FakeModels
from test_polish_run import FakeBackend, FakeGate, H, W, make_project
from wenart import views as V
from wenart.polish import config as PC
from wenart.polish import first_look as FL
from wenart.polish import prompt as PR
from wenart.polish import schedule as S
from wenart.polish.__main__ import main, run_first_look
from wenart.polish.first_look_sheets import caption, find_folder, write_first_look_sheets
from wenart.polish.runner import PolishError, PolishRun

REPO = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------
# Ladder and config
# --------------------------------------------------------------------------

def test_first_look_ladder_rungs_and_forwards():
    cfg = PC.load_config()
    rungs = PC.first_look_ladder(cfg)
    assert [(r["strength"], r["control"], r["scale"], r["size"]) for r in rungs] == [
        (1.0, "geometry", 1.0, "native"), (1.0, "depth", 1.0, "native"), (0.875, "geometry", 1.0, "native"),
        (0.875, "depth", 1.0, "native"), (0.75, "geometry", 1.0, "native"), (0.75, "depth", 1.0, "native")]
    assert [len(S.sigma_tail(8, r["strength"])) for r in rungs] == [8, 8, 7, 7, 6, 6]
    assert S.schedule(8, 1.0)["sigma0"] == 1.0                 # pure noise: the render only reaches the picture by control


def test_extra_rung_is_optional_and_in_the_trained_range():
    cfg = PC.load_config()
    assert len(PC.first_look_ladder(cfg)) == 6
    full = PC.first_look_ladder(cfg, extra_rung=True)
    assert len(full) == 7 and (full[-1]["strength"], full[-1]["control"], full[-1]["size"]) == (1.0, "depth", "1536x864")


def test_other_ladders_are_unchanged(monkeypatch):
    cfg = PC.load_config()
    monkeypatch.delenv(PC.LADDER_ENV, raising=False)
    assert [r["strength"] for r in PC.ladder(cfg, True)] == [0.75, 0.625, 0.5]
    assert [r["strength"] for r in PC.ladder(cfg, False)] == [0.375, 0.25, 0.125]
    assert PC.ladder_name(cfg) is None and PC.ladder_name(cfg, "phase3") is None
    assert PC.ladder_name(cfg, "first_look") == "first_look"
    monkeypatch.setenv(PC.LADDER_ENV, "first_look")
    assert PC.ladder_name(cfg) == "first_look"
    with pytest.raises(ValueError):
        PC.ladder_name(cfg, "nonsense")


def test_gated_run_refuses_the_first_look_ladder(tmp_path, monkeypatch):
    out = make_project(tmp_path)
    monkeypatch.setenv(PC.LADDER_ENV, "first_look")
    with pytest.raises(PolishError, match="first_look"):
        PolishRun(out, "run")


# --------------------------------------------------------------------------
# Prompt
# --------------------------------------------------------------------------

def _scene(project="real13"):
    return json.loads((REPO / "results" / "baseline" / "latest" / "renders" / project / "scene_manifest.json").read_text())


def test_photo_prompts_keep_style_words_and_ask_for_photography():
    s = _scene("real13")
    cam = next(c for c in s["cameras"] if c["name"] == "ext_1")
    info = PR.build_exterior_prompt(s["style_profile"], s.get("exterior_looks"), cam["lens_mm"], cam["view"], photo=True)
    p = info["prompt"]
    assert "architecture photographer" in p and "full-frame" in p and "natural daylight" in p
    assert "real planting" in p and "street" in p and "sky" in p and "35 mm lens" in p
    assert info["photo"] is True and "facade" in p and info["family"] in p
    plain = PR.build_exterior_prompt(s["style_profile"], s.get("exterior_looks"), cam["lens_mm"], cam["view"])
    assert "photo" not in plain and plain["prompt"] != p
    inner = PR.build_prompt(_scene("real10")["style_profile"], "living", ["sofa"], 18.0, photo=True)
    assert inner["prompt"].startswith("Interiors-magazine photograph of a living room")
    assert "natural window light" in inner["prompt"] and "fabrics" in inner["prompt"] and "18 mm lens" in inner["prompt"]
    assert PR.build_prompt(_scene("real10")["style_profile"], "living", ["sofa"], 18.0)["prompt"] == \
        PR.build_prompt(_scene("real10")["style_profile"], "living", ["sofa"], 18.0, photo=False)["prompt"]


# --------------------------------------------------------------------------
# View list, rungs, inventory
# --------------------------------------------------------------------------

def test_view_list_interleave_and_rungs():
    specs = FL.parse_view_list("real13:ext_1,ext_2,ext_3 real19:ext_1;real10:cam_r_L-1_salon_2 real13:ext_1")
    assert [s.tag for s in specs] == ["real13__ext_1", "real13__ext_2", "real13__ext_3", "real19__ext_1",
                                      "real10__cam_r_L-1_salon_2"]
    assert [s.tag for s in FL.interleave(specs)] == ["real13__ext_1", "real19__ext_1", "real10__cam_r_L-1_salon_2",
                                                     "real13__ext_2", "real13__ext_3"]
    for bad in ("", "real13", "real13:", "../x:ext_1", "real13:a/b"):
        with pytest.raises(ValueError):
            FL.parse_view_list(bad)
    assert len(FL.parse_view_list(FL.DEFAULT_VIEW_LIST)) == 15
    rungs = PC.first_look_ladder(PC.load_config())
    assert [k for k, _ in FL.select_rungs(rungs, None)] == [1, 2, 3, 4, 5, 6]
    assert [k for k, _ in FL.select_rungs(rungs, "5, 1")] == [1, 5]
    with pytest.raises(ValueError):
        FL.select_rungs(rungs, "7")


def test_inventory_counts_files_and_cameras(tmp_path):
    make_project(tmp_path)
    (tmp_path / "outputs" / "empty").mkdir()
    (tmp_path / "outputs" / "_first_look").mkdir()
    inv = FL.inventory(tmp_path / "outputs")
    assert sorted(inv["projects"]) == ["empty", "toy"]            # folders starting with _ are not projects
    toy = inv["projects"]["toy"]
    assert toy["cameras"] == ["cam_a", "cam_b", "cam_c", "cam_old"]
    assert toy["counts"] == {"png": 3, "depth_mm": 3, "index": 3, "normal": 3}
    assert toy["newest"]["png"] and toy["scene_manifest"] and toy["building_final"]
    assert inv["projects"]["empty"]["cameras"] is None and inv["projects"]["empty"]["counts"]["png"] == 0


# --------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------

def test_long_edges_drops_short_lines_and_pseudo_depth_orders_by_disparity():
    c = np.zeros((40, 80), bool)
    c[5, 5:60] = True                 # a long line
    c[20, 10:15] = True               # a short one
    out = FL.long_edges(c, 20)
    assert out[5, 5:60].all() and not out[20].any()
    disp = np.tile(np.linspace(0, 1, 50, dtype=np.float32), (30, 1))
    z = FL.pseudo_depth_mm(disp)
    assert z.dtype == np.uint16 and (np.diff(z[0].astype(int)) <= 0).all() and z[0, 0] > z[0, -1] > 0


def test_kept_lines_reads_global_and_lowest_region():
    m = {"edges": {"global": 0.91, "regions": {"struct:walls": 0.88, "win_1": 0.97}, "ref_px": {"global": 500}},
         "structure_region": {"mode": "walls_and_openings"}}
    kl = FL.kept_lines(m)
    assert kl["edges_global"] == 0.91 and kl["edges_region_min"] == 0.88 and kl["edges_region_min_id"] == "struct:walls"
    assert kl["edges_ref_px"] == 500 and kl["mode"] == "walls_and_openings"
    assert FL.kept_lines(None)["edges_global"] is None


# --------------------------------------------------------------------------
# The gate for a view without passes
# --------------------------------------------------------------------------

def _line_image(w=480, h=270):
    img = np.full((h, w, 3), 200, np.uint8)
    cv2.rectangle(img, (60, 50), (420, 220), (40, 40, 40), 3)
    cv2.line(img, (60, 130), (420, 130), (40, 40, 40), 3)
    return img


def test_render_gate_measures_the_renders_own_lines(tmp_path):
    img = _line_image()
    vdir = tmp_path / "v"
    vdir.mkdir()
    h, w = img.shape[:2]
    V.write_png_rgb(vdir / "c.png", img)
    V.write_png16(vdir / "c_index.png", np.zeros((h, w), np.uint16))
    V.write_png16(vdir / "c_depth_mm.png", FL.pseudo_depth_mm(np.random.default_rng(0).random((h, w))))
    flat = np.zeros((h, w, 3)); flat[:] = (0, -1, 0)
    V.write_png_rgb(vdir / "c_normal.png", V.encode_normal(flat, np.ones((h, w), bool)))
    view = V.View(camera="c", room_id=None, level_id=None, size=(w, h), png=vdir / "c.png", index=vdir / "c_index.png",
                  depth_mm=vdir / "c_depth_mm.png", normal=vdir / "c_normal.png", render_key="t")
    gate = FL._gate_class()(models=FakeModels(), device="cpu")
    ref = gate.prepare(view, img)
    assert ref.render_edges and int(ref.edges.sum()) > 300
    same = gate.compare(ref, img)
    assert same["metrics"]["edges"]["global"] == 1.0
    blank = gate.compare(ref, np.full_like(img, 200))
    assert blank["metrics"]["edges"]["global"] < 0.2
    assert FL.kept_lines(same["metrics"])["edges_global"] == 1.0


# --------------------------------------------------------------------------
# The view rule
# --------------------------------------------------------------------------

def _fake_depth(rgb):
    h, w = rgb.shape[:2]
    return np.tile(np.linspace(0.0, 1.0, w, dtype=np.float32), (h, 1))


def _repo_with_committed(tmp_path, project="ghost", camera="ext_1", w=W, h=H):
    repo = tmp_path / "repo"
    base = repo / "results" / "baseline" / "latest"
    (base / "renders" / project).mkdir(parents=True)
    (base / "final" / project).mkdir(parents=True)
    scene = {"project": project, "style_profile": _scene("real13")["style_profile"],
             "exterior_looks": _scene("real13").get("exterior_looks"),
             "cameras": [{"name": camera, "kind": "exterior", "lens_mm": 35.0, "view": "corner"}]}
    (base / "renders" / project / "scene_manifest.json").write_text(json.dumps(scene), encoding="utf-8")
    (base / "renders" / project / "render_manifest.json").write_text(
        json.dumps({"renders": [{"camera": camera, "resolution": [w, h]}]}), encoding="utf-8")
    from PIL import Image
    Image.fromarray(np.full((h, w, 3), 120, np.uint8)).save(base / "final" / project / f"{camera}_final_preview.jpg")
    return repo


def test_resolve_view_passes_from_manifest_files_and_render_fallback(tmp_path):
    out = make_project(tmp_path)
    outputs = tmp_path / "outputs"
    repo = _repo_with_committed(tmp_path)
    fl_cfg = PC.load_config()["first_look"]
    ctx = FL.load_context("toy", outputs, repo)
    r = FL.resolve_view(ctx, "cam_a", tmp_path / "work", repo, None, fl_cfg)
    assert (r.controls_from, r.render_source) == ("passes", "volume_manifest")
    # Not in the manifest any more, but the files are there: built from the files.
    mpath = out / "renders" / "render_manifest.json"
    m = json.loads(mpath.read_text()); m["renders"] = [e for e in m["renders"] if e["camera"] != "cam_b"]
    mpath.write_text(json.dumps(m))
    ctx = FL.load_context("toy", outputs, repo)
    r = FL.resolve_view(ctx, "cam_b", tmp_path / "work", repo, None, fl_cfg)
    assert (r.controls_from, r.render_source) == ("passes", "volume_files") and r.view.index_stats
    # Passes gone (index deleted): the volume PNG is the render, controls from the render.
    (out / "renders" / "cam_c_index.png").unlink()
    ctx = FL.load_context("toy", outputs, repo)
    r = FL.resolve_view(ctx, "cam_c", tmp_path / "work", repo, _fake_depth, fl_cfg)
    assert (r.controls_from, r.render_source) == ("render", "volume_png")
    assert r.view.read_depth_mm().shape == (H, W) and not r.view.read_index().any()
    # No project folder at all: the committed preview JPEG.
    ctx = FL.load_context("ghost", outputs, repo)
    r = FL.resolve_view(ctx, "ext_1", tmp_path / "work", repo, _fake_depth, fl_cfg)
    assert (r.controls_from, r.render_source) == ("render", "committed_jpg") and r.view.size == (W, H)
    with pytest.raises(FL.FirstLookError):
        FL.resolve_view(ctx, "ext_9", tmp_path / "work", repo, _fake_depth, fl_cfg)
    with pytest.raises(FL.FirstLookError):                      # a render without passes needs a depth model
        FL.resolve_view(ctx, "ext_1", tmp_path / "work", repo, None, fl_cfg)


# --------------------------------------------------------------------------
# The run with fakes
# --------------------------------------------------------------------------

def _deps(backend=None, gate=None, render_gate=None, clock=None, logs=None):
    backend = backend or FakeBackend()
    gate = gate or FakeGate()
    render_gate = render_gate or FakeGate()
    d = FL.Deps(backend_factory=lambda cfg, device: backend, gates_factory=lambda device: (gate, render_gate),
                depth_fn=_fake_depth, log=(logs.append if logs is not None else (lambda s: None)))
    if clock:
        d.clock = clock
    return d, backend, gate, render_gate


def _run(tmp_path, specs, **kw):
    make_project(tmp_path)
    repo = _repo_with_committed(tmp_path, "ghost", "ext_1")
    deps = kw.pop("deps", None) or _deps()[0]
    return FL.FirstLookRun(FL.parse_view_list(specs), outputs_root=tmp_path / "outputs", repo_root=repo,
                           out_dir=tmp_path / "fl", cfg=PC.load_config(), device="cpu", deps=deps, **kw)


def test_run_makes_every_rung_measures_only_and_writes_results(tmp_path):
    deps, backend, gate, rgate = _deps()
    run = _run(tmp_path, "toy:cam_a,cam_c ghost:ext_1", deps=deps)
    m = run.execute()
    assert m["decision"] == "measured_only" and m["final"] is None and not m["incomplete"] and not m["aborted"]
    assert [v["camera"] for v in m["views"]] == ["cam_a", "ext_1", "cam_c"]        # interleaved over the projects
    assert len(backend.ready) == 1 and len(backend.ready[0]) == 3                   # the models are loaded once, all prompts
    toy, ghost = m["views"][0], m["views"][1]
    assert (toy["controls_from"], ghost["controls_from"]) == ("passes", "render")
    assert ghost["controls"]["geometry"]["used"] == "canny_of_render" and ghost["controls"]["depth"]["used"] == "pseudo_depth_of_render"
    assert toy["controls"]["geometry"]["used"] == "geometry_passes"
    assert [(a["strength"], a["control"], a["forwards"]) for a in toy["attempts"]] == [
        (1.0, "geometry", 8), (1.0, "depth", 8), (0.875, "geometry", 7), (0.875, "depth", 7), (0.75, "geometry", 6),
        (0.75, "depth", 6)]
    assert all(a["gate"]["measured_only"] and a["png"] and a["preview"] and not a["error"] for a in toy["attempts"])
    assert all("final" not in a and a["panes_restored"] is False for a in toy["attempts"])
    assert [c["strength"] for c in backend.calls[:2]] == [1.0, 1.0]
    assert len(gate.compared) == 12 and len(rgate.compared) == 6                     # passes gate / render gate
    assert "photograph" in toy["prompt"] or "Interiors-magazine" in toy["prompt"]
    folder = tmp_path / "fl"
    for name in (FL.MANIFEST_NAME, FL.INVENTORY_NAME, FL.FIRST_RUNG_NAME, "toy__cam_a_cycles_preview.jpg",
                 "toy__cam_a_a1_preview.jpg", "ghost__ext_1_control_depth_preview.jpg", "toy__cam_a_a1.png"):
        assert (folder / name).is_file(), name
    assert json.loads((folder / FL.INVENTORY_NAME).read_text())["projects"]["toy"]["counts"]["png"] == 3
    # Full-size rung JPEGs (quality 95) and, for a passes view, the render, the passes and the scene manifest.
    from PIL import Image
    with Image.open(folder / "toy__cam_a_a1_full.jpg") as im:
        assert im.size == (W, H) and im.format == "JPEG"
        assert im.info.get("progressive") is None
    assert toy["attempts"][0]["full_jpg"] == "toy__cam_a_a1_full.jpg"
    passes = folder / "toy" / "passes"
    assert sorted(f.name for f in passes.iterdir()) == [
        "cam_a.png", "cam_a_depth_mm.png", "cam_a_index.png", "cam_a_normal.png", "cam_c.png", "cam_c_depth_mm.png",
        "cam_c_index.png", "cam_c_normal.png", "scene_manifest.json"]
    assert (passes / "cam_a.png").read_bytes() == (tmp_path / "outputs" / "toy" / "renders" / "cam_a.png").read_bytes()
    assert json.loads((passes / "scene_manifest.json").read_text())["project"] == "toy"
    assert not (folder / "ghost").exists() and "passes_copy" not in ghost
    assert json.loads((folder / FL.MANIFEST_NAME).read_text())["decision"] == "measured_only"


def test_copy_passes_can_be_switched_off(tmp_path):
    run = _run(tmp_path, "toy:cam_a", rungs="1", copy_passes=False)
    m = run.execute()
    assert not (tmp_path / "fl" / "toy").exists() and "passes_copy" not in m["views"][0]
    assert (tmp_path / "fl" / "toy__cam_a_a1_full.jpg").is_file()


def test_first_rung_failure_stops_the_run_before_the_other_views(tmp_path):
    deps, backend, gate, rgate = _deps(backend=FakeBackend(fail_strengths=(1.0,)))
    run = _run(tmp_path, "toy:cam_a,cam_b ghost:ext_1", deps=deps)
    m = run.execute()
    assert m["aborted"] and "first rung failed" in m["aborted"]
    assert len(m["views"]) == 1 and len(m["views"][0]["attempts"]) == 1 and len(backend.calls) == 1
    assert not (tmp_path / "fl" / FL.FIRST_RUNG_NAME).exists()
    assert FL.has_errors(m)


def test_first_rung_is_written_before_the_rest_and_rung_filter_and_extra_rung(tmp_path):
    deps, backend, gate, rgate = _deps()
    run = _run(tmp_path, "toy:cam_a", deps=deps, rungs="1,7", extra_rung=True)
    m = run.execute()
    atts = m["views"][0]["attempts"]
    assert [a["k"] for a in atts] == [1, 7] and atts[1]["size"] == "1536x864" and atts[1]["control"] == "depth"
    first = json.loads((tmp_path / "fl" / FL.FIRST_RUNG_NAME).read_text())
    assert first["rung"] == 1 and first["view"] == "toy__cam_a"
    assert backend.calls[1]["shape"] == (864, 1536, 3)


def test_deadline_cuts_after_the_first_view_and_says_so(tmp_path):
    now = [100.0]

    def clock():
        return now[0]

    deps, backend, gate, rgate = _deps(clock=clock)
    orig = backend.generate

    def gen(*a, **k):
        r = orig(*a, **k)
        if len(backend.calls) == 6:
            now[0] = 1000.0               # the deadline passes after the first view's last rung
        return r
    backend.generate = gen
    run = _run(tmp_path, "toy:cam_a,cam_b ghost:ext_1", deps=deps, deadline=500.0)
    m = run.execute()
    assert m["incomplete"] and len(m["views"]) == 1 and len(m["views"][0]["attempts"]) == 6
    assert any("deadline" in w for w in m["warnings"])
    assert not FL.has_errors(m)


def test_view_without_any_image_is_recorded_and_the_next_view_goes_first(tmp_path):
    deps, backend, gate, rgate = _deps()
    run = _run(tmp_path, "ghost:ext_9,ext_1 toy:cam_a", deps=deps, rungs="1")
    m = run.execute()
    bad = next(v for v in m["views"] if v["camera"] == "ext_9")
    assert bad["error"] and not bad["attempts"]
    assert any(v["camera"] == "ext_1" and v["attempts"] for v in m["views"]) and not m["aborted"]
    assert FL.has_errors(m)


def test_cli_inventory_only_and_bad_view_list(tmp_path, capsys):
    make_project(tmp_path)
    assert main(["first_look", "--inventory-only", "--outputs", str(tmp_path / "outputs")]) == 0
    assert (tmp_path / "outputs" / "_first_look" / "first_look" / FL.INVENTORY_NAME).is_file()
    assert main(["first_look", "--outputs", str(tmp_path / "outputs"), "--view-list", "real13"]) == 2
    assert main(["first_look", "--outputs", str(tmp_path / "outputs"), "--ladder", "nonsense"]) == 2


def test_cli_runs_the_job_environment(tmp_path, monkeypatch):
    make_project(tmp_path)
    repo = _repo_with_committed(tmp_path)
    deps, backend, gate, rgate = _deps()
    monkeypatch.setenv("POLISH_VIEW_LIST", "toy:cam_a ghost:ext_1")
    monkeypatch.setenv("POLISH_RUNGS", "1,2")
    monkeypatch.setenv("WENART_POLISH_LADDER", "first_look")
    monkeypatch.setattr(V, "REPO_ROOT", repo)
    rc = main(["first_look", "--outputs", str(tmp_path / "outputs"), "--out", str(tmp_path / "fl"), "--device", "cpu"],
              deps=deps)
    assert rc == 0
    m = json.loads((tmp_path / "fl" / FL.MANIFEST_NAME).read_text())
    assert [len(v["attempts"]) for v in m["views"]] == [2, 2]


# --------------------------------------------------------------------------
# Sheets
# --------------------------------------------------------------------------

def test_sheets_one_jpeg_per_view_from_a_results_folder(tmp_path):
    deps, *_ = _deps()
    run = _run(tmp_path, "toy:cam_a ghost:ext_1", deps=deps, rungs="1,2,3,4")
    run.execute()
    results = tmp_path / "results"
    (results / "first_look").mkdir(parents=True)
    for f in (tmp_path / "fl").glob("*"):
        if f.suffix in (".jpg", ".json"):
            (results / "first_look" / f.name).write_bytes(f.read_bytes())
    assert find_folder(results) == results / "first_look"
    written = write_first_look_sheets(results, tmp_path / "sheets")
    assert sorted(p.name for p in written) == ["ghost__ext_1_first_look.jpg", "toy__cam_a_first_look.jpg"]
    from PIL import Image
    with Image.open(written[0]) as im:
        assert im.width == 3 * 640 and im.height > 400
    assert main(["first_look_sheets", "--results", str(results), "--out", str(tmp_path / "s2")]) == 0
    assert main(["first_look_sheets", "--results", str(tmp_path / "nothing"), "--out", str(tmp_path / "s3")]) == 2


def test_caption_names_strength_control_and_kept_lines():
    a = {"k": 2, "strength": 1.0, "control": "depth", "size": "native", "gate": {"x": 1},
         "kept_lines": {"edges_global": 0.873, "edges_region_min": 0.81, "edges_region_min_id": "struct:walls"}}
    assert caption(a) == ["a2  strength 1.0  depth", "kept lines 87%, region 81% (walls)"]
    assert caption({"k": 3, "strength": 0.75, "control": "geometry", "error": "boom"})[1].startswith("FAILED")
