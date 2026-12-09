"""Round L2 (6 Dec 2026): the loop's own false classes (``wenart.reading_check.loop``, ``critic_checks``).

One cause: the loop reports faults the reading does not have. Measured on the 5 Dec answers (1428 findings): 58 of
real21's "no window" findings name bedrooms whose window opens onto a light well; 106 of the 131 ``balcony_no_door`` are
service balconies the reader keeps by rule R27, 7 have a door; 277 of 284 ``plan_not_read`` had a point on blank paper
(no drawn text of that name within 2.5 m, the text drawn inside a room the reading has). Each rule here is general and
code's: the model's answer is recorded, the code decides what it can check, nothing is dropped silently.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from shapely.geometry import MultiPoint

from wenart.audit import kinds as K
from wenart.ingest.generic.model import TextRun
from wenart.reading_check import critic as CR
from wenart.reading_check import critic_checks as CC
from wenart.reading_check import loop as LP
from wenart.reading_check import regress as RG

TF = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]
BOX = [0.0, 0.0, 20.0, 10.0]


def _sq(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


# ======================================================================================== a small building
def _building(well_subtype="light_well", well_label="Aydınlık", well_type="shaft", listed=False, balcony_depth=0.8):
    """Level L1 (3 m above the ground): bedroom r_bed (window onto the outside), kitchen r_kit (its only window onto the
    room r_well), r_dark (no window), r_well (``well_subtype``), and a balcony os1 of ``balcony_depth`` m on the bottom
    wall reached through the bedroom's window win1."""
    walls = [{"id": "w1", "level_id": "L1", "start": [0, 0], "end": [10, 0], "thickness": 0.2, "exterior": True},
             {"id": "w2", "level_id": "L1", "start": [5, 0], "end": [5, 6], "thickness": 0.1},
             {"id": "w3", "level_id": "L1", "start": [0, 6], "end": [10, 6], "thickness": 0.2, "exterior": True},
             {"id": "w4", "level_id": "L1", "start": [0, 0], "end": [0, 6], "thickness": 0.2, "exterior": True},
             {"id": "w5", "level_id": "L1", "start": [10, 0], "end": [10, 6], "thickness": 0.2, "exterior": True},
             {"id": "w6", "level_id": "L1", "start": [8.1, 0], "end": [8.1, 3], "thickness": 0.2},
             {"id": "w7", "level_id": "L1", "start": [8.1, 3], "end": [8.1, 6], "thickness": 0.2},
             {"id": "w8", "level_id": "L1", "start": [8.2, 3], "end": [10, 3], "thickness": 0.1}]
    openings = [{"id": "win1", "level_id": "L1", "wall_id": "w1", "type": "window", "center": [2, 0], "width": 1.2},
                {"id": "win_well", "level_id": "L1", "wall_id": "w6", "type": "window", "center": [8.1, 1.5], "width": 1.0},
                {"id": "d7", "level_id": "L1", "wall_id": "w7", "type": "door", "center": [8.1, 4.5], "width": 0.9},
                {"id": "d2", "level_id": "L1", "wall_id": "w3", "type": "door", "center": [3, 6], "width": 0.9}]
    rooms = [{"id": "r_bed", "level_id": "L1", "label": "Yatak Odası", "room_type": "bedroom", "polygon": _sq(0, 0, 5, 6)},
             {"id": "r_kit", "level_id": "L1", "label": "Mutfak", "room_type": "kitchen", "polygon": _sq(5.05, 0, 8.0, 6)},
             {"id": "r_dark", "level_id": "L1", "label": "Oda", "room_type": "bedroom", "polygon": _sq(8.2, 3.05, 10, 6)},
             {"id": "r_well", "level_id": "L1", "label": well_label, "room_type": well_type, "room_subtype": well_subtype,
              "polygon": _sq(8.2, 0, 10, 2.95)}]
    b = {"levels": [{"id": "L0", "label": "Zemin", "elevation": 0.0, "order": 0},
                    {"id": "L1", "label": "1. Kat", "elevation": 3.0}],
         "walls": walls, "openings": openings, "rooms": rooms, "furniture": [],
         "site": {"outdoor_spaces": [{"id": "os1", "level_id": "L1", "label": "Balkon", "kind": "balcony",
                                      "polygon": _sq(0, -balcony_depth - 0.1, 4, -0.1)}]}}
    if listed:
        b["level_inference"] = {"light_wells": {"rooms": {"L1": ["r_well"]}}}
    return b


def _facts(b=None):
    return CC.level_facts(b or _building(), "L1")


def _opening(facts, oid):
    return next(o for o in facts["openings"] if o["id"] == oid)


# ================================================================================== 1. the light well facts
def test_a_light_well_is_open_air_and_a_window_onto_it_is_an_outside_window():
    f = _facts()
    well = next(r for r in f["rooms"] if r["id"] == "r_well")
    assert well["open_air"] is True and well.get("void") is True and f["light_wells"] == ["r_well"]
    o = _opening(f, "win_well")
    assert o["exterior"] is True and set(o["sides"]) == {"r_kit", "r_well"}
    assert CC.room_light(f, "r_kit")["windows"] == ["win_well"]
    assert CC.room_light(f, "r_dark")["windows"] == []
    assert CC.room_light(f, "r_bed")["windows"] == ["win1"]
    # the kitchen is no longer a habitable room with no outside place for the compare check to ask about
    assert "r_kit" not in {p["room_id"] for p in f["window_places"]}


