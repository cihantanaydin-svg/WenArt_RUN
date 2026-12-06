"""5 Dec 2026, round C2b (rule ``window_inferred_partial``, audit id ``RC2B-WINDOW``; lesson UL701): the windows of a plan that
draws windows elsewhere. A habitable room or kitchen with a free exterior face of 0.8 m or more and no opening on any
exterior face gets one inferred window on its longest free face; a room with a balcony or terrace door counts as lit; a
light well lights a kitchen, and a bedroom or living room only when nothing else can (then listed for review); party
walls, buried faces, thin partitions and stretches that are not exterior stay refused; the guard keys
``window_inferred`` and ``window_inferred_partial`` stop it; every room has a decision record.

Every case is a small hand-made building (CPU only, no project data), except the synthetic class
``synthetic-39-partial-windows`` which runs the whole reading with the rule on and off.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from shapely.geometry import Polygon

from wenart import building as B
from wenart.ingest import completion as CP
from wenart.ingest import rule_guards as RG

ROOT = Path(__file__).resolve().parent.parent
SIZES = dict(CP.DEFAULT_SIZES)


# ----------------------------------------------------------------------------------------------------- fixtures
def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def room(rid, label, rtype, poly, level="L0"):
    return {"id": rid, "level_id": level, "label": label, "room_type": rtype, "polygon": poly,
            "area_computed": round(Polygon(poly).area, 3)}


def wall(wid, a, b, t=0.3, exterior=False, level="L0"):
    return {"id": wid, "level_id": level, "start": list(a), "end": list(b), "thickness": t, "exterior": exterior}


def window(oid, wid, center, width=1.4, level="L0"):
    return {"id": oid, "type": "window", "level_id": level, "wall_id": wid, "center": list(center), "width": width,
            "height": 1.3, "sill_height": 0.9}


def door(oid, wid, center, width=0.9, level="L0"):
    return {"id": oid, "type": "door", "level_id": level, "wall_id": wid, "center": list(center), "width": width}


def house(kind="kitchen", site=None, extra_openings=(), t_out=0.3):
    """A 12 x 6 m storey of three rooms side by side: a bedroom (x 0-4), ``kind`` in the middle (x 4-8) and a living
    room (x 8-12) that draws a window on its east wall: the plan draws windows, but not on the first two."""
    w = [wall("w1", (0, 0), (12, 0), t_out, True), wall("w2", (12, 0), (12, 6), t_out, True),
         wall("w3", (12, 6), (0, 6), t_out, True), wall("w4", (0, 6), (0, 0), t_out, True),
         wall("w5", (4, 0), (4, 6), 0.2), wall("w6", (8, 0), (8, 6), 0.2)]
    rooms = [room("r_bed", "Yatak Odasi", "bedroom", rect(0.15, 0.15, 3.9, 5.85)),
             room("r_mid", "Mutfak" if kind == "kitchen" else "Depo", kind, rect(4.1, 0.15, 7.9, 5.85)),
             room("r_liv", "Salon", "living", rect(8.1, 0.15, 11.85, 5.85))]
    ops = [window("win_1", "w2", (12.0, 3.0)), door("d_1", "w5", (4.0, 3.0)), door("d_2", "w6", (8.0, 3.0)),
           *extra_openings]
    return {"levels": [{"id": "L0", "label": "Zemin Kat", "order": 0, "elevation": 0.0, "ceiling_height": 2.7,
                        "kind": "floor"}],
            "walls": w, "rooms": rooms, "openings": ops, "furniture": [], "documents": [], "warnings": [],
            "site": site or {}, "level_inference": {}}


def infer(b, party=None, sizes=None, source="defaults", texts=None):
    rec = []
    ids = B.IdCounter()
    new = CP.infer_partial(b, "L0", party or {}, sizes or SIZES, source, ids.next, texts, "plan.dxf", "r1", record=rec)
    return new, {d["room"]: d for d in rec}


def rooms_of(new):
    return {o["inference"]["room_id"] for o in new}


# --------------------------------------------------------------------------------------------------- the rule
def test_a_silent_bedroom_and_kitchen_get_one_window_each_on_their_longest_free_face():
    b = house("kitchen")
    new, dec = infer(b)
    by_room = {o["inference"]["room_id"]: o for o in new}
    assert set(by_room) == {"r_bed", "r_mid"}                                     # the living room draws its own
    bed = by_room["r_bed"]
    assert bed["wall_id"] == "w4" and bed["type"] == "window" and bed["inferred"] is True    # the 5.7 m west face
    assert by_room["r_mid"]["wall_id"] in ("w1", "w3")                            # the kitchen: south or north
    assert dec["r_liv"]["decision"] == "lit" and dec["r_bed"]["decision"] == "window"
    assert dec["r_bed"]["opening"] == bed["id"]


def test_the_size_is_the_levels_window_tag_else_the_type_default():
    new, _ = infer(house("kitchen"), sizes={"bedroom": (1.9, 1.35), "kitchen": (1.1, 1.0)},
                   source="the level's window tags")
    bed = next(o for o in new if o["inference"]["room_id"] == "r_bed")
    assert bed["width"] == 1.9 and bed["height"] == 1.35
    assert bed["inference"]["size_source"] == "the level's window tags"
    new, _ = infer(house("kitchen"))
    bed = next(o for o in new if o["inference"]["room_id"] == "r_bed")
    assert bed["width"] == SIZES["bedroom"][0] and bed["inference"]["size_source"] == "defaults"


def test_the_window_carries_its_evidence_and_the_decision_record_its_faces():
    new, dec = infer(house("kitchen"))
    o = next(o for o in new if o["inference"]["room_id"] == "r_bed")
    inf = o["inference"]
    assert inf["rule"] == "RC2B-WINDOW" and inf["decided_by"] == "rule" and inf["partial"] is True
    assert inf["review"] is False and inf["faces"] == "outside" and inf["reason"]
    ev = o["evidence"][0]
    assert ev["method"] == "inferred" and ev["rule_id"] == "RC2B-WINDOW" and ev["file"] == "plan.dxf"
    assert ev["region_id"] == "r1" and ev["text"] == inf["reason"] and o["status"] == "unverified"
    rec = dec["r_bed"]
    assert rec["rule_id"] == "RC2B-WINDOW" and rec["room_type"] == "bedroom"
    verdicts = {(f["wall_id"], f["verdict"]) for f in rec["faces"]}
    assert ("w4", "chosen") in verdicts and {f["wall_id"] for f in rec["faces"]} == {"w1", "w3", "w4"}
    refused = [f for f in rec["faces"] if f["verdict"] == "refused"]
    assert refused and all(f["why"] for f in refused)                             # the faces refused, each with a reason
    assert {f["wall_id"] for f in inf["faces_refused"]} == {f["wall_id"] for f in refused}


def test_a_room_with_a_drawn_window_or_door_on_an_exterior_face_is_lit_and_gets_none():
    b = house("kitchen", extra_openings=[window("win_2", "w1", (2.0, 0.0))])      # a window the reader found
    new, dec = infer(b)
    assert dec["r_bed"]["decision"] == "lit" and dec["r_bed"]["lit_by"][0]["opening"] == "win_2"
    assert rooms_of(new) == {"r_mid"}


def test_a_window_a_hand_past_the_partition_lights_the_next_room_not_this_one():
    """real16 L0: a window drawn on the hall, 0.25 m from two bedrooms' faces, is no light of those bedrooms."""
    b = house("kitchen", extra_openings=[window("win_2", "w1", (4.6, 0.0), 1.4)])  # spans x 3.9-5.3: the kitchen's
    new, dec = infer(b)
    assert dec["r_mid"]["decision"] == "lit" and dec["r_mid"]["lit_by"][0]["opening"] == "win_2"
    assert dec["r_bed"]["decision"] == "window" and rooms_of(new) == {"r_bed"}
    b = house("kitchen", extra_openings=[window("win_2", "w1", (3.2, 0.0), 1.4)])  # spans x 2.5-3.9: the bedroom's own
    new, dec = infer(b)
    assert dec["r_bed"]["decision"] == "lit" and dec["r_bed"]["lit_by"][0]["opening"] == "win_2"


