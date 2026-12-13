"""Round R7 (12 Dec 2026): the causes the reasoning reader of round 5 could not express (phase 2 of ``docs/roadmap_structure.md``).

One section per cause of ``docs/progress.md`` "Round R7"; each test has the wrong case that failed on the code of round R6.
The plans are generated here (a box of wall centre lines with the exact defect), not read from a project.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

import test_roundR4_reading_agent_20261210 as R4


def _building(pts, thick=0.2, lid="L0"):
    return {"levels": [{"id": lid, "order": 0, "elevation": 0.0}], "rooms": [], "openings": [], "level_marks": [], "documents": [], "furniture": [],
            "walls": [{"id": f"w{k}", "level_id": lid, "start": list(a), "end": list(b), "thickness": thick} for k, (a, b) in enumerate(pts)]}


# ------------------------------------------------------------------------------------------------------ cause 1: the face closer
def test_cause1a_a_wall_end_one_mm_off_the_line_it_belongs_to_closes_the_face_the_old_code_called_it_joined():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    p = VF.params()
    # the east wall starts 0.9 mm above the south wall's end: the old tolerance (1 mm) took the two for joined, the polygonizer sees no contact
    b = _building([((0, 0), (5, 0)), ((5.0, 0.0009), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0))])
    ring, area, why = AB.room_face(b, "L0", (2.5, 2.5), 6.0, 35.0, p)
    assert ring is not None and area == pytest.approx(4.8 * 4.8, abs=0.05), why
    info = {}
    AB.room_face(b, "L0", (2.5, 2.5), 6.0, 35.0, p, info=info)
    assert info["hair_bridges"] >= 1 and info["snap_m"] == 0.003


def test_cause1a_the_snap_tolerance_is_a_few_mm_scale_aware_and_never_a_hand():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import params

    p = params()
    assert AB.snap_tol_m(p) == 0.003, "no scale: the named floor"
    assert AB.snap_tol_m(p, 0.001) == 0.003, "a drawing in mm: two of its units are below the floor"
    assert AB.snap_tol_m(p, 0.01) == 0.01 and AB.snap_tol_m(p, 1.0) == 0.01, "cm and m drawings: capped at room_face_snap_max_m"
    # two lines 5 cm apart are not one line: the snap does not join them (the jog rule does, and only along a free end)
    lines = [((0, 0), (5, 0)), ((5.0, 0.05), (5, 5))]
    assert AB.snap_gaps(lines, 0.0, touch=0.003) == [], "reach 0 and a 5 cm offset: no snap, no ray"


def test_cause1b_a_duplicate_drawn_line_never_blocks_a_bridge_and_is_recorded_once():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    p = VF.params()
    # the north wall stops 0.3 m short of the east wall; its drawn line is drawn again on top of it (and 0.6 mm off)
    b = _building([((0, 0), (5, 0)), ((5, 0), (5, 5)), ((0, 5), (4.7, 5)), ((0, 0), (0, 5))])
    dup = [((0.0, 5.0006), (4.7, 5.0006)), ((0.0, 5.0), (4.7, 5.0))]
    ring, area, why = AB.room_face(b, "L0", (2.5, 2.5), 6.0, 35.0, p, extra_lines=dup)
    assert ring is not None and area == pytest.approx(4.8 * 4.8, abs=0.05), why
    info = {}
    AB.room_face(b, "L0", (2.5, 2.5), 6.0, 35.0, p, extra_lines=dup, info=info)
    assert len(info["duplicates"]) == 1 and len(info["duplicates"][0]["duplicates"]) == 2, info
    assert info["duplicates"][0]["line"] == [[0.0, 5.0], [4.7, 5.0]], "recorded once: the built wall's line is the one that is kept"
    # the wrong case: with the duplicates left in, each is the 'other line' that joins the end of the other: nothing bridges the 0.3 m
    lines = [((0, 0), (0, 5))] + [((0, 5), (4.7, 5))] + dup + [((5, 0), (5, 5)), ((0, 0), (5, 0))]
    assert not [x for x in AB.snap_gaps(lines, 0.5, touch=0.003) if x[1][0] > 4.9], "the ends count as joined to their own twin: nothing reaches the east wall"
    keep, dups = AB.dedupe_lines(lines, 0.003, [0] + [0] + [1, 1] + [0, 0])
    assert dups and set(dups[0]["dropped"]) == {2, 3}


def test_cause1b_a_built_wall_is_never_the_duplicate_of_a_longer_drawn_line():
    from wenart.ingest import agent_build as AB

    lines = [((1.0, 0.0), (3.0, 0.0)), ((0.0, 0.0), (5.0, 0.0))]
    keep, dups = AB.dedupe_lines(lines, 0.003, [0, 1])
    assert keep == [0, 1] and dups == [], "the shorter built wall and the longer drawn line are both kept: the second is the wall's extension"
    keep, dups = AB.dedupe_lines(lines, 0.003, [1, 1])
    assert keep == [1] and dups == [{"kept": 1, "dropped": [0]}]


def test_cause1_the_verdict_carries_the_face_record_and_the_apply_writes_it_into_the_rooms_evidence():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as C

    b = _building([((0, 0), (5, 0)), ((5, 0), (5, 5)), ((0, 5), (4.7, 5)), ((0, 0), (0, 5))])
    cx = R4._cx_file(b)
    cx.src._decisions["L0"] = [{"id": "LINE:9", "kind": "wall_or_notation", "layer": "A-WALL", "line": [[0.0, 5.0006], [4.7, 5.0006]]},
                               {"id": "LINE:10", "kind": "wall_or_notation", "layer": "A-WALL", "line": [[0.0, 5.0], [4.7, 5.0]]}]
    v = VF.verify_all(cx, [R4.ROOM])[0]
    assert v["verdict"] == VF.INFERRED, v["message"]
    face = v["effect"]["face"]
    assert face["snap_m"] == 0.003 and face["duplicates"] and "duplicate drawn line(s) recorded once" in v["message"], v["message"]
    dec = {"id": "pr", "kind": "room_add", "label": v["label"], "reason": "the salon", "message": v["message"], "effect": v["effect"], "model": "m", "round": 1,
           "confidence": 0.8, "decided_by": "agent"}
    doc = {"project": "p", "round": 1, "model": "m", "decisions": [dict(dec)]}
    assert C.check_accepted(doc) == [], C.check_accepted(doc)
    bad = dict(dec, effect=dict(v["effect"], face={"snap_m": "3 mm", "duplicates": [{"line": [[0, 0], [1, 0]], "duplicates": []}]}))
    assert any("effect.face" in x for x in C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [bad]}))
    out = AB.add_room(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied", out
    room = [r for r in b["rooms"] if r["id"].startswith("r_L0_a")][0]
    assert "recorded once" in room["evidence"][0]["note"] and "[[0.0, 5.0], [4.7, 5.0]]" in room["evidence"][0]["note"]


def test_cause1_the_thresholds_are_named_in_the_defaults_and_in_the_builtin_set():
    from wenart.reading_agent import BUILTIN, params

    p = params()
    for k in ("room_face_snap_m", "room_face_snap_units", "room_face_snap_max_m", "room_face_jog_m", "room_face_duplicates_max", "wall_extend_min_m"):
        assert k in BUILTIN and p[k] == BUILTIN[k], k
    assert BUILTIN["room_face_snap_m"] <= 0.005, "a few mm"


def test_cause1_a_jog_between_two_wall_runs_a_few_cm_apart_is_bridged_a_gap_of_a_door_is_not():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    p = VF.params()
    # the south wall is two runs 3 cm apart (ends coincide in x): the axis of one never meets the other
    jog = _building([((0, 0.03), (2.5, 0.03)), ((2.5, 0.0), (5, 0.0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0.03))])
    ring, area, why = AB.room_face(jog, "L0", (2.5, 2.5), 6.0, 35.0, p)
    assert ring is not None, why
    door = _building([((0, 0), (2.0, 0)), ((3.0, 0), (5, 0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0))])
    ring, area, why = AB.room_face(door, "L0", (2.5, 2.5), 6.0, 35.0, p)
    assert ring is None and "no closed face" in why, "a gap of a door's width is a door, not a crack"


# ------------------------------------------------------------------------------------------------------ cause 1c: a wall extension
def _short_north(end=4.2):
    """A box whose north wall is built only to x = ``end``; the drawn line of the north wall runs to x = 5."""
    return _building([((0, 0), (5, 0)), ((5, 0), (5, 5)), ((0, 5), (end, 5)), ((0, 0), (0, 5))])


def _ext_cx(building, layer="A-WALL", role="notation"):
    from wenart.reading_agent import source as SR

    cx = R4._cx_file(building)
    cx.src._decisions["L0"] = [{"id": "LINE:5", "kind": "wall_or_notation", "layer": layer, "line": [[0.0, 5.0], [5.0, 5.0]], "features": {"width": 0.2}}]
    t = SR.Thing(id="ls_L0_001", kind="line_set", level="L0", file="f.dxf", mpu=1.0, box=(0.0, 5.0, 5.0, 5.0), points=[(0.0, 5.0), (5.0, 5.0)],
                 bpoints=[(0.0, 5.0), (5.0, 5.0)], data={"id": "ls_L0_001", "entity": "LINE:5", "layer": layer, "role": role, "level": "L0"})
    inner = cx.thing
    cx.thing = lambda ref, *kinds: t if ref == "ls_L0_001" else inner(ref, *kinds)
    return cx


EXT = {"id": "pe", "kind": "line_role", "points_at": ["ls_L0_001"], "answer": {"role": "wall_extension"}, "reason": "the north wall is built short of its line", "confidence": 0.8}


def test_cause1c_a_wall_on_a_line_that_runs_on_past_it_asks_an_extension_not_nothing():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import params

    p = params()
    w = {"start": [0, 5], "end": [4.5, 5], "thickness": 0.2}
    assert AB.wall_extension(w, [(0, 5), (5, 5)], p) == {"start_m": 0.0, "end_m": 0.5, "overlap_m": 4.5}
    assert AB.wall_extension(w, [(-0.4, 5.001), (5, 5.001)], p) == {"start_m": 0.4, "end_m": 0.5, "overlap_m": 4.5}, "1 mm off the axis: still the same line"
    assert AB.wall_extension(w, [(0, 5), (4.53, 5)], p) is None, "3 cm past the end is the same end (under wall_extend_min_m)"
    assert AB.wall_extension(w, [(0, 5), (4.5, 5)], p) is None, "it reaches the line's ends already"
    assert AB.wall_extension(w, [(0, 5.4), (5, 5.4)], p) is None, "40 cm beside the wall is another line"
    assert AB.wall_extension(w, [(3.9, 5), (9, 5)], p) is None, "the wall lies on only 0.6 m of it: not mostly on it"
    assert AB.wall_extension(w, [(4.0, 5), (4.0, 9)], p) is None, "a perpendicular line is no extension"


def test_cause1c_the_reader_names_the_role_verify_measures_it_apply_moves_the_wall_end_and_records_it():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import schemas as SC
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as C

    assert "wall_extension" in SC.LINE_ROLES and "wall_extension" in SC.FORMAT_MD, "packet.md lists it"
    b = _short_north()
    cx = _ext_cx(b)
    v = VF.verify_all(cx, [EXT])[0]
    assert v["verdict"] == VF.FROM_DOCUMENTS and v["changes_draft"], v["message"]
    e = v["effect"]
    assert e["wall"] == "w2" and e["extend"] == {"start_m": 0.0, "end_m": 0.7} and e["role"] == "wall_extension" and e["line"] == [[0.0, 5.0], [5.0, 5.0]]
    dec = {"id": "pe", "kind": "line_role", "label": v["label"], "reason": "the north wall is built short", "message": v["message"], "effect": e, "model": "m", "round": 1,
           "confidence": 0.8, "decided_by": "agent"}
    assert C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [dict(dec)]}) == []
    out = AB.set_line_role(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied" and out["changed"]["after"] == [[0.0, 5.0], [4.9, 5.0]], out
    w = next(x for x in b["walls"] if x["id"] == "w2")
    assert w["end"] == [4.9, 5.0] and w["start"] == [0.0, 5.0], "it stops at the near face of the east wall (x 4.9), it does not enter it"
    adj = w["adjusted_by_ai"]
    assert adj["rule"] == "reading_agent_wall_extension" and adj["changed"]["before"] == [[0, 5], [4.2, 5]] and adj["changed"]["extended"]["end_m"] == 0.7
    assert w["evidence"][-1]["rule"] == "reading_agent_wall_extension" and "extended to it" in w["evidence"][-1]["note"]
    again = AB.set_line_role(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})
    assert again["outcome"] == "confirmed", "the second time the wall reaches the line already"


def test_cause1c_a_wall_proposed_on_a_line_a_built_wall_lies_on_extends_it_where_the_old_code_counted_it_built():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    b = _short_north()
    cx = _ext_cx(b)
    plain = dict(EXT, id="pw", answer={"role": "wall"})
    v = VF.verify_all(cx, [plain])[0]
    assert v["verdict"] != VF.REJECTED and v["effect"].get("wall") == "w2" and v["effect"]["extend"]["end_m"] == 0.7, v["message"]
    dec = {"id": "pw", "kind": "line_role", "label": v["label"], "reason": "r", "message": v["message"], "effect": v["effect"], "model": "m", "round": 1, "confidence": 0.8}
    out = AB.set_line_role(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied" and "extended" in out["message"], out        # the code of round R6 answered: confirmed, w2 stands on it already
    assert next(x for x in b["walls"] if x["id"] == "w2")["end"] == [4.9, 5.0]
    assert len([x for x in b["walls"] if x["level_id"] == "L0"]) == 4, "no second wall beside the first"


def test_cause1c_the_extension_is_refused_where_it_would_cut_a_room_or_no_wall_lies_on_the_line_or_the_layer_is_text():
    from wenart.reading_agent import verify as VF

    b = _short_north()
    b["rooms"] = [{"id": "r1", "level_id": "L0", "label": "Hall", "polygon": [[3.9, 4.0], [5.2, 4.0], [5.2, 5.4], [3.9, 5.4]]}]
    v = VF.verify_all(_ext_cx(b), [EXT])[0]
    assert v["verdict"] == VF.REJECTED and "cut a room" in v["message"], v["message"]
    none = VF.verify_all(_ext_cx(_building([((0, 0), (5, 0)), ((5, 0), (5, 5)), ((0, 0), (0, 5))])), [EXT])[0]
    assert none["verdict"] == VF.REJECTED and "no built wall" in none["message"], none["message"]
    txt = VF.verify_all(_ext_cx(_short_north(), layer="TEXT"), [EXT])[0]
    assert txt["verdict"] == VF.REJECTED and "layer" in txt["message"], txt["message"]


def test_cause1c_the_contract_refuses_a_malformed_extension_and_the_order_builds_it_with_the_walls():
    from wenart.reading_agent import order as OD
    from wenart.schema import contracts as C

    d = {"id": "pe", "kind": "line_role", "label": "inferred", "reason": "r", "message": "m", "model": "m", "round": 1, "decided_by": "agent",
         "effect": {"op": "line_role", "target": "ls_L0_001", "role": "wall_extension", "wall": "w2", "extend": {"start_m": 0.0, "end_m": 1.0},
                    "line": [[0, 5], [5, 5]]}}
    doc = {"project": "p", "round": 1, "model": "m", "decisions": [d]}
    assert C.check_accepted(doc) == []
    for k, v in (("wall", ""), ("extend", {"start_m": 0.0, "end_m": 0.0}), ("extend", {"start_m": -1, "end_m": 1}), ("line", [[0, 5]])):
        bad = dict(d, effect=dict(d["effect"], **{k: v}))
        assert [x for x in C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [bad]}) if "effect." in x], (k, v)
    assert OD.tier_of_effect(d["effect"]) == 1 and OD.tier_of_rec(EXT) == 1, "the wall is extended before the room that rests on it is measured"


def test_cause1c_the_extension_stops_at_what_stands_there_a_wall_on_the_axis_or_an_opening():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import params

    p = params()
    w = {"id": "a", "start": [0, 5], "end": [4.0, 5], "thickness": 0.2, "level_id": "L0"}
    other = {"id": "b", "start": [4.4, 5], "end": [5.0, 5], "thickness": 0.2, "level_id": "L0"}
    assert AB.wall_extension(w, [(0, 5), (5, 5)], p, [w, other])["end_m"] == pytest.approx(0.4), "up to the next run: a gap under a door's width, the two runs meet"
    door = {"center": [4.5, 5.0], "width": 0.9}
    assert AB.wall_extension(w, [(0, 5), (5, 5)], p, [w], [door]) is None, "a door's near edge is 0.05 m from the end: under the minimum, nothing"
    far = {"center": [4.9, 5.0], "width": 0.5}
    assert AB.wall_extension(w, [(0, 5), (5, 5)], p, [w], [far])["end_m"] == pytest.approx(0.65), "a line drawn across a window stops at its near edge"
    twin = dict(w, id="c")
    assert AB.wall_extension(w, [(0, 5), (5, 5)], p, [w, twin])["end_m"] == pytest.approx(1.0), "a duplicate record of the same wall stops nothing"


# ------------------------------------------------------------------------------------------------------ cause 2: a frame line is no wall
def _frame_cx(frame_layer="A-DOOR", pair=True, tags=(), walls_built=True, frame_at=5.1):
    """The north wall is missing from the reading (or built); the drawing has its wall pair on a wall layer (centre line y = 5, 0.2 m wide) and, 0.1 m
    beside it, a door or window FRAME line on ``frame_layer``; ``tags``: drawn size texts ``(text, (x, y))``."""
    from wenart.reading_agent import source as SR

    b = R4._open_box() if not walls_built else _building([((0, 0), (5, 0)), ((5, 0), (5, 5)), ((0, 5), (5, 5)), ((0, 0), (0, 5))])
    cx = R4._cx_file(b)
    recs = [{"id": "LINE:7", "kind": "wall_or_notation", "layer": frame_layer, "line": [[1.0, frame_at], [3.0, frame_at]], "features": {"width": 0.0}}]
    if pair:
        recs.append({"id": "LINE:5+LINE:6", "kind": "wall_or_notation", "layer": "A-WALL", "line": [[0.0, 5.0], [5.0, 5.0]], "features": {"width": 0.2}})
    cx.src._decisions["L0"] = recs
    rows = [{"id": f"TEXT:{i}", "text": txt, "at": list(at), "layer": "TAGS", "height": 0.15} for i, (txt, at) in enumerate(tags)]
    cx.src.texts_in = lambda file, box, limit=200: rows
    cx.src.to_building = lambda lvl, pt: tuple(pt)
    t = SR.Thing(id="ls_L0_001", kind="line_set", level="L0", file="f.dxf", mpu=1.0, box=(1.0, frame_at, 3.0, frame_at), points=[(1.0, frame_at), (3.0, frame_at)],
                 bpoints=[(1.0, frame_at), (3.0, frame_at)], data={"id": "ls_L0_001", "entity": "LINE:7", "layer": frame_layer, "role": "notation", "level": "L0"})
    inner = cx.thing
    cx.thing = lambda ref, *kinds: t if ref == "ls_L0_001" else inner(ref, *kinds)
    return cx, b


FRAME_WALL = {"id": "pf", "kind": "line_role", "points_at": ["ls_L0_001"], "answer": {"role": "wall"}, "reason": "the north wall", "confidence": 0.8}


def test_cause2_a_wall_answered_on_a_door_frame_line_is_built_on_the_wall_pair_beside_it_the_frame_is_evidence():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as C

    cx, b = _frame_cx("A-DOOR", walls_built=False)
    v = VF.verify_all(cx, [FRAME_WALL])[0]
    assert v["verdict"] != VF.REJECTED, v["message"]
    e = v["effect"]
    assert e["line"] == [[0.0, 5.0], [5.0, 5.0]] and e["entities"] == "LINE:5+LINE:6" and e["layer"] == "A-WALL" and e["width"] == 0.2, e
    assert e["frame"]["layer"] == "A-DOOR" and e["frame"]["role"] == "door" and e["frame"]["line"] == [[1.0, 5.1], [3.0, 5.1]], "the frame line is the evidence"
    assert "the wall is the drawn pair" in v["message"]
    dec = {"id": "pf", "kind": "line_role", "label": v["label"], "reason": "the north wall", "message": v["message"], "effect": e, "model": "m", "round": 1, "confidence": 0.8,
           "decided_by": "agent"}
    assert C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [dict(dec)]}) == []
    bad = dict(dec, effect=dict(e, frame={"layer": "A-DOOR", "role": "stair", "line": [[1, 5]]}))
    assert len([x for x in C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [bad]}) if "effect.frame" in x]) == 2
    out = AB.set_line_role(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied", out
    w = [x for x in b["walls"] if x["id"].startswith("w_L0_a")][0]
    assert w["start"] == [0.0, 5.0] and w["end"] == [5.0, 5.0], "built on the wall's centre line, not on the frame line at y 5.1 / x 1 to 3"
    assert w["evidence"][0]["frame"]["layer"] == "A-DOOR" and "is the frame, kept as evidence, not the wall" in w["evidence"][0]["note"]


def test_cause2_a_frame_line_with_no_wall_pair_beside_it_stays_the_wall_as_before_and_says_so_a_glazed_wall_keeps_the_line():
    from wenart.reading_agent import verify as VF

    cx, _ = _frame_cx("A-DOOR", pair=False, walls_built=False)
    v = VF.verify_all(cx, [FRAME_WALL])[0]
    assert v["verdict"] == VF.INFERRED and "frame line, no wall pair within 0.5 m; built on the line" in v["message"], v["message"]
    assert v["effect"]["frame_unpaired"] is True and v["effect"]["frame"]["layer"] == "A-DOOR" and "resolved_to" not in v["effect"], v["effect"]
    cx, _ = _frame_cx("A-GLAZ", pair=False, walls_built=False, tags=[("P6 120/150", (1.6, 5.1))])
    g = VF.verify_all(cx, [dict(FRAME_WALL, id="pg", answer={"role": "glazed_wall"})])[0]
    assert g["verdict"] != VF.REJECTED and g["effect"]["glazed_wall"] and "frame" not in g["effect"], g["message"]
    assert g["effect"]["openings"][0]["tag"] == "P6 120/150"


def test_cause2_a_glazed_wall_beside_a_wall_pair_stands_on_the_pair_and_its_openings_are_the_tags():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    cx, b = _frame_cx("A-GLAZ", walls_built=False, tags=[("P6 120/150", (1.6, 5.15))])
    g = VF.verify_all(cx, [dict(FRAME_WALL, id="pg", answer={"role": "glazed_wall"})])[0]
    assert g["verdict"] != VF.REJECTED, g["message"]
    assert g["effect"]["line"] == [[0.0, 5.0], [5.0, 5.0]] and g["effect"]["frame"]["role"] == "window"
    dec = {"id": "pg", "kind": "line_role", "label": g["label"], "reason": "r", "message": g["message"], "effect": g["effect"], "model": "m", "round": 1, "confidence": 0.8}
    out = AB.set_line_role(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied" and len(out["changed"]["openings"]) == 1, out
    wall = [x for x in b["walls"] if x["id"].startswith("w_L0_a")][0]
    assert wall["end"] == [5.0, 5.0] and wall["start"] == [0.0, 5.0]


def test_cause2_a_decision_made_before_the_rule_is_resolved_the_same_way_when_it_is_applied():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    cx, b = _frame_cx("A-DOOR", walls_built=False)
    old = {"id": "pf", "kind": "line_role", "label": "inferred", "reason": "r", "message": "m", "model": "m", "round": 1, "confidence": 0.8,
           "effect": {"op": "line_role", "target": "ls_L0_001", "level": "L0", "role": "wall", "was": "notation", "entities": "LINE:7", "layer": "A-DOOR"}}
    out = AB.set_line_role(b, old, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied", out
    assert [x for x in b["walls"] if x["id"].startswith("w_L0_a")][0]["end"] == [5.0, 5.0]
    cx2, b2 = _frame_cx("A-DOOR", pair=False, walls_built=False)
    out2 = AB.set_line_role(b2, old, VF.params(), {"L0": cx2.src.decisions("L0")})
    assert out2["outcome"] == "applied", out2
    assert [x for x in b2["walls"] if x["id"].startswith("w_L0_a")][0]["start"][1] == 5.1, "with no pair beside it the line itself stays the wall (as before)"
    glazed = dict(old, effect=dict(old["effect"], glazed_wall=True))
    cx3, b3 = _frame_cx("A-DOOR", pair=False, walls_built=False)
    assert AB.set_line_role(b3, glazed, VF.params(), {"L0": cx3.src.decisions("L0")})["outcome"] == "applied", "a glazed wall may stand on its own line"


def test_cause2_a_size_tag_beside_a_drawn_window_line_with_no_opening_gets_the_opening_inferred_with_the_tag_as_evidence():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as C

    ADD = {"id": "po", "kind": "opening_add", "points_at": ["ls_L0_001"], "answer": {"type": "window"}, "reason": "the tag 120/150 stands on the window line", "confidence": 0.8}
    cx, b = _frame_cx("A-GLAZ", walls_built=True, tags=[("P6 120/150", (1.6, 5.05))])
    v = VF.verify_all(cx, [ADD])[0]
    assert v["verdict"] == VF.INFERRED and v["changes_draft"], v["message"]
    e = v["effect"]
    assert e["wall"] == "w2" and [(o["type"], o["width"], o["height"], o["tag"]) for o in e["openings"]] == [("window", 1.2, 1.5, "P6 120/150")], e
    dec = {"id": "po", "kind": "opening_add", "label": v["label"], "reason": "r", "message": v["message"], "effect": e, "model": "m", "round": 1, "confidence": 0.8,
           "decided_by": "agent"}
    assert C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [dict(dec)]}) == []
    assert any("effect.openings" in x for x in C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [dict(dec, effect=dict(e, openings=[]))]}))
    out = AB.add_opening(b, dec, VF.params())
    assert out["outcome"] == "applied", out
    o = [x for x in b["openings"] if x["id"].startswith("o_L0_a")][0]
    assert o["type"] == "window" and o["wall_id"] == "w2" and o["inferred"] and o["size_tag"]["text"] == "P6 120/150"
    assert o["evidence"][0]["rule"] == "reading_agent_frame_tag" and o["evidence"][0]["entity"] == "TEXT:0" and "P6 120/150" in o["evidence"][0]["note"]
    assert AB.add_opening(b, dec, VF.params())["outcome"] == "confirmed", "the second time an opening stands at the tag"
    again = VF.verify_all(_frame_cx("A-GLAZ", walls_built=True, tags=[("P6 120/150", (1.6, 5.05))])[0], [ADD])[0]
    assert again["verdict"] == VF.INFERRED


def test_cause2_the_tag_rule_refuses_a_tag_far_from_the_line_a_line_on_no_frame_layer_a_missing_wall_and_a_tag_of_the_other_type():
    from wenart.reading_agent import verify as VF

    ADD = {"id": "po", "kind": "opening_add", "points_at": ["ls_L0_001"], "answer": {"type": "window"}, "reason": "r", "confidence": 0.8}
    far = VF.verify_all(_frame_cx("A-GLAZ", tags=[("P6 120/150", (1.6, 5.9))])[0], [ADD])[0]
    assert far["verdict"] == VF.REJECTED and "no size tag within" in far["message"], far["message"]
    wall_layer = VF.verify_all(_frame_cx("A-WALL", tags=[("P6 120/150", (1.6, 5.05))])[0], [ADD])[0]
    assert wall_layer["verdict"] == VF.REJECTED and "not a door or window layer" in wall_layer["message"], wall_layer["message"]
    nowall = VF.verify_all(_frame_cx("A-GLAZ", walls_built=False, tags=[("P6 120/150", (1.6, 5.05))])[0], [ADD])[0]
    assert nowall["verdict"] != VF.REJECTED or "no built wall" in nowall["message"]
    other = VF.verify_all(_frame_cx("A-GLAZ", tags=[("K1 100/220", (1.6, 5.05))])[0], [ADD])[0]
    assert other["verdict"] == VF.REJECTED and "says a door" in other["message"], other["message"]


def test_cause2_the_thresholds_are_named_in_the_defaults_and_in_the_builtin_set():
    from wenart.reading_agent import BUILTIN, params

    p = params()
    for k in ("frame_wall_reach_m", "frame_tag_reach_m"):
        assert k in BUILTIN and p[k] == BUILTIN[k], k


# ------------------------------------------------------------------------------------------------------ cause 3: a room_add box on an unlabelled strip
def _strip_cx(lines=None, layer="A-RAIL", box=(1.2, -1.0, 3.8, -0.2)):
    """A closed 5 x 5 m building (its south wall is the facade, y = 0) and an UNLABELLED strip drawn outside it: x 1 to 4, y -1.2 to 0, three drawn
    lines (west, south, east) on ``layer``, no wall layer. ``box``: the pixel box the reader points at (building metres = drawing units)."""
    from wenart.reading_agent import source as SR

    b = _building([((0, 0), (5, 0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0))])
    cx = R4._cx_file(b)
    segs = lines if lines is not None else [((1.0, 0.0), (1.0, -1.2)), ((1.0, -1.2), (4.0, -1.2)), ((4.0, -1.2), (4.0, 0.0))]
    ents = []
    for k, sg in enumerate(segs):
        e = SimpleNamespace(dxf=SimpleNamespace(layer=layer, handle=f"B{k}"), segs=[sg])
        e.dxftype = lambda: "LINE"
        ents.append(e)
    cx.src.entities_in = lambda file, bx: ents
    cx.src.segments_of = lambda e, level: list(e.segs)
    cx.src._decisions["L0"] = []                       # the wall reader recorded no drawn pair: the strip's lines are no wall
    cx.src.texts_in = lambda file, bx, limit=200: []
    t = SR.Thing(id="image:plan:1,1,2,2", kind="image_box", level="L0", file="f.dxf", mpu=1.0, box=box,
                 bpoints=[(box[0], box[1]), (box[2], box[3])])
    return cx, t, b


def _strip_rec(t, rtype="balcony"):
    return {"id": "pb", "kind": "room_add", "points_at": [t.id], "answer": {"type": rtype}, "reason": "an unlabelled balcony", "confidence": 0.8}


def test_cause3_an_unlabelled_strip_closed_by_three_drawn_lines_and_the_facade_is_a_balcony_inferred_with_the_box_as_evidence():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    cx, t, b = _strip_cx()
    verdict, msg, checks, effect, changes = VF.v_room_add_box(cx, _strip_rec(t), t)
    assert verdict == VF.INFERRED, msg
    assert 3.2 < effect["area_m2"] < 3.4 and effect["type"] == "balcony" and effect["label_inferred"], effect
    s = effect["strip"]
    assert sorted(s["strokes"]) == ["LINE:B0", "LINE:B1", "LINE:B2"] and s["layers"] == ["A-RAIL"] and s["facade_m"] >= 2.9, s
    dec = {"id": "pb", "model": "m", "round": 6, "label": "inferred", "reason": "an unlabelled balcony", "effect": dict(effect, evidence_texts=[])}
    out = AB.add_room(b, dec, {}, {"L0": []})
    assert out["outcome"] == "applied", out
    room = b["rooms"][-1]
    assert room["room_type"] == "balcony" and room["inferred"] and room["label_inferred"]["method"] == "agent_type" and room["adjusted_by_ai"]
    ev = room["evidence"][0]
    assert ev["method"] == "inferred" and ev["entity"] == t.id and "LINE:B1" in ev["note"] and "along the facade wall" in ev["note"], ev


def test_cause3_the_rule_is_for_an_outdoor_type_a_missing_side_a_hair_of_facade_and_a_strip_inside_the_walls_stay_refused():
    from wenart.reading_agent import verify as VF

    cx, t, _ = _strip_cx()
    assert VF.v_room_add_box(cx, _strip_rec(t, "bedroom"), t)[0] == VF.REJECTED, "an indoor type never closes on lines that are no walls"
    cx, t, _ = _strip_cx(lines=[((1.0, 0.0), (1.0, -1.2)), ((1.0, -1.2), (4.0, -1.2))])
    v = VF.v_room_add_box(cx, _strip_rec(t), t)
    assert v[0] == VF.REJECTED and "no closed face" in v[1], v[1]
    cx, t, _ = _strip_cx(lines=[((1.0, 0.0), (1.0, -1.2)), ((1.0, -1.2), (1.5, -1.2)), ((1.5, -1.2), (1.5, 0.0))], box=(1.05, -1.0, 1.45, -0.2))
    v = VF.v_room_add_box(cx, _strip_rec(t), t)
    assert v[0] == VF.REJECTED, "a strip 0.5 m along the facade (under railing_facade_min_m) is no strip of the facade"
    from wenart.ingest import agent_build as AB

    _, _, b = _strip_cx()
    loop = [{"id": f"LINE:{k}", "pts": [a_, b_], "layer": "A-RAIL"} for k, (a_, b_) in enumerate(
        [((1.0, 1.0), (1.0, 3.0)), ((1.0, 3.0), (4.0, 3.0)), ((4.0, 3.0), (4.0, 1.0)), ((4.0, 1.0), (1.0, 1.0))])]
    got = AB.strip_face(b, "L0", (2.5, 2.0), 1.0, 40.0, {}, loop)
    assert got[0] is None, "a loop of lines inside the walls is a room, not a strip outside the facade"


def test_cause3_the_apply_refuses_a_strip_that_no_wall_runs_along_and_the_contract_names_the_record():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as K

    cx, t, b = _strip_cx()
    verdict, msg, checks, effect, changes = VF.v_room_add_box(cx, _strip_rec(t), t)
    far = _building([((20, 20), (25, 20))])
    dec = {"id": "pb", "model": "m", "round": 6, "label": "inferred", "reason": "r", "effect": dict(effect, evidence_texts=[])}
    assert AB.add_room(far, dec, {}, {"L0": []})["outcome"] == "failed"
    dec2 = {"id": "pb", "kind": "room_add", "label": "inferred", "reason": "r", "message": msg, "effect": dict(effect), "model": "m", "round": 1,
            "confidence": 0.8, "decided_by": "agent"}
    assert K.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [dict(dec2)]}) == []
    no_poly = dict(dec2, effect={k: v for k, v in effect.items() if k != "polygon"})
    assert any("effect.polygon" in x for x in K.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [no_poly]}))
    bad_strip = dict(dec2, effect=dict(effect, strip={"strokes": [], "layers": [], "facade_m": 1.0, "bridges": 0}))
    assert any("effect.strip" in x for x in K.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [bad_strip]}))
    assert not [x for x in K.check_strip_effect(effect["strip"], "pb")], K.check_strip_effect(effect["strip"], "pb")
    for bad in ({**effect["strip"], "strokes": []}, {**effect["strip"], "facade_m": -1}, {**effect["strip"], "layers": "x"}, "x"):
        assert K.check_strip_effect(bad, "pb"), bad


def test_cause3_the_reach_is_named_in_the_defaults_and_in_the_builtin_set():
    import yaml
    from pathlib import Path

    from wenart.reading_agent import BUILTIN

    ya = yaml.safe_load((Path(__file__).resolve().parent.parent / "wenart" / "defaults.yaml").read_text())["reading_agent"]
    assert "strip_reach_m" in BUILTIN and ya["strip_reach_m"] == BUILTIN["strip_reach_m"]


# ------------------------------------------------------------------------------------------------------ cause 4: one source for the wall-partner numbers
def test_cause4_the_checks_read_the_wall_partner_numbers_from_the_level_rules_and_the_comment_names_the_one_source():
    from pathlib import Path

    from wenart.levels import outdoor as OD
    from wenart.levels.rules import BUILTIN_PARAMS
    from wenart.reading_check import vector_text as VT
    import wenart.reading_check as RC

    for mod in (RC, VT):
        assert tuple(mod.PAIR_GAP_M) == tuple(BUILTIN_PARAMS["partner_gap_m"]) and mod.PAIR_OVERLAP_M == BUILTIN_PARAMS["partner_overlap_m"], mod.__name__
    assert tuple(OD.SPACE["partner_gap_m"]) == tuple(RC.PAIR_GAP_M)
    src = (Path(__file__).resolve().parent.parent / "wenart" / "reading_check" / "__init__.py").read_text()
    assert "PAIR_GAP_M = (0.05" not in src and "PAIR_OVERLAP_M = 0.3" not in src, "a second copy of the numbers"
    ya = (Path(__file__).resolve().parent.parent / "wenart" / "defaults.yaml").read_text()
    assert "levels.outdoor.SPACE mirrors it" not in ya, "the stale comment"


def test_cause4_a_brief_value_of_a_key_the_drawings_reading_takes_from_the_defaults_is_not_used_and_says_so():
    from wenart.levels.rules import BUILTIN_PARAMS, READING_TIME_KEYS, level_params

    # round S3 (13 Dec 2026) added keys the drawing's reading takes from the defaults (outer_line_*, slab_box_tol_m, balcony_door_edge_m): the four of round R5 stay
    assert {"railing_height_m", "railing_facade_min_m", "partner_gap_m", "partner_overlap_m"} <= set(READING_TIME_KEYS)
    p = level_params({"levels": {"railing_height_m": 1.2, "partner_overlap_m": 0.3, "tread": 0.31}})
    assert p["railing_height_m"] == BUILTIN_PARAMS["railing_height_m"] and "railing_height_m" not in p["_from_brief"]
    assert [w for w in p["_warnings"] if "railing_height_m" in w and "not used in this run" in w], p["_warnings"]
    assert not [w for w in p["_warnings"] if "partner_overlap_m" in w], "a value equal to the default is no news"
    assert p["tread"] == 0.31 and "tread" in p["_from_brief"], "the other keys still reach the run"


# ------------------------------------------------------------------------------------------------------ review pass 1 of round R7
def _box_verdict(pair: bool, walls_built: bool = False, glazed: bool = False):
    """The same frame line answered as a picture box (the box path of ``v_line_role_box``): the box holds one door-frame line, ``pair`` says whether a
    wall pair stands 0.1 m beside it."""
    from wenart.reading_agent import source as SR
    from wenart.reading_agent import verify as VF

    cx, b = _frame_cx("A-DOOR", pair=pair, walls_built=walls_built)
    t = SR.Thing(id="image:plan:1,1,2,2", kind="image_box", level="L0", file="f.dxf", mpu=1.0, box=(1.0, 5.05, 3.0, 5.15), points=[(1.0, 5.1), (3.0, 5.1)],
                 bpoints=[(1.0, 5.1), (3.0, 5.1)], data={})
    saved = (VF.box_lines, VF.wall_from_lines, VF.line_meets_building)
    VF.box_lines = lambda cx_, t_, pad: ("win", ["row"])
    VF.wall_from_lines = lambda cx_, win, rows, lid: {"line": [[1.0, 5.1], [3.0, 5.1]], "width": 0.2, "pair": False, "entities": ["LINE:7"], "layers": ["A-DOOR"], "length": 2.0}
    VF.line_meets_building = lambda *a, **k: None
    try:
        r = VF.v_line_role_box(cx, dict(FRAME_WALL, points_at=[t.id]), t, glazed=glazed)
    finally:
        VF.box_lines, VF.wall_from_lines, VF.line_meets_building = saved
    return r, cx, b


def test_review1_finding1_a_wall_on_a_frame_line_with_no_pair_is_built_on_the_line_on_the_box_path_too_and_both_paths_say_the_same():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    (verdict, msg, checks, effect, changes), cxb, b = _box_verdict(pair=False)
    assert verdict == VF.INFERRED and changes, msg                                        # the wrong case: this path REJECTED the answer before
    assert "frame line, no wall pair within 0.5 m; built on the line" in msg and effect["frame_unpaired"] is True, (msg, effect)
    cxl, _ = _frame_cx("A-DOOR", pair=False, walls_built=False)
    vl = VF.verify_all(cxl, [FRAME_WALL])[0]
    assert vl["verdict"] == verdict and vl["effect"]["frame_unpaired"] is True and vl["effect"]["frame"]["layer"] == effect["frame"]["layer"]
    # apply (both paths): the wall stands on the frame line, inferred, the evidence carries frame_unpaired
    for eff, bld, dd in ((effect, b, {"L0": cxb.src.decisions("L0")}), (vl["effect"], _frame_cx("A-DOOR", pair=False, walls_built=False)[1], {"L0": cxl.src.decisions("L0")})):
        dec = {"id": "pf", "kind": "line_role", "label": "inferred", "reason": "r", "message": "m", "effect": eff, "model": "m", "round": 1, "confidence": 0.8}
        out = AB.set_line_role(bld, dec, VF.params(), dd)
        assert out["outcome"] == "applied", out
        w = [x for x in bld["walls"] if x["id"].startswith("w_L0_a")][0]
        assert w["start"][1] == 5.1 and w["inferred"] is True and w["evidence"][0]["frame_unpaired"] is True
        assert "frame line, no wall pair within 0.5 m; built on the line" in w["evidence"][0]["note"]
    # with a pair the box path still resolves to it (unchanged)
    (v2, m2, c2, e2, ch2), _, _ = _box_verdict(pair=True)
    assert v2 != VF.REJECTED and e2["resolved_to"] and "frame_unpaired" not in e2


def test_review1_finding1_the_self_check_lists_every_wall_built_on_an_unpaired_frame_line_and_the_contract_names_the_flag():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF
    from wenart.reading_check import low_confidence_findings
    from wenart.schema import contracts as C

    cx, b = _frame_cx("A-DOOR", pair=False, walls_built=False)
    v = VF.verify_all(cx, [FRAME_WALL])[0]
    dec = {"id": "pf", "kind": "line_role", "label": "inferred", "reason": "r", "message": "m", "effect": v["effect"], "model": "m", "round": 1, "confidence": 0.8}
    assert AB.set_line_role(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})["outcome"] == "applied"
    got = [f for f in low_confidence_findings(b) if f.get("kind") == "frame_wall_unpaired"]
    assert len(got) == 1 and got[0]["severity"] == "minor" and got[0]["check"] == "RC7" and got[0]["wall_id"].startswith("w_L0_a") and got[0]["place"], got
    doc = {"project": "p", "round": 1, "model": "m", "decisions": [dict(dec, decided_by="agent")]}
    assert C.check_accepted(doc) == [], C.check_accepted(doc)
    bad = dict(dec, effect=dict(v["effect"], frame_unpaired=True, resolved_to="LINE:5"))
    assert any("frame_unpaired" in x for x in C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [bad]}))
    assert not [f for f in low_confidence_findings(_building([((0, 0), (5, 0))])) if f.get("kind") == "frame_wall_unpaired"], "a wall with no such evidence is not listed"


def test_review1_finding2_a_frame_line_resolved_to_a_pair_that_stands_built_already_changes_nothing_and_verify_and_apply_agree():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    cx, b = _frame_cx("A-DOOR", walls_built=True)                                           # the wall on the pair (y = 5) stands already
    v = VF.verify_all(cx, [FRAME_WALL])[0]
    assert v["verdict"] == VF.INFERRED and v["changes_draft"] is False and "stands on" in v["message"], (v["verdict"], v["changes_draft"], v["message"])
    dec = {"id": "pf", "kind": "line_role", "label": "inferred", "reason": "r", "message": "m", "effect": v["effect"], "model": "m", "round": 1, "confidence": 0.8}
    n = len(b["walls"])
    assert AB.set_line_role(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})["outcome"] == "confirmed" and len(b["walls"]) == n


def test_review1_finding6_a_plain_wall_effect_that_carries_an_extension_is_checked_like_one():
    from wenart.schema import contracts as C

    eff = {"op": "line_role", "target": "ls_L0_001", "level": "L0", "role": "wall", "was": "notation", "wall": "w1", "line": [[0, 0], [5, 0]]}
    dec = {"id": "pf", "kind": "line_role", "label": "inferred", "reason": "r", "message": "m", "model": "m", "round": 1, "confidence": 0.8, "decided_by": "agent"}

    def issues(extend):
        return [x for x in C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [dict(dec, effect=dict(eff, extend=extend))]}) if "effect.extend" in x]

    assert issues({"start_m": -1.0, "end_m": 0.0}), "a negative start the old contract let through on a plain wall"
    assert issues({"start_m": 0.0, "end_m": 0.0}), "an extension of nothing"
    assert not issues({"start_m": 0.0, "end_m": 1.5})


def _tag_cx(x: float, with_door: bool = True):
    cx, b = _frame_cx("A-GLAZ", walls_built=True, tags=[("P6 120/150", (x, 5.05))], frame_at=5.1)
    if with_door:
        door = {"id": "o1", "type": "door", "level_id": "L0", "wall_id": "w2", "center": [2.0, 5.0], "width": 0.9, "height": 2.1}
        b["openings"].append(door)
        cx.src.reading = type(cx.src.reading)("p", b, {})                 # the reading's own view of the level holds the door
        cx.src.openings = {o["id"]: o for o in b["openings"]}
    return cx, b


def test_review1_finding3_a_tag_opening_never_overlaps_an_opening_of_its_wall_extents_are_compared_not_centres():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    ADD = {"id": "po", "kind": "opening_add", "points_at": ["ls_L0_001"], "answer": {"type": "window"}, "reason": "r", "confidence": 0.8}
    # the door o1 spans x 1.55..2.45; a tag at x 2.9 would cut a 1.2 m window x 2.30..3.50, 0.15 m over the door (the centre 2.9 is 0.9 m from the door's)
    cx, b = _tag_cx(2.9)
    v = VF.verify_all(cx, [ADD])[0]
    assert v["verdict"] != VF.INFERRED or not v["effect"].get("openings"), v["message"]
    assert v["changes_draft"] is False or v["verdict"] == VF.REJECTED, (v["verdict"], v["message"])
    # the apply refuses it too (a verdict of an older run: the extents are compared again)
    cx2, b2 = _tag_cx(3.2, with_door=False)
    v2 = VF.verify_all(cx2, [ADD])[0]
    assert v2["verdict"] == VF.INFERRED and v2["effect"]["openings"], v2["message"]
    b2["openings"].append({"id": "o1", "type": "door", "level_id": "L0", "wall_id": "w2", "center": [2.0, 5.0], "width": 1.9, "height": 2.1})     # now a wide door 1.05..2.95
    dec = {"id": "po", "kind": "opening_add", "label": v2["label"], "reason": "r", "message": "m", "effect": v2["effect"], "model": "m", "round": 1, "confidence": 0.8}
    out = AB.add_opening(b2, dec, VF.params())
    assert out["outcome"] == "confirmed" and not [o for o in b2["openings"] if o["id"].startswith("o_L0_a")], out
    # a tag with room beside the door still gets its opening
    cx3, b3 = _tag_cx(3.2)
    assert VF.verify_all(cx3, [ADD])[0]["verdict"] == VF.INFERRED and VF.verify_all(cx3, [ADD])[0]["effect"]["openings"]


def test_review1_finding3_an_opening_wider_than_its_host_wall_is_never_cut():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    cx, b = _tag_cx(1.6, with_door=False)
    host = [w for w in b["walls"] if w["id"] == "w2"][0]
    op = {"tag": "P9 900/150", "tag_id": "TEXT:9", "type": "window", "width": 9.0, "height": 1.5, "sill": 0.9, "place": [2.5, 5.0]}
    dec = {"id": "po", "kind": "opening_add", "label": "inferred", "reason": "r", "message": "m", "effect": {}, "model": "m", "round": 1, "confidence": 0.8}
    ids, skipped = AB.cut_glazed_openings(b, host, [op], dec)
    assert ids == [] and skipped == ["P9 900/150"], (ids, skipped)


def test_review1_finding4_the_extension_stops_at_a_crossing_wall_a_t_wall_and_a_door_wide_gap_and_the_apply_measures_the_rooms():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import params

    p = params()
    w = {"id": "a", "start": [0, 5], "end": [1.0, 5], "thickness": 0.2, "level_id": "L0"}
    line = [(0, 5), (1.2, 5)]
    cross = {"id": "x", "start": [1.1, 3.0], "end": [1.1, 7.0], "thickness": 0.2, "level_id": "L0"}              # crosses the axis 0.1 m past the end: its near face is 1.0
    assert AB.wall_extension(w, line, p, [w]) is not None
    assert AB.wall_extension(w, line, p, [w, cross]) is None, "the extension would enter the crossing wall (it stops at its face, under the minimum)"
    w4 = {"id": "a", "start": [0, 5], "end": [3.8, 5], "thickness": 0.2, "level_id": "L0"}
    cross4 = {"id": "x", "start": [4.5, 3.0], "end": [4.5, 7.0], "thickness": 0.2, "level_id": "L0"}
    assert AB.wall_extension(w4, [(0, 5), (4.5, 5)], p, [w4, cross4])["end_m"] == pytest.approx(0.6), "it stops at the crossing wall's near face (x 4.4)"
    tee = {"id": "t", "start": [4.5, 5.0], "end": [4.5, 9.0], "thickness": 0.2, "level_id": "L0"}                  # a T-wall that starts on the axis
    assert AB.wall_extension(w4, [(0, 5), (4.5, 5)], p, [w4, tee])["end_m"] == pytest.approx(0.6), "a T-wall stops it too"


def test_review1_finding4_a_door_wide_gap_with_no_opening_record_is_not_closed_and_the_apply_refuses_a_stretch_that_cuts_a_room():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import params, verify as VF

    p = params()
    w = {"id": "a", "start": [0, 5], "end": [4.8, 5], "thickness": 0.2, "level_id": "L0"}
    nxt = {"id": "b", "start": [5.4, 5], "end": [5.9, 5], "thickness": 0.2, "level_id": "L0"}                    # 0.6 m gap, no opening record
    assert AB.wall_extension(w, [(0, 5), (5.9, 5)], p, [w, nxt]) is None, "0.6 m is a door's width (door_width_min_m 0.55): the gap is not closed"
    small = dict(nxt, start=[5.1, 5])
    assert AB.wall_extension(w, [(0, 5), (5.9, 5)], p, [w, small])["end_m"] == pytest.approx(0.3), "0.3 m is a jog: the runs meet"
    # apply: a room that appeared under the stretch (a verdict of an older run)
    b = _short_north()
    cx = _ext_cx(b)
    v = VF.verify_all(cx, [EXT])[0]
    b["rooms"] = [{"id": "r1", "level_id": "L0", "label": "Hall", "polygon": [[4.0, 4.0], [5.2, 4.0], [5.2, 5.4], [4.0, 5.4]]}]
    dec = {"id": "pe", "kind": "line_role", "label": v["label"], "reason": "r", "message": v["message"], "effect": v["effect"], "model": "m", "round": 1, "confidence": 0.8}
    out = AB.set_line_role(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "failed" and "runs inside a room" in out["message"], out
    assert next(x for x in b["walls"] if x["id"] == "w2")["end"] == [4.2, 5], "the wall is not moved"


def test_review1_finding5_a_long_line_over_a_short_stub_is_a_wall_of_its_own_not_the_stubs_extension():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import params
    from wenart.reading_agent import verify as VF

    p = params()
    stub = {"id": "s", "start": [0, 5], "end": [1.0, 5], "thickness": 0.1, "level_id": "L0"}
    assert AB.wall_extension(stub, [(0, 5), (6, 5)], p, [stub]) is None, "the stub covers 1 of the line's 6 m: the line does not lie mostly on it"
    mostly = {"id": "s", "start": [0, 5], "end": [5.0, 5], "thickness": 0.1, "level_id": "L0"}
    assert AB.wall_extension(mostly, [(0, 5), (6, 5)], p, [mostly])["end_m"] == pytest.approx(1.0), "5 of 6 m: mostly on the wall: it extends it"
    # the verdict and the apply: the wall is built at the drawn pair's thickness, the stub keeps its own
    b = _building([((0, 0), (6, 0)), ((6, 0), (6, 5)), ((0, 5), (1.0, 5)), ((0, 0), (0, 5))], thick=0.1)
    cx = _ext_cx(b)
    cx.src._decisions["L0"] = [{"id": "LINE:5", "kind": "wall_or_notation", "layer": "A-WALL", "line": [[0.0, 5.0], [6.0, 5.0]], "features": {"width": 0.25}}]
    from wenart.reading_agent import source as SR

    t = SR.Thing(id="ls_L0_001", kind="line_set", level="L0", file="f.dxf", mpu=1.0, box=(0.0, 5.0, 6.0, 5.0), points=[(0.0, 5.0), (6.0, 5.0)],
                 bpoints=[(0.0, 5.0), (6.0, 5.0)], data={"id": "ls_L0_001", "entity": "LINE:5", "layer": "A-WALL", "role": "notation", "level": "L0"})
    inner = cx.thing
    cx.thing = lambda ref, *kinds: t if ref == "ls_L0_001" else inner(ref, *kinds)
    v = VF.verify_all(cx, [dict(EXT, id="pw", answer={"role": "wall"})])[0]
    assert v["verdict"] != VF.REJECTED and not v["effect"].get("extend"), (v["verdict"], v["message"])
    dec = {"id": "pw", "kind": "line_role", "label": v["label"], "reason": "r", "message": v["message"], "effect": v["effect"], "model": "m", "round": 1, "confidence": 0.8}
    out = AB.set_line_role(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied" and "extended" not in out["message"], out
    new = [w for w in b["walls"] if w["id"].startswith("w_L0_a")][0]
    assert new["thickness"] == 0.25 and new["end"] == [6.0, 5.0], "a wall of its own at the drawn pair's measured thickness"
    assert next(x for x in b["walls"] if x["id"] == "w2")["end"] == [1.0, 5], "the stub is untouched"


def test_review1_finding7_a_strip_has_a_named_area_and_depth_and_only_wall_railing_outline_or_unknown_layers_close_it():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import BUILTIN
    from wenart.reading_agent import verify as VF

    def run(lines, layer, box, rtype="balcony"):
        cx, t, b = _strip_cx(lines=lines, layer=layer, box=box)
        return VF.v_room_add_box(cx, _strip_rec(t, rtype), t)

    deep = [((1.25, 0.0), (1.25, -3.9)), ((1.25, -3.9), (3.75, -3.9)), ((3.75, -3.9), (3.75, 0.0))]                  # 2.5 x 3.9 m = 9.75 m2, in range
    v = run(deep, "A-RAIL", (2.0, -2.5, 3.0, -1.5))
    assert v[0] == "rejected" and "out of the facade" in v[1], v
    big = [((0.0, 0.0), (0.0, -3.4)), ((0.0, -3.4), (5.0, -3.4)), ((5.0, -3.4), (5.0, 0.0))]                          # 5 x 3.4 m = 17 m2: a terrace
    v = run(big, "A-RAIL", (2.0, -2.5, 3.0, -1.5))
    assert v[0] == "rejected" and "m2, outside" in v[1], v
    v = run(big, "A-RAIL", (2.0, -2.5, 3.0, -1.5), "porch")
    assert v[0] == "rejected", "a porch is held to its own named range too (15 m2)"
    ok = run(None, "A-RAIL", (1.2, -1.0, 3.8, -0.2))
    assert ok[0] == "accepted_inferred" and ok[3]["area_m2"] == pytest.approx(3.6, abs=0.5), ok
    for layer in ("SITE-FENCE", "A-DIM", "S-HATCH", "A-GLAZ", "A-FURN", "A-DOOR"):
        v = run(None, layer, (1.2, -1.0, 3.8, -0.2))
        assert v[0] == "rejected", (layer, v)
    for layer in ("0", "A-RAIL", "KORKULUK", "A-WALL", "DUVAR"):
        assert AB.strip_layer_ok(layer), layer
    assert BUILTIN["strip_depth_max_m"] == 3.5 and BUILTIN["strip_area_m2"] == {"balcony": [1.5, 12.0], "porch": [1.5, 15.0]}
    assert BUILTIN["strip_touch_tol_m"] == 0.01 and BUILTIN["frame_touch_tol_m"] == 0.001


def test_review1_finding7_the_apply_refuses_a_strip_deeper_than_the_named_depth():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    cx, t, b = _strip_cx()
    v = VF.v_room_add_box(cx, _strip_rec(t), t)
    assert v[0] == "accepted_inferred", v
    deep = [[1.0, 0.0], [1.0, -3.9], [4.0, -3.9], [4.0, 0.0]]
    eff = dict(v[3], polygon=deep, area_m2=11.7, evidence_texts=[])
    dec = {"id": "pb", "model": "m", "round": 6, "label": "inferred", "reason": "r", "effect": eff}
    b2 = _building([((0, 0), (5, 0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0))])
    out = AB.add_room(b2, dec, {}, {"L0": []})
    assert out["outcome"] == "failed", out


def test_review1_finding9_a_collinear_gap_is_measured_end_to_end_without_half_a_wall_thickness():
    from wenart.ingest import agent_build as AB
    from wenart.ingest.generic import core
    from wenart.reading_agent import verify as VF

    p = VF.params()
    gap = core.JOIN_MAX_M + 0.05                                  # inside join + thick / 2, outside the join tolerance itself
    half = gap / 2.0
    wide = _building([((0, 0), (2.5 - half, 0)), ((2.5 + half, 0), (5, 0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0))])
    ring, area, why = AB.room_face(wide, "L0", (2.5, 2.5), 6.0, 35.0, p)
    assert ring is None, f"a {gap:g} m gap on the wall's own axis is wider than the join tolerance {core.JOIN_MAX_M:g} m: not closed"
    gap = core.JOIN_MAX_M - 0.05
    half = gap / 2.0
    ok = _building([((0, 0), (2.5 - half, 0)), ((2.5 + half, 0), (5, 0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0))])
    ring, area, why = AB.room_face(ok, "L0", (2.5, 2.5), 6.0, 35.0, p)
    assert ring is not None, why


def test_review1_finding1_a_stored_box_decision_on_a_frame_layer_is_resolved_like_a_line_set_one_when_applied():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    old = {"id": "pb", "kind": "line_role", "label": "inferred", "reason": "r", "message": "m", "model": "m", "round": 4, "confidence": 0.8,
           "effect": {"op": "line_role", "target": "image:plan:1,1,2,2", "level": "L0", "role": "wall", "was": "notation", "entities": "LINE:7", "layer": "A-DOOR",
                      "from_box": True, "line": [[0.0, 5.1], [5.0, 5.1]], "width": 0.2, "pair": False}}
    cx, b = _frame_cx("A-DOOR", pair=False, walls_built=False)
    out = AB.set_line_role(b, old, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied", out
    w = [x for x in b["walls"] if x["id"].startswith("w_L0_a")][0]
    ev = w["evidence"][0]
    assert ev["frame_unpaired"] is True and "no wall pair within" in ev["note"], ev
    cx2, b2 = _frame_cx("A-DOOR", pair=True, walls_built=False)
    out2 = AB.set_line_role(b2, old, VF.params(), {"L0": cx2.src.decisions("L0")})
    w2 = [x for x in b2["walls"] if x["id"].startswith("w_L0_a")][0]
    assert not w2["evidence"][0].get("frame_unpaired") and w2["evidence"][0].get("frame"), "with a pair beside it the wall is the pair"


def test_review2_p21_a_face_closed_across_a_door_by_a_jog_records_the_jog_in_the_effect_the_note_and_the_rooms_evidence():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as C

    b = _building([((0, 0), (2.0, 0)), ((2.9, 0), (5, 0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0))])        # a 0.9 m door gap in the south wall
    cx = R4._cx_file(b)
    cx.src._decisions["L0"] = [{"id": "LINE:9", "kind": "wall_or_notation", "layer": "A-WALL", "line": [[1.5, -0.05], [3.4, -0.05]]}]   # a wall line across the door
    v = VF.verify_all(cx, [R4.ROOM])[0]
    assert v["verdict"] == VF.INFERRED, v["message"]
    jb = v["effect"]["face"].get("jog_bridges")
    assert jb and {tuple(j["end"]) for j in jb} == {(2.0, 0.0), (2.9, 0.0)} and all(0 < j["length_m"] <= 0.1 for j in jb), jb      # in the effect
    assert "jog bridge(s)" in v["message"], v["message"]                                                                          # in the note
    dec = {"id": "pr", "kind": "room_add", "label": v["label"], "reason": "the salon", "message": v["message"], "effect": v["effect"], "model": "m", "round": 1,
           "confidence": 0.8, "decided_by": "agent"}
    assert C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [dict(dec)]}) == []
    bad = dict(dec, effect=dict(v["effect"], face=dict(v["effect"]["face"], jog_bridges=[{"end": [2.0], "to_line": "x", "length_m": -1}])))
    assert any("jog_bridges" in x for x in C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [bad]}))     # in the contract
    out = AB.add_room(b, dec, VF.params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied", out
    room = [r for r in b["rooms"] if r["id"].startswith("r_L0_a")][0]
    assert "jog bridge(s)" in room["evidence"][0]["note"] and "[2.0, 0.0]" in room["evidence"][0]["note"], room["evidence"][0]["note"]   # in the room's evidence
    plain = _building([((0, 0), (5, 0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 5), (0, 0))])
    v2 = VF.verify_all(R4._cx_file(plain), [R4.ROOM])[0]
    assert not v2["effect"]["face"].get("jog_bridges"), "a face closed without a jog records none"