def test_the_reading_s_own_light_well_list_marks_a_room_too():
    b = _building(well_subtype=None, well_label="Oda 7", well_type="storage", listed=True)
    f = _facts(b)
    assert next(r for r in f["rooms"] if r["id"] == "r_well")["open_air"] is True and f["light_wells"] == ["r_well"]
    assert _opening(f, "win_well")["exterior"] is True
    # a room that is neither listed nor typed a light well is an inside room
    plain = _facts(_building(well_subtype=None, well_label="Oda 7", well_type="storage"))
    assert plain["light_wells"] == [] and _opening(plain, "win_well")["exterior"] is False


def test_a_lift_shaft_is_no_light_well():
    f = _facts(_building(well_subtype=None, well_label="ASANSÖR", well_type="shaft"))
    assert f["light_wells"] == []
    assert _opening(f, "win_well")["exterior"] is False
    assert CC.room_light(f, "r_kit")["windows"] == []


def test_the_floor_summary_counts_the_light_well_window_and_names_the_well():
    b = _building()
    s = CC.floor_summary(b, "L1", CC.building_facts(b))
    assert s["windows"]["r_kit"] == 1 and s["window_ids"]["r_kit"] == ["win_well"] and s["windows"]["r_dark"] == 0
    assert "light well, open to the sky" in s["text"] and "r_kit Mutfak (kitchen), 17.7 m2, 1 window(s)" in s["text"]
    assert "r_well" not in s["ids"]["outdoor"], "a light well is no balcony: P9 never asks about it"
    # the question texts say it too
    qs = {q[0]: q[3] for q in CC.PLAUSIBILITY_QUESTIONS}
    assert "light well" in qs["P1"] and "light well" in qs["P4"] and "counts as a window" in qs["P1"]


def test_a_door_onto_the_light_well_has_the_air_in_front():
    b = _building()
    b["openings"].append({"id": "d_well", "level_id": "L1", "wall_id": "w7", "type": "door", "center": [8.1, 5.2],
                          "width": 0.9})
    f = _facts(b)
    assert _opening(f, "d_well")["sides"] and "r_dark" in _opening(f, "d_well")["sides"]


# =================================================================================== 2. the code's verdicts
def _plaus(kind, eid, **kw):
    return dict({"kind": kind, "element_ids": [eid], "check": "plausibility", "call": "plausibility"}, **kw)


def test_no_window_findings_are_refuted_by_the_window_the_facts_hold():
    f = _facts()
    v = CC.verdict(_plaus("kitchen_no_window", "r_kit"), f)
    assert v["status"] == "refuted_by_code" and v["refuted_by"]["rule"] == "window_in_facts"
    assert v["refuted_by"]["window_ids"] == ["win_well"] and "light well" in v["status_reason"]
    v = CC.verdict(_plaus("habitable_no_window", "r_bed"), f)
    assert v["status"] == "refuted_by_code" and v["refuted_by"]["window_ids"] == ["win1"]
    # a room with really no window stays an open finding
    assert CC.verdict(_plaus("habitable_no_window", "r_dark"), f) is None
    # a lift shaft is not the light well: the kitchen's window then faces an inside room, the finding stands
    inside = _facts(_building(well_subtype=None, well_label="ASANSÖR"))
    assert CC.verdict(_plaus("kitchen_no_window", "r_kit"), inside) is None


def test_a_room_that_is_not_habitable_or_not_on_the_level_is_not_a_finding():
    f = _facts()
    hall = _facts(_building(well_type="hall", well_subtype=None, well_label="Hol"))
    v = CC.verdict(_plaus("habitable_no_window", "r_well"), hall)
    assert v["status"] == "refuted_by_code" and v["refuted_by"]["rule"] == "room_type"
    v = CC.verdict(_plaus("habitable_no_window", "r_nowhere"), f)
    assert v["status"] == "unverified" and "r_nowhere" in v["status_reason"]
    assert CC.verdict(_plaus("habitable_no_window", "r_dark"), {}) is None


def test_a_service_balcony_reached_through_its_window_is_by_design():
    f = _facts()                                                # os1 is 0.8 m deep; win1 opens onto it? (see below)
    # put the bedroom window onto the balcony: the balcony probe point lies in os1
    b = _building()
    b["openings"][0]["center"] = [2, 0]
    f = _facts(b)
    win = _opening(f, "win1")
    assert "os1" in win["sides"]
    v = CC.verdict(_plaus("balcony_no_door", "os1"), f)
    assert v["status"] == "by_design" and v["by_design"]["rule"] == "R27" and v["by_design"]["window_ids"] == ["win1"]
    assert v["by_design"]["depth_m"] <= 1.0
    # a deeper balcony reached through a window only is an open finding (a real "no door")
    deep = _facts(_building(balcony_depth=1.6))
    assert CC.verdict(_plaus("balcony_no_door", "os1"), deep) is None


def test_a_balcony_that_has_a_door_is_refuted():
    b = _building(balcony_depth=1.6)
    b["openings"].append({"id": "d_bal", "level_id": "L1", "wall_id": "w1", "type": "door", "center": [3.4, 0], "width": 0.9})
    f = _facts(b)
    v = CC.verdict(_plaus("balcony_no_door", "os1"), f)
    assert v["status"] == "refuted_by_code" and v["refuted_by"] == {"rule": "door_in_facts", "door_ids": ["d_bal"]}


