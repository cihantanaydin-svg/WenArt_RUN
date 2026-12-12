"""Merge of round R7 onto R8 + R9 + R10 (12 Dec 2026): the places where the two rounds touch the same thing.

Each test has the wrong case that failed on the plain textual merge. One section per merge item of the brief (a to d); the plans are generated here
(a box of wall centre lines with the exact defect), not read from a project. No pod, no model, no network.
"""
from __future__ import annotations

import copy

import pytest

import test_roundR4_reading_agent_20261210 as R4
import test_roundR7_reader_causes_20261212 as R7
from wenart.ingest import agent_build as AB
from wenart.reading_agent import order as OD
from wenart.reading_agent import params
from wenart.reading_agent import verify as VF
from wenart.schema import contracts as C

MAKER = "i4_p046"


def _dec(did, effect, label="inferred", rnd=4, **kw):
    return dict({"id": did, "kind": effect.get("op"), "label": label, "reason": "r", "message": "m", "effect": effect, "model": "m", "round": rnd,
                 "confidence": 0.8, "decided_by": "agent"}, **kw)


def _doc(*decs):
    return {"project": "p", "round": 4, "model": "m", "decisions": list(decs)}


def _frame_wall(wid="w_L0_a1", made_by=MAKER, thick=0.1, start=(1.0, 5.1), end=(3.0, 5.1)):
    w = {"id": wid, "level_id": "L0", "start": list(start), "end": list(end), "thickness": thick}
    if made_by:
        w["made_by"] = made_by
    return w


