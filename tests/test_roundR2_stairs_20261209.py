"""Round R2 (9 Dec 2026), items 2, 3 and 4: what the reasoning reader says about stairs acts on the reading.

Item 2: the riser check of ``stair_route`` reads the drawn treads (winders included). Item 3: a stair that is the top flight of a lower
stair (``"to": "none"`` and ``"top_of"``). Item 4: the vetoes of the stair completions are applied. The producers are
``wenart.reading_agent.verify`` and ``apply``; the consumer is ``wenart.ingest.agent_reading`` (the ingest's end) and the build's
completions. No pod, no model, no network.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from wenart.ingest import agent_reading as AGR
from wenart.schema import contracts as C
from wenart.reading_agent import verify as VF
from wenart.reading_agent.source import Source


# ============================================================================================================ item 2
# the riser check of stair_route reads the drawn treads (winders included)
def _stair_ctx(stair: dict, rise: float = 3.0, texts=None, drawing: bool = False):
    """A reading of two storeys ``rise`` m apart with one stair on the lower, as a ``verify`` context. ``texts`` is what
    ``Source.texts_in`` would give; ``drawing`` gives the stair a file, a scale and a box so that the texts are looked for."""
    building = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": float(rise)}],
                "walls": [], "openings": [], "rooms": [], "level_marks": [], "documents": [],
                "furniture": [{"id": "f_L0_001", "level_id": "L0", "type": "stair",
                               "footprint": {"center": [5.0, 5.0], "size": [2.6, 2.6], "rotation_deg": 0.0}, "stair": stair}]}
    src = Source("p", building, {})
    if texts is not None:
        src.texts_in = lambda file, box, limit=200: list(texts)
    if drawing:
        real = src.resolve

        def resolve(ref):
            t = real(ref)
            if t.kind == "stair":
                t.file, t.mpu, t.box = "x.dxf", 0.01, (400.0, 400.0, 660.0, 660.0)
            return t
        src.resolve = resolve
    return VF.Ctx(src, {}, [], VF.params())


WINDER = {"flights": [{"start": [1, 1], "end": [1, 2], "width": 1.2, "lines": 4, "spacing": 0.26},
                      {"start": [2, 2], "end": [2, 1], "width": 1.2, "lines": 4, "spacing": 0.28}],
          "direction": [0.0, 1.0], "direction_assumed": False, "winders": 9, "steps_drawn": 17,
          "formula": {"risers": 17, "riser_m": 0.175, "rise_m": 2.9, "text": "(17X17.50Rh=290/27)"}}


def _route(cx, to="L1", direction="up"):
    return VF.v_stair_route(cx, {"id": "s", "kind": "stair_route", "points_at": ["f_L0_001"],
                                 "answer": {"from": "L0", "to": to, "direction": direction}})


def test_item2_a_winder_stair_of_17_treads_over_3_m_fits_its_risers_it_was_rejected_by_counting_the_straight_arms_only():
    verdict, msg, checks, effect, changes = _route(_stair_ctx(WINDER))
    assert verdict != VF.REJECTED, msg
    assert effect["risers"]["risers"] == 17 and effect["risers"]["kind"] == "note" and effect["riser_m"] == pytest.approx(0.176, abs=0.001)
    assert "17 risers" in msg and "stair note" in msg
    rb = next(c for c in checks if c["name"] == "riser_height")
    assert rb["ok"] and rb["value"] == pytest.approx(0.176, abs=0.001)
    # the straight arms alone (4 + 4 lines, 2 flights: 10 risers) said 0.300 m: that count is the draft's, no longer the measure
    assert effect["risers"]["draft_count"] == 4 + 4 + 9 + 2
    assert "tread_count" not in effect and changes is False                # the record holds the 17 drawn already


def test_item2_the_numbered_treads_are_read_when_there_is_no_stair_note():
    stair = dict(WINDER)
    stair.pop("formula")
    verdict, msg, checks, effect, _ = _route(_stair_ctx(stair))
    assert verdict != VF.REJECTED and effect["risers"]["kind"] == "numbers" and effect["risers"]["risers"] == 17
    assert "numbered treads" in msg


def test_item2_a_drawn_count_is_divided_as_it_stands_a_wrong_storey_is_rejected_with_the_source():
    verdict, msg, checks, effect, _ = _route(_stair_ctx(WINDER, rise=4.4))          # 4.4 m over 17 risers: 0.259 m each
    assert verdict == VF.REJECTED and "17 risers" in msg and "0.259" in msg
    verdict, msg, *_ = _route(_stair_ctx(WINDER, rise=3.4))                          # the note rises 2.90 m: 0.5 m from a 3.4 m storey
    assert verdict == VF.REJECTED and "stair note rises" in msg


def test_item2_the_draft_count_has_a_named_tolerance_band_and_no_drawn_number_means_no_correction():
    stair = {"flights": [{"lines": 6}, {"lines": 6}], "direction": [0.0, 1.0], "direction_assumed": True, "winders": 3}
    cx = _stair_ctx(stair)
    verdict, msg, checks, effect, _ = _route(cx)
    assert effect["risers"]["kind"] == "draft" and effect["risers"]["risers"] == 6 + 6 + 3 + 2
    assert verdict != VF.REJECTED and "any of" in next(c for c in checks if c["name"] == "riser_height")["note"]
    assert "tread_count" not in effect
    assert (cx.p["riser_count_below"], cx.p["riser_count_above"]) == (1, 2)
    bad = {"flights": [{"lines": 3}, {"lines": 3}], "direction": [0.0, 1.0], "direction_assumed": True}     # too few lines even with the band
    assert _route(_stair_ctx(bad))[0] == VF.REJECTED


def test_item2_a_count_the_drawing_gives_above_the_record_corrects_it_and_apply_writes_it_labelled():
    stair = {"flights": [{"lines": 4}, {"lines": 4}], "direction": [0.0, 1.0], "direction_assumed": False, "steps_drawn": 10}
    texts = [{"id": "TEXT:A1", "text": "17 x 17.5 = 2.98", "at": [5, 5], "layer": "L", "height": 0.2}]
    verdict, msg, checks, effect, changes = _route(_stair_ctx(stair, texts=texts, drawing=True))
    assert verdict != VF.REJECTED, msg
    assert effect["risers"]["kind"] == "note" and effect["risers"]["risers"] == 17
    assert effect["tread_count"] == {"was": 10, "draft_count": 4 + 4 + 0 + 2, "drawn": 17, "source": effect["risers"]["source"]}
    assert changes is True
    building = {"furniture": [{"id": "f_L0_001", "level_id": "L0", "type": "stair", "footprint": {"center": [5.0, 5.0]}, "stair": dict(stair)}],
                "levels": [{"id": "L0"}, {"id": "L1"}]}
    dec = {"id": "s", "kind": "stair_route", "label": "inferred", "model": "m", "round": 1, "reason": "17 risers", "message": msg,
           "effect": dict(effect, climbs_toward="up", op="stair_route")}
    got = AGR.apply_building(building, {"project": "p", "decisions": [dec]})
    assert got[0]["outcome"] == "applied" and "17 risers" in got[0]["message"]
    piece = building["furniture"][0]
    assert piece["stair"]["steps_drawn"] == 17
    assert piece["adjusted_by_ai"]["by"] == "agent" and piece["adjusted_by_ai"]["changed"]["steps_drawn"] == [10, 17]
    # a count the record holds already changes nothing
    again = AGR.apply_building({"furniture": [{"id": "f_L0_001", "level_id": "L0", "type": "stair",
                                               "stair": {"direction": [0.0, 1.0], "steps_drawn": 17, "direction_assumed": False}}],
                                "levels": []}, {"project": "p", "decisions": [dec]})
    assert again[0]["outcome"] == "confirmed"


def test_item2_numbers_in_the_drawing_form_a_run_only_when_most_of_them_are_there():
    stair = {"flights": [], "direction": [0.0, 1.0], "direction_assumed": False}
    run = [{"id": f"TEXT:{i}", "text": str(i), "at": [0, 0], "layer": "x", "height": 0.1} for i in range(1, 18)]
    cx = _stair_ctx(stair, texts=run, drawing=True)
    got = VF.scan_treads(cx, cx.thing("f_L0_001", "stair"))
    assert got["numbers"]["risers"] == 17 and got["note"] is None
    cx.src.texts_in = lambda file, box, limit=200: [r for r in run if int(r["text"]) in (1, 2, 17)]     # three numbers: no run
    assert VF.scan_treads(cx, cx.thing("f_L0_001", "stair"))["numbers"] is None
    # the drawing's higher number beats the record's lower one
    cx2 = _stair_ctx({"flights": [{"lines": 4}], "direction": [0.0, 1.0], "direction_assumed": False, "steps_drawn": 9}, texts=run, drawing=True)
    tr = VF.drawn_treads(cx2, cx2.thing("f_L0_001", "stair"))
    assert tr["kind"] == "numbers" and tr["risers"] == 17 and tr["steps_drawn"] == 9


def test_review_s2_the_nearest_note_that_fits_the_storey_is_read_and_a_note_that_fits_nothing_is_named():
    stair = {"flights": [{"lines": 4}, {"lines": 4}], "direction": [0.0, 1.0], "direction_assumed": False}
    near = {"id": "TEXT:N1", "text": "12 x 17 = 2.04", "at": [530.0, 540.0], "layer": "L", "height": 0.2}      # 0.10 m from the stair, 2.04 m rise
    far = {"id": "TEXT:F1", "text": "17 x 17.5 = 2.98", "at": [600.0, 530.0], "layer": "L", "height": 0.2}      # 0.70 m, 2.98 m rise
    cx = _stair_ctx(stair, rise=3.0, texts=[far, near], drawing=True)
    t = cx.thing("f_L0_001", "stair")
    assert VF.scan_treads(cx, t)["note"]["text_id"] == "TEXT:N1"                          # no storey given: the nearest note
    got = VF.scan_treads(cx, t, 3.0)
    assert got["note"]["text_id"] == "TEXT:F1" and got["note"]["risers"] == 17            # the storey is 3.0 m: the nearer note fits nothing
    assert len(got["ignored"]) == 1 and "TEXT:N1" in got["ignored"][0] and "2.04 m" in got["ignored"][0]
    verdict, msg, _, effect, _ = _route(cx)
    assert verdict != VF.REJECTED and effect["risers"]["risers"] == 17 and effect["risers"]["kind"] == "note", msg
    assert "not read (it fits no storey rise)" in msg and "TEXT:N1" in msg and effect["risers"]["ignored_notes"] == got["ignored"]
    # the order of the drawing's texts does not decide: the distance does
    assert VF.scan_treads(_stair_ctx(stair, texts=[near, far], drawing=True), t, 3.0)["note"]["text_id"] == "TEXT:F1"
    # a note that fits nothing is no stair note: the draft count stands and the note is named
    only = _stair_ctx(stair, rise=3.0, texts=[near], drawing=True)
    verdict, msg, _, effect, _ = _route(only)
    assert effect["risers"]["kind"] == "draft" and "TEXT:N1" in msg and effect["risers"]["ignored_notes"]
    # two notes that fit: the nearer wins
    both = _stair_ctx(stair, rise=3.0, texts=[far, dict(far, id="TEXT:F2", text="17 x 17 = 2.89", at=[540.0, 530.0])], drawing=True)
    assert VF.scan_treads(both, both.thing("f_L0_001", "stair"), 3.0)["note"]["text_id"] == "TEXT:F2"

# ============================================================================================================ item 3
# a stair drawn on its own plan that is the top flight of the stair from the level below
def _top_ctx(upper_center=(5.0, 5.0), rooms_above=True, stair_above=False, void_above=False):
    """L0 holds the lower stair, L1 the stair that tops it, L2 the rooms (or a stair, or a void) over it."""
    def stair(sid, lid, c):
        return {"id": sid, "level_id": lid, "type": "stair", "footprint": {"center": list(c), "size": [2.6, 2.6], "rotation_deg": 0.0},
                "stair": {"flights": [{"start": [c[0], c[1] - 1.0], "end": [c[0], c[1] + 1.0], "width": 1.2, "lines": 8, "spacing": 0.25}],
                          "direction": [0.0, 1.0], "direction_assumed": False, "steps_drawn": 17}}
    furniture = [stair("f_L0_001", "L0", (5.0, 5.0)), stair("f_L1_001", "L1", upper_center)]
    if stair_above:
        furniture.append(stair("f_L2_001", "L2", (5.0, 5.0)))
    room = {"id": "r_L2_001", "level_id": "L2", "room_type": "bedroom", "label": "bedroom", "polygon": [[2, 2], [9, 2], [9, 9], [2, 9]]}
    rooms = [room] if rooms_above else []
    if void_above:
        rooms = [{"id": "r_L2_002", "level_id": "L2", "room_type": "stair", "label": "stair hall", "polygon": [[3, 3], [7, 3], [7, 7], [3, 7]]}]
    building = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0},
                           {"id": "L2", "order": 2, "elevation": 6.0}],
                "walls": [], "openings": [], "rooms": rooms, "level_marks": [], "documents": [], "furniture": furniture}
    return VF.Ctx(Source("p", building, {}), {}, [], VF.params())


def _top(cx, top="f_L0_001", to="none", ref="f_L1_001", fr="L1"):
    return VF.v_stair_route(cx, {"id": "s", "kind": "stair_route", "points_at": [ref],
                                 "answer": {"from": fr, "to": to, "direction": "up", "top_of": top}})


def test_item3_the_stair_that_tops_a_lower_stair_is_accepted_where_the_level_above_draws_rooms_over_it():
    verdict, msg, checks, effect, changes = _top(_top_ctx())
    assert verdict == VF.FROM_DOCUMENTS, msg
    assert effect["top_of"] == "f_L0_001" and effect["to"] == "none" and effect["top_of_measured"]["level_above"] == "L2"
    assert effect["top_of_measured"]["overlap_share"] == pytest.approx(1.0) and effect["top_of_measured"]["room_share_above"] >= 0.99
    assert {c["name"] for c in checks} >= {"same_place", "level_above_has_rooms_over_it", "no_stair_well_above", "lower_stair_risers_fit"}
    assert all(c["ok"] for c in checks)


def test_item3_a_stair_well_or_a_stair_on_the_level_above_says_the_stair_continues_it_is_rejected():
    verdict, msg, checks, *_ = _top(_top_ctx(stair_above=True))
    assert verdict == VF.REJECTED and "f_L2_001" in msg and "continues up" in msg
    verdict, msg, *_ = _top(_top_ctx(void_above=True))
    assert verdict == VF.REJECTED and "open space" in msg
    verdict, msg, *_ = _top(_top_ctx(rooms_above=False))
    assert verdict == VF.REJECTED and "cover only 0%" in msg


def test_item3_stairs_in_two_places_or_on_the_wrong_storeys_or_without_the_pair_are_rejected():
    verdict, msg, *_ = _top(_top_ctx(upper_center=(12.0, 5.0)))
    assert verdict == VF.REJECTED and "do not stand in one place" in msg
    verdict, msg, *_ = _top(_top_ctx(), fr="L0")                                       # the stair stands on L1
    assert verdict == VF.REJECTED and "stands on L1" in msg
    verdict, msg, *_ = _top(_top_ctx(), to="L2")                                       # top_of goes with "to": "none"
    assert verdict == VF.REJECTED and "top_of goes with" in msg
    verdict, msg, *_ = _top(_top_ctx(), top="f_L1_001")                                # a stair does not top itself
    assert verdict == VF.REJECTED and "the storey just below" in msg


def _top_building(slab_opening=True):
    def stair(sid, lid, c):
        return {"id": sid, "level_id": lid, "type": "stair", "footprint": {"center": list(c), "size": [2.6, 2.6], "rotation_deg": 0.0},
                "stair": {"direction": [0.0, 1.0], "direction_assumed": False}}
    slab = {"id": "sl_L2", "above_level_id": "L2", "below_level_id": "L1", "stairs": ["f_L1_001"], "evidence": [],
            "openings": [{"id": "sv_L2_001", "kind": "stair_void", "furniture_id": "f_L1_001", "polygon": [[4, 4], [6, 4], [6, 6], [4, 6]]}]
            if slab_opening else []}
    return {"levels": [{"id": "L0"}, {"id": "L1"}, {"id": "L2"}], "furniture": [stair("f_L0_001", "L0", (5.0, 5.0)), stair("f_L1_001", "L1", (5.0, 5.0))],
            "slabs": [slab, {"id": "sl_L1", "above_level_id": "L1", "below_level_id": "L0", "stairs": ["f_L0_001"], "evidence": [],
                             "openings": [{"id": "sv_L1_001", "kind": "stair_void", "furniture_id": "f_L0_001",
                                           "polygon": [[4, 4], [6, 4], [6, 6], [4, 6]]}]}]}


def _top_decision():
    verdict, msg, checks, effect, _ = _top(_top_ctx())
    return {"id": "s", "kind": "stair_route", "label": "inferred", "model": "m", "round": 1, "reason": "the top flight", "message": msg,
            "confidence": 0.8, "effect": dict(effect, op="stair_route")}


def test_item3_applied_the_two_records_become_one_stair_labelled_and_the_slab_above_loses_the_opening():
    building = _top_building()
    got = AGR.apply_building(building, {"project": "p", "decisions": [_top_decision()]})
    assert got[0]["outcome"] == "applied", got
    upper, lower = building["furniture"][1], building["furniture"][0]
    assert upper["build"] is False and upper["stair"]["top_of"] == "f_L0_001" and lower["stair"]["continues_as"] == "f_L1_001"
    assert upper["adjusted_by_ai"]["by"] == "agent" and upper["adjusted_by_ai"]["rule"] == "reading_agent_stair_top_of"
    assert lower["adjusted_by_ai"]["by"] == "agent"
    slab = next(s for s in building["slabs"] if s["id"] == "sl_L2")
    assert slab["openings"] == [] and slab["stairs"] == []
    ev = [e for e in slab["evidence"] if e.get("rule") == "stair_ends_below"]
    assert ev and ev[0]["entity"] == "f_L1_001" and ev[0]["model"] == "m"
    assert [o["id"] for o in next(s for s in building["slabs"] if s["id"] == "sl_L1")["openings"]] == ["sv_L1_001"]    # the lower stair keeps its own
    # the shell reads the rule from the slab's evidence (the one place that tells it not to cut the opening)
    assert {x for e in slab["evidence"] if e.get("rule") == "stair_ends_below" for x in str(e["entity"]).split(",")} == {"f_L1_001"}
    # a second apply changes nothing
    again = AGR.apply_building(building, {"project": "p", "decisions": [_top_decision()]})
    assert again[0]["outcome"] == "confirmed"


def test_item3_apply_changes_nothing_when_the_level_above_holds_a_stair_over_the_piece_or_the_lower_stair_is_gone():
    building = _top_building()
    building["furniture"].append({"id": "f_L2_001", "level_id": "L2", "type": "stair", "stair": {},
                                  "footprint": {"center": [5.0, 5.0], "size": [2.6, 2.6], "rotation_deg": 0.0}})
    dec = _top_decision()
    got = AGR.apply_building(building, {"project": "p", "decisions": [dec]})
    assert got[0]["outcome"] == "failed" and "f_L2_001" in got[0]["message"]
    assert building["furniture"][1].get("build") is None and building["slabs"][0]["openings"]
    building = _top_building()
    building["furniture"] = building["furniture"][1:]
    dec = _top_decision()
    dec["effect"]["top_of_measured"] = {"level": "L0", "place": None}
    assert AGR.apply_building(building, {"project": "p", "decisions": [dec]})[0]["outcome"] == "not_found"


# ============================================================================================================ item 4
# the vetoes of the stair completions are applied: verify measures the arrival (after the pinned registration), the build skips the
# completion and says so in its log
def _house_ok():
    """The F1 stair test house after its passage is cut (the way the build completes it): the stair from L0 arrives on the main floor of L1."""
    from wenart.blender import stair_access as SA

    b = _house_pocket()
    SA.fix_arrivals(b)
    b.pop("completions", None)
    return b


def _house_pocket():
    from tests.test_roundF1_complete_20261208 import stair_house
    return stair_house()


def _shift_level(b, level, dx, dy):
    """The rooms, walls and openings of ``level`` laid ``(dx, dy)`` off (a registration error the test makes)."""
    for r in b["rooms"]:
        if r.get("level_id") == level:
            r["polygon"] = [[x + dx, y + dy] for x, y in r["polygon"]]
    for w in b["walls"]:
        if w.get("level_id") == level:
            w["start"], w["end"] = [w["start"][0] + dx, w["start"][1] + dy], [w["end"][0] + dx, w["end"][1] + dy]
    for o in b["openings"]:
        if o.get("level_id") == level and o.get("center"):
            o["center"] = [o["center"][0] + dx, o["center"][1] + dy]
    return b


def _veto_cx(building, kind="stair_own_floor", stair="st0", pins=None):
    from wenart.reading_agent.source import Source

    comp = {"id": "cp_stair_arrival_001", "rule": "f1_stair_arrival", "kind": kind, "level": "L0", "items": [stair], "reason": f"stair {stair}: x",
            "label": "inferred"}
    cx = VF.Ctx(Source("p", building, {}), {"completions": [comp]}, [{"id": "q004", "kind": "completion", "completion": comp["id"]}], VF.params())
    cx.pins = dict(pins or {})
    return cx


def _veto(cx, ref):
    return VF.v_completion(cx, {"id": "v", "kind": "completion", "points_at": [ref], "answer": {"completion": "none"}})


def test_item4_a_veto_of_stair_own_floor_holds_when_the_arrival_reaches_the_main_floor_named_by_stair_completion_or_question_id():
    for ref in ("st0", "cp_stair_arrival_001", "q004"):
        verdict, msg, checks, effect, changes = _veto(_veto_cx(_house_ok()), ref)
        assert verdict == VF.FROM_DOCUMENTS, (ref, msg)
        assert effect["veto_stairs"] == ["st0"] and effect["veto_kinds"] == ["stair_own_floor"] and effect["vetoes"] == ["cp_stair_arrival_001"]
        assert changes is True and VF.NOT_APPLIED not in VF.accepted_note(msg, effect)             # applied, no longer "recorded"


def test_item4_a_veto_is_refused_when_the_arrival_is_a_pocket_and_holds_after_the_pinned_registration():
    pocket = _house_pocket()
    verdict, msg, checks, effect, _ = _veto(_veto_cx(pocket, "stair_passage"), "st0")
    assert verdict == VF.REJECTED and "pocket" in msg and effect["stair_measured"]["st0"]["arrival"]["ok"] is False
    # the same hall laid 3 m east of the stair: measured unpinned the stair arrives on no floor of the main one; with the pin that moves
    # the upper level back by 3 m the arrival lies in the room that reaches the main floor
    off = _shift_level(_house_ok(), "L1", 3.0, 0.0)
    assert _veto(_veto_cx(off), "st0")[0] == VF.REJECTED
    verdict, msg, checks, effect, _ = _veto(_veto_cx(off, pins={"L1": (-3.0, 0.0)}), "st0")
    assert verdict == VF.FROM_DOCUMENTS and effect["stair_measured"]["st0"]["shift_m"] == [-3.0, 0.0] and "after the pinned shift" in msg
    assert any(c["note"].startswith("measured with the pinned registration") for c in checks if c.get("note"))


def test_item4_the_verdict_loop_measures_the_anchors_first_so_a_veto_sees_the_pin(monkeypatch, tmp_path):
    seen = {}

    def fake_verdict(cx, rec):
        seen.setdefault("order", []).append(rec["kind"])
        if rec["kind"] == "stacking_anchor":
            return {"id": rec["id"], "kind": "stacking_anchor", "points_at": rec["points_at"], "verdict": VF.FROM_DOCUMENTS, "changes_draft": True,
                    "effect": {"op": "stacking_anchor", "levels": ["L0", "L1"], "shift_m": [-3.0, 0.0]}}
        seen["pins"] = dict(cx.pins)
        return {"id": rec["id"], "kind": rec["kind"], "points_at": rec["points_at"], "verdict": VF.INFERRED, "changes_draft": False, "effect": None}
    monkeypatch.setattr(VF, "verdict_of", fake_verdict)
    doc = {"project": "p", "model": "m", "round": 1, "proposals": [
        {"id": "a", "kind": "completion", "points_at": ["st0"], "answer": {"completion": "none"}, "reason": "r", "confidence": 0.5},
        {"id": "b", "kind": "stacking_anchor", "points_at": ["x", "y"], "answer": {"levels": ["L0", "L1"]}, "reason": "r", "confidence": 0.5}]}
    monkeypatch.setattr(VF.SC, "load", lambda path: doc)
    packet = tmp_path / "pk"
    packet.mkdir()
    (packet / "draft.json").write_text("{}", encoding="utf-8")
    (packet / "questions.json").write_text('{"questions": []}', encoding="utf-8")
    monkeypatch.setattr(VF, "Source", SimpleNamespace(from_packet=lambda *a, **k: SimpleNamespace(ensure_converted=lambda: None)))
    try:
        VF.verify("p", packet, tmp_path / "pr.json", tmp_path / "out", projects_dir=tmp_path)
    except Exception:                                          # the harness around the loop is not what this test is about
        pass
    assert seen.get("order", [None])[0] == "stacking_anchor" and seen.get("pins") == {"L1": (-3.0, 0.0)}


def test_item4_a_veto_of_a_door_landing_holds_when_something_is_outside_the_door(monkeypatch):
    from wenart.reading_check import structure as S
    from wenart.reading_agent.source import Source

    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "walls": [], "rooms": [], "furniture": [], "level_marks": [], "documents": [],
         "openings": [{"id": "d1", "type": "door", "level_id": "L0", "wall_id": "w1", "center": [1.0, 1.0], "width": 0.9}]}
    cx = VF.Ctx(Source("p", b, {}), {"completions": []}, [], VF.params())
    monkeypatch.setattr(S, "doors_into_air", lambda building, shapes=None: [])
    verdict, msg, *_ = _veto(cx, "d1")
    assert verdict == VF.FROM_DOCUMENTS and "no landing" in msg
    monkeypatch.setattr(S, "doors_into_air", lambda building, shapes=None: [{"element_ids": ["d1"], "message": "door d1 has nothing outside"}])
    verdict, msg, checks, effect, _ = _veto(cx, "d1")
    assert verdict == VF.REJECTED and "steps onto nothing" in msg and effect["veto_doors"] == ["d1"]


def _veto_decision(kinds, stairs=(), doors=()):
    return {"id": "v1", "kind": "completion", "label": "from_documents", "model": "m", "round": 1, "reason": "the arrival is on the main floor",
            "message": "m", "confidence": 0.8,
            "effect": {"op": "completion", "target": "st0", "level": "L0", "completion": "none", "vetoes": ["cp_stair_arrival_001"],
                       "veto_kinds": list(kinds), "veto_stairs": list(stairs), "veto_doors": list(doors)}}


def test_item4_applied_the_veto_becomes_a_row_the_build_reads_and_the_contract_holds():
    b = _house_pocket()
    got = AGR.apply_building(b, {"project": "p", "decisions": [_veto_decision(["stair_passage"], ["st0"])]})
    assert got[0]["outcome"] == "applied" and "stair_passage" in got[0]["message"]
    row = b["agent_completions"][0]
    assert row["action"] == "veto_completion" and row["stairs"] == ["st0"] and row["kinds"] == ["stair_passage"] and row["model"] == "m"
    assert C.check_agent_completions(b) == [] and C.check_veto_effect(_veto_decision(["stair_passage"], ["st0"])["effect"], "x") == []
    assert C.check_veto_effect({"veto_kinds": ["stair_passage"]}, "x")                           # a veto that names nothing is a problem
    from wenart.blender.complete import slabs as SL
    assert SL.agent_slabs(b, "L0") == (set(), set())                                              # the slab rule does not read it
    unknown = AGR.apply_building(_house_pocket(), {"project": "p", "decisions": [_veto_decision(["stair_passage"], ["nope"])]})
    assert unknown[0]["outcome"] == "not_found"


def test_item4_the_build_skips_the_vetoed_completion_and_logs_the_reason():
    from wenart.blender import stair_access as SA

    plain = _house_pocket()
    assert SA.fix_arrivals(plain)["open"] == 0 and any(c["kind"] == "stair_passage" for c in plain["completions"])      # without a veto: built
    b = _house_pocket()
    AGR.apply_building(b, {"project": "p", "decisions": [_veto_decision(["stair_passage"], ["st0"])]})
    drawn = len(b["openings"])
    res = SA.fix_arrivals(b)
    row = next(r for r in res["stairs"] if r["stair"] == "st0")
    assert row["status"] == "open" and row["agent_vetoed"] == ["v1"] and "vetoed" not in row["reason"].split(":")[0]
    assert "skipped by the reasoning reader's veto v1" in row["reason"] and "the arrival is on the main floor" in row["reason"]
    assert len(b["openings"]) == drawn and not b.get("completions")                                  # nothing was cut
    assert b["agent_completion_skips"][0]["kind"] == "stair_passage" and b["agent_completion_skips"][0]["veto"] == "v1"
    # a veto of another kind leaves the passage to be made
    other = _house_pocket()
    AGR.apply_building(other, {"project": "p", "decisions": [_veto_decision(["stair_continues"], ["st0"])]})
    assert SA.fix_arrivals(other)["open"] == 0 and any(c["kind"] == "stair_passage" for c in other["completions"])


def test_item4_a_vetoed_door_landing_builds_no_landing():
    from wenart.blender.complete import landings as LA

    b = {"openings": [{"id": "d1", "type": "door", "level_id": "L1"}], "rooms": [], "levels": [], "walls": [],
         "agent_completions": [{"id": "v9", "action": "veto_completion", "kinds": ["door_landing"], "doors": ["d1"], "model": "m", "round": 1,
                                "reason": "a terrace stands outside"}]}
    rec, why = LA.land_door(b, "d1")
    assert rec is None and "skipped by the reasoning reader's veto v9" in why and "a terrace stands outside" in why
    assert b["agent_completion_skips"][0]["door"] == "d1"


def _anchor_v(levels, shift, verdict=VF.INFERRED):
    return {"kind": "question_answer", "verdict": verdict, "effect": {"op": "stacking_anchor", "levels": list(levels), "shift_m": list(shift)}}


def test_review_b2_the_pins_are_composed_along_the_chain_and_an_anchor_that_changes_nothing_is_in_it():
    """real19's numbers: L1 on L0 by (1.747, -2.198), L2 on L1 by (-0.749, 1.523) measured in the unpinned frames, L3 stacks on L1 already."""
    vs = [_anchor_v(("L1", "L2"), (-0.749, 1.523)), _anchor_v(("L0", "L1"), (1.747, -2.198)), _anchor_v(("L1", "L3"), (0.0, 0.0), VF.FROM_DOCUMENTS)]
    pins = VF.compose_pins(vs)
    assert pins["L1"] == pytest.approx((1.747, -2.198)) and pins["L2"] == pytest.approx((0.998, -0.675)) and pins["L3"] == pytest.approx((1.747, -2.198))
    cx = SimpleNamespace(pins=pins)
    # the relative shift the veto of an L1-L2 stair is measured with is the anchor's own, not the absolute one
    assert VF.pin_between(cx, "L2", "L1") == pytest.approx((-0.749, 1.523))
    assert VF.pin_between(cx, "L3", "L2") == pytest.approx((0.749, -1.523))
    assert VF.pin_between(cx, "L1", "L0") == pytest.approx((1.747, -2.198))


