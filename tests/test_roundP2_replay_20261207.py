"""Round P2 (7 Dec 2026): the stage consumers replayed over the stored readings (``wenart.replay``) and the record contracts
(``wenart.schema.contracts``): the corpus files and the ``corpus`` command, the replay of the two smallest projects with every
consumer ok, a stair row without a ``reason`` and a lost drawn front named by record and consumer, the D1 rule (a drawn front
that is None) passing, the known findings, the contracts, and (opt in, ``WENART_REPLAY_FULL=1``) the replay over the whole
committed corpus, the regression net."""
from __future__ import annotations

import copy
import json
import os
import shutil
from pathlib import Path

import pytest

from wenart import building as B
from wenart.replay import FAILED, KNOWN, OK, SKIPPED, STOPS_AT_REVIEW, WARNING, apply_known, record_of
from wenart.replay import consumers as CO
from wenart.replay import corpus as C
from wenart.replay import run as R
from wenart.schema import contracts as K

SMALL = ("synthetic-04", "synthetic-25-stair-edge")      # the smallest corpus projects with furniture and with a stair
STOPS = "real12"                                          # a stored reading that needs review: the pod stops there
DAY = {"ok": OK}


def _row(report: dict, name: str) -> dict:
    return next(r for r in report["consumers"] if r["name"] == name)


def _make_ctx(tmp_path, project: str, reading=None) -> "CO.Ctx":
    """A context at the end of ``reading_contract``: the orchestrator made, the reading written (the replay's own first step)."""
    old = {k: os.environ.get(k) for k in (*CO.OFFLINE_ENV, "WENART_OUTPUTS_ARCHIVE")}
    os.environ.update(CO.OFFLINE_ENV)
    os.environ["WENART_OUTPUTS_ARCHIVE"] = str(tmp_path / "archive")
    building, sheets = C.load(project)
    ctx = CO.Ctx(project, tmp_path, R.REPO, reading if reading is not None else building, sheets)
    ctx.rows = []
    ctx._old_env = old
    R.run_step(ctx, CO.STEPS[0])
    return ctx


def _close(ctx) -> None:
    for k, v in ctx._old_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def _step(name: str):
    return next(s for s in CO.STEPS if name in s.names)


@pytest.fixture(scope="module")
def replayed(tmp_path_factory):
    """The two smallest projects replayed once (seconds): the reports."""
    work = tmp_path_factory.mktemp("replay")
    return {p: R.replay_project(p, work, known=[]) for p in SMALL}, work


# ------------------------------------------------------------------------------------------------ the corpus
def test_the_corpus_is_committed_with_its_index():
    names = C.projects()
    index = C.load_index()
    assert len(names) >= 60 and set(names) == set(index["projects"])
    assert index["repo_commit"] and index["pipeline_commits"] and index["made_utc"]
    assert C.total_bytes() < 6 * 1024 * 1024                        # measured: 4.0 MB for 63 projects
    for must in ("real01", "real10", "synthetic-44-frame-walls"):
        assert must in names
    building, sheets = C.load("synthetic-44-frame-walls")
    assert building["project"]["source_folder"] == str(R.REPO / "projects" / "synthetic-44-frame-walls")
    assert sheets is not None and isinstance(sheets, dict)
    for name, entry in index["projects"].items():                    # a project without sheets says so in the index
        assert (C.sheets_path(name).is_file()) == isinstance(entry.get("sheets"), int), name


def test_the_stored_files_are_stable_bytes(tmp_path):
    building, _ = C.load("synthetic-44-frame-walls")
    one, two = tmp_path / "a.json.gz", tmp_path / "b.json.gz"
    C.write_gz(one, C.normalised(building))
    C.write_gz(two, C.normalised(building))
    assert one.read_bytes() == two.read_bytes()


def _work_with(tmp_path, names=("synthetic-44-frame-walls", "synthetic-04"), change=None):
    work = tmp_path / "work"
    for n in names:
        building, sheets = C.load(n)
        if change and n == change[0]:
            change[1](building)
        out = work / "outputs" / n
        out.mkdir(parents=True)
        (out / "building.json").write_text(json.dumps(building), encoding="utf-8")
        if sheets is not None:
            (out / "sheets.json").write_text(json.dumps(sheets), encoding="utf-8")
    return work


