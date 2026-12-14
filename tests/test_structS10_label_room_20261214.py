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
    room = next(r for r in b["rooms"] if r["id"] == "r_L0_dukkan")           # the id carries the label (M4)
    assert room["room_type"] == "other" and room["room_use"] == "shop" and room["inferred"] is True
    assert room["label_raw"] == "DÜKKAN" and room["status"] == "unverified"
    assert 105.0 < room["area_computed"] < 120.0                                  # the 12 x 10 m outline less the walls' half thickness
    assert room["area_check"]["text_m2"] == 110.0 and room["area_check"]["share"] < 0.1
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
    for text in ("DÜKKAN", "GİRİŞ HOLÜ", "ENTRANCE HALL", "SALON", "Shop", "Küche", "OTOPARK"):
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
    new = next(r for r in b["rooms"] if r["id"] == "r_L0_dukkan")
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


def test_a_shop_use_is_never_a_silent_change():
    """Review S1: the use a drawn room gets from its label carries evidence, ``adjusted_by_ai`` (by code, with the reason), a log line and a row."""
    from wenart.ingest import label_rooms as LR

    r = {"id": "r1", "level_id": "L0", "label": "Dükkan", "label_raw": "DÜKKAN", "room_type": "other", "polygon": [[0, 0], [5, 0], [5, 5], [0, 5]],
         "evidence": [{"file": "plan.dxf", "page": 1, "method": "vector", "confidence": 1.0, "entity": "TEXT:1A", "layer": "YAZI"}]}
    b = {"rooms": [r], "levels": [], "walls": [], "documents": [{"file": "plan.dxf"}]}
    log: list = []
    assert LR.mark_uses(b, log.append) == ["r1"]
    ev = r["evidence"][-2:]
    assert ev[0]["text"] == "DÜKKAN" and ev[0]["file"] == "plan.dxf" and ev[0]["entity"] == "TEXT:1A" and ev[0]["method"] == "inferred"
    assert ev[1]["rule"] == LR.RULE_ROOM and "shop" in ev[1]["note"]
    assert r["adjusted_by_ai"]["by"] == "code" and r["adjusted_by_ai"]["rule"] == LR.RULE_ROOM and r["adjusted_by_ai"]["changed"] == {"room_use": [None, "shop"]}
    assert r["adjusted_by_ai"]["reason"]
    assert len(log) == 1 and "r1" in log[0] and "shop" in log[0]
    assert b["level_inference"]["label_rooms"]["marked"] == [{"room_id": "r1", "level_id": "L0", "label": "DÜKKAN", "room_use": "shop"}]
    assert LR.mark_uses(b, log.append) == [] and len(log) == 1                     # a second run changes nothing and logs nothing
    from wenart.schema import contracts as K
    assert K.check_adjusted(r["adjusted_by_ai"], "r1") == []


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
    keys = [k for k in C.BUILTIN if k.startswith(("label_room_", "shopfront_", "window_ground_"))]
    assert len(keys) >= 16 and {"window_ground_tol_m", "window_ground_min_height_m"} <= set(keys)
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


# ---------------------------------------------------------------------------------------------- 6. review pass 1: the words, the types, the tolerances
def test_the_shop_the_door_the_flue_and_the_canopy_are_roles_of_the_one_table():
    """B1: no language in the rule's code; ``room_names.names_role`` reads ``ROLE_WORDS`` for every language of the table."""
    from wenart.ingest.room_names import names_role as N

    for text in ("DÜKKAN", "Dükkan 2", "DÜKKAN2", "MAĞAZA", "İŞYERİ", "Shop", "Retail Unit", "Ladenlokal 40 m2", "Geschäft", "Magasin", "Tienda", "Negozio", "Winkel"):
        assert N(text, "shop"), text
    for text in ("9. NOLU DÜKKAN GİRİŞİ", "BİNA GİRİŞİ", "Entrance", "Eingang", "Entrée", "Ingresso", "Ingang", "YANGIN ÇIKIŞI", "Ausgang", "Sortie", "Uscita", "Salida"):
        assert N(text, "entrance"), text
    for text in ("ASMA BACA", "Flue", "Chimney", "Schornstein", "Cheminée", "Chimenea", "Canna Fumaria"):
        assert N(text, "duct"), text
    for text in ("GİRİŞ SAÇAĞI", "Canopy", "Vordach", "Auvent", "Marquesina", "Tettoia"):
        assert N(text, "canopy"), text
    assert not N("9. NOLU DÜKKAN GİRİŞİ", "shop") and not N("SHOP ENTRANCE", "shop")      # the door of a shop is no shop
    assert not N("GİRİŞ HOLÜ", "entrance") and not N("ENTRANCE HALL", "entrance")          # a hall is no door
    assert not N("SALON", "shop") and not N("DÜKKAN'A AİT EKLENTİ", "shop")               # the annex 'of the shop' is not the shop
    for text in ("DÜKKAN EKLENTİ", "DÜKKAN EKLENTİSİ", "Çay Ocağı", "Shop Office", "Anbau", "Annexe", "Anexo", "Annesso", "Bijgebouw"):      # P2-1: the annex role
        assert N(text, "annex"), text
        assert not N(text, "shop"), text


