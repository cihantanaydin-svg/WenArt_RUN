"""Structure round S13 (17 Dec 2026): the shape a section or an elevation draws against the built model (RC19).

A synthetic DXF elevation (``wenart.synthetic.elevation``) of 4 storeys, a parapet, two balconies; a building JSON that misses the
parapet and one balcony and has a wrong storey height: the findings name each delta. A matching building gives none. A region
with no title but storey lines is an elevation. real13: the check runs on its stored reading's drawing (skipped without the DWG
converter).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from wenart.reading_check import elevation as EL
from wenart.schema import contracts as K
from wenart.sheets import elevation_shape as ES
from wenart.synthetic import elevation as SE

ROOT = Path(__file__).resolve().parents[1]
SPEC = {"floors": [0.0, 3.0, 6.0, 9.0], "top": 12.0, "parapet": 1.0, "balconies": [(1, 0.5, 3.0), (2, 8.5, 3.0)], "slab_overhang": 0.0}


def _region(tmp_path, spec=None, name="e.dxf", cls="elevation"):
    path = SE.draw_elevation(tmp_path / name, dict(SPEC, **(spec or {})))
    return ES.region_from_dxf(path, name, cls=cls)


def _building(floors=(0.0, 3.0, 6.0, 9.0), parapet=True, balconies=2, windows=True) -> dict:
    levels = [{"id": f"L{i}", "order": i, "elevation": z, "ceiling_height": 3.0} for i, z in enumerate(floors)]
    walls, openings = [], []
    for lv in levels:
        for k, (a, b) in enumerate((((0, 0), (12, 0)), ((12, 0), (12, 8)), ((12, 8), (0, 8)), ((0, 8), (0, 0)))):
            walls.append({"id": f"w_{lv['id']}_{k}", "level_id": lv["id"], "start": list(a), "end": list(b), "thickness": 0.25,
                          "height": 2.8, "exterior": True})
        if windows:
            for j, x in enumerate((2.1, 5.6, 9.1)):
                openings.append({"id": f"win_{lv['id']}_{j}", "type": "window", "level_id": lv["id"], "wall_id": f"w_{lv['id']}_0",
                                 "center": [x, 0.0], "width": 1.2, "height": 1.2, "sill_height": 0.9})
    top = levels[-1]["id"]
    if parapet:
        for k in range(4):
            walls.append({"id": f"w_par_{k}", "level_id": top, "start": [0, 0], "end": [12, 0], "thickness": 0.2, "height": 1.0,
                          "exterior": True, "parapet": True})
    spaces = []
    for n, (lid, x0) in enumerate((("L1", 0.5), ("L2", 8.5))[:balconies]):
        spaces.append({"id": f"os_{n}", "kind": "balcony", "level_id": lid,
                       "polygon": [[x0, -1.2], [x0 + 3.0, -1.2], [x0 + 3.0, 0.0], [x0, 0.0]]})
    return {"levels": levels, "walls": walls, "openings": openings, "slabs": [], "site": {"outdoor_spaces": spaces}, "roof": None}


def _record(tmp_path, spec=None):
    recs = ES.read_region(_region(tmp_path, spec))
    assert len(recs) == 1
    return recs[0]


def test_the_elevation_params_are_the_defaults_block():
    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["elevation"]
    both = dict(ES.BUILTIN, **EL.BUILTIN)
    assert block == both
    assert ES.params()["storey_line_share"] == block["storey_line_share"]


def test_the_reader_finds_the_drawn_shape(tmp_path):
    rec = _record(tmp_path)
    assert rec["side"] == "south" and rec["scale"] == 50 and rec["body"]["width_m"] == 12.0
    assert [s["z"] for s in rec["storey_lines"] if s["id"] in rec["floors"]] == [0.0, 3.0, 6.0, 9.0, 12.0][:4] or \
        [s["z"] for s in rec["storey_lines"]][:4] == [0.0, 3.0, 6.0, 9.0]
    assert rec["ground"]["z"] == 0.0
    assert rec["roof"]["type"] == "flat" and rec["parapet"]["height_m"] == 1.0 and rec["top_z"] == 13.0
    assert sorted((b["storey_z"], b["x0"], b["width_m"]) for b in rec["balconies"]) == [(3.0, 0.5, 3.0), (6.0, 8.5, 3.0)]
    assert len(rec["openings"]) == 12 and all(o["kind"] == "window" for o in rec["openings"])
    assert K.check_drawn_elevation(rec) == []


def test_a_pitched_roof_is_read_with_its_eaves_and_ridge(tmp_path):
    rec = _record(tmp_path, {"parapet": 0.0, "roof": "pitched", "ridge": 15.0, "balconies": []})
    assert rec["roof"]["type"] == "pitched" and rec["roof"]["eaves_z"] == 12.0 and rec["roof"]["ridge_z"] == 15.0
    assert rec["parapet"] is None


def test_the_findings_name_every_delta(tmp_path):
    rec = _record(tmp_path)
    bad = _building(floors=(0.0, 3.0, 6.0, 8.4), parapet=False, balconies=1)
    found, _ = EL.findings(tmp_path, bad, {}, records=[rec])
    by = {(f["kind"], f.get("level_id")): f for f in found}
    sh = by[("storey_height", "L3")]
    assert sh["severity"] == "major" and sh["drawn"] == 9.0 and sh["built"] == 8.4 and abs(sh["delta"] - 0.6) < 1e-6
    par = by[("parapet", None)]
    assert par["drawn"] == 1.0 and par["built"] == 0.0 and par["severity"] == "major"
    bal = by[("balcony", "L2")]
    assert bal["drawn"] == 1 and bal["built"] == 0 and bal["delta"] == 1 and bal["severity"] == "major"
    assert ("total_height", None) in by
    assert all(f["facade"] == "south" and f["region"] == "r1" and f["claim"] == "elevation_shape" for f in found if f["kind"] != "datum")
    assert K.check_shape_findings(found) == []
    assert K.check_shape_deltas(EL.shape_deltas(found)) == []
    assert {d["kind"] for d in EL.shape_deltas(found)} >= {"parapet", "balcony"}


def test_a_matching_building_gives_no_finding(tmp_path):
    rec = _record(tmp_path)
    found, _ = EL.findings(tmp_path, _building(), {}, records=[rec])
    assert [f for f in found if f["severity"] != "info"] == [], [f["message"] for f in found]


def test_no_elevation_is_one_info_line(tmp_path):
    found, recs = EL.findings(tmp_path, _building(), {"regions": []}, records=[])
    assert recs == [] and len(found) == 1 and found[0]["kind"] == "elevation_missing" and found[0]["severity"] == "info"
    assert "plans only" in found[0]["message"]


def test_a_region_with_no_title_but_storey_lines_is_an_elevation(tmp_path):
    reg = _region(tmp_path, {"title_text": False}, name="u.dxf", cls="other")
    c = ES.classify_region(reg.ents, reg.texts, reg.metres_per_unit, 0)
    assert c is not None and c["class"] == "elevation" and len(c["reasons"]) == 4
    recs = ES.read_region(reg)
    assert len(recs) == 1 and recs[0]["inferred_class"] is True and recs[0]["side"] is None
    assert ES.classify_region(reg.ents, reg.texts, reg.metres_per_unit, 3) is None        # room labels: a plan
    plain = _region(tmp_path, {"title_text": False, "marks": False}, name="v.dxf", cls="other")
    assert ES.classify_region(plain.ents, plain.texts, plain.metres_per_unit, 0) is None   # no level marks, no frame


def test_the_storey_pitch_is_the_drawn_floors_median(tmp_path):
    rec = _record(tmp_path)
    got = EL.storey_pitch([rec])
    assert got["pitch_m"] == 3.0 and got["floors"] >= 4 and got["evidence"]
    assert EL.storey_pitch([]) is None


def test_the_contract_refuses_a_broken_record(tmp_path):
    rec = _record(tmp_path)
    bad = json.loads(json.dumps(rec))
    bad["floors"].append("nope")
    bad["roof"] = {"type": "curved", "eaves_z": 5.0, "ridge_z": 4.0}
    bad["body"]["width_m"] = 0
    probs = K.check_drawn_elevation(bad)
    assert any("no storey line" in p for p in probs) and any("above ridge_z" in p for p in probs) and any("body.width_m" in p for p in probs)


@pytest.mark.skipif(not (ROOT / "results" / "readings" / "real13.sheets.json.gz").is_file(), reason="no stored reading")
def test_real13_north_facade_is_read_from_the_stored_reading(tmp_path):
    import gzip

    from wenart.ingest import dwg
    dwg_path = ROOT / "projects" / "real13" / "real13.dwg"
    if not dwg_path.is_file() or not dwg.available_converters():
        pytest.skip("no DWG or no converter")
    sheets = json.loads(gzip.open(ROOT / "results" / "readings" / "real13.sheets.json.gz").read())
    building = json.loads(gzip.open(ROOT / "results" / "readings" / "real13.json.gz").read())
    out = tmp_path / "real13"
    (out / "converted").mkdir(parents=True)
    dxf, _ = dwg.dwg_to_dxf(dwg_path, out / "converted")
    assert Path(dxf).is_file()
    (out / "sheets.json").write_text(json.dumps(sheets), encoding="utf-8")
    (out / "building.json").write_text(json.dumps(building), encoding="utf-8")
    notes: list = []
    found, recs = EL.findings(out, building, sheets, notes)
    sides = {r["side"]: r for r in recs}
    assert {"north", "south", "east", "west"} <= set(sides), (sorted(sides), notes)
    north = sides["north"]
    assert north["roof"]["type"] == "curved" and abs(north["roof"]["eaves_z"] - 13.3) < 0.05 and abs(north["roof"]["ridge_z"] - 16.05) < 0.2
    assert [s["z"] for s in north["storey_lines"] if s["id"] in north["floors"]][-4:] == [5.2, 7.9, 10.6, 13.3]
    assert any(f["facade"] == "north" for f in found if f.get("facade"))


def test_floors_the_heights_assume_take_the_elevations_storey_pitch(tmp_path):
    from wenart.sheets import heights as HT

    reg = _region(tmp_path, {"floors": [0.0, 3.2, 6.4, 9.6], "top": 12.8, "balconies": [], "parapet": 0.0})
    ep = ES.pitch_from_regions([reg])
    assert ep["pitch_m"] == 3.2 and ep["rule"] == ES.RULE_PITCH and ep["floors"] >= 4
    levels = [{"id": f"L{i}", "order": i, "kind": "floor"} for i in range(4)]
    out, _ = HT.heights(None, levels, None, {}, "x.dxf", lambda *a, **k: "c1")
    assert all(e["floor_z"]["method"] == "assumed" and e["floor_z"]["value"] in (0.0, 3.0, 6.0, 9.0) for e in out["levels"])
    lines = HT.apply_pitch(out, levels, ep["pitch_m"], 0.20, "x.dxf", "the drawn elevation", rule=ES.RULE_PITCH, evidence=ep["evidence"])
    assert lines and [e["floor_z"]["value"] for e in out["levels"]] == [0.0, 3.2, 6.4, 9.6]
    fz = out["levels"][2]["floor_z"]
    assert fz["method"] == "derived" and fz["evidence"][0]["rule"] == ES.RULE_PITCH and len(fz["evidence"]) > 1
    # no elevation, no pitch: the floors keep the assumed height
    plain = ES.pitch_from_regions([])
    assert plain is None


def test_the_sheets_stage_calls_the_elevation_pitch_before_it_assumes():
    src = (ROOT / "wenart" / "sheets" / "__init__.py").read_text(encoding="utf-8")
    assert "ESH.pitch_from_regions" in src and src.index("ESH.pitch_from_regions") > src.index("HT.apply_pitch(")


def test_a_level_placed_by_the_elevation_is_marked_inferred_with_the_rule():
    from wenart.sheets import to_building as TB

    assert ES.RULE_PITCH in K.ELEVATION_INFERENCE_RULES
    assert ES.RULE_PITCH in (ROOT / "wenart" / "sheets" / "to_building.py").read_text(encoding="utf-8")
    assert TB is not None


# ------------------------------------------------------------------------------------------------ review D20 (R6, R1 site sheets)
def test_a_site_sheet_is_no_elevation(tmp_path):
    """real19's two ``other`` regions are a block-area diagram and a cadastral map: the table's words decide, the untitled-region classifier
    never takes them for an elevation even when they carry long lines; a facade title with level marks stays an elevation."""
    from wenart.sheets import titles as T

    class X:
        def __init__(self, t):
            self.text = t
    texts = [X("A BLOK 19581 OTURUM 172 M2 NORMAL 253 M2"), X("B BLOK 19582 OTURUM 206 M2 NORMAL 289 M2")]
    assert T.site_area_sheet(texts, 2, 2)
    assert T.site_area_sheet([X("KUZEY CEPHESI"), X("+3.00 KOTU")], 2, 2) is None
    reg = _region(tmp_path, {"title_text": False})
    c = ES.classify_region(reg.ents, reg.texts, reg.metres_per_unit, 0)
    assert c and c["class"] == "elevation"                         # the untitled elevation stays one ...
    import copy
    texts2 = copy.deepcopy(list(reg.texts))
    for t, new in zip(texts2, ("A BLOK 19581 OTURUM 172 M2 NORMAL 253 M2", "B BLOK 19582 OTURUM 206 M2 NORMAL 289 M2")):
        t.text = new
    c2 = ES.classify_region(reg.ents, texts2, reg.metres_per_unit, 0)
    assert c2 and c2["class"] == "site_plan"                       # ... and the block-area table beats the same lines
    reg.texts, reg.cls = texts2, "other"
    assert ES.read_region(reg) == []                               # an ``other`` region that is a site sheet reads no view


def test_the_cornice_band_is_read_from_the_drawing(tmp_path):
    """review D20 R6 (real13: a band about 1 m tall over the top storey, 0.6 m beyond the walls, bounded by a level mark): the band is read
    with its two heights and its projection; the comparison names it where the model has none."""
    rec = ES.read_region(ES.region_from_dxf(SE.draw_elevation(tmp_path / "b.dxf", dict(SPEC, parapet=0.0, cornice=(0.6, 1.0))), "b.dxf"))[0]
    assert rec["bands"], rec["silhouette"]
    b = rec["bands"][0]
    assert abs(b["z1"] - b["z0"] - 1.0) < 0.15 and max(b["left_m"], b["right_m"]) >= 0.5
    assert K.check_drawn_elevation(rec) == []
    found, _ = EL.findings(tmp_path, _building(parapet=False), {}, records=[rec])
    assert any(f["kind"] == "band" and f["severity"] == "major" for f in found), [f["message"] for f in found]


def test_a_drawn_zero_balconies_with_a_short_railing_line_there_is_not_sure(tmp_path):
    """Review S13 A1 (real13 east: a glass railing is drawn as a line shorter than a railing): the drawn count is 0, the model has one balcony, and
    railing-height lines of panel length stand at that storey: minor with the panels named, never major. M4: the check leaves its input records unchanged."""
    from wenart.sheets import elevation_shape as ESH

    rec = _record(tmp_path, {"balconies": []})
    assert rec["balconies"] == [] and "railing_panels" in rec
    rec = dict(rec, railing_panels=[])
    plain, _ = EL.findings(tmp_path, _building(balconies=1), {}, records=[rec])
    major = next(f for f in plain if f["kind"] == "balcony" and f["level_id"] == "L1")
    assert major["severity"] == "major" and "railing" not in major["message"]
    assert "datum_printed" not in rec                                       # review M4: the cached record is not mutated
    rec2 = dict(rec, railing_panels=[{"storey_z": 3.0, "x0": 0.5, "x1": 2.0, "width_m": 1.5, "ids": ["LINE:1"]}])
    found, out = EL.findings(tmp_path, _building(balconies=1), {}, records=[rec2])
    minor = next(f for f in found if f["kind"] == "balcony" and f["level_id"] == "L1")
    assert minor["severity"] == "minor" and "railing" in minor["message"] and "datum_printed" not in rec2 and out[0]["datum_printed"]
    assert K.check_shape_findings(found) == []
    # the panel finder: a line 1.5 m long at a railing's height over a storey line is a panel, a 3 m one is a railing, a 0.5 m one is nothing
    p = ESH.params()
    mk = lambda x0, x1, y: {"x0": x0, "x1": x1, "y": y, "ids": ["L"]}
    got = ESH.railing_panels([mk(1, 2.5, 4.0), mk(1, 4.0, 4.0), mk(1, 1.5, 4.0)], [3.0], 0.0, 20.0, 1.0, 0.0, p)
    assert [q["width_m"] for q in got] == [1.5] and p["railing_panel_min_m"] == 1.0
