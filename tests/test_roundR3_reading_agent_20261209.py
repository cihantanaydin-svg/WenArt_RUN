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


# ================================================================================================================ item 3: fit rules
from types import SimpleNamespace  # noqa: E402


def _b3():
    def room(rid, lv, label, rtype, x0, y0, x1, y1):
        return {"id": rid, "level_id": lv, "room_type": rtype, "label": label, "polygon": _sq(x0, y0, x1, y1)}

    def door(oid, lv, c, w=1.0, tag=True, **kw):
        o = {"id": oid, "level_id": lv, "type": "door", "center": c, "width": w}
        if tag:
            o["size_tag"] = {"text": "100/210", "w": w}
        o.update(kw)
        return o
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}],
            "walls": [], "level_marks": [], "documents": [],
            "rooms": [room("r_L0_hall", "L0", "HOL", "hall", 0, 0, 6, 6), room("r_L0_lift", "L0", "Lift", "shaft", 6, 0, 8, 2),
                      room("r_L1_lift", "L1", "Lift", "shaft", 6, 0, 8, 2), room("r_L1_bed", "L1", "Bedroom", "bedroom", 10, 0, 14, 4),
                      room("r_L1_hall", "L1", "HOL", "hall", 0, 0, 6, 6), room("r_L1_sala", "L1", "Salon", "living", 20, 0, 26, 6)],
            "openings": [door("d_a", "L0", [0.0, 3.0], w=1.1), door("d_b", "L0", [6.0, 4.0], w=1.1), door("d_c", "L0", [3.0, 0.0], w=0.8, tag=False),
                         door("d_i1", "L0", [30.0, 2.0], w=0.9), door("d_i2", "L0", [30.0, 4.0], w=0.9),
                         door("d_lift", "L0", [6.0, 1.0], w=1.4, tag=False, lift_door=True), door("d_x", "L1", [0.0, 3.0], w=1.1), door("d_j1", "L1", [30.0, 2.0], w=0.9), door("d_j2", "L1", [30.0, 4.0], w=0.9),
                         door("d_sala", "L1", [20.0, 3.0])],
            "furniture": [{"id": "f_L1_s", "type": "stair", "level_id": "L1", "footprint": {"center": [3.0, 3.0], "size": [1.0, 3.0]}}],
            "site": {"outdoor_spaces": [{"id": "os_L0_bal", "level_id": "L0", "kind": "balcony", "label": "Balcony",
                                         "polygon": _sq(0, -2, 4, 0)}]}}


def _cx3(sc=(), loop=()):
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    src = Source("p", _b3(), {})
    rows = [dict(r, id=f"sc{k + 1:03d}", advisory=False, severity=r.get("severity", "major")) for k, r in enumerate(sc)]
    draft = {"self_check": {"findings": rows}, "per_level": {}, "levels": [], "stairs": [], "completions": [], "regions": [],
             "loop_findings": {"open": len(loop), "rows": DR.loop_rows([_loop_finding(**l) for l in loop])}}
    return VF.Ctx(src, draft, [], VF.params())


def _v3(cx, finding, evidence, verdict="false"):
    from wenart.reading_agent import verify as VF

    return VF.v_finding_verdict(cx, {"id": "f", "kind": "finding_verdict", "points_at": list(evidence),
                                     "answer": {"finding": finding, "verdict": verdict, "because": "the drawing says so"}})


def _ids3(cx):
    return {r["loop_id"]: r["id"] for r in cx.draft["loop_findings"]["rows"]}


def test_item3_the_rule_of_a_finding_is_its_kind_or_its_check_and_claim():
    from wenart.reading_agent import fit as FT
    from wenart.reading_agent import verify as VF

    assert FT.rule_key("loop", {"kind": "lift_missing"}, VF.FIT_RULES) == "lift_missing"
    assert FT.rule_key("self_check", {"check": "RC14", "rule": "core_continuity"}, VF.FIT_RULES) == "RC14:core_continuity"
    assert FT.rule_key("self_check", {"check": "RC7", "claim": "label_in_no_face"}, VF.FIT_RULES) == "RC7:label_in_no_face"
    assert FT.rule_key("self_check", {"check": "RC7", "claim": None}, VF.FIT_RULES) == "RC7", "a level's low confidence has no rule: the check alone"
    assert FT.rule_key("self_check", {"check": "RC4"}, VF.FIT_RULES) == "RC4"
    cx = _cx3(sc=[{"check": "RC7", "level": "L0", "message": "m", "element_ids": [], "place": 3}])
    verdict, msg, checks, effect, changes = _v3(cx, "sc001", ["r_L0_hall"])
    assert effect["fit_rule"] is None and not changes and "recorded only" in msg, "a kind still without a rule stays recorded only"


def test_item3_outdoor_spaces_and_site_items_can_be_pointed_at():
    t = SR.Source("p", _b3(), {}).resolve("os_L0_bal")
    assert t.kind == "outdoor_space" and t.level == "L0" and t.closed and len(t.bpoints) == 4


def _rc4_cx(segments, spaces=True):
    """A stub of what ``fit_edge_of_outdoor`` asks of the source: the line's segments, the lines around it, the site's edges."""
    sq = _sq(0, -2, 4, 0)
    src = SimpleNamespace(spaces={"os_L0_bal": {"id": "os_L0_bal", "level_id": "L0", "polygon": sq}} if spaces else {}, site_items={},
                          entity_segments=lambda t: segments, entities_in=lambda f, b: [], segments_of=lambda e, lv: [])
    return SimpleNamespace(p=RA.params(), src=src)


