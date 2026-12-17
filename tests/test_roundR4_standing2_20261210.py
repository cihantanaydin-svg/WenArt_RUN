"""Round R4, review pass 2 (10 Dec 2026), the standing decisions: C8-1, C8-2 and the smaller items.

C8-1: a published decision is carried by the ids it names; ids the reading numbers itself change when the reading changes. The thing it
pointed at must be found again by its place and extent (``wenart.reading_agent.pointed``), else the decision is dropped with the reason.
No pod, no model, no network.
"""
from __future__ import annotations

import copy
import json

import pytest

from tests.test_roundR1_apply_20261209 import PROJECT, PROJECTS, _prop, packet, reading  # noqa: F401  (fixtures)
from tests.test_roundR4_standing_20261210 import _publish_round1, _verify
from wenart.reading_agent import apply as AP
from wenart.reading_agent import pointed as PT
from wenart.reading_agent import standing as ST
from wenart.reading_agent.source import Source
from wenart.schema import contracts as C

pytestmark = pytest.mark.skipif(not (PROJECTS / PROJECT).exists(), reason=f"projects/{PROJECT} not present")


def _edit(results, fn):
    f = results / PROJECT / "accepted.json"
    doc = json.loads(f.read_text(encoding="utf-8"))
    fn(doc)
    f.write_text(json.dumps(doc), encoding="utf-8")
    return doc


def _door_decision(doc):
    return next(d for d in doc["decisions"] if d["kind"] == "opening_type")


# ---------------------------------------------------------------------------------------------------- C8-1
def test_c81_a_published_decision_records_what_each_thing_it_pointed_at_was(packet, tmp_path):
    results = _publish_round1(packet, tmp_path)
    doc = json.loads((results / PROJECT / "accepted.json").read_text(encoding="utf-8"))
    d = _door_decision(doc)
    sig = d["effect"]["pointed"]["d_L0_004"]
    assert sig["kind"] == "opening" and sig["level"] == "L0" and sig["at"] and sig["at_m"] and sig["file"], sig
    assert doc["decisions"][0]["effect"]["pointed"]["r2"]["kind"] == "region"
    assert C.check_accepted(doc) == []
    doc["decisions"][0]["effect"]["pointed"] = {"r2": "not a record"}
    assert any("effect.pointed" in x for x in C.check_accepted(doc))


def test_c81_the_wrong_door_is_not_retyped_when_its_id_is_another_door_now(packet, tmp_path):
    """The reviewer's case: a published ``opening_type`` "``o`` is a window"; at the new code the same id is a door elsewhere. The id alone
    would retype it; the place of the thing it pointed at is nowhere near, so the decision is dropped with the reason."""
    results = _publish_round1(packet, tmp_path)

    def move(doc):
        e = _door_decision(doc)["effect"]["pointed"]["d_L0_004"]
        e["at"] = [e["at"][0] + 400.0, e["at"][1] + 400.0]            # the thing it pointed at stood somewhere else (drawing units)
        e["at_m"] = [e["at_m"][0] + 40.0, e["at_m"][1] + 40.0]
    _edit(results, move)
    _, res = _verify(packet, [], tmp_path, results)
    drop = [x for x in res["standing"]["skipped"] if x["how"] == "dropped"]
    assert len(drop) == 1 and drop[0]["from"] == "c2" and "not found again" in drop[0]["why"] and "no opening lies at its place" in drop[0]["why"], drop
    assert not any(v["id"] == "i1_c2" for v in res["verdicts"])
    assert res["standing"]["inherited"] == 1            # the region class stands


def test_c81_a_thing_whose_id_changed_is_found_again_by_its_place(packet, tmp_path):
    """The published decision names ``d_L0_004`` but the thing it pointed at is the one that stands at another opening's place now: it moves to
    that opening, said in ``inherited.moved``."""
    results = _publish_round1(packet, tmp_path)
    src = Source.from_packet(packet, PROJECTS)
    other = next(i for i in sorted(src.openings) if i != "d_L0_004" and PT.signature(src, i)["level"] == "L0" and PT.signature(src, i)["kind"] == "opening")
    want = PT.signature(src, other)

    def move(doc):
        _door_decision(doc)["effect"]["pointed"]["d_L0_004"] = want
    _edit(results, move)
    vdir, res = _verify(packet, [], tmp_path, results)
    v = next(x for x in res["verdicts"] if x["id"] == "i1_c2")
    assert v["points_at"] == [other] and v["inherited"]["moved"] == {"d_L0_004": other}, v
    AP.apply(PROJECT, packet, vdir / "verdicts.json", vdir / "apply", PROJECTS, do_rerun=False)
    doc = json.loads((vdir / "apply" / "accepted.json").read_text(encoding="utf-8"))
    d = next(x for x in doc["decisions"] if x["id"] == "i1_c2")
    assert d["points_at"] == [other] and d["inherited"]["moved"] == {"d_L0_004": other} and C.check_accepted(doc) == []


def test_c81_a_thing_that_stands_where_it_stood_keeps_its_id_and_two_things_at_its_place_drop_the_decision(packet, tmp_path):
    results = _publish_round1(packet, tmp_path)
    _, res = _verify(packet, [], tmp_path, results)
    v = next(x for x in res["verdicts"] if x["id"] == "i1_c2")
    assert v["points_at"] == ["d_L0_004"] and "moved" not in v["inherited"]
    src = Source.from_packet(packet, PROJECTS)
    p = dict(__import__("wenart.reading_agent", fromlist=["params"]).params())
    # no thing of the kind at the place: lost; the same id standing elsewhere with no other candidate: lost
    old = dict(PT.signature(src, "d_L0_004"), at=[1.0e6, 1.0e6], at_m=[1.0e4, 1.0e4])
    new, how, why = PT.find(src, "d_L0_004", old, p, strict=True)
    assert new is None and "no opening lies at its place" in why, (new, why)
    # a record with no place cannot say that a numbered thing is the same one (an opening retyped by id alone), a stair route can be measured
    new, how, why = PT.find(src, "d_L0_004", None, p, strict=True)
    assert new is None and "holds no place" in why
    assert PT.find(src, "d_L0_004", None, p, strict=False)[:2] == ("d_L0_004", "weak")