def test_the_rule_modules_carry_no_word_of_a_language():
    """B1, as the generality test of the project words: no string of ``label_rooms`` or ``textfold`` is a word of the shop, door, flue or canopy roles."""
    import ast
    import pathlib
    import re

    from wenart import building as B
    from wenart.ingest import room_names as RN

    words = set()
    for table in RN.ROLE_WORDS.values():
        for role in ("shop", "entrance", "duct", "canopy"):
            for w in table.get(role, ()):
                if " " not in w:                                     # a compound ('Store Front', 'Porch Roof') holds code words too
                    words.add(RN._fold(w))
    for names in RN.ROLE_NAMES.values():
        words.update(RN._fold(names["shop"]).split())
    words -= {"shop", "shopfront", "entrance", "duct", "canopy", "door", "exit", "entry"}          # the role keys, 'shopfront' (the opening's own key) the others plain English the code holds
    root = pathlib.Path(__file__).resolve().parents[1] / "wenart"
    bad = []
    for rel in ("ingest/label_rooms.py", "textfold.py"):
        tree = ast.parse((root / rel).read_text(encoding="utf-8"))
        docstrings = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
                      and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant)}
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings:
                hit = set(re.findall(r"[a-z]+", B.fold_ascii(n.value).lower())) & words
                if hit:
                    bad.append((rel, n.lineno, sorted(hit)))
    assert not bad, bad


@pytest.mark.parametrize("label,room_type,is_shop", [
    ("DÜKKAN", "other", True), ("Ladenlokal", "other", True), ("9. NOLU DÜKKAN GİRİŞİ", "hall", False),
    ("DÜKKAN WC", "wc", False), ("MAĞAZA DEPOSU", "storage", False), ("SHOP STORAGE", "storage", False),
    ("7 NOLU DÜKKAN AİT DEPO", "storage", False), ("DÜKKAN'A AİT EKLENTİ", "other", False), ("SALON", "living", False),
    # review pass 2 (P2-1): a room that belongs to a shop is not the shop, whatever its own word is (three forms of 'the shop's annex', the tea kitchen, an office)
    ("DÜKKAN EKLENTİ", "other", False), ("DÜKKAN EKLENTİSİ", "other", False), ("DÜKKAN ÇAY OCAĞI", "other", False), ("Shop Office", "other", False),
])
def test_a_label_that_names_a_room_of_a_shop_keeps_its_own_type(label, room_type, is_shop):
    """S5: the shop word types a room only when nothing else does; the room of a shop is that room."""
    from wenart import building as B
    from wenart.ingest import label_rooms as LR

    assert LR.is_shop_label(label) is is_shop
    assert B.room_type_for(label) == room_type
    b = _building(_box_walls(), [(label, (5.0, 5.0), {"area_m2": 118.0})])
    made = LR.complete_labels(b)
    if label in ("9. NOLU DÜKKAN GİRİŞİ",):
        assert made == []                                                           # a door is no room
        return
    room = next((r for r in b["rooms"]), None)
    assert room is not None
    assert (room["room_type"], room.get("room_use")) == (("other", "shop") if is_shop else (room_type, None))


def test_the_shopfront_needs_a_shop_behind_it():
    """S3: a living room with a run of glazing lines keeps the reader's ordinary windows."""
    from wenart.ingest import label_rooms as LR

    salon = _building(_box_walls(front_layer="KAPI-GOR", front_t=0.08, front_parts=4), [("SALON", (5.0, 5.0), {"area_m2": 118.0})])
    LR.complete_labels(salon)
    assert salon["rooms"][0]["room_type"] == "living" and LR.shopfronts(salon) == [] and not salon["openings"]
    shop = _front_building()
    assert len(LR.shopfronts(shop)) == 1 and sum(1 for o in shop["openings"] if o.get("shopfront")) == 4
    named = _front_building()                                                       # a drawn room that names a shop but has no use yet
    named["rooms"][0].pop("room_use")
    assert len(LR.shopfronts(named)) == 1


def test_the_tolerances_are_the_readers_and_the_self_checks_own(monkeypatch):
    """S4: no second copy: the face's range is the reader's ``room_area_text_tol``, the shop's range its ``room_shop_m2``, the 'matches its text' test the
    self-check's ``AREA_TOL_SHARE`` / ``AREA_TOL_M2``."""
    import wenart.reading_check as RC
    from wenart.blender import complete as C
    from wenart.ingest import agent_build as AB
    from wenart.ingest import label_rooms as LR

    assert not [k for k in C.BUILTIN if k.startswith(("label_room_face_tol", "label_room_text_tol", "label_room_shop_m2"))]
    face = 0.0
    b = _building(_box_walls(), [("SALON", (5.0, 5.0), {"area_m2": 100.0})])        # the walls close ~118 m2: 18 % over the text
    assert len(LR.complete_labels(b)) == 1
    face = b["rooms"][0]["area_computed"]
    share = (face - 100.0) / 100.0
    assert 0.1 < share < 0.3
    real_p = AB._p
    monkeypatch.setattr(AB, "_p", lambda *a, **k: dict(real_p(*a, **k), room_area_text_tol=0.1))
    b2 = _building(_box_walls(), [("SALON", (5.0, 5.0), {"area_m2": 100.0})])
    assert LR.complete_labels(b2) == []                                              # the reader's tolerance narrowed: the same face is refused
    monkeypatch.setattr(AB, "_p", real_p)
    assert b["rooms"][0]["area_check"]["within_text_tol"] is False
    monkeypatch.setattr(RC, "AREA_TOL_SHARE", 0.5)
    b3 = _building(_box_walls(), [("SALON", (5.0, 5.0), {"area_m2": 100.0})])
    LR.complete_labels(b3)
    assert b3["rooms"][0]["area_check"]["within_text_tol"] is True                   # the self-check's tolerance widened: the same face now matches
    # a shop with no area text: the range of the reader's room_shop_m2
    monkeypatch.setattr(AB, "_p", lambda *a, **k: dict(real_p(*a, **k), room_shop_m2=[6.0, 50.0]))
    b4 = _building(_box_walls(), [("DÜKKAN", (5.0, 5.0), {})])
    assert LR.complete_labels(b4) == []