def test_review_b2_a_rejected_anchor_and_a_cycle_move_nothing():
    pins = VF.compose_pins([_anchor_v(("L0", "L1"), (1.0, 1.0), VF.REJECTED)])
    assert pins == {}
    cyc = VF.compose_pins([_anchor_v(("L1", "L2"), (1.0, 0.0)), _anchor_v(("L2", "L1"), (1.0, 0.0))])
    assert cyc == {}
    # the first anchor of a level places it (as the pipeline does)
    two = VF.compose_pins([_anchor_v(("L0", "L1"), (1.0, 0.0)), _anchor_v(("L0", "L1"), (5.0, 5.0))])
    assert two["L1"] == (1.0, 0.0)


def test_review_b5_a_stair_hall_is_found_by_the_vocabulary_not_by_a_word_of_one_language():
    assert VF.is_stair_room("stair", None) and VF.is_stair_room(None, "MERDİVEN") and VF.is_stair_room("other", "Stair hall")
    assert not VF.is_stair_room("hall", "ANTRE") and not VF.is_stair_room(None, None) and not VF.is_stair_room("bedroom", "ODA")
    import inspect

    src = inspect.getsource(VF.v_stair_veto)
    assert "merdiven" not in src.casefold()


# ---------------------------------------------------------------------------------------------------- review pass 2, B1: one rule for pin_registration and compose_pins
def _anchor_r(levels, shift, up=None, lo=None, measured=None):
    e = {"op": "stacking_anchor", "levels": list(levels), "shift_m": list(shift)}
    if measured is not None:
        e["measured"] = measured
    if up or lo:
        e["anchor_a"], e["anchor_b"] = {"region": lo}, {"region": up}
    return {"kind": "stacking_anchor", "verdict": VF.INFERRED, "effect": e}