def test_corpus_reports_a_difference_and_rewrites_only_with_update(tmp_path, capsys):
    from wenart.replay import __main__ as CLI

    corpus = tmp_path / "corpus"
    shutil.copytree(C.CORPUS_DIR, corpus)
    work = _work_with(tmp_path, change=("synthetic-04", lambda b: b["rooms"][0].update(label="changed in the test")))
    before = {p.name: p.read_bytes() for p in corpus.glob("*")}
    rc = CLI.main(["corpus", "--work", str(work), "--corpus", str(corpus)])
    out = capsys.readouterr().out
    assert rc == 1 and "differs: synthetic-04" in out and "1 same" in out
    assert {p.name: p.read_bytes() for p in corpus.glob("*")} == before          # nothing written without --update
    rc = CLI.main(["corpus", "--work", str(work), "--corpus", str(corpus), "--update"])
    assert rc == 0
    assert C.read_gz(C.building_path("synthetic-04", corpus))["rooms"][0]["label"] == "changed in the test"
    assert C.read_gz(C.building_path("synthetic-44-frame-walls", corpus)) == C.read_gz(
        C.building_path("synthetic-44-frame-walls", C.CORPUS_DIR))
    again = CLI.main(["corpus", "--work", str(work), "--corpus", str(corpus)])
    assert again == 0                                                              # now the same


def test_corpus_ignores_a_volatile_key(tmp_path):
    work = _work_with(tmp_path, change=("synthetic-04", lambda b: b["project"].update(created_utc="2030-01-01T00:00:00Z")))
    res = C.compare(C.collect(work))
    assert "synthetic-04" in res["same"] and not res["differs"]


# ------------------------------------------------------------------------------------------------ the replay
def test_two_smallest_projects_every_consumer_ok(replayed):
    reports, _work = replayed
    for project, rep in reports.items():
        bad = [(r["name"], r["status"], r["note"]) for r in rep["consumers"] if r["status"] not in (OK, WARNING)]
        assert not bad, (project, bad)
        names = [r["name"] for r in rep["consumers"]]
        for must in ("reading_contract", "style", "fit", "assets", "decor", "refit", "output_contracts", "stair_walk",
                     "rc17", "build.prepare_once.full", "build.doors_as_designed", "build.wall_plates"):
            assert must in names
        assert rep["status"] == OK and rep["seconds"] < 600


def test_the_replay_writes_its_report_files(replayed):
    reports, work = replayed
    for project in reports:
        data = json.loads((work / "replay" / project / "replay.json").read_text(encoding="utf-8"))
        assert data["project"] == project and data["consumers"]
        md = (work / "replay" / project / "replay.md").read_text(encoding="utf-8")
        assert "| consumer | status |" in md and "build.prepare_once.full" in md
    # the stages ran as the pod runs them: the orchestrator's records, fingerprints and logs are in the work folder
    assert (work / "outputs" / SMALL[1] / "run" / "logs" / "fit.log").is_file()
    assert (work / "outputs" / SMALL[1] / "building_final.json").is_file()


def test_the_stage_commands_are_the_orchestrators_own(replayed):
    """The replay's runner executed ``python -m <module>`` of the orchestrator's own commands in this process."""
    _reports, work = replayed
    log = (work / "outputs" / SMALL[0] / "run" / "logs" / "refit.log").read_text(encoding="utf-8")
    assert "=== replay wenart.furniture.fit" in log and "--source" in log and "building.json" in log


