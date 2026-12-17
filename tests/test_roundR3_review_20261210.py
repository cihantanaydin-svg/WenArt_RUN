"""Review of 10 Dec 2026: fixes of round R3 (the reviewer's verdict "merge after fixes"). One test per fix, with the wrong case."""
from __future__ import annotations

import json
import shutil

import pytest

from tests import test_roundR3_reading_agent_20261209 as R3
from wenart.reading_agent import source as SR
from tests.test_roundR3_reading_agent_20261209 import PK, PROJECT, PROJECTS, quiet, reading  # noqa: F401  (the fixture)


def _core_cx(extra_rooms=()):
    cx = R3._cx3(sc=[{"check": "RC14", "rule": "core_continuity", "level": "L0", "message": "the lift r_L0_lift on L0 has no lift above it on L1",
                      "element_ids": ["r_L0_lift"], "place": [7.0, 1.0], "other_level": "L1", "where": "above"}])
    for r in extra_rooms:
        cx.src.rooms[r["id"]] = r
    return cx


# ---- B1: the RC14 rule measures the lift on the other storey, in the pinned registration
def test_b1_a_lift_that_overlaps_on_the_other_storey_refutes_a_missing_core_and_the_own_lift_does_not():
    cx = _core_cx()
    verdict, msg, checks, effect, changes = R3._v3(cx, "sc001", ["r_L1_lift"])
    assert verdict != "rejected" and effect["fit_rule"] == "RC14:core_continuity", msg
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L0_lift"])               # the finding's own lift: the shortcut by element id is gone
    assert verdict == "rejected" and "not L1" in msg, msg


def test_b1_a_lift_1_9_m_off_with_5_percent_overlap_is_no_continuation():
    off = {"id": "r_L1_lift_off", "level_id": "L1", "room_type": "shaft", "label": "Lift", "polygon": R3._sq(7.9, 0, 9.9, 2)}
    cx = _core_cx([off])
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L1_lift_off"])
    assert verdict == "rejected" and "overlaps the lift by" in msg, msg
    cx = _core_cx([off])
    cx.pins = {"L1": (-1.9, 0.0)}                                      # the file's anchors lay L1 1.9 m west: the same shaft after all
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L1_lift_off"])
    assert verdict != "rejected", msg
    cx = _core_cx([dict(off, id="r_L1_lift_off2", polygon=R3._sq(6.0, 0, 8.0, 2))])
    cx.pins = {"L1": (-1.9, 0.0)}                                      # and a lift that overlapped unpinned is off once pinned
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L1_lift_off2"])
    assert verdict == "rejected", msg


# ---- B2: an entrance door is wider than the level's interior door class, or leads into a different flat
def _hall_house(side_a=(4, 0, 10, 6), side_b=(-8, 0, 0, 6), w=0.9, lift=True):
    def room(rid, lab, rtype, box):
        return {"id": rid, "level_id": "L0", "room_type": rtype, "label": lab, "polygon": R3._sq(*box)}

    def door(oid, c, width, **kw):
        o = {"id": oid, "level_id": "L0", "type": "door", "center": c, "width": width, "size_tag": {"text": f"{int(width * 100)}/210", "w": width}}
        o.update(kw)
        return o
    ops = [door("d_1", [4.0, 2.0], w), door("d_2", [0.0, 2.0], w)] + [door(f"d_i{k}", [40.0, 2.0 * k], 0.9) for k in (1, 2, 3)]
    if lift:
        ops.append(door("d_lift", [2.0, 0.0], 1.4, lift_door=True))
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "walls": [], "level_marks": [], "documents": [], "furniture": [], "site": {},
            "rooms": [room("hall", "Hall", "hall", (0, 0, 4, 4)), room("fa", "Living", "living", side_a), room("fb", "Living", "living", side_b)],
            "openings": ops}


def _landing(b):
    from wenart.reading_agent import fit as FT

    cx = R3._cx5(b)
    return FT.landing_reason(cx, next(r for r in b["rooms"] if r["id"] == "hall")), cx


def test_b2_two_interior_doors_make_no_landing_and_two_doors_into_two_flats_do():
    why, _ = _landing(_hall_house())                                    # 0.9 m doors (the level's class) into two flats of 36 and 48 m2
    assert why and why.startswith("a landing: the lift door d_lift and 2 flat entrance doors"), why
    why, _ = _landing(_hall_house(side_a=(4, 0, 7, 3), side_b=(-3, 0, 0, 3)))   # the same two 0.9 m doors into two 9 m2 rooms of one flat
    assert why is None, "a room with two 90/210 interior doors is no landing"
    why, _ = _landing(_hall_house(lift=False))
    assert why is None, "no lift door and no stair: no landing"


def test_b2_a_door_wider_than_the_levels_door_class_is_an_entrance_even_into_a_small_room():
    why, cx = _landing(_hall_house(side_a=(4, 0, 7, 3), side_b=(-3, 0, 0, 3), w=1.1))
    assert why and "2 flat entrance doors" in why, why
    from wenart.reading_agent import fit as FT

    assert FT.door_class(cx, "L0") == pytest.approx(0.9)
    few = _hall_house(lift=False)
    few["openings"] = few["openings"][:2]
    assert FT.door_class(R3._cx5(few), "L0") is None, "too few doors drawn to measure a class"


# ---- B3: what ends a stair on the top storey is measured: the roof covers the footprint, the rooms are drawn rooms of a flat
def _top3(rooms=(), completions=(), roof=None, extra_stairs=(), regions=None, arrival=False):
    cx = R3._topmost(rooms=rooms, completions=completions, roof=roof)
    # round S18: the arrival rule (default ON) is switched off for the cover-branch assertions; each case also has its default-path assertion
    # (``arrival=True``: what the rule accepts and why). The rule's own fixtures are in tests/test_structure_s18_reader_toparrival_20261217.py
    cx.p = dict(cx.p, top_of_top_storey_arrival=bool(arrival))
    for f in extra_stairs:
        cx.src.stairs[f["id"]] = f
        cx.src.levels.setdefault(f["level_id"], {"id": f["level_id"], "order": -1, "elevation": -3.0})
    if regions:
        cx.src.regions.update(regions)
    return R3._stairs_t()._top(cx)


_ROOF = {"id": "cp_roof_001", "kind": "roof_flat", "level": "L1", "items": ["roof"]}


def test_b3_the_roof_branch_measures_that_the_roof_covers_the_stair_and_no_roof_plan_draws_a_stair_over_it():
    from wenart.reading_agent import verify as VF

    verdict, msg, checks, effect, _ = _top3(completions=[_ROOF], roof=R3._sq(0, 0, 10, 10))
    assert verdict == VF.FROM_DOCUMENTS and effect["top_of_measured"]["top_storey"]["roof_share"] >= 0.99, msg
    verdict, msg, *_ = _top3(completions=[_ROOF], roof=R3._sq(20, 20, 30, 30))      # a roof that lies elsewhere covers nothing of the stair
    assert verdict == VF.REJECTED and "covers only 0%" in msg, msg
    roofstair = {"id": "f_R_001", "level_id": "LR", "type": "stair", "footprint": {"center": [5.0, 5.0], "size": [2.6, 2.6], "rotation_deg": 0.0},
                 "evidence": [{"region_id": "r_roof", "method": "vector"}]}
    verdict, msg, *_ = _top3(completions=[_ROOF], roof=R3._sq(0, 0, 10, 10), extra_stairs=[roofstair], regions={"r_roof": {"id": "r_roof", "class": "roof_plan"}})
    assert verdict == VF.REJECTED and "roof-plan region draws the stair f_R_001" in msg, msg
    verdict, msg, *_ = _top3(completions=[_ROOF], roof=R3._sq(0, 0, 10, 10), extra_stairs=[roofstair], regions={"r_roof": {"id": "r_roof", "class": "floor_plan"}})
    assert verdict == VF.FROM_DOCUMENTS, "a stair of another floor plan is no roof stair"
    # rule on (the default): a roof that lies elsewhere covers nothing, so the arrival rule accepts the stair as the top flight, inferred
    verdict, msg, checks, effect, _ = _top3(completions=[_ROOF], roof=R3._sq(20, 20, 30, 30), arrival=True)
    assert verdict == VF.INFERRED and effect["top_of_measured"]["top_storey_arrival"] and "arrival flight" in msg, msg
    # ... but a roof-plan region that draws a stair over it says the stair goes on up: still refused with the rule on
    verdict, msg, *_ = _top3(completions=[_ROOF], roof=R3._sq(20, 20, 30, 30), extra_stairs=[roofstair], regions={"r_roof": {"id": "r_roof", "class": "roof_plan"}}, arrival=True)
    assert verdict == VF.REJECTED and "roof-plan region draws the stair f_R_001" in msg, msg
    verdict, msg, *_ = _top3(roof=None, extra_stairs=[roofstair], regions={"r_roof": {"id": "r_roof", "class": "roof_plan"}}, arrival=True)
    assert verdict == VF.REJECTED, "no roof cover and a roof-plan stair: the stair goes on up"


def test_b3_the_duplex_branch_counts_only_rooms_a_drawn_label_types():
    from wenart.reading_agent import verify as VF

    ok = R3._flat_room()
    assert _top3(rooms=[ok])[0] == VF.FROM_DOCUMENTS
    for what, change in (("a role-named hall", {"room_type": "hall", "label": "Hall", "label_role": True}),
                         ("a hall by its type", {"room_type": "hall", "label": "Hall"}),
                         ("a name inferred from a neighbour", {"label_inferred": {"method": "open_neighbour"}}),
                         ("an inferred terrace", {"room_type": "balcony", "label": "Terrace", "inferred": True,
                                                   "evidence": [{"method": "inferred", "rule": "roof_terrace_floor"}]}),
                         ("an inferred room of a living type", {"evidence": [{"method": "inferred"}]}),
                         ("a room with no label", {"label": ""})):
        verdict, msg, *_ = _top3(rooms=[dict(ok, **change)])
        assert verdict == VF.REJECTED, what
        verdict, msg, effect, *_ = (lambda r: (r[0], r[1], r[3]))(_top3(rooms=[dict(ok, **change)], arrival=True))
        assert verdict == VF.INFERRED and effect["top_of_measured"]["top_storey_arrival"] and "arrival flight" in msg, what     # rule on: the arrival


def test_b3_the_common_stair_core_that_runs_through_the_storeys_is_no_duplex_floor():
    from wenart.reading_agent import verify as VF

    ok = R3._flat_room()
    # a stair on each of two other storeys stands in the room: it is the core of the building, not the upper floor of a flat
    s0 = {"id": "f_L0_x", "level_id": "L0", "type": "stair", "footprint": {"center": [5.0, 5.0], "size": [2.6, 2.6], "rotation_deg": 0.0}}
    s2 = dict(s0, id="f_B_x", level_id="LB")
    verdict, msg, *_ = _top3(rooms=[ok], extra_stairs=[s2])               # f_L0_001 is already one storey below: with LB that is two
    assert verdict == VF.REJECTED, msg
    verdict, msg, checks, effect, _ = _top3(rooms=[ok], extra_stairs=[s2], arrival=True)            # rule on: a core through the storeys ends on the top storey
    assert verdict == VF.INFERRED and effect["top_of_measured"]["top_storey_arrival"] and "arrival flight" in msg, msg


