"""Round S8 (14 Dec 2026): the roof as the drawings show it; never a flat lid by default.

A section or an elevation that draws a curved roof gives a vault (``wenart.sheets.roof_curve``); a terrace title of the top
plan no longer forces a flat roof when a drawing shows a roof over an attic; a straight gable section still gives a gable;
nothing drawn gives the region's convention (a hipped tile roof, labelled inferred); a terrace top plan with a parapet gives
flat; the builder makes a real mesh of the vault; the self-check lists a roof that differs from its drawing and the default."""
from __future__ import annotations

import copy
import os
import math
import re
from pathlib import Path

import pytest

from wenart.ingest.generic.model import Stroke
from wenart.sheets import roof_curve as RC
from wenart.sheets.model import Ent, Region, Sheet, Txt

ROOT = Path(__file__).resolve().parents[1]
MPU = 0.01                                        # centimetres


def _line(i, a, b):
    return Ent(id=f"LINE:{i}", kind="LINE", layer="L", box=(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])),
               strokes=[Stroke(id=f"ent:{i}", kind="line", pts=[a, b])])


def _mark(i, value, y, x=0.0):
    """A level mark: the text over a short horizontal line at the level."""
    t = Txt(id=f"TEXT:{i}", text=f"+{value:.2f}", box=(x - 40, y + 2, x + 40, y + 22), height=20.0)
    return t, _line(f"M{i}", (x - 60, y), (x + 60, y))


def section(radius_m=19.078, eaves=13.30, apex=15.95, marks=(13.30, 15.95, 10.80, 7.70), arc=True, region_id="r1"):
    """A section region in centimetres: a roof arc (apex at ``apex``, ends at ``eaves``), the level marks of its frame (y = level)."""
    r = radius_m * 100.0
    cy = apex * 100.0 - r
    half = math.degrees(math.acos((eaves * 100.0 - cy) / r))          # the angle of the eaves ends from the horizontal
    ents, texts = [], []
    if arc:
        a0, a1 = 90.0 - (90.0 - math.degrees(math.asin((eaves * 100.0 - cy) / r))), 0
        a0 = math.degrees(math.asin((eaves * 100.0 - cy) / r))
        start, end = a0, 180.0 - a0
        pts = [(r * math.cos(math.radians(start + (end - start) * k / 40)), cy + r * math.sin(math.radians(start + (end - start) * k / 40)))
               for k in range(41)]
        ents.append(Ent(id="ARC:A1", kind="ARC", layer="roof", box=(pts[0][0], pts[0][1], pts[-1][0], apex * 100.0),
                        strokes=[Stroke(id="ent:A1", kind="arc", pts=pts,
                                        arc={"center": (0.0, cy), "radius": r, "start_deg": start, "end_deg": end})]))
    for k, v in enumerate(marks):
        t, ln = _mark(k, v, v * 100.0, x=-2500.0 + 700.0 * k)
        texts.append(t)
        ents.append(ln)
    sheet = Sheet(id="s1", space="model", file="p.dwg", page=1)
    reg = Region(id=region_id, file="p.dwg", sheet=sheet, box=(-3000, 0, 3000, 2000), geometry_box=(-3000, 0, 3000, 2000),
                 ents=ents, texts=texts, metres_per_unit=MPU, cls="section")
    return reg


# ---------------------------------------------------------------------------------------------------- the reader
def test_a_section_with_an_arc_gives_a_vault_with_the_drawn_rise():
    w: list = []
    found = RC.vault_roof([section()], [], {"axis": "x", "flipped": None}, {"relative": None, "value": None}, lambda r: None, w)
    v = found["vault"]
    assert v["rise_m"] == pytest.approx(2.65, abs=0.05) and v["chord_m"] == pytest.approx(19.4, abs=0.15)
    assert v["eaves_z"] == pytest.approx(13.30, abs=0.01) and v["apex_z"] == pytest.approx(15.95, abs=0.01)
    assert v["segments"] == 12 and len(v["profile"]) == 13 and len(v["segment_names"]) == 12
    assert v["profile"][0][1] == v["profile"][-1][1] == v["eaves_z"] and max(q[1] for q in v["profile"]) == v["apex_z"]
    assert v["span_axis"] == "x" and v["axis_source"] == "section cut line" and v["kind"] == "segmental"
    assert found["eaves_height"]["method"] == "vector" and found["ridge_height"]["evidence"]
    assert any(e.get("rule") == "roof_curve" for e in found["evidence"]) and any("vault" in x for x in w)


def test_the_datum_puts_the_marks_on_building_z():
    found = RC.vault_roof([section()], [], None, {"relative": None, "value": 2.5}, lambda r: None, [])
    assert found["vault"]["span_axis"] is None                               # no cut line: the builder decides, listed
    assert found["vault"]["apex_z"] == pytest.approx(15.95, abs=0.01) and any("no datum" in n for n in found["vault"]["notes"])
    # review S6: the printed marks are relative ('+13.30'): building z = printed - the datum's relative level, exactly
    rel = RC.vault_roof([section()], [], None, {"relative": 2.5, "value": None}, lambda r: None, [])
    assert rel["vault"]["apex_z"] == pytest.approx(13.45, abs=0.001) and rel["vault"]["eaves_z"] == pytest.approx(10.80, abs=0.001)
    # absolute marks ('13.30', no sign), the datum's absolute value 2.5: the same heights
    ab = section()
    for t in ab.texts:
        t.text = t.text.lstrip("+")
    got = RC.vault_roof([ab], [], None, {"relative": None, "value": 2.5}, lambda r: None, [])
    assert got["vault"]["apex_z"] == pytest.approx(13.45, abs=0.001) and got["vault"]["eaves_z"] == pytest.approx(10.80, abs=0.001)


def test_a_straight_section_draws_no_vault_and_a_flat_arc_is_no_roof():
    assert RC.vault_roof([section(arc=False)], [], None, None, lambda r: None, []) is None
    assert RC.curves(section(radius_m=2.0), MPU) == []                       # a tight arc (a door swing) is no roof curve


def test_an_elevation_that_draws_the_same_curve_confirms_it_and_a_different_one_is_listed():
    sec, elev = section(), section(region_id="r2")
    found = RC.vault_roof([sec], [elev], {"axis": "x", "flipped": None}, {"relative": None, "value": None}, lambda r: "x", [])
    assert [s["agrees"] for s in found["vault"]["seen_in"]] == [True, True] and not found["vault"]["conflicts"]
    other = section(apex=17.5, region_id="r3")
    w: list = []
    found = RC.vault_roof([sec], [other], None, None, lambda r: None, w)
    assert found["vault"]["conflicts"] and any("draws a curve" in x for x in w)


def test_the_thresholds_are_pinned_between_yaml_and_the_module():
    import yaml
    from wenart.blender.complete import roofs as CR

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    for key, value in RC.BUILTIN.items():
        assert block[key] == value, key
    for key, value in CR.ROOF_BUILTIN.items():
        assert block[key] == value, key
    assert block["vault_covering"] and block["vault_end_wall_t_m"] == 0.20
    assert block["roof_default_by_region"]["tr"] == {"type": "hip", "pitch_pct": 30.0, "overhang_m": 0.5, "covering": "clay_tiles"}
    assert yaml.safe_load((ROOF := ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["brief"]["roof_default"] == "auto"


# ---------------------------------------------------------------------------------------------------- the decision
def _decision(roof, sections, elevations=(), **kw):
    from wenart.sheets import exterior as EX

    w, conflicts = [], []
    out = EX.vault_decision(roof, kw.get("plan_roof"), list(sections), list(elevations), {"axis": "x", "flipped": None},
                            {"datum": {"relative": None, "value": None}, "roof": kw.get("heights_roof") or {}}["datum"] and
                            {"datum": {"relative": None, "value": None}, "roof": kw.get("heights_roof") or {}}, None, None, w,
                            lambda kind, ids, text, resolution: conflicts.append(text), None)
    return out, w, conflicts


def test_the_order_is_logged_and_a_section_curve_makes_the_vault():
    out, w, _c = _decision(None, [section()])
    assert out["type"] == "vault" and out["type_source"] == "section"
    assert out["decision"]["order"] == ["brief", "roof_plan", "section", "elevation", "roof_words", "block_definitions", "terrace_plan",
                                        "parapet_evidence", "storey_limit", "region_default"]
    assert out["decision"]["chosen"] == "section" and out["vault"]["rise_m"] == pytest.approx(2.65, abs=0.05)
    assert out["roof_over_attic"] is False and any("roof: decision" in x for x in w)


def test_a_straight_section_keeps_its_gable_and_a_roof_plan_wins_over_a_curve():
    gable = {"type": "gable", "type_source": "section", "evidence": []}
    out, _w, _c = _decision(copy.deepcopy(gable), [section(arc=False)])
    assert out == gable                                                      # no curve: the straight reader's roof is untouched
    plan = {"type": "hip", "type_source": "roof_plan", "evidence": []}
    out, _w, conflicts = _decision(plan, [section()])
    assert out["type"] == "hip" and conflicts and "the roof plan wins" not in out.get("note", "")


def test_the_attic_word_marks_the_roof_as_built_over_the_attic():
    sec = section()
    sec.texts.append(Txt(id="TEXT:ATT", text="ÇATI ARASI", box=(-50, 1370, 50, 1390), height=20.0))
    out, _w, _c = _decision(None, [sec])
    assert out["roof_over_attic"] is True and "terrace plan" in out["decision"]["reason"]


# ---------------------------------------------------------------------------------------------------- to_building
def _vault_sheets(over_attic=True):
    sec = section()
    sec.texts.append(Txt(id="TEXT:ATT", text="ÇATI ARASI", box=(-50, 1370, 50, 1390), height=20.0))
    out, _w, _c = _decision(None, [sec])
    out["roof_over_attic"] = over_attic
    return {"heights": {}, "exterior": {"roof": out}}


def _top_house():
    levels = [{"id": "L0", "order": 0, "elevation": 0.0, "ceiling_height": 2.7},
              {"id": "L1", "order": 1, "elevation": 3.0, "ceiling_height": 2.7, "roof_terrace": True, "label": "TERAS KATI"}]
    walls = [{"id": f"w{k}", "level_id": "L1", "start": list(a), "end": list(b), "thickness": 0.25, "height": 2.7}
             for k, (a, b) in enumerate([((0, 0), (18, 0)), ((18, 0), (18, 9)), ((18, 9), (0, 9)), ((0, 9), (0, 0))])]
    rooms = [{"id": "r1", "level_id": "L1", "polygon": [[0, 0], [18, 0], [18, 9], [0, 9]]}]
    return levels, rooms, walls


def test_a_terrace_title_no_longer_forces_a_flat_roof_when_a_section_shows_a_roof_over_the_attic():
    from wenart.sheets import to_building as TB

    levels, rooms, walls = _top_house()
    b = {"levels": levels, "rooms": rooms, "walls": walls}
    sheets = _vault_sheets()
    warns: list = []
    assert TB.roof_terrace(b, sheets, warns.append) is None                  # no parapet conversion, no stair-house roof
    assert not any(w.get("parapet") for w in walls) and levels[1]["roof_terrace_overridden"]["rule"] == "roof_over_attic"
    roof = TB.roof_block(sheets, levels, rooms, walls)
    assert roof["type"] == "vault" and roof["over_level_id"] == "L1" and roof["roof_over_attic"] is True
    assert roof["vault"]["profile"] and roof["decision"]["chosen"] == "section" and roof["covering_default"] == "standing_seam" and roof["covering"] is None
    assert roof["covering_source"] == "inferred" and roof["overhang"]["method"] == "derived"
    assert roof["overhang"]["value"] == pytest.approx((19.4 - 18.25) / 2, abs=0.1)     # the chord less the outer faces
    assert roof.get("profile") is None


def test_without_a_drawn_roof_the_terrace_title_still_gives_the_flat_stair_house_roof():
    from wenart.sheets import to_building as TB

    levels, rooms, walls = _top_house()
    rooms = [{"id": "st", "level_id": "L1", "polygon": [[7, 3], [11, 3], [11, 6], [7, 6]]}]       # the stair house
    walls.append({"id": "h1", "level_id": "L1", "start": [7, 6], "end": [11, 6], "thickness": 0.2, "height": 2.7})
    b = {"levels": levels, "rooms": rooms, "walls": walls}
    sheets = {"heights": {"roof_terrace": {"floor_mark": 3.0, "parapet_height": 0.9, "house_height": 3.0}}}
    terrace = TB.roof_terrace(b, sheets, lambda t: None)
    assert terrace is not None and any(w.get("parapet") for w in walls)


# ---------------------------------------------------------------------------------------------------- the default
def _plain_house(labels=("Salon", "Yatak Odası", "Mutfak", "Banyo"), extra=None):
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "order": 0},
                    {"id": "L1", "elevation": 3.0, "ceiling_height": 2.7, "order": 1}],
         "rooms": [{"id": f"r{k}", "level_id": "L0" if k % 2 else "L1", "label": lab, "room_type": "living",
                    "polygon": [[0, 0], [8, 0], [8, 6], [0, 6]]} for k, lab in enumerate(labels)],
         "walls": [{"id": f"w{lid}{k}", "level_id": lid, "start": list(a), "end": list(c), "thickness": 0.25, "height": 2.7}
                   for lid in ("L0", "L1") for k, (a, c) in enumerate([((0, 0), (8, 0)), ((8, 0), (8, 6)), ((8, 6), (0, 6)), ((0, 6), (0, 0))])],
         "openings": [], "furniture": [], "roof": None}
    b.update(extra or {})
    return b


def test_nothing_drawn_gives_the_regions_hipped_roof_labelled_inferred():
    from wenart.blender.complete import roofs as CR

    tr = CR.default_roof(_plain_house(("Salon", "Yatak Odasi", "Mutfak", "Banyo")))
    assert tr["type"] == "hip" and tr["covering_default"] == "clay_tiles" and tr["covering"] is None and tr["covering_source"] == "inferred" and tr["inferred"] is True
    assert tr["inference"]["region"] == "tr" and tr["inference"]["pitch_pct"] == 30.0 and tr["inference"]["rule"] == "f1_roof_cover"
    assert tr["pitches_deg"][0]["value"] == pytest.approx(math.degrees(math.atan(0.3)), abs=0.01)
    assert tr["pitches_deg"][0]["method"] == "assumed" and tr["overhang"]["value"] == 0.5 and tr["overhang"]["method"] == "assumed"
    assert tr["evidence"][0]["method"] == "inferred" and "Turkish" not in tr["note"] and "(tr)" in tr["note"]
    other = CR.default_roof(_plain_house(("Living", "Bedroom", "Kitchen", "Bath")))
    assert other["type"] == "hip" and other["covering_default"] == "concrete_tiles" and other["inference"]["region"] == "default"


def test_a_terrace_top_plan_with_a_parapet_or_the_brief_gives_flat_and_the_brief_pitched_forces_the_convention():
    from wenart.blender.complete import roofs as CR

    b = _plain_house()
    for w in b["walls"]:
        w["parapet"] = w["level_id"] == "L1"                                    # the top storey's outer walls are a parapet
        w["height"] = 1.1 if w["parapet"] else 2.7
    flat = CR.default_roof(b)
    assert flat["type"] == "flat" and "parapet" in flat["inference"]["reason"] and flat["inferred"] is True
    assert flat["inference"]["parapet_evidence"]["share"] == 1.0 and flat["decision"]["chosen"] == "parapet_evidence"
    assert CR.default_roof(_plain_house(), "flat")["type"] == "flat"
    b2 = _plain_house()
    b2["levels"][1]["roof_terrace"] = True
    assert CR.default_roof(b2)["type"] == "flat" and CR.default_roof(b2, "pitched")["type"] == "hip"


