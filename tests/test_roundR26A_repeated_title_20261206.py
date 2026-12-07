"""Round R26-A (6 Dec 2026): a title that appears twice in a drawing demotes the real plan (real26.dwg).

real26 writes 'ZEMİN KAT PLANI' twice: under the real ground floor (r4, like the sheet's other plans) and over a table of
areas (r17, 70 area texts, no walls, no door). The street 'ÇIKMAZ SOKAK' stands at the entrance of every plan of the
sheet. The rule written for real07's key drawings (a title another region carries and street words) turned the real
ground floor into a site plan: no level L0, the table became the registration reference (residual 8.6 m for every level).
The tests hold the rules:

(a) a street word is no site-plan feature when it lies outside the drawing's own outline or when >= 3 regions of the
    sheet carry the same text (sheet text); the exclusion is in the features;
(b) of regions with one title, the site plan is the one with site evidence that does not look like the sheet's plans (box
    size within ``SAME_SIZE_M``, wall pairs and door swings of their order); a region that looks like them is never
    demoted; with no site evidence nothing is demoted (a ``repeated_title`` conflict when one shows the drawing's own plan
    features and another does not, the plan-like one is the level's base); real07's key drawing is still the site plan;
(c) a plan-titled region with no wall test, no door swing and more area texts than room labels is class ``schedule``
    (listed in the report with its caption; never a level, never the reference);
(d) the registration reference is a plan with walls;
(e) every reclassification is on the region's evidence and in the warnings (nothing silent).

Pure tests on built regions, and a small DWG-like DXF sheet through the sheets stage; no pod.
"""
from __future__ import annotations

import ezdxf
import pytest

import wenart.sheets as SH
from _sheets_fixture import _blocks, _plan, _rect
from wenart.ingest.generic.model import GenericPage, Stroke
from wenart.sheets import classify as CL
from wenart.sheets import report as RP
from wenart.sheets import variants as VR
from wenart.sheets.model import Ent, Region, Sheet, Txt

CAPTION = "ZEMİN KAT PLANI"


# --------------------------------------------------------------------------------------------------- pure fixtures
def _sheet() -> Sheet:
    return Sheet(id="s1", space="model", file="x.dxf", page=1,
                 generic_page=GenericPage(file="x.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=0.01,
                                          size=(1, 1)))


def _region(sheet, rid, box, title=None, texts=(), features=None, cls="floor_plan", method="title") -> Region:
    st = Stroke(id=f"LINE:{rid}", kind="line", pts=[(box[0], box[1]), (box[2], box[3])], layer="0")
    ent = Ent(id=f"LINE:{rid}", kind="LINE", layer="0", box=st.bbox(), strokes=[st])
    r = Region(id=rid, file="x.dxf", sheet=sheet, box=box, geometry_box=box, ents=[ent], texts=list(texts))
    r.metres_per_unit = 0.01
    r.cls, r.class_method, r.status = cls, method, "verified"
    if title:
        r.title = {"text": title, "entity": "TEXT:t", "box": [0, 0, 1, 1], "language": "tr", "keywords": []}
    r.features = dict(features or {})
    return r


PLAN = {"room_labels": 6, "area_labels": 6, "wall_test": "hatch comb", "door_swings": 5, "wall_pairs": 100}


def _sheet_of_plans(extra=None):
    """Three plans of 21 x 30 m (the sheet's own plans) and the regions of ``extra``."""
    sheet = _sheet()
    plans = [_region(sheet, f"r{k}", (k * 2200, 0, k * 2200 + 2100, 3000), title=t, features=dict(PLAN))
             for k, t in ((1, "BODRUM KAT PLANI"), (2, "1. KAT PLANI"), (3, "2. KAT PLANI"))]
    return sheet, plans + list(extra or [])


# ------------------------------------------------------------------------------------------------------------- (a)
def test_a_street_word_on_three_regions_of_a_sheet_is_sheet_text():
    sheet = _sheet()
    box = (0, 0, 2100, 3000)
    regs = [_region(sheet, f"r{k}", box, texts=[Txt(f"TEXT:{k}", "ÇIKMAZ SOKAK", (500, 500, 600, 520), 20)])
            for k in range(1, 4)]
    CL.mark_sheet_texts(regs)
    keep, excluded = CL.street_word_texts(regs[0])
    assert keep == [] and excluded == {"sheet_text": ["ÇIKMAZ SOKAK"]}
    # the same text on two regions only is still evidence
    CL.mark_sheet_texts(regs[:2])
    keep, excluded = CL.street_word_texts(regs[0])
    assert [t.text for t in keep] == ["ÇIKMAZ SOKAK"] and excluded == {}