def test_within_text_tol_separates_a_near_face_from_a_far_one():
    from wenart.ingest import label_rooms as LR

    probe = _building(_box_walls(), [("SALON", (5.0, 5.0), {"area_m2": 100.0})])
    LR.complete_labels(probe)
    face = probe["rooms"][0]["area_computed"]
    for factor, within in ((1.04, True), (1.10, False)):                              # the text 4 % and 10 % under the face
        b = _building(_box_walls(), [("SALON", (5.0, 5.0), {"area_m2": face / factor})])
        LR.complete_labels(b)
        chk = b["rooms"][0]["area_check"]
        assert chk["within_text_tol"] is within, (factor, chk)


def test_the_id_is_the_labels_slug_with_a_counter_on_a_clash():
    """M4: reports that name a room from its id read 'dukkan', never 'l1'."""
    from wenart.ingest import label_rooms as LR

    b = _building(_box_walls(), [("DÜKKAN", (3.0, 5.0), {"area_m2": 118.0})])
    LR.complete_labels(b)
    assert b["rooms"][0]["id"] == "r_L0_dukkan"
    assert LR._room_id(b, "L0", "Dükkan") == "r_L0_dukkan_2" and LR._room_id(b, "L1", "Dükkan") == "r_L1_dukkan"


# ---------------------------------------------------------------------------------------------- 7. review pass 1: tests that kill the mutations (S2)
def test_the_rules_can_be_switched_off():
    from wenart.ingest import label_rooms as LR

    b = _building(_box_walls(), [("DÜKKAN", (5.0, 5.0), {"area_m2": 118.0})])
    b["level_inference"]["rules_off"] = [LR.RULE_ROOM]
    assert LR.complete_labels(b) == [] and LR.mark_uses(b) == [] and not b["rooms"]
    c = _front_building()
    c["level_inference"]["rules_off"] = [LR.RULE_FRONT]
    assert LR.shopfronts(c) == [] and not c["openings"]


def test_a_glazing_line_needs_a_frame_layer():
    """The front is thin but drawn on a masonry layer: that is a wall, no glazing."""
    from wenart.ingest import label_rooms as LR

    b = _front_building(front_layer="DUVAR", front_t=0.08)
    assert LR.shopfronts(b) == [] and not b["openings"]
    flagged = _front_building(front_layer="DUVAR", front_t=0.08)
    for w in flagged["walls"]:
        if w["id"].startswith("f"):
            w["evidence"][0]["frame_unpaired"] = True                               # the reader's own mark of an unpaired frame line
    assert len(LR.shopfronts(flagged)) == 1


def test_the_street_storey_only_with_walls_at_other_coordinates_too():
    from wenart.ingest import label_rooms as LR

    b = _front_building()
    b["levels"].append({"id": "L1", "label": "1. Kat", "order": 1, "elevation": 3.0, "ceiling_height": 2.8, "kind": "floor", "base_level_id": None})
    for w in list(b["walls"]):
        b["walls"].append(dict(w, id=w["id"] + "u", level_id="L1"))
    for r in list(b["rooms"]):
        b["rooms"].append(dict(r, id=r["id"] + "u", level_id="L1"))
    LR.shopfronts(b)
    bays = [o for o in b["openings"] if o.get("shopfront")]
    assert len(bays) == 4 and {o["wall_id"] for o in bays} == {"f0", "f1", "f2", "f3"} and {o["level_id"] for o in bays} == {"L0"}


def test_an_inner_partition_of_frame_lines_is_no_shopfront():
    """A room on one side, a closet that is no room on the other, both inside the walls' outline: a partition, not the street front."""
    from wenart.ingest import label_rooms as LR

    walls = _box_walls() + [_wall(f"p{k}", (6.0, 2.0 + 2.0 * k), (6.0, 4.0 + 2.0 * k), t=0.08, layer="KAPI-GOR") for k in range(4)]
    room = {"id": "r_left", "level_id": "L0", "label": "Dükkan", "label_raw": "DÜKKAN", "room_type": "other", "room_use": "shop",
            "polygon": [[0.2, 0.2], [5.9, 0.2], [5.9, 9.8], [0.2, 9.8]], "area_computed": 55.0, "evidence": []}
    b = _building(walls, [], rooms=[room])
    assert LR.shopfronts(b) == [] and not b["openings"]
    walls_out = [w for w in walls if not w["id"].startswith("p")]
    assert LR.shopfronts(_building(walls_out, [], rooms=[room])) == []              # and the solid front stays solid


def test_a_label_without_an_area_text_builds_the_room_when_its_face_is_closed():
    """M1, as coded: no area text, a closed face of a plausible size for the type (real14's two MUTFAK rooms)."""
    from wenart.ingest import label_rooms as LR

    b = _building(_box_walls(x1=4.0, y1=3.5), [("MUTFAK", (2.0, 1.7), {})])
    made = LR.complete_labels(b)
    assert len(made) == 1 and b["rooms"][0]["room_type"] == "kitchen" and "no area text" in made[0]["reason"]
    assert "area_check" not in b["rooms"][0]
    far = _building(_box_walls(x1=40.0, y1=30.0), [("MUTFAK", (20.0, 15.0), {})])
    assert LR.complete_labels(far) == []                                            # 1100 m2 is no kitchen: the type's range refuses it


def test_a_fixed_shopfront_pane_is_never_narrowed_by_the_pier_rule():
    """M5: ``window_order.piers`` keeps 0.4 m of wall to a facade corner for a window; a bay of a shopfront is the wall itself."""
    from wenart.blender import window_order as WO
    from wenart.ingest import label_rooms as LR

    b = _front_building()
    LR.shopfronts(b)
    b["levels"][0]["elevation"] = 0.0
    before = {o["id"]: (o["width"], o["center"]) for o in b["openings"]}
    WO.piers(b)
    assert {o["id"]: (o["width"], o["center"]) for o in b["openings"]} == before
    assert not [o for o in b["openings"] if o.get("window_pier")]