# ---- B4: a proposals file is tied to the packet the reader looked at
def _ident(n_q=3):
    from wenart.reading_agent import ident as ID

    qs = [{"id": f"q{k + 1:03d}", "kind": "self_check", "level": "L0", "points_at": [f"x{k}"], "place": [float(k), 1.0], "why": f"why {k}",
           "draft_answer": {"check": "RC2"}} for k in range(n_q)]
    draft = {"reading_commit": "abc", "self_check": {"findings": [{"id": "sc001", "check": "RC2", "level": "L0", "message": "m", "element_ids": ["x0"]}]},
             "loop_findings": {"rows": []}}
    return ID.identity(draft, qs), qs, draft


def _file(q="q002", fp=None, finding=None):
    doc = {"model": "m", "round": 1, "project": "p", "proposals": [
        {"id": "p001", "kind": "question_answer", "points_at": ["x1"], "answer": {"question": q, "as": "keep"}, "reason": "r", "confidence": 0.5}]}
    if finding:
        doc["proposals"].append({"id": "p002", "kind": "finding_verdict", "points_at": ["x0"], "answer": {"finding": finding, "verdict": "false", "because": "b"},
                                 "reason": "r", "confidence": 0.5})
    if fp:
        doc["packet"] = {"fingerprint": fp}
    return doc


def test_b4_the_prints_do_not_depend_on_the_numbers_and_the_fingerprint_does_on_the_content():
    from wenart.reading_agent import ident as ID

    a, qs, draft = _ident()
    shifted = [dict(q, id=f"q{int(q['id'][1:]) + 1:03d}") for q in qs]            # the same questions, numbered from q002
    b = ID.identity(draft, shifted)
    assert sorted(a["question_prints"].values()) == sorted(b["question_prints"].values())
    assert a["fingerprint"] != b["fingerprint"], "the same questions numbered otherwise are another packet: ids must be mapped, not taken as they stand"
    assert ID.identity(draft, qs)["fingerprint"] == a["fingerprint"]
    changed = [dict(qs[0], why="another text")] + qs[1:]
    assert ID.identity(draft, changed)["fingerprint"] != a["fingerprint"]
    assert "packet identity" in ID.line_md(a, "abc") and a["fingerprint"] in ID.line_md(a, "abc")


def test_b4_a_file_written_for_another_packet_is_refused_and_one_for_this_packet_is_bound():
    from wenart.reading_agent import ident as ID

    new, qs, draft = _ident()
    doc, rec, bad = ID.bind(_file(fp=new["fingerprint"]), new)
    assert not bad and rec["match"] is True and doc["proposals"][0]["answer"]["question"] == "q002"
    doc, rec, bad = ID.bind(_file(fp="0" * 12), new)
    assert bad and "written for packet" in bad[0] and rec["match"] is False, "the wrong case: another packet's fingerprint, no reader packet"
    doc, rec, bad = ID.bind(_file(), new)
    assert not bad and rec["checked"] is False and "names no packet" in rec["why"], "no claim: recorded, not checked"


def test_b4_with_the_reader_packet_the_ids_are_mapped_by_their_text():
    from wenart.reading_agent import ident as ID

    old, qs, draft = _ident()
    nq = [dict(qs[0], id="q001", why="a question the old packet did not have")] + [dict(q, id=f"q{int(q['id'][1:]) + 1:03d}") for q in qs]
    nq = nq[:4]
    new = ID.identity(dict(draft, reading_commit="def"), nq)
    doc, rec, bad = ID.bind(_file(q="q002", fp=old["fingerprint"], finding="sc001"), new, old)
    assert not bad and rec["match"] is False
    assert doc["proposals"][0]["answer"]["question"] == "q003", "q002 of the old packet is q003 of the new one"
    assert rec["remapped"] == {"q002": "q003"}
    old2 = dict(old, question_prints=dict(old["question_prints"], q002="deadbeef0000"), question_loose=dict(old["question_loose"], q002="deadbeef0001"))
    doc, rec, bad = ID.bind(_file(q="q002", fp=old2["fingerprint"]), new, old2)
    assert doc["proposals"][0]["answer"]["question"] == "q002@gone" and rec["gone"] == ["q002"], "a question that is not in this packet maps to nothing"


def test_b4_the_schema_takes_the_packet_field_and_the_packet_names_its_identity(reading, tmp_path):
    from wenart.reading_agent import schemas as SC

    assert not SC.problems(_file(fp="abc123"))
    bad = _file(fp="abc123")
    bad["packet"]["extra"] = 1
    assert SC.problems(bad), "no other key in the packet object"
    out = tmp_path / PROJECT
    m = PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w", ingest=lambda project, w: reading)
    assert m["fingerprint"] and m["question_prints"] and set(m["finding_prints"])
    assert m["fingerprint"] in (out / "packet.md").read_text(encoding="utf-8")
    from wenart.reading_agent import ident as ID

    assert ID.of_folder(out)["fingerprint"] == m["fingerprint"], "verify computes the packet's identity from its files"


def test_b4_verify_refuses_a_file_of_another_packet_whole_and_maps_it_with_the_reader_packet(reading, tmp_path):
    from wenart.reading_agent import ident as ID
    from wenart.reading_agent import verify as VF

    out = tmp_path / PROJECT
    PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w", ingest=lambda project, w: reading)
    qs = json.loads((out / "questions.json").read_text(encoding="utf-8"))["questions"]
    f = tmp_path / "proposals.json"
    doc = {"model": "m", "round": 1, "project": PROJECT, "packet": {"fingerprint": "0" * 12}, "proposals": [
        {"id": "p001", "kind": "region_class", "points_at": ["r1"], "answer": {"class": "floor_plan"}, "reason": "r", "confidence": 0.5}]}
    f.write_text(json.dumps(doc), encoding="utf-8")
    res = VF.verify(PROJECT, out, f, tmp_path / "r1", projects_dir=PROJECTS)
    assert res["rejected_whole"] and "written for packet" in res["rejected_whole"][0] and not res["verdicts"]
    mine = ID.of_folder(out)
    doc["packet"]["fingerprint"] = mine["fingerprint"]
    f.write_text(json.dumps(doc), encoding="utf-8")
    res = VF.verify(PROJECT, out, f, tmp_path / "r2", projects_dir=PROJECTS)
    assert not res["rejected_whole"] and res["packet_identity"]["match"] is True and len(res["verdicts"]) == 1 and qs


# ---- M1: what a verdict carries in building metres lands right on a level this run pinned
def _shift_building(b, dx, dy):
    for w in b["walls"]:
        w["start"], w["end"] = [w["start"][0] + dx, w["start"][1] + dy], [w["end"][0] + dx, w["end"][1] + dy]
    return b


def test_m1_pinned_shifts_are_read_from_the_applied_anchor_outcomes_of_the_sheets_stage():
    from wenart.ingest import agent_reading as AGR

    outs = [{"id": "a", "op": "stacking_anchor", "outcome": "applied", "changed": {"shift_m": [1.5, -2.0], "level": "L1"}},
            {"id": "b", "op": "stacking_anchor", "outcome": "confirmed", "changed": {"shift_m": [9.0, 9.0], "level": "L2"}},
            {"id": "c", "op": "line_role", "outcome": "applied"}]
    assert AGR.pinned_shifts(outs) == {"L1": (1.5, -2.0)} and AGR.pinned_shifts(None) == {}


def test_m1_a_line_from_a_picture_box_lands_on_the_pinned_level():
    from wenart.ingest import agent_build as AB

    dec = {"id": "p9", "kind": "line_role", "label": "from_documents", "reason": "r", "effect": {
        "op": "line_role", "level": "L0", "role": "wall", "was": "", "from_box": True, "line": [[10.0, 0.0], [10.0, 4.0]], "width": 0.2,
        "entities": "LINE:A1,LINE:A2", "layer": "WALL", "target": "image:p:1,1,2,2"}}
    b = R3._box_building()
    assert AB.set_line_role(b, dec, {}, None, {"L0": (1.5, -2.0)})["outcome"] == "applied"
    new = b["walls"][-1]
    assert new["start"] == [11.5, -2.0] and new["end"] == [11.5, 2.0], "the line follows the level's pin"
    plain = R3._box_building()
    AB.set_line_role(plain, dec, {}, None)
    assert plain["walls"][-1]["start"] == [10.0, 0.0], "no pin, no move"
    other = R3._box_building()
    AB.set_line_role(other, dec, {}, None, {"L7": (5.0, 5.0)})
    assert other["walls"][-1]["start"] == [10.0, 0.0], "another level's pin does not move it"


def test_m1_a_room_added_by_its_label_or_type_lands_on_the_pinned_level():
    from wenart.ingest import agent_build as AB

    b = _shift_building(R3._box_building(), 7.0, 3.0)                      # the run pinned L0: its walls stand 7 m east and 3 m north of the packet's
    dec = {"id": "p1", "model": "m", "round": 1, "label": "inferred", "reason": "r",
           "effect": {"op": "room_add", "target": "MTEXT:AA", "level": "L0", "at": [2.5, 2.5], "label": "SALON", "size": "medium", "area_limits": [10.0, 40.0]}}
    wrong = AB.add_room(b, dec, {}, None)                               # unshifted: the label's place lies outside the walls of the pinned level
    assert wrong["outcome"] == "failed"
    out = AB.add_room(b, dec, {}, None, {"L0": (7.0, 3.0)})
    assert out["outcome"] == "applied", out
    xs = [q[0] for q in b["rooms"][-1]["polygon"]]
    assert min(xs) > 6.0 and max(xs) < 13.0, "the room is the face of the pinned walls"
    stored = _shift_building(R3._box_building((True, True, False, True)), 7.0, 3.0)
    dec2 = {"id": "p2", "model": "m", "round": 1, "label": "inferred", "reason": "r",
            "effect": {"op": "room_add", "target": "image:p:1,1,2,2", "level": "L0", "at": [2.5, 2.5], "by_type": True, "type": "bedroom", "size": "medium",
                       "area_limits": [10.0, 40.0], "label": "Bedroom", "polygon": [[0, 0], [5, 0], [5, 5], [0, 5]], "area_m2": 25.0}}
    out = AB.add_room(stored, dec2, {}, {}, {"L0": (7.0, 3.0)})         # a stored reading holds no pair records: the verdict's own outline, moved
    assert out["outcome"] == "applied" and stored["rooms"][-1]["polygon"][0] == [7.0, 3.0], out


# ---- M2: the type of a merge comes from the drawn tags, not from what the two openings were typed as
def test_m2_a_leaf_typed_window_beside_a_door_leaf_with_door_tags_is_one_door():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    b = R3._merge_building(type_b="window")                           # the motivating case: a window leaf beside a door leaf, both tagged 220 high
    verdict, msg, checks, effect, changes = R3._merge(b)
    assert verdict == VF.FROM_DOCUMENTS and effect["was_types"] == ["door", "window"] and effect["type"] == "door", msg
    dec = {"id": "p9", "model": "m", "round": 1, "label": "from_documents", "reason": "r", "effect": effect}
    assert AB.merge_openings(b, dec, {})["outcome"] == "applied"
    new = b["openings"][-1]
    assert new["type"] == "door" and new["sill_height"] == 0.0 and new["width"] == pytest.approx(1.5)


def test_m2_tags_that_say_window_are_no_door_and_tags_of_no_kind_say_nothing():
    from wenart.reading_agent import verify as VF

    low = R3._merge_building(tag_b="50/120")
    low["openings"][0]["size_tag"] = {"text": "100/120", "w": 1.0, "h": 1.2}
    low["openings"][0]["height"] = 1.2
    verdict, msg, *_ = R3._merge(low, typ="door")                     # both tags are window-high: a door cannot be answered
    assert verdict == VF.REJECTED and "window" in msg
    assert R3._merge(low, typ="window")[0] == VF.FROM_DOCUMENTS
    mid = R3._merge_building(tag_b="50/190")
    mid["openings"][0]["size_tag"] = {"text": "100/190", "w": 1.0, "h": 1.9}
    assert R3._merge(mid, typ="door")[0] == VF.REJECTED, "1.9 m is neither a door's nor a window's tag"