def test_the_default_roof_builds_in_the_roof_model():
    from wenart.blender import complete as CO, roof as R

    b = _plain_house()
    made = CO.run(b, {"warnings": [], "assumed": []}, "roof")
    assert [m["kind"] for m in made] == ["roof_default"]
    model = R.roof_model(b["roof"], b)
    assert model["type"] == "hip" and model["convex"] and len(model["planes"]) == 4


# ---------------------------------------------------------------------------------------------------- the builder
def _vault_building(top_walls=True):
    """A one-storey building under a vault; ``top_walls=False``: its walls belong to the storey under the roof's storey (L0) and the
    roof's own storey L1 has none drawn, so the vault's ends stand open."""
    prof = []
    r = 19.078
    cy = 13.45 - r
    for k in range(13):
        th = math.radians(120.56 - 61.12 * k / 12)
        prof.append([round(r * math.cos(th), 3), round(cy + r * math.sin(th), 3)])
    walls = [{"id": f"w{k}", "level_id": "L1", "start": list(a), "end": list(c), "thickness": 0.25, "height": 2.7, "exterior": True}
             for k, (a, c) in enumerate([((0, 0), (17, 0)), ((17, 0), (17, 10)), ((17, 10), (0, 10)), ((0, 10), (0, 0))])]
    b = {"levels": [{"id": "L1", "elevation": 10.8, "ceiling_height": 2.7}], "walls": walls, "rooms": [], "openings": []}
    if not top_walls:
        for w in walls:
            w["level_id"] = "L0"
        b["levels"].insert(0, {"id": "L0", "elevation": 8.0, "ceiling_height": 2.7})
    roof = {"type": "vault", "type_source": "section", "over_level_id": "L1", "outline": None, "openings": [], "planes": [],
            "assumed": [], "eaves_height": {"value": 10.8, "method": "vector"}, "ridge_height": {"value": 13.45, "method": "vector"},
            "overhang": {"value": 1.075, "method": "derived"}, "thickness": {"value": 0.2, "method": "vector"},
            "vault": {"kind": "segmental", "span_axis": "x", "profile": prof, "chord_m": 19.4, "rise_m": 2.65,
                      "eaves_z": 10.8, "apex_z": 13.45}}
    if not top_walls:
        roof["footprint_levels"] = ["L0"]
    return b, roof


def test_the_vault_is_a_real_mesh_of_twelve_facets_with_the_drawn_apex():
    from wenart.blender import roof as R

    b, roof = _vault_building()
    m = R.roof_model(roof, b)
    assert m["type"] == "vault" and m["convex"] is True and len(m["planes"]) == 12
    assert m["ridge_z"] == pytest.approx(13.45, abs=0.01) and m["eaves_z"] == pytest.approx(10.8, abs=0.01)
    assert R.top_z(m, 8.5, 5.0) == pytest.approx(13.45, abs=0.05)             # over the middle of the footprint
    assert R.top_z(m, 8.5, 5.0) > R.top_z(m, 1.0, 5.0) > R.top_z(m, -1.0, 5.0) >= 10.8 - 0.01
    assert [p["id"] for p in m["planes"]][:2] == ["vault_segment_1", "vault_segment_2"]
    verts, faces, slots = R.roof_solid(m)
    assert len(verts) > 100 and len(faces) == len(slots) and set(slots) == {0, 1, 2}
    assert R.ridge_lines(m) == []                                              # one sheet: no ridge tiles on the facet joints


def test_a_vault_covering_is_a_sheet_and_its_edge_a_fascia():
    from wenart.blender import build as B

    cov, fascia, note = B.roof_slot_looks({"type": "vault"}, {"roof": {"material": "concrete_tiles", "colour": "red"}})
    assert cov["material"] == "standing_seam" and fascia["material"] and note["field"] == "fascia_material"
    cov2, _f, _n = B.roof_slot_looks({"type": "vault"}, {"roof": {"material": "gravel", "colour": "grey"}})
    assert cov2["material"] == "gravel"


def test_the_schemas_know_the_vault():
    import json

    for name in ("sheets", "building"):
        text = (ROOT / "wenart" / "schema" / f"{name}.schema.json").read_text(encoding="utf-8")
        json.loads(text)
        assert '"vault"' in text


# ---------------------------------------------------------------------------------------------------- the self-check
def test_the_self_check_lists_a_roof_that_differs_from_its_drawing_and_the_inferred_default():
    from wenart import reading_check as RCK

    drawn = {"exterior": {"roof": {"type": "vault", "type_source": "section", "ridge_height": {"value": 13.45}}}}
    flat = {"levels": [{"id": "L1"}], "roof": {"type": "flat", "type_source": "roof_terrace", "over_level_id": "L1",
                                              "ridge_height": {"value": 13.0}}}
    f = RCK.roof_findings(flat, drawn)
    assert [x["claim"] for x in f] == ["roof_profile"] and f[0]["severity"] == "major" and "vault" in f[0]["message"]
    same = {"levels": [{"id": "L1"}], "roof": {"type": "vault", "over_level_id": "L1", "ridge_height": {"value": 13.30}}}
    assert RCK.roof_findings(same, drawn) == []                                # 0.15 m apart: inside roof_profile_tol_m
    high = {"levels": [{"id": "L1"}], "roof": {"type": "vault", "over_level_id": "L1", "ridge_height": {"value": 14.0}}}
    assert [x["claim"] for x in RCK.roof_findings(high, drawn)] == ["roof_profile"]
    none = _plain_house()
    d = RCK.roof_findings(none, {})
    assert [x["claim"] for x in d] == ["roof_default"] and d[0]["severity"] == "minor" and "inferred default" in d[0]["message"]
    inferred = copy.deepcopy(none)
    from wenart.blender.complete import roofs as CR
    inferred["roof"] = CR.default_roof(inferred)
    assert [x["claim"] for x in RCK.roof_findings(inferred, {})] == ["roof_default"]
    drawn_roof = {"levels": [{"id": "L1"}], "roof": {"type": "gable", "over_level_id": "L1"}}
    assert RCK.roof_findings(drawn_roof, {}) == []                             # a drawn roof is no default


def test_the_new_completion_kind_is_in_the_contract():
    from wenart.schema import contracts as K

    assert "roof_default" in K.COMPLETION_KINDS and "vault" in re.findall(r'"(vault)"', (ROOT / "wenart" / "blender" / "roof.py").read_text())


def test_the_vault_covers_the_wider_storey_it_springs_from_and_its_overhang_fits_the_chord():
    from wenart.blender import roof as R
    from wenart.sheets import to_building as TB

    def box(lid, x0, x1, y1=9.0):
        return [{"id": f"{lid}{k}", "level_id": lid, "start": list(a), "end": list(c), "thickness": 0.25, "height": 2.7, "exterior": True}
                for k, (a, c) in enumerate([((x0, 0), (x1, 0)), ((x1, 0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, 0))])]

    levels = [{"id": "L0", "order": 0, "elevation": 0.0, "ceiling_height": 2.7},
              {"id": "L1", "order": 1, "elevation": 3.0, "ceiling_height": 2.7}]
    walls = box("L0", 0.0, 18.0) + box("L1", 2.0, 16.0)                         # the attic is set back from the facades
    sheets = _vault_sheets()
    roof = TB.roof_block(sheets, levels, [], walls)
    assert roof["footprint_levels"] == ["L1", "L0"]
    assert roof["overhang"]["value"] == pytest.approx((19.4 - 18.25) / 2, abs=0.01) and "L0" in roof["overhang"]["note"]
    b = {"levels": levels, "walls": walls, "rooms": [], "openings": []}
    m = R.roof_model(roof, b)
    xs = [p[0] for p in m["outline"]]
    assert min(xs) < -0.4 and max(xs) > 18.4                                    # over the whole building, not the attic's walls
    # a storey that does not fit the chord is no footprint of the vault
    wide = box("L0", 0.0, 25.0) + box("L1", 2.0, 16.0)
    assert "footprint_levels" not in TB.roof_block(sheets, levels, [], wide)


def test_the_default_roof_and_the_vault_roof_pass_the_building_schema_and_the_contracts():
    import json

    from wenart import building as B
    from wenart.blender.complete import roofs as CR

    example = json.loads((ROOT / "docs" / "examples" / "building_m10.example.json").read_text(encoding="utf-8"))
    assert B.validation_errors(example) == []
    for roof in (CR.default_roof(example), CR.default_roof(example, "flat")):
        b = copy.deepcopy(example)
        b["roof"] = roof
        assert B.validation_errors(b) == [], roof["type"]
    b = copy.deepcopy(example)
    from wenart.sheets import to_building as TB

    levels, rooms, walls = _top_house()
    b["roof"] = TB.roof_block(_vault_sheets(), levels, rooms, walls)
    assert b["roof"]["type"] == "vault" and B.validation_errors(b) == []


def test_the_builder_fits_the_overhang_again_to_the_walls_of_the_build():
    """The pipeline's later stages change the walls (closed outlines, completed walls): the chord lands on the walls' outer faces."""
    from wenart.blender import roof as R

    b, roof = _vault_building()                      # one storey, walls 17 x 10 (outer extent 17.25 along x)
    roof["vault"]["overhang_from_chord"] = True
    roof["overhang"] = {"value": 0.2, "method": "derived"}      # a stale value from an earlier stage
    m = R.roof_model(roof, b)
    xs = [p[0] for p in m["outline"]]
    assert max(xs) - min(xs) == pytest.approx(19.4, abs=0.02)   # the chord, not the stale overhang
    assert m["eaves_z"] == pytest.approx(10.8, abs=0.02) and any("puts the chord" in n for n in m["notes"])
    assert R.VAULT_OVERHANG_MAX_M == 1.5


def test_the_overhang_limit_is_pinned_to_the_yaml():
    import yaml
    from wenart.blender import roof as R

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    assert block["vault_overhang_max_m"] == R.VAULT_OVERHANG_MAX_M


# ---------------------------------------------------------------------------------------------------- review 1: B1, B2
def _hit(verts, faces, a, b):
    """True when the segment a-b crosses a face (quads split in triangles; Moller-Trumbore on the segment)."""
    import numpy as np

    d = np.array(b, float) - np.array(a, float)
    for f in faces:
        for tri in ((f[0], f[1], f[2]), (f[0], f[2], f[3])):
            v0, v1, v2 = (np.array(verts[i], float) for i in tri)
            e1, e2 = v1 - v0, v2 - v0
            h = np.cross(d, e2)
            det = float(e1 @ h)
            if abs(det) < 1e-12:
                continue
            s = np.array(a, float) - v0
            u = float(s @ h) / det
            q = np.cross(s, e1)
            v = float(d @ q) / det
            t = float(e2 @ q) / det
            if u >= 0 and v >= 0 and u + v <= 1 and 0 <= t <= 1:
                return True
    return False


def _with_spaces(spaces, top_walls=True):
    b, roof = _vault_building(top_walls)
    b["site"] = {"outdoor_spaces": spaces}
    return b, roof


def _space(i, poly, **kw):
    return dict({"id": i, "kind": "terrace", "level_id": "L1", "polygon": poly, "cover": None, "roof": None}, **kw)


def test_the_vault_is_cut_by_the_open_terrace_of_its_storey():
    from wenart.blender import roof as R

    b0, roof0 = _vault_building()
    whole = R.roof_model(roof0, b0)
    assert R.covers(whole, 9.0, 2.0)                                             # without a terrace the roof is over every point
    b, roof = _with_spaces([_space("os_a", [[6, -3], [12, -3], [12, 4], [6, 4]])])      # reaches the outline: a notch
    m = R.roof_model(roof, b)
    assert not R.covers(m, 9.0, 2.0) and R.covers(m, 3.0, 2.0) and R.covers(m, 9.0, 7.0)
    assert [c["id"] for c in m["cutouts"]] == ["os_a"] and m["cutouts"][0]["share_under"] > 0.7
    assert any(a["field"] == "roof_cutouts" for a in m["assumed"])
    area = lambda mm: abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(mm["outline"], mm["outline"][1:] + mm["outline"][:1]))) / 2
    assert area(m) < area(whole) - 20.0
    b2, roof2 = _with_spaces([_space("os_h", [[6, 3], [9, 3], [9, 6], [6, 6]])])        # inside the outline: a hole
    m2 = R.roof_model(roof2, b2)
    assert not R.covers(m2, 7.5, 4.5) and R.covers(m2, 3.0, 4.5) and [o["id"] for o in m2["openings"]] == ["cut_os_h"]
    # an area that carries a cover, a roof_only canopy and an area of another storey cut nothing
    b3, roof3 = _with_spaces([_space("c", [[6, -3], [12, -3], [12, 4], [6, 4]], cover={"x": 1}),
                              _space("r", [[6, -3], [12, -3], [12, 4], [6, 4]], roof_only=True),
                              _space("o", [[6, -3], [12, -3], [12, 4], [6, 4]], level_id="L0")])
    assert R.covers(R.roof_model(roof3, b3), 9.0, 2.0)


def test_the_ends_of_the_vault_are_closed_by_a_wall_under_the_profile_where_no_wall_is_drawn():
    from wenart.blender import roof as R

    b, roof = _vault_building(top_walls=False)
    m = R.roof_model(roof, b)
    runs = m["end_walls"]
    assert {r["kind"] for r in runs} == {"end"} and len(runs) == 2                   # the two gable ends, not the springing lines
    assert all(r["max_h"] == pytest.approx(2.45, abs=0.1) for r in runs)
    verts, faces = R.end_wall_solid(runs)
    outline_ys = sorted(p[1] for p in m["outline"])
    for y_end, y_from in ((outline_ys[0], outline_ys[0] - 3.0), (outline_ys[-1], outline_ys[-1] + 3.0)):
        assert _hit(verts, faces, (8.5, y_from, 12.0), (8.5, y_end + (3.0 if y_from < y_end else -3.0), 12.0))
    assert not _hit(verts, faces, (8.5, -3.0, 14.5), (8.5, 3.0, 14.5))              # over the apex nothing stands
    assert min(v[2] for v in verts) == pytest.approx(10.8) and max(v[2] for v in verts) == pytest.approx(13.25, abs=0.02)
    assert any(a["field"].startswith("end_wall:") for a in m["assumed"])
    # the edge of a terrace gets no wall: the terrace is open to the sky, its edge is a drawn wall or a railing
    b2, roof2 = _with_spaces([_space("os_a", [[6, -3], [12, -3], [12, 4], [6, 4]])], top_walls=False)
    m2 = R.roof_model(roof2, b2)
    assert {r["kind"] for r in m2["end_walls"]} == {"end"}
    v2, f2 = R.end_wall_solid(m2["end_walls"])
    assert not _hit(v2, f2, (9.0, 1.0, 12.0), (9.0, 6.0, 12.0))                      # from the terrace into the roofed part: open


