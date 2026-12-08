"""Round P1 (7 Dec 2026): the CPU pre-flight of a project (``wenart.preflight``): the stage order and the stop at the
first failure, the report and summary formats, the gate's worse-verdict logic, the Blender stage (when Blender is
installed) on the smallest synthetic project."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from wenart import preflight as PF
from wenart.preflight import __main__ as CLI
from wenart.preflight import stages as ST

BLENDER = os.environ.get("WENART_BLENDER") or ST.DEFAULT_BLENDER
HAVE_BLENDER = Path(BLENDER).is_file() and os.access(BLENDER, os.X_OK)
SMALLEST = "synthetic-44-frame-walls"


def _ctx(tmp_path, name="fake"):
    return PF.Context(project=name, work=tmp_path)


def _fake(name, status="ok", note="", log=None, boom=False, counts=None, seen=None):
    def fn(ctx):
        if seen is not None:
            seen.append(name)
        if boom:
            raise KeyError("reason")
        return PF.StageResult(status, note or name, counts=counts or {}, log_tail=log or "")
    return PF.Stage(name, fn)


# ------------------------------------------------------------------------------------------------ the stage order
def test_the_real_stages_run_in_the_pods_order():
    assert [s.name for s in ST.STAGES] == ["reading", "self_check", "cpu_stages", "stair_walk", "build", "topdown",
                                           "structural"]


def test_stages_run_in_order_and_all_ok_is_ready(tmp_path):
    seen: list = []
    rep = PF.run_stages([_fake("a", seen=seen, counts={"levels": 2}), _fake("b", seen=seen), _fake("c", seen=seen)],
                        _ctx(tmp_path))
    assert seen == ["a", "b", "c"]
    assert rep["verdict"] == PF.VERDICT_READY and rep["stage_reached"] == "c" and rep["counts"]["levels"] == 2


def test_the_run_stops_at_the_first_failing_stage_with_its_log_tail(tmp_path):
    seen: list = []
    rep = PF.run_stages([_fake("reading", seen=seen), _fake("build", "failed", "exit 1", log="KeyError: 'reason'",
                                                           seen=seen),
                         _fake("topdown", seen=seen)], _ctx(tmp_path))
    assert seen == ["reading", "build"]                     # topdown never ran
    assert rep["verdict"] == "crashed at build" and rep["stage_reached"] == "build"
    rows = {r["name"]: r for r in rep["stages"]}
    assert rows["topdown"]["status"] == "not run" and "stopped at build" in rows["topdown"]["note"]
    assert "KeyError: 'reason'" in rows["build"]["log_tail"]


def test_a_stage_that_raises_is_a_crash_with_the_traceback_tail(tmp_path):
    rep = PF.run_stages([_fake("stair_walk", boom=True), _fake("build")], _ctx(tmp_path))
    assert rep["verdict"] == "crashed at stair_walk"
    row = rep["stages"][0]
    assert row["status"] == "failed" and "KeyError" in row["note"] and "KeyError" in row["log_tail"]


def test_a_review_stage_does_not_stop_the_run_but_the_verdict_says_fix(tmp_path):
    seen: list = []
    rep = PF.run_stages([_fake("self_check", "review", "2 critical", seen=seen, counts={"critical": 2}),
                         _fake("build", seen=seen)], _ctx(tmp_path))
    assert seen == ["self_check", "build"]
    assert rep["verdict"] == PF.VERDICT_FIX and any("critical" in r for r in rep["reasons"])


def test_a_reading_that_needs_review_stops_the_run(tmp_path):
    seen: list = []
    rep = PF.run_stages([_fake("reading", "stop_review", "needs review", seen=seen), _fake("build", seen=seen)],
                        _ctx(tmp_path))
    assert seen == ["reading"] and rep["verdict"] == PF.VERDICT_FIX and rep["stage_reached"] == "reading"


def test_open_stairs_make_the_verdict_fix(tmp_path):
    rep = PF.run_stages([_fake("stair_walk", counts={"stairs": 2, "stairs_open": 1})], _ctx(tmp_path))
    assert rep["verdict"] == PF.VERDICT_FIX


def test_the_ranks_order_the_verdicts():
    assert PF.rank("ready") < PF.rank("fix before a pod run") < PF.rank("crashed at build")
    assert PF.rank("crashed at build") == PF.rank("crashed at reading")


# -------------------------------------------------------------------------------------- the report and the summary
def _report(project, verdict, reached="structural", levels=3, walls=40, critical=0, major=1, seconds=95.0):
    return {"project": project, "verdict": verdict, "stage_reached": reached, "seconds": seconds,
            "counts": {"levels": levels, "walls": walls, "critical": critical, "major": major}}


def test_summary_table_format_and_round_trip():
    reps = [_report("real26", "ready", levels=5, walls=210), _report("real14", "fix before a pod run", levels=9,
                                                                    walls=900, critical=2, major=7, seconds=640),
            _report("real20", "crashed at build", reached="build", levels=4)]
    text = PF.summary_text(reps)
    assert text.splitlines()[2] == ("| project | verdict | stage reached | levels | top-downs | walls | critical | major | stairs open | "
                                     "slabs missing | time |")   # round F1 (8 Dec 2026): two counts the phase gate reads
    assert "| real14 | fix before a pod run | structural | 9 | - | 900 | 2 | 7 | - | - | 640 s |" in text
    parsed = PF.parse_summary(text)
    assert set(parsed) == {"real14", "real20", "real26"}
    assert parsed["real26"]["verdict"] == "ready" and parsed["real20"]["stage reached"] == "build"


def test_merged_summary_keeps_the_projects_not_run_now():
    stored = PF.parse_summary(PF.summary_text([_report("a", "ready"), _report("b", "ready")]))
    merged = PF.parse_summary(PF.merged_text(stored, [_report("b", "fix before a pod run"), _report("c", "ready")]))
    assert {p: v["verdict"] for p, v in merged.items()} == {"a": "ready", "b": "fix before a pod run", "c": "ready"}


def test_report_files_on_a_tiny_fixture_project(tmp_path):
    """The reading and the self-check of a synthetic project (no Blender) and the files they write."""
    ctx = PF.Context(project=SMALLEST, work=tmp_path)
    ctx.data["sheets"] = False
    rep = PF.run_stages(ST.STAGES[:2], ctx)
    folder = PF.write_report(ctx, rep)
    assert folder == tmp_path / "preflight" / SMALLEST
    data = json.loads((folder / "preflight.json").read_text(encoding="utf-8"))
    assert [r["name"] for r in data["stages"][:2]] == ["reading", "self_check"]
    assert data["stages"][0]["status"] == "ok" and data["counts"]["levels"] >= 1
    md = (folder / "preflight.md").read_text(encoding="utf-8")
    assert md.startswith(f"# Pre-flight: {SMALLEST}") and "| reading | ok |" in md
    assert "Not covered here (GPU-only)" in md and "vision servers" in md
    assert CLI.reports_in(tmp_path)[0]["project"] == SMALLEST
    text = CLI.write_summary(CLI.reports_in(tmp_path), tmp_path / "summary.md")
    assert SMALLEST in text and (tmp_path / "summary.md").is_file()


# -------------------------------------------------------------------------------------------------------- the gate
def _stored(rows):
    return PF.parse_summary(PF.summary_text([_report(p, v, critical=c) for p, v, c in rows]))


def test_gate_fails_on_a_worse_verdict_and_a_new_crash():
    stored = _stored([("a", "ready", 0), ("b", "fix before a pod run", 1), ("c", "crashed at build", 0),
                      ("d", "ready", 0)])
    new = _stored([("a", "fix before a pod run", 1), ("b", "crashed at reading", 1), ("c", "crashed at build", 0),
                   ("d", "crashed at topdown", 0)])
    failures, notes = PF.gate(stored, new)
    assert [f.split(":")[0] for f in failures] == ["a", "b", "d"]
    assert not any(f.startswith("c") for f in failures)


def test_gate_holds_on_equal_or_better_and_notes_the_rest():
    stored = _stored([("a", "fix before a pod run", 2), ("b", "crashed at build", 0), ("gone", "ready", 0)])
    new = _stored([("a", "ready", 0), ("b", "fix before a pod run", 3), ("fresh", "ready", 0)])
    failures, notes = PF.gate(stored, new)
    assert failures == []
    text = "\n".join(notes)
    assert "a: better" in text and "b: better" in text and "fresh: not in the stored" in text
    assert "gone: stored, not run now" in text and "critical findings 0 -> 3" in text


def test_gate_command_updates_only_when_it_holds(tmp_path, capsys):
    work, stored = tmp_path / "w", tmp_path / "latest.md"
    for p, v in (("a", "ready"), ("b", "fix before a pod run")):
        d = work / "preflight" / p
        d.mkdir(parents=True)
        (d / "preflight.json").write_text(json.dumps(_report(p, v)), encoding="utf-8")
    assert CLI.main(["gate", "--work", str(work), "--stored", str(stored), "--update"]) == 0
    assert set(PF.parse_summary(stored.read_text(encoding="utf-8"))) == {"a", "b"}
    d = work / "preflight" / "a"
    (d / "preflight.json").write_text(json.dumps(_report("a", "crashed at build")), encoding="utf-8")
    assert CLI.main(["gate", "--work", str(work), "--stored", str(stored), "--update"]) == 1
    assert PF.parse_summary(stored.read_text(encoding="utf-8"))["a"]["verdict"] == "ready"
    assert "WORSE: a: ready -> crashed at build" in capsys.readouterr().out


def test_the_project_sets_leave_real08_out():
    real, everything = CLI.project_set("real"), CLI.project_set("all")
    assert "real26" in real and "real08" not in real and "real08" not in everything
    assert set(real) < set(everything) and any(p.startswith("synthetic") for p in everything)


# ----------------------------------------------------------------------------------------------- the stair walk
def test_stair_walk_names_a_row_without_a_reason(tmp_path, monkeypatch):
    from wenart.blender import stair_access as SA

    ctx = _ctx(tmp_path)
    (tmp_path / "outputs" / "fake").mkdir(parents=True)
    (tmp_path / "outputs" / "fake" / "building_final.json").write_text(json.dumps({"levels": []}), encoding="utf-8")
    monkeypatch.setattr(SA, "fix_arrivals", lambda b: {"stairs": [
        {"stair": "s1", "level_id": "L0", "status": "ok"},
        {"stair": "s2", "level_id": "L0", "status": "open"}], "fixed": 0, "open": 1})
    res = ST.stair_walk(ctx)
    assert res.status == "review" and "row without a reason: s2" in res.note
    assert res.counts == {"stairs": 2, "stairs_reaching": 1, "stairs_open": 1}


# --------------------------------------------------------------------------------------------- the Blender stages
@pytest.mark.skipif(not HAVE_BLENDER, reason=f"no Blender at {BLENDER} (set WENART_BLENDER)")
def test_the_whole_preflight_on_the_smallest_synthetic_project(tmp_path):
    ctx = PF.Context(project=SMALLEST, work=tmp_path, blender=BLENDER)
    ctx.data["sheets"] = False
    rep = PF.run_stages(ST.STAGES, ctx)
    PF.write_report(ctx, rep)
    assert not rep["verdict"].startswith("crashed"), rep["reasons"]
    assert rep["counts"]["topdowns"] == rep["counts"]["levels"] >= 1
    assert all(Path(p).is_file() for p in rep["images"] if p.endswith(".jpg"))
    assert (tmp_path / "outputs" / SMALLEST / "scene" / "scene.blend").is_file()


def test_a_building_that_needs_review_stops_the_real_stages_at_the_reading(tmp_path):
    """The committed needs_review project: the pipeline's own building needs review, so the build would refuse it."""
    ctx = PF.Context(project="review-01", work=tmp_path)
    ctx.data["sheets"] = False
    rep = PF.run_stages(ST.STAGES, ctx)
    assert rep["verdict"] == PF.VERDICT_FIX and rep["stage_reached"] == "reading"
    assert [r["status"] for r in rep["stages"]][:2] == ["stop_review", "not run"]