def _ground(z_south=0.0, stand=()):
    """A terrain model for ``site.ground_z``: flat, the ground of each ``stand`` platform (polygon, level) over it."""
    return {"kind": "flat", "z": {"+x": z_south, "-x": z_south, "+y": z_south, "-y": z_south}, "stand": list(stand), "warnings": [], "assumed": []}


_OUTLINE = [(0.0, 0.0), (12.0, 0.0), (12.0, 10.0), (0.0, 10.0)]


def _window_building(sills=((3.0, 0.0, 2.0), (9.0, 0.0, 1.5)), elevation=0.0, extra_levels=()):
    """A closed box with ordinary windows on its south wall: ``(x, sill, height)`` per window, ids win_L0_003, win_L0_004 ..."""
    b = _building(_box_walls(front_parts=1), [])
    b["levels"][0]["elevation"] = elevation
    b["levels"].extend(extra_levels)
    for k, (x, sill, height) in enumerate(sills, start=3):
        b["openings"].append({"id": f"win_L0_{k:03d}", "type": "window", "level_id": "L0", "wall_id": "f0", "center": [x, 0.0], "width": 1.2,
                              "sill_height": sill, "height": height})
    return b


def test_a_shopfront_pane_never_sits_under_the_ground_outside():
    """M5: the sill is the floor or the ground outside, whichever is higher; the head stays; the change is logged."""
    from wenart.blender import site as S
    from wenart.ingest import label_rooms as LR

    b = _front_building()
    LR.shopfronts(b)
    levels = b["levels"]
    assert S.raise_sills_to_ground(b, levels, _ground(0.0), _OUTLINE) == []                         # ground at the floor: nothing changes
    out = S.raise_sills_to_ground(b, levels, _ground(0.16), _OUTLINE)
    assert len(out) == 4
    o = next(x for x in b["openings"] if x.get("shopfront"))
    assert abs(o["sill_height"] - 0.16) < 1e-6 and abs(o["sill_height"] + o["height"] - 2.5) < 1e-6           # the head stays at 2.5 m
    assert o["sill_raised"]["ground_z"] == 0.16 and "the higher of the floor and the ground" in o["adjusted_by_ai"]["reason"]
    assert o["adjusted_by_ai"]["changed"]["sill_height"] == [0.0, 0.16]
    assert len(b["level_inference"]["sills_raised"]) == 4
    assert S.raise_sills_to_ground(b, levels, _ground(0.16), _OUTLINE) == []                         # a second run finds the sills on the ground already


def test_every_window_at_a_kerb_gets_its_sill_raised_to_the_ground_not_only_a_shopfront_pane():
    """P2-2 (real17's win_L0_003 / win_L0_004: ground 0.16 and 0.32 m over a sill of 0.00 m): the head stays, the drawn values stay, it is logged by code."""
    from wenart.blender import site as S

    b = _window_building()
    ground = _ground(0.0, stand=[([(0.0, -1.0), (6.0, -1.0), (6.0, 0.5), (0.0, 0.5)], 0.16), ([(6.0, -1.0), (12.0, -1.0), (12.0, 0.5), (6.0, 0.5)], 0.32)])
    out = S.raise_sills_to_ground(b, b["levels"], ground, _OUTLINE)
    assert [r["opening_id"] for r in out] == ["win_L0_003", "win_L0_004"]
    w3, w4 = b["openings"]
    assert (w3["sill_height"], w3["height"]) == (0.16, 1.84) and (w4["sill_height"], w4["height"]) == (0.32, 1.18)       # heads at 2.0 m and 1.5 m
    assert (w3["drawn_sill_height"], w3["drawn_height"]) == (0.0, 2.0) and (w4["drawn_sill_height"], w4["drawn_height"]) == (0.0, 1.5)
    assert w3["adjusted_by_ai"]["by"] == "code" and w3["adjusted_by_ai"]["rule"] == S.RULE_SILL and "kerb" in w3["adjusted_by_ai"]["reason"]
    assert w3["adjusted_by_ai"]["changed"]["sill_height"] == [0.0, 0.16] and w3["sill_raised"]["ground_z"] == 0.16
    assert [r["opening_id"] for r in b["level_inference"]["sills_raised"]] == ["win_L0_003", "win_L0_004"]
    assert S.raise_sills_to_ground(b, b["levels"], ground, _OUTLINE) == []                             # the second run finds them on the ground
    assert w3["drawn_sill_height"] == 0.0                                                                  # ... and never overwrites what was drawn


def test_a_window_deeper_than_a_light_well_a_vent_a_drawn_well_and_a_basement_window_are_left_to_the_light_well():
    """P2-2: the rule stops where a light well starts (``site.LIGHT_WELL_MIN_BELOW``, read, not copied); a window of a storey under the ground floor keeps UL158."""
    from wenart.blender import site as S

    deep = _window_building()
    assert S.raise_sills_to_ground(deep, deep["levels"], _ground(S.LIGHT_WELL_MIN_BELOW), _OUTLINE) == []          # exactly a well's depth: a well
    just = _window_building()
    assert len(S.raise_sills_to_ground(just, just["levels"], _ground(S.LIGHT_WELL_MIN_BELOW - 0.01), _OUTLINE)) == 2
    vent = _window_building(sills=((3.0, 0.0, 0.5),))
    assert S.raise_sills_to_ground(vent, vent["levels"], _ground(0.3), _OUTLINE) == []                            # a 0.5 m vent would be left 0.2 m high
    drawn = _window_building()
    drawn["site"] = {"ground": {"light_wells": [{"opening_id": "win_L0_003", "polygon": [[2, -1], [4, -1], [4, 0], [2, 0]], "source": "drawn"}]}}
    assert [r["opening_id"] for r in S.raise_sills_to_ground(drawn, drawn["levels"], _ground(0.2), _OUTLINE)] == ["win_L0_004"]
    # the storey 'L0' (-3.0 m) lies under the street storey 'L1' (0.0 m): a basement window at grade keeps its paved light well (UL158) ...
    street = {"id": "L1", "label": "Street", "order": 0, "elevation": 0.0, "ceiling_height": 2.8, "kind": "floor", "base_level_id": None}
    base = _window_building(elevation=-3.0, extra_levels=(street,))
    base["levels"][0]["order"] = -1
    assert S.raise_sills_to_ground(base, base["levels"], _ground(-2.85), _OUTLINE) == []
    # ... but a shopfront pane never has a well
    base["openings"][0]["shopfront"] = True
    assert [r["opening_id"] for r in S.raise_sills_to_ground(base, base["levels"], _ground(-2.85), _OUTLINE)] == ["win_L0_003"]