# ---- M3: a label in a schedule table is no room's label: outside every room and the plan hull; wired to RC7:label_in_no_face
def _table_texts(x=100.0, y=50.0, dy=2.0):
    names = ["Hall", "Kitchen", "Bath", "Bed", "Salon"]
    return ([{"id": f"TEXT:{k}", "text": n, "at": [x, y - dy * k], "layer": "t", "height": 1.0} for k, n in enumerate(names)]
            + [{"id": f"TEXT:n{k}", "text": f"{10 + k}.5", "at": [x + 10.0 * dy / 2.0, y - dy * k], "layer": "t", "height": 1.0} for k in range(5)])


def _rc7_cx(thing, at=(3.0, 3.0), label="Kitchen"):
    cx = R3._cx3(sc=[{"check": "RC7", "claim": "label_in_no_face", "level": "L0", "message": f"place 1: room label '{label}' in no closed face",
                      "text": label, "at": list(at), "place": 1, "element_ids": []}])
    cx.src.texts_in = lambda f, b, limit=0: _table_texts()
    cx.thing = lambda ref, *kinds: thing
    return cx


def _kitchen(**kw):
    return SR.Thing(id="TEXT:1", kind="text", file="f.dxf", mpu=1.0, points=[(100.0, 48.0)], text="Kitchen", **kw)


def test_m3_a_table_text_elsewhere_never_refutes_a_label_that_stands_in_the_plan():
    """Pass 2, B1: an RC7 finding lies inside the plan by definition; a schedule row with the same words elsewhere is another text."""
    verdict, msg, *_ = R3._v3(_rc7_cx(_kitchen()), "sc001", ["TEXT:1"])
    assert verdict == "rejected" and "no place in building metres" in msg, msg
    far = _kitchen(level="L0", bpoints=[(40.0, 40.0)])
    verdict, msg, *_ = R3._v3(_rc7_cx(far), "sc001", ["TEXT:1"])
    assert verdict == "rejected" and "outside the drawn extent" in msg, "the text that stands 50 m from the finding is not its label: " + msg


def test_m3_the_label_of_the_finding_that_stands_off_every_room_and_the_hull_in_a_table_fits():
    own = _kitchen(level="L0", bpoints=[(40.0, 40.0)])
    verdict, msg, checks, effect, changes = R3._v3(_rc7_cx(own, at=(40.0, 40.0)), "sc001", ["TEXT:1"])
    assert verdict != "rejected" and effect["fit_rule"] == "RC7:label_in_no_face", msg
    inside = _kitchen(level="L0", bpoints=[(3.0, 3.0)])
    verdict, msg, *_ = R3._v3(_rc7_cx(inside), "sc001", ["TEXT:1"])
    assert verdict == "rejected" and "inside the room r_L0_hall" in msg, msg
    cx = _rc7_cx(_kitchen(level="L0", bpoints=[(4.5, 8.0)]), at=(4.5, 8.0))
    cx.src.plan_footprint = lambda lid: (__import__("shapely.geometry", fromlist=["box"]).box(0, 0, 26, 10), 12)
    verdict, msg, *_ = R3._v3(cx, "sc001", ["TEXT:1"])
    assert verdict == "rejected" and "inside the plan of L0" in msg, msg
    few = _rc7_cx(_kitchen(level="L0", bpoints=[(40.0, 40.0)]), at=(40.0, 40.0))
    few.src.texts_in = lambda f, b, limit=0: _table_texts()[:2]
    assert R3._v3(few, "sc001", ["TEXT:1"])[0] == "rejected", "two rows are no table"


# ---- M4: RC6 label_outside: the place comes from the level's own record in building metres, the finding has its level
def test_m4_the_rc6_finding_takes_level_and_place_from_the_levels_record_not_from_the_text(reading, tmp_path):
    from wenart import reading_check as RCK

    out = tmp_path / "chk"
    shutil.copytree(reading, out)
    f = out / "building.json"
    b = json.loads(f.read_text(encoding="utf-8"))
    lid = b["levels"][0]["id"]
    b["levels"][0]["label_outside"] = [{"text": "Odd Name", "at": [3.0, 4.0]}]
    b["warnings"] = list(b.get("warnings") or []) + ["f.dwg r6: room label 'Odd Name' at (539.20, -222.20) m lies outside the building (outside the plot)",
                                                     "f.dwg r6: room label 'Other' at (9.00, 9.00) m lies outside the building (outside the plot)"]
    f.write_text(json.dumps(b), encoding="utf-8")
    fs = [x for x in RCK.check(out)["findings"] if x["check"] == "RC6" and "lies outside the building" in x["message"]]
    mine = next(x for x in fs if "Odd Name" in x["message"])
    assert mine["level_id"] == lid and mine["claim"] == "label_outside" and mine["text"] == "Odd Name"
    assert mine["at"] == [3.0, 4.0], "building metres of the level's record, not the page metres of the warning's text"
    other = next(x for x in fs if "'Other'" in x["message"])
    assert other["level_id"] is None and "claim" not in other, "a warning with no record of its own carries no place: it cannot be refuted"
    assert not hasattr(RCK, "LABEL_OUTSIDE_RE"), "no regex over the warning text"


def test_m4_the_label_rules_take_evidence_of_the_findings_level_only():
    row = {"check": "RC6", "claim": "label_outside", "level": "L0", "message": "room label 'HOL' at (3.00, 3.00) m lies outside the building",
           "element_ids": [], "at": [3.0, 3.0], "text": "HOL"}
    cx = R3._cx3(sc=[row])
    cx.src.rooms["r_L1_hall"]["label"] = "HOL"
    assert R3._v3(cx, "sc001", ["r_L0_hall"])[0] != "rejected"
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L1_hall"])           # the same name on another storey: no LEVEL_FREE any more
    assert verdict == "rejected" and "not L0" in msg, msg
    nolevel = R3._cx3(sc=[dict(row, level=None)])
    verdict, msg, *_ = R3._v3(nolevel, "sc001", ["r_L0_hall"])
    assert verdict == "rejected", "a finding of no level has no evidence"
    from wenart.reading_agent import fit as FT

    assert not FT.LEVEL_FREE


def test_m4_a_level_record_of_outside_labels_passes_the_building_schema_and_moves_with_its_level():
    from wenart.ingest import parts_whole as PW

    recs = [{"text": "A", "at": [10.0, 20.0]}]
    PW.shift_records(recs, (2.0, 3.0))
    assert recs[0]["at"] == [8.0, 17.0], "shifted with the level's frame like every record of a level"
    import jsonschema

    schema = json.loads((R3.ROOT / "wenart" / "schema" / "building.schema.json").read_text(encoding="utf-8"))
    level = schema["$defs"]["level"] if "level" in schema.get("$defs", {}) else None
    assert level is not None and "label_outside" in json.dumps(level)
    assert jsonschema


# ---- M5: the area text of a drawn outdoor space is that space's, not the room an inferred floor makes under it (RC3)
def _terrace_page():
    from types import SimpleNamespace

    from wenart.ingest.generic.model import TextRun

    def run(text, x, y, h=0.2):
        return TextRun(id=f"t{x}_{y}", text=text, box=(x, y, x + 0.12 * len(text), y + h), height=h)
    return SimpleNamespace(texts=[run("ORTAK TERAS", 5.0, 5.4), run("15.20 m2", 5.0, 5.1)])


def _terrace_room(**kw):
    room = {"id": "r_L4_teras", "level_id": "L4", "label": "Teras", "label_raw": None, "room_type": "balcony", "inferred": True,
            "polygon": [[0, 0], [10, 0], [10, 8], [0, 8]], "area_computed": 68.0}
    room.update(kw)
    return room


def test_m5_the_area_text_of_a_drawn_terrace_is_not_compared_with_the_inferred_floor_under_it():
    from wenart import reading_check as RC

    page, tf = _terrace_page(), [1, 0, 0, 0, 1, 0]
    site = [{"id": "sa_L4_ortak_teras", "level_id": "L4", "anchor": [5.3, 5.5], "stated_area_m2": 15.2, "area_text": "15.20m²"}]
    assert not [f for f in RC.area_findings(page, tf, [_terrace_room()], "L4", [], site) if f["severity"] == "major"], "the drawn terrace keeps its own text"
    wrong = [f for f in RC.area_findings(page, tf, [_terrace_room()], "L4", [], []) if f["severity"] == "major"]
    assert wrong and "15.20" in wrong[0]["message"], "no drawn outdoor space states it: the inferred room is compared as before"
    far = [dict(site[0], anchor=[40.0, 40.0])]
    assert RC.area_findings(page, tf, [_terrace_room()], "L4", [], far), "an outdoor space elsewhere does not take the text"
    other = [dict(site[0], stated_area_m2=9.0)]
    assert RC.area_findings(page, tf, [_terrace_room()], "L4", [], other), "another stated area is another text"
    drawn = _terrace_room(label_raw="Teras", inferred=False)
    assert RC.area_findings(page, tf, [drawn], "L4", [], site), "a room the plan names (or a built one) is still checked against its text"


# ---- smaller fixes of the review
def test_small_the_off_plan_waiver_still_runs_the_rule_so_the_evidence_must_be_the_thing():
    cx = R3._cx3(loop=[{"kind": "lift_missing", "level": "L1", "place": [300.0, 300.0], "element_ids": []}])
    cx.p["loop_place_walls_min"] = 0
    cx.src.plan_footprint = lambda lid: (__import__("shapely.geometry", fromlist=["box"]).box(0, 0, 26, 6), 12)
    verdict, msg, checks, effect, _ = R3._v3(cx, "lf_001", ["r_L1_lift"])
    assert verdict != "rejected" and effect["place_check"]["state"] == "off_plan", msg
    verdict, msg, *_ = R3._v3(cx, "lf_001", ["r_L1_hall"])           # a hall is a drawn thing of the level, not a lift: the waiver does not make it evidence
    assert verdict == "rejected" and "not a lift" in msg, msg


def test_small_a_line_in_a_box_must_meet_the_building():
    from wenart.reading_agent import verify as VF

    near = R3._cx6([("A1", "WALL", (10.0, 0.0), (10.0, 4.0))])
    assert R3._line_role(near, R3._ibox())[0] != VF.REJECTED
    far = R3._cx6([("A1", "WALL", (20.0, 0.0), (20.0, 4.0))])
    verdict, msg, checks, effect, _ = R3._line_role(far, R3._ibox(19.0, -1.0, 21.0, 5.0))
    assert verdict == VF.REJECTED and "meets no wall" in msg and any(c["name"] == "meets_the_building" and not c["ok"] for c in checks), msg


def test_small_the_room_add_types_come_from_the_building_vocabulary_and_the_reaches_are_named():
    import inspect

    from wenart import building as B
    from wenart.reading_agent import fit as FT
    from wenart.reading_agent import params
    from wenart.reading_agent import schemas as SC

    assert set(SC.ROOM_ADD_TYPES) == (set(B.ROOM_TYPES) - {"other", "unknown"}) | set(SC.COMMERCIAL_ROOM_TYPES)   # round R4: a commercial unit is the one type the schema has no value for
    p = params()
    assert p["finding_neighbour_reach_m"] == 0.7 and p["line_box_meet_reach_m"] == 0.5
    assert "_neighbour_segments(cx, t, 0.7)" not in inspect.getsource(FT)