def test_a_reading_that_needs_review_stops_the_pod_and_skips_the_rest(tmp_path):
    rep = R.replay_project(STOPS, tmp_path, known=[])
    assert _row(rep, "reading_contract")["status"] == OK
    later = [r for r in rep["consumers"] if r["name"] != "reading_contract"]
    assert later and all(r["status"] == SKIPPED and "needs review" in r["note"] for r in later)
    assert rep["status"] == STOPS_AT_REVIEW and rep["status"] not in (OK, FAILED)    # its own verdict, in the report files
    assert "needs review" in rep["stops_at_review"]
    assert json.loads((tmp_path / "replay" / STOPS / "replay.json").read_text(encoding="utf-8"))["status"] == STOPS_AT_REVIEW
    assert "Stops at review" in (tmp_path / "replay" / STOPS / "replay.md").read_text(encoding="utf-8")
    summary = R.summary_md([rep], [], 1.0, 1)
    assert f"| {STOPS} | {STOPS_AT_REVIEW} |" in summary and "## Stops at review" in summary
    assert not R.project_status([{"status": OK}, {"status": SKIPPED}]) == STOPS_AT_REVIEW    # no stop reason: ok


def test_a_stair_row_without_a_reason_fails_naming_the_stair_and_the_consumer(tmp_path, monkeypatch):
    from wenart.blender import stair_access as SA

    ctx = _make_ctx(tmp_path, SMALL[1])
    try:
        for name in ("style", "fit", "refit"):
            R.run_step(ctx, _step(name))
        assert ctx.status_of("refit") == OK
        R.run_step(ctx, _step("stair_walk"))
        assert ctx.status_of("stair_walk") == OK                                   # as the corpus reading is
        stair = next(f["id"] for f in ctx.final()["furniture"] if f["type"] == "stair")
        real = SA.fix_arrivals

        def without_reason(building):
            res = real(building)
            res["stairs"].append({"stair": stair, "level_id": "L0", "up_level_id": "L1", "status": "open",
                                  "change": None, "found": f"stair {stair}: cut off"})        # the R26-C row
            res["open"] += 1
            return res

        monkeypatch.setattr(SA, "fix_arrivals", without_reason)
        ctx.rows[:] = [r for r in ctx.rows if r["name"] != "stair_walk"]
        R.run_step(ctx, _step("stair_walk"))
        row = next(r for r in ctx.rows if r["name"] == "stair_walk")
        assert row["status"] == FAILED
        assert any(stair in p and "reason" in p for p in row["problems"]), row["problems"]
        assert "stair_walk" == row["name"]
        # the writer names it too: the result carries the problem, the build's reader turns it into a warning
        from wenart.blender import build as BB
        res = without_reason(copy.deepcopy(ctx.final()))
        res["contract_problems"] = K.check_stair_access(res)
        out = {"stair_access": res, "warnings": [], "assumed": []}
        BB._stair_access_rows(out)
        assert any("contract" in w and stair in w and "reason" in w for w in out["warnings"])
    finally:
        _close(ctx)


D1_PROJECT = "real09"          # D1's own case: a drawn shower whose front the drawing left None, turned by the rules decor


def _to_refit(tmp_path, project=D1_PROJECT):
    ctx = _make_ctx(tmp_path, project)
    for name in ("style", "fit", "refit"):
        R.run_step(ctx, _step(name))
    return ctx


def _silent_showers(ctx):
    return [f for f in ctx.reading["furniture"] if f["type"] == "shower" and f.get("drawn_front_deg", 1) is None]


def test_a_drawn_front_that_is_none_turned_by_a_rule_passes(tmp_path):
    """Round D1's rule through the replay: a shower the drawing gave no front for (``drawn_front_deg`` None) that the rules
    decor turns passes the refit's locked check (with its note); the contracts hold on every output."""
    ctx = _to_refit(tmp_path)
    try:
        silent = _silent_showers(ctx)
        assert silent, "the corpus reading of the D1 project holds a shower with a silent drawn front"
        rows = {r["name"]: r for r in ctx.rows}
        assert rows["refit"]["status"] in (OK, WARNING), rows["refit"]
        final = {f["id"]: f for f in ctx.final()["furniture"]}
        turned = [final[s["id"]] for s in silent if final[s["id"]].get("front_deg") != s.get("front_deg")]
        assert turned and all(t.get("drawn_front_deg") == silent[0].get("front_deg") or "drawn_front_deg" in t
                              for t in turned)
        R.run_step(ctx, _step("output_contracts"))
        assert ctx.status_of("output_contracts") == OK
        report = (ctx.out / "building_final_report.md").read_text(encoding="utf-8")
        assert "Notes (accepted, never silent)" in report and "silent on front_deg" in report
    finally:
        _close(ctx)