def _line_thing(layer, tid="LINE:1"):
    return SR.Thing(id=tid, kind="entity", level="L0", file="f.dxf", mpu=0.01, box=(0, 0, 10, 10), handles=["1"],
                    data={"layer": layer, "dxftype": "LINE"})


def test_item3_rc4_a_single_line_on_the_edge_of_an_outdoor_space_is_no_wall():
    from wenart.reading_agent import fit as FT

    row = {"check": "RC4", "level": "L0", "pieces": [[[0.0, 0.0], [4.0, 0.0]]]}
    edge = [((0.0, -0.05), (4.0, -0.05))]
    assert FT.fit_edge_of_outdoor(_rc4_cx(edge), row, _line_thing("railing")) is None
    assert "draws walls" in FT.fit_edge_of_outdoor(_rc4_cx(edge), row, _line_thing("A-WALL"))
    away = [((1.0, 5.0), (3.0, 5.0))]
    assert "edge" in FT.fit_edge_of_outdoor(_rc4_cx(away), dict(row, pieces=[[[1.0, 5.0], [3.0, 5.0]]]), _line_thing("railing"))
    assert "pieces" in FT.fit_edge_of_outdoor(_rc4_cx(edge), dict(row, pieces=[[[20.0, 20.0], [24.0, 20.0]]]), _line_thing("railing"))
    assert "no outdoor space" in FT.fit_edge_of_outdoor(_rc4_cx(edge, spaces=False), row, _line_thing("railing"))
    assert "no straight line" in FT.fit_edge_of_outdoor(_rc4_cx([]), row, _line_thing("railing"))
    assert "not a drawn line" in FT.fit_edge_of_outdoor(_rc4_cx(edge), row, SR.Thing(id="w", kind="wall", level="L0"))


def test_item3_rc4_a_line_with_a_parallel_partner_is_a_wall_face_not_a_single_line():
    from wenart.reading_agent import fit as FT

    row = {"check": "RC4", "level": "L0", "pieces": [[[0.0, 0.0], [4.0, 0.0]]]}
    cx = _rc4_cx([((0.0, -0.05), (4.0, -0.05))])
    cx.src.entities_in = lambda f, b: ["e"]
    cx.src.segments_of = lambda e, lv: [((0.0, 0.15), (4.0, 0.15))]            # the other face, 0.2 m away
    assert "parallel partner" in FT.fit_edge_of_outdoor(cx, row, _line_thing("railing"))


def test_item3_rc14_the_lift_or_shaft_room_on_the_named_level_refutes_a_missing_core():
    cx = _cx3(sc=[{"check": "RC14", "rule": "core_continuity", "level": "L0", "message": "the lift r_L0_lift on L0 has no lift above it on L1",
                   "element_ids": ["r_L0_lift"], "place": [7.0, 1.0], "other_level": "L1", "where": "above"}])
    verdict, msg, checks, effect, changes = _v3(cx, "sc001", ["r_L1_lift"])
    assert verdict != "rejected" and effect["fit_rule"] == "RC14:core_continuity", msg
    verdict, msg, *_ = _v3(cx, "sc001", ["r_L1_bed"])
    assert verdict == "rejected", msg
    verdict, msg, *_ = _v3(cx, "sc001", ["r_L1_hall"])
    assert verdict == "rejected", "a hall of the other storey is no lift"


def test_item3_the_emitters_carry_the_fields_the_rules_need():
    from wenart.reading_check import low_confidence_findings
    from wenart.reading_check import sense as SN

    b = _b3()
    b["rooms"] = [r for r in b["rooms"] if r["id"] != "r_L1_lift"]
    b["rooms"][1].update(room_type="shaft", label="Lift")
    out = SN.core_continuity(b)
    assert out and all(f.get("other_level") in ("L0", "L1") and f.get("where") in ("above", "below") for f in out), out
    lv = {"id": "L0", "reading_places": [{"at": [1.0, 2.0], "text": "HOL", "kind": "label"}, {"at": [3.0, 4.0], "kind": "undecided_gap", "text": "door"}]}
    fs = low_confidence_findings({"levels": [lv], "walls": []})
    assert [f.get("claim") for f in fs] == ["label_in_no_face", None]


def test_item3_a_label_that_a_closed_face_holds_refutes_the_label_findings():
    row = {"check": "RC7", "claim": "label_in_no_face", "level": "L0", "message": "place 1: room label 'HOL' in no closed face",
           "element_ids": [], "place": 1, "at": [3.0, 3.0], "text": "HOL"}
    cx = _cx3(sc=[row, dict(row, message="place 2: far", at=[30.0, 30.0])])
    v, msg, checks, effect, ch = _v3(cx, "sc001", ["r_L0_hall"])
    assert v != "rejected" and effect["fit_rule"] == "RC7:label_in_no_face", msg
    v, msg, *_ = _v3(cx, "sc002", ["r_L0_hall"])
    assert v == "rejected", "the room does not hold a place 30 m away"
    v, msg, *_ = _v3(cx, "sc001", ["r_L0_lift"])
    assert v == "rejected", "a room of another name is no evidence for the label"
    rc6 = dict(row, check="RC6", claim="label_outside", level="L0", message="room label 'HOL' at (3.00, 3.00) m lies outside the building")
    cx = _cx3(sc=[rc6])
    v, msg, checks, effect, ch = _v3(cx, "sc001", ["r_L0_hall"])
    assert v != "rejected" and effect["fit_rule"] == "RC6:label_outside", msg