# ---- pass 2, B2: the second tier maps only what is the same drawn thing
def _two(draft_old, draft_new, qs_old, qs_new):
    from wenart.reading_agent import ident as ID

    return ID.identity(draft_old, qs_old), ID.identity(draft_new, qs_new)


def _levels(shift):
    return [{"id": "L0", "registration": {"shift_m": list(shift), "rotation_deg": 0.0}}]


def _reword(qs, dx=0.0, dy=0.0):
    return [dict(q, id=f"q{int(q['id'][1:]) + 1:03d}", why=q["why"] + " (worded with other numbers)",
                 place=[q["place"][0] + dx, q["place"][1] + dy] if q.get("place") else None) for q in qs]


def test_b2_a_reworded_question_maps_only_when_its_place_is_the_same_after_the_registrations():
    from wenart.reading_agent import ident as ID

    old, qs, draft = _ident()
    new = ID.identity(dict(draft, reading_commit="def"), _reword(qs, 0.2))
    doc, rec, bad = ID.bind(_file(q="q002", fp=old["fingerprint"]), new, old)
    assert not bad and doc["proposals"][0]["answer"]["question"] == "q003" and rec["loose"] == ["q002"] and not rec["gone"], "0.2 m: the same place"
    far = ID.identity(dict(draft, reading_commit="def"), _reword(qs, 5.0))
    doc, rec, bad = ID.bind(_file(q="q002", fp=old["fingerprint"]), far, old)
    assert doc["proposals"][0]["answer"]["question"] == "q002@gone" and rec["gone"] == ["q002"], "the wrong case: 5 m away is another thing"
    twin = _reword(qs, 0.2) + [dict(_reword(qs, 0.2)[1], id="q009")]            # two questions of the same place: no guess
    doc, rec, bad = ID.bind(_file(q="q002", fp=old["fingerprint"]), ID.identity(dict(draft, reading_commit="def"), twin), old)
    assert doc["proposals"][0]["answer"]["question"] == "q002@gone"
    # the other reading registered the level 3 m east and 2 m south: the same stair stands 3, -2 off in its building metres
    o, n = _two(dict(draft, levels=_levels((0.0, 0.0))), dict(draft, reading_commit="def", levels=_levels((3.0, -2.0))), qs, _reword(qs, 3.1, -2.0))
    doc, rec, bad = ID.bind(_file(q="q002", fp=o["fingerprint"]), n, o)
    assert doc["proposals"][0]["answer"]["question"] == "q003", "the registrations are composed"
    o, n = _two(dict(draft, levels=_levels((0.0, 0.0))), dict(draft, reading_commit="def", levels=_levels((3.0, -2.0))), qs, _reword(qs, 0.0, 0.0))
    doc, rec, bad = ID.bind(_file(q="q002", fp=o["fingerprint"]), n, o)
    assert doc["proposals"][0]["answer"]["question"] == "q002@gone", "the same building metres after another registration: 3.6 m apart"


def _completion_qs(measured_old, measured_new):
    qs = [{"id": "q001", "kind": "completion", "level": "L1", "region": "r1", "points_at": ["sl_L1"], "place": None, "why": "the slab grows",
           "draft_answer": {"rule": "slab_cover"}, "completion": "cp_1"}]
    d_old = {"reading_commit": "abc", "completions": [{"id": "cp_1", "measured": measured_old}], "self_check": {"findings": []}, "loop_findings": {"rows": []},
             "regions": [{"id": "r1", "file": "f.dwg", "box": [0.0, 0.0, 10000.0, 5000.0], "box_m": [10.0, 5.0]}]}
    d_new = dict(d_old, reading_commit="def", completions=[{"id": "cp_1", "measured": measured_new}])
    return d_old, d_new, qs, [dict(q, why="the slab grows (another number)") for q in qs]


def test_b2_a_completion_maps_when_the_region_and_the_measured_extent_are_the_same_and_not_otherwise():
    from wenart.reading_agent import ident as ID

    for old_m, new_m, ok in (({"added_m2": 52.7}, {"added_m2": 52.0}, True), ({"added_m2": 52.7}, {"added_m2": 17.0}, False),
                             (None, {"added_m2": 52.7}, False), ({"added_m2": 52.7}, None, False)):
        d_old, d_new, qo, qn = _completion_qs(old_m, new_m)
        o, n = ID.identity(d_old, qo), ID.identity(d_new, qn)
        doc, rec, bad = ID.bind(_file(q="q001", fp=o["fingerprint"]), n, o)
        got = doc["proposals"][0]["answer"]["question"]
        assert (got == "q001") is ok and (got.endswith("@gone") is not ok), (old_m, new_m, got)


def test_b2_a_question_with_no_place_needs_the_same_region_box():
    from wenart.reading_agent import ident as ID

    d_old, d_new, qo, qn = _completion_qs({"added_m2": 52.7}, {"added_m2": 52.7})
    d_new["regions"] = [dict(d_new["regions"][0], box=[0.0, 0.0, 10000.0, 5000.0])]
    o, n = ID.identity(d_old, qo), ID.identity(d_new, qn)
    assert ID.bind(_file(q="q001", fp=o["fingerprint"]), n, o)[0]["proposals"][0]["answer"]["question"] == "q001"
    d_new["regions"] = [dict(d_new["regions"][0], box=[8000.0, 0.0, 18000.0, 5000.0])]               # the region lies 8 m further east: another drawing
    n2 = ID.identity(d_new, qn)
    assert ID.bind(_file(q="q001", fp=o["fingerprint"]), n2, o)[0]["proposals"][0]["answer"]["question"] == "q001@gone"
    d_new["regions"] = []
    assert ID.bind(_file(q="q001", fp=o["fingerprint"]), ID.identity(d_new, qn), o)[0]["proposals"][0]["answer"]["question"] == "q001@gone", "no region box to compare"


def _finding_draft(rows, commit):
    return {"reading_commit": commit, "self_check": {"findings": rows}, "loop_findings": {"rows": []}}


def test_b2_a_finding_maps_by_its_place_or_its_elements_and_never_by_check_and_level_alone():
    from wenart.reading_agent import ident as ID

    base = {"check": "RC4", "level": "L0", "message": "m", "element_ids": ["w1"], "place": [1.0, 1.0]}
    o = ID.identity(_finding_draft([dict(base, id="sc001")], "abc"), [])
    def run(row):
        n = ID.identity(_finding_draft([dict(row, id="sc007")], "def"), [])
        return ID.bind(_file(fp=o["fingerprint"], finding="sc001"), n, o)[0]["proposals"][1]["answer"]["finding"]
    assert run(dict(base, message="another wording", place=[1.2, 1.0])) == "sc007", "the same place"
    assert run(dict(base, message="another wording", place=[9.0, 1.0], element_ids=["w1"])) == "sc001@gone", "check, level and ids are no proof of the place"
    gone = ID.identity(_finding_draft([dict(base, id="sc007", message="x", element_ids=["w9"], place=None)], "def"), [])
    assert ID.bind(_file(fp=o["fingerprint"], finding="sc001"), gone, o)[0]["proposals"][1]["answer"]["finding"] == "sc001@gone"
    noplace_old = ID.identity(_finding_draft([dict(base, id="sc001", place=None)], "abc"), [])
    same_ids = ID.identity(_finding_draft([dict(base, id="sc007", message="x", place=None)], "def"), [])
    assert ID.bind(_file(fp=noplace_old["fingerprint"], finding="sc001"), same_ids, noplace_old)[0]["proposals"][1]["answer"]["finding"] == "sc007"
    nothing = ID.identity(_finding_draft([dict(base, id="sc001", place=None, element_ids=[])], "abc"), [])
    other = ID.identity(_finding_draft([dict(base, id="sc007", message="x", place=None, element_ids=[])], "def"), [])
    assert ID.bind(_file(fp=nothing["fingerprint"], finding="sc001"), other, nothing)[0]["proposals"][1]["answer"]["finding"] == "sc001@gone"


# ---- pass 2, B3: a finding named by its question id goes through the question map first
def test_b3_a_finding_named_by_its_question_id_maps_through_the_question_map():
    from wenart.reading_agent import ident as ID

    old, qs, draft = _ident()
    new = ID.identity(dict(draft, reading_commit="def"), _reword(qs, 0.2))            # q002 of the old packet is q003 of the new one
    doc, rec, bad = ID.bind(_file(fp=old["fingerprint"], finding="q002"), new, old)
    assert doc["proposals"][1]["answer"]["finding"] == "q003" and not bad
    far = ID.identity(dict(draft, reading_commit="def"), _reword(qs, 5.0))
    doc, rec, bad = ID.bind(_file(fp=old["fingerprint"], finding="q002"), far, old)
    assert doc["proposals"][1]["answer"]["finding"] == "q002@gone", "the question has no counterpart: nor has the finding it names"


# ---- pass 2, smaller: the file and --reader-packet name one packet; a file with no packet field is refused on the command line
def test_pass2_the_file_and_the_reader_packet_must_name_the_same_packet_and_an_unnamed_file_needs_a_flag():
    from wenart.reading_agent import ident as ID

    old, qs, draft = _ident()
    new = ID.identity(dict(draft, reading_commit="def"), _reword(qs, 0.0))
    doc, rec, bad = ID.bind(_file(fp="0" * 12), new, old)
    assert bad and "--reader-packet" in bad[0], "the file names one packet, --reader-packet another"
    doc, rec, bad = ID.bind(_file(), new, old, allow_unnamed=False)
    assert bad and "no packet" in bad[0] and "--allow-unnamed-packet" in bad[0]
    doc, rec, bad = ID.bind(_file(), new, old, allow_unnamed=True)
    assert not bad and rec["checked"] is True, "allowed: the ids are taken for the reader packet's"
    assert not ID.bind(_file(fp=new["fingerprint"]), new, None, allow_unnamed=False)[2]
    assert "used: dict" not in __import__("inspect").getsource(ID), "the dead `used` map is gone"


def test_pass2_verify_refuses_an_unnamed_file_unless_it_is_allowed(reading, tmp_path):
    from wenart.reading_agent import verify as VF

    out = tmp_path / PROJECT
    PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w", ingest=lambda project, w: reading)
    f = tmp_path / "proposals.json"
    f.write_text(json.dumps({"model": "m", "round": 1, "project": PROJECT, "proposals": [
        {"id": "p001", "kind": "region_class", "points_at": ["r1"], "answer": {"class": "floor_plan"}, "reason": "r", "confidence": 0.5}]}), encoding="utf-8")
    res = VF.verify(PROJECT, out, f, tmp_path / "r1", projects_dir=PROJECTS, allow_unnamed_packet=False)
    assert res["rejected_whole"] and "no packet" in res["rejected_whole"][0] and not res["verdicts"]
    res = VF.verify(PROJECT, out, f, tmp_path / "r2", projects_dir=PROJECTS, allow_unnamed_packet=True)
    assert not res["rejected_whole"] and res["packet_identity"]["checked"] is False


