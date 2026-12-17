"""Round S17 (17 Dec 2026, diagnosis D21 rows 26-2 / R2): a roof storey the drawings name is built, a roof the section draws
sloped is never read flat. One test per rule, each with the wrong case that must not fire."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from wenart.sheets import levels as LV
from wenart.sheets import titles as T


def _text(s, y, x=0.0, h=0.2):
    return SimpleNamespace(text=s, point=(x, y), height=h, id=f"T:{s}:{y}")


def _storeys(names_at, marks, extra=()):
    """A section in metres (1 unit = 1 m): level marks ``marks`` printed at their height, names at ``names_at``."""
    texts = [_text(f"{v:+.2f}", v + 0.1) for v in marks]
    texts += [_text(n, y) for n, y in names_at]
    texts += list(extra)
    return SimpleNamespace(texts=texts, strokes=lambda: [], id="r8")


STOREYS = [("ZEMİN KAT", 1.4), ("1.NORMAL KAT", 4.4), ("2.NORMAL KAT", 7.4), ("3.NORMAL KAT", 10.4)]
MARKS = (0.6, 4.02, 6.94, 9.86)


@pytest.mark.parametrize("text", ["ÇATI A. PİYESİ", "Ç.A.P.", "ÇATI ARASI PİYESİ", "ÇATI ARASI KATI"])
def test_roof_storey_name_in_every_written_form(text):
    lw = LV.level_of(text)
    assert lw is not None and lw.kind == "attic" and lw.order is None


def test_a_roof_space_or_a_room_is_no_roof_storey_name():
    # must not fire: 'ÇATI ARASI' alone is a roof space label, 'ÇATI A.' without the storey word names nothing
    assert LV.level_of("ÇATI ARASI") is None
    assert LV.level_of("ÇATI A.") is None


def test_section_names_the_roof_storey_at_its_floor_mark():
    got = LV.storey_elevations([_storeys(STOREYS + [("ÇATI A. PİYESİ", 13.9)], MARKS + (12.78, 14.46, 15.37))])
    assert got["top"] == 12.78 and got[3] == 9.86


@pytest.mark.parametrize("title", ["ÇATI KATI PLANI", "1. KAT PLANI", "ÇATI PLANI"])
def test_a_plan_title_in_the_section_region_is_no_storey_name(title):
    # real26's section region holds the attic plan's title near its foot: it named the top storey at +4.02
    assert T.is_plan_title(title) and LV.storey_name_of(title) is None
    got = LV.storey_elevations([_storeys(STOREYS, MARKS, [_text(title, 0.5, x=30.0)])])
    assert "top" not in got and got[3] == 9.86


def test_a_flats_own_attic_label_low_in_the_drawing_names_no_roof_storey():
    # a flat's 'Ç.A.P.' room label printed at the 1st storey (inside a plan) is no storey of the section: the roof storey's mark
    # stands at least a storey over the storey below's
    got = LV.storey_elevations([_storeys(STOREYS + [("3 NOLU DAİREYE AİT Ç.A.P.", 4.9)], MARKS)])
    assert "top" not in got
    both = LV.storey_elevations([_storeys(STOREYS + [("3 NOLU DAİREYE AİT Ç.A.P.", 4.9), ("ÇATI A. PİYESİ", 13.9)],
                                          MARKS + (12.78,))])
    assert both["top"] == 12.78


def test_a_mark_above_the_top_storey_with_no_name_is_no_storey():
    # a parapet or a tower mark: marks above the top storey, no name beside them
    got = LV.storey_elevations([_storeys(STOREYS, MARKS + (12.78, 15.37, 17.38))])
    assert "top" not in got


def test_storey_name_of_keeps_ordinary_names():
    for text, order in (("ZEMİN KAT", 0), ("2.NORMAL KAT", 2), ("BODRUM KAT", -1)):
        assert LV.storey_name_of(text).order == order


# ----------------------------------------------------------------------------------------------- the sloped top of a section
import math

import yaml

from wenart.ingest.generic.model import Stroke
from wenart.sheets import exterior as EX
from wenart.sheets import heights as HT
from wenart.sheets import roof_storey as RSY
from wenart.sheets import roof_top as RT
from wenart.sheets.model import Ent, Region, Sheet, Txt

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def _line(eid, a, b):
    st = Stroke(id=eid, kind="line", pts=[tuple(a), tuple(b)], layer="0")
    return Ent(id=eid, kind="LINE", layer="0", box=(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), strokes=[st])


def _txt(tid, text, x, y, h=0.2):
    w = max(len(text), 1) * h * 0.6
    return Txt(id=tid, text=text, box=(x - w / 2, y - h / 2, x + w / 2, y + h / 2), height=h)


def _section(roof=("gable",), ridge_mark=10.5, rid="r9", extra=(), names=()):
    """A section in metres: outer walls x 0 and 14, slab bands at 0, 3 and 6 m (0.2 thick), marks printed on both sides at
    each floor and at ``ridge_mark``; ``roof``: 'gable' (two 23.8 degree slopes from 6.2 to 9.5), 'tent' (two 2 m slopes: a stair
    flight's span), or nothing (a flat top)."""
    ents = [_line("wl", (0, 0), (0, 6.2)), _line("wr", (14, 0), (14, 6.2))]
    for k, y in enumerate((0.0, 3.0, 6.0)):
        ents += [_line(f"b{k}a", (-1.2, y), (15.2, y)), _line(f"b{k}b", (-1.2, y + 0.2), (15.2, y + 0.2))]
    if "gable" in roof:
        ents += [_line("r1", (-0.5, 6.2), (7, 9.5)), _line("r2", (7, 9.5), (14.5, 6.2))]
    if "tent" in roof:
        ents += [_line("r1", (4, 6.2), (6, 7.4)), _line("r2", (6, 7.4), (8, 6.2))]
    ents += list(extra)
    texts = [_txt(f"n{k}", n, 7.0, y) for k, (n, y) in enumerate(names)]
    marks = [0.2, 3.2, 6.2] + ([ridge_mark] if ridge_mark is not None else [])
    for k, v in enumerate(marks):
        for side, x in enumerate((-0.9, 14.9)):
            texts.append(_txt(f"m{k}{side}", f"{v:+.2f}", x, v + 0.15))
            ents.append(_line(f"ml{k}{side}", (x - 0.35, v), (x + 0.35, v)))
    reg = Region(id=rid, file="x.dxf", sheet=Sheet(id="s1", space="model", file="x.dxf", page=1), box=(-1.5, -1, 15.5, 12),
                 geometry_box=(-1.5, -1, 15.5, 12), ents=ents, texts=texts, metres_per_unit=1.0, cls="section", use="heights")
    reg._section = HT.read_section(reg, 1.0)
    return reg


def test_a_section_with_a_sloped_top_and_a_ridge_mark_reads_pitched():
    g = _section()._section
    got = RT.sloped_top(g)
    assert got is not None and abs(got["pitch_deg"] - 23.8) < 0.5 and got["run"]["span_m"] >= 7.0
    assert got["ridge_mark"]["value"] == 10.5 and got["ridge_mark"]["role"] == "ridge_candidate"
    assert got["eaves_mark"]["value"] == 6.2 and "pitched roof" in got["reason"]


@pytest.mark.parametrize("roof,ridge,why", [
    ((), 10.5, "slanted line"),                    # a flat top: nothing sloped over the top slab band
    (("tent",), 10.5, "run of one pitch"),         # a stair flight's short slopes
    (("gable",), None, None),                      # sloped but no mark over it: no ridge mark, no pitched roof
    (("gable",), 9.7, None),                       # a mark under the ridge margin is no ridge mark
])
def test_a_flat_top_a_stair_flight_or_a_section_without_a_ridge_mark_is_no_sloped_top(roof, ridge, why):
    g = _section(roof=roof, ridge_mark=ridge)._section
    assert RT.sloped_top(g) is None
    if why:
        assert why in RT.sloped_top_why(g)


@pytest.mark.parametrize("what,extra,ridge", [
    # review R2: a flat roof with a parapet, a lift overrun whose top mark is printed in both columns, and a 4 m sloped canopy off the wall
    ("parapet", [_line("p1", (0, 6.2), (0, 7.0)), _line("p2", (0, 7.0), (14, 7.0)), _line("p3", (14, 7.0), (14, 6.2))], 9.0),
    ("overrun", [_line("o1", (6, 6.2), (6, 9.0)), _line("o2", (6, 9.0), (8, 9.0)), _line("o3", (8, 9.0), (8, 6.2))], 9.0),
    ("canopy", [_line("c1", (2.4, 6.2), (4.4, 7.0)), _line("c2", (4.4, 7.0), (6.4, 7.8)),
                _line("o1", (11, 6.2), (11, 9.0)), _line("o2", (11, 9.0), (13, 9.0)), _line("o3", (13, 9.0), (13, 6.2))], 9.0),
])
def test_a_parapet_a_lift_overrun_or_a_canopy_on_a_flat_roof_is_no_sloped_top(what, extra, ridge):
    g = _section(roof=(), ridge_mark=ridge, extra=extra)._section
    assert RT.sloped_top(g) is None, what
    if what == "canopy":
        assert g.roof_lines >= 2 and "outer wall" in RT.sloped_top_why(g)


def test_the_wall_threshold_is_read_from_the_yaml(tmp_path, monkeypatch):
    import wenart.brief as brief

    canopy = [_line("c1", (2.4, 6.2), (4.4, 7.0)), _line("c2", (4.4, 7.0), (6.4, 7.8)), _line("o1", (11, 6.2), (11, 9.0)),
              _line("o2", (11, 9.0), (13, 9.0)), _line("o3", (13, 9.0), (13, 6.2))]
    g = _section(roof=(), ridge_mark=9.0, extra=canopy)._section
    assert RT.params()["roof_top_run_wall_m"] == 0.6 and RT.sloped_top(g) is None          # 2.4 m off the wall, no roof storey named
    custom = tmp_path / "defaults.yaml"
    custom.write_text("roof:\n  roof_top_run_wall_m: 2.5\n", encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", custom)
    assert RT.params()["roof_top_run_wall_m"] == 2.5 and RT.sloped_top(g) is not None


def test_a_run_away_from_the_wall_counts_only_at_the_floor_mark_of_a_named_roof_storey():
    # real26: the roof starts 2.1 m inside the wall at the mark of 'ÇATI A. PİYESİ'; a canopy on a flat roof has no such name
    canopy = [_line("c1", (2.4, 6.2), (4.4, 7.0)), _line("c2", (4.4, 7.0), (6.4, 7.8)), _line("o1", (11, 6.2), (11, 9.0)),
              _line("o2", (11, 9.0), (13, 9.0)), _line("o3", (13, 9.0), (13, 6.2))]
    named = _section(roof=(), ridge_mark=9.0, extra=canopy, names=[("ÇATI A. PİYESİ", 6.45)])._section
    assert RT.sloped_top(named) is not None
    for text, y in (("ÇATI A. PİYESİ", 3.45), ("ÇATI KATI PLANI", 6.45), ("TERAS KATI", 6.45)):     # a name at another mark, a plan title, a terrace
        assert RT.sloped_top(_section(roof=(), ridge_mark=9.0, extra=canopy, names=[(text, y)])._section) is None, text


def test_flat_is_read_only_from_a_flat_section_top_another_section_that_slopes_gives_pitched():
    flat = _section(roof=(), rid="r8")
    sloped = _section(rid="r9")
    assert EX.roof_from_section(flat._section) == ("flat", [])
    got = EX.sloped_top_of([flat, sloped], flat._section)
    assert got is not None and got["region_id"] == "r9"
    # the wrong case: every section flat (or no mark over the slope) stays flat
    assert EX.sloped_top_of([flat, _section(roof=(), rid="r10")], flat._section) is None
    assert EX.sloped_top_of([flat, _section(ridge_mark=None, rid="r11")], flat._section) is None
    roof = {"type": "hip", "type_source": "section", "assumed": []}
    EX.roof_from_sloped_top(roof, got, {"datum": {"relative": 0.2}}, [])
    assert roof["inferred"] is True and roof["inference"]["rule"] == "sloped_section_top"
    assert roof["eaves_height"]["value"] == 6.0 and roof["ridge_height"]["value"] == 10.3
    assert roof["eaves_height"]["evidence"][0]["rule"] == "section_roof_mark" and roof["roof_top"]["marks_above"]
    from wenart.schema import contracts as CT
    assert CT.check_roof_decision(roof) == []


def test_exterior_reads_pitched_not_flat_when_the_heights_section_draws_no_roof():
    flat, sloped = _section(roof=(), rid="r8"), _section(rid="r9")
    warnings: list = []
    out = EX.exterior(None, flat._section, [], [], None, lambda *a, **k: "c", warnings,
                      heights={"datum": {"relative": 0.2, "value": 0.2}}, sections=[flat, sloped])
    assert out["roof"]["type"] == "hip" and out["roof"]["type_source"] == "section" and out["roof"]["inferred"] is True
    assert out["roof"]["ridge_height"]["value"] == 10.3
    # the pitch of one cut is a record, not the roof's pitch: the builder keeps the drawn eaves and ridge and derives the pitch over its outline
    assert not out["roof"].get("pitches_deg") and out["roof"]["section_pitch_deg"]["value"] > 20
    flat_only = EX.exterior(None, flat._section, [], [], None, lambda *a, **k: "c", [], heights={}, sections=[flat])
    assert flat_only["roof"]["type"] == "flat"


# ------------------------------------------------------------------------------------- thresholds: yaml pinned and read
def test_the_thresholds_are_pinned_to_the_yaml():
    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["roof"]
    for mod in (RT.ROOF_TOP_BUILTIN, RSY.ROOF_STOREY_BUILTIN):
        for key, value in mod.items():
            assert block[key] == value, key


def test_the_code_reads_the_yaml_value(tmp_path, monkeypatch):
    import wenart.brief as brief

    g = _section()._section
    assert RT.sloped_top(g) is not None and RT.params()["roof_top_run_min_m"] == 3.0
    custom = tmp_path / "defaults.yaml"
    custom.write_text("roof:\n  roof_top_run_min_m: 9.0\n  roof_storey_min_rise_m: 4.0\n", encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", custom)
    assert RT.params()["roof_top_run_min_m"] == 9.0 and RT.sloped_top(g) is None          # the 7.5 m run is too short now
    detail = {"top": {"region_id": "r9", "text": "ÇATI A. PİYESİ", "entity": "T1", "mark": 12.78, "on_line": True, "repeated": True}}
    rec = RSY.read(detail, {0: 0.6, 3: 9.86, "top": 12.78}, {}, [{"id": "L3", "order": 3, "kind": "floor"}], [], "x.dwg")
    assert rec["status"] == "rejected" and "needs at least 4.00" in rec["reason"]


# --------------------------------------------------------------------------------------------------- the roof storey record
LEVELS = [{"id": "L0", "order": 0, "kind": "floor"}, {"id": "L3", "order": 3, "kind": "floor"}]
EL = {0: 0.6, 3: 9.86, "top": 12.78}


def _detail(**kw):
    top = {"region_id": "r9", "text": "ÇATI A. PİYESİ", "entity": "MTEXT:1", "mark": 12.78, "on_line": True, "repeated": True}
    top.update(kw)
    return {"top": top}


def test_a_named_roof_storey_on_a_floor_line_is_inferred_with_its_floor_and_rise():
    from wenart.schema import contracts as CT

    rec = RSY.read(_detail(), EL, {}, LEVELS, [], "real26.dwg")
    assert rec["status"] == "inferred" and rec["level_id"] == "L4" and rec["order"] == 4 and rec["below_level_id"] == "L3"
    assert rec["floor_z"] == 12.18 and rec["rise_m"] == 2.92 and rec["label"] == "Çatı Arası Piyesi"
    assert {e["rule"] for e in rec["evidence"]} == {"roof_storey_name", "roof_storey_floor_mark"}
    assert CT.check_roof_storey(rec) == []


def test_a_drawn_terrace_level_under_the_mark_is_the_storey_under_it_a_small_rise_builds_nothing():
    # real13: the plans draw a terrace level (L4, +10.8) the section's names do not list; its 'roof storey' mark stands 0.9 m over it
    levels = LEVELS + [{"id": "L4", "order": 4, "kind": "floor"}]
    heights = {"datum": {"relative": 2.5}, "levels": [{"level_id": "L4", "floor_z": {"value": 10.8}}]}
    rec = RSY.read(_detail(mark=14.2), {0: 3.7, 3: 11.8, "top": 14.2}, heights, levels, [], "real13.dwg")
    assert rec["status"] == "rejected" and rec["below_level_id"] == "L4" and rec["rise_m"] == 0.9


def test_a_roof_storey_a_plan_draws_is_that_plans_level_nothing_is_inferred():
    plan = SimpleNamespace(id="r12", level={"id": "L4", "order": 4, "kind": "attic", "label": "Çatı Katı"})
    rec = RSY.read(_detail(), EL, {}, LEVELS, [plan], "x.dwg")
    assert rec["status"] == "from_plan" and rec["plan_region"] == "r12" and rec["level_id"] == "L4"


@pytest.mark.parametrize("kw,levels,el,status", [
    (dict(on_line=False, repeated=False), LEVELS, EL, "rejected"),                  # a lone mark: no floor line, printed once
    (dict(), LEVELS, {0: 0.6, 3: 9.86, "top": 10.5}, "rejected"),                    # a mark under a storey over the top floor
    (dict(), [{"id": "L5", "order": 5, "kind": "floor"}], {0: 0.6, "top": 12.78}, "rejected"),   # no plan storey of the frame under it
    (dict(text="ÇATI ARASI DÖŞEMESİ"), LEVELS, EL, "roof_space"),                    # the floor of a roof space is no storey
])
def test_a_lone_mark_a_too_small_rise_or_a_roof_space_builds_no_storey(kw, levels, el, status):
    rec = RSY.read(_detail(**kw), el, {}, levels, [], "x.dwg")
    assert rec["status"] == status and rec["reason"]
    assert RSY.check(rec) == []


@pytest.mark.parametrize("text", ["TERAS KATI", "ROOF TERRACE", "DACHTERRASSE", "ÇATI TERASI"])
def test_a_roof_terrace_name_is_listed_never_a_storey(text):
    # review R1: a flat roof's terrace at the roof slab is the top of the building, in every language of the label table
    rec = RSY.read(_detail(text=text), EL, {}, LEVELS, [], "x.dwg")
    assert rec["status"] == "roof_terrace" and rec["level_id"] is None and rec["reason"]
    assert RSY.check(rec) == []


def test_a_drawn_attic_plan_is_the_storey_even_when_the_section_mark_is_a_lone_one():
    # review R4 (real09: L3 is a drawn attic plan, the record said 'a lone mark, no storey')
    plan = SimpleNamespace(id="r3", level={"id": "L3", "order": 3, "kind": "attic", "label": "Çatı Katı"})
    levels = [{"id": "L0", "order": 0, "kind": "floor"}, {"id": "L2", "order": 2, "kind": "floor"}, {"id": "L3", "order": 3, "kind": "attic"}]
    rec = RSY.read(_detail(on_line=False, repeated=False), {0: 0.6, 2: 6.94, "top": 9.86}, {}, levels, [plan], "x.dwg")
    assert rec["status"] == "from_plan" and rec["level_id"] == "L3" and rec["below_level_id"] == "L2" and rec["rise_m"] == 2.92
    assert RSY.check(rec) == []
    # and a drawn roof terrace plan is that plan's level too
    terrace = SimpleNamespace(id="r4", level={"id": "L4", "order": 4, "kind": "roof_terrace", "label": "Teras Katı"})
    rec = RSY.read(_detail(text="TERAS KATI"), EL, {}, LEVELS, [terrace], "x.dwg")
    assert rec["status"] == "from_plan" and rec["level_id"] == "L4"


def test_no_name_no_record():
    assert RSY.read(None, EL, {}, LEVELS, [], "x.dwg") is None
    assert RSY.read({}, {0: 0.6, 3: 9.86}, {}, LEVELS, [], "x.dwg") is None


def test_the_contract_refuses_a_record_without_its_floor_or_a_plan():
    from wenart.schema import contracts as CT

    rec = RSY.read(_detail(), EL, {}, LEVELS, [], "x.dwg")
    assert CT.check_roof_storey(dict(rec, floor_z=None))
    assert CT.check_roof_storey(dict(rec, status="from_plan"))
    assert CT.check_roof_storey(dict(rec, status="elsewhere"))
    assert CT.check_roof_storey(dict(rec, reason=""))
    assert CT.check_roof_features([{"kind": "tower", "status": "listed", "reason": "r", "evidence": []}])


def test_roof_features_list_the_housing_and_the_dormer_windows_never_build_them():
    from wenart.schema import contracts as CT

    roof = {"roof_top": {"marks_above": [{"value": 17.38, "on_line": True, "repeated": True, "text": "+17.38"}]}}
    hint = {"regions": [{"region_id": "r8", "words": {"roof_housing": ["ASANSÖR VE MERDİVEN KULESİ"]}}]}
    seen = [{"region": "r10", "side": "front", "positions_m": [
        {"kind": "window", "sill": 12.98, "head": 13.55, "evidence": [{"rule": "elevation_opening", "method": "vector"}]},
        {"kind": "window", "sill": 12.98, "head": 13.55, "evidence": [{"rule": "elevation_opening", "method": "vector"}]},
        {"kind": "window", "sill": 6.34, "head": 8.94, "evidence": []}]}]
    feats = EX.roof_features(roof, hint, seen, {"floor_z": 12.18})
    assert [f["kind"] for f in feats] == ["housing", "dormer_group"] and feats[0]["top_mark"] == 17.38
    assert feats[1]["count"] == 2 and all(f["status"] == "listed" and f["footprint"] is None for f in feats)
    assert CT.check_roof_features(feats) == []
    # the wrong case: no roof storey floor, no housing word: nothing listed
    assert EX.roof_features(roof, None, seen, None) == []
    # a read plan of the roof storey builds its dormers from its own openings: the elevations' windows are not listed again
    assert [f["kind"] for f in EX.roof_features(roof, hint, seen, {"floor_z": 12.18, "status": "from_plan"})] == ["housing"]


# ---------------------------------------------------------------------------------------------- the builder (ingest)
def _rf():
    from tests import test_review_fixes_20261113 as RF
    return RF


def test_an_inferred_roof_storey_is_the_outline_of_the_storey_below_with_its_core_and_no_window():
    from wenart.ingest import roof_storey as RB

    RF = _rf()
    b = RF.core_building(("L0",))
    b["levels"][0]["evidence"] = [{"file": "x.dwg", "method": "vector", "confidence": 1.0}]
    b["walls"] = [dict(w, exterior=w["id"].startswith("wL0_")) for w in b["walls"]]
    b["openings"].append(RF.op("win_k", "window", "wL0_w", (0.0, 2.0), 1.2))
    b["roof"] = {"type": "hip", "over_level_id": "L0", "assumed": [], "outline": None}
    rec = {"roof_storey": {"kind": "roof_storey", "status": "inferred", "level_id": "L1", "order": 1, "label": "Çatı Katı",
                           "below_level_id": "L0", "floor_mark": 12.78, "floor_z": 3.0, "rise_m": 2.92,
                           "named_by": {"region_id": "r9", "text": "ÇATI A. PİYESİ", "entity": "T"}, "reason": "named",
                           "evidence": [{"rule": "roof_storey_name", "method": "vector", "file": "x.dwg"}]}}
    warns = []
    made = RB.apply(SimpleNamespace(building=b, warn=warns.append, unions={}), rec, 0.2)
    assert made and made[0]["level_id"] == "L1" and made[0]["roof_over_level"] == "L1"
    lv = next(x for x in b["levels"] if x["id"] == "L1")
    assert lv["kind"] == "attic" and lv["elevation"] == 3.0 and lv["ceiling_height"] == 2.72 and lv["reading_confidence"] == "low"
    assert lv["ceiling_height_source"] == "assumed_default" and "less the slab" in lv["roof_storey_inferred"]["ceiling_reason"]   # review M3
    rooms = [r for r in b["rooms"] if r["level_id"] == "L1"]
    assert {"hall", "shaft", "other"} <= {r["room_type"] for r in rooms}
    assert not {"kitchen", "bedroom", "living", "bathroom"} & {r["room_type"] for r in rooms}
    ops = [o for o in b["openings"] if o["level_id"] == "L1"]
    assert all(o["type"] != "window" for o in ops)
    walls = [w for w in b["walls"] if w["level_id"] == "L1"]
    assert walls and all(x.get("inferred") for x in rooms + ops + walls)
    assert b["roof"]["over_level_id"] == "L1" and any(s["id"] == "sl_L1" for s in b["slabs"])
    # the wrong cases: a plan's level stands (kind attic exists), a rejected record, a second pass: nothing is built twice
    assert RB.apply(SimpleNamespace(building=b, warn=warns.append, unions={}), rec, 0.2) == []
    assert RB.apply(SimpleNamespace(building=_rf().core_building(("L0",)), warn=warns.append, unions={}),
                    {"roof_storey": dict(rec["roof_storey"], status="rejected")}, 0.2) == []


# ---------------------------------------------------------------------------------------- the built pitch against the section's (R3)
def _hip_over(width, section_pitch):
    roof = {"type": "hip", "type_source": "section", "over_level_id": "L1", "inferred": True,
            "outline": [[0, 0], [20, 0], [20, width], [0, width]],
            "eaves_height": {"value": 12.0, "method": "vector", "confidence": 0.8},
            "ridge_height": {"value": 15.6, "method": "vector", "confidence": 0.8},
            "ridge_lines": [], "planes": []}
    if section_pitch is not None:
        roof["section_pitch_deg"] = {"value": section_pitch, "method": "vector", "confidence": 0.8}
    return roof


def test_a_built_pitch_that_differs_from_the_sections_is_a_listed_conflict_with_both_half_widths():
    from wenart.blender import roof as R

    top = {"levels": [{"id": "L1", "elevation": 9.0, "ceiling_height": 2.7}], "walls": []}
    d = R.derive(_hip_over(11.2, 24.2), top)
    rows = [a for a in d["assumed"] if isinstance(a, dict) and a.get("field") == "conflict" and "pitch" in str(a.get("value"))]
    assert len(rows) == 1 and rows[0]["inferred"] is True
    assert rows[0]["section_pitch_deg"] == 24.2 and abs(rows[0]["built_pitch_deg"] - 32.7) < 0.3
    assert abs(rows[0]["built_half_width_m"] - 5.6) < 0.05 and abs(rows[0]["implied_half_width_m"] - 8.0) < 0.1
    assert any("not registered to the plan" in w for w in d["warnings"])
    # the wrong case: a section pitch that the outline reproduces lists nothing, and no section pitch lists nothing
    for width, sp in ((16.0, 24.2), (11.2, None)):
        d = R.derive(_hip_over(width, sp), top)
        assert not [a for a in d["assumed"] if isinstance(a, dict) and a.get("field") == "conflict" and "pitch" in str(a.get("value"))]


# ------------------------------------------------------------------------------------------ review M1: one source for the rise
def test_the_rise_a_roof_storey_mark_needs_is_the_yaml_value_in_the_section_reader_too(tmp_path, monkeypatch):
    import wenart.brief as brief

    marks = MARKS + (11.06, 12.4)                       # a mark 1.2 m over the top storey's floor (9.86), named as the roof storey
    section = lambda: [_storeys(STOREYS + [("ÇATI A. PİYESİ", 11.5)], marks)]
    assert "top" not in LV.storey_elevations(section())            # 1.2 m < 1.5 m: no storey
    custom = tmp_path / "defaults.yaml"
    custom.write_text("roof:\n  roof_storey_min_rise_m: 1.0\n", encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", custom)
    assert LV.storey_elevations(section())["top"] == 11.06          # the yaml value reaches the reader (it was a code constant)


# ------------------------------------------------------------------------------------------ review M2: one attic word, two languages
@pytest.mark.parametrize("title", ["ATTIC FLOOR PLAN", "DACHGESCHOSS GRUNDRISS", "PLAN DU COMBLES", "ÇATI A. PİYESİ PLANI", "Ç.A.P. PLANI"])
def test_a_plan_title_in_any_language_names_no_storey_while_the_word_alone_does(title):
    assert T.is_plan_title(title) and LV.storey_name_of(title) is None
    assert T.class_of(title) is None or T.class_of(title)[0] == "floor_plan"


def test_the_attic_plan_title_pattern_is_built_from_the_one_attic_word():
    for plan in ("ÇATI A. PİYESİ PLANI", "ÇATI ARASI PİYESİ PLANI", "Ç.A.P. PLANI"):
        assert T.class_of(plan)[0] == "floor_plan"
    assert any(LV.ATTIC_PLAN_RE_TEXT in pat for _c, pat, _l in T.CLASS_WORDS)          # written once, in levels
    assert LV.storey_name_of("DACHGESCHOSS").kind == "attic" and LV.storey_name_of("ATTIC").kind == "attic"


# ------------------------------------------------------------------------------- review M4 and M8: the reason and the evidence file
def test_the_pitched_roof_reason_names_the_margin_and_the_ridge_pick():
    got = RT.sloped_top(_section(ridge_mark=10.5)._section)
    assert "the margin is 0.75 m" in got["reason"] and "open user decision" in got["reason"]
    under = RT.sloped_top(_section(ridge_mark=10.5)._section)["marks_above"]
    assert any(m["role"] == "ridge_candidate" for m in under)


def test_roof_features_carry_the_file_of_their_evidence():
    hint = {"regions": [{"region_id": "r8", "words": {"roof_housing": ["ASANSÖR KULESİ"]}}]}
    out = EX.roof_features({"roof_top": {"marks_above": []}}, hint, [], None, "real26.dwg")
    assert out and out[0]["evidence"][0]["file"] == "real26.dwg"
