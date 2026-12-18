"""Round S21 (18 Dec 2026), part 2: the reasoning reader names what an unlabelled outdoor strip is (``outdoor_kind``; generated plans only)."""
from __future__ import annotations


# ------------------------------------------------------------------------------------------------ the reader's question outdoor_kind
import copy                                                      # noqa: E402

from tests.test_roundS21_strips_20261218 import OD, CT, _stage, plan                # noqa: E402

from wenart.ingest import agent_outdoor as AO                    # noqa: E402
from wenart.ingest import agent_reading as AGR                   # noqa: E402
from wenart.reading_agent import questions as QS                 # noqa: E402
from wenart.reading_agent import schemas as SC                   # noqa: E402
from wenart.reading_agent import source as SR                    # noqa: E402
from wenart.reading_agent import verify as VF                    # noqa: E402


def _built(upper=True, covers=True, **kw):
    out, building, _w, _i = _stage(plan(**kw), upper=upper, upper_covers=covers)
    building["levels"] = [{"id": "L0", "order": 0}, {"id": "L1", "order": 1}]
    building["site"]["outdoor_spaces"] = out
    return out, building


def _cx(building):
    return VF.Ctx(SR.Source("p", building, {}), {}, [], VF.params())


def _prop(ref, kind):
    return {"id": "p1", "kind": "outdoor_kind", "points_at": [ref], "answer": {"kind": kind}, "reason": "the plan above is set back over the strip", "confidence": 0.7}


def _dec(v, **kw):
    return dict({"id": "p1", "kind": "outdoor_kind", "label": "inferred", "reason": "the plan above is set back", "message": v[1], "effect": v[3], "model": "m", "round": 2,
                 "confidence": 0.7, "decided_by": "agent"}, **kw)


def test_the_proposal_format_lists_outdoor_kind_with_a_text_answer():
    assert "outdoor_kind" in SC.KINDS and "`outdoor_kind`" in SC.FORMAT_MD and SC.proposal_problems(SC.EXAMPLES["outdoor_kind"], "x") == []
    assert SC.proposal_problems(_prop("os_a", "garden"), "x"), "a kind outside the list"
    assert SC.proposal_problems(dict(_prop("os_a", "loggia"), answer={"kind": "loggia", "polygon": "x"}), "x")


def test_code_checks_the_answer_against_the_storey_above():
    out, b = _built()                                            # a storey spans it: a loggia
    ref = out[0]["id"]
    assert VF.v_outdoor_kind(_cx(b), _prop(ref, "loggia"))[4] is False, "already a loggia"
    assert VF.v_outdoor_kind(_cx(b), _prop(ref, "balcony"))[0] == VF.REJECTED, "a covered strip is no balcony"
    assert VF.v_outdoor_kind(_cx(b), _prop(ref, "terrace"))[0] == VF.REJECTED
    assert VF.v_outdoor_kind(_cx(b), _prop(ref, "keep"))[4] is False
    v = VF.v_outdoor_kind(_cx(b), _prop(ref, "not_outdoor"))
    assert v[0] == VF.INFERRED and v[4] is True and v[3]["kind"] == "not_outdoor"
    out, b = _built(upper=False)                                 # nothing above: a balcony
    ref = out[0]["id"]
    assert VF.v_outdoor_kind(_cx(b), _prop(ref, "loggia"))[0] == VF.REJECTED, "no storey above: no loggia"
    v = VF.v_outdoor_kind(_cx(b), _prop(ref, "terrace"))
    assert v[0] == VF.INFERRED and v[4] is True and v[3]["op"] == "outdoor_kind" and v[3]["was"] == "balcony"


def test_the_decision_changes_the_kind_and_labels_it_agent_or_withdraws_the_space():
    out, b = _built(upper=False)
    ref = out[0]["id"]
    v = VF.v_outdoor_kind(_cx(copy.deepcopy(b)), _prop(ref, "terrace"))
    res = AO.apply_kind(b, _dec(v), AGR.outcome, AGR.adjusted)
    assert res["outcome"] == "applied", res
    s = b["site"]["outdoor_spaces"][0]
    assert s["kind"] == "terrace" and s["strip"]["decision"]["decided_by"] == "agent" and s["strip"]["decision"]["was"] == "balcony"
    assert s["adjusted_by_ai"]["by"] == "agent" and s["adjusted_by_ai"]["changed"]["kind"] == ["balcony", "terrace"] and s["guard"]["kind"] == "railing"
    assert CT.check_outdoor_space(s, b) == []
    assert AO.apply_kind(b, _dec(v), AGR.outcome, AGR.adjusted)["outcome"] == "confirmed"
    v = VF.v_outdoor_kind(_cx(copy.deepcopy(b)), _prop(ref, "not_outdoor"))
    res = AO.apply_kind(b, _dec(v), AGR.outcome, AGR.adjusted)
    assert res["outcome"] == "applied" and len(b["site"]["outdoor_spaces"]) == 1 and b["site"]["outdoor_spaces_refused"][0]["refused"]["rule"] == "reading_agent_outdoor_kind"
    gone = b["site"]["outdoor_strips"][0]["id"]
    assert next(r for r in b["site"]["outdoor_strips"] if r["id"] == gone)["space"]["finding"] == "answer"
    assert CT.check_accepted({"project": "p", "round": 2, "model": "m", "decisions": [_dec(v, effect=dict(v[3]))]}) == []


def test_the_question_names_the_built_strips_and_the_listed_ones_and_a_listed_strip_answered_is_built_later():
    out, b = _built()
    qs = [q for q in QS.build(SR.Source("p", b, {}), {"self_check": {"findings": []}, "loop_findings": {"rows": []}, "per_level": {}, "levels": [],
                                                       "stairs": [], "completions": [], "regions": []}, VF.params()) if q["kind"] == "outdoor_kind"]
    assert len(qs) == 2 and qs[0]["answer_kind"] == "outdoor_kind" and qs[0]["options"] == ["loggia", "balcony", "terrace", "not_outdoor", "keep"]
    assert qs[0]["draft_answer"]["kind"] == "loggia" and qs[0]["draft_answer"]["guard"] == "railing" and qs[0]["draft_answer"]["above"] == "L1"
    out, b = _stage(plan(furniture=False), upper=False)[:2]
    b["levels"] = [{"id": "L0", "order": 0}]
    row = b["site"]["outdoor_strips_listed"][0]
    assert row["decision"]["kind"] == "balcony" and row["decision"]["above"] is None
    v = VF.v_outdoor_kind(_cx(copy.deepcopy(b)), _prop(row["id"], "balcony"))
    assert v[0] == VF.INFERRED and v[4] is True, v[1]
    assert VF.v_outdoor_kind(_cx(copy.deepcopy(b)), _prop(row["id"], "loggia"))[0] == VF.REJECTED
    res = AO.apply_kind(b, _dec(v), AGR.outcome, AGR.adjusted)
    assert res["outcome"] == "applied" and len(b["site"]["outdoor_strips_listed"]) == 1 and b["site"]["outdoor_strips"][0]["answer"]["kind"] == "balcony"
    assert AO.apply_kind(b, _dec(v), AGR.outcome, AGR.adjusted)["outcome"] == "confirmed"
    # the next levels run builds it
    levels = [{"id": "L0", "elevation": 0.0, "order": 0}]
    again = OD.outdoor_spaces(b, levels, {"L0": [[0, 5.1], [12, 5.1], [12, 12], [0, 12]]}, [], [], lambda x, y: 0.0, [], [])
    assert len(again) == 1 and again[0]["kind"] == "balcony"