# ---- pass 2, fix 4: the roof branch never measures against the plan hull of the storey
def test_pass2_a_roof_with_no_outline_in_the_reading_is_not_measured_and_the_plan_hull_is_no_roof():
    from wenart.reading_agent import verify as VF

    verdict, msg, *_ = _top3(completions=[_ROOF], roof=None)             # the planner's flat roof: its outline is derived at the build
    assert verdict == VF.REJECTED and "not measured" in msg, msg
    verdict, msg, checks, effect, _ = _top3(completions=[_ROOF], roof=None, arrival=True)     # rule on: nothing is measured, nothing above can cover it: the arrival
    assert verdict == VF.INFERRED and effect["top_of_measured"]["top_storey_arrival"], msg
    carried = dict(_ROOF, measured={"outline": R3._sq(0, 0, 10, 10)})     # a completion that carries its polygon is measured
    verdict, msg, checks, effect, _ = _top3(completions=[carried], roof=None)
    assert verdict == VF.FROM_DOCUMENTS and effect["top_of_measured"]["top_storey"]["roof_share"] >= 0.99, msg
    elsewhere = dict(_ROOF, measured={"outline": R3._sq(20, 20, 30, 30)})
    assert _top3(completions=[elsewhere], roof=None)[0] == VF.REJECTED


def test_pass2_the_literals_of_the_core_share_and_the_door_class_bin_are_named_thresholds():
    import inspect

    from wenart.reading_agent import fit as FT
    from wenart.reading_agent import params
    from wenart.reading_agent import verify as VF

    p = params()
    assert p["top_cover_core_share"] == 0.5 and p["finding_door_class_bin_m"] == 0.05
    assert "0.5 * stair_polygon" not in inspect.getsource(VF) and "/ 0.05" not in inspect.getsource(FT.door_class)


# ---- pass 2, fix 6: the tag heights are the ingest's own
def test_pass2_the_tag_heights_of_the_merge_are_read_from_the_ingest_not_copied():
    from wenart.ingest.generic import core as GC
    from wenart.reading_agent import params
    from wenart.reading_agent import verify as VF

    assert VF.tag_heights_m() == (GC.DOOR_TAG_MIN_H_CM / 100.0, GC.DOOR_TAG_LOW_H_CM / 100.0)
    assert "merge_tag_door_min_h_m" not in params() and "merge_tag_window_max_h_m" not in params(), "no second copy of the numbers"
    assert VF.tag_kind({"h": GC.DOOR_TAG_MIN_H_CM / 100.0}, {}) == "door" and VF.tag_kind({"h": GC.DOOR_TAG_LOW_H_CM / 100.0 - 0.01}, {}) == "window"
    assert VF.tag_kind({"h": (GC.DOOR_TAG_MIN_H_CM + GC.DOOR_TAG_LOW_H_CM) / 200.0}, {}) is None, "between the two: no kind"


# ---- pass 2, fix 7: a follower plan moves with its target, and of two moved regions of one level the first gives the level's shift
def test_pass2_a_plan_laid_on_the_stairs_of_a_pinned_plan_gets_the_pin_of_its_level():
    from shapely.geometry import Polygon

    from tests import test_roundR2_reading_agent_20261209 as R2
    from wenart.ingest import agent_reading as AGR

    box = {"r1": (0, 0, 10, 10), "r2": (30, 0, 40, 10), "r3": (60, 0, 70, 10), "r4": (90, 0, 100, 10)}
    ref = R2._fake_region("r1", [1, 0, 0, 0, 1, 0], None, "L0", 0, "Zemin Kat", box=box["r1"])
    mid = R2._fake_region("r2", [1, 0, 2.0, 0, 1, 0.0], None, "L-1", -1, "Bodrum", box=box["r2"])
    fol = R2._fake_region("r4", [1, 0, 7.0, 0, 1, 3.0], Polygon([(0, 0), (4, 0), (4, 4), (0, 4)]), "L-1b", -1, "Bodrum 2", box=box["r4"])
    fol.registration = {"method": "stair_layer", "rotation_deg": 0.0, "shift_m": [7.0, 3.0], "residual_m": 0.5, "matched": 3,
                        "stair_layer": {"target": "r2", "share": 0.9, "second": 0.1, "points": 40}}
    pins = {"project": "x", "decisions": [R2._decision("d0", ref, mid, [5.0, 5.0], [5.0, 5.0], "ta0", "tb0")]}
    out = AGR.pin_registration([ref, mid, fol], ref, {"r4": fol.outline}, pins, [])
    assert {o["outcome"] for o in out} == {"applied"}, out
    shifts = AGR.pinned_shifts(out)
    assert shifts["L-1"] == pytest.approx((-2.0, 0.0)) and shifts["L-1b"] == pytest.approx((-2.0, 0.0)), "the follower's level moves with it"
    assert "L-1b" not in AGR.pinned_shifts([dict(o, changed={k: v for k, v in o["changed"].items() if k != "followers"}) for o in out]), \
        "the wrong case: with no follower record the level's additions would stay where the packet had them"


def test_pass2_of_two_moved_regions_of_one_level_the_first_gives_the_shift_as_the_verifier_composes_it():
    from wenart.ingest import agent_reading as AGR

    def anchor(region, shift):
        return {"op": "stacking_anchor", "outcome": "applied", "changed": {"shift_m": list(shift), "level": "L1", "regions": [region], "followers": []}}

    assert AGR.pinned_shifts([anchor("r9", (1.0, 0.0)), anchor("r4", (5.0, 5.0))]) == {"L1": (5.0, 5.0)}, "r4 comes before r9 (compose_pins sorts its regions)"
    assert AGR.pinned_shifts([anchor("r4", (5.0, 5.0)), anchor("r9", (1.0, 0.0))]) == {"L1": (5.0, 5.0)}, "and the order of the outcomes does not matter"


# ---- pass 2, fix 8: the 1 % tolerance of the site area text is a named constant
def test_pass2_the_site_area_text_tolerance_is_named_and_a_text_of_another_area_is_not_the_sites():
    from wenart import reading_check as RCK

    site = [{"anchor": [10.0, 10.0], "stated_area_m2": 15.2}]
    assert RCK.SITE_AREA_TEXT_TOL == 0.01
    assert RCK._site_area_text(site, 15.2, (10.5, 10.0)) and RCK._site_area_text(site, 15.3, (10.5, 10.0)), "within the named tolerance"
    assert not RCK._site_area_text(site, 15.6, (10.5, 10.0)), "the wrong case: 2.6 % off is another area"
    assert not RCK._site_area_text(site, 15.2, (14.0, 10.0)), "and another place is another text"


# ---- cause 1 (after pass 2): the identity of a question or finding holds no id of the packet's own numbering
def _numbered_packet(shift=0):
    """A packet of self-check findings and the questions about them; ``shift`` numbers every finding that many places later (a finding came in above)."""
    rows = [{"id": f"sc{k + 1 + shift:03d}", "check": "RC11", "severity": "major", "level": "L0", "message": f"opening o{k} is too narrow",
             "element_ids": [f"o{k}"], "place": [float(k), 2.0], "rule": "narrow"} for k in range(4)]
    rows.append({"id": f"sc{5 + shift:03d}", "check": "RC7", "severity": "minor", "level": "L0", "message": "place 3: room label 'A' at (1, 1) m in no closed face",
                 "element_ids": [], "place": 3, "at": [1.0, 1.0], "text": "A", "claim": "label_in_no_face"})
    qs = [{"id": f"q{k + 1 + shift:03d}", "kind": "self_check", "level": "L0", "points_at": r["element_ids"], "place": r.get("at") or r["place"],
           "why": r["message"], "finding": r["id"], "draft_answer": {"check": r["check"], "severity": r["severity"], "finding": r["id"]}}
          for k, r in enumerate(rows)]
    draft = {"reading_commit": "abc", "self_check": {"findings": rows}, "loop_findings": {"rows": []}}
    return draft, qs


def test_cause1_a_packet_whose_findings_are_numbered_one_later_maps_every_question_and_finding():
    from wenart.reading_agent import ident as ID

    (d0, q0), (d1, q1) = _numbered_packet(0), _numbered_packet(1)
    old, new = ID.identity(d0, q0), ID.identity(d1, q1)
    assert sorted(old["question_prints"].values()) == sorted(new["question_prints"].values()), "no question print holds a finding id"
    assert sorted(old["finding_prints"].values()) == sorted(new["finding_prints"].values()), "no finding print holds its own id or the number of its place"
    assert old["fingerprint"] != new["fingerprint"], "the fingerprint holds the numbering: the same prints numbered one later are another packet"
    doc = {"model": "m", "round": 1, "project": "p", "packet": {"fingerprint": old["fingerprint"]}, "proposals": []}
    for k, q in enumerate(q0):
        doc["proposals"].append({"id": f"a{k}", "kind": "question_answer", "points_at": ["x"], "answer": {"question": q["id"], "as": "keep"}, "reason": "r", "confidence": 0.5})
        doc["proposals"].append({"id": f"b{k}", "kind": "finding_verdict", "points_at": ["x"], "answer": {"finding": d0["self_check"]["findings"][k]["id"],
                                 "verdict": "false", "because": "b"}, "reason": "r", "confidence": 0.5})
    out, rec, bad = ID.bind(doc, new, old)
    assert not bad and not rec["gone"], rec["gone"]
    got = [(p["answer"].get("question") or p["answer"].get("finding")) for p in out["proposals"]]
    assert got == [x for k in range(len(q0)) for x in (q1[k]["id"], d1["self_check"]["findings"][k]["id"])]
    assert not rec.get("loose"), "every one maps by its exact print"


def test_cause1_the_loose_key_holds_no_packet_id_and_a_question_of_another_check_or_thing_still_does_not_map():
    from wenart.reading_agent import ident as ID

    d0, q0 = _numbered_packet(0)
    d1, q1 = _numbered_packet(1)
    assert ID.question_loose(q0[1]) == ID.question_loose(q1[1]), "only the finding id differs: the same loose key"
    q1[1] = dict(q1[1], why="another text", place=[1.2, 2.0])               # reworded, 0.2 m off: the loose tier maps it
    q1[2] = dict(q1[2], draft_answer={"check": "RC9", "severity": "major", "finding": "sc004"})        # another check
    q1[3] = dict(q1[3], points_at=["o9"])                                    # another drawn thing
    old, new = ID.identity(d0, q0), ID.identity(d1, q1)
    doc = {"model": "m", "round": 1, "project": "p", "packet": {"fingerprint": old["fingerprint"]}, "proposals": [
        {"id": f"a{k}", "kind": "question_answer", "points_at": ["x"], "answer": {"question": q0[k]["id"], "as": "keep"}, "reason": "r", "confidence": 0.5}
        for k in (1, 2, 3)]}
    out, rec, bad = ID.bind(doc, new, old)
    got = [p["answer"]["question"] for p in out["proposals"]]
    assert got == [q1[1]["id"], f"{q0[2]['id']}@gone", f"{q0[3]['id']}@gone"] and rec["loose"] == [q0[1]["id"]], got
    f_old, f_new = ID.identity(d0, q0), ID.identity(dict(d1, self_check={"findings": [dict(r, check="RC12") for r in d1["self_check"]["findings"]]}), q1)
    assert set(f_old["finding_loose"].values()).isdisjoint(f_new["finding_loose"].values()), "another check is another finding group"


# ---- cause 2 (after pass 2), reviewed: an RC7 label is a text with a DRAWN extent, never the crop box
def _outline(x0, y0, x1, y1):
    from shapely.geometry import box

    return box(x0, y0, x1, y1)