def test_a_drawn_wall_of_the_storey_closes_the_end_and_no_end_wall_stands_in_front_of_it_or_its_openings():
    """Pass 2, B1 (a top storey whose end walls stood 0.1 to 0.5 m in front of drawn windows and terrace doors)."""
    from wenart.blender import roof as R

    b, roof = _vault_building()                                      # the top storey's own walls stand at the ends (y = 0 and 10)
    b["openings"] = [{"id": "w1", "level_id": "L1", "type": "window", "wall_id": "w0", "center": [8.5, 0.0], "width": 1.2,
                      "sill_height": 0.9, "height": 1.2}]
    m = R.roof_model(roof, b)
    # the drawn walls (x 0 to 17) close both ends (cut to the underside by the build); only the springing corners beyond their
    # ends, under the overhang, stand open and get a low piece each (pass 5: the end face is closed down to the springing)
    assert len(m["end_walls"]) == 4 and all(max(p[0] for p in r["path"]) <= 0.0 or min(p[0] for p in r["path"]) >= 17.0 for r in m["end_walls"])
    assert all(r["max_h"] < 0.5 for r in m["end_walls"])
    # a part of the end with no drawn wall gets one, but never within a drawn opening
    b["walls"] = [w for w in b["walls"] if w["id"] != "w0"] + [
        {"id": "wa", "level_id": "L1", "start": [0, 0], "end": [5, 0], "thickness": 0.25, "height": 2.7, "exterior": True}]
    b["openings"][0].update({"wall_id": "wa", "center": [8.5, 0.0]})
    m2 = R.roof_model(roof, b)
    south = [r for r in m2["end_walls"] if r["path"][0][1] < 5]
    assert south and all(max(p[0] for p in r["path"]) <= 0.0 or min(p[0] for p in r["path"]) >= 5.0 - 0.01 for r in south)    # none along the drawn part (a corner piece beyond its end is the springing)
    assert all(abs(p[0] - 8.5) > 0.6 + 0.3 - 0.01 for r in south for p in r["path"])                 # none within the window and its margin


def test_a_drawn_wall_lower_than_the_roofs_underside_is_raised_to_it_and_a_railing_or_an_interior_wall_is_not():
    """Pass 3, S4: the railing stands where the roof is high (a wrong rule would raise it), the interior wall stands at the facade."""
    from wenart.blender import roof as R

    b, roof = _vault_building()
    for w in b["walls"]:
        w["height"] = 2.0 if w["id"] == "w2" else 1.1                 # the north end wall 2.0 m, the south one a 1.1 m railing
    m = R.roof_model(roof, b)
    raised = [r for r in m["end_walls"] if r["kind"] == "raised"]
    assert {r["wall_id"] for r in raised} == {"w2"}                                       # w0's underside is 2 m over its top: still a railing
    assert min(R.underside_z(m, x, 0.0) for x in (6.0, 8.5, 11.0)) - (10.8 + 1.1) > 1.0   # (the rail stands under the high part)
    assert all(r["z0"] == pytest.approx(12.8) for r in raised)                              # the drawn height 2.0 m kept
    assert all(r["max_h"] == pytest.approx(13.25 - 12.8, abs=0.06) for r in raised)
    assert all(r["t"] == pytest.approx(0.25) for r in raised)
    assert all(a["reason"].startswith(("the drawn wall", "the vault")) for a in m["assumed"] if a["field"].startswith("end_wall:"))
    # the raised piece lies on the drawn axis (the outer path is half a thickness off it, the prism's centre line is on it)
    w2 = next(w for w in b["walls"] if w["id"] == "w2")
    for r in raised:
        nx, ny = r["normal"]
        centre = [(x + nx * r["t"] / 2.0, y + ny * r["t"] / 2.0) for x, y, _z in r["path"]]
        assert all(abs(y - w2["start"][1]) <= 0.01 for _x, y in centre)
    # an interior wall (not exterior) at the same place is never raised, whatever its height
    b2, roof2 = _vault_building()
    for w in b2["walls"]:
        w["height"] = 2.0
        w["exterior"] = w["id"] != "w0"
    m2 = R.roof_model(roof2, b2)
    assert {r["wall_id"] for r in m2["end_walls"] if r["kind"] == "raised"} == {"w2"}


def test_no_end_wall_crosses_the_outward_ray_of_a_drawn_opening_whatever_the_set_back():
    """Pass 3, S1: the facade 0.6, 1.5 and 3 m behind the outline; windows and a door on it (the reviewer's generated vault)."""
    from shapely.geometry import LineString
    from wenart.blender import roof as R

    for sb in (0.6, 1.5, 3.0):
        b, roof = _vault_building(top_walls=False)                    # L0 is the wide storey (walls at y = 0 and 10)
        b["walls"] += [{"id": "s0", "level_id": "L1", "start": [1, sb], "end": [16, sb], "thickness": 0.3, "height": 2.7, "exterior": True},
                       {"id": "s1", "level_id": "L1", "start": [16, 10 - sb], "end": [1, 10 - sb], "thickness": 0.3, "height": 2.7, "exterior": True}]
        b["openings"] = [{"id": "ow", "level_id": "L1", "type": "window", "wall_id": "s0", "center": [4.0, sb], "width": 1.4},
                         {"id": "ow2", "level_id": "L1", "type": "window", "wall_id": "s0", "center": [12.0, sb], "width": 1.4},
                         {"id": "od", "level_id": "L1", "type": "door", "wall_id": "s1", "center": [11.0, 10 - sb], "width": 1.0}]
        m = R.roof_model(roof, b)
        solids = [LineString([(x, y) for x, y, _z in r["path"]]).buffer(r["t"] + 0.01) for r in m["end_walls"]]
        assert solids or sb < 1.0
        for o in b["openings"]:
            outward = -1.0 if o["center"][1] < 5 else 1.0
            ray = LineString([tuple(o["center"]), (o["center"][0], 5.0 + outward * 6.0)])
            assert all(sd.distance(ray) > 0.5 for sd in solids), (sb, o["id"])
    # the rule is the ray: without the openings the same storey gets more end wall (the mutant that ignores them dies here)
    top = [w for w in b["walls"] if w["level_id"] == "L1"]
    with_o = sum(r["length"] for r in R.vault_end_walls(m, 10.8, None, top, b["openings"]))
    without = sum(r["length"] for r in R.vault_end_walls(m, 10.8, None, top, []))
    assert without > with_o + 1.0


def test_a_terrace_near_the_facade_is_a_notch_not_a_hole_and_leaves_no_strip_of_roof_outside_it():
    from wenart.blender import roof as R

    # the outline's edge stands 1.2 m outside the walls; a terrace 0.4 m inside the edge reaches the overhang band
    b, roof = _with_spaces([_space("os_c", [[-0.8, 3.0], [4.0, 3.0], [4.0, 7.0], [-0.8, 7.0]])])
    m = R.roof_model(roof, b)
    assert m["openings"] == [] and not R.covers(m, -1.0, 5.0)                          # a notch: no roof outside the terrace's edge
    assert not R.covers(m, -0.9, 5.0) and R.covers(m, 6.0, 5.0)
    b2, roof2 = _with_spaces([_space("os_i", [[3.0, 3.0], [7.0, 3.0], [7.0, 7.0], [3.0, 7.0]])])     # well inside: a hole
    m2 = R.roof_model(roof2, b2)
    assert [o["id"] for o in m2["openings"]] == ["cut_os_i"] and R.covers(m2, 2.0, 5.0)


def test_no_drawn_opening_of_the_storey_lies_behind_an_end_wall_on_a_set_back_penthouse():
    """The reviewer's ray test as geometry: a facade 0.45 m behind the overhang line with windows and a terrace door."""
    from shapely.geometry import LineString
    from wenart.blender import roof as R

    b, roof = _vault_building(top_walls=False)                       # L0 is the wide storey (walls at y = 0 and 10)
    top = [{"id": "s0", "level_id": "L1", "start": [1, 0.45], "end": [16, 0.45], "thickness": 0.3, "height": 2.7, "exterior": True},
           {"id": "s1", "level_id": "L1", "start": [16, 9.55], "end": [1, 9.55], "thickness": 0.3, "height": 2.7, "exterior": True}]
    b["walls"] += top
    b["openings"] = [{"id": "ow", "level_id": "L1", "type": "window", "wall_id": "s0", "center": [4.0, 0.45], "width": 1.4},
                     {"id": "od", "level_id": "L1", "type": "door", "wall_id": "s1", "center": [11.0, 9.55], "width": 1.0}]
    m = R.roof_model(roof, b)
    solids = [LineString([(x, y) for x, y, _z in r["path"]]).buffer(r["t"]) for r in m["end_walls"]]
    for o in b["openings"]:
        seg = LineString([(o["center"][0] - o["width"] / 2, o["center"][1]), (o["center"][0] + o["width"] / 2, o["center"][1])])
        assert all(sd.distance(seg) > 0.3 for sd in solids), o["id"]
    assert all(r["length"] >= R.VAULT_BUILTIN["vault_end_wall_min_run_m"] for r in m["end_walls"])


def test_the_cutout_and_end_wall_thresholds_are_pinned_to_the_yaml():
    import yaml
    from wenart.blender import roof as R

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    for key, value in R.VAULT_BUILTIN.items():
        assert block[key] == value, key


# ---------------------------------------------------------------------------------------------------- review 1: M1, M2, M3
def test_the_attic_words_come_from_the_shared_level_table_and_no_word_list_of_their_own():
    assert not hasattr(RC, "ATTIC_WORD_RE")
    reg = section()
    for i, text in enumerate(["ÇATI KATI", "ATTIC", "DACHGESCHOSS", "ÇATI ARASI", "ÇATI EĞİMİ TONOZ", "SALON"]):
        reg.texts.append(Txt(id=f"TEXT:W{i}", text=text, box=(0, 0, 10, 10), height=5.0))
    words = [w["text"] for w in RC.attic_words(reg)]
    assert words == ["ÇATI KATI", "ATTIC", "DACHGESCHOSS", "ÇATI ARASI"]                    # a vault word names a shape, no space
    assert [w["text"] for w in RC.shape_words(reg)] == ["ÇATI EĞİMİ TONOZ"]
    src = (ROOT / "wenart" / "sheets" / "roof_curve.py").read_text(encoding="utf-8")
    assert "TONOZ" not in src.replace("'ÇATI EĞİMİ TONOZ'", "") and "Turkish" not in src


def test_the_reasons_of_the_default_roof_name_the_drawing_language_not_a_nation():
    from wenart.blender.complete import roofs as CR

    rec = CR.default_roof(_plain_house(("Salon", "Yatak Odasi", "Mutfak", "Banyo")))
    assert "Turkish" not in rec["note"] and "Turkish" not in CR.__doc__.replace("Turkish convention", "")


def test_no_north_drawn_reads_the_plans_up_as_north_for_the_facade_axis_and_lists_it():
    from wenart.sheets import exterior as EX

    sec, elev = section(), section(region_id="r2")
    elev.title = {"text": "KUZEY   CEPHESİ  Ö: 1/50"}
    assert EX.facade_axis(elev, None) is None and EX.facade_axis(elev, 0.0) == "x"
    out = EX.vault_decision(None, None, [sec], [elev], {"axis": "x", "flipped": None},
                            {"datum": {"relative": None, "value": None}, "roof": {}}, None, None, [], lambda *a: None, None)
    assert [e["facade_axis"] for e in out["vault"]["seen_in"] if e["role"] == "elevation"] == ["x"]
    assert any("no north is drawn" in a for a in out["assumed"])


# ---------------------------------------------------------------------------------------------------- review 1: S1
def test_an_inferred_covering_reaches_the_build_as_inferred_and_a_drawn_one_stays_from_the_documents():
    from wenart.blender import exterior as X
    from wenart.blender import build as B
    from wenart.blender.complete import roofs as CR
    from wenart.style import finishes as F

    b = _plain_house()
    b["roof"] = CR.default_roof(b)
    look = X.resolve_looks(b, {})["roof"]
    assert look["material"] == "clay_tiles" and look["source"] == "inferred" and look["assumed"] is True
    assert look["material"] in F.FINISHES if hasattr(F, "FINISHES") else True
    drawn = dict(b["roof"], covering="slate", covering_source="elevation", covering_default=None)
    b2 = dict(b, roof=drawn)
    assert X.resolve_looks(b2, {})["roof"]["source"] == "documents"
    style = {"exterior": {"roof": {"material": "concrete_tiles", "colour": "anthracite", "source": "style"}}}
    assert X.resolve_looks(b, style)["roof"]["source"] == "style"                      # the style ranks above the inference
    # a vault keeps a covering the drawings name; a style tile on a vault becomes the sheet
    cov, _f, _n = B.roof_slot_looks({"type": "vault"}, {"roof": {"material": "slate", "colour": "grey", "source": "documents"}})
    assert cov["material"] == "slate"
    cov2, _f, _n = B.roof_slot_looks({"type": "vault"}, {"roof": {"material": "slate", "colour": "grey", "source": "style"}})
    assert cov2["material"] == "standing_seam"


def test_the_covering_names_of_the_defaults_are_finishes_of_the_table():
    import yaml
    from wenart.style import finishes as F

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    names = {c["covering"] for c in block["roof_default_by_region"].values()} | {block["vault_covering"]}
    table = {n for n in dir(F) if isinstance(getattr(F, n), dict)}
    known = set().union(*[set(getattr(F, n)) for n in table if all(isinstance(k, str) for k in getattr(F, n))])
    assert names <= known, names - known


# ---------------------------------------------------------------------------------------------------- review 1: S2, S9b
def test_four_balcony_parapet_stubs_never_make_a_flat_roof_whichever_reading_finds_them():
    """One drawing read twice: a reading with four 0.15 m parapet stubs and one without give the same roof: the default roof
    of a low building (hipped, labelled inferred; with a storey limit of four or more storeys it would be flat in both)."""
    from wenart.blender.complete import roofs as CR

    plain = _plain_house()
    stubs = _plain_house()
    stubs["walls"] += [{"id": f"st{k}", "level_id": "L1", "start": [10 + k, 0], "end": [10.15 + k, 0], "thickness": 0.1, "height": 1.0,
                        "parapet": True} for k in range(4)]
    a, b = CR.default_roof(plain), CR.default_roof(stubs)
    assert a["type"] == b["type"] == "hip"
    ev = b["inference"]["parapet_evidence"]
    assert ev["count"] == 4 and ev["length_m"] == pytest.approx(0.6) and ev["share"] < 0.05 and ev["decides"] is False
    assert ev["walls"] == ["st0", "st1", "st2", "st3"]                              # the stubs are listed as evidence
    tall = _plain_house()
    for w in tall["walls"]:
        w["parapet"], w["height"] = w["level_id"] == "L1", 2.7                      # a 2.7 m wall is a wall, not a parapet
    assert CR.default_roof(tall)["type"] == "hip"


def test_a_tall_block_gets_a_flat_roof_with_a_parapet_the_hipped_default_is_for_at_most_four_storeys():
    from wenart.blender.complete import roofs as CR

    def block(n):
        b = _plain_house()
        b["levels"] = [{"id": f"L{k}", "elevation": 3.0 * k, "ceiling_height": 2.7, "order": k} for k in range(n)]
        b["walls"] = [{"id": f"w{k}{i}", "level_id": f"L{k}", "start": list(a), "end": list(c), "thickness": 0.25, "height": 2.7}
                      for k in range(n) for i, (a, c) in enumerate([((0, 0), (8, 0)), ((8, 0), (8, 6)), ((8, 6), (0, 6)), ((0, 6), (0, 0))])]
        return b
    assert CR.default_roof(block(4))["type"] == "hip"
    five = CR.default_roof(block(5))
    assert five["type"] == "flat" and five["inferred"] is True and "5 storeys" in five["inference"]["reason"]
    assert CR.default_roof(block(5), "pitched")["type"] == "hip"                    # the brief still decides
    import yaml

    block_yaml = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    assert block_yaml["roof_default_max_storeys"] == 4 and block_yaml["roof_default_parapet_share"] == 0.5