def test_assets_offline_switch_fails_every_request_at_once(monkeypatch):
    from wenart.assets import web

    monkeypatch.setenv(web.OFFLINE_ENV, "1")
    calls = []
    with pytest.raises(web.NetworkError, match="not fetched"):
        web.get_bytes("https://example.invalid/x", opener=lambda *a, **k: calls.append(a))
    with pytest.raises(web.NetworkError):
        web.download("https://example.invalid/x", Path("/nonexistent/never_written.bin"))
    assert calls == []


# ------------------------------------------------------------------------- P1 review follow-ups (7 Dec 2026)
def _same_verdict_rows(rows):
    reps = []
    for p, reached, levels, topdowns in rows:
        r = _report(p, "ready", reached=reached, levels=levels)
        r["counts"]["topdowns"] = topdowns
        reps.append(r)
    return PF.parse_summary(PF.summary_text(reps))


def test_gate_fails_on_an_earlier_stage_or_fewer_levels_and_top_downs_in_the_same_verdict():
    stored = _same_verdict_rows([("a", "structural", 5, 5), ("b", "structural", 5, 5), ("c", "structural", 5, 5),
                                 ("d", "structural", 5, 5)])
    new = _same_verdict_rows([("a", "reading", 5, 5), ("b", "structural", 4, 5), ("c", "structural", 5, 3),
                              ("d", "structural", 6, 6)])
    failures, notes = PF.gate(stored, new)
    assert [f.split(":")[0] for f in failures] == ["a", "b", "c"]
    assert "stage reached structural -> reading" in failures[0] and "levels 5 -> 4" in failures[1]
    assert "top-downs 5 -> 3" in failures[2]


