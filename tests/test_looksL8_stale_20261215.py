"""Looks round L8, cause 1 (15 Dec 2026): a results folder holds only the run's own renders.

Case: real13 / real19 of the run of 15 Dec 2026 listed ext_1, ext_2, ext_7 / ext_1, ext_3, ext_4 under ``dropped_stale``
and their files lay beside today's renders under the same names (byte-identical to the 13 / 14 Dec runs); a sheet showed
them as today's. Rule: the files of a dropped camera move to ``stale/<camera>/`` with a ``stale.json``; the manifest says
where; the contract holds that no dropped camera has a live file; every reader that lists previews by name takes the
manifest's ``renders``.
"""
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from wenart import stale_renders as SR
from wenart.blender import render as R
from wenart.report import metrics13 as M
from wenart.report import sheets13 as S13
from wenart.schema import contracts

ROOT = Path(__file__).resolve().parents[1]
OLD = "04ac45c98856a9ab9c790cadaf8a0cd2773f65e3d46892d0944989a984397aeb"
NEW = "f" * 64


def _write_camera(folder: Path, cam: str, body: bytes) -> list:
    names = [f"{cam}.png"] + [f"{cam}{s}" for s in SR.CAMERA_SUFFIXES]
    for n in names:
        (folder / n).write_bytes(body)
    return names


def _entry(cam: str) -> dict:
    return {"camera": cam, "room_id": None, "level_id": None, "scene_sha256": NEW, "render_key": "k2",
            "png": f"{cam}.png", "preview": f"{cam}_preview.jpg", "exposure": {"ev": 1.0}}