def test_a_door_above_the_ground_with_a_balcony_in_front_is_refuted_and_one_with_nothing_stands():
    b = _building()
    f = _facts(b)
    d2 = _opening(f, "d2")
    assert d2["front"] == "nothing"
    assert CC.verdict(_plaus("door_into_air", "d2"), f) is None
    b["site"]["outdoor_spaces"].append({"id": "os2", "level_id": "L1", "label": "Balkon", "kind": "balcony",
                                        "polygon": _sq(1.5, 6.1, 4.5, 7.6)})
    v = CC.verdict(_plaus("door_into_air", "d2"), _facts(b))
    assert v["status"] == "refuted_by_code" and v["refuted_by"]["rule"] == "front_in_facts"
    # an interior door is no exterior door, a door on the ground nothing to step down from
    v = CC.verdict(_plaus("door_into_air", "d7"), _facts(b))
    assert v["refuted_by"]["rule"] == "not_exterior"
    ground = dict(_facts(b), above_ground=False)
    assert CC.verdict(_plaus("door_into_air", "d2"), ground)["refuted_by"]["rule"] == "on_ground"


def test_the_plausibility_findings_of_a_loop_ingest_carry_the_verdict():
    b = _building()
    entry = {"id": "loop/p/L1", "folder": "loop/p", "level": "L1", "set": "loop", "project": "p", "tag": "t",
             "box": BOX, "tf": TF, "facts": CC.level_facts(b, "L1")}
    item = CC.floor_summary(b, "L1", CC.building_facts(b))
    item.update(id="loop/p/L1#text", set="loop", project="p", folder="loop/p", level="L1", page_entry="loop/p/L1")
    index = {"entries": [entry], "texts": [item], "readings": {"loop/p": {"bfacts": CC.building_facts(b)}}}
    data = {"answers": [{"q": "P4", "ids": ["r_kit"], "note": ""}, {"q": "P1", "ids": ["r_dark"], "note": ""}]
            + [{"q": q, "ids": [], "note": ""} for q in ("P2", "P3", "P5", "P6", "P7", "P8", "P9")]}
    got = CR.answers_to_findings(index, {"model": "m", "answers": [{"id": item["id"], "which": "plausibility",
                                                                       "part": 0, "data": data}]})
    by = {f["kind"]: f for f in got}
    # the pod's text said 0 windows for the kitchen (its summary counted none): the facts of today say 1
    assert by["kitchen_no_window"]["status"] == "refuted_by_code"
    assert by["habitable_no_window"].get("status") in (None, "open")
    # the facts the loop rebuilt with the rules of this commit win over the ones the entry was prepared with
    stale_entry = dict(entry, facts=dict(entry["facts"], openings=[]))
    index2 = dict(index, entries=[stale_entry], _facts_now={"loop/p": {"L1": entry["facts"]}})
    got2 = CR.answers_to_findings(index2, {"model": "m", "answers": [{"id": item["id"], "which": "plausibility",
                                                                         "part": 0, "data": data}]})
    assert {f["kind"]: f.get("status") for f in got2}["kitchen_no_window"] == "refuted_by_code"


def test_a_stored_finding_that_the_code_refuted_is_info_in_the_reading_check(tmp_path):
    (tmp_path / "reading_check").mkdir()
    base = {"check": "RC15", "kind": "habitable_no_window", "call": "plausibility", "level_id": "L1", "at": [1.0, 1.0],
            "confidence": 0.9, "description": "d", "id": "a"}
    (tmp_path / "reading_check" / "critic.json").write_text(json.dumps({"findings": [
        dict(base, id="a", status="refuted_by_code", status_reason="room r has window w"),
        dict(base, id="b")]}), encoding="utf-8")
    got = {f["finding_id"]: f for f in CR.findings(tmp_path, {"threshold": 0.5, "checks": {"plausibility": {
        "habitable_no_window": {"precision": 1.0, "findings": 10}}}})}
    assert got["a"]["severity"] == "info" and "refuted by code" in got["a"]["message"]
    assert got["b"]["status"] == "open" and got["b"]["severity"] == "major"


# ================================================================================ 3. the model's point
def _lfacts(**kw):
    """Facts of a 20 x 10 m level with two rooms and drawn labels, as the inventory check reads them."""
    f = {"level": "L0", "axis_deg": 0.0, "above_ground": False, "extent": [0.0, 0.0, 20.0, 10.0],
         "rooms": [{"id": "r1", "label": "SALON", "type": "living", "at": [3.0, 5.0], "area": 30.0, "poly": _sq(0, 0, 6, 10)},
                   {"id": "r2", "label": "MUTFAK", "type": "kitchen", "at": [17.0, 5.0], "area": 30.0,
                    "poly": _sq(14, 0, 20, 10)}],
         "outdoor": [], "stairs": [], "lifts": [], "openings": [], "entrances": [], "angled_walls": [],
         "drawn_labels": [{"text": "SALON", "at": [3.0, 5.0], "exterior": False},
                          {"text": "MUTFAK", "at": [17.0, 5.0], "exterior": False},
                          {"text": "ODA", "at": [10.0, 8.0], "exterior": False},
                          {"text": "BALKON", "at": [21.0, 5.0], "exterior": True}],
         "drawn_tables": [], "other_regions": []}
    f.update(kw)
    return f


def _entry():
    return {"id": "s/p/L0", "level": "L0", "box": BOX, "tf": TF, "size": [1600, 800], "folder": "s/p", "set": "s",
            "project": "p"}


def _px(x, y):
    return int(round(x / 20.0 * 1000)), int(round((10.0 - y) / 10.0 * 1000))


def _rooms(*items):
    out = []
    for label, x, y in items:
        px, py = _px(x, y)
        out.append({"label": label, "x": px, "y": py})
    return {"rooms": out, "mirror": {"axis": "none", "position": 500}, "stairs": [], "lifts": [], "balconies": [],
            "entrance": {"shown": False, "street_side": "unknown", "x": 0, "y": 0}, "angled_walls": [],
            "storeys": {"names": [], "count": 0}}