# ------------------------------------------------------------------------------------------------------ a: stands_or_extends
def test_a_verify_never_confirms_a_decision_against_the_wall_that_decision_made_and_the_apply_agrees():
    """The wrong case: the packet's reading holds the wall this decision built (``made_by``); R7's ``stands_or_extends`` measured against every wall and said
    "stands already" (``changes_draft`` False) while the apply, on the draft that holds no such wall, builds it."""
    cx, b = R7._frame_cx("A-DOOR", pair=False, walls_built=False)
    draft_walls = copy.deepcopy(b["walls"])
    b["walls"].append(_frame_wall())
    v = VF.verify_all(cx, [R7.FRAME_WALL])[0]
    assert v["verdict"] != VF.REJECTED and v["changes_draft"] is True and "already" not in v["message"], v["message"]
    assert v["effect"]["frame_unpaired"] is True
    # the draft (no decision's wall) gets it built and listed: verify and apply agree
    draft = {"levels": b["levels"], "walls": draft_walls, "openings": [], "rooms": []}
    dec = _dec("p046", v["effect"], v["label"])
    out = AB.set_line_role(draft, dec, params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied", out
    assert next(w for w in draft["walls"] if w["id"] == out["changed"]["wall"])["made_by"] == "i4_p046"


def test_a_a_drawn_wall_on_the_line_still_confirms_it_by_the_one_measure_and_both_sides_say_so():
    cx, b = R7._frame_cx("A-DOOR", pair=False, walls_built=False)
    b["walls"].append(_frame_wall("w_L0_050", made_by=None))
    v = VF.verify_all(cx, [R7.FRAME_WALL])[0]
    assert v["changes_draft"] is False and "w_L0_050" in v["message"], v["message"]
    out = AB.set_line_role(copy.deepcopy(b), _dec("p046", v["effect"], v["label"]), params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "confirmed" and out["changed"]["wall"] == "w_L0_050", out


def test_a_two_drawn_walls_end_to_end_stand_together_on_the_line_a_slanted_wall_does_not_stand_on_it():
    """R10's measure (``walls_stand_on``): the old ``_along`` of R7 measured each wall alone (neither covers half of the line: a duplicate was built) and
    had no angle."""
    cx, b = R7._frame_cx("A-DOOR", pair=False, walls_built=False)
    b["walls"] += [_frame_wall("w_L0_050", None, start=(0.0, 5.1), end=(2.0, 5.1)), _frame_wall("w_L0_051", None, start=(2.0, 5.1), end=(4.0, 5.1))]
    v = VF.verify_all(cx, [R7.FRAME_WALL])[0]
    assert v["changes_draft"] is False and "w_L0_050" in v["message"] and "w_L0_051" in v["message"], v["message"]
    out = AB.set_line_role(copy.deepcopy(b), _dec("p046", v["effect"], v["label"]), params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "confirmed", out
    cx2, b2 = R7._frame_cx("A-DOOR", pair=False, walls_built=False)
    b2["walls"].append(_frame_wall("w_L0_050", None, start=(1.0, 4.9), end=(3.0, 5.3)))          # 11 degrees across the line: not that wall
    v2 = VF.verify_all(cx2, [R7.FRAME_WALL])[0]
    assert v2["changes_draft"] is True, v2["message"]


def test_a_the_extension_of_a_wall_a_decision_made_stays_possible():
    """Skipping the decisions' walls is for the "stands already" check only: a line that runs on past a made wall extends it (recorded by its maker)."""
    b = R7._short_north()
    next(w for w in b["walls"] if w["id"] == "w2")["made_by"] = "i4_p057"
    v = VF.verify_all(R7._ext_cx(b), [dict(R7.FRAME_WALL, answer={"role": "wall"}, points_at=["ls_L0_001"])])[0]
    assert v["effect"].get("extend") and v["effect"]["target_made_by"] == "i4_p057", v["message"]


# ------------------------------------------------------------------------------------------------------ b: _extend_by_decision
def _made_north(maker="i4_p057"):
    """The reading the reader looked at: ``w2`` (the north wall, built short of its line) was made by ``maker``."""
    b = R7._short_north()
    w = next(w for w in b["walls"] if w["id"] == "w2")
    w["made_by"] = maker
    return b


def test_b_an_extension_of_a_made_wall_records_its_maker_and_axis_and_the_contract_checks_them():
    b = _made_north()
    cx = R7._ext_cx(b)
    v = VF.verify_all(cx, [R7.EXT])[0]
    e = v["effect"]
    assert e["wall"] == "w2" and e["target_made_by"] == "i4_p057" and e["target_axis"] == {"start": [0.0, 5.0], "end": [4.2, 5.0], "thickness": 0.2}, e
    assert C.check_accepted(_doc(_dec("pe", e, v["label"]))) == []
    no_axis = {k: v_ for k, v_ in e.items() if k != "target_axis"}
    assert any("target_axis" in x for x in C.check_accepted(_doc(_dec("pe", no_axis))))
    drawn = copy.deepcopy(e)
    drawn.pop("target_made_by")
    assert any("target_made_by" in x for x in C.check_accepted(_doc(_dec("pe", drawn))))
    plain = VF.verify_all(R7._ext_cx(R7._short_north()), [R7.EXT])[0]["effect"]
    assert "target_made_by" not in plain and "target_axis" not in plain, "a drawn wall is named by its id"


def _renumbered(maker="i4_p057"):
    """The run that applies the file: another decision's wall was built first and now carries the number ``a1`` the maker's wall had."""
    other = {"id": "w_L0_a1", "level_id": "L0", "start": [8.0, 9.0], "end": [9.0, 9.0], "thickness": 0.2, "made_by": "i4_p099"}
    mine = {"id": "w_L0_a2", "level_id": "L0", "start": [0.0, 5.0], "end": [4.2, 5.0], "thickness": 0.2, "made_by": maker}
    walls = [{"id": "w0", "level_id": "L0", "start": [0, 0], "end": [5, 0], "thickness": 0.2}, {"id": "w1", "level_id": "L0", "start": [5, 0], "end": [5, 5], "thickness": 0.2},
             other, mine]
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "walls": walls, "openings": [], "rooms": []}


def test_b_the_apply_finds_the_wall_to_extend_by_its_maker_not_by_the_number_the_reader_saw():
    """The wrong case: ``effect.wall`` was ``w_L0_a1`` in the packet; in this run ``w_L0_a1`` is another decision's wall and the maker's wall is ``a2``: R7's
    ``_extend_by_decision`` looked the number up and answered "reaches both ends already (or does not lie on it)" for the wrong wall."""
    cx = R7._ext_cx(_made_north())
    e = VF.verify_all(cx, [R7.EXT])[0]["effect"]
    e = dict(e, wall="w_L0_a1")
    b = _renumbered()
    out = AB.set_line_role(b, _dec("p058", e), params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied" and out["changed"]["wall"] == "w_L0_a2", out
    assert next(w for w in b["walls"] if w["id"] == "w_L0_a2")["end"] == [4.9, 5.0]
    assert next(w for w in b["walls"] if w["id"] == "w_L0_a1")["end"] == [9.0, 9.0], "the other decision's wall is untouched"


def test_b_a_maker_that_built_nothing_here_and_no_wall_at_its_place_is_not_found_never_the_number():
    cx = R7._ext_cx(_made_north())
    e = dict(VF.verify_all(cx, [R7.EXT])[0]["effect"], wall="w_L0_a1")
    b = _renumbered()
    b["walls"] = [w for w in b["walls"] if w["id"] != "w_L0_a2"]
    out = AB.set_line_role(b, _dec("p058", e), params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "not_found" and "i4_p057" in out["message"], out
    assert next(w for w in b["walls"] if w["id"] == "w_L0_a1")["end"] == [9.0, 9.0]


def test_b_a_wall_at_the_recorded_axis_is_the_wall_when_the_maker_key_changed():
    """The S7 rule of R10 for the extension: a wall parallel to the recorded axis, holding its centre, within the place tolerance."""
    cx = R7._ext_cx(_made_north())
    e = dict(VF.verify_all(cx, [R7.EXT])[0]["effect"], wall="w_L0_a1")
    b = _renumbered(maker="i7_p003")
    out = AB.set_line_role(b, _dec("p058", e), params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied" and out["changed"]["wall"] == "w_L0_a2", out


def test_b_a_plain_wall_that_verify_turned_into_an_extension_of_a_made_wall_waits_for_its_maker():
    cx = R7._ext_cx(_made_north())
    plain = VF.verify_all(cx, [dict(R7.EXT, id="pw", answer={"role": "wall"})])[0]["effect"]
    assert plain["role"] == "wall" and plain["extend"] and plain["target_made_by"] == "i4_p057", plain
    assert OD.tier_of_effect(plain) == 2, "after its maker, whatever the file's order"
    assert OD.tier_of_effect(dict(plain, target_made_by=None)) == 1
    ext_made = dict(VF.verify_all(cx, [R7.EXT])[0]["effect"])
    assert OD.tier_of_effect(ext_made) == 2, "an extension of a made wall is built after its maker (tier 2)"
    assert OD.tier_of_effect({k: v for k, v in ext_made.items() if k not in ("target_made_by", "target_axis")}) == 1, "of a drawn wall: tier 1 as before"
    e = dict(plain, wall="w_L0_a1")
    b = _renumbered()
    out = AB.set_line_role(b, _dec("pw", e), params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied" and out["changed"]["wall"] == "w_L0_a2" and len([w for w in b["walls"] if w["level_id"] == "L0"]) == 4, out


def test_b_the_host_of_a_tag_opening_is_found_by_its_maker_too():
    cx, b = R7._tag_cx(3.2, with_door=False)
    next(w for w in b["walls"] if w["id"] == "w2")["made_by"] = "i4_p057"
    ADD = {"id": "po", "kind": "opening_add", "points_at": ["ls_L0_001"], "answer": {"type": "window"}, "reason": "r", "confidence": 0.8}
    v = VF.verify_all(cx, [ADD])[0]
    e = v["effect"]
    assert v["verdict"] == VF.INFERRED and e["openings"] and e["wall"] == "w2" and e["target_made_by"] == "i4_p057" and e["target_axis"], v["message"]
    assert C.check_accepted(_doc(_dec("po", e, v["label"]))) == []
    run = _renumbered()
    run["walls"][-1]["start"], run["walls"][-1]["end"] = [0.0, 5.0], [5.0, 5.0]
    out = AB.add_opening(run, _dec("po", dict(e, wall="w_L0_a1")), params())
    assert out["outcome"] == "applied", out
    made = [o for o in run["openings"] if o["id"].startswith("o_L0_a")]
    assert [o["wall_id"] for o in made] == ["w_L0_a2"] and made[0]["made_by"] == "i4_po", made
    gone = _renumbered()
    gone["walls"] = [w for w in gone["walls"] if w["id"] != "w_L0_a2"]
    assert AB.add_opening(gone, _dec("po", dict(e, wall="w_L0_a1")), params())["outcome"] == "not_found"


# ------------------------------------------------------------------------------------------------------ c: the margin cap and fills_line
def _host(length=4.5):
    return {"id": "w_L0_a3", "level_id": "L0", "start": [0.0, 2.0], "end": [length, 2.0], "thickness": 0.2}


def _tag(width, fills, at=2.25):
    return {"tag": "P9 450/205", "tag_id": "TEXT:T9", "type": "window", "width": width, "height": 2.05, "sill": 0.0, "place": [at, 2.0],
            **({"fills_line": True, "tag_width": width} if fills else {})}


def test_c_a_whole_line_opening_is_cut_by_the_fills_line_rule_not_refused_by_the_margin_cap():
    """The wrong case: R7's ``width > ln - build_opening_margin_m`` refused every R10 whole-line opening at apply (verify said "the whole line")."""
    b = {"walls": [_host()], "openings": [], "rooms": []}
    ids, skipped = AB.cut_glazed_openings(b, b["walls"][0], [_tag(4.5, True)], _dec("p028", {}, rnd=5))
    assert len(ids) == 1 and not skipped, (ids, skipped)
    o = b["openings"][0]
    assert o["width"] == 4.5 and o["fills_line"] is True and o["center"] == [2.25, 2.0] and o["made_by"] == "i5_p028"
    assert o["adjusted_by_ai"]["rule"] == "reading_agent_glazed_wall"


def test_c_a_tag_that_does_not_fill_its_line_keeps_the_margin_and_the_extent_clash_applies_to_both():
    b = {"walls": [_host()], "openings": [], "rooms": []}
    ids, skipped = AB.cut_glazed_openings(b, b["walls"][0], [_tag(4.4, False)], _dec("p028", {}, rnd=5))
    assert ids == [] and skipped == ["P9 450/205"], "4.4 m in a 4.5 m wall leaves less than the margin: left out, as R7 says"
    b = {"walls": [_host()], "openings": [{"id": "o1", "type": "door", "level_id": "L0", "wall_id": "w_L0_a3", "center": [0.6, 2.0], "width": 0.9}], "openings_n": 1,
         "rooms": []}
    ids, skipped = AB.cut_glazed_openings(b, b["walls"][0], [_tag(4.5, True)], _dec("p028", {}, rnd=5))
    assert ids == [] and skipped == ["P9 450/205"], "a whole-line opening over a door that stands there is a clash by extent"
    b = {"walls": [_host()], "openings": [{"id": "o1", "type": "door", "level_id": "L0", "wall_id": "w_L0_a3", "center": [0.6, 2.0], "width": 0.9}], "rooms": []}
    ids, skipped = AB.cut_glazed_openings(b, b["walls"][0], [dict(_tag(1.2, False), place=[3.0, 2.0])], _dec("p028", {}, rnd=5))
    assert len(ids) == 1, "a tag with room beside the door is cut"


def test_c_the_rule_name_of_a_frame_tag_opening_survives_with_the_made_by_of_r10():
    b = {"walls": [_host()], "openings": [], "rooms": []}
    ids, _ = AB.cut_glazed_openings(b, b["walls"][0], [_tag(1.2, False, at=2.0)], _dec("p046", {}, rnd=4), rule="reading_agent_frame_tag")
    o = b["openings"][0]
    assert ids and o["adjusted_by_ai"]["rule"] == "reading_agent_frame_tag" and o["made_by"] == "i4_p046" and o["evidence"][0]["rule"] == "reading_agent_frame_tag"


def test_c_the_clamp_of_a_whole_line_opening_to_a_shorter_host_is_kept_and_a_much_shorter_host_refuses_it():
    b = {"walls": [_host(4.45)], "openings": [], "rooms": []}
    refused: list = []
    ids, _ = AB.cut_glazed_openings(b, b["walls"][0], [_tag(4.5, True)], _dec("p028", {}, rnd=5), None, refused)
    assert len(ids) == 1 and b["openings"][0]["width"] == 4.45 and not refused
    b = {"walls": [_host(4.0)], "openings": [], "rooms": []}
    ids, _ = AB.cut_glazed_openings(b, b["walls"][0], [_tag(4.5, True)], _dec("p028", {}, rnd=5), None, refused)
    assert ids == [] and refused


# ------------------------------------------------------------------------------------------------------ d: made_by on everything R7 makes
def test_d_a_frame_wall_paired_or_unpaired_carries_the_maker_and_its_alias():
    for pair in (True, False):
        cx, b = R7._frame_cx("A-DOOR", pair=pair, walls_built=False)
        v = VF.verify_all(cx, [R7.FRAME_WALL])[0]
        assert v["verdict"] != VF.REJECTED, v["message"]
        eff = dict(v["effect"], alias_of=["i3_p012"])
        out = AB.set_line_role(b, _dec("p046", eff, v["label"]), params(), {"L0": cx.src.decisions("L0")})
        assert out["outcome"] == "applied", out
        w = next(x for x in b["walls"] if x["id"] == out["changed"]["wall"])
        assert w["made_by"] == "i4_p046" and w["made_by_alias"] == ["i3_p012"], (pair, w)
        assert [x for x in C.check_building({"walls": [w]}) if "made_by" in x] == []


def test_d_a_tag_opening_of_a_frame_line_and_a_strip_room_carry_the_maker():
    cx, b = R7._tag_cx(3.2, with_door=False)
    ADD = {"id": "po", "kind": "opening_add", "points_at": ["ls_L0_001"], "answer": {"type": "window"}, "reason": "r", "confidence": 0.8}
    v = VF.verify_all(cx, [ADD])[0]
    out = AB.add_opening(b, _dec("po", v["effect"], rnd=6), params())
    assert out["outcome"] == "applied", out
    o = next(x for x in b["openings"] if x["id"].startswith("o_L0_a"))
    assert o["made_by"] == "i6_po" and not [x for x in C.check_building({"openings": [o]}) if "made_by" in x]
    cx, t, sb = R7._strip_cx()
    verdict, msg, checks, effect, changes = VF.v_room_add_box(cx, R7._strip_rec(t), t)
    out = AB.add_room(sb, {"id": "pb", "model": "m", "round": 6, "label": "inferred", "reason": "r", "effect": dict(effect, evidence_texts=[])}, {}, {"L0": []})
    assert out["outcome"] == "applied", out
    room = sb["rooms"][-1]
    assert room["made_by"] == "i6_pb" and not [x for x in C.check_building({"rooms": [room]}) if "made_by" in x]


def test_d_the_extension_keeps_the_identity_of_the_wall_it_lengthens():
    """An extension makes no new thing: a drawn wall stays a drawn wall (it is no ``made_by`` wall: the checks of a drawn wall still stand on it), a made wall
    keeps its maker."""
    cx = R7._ext_cx(R7._short_north())
    v = VF.verify_all(cx, [R7.EXT])[0]
    b = R7._short_north()
    out = AB.set_line_role(b, _dec("pe", v["effect"], v["label"]), params(), {"L0": cx.src.decisions("L0")})
    w = next(x for x in b["walls"] if x["id"] == "w2")
    assert out["outcome"] == "applied" and "made_by" not in w and w["adjusted_by_ai"]["rule"] == "reading_agent_wall_extension"
    cx = R7._ext_cx(_made_north())
    v = VF.verify_all(cx, [R7.EXT])[0]
    b = _made_north()
    AB.set_line_role(b, _dec("pe", v["effect"], v["label"]), params(), {"L0": cx.src.decisions("L0")})
    assert next(x for x in b["walls"] if x["id"] == "w2")["made_by"] == "i4_p057"


def test_d_the_contracts_pass_on_both_rounds_records():
    cx, b = R7._frame_cx("A-DOOR", pair=False, walls_built=False)
    v = VF.verify_all(cx, [R7.FRAME_WALL])[0]
    assert C.check_accepted(_doc(_dec("p046", v["effect"], v["label"]))) == []
    r10 = {"op": "line_role", "target": "w_L0_a3", "target_made_by": MAKER, "target_axis": {"start": [0, 0], "end": [1, 0], "thickness": 0.2}, "level": "L0", "role": "wall",
           "was": "wall", "glazed_wall": True, "openings": [{"type": "window", "width": 1.2, "height": 1.5, "sill": 0.9, "place": [0.5, 0.0], "tag_id": "T", "tag": "P3 120/150",
                                                              "fills_line": True}]}
    assert C.check_accepted(_doc(_dec("p057", r10))) == []
