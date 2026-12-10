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
# finding_verdict: a finding refuted by the reasoning reader, with evidence that FITS the kind of the finding (review of 9 Dec 2026, B4)
def _building5():
    sq = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]       # noqa: E731
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}],
            "openings": [{"id": "d_L0_001", "level_id": "L0", "type": "door", "center": [7.0, 5.0], "width": 0.9},
                         {"id": "d_L0_002", "level_id": "L0", "type": "door", "center": [20.0, 20.0], "width": 0.9},
                         {"id": "win_L0_001", "level_id": "L0", "type": "window", "center": [7.0, 5.0], "width": 1.2}],
            "level_marks": [{"id": "lm_1", "level_id": "L1", "value": 3.02, "point": [5.0, 5.0], "raw": "+3.02"},
                            {"id": "lm_2", "level_id": "L1", "value": 4.50, "point": [5.0, 5.0], "raw": "+4.50"}],
            "documents": [], "furniture": [],
            "walls": [{"id": "w_L0_001", "level_id": "L0", "start": [4.0, 5.0], "end": [6.0, 5.0], "thickness": 0.2},
                      {"id": "w_L0_009", "level_id": "L0", "start": [40.0, 50.0], "end": [46.0, 50.0], "thickness": 0.2}],
            "rooms": [{"id": "r_L0_001", "level_id": "L0", "room_type": "bedroom", "label": "ODA", "polygon": sq(3, 3, 7, 7)},
                      {"id": "r_L0_002", "level_id": "L0", "room_type": "hall", "label": "ANTRE", "polygon": sq(7, 3, 10, 7)},
                      {"id": "r_L0_003", "level_id": "L0", "room_type": "bedroom", "label": "ODA", "polygon": sq(40, 50, 44, 54)},
                      {"id": "r_L0_004", "level_id": "L0", "room_type": "bedroom", "label": "Oda", "polygon": sq(4, 4, 6, 6)},
                      {"id": "r_L0_005", "level_id": "L0", "room_type": "living", "label": "SALON", "polygon": sq(4, 4, 20, 20)},
                      {"id": "r_L0_006", "level_id": "L0", "room_type": "living", "label": "SALON", "polygon": sq(9, 9, 12, 12)}]}


def _finding_cx(severity="major", status=None, place=(5.0, 5.0), kind="room_missing", check="inventory", source="loop", level="L0", message=None,
                description="the drawing labels 'ODA' here; the reading has no room there", ids=(), **extra):
    from wenart.reading_agent.source import Source

    row = {"id": "f_001", "check": check, "kind": kind, "severity": severity, "level": level, "message": message or description,
           "description": description, "element_ids": list(ids), "place": list(place) if place else None, "advisory": False, **extra}
    if status:
        row["status"] = status
    draft = {"self_check": {"findings": [row] if source == "self_check" else []},
             "loop_findings": {"rows": [row] if source == "loop" else []}, "completions": []}
    return VF.Ctx(Source("p", _building5(), {}), draft, [], VF.params())


def _fv(cx, evidence, finding="f_001", verdict="false", because="the room is there"):
    return VF.v_finding_verdict(cx, {"id": "f", "kind": "finding_verdict", "points_at": evidence,
                                     "answer": {"finding": finding, "verdict": verdict, "because": because}})


def test_item5_evidence_that_fits_the_kind_refutes_and_a_near_id_that_does_not_fit_does_not():
    # 'room not read': a room of that label that holds the place fits ...
    verdict, msg, checks, effect, changes = _fv(_finding_cx(), ["r_L0_001"])
    assert verdict in (VF.FROM_DOCUMENTS, VF.INFERRED) and changes is True, msg
    assert effect["op"] == "finding_verdict" and effect["fit_rule"] == "room_missing" and effect["evidence"] == ["r_L0_001"]
    assert effect["fingerprint"]["source"] == "loop" and effect["source"] == "loop"
    # ... a wall 1 m from the place is near but is no room: rejected with why
    verdict, msg, checks, _, changes = _fv(_finding_cx(), ["w_L0_001"])
    assert verdict == VF.REJECTED and "not the label" in msg and changes is True
    assert not next(c for c in checks if c["name"] == "evidence_fits_the_finding")["ok"]
    # a room of another label, and a room of that label far from the place
    assert _fv(_finding_cx(), ["r_L0_002"])[0] == VF.REJECTED
    assert _fv(_finding_cx(), ["r_L0_003"])[0] == VF.REJECTED
    # the label is the words, not the spelling or the case
    assert _fv(_finding_cx(description="the drawing labels 'oda 12,5 m2' here; no room"), ["r_L0_001"])[0] != VF.REJECTED


