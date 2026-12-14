"""Round S10 (14 Dec 2026): a labelled floor area is a room, never an empty basement (real13's DÜKKAN 127 m2); shopfront glazing.

One test file for the round; each cause has its own group.
"""
from __future__ import annotations

import pytest

from wenart import textfold as TF


# ---------------------------------------------------------------------------------------------- 1. one decoder for CAD texts
@pytest.mark.parametrize("raw,want", [
    ("D\\U+00DCKKAN 127.00m\\U+00B2", "DÜKKAN 127.00m²"),                     # Turkish (real13)
    ("9. NOLU D\\U+00DCKKAN G\\U+0130R\\U+0130\\U+015E\\U+0130", "9. NOLU DÜKKAN GİRİŞİ"),
    ("K\\U+00DCCHE 12,5 m\\U+00B2", "KÜCHE 12,5 m²"),                          # German
    ("Stra\\U+00DFe", "Straße"),
    ("R\\U+00C9CEPTION \\U+00C0 c\\U+00F4t\\U+00E9", "RÉCEPTION À côté"),     # French
    ("%%c20 %%p0.5 45%%d", "Ø20 ±0.5 45°"),
    ("%%uLOCAL%%u 100%%%", "LOCAL 100%"),
    ("A%%065B", "AAB"),
])
def test_decode_cad_text(raw, want):
    assert TF.decode_cad_text(raw) == want
    assert TF.decode_cad_text(want) == want                                    # decoding twice changes nothing


def test_decode_cad_text_leaves_plain_text_and_non_strings():
    s = "SALON 18.00 m2"
    assert TF.decode_cad_text(s) is s
    assert TF.decode_cad_text(None) is None
    assert TF.decode_cad_text("\\Pline") == "\\Pline"                          # MTEXT formatting is the reader's plain_text


def _dxf_with_escaped_labels(path):
    import ezdxf

    doc = ezdxf.new("R2000")
    msp = doc.modelspace()
    msp.add_text("D\\U+00DCKKAN", dxfattribs={"height": 0.2}).set_placement((1, 1))
    msp.add_mtext("K\\U+00DCCHE \\P{\\H0.75x; 12.00m\\U+00B2}", dxfattribs={"insert": (2, 2)})
    msp.add_text("%%c20", dxfattribs={"height": 0.2}).set_placement((3, 3))
    blk = doc.blocks.new("LBL")
    blk.add_text("R\\U+00C9CEPTION")
    msp.add_blockref("LBL", (4, 4))
    doc.saveas(str(path))


def _texts(doc):
    out = []
    for e in doc.modelspace():
        if e.dxftype() == "TEXT":
            out.append(e.dxf.text)
        elif e.dxftype() == "MTEXT":
            out.append(e.text)
    for b in doc.blocks:
        for e in b:
            if e.dxftype() == "TEXT":
                out.append(e.dxf.text)
    return out


def test_read_dxf_decodes_every_text_entity_both_readers(tmp_path):
    from wenart.cad_text import read_dxf

    p = tmp_path / "x.dxf"
    _dxf_with_escaped_labels(p)
    for strict in (False, True):                                               # ezdxf.readfile alone leaves the escapes: the one reader does not
        doc, _aud = read_dxf(p, strict=strict)
        got = _texts(doc)
        assert "DÜKKAN" in got and "Ø20" in got and "RÉCEPTION" in got
        assert any(t.startswith("KÜCHE") and "12.00m²" in t for t in got)
        assert not any("\\U+" in t or "%%" in t for t in got)