def test_review_p2_b1_an_unmeasured_anchor_in_a_chain_moves_nothing_and_the_next_one_places_the_level():
    vs = [_anchor_v(("L0", "L1"), (3.0, 0.0)), _anchor_v(("L1", "L2"), (2.0, 0.0))]
    assert VF.compose_pins(vs)["L2"] == pytest.approx((5.0, 0.0))
    vs[0]["effect"]["measured"] = False                          # pin_registration records it ("not measured") and leaves L1 where it stands
    pins = VF.compose_pins(vs)
    assert "L1" not in pins and pins["L2"] == pytest.approx((2.0, 0.0))
    # a measured anchor of the same region after the unmeasured one is the first that counts
    vs.insert(1, _anchor_v(("L0", "L1"), (1.0, 0.0)))
    assert VF.compose_pins(vs)["L1"] == pytest.approx((1.0, 0.0))


def test_review_p2_b1_a_confirmed_anchor_moves_nothing_and_a_move_over_the_limit_is_refused_in_the_composed_frames():
    pins = VF.compose_pins([_anchor_v(("L0", "L1"), (0.02, 0.0)), _anchor_v(("L1", "L2"), (2.0, 0.0))])
    assert pins["L1"] == (0.0, 0.0) and pins["L2"] == pytest.approx((2.0, 0.0))          # within anchor_confirm_m: nothing moved, nothing carried on
    far = VF.compose_pins([_anchor_v(("L0", "L1"), (30.0, 0.0)), _anchor_v(("L1", "L2"), (2.0, 0.0))])
    assert far["L1"] == (0.0, 0.0) and far["L2"] == pytest.approx((2.0, 0.0))
    # 20 m is a registration error on its own, but L2's composed move 20 + 10 = 30 m is not
    chain = VF.compose_pins([_anchor_v(("L0", "L1"), (20.0, 0.0)), _anchor_v(("L1", "L2"), (10.0, 0.0))])
    assert chain["L1"] == pytest.approx((20.0, 0.0)) and chain["L2"] == (0.0, 0.0)
    # the same numbers through the pipeline: the same refusals (``register.anchor_state`` is the one rule)
    from wenart.reading_agent import params as RAP
    from wenart.sheets import register as RG

    q = RAP()
    assert RG.anchor_state((30.0, 0.0), True, False, q)[0] == "failed" and RG.anchor_state((0.02, 0.0), True, False, q)[0] == "confirmed"
    assert RG.anchor_state((1.0, 0.0), False, False, q)[0] == "recorded" and RG.anchor_state((1.0, 0.0), True, True, q)[0] == "failed"
    assert RG.anchor_state((1.0, 0.0), None, False, q)[0] == "applied"