def test_c81_a_published_file_from_before_the_record_is_read_from_its_effect(packet, tmp_path):
    results = _publish_round1(packet, tmp_path)

    def legacy(doc):
        for d in doc["decisions"]:
            d["effect"].pop("pointed", None)
    _edit(results, legacy)
    _, res = _verify(packet, [], tmp_path, results)
    how = {x["from"]: x for x in res["standing"]["skipped"]}
    assert how["c2"]["how"] == "dropped" and "holds no place" in how["c2"]["why"], how        # an opening retyped by id with no recorded place
    assert any(v["id"] == "i1_c1" and v["verdict"] != "rejected" for v in res["verdicts"])   # a region class: its effect holds the pin, which agrees
    assert PT.legacy({"op": "stacking_anchor", "anchor_a": {"thing": "f_L0_006", "kind": "stair", "level": "L0", "pin": {"file": "a.dwg"}, "at": [1.0, 2.0]},
                      "anchor_b": {"thing": "f_L1_004", "kind": "stair", "level": "L1", "pin": {"file": "a.dwg"}, "at": [1.0, 2.0]}})["f_L1_004"]["at"] == [1.0, 2.0]
    assert PT.legacy({"op": "stair_route", "stair": "f_L0_006", "level": "L0", "place": [11.6, 7.8]})["f_L0_006"]["at_m"] == [11.6, 7.8]


# ---------------------------------------------------------------------------------------------------- C8-2
def test_c82_a_refuted_finding_is_judged_again_by_its_fit_rule_the_stored_status_is_no_evidence():
    """The loop's stored finding is ``refuted_by_agent`` (a loop run after publish). A verdict on it, the reader's or a standing one, runs its fit
    rule against this packet: evidence that no longer fits is rejected (a refutation accepted under a narrowed rule is not carried for ever); evidence
    that fits keeps it refuted (it changes the draft, so ``accepted.json`` and ``finding_verdicts.json`` carry it)."""
    from tests.test_roundR2_findings_20261209 import _finding_cx, _fv
    from wenart.reading_agent import verify as VF

    cx = _finding_cx(status="refuted_by_agent")
    verdict, msg, checks, effect, changes = _fv(cx, ["w_L0_001"])              # a wall is no room of the label: the rule says no
    assert verdict == VF.REJECTED and "already" not in msg and effect["was_refuted_by_agent"] is True, msg
    verdict, msg, checks, effect, changes = _fv(cx, ["r_L0_001"])
    assert verdict != VF.REJECTED and changes is True and effect["fit_rule"] == "room_missing", msg
    assert any(c["name"] == "stored_refutation_is_no_evidence" for c in checks)
    # a finding closed by code (not by an agent's verdict) stays "nothing to change"
    verdict, msg, _, _, changes = _fv(_finding_cx(status="refuted_by_code"), ["r_L0_001"])
    assert verdict == VF.INFERRED and changes is False and "refuted_by_code already" in msg


def test_c82_an_inherited_finding_verdict_changes_the_draft_by_its_own_rule_not_by_the_old_flag():
    meta = {"standing": "st001", "from": "p9", "round": 2, "kind": "finding_verdict", "decision": {"changes_draft": True, "model": "m", "effect": {}}}
    v = {"verdict": "accepted_inferred", "message": "m", "effect": {}, "changes_draft": False}
    assert ST.mark(dict(v), meta)["changes_draft"] is False                  # the rule did not change it (the finding was not open): not forced
    meta2 = dict(meta, kind="stacking_anchor")
    assert ST.mark(dict(v), meta2)["changes_draft"] is True                  # an anchor measures 0 m on the pinned reading and still pins
    v2 = dict(v, changes_draft=True)
    assert ST.mark(dict(v2), meta)["changes_draft"] is True


# ---------------------------------------------------------------------------------------------------- smaller 1 and 2: the gate compares by identity
def _findings_doc(folder, rows, verdict="ready"):
    (folder / "reading_check").mkdir(parents=True, exist_ok=True)
    fs = [{"check": c, "severity": sev, "level_id": lv, "message": f"{c} {lv}", "element_ids": ids, "advisory": False} for c, sev, lv, ids in rows]
    crit = sum(1 for r in rows if r[1] == "critical")
    (folder / "reading_check" / "reading_check.json").write_text(json.dumps(
        {"verdict": "ready" if not crit else "fix before a pod run", "counts": {"critical": crit}, "findings": fs}), encoding="utf-8")
    (folder / "sheets.json").write_text(json.dumps({"code_commit": "abc"}), encoding="utf-8")


def test_smaller1_the_gate_compares_the_published_state_by_identity_critical_and_major(tmp_path, monkeypatch):
    from tests.test_roundR4_standing_20261210 import _published
    from wenart.reading_agent import gate as GT

    results, folder, rerun = _published(tmp_path, monkeypatch, 0, 0)
    run = tmp_path / "published_run"
    # one critical gone, another one new: the count is the same (1 and 1), the round falls
    _findings_doc(run, [("RC2", "critical", "L1", [])])
    _findings_doc(rerun, [("RC2", "critical", "L2", [])])
    got = GT.published_compare(folder, "p", rerun, results_dir=results)
    assert got["self_check"]["critical_published"] == got["self_check"]["critical_applied"] == 1
    assert got["worse"] and "1 critical" in got["worse"][0] and "RC2 L2" in got["worse"][0], got["worse"]
    # a new MAJOR finding (RC4 opened again by a veto or a dropped decision) falls it, though the critical count did not change
    _findings_doc(run, [("RC2", "critical", "L1", [])])
    _findings_doc(rerun, [("RC2", "critical", "L1", []), ("RC4", "major", "L1", ["w_1"])])
    got = GT.published_compare(folder, "p", rerun, results_dir=results)
    assert got["worse"] and "1 major" in got["worse"][0] and got["self_check"]["new_severe"][0]["check"] == "RC4", got["worse"]
    # the same findings, or fewer, or a minor one new, do not
    _findings_doc(rerun, [("RC2", "critical", "L1", []), ("RC4", "minor", "L1", ["w_2"])])
    assert GT.published_compare(folder, "p", rerun, results_dir=results)["worse"] == []
    _findings_doc(rerun, [])
    assert GT.published_compare(folder, "p", rerun, results_dir=results)["worse"] == []
    assert "BY IDENTITY" in __import__("wenart.reading_agent.verify", fromlist=["x"]).v_standing_veto.__doc__


