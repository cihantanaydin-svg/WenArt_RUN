"""Round S19 (17 Dec 2026): a decision on a drawn level reaches the levels that copy it (``wenart.ingest.agent_carry``).

real03 draws one plan and counts it thirteen times: the reader's ``opening_type`` door changed the drawn level only and RC12 raised twelve majors
(``doors 33 on L0 / 32 on L3``). The shape is rebuilt here with a synthetic reading: a drawn level with a gap, copies of it, decisions on it.
"""
from __future__ import annotations

import copy

import pytest

from wenart.ingest import agent_carry as AC
from wenart.ingest import agent_reading as AGR
from wenart.reading_check import crossdoc as CD


def _level(lid, order, typical=None, region="r1"):
    lv = {"id": lid, "order": order, "label": lid, "region_id": region, "kind": "floor"}
    if typical:
        lv["typical_of"] = typical
    return lv


def _building(levels=("L0", "L1", "L2"), regions=None):
    """The drawn level L0 and its copies: one wall, one opening (read as 'opening' where the reader says door), per level; ids by the level."""
    b = {"levels": [], "walls": [], "openings": [], "rooms": [], "furniture": []}
    for k, lid in enumerate(levels):
        b["levels"].append(_level(lid, k, None if k == 0 else levels[0], (regions or {}).get(lid, "r1")))
        b["walls"].append({"id": f"w_{lid}_001", "level_id": lid, "start": [0.0, 0.0], "end": [6.0, 0.0], "thickness": 0.2, "height": 2.8})
        b["openings"].append({"id": f"o_{lid}_001", "type": "opening", "level_id": lid, "wall_id": f"w_{lid}_001", "center": [3.0, 0.0],
                              "width": 0.9, "height": 2.1, "sill_height": None, "swing_side": None, "status": "unverified", "evidence": []})
        b["openings"].append({"id": f"d_{lid}_001", "type": "door", "level_id": lid, "wall_id": f"w_{lid}_001", "center": [1.0, 0.0],
                              "width": 0.9, "height": 2.1, "sill_height": 0.0, "swing_side": None, "status": "unverified", "evidence": []})
    return b


def _door(pid="p032", level="L0", gap=None, typ="door", place=(3.0, 0.0), label="from_documents"):
    return {"id": pid, "kind": "question_answer", "points_at": [gap or f"gp_{level}_055"], "answer": {"type": typ}, "reason": "the hinged access door",
            "message": "the drawn evidence agrees", "confidence": 0.6, "label": label, "verdict": "accepted_from_documents",
            "effect": {"op": "opening_type", "target": gap or f"gp_{level}_055", "level": level, "type": typ, "place": list(place), "was": "opening"},
            "changes_draft": True, "decided_by": "agent", "model": "reader", "round": 1}


def _types(b, level):
    return sorted(o["type"] for o in b["openings"] if o["level_id"] == level)


def _run(b, decs):
    return AGR.apply_building(b, {"project": "p", "model": "reader", "round": 1, "decisions": decs})


def test_s19_a_decision_on_the_drawn_level_reaches_both_copies_with_label_id_and_carried_from():
    b = _building()
    outs = _run(b, [_door()])
    assert [_types(b, lv) for lv in ("L0", "L1", "L2")] == [["door", "door"]] * 3
    row = outs[0]
    assert row["outcome"] == "applied" and row["carried"] == 2 and row["reached"] == ["L0", "L1", "L2"]
    assert [d["level"] for d in row["carried_detail"]] == ["L1", "L2"]
    for lv in ("L1", "L2"):
        o = next(x for x in b["openings"] if x["id"] == f"o_{lv}_001")
        assert o["adjusted_by_ai"]["decision"] == "p032" and o["adjusted_by_ai"]["carried_from"] == "L0"
        ev = o["evidence"][-1]
        assert ev["carried_from"] == "L0" and ev["method"] == "derived" and ev["round"] == 1       # from_documents keeps its label
        assert o["height"] == 2.1 and o["sill_height"] == 0.0
    src = next(x for x in b["openings"] if x["id"] == "o_L0_001")
    assert "carried_from" not in src["adjusted_by_ai"] and "carried_from" not in src["evidence"][-1]
    assert b["agent_reading"]["counts"]["carried"] == 2 and b["agent_reading"]["counts"]["applied"] == 1


def test_s19_inferred_label_is_carried_as_inferred():
    b = _building()
    _run(b, [_door(label="inferred")])
    assert next(x for x in b["openings"] if x["id"] == "o_L2_001")["evidence"][-1]["method"] == "inferred"


def test_s19_rc12_finds_no_door_difference_after_the_carry_and_twelve_before_it(monkeypatch):
    def door_findings(b):
        return [f for f in CD.rc12(b) if "doors" in f.get("message", "") and "differs" in f.get("message", "")]

    carried, alone = _building(), _building()
    _run(carried, [_door()])
    monkeypatch.setattr(AC, "enabled", lambda p: False)           # the old behaviour: the drawn level only
    _run(alone, [_door()])
    assert len(door_findings(alone)) == 2 and all("doors 2 on L0 / 1 on" in f["message"] for f in door_findings(alone))
    assert door_findings(carried) == []