def test_no_kerb_note_for_a_window_whose_sill_was_just_put_on_the_ground():
    """P2-6: after the raise the light wells find the sill on the ground: no 'kerb ... 0.00 m over its sill' line for it (one thing said once)."""
    from wenart.blender import site as S

    ground = _ground(0.16)
    b = _window_building()
    assert len(S.raise_sills_to_ground(b, b["levels"], ground, _OUTLINE)) == 2
    wells, warnings = S.light_wells(b, b["levels"], ground, _OUTLINE)
    assert wells == [] and warnings == []
    c = _window_building()                                                        # the same windows with the rule off: the base's note stays
    c["level_inference"]["rules_off"] = [S.RULE_SILL]
    assert S.raise_sills_to_ground(c, c["levels"], ground, _OUTLINE) == []
    wells, warnings = S.light_wells(c, c["levels"], ground, _OUTLINE)
    assert wells == [] and len(warnings) == 2 and all("kerb or regraded ground" in w for w in warnings)


def test_the_sill_rule_and_the_light_wells_share_one_test_for_a_storey_under_the_ground_floor(monkeypatch):
    """P3-4: ``site.under_ground_floor`` is the one test (and ``GROUND_FLOOR_TOL_M`` the one constant): forcing it moves both rules together."""
    from wenart.blender import site as S

    lv = {"elevation": -0.04}
    assert S.under_ground_floor({"elevation": -0.06}, 0.0) and not S.under_ground_floor(lv, 0.0)          # 0.05 m of tolerance
    ground = _ground(0.16)
    for under in (False, True):
        calls = []
        monkeypatch.setattr(S, "under_ground_floor", lambda l, z, under=under: calls.append(1) or under)
        b = _window_building()
        raised = S.raise_sills_to_ground(b, b["levels"], ground, _OUTLINE)
        assert calls                                                                  # the sill rule asked it
        assert (raised == []) if under else (len(raised) == 2)                         # under the ground floor: no raise; at or above it: the raise
        calls.clear()
        c = _window_building()                                                       # the same windows, unraised: the light wells ask it too
        wells, warnings = S.light_wells(c, c["levels"], ground, _OUTLINE)
        assert calls
        if under:
            assert len(wells) == 2 and not warnings                                  # a basement window at grade keeps its well
        else:
            assert wells == [] and len(warnings) == 2                                # above it: the kerb note, no well


def test_the_sill_rule_can_be_switched_off():
    from wenart.blender import site as S

    b = _window_building()
    b["level_inference"]["rules_off"] = [S.RULE_SILL]
    assert S.raise_sills_to_ground(b, b["levels"], _ground(0.2), _OUTLINE) == [] and b["openings"][0]["sill_height"] == 0.0


def test_a_pane_that_runs_from_the_floor_has_no_outside_ledge():
    """P2-3: no stone ledge at the foot of a shopfront pane, of a window whose sill is the ground, or of glass that runs from the floor; an ordinary window keeps its ledge."""
    from wenart.blender import shell as SH

    lv = {"type": "window", "id": "L0", "elevation": 0.0, "ceiling_height": 2.8}
    assert SH.runs_from_floor({"type": "window", "id": "a", "shopfront": True, "sill_height": 0.0, "height": 2.5}, lv, False) == "a fixed shopfront pane stands on the threshold"
    assert SH.runs_from_floor({"type": "window", "id": "b", "sill_height": 0.16, "height": 1.8, "sill_raised": {"ground_z": 0.16}}, lv, False) == "its sill is the ground outside"
    assert SH.runs_from_floor({"type": "window", "id": "c", "sill_height": 0.0, "height": 2.2}, lv, False) == "the glass runs from the floor"
    assert SH.runs_from_floor({"type": "window", "id": "d", "sill_height": 0.9, "height": 1.2}, lv, False) is None                   # an ordinary window keeps its ledge
    assert SH.runs_from_floor({"type": "window", "id": "e", "sill_height": 0.3, "height": 1.2}, lv, False) is None


