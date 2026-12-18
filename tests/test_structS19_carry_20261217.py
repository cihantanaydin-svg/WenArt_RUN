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


# ---------------------------------------------------------------------------------------------------- review pass 1 of round S19
def _outdoor_building():
    b = {"levels": [_level("L0", 0), _level("L1", 1, "L0")], "walls": [], "rooms": [], "furniture": [], "openings": [], "site": {"outdoor_spaces": []}}
    for lid in ("L0", "L1"):
        b["site"]["outdoor_spaces"].append({"id": f"os_{lid}_balkon_1", "kind": "balcony", "level_id": lid, "z": 0.0, "area_m2": 1.0, "method": "inferred",
                                            "polygon": [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]],
                                            "outline_candidates": [{"candidate_id": "oc_1", "polygon": [[0, 0], [2, 0], [2, 1], [0, 1], [0, 0]], "area_m2": 2.0,
                                                                    "stated_m2": 2.0, "off": 0.0, "layers": ["A"], "entities": ["LINE:1"],
                                                                    "drawn_rectangle": {"edge_ids": ["LINE:1"], "sides": [1, 1, 1, 1], "sides_drawn": 4, "open_sides": [],
                                                                                        "area_check": "confirmed", "stated_m2": 2.0, "off": 0.0, "area_m2": 2.0,
                                                                                        "facade_m": 1.0, "crop_box_m": [0, 0, 2, 1], "inferred": True,
                                                                                        "reason": "four sides drawn"}}]})
    return b


_OUTDOOR = {"id": "p2", "kind": "outdoor_outline", "points_at": ["os_L0_balkon_1"], "answer": {}, "label": "inferred", "verdict": "accepted_inferred",
            "reason": "the drawn rectangle", "message": "m", "confidence": 0.7, "changes_draft": True, "decided_by": "agent", "model": "reader", "round": 1,
            "effect": {"op": "outdoor_outline", "space": "os_L0_balkon_1", "level": "L0", "candidate": "oc_1"}}


def test_s19_r1_a_copy_that_fails_a_check_is_left_exactly_as_it_was(monkeypatch):
    from wenart.schema import contracts as CT

    real = CT.check_outdoor_space
    monkeypatch.setattr(CT, "check_outdoor_space", lambda sp, b=None, *a, **k: ["the copy's space breaks a check"] if sp.get("level_id") == "L1" else real(sp, b))
    b = _outdoor_building()
    was = copy.deepcopy(b["site"]["outdoor_spaces"][1])
    row = _run(b, [_OUTDOOR])[0]
    assert row["outcome"] == "applied" and b["site"]["outdoor_spaces"][0]["method"] == "strokes"
    assert [(d["level"], d["outcome"]) for d in row["carried_detail"]] == [("L1", "failed")] and row["carried"] == 0 and row["reached"] == ["L0"]
    assert b["site"]["outdoor_spaces"][1] == was, "polygon, method and adjusted_by_ai are back to what the copy held"


def test_s19_r1_an_exception_in_a_copy_undoes_what_it_had_built_and_leaves_the_other_copies(monkeypatch):
    b = _building(levels=("L0", "L1", "L2"))
    real = AGR.retype_opening

    def boom(building, dec, p):
        out = real(building, dec, p)
        if dec["effect"]["level"] == "L1":
            raise RuntimeError("late failure")
        return out
    monkeypatch.setattr(AGR, "retype_opening", boom)
    before = copy.deepcopy([o for o in b["openings"] if o["level_id"] == "L1"])
    row = _run(b, [_door()])[0]
    assert [(d["level"], d["outcome"]) for d in row["carried_detail"]] == [("L1", "failed"), ("L2", "applied")]
    assert "undone" in row["carried_detail"][0]["message"] and row["reached"] == ["L0", "L2"]
    assert [o for o in b["openings"] if o["level_id"] == "L1"] == before and _types(b, "L2") == ["door", "door"]


def test_s19_r1_the_rollback_restores_added_items_and_the_completion_rows():
    b = _building()
    snap = AC.snapshot(b, "L1")
    b["openings"].append({"id": "o_L1_a1", "level_id": "L1"})
    next(o for o in b["openings"] if o["level_id"] == "L1")["type"] = "window"
    b.setdefault("agent_completions", []).append({"id": "x"}) if "agent_completions" in b else None
    AC.restore(b, snap)
    assert [o["id"] for o in b["openings"] if o["level_id"] == "L1"] == ["o_L1_001", "d_L1_001"] and _types(b, "L1") == ["door", "opening"]