def test_cause2_a_label_whose_place_lies_in_the_texts_outline_fits_and_one_that_misses_it_does_not():
    def cx_with(poly, at=(40.0, 40.0)):
        cx = _rc7_cx(_kitchen(level="L0", bpoints=[(40.2, 40.0)]), at=at)
        cx.src.text_outline = lambda t: poly
        return cx

    verdict, msg, checks, effect, _ = R3._v3(cx_with(_outline(39.6, 39.9, 41.2, 40.3)), "sc001", ["TEXT:1"])
    assert verdict != "rejected" and effect["fit_rule"] == "RC7:label_in_no_face", "0.2 m off the anchor, inside the outline: " + msg
    verdict, msg, *_ = R3._v3(cx_with(_outline(40.15, 40.2, 40.3, 40.3)), "sc001", ["TEXT:1"])
    assert verdict == "rejected" and "outside the drawn extent" in msg, "an outline that misses the place by more than the tolerance: " + msg
    verdict, msg, *_ = R3._v3(cx_with(_outline(39.6, 39.9, 41.2, 40.3), at=(40.0, 41.0)), "sc001", ["TEXT:1"])
    assert verdict == "rejected", "1 m above the outline is another text"
    cx = _rc7_cx(_kitchen(level="L0", bpoints=[(40.03, 40.0)]), at=(40.0, 40.0))
    assert R3._v3(cx, "sc001", ["TEXT:1"])[0] != "rejected", "no outline: the anchor within finding_mark_tol_m, as before"


def _real_text_source(rotated=False, text="KITCHEN", **attribs):
    """A Source over a real ezdxf TEXT (height 25 drawing units, 0.01 m per unit) at (4000, 4000): building (40, 40), or turned a quarter."""
    from types import SimpleNamespace

    import ezdxf

    from wenart.reading_agent.source import Source

    doc = ezdxf.new()
    e = doc.modelspace().add_text(text, dxfattribs=dict({"height": 25.0, "insert": (4000.0, 4000.0)}, **attribs))
    s = Source.__new__(Source)
    s.regions = {"r1": {"file": "f.dxf", "box": [0.0, 0.0, 9000.0, 9000.0], "level": {"id": "L0"}, "metres_per_unit": 0.01}}
    s.levels = {"L0": {"id": "L0", "region_id": "r1"}}
    s.doc = lambda file: SimpleNamespace(doc=doc)
    s.docs = lambda: [("f.dxf", s.doc("f.dxf"))]
    fr = SimpleNamespace(metres_per_unit=0.01, region_id="r1",
                         to_building=(lambda p: (80.0 - p[1] * 0.01, p[0] * 0.01)) if rotated else (lambda p: (p[0] * 0.01, p[1] * 0.01)))
    s.frame = lambda lid: fr
    return s, e.dxf.handle


def _real_verdict(s, handle, at, label="Kitchen"):
    thing = s.entity_thing(f"TEXT:{handle}")
    cx = _rc7_cx(thing, at=at, label=label)
    cx.src.text_outline = s.text_outline
    cx.src.texts_in = lambda f, b, limit=0: _table_texts(thing.points[0][0], thing.points[0][1], 200.0)          # the schedule rows stand in the text's own column
    return R3._v3(cx, "sc001", ["TEXT:1"])


def test_cause2_a_real_ezdxf_text_has_its_drawn_extent_not_the_crop_square_round_its_insertion_point():
    s, h = _real_text_source()
    t = s.entity_thing(f"TEXT:{h}")
    assert t.box[2] - t.box[0] == pytest.approx(2 * 25.0 * 9), "the Thing's box is the crop square (half side height x (letters + 2) = 2.25 m)"
    out = s.text_outline(t)
    assert out.bounds == pytest.approx((40.0, 40.0, 40.0 + 7 * 0.25 * 0.6, 40.25)), "'KITCHEN': seven letters of a 0.25 m character, 0.6 wide each"
    verdict, msg, checks, effect, _ = _real_verdict(s, h, (40.5, 40.1))
    assert verdict != "rejected" and effect["fit_rule"] == "RC7:label_in_no_face", msg
    verdict, msg, *_ = _real_verdict(s, h, (40.5, 41.5))                     # 1.25 m above the text: inside the old crop square, 1 m beyond the drawn extent
    assert verdict == "rejected" and "outside the drawn extent" in msg, msg
    verdict, msg, *_ = _real_verdict(s, h, (42.0, 40.1))                     # 1 m past the end of the text
    assert verdict == "rejected", msg


def test_cause2_the_extent_follows_the_alignment_the_rotation_and_a_turned_level():
    from wenart.reading_agent import params

    s, h = _real_text_source(halign=1, valign=2, align_point=(4000.0, 4000.0))          # centred on the point
    assert s.text_outline(s.entity_thing(f"TEXT:{h}")).bounds == pytest.approx((40.0 - 0.525, 40.0 - 0.125, 40.0 + 0.525, 40.0 + 0.125))
    s, h = _real_text_source(rotated=True)                                              # the level is turned a quarter: the width runs along building y
    b = s.text_outline(s.entity_thing(f"TEXT:{h}")).bounds
    assert b == pytest.approx((40.0 - 0.25, 40.0, 40.0, 40.0 + 1.05))
    assert _real_verdict(s, h, (39.9, 40.5))[0] != "rejected", "inside along the turned width"
    assert _real_verdict(s, h, (40.5, 40.1))[0] == "rejected", "the unturned box would hold this place: the turned one does not"
    s, h = _real_text_source(rotation=90.0)
    assert s.text_outline(s.entity_thing(f"TEXT:{h}")).bounds == pytest.approx((40.0 - 0.25, 40.0, 40.0, 40.0 + 1.05)), "a text turned in the drawing"
    p = params()
    assert p["finding_label_box_tol_m"] == 0.1 and p["finding_text_width_per_height"] == 0.6


def test_cause1_a_field_a_later_commit_adds_to_a_finding_does_not_make_it_another_finding():
    from wenart.reading_agent import ident as ID

    # the older shape of an RC7 row, and the current one (with its place, text and claim, and "at (x, y) m" in its message)
    shapes = [({"id": "sc091", "check": "RC7", "severity": "minor", "level": "L-2", "message": "place 4: room label 'DEPO' in no closed face", "element_ids": [],
                "place": 4},
               {"id": "sc093", "check": "RC7", "severity": "minor", "level": "L-2", "message": "place 5: room label 'DEPO' in no closed face", "element_ids": [],
                "place": 5, "at": [21.53, -1.12], "text": "DEPO", "claim": "label_in_no_face", "kind": "label_in_no_face"}),
              ({"id": "sc091", "check": "RC7", "severity": "minor", "level": "L-2", "message": "place 4: room label 'DEPO' at (21.53, -1.12) m in no closed face",
                "element_ids": [], "place": 4, "at": [21.53, -1.12]},
               {"id": "sc093", "check": "RC7", "severity": "minor", "level": "L-2", "message": "place 5: room label 'DEPO' at (21.53, -1.12) m in no closed face",
                "element_ids": [], "place": 5, "at": [21.53, -1.12], "text": "DEPO", "claim": "label_in_no_face", "kind": "label_in_no_face"})]
    for row, later in shapes:
        old = ID.identity({"reading_commit": "a", "self_check": {"findings": [row]}, "loop_findings": {"rows": []}}, [])
        new = ID.identity({"reading_commit": "b", "self_check": {"findings": [later]}, "loop_findings": {"rows": []}}, [])
        doc = {"model": "m", "round": 1, "project": "p", "packet": {"fingerprint": old["fingerprint"]}, "proposals": [
            {"id": "b", "kind": "finding_verdict", "points_at": ["x"], "answer": {"finding": "sc091", "verdict": "false", "because": "b"}, "reason": "r", "confidence": 0.5}]}
        out, rec, bad = ID.bind(doc, new, old)
        assert out["proposals"][0]["answer"]["finding"] == "sc093", "the place number and the fields a later commit added do not make another finding"
        other = ID.identity({"reading_commit": "b", "self_check": {"findings": [dict(later, check="RC9")]}, "loop_findings": {"rows": []}}, [])
        out, rec, bad = ID.bind(doc, other, old)
        assert out["proposals"][0]["answer"]["finding"] == "sc091@gone", "another check is another finding"


# ---- review B2: a packet made before the formula changed still binds the proposals written for it
def test_review_b2_a_packet_with_an_older_stored_fingerprint_binds_its_own_proposals_file(reading, tmp_path):
    from wenart.reading_agent import ident as ID
    from wenart.reading_agent import verify as VF

    out = tmp_path / PROJECT
    m = PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w", ingest=lambda project, w: reading)
    assert m["fingerprint"].startswith(f"i{ID.VERSION}-"), "the fingerprint carries the version of the formula"
    pj = json.loads((out / "packet.json").read_text(encoding="utf-8"))
    pj["fingerprint"] = "bd34797eaba8"                                      # what the code of an earlier commit wrote
    (out / "packet.json").write_text(json.dumps(pj), encoding="utf-8")
    assert ID.of_folder(out)["fingerprint"] == "bd34797eaba8" and ID.of_folder(out)["computed_fingerprint"].startswith(f"i{ID.VERSION}-")

    def file_for(fp):
        f = tmp_path / f"p_{fp[:4]}.json"
        f.write_text(json.dumps({"model": "m", "round": 1, "project": PROJECT, "packet": {"fingerprint": fp}, "proposals": [
            {"id": "p001", "kind": "region_class", "points_at": ["r1"], "answer": {"class": "floor_plan"}, "reason": "r", "confidence": 0.5}]}), encoding="utf-8")
        return f

    res = VF.verify(PROJECT, out, file_for("bd34797eaba8"), tmp_path / "r1", projects_dir=PROJECTS)
    assert not res["rejected_whole"] and res["packet_identity"]["match"] is True and len(res["verdicts"]) == 1
    res = VF.verify(PROJECT, out, file_for("bd34797eaba8"), tmp_path / "r2", projects_dir=PROJECTS, reader_packet=out)
    assert not res["rejected_whole"] and res["packet_identity"]["match"] is True, "the same folder as the reader's packet"
    res = VF.verify(PROJECT, out, file_for("0" * 12), tmp_path / "r3", projects_dir=PROJECTS)
    assert res["rejected_whole"] and "written for packet" in res["rejected_whole"][0], "the wrong case: a fingerprint that is not the packet's"


# ---- review S1: identical prints are matched by position only when both packets hold as many
def test_review_s1_identical_prints_map_by_position_only_when_both_packets_hold_the_same_count():
    from wenart.reading_agent import ident as ID

    def row(i):
        return {"id": f"sc{i:03d}", "check": "RC7", "severity": "minor", "level": "L0", "message": "room label 'WC' in no closed face", "element_ids": [], "place": None}

    def packet(ids, commit):
        return ID.identity({"reading_commit": commit, "self_check": {"findings": [row(i) for i in ids]}, "loop_findings": {"rows": []}}, [])

    def bound(old, new, name):
        doc = {"model": "m", "round": 1, "project": "p", "packet": {"fingerprint": old["fingerprint"]}, "proposals": [
            {"id": "p1", "kind": "finding_verdict", "points_at": ["x"], "answer": {"finding": name, "verdict": "false", "because": "b"}, "reason": "r", "confidence": 0.5}]}
        out, rec, bad = ID.bind(doc, new, old)
        return out["proposals"][0]["answer"]["finding"]

    old = packet([1, 2], "a")
    assert old["finding_prints"]["sc001"] == old["finding_prints"]["sc002"], "two rows of one print"
    assert bound(old, packet([3, 4], "b"), "sc001") == "sc003" and bound(old, packet([3, 4], "b"), "sc002") == "sc004", "two and two: by position"
    assert bound(old, packet([4], "b"), "sc001") == "sc001@gone" and bound(old, packet([4], "b"), "sc002") == "sc002@gone", \
        "the wrong case: two old rows, one new: the surplus never lands on the last"
    assert bound(packet([1], "a"), packet([5, 6], "b"), "sc001") == "sc001@gone", "one old row, two new: no guess either"