def test_a_balcony_or_terrace_door_counts_as_lit():
    site = {"outdoor_spaces": [{"id": "os_1", "kind": "balcony", "level_id": "L0",
                                "polygon": rect(4.2, 6.15, 7.8, 7.4)}]}
    b = house("kitchen", site=site, extra_openings=[door("d_3", "w3", (6.0, 6.0), 0.9)])
    new, dec = infer(b)
    assert dec["r_mid"]["decision"] == "lit" and dec["r_mid"]["lit_by"] == [
        {"opening": "d_3", "type": "door", "face": "balcony"}]
    assert rooms_of(new) == {"r_bed"}


def test_a_store_room_and_a_wet_room_get_none():
    for kind in ("storage", "bathroom", "wc", "corridor"):
        new, dec = infer(house(kind))
        assert "r_mid" not in dec and rooms_of(new) == {"r_bed"}, kind


# ------------------------------------------------------------------------------------------- refusal classes
def test_a_party_wall_and_a_buried_face_are_refused_with_their_reason():
    b = house("kitchen")
    new, dec = infer(b, party={"w4": {"text": "bitisik"}})
    assert {f["wall_id"]: f["why"] for f in dec["r_bed"]["faces"]}["w4"].startswith("party wall ('bitisik')")
    assert next(o for o in new if o["inference"]["room_id"] == "r_bed")["wall_id"] in ("w1", "w3")
    new, dec = infer(b, party={"w1": {"buried": True}, "w3": {"buried": True}, "w4": {"buried": True}})
    assert dec["r_bed"]["decision"] == "no_exterior_face" and "r_bed" not in rooms_of(new)
    assert all("buried" in f["why"] for f in dec["r_bed"]["faces"])


def test_a_thin_partition_is_no_facade():
    b = house("kitchen")
    for w in b["walls"]:
        if w["id"] == "w4":
            w["thickness"] = 0.1                                                   # outer walls 0.3 m, this one a partition
    new, dec = infer(b)
    assert next(f for f in dec["r_bed"]["faces"] if f["wall_id"] == "w4")["why"] == "a thin partition, no facade"
    assert next(o for o in new if o["inference"]["room_id"] == "r_bed")["wall_id"] in ("w1", "w3")


def test_a_face_shorter_than_the_minimum_gets_no_window():
    b = house("kitchen")
    b["rooms"][0] = room("r_bed", "Yatak Odasi", "bedroom", rect(0.15, 0.15, 0.85, 0.85))     # a 0.7 x 0.7 m cell
    new, dec = infer(b)
    assert dec["r_bed"]["decision"] in ("no_free_face", "no_exterior_face") and "r_bed" not in rooms_of(new)


def test_a_room_with_no_exterior_wall_has_no_exterior_face():
    """An interior kitchen (rooms on all four sides): a window has no face to open on, whatever the plan draws elsewhere."""
    b = house("kitchen")
    b["walls"] += [wall("w7", (4, 1.55), (8, 1.55), 0.2), wall("w8", (8, 4.45), (4, 4.45), 0.2)]
    b["rooms"][1] = room("r_mid", "Mutfak", "kitchen", rect(4.1, 1.65, 7.9, 4.35))
    b["rooms"] += [room("r_s", "Hol", "corridor", rect(4.1, 0.15, 7.9, 1.45)), room("r_n", "Hol", "corridor",
                                                                                   rect(4.1, 4.55, 7.9, 5.85))]
    new, dec = infer(b)
    assert dec["r_mid"]["decision"] == "no_exterior_face" and "r_mid" not in rooms_of(new)


