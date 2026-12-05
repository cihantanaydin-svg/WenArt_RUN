"""Round L2 (5 Dec 2026): the loop's false findings on variant levels and on balconies the reading decided.

Measured on the first loop iteration (1690 findings): 237 of the 390 ``room_missing`` lay inside a room of the very
level they were found on, all on levels whose id ends in a letter (real14's L0b ... L7d: a variant of a base level with
its own region). The inputs gave those levels' entries no facts (``{}``), because the facts were built for the base
storeys only, so every room the model listed there was "missing". And 50 more were drawn 'BALKON' labels the reading
had recorded as site areas (no outdoor space built): balconies, not rooms.
The tests use small synthetic buildings (a base level and a variant level with rooms at the same coordinates), no
project's reading and no pod answers.
"""
from __future__ import annotations

import json
from pathlib import Path

from wenart.reading_check import critic as CR
from wenart.reading_check import critic_checks as CC
from wenart.reading_check import loop as LP

BOX = [0.0, 0.0, 20.0, 10.0]
TF = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]


def _sq(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _px(x, y):
    """Metres -> the 0-1000 point the model answers (frame BOX, origin top left)."""
    return int(round(x / 20.0 * 1000)), int(round((10.0 - y) / 10.0 * 1000))


def _building(with_site: bool = False) -> dict:
    """A base level L0 and its variant L0b (+0.50 m) with the same rooms at the same coordinates."""
    b = {"levels": [{"id": "L0", "label": "Ground", "elevation": 0.0, "order": 0, "variant": "base"},
                    {"id": "L0b", "label": "Ground +0.50", "elevation": 0.5, "variant": "+0.50",
                     "variant_group": "vg_L0", "base_level_id": "L0", "region_id": "r20"}],
         "walls": [], "openings": [], "furniture": [], "site": {"areas": [], "outdoor_spaces": []},
         "rooms": [{"id": f"r_{lid}_{k}", "level_id": lid, "label": lab, "label_raw": lab, "room_type": "living",
                    "polygon": poly, "area_computed": 30.0}
                   for lid in ("L0", "L0b")
                   for k, (lab, poly) in enumerate((("Oturma.od.", _sq(0, 0, 8, 10)), ("Mutfak", _sq(10, 0, 18, 10))))]}
    if with_site:
        for lid in ("L0", "L0b"):
            b["site"]["areas"].append({"id": f"sa_{lid}_balkon", "level_id": lid, "label": "BALKON", "label_raw": "BALKON",
                                       "polygon": None, "anchor": [9.0, 12.0], "kind": "balcony",
                                       "note": "open balcony outside the outer walls (no walls drawn around it)",
                                       "space": {"built": False, "reason": f"its level {lid} is no base level"}
                                       if lid == "L0b" else {"built": True, "id": "os_L0_balkon"}})
    return b


def _entry(level: str, facts: dict) -> dict:
    return {"id": f"loop/p/{level}", "level": level, "box": BOX, "tf": TF, "size": [1600, 800], "folder": "loop/p",
            "set": "loop", "project": "p", "tag": "current", "copies": [], "facts": facts, "compare": []}


def _listed(label: str, x: float, y: float) -> dict:
    px, py = _px(x, y)
    return {"rooms": [{"label": label, "x": px, "y": py}], "mirror": {"axis": "none", "position": 500},
            "stairs": [], "lifts": [], "balconies": [], "entrance": {"shown": False},
            "angled_walls": [], "storeys": {"names": [], "count": 0}}


# ========================================================================================== the facts of a variant
def test_a_variant_level_with_a_page_gets_its_own_facts(tmp_path):
    b = _building()
    facts, _pages = CC.facts_for_levels(tmp_path, b, {}, {"L0", "L0b"})
    assert set(facts) == {"L0", "L0b"}
    assert facts["L0b"]["level"] == "L0b" and len(facts["L0b"]["rooms"]) == 2
    assert {r["id"] for r in facts["L0b"]["rooms"]} == {"r_L0b_0", "r_L0b_1"}      # its rooms, not the base level's


def test_the_base_level_facts_are_what_level_facts_gives_and_a_variant_without_a_page_gets_none(tmp_path):
    b = _building()
    facts, _pages = CC.facts_for_levels(tmp_path, b, {}, {"L0"})
    assert set(facts) == {"L0"}
    assert facts["L0"] == CC.level_facts(b, "L0")


def test_a_room_listed_inside_a_room_of_the_variant_level_is_no_missing_room(tmp_path):
    b = _building()
    data = _listed("OTURMA.OD.", 4.0, 5.0)
    # before: the variant's entry had no facts, every listed room was missing (the first loop iteration)
    old = CC.inventory_findings(data, _entry("L0b", {}), {}, None)
    assert [f["kind"] for f in old] and all(f["kind"] in ("room_missing", "plan_not_read") for f in old)
    facts, _pages = CC.facts_for_levels(tmp_path, b, {}, {"L0", "L0b"})
    assert CC.inventory_findings(data, _entry("L0b", facts["L0b"]), facts["L0b"], None) == []
    # a place in no room of the variant is still a missing room: the check is not blinded
    far = CC.inventory_findings(_listed("DEPO", 9.0, 5.0), _entry("L0b", facts["L0b"]), facts["L0b"], None)
    assert [f["kind"] for f in far] == ["room_missing"] and far[0]["label"] == "DEPO"


def test_the_variant_levels_rooms_are_not_the_base_levels(tmp_path):
    b = _building()
    b["rooms"] += [{"id": f"r_{lid}_wc", "level_id": lid, "label": "Wc", "label_raw": "Wc", "room_type": "wc",
                    "polygon": _sq(18, 0, 20, 10), "area_computed": 20.0} for lid in ("L0", "L0b")]
    b["rooms"] = [r for r in b["rooms"] if not (r["level_id"] == "L0b" and r["label"] == "Mutfak")]
    facts, _pages = CC.facts_for_levels(tmp_path, b, {}, {"L0", "L0b"})
    miss = CC.inventory_findings(_listed("MUTFAK", 14.0, 5.0), _entry("L0b", facts["L0b"]), facts["L0b"], None)
    assert [f["kind"] for f in miss] == ["room_missing"]                            # the base level has it, the variant not
    assert CC.inventory_findings(_listed("MUTFAK", 14.0, 5.0), _entry("L0", facts["L0"]), facts["L0"], None) == []


def test_the_building_facts_and_the_floor_texts_stay_on_the_base_storeys():
    assert [lv["id"] for lv in CC.building_facts(_building())["levels"]] == ["L0"]


# ============================================================================== the ingest of inputs made before
def _work(tmp_path: Path, building: dict) -> Path:
    w = tmp_path / "work"
    (w / "p").mkdir(parents=True)
    (w / "p" / "building.json").write_text(json.dumps(building), encoding="utf-8")
    return w


def test_refresh_fills_the_entries_that_have_no_facts_and_leaves_the_others(tmp_path):
    w = _work(tmp_path, _building())
    kept = {"level": "L0", "rooms": [], "marker": 1}
    index = {"entries": [_entry("L0", kept), _entry("L0b", {}), dict(_entry("L0b", {}), id="x", judge_only=True)]}
    done = LP.refresh_facts(index, w, log=lambda *_: None)
    assert done == [{"project": "p", "level": "L0b"}]
    by = {e["id"]: e for e in index["entries"]}
    assert by["loop/p/L0"]["facts"] == kept                                        # facts that exist are never touched
    assert len(by["loop/p/L0b"]["facts"]["rooms"]) == 2
    assert by["x"]["facts"] == {}                                                  # a judge-only entry has no facts
    assert LP.refresh_facts(index, w, log=lambda *_: None) == []                   # idempotent


def test_refresh_skips_a_project_with_no_reading_and_a_level_with_no_rooms(tmp_path):
    w = _work(tmp_path, _building())
    index = {"entries": [dict(_entry("L0b", {}), project="other"), _entry("L9", {})]}
    assert LP.refresh_facts(index, w, log=lambda *_: None) == []


def test_the_answers_to_a_variant_level_give_no_room_missing_after_the_refresh(tmp_path):
    w = _work(tmp_path, _building())
    index = {"entries": [_entry("L0b", {})]}
    answers = {"model": "m", "answers": [{"id": "loop/p/L0b", "which": "inventory",
                                          "data": _listed("OTURMA.OD.", 4.0, 5.0)}]}
    before = [f for f in CR.answers_to_findings(index, answers) if f["kind"] in ("room_missing", "plan_not_read")]
    assert len(before) == 1
    LP.refresh_facts(index, w, log=lambda *_: None)
    assert CR.answers_to_findings(index, answers) == []


# ======================================================================================== the balconies the reading decided
def _finding(label="BALKON", at=(9.0, 12.0), level="L0b", **kw):
    return dict({"call": "inventory", "kind": "room_missing", "level_id": level, "at": list(at), "project": "p",
                 "element_ids": [], "label": label, "key": "room_missing:0",
                 "description": f"the drawing labels '{label}' here; the reading has no room there"}, **kw)


def test_a_drawn_label_the_reading_recorded_as_a_site_area_is_a_balcony_not_a_room():
    b = _building(with_site=True)
    f = _finding()
    out = LP.reclass_outdoor([f], b)
    assert out == [f] and f["kind"] == "balcony_missing" and f["checked_kind"] == "room_missing"
    assert f["element_ids"] == ["sa_L0b_balkon"]
    assert f["outdoor_area"]["area_id"] == "sa_L0b_balkon" and f["outdoor_area"]["built"] is False
    assert "sa_L0b_balkon" in f["description"] and "no outdoor space built" in f["description"]
    assert LP.cause_of(dict(f, call="inventory"))[0] == "slab"


def test_the_decision_record_carries_the_site_area_and_whether_its_space_was_built():
    b = _building(with_site=True)
    f0, f1 = _finding(level="L0b"), _finding(level="L0")
    LP.reclass_outdoor([f0, f1], b)
    d0, d1 = LP.area_decision(f0), LP.area_decision(f1)
    assert d0["kind"] == "site_area" and d0["id"] == "sa_L0b_balkon" and d0["final_answer"] == "no outdoor space"
    assert "no base level" in d0["reason"]
    assert d1["id"] == "sa_L0_balkon" and d1["space_id"] == "os_L0_balkon" and d1["final_answer"] == "outdoor space built elsewhere"
    assert LP.area_decision(_finding()) is None


def test_the_label_matches_with_its_area_text_and_a_longer_name_but_not_another_word():
    b = _building(with_site=True)
    assert LP.outdoor_area_of(b, _finding(label="BALKON 7,42m2"))["area_id"] == "sa_L0b_balkon"
    b["site"]["areas"][1]["label"] = b["site"]["areas"][1]["label_raw"] = "TERAS"
    assert LP.outdoor_area_of(b, _finding(label="ORTAK TERAS"))["area_id"] == "sa_L0b_balkon"
    assert LP.outdoor_area_of(b, _finding(label="Oturma.od.")) is None
    assert LP.outdoor_area_of(b, _finding(label="")) is None


def test_the_nearest_area_of_the_same_label_and_only_on_the_same_level():
    b = _building(with_site=True)
    b["site"]["areas"].append(dict(b["site"]["areas"][1], id="sa_L0b_balkon_2", anchor=[1.0, 12.0]))
    assert LP.outdoor_area_of(b, _finding(at=(0.5, 12.0)))["area_id"] == "sa_L0b_balkon_2"
    assert LP.outdoor_area_of(b, _finding(at=(9.2, 12.0)))["area_id"] == "sa_L0b_balkon"
    assert LP.outdoor_area_of(b, _finding(level="L7")) is None


def test_only_the_inventory_room_missing_findings_are_reclassed():
    b = _building(with_site=True)
    other = [_finding(call="compare"), _finding(kind="stair_missing"), _finding(label="Mutfak")]
    assert LP.reclass_outdoor(other, b) == []
    assert [f["kind"] for f in other] == ["room_missing", "stair_missing", "room_missing"]


def test_the_check_names_the_listed_label_in_a_room_missing_finding(tmp_path):
    b = _building()
    facts, _pages = CC.facts_for_levels(tmp_path, b, {}, {"L0b"})
    f = CC.inventory_findings(_listed("BALKON 3,61m2", 9.0, 12.0 - 0.0), _entry("L0b", facts["L0b"]), facts["L0b"], None)
    assert f and f[0]["label"] == "BALKON 3,61m2" and LP.listed_label(f[0]) == "BALKON 3,61m2"
    assert LP.listed_label({"description": "the drawing labels 'TERAS' here; the reading has no room there"}) == "TERAS"


# ============================================================================== review fixes: vocabulary, reach, record
def test_a_missing_room_is_no_balcony_because_an_area_label_holds_its_words():
    b = _building(with_site=True)
    b["site"]["areas"][1]["label"] = b["site"]["areas"][1]["label_raw"] = "MUTFAK BALKONU"
    assert LP.outdoor_area_of(b, _finding(label="MUTFAK")) is None            # no outdoor word in the listed label
    b["site"]["areas"][1]["label"] = b["site"]["areas"][1]["label_raw"] = "MUTFAK"
    assert LP.outdoor_area_of(b, _finding(label="MUTFAK")) is None            # not even an area of that name
    assert LP.outdoor_area_of(_building(with_site=True), _finding(label="BALKON"))["area_id"] == "sa_L0b_balkon"


def test_a_balcony_label_far_from_every_area_of_its_name_is_not_that_area():
    b = _building(with_site=True)                                              # the area's anchor is at (9, 12)
    assert LP.outdoor_area_of(b, _finding(at=(9.0, 12.0 + LP.SITE_AREA_REACH_M - 0.1))) is not None
    assert LP.outdoor_area_of(b, _finding(at=(9.0, 12.0 + LP.SITE_AREA_REACH_M + 0.5))) is None
    f = _finding(at=(9.0, 12.0 + LP.SITE_AREA_REACH_M + 0.5))
    assert LP.reclass_outdoor([f], b) == [] and f["kind"] == "room_missing"


def test_ingest_writes_the_site_area_the_old_kind_and_the_rebuilt_facts_into_the_record(tmp_path):
    b = _building(with_site=True)
    b["site"]["areas"][1]["anchor"] = [9.0, 9.5]
    w = _work(tmp_path, b)
    index = {"entries": [_entry("L0b", {})]}
    ip = tmp_path / "index.json"
    ip.write_text(json.dumps(index), encoding="utf-8")
    data = _listed("BALKON", 9.0, 9.5)
    data["rooms"].append({"label": "OTURMA.OD.", "x": _px(4.0, 5.0)[0], "y": _px(4.0, 5.0)[1]})
    ap = tmp_path / "answers.json"
    ap.write_text(json.dumps({"model": "m", "answers": [{"id": "loop/p/L0b", "which": "inventory", "data": data}]}),
                  encoding="utf-8")
    res = LP.ingest(ap, w, tmp_path / "out", inputs=tmp_path, index_path=ip, crops=False, log=lambda *_: None)
    assert len(res["findings"]) == 1                                           # the room inside the variant is no finding
    r = res["findings"][0]
    assert r["kind"] == "balcony_missing" and r["checked_kind"] == "room_missing" and r["cause"] == "slab"
    assert r["outdoor_area"]["area_id"] == "sa_L0b_balkon" and r["decision"]["kind"] == "site_area"
    assert r["facts_rebuilt"] is True and res["counts"]["facts_rebuilt"] == 1
    assert r["severity"] == "info" and r["trust"]["precision"] is None          # no inventory trust is borrowed
    assert res["counts"]["room_as_outdoor_area"] == 1