# ---------------------------------------------------------------------------------------------------- review 1: B1a, M5, S9a
def _hint_region():
    reg = section(arc=False, region_id="r9")
    for i, text in enumerate(["ÇATI KAT PLANI", "MAHYA +26.56", "ÇATI EĞİMİ %35"]):
        reg.texts.append(Txt(id=f"TEXT:H{i}", text=text, box=(0, 0, 10, 10), height=5.0))
    reg.cls = "site_plan"
    return reg


def test_roof_words_of_a_region_are_read_whatever_its_class_and_give_the_drawn_pitch():
    from wenart.sheets import roof_hint as RH

    hint = RH.build([_hint_region(), section()], [])
    assert hint["pitch_pct"] == 35.0 and hint["roof_plan_words"] == ["r9"] and hint["pitch_evidence"]["region_id"] == "r9"
    assert {"roof_plan_title", "ridge_mark", "roof_slope"} <= set(hint["regions"][0]["words"])
    assert RH.build([section()], [])["pitch_pct"] is None


def test_the_default_roof_reads_the_drawn_pitch_and_never_says_nothing_is_drawn():
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import roof_hint as RH

    b = _plain_house()
    b["roof_hint"] = RH.build([_hint_region()], [])
    rec = CR.default_roof(b)
    assert rec["type"] == "hip" and rec["inference"]["pitch_pct"] == 35.0
    assert rec["pitches_deg"][0]["method"] == "ocr" and rec["pitches_deg"][0]["value"] == pytest.approx(math.degrees(math.atan(0.35)), abs=0.01)
    assert "none drawn" not in rec["note"] and "MAHYA" in rec["note"] and "35 %" in rec["note"]
    assert CR.default_roof(_plain_house())["inference"]["pitch_pct"] == 30.0           # no slope text: the convention's


def test_a_vault_decision_says_when_the_roof_plan_is_drawn_inside_a_region_not_split_out():
    from wenart.sheets import exterior as EX
    from wenart.sheets import roof_hint as RH

    hint = RH.build([_hint_region()], [])
    out = EX.vault_decision(None, None, [section()], [], None, {"datum": {"relative": None, "value": None}, "roof": {}}, None, None,
                            [], lambda *a: None, None, hint)
    assert "no roof plan" not in out["decision"]["reason"] and "drawn inside r9" in out["decision"]["reason"]


def _dxf_with_blocks(tmp_path, texts, inserted=False):
    import ezdxf

    doc = ezdxf.new()
    blk = doc.blocks.new("T BLOK KESITLER")
    for i, t in enumerate(texts):
        blk.add_text(t, dxfattribs={"insert": (0, i), "height": 1})
    if inserted:
        doc.modelspace().add_blockref("T BLOK KESITLER", (0, 0))
    path = tmp_path / "x.dxf"
    doc.saveas(path)
    return path


def test_unused_section_blocks_that_draw_a_housing_and_a_parapet_make_a_flat_default_labelled_inferred(tmp_path):
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import dwg_blocks as DB
    from wenart.sheets import roof_hint as RH

    path = _dxf_with_blocks(tmp_path, ["A-A KESİTİ", "ASANSÖR KULESİ", "PARAPET +41.70"])
    got = DB.roof_read(path)
    assert got["kind"] == "flat" and got["blocks"] == ["T BLOK KESITLER"] and got["confidence"] < 0.5
    assert DB.roof_read(_dxf_with_blocks(tmp_path, ["ASANSÖR KULESİ"], inserted=True)) is None      # a placed view is a sheet
    assert DB.roof_read(_dxf_with_blocks(tmp_path, ["ASANSÖR KULESİ", "ÇATI EĞİMİ %35"]))["kind"] == "pitched"
    b = _plain_house()
    b["roof_hint"] = dict(RH.build([], []), blocks=got)
    rec = CR.default_roof(b)
    assert rec["type"] == "flat" and rec["inferred"] is True and "T BLOK KESITLER" in rec["inference"]["reason"]
    assert CR.default_roof(b, "pitched")["type"] == "hip"


# ---------------------------------------------------------------------------------------------------- review 1: S4
def _arch_section():
    """An arch of a lower storey's opening: radius 6.29 m, chord 4.0 m, rise 0.33 m, its top at +2.74 (no roof plan)."""
    return section(radius_m=6.29, eaves=2.41, apex=2.74, marks=(2.41, 2.74, 0.0, -3.0), region_id="r5")


def test_an_arch_of_a_lower_storey_is_no_roof_vault_even_with_no_roof_plan():
    arch = _arch_section()
    assert len(RC.curves(arch, MPU)) == 1                                     # it passes the size thresholds
    assert RC.vault_roof([arch], [], None, None, lambda r: None, []) is not None      # no building context: still a candidate
    w: list = []
    assert RC.vault_roof([arch], [], None, None, lambda r: None, w, top_floor_z=5.4) is None
    assert any("not at the top of the building" in x for x in w)
    w = []
    assert RC.vault_roof([arch], [], None, None, lambda r: None, w, top_floor_z=2.0, footprint_m=12.0) is None
    assert any("no roof over the building" in x for x in w)
    # the real vault at the top passes both
    assert RC.vault_roof([section()], [], None, None, lambda r: None, [], top_floor_z=10.8, footprint_m=10.6) is not None
    from wenart.sheets import exterior as EX

    heights = {"datum": {"relative": None, "value": None}, "roof": {}, "levels": [{"level_id": "L0", "floor_z": {"value": 0.0}},
                                                                                     {"level_id": "L2", "floor_z": {"value": 5.4}}]}
    assert EX.vault_decision(None, None, [arch], [], None, heights, None, None, [], lambda *a: None, None) is None
    assert EX.vault_decision(None, None, [section()], [], None, dict(heights, levels=[{"level_id": "L4", "floor_z": {"value": 10.8}}]),
                             None, None, [], lambda *a: None, None)["type"] == "vault"


# ---------------------------------------------------------------------------------------------------- review 1: S3
def _gable_section(profile, word_at):
    from wenart.sheets.heights import SectionGeometry

    reg = section(arc=False, region_id="r1")
    reg.texts.append(Txt(id="TEXT:AT", text="ÇATI ARASI", box=(word_at[0] - 40, word_at[1] - 10, word_at[0] + 40, word_at[1] + 10), height=20.0))
    return SectionGeometry(region=reg, mpu=MPU, walls=(0.0, 1800.0), profile=profile)


def test_an_attic_word_under_a_straight_roof_line_makes_the_roof_over_the_attic_and_a_housing_does_not():
    from wenart.sheets import exterior as EX
    from wenart.sheets import to_building as TB

    gable = [(0.0, 1000.0), (900.0, 1500.0), (1800.0, 1000.0)]
    w: list = []
    roof = EX.attic_over_roof({"type": "gable", "type_source": "section", "evidence": []}, _gable_section(gable, (900, 1150)), w)
    assert roof["roof_over_attic"] is True and roof["attic_words"][0]["text"] == "ÇATI ARASI"
    assert TB.roof_over_attic({"exterior": {"roof": roof}}) is True                  # any roof type outranks a terrace title
    # the word beside the roof line (over it) is a label of another drawing
    roof = EX.attic_over_roof({"type": "gable"}, _gable_section(gable, (900, 1700)), w)
    assert "roof_over_attic" not in roof
    # a stair house: a small roof line (22 % of the section) over the word: no storey, listed
    house = [(700.0, 1000.0), (900.0, 1300.0), (1100.0, 1000.0)]
    w = []
    roof = EX.attic_over_roof({"type": "gable"}, _gable_section(house, (900, 1100)), w)
    assert "roof_over_attic" not in roof and roof["attic_words_ignored"] and any("a housing on the roof, not a storey" in x for x in w)
    # a flat roof and a vault are not decided here
    assert "roof_over_attic" not in EX.attic_over_roof({"type": "flat"}, _gable_section(gable, (900, 1150)), [])


def test_the_attic_word_of_a_vault_must_stand_under_its_curve():
    far = section()
    far.texts.append(Txt(id="TEXT:FAR", text="ÇATI ARASI", box=(-5050, 1370, -4950, 1390), height=20.0))   # left of the arc
    assert [w["id"] for w in RC.attic_words(far, RC.curves(far, MPU)[0].pts, 30.0)] == []
    near = section()
    near.texts.append(Txt(id="TEXT:NEAR", text="ÇATI ARASI", box=(-50, 1370, 50, 1390), height=20.0))
    assert [w["id"] for w in RC.attic_words(near, RC.curves(near, MPU)[0].pts, 30.0)] == ["TEXT:NEAR"]


# ---------------------------------------------------------------------------------------------------- review 1: S5
def test_a_drawn_vault_with_no_roof_built_is_a_major_with_a_true_text_and_the_built_scene_is_looked_at():
    from wenart import reading_check as RCK

    drawn = {"exterior": {"roof": {"type": "vault", "type_source": "section", "ridge_height": {"value": 13.45},
                                   "vault": {"source_region": "r1", "chord_m": 19.4, "rise_m": 2.65}}}}
    none = _plain_house()                                                                     # a building with no roof record
    f = RCK.roof_findings(none, drawn)
    assert [x["claim"] for x in f] == ["roof_missing"] and f[0]["severity"] == "major"
    assert "a vault is drawn" in f[0]["message"] and "no roof built" in f[0]["message"] and "nothing drawn" not in f[0]["message"]
    # the stored record says vault, the built scene says flat: the built scene decides
    stored = {"levels": [{"id": "L1"}], "roof": {"type": "vault", "over_level_id": "L1", "ridge_height": {"value": 13.45}}}
    assert RCK.roof_findings(stored, drawn) == []
    scene = {"objects": [{"wenart_id": "roof", "kind": "roof", "roof_type": "flat"}]}
    g = RCK.roof_findings(stored, drawn, scene)
    assert [x["claim"] for x in g] == ["roof_profile"] and g[0]["severity"] == "major" and "builds a flat roof" in g[0]["message"]


# ---------------------------------------------------------------------------------------------------- review 1: S7
def _good_vault_record():
    b, roof = _vault_building()
    roof["decision"] = {"order": ["roof_plan", "section"], "chosen": "section", "reason": "the section draws it"}
    return roof


def test_the_roof_decision_and_vault_records_have_a_contract():
    from wenart.schema import contracts as K

    roof = _good_vault_record()
    assert K.check_roof_decision(roof) == [] and K.check_roof_decision(None) == []
    bad = copy.deepcopy(roof)
    bad["vault"]["profile"] = bad["vault"]["profile"][:2]
    assert any("at least 3 points" in p for p in K.check_roof_decision(bad))
    bad = copy.deepcopy(roof)
    bad["vault"]["profile"][3][0] = bad["vault"]["profile"][2][0]
    assert any("does not rise" in p for p in K.check_roof_decision(bad))
    bad = copy.deepcopy(roof)
    bad["vault"].update(eaves_z=14.0)
    assert any("above apex_z" in p for p in K.check_roof_decision(bad))
    bad = copy.deepcopy(roof)
    bad["vault"].update(span_axis="z", chord_m=0)
    assert len(K.check_roof_decision(bad)) == 2
    bad = copy.deepcopy(roof)
    bad["decision"]["chosen"] = "elevation"
    assert any("none of the order" in p for p in K.check_roof_decision(bad))
    assert any("rule and a reason" in p for p in K.check_roof_decision({"type": "hip", "inferred": True}))
    with pytest.raises(K.ContractError):
        K.enforce(K.check_roof_decision(bad), "roof")
    from wenart.blender.complete import roofs as CR

    assert K.check_roof_decision(CR.default_roof(_plain_house())) == []                  # the default passes too


def test_the_reading_agent_never_proposes_the_roof_default_the_code_makes():
    from wenart.reading_agent import schemas as SC
    from wenart.schema import contracts as K

    assert {"roof_default", "roof_flat"} <= set(K.CODE_COMPLETION_KINDS)      # other rounds add their own code kinds (S10)
    assert not set(K.CODE_COMPLETION_KINDS) & set(SC.COMPLETIONS) and "slab_cover" in SC.COMPLETIONS and "none" in SC.COMPLETIONS
    assert set(K.CODE_COMPLETION_KINDS) <= set(K.COMPLETION_KINDS)                         # the contract still knows them


# ---------------------------------------------------------------------------------------------------- review 1: S6 (the mutants)
def _arc_region(start, end, radius_m=19.078, cy_m=-5.628, region_id="r1"):
    """A section with one arc between two angles (the frame marks of ``section``)."""
    reg = section(arc=False, region_id=region_id)
    r, cy = radius_m * 100.0, cy_m * 100.0
    pts = [(r * math.cos(math.radians(start + (end - start) * k / 40)), cy + r * math.sin(math.radians(start + (end - start) * k / 40)))
           for k in range(41)]
    reg.ents.append(Ent(id="ARC:B1", kind="ARC", layer="roof", box=(min(p[0] for p in pts), min(p[1] for p in pts),
                                                                     max(p[0] for p in pts), max(p[1] for p in pts)),
                        strokes=[Stroke(id="ent:B1", kind="arc", pts=pts, arc={"center": (0.0, cy), "radius": r,
                                                                                "start_deg": start, "end_deg": end})]))
    return reg


def test_a_flat_arc_an_arc_off_the_top_and_the_marks_snap_are_each_pinned():
    # (a) rise: a 5.6 m chord that rises 0.2 m (sweep 16 degrees, radius 20 m) is no roof curve
    flat = section(radius_m=20.0, eaves=10.003, apex=10.2, marks=(10.003, 10.2, 7.0, 4.0))
    assert RC.curves(flat, MPU) == []
    # (b) the arc must bulge upward: its topmost point (90 degrees) lies on it; a side arc of 60 degrees is no roof curve
    assert RC.curves(_arc_region(20.0, 80.0), MPU) == [] and len(RC.curves(_arc_region(60.0, 120.0), MPU)) == 1
    # (c) the ends and the apex snap to a printed mark within curve_mark_tol_m: marks at 13.30 / 15.95, the arc drawn 3 cm short
    off = section(eaves=13.27, apex=15.92)
    got = RC.vault_roof([off], [], None, {"relative": 0.0, "value": None}, lambda r: None, [])
    assert got["vault"]["eaves_z"] == 13.30 and got["vault"]["apex_z"] == 15.95
    far = section(eaves=13.20, apex=15.85)                                              # 10 cm off: no mark is near
    got = RC.vault_roof([far], [], None, {"relative": 0.0, "value": None}, lambda r: None, [])
    assert got["vault"]["eaves_z"] == pytest.approx(13.20, abs=0.005) and got["vault"]["apex_z"] == pytest.approx(15.85, abs=0.005)