def test_s19_a_copy_the_reader_decided_for_keeps_its_own_decision_and_differs_the_other_follows():
    b = _building()
    outs = _run(b, [_door("p032"), _door("p033", level="L1", typ="window", place=(3.01, 0.0))])
    assert _types(b, "L0") == ["door", "door"] and _types(b, "L2") == ["door", "door"], "L2 follows the source"
    assert _types(b, "L1") == ["door", "window"], "L1 carries its own decision, not the source's"
    first = next(o for o in outs if o["id"] == "p032")
    assert first["carried"] == 1 and first["reached"] == ["L0", "L2"]
    assert [(d["level"], d["outcome"], d.get("decision")) for d in first["carried_detail"]] == [("L1", "own_decision", "p033"), ("L2", "applied", None)]
    assert next(o for o in outs if o["id"] == "p033").get("carried") is None, "a decision on a copy's own id carries nowhere"
    own = next(x for x in b["openings"] if x["id"] == "o_L1_001")
    assert own["adjusted_by_ai"]["decision"] == "p033" and "carried_from" not in own["adjusted_by_ai"]
    found = CD.rc12(b)
    assert [f["level_id"] for f in found] == ["L1"], "RC12 judges the copy that differs by the reader's own decision, and only that one"


def test_s19_the_reverse_carries_nowhere():
    b = _building()
    outs = _run(b, [_door(level="L1")])
    assert _types(b, "L1") == ["door", "door"] and _types(b, "L0") == ["door", "opening"] and _types(b, "L2") == ["door", "opening"]
    assert outs[0]["outcome"] == "applied" and outs[0].get("carried") is None and outs[0]["reached"] == ["L1"]


def test_s19_a_confirmed_source_and_a_missing_place_carry_nothing():
    b = _building()
    assert _run(b, [_door(typ="opening")])[0]["outcome"] == "confirmed"
    assert _types(b, "L1") == ["door", "opening"]
    b = _building()
    miss = _run(b, [_door(place=(40.0, 40.0), gap="o_none")])[0]
    assert miss["outcome"] == "not_found" and "carried" not in miss and _types(b, "L1") == ["door", "opening"]


def test_s19_a_copy_read_from_another_region_or_not_a_copy_is_not_reached():
    b = _building(regions={"L2": "r9"})
    outs = _run(b, [_door()])
    assert _types(b, "L1") == ["door", "door"] and _types(b, "L2") == ["door", "opening"]
    assert outs[0]["reached"] == ["L0", "L1"]
    b = _building()
    b["levels"][2].pop("typical_of")
    assert AC.copies_of(b, "L0") == ["L1"]


def test_s19_a_copy_of_a_copy_is_reached_and_the_copy_whose_item_is_missing_says_so():
    b = _building(levels=("L0", "L1", "L2"))
    b["levels"][2]["typical_of"] = "L1"
    b["openings"] = [o for o in b["openings"] if o["id"] != "o_L2_001"]           # the copy lacks the item: an honest outcome, the others still take it
    row = _run(b, [_door()])[0]
    assert [d["outcome"] for d in row["carried_detail"]] == ["applied", "recorded"] and row["carried"] == 1
    assert row["reached"] == ["L0", "L1"] and "not reached: L2" in AC.reached_text(row)


def test_s19_the_switch_is_read_from_the_named_value(monkeypatch):
    from wenart.reading_agent import params as RAP

    assert RAP()["apply_carry_to_copies"] is True and AGR.params()["carry_to_copies"] is True
    b = _building()
    import wenart.reading_agent as RA

    monkeypatch.setitem(RA.BUILTIN, "apply_carry_to_copies", False)
    monkeypatch.setattr(RA, "params", lambda: dict(RA.BUILTIN, apply_carry_to_copies=False))
    assert AGR.params()["carry_to_copies"] is False
    row = _run(b, [_door()])[0]
    assert row["outcome"] == "applied" and "carried" not in row and _types(b, "L1") == ["door", "opening"]


