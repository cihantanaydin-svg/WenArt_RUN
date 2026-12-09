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


# ============================================================================================================ item 6
# line_role, room_add and opening_add applied on the finished reading
def _house6():
    """L0: two rooms (A 0-3, B 3-6 wide, 3 m deep) round the walls, a wall between them, and a short stub inside A that no room needs."""
    def wall(i, a, b):
        return {"id": f"w_L0_{i:03d}", "level_id": "L0", "start": list(a), "end": list(b), "thickness": 0.2, "height": 2.7, "exterior": False,
                "status": "verified"}
    walls = [wall(1, (0, 0), (6, 0)), wall(2, (6, 0), (6, 3)), wall(3, (6, 3), (0, 3)), wall(4, (0, 3), (0, 0)), wall(5, (3, 0), (3, 3)),
             wall(6, (1, 1.5), (2, 1.5))]
    room = lambda i, x0, x1: {"id": f"r_L0_{i}", "level_id": "L0", "label": "Oda", "room_type": "bedroom",
                              "polygon": [[x0, 0], [x1, 0], [x1, 3], [x0, 3]]}
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "walls": walls, "rooms": [room(1, 0, 3), room(2, 3, 6)], "openings": [],
            "furniture": []}


def _dec6(op, effect, label="from_documents", did="d6"):
    return {"id": did, "kind": op, "label": label, "model": "m", "round": 1, "reason": "the drawing shows it", "message": "x", "confidence": 0.7,
            "effect": dict({"op": op}, **effect)}


RECS6 = {"L0": [{"id": "LINE:A1+LINE:A2", "kind": "wall_or_notation", "layer": "KOT", "rule": "secondary_cap", "final_answer": "notation",
                 "features": {"width": 0.16, "length": 1.5}, "line": [[4.0, 1.0], [5.5, 1.0]], "place": [4.75, 1.0]},
                {"id": "LINE:B1+LINE:B2", "kind": "wall_or_notation", "layer": "DUVAR", "rule": "wall_chosen_layer", "final_answer": "wall",
                 "features": {"width": 0.2}, "line": [[1.0, 1.5], [2.0, 1.5]], "place": [1.5, 1.5]}]}


def test_item6_a_notation_pair_the_reader_says_is_a_wall_gets_a_wall_with_its_evidence():
    b = _house6()
    dec = _dec6("line_role", {"target": "ls_L0_001", "level": "L0", "role": "wall", "was": "notation", "entities": "LINE:A1+LINE:A2", "layer": "KOT"})
    got = AGR.apply_building(b, {"project": "p", "decisions": [dec]}, decisions=RECS6)
    assert got[0]["outcome"] == "applied", got
    w = b["walls"][-1]
    assert w["id"] == "w_L0_a1" and w["start"] == [4.0, 1.0] and w["end"] == [5.5, 1.0] and w["thickness"] == 0.16 and w["height"] == 2.7
    assert w["evidence"][0]["method"] == "vector" and w["evidence"][0]["entity"] == "LINE:A1+LINE:A2" and w["evidence"][0]["model"] == "m"
    assert w["adjusted_by_ai"]["by"] == "agent" and w["inferred"] is False
    # a second apply finds the wall there
    assert AGR.apply_building(b, {"project": "p", "decisions": [dec]}, decisions=RECS6)[0]["outcome"] == "confirmed"
    # without the wall reader's record (a stored reading) the decision is only recorded
    assert AGR.apply_building(_house6(), {"project": "p", "decisions": [dec]}, decisions=None)[0]["outcome"] == "recorded"
    # an inferred decision builds an inferred wall
    inf = AGR.apply_building(_house6(), {"project": "p", "decisions": [dict(dec, label="inferred")]}, decisions=RECS6)
    assert inf[0]["outcome"] == "applied"


