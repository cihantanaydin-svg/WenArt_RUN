"""Round R10, cause 2 (12 Dec 2026): a ``line_role`` ``wall`` is confirmed only when a built wall stands on the line set.

Real13, round 6: ``i4_p054``, ``i4_p055``, ``i4_p060`` ... (``ls_L0_650``, ``ls_L0_652``, ``ls_L1_750`` ...) were "confirmed: is wall already: nothing to
change", but no wall stands on those line sets in the reading the pipeline builds. The role label the verifier read (``wall_chosen_layer``, the line
set's ``final_answer``) was written by the PINNED reading, in which the decision's own wall stands; the run that applies the file builds from the
reading without the decisions, where the line set is notation, and ``confirmed`` built nothing. The label is no wall: a wall of the reading that no
decision made, on the line, is. Otherwise the decision applies and changes the draft, and the message says what was read and what is built.
No pod, no model, no network.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from wenart.ingest import agent_build as AB
from wenart.reading_agent import params
from wenart.reading_agent import verify as VF
from wenart.reading_agent.source import Source

MPU = 0.01
LINE = [[0.7655, 2.5266], [0.7655, 2.7266]]            # a 0.2 m pier on the wall layer
REC_ID = "LINE:94E37B+LINE:982F97"


def _record(final_answer: str) -> dict:
    return {"kind": "wall_or_notation", "id": REC_ID, "layer": "DUVAR", "rule": "wall_chosen_layer", "rule_answer": "wall", "final_answer": final_answer,
            "decided_by": "rule", "level_id": "L0", "place": [0.7655, 2.6266], "line": LINE, "features": {"width": 0.2, "length": 0.2}}


def _wall(wid, made_by=None, start=(0.7655, 2.5266), end=(0.7655, 2.7266), thick=0.2):
    w = {"id": wid, "level_id": "L0", "start": list(start), "end": list(end), "thickness": thick, "height": 2.8, "status": "unverified", "evidence": []}
    if made_by:
        w["made_by"] = made_by
    return w


def _cx(walls, final_answer="wall"):
    b = {"project": {"id": "t"}, "levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "walls": walls, "rooms": [], "furniture": [], "openings": []}
    s = Source("t", b, {})
    fr = SimpleNamespace(file="f.dxf", metres_per_unit=MPU, region_id="r1", to_building=lambda p: (p[0] * MPU, p[1] * MPU),
                         to_dxf=lambda bp: (bp[0] / MPU, bp[1] / MPU))
    s.frame = lambda lid: fr
    s.decisions = lambda lid: [_record(final_answer)] if lid == "L0" else []
    s._line_sets = {}
    return VF.Ctx(s, {}, [], params())


def _verify(cx):
    return VF.v_line_role(cx, {"id": "p054", "kind": "line_role", "points_at": ["ls_L0_001"], "answer": {"role": "wall"}})


def test_a_role_label_of_wall_with_no_wall_standing_is_not_a_confirmation():
    """The wrong case: before the fix the verdict was "the reader says wall, the draft reads wall" and the effect said ``was: wall``: ``apply``
    confirmed it and built nothing."""
    verdict, msg, checks, effect, changes = _verify(_cx([_wall("w_L0_050", thick=0.2, start=(9.0, 9.0), end=(12.0, 9.0))]))
    assert verdict != VF.REJECTED and changes, msg
    assert effect["was"] != "wall" and effect["draft_role"] == "wall" and effect["built_wall"] is None
    assert "no built wall stands" in msg and "wall_chosen_layer" in msg, msg
    assert any(c["name"] == "a_built_wall_stands_there" and c["ok"] is False for c in checks)


def test_a_wall_of_the_reading_on_the_line_confirms_it():
    verdict, msg, checks, effect, changes = _verify(_cx([_wall("w_L0_050")]))
    assert verdict == VF.FROM_DOCUMENTS and not changes and effect["was"] == "wall" and effect["built_wall"] == "w_L0_050", (msg, effect)


def test_a_wall_a_decision_made_is_the_decisions_own_work_not_a_confirmation():
    """The pinned reading holds the wall this very decision built (``made_by``); the reading the file is applied to does not."""
    verdict, msg, checks, effect, changes = _verify(_cx([_wall("w_L0_a1", made_by="i4_p054")]))
    assert changes and effect["was"] != "wall" and effect["built_wall"] is None and "no built wall stands" in msg


def test_a_line_set_that_is_notation_in_the_draft_is_measured_as_before():
    verdict, msg, checks, effect, changes = _verify(_cx([], final_answer="notation"))
    assert changes and effect["was"] == "notation" and "draft_role" not in effect


def _glazed_cx(walls):
    cx = _cx(walls)
    cx.src.texts_in = lambda f, box, limit=0: [{"id": "TEXT:T1", "text": "P3 120/150", "at": [76.55, 261.0], "layer": "TAG", "height": 8.0}]
    return cx


def test_the_same_holds_for_a_glazed_wall():
    cx = _glazed_cx([])
    verdict, msg, checks, effect, changes = VF.v_line_role(cx, {"id": "p9", "kind": "line_role", "points_at": ["ls_L0_001"], "answer": {"role": "glazed_wall"}})
    assert effect["glazed_wall"] and effect["draft_role"] == "wall" and effect["was"] != "wall", (verdict, msg)
    verdict2, msg2, checks2, effect2, changes2 = VF.v_line_role(_glazed_cx([_wall("w_L0_050")]), {"id": "p9", "kind": "line_role", "points_at": ["ls_L0_001"],
                                                                                                   "answer": {"role": "glazed_wall"}})
    assert effect2["was"] == "wall" and effect2["built_wall"] == "w_L0_050"


# ---------------------------------------------------------------------------------------------------------------- apply
def _dec(**effect):
    e = {"op": "line_role", "target": "ls_L0_001", "level": "L0", "role": "wall", "was": "wall", "entities": REC_ID, "layer": "DUVAR"}
    e.update(effect)
    return {"id": "i4_p054", "kind": "line_role", "label": "from_documents", "model": "m", "round": 4, "reason": "a pier", "effect": e}


def test_apply_builds_a_wall_where_a_published_confirmation_stands_on_no_wall():
    """A published file of before the fix says ``was: wall`` for a line set; the run that applies it has no wall there: built, not confirmed."""
    b = {"walls": [_wall("w_L0_001", start=(9.0, 9.0), end=(12.0, 9.0))], "openings": [], "rooms": []}
    out = AB.set_line_role(b, _dec(), {}, {"L0": [_record("notation")]}, None)
    assert out["outcome"] == "applied" and out["changed"]["wall"] == "w_L0_a1", out
    made = next(w for w in b["walls"] if w["id"] == "w_L0_a1")
    assert made["made_by"] == "i4_p054" and made["start"] == [0.7655, 2.5266]
    assert AB.set_line_role(b, _dec(), {}, {"L0": [_record("notation")]}, None)["outcome"] == "confirmed", "now a wall stands there"


def test_apply_confirms_a_wall_that_stands_and_a_target_that_is_a_built_wall():
    b = {"walls": [_wall("w_L0_050")], "openings": [], "rooms": []}
    out = AB.set_line_role(b, _dec(), {}, {"L0": [_record("wall")]}, None)
    assert out["outcome"] == "confirmed" and out["changed"] == {"wall": "w_L0_050"}
    b2 = {"walls": [_wall("w_L0_050", start=(9.0, 9.0), end=(12.0, 9.0))], "openings": [], "rooms": []}
    on_wall = AB.set_line_role(b2, _dec(target="w_L0_050"), {}, {"L0": []}, None)
    assert on_wall["outcome"] == "confirmed" and len(b2["walls"]) == 1, "a decision on a built wall confirms that wall: it builds nothing"


def test_apply_with_no_record_of_the_pair_says_so_instead_of_confirming():
    b = {"walls": [], "openings": [], "rooms": []}
    out = AB.set_line_role(b, _dec(), {}, {"L0": []}, None)
    assert out["outcome"] == "recorded" and "not in this run" in out["message"] and b["walls"] == []


def test_the_contract_refuses_a_role_label_confirmed_with_no_wall():
    from wenart.schema import contracts as C
    d = {"id": "i4_p054", "kind": "line_role", "label": "inferred", "model": "m", "reason": "r", "message": "m", "round": 4, "decided_by": "agent",
         "effect": {"op": "line_role", "target": "ls_L0_001", "role": "wall", "was": "wall", "draft_role": "wall", "built_wall": None}}
    doc = {"project": "t", "round": 6, "model": "m", "decisions": [d]}
    assert any("draft_role" in x for x in C.check_accepted(doc))
    d["effect"]["was"] = "notation"
    assert C.check_accepted(doc) == []


# ---- review pass 1, B1: one measure (``agent_build.wall_stands_on``) for apply, verify and the dry run ------------------------------------------------

PIER_REC = {"id": "LINE:94E37B+LINE:982F97+LINE:982F99", "line": [[0.7655, 2.5266], [0.7655, 2.7266]], "layer": "DUVAR", "rule": "wall_chosen_layer",
            "features": {"width": 0.45}}


def _pier_dec():
    return {"id": "i4_p054", "kind": "line_role", "label": "inferred", "model": "m", "round": 4, "reason": "the south pier", "inherited": {"round": 4, "from": "p054"},
            "effect": {"op": "line_role", "target": "ls_L0_650", "level": "L0", "role": "wall", "was": "wall", "entities": PIER_REC["id"], "layer": "DUVAR"}}


def _long_wall(thick=0.2):
    return _wall("w_L0_a1", made_by="i4_p053", start=(0.6405, 2.7266), end=(0.6405, 6.0766), thick=thick)


def test_a_pier_beyond_the_end_of_a_wall_is_built_not_confirmed():
    """B1, the wrong case: the 0.45 m pier (0.2 m long) lies BEYOND the end of the 0.2 m wall next to it; the clamped distance of ``_along`` counted every
    point within the pad of the wall's end, so apply said "w_L0_a1 stands on ls_L0_650 already" and built nothing."""
    b = {"walls": [_long_wall()], "openings": [], "rooms": []}
    out = AB.set_line_role(b, _pier_dec(), {}, {"L0": [PIER_REC]}, None)
    assert out["outcome"] == "applied", out
    assert len(b["walls"]) == 2 and b["walls"][1]["start"] == [0.7655, 2.5266]
    m = AB.wall_stands_on(_long_wall(), PIER_REC["line"], 0.45)
    assert m["inside"] < 0.2 and m["overlap_m"] < 0.02 and not m["stands"], m