def test_item5_a_finding_of_a_whole_level_needs_the_rule_and_the_level_and_a_wrong_level_is_refused():
    # RC9: a level mark that gives the model's elevation and lies nearer to it than the section's value the finding used
    msg = "L1: section A puts the floor at 4.50 m, the model at 3.00 m (level_mark)"
    cx = _finding_cx(check="RC9", source="self_check", kind=None, level="L1", place=None, message=msg, description=msg, section_floor_m=4.5)
    verdict, m, _, effect, _ = _fv(cx, ["lm_1"])
    assert verdict != VF.REJECTED and effect["fit_rule"] == "RC9", m
    # the mark that IS the section's value does not refute it; a level that is not the finding's does not either
    assert _fv(cx, ["lm_2"])[0] == VF.REJECTED
    assert _fv(cx, ["w_L0_001"])[0] == VF.REJECTED
    cx_none = _finding_cx(check="RC9", source="self_check", kind=None, level=None, place=None, message=msg, description=msg, section_floor_m=4.5)
    assert _fv(cx_none, ["lm_1"])[0] == VF.REJECTED                      # no level: nothing is "on the level"
    # review pass 2 (S2): the section's value is the finding's own field; the message text is not parsed. Round R4 (cause 6): without
    # the field the mark that gives the model's elevation still refutes a finding about the level (it names no elements), and a
    # finding that names elements (the terrain at a door) is about them: no level mark refutes it
    bare = _finding_cx(check="RC9", source="self_check", kind=None, level="L1", place=None, message=msg, description=msg)
    verdict, m, _, effect, changes = _fv(bare, ["lm_1"])
    assert verdict != VF.REJECTED and changes is True and effect["fit_rule"] == "RC9", m
    assert _fv(bare, ["lm_2"])[0] == VF.REJECTED
    named = _finding_cx(check="RC9", source="self_check", kind=None, level="L1", place=None, message=msg, description=msg, ids=("d_L1_001",))
    assert _fv(named, ["lm_1"])[0] == VF.REJECTED
    # a section value nearer to the model than the mark does not make the mark evidence against it
    near = _finding_cx(check="RC9", source="self_check", kind=None, level="L1", place=None, message=msg, description=msg, section_floor_m=3.01)
    assert _fv(near, ["lm_1"])[0] == VF.REJECTED


def test_item5_a_door_finding_needs_a_door_of_a_landing_room_and_a_mirror_twin_needs_the_twin_room():
    d = "the lift door opens into a flat"
    cx = _finding_cx(kind="lift_door_into_flat", description=d, place=(7.0, 5.0), ids=("d_L0_001",))
    assert _fv(cx, ["d_L0_001"])[0] != VF.REJECTED
    # a window in the same place is no door; a door that no landing room holds is no landing door
    assert _fv(_finding_cx(kind="lift_door_into_flat", description=d, place=(7.0, 5.0)), ["win_L0_001"])[0] == VF.REJECTED
    assert _fv(_finding_cx(kind="lift_door_into_flat", description=d, place=(20.0, 20.0)), ["d_L0_002"])[0] == VF.REJECTED
    twin = _finding_cx(kind="mirror_twin_missing", description="the plan mirrors about the vertical axis; 'ODA' (r_L0_001) has no twin")
    assert _fv(twin, ["r_L0_001"])[0] != VF.REJECTED
    assert _fv(_finding_cx(kind="mirror_twin_missing", description="'ANTRE' has no twin", place=(40.0, 50.0)), ["r_L0_002"])[0] == VF.REJECTED


def test_item5_a_kind_without_a_rule_is_recorded_and_refutes_nothing():
    cx = _finding_cx(kind="habitable_no_window", description="r_L0_001: a habitable room with no window")
    verdict, msg, checks, effect, changes = _fv(cx, ["r_L0_001"])
    assert verdict == VF.INFERRED and changes is False and "no fit rule" in msg and effect["fit_rule"] is None
    assert not next(c for c in checks if c["name"] == "a_fit_rule_exists")["ok"]
    # a finding that is not open any more is confirmed, nothing changes; a finding or id the packet lacks is refused
    verdict, msg, _, _, changes = _fv(_finding_cx(status="refuted_by_code"), ["r_L0_001"])
    assert verdict == VF.INFERRED and changes is False and "refuted_by_code already" in msg
    with pytest.raises(VF.Reject):
        _fv(_finding_cx(), ["r_L0_001"], finding="f_099")
    with pytest.raises(VF.Reject):
        _fv(_finding_cx(), ["w_nope"])


