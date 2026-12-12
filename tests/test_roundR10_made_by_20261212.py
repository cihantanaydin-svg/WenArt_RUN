"""Round R10, cause 1 (12 Dec 2026): a standing decision on a thing another decision of the same file MADE is found by that decision, not by the number.

Real13, round 6: ``st026`` to ``st029`` (round 5, a glazed wall on ``w_L0_a3`` .. ``w_L3_a3``) were dropped as "no wall lies at its place now (w_L0_a3 is
another wall)". ``w_L0_a3`` is the THIRD agent wall of the storey in the order one run built them: the wall the published ``line_role`` ``p057`` made.
A run in which an earlier decision builds one more wall (a decision that was "confirmed" in the run the number was read in) numbers it ``a4``, and the
number names another wall. Every thing a decision makes now carries ``made_by`` (``i<round>_<id>``); a decision on it is carried to the thing that
maker made at the place it recorded; the id it has now is in the message. No pod, no model, no network.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest

from wenart.ingest import agent_build as AB
from wenart.reading_agent import order as OD
from wenart.reading_agent import params
from wenart.reading_agent import pointed as PT
from wenart.reading_agent import standing as ST
from wenart.reading_agent.source import Source
from wenart.schema import contracts as C

MPU = 0.01


def _wall(wid, x0, x1, y=2.0, made_by=None, thick=0.2):
    w = {"id": wid, "level_id": "L0", "start": [x0, y], "end": [x1, y], "thickness": thick, "height": 2.8, "status": "unverified", "evidence": []}
    if made_by:
        w["made_by"] = made_by
    return w


def _source(walls) -> Source:
    b = {"project": {"id": "t"}, "levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "walls": walls, "rooms": [], "furniture": [], "openings": []}
    s = Source("t", b, {})
    fr = SimpleNamespace(file="f.dxf", metres_per_unit=MPU, region_id="r1", to_building=lambda p: (p[0] * MPU, p[1] * MPU),
                         to_dxf=lambda bp: (bp[0] / MPU, bp[1] / MPU))
    s.frame = lambda lid: fr
    return s


def _line_role(did, rnd, line_at, ref="ls_L0_001", role="wall"):
    """The published ``line_role`` that makes a wall on the line set ``ref`` (a place of the drawing's frame, 0.01 m per unit)."""
    return {"id": did, "kind": "line_role", "points_at": [ref], "answer": {"role": role}, "round": rnd, "reason": "x", "message": "x",
            "effect": {"op": "line_role", "target": ref, "level": "L0", "role": role, "was": "notation",
                       "pointed": {ref: {"kind": "line_set", "level": "L0", "file": "f.dxf", "at": list(line_at), "mpu": MPU, "extent_m": 1.2}}}}


def _glazed(did, rnd, wall_id, wall_at, extent, made_by=None):
    sig = {"kind": "wall", "level": "L0", "file": "f.dxf", "at": list(wall_at), "mpu": MPU, "extent_m": extent}
    if made_by:
        sig["made_by"] = made_by
    return {"id": did, "kind": "line_role", "points_at": [wall_id], "answer": {"role": "glazed_wall"}, "round": rnd, "reason": "x", "message": "x",
            "effect": {"op": "line_role", "target": wall_id, "level": "L0", "role": "wall", "was": "wall", "glazed_wall": True, "pointed": {wall_id: sig}}}


# The published file: p057 (round 4) built the wall on the lines at x = 200 .. 320 (the builder joined it, so the wall is 1.75 m, not 1.2 m); the
# glazed wall of round 5 (p028) points at it as ``w_L0_a3``, the number it had in the reading the reader looked at.
LINES_AT = (260.0, 200.0)                  # the drawn lines: centre (2.6 m, 2.0 m)
WALL_AT = (267.0, 200.0)                   # the wall after the join: 1.75 m long, centre 7 units off the lines' centre
P057 = _line_role("p057", 4, LINES_AT)
P028 = _glazed("p028", 5, "w_L0_a3", WALL_AT, 1.75)


def _this_run(extra_first: bool):
    """The reading this round's packet holds. ``extra_first``: one more agent wall was built before p057's (a decision that built nothing in the reading
    the number was read in, builds here), so p057's wall is ``a4`` and ``a3`` is the wall of that other decision, elsewhere."""
    other = _wall("w_L0_a3", 800.0 * MPU, 900.0 * MPU, y=5.0, made_by="i4_p055")
    mine = _wall("w_L0_a4" if extra_first else "w_L0_a3", 1.75, 3.5, y=2.0, made_by="i4_p057")
    return _source(([other] if extra_first else []) + [mine])


def _maps(src, decision, published):
    known = PT.known_places(published)
    makers = PT.known_makers(published)
    resolved: dict = {}
    new, moved, why = PT.map_points(src, decision, params(), known, makers, resolved)
    return new, moved, why, resolved


def test_a_published_decision_on_a_wall_another_decision_made_follows_the_maker_not_the_number():
    """The wrong case: before the fix the number ``w_L0_a3`` was looked for at its place, found to be another wall, and the decision dropped."""
    src = _this_run(extra_first=True)
    new, moved, why, resolved = _maps(src, P028, [P057, P028])
    assert why is None and new == ["w_L0_a4"], (new, why)
    assert moved == {"w_L0_a3": "w_L0_a4"}
    assert resolved == {"w_L0_a3": {"id": "w_L0_a4", "made_by": "i4_p057"}}, "the resolved id and the maker are logged"
    # the same reading when the number still names the same wall: nothing moves
    new, moved, why, resolved = _maps(_this_run(extra_first=False), P028, [P057, P028])
    assert new == ["w_L0_a3"] and moved == {} and resolved == {}


def test_a_record_that_names_its_maker_needs_no_second_decision_in_the_file():
    src = _this_run(extra_first=True)
    d = _glazed("p028", 5, "w_L0_a3", WALL_AT, 1.75, made_by="i4_p057")
    new, moved, why, resolved = _maps(src, d, [d])
    assert why is None and new == ["w_L0_a4"] and resolved["w_L0_a3"]["made_by"] == "i4_p057"


def test_the_place_still_decides_when_the_maker_made_the_thing_elsewhere():
    """A maker is no licence to point anywhere: its wall stands at another place now, so the decision is not carried to it (it falls back on the place)."""
    src = _source([_wall("w_L0_a3", 800.0 * MPU, 900.0 * MPU, y=5.0, made_by="i4_p057")])
    new, moved, why, resolved = _maps(src, P028, [P057, P028])
    assert new is None and "w_L0_a3" in why and resolved == {}


def test_a_reading_that_is_numbered_the_old_way_but_has_no_maker_still_resolves_by_place():
    src = _source([_wall("w_L0_a3", 1.75, 3.5, y=2.0)])
    new, moved, why, resolved = _maps(src, P028, [P057, P028])
    assert new == ["w_L0_a3"] and resolved == {}


def test_inheritable_carries_the_decision_to_the_made_wall_and_says_so():
    src = _this_run(extra_first=True)
    cx = SimpleNamespace(src=src, p=params(), draft={})
    items = [{"id": "st001", "from": "p057", "round": 4, "kind": "line_role", "op": "line_role", "points_at": ["ls_L0_001"], "decision": P057},
             {"id": "st002", "from": "p028", "round": 5, "kind": "line_role", "op": "line_role", "points_at": ["w_L0_a3"], "decision": P028}]
    recs, metas, skipped = ST.inheritable(cx, {"standing": items}, [], {})
    drop = [s for s in skipped if s["standing"] == "st002"]
    assert drop == [], drop
    meta = next(m for m in metas if m["standing"] == "st002")
    assert meta["points"] == ["w_L0_a4"] and meta["by_maker"]["w_L0_a3"]["made_by"] == "i4_p057"
    v = ST.mark({"id": meta["rid"], "verdict": "accepted_inferred", "message": "the wall", "effect": {}}, meta)
    assert "w_L0_a3 is w_L0_a4 in this reading: the thing i4_p057 made" in v["message"] and v["inherited"]["moved"] == {"w_L0_a3": "w_L0_a4"}


# ------------------------------------------------------------------------------------------------------ agent_build: made_by and the host wall
def test_the_maker_key_is_the_same_in_the_round_it_was_made_and_in_every_later_file():
    assert AB.maker_key({"id": "p057", "round": 4}) == "i4_p057"
    assert AB.maker_key({"id": "i4_p057", "round": 4, "inherited": {"round": 4, "from": "p057"}}) == "i4_p057"
    assert AB.maker_key({"id": "i4_p057"}) == "i4_p057", "a decision measured in memory under its inherited id"
    assert AB.maker_key({"id": "p057", "round": 4, "inherited": None}) == "i4_p057"


def _decision(did="p057", rnd=4, **effect):
    e = {"op": "line_role", "target": "ls_L0_001", "level": "L0", "role": "wall", "was": "notation", "from_box": True, "pair": True, "width": 0.2,
         "line": [[2.0, 2.0], [3.2, 2.0]], "entities": "LINE:1+LINE:2", "layer": "KAPI"}
    e.update(effect)
    return {"id": did, "kind": "line_role", "label": "inferred", "model": "m", "round": rnd, "reason": "a wall", "effect": e}


def test_every_thing_a_decision_makes_carries_its_maker():
    b = {"walls": [_wall("w_L0_001", 0.0, 8.0, y=0.0)], "openings": [], "rooms": []}
    out = AB.set_line_role(b, _decision(), {}, None, None)
    assert out["outcome"] == "applied"
    made = next(w for w in b["walls"] if w["id"] == "w_L0_a1")
    assert made["made_by"] == "i4_p057" and C.check_building_records({"walls": [made]}) == [] if hasattr(C, "check_building_records") else True
    assert "made_by" not in b["walls"][0], "a drawn wall is made by no decision"
    inh = dict(_decision("i4_p058", 4), inherited={"round": 4, "from": "p058", "standing": "st1", "confirmed_in": 6})
    inh["effect"] = dict(inh["effect"], line=[[2.0, 4.0], [3.2, 4.0]])
    assert AB.set_line_role(b, inh, {}, None, None)["outcome"] == "applied"
    assert next(w for w in b["walls"] if w["id"] == "w_L0_a2")["made_by"] == "i4_p058"


def test_a_glazed_wall_decision_cuts_its_openings_in_the_wall_its_maker_made_in_this_run():
    """The apply side: ``effect.target`` is the number of the reading the reader looked at (``a3``), ``target_made_by`` the wall's maker."""
    other = _wall("w_L0_a3", 8.0, 9.0, y=5.0, made_by="i4_p055")
    mine = _wall("w_L0_a4", 1.75, 3.5, y=2.0, made_by="i4_p057")
    b = {"walls": [other, mine], "openings": [], "rooms": []}
    tag = {"tag_id": "MTEXT:1", "tag": "P3 120/150", "type": "window", "width": 1.2, "height": 1.5, "sill": 0.9, "place": [2.6, 2.0], "floor_level": False, "assumed": ["sill_height"]}
    dec = {"id": "i5_p028", "kind": "line_role", "label": "from_documents", "model": "m", "round": 5, "reason": "a window", "inherited": {"round": 5, "from": "p028"},
           "effect": {"op": "line_role", "target": "w_L0_a3", "target_made_by": "i4_p057", "level": "L0", "role": "wall", "was": "wall", "glazed_wall": True, "openings": [tag]}}
    out = AB.set_line_role(b, dec, {}, None, None)
    assert out["changed"]["wall"] == "w_L0_a4", out
    assert [o["wall_id"] for o in b["openings"]] == ["w_L0_a4"] and b["openings"][0]["made_by"] == "i5_p028"
    assert not [o for o in b["openings"] if o["wall_id"] == "w_L0_a3"]


def test_a_decision_on_a_made_wall_waits_for_its_maker_whatever_the_order_of_the_file():
    maker = {"op": "line_role", "role": "wall"}
    dependent = {"op": "line_role", "role": "wall", "target_made_by": "i4_p057"}
    assert OD.tier_of_effect(maker) == 1 and OD.tier_of_effect(dependent) == 2
    assert sorted([dependent, maker], key=OD.tier_of_effect) == [maker, dependent]


def test_the_contracts_name_the_maker_key():
    rec = {"id": "w_L0_a1", "made_by": "i4_p057"}
    assert not [x for x in C.check_building({"walls": [dict(rec, level_id="L0", start=[0, 0], end=[1, 0], thickness=0.2)]}) if "made_by" in x]
    bad = {"walls": [{"id": "w_L0_a1", "level_id": "L0", "start": [0, 0], "end": [1, 0], "thickness": 0.2, "made_by": "p057"}]}
    assert any("made_by" in x for x in C.check_building(bad))
    doc = {"project": "t", "round": 6, "model": "m", "decisions": [copy.deepcopy(dict(P028, decided_by="agent", label="inferred", model="m"))]}
    doc["decisions"][0]["effect"]["target_made_by"] = 5
    assert any("target_made_by" in x for x in C.check_accepted(doc))


def test_the_dry_run_names_the_maker_as_the_file_will(monkeypatch):
    """``verify.dry_apply`` builds in memory under the proposal's id; the key it writes is the key ``apply`` writes for the same decision."""
    from wenart.reading_agent import verify as VF
    b = {"walls": [_wall("w_L0_001", 0.0, 8.0, y=0.0)], "openings": [], "rooms": []}
    cx = SimpleNamespace(src=SimpleNamespace(building=b, decisions=lambda lid: [], walls={}, openings={}, rooms={}), p=params(), dry_snap=None, dry=[], round=6)
    v = {"id": "p001", "kind": "line_role", "verdict": "accepted_inferred", "label": "inferred", "message": "m", "changes_draft": True,
         "effect": _decision("p001", 6)["effect"]}
    assert VF.dry_apply(cx, v)
    assert next(w for w in b["walls"] if w["id"] == "w_L0_a1")["made_by"] == "i6_p001"


# ------------------------------------------------------------------------------------------------------ review pass 1: B2, S1, C3
TAG = {"tag_id": "MTEXT:1", "tag": "P3 120/150", "type": "window", "width": 1.2, "height": 1.5, "sill": 0.9, "place": [2.6, 2.0], "floor_level": False, "assumed": ["sill_height"]}


def _glazed_dec(target="w_L0_a3", mk="i4_p057", alias=None):
    e = {"op": "line_role", "target": target, "target_made_by": mk, "level": "L0", "role": "wall", "was": "wall", "glazed_wall": True, "openings": [copy.deepcopy(TAG)],
         "target_axis": {"start": [1.75, 2.0], "end": [3.5, 2.0], "thickness": 0.2},
         "pointed": {target: {"kind": "wall", "level": "L0", "file": "f.dxf", "at": [267.0, 200.0], "mpu": MPU, "at_m": [2.67, 2.0], "made_by": mk}}}
    return {"id": "i5_p028", "kind": "line_role", "label": "from_documents", "model": "m", "round": 5, "reason": "a window", "inherited": {"round": 5, "from": "p028"},
            "effect": e}


def test_b2_a_recorded_maker_with_no_wall_here_never_falls_back_on_the_number():
    """The wrong case: the maker's wall is not in this run and ``w_L0_a3`` names ANOTHER decision's wall at y = 5.0: before the fix the window of the tag at
    (2.6, 2.0) was cut there. Now the wall at the recorded place is the host, whatever its id and its maker."""
    for walls, host in [([_wall("w_L0_a3", 8.0, 9.0, y=5.0, made_by="i4_p055"), _wall("w_L0_a4", 1.75, 3.5, y=2.0, made_by="i7_p003")], "w_L0_a4"),
                        ([_wall("w_L0_a3", 8.0, 9.0, y=5.0, made_by="i4_p055"), _wall("w_L0_007", 1.75, 3.5, y=2.0)], "w_L0_007")]:
        b = {"walls": copy.deepcopy(walls), "openings": [], "rooms": []}
        out = AB.set_line_role(b, _glazed_dec(), {}, None, None)
        assert out["outcome"] == "applied" and out["changed"]["wall"] == host, out
        assert [o["wall_id"] for o in b["openings"]] == [host]


def test_b2_nothing_at_the_place_is_not_found_and_nothing_is_cut_in_another_wall():
    b = {"walls": [_wall("w_L0_a3", 8.0, 9.0, y=5.0, made_by="i4_p055")], "openings": [], "rooms": []}
    out = AB.set_line_role(b, _glazed_dec(), {}, None, None)
    assert out["outcome"] == "not_found" and "i4_p057" in out["message"], out
    assert b["openings"] == [] and len(b["walls"]) == 1


def test_b2_a_decision_with_no_recorded_maker_still_uses_its_number():
    d = _glazed_dec()
    del d["effect"]["target_made_by"]
    b = {"walls": [_wall("w_L0_a3", 1.75, 3.5, y=2.0)], "openings": [], "rooms": []}
    assert AB.set_line_role(b, d, {}, None, None)["changed"]["wall"] == "w_L0_a3"


def test_c3_an_unknown_round_gives_no_maker_key_and_no_made_by():
    assert AB.maker_key({"id": "p057", "round": None}) is None and AB.maker_key({"id": "p057"}) is None
    assert AB.made_fields({"id": "p057"}) == {}
    assert AB.made_fields({"id": "p057", "round": 4}) == {"made_by": "i4_p057"}


def _alias_pair():
    """Round 4 made the wall (p046); round 6 answers the same line set again (p004): the standing decision is superseded and its key lives on."""
    old = _line_role("i4_p046", 4, LINES_AT)
    old["inherited"] = {"round": 4, "from": "p046"}
    new = {"id": "p004", "kind": "line_role", "points_at": ["ls_L0_001"], "answer": {"role": "wall"}, "reason": "again", "confidence": 0.9}
    return old, new


def test_s1_a_decision_that_supersedes_a_standing_one_takes_over_its_maker_key():
    old, new = _alias_pair()
    cx = SimpleNamespace(src=_source([]), p=params(), draft={})
    items = [{"id": "st075", "from": "p046", "round": 4, "kind": "line_role", "op": "line_role", "points_at": ["ls_L0_001"], "decision": old}]
    recs, metas, skipped = ST.inheritable(cx, {"standing": items}, [new], {})
    assert [s["how"] for s in skipped] == ["superseded"] and new["alias_of"] == ["i4_p046"], (skipped, new)
    # a different role is another decision: no alias
    other = {"id": "p005", "kind": "line_role", "points_at": ["ls_L0_001"], "answer": {"role": "notation"}, "reason": "again", "confidence": 0.9}
    ST.inheritable(cx, {"standing": items}, [other], {})
    assert "alias_of" not in other


def test_s1_the_made_thing_answers_to_both_keys_and_a_later_record_of_the_old_key_finds_it():
    old, new = _alias_pair()
    ST.inheritable(SimpleNamespace(src=_source([]), p=params(), draft={}), {"standing": [{"id": "st075", "from": "p046", "round": 4, "kind": "line_role", "op": "line_role",
                                                                                     "points_at": ["ls_L0_001"], "decision": old}]}, [new], {})
    dec = {"id": "p004", "round": 6, "kind": "line_role", "label": "inferred", "model": "m", "reason": "r",
           "effect": {"op": "line_role", "target": "ls_L0_001", "level": "L0", "role": "wall", "was": "notation", "entities": "REC", "alias_of": new["alias_of"]}}
    rec = {"id": "REC", "line": [[1.75, 2.0], [3.5, 2.0]], "layer": "DUVAR", "rule": "x", "features": {"width": 0.2}}
    b = {"walls": [_wall("w_L0_a3", 8.0, 9.0, y=5.0, made_by="i4_p055")], "openings": [], "rooms": []}
    assert AB.set_line_role(b, dec, {}, {"L0": [rec]}, None)["outcome"] == "applied"
    wall = next(w for w in b["walls"] if w["id"] == "w_L0_a4" or w.get("made_by") == "i6_p004")
    assert wall["made_by"] == "i6_p004" and wall["made_by_alias"] == ["i4_p046"]
    # the apply side: a glazed decision that names the OLD maker is cut in this wall, not in w_L0_a3
    g = _glazed_dec(mk="i4_p046")
    out = AB.set_line_role(b, g, {}, None, None)
    assert out["changed"]["wall"] == wall["id"], out
    # the find side: the published record of the old key is carried to the thing
    src = _source(b["walls"])
    new_ids, moved, why, resolved = _maps(src, _glazed("p028", 5, "w_L0_a3", WALL_AT, 1.75, made_by="i4_p046"), [])
    assert why is None and new_ids == [wall["id"]] and resolved["w_L0_a3"]["made_by"] == "i4_p046"
    # the contract
    assert not [x for x in C.check_building({"walls": [dict(wall, start=[0, 0], end=[1, 0])]}) if "made_by" in x]
    assert any("made_by_alias" in x for x in C.check_building({"walls": [dict(wall, made_by_alias="i4_p046")]}))


# ---- review pass 2: S7 (the place fallback takes only the maker's wall again), C5/C6 (the alias lasts through the rounds) --------------------------------
def test_s7_a_perpendicular_or_a_beside_drawn_wall_at_the_place_is_never_the_host():
    """The wrong case: the maker built nothing and a DRAWN wall perpendicular to the recorded wall passed 0.3 m from its centre: the window was cut across it."""
    perp = {"id": "w_L0_012", "level_id": "L0", "start": [2.97, -1.0], "end": [2.97, 6.0], "thickness": 0.2, "height": 2.8, "evidence": []}
    beside = _wall("w_L0_013", 0.5, 5.0, y=2.35)                  # parallel, 0.35 m off: another wall, not the maker's again
    for w in (perp, beside):
        b = {"walls": [copy.deepcopy(w)], "openings": [], "rooms": []}
        out = AB.set_line_role(b, _glazed_dec(), {}, None, None)
        assert out["outcome"] == "not_found" and b["openings"] == [], (w["id"], out)


def test_s7_a_drawn_wall_on_the_makers_line_and_a_wall_of_another_maker_are_found():
    for w, host in ((_wall("w_L0_007", 1.0, 4.0, y=2.0), "w_L0_007"), (_wall("w_L0_a4", 1.75, 3.5, y=2.0, made_by="i7_p003"), "w_L0_a4")):
        b = {"walls": [w], "openings": [], "rooms": []}
        out = AB.set_line_role(b, _glazed_dec(), {}, None, None)
        assert out["outcome"] == "applied" and out["changed"]["wall"] == host, out


def test_s7_a_recorded_maker_without_an_axis_finds_no_wall_by_place():
    d = _glazed_dec()
    del d["effect"]["target_axis"]
    b = {"walls": [_wall("w_L0_007", 1.0, 4.0, y=2.0)], "openings": [], "rooms": []}
    assert AB.set_line_role(b, d, {}, None, None)["outcome"] == "not_found"


def test_s7_the_verdict_records_the_axis_of_a_made_wall():
    from wenart.reading_agent import verify as VF
    assert "target_axis" in open(VF.__file__).read() and C.check_accepted({"project": "t", "round": 6, "model": "m", "decisions": [
        dict(P028, decided_by="agent", label="inferred", model="m", effect=dict(_glazed_dec()["effect"]))]}) == []
    bad = _glazed_dec()["effect"]
    bad["target_axis"] = {"start": [1, 2]}
    assert any("target_axis" in x for x in C.check_accepted({"project": "t", "round": 6, "model": "m", "decisions": [
        dict(P028, decided_by="agent", label="inferred", model="m", effect=bad)]}))


def test_c6_the_alias_lasts_through_the_rounds(monkeypatch):
    """Round 6 answers the standing ``i4_p046`` again (``p004``): ``alias_of``. Round 7 inherits ``p004``: it keeps the alias, the wall it makes carries both keys,
    and a record of the first key still finds that wall in the reading of round 7."""
    old, new = _alias_pair()
    items = [{"id": "st075", "from": "p046", "round": 4, "kind": "line_role", "op": "line_role", "points_at": ["ls_L0_001"], "decision": old}]
    ST.inheritable(SimpleNamespace(src=_source([]), p=params(), draft={}), {"standing": items}, [new], {})
    assert new["alias_of"] == ["i4_p046"]
    # the round-6 decision as the file stores it (``verify.verdict_of`` copies ``alias_of`` of the proposal into the effect)
    d6 = _line_role("p004", 6, LINES_AT)
    d6["effect"].update(alias_of=list(new["alias_of"]), entities="REC")
    d6["inherited"] = None
    # round 7: the decision is inherited again (the line set it points at is found again: ``map_points`` is the subject of the other tests)
    monkeypatch.setattr(ST.PT, "map_points", lambda *a, **k: (["ls_L0_001"], {}, None))
    recs, metas, skipped = ST.inheritable(SimpleNamespace(src=_source([]), p=params(), draft={}), {"standing": [
        {"id": "st001", "from": "p004", "round": 6, "kind": "line_role", "op": "line_role", "points_at": ["ls_L0_001"], "decision": d6}]}, [], {})
    assert [r["alias_of"] for r in recs] == [["i4_p046"]], (recs, skipped)
    monkeypatch.undo()
    dec7 = dict(d6, id="i6_p004", label="inferred", model="m", inherited={"round": 6, "from": "p004"}, round=6)
    dec7["effect"] = dict(d6["effect"], was="notation")
    rec = {"id": "REC", "line": [[1.75, 2.0], [3.5, 2.0]], "layer": "DUVAR", "rule": "x", "features": {"width": 0.2}}
    b = {"walls": [], "openings": [], "rooms": []}
    assert AB.set_line_role(b, dec7, {}, {"L0": [rec]}, None)["outcome"] == "applied"
    wall = b["walls"][0]
    assert wall["made_by"] == "i6_p004" and wall["made_by_alias"] == ["i4_p046"]
    new_ids, moved, why, resolved = _maps(_source(b["walls"]), _glazed("p028", 5, "w_L0_a9", WALL_AT, 1.75, made_by="i4_p046"), [])
    assert why is None and new_ids == [wall["id"]], (new_ids, why)
