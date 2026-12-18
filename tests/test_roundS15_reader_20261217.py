"""Structure round S15 (17 Dec 2026), part 3: the reasoning reader decides the doubtful cases of the outdoor outline (R5) and of the block
of a plan (R4). Two proposal kinds, both verified by code against the areas and applied; the reader points at ids (an outdoor space, a plan
region) and answers with text (a candidate id, a block tag): it never types a number or a coordinate.

Generated drawings only; real13's balcony boxes (refused: "no closed face of the drawn lines and the facade holds the box") are the reason."""
from __future__ import annotations

import copy
import json
from types import SimpleNamespace

import pytest
import yaml
from shapely.geometry import box

import wenart.sheets as SH
from tests import test_roundR4_reading_agent_20261210 as R4
from tests.test_roundR7_reader_causes_20261212 import _strip_cx, _strip_rec
from tests.test_roundS15_outdoor_20261217 import ROOT, label, seg, west_wing_balcony
from wenart.ingest import agent_outdoor as AO
from wenart.ingest import agent_reading as AGR
from wenart.levels import outdoor as OD
from wenart.reading_agent import questions as QS
from wenart.reading_agent import schemas as SC
from wenart.reading_agent import source as SR
from wenart.reading_agent import verify as VF
from wenart.schema import contracts as CT


# ------------------------------------------------------------------------------------------------ the reader's room_add on a railing
def test_a_balcony_box_on_a_railing_drawn_on_an_object_layer_is_a_closed_rectangle_with_the_facade():
    cx, t, b = _strip_cx(layer="MERDIVEN")                  # a stair layer: no strip layer, but no annotation either
    verdict, msg, checks, effect, changes = VF.v_room_add_box(cx, _strip_rec(t), t)
    assert verdict == VF.INFERRED and changes, msg
    assert 3.2 < effect["area_m2"] < 4.0 and effect["type"] == "balcony" and effect["label_inferred"]
    s = effect["strip"]
    assert s["rectangle"] is True and sorted(s["strokes"]) == ["LINE:B0", "LINE:B1", "LINE:B2"] and s["facade_m"] >= 2.9 and s["layers"] == ["MERDIVEN"]
    assert CT.check_strip_effect(s, "t") == [] and "rectangle the drawing draws" in msg


def test_the_rectangle_fallback_keeps_the_guards_an_indoor_type_a_missing_side_and_a_dimension_layer_stay_refused():
    cx, t, _ = _strip_cx(layer="MERDIVEN")
    assert VF.v_room_add_box(cx, _strip_rec(t, "bedroom"), t)[0] == VF.REJECTED
    cx, t, _ = _strip_cx(layer="MERDIVEN", lines=[((1.0, 0.0), (1.0, -1.2)), ((1.0, -1.2), (4.0, -1.2))])
    assert VF.v_room_add_box(cx, _strip_rec(t), t)[0] == VF.REJECTED, "two sides drawn: no rectangle"
    cx, t, _ = _strip_cx(layer="A-DIM")
    assert VF.v_room_add_box(cx, _strip_rec(t), t)[0] == VF.REJECTED, "a dimension layer draws no balcony"


# ------------------------------------------------------------------------------------------------ the outdoor_outline kind
def candidates(stated):
    facade, lines = west_wing_balcony()
    area = {"id": "sa1", "label": "BALKON", "label_raw": "BALKON", "anchor": (2.0, -0.7), "stated_area_m2": stated}
    rec = OD.read_outline(area, lines, facade)
    return area, rec


def space(stated, cands, **kw):
    return dict({"id": "os_L0_balkon_1", "area_id": "sa1", "label": "BALKON", "kind": "balcony", "level_id": "L0", "polygon": [[0.2, 0.0], [2.0, 0.0], [2.0, -1.0], [0.2, -1.0]],
                 "area_m2": 1.8, "stated_area_m2": stated, "method": "rectangle in the inner corner", "z": 0.0, "evidence": [],
                 "outline_candidates": cands}, **kw)