def test_item3_a_hall_that_holds_the_flat_doors_or_the_stair_is_a_landing():
    lift = {"kind": "lift_door_into_flat", "level": "L0", "place": [6.0, 1.0], "element_ids": ["d_lift"]}
    cx = _cx3(loop=[lift, dict(lift, id="loop/p/x", level="L1", element_ids=["d_x"], place=[0.0, 3.0]),
                    dict(lift, id="loop/p/y", kind="stair_no_landing_door", element_ids=["f_L1_s"], level="L1", place=[3.0, 3.0]),
                    dict(lift, id="loop/p/z", kind="stair_no_landing_door", element_ids=["d_sala"], level="L1", place=[20.0, 3.0])])
    ids = _ids3(cx)
    v, msg, checks, effect, ch = _v3(cx, ids[LOOP_ID], ["r_L0_hall"])
    assert v != "rejected" and effect["fit_rule"] == "lift_door_into_flat", msg           # d_a and d_b: two entrance doors of 1.1 m with size tags, the level's doors are 0.9 m
    v, msg, *_ = _v3(cx, ids["loop/p/x"], ["r_L1_hall"])
    assert v != "rejected", "the L1 hall holds the stair: a stair hall (and d_x is its one door)"
    v, msg, *_ = _v3(cx, ids["loop/p/y"], ["r_L1_hall"])
    assert v == "rejected" and "1 entrance door" in msg, "a stair finding needs the flat doors: the stair is what the finding is about"
    v, msg, *_ = _v3(cx, ids["loop/p/z"], ["r_L1_sala"])
    assert v == "rejected" and "1 entrance door" in msg, msg
    v, msg, *_ = _v3(cx, ids[LOOP_ID], ["d_c"])
    assert v == "rejected", "a narrow door with no tag is evidence of nothing"


def test_item3_a_label_in_a_schedule_table_is_no_room_missing():
    from wenart.reading_agent import fit as FT

    names = ["Hall", "Kitchen", "Bath", "Bed", "Salon"]
    texts = [{"id": f"TEXT:{k}", "text": n, "at": [100.0, 50.0 - 2 * k], "layer": "t", "height": 1.0} for k, n in enumerate(names)] \
        + [{"id": f"TEXT:n{k}", "text": f"{10 + k}.5", "at": [110.0, 50.0 - 2 * k], "layer": "t", "height": 1.0} for k in range(5)]
    cx = SimpleNamespace(p=RA.params(), src=SimpleNamespace(texts_in=lambda f, b, limit=0: texts))
    row = {"kind": "room_missing", "level": "L0", "description": "the drawing labels 'Kitchen' here; the reading has no room there"}
    t = SR.Thing(id="TEXT:1", kind="text", file="f.dxf", mpu=1.0, points=[(100.0, 48.0)], text="Kitchen")
    assert FT.fit_label_in_table(cx, row, t) is None
    cx.src.texts_in = lambda f, b, limit=0: texts[:2] + texts[5:7]
    assert "row(s)" in FT.fit_label_in_table(cx, row, t)
    assert "not the text" in FT.fit_label_in_table(cx, dict(row, description="labels 'Other' here"), t)


def test_item3_an_element_within_reach_refutes_a_missing_element():
    cx = _cx3(loop=[{"kind": "lift_missing", "level": "L1", "place": [7.5, 1.0], "element_ids": []},
                    {"kind": "lift_missing", "level": "L1", "place": [60.0, 60.0], "element_ids": [], "id": "loop/p/far"},
                    {"kind": "stair_missing", "level": "L1", "place": [3.0, 3.5], "element_ids": [], "id": "loop/p/st"},
                    {"kind": "balcony_missing", "level": "L0", "place": [2.0, -1.0], "element_ids": [], "id": "loop/p/bal"}])
    ids = _ids3(cx)
    v, msg, checks, effect, ch = _v3(cx, ids[LOOP_ID], ["r_L1_lift"])
    assert v != "rejected" and effect["fit_rule"] == "lift_missing", msg
    assert _v3(cx, ids[LOOP_ID], ["r_L1_bed"])[0] == "rejected", "a bedroom is no lift"
    v, msg, *_ = _v3(cx, ids["loop/p/far"], ["r_L1_lift"])
    assert v == "rejected", "a lift 50 m from the point is not near it"
    assert _v3(cx, ids["loop/p/st"], ["f_L1_s"])[0] != "rejected"
    assert _v3(cx, ids["loop/p/bal"], ["os_L0_bal"])[0] != "rejected"


def test_item3_a_loop_point_off_the_plan_needs_no_element_near_it():
    from wenart.reading_agent import fit as FT

    cx = _cx3(loop=[{"kind": "lift_missing", "level": "L1", "place": [300.0, 300.0], "element_ids": []}])
    cx.p["loop_place_walls_min"] = 0
    cx.src.plan_footprint = lambda lid: (__import__("shapely.geometry", fromlist=["box"]).box(0, 0, 26, 6), 12)
    v, msg, checks, effect, ch = _v3(cx, "lf_001", ["r_L1_lift"])
    assert v != "rejected" and effect["place_check"]["state"] == "off_plan" and any(c["name"] == "place_off_plan" for c in checks), msg
    assert "lift_missing" in FT.PLACE_WAIVER and "room_missing" not in FT.PLACE_WAIVER


# ================================================================================================================ item 4: the pinned registration
def _stairs_t():
    from tests import test_roundR2_stairs_20261209 as T

    return T