# ---------------------------------------------------------------------------------------------------- smaller 3: inherited anchors on the unpinned reading
def _anchor_rec(rid="i2_p1"):
    return {"id": rid, "kind": "stacking_anchor", "points_at": ["r_L0_001", "r_L1_001"], "answer": {"levels": ["L0", "L1"]}, "reason": "standing",
            "confidence": 0.5}


def test_smaller3_an_inherited_anchor_is_measured_on_the_reading_without_the_pins_and_dropped_when_its_overlap_no_longer_rises():
    """The packet's reading has the published pins applied: the two storeys coincide, the anchor reads "0 m apart, they stack" and the overlap test
    is vacuous. Measured on the unpinned reading of this commit the same anchor must still lift the overlap of the drawn walls."""
    from tests.test_roundR2_reading_agent_20261209 import _house, _room_anchor_cx
    from wenart.reading_agent import verify as VF

    pinned = _room_anchor_cx(_house(), _house(), (0.0, 0.0))                              # the pins are in: the storeys stack
    good = _room_anchor_cx(_house(), _house(lambda q: (q[0] + 3.0, q[1])), (3.0, 0.0))    # without them L1 is 3 m off and the shift lifts the overlap
    bad = _room_anchor_cx(_house(), _house(lambda q: (q[0] + 100.0, q[1])), (3.0, 0.0))   # without them nothing says L1 belongs at that place
    rec = _anchor_rec()
    on_pinned = VF.verify_all(pinned, [rec])[0]
    assert on_pinned["verdict"] == VF.FROM_DOCUMENTS and on_pinned["effect"]["distance_m"] == 0.0           # vacuous: this is what the old code measured
    ok = VF.verify_all(pinned, [rec], good, {rec["id"]})[0]
    assert ok["verdict"] == VF.INFERRED and ok["effect"]["frame"] == "unpinned" and ok["effect"]["wall_overlap"]["after"] > ok["effect"]["wall_overlap"]["before"] + 0.2
    assert ok["effect"]["pointed"]["r_L0_001"]["kind"] == "room"
    gone = VF.verify_all(pinned, [rec], bad, {rec["id"]})[0]
    assert gone["verdict"] == VF.REJECTED and "none of the other placements agrees" in gone["message"], gone["message"]
    # a proposal of the reader (not inherited) is still measured on the packet's reading
    mine = VF.verify_all(pinned, [rec], bad, set())[0]
    assert mine["verdict"] == VF.FROM_DOCUMENTS and "frame" not in mine["effect"]
    # the inherited anchor adds nothing to the pins of the file (the packet's reading holds it already)
    VF.verify_all(pinned, [rec], good, {rec["id"]})
    assert pinned.pins in ({}, None) or all(v == (0.0, 0.0) for v in pinned.pins.values()), pinned.pins


def test_smaller3_without_the_unpinned_reading_the_verdict_says_so(packet, tmp_path, monkeypatch):
    from wenart.reading_agent import gate as GT
    from wenart.reading_agent import verify as VF

    def boom(*a, **k):
        raise ValueError("no baseline of this code")
    monkeypatch.setattr(GT, "unpinned_reading", boom)
    cx = VF.Ctx(Source.from_packet(packet, PROJECTS), {}, [], VF.params())
    got, why = VF.unpinned_ctx(packet, PROJECT, PROJECTS, cx, [])
    assert got is None and "could not be made" in why and "no baseline of this code" in why


# ---------------------------------------------------------------------------------------------------- smaller 4: a storey height measured by marks that ARE the elevation
def test_smaller4_a_storey_height_whose_floors_stand_on_their_own_marks_is_recorded_only():
    from tests import test_roundR2_findings_20261209 as T2
    from wenart.reading_agent import verify as VF

    msg = "L0: a storey of 7.00 m (to L1) is outside 2.2-6.0 m: no storey has it"
    cx = T2._finding_cx(check="RC9", source="self_check", kind=None, level="L0", place=None, message=msg, description=msg, claim="storey_height", to_level="L1")
    cx.src.marks["lm_0"] = {"id": "lm_0", "level_id": "L0", "value": 0.0, "z": 0.0, "kind": "floor", "point": [5.0, 5.0], "raw": "+0.00"}
    assert T2._fv(cx, ["lm_1"])[0] != VF.REJECTED and T2._fv(cx, ["lm_1"])[4] is True        # elevations from a section: both floors measured, refuted
    for lid in ("L0", "L1"):
        cx2 = T2._finding_cx(check="RC9", source="self_check", kind=None, level="L0", place=None, message=msg, description=msg, claim="storey_height", to_level="L1")
        cx2.src.marks["lm_0"] = {"id": "lm_0", "level_id": "L0", "value": 0.0, "z": 0.0, "kind": "floor", "point": [5.0, 5.0], "raw": "+0.00"}
        cx2.src.levels[lid]["elevation_source"] = "level_mark"               # the floor's elevation IS its mark: the mark agrees by construction
        v, m, checks, e, ch = T2._fv(cx2, ["lm_1"])
        assert v == VF.INFERRED and ch is False and e["fit_rule"] is None and "refute the finding about itself" in m, m
        assert not next(c for c in checks if c["name"] == "a_fit_rule_exists")["ok"]


