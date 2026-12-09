"""Round R2 (9 Dec 2026), items 5 to 7: what the reasoning reader says about findings, lines, rooms and openings acts on the reading.

Item 5: ``finding_verdict`` (a finding refuted with evidence: status ``refuted_by_agent``). Item 6: ``line_role``, a ``room`` kind and an
opening kind applied. Item 7: the packet. The producers are ``wenart.reading_agent.verify`` and ``apply``; the consumers are
``wenart.ingest.agent_reading``, ``wenart.reading_check`` and the loop. No pod, no model, no network.
"""
from __future__ import annotations

import pytest

from wenart.ingest import agent_reading as AGR
from wenart.reading_agent import verify as VF
from wenart.schema import contracts as C

# ============================================================================================================ item 5
# finding_verdict: a finding refuted by the reasoning reader, with evidence
def _finding_cx(severity="major", status=None, place=(5.0, 5.0)):
    from wenart.reading_agent.source import Source

    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "openings": [], "level_marks": [], "documents": [], "furniture": [],
         "walls": [{"id": "w_L0_001", "level_id": "L0", "start": [4.0, 5.0], "end": [6.0, 5.0], "thickness": 0.2},
                   {"id": "w_L0_009", "level_id": "L0", "start": [40.0, 50.0], "end": [46.0, 50.0], "thickness": 0.2}],
         "rooms": [{"id": "r_L0_001", "level_id": "L0", "room_type": "bedroom", "label": "bedroom", "polygon": [[3, 3], [7, 3], [7, 7], [3, 7]]}]}
    row = {"id": "sc001", "check": "RC4", "severity": severity, "level": "L0", "message": "a drawn wall is not built", "element_ids": ["w_L0_005"],
           "place": list(place) if place else None, "advisory": False}
    if status:
        row["status"] = status
    draft = {"self_check": {"findings": [row]}, "loop_findings": {"rows": [
        {"id": "lf_001", "level": "L0", "place": [5.0, 5.0], "check": "plausibility", "kind": "room_missing", "status": "open", "element_ids": [],
         "description": "no room here"}]}, "completions": []}
    return VF.Ctx(Source("p", b, {}), draft, [], VF.params())


def _fv(cx, evidence, finding="sc001", verdict="false", because="the wall is built at the place"):
    return VF.v_finding_verdict(cx, {"id": "f", "kind": "finding_verdict", "points_at": evidence,
                                     "answer": {"finding": finding, "verdict": verdict, "because": because}})


def test_item5_evidence_at_the_findings_place_is_accepted_and_far_evidence_is_rejected():
    verdict, msg, checks, effect, changes = _fv(_finding_cx(), ["w_L0_001"])
    assert verdict in (VF.FROM_DOCUMENTS, VF.INFERRED) and changes is True, msg
    assert effect["op"] == "finding_verdict" and effect["evidence"] == ["w_L0_001"] and effect["fingerprint"]["check"] == "RC4"
    assert effect["fingerprint"]["source"] == "self_check" and effect["source"] == "self_check"
    verdict, msg, checks, effect, _ = _fv(_finding_cx(), ["w_L0_009"])
    assert verdict == VF.REJECTED and "0 of the evidence ids fit sc001" in msg and "m from the finding" in msg
    assert not next(c for c in checks if c["name"] == "evidence_fits_the_finding")["ok"]
    # one of the finding's own element ids always fits
    assert _fv(_finding_cx(), ["w_L0_001"], verdict="by_design")[0] != VF.REJECTED


def test_item5_a_critical_finding_needs_two_fitting_evidence_ids_a_missing_finding_or_id_is_refused():
    cx = _finding_cx("critical")
    assert _fv(cx, ["w_L0_001"])[0] == VF.REJECTED
    assert _fv(cx, ["w_L0_001", "r_L0_001"])[0] != VF.REJECTED
    with pytest.raises(VF.Reject):
        _fv(_finding_cx(), ["w_L0_001"], finding="sc099")
    with pytest.raises(VF.Reject):
        _fv(_finding_cx(), ["w_nope"])
    # a finding that is not open any more is confirmed, nothing changes
    verdict, msg, _, _, changes = _fv(_finding_cx(status="refuted_by_code"), ["w_L0_001"])
    assert verdict == VF.INFERRED and changes is False and "refuted_by_code already" in msg