# ------------------------------------------------------------------------------------ the switch and the guards
def test_the_switch_is_a_rule_with_its_audit_id_and_is_on_by_default():
    assert "window_inferred_partial" in RG.RULES and RG.RULES["window_inferred_partial"][0] == ("RC2B-WINDOW",)
    assert "window_inferred_partial" not in RG.STAGED
    assert RG.active("window_inferred_partial", house())


@pytest.mark.parametrize("where", ["brief", "level_inference", "env_key", "env_audit"])
def test_the_switch_turns_the_rule_off_and_the_decision_function_refuses(where, monkeypatch):
    b = house("kitchen")
    if where == "brief":
        b["project"] = {"brief": {"rules_off": ["window_inferred_partial"]}}
    elif where == "level_inference":
        b["level_inference"]["rules_off"] = "RC2B-WINDOW"
    elif where == "env_key":
        monkeypatch.setenv("WENART_RULES_OFF", "window_inferred_partial")
    else:
        monkeypatch.setenv("WENART_RULES_OFF", "RC2B-WINDOW")
    assert not RG.active("window_inferred_partial", b)
    new, dec = infer(b)
    assert new == [] and all(d["decision"] in ("guarded", "lit") for d in dec.values())
    lv = b["levels"][0]
    assert CP.window_decision(b, lv, 1, {"draws_windows": True})[0] is False       # a plan that draws windows: as before
    assert CP.window_decision(b, lv, 0, {"draws_windows": False})[0] is True        # a plan that draws none: unchanged
    assert b["level_inference"]["guarded"]                                          # logged, not silent


def test_the_older_window_guard_stops_it_too_and_logs_the_item():
    b = house("kitchen")
    RG.GUARDS.setdefault("window_inferred", []).append(
        lambda _b, item: "no window for room r_bed" if item.get("room") == "r_bed" else None)
    try:
        new, dec = infer(b)
    finally:
        RG.GUARDS["window_inferred"].pop()
    assert dec["r_bed"]["decision"] == "guarded" and rooms_of(new) == {"r_mid"}
    assert any(g["rule"] == "window_inferred" and g["item"]["room"] == "r_bed" for g in b["level_inference"]["guarded"])


def test_the_decision_function_still_refuses_with_no_sheets_record_or_below_ground():
    b = house("kitchen")
    lv = b["levels"][0]
    assert CP.window_decision(b, lv, 3, None)[0] is False                           # never guessed without a record
    ok, why = CP.window_decision(b, lv, 3, {"draws_windows": True})
    assert ok is True and "RC2B-WINDOW" in why
    basement = {"id": "L-1", "label": "Bodrum", "order": -1, "elevation": -3.0, "ceiling_height": 2.7, "kind": "basement"}
    b2 = house("kitchen")
    b2["levels"] = [basement]
    for key in ("walls", "rooms", "openings"):
        for x in b2[key]:
            x["level_id"] = "L-1"
    b2["site"] = {"ground": {"levels": [{"z": {"value": -0.15}}], "surface": {"flat_z": -0.15}}}
    assert CP.window_decision(b2, basement, 3, {"draws_windows": True})[0] is False


# ------------------------------------------------------------------------------- the census (review fix 1)
class FakeDrawn:
    """The page's strokes as ``Drawn.strokes_in`` returns them. A stroke is ``(x, y, layer, block, extent)``: a VERTICAL
    line of length ``extent`` centred on (x, y) (the house's side walls run north-south), or with a sixth item the points."""

    def __init__(self, strokes):
        self.strokes = strokes

    def strokes_in(self, poly):
        from shapely.geometry import Point
        out = []
        for i, s in enumerate(self.strokes):
            x, y, layer, block, ext = s[:5]
            pts = s[5] if len(s) > 5 else [(x, y - ext / 2.0), (x, y + ext / 2.0)]
            if poly.contains(Point(x, y)):
                out.append({"id": f"s{i}", "layer": layer, "block": block, "extent": ext, "pts": pts})
        return out


def pane(x, y, layer="GLZ", block=None, n=2):
    """The strokes of one drawn window: ``n`` parallel lines 0.2 m apart, 1.4 m long, along a north-south wall."""
    return [(x, y + 0.2 * (k - (n - 1) / 2.0), layer, block, 1.4) for k in range(n)]


def glazed_house(kind="kitchen", extra=(), glazing_layer="GLZ", block=None):
    """``house`` with the strokes of its three drawn windows (win_1, win_a, win_b, on w2: a level learns from three read
    windows or more) on a glazing layer (two parallel lines each) and of its two doors on a door layer (the swing arcs);
    ``extra`` are more strokes."""
    b = house(kind)
    b["openings"] += [window("win_a", "w2", (12.0, 1.0)), window("win_b", "w2", (12.0, 5.0))]
    strokes = pane(12.0, 3.0, glazing_layer, block) + pane(12.0, 1.0, glazing_layer, block) \
        + pane(12.0, 5.0, glazing_layer, block) \
        + [(4.0, 2.7, "KAPI", None, 0.9), (8.0, 2.7, "KAPI", None, 0.9), (8.1, 3.2, "KAPI", None, 0.9)] + list(extra)
    return b, FakeDrawn(strokes)