def test_item4_the_same_place_of_a_top_flight_is_measured_in_the_pinned_registration():
    from wenart.reading_agent import verify as VF

    T = _stairs_t()
    cx = T._top_ctx(upper_center=(8.0, 5.0))                           # the upper plan is drawn 3 m east of the lower one
    verdict, msg, checks, effect, _ = T._top(cx)
    assert verdict == VF.REJECTED and "do not stand in one place" in msg
    assert effect["top_of_measured"]["unpinned"]["overlap_share"] < 0.5 and effect["top_of_measured"]["pinned_shift_m"] == [0.0, 0.0]
    cx = T._top_ctx(upper_center=(8.0, 5.0))
    cx.pins = {"L1": (-3.0, 0.0)}                                     # the anchors of the file move L1 3 m west: the stairs stand in one place
    verdict, msg, checks, effect, _ = T._top(cx)
    assert verdict == VF.FROM_DOCUMENTS, msg
    m = effect["top_of_measured"]
    assert m["pinned_shift_m"] == [-3.0, 0.0] and m["overlap_share"] == pytest.approx(1.0) and m["unpinned"]["overlap_share"] < 0.5
    assert "pinned shift" in msg and any((c.get("note") or "").startswith("measured with the pinned registration") for c in checks)


def _topmost(rooms=(), completions=(), roof=None):
    cx = _stairs_t()._top_ctx(rooms_above=False)
    if roof:
        cx.src.building["roof"] = {"outline": roof}
    cx.src.levels.pop("L2")                                            # L1 is the top storey: no level above draws rooms over its stair
    cx.src.rooms = {r["id"]: r for r in rooms}
    cx.completions = list(completions)
    return cx


def _flat_room(rtype="bedroom", label="bedroom"):
    return {"id": "r_L1_001", "level_id": "L1", "room_type": rtype, "label": label, "polygon": [[2, 2], [9, 2], [9, 9], [2, 9]]}


def _topmost_off(**kw):
    """``_topmost`` with the round S18 arrival rule off: these tests measure the cover branches of the top storey (the default-path assertions are
    next to each case below and in tests/test_structure_s18_reader_toparrival_20261217.py)."""
    cx = _topmost(**kw)
    cx.p = dict(cx.p, top_of_top_storey_arrival=False)
    return cx


def test_item4_a_stair_on_the_top_storey_is_a_top_flight_when_a_roof_covers_it_or_it_is_a_duplexs_upper_floor():
    from wenart.reading_agent import verify as VF

    T = _stairs_t()
    verdict, msg, checks, effect, _ = T._top(_topmost_off())               # nothing covers it
    assert verdict == VF.REJECTED and "top storey" in msg and "no roof" in msg
    verdict, msg, checks, effect, _ = T._top(_topmost())               # rule on (the default): nothing covers it, nothing above can: the arrival, inferred
    assert verdict == VF.INFERRED and effect["top_of_measured"]["top_storey_arrival"] and "arrival flight" in msg, msg
    roof = {"id": "cp_roof_001", "kind": "roof_flat", "level": "L1", "items": ["roof"]}
    verdict, msg, checks, effect, _ = T._top(_topmost_off(completions=[roof], roof=_sq(0, 0, 10, 10)))
    assert verdict == VF.FROM_DOCUMENTS and "top storey" in msg and effect["top_of_measured"]["top_storey"]["roof"] == ["cp_roof_001"], msg
    verdict, msg, checks, effect, _ = T._top(_topmost_off(rooms=[_flat_room()]))
    assert verdict == VF.FROM_DOCUMENTS and "duplex" in msg and effect["top_of_measured"]["top_storey"]["rooms"] == ["r_L1_001"], msg
    verdict, msg, *_ = T._top(_topmost_off(rooms=[_flat_room("stair", "stair hall")]))      # a stair hall that goes on up is no duplex floor
    assert verdict == VF.REJECTED
    verdict, msg, checks, effect, _ = T._top(_topmost(rooms=[_flat_room("stair", "stair hall")]))      # rule on: no roof-plan stair draws it going up: the arrival
    assert verdict == VF.INFERRED and effect["top_of_measured"]["top_storey_arrival"], msg
    cx = _topmost(rooms=[_flat_room()])
    cx.src.stairs["f_L2_099"] = dict(cx.src.stairs["f_L1_001"], id="f_L2_099", level_id="L2")
    assert T._top(cx)[0] == VF.FROM_DOCUMENTS, "a stair of a level that does not exist changes nothing"


def _landing_house():
    """The pocket house whose arrival hall also holds the lift door and two flat entrance doors (none of them an interior door)."""
    import copy

    b = copy.deepcopy(_stairs_t()._house_pocket())

    def door(oid, c, w, **kw):
        o = {"id": oid, "level_id": "L1", "type": "door", "center": c, "width": w}
        o.update(kw)
        return o
    b["openings"] += [door("d_lift", [2.5, 0.5], 1.4, lift_door=True), door("d_f1", [0.0, 0.8], 1.1, size_tag={"text": "110/210", "w": 1.1}),
                      door("d_f2", [0.0, 1.8], 1.1, size_tag={"text": "110/210", "w": 1.1})]
    b["openings"] += [dict(door(f"d_i{k}", [40.0, 2.0 * k], 0.9, size_tag={"text": "90/210", "w": 0.9})) for k in (1, 2, 3)]   # the interior doors: the level's door class
    return b