def test_the_kind_follows_the_rise_and_the_shell_thickness_comes_from_the_concentric_arc():
    assert RC.vault_roof([section()], [], None, None, lambda r: None, [])["vault"]["kind"] == "segmental"
    half = section(radius_m=5.0, eaves=3.0, apex=8.0, marks=(3.0, 8.0, 0.0, -3.0))           # a half circle: rise 5 of chord 10
    assert RC.vault_roof([half], [], None, None, lambda r: None, [])["vault"]["kind"] == "barrel"
    shell = section()
    r, cy = 19.278 * 100.0, 15.95 * 100.0 - 19.078 * 100.0
    pts = [(r * math.cos(math.radians(75 + 30 * k / 40)), cy + r * math.sin(math.radians(75 + 30 * k / 40))) for k in range(41)]
    shell.ents.append(Ent(id="ARC:A2", kind="ARC", layer="roof", box=(pts[0][0], pts[0][1], pts[-1][0], 15.95 * 100),
                          strokes=[Stroke(id="ent:A2", kind="arc", pts=pts, arc={"center": (0.0, cy), "radius": r,
                                                                                  "start_deg": 75.0, "end_deg": 105.0})]))
    got = RC.vault_roof([shell], [], None, None, lambda r_: None, [])["vault"]
    assert got["thickness_m"]["value"] == pytest.approx(0.2, abs=0.01)
    assert RC.vault_roof([section()], [], None, None, lambda r_: None, [])["vault"]["thickness_m"] is None


def test_a_higher_straight_profile_wins_over_the_curve_and_a_lower_one_does_not():
    gable = {"type": "gable", "type_source": "section", "evidence": []}
    out, _w, conflicts = _decision(copy.deepcopy(gable), [section()], heights_roof={"ridge_z": {"value": 17.0}})
    assert out["type"] == "gable" and conflicts and "rises to +17.00" in conflicts[0]                  # apex 15.95 + 0.30 < 17.0
    out, _w, conflicts = _decision(copy.deepcopy(gable), [section()], heights_roof={"ridge_z": {"value": 16.1}})
    assert out["type"] == "vault"                                                                    # within roof_profile_tol_m of the curve's apex


def test_the_chosen_source_is_the_elevation_when_only_an_elevation_draws_the_curve():
    out, _w, _c = _decision(None, [], elevations=[section(region_id="r2")])
    assert out["decision"]["chosen"] == "elevation" and out["type_source"] == "elevation"
    out2, _w, _c = _decision(None, [section()])
    assert out2["decision"]["chosen"] == "section"


def test_vault_fit_keeps_the_overhang_within_the_range_and_takes_the_wider_storey_under_it():
    from wenart.blender import roof as R

    def box(lid, x0, x1, y1=9.0):
        return [{"id": f"{lid}{k}", "level_id": lid, "start": list(a), "end": list(c), "thickness": 0.0, "height": 2.7, "exterior": True}
                for k, (a, c) in enumerate([((x0, 0), (x1, 0)), ((x1, 0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, 0))])]

    levels = [{"id": "L0", "elevation": 0.0}, {"id": "L1", "elevation": 3.0}]
    roof = {"vault": {"span_axis": "x", "chord_m": 19.4}}
    l1 = levels[1]

    def fit(w0, w1, w2=None):
        walls = box("L0", 0.0, w0) + box("L1", 1.0, 1.0 + w1)
        return R.vault_fit(roof, {"levels": levels, "walls": walls}, l1)

    got = fit(18.0, 14.0)                                                   # the lower storey is wider and fits the chord
    assert got["levels"] == ["L1", "L0"] and got["extent"] == pytest.approx(18.0) and got["overhang"] == pytest.approx(0.7)
    got = fit(25.0, 19.0)                                                   # the lower storey is wider than the chord: not the footprint
    assert got["levels"] == ["L1"] and got["extent"] == pytest.approx(19.0)
    assert fit(14.0, 15.0) is None                                          # overhang 2.2 m over the 1.5 m limit: the default overhang
    assert fit(21.0, 20.0) is None                                          # the walls are wider than the chord: no negative overhang


def test_the_end_wall_stands_on_the_wall_line_and_a_sliver_of_an_open_area_cuts_nothing():
    from wenart.blender import roof as R

    b, roof = _vault_building(top_walls=False)
    m = R.roof_model(roof, b)
    ys = sorted({round(p[1], 3) for r in m["end_walls"] for p in r["path"]})
    assert ys == [-0.125, 10.125] and all(r["inset"] == pytest.approx(1.075) for r in m["end_walls"])    # on the walls' outer faces, not on the overhang
    b2, roof2 = _with_spaces([_space("sliver", [[6, 3], [6.5, 3], [6.5, 3.8], [6, 3.8]])])               # 0.4 m2
    m2 = R.roof_model(roof2, b2)
    assert m2["cutouts"] == [] and R.covers(m2, 6.2, 3.4)


def test_a_stored_inferred_covering_of_an_older_roof_record_is_still_labelled_inferred():
    from wenart.blender import exterior as X

    b = _plain_house()
    b["roof"] = {"type": "hip", "covering": "clay_tiles", "covering_source": "inferred", "covering_colour": None}
    look = X.resolve_looks(b, {})["roof"]
    assert look["source"] == "inferred" and look["material"] == "clay_tiles"


# ------------------------------------------------------------------------------------------- M4: RC17 and the roof
def test_rc17_slab_notch_under_a_built_roof_is_covered_a_flat_roof_does_not_cover():
    from wenart.reading_check import structure as ST
    from tests.test_structure_rules_20261120 import _tower
    b = _tower(notch=True)
    assert len(ST.slabs_beyond_walls(b)) == 1                                  # the notch is open to the sky
    cover = [[-1, -1], [7, -1], [7, 7], [-1, 7]]
    b["roof"] = {"type": "vault", "over_level_id": "L2", "outline": cover}
    assert ST.slabs_beyond_walls(b) == []                                      # a vault over L2 covers it
    b["roof"]["over_level_id"] = "L1"
    assert len(ST.slabs_beyond_walls(b)) == 1                                  # a roof over another storey does not
    b["roof"] = {"type": "flat", "over_level_id": "L2", "outline": cover}
    assert len(ST.slabs_beyond_walls(b)) == 1                                  # a flat default lid is not a cover here


def test_the_legacy_roof_form_is_accepted_only_with_the_loaders_mark_never_from_a_writer():
    """Pass 2, S3: 42 of 100 fresh fuzz readings passed the contract only through a legacy path; the new records must be full."""
    from wenart.replay import corpus as CO
    from wenart.schema import contracts as K

    old = {"type": "flat", "type_source": "assumed", "inferred": True,
           "evidence": [{"file": "a.dwg", "method": "inferred", "confidence": 0.3, "rule": "inferred_roof", "text": "no roof is drawn"}]}
    assert any("rule and a reason" in p for p in K.check_roof_decision(old))               # a new record in the old form fails
    assert any("rule and a reason" in p for p in K.check_roof_decision({"type": "flat", "inferred": True}))
    assert any("inferred True" in p for p in K.check_roof_decision({"type": "hip", "type_source": "assumed"}))   # no inferred flag
    marked = CO.mark_legacy({"roof": dict(old)})["roof"]
    assert marked["legacy"] is True and K.check_roof_decision(marked) == []                  # a stored reading replays
    assert K.check_roof_decision(marked, live=True) and "writer never marks" in K.check_roof_decision(marked, live=True)[0]
    # the mark needs the old evidence form too, and the loader leaves a full record alone
    bare = {"type": "flat", "type_source": "assumed", "inferred": True, "legacy": True,
            "evidence": [{"method": "vector", "rule": "title_keyword"}]}
    assert any("legacy roof carries" in p for p in K.check_roof_decision(bare))
    full = {"type": "flat", "type_source": "assumed", "inferred": True, "inference": {"rule": "r", "reason": "why"}}
    assert "legacy" not in CO.mark_legacy({"roof": dict(full)})["roof"] and K.check_roof_decision(full, live=True) == []
    assert "legacy" not in CO.mark_legacy({"roof": {"type": "gable", "type_source": "section"}})["roof"]       # a drawn roof is no legacy
    assert "legacy" not in CO.mark_legacy({"roof": None}) and K.check_roof_decision({"type": None, "type_source": "assumed"}) == []


def test_the_single_level_flat_cut_roof_is_written_with_the_full_inference_record():
    from wenart.schema import contracts as K
    from wenart.levels import model as LM
    from tests import _levels_fixture as F

    roof = LM.infer_levels(F.building())["roof"]                                     # the live writer of the flat_cut roof
    assert roof["kind"] == "flat_cut" and roof["inference"]["rule"] == "single_level" and roof["inference"]["reason"]
    assert K.check_roof_decision(roof, live=True) == []
    from wenart.blender.complete import roofs as CR
    assert K.check_roof_decision(CR.default_roof(_plain_house(), "flat"), live=True) == []
    assert K.check_roof_decision(CR.default_roof(_plain_house()), live=True) == []


def test_rc17_roof_without_a_stored_outline_covers_by_the_storeys_it_stands_on():
    from wenart.reading_check import structure as ST
    from tests.test_structure_rules_20261120 import _tower
    b = _tower(notch=True)
    b["roof"] = {"type": "vault", "over_level_id": "L2", "overhang": {"value": 0.5}, "footprint_levels": ["L2", "L1"]}
    assert ST.slabs_beyond_walls(b) == []                                      # the building JSON holds no outline
    b["roof"]["footprint_levels"] = ["L2"]
    assert len(ST.slabs_beyond_walls(b)) == 1                                  # the notch is outside that storey's walls


def test_the_end_walls_carry_an_inference_with_the_section_arc_as_evidence():
    """Pass 2, S7: a completion where the drawing is silent is labelled inferred with evidence, like the other build completions."""
    from wenart.blender import roof as R

    b, roof = _vault_building(top_walls=False)
    roof["evidence"] = [{"file": "x.dwg", "method": "vector", "rule": "roof_curve", "entity": "ARC:1"}]
    m = R.roof_model(roof, b)
    ev = m["end_wall_evidence"]
    assert len(ev) == 1 and ev[0]["method"] == "inferred" and ev[0]["rule"] == "vault_end_wall" and ev[0]["entity"] == "ARC:1"
    assert ev[0]["confidence"] == R.VAULT_BUILTIN["vault_end_confidence"] and ev[0]["file"] == "x.dwg"
    src = (ROOT / "wenart" / "blender" / "roof.py").read_text(encoding="utf-8")
    assert '"method": "inferred",\n            "evidence": list(model.get("end_wall_evidence")' in src       # on the manifest object too


# ---------------------------------------------------------------------------------------------------- pass 2: B2
def _split_slope_region(gap=0.0, plan_word="ÇATI KAT PLANI", ridge="MAHYA"):
    """A roof plan that prints its slope as two texts, a slope word and '%%% 35' (the DXF escape for '% 35')."""
    reg = section(arc=False, region_id="r3")
    reg.cls = "floor_plan"
    for i, (text, box) in enumerate([(plan_word, (0, 0, 10, 2)), (ridge, (0, 5, 10, 7)),
                                     ("EĞİMİ", (20, 20, 24, 22)), ("%%% 35", (20 - gap - 4, 20, 20 - gap, 22))]):
        reg.texts.append(Txt(id=f"TEXT:J{i}", text=text, box=box, height=2.0))
    return reg


def test_a_slope_word_and_the_number_next_to_it_are_one_slope_and_the_dxf_percent_escape_is_folded():
    from wenart.sheets import roof_hint as RH
    from wenart.sheets import titles as T

    assert T.unescape_dxf("%%% 35") == "% 35" and T.unescape_dxf("30%%d") == "30°"
    assert T.slope_reading("EĞİMİ %%% 35")["pct"] == 35.0
    hint = RH.build([_split_slope_region(gap=0.0)], [])
    assert hint["pitch_pct"] == 35.0 and hint["pitch_evidence"]["region_id"] == "r3"
    assert hint["pitch_text"] == "EĞİMİ % 35" and "roof_slope" in hint["regions"][0]["words"]
    # the number is too far from the word (more than the join distance in text heights): no slope
    far = RH.build([_split_slope_region(gap=RH.HINT_BUILTIN["roof_slope_join_heights"] * 2.0 + 1.0)], [])
    assert far["pitch_pct"] is None
    # a region with no roof word does not read a slope from two stray texts
    reg = _split_slope_region()
    reg.texts = [t for t in reg.texts if t.id in ("TEXT:J2", "TEXT:J3")] + [Txt(id="TEXT:Z", text="SALON", box=(0, 0, 1, 1), height=1.0)]
    assert RH.build([reg], [])["pitch_pct"] is None


def test_the_join_distance_is_pinned_to_the_yaml():
    import yaml
    from wenart.sheets import roof_hint as RH

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    for key, value in RH.HINT_BUILTIN.items():
        assert block[key] == value, key


def test_a_drawn_roof_plan_or_ridge_mark_makes_a_pitched_roof_over_a_tall_block_at_the_drawn_slope():
    """Pass 2, B2 (a six-storey block whose roof plan draws ridge marks and 'EĞİMİ %35' was made a flat lid)."""
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import roof_hint as RH

    b = _plain_house()
    b["levels"] = [{"id": f"L{k}", "elevation": 3.0 * k, "ceiling_height": 2.7, "order": k} for k in range(6)]
    b["walls"] = [{"id": f"w{k}{i}", "level_id": f"L{k}", "start": list(a), "end": list(c), "thickness": 0.25, "height": 2.7}
                  for k in range(6) for i, (a, c) in enumerate([((0, 0), (8, 0)), ((8, 0), (8, 6)), ((8, 6), (0, 6)), ((0, 6), (0, 0))])]
    assert CR.default_roof(b)["type"] == "flat"                                       # no roof word: the storey limit
    b["roof_hint"] = RH.build([_split_slope_region()], [])
    rec = CR.default_roof(b)
    assert rec["type"] == "hip" and rec["inference"]["pitch_pct"] == 35.0 and rec["decision"]["chosen"] == "roof_words"
    assert "pitched whatever the number of storeys" in rec["note"]
    ridge_only = dict(b, roof_hint=RH.build([_split_slope_region(plan_word="SALON")], []))
    assert CR.default_roof(ridge_only)["type"] == "hip"                                 # a ridge mark alone is evidence too
    assert CR.default_roof(b, "flat")["type"] == "flat"                                 # the brief still decides
    b["roof_hint"]["blocks"] = {"kind": "flat", "note": "blocks draw a parapet", "confidence": 0.4}
    assert CR.default_roof(b)["type"] == "hip"                                          # a placed roof word beats an unused block


# ---------------------------------------------------------------------------------------------------- pass 2: S6
def test_decision_chosen_names_the_step_that_decided_one_test_per_step():
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import roof_hint as RH

    def tall(n=6):
        b = _plain_house()
        b["levels"] = [{"id": f"L{k}", "elevation": 3.0 * k, "ceiling_height": 2.7, "order": k} for k in range(n)]
        b["walls"] = [{"id": f"w{k}{i}", "level_id": f"L{k}", "start": list(a), "end": list(c), "thickness": 0.25, "height": 2.7}
                      for k in range(n) for i, (a, c) in enumerate([((0, 0), (8, 0)), ((8, 0), (8, 6)), ((8, 6), (0, 6)), ((0, 6), (0, 0))])]
        return b

    chosen = lambda rec: rec["decision"]["chosen"]
    assert chosen(CR.default_roof(_plain_house(), "flat")) == "brief" and chosen(CR.default_roof(_plain_house(), "pitched")) == "brief"
    assert chosen(CR.default_roof(_plain_house())) == "region_default"
    terrace = _plain_house()
    terrace["levels"][1]["roof_terrace"] = True
    assert chosen(CR.default_roof(terrace)) == "terrace_plan"
    para = _plain_house()
    for w in para["walls"]:
        w["parapet"], w["height"] = w["level_id"] == "L1", 1.1
    assert chosen(CR.default_roof(para)) == "parapet_evidence"
    assert chosen(CR.default_roof(tall())) == "storey_limit"
    blocks = _plain_house()
    blocks["roof_hint"] = {"blocks": {"kind": "flat", "note": "blocks draw a parapet", "confidence": 0.4}}
    assert chosen(CR.default_roof(blocks)) == "block_definitions"
    words = tall()
    words["roof_hint"] = RH.build([_split_slope_region()], [])
    assert chosen(CR.default_roof(words)) == "roof_words"
    for rec in (CR.default_roof(words), CR.default_roof(blocks), CR.default_roof(tall())):
        assert rec["decision"]["chosen"] in rec["decision"]["order"] and rec["decision"]["order"] == RH.DECISION_ORDER
    out, _w, _c = _decision(None, [section(arc=True)])
    assert out["decision"]["chosen"] == "section" and out["decision"]["order"] == RH.DECISION_ORDER


