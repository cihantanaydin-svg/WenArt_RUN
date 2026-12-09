"""Round R3 (9 Dec 2026; phase 2 of docs/roadmap_structure.md): the reader on a fresh reading.

Items: 1 the packet runs on a fresh reading by default; 2 finding ids the reader can point at; 3 fit rules for the finding kinds the readers
met; 4 the arrival and same-place checks after the pins; 5 rooms and openings the reader sees (MTEXT, labels, room_add from an image box,
the merge of two openings); 6 line_role on an image box and the hull_wall completion that names a line. The test case is the synthetic
project of the earlier rounds (``synthetic-43-storey-twice``), read by the pipeline's own stages; no pod, no model, no network.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from wenart import reading_agent as RA
from wenart.ingest import pipeline as P
from wenart.reading_agent import fresh as FR
from wenart.reading_agent import packet as PK
from wenart.reading_agent import source as SR

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "synthetic-43-storey-twice"
PROJECTS = ROOT / "projects"
pytestmark = pytest.mark.skipif(not (PROJECTS / PROJECT).exists(), reason=f"projects/{PROJECT} not present")


@pytest.fixture(scope="module")
def reading(tmp_path_factory):
    """The fresh reading of the synthetic project (the pipeline's own stages, no AI answers)."""
    out = tmp_path_factory.mktemp("r3reading") / PROJECT
    out.mkdir(parents=True)
    P.run_project(PROJECTS / PROJECT, out, no_ai=True)
    return out


def quiet(*_a, **_k) -> None:
    return None


SC_ID = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.:\-]{0,79}$")      # the strict id format (``schemas.ID_RE``)


# ----------------------------------------------------------------------------------------------- item 1: a fresh reading
def test_item1_same_commit_is_a_prefix_match_and_unknown_never_matches():
    assert FR.same_commit("acd95e6d", "acd95e6") and FR.same_commit("acd95e6", "acd95e6d")
    assert not FR.same_commit("acd95e6d", "88937128")
    assert not FR.same_commit(None, "acd95e6d") and not FR.same_commit("unknown", "unknown") and not FR.same_commit("", "")


def test_item1_a_work_folder_is_reused_only_at_the_same_commit(reading, tmp_path):
    work = tmp_path / "w"
    shutil.copytree(reading, FR.outputs_of(work, PROJECT))
    sheets = FR.outputs_of(work, PROJECT) / "sheets.json"
    doc = json.loads(sheets.read_text(encoding="utf-8"))
    doc["code_commit"] = "aaaaaaaa"
    sheets.write_text(json.dumps(doc), encoding="utf-8")
    assert FR.reusable(FR.outputs_of(work, PROJECT), "aaaaaaaa") and not FR.reusable(FR.outputs_of(work, PROJECT), "bbbbbbbb")
    assert not FR.reusable(tmp_path / "nothing", "aaaaaaaa"), "no reading in the folder"
    calls: list = []

    def ingest(project, w):
        calls.append(project)
        return reading
    doc["code_commit"] = FR.head() or "unknown"
    sheets.write_text(json.dumps(doc), encoding="utf-8")
    if FR.head():
        folder, how = FR.fresh_reading(PROJECT, work, PROJECTS, log=quiet, ingest=ingest)
        assert how == "reused" and not calls and folder == FR.outputs_of(work, PROJECT)
    doc["code_commit"] = "ffffffff"
    sheets.write_text(json.dumps(doc), encoding="utf-8")
    folder, how = FR.fresh_reading(PROJECT, work, PROJECTS, log=quiet, ingest=ingest)
    assert how == "run" and calls == [PROJECT], "another commit: the ingest runs"


def test_item1_the_packet_runs_on_a_fresh_reading_by_default_and_names_it(reading, tmp_path):
    out = tmp_path / PROJECT
    m = PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w",
                ingest=lambda project, w: reading)
    assert m["source"] == "fresh" and m["reading_kind"] == "fresh" and "the project's own ingest" in m["reading_how"]
    assert any((out / "reading" / "reading_check").glob("decisions_*.json")), "the decisions files of a fresh reading"
    draft = json.loads((out / "draft.json").read_text(encoding="utf-8"))
    assert draft["source"] == "fresh" and any(per["line_sets"].get("count") for per in draft["per_level"].values()), "line sets"
    assert "(fresh: " in (out / "packet.md").read_text(encoding="utf-8") and "STORED reading" not in (out / "packet.md").read_text(encoding="utf-8")