def test_item4_a_landing_room_counts_as_the_main_floor_and_a_stair_own_floor_veto_holds_when_the_arrival_is_in_it():
    from wenart.reading_agent import fit as FT
    from wenart.reading_agent import verify as VF

    T = _stairs_t()
    pocket = T._house_pocket()
    assert T._veto(T._veto_cx(pocket, "stair_own_floor"), "st0")[0] == VF.REJECTED, "no landing doors: a pocket stays a pocket"
    b = _landing_house()
    cx = T._veto_cx(b, "stair_own_floor")
    assert FT.landing_reason(cx, next(r for r in b["rooms"] if r["id"] == "h1")).startswith("a landing: the lift door d_lift and 2 flat entrance doors")
    verdict, msg, checks, effect, changes = T._veto(cx, "st0")
    assert verdict == VF.FROM_DOCUMENTS and changes is True, msg
    seen = effect["stair_measured"]["st0"]
    assert seen["arrival_room_id"] == "h1" and "lift door d_lift" in seen["landing"]
    assert any(c["value"].get("landing") for c in checks if isinstance(c.get("value"), dict)), "the check names the landing"
    one = _landing_house()
    one["openings"] = [o for o in one["openings"] if o["id"] != "d_f2"]
    assert T._veto(T._veto_cx(one, "stair_own_floor"), "st0")[0] == VF.REJECTED, "one flat door does not make a landing"
    nolift = _landing_house()
    nolift["openings"] = [o for o in nolift["openings"] if o["id"] != "d_lift"]
    assert T._veto(T._veto_cx(nolift, "stair_own_floor"), "st0")[0] == VF.REJECTED, "a hall with flat doors and no lift or stair is not a stair landing"


# ================================================================================================================ item 5: rooms and openings
def test_item5_a_mtext_has_a_box_and_is_indexed_with_its_text(tmp_path):
    import ezdxf

    from wenart.read_bakeoff import render as RN

    d = ezdxf.new()
    m = d.modelspace()
    left = m.add_mtext("SALON\\P24.5 m2", dxfattribs={"insert": (10.0, 20.0), "char_height": 0.25, "width": 3.0, "attachment_point": 1})
    centre = m.add_mtext("HOL", dxfattribs={"insert": (50.0, 20.0), "char_height": 0.25, "attachment_point": 5})
    m.add_text("WC", dxfattribs={"insert": (80.0, 20.0), "height": 0.25})
    path = tmp_path / "t.dxf"
    d.saveas(path)
    doc = RN.DxfDoc(path)
    kinds = [e.dxftype() for e, _ in doc.index]
    assert kinds.count("MTEXT") == 2 and kinds.count("TEXT") == 1, "an MTEXT has no height: it was left out of the index"
    b = RN._bbox_of(left, None)
    assert b[0] == pytest.approx(10.0) and b[2] == pytest.approx(13.0) and b[3] == pytest.approx(20.0), "top left: the box lies right of and under the insert"
    c = RN._bbox_of(centre, None)
    assert (c[0] + c[2]) / 2 == pytest.approx(50.0) and (c[1] + c[3]) / 2 == pytest.approx(20.0), "middle centre: the insert is the box's centre"
    assert doc.texts_in((0, 0, 100, 40)) == sorted({"SALON 24.5 M2", "HOL", "WC"})
    assert RN._text_of(left) == "SALON 24.5 m2" or "SALON" in RN._text_of(left)


def test_item5_a_label_is_a_name_or_code_with_or_without_an_area_on_any_layer():
    from wenart.reading_agent import verify as VF

    assert VF.room_name_of("SALON 24.5 m2") == ("SALON", 24.5)
    assert VF.room_name_of("K1 12.50") == ("K1", 12.5)
    assert VF.room_name_of("Yatak Odasi") == ("Yatak Odasi", None)
    for no in ("100/210", "12.5 m2", "3.45", "A1", "", "2 x 3"):
        assert VF.room_name_of(no) is None, no


def _box_building(sides=(True, True, True, True)):
    pts = [((0, 0), (5, 0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0))]
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "rooms": [], "openings": [], "level_marks": [], "documents": [], "furniture": [],
            "walls": [{"id": f"w{k}", "level_id": "L0", "start": list(a), "end": list(b), "thickness": 0.2} for k, (a, b) in enumerate(pts) if sides[k]]}


def _cx5(building, thing=None, decisions=None):
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    src = Source("p", building, {})
    if decisions is not None:
        src._decisions["L0"] = decisions
    cx = VF.Ctx(src, {}, [], VF.params())
    if thing is not None:
        cx.thing = lambda ref, *kinds: thing
    return cx


def _room_add(cx, ref, **answer):
    from wenart.reading_agent import verify as VF

    return VF.v_room_add(cx, {"id": "r", "kind": "room_add", "points_at": [ref], "answer": answer})


def test_item5_a_room_add_takes_a_name_with_its_area_on_any_layer_and_checks_the_area_text():
    from wenart.reading_agent import verify as VF

    t = SR.Thing(id="MTEXT:AA", kind="text", level="L0", bpoints=[(2.5, 2.5)], text="SALON 24.5 m2", data={"layer": "0"})
    verdict, msg, checks, effect, changes = _room_add(_cx5(_box_building(), t), "MTEXT:AA", area_range="medium")
    assert verdict == VF.INFERRED and changes and effect["label"] == "SALON" and effect["area_text_m2"] == 24.5, msg
    assert next(c for c in checks if c["name"] == "text_names_a_room")["ok"] and next(c for c in checks if c["name"] == "face_matches_the_area_text")["ok"]
    wrong = SR.Thing(id="MTEXT:AB", kind="text", level="L0", bpoints=[(2.5, 2.5)], text="SALON 40 m2", data={"layer": "0"})
    verdict, msg, *_ = _room_add(_cx5(_box_building(), wrong), "MTEXT:AB", area_range="medium")
    assert verdict == VF.REJECTED and "label says 40" in msg