def _one(data, facts):
    return CC.inventory_findings(data, _entry(), facts, None)


def test_a_point_on_blank_paper_whose_text_is_drawn_inside_a_read_room_is_refuted():
    # the model names SALON but puts the point at (10, 2): no 'SALON' within 2.5 m; the drawn SALON is inside room r1
    got = _one(_rooms(("SALON", 10.0, 2.0)), _lfacts())
    assert len(got) == 1 and got[0]["kind"] == "room_missing"
    assert got[0]["status"] == "refuted_by_code" and got[0]["refuted_by"]["rule"] == "label_in_room"
    assert got[0]["refuted_by"]["room_id"] == "r1" and got[0]["label_check"]["state"] == "elsewhere"
    assert "inside room r1" in got[0]["status_reason"]


def test_a_point_on_blank_paper_with_a_bare_label_elsewhere_stays_open_at_the_drawn_text():
    # reviewer fix: a second SALON is drawn in no room of the reading: a real unread room, wherever the model's point is.
    # The finding stays open, its place is the drawing's own text, the model's point is kept
    f = _lfacts()
    f["drawn_labels"].append({"text": "SALON", "at": [10.0, 9.0], "exterior": False})
    got = _one(_rooms(("SALON", 12.0, 2.0)), f)
    assert len(got) == 1 and got[0]["kind"] == "room_missing" and "status" not in got[0]
    assert got[0]["at"] == [10.0, 9.0] and got[0]["label_check"]["bare_labels"] == [[10.0, 9.0]]
    pfd = got[0]["point_from_drawing"]
    assert pfd["model_at"] == [12.0, 2.0] and pfd["label_at"] == [10.0, 9.0] and pfd["moved_m"] > 7
    assert abs(got[0]["point"][0] - 0.5) < 0.01 and abs(got[0]["point"][1] - 0.1) < 0.01      # the drawing's text, on the image
    assert pfd["model_point"] == [0.6, 0.8]
    assert "no such text" in got[0]["description"] or "on no such text" in got[0]["description"]


def test_a_bare_label_outside_the_walls_is_rekinded_by_the_outline_rule_and_a_duplicate_is_recorded():
    f = _lfacts()
    f["drawn_labels"].append({"text": "SALON", "at": [30.0, 5.0], "exterior": False})
    got = _one(_rooms(("SALON", 12.0, 2.0), ("SALON", 13.0, 3.0)), f)
    assert got[0]["kind"] == "plan_not_read" and got[0]["at"] == [30.0, 5.0] and "status" not in got[0]
    assert got[1]["status"] == "unverified" and "already reported" in got[1]["status_reason"]
    assert got[1]["point_from_drawing"]["model_at"] == [13.0, 3.0]


def test_a_bare_text_that_is_a_table_row_is_no_drawn_room_label():
    f = _lfacts(drawn_tables=[{"axis": "column", "words": ["SALON"], "header": "MAHAL", "why": "", "box": [9.0, 8.5, 11.0, 9.5]}])
    f["drawn_labels"].append({"text": "SALON", "at": [10.0, 9.0], "exterior": False})
    got = _one(_rooms(("SALON", 12.0, 2.0)), f)
    assert got[0]["label_check"].get("bare_labels") == [] or "bare_labels" not in got[0]["label_check"]
    assert got[0]["status"] == "refuted_by_code" and got[0]["refuted_by"]["rule"] == "label_in_room"


def test_a_text_the_page_does_not_write_is_unverified_and_a_point_on_a_bare_label_stands():
    got = _one(_rooms(("HAMAM", 10.0, 2.0)), _lfacts())
    assert got[0]["status"] == "unverified" and got[0]["label_check"]["state"] == "not_drawn"
    got = _one(_rooms(("ODA", 10.3, 8.2)), _lfacts())
    assert got[0]["kind"] == "room_missing" and "status" not in got[0] and got[0]["label_check"]["state"] == "on_label"


def test_a_label_with_an_area_text_is_the_label():
    f = _lfacts()
    f["drawn_labels"].append({"text": "BALKON", "at": [10.0, 9.5], "exterior": True})
    got = _one(_rooms(("BALKON 7,42m2", 10.2, 9.4)), f)
    assert got[0]["label_check"]["state"] == "on_label" and "status" not in got[0]


def test_facts_without_drawn_labels_leave_the_finding_as_it_was():
    got = _one(_rooms(("SALON", 10.0, 2.0)), _lfacts(drawn_labels=[]))
    assert got[0]["kind"] == "room_missing" and "status" not in got[0]


def test_a_listed_room_in_a_table_is_refuted():
    f = _lfacts(drawn_tables=[{"axis": "column", "words": ["ODA", "SALON"], "header": "MAHAL", "why": "header 'MAHAL'",
                               "box": [9.0, 7.0, 11.0, 9.0]}])
    got = _one(_rooms(("ODA", 10.0, 8.0)), f)
    assert got[0]["status"] == "refuted_by_code" and got[0]["refuted_by"]["rule"] == "drawn_table"
    assert got[0]["refuted_by"]["header"] == "MAHAL"


