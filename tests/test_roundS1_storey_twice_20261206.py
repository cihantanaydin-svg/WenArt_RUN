"""Round S1 (6 Dec 2026): a storey drawn twice, and two storeys under one label (real14.dwg).

real14 holds its whole drawing set twice (regions r1-r18 and r19-r36) and every plan title carries its level mark in a
bracket ('(+3.50) 1. KAT PLANI', '(+21.50) TERAS KAT PLANI', '(+24.00) TERAS KAT PLANI'). The sheets stage read
'+3.50' as an alternative's name and the two terraces as one level with three alternatives: 18 levels for a tower of 8
storeys and a roof. The tests hold the rules:

(a) a level mark in a bracket is the elevation, never an alternative's name; where nothing else gives a floor, the title
    mark does (logged);
(b) two plain plans of one storey are one storey drawn twice: identical at 0.97 both ways, else a revision named in a
    ``plan_copies_differ`` conflict; the brief's ``plan_copies`` may choose the copy; nothing is dropped silently;
(c) plans with one label and marks a storey apart whose drawings are not one drawing are two storeys, labelled with
    their marks (both are built as storeys);
(d) a true alternative stays an alternative, with the coincidence recorded.

Pure tests on titles, lines, walls and heights; the synthetic project ``synthetic-43-storey-twice`` (the set drawn twice,
a one-wall revision, a terrace and a roof plan under one label, a bracket-named alternative) through the sheets stage and
the pipeline; no pod.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest
import yaml

import wenart.sheets as SH
from wenart import brief as BR
from wenart.ingest import pipeline as P
from wenart.sheets import copies as CP
from wenart.sheets import heights as HT
from wenart.sheets import titles as T
from wenart.synthetic import weak_projects as WP

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "projects" / "synthetic-43-storey-twice"
TRUTH = ROOT / "results" / "reading_truth" / "synthetic-43-storey-twice.json"
pytestmark = pytest.mark.skipif(not PROJECT.exists(), reason="projects/synthetic-43-storey-twice not present")


# --------------------------------------------------------------------------------------------------------------- (a)
@pytest.mark.parametrize("title", ["(+0.50)ZEMİN PLANI", "(+3.50) 1. KAT PLANI", "(+21.50) TERAS KAT PLANI",
                                   "(+24.00) TERAS KAT PLANI", "(±0.00) ZEMİN KAT PLANI", "(-3.20) BODRUM KAT PLANI",
                                   "(+3,50) 1. KAT PLANI", "(KOT +3.50) 1. KAT PLANI", "(+3.50 KOTU) 1. KAT PLANI",
                                   "(+3.50m) FIRST FLOOR", "(+3,50 m) 1. KAT PLANI", "(+3.50 m) 1. KAT PLANI",
                                   "(EL +3.50) FIRST FLOOR", "(FFL +3.500) FIRST FLOOR", "(LEVEL +3.50) 1. KAT",
                                   "(NIV +3.50) 1. ETAGE", "(+3.50 / +3.65) 1. KAT PLANI", "(Ö:1/50 +3.50) 1. KAT PLANI"])
def test_a_level_mark_in_a_bracket_is_no_alternative_name(title):
    assert T.alternative_of(title) is None


@pytest.mark.parametrize("title,mark", [("(+3.50m) FIRST FLOOR", 3.5), ("(+3,50 m) KAT", 3.5), ("(EL +3.50)", 3.5),
                                        ("(FFL +3.500)", 3.5), ("(+3.50 / +3.65)", 3.5), ("(Ö:1/50 +3.50)", 3.5),
                                        ("(KOT +3.50)", 3.5), ("(NIV +3.50)", 3.5), ("(LEVEL -3.20)", -3.2)])
def test_marks_with_a_unit_or_a_word_are_marks_and_the_first_of_two_wins(title, mark):
    assert T.marks_of(title) == [mark]


@pytest.mark.parametrize("title", ["(Alternatif 1.2)", "(1.5 x 2.0)", "(2.80 m2)", "(2.80 m²)", "(1:50)", "(3 m)"])
def test_a_number_that_is_no_level_mark_is_none(title):
    assert T.marks_of(title) == []


def test_the_name_of_a_bracket_is_cut_at_the_mark_that_was_read():
    assert T._original_without_mark("Ö:1/50 +3.50") == ""          # the scale text goes with the mark: no name
    assert T._original_without_mark("Ö:1/50 +3.50 Açık mutfak") == "Açık mutfak"
    assert T._original_without_mark("+3.50 Açık mutfak / +3.65") == "Açık mutfak / +3.65"      # the first mark only
    assert T.alternative_of("(Ö:1/50 +3.50 Açık mutfak) 1. KAT") == ("Açık mutfak", "bracket")


def test_the_floor_elevations_of_a_title_come_from_the_one_mark_reader():
    from wenart.sheets import levels as LV

    assert LV.title_elevations("(KOT +3.50) 1. KAT PLANI") == (3.5, 3.5)
    assert LV.title_elevations("(EL +3.50) 1. KAT PLANI") == (3.5, 3.5)
    assert LV.title_elevations("(+3.50m) 1. KAT PLANI") == (3.5, 3.5)
    assert LV.title_elevations("(Alternatif 1.2)") is None
    assert LV.title_elevations("ZEMİN KAT PLANI (Alternatif 1.2)") is None
    assert LV.title_elevations("(1.5 x 2.0)") is None
    assert LV.title_elevations("NORMAL KAT PLANI (2,50-5,50)") == (2.5, 5.5)       # a range stays a range
    assert LV.title_elevations("(8,50) DUBLEKS KAT PLANI") == (8.5, 8.5)
    assert LV.title_elevations("+3.00 KOTU KAT PLANI") == (3.0, 3.0)
    assert LV.title_elevations("1.KAT PLANI") is None
    for title in ("(KOT +3.50)", "(Alternatif 1.2)", "(1.5 x 2.0)", "(+3.50m)", "(0,00)", "(2,50-5,50)"):
        marks = T.marks_of(title)
        assert (LV.title_elevations(title) is None) == (not marks)


@pytest.mark.parametrize("title,name", [("(+3.50 Açık mutfak) 1. KAT PLANI", "Açık mutfak"),
                                        ("(+0.00) ZEMİN KAT PLANI (Açık mutfak)", "Açık mutfak"),
                                        ("BODRUM KAT PLANI BRÜT 92 M2 ( Açık mutfak)", "Açık mutfak"),
                                        ("ZEMİN KAT PLANI ALTERNATİF 2", "2")])
def test_a_name_beside_or_after_a_mark_is_still_an_alternative(title, name):
    got = T.alternative_of(title)
    assert got is not None and got[0] == name


@pytest.mark.parametrize("title", ["ZEMİN KAT PLANI (92 m²)", "KAT PLANI (1/100)", "KAT PLANI (92 M2)", "1. KAT PLANI"])
def test_areas_and_scales_are_still_no_alternative_and_no_mark(title):
    assert T.alternative_of(title) is None
    assert T.marks_of(title) == []


def test_marks_of_reads_the_title_marks():
    assert T.marks_of("(+3.50) 1. KAT PLANI") == [3.5]
    assert T.marks_of("(+0.50)ZEMİN PLANI") == [0.5]
    assert T.marks_of("(-3,20) BODRUM") == [-3.2]
    assert T.marks_of("(±0.00) ZEMİN KAT") == [0.0]
    assert T.marks_of("(2) 1. KAT PLANI") == []                  # a bare integer is no mark


def test_title_marks_fill_a_floor_the_heights_only_assume():
    out = {"levels": [
        {"level_id": "L0", "floor_z": HT._value(0.0, "vector", [])},
        {"level_id": "L1", "floor_z": HT._value(3.0, "vector", [])},
        {"level_id": "L2", "floor_z": HT._value(6.0, "assumed", [])}]}
    levels = [{"id": f"L{k}", "order": k} for k in range(3)]
    logged = HT.fill_title_marks(out, levels, {0: 0.5, 1: 3.5, 2: 24.0}, "plan.dxf", {})
    assert not logged                                           # 20.5 m above L1: no storey step, nothing filled
    assert out["levels"][2]["floor_z"]["method"] == "assumed"
    logged = HT.fill_title_marks(out, levels, {0: 0.5, 1: 3.5, 2: 6.5}, "plan.dxf", {2: "r9"})
    assert len(logged) == 1 and "title mark" in logged[0]
    z = out["levels"][2]["floor_z"]
    assert z["value"] == pytest.approx(6.0) and z["method"] == "vector"
    assert z["evidence"][0]["rule"] == "plan_title_marks" and z["evidence"][0]["region_id"] == "r9"


def test_a_floor_the_heights_read_is_not_overwritten_by_a_title_mark():
    out = {"levels": [{"level_id": "L0", "floor_z": HT._value(0.0, "vector", [])},
                      {"level_id": "L1", "floor_z": HT._value(3.2, "vector", [])}]}
    levels = [{"id": "L0", "order": 0}, {"id": "L1", "order": 1}]
    assert HT.fill_title_marks(out, levels, {0: 0.0, 1: 3.0}, "plan.dxf", {}) == []
    assert out["levels"][1]["floor_z"]["value"] == pytest.approx(3.2)


# --------------------------------------------------------------------------------------------------------------- (b)
def _frame(x0=0.0, y0=0.0, w=12.0, h=9.0, extra=()):
    """The walls of a rectangular plan as line segments (metres), plus ``extra`` segments."""
    segs = [((x0, y0), (x0 + w, y0)), ((x0 + w, y0), (x0 + w, y0 + h)), ((x0 + w, y0 + h), (x0, y0 + h)),
            ((x0, y0 + h), (x0, y0))] + list(extra)
    return np.array(segs, dtype=float)


def test_the_same_drawing_at_another_place_coincides_after_the_shift():
    a = _frame(extra=[((6.0, 0.0), (6.0, 9.0)), ((0.0, 4.0), (6.0, 4.0))])
    b = a + np.array([30.0, 17.0])
    co = CP.coincide(a, b)
    assert co["a_on_b"] >= CP.SAME_MIN and co["b_on_a"] >= CP.SAME_MIN
    assert co["shift_m"] == pytest.approx([30.0, 17.0], abs=0.02)
    assert CP.verdict(co) == "identical"


def test_one_wall_more_is_a_revision_not_the_same_drawing():
    a = _frame(extra=[((6.0, 0.0), (6.0, 9.0)), ((0.0, 4.0), (6.0, 4.0))])
    b = _frame(extra=[((6.0, 0.0), (6.0, 9.0))]) + np.array([20.0, 0.0])
    co = CP.coincide(a, b)
    assert co["a_on_b"] < CP.SAME_MIN and co["b_on_a"] >= CP.SAME_MIN       # the extra wall is only on a
    assert CP.verdict(co) == "revision"


def test_two_unlike_drawings_are_different():
    a = _frame()
    b = _frame(w=4.0, h=3.0)
    co = CP.coincide(a, b)
    assert CP.verdict(co) == "different"


def test_wall_check_names_the_walls_that_differ():
    a = [((0.0, 0.0), (12.0, 0.0)), ((12.0, 0.0), (12.0, 9.0)), ((12.0, 9.0), (0.0, 9.0)), ((0.0, 9.0), (0.0, 0.0)),
         ((6.5, 5.8), (6.5, 9.0))]
    b = a[:4]
    co = CP.wall_check(a, b)
    assert co["verdict"] == "revision"
    assert co["only_base_n"] == 1 and co["only_copy_n"] == 0
    length, start, end = co["only_base"][0]
    assert length == pytest.approx(3.2, abs=0.01) and start == pytest.approx([6.5, 5.8])
    assert CP.wall_check(a, a)["verdict"] == "identical"


# --------------------------------------------------------------------------------------------------- the synthetic set
@pytest.fixture(scope="module")
def sheets(tmp_path_factory) -> dict:
    return SH.run(PROJECT, tmp_path_factory.mktemp("s43"), no_ai=True).doc


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("p43")
    building, build = P.run_project(PROJECT, out, no_ai=True)
    return building, build


def _level(doc: dict, lid: str) -> dict:
    return next(lv for lv in doc["levels"] if lv["id"] == lid)


def test_the_set_drawn_twice_is_four_storeys_and_one_variant(sheets):
    assert [lv["id"] for lv in sheets["levels"]] == ["L0", "L1", "L2", "L3"]
    assert [lv["label"] for lv in sheets["levels"]] == ["Zemin Kat", "1. Kat", "Teras Katı (+6.00)", "Teras Katı (+9.00)"]
    alts = [(lv["id"], a["level_id"], a["variant"]) for lv in sheets["levels"] for a in lv["alternatives"]]
    assert alts == [("L0", "L0b", "Açık mutfak")]
    assert not [c for c in sheets["conflicts"] if c["kind"] == "variant_base_unclear"]
    assert len(sheets["variants"]) == 2                           # the base set and the open-kitchen set


def test_every_copy_is_listed_with_its_coincidence(sheets):
    rows = {lv["id"]: lv["copies"] for lv in sheets["levels"]}
    assert all(len(v) == 1 for v in rows.values())
    verdicts = {lid: rows[lid][0]["verdict"] for lid in rows}
    assert verdicts == {"L0": "identical", "L1": "revision", "L2": "identical", "L3": "identical"}
    rev = rows["L1"][0]
    assert rev["a_on_b"] < CP.SAME_MIN <= rev["b_on_a"] and rev["chosen_by"] == "trust order"
    for lid, recs in rows.items():
        assert recs[0]["region"] not in [lv["base_region"] for lv in sheets["levels"]]
    regions = {r["id"]: r for r in sheets["regions"]}
    assert all(regions[rec[0]["region"]]["use"] == "read" for rec in rows.values())     # none dropped silently


def test_the_report_lists_the_copies_and_the_split(sheets, tmp_path):
    from wenart.sheets import report as RP

    text = RP.write_report(sheets, tmp_path / "sheets_report.md", []).read_text(encoding="utf-8")
    assert "Plans drawn twice and storeys split by their level marks" in text
    assert "| L1 |" in text and "revision" in text and "identical" in text
    sp = sheets["storey_splits"][0]
    line = (f"- L2: plans {', '.join(sp['regions'])} with the marks +6.00, +9.00 are the storeys L2, L3 (lines coincide")
    assert line in text and "decided by rule, margin" in text
    assert "Alternatives: coincidence" in text


def test_terrace_and_roof_plan_are_two_storeys_ordered_by_their_marks(sheets):
    splits = sheets["storey_splits"]
    assert len(splits) == 1 and splits[0]["kind"] == "storeys_split"
    assert splits[0]["marks"] == [6.0, 9.0] and splits[0]["levels"] == ["L2", "L3"]
    assert min(min(c["a_on_b"], c["b_on_a"]) for c in splits[0]["coincidence"]) < 1.0
    assert _level(sheets, "L3").get("split_from") and _level(sheets, "L3").get("mark") == pytest.approx(9.0)


def test_the_title_marks_give_the_floors_where_no_section_does(sheets):
    h = {e["level_id"]: e["floor_z"] for e in sheets["heights"]["levels"]}
    assert [h[k]["value"] for k in ("L0", "L1", "L2", "L3")] == pytest.approx([0.0, 3.0, 6.0, 9.0])
    assert all(h[k]["evidence"][0]["rule"] == "plan_title_marks" for k in h)
    assert any("title mark" in w for w in sheets["warnings"])


def test_the_alternative_keeps_its_coincidence(sheets):
    alt = _level(sheets, "L0")["alternatives"][0]
    co = alt["variant_coincidence"]
    assert co["a_on_b"] < CP.SAME_MIN <= co["b_on_a"] or co["b_on_a"] < CP.SAME_MIN
    assert alt["region"] and alt["variant"] == "Açık mutfak"


def test_the_building_has_the_truth_levels(built):
    building, _ = built
    truth = json.loads(TRUTH.read_text(encoding="utf-8"))
    by = {lv["id"]: lv for lv in building["levels"]}
    assert list(by) == [lv["id"] for lv in truth["levels"]]
    for tl in truth["levels"]:
        assert by[tl["id"]]["label"] == tl["label"]
        assert by[tl["id"]]["elevation"] == pytest.approx(tl["elevation"])
        assert by[tl["id"]]["elevation_source"] == "level_mark"
    assert by["L2"].get("roof_terrace") and by["L3"].get("roof_terrace")           # the roof plan is built too


def test_the_building_records_the_copies_and_names_the_revision(built):
    building, _ = built
    rec = {r["level_id"]: r for r in building["plan_copies"]}
    assert set(rec) == {"L0", "L1", "L2", "L3"}
    assert [rec[k]["verdict"] for k in ("L0", "L1", "L2", "L3")] == ["identical", "revision", "identical", "identical"]
    walls = [w for w in building["walls"] if w["level_id"] == "L1"]
    assert len(walls) == rec["L1"]["walls"][0] == 10                 # the read plan has the wall the copy lacks
    only = rec["L1"]["only_base"]
    assert len(only) == 1 and only[0][0] == pytest.approx(3.03, abs=0.05)
    conflicts = [c for c in building["conflicts"] if c["kind"] == "plan_copies_differ"]
    assert len(conflicts) == 1 and "L1" in conflicts[0]["description"] and "3.0 m" in conflicts[0]["description"]
    assert any("plan_copy: identical" in w for w in building["warnings"])


def test_the_copies_add_no_second_wall_to_their_level(built):
    building, _ = built
    n = {lid: len([w for w in building["walls"] if w["level_id"] == lid]) for lid in ("L0", "L0b", "L1", "L2", "L3")}
    assert n == {"L0": 10, "L0b": 9, "L1": 10, "L2": 8, "L3": 4}
    assert [x for x in building["conflicts"] if x["kind"] == "variant_base_unclear"] == []


def test_the_brief_may_choose_the_copy_that_is_read(tmp_path):
    work = tmp_path / "p"
    shutil.copytree(PROJECT, work)
    brief = yaml.safe_load((work / "brief.yaml").read_text(encoding="utf-8")) or {}
    brief["plan_copies"] = {"L1": "r7"}
    (work / "brief.yaml").write_text(yaml.safe_dump(brief, allow_unicode=True), encoding="utf-8")
    doc = SH.run(work, tmp_path / "s", no_ai=True).doc
    lv = _level(doc, "L1")
    assert lv["base_region"] == "r7" and lv["secondary_regions"] == ["r3"]
    assert lv["copies"][0]["chosen_by"] == "brief" and lv["copies"][0]["region"] == "r3"
    building, _ = P.run_project(work, tmp_path / "b", no_ai=True)
    rec = next(r for r in building["plan_copies"] if r["level_id"] == "L1")
    assert rec["base_region"] == "r7" and rec["chosen_by"] == "brief"
    # the read plan r7 lacks the wall r3 draws: that wall crosses a room of r7, so the merge does not add it (the existing
    # rule), and the revision names it
    assert len([w for w in building["walls"] if w["level_id"] == "L1"]) == 9
    assert len(rec["only_copy"]) == 1 and rec["only_copy"][0][0] == pytest.approx(3.03, abs=0.05) and not rec["only_base"]
    assert [c for c in building["conflicts"] if c["kind"] == "plan_copies_differ" and "chosen by brief" in c["resolution"]]


def test_a_brief_choice_that_names_no_plan_is_a_warning_not_a_guess(tmp_path):
    work = tmp_path / "p"
    shutil.copytree(PROJECT, work)
    brief = yaml.safe_load((work / "brief.yaml").read_text(encoding="utf-8")) or {}
    brief["plan_copies"] = {"L1": "r99"}
    (work / "brief.yaml").write_text(yaml.safe_dump(brief, allow_unicode=True), encoding="utf-8")
    doc = SH.run(work, tmp_path / "s", no_ai=True).doc
    assert _level(doc, "L1")["base_region"] == "r3"
    assert any("plan_copies" in w and "r99" in w for w in doc["warnings"])


def test_plan_copies_is_a_brief_value_with_a_rule():
    assert BR._plan_copies_problem({"L6": "r26", "Teras": "r9"}) is None
    assert BR._plan_copies_problem({}) is None
    assert BR._plan_copies_problem(["r26"]) is not None
    assert BR._plan_copies_problem({"L6": 26}) is not None


# --------------------------------------------------------------------------------------------------------------- (c)
class _R:
    """A minimal region for ``split_storeys`` / ``copies.coincidence`` with given drawn lines."""

    def __init__(self, rid, title, segs, level):
        self.id, self.title, self.level, self.file, self.use = rid, {"text": title}, level, "plan.dxf", "read"
        self._s1_lines = np.array(segs, dtype=float)
        self.sheet, self.cls, self.mark_alternative, self.conflicts = None, "floor_plan", None, []
        self.evidence, self.notes, self.status = [], [], "ok"
        self.variant = self.variant_slug = self.variant_gloss = self.variant_group = None


def _two_plain_plans(terrace_marks=(21.5, 24.0), same_lines=False):
    lv = {"id": "L7", "order": 7, "label": "Teras Katı", "kind": "floor", "evidence": []}
    a = _R("r9", f"({terrace_marks[0]:+.2f}) TERAS KAT PLANI", _frame(extra=[((6, 0), (6, 9))]), dict(lv))
    other = _frame(extra=[((6, 0), (6, 9))]) if same_lines else _frame(w=5.0, h=4.0)
    b = _R("r10", f"({terrace_marks[1]:+.2f}) TERAS KAT PLANI", other, dict(lv))
    return [a, b]


def _split(plans, review=None):
    conflicts, warnings = [], []

    def conflict(kind, regions, description, resolution="", **kw):
        conflicts.append({"kind": kind, "regions": regions, "description": description, "resolution": resolution})
        return f"sc_{len(conflicts):03d}"

    return CP.split_storeys(plans, conflict, warnings, review), conflicts, warnings


def test_two_marks_a_storey_apart_with_unlike_drawings_are_two_storeys():
    plans = _two_plain_plans()
    records, conflicts, warnings = _split(plans)
    assert [r["kind"] for r in records] == ["storeys_split"] and records[0]["marks"] == [21.5, 24.0]
    assert [p.level["id"] for p in plans] == ["L7", "L8"]
    assert plans[1].level["label"].endswith("(+24.00)") and plans[0].level["label"].endswith("(+21.50)")
    assert not [c for c in conflicts if c["kind"] == "level_mark_conflict"]
    assert any("2 storeys" in w for w in warnings)


def test_one_drawing_under_two_marks_is_one_storey_with_a_level_mark_conflict():
    plans = _two_plain_plans(same_lines=True)
    records, conflicts, warnings = _split(plans)
    assert [p.level["id"] for p in plans] == ["L7", "L7"]
    assert [c["kind"] for c in conflicts] == ["level_mark_conflict"]
    assert "one storey" in conflicts[0]["description"]


def test_two_marks_less_than_a_storey_apart_are_one_storey():
    plans = _two_plain_plans(terrace_marks=(21.5, 22.0))
    records, conflicts, _ = _split(plans)
    assert [p.level["id"] for p in plans] == ["L7", "L7"]
    assert [c["kind"] for c in conflicts] == ["level_mark_conflict"]


def test_one_mark_on_both_plans_is_a_copy_not_a_split():
    plans = _two_plain_plans(terrace_marks=(21.5, 21.5))
    records, conflicts, _ = _split(plans)
    assert not records and not conflicts and [p.level["id"] for p in plans] == ["L7", "L7"]


def test_a_split_is_a_rule_with_its_margin_and_neither_direction_near_one_is_listed_for_review():
    plans = _two_plain_plans()
    review = []
    records, _, _ = _split(plans, review)
    rec = records[0]
    assert rec["decided_by"] == "rule" and rec["mark_gap_m"] == pytest.approx(2.5)
    assert rec["margin"] == pytest.approx(CP.SAME_MIN - min(rec["coincidence"][0]["a_on_b"], rec["coincidence"][0]["b_on_a"]),
                                          abs=0.01)
    co = rec["coincidence"][0]
    assert max(co["a_on_b"], co["b_on_a"]) < CP.SAME_MIN
    assert len(review) == 1 and review[0]["region"] == "r9" and "2 storeys" in review[0]["reason"]


def test_a_plan_that_repeats_the_other_in_one_direction_is_no_review_item():
    lv = {"id": "L7", "order": 7, "label": "Teras Katı", "kind": "floor", "evidence": []}
    big = _frame(extra=[((6, 0), (6, 9))])
    a = _R("r9", "(+21.50) TERAS KAT PLANI", big, dict(lv))
    b = _R("r10", "(+24.00) TERAS KAT PLANI", big[[1, 2]], dict(lv))        # the stair house: two of the terrace's walls
    review = []
    records, _, _ = _split([a, b], review)
    assert records and records[0]["kind"] == "storeys_split" and not review


def _below_top(marks):
    """Plans of level order 0 with the given marks and unlike drawings, and one plan of the level above (the top)."""
    lv = {"id": "L0", "order": 0, "label": "Zemin Kat", "kind": "floor", "evidence": []}
    sizes = [(12.0, 9.0), (5.0, 4.0), (7.0, 3.0), (3.0, 2.0)]
    plans = [_R(f"r{k + 1}", f"({m:+.2f}) ZEMİN KAT PLANI", _frame(w=sizes[k][0], h=sizes[k][1]), dict(lv))
             for k, m in enumerate(marks)]
    up = {"id": "L1", "order": 1, "label": "1. Kat", "kind": "floor", "evidence": []}
    plans.append(_R("r9", "(+3.00) 1. KAT PLANI", _frame(), up))
    return plans


def test_below_the_top_a_second_mark_is_an_alternative_named_by_its_mark():
    from wenart.sheets import variants as VR

    plans = _below_top([0.0, 3.0])                                   # r1 (+0.00), r2 (+3.00) under one label
    plans[-1].title = {"text": "(+6.00) 1. KAT PLANI"}
    records, conflicts, warnings = _split(plans)
    assert [p.level["id"] for p in plans] == ["L0", "L0", "L1"]
    assert plans[1].mark_alternative == "+3.00" and plans[0].mark_alternative is None
    assert [c["kind"] for c in conflicts] == ["level_mark_conflict"] and "no storey is added" in conflicts[0]["description"]
    assert [r["kind"] for r in records] == ["level_mark_alternatives"]
    levels, variants = VR.group(plans, "all", lambda *a, **k: "sc_x", warnings)
    lv0 = next(lv for lv in levels if lv["id"] == "L0")
    assert lv0["base_region"] == "r1" and [a["variant"] for a in lv0["alternatives"]] == ["+3.00"]
    assert lv0["alternatives"][0]["slug"] == "p3-00"
    assert plans[1].variant == "+3.00"


def test_the_slugs_of_plus_and_minus_marks_do_not_collide():
    from wenart.sheets import variants as VR

    plans = _below_top([-6.0, -2.8, 2.8])
    plans[-1].title = {"text": "(+9.00) 1. KAT PLANI"}
    plans[-1].level = {"id": "L1", "order": 1, "label": "1. Kat", "kind": "floor", "evidence": []}
    records, conflicts, warnings = _split(plans)
    levels, variants = VR.group(plans, "all", lambda *a, **k: "sc_x", warnings)
    alts = next(lv for lv in levels if lv["id"] == "L0")["alternatives"]
    assert [a["variant"] for a in alts] == ["-2.80", "+2.80"]
    assert [a["slug"] for a in alts] == ["m2-80", "p2-80"] and len({v["id"] for v in variants}) == len(variants) == 3


def test_two_unlike_plans_under_one_label_are_a_different_verdict_with_a_conflict():
    from wenart.sheets import variants as VR

    lv = {"id": "L1", "order": 1, "label": "1. Kat", "kind": "floor", "evidence": []}
    a = _R("r1", "1. KAT PLANI", _frame(extra=[((6, 0), (6, 9))]), dict(lv))
    b = _R("r2", "1. KAT PLANI", _frame(w=5.0, h=4.0), dict(lv))
    conflicts, warnings = [], []

    def conflict(kind, regions, description, resolution=""):
        conflicts.append({"kind": kind, "regions": regions, "description": description, "resolution": resolution})
        return f"sc_{len(conflicts):03d}"

    levels, _ = VR.group([a, b], "all", conflict, warnings)
    rec = levels[0]["copies"][0]
    assert rec["verdict"] == "different" and rec["region"] == "r2"
    text = CP.copy_text("L1", rec)
    assert text.startswith("plan_copy: different:") and "another storey with the same label" in text
    assert text in warnings and not any(w.startswith("plan_copy: revision") for w in warnings)
    assert [c["kind"] for c in conflicts] == ["plan_copies_differ"] and conflicts[0]["regions"] == ["r1", "r2"]
    assert "another storey" in conflicts[0]["description"]
    assert conflicts[0] is not None and a.conflicts == ["sc_001"] and b.conflicts == ["sc_001"]


def test_the_sheets_schema_names_the_split_records_and_the_different_verdict():
    schema = json.loads((ROOT / "wenart" / "schema" / "sheets.schema.json").read_text(encoding="utf-8"))
    assert "storey_splits" in schema["properties"]
    assert "different" in schema["$defs"]["level"]["properties"]["copies"]["description"]


# --------------------------------------------------------------------------------------------------- the registration
def test_the_synthetic_project_is_registered_and_its_truth_is_derived():
    names = [p.__name__ for _k, p in WP.PROJECTS]
    assert "project_43" in names
    project = WP.project_43()
    assert project.name == "synthetic-43-storey-twice" and project.lesson == "UL707"
    assert [lv.id for lv in project.levels] == ["L0", "L0b", "L1", "L2", "L3"]
    assert [lv.elevation for lv in project.levels] == [0.0, 0.0, 3.0, 6.0, 9.0]
    assert len(project.plans) == 9                                  # the set twice and the alternative
    titles = [p.title for p in project.plans]
    assert titles.count("(+6.00) TERAS KATI PLANI") == 2 and titles.count("(+9.00) TERAS KATI PLANI") == 2
    assert any(t.endswith("(Açık mutfak)") for t in titles)
    truth = json.loads(TRUTH.read_text(encoding="utf-8"))
    assert truth["project"] == "synthetic-43-storey-twice" and truth["status"] == "accepted"