def census_infer(b, drawn, texts=None):
    from wenart.ingest import window_census as WC
    cen = WC.Census(b, "L0", drawn, texts)
    rec = []
    new = CP.infer_partial(b, "L0", {}, SIZES, "defaults", B.IdCounter().next, texts, "plan.dxf", "r1", record=rec,
                           census=cen)
    return new, {d["room"]: d for d in rec}, cen


def test_the_census_learns_the_glazing_layer_from_the_read_windows_and_never_a_door_layer():
    b, drawn = glazed_house()
    cen = census_infer(b, drawn)[2]
    assert set(cen.layers) == {"GLZ"} and cen.read_windows == 3 and cen.read_doors == 2 and cen.learned
    assert cen.pattern == 2 and cen.blocks == {} and cen.summary()["basis"] == "strokes and window size tags"


def test_glazing_on_a_free_face_that_the_reader_did_not_read_refuses_the_room_as_drawn_not_read():
    b, drawn = glazed_house(extra=pane(0.0, 3.0))
    new, dec, _ = census_infer(b, drawn)
    assert dec["r_bed"]["decision"] == "drawn_not_read" and "r_bed" not in rooms_of(new)
    assert "glazing strokes of layer 'GLZ'" in dec["r_bed"]["reason"] and dec["r_bed"]["drawn_hits"]
    row = next(f for f in dec["r_bed"]["faces"] if f["wall_id"] == "w4")
    assert row["verdict"] == "refused" and row["why"].startswith("drawn_not_read")
    assert dec["r_mid"]["decision"] == "window"                                   # the kitchen: nothing drawn, one inferred


def test_a_stroke_of_another_layer_or_a_wall_line_in_the_band_is_no_glazing():
    b, drawn = glazed_house(extra=[(0.0, 3.0, "KAPI", None, 0.9), (0.0, 3.2, "DUVAR", None, 1.4),
                                   (0.0, 3.4, "GLZ", None, 7.0)])               # a door arc, a wall line, a long line
    new, dec, _ = census_infer(b, drawn)
    assert dec["r_bed"]["decision"] == "window" and rooms_of(new) == {"r_bed", "r_mid"}


def test_a_lone_column_edge_on_the_glazing_layer_is_no_hit_the_windows_pattern_is_two_lines():
    """The read window shows two parallel lines; a single line of the same layer at a free face (a column's edge drawn on
    the layer) is no window."""
    b, drawn = glazed_house(extra=[(0.0, 3.0, "GLZ", None, 0.4)])
    new, dec, cen = census_infer(b, drawn)
    assert cen.pattern == 2 and dec["r_bed"]["decision"] == "window" and rooms_of(new) == {"r_bed", "r_mid"}
    b, drawn = glazed_house(extra=pane(0.0, 3.0))                                # two parallel lines: the window pattern
    assert census_infer(b, drawn)[1]["r_bed"]["decision"] == "drawn_not_read"


def test_a_column_layer_standing_in_the_read_windows_boxes_is_refused_by_its_role_and_never_hits():
    """'kolon' (structure) and 'tarama kolon' (hatch) layers hold the columns the windows sit between: whatever their
    strokes do in the boxes, the role vocabulary of the ingest refuses them, and the census says so."""
    for layer in ("kolon", "tarama kolon", "A-BA"):
        b, drawn = glazed_house(glazing_layer=layer, extra=pane(0.0, 3.0, layer))
        new, dec, cen = census_infer(b, drawn)
        assert cen.layers == {} and layer in cen.summary()["layers_refused"], layer
        assert dec["r_bed"]["decision"] == "window", layer


def test_a_column_block_standing_in_the_read_windows_boxes_is_refused_by_its_name_too():
    """real17 L0: the block 'KOLONLAR 444' stands in the boxes of the read windows; the role vocabulary reads its name."""
    b, drawn = glazed_house(glazing_layer="0", block="KOLONLAR 444", extra=pane(0.0, 3.0, "0", "KOLONLAR 444"))
    new, dec, cen = census_infer(b, drawn)
    assert cen.blocks == {} and "KOLONLAR 444" in cen.summary()["blocks_refused"]
    assert dec["r_bed"]["decision"] == "window"


def test_layer_zero_qualifies_only_through_its_block_names():
    b, drawn = glazed_house(glazing_layer="0", block="PEN-A", extra=pane(0.0, 3.0, "0", "PEN-A"))
    new, dec, cen = census_infer(b, drawn)
    assert cen.layers == {} and "0" in cen.summary()["layers_refused"] and "PEN-A" in cen.blocks
    assert dec["r_bed"]["decision"] == "drawn_not_read" and "a window block 'PEN-A'" in dec["r_bed"]["reason"]
    b, drawn = glazed_house(glazing_layer="0", extra=pane(0.0, 3.0, "0"))        # layer 0 with no block name: nothing
    new, dec, cen = census_infer(b, drawn)
    assert cen.layers == {} and cen.blocks == {} and dec["r_bed"]["decision"] == "window"


def test_a_layer_whose_strokes_stand_along_the_levels_walls_is_a_wall_layer_not_a_window_layer():
    b, drawn = glazed_house(extra=pane(0.0, 3.0))
    drawn.strokes += [(12.0, 1.0, "GLZ", None, 6.0, [(12.0, 0.0), (12.0, 6.0)]),
                      (0.0, 1.0, "GLZ", None, 6.0, [(0.0, 0.0), (0.0, 6.0)]),
                      (4.0, 1.0, "GLZ", None, 6.0, [(4.0, 0.0), (4.0, 6.0)]),
                      (8.0, 1.0, "GLZ", None, 6.0, [(8.0, 0.0), (8.0, 6.0)]),
                      (6.0, 0.0, "GLZ", None, 12.0, [(0.0, 0.0), (12.0, 0.0)]),
                      (6.0, 6.0, "GLZ", None, 12.0, [(0.0, 6.0), (12.0, 6.0)])]
    cen = census_infer(b, drawn)[2]
    assert cen.layers == {} and "wall length" in cen.summary()["layers_refused"]["GLZ"]
    assert census_infer(b, drawn)[1]["r_bed"]["decision"] == "window"