def test_outdoor_labels_outside_the_walls_are_a_balcony_not_built_or_a_plan():
    f = _lfacts()
    near = _one(_rooms(("BALKON", 21.1, 5.0)), f)
    assert near[0]["kind"] == "balcony_missing" and "no outdoor space" in near[0]["description"] and "status" not in near[0]
    # the same kind of label 10 m outside the walls: another plan the reading did not read, as before
    f2 = _lfacts(drawn_labels=f["drawn_labels"] + [{"text": "TERAS", "at": [30.0, 8.0], "exterior": True}])
    got = _one(_rooms(("TERAS", 30.0, 8.0)), f2)
    assert got[0]["kind"] == "plan_not_read" and "status" not in got[0] and "outside the level's walls" in got[0]["description"]


def test_a_label_inside_another_regions_box_is_a_region_overlap():
    f = _lfacts(other_regions=[{"id": "r9", "class": "detail", "level": None, "box": [20.5, 4.0, 25.0, 6.0]}])
    f["drawn_labels"].append({"text": "WC", "at": [21.5, 5.0], "exterior": False})
    got = _one(_rooms(("WC", 21.6, 5.0)), f)
    assert got[0]["kind"] == "region_overlap" and "r9" in got[0]["description"] and "status" not in got[0]
    assert LP.cause_of({"call": "inventory", "kind": "region_overlap"}) == ("region_overlap", LP.cause_of(
        {"call": "inventory", "kind": "region_overlap"})[1])
    assert K.cause_info("region_overlap")["audit_kind"] == "misread" and "region_overlap" in K.STRUCTURE_CAUSES
    assert "region_overlap" in CC.INVENTORY_KINDS and "region_overlap" in CC.KIND_TEXT


def test_other_regions_are_the_sheet_s_boxes_that_overlap_the_page():
    sheets = {"regions": [{"id": "r1", "file": "f.dwg", "box": [0, 0, 100, 100], "metres_per_unit": 0.1, "class": "floor_plan"},
                          {"id": "r2", "file": "f.dwg", "box": [90, 10, 150, 60], "metres_per_unit": 0.1, "class": "detail"},
                          {"id": "r3", "file": "f.dwg", "box": [200, 0, 300, 100], "metres_per_unit": 0.1, "class": "section"},
                          {"id": "r4", "file": "g.dwg", "box": [0, 0, 100, 100], "metres_per_unit": 0.1, "class": "detail"}]}
    got = CC.other_regions_of(sheets, {"region": "r1", "tf": [0.1, 0, 0, 0, 0.1, 0]})
    assert [r["id"] for r in got] == ["r2"] and got[0]["box"] == [9.0, 1.0, 15.0, 6.0]


# ============================================================================================== 4. tables
def _run(i, text, x, y, h=0.2):
    return TextRun(id=f"t{i}", text=text, box=(x, y - h / 2, x + 0.12 * len(text), y + h / 2), height=h)


def test_a_room_schedule_beside_the_plan_is_a_table_not_a_set_of_labels():
    words = ["SALON", "MUTFAK", "YATAK ODASI", "BANYO", "ANTRE"]
    runs = [_run(0, "MAHAL", 15.0, 5.5)] + [_run(i + 1, w, 15.0, 5.0 - 0.5 * i) for i, w in enumerate(words)]
    runs += [_run(20, "SALON", 3.0, 3.0), _run(21, "MUTFAK", 7.0, 3.0)]
    page = NS(texts=runs, strokes=[], circles=[], arcs=[], inserts=[], hatches=[])
    hull = MultiPoint([(0, 0), (10, 0), (10, 6), (0, 6)]).convex_hull
    tables = CC.drawn_tables(page, TF, hull)
    assert len(tables) == 1 and tables[0]["header"] == "MAHAL" and tables[0]["box"][0] == 15.0
    assert "SALON" in tables[0]["words"]
    # only the two labels on the plan are labels
    assert sorted(x["text"] for x in CC.drawn_labels(page, TF, hull)) == ["MUTFAK", "SALON"]
    f = CC.level_facts(_building(), "L1", page=page, tf=TF)
    assert f["drawn_tables"] and f["drawn_tables"][0]["header"] == "MAHAL"


def test_the_inventory_prompt_says_which_texts_are_a_table():
    e = dict(_entry(), facts={"drawn_labels": [], "drawn_tables": [{"axis": "column", "words": ["SALON", "ODA"],
                                                                      "header": "MAHAL", "why": "", "box": [15.0, 3.0, 16.0, 5.0]}]},
             drawn_tables=None)
    note = CC.tables_note(e)
    assert "1 table(s)" in note and "not rooms" in note and "x 750-80" in note
    assert "not rooms" in CC.inventory_prompt(e)
    assert CC.tables_note(dict(_entry(), facts={"drawn_tables": []})) == ""


# ================================================================================================ 5. the loop
def test_an_id_the_answer_never_names_is_unverified_and_a_copy_is_checked_by_its_source():
    answers = {"answers": [{"id": "loop/p/L1#text", "which": "plausibility", "data": {"answers": [
        {"q": "P8", "ids": ["o_L1_005"], "note": "also d_L1_009 looks bad"}, {"q": "P1", "ids": [], "note": ""}]}}]}
    found = [{"call": "plausibility", "entry": "loop/p/L1#text", "key": "P8:o_L1_005", "kind": "door_into_air"},
             {"call": "plausibility", "entry": "loop/p/L1#text", "key": "P8:o_L1_005@L2", "kind": "door_into_air",
              "element_ids": ["o_L2_005"]},
             {"call": "plausibility", "entry": "loop/p/L1#text", "key": "P8:d_L1_009", "kind": "door_into_air"},
             {"call": "plausibility", "entry": "loop/p/L1#text", "key": "P8:d_L1_777", "kind": "door_into_air"},
             {"call": "compare", "entry": "x", "key": "q1", "kind": "door_into_air"}]
    assert LP.check_named(found, answers) == 1
    assert found[3]["status"] == "unverified" and "d_L1_777" in found[3]["status_reason"]
    assert all("status" not in f for f in found[:3] + found[4:])