def test_c81_the_building_frame_is_never_compared_and_a_file_lends_the_place_of_an_id_to_its_other_decisions(packet, tmp_path):
    """real19: the stair route of round 2 records its stair's place in the building's metres of the UNPINNED reading; the packet's reading has the
    published pins applied (the stair stands 2.8 m elsewhere in that frame), so that place is never compared. The same file's anchor records the
    stair's place in the drawing's own frame: the route borrows it (``known_places``)."""
    from wenart.reading_agent import params

    src = Source.from_packet(packet, PROJECTS)
    sig = PT.signature(src, "f_L0_001")
    assert sig and sig["kind"] == "stair" and sig["at"], sig
    route = {"points_at": ["f_L0_001"], "effect": {"op": "stair_route", "stair": "f_L0_001", "level": "L0", "place": [900.0, 900.0]}}      # a frame that is not this one
    anchor = lambda at: {"points_at": ["f_L0_001", "f_L1_001"], "effect": {"op": "stacking_anchor", "levels": ["L0", "L1"],       # noqa: E731
                                                                          "anchor_a": {"thing": "f_L0_001", "kind": "stair", "level": "L0", "pin": {"file": sig["file"]}, "at": at}}}
    p = params()
    new, _, why = PT.map_points(src, route, p)                                                          # no place in the drawing's frame: it is not the same stair
    assert new is None and "holds no place" in why, why                                                 # for certain (review pass 3, P3-1: a route measures nothing of its own)
    assert PT.map_points(src, route, p, PT.known_places([anchor(sig["at"])]))[0] == ["f_L0_001"]        # the anchor's place agrees
    far = PT.known_places([anchor([sig["at"][0] + 5000.0, sig["at"][1] + 5000.0])])
    new, moved, why = PT.map_points(src, route, p, far)
    assert new is None and "no stair lies at its place" in why, why                                      # the anchor says the stair stood somewhere else


def test_c81_a_decision_the_reader_answers_again_is_superseded_before_its_things_are_looked_for(packet, tmp_path):
    """A completion of the published file points at an id the reading cannot resolve (a parapet wall the pipeline built); the reader answers the same
    again: it is ``superseded`` (the reader's word replaces it), not ``dropped`` as lost."""
    results = _publish_round1(packet, tmp_path)

    def gone(doc):
        _door_decision(doc)["points_at"] = ["w_not_in_this_reading"]
        _door_decision(doc)["effect"]["pointed"] = {}
    _edit(results, gone)
    _, res = _verify(packet, [_prop("again", "opening_type", ["w_not_in_this_reading"], {"type": "door"})], tmp_path, results)
    how = {x["from"]: x["how"] for x in res["standing"]["skipped"]}
    assert how["c2"] == "superseded", how


# ---------------------------------------------------------------------------------------------------- review pass 3
def test_p31_a_legacy_stair_route_and_door_landing_on_ids_that_name_other_things_now_are_dropped():
    """The reviewer's case (r4rev/case_p3.py): a published file from before ``effect.pointed`` carries a stair route recorded at x 10 m (building
    metres: never compared) and a ``door_landing`` completion; in the new reading ``f_L1_002`` is the stair 8 m away in the drawing and ``d_L0_004``
    a door that was never the one. Neither op measures which thing it is: both are place-required, and a place the same file records for the id
    (an anchor's ``at``) is what keeps them."""
    from types import SimpleNamespace

    from wenart.reading_agent import params
    from wenart.reading_agent.source import ResolveError, Thing

    things = {"f_L1_002": Thing(id="f_L1_002", kind="stair", level="L1", file="a.dxf", mpu=0.01, points=[(1800.0, 300.0)], bpoints=[(18.0, 3.0)]),
              "d_L0_004": Thing(id="d_L0_004", kind="opening", level="L0", file="a.dxf", mpu=0.01, points=[(900.0, 0.0)], bpoints=[(9.0, 0.0)])}

    def resolve(ref):
        if ref not in things:
            raise ResolveError(ref)
        return things[ref]
    src = SimpleNamespace(resolve=resolve, stairs={"f_L1_002": {}}, openings={"d_L0_004": {}}, walls={}, rooms={}, regions={}, marks={},
                          spaces={}, site_items={}, levels=[], line_sets=lambda lv: [], gap_decisions=lambda lv: [])
    p = params()
    route = {"id": "s1", "kind": "stair_route", "points_at": ["f_L1_002"], "answer": {"from": "L1", "to": "L2", "direction": "up"},
             "effect": {"op": "stair_route", "stair": "f_L1_002", "level": "L1", "climbs_toward": "up", "place": [10.0, 3.0]}}
    landing = {"id": "c1", "kind": "completion", "points_at": ["d_L0_004"], "answer": {"completion": "door_landing"},
               "effect": {"op": "completion", "target": "d_L0_004", "level": "L0", "completion": "door_landing"}}
    known = PT.known_places([route, landing])
    for d in (route, landing):
        new, moved, why = PT.map_points(src, d, p, known)
        assert new is None and "holds no place" in why, (d["effect"]["op"], new, why)
    # the same file records the stair's place in the drawing's frame (an anchor): the route stays where the stair stands there, goes where it does not
    anchor = lambda at: {"points_at": ["f_L1_002", "f_L2_001"], "effect": {"op": "stacking_anchor", "levels": ["L1", "L2"],             # noqa: E731
                                                                          "anchor_a": {"thing": "f_L1_002", "kind": "stair", "level": "L1", "pin": {"file": "a.dxf"}, "at": at}}}
    assert PT.map_points(src, route, p, PT.known_places([anchor([1800.0, 300.0])]))[0] == ["f_L1_002"]
    new, _, why = PT.map_points(src, route, p, PT.known_places([anchor([1000.0, 300.0])]))
    assert new is None and "no stair lies at its place" in why, why
    # a completion on a thing that is no numbered kind (a storey, a roof) has no other thing to be confused with: it stays on id and level
    things["L3"] = Thing(id="L3", kind="level", level="L3", file="", mpu=None, points=[], bpoints=[])
    slab = {"points_at": ["L3"], "effect": {"op": "completion", "target": "L3", "level": "L3", "completion": "slab"}}
    assert PT.map_points(src, slab, p, {})[0] == ["L3"]