def test_a_street_word_outside_the_drawings_outline_is_not_evidence():
    sheet = _sheet()
    r = _region(sheet, "r1", (0, 0, 2100, 3000), texts=[Txt("TEXT:1", "1160 SOKAK", (3000, 500, 3100, 520), 20),
                                                        Txt("TEXT:2", "PARSEL 4", (100, 100, 200, 120), 20)])
    CL.mark_sheet_texts([r])
    keep, excluded = CL.street_word_texts(r)
    assert [t.text for t in keep] == ["PARSEL 4"] and excluded == {"outside_outline": ["1160 SOKAK"]}


def _street_regions(sheet, n=3):
    return [_region(sheet, f"r{k}", (0, 0, 2100, 3000), texts=[Txt(f"TEXT:{k}", "ÇIKMAZ SOKAK", (500, 500, 600, 520),
                                                                   20)]) for k in range(1, n + 1)]


def test_the_exclusion_is_in_the_features(monkeypatch):
    # a drawing that shows plan features (two room labels, two door swings): the street at its entrance is sheet text
    monkeypatch.setattr(CL.GL, "room_name_runs", lambda runs: ["SALON", "MUTFAK"])
    monkeypatch.setattr(CL.UC, "door_arcs", lambda strokes: ["d1", "d2"])
    regs = _street_regions(_sheet())
    CL.mark_sheet_texts(regs)
    f = CL.features(regs[0], 0.01)
    assert f["street_words"] is False and f["street_words_excluded"] == {"sheet_text": ["ÇIKMAZ SOKAK"]}


def test_a_street_text_on_three_site_like_drawings_stays_evidence():
    # 7 Dec 2026 (review): a key drawing and two copies of the site plan carry the same text three times (real17's
    # 'KOMŞU PARSEL'); they show no plan features, so the sheet-text rule does not apply and the text stays evidence
    regs = _street_regions(_sheet())
    CL.mark_sheet_texts(regs)
    f = CL.features(regs[0], 0.01)
    assert f["street_words"] is True and "street_words_excluded" not in f
    assert CL.site_evidence(f, "floor_plan") == ["street_words"]
    keep, excluded = CL.street_word_texts(regs[0], plan_features=False)
    assert len(keep) == 1 and excluded == {}


# ------------------------------------------------------------------------------------------------------------- (b)
def _key_drawing(sheet, title, **features):
    """A small key drawing (a site plan with a section's caption): north arrow and street words, not the plans' size."""
    return _region(sheet, "r9", (0, 4000, 900, 4800), title=title, cls="section",
                   features={"north_arrow": True, "street_words": True, "room_labels": 0, "wall_pairs": 4, **features})


def test_real07_the_key_drawing_with_site_evidence_is_still_the_site_plan():
    sheet, regs = _sheet_of_plans()
    section = _region(sheet, "r8", (0, 5000, 2100, 8000), title="B-B KESİTİ", cls="section",
                      features={"slab_bands": 3, "room_labels": 4, "wall_pairs": 60})
    key = _key_drawing(sheet, "B-B KESİTİ")
    out = CL.repeated_titles(regs + [section, key])
    assert out["site_plans"] == [key]
    assert (key.cls, key.class_method) == ("site_plan", "geometry")
    assert key.evidence[-1]["rule"] == "repeated_title_site_evidence" and "street_words" in key.evidence[-1]["text"]
    assert section.cls == "section"


def test_a_region_that_looks_like_the_sheets_plans_is_never_demoted():
    sheet, regs = _sheet_of_plans()
    real = _region(sheet, "r4", (6600, 0, 8700, 3000), title=CAPTION, features=dict(PLAN, street_words=True))
    other = _region(sheet, "r5", (0, 4000, 12000, 6000), title=CAPTION,
                    features={"room_labels": 33, "area_labels": 70, "wall_test": None, "door_swings": 0, "wall_pairs": 15})
    out = CL.repeated_titles(regs + [real, other])
    assert out["site_plans"] == [] and real.cls == "floor_plan" and real.class_method == "title"
    assert real.features["repeated_title"]["decided"] == "plan_kept"
    assert [r for r, _ in out["kept"]] == [real] and "street_words" in out["kept"][0][1]


def test_with_no_site_evidence_nothing_is_demoted_and_the_plan_like_one_is_named():
    sheet, regs = _sheet_of_plans()
    real = _region(sheet, "r4", (6600, 0, 8700, 3000), title=CAPTION, features=dict(PLAN))
    odd = _region(sheet, "r5", (0, 4000, 5000, 6000), title=CAPTION,
                  features={"room_labels": 3, "area_labels": 1, "wall_test": "x", "door_swings": 1, "wall_pairs": 5})
    out = CL.repeated_titles(regs + [real, odd])
    assert out["site_plans"] == [] and out["schedules"] == []
    assert real.cls == odd.cls == "floor_plan"
    ids, text, resolution = out["conflicts"][0]
    assert ids == ["r4", "r5"] and "plan features of the drawing itself: r4" in text and "not: r5" in text
    assert odd.features["plan_like"] is False and "plan_like" not in real.features
    # the level's base is the plan-like one even when the other comes first in reading order
    odd_first = sorted([odd, real], key=VR._rank)
    assert odd_first == [real, odd]