def test_item5_a_room_add_by_type_closes_the_face_from_the_built_and_the_drawn_walls_and_names_it_inferred():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    box = SR.Thing(id="image:plan:10,10,60,60", kind="image_box", level="L0", bpoints=[(1.5, 1.5), (3.5, 3.5)])
    drawn = [{"kind": "wall_or_notation", "id": "LINE:1", "layer": "A-WALL", "line": [[0, 5], [5, 5]]}]
    open_side = _box_building((True, True, False, True))
    verdict, msg, *_ = _room_add(_cx5(open_side, box, decisions=[]), box.id, type="bedroom")
    assert verdict == VF.REJECTED and "no closed face" in msg, "three built walls close nothing"
    verdict, msg, checks, effect, changes = _room_add(_cx5(open_side, box, decisions=drawn), box.id, type="bedroom")
    assert verdict == VF.INFERRED and changes, msg
    assert effect["by_type"] and effect["type"] == "bedroom" and effect["drawn_wall_lines"] == 1 and effect["size"] == "medium"
    assert 22.0 < effect["area_m2"] < 24.0 and effect["label"], effect
    on_layer = [dict(drawn[0], layer="railing")]
    assert _room_add(_cx5(open_side, box, decisions=on_layer), box.id, type="bedroom")[0] == VF.REJECTED, "a line on a layer that draws no walls closes nothing"
    # the type's own range: a 23 m2 face is no wc
    assert _room_add(_cx5(_box_building(), box, decisions=[]), box.id, type="wc")[0] == VF.REJECTED
    # applied: the room is typed, its name is the role name, marked inferred, with the dimension texts as evidence
    b = open_side
    dec = {"id": "p1", "model": "m", "round": 1, "label": "inferred", "reason": "the door and window of the face", "effect": dict(effect, evidence_texts=["TEXT:9"])}
    out = AB.add_room(b, dec, {}, {"L0": drawn})
    assert out["outcome"] == "applied", out
    room = b["rooms"][-1]
    assert room["room_type"] == "bedroom" and room["label_role"] and room["label_inferred"]["method"] == "agent_type" and room["label_raw"] is None
    assert room["evidence"][0]["method"] == "inferred" and "TEXT:9" in room["evidence"][0]["note"] and room["adjusted_by_ai"]
    assert AB.add_room(b, dec, {}, {"L0": drawn})["outcome"] == "confirmed", "the room covers the box now"


def test_item5_a_label_in_the_box_sends_the_reader_to_the_text_not_the_type():
    from wenart.reading_agent import verify as VF

    box = SR.Thing(id="image:plan:10,10,60,60", kind="image_box", level="L0", file="f.dxf", box=(0, 0, 5, 5), bpoints=[(1.5, 1.5), (3.5, 3.5)])
    cx = _cx5(_box_building(), box, decisions=[])
    cx.src.texts_in = lambda f, b, limit=0: [{"id": "TEXT:7", "text": "SALON 24.5 m2", "at": [2, 2], "layer": "x", "height": 0.2}]
    verdict, msg, *_ = _room_add(cx, box.id, type="living")
    assert verdict == VF.REJECTED and "TEXT:7" in msg and "area_range" in msg


def test_item5_the_schema_takes_one_of_area_range_or_type_and_one_or_two_ids_for_an_opening_add():
    from wenart.reading_agent import schemas as S

    ok = {"id": "p1", "kind": "room_add", "points_at": ["image:a:1,2,3,4"], "answer": {"type": "bedroom"}, "reason": "r", "confidence": 0.5}
    assert S.proposal_problems(ok, "x") == []
    assert S.proposal_problems(dict(ok, answer={"area_range": "small"}), "x") == []
    assert S.proposal_problems(dict(ok, answer={"type": "bedroom", "area_range": "small"}), "x")
    assert S.proposal_problems(dict(ok, answer={}), "x")
    assert S.proposal_problems(dict(ok, answer={"type": "spaceship"}), "x")
    two = {"id": "p2", "kind": "opening_add", "points_at": ["o_L0_005", "o_L0_006"], "answer": {"type": "door"}, "reason": "r", "confidence": 0.5}
    assert S.proposal_problems(two, "x") == []
    assert S.proposal_problems(dict(two, points_at=["a", "b", "c"]), "x")
    for ex in S.EXTRA_EXAMPLES.values():
        assert S.proposal_problems(ex, "x") == []
    assert "type" in S.format_md() and "side by side" in S.format_md()


def _merge_building(tag_b="50/220", w_b=0.5, wall_b="w0", type_b="door", gap=0.0):
    def door(oid, x, w, tag, wall="w0", typ="door"):
        wt, ht = (float(v) / 100.0 for v in tag.split("/"))
        return {"id": oid, "type": typ, "level_id": "L0", "wall_id": wall, "center": [x, 0.0], "width": w, "height": 2.2, "sill_height": 0.0,
                "size_tag": {"text": tag, "w": wt, "h": ht}, "evidence": [{"file": "f.dxf", "method": "vector", "confidence": 0.9, "entity": "TEXT:1"}]}
    b = _box_building()
    b["openings"] = [door("o_a", 2.0, 1.0, "100/220"), door("o_b", 2.5 + 0.25 + gap, w_b, tag_b, wall_b, type_b)]
    return b


def _merge(b, ids=("o_a", "o_b"), typ="door"):
    from wenart.reading_agent import verify as VF

    return VF.v_opening_add(_cx5(b), {"id": "m", "kind": "opening_add", "points_at": list(ids), "answer": {"type": typ}})