def test_s19_r2_an_id_without_a_level_name_is_failed_and_the_copy_is_not_reached():
    b = {"levels": [_level("L0", 0), _level("L1", 1, "L0")], "walls": [], "rooms": [], "furniture": [], "openings": []}
    for k, lid in enumerate(("L0", "L1")):
        b["walls"].append({"id": f"w_{lid}_001", "level_id": lid, "start": [0, 0], "end": [6, 0], "thickness": 0.2, "height": 2.8})
        b["openings"].append({"id": f"o_{k + 1}", "type": "opening", "level_id": lid, "wall_id": f"w_{lid}_001", "center": [3.0, 0.0], "width": 0.9,
                              "height": 2.1, "evidence": []})
    dec = _door()
    dec["effect"]["target"] = "o_1"
    row = _run(b, [dec])[0]
    assert row["outcome"] == "applied" and row["reached"] == ["L0"] and row["carried"] == 0
    assert row["carried_detail"][0]["outcome"] == "failed" and "o_1 is not level-scoped" in row["carried_detail"][0]["message"]
    assert [(o["id"], o["type"]) for o in b["openings"]] == [("o_1", "door"), ("o_2", "opening")]


def test_s19_r2_ids_with_two_prefix_words_move_and_an_edit_on_another_level_is_refused(monkeypatch):
    assert AC.swap({"wall": "w_r_L0_oda_1_cars2_3", "target": "gp_L0_5", "ok": "w_L10_1"}, "L0", "L3") == {"wall": "w_r_L3_oda_1_cars2_3", "target": "gp_L3_5", "ok": "w_L10_1"}
    b = _building()

    def wrong(building, clone, p, decisions=None, shifts=None):
        return {"outcome": "applied", "message": "edited", "changed": {"opening": "o_L0_001"}, "id": clone["id"]}
    monkeypatch.setattr(AC, "apply_clone", wrong)
    row = _run(b, [_door()])[0]
    assert [d["outcome"] for d in row["carried_detail"]] == ["failed", "failed"] and "not on L1" in row["carried_detail"][0]["message"] and row["reached"] == ["L0"]


def test_s19_m1_an_own_decision_needs_the_same_target_or_no_target_and_a_place_within_the_named_tolerance(monkeypatch):
    import wenart.reading_agent as RA

    def own(target, place):
        d = _door("p033", level="L1", typ="window", place=place)
        d["effect"]["target"] = target
        return d
    # two different targets one cm apart are two things: the source's decision still reaches the copy
    b = _building()
    row = _run(b, [_door("p032"), own("gp_L1_999", (3.01, 0.0))])[0]
    assert next(d for d in row["carried_detail"] if d["level"] == "L1")["outcome"] == "applied"
    # no target on the copy's decision: the place decides, within apply_place_tol_m
    b = _building()
    row = _run(b, [_door("p032"), own(None, (3.2, 0.0))])[0]
    assert next(d for d in row["carried_detail"] if d["level"] == "L1")["outcome"] == "own_decision"
    b = _building()
    monkeypatch.setattr(RA, "params", lambda: dict(RA.BUILTIN, apply_place_tol_m=0.1))
    row = _run(b, [_door("p032"), own(None, (3.2, 0.0))])[0]
    assert next(d for d in row["carried_detail"] if d["level"] == "L1")["outcome"] == "applied"


def test_s19_m2_the_clone_and_the_source_go_through_one_dispatch(monkeypatch):
    seen = []
    real = AGR.apply_one
    monkeypatch.setattr(AGR, "apply_one", lambda b, d, *a, **k: (seen.append(d["effect"]["level"]), real(b, d, *a, **k))[1])
    _run(_building(), [_door()])
    assert seen == ["L0", "L1", "L2"]


def test_s19_m3_a_layer_named_like_an_id_and_prose_are_left_alone():
    e = {"layer": "A_L0_X", "layers": ["A_L0_X"], "why": "r_L0_dukkan holds it already", "entities": ["w_L0_5"], "wall": "w_L0_5", "labels_left": [{"text": "r_L0_x", "why": "w_L0_5 stays"}]}
    got = AC.swap(e, "L0", "L3")
    assert got["layer"] == "A_L0_X" and got["layers"] == ["A_L0_X"] and got["why"] == e["why"] and got["entities"] == ["w_L0_5"]
    assert got["wall"] == "w_L3_5" and got["labels_left"] == [{"text": "r_L0_x", "why": "w_L0_5 stays"}]


def test_s19_m4_the_gate_table_names_the_levels_each_decision_reached():
    from wenart.reading_agent import gate as GT

    text = GT._counts({"applied": 1, "carried": 2}, {"p032": ["L0", "L1", "L2"]})
    assert text == "applied 1, carried 2 (reached: p032 L0, L1, L2)" and GT._counts({"applied": 1}) == "applied 1"
    assert "carried n" in GT.__doc__


def test_s19_pass2_an_edit_that_lands_on_another_level_is_really_undone(monkeypatch):
    b = _building()

    def wrong(building, clone, p, decisions=None, shifts=None):
        next(o for o in building["openings"] if o["id"] == "o_L0_001")["width"] = 5.0          # the clone edits the SOURCE level's item
        return {"outcome": "applied", "message": "edited", "changed": {"opening": "o_L0_001"}, "id": clone["id"]}
    monkeypatch.setattr(AC, "apply_clone", wrong)
    row = _run(b, [_door()])[0]
    assert [d["outcome"] for d in row["carried_detail"]] == ["failed", "failed"] and "undone" in row["carried_detail"][0]["message"]
    assert next(o for o in b["openings"] if o["id"] == "o_L0_001")["width"] == 0.9