# ---------------------------------------------------------------------------------------------------- pass 2: S1
def test_the_self_check_reads_the_scene_manifest_where_the_build_writes_it_and_compares_the_built_top(tmp_path):
    """Pass 2, S1: ``<out>/scene/scene_manifest.json`` is the build's path; the check read ``<out>/scene_manifest.json`` and never saw a build."""
    import json
    from wenart import reading_check as RCK

    out = tmp_path / "proj"
    (out / "scene").mkdir(parents=True)
    drawn = {"exterior": {"roof": {"type": "vault", "type_source": "section", "ridge_height": {"value": 13.45},
                                   "vault": {"source_region": "r1", "chord_m": 19.4, "rise_m": 2.65}}}}
    stored = {"levels": [{"id": "L1"}], "roof": {"type": "vault", "over_level_id": "L1", "ridge_height": {"value": 13.45}}}
    (out / "sheets.json").write_text(json.dumps(drawn), encoding="utf-8")
    (out / "building.json").write_text(json.dumps(dict(stored, walls=[], rooms=[], openings=[])), encoding="utf-8")
    assert RCK.scene_manifest(out) is None
    claims = lambda: [f["claim"] for f in RCK.check(out)["findings"] if f.get("claim", "").startswith("roof_")]
    assert claims() == []                                                                       # no build: the stored record
    flat = {"objects": [{"wenart_id": "roof", "kind": "roof", "roof_type": "flat", "z_range": [13.4, 13.5]}]}
    (out / "scene" / "scene_manifest.json").write_text(json.dumps(flat), encoding="utf-8")
    assert RCK.scene_manifest(out) == flat and claims() == ["roof_profile"]                      # the built scene says flat
    low = {"objects": [{"wenart_id": "roof", "kind": "roof", "roof_type": "vault", "z_range": [10.6, 12.0]}]}
    (out / "scene" / "scene_manifest.json").write_text(json.dumps(low), encoding="utf-8")
    assert claims() == ["roof_profile"]                                                         # the built top 12.00 m against the drawn 13.45 m
    ok = {"objects": [{"wenart_id": "roof", "kind": "roof", "roof_type": "vault", "z_range": [10.6, 13.45]}]}
    (out / "scene" / "scene_manifest.json").write_text(json.dumps(ok), encoding="utf-8")
    assert claims() == []


# ---------------------------------------------------------------------------------------------------- pass 2: S2
def test_the_footprint_comes_from_shapely_outlines_and_the_storey_outlines_so_the_chord_share_rule_runs():
    """Pass 2, S2: the outlines of the sheets stage are shapely geometries (the point-list reader gave None on real projects)."""
    from shapely.geometry import Polygon
    from wenart.sheets import exterior as EX

    poly = Polygon([(0, 0), (16, 0), (16, 9), (0, 9)])
    assert EX._footprint_short_m(poly) == pytest.approx(9.0)
    assert EX._footprint_short_m(None, [(0, 0), (4, 0), (4, 3), (0, 3)]) == pytest.approx(3.0)
    assert EX._footprint_short_m(None, None, {"a": poly, "b": Polygon([(10, 0), (20, 0), (20, 12), (10, 12)])}) == pytest.approx(12.0)
    assert EX._footprint_short_m(None, None, {}) is None and EX._footprint_short_m(Polygon()) is None
    # two arches of a lower storey (chord 4.0 m, top at +2.74): over the building they are no roof
    arch = _arch_section()
    w: list = []
    out = EX.vault_decision(None, None, [arch], [], {"axis": "x", "flipped": None},
                            {"datum": {"relative": None, "value": None}, "roof": {}}, None, None, w, lambda *a: None, None, None,
                            EX._footprint_short_m(Polygon([(0, 0), (30, 0), (30, 12), (0, 12)])))
    assert out is None or out.get("type") != "vault"
    assert any("no roof over the building" in x for x in w)


# ---------------------------------------------------------------------------------------------------- pass 2: S4 and S5
def _view_dxf(tmp_path, blocks, model_inserts=(), name="v.dxf"):
    """``blocks``: ``{name: {"lines": [(x0, y0, x1, y1)], "texts": [(text, x, y)]}}``; ``model_inserts``: block names the model space
    inserts (the plan's blocks, whose name prefix gives the building)."""
    import ezdxf

    doc = ezdxf.new()
    for bname, spec in blocks.items():
        blk = doc.blocks.new(bname)
        for x0, y0, x1, y1 in spec.get("lines", []):
            blk.add_line((x0, y0), (x1, y1))
        for text, x, y in spec.get("texts", []):
            blk.add_text(text, dxfattribs={"insert": (x, y), "height": 20})
    for n in model_inserts:
        doc.blocks.new(n)
        doc.modelspace().add_blockref(n, (0, 0))
    path = tmp_path / name
    doc.saveas(path)
    return path


def _elevation(rim=None, slope=None, storeys=6, spacing=320.0, width=2300.0):
    lines = [(0.0, k * spacing, width, k * spacing) for k in range(storeys + 1)]
    lines += [(0.0, 0.0, 0.0, storeys * spacing), (width, 0.0, width, storeys * spacing)]
    top = storeys * spacing
    if rim is not None:
        lines += [(0.0, top + rim, width * 0.5, top + rim), (width * 0.1, top, width * 0.1, top + rim)]
    if slope is not None:
        lines += [(0.0, top, width / 2.0, top + slope), (width, top, width / 2.0, top + slope)]
    texts = [(f"{k * spacing / 100.0:+.2f}", width + 10, k * spacing) for k in range(storeys + 1)]
    return {"lines": lines, "texts": texts}


def test_the_roof_line_of_a_view_reads_flat_with_a_parapet_and_the_scale_from_its_level_marks(tmp_path):
    """Pass 2, S4: an unused elevation draws a flat top line 2.2 m over its last storey line and no roof word."""
    from wenart.sheets import dwg_blocks as DB

    got = DB.roof_read(_view_dxf(tmp_path, {"D BLOK GORUNUSLER": _elevation(rim=90.0)}, ["D BLOK_ZK"]))
    assert got["kind"] == "flat" and got["owner"] == "D BLOK" and got["words"] == {}
    assert got["parapet"]["rim_m"] == 0.9 and got["parapet"]["height_m"] == 0.9 and got["geometry"][0]["scale_m_per_unit"] == 0.01
    tall = DB.roof_read(_view_dxf(tmp_path, {"D BLOK GORUNUSLER": _elevation(rim=220.0)}, ["D BLOK_ZK"], "t.dxf"))
    assert tall["kind"] == "flat" and tall["parapet"] is None and tall["housing"]["rim_m"] == 2.2      # taller than a parapet: a housing
    assert tall["geometry"][0]["housing"] is True and "parapet" not in tall["geometry"][0]["reason"].split("more than a parapet")[0]
    plain = DB.roof_read(_view_dxf(tmp_path, {"D BLOK GORUNUSLER": _elevation()}, ["D BLOK_ZK"], "p.dxf"))
    assert plain["kind"] == "flat" and plain["parapet"] is None


def test_the_roof_line_of_a_view_reads_pitched_with_its_slope_and_a_housing_is_no_parapet(tmp_path):
    from wenart.sheets import dwg_blocks as DB

    got = DB.roof_read(_view_dxf(tmp_path, {"D BLOK GORUNUSLER": _elevation(slope=400.0)}, ["D BLOK_ZK"]))
    assert got["kind"] == "pitched" and 30.0 < got["pitch_pct"] < 40.0 and got["parapet"] is None      # 400 over 1150: 34.8 %
    housing = DB.roof_read(_view_dxf(tmp_path, {"D BLOK GORUNUSLER": _elevation(rim=400.0)}, ["D BLOK_ZK"], "h.dxf"))
    assert housing["geometry"][0]["housing"] is True and housing["parapet"] is None


def test_views_of_several_buildings_are_never_pooled_and_a_staircase_word_is_no_roof_word(tmp_path):
    from wenart.sheets import dwg_blocks as DB
    from wenart.sheets import titles as T

    two = {"A BLOK GORUNUSLER": _elevation(slope=400.0), "B BLOK GORUNUSLER": _elevation(rim=90.0)}
    got = DB.roof_read(_view_dxf(tmp_path, two, ["B BLOK_ZK"]))
    assert got["owner"] == "B BLOK" and got["kind"] == "flat" and got["other_owners"] == {"A BLOK": 1}
    nobody = DB.roof_read(_view_dxf(tmp_path, two, ["C BLOK_ZK"], "n.dxf"))
    assert nobody["kind"] is None and nobody["blocks"] == [] and "A BLOK" in nobody["other_owners"]
    assert not [w for w in T.roof_words("TREPPENHAUS") if w["class"] == "roof_housing"]
    assert DB.owner_prefix("OTOPARK_KESITLER") == "OTOPARK" and DB.owner_prefix("X$0$KESIT") is None


def test_the_block_thresholds_are_pinned_to_the_yaml():
    import yaml
    from wenart.sheets import dwg_blocks as DB

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    for key, value in DB.BLOCK_BUILTIN.items():
        assert block[key] == value, key
    assert DB.ROOF_BLOCK_CONFIDENCE == block["roof_block_confidence"]


def test_a_tall_block_whose_views_draw_a_flat_top_line_decides_by_block_definitions_not_by_storey_count(tmp_path):
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import dwg_blocks as DB
    from wenart.sheets import roof_hint as RH

    b = _plain_house()
    b["roof_hint"] = dict(RH.build([], []), blocks=DB.roof_read(_view_dxf(tmp_path, {"D BLOK GORUNUSLER": _elevation(rim=220.0)}, ["D BLOK_ZK"])))
    rec = CR.default_roof(b)
    assert rec["type"] == "flat" and rec["decision"]["chosen"] == "block_definitions"
    assert rec["parapet_height"]["value"] == 0.9 and rec["parapet_height"]["method"] == "inferred"      # the rim is no parapet


def test_a_flat_default_roof_is_built_with_a_parapet_drawn_stubs_height_or_the_named_default():
    """Pass 2, S5: 'flat with a parapet' builds the parapet (a tall block's flat default had parapet 0)."""
    import yaml
    from wenart.blender import complete as CO, roof as R
    from wenart.blender.complete import roofs as CR

    b = _plain_house()
    rec = CR.default_roof(b, "flat")
    assert rec["parapet_height"]["value"] == CR.ROOF_BUILTIN["roof_default_parapet_m"] == 0.9 and rec["parapet_height"]["method"] == "inferred"
    b["roof"] = rec
    model = R.roof_model(rec, b)
    assert model["type"] == "flat" and model["parapet"] == 0.9 and any(a["field"] == "flat_parapet" for a in model["assumed"])
    ring = R.parapet_ring(model)
    assert len(ring) == len(model["outline"]) and max(v[2] for verts, _f in ring for v in verts) > model["eaves_z"] + 0.85
    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    assert block["roof_default_parapet_m"] == 0.9
    # a roof drawn flat (no parapet_height on its record) and a top storey that draws its own parapet get no ring
    drawn = dict(rec)
    drawn.pop("parapet_height")
    assert R.roof_model(drawn, b)["parapet"] == 0.0 and R.parapet_ring(R.roof_model(drawn, b)) == []
    top_walls = [w for w in b["walls"] if w["level_id"] == rec["over_level_id"]]
    top_walls[0].update(parapet=True, height=0.9)                                    # one stub of four walls: no parapet round the roof
    assert CR.default_roof(b, "flat")["parapet_height"]["value"] == 0.9
    for w in top_walls:
        w.update(parapet=True, height=0.9)                                           # every outer wall is a parapet: drawn walls, no ring
    assert "parapet_height" not in CR.default_roof(b, "flat")
    # a view's rim up to a parapet's height gives the height
    c = _plain_house()
    c["roof_hint"] = {"blocks": {"kind": "flat", "note": "x", "confidence": 0.4, "parapet": {"height_m": 0.8, "rim_m": 0.8}}}
    assert CR.default_roof(c, "flat")["parapet_height"]["value"] == 0.8


# ---------------------------------------------------------------------------------------------------- pass 2: m1, m2, m3
def test_the_vault_covering_text_names_the_default_covering_not_none():
    """m1: 'covering (None: ...)' when the vault's covering is the default."""
    from wenart.sheets import to_building as TB

    sheets = _vault_sheets()
    walls = [{"id": f"w{k}", "level_id": "L0", "start": list(a), "end": list(c), "thickness": 0.25, "height": 2.7, "exterior": True}
             for k, (a, c) in enumerate([((0, 0), (18, 0)), ((18, 0), (18, 9)), ((18, 9), (0, 9)), ((0, 9), (0, 0))])]
    roof = TB.roof_block(sheets, [{"id": "L0", "order": 0, "elevation": 0.0, "ceiling_height": 2.7}], [], walls)
    texts = [a for a in roof["assumed"] if str(a).startswith("covering (")]
    assert texts and "None" not in texts[0] and roof["covering_default"] in texts[0]


def test_the_facade_axis_says_whether_its_north_was_drawn_or_assumed():
    """m2."""
    from wenart.sheets import exterior as EX

    sec, elev = section(), section(region_id="r2")
    elev.title = {"text": "KUZEY   CEPHESİ  Ö: 1/50"}
    heights = {"datum": {"relative": None, "value": None}, "roof": {}}
    out = EX.vault_decision(None, None, [sec], [elev], {"axis": "x", "flipped": None}, heights, None, None, [], lambda *a: None, None)
    assert [e["north_source"] for e in out["vault"]["seen_in"] if e.get("facade_axis")] == ["assumed"]
    out = EX.vault_decision(None, None, [sec], [elev], {"axis": "x", "flipped": None}, heights, 0.0, None, [], lambda *a: None, None)
    assert [e["north_source"] for e in out["vault"]["seen_in"] if e.get("facade_axis")] == ["drawn"]


def test_the_word_table_has_no_german_word_under_en_no_double_entry_and_the_rc17_overhang_is_pinned():
    import yaml
    from wenart.reading_check import structure as S
    from wenart.sheets import titles as T

    rows = [(c, p) for c, p, _l in T.ROOF_WORDS]
    assert len(rows) == len(set(rows))
    assert not [r for r in T.ROOF_WORDS if "BRUESTUNG" in r[1] and r[2] != "de"]
    assert [w["class"] for w in T.roof_words("PARAPET +41.70")].count("parapet") == 1
    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    assert block["roof_cover_overhang_fallback_m"] == S.ROOF_OVERHANG_FALLBACK_M == 0.5