def test_the_outside_details_name_every_window_left_without_a_ledge_and_label_the_ledges_kept(monkeypatch):
    """P2-3 / P3-3 (no Blender: ``build_outside_details`` runs with a stub for the mesh objects): a window that runs from the floor gets one ``assumed`` entry
    with the reason ``runs_from_floor`` gives (and the count); a ledge that is kept is ``inferred`` in the manifest with its evidence."""
    from types import SimpleNamespace

    from wenart.blender import common
    from wenart.blender import shell as SH

    made = []

    def new_mesh_object(name, verts, faces, **kw):
        made.append(name)
        return SimpleNamespace(name=name, pass_index=0)

    monkeypatch.setattr(common, "new_mesh_object", new_mesh_object)
    monkeypatch.setattr(SH, "look_material", lambda library, look: SimpleNamespace(name="stone"))
    library = SimpleNamespace(textured=lambda m: False, guard_glass=lambda: SimpleNamespace(name="glass"))
    walls = [{"id": "w1", "level_id": "L0", "start": [0.0, 0.0], "end": [12.0, 0.0], "thickness": 0.2, "height": 2.8},
             {"id": "w2", "level_id": "L0", "start": [12.0, 0.0], "end": [12.0, 10.0], "thickness": 0.2, "height": 2.8},
             {"id": "w3", "level_id": "L0", "start": [12.0, 10.0], "end": [0.0, 10.0], "thickness": 0.2, "height": 2.8},
             {"id": "w4", "level_id": "L0", "start": [0.0, 10.0], "end": [0.0, 0.0], "thickness": 0.2, "height": 2.8}]
    level = {"id": "L0", "elevation": 0.0, "ceiling_height": 2.8}

    def win(oid, x, **kw):
        return dict({"id": oid, "type": "window", "level_id": "L0", "wall_id": "w1", "center": [x, 0.0], "width": 1.2, "sill_height": 0.9, "height": 1.2}, **kw)

    openings = [win("a", 1.5), win("b", 3.5, sill_height=0.0, height=2.2), win("c", 5.5, shopfront=True, sill_height=0.0, height=2.5),
                win("d", 7.5, sill_height=0.16, height=1.8, sill_raised={"ground_z": 0.16}), win("e", 9.5)]
    building = {"levels": [level], "walls": walls, "openings": openings, "rooms": []}
    manifest, assumed = [], []
    counts = SH.build_outside_details(building, level, None, library, {"sill": {}, "railing": {}}, [(0.0, 0.0), (12.0, 0.0), (12.0, 10.0), (0.0, 10.0)],
                                      {}, manifest, assumed)
    assert counts["sills"] == 2 and counts["sills_left_out"] == 3 and made == ["a_sill", "e_sill"]
    left = {a["parent"]: a for a in assumed if a["kind"] == "outside_sill_left_out"}
    assert sorted(left) == ["b", "c", "d"] and all(a["object"] == a["parent"] and a["reason"] and "value" in a for a in left.values())
    assert "runs from the floor" in left["b"]["reason"] and "shopfront" in left["c"]["reason"] and "the ground outside" in left["d"]["reason"]
    kept = [m for m in manifest if m["name"].endswith("_sill")]
    assert [m["parent"] for m in kept] == ["a", "e"]
    assert all(m["inferred"] is True and m["method"] == "inferred" and m["status"] == "assumed" and m["evidence"][0]["method"] == "inferred"
               and m["evidence"][0]["rule"] == "outside_sill" and m["evidence"][0]["note"] for m in kept)


def test_the_fixed_pane_gets_no_handle_and_no_inside_sill():
    import pathlib

    src = (pathlib.Path(__file__).resolve().parents[1] / "wenart" / "blender" / "shell.py").read_text(encoding="utf-8")
    assert 'sill = [] if shopfront else' in src and 'handles = [] if shopfront else' in src      # Blender-free pin: the build itself runs in Blender


# ---------------------------------------------------------------------------------------------- 8. through the pipeline and the self-check (S2)
import copy
import json
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC = ROOT / "projects" / "synthetic-01"


@pytest.fixture(scope="module")
def open_front(tmp_path_factory):
    """synthetic-01 with its south wall left out of the drawing: the two rooms at the front are open, their labels lie in the walls' hull and in no closed
    face. Returns ``(building as the pipeline made it, out dir)``."""
    if not (_SRC / "zemin_kat.dxf").exists():
        pytest.skip("projects/synthetic-01 not present")
    import ezdxf

    from wenart.ingest import pipeline as P

    tmp = tmp_path_factory.mktemp("s10_open_front")
    proj, out = tmp / "project", tmp / "out"
    proj.mkdir()
    out.mkdir()
    doc = ezdxf.readfile(str(_SRC / "zemin_kat.dxf"))
    msp = doc.modelspace()
    for e in list(msp):
        if e.dxftype() == "LWPOLYLINE" and [(round(q[0]), round(q[1])) for q in e.get_points()] == [(0, 0), (9600, 0), (9600, 250), (0, 250)]:
            msp.delete_entity(e)
    doc.saveas(str(proj / "zemin_kat.dxf"))
    shutil.copy(_SRC / "brief.yaml", proj / "brief.yaml")
    building, _build = P.run_project(proj, out, no_ai=True)
    return building, out


def _south_wall():
    return {"id": "w_L0_s", "level_id": "L0", "start": [0.0, 0.125], "end": [9.6, 0.125], "thickness": 0.25, "exterior": True, "status": "unverified",
            "evidence": [{"file": "zemin_kat.dxf", "method": "vector", "confidence": 1.0}]}


def test_the_pipeline_runs_the_label_rooms_after_the_rooms(open_front):
    """The call in ``pipeline.py`` (the round's cause 2: nothing made the rooms again after the walls were in): the open labels are listed with their reason."""
    building, _out = open_front
    left = building["level_inference"]["label_rooms"]["left_out"]
    assert {x["text"] for x in left} == {"SALON 24,50 m²", "YATAK ODASI"} and all("no closed face" in x["why"] for x in left)
    assert [r["id"] for r in building["rooms"]] == ["r_L0_hol", "r_L0_banyo", "r_L0_mutfak"]