def test_item5_two_openings_side_by_side_with_tags_that_sum_to_one_door_are_merged():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as C

    b = _merge_building()
    verdict, msg, checks, effect, changes = _merge(b)
    assert verdict == VF.FROM_DOCUMENTS and changes and effect["op"] == "opening_merge", msg
    assert effect["width"] == pytest.approx(1.5) and effect["tags"] == ["100/220", "50/220"] and effect["targets"] == ["o_a", "o_b"]
    assert all(c["ok"] for c in checks)
    dec = {"id": "p9", "model": "m", "round": 1, "label": "from_documents", "reason": "one 1.5 m double door", "effect": effect}
    out = AB.merge_openings(b, dec, {})
    assert out["outcome"] == "applied", out
    ops = {o["id"]: o for o in b["openings"]}
    assert set(ops) == {"o_L0_m1"} and ops["o_L0_m1"]["width"] == 1.5 and ops["o_L0_m1"]["merged_from"] == ["o_a", "o_b"] and ops["o_L0_m1"]["adjusted_by_ai"]
    assert ops["o_L0_m1"]["center"][0] == pytest.approx(2.25), "centred on the span both covered (1.5 to 3.0 m)"
    assert C.check_agent_merged_openings(b) == [] and not any("agent_merged" in x for x in C.check_building(b))
    assert b["agent_merged_openings"][0]["from"][0]["id"] == "o_a"
    assert AB.merge_openings(b, dec, {})["outcome"] == "confirmed", "the merge stands already"
    from wenart.reading_agent import apply as AP
    doc = AP.accepted_doc({"project": "p", "round": 1, "model": "m", "verdicts": [
        {"id": "p9", "kind": "opening_add", "points_at": ["o_a", "o_b"], "answer": {"type": "door"}, "reason_given": "r", "confidence": 0.8,
         "verdict": "accepted_from_documents", "label": "from_documents", "message": msg, "effect": effect, "changes_draft": True}]})
    assert C.check_accepted(doc) == [], C.check_accepted(doc)


def test_item5_two_openings_that_are_not_one_door_are_refused():
    from wenart.reading_agent import verify as VF

    assert _merge(_merge_building(gap=0.6))[0] == VF.REJECTED, "0.6 m apart"
    assert "apart" in _merge(_merge_building(gap=0.6))[1]
    assert "no drawn size tag" in _merge(_notag())[1] or _merge(_notag())[0] == VF.REJECTED
    assert _merge(_merge_building(wall_b="w1"))[0] == VF.REJECTED
    # (a leaf typed window beside a door leaf is no longer a refusal: the drawn tags say what they are, see test_m2 of the review file)
    assert _merge(_merge_building(tag_b="400/220", w_b=0.5))[0] == VF.REJECTED, "5 m of tags is no double door"
    assert _merge(_merge_building(tag_b="50/160"))[0] == VF.REJECTED, "two heights"
    assert _merge(_merge_building(), ids=("o_a", "o_a"))[0] == VF.REJECTED
    assert _merge(_merge_building(), typ="window")[0] == VF.REJECTED


def _notag():
    b = _merge_building()
    b["openings"][1].pop("size_tag")
    return b


# ---------------------------------------------------------------------------------------------------- item 6: line_role on a picture box


def _ent(handle, layer, a, b):
    import types

    e = types.SimpleNamespace(dxf=types.SimpleNamespace(layer=layer, handle=handle), segs=[(a, b)])
    e.dxftype = lambda: "LINE"
    return e


def _cx6(lines, building=None):
    """A context whose source holds the given drawn lines ``(handle, layer, a, b)`` (building metres = drawing units)."""
    ents = [_ent(*ln) for ln in lines]
    if building is None:
        building = _box_building()
        building["walls"].append({"id": "w_stub", "level_id": "L0", "start": [10.0, -1.0], "end": [10.0, -0.2], "thickness": 0.2})   # a wall end the lines meet
    cx = _cx5(building)
    cx.src.entities_in = lambda file, box: ents
    cx.src.segments_of = lambda e, level: list(e.segs)
    return cx