# ---- review S2: two rules of one check are two questions
def _rc3_packet(rules, shift=0):
    rows = [{"id": f"sc{k + 1 + shift:03d}", "check": "RC3", "severity": "major", "level": "L0", "message": f"r_L0_3: {rule.replace('_', ' ')} problem", "element_ids": ["r_L0_3"],
             "place": None, "rule": rule, "kind": rule} for k, rule in enumerate(rules)]
    qs = [{"id": f"q{k + 1 + shift:03d}", "kind": "self_check", "level": "L0", "points_at": ["r_L0_3"], "place": None, "why": r["message"], "finding": r["id"],
           "draft_answer": {"check": "RC3", "severity": "major", "finding": r["id"]}} for k, r in enumerate(rows)]
    regions = [{"id": "r1", "file": "f.dwg", "box": [0.0, 0.0, 1000.0, 1000.0], "box_m": [10.0, 10.0]}]
    return {"reading_commit": "abc", "self_check": {"findings": rows}, "loop_findings": {"rows": []}, "regions": regions}, [dict(q, region="r1") for q in qs]


def test_review_s2_a_question_of_one_rule_never_maps_to_a_question_of_another_rule_of_the_same_check():
    from wenart.reading_agent import ident as ID

    d0, q0 = _rc3_packet(["area_text"])
    d1, q1 = _rc3_packet(["too_small"], shift=4)                       # the area_text finding is gone, a too_small one stands on the same room
    old, new = ID.identity(d0, q0), ID.identity(d1, q1)
    doc = {"model": "m", "round": 1, "project": "p", "packet": {"fingerprint": old["fingerprint"]}, "proposals": [
        {"id": "a", "kind": "question_answer", "points_at": ["x"], "answer": {"question": "q001", "as": "keep"}, "reason": "r", "confidence": 0.5},
        {"id": "b", "kind": "finding_verdict", "points_at": ["x"], "answer": {"finding": "sc001", "verdict": "false", "because": "b"}, "reason": "r", "confidence": 0.5}]}
    out, rec, bad = ID.bind(doc, new, old)
    assert out["proposals"][0]["answer"]["question"] == "q001@gone" and out["proposals"][1]["answer"]["finding"] == "sc001@gone", \
        "the wrong case: the keep answer must not land on the other rule's question, nor the verdict on its finding"
    d2, q2 = _rc3_packet(["too_small", "area_text"], shift=4)          # both stand now: the area_text one is q006 / sc006
    out, rec, bad = ID.bind(doc, ID.identity(d2, q2), old)
    assert out["proposals"][0]["answer"]["question"] == "q006" and out["proposals"][1]["answer"]["finding"] == "sc006", rec


def test_review_s2_a_rule_a_later_commit_adds_to_a_check_does_not_split_its_identities():
    from wenart.reading_agent import ident as ID

    d0, q0 = _rc3_packet(["area_text"])
    for r in d0["self_check"]["findings"]:
        r.pop("rule"), r.pop("kind")                                    # an earlier commit's draft: neither key
    d1, q1 = _rc3_packet(["area_text"], shift=2)
    old, new = ID.identity(d0, q0), ID.identity(d1, q1)
    doc = {"model": "m", "round": 1, "project": "p", "packet": {"fingerprint": old["fingerprint"]}, "proposals": [
        {"id": "a", "kind": "question_answer", "points_at": ["x"], "answer": {"question": "q001", "as": "keep"}, "reason": "r", "confidence": 0.5},
        {"id": "b", "kind": "finding_verdict", "points_at": ["x"], "answer": {"finding": "sc001", "verdict": "false", "because": "b"}, "reason": "r", "confidence": 0.5}]}
    out, rec, bad = ID.bind(doc, new, old)
    assert out["proposals"][0]["answer"]["question"] == "q003" and out["proposals"][1]["answer"]["finding"] == "sc003", rec


def test_review_s2_the_draft_writes_the_kind_of_every_self_check_row_and_a_drawn_id_in_a_draft_answer_stays():
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import ident as ID

    rows = DR.check_rows({"findings": [{"check": "RC3", "severity": "major", "level_id": "L0", "message": "m", "rule": "area_text"},
                                       {"check": "RC9", "severity": "major", "level_id": "L0", "message": "m"},
                                       {"check": "RC7", "severity": "minor", "level_id": "L0", "message": "m", "claim": "label_in_no_face"}]})
    assert all("kind" in r for r in rows) and sorted(str(r["kind"]) for r in rows) == ["None", "area_text", "label_in_no_face"]
    a = {"kind": "region_split", "level": "L0", "points_at": ["r1"], "why": "w", "draft_answer": {"titles": [{"id": "TEXT:AB", "text": "A"}], "finding": "sc001"}}
    b = dict(a, draft_answer={"titles": [{"id": "TEXT:CD", "text": "A"}], "finding": "sc009"})
    assert ID.question_print(a) != ID.question_print(b) and ID.question_loose(a) != ID.question_loose(b), "a drawn title id is part of the identity"
    assert ID.question_print(a) == ID.question_print(dict(a, draft_answer={"titles": [{"id": "TEXT:AB", "text": "A"}], "finding": "sc009"}))


# ---- review (smaller): a refuted finding is found again without the number its check gave its place
def test_review_a_refuted_rc7_finding_is_found_again_when_the_place_numbers_shift():
    from wenart import reading_check as RCK
    from wenart.reading_agent import verify as VF

    row = {"id": "sc091", "check": "RC7", "severity": "minor", "level": "L-2", "message": "place 4: room label 'DEPO' at (21.53, -1.12) m in no closed face",
           "element_ids": [], "place": 4, "at": [21.53, -1.12]}
    fp = VF.finding_print("self_check", row)
    assert fp["message"] == "room label 'DEPO' at (21.53, -1.12) m in no closed face" and fp["place"] == 4, "the stored fingerprint holds no place number in its message"
    verdict = {"id": "p1", "finding": "sc091", "verdict": "false", "because": "b", "evidence": ["TEXT:1"], "fingerprint": fp}
    shifted = {"check": "RC7", "level_id": "L-2", "message": "place 7: room label 'DEPO' at (21.53, -1.12) m in no closed face", "place": 7}
    res = RCK.agent_verdicts([dict(shifted)], {"agent_finding_verdicts": [verdict]})
    assert res["matched"] and not res["unmatched"], "the place is now number 7: the same finding"
    other = dict(shifted, message="place 7: room label 'OTOPARK' at (19.74, -1.12) m in no closed face")
    res = RCK.agent_verdicts([other], {"agent_finding_verdicts": [verdict]})
    assert res["unmatched"] and not res["matched"], "the wrong case: another label is another finding"
    older = dict(verdict, fingerprint=dict(fp, message="place 4: " + fp["message"]))          # a file published before: the full message
    res = RCK.agent_verdicts([dict(shifted)], {"agent_finding_verdicts": [older]})
    assert res["matched"], "a stored fingerprint with the full message still matches"


# ---- review pass 3, B2': a stored fingerprint is trusted only for a legacy formula that names the packet's own files
def _stale_setup(reading, tmp_path):
    out = tmp_path / PROJECT
    out.parent.mkdir(parents=True, exist_ok=True)
    PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w", ingest=lambda project, w: reading)
    return out


def _file_for(tmp_path, fp):
    f = tmp_path / f"pf_{fp[:6]}.json"
    f.write_text(json.dumps({"model": "m", "round": 1, "project": PROJECT, "packet": {"fingerprint": fp}, "proposals": [
        {"id": "p001", "kind": "region_class", "points_at": ["r1"], "answer": {"class": "floor_plan"}, "reason": "r", "confidence": 0.5}]}), encoding="utf-8")
    return f


def test_review_b2prime_a_copied_packet_json_of_this_formula_is_refused(reading, tmp_path):
    """The wrong case: packet B holds other numbering than packet A, A's packet.json is copied into B: the file written for A must not bind to B."""
    from wenart.reading_agent import ident as ID
    from wenart.reading_agent import verify as VF

    a = _stale_setup(reading, tmp_path / "a")
    b = tmp_path / "b"
    shutil.copytree(a, b)
    draft = json.loads((b / "draft.json").read_text(encoding="utf-8"))
    rows = draft["self_check"]["findings"]
    assert len(rows) >= 2, "the fixture has findings to renumber"
    rows[0]["id"], rows[1]["id"] = rows[1]["id"], rows[0]["id"]                   # the other numbering
    (b / "draft.json").write_text(json.dumps(draft), encoding="utf-8")
    fp_a = json.loads((a / "packet.json").read_text(encoding="utf-8"))["fingerprint"]
    assert ID.of_folder(b).get("stale") and ID.of_folder(b)["fingerprint"] != fp_a
    res = VF.verify(PROJECT, b, _file_for(tmp_path, fp_a), tmp_path / "r1", projects_dir=PROJECTS)
    assert res["rejected_whole"] and "files changed" in res["rejected_whole"][0], res["rejected_whole"]
    res = VF.verify(PROJECT, a, _file_for(tmp_path, fp_a), tmp_path / "r2", projects_dir=PROJECTS)
    assert not res["rejected_whole"] and res["packet_identity"]["match"] is True, "the packet's own file still binds"
    res = VF.verify(PROJECT, a, _file_for(tmp_path, fp_a), tmp_path / "r3", projects_dir=PROJECTS, reader_packet=b)
    assert res["rejected_whole"] and "--reader-packet" in res["rejected_whole"][0], "a stale reader packet is refused as well"


def test_review_b2prime_a_legacy_fingerprint_is_trusted_only_for_the_packets_own_files(reading, tmp_path):
    from wenart.reading_agent import ident as ID

    out = _stale_setup(reading, tmp_path)
    pj = json.loads((out / "packet.json").read_text(encoding="utf-8"))
    pj["fingerprint"] = "bd34797eaba8"
    (out / "packet.json").write_text(json.dumps(pj), encoding="utf-8")
    got = ID.of_folder(out)
    assert got["fingerprint"] == "bd34797eaba8" and got["stored"] and not got.get("stale"), "the legacy case holds"
    for key, wrong in (("project", "another"), ("reading_commit", "0000"), ("counts", {"questions": 1})):
        bad = dict(pj, **{key: wrong})
        (out / "packet.json").write_text(json.dumps(bad), encoding="utf-8")
        got = ID.of_folder(out)
        assert got.get("stale") and not got.get("stored") and got["fingerprint"].startswith(f"i{ID.VERSION}-"), key


def test_review_b2prime_a_rebuild_that_stops_half_way_leaves_no_packet_json(reading, tmp_path, monkeypatch):
    out = _stale_setup(reading, tmp_path)
    assert (out / "packet.json").is_file()
    real = PK.write_json

    def broken(path, obj):
        if str(path).endswith("questions.json"):
            raise RuntimeError("stopped")
        return real(path, obj)

    monkeypatch.setattr(PK, "write_json", broken)
    with pytest.raises(RuntimeError):
        PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w2", ingest=lambda project, w: reading)
    assert not (out / "packet.json").exists(), "the manifest of the packet before is gone, not left to pass for the files of this one"


