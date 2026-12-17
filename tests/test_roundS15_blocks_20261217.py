"""Structure round S15 (17 Dec 2026), part 2 (diagnosis D20, rule R4): a drawing that names two blocks holds two buildings, not storeys.

Round S1 already matched every plan to its block (title, area table, size) and built one block. What stayed open (real19: block B's plan
r5 left out with one warning, the brief's region-to-storey answers not questioned, no table of the project's blocks): the outline area
against the block table is not a tight match of its own; the project holds no record of its blocks with their storeys and where the site
plan places them; the levels carry no block; the brief's answer that stacks a plan into the wrong house raises no conflict; a block that
is not built is no listed entry (`list_in_review`: `needs_review`, which stops the project, or the warnings and the block table). All on generated drawings (no project, layer or block word in the code)."""
from __future__ import annotations

import pytest
import yaml

import wenart.sheets as SH
from tests.test_roundS1_blocks_20261213 import A, B, ROOT, read, two_blocks, project
from wenart.schema import contracts as CT
from wenart.sheets import blocks as BK


# ------------------------------------------------------------------------------------------------ the outline area against the table
TABS = {"A": {"ground": 172.0, "typical": 253.0}, "B": {"ground": 206.0, "typical": 289.0}}


def test_an_outline_area_within_the_tolerance_of_one_table_entry_is_that_blocks_polygon():
    p = BK.params()
    assert p["outline_match"] == 0.02
    got = BK.outline_table(206.5, TABS, p)
    assert got == {"block": "B", "role": "ground", "table_m2": 206.0, "off": pytest.approx(0.0024, abs=0.0001)}
    assert BK.outline_table(289.5, TABS, p)["role"] == "typical"
    assert BK.outline_table(304.5, TABS, p) is None, "real19's untitled plan: no entry within 2 %"
    assert BK.outline_table(210.5, TABS, p) is None, "2.2 % off 206"
    assert BK.outline_table(None, TABS, p) is None and BK.outline_table(206.0, {}, p) is None


def test_two_blocks_within_the_tolerance_are_a_tie_and_name_no_block():
    tabs = {"A": {"ground": 200.0, "typical": 250.0}, "B": {"ground": 203.0, "typical": 290.0}}
    assert BK.outline_table(201.5, tabs, BK.params()) is None
    assert BK.outline_table(199.0, {"A": tabs["A"]}, BK.params())["block"] == "A"


def test_an_outline_area_that_is_a_table_entry_settles_a_plan_the_code_s_two_signals_do_not(tmp_path, monkeypatch):
    b = dict(B, ground=112)                                           # the plan's gross area 14 x 8 = 112 m2 is block B's ground entry
    rows = [("ZEMİN KAT PLANI", "B", b, (500, 2500), False, False), ("1. KAT PLANI", "A", A, (2500, 2500)),
            ("2. KAT PLANI", "B", b, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))]
    monkeypatch.setattr(BK, "by_size", lambda fact, titled, p: ("A", 0.4, "its outline size is block A's"))
    monkeypatch.setattr(BK, "by_area", lambda fact, tabs, p, ground=None: ("A", 0.4, "its area is nearest block A"))
    rec = read(tmp_path, rows)["blocks"]
    row = next(x for x in rec["plans"] if x["region"] == "r1")
    assert row["block"] == "A", "both signals say A: the code keeps them"
    monkeypatch.setattr(BK, "by_size", lambda fact, titled, p: ("A", 0.4, "its outline size is block A's"))
    monkeypatch.setattr(BK, "by_area", lambda fact, tabs, p, ground=None: ("B", 0.4, "its area is nearest block B"))
    rec = read(tmp_path, rows, name="q")["blocks"]
    row = next(x for x in rec["plans"] if x["region"] == "r1")
    assert row["block"] == "B" and row["method"] == "outline_area" and row["decided_by"] == "code" and row["margin"] > 0.5
    assert "112" in row["reason"] and row["outline_table"]["block"] == "B" and CT.check_blocks(rec) == []