def _rec(i, project, cause_kind, status="open", severity="minor", **kw):
    check, kind = cause_kind
    return dict({"id": f"f{i}", "project": project, "level": "L0", "place": [float(i), 0.0], "check": check, "kind": kind,
                 "severity": severity, "trust": {}, "decision": None, "status": status, "description": "d"}, **kw)


def test_the_queue_counts_open_findings_and_lists_the_other_statuses_beside_them(tmp_path):
    recs = [_rec(1, "a", ("plausibility", "habitable_no_window")),
            _rec(2, "a", ("plausibility", "habitable_no_window"), "refuted_by_code", "info"),
            _rec(3, "b", ("plausibility", "habitable_no_window"), "refuted_by_code", "info"),
            _rec(4, "b", ("plausibility", "habitable_no_window"), "stale", "info"),
            _rec(5, "a", ("plausibility", "balcony_no_door"), "by_design", "info"),
            _rec(6, "a", ("plausibility", "balcony_no_door"), "by_design", "info"),
            _rec(7, "b", ("inventory", "plan_not_read"), "unverified", "info"),
            _rec(8, "b", ("inventory", "plan_not_read"), "refuted_by_code", "info"),
            _rec(9, "b", ("inventory", "room_missing"))]
    p = tmp_path / "findings.json"
    p.write_text(json.dumps({"findings": recs}), encoding="utf-8")
    q = LP.build_queue(p)
    by = {c["cause"]: c for c in q["causes"]}
    assert q["by_status"] == {"open": 2, "by_design": 2, "refuted_by_code": 3, "refuted_by_agent": 0, "unverified": 1, "stale": 1}
    assert by["opening_missing"]["count"] == 4 and by["opening_missing"]["open"] == 1
    assert by["opening_missing"]["by_status"] == {"open": 1, "by_design": 0, "refuted_by_code": 2, "refuted_by_agent": 0, "unverified": 0, "stale": 1}
    assert by["slab"]["open"] == 0 and by["slab"]["by_status"]["by_design"] == 2 and by["slab"]["trusted"] == 0
    assert by["level_missing"]["open"] == 0 and by["room_missing"]["open"] == 1
    # the biggest open cause leads, whatever its total
    assert [c["cause"] for c in q["causes"]][0] in ("opening_missing", "room_missing")
    assert q["stale"][0]["id"] == "f4"
    md = LP.queue_md(q)
    assert "| cause | open | by design | refuted | unverified | stale | all |" in md and "By status: open 2" in md
    assert "open" in LP.queue_table(q)


def test_the_diff_between_two_iterations_follows_the_open_findings(tmp_path):
    a = [_rec(1, "a", ("plausibility", "habitable_no_window")), _rec(2, "a", ("plausibility", "habitable_no_window"))]
    b = [_rec(1, "a", ("plausibility", "habitable_no_window")),
         _rec(2, "a", ("plausibility", "habitable_no_window"), "refuted_by_code", "info")]
    (tmp_path / "before.json").write_text(json.dumps({"findings": a}), encoding="utf-8")
    (tmp_path / "after.json").write_text(json.dumps({"findings": b}), encoding="utf-8")
    q = LP.build_queue(tmp_path / "after.json", tmp_path / "before.json")
    assert q["previous"]["gone"] == 1 and q["previous"]["still"] == 1 and q["previous"]["new"] == 0


def test_stale_check_needs_a_code_check_against_the_current_facts():
    f = _facts()
    rec = {"check": "plausibility", "kind": "kitchen_no_window", "element_ids": ["r_kit"], "place": [6.0, 3.0]}
    assert "win_well" in LP.stale_check(rec, f)
    assert LP.stale_check(dict(rec, element_ids=["r_dark"], kind="habitable_no_window"), f) is None
    # an id the current reading lacks says nothing (unverified is not a refutation)
    assert LP.stale_check(dict(rec, element_ids=["r_gone"]), f) is None
    room = {"check": "inventory", "kind": "room_missing", "place": [2.0, 3.0]}
    assert "r_bed" in LP.stale_check(room, f)
    assert LP.stale_check(dict(room, place=[30.0, 30.0]), f) is None
    assert LP.stale_check(room, {}) is None


def test_a_finding_of_an_older_reading_is_stale_only_when_the_current_reading_refutes_it(tmp_path, monkeypatch):
    cur = tmp_path / "cur"
    (cur / "p").mkdir(parents=True)
    (cur / "p" / "building.json").write_text(json.dumps({"levels": [{"id": "L1"}]}), encoding="utf-8")
    (cur / "p" / "sheets.json").write_text(json.dumps({"code_commit": "newnewnew"}), encoding="utf-8")
    monkeypatch.setattr(CC, "facts_for_levels", lambda *a, **k: ({"L1": _facts()}, {}))
    recs = [dict(_rec(1, "p", ("plausibility", "kitchen_no_window")), level="L1", element_ids=["r_kit"],
                 reading_commit="oldoldold"),
            dict(_rec(2, "p", ("plausibility", "kitchen_no_window")), level="L1", element_ids=["r_kit"],
                 reading_commit="newnewnew"),                     # the same commit: never stale
            dict(_rec(3, "p", ("plausibility", "habitable_no_window")), level="L1", element_ids=["r_dark"],
                 reading_commit="oldoldold"),                     # still true now
            dict(_rec(4, "p", ("plausibility", "kitchen_no_window"), "refuted_by_code"), level="L1",
                 element_ids=["r_kit"], reading_commit="oldoldold")]
    n = LP.mark_stale(recs, cur, log=lambda *_: None)
    assert n == 1 and [r["status"] for r in recs] == ["stale", "open", "open", "refuted_by_code"]
    assert "oldoldold -> newnewnew" in recs[0]["status_reason"] and recs[0]["severity"] == "info"