def test_every_reader_of_a_dxf_goes_through_the_one_reader():
    """No module opens a DXF with ezdxf's own readfile any more (the dataset converters of datasets/ read other people's files for benchmarks)."""
    import pathlib
    import re

    root = pathlib.Path(__file__).resolve().parents[1] / "wenart"
    bad = []
    for f in root.rglob("*.py"):
        rel = f.relative_to(root).as_posix()
        if rel.startswith(("datasets/", "synthetic/")) or rel == "cad_text.py":
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\bezdxf\.(?:recover\.)?readfile\(|\brecover\.readfile\(", line) and not line.lstrip().startswith("#"):
                bad.append(f"{rel}:{n}")
    assert not bad, bad


# ---------------------------------------------------------------------------------------------- 2. a labelled area is a room
def _wall(wid, a, b, t=0.2, lid="L0", layer="DUVAR", extra=None):
    ev = {"file": "x.dxf", "method": "vector", "confidence": 1.0, "layer": layer}
    ev.update(extra or {})
    return {"id": wid, "level_id": lid, "start": list(a), "end": list(b), "thickness": t, "exterior": True, "status": "verified", "evidence": [ev]}


def _box_walls(lid="L0", x0=0.0, y0=0.0, x1=12.0, y1=10.0, front_layer="DUVAR", front_t=0.2, front_parts=1):
    """A closed rectangle; the south front (y0) is built as ``front_parts`` collinear walls of ``front_layer``."""
    walls = [_wall("w1", (x1, y0), (x1, y1), lid=lid), _wall("w2", (x1, y1), (x0, y1), lid=lid), _wall("w3", (x0, y1), (x0, y0), lid=lid)]
    xs = [x0 + (x1 - x0) * k / front_parts for k in range(front_parts + 1)]
    for k in range(front_parts):
        walls.append(_wall(f"f{k}", (xs[k], y0), (xs[k + 1], y0), t=front_t, lid=lid, layer=front_layer))
    return walls


def _building(walls, labels, rooms=(), lid="L0", level_extra=None):
    lv = {"id": lid, "label": "Zemin", "order": 0, "elevation": 0.0, "ceiling_height": 2.8, "kind": "floor", "base_level_id": None,
          "reading_places": [dict({"kind": "unplaced_label", "text": t, "at": list(at), "note": "a room label in no closed face"}, **(x or {}))
                             for t, at, x in labels]}
    lv.update(level_extra or {})
    return {"levels": [lv], "walls": list(walls), "openings": [], "rooms": list(rooms), "furniture": [],
            "documents": [{"file": "x.dxf"}], "level_inference": {}}


def test_a_labelled_area_with_no_room_is_built_from_the_walls_round_it():
    from wenart.ingest import label_rooms as LR

    b = _building(_box_walls(), [("DÜKKAN", (5.0, 5.0), {"area_m2": 110.0, "area_text": "110.00m²"})])
    made = LR.complete_labels(b)
    assert len(made) == 1 and made[0]["kind"] == "label_room" and made[0]["label"] == "inferred"
    room = next(r for r in b["rooms"] if r["id"].startswith("r_L0_l"))
    assert room["room_type"] == "other" and room["room_use"] == "shop" and room["inferred"] is True
    assert room["label_raw"] == "DÜKKAN" and room["status"] == "unverified"
    assert 105.0 < room["area_computed"] < 120.0                                  # the 12 x 10 m outline less the walls' half thickness
    assert room["area_check"]["within_text_tol"] is False or room["area_check"]["share"] <= 0.3
    assert any(e.get("rule") == LR.RULE_ROOM and e.get("method") == "inferred" for e in room["evidence"])
    assert room["adjusted_by_ai"]["by"] == "code" and room["adjusted_by_ai"]["reason"]
    assert b["completions"][0]["items"] == [room["id"]]
    from wenart.schema import contracts as K
    assert K.check_completions(b) == []


def test_the_face_is_checked_against_the_area_text():
    from wenart.ingest import label_rooms as LR

    b = _building(_box_walls(), [("DÜKKAN", (5.0, 5.0), {"area_m2": 40.0})])        # the drawing says 40 m2, the walls close 118 m2
    assert LR.complete_labels(b) == [] and not b["rooms"]
    left = b["level_inference"]["label_rooms"]["left_out"]
    assert left and "outside" in left[0]["why"]


def test_a_label_outside_the_walls_is_no_room():
    from wenart.ingest import label_rooms as LR

    b = _building(_box_walls(), [("SALON", (30.0, 30.0), {"area_m2": 20.0})])
    assert LR.complete_labels(b) == [] and not b["rooms"]
    assert "no closed face" in b["level_inference"]["label_rooms"]["left_out"][0]["why"]


def test_entrance_flue_canopy_and_two_names_are_no_room():
    from wenart.ingest import label_rooms as LR

    for text in ("9. NOLU DÜKKAN GİRİŞİ", "BİNA GİRİŞİ", "ASMA BACA", "GİRİŞ SAÇAĞI", "VERANDA", "12.50 m2"):
        assert not LR.is_room_label(text), text
    for text in ("DÜKKAN", "GİRİŞ HOLÜ", "SALON", "Shop", "Küche", "OTOPARK"):
        assert LR.is_room_label(text), text
    b = _building(_box_walls(), [("SALON", (3.0, 5.0), {"area_m2": 118.0}), ("MUTFAK", (8.0, 5.0), {})])
    assert LR.complete_labels(b) == []                                            # two names in one face: left to a room_add
    assert "other names" in b["level_inference"]["label_rooms"]["left_out"][0]["why"]


def test_a_room_that_covers_the_label_is_kept_and_an_overlap_is_cut_off():
    from wenart.ingest import label_rooms as LR

    core = {"id": "r_core", "level_id": "L0", "label": "Hol", "room_type": "hall", "polygon": [[0.1, 0.1], [3.0, 0.1], [3.0, 3.0], [0.1, 3.0]],
            "area_computed": 8.41, "evidence": []}
    b = _building(_box_walls(), [("HOL", (1.0, 1.0), {}), ("DÜKKAN", (8.0, 6.0), {"area_m2": 118.0})], rooms=[core])
    made = LR.complete_labels(b)
    assert len(made) == 1                                                         # the hall's label lies in the hall already
    new = next(r for r in b["rooms"] if r["id"].startswith("r_L0_l"))
    from shapely.geometry import Polygon
    assert Polygon(new["polygon"]).intersection(Polygon(core["polygon"])).area < 0.01
    assert LR.complete_labels(b) == []                                            # a second run adds nothing
    island = dict(core, id="r_island", polygon=[[4.0, 4.0], [6.0, 4.0], [6.0, 6.0], [4.0, 6.0]])       # a room standing free inside the face leaves a hole: kept as an overlap
    b2 = _building(_box_walls(), [("DÜKKAN", (8.0, 6.0), {"area_m2": 118.0})], rooms=[island])
    assert len(LR.complete_labels(b2)) == 1


def test_an_old_record_without_an_area_takes_the_one_in_its_text():
    from wenart.ingest import label_rooms as LR

    b = _building(_box_walls(), [("SALON 118.00 m2", (5.0, 5.0), None)])
    assert LR.labels_of(b, "L0")[0]["area_m2"] == 118.0


def test_shop_words_type_a_drawn_room_too():
    from wenart.ingest import label_rooms as LR

    r = {"id": "r1", "level_id": "L0", "label": "Dükkan", "label_raw": "DÜKKAN", "room_type": "other", "polygon": [[0, 0], [5, 0], [5, 5], [0, 5]]}
    r2 = {"id": "r2", "level_id": "L0", "label": "Salon", "label_raw": "SALON", "room_type": "living", "polygon": [[6, 0], [9, 0], [9, 5], [6, 5]]}
    b = {"rooms": [r, r2], "levels": [], "walls": []}
    assert LR.mark_uses(b) == ["r1"] and r["room_use"] == "shop" and "room_use" not in r2


# ---------------------------------------------------------------------------------------------- 3. the shopfront
def _front_building(parts=4, front_layer="KAPI-GOR", front_t=0.08, lid="L0"):
    from wenart.ingest import label_rooms as LR

    b = _building(_box_walls(lid=lid, front_layer=front_layer, front_t=front_t, front_parts=parts), [("DÜKKAN", (5.0, 5.0), {"area_m2": 118.0})], lid=lid)
    LR.complete_labels(b)
    return b


def test_a_run_of_glazing_lines_on_the_street_front_is_glazed():
    from wenart.ingest import label_rooms as LR

    b = _front_building()
    made = LR.shopfronts(b)
    assert len(made) == 1 and made[0]["kind"] == "shopfront"
    bays = [o for o in b["openings"] if o.get("shopfront")]
    assert len(bays) == 4 and {o["wall_id"] for o in bays} == {"f0", "f1", "f2", "f3"}
    o = bays[0]
    assert o["type"] == "window" and o["type_raw"] == "shopfront" and o["sill_height"] == 0.0 and o["operation"] == "fixed"
    assert abs(o["width"] - (3.0 - 0.1)) < 1e-6 and abs(o["height"] - 2.5) < 1e-6        # the line less the frame; the ceiling less the lintel
    assert o["inferred"] is True and any(e.get("rule") == LR.RULE_FRONT for e in o["evidence"])
    from wenart.schema import contracts as K
    assert K.check_completions(b) == []
    assert LR.shopfronts(b) == []                                                 # a second run finds every bay glazed already


def test_a_solid_front_a_partition_a_door_and_a_short_run_are_no_shopfront():
    from wenart.ingest import label_rooms as LR

    solid = _front_building(front_layer="DUVAR", front_t=0.2)                     # masonry on a wall layer
    assert LR.shopfronts(solid) == [] and not solid["openings"]
    door = _front_building()
    door["openings"].append({"id": "d1", "type": "door", "level_id": "L0", "wall_id": "f1", "center": [4.5, 0], "width": 1.0})
    LR.shopfronts(door)
    assert {o["wall_id"] for o in door["openings"] if o.get("shopfront")} == {"f0", "f2", "f3"}        # the door's bay stays as drawn
    # two bays make a run when they are long (12 m), none when the front is short (two 2.5 m lines)
    assert len(LR.shopfronts(_front_building(parts=2))) == 1
    from wenart.ingest import label_rooms as _LR

    narrow = _building(_box_walls(x1=5.0, front_layer="KAPI-GOR", front_t=0.08, front_parts=2), [("DÜKKAN", (2.0, 5.0), {"area_m2": 48.0})])
    _LR.complete_labels(narrow)
    assert _LR.shopfronts(narrow) == [] and not [o for o in narrow["openings"] if o.get("shopfront")]


def test_a_shopfront_only_on_the_street_storey():
    from wenart.ingest import label_rooms as LR

    b = _front_building()
    b["levels"].append({"id": "L1", "label": "1. Kat", "order": 1, "elevation": 3.0, "ceiling_height": 2.8, "kind": "floor", "base_level_id": None})
    for w in list(b["walls"]):
        c = dict(w, id=w["id"] + "u", level_id="L1")
        b["walls"].append(c)
    for r in list(b["rooms"]):
        b["rooms"].append(dict(r, id=r["id"] + "u", level_id="L1"))
    LR.shopfronts(b)
    assert {o["level_id"] for o in b["openings"] if o.get("shopfront")} == {"L0"}


# ---------------------------------------------------------------------------------------------- 4. the self-check lists it
def test_the_self_check_lists_a_labelled_area_with_no_room():
    from types import SimpleNamespace

    import wenart.reading_check as RC
    from wenart.ingest.generic.model import TextRun

    def run(text, x, y, h=0.2):
        return TextRun(id=f"t{x}_{y}", text=text, box=(x, y, x + 0.12 * len(text), y + h), height=h)

    page = SimpleNamespace(texts=[run("DÜKKAN", 5, 5.3), run("127.00 m2", 5, 5.0), run("ASMA BACA", 7, 6), run("9. NOLU DÜKKAN GİRİŞİ", 14, 6)])
    tf = [1, 0, 0, 0, 1, 0]
    walls = _box_walls()
    out = RC.label_no_room_findings(page, tf, [], walls, "L0")
    assert [f["kind"] for f in out] == ["label_no_room"] and out[0]["severity"] == "major" and out[0]["drawn_m2"] == 127.0
    room = {"id": "r1", "polygon": [[0.2, 0.2], [11.8, 0.2], [11.8, 9.8], [0.2, 9.8]]}
    assert RC.label_no_room_findings(page, tf, [room], walls, "L0") == []         # a room covers it
    outside = SimpleNamespace(texts=[run("DÜKKAN", 30, 30.3), run("127.00 m2", 30, 30)])
    assert RC.label_no_room_findings(outside, tf, [], walls, "L0") == []          # outside the walls: the place checks' (RC7)


def test_the_thresholds_are_in_the_yaml_and_the_module_builtin():
    import yaml

    from wenart.blender import complete as C
    from wenart.brief import DEFAULTS_PATH

    yml = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["complete"]
    keys = [k for k in C.BUILTIN if k.startswith(("label_room_", "shopfront_"))]
    assert len(keys) >= 17
    for k in keys:
        assert yml[k] == C.BUILTIN[k], k


# ---------------------------------------------------------------------------------------------- 5. the shop's finish and program
def test_a_shop_has_a_counter_program_and_a_hard_wearing_floor():
    from shapely.geometry import Polygon

    from wenart.blender import shell as SH
    from wenart.furniture import program as PR

    poly = Polygon([(0, 0), (12, 0), (12, 10), (0, 10)])
    shop = {"id": "r1", "level_id": "L0", "room_type": "other", "room_use": "shop", "polygon": [list(p) for p in poly.exterior.coords][:-1]}
    plain = dict(shop, room_use=None)
    rows = PR._core_rows("other", 120.0, poly, {}, shop, None)
    assert rows == [("work", False, ["desk_180_2_bookshelves", "desk_160_bookshelf", "desk"])]
    assert PR._core_rows("other", 120.0, poly, {}, plain, None) == [("work", False, ["desk"])]            # every other room of that type as before
    style = {"floor": {"material": "wood_oak_whitewashed"}, "common_floor": {"material": "limestone"}}
    slot, wet = SH.floor_style(shop, style)
    assert slot["material"] == "limestone" and wet is False
    assert SH.floor_style(plain, style)[0]["material"] == "wood_oak_whitewashed"


def test_a_flue_label_in_a_room_is_no_space_of_its_area_check():
    from types import SimpleNamespace

    import wenart.reading_check as RC
    from wenart.ingest.generic.model import TextRun

    def run(text, x, y, h=0.2):
        return TextRun(id=f"t{x}_{y}", text=text, box=(x, y, x + 0.12 * len(text), y + h), height=h)

    page = SimpleNamespace(texts=[run("DÜKKAN", 5, 5.3), run("127.00 m2", 5, 5.0), run("ASMA BACA", 7, 6), run("ASMA BACA", 3, 7)])
    room = {"id": "r1", "label": "Dükkan", "polygon": [[0.2, 0.2], [11.8, 0.2], [11.8, 9.8], [0.2, 9.8]], "area_computed": 127.0}
    assert RC.area_findings(page, [1, 0, 0, 0, 1, 0], [room], "L0") == []         # not 'joins 3 labelled spaces'