# ------------------------------------------------------------------------------------------------ the project's blocks
def test_the_project_holds_a_block_table_with_the_storeys_of_every_block_and_what_is_built(tmp_path):
    doc = read(tmp_path)
    pb = doc["blocks"]["project_blocks"]
    assert pb["rule"] == "project_blocks" and pb["label"] == "inferred" and pb["built"] == "B"
    by = {b["tag"]: b for b in pb["blocks"]}
    assert by["B"]["built"] is True and by["B"]["plans"] == ["r1", "r3"] and by["B"]["storeys"] == ["L0", "L1", "L2"]
    assert by["A"]["built"] is False and by["A"]["plans"] == ["r2", "r4"] and by["A"]["table"] == {"ground": 60.0, "typical": 72.0}
    assert by["B"]["table"] == {"ground": 90.0, "typical": 104.0}
    assert by["A"]["placement"]["state"] == "not_read" and by["A"]["listed"] and by["B"]["listed"] is None
    assert CT.check_blocks(doc["blocks"]) == []


def test_every_level_names_its_block(tmp_path):
    doc = read(tmp_path)
    assert [(lv["id"], lv.get("block")) for lv in doc["levels"]] == [("L0", "B"), ("L1", "B"), ("L2", "B")]


def test_a_block_that_is_not_built_is_listed_for_review_with_the_reason_and_is_never_built_silently(tmp_path, monkeypatch):
    doc = read(tmp_path)
    # default: listed in the project's block table, the warnings and the report; it does not stop the project (``list_in_review`` false)
    assert BK.BUILTIN["list_in_review"] is False and not any("block A" in n["reason"] for n in doc["needs_review"])
    row = next(b for b in doc["blocks"]["project_blocks"]["blocks"] if not b["built"])
    assert row["tag"] == "A" and "listed and not built" in row["listed"] and "parcel" in row["listed"]
    assert any(w.startswith("blocks: listed for review, not built") and "block A" in w for w in doc["warnings"])
    assert all(r["use"] == "ignored" for r in doc["regions"] if r["id"] in ("r2", "r4"))
    # switched on: the entry is a needs_review entry of the sheets stage
    base_params = BK.params
    monkeypatch.setattr(BK, "params", lambda: dict(base_params(), list_in_review=True))
    (tmp_path / "on").mkdir()
    doc = read(tmp_path / "on")
    mine = [n for n in doc["needs_review"] if "block A" in n["reason"]]
    assert len(mine) == 1 and mine[0]["region"] == "r2, r4" and "listed and not built" in mine[0]["reason"] and "parcel" in mine[0]["reason"]


def test_a_drawing_that_names_one_block_gets_no_block_table_and_no_review_entry(tmp_path):
    rows = [("ZEMİN KAT PLANI", "A", A, (500, 2500)), ("1. KAT PLANI", "A", A, (2500, 2500)), ("2. KAT PLANI", "A", A, (500, 800))]
    doc = read(tmp_path, rows)
    assert "blocks" not in doc and not any("block" in n["reason"] for n in doc["needs_review"])
    assert all("block" not in lv for lv in doc["levels"])


# ------------------------------------------------------------------------------------------------ the brief's answer
def _untitled(tmp_path, brief=None, name="p"):
    rows = [("KAT PLANI", "B", B, (500, 2500)), ("KAT PLANI", "A", A, (2500, 2500)), ("KAT PLANI", "B", B, (500, 800)), ("KAT PLANI", "A", A, (2500, 800))]
    return project(tmp_path, rows, brief, name)


def test_the_brief_s_region_to_storey_answer_that_puts_a_plan_in_the_wrong_house_is_a_conflict_not_obeyed_not_dropped(tmp_path):
    d0 = _untitled(tmp_path, None, "u0")
    first = SH.run(d0, tmp_path / "o0", no_ai=True).doc
    boxes = {r["id"]: r["box"] for r in first["regions"] if r["class"] == "floor_plan"}
    levels = {"r1": "Zemin Kat", "r2": "1. Kat", "r3": "2. Kat", "r4": "3. Kat"}
    brief = {"plan_levels": [{"box": boxes[k], "level": v} for k, v in levels.items()]}
    d = _untitled(tmp_path, brief, "u1")
    doc = SH.run(d, tmp_path / "o1", no_ai=True).doc
    rec = doc["blocks"]
    stacked = [c for c in doc["conflicts"] if "plan_levels answer" in c["description"]]
    assert stacked, [c["description"] for c in doc["conflicts"]]
    for c in stacked:
        assert c["kind"] == "other" and len(c["regions"]) == 1 and "a brief input is not truth" in c["resolution"]
        assert f"block {rec['built']}" in c["description"]
    assert {c["regions"][0] for c in stacked} == {n["region"] for n in rec["not_built"]}
    assert all(x.get("user_level") for x in rec["plans"] if x["region"] in {n["region"] for n in rec["not_built"]})