def test_gate_keeps_a_missing_row_as_a_note_and_reads_an_older_stored_layout():
    old_layout = ("# Pre-flight summary\n\n| project | verdict | stage reached | levels | walls | critical | major | time |\n"
                  "|---|---|---|---|---|---|---|---|\n| a | ready | structural | 5 | 40 | 0 | 1 | 95 s |\n")
    stored = PF.parse_summary(old_layout)
    new = _same_verdict_rows([("a", "structural", 5, 5), ("b", "structural", 2, 2)])
    failures, notes = PF.gate(stored, new)
    assert failures == [] and any("b: not in the stored summary" in n for n in notes)


def test_a_child_that_dies_without_a_report_is_a_crash_not_the_old_verdict(tmp_path):
    folder = tmp_path / "preflight" / "p1"
    folder.mkdir(parents=True)
    (folder / "preflight.json").write_text(json.dumps(_report("p1", "ready")), encoding="utf-8")
    rep = CLI.run_child("p1", tmp_path, None, False, False, cmd=[__import__("sys").executable, "-c", "raise SystemExit(1)"])
    assert rep["verdict"] == "crashed at runner" and "ended with 1, no report" in rep["reasons"][0]
    assert json.loads((folder / "preflight.json").read_text(encoding="utf-8"))["verdict"] == "crashed at runner"