def test_item5_a_critical_finding_needs_two_fitting_evidence_ids():
    cx = _finding_cx(severity="critical")
    assert _fv(cx, ["r_L0_001"])[0] == VF.REJECTED
    assert _fv(cx, ["r_L0_001", "r_L0_004"])[0] != VF.REJECTED                  # two different rooms of that label hold the place
    verdict, msg, checks, effect, _ = _fv(cx, ["r_L0_001", "r_L0_001"])                # one id twice is one piece of evidence
    assert verdict == VF.REJECTED and effect["evidence"] == ["r_L0_001"] and "1 of the evidence ids fit" in msg, msg


def test_item5_the_thresholds_of_the_fit_rules_are_named():
    import yaml
    from pathlib import Path
    from wenart.reading_agent import BUILTIN

    y = yaml.safe_load((Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["reading_agent"]
    for k in ("finding_mark_tol_m", "finding_landing_room_types"):
        assert y[k] == BUILTIN[k], k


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
                       "evidence": ["w_L0_001"], "source": source, "level": level, "fit_rule": "room_missing",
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


# ---------------------------------------------------------------------------------------------------- review of 9 Dec 2026: S3 named thresholds
def test_review_s3_the_thresholds_of_the_builders_are_named_and_read_where_they_act(monkeypatch):
    import wenart.reading_agent as RA
    from pathlib import Path

    import yaml

    from wenart.ingest import agent_build as AB

    keys = ("apply_reach_min_m", "line_wall_pad_m", "line_wall_confirm_pad_m", "line_wall_thickness_min_m", "build_wall_thickness_m",
            "build_wall_height_m", "build_opening_width_min_m", "build_opening_margin_m", "candidate_rotation_tol_deg", "region_mpu_default")
    y = yaml.safe_load((Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["reading_agent"]
    for k in keys:
        assert y[k] == RA.BUILTIN[k], k
    got = AGR.params()
    assert got["reach_min_m"] == y["apply_reach_min_m"] and got["top_of_stair_above_share"] == y["top_of_stair_above_share"]
    src = Path(AB.__file__).read_text(encoding="utf-8")
    for literal in ("or 2.8", "max(width, 0.6)", "+ 0.03)", "or 0.2)", "max(0.1,"):
        assert literal not in src, literal
    # the builder reads them: a wider least opening, a lower default wall height
    eff = {"target": "gp_L0_001", "level": "L0", "type": "door", "place": [3.0, 1.5], "width": 0.5, "gap": "gp_L0_001"}
    b = _house6()
    AGR.apply_building(b, {"project": "p", "decisions": [_dec6("opening_add", eff, label="inferred", did="oa")]})
    assert b["openings"][-1]["width"] == 0.6
    real = RA.params
    monkeypatch.setattr(RA, "params", lambda *a, **k: dict(real(*a, **k), build_opening_width_min_m=1.2, build_wall_height_m=1.9))
    b2 = _house6()
    b2["walls"][4].pop("height", None)
    AGR.apply_building(b2, {"project": "p", "decisions": [_dec6("opening_add", eff, label="inferred", did="oa")]})
    o = b2["openings"][-1]
    assert o["width"] == 1.2 and o["height"] == 1.9


# ---------------------------------------------------------------------------------------------------- review of 9 Dec 2026: S4 line_role
def test_review_s4_a_wall_that_runs_on_beyond_the_pair_is_not_removed_and_a_wall_without_the_record_is_only_recorded():
    b = _house6()
    b["walls"].append({"id": "w_L0_007", "level_id": "L0", "start": [0.5, 2.0], "end": [2.5, 2.0], "thickness": 0.2, "height": 2.7,
                       "exterior": False, "status": "verified"})
    recs = {"L0": [dict(RECS6["L0"][1], line=[[1.0, 2.0], [1.5, 2.0]], place=[1.25, 2.0])]}          # the pair is the middle quarter of it
    dec = _dec6("line_role", {"target": "w_L0_007", "level": "L0", "role": "notation", "was": "wall", "entities": "LINE:B1+LINE:B2"}, did="long")
    got = AGR.apply_building(b, {"project": "p", "decisions": [dec]}, decisions=recs)
    assert got[0]["outcome"] == "failed" and "runs on beyond the drawn pair" in got[0]["message"], got
    assert "w_L0_007" in {w["id"] for w in b["walls"]} and "agent_removed_walls" not in b
    # the same wall with no pair record in the run: nothing shows it is only that pair
    got = AGR.apply_building(b, {"project": "p", "decisions": [dec]})
    assert got[0]["outcome"] == "recorded" and "only that pair" in got[0]["message"]
    assert "w_L0_007" in {w["id"] for w in b["walls"]}
    # the wall that is the pair (the existing stub) is removed
    stub = _dec6("line_role", {"target": "w_L0_006", "level": "L0", "role": "notation", "was": "wall", "entities": "LINE:B1+LINE:B2"}, did="stub")
    assert AGR.apply_building(b, {"project": "p", "decisions": [stub]}, decisions=RECS6)[0]["outcome"] == "applied"


def test_review_s4_the_method_of_a_built_wall_comes_from_the_layer_of_its_lines_not_from_the_label():
    for label in ("from_documents", "inferred"):
        b = _house6()
        dec = _dec6("line_role", {"target": "ls_L0_001", "level": "L0", "role": "wall", "was": "notation", "entities": "LINE:A1+LINE:A2",
                                  "layer": "KOT"}, label=label)
        assert AGR.apply_building(b, {"project": "p", "decisions": [dec]}, decisions=RECS6)[0]["outcome"] == "applied"
        w = b["walls"][-1]
        assert w["evidence"][0]["method"] == "vector" and w["evidence"][0]["layer"] == "KOT" and w["inferred"] is (label == "inferred")
    # a pair record that names no layer: the lines are not shown to be drawn, whatever the label says
    b = _house6()
    bare = {"L0": [{k: v for k, v in RECS6["L0"][0].items() if k != "layer"}]}
    dec = _dec6("line_role", {"target": "ls_L0_001", "level": "L0", "role": "wall", "was": "notation", "entities": "LINE:A1+LINE:A2"})
    assert AGR.apply_building(b, {"project": "p", "decisions": [dec]}, decisions=bare)[0]["outcome"] == "applied"
    assert b["walls"][-1]["evidence"][0]["method"] == "inferred"


# ---------------------------------------------------------------------------------------------------- review of 9 Dec 2026: S5 contracts
def _verdict_row(**kw):
    row = {"id": "fv1", "finding": "f_001", "source": "loop", "verdict": "false", "because": "the room is there", "evidence": ["r_L0_001"],
           "fit_rule": "room_missing", "fingerprint": {"check": "inventory", "level": "L0", "message": "m", "source": "loop"}, "status": "refuted_by_agent", "decided_by": "agent"}
    row.update(kw)
    return row


def test_review_s5_the_finding_verdict_rows_the_file_and_the_loop_statuses_have_contracts():
    from wenart.ingest import agent_build as AB
    from wenart.reading_check import loop as LP

    # the row the apply step really writes into the building
    b: dict = {}
    dec = {"id": "fv9", "kind": "finding_verdict", "model": "m", "round": 1, "label": "inferred", "reason": "r",
           "effect": {"op": "finding_verdict", "finding": "f_001", "verdict": "false", "because": "x", "evidence": ["r_L0_001"], "source": "loop", "fit_rule": "room_missing",
                      "fingerprint": {"check": "inventory", "level": "L0", "message": "m", "source": "loop"}}}
    assert AGR.refute_finding(b, dec)["outcome"] == "applied" and C.check_agent_finding_verdicts(b) == []
    assert C.check_building(b) == []
    b["agent_finding_verdicts"].append(_verdict_row(id="fv9", status="open", evidence=[], verdict="maybe"))
    got = C.check_agent_finding_verdicts(b)
    assert any("used twice" in x for x in got) and any("status" in x for x in got) and any("evidence" in x for x in got) and any("verdict" in x for x in got), got
    assert any("agent_finding_verdicts" in x for x in C.check_building(b))
    # the file the loop reads
    doc = {"project": "p", "round": 1, "model": "m", "verdicts": [{k: v for k, v in _verdict_row().items() if k not in ("status", "source", "decided_by")}]}
    assert C.check_finding_verdicts_doc(doc) == []
    doc["verdicts"][0]["fingerprint"] = {"check": "inventory"}
    assert any("fingerprint" in x for x in C.check_finding_verdicts_doc(doc))
    assert C.check_finding_verdicts_doc({"project": "p", "model": "m", "verdicts": "x"}) and C.check_finding_verdicts_doc([])
    # the statuses of the loop are the contract's; the status the agent sets is the one the contract names
    assert LP.STATUSES == C.FINDING_STATUSES and set(C.FINDING_STATUSES_AGENT) <= set(LP.STATUSES)
    recs = [{"id": "f1", "status": "open"}, {"id": "f2", "status": "open", "check": "inventory", "level": "L0"}]
    row = _verdict_row(finding="f2")
    assert LP.mark_refuted_by_agent(recs, [row]) == 1 and C.check_loop_findings(recs) == []
    assert any("none of" in x for x in C.check_loop_findings([{"id": "f3", "status": "refuted"}]))
    assert any("evidence" in x for x in C.check_loop_findings([{"id": "f4", "status": "refuted_by_agent", "agent_verdict": "fv"}]))
    # the kinds of the vetoes and the roles are the ones the appliers use
    assert C.STAIR_VETO_KINDS == AGR.STAIR_VETO_KINDS and C.LINE_ROLES_NON_WALL == AB.NON_WALL


def test_review_s5_the_removed_walls_and_the_skipped_completions_have_contracts():
    b = _house6()
    stub = _dec6("line_role", {"target": "w_L0_006", "level": "L0", "role": "notation", "was": "wall", "entities": "LINE:B1+LINE:B2"}, did="stub")
    assert AGR.apply_building(b, {"project": "p", "decisions": [stub]}, decisions=RECS6)[0]["outcome"] == "applied"
    assert C.check_agent_removed_walls(b) == [] and not any("agent_removed_walls" in x for x in C.check_building(b))
    b["agent_removed_walls"].append({"wall": {"id": "w"}, "role": "wall", "decision": "", "reason": "r"})
    got = C.check_agent_removed_walls(b)
    assert any("wall is not the removed record" in x for x in got) and any("role" in x for x in got) and any("decision" in x for x in got), got
    skips = {"agent_completion_skips": [{"kind": "stair_continues", "stair": "f_L0_001", "end": "arrival", "veto": "c1", "reason": "vetoed"},
                                         {"kind": "door_landing", "door": "o_L0_001", "veto": "c2", "reason": "vetoed"}]}
    assert C.check_agent_completion_skips(skips) == [] and C.check_building(skips) == []
    skips["agent_completion_skips"] += [{"kind": "slab", "veto": "c3", "reason": "x"}, "text"]
    got = C.check_agent_completion_skips(skips)
    assert any("kind" in x for x in got) and any("neither a stair nor a door" in x for x in got) and any("not a record" in x for x in got), got
    assert C.check_agent_completion_skips({"agent_completion_skips": "x"}) and C.check_agent_removed_walls({"agent_removed_walls": 3})


# ---------------------------------------------------------------------------------------------------- review pass 2, B2: no rule, no refutation
def _verdict_doc(cx, evidence, finding="f_001"):
    """What ``verify`` writes for one finding_verdict proposal (the verdict of ``v_finding_verdict`` in the shape of ``verdicts.json``)."""
    verdict, msg, checks, effect, changes = _fv(cx, evidence, finding=finding)
    return {"project": "p", "round": 1, "model": "m", "verdicts": [
        {"id": "fv1", "kind": "finding_verdict", "points_at": list(evidence), "answer": {"finding": finding, "verdict": "false", "because": "x"},
         "verdict": verdict, "label": "from_documents" if verdict == VF.FROM_DOCUMENTS else "inferred", "message": msg, "effect": effect,
         "changes_draft": changes, "confidence": 0.7}]}


def test_review_p2_b2_a_finding_kind_without_a_rule_leaves_no_count_and_no_loop_status_end_to_end():
    from wenart import reading_check as RCK
    from wenart.reading_agent import apply as AP
    from wenart.reading_check import loop as LP

    # a kind that has no fit rule, and the one that has: verify -> apply (accepted.json, finding_verdicts.json) -> ingest -> reading check -> loop
    for kind, evidence, refutes in (("habitable_no_window", ["r_L0_001"], False), ("room_missing", ["r_L0_001"], True)):
        cx = _finding_cx(kind=kind)
        vd = _verdict_doc(cx, evidence)
        assert vd["verdicts"][0]["effect"].get("fit_rule") == (kind if refutes else None)
        doc = AP.accepted_doc(vd)
        assert doc["counts"]["accepted"] == 1                                          # accepted.json keeps it either way
        rows = AP.finding_verdict_rows(doc)
        assert bool(rows) is refutes
        building = {"levels": [{"id": "L0"}]}
        got = AGR.apply_building(building, doc)
        assert got[0]["outcome"] == ("applied" if refutes else "recorded"), got
        assert ("agent_finding_verdicts" in building) is refutes
        findings = [{"check": "inventory", "name": "x", "severity": "major", "level_id": "L0", "message": "m"}]
        verdicts = RCK.agent_verdicts(findings, dict(building, agent_finding_verdicts=[dict(r, fingerprint={"source": "self_check", "check": "inventory",
                                                                                                           "level": "L0", "message": "m"}, status="refuted_by_agent")
                                                                                       for r in building.get("agent_finding_verdicts", [])]))
        assert bool(verdicts["matched"]) is refutes and (findings[0].get("status") == "refuted_by_agent") is refutes
        recs = [{"id": "f_001", "status": "open", "check": "inventory"}]
        assert LP.mark_refuted_by_agent(recs, rows) == (1 if refutes else 0)
        assert (recs[0]["status"] == "refuted_by_agent") is refutes
    # the building row carries the rule; a row without it is a contract problem
    assert C.check_finding_verdict_row(_verdict_row(fit_rule=None), "r") and not C.check_finding_verdict_row(_verdict_row(), "r")
    # a finding that was not open any more is no refutation either
    cx = _finding_cx(status="refuted_by_code")
    vd = _verdict_doc(cx, ["r_L0_001"])
    assert AP.finding_verdict_rows(AP.accepted_doc(vd)) == []


def test_review_p2_s3_a_room_must_hold_the_finding_place_or_lie_within_the_reach_of_it_not_have_its_centre_there():
    cx = _finding_cx(description="the drawing labels 'SALON' here; the reading has no room there")
    # a large room that holds the place has its centre 9.9 m away: it fits (it was refused on the distance of its centre)
    verdict, msg, *_ = _fv(cx, ["r_L0_005"])
    assert verdict != VF.REJECTED, msg
    # a room of that label 5.7 m from the place (its centre is nearer than that to nothing) does not
    verdict, msg, *_ = _fv(cx, ["r_L0_006"])
    assert verdict == VF.REJECTED and "from the finding" in msg, msg
    # the reach is the named threshold
    assert _fv(_finding_cx(description="the drawing labels 'SALON' here; no room"), ["r_L0_006"])[0] == VF.REJECTED
    far = _finding_cx(description="the drawing labels 'SALON' here; no room")
    far.p = dict(far.p, finding_evidence_reach_m=8.0)
    assert VF.fit_room_label(far, far.draft["loop_findings"]["rows"][0], far.thing("r_L0_006")) is None


def test_review_p2_s2_the_rc9_finding_carries_the_section_value_as_a_field_and_the_packet_row_keeps_it():
    from wenart.reading_agent import draft as DR
    from wenart.reading_check import crossdoc as CD

    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0, "elevation_source": "plan"}],
         "walls": [], "rooms": [], "openings": [], "furniture": []}
    sheets = {"heights": {"section_regions": ["r1"], "levels": [{"level_id": "L0", "floor_z": {"value": 0.0, "method": "vector"}},
                                                               {"level_id": "L1", "floor_z": {"value": 4.5, "method": "vector"}}]}}
    found = [f for f in CD.rc9(b, sheets) if f["level_id"] == "L1" and "puts the floor at" in f["message"]]
    assert found and found[0]["section_floor_m"] == 4.5
    rows = DR.check_rows({"findings": found})
    assert rows[0]["section_floor_m"] == 4.5


def test_review_p2_s5_the_veto_kinds_are_defined_once_and_the_texts_say_the_turn_is_recorded_only():
    import inspect

    assert AGR.STAIR_VETO_KINDS is C.STAIR_VETO_KINDS and VF.STAIR_VETO_KINDS is C.STAIR_VETO_KINDS
    assert "RECORDED only" in AGR.__doc__ and "turned, only from two anchors" not in AGR.__doc__
    assert "ONLY" in VF.pair_rotations.__doc__ and "may be applied" not in VF.pair_rotations.__doc__
    # no bare tolerance in the fit rules (the 0.05 of the first version is gone)
    for fn in (VF.fit_room_label, VF.fit_landing_door, VF.fit_elevation_mark, VF._room_holding):
        assert "0.05" not in inspect.getsource(fn), fn.__name__