def test_a_real_drawn_front_lost_by_a_rule_fails_the_refit(tmp_path, monkeypatch):
    """The drawn front a rule loses: the shower's drawing gives a front, the rule that turns it records None over it (the
    two-conventions bug of D1, put back); the locked check refuses the building and the replay fails the refit naming the
    piece and the key."""
    from wenart.furniture import bath_details as BD

    building, _ = C.load(D1_PROJECT)
    showers = [f for f in building["furniture"] if f["type"] == "shower" and f.get("drawn_front_deg", 1) is None]
    assert showers
    for f in showers:
        f["drawn_front_deg"] = f["front_deg"]                       # the drawing does give a front

    def loses(piece, key, value, **kw):
        if key == "front_deg":
            piece["drawn_front_deg"] = None                        # records the silent marker over the drawn value
            return True
        return False

    monkeypatch.setattr(BD, "keep_drawn", loses)
    ctx = _make_ctx(tmp_path, D1_PROJECT, reading=building)
    try:
        for name in ("style", "fit", "refit"):
            R.run_step(ctx, _step(name))
        refit = next(r for r in ctx.rows if r["name"] == "refit")
        assert refit["status"] == FAILED, refit
        ids = {s["id"] for s in showers}                              # the piece the rule changed, named with the key
        assert any(p.split(":")[0] in ids and "drawn_front_deg" in p for p in refit["problems"]), refit["problems"]
        R.run_step(ctx, _step("output_contracts"))
        assert ctx.status_of("output_contracts") == SKIPPED          # nothing is read from a refused building
    finally:
        _close(ctx)


# ------------------------------------------------------------------------------------------------ the known findings
def test_a_known_finding_is_listed_not_failing_and_stale_ones_fail():
    rows = [{"name": "reading_contract", "status": FAILED, "note": "2 problem(s)", "problems": [
        "building schema: rooms/1/evidence/2: 'file' is a required property"]}]
    known = [{"project": "p", "consumer": "reading_contract", "match": "/evidence/2: 'file' is a required property",
              "reason": "a shaft trim entry"}]
    used = apply_known("p", rows, known)
    assert rows[0]["status"] == KNOWN and "a shaft trim entry" in rows[0]["note"] and len(used) == 1
    other = [{"name": "fit", "status": FAILED, "note": "exit 1", "problems": ["f_L0_001: front changed"]}]
    assert not apply_known("p", other, known) and other[0]["status"] == FAILED
    wrong_key = [{"name": "reading_contract", "status": FAILED, "note": "", "problems": [
        "building schema: rooms/1/evidence/2: 'method' is a required property"]}]
    assert not apply_known("p", wrong_key, known) and wrong_key[0]["status"] == FAILED   # same path, another key: not known
    mixed = [{"name": "reading_contract", "status": FAILED, "note": "", "problems": ["a: rooms/1/evidence/2: 'file' is a required property", "b: something else"]}]
    assert not apply_known("p", mixed, known) and mixed[0]["status"] == FAILED      # every problem must be explained


def test_the_committed_known_findings_name_their_reason():
    for k in R.known_findings(C.CORPUS_DIR):
        assert k["project"] in C.projects() and k["consumer"] and k["match"] and len(k["reason"]) > 20