def cx_with(sp):
    b = {"levels": [{"id": "L0", "order": 0}], "walls": [], "rooms": [], "site": {"outdoor_spaces": [sp]}}
    src = SR.Source("p", b, {})
    return VF.Ctx(src, {}, [], VF.params())


PROP = {"id": "p1", "kind": "outdoor_outline", "points_at": ["os_L0_balkon_1"], "answer": {"candidate": "oc_1"}, "reason": "the railing and the wall close it", "confidence": 0.8}


def test_the_rule_reader_keeps_the_drawn_candidates_where_its_outline_and_the_printed_area_disagree():
    area, rec = candidates(6.5)
    assert rec is None and [c["candidate_id"] for c in area["outline_candidates"]] == ["oc_1"], "nothing closes within 10 %: the candidate is kept for the reader"
    c = area["outline_candidates"][0]
    assert c["area_m2"] == pytest.approx(5.7, abs=0.02) and c["drawn_rectangle"]["area_check"] == "differs" and CT.check_drawn_rectangle(c["drawn_rectangle"], "c") == []
    area, rec = candidates(5.7)
    assert rec is not None and "outline_candidates" not in area, "a printed area the outline holds asks nobody"


def test_a_candidate_within_the_tolerance_is_the_outline_from_the_documents_and_one_within_the_band_is_inferred_never_scaled():
    area, _ = candidates(6.5)
    c = area["outline_candidates"]
    v = VF.v_outdoor_outline(cx_with(space(6.5, c)), PROP)
    assert v[0] == VF.INFERRED and v[4] is True and v[3]["op"] == "outdoor_outline" and v[3]["area_m2"] == pytest.approx(5.7, abs=0.02), v[1]
    assert v[3]["within_tol"] is False and "finding" in v[1] and "never scaled" in v[1]
    v = VF.v_outdoor_outline(cx_with(space(5.8, c)), PROP)
    assert v[0] == VF.FROM_DOCUMENTS and v[3]["within_tol"] is True and CT.check_accepted(
        {"project": "p", "round": 1, "model": "m", "decisions": [{"id": "p1", "kind": "outdoor_outline", "label": "from_documents", "reason": "r", "message": v[1],
                                                                  "effect": v[3], "model": "m", "round": 1, "confidence": 0.8, "decided_by": "agent"}]}) == []


def test_a_candidate_far_from_the_printed_area_an_unlisted_one_and_a_space_with_no_printed_area_are_refused():
    area, _ = candidates(6.5)
    c = area["outline_candidates"]
    assert VF.v_outdoor_outline(cx_with(space(12.0, c)), PROP)[0] == VF.REJECTED
    assert VF.v_outdoor_outline(cx_with(space(6.5, c)), dict(PROP, answer={"candidate": "oc_9"}))[0] == VF.REJECTED
    assert VF.v_outdoor_outline(cx_with(space(None, c)), PROP)[0] == VF.REJECTED
    keep = VF.v_outdoor_outline(cx_with(space(6.5, c)), dict(PROP, answer={"candidate": "keep"}))
    assert keep[0] == VF.INFERRED and keep[3]["op"] == "keep" and keep[4] is False


def test_the_proposal_format_lists_the_kinds_with_text_only_answers_and_refuses_numbers_and_coordinates():
    for kind in ("outdoor_outline", "region_block"):
        assert kind in SC.KINDS and f"`{kind}`" in SC.FORMAT_MD and SC.proposal_problems(SC.EXAMPLES[kind], "x") == []
    bad = dict(PROP, answer={"candidate": 1})
    assert SC.proposal_problems(bad, "x")
    assert SC.proposal_problems(dict(PROP, answer={"candidate": "oc_1", "polygon": "x"}), "x")
    assert SC.proposal_problems(dict(PROP, points_at=["os_a", "os_b"]), "x")


