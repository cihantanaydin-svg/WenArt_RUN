"""Round R6, review pass 1 (11 Dec 2026): the contracts of what round R6 writes and reads, and the reviewer's finding 11 and 14 notes.

Findings 3 and 4: the ``fresh`` record that ``publish`` reads, the effect of an anchor kept without a new measure, the page record's ``mirrored``.
No pod, no model, no network."""
from __future__ import annotations

import copy

from wenart.schema import contracts as C


def _row(**fresh):
    row = {"project": "p", "holds": True, "why": [], "decisions": {}, "self_check": {}, "loop": {}, "truth": {},
           "published": {"evaluated": True, "published": None}}
    row["fresh"] = {"evaluated": True, "critical_fresh": 0, "critical_applied": 0, "new_critical": [], "worse": []}
    row["fresh"].update(fresh)
    return {"projects": [row], "falls": [], "holds": ["p"]}


def test_the_gate_row_carries_the_fresh_record_publish_reads():
    assert C.check_gate(_row()) == []
    doc = _row()
    del doc["projects"][0]["fresh"]
    assert any("fresh" in x for x in C.check_gate(doc)), "a gate that holds without the pod-path comparison is no gate"
    assert any("critical_fresh" in x for x in C.check_gate(_row(critical_fresh="0")))
    assert any("new_critical" in x for x in C.check_gate(_row(new_critical=None)))
    assert any("evaluated" in x for x in C.check_gate(_row(evaluated="yes")))
    assert any("no reason" in x for x in C.check_gate(_row(evaluated=False)))
    assert C.check_gate(_row(evaluated=False, note="could not be made")) == []


def _kept():
    return {"op": "stacking_anchor", "levels": ["L3", "L4"], "measured": True, "shift_m": [-2.95, 2.42], "centres_m": {"a": [1.0, 2.0], "b": [3.0, 4.0]},
            "frame": "unpinned", "unpinned_unavailable": "the baseline ran at another commit", "measured_round": 4, "measured_commit": "abc1234",
            "measured_on_this_packet": False}


def test_an_anchor_kept_without_a_new_measure_says_where_and_when_it_was_measured():
    assert C.check_anchor_effect(_kept(), "d") == []
    e = _kept()
    del e["measured_round"]
    assert any("measured_round" in x for x in C.check_anchor_effect(e, "d"))
    e = _kept()
    e["measured_on_this_packet"] = True
    assert any("measured_on_this_packet" in x for x in C.check_anchor_effect(e, "d"))
    e = _kept()
    e["frame"] = "pinned"
    assert any("frame unpinned" in x for x in C.check_anchor_effect(e, "d"))
    e = _kept()
    e["shift_m"] = None
    assert any("shift_m" in x for x in C.check_anchor_effect(e, "d"))


def _building(mirrored, tf=(0.01, 0, 5.0, 0, 0.01, 7.0)):
    return {"documents": [{"file": "a.dxf", "pages": [{"id": "pg1", "region_id": "r3", "mirrored": mirrored, "transform_to_building": list(tf)}]}]}


def test_the_page_record_contract_knows_mirrored():
    assert C.check_page_records(_building("x")) == [] and C.check_page_records(_building(None)) == []
    assert any("not x or y" in x for x in C.check_page_records(_building("z")))
    assert any("reflects again" in x for x in C.check_page_records(_building("y", (0.01, 0, 5.0, 0, -0.01, 7.0)))), "the transform maps the mirrored page"
    assert C.check_building(_building("x")) == [] and any("mirrored" in x for x in C.check_building(_building("q")))


def test_verdicts_name_the_baseline_that_could_not_be_made():
    doc = {"project": "p", "round": 1, "rejected_whole": [], "verdicts": [],
           "baseline_unavailable": {"why": "ran at another commit", "packet_commit": "a", "code_commit": "b", "anchors_kept_not_measured_again": []}}
    assert C.check_verdicts(doc) == []
    bad = copy.deepcopy(doc)
    del bad["baseline_unavailable"]["code_commit"]
    assert any("baseline_unavailable" in x for x in C.check_verdicts(bad))