def test_site_evidence_without_sibling_match_is_demoted_as_before():
    sheet, regs = _sheet_of_plans()
    site = _region(sheet, "r4", (0, 4000, 9000, 8000), title=CAPTION,
                   features={"street_words": True, "site_words": True, "room_labels": 0, "wall_pairs": 3})
    out = CL.repeated_titles(regs + [site, _region(sheet, "r5", (0, 9000, 2100, 12000), title=CAPTION,
                                                   features=dict(PLAN))])
    assert out["site_plans"] == [site] and site.cls == "site_plan"


def test_matches_sibling_plans_compares_size_walls_and_doors():
    sheet, regs = _sheet_of_plans()
    ok = _region(sheet, "r4", (0, 4000, 2110, 7000), features=dict(PLAN, wall_pairs=60, door_swings=1))
    assert CL.matches_sibling_plans(ok, regs)[0] is True
    big = _region(sheet, "r5", (0, 4000, 12000, 7000), features=dict(PLAN))
    assert CL.matches_sibling_plans(big, regs)[0] is False
    few_walls = _region(sheet, "r6", (0, 4000, 2100, 7000), features=dict(PLAN, wall_pairs=10))
    assert "wall pairs" in CL.matches_sibling_plans(few_walls, regs)[1]
    no_doors = _region(sheet, "r7", (0, 4000, 2100, 7000), features=dict(PLAN, door_swings=0))
    assert "door swing" in CL.matches_sibling_plans(no_doors, regs)[1]
    assert CL.matches_sibling_plans(ok, [])[0] is False


# ------------------------------------------------------------------------------------------------------------- (c)
def test_a_table_of_areas_under_a_plan_title_is_a_schedule():
    sheet = _sheet()
    texts = [Txt(f"TEXT:{k}", f"{10 + k}.5 M2", (k * 10, 0, k * 10 + 8, 5), 3) for k in range(8)]
    table = _region(sheet, "r1", (0, 0, 12000, 4000), title=CAPTION, texts=texts,
                    features={"room_labels": 3, "area_labels": 8, "wall_test": None, "door_swings": 0, "wall_pairs": 15})
    out = CL.repeated_titles([table])
    assert out["schedules"] == [table] and table.cls == "schedule" and table.class_method == "geometry"
    assert table.evidence[-1]["rule"] == "area_schedule" and "8 area texts against 3 room labels" in \
        table.evidence[-1]["text"]
    assert table.features["schedule"]["caption"] == CAPTION and table.features["schedule"]["area_labels"] == 8
    CL.use_of(table)
    assert table.use == "ignored" and "schedule of areas" in table.ignored_reason


@pytest.mark.parametrize("features", [
    {"room_labels": 3, "area_labels": 8, "wall_test": "hatch comb", "door_swings": 0, "wall_pairs": 15},    # walls
    {"room_labels": 3, "area_labels": 8, "wall_test": None, "door_swings": 2, "wall_pairs": 15},            # doors
    {"room_labels": 9, "area_labels": 8, "wall_test": None, "door_swings": 0, "wall_pairs": 15},            # rooms
    {"room_labels": 3, "area_labels": 3, "wall_test": None, "door_swings": 0, "wall_pairs": 15},            # few areas
    {"room_labels": 1, "area_labels": 8, "wall_pairs": 15},                                                  # unmeasured
])
def test_a_plan_with_walls_doors_rooms_or_no_measurement_is_no_schedule(features):
    r = _region(_sheet(), "r1", (0, 0, 2100, 3000), title="1. KAT PLANI", features=features)
    assert CL.schedule_reason(r) is None
    CL.repeated_titles([r])
    assert r.cls == "floor_plan"


# ------------------------------------------------------------------------------------------------------------- (d)
def test_the_reference_is_a_plan_with_walls():
    sheet = _sheet()
    bare = _region(sheet, "r1", (0, 0, 100, 100), features={"room_labels": 33, "wall_test": None, "wall_pairs": 3})
    walled = _region(sheet, "r2", (0, 0, 100, 100), features={"wall_test": "x", "wall_pairs": 90})
    levels = [{"order": 0, "base_region": "r1"}, {"order": 1, "base_region": "r2"}]
    assert SH._reference([bare, walled], levels) is walled
    # no base shows walls: the old choice stands
    assert SH._reference([bare], levels[:1]) is bare