def test_a_tall_block_whose_unused_views_draw_a_slope_is_pitched_at_their_slope_and_real_stubs_do_not_stop_the_default_parapet(tmp_path):
    """Pass 2, S4/S5: the decision order puts block_definitions before storey_limit; sloped views make a pitched roof of a tall block;
    four balcony stubs (a parapet of no share) leave the flat default its parapet."""
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import dwg_blocks as DB
    from wenart.sheets import roof_hint as RH

    def block(n):
        b = _plain_house()
        b["levels"] = [{"id": f"L{k}", "elevation": 3.0 * k, "ceiling_height": 2.7, "order": k} for k in range(n)]
        b["walls"] = [{"id": f"w{k}{i}", "level_id": f"L{k}", "start": list(a), "end": list(c), "thickness": 0.25, "height": 2.7, "exterior": True}
                      for k in range(n) for i, (a, c) in enumerate([((0, 0), (8, 0)), ((8, 0), (8, 6)), ((8, 6), (0, 6)), ((0, 6), (0, 0))])]
        return b
    tall = block(6)
    tall["roof_hint"] = dict(RH.build([], []), blocks=DB.roof_read(_view_dxf(tmp_path, {"D BLOK GORUNUSLER": _elevation(slope=400.0)}, ["D BLOK_ZK"])))
    rec = CR.default_roof(tall)
    assert rec["type"] == "hip" and rec["decision"]["chosen"] == "block_definitions"
    assert 30.0 < rec["inference"]["pitch_pct"] < 40.0 and rec["pitches_deg"][0]["method"] == "inferred"
    flat = block(6)
    flat["roof_hint"] = dict(RH.build([], []), blocks=DB.roof_read(_view_dxf(tmp_path, {"D BLOK GORUNUSLER": _elevation(rim=90.0)}, ["D BLOK_ZK"], "f.dxf")))
    assert CR.default_roof(flat)["decision"]["chosen"] == "block_definitions"       # not the storey limit
    plain = block(6)
    for w in [w for w in plain["walls"] if w["level_id"] == "L5"][:1]:
        w.update(parapet=True, height=0.15)                                          # one balcony stub: listed, never decides
    rec = CR.default_roof(plain)
    assert rec["decision"]["chosen"] == "storey_limit" and rec["parapet_height"]["value"] == 0.9


def test_the_loaders_legacy_mark_is_no_stored_data_the_corpus_ignores_it():
    """Pass 2, S3: the corpus compare read the loader's ``legacy`` mark as a change of synthetic-44's stored reading."""
    from wenart.replay import corpus as C

    building, _sheets = C.load("synthetic-44-frame-walls")
    assert (building.get("roof") or {}).get("legacy") is True                       # marked by the loader
    assert "legacy" not in (C.normalised(building).get("roof") or {})
    assert C.digest(C.normalised(building)) == C.digest(C.normalised(C.read_gz(C.building_path("synthetic-44-frame-walls"))))


def _sweep_open_length(m, b, floor=10.8, step=0.1, dz=0.05):
    """The reviewer's fine sweep as geometry (pass 5): at each x along both ends of a vault that spans x (every ``step`` m, from the first
    station where the underside is over the floor), every ``dz`` m in height from the floor (``vault_end_wall_toe_m`` over it) to the
    underside at the end line (``toe`` under it), is a horizontal ray from outside closed by an end wall piece (standing there at that
    height) or by a drawn wall of the storey along the end (within the overhang and its thickness, high enough)? No station is
    skipped for being low: the springing is part of the sweep. Returns ``{end: open length}``; a station on the edge of an open area (a
    cut-out) is not counted."""
    from shapely.geometry import LineString, Point, Polygon
    from wenart.blender import roof as R

    toe = R.VAULT_BUILTIN["vault_end_wall_toe_m"]
    poly = Polygon(m["outline"])
    x0, y0, x1, y1 = poly.bounds
    ov = float(m["overhang"])
    cuts = [Polygon(c["polygon"]) for c in m.get("cutouts") or []]

    def run_top(r, x, y):
        """The z of an end piece's top at the point of its path nearest to (x, y), and the distance to it."""
        line = LineString([(a, c) for a, c, _z in r["path"]])
        d = line.project(Point(x, y))
        acc = 0.0
        pts = r["path"]
        for (ax, ay, az), (bx, by, bz) in zip(pts, pts[1:]):
            seg = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
            if acc + seg >= d - 1e-9:
                f = 0.0 if seg < 1e-9 else (d - acc) / seg
                return az + f * (bz - az), line.distance(Point(x, y))
            acc += seg
        return pts[-1][2], line.distance(Point(x, y))

    out = {}
    for end, ye, inward in (("south", y0, 1.0), ("north", y1, -1.0)):
        yl = ye + inward * ov
        open_x = 0.0
        x = x0 + step / 2.0
        while x < x1:
            if any(c.exterior.distance(Point(x, ye)) < 0.06 for c in cuts) or not R.covers(m, x, yl):
                x += step
                continue
            top = R.underside_z(m, x, yl)
            if top - floor <= toe:
                x += step                                                 # the underside is on the floor: nothing stands there
                continue
            walls_top = max([floor + float(w["height"]) for w in b["walls"] if w["level_id"] == "L1"
                             and abs(w["start"][1] - w["end"][1]) < 1e-6 and min(w["start"][0], w["end"][0]) - 0.01 <= x <= max(w["start"][0], w["end"][0]) + 0.01
                             and abs(w["start"][1] - yl) <= ov + float(w.get("thickness") or 0.2)], default=None)
            tops = [t for t, d in (run_top(r, x, yl) for r in m["end_walls"]) if d <= 0.2 / 2.0 + 0.1]
            z = floor + toe
            station_open = False
            while z < top - toe + 1e-9:
                closed = any(z <= t + 0.03 for t in tops) or (walls_top is not None and walls_top >= z)
                if not closed:
                    station_open = True
                z += dz
            open_x += step if station_open else 0.0
            x += step
        out[end] = round(open_x, 3)
    return out


def test_every_span_of_a_vaults_ends_is_closed_by_a_drawn_wall_or_an_end_wall_the_ray_sweep_finds_none_open():
    """Pass 4, B1: the roof storey's walls close only part of each end; an L of end pieces on the open part touches no wall."""
    from wenart.blender import roof as R

    b, roof = _vault_building(top_walls=False)                                  # L0 is the wide storey; L1 (the roof's) has partial walls
    b["walls"] += [{"id": "n0", "level_id": "L1", "start": [11, 10], "end": [17, 10], "thickness": 0.25, "height": 2.7, "exterior": True},
                   {"id": "s0", "level_id": "L1", "start": [0, 0], "end": [6, 0], "thickness": 0.25, "height": 2.7, "exterior": True}]
    m = R.roof_model(roof, b)
    assert {r["kind"] for r in m["end_walls"]} >= {"end"}
    assert _sweep_open_length(m, b) == {"south": 0.0, "north": 0.0}
    # no piece of the open spans is dropped, whatever its length (a 0.45 m stub and a short L stay)
    assert all(not s_["reason"].startswith("shorter") for s_ in m["end_walls_skipped"])
    # the mutant that drops pieces by length or by their ends opens the sweep
    run = lambda i, a, c: {"id": f"v{i}", "kind": "end", "path": [(a[0], a[1], 12.0), (c[0], c[1], 12.0)], "t": 0.2,
                           "length": round(((a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2) ** 0.5, 3)}
    prm = R.vault_params()
    skipped: list = []
    stub = [run(1, (6.2, 10.4), (2.3, 10.4)), run(2, (2.6, 10.8), (2.6, 7.4)), run(3, (2.3, 7.1), (1.8, 7.1))]
    far = [{"id": "f", "start": [0, 5], "end": [9, 5], "thickness": 0.25, "height": 2.7}]
    assert R._drop_covered_pieces(stub, far, 10.8, 0.32, prm, skipped) == stub and skipped == []


def test_an_end_piece_is_dropped_only_when_a_drawn_wall_covers_it_along_its_whole_length_up_to_the_underside():
    """Pass 4, B1/S2 (mutant 30): a straight chain that closes a span stays; a half-covered piece stays; a covered one goes."""
    from wenart.blender import roof as R

    prm = R.vault_params()
    run = lambda i, a, c, z=12.0: {"id": f"v{i}", "kind": "end", "path": [(a[0], a[1], z), (c[0], c[1], z)], "t": 0.2,
                                   "length": round(((a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2) ** 0.5, 3)}
    wall = {"id": "w", "start": [0, 0.1], "end": [4, 0.1], "thickness": 0.25, "height": 2.7}          # top 13.5 over the floor 10.8
    runs = [run(1, (0.5, -0.3), (3.5, -0.3)),                         # covered along its length by the wall behind it
            run(2, (3.5, -0.3), (6.5, -0.3)),                         # half beyond the wall's end: stays
            run(3, (8, -0.3), (11, -0.3)),                            # a straight chain with a gap, no wall: stays
            run(4, (0.5, -0.3), (3.5, -0.3), z=14.0)]                 # the wall does not reach its top: stays
    skipped: list = []
    kept = R._drop_covered_pieces(runs, [wall], 10.8, 0.32, prm, skipped)
    assert [r["id"] for r in kept] == ["v2", "v3", "v4"] and [x["id"] for x in skipped] == ["v1"]
    assert prm["vault_end_cover_behind_m"] == 0.6



def test_a_perpendicular_wall_is_no_cover_for_an_end_piece_beside_it():
    """Pass 5, m1 (mutant 33): a drawn wall at right angles to the end stands beside a short piece and closes nothing of it."""
    from wenart.blender import roof as R

    prm = R.vault_params()
    piece = {"id": "v1", "kind": "end", "path": [(1.0, -0.3, 12.0), (1.5, -0.3, 12.0)], "t": 0.2, "length": 0.5}
    across = {"id": "x", "start": [1.2, -2.0], "end": [1.2, 2.0], "thickness": 0.25, "height": 2.7}       # at right angles, through the piece
    along = {"id": "a", "start": [0.0, 0.1], "end": [4.0, 0.1], "thickness": 0.25, "height": 2.7}
    assert R._drop_covered_pieces([dict(piece)], [across], 10.8, 0.32, prm, []) == [piece]
    skipped: list = []
    assert R._drop_covered_pieces([dict(piece)], [across, along], 10.8, 0.32, prm, skipped) == [] and [x["id"] for x in skipped] == ["v1"]
    assert prm["vault_end_parallel_deg"] == 20.0


def test_the_end_face_is_closed_down_to_the_springing_no_minimum_height_and_the_keys_are_pinned():
    """Pass 5, B1: the vault's springing corners stood open (a wedge 0.9 m wide and 0.5 m high where ``vault_end_wall_min_h_m`` left the
    end wall out and the runs started one sample past it). Now a piece follows the underside down to ``vault_end_wall_toe_m`` over the
    floor, found by bisection, and the sweep (with no springing skip) finds no open station."""
    import yaml
    from wenart.blender import roof as R

    assert "vault_end_wall_min_h_m" not in R.VAULT_BUILTIN
    assert R.VAULT_BUILTIN["vault_end_wall_toe_m"] == 0.02 and "vault_springing_edge_max_h_m" not in R.VAULT_BUILTIN
    assert R.VAULT_BUILTIN["vault_springing_flat_tol_m"] == 0.02
    cfg = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "..", "wenart", "defaults.yaml")))["roof"]
    assert "vault_end_wall_min_h_m" not in cfg
    assert "vault_springing_edge_max_h_m" not in cfg
    for k in ("vault_end_wall_toe_m", "vault_springing_flat_tol_m"):
        assert cfg[k] == R.VAULT_BUILTIN[k], k
    b, roof = _vault_building(top_walls=False)
    m = R.roof_model(roof, b)
    ends = [r for r in m["end_walls"] if r["max_h"] > 1.0]
    assert len(ends) == 2
    for r in ends:                                   # both ends of each piece stand on the springing: the underside is the toe over the floor
        for pt in (r["path"][0], r["path"][-1]):
            assert pt[2] - 10.8 == pytest.approx(R.VAULT_BUILTIN["vault_end_wall_toe_m"], abs=0.005)
    assert _sweep_open_length(m, b) == {"south": 0.0, "north": 0.0}
    # the refinement alone: a run is cut where the underside meets the toe, between two samples
    pts = [(0.0, 0.0, 11.0), (1.0, 0.0, 10.7)]
    mm = {"type": "vault"}
    import wenart.blender.roof as RR
    orig = RR.underside_z
    RR.underside_z = lambda model, x, y: 11.0 - 0.3 * x
    try:
        out = R._refine_points(mm, pts, lambda pt: pt[2] >= 10.82)
    finally:
        RR.underside_z = orig
    assert len(out) == 3 and out[1][0] == pytest.approx(0.6, abs=1e-3) and out[1][2] >= 10.82


def _sides_open_length(m, floor=10.8, step=0.1, dz=0.05):
    """The sweep across the two sides of a vault that spans x (pass 6): at each y along each side line (the outline's edge moved in by the
    overhang), every ``dz`` m in height from the floor (``toe`` over it) to the underside, is a ray along x closed by an end piece
    standing there? Returns the open length summed over both sides."""
    from shapely.geometry import Polygon
    from wenart.blender import roof as R

    toe = R.VAULT_BUILTIN["vault_end_wall_toe_m"]
    x0, y0, x1, y1 = Polygon(m["outline"]).bounds
    ov = float(m["overhang"])
    total = 0.0
    for xl in (x0 + ov, x1 - ov):
        side = [r for r in m["end_walls"] if max(abs(p[0] - xl) for p in r["path"]) < 0.05]
        y = y0 + step / 2.0
        while y < y1:
            if R.covers(m, xl, y):
                top = R.underside_z(m, xl, y)
                z, open_ = floor + toe, False
                while z < top - toe + 1e-9:
                    if not any(min(p[1] for p in r["path"]) - 0.05 <= y <= max(p[1] for p in r["path"]) + 0.05 and z <= r["path"][0][2] + 0.03
                               for r in side):
                        open_ = True
                    z += dz
                total += step if open_ else 0.0
            y += step
    return round(total, 3)


def test_a_springing_line_gets_no_board_only_where_the_skins_edge_stands_on_the_floor_a_small_overhang_leaves_no_slot_to_the_sky():
    """Pass 6, S1: with an overhang of 0.15 to 0.3 m and no drawn side walls the skin's edge stands 0.2 to 0.5 m over the floor and the
    sides stood open along their whole length (the eaves exception assumed a facade there). Skipped edges are listed."""
    from wenart.blender import roof as R

    for ov in (0.15, 0.2, 0.3):
        b, roof = _vault_building(top_walls=False)
        roof["overhang"] = {"value": ov, "method": "derived"}
        m = R.roof_model(roof, b)
        assert _sweep_open_length(m, b) == {"south": 0.0, "north": 0.0}, ov
        assert _sides_open_length(m) == 0.0, ov
        boards = [r for r in m["end_walls"] if r["max_h"] < 0.5]
        assert len(boards) == 2 and all(r["length"] > 10.0 for r in boards) and m["end_walls_skipped"] == [], ov
    # the skin's edge on the floor: no board, and each skipped edge is listed in the building with its reason
    b, roof = _vault_building(top_walls=False)
    m = R.roof_model(roof, b)
    assert [r for r in m["end_walls"] if r["max_h"] < 0.5] == []
    assert len(m["end_walls_skipped"]) == 2 and all(sk["id"].startswith("springing_edge_") and "skin edge stands on the floor" in sk["reason"]
                                                    for sk in m["end_walls_skipped"])
    assert sum(1 for a in m["assumed"] if a["field"].startswith("end_wall_skipped:springing_edge_")) == 2
    # a drawn wall along a low side closes it: the board is built only where no wall stands
    b, roof = _vault_building(top_walls=False)
    roof["overhang"] = {"value": 0.2, "method": "derived"}
    b["walls"].append({"id": "e0", "level_id": "L1", "start": [17, -0.5], "end": [17, 10.5], "thickness": 0.25, "height": 2.7, "exterior": True})
    m = R.roof_model(roof, b)
    assert len([r for r in m["end_walls"] if r["max_h"] < 0.5]) == 1