def _ibox(x0=9.0, y0=-1.0, x1=11.0, y1=5.0):
    return SR.Thing(id="ib_L0_001", kind="image_box", level="L0", file="f.dxf", mpu=1.0, box=(x0, y0, x1, y1),
                    bpoints=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def _line_role(cx, t, ref="ib_L0_001", role="wall"):
    from wenart.reading_agent import verify as VF

    cx.thing = lambda r, *kinds: t
    return VF.v_line_role(cx, {"id": "l", "kind": "line_role", "points_at": [ref], "answer": {"role": role}})


def test_item6_a_pair_in_a_box_on_a_wall_layer_is_a_wall_from_documents():
    from wenart.reading_agent import verify as VF

    cx = _cx6([("A1", "WALL", (9.9, 0.0), (9.9, 4.0)), ("A2", "WALL", (10.1, 0.0), (10.1, 4.0))])
    verdict, msg, checks, effect, changes = _line_role(cx, _ibox())
    assert verdict == VF.FROM_DOCUMENTS, msg
    assert changes and effect["op"] == "line_role" and effect["from_box"] and effect["pair"]
    assert abs(effect["width"] - 0.2) < 1e-6 and effect["length_m"] > 3.9
    xs = {round(q[0], 3) for q in effect["line"]}
    assert xs == {10.0}, "the centre line is the middle between the faces"
    assert effect["entities"] == "LINE:A1,LINE:A2"


def test_item6_a_single_line_gets_the_levels_wall_thickness_and_is_inferred():
    from wenart.reading_agent import verify as VF

    cx = _cx6([("A1", "0", (10.0, 0.0), (10.0, 4.0))])
    verdict, msg, checks, effect, changes = _line_role(cx, _ibox())
    assert verdict == VF.INFERRED and changes, msg
    assert effect["pair"] is False and abs(effect["width"] - 0.2) < 1e-6, "the median thickness of the level's walls"
    assert effect["entities"] == "LINE:A1"


def test_item6_no_line_of_wall_length_is_rejected():
    from wenart.reading_agent import verify as VF

    cx = _cx6([("A1", "WALL", (10.0, 0.0), (10.0, 0.4))])
    verdict, msg, checks, effect, changes = _line_role(cx, _ibox())
    assert verdict == VF.REJECTED and "no drawn line of wall length" in msg
    assert _line_role(_cx6([]), _ibox())[0] == VF.REJECTED, "an empty box"


def test_item6_a_line_on_a_layer_that_holds_no_walls_or_cutting_a_room_is_rejected():
    from wenart.reading_agent import verify as VF

    cx = _cx6([("A1", "DIM", (10.0, 0.0), (10.0, 4.0))])
    verdict, msg, *_ = _line_role(cx, _ibox())
    assert verdict == VF.REJECTED and "dimension" in msg
    b = _box_building()
    b["rooms"] = [{"id": "r_L0_a", "level_id": "L0", "room_type": "living", "label": "Salon", "polygon": _sq(9, 0, 12, 4)}]
    cx = _cx6([("A1", "WALL", (10.0, 0.0), (10.0, 4.0))], b)
    verdict, msg, *_ = _line_role(cx, _ibox())
    assert verdict == VF.REJECTED and "cut a room" in msg, msg


def test_item6_a_wall_that_stands_already_is_not_built_again_and_other_roles_are_refused_on_a_box():
    from wenart.reading_agent import verify as VF

    cx = _cx6([("A1", "WALL", (5.0, 0.2), (5.0, 4.8))])
    verdict, msg, checks, effect, changes = _line_role(cx, _ibox(4.0, -1.0, 6.0, 6.0))
    assert verdict == VF.INFERRED and not changes and "stands on" in msg
    assert _line_role(_cx6([("A1", "WALL", (10.0, 0.0), (10.0, 4.0))]), _ibox(), role="notation")[0] == VF.REJECTED


def test_item6_a_hull_wall_completion_that_names_a_line_goes_the_same_way():
    from wenart.reading_agent import verify as VF

    cx = _cx6([("A1", "WALL", (9.9, 0.0), (9.9, 4.0)), ("A2", "WALL", (10.1, 0.0), (10.1, 4.0))])
    t = _ibox()
    cx.src.resolve = lambda ref: t
    cx.thing = lambda ref, *kinds: t
    verdict, msg, checks, effect, changes = VF.v_completion(cx, {"id": "c", "kind": "completion", "points_at": ["ib_L0_001"],
                                                                 "answer": {"completion": "hull_wall"}})
    assert verdict == VF.FROM_DOCUMENTS and changes, msg
    assert effect["op"] == "line_role" and effect["completion"] == "hull_wall" and effect["from_box"]
    assert "hull_wall" in msg
    cx2 = _cx6([])
    cx2.src.resolve = lambda ref: t
    cx2.thing = lambda ref, *kinds: t
    assert VF.v_completion(cx2, {"id": "c", "kind": "completion", "points_at": ["ib_L0_001"], "answer": {"completion": "hull_wall"}})[0] == VF.REJECTED


def test_item6_the_decision_builds_the_wall_from_the_lines_the_verdict_carries():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import apply as AP
    from wenart.schema import contracts as C

    cx = _cx6([("A1", "WALL", (9.9, 0.0), (9.9, 4.0)), ("A2", "WALL", (10.1, 0.0), (10.1, 4.0))])
    verdict, msg, checks, effect, changes = _line_role(cx, _ibox())
    dec = {"id": "p9", "kind": "line_role", "label": "from_documents", "reason": msg, "effect": effect, "reason_given": msg, "confidence": 0.8}
    b = _box_building()
    out = AB.set_line_role(b, dec, {}, None)
    assert out["outcome"] == "applied", out
    new = [w for w in b["walls"] if w["id"].startswith("w_L0_a")]
    assert len(new) == 1 and abs(new[0]["thickness"] - 0.2) < 1e-6
    assert abs(new[0]["start"][0] - 10.0) < 1e-6 and abs(new[0]["end"][0] - 10.0) < 1e-6
    assert new[0]["evidence"][0]["method"] == "vector"
    assert AB.set_line_role(b, dec, {}, None)["outcome"] == "confirmed", "the wall stands now"
    doc = AP.accepted_doc({"project": "p", "round": 1, "model": "m", "verdicts": [
        {"id": "p9", "kind": "line_role", "points_at": ["ib_L0_001"], "answer": {"role": "wall"}, "reason_given": "r", "confidence": 0.8,
         "verdict": "accepted_from_documents", "label": "from_documents", "message": msg, "effect": effect, "changes_draft": True}]})
    assert C.check_accepted(doc) == [], C.check_accepted(doc)


def test_item6_the_answer_form_names_a_box_for_a_line_role_and_a_line_for_a_hull_wall():
    from wenart.reading_agent import schemas as SC

    text = SC.format_md()
    assert "pixel box on the drawn line or pair" in text and "`hull_wall`: the drawn line or pair" in text