def test_the_pipelines_own_reading_with_the_wall_closed_yields_the_rooms(open_front):
    """The reading as the pipeline made it, then the wall the reasoning reader's pin would add: ``LRM.run`` makes the two rooms from their faces."""
    from wenart.ingest import pipeline as P

    building, _out = open_front
    b = copy.deepcopy(building)
    b["walls"].append(_south_wall())
    log: list = []
    res = P.LRM.run(b, log.append, decisions=None)
    ids = [r["id"] for r in b["rooms"]]
    assert ids[-2:] == ["r_L0_salon", "r_L0_yatak_odasi"] and len(res["rooms"]) == 2
    salon = next(r for r in b["rooms"] if r["id"] == "r_L0_salon")
    assert salon["room_type"] == "living" and 22.0 < salon["area_computed"] < 26.0 and salon["area_check"]["text_m2"] == 24.5
    assert salon["area_check"]["within_text_tol"] is True and any("completion s10_label_room: r_L0_salon" in x for x in log)
    assert not salon.get("room_use")                                                  # a salon is no shop


def test_the_self_check_lists_the_levels_whose_labelled_area_has_no_room(open_front):
    import wenart.reading_check as RC

    building, out = open_front
    b = copy.deepcopy(building)
    b["walls"].append(_south_wall())
    (out / "building.json").write_text(json.dumps(b, default=str), encoding="utf-8")
    res = RC.check(out)
    notes = [n for n in res["notes"] if "labelled area(s) with no room" in n]
    assert notes and notes[0].startswith("L0: 2 labelled area(s)") and "SALON 24 m2" in notes[0]
    assert [f["kind"] for f in res["findings"] if f.get("kind") == "label_no_room"] == ["label_no_room"] * 2


def test_the_label_fields_are_taken_from_the_reader_s_label_block():
    from types import SimpleNamespace

    from wenart.ingest import label_rooms as LR

    block = SimpleNamespace(area_m2=127.0, area_text="127.00m²", evidence=[{"file": "x.dxf", "page": 1, "layer": "YAZI", "entity": "TEXT:7", "method": "vector",
                                                                              "confidence": 1.0, "junk": "dropped"}])
    out = LR.label_fields(block)
    assert out["area_m2"] == 127.0 and out["area_text"] == "127.00m²" and out["evidence"] == [{"file": "x.dxf", "page": 1, "layer": "YAZI", "entity": "TEXT:7",
                                                                                           "method": "vector", "confidence": 1.0}]
    assert LR.label_fields(None) == {} and LR.label_fields(SimpleNamespace(area_m2=None, evidence=None)) == {}


def test_the_pipeline_builds_the_label_rooms_itself_and_its_label_records_carry_the_label_fields(tmp_path, monkeypatch):
    """Review pass 2 (P2-4): ``run_project`` itself builds the rooms. Its own ``LRM.run`` gets the wall the reasoning reader's pin would add (a wrapper
    round the real function), and the rooms must reach the returned building, ``building.json`` and the completions; the label records the reading hands
    to it carry what ``label_fields`` gives (replaces a count of the call in the source)."""
    if not (_SRC / "zemin_kat.dxf").exists():
        pytest.skip("projects/synthetic-01 not present")
    import ezdxf

    from wenart.ingest import pipeline as P

    proj, out = tmp_path / "project", tmp_path / "out"
    proj.mkdir()
    out.mkdir()
    doc = ezdxf.readfile(str(_SRC / "zemin_kat.dxf"))
    msp = doc.modelspace()
    for e in list(msp):
        if e.dxftype() == "LWPOLYLINE" and [(round(q[0]), round(q[1])) for q in e.get_points()] == [(0, 0), (9600, 0), (9600, 250), (0, 250)]:
            msp.delete_entity(e)
    doc.saveas(str(proj / "zemin_kat.dxf"))
    shutil.copy(_SRC / "brief.yaml", proj / "brief.yaml")
    seen = {}
    real = P.LRM.run
    ev = [{"file": "probe.dxf", "layer": "YAZI", "entity": "TEXT:1", "method": "vector", "confidence": 1.0}]

    def with_pin(building, warn=None, decisions=None):
        building["walls"].append(_south_wall())                                  # the pin's wall, as apply_building would add it
        seen["places"] = [p for lv in building["levels"] for p in lv.get("reading_places") or [] if p.get("kind") == "unplaced_label"]
        return real(building, warn, decisions=decisions)

    monkeypatch.setattr(P.LRM, "run", with_pin)
    monkeypatch.setattr(P.LRM, "label_fields", lambda block: {"evidence": ev})          # what the reader's label block would give
    building, _build = P.run_project(proj, out, no_ai=True)
    assert seen["places"] and all(p.get("evidence") == ev for p in seen["places"]), seen["places"]
    ids = [r["id"] for r in building["rooms"]]
    assert "r_L0_salon" in ids and "r_L0_yatak_odasi" in ids, ids
    salon = next(r for r in building["rooms"] if r["id"] == "r_L0_salon")
    assert salon["area_check"]["text_m2"] == 24.5 and any(e.get("file") == "probe.dxf" for e in salon["evidence"])         # the label's own evidence reaches the room
    stored = json.loads((out / "building.json").read_text(encoding="utf-8"))
    assert "r_L0_salon" in [r["id"] for r in stored["rooms"]]
    assert any(c["kind"] == "label_room" for c in stored.get("completions") or [])