def test_the_timeout_stops_the_whole_process_group(tmp_path):
    import sys
    import time as _t

    pidfile = tmp_path / "grandchild.pid"
    code = ("import subprocess, sys, time\n"
            "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])\n"
            f"open({str(pidfile)!r}, 'w').write(str(p.pid))\n"
            "time.sleep(600)\n")
    rep = CLI.run_child("p2", tmp_path, None, False, False, cmd=[sys.executable, "-c", code], timeout=3)
    assert rep["verdict"] == "crashed at runner" and "timeout" in rep["reasons"][0]
    pid = int(pidfile.read_text())
    for _ in range(50):
        try:
            os.kill(pid, 0)
        except OSError:
            break
        _t.sleep(0.1)
    else:
        os.kill(pid, 9)
        pytest.fail("the grandchild process still runs after the timeout")
    try:
        os.waitpid(pid, os.WNOHANG)
    except OSError:
        pass


def test_the_default_work_folder_is_under_the_scratch_area_or_the_repo_never_the_system_temp(tmp_path, monkeypatch):
    monkeypatch.delenv("WENART_PREFLIGHT_WORK", raising=False)
    monkeypatch.setenv("CLAUDE_SCRATCHPAD", str(tmp_path))
    assert tmp_path in CLI.default_work().parents
    monkeypatch.delenv("CLAUDE_SCRATCHPAD")
    monkeypatch.setattr(CLI, "REPO", tmp_path / "repo")
    work = CLI.default_work()
    assert (tmp_path / "repo" / "outputs" / "preflight") in work.parents


def test_the_outputs_archive_of_a_preflight_run_stays_under_work(tmp_path, monkeypatch):
    monkeypatch.setattr(PF, "run_stages", lambda stages, ctx, *a, **k: PF.report(ctx, [], 0.0))
    monkeypatch.delenv("WENART_OUTPUTS_ARCHIVE", raising=False)
    CLI.run_one(SMALLEST, tmp_path, None, False, False)
    assert os.environ["WENART_OUTPUTS_ARCHIVE"] == str(tmp_path / "outputs-archive")
    monkeypatch.delenv("WENART_OUTPUTS_ARCHIVE")


def _gpu_run_module():
    import importlib.util
    import sys

    if "gpu_run" in sys.modules:
        return sys.modules["gpu_run"]
    spec = importlib.util.spec_from_file_location("gpu_run", Path(__file__).resolve().parents[1] / "scripts" / "gpu_run.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gpu_run"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_gpu_run_refuses_a_stored_crash_and_warns_without_a_row(tmp_path, capsys, monkeypatch):
    G = _gpu_run_module()
    latest = tmp_path / "latest.md"
    latest.write_text(PF.summary_text([_report("good", "ready"), _report("bad", "crashed at build", reached="build"),
                                       _report("fixme", "fix before a pod run")]), encoding="utf-8")
    refusals, warnings = G.preflight_check(["RUN_PROJECTS=good bad fixme new"], path=latest)
    assert len(refusals) == 1 and refusals[0].startswith("bad:") and "--preflight-ok" in refusals[0]
    assert len(warnings) == 1 and warnings[0].startswith("new:") and "has not run" in warnings[0]
    assert G.preflight_check([], path=latest, environ={"RUN_PROJECTS": "good,fixme"}) == ([], [])
    assert G.preflight_check([], path=tmp_path / "missing.md", environ={}) == ([], [])
    args = G.argparse.Namespace(env=["RUN_PROJECTS=bad"], preflight_ok=False)
    monkeypatch.setattr(G, "PREFLIGHT_STORED", latest)
    assert G.cmd_run(args) == 2          # refused before any RunPod call
    assert "refused: bad:" in capsys.readouterr().out