def test_a_window_block_name_learned_from_the_read_windows_counts_like_a_layer():
    b, drawn = glazed_house(block="PEN-A")
    drawn.strokes += pane(0.0, 3.0, "0", "PEN-A")                                 # the block, on layer 0, at the bedroom
    cen = census_infer(b, drawn)[2]
    assert "PEN-A" in cen.blocks
    new, dec, _ = census_infer(b, drawn)
    assert dec["r_bed"]["decision"] == "drawn_not_read" and "a window block 'PEN-A'" in dec["r_bed"]["reason"]


def test_a_layer_that_stands_in_the_doors_too_or_is_a_wall_layer_is_not_a_window_layer():
    b, drawn = glazed_house()
    drawn.strokes += [(4.0, 3.3, "GLZ", None, 0.9), (8.0, 3.4, "GLZ", None, 0.9)]   # the same layer in both doors
    assert census_infer(b, drawn)[2].layers == {}
    b, drawn = glazed_house()
    b["walls"][0]["evidence"] = [{"layer": "GLZ", "method": "vector"}]               # the layer the walls were read from
    assert census_infer(b, drawn)[2].layers == {}


def test_a_window_size_tag_beside_a_free_face_counts_and_one_beside_a_read_window_does_not():
    b, drawn = glazed_house()
    tag = [{"text": "150/140", "x": 1.2, "y": 3.0, "layer": "YAZI"}]                 # in the bedroom, 1.2 m from the face
    new, dec, _ = census_infer(b, drawn, tag)
    assert dec["r_bed"]["decision"] == "window"                                      # 1.2 m: out of the 1.0 m reach
    tag = [{"text": "150/140", "x": 0.6, "y": 3.0, "layer": "YAZI"}]
    new, dec, _ = census_infer(b, drawn, tag)
    assert dec["r_bed"]["decision"] == "drawn_not_read" and "window size tag '150/140'" in dec["r_bed"]["reason"]
    tag = [{"text": "140/130", "x": 11.5, "y": 1.2, "layer": "YAZI"}]                 # beside win_1 (the living room's)
    new, dec, _ = census_infer(b, drawn, tag)
    assert dec["r_bed"]["decision"] == "window" and rooms_of(new) == {"r_bed", "r_mid"}


def test_a_level_whose_read_windows_show_no_glazing_borrows_the_layers_of_the_buildings_other_levels():
    """real16 L0: its one read window is a gap with nothing drawn in it, so it learns nothing; L1's windows are drawn on a
    glazing layer, and the one drafter's layer is looked for on L0 too."""
    from wenart.ingest import window_census as WC
    b, drawn = glazed_house(extra=pane(0.0, 3.0))
    other = WC.Census(b, "L0", drawn, None)                                          # a level that learned "GLZ"
    other.lid = "L1"
    bare = WC.Census(b, "L0", FakeDrawn(pane(0.0, 3.0)), None)                       # no glazing in its read windows
    assert bare.layers == {} and bare.borrow([other]) is True and set(bare.layers) == {"GLZ"}
    assert bare.pattern == 2 and "borrowed from L1" in bare.basis and bare.check("w4", 1.0, 5.0)
    assert WC.Census(b, "L0", drawn, None).borrow([other]) is False                  # a level with its own evidence keeps it


def _sink(name="tekil_villa_evye"):
    """A sink block of two parallel strokes along the kitchen's south face (w1), as under a window."""
    return [(6.0, 0.0, "0", name, 0.8, [(5.6, 0.0), (6.4, 0.0)]), (6.0, 0.1, "0", name, 0.8, [(5.6, 0.1), (6.4, 0.1)])]


def test_a_sink_block_under_the_windows_is_no_glazing_and_the_kitchen_keeps_its_inferred_window():
    """real02 and real04: the block 'tekil_villa_evye' stands in the read windows' boxes (sinks stand under windows). A
    silent kitchen with its sink on the free face must still get its window, not 'drawn but not read'."""
    b, drawn = glazed_house(glazing_layer="0", block="tekil_villa_evye", extra=_sink())
    new, dec, cen = census_infer(b, drawn)
    assert cen.blocks == {} and "tekil_villa_evye" in cen.summary()["blocks_refused"]
    assert "furniture" in cen.summary()["blocks_refused"]["tekil_villa_evye"]                # the vocabulary: evye
    assert dec["r_mid"]["decision"] == "window" and "r_mid" in rooms_of(new)
    from wenart.ingest.generic import layer_names as LN
    assert all(LN.layer_roles(w) & {"sanitary", "furniture"} for w in ("evye", "eviye", "lavabo", "sink", "basin"))


def test_a_block_that_also_stands_inside_rooms_away_from_the_read_windows_never_qualifies():
    """A window symbol stands in its wall. A block of an unknown name that also stands in the middle of a room (a cabinet)
    is furniture; without that stroke the same block qualifies."""
    b, drawn = glazed_house(glazing_layer="0", block="PEN-A", extra=_sink("PEN-A"))
    new, dec, cen = census_infer(b, drawn)
    assert "PEN-A" in cen.blocks and dec["r_mid"]["decision"] == "drawn_not_read"            # as a window block it hits
    b, drawn = glazed_house(glazing_layer="0", block="PEN-A", extra=_sink("PEN-A") + [(6.0, 3.0, "0", "PEN-A", 0.8)])
    new, dec, cen = census_infer(b, drawn)
    assert cen.blocks == {} and "inside rooms" in cen.summary()["blocks_refused"]["PEN-A"]
    assert dec["r_mid"]["decision"] == "window"