def test_s19_thresholds_are_named_in_the_yaml_and_the_builtin():
    from pathlib import Path

    import yaml

    from wenart.reading_agent import BUILTIN

    data = yaml.safe_load((Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["reading_agent"]["apply_carry_to_copies"] is BUILTIN["apply_carry_to_copies"] is True
    assert AGR.RETYPE["carry_to_copies"] is True


def test_s19_swap_moves_building_ids_and_the_level_only_never_the_drawings_own_text():
    e = {"op": "x", "level": "L0", "target": "L0", "wall": "w_L0_028", "layer": "L0", "entities": "INSERT:7C9C9/22/34", "targets": ["o_L0_001", "o_L10_001"],
         "pointed": {"gp_L0_055": {"level": "L0", "file": "tekkat.dwg", "at_m": [1.0, 2.0]}}, "note": "L0 and w_L0_1"}
    got = AC.swap(e, "L0", "L3")
    assert got["level"] == "L3" and got["target"] == "L3" and got["wall"] == "w_L3_028" and got["targets"] == ["o_L3_001", "o_L10_001"]
    assert got["layer"] == "L0" and got["entities"] == "INSERT:7C9C9/22/34" and got["note"] == "L0 and w_L0_1"
    assert got["pointed"] == {"gp_L3_055": {"level": "L3", "file": "tekkat.dwg", "at_m": [1.0, 2.0]}}
    assert e["level"] == "L0", "the source decision is not touched"


def test_s19_opening_add_and_room_completion_ops_are_carried_through_their_own_function():
    b = _building()
    b["openings"] = [o for o in b["openings"] if o["type"] != "opening"]
    dec = {"id": "p040", "kind": "opening_add", "points_at": ["gp_L0_010"], "answer": {"type": "door"}, "reason": "a drawn door swing", "message": "m",
           "confidence": 0.7, "label": "from_documents", "verdict": "accepted_from_documents", "changes_draft": True, "decided_by": "agent",
           "model": "reader", "round": 1, "effect": {"op": "opening_add", "target": "gp_L0_010", "level": "L0", "type": "door", "place": [4.5, 0.0]}}
    row = _run(b, [dec])[0]
    assert row["outcome"] == "applied" and row["carried"] == 2, row
    for lv in ("L0", "L1", "L2"):
        new = [o for o in b["openings"] if o["level_id"] == lv and o["id"].startswith(f"o_{lv}_a")]
        assert len(new) == 1 and new[0]["wall_id"] == f"w_{lv}_001" and new[0]["adjusted_by_ai"]["decision"] == "p040"
    comp = {"id": "p041", "kind": "completion", "points_at": ["L0"], "answer": {}, "reason": "slab", "message": "m", "confidence": 0.6, "label": "inferred",
            "verdict": "accepted_inferred", "changes_draft": True, "decided_by": "agent", "model": "reader", "round": 1,
            "effect": {"op": "completion", "target": "r_L0_hall", "level": "L0", "completion": "slab"}}
    b["rooms"] = [{"id": f"r_{lv}_hall", "level_id": lv} for lv in ("L0", "L1", "L2")]
    row = _run(b, [comp])[0]
    assert row["outcome"] == "applied" and row["carried"] == 2
    rows = b["agent_completions"]
    assert sorted(r["target"] for r in rows) == ["r_L0_hall", "r_L1_hall", "r_L2_hall"] and len({r["id"] for r in rows}) == 3
    assert {r["carried_from"] for r in rows if r["target"] != "r_L0_hall"} == {"L0"} and all(r["decision"] == "p041" for r in rows if "carried_from" in r)


def test_s19_the_reports_say_which_levels_a_decision_reached():
    b = _building()
    outs = _run(b, [_door("p032"), _door("p033", level="L1", typ="window", place=(3.01, 0.0))])
    md = AGR.summary_md(outs)
    assert "levels reached" in md.splitlines()[0]
    assert any("p032" in ln and "L0 + 1 copy (L2); own decision: L1" in ln for ln in md.splitlines())
    assert any("p033" in ln and ln.rstrip().endswith("L1 |") for ln in md.splitlines())


def test_s19_contract_accepts_what_carry_writes_and_refuses_the_wrong_shapes():
    from wenart.schema import contracts as C

    b = _building()
    outs = _run(b, [_door("p032"), _door("p033", level="L1", typ="window", place=(3.01, 0.0))])
    assert C.check_agent_reading_outcomes(outs) == []
    good = copy.deepcopy(next(o for o in outs if o["id"] == "p032"))
    for mutate, needle in [(lambda r: r.update(carried=5), "carried is 5"),
                           (lambda r: r.pop("carried_detail"), "carried is set without carried_detail"),
                           (lambda r: r.update(reached=["L0", "L1", "L2"]), "is not the levels that took it"),
                           (lambda r: r["carried_detail"][0].pop("decision"), "names the decision that holds the copy"),
                           (lambda r: r["carried_detail"][1].update(level="L0"), "own level or listed twice"),
                           (lambda r: r["carried_detail"][1].update(outcome="done"), "is none of")]:
        bad = copy.deepcopy(good)
        mutate(bad)
        assert any(needle in x for x in C.check_carried_outcome(bad, "row")), needle
    assert C.check_evidence_entry({"file": "f", "method": "derived", "confidence": 0.5, "carried_from": ""}, "e")
    assert C.check_adjusted({"reason": "r", "carried_from": 3}, "a")
    assert C.check_adjusted({"reason": "r", "carried_from": "L0"}, "a") == []


def test_s19_a_malformed_carried_record_is_said_through_the_warning_channel(monkeypatch):
    b = _building()
    said = []
    real = AC.carry

    def broken(*a, **k):
        t = real(*a, **k)
        a[2]["carried"] = 99
        return t
    monkeypatch.setattr(AC, "carry", broken)
    AGR.apply_building(b, {"project": "p", "model": "reader", "round": 1, "decisions": [_door()]}, None, said.append)
    assert any("carried is 99" in m for m in said)
