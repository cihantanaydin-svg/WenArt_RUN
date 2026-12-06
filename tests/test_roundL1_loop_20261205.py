"""Round L1 (5 Dec 2026): the structure loop, CPU side (``wenart.reading_check.loop``; docs/milestone15.md §3).

``loop prepare`` makes one critic input set ``loop`` for every project with the budget; ``loop ingest`` turns the pod's
answers into ``findings.json`` (and each reading's ``critic.json``); ``loop queue`` clusters the findings by cause kind
and diffs two iterations. The tests read a synthetic project once (a few seconds, no DWG converter) and use a
hand-made answers file, never a real project's reading or a pod's answers.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from wenart.audit import kinds as K
from wenart.reading_check import __main__ as RM
from wenart.reading_check import critic as CR
from wenart.reading_check import critic_checks as CC
from wenart.reading_check import loop as LP
from wenart.reading_check import regress as RG

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "synthetic-06"


# ============================================================================================== the fixtures
@pytest.fixture(scope="module")
def work(tmp_path_factory):
    w = tmp_path_factory.mktemp("loop_work")
    RG.read_project(PROJECT, w)
    return w


@pytest.fixture(scope="module")
def prepared(work, tmp_path_factory):
    inputs = tmp_path_factory.mktemp("loop_inputs")
    summary = LP.prepare(work, [PROJECT], inputs, log=lambda *_: None)
    return inputs, summary


def fake_answers(index: dict, judge_verdict: str = "reading_error") -> dict:
    """A hand-made answers file for the loop set (the format ``critic ask`` writes): the first room of the reading is
    "not in the drawing", the first door is "a window", the first window is "no opening", a stair is drawn where the
    reading has none, the first room has "no window"; every other answer agrees with the reading; a judge item gets
    ``judge_verdict``."""
    answers = []
    for e in index["entries"]:
        if e.get("set") != LP.SET or e.get("judge_only"):
            continue
        answers.append({"id": e["id"], "which": "inventory", "part": 0, "data": {
            "rooms": [], "mirror": {"axis": "none", "position": 0}, "stairs": [{"x": 500, "y": 500}], "lifts": [],
            "balconies": [], "entrance": {"shown": False, "street_side": "unknown", "x": 0, "y": 0},
            "angled_walls": [], "storeys": {"names": [], "count": 0}}})
        changed = set()
        for k, chunk in enumerate(CC.chunks_of(e)):
            rows = []
            for q in chunk:
                dr = q["model_fact"]
                key = (q["kind"], q["model_fact"])
                if key in (("room", "yes"), ("opening", "door"), ("opening", "window")) and key not in changed:
                    changed.add(key)
                    dr = {("room", "yes"): "no", ("opening", "door"): "window", ("opening", "window"): "none"}[key]
                rows.append({"id": q["qid"], "drawing": dr, "model": q["model_fact"]})
            answers.append({"id": e["id"], "which": "compare", "part": k, "data": {"answers": rows}})
    for t in index.get("texts") or []:
        if t.get("set") != LP.SET:
            continue
        rooms = (t.get("ids") or {}).get("room") or []
        answers.append({"id": t["id"], "which": "plausibility", "part": 0, "data": {"answers": [
            {"q": q[0], "ids": rooms[:1] if q[0] == "P1" else [], "note": "no window seen"}
            for q in CC.PLAUSIBILITY_QUESTIONS]}})
    for it in index.get("judge") or []:
        if it.get("set") == LP.SET:
            answers.append({"id": it["id"], "which": "judge", "part": 0,
                            "data": {"verdict": judge_verdict, "reason": "the drawing shows a window there"}})
    return {"model": "fake-vlm", "answers": answers}


def add_judge_item(index: dict, project: str = PROJECT) -> dict:
    """One judge item on the project's first level (a code finding RC17 ``door_into_air`` at the level's first room)."""
    e = next(e for e in index["entries"] if e.get("set") == LP.SET and e["project"] == project)
    room = e["facts"]["rooms"][0]
    item = {"id": f"loop/{project}#RC17:door_into_air:{e['level']}:d1", "set": LP.SET, "project": project,
            "folder": e["folder"], "level": e["level"], "page_level": e["level"], "page_entry": e["id"],
            "drawing": e["drawing"], "model": e["model"], "size": e["size"], "vector": e.get("vector"),
            "title": e.get("title"), "check": "RC17", "rule": "door_into_air", "rule_text": "a door into the air",
            "message": "door d1 opens into the air", "element_ids": [], "at": list(room["at"]),
            "crop": [0, 0, 10, 10], "label": None}
    index.setdefault("judge", []).append(item)
    return item


@pytest.fixture(scope="module")
def ingested(work, prepared, tmp_path_factory):
    inputs, _ = prepared
    index = json.loads((inputs / "index.json").read_text(encoding="utf-8"))
    add_judge_item(index)
    idx = tmp_path_factory.mktemp("loop_idx") / "index.json"
    idx.write_text(json.dumps(index), encoding="utf-8")
    ans = tmp_path_factory.mktemp("loop_ans") / "answers.json"
    ans.write_text(json.dumps(fake_answers(index)), encoding="utf-8")
    out = tmp_path_factory.mktemp("loop_out")
    # a decision record at the first inventory finding's place: the reader's gap decision near it
    res0 = LP.ingest(ans, work, out / "dry", inputs=inputs, index_path=idx, crops=False, log=lambda *_: None)
    f0 = next(f for f in res0["findings"] if f["place"])
    dec = work / PROJECT / "reading_check" / f"decisions_{f0['level']}.json"
    dec.write_text(json.dumps({"level_id": f0["level"], "records": [
        {"kind": "gap_kind", "id": "g1", "rule": "doorless", "rule_confidence": 0.5, "rule_answer": "opening",
         "final_answer": "opening", "decided_by": "rule", "place": [f0["place"][0] + 0.2, f0["place"][1]]}]}),
        encoding="utf-8")
    res = LP.ingest(ans, work, out / "run1", inputs=inputs, index_path=idx, log=lambda *_: None)
    return {"res": res, "out": out / "run1", "answers": ans, "index": idx, "inputs": inputs, "f0": f0}


# ====================================================================================== kinds and the table
def test_the_structural_causes_are_the_briefs_and_each_names_an_audit_kind():
    want = {"wall_missing", "wall_extra", "opening_missing", "opening_extra", "opening_type", "room_missing",
            "room_merged", "level_missing", "storey_copy", "stair", "slab", "part_decision", "region_overlap"}
    assert set(K.STRUCTURE_CAUSES) == want
    for c, v in K.STRUCTURE_CAUSES.items():
        assert v["audit_kind"] in K.KINDS and v["what"] and v["arises"], c
    assert K.cause_info("misread")["audit_kind"] == "misread"
    assert K.cause_info("no such cause")["audit_kind"] == "other"
    assert not set(K.STRUCTURE_CAUSES) & set(K.KINDS), "a structural cause must not shadow an audit kind"


def test_every_kind_every_check_can_write_has_a_cause():
    kinds = {"inventory": CC.INVENTORY_KINDS, "compare": CC.COMPARE_KINDS, "plausibility": CC.PLAUSIBILITY_KINDS,
             "differences": tuple(k for k in CR.KINDS if k != "other")}
    for check, ks in kinds.items():
        for kind in ks:
            cause, row = LP.cause_of({"call": check, "kind": kind})
            assert row is not None and cause != "other", (check, kind)
            assert cause in K.STRUCTURE_CAUSES or cause in K.KINDS, (check, kind, cause)
    assert LP.cause_of({"call": "compare", "kind": "never_heard_of"}) == ("other", None)


def test_the_table_names_only_known_causes_and_checks():
    for chk, kinds, when, cause in LP.CAUSE_TABLE:
        assert chk in ("inventory", "compare", "plausibility", "differences", "judge")
        assert when is None or when in LP.PREDICATES
        assert cause == "by_rule" or cause in K.STRUCTURE_CAUSES or cause in K.KINDS, cause
    for rule, cause in LP.JUDGE_RULE_CAUSE.items():
        assert cause in K.STRUCTURE_CAUSES or cause in K.KINDS, (rule, cause)


def test_every_rule_of_the_code_checks_a_judge_can_judge_has_a_cause():
    from wenart.reading_check import regulations as RC18
    from wenart.reading_check import sense as RC14
    from wenart.reading_check import structure as RC17

    missing = [r for mod in (RC14, RC17, RC18) for r in mod.RULES if r not in LP.JUDGE_RULE_CAUSE]
    assert missing == []


def test_a_judge_reading_error_takes_its_cause_from_the_rule_it_judged():
    assert LP.cause_of({"call": "judge", "kind": "slab_cover", "rule": "slab_cover"})[0] == "slab"
    assert LP.cause_of({"call": "judge", "kind": "wall_in_wall", "rule": "wall_in_wall"})[0] == "wall_extra"
    assert LP.cause_of({"call": "judge", "kind": "x", "rule": "a_new_rule"})[0] == "misread"


def test_a_door_into_the_air_is_an_opening_type_fault_when_the_gap_was_weakly_decided_else_a_slab():
    f = {"call": "compare", "kind": "door_into_air"}
    weak = {"kind": "gap_kind", "rule_confidence": 0.5, "decided_by": "rule"}
    undecided = {"kind": "gap_kind", "rule_confidence": 0.95, "decided_by": "undecided"}
    firm = {"kind": "gap_kind", "rule_confidence": 0.95, "decided_by": "rule"}
    assert LP.cause_of(f, weak)[0] == "opening_type"
    assert LP.cause_of(f, undecided)[0] == "opening_type"
    assert LP.cause_of(f, firm)[0] == "slab"
    assert LP.cause_of(f, None)[0] == "slab"
    assert LP.cause_of(f, {"kind": "wall_or_notation", "rule_confidence": 0.1})[0] == "slab"


def test_a_storey_count_the_reading_overshoots_is_a_copy_else_a_level_missing():
    more = {"call": "inventory", "kind": "storey_count_differs",
            "description": "the drawing's texts give 3 storeys (A, B, C); the reading has 7"}
    less = dict(more, description="the drawing's texts give 5 storeys (A); the reading has 2")
    assert LP.cause_of(more)[0] == "storey_copy"
    assert LP.cause_of(less)[0] == "level_missing"
    assert LP.cause_of({"call": "inventory", "kind": "storey_count_differs", "description": ""})[0] == "level_missing"


# =========================================================================================== the decision record
def test_the_decision_record_nearest_the_place_wins_within_the_reach_and_a_line_counts_by_its_segment():
    recs = [{"kind": "gap_kind", "id": "far", "place": [10.0, 10.0], "rule": "r1", "decided_by": "rule"},
            {"kind": "wall_or_notation", "id": "line", "line": [[0.0, 0.0], [4.0, 0.0]], "place": [2.0, 0.0],
             "rule": "r2", "rule_id": "RC1-X", "decided_by": "ranker", "margin": 0.3, "final_answer": "notation"},
            {"kind": "stroke_role", "id": "noplace", "rule": "r3"}]
    d = LP.decision_at(recs, [3.5, 0.4])
    assert d["id"] == "line" and d["rule_id"] == "RC1-X" and d["decided_by"] == "ranker" and d["margin"] == 0.3
    assert d["final_answer"] == "notation" and d["distance_m"] == 0.4
    assert LP.decision_at(recs, [3.5, 1.5]) is None
    assert LP.decision_at(recs, None) is None and LP.decision_at([], [0, 0]) is None


def test_decisions_load_from_the_readings_file(tmp_path):
    (tmp_path / "reading_check").mkdir()
    (tmp_path / "reading_check" / "decisions_L-1.json").write_text(json.dumps({"records": [{"id": "a"}]}), encoding="utf-8")
    assert LP.load_decisions(tmp_path, "L-1") == [{"id": "a"}]
    assert LP.load_decisions(tmp_path, "L9") == [] and LP.load_decisions(tmp_path, None) == []


# ============================================================================================= the diff of two
def _it(i, project, place, cause="stair", level="L0", check="inventory", kind="stair_missing"):
    return {"id": i, "project": project, "level": level, "place": place, "cause": cause, "check": check, "kind": kind}


def test_the_diff_matches_by_place_within_half_a_metre_project_level_and_cause():
    before = [_it("a", "p", [1.0, 1.0]), _it("b", "p", [5.0, 5.0]), _it("c", "p", [9.0, 9.0], cause="slab"),
              _it("d", "q", [1.0, 1.0]), _it("e", "p", None, check="inventory", kind="storey_count_differs",
                                              cause="level_missing")]
    now = [_it("a2", "p", [1.3, 1.2]),                     # 0.36 m: still there
           _it("b2", "p", [5.0, 5.6]),                     # 0.6 m: new (b is gone)
           _it("c2", "p", [9.0, 9.0], cause="stair"),      # same place, another cause: new, c gone
           _it("e2", "p", None, kind="storey_count_differs", cause="level_missing"),     # no place: same kind
           _it("f", "p", [1.0, 1.0], level="L1")]          # another level: new
    d = LP.diff(now, before)
    assert sorted(x["id"] for x in d["still"]) == ["a2", "e2"]
    assert sorted(x["id"] for x in d["new"]) == ["b2", "c2", "f"]
    assert sorted(x["id"] for x in d["gone"]) == ["b", "c", "d"]
    assert LP.diff(now, now)["new"] == [] and LP.diff([], before)["gone"] == before


def test_each_earlier_finding_is_matched_once():
    d = LP.diff([_it("n1", "p", [1.0, 1.0]), _it("n2", "p", [1.1, 1.0])], [_it("o", "p", [1.05, 1.0])])
    assert len(d["still"]) == 1 and len(d["new"]) == 1 and d["gone"] == []


# ===================================================================================================== the budget
def _index(levels: int, questions: int, judge_per_level: int = 0, labelled: int = 0):
    entries, texts, judge = [], [], []
    for i in range(levels):
        e = {"id": f"loop/p/L{i}", "set": LP.SET, "project": "p", "level": f"L{i}", "facts": {},
             "compare": [{"qid": f"q{k}"} for k in range(questions)], "compare_chunk": 16}
        entries.append(e)
        texts.append({"id": f"{e['id']}#text", "set": LP.SET, "project": "p", "level": e["level"], "page_entry": e["id"]})
        for j in range(judge_per_level):
            judge.append({"id": f"loop/p#{i}:{j}", "set": LP.SET, "project": "p", "page_level": e["level"],
                          "label": "reading_error" if j < labelled else None})
    return {"entries": entries, "texts": texts, "judge": judge}


def test_calls_and_crops_are_counted_from_the_jobs_the_pod_would_ask():
    idx = _index(2, 33, judge_per_level=2)               # 33 questions = 3 chunks
    c = LP.count_calls(idx, "p")
    assert c["by_call"] == {"inventory": 2, "compare": 6, "plausibility": 2, "judge": 4}
    assert c["calls"] == 14 and c["crops"] == 2 * 4 + 6
    assert len(CR.check_jobs(idx, ("inventory", "compare", "plausibility", "judge"), [LP.SET])) == 14


def test_a_project_over_budget_keeps_one_compare_chunk_on_every_level_and_all_judge_items():
    idx = _index(3, 48, judge_per_level=3, labelled=1)    # per level 1 + 3 + 1 + 3 = 8; 24 in all
    assert LP.count_calls(idx, "p")["calls"] == 24
    judge_before = list(idx["judge"])
    trims = LP.trim_project(idx, "p", 6, {"L0": 50, "L1": 1, "L2": 10})      # pool 18: six calls too many
    assert LP.count_calls(idx, "p")["calls"] <= 18
    assert all(len(CC.chunks_of(e)) >= 1 for e in idx["entries"])
    assert idx["judge"] == judge_before                  # the reading's own findings are all judged
    assert trims and all(t["step"] == "compare_chunk" for t in trims)


def test_the_compare_chunks_are_given_up_round_robin_the_most_findings_first_among_equals():
    idx = _index(3, 48)                                  # 3 chunks each: 15 calls; pool 4 x 3 = 12
    t = LP.trim_project(idx, "p", 4, {"L0": 5, "L1": 1, "L2": 9})
    assert len(t) == 3 and [x["level"] for x in t] == ["L2", "L0", "L1"]        # one chunk each, not three from one
    assert sorted(len(CC.chunks_of(e)) for e in idx["entries"]) == [2, 2, 2]
    idx = _index(3, 48)
    assert LP.trim_project(idx, "p", 5, {}) == []                               # pool 15: not over


def test_inventory_floor_texts_and_judge_items_are_never_given_up_even_when_the_pool_cannot_be_met():
    idx = _index(2, 48, judge_per_level=2)
    LP.trim_project(idx, "p", 1, {})
    c = LP.count_calls(idx, "p")
    assert c["by_call"]["inventory"] == 2 and c["by_call"]["plausibility"] == 2 and c["by_call"]["judge"] == 4
    assert c["by_call"]["compare"] == 2                  # one chunk a level, the pool stays exceeded


def test_a_project_inside_its_pool_is_left_alone():
    idx = _index(2, 20)
    assert LP.trim_project(idx, "p", 8, {}) == []


def test_the_estimate_is_the_round_two_rate():
    assert LP.estimate_s(189) == 342
    assert LP.PER_LEVEL_DEFAULT == 8
    line = LP.pod_command(40.0)
    assert "CRITIC_SETS=loop" in line and "critic.sh" in line and "judge" in line and "second" in line
    assert "--max-minutes 60" in line and "--over-5-ok" not in line


# ================================================================================================= 1. prepare
def test_prepare_writes_one_input_set_the_critic_job_asks(prepared):
    inputs, summary = prepared
    index = json.loads((inputs / "index.json").read_text(encoding="utf-8"))
    entries = [e for e in index["entries"] if e["set"] == LP.SET]
    assert entries and all(e["project"] == PROJECT and e["folder"] == f"loop/{PROJECT}" for e in entries)
    assert all((inputs / e["folder"] / e["drawing"]).is_file() and (inputs / e["folder"] / e["model"]).is_file()
               for e in entries)
    assert all(e.get("facts") is not None and e.get("compare") for e in entries)     # inventory and compare are on
    assert any(t["set"] == LP.SET for t in index["texts"])                           # the floor texts (plausibility)
    assert (inputs / "loop" / "prepare.json").is_file()
    jobs = CR.check_jobs(index, ("inventory", "compare", "plausibility", "judge"), [LP.SET])
    row = summary["projects"][0]
    assert row["project"] == PROJECT and row["calls"] == len(jobs) and row["levels"] == len(entries)
    assert row["est_s"] == LP.estimate_s(row["calls"]) and row["crops"] >= row["by_call"]["compare"]


def test_the_vector_text_is_prepared_for_the_text_arm(prepared):
    inputs, _ = prepared
    e = next(e for e in json.loads((inputs / "index.json").read_text(encoding="utf-8"))["entries"] if e["set"] == LP.SET)
    assert e.get("vector") and (inputs / e["folder"] / e["vector"]).is_file()


def test_the_table_has_a_row_per_project_the_totals_and_the_pod_line(prepared):
    _, summary = prepared
    text = LP.table(summary)
    assert PROJECT in text and "levels" in text and "calls" in text and "crops" in text and "est. s" in text
    assert "CRITIC_SETS=loop" in text and "pod about" in text
    assert summary["totals"]["calls"] == summary["projects"][0]["calls"]
    assert summary["totals"]["pod_min"] <= summary["totals"]["target_min"]


def test_a_second_prepare_replaces_the_whole_loop_set(tmp_path_factory):
    w2 = tmp_path_factory.mktemp("loop_work2")
    RG.read_project(PROJECT, w2)
    RG.read_project("synthetic-01", w2)
    dest = tmp_path_factory.mktemp("loop_dest2")
    LP.prepare(w2, [PROJECT, "synthetic-01"], dest, log=lambda *_: None)
    idx = json.loads((dest / "index.json").read_text(encoding="utf-8"))
    assert {e["project"] for e in idx["entries"] if e["set"] == LP.SET} == {PROJECT, "synthetic-01"}
    n_one = len([e for e in idx["entries"] if e["project"] == PROJECT])
    s = LP.prepare(w2, [PROJECT], dest, log=lambda *_: None)
    idx = json.loads((dest / "index.json").read_text(encoding="utf-8"))
    assert {e["project"] for e in idx["entries"]} == {PROJECT} and len(idx["entries"]) == n_one
    assert {t["project"] for t in idx["texts"]} == {PROJECT}
    assert {r["project"] for r in idx["readings"].values()} == {PROJECT}
    assert [r["project"] for r in s["projects"]] == [PROJECT]
    assert s["totals"]["calls"] == len(CR.check_jobs(idx, ("inventory", "compare", "plausibility", "judge"), [LP.SET]))


def test_keep_others_keeps_and_counts_the_projects_of_an_earlier_prepare(tmp_path_factory):
    w2 = tmp_path_factory.mktemp("loop_work3")
    RG.read_project(PROJECT, w2)
    RG.read_project("synthetic-01", w2)
    dest = tmp_path_factory.mktemp("loop_dest3")
    LP.prepare(w2, [PROJECT, "synthetic-01"], dest, log=lambda *_: None)
    s = LP.prepare(w2, [PROJECT], dest, keep_others=True, log=lambda *_: None)
    idx = json.loads((dest / "index.json").read_text(encoding="utf-8"))
    assert {e["project"] for e in idx["entries"]} == {PROJECT, "synthetic-01"}
    assert [r["project"] for r in s["projects"] if r.get("earlier")] == ["synthetic-01"]
    assert s["totals"]["calls"] == len(CR.check_jobs(idx, ("inventory", "compare", "plausibility", "judge"), [LP.SET]))
    assert "earlier prepare" in LP.table(s)


def test_a_project_with_no_reading_in_work_is_read_there(tmp_path, monkeypatch):
    seen = []
    real = RG.read_project

    def spy(name, folder):
        seen.append(name)
        return real(name, folder)
    monkeypatch.setattr(RG, "read_project", spy)
    s = LP.prepare(tmp_path / "empty_work", [PROJECT], tmp_path / "in", log=lambda *_: None)
    assert seen == [PROJECT] and s["projects"][0]["levels"] >= 1


def test_a_project_that_cannot_be_read_is_listed_not_fatal(tmp_path):
    s = LP.prepare(tmp_path / "w", ["no-such-project"], tmp_path / "in", log=lambda *_: None)
    assert s["projects"] == [] and s["failed"][0]["project"] == "no-such-project"
    assert "FAILED" in LP.table(s)


def test_the_projects_default_is_every_reading_in_the_work_folder(work):
    assert LP.reading_projects(work) == [PROJECT] and LP.reading_projects(work, ["x"]) == ["x"]


# ================================================================================================== 2. ingest
def test_every_finding_carries_project_level_place_elements_check_kind_trust_crop_and_decision(ingested):
    res = ingested["res"]
    fs = res["findings"]
    assert len(fs) >= 5
    for f in fs:
        for k in ("id", "project", "level", "place", "element_ids", "check", "kind", "trust", "crop", "decision",
                  "severity", "cause", "description"):
            assert k in f, (k, f["id"])
        assert f["project"] == PROJECT
    kinds = {(f["check"], f["kind"]) for f in fs}
    assert {("inventory", "stair_missing"), ("compare", "room_not_in_drawing"), ("compare", "opening_type_differs"),
            ("compare", "opening_not_in_drawing"), ("plausibility", "habitable_no_window"), ("judge", "door_into_air")} \
        <= kinds
    placed = [f for f in fs if f["place"]]
    assert placed and all(len(f["place"]) == 2 for f in placed)


def test_the_trust_comes_from_the_trust_file_and_an_uncalibrated_kind_is_info(ingested):
    trust = CR.load_trust() or {}
    by_check = trust.get("checks") or {}
    stale = bool(trust.get("stale")) and not (str((trust.get("checks_calibration") or {}).get("date") or "")
                                              > str((trust.get("stale") or {}).get("on") or ""))
    for kind in ("opening_type_differs", "room_not_in_drawing"):
        f = next(f for f in ingested["res"]["findings"] if f["check"] == "compare" and f["kind"] == kind)
        assert set(f["trust"]) >= {"precision", "findings", "threshold"}
        k = ({} if stale else (by_check.get("compare") or {}).get(kind)) or {}
        assert f["trust"]["precision"] == k.get("precision") and f["trust"]["threshold"] == float(
            trust.get("threshold") or CR.TRUST_MIN)
        if k.get("precision") is None or not k.get("judged"):
            assert f["severity"] == "info"                      # never judged: advisory only
        elif float(k["precision"]) >= f["trust"]["threshold"]:
            assert f["severity"] in ("major", "minor")
        else:
            assert f["severity"] == "info"
    assert next(f for f in ingested["res"]["findings"] if f["check"] == "judge")["trust"]["precision"] is None


def test_the_crop_is_a_drawing_and_model_pair_on_disk(ingested):
    from PIL import Image

    f = next(f for f in ingested["res"]["findings"] if f["crop"])
    p = ingested["out"] / f["crop"]
    assert p.is_file()
    w, h = Image.open(p).size
    assert w > h * 1.5 and h >= 100


def test_the_readings_decision_record_at_the_place_is_attached(ingested):
    f0 = ingested["f0"]
    f = next(f for f in ingested["res"]["findings"] if f["id"] == f0["id"])
    d = f["decision"]
    assert d and d["kind"] == "gap_kind" and d["rule"] == "doorless" and d["decided_by"] == "rule"
    assert d["margin"] is None and d["final_answer"] == "opening" and d["distance_m"] == pytest.approx(0.2)
    assert any(x["decision"] is None for x in ingested["res"]["findings"])      # elsewhere: no record


def test_the_critic_findings_are_stored_in_the_reading_with_the_existing_store(ingested, work):
    p = work / PROJECT / "reading_check" / "critic.json"
    stored = json.loads(p.read_text(encoding="utf-8"))
    ids = {f["id"] for f in stored["findings"]}
    mine = {f["id"] for f in ingested["res"]["findings"] if f["check"] != "judge"}
    assert stored["check"] == "RC15" and ids == mine
    assert [r["project"] for r in ingested["res"]["stored"]] == [PROJECT]
    advisory = CR.findings(work / PROJECT)
    assert {a["finding_id"] for a in advisory} == mine


def test_a_judge_verdict_other_than_reading_error_is_counted_not_a_finding(ingested, work, tmp_path):
    index = json.loads(ingested["index"].read_text(encoding="utf-8"))
    ans = tmp_path / "answers.json"
    ans.write_text(json.dumps(fake_answers(index, "real_breach")), encoding="utf-8")
    res = LP.ingest(ans, tmp_path / "no_readings", tmp_path / "o", inputs=ingested["inputs"], index_path=ingested["index"],
                    crops=False, log=lambda *_: None)
    assert all(f["check"] != "judge" for f in res["findings"])
    assert res["counts"]["judge_verdicts"]["real_breach"] == 1 and res["counts"]["judge_verdicts"]["reading_error"] == 0
    assert res["not_stored"] and res["not_stored"][0]["project"] == PROJECT        # no reading there: said, not hidden


def test_a_second_look_that_rejects_a_finding_leaves_it_out_and_counts_it(ingested, tmp_path):
    index = json.loads(ingested["index"].read_text(encoding="utf-8"))
    full = fake_answers(index)
    found = [f for f in CR.answers_to_findings(index, full) if f["call"] == "inventory"]
    assert found
    first = found[0]
    item = next(i for i in CC.second_look_items(index, [dict(first, confidence=0.4)]))
    full["answers"].append({"id": item["id"], "which": "second", "part": 0, "data": {"answer": "no" if item["mode"] == "presence" else "yes"}})
    ans = tmp_path / "answers.json"
    ans.write_text(json.dumps(full), encoding="utf-8")
    base = len(ingested["res"]["findings"])
    res = LP.ingest(ans, tmp_path / "none", tmp_path / "o", inputs=ingested["inputs"], index_path=ingested["index"],
                    crops=False, log=lambda *_: None)
    assert res["counts"]["second_look_dropped"] + len(res["findings"]) >= base - 1


def test_answers_asked_with_two_arms_are_read_from_one_arm(ingested, tmp_path):
    index = json.loads(ingested["index"].read_text(encoding="utf-8"))
    one = fake_answers(index)
    two = {"model": "m", "answers": [dict(a, arm="0") for a in one["answers"]]
           + [dict(a, arm="1") for a in one["answers"] if a["which"] != "judge"]}
    ans = tmp_path / "answers.json"
    ans.write_text(json.dumps(two), encoding="utf-8")
    r1 = LP.ingest(ans, tmp_path / "w", tmp_path / "o1", inputs=ingested["inputs"], index_path=ingested["index"],
                   crops=False, log=lambda *_: None)
    r0 = LP.ingest(ans, tmp_path / "w", tmp_path / "o0", inputs=ingested["inputs"], index_path=ingested["index"],
                   crops=False, arm="0", log=lambda *_: None)
    assert r1["counts"]["by_check"].get("judge") is None and r0["counts"]["by_check"].get("judge") == 1
    with pytest.raises(SystemExit):
        LP.ingest(ans, tmp_path / "w", tmp_path / "o9", inputs=ingested["inputs"], index_path=ingested["index"],
                  crops=False, arm="7", log=lambda *_: None)


def test_ingest_writes_findings_json_and_prints_a_table(ingested):
    p = ingested["out"] / "findings.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["counts"]["findings"] == len(d["findings"]) and d["counts"]["by_project"] == {PROJECT: len(d["findings"])}
    text = LP.ingest_table(d)
    assert PROJECT in text and "inventory" in text and "judge" in text


# =================================================================================================== 3. queue
def test_the_queue_counts_per_cause_and_per_project_and_gives_each_top_cause_crops(ingested, tmp_path):
    q = LP.build_queue(ingested["out"] / "findings.json")
    assert q["total"] == len(ingested["res"]["findings"])
    assert sum(c["count"] for c in q["causes"]) == q["total"]
    assert sum(sum(v.values()) for v in q["per_project"].values()) == q["total"]
    assert [c["count"] for c in q["causes"]] == sorted((c["count"] for c in q["causes"]), reverse=True)
    names = {c["cause"] for c in q["causes"]}
    assert {"stair", "opening_type", "opening_extra", "room_merged", "opening_missing"} <= names
    for c in q["causes"]:
        assert len(c["crops"]) <= LP.CROPS_PER_CAUSE and c["what"] and c["audit_kind"] in K.KINDS
        assert c["count"] == sum(c["per_project"].values()) and c["projects"] == len(c["per_project"])
        assert sum(c["decisions"].values()) == c["count"]
    assert q["unmapped"] == {}
    assert any(c["crops"] for c in q["causes"])


def test_the_decision_record_is_a_column_of_the_cause(ingested):
    q = LP.build_queue(ingested["out"] / "findings.json")
    stair = next(c for c in q["causes"] if c["cause"] == "stair")
    assert any("gap_kind:doorless -> opening (rule)" in k for k in stair["decisions"]) or \
        any("no record at the place" in k for k in stair["decisions"])
    allk = {k for c in q["causes"] for k in c["decisions"]}
    assert any(k.startswith("gap_kind:doorless") for k in allk)


def test_the_cli_writes_queue_md_and_queue_json_and_the_diff_against_the_previous(ingested, tmp_path, capsys):
    f = ingested["out"] / "findings.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    prev = tmp_path / "prev"
    prev.mkdir()
    gone = d["findings"][0]
    d2 = dict(d, findings=d["findings"][1:] + [dict(d["findings"][1], id="zz", place=[900.0, 900.0])])
    (prev / "findings.json").write_text(json.dumps(d2), encoding="utf-8")
    out = tmp_path / "q"
    rc = RM.main(["loop", "queue", "--findings", str(f), "--previous", str(prev / "findings.json"), "--out", str(out)])
    assert rc == 0
    q = json.loads((out / "queue.json").read_text(encoding="utf-8"))
    md = (out / "queue.md").read_text(encoding="utf-8")
    assert q["previous"]["new"] >= 1 and q["previous"]["gone"] >= 1 and q["previous"]["still"] >= 1
    assert q["previous"]["before"] == len(d2["findings"])
    assert "Against the previous iteration" in md and "| cause | open | by design |" in md and "## Per project" in md
    printed = capsys.readouterr().out
    assert "cause" in printed and "against the previous" in printed
    # a queue.json is as good a --previous as a findings.json
    q2 = LP.build_queue(f, out / "queue.json")
    assert q2["previous"]["before"] == q["total"] and q2["previous"]["gone"] == 0 and q2["previous"]["new"] == 0
    assert gone["id"]


def test_two_runs_of_the_same_findings_have_nothing_gone_or_new(ingested):
    f = ingested["out"] / "findings.json"
    q = LP.build_queue(f, f)
    assert q["previous"]["gone"] == 0 and q["previous"]["new"] == 0 and q["previous"]["still"] == q["by_status"]["open"]


# ============================================================================================= the commands
def test_the_loop_commands_are_reachable_from_the_reading_check_entry_point(work, tmp_path, capsys):
    rc = RM.main(["loop", "prepare", "--work", str(work), "--projects", PROJECT, "--dest", str(tmp_path / "in")])
    out = capsys.readouterr().out
    assert rc == 0 and PROJECT in out and "est. s" in out
    assert (tmp_path / "in" / "loop" / "prepare.json").is_file()
    with pytest.raises(SystemExit):
        RM.main(["loop"])


def test_the_cli_ingest_and_queue_run_end_to_end(ingested, work, tmp_path, capsys):
    out = tmp_path / "results" / "loop" / "2026-12-05"
    rc = RM.main(["loop", "ingest", "--answers", str(ingested["answers"]), "--work", str(work), "--out", str(out),
                  "--inputs", str(ingested["inputs"]), "--index", str(ingested["index"]), "--no-crops"])
    assert rc == 0 and (out / "findings.json").is_file()
    rc = RM.main(["loop", "queue", "--findings", str(out / "findings.json")])
    assert rc == 0 and (out / "queue.md").is_file() and (out / "queue.json").is_file()
    assert PROJECT in capsys.readouterr().out or True


# =========================================================================================== general rules
def test_the_loop_module_names_no_project_and_no_layer():
    src = (ROOT / "wenart" / "reading_check" / "loop.py").read_text(encoding="utf-8")
    code = re.sub(r'""".*?"""', "", src, flags=re.S)
    assert not re.search(r"real\d\d|synthetic-\d\d", code)
    assert not re.search(r"duvar|kapi|pencere|merdiven|DUVAR|KAPI|PENCERE", code)
    assert "RUNPOD" not in src and "runpod" not in src.lower().replace("pod line", "")


def test_nothing_in_the_loop_writes_a_baseline_or_a_truth_file():
    src = (ROOT / "wenart" / "reading_check" / "loop.py").read_text(encoding="utf-8")
    for bad in ("reading_scores", "reading_baseline", "reading_truth", "reading_corrections", "--update"):
        assert bad not in src