def test_review_p2_b1_the_reference_plan_never_moves_the_first_anchor_is_of_a_region_and_a_follower_carries_the_pin():
    regions = {"r0": {"registration": {"method": "reference"}, "level": {"id": "L0"}},
               "r1": {"registration": {"method": "outline_icp"}, "level": {"id": "L1"}},
               "r1b": {"registration": {"method": "outline_icp"}, "level": {"id": "L1"}},
               "r2": {"registration": {"method": "stair_layer", "stair_layer": {"target": "r1"}}, "level": {"id": "L2"}}}
    src = SimpleNamespace(regions=regions, level_of_region=lambda rid: (regions.get(rid) or {}).get("level", {}).get("id"))
    # an anchor that would move the reference plan is refused
    assert all(v == (0.0, 0.0) for v in VF.compose_pins([_anchor_r(("L1", "L0"), (1.0, 0.0), up="r0", lo="r1")], src=src).values())
    # two regions of one level: each region's first anchor places that region; the level's pin is the first region's
    vs = [_anchor_r(("L0", "L1"), (1.0, 0.0), up="r1", lo="r0"), _anchor_r(("L0", "L1"), (4.0, 0.0), up="r1b", lo="r0"),
          _anchor_r(("L0", "L1"), (9.0, 0.0), up="r1", lo="r0")]
    assert VF.compose_pins(vs, src=src)["L1"] == (1.0, 0.0)
    # the plan laid on r1's stairs (r2) stands where r1 does
    pins = VF.compose_pins(vs[:1], src=src)
    assert pins["L1"] == (1.0, 0.0) and pins["L2"] == (1.0, 0.0)