# ---------------------------------------------------------------------------------------------------- pass 3: S2
def _titled_region(texts, region_id="r1"):
    reg = section(arc=False, region_id=region_id)
    for i, text in enumerate(texts):
        reg.texts.append(Txt(id=f"TEXT:L{region_id}{i}", text=text, box=(0, 0, 10, 10), height=5.0))
    reg.cls = "floor_plan"
    return reg


def test_roof_words_are_read_in_the_drawings_language_only_first_floor_is_no_ridge_mark():
    """Pass 3, S2: the German ridge word FIRST made every English 'FIRST FLOOR PLAN' a roof plan (pitched whatever the storeys)."""
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import roof_hint as RH
    from wenart.sheets import titles as T

    english = [_titled_region(["GROUND FLOOR PLAN 1:100", "FIRST FLOOR PLAN 1:100", "LIVING ROOM", "KITCHEN"])]
    hint = RH.build(english, [])
    assert hint["roof_plan_words"] == [] and hint["regions"] == []
    assert T.drawing_languages(["FIRST FLOOR PLAN", "KITCHEN", "LIVING ROOM"], 2) == {"en"}
    assert not [w for w in T.roof_words("FIRST FLOOR PLAN", {"en"}) if w["class"] == "ridge_mark"]
    assert not [w for w in T.roof_words("FIRST FLOOR PLAN") if w["class"] == "ridge_mark"]          # not even without a language
    b = _plain_house()
    b["levels"] = [{"id": f"L{k}", "elevation": 3.0 * k, "ceiling_height": 2.7, "order": k} for k in range(6)]
    b["walls"] = [{"id": f"w{k}{i}", "level_id": f"L{k}", "start": list(a), "end": list(c), "thickness": 0.25, "height": 2.7}
                  for k in range(6) for i, (a, c) in enumerate([((0, 0), (8, 0)), ((8, 0), (8, 6)), ((8, 6), (0, 6)), ((0, 6), (0, 0))])]
    b["roof_hint"] = hint
    rec = CR.default_roof(b)
    assert rec["type"] == "flat" and rec["decision"]["chosen"] == "storey_limit" and "ridge mark" not in rec["inference"]["reason"]
    # a German drawing keeps its ridge word, also the English word in a German drawing's own text is read as German
    german = [_titled_region(["DACHGESCHOSS GRUNDRISS", "FIRST +26.56", "SCHNITT A-A", "KUECHE", "WOHNZIMMER"])]
    assert T.drawing_languages(["DACHGESCHOSS GRUNDRISS", "SCHNITT A-A", "KUECHE", "WOHNZIMMER"], 2) == {"de"}
    gh = RH.build(german, [])
    assert gh["roof_plan_words"] == ["r1"] and "ridge_mark" in gh["regions"][0]["words"]
    mixed = RH.build([_titled_region(["DACHGESCHOSS GRUNDRISS", "SCHNITT A-A", "KUECHE", "WOHNZIMMER", "RIDGE +26.56"])], [])
    assert mixed["roof_plan_words"] == []                                  # an English word in a German drawing is no ridge mark
    assert T.drawing_languages(["PLAN", "KITCHEN"], 2) is None                           # too few words: no language is excluded


def test_the_drawing_language_reads_the_shared_room_word_table_ties_keep_both_and_the_keys_are_pinned():
    """Pass 4, S1 + S2 (mutant 34): one table (``site.LANGUAGE_WORDS``), a tie keeps both languages, one meaning per yaml key."""
    import yaml
    from wenart.blender import site as SITE
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import dwg_blocks as DB
    from wenart.sheets import roof_hint as RH
    from wenart.sheets import titles as T

    assert not hasattr(T, "LANGUAGE_MARKERS") and {"tr", "en", "de"} <= set(SITE.LANGUAGE_WORDS)
    tie = ["KITCHEN", "BEDROOM", "KUECHE", "SCHLAFZIMMER"]                          # two English and two German room words
    assert T.drawing_languages(tie, 2) == {"en", "de"}
    ridge = [w["class"] for w in T.roof_words("RIDGE +10.5", {"en", "de"})] + [w["class"] for w in T.roof_words("FIRST +10.5", {"en", "de"})]
    assert ridge == ["ridge_mark", "ridge_mark"]                                    # both languages' words read in a tied drawing
    assert [w["class"] for w in T.roof_words("RIDGE +10.5", {"de"})] == []
    reg = _titled_region(tie + ["DACHGESCHOSS GRUNDRISS", "FIRST +26.56"])
    assert RH.build([reg], [])["roof_plan_words"] == ["r1"]
    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    assert block["roof_words_language_min"] == RH.HINT_BUILTIN["roof_words_language_min"] == DB.BLOCK_BUILTIN["roof_words_language_min"] == 2
    assert block["language_word_min"] == CR.ROOF_BUILTIN["language_word_min"] == 2 and "roof_language_word_min" not in block
    assert "language_word_min" not in RH.HINT_BUILTIN and "language_word_min" not in DB.BLOCK_BUILTIN


def test_the_reason_of_a_pitched_default_says_the_roof_plan_was_read_as_words_not_geometry():
    """Pass 3, m6: the reason said 'no roof plan ... gives one' and 'a roof plan is drawn' in one breath."""
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import roof_hint as RH

    b = _plain_house()
    b["roof_hint"] = RH.build([_hint_region(), section()], [])
    reason = CR.default_roof(b)["inference"]["reason"]
    assert "is read as geometry" in reason and "read as words inside r9" in reason and "gives one" not in reason


# ---------------------------------------------------------------------------------------------------- pass 3: S3, m3
def test_a_section_line_tag_block_is_no_view_of_a_building_and_leaves_a_low_house_hipped(tmp_path):
    """Pass 3, S3: an unused 'section line' tag block (two short parallel lines) made a two-storey house flat (block_definitions)."""
    from wenart.blender.complete import roofs as CR
    from wenart.sheets import dwg_blocks as DB
    from wenart.sheets import roof_hint as RH

    tag = {"KESIT CIZGISI": {"lines": [(0, 0, 100, 0), (0, 25, 100, 25)]}}
    got = DB.roof_read(_view_dxf(tmp_path, tag, []))
    assert got["kind"] is None and "no view of a building" in got["note"] and got["geometry"][0]["kind"] is None
    b = _plain_house()
    b["roof_hint"] = dict(RH.build([], []), blocks=got)
    rec = CR.default_roof(b)
    assert rec["type"] == "hip" and rec["decision"]["chosen"] == "region_default"
    # three lines are not enough either when they stand 0.25 m apart (the level marks give the scale), two storeys' lines are
    close = _elevation(storeys=4, spacing=25.0, width=2300.0)
    near = DB.roof_read(_view_dxf(tmp_path, {"A BLOK GORUNUSLER": close}, ["A BLOK_ZK"], "c.dxf"))
    assert near["kind"] is None and "not a storey height" in near["note"]
    assert DB.roof_read(_view_dxf(tmp_path, {"A BLOK GORUNUSLER": _elevation(storeys=2)}, ["A BLOK_ZK"], "d.dxf"))["kind"] == "flat"
    assert DB.roof_read(_view_dxf(tmp_path, {"A BLOK GORUNUSLER": _elevation(storeys=1)}, ["A BLOK_ZK"], "e.dxf"))["kind"] is None
    import yaml

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    assert block["roof_view_min_storey_lines"] == DB.BLOCK_BUILTIN["roof_view_min_storey_lines"] == 3


def test_a_rim_over_the_parapet_maximum_is_a_housing_in_its_own_record_never_called_a_parapet(tmp_path):
    """Pass 3, m3: the two thresholds disagreed (2.20 m under 0.9 of a 3.2 m storey, so 'a parapet of 2.20 m')."""
    from wenart.sheets import dwg_blocks as DB

    got = DB.roof_read(_view_dxf(tmp_path, {"D BLOK GORUNUSLER": _elevation(rim=220.0)}, ["D BLOK_ZK"]))
    g = got["geometry"][0]
    assert g["housing"] is True and g["rim_m"] == 2.2 and "a parapet of" not in g["reason"] and got["parapet"] is None
    assert got["housing"]["rim_m"] == 2.2


def test_the_slope_join_takes_only_a_number_with_a_percent_sign_a_bare_number_is_no_slope():
    """Pass 3, m1: 'EĞİMİ' next to the mark '26.56' gave 26.56 %, and a nearer bare '12.50' beat the '%%% 35' 4 units away."""
    from wenart.sheets import roof_hint as RH
    from wenart.sheets import titles as T

    assert [T.is_slope_number(x) for x in ("%35", "% 35", "35 %", "%%% 35", "26.56", "12.50", "35", "MAHYA +26.56")] == \
        [True, True, True, True, False, False, False, False]
    reg = section(arc=False, region_id="r9")
    reg.texts += [Txt(id="T:W", text="EĞİMİ", box=(0, 0, 10, 5), height=5.0), Txt(id="T:N", text="26.56", box=(0, 6, 10, 11), height=5.0)]
    assert RH.joined_slope(reg.texts, 6.0) is None
    reg.texts += [Txt(id="T:P", text="%%% 35", box=(0, -9, 10, -4), height=5.0), Txt(id="T:B", text="12.50", box=(0, 5, 10, 10), height=5.0)]
    got = RH.joined_slope(reg.texts, 6.0)
    assert got["pct"] == 35.0 and got["ids"] == ["T:W", "T:P"]


def test_the_building_save_refuses_a_writer_set_legacy_mark_the_loaders_reading_is_still_checked_by_the_replay(tmp_path):
    """Pass 3, m5: only the pipeline write refused ``legacy``; ``building.save`` checked with live=False."""
    import copy

    from wenart import building as B
    from wenart.blender.complete import roofs as CR
    from wenart.replay import corpus as C
    from wenart.schema import contracts as K

    b, _s = C.load("synthetic-04")
    rec = CR.default_roof(_plain_house())
    rec["over_level_id"] = b["levels"][0]["id"]
    b["roof"] = copy.deepcopy(rec)
    B.save(b, tmp_path / "ok.json")                                            # a writer's full record saves
    b["roof"]["legacy"] = True
    with pytest.raises(Exception) as err:
        B.save(b, tmp_path / "bad.json")
    assert "legacy" in str(err.value) and not (tmp_path / "bad.json").exists()
    assert not [x for x in K.check_building(b) if "legacy" in x]                # the loader's reading (live=False) is accepted


def test_a_replay_process_may_carry_the_loaders_legacy_mark_through_a_save_and_nothing_else_may(monkeypatch):
    from wenart.blender.complete import roofs as CR
    from wenart.schema import contracts as K

    rec = CR.default_roof(_plain_house())
    rec["legacy"] = True
    assert any("legacy" in x for x in K.check_roof_decision(rec, live=True))
    monkeypatch.setenv(K.REPLAY_READING_ENV, "1")
    assert not any("legacy" in x for x in K.check_roof_decision(rec, live=True))
    monkeypatch.setenv(K.REPLAY_READING_ENV, "0")
    assert any("legacy" in x for x in K.check_roof_decision(rec, live=True))


def test_the_note_of_the_unused_views_names_each_block_with_its_clause_and_counts_only_the_views(tmp_path):
    """Pass 4, m8: the tag block was counted among 'the 3 views' and the clauses named no block."""
    from wenart.sheets import dwg_blocks as DB

    blocks = {"D BLOK KESITLER": _elevation(rim=220.0), "D BLOK GORUNUSLER": _elevation(rim=220.0),
              "D BLOK_KESIT CIZGISI_BK": {"lines": [(0, 0, 100, 0), (0, 25, 100, 25)]}}
    got = DB.roof_read(_view_dxf(tmp_path, blocks, ["D BLOK_ZK"]))
    assert got["views"] == ["D BLOK KESITLER", "D BLOK GORUNUSLER"] and len(got["blocks"]) == 3
    assert got["note"].startswith("2 building view(s)") and "D BLOK KESITLER: a top line" in got["note"]
    assert "not a view of a building: D BLOK_KESIT CIZGISI_BK: 2 storey line(s)" in got["note"]


def test_a_missing_language_table_is_said_in_the_log(caplog, monkeypatch):
    """Pass 5, m2: ``drawing_languages`` returned None silently when the room-word table could not be read."""
    import builtins
    import logging
    from wenart.sheets import titles as T

    real_import = builtins.__import__

    def no_site(name, *a, **k):
        if name == "wenart.blender" and a and a[2] and "site" in (a[2] or ()):
            raise ImportError("no table")
        return real_import(name, *a, **k)

    monkeypatch.setattr(T, "_LANGUAGE_TABLE_WARNED", [])
    monkeypatch.setattr(builtins, "__import__", no_site)
    with caplog.at_level(logging.WARNING):
        assert T.drawing_languages(["KITCHEN", "LIVING ROOM"], 2) is None
        assert T.drawing_languages(["MUTFAK", "SALON"], 2) is None                 # a second drawing: no second warning
    monkeypatch.undo()
    assert len([r for r in caplog.records if "LANGUAGE_WORDS could not be read" in r.getMessage()]) == 1



def test_the_note_is_cut_between_clauses_never_inside_one(tmp_path):
    """Pass 5, m3: the unused views' note ended mid-clause at 300 characters."""
    from wenart.sheets import dwg_blocks as DB

    blocks = {f"E BLOK GORUNUS {k}": _elevation(rim=220.0) for k in range(6)}
    got = DB.roof_read(_view_dxf(tmp_path, blocks, ["E BLOK_ZK"]))
    note = got["note"]
    clause = [c for c in note.split("their roof line: ")[1].split("; ") if "GORUNUS" in c]
    assert clause and all(c.count("a top line") == 1 for c in clause if "GORUNUS" in c.split(":")[0]), note     # each clause whole
    assert "..." in note and "more)" in note and len(note.split("their roof line: ")[1]) < DB.NOTE_CLAUSES_MAX_CHARS + 120


def test_the_roof_readers_decode_dxf_text_through_the_projects_one_decoder():
    """Merge of S8 and S10 (15 Dec 2026): ``titles.unescape_dxf`` is ``textfold.decode_cad_text``, so the ``%%`` family and
    the unicode escapes of an R2000 file read the same everywhere."""
    from wenart.sheets import titles as T
    from wenart.textfold import decode_cad_text
    for raw in ("%%% 35", "EĞİMİ %%%35", "%%d", "%%p", "D\\U+00DCKKAN %%%", "%%u35%%u"):
        assert T.unescape_dxf(raw) == decode_cad_text(raw)
    assert T.unescape_dxf("%%% 35") == "% 35"
    assert T.unescape_dxf("D\\U+00DCKKAN") == "DÜKKAN"
    assert not hasattr(T, "_DXF_ESCAPES")