def test_p3_smaller1_findings_that_no_element_id_tells_apart_are_counted_so_a_new_one_is_not_hidden(tmp_path, monkeypatch):
    from tests.test_roundR4_standing_20261210 import _published
    from wenart.reading_agent import gate as GT

    results, folder, rerun = _published(tmp_path, monkeypatch, 0, 0)
    run = tmp_path / "published_run"
    five = [("RC5", "major", "L1", [])] * 5
    _findings_doc(run, five)
    _findings_doc(rerun, five + [("RC5", "major", "L1", [])])                      # a sixth RC5 major on the level: the old key hid it behind the five
    got = GT.published_compare(folder, "p", rerun, results_dir=results)
    assert got["worse"] and "1 major" in got["worse"][0] and len(got["self_check"]["new_severe"]) == 1, got["worse"]
    _findings_doc(rerun, five)
    assert GT.published_compare(folder, "p", rerun, results_dir=results)["worse"] == []
    _findings_doc(rerun, five[:3])
    assert GT.published_compare(folder, "p", rerun, results_dir=results)["worse"] == []
    # the baseline test counts the same way: new and gone by key and count
    new, gone = GT._diff([{"check": "RC5", "level": "L1", "message": "wall 3 lies on no drawn line", "place": [1.0, 2.0]}],
                         [{"check": "RC5", "level": "L1", "message": "wall 9 lies on no drawn line", "place": [1.0, 2.0]},
                          {"check": "RC5", "level": "L1", "message": "wall 12 lies on no drawn line", "place": [8.0, 2.0]}])
    assert len(new) == 1 and new[0]["place"] == [8.0, 2.0] and gone == []