def test_a_title_that_names_another_block_than_the_outline_area_is_a_finding_and_the_title_is_kept(tmp_path):
    # block A's title on a plan whose outline area is block B's table entry (a drawing slip)
    odd = dict(A, w=1400.0, d=800.0, ground=60, typical=72)
    rows = [("ZEMİN KAT PLANI", "B", dict(B, ground=112), (500, 2500)), ("1. KAT PLANI", "A", odd, (2500, 2500)),
            ("2. KAT PLANI", "B", dict(B, ground=112), (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))]
    doc = read(tmp_path, rows)
    row = next(x for x in doc["blocks"]["plans"] if x["region"] == "r2")
    if row.get("table_vs_title"):
        assert row["block"] == "A" and row["decided_by"] == "title"
        assert any("its title names block A" in c["description"] for c in doc["conflicts"])
    assert CT.check_blocks(doc["blocks"]) == []


# ------------------------------------------------------------------------------------------------ the pins
def test_the_outline_match_is_one_value_in_the_defaults_and_the_builtin():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["block_reading"]
    assert data["outline_match"] == BK.BUILTIN["outline_match"] == 0.02 and data == BK.BUILTIN


def test_the_block_table_has_a_contract(tmp_path):
    import copy

    rec = read(tmp_path)["blocks"]
    assert CT.check_blocks(rec) == []
    for fix in (lambda r: r["project_blocks"].update(rule="x"), lambda r: r["project_blocks"]["blocks"][0].update(built=True),
                lambda r: r["project_blocks"]["blocks"][0].update(placement={"state": "maybe", "reason": "x"}),
                lambda r: r["project_blocks"]["blocks"][0].update(listed=None), lambda r: r["plans"][0].update(outline_table={"block": "Z"})):
        bad = copy.deepcopy(rec)
        fix(bad)
        assert CT.check_blocks(bad), fix


# ------------------------------------------------------------------------------------------------ the contracts of the records that cross stages (review R4)
def test_the_block_of_a_level_has_a_contract_and_reaches_the_building_levels(tmp_path):
    from types import SimpleNamespace

    from wenart.sheets import to_building as TB

    doc = read(tmp_path)
    assert CT.check_level_blocks(doc["levels"], doc["blocks"]["project_blocks"]) == []
    assert CT.check_level_blocks([{"id": "L9", "block": "Z"}], doc["blocks"]["project_blocks"]), "a block that is not in the table"
    assert CT.check_level({"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "block": "A"}) == []
    assert CT.check_level({"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "block": ""}), "an empty tag"
    level = {"id": doc["levels"][0]["id"], "order": 0}
    rec = SimpleNamespace(level_kind=None, variant_group=None, variant=None, variant_slug=None, base_level_id=None, region_id="r1")
    TB.level_fields(level, rec, doc, lambda *a, **k: None)
    assert level["block"] == doc["levels"][0]["block"], "the building's level carries the block, where the build reads it"


def test_the_outline_candidates_and_the_drafts_block_table_have_contracts():
    from tests.test_roundS15_reader_20261217 import candidates

    area, _ = candidates(6.5)
    c = area["outline_candidates"]
    assert CT.check_outline_candidates(c) == []
    import copy

    for key, bad in (("candidate_id", "c1"), ("polygon", [[0, 0]]), ("area_m2", 0), ("off", None), ("drawn_rectangle", {})):
        assert CT.check_outline_candidates([dict(copy.deepcopy(c[0]), **{key: bad})]), key
    assert CT.check_outline_candidates([c[0], c[0]]), "a candidate id is used once"
    assert CT.check_draft_blocks({"tags": ["A", "B"], "built": "A", "blocks": [{"tag": "A"}], "project_blocks": {"rule": "project_blocks"}}) == []
    assert CT.check_draft_blocks({"tags": [1], "blocks": [{}], "project_blocks": {}})