def test_item1_a_named_reading_is_used_and_the_stored_one_only_with_stored(reading, tmp_path):
    called: list = []
    out = tmp_path / "named"
    out.mkdir()
    rdir, kind, how = PK.materialise_reading(PROJECT, out, reading, ingest=lambda *a: called.append(a))
    assert kind == "fresh" and "--reading" in how and not called
    out2 = tmp_path / "stored"
    out2.mkdir()
    rdir, kind, how = PK.materialise_reading("synthetic-01", out2, None, stored=True, ingest=lambda *a: called.append(a))
    assert kind == "stored" and "results/readings" in how and not called
    assert (rdir / "building.json").is_file() and not list((rdir / "reading_check").glob("decisions_*.json")) if (rdir / "reading_check").is_dir() else True


def test_item1_a_stored_packet_says_so_and_a_later_round_keeps_the_reading(reading, tmp_path):
    out = tmp_path / PROJECT
    calls: list = []
    PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w",
            ingest=lambda project, w: reading)
    (out / "round1").mkdir()
    (out / "round1" / "feedback.md").write_text("# feedback\n", encoding="utf-8")
    m = PK.make(PROJECT, out, round_n=2, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet,
                ingest=lambda *a: calls.append(a) or reading)
    assert not calls and m["source"] == "fresh" and "kept" in m["reading_how"], "round 2 reads the same reading again"
    stored = tmp_path / "stored"
    stored.mkdir()
    shutil.copytree(out / "reading", stored / "reading")
    for f in (stored / "reading" / "reading_check").glob("decisions_*.json"):
        f.unlink()
    rdir, kind, how = PK.materialise_reading(PROJECT, stored, None, round_n=2)
    assert kind == "stored"


def test_item1_the_cli_has_stored_and_work_and_refuses_both_readings():
    from wenart.reading_agent import __main__ as M

    assert M.main(["packet", "--project", PROJECT, "--out", "/nonexistent/x", "--stored", "--reading", "/tmp/x"]) == 2


# ================================================================================================================ item 2: finding ids
def _sq(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _building2():
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}],
            "openings": [{"id": "d_L0_001", "level_id": "L0", "type": "door", "center": [7.0, 5.0], "width": 0.9},
                         {"id": "d_L0_002", "level_id": "L0", "type": "door", "center": [7.0, 6.0], "width": 1.0}],
            "walls": [{"id": "w_L0_001", "level_id": "L0", "start": [4.0, 5.0], "end": [6.0, 5.0], "thickness": 0.2}],
            "rooms": [{"id": "r_L0_001", "level_id": "L0", "room_type": "hall", "label": "HOL", "polygon": _sq(3, 3, 9, 8)}],
            "level_marks": [], "documents": [], "furniture": []}


LOOP_ID = "loop/p/L0#text|inventory|P5:d_L0_001"


def _loop_draft(rows):
    from wenart.reading_agent import draft as DR

    return {"self_check": {"findings": []}, "per_level": {}, "levels": [], "stairs": [], "completions": [], "regions": [],
            "loop_findings": {"open": len(rows), "rows": DR.loop_rows(rows)}}


def _loop_finding(**kw):
    return dict({"id": LOOP_ID, "level": "L0", "place": [7.0, 5.0], "check": "inventory", "kind": "lift_door_into_flat", "cause": "door",
                 "status": "open", "description": "a lift door into a flat", "element_ids": ["d_L0_001"], "confidence": 0.7}, **kw)


def test_item2_every_loop_finding_has_a_packet_id_and_keeps_the_loops_own():
    from wenart.reading_agent import draft as DR

    rows = DR.loop_rows([_loop_finding(), _loop_finding(id="loop/p/L0#text|inventory|P5:other", cause="slab")])
    assert [r["id"] for r in rows] == ["lf_001", "lf_002"] and {r["loop_id"] for r in rows} == {LOOP_ID, "loop/p/L0#text|inventory|P5:other"}
    assert all(SC_ID.match(r["id"]) for r in rows), "the packet id fits the strict id format"
    assert not SC_ID.match(LOOP_ID), "the loop's own id does not"