def test_a_level_learns_only_from_three_or_more_read_windows_else_borrows_else_tags_only():
    """real17 L4: one read window with a layer beside it taught the layer 't'. Fewer than three read windows teach
    nothing; the level borrows from the others, and with nothing to borrow only a window tag is census evidence."""
    from wenart.ingest import window_census as WC
    b, drawn = glazed_house(extra=pane(0.0, 3.0))
    b["openings"] = [o for o in b["openings"] if o["id"] != "win_b"]                       # two read windows
    cen = WC.Census(b, "L0", drawn, None)
    assert cen.layers == {} and cen.learned is False and "fewer than 3" in cen.basis
    new, dec, _ = census_infer(b, drawn)
    assert dec["r_bed"]["decision"] == "window"                                              # glazing drawn, nothing learned
    new, dec, _ = census_infer(b, drawn, [{"text": "150/140", "x": 0.6, "y": 3.0, "layer": "YAZI"}])
    assert dec["r_bed"]["decision"] == "drawn_not_read"                                      # a tag is still evidence
    full, full_drawn = glazed_house()
    donor = WC.Census(full, "L0", full_drawn, None)
    donor.lid = "L1"
    assert donor.learned and cen.borrow([donor]) is True and set(cen.layers) == {"GLZ"} and "borrowed from L1" in cen.basis


def test_a_level_with_no_strokes_is_censused_by_its_tags_alone_and_says_so():
    b = house("kitchen")
    new, dec, cen = census_infer(b, None, [{"text": "150/140", "x": 0.6, "y": 3.0, "layer": None}])
    assert cen.summary()["basis"].startswith("window size tags only") and dec["r_bed"]["decision"] == "drawn_not_read"


def test_nothing_read_but_glazing_drawn_is_still_a_reading_miss_of_the_whole_level():
    b = house("kitchen")
    lv = b["levels"][0]
    assert CP.window_decision(b, lv, 0, {"draws_windows": True, "layer_entities": 6})[0] is False
    assert CP.window_decision(b, lv, 0, {"draws_windows": True, "blocks": 2})[0] is False
    ok, _ = CP.window_decision(b, lv, 0, {"draws_windows": True, "tags": 3})          # tags only: the tag census decides
    assert ok is True


def test_rc14_says_drawn_but_not_read_for_such_a_room_and_the_finding_stays():
    from wenart.reading_check import sense as SN
    b, drawn = glazed_house(extra=pane(0.0, 3.0))
    new, dec, cen = census_infer(b, drawn)
    b["openings"] += new
    b["level_inference"]["windows"] = {"levels": {"L0": {"partial": {"rooms": list(dec.values())}}}, "party_walls": {}}
    found = [f for f in SN.room_without_window(b) if f["element_ids"][0] == "r_bed"]
    assert len(found) == 1 and "drawn but not read" in found[0]["message"] and found[0]["drawn_not_read"] is True
    assert "window size tag" not in found[0]["message"] and "glazing strokes of layer 'GLZ'" in found[0]["message"]


# ------------------------------------------------------------------------------ lit over every face (fix 3)
def test_a_window_on_a_face_refused_as_a_thin_partition_still_lights_the_room():
    b = house("kitchen", extra_openings=[window("win_2", "w4", (0.0, 3.0), 1.4)])
    for w in b["walls"]:
        if w["id"] == "w4":
            w["thickness"] = 0.1                                                      # outer walls 0.3 m: w4 is a partition
    new, dec = infer(b)
    assert dec["r_bed"]["decision"] == "lit" and "refused as a window face" in dec["r_bed"]["reason"]
    assert "r_bed" not in rooms_of(new)


def test_a_door_on_a_party_face_lights_the_room_too():
    b = house("kitchen", extra_openings=[door("d_3", "w4", (0.0, 3.0))])
    new, dec = infer(b, party={"w4": {"text": "bitisik"}})
    assert dec["r_bed"]["decision"] == "lit" and "r_bed" not in rooms_of(new)


# ------------------------------------------------------------------------------------ copied storeys (fix 4)
def _two_storeys(copy_region=True):
    base = house("kitchen")
    copy = house("kitchen")
    for key in ("walls", "rooms", "openings"):
        for x in copy[key]:
            x["id"] = x["id"].replace("w", "c_w", 1) if key == "walls" else x["id"] + "_c"
            x["level_id"] = "L1"
    for o in copy["openings"]:
        if o.get("wall_id"):
            o["wall_id"] = "c_" + o["wall_id"]
    copy["levels"][0].update(id="L1", order=1, elevation=3.0, typical_of="L0")
    b = base
    b["levels"] += copy["levels"]
    for key in ("walls", "rooms", "openings"):
        b[key] += copy[key]
    return b


def test_a_copy_of_a_typical_floor_is_a_level_of_its_own_and_gets_its_own_partial_windows():
    """``typical_of`` copies are read from the plan as levels with their own region record, so UL331 and this rule run on
    each; a copy with no record is refused as UL331 refuses it (nothing inferred)."""
    from types import SimpleNamespace
    b = _two_storeys()
    comp = {"regions": {"r1": {"windows": {"draws_windows": True, "tags": 0}}}, "window_sizes": []}
    build = SimpleNamespace(building=b, warn=lambda *_: None, ids=B.IdCounter())
    CP._windows(build, {"completion": comp}, {}, {"L0": {"id": "r1"}, "L1": {"id": "r1"}}, {})
    rec = b["level_inference"]["windows"]["levels"]
    assert len(rec["L0"]["inferred"]) == len(rec["L1"]["inferred"]) == 2
    assert {o["level_id"] for o in b["openings"] if (o.get("inference") or {}).get("partial")} == {"L0", "L1"}
    rooms = {o["inference"]["room_id"] for o in b["openings"] if (o.get("inference") or {}).get("partial")}
    assert rooms == {"r_bed", "r_mid", "r_bed_c", "r_mid_c"}
    b2 = _two_storeys()
    build2 = SimpleNamespace(building=b2, warn=lambda *_: None, ids=B.IdCounter())
    CP._windows(build2, {"completion": comp}, {}, {"L0": {"id": "r1"}}, {})          # the copy has no region record
    rec2 = b2["level_inference"]["windows"]["levels"]
    assert len(rec2["L0"]["inferred"]) == 2 and rec2["L1"]["inferred"] == [] and "none inferred" in rec2["L1"]["note"]