def test_the_decision_puts_the_drawn_rectangle_in_as_the_outline_and_labels_it_agent_with_both_areas():
    area, _ = candidates(6.5)
    sp = space(6.5, area["outline_candidates"])
    b = {"levels": [{"id": "L0", "order": 0}], "walls": [], "rooms": [], "site": {"outdoor_spaces": [sp]}}
    v = VF.v_outdoor_outline(cx_with(copy.deepcopy(sp)), PROP)
    dec = {"id": "p1", "kind": "outdoor_outline", "label": "inferred", "reason": "the railing and the wall close it", "message": v[1], "effect": v[3], "model": "m", "round": 2,
           "confidence": 0.8, "decided_by": "agent"}
    out = AGR.outcome, AGR.adjusted
    res = AO.apply(b, dec, *out)
    assert res["outcome"] == "applied", res
    s = b["site"]["outdoor_spaces"][0]
    assert s["area_m2"] == pytest.approx(5.7, abs=0.02) and s["method"] == "strokes" and s["adjusted_by_ai"]["by"] == "agent" and s["adjusted_by_ai"]["changed"]["area_m2"][0] == 1.8
    assert s["outline"]["drawn_rectangle"]["decided_by"] == "agent" and s["outline"]["replaces"]["method"] == "rectangle in the inner corner"
    rep = s["outline"]["replaces"]
    assert rep["polygon"] == [[0.2, 0.0], [2.0, 0.0], [2.0, -1.0], [0.2, -1.0]] and "candidate oc_1" in rep["reason"], "the replaced outline is kept with the reason"
    assert s["outdoor_area"]["state"] == "off" and s["outdoor_area"]["from"] == "drawn", "a drawn outline off the printed area stays a finding"
    assert any(e["rule"] == "reading_agent_outdoor_outline" for e in s["evidence"])
    assert AO.apply(b, dec, *out)["outcome"] == "confirmed"
    assert AO.apply({"site": {"outdoor_spaces": []}}, dec, *out)["outcome"] == "not_found"


def test_apply_building_takes_the_op_and_the_accepted_file_has_a_contract():
    assert "outdoor_outline" in CT.ACCEPTED_OPS and "region_block" in CT.ACCEPTED_OPS and "region_block" in AGR.SHEET_OPS
    area, _ = candidates(6.5)
    sp = space(6.5, area["outline_candidates"])
    b = {"levels": [{"id": "L0", "order": 0}], "walls": [], "rooms": [], "site": {"outdoor_spaces": [sp]}}
    v = VF.v_outdoor_outline(cx_with(copy.deepcopy(sp)), PROP)
    dec = {"id": "p1", "kind": "outdoor_outline", "label": "inferred", "reason": "r", "message": v[1], "effect": v[3], "model": "m", "round": 2, "confidence": 0.8, "decided_by": "agent"}
    doc = {"project": "p", "round": 2, "model": "m", "decisions": [dec]}
    assert CT.check_accepted(doc) == []
    bad = copy.deepcopy(doc)
    del bad["decisions"][0]["effect"]["polygon"]
    assert any("effect.polygon is missing" in x for x in CT.check_accepted(bad))
    outs = AGR.apply_building(b, doc)
    assert [o["outcome"] for o in outs] == ["applied"] and b["site"]["outdoor_spaces"][0]["method"] == "strokes"


# ------------------------------------------------------------------------------------------------ the question
def draft_of():
    return {"self_check": {"findings": []}, "loop_findings": {"rows": []}, "per_level": {}, "levels": [], "stairs": [], "completions": [], "regions": []}


def test_the_packet_asks_about_an_outdoor_space_whose_outline_and_printed_area_disagree_with_its_candidates():
    area, _ = candidates(6.5)
    sp = space(6.5, area["outline_candidates"])
    b = {"levels": [{"id": "L0", "order": 0}], "walls": [], "rooms": [], "site": {"outdoor_spaces": [sp]}}
    qs = QS.build(SR.Source("p", b, {}), draft_of(), VF.params())
    q = next(x for x in qs if x["kind"] == "outdoor_outline")
    assert q["points_at"] == ["os_L0_balkon_1"] and q["answer_kind"] == "outdoor_outline" and q["options"] == ["oc_1", "keep"]
    assert q["draft_answer"]["stated_m2"] == 6.5 and q["draft_answer"]["built_m2"] == 1.8 and q["draft_answer"]["candidates"][0]["candidate_id"] == "oc_1"
    assert q["draft_answer"]["candidates"][0]["crop_box_m"] and "5.7" in q["why"].replace("5.70", "5.7")
    sp2 = dict(sp, outline_candidates=[])
    b["site"]["outdoor_spaces"] = [sp2]
    assert not [x for x in QS.build(SR.Source("p", b, {}), draft_of(), VF.params()) if x["kind"] == "outdoor_outline"]


