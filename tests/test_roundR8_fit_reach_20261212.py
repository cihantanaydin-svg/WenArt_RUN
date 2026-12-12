"""Round R8 (12 Dec 2026): the finding_verdict fit rules the round-5 readers lacked, the reach that follows the thing's size, the
door completion on a plan that draws its entrance doors only, RC2 on a storey turned half a circle.

Cause 1: the fit rules (``reading_agent.fit``): nothing drawn (no doors, no windows), mirror twins, no entrance.
Cause 2: reach that depends on the size of the thing, and the title area of the plan.
Cause 3: ``complete.doors`` completes from the twin flat's interior doors on a level that draws its entrance doors.
Cause 4: RC2 (``reading_check`` stacking) compares the cores of stacked storeys under the pinned transform's inverse.
"""
from __future__ import annotations

import copy

import pytest

import test_roundR5_reading_agent_20261210 as R5
import test_roundR6_fresh_reading_20261211 as R6

R6needs = pytest.mark.skipif(not R6.BASE.exists(), reason="projects/synthetic-43-storey-twice not present")


# ================================================================================================================ cause 3
def _entrance_only_building(common_door: bool = False) -> dict:
    """The R5 two-storey block; L1 draws no interior door but an entrance door on its outer wall (one room touches it, the wall is exterior);
    with ``common_door`` a stair hall beside the living room whose door to the living room is the flat's way in from the common space."""
    b = R5._door_building()
    for w in b["walls"]:
        if w["level_id"] == "L1" and w["id"] in ("w_L1_a", "w_L1_b", "w_L1_c", "w_L1_d"):
            w["exterior"] = True
    b["openings"].append({"id": "d_L1_front", "type": "door", "level_id": "L1", "wall_id": "w_L1_b", "center": [20.0, 1.5], "width": 1.0,
                          "height": 2.1, "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:7"}]})
    if common_door:
        hall = [[28.0, 0.0], [32.0, 0.0], [32.0, 4.0], [28.0, 4.0]]
        b["rooms"].append({"id": "r_L1_hall", "level_id": "L1", "label": "Stair", "room_type": "stair", "polygon": hall})
        b["openings"].append({"id": "d_L1_hall", "type": "door", "level_id": "L1", "wall_id": "w_L1_d", "center": [28.0, 2.0], "width": 1.0,
                              "height": 2.1, "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:8"}]})
    return b


def test_r8_cause3_a_level_that_draws_its_entrance_doors_only_gets_the_interior_doors_of_the_twin_flat():
    from wenart.blender.complete import doors as DO, params

    b = _entrance_only_building()
    assert DO.level_draws_doors(b, "L1") == 1, "the entrance door is a drawn door"
    assert DO.level_draws_interior_doors(b, "L1") == 0
    assert [x["level"] for x in DO.no_door_levels(b, params())] == ["L1"]
    made = DO.complete(b, params())
    assert made and all(c["kind"] == "door_from_twin" and c["label"] == "inferred" for c in made)
    new = [o for o in b["openings"] if o["level_id"] == "L1" and o.get("completed_by") == DO.RULE]
    assert len(new) == 3 and all(o["inferred"] and o["evidence"][0]["twin_door"] for o in new), "the twin door is the evidence"
    assert not any(o["wall_id"] in ("w_L1_a", "w_L1_b", "w_L1_c", "w_L1_d") for o in new), "never a door through an outer wall"
    access = R5._entered(b, "L1")
    assert all(access[f"r_L1_{k}"] for k in ("living", "bedroom", "kitchen", "bathroom"))
    assert DO.complete(b, params()) == [], "run again: nothing new"


def test_r8_cause3_a_door_from_the_common_space_is_an_entrance_a_drawn_interior_door_is_not():
    from wenart.blender.complete import doors as DO, params

    b = _entrance_only_building(common_door=True)
    assert DO.level_draws_doors(b, "L1") == 2 and DO.level_draws_interior_doors(b, "L1") == 0
    assert "r_L1_hall" in DO.common_rooms(b, "L1", params())
    assert [x["level"] for x in DO.no_door_levels(b, params())] == ["L1"]
    # the wrong case: the drawn door between the living room and the bedroom is a flat's own door: the drawing says where the doors are
    b2 = _entrance_only_building()
    b2["openings"].append({"id": "d_L1_dv", "type": "door", "level_id": "L1", "wall_id": "w_L1_v", "center": [24.0, 2.0], "width": 0.9,
                           "height": 2.1, "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:9"}]})
    assert DO.level_draws_interior_doors(b2, "L1") == 1 and DO.no_door_levels(b2, params()) == []
    n = len(b2["openings"])
    assert DO.complete(b2, params()) == [] and len(b2["openings"]) == n


def test_r8_cause3_a_source_level_gives_only_its_interior_doors_and_the_reader_is_refused_on_a_plan_that_draws_them():
    from wenart.blender.complete import doors as DO, params
    import test_roundR3_reading_agent_20261209 as R3  # noqa: F401  (the verify context helpers live there)

    b = _entrance_only_building()
    srcs = DO.twin_sources(b, params())
    assert {s["level"] for s in srcs} == {"L0"}, "L1 draws entrance doors only: it is no source of interior doors"
    assert not any(o["id"] == "d_L1_front" for s in srcs for o in s["doors"])


def test_r8_cause3_the_reader_is_accepted_on_a_plan_that_draws_its_entrance_doors_only_and_refused_when_an_interior_door_is_drawn():
    from types import SimpleNamespace

    from wenart.reading_agent import verify as VF

    rec = {"id": "px", "kind": "completion", "points_at": ["r_L1_living"], "answer": {"completion": "door_from_twin"}}
    t = SimpleNamespace(kind="room", id="r_L1_living")
    cx = SimpleNamespace(src=SimpleNamespace(building=_entrance_only_building()))
    verdict, msg, checks, effect, changes = VF.v_door_from_twin(cx, rec, t, [], {"op": "completion", "completion": "door_from_twin"})
    assert verdict == VF.INFERRED and changes and effect["openings"] and effect["twin"] == "r_L0_living", msg
    b2 = _entrance_only_building()
    b2["openings"].append({"id": "d_L1_dv", "type": "door", "level_id": "L1", "wall_id": "w_L1_v", "center": [24.0, 2.0], "width": 0.9, "height": 2.1,
                           "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:9"}]})
    no, msg2, *_ = VF.v_door_from_twin(SimpleNamespace(src=SimpleNamespace(building=b2)), dict(rec, points_at=["r_L1_kitchen"]),
                                       SimpleNamespace(kind="room", id="r_L1_kitchen"), [], {})
    assert no == VF.REJECTED and "interior door" in msg2


# ================================================================================================================ cause 1
import json  # noqa: E402
from types import SimpleNamespace  # noqa: E402

import test_roundR3_reading_agent_20261209 as R3  # noqa: E402