# ------------------------------------------------------------------------------------------- the synthetic class
def _read(src, out):
    from wenart.ingest import pipeline as PL
    PL.run_project(src, out, no_ai=True)
    return json.loads((out / "building.json").read_text())


def test_the_synthetic_class_has_truth_and_the_rule_decides_its_rooms(tmp_path, monkeypatch):
    src = ROOT / "projects" / "synthetic-39-partial-windows"
    if not (src / "plan.dxf").exists():
        pytest.skip("the synthetic project is not generated")
    assert json.loads((ROOT / "results" / "reading_truth" / "synthetic-39-partial-windows.json").read_text())
    b = _read(src, tmp_path / "on")
    inferred = {o["inference"]["room_id"] for o in b["openings"] if o["type"] == "window"
                and (o.get("inference") or {}).get("rule") == "RC2B-WINDOW"}
    labels = {r["id"]: r["label"].lower() for r in b["rooms"]}
    names = {labels[r] for r in inferred}
    assert any("mutfak" in n for n in names) and any("cocuk" in n or "çocuk" in n for n in names), names
    assert not any("depo" in n or "salon" in n or "banyo" in n for n in names), names    # the decoys
    recs = b["level_inference"]["windows"]["levels"]["L0"]["partial"]["rooms"]
    assert recs and all(r["rule_id"] == "RC2B-WINDOW" for r in recs)
    # the decoy of the census: the SALON's window is drawn as a size tag only, the reader cannot read it
    salon = next(r for r in recs if "salon" in r["label"].lower())
    assert salon["decision"] == "drawn_not_read" and "160/140" in salon["reason"]
    from wenart.reading_check import sense as SN
    assert any("drawn but not read" in f["message"] for f in SN.room_without_window(b) if "salon" in f["message"].lower())
    # the truth: the two drawn windows and the SALON's (its tag draws it) as positive entries, the inferred ones not in it,
    # and a negated window at the DEPO and at the BANYO (a window inferred there is a false positive)
    truth = json.loads((src / "truth" / "reading_truth.json").read_text())
    wins = truth["per_level"]["L0"]["windows"]
    pos, neg = [w for w in wins if not w.get("absent")], [w for w in wins if w.get("absent")]
    assert len(pos) == 3 and any(abs(w["width"] - 1.6) < 1e-6 and w["center"][0] < 3.0 for w in pos)   # the SALON's 1.6 m
    assert sorted(w["center"] for w in neg) == [[5.25, 8.875], [11.875, 5.1]]                          # BANYO, DEPO
    from wenart.synthetic import failure_classes as FC
    assert FC.counts(truth)["L0"]["windows"] == 3                                                       # negated: no element
    assert any("depo" in r["label"].lower() for r in truth["per_level"]["L0"]["rooms"])
    from wenart.reading_check import score as SC
    res = SC.match(truth, SC.reading_for(truth, b, "synthetic-39-partial-windows"), b)
    assert res["windows"]["absent_hits"] == 0 and res["windows"]["inferred_beyond"] == 2 and res["inferred_beyond"] == 2
    assert res["windows"]["precision"] == 1.0 and res["windows"]["recall"] == round(2 / 3, 4)        # the SALON's is missed
    # the same reading with the rule off: no inferred window at all (the plan draws two)
    monkeypatch.setenv("WENART_RULES_OFF", "window_inferred_partial")
    b2 = _read(src, tmp_path / "off")
    assert not [o for o in b2["openings"] if o.get("inferred") and o["type"] == "window"]


# ----------------------------------------------------------------------- the score and inferred elements (6 Dec 2026)
def _dict_of(windows):
    return {"levels": [{"id": "L0"}], "status": "accepted",
            "per_level": {"L0": {"rooms": [], "doors": [], "windows": windows, "openings": [], "walls": [], "stairs": []}}}


def test_an_inferred_window_the_truth_lacks_is_no_false_positive_in_the_score():
    from wenart.reading_check import score as SC
    truth = _dict_of([{"id": "t1", "center": [1.0, 0.0], "width": 1.2, "type": "window"}])
    read = _dict_of([{"id": "r1", "center": [1.0, 0.0], "width": 1.2, "type": "window"},
                     {"id": "r2", "center": [6.0, 0.0], "width": 1.2, "type": "window", "inferred": True}])
    st = SC.match(truth, read)["windows"]
    assert st["read"] == 1 and st["matched"] == 1 and st["precision"] == 1.0 and st["f1"] == 1.0
    read["per_level"]["L0"]["windows"][1].pop("inferred")                              # a read window with no flag: as before
    assert SC.match(truth, read)["windows"]["precision"] == 0.5
    one = _dict_of([{"id": "r1", "center": [1.0, 0.0], "width": 1.2, "type": "window", "inferred": True}])
    assert SC.match(truth, one)["windows"]["matched"] == 1                             # inferred and in the truth: matched