def test_item6_a_wall_the_reader_says_is_notation_is_removed_only_when_no_room_needs_it():
    b = _house6()
    stub = _dec6("line_role", {"target": "ls_L0_002", "level": "L0", "role": "notation", "was": "wall", "entities": "LINE:B1+LINE:B2"}, did="stub")
    got = AGR.apply_building(b, {"project": "p", "decisions": [stub]}, decisions=RECS6)
    assert got[0]["outcome"] == "applied" and "w_L0_006" not in {w["id"] for w in b["walls"]}
    assert b["agent_removed_walls"][0]["wall"]["id"] == "w_L0_006" and b["agent_removed_walls"][0]["model"] == "m"
    # the wall between the two rooms bounds both: it stays
    mid = _dec6("line_role", {"target": "w_L0_005", "level": "L0", "role": "notation", "was": "wall"}, did="mid")
    got = AGR.apply_building(b, {"project": "p", "decisions": [mid]})
    assert got[0]["outcome"] == "failed" and "r_L0_" in got[0]["message"] and "w_L0_005" in {w["id"] for w in b["walls"]}
    # a wall that carries an opening stays too
    c = _house6()
    c["rooms"] = []
    c["openings"] = [{"id": "d1", "type": "door", "level_id": "L0", "wall_id": "w_L0_006", "center": [1.5, 1.5]}]
    assert AGR.apply_building(c, {"project": "p", "decisions": [stub]}, decisions=RECS6)[0]["outcome"] == "failed"
    assert "line_role" not in AGR.RECORDED_OPS and AGR.RECORDED_OPS == VF.RECORDED_OPS


def _text_cx(building, text="DEPO", at=(1.5, 1.5)):
    from wenart.reading_agent.source import Source, Thing

    src = Source("p", building, {})
    cx = VF.Ctx(src, {"completions": []}, [], VF.params())
    real = src.resolve

    def resolve(ref):
        if ref == "TEXT:T1":
            return Thing(id=ref, kind="text", level="L0", text=text, bpoints=[tuple(at)], points=[(0, 0)])
        return real(ref)
    src.resolve = resolve
    return cx


def _closed_house():
    """One closed 2 x 2.5 m face (a store) cut off in the corner of the house, no room read in it."""
    b = _house6()
    b["rooms"] = [r for r in b["rooms"] if r["id"] == "r_L0_2"]
    b["walls"] = [w for w in b["walls"] if w["id"] != "w_L0_006"]
    return b


def test_item6_room_add_finds_the_closed_face_round_the_label_and_checks_its_area():
    cx = _text_cx(_closed_house())
    rec = {"id": "r", "kind": "room_add", "points_at": ["TEXT:T1"], "answer": {"area_range": "medium"}}
    verdict, msg, checks, effect, changes = VF.v_room_add(cx, rec)
    assert verdict == VF.INFERRED and changes is True and effect["op"] == "room_add" and effect["label"] == "DEPO", msg
    assert effect["area_m2"] == pytest.approx(2.8 * 2.8, abs=0.01) and len(effect["polygon"]) == 4
    # the area is named: the same face is no large room
    large = VF.v_room_add(cx, dict(rec, answer={"area_range": "large"}))
    assert large[0] == VF.REJECTED and "outside 25.0 to 300.0" in large[1]
    # a text that is no room name, a text outside every face, a text inside a room
    assert VF.v_room_add(_text_cx(_closed_house(), text="1.20"), rec)[0] == VF.REJECTED
    assert VF.v_room_add(_text_cx(_closed_house(), at=(10.0, 10.0)), rec)[0] == VF.REJECTED
    covered = VF.v_room_add(_text_cx(_closed_house(), at=(4.5, 1.5)), rec)
    assert covered[0] == VF.INFERRED and covered[4] is False and "covers" in covered[1]


def test_item6_room_add_applied_the_room_carries_its_label_outline_and_evidence():
    b = _closed_house()
    cx = _text_cx(b)
    verdict, msg, checks, effect, _ = VF.v_room_add(cx, {"id": "r", "kind": "room_add", "points_at": ["TEXT:T1"], "answer": {"area_range": "medium"}})
    dec = _dec6("room_add", dict(effect), label="inferred", did="ra")
    got = AGR.apply_building(b, {"project": "p", "decisions": [dec]})
    assert got[0]["outcome"] == "applied", got
    room = b["rooms"][-1]
    assert room["id"] == "r_L0_a1" and room["label_raw"] == "DEPO" and room["polygon"] == effect["polygon"] and room["inferred"] is True
    assert room["evidence"][0]["entity"] == "TEXT:T1" and room["evidence"][0]["method"] == "inferred" and room["adjusted_by_ai"]["by"] == "agent"
    assert AGR.apply_building(b, {"project": "p", "decisions": [dec]})[0]["outcome"] == "confirmed"          # a room covers it now