# ------------------------------------------------------------------------------------------------- sheets stage (a-e)
def _write(path, street_on=("ground", "first", "second"), table=True, key_drawing=False):
    """Three plans (ground, first, second) with their titles, a table of areas under the ground floor's title (a grid
    with 8 area texts) and, per ``street_on``, the street text at the entrance of those plans; ``key_drawing`` adds a
    site plan whose caption is a section's title and the section."""
    doc = ezdxf.new("R2013")
    doc.header["$INSUNITS"] = 4
    for name in ("DUVAR", "KAPI", "MERDIVEN", "VAZIYET"):
        doc.layers.add(name)
    _blocks(doc)
    msp = doc.modelspace()
    _rect(msp, 0.0, 0.0, 10000.0, 6000.0, "PAFTA")
    origins = {"ground": (500.0, 2500.0), "first": (2500.0, 2500.0), "second": (4500.0, 2500.0)}
    titles = {"ground": CAPTION, "first": "1. KAT PLANI", "second": "2. KAT PLANI"}
    for key, o in origins.items():
        _plan(msp, o, titles[key], ("SALON", "YATAK ODASI"))
        msp.add_blockref("KAPI", (o[0] + 700.0, o[1] + 300.0), dxfattribs={"layer": "KAPI"})     # a second door swing
        if key in street_on:
            msp.add_text("CIKMAZ SOKAK", height=20, dxfattribs={"insert": (o[0] + 300, o[1] + 100), "layer": "0"})
    if table:
        ox, oy = 6600.0, 2500.0
        for k in range(5):
            msp.add_line((ox, oy + k * 200.0), (ox + 2400.0, oy + k * 200.0), dxfattribs={"layer": "0"})
        for k in range(7):
            msp.add_line((ox + k * 400.0, oy), (ox + k * 400.0, oy + 800.0), dxfattribs={"layer": "0"})
        for k in range(8):
            msp.add_text(f"{12 + k}.5M2", height=15, dxfattribs={"insert": (ox + 40.0 + (k % 4) * 400.0,
                                                                            oy + 40.0 + (k // 4) * 400.0),
                                                                  "layer": "0"})
        msp.add_text("SALON", height=15, dxfattribs={"insert": (ox + 40.0, oy + 900.0), "layer": "0"})
        msp.add_text("MUTFAK", height=15, dxfattribs={"insert": (ox + 440.0, oy + 900.0), "layer": "0"})
        msp.add_text(CAPTION, height=50, dxfattribs={"insert": (ox, oy - 150.0), "layer": "0"})
    if key_drawing:
        ox, oy = 500.0, 400.0
        _rect(msp, ox, oy, ox + 1800.0, oy + 1500.0, "VAZIYET")
        _rect(msp, ox + 500.0, oy + 400.0, ox + 900.0, oy + 800.0, "VAZIYET")
        msp.add_text("N", height=40, dxfattribs={"insert": (ox + 1500.0, oy + 1200.0), "layer": "VAZIYET"})
        msp.add_text("TEPEBASI YOL", height=40, dxfattribs={"insert": (ox + 100.0, oy + 100.0), "layer": "VAZIYET"})
        msp.add_text("B-B KESİTİ", height=50, dxfattribs={"insert": (ox, oy - 150.0), "layer": "0"})
        sx, sy = 3000.0, 400.0
        for x in (0.0, 20.0, 980.0, 1000.0):
            msp.add_line((sx + x, sy), (sx + x, sy + 615.0), dxfattribs={"layer": "0"})
        for y in (0.0, 15.0, 300.0, 315.0, 615.0, 630.0):
            msp.add_line((sx, sy + y), (sx + 1000.0, sy + y), dxfattribs={"layer": "0"})
        msp.add_line((sx - 50.0, sy + 680.0), (sx + 500.0, sy + 980.0), dxfattribs={"layer": "0"})
        msp.add_line((sx + 500.0, sy + 980.0), (sx + 1050.0, sy + 680.0), dxfattribs={"layer": "0"})
        msp.add_text("B-B KESİTİ", height=50, dxfattribs={"insert": (sx, sy - 150.0), "layer": "0"})
    doc.saveas(path)


def _stage(tmp_path, **opts):
    project = tmp_path / "p"
    project.mkdir()
    _write(project / "sheet.dxf", **opts)
    res = SH.run(project, tmp_path / "out", no_ai=True, debug=False, questions=False)
    return res, {r["id"]: r for r in res.doc["regions"]}


def _by_title(regions, text):
    return [r for r in regions.values() if (r["title"] or {}).get("text") == text]


def test_stage_the_real_ground_floor_stays_the_plan_and_the_table_is_a_schedule(tmp_path):
    res, regions = _stage(tmp_path)
    doc = res.doc
    ground, table = sorted(_by_title(regions, CAPTION), key=lambda r: r["box"][0])
    assert ground["class"] == "floor_plan" and ground["use"] == "read" and ground["level"]["id"] == "L0"
    assert table["class"] == "schedule" and table["class_method"] == "geometry" and table["use"] == "ignored"
    assert table["level"] is None and table["features"]["schedule"]["area_labels"] >= 8
    assert [lv["id"] for lv in doc["levels"]] == ["L0", "L1", "L2"]
    assert next(lv for lv in doc["levels"] if lv["id"] == "L0")["base_region"] == ground["id"]
    assert ground["registration"]["method"] == "reference"
    assert table["registration"] is None and not any(c["kind"] == "registration_residual" for c in doc["conflicts"])
    c = next(c for c in doc["conflicts"] if c["kind"] == "repeated_title")
    assert set(c["regions"]) == {ground["id"], table["id"]}
    assert any("schedule of areas" in w and table["id"] in w for w in doc["warnings"])


def test_stage_the_street_on_every_plan_is_sheet_text_logged_in_the_features(tmp_path):
    _, regions = _stage(tmp_path)
    ground = next(r for r in _by_title(regions, CAPTION) if r["class"] == "floor_plan")
    assert not ground["features"]["street_words"]
    assert ground["features"]["street_words_excluded"] == {"sheet_text": ["CIKMAZ SOKAK"]}


def test_stage_a_street_on_the_ground_plan_alone_does_not_demote_it(tmp_path):
    # the second defence: the street word counts (it is on one region), but the plan looks like the sheet's plans
    res, regions = _stage(tmp_path, street_on=("ground",))
    ground = next(r for r in _by_title(regions, CAPTION) if r["class"] != "schedule")
    assert ground["features"]["street_words"] is True
    assert ground["class"] == "floor_plan" and ground["use"] == "read" and ground["level"]["id"] == "L0"
    assert ground["features"]["repeated_title"]["decided"] == "plan_kept"
    assert any("stays a plan" in w and ground["id"] in w for w in res.doc["warnings"])


def test_stage_real07_the_key_drawing_is_the_site_plan_and_the_section_stays(tmp_path):
    res, regions = _stage(tmp_path, table=False, key_drawing=True)
    key = next(r for r in regions.values() if r["features"].get("north_arrow"))
    assert key["class"] == "site_plan" and key["class_method"] == "geometry" and key["use"] == "exterior"
    assert key["features"]["repeated_title"]["decided"] == "site_plan"
    sections = [r for r in regions.values() if r["class"] == "section"]
    assert len(sections) == 1 and sections[0]["title"]["text"] == "B-B KESİTİ" and sections[0]["use"] == "heights"
    assert any("site plan" in w and key["id"] in w for w in res.doc["warnings"])


def test_the_report_lists_the_schedule_with_its_caption(tmp_path):
    res, regions = _stage(tmp_path)
    path = RP.write_report(res.doc, tmp_path / "report.md", [])
    text = path.read_text(encoding="utf-8")
    assert "Schedules (tables of areas under a plan title; never a level)" in text
    table = next(r for r in regions.values() if r["class"] == "schedule")
    assert f"| {table['id']} | {CAPTION} | 8 |" in text


def test_the_sheets_json_with_a_schedule_validates(tmp_path):
    res, _ = _stage(tmp_path)
    assert SH.validation_errors(res.doc) == []


# ------------------------------------------------------------------------------------- the real16 and real14 cases
def test_a_north_arrow_on_a_plan_is_no_site_evidence():
    # real14: every plan carries a north arrow; a drawing with rooms is no site plan for it
    assert CL.site_evidence({"north_arrow": True, "room_labels": 15}, "floor_plan") == []
    assert CL.site_evidence({"north_arrow": True, "room_labels": 0}, "floor_plan") == ["north_arrow"]
    # ... and the arrow counts on a plan-titled region only (a section's grid letter 'N', a roof plan's arrow)
    assert CL.site_evidence({"north_arrow": True, "room_labels": 0}, "section") == []
    assert CL.site_evidence({"north_arrow": True, "room_labels": 0}, "roof_plan") == []
    assert CL.site_evidence({"north_arrow": True, "room_labels": 0}) == []
    assert CL.site_evidence({"street_words": True, "site_words": True, "north_arrow": True, "room_labels": 40},
                            "floor_plan") == ["site_words", "street_words"]
    assert CL.site_evidence({"street_words": True}, "section") == ["street_words"]
    sheet, regs = _sheet_of_plans()
    terrace = [_region(sheet, f"r{k}", (k * 2200, 4000, k * 2200 + 2100, 7000), title="(+24.00) TERAS KAT PLANI",
                       features={"room_labels": 15, "wall_test": "x", "door_swings": 0, "wall_pairs": 221,
                                 "north_arrow": True}) for k in (1, 2)]
    out = CL.repeated_titles(regs + terrace)
    assert out["site_plans"] == [] and all(r.cls == "floor_plan" for r in terrace)


def test_real16_two_big_regions_under_a_repeated_title_stay_plans_but_do_not_become_the_levels_base():
    # 'NORMAL KAT: 401,50 M2' stands on two clusters of several drawings (117 and 59 room labels, boxes 178 x 42 and
    # 21 x 94 m); the street words are the title block's (sheet text). The old rule made them site plans by accident.
    sheet, regs = _sheet_of_plans()
    big = [_region(sheet, rid, box, title="NORMAL KAT: 401,50 M2",
                   features=dict(PLAN, room_labels=117, wall_pairs=110, door_swings=77))
           for rid, box in (("r4", (0, 4000, 17800, 8200)), ("r5", (0, 9000, 2090, 18400)))]
    real = _region(sheet, "r6", (6600, 0, 8300, 3200), title="NORMAL KAT: 395,00 M2", features=dict(PLAN))
    out = CL.repeated_titles(regs + big + [real])
    assert out["site_plans"] == [] and all(r.cls == "floor_plan" and r.class_method == "title" for r in big)
    assert all(r.features["plan_like"] is False for r in big) and "plan_like" not in real.features
    ids, text, resolution = out["conflicts"][0]
    assert ids == ["r4", "r5"] and "none of them looks like the sheet's other plans" in text
    # the level's base: the plan with its own title first, however the reading order runs
    assert sorted(big + [real], key=VR._rank)[0] is real


def test_two_walls_at_one_distance_from_a_stacked_lift_door_do_not_crash_the_landing_door_rule():
    # real26 L0 (read for the first time once its plan was no site plan): two walls of one distance from the door above
    # made ``sorted`` compare two dicts (TypeError in ``twins._stacked_landing_door``)
    from wenart.ingest import twins as TW

    def room(rid, level, poly, rtype, label):
        return {"id": rid, "level_id": level, "polygon": poly, "room_type": rtype, "label": label}

    below = room("s0", "L0", [(0, 0), (2, 0), (2, 2), (0, 2)], "shaft", "ASANSÖR")
    above = room("s1", "L1", [(0, 0), (2, 0), (2, 2), (0, 2)], "shaft", "ASANSÖR")
    hall = room("h0", "L0", [(-3, 0), (-0.3, 0), (-0.3, 2), (-3, 2)], "hall", "HOL")
    wall = {"start": [-0.1, 0.5], "end": [-0.1, 1.5], "level_id": "L0", "thickness": 0.2}
    walls = [dict(wall, id="w_a"), dict(wall, id="w_b")]                       # a duplicated wall: equal distances
    door = {"id": "d_up", "type": "door", "level_id": "L1", "center": [-0.1, 1.0], "lift_door": True, "width": 0.9}
    openings, merged, review = [door], [], []
    notes = TW._stacked_landing_door(below, [below, above], [below, above, hall], openings, walls, merged, review)
    assert notes and any(o.get("landing_stacked") for o in openings)
    assert next(o for o in openings if o.get("landing_stacked"))["wall_id"] == "w_a"        # the tie breaks by id


def test_real16_the_plan_like_false_drawings_of_another_size_are_not_used_when_no_adjacent_level_matches(monkeypatch):
    from types import SimpleNamespace

    sizes = {"r2": (20.84, 26.55), "r10": (20.92, 26.35), "r12": (16.95, 31.73), "r18": (54.8, 35.1)}
    monkeypatch.setattr(VR, "footprint", lambda r: sizes[r.id])

    def plan(rid, order, plan_like=None):
        return SimpleNamespace(id=rid, file="x.dxf", use="read", level={"id": f"L{order}", "order": order},
                               features={} if plan_like is None else {"plan_like": plan_like}, conflicts=[],
                               ignored_reason=None)

    r2, r10, r12, r18 = plan("r2", 1, False), plan("r10", 1, False), plan("r12", 1), plan("r18", 0)
    conflicts, warnings = [], []

    def conflict(kind, ids, text, resolution):
        conflicts.append((kind, ids))
        return f"sc_{len(conflicts)}"

    level = sorted([r2, r10, r12], key=VR._rank)
    assert level[0] is r12                                    # the plan with no verdict against it is the base
    kept = VR._matching(1, level, {0: [r18], 1: level}, conflict, warnings)
    assert kept == [r12] and r2.use == r10.use == "ignored" and r12.use == "read"
    assert conflicts == [("outline_mismatch", ["r12", "r2", "r10"])] and "repeated title" in warnings[-1]
    assert "repeated title" in r2.ignored_reason
    # the same level with no plan_like verdict keeps its three drawings (the rule of 23 Oct 2026 alone)
    for r in (r2, r10):
        r.use, r.features = "read", {}
    again = VR._matching(1, [r2, r10, r12], {0: [r18], 1: [r2, r10, r12]}, conflict, [])
    assert again == [r2, r10, r12] and r2.use == "read"


def test_a_drawing_drawn_twice_is_no_repeated_title_conflict():
    # real14's terrace plan and synthetic-43's: two regions of one size under one title are copies, which ``variants``
    # judges; they are not "different drawings under one title"
    sheet, regs = _sheet_of_plans()
    twins = [_region(sheet, f"r{k}", (k * 2200, 4000, k * 2200 + 560, 4330), title="TERAS KATI PLANI",
                     features={"room_labels": 3, "wall_test": "x", "door_swings": 1, "wall_pairs": 36})
             for k in (4, 5)]
    out = CL.repeated_titles(regs + twins)
    assert out["conflicts"] == [] and all("plan_like" not in r.features for r in twins)
    # ... while two sizes under one title are judged
    twins[1].geometry_box = twins[1].box = (twins[1].box[0], 4000, twins[1].box[0] + 5000, 4330)
    assert CL.repeated_titles(regs + twins)["conflicts"]


def test_the_site_plan_demoted_by_a_repeated_title_is_named_in_the_conflict_of_the_plan_left():
    # real11: 'ÇATI KAT PLANI' stands on a real attic plan and on a drawing with street words and a north arrow
    sheet, regs = _sheet_of_plans()
    attic = _region(sheet, "r4", (0, 4000, 3220, 6680), title="CATI KAT PLANI 1/50", features=dict(PLAN, wall_pairs=444))
    site = _region(sheet, "r5", (4000, 4000, 6460, 6420), title="CATI KAT PLANI 1/50",
                   features={"room_labels": 1, "wall_pairs": 221, "street_words": True, "north_arrow": True})
    out = CL.repeated_titles(regs + [attic, site])
    assert out["site_plans"] == [site] and attic.cls == "floor_plan"
    ids, text, _ = out["conflicts"][0]
    assert ids == ["r4", "r5"] and "r5 the site plan" in text


def test_with_no_sibling_plan_to_compare_nothing_is_judged():
    # real14: every plan title is repeated (the set drawn twice): no verdict, no conflict, no rank change
    sheet = _sheet()
    twins = [_region(sheet, f"r{k}", (k * 2200, 0, k * 2200 + 2100, 3000), title="1. KAT PLANI", features=dict(PLAN))
             for k in (1, 2)]
    out = CL.repeated_titles(twins)
    assert out["conflicts"] == [] and out["site_plans"] == [] and out["kept"] == []
    assert all("plan_like" not in r.features and "repeated_title" not in r.features for r in twins)   # copies: not judged here


# ------------------------------------------------------------------------- review of 7 Dec 2026 (fixes 1 to 4)
def test_twin_sections_and_twin_roof_plans_are_no_site_plans():
    # two same-size 'A-A KESITI' sections (slab bands, a grid letter 'N', no rooms) and two same-size 'CATI PLANI' roof
    # plans (a north arrow) on a sheet of three plans: copies, judged by ``variants``, never site plans
    sheet, regs = _sheet_of_plans()
    sec = [_region(sheet, f"r{k}", (k * 2200, 4000, k * 2200 + 2000, 6000), title="A-A KESITI", cls="section",
                   features={"slab_bands": 3, "north_arrow": True, "room_labels": 0, "wall_pairs": 20}) for k in (1, 2)]
    roof = [_region(sheet, f"r{k}", (k * 2200, 7000, k * 2200 + 2000, 9000), title="CATI PLANI", cls="roof_plan",
                    features={"north_arrow": True, "room_labels": 0, "wall_pairs": 8}) for k in (1, 2)]
    out = CL.repeated_titles(regs + sec + roof)
    assert out["site_plans"] == [] and out["conflicts"] == []
    assert [r.cls for r in sec + roof] == ["section", "section", "roof_plan", "roof_plan"]
    assert all("repeated_title" not in r.features for r in sec + roof)


def test_different_sections_under_one_title_with_only_a_north_arrow_are_no_site_plans():
    # not copies (two sizes): the grid letter 'N' of a section is no site evidence
    sheet, regs = _sheet_of_plans()
    sec = [_region(sheet, "r4", (0, 4000, 2000, 6000), title="A-A KESITI", cls="section",
                   features={"slab_bands": 3, "north_arrow": True, "room_labels": 0, "wall_pairs": 20}),
           _region(sheet, "r5", (3000, 4000, 4400, 6000), title="A-A KESITI", cls="section",
                   features={"slab_bands": 3, "north_arrow": True, "room_labels": 0, "wall_pairs": 20})]
    out = CL.repeated_titles(regs + sec)
    assert out["site_plans"] == [] and all(r.cls == "section" for r in sec)


def test_a_plan_titled_drawing_with_a_north_arrow_and_no_rooms_is_still_the_site_plan():
    sheet, regs = _sheet_of_plans()
    site = _region(sheet, "r4", (0, 4000, 9000, 8000), title=CAPTION,
                   features={"north_arrow": True, "room_labels": 0, "wall_pairs": 3})
    real = _region(sheet, "r5", (0, 9000, 2100, 12000), title=CAPTION, features=dict(PLAN))
    out = CL.repeated_titles(regs + [site, real])
    assert out["site_plans"] == [site] and real.cls == "floor_plan"


def test_a_plan_where_both_detectors_fail_is_no_schedule():
    # a plan-sized region (the size of the sheet's plans): wall test None, no door swing, 8 area texts, 6 room labels
    # (one room name not recognised), 100 wall pairs: a plan whose detectors failed keeps its level (synthetic-07, real13)
    sheet, regs = _sheet_of_plans()
    odd = _region(sheet, "r4", (0, 4000, 2100, 7000), title="3. KAT PLANI",
                  features={"room_labels": 6, "area_labels": 8, "wall_test": None, "door_swings": 0, "wall_pairs": 100})
    assert CL._schedule_shape(odd) is not None             # the shape of a table of areas ...
    assert CL.schedule_reason(odd, regs + [odd]) is None   # ... but the size and the walls of a plan
    out = CL.repeated_titles(regs + [odd])
    assert out["schedules"] == [] and odd.cls == "floor_plan"
    # another size but walls like the sheet's plans (>= a third of their median): a plan too
    wide = _region(sheet, "r5", (0, 8000, 9000, 11000), title="4. KAT PLANI",
                   features={"room_labels": 6, "area_labels": 8, "wall_test": None, "door_swings": 0, "wall_pairs": 60})
    assert CL.schedule_reason(wide, regs + [wide]) is None
    # another size and few walls: the table of areas
    table = _region(sheet, "r6", (0, 8000, 12000, 11000), title="5. KAT PLANI",
                    features={"room_labels": 6, "area_labels": 8, "wall_test": None, "door_swings": 0, "wall_pairs": 15})
    assert "15 wall pairs against 100" in CL.schedule_reason(table, regs + [table])
    # no sibling plan: wall pairs per 100 m2 of the box decide (2 per 100 m2)
    lone_plan = _region(_sheet(), "r1", (0, 0, 2100, 3000), title="1. KAT PLANI",
                        features={"room_labels": 3, "area_labels": 8, "wall_test": None, "door_swings": 0,
                                  "wall_pairs": 20})
    assert CL.schedule_reason(lone_plan, [lone_plan]) is None            # 630 m2: 20 >= 12.6
    lone_table = _region(_sheet(), "r1", (0, 0, 12000, 4000), title="1. KAT PLANI",
                         features={"room_labels": 3, "area_labels": 8, "wall_test": None, "door_swings": 0,
                                   "wall_pairs": 15})
    assert CL.schedule_reason(lone_table, [lone_table]) is not None      # 4800 m2: 15 < 96


def test_the_reference_filter_moves_away_from_a_base_with_few_walls_and_says_so():
    sheet = _sheet()
    table = _region(sheet, "r1", (0, 0, 100, 100), features={"room_labels": 33, "wall_test": None, "wall_pairs": 15})
    plan1 = _region(sheet, "r2", (0, 0, 100, 100), features={"wall_test": None, "wall_pairs": 130})
    plan2 = _region(sheet, "r3", (0, 0, 100, 100), features={"wall_test": None, "wall_pairs": 120})
    levels = [{"order": 0, "base_region": "r1"}, {"order": 1, "base_region": "r2"}, {"order": 2, "base_region": "r3"}]
    warnings: list = []
    assert SH._reference([table, plan1, plan2], levels, warnings) is plan1      # 15 pairs < a third of 120
    assert len(warnings) == 1 and "not the ground-floor base r1" in warnings[0]
    # a ground floor with walls is kept, no warning
    table.features["wall_test"] = "x"
    warnings.clear()
    assert SH._reference([table, plan1, plan2], levels, warnings) is table and warnings == []
    # no base shows walls: the old choice, with a warning
    bare = [_region(sheet, f"r{k}", (0, 0, 100, 100), features={"wall_test": None, "wall_pairs": 0}) for k in (1, 2)]
    warnings.clear()
    assert SH._reference(bare, levels[:2], warnings) is bare[0] and "no level base shows walls" in warnings[0]