def test_item2_the_question_of_a_finding_names_its_packet_id():
    from wenart.reading_agent import questions as QS
    from wenart.reading_agent.source import Source

    src = Source("p", _building2(), {})
    draft = _loop_draft([_loop_finding()])
    qs = QS.build(src, draft, RA.params())
    q = next(x for x in qs if x["kind"] == "loop_finding")
    assert q["finding"] == "lf_001" and q["loop_id"] == LOOP_ID


def _cx2(extra_rows=()):
    from wenart.reading_agent import questions as QS
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    src = Source("p", _building2(), {})
    draft = _loop_draft([_loop_finding(), *extra_rows])
    draft["self_check"]["findings"] = [{"id": "sc001", "check": "RC14", "severity": "major", "level": "L0", "message": "m", "advisory": False,
                                        "element_ids": [], "place": None}]
    qs = QS.build(src, draft, RA.params())
    return VF.Ctx(src, draft, qs, VF.params()), qs


def _verdict(cx, finding, evidence=("d_L0_001",)):
    from wenart.reading_agent import verify as VF

    return VF.v_finding_verdict(cx, {"id": "f", "kind": "finding_verdict", "points_at": list(evidence),
                                     "answer": {"finding": finding, "verdict": "false", "because": "the hall holds the lift door and the flat doors"}})


def test_item2_a_verdict_names_the_packet_id_or_the_question_and_code_maps_it_to_the_loops_id():
    cx, qs = _cx2()
    qid = next(q["id"] for q in qs if q["kind"] == "loop_finding")
    for name in ("lf_001", qid):
        verdict, msg, checks, effect, changes = _verdict(cx, name)
        assert verdict != "rejected", (name, msg)
        assert effect["finding"] == "lf_001" and effect["loop_id"] == LOOP_ID and effect["fingerprint"]["id"] == LOOP_ID
        assert effect["fingerprint"]["packet_id"] == "lf_001" and effect["source"] == "loop"
        if name == qid:
            assert effect["asked_as"] == qid
    sc = next(q["id"] for q in qs if q["kind"] == "self_check")
    assert _verdict(cx, "sc001", ("w_L0_001",))[3]["source"] == "self_check"
    assert _verdict(cx, sc, ("w_L0_001",))[3]["finding"] == "sc001"


def test_item2_a_question_that_is_no_finding_and_an_unknown_id_are_refused():
    from wenart.reading_agent import verify as VF

    cx, qs = _cx2()
    with pytest.raises(VF.Reject):
        _verdict(cx, "lf_099")
    cx.questions["q900"] = {"id": "q900", "kind": "stair", "points_at": ["w_L0_001"]}
    with pytest.raises(VF.Reject, match="not a finding"):
        _verdict(cx, "q900")


def test_item2_finding_verdicts_json_carries_the_loops_own_id_for_a_loop_finding(tmp_path):
    from wenart.reading_agent import apply as AP
    from wenart.reading_agent import verify as VF
    from wenart.reading_check import loop as LP
    from wenart.schema import contracts as C

    cx, qs = _cx2()
    verdict, msg, checks, effect, changes = _verdict(cx, "lf_001")
    assert verdict != VF.REJECTED and effect["fit_rule"], effect
    doc = AP.accepted_doc({"project": "p", "round": 1, "model": "m", "verdicts": [
        {"id": "p001", "kind": "finding_verdict", "points_at": ["d_L0_001"], "answer": {}, "reason_given": "r", "confidence": 0.7, "verdict": verdict,
         "label": "inferred", "message": msg, "effect": effect, "changes_draft": changes}]})
    rows = AP.finding_verdict_rows(doc)
    assert rows[0]["finding"] == LOOP_ID, "the loop matches by its own id"
    C.enforce(C.check_finding_verdicts_doc({"project": "p", "round": 1, "model": "m", "verdicts": rows}), "finding_verdicts.json")
    recs = [dict(_loop_finding(), status="open")]
    assert LP.mark_refuted_by_agent(recs, rows) == 1 and recs[0]["status"] == "refuted_by_agent"