# ------------------------------------------------------------------------------------------------ the region_block kind
BLOCKS = {"tags": ["A", "B"], "built": "A", "blocks": [{"tag": "A", "plans": ["r4"], "table": {"ground": 172.0, "typical": 253.0}},
                                                      {"tag": "B", "plans": ["r5"], "table": {"ground": 206.0, "typical": 289.0}}],
          "plans": [{"region": "r4", "block": "A", "decided_by": "title", "gross_m2": 253.6, "built": True},
                    {"region": "r5", "block": "B", "decided_by": "title", "gross_m2": 289.5, "built": False, "reason": "block title"},
                    {"region": "r3", "block": None, "decided_by": "undecided", "gross_m2": 206.4, "built": False, "reason": "no evidence",
                     "outline_table": {"block": "B", "role": "ground", "table_m2": 206.0, "off": 0.002}},
                    {"region": "r7", "block": None, "decided_by": "undecided", "gross_m2": 304.5, "built": False, "reason": "no evidence"}]}


def block_cx(blocks=BLOCKS):
    regions = [{"id": r, "class": "floor_plan", "use": "read", "box": [0, 0, 100, 100], "file": "f.dxf"} for r in ("r3", "r4", "r5", "r7")]
    src = SR.Source("p", {"levels": [], "walls": [], "rooms": []}, {"regions": regions, "blocks": blocks} if blocks is not None else {"regions": regions})
    return VF.Ctx(src, {}, [], VF.params())


def rb(region, block):
    return {"id": "pb", "kind": "region_block", "points_at": [region], "answer": {"block": block}, "reason": "the outline is that block's polygon", "confidence": 0.8}


def test_a_region_whose_outline_area_is_a_table_entry_of_the_block_is_that_blocks_from_the_documents():
    v = VF.v_region_block(block_cx(), rb("r3", "B"))
    assert v[0] == VF.FROM_DOCUMENTS and v[4] is True and v[3]["op"] == "region_block" and v[3]["role"] == "ground" and v[3]["off"] < 0.01, v[1]
    assert v[3]["margin"] > 0.5 and CT.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [{
        "id": "pb", "kind": "region_block", "label": "from_documents", "reason": "r", "message": v[1], "effect": v[3], "model": "m", "round": 1,
        "confidence": 0.8, "decided_by": "agent"}]}) == []
    same = VF.v_region_block(block_cx(), rb("r5", "B"))
    assert same[0] == VF.FROM_DOCUMENTS and same[4] is False, "the block reading says the same: nothing changes"


def test_a_block_the_area_does_not_match_a_plan_of_no_block_and_a_project_with_no_table_are_refused():
    assert VF.v_region_block(block_cx(), rb("r7", "A"))[0] == VF.REJECTED, "304.5 m2 is no table entry of A"
    assert VF.v_region_block(block_cx(), rb("r3", "A"))[0] == VF.REJECTED, "its area is block B's ground area"
    assert VF.v_region_block(block_cx(), rb("r3", "C"))[0] == VF.REJECTED
    assert VF.v_region_block(block_cx(None), rb("r3", "B"))[0] == VF.REJECTED
    bad_title = copy.deepcopy(BLOCKS)
    bad_title["plans"][1].update(block="A", decided_by="title")                 # titled A, its area is B's typical entry: the title stands
    assert VF.v_region_block(block_cx(bad_title), rb("r5", "B"))[0] == VF.REJECTED