def test_an_inferred_window_on_an_absent_entry_is_still_a_hit():
    from wenart.reading_check import score as SC
    truth = _dict_of([{"id": "t1", "center": [1.0, 0.0], "width": 1.2, "type": "window"},
                      {"id": "t2", "center": [6.0, 0.0], "width": 1.2, "type": "window", "absent": True}])
    read = _dict_of([{"id": "r1", "center": [1.0, 0.0], "width": 1.2, "type": "window"},
                     {"id": "r2", "center": [6.0, 0.0], "width": 1.2, "type": "window", "inferred": True}])
    st = SC.match(truth, read)["windows"]
    assert st["absent_hits"] == 1 and st["read"] == 2 and st["precision"] == 0.5


def _with_doors(windows, doors):
    d = _dict_of(windows)
    d["per_level"]["L0"]["doors"] = doors
    return d


def test_an_inferred_window_over_a_truth_door_or_another_kind_of_opening_is_a_false_positive():
    """Review of 6 Dec 2026: the lenient precision is for what lands on nothing drawn. A window the code put over a drawn
    door (or within the opening tolerance of any truth opening of another kind) is wrong, as before."""
    from wenart.reading_check import score as SC
    win = {"id": "t1", "center": [1.0, 0.0], "width": 1.2, "type": "window"}
    truth = _with_doors([win], [{"id": "d1", "center": [6.0, 0.0], "width": 0.9, "type": "door"}])
    read = _with_doors([dict(win, id="r1"),
                        {"id": "r2", "center": [6.1, 0.0], "width": 1.2, "type": "window", "inferred": True}],
                       [{"id": "rd", "center": [6.0, 0.0], "width": 0.9, "type": "door"}])
    res = SC.match(truth, read)
    assert res["windows"]["read"] == 2 and res["windows"]["precision"] == 0.5 and res["windows"]["inferred_beyond"] == 0
    assert res["inferred_beyond"] == 0
    read["per_level"]["L0"]["windows"][1]["center"] = [9.0, 0.0]                      # on nothing the truth has
    res = SC.match(truth, read)
    assert res["windows"]["read"] == 1 and res["windows"]["precision"] == 1.0


def test_the_elements_beyond_the_drawing_are_counted_per_kind_and_per_project():
    from wenart.reading_check import score as SC
    truth = _dict_of([{"id": "t1", "center": [1.0, 0.0], "width": 1.2, "type": "window"}])
    read = _dict_of([{"id": "r1", "center": [1.0, 0.0], "width": 1.2, "type": "window"},
                     {"id": "r2", "center": [6.0, 0.0], "width": 1.2, "type": "window", "inferred": True},
                     {"id": "r3", "center": [9.0, 0.0], "width": 1.2, "type": "window", "inferred": True}])
    res = SC.match(truth, read)
    assert res["windows"]["inferred_beyond"] == 2 and res["doors"]["inferred_beyond"] == 0 and res["inferred_beyond"] == 2
    assert res["windows"]["read"] == 1 and res["windows"]["f1"] == 1.0
    entry = {"projects": {"synthetic-x": dict(res, truth_status="accepted", truth_source="synthetic")}, "overall": 100.0}
    line = next(x for x in SC.table(entry).splitlines() if x.startswith("synthetic-x"))
    assert "beyond" in SC.table(entry).splitlines()[0] and " 2 " in line


def test_a_rise_of_the_elements_beyond_the_drawing_is_a_fall_of_the_gate():
    from wenart.reading_check import score as SC

    def entry(beyond, total=100.0):
        v = {"total": total, "truth_kind": SC.TRUTH_KIND}
        if beyond is not None:
            v["inferred_beyond"] = beyond
        return {"truth_kind": SC.TRUTH_KIND, "projects": {"synthetic-x": v}}
    was = entry(1)
    assert any("inferred_beyond 1 -> 3" in f for f in SC.falls(was, entry(3)))
    assert SC.falls(was, entry(1)) == [] and SC.falls(was, entry(0)) == []             # the same or fewer: no fall
    assert SC.falls(entry(None), entry(5)) == []                                        # nothing stored to compare with
    assert SC.falls(None, entry(5)) == []                                               # a project scored the first time


def test_an_inferred_wall_along_a_truth_wall_or_over_a_truth_opening_is_a_false_positive_and_one_in_the_open_is_beyond():
    """synthetic-10, 17 and 20 read inferred walls on their glazed facades: they land on the truth's frames and walls, so
    they stay false positives (the lenient rule must not change those projects' scores)."""
    from wenart.reading_check import score as SC

    def level(walls, windows=()):
        d = _dict_of(list(windows))
        d["per_level"]["L0"]["walls"] = walls
        return d
    tw = {"id": "tw", "start": [0.0, 0.0], "end": [6.0, 0.0], "thickness": 0.2}
    truth = level([tw], [{"id": "t1", "center": [3.0, 0.0], "width": 1.2, "type": "window"}])
    along = {"id": "r2", "start": [0.5, 0.05], "end": [3.5, 0.05], "thickness": 0.1, "inferred": True}
    read = level([dict(tw, id="r1"), along], [{"id": "r3", "center": [3.0, 0.0], "width": 1.2, "type": "window"}])
    assert SC.match(truth, read)["walls"]["inferred_beyond"] == 0 and SC.match(truth, read)["walls"]["precision"] == 0.5
    far = dict(along, start=[0.5, 4.0], end=[3.5, 4.0])
    read = level([dict(tw, id="r1"), far], [{"id": "r3", "center": [3.0, 0.0], "width": 1.2, "type": "window"}])
    res = SC.match(truth, read)
    assert res["walls"]["inferred_beyond"] == 1 and res["walls"]["precision"] == 1.0
