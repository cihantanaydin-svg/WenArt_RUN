"""Round R2 (9 Dec 2026), items 2, 3 and 4: what the reasoning reader says about stairs acts on the reading.

Item 2: the riser check of ``stair_route`` reads the drawn treads (winders included). Item 3: a stair that is the top flight of a lower
stair (``"to": "none"`` and ``"top_of"``). Item 4: the vetoes of the stair completions are applied. The producers are
``wenart.reading_agent.verify`` and ``apply``; the consumer is ``wenart.ingest.agent_reading`` (the ingest's end) and the build's
completions. No pod, no model, no network.
"""
from __future__ import annotations

import pytest

from wenart.ingest import agent_reading as AGR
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