def test_the_prompt_and_the_causes_name_the_new_classes():
    assert LP.cause_of({"call": "inventory", "kind": "plan_not_read"})[0] == "level_missing"
    assert set(LP.STATUSES) == {"open", "by_design", "refuted_by_code", "refuted_by_agent", "unverified", "stale"}
    assert K.cause_info("region_overlap")["what"]


# =================================================================================== 6. the whole ingest
PROJECT = "synthetic-06"


@pytest.fixture(scope="module")
def ingested(tmp_path_factory):
    work = tmp_path_factory.mktemp("l2_work")
    RG.read_project(PROJECT, work)
    inputs = tmp_path_factory.mktemp("l2_inputs")
    LP.prepare(work, [PROJECT], inputs, log=lambda *_: None)
    index = json.loads((inputs / "index.json").read_text(encoding="utf-8"))
    e = next(x for x in index["entries"] if x.get("set") == LP.SET and not x.get("judge_only"))
    facts = e["facts"]
    lab = facts["drawn_labels"][0]
    nx, ny = CR.metres_to_norm(lab["at"][0] + 40.0, lab["at"][1] + 40.0, e["box"], e["tf"])   # blank paper
    kitchen = next(r for r in facts["rooms"] if r["type"] == "kitchen")
    t = next(x for x in index["texts"] if x.get("set") == LP.SET and x["level"] == e["level"])
    answers = [{"id": e["id"], "which": "inventory", "part": 0, "data": {
        "rooms": [{"label": lab["text"], "x": int(max(0, min(1000, nx * 1000))), "y": int(max(0, min(1000, ny * 1000)))}],
        "mirror": {"axis": "none", "position": 0}, "stairs": [], "lifts": [], "balconies": [],
        "entrance": {"shown": False, "street_side": "unknown", "x": 0, "y": 0}, "angled_walls": [],
        "storeys": {"names": [], "count": 0}}},
        {"id": t["id"], "which": "plausibility", "part": 0, "data": {"answers": [
            {"q": q[0], "ids": [kitchen["id"]] if q[0] == "P4" else (["r_not_there"] if q[0] == "P1" else []), "note": ""}
            for q in CC.PLAUSIBILITY_QUESTIONS]}}]
    ans = tmp_path_factory.mktemp("l2_ans") / "answers.json"
    ans.write_text(json.dumps({"model": "fake", "answers": answers}), encoding="utf-8")
    idx = tmp_path_factory.mktemp("l2_idx") / "index.json"
    idx.write_text(json.dumps(index), encoding="utf-8")
    out = tmp_path_factory.mktemp("l2_out")
    res = LP.ingest(ans, work, out, inputs=inputs, index_path=idx, crops=False, log=lambda *_: None)
    return {"res": res, "label": lab, "kitchen": kitchen, "work": work, "out": out}


def test_ingest_records_the_status_the_commit_and_the_counts(ingested):
    res = ingested["res"]
    by = {(f["check"], f["kind"]): f for f in res["findings"]}
    inv = next(f for f in res["findings"] if f["check"] == "inventory")
    assert inv["status"] == "refuted_by_code" and inv["refuted_by"]["rule"] == "label_in_room"
    assert inv["severity"] == "info" and "refuted_by_code" in inv["trust"]["note"] and inv["label_check"]["state"] == "elsewhere"
    p1 = by.get(("plausibility", "habitable_no_window"))
    assert p1 is None, "an id that is not on the level is no finding at all (the check keeps only existing ids)"
    p4 = by[("plausibility", "kitchen_no_window")]
    # the kitchen of the synthetic plan has a window: the model's "no window" is refuted by the facts
    assert p4["status"] == "refuted_by_code" and p4["refuted_by"]["window_ids"] and p4["severity"] == "info"
    assert inv["reading_commit"] and p4["reading_commit"] == inv["reading_commit"]
    c = res["counts"]
    assert c["by_status"].get("refuted_by_code", 0) >= 2 and "id_not_named" in c and c["point_from_drawing"] == 0


def test_the_ingested_findings_make_a_queue_with_no_open_cause_for_them(ingested, tmp_path):
    q = LP.build_queue(ingested["out"] / "findings.json")
    assert q["by_status"]["refuted_by_code"] >= 2
    refuted = {c["cause"] for c in q["causes"] if c["by_status"]["refuted_by_code"]}
    assert {"opening_missing", "room_missing"} & refuted
    assert all(c["open"] + sum(c["by_status"][k] for k in LP.STATUSES if k != "open") == c["count"] for c in q["causes"])