ARC = [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:7"}]


def _sq(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _b8(door=False, window=False, balcony=True, entrance=False) -> dict:
    """One storey 8 x 6 m with four outer walls; a living room and a bedroom side by side, a balcony strip beside the south wall."""
    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "documents": [], "level_marks": [], "furniture": [], "openings": [],
         "walls": [{"id": f"w_L0_{k}", "level_id": "L0", "start": s, "end": e, "thickness": 0.2, "exterior": True}
                   for k, (s, e) in {"s": ([0, 0], [8, 0]), "e": ([8, 0], [8, 6]), "n": ([8, 6], [0, 6]), "w": ([0, 6], [0, 0])}.items()],
         "rooms": [{"id": "r_L0_liv", "level_id": "L0", "label": "Salon", "label_raw": "SALON", "room_type": "living", "polygon": _sq(0, 0, 4, 6)},
                   {"id": "r_L0_bed", "level_id": "L0", "label": "Yatak", "label_raw": "YATAK", "room_type": "bedroom", "polygon": _sq(4, 0, 8, 6)}],
         "site": {"outdoor_spaces": [{"id": "os_L0_bal", "level_id": "L0", "kind": "balcony", "label": "Balkon", "polygon": _sq(0, -2, 4, 0)}]
                  if balcony else []}}
    if door:
        b["openings"].append({"id": "d_L0_x", "type": "door", "level_id": "L0", "wall_id": "w_L0_s", "center": [6.0, 0.0], "width": 0.9,
                              "height": 2.1, "evidence": ARC})
    if window:
        b["openings"].append({"id": "o_L0_win", "type": "window", "level_id": "L0", "wall_id": "w_L0_n", "center": [2.0, 6.0], "width": 1.2,
                              "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "LINE:1"}]})
    if entrance:
        b["openings"].append({"id": "d_L0_in", "type": "door", "level_id": "L0", "wall_id": "w_L0_n", "center": [6.0, 6.0], "width": 1.0,
                              "height": 2.1, "evidence": ARC})
    return b


def _cx8(b, loop=(), sc=(), reading_dir=None):
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    rows = [dict(r, id=f"sc{k + 1:03d}", advisory=False, severity=r.get("severity", "major")) for k, r in enumerate(sc)]
    draft = {"self_check": {"findings": rows}, "per_level": {}, "levels": [], "stairs": [], "completions": [], "regions": [],
             "loop_findings": {"open": len(loop), "rows": DR.loop_rows([R3._loop_finding(id=f"loop/p/L0#{k}", **l) for k, l in enumerate(loop)])}}
    return VF.Ctx(Source("p", b, {}, reading_dir=reading_dir), draft, [], VF.params())


def _verdict8(cx, finding, evidence, verdict="false"):
    from wenart.reading_agent import verify as VF

    return VF.v_finding_verdict(cx, {"id": "f", "kind": "finding_verdict", "points_at": list(evidence),
                                     "answer": {"finding": finding, "verdict": verdict, "because": "the plan says so"}})


def _lf(cx, kind):
    return next(r["id"] for r in cx.draft["loop_findings"]["rows"] if r["kind"] == kind)


def test_r8_cause1_balcony_without_a_door_is_waived_when_the_plan_draws_no_door_and_refused_when_it_draws_one(tmp_path):
    loop = [{"kind": "balcony_no_door", "check": "plausibility", "level": "L0", "place": [2.0, -1.0], "element_ids": ["os_L0_bal"],
             "description": "os_L0_bal: a balcony with no door"}]
    cx = _cx8(_b8(), loop)
    v, msg, checks, effect, changes = _verdict8(cx, _lf(cx, "balcony_no_door"), ["os_L0_bal"])
    assert v == "accepted_inferred" and changes and effect["fit_rule"] == "balcony_no_door", msg
    assert effect["waived"]["rule"] == "fit_no_door_drawn" and effect["waived"]["evidence"] == ["os_L0_bal"] and "no door" in effect["waived"]["reason"]
    # the wrong case: the plan draws a door (anywhere on the level): the missing balcony door is a reading miss
    cx2 = _cx8(_b8(door=True), loop)
    v2, msg2, *_ = _verdict8(cx2, _lf(cx2, "balcony_no_door"), ["os_L0_bal"])
    assert v2 == "rejected" and "draws doors" in msg2, msg2
    # the reader's own stroke roles count: a door stroke role on the level, no door opening in the reading
    d = tmp_path / "reading_check"
    d.mkdir()
    (d / "decisions_L0.json").write_text(json.dumps({"records": [{"kind": "stroke_role", "role": "door", "final_answer": "door", "n": 4}]}))
    cx3 = _cx8(_b8(), loop, reading_dir=tmp_path)
    v3, msg3, *_ = _verdict8(cx3, _lf(cx3, "balcony_no_door"), ["os_L0_bal"])
    assert v3 == "rejected" and "stroke role" in msg3, msg3


def test_r8_cause1_a_room_without_a_window_is_refuted_only_where_code_measures_that_it_needs_none():
    """Review of R8 (finding 2): a plan that draws no window gets them inferred; a room left without one is a miss of the completion, never the
    plan's convention. The verdict is accepted only for a type that needs none or a room with no outer face."""
    loop = [{"kind": "habitable_no_window", "check": "plausibility", "level": "L0", "place": [2.0, 3.0], "element_ids": ["r_L0_liv"],
             "description": "r_L0_liv: a habitable room with no window"},
            {"kind": "kitchen_no_window", "check": "plausibility", "level": "L0", "place": [6.0, 3.0], "element_ids": ["r_L0_bed"],
             "description": "r_L0_bed: a kitchen with no window"}]
    cx = _cx8(_b8(), loop)                          # the plan draws no window at all
    for kind, room in (("habitable_no_window", "r_L0_liv"), ("kitchen_no_window", "r_L0_bed")):
        v, msg, checks, effect, changes = _verdict8(cx, _lf(cx, kind), [room])
        assert v == "rejected" and effect["route"] == "completion" and "the completion stage missed it" in msg, (kind, msg)
        assert not changes or not effect.get("waived")
    # window inference ran on the level and the room is still without one: the same: the completion missed it
    b2 = _b8(window=True)
    b2["openings"][0].update(inferred=True, center=[6.0, 6.0])
    b2["level_inference"] = {"windows": {"levels": {"L0": {"drawing": {"draws_windows": False}, "windows_read": 0, "inferred": ["o_L0_win"]}}}}
    cx2 = _cx8(b2, loop)
    v2, msg2, _c, effect2, _ch = _verdict8(cx2, _lf(cx2, "habitable_no_window"), ["r_L0_liv"])
    assert v2 == "rejected" and effect2["route"] == "completion", msg2
    # a drawn gap in the room's wall is named as a window candidate (finding 5)
    b3 = _b8()
    b3["openings"].append({"id": "o_L0_gap", "type": "opening", "level_id": "L0", "wall_id": "w_L0_w", "center": [0.0, 3.0], "width": 1.2,
                           "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "LINE:3"}]})
    cx3 = _cx8(b3, loop)
    v3, msg3, *_ = _verdict8(cx3, _lf(cx3, "habitable_no_window"), ["r_L0_liv"])
    assert v3 == "rejected" and "o_L0_gap" in msg3 and "window candidates" in msg3, msg3
    # the measured cases: a room of a type that needs no window; a room with no outer face
    b4 = _b8()
    b4["rooms"][1]["room_type"] = "storage"
    cx4 = _cx8(b4, loop)
    v4, msg4, _c, effect4, ch4 = _verdict8(cx4, _lf(cx4, "kitchen_no_window"), ["r_L0_bed"])
    assert v4 == "accepted_inferred" and ch4 and "waived" not in effect4 and "route" not in effect4, msg4
    b5 = _b8()
    b5["rooms"].append({"id": "r_L0_mid", "level_id": "L0", "label": "Salon", "room_type": "living", "polygon": _sq(2, 2, 6, 4)})
    cx5 = _cx8(b5, [dict(loop[0], element_ids=["r_L0_mid"])])
    v5, msg5, *_ = _verdict8(cx5, _lf(cx5, "habitable_no_window"), ["r_L0_mid"])
    assert v5 == "accepted_inferred", msg5
    from wenart.reading_agent import params as RAP
    assert "storage" in RAP()["finding_no_window_types"] and RAP()["finding_face_gap_m"] > 0


def _twin_sc(a="r_L0_liv", b="r_L0_bed", msg="r_L0_liv 'Salon' and its twin r_L0_bed 'Yatak' (label mirrored) differ: ways in 1 / 0: one of them cannot be entered"):
    return [{"check": "RC14", "rule": "mirror_twins", "level": "L0", "message": msg, "element_ids": [a, b], "place": [6.0, 3.0], "ways_in": [1, 0]}]


def test_r8_cause1_mirror_twins_the_two_rooms_the_drawing_names_apart_or_a_plan_without_interior_doors():
    cx = _cx8(_b8(), sc=_twin_sc())
    v, msg, checks, effect, changes = _verdict8(cx, "sc001", ["r_L0_liv", "r_L0_bed"])
    assert effect["fit_rule"] == "RC14:mirror_twins"
    # (1) the labels are the drawing's own and share no word: the drawing names them apart; the plan draws no interior door either.
    # Review of R8 (finding 6): the rule that refutes with the drawing fits, so the verdict is a refutation, no waiver
    assert v == "accepted_inferred" and changes and "waived" not in effect and "waived:" not in msg, msg
    # the wrong cases: a label that was mirrored from the twin is no name the drawing wrote ...
    b = _b8(door=True)                             # ... and the plan draws a door (an interior one: it joins nothing outside)
    b["openings"][0].update(wall_id="w_L0_s", center=[4.0, 0.0])
    b["walls"].append({"id": "w_L0_m", "level_id": "L0", "start": [4, 0], "end": [4, 6], "thickness": 0.2})
    b["openings"][0].update(wall_id="w_L0_m", center=[4.0, 3.0])
    b["rooms"][1]["label_inferred"] = {"method": "mirror", "of": "r_L0_liv"}
    cx2 = _cx8(b, sc=_twin_sc())
    v2, msg2, *_ = _verdict8(cx2, "sc001", ["r_L0_liv", "r_L0_bed"])
    assert v2 == "rejected" and "interior door" in msg2 and "mirrored from its twin" in msg2, msg2
    # a text that is no twin, a room that is none of the pair, and a finding of another kind (the type differs, not the way in)
    cx3 = _cx8(_b8(), sc=_twin_sc(msg="r_L0_liv 'Salon' and its twin r_L0_bed 'Yatak' differ: area 20 / 10 m2"))
    v3, msg3, *_ = _verdict8(cx3, "sc001", ["r_L0_liv"])
    assert v3 == "accepted_inferred", "named apart by the drawn labels: the area finding is refuted too"
    b4 = _b8()
    b4["rooms"].append({"id": "r_L0_x", "level_id": "L0", "label": "Salon", "label_raw": "SALON", "room_type": "living", "polygon": _sq(10, 0, 12, 2)})
    b4["rooms"][1].update(label="Salon", label_raw="SALON")
    cx4 = _cx8(b4, sc=_twin_sc())
    v4, msg4, *_ = _verdict8(cx4, "sc001", ["r_L0_x"])
    assert v4 == "rejected", msg4
    v5, msg5, *_ = _verdict8(cx4, "sc001", ["r_L0_liv"])
    assert v5 == "accepted_inferred" and "doors_not_drawn" in json.dumps(_verdict8(cx4, "sc001", ["r_L0_liv"])[3]["waived"]), msg5   # the labels are alike: only the plan's no-door convention remains


def test_r8_cause1_a_text_inside_one_of_the_twins_is_evidence_like_the_room():
    from wenart.reading_agent import fit as FT
    from wenart.reading_agent import source as SRC
    from wenart.reading_agent.source import Source

    cx = SimpleNamespace(p=FT_params(), src=Source("p", _b8(), {}))
    row = _twin_sc()[0]
    inside = SRC.Thing(id="TEXT:1", kind="text", level="L0", text="SALON", bpoints=[(2.0, 3.0)])
    outside = SRC.Thing(id="TEXT:2", kind="text", level="L0", text="SALON", bpoints=[(20.0, 3.0)])
    assert FT.fit_twins_named_apart(cx, row, inside) is None
    assert "neither of the twin rooms" in FT.fit_twins_named_apart(cx, row, outside)


def FT_params():
    from wenart.reading_agent import params as RAP

    return RAP()


def test_r8_cause1_no_entrance_a_drawn_door_of_the_outer_wall_or_the_entrance_label_beside_one():
    from wenart.reading_agent import fit as FT
    from wenart.reading_agent import source as SRC
    from wenart.reading_agent.source import Source

    b = _b8(entrance=True)
    cx = SimpleNamespace(p=FT_params(), src=Source("p", b, {}))
    row = {"check": "RC14", "rule": "no_entrance", "level": "L0", "message": "no door leads from the outside into the building on L0", "element_ids": [], "place": None}
    door = cx.src.resolve("d_L0_in")
    assert FT.fit_entrance_door_drawn(cx, row, door) is None
    label = SRC.Thing(id="TEXT:9", kind="text", level="L0", text="GİRİŞ", bpoints=[(6.0, 6.8)])
    assert FT.fit_entrance_label_door(cx, row, label) is None
    # the wrong cases: a door with no drawn evidence; an inside door; a door onto the balcony; a label with no door beside it; a label that names no entrance
    b["openings"][0]["evidence"] = [{"file": "x.dwg", "method": "inferred", "rule": "inferred_door"}]
    assert "no drawn door evidence" in FT.fit_entrance_door_drawn(cx, row, cx.src.resolve("d_L0_in"))
    b["openings"][0]["evidence"] = ARC
    b["walls"].append({"id": "w_L0_m", "level_id": "L0", "start": [4, 0], "end": [4, 6], "thickness": 0.2})
    b["openings"].append({"id": "d_L0_mid", "type": "door", "level_id": "L0", "wall_id": "w_L0_m", "center": [4.0, 3.0], "width": 0.9, "height": 2.1, "evidence": ARC})
    cx = SimpleNamespace(p=FT_params(), src=Source("p", b, {}))
    assert "inside the plan's outline" in FT.fit_entrance_door_drawn(cx, row, cx.src.resolve("d_L0_mid"))
    b["openings"].append({"id": "d_L0_bal", "type": "door", "level_id": "L0", "wall_id": "w_L0_s", "center": [2.0, 0.0], "width": 0.9, "height": 2.1, "evidence": ARC})
    cx = SimpleNamespace(p=FT_params(), src=Source("p", b, {}))
    assert FT.fit_entrance_door_drawn(cx, row, cx.src.resolve("d_L0_bal")), "a door onto the balcony strip is no way in from the outside"
    far = SRC.Thing(id="TEXT:8", kind="text", level="L0", text="GİRİŞ", bpoints=[(0.5, 3.0)])
    assert "no drawn entrance door" in FT.fit_entrance_label_door(cx, row, far)
    salon = SRC.Thing(id="TEXT:7", kind="text", level="L0", text="SALON", bpoints=[(6.0, 6.8)])
    assert "names no entrance" in FT.fit_entrance_label_door(cx, row, salon)
    # the verdict end to end: the door is accepted as evidence (inferred: the reading did not count it), a balcony door is rejected
    cx = _cx8(b, sc=[row])
    v, msg, checks, effect, changes = _verdict8(cx, "sc001", ["d_L0_in"])
    assert v == "accepted_from_documents" and changes and effect["fit_rule"] == "RC14:no_entrance", msg
    assert _verdict8(cx, "sc001", ["d_L0_bal"])[0] == "rejected"


def test_r8_cause1_a_waiver_is_carried_into_the_verdict_row_the_contract_and_the_status_reason():
    from wenart.reading_agent import apply as AP
    from wenart.reading_check import loop as LP
    from wenart.schema import contracts as C

    loop = [{"kind": "balcony_no_door", "check": "plausibility", "level": "L0", "place": [2.0, -1.0], "element_ids": ["os_L0_bal"],
             "description": "os_L0_bal: a balcony with no door"}]
    cx = _cx8(_b8(), loop)
    v, msg, checks, effect, changes = _verdict8(cx, _lf(cx, "balcony_no_door"), ["os_L0_bal"])
    assert "[waived: the plan draws no door at all]" in msg and v == "accepted_inferred"
    doc = AP.accepted_doc({"project": "p", "round": 1, "model": "m", "verdicts": [
        {"id": "p001", "kind": "finding_verdict", "points_at": ["os_L0_bal"], "answer": {}, "reason_given": "r", "confidence": 0.7, "verdict": v,
         "label": "inferred", "message": msg, "effect": effect, "changes_draft": changes}]})
    rows = AP.finding_verdict_rows(doc)
    assert rows[0]["waived"]["rule"] == "fit_no_door_drawn"
    C.enforce(C.check_finding_verdicts_doc({"project": "p", "round": 1, "model": "m", "verdicts": rows}), "finding_verdicts.json")
    bad = [dict(rows[0], waived={"rule": "x"})]
    assert any("waived.reason" in m for m in C.check_finding_verdicts_doc({"project": "p", "round": 1, "model": "m", "verdicts": bad}))
    recs = [dict(R3._loop_finding(id=effect["loop_id"]), status="open")]
    assert LP.mark_refuted_by_agent(recs, rows) == 1 and "[waived:" in recs[0]["status_reason"]


# ================================================================================================================ cause 4
def _core_building(upper_x=(10.0, 14.0)) -> dict:
    def room(rid, lid, x0, x1, typ="stair"):
        return {"id": rid, "level_id": lid, "label": "Merdiven" if typ == "stair" else "Salon", "room_type": typ, "polygon": _sq(x0, 0, x1, 4)}
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}],
            "rooms": [room("r_L0_st", "L0", 0, 4), room("r_L0_sa", "L0", 4, 12, "living"), room("r_L1_st", "L1", *upper_x), room("r_L1_sa", "L1", 0, 10, "living")],
            "walls": [], "openings": [], "furniture": []}


def test_r8_cause4_rc2_reports_a_pinned_storey_whose_stair_core_lies_off_the_core_below_and_names_the_frame_that_stacks_it():
    from wenart import reading_check as RC

    b = _core_building()
    out = RC.core_stacking(b, {"L1": "placed by the reader's stacking anchor, the drawing mirrored in y"})
    assert len(out) == 1 and out[0]["check"] == "RC2" and out[0]["level_id"] == "L1" and out[0]["severity"] == "major"
    assert out[0]["offset_m"] == 10.0 and out[0]["claim"] == "pinned_core" and "does not stack on L0" in out[0]["message"]
    # the storey's plan spans x 0..14, its centre at x 7: turned 180 degrees or mirrored about the vertical axis puts its core at x 0..4 (over the core below)
    assert out[0]["candidates"]["mirrored about the vertical axis"] >= RC.STACK_CORE_OVERLAP and "stacks it" in out[0]["message"]
    # wrong cases: the cores overlap (a stair room differs in size from floor to floor); the level is not pinned (nothing is asked of it)
    assert RC.core_stacking(_core_building(upper_x=(1.0, 6.0)), {"L1": "x"}) == []
    assert RC.core_stacking(b, {}) == []
    # no core on one of the two storeys: nothing to compare
    b2 = _core_building()
    b2["rooms"] = [r for r in b2["rooms"] if r["id"] != "r_L0_st"]
    assert RC.core_stacking(b2, {"L1": "x"}) == []


def test_r8_cause4_the_levels_a_pin_placed_are_the_pinned_levels():
    from wenart import reading_check as RC

    sheets = {"regions": [{"id": "r3", "registration": {"method": "agent_anchor", "pre_pin_rotation_deg": 180.0}},
                          {"id": "r2", "registration": {"method": "reference"}}]}
    pages = {"L1": {"region": "r3", "mirrored": "y"}, "L0": {"region": "r2"}}
    got = RC.pinned_levels({}, sheets, pages)
    assert list(got) == ["L1"] and "mirrored in y" in got["L1"] and "turned 180 degrees" in got["L1"]
    assert RC.pinned_levels({}, {"regions": [{"id": "r3", "registration": {"method": "stair_layer"}}]}, {"L1": {"region": "r3"}}) == {}


@R6needs
def test_r8_cause4_the_r6_fixture_a_storey_turned_half_a_circle_is_seen_by_rc2_and_the_two_flip_kinds_are_explained(tmp_path_factory):
    import json
    from pathlib import Path

    from wenart import reading_check as RC
    from wenart import sheets as SH
    from wenart.reading_agent import apply as AP

    root = tmp_path_factory.mktemp("r8c4")
    pd = R6._mirrored_project(root / "projects" / "mirrored-43")
    sheets_doc = SH.run(pd, root / "sheets_only", no_ai=True).doc
    doc = R6._accepted("mirrored-43", sheets_doc)
    res = AP.rerun("mirrored-43", doc, root / "rerun", projects_dir=pd.parent)
    rc2 = [f for f in RC.check(root / "rerun")["findings"] if f["check"] == "RC2"]
    assert len(rc2) == 1 and rc2[0]["level_id"] == "L1" and rc2[0]["claim"] == "pinned_core", rc2
    assert rc2[0]["offset_m"] > 4.0 and "does not stack on L0" in rc2[0]["message"] and "mirrored in y" in rc2[0]["message"]
    # why the pair's flip kind (x, the building frame, against the registration the storey had) and the registered transform (y, the drawing's frame) differ
    sheets = json.loads(Path(root / "rerun" / "sheets.json").read_text(encoding="utf-8"))
    reg = next(r["registration"] for r in sheets["regions"] if r["id"] == "r3")
    assert reg["pre_pin_rotation_deg"] == 180.0 and reg["net_reflection"] == "y" and reg["flip_axis_deg"] == 90.0
    msg = next(o["message"] for o in res["sheet_outcomes"] if o["id"] == "a1")
    assert "MIRRORED about the vertical axis" in msg and "registered turned 180 degrees" in msg and "a reflection in y" in msg, msg


# ================================================================================================================ cause 2
def _sp8(**kw) -> dict:
    from wenart.reading_agent import params

    return dict(params(), **kw)


def test_r8_cause2_the_three_reach_constants_are_named_in_the_defaults_and_in_builtin():
    import yaml
    from pathlib import Path
    from wenart.reading_agent import BUILTIN

    ya = yaml.safe_load((Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml").read_text())["reading_agent"]
    for k in ("finding_reach_size_share", "finding_reach_cap_m", "loop_title_reach_m"):
        assert k in BUILTIN and ya[k] == BUILTIN[k], k


def test_r8_cause2_the_reach_follows_the_size_of_the_thing_with_the_old_constant_as_its_floor_and_a_cap():
    from wenart.reading_agent import fit as FT

    p = _sp8()
    assert FT.size_reach(p, 0.5, 0.0) == 0.5, "a thing of no size keeps the old constant"
    assert FT.size_reach(p, 3.0, 0.0) == 3.0
    assert FT.size_reach(p, 0.5, 3.22) == pytest.approx(0.5 + p["finding_reach_size_share"] * 3.22)
    assert FT.size_reach(p, 0.5, 40.0) == p["finding_reach_cap_m"], "the cap"
    assert FT.size_reach(p, 6.0, 40.0) == 6.0, "a floor above the cap stays"
    assert FT.size_reach(p, 0.5, 3.0) > 0.5 and FT.size_reach(p, 3.0, 2.0) > 3.0


def _landing_cx(stair_at, size=(2.62, 1.88)):
    """A hall (4 x 3 m) with the stair's centre ``stair_at`` m beyond its edge (the real19 winder: 2.62 x 1.88 m, centre 1.19 m off the room)."""
    from types import SimpleNamespace
    from wenart.reading_agent import params

    hall = {"id": "r_L1_hall", "level_id": "L1", "label": "Hall", "polygon": _sq(0, 0, 4, 3)}
    st = {"id": "f_L1_004", "level_id": "L1", "footprint": {"center": [4.0 + stair_at, 1.5], "size": list(size)}}
    src = SimpleNamespace(openings={}, stairs={"f_L1_004": st})
    return SimpleNamespace(p=params(), src=src), hall


def test_r8_cause2_a_stair_whose_centre_lies_beyond_the_old_reach_of_its_hall_is_held_by_the_hall(monkeypatch):
    from wenart.reading_agent import fit as FT
    from wenart.reading_agent.source import Thing

    cx, hall = _landing_cx(stair_at=1.19)
    monkeypatch.setattr(FT, "flat_doors", lambda cx_, rm: ["d_a", "d_b"])           # the hall holds two flat entrance doors: a landing
    row = {"kind": "stair_no_landing_door", "level": "L1", "element_ids": ["f_L1_004"], "place": [5.0, 1.5]}
    t = Thing(id="r_L1_hall", kind="room", file=None, mpu=1.0, points=[], level="L1", data=hall, bpoints=[tuple(q) for q in hall["polygon"]])
    assert FT.fit_landing_room(cx, row, t) is None, "the stair's centre stands 1.19 m off the hall: its box is 3.2 m across"
    # the wrong case stays refused: a stair far from the room, and a tiny subject that is not near
    cx.src.stairs["f_L1_004"]["footprint"]["center"] = [4.0 + 3.0, 1.5]
    assert "does not hold" in FT.fit_landing_room(cx, row, t)
    cx2, _ = _landing_cx(stair_at=1.19, size=(0.3, 0.3))
    assert "does not hold" in FT.fit_landing_room(cx2, row, t), "a small thing keeps the old reach"


def test_r8_cause2_a_small_labelled_room_that_lies_beyond_the_old_3_m_holds_the_finding_by_its_size():
    from wenart.reading_agent import verify as VF

    b = _b8(balcony=False)
    b["rooms"].append({"id": "r_L0_dus", "level_id": "L0", "label": "Duş", "label_raw": "DUŞ", "room_type": "bathroom", "polygon": _sq(6.4, 4.0, 7.6, 5.7)})
    loop = [{"kind": "plan_not_read", "check": "inventory", "level": "L0", "place": [3.0, 2.5], "element_ids": [],
             "description": "the drawing labels 'Duş' here; the reading has no room there"}]
    cx = _cx8(b, loop)
    fid = _lf(cx, "plan_not_read")
    v, msg, checks, effect, changes = _verdict8(cx, fid, ["r_L0_dus"])
    from shapely.geometry import Point, Polygon
    d = Polygon(_sq(6.4, 4.0, 7.6, 5.7)).distance(Point(3.0, 2.5))
    assert 3.0 < d < 4.0, d
    assert v != "rejected", (d, msg)
    # the wrong case: a room of that label beyond the capped reach is still no evidence for the point
    cx2 = _cx8(b, [dict(loop[0], place=[0.2, 0.2])])
    v2, msg2, *_ = _verdict8(cx2, _lf(cx2, "plan_not_read"), ["r_L0_dus"])
    assert v2 == "rejected" and "m from the finding" in msg2, msg2


def test_r8_cause2_a_point_on_the_title_area_within_the_named_distance_counts_as_on_the_plan():
    import test_roundR2_packet_20261209 as P2
    from wenart.reading_agent import questions as Q
    from wenart.reading_agent.source import Source

    src = Source("p", P2._building(), {})
    p = _sp8()
    near = Q.place_check(src, P2._row(kind="stair_missing", place=(10.0, 13.5)), p)           # 1.5 m beyond the plan's edge (reach 0.5 m, title reach 2.5 m)
    assert near["state"] == "off_plan" and near["title_area"] is True and near["distance_m"] == 1.5
    far = Q.place_check(src, P2._row(kind="stair_missing", place=(10.0, 16.0)), p)             # 4 m beyond: the sheet's margin, no title
    assert far["state"] == "off_plan" and far["title_area"] is False
    on = Q.place_check(src, P2._row(kind="stair_missing", place=(10.0, 12.3)), p)
    assert on["state"] == "on_plan" and "title_area" not in on
    qs = Q.build(src, P2._draft([P2._row(kind="stair_missing", place=(10.0, 13.5)), P2._row(kind="stair_missing", place=(10.0, 16.0))]), p)
    q1, q2 = [x for x in qs if x["kind"] == "loop_finding"][:2]
    assert q1["place"] == [10.0, 13.5] and q1["place_check"]["title_area"], "the title area keeps its ring"
    assert q2["place"] is None and q2["place_stored"] == [10.0, 16.0], "the margin of the sheet does not"


# ================================================================================================================ review pass 1, finding 1
def _house8(stair_levels=("L1",), hall_type="hall", stair_at=(10.0, 5.0)) -> dict:
    """A storey (L1) of a house: a hall that holds a stair piece, three bedrooms and a bath, every drawn door opens off the hall (no common space).
    ``stair_levels``: the storeys that carry the same stair piece (a through stair runs on three)."""
    b = {"levels": [{"id": lid, "order": k, "elevation": 3.0 * k} for k, lid in enumerate(("L0", "L1", "L2"))], "openings": [], "furniture": [],
         "site": {"outdoor_spaces": []},
         "walls": [{"id": "w_h_s", "level_id": "L1", "start": [0, 4], "end": [12, 4], "thickness": 0.1},
                   {"id": "w_h_n", "level_id": "L1", "start": [0, 6], "end": [12, 6], "thickness": 0.1}],
         "rooms": [{"id": "r_hall", "level_id": "L1", "label": "Hol", "room_type": hall_type, "polygon": _sq(0, 4, 12, 6)},
                   {"id": "r_b1", "level_id": "L1", "label": "Yatak 1", "room_type": "bedroom", "polygon": _sq(0, 0, 4, 4)},
                   {"id": "r_b2", "level_id": "L1", "label": "Yatak 2", "room_type": "bedroom", "polygon": _sq(4, 0, 8, 4)},
                   {"id": "r_ba", "level_id": "L1", "label": "Banyo", "room_type": "bathroom", "polygon": _sq(8, 0, 12, 4)},
                   {"id": "r_b3", "level_id": "L1", "label": "Yatak 3", "room_type": "bedroom", "polygon": _sq(0, 6, 6, 10)}]}
    for lid in stair_levels:
        b["furniture"].append({"id": f"f_st_{lid}", "level_id": lid, "type": "stair",
                               "footprint": {"center": list(stair_at), "size": [3.0, 1.8], "rotation_deg": 0}})
    for i, (w, c) in enumerate((("w_h_s", [2.0, 4.0]), ("w_h_s", [6.0, 4.0]), ("w_h_s", [10.0, 4.0]), ("w_h_n", [3.0, 6.0]))):
        b["openings"].append({"id": f"d_{i}", "type": "door", "level_id": "L1", "wall_id": w, "center": c, "width": 0.9, "height": 2.1, "evidence": ARC})
    return b


def test_r8_review1_a_hall_that_holds_a_flats_own_stair_is_no_common_space_and_its_doors_are_interior_doors():
    from wenart.blender.complete import doors as DO, params

    p = params()
    b = _house8()                                              # the house stair joins L1 only (a duplex: two storeys at most)
    assert DO.common_rooms(b, "L1", p) == set() and DO.level_draws_interior_doors(b, "L1", p) == 4 and DO.no_door_levels(b, p) == []
    b2 = _house8(stair_levels=("L0", "L1"))                    # a duplex stair: one other storey
    assert DO.common_rooms(b2, "L1", p) == set() and DO.level_draws_interior_doors(b2, "L1", p) == 4
    # the wrong case of the old rule: a hall holding half a stair piece was common whatever the stair
    assert DO.level_draws_interior_doors(_house8(stair_levels=("L1",), stair_at=(10.0, 5.2)), "L1", p) == 4


def test_r8_review1_a_hall_that_holds_the_through_stair_is_common_unless_a_door_joins_it_to_a_bedroom_bath_or_kitchen():
    from wenart.blender.complete import doors as DO, params

    p = params()
    through = _house8(stair_levels=("L0", "L1", "L2"))          # the same stair on every storey: the building's stair
    assert "r_hall" not in DO.common_rooms(through, "L1", p), "its doors join it to bedrooms: a flat's own hall"
    b = _house8(stair_levels=("L0", "L1", "L2"))
    b["openings"] = [o for o in b["openings"]]
    # a stair hall: the through stair in a room with doors to a living room only
    b["rooms"] = [dict(r) for r in b["rooms"] if r["id"] in ("r_hall", "r_b3")]
    b["rooms"][1].update(room_type="living")
    b["openings"] = [{"id": "d_in", "type": "door", "level_id": "L1", "wall_id": "w_h_n", "center": [3.0, 6.0], "width": 0.9, "height": 2.1, "evidence": ARC}]
    assert "r_hall" in DO.common_rooms(b, "L1", p) and DO.level_draws_interior_doors(b, "L1", p) == 0


def test_r8_review1_the_entrance_doors_of_a_level_are_at_most_its_flats_else_the_plan_draws_interior_doors():
    from wenart.blender.complete import doors as DO, params

    p = params()
    b = _entrance_only_building(common_door=True)               # one flat (and a study room of its own), a stair hall, an entrance door off it
    for w in b["walls"]:
        if w["id"] == "w_L1_d":
            w["exterior"] = False                                # the wall between the flat and the stair hall is an inner wall
    assert DO.level_draws_interior_doors(b, "L1", p) == 0
    # the wrong case: the same flat with three drawn doors off the stair hall: that is more entrances than the one flat has
    for k, y in enumerate((1.0, 2.0, 3.0)):
        b["openings"].append({"id": f"d_L1_more{k}", "type": "door", "level_id": "L1", "wall_id": "w_L1_d", "center": [28.0, y], "width": 0.9,
                              "height": 2.1, "evidence": ARC})
    assert DO.level_draws_interior_doors(b, "L1", p) > 0 and DO.no_door_levels(b, p) == []
    assert p["door_twin_entrance_per_flat"] == 1


def _alike_twins_building(entrance=False, tag_door=False, entrance_on_twin=True) -> dict:
    """Two twin rooms with the same drawn label (the drawing does not name them apart: only the plan's no-door convention could explain the finding)."""
    b = _b8(entrance=entrance)
    for r in b["rooms"]:
        r.update(label="Salon", label_raw="SALON")
    if tag_door:
        b["walls"].append({"id": "w_L0_m", "level_id": "L0", "start": [4, 0], "end": [4, 6], "thickness": 0.2})
        b["openings"].append({"id": "d_L0_tag", "type": "door", "level_id": "L0", "wall_id": "w_L0_m", "center": [4.0, 3.0], "width": 0.9, "height": 2.1,
                              "size_tag": {"text": "90/210", "w": 0.9}})
    return b


def test_r8_review1_the_no_interior_door_waiver_is_refused_for_a_drawn_entrance_a_tagged_door_and_an_untyped_finding():
    """Findings 3, 4 and 8: the waiver may not hide a missed entrance door the plan draws, counts a door with only a size tag as drawn (the definition
    of the balcony waiver), and reads the finding's typed ``ways_in`` field, not its English text."""
    plain = _alike_twins_building()
    cx = _cx8(plain, sc=_twin_sc())
    v, msg, checks, effect, changes = _verdict8(cx, "sc001", ["r_L0_liv"])
    assert v == "accepted_inferred" and effect["waived"]["rule"] == "fit_twins_doors_not_drawn", msg
    cx2 = _cx8(_alike_twins_building(entrance=True), sc=_twin_sc())          # the plan draws an entrance door on one twin's outer wall
    v2, msg2, *_ = _verdict8(cx2, "sc001", ["r_L0_liv"])
    assert v2 == "rejected" and "d_L0_in" in msg2 and "entrance door" in msg2, msg2
    cx3 = _cx8(_alike_twins_building(tag_door=True), sc=_twin_sc())          # a door with only its size tag: the plan draws doors
    v3, msg3, *_ = _verdict8(cx3, "sc001", ["r_L0_liv"])
    assert v3 == "rejected" and "interior door" in msg3, msg3
    from wenart.blender.complete import doors as DO
    assert DO.draws_door_sign(_alike_twins_building(tag_door=True)["openings"][0]) and not DO.draws_door(_alike_twins_building(tag_door=True)["openings"][0])
    sc = _twin_sc()
    sc[0].pop("ways_in")                                                    # no typed field: the finding is not known to be about a way in
    cx4 = _cx8(plain, sc=sc)
    v4, msg4, *_ = _verdict8(cx4, "sc001", ["r_L0_liv"])
    assert v4 == "rejected" and "not about a way in" in msg4, msg4
    # the reading check writes the field (behaviour: the twin of a kitchen that has no door)
    from wenart.reading_check import sense as SN
    import test_reading_sense_20261106 as RS
    f = SN.mirror_twins(RS._twins(b_doors=0))
    assert len(f) == 1 and f[0]["ways_in"] == [1, 0]


def test_r8_review1_a_mirrored_pin_registration_carries_its_typed_fields_and_the_contract_says_so():
    from wenart.schema import contracts as C

    ok = {"method": "agent_anchor", "mirrored": True, "net_reflection": "y", "pre_pin_rotation_deg": 180.0}
    assert C.check_pin_registration(ok, "r1") == []
    assert C.check_pin_registration({"method": "agent_anchor"}, "r1") == [], "a pin that did not mirror carries neither"
    assert C.check_pin_registration({"mirrored": True, "net_reflection": "z", "pre_pin_rotation_deg": 180.0}, "r1")
    assert C.check_pin_registration({"mirrored": True, "net_reflection": "x"}, "r1"), "pre_pin_rotation_deg is missing"
    assert C.check_pin_registration({"mirrored": True, "net_reflection": None, "pre_pin_rotation_deg": "a"}, "r1")


# ================================================================================================================ review pass 2
def _two_flats(party: float) -> dict:
    """A storey with a stair hall between two flats, each entered by one drawn door off the hall; the flats share a party wall ``party`` m thick
    behind the hall (their rooms lie ``party`` m apart); inside a flat the partitions are 0.1 m."""
    h = 4.0 + party
    rooms = [("hall", "stair", "Merdiven", _sq(3.0, 0, 5.0 + party, 2.5)),
             ("a0", "hall", "Antre", _sq(0, 0, 3.0, 2.5)), ("a1", "bedroom", "Oda", _sq(0, 2.6, 4.0, 6.0)), ("a2", "living", "Salon", _sq(0, 6.1, 4.0, 10.0)),
             ("b0", "hall", "Antre", _sq(5.0 + party, 0, 8.0 + party, 2.5)), ("b1", "bedroom", "Oda", _sq(h, 2.6, 8.0 + party, 6.0)),
             ("b2", "living", "Salon", _sq(h, 6.1, 8.0 + party, 10.0))]
    return {"levels": [{"id": "L1", "order": 1}], "furniture": [], "site": {"outdoor_spaces": []},
            "rooms": [{"id": f"r_{k}", "level_id": "L1", "room_type": t, "label": l, "polygon": q} for k, t, l, q in rooms],
            "walls": [{"id": "w_a", "level_id": "L1", "start": [3.0, 0], "end": [3.0, 2.5], "thickness": 0.1},
                      {"id": "w_b", "level_id": "L1", "start": [5.0 + party, 0], "end": [5.0 + party, 2.5], "thickness": 0.1}],
            "openings": [{"id": "d_a", "type": "door", "level_id": "L1", "wall_id": "w_a", "center": [3.0, 1.2], "width": 1.0, "height": 2.1, "evidence": ARC},
                         {"id": "d_b", "type": "door", "level_id": "L1", "wall_id": "w_b", "center": [5.0 + party, 1.2], "width": 1.0, "height": 2.1, "evidence": ARC}]}


def test_r8_review2_two_flats_behind_a_party_wall_are_two_flats_and_their_entrance_doors_are_no_interior_doors():
    from wenart.blender.complete import doors as DO, params

    p = params()
    for party in (0.2, 0.6):
        b = _two_flats(party)
        common = DO.common_rooms(b, "L1", p)
        assert common == {"r_hall"}
        assert DO.flats_of(b, "L1", p, common) == 2, party            # the old 0.5 m reach made the 0.2 m party wall one flat
        assert DO.level_draws_interior_doors(b, "L1", p) == 0, party
        assert [x["level"] for x in DO.no_door_levels(b, p)] == ["L1"], party
    # a partition inside a flat does not split it; a door across a party wall joins what it joins
    b = _two_flats(0.2)
    b["openings"].append({"id": "d_x", "type": "door", "level_id": "L1", "wall_id": "w_a", "center": [3.0, 2.0], "width": 0.9, "height": 2.1, "evidence": ARC})
    common = DO.common_rooms(b, "L1", p)
    assert DO.flats_of(_two_flats(0.2), "L1", p, common) == 2
    assert 0 < p["door_twin_partition_tol_m"] < 0.1


def _lit_room(face_type):
    ring = [("r_n", "bedroom", "Oda", _sq(0, 7, 10, 10)), ("r_s", "bedroom", "Oda", _sq(0, 0, 10, 3)), ("r_w", "living", "Salon", _sq(0, 3, 3, 7))]
    rooms = ring + ([("r_e", face_type, "Doğu", _sq(7, 3, 10, 7))] if face_type else []) + [("r_t", "bedroom", "Yatak", _sq(3, 3, 7, 7))]
    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "documents": [], "level_marks": [], "furniture": [], "openings": [], "walls": [],
         "site": {"outdoor_spaces": []}, "rooms": [dict(id=i, level_id="L0", room_type=t, label=l, label_raw=l.upper(), polygon=q) for i, t, l, q in rooms]}
    loop = [{"kind": "habitable_no_window", "check": "plausibility", "level": "L0", "place": [5.0, 5.0], "element_ids": ["r_t"],
             "description": "r_t: a habitable room with no window"}]
    cx = _cx8(b, loop)
    return cx, _verdict8(cx, _lf(cx, "habitable_no_window"), ["r_t"])


def test_r8_review2_a_face_onto_a_light_well_or_a_balcony_read_as_a_room_is_an_outer_face():
    from wenart.reading_agent import fit as FT

    for typ in ("light_well", "balcony", "terrace"):
        cx, (v, msg, _c, eff, _ch) = _lit_room(typ)
        assert FT._exterior_face_m(cx, cx.src.rooms["r_t"], "L0") >= 3.0 and v == "rejected" and eff["route"] == "completion", (typ, msg)
    cx, (v, msg, *_r) = _lit_room("kitchen")                 # a room against a room on every side can take no window
    assert FT._exterior_face_m(cx, cx.src.rooms["r_t"], "L0") == 0.0 and v == "accepted_inferred", msg
    cx, (v, msg, _c, eff, _ch) = _lit_room(None)             # an open east face
    assert v == "rejected" and eff["route"] == "completion"


def test_r8_review2_the_route_is_said_first_listed_in_the_feedback_and_the_apply_report_and_checked_by_the_contract():
    from wenart.reading_agent import apply as AP
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as C

    loop = [{"kind": "habitable_no_window", "check": "plausibility", "level": "L0", "place": [2.0, 3.0], "element_ids": ["r_L0_liv"],
             "description": "r_L0_liv: a habitable room with no window"}]
    cx = _cx8(_b8(), loop)
    fid = _lf(cx, "habitable_no_window")
    v, msg, ch, eff, changes = _verdict8(cx, fid, ["r_L0_bed", "os_L0_bal", "w_L0_s", "r_L0_liv"])     # four evidence ids: the old tail was cut at three
    assert v == "rejected" and eff["route"] == "completion" and msg.startswith("[route: completion"), msg
    row = {"id": "p001", "kind": "finding_verdict", "points_at": ["r_L0_liv"], "verdict": "rejected", "label": None, "message": msg, "changes_draft": False,
           "checks": [{"name": "evidence_fits_the_finding", "ok": False}], "effect": None, "rejected_effect": eff}
    md = VF.feedback_md("p", 1, {}, [row], [], {"self_check": {"findings": []}}, [], set())
    assert "## Left to the completion stage (1)" in md and "p001" in md
    res = {"project": "p", "round": 1, "model": "m", "counts": {"accepted": 0, "from_documents": 0, "inferred": 0, "changes_draft": 0, "rejected": 1},
           "routed": [{"id": "p001", "kind": "finding_verdict", "route": "completion", "message": msg}], "rerun": None}
    assert "Rejected and left to another stage (1)" in AP.apply_md(res, {"decisions": []})
    doc = {"project": "p", "round": 1, "rejected_whole": [], "verdicts": [row]}
    assert not [m for m in C.check_verdicts(doc) if "route" in m]
    doc["verdicts"] = [dict(row, rejected_effect=dict(eff, route="somewhere"))]
    assert any("route 'somewhere'" in m for m in C.check_verdicts(doc))
    assert C.VERDICT_ROUTES == ("completion",)
    # evidence that is not the room measures nothing about the window: no route
    v2, msg2, _c, eff2, _ch = _verdict8(cx, fid, ["r_L0_bed"])
    assert v2 == "rejected" and "route" not in eff2 and not msg2.startswith("[route")


# ================================================================================================================ review pass 3
def _plan_with_flats(gap: float, doors: bool = False) -> dict:
    """One dwelling (a hall, three rooms) on a storey whose rooms lie ``gap`` m apart (its partitions); ``doors``: the hall joins them by drawn doors."""
    rooms = [("h", "hall", "Antre", _sq(0, 0, 3, 2.5)), ("b", "bedroom", "Oda", _sq(0, 2.5 + gap, 3, 6)), ("l", "living", "Salon", _sq(3 + gap, 0, 8, 6)),
             ("k", "kitchen", "Mutfak", _sq(0, 6 + gap, 8, 9))]
    b = {"levels": [{"id": "L1", "order": 1, "elevation": 3.0}], "furniture": [], "site": {"outdoor_spaces": []},
         "rooms": [{"id": f"r_{k}", "level_id": "L1", "room_type": t, "label": l, "polygon": q} for k, t, l, q in rooms], "walls": [], "openings": []}
    if doors:
        b["walls"] = [{"id": "w1", "level_id": "L1", "start": [0, 2.5], "end": [3, 2.5 + gap], "thickness": gap},
                      {"id": "w2", "level_id": "L1", "start": [3, 1.2], "end": [3 + gap, 1.2], "thickness": gap}]
        b["openings"] = [{"id": "d1", "type": "door", "level_id": "L1", "wall_id": "w1", "center": [1.5, 2.5 + gap / 2], "width": 0.9, "height": 2.1, "evidence": ARC},
                         {"id": "d2", "type": "door", "level_id": "L1", "wall_id": "w2", "center": [3 + gap / 2, 1.2], "width": 0.9, "height": 2.1, "evidence": ARC}]
    return b


def test_r8_review3_the_partition_is_measured_on_the_building_and_one_dwelling_is_one_flat_at_any_thickness_even_without_doors():
    from wenart.blender.complete import doors as DO, params

    p = params()
    for gap in (0.10, 0.15, 0.16, 0.25):
        b = _plan_with_flats(gap, doors=True)
        c = DO.common_rooms(b, "L1", p)
        assert abs(DO.partition_m(b, p) - gap) < 1e-6, gap
        assert DO.flats_of(b, "L1", p, c) == 1, gap
        # the same hairline either side of the limit is no flip: a 0.1500001 m partition is a partition (a tolerance, never an exact compare)
    b = _plan_with_flats(0.1500001)
    assert DO.flats_of(b, "L1", p, DO.common_rooms(b, "L1", p)) == 1
    for gap in (0.10, 0.15):                                     # no door at all: the building's default partition and its tolerance
        b = _plan_with_flats(gap)
        assert DO.partition_m(b, p) == p["door_twin_partition_default_m"]
        assert DO.flats_of(b, "L1", p, DO.common_rooms(b, "L1", p)) == 1, gap
    # a 0.2 m party wall in a building whose measured partitions are 0.1 m is a party wall; where the partitions measure 0.25 m, 0.2 m is a partition
    two = _two_flats(0.2)
    assert DO.flats_of(two, "L1", p, DO.common_rooms(two, "L1", p)) == 2
    assert p["door_twin_partition_tol_m"] == 0.03 and "door_twin_flat_gap_m" not in p


def _two_flats_with_balconies(kind="room") -> dict:
    """The two-flat storey on an upper level (L0 under it is the entrance storey), each flat with two balcony doors from its bedroom and living room."""
    b = _two_flats(0.2)
    b["levels"] = [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}]
    spots = [("a1", [0.0, 4.0]), ("a2", [0.0, 8.0]), ("b1", [8.2, 4.0]), ("b2", [8.2, 8.0])]
    for k, (rid, c) in enumerate(spots):
        left = c[0] == 0.0
        x0, x1 = (-2.0, 0.0) if left else (8.2, 10.2)
        poly = _sq(x0, c[1] - 1.5, x1, c[1] + 1.5)
        if kind == "room":
            b["rooms"].append({"id": f"r_bal{k}", "level_id": "L1", "room_type": "balcony", "label": "Balkon", "polygon": poly})
        else:
            b["site"]["outdoor_spaces"].append({"id": f"os_bal{k}", "level_id": "L1", "kind": "balcony", "label": "Balkon", "polygon": poly})
        b["walls"].append({"id": f"w_bal{k}", "level_id": "L1", "start": [c[0], c[1] - 1.5], "end": [c[0], c[1] + 1.5], "thickness": 0.2, "exterior": True})
        b["openings"].append({"id": f"d_bal{k}", "type": "door", "level_id": "L1", "wall_id": f"w_bal{k}", "center": c, "width": 0.9, "height": 2.1, "evidence": ARC})
    return b


def test_r8_review3_a_balcony_door_is_no_entrance_and_no_interior_door_so_a_two_flat_storey_still_draws_none():
    from wenart.blender.complete import doors as DO, params

    p = params()
    for kind in ("room", "outline"):
        b = _two_flats_with_balconies(kind)
        common = DO.common_rooms(b, "L1", p)
        kinds = {o["id"]: k for o, _w, _t, k in DO.door_kinds(b, "L1", p)}
        assert [i for i, k in kinds.items() if k == "balcony"] == ["d_bal0", "d_bal1", "d_bal2", "d_bal3"], (kind, kinds)
        assert DO.flats_of(b, "L1", p, common) == 2, kind
        assert [o["id"] for o, _t in DO.entrance_doors(b, "L1", p)] == ["d_a", "d_b"], kind
        assert DO.level_draws_interior_doors(b, "L1", p) == 0, kind        # the old count: 6 entrance-like doors over 2 flats made every door interior
        assert [x["level"] for x in DO.no_door_levels(b, p)] == ["L1"], kind
    # a door to the outside from a bedroom that is no balcony: an outer door on an upper storey, neither an entrance nor an interior door; the same on the
    # entrance storey, or from a hall, is an entrance
    b = _two_flats(0.2)
    b["levels"] = [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}]
    b["walls"].append({"id": "w_out", "level_id": "L1", "start": [0, 3], "end": [0, 5], "thickness": 0.2, "exterior": True})
    b["openings"].append({"id": "d_out", "type": "door", "level_id": "L1", "wall_id": "w_out", "center": [0.0, 4.0], "width": 0.9, "height": 2.1, "evidence": ARC})
    assert {o["id"]: k for o, _w, _t, k in DO.door_kinds(b, "L1", p)}["d_out"] == "outer"
    assert DO.level_draws_interior_doors(b, "L1", p) == 0
    b["levels"] = [{"id": "L1", "order": 1, "elevation": 0.0}]
    assert {o["id"]: k for o, _w, _t, k in DO.door_kinds(b, "L1", p)}["d_out"] == "entrance"


# ================================================================================================================ review pass 4
def test_r8_review4_partition_m_is_never_stale_after_an_in_place_edit_for_two_buildings_or_for_other_parameters():
    from wenart.blender.complete import doors as DO, params

    p = params()
    b = _plan_with_flats(0.25, doors=True)
    assert abs(DO.partition_m(b, p) - 0.25) < 1e-6
    for o in b["openings"]:                      # in place, the counts unchanged: no door joins a pair any more
        o["type"] = "window"
    assert DO.partition_m(b, p) == p["door_twin_partition_default_m"]
    # two buildings, one after the other (and a freed one: the memory id may be reused): each gets its own value
    for gap in (0.10, 0.25, 0.10, 0.25):
        x = _plan_with_flats(gap, doors=True)
        assert abs(DO.partition_m(x, p) - gap) < 1e-6, gap
        del x
    # the three parameters are read on every call
    c = _plan_with_flats(0.25, doors=True)
    assert abs(DO.partition_m(c, p) - 0.25) < 1e-6
    assert DO.partition_m(c, dict(p, door_twin_partition_range_m=[0.05, 0.2])) == p["door_twin_partition_default_m"]
    assert DO.partition_m(c, dict(p, door_twin_partition_default_m=0.07, door_twin_partition_range_m=[0.3, 0.4])) == 0.07
    assert not hasattr(DO, "_PARTITION_CACHE")