def _gap_cx(building, features=None, gaps=None):
    from wenart.reading_agent.source import Source, Thing

    src = Source("p", building, {})
    gap = {"id": "gp_L0_001", "level": "L0", "place": [3.0, 1.5], "final_answer": "closed_wall", "width": 0.9}
    src.gap_decisions = lambda lid: list(gaps if gaps is not None else [gap])
    real = src.resolve

    def resolve(ref):
        if ref == "gp_L0_001":
            return Thing(id=ref, kind="gap", level="L0", points=[(3.0, 1.5)], bpoints=[(3.0, 1.5)], data=gap)
        if ref.startswith("image:"):
            return Thing(id=ref, kind="image_box", level="L0", bpoints=[(2.8, 1.3), (3.2, 1.7)], points=[(0, 0)])
        return real(ref)
    src.resolve = resolve
    cx = VF.Ctx(src, {"completions": []}, [], VF.params())
    VF.gap_record = lambda cx_, gid: {"features": features or {}}                   # restored by the fixture below
    return cx


@pytest.fixture
def restore_gap_record():
    orig = VF.gap_record
    yield
    VF.gap_record = orig


def test_item6_opening_add_needs_a_gap_or_symbol_and_the_drawn_evidence_must_not_contradict(restore_gap_record):
    b = _house6()
    rec = {"id": "o", "kind": "opening_add", "points_at": ["gp_L0_001"], "answer": {"type": "door"}}
    verdict, msg, checks, effect, changes = VF.v_opening_add(_gap_cx(b, {"arcs_swing": 2}), rec)
    assert verdict == VF.FROM_DOCUMENTS and effect["op"] == "opening_add" and effect["place"] == [3.0, 1.5] and changes is True
    assert VF.v_opening_add(_gap_cx(b, {"glass_lines": 3}), rec)[0] == VF.REJECTED                       # a window drawn, no swing
    assert VF.v_opening_add(_gap_cx(b, {"arcs_swing": 2}), dict(rec, answer={"type": "window"}))[0] == VF.REJECTED
    assert VF.v_opening_add(_gap_cx(b, {}), rec)[0] == VF.INFERRED                                       # nothing either way
    # a pixel box: the gap decision inside it is the gap; a box with none is a rejection
    box = dict(rec, points_at=["image:p:1,2,3,4"])
    assert VF.v_opening_add(_gap_cx(b, {"arcs_swing": 1}), box)[0] == VF.FROM_DOCUMENTS
    none = VF.v_opening_add(_gap_cx(b, {}, gaps=[]), box)
    assert none[0] == VF.REJECTED and "no gap or symbol" in none[1]


def test_item6_opening_add_applied_cuts_the_opening_in_the_wall_at_the_gap():
    b = _house6()
    eff = {"target": "gp_L0_001", "level": "L0", "type": "door", "place": [3.0, 1.5], "width": 0.9, "gap": "gp_L0_001"}
    got = AGR.apply_building(b, {"project": "p", "decisions": [_dec6("opening_add", eff, label="inferred", did="oa")]})
    assert got[0]["outcome"] == "applied", got
    o = b["openings"][-1]
    assert o["id"] == "o_L0_a1" and o["wall_id"] == "w_L0_005" and o["type"] == "door" and o["center"] == [3.0, 1.5] and o["width"] == 0.9
    assert o["evidence"][0]["model"] == "m" and o["adjusted_by_ai"]["by"] == "agent" and o["inferred"] is True
    again = AGR.apply_building(b, {"project": "p", "decisions": [_dec6("opening_add", eff, label="inferred", did="oa")]})
    assert again[0]["outcome"] == "confirmed"
    far = AGR.apply_building(_house6(), {"project": "p", "decisions": [_dec6("opening_add", dict(eff, place=[20.0, 20.0]), did="ob")]})
    assert far[0]["outcome"] == "failed" and "no wall" in far[0]["message"]
    # a window where a door stands is retyped by the existing rule
    win = AGR.apply_building(b, {"project": "p", "decisions": [_dec6("opening_add", dict(eff, type="window"), did="oc")]})
    assert win[0]["outcome"] == "applied" and b["openings"][-1]["type"] == "window"


def test_item6_the_contracts_name_the_new_effects():
    assert C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [{
        "id": "d", "decided_by": "agent", "label": "inferred", "model": "m", "reason": "r", "message": "x", "round": 1,
        "effect": {"op": "room_add", "target": "TEXT:T1", "level": "L0", "label": "DEPO", "size": "medium", "at": [1.5, 1.5]}}]}) == []
    bad = C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [{
        "id": "d", "decided_by": "agent", "label": "inferred", "model": "m", "reason": "r", "message": "x", "round": 1,
        "effect": {"op": "opening_add", "target": "gp_L0_001", "level": "L0"}}]})
    assert any("effect.type is missing" in x for x in bad) and any("effect.place is missing" in x for x in bad)