def _folder(tmp_path) -> Path:
    """A renders folder as the pod left it: today's ext_2 and ext_10, a stale ext_1 of the 14 Dec build."""
    out = tmp_path / "renders" / "real13"
    out.mkdir(parents=True)
    _write_camera(out, "ext_2", b"today")
    _write_camera(out, "ext_10", b"today10")
    _write_camera(out, "ext_1", b"14dec")
    manifest = {"schema_version": "0.1", "scene_sha256": NEW,
                "renders": [_entry("ext_2"), _entry("ext_10")],
                "dropped_stale": [{"camera": "ext_1", "scene_sha256": OLD, "render_key": "k1", "files": sorted(
                    p.name for p in SR.camera_files(out, "ext_1")),
                    "reason": "no such camera in the scene (a camera of an earlier build or camera policy)"}],
                "warnings": []}
    (out / "render_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return out


def test_camera_files_do_not_mix_ext_1_with_ext_10(tmp_path):
    out = _folder(tmp_path)
    assert {p.name for p in SR.camera_files(out, "ext_1")} == {"ext_1.png"} | {f"ext_1{s}" for s in SR.CAMERA_SUFFIXES}
    assert not any(p.name.startswith("ext_10") for p in SR.camera_files(out, "ext_1"))


def test_the_suffix_list_is_the_list_the_render_writes(tmp_path):
    fake = SimpleNamespace(fingerprint=NEW, camera_names=set(), args=None)
    run = R.RenderRun(fake, tmp_path / "r", [], [], [])
    written = {p.name for p in run.files("ext_5").values()}
    assert written == {f"ext_5.png"} | {f"ext_5{s}" for s in SR.CAMERA_SUFFIXES}


def test_the_contract_fails_for_a_stale_file_under_a_live_name(tmp_path):
    out = _folder(tmp_path)
    manifest = json.loads((out / "render_manifest.json").read_text(encoding="utf-8"))
    problems = contracts.check_render_stale(manifest, out)
    assert len(problems) == 1 and "ext_1" in problems[0] and "still lie beside the renders" in problems[0]
    # without a folder only the manifest is checked
    assert contracts.check_render_stale(manifest) == []
    manifest["renders"].append(_entry("ext_1"))
    assert any("also a live view" in p for p in contracts.check_render_stale(manifest))


def test_the_render_stage_moves_a_dropped_cameras_files_before_it_renders(tmp_path):
    out = _folder(tmp_path)
    before = {p.name: p.read_bytes() for p in SR.camera_files(out, "ext_1")}
    scene = SimpleNamespace(fingerprint=NEW, camera_names={"ext_2", "ext_10"}, args=None)
    run = R.RenderRun(scene, out, [], [], [])
    # ext_1's files are under stale/ext_1, with their bytes, and a stale.json
    assert SR.camera_files(out, "ext_1") == []
    moved = {p.name: p.read_bytes() for p in (out / "stale" / "ext_1").iterdir() if p.name != "stale.json"}
    assert moved == before
    rec = json.loads((out / "stale" / "ext_1" / "stale.json").read_text(encoding="utf-8"))
    assert rec["camera"] == "ext_1" and rec["scene_sha256"] == OLD and rec["render_key"] == "k1"
    assert "no such camera" in rec["reason"] and sorted(rec["files"]) == sorted(before) and rec["files_modified_utc"]
    # the manifest item says where they went; today's renders stay
    (item,) = run.dropped_stale()
    assert item["camera"] == "ext_1" and item["stale_dir"] == "stale/ext_1" and item["files"] == sorted(before)
    assert len(SR.camera_files(out, "ext_2")) == 8 and len(SR.camera_files(out, "ext_10")) == 8
    # the contract holds on the manifest the stage writes (renders + dropped_stale)
    manifest = {"renders": [_entry("ext_2"), _entry("ext_10")], "dropped_stale": run.dropped_stale()}
    assert contracts.check_render_stale(manifest, out) == []


def test_a_later_run_keeps_the_item_while_the_stale_files_remain(tmp_path):
    out = _folder(tmp_path)
    scene = SimpleNamespace(fingerprint=NEW, camera_names={"ext_2", "ext_10"}, args=None)
    run = R.RenderRun(scene, out, [], [], [])
    # what write_manifest stores: the manifest of this run
    manifest = {"renders": [_entry("ext_2"), _entry("ext_10")], "dropped_stale": run.dropped_stale()}
    (out / "render_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    again = R.RenderRun(scene, out, [], [], [])
    (item,) = again.dropped_stale()
    assert item["camera"] == "ext_1" and item["stale_dir"] == "stale/ext_1" and "ext_1.png" in item["files"]
    assert len(list((out / "stale" / "ext_1").iterdir())) == 9          # 8 files and stale.json: moved once
    for p in (out / "stale" / "ext_1").iterdir():
        p.unlink()
    assert R.RenderRun(scene, out, [], [], []).dropped_stale() == []     # nothing left: no longer listed


def test_a_second_build_of_the_same_camera_gets_its_own_stale_folder(tmp_path):
    out = tmp_path / "r"
    out.mkdir()
    _write_camera(out, "ext_1", b"a")
    one = SR.stash(out, "ext_1", reason="x", scene_sha256="aaa")
    _write_camera(out, "ext_1", b"b")
    two = SR.stash(out, "ext_1", reason="x", scene_sha256="bbb")
    assert one["stale_dir"] == "stale/ext_1" and two["stale_dir"] == "stale/ext_1.2"
    assert (out / "stale" / "ext_1" / "ext_1.png").read_bytes() == b"a"
    assert (out / "stale" / "ext_1.2" / "ext_1.png").read_bytes() == b"b"
    assert SR.stash(out, "ext_1", reason="x", scene_sha256="bbb") is None      # nothing left to move


def test_sweep_moves_the_files_of_an_older_volume_and_writes_the_manifest(tmp_path):
    out = _folder(tmp_path)
    moved = SR.sweep(out)
    assert [m["camera"] for m in moved] == ["ext_1"]
    manifest = json.loads((out / "render_manifest.json").read_text(encoding="utf-8"))
    assert manifest["dropped_stale"][0]["stale_dir"] == "stale/ext_1"
    assert contracts.check_render_stale(manifest, out) == []
    assert SR.sweep(out) == []                                             # idempotent
    # the CLI is the same
    out2 = _folder(tmp_path / "two")
    done = subprocess.run([sys.executable, "-m", "wenart.stale_renders", "sweep", str(out2)], cwd=ROOT,
                          capture_output=True, text=True, check=True)
    assert "ext_1" in done.stdout and SR.camera_files(out2, "ext_1") == []


def test_the_results_copy_sweeps_before_it_copies(tmp_path):
    from wenart.run import copy as C

    proj = tmp_path / "outputs" / "real13"
    (proj / "renders").mkdir(parents=True)
    out = _folder(tmp_path / "x")
    for p in out.iterdir():
        (proj / "renders" / p.name).write_bytes(p.read_bytes())
    moved = C.sweep_stale_renders(proj)
    assert [m["camera"] for m in moved] == ["ext_1"]
    assert not (proj / "renders" / "ext_1_preview.jpg").exists() and (proj / "renders" / "ext_2_preview.jpg").exists()
    assert (proj / "renders" / "stale" / "ext_1" / "ext_1_preview.jpg").exists()


def test_a_sheet_maker_given_the_folder_lists_the_live_view_only(tmp_path):
    out = _folder(tmp_path)
    # before the stale pass the files of ext_1 are beside the renders; a reader that takes the manifest still lists
    # the live views only, and one that has no manifest never sees stale/
    assert [c for c, _ in SR.live_previews(out)] == ["ext_10", "ext_2"]
    SR.sweep(out)
    assert [c for c, _ in SR.live_previews(out)] == ["ext_10", "ext_2"]
    assert not any("stale" in str(p) for _, p in SR.live_previews(out))
    (out / "render_manifest.json").unlink()
    assert [c for c, _ in SR.live_previews(out)] == ["ext_10", "ext_2"]    # no manifest: files directly in the folder
    # the report's own view list is the manifest's renders
    manifest = {"renders": [_entry("ext_2"), dict(_entry("ext_10"), stale_build={"reason": "another build"})]}
    run = M.Run(root=out, name="real13", layout="results", render=manifest, preview_dirs=[out])
    assert [v["camera"] for v in M._views(run)] == ["ext_2"]
    assert sorted(S13._view_map(run)) == ["ext_2"]


def test_the_audit_and_the_reading_pack_list_the_live_views_only(tmp_path):
    from wenart.audit import plan_vs_model as PVM
    from wenart.reading_check import pack

    out = _folder(tmp_path)
    proj = tmp_path / "audit"
    (proj / "renders").mkdir(parents=True)
    for p in out.iterdir():
        (proj / "renders" / p.name).write_bytes(p.read_bytes())
    assert sorted(PVM.exterior_renders(proj, scene={"cameras": []})) == ["ext_10", "ext_2"]
    results = tmp_path / "results"
    (results / "renders").mkdir(parents=True)
    (results / "renders" / "real13").symlink_to(out)
    tops, ext = pack._renders(results, "real13")
    assert sorted(p.name for p in ext) == ["ext_10_preview.jpg", "ext_2_preview.jpg"]


def test_the_job_flow_prep_copy_then_final_copy_leaves_no_dropped_camera_in_the_results(tmp_path):
    # review pass 1, F1: the copy at the start of the job takes the previous run's previews (live in the previous
    # manifest); the run then stashes them on the volume; the final copy moves the results' copies out of the live folder
    from wenart.run import copy as CP
    from wenart.run.projects import ProjectRef

    out, res = tmp_path / "outputs" / "real13", tmp_path / "results"
    ren = out / "renders"
    ren.mkdir(parents=True)
    for cam in ("ext_1", "ext_2", "ext_3"):
        _write_camera(ren, cam, b"14dec")
    (ren / "render_manifest.json").write_text(json.dumps({"scene_sha256": OLD, "renders": [
        dict(_entry(c), scene_sha256=OLD) for c in ("ext_1", "ext_2", "ext_3")], "dropped_stale": []}), encoding="utf-8")
    ref = ProjectRef(name="real13", private=False, project_dir=out, out_dir=out, results_dir=res)
    CP.copy_project(ref)                                         # the prep-time copy
    rr = res / "renders" / "real13"
    assert (rr / "ext_1_preview.jpg").is_file()                  # live then
    items = []
    for cam in ("ext_1", "ext_2"):                               # today's render drops two cameras and renders ext_3 again
        got = SR.stash(ren, cam, reason="no such camera in the scene", scene_sha256=OLD, render_key="k")
        items.append({"camera": cam, "reason": "no such camera in the scene", "scene_sha256": OLD, "files": got["files"], **got})
    _write_camera(ren, "ext_3", b"15dec")
    (ren / "render_manifest.json").write_text(json.dumps({"scene_sha256": NEW, "renders": [_entry("ext_3")],
                                                          "dropped_stale": items}), encoding="utf-8")
    CP.copy_project(ref)                                         # the final copy
    assert [p.name for p in SR.camera_files(rr, "ext_1")] == [] and [p.name for p in SR.camera_files(rr, "ext_2")] == []
    assert (rr / "ext_3_preview.jpg").read_bytes() == b"15dec"
    assert sorted(p.name for p in (rr / "earlier_run" / "ext_1").iterdir() if p.suffix == ".jpg") == [
        "ext_1_alt_preview.jpg", "ext_1_preview.jpg"]            # moved, never deleted
    note = json.loads((rr / "earlier_run" / "ext_1" / "earlier_run.json").read_text(encoding="utf-8"))
    assert note["camera"] == "ext_1" and note["scene_sha256"] == OLD and "no such camera" in note["reason"]
    man = json.loads((rr / "render_manifest.json").read_text(encoding="utf-8"))
    assert contracts.check_render_stale(man, rr, results=True) == []
    assert [c for c, _p in SR.live_previews(rr)] == ["ext_3"]
    CP.copy_project(ref)                                         # idempotent
    assert [p.name for p in SR.camera_files(rr, "ext_1")] == []


def test_the_contract_in_results_mode_does_not_ask_for_a_stale_folder_the_copy_never_takes(tmp_path):
    out = _folder(tmp_path)
    SR.sweep(out)
    man = json.loads((out / "render_manifest.json").read_text(encoding="utf-8"))
    results = tmp_path / "results"
    results.mkdir()
    (results / "ext_2_preview.jpg").write_bytes(b"x")
    assert contracts.check_render_stale(man, results)                    # the volume's check wants stale/ beside the renders
    assert contracts.check_render_stale(man, results, results=True) == []
    (results / "ext_1_preview.jpg").write_bytes(b"y")                   # a live-name file of a dropped camera is still a problem
    assert any("ext_1" in p for p in contracts.check_render_stale(man, results, results=True))


def test_the_podcheck_critic_takes_its_views_from_the_manifest(tmp_path, monkeypatch):
    # review pass 1, F12: the dev harness listed `cam_<room>_*_preview.jpg` by name in the results
    from wenart.agent import podcheck as PC

    ren = tmp_path / "results" / "renders" / "p"
    ren.mkdir(parents=True)
    _write_camera(ren, "cam_r1_1", b"x")
    _write_camera(ren, "cam_r1_2", b"x")
    (ren / "render_manifest.json").write_text(json.dumps({"renders": [_entry("cam_r1_2")], "dropped_stale": [
        {"camera": "cam_r1_1", "reason": "no such camera", "files": []}]}), encoding="utf-8")
    src = tmp_path / "results" / "furniture" / "p"
    src.mkdir(parents=True)
    (src / "building_final.json").write_text("{}", encoding="utf-8")
    seen = {}
    monkeypatch.setattr(PC, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(PC, "plant_errors", lambda b: (b, [{"room_id": "r1", "piece_id": "x"}]))
    monkeypatch.setattr(PC.TD, "draw_room", lambda *a, **k: None)
    monkeypatch.setattr(PC.CV, "critique_room", lambda *a, **k: seen.update(previews=k["previews"]) or {
        "kept": [], "dropped": [], "error": None})
    PC.planted_critic(None, "p", tmp_path / "o")
    assert [c for c, _p in seen["previews"]] == ["cam_r1_2"]