# ------------------------------------------------------------------------------------------------ the contracts
def test_stair_row_contract():
    ok = {"stair": "f_L0_001", "level_id": "L0", "up_level_id": "L1", "status": "ok", "change": None, "found": "x"}
    fixed = dict(ok, status="fixed", change="c", reason="r", found="f")
    assert K.check_stair_row(ok) == [] and K.check_stair_row(fixed) == []
    assert any("reason" in p and "f_L0_001" in p for p in K.check_stair_row(dict(fixed, reason=None)))
    assert any("reason" in p for p in K.check_stair_row(dict(fixed, status="open", reason="")))
    assert any("status" in p for p in K.check_stair_row(dict(ok, status="odd")))
    assert any("tried[0]" in p for p in K.check_stair_row(dict(fixed, status="open", tried=[{"ok": False}])))
    assert any("fixed is 1" in p for p in K.check_stair_access({"stairs": [], "fixed": 1, "open": 0}))


def test_adjusted_by_ai_contract():
    assert K.check_adjusted({"by": "code", "reason": "why"}, "f1") == []
    assert any("reason" in p for p in K.check_adjusted({"by": "code"}, "f1"))
    assert any("changed" in p for p in K.check_adjusted({"reason": "r", "changed": ["front_deg"]}, "f1"))
    assert K.check_adjusted(None, "f1") == []


def test_drawn_keys_contract():
    piece = {"id": "f1", "drawn_front_deg": None, "drawn_height": 0.9, "drawn_type": "sofa",
             "drawn_footprint": {"center": [1, 2], "size": [2, 1], "rotation_deg": 0}}
    assert K.check_drawn_piece(piece) == []
    assert any("drawn_front_deg" in p for p in K.check_drawn_piece(dict(piece, drawn_front_deg="180")))
    assert any("drawn_footprint.size" in p for p in K.check_drawn_piece(dict(piece, drawn_footprint={"center": [1, 2]})))