def test_a_pier_wider_than_the_wall_it_sits_on_is_built():
    """B1: a 0.45 m pier along a 0.2 m wall (inside its span, on its axis) is not covered by the wall: the cross-section is wider than the wall plus the pad."""
    wall = _wall("w_L0_a1", made_by="i4_p053", start=(0.7655, 2.0), end=(0.7655, 6.0), thick=0.2)
    m = AB.wall_stands_on(wall, PIER_REC["line"], 0.45)
    assert m["inside"] == 1.0 and not m["wide"] and not m["stands"], m
    b = {"walls": [wall], "openings": [], "rooms": []}
    assert AB.set_line_role(b, _pier_dec(), {}, {"L0": [PIER_REC]}, None)["outcome"] == "applied"


def test_a_wall_along_the_line_inside_its_span_still_stands_on_it():
    """B1, as before: the line along the wall, inside its ends, within its band, is confirmed."""
    m = AB.wall_stands_on(_wall("w", start=(0.0, 0.0), end=(0.0, 3.0), thick=0.25), [[0.02, 0.5], [0.02, 2.5]], 0.25)
    assert m["stands"] and m["inside"] == 1.0 and m["overlap_m"] == 2.0, m


def test_verify_and_apply_agree_on_the_pier():
    """B1: the verdict (``built_wall_on``) and the apply (``set_line_role``) measure with the same function; a wall beyond the pier's end is no stand."""
    cx = _cx([_wall("w_L0_050", start=(0.7655, 2.7266), end=(0.7655, 6.0766), thick=0.2)])
    cx.src.decisions = lambda lid: [dict(_record("wall"), features={"width": 0.45})] if lid == "L0" else []
    assert VF.built_wall_on(cx, SimpleNamespace(data={"line": LINE, "entity": REC_ID}), "L0") is None