def test_the_packet_asks_about_a_plan_no_evidence_placed_and_one_that_is_another_blocks_with_the_table():
    qs = QS.build(SR.Source("p", {"levels": [], "walls": [], "rooms": []}, {"regions": [], "blocks": BLOCKS}), draft_of(), VF.params())
    rows = {q["points_at"][0]: q for q in qs if q["kind"] == "region_block"}
    assert set(rows) == {"r3", "r5", "r7"} and rows["r3"]["options"] == ["A", "B"] and rows["r3"]["answer_kind"] == "region_block"
    assert rows["r3"]["draft_answer"]["table"]["B"] == {"ground": 206.0, "typical": 289.0} and rows["r3"]["draft_answer"]["outline_table"]["block"] == "B"


def test_an_agent_decision_decides_a_plan_the_code_left_undecided_and_the_outcome_says_so(tmp_path):
    from tests.test_roundS1_blocks_20261213 import A, B, read, project, two_blocks
    odd = dict(w=2400.0, d=1200.0, ground=300, typical=300)
    rows = [("ZEMİN KAT PLANI", "B", odd, (500, 4400), False, False), ("1. KAT PLANI", "A", A, (2500, 2500)),
            ("2. KAT PLANI", "B", B, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))]
    d = project(tmp_path, rows, None, "e2e")
    first = SH.run(d, tmp_path / "o1", no_ai=True).doc
    r1 = next(r for r in first["regions"] if r["id"] == "r1")
    assert first["blocks"]["undecided"] == ["r1"]
    eff = {"op": "region_block", "region": "r1", "block": "B", "margin": 0.5, "pin": {"box": r1["box"], "title": (r1.get("title") or {}).get("text"), "file": r1["file"]}}
    pins = {"project": "e2e", "round": 3, "model": "m", "decisions": [{"id": "pb", "kind": "region_block", "label": "inferred", "reason": "the title and the plan say B",
                                                                       "message": "r1 belongs to block B", "effect": eff, "model": "m", "round": 3, "confidence": 0.8,
                                                                       "decided_by": "agent"}]}
    assert CT.check_accepted(pins) == []
    doc = SH.run(d, tmp_path / "o2", no_ai=True, agent_pins=pins).doc
    row = next(x for x in doc["blocks"]["plans"] if x["region"] == "r1")
    assert row["block"] == "B" and row["decided_by"] == "agent" and row["model"] == "m" and row["round"] == 3 and CT.check_blocks(doc["blocks"]) == []
    outs = {o["id"]: o for o in doc["agent_reading"]["outcomes"]}
    assert outs["pb"]["outcome"] == "applied" and "block B" in outs["pb"]["message"]
    assert not doc["blocks"]["undecided"]


# ------------------------------------------------------------------------------------------------ the pins
def test_the_reader_thresholds_are_one_value_each_in_the_defaults_the_builtin_and_the_levels_and_blocks_sources():
    from wenart.reading_agent import BUILTIN
    from wenart.sheets import blocks as BK

    y = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    ra = y["reading_agent"]
    assert ra == BUILTIN and ra["outdoor_outline_tol"] == y["levels"]["outdoor_area_tol"] == OD.SPACE["outdoor_area_tol"]
    assert ra["outdoor_outline_off_max"] == y["levels"]["outline_candidate_band"] == OD.SPACE["outline_candidate_band"]
    assert ra["region_block_tol"] == y["block_reading"]["outline_match"] == BK.BUILTIN["outline_match"]


def test_a_candidate_with_an_open_side_is_listed_but_the_reader_cannot_choose_it():
    """Round S15 review R2/R3: three drawn sides are a candidate for the record; ``four_sides_drawn`` blocks it, at any distance from the printed area."""
    import copy

    area, _ = candidates(6.5)
    c = copy.deepcopy(area["outline_candidates"])
    c[0]["drawn_rectangle"].update(sides_drawn=3, open_sides=[3])
    for stated in (5.8, 6.5):
        v = VF.v_outdoor_outline(cx_with(space(stated, c)), PROP)
        assert v[0] == VF.REJECTED and "four_sides_drawn" in v[1] and "open side" in v[1], (stated, v[1])
    assert any(k["name"] == "four_sides_drawn" and not k["ok"] for k in VF.v_outdoor_outline(cx_with(space(6.5, c)), PROP)[2])