def test_evidence_and_level_contracts():
    room = {"id": "r1", "evidence": [{"file": "a.dwg", "method": "vector", "confidence": 1.0},
                                     {"method": "derived", "confidence": 0.8, "rule": "shaft_trim"}]}
    problems = K.check_evidence_list(room, "rooms/0")
    assert len(problems) == 1 and problems[0].startswith("rooms/0/evidence/1:") and "'file'" in problems[0]
    assert any("empty" in p for p in K.check_evidence_list({"evidence": []}, "rooms/0"))
    assert K.check_level({"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}) == []
    assert any("ceiling_height" in p for p in K.check_level({"id": "L0", "elevation": 0.0}))


def test_building_save_enforces_the_contracts_naming_record_and_key(tmp_path):
    building, _ = C.load("synthetic-04")
    wall = building["walls"][0]
    wall["adjusted_by_ai"] = {"by": "code"}                                       # no reason (the schema allows it)
    with pytest.raises(K.ContractError) as exc:
        B.save(building, tmp_path / "b.json")
    msg = str(exc.value)
    assert wall["id"] in msg and "adjusted_by_ai needs a reason" in msg and "b.json" in msg
    assert not (tmp_path / "b.json").exists()
    assert any("adjusted_by_ai" in e for e in B.contract_errors(building))
    wall["adjusted_by_ai"] = {"by": "code", "reason": "the test"}
    B.save(building, tmp_path / "b.json")
    assert (tmp_path / "b.json").is_file()
    B.save({**building}, tmp_path / "c.json", check=False)


def test_record_of_names_the_record_a_crash_was_reading():
    source = "def reader(row):\n    return row['reason']\n"
    scope: dict = {}
    exec(compile(source, "wenart/blender/fake_reader.py", "exec"), scope)     # a frame of the repository's code
    with pytest.raises(KeyError) as exc:
        scope["reader"]({"stair": "f_L0_007", "status": "open"})
    rec = record_of(exc.value.__traceback__)
    assert rec["id"] == "f_L0_007" and rec["variable"] == "row" and rec["frame"] == "fake_reader.py:2 reader"
    assert "open" in rec["record"]

    def outside(row):                                       # the test file is not the repository's code: no record
        return row["reason"]

    with pytest.raises(KeyError) as exc:
        outside({"stair": "f_L0_007", "status": "open"})
    assert record_of(exc.value.__traceback__) is None
    from wenart.blender import build as BB

    out = {"stair_access": {"stairs": [{"stair": "f_L0_007", "status": "open", "level_id": "L0"}]}, "warnings": [],
           "assumed": []}
    BB._stair_access_rows(out)                                                     # R26-C: tolerated, a warning
    assert any("f_L0_007" in w for w in out["warnings"])


def test_the_runner_runs_modules_in_process_and_refuses_other_commands(tmp_path):
    from wenart.replay import InProcessRunner

    run = InProcessRunner()
    log = tmp_path / "x.log"
    assert run(["python", "-m", "wenart.agent.lessons", "list"], {}, R.REPO, None, log) in (0, 1)
    assert "=== replay wenart.agent.lessons" in log.read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        run(["bash", "-c", "true"], {}, R.REPO, None, log)


# ------------------------------------------------------------------------------------------------ the regression net
@pytest.mark.slow
@pytest.mark.skipif(os.environ.get("WENART_REPLAY_FULL") != "1",
                    reason="the whole committed corpus (minutes); opt in with WENART_REPLAY_FULL=1 (or run python -m wenart.replay run)")
def test_the_whole_committed_corpus_replays_clean(tmp_path):
    res = R.run(None, tmp_path, jobs=min(4, os.cpu_count() or 1))
    assert not res["failed"], res["summary"]
    assert not res["stale"], res["summary"]
    assert len(res["reports"]) == len(C.projects())


def test_a_stale_known_finding_fails_the_run_naming_it(tmp_path, capsys):
    """A known entry that matches nothing (its cause is fixed, or it names a project that reads clean) is stale: the run
    exits 1 and names it, so the entry is removed and the list never holds a dead finding."""
    from wenart.replay import __main__ as CLI

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    project = SMALL[0]
    for src in (C.building_path(project), C.sheets_path(project)):
        if src.is_file():
            shutil.copy2(src, corpus / src.name)
    entry = {"project": project, "consumer": "reading_contract", "match": "no such problem text",
             "reason": "a finding that no longer shows (this test's stale entry)", "since": "2026-12-07"}
    (corpus / "known.json").write_text(json.dumps({"findings": [entry]}), encoding="utf-8")
    work = tmp_path / "work"
    res = R.run([project], work, corpus, jobs=1)
    assert not res["failed"] and res["reports"][0]["status"] == OK        # the project itself is clean
    assert [(s["project"], s["match"]) for s in res["stale"]] == [(project, "no such problem text")]
    assert "## Stale known findings" in res["summary"] and "no such problem text" in res["summary"]
    rc = CLI.main(["run", "--projects", project, "--work", str(tmp_path / "work2"), "--corpus", str(corpus), "--jobs", "1"])
    assert rc == 1
    assert "no such problem text" in capsys.readouterr().out
    (corpus / "known.json").write_text(json.dumps({"findings": []}), encoding="utf-8")       # without it: exit 0
    assert CLI.main(["run", "--projects", project, "--work", str(tmp_path / "work3"), "--corpus", str(corpus),
                     "--jobs", "1"]) == 0


def test_every_stored_reading_and_the_stage_outputs_pass_the_contracts(replayed):
    """The contracts hold on what the corpus stores: every reading-stage record of every project (real11's 15 evidence
    entries without a ``file`` are the one known finding, the shaft trim writer) and the fit, decor and refit outputs of
    the two smallest projects."""
    flagged = {}
    for name in C.projects():
        building, _ = C.load(name)
        problems = K.check_building(building)
        if problems:
            flagged[name] = problems
    assert set(flagged) <= {"real11"}, {n: p[:3] for n, p in flagged.items() if n != "real11"}
    assert all("/evidence/2: 'file' is a required property" in p for p in flagged.get("real11", [])), flagged["real11"][:3]
    _reports, work = replayed
    for project in SMALL:
        for fname in ("building_fitted.json", "building_decor.json", "building_final.json"):
            out = json.loads((work / "outputs" / project / fname).read_text(encoding="utf-8"))
            assert K.check_building(out) == [], (project, fname, K.check_building(out)[:3])
            assert B.contract_errors(out) == [], (project, fname)