def test_item5_a_verdict_without_evidence_is_refused_whole_by_the_format_and_the_contract():
    from wenart.reading_agent import schemas as SC

    ex = dict(SC.EXAMPLES["finding_verdict"], points_at=[])
    assert SC.problems({"model": "m", "round": 1, "project": "p", "proposals": [ex]})
    bad = dict(SC.EXAMPLES["finding_verdict"], answer={"finding": "sc004", "verdict": "wrong", "because": "x"})
    assert SC.problems({"model": "m", "round": 1, "project": "p", "proposals": [bad]})
    assert C.check_finding_effect({"verdict": "false", "evidence": [], "fingerprint": {}}, "x")
    assert C.check_finding_effect({"verdict": "false", "evidence": ["w1"], "fingerprint": {"source": "loop", "check": "c", "message": "m"}}, "x") == []


def _fv_decision(source="self_check", finding="sc001", check="RC4", message="a drawn wall is not built", level="L0"):
    return {"id": "f1", "kind": "finding_verdict", "label": "from_documents", "model": "m", "round": 1, "reason": "built at the place", "message": "x",
            "confidence": 0.8,
            "effect": {"op": "finding_verdict", "target": finding, "finding": finding, "verdict": "false", "because": "the wall is built",
                       "evidence": ["w_L0_001"], "source": source, "level": level,
                       "fingerprint": {"source": source, "id": finding, "check": check, "level": level, "message": message, "element_ids": [],
                                       "place": [5.0, 5.0]}}}


def test_item5_applied_the_self_check_gives_the_finding_the_status_and_leaves_it_out_of_its_counts():
    from wenart import reading_check as RCK

    building = {"levels": [{"id": "L0"}]}
    got = AGR.apply_building(building, {"project": "p", "decisions": [_fv_decision()]})
    assert got[0]["outcome"] == "applied" and "refuted_by_agent" in got[0]["message"]
    assert building["agent_finding_verdicts"][0]["status"] == "refuted_by_agent" and building["agent_finding_verdicts"][0]["decided_by"] == "agent"
    assert AGR.apply_building(building, {"project": "p", "decisions": [_fv_decision()]})[0]["outcome"] == "confirmed"
    findings = [{"check": "RC4", "name": "drawn walls", "severity": "major", "level_id": "L0", "message": "a drawn wall is not built"},
                {"check": "RC4", "name": "drawn walls", "severity": "major", "level_id": "L0", "message": "another wall is not built"}]
    res = RCK.agent_verdicts(findings, building)
    assert res["matched"] == [{"verdict": "f1", "finding": "sc001", "check": "RC4"}] and res["unmatched"] == []
    assert findings[0]["status"] == "refuted_by_agent" and findings[0]["refuted_by"] == ["w_L0_001"] and findings[0]["decided_by"] == "agent"
    assert "status" not in findings[1]
    # a finding the new reading no longer has is reported as unmatched, never invented
    gone = RCK.agent_verdicts([findings[1]], building)
    assert gone["matched"] == [] and gone["unmatched"] == ["f1"]


def test_item5_applied_the_loop_marks_its_own_finding_and_a_cause_counts_only_open_ones():
    from wenart.reading_check import loop as LP

    assert "refuted_by_agent" in LP.STATUSES and "refuted_by_agent" in C.FINDING_STATUSES_AGENT
    recs = [{"id": "lf_001", "status": "open", "check": "plausibility"}, {"id": "lf_002", "status": "open", "check": "plausibility"}]
    row = {"id": "f1", "finding": "lf_001", "verdict": "false", "because": "a room is drawn", "evidence": ["r_L0_001"],
           "fingerprint": {"source": "loop", "id": "lf_001"}}
    assert LP.mark_refuted_by_agent(recs, [row, dict(row, finding="sc001", fingerprint={"source": "self_check"})]) == 1
    assert recs[0]["status"] == "refuted_by_agent" and recs[0]["refuted_by"] == ["r_L0_001"] and recs[1]["status"] == "open"
    assert LP.mark_refuted_by_agent(recs, [row]) == 0                   # already marked: not open any more


def test_item5_the_reading_check_counts_of_a_whole_reading_leave_the_refuted_finding_out(tmp_path):
    from wenart import reading_check as RCK
    from wenart.reading_agent import apply as AP

    assert AP.self_check_of({"verdict": "ready", "counts": {}, "findings": [{"status": "refuted_by_agent"}, {}]}) == \
        {"verdict": "ready", "counts": {}, "findings": 1, "refuted_by_agent": 1}
    assert RCK.AGENT_STATUS == "refuted_by_agent"