# ====================================================================================== 7. reviewer fixes
def test_the_window_reason_names_an_air_shaft_an_air_shaft_and_a_light_well_a_light_well():
    shaft = _facts(_building(well_subtype="air_shaft", well_label="H.B 50/50"))
    well = next(r for r in shaft["rooms"] if r["id"] == "r_well")
    assert well["void"] is True and well["void_kind"] == "air_shaft"
    v = CC.verdict(_plaus("kitchen_no_window", "r_kit"), shaft)
    assert v["status"] == "refuted_by_code" and "an air shaft" in v["status_reason"] and "light well" not in v["status_reason"]
    s = CC.floor_summary(_building(well_subtype="air_shaft", well_label="H.B 50/50"), "L1",
                         CC.building_facts(_building()))
    assert "air shaft, open to the sky" in s["text"]
    v = CC.verdict(_plaus("kitchen_no_window", "r_kit"), _facts())
    assert "a light well" in v["status_reason"] and "air shaft" not in v["status_reason"]
    assert next(r for r in _facts()["rooms"] if r["id"] == "r_well")["void_kind"] == "light_well"
    assert CC.void_kind({"room_type": "shaft", "label": "Hava Bacası"}) == "air_shaft"
    assert CC.void_kind({"room_type": "shaft", "label": "Aydınlık / Hava Bacası"}) == "light_well"
    assert CC.void_kind({"room_type": "courtyard"}) == "courtyard"


def test_the_p1_hint_about_the_list_entry_is_not_in_the_compare_check():
    hint = "list entry says 1 or more windows"
    assert hint in CC.PLAUSIBILITY_QUESTIONS[0][3] and sum(hint in q[3] for q in CC.PLAUSIBILITY_QUESTIONS) == 1
    entry = dict(_entry(), title="L1", facts=_facts())
    qs = CC.compare_questions(entry, _facts())
    assert qs and not any(hint in q["ask"] or "list entry" in q["ask"] for q in qs)
    assert "list entry" not in CC.compare_prompt(entry, qs[:5]) and "window(s)" not in CC.compare_prompt(entry, qs[:5])
    assert "window_missing" in CC.COMPARE_KINDS and "window_missing" not in CC.PLAUSIBILITY_KINDS


def _index_with(entry_commit, now_commit, facts_then, facts_now):
    b = _building()
    entry = {"id": "loop/p/L1", "folder": "loop/p", "level": "L1", "set": "loop", "project": "p", "tag": "t", "box": BOX,
             "tf": TF, "facts": facts_then, "reading_commit": entry_commit}
    item = CC.floor_summary(b, "L1", CC.building_facts(b))
    item.update(id="loop/p/L1#text", set="loop", project="p", folder="loop/p", level="L1", page_entry="loop/p/L1")
    index = {"entries": [entry], "texts": [item], "readings": {"loop/p": {"bfacts": CC.building_facts(b)}},
             "_facts_now": {"loop/p": {"L1": facts_now}}, "_commit_now": {"loop/p": now_commit}}
    data = {"answers": [{"q": "P4", "ids": ["r_kit"], "note": ""}] + [{"q": q, "ids": [], "note": ""}
                                                                      for q in ("P1", "P2", "P3", "P5", "P6", "P7", "P8", "P9")]}
    ans = {"model": "m", "answers": [{"id": item["id"], "which": "plausibility", "part": 0, "data": data}]}
    return index, ans


def _p4(index, ans):
    return next(f for f in CR.answers_to_findings(index, ans) if f["kind"] == "kitchen_no_window")


def test_a_fault_only_the_newer_reading_refutes_is_stale_not_refuted():
    now = _facts()
    then = dict(now, openings=[dict(o, sides=[], exterior=False) for o in now["openings"]])       # the older reading had no such window
    index, ans = _index_with("aaaaaaaaaaaa", "bbbbbbbb", then, now)
    f = _p4(index, ans)
    assert f["status"] == "stale" and "only the facts of the newer reading" in f["status_reason"]
    assert f["refuted_by"]["rule"] == "window_in_facts"
    # the same commit (12 and 8 characters of the same hash): refuted by code, as before
    index, ans = _index_with("bbbbbbbbbbbb", "bbbbbbbb", then, now)
    assert _p4(index, ans)["status"] == "refuted_by_code"
    # an unknown commit counts as unchanged
    index, ans = _index_with(None, "bbbbbbbb", then, now)
    assert _p4(index, ans)["status"] == "refuted_by_code"
    # the older reading's own facts already refute it: the model was wrong then too
    index, ans = _index_with("aaaaaaaaaaaa", "bbbbbbbb", now, now)
    assert _p4(index, ans)["status"] == "refuted_by_code"
    assert CR.reading_changed(index, {"folder": "loop/p", "reading_commit": "aaaaaaaa"}) is True


def test_calibrate_counts_open_findings_and_checks_the_verdicts_against_the_truth():
    entries = {"s/p/L0": {"id": "s/p/L0", "set": "a", "folder": "s/p", "project": "p"}}
    dis = {"s/p": {"L0": [{"class": "rooms", "side": "truth_only", "id": "r9", "label": "X", "at": [5.0, 5.0],
                            "box": [4.0, 4.0, 6.0, 6.0]}]}}
    mk = lambda status, at: {"entry": "s/p/L0", "level_id": "L0", "kind": "room_missing", "at": at, "status": status,  # noqa: E731
                             "project": "p"}
    got = CR.verdicts_against_truth([mk("refuted_by_code", [30.0, 30.0]), mk("by_design", [30.0, 30.0]), mk("open", [5.0, 5.0]),
                                     mk("unverified", [5.0, 5.0])], entries, dis)
    assert got["checked"] == 2 and got["right_by_truth"] == 0 and got["rows"] == []
    bad = CR.verdicts_against_truth([mk("refuted_by_code", [5.0, 5.0])], entries, dis)
    assert bad["checked"] == 1 and bad["right_by_truth"] == 1 and bad["rows"][0]["status"] == "refuted_by_code"
    lines = CR.trust_summary({"kinds": {}, "verdict_check": got, "open_findings": 7})
    assert "must be 0" in lines and "open findings 7" in lines
