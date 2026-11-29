"""Audit fix round 5a (27 Nov 2026): R09 one size-tag grammar and its binding step, R08 entrances from drawn evidence,
R16 outdoor-space checks, R28 room names, R21 block typing, R18 fixed equipment in its room's context, and the check
pod's queue (the schedule words Argus counted as rooms, real15's balconies with no door, real17's shower doors).
Synthetic buildings, texts and blocks built in code; real06, real07, real15 and real17 are read once each (skipped
without a DWG converter). 28 Nov 2026: the round's fix-up (``test_fixup_*``, the independent review's findings and weak
tests, the coordinator's decisions on R08, R09, R16, R21, R28 and the porch)."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------------------------------------------------
# R09: one size-tag parser
# --------------------------------------------------------------------------------------------------------------------

def test_r09_the_parser_table():
    from wenart.ingest import tag_grammar as TG
    t = TG.parse("CK3 350/220")
    assert (t.w_cm, t.h_cm, t.code, t.number, t.kind, t.glazed) == (350, 220, "CK", "3", "door", True)
    t = TG.parse("K3-100/210")
    assert (t.w_cm, t.h_cm, t.code, t.kind) == (100, 210, "K", "door")
    t = TG.parse("180/210 FRANSIZ PENCERE")
    assert (t.w_cm, t.h_cm, t.kind, t.floor_level) == (180, 210, "french_window", True)
    t = TG.parse("70/150")
    assert (t.w_cm, t.h_cm, t.kind, t.bare) == (70, 150, None, True)
    t = TG.parse("P2:60/60")
    assert (t.w_cm, t.h_cm, t.kind) == (60, 60, "window")
    t = TG.parse("200/210 SÜRGÜ KAPI")
    assert (t.kind, t.operation) == ("door", "sliding")
    # 28 Nov 2026 (fix-up TAGS-1): a type number glued to a 3-digit width reads both ways, the type number first
    # ('K290/210' = K2 + 90/210 or 2.90 m); a glued 4-digit group is the type number and a 3-digit width
    t = TG.parse("K290/210")
    assert (t.number, t.w_cm, t.w_alt_cm, t.ambiguous) == ("2", 90, 290, True)
    assert TG.parse("K2100/210").w_cm == 100 and not TG.parse("K2100/210").ambiguous
    assert TG.parse("P3130/150").w_cm == 130
    assert TG.parse("K 290/210").w_cm == 290 and not TG.parse("K 290/210").ambiguous   # spaced: no type number
    assert TG.parse("K100/210").w_cm == 100 and not TG.parse("K100/210").ambiguous     # 'K1' + 00 is no width
    # 28 Nov 2026 (round 5a2, OPENINGS2-4): the convention is decided per code, from glued groups read one way only
    assert TG.glued_convention(["K290/210", "P3130/150"]) == {"P": "type_number"}
    assert TG.glued_convention(["K290/210", "K1-80/210"]) is None
    t = TG.parse("K290/210", convention="type_number")
    assert (t.w_cm, t.ambiguous) == (90, False)
    assert TG.parse("K290/210", convention={"P": "type_number"}).ambiguous         # P proves nothing about K
    assert TG.parse("K290/210", convention={"K": "type_number"}).w_alt_cm is None
    assert TG.parse("K290/210").pick(0.88).w_cm == 90 and TG.parse("K290/210").pick(2.85).w_cm == 290
    assert TG.parse("K290/210").pick(1.5, tol=0.15) is None
    assert TG.parse("120/150 TİP A").kind is None                  # a type note keeps the tag (no door, no window)
    assert TG.parse("120/150 TÜR A").kind is None                  # TAGS-9: the Turkish TÜR is a type, never 'Tür'
    for text in ("(19X17.36Rh=330/27)", "Rh=330/27", "17X17.64Rh=300/27", "(17x 17.65 / 28)", "1/50",
                 "120/90 TEZGAH", "SALON", "A=12/30"):
        assert TG.parse(text) is None, text
    assert TG.parse("120/210", layer="OLCU") is None              # a dimension layer's text is no tag
    assert TG.parse("120/210", layer="KAPI") is not None


def test_r09_every_reader_asks_the_one_parser():
    from wenart.blender import architect_actions as AA
    from wenart.ingest import core_rules, sense_rules, twins
    from wenart.ingest.generic import core, decisions
    from wenart.reading_check import crossdoc
    for mod, name in ((core, "SIZE_TAG_RE"), (core, "K_TAG_RE"), (core, "WINDOW_TAG_RE"), (core, "OPENING_TAG_RE"),
                      (decisions, "SIZE_TAG_RE"), (sense_rules, "TAG_RE"), (twins, "DOOR_SIZE_TAG_RE"),
                      (core_rules, "SIZE_TAG_RE"), (core_rules, "WINDOW_TAG_RE"), (AA, "DOOR_TAG_RE")):
        assert not hasattr(mod, name), f"{mod.__name__}.{name} is a second tag grammar"
    assert sense_rules._tag_cm("CK3 260/240", door=True) == (260, 240)
    assert sense_rules._tag_cm("P1-120/150", door=True) is None
    assert AA._tag_cm("K3-100/210") == (100, 210)
    assert crossdoc.size_tag_re().match("CK3 350/220").group(1) == "350"
    assert decisions._classify_text(_Run("K1-80/210")).size_tag == (0.8, 2.1)


class _Run:
    def __init__(self, text, x=0.0, y=0.0, h=0.1, layer=None):
        self.text, self.height = text, h
        self.box = (x - 0.2, y - h / 2, x + 0.2, y + h / 2)
        self.evidence = [{"layer": layer}] if layer else []
        self.rotation_deg = 0.0


def _wall(wid, a, b, t=0.2, lid="L1"):
    return {"id": wid, "level_id": lid, "start": list(a), "end": list(b), "thickness": t, "height": 3.0}


def _box_building(lid="L1", z=3.0, order=1):
    return {"levels": [{"id": lid, "elevation": z, "order": order}], "site": {"outdoor_spaces": []},
            "rooms": [{"id": "r1", "level_id": lid, "polygon": [[0.1, 0.1], [5.9, 0.1], [5.9, 4.9], [0.1, 4.9]],
                       "label": "SALON", "label_raw": "SALON", "room_type": "living"}],
            "walls": [_wall("w_s", (0, 0), (6, 0), lid=lid), _wall("w_e", (6, 0), (6, 5), lid=lid),
                      _wall("w_n", (6, 5), (0, 5), lid=lid), _wall("w_w", (0, 5), (0, 0), lid=lid)],
            "openings": []}


def _win(oid, wall, c, w, lid="L1"):
    return {"id": oid, "level_id": lid, "type": "window", "wall_id": wall, "center": list(c), "width": w,
            "height": 1.2, "sill_height": 0.9, "assumed": ["height", "sill_height"], "evidence": [{"file": "x"}]}


def test_r09_a_glass_door_tag_on_the_window_layer_makes_the_balcony_reachable():
    from wenart.ingest import tag_binding as TBN
    b = _box_building()
    b["site"]["outdoor_spaces"] = [{"id": "os_b", "level_id": "L1", "kind": "balcony",
                                   "polygon": [[0, -1.5], [6, -1.5], [6, -0.1], [0, -0.1]]}]
    b["openings"] = [_win("w1", "w_s", (3.0, 0.0), 2.55)]
    TBN.bind(b, {"L1": [{"text": "CK3 260/240", "x": 3.0, "y": -0.35, "entity": "T1", "layer": "pencere"}]})
    o = b["openings"][0]
    assert (o["type"], o["width"], o["height"], o["sill_height"]) == ("door", 2.6, 2.4, None)
    assert o["door_tags"] == ["CK3 260/240"] and o["adjusted_by_ai"]["rule"] == "size_tag_door"
    assert TBN.space_doors(b) == [{"space": "os_b", "door": "w1"}] and b["site"]["outdoor_spaces"][0]["doors"] == ["w1"]


def test_r09_a_french_window_split_at_its_mullion_is_one_floor_level_opening():
    from wenart.ingest import tag_binding as TBN
    b = _box_building()
    b["openings"] = [_win("w2", "w_n", (2.6, 5.0), 0.80), _win("w3", "w_n", (3.5, 5.0), 0.80)]
    TBN.bind(b, {"L1": [{"text": "180/210 FRANSIZ PENCERE", "x": 3.05, "y": 5.4, "entity": "T2",
                         "layer": "pencere"}]})
    assert [o["id"] for o in b["openings"]] == ["w2"] and b["openings_merged"][0]["id"] == "w3"
    o = b["openings"][0]
    assert (o["type"], o["width"], o["height"], o["sill_height"], o["french_window"]) == \
        ("window", 1.8, 2.1, 0.0, True)
    assert o["sill_height_source"].startswith("size tag") and "sill_height" not in o["assumed"]


def test_r09_one_tag_on_two_garage_bays_gives_one_type():
    from wenart.ingest import tag_binding as TBN
    b = _box_building(lid="L0", z=0.0, order=0)
    b["rooms"][0].update(label="GARAJ", label_raw="GARAJ", room_type="garage")
    door = {"id": "d1", "level_id": "L0", "type": "door", "wall_id": "w_n", "center": [1.8, 5.0], "width": 3.45,
            "height": 2.1, "assumed": ["height"], "evidence": [{"file": "x"}]}
    b["openings"] = [door, _win("w4", "w_s", (1.3, 0.0), 1.62, "L0"), _win("w5", "w_s", (3.05, 0.0), 1.70, "L0")]
    texts = [{"text": "CK3 350/220", "x": 1.8, "y": 5.4, "entity": "T1", "layer": "pencere"},
             {"text": "CK3 350/220", "x": 2.2, "y": -0.4, "entity": "T2", "layer": "pencere"}]
    TBN.bind(b, {"L0": texts})
    types = sorted(o["type"] for o in b["openings"])
    host = next(o for o in b["openings"] if o["id"] != "d1")
    assert types == ["door", "door"] and len(b["openings_merged"]) == 1 and abs(host["width"] - 3.5) < 1e-6


def test_r09_a_second_smaller_leaf_in_the_gap_makes_one_unequal_double_door():
    from wenart.ingest import tag_binding as TBN
    b = _box_building(lid="L0", z=0.0, order=0)
    b["walls"].append(_wall("w_g", (8.0, 0.0), (8.0, 1.5), lid="L0"))
    d = {"id": "d1", "level_id": "L0", "type": "door", "wall_id": "w_g", "center": [8.0, 0.97], "width": 0.9,
         "height": 2.1, "operation": "swing", "evidence": [{"file": "x", "method": "vector",
                                                             "entity": "LWPOLYLINE:C19C:1,LWPOLYLINE:C19C:0"}]}
    b["openings"] = [d]
    b["symbols"] = [{"id": "sy1", "kind": "door_arc", "level_id": "L0",
                     "footprint": {"center": [7.73, 0.35], "size": [0.63, 0.13]},
                     "evidence": [{"entity": "LWPOLYLINE:C19C:2"}]}]
    TBN.bind(b, {"L0": [{"text": "150/210", "x": 7.8, "y": 0.75, "entity": "T1", "layer": "kapi"}]})
    assert (d["width"], d["operation"], d["leaves"]) == (1.5, "double", [0.9, 0.6])
    assert abs(d["center"][1] - 0.75) < 1e-6                     # the door fills its 1.5 m wall gap


def test_r09_a_door_takes_no_window_height_tag():
    from wenart.ingest import tag_binding as TBN
    from wenart.ingest import tag_grammar as TG
    assert not TBN.kind_agrees(TG.parse("70/140"), {"type": "door"})
    assert TBN.kind_agrees(TG.parse("K1-80/210"), {"type": "door"})
    assert not TBN.kind_agrees(TG.parse("P1-120/220"), {"type": "door"})
    assert not TBN.kind_agrees(TG.parse("90/210"), {"type": "window"})       # a bare door-like tag is a door's
    assert TBN.kind_agrees(TG.parse("150/210"), {"type": "window"})
    b = _box_building()
    b["openings"] = [{"id": "d1", "level_id": "L1", "type": "door", "wall_id": "w_s", "center": [3.0, 0.0],
                      "width": 0.54, "height": 2.1, "assumed": ["height"], "evidence": [{"file": "x"}]}]
    TBN.bind(b, {"L1": [{"text": "70/140", "x": 3.0, "y": 0.4, "entity": "T1", "layer": "yazi"}]})
    assert b["openings"][0]["height"] == 2.1 and "size_tag" not in b["openings"][0]


# --------------------------------------------------------------------------------------------------------------------
# R08: entrances from drawn evidence
# --------------------------------------------------------------------------------------------------------------------

def _porch_building():
    """L0 at +0.50 over a ±0.00 ground: an ANTRE (x 3-7), a 1.15 x 1.85 m unlabelled recess (x 7.25-8.4) east of it
    behind a 1.88 m facade gap the levels model typed a window, the door between them, the ground mark 1.6 m out."""
    lid = "L0"
    rooms = [{"id": "r_antre", "level_id": lid, "polygon": [[3.1, 8.0], [7.0, 8.0], [7.0, 12.0], [3.1, 12.0]],
              "label": "Antre", "label_raw": "ANTRE", "room_type": "hall"},
             {"id": "r_oda", "level_id": lid, "polygon": [[7.25, 9.35], [8.4, 9.35], [8.4, 11.2], [7.25, 11.2]],
              "label": "Oda", "label_raw": None, "room_type": "hall", "area_computed": 2.13}]
    walls = [_wall("w_s", (3.0, 7.9), (8.5, 7.9), lid=lid), _wall("w_n", (3.0, 12.1), (8.5, 12.1), lid=lid),
             _wall("w_w", (3.0, 7.9), (3.0, 12.1), lid=lid), _wall("w_mid", (7.125, 7.9), (7.125, 12.1), 0.25, lid),
             _wall("w_ps", (7.0, 9.25), (8.5, 9.25), lid=lid), _wall("w_pn", (7.0, 11.3), (8.5, 11.3), lid=lid),
             _wall("w_e", (8.5, 7.9), (8.5, 12.1), lid=lid)]
    gap = {"id": "o_gap", "level_id": lid, "type": "window", "drawn_type": "opening", "wall_id": "w_e",
           "center": [8.5, 10.28], "width": 1.876, "height": 1.5, "sill_height": 0.7, "drawn_height": None,
           "drawn_sill_height": None, "type_inferred": {"method": "facade_gap", "reason": "a window"},
           "evidence": [{"file": "x"}]}
    door = {"id": "d_in", "level_id": lid, "type": "door", "wall_id": "w_mid", "center": [7.125, 9.925],
            "width": 1.0, "height": 2.1, "evidence": [{"file": "x"}]}
    return {"project": {"id": "t"}, "levels": [{"id": lid, "elevation": 0.5, "order": 0}],
            "rooms": rooms, "walls": walls, "openings": [gap, door],
            "level_marks": [{"id": "lm_g", "level_id": lid, "kind": "ground_finished", "z": 0.0, "raw": "±0,00",
                             "point": [9.5, 8.9]}],
            "site": {"ground": {"levels": [{"z": {"value": 0.0}}]}, "entrances": [], "outdoor_spaces": []}}


def test_r08_a_facade_gap_before_a_small_recess_with_a_ground_mark_outside_is_an_open_porch():
    from wenart.ingest import porches as PCH
    b = _porch_building()
    recs = PCH.open_porches(b)
    gap, door = b["openings"]
    room = b["rooms"][1]
    assert recs and gap["type"] == "opening" and gap["sill_height"] is None
    assert gap["type_inferred"]["method"] == "open_porch"
    assert (room["room_type"], room["label"], room["label_inferred"]["role"]) == ("porch", "Giriş", "porch")
    ent = next(e for e in b["site"]["entrances"] if e["door_id"] == "d_in")
    assert ent["main"] and ent["solution"] == "steps" and abs(ent["rise"] - 0.5) < 1e-6


def test_r08_garden_steps_next_to_a_real_window_open_nothing():
    from wenart.ingest import porches as PCH
    b = _porch_building()
    gap = b["openings"][0]
    gap.update(drawn_type="window", type_inferred=None)      # a drawn window symbol: its bottom is no floor
    assert PCH.open_porches(b) == [] and gap["type"] == "window"
    b = _porch_building()
    b["levels"][0]["elevation"] = 2.5                          # 2.5 m over the ground: no small drop
    b["level_marks"] = []
    assert PCH.open_porches(b) == []


def test_r08_entrance_words_outside_the_walls_name_the_nearest_door_only():
    from wenart.ingest import porches as PCH
    b = _box_building(lid="L0", z=0.0, order=0)
    d1 = {"id": "d_bina", "level_id": "L0", "type": "door", "wall_id": "w_e", "center": [6.0, 3.0], "width": 1.5,
          "height": 2.1, "evidence": [{"file": "x"}]}
    d2 = {"id": "d_shop", "level_id": "L0", "type": "door", "wall_id": "w_w", "center": [0.0, 2.0], "width": 1.0,
          "height": 2.1, "evidence": [{"file": "x"}]}
    b["openings"] = [d1, d2]
    b["site"]["entrances"] = [{"door_id": "d_shop", "main": True, "level_id": "L0"},
                              {"door_id": "d_bina", "main": False, "level_id": "L0"}]
    texts = [{"text": "BİNA", "x": 7.3, "y": 3.15, "entity": "T1"}, {"text": "GİRİŞİ", "x": 7.3, "y": 2.95, "entity": "T2"},
             {"text": "DÜKKAN", "x": -1.3, "y": 2.15, "entity": "T3"},
             {"text": "GİRİŞİ", "x": -1.3, "y": 1.95, "entity": "T4"},
             {"text": "GİRİŞ HOLÜ", "x": 3.0, "y": 2.5, "entity": "T5"}]
    PCH.entrance_words(b, {"L0": texts})
    main = {e["door_id"]: e["main"] for e in b["site"]["entrances"]}
    assert main == {"d_bina": True, "d_shop": False}
    assert d1["entrance_of"] == "building" and d2["entrance_of"] == "shop"
    assert d1["entrance_word"]["text"] == "BİNA GİRİŞİ"


# --------------------------------------------------------------------------------------------------------------------
# R16: outdoor-space checks
# --------------------------------------------------------------------------------------------------------------------

def _levels():
    return {"L0": {"id": "L0", "elevation": 0.0}, "L1": {"id": "L1", "elevation": 3.0}}


def test_r16_a_rectangle_far_off_its_stated_area_is_built_with_a_finding():
    """28 Nov 2026 (fix-up decision, GENERAL-4): a labelled space is never dropped for a poor fallback outline."""
    from wenart.ingest import outdoor_checks as OC
    why, finding = OC.verdict({"anchor": [5.5, 10.4]}, "balcony", "L1", _levels(), "L0", "rectangle in the inner corner",
                              [[5.05, 9.35], [6.3, 9.35], [6.3, 11.0], [5.05, 11.0]], 3.78, ["d1"], [], [])
    assert why is None and finding and "stated 3.78" in finding
    why, finding = OC.verdict({"anchor": [5.5, 10.4]}, "balcony", "L1", _levels(), "L0", "rectangle in the inner corner",
                              [[5.05, 9.35], [6.3, 9.35], [6.3, 11.0], [5.05, 11.0]], 3.78, [], [], [])
    assert why is None and finding                     # no door either: still built (a finding), its label is drawn
    assert OC.verdict({"anchor": [5.5, 10.4]}, "balcony", "L1", _levels(), "L0", "rectangle in the inner corner",
                      [[5.0, 8.3], [6.4, 8.3], [6.4, 11.0], [5.0, 11.0]], 3.78, ["d1"], [], []) == (None, None)


def test_r16_an_upper_label_with_the_lower_floor_mark_and_no_door_is_the_lower_space_seen_from_above():
    from wenart.ingest import outdoor_checks as OC
    from wenart.levels import outdoor as OD
    area = {"anchor": [2.08, 12.89], "label": "TERAS", "id": "sa_L1_teras"}
    marks = [{"id": "lm_022", "level_id": "L1", "z": 0.0, "raw": "+0.50", "point": [2.25, 12.61]}]
    poly = [[-5.5, 5.0], [9.7, 5.0], [9.7, 20.7], [-5.5, 20.7]]
    why = OC.refuse(area, "terrace", "L1", _levels(), "L0", "rectangle in the inner corner", poly, None, [],
                    [], marks, OD.space_kind)
    assert why and "seen from above" in why
    # ENTRANCES-5: a door lands on it: never dropped
    assert OC.refuse(area, "terrace", "L1", _levels(), "L0", "rectangle in the inner corner", poly, None, ["d1"],
                     [], marks, OD.space_kind) is None
    # ENTRANCES-5: the mark inside the storey's own outline is no lower storey's mark printed over the space
    outline = [[0, 10], [5, 10], [5, 15], [0, 15]]
    assert OC.refuse(area, "terrace", "L1", _levels(), "L0", "rectangle in the inner corner", poly, None, [],
                     [], marks, OD.space_kind, outline) is None
    # no mark, no door, a same-kind space under it: a stacked space, kept (unreached judges it with its twin)
    lower = {"anchor": [2.07, 12.9], "label": "TERAS", "level_id": "L0"}
    assert OC.refuse(area, "terrace", "L1", _levels(), "L0", "rectangle in the inner corner", poly, None, [],
                     [lower, area], [], OD.space_kind) is None
    # a drawn upper balcony is kept whatever its mark
    assert OC.refuse(area, "balcony", "L1", _levels(), "L0", "strokes", poly, None, [], [], marks, OD.space_kind) is None
    # the refusal is recorded once per area (a re-run of the levels model replaces it: ENTRANCES-6)
    b = {"site": {}}
    OC.record_refusal(b, area, "L1", poly, "rectangle", why)
    OC.record_refusal(b, area, "L1", poly, "rectangle", why)
    assert len(b["site"]["outdoor_spaces_refused"]) == 1


def test_r16_a_door_beside_an_inferred_balcony_reaches_it_even_when_the_landing_probe_missed():
    from wenart.ingest import outdoor_checks as OC
    poly = [[0.0, -1.4], [3.0, -1.4], [3.0, -0.1], [0.0, -0.1]]
    b = {"openings": [{"id": "d1", "level_id": "L1", "type": "door", "center": [1.5, 0.3], "width": 0.9},
                      {"id": "w1", "level_id": "L1", "type": "window", "center": [2.5, 0.0], "width": 1.2,
                       "sill_height": 0.9}]}
    assert OC.doors_near(b, "L1", poly) == ["d1"]
    assert OC.facing_window(b, "L1", poly) is None                  # a 0.90 m sill is no door
    b["openings"][1]["sill_height"] = 0.1
    assert OC.facing_window(b, "L1", poly)["id"] == "w1"


def test_r16_at_the_end_of_the_reading_a_space_no_door_reaches_is_a_finding_naming_its_probable_door():
    """28 Nov 2026 (fix-up decision): never a silent drop; a facing low-sill window is named; a stacked twin a door
    reaches gives its status."""
    from wenart.ingest import outdoor_checks as OC
    rect = [[0.0, -1.4], [3.0, -1.4], [3.0, -0.1], [0.0, -0.1]]
    far = [[10.0, -1.4], [13.0, -1.4], [13.0, -0.1], [10.0, -0.1]]
    b = {"levels": [{"id": "L0", "elevation": 0.0, "order": 0}, {"id": "L1", "elevation": 3.0, "order": 1},
                    {"id": "L2", "elevation": 6.0, "order": 2}],
         "openings": [{"id": "d1", "level_id": "L1", "type": "door", "center": [1.5, 0.0], "width": 0.9},
                      {"id": "w9", "level_id": "L1", "type": "window", "center": [11.5, 0.0], "width": 1.6,
                       "sill_height": 0.0}],
         "site": {"outdoor_spaces": [
             {"id": "os1", "level_id": "L1", "kind": "balcony", "label": "BALKON", "method": "rectangle in the inner "
              "corner", "polygon": rect, "doors": []},
             {"id": "os2", "level_id": "L1", "kind": "balcony", "label": "BALKON", "method": "rectangle in the inner "
              "corner", "polygon": far, "doors": []},
             {"id": "os3", "level_id": "L2", "kind": "balcony", "label": "BALKON", "method": "rectangle in the inner "
              "corner", "polygon": rect, "doors": []}]}}
    got = {r["space"]: r for r in OC.unreached(b)}
    assert [s["id"] for s in b["site"]["outdoor_spaces"]] == ["os1", "os2", "os3"]     # nothing dropped
    assert "os1" not in got
    assert got["os2"]["probable_door"] == "w9" and "probable balcony door" in got["os2"]["reason"]
    assert b["site"]["outdoor_spaces"][1]["finding"]["probable_door"] == "w9"
    assert got["os3"]["twin"] == "os1" and "stacked twin" in got["os3"]["reason"]
    assert not b["site"].get("outdoor_spaces_refused")
    # a purely inferred space (no label, no door, no window, no twin) is not built, as a finding
    b["site"]["outdoor_spaces"].append({"id": "os4", "level_id": "L1", "kind": "balcony", "label": "",
                                        "method": "rectangle", "polygon": [[20, -1.4], [23, -1.4], [23, -0.1],
                                                                           [20, -0.1]], "doors": []})
    got = {r["space"]: r for r in OC.unreached(b)}
    assert got["os4"].get("refused") and b["site"]["outdoor_spaces_refused"][0]["id"] == "os4"


def test_r16_an_inferred_upper_space_stays_within_2_m_of_the_storeys_under_it():
    from wenart.ingest import outdoor_checks as OC
    outline = [[0, 0], [10, 0], [10, 10], [0, 10]]
    poly, why = OC.clip_upper([[-5.5, 2.0], [3.0, 2.0], [3.0, 6.0], [-5.5, 6.0]], "L1", _levels(), {"L0": outline},
                              "L0")
    assert why and min(p[0] for p in poly) >= -2.0 - 1e-6
    # a basement's space is no upper space
    levels = dict(_levels(), **{"L-1": {"id": "L-1", "elevation": -3.0}, "L-2": {"id": "L-2", "elevation": -6.0}})
    assert OC.clip_upper([[-5.5, 2.0], [3.0, 2.0], [3.0, 6.0], [-5.5, 6.0]], "L-1", levels, {"L-2": outline},
                         "L0")[1] is None
    assert OC.refuse({"anchor": [0, 3]}, "terrace", "L-1", levels, "L0", "rectangle against the facade",
                     [[-5.5, 2.0], [3.0, 2.0], [3.0, 6.0], [-5.5, 6.0]], None, [], [], []) is None
    # GENERAL-13: a basement wider than the storeys over the ground (a car park under the garden) widens nothing
    wide = [[-20, -20], [30, -20], [30, 30], [-20, 30]]
    poly, why = OC.clip_upper([[-5.5, 2.0], [3.0, 2.0], [3.0, 6.0], [-5.5, 6.0]], "L1", levels,
                              {"L0": outline, "L-1": wide}, "L0")
    assert why and min(p[0] for p in poly) >= -2.0 - 1e-6


# --------------------------------------------------------------------------------------------------------------------
# R28: room names
# --------------------------------------------------------------------------------------------------------------------

def test_r28_an_area_unit_written_apart_goes_to_the_area_never_to_the_name():
    from wenart.ingest.generic import labels as LB
    from wenart.ingest.generic.model import TextRun
    runs = [TextRun(id="T1", text="ANTRE", box=(0, 0.3, 0.5, 0.4), height=0.1),
            TextRun(id="T2", text="7,20", box=(0, 0.15, 0.25, 0.25), height=0.1),
            TextRun(id="T3", text="m²", box=(0.27, 0.15, 0.4, 0.25), height=0.1)]
    blocks = LB.merge_label_blocks(runs)
    assert [(bl.name, bl.area_m2) for bl in blocks] == [("ANTRE", 7.2)]
    blocks = LB.merge_label_blocks([TextRun(id="T1", text="ANTRE m²", box=(0, 0.3, 0.6, 0.4), height=0.1)])
    assert [bl.name for bl in blocks] == ["ANTRE"]
    # real06's boxes: the unit's box overlaps the number's (its centre stands right of the number's)
    runs = [TextRun(id="T1", text="ANTRE", box=(4.88, 10.74, 5.40, 10.88), height=0.14),
            TextRun(id="T2", text="7,20", box=(4.905, 10.514, 5.325, 10.654), height=0.14),
            TextRun(id="T3", text="m²", box=(5.26, 10.514, 5.47, 10.654), height=0.14)]
    assert [(bl.name, bl.area_m2) for bl in LB.merge_label_blocks(runs)] == [("ANTRE", 7.2)]


def test_r21_a_small_walled_face_is_read_by_its_words_shower_toilet_heater_laundry_never_storage():
    """28 Nov 2026 (fix-up decision, WET-1 / GENERAL-7): only a shower or bath word makes a shower cell; a heater,
    boiler or drain word a technical closet, a laundry word a laundry, a toilet word a WC; a drawn shower in a cell no
    text names makes it a shower cell after the furniture is read."""
    from shapely.geometry import box
    from wenart.ingest import fixed_context as FXC
    from wenart.ingest.generic import topology as TP
    from wenart.ingest.model import OpeningItem, WallItem

    def wall(a, b):
        return WallItem(start=a, end=b, thickness=0.1, box=[0, 0, 0, 0], entity="w", evidence={})
    walls = [wall((0, 0), (1.4, 0)), wall((1.4, 0), (1.4, 1.3)), wall((1.4, 1.3), (0, 1.3)), wall((0, 1.3), (0, 0))]
    door = OpeningItem(kind="door", width=0.7, center=(0.7, 0.0), rotation_deg=0.0, box=[0.35, -0.05, 1.05, 0.05],
                       entity="d", evidence={})
    face = box(0.05, 0.05, 1.35, 1.25)
    for text, rtype, label in (("E.ŞOFBEN", "technical", "Teknik Hacim"), ("KOMBİ", "technical", "Teknik Hacim"),
                               ("SÜZGEÇ", "technical", "Teknik Hacim"), ("BOYLER", "technical", "Teknik Hacim"),
                               ("ÇAMAŞIR", "other", "Çamaşırlık"), ("DUŞ", "bathroom", "Duş"),
                               ("DUŞAKABİN", "bathroom", "Duş"), ("DUŞ TEKNESİ", "bathroom", "Duş"),
                               ("KÜVET", "bathroom", "Duş"), ("WC", "wc", "WC")):
        got, why = TP.unlabelled_face_type(face, walls, [door], texts=[(text, (0.7, 0.9))])
        assert (got, TP.wet_cell_label(why, True)) == (rtype, label), text
    rtype, why = TP.unlabelled_face_type(face, walls, [door], texts=[])
    assert rtype == "storage"
    # a heater closet with a drawn shower tray in it is a shower cell once the furniture is read (real15)
    b = {"rooms": [{"id": "r1", "level_id": "L0", "label": "Teknik Hacim", "label_raw": None, "room_type": "technical",
                    "label_role": True, "polygon": [[0, 0], [1.4, 0], [1.4, 1.3], [0, 1.3]]},
                   {"id": "r2", "level_id": "L0", "label": "Teknik Hacim", "label_raw": None, "room_type": "technical",
                    "label_role": True, "polygon": [[2, 0], [3.4, 0], [3.4, 1.3], [2, 1.3]]}],
         "furniture": [{"id": "f1", "type": "shower", "room_id": "r1", "source": "from_documents",
                        "footprint": {"center": [0.5, 0.5], "size": [0.8, 0.8], "rotation_deg": 0}}]}
    recs = FXC.wet_cells(b)
    assert [r["room"] for r in recs] == ["r1"] and b["rooms"][0]["room_type"] == "bathroom"
    assert b["rooms"][0]["label"] == "Duş" and b["rooms"][1]["room_type"] == "technical"


def test_r28_an_unnamed_face_takes_its_open_neighbours_label_or_a_role_name_never_oda():
    from wenart.ingest import room_names as RN
    from wenart.reading_check import sense
    rooms = [{"id": "r_hol", "level_id": "L1", "label": "Hol", "label_raw": "HOL", "room_type": "hall",
              "polygon": [[0, 0], [3, 0], [3, 3], [0, 3]]},
             {"id": "r_oda", "level_id": "L1", "label": "Oda", "label_raw": None, "room_type": "hall",
              "polygon": [[3, 0], [4.4, 0], [4.4, 3], [3, 3]]},
             {"id": "r_oda_2", "level_id": "L1", "label": "Oda", "label_raw": None, "room_type": "hall",
              "polygon": [[6, 0], [12, 0], [12, 1.2], [6, 1.2]]},
             {"id": "r_bed", "level_id": "L1", "label": "Ebeveyn Y.Odası", "label_raw": "EBEVEYN Y.ODASI",
              "room_type": "bedroom", "polygon": [[0, 5], [4, 5], [4, 9], [0, 9]]},
             {"id": "r_soy", "level_id": "L1", "label": "Soyunma Odası", "label_raw": "SOYUNMA ODASI",
              "room_type": "other", "polygon": [[4, 5], [6, 5], [6, 9], [4, 9]]}]
    b = {"rooms": rooms, "openings": [
        {"id": "o1", "level_id": "L1", "type": "opening", "center": [3.0, 1.5], "width": 1.4},
        {"id": "d1", "level_id": "L1", "type": "door", "center": [4.0, 7.0], "width": 0.8}]}
    RN.name_faces(b)
    assert rooms[1]["label"] == "Hol" and rooms[1]["label_inferred"]["method"] == "open_neighbour"
    assert rooms[2]["label"] == "Koridor" and rooms[2]["label_role"] is True
    assert all(r["label"] != "Oda" for r in rooms)
    assert rooms[1]["label_raw"] is None and sense._label(rooms[1]) == ""
    assert rooms[4]["room_use"] == "dressing" and rooms[4]["dressing_of"] == "r_bed"


# --------------------------------------------------------------------------------------------------------------------
# R21: block typing
# --------------------------------------------------------------------------------------------------------------------

def test_r21_block_name_abbreviations_type_by_whole_tokens():
    from wenart.ingest.generic import symbols as SY
    for name, want in (("KLO", "toilet"), ("klo-01", "toilet"), ("KLOZET1", "toilet"), ("LAV_2", "washbasin"),
                       ("KÜVET", "bathtub"), ("kuv", "bathtub"), ("EVİYE", "sink_kitchen"), ("DUŞ TEKNE", "shower")):
        assert SY.keyword_type(name) == want, name
    for name in ("LAVANTA", "BLOCK_LAVAL", "KUVVET", "KLASOR", "199"):
        assert SY.abbreviation_type(name) is None, name


def test_r21_copies_of_one_block_typed_differently_take_the_strongest_majority():
    from wenart.furniture import infer as IF

    def piece(pid, ftype, method):
        return {"id": pid, "type": ftype, "type_method": method, "source": "from_documents", "level_id": "L0",
                "footprint": {"center": [0, 0], "size": [0.36, 0.52], "rotation_deg": 0},
                "evidence": [{"method": "vector", "entity": f"INSERT:{pid}/1", "block": "KLO"}]}
    pieces = [piece("a", "toilet", "block_name"), piece("b", "toilet", "block_name"), piece("c", "bidet", "ai_two_pass"),
              piece("d", "unknown", None)]
    got = IF._same_block_type({"furniture": pieces}, pieces[3])
    assert got and got["type"] == "toilet" and "majority" in got["reason"]


# --------------------------------------------------------------------------------------------------------------------
# R18: fixed equipment in its room's context
# --------------------------------------------------------------------------------------------------------------------

def test_r18_a_counter_run_along_a_bedroom_wall_is_a_wardrobe_and_a_kitchen_keeps_its_counter():
    from wenart.ingest import fixed_context as FXC
    rooms = [{"id": "r_bed", "label": "Yatak Odası", "label_raw": "YATAK ODASI", "room_type": "bedroom",
              "polygon": [[0, 0], [4, 0], [4, 4], [0, 4]]},
             {"id": "r_kit", "label": "Mutfak", "label_raw": "MUTFAK", "room_type": "kitchen",
              "polygon": [[4, 0], [8, 0], [8, 4], [4, 4]]}]

    def counter(pid, room, x, method="ai_two_pass"):
        return {"id": pid, "type": "kitchen_counter", "type_method": method, "source": "from_documents",
                "room_id": room, "footprint": {"center": [x, 0.3], "size": [2.4, 0.6], "rotation_deg": 0}}
    furn = [counter("f1", "r_bed", 2.0), counter("f2", "r_kit", 6.0), counter("f3", "r_bed", 2.0, "block_name")]
    b = {"rooms": rooms, "furniture": furn}
    recs = FXC.kitchen_context(b)
    assert [r["piece"] for r in recs] == ["f1"]
    assert (furn[0]["type"], furn[0]["drawn_type"]) == ("wardrobe", "kitchen_counter")
    assert furn[1]["type"] == "kitchen_counter" and furn[2]["type"] == "kitchen_counter"


def test_r18_a_drawn_tub_stays_a_tub_in_every_bathroom():
    from wenart.furniture import infer as IF
    rooms = [{"id": f"r{i}", "level_id": lv, "room_type": t} for i, (lv, t) in
             enumerate([("L1", "bathroom"), ("L1", "bedroom"), ("L1", "bedroom"), ("L0", "bathroom")])]

    def tub(pid, room, method):
        return {"id": pid, "type": "bathtub", "type_method": method, "source": "from_documents", "room_id": room,
                "footprint": {"center": [0, 0], "size": [1.7, 0.75], "rotation_deg": 0}, "front_deg": 0}
    furn = [tub("t1", "r0", "ai_two_pass"), tub("t2", "r3", "ai_two_pass")]
    IF.bath_or_shower({"rooms": rooms, "furniture": furn, "project": {}})
    assert [f["type"] for f in furn] == ["bathtub", "bathtub"]
    assert IF.tub_drawn({"type_method": "ai_two_pass"}) and not IF.tub_drawn({"type_method": "inferred"})
    furn = [tub("t1", "r0", "inferred"), tub("t2", "r3", "inferred")]
    IF.bath_or_shower({"rooms": rooms, "furniture": furn, "project": {}})
    assert [f["type"] for f in furn] == ["bathtub", "shower"]          # a box the code typed by size: UL200


# --------------------------------------------------------------------------------------------------------------------
# the check pod's queue: schedule words are no rooms; a door word between jambs is a door
# --------------------------------------------------------------------------------------------------------------------

def test_queue_a_room_schedules_words_are_a_note_for_argus():
    from wenart.audit import ledger as LG
    row = {"text": "SALON", "role": "schedule", "layer": "Z_yazı"}
    assert LG.classify_text(row) == "note"
    assert LG.classify_text(dict(row, role="room_label")) == "space_name"


def test_queue_a_door_word_without_a_size_is_door_evidence():
    from wenart.ingest.generic import core
    from wenart.ingest.generic.model import TextRun
    t = TextRun(id="T1", text="SÜRGÜ KAPI", box=(0.0, 0.0, 0.4, 0.1), height=0.1, evidence=[{"layer": "kapi"}])
    ev = core._door_evidence([t], [])
    assert len(ev) == 1 and ev[0][1] is None and ev[0][4]["door_word"] == "SÜRGÜ KAPI"
    t2 = TextRun(id="T2", text="KAPI GÖRÜNÜŞÜ VE DETAYLARI", box=(0.0, 0.0, 0.4, 0.1), height=0.1,
                 evidence=[{"layer": "kapi"}])
    assert core._door_evidence([t2], []) == []


# --------------------------------------------------------------------------------------------------------------------
# real projects (read once each)
# --------------------------------------------------------------------------------------------------------------------

def _converter() -> bool:
    from wenart.ingest import dwg
    return dwg.find_tool("dwg2dxf") is not None


@pytest.fixture(scope="module")
def reading(tmp_path_factory):
    cache: dict = {}

    def read(project: str) -> dict:
        if project not in cache:
            import json
            pdir = ROOT / "projects" / project
            if not pdir.is_dir() or not _converter():
                pytest.skip(f"{project}: no DWG or no converter")
            from wenart.reading_check import regress as R
            out = R.read_project(project, tmp_path_factory.mktemp(project))
            shutil.rmtree(out / "converted", ignore_errors=True)
            cache[project] = (json.loads((out / "building.json").read_text(encoding="utf-8")),
                              json.loads((out / "source_items.json").read_text(encoding="utf-8")))
        return cache[project]
    return read


def test_real15_glass_doors_reach_the_balconies_and_the_upper_terrace_label_is_not_built(reading):
    """28 Nov 2026 (weak test 31): no outdoor-space ids pinned (a refusal elsewhere renumbers them): every first-floor
    balcony is reached; the two 'CK3 260/240' glass doors open onto balconies."""
    b, items = reading("real15")
    spaces = [s for s in b["site"]["outdoor_spaces"]]
    balconies = [s for s in spaces if s["level_id"] == "L1" and s.get("kind") == "balcony"]
    assert len(balconies) >= 4 and all(s["doors"] for s in balconies)
    landed = {d for s in balconies for d in s["doors"]}
    glass = [o for o in b["openings"] if o.get("door_tags") == ["CK3 260/240"] and o["level_id"] == "L1"]
    assert len(glass) >= 2 and all(o["type"] == "door" and o.get("sill_height") is None and o["id"] in landed
                                   for o in glass)
    # weak test 5 / OPENINGS2-3 (round 5a2): the same block ASFWFGWG on the ground floor (32 leaves on KAPI): 2.60 m
    # sliding glass doors, never French windows
    for x in (11.93, 16.52):
        o = next(o for o in b["openings"] if o["level_id"] == "L0" and abs(float(o["center"][0]) - x) < 0.1
                 and abs(float(o["center"][1]) - 0.15) < 0.1)
        assert (o["type"], o["width"], o.get("sill_height")) == ("door", 2.6, None), o["id"]
        assert any(e.get("block") == "ASFWFGWG" and e["block_roles"]["door"] > e["block_roles"]["window"]
                   for e in o["evidence"] if e.get("block_roles"))
    # weak test 13 / WET2-4: the 1.5 x 1.5 m cell with 'E.ŞOFBEN' and its drawn tray is a 'Duş' with its shower
    cell = next(r for r in b["rooms"] if r["level_id"] == "L0" and any(
        "E.ŞOFBEN" in n or "Teknik Hacim" in n for n in r.get("notes") or []))
    assert (cell["label"], cell["room_type"], cell["label_role"], cell["label_placeholder"]) == \
        ("Duş", "bathroom", True, "Oda")
    assert [f["type"] for f in b["furniture"] if f.get("room_id") == cell["id"] and f.get("build") is not False] == \
        ["shower"]
    assert not any(s["level_id"] == "L1" and s.get("kind") == "terrace" for s in spaces)
    teras = next(a for a in b["site"]["areas"] if a.get("level_id") == "L1" and a.get("label") == "TERAS")
    assert teras["space"]["built"] is False and "seen from above" in teras["space"]["reason"]
    assert any(x.get("area_id") == teras.get("id") for x in b["site"].get("outdoor_spaces_refused") or [])
    assert b["status"] == "ok" or not any(w.startswith("schema") for w in b["warnings"])
    sched = [t for t in items["texts"] if t["text"] in ("SALON", "O. ODASI") and t["pos"][0] > 21]
    assert sched and all(t["role"] == "schedule" for t in sched)


def test_real17_french_windows_the_building_entrance_and_no_kitchen_door_into_the_air(reading):
    """ENTRANCES-5 / GENERAL-4 (28 Nov 2026): the SW corner balconies of L1 / L2 (a rectangle off its stated area)
    are built with their finding, so the kitchen doors land on them."""
    b, _items = reading("real17")
    fr = [o for o in b["openings"] if o["level_id"] == "L1" and o.get("type") == "window"
          and abs(float(o["center"][0]) - 5.29) < 0.1 and float(o["width"]) > 1.7]
    assert len(fr) == 2 and all(o["sill_height"] == 0.0 and abs(o["height"] - 2.1) < 1e-6 for o in fr)
    main = [e["door_id"] for e in b["site"]["entrances"] if e.get("main")]
    assert main == ["d_L0_001"]
    d = next(o for o in b["openings"] if o["id"] == "d_L0_001")
    assert d["entrance_word"]["text"].upper().startswith("B") and abs(float(d["width"]) - 1.5) < 1e-6
    for lid in ("L1", "L2"):
        corner = [s for s in b["site"]["outdoor_spaces"] if s["level_id"] == lid and s.get("finding")
                  and "stated 3.78" in s["finding"]["reason"]]
        assert corner and all(s["doors"] for s in corner), lid


def test_real06_the_east_porch_is_open_air_and_its_door_the_main_entrance(reading):
    """Weak tests 14 / 21: the porch carries ``label_role`` and gets no indoor furniture program."""
    from wenart.furniture import program as PR
    b, _items = reading("real06")
    porch = next(r for r in b["rooms"] if r["level_id"] == "L0" and r.get("room_type") == "porch")
    mouth = next(o for o in b["openings"] if (o.get("type_inferred") or {}).get("method") == "open_porch")
    assert mouth["type"] == "opening" and porch["label"] == "Giriş" and porch["label_role"] is True
    main = next(e for e in b["site"]["entrances"] if e.get("main"))
    door = next(o for o in b["openings"] if o["id"] == main["door_id"])
    assert door["door_tags"] == ["K3-100/210"] and abs(float(door["width"]) - 1.0) < 1e-6
    assert sum(1 for e in b["site"]["entrances"] if e.get("main")) == 1
    assert not any(r.get("label") == "Oda" and not r.get("label_raw") for r in b["rooms"])
    assert not PR.room_program(b, porch["id"])["groups"]


def test_real07_the_wide_passage_into_the_vestibule_is_no_entrance_door(reading):
    """Weak test 13 / ENTRANCES-1: o_L0_011 (a 2.31 m gap between the hall and the vestibule, the ground mark +0.50
    2.26 m out at its floor's level; truth: an open passage) never becomes a door."""
    b, _items = reading("real07")
    o = next(o for o in b["openings"] if o["id"] == "o_L0_011")
    assert o["type"] != "door"
    assert not any(e["door_id"] == "o_L0_011" for e in b["site"]["entrances"])


# ====================================================================================================================
# 28 Nov 2026: the round 5a fix-up (the independent review's findings; every case its own synthetic test)
# ====================================================================================================================

def _ex():
    class _E:
        notes: list = []
    e = _E()
    e.notes = []
    return e


def _trun(text, x, y, layer="KAPI", tid="t"):
    from wenart.ingest.generic.model import TextRun
    return TextRun(id=tid, text=text, box=(x - 0.2, y - 0.05, x + 0.2, y + 0.05), height=0.1,
                   evidence=[{"layer": layer, "entity": tid}])


def _op(kind, x, w, y=0.0, rot=0.0, **kw):
    import math
    from wenart.ingest.model import OpeningItem
    r = math.radians(rot)
    return OpeningItem(kind=kind, width=w, center=(x, y), rotation_deg=rot,
                       box=[x - w / 2 * math.cos(r), y - 0.1, x + w / 2 * math.cos(r), y + 0.1],
                       entity=f"{kind}{x}", evidence=kw.pop("evidence", {"method": "vector"}), **kw)


def test_fixup_tags1_real14s_tag_mix_binds_each_tag_to_its_own_door_with_the_type_number_convention():
    """TAGS-1 (real14's POZ layer: 'K290/210', 'K180/210', 'K280/240', 'P150/50' beside 'K2100/210', 'P3130/150'):
    the binding reads K2 + 90, K1 + 80, K2 + 80; no gap becomes a 1.80 or 2.90 m door; a 3-digit glued tag never sets a
    width alone."""
    from wenart.ingest import core_rules as CR
    from wenart.ingest import tag_binding as TBN
    from wenart.reading_check import crossdoc as XD
    b = _box_building(lid="L1", z=3.0, order=1)
    b["walls"].append(_wall("w_i", (3.0, 0.0), (3.0, 5.0), lid="L1"))

    def door(oid, wall, c, w):
        return {"id": oid, "level_id": "L1", "type": "door", "wall_id": wall, "center": list(c), "width": w,
                "height": 2.1, "assumed": ["height"], "evidence": [{"file": "x"}]}
    b["openings"] = [door("d1", "w_i", (3.0, 1.0), 0.90), door("d2", "w_i", (3.0, 3.0), 0.80),
                     door("d3", "w_n", (1.5, 5.0), 0.80), _win("w1", "w_s", (1.5, 0.0), 1.30),
                     {"id": "o1", "level_id": "L1", "type": "opening", "wall_id": "w_s", "center": [4.5, 0.0],
                      "width": 0.25, "evidence": [{"file": "x"}]}]
    texts = [{"text": "K290/210", "x": 3.3, "y": 1.0, "layer": "POZ", "entity": "T1"},
             {"text": "K180/210", "x": 3.3, "y": 3.0, "layer": "POZ", "entity": "T2"},
             {"text": "K280/240", "x": 1.5, "y": 5.3, "layer": "POZ", "entity": "T3"},
             {"text": "P3130/150", "x": 1.5, "y": -0.3, "layer": "POZ", "entity": "T4"},
             {"text": "K180/210", "x": 4.5, "y": -0.3, "layer": "POZ", "entity": "T5"},
             {"text": "K2100/210", "x": 30.0, "y": 30.0, "layer": "POZ", "entity": "T6"}]
    recs = TBN.bind(b, {"L1": texts})
    ops = {o["id"]: o for o in b["openings"]}
    assert [ops[k]["width"] for k in ("d1", "d2", "d3", "w1", "o1")] == [0.9, 0.8, 0.8, 1.3, 0.25]
    assert ops["d1"]["door_tags"] == ["K290/210"] and ops["d2"]["door_tags"] == ["K180/210"]
    assert ops["d3"]["door_tags"] == ["K280/240"] and ops["d3"]["height"] == 2.4
    assert ops["w1"]["height"] == 1.5 and ops["o1"]["type"] == "opening"
    assert sum(1 for r in recs if r.get("finding")) == 1                        # o1: 'read gap kept', nothing else
    # without the drawing's 4-digit proof the glued tag reads both ways and the opening's width chooses
    b2 = _box_building(lid="L1", z=3.0, order=1)
    b2["walls"].append(_wall("w_i", (3.0, 0.0), (3.0, 5.0), lid="L1"))
    b2["openings"] = [door("d1", "w_i", (3.0, 1.0), 0.90)]
    TBN.bind(b2, {"L1": texts[:1]})
    assert b2["openings"][0]["width"] == 0.9 and b2["openings"][0]["door_tags"] == ["K290/210"]
    # own_door_tags and RC11 accept either reading
    b3 = {"openings": [door("d9", "w_i", (3.0, 1.0), 0.90)]}
    assert CR.own_door_tags(b3, {"L1": texts[:1]})[0]["opening"] == "d9"
    tags = XD.size_tags([dict(texts[0], x=3.3, y=1.0)])
    walls = [{"id": "w_i", "start": [3.0, 0.0], "end": [3.0, 5.0], "thickness": 0.2}]
    assert XD.rc11("L1", tags, walls, [dict(b3["openings"][0])]) == []


def test_fixup_tags1_the_reader_makes_no_wide_door_of_a_glued_tag_by_a_narrow_or_a_wide_gap():
    """TAGS-1 / GENERAL-2: real14's 'K180/210' by a 0.25 m and a 1.55 m gap gave 1.80 m doors (33 of them): a
    glued tag the page does not decide takes a gap only when a reading agrees with it."""
    from wenart.ingest.generic import core as GC
    ops = [_op("opening", 1.0, 0.25), _op("opening", 4.0, 1.55)]
    texts = [_trun("K180/210", 1.0, 0.3, "POZ", "t1"), _trun("K180/210", 4.0, 0.3, "POZ", "t2")]
    out = GC._door_tags(_ex(), "L1", [], ops, texts, 1.0)
    assert out is None or all(o.kind != "door" or o.width < 1.0 for o in out)
    # a 0.80 m gap takes the K1 + 80 reading
    out = GC._door_tags(_ex(), "L1", [], [_op("opening", 1.0, 0.80)], [_trun("K180/210", 1.0, 0.3, "POZ", "t1")], 1.0)
    assert out is not None and out[0].kind == "door" and abs(out[0].width - 0.8) < 1e-9


def test_fixup_general2_a_door_coded_tag_on_a_text_layer_never_turns_a_drawn_window_into_a_door():
    """GENERAL-2 (the swiss-b1128 bench fall: 'K:85/210' on the text layer '03_Yazı' made the drawn 0.80 m window
    beside its door a door): off a door layer the code decides the kind, not the layer's authority."""
    from wenart.ingest.generic import core as GC
    win = _op("window", 1.0, 0.80, evidence={"method": "vector", "layer": "PENCERE"})
    out = GC._door_tags(_ex(), "L0", [], [win], [_trun("K:85/210", 1.3, 0.3, "03_Yazı", "t1")], 1.0)
    assert out is None or out[0].kind == "window"
    # on a door layer the door-high tag may still take a window of about its width (real16's shower doors)
    out = GC._door_tags(_ex(), "L0", [], [win], [_trun("85/210", 1.3, 0.3, "KAPI", "t1")], 1.0)
    assert out is not None and out[0].kind == "door"


def test_fixup_tags3_a_door_read_narrower_than_its_tag_keeps_it_against_a_window_of_the_tags_width():
    """TAGS-3: the nearest opening first; the width only breaks a near tie; a drawn window stays a window."""
    from wenart.ingest import tag_binding as TBN
    b = _box_building(lid="L1", z=3.0, order=1)
    b["site"]["outdoor_spaces"] = [{"id": "os_b", "level_id": "L1", "kind": "balcony",
                                   "polygon": [[0, -1.5], [6, -1.5], [6, -0.1], [0, -0.1]]}]
    d = {"id": "d_balk", "level_id": "L1", "type": "door", "wall_id": "w_s", "center": [2.0, 0.0], "width": 0.72,
         "height": 2.1, "assumed": ["height"], "evidence": [{"file": "x"}]}
    w = dict(_win("w_kit", "w_s", (3.05, 0.0), 0.90), evidence=[{"file": "x", "layer": "PENCERE",
                                                                   "entity": "INSERT:PENC", "method": "vector"}])
    b["openings"] = [d, w]
    TBN.bind(b, {"L1": [{"text": "K1 90/210", "x": 2.0, "y": -0.3, "entity": "T1", "layer": "yazi"}]})
    assert w["type"] == "window" and "size_tag" not in w
    assert d.get("size_tag", {}).get("text") == "K1 90/210"


def test_fixup_tags4_a_second_leaf_never_widens_a_door_across_a_wall_that_meets_its_wall():
    from wenart.ingest import tag_binding as TBN
    b = _box_building(lid="L0", z=0.0, order=0)
    b["walls"].append(_wall("w_p", (3.0, 0.0), (3.0, 3.0), lid="L0"))                   # a partition meeting w_s at 3.0
    d = {"id": "d1", "level_id": "L0", "type": "door", "wall_id": "w_s", "center": [2.35, 0.0], "width": 0.8,
         "height": 2.1, "operation": "swing", "evidence": [{"file": "x", "method": "vector"}]}
    b["openings"] = [d]
    b["symbols"] = [{"id": "sy_bath", "kind": "door_arc", "level_id": "L0",
                     "footprint": {"center": [3.1, 0.3], "size": [0.6, 0.1]}, "evidence": [{"entity": "ARC:A2"}]}]
    TBN.bind(b, {"L0": [{"text": "150/210", "x": 2.35, "y": 0.3, "entity": "T1", "layer": "kapi"}]})
    assert d["width"] == 0.8 and d.get("operation") == "swing"


def test_fixup_tags5_one_tag_one_product_never_makes_an_upper_french_window_a_door_into_the_air():
    """TAGS-5 / GENERAL-6: on an upper storey the window onto the balcony becomes a door, the one over the drop stays a
    French window; the copied operation names its source (TAGS-8)."""
    from wenart.ingest import tag_binding as TBN
    b = _box_building(lid="L2", z=6.0, order=2)
    b["site"]["outdoor_spaces"] = [{"id": "os_b", "level_id": "L2", "kind": "balcony",
                                   "polygon": [[0, -1.5], [6, -1.5], [6, -0.1], [0, -0.1]]}]
    b["openings"] = [_win("w_balc", "w_s", (3.0, 0.0), 2.6, "L2"), _win("w_east", "w_e", (6.0, 2.5), 2.6, "L2")]
    texts = [{"text": "CK3 260/240", "x": 3.0, "y": -0.3, "entity": "T1", "layer": "pencere"},
             {"text": "CK3 260/240", "x": 6.3, "y": 2.5, "entity": "T2", "layer": "pencere"}]
    TBN.bind(b, {"L2": texts})
    ops = {o["id"]: o for o in b["openings"]}
    assert ops["w_balc"]["type"] == "door" and ops["w_east"]["type"] == "window"
    assert ops["w_east"]["french_window"] and ops["w_east"]["sill_height"] == 0.0
    assert ops["w_balc"]["operation_source"] in ("assumed", "size_tag")
    if ops["w_balc"]["operation_source"] == "size_tag":
        assert ops["w_balc"].get("operation") in ("sliding", "folding")


def test_fixup_tags6_and_7_a_window_tag_on_a_gap_is_a_window_at_its_sill_and_the_head_rule_sets_the_sill():
    from wenart.ingest import tag_binding as TBN
    b = _box_building()
    b["openings"] = [{"id": "o1", "level_id": "L1", "type": "opening", "wall_id": "w_s", "center": [2.0, 0.0],
                      "width": 1.18, "evidence": [{"file": "x"}]}, _win("w2", "w_n", (3.0, 5.0), 1.5)]
    TBN.bind(b, {"L1": [{"text": "P1 120/150", "x": 2.0, "y": -0.3, "entity": "T1", "layer": "yazi"},
                        {"text": "150/150", "x": 3.0, "y": 5.3, "entity": "T2", "layer": "yazi"}]})
    ops = {o["id"]: o for o in b["openings"]}
    assert ops["o1"]["type"] == "window" and abs(ops["o1"]["sill_height"] - 0.7) < 1e-9 and ops["o1"]["height"] == 1.5
    assert ops["o1"]["drawn_type"] == "opening" and ops["o1"]["adjusted_by_ai"]["rule"] == "size_tag_gap_window"
    assert abs(ops["w2"]["sill_height"] - 0.7) < 1e-9 and "sill_height" not in ops["w2"]["assumed"]   # head at 2.20


def test_fixup_general11_pieces_merge_only_along_one_wall_run_and_stay_inside_it():
    """GENERAL-11: pieces on walls that are not one run (a gap between them, another line) are never one window; on
    a run of collinear walls joined end to end they are, seated on the run's wall that holds the middle."""
    from wenart.ingest import tag_binding as TBN
    from wenart.ingest import tag_grammar as TG
    walls = {"w_a": _wall("w_a", (0, 0), (2.6, 0)), "w_b": _wall("w_b", (2.7, 0), (6, 0))}      # 0.10 m apart
    ops = [_win("o1", "w_a", (2.2, 0.0), 0.8), _win("o2", "w_b", (3.1, 0.0), 0.8)]
    assert TBN.merge_pieces(ops, walls, TG.parse("170/150"), (2.65, -0.3)) is None
    walls = {"w_a": _wall("w_a", (0, 0), (2.6, 0)), "w_b": _wall("w_b", (2.6, 0), (6, 0))}
    ops = [_win("o1", "w_a", (2.2, 0.0), 0.8), _win("o2", "w_b", (3.05, 0.0), 0.8)]
    got = TBN.merge_pieces(ops, walls, TG.parse("165/150"), (2.6, -0.3))
    assert got is not None and got[1] == [ops[1]]
    b = {"walls": [dict(w, level_id="L1") for w in walls.values()], "openings": list(ops)}
    TBN._merge(b, got[0], got[1], walls["w_a"], TG.parse("165/150"), "test")
    assert b["openings"][0]["wall_id"] == "w_b" and abs(b["openings"][0]["width"] - 1.65) < 1e-6
    walls = {"w_a": _wall("w_a", (0, 0), (2.6, 0)), "w_c": _wall("w_c", (2.6, 0.31), (6, 0.31))}   # another line
    ops = [_win("o1", "w_a", (2.2, 0.0), 0.8), _win("o2", "w_c", (3.05, 0.31), 0.8)]
    assert TBN.merge_pieces(ops, walls, TG.parse("165/150"), (2.6, -0.3)) is None


def test_fixup_r08_steps_in_front_of_the_gap_count_garden_steps_beside_it_and_flush_or_walled_marks_do_not():
    """ENTRANCES-1 / -7 / GENERAL-3: a mark counts in front of the gap, at least a step under the floor, with no wall
    between; steps count when their run overlaps the band in front of the gap (the gap faces east at x 8.5)."""
    from shapely.geometry import box as sbox
    from wenart.ingest import porches as PCH

    def labelled(marks=True):
        b = _porch_building()
        b["rooms"][1]["label_raw"] = "SALON"            # a labelled room behind: an entrance door, never a porch
        if not marks:
            b["level_marks"] = []
        return b, b["openings"][0]
    b, gap = labelled(False)
    assert PCH.open_porches(b, {"L0": [{"polygon": sbox(8.8, 12.6, 10.0, 13.6)}]}) == []     # garden steps beside
    b, gap = labelled(False)
    got = PCH.open_porches(b, {"L0": [{"polygon": sbox(8.8, 9.9, 10.2, 10.7)}]})
    assert got and got[0].get("door") == gap["id"] and gap["type"] == "door"
    b, gap = labelled()
    b["level_marks"][0]["z"] = 0.45                      # 5 cm under the floor: flush, no step
    assert PCH.open_porches(b, {}) == []
    b, gap = labelled()
    b["walls"].append(_wall("w_par", (9.0, 8.0), (9.0, 12.0), lid="L0"))    # a parapet between the gap and the mark
    assert PCH.open_porches(b, {}) == []
    b, gap = labelled()
    b["level_marks"][0]["point"] = [9.5, 13.5]          # 3.2 m along the facade: not in front of the gap
    assert PCH.open_porches(b, {}) == []


def test_fixup_r08_a_wc_or_a_furnished_recess_is_never_a_porch_and_a_drawn_main_entrance_is_kept():
    """ENTRANCES-2: a typed WC, a room with fixtures, or a copied label are no porch (a WC gets no entrance door
    either); a porch's door never takes the main entrance from a drawn door."""
    from wenart.ingest import porches as PCH
    b = _porch_building()
    b["rooms"][1]["room_type"] = "wc"
    assert PCH.open_porches(b, {}) == []
    b = _porch_building()
    b["furniture"] = [{"id": "f1", "type": "toilet", "room_id": "r_oda", "source": "from_documents"}]
    assert not any(r.get("porch") for r in PCH.open_porches(b, {}))
    b = _porch_building()
    b["rooms"][1]["label_inferred"] = {"method": "mirror", "of": "r_x"}
    assert not any(r.get("porch") for r in PCH.open_porches(b, {}))
    b = _porch_building()
    b["openings"].append({"id": "d_front", "level_id": "L0", "type": "door", "wall_id": "w_w", "center": [3.0, 10.0],
                          "width": 1.0, "height": 2.1, "entrance_of": "building",
                          "entrance_word": {"text": "BİNA GİRİŞİ"},
                          "evidence": [{"file": "x", "method": "vector", "entity": "ARC:7,LINE:8"}]})
    b["site"]["entrances"] = [{"door_id": "d_front", "level_id": "L0", "room_id": "r_antre", "main": True,
                               "width": 1.0, "outward": [-1.0, 0.0]}]
    recs = PCH.open_porches(b, {})
    assert any(r.get("porch") for r in recs)
    main = [e["door_id"] for e in b["site"]["entrances"] if e.get("main")]
    assert main == ["d_front"]                                   # the main entrance the documents name stays
    assert b["rooms"][1]["label_role"] is True                                  # ROOMS-3: a role name


def test_fixup_r08_a_corner_porch_with_two_mouths_is_one_porch_whatever_the_order():
    """ENTRANCES-10: the evidence of every gap first, then each room decides once."""
    from wenart.ingest import porches as PCH
    for order in (0, 1):
        b = _porch_building()
        south = {"id": "o_south", "level_id": "L0", "type": "opening", "drawn_type": "opening", "wall_id": "w_ps",
                 "center": [7.8, 9.25], "width": 0.9, "evidence": [{"file": "x"}]}
        walls = {w["id"]: w for w in b["walls"]}
        walls["w_s"]["end"] = [7.125, 7.9]                 # the corner south of the recess is outside
        walls["w_e"]["start"] = [8.5, 9.25]
        b["level_marks"].append({"id": "lm_s", "level_id": "L0", "kind": "ground_finished", "z": 0.0, "raw": "±0,00",
                                 "point": [7.8, 8.4]})
        b["openings"] = ([south] + b["openings"]) if order else (b["openings"] + [south])
        PCH.open_porches(b, {})
        ops = {o["id"]: o for o in b["openings"]}
        assert b["rooms"][1]["room_type"] == "porch", order
        assert ops["o_gap"]["type"] == "opening" and ops["o_south"]["type"] == "opening", order


def test_fixup_r08_an_upper_storey_of_a_hillside_house_gets_no_porch():
    """ENTRANCES-8: open entrances only on the entrance level."""
    from wenart.ingest import porches as PCH
    b = _porch_building()
    for lv in b["levels"]:
        lv["order"] = 1
    b["levels"].insert(0, {"id": "Lm1", "elevation": -2.6, "order": 0})
    b["site"].setdefault("ground", {})["levels"] = [{"z": {"value": -2.6}}, {"z": {"value": 0.0}}]
    assert PCH.entrance_levels(b) == {"Lm1"}
    assert PCH.open_porches(b, {}) == []


def test_fixup_r08_vehicle_service_and_garden_words_never_name_the_main_entrance_a_plain_giris_does():
    """ENTRANCES-4 / GENERAL-9: 'OTOPARK / ARAÇ / SERVİS / BAHÇE GİRİŞİ' are secondary entrances; a garage door is
    never main (C0045); a bare 'GİRİŞ' names the main entrance."""
    from wenart.ingest import porches as PCH
    for word, main in (("OTOPARK GİRİŞİ", False), ("ARAÇ GİRİŞİ", False), ("SERVİS GİRİŞİ", False),
                       ("BAHÇE GİRİŞİ", False), ("GİRİŞ", True)):
        assert (PCH._word_kind(word) in ("building", "entrance")) is main, word
    b = _box_building(lid="L0", z=0.0, order=0)
    b["rooms"][0].update(room_type="garage", label="Garaj", label_raw="GARAJ")
    d1 = {"id": "d_gar", "level_id": "L0", "type": "door", "wall_id": "w_e", "center": [6.0, 3.0], "width": 2.5,
          "height": 2.2, "evidence": [{"file": "x"}]}
    b["openings"] = [d1]
    b["site"]["entrances"] = [{"door_id": "d_gar", "main": False, "level_id": "L0", "room_id": "r1",
                               "solution": "drive"}]
    recs = PCH.entrance_words(b, {"L0": [{"text": "GİRİŞ", "x": 7.3, "y": 3.05, "entity": "T1"}]})
    assert not b["site"]["entrances"][0].get("main") and recs[0].get("not_main")


def test_fixup_r18_a_kitchen_run_with_its_sink_is_a_kitchen_and_a_retype_clears_the_zone():
    """FIX-1 / FIX-2 / FIX-3 / FIX-4 / GENERAL-8: a counter run with a sink or hob is a kitchen (an unlabelled 'hall'
    by its doors too); a bedroom's lone counter becomes a wardrobe, its kitchen zone goes, the earlier label is merged,
    and other kitchen kit there is not built."""
    from wenart.ingest import fixed_context as FXC
    from wenart.ingest.generic import reading as RDG
    poly = [[0, 0], [4, 0], [4, 4], [0, 4]]

    def piece(pid, ftype, room, x, size=(2.4, 0.6), method="ai_two_pass", **kw):
        return dict({"id": pid, "type": ftype, "type_method": method, "source": "from_documents", "room_id": room,
                     "footprint": {"center": [x, 0.3], "size": list(size), "rotation_deg": 0}}, **kw)
    rooms = [{"id": "r_hall", "label": "Oda", "label_raw": None, "room_type": "hall", "polygon": poly},
             {"id": "r_hol", "label": "Hol", "label_raw": "HOL", "room_type": "hall",
              "polygon": [[10, 0], [14, 0], [14, 4], [10, 4]]},
             {"id": "r_bed", "label": "Yatak Odası", "label_raw": "YATAK ODASI", "room_type": "bedroom",
              "polygon": [[20, 0], [24, 0], [24, 4], [20, 4]],
              "zones": [{"zone_id": "r_bed_kitchen", "kind": "kitchen", "piece_ids": ["f_c3", "f_h3"],
                         "evidence": [{"rule": RDG.ZONE_RULE}]}]}]
    furn = [piece("f_c1", "kitchen_counter", "r_hall", 2.0), piece("f_s1", "sink_kitchen", "r_hall", 2.0, (0.6, 0.5)),
            piece("f_c2", "kitchen_counter", "r_hol", 12.0), piece("f_s2", "stove", "r_hol", 12.5, (0.6, 0.6),
                                                                   "block_name"),
            piece("f_c3", "kitchen_counter", "r_bed", 22.0, adjusted_by_ai={"by": "code", "rule": "product_size",
                                                                           "reason": "snapped"}),
            piece("f_h3", "hood", "r_bed", 23.0, (0.6, 0.5))]
    b = {"rooms": rooms, "furniture": furn}
    recs = FXC.kitchen_context(b)
    by = {f["id"]: f for f in furn}
    assert by["f_c1"]["type"] == "kitchen_counter" and by["f_c2"]["type"] == "kitchen_counter"
    assert by["f_c3"]["type"] == "wardrobe" and by["f_c3"]["type_method"] == "inferred"
    assert by["f_c3"]["adjusted_by_ai"]["rules"] == ["product_size", "kitchen_context"]
    assert any(e.get("rule") == "kitchen_context" for e in by["f_c3"]["evidence"])
    # 28 Nov 2026 (round 5a2, FIX2-1): the other kitchen kit is re-typed within the room's types, never left out
    assert by["f_h3"]["type"] not in FXC.KITCHEN_KIT and by["f_h3"].get("build") is not False
    assert by["f_h3"]["drawn_type"] == "hood" and by["f_h3"]["type_method"] == "inferred"
    assert rooms[2]["zones"] == [] and any(r.get("zone") == "r_bed_kitchen" for r in recs)
    assert FXC.KITCHEN_WORD_RE.search("aksam mutfagi") and FXC.KITCHEN_WORD_RE.search("mutf.")


def test_fixup_block1_a_counter_block_with_a_sink_word_stays_a_counter():
    from wenart.ingest.generic import symbols as SY
    assert SY.keyword_type("TEZGAH EVIYE") == SY.keyword_type("TEZGAH")
    assert SY.keyword_type("KLO-01") == "toilet"


def test_fixup_block2_derived_copies_are_no_votes_and_a_zone_label_counts_like_a_name():
    from wenart.furniture import infer as IF

    def piece(pid, t, m):
        return {"id": pid, "type": t, "type_method": m, "source": "from_documents", "block": "BLK_X",
                "footprint": {"center": [0, 0], "size": [0.6, 0.5], "rotation_deg": 0}, "evidence": []}
    pieces = [piece("a", "washbasin", "rule"), piece("b", "washbasin", "level"), piece("c", "washbasin", "twin"),
              piece("d", "sink_kitchen", "ai_two_pass"), piece("e", "unknown", None)]
    got = IF._same_block_type({"furniture": pieces}, pieces[4])
    assert got is None                        # one rule against one AI answer: the copies of 'a' are no votes
    pieces[3]["type_method"] = "zone_label"
    got = IF._same_block_type({"furniture": pieces}, pieces[4])
    assert got and got["type"] == "sink_kitchen"


def test_fixup_tub1_a_storeys_copy_of_a_size_typed_tub_is_typed_like_its_source():
    from wenart.furniture import infer as IF
    src = {"id": "t0", "type": "bathtub", "type_method": "inferred", "evidence": []}
    cp = {"id": "t1", "type": "bathtub", "type_method": "level", "evidence": [{"source_id": "t0"}]}
    b = {"furniture": [src, cp]}
    assert not IF.tub_drawn(cp, b)
    src["type_method"] = "ai_two_pass"
    assert IF.tub_drawn(cp, b) and IF.tub_drawn({"drain": True}) and IF.tub_drawn(
        {"evidence": [{"method": "vector", "entity": "LINE:1,CIRCLE:2"}]})


def test_fixup_r28_role_names_are_no_labels_for_every_consumer_and_keep_the_furnishing():
    """ROOMS-1 / -2 / -4 / -5: a bathroom open to a hall keeps its role name; plan-vs-model, the critic's and the
    architect's facts read no label; the score and the furniture program read the placeholder as before."""
    from wenart.furniture import program as PR
    from wenart.ingest import room_names as RN
    from wenart.reading_check import truth as TR
    rooms = [{"id": "r_hol", "level_id": "L1", "label": "Hol", "label_raw": "HOL", "room_type": "hall",
              "polygon": [[0, 0], [3, 0], [3, 3], [0, 3]]},
             {"id": "r_ba", "level_id": "L1", "label": "Oda", "label_raw": None, "room_type": "bathroom",
              "polygon": [[3, 0], [5, 0], [5, 3], [3, 3]]},
             {"id": "r_big", "level_id": "L1", "label": "Oda", "label_raw": None, "room_type": "other",
              "polygon": [[10, 0], [13, 0], [13, 3], [10, 3]]}]
    b = {"rooms": rooms, "openings": [{"id": "g", "level_id": "L1", "type": "opening", "center": [3.0, 1.5],
                                       "width": 0.9}], "furniture": []}
    RN.name_faces(b)
    assert rooms[1]["label"] == "Banyo" and rooms[1]["label_inferred"]["method"] == "role"      # never 'Hol'
    assert RN.label_of(rooms[2]) == "" and RN.reader_label(rooms[2]) == "Oda"
    assert TR._room(rooms[2], "read")["label"] == "Oda"
    assert PR.room_kind(b, rooms[2]) == "bedroom"                       # 9 m² 'Oda' as before R28 (ROOMS-4)
    assert not RN.DRESSING_RE.search("walk-in shower") and RN.DRESSING_RE.search("walk-in closet")
    assert not RN.DRESSING_RE.search("vestiyer")


def test_fixup_a_porch_is_open_air_in_every_consumer():
    from wenart.blender import render, shell
    from wenart.furniture import program as PR
    from wenart.reading_check import critic_checks as CC
    from wenart.reading_check import structure as ST
    assert render.open_air("porch") and "porch" in shell.OUTDOOR_ROOM_TYPES
    assert "porch" in CC.OPEN_AIR_TYPES and "porch" in ST.OPEN_AIR_TYPES
    room = {"id": "r_p", "level_id": "L0", "label": "Giriş", "label_role": True, "room_type": "porch",
            "polygon": [[0, 0], [2, 0], [2, 1.5], [0, 1.5]]}
    prog = PR.room_program({"rooms": [room], "furniture": [], "openings": []}, "r_p")
    assert not prog["groups"] and "porch" in prog["reason"]


def test_fixup_queue_a_door_word_between_two_jambs_opens_the_cut_span():
    """Weak test 25: the door word's branch of ``doors_in_cut_spans`` (a door between jamb lines across the wall)."""
    from wenart.ingest.generic import core as GC
    from wenart.ingest.generic.model import Stroke
    from wenart.ingest.model import WallItem
    wall = WallItem(start=(0.0, 0.0), end=(6.0, 0.0), thickness=0.2, box=[0, -0.1, 6, 0.1], entity="w", evidence={})
    jambs = [Stroke(id="j1", kind="line", layer="DUVAR", pts=[(2.0, -0.1), (2.0, 0.1)]),
             Stroke(id="j2", kind="line", layer="DUVAR", pts=[(2.8, -0.1), (2.8, 0.1)])]
    out = GC.doors_in_cut_spans([wall], [], jambs, [_trun("SÜRGÜ KAPI", 2.4, 0.35, "YAZI", "t1")], 1.0)
    assert out is not None and len(out) == 1 and abs(out[0].width - 0.8) < 1e-6 and out[0].kind == "door"


def test_fixup_queue_schedule_texts_get_the_schedule_role_from_their_layout():
    """Weak test 22: the texts of a room schedule the reading found keep the role ``schedule`` in the inventory, without
    the real15 reading."""
    from types import SimpleNamespace as NS
    from wenart.ingest import source_items as SI

    def run(tid, text):
        return NS(text=text, entity=tid, evidence={"layer": "Z_yazı"}, box=[0, 0, 1, 0.2], start=(0, 0), height=0.2,
                  rotation_deg=0.0, role="label")
    ex = NS(report={"schedules": [{"run_ids": ["T1", "T2"]}]}, texts=[run("T1", "SALON"), run("T2", "O. ODASI"),
                                                                      run("T3", "MUTFAK")], labels=[])
    rows = {r["id"]: r["role"] for r in SI.text_rows(ex, "p1", None)}
    assert rows == {"T1": "schedule", "T2": "schedule", "T3": "label"}


def test_fixup_r16_only_a_drawn_door_that_lands_on_no_other_drawn_space_keeps_an_upper_rectangle():
    """real15's L1 'TERAS' rectangle: its gap o_L1_006 is the drawn balcony's (ENTRANCES-5 narrowed: a gap or another
    space's door is no landing door of the rectangle)."""
    from wenart.ingest import outdoor_checks as OC
    rect = [[0.0, -6.0], [10.0, -6.0], [10.0, -0.1], [0.0, -0.1]]
    b = {"openings": [{"id": "g1", "level_id": "L1", "type": "opening", "center": [2.0, 0.0], "width": 0.9},
                      {"id": "d2", "level_id": "L1", "type": "door", "center": [5.0, 0.0], "width": 0.9},
                      {"id": "d3", "level_id": "L1", "type": "door", "center": [8.0, 0.0], "width": 0.9}]}
    other = {"id": "sa_b", "level_id": "L1", "label": "BALKON",
             "outline_inferred": {"polygon": [[4.0, -1.2], [6.0, -1.2], [6.0, -0.1], [4.0, -0.1]]}}
    area = {"id": "sa_t", "level_id": "L1", "label": "TERAS"}
    assert OC.landing_doors(b, area, "L1", rect, ["g1"], [area, other]) == ["d3"]


def test_fixup_r09_a_drawn_garage_bay_at_grade_is_its_door_a_drawn_living_room_window_stays_a_window():
    """R09 decision with the room's use: real15's two garage bay windows (window layer) merged by 'CK3 350/220' are the
    garage's vehicle door (a car passes it); the same tag on a drawn living-room window at grade leaves it a window."""
    from wenart.ingest import tag_binding as TBN
    win_ev = [{"file": "x", "layer": "PENCERE", "method": "vector", "entity": "LINE:1,LINE:2"}]
    for room_type, label, want in (("garage", "GARAJ", "door"), ("living", "SALON", "window")):
        b = _box_building(lid="L0", z=0.0, order=0)
        b["rooms"][0].update(label=label, label_raw=label, room_type=room_type)
        b["openings"] = [dict(_win("w4", "w_s", (1.3, 0.0), 1.62, "L0"), evidence=win_ev),
                         dict(_win("w5", "w_s", (3.05, 0.0), 1.70, "L0"), evidence=win_ev)]
        TBN.bind(b, {"L0": [{"text": "CK3 350/220", "x": 2.2, "y": -0.4, "entity": "T2", "layer": "pencere"}]})
        assert len(b["openings"]) == 1 and b["openings"][0]["type"] == want, room_type
        # weak test 4 (28 Nov 2026, round 5a2): both bays are one product: one 3.50 x 2.20 m opening, the other merged
        o = b["openings"][0]
        assert abs(o["width"] - 3.5) < 1e-6 and abs(o["height"] - 2.2) < 1e-6
        assert [m["merged_into"] for m in b["openings_merged"]] == [o["id"]]
        if want == "door":
            assert o["sill_height"] is None and o["glazed"] is True and o["door_tags"] == ["CK3 350/220"]
            assert "drive" in o["adjusted_by_ai"]["reason"] and o["drawn_type"] == "window"


# ====================================================================================================================
# 28 Nov 2026: round 5a2 (the second review of the fix-up; the coordinator's decisions 1-11)
# ====================================================================================================================

def _r10_dus():
    """real10's L0 'Duş' room as the main run read it: the SE shower tray read as a counter leg (its corner drain and
    its fall line on the diagonal drawn in it), the toilet in the NE corner, one untyped 2.45 x 1.40 m cluster over the
    fixture wall."""
    room = {"id": "r_dus", "level_id": "L0", "label": "Duş", "label_raw": "duş", "room_type": "bathroom",
            "polygon": [[7.6187, 12.572], [10.04, 12.572], [10.04, 12.73], [10.01, 12.73], [10.01, 13.9091],
                        [7.6187, 13.9091]]}

    def piece(pid, ftype, c, size, method="ai_two_pass", rot=0.0, **kw):
        return dict({"id": pid, "type": ftype, "type_method": method, "source": "from_documents", "room_id": "r_dus",
                     "level_id": "L0", "build": True,
                     "footprint": {"center": list(c), "size": list(size), "rotation_deg": rot}}, **kw)
    tray = piece("f_tray", "kitchen_counter", (9.6263, 12.8895), (0.75, 0.6244), "rule", 180.0,
                 drawn_signs={"drain": True, "diagonal": True},
                 drawn_parts=[{"center": [9.6263, 12.9523], "size": [0.75, 0.75], "rotation_deg": 90.0,
                               "signs": {"drain": True, "diagonal": True}},
                              {"center": [9.6263, 12.9523], "size": [0.696, 0.696], "rotation_deg": 90.0,
                               "signs": {"drain": True, "diagonal": True}}],
                 evidence=[{"entity": "ARC:14F00C,LINE:14EFFF", "method": "vector",
                            "note": "kitchen counter run drawn as one outline along the walls (M12 re-read)"}])
    toilet = piece("f_wc", "toilet", (9.5775, 13.6134), (0.58, 0.36), "inferred", front_deg=270.0)
    cluster = piece("f_cl", "unknown", (8.8155, 13.2394), (2.45, 1.40), "none", build=False,
                    not_built_reason="untyped (CLAUDE.md: no untyped piece is built)",
                    evidence=[{"entity": "ARC:1,ARC:2,LINE:3", "method": "vector"}])
    return {"rooms": [room], "furniture": [tray, toilet, cluster], "openings": [], "walls": [],
            "levels": [{"id": "L0"}], "project": {}}


class _Build:
    def __init__(self, b):
        self.building, self.warns, self.conflicts = b, [], []

    def warn(self, msg):
        self.warns.append(msg)

    def conflict(self, kind, ids, text, resolution):
        self.conflicts.append((kind, ids, text))


def test_5a2_wet1_the_shower_is_the_drawn_se_tray_never_a_place_where_the_cluster_has_room():
    """WET2-1 (critical): the tray with its drain and fall line is the room's shower where it is drawn; the cluster
    beside it gives no second shower over the drawn basin; a vanity counter with only its basin's drain stays the
    vanity."""
    from wenart.furniture import infer as IF
    from wenart.ingest.generic import reading as RDG
    b = _r10_dus()
    changed = RDG.wet_room_vanities(_Build(b))
    tray = b["furniture"][0]
    assert changed == ["f_tray"] and (tray["type"], tray["drawn_type"]) == ("shower", "kitchen_counter")
    assert tray["adjusted_by_ai"]["rule"] == RDG.TRAY_RULE
    # on the tray's own drawn 0.75 x 0.75 m outline (the 0.75 x 0.62 m counter leg read inside it is the drawn record)
    assert tray["footprint"] == {"center": [9.6263, 12.9523], "size": [0.75, 0.75], "rotation_deg": 90.0}
    assert tray["drawn_footprint"]["size"] == [0.75, 0.6244]
    assert IF.wet_cluster_members(b) == []                    # the room has its shower: the cluster is left alone
    b = _r10_dus()
    b["furniture"][0].update(drawn_signs={"drain": True}, footprint={"center": [8.6, 12.85], "size": [1.2, 0.6],
                                                                     "rotation_deg": 0.0})
    RDG.wet_room_vanities(_Build(b))
    assert b["furniture"][0]["type"] == "washbasin"


def _seg(sid, pts, arc=None):
    from shapely.geometry import LineString

    from wenart.ingest.generic import symbols as SY
    from wenart.ingest.generic.model import Stroke
    st = Stroke(id=sid, kind="arc" if arc else "line", pts=[tuple(p) for p in pts], arc=arc, layer="TEFRIS")
    return SY.Seg(sid, st, [tuple(p) for p in pts], LineString(pts), bool(arc))


def _r10_tray_segs():
    """real10's L0 SE tray strokes (TEFRİŞ, page metres moved to the origin): the 0.75 m outline and its 0.70 m inner
    outline with one rounded corner, the corner drain (r 0.038) with its two fall lines, the 0.54 m line on the
    diagonal."""
    import math as _m
    circle = [(0.64 + 0.0378 * _m.cos(a / 8 * _m.pi), 0.636 + 0.0378 * _m.sin(a / 8 * _m.pi)) for a in range(17)]
    return [_seg("L1", [(0.75, 0), (0.75, 0.75)]), _seg("L2", [(0, 0), (0, 0.625)]),
            _seg("L3", [(0.75, 0.75), (0.126, 0.75)]), _seg("L4", [(0.75, 0), (0, 0)]),
            _seg("A1", [(0.126, 0.75), (0.05, 0.72), (0, 0.625)],
                 {"center": (0.161, 0.589), "radius": 0.16085, "start_deg": 90.0, "end_deg": 180.0}),
            _seg("L5", [(0.027, 0.027), (0.027, 0.593)]), _seg("L6", [(0.724, 0.027), (0.027, 0.027)]),
            _seg("L7", [(0.724, 0.027), (0.724, 0.724)]), _seg("L8", [(0.724, 0.724), (0.158, 0.724)]),
            _seg("A2", [(0.158, 0.724), (0.07, 0.69), (0.027, 0.593)],
                 {"center": (0.158, 0.593), "radius": 0.13085, "start_deg": 90.0, "end_deg": 180.0}),
            _seg("D1", [(0.559, 0.559), (0.178, 0.177)]),
            _seg("C1", circle, {"center": (0.64, 0.636), "radius": 0.0378, "start_deg": 0.0, "end_deg": 360.0}),
            _seg("L9", [(0.636, 0.558), (0.636, 0.123)]), _seg("L10", [(0.558, 0.636), (0.123, 0.636)])]


def test_5a2_wet1_the_tray_strokes_read_as_its_signs_and_a_cross_is_no_tray():
    """WET2-1: real10's tray strokes give its drain and its fall line on the diagonal (the signs the wet-room rules
    ask for); a shaft's cross (both diagonals) is no tray; its outline and its inner outline are parts of the shower's
    size with the drain; a dimension line across a tub (another layer) does not cut the tub's ring."""
    from shapely.geometry import box

    from wenart.ingest.generic import symbols as SY
    segs = _r10_tray_segs()
    signs = SY.fixture_signs(segs, box(0, 0, 0.75, 0.75))
    assert signs == {"drain": True, "diagonal": True}
    cross = segs + [_seg("D2", [(0.05, 0.7), (0.7, 0.05)])]               # a shaft's X: both diagonals
    assert SY.fixture_signs(cross, box(0, 0, 0.75, 0.75)) == {"drain": True, "cross": True}
    parts = SY.fixture_parts(segs)
    assert [round(p["size"][0], 2) for p in parts] == [0.75, 0.70]
    assert all(p["signs"] == {"drain": True, "diagonal": True} for p in parts)
    # real10's 'Banyo': a 1.55 x 0.59 m tub ring (north-south) crossed by a 'DH' dimension line
    tub = [_seg("T1", [(0, 0), (0.59, 0)]), _seg("T2", [(0.59, 0), (0.59, 1.546)]),
           _seg("T3", [(0.59, 1.546), (0.3, 1.56), (0, 1.546)],
                {"center": (0.295, 1.1), "radius": 0.5, "start_deg": 30.0, "end_deg": 150.0}),
           _seg("T4", [(0, 1.546), (0, 0)])]
    dim = _seg("DH1", [(-1.5, 0.73), (0.66, 0.73)])
    dim.stroke.layer = "DH"
    got = SY.fixture_parts(tub + [dim])
    assert got and (round(got[0]["size"][0], 2), round(got[0]["size"][1], 2), got[0]["rotation_deg"]) == \
        (1.56, 0.59, 90.0)


def _r10_banyo(part=True):
    """real10's L0 'Banyo': the drawn tub runs north-south along the east wall inside the 2.30 x 2.00 m cluster."""
    room = {"id": "r_ban", "level_id": "L0", "label": "Banyo", "label_raw": "banyo", "room_type": "bathroom",
            "polygon": [[8.766, 10.44], [11.036, 10.44], [11.036, 12.412], [8.766, 12.412]]}

    def piece(pid, ftype, c, size, method="ai_two_pass", rot=0.0, **kw):
        return dict({"id": pid, "type": ftype, "type_method": method, "source": "from_documents", "room_id": "r_ban",
                     "level_id": "L0", "build": True,
                     "footprint": {"center": list(c), "size": list(size), "rotation_deg": rot}}, **kw)
    cl = piece("f_cl", "unknown", (9.9155, 11.4395), (2.3, 2.0), "none", build=False,
               not_built_reason="untyped (CLAUDE.md: no untyped piece is built)",
               type_candidates=[{"type": "unknown"}, {"type": "bed_double"}],
               evidence=[{"entity": "ARC:1,ARC:2,LINE:3", "method": "vector"}])
    if part:
        cl["drawn_parts"] = [{"center": [10.66, 11.33], "size": [1.65, 0.62], "rotation_deg": 90.0,
                              "signs": {"curved": True}}]
    return {"rooms": [room], "openings": [], "walls": [], "levels": [{"id": "L0"}], "project": {},
            "furniture": [cl, piece("f_wc", "toilet", (9.5557, 10.8473), (0.36, 0.7175), rot=180.0, front_deg=90.0)]}


def test_5a2_wet1_the_banyo_tub_keeps_the_drawn_orientation_and_place():
    from wenart.furniture import infer as IF
    b = _r10_banyo()
    props = IF.wet_cluster_members(b)
    assert [(p["piece_id"], p["type"]) for p in props] == [("f_cl", "bathtub")]
    fp = props[0]["footprint"]
    long_axis = fp["rotation_deg"] % 180.0 if fp["size"][0] >= fp["size"][1] else (fp["rotation_deg"] + 90.0) % 180.0
    assert abs(long_axis - 90.0) < 1.0                                       # north-south, as drawn
    assert ((fp["center"][0] - 10.66) ** 2 + (fp["center"][1] - 11.33) ** 2) ** 0.5 <= IF.WET_MOVE_MAX_M
    # with no drawn sub-outline of a tub's or a tray's size the rule places nothing (never where there is room)
    assert IF.wet_cluster_members(_r10_banyo(part=False)) == []


def test_5a2_wet2_a_washer_a_duct_box_or_a_drawn_tub_never_becomes_a_shower():
    """WET2-2: an untyped 0.6 x 0.6 piece (the AI said washing machine, or nothing) is no missing shower; a
    tub-shaped outline with no drawn part never falls back to a shower (5a3, A1: real17's 1.95 x 0.81 m cluster is no
    tub: its drawn tray part makes it the shower, test_5a3_a1)."""
    from wenart.furniture import infer as IF
    for cands in ([{"type": "washing_machine"}, {"type": "cabinet"}], []):
        b = _r10_banyo(part=False)
        b["furniture"][0].update(footprint={"center": [10.7, 12.05], "size": [0.6, 0.6], "rotation_deg": 0.0},
                                 type_candidates=cands)
        assert IF.wet_cluster_members(b) == [], cands
    b = _r10_banyo(part=False)
    b["furniture"][0].update(footprint={"center": [10.63, 11.33], "size": [1.95, 0.81], "rotation_deg": 90.0},
                             type_candidates=[{"type": "bathtub"}, {"type": "bathtub"}])
    b["furniture"].append({"id": "f_wb", "type": "washbasin", "type_method": "group_member", "build": True,
                           "source": "from_documents", "room_id": "r_ban", "level_id": "L0",
                           "footprint": {"center": [10.7, 11.3], "size": [0.5, 0.4], "rotation_deg": 0.0}})
    props = IF.wet_cluster_members(b)
    assert all(p["type"] != "shower" for p in props)


def test_5a2_wet3_the_label_banyo_decides_nothing_the_drawn_shape_does():
    """WET2-3: 'banyo' is any bathroom: the same drawn cluster gives the same member in a 'BANYO', a 'DUŞ' and a
    'BATHROOM'."""
    from wenart.furniture import infer as IF
    assert not IF.TUB_WORD_RE.search("banyo") and IF.TUB_WORD_RE.search("kuvet")
    got = set()
    for label in ("BANYO", "DUŞ", "BATHROOM"):
        b = _r10_banyo()
        b["rooms"][0].update(label=label.title(), label_raw=label)
        got.add(tuple((p["type"], round(p["footprint"]["rotation_deg"], 1)) for p in IF.wet_cluster_members(b)))
    assert len(got) == 1 and next(iter(got))[0][0] == "bathtub"


def test_5a2_wet4_a_drawn_tray_in_a_heater_cell_makes_it_a_shower_room():
    """WET2-4 (real15's 1.5 x 1.5 m cell with 'E.ŞOFBEN' and its 1.46 x 1.27 m tray with a drain): drawn vector
    evidence beats the word; the heater word stays a note of the cell."""
    from wenart.ingest import fixed_context as FXC
    room = {"id": "r_th", "level_id": "L0", "label": "Teknik Hacim", "label_raw": None, "room_type": "technical",
            "label_role": True, "label_placeholder": "Oda", "polygon": [[0, 0], [1.5, 0], [1.5, 1.5], [0, 1.5]]}
    tray = {"id": "f_t", "type": "unknown", "type_method": "none", "source": "from_documents", "room_id": "r_th",
            "build": False, "not_built_reason": "untyped (CLAUDE.md: no untyped piece is built)",
            "drawn_signs": {"drain": True},
            "footprint": {"center": [0.75, 0.72], "size": [1.46, 1.27], "rotation_deg": 0.0}}
    b = {"rooms": [room], "furniture": [tray]}
    recs = FXC.wet_cells(b)
    assert [r["room"] for r in recs] == ["r_th"] and room["room_type"] == "bathroom" and room["label"] == "Duş"
    assert tray["type"] == "shower" and tray["build"] is True and tray["drawn_footprint"]["size"] == [1.46, 1.27]
    assert room["label_placeholder"] == "Oda" and any("Teknik Hacim" in n for n in room.get("notes") or [])
    # no drain, no tray strokes: the heater closet stays technical
    tray2 = dict(tray, id="f_t2", drawn_signs={}, drain=True, type="unknown", build=False)   # a legacy key: no
    room2 = dict(room, id="r_th2", room_type="technical", label="Teknik Hacim")
    tray2["room_id"] = "r_th2"
    b2 = {"rooms": [room2], "furniture": [tray2]}
    assert FXC.wet_cells(b2) == [] and room2["room_type"] == "technical"


def test_5a2_wet5_a_block_named_kitchen_run_in_a_bathroom_keeps_its_block_type_with_a_conflict():
    from wenart.ingest.generic import reading as RDG
    b = _r10_dus()
    run = b["furniture"][0]
    run.update(type="kitchen_counter", type_method="block_name", drawn_signs={},
               footprint={"center": [8.8, 12.9], "size": [2.4, 0.6], "rotation_deg": 0.0})
    bld = _Build(b)
    RDG.wet_room_vanities(bld)
    assert run["type"] == "kitchen_counter" and bld.conflicts and "misassigned" in bld.conflicts[0][2]


def test_5a2_openings3_a_door_layer_block_with_a_door_tag_is_a_door_at_grade_and_on_the_balcony():
    """OPENINGS2-3 (real15's sliding glass door block ASFWFGWG: 32 leaves on KAPI, 10 lines on pencere, 'CK3 260/240'):
    the block is door evidence, never window evidence; at grade and onto a balcony it is a door; over a drop on an
    upper storey it stays a French window."""
    from wenart.blender import architect_actions as AA
    from wenart.ingest import tag_binding as TBN
    ev = [{"file": "x", "method": "vector", "entity": "INSERT:14DCF7/21,INSERT:14DCF7/22", "block": "ASFWFGWG",
           "block_roles": {"door": 32, "window": 10}}]
    assert AA.block_says(ev[0]) == "door" and AA.window_evidence({"type": "window", "evidence": ev}) is None
    assert AA.block_says({"block_roles": {"window": 8, "door": 2}}) == "window"
    assert TBN.own_door_evidence({"evidence": ev})
    for lid, z, order, balcony, want in (("L0", 0.0, 0, False, "door"), ("L1", 3.0, 1, True, "door"),
                                         ("L2", 6.0, 2, False, "window")):
        b = _box_building(lid=lid, z=z, order=order)
        if balcony:
            b["site"]["outdoor_spaces"] = [{"id": "os_b", "level_id": lid, "kind": "balcony",
                                           "polygon": [[0, -1.5], [6, -1.5], [6, -0.1], [0, -0.1]]}]
        b["openings"] = [dict(_win("w1", "w_s", (3.0, 0.0), 2.6, lid), evidence=list(ev))]
        TBN.bind(b, {lid: [{"text": "CK3 260/240", "x": 3.0, "y": -0.35, "entity": "T1", "layer": "POZ"}]})
        assert b["openings"][0]["type"] == want, lid
        if want == "window":
            assert b["openings"][0]["french_window"] and b["openings"][0]["sill_height"] == 0.0


def test_5a2_openings1_inside_a_near_tie_the_tags_own_kind_wins_before_the_width():
    """OPENINGS2-1: the tag 0.6-0.7 m off the wall; a 0.72 m and a 0.55 m balcony door keep their 'K1 90/210' against
    a 0.90 m window (window layer) beside them."""
    from wenart.ingest import tag_binding as TBN
    for door_w, off in ((0.72, 0.65), (0.55, 0.6), (0.72, 0.7)):
        b = _box_building(lid="L1", z=3.0, order=1)
        b["site"]["outdoor_spaces"] = [{"id": "os_b", "level_id": "L1", "kind": "balcony",
                                       "polygon": [[0, -1.5], [6, -1.5], [6, -0.1], [0, -0.1]]}]
        d = {"id": "d_balk", "level_id": "L1", "type": "door", "wall_id": "w_s", "center": [2.0, 0.0],
             "width": door_w, "height": 2.1, "assumed": ["height"], "evidence": [{"file": "x"}]}
        w = dict(_win("w_kit", "w_s", (2.0 + door_w / 2 + 0.1 + 0.45, 0.0), 0.90),
                 evidence=[{"file": "x", "layer": "PENCERE", "entity": "INSERT:PENC", "method": "vector"}])
        b["openings"] = [d, w]
        TBN.bind(b, {"L1": [{"text": "K1 90/210", "x": 2.0, "y": -off, "entity": "T1", "layer": "yazi"}]})
        assert w["type"] == "window" and "size_tag" not in w, (door_w, off)
        assert d["size_tag"]["text"] == "K1 90/210", (door_w, off)


def test_5a2_openings2_door_layer_evidence_over_a_drop_never_makes_a_door():
    from wenart.ingest import tag_binding as TBN
    b = _box_building(lid="L2", z=6.0, order=2)
    b["openings"] = [dict(_win("w1", "w_s", (3.0, 0.0), 2.6, "L2"),
                          evidence=[{"file": "x", "method": "vector", "layer": "KAPI", "entity": "INSERT:AB12/3"}])]
    TBN.bind(b, {"L2": [{"text": "CK3 260/240", "x": 3.0, "y": -0.35, "entity": "T1", "layer": "POZ"}]})
    o = b["openings"][0]
    assert o["type"] == "window" and o["sill_height"] == 0.0 and o["french_window"]


def test_5a2_openings4_glued_four_digit_groups_read_two_ways_and_the_convention_is_per_code():
    from wenart.ingest import tag_grammar as TG
    t = TG.parse("K1290/210")
    assert (t.w_cm, t.w_alt_cm) == (290, 90) and t.pick(0.88).w_cm == 90
    assert TG.parse("K1990/210").w_cm == 90 and TG.parse("K1990/210").w_alt_cm is None      # never a 9.90 m door
    assert TG.parse("ADA 1250/12") is None and TG.parse("KAT 1300/250") is None
    assert TG.glued_convention(["K1290/210"]) is None                    # read two ways: it proves nothing
    assert TG.glued_convention(["ADA 1250/12", "K290/210"]) is None
    assert TG.glued_convention(["D1200/50"]) is None                     # 0.50 m high: no door, no proof
    conv = TG.glued_convention(["K1-90/210", "K2-80/210", "GK250/250", "P1120/150"])
    assert conv == {"P": "type_number"}
    assert TG.parse("GK250/250", None, conv).w_alt_cm == 250               # one window code proves no door code
    assert TG.parse("P150/50", None, conv).ambiguous is False


def test_5a2_openings7_a_window_tag_never_closes_an_interior_passage():
    from wenart.ingest import tag_binding as TBN
    b = _box_building()
    b["rooms"] = [dict(b["rooms"][0], id="r1", polygon=[[0.1, 0.1], [2.9, 0.1], [2.9, 4.9], [0.1, 4.9]]),
                  dict(b["rooms"][0], id="r2", label="HOL", label_raw="HOL", room_type="hall",
                       polygon=[[3.1, 0.1], [5.9, 0.1], [5.9, 4.9], [3.1, 4.9]])]
    b["walls"].append(_wall("w_p", (3.0, 0.0), (3.0, 5.0)))
    b["openings"] = [{"id": "o_pass", "level_id": "L1", "type": "opening", "wall_id": "w_p", "center": [3.0, 2.5],
                      "width": 1.18, "evidence": [{"file": "x"}]}]
    recs = TBN.bind(b, {"L1": [{"text": "120/150", "x": 3.5, "y": 2.5, "entity": "T1", "layer": "yazi"}]})
    o = b["openings"][0]
    assert o["type"] == "opening" and any("passage" in (r.get("finding") or "") for r in recs)
    assert o["width"] == 1.18 and o.get("height") is None and "size_tag" not in o      # its size as read
    b["rooms"] = b["rooms"][:1]                                   # the same gap in an outer wall: that window
    b["openings"] = [{"id": "o_w", "level_id": "L1", "type": "opening", "wall_id": "w_n", "center": [1.5, 5.0],
                      "width": 1.18, "evidence": [{"file": "x"}]}]
    TBN.bind(b, {"L1": [{"text": "120/150", "x": 1.5, "y": 5.4, "entity": "T1", "layer": "yazi"}]})
    assert b["openings"][0]["type"] == "window" and b["openings"][0]["height"] == 1.5


def test_5a2_rooms1_a_face_joined_to_the_hol_is_furnished_as_its_part_and_the_reason_says_why():
    from wenart.furniture import program as PR
    from wenart.ingest import room_names as RN
    rooms = [{"id": "r_hol", "level_id": "L1", "label": "Hol", "label_raw": "HOL", "room_type": "hall",
              "polygon": [[0, 0], [3, 0], [3, 3], [0, 3]]},
             {"id": "r_x", "level_id": "L1", "label": "Oda", "label_raw": None, "room_type": "unknown",
              "polygon": [[3, 0], [6, 0], [6, 3], [3, 3]]}]
    b = {"rooms": rooms, "openings": [{"id": "g", "level_id": "L1", "type": "opening", "center": [3.0, 1.5],
                                       "width": 0.9}], "furniture": []}
    RN.name_faces(b)
    assert rooms[1]["label_inferred"]["method"] == "open_neighbour"
    assert PR.room_kind(b, rooms[1]) == "hall"
    assert "part of r_hol" in PR._kind_why(rooms[1])


def test_5a2_rooms2_every_role_name_is_no_label_for_argus_the_critic_the_architect_and_the_score():
    """ROOMS2-2 / weak test 11: the role names of the reader (stair core, shared hall, cells) carry label_role and the
    reader's placeholder; plan-vs-model, the critic's level facts and the architect's facts read no label; the score
    reads the placeholder."""
    from wenart.agent import architect_ai as AI
    from wenart.audit import plan_vs_model as PVM
    from wenart.blender import architect_actions as AA
    from wenart.ingest import twins as TW
    from wenart.reading_check import critic_checks as CC
    from wenart.reading_check import truth as TR
    rooms = [{"id": "r_st", "level_id": "L1", "label": "Oda", "label_raw": None, "room_type": "unknown",
              "polygon": [[0, 0], [3, 0], [3, 5], [0, 5]]}]
    furn = [{"id": "f_s", "level_id": "L1", "type": "stair", "room_id": "r_st",
             "footprint": {"center": [1.5, 2.5], "size": [2.6, 1.2], "rotation_deg": 90.0}}]
    for lv in ("L0", "L2"):
        rooms.append(dict(rooms[0], id=f"r_st_{lv}", level_id=lv))
        furn.append(dict(furn[0], id=f"f_s_{lv}", level_id=lv, room_id=f"r_st_{lv}"))
    TW.stair_cores(rooms, furn)
    core = rooms[0]
    assert core["label"] == "Merdiven" and core["label_role"] is True and core["label_placeholder"] == "Oda"
    assert TR._room(core, "read")["label"] == "Oda"
    b = {"levels": [{"id": "L1", "elevation": 3.0}], "rooms": [core], "walls": [
        {"id": "w1", "level_id": "L1", "start": [0, 0], "end": [3, 0], "thickness": 0.2}], "openings": [],
         "furniture": []}
    idx = PVM.element_index(b)
    assert idx["r_st"]["label"] in ("", None)
    assert PVM.match_label(b, "L1", "MERDİVEN", idx=idx) is None or PVM.match_label(b, "L1", "MERDİVEN",
                                                                                    idx=idx)["how"] != "label"
    facts = CC.level_facts(b, "L1")
    row = next(r for r in facts["rooms"] if r["id"] == "r_st")
    assert row["label"] is None and row["role_name"] == "Merdiven"
    plan = AA.Plan(b)
    f = AI.facts(b, plan, "r_st")
    assert f["role_name"] == "Merdiven" and f["label"] in ("", None)
    # Argus's ledger: the drawn 'MERDİVEN' in the core is no label the model has (its role name masks nothing)
    from wenart.audit import ledger as LG
    lg = LG._Ledger(dict(b, rooms=rooms, furniture=furn, levels=[{"id": x, "elevation": 3.0 * k} for k, x in
                                                                  enumerate(("L0", "L1", "L2"))]), {})
    r = {"id": "t1", "text": "MERDİVEN", "label": "MERDİVEN", "pos": [1.5, 2.5]}
    assert lg._space_text(r, {"level_id": "L1", "id": "p1"}, [], {}) is False
    assert lg.findings["r_st:t1"]["fix"] == {"action": "label_room", "room_id": "r_st", "label": "MERDİVEN",
                                             "room_type": "stair"}
    # the reader's own cells (rooms.derive_rooms): the role name with label_role, the placeholder never the role name
    from wenart.ingest import rooms as RMS
    from wenart.ingest.model import WallItem
    pts = [(0.0, 0.0), (1.4, 0.0), (1.4, 1.3), (0.0, 1.3)]
    walls = [WallItem(start=pts[i], end=pts[(i + 1) % 4], thickness=0.2, box=[], entity=f"w{i}", evidence={})
             for i in range(4)]
    res = RMS.derive_rooms("L0", walls, [], [], None, "x.dxf", unlabelled_label="Oda",
                           face_type=lambda p: ("technical", "words: E.ŞOFBEN", "Teknik Hacim"))
    cell = res.rooms[0]
    assert (cell["label"], cell["label_role"], cell["label_placeholder"]) == ("Teknik Hacim", True, "Oda")


def test_5a2_fix2_drawn_furniture_the_ai_typed_as_kitchen_kit_is_retyped_within_the_rooms_types():
    """FIX2-1: a 1.2 x 0.35 m console along the HOL's wall typed a counter, and a 0.6 x 0.6 m chest in a bedroom typed a
    dishwasher, are re-typed to a type of their room (drawn_type kept), never left out; a zone a text names proves a
    kitchen."""
    from wenart.ingest import fixed_context as FXC
    rooms = [{"id": "r_hol", "label": "Hol", "label_raw": "HOL", "room_type": "hall",
              "polygon": [[0, 0], [4, 0], [4, 2], [0, 2]]},
             {"id": "r_bed", "label": "Yatak Odası", "label_raw": "YATAK ODASI", "room_type": "bedroom",
              "polygon": [[10, 0], [14, 0], [14, 4], [10, 4]]},
             {"id": "r_liv", "label": "Salon", "label_raw": None, "room_type": "bedroom",
              "polygon": [[20, 0], [26, 0], [26, 5], [20, 5]],
              "zones": [{"zone_id": "z", "kind": "kitchen", "piece_ids": ["f_k"], "evidence": [{"rule": "zone_label",
                                                                                           "text": "MUTFAK"}]}]}]
    furn = [{"id": "f_con", "type": "kitchen_counter", "type_method": "ai_two_pass", "source": "from_documents",
             "room_id": "r_hol", "footprint": {"center": [2.0, 0.2], "size": [1.2, 0.35], "rotation_deg": 0}},
            {"id": "f_dw", "type": "dishwasher", "type_method": "ai_two_pass", "source": "from_documents",
             "room_id": "r_bed", "footprint": {"center": [12.0, 2.0], "size": [0.6, 0.6], "rotation_deg": 0}},
            {"id": "f_k", "type": "kitchen_counter", "type_method": "ai_two_pass", "source": "from_documents",
             "room_id": "r_liv", "footprint": {"center": [23.0, 0.3], "size": [2.4, 0.6], "rotation_deg": 0}}]
    b = {"rooms": rooms, "furniture": furn}
    FXC.kitchen_context(b)
    by = {f["id"]: f for f in furn}
    for pid in ("f_con", "f_dw"):
        assert by[pid]["type"] not in FXC.KITCHEN_KIT and by[pid].get("build") is not False, by[pid]
        assert by[pid]["drawn_type"] in ("kitchen_counter", "dishwasher")
    assert by["f_k"]["type"] == "kitchen_counter"                      # the text-named zone proves a kitchen


def test_5a2_porch_is_open_air_in_the_rl_bench_questions():
    from wenart.reading_check import rl_bench as RLB
    from wenart.reading_check import vector_measure as VM
    assert "porch" in RLB.OPEN_AIR and "porch" in VM.OPEN_AIR


def _shower_room(w, d):
    """A 'DUŞ' of ``w`` x ``d`` m with an inward 0.8 m door in the middle of its east wall."""
    room = {"id": "r_d", "level_id": "L1", "label": "Duş", "label_raw": "DUŞ", "room_type": "bathroom",
            "polygon": [[0, 0], [w, 0], [w, d], [0, d]]}
    walls = [_wall("w_s", (-0.1, -0.1), (w + 0.1, -0.1)), _wall("w_e", (w + 0.1, -0.1), (w + 0.1, d + 0.1)),
             _wall("w_n", (w + 0.1, d + 0.1), (-0.1, d + 0.1)), _wall("w_w", (-0.1, d + 0.1), (-0.1, -0.1))]
    return {"levels": [{"id": "L1", "elevation": 3.0}], "rooms": [room], "furniture": [], "project": {},
            "walls": walls, "openings": [{"id": "d1", "level_id": "L1", "type": "door", "wall_id": "w_e",
                                          "center": [w + 0.1, d / 2], "width": 0.8, "height": 2.1, "swing_side": "r_d",
                                          "operation": "swing", "hinge_side": "left"}]}


def test_5a2_solver_a_wet_fixture_front_may_lie_over_the_door_swing_and_a_room_with_no_body_place_is_listed():
    """SOLVER2-1: the pick, not a constant. In a 1.8 x 1.8 m 'DUŞ' the solver picks a shower whose body stays off the
    inward door's swing and whose front clearance lies over it, and logs it (common practice in a residential wet
    room). In a 1.2 x 1.6 m one (real17's 1.9 m² 'DUŞ') every wall place of the shower's body lies on the swing: no
    shower is invented, the set's not-placed row says why, for the layout stage."""
    from wenart.furniture import solver as SV
    assert not hasattr(SV, "SET_ANCHOR_WEIGHT")             # the weight that never reached the final pick is gone
    best = SV.solve_room(_shower_room(1.8, 1.8), "r_d", k=1)[0]
    shower = next(p for p in best["pieces"] if p["type"] == "shower")
    assert not best["hard_failures"]                                       # doors_free: the body is off the swing
    assert any(e.get("rule") == "front_over_swing" and "d1" in e["text"] for e in shower["evidence"])
    assert any("front clearance lies over the swing of d1" in n for n in best["notes"])
    best = SV.solve_room(_shower_room(1.2, 1.6), "r_d", k=1)[0]
    assert "shower" not in [p.get("type") for p in best.get("pieces") or []]
    why = [x["reason"] for x in best["not_placed"] if "shower" in x["reason"]]
    assert why and "door's swing or strip" in why[0] and "layout stage" in why[0]


def test_5a2_r08_the_entrance_words_after_the_porch_set_the_main_entrance_in_pipeline_order():
    """Weak test 6: completion runs ``open_porches`` before ``entrance_words``; the word outside the walls names the
    final main entrance."""
    from wenart.ingest import porches as PCH
    b = _porch_building()
    b["openings"].append({"id": "d_front", "level_id": "L0", "type": "door", "wall_id": "w_w", "center": [3.0, 10.0],
                          "width": 1.0, "height": 2.1, "evidence": [{"file": "x"}]})
    b["site"]["entrances"] = [{"door_id": "d_front", "level_id": "L0", "room_id": "r_antre", "main": True,
                               "width": 1.0, "outward": [-1.0, 0.0]}]
    PCH.open_porches(b, {})
    PCH.entrance_words(b, {"L0": [{"text": "BİNA GİRİŞİ", "x": 2.2, "y": 10.0, "entity": "T1"}]})
    main = [e["door_id"] for e in b["site"]["entrances"] if e.get("main")]
    assert main == ["d_front"]


def test_5a2_r08_a_mark_in_front_of_a_living_rooms_facade_gap_makes_an_entrance_door_never_a_porch():
    """Weak test 8: a labelled living room's, bedroom's or kitchen's facade gap with the ground mark a step below in
    front of it is an entrance door with its steps (behaviour pinned either way: no porch, the room keeps its type, one
    entrance record)."""
    from wenart.ingest import porches as PCH
    for label, rtype in (("Salon", "living"), ("Yatak Odası", "bedroom"), ("Mutfak", "kitchen")):
        b = _porch_building()
        b["rooms"][1].update(label=label, label_raw=label.upper(), room_type=rtype)
        recs = PCH.open_porches(b, {})
        gap = b["openings"][0]
        assert [r.get("door") for r in recs] == ["o_gap"] and b["rooms"][1]["room_type"] == rtype, label
        assert gap["type"] == "door" and gap["type_inferred"]["method"] == "facade_gap_entrance", label
        ent = [e for e in b["site"]["entrances"] if e["door_id"] == "o_gap"]
        assert len(ent) == 1 and ent[0]["room_id"] == "r_oda" and ent[0]["solution"] == "steps", label


# ====================================================================================================================
# 28 Nov 2026: round 5a3 (an independent check of round 5a2; findings A1-A6, B1-B12, the weak tests)
# ====================================================================================================================

def _r17_banyo(parts=True):
    """real17's L1 'BANYO' as read: the toilet (block name) on the east wall, the washbasin (code-typed) and one untyped
    1.95 x 0.81 m cluster along the south wall that holds the basin and a 0.81 x 0.81 m quadrant tray with its drain in
    the SE corner (the DWG; crops/r17_L1_banyo.png of the check)."""
    room = {"id": "r_ba", "level_id": "L1", "label": "Banyo", "label_raw": "BANYO", "room_type": "bathroom",
            "polygon": [[11.7717, 8.5616], [13.093, 8.5616], [13.093, 8.5417], [13.9216, 8.5417], [13.9216, 10.0057],
                        [11.9716, 10.0057], [11.9716, 9.3577], [11.7717, 9.3577]]}
    cl = {"id": "f_L1_014", "type": "unknown", "type_method": "none", "source": "from_documents", "room_id": "r_ba",
          "level_id": "L1", "build": False, "not_built_reason": "untyped (CLAUDE.md: no untyped piece is built)",
          "footprint": {"center": [12.9458, 8.9693], "size": [1.95, 0.8115], "rotation_deg": 0.0},
          "evidence": [{"entity": "ARC:1,LINE:2", "method": "vector"}]}
    if parts:
        cl["drawn_parts"] = [
            {"center": [13.5166, 8.9697], "size": [0.812, 0.81], "rotation_deg": 90.0,
             "signs": {"drain": True, "quadrant": True, "curved": True}},
            {"center": [13.5156, 8.9717], "size": [0.708, 0.708], "rotation_deg": 0.0,
             "signs": {"drain": True, "quadrant": True}},
            {"center": [12.3149, 8.7407], "size": [0.45, 0.35], "rotation_deg": 0.0, "signs": {"curved": True}}]
    furn = [cl,
            {"id": "f_L1_005", "type": "toilet", "type_method": "block_name", "source": "from_documents",
             "room_id": "r_ba", "level_id": "L1", "build": True, "front_deg": 180.0,
             "footprint": {"center": [13.6439, 9.726], "size": [0.36, 0.5539], "rotation_deg": 270.0}},
            {"id": "f_L1_037", "type": "washbasin", "type_method": "group_member", "source": "from_documents",
             "room_id": "r_ba", "level_id": "L1", "build": True,
             "footprint": {"center": [12.3149, 8.7407], "size": [0.4495, 0.35], "rotation_deg": 180.0}}]
    return {"rooms": [room], "furniture": furn, "openings": [], "walls": [], "levels": [{"id": "L1"}], "project": {}}


def test_5a3_a1_a_drawn_tray_inside_a_tub_shaped_cluster_is_the_shower_on_its_place():
    """A1: the drawn sub-outlines with their signs decide; the cluster's tub-shaped own outline counts only when it has
    no drawn part. real17's L1-L3 'BANYO': the shower sits on the drawn 0.81 m quadrant tray, never a bath."""
    from wenart.furniture import infer as IF
    props = IF.wet_cluster_members(_r17_banyo())
    assert [(p["piece_id"], p["type"]) for p in props] == [("f_L1_014", "shower")]
    fp = props[0]["footprint"]
    assert fp["center"] == [13.5166, 8.9697] and fp["size"] == [0.812, 0.81]
    assert "extra_members" not in props[0]                    # the basin's role is filled by the typed washbasin
    # no drawn part: the own outline, tub-shaped, is the bath the set misses (round 5a2), never a shower
    props = IF.wet_cluster_members(_r17_banyo(parts=False))
    assert [p["type"] for p in props] in ([], ["bathtub"])


def test_5a3_a2_each_drawn_fixture_of_a_cluster_is_its_own_member_and_fills_its_role():
    """A2: real10's 'Duş': once the SE tray is the shower, the drawn oval basin on the west wall inside the untyped
    2.45 x 1.40 m cluster is the washbasin on its place, so the set misses no basin (the solver adds none); a cluster
    holding a tray and a basin both missing gives both, the second as a piece of its own."""
    from wenart.furniture import infer as IF
    from wenart.ingest.generic import reading as RDG
    b = _r10_dus()
    b["furniture"][2]["drawn_parts"] = [{"center": [7.84, 13.25], "size": [0.6, 0.45], "rotation_deg": 90.0,
                                         "signs": {"curved": True}}]
    RDG.wet_room_vanities(_Build(b))
    assert b["furniture"][0]["type"] == "shower"
    props = IF.wet_cluster_members(b)
    assert [(p["piece_id"], p["type"]) for p in props] == [("f_cl", "washbasin")]
    assert props[0]["footprint"]["center"] == [7.84, 13.25]
    after = IF.apply_inferences(b, props)
    assert "washbasin" not in IF._group_wants(after, after["rooms"][0])
    # a room missing its shower and its basin, both drawn inside one cluster along the south wall
    room = {"id": "r_b", "level_id": "L0", "label": "Banyo", "label_raw": "BANYO", "room_type": "bathroom",
            "polygon": [[0, 0], [2.6, 0], [2.6, 2.2], [0, 2.2]]}
    cl = {"id": "f_L0_007", "type": "unknown", "type_method": "none", "source": "from_documents", "room_id": "r_b",
          "level_id": "L0", "build": False, "not_built_reason": "untyped (CLAUDE.md: no untyped piece is built)",
          "footprint": {"center": [1.2, 0.45], "size": [2.4, 0.9], "rotation_deg": 0.0},
          "evidence": [{"entity": "LINE:1", "method": "vector"}],
          "drawn_parts": [{"center": [0.45, 0.45], "size": [0.9, 0.9], "rotation_deg": 0.0,
                           "signs": {"drain": True, "diagonal": True}},
                          {"center": [1.5, 0.21], "size": [0.55, 0.42], "rotation_deg": 0.0,
                           "signs": {"curved": True}}]}
    wc = {"id": "f_L0_003", "type": "toilet", "type_method": "block_name", "source": "from_documents",
          "room_id": "r_b", "level_id": "L0", "build": True, "front_deg": 180.0,
          "footprint": {"center": [2.4, 1.6], "size": [0.38, 0.65], "rotation_deg": 270.0}}
    b2 = {"rooms": [room], "furniture": [cl, wc], "openings": [], "walls": [], "levels": [{"id": "L0"}],
          "project": {}}
    props = IF.wet_cluster_members(b2)
    assert [(p["piece_id"], p["type"]) for p in props] == [("f_L0_007", "shower")]
    assert [m["type"] for m in props[0]["extra_members"]] == ["washbasin"]
    after = IF.apply_inferences(b2, props)
    new = [f for f in after["furniture"] if f.get("split_from") == "f_L0_007"]
    assert len(new) == 1 and new[0]["id"] == "f_L0_008" and new[0]["type"] == "washbasin"
    assert new[0]["source"] == "from_documents" and new[0]["drawn_footprint"]["center"] == [1.5, 0.21]
    assert not {"shower", "washbasin"} & set(IF._group_wants(after, after["rooms"][0]))


def test_5a3_a3_without_a_typed_anchor_a_drawn_tub_is_the_bath_and_never_a_rug():
    """A3: a reading before the AI (no typed anchor): the 2.30 x 2.00 m cluster holding untyped pieces and a drawn,
    rounded tub is the bath on the tub, never a rug outline."""
    from wenart.furniture import infer as IF
    b = _r10_banyo()
    b["furniture"][1].update(type="unknown", type_method="none", build=False,
                             not_built_reason="untyped (CLAUDE.md: no untyped piece is built)")
    b["furniture"].append({"id": "f_wb", "type": "unknown", "type_method": "none", "source": "from_documents",
                           "room_id": "r_ban", "level_id": "L0", "build": False,
                           "not_built_reason": "untyped (CLAUDE.md: no untyped piece is built)",
                           "footprint": {"center": [9.0, 10.7], "size": [0.5, 0.4], "rotation_deg": 0.0}})
    props = {p["piece_id"]: p for p in IF.infer_types(b)}
    assert props["f_cl"]["type"] == "bathtub" and props["f_cl"].get("build") is not False
    assert props["f_cl"]["type_method"] == IF.WET_CLUSTER_METHOD


def test_5a3_a4_a_window_block_on_a_combined_door_window_layer_is_no_door_evidence():
    """A4: block_content counts a stroke on 'KAPI-PENCERE' as 'both'; such a block stays window evidence and is no door
    evidence (own_door_evidence's own name rule); at grade with a door tag it stays a window."""
    from types import SimpleNamespace as NS

    from wenart.blender import architect_actions as AA
    from wenart.ingest import tag_binding as TBN
    from wenart.ingest.generic import openings as OP
    for layer, want in (("KAPI-PENCERE", {"both": 6}), ("KAPI", {"door": 6})):
        sts = [NS(id=f"INSERT:AB12/{k}", block="W120", layer=layer) for k in range(6)]
        items = [NS(st=s) for s in sts]
        g = NS(found={"lines": items[:3]}, rect=lambda grow_face=0.0: (0, 0, 1, 1))
        bc = OP.block_content(g, NS(query=lambda r, items=items: items))
        assert bc == {"block": "W120", "roles": want}, layer
        ev = {"file": "x", "method": "vector", "entity": "INSERT:AB12/0", "block": bc["block"],
              "block_roles": bc["roles"], "layer": layer}
        o = {"id": "w1", "type": "window", "evidence": [ev]}
        if layer == "KAPI-PENCERE":
            assert AA.block_says(ev) == "window" and AA.window_evidence(o) and TBN.own_door_evidence(o) is None
        else:
            assert AA.block_says(ev) == "door" and TBN.own_door_evidence(o)
    b = _box_building(lid="L0", z=0.0, order=0)
    ev = {"file": "x", "method": "vector", "entity": "INSERT:AB12/0", "block": "W120", "block_roles": {"both": 6},
          "layer": "KAPI-PENCERE"}
    b["openings"] = [dict(_win("w1", "w_s", (3.0, 0.0), 1.2, "L0"), evidence=[ev])]
    TBN.bind(b, {"L0": [{"text": "K3 120/210", "x": 3.0, "y": -0.35, "entity": "T1", "layer": "POZ"}]})
    assert b["openings"][0]["type"] == "window"


def test_5a3_a5_a_window_tag_at_a_gap_onto_a_balcony_makes_a_window_a_void_side_keeps_the_passage():
    from wenart.ingest import tag_binding as TBN
    b = _box_building()
    b["site"]["outdoor_spaces"] = [{"id": "os_b", "level_id": "L1", "kind": "balcony",
                                   "polygon": [[0, -1.5], [6, -1.5], [6, -0.1], [0, -0.1]]}]
    b["openings"] = [{"id": "o_gap", "level_id": "L1", "type": "opening", "wall_id": "w_s", "center": [3.0, 0.0],
                      "width": 1.2, "evidence": [{"file": "x"}]}]
    TBN.bind(b, {"L1": [{"text": "120/150", "x": 3.0, "y": -0.4, "entity": "T1", "layer": "yazi"}]})
    assert b["openings"][0]["type"] == "window" and b["openings"][0]["height"] == 1.5
    # a room and a void inside the outline (a hall face that did not close as a room): a passage, its size as read
    b = _box_building()
    b["rooms"] = [dict(b["rooms"][0], polygon=[[0.1, 0.1], [2.9, 0.1], [2.9, 4.9], [0.1, 4.9]])]
    b["walls"].append(_wall("w_p", (3.0, 0.0), (3.0, 5.0)))
    b["openings"] = [{"id": "o_p", "level_id": "L1", "type": "opening", "wall_id": "w_p", "center": [3.0, 2.5],
                      "width": 1.18, "evidence": [{"file": "x"}]}]
    recs = TBN.bind(b, {"L1": [{"text": "120/150", "x": 3.5, "y": 2.5, "entity": "T1", "layer": "yazi"}]})
    o = b["openings"][0]
    assert o["type"] == "opening" and o.get("height") is None
    assert any("inside the outline" in (r.get("finding") or "") for r in recs)


def test_5a3_a6_kitchen_kit_out_of_context_becomes_a_case_piece_never_a_bed_seat_lamp_or_second_anchor():
    from wenart.ingest import fixed_context as FXC
    rooms = [{"id": "r_bed", "label": "Yatak Odası", "label_raw": "YATAK ODASI", "room_type": "bedroom",
              "polygon": [[0, 0], [4, 0], [4, 4], [0, 4]]},
             {"id": "r_hol", "label": "Hol", "label_raw": "HOL", "room_type": "hall",
              "polygon": [[10, 0], [14, 0], [14, 2], [10, 2]]}]

    def kit(pid, room, c, size, t="kitchen_counter"):
        return {"id": pid, "type": t, "type_method": "ai_two_pass", "source": "from_documents", "room_id": room,
                "footprint": {"center": list(c), "size": list(size), "rotation_deg": 0}}
    furn = [{"id": "f_bed", "type": "bed_double", "type_method": "block_name", "source": "from_documents",
             "room_id": "r_bed", "footprint": {"center": [2.0, 3.0], "size": [1.6, 2.0], "rotation_deg": 0}},
            kit("f_long", "r_bed", (2.0, 0.45), (2.0, 0.9)), kit("f_desk", "r_bed", (3.5, 2.0), (1.6, 0.8)),
            kit("f_box", "r_bed", (0.4, 2.0), (0.6, 0.6), "dishwasher"), kit("f_tiny", "r_hol", (12, 0.2), (0.25, 0.25),
                                                                            "dishwasher"),
            kit("f_con", "r_hol", (11.0, 0.2), (1.2, 0.35))]
    b = {"rooms": rooms, "furniture": furn}
    FXC.kitchen_context(b)
    by = {f["id"]: f for f in furn}
    got = {pid: (by[pid]["type"], by[pid].get("build") is not False) for pid in ("f_long", "f_desk", "f_box", "f_tiny",
                                                                                  "f_con")}
    assert all(t in FXC.RETYPE_TYPES for t, built in got.values() if built), got
    assert got["f_desk"] == ("desk", True) and got["f_con"] == ("console_table", True)
    assert got["f_box"] == ("nightstand", True) and got["f_tiny"][1] is False      # a 0.25 m square: for review
    assert sum(1 for f in furn if f["type"].startswith("bed")) == 1                 # never a second bed


def test_5a3_b1_terminator_circles_are_no_drain_and_a_cross_or_a_lone_fall_line_or_a_tiny_cell_is_no_shower():
    from shapely.geometry import box

    from wenart.ingest import fixed_context as FXC
    from wenart.ingest.generic import symbols as SY
    import math as _m
    circle = [(0.3 + 0.035 * _m.cos(a / 8 * _m.pi), 0.0 + 0.035 * _m.sin(a / 8 * _m.pi)) for a in range(17)]
    segs = [_seg("D", [(0.3, 0.0), (0.3, 0.8)]),                               # a dimension line ending in its tick
            _seg("C", circle, {"center": (0.3, 0.0), "radius": 0.035, "start_deg": 0.0, "end_deg": 360.0})]
    for sg in segs:
        sg.stroke.layer = "OLCU"                                                # 5a4: on a dimension layer
    assert "drain" not in SY.fixture_signs(segs, box(0, -0.1, 0.8, 0.8))

    def cell(signs, side=1.0, piece=0.8):
        room = {"id": "r_c", "level_id": "L0", "label": "Depo", "label_raw": None, "room_type": "storage",
                "label_role": True, "label_placeholder": "Oda",
                "polygon": [[0, 0], [side, 0], [side, side], [0, side]]}
        f = {"id": "f_c", "type": "unknown", "type_method": "none", "source": "from_documents", "room_id": "r_c",
             "build": False, "not_built_reason": "untyped (CLAUDE.md: no untyped piece is built)", "drawn_signs": signs,
             "footprint": {"center": [side / 2, side / 2], "size": [piece, piece], "rotation_deg": 0.0}}
        b = {"rooms": [room], "furniture": [f]}
        return FXC.wet_cells(b), room
    assert cell({"drain": True, "cross": True})[0] == []                         # a shaft's cross with a pipe
    assert cell({"diagonal": True})[0] == []                                     # a lone line on a diagonal
    assert cell({"drain": True}, side=0.75, piece=0.72)[0] == []                 # 0.56 m2: no shower fits
    recs, room = cell({"drain": True}, side=1.2, piece=0.9)
    assert [r["room"] for r in recs] == ["r_c"] and room["label"] == "Duş"


def test_5a3_b2_b3_vanities_never_depend_on_the_order_and_a_small_corner_vanity_or_a_wc_counter_is_no_tray():
    from wenart.ingest.generic import reading as RDG

    def run(order, room_type="bathroom", tray_size=(0.75, 0.75), signs=None):
        b = _r10_dus()
        b["rooms"][0]["room_type"] = room_type
        tray = b["furniture"][0]
        tray.update(drawn_parts=[], footprint={"center": [9.6263, 12.9523], "size": list(tray_size),
                                               "rotation_deg": 0.0})
        if signs is not None:
            tray["drawn_signs"] = signs
        sink = {"id": "f_sink", "type": "sink_kitchen", "type_method": "rule", "source": "from_documents",
                "room_id": "r_dus", "level_id": "L0", "build": True,
                "footprint": {"center": [9.6263, 12.9523], "size": [0.3, 0.3], "rotation_deg": 0.0}}
        b["furniture"] = [sink, tray] + b["furniture"][1:] if order else [tray, sink] + b["furniture"][1:]
        RDG.wet_room_vanities(_Build(b))
        by = {f["id"]: f for f in b["furniture"]}
        return by["f_tray"]["type"], by["f_sink"]["type"], by["f_sink"].get("build"), by["f_tray"].get("build")
    # 5a4 (B2): the sink read inside the tray-counter is the tray's drain corner, not built, in both orders
    assert run(True)[:3] == run(False)[:3] == ("shower", "sink_kitchen", False)
    # round 5a4 review (M2): a drain with its fall line decides the tray whatever its drawn size (a 0.60 m square takes
    # the nearest real tray); a 0.60 corner vanity (a drain and a quarter-circle front) stays the vanity
    assert run(False, tray_size=(0.6, 0.6))[0] == "shower"
    assert run(False, tray_size=(0.6, 0.6), signs={"drain": True, "quadrant": True})[0] == "washbasin"
    # a WC holds no shower, and an outline with a tray's drain and falls is never a basin: not built, to review
    assert run(False, room_type="wc")[0] == "kitchen_counter" and run(False, room_type="wc")[3] is False


def test_5a3_b4_b9_the_cell_tray_rule_is_logged_as_itself_and_the_placeholder_follows_the_drawings_language():
    from wenart.ingest import fixed_context as FXC
    for raw, want in (("BANYO", "Oda"), ("BATHROOM", "Room")):
        room = {"id": "r_c", "level_id": "L0", "label": "Room", "label_raw": None, "room_type": "unknown",
                "polygon": [[0, 0], [1.2, 0], [1.2, 1.2], [0, 1.2]]}
        other = {"id": "r_o", "level_id": "L0", "label": raw.title(), "label_raw": raw, "room_type": "bathroom",
                 "polygon": [[5, 0], [8, 0], [8, 3], [5, 3]]}
        f = {"id": "f_c", "type": "unknown", "type_method": "none", "source": "from_documents", "room_id": "r_c",
             "build": False, "not_built_reason": "untyped (CLAUDE.md: no untyped piece is built)",
             "drawn_signs": {"drain": True}, "footprint": {"center": [0.6, 0.6], "size": [0.9, 0.9],
                                                            "rotation_deg": 0.0}}
        room["label"] = "Oda" if want == "Oda" else "Teknik"
        b = {"rooms": [room, other], "furniture": [f]}
        FXC.wet_cells(b)
        assert f["adjusted_by_ai"]["rule"] == FXC.CELL_RULE and f["evidence"][-1]["rule"] == FXC.CELL_RULE
        assert room["label_placeholder"] == want, raw


def test_5a3_b5_a_sliding_door_read_as_a_window_keeps_its_door_tag_against_a_narrow_swing_door():
    """B5 (the opposite near tie): the tag's own kind wins a near tie only within 0.5 m of the tag's width."""
    from wenart.ingest import tag_binding as TBN
    b = _box_building(lid="L1", z=3.0, order=1)
    b["site"]["outdoor_spaces"] = [{"id": "os_b", "level_id": "L1", "kind": "balcony",
                                   "polygon": [[0, -1.5], [6, -1.5], [6, -0.1], [0, -0.1]]}]
    w = _win("w_slide", "w_s", (2.0, 0.0), 2.6)
    d = {"id": "d_swing", "level_id": "L1", "type": "door", "wall_id": "w_s", "center": [3.3 + 0.25 + 0.45, 0.0],
         "width": 0.9, "height": 2.1, "assumed": ["height"], "evidence": [{"file": "x"}]}
    b["openings"] = [w, d]
    TBN.bind(b, {"L1": [{"text": "CK3 260/240", "x": 3.2, "y": -0.6, "entity": "T1", "layer": "POZ"}]})
    assert (w["type"], w["height"]) == ("door", 2.4) and w["door_tags"] == ["CK3 260/240"]


def test_5a3_b6_door_layer_evidence_into_a_light_well_never_makes_a_door():
    from wenart.ingest import tag_binding as TBN
    b = _box_building(lid="L2", z=6.0, order=2)
    b["rooms"] = [dict(b["rooms"][0], polygon=[[0.1, 0.1], [5.9, 0.1], [5.9, 4.9], [0.1, 4.9]]),
                  {"id": "r_lw", "level_id": "L2", "label": "Aydınlık", "label_raw": "AYDINLIK",
                   "room_type": "shaft", "room_subtype": "light_well",
                   "polygon": [[0.1, -2.9], [5.9, -2.9], [5.9, -0.1], [0.1, -0.1]]}]
    b["walls"] += [_wall("w_ls", (0, -3.0), (6, -3.0), lid="L2"), _wall("w_le", (6, -3.0), (6, 0), lid="L2"),
                   _wall("w_lw", (0, 0), (0, -3.0), lid="L2")]
    b["openings"] = [dict(_win("w1", "w_s", (3.0, 0.0), 2.6, "L2"),
                          evidence=[{"file": "x", "method": "vector", "layer": "KAPI", "entity": "INSERT:AB12/3"}])]
    TBN.bind(b, {"L2": [{"text": "CK3 260/240", "x": 3.0, "y": -0.35, "entity": "T1", "layer": "POZ"}]})
    assert b["openings"][0]["type"] == "window"


def test_5a3_b7_a_mixed_drawing_keeps_both_readings_of_a_glued_four_digit_group():
    from wenart.ingest import tag_binding as TBN
    from wenart.ingest import tag_grammar as TG
    texts = ["K2100/210", "K1290/210", "K1180/240"]
    conv = TG.glued_convention(texts)
    assert conv == {"K": "type_number"} and TG.parse("K1290/210", None, conv).w_alt_cm == 90
    assert TG.glued_convention(["P2100/12"]) is None
    b = _box_building()
    b["walls"].append(_wall("w_i", (0, 2.5), (6, 2.5)))
    b["openings"] = [{"id": "d12", "level_id": "L1", "type": "door", "wall_id": "w_i", "center": [1.5, 2.5],
                      "width": 0.9, "height": 2.1, "assumed": ["height"], "evidence": [{"file": "x"}]},
                     {"id": "d11", "level_id": "L1", "type": "door", "wall_id": "w_i", "center": [4.5, 2.5],
                      "width": 0.8, "height": 2.1, "assumed": ["height"], "evidence": [{"file": "x"}]}]
    TBN.bind(b, {"L1": [{"text": t, "x": x, "y": 2.85, "entity": f"T{k}", "layer": "POZ"}
                        for k, (t, x) in enumerate(zip(texts, (5.9, 1.5, 4.5)))]})
    by = {o["id"]: o for o in b["openings"]}
    assert by["d12"]["door_tags"] == ["K1290/210"] and by["d11"]["height"] == 2.4


def test_5a3_b8_b10_a_word_drawn_in_a_face_is_its_label_and_a_role_name_still_types_the_face_for_its_sense():
    from wenart.ingest import room_names as RN
    from wenart.ingest import rooms as RMS
    from wenart.ingest.model import WallItem
    from wenart.reading_check import sense as SN
    pts = [(0.0, 0.0), (1.4, 0.0), (1.4, 1.3), (0.0, 1.3)]
    walls = [WallItem(start=pts[i], end=pts[(i + 1) % 4], thickness=0.2, box=[], entity=f"w{i}", evidence={})
             for i in range(4)]
    named = RMS.derive_rooms("L0", walls, [], [], None, "x.dxf", unlabelled_label="Oda",
                             face_type=lambda p: ("storage", "named: a face no door reaches|YUKLUK", "Yukluk")).rooms[0]
    assert named["label"] == "Yukluk" and not named.get("label_role") and RN.label_of(named) == "Yukluk"
    well = {"id": "r_w", "label": "Işıklık", "label_raw": None, "label_role": True, "room_type": "shaft",
            "room_subtype": "light_well", "polygon": [[0, 0], [3.3, 0], [3.3, 3.1], [0, 3.1]]}
    dus = {"id": "r_d", "label": "Duş", "label_raw": None, "label_role": True, "room_type": "bathroom",
           "polygon": [[0, 0], [1.0, 0], [1.0, 1.0], [0, 1.0]]}
    assert SN.sense_type(well) == "light_well" and SN.sense_type(dus) == "shower"
    assert SN.sense_type(dict(well, label="Oda", room_subtype="light_well")) == "light_well"


def test_5a3_b12_the_replaced_lessons_are_no_longer_served():
    """B12: UL468 / UL469 (replaced in round 5a2) have the status the lessons tool serves neither to the architect's
    prompt nor to its lesson review ('process')."""
    from wenart.blender import architect_lessons as AL
    by = {x["id"]: x for x in AL.lessons()}
    assert by["UL468"]["status"] == by["UL469"]["status"] == "process"
    text = AL.prompt_text(limit=100000)
    assert by["UL468"]["lesson"] not in text and by["UL469"]["lesson"] not in text
    served = [x["id"] for x in AL.lessons() if x.get("status") in ("open", "rule") and x.get("area") != "process"]
    assert "UL468" not in served and "UL469" not in served


def test_5a3_rooms2_shared_halls_and_split_landings_carry_the_role_and_the_readers_placeholder():
    from wenart.ingest import twins as TW
    rooms = [{"id": "core", "level_id": "L0", "label": "Merdiven", "label_raw": None, "room_type": "stair",
              "label_inferred": {"method": "stair_core"}, "polygon": [[0, 2], [3, 2], [3, 5], [0, 5]]},
             {"id": "land", "level_id": "L0", "label": "Oda", "label_raw": None, "room_type": "hall",
              "polygon": [[0, 0], [3, 0], [3, 1.8], [0, 1.8]]},
             {"id": "s", "level_id": "L0", "label": "Salon", "label_raw": "SALON", "room_type": "living",
              "polygon": [[5, 0], [8, 0], [8, 3], [5, 3]]}]
    TW.shared_halls(rooms, [{"level_id": "L0", "center": [1.5, 1.9], "type": "opening"}])
    hall = rooms[1]
    assert (hall["label"], hall["label_role"], hall["label_placeholder"]) == ("Kat Holü", True, "Oda")
    rooms = [{"id": "core", "level_id": "L0", "label": "Merdiven", "label_raw": None, "room_type": "stair",
              "label_inferred": {"method": "stair_core"}, "evidence": [{"file": "a.dwg"}],
              "polygon": [[0, 0], [4.6, 0], [4.6, 3.5], [0, 3.5]]},
             {"id": "lift", "level_id": "L0", "label": "Asansör", "label_raw": "ASANSÖR", "room_type": "shaft",
              "polygon": [[0.1, 1.9], [1.4, 1.9], [1.4, 3.1], [0.1, 3.1]]}]
    stairs = [{"type": "stair", "level_id": "L0", "footprint": {"center": [3.25, 2.35], "size": [2.7, 2.3],
                                                                "rotation_deg": 0}}]
    TW.split_core_landings(rooms, [], stairs)
    part = rooms[2]
    assert (part["label"], part["label_role"], part["label_placeholder"]) == ("Kat Holü", True, "Oda")


# ====================================================================================================================
# 29 Nov 2026: round 5a4 (one evidence-scored wet-fixture classifier; the case table of every case seen so far)
# ====================================================================================================================

WET_FIXTURE = ROOT / "tests" / "fixtures" / "wet_rooms_20261129.json"


def _wroom(rtype="bathroom", label="Banyo", raw="BANYO"):
    return {"id": "r_ba", "level_id": "L0", "label": label, "label_raw": raw, "room_type": rtype,
            "polygon": [[0, 0], [2.6, 0], [2.6, 2.2], [0, 2.2]]}


def _wpiece(pid, ftype, c, size, method="block_name", rot=0.0, **kw):
    return dict({"id": pid, "type": ftype, "type_method": method, "source": "from_documents", "room_id": "r_ba",
                 "level_id": "L0", "footprint": {"center": list(c), "size": list(size), "rotation_deg": rot},
                 "build": True}, **kw)


def _wuntyped(pid, c, size, parts=(), rot=0.0, signs=None, **kw):
    extra = {"drawn_signs": signs} if signs else {}
    return _wpiece(pid, "unknown", c, size, "none", rot=rot, build=False,
                   not_built_reason="untyped (CLAUDE.md: no untyped piece is built)",
                   evidence=[{"entity": "LINE:1,LINE:2", "method": "vector"}], drawn_parts=list(parts), **extra, **kw)


def _wpart(c, size, rot=0.0, **signs):
    return {"center": list(c), "size": list(size), "rotation_deg": rot, "signs": dict(signs)}


_WC = _wpiece("f_L0_001", "toilet", (2.3, 1.85), (0.38, 0.65), rot=90.0, front_deg=180.0)
_SHOWER = _wpiece("f_L0_002", "shower", (0.45, 1.75), (0.9, 0.9), front_deg=0.0)
_BASIN = _wpiece("f_L0_003", "washbasin", (1.3, 1.95), (0.6, 0.45), front_deg=270.0)
_SHOWER_NE = _wpiece("f_L0_002", "shower", (2.15, 1.75), (0.9, 0.9), front_deg=270.0)


def _members(furn, rtype="bathroom", label="Banyo", raw="BANYO"):
    """``wet_cluster_members`` on a 2.6 x 2.2 m wet room: ``[(piece or '+new', type)]``."""
    import copy

    from wenart.furniture import infer as IF
    b = {"rooms": [_wroom(rtype, label, raw)], "furniture": copy.deepcopy(list(furn)), "openings": [], "walls": [],
         "levels": [{"id": "L0"}], "project": {}}
    out = []
    for p in IF.wet_cluster_members(b):
        out.append((p["piece_id"], p["type"]))
        out += [("+new", m["type"]) for m in p.get("extra_members") or []]
    return out


def _x(pid="f_L0_009", **kw):
    return _wuntyped(pid, **kw)


def _seat_case(furn, part_c, part_s):
    """``wet_cluster_members``' one proposal on a 2.6 x 2.2 m bathroom: (type, seat size, the seat at least half on
    the drawn part)."""
    import copy

    from shapely.geometry import Polygon

    from wenart import geometry as G
    from wenart.furniture import infer as IF
    b = {"rooms": [_wroom()], "furniture": copy.deepcopy(list(furn)), "openings": [], "walls": [],
         "levels": [{"id": "L0"}], "project": {}}
    props = IF.wet_cluster_members(b)
    if len(props) != 1:
        return [(p["piece_id"], p["type"]) for p in props]
    fp = props[0]["footprint"]
    seat = Polygon(G.rotated_rectangle(tuple(fp["center"]), tuple(fp["size"]), fp["rotation_deg"]))
    part = Polygon(G.rotated_rectangle(tuple(part_c), tuple(part_s), 0.0))
    return props[0]["type"], sorted(fp["size"], reverse=True), seat.intersection(part).area >= 0.5 * seat.area


def _signs_case(extra):
    """``symbols.fixture_signs`` of a 0.90 m tray square plus ``extra`` strokes, and the classifier's decision."""
    from shapely.geometry import box

    from wenart.furniture import wet_fixtures as WF
    from wenart.ingest.generic import symbols as SY
    sq = [_seg("s1", [(0, 0), (0.9, 0)]), _seg("s2", [(0.9, 0), (0.9, 0.9)]), _seg("s3", [(0.9, 0.9), (0, 0.9)]),
          _seg("s4", [(0, 0.9), (0, 0)])]
    s = SY.fixture_signs(sq + extra, box(0, 0, 0.9, 0.9))
    d = WF.decide({"center": [0.45, 0.45], "size": [0.9, 0.9], "rotation_deg": 0.0, "signs": s, "own": True},
                  WF.Context())
    return d.type if d.decided else None


def _circle(sid, c, r):
    import math as _m
    pts = [(c[0] + r * _m.cos(a / 16 * _m.pi), c[1] + r * _m.sin(a / 16 * _m.pi)) for a in range(33)]
    return _seg(sid, pts, {"center": c, "radius": r, "start_deg": 0.0, "end_deg": 360.0})


def _vanity_case(order=None, room_type="bathroom", size=(0.75, 0.75), signs=None):
    """``wet_room_vanities`` on real10's 'Duş' with the counter ``size`` and a sink inside it: (tray, sink, built)."""
    from wenart.ingest.generic import reading as RDG
    b = _r10_dus()
    b["rooms"][0]["room_type"] = room_type
    tray = b["furniture"][0]
    tray.update(drawn_parts=[], footprint={"center": [9.6263, 12.9523], "size": list(size), "rotation_deg": 0.0},
                drawn_signs=signs or {"drain": True, "diagonal": True})
    sink = {"id": "f_sink", "type": "sink_kitchen", "type_method": "rule", "source": "from_documents",
            "room_id": "r_dus", "level_id": "L0", "build": True,
            "footprint": {"center": [9.6263, 12.9523], "size": [0.3, 0.3], "rotation_deg": 0.0}}
    if order is None:
        b["furniture"] = [tray] + b["furniture"][1:]
    else:
        b["furniture"] = [sink, tray] + b["furniture"][1:] if order else [tray, sink] + b["furniture"][1:]
    RDG.wet_room_vanities(_Build(b))
    by = {f["id"]: f for f in b["furniture"]}
    return by["f_tray"]["type"], (by["f_sink"]["type"], by["f_sink"].get("build")) if "f_sink" in by else None


def _cell_case(signs, side=1.0, piece=0.8):
    from wenart.ingest import fixed_context as FXC
    room = {"id": "r_c", "level_id": "L0", "label": "Depo", "label_raw": None, "room_type": "storage",
            "label_role": True, "label_placeholder": "Oda", "polygon": [[0, 0], [side, 0], [side, side], [0, side]]}
    f = {"id": "f_c", "type": "unknown", "type_method": "none", "source": "from_documents", "room_id": "r_c",
         "build": False, "not_built_reason": "untyped (CLAUDE.md: no untyped piece is built)", "drawn_signs": signs,
         "footprint": {"center": [side / 2, side / 2], "size": [piece, piece], "rotation_deg": 0.0}}
    return [r["room"] for r in FXC.wet_cells({"rooms": [room], "furniture": [f]})]


def _washer_case(which):
    """rev5a2 wc1_washer: through ``infer_types`` (the group-member rule included)."""
    import copy

    from wenart.furniture import infer as IF
    toilet = _wpiece("f_t", "toilet", (2.3, 1.85), (0.38, 0.65), front_deg=270.0)
    basin = _wpiece("f_w", "washbasin", (1.3, 1.95), (0.6, 0.45), front_deg=270.0)
    washer = _wuntyped("f_a_washer", (0.3, 0.3), (0.6, 0.6))
    named = _wuntyped("f_a_washer", (0.3, 0.3), (0.6, 0.6),
                      type_candidates=[{"type": "washing_machine"}, {"type": "cabinet"}])
    tray = _wuntyped("f_b_tray", (2.15, 0.45), (0.9, 0.9))
    tray2 = _wuntyped("f_tray", (0.5, 0.45), (1.0, 0.9))
    room, furn = _wroom(), {"a": [toilet, basin, washer, tray], "b": [toilet, basin, named],
                            "c": [toilet, basin, named], "d": [toilet, basin, _wuntyped("f_shaft", (0.3, 1.9),
                                                                                        (0.6, 0.6))],
                            "e": [toilet, basin, tray2], "e'": [toilet, basin, tray2]}[which]
    if which in ("c", "e'"):
        room.update(label="Duş", label_raw="DUŞ")
    b = {"rooms": [room], "furniture": copy.deepcopy(furn), "openings": [], "walls": [], "levels": [{"id": "L0"}],
         "project": {}}
    return sorted((p["piece_id"], p["type"]) for p in IF.infer_types(b))


def _b5664():
    """swiss-b5664's 'Banyo': a 1.15 x 0.94 m tray drawn as an X with no drain (a cross on its own outline, a fall line
    on its part) beside a plain 1.80 x 0.61 m outline; ``infer_types``: [(piece, type)] of the bath types."""
    import copy

    from wenart.furniture import infer as IF
    furn = [_WC, _BASIN, _x("f_x", c=(0.58, 0.47), size=(1.15, 0.94), signs={"cross": True},
                            parts=[_wpart((0.58, 0.47), (1.15, 0.94), diagonal=True)]),
            _x("f_c", c=(1.7, 0.305), size=(1.8, 0.61), parts=[_wpart((1.7, 0.305), (1.8, 0.61))])]
    b = {"rooms": [_wroom()], "furniture": copy.deepcopy(furn), "openings": [], "walls": [], "levels": [{"id": "L0"}],
         "project": {}}
    return sorted((p["piece_id"], p["type"]) for p in IF.infer_types(b) if p["type"] in ("shower", "bathtub"))


def _vanity_any():
    from wenart.ingest.generic import reading as RDG
    room = {"id": "r_b", "level_id": "L0", "label": "Banyo", "label_raw": "BANYO", "room_type": "bathroom",
            "polygon": [[0, 0], [3, 0], [3, 3], [0, 3]]}

    def p(pid, t, c, s, m):
        return {"id": pid, "type": t, "type_method": m, "source": "from_documents", "room_id": "r_b", "build": True,
                "footprint": {"center": list(c), "size": list(s), "rotation_deg": 0.0}}
    b = {"rooms": [room], "furniture": [p("f_run", "kitchen_counter", (1.5, 0.3), (2.4, 0.6), "block_name"),
                                         p("f_sink", "sink_kitchen", (1.5, 0.3), (0.8, 0.5), "block_name"),
                                         p("f_ai", "kitchen_counter", (0.3, 1.5), (0.6, 1.8), "ai_two_pass")]}
    RDG.wet_room_vanities(_Build(b))
    return sorted((f["id"], f["type"]) for f in b["furniture"])


def _real(project, rooms, passes=3, through="members"):
    """The fixture's rooms of a real reading (the wet rule's typing undone) through ``passes`` rounds of the
    pipeline's inference (``infer_types`` and ``apply_inferences``, or the cell rule): {piece id: (type, size)}."""
    import json

    from wenart.furniture import infer as IF
    from wenart.ingest import fixed_context as FXC
    data = json.loads(WET_FIXTURE.read_text(encoding="utf-8"))[project]
    b = {"rooms": [r for r in data["rooms"] if r["id"] in rooms], "furniture": data["furniture"], "openings": [],
         "walls": [], "levels": data["levels"], "project": {}}
    b["furniture"] = [f for f in b["furniture"] if f.get("room_id") in rooms]
    if through == "cells":
        FXC.wet_cells(b)
    else:
        for _k in range(passes):
            props = IF.infer_types(b)
            if not props:
                break
            b = IF.apply_inferences(b, props)
    return {f["id"]: (f["type"], [round(float(v), 2) for v in f["footprint"]["size"]]) for f in b["furniture"]
            if f.get("build") is not False}, b


def _real_case(name):
    if name == "real10 Duş":
        got, _b = _real("real10", ["r_L0_dus"])
        return sorted(t for t, _s in got.values())
    if name == "real10 Duş places":
        got, b = _real("real10", ["r_L0_dus"])
        return sorted((f["type"], tuple(round(v, 1) for v in f["footprint"]["center"])) for f in b["furniture"]
                      if f.get("build") is not False)
    if name == "real10 Banyo":
        got, _b = _real("real10", ["r_L0_banyo"])
        return sorted((t, tuple(s)) for t, s in got.values() if t == "bathtub")
    if name == "real10 L-1 Banyo":
        got, b = _real("real10", ["r_L-1_banyo"])
        heater = next(f for f in b["furniture"] if any("SOHBEN" in str(t.get("text")).upper()
                                                       for t in f.get("drawn_texts") or []))
        return sum(1 for t, _s in got.values() if t == "washbasin"), heater["type"] != "washbasin"
    if name == "real10 Lav.-w.c":
        got, _b = _real("real10", ["r_L0_lav_w_c"])
        return sorted(t for t, _s in got.values() if t in ("shower", "bathtub"))
    if name == "real17 Banyo":
        got, b = _real("real17", ["r_L1_banyo"])
        return [(f["type"], [round(v, 2) for v in f["footprint"]["center"]], [round(float(v), 2) for v in
                                                                              f["footprint"]["size"]])
                for f in b["furniture"] if f.get("type") in ("shower", "bathtub") and f.get("build") is not False]
    if name == "real15 cell":
        got, b = _real("real15", ["r_L0_teknik_hacim"], through="cells")
        room = b["rooms"][0]
        return room["label"], room["room_type"], sorted(t for t, _s in got.values())
    raise KeyError(name)


def _pending_case(project, rooms):
    """Open point 1 (round 5a4): a reading without answers, where every drawn piece of the room waits for its AI
    question: one pass of the pipeline's inference (``pipeline._infer_types``) on the fixture's rooms. Returns (the
    built wet types, the pieces whose question was withdrawn)."""
    import json
    from types import SimpleNamespace

    from wenart.ingest import pipeline as PL
    data = json.loads(WET_FIXTURE.read_text(encoding="utf-8"))[project]
    b = {"rooms": [r for r in data["rooms"] if r["id"] in rooms], "openings": [], "walls": [], "levels": data["levels"],
         "project": {}, "conflicts": [], "needs_review": [],
         "furniture": [f for f in data["furniture"] if f.get("room_id") in rooms]}
    keys = {f["id"]: f"sym_{f['id']}" for f in b["furniture"]}
    report = {"questions": [{"key": k} for k in keys.values()], "pending": list(keys.values())}
    items = [SimpleNamespace(details={"candidate_key": k}, element_id=pid) for pid, k in keys.items()]
    work = SimpleNamespace(extraction=SimpleNamespace(report=report, furniture=items))
    warns: list = []
    build = SimpleNamespace(building=b, generic=[work], furniture_works=[], raw_conflicts=[], reading={},
                            code_typed={}, code_typed_methods={}, warn=warns.append)
    PL._infer_types(build)
    built = sorted(f["type"] for f in build.building["furniture"] if f.get("build") is not False
                   and f["type"] in ("shower", "bathtub", "washbasin", "toilet"))
    asked = set(report["pending"])
    return built, sorted(pid for pid, k in keys.items() if k not in asked)


def _question_case(parts, texts, room_type, size):
    """The question facts of a candidate with its drawn parts and the words inside it (``core._wet_question_types``
    through ``wet_fixtures.question_types``): (offered by its size alone, the facts' choices)."""
    from wenart.furniture import wet_fixtures as WF
    from wenart.recognition import symbols as RS
    cand = {"key": "k", "footprint": {"center": [0.0, 0.0], "size": list(size), "rotation_deg": 0.0},
            "room_label": "Duş", "room_type": room_type}
    extra = WF.question_types(parts, texts, room_type, size)
    if extra:
        cand["extra_choices"] = extra
    return RS.choices_for(size), RS.question_facts(cand)["choices"]


def _door_tag_case(texts):
    """Point 5 (round 5a4): a plain 1.71 x 0.90 m box in a bathroom that misses its bath, with ``texts`` inside it:
    the classifier's decided type (None below the margin) and its bathtub score."""
    from wenart.furniture import wet_fixtures as WF
    c = {"center": [0.855, 0.45], "size": [1.71, 0.9], "rotation_deg": 0.0, "signs": {}, "own": True,
         "texts": [{"text": t} for t in texts]}
    d = WF.decide(c, WF.Context(missing=frozenset({"bath", "basin", "wc"})))
    return (d.type if d.decided else None), d.scores.get("bathtub")


def _real_door_tag():
    """real10 'Lav.-w.c' f_L0_069 (1.71 x 0.90 m with '80/210' inside): every candidate's bathtub score."""
    import json

    from wenart.furniture import wet_fixtures as WF
    data = json.loads(WET_FIXTURE.read_text(encoding="utf-8"))["real10"]
    room = next(r for r in data["rooms"] if r["id"] == "r_L0_lav_w_c")
    piece = next(f for f in data["furniture"] if f["id"] == "f_L0_069")
    ctx = WF.room_context({"rooms": [room]}, room, [])
    return [(WF.decide(c, ctx).decided and WF.decide(c, ctx).type, (WF.decide(c, ctx).scores.get("bathtub") or 0) < 2)
            for c in WF.candidates(piece)]


def _texts_piece(size, texts, ftype="unknown", method="none", signs=None, parts=()):
    """A drawn piece of ``size`` (m) with ``texts`` written inside it (``drawn_texts``)."""
    return _wpiece("f_L0_020", ftype, (1.0, 1.0), size, method, drawn_signs=signs or {}, drawn_parts=list(parts),
                   drawn_texts=[{"id": f"T{k}", "text": x, "pos": [1.0, 1.0]} for k, x in enumerate(texts)])


def _veto_case(size, texts, ftypes, signs=None, parts=()):
    """Review M1 / point 7: which of ``ftypes`` the texts inside a piece of ``size`` rule out (``infer.text_vetoes``),
    and the notes kinds."""
    from wenart.furniture import infer as IF
    from wenart.furniture import wet_fixtures as WF
    f = _texts_piece(size, texts, signs=signs, parts=parts)
    return [t for t in ftypes if IF.text_vetoes(f, t)], sorted({n["kind"] for n in WF.piece_text_notes(f)})


def _ai_over_text_case(size, texts, ftype):
    """Review M1: does ``reading.ai_types_against_texts`` drop the AI type ``ftype`` of a piece of ``size``?"""
    from wenart.ingest.generic import reading as RDG
    f = _texts_piece(size, texts, ftype, "ai_two_pass")
    b = {"rooms": [_wroom()], "furniture": [f]}
    return RDG.ai_types_against_texts(_Build(b)) == ["f_L0_020"]


def _offer_case(size, texts, room_type="bathroom", parts=()):
    """Review M1 / point 5: the extra choices a piece of ``size`` offers (``wet_fixtures.question_types``)."""
    from wenart.furniture import wet_fixtures as WF
    return WF.question_types(list(parts), texts, room_type, size)


def _facts_case(size, extra):
    """Review point 5: are the question facts of a piece unchanged by extra choices that add nothing?"""
    from wenart.recognition import symbols as RS
    cand = {"key": "k", "footprint": {"center": [0.0, 0.0], "size": list(size), "rotation_deg": 0.0},
            "room_label": "Banyo", "room_type": "bathroom"}
    return RS.question_facts(dict(cand, extra_choices=list(extra))) == RS.question_facts(cand)


def _tie_case():
    """Review point 4: real10 L-1 'Banyo' heater ('ELK.SOHBEN' inside) whose two passes said washbasin and
    washing_machine, the room's basin and WC not yet typed: ``reading.tie_break`` types it neither."""
    import copy
    import json
    from types import SimpleNamespace

    from wenart.ingest.generic import reading as RDG
    data = json.loads(WET_FIXTURE.read_text(encoding="utf-8"))["real10"]
    room = next(r for r in data["rooms"] if r["id"] == "r_L-1_banyo")
    furn = [copy.deepcopy(f) for f in data["furniture"] if f.get("room_id") == room["id"]]
    heater = next(f for f in furn if f["id"] == "f_L-1_058")
    heater["type_candidates"] = [{"type": "washbasin", "pass": 1, "model_key": "a", "confidence": 0.8, "reason": "a basin"},
                                 {"type": "washing_machine", "pass": 2, "model_key": "b", "confidence": 0.8,
                                  "reason": "a washer"}]
    b = {"rooms": [room], "furniture": furn, "openings": [], "walls": [], "levels": data["levels"], "project": {},
         "conflicts": []}
    build = SimpleNamespace(building=b, raw_conflicts=[], warn=lambda *a: None, conflict=lambda *a, **k: None)
    RDG.tie_break(build, {}, pending=())
    return heater["type"]


def _vanity_tray_case(no_parts=False):
    """Review M2: real10's 'Duş' with its tray read as a 0.75 x 0.62 m counter leg (a drain and a fall line) and a
    second leg left unbuilt, the WC typed: the tray is the shower on the nearest real tray, no basin is made of it."""
    from wenart.ingest.generic import reading as RDG
    b = _r10_dus()
    b["furniture"] = b["furniture"][:2]
    if no_parts:
        b["furniture"][0]["drawn_parts"] = []
    RDG.wet_room_vanities(_Build(b))
    tray = b["furniture"][0]
    return tray["type"], sorted(tray["footprint"]["size"]), tray["drawn_footprint"]["size"]


def _two_basins_case():
    """Review M2: one drawn basin read twice (a seated washbasin and a vanity basin on the same spot) is one basin; a
    shower room with a drawn tray and no shower is listed."""
    from wenart.ingest.generic import reading as RDG
    b = _r10_dus()
    seated = _wpiece("f_b1", "washbasin", (8.0, 13.6), (0.57, 0.44), "inferred", room_id="r_dus",
                     evidence=[{"method": "vector", "classifier": {"type": "washbasin"}}])
    vanity = _wpiece("f_b2", "washbasin", (8.05, 13.62), (0.6, 0.45), "inferred", room_id="r_dus",
                     evidence=[{"method": "vector"}])
    b["furniture"] += [seated, vanity]
    build = _Build(b)
    RDG.wet_room_checks(build)
    by = {f["id"]: f for f in b["furniture"]}
    listed = [n["kind"] for n in b.get("needs_review") or []]
    return by["f_b1"]["build"], by["f_b2"]["build"], listed


def _technical_case():
    """Review point 3: a piece both passes called technical equipment keeps its reason in the building, Argus C4
    counts it explained, and it stays an obstacle for the solver."""
    from wenart.audit import conservation as CO
    from wenart.furniture import solver as SO
    from wenart.recognition import symbols as RS
    from wenart.report import final as FIN
    f = _texts_piece((0.65, 0.6), ["ELK.SOHBEN"])
    f.update(build=False, not_built_reason=RS.TECHNICAL_NOTE, equipment="technical",
             evidence=[{"method": "vector", "entity": "LINE:1"}])
    c4 = [x for x in CO.untyped({"furniture": [f]}) if x.get("check") == "C4"]
    return FIN.not_built_text(f) == RS.TECHNICAL_NOTE, not c4, SO.untyped_unbuilt(f)


def _wc_ramp_case(side_gap):
    """Review point 9: real09's wall-hung WC: the bowl (0.48 x 0.33 m, rounded, its drain) with its short side 0.128 m
    from its wall (the cistern frame) and a long side ``side_gap`` m from a side wall: the decision."""
    from wenart.furniture import wet_fixtures as WF
    from shapely.geometry import Polygon
    room = Polygon([(0, 0), (2.0, 0), (2.0, 2.0), (0, 2.0)])
    c = {"center": [0.128 + 0.238, side_gap + 0.166], "size": [0.476, 0.332], "rotation_deg": 0.0,
         "signs": {"curved": True, "drain": True}}
    d = WF.decide(c, WF.Context(room_poly=room, missing=frozenset({"wc", "basin"}), filled=frozenset({"bath"})))
    return d.type if d.decided else None


_A2 = [_WC, _SHOWER]                 # a2_break: WC and shower typed, the basin missing
_TB = [_WC, _BASIN]                  # WC and basin typed, the bath missing
_SB = [_SHOWER_NE, _BASIN]           # shower and basin typed, the WC missing
CASES = [
    # rev5a4 a2_break: no non-fixture outline is ever a basin, a WC or a tray
    ("a2-1 counter with two cabinet doors", lambda: _members(_A2 + [_x(c=(1.2, 0.275), size=(1.0, 0.55), parts=[
        _wpart((0.95, 0.27), (0.48, 0.5)), _wpart((1.45, 0.27), (0.48, 0.5))])]), []),
    ("a2-1b cabinet door holding the basin's drain", lambda: _members(_A2 + [_x(c=(1.2, 0.275), size=(1.0, 0.55),
                                                                                parts=[_wpart((0.95, 0.27), (0.48, 0.5),
                                                                                              drain=True),
                                                                                       _wpart((1.45, 0.27),
                                                                                              (0.48, 0.5))])]), []),
    ("a2-2 mirror rectangle", lambda: _members(_A2 + [_x(c=(1.3, 0.15), size=(0.6, 0.3),
                                                          parts=[_wpart((1.3, 0.15), (0.6, 0.3))])]), []),
    ("a2-3 tile with a floor drain", lambda: _members(_A2 + [_x(c=(1.3, 0.15), size=(0.3, 0.3),
                                                                parts=[_wpart((1.3, 0.15), (0.3, 0.3), drain=True)])]),
     []),
    ("a2-3b 0.6 tile with a drain in a corner", lambda: _members(_A2 + [_x(c=(2.3, 0.3), size=(0.6, 0.6), parts=[
        _wpart((2.3, 0.3), (0.6, 0.6), drain=True)])]), []),
    ("a2-4 drain grate off the wall", lambda: _members(_A2 + [_x(c=(1.3, 0.2), size=(0.3, 0.3), parts=[
        _wpart((1.3, 0.2), (0.3, 0.3), drain=True)])]), []),
    ("a2-5 niche", lambda: _members(_A2 + [_x(c=(1.3, 0.15), size=(0.6, 0.3), parts=[_wpart((1.3, 0.15),
                                                                                           (0.6, 0.3))])]), []),
    ("a2-6 washer with rounded corners", lambda: _members(_A2 + [_x(c=(1.3, 0.3), size=(0.6, 0.6), parts=[
        _wpart((1.3, 0.3), (0.6, 0.6), curved=True)])]), []),
    ("a2-6b washer with knob circles", lambda: _members(_A2 + [_x(c=(1.3, 0.3), size=(0.6, 0.6), parts=[
        _wpart((1.3, 0.3), (0.6, 0.6), drain=True)])]), []),
    ("a2-7 a second WC symbol with the WC typed", lambda: _members(_TB + [_x(c=(0.5, 1.0), size=(0.5, 0.8), parts=[
        _wpart((0.5, 1.25), (0.5, 0.3)), _wpart((0.15, 1.0), (0.5, 0.36), curved=True)])]), []),
    ("a2-8 tray and bidet with the WC typed", lambda: _members(_TB + [_x(c=(1.0, 1.0), size=(1.6, 0.9), parts=[
        _wpart((0.45, 0.45), (0.9, 0.9), drain=True, diagonal=True),
        _wpart((1.6, 0.27), (0.55, 0.38), rot=90.0, curved=True)])]), [("f_L0_009", "shower")]),
    ("a2-9 corner oval with the basin typed is no WC", lambda: _members(_SB + [_x(c=(0.3, 0.2), size=(0.6, 0.4),
                                                                                  parts=[_wpart((0.3, 0.2), (0.6, 0.4),
                                                                                                curved=True)])]), []),
    ("a2-10 corner oval, basin missing: ambiguous", lambda: _members([_WC, _wpiece(
        "f_L0_002", "shower", (2.15, 0.45), (0.9, 0.9), front_deg=90.0), _x(c=(0.3, 0.2), size=(0.6, 0.4), parts=[
            _wpart((0.3, 0.2), (0.6, 0.4), curved=True)])]), []),
] + [
    (f"a2-11 corner WC bowl {sz}: ambiguous", (lambda sz=sz: _members(_SB + [_x(
        c=(0.18, sz[0] / 2), size=(sz[1], sz[0]), parts=[_wpart((0.18, sz[0] / 2), sz, rot=90.0, curved=True)])])), [])
    for sz in ((0.48, 0.36), (0.55, 0.38), (0.53, 0.36))
] + [
    (f"a2-11b WC bowl {sz} with its short side on the wall", (lambda sz=sz: _members(_SB + [_x(
        c=(sz[0] / 2, 1.0), size=sz, parts=[_wpart((sz[0] / 2, 1.0), sz, curved=True)])])), [("f_L0_009", "toilet")])
    for sz in ((0.48, 0.36), (0.55, 0.38), (0.53, 0.36))
] + [
    # rev5a4 a1_plain: the common tray and tub drawings
    ("a1-T1 tray: a square with its drain", lambda: _members(_TB + [_x("f_x", c=(0.45, 0.45), size=(0.9, 0.9), parts=[
        _wpart((0.45, 0.45), (0.9, 0.9), drain=True)], signs={"drain": True})]), [("f_x", "shower")]),
    ("a1-T1' the same with no drawn part", lambda: _members(_TB + [_x("f_x", c=(0.45, 0.45), size=(0.9, 0.9),
                                                                      signs={"drain": True})]), [("f_x", "shower")]),
    ("a1-T2 an X tray with its centre drain", lambda: _members(_TB + [_x("f_x", c=(0.45, 0.45), size=(0.9, 0.9), parts=[
        _wpart((0.45, 0.45), (0.9, 0.9), drain=True, cross=True)], signs={"drain": True, "cross": True})]),
     [("f_x", "shower")]),
    ("a1-T3 a straight tub with its inner rim", lambda: _members(_TB + [_x("f_x", c=(0.85, 0.375), size=(1.7, 0.75),
                                                                          parts=[_wpart((0.85, 0.375), (1.7, 0.75)),
                                                                                 _wpart((0.85, 0.375), (1.5, 0.55))])]),
     [("f_x", "bathtub")]),
    ("a1-T3' the tub with no drawn part", lambda: _members(_TB + [_x("f_x", c=(0.85, 0.375), size=(1.7, 0.75))]),
     [("f_x", "bathtub")]),
    ("a1-T4 a tray with its inner square and drain", lambda: _members(_TB + [_x("f_x", c=(0.45, 0.45), size=(0.9, 0.9),
                                                                               parts=[_wpart((0.45, 0.45), (0.9, 0.9),
                                                                                             drain=True),
                                                                                      _wpart((0.45, 0.45), (0.8, 0.8),
                                                                                             drain=True)],
                                                                               signs={"drain": True})]),
     [("f_x", "shower")]),
    # rev5a4 b1_fall_to_drain: a fall line ending at the drain keeps the drain; an X with its drain is a tray
    ("b1 fall line to the drain's centre", lambda: _signs_case([_seg("d", [(0.05, 0.05), (0.45, 0.45)]),
                                                                 _circle("c", (0.45, 0.45), 0.04)]), "shower"),
    ("b1 fall line to the drain's edge", lambda: _signs_case([_seg("d", [(0.05, 0.05), (0.42, 0.42)]),
                                                               _circle("c", (0.45, 0.45), 0.04)]), "shower"),
    ("b1 an X through the centre drain", lambda: _signs_case([_seg("d1", [(0.05, 0.05), (0.85, 0.85)]),
                                                               _seg("d2", [(0.85, 0.05), (0.05, 0.85)]),
                                                               _circle("c", (0.45, 0.45), 0.04)]), "shower"),
    ("b1 four fall lines to the centre drain", lambda: _signs_case(
        [_seg("a", [(0.05, 0.05), (0.45, 0.45)]), _seg("b", [(0.85, 0.05), (0.45, 0.45)]),
         _seg("c2", [(0.85, 0.85), (0.45, 0.45)]), _seg("d3", [(0.05, 0.85), (0.45, 0.45)]),
         _circle("c", (0.45, 0.45), 0.04)]), "shower"),
    ("b1 an X with no drain is a shaft", lambda: _signs_case([_seg("d1", [(0.05, 0.05), (0.85, 0.85)]),
                                                               _seg("d2", [(0.85, 0.05), (0.05, 0.85)])]), "none"),
    # probe_vanity (1)-(3b)
    ("vanity-1 tray first: the sink is its drain corner", lambda: _vanity_case(False),
     ("shower", ("sink_kitchen", False))),
    ("vanity-1 sink first", lambda: _vanity_case(True), ("shower", ("sink_kitchen", False))),
    ("vanity-2 a 0.60 corner vanity is no tray", lambda: _vanity_case(None, size=(0.6, 0.6),
                                                                       signs={"drain": True, "quadrant": True}),
     ("washbasin", None)),
    ("vanity-2b the same in a WC", lambda: _vanity_case(None, "wc", (0.6, 0.6), {"drain": True, "quadrant": True}),
     ("washbasin", None)),
    ("vanity-3 a shaft's X with a pipe in a closet", lambda: _cell_case({"cross": True, "drain": True}), []),
    ("vanity-3b a box with one diagonal", lambda: _cell_case({"diagonal": True}), []),
    # rev5a3 probe_cluster, r10_shaft_cell
    ("cluster-a an X with its drain at tray size in a bathroom", lambda: _members(_TB + [_x(
        "f_x", c=(0.4, 0.4), size=(0.8, 0.8), signs={"cross": True, "drain": True})]), [("f_x", "shower")]),
    ("cluster-b a bare 0.8 box: the AI decides", lambda: _members(_TB + [_x("f_x", c=(0.4, 0.4), size=(0.8, 0.8))]),
     []),
    ("cluster-b2 a bare 0.7 box: the AI decides", lambda: _members(_TB + [_x("f_x", c=(0.35, 0.35),
                                                                              size=(0.7, 0.7))]), []),
    ("cluster-c real17-like cluster: the tray part", lambda: _members([_WC, _wpiece(
        "f_wb", "washbasin", (0.5, 0.2), (0.45, 0.35), method="group_member"), _x(
        "f_cl", c=(0.975, 0.405), size=(1.95, 0.81), signs={"drain": True, "quadrant": True},
        parts=[_wpart((1.545, 0.405), (0.81, 0.81), drain=True, quadrant=True)])]), [("f_cl", "shower")]),
    # round 5a4 review (M2): a drain with fall lines decides the tray whatever its drawn size: the 0.66 x 0.62 m part
    # takes the nearest real tray (0.80 m) seated on it, at least half on the drawn part, no tub
    ("cluster-d a 0.66 tray part in a 1.4 cluster: the nearest real tray on it", lambda: _seat_case(
        _TB + [_x("f_cl2", c=(1.9, 0.45), size=(1.4, 0.9), parts=[_wpart((2.29, 0.33), (0.66, 0.62), drain=True,
                                                                          diagonal=True)])], (2.29, 0.33), (0.66, 0.62)),
     ("shower", [0.8, 0.8], True)),
    ("r10 shaft cell: 0.36 m2 is no shower cell", lambda: _cell_case({"drain": True}, side=0.6, piece=0.72), []),
    # rev5a2 wc1_washer (and _any): through infer_types
    ("washer-a a bare tray beside a washer", lambda: _washer_case("a"), [("f_b_tray", "shower")]),
    ("washer-b the AI named the washer", lambda: _washer_case("b"), []),
    ("washer-c the same in a 'DUŞ'", lambda: _washer_case("c"), []),
    ("washer-d a shaft box", lambda: _washer_case("d"), []),
    ("washer-e a 1.0 x 0.9 tray in a 'BANYO'", lambda: _washer_case("e"), [("f_tray", "shower")]),
    ("washer-e' the same in a 'DUŞ'", lambda: _washer_case("e'"), [("f_tray", "shower")]),
    # rev5a2 vanity_any (WET2-5), banyo_word (WET2-3)
    ("vanity_any: the block-named run stays, the AI's counter is the vanity", _vanity_any,
     [("f_ai", "washbasin"), ("f_run", "kitchen_counter"), ("f_sink", "sink_kitchen")]),
] + [
    (f"banyo_word {lab}", (lambda lab=lab, raw=raw: _members(_TB + [_x("f_c", c=(1.2, 0.6), size=(2.4, 1.2))],
                                                               label=lab, raw=raw)), [])
    for lab, raw in (("Banyo", "BANYO"), ("Duş", "DUŞ"), ("Bathroom", "BATHROOM"), ("Banyo / Duş", "BANYO / DUŞ"))
] + [
    # the bench's swiss-b5664 (round 5a4 gate): an X tray with no drain is typed by the size inference as before; a
    # plain shallow 1.80 x 0.61 m outline is no tub by the classifier (below the margin)
    ("b5664 an X tray with no drain: the size inference's shower", lambda: _b5664(), [("f_x", "shower")]),
    ("b5664 a plain shallow 1.80 x 0.61 outline: no tub", lambda: _members(_TB + [_x(
        "f_c", c=(0.9, 0.305), size=(1.8, 0.61), parts=[_wpart((0.9, 0.305), (1.8, 0.61))])]), []),
] + [
    # real parts (tests/fixtures/wet_rooms_20261129.json, from fresh readings with the wet rule's typing undone)
    ("real10 Duş: shower on the tray, basin on the west oval, WC on its bowl", lambda: _real_case("real10 Duş"),
     ["shower", "toilet", "washbasin"]),
    ("real10 Banyo: the 1.55 x 0.70 tub", lambda: _real_case("real10 Banyo"), [("bathtub", (1.55, 0.7))]),
    ("real10 L-1 Banyo: one basin, the heater no basin", lambda: _real_case("real10 L-1 Banyo"), (1, True)),
    ("real10 Lav.-w.c: no shower, no bath", lambda: _real_case("real10 Lav.-w.c"), []),
    ("real17 Banyo: the shower on the 0.81 tray", lambda: _real_case("real17 Banyo"),
     [("shower", [13.52, 8.97], [0.81, 0.81])]),
    ("real15 r_L0_teknik_hacim: a 'Duş' with its shower", lambda: _real_case("real15 cell"),
     ("Duş", "bathroom", ["shower"])),
] + [
    # round 5a4 fix-up, open point 1: every piece of the room waits for the AI (a reading without answers): the bath
    # its drawn tray or tub decided anchors the set in the same pass; the basin and the WC follow; their questions go
    ("pending real10 Duş: shower, basin and WC in one pass, their questions withdrawn",
     lambda: _pending_case("real10", ["r_L0_dus"]),
     (["shower", "toilet", "washbasin"], ["f_L0_057", "f_L0_058", "f_L0_059"])),
    ("pending real10 Banyo: tub, basin and WC in one pass; the heater, the tile and the outer oval keep theirs",
     lambda: _pending_case("real10", ["r_L0_banyo"]),
     (["bathtub", "toilet", "washbasin"], ["f_L0_050", "f_L0_063", "f_L0_077"])),
    ("pending real10 L-1 Banyo: one basin, the heater keeps its question",
     lambda: _pending_case("real10", ["r_L-1_banyo"]),
     (["bathtub", "toilet", "washbasin"], ["f_L-1_027", "f_L-1_059", "f_L-1_060"])),
    ("pending real10 Lav.-w.c: no anchor, nothing typed, every question kept",
     lambda: _pending_case("real10", ["r_L0_lav_w_c"]), ([], [])),
    # probe_cluster (c) from the drawing: a basin drawn as a sub-outline of the cluster is its extra member; (c) above
    # draws none (its basin is a piece of its own, typed), so its basin stays out
    ("cluster-c2 the cluster with a drawn basin oval, nothing typed: the tray and the basin",
     lambda: _members([_x("f_cl", c=(0.975, 0.405), size=(1.95, 0.81), signs={"drain": True, "quadrant": True},
                          parts=[_wpart((1.545, 0.405), (0.81, 0.81), drain=True, quadrant=True),
                                 _wpart((0.5, 0.175), (0.45, 0.35), curved=True)])]),
     [("f_cl", "shower"), ("+new", "washbasin")]),
    ("cluster-c3 the same with no tray part: nothing opens the set", lambda: _members([_x(
        "f_cl", c=(0.975, 0.405), size=(1.95, 0.81), parts=[_wpart((0.5, 0.175), (0.45, 0.35), curved=True)])]), []),
    # the questions: a cluster holding a basin's oval offers the basin; the heater's word offers technical equipment;
    # a piece with neither keeps its choices
    ("question: the 'Duş' cluster offers the basin its oval fits", lambda: tuple(
        "washbasin" in ch for ch in _question_case([_wpart((0.3, 0.25), (0.57, 0.44), curved=True)], [], "bathroom",
                                                   (2.45, 1.4))), (False, True)),
    ("question: 'ELK.SOHBEN' offers technical_equipment", lambda: tuple(
        "technical_equipment" in ch for ch in _question_case([], ["ELK.SOHBEN"], "bathroom", (0.65, 0.6))),
     (False, True)),
    ("question: no word, no part: the size's choices", lambda: (lambda a, b: a == b)(
        *_question_case([], ["245"], "bathroom", (0.65, 0.6))), True),
    # point 5: a door tag inside an outline counts against every fixture type
    ("door tag: a plain 1.71 x 0.90 box with '80/210' is no bathtub", lambda: _door_tag_case(["80/210"]), (None, 1.0)),
    ("door tag: the same box with no tag is the bath", lambda: _door_tag_case([]), ("bathtub", 3.0)),
    ("door tag: real10 'Lav.-w.c' f_L0_069 scores no bathtub", _real_door_tag, [(False, True)]),
] + [
    # round 5a4 review M1: a text names a piece only when the piece fits the type it names; else it is a note
    ("M1 a heater word at a 2.00 x 0.99 tub's end vetoes nothing", lambda: _veto_case(
        (2.0, 0.9865), ["E.ŞOFBEN"], ["bathtub", "shower", "technical"]), ([], ["mounted_over"])),
    ("M1 the AI's bathtub with a heater word at its end stands", lambda: _ai_over_text_case(
        (2.0, 0.9865), ["E.ŞOFBEN"], "bathtub"), False),
    ("M1 the AI's washbasin on a 0.65 x 0.60 heater box goes", lambda: _ai_over_text_case(
        (0.65, 0.6), ["ELK.SOHBEN"], "washbasin"), True),
    ("M1 a heater word over real15's 0.89 x 0.87 tray: no veto", lambda: _veto_case(
        (0.89, 0.87), ["E.ŞOFBEN"], ["shower"]), ([], ["mounted_over"])),
    ("M1 a heater word in real09's WC cluster with its bowl: no veto", lambda: _veto_case(
        (0.8, 0.657), ["elek. şoh."], ["toilet"], parts=[_wpart((1.0, 1.0), (0.476, 0.332), curved=True, drain=True)]),
     ([], ["mounted_over"])),
    ("M1 'H. KOMBİ' on real15's 5.75 m counter run vetoes nothing", lambda: _veto_case(
        (5.75, 0.48), ["H. KOMBİ"], ["kitchen_counter"]), ([], ["mounted_over"])),
    ("M1 the 5.75 m counter offers no technical_equipment", lambda: _offer_case((5.75, 0.48), ["H. KOMBİ"], "kitchen"),
     []),
    ("M1 a 2.00 x 1.73 m bathroom cluster with a heater word offers none", lambda: _offer_case(
        (2.0, 1.73), ["ELK.SOHBEN"]), []),
    ("M1 the 0.65 x 0.60 heater box offers technical_equipment", lambda: _offer_case((0.65, 0.6), ["ELK.SOHBEN"]),
     ["technical_equipment"]),
    # point 7: the drawing's abbreviations; a bay labelled for an appliance takes no sink
    ("p7 'elek. şoh.', 'ELEK.ŞOH.', 'Ç.M.', 'B.M.', 'cm'", lambda: [
        __import__("wenart.furniture.wet_fixtures", fromlist=["x"]).text_types([w])
        for w in ("elek. şoh.", "ELEK.ŞOH.", "Ç.M.", "B.M.", "120 cm")],
     [["technical"], ["technical"], ["washing_machine"], ["dishwasher"], []]),
    ("p7 real14's 1.28 x 0.54 washer and boiler bay takes no sink", lambda: _veto_case(
        (1.2849, 0.5393), ["Ç.M.", "H.KOMBİ."], ["sink_kitchen", "kitchen_counter"]),
     (["sink_kitchen"], ["bay_label", "mounted_over"])),
    ("p7 real14's 0.58 x 0.48 dishwasher bay takes no sink", lambda: _veto_case(
        (0.5826, 0.4786), ["B.M."], ["sink_kitchen"]), (["sink_kitchen"], [])),
    # point 4: the tie-break reads the text too
    ("p4 the heater with answers washbasin / washing_machine stays untyped", _tie_case, "unknown"),
    # point 5: a question re-hashes only when its choices change; a tub's end is no basin
    ("p5 extra choices the size already offers leave the facts alone", lambda: _facts_case((0.57, 0.44), ["washbasin"]),
     True),
    ("p5 real06's 2.54 x 1.01 tub with its 1.19 x 0.54 end offers no basin", lambda: _offer_case(
        (2.544, 1.0076), [], parts=[_wpart((0.0, 0.0), (1.189, 0.544), drain=True, quadrant=True, curved=True)]), []),
    # point 6: a size text matching the piece's sizes is its size label; one door-tag definition
    ("p6 '75/180' on a 1.80 x 0.75 tub, '100/200' on a 2.00 x 1.00 one: size labels", lambda: [
        __import__("wenart.furniture.wet_fixtures", fromlist=["x"]).door_tag(x, s)
        for x, s in (("75/180", (1.8, 0.75)), ("100/200", (2.0, 1.0)), ("80/210", (1.7, 0.75)), ("80/190", None))],
     [False, False, True, True]),
    ("p6 the reader, the architect and the profile share the door-tag height", lambda: (
        __import__("wenart.blender.architect_actions", fromlist=["x"]).DOOR_TAG_MIN_H_CM,
        __import__("wenart.datasets.turkish_profile", fromlist=["x"]).text_kind("150/190", None)), (180, "door_tag")),
    # M2: a drain with fall lines is a tray whatever its size; no basin of a tray; one drawn basin is one basin
    ("M2 real10's 0.75 x 0.62 tray leg: the shower on its drawn 0.75 m tray outline", _vanity_tray_case,
     ("shower", [0.75, 0.75], [0.75, 0.6244])),
    ("M2 the same leg with no sub-outline recorded: the nearest real tray (0.80 m)", lambda: _vanity_tray_case(True),
     ("shower", [0.8, 0.8], [0.75, 0.6244])),
    ("M2 real15's 2.05 x 0.99 tub with its drain and its bath screen's diagonal is no tray", lambda: _members(_TB + [_x(
        "f_x", c=(1.025, 0.495), size=(2.05, 0.9865), signs={"drain": True, "diagonal": True})]), []),
    # point 8: a box round a much smaller inner tray (real14's 'Y.banyo': a 1.05 x 0.81 m outline with the drain round
    # the 0.57 m tray with its falls and the basin's oval) is no candidate: the shower stands on the tray
    ("p8 real14's 'Y.banyo' box round its 0.57 m tray: the shower on the tray", lambda: _seat_case(
        _TB + [_x("f_x", c=(2.0, 0.5), size=(1.2, 1.05), signs={"drain": True},
                  parts=[_wpart((2.197, 0.525), (1.05, 0.806), rot=90.0, drain=True),
                         _wpart((2.315, 0.285), (0.57, 0.57), diagonal=True),
                         _wpart((2.35, 0.8), (0.366, 0.301), curved=True, drain=True)])],
        (2.315, 0.285), (0.57, 0.57)), ("shower", [0.8, 0.8], True)),
    ("M2 two basins of one drawn basin are one; the shower room's tray is listed", _two_basins_case,
     (True, False, ["shower_room_without_shower"])),
    # point 3: technical equipment carries its reason, is explained and stays an obstacle
    ("p3 a technical_equipment piece: reason, explained, an obstacle", _technical_case, (True, True, False)),
] + [
    # point 9: a wall distance never flips a decision on millimetres (real09's wall-hung WCs): with a side wall 0.15 m
    # away or more the bowl is the WC; a long side flush on a wall (at most 0.09 m) reads as a basin; between them the
    # ramp leaves it to the AI, so the two types are always 6 cm apart, never 3 mm
    ("p9 real09's WC bowl against a side wall 0.00 ... 0.20 m away", lambda: [
        _wc_ramp_case(gap) for gap in (0.0, 0.09, 0.12, 0.145, 0.149, 0.150, 0.153, 0.160, 0.200)],
     ["washbasin", "washbasin", None, None, None, "toilet", "toilet", "toilet", "toilet"]),
]


@pytest.mark.parametrize("name,run,want", CASES, ids=[c[0] for c in CASES])
def test_5a4_case_table(name, run, want):
    """Round 5a4: every wet-fixture case seen so far (rev5a4 a2_break, a1_plain, b1_fall_to_drain, probe_vanity; rev5a3
    probe_cluster, r10_shaft_cell; rev5a2 wc1_washer, vanity_any, banyo_word; the real rooms), positive and negative,
    through one classifier (``wenart.furniture.wet_fixtures``)."""
    assert run() == want, name


def test_5a4_the_classifier_decides_only_by_a_margin_and_logs_its_scores():
    from wenart.furniture import wet_fixtures as WF
    tray = {"center": [0.45, 0.45], "size": [0.9, 0.9], "rotation_deg": 0.0, "signs": {"drain": True}, "own": True}
    d = WF.decide(tray, WF.Context(missing=frozenset({"bath"})))
    assert d.decided and d.type == "shower" and d.margin >= WF.MARGIN
    rec = d.as_dict()
    assert rec["scores"]["shower"] == d.score and rec["evidence"]["shower"] and rec["margin"] == round(d.margin, 2)
    oval = {"center": [0.3, 0.2], "size": [0.6, 0.4], "rotation_deg": 0.0, "signs": {"curved": True}}
    assert not WF.decide(oval, WF.Context()).decided                      # basin or WC: below the margin
    named = dict(oval, texts=[{"text": "LAVABO"}])
    assert WF.decide(named, WF.Context()).type == "washbasin"           # a text wins over the shape
    heater = {"center": [0.3, 0.3], "size": [0.65, 0.6], "rotation_deg": 0.0, "signs": {},
              "texts": [{"text": "ELK.SOHBEN"}]}
    assert WF.decide(heater, WF.Context()).type == "technical"
    tile = {"center": [0.15, 0.15], "size": [0.3, 0.3], "rotation_deg": 0.0, "signs": {"drain": True, "curved": True}}
    assert WF.decide(tile, WF.Context()).type == "none"                  # tile-, grate- and knob-sized: no fixture


def test_5a4_a_text_inside_a_piece_vetoes_every_code_type():
    """New defect 1 (real10 L-1 'Banyo'): the 0.65 x 0.60 m box with 'ELK.SOHBEN' inside it is a water heater: no code
    rule (the group member's here) makes it the missing washbasin; without the text the same box would be one."""
    import copy

    from wenart.furniture import infer as IF
    heater = _wuntyped("f_L0_009", (0.33, 1.0), (0.65, 0.6), drawn_texts=[{"id": "T1", "text": "ELK.SOHBEN",
                                                                             "pos": [0.33, 0.95]}])
    b = {"rooms": [_wroom()], "furniture": [_WC, _SHOWER, heater], "openings": [], "walls": [],
         "levels": [{"id": "L0"}], "project": {}}
    assert IF.type_by_code(b, b["furniture"][2]) is None
    assert IF.text_vetoes(heater, "washbasin") and not IF.text_vetoes(heater, "technical")
    bare = copy.deepcopy(b)
    bare["furniture"][2].pop("drawn_texts")
    found = IF.type_by_code(bare, bare["furniture"][2])
    assert found is not None and found["type"] == "washbasin"           # the veto is what keeps it a heater


def test_5a4_an_ai_type_the_text_inside_contradicts_goes_back_to_unknown():
    """Round 5a4 fix-up (point 2, CLAUDE.md trust order: text > AI vision): both AI passes calling the 'ELK.SOHBEN'
    box a washbasin give way to the text (unknown, unbuilt, a type_disagreement conflict, drawn_type kept), no AI-named
    rule types it again; a piece whose text agrees keeps its AI type. Its question offers technical_equipment, the
    schema takes that answer and two passes agreeing on it leave no furniture."""
    import copy

    from wenart.furniture import infer as IF
    from wenart.furniture import wet_fixtures as WF
    from wenart.ingest.generic import reading as RDG
    from wenart.recognition import answers as A
    from wenart.recognition import prompts as PR
    from wenart.recognition import schemas as SC
    from wenart.recognition import symbols as RS
    cands = [{"type": "washbasin", "pass": 1, "model_key": "a", "confidence": 0.8, "reason": "a basin"},
             {"type": "washbasin", "pass": 2, "model_key": "b", "confidence": 0.7, "reason": "a basin"}]
    heater = _wpiece("f_L0_009", "washbasin", (0.33, 1.0), (0.65, 0.6), method="ai_two_pass", type_candidates=cands,
                     drawn_texts=[{"id": "T1", "text": "ELK.SOHBEN", "pos": [0.33, 0.95]}])
    basin = _wpiece("f_L0_010", "washbasin", (1.3, 1.95), (0.6, 0.45), method="ai_two_pass", type_candidates=cands,
                    drawn_texts=[{"id": "T2", "text": "LAVABO", "pos": [1.3, 1.95]}])
    b = {"rooms": [_wroom()], "furniture": [copy.deepcopy(_WC), copy.deepcopy(_SHOWER), heater, basin],
         "openings": [], "walls": [], "levels": [{"id": "L0"}], "project": {}}
    build = _Build(b)
    assert RDG.ai_types_against_texts(build) == ["f_L0_009"]
    h = b["furniture"][2]
    assert (h["type"], h["type_method"], h["build"], h["drawn_type"]) == ("unknown", "none", False, "washbasin")
    assert build.conflicts and build.conflicts[0][0] == "type_disagreement" and "ELK.SOHBEN" in build.conflicts[0][2]
    assert b["furniture"][3]["type"] == "washbasin"                     # the text agrees: the AI type stands
    b["furniture"].pop(3)
    assert not [p for p in IF.ai_named_members(b) if p["piece_id"] == "f_L0_009"]   # no AI name types it again
    assert not [p for p in IF.infer_types(b) if p["piece_id"] == "f_L0_009" and p.get("type") == "washbasin"]
    # its question: the technical-equipment choice, a valid answer, no furniture when both passes agree
    extra = WF.question_types([], ["ELK.SOHBEN"], "bathroom", (0.65, 0.6))
    assert extra == [SC.TECHNICAL_EQUIPMENT]
    cand = {"key": "sym_x", "footprint": {"center": [0.33, 1.0], "size": [0.65, 0.6], "rotation_deg": 0.0},
            "room_label": "Banyo", "room_type": "bathroom", "extra_choices": extra}
    facts = RS.question_facts(cand)
    assert SC.TECHNICAL_EQUIPMENT in facts["choices"] and facts["named"] == extra
    assert SC.TECHNICAL_EQUIPMENT in SC.symbol_type_schema(facts["choices"])["properties"]["type"]["enum"]
    assert PR.TECHNICAL_EQUIPMENT_HINT in PR.symbol_type_prompt(facts)
    A.check_item({"key": "sym_x", "task": "symbol_type", "images": ["a.png"], "input_sha256": "0" * 64,
                  "question": facts})
    plain = dict(cand)
    plain.pop("extra_choices")
    assert "named" not in RS.question_facts(plain) and SC.TECHNICAL_EQUIPMENT not in RS.question_facts(plain)["choices"]
    answer = {"type": SC.TECHNICAL_EQUIPMENT, "front": "none", "confidence": 0.8, "reason": "ELK.SOHBEN written in it"}
    keys = list(A.MODEL_KEYS)
    got = RS.decide(dict(cand, element_id="f_L0_009"), {keys[0]: answer, keys[1]: answer}, RS.load_size_table(),
                    "bathroom")
    assert (got["type"], got["build"], got["conflict"], got["note"]) == ("unknown", False, None, RS.TECHNICAL_NOTE)
    # a basin both passes name for a cluster that only holds it (an extra choice of a part): no size conflict
    cl = {"key": "sym_c", "footprint": {"center": [0.0, 0.0], "size": [2.45, 1.4], "rotation_deg": 0.0},
          "extra_choices": ["washbasin"]}
    basin_ans = dict(answer, type="washbasin")
    got = RS.decide(cl, {keys[0]: basin_ans, keys[1]: basin_ans}, RS.load_size_table(), "bathroom")
    assert got["type"] == "unknown" and got["conflict"] is None and \
        [c["type"] for c in got["type_candidates"]] == ["washbasin", "washbasin"]