def test_the_generic_reader_hands_the_label_fields_to_both_its_records(tmp_path):
    """Review pass 3 (P3-1): a hand-made DXF through ``core.extract`` (no AI, 1 s): the label inside the walls' hull but in no closed face and the label
    outside the hull carry the area text, its value and the label's evidence (the two ``LRM.label_fields`` calls of ``generic/core.py``)."""
    import ezdxf
    import ezdxf.enums

    from wenart.ingest import dxf_generic as DG
    from wenart.ingest.generic import core

    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 5                                                        # cm
    msp = doc.modelspace()

    def wall(x0, y0, x1, y1):
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": "DUVAR"})

    t = 20
    wall(-t, -t, 800 + t, 0)                                                           # a U of double-line walls, the right side open, and a partition
    wall(-t, 600, 800 + t, 600 + t)
    wall(-t, 0, 0, 600)
    wall(400, 0, 412, 600)

    def text(s, at, height):
        msp.add_text(s, height=height, dxfattribs={"layer": "TEXT"}).set_placement(at, align=ezdxf.enums.TextEntityAlignment.BOTTOM_CENTER)

    for name, x in (("SALON", 200), ("YATAK ODASI", 600)):
        text(name, (x, 304), 12)
        text("23,28 m²", (x, 288), 10)
    text("MUTFAK", (1400, 300), 12)                                                    # outside the hull
    text("9,00 m²", (1400, 284), 10)
    path = tmp_path / "plan.dxf"
    doc.saveas(str(path))
    ex = core.extract(DG.read_page(path, "plan.dxf"), "L0", "plan.dxf", no_ai=True)
    places = [p for p in ex.reading_places if p.get("kind") == "unplaced_label"]
    assert [p["text"] for p in places] == ["YATAK ODASI"]
    place = places[0]
    assert place["area_m2"] == 23.28 and place["area_text"] == "23,28 m²"
    assert {e["file"] for e in place["evidence"]} == {"plan.dxf"} and all(e["layer"] == "TEXT" and e["entity"].startswith("TEXT:") for e in place["evidence"])
    assert len(place["evidence"]) == 2                                                 # the label's text and its area text
    assert [x["text"] for x in ex.label_outside] == ["MUTFAK"]
    out = ex.label_outside[0]
    assert out["area_m2"] == 9.0 and out["area_text"] == "9,00 m²" and len(out["evidence"]) == 2 and out["evidence"][0]["layer"] == "TEXT"


def test_the_attribute_of_an_insert_is_decoded_too(tmp_path):
    import ezdxf

    from wenart.cad_text import read_dxf

    doc = ezdxf.new("R2010")
    blk = doc.blocks.new("ODA")
    blk.add_attdef("AD", (0, 0), dxfattribs={"height": 0.2})
    ins = doc.modelspace().add_blockref("ODA", (1, 1))
    ins.add_attrib("AD", "D\\U+00DCKKAN", (1, 1), dxfattribs={"height": 0.2})
    path = tmp_path / "attrib.dxf"
    doc.saveas(str(path))
    for strict in (False, True):
        got, _aud = read_dxf(path, strict=strict)
        e = next(x for x in got.modelspace() if x.dxftype() == "INSERT")
        assert [a.dxf.text for a in e.attribs] == ["DÜKKAN"]


def test_the_site_plan_raises_the_sills_it_finds_under_the_ground(monkeypatch):
    """The call site: ``site.site_plan`` (the build's own ground, graded) raises the panes before it plans any light well, and says so in its warnings."""
    from wenart.blender import site as S
    from wenart.ingest import label_rooms as LR

    b = _front_building()
    LR.shopfronts(b)
    outline = [(0.0, 0.0), (12.0, 0.0), (12.0, 10.0), (0.0, 10.0)]
    real = S.terrain_model

    def high(*a, **k):
        tm = real(*a, **k)
        tm["z"] = {key: 0.16 for key in tm["z"]}
        return tm

    monkeypatch.setattr(S, "terrain_model", high)
    plan = S.site_plan(b, b["levels"], outline, "ground")
    panes = [o for o in b["openings"] if o.get("shopfront")]
    assert panes and all(abs(o["sill_height"] - 0.16) < 1e-6 for o in panes)
    assert sum("the sill is the ground" in w for w in plan["warnings"]) == len(panes)
    assert not [w for w in plan["warnings"] if "at the foot of the glazing" in w and any(o["id"] in w for o in panes)]          # P2-6: said once, not contradicted


def test_a_shop_and_a_salon_side_by_side_only_the_shops_front_is_glazed():
    """S3, per bay: the bays in front of the salon keep the reader's windows even when the shop's bays beside them are glazed."""
    from wenart.ingest import label_rooms as LR

    walls = _box_walls(front_layer="KAPI-GOR", front_t=0.08, front_parts=4)
    shop = {"id": "r_shop", "level_id": "L0", "label": "Dükkan", "label_raw": "DÜKKAN", "room_type": "other", "room_use": "shop",
            "polygon": [[0.2, 0.2], [5.95, 0.2], [5.95, 9.8], [0.2, 9.8]], "area_computed": 55.0, "evidence": []}
    salon = {"id": "r_salon", "level_id": "L0", "label": "Salon", "label_raw": "SALON", "room_type": "living",
             "polygon": [[6.05, 0.2], [11.8, 0.2], [11.8, 9.8], [6.05, 9.8]], "area_computed": 55.0, "evidence": []}
    b = _building(walls, [], rooms=[shop, salon])
    LR.shopfronts(b)
    assert {o["wall_id"] for o in b["openings"] if o.get("shopfront")} == {"f0", "f1"}


def test_a_shop_room_is_the_schemas_other_type_whatever_the_type_table_says_for_it(monkeypatch):
    """The schema has no shop type: ``other`` + ``room_use: shop``, even where the type table has only 'unknown' for the label."""
    from wenart import building as B
    from wenart.ingest import label_rooms as LR

    monkeypatch.setattr(B, "room_type_for", lambda text, *a, **k: "unknown")
    b = _building(_box_walls(), [("DÜKKAN", (5.0, 5.0), {"area_m2": 118.0})])
    assert len(LR.complete_labels(b)) == 1
    assert (b["rooms"][0]["room_type"], b["rooms"][0]["room_use"]) == ("other", "shop")