def test_p32_an_anchor_that_could_not_be_measured_on_the_unpinned_reading_is_recorded_only(packet, tmp_path, monkeypatch):
    from wenart.reading_agent import verify as VF

    path = tmp_path / "p1.json"
    path.write_text(json.dumps({"model": "test reader", "round": 1, "project": PROJECT,
                                "proposals": [_prop("a1", "stacking_anchor", ["f_L0_001", "f_L1_001"], {"levels": ["L0", "L1"]})]}), encoding="utf-8")
    VF.verify(PROJECT, packet, path, tmp_path / "round1", PROJECTS, published=tmp_path / "no_results")
    AP.apply(PROJECT, packet, tmp_path / "round1" / "verdicts.json", tmp_path / "round1" / "apply", PROJECTS, do_rerun=False)
    results = tmp_path / "results"
    (results / PROJECT).mkdir(parents=True)
    (results / PROJECT / "accepted.json").write_text((tmp_path / "round1" / "apply" / "accepted.json").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(VF, "unpinned_ctx", lambda *a, **k: (None, "the reading without the agent's decisions could not be made: ValueError: other commit"))
    _, res = _verify(packet, [], tmp_path, results)
    v = next(x for x in res["verdicts"] if x.get("inherited") and x["kind"] == "stacking_anchor")
    assert v["verdict"] != "rejected" and v["effect"]["measured"] is False and "recorded only" in v["message"], v
    assert not next(c for c in v["checks"] if c["name"] == "measured_on_the_unpinned_reading")["ok"]
    # measured on a reading that could be made: the check holds and the verdict is the measured one
    monkeypatch.setattr(VF, "unpinned_ctx", lambda packet_, project, pd, cx, qs: (VF.Ctx(Source.from_packet(packet, PROJECTS), cx.draft, qs, cx.p), "kept"))
    monkeypatch.setattr(VF, "anchor_ids_agree", lambda *a, **k: {}, raising=False)
    _, res2 = _verify(packet, [], tmp_path, results, n=3)
    v2 = next(x for x in res2["verdicts"] if x.get("inherited") and x["kind"] == "stacking_anchor")
    assert next(c for c in v2["checks"] if c["name"] == "measured_on_the_unpinned_reading")["ok"] and v2["effect"].get("measured") is not False


def test_p34_the_ids_of_an_inherited_anchor_must_be_the_same_things_in_the_unpinned_reading():
    from types import SimpleNamespace

    from wenart.reading_agent import params
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import ResolveError, Thing

    def src_of(at_b):
        things = {"f_L0_006": Thing(id="f_L0_006", kind="stair", level="L0", file="a.dxf", mpu=0.01, points=[(1000.0, 100.0)]),
                  "f_L1_004": Thing(id="f_L1_004", kind="stair", level="L1", file="a.dxf", mpu=0.01, points=[at_b])}

        def resolve(ref):
            if ref not in things:
                raise ResolveError(ref)
            return things[ref]
        return SimpleNamespace(resolve=resolve)
    rec = {"id": "i2_p1", "points_at": ["f_L0_006", "f_L1_004"]}
    cx = SimpleNamespace(src=src_of((2000.0, 100.0)), p=params())
    assert VF.anchor_ids_agree(cx, SimpleNamespace(src=src_of((2000.0, 100.0))), [rec]) == {}              # the same stairs: measured there
    far = VF.anchor_ids_agree(cx, SimpleNamespace(src=src_of((2900.0, 100.0))), [rec])                      # f_L1_004 is another stair 9 m away there
    assert "f_L1_004 is not the same thing" in far["i2_p1"] and "cannot be measured there" in far["i2_p1"], far
    assert "no such thing there" in VF.anchor_ids_agree(cx, SimpleNamespace(src=SimpleNamespace(resolve=lambda r: (_ for _ in ()).throw(ResolveError(r)))), [rec])["i2_p1"]


# ---------------------------------------------------------------------------------------------------- review pass 4
def _rc5_raw(i, inferred=False):
    return {"check": "RC5", "severity": "major", "level_id": "L0", "wall_id": f"w_L0_{i:03d}", "share": 0.1 * i, "advisory": False,
            "message": f"wall w_L0_{i:03d} (3.{i:02d} m) lies on drawn wall lines for {i}% of its length" + (" (an inferred wall)" if inferred else "")}


def test_p41_a_swap_of_two_findings_that_only_their_wall_tells_apart_is_a_new_finding(tmp_path, monkeypatch):
    """The reviewer's case (r4rev/case_p4.py): published RC5 majors on w_L0_001..005, the applied reading fixes 005 and opens a new major on
    w_L0_007. RC5 sets ``wall_id`` (no element ids, no place); ``_fkey`` erased every digit of the message, so the two walls were one key and
    ``_diff`` counted five and five."""
    from tests.test_roundR4_standing_20261210 import _published
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import gate as GT

    pub = DR.check_rows({"findings": [_rc5_raw(k) for k in range(1, 6)]})
    app = DR.check_rows({"findings": [_rc5_raw(k) for k in (1, 2, 3, 4, 7)]})
    assert sorted(r["element_ids"][0] for r in pub) == [f"w_L0_{k:03d}" for k in range(1, 6)], pub                           # the locator lands
    new, gone = GT._diff(pub, app)
    assert [f["element_ids"] for f in new] == [["w_L0_007"]] and [f["element_ids"] for f in gone] == [["w_L0_005"]], (new, gone)
    # the same message-only rows (an older file's rows, no locator): the key still holds the wall's id token, so the swap shows
    bare = lambda i: {"check": "RC5", "severity": "major", "level": "L0", "element_ids": [], "place": None, "message": _rc5_raw(i)["message"]}      # noqa: E731
    new, gone = GT._diff([bare(k) for k in range(1, 6)], [bare(k) for k in (1, 2, 3, 4, 7)])
    assert len(new) == 1 and "w_L0_007" in new[0]["message"] and len(gone) == 1 and "w_L0_005" in gone[0]["message"]
    # a number that follows the reading is still no difference (the area, the length)
    assert GT._diff([bare(1)], [dict(bare(1), message=bare(1)["message"].replace("3.01", "3.02"))]) == ([], [])
    # through the gate: both measures (the baseline of the self-check, the published state) see the swap
    results, folder, rerun = _published(tmp_path, monkeypatch, 0, 0)
    for where, ks in ((tmp_path / "published_run", range(1, 6)), (rerun, (1, 2, 3, 4, 7))):
        (where / "reading_check").mkdir(parents=True, exist_ok=True)
        (where / "reading_check" / "reading_check.json").write_text(json.dumps(
            {"verdict": "ready", "counts": {"critical": 0}, "findings": [_rc5_raw(k) for k in ks]}), encoding="utf-8")
        (where / "sheets.json").write_text(json.dumps({"code_commit": "abc"}), encoding="utf-8")
    got = GT.published_compare(folder, "p", rerun, results_dir=results)
    assert got["worse"] and "1 major" in got["worse"][0] and "w_L0_007" in got["worse"][0], got["worse"]
    sc = GT._self_check({"findings": pub}, rerun)
    assert len(sc["new"]) == 1 and len(sc["gone"]) == 1, sc


def test_p41_every_check_that_knows_its_element_carries_it_through_the_rows(tmp_path):
    """Walk the rows of the checks on stored readings: a finding that names an element in a key of its own (``wall_id``, ``room_id``, ``region``, any
    ``<thing>_id``) has it in its row's ``element_ids``; the rule is generic (a check that adds a key ``<thing>_id`` is carried without a change here)."""
    import gzip
    from pathlib import Path

    from wenart import reading_check as RCK
    from wenart.reading_agent import draft as DR

    ROOT = Path(__file__).resolve().parents[1]
    seen = 0
    for p in ("real19", "real13", "real10"):
        gz = ROOT / "results" / "readings" / f"{p}.json.gz"
        if not gz.is_file():
            continue
        out = tmp_path / p
        out.mkdir()
        (out / "building.json").write_bytes(gzip.open(gz).read())
        sheets = ROOT / "results" / "readings" / f"{p}.sheets.json.gz"
        if sheets.is_file():
            (out / "sheets.json").write_bytes(gzip.open(sheets).read())
        res = RCK.check(out)
        rows = DR.check_rows(res, 10 ** 6)
        assert len(rows) == len(res["findings"])
        by_key = {(f["check"], f["message"][:300]): f for f in res["findings"]}
        for r in rows:
            f = by_key[(r["check"], r["message"])]
            for loc in DR.locators_of(f)[:DR.ELEMENT_IDS_MAX]:                 # the row holds at most ELEMENT_IDS_MAX ids, locators first
                seen += 1
                assert loc in r["element_ids"], (p, r["check"], loc, r["element_ids"])
    # a raw finding of each locator key the checks set (RC3 room, RC5 wall, RC7 and RC8 region) and a check of the future (``<thing>_id``)
    raw = [{"check": "RC3", "level_id": "L0", "room_id": "r_L0_antre", "message": "m"}, {"check": "RC5", "level_id": "L0", "wall_id": "w_L0_005", "message": "m"},
           {"check": "RC7", "level_id": None, "region": "r5", "message": "m"}, {"check": "RC8", "level_id": None, "region": "r2", "plan_walls": ["w_a", "w_b"], "message": "m"},
           {"check": "RC99", "level_id": "L0", "stair_id": "f_L0_001", "element_ids": ["x"], "message": "m"},
           {"check": "RC14", "level_id": "L0", "base_message": "m", "message": "m"}]
    rows = DR.check_rows({"findings": raw})
    got = {r["check"]: r["element_ids"] for r in rows}
    assert got == {"RC3": ["r_L0_antre"], "RC5": ["w_L0_005"], "RC7": ["r5"], "RC8": ["r2", "w_a", "w_b"], "RC99": ["f_L0_001", "x"], "RC14": []}, got
    assert seen > 0, "the stored readings gave no located finding to walk"


def test_p41_a_published_fingerprint_without_the_locator_still_finds_its_finding(packet):
    """A finding verdict of a file made before the rows carried the locator holds its element ids as they were (none): the row that names more still
    is the finding (the message holds the same id)."""
    from types import SimpleNamespace

    from wenart.reading_agent import standing as ST

    cx = SimpleNamespace(p={"ident_place_tol_m": 0.5}, draft={"self_check": {"findings": [
        {"id": "sc001", "check": "RC5", "level": "L0", "message": "wall w_L0_005 lies on drawn wall lines", "element_ids": ["w_L0_005"], "place": None},
        {"id": "sc002", "check": "RC5", "level": "L0", "message": "wall w_L0_007 lies on drawn wall lines", "element_ids": ["w_L0_007"], "place": None}]}})
    fp = {"source": "self_check", "check": "RC5", "level": "L0", "message": "wall w_L0_007 lies on drawn wall lines", "element_ids": [], "place": None}
    assert ST._finding_match(cx, fp) == "sc002"
    assert ST._finding_match(cx, dict(fp, element_ids=["w_L0_005"])) is None            # a fingerprint that names another wall is not the finding


def test_p42_an_op_is_strict_unless_it_is_named_as_measuring_its_own_thing():
    """Review pass 4, smaller: ``PLACE_REQUIRED_OPS`` listed the ops that need a place, so the next op was lenient by default. The list is now of the
    ops that measure their own thing (``SELF_MEASURING_OPS``); an op that is in neither (a new one, or none) is strict."""
    from types import SimpleNamespace

    from wenart.reading_agent import params
    from wenart.reading_agent.source import ResolveError, Thing

    things = {"d_L0_004": Thing(id="d_L0_004", kind="opening", level="L0", file="a.dxf", mpu=0.01, points=[(900.0, 0.0)], bpoints=[(9.0, 0.0)])}

    def resolve(ref):
        if ref not in things:
            raise ResolveError(ref)
        return things[ref]
    src = SimpleNamespace(resolve=resolve)
    p = params()
    assert not hasattr(PT, "PLACE_REQUIRED_OPS")
    for op in ("a_future_op", None, "opening_type", "completion", "stair_route"):
        new, _, why = PT.map_points(src, {"points_at": ["d_L0_004"], "effect": {"op": op, "level": "L0"}}, p, {})
        assert new is None and "holds no place" in why, (op, new, why)
    for op in PT.SELF_MEASURING_OPS:
        assert PT.map_points(src, {"points_at": ["d_L0_004"], "effect": {"op": op, "level": "L0"}}, p, {})[0] == ["d_L0_004"], op
    assert set(PT.SELF_MEASURING_OPS) == {"stacking_anchor", "finding_verdict", "repeat_of", "storey_from_section", "keep", "elevation_feature"}


def test_p41_a_proposal_for_a_packet_made_before_the_locator_landed_still_names_its_finding():
    """The round-3 proposals of real13 name two RC7 findings (``region`` is their locator, now in the row's element ids). The reader's packet was made before:
    its rows hold none; the same message names the same finding."""
    from wenart.reading_agent import ident as ID
    from wenart.reading_agent import params

    p = params()
    old = {"what": None, "place": None, "level": "L0", "elements": [], "message": "label 'X' lies outside the building"}
    new = dict(old, elements=["r5"])
    assert ID.same_finding(old, new, {}, {}, p) and ID.same_finding(new, old, {}, {}, p)
    assert not ID.same_finding(old, dict(new, message="label 'Y' lies outside the building"), {}, {}, p)        # another message is another finding
    assert not ID.same_finding(dict(old, elements=["r4"]), new, {}, {}, p)                                       # two lists that differ are two findings


# ---------------------------------------------------------------------------------------------------- review pass 5
def test_p5_1_an_old_fingerprint_that_fits_two_rows_is_ambiguous_and_never_the_first():
    """The reviewer's case (r4rev/case_p5a.py): two RC6 critical rows of one message told apart only by their region (the locator, now in the element
    ids); the old fingerprint of the verdict on r_B's finding holds no ids and no place, so it is a subset of both: the first row won silently."""
    from types import SimpleNamespace

    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import standing as ST

    msg = "the sheets need review (a pod's sheets stage stops the project): scale not found"
    rows = DR.check_rows({"findings": [{"check": "RC6", "severity": "critical", "level_id": None, "message": msg, "region": "r_A"},
                                       {"check": "RC6", "severity": "critical", "level_id": None, "message": msg, "region": "r_B"}]})
    for i, r in enumerate(rows):
        r["id"] = f"sc{i + 1:03d}"
    cx = SimpleNamespace(p={"ident_place_tol_m": 0.5}, draft={"self_check": {"findings": rows}})
    old = {"source": "self_check", "check": "RC6", "level": None, "message": msg, "element_ids": [], "place": None}
    assert ST._finding_matches(cx, old) == ["sc001", "sc002"] and ST._finding_match(cx, old) is None
    # a fingerprint that names its element ids (this commit's) is exact: the one row, though the other is a superset of nothing
    assert ST._finding_match(cx, dict(old, element_ids=["r_B"])) == "sc002"
    assert ST._finding_match(cx, dict(old, element_ids=["r_C"])) is None
    # one row only: the old fingerprint without ids is still carried to it
    cx1 = SimpleNamespace(p=cx.p, draft={"self_check": {"findings": rows[1:]}})
    assert ST._finding_match(cx1, old) == "sc002"
    # the decision is dropped with the reason "ambiguous", never carried to the first row
    d = {"id": "p1", "kind": "finding_verdict", "points_at": ["sc002"], "answer": {"finding": "sc002", "verdict": "false"}, "effect": {"op": "finding_verdict", "fingerprint": old}}
    standing = {"standing": [{"id": "st001", "from": "p1", "round": 2, "kind": "finding_verdict", "decision": d}]}
    recs, metas, skipped = ST.inheritable(SimpleNamespace(p=cx.p, draft=cx.draft, src=SimpleNamespace()), standing, [], {})
    assert recs == [] and skipped[0]["how"] == "dropped" and "ambiguous" in skipped[0]["why"], skipped


def test_p5_2_the_empty_list_leniency_is_for_a_packet_of_an_earlier_formula_only():
    """The reviewer's case (r4rev/case_p5b.py): two packets of the CURRENT formula, a located finding in the reader's packet, an unlocated one of the same
    wording in this packet: the verdict was mapped onto it. The identity formula is version 4 now (the element ids of a finding mean more); the leniency
    for rows with no element ids is for a packet whose fingerprint is of an earlier formula."""
    from wenart.reading_agent import ident as I
    from wenart.reading_agent import params

    assert I.VERSION == 4
    msg = "a stair reaches no floor above"

    def draft(rows, commit):
        return {"reading_commit": commit, "self_check": {"findings": rows}, "levels": [], "regions": []}
    row = lambda i, ids: {"id": i, "check": "RC17", "level": "L0", "kind": "stair_end", "message": msg, "element_ids": ids, "place": None}      # noqa: E731
    old = I.identity(draft([row("sc001", ["st_L0_001"])], "c1"), [])
    new = I.identity(draft([row("sc004", [])], "c2"), [])
    assert old["fingerprint"].startswith("i4-") and new["fingerprint"].startswith("i4-")
    doc = {"packet": {"fingerprint": old["fingerprint"]}, "proposals": [{"id": "p1", "kind": "finding_verdict", "answer": {"finding": "sc001", "verdict": "false"}}]}
    out, rec, _ = I.bind(doc, new, old, params())
    assert out["proposals"][0]["answer"]["finding"] == "sc001@gone", out         # a located finding is not an unlocated one
    # the same two packets, the reader's of the formula before (version 3, the locator not in the ids): the same message names the same finding
    old3 = dict(old, fingerprint="i3-" + old["fingerprint"][3:], version=3)
    doc3 = {"packet": {"fingerprint": old3["fingerprint"]}, "proposals": doc["proposals"]}
    out, rec, _ = I.bind(json.loads(json.dumps(doc3)), new, old3, params())
    assert out["proposals"][0]["answer"]["finding"] == "sc004", out
    # an older packet's unlocated row is found by the new packet's located one, and not when the messages differ
    assert I.same_finding({"message": msg, "elements": []}, {"message": msg, "elements": ["r5"]}, old3, new, params())
    assert not I.same_finding({"message": msg, "elements": []}, {"message": msg + "!", "elements": ["r5"]}, old3, new, params())


def test_p5_3_a_finding_with_twelve_or_more_ids_keeps_its_locator_in_every_print():
    """``check_rows`` appended the locator after the first twelve ids and both prints cut to twelve again: the locator of a finding with 12+ ids was lost
    from its print, and two such findings told apart only by their wall had one print."""
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import ident as I
    from wenart.reading_agent import verify as VF

    many = [f"e_{k:02d}" for k in range(14)]

    def raw(wall):
        return {"check": "RC5", "severity": "major", "level_id": "L0", "wall_id": wall, "element_ids": list(many), "message": "m"}
    rows = DR.check_rows({"findings": [raw("w_L0_005"), raw("w_L0_007")]})
    assert all(len(r["element_ids"]) <= DR.ELEMENT_IDS_MAX for r in rows)
    got = sorted(r["element_ids"][0] for r in rows)
    assert got == ["w_L0_005", "w_L0_007"], got                                       # first: inside every cut
    for r in rows:
        assert r["element_ids"][0] in VF.finding_print("self_check", r)["element_ids"]
    assert I.finding_print("self_check", rows[0]) != I.finding_print("self_check", rows[1])
    assert I.finding_print("self_check", dict(rows[0])) == I.finding_print("self_check", rows[0])


def test_p5_4_region_class_and_storey_are_strict_a_region_with_no_box_is_dropped():
    """``region_class`` accepts ``want == have`` with no measure and ``storey`` is inferred from no title: they are safe only through their recorded pin, which
    ``find`` compares. They are not in ``SELF_MEASURING_OPS`` (strict costs nothing: they always carry a pin); a region whose pin holds no box has no place and is dropped."""
    from types import SimpleNamespace

    from wenart.reading_agent import params
    from wenart.reading_agent.source import ResolveError, Thing

    assert "region_class" not in PT.SELF_MEASURING_OPS and "storey" not in PT.SELF_MEASURING_OPS
    things = {"r2": Thing(id="r2", kind="region", level=None, file="a.dxf", mpu=0.001, points=[(500.0, 500.0)], bpoints=[(0.5, 0.5)])}

    def resolve(ref):
        if ref not in things:
            raise ResolveError(ref)
        return things[ref]
    src = SimpleNamespace(resolve=resolve, regions={"r2": {}}, stairs={}, openings={}, rooms={}, walls={}, marks={}, spaces={}, site_items={})
    p = params()
    for op, extra in (("region_class", {"class": "floor_plan"}), ("storey", {"level": "L1"})):
        nobox = {"points_at": ["r2"], "effect": {"op": op, "region": "r2", "pin": {"file": "a.dxf"}, **extra}}
        new, _, why = PT.map_points(src, nobox, p, {})
        assert new is None and "holds no place" in why, (op, new, why)
        boxed = {"points_at": ["r2"], "effect": {"op": op, "region": "r2", "pin": {"file": "a.dxf", "box": [400.0, 400.0, 600.0, 600.0]}, **extra}}
        assert PT.map_points(src, boxed, p, {})[0] == ["r2"], op                                    # the pin says where it stood: it stands there
        far = {"points_at": ["r2"], "effect": {"op": op, "region": "r2", "pin": {"file": "a.dxf", "box": [9400.0, 9400.0, 9600.0, 9600.0]}, **extra}}
        assert PT.map_points(src, far, p, {})[0] is None, op                                         # another region now holds the id