# ---- review pass 3, smaller 1: an MTEXT outline keeps its lines
def _real_mtext_source(text="KITCHEN\\PHALL", **attribs):
    from types import SimpleNamespace

    import ezdxf

    from wenart.reading_agent.source import Source

    doc = ezdxf.new()
    e = doc.modelspace().add_mtext(text, dxfattribs=dict({"char_height": 25.0, "insert": (4000.0, 4000.0), "attachment_point": 1}, **attribs))
    s = Source.__new__(Source)
    s.regions = {"r1": {"file": "f.dxf", "box": [0.0, 0.0, 9000.0, 9000.0], "level": {"id": "L0"}, "metres_per_unit": 0.01}}
    s.levels = {"L0": {"id": "L0", "region_id": "r1"}}
    s.doc = lambda file: SimpleNamespace(doc=doc)
    s.docs = lambda: [("f.dxf", s.doc("f.dxf"))]
    fr = SimpleNamespace(metres_per_unit=0.01, region_id="r1", to_building=lambda p: (p[0] * 0.01, p[1] * 0.01))
    s.frame = lambda lid: fr
    return s, e.dxf.handle


def test_review_pass3_a_two_line_mtext_with_a_top_attachment_holds_its_second_line():
    from wenart.reading_agent import params

    s, h = _real_mtext_source()
    t = s.entity_thing(f"TEXT:{h}")
    out = s.text_outline(t)
    pitch = params()["finding_mtext_line_pitch"]
    assert out.bounds == pytest.approx((40.0, 40.0 - 0.25 - 0.25 * pitch, 40.0 + 7 * 0.25 * 0.6, 40.0)), "'KITCHEN' over 'HALL': two lines, the widest of them sets the width"
    assert _real_verdict(s, h, (40.5, 39.6), "Kitchen Hall")[0] != "rejected", _real_verdict(s, h, (40.5, 39.6), "Kitchen Hall")[1]
    s1, h1 = _real_mtext_source(text="KITCHEN")
    assert s1.text_outline(s1.entity_thing(f"TEXT:{h1}")).bounds[1] == pytest.approx(40.0 - 0.25), "one line is one character height"
    assert _real_verdict(s1, h1, (40.5, 39.6), "Kitchen")[0] == "rejected", "the wrong case: the same place beside a one-line text of the same height is not its label"
    s, h = _real_mtext_source(text="KITCHEN\\PHALL", text_direction=(0.0, 1.0, 0.0))
    b = s.text_outline(s.entity_thing(f"TEXT:{h}")).bounds
    assert b[3] - b[1] == pytest.approx(7 * 0.25 * 0.6) and b[2] - b[0] == pytest.approx(0.25 + 0.25 * pitch), "the direction vector turns the extent a quarter"


# ---- review pass 3, smaller 2 and 3: the rule of a finding is tested on every tier
def _bound_ids(old, new):
    from wenart.reading_agent import ident as ID

    doc = {"model": "m", "round": 1, "project": "p", "packet": {"fingerprint": old["fingerprint"]}, "proposals": [
        {"id": "a", "kind": "question_answer", "points_at": ["x"], "answer": {"question": "q001", "as": "keep"}, "reason": "r", "confidence": 0.5},
        {"id": "b", "kind": "finding_verdict", "points_at": ["x"], "answer": {"finding": "sc001", "verdict": "false", "because": "b"}, "reason": "r", "confidence": 0.5}]}
    out, rec, bad = ID.bind(doc, new, old)
    return out["proposals"][0]["answer"]["question"], out["proposals"][1]["answer"]["finding"]


def test_review_pass3_a_rule_less_row_maps_onto_a_row_of_a_rule_only_when_their_messages_share_their_words():
    from wenart.reading_agent import ident as ID

    d0, q0 = _rc3_packet(["area_text"])
    for r in d0["self_check"]["findings"]:
        r.pop("rule"), r.pop("kind")                                    # an earlier commit's draft: no rule on the row
    d1, q1 = _rc3_packet(["too_small"], shift=4)                       # the only RC3 row of this packet is another rule at the same place
    assert _bound_ids(ID.identity(d0, q0), ID.identity(d1, q1)) == ("q001@gone", "sc001@gone"), "the wrong case: another rule's messages share no words"
    for rows, qs in ((d0["self_check"]["findings"], q0),):
        rows[0]["message"] = "r_L0_3: area 4.2 m2 under the room minimum"
        qs[0]["why"] = rows[0]["message"]
    d2, q2 = _rc3_packet(["too_small"], shift=4)
    d2["self_check"]["findings"][0]["message"] = "r_L0_3: area 3.9 m2 under the room minimum"
    q2[0]["why"] = d2["self_check"]["findings"][0]["message"]
    assert _bound_ids(ID.identity(d0, q0), ID.identity(d2, q2)) == ("q005", "sc005"), "the same words with other numbers: the same finding"


def test_review_pass3_two_rules_with_one_message_level_elements_and_place_are_two_findings():
    from wenart.reading_agent import ident as ID

    d0, q0 = _rc3_packet(["area_text"])
    d1, q1 = _rc3_packet(["too_small"])
    for d, q in ((d0, q0), (d1, q1)):
        d["self_check"]["findings"][0]["message"] = "r_L0_3: the same words"
        q[0]["why"] = "r_L0_3: the same words"
    old, new = ID.identity(d0, q0), ID.identity(d1, q1)
    assert old["finding_prints"]["sc001"] == new["finding_prints"]["sc001"] and old["question_prints"]["q001"] == new["question_prints"]["q001"], "one print"
    assert _bound_ids(old, new) == ("q001@gone", "sc001@gone"), "the wrong case: the print and the position say the same, the rules say two"
    d2, q2 = _rc3_packet(["area_text"])
    d2["self_check"]["findings"][0]["message"] = "r_L0_3: the same words"
    q2[0]["why"] = "r_L0_3: the same words"
    assert _bound_ids(old, ID.identity(d2, q2)) == ("q001", "sc001"), "the same rule maps by its print"


def test_review_pass3_a_question_that_names_no_finding_is_about_no_finding_even_when_a_loop_row_has_no_loop_id():
    from wenart.reading_agent import ident as ID

    draft = {"reading_commit": "a", "self_check": {"findings": []},
             "loop_findings": {"rows": [{"id": "lf_001", "check": "RC4", "kind": "lift_door_into_flat", "level": "L0", "description": "d", "element_ids": []}]}}
    stair = {"id": "q001", "kind": "stair", "level": "L0", "points_at": ["f_L0_001"], "place": [1.0, 2.0], "why": "its status is unverified", "draft_answer": {"from": "L0"}}
    got = ID.identity(draft, [stair])
    assert got["question_facts"]["q001"]["what"] is None and got["question_facts"]["q001"]["rule"] is None, "a stair question is about no loop finding"
    named = ID.identity(draft, [dict(stair, kind="loop_finding", finding="lf_001")])
    assert named["question_facts"]["q001"]["what"] == "lift_door_into_flat", "a question that names its finding still has its kind"


def test_review_pass4_a_legacy_packet_json_of_another_folder_with_one_project_commit_and_question_count_is_refused(reading, tmp_path):
    """The probe: the same project, reading commit and question count, another folder (other regions, levels, stairs, images, ...)."""
    from wenart.reading_agent import ident as ID

    out = _stale_setup(reading, tmp_path)
    pj = json.loads((out / "packet.json").read_text(encoding="utf-8"))
    pj["fingerprint"] = "bd34797eaba8"
    (out / "packet.json").write_text(json.dumps(pj), encoding="utf-8")
    assert ID.of_folder(out)["stored"], "its own manifest binds"
    assert set(pj["counts"]) >= {"regions", "levels", "stairs", "images", "completions", "self_check_findings", "loop_findings_open"}
    for key in ("regions", "levels", "stairs", "images", "completions", "self_check_findings", "loop_findings_open"):
        other = dict(pj, counts=dict(pj["counts"], **{key: (pj["counts"][key] or 0) + 1}))
        (out / "packet.json").write_text(json.dumps(other), encoding="utf-8")
        got = ID.of_folder(out)
        assert got.get("stale") and not got.get("stored"), f"{key}: another folder's manifest must not bind"


def test_review_pass4_the_words_two_messages_share_leave_out_ids_and_numbers():
    """RC16 'continuous' against 'overlap' on one stair: the ids in the messages (f_L0_020) share fragments, the words do not."""
    import re

    from wenart.reading_agent import ident as ID

    cont = "stair f_L0_020: its surface at step 3 is 0.12 m from the one before (f_L0_020 is not continuous)"
    over = "stair f_L0_020: its surface at step 3 overlaps the one before by 0.20 m (f_L0_020 overlaps itself)"

    def share(a, b, words):
        x, y = words(a), words(b)
        return len(x & y) / len(x | y)

    fragments = lambda t: set(re.findall(r"[a-z]+", t.lower()))                    # the earlier tokenisation: f_L0_020 gives "f" and "l"
    p = {"ident_message_words_min": 0.6}
    assert share(cont, over, fragments) >= p["ident_message_words_min"], "the wrong case: counted by fragments the two messages would map"
    assert share(cont, over, ID._words) < p["ident_message_words_min"]

    def packet(rule, message, shift=0):
        row = {"id": f"sc{1 + shift:03d}", "check": "RC16", "severity": "major", "level": "L0", "message": message, "element_ids": ["f_L0_020"], "place": None}
        if rule:
            row.update(rule=rule, kind=rule)
        q = {"id": f"q{1 + shift:03d}", "kind": "self_check", "level": "L0", "points_at": ["f_L0_020"], "place": None, "why": message, "finding": row["id"],
             "draft_answer": {"check": "RC16", "severity": "major", "finding": row["id"]}, "region": "r1"}
        regions = [{"id": "r1", "file": "f.dwg", "box": [0.0, 0.0, 1000.0, 1000.0], "box_m": [10.0, 10.0]}]
        return {"reading_commit": "abc", "self_check": {"findings": [row]}, "loop_findings": {"rows": []}, "regions": regions}, [q]

    from wenart.reading_agent import ident as ID

    old = ID.identity(*packet(None, cont))                                          # an earlier commit's row: no rule on it
    assert _bound_ids(old, ID.identity(*packet("overlap", over, shift=4))) == ("q001@gone", "sc001@gone"), "another rule of the stair is another finding"
    assert _bound_ids(old, ID.identity(*packet("continuous", cont.replace("0.12", "0.15"), shift=4))) == ("q005", "sc005"), "the same words, other numbers: the same finding"


def test_review_pass5_a_rebase_reads_label_outside_with_a_default_and_moves_it_when_present():
    from tests import test_roundW1_parts_whole_20261206 as W1
    from wenart.ingest import parts_whole as PW

    def ex(**kw):
        e = W1._ex(walls=[((3.1, 16.1), (8, 16.1))], openings=[], labels=[("A", (4, 17))], furniture=[], dims=[])
        e.site, e.separators, e.notes = {}, [], []
        e.transform_to_building = [1.0, 0.0, -2.0, 0.0, 1.0, -1.0]
        e.report = {"origin_m": [2.0, 1.0], "decisions": [], "symbols": [], "separators": []}
        e.reading_places = []
        for k, v in kw.items():
            setattr(e, k, v)
        return e

    without = ex()
    assert not hasattr(without, "label_outside"), "a level built by older code has no such field"
    PW.rebase_frame(without, (3.0, 16.0), "L0")                                      # the wrong case: this raised AttributeError
    assert without.walls[0].start == (0.1, 0.1)
    with_it = ex(label_outside=[{"text": "OTOPARK", "at": [4.0, 17.0]}])
    PW.rebase_frame(with_it, (3.0, 16.0), "L0")
    assert with_it.label_outside[0]["at"] == [1.0, 1.0], "present: it moves with the level"
