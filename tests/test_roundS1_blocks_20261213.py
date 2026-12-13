"""Structure round S1 (13 Dec 2026): the plans of two blocks are never stacked into one house (``wenart.sheets.blocks``).

real19's drawing holds two blocks ("A BLOK": 2+1 flats, ground 172 m2, upper 253 m2 on two plans; "B BLOK": 3+1, ground 206 m2,
upper 289 m2 on one) and the brief's ``plan_levels`` (a brief input, never truth) stacked A, B, A and a ground plan of the larger
block into one house: the upper storey overhung the one below by 2 m on one side and stood back on the other.

The tests hold the rule on generated drawings (no project data, no project word in the code):

(a) a block title is read in every language the pipeline reads, and never inside a longer word;
(b) every plan is matched to its block by its title, else by its area against the block's table, else by its outline size, else it
    stays ``undecided`` (kept, asked), with ``decided_by`` and the margin;
(c) plans of different blocks are never stacked: one block is built (the brief's, the architect's, else the one with the most plans,
    a tie to the one with a ground plan), the others are listed as "another block, not built";
(d) the plans of the built block that repeat one typical floor are one typical-floor plan standing for the run of storeys; a storey
    no plan of the block draws takes the typical floor repeated (inferred, with the reason); the ground plan is never merged;
(e) the storeys the brief's levels counted stay counted (the ``plan_levels`` rung);
(f) a drawing that names one block, or none, is read as before (no record); the record keeps its contract, is listed in the
    self-check and the report, and the open point N1b is the architect's question;
(g) the thresholds are the ones of ``defaults.yaml``.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import ezdxf
import pytest
import yaml
from shapely.geometry import box as shp_box

import wenart.sheets as SH
from _sheets_fixture import _blocks, _rect
from wenart import brief as BR
from wenart.blender import architect_storeys as ASTO
from wenart.reading_check import block_findings, inferred_lines
from wenart.schema import contracts as CT
from wenart.sheets import blocks as BK
from wenart.sheets import storeys as ST

ROOT = Path(__file__).resolve().parents[1]

A = dict(w=1000.0, d=800.0, ground=60, typical=72)       # block A: a 10 x 8 m plan, table 60 / 72 m2
B = dict(w=1400.0, d=800.0, ground=90, typical=104)      # block B: a 14 x 8 m plan, table 90 / 104 m2


# ------------------------------------------------------------------------------------------------ a generated drawing
LABELS = (('SALON', 0.25, 0.5), ('ODA', 0.75, 0.5))      # the room labels of a generated plan: name, share of its width, of its depth


def _plan(msp, origin, title, block, dims, tag=True, table=True, labels=LABELS):
    ox, oy = origin
    w, d, o = dims["w"], dims["d"], 20.0
    _rect(msp, ox, oy, ox + w, oy + o, "DUVAR", hatch=True)
    _rect(msp, ox, oy + d - o, ox + w, oy + d, "DUVAR", hatch=True)
    _rect(msp, ox, oy + o, ox + o, oy + d - o, "DUVAR", hatch=True)
    _rect(msp, ox + w - o, oy + o, ox + w, oy + d - o, "DUVAR", hatch=True)
    _rect(msp, ox + w / 2 - 5, oy + o, ox + w / 2 + 5, oy + d - o, "DUVAR", hatch=True)
    for name, fx, fy in labels:
        msp.add_mtext(f"{name}\\P30.0M2", dxfattribs={"insert": (ox + w * fx, oy + d * fy), "char_height": 15, "layer": "0"})
    msp.add_blockref("KAPI", (ox + 200, oy + d - o - 100), dxfattribs={"layer": "KAPI"})
    msp.add_blockref("MERDIVEN", (ox + w - 180, oy + 100), dxfattribs={"layer": "MERDIVEN"})
    if title:
        msp.add_text(title, height=50, dxfattribs={"insert": (ox, oy - 150), "layer": "0"})
    if tag:
        msp.add_text(f"{block} BLOK", height=60, dxfattribs={"insert": (ox + 30, oy + d + 40), "layer": "0"})
    if table:
        msp.add_text(f"OTURUM {dims['ground']} M2", height=35, dxfattribs={"insert": (ox + 30, oy + d + 150), "layer": "0"})
        msp.add_text(f"NORMAL {dims['typical']} M2", height=35, dxfattribs={"insert": (ox + 30, oy + d + 110), "layer": "0"})


def project(tmp_path, rows, brief=None, name="p"):
    """``rows``: ``[(title, block, dims, origin, tag, table)]``; the plans carry a level title ('1. KAT PLANI'), as a drawing's
    own titles stack plans of different blocks too."""
    d = tmp_path / name
    d.mkdir()
    doc = ezdxf.new("R2013")
    doc.units = 5
    _blocks(doc)
    msp = doc.modelspace()
    for title, blk, dims, origin, *rest in rows:
        _plan(msp, origin, title, blk, dims, *(rest or [True, True]))
    doc.saveas(d / "two.dxf")
    if brief:
        (d / "brief.yaml").write_text(yaml.safe_dump(brief), encoding="utf-8")
    return d


def two_blocks(tmp_path, brief=None, name="p"):
    # ground B, 1st A, 2nd B, 3rd A: the stack real19's brief gives
    return project(tmp_path, [("ZEMİN KAT PLANI", "B", B, (500, 2500)), ("1. KAT PLANI", "A", A, (2500, 2500)),
                              ("2. KAT PLANI", "B", B, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))], brief, name)


def read(tmp_path, rows=None, brief=None, name="p"):
    d = project(tmp_path, rows, brief, name) if rows is not None else two_blocks(tmp_path, brief, name)
    return SH.run(d, tmp_path / f"out_{name}", no_ai=True).doc


def use_of(doc):
    return {r["id"]: (r["use"], (r.get("level") or {}).get("id")) for r in doc["regions"] if r["class"] == "floor_plan"}


# ---------------------------------------------------------------------------------------------------------------- (a)
@pytest.mark.parametrize("text,tag", [("A BLOK", "A"), ("B BLOK", "B"), ("BLOK C", "C"), ("BLOCK B2", "B2"), ("Block 3", "3"),
                                      ("BAU A", "A"), ("A-BLOK", "A"), ("a blok 1. kat plani", "A"), ("TOWER B", "B"),
                                      ("TORRE 2", "2"), ("GEBÄUDE C", "C")])
def test_a_block_title_is_read_in_the_languages_the_pipeline_reads(text, tag):
    assert BK.tag_of(text) == tag


@pytest.mark.parametrize("text", ["IMAR BLOK", "BLOK", "1. KAT PLANI", "BLOK KAT PLANI", "2+1 DAİRE", "NORMAL 253 M2", "OTURUM", "BLOCKED"])
def test_a_word_that_only_ends_in_a_block_word_is_no_block_title(text):
    assert BK.tag_of(text) is None


# ------------------------------------------------------------------------------------------------ (c) (d) (e) the drawing
def test_plans_of_two_blocks_are_not_stacked_into_one_house(tmp_path):
    doc = read(tmp_path)
    rec = doc["blocks"]
    assert rec["tags"] == ["A", "B"] and rec["n_blocks"] == 2
    by_plan = {x["region"]: x for x in rec["plans"]}
    assert {k: v["block"] for k, v in by_plan.items()} == {"r1": "B", "r2": "A", "r3": "B", "r4": "A"}
    assert all(v["decided_by"] == "title" and v["margin"] > 0 and v["evidence"] for v in by_plan.values())
    assert rec["built"] == "B" and rec["built_by"] == "code"
    assert "ground plan" in rec["built_reason"]
    assert [n["region"] for n in rec["not_built"]] == ["r2", "r4"]
    uses = use_of(doc)
    assert uses["r2"][0] == uses["r4"][0] == "ignored" and uses["r1"][0] == uses["r3"][0] == "read"
    reasons = {r["id"]: r["ignored_reason"] for r in doc["regions"]}
    assert reasons["r2"].startswith(ST.OTHER_BLOCK) and reasons["r4"].startswith(ST.OTHER_BLOCK)
    # every level is built from a plan of the built block: none from block A
    assert {lv["base_region"] for lv in doc["levels"]} == {"r1", "r3"}
    assert [lv["id"] for lv in doc["levels"]] == ["L0", "L1", "L2"]          # B's ground and 2nd floor: block A's 3rd floor adds none


def test_the_built_blocks_own_plans_count_the_storeys_and_the_missing_one_repeats_the_typical_floor(tmp_path):
    doc = read(tmp_path)
    rec = doc["blocks"]
    assert rec["levels_count"] == 3
    run = rec["typical"][0]
    assert run["region"] == "r3" and run["orders"] == [1, 2] and run["inferred"] == ["L1"]
    assert "L1" in run["reason"] and "typical floor is repeated" in run["reason"]
    st = doc["storeys"]
    assert st["count"] == 3 and st["rule"] == "plan_levels" and st["inferred"] == []
    assert st["blocks"]["built"] == "B"
    typical = {lv["id"]: lv.get("typical_of") for lv in doc["levels"]}
    assert typical == {"L0": None, "L1": None, "L2": "L1"}
    assert any("block B: r3 stands for L1, L2" in w and "(inferred)" in w for w in doc["warnings"])


def test_the_brief_names_the_block_to_build_and_the_copies_of_its_typical_floor_become_one_plan(tmp_path):
    doc = read(tmp_path, brief={"blocks": {"build": "A"}})
    rec = doc["blocks"]
    assert rec["built"] == "A" and rec["built_by"] == "brief" and rec["built_margin"] == 1.0
    assert [n["region"] for n in rec["not_built"]] == ["r1", "r3"]
    assert [{k: v for k, v in m.items() if k != "frame"} for m in rec["merged"]] == [{"region": "r2", "into": "r4", "level_id": "L1"}]
    assert rec["merged"][0]["frame"]["shift"] == [0.0, -17.0] and rec["merged"][0]["frame"]["by"] == "labels"     # round M2: where the copy lies on r4
    run = rec["typical"][0]
    assert run["region"] == "r4" and run["orders"] == [1, 2, 3] and run["inferred"] == ["L2"]
    uses = use_of(doc)
    assert uses["r4"][0] == "read" and uses["r2"][0] == "ignored"
    # block A draws no ground plan: its ground floor is the typical floor's, inferred (the storeys stage)
    assert [lv["id"] for lv in doc["levels"]] == ["L0", "L1", "L2", "L3"] and {lv["base_region"] for lv in doc["levels"]} == {"r4"}
    assert doc["storeys"]["ground_from_typical"] is True and doc["storeys"]["count"] == 4
    assert rec["built"] == rec["open_point"]["default"]


def test_a_ground_plan_is_never_merged_into_the_typical_floor_it_looks_like(tmp_path):
    # the ground plan of block B has the outline of its typical floor: it keeps its own layout
    doc = read(tmp_path)
    assert use_of(doc)["r1"] == ("read", "L0") and doc["blocks"]["merged"] == []


def test_a_bad_block_in_the_brief_is_refused_by_the_brief_and_the_drawing_is_read_by_the_evidence(tmp_path):
    d = two_blocks(tmp_path, {"blocks": {"build": "Z"}})
    doc = SH.run(d, tmp_path / "out", no_ai=True).doc
    assert doc["blocks"]["built"] == "B" and doc["blocks"]["built_by"] == "code"
    got = BR.load_brief(d)
    assert got["values"]["blocks"]["build"] == "Z"        # a tag the drawing does not hold is kept as given and not found
    got = BR.load_brief(two_blocks(tmp_path, {"blocks": {"build": "ABCDE"}}, "q"))
    assert got["values"]["blocks"]["build"] is None and any("blocks.build" in w for w in got["warnings"])


def test_the_architects_answer_names_the_block_when_the_brief_does_not(tmp_path):
    d = two_blocks(tmp_path)
    (d / "architect_answers.json").write_text(json.dumps({"answers": {BK.OPEN_POINT_KEY: {
        "option": "build_block", "params": {"block": "A"}, "by": "user"}}}), encoding="utf-8")
    rec = SH.run(d, tmp_path / "out", no_ai=True).doc["blocks"]
    assert rec["built"] == "A" and rec["built_by"] == "architect"


def test_a_drawing_that_names_one_block_is_read_as_before(tmp_path):
    rows = [("ZEMİN KAT PLANI", "A", A, (500, 2500)), ("1. KAT PLANI", "A", A, (2500, 2500)), ("2. KAT PLANI", "A", A, (500, 800))]
    doc = read(tmp_path, rows)
    assert "blocks" not in doc and (doc["storeys"] or {}).get("blocks") is None
    assert [lv["id"] for lv in doc["levels"]] == ["L0", "L1", "L2"] and all(v[0] == "read" for v in use_of(doc).values())
    rows = [("ZEMİN KAT PLANI", "A", A, (500, 2500), False, False), ("1. KAT PLANI", "B", B, (2500, 2500), False, False)]
    doc = read(tmp_path, rows, name="none")
    assert "blocks" not in doc and all(v[0] == "read" for v in use_of(doc).values())


# ---------------------------------------------------------------------------------------------------------------- (b)
def test_a_plan_without_a_title_takes_the_block_whose_table_and_outline_agree(tmp_path):
    # the ground plan has no block title and no table: its gross area (14 x 8 m = block B's ground area 112) and its outline
    # both say block B; never block A
    b = dict(B, ground=112)
    rows = [("ZEMİN KAT PLANI", "B", b, (500, 2500), False, False), ("1. KAT PLANI", "A", A, (2500, 2500)),
            ("2. KAT PLANI", "B", b, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))]
    rec = read(tmp_path, rows)["blocks"]
    row = next(x for x in rec["plans"] if x["region"] == "r1")
    assert row["block"] == "B" and row["decided_by"] == "code" and row["method"] == "area_table+outline"
    assert row["margin"] >= BK.BUILTIN["margin_min"] and row["reason"] and row["role"] == "ground"
    assert rec["built"] == "B"


def test_a_plan_no_block_claims_and_that_fits_no_block_is_left_out_not_stacked(tmp_path):
    odd = dict(w=2400.0, d=1200.0, ground=300, typical=300)          # 24 x 12 m: no block's table, no block's size
    rows = [("ZEMİN KAT PLANI", "B", odd, (500, 4400), False, False), ("1. KAT PLANI", "A", A, (2500, 2500)),
            ("2. KAT PLANI", "B", B, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))]
    doc = read(tmp_path, rows)
    rec = doc["blocks"]
    row = next(x for x in rec["plans"] if x["region"] == "r1")
    assert row["block"] is None and row["decided_by"] == "undecided" and row["reason"] and row["built"] is False
    assert rec["undecided"] == ["r1"] and [x["region"] for x in rec["left_out"]] == ["r1"]
    assert use_of(doc)["r1"][0] == "ignored"                          # left out and listed, never dropped silently
    region = next(r for r in doc["regions"] if r["id"] == "r1")
    assert "fits no block" in region["ignored_reason"] and region["ignored_reason"].startswith(ST.OTHER_BLOCK)
    assert "r1" in rec["typical"][0].get("left_out", []) and "r1" in rec["typical"][0]["reason"]
    assert "L0" in rec["typical"][0]["inferred"]
    assert CT.check_blocks(rec) == []


def test_the_brief_or_the_answer_keeps_a_plan_that_fits_no_block_in_the_stack(tmp_path):
    odd = dict(w=2400.0, d=1200.0, ground=300, typical=300)
    rows = [("ZEMİN KAT PLANI", "B", odd, (500, 4400), False, False), ("1. KAT PLANI", "A", A, (2500, 2500)),
            ("2. KAT PLANI", "B", B, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))]
    doc = read(tmp_path, rows, brief={"blocks": {"build": "A"}})
    rec = doc["blocks"]
    assert rec["built_by"] == "brief" and rec["undecided"] == ["r1"] and rec["left_out"] == []
    kept = next(x for x in rec["plans"] if x["region"] == "r1")
    assert kept["kept_by"] == "brief" and kept["truth_role"] == "brief_input" and CT.check_blocks(rec) == []
    assert use_of(doc)["r1"][0] == "read" and "kept because the choice is the brief" in rec["open_point"]["question"]


def test_the_storey_of_a_left_out_plan_is_the_typical_floor_repeated_in_the_building(tmp_path):
    from wenart.ingest import pipeline as P

    odd = dict(w=2400.0, d=1200.0, ground=300, typical=300)
    d = project(tmp_path, [("ZEMİN KAT PLANI", "B", odd, (500, 4400), False, False), ("1. KAT PLANI", "A", A, (2500, 2500)),
                           ("2. KAT PLANI", "B", B, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))])
    out = tmp_path / "pipe_odd"
    out.mkdir()
    P.run_project(d, out, no_ai=True)
    b = json.loads((out / "building.json").read_text(encoding="utf-8"))
    st = b["level_inference"]["storeys"]
    ground = next(i for i in st["inferred"] if i["level_id"] == "L0")
    assert ground["how"] == "block" and ground["left_out"] == "r1" and "r1" in ground["reason"]
    assert CT.check_building(b) == []
    def width(lid):
        xs = [p[0] for w in b["walls"] if w["level_id"] == lid and w.get("exterior") for p in (w["start"], w["end"])]
        return round(max(xs) - min(xs), 1)
    assert width("L0") <= width("L1") + 0.5 and width("L1") == width("L2") == width("L3") == 10.0     # no overhang of the odd plan


def test_two_titles_in_one_plan_are_no_block(tmp_path):
    d = two_blocks(tmp_path)
    out = SH.run(d, tmp_path / "o", no_ai=True)
    plans = {r.id: r for r in out.regions}
    both = [(BK.tag_of(t.text), t, "two.dxf") for r in (plans["r1"], plans["r2"]) for t in r.texts if BK.tag_of(t.text)]
    p = BK.params()
    tag, method, margin, _ev = BK.plan_title(plans["r1"], both, p)
    assert tag == "B" and method in ("title", "title_near")
    both.append(("A", next(t for tg, t, f in both if tg == "A"), "two.dxf"))
    inside = [(tg, SimpleNamespace(point=(plans["r1"].box[0] + 10, plans["r1"].box[1] + 10)), "two.dxf") for tg in ("A", "B")]
    assert BK.plan_title(plans["r1"], inside, p)[:2] == (None, "ambiguous")


# ---------------------------------------------------------------------------------------------------- the pure choice
def rows_of(spec):
    return [{"region": f"r{i}", "block": b, "level_order": o, "role": role} for i, (b, o, role) in enumerate(spec)]


def blocks_of(rows):
    tags = sorted({r["block"] for r in rows})
    return [{"tag": t, "plans": [r["region"] for r in rows if r["block"] == t]} for t in tags]


def test_the_block_with_the_most_plans_is_built_then_the_one_with_a_ground_plan_then_the_first_tag():
    rows = rows_of([("A", 1, "typical"), ("A", 2, "typical"), ("B", 3, "typical")])
    got = BK.choose(blocks_of(rows), rows, {}, {})
    assert got["tag"] == "A" and got["by"] == "code" and got["margin"] == pytest.approx(1 / 3, abs=0.01)
    rows = rows_of([("A", 1, "typical"), ("B", 0, "ground")])
    got = BK.choose(blocks_of(rows), rows, {}, {})
    assert got["tag"] == "B" and got["margin"] == 0.0 and "ground plan" in got["reason"]
    rows = rows_of([("A", 1, "typical"), ("B", 2, "typical")])
    assert BK.choose(blocks_of(rows), rows, {}, {})["tag"] == "A"
    brief = BK.choose(blocks_of(rows), rows, {"blocks": {"build": " b "}}, {})
    assert brief["tag"] == "B" and brief["by"] == "brief"
    ans = BK.choose(blocks_of(rows), rows, {}, {BK.OPEN_POINT_KEY: {"params": {"block": "B"}}})
    assert ans["tag"] == "B" and ans["by"] == "architect"


def test_an_area_decides_only_inside_its_match_with_a_margin_to_the_next_block():
    p = BK.params()
    tabs = {"A": {"ground": 172.0, "typical": 253.0}, "B": {"ground": 206.0, "typical": 289.0}}
    assert BK.by_area({"gross_m2": 291.0}, tabs, p)[0] == "B"
    assert BK.by_area({"gross_m2": 254.0}, tabs, p)[0] == "A"
    assert BK.by_area({"gross_m2": 600.0}, tabs, p)[0] is None            # no block's
    close = {"A": {"ground": None, "typical": 100.0}, "B": {"ground": None, "typical": 102.0}}
    tag, margin, why = BK.by_area({"gross_m2": 101.0}, close, p)
    assert tag is None and margin < p["margin_min"] and "alike" in why


# -------------------------------------------------------------------------------------------- (f) record and contract
def test_the_record_keeps_its_contract_and_reaches_the_building_and_the_self_check(tmp_path):
    from wenart.ingest import pipeline as P

    d = two_blocks(tmp_path)
    out = tmp_path / "pipe"
    out.mkdir()
    P.run_project(d, out, no_ai=True)
    b = json.loads((out / "building.json").read_text(encoding="utf-8"))
    rec = b["level_inference"]["storeys"]["blocks"]
    assert rec["built"] == "B" and CT.check_building(b) == [] and CT.check_blocks(rec) == []
    assert [lv["id"] for lv in b["levels"]] == ["L0", "L1", "L2"]
    # the plan above the ground floor is one drawing: every upper storey has the outline of the typical floor
    def box(lid):
        xs = [p[0] for w in b["walls"] if w["level_id"] == lid and w.get("exterior") for p in (w["start"], w["end"])]
        ys = [p[1] for w in b["walls"] if w["level_id"] == lid and w.get("exterior") for p in (w["start"], w["end"])]
        return tuple(round(v, 2) for v in (min(xs), min(ys), max(xs), max(ys)))
    assert box("L1") == box("L2") and round(box("L1")[2] - box("L1")[0], 1) == 14.0
    found = block_findings(b)
    assert [f["check"] for f in found] == ["RC6", "RC6"] and all(f["severity"] == "major" for f in found)
    assert "another block" in found[0]["message"] and "N1b:block" in found[0]["message"]
    from wenart.ingest import completion as CP

    text = "\n".join(inferred_lines(CP.summary(b)))
    assert "### Blocks" in text and "another block, not built" in text and "N1b:block" in text
    report = (tmp_path / "out_p" / "sheets_report.md")
    SH.run(d, tmp_path / "out_p", no_ai=True)
    assert "## Blocks" in report.read_text(encoding="utf-8")


def test_the_contract_refuses_a_record_that_hides_what_it_decided():
    rec = {"rule": "block_identity", "tags": ["A", "B"], "built": "B", "built_by": "code", "built_reason": "most plans",
           "built_margin": 0.0, "levels_count": 4,
           "plans": [{"region": "r1", "block": "B", "decided_by": "title", "margin": 1.0, "reason": "title", "built": True},
                     {"region": "r2", "block": "A", "decided_by": "title", "margin": 1.0, "reason": "title", "built": False}],
           "not_built": [{"region": "r2", "block": "A", "reason": "another block, not built"}], "typical": [],
           "open_point": {"key": BK.OPEN_POINT_KEY, "default": "B", "options": ["A", "B"], "question": "which?"}}
    assert CT.check_blocks(rec) == [] and CT.check_blocks(None) == []
    bad = json.loads(json.dumps(rec))
    bad["plans"][1].pop("reason")
    bad["plans"][0]["decided_by"] = "guess"
    bad["not_built"][0]["block"] = "B"
    bad["open_point"]["default"] = "A"
    problems = CT.check_blocks(bad)
    assert any("reason is missing" in p for p in problems) and any("decided_by" in p for p in problems)
    assert any("not_built/0" in p for p in problems) and any("open_point" in p for p in problems)


def test_the_storey_question_says_the_count_comes_from_a_plan_level_mapping_that_mixed_blocks():
    rec = {"tags": ["A", "B"], "built": "A", "plans": [
        {"region": "r1", "block": "A", "built": True}, {"region": "r2", "block": "B", "built": False, "reason": "another block"},
        {"region": "r3", "block": None, "built": False, "fit_reason": "6.9 % off B, 24 % off A: fits no block"}]}
    st = {"count": 4, "rule": "plan_levels", "confidence": 0.75, "inferred": [{"level_id": "L2", "built": True}], "blocks": rec,
          "open_point": {"key": "N1:storeys", "default": 4, "options": [3, 4], "severity": "minor", "question": "How many storeys"}}
    b = {"levels": [], "rooms": [], "walls": [], "openings": [], "level_inference": {"storeys": st}}
    a = ASTO.review(b)["answers"][0]
    for text in (a["found"], a["ask"]):
        assert "brief's plan-level mapping" in text and "plans of several blocks (A, B)" in text and "no drawn rung" in text, text
    assert "r3 is left out (6.9 % off B, 24 % off A: fits no block)" in a["ask"] and "r2 is block B (another block)" in a["ask"]
    st["rule"] = "section"                                                              # a drawn rung: no such sentence
    assert "plan-level" not in ASTO.review(b)["answers"][0]["ask"]
    st["rule"], st["blocks"] = "plan_levels", None                                      # one block: none either
    assert "plan-level" not in ASTO.review(b)["answers"][0]["ask"]


def test_the_architect_asks_which_block_and_records_the_answer():
    rec = {"tags": ["A", "B"], "built": "B", "built_by": "code", "built_reason": "most plans",
           "blocks": [{"tag": "A", "plans": ["r2"]}, {"tag": "B", "plans": ["r1", "r3"]}], "not_built": [{"region": "r2"}],
           "open_point": {"key": BK.OPEN_POINT_KEY, "default": "B", "options": ["A", "B"], "severity": "major",
                          "question": "Which block should be built?"}}
    b = {"levels": [], "rooms": [], "walls": [], "openings": [], "level_inference": {"storeys": {"count": 4, "blocks": rec}}}
    q = ASTO.review_block(b)
    a = q["answers"][0]
    assert q["id"] == "N1b" and q["severity"] == "major" and a["open"] and a["default"] == "keep" and a["element"] == "block"
    assert {o["choice"] for o in a["options"]} == {"keep", "build_block:A"}
    from wenart.blender import architect_actions as AA

    done = AA.apply_answers(b, {BK.OPEN_POINT_KEY: {"option": "build_block", "params": {"block": "A"}, "by": "user"}})
    assert done[0]["ok"] and rec["answer"]["block"] == "A"
    assert ASTO.review_block(b)["answers"][0]["open"] is False
    bad = AA.apply_answers(b, {BK.OPEN_POINT_KEY: {"option": "build_block", "params": {"block": "Z"}, "by": "user"}})
    assert not bad[0]["ok"]
    assert ASTO.review_block({"level_inference": {}}) is None


# ---------------------------------------------------------------------------------------------------------------- (g)
def test_the_thresholds_are_the_ones_of_the_defaults_file():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["block_reading"] == BK.BUILTIN and BK.params() == BK.BUILTIN
    assert data["brief"]["blocks"] == {"build": None}


def test_a_size_decides_a_plan_whose_block_has_no_table():
    p = BK.params()
    titled = {"A": [(10.0, 8.0)], "B": [(14.0, 8.0)]}
    assert BK.by_size({"long_m": 14.2, "short_m": 8.1}, titled, p)[0] == "B"
    assert BK.by_size({"long_m": 24.0, "short_m": 12.0}, titled, p)[0] is None
    assert BK.by_size({"long_m": None, "short_m": None}, titled, p)[0] is None


def test_plans_of_one_typical_floor_stand_for_the_run_and_the_storeys_between_take_it_repeated(tmp_path):
    def plan(rid, order):
        r = SimpleNamespace(id=rid, use="read", file="a.dxf", level={"order": order, "label": f"{order}. Kat", "id": f"L{order}",
                                                                     "kind": "floor", "method": "title"})
        r._outline_metres = shp_box(0.0, 0.0, 10.0, 8.0)
        r.metres_per_unit, r.ents = 1.0, []
        return r
    kept = [plan("r1", 1), plan("r2", 3)]
    runs, merged = BK.typical_runs(kept, BK.params(), {})
    assert [{k: v for k, v in m.items() if k != "frame"} for m in merged] == [{"region": "r1", "into": "r2", "level_id": "L1"}]
    assert runs[0]["orders"] == [1, 2, 3] and "no room label" in merged[0]["frame"]["reason"]     # round M2: a bare rectangle has four fits
    assert kept[0].use == "ignored" and kept[1].level["typical"]["ids"] == ["L1", "L2", "L3"]
    assert kept[1].level["typical"]["inferred"] == ["L2"] and kept[1].level["typical"]["how"] == "block"
    # a ground plan stays: nothing merges into it
    ground, up = plan("g", 0), plan("u", 2)
    runs, merged = BK.typical_runs([ground, up], BK.params(), {}, frozenset({"g"}))
    assert merged == [] and runs[0]["orders"] == [1, 2] and ground.level.get("typical") is None


# ----------------------------------------------------------------------------------- review pass 1 of S1 (13 Dec 2026)
def test_a_ground_plan_is_matched_only_to_ground_areas_and_an_upper_plan_to_typical_areas():
    # real19's numbers: the untitled ground plan is 304.5 m2; the blocks' areas are 172 / 206 (ground) and 253 / 289 (typical)
    p = BK.params()
    tabs = {"A": {"ground": 172.0, "typical": 253.0}, "B": {"ground": 206.0, "typical": 289.0}}
    tag, margin, why = BK.by_area({"gross_m2": 304.5}, tabs, p, ground=True)
    assert tag is None and "ground plan" in why and "% off" in why          # 48 % off B's ground area: no block
    assert BK.by_area({"gross_m2": 304.5}, tabs, p, ground=False)[0] == "B"   # as an upper plan it would be B's typical floor
    assert BK.by_area({"gross_m2": 206.0}, tabs, p, ground=True)[0] == "B"
    assert BK.by_area({"gross_m2": 206.0}, tabs, p, ground=False)[0] is None   # an upper plan is never a ground area
    assert BK.by_area({"gross_m2": 174.0}, tabs, p, ground=False)[0] is None


def test_a_ground_plan_whose_area_fits_the_other_blocks_typical_area_and_whose_size_fits_a_block_stays_undecided(tmp_path):
    # real19-shaped: ground plan of 14.5 x 8 m (116 m2: 11.5 % off B's typical 104, 29 % off B's ground 90); its outline is B's
    # (3.5 % off) but the area says no block for a ground plan: area and size do not agree, so it is undecided
    odd = dict(w=1450.0, d=800.0, ground=90, typical=104)
    rows = [("ZEMİN KAT PLANI", "B", odd, (500, 4400), False, False), ("1. KAT PLANI", "A", A, (2500, 2500)),
            ("2. KAT PLANI", "B", B, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))]
    doc = read(tmp_path, rows)
    rec = doc["blocks"]
    row = next(x for x in rec["plans"] if x["region"] == "r1")
    assert row["block"] is None and row["decided_by"] == "undecided" and "do not name the same block" in row["reason"]
    assert rec["built"] == "A" and rec["built_by"] == "code"                # block A has two plans, block B one
    assert rec["undecided"] == ["r1"] and rec["undecided_misfit"] == ["r1"] and row["built"] is False
    assert row["fits_built"] is False and "does not fit the stack" in row["fit_reason"]
    assert CT.check_blocks(rec) == []


def test_an_undecided_plan_that_does_not_fit_the_built_block_is_a_major_finding_and_named_in_the_question(tmp_path):
    odd = dict(w=2400.0, d=1200.0, ground=300, typical=300)
    rows = [("ZEMİN KAT PLANI", "B", odd, (500, 4400), False, False), ("1. KAT PLANI", "A", A, (2500, 2500)),
            ("2. KAT PLANI", "B", B, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800))]
    rec = read(tmp_path, rows)["blocks"]
    assert rec["undecided_misfit"] == ["r1"] and "r1" in rec["open_point"]["question"]
    assert "left out, not stacked" in rec["open_point"]["question"]
    b = {"level_inference": {"storeys": {"blocks": rec}}}
    found = [f for f in block_findings(b) if f.get("region") == "r1"]
    assert len(found) == 1 and found[0]["severity"] == "major" and "left out" in found[0]["message"]
    kept = json.loads(json.dumps(rec))               # the choice was the user's: the plan stays in the stack, still major
    kept["plans"][0]["built"] = True
    again = [f for f in block_findings({"level_inference": {"storeys": {"blocks": kept}}}) if f.get("region") == "r1"]
    assert again[0]["severity"] == "major" and "stacked into block" in again[0]["message"]
    # a plan whose outline fits the built block stays a minor finding
    fits = json.loads(json.dumps(rec))
    fits["plans"][0]["fits_built"] = True
    assert [f["severity"] for f in block_findings({"level_inference": {"storeys": {"blocks": fits}}})
            if f.get("region") == "r1"] == ["minor"]


@pytest.mark.parametrize("text", ["BINA H=12.50", "BINA : 4 KATLI", "BLOK 20 CM", "GAZBETON BLOK 20 CM", "BINA H 12.50",
                                  "BLOCK H=3.00", "BAU 2.50 M"])
def test_a_note_that_carries_a_block_word_is_no_block_title(text):
    assert BK.tag_of(text) is None


def test_the_block_words_are_the_shared_word_table_and_one_name_rule_names_the_typical_floor():
    from wenart import textfold as TF

    assert "BLOK" in TF.BLOCK_TITLE_WORDS and all(w in BK._WORDS for w in TF.BLOCK_TITLE_WORDS)
    assert ST.typical_name("Ground Floor") == "Normal Kat" and ST.typical_name("1st Floor") == "Typical Floor"
    assert ST.typical_name("1. KAT PLANI") == "Normal Kat" and ST.typical_name("ZEMİN KAT") == "Normal Kat"
    assert BK.OTHER_BLOCK is ST.OTHER_BLOCK


def test_the_contract_checks_the_merged_the_moved_the_undecided_and_the_agents_model():
    rec = {"rule": "block_identity", "tags": ["A", "B"], "built": "B", "built_by": "code", "built_reason": "most plans",
           "built_margin": 0.0, "levels_count": 4,
           "plans": [{"region": "r1", "block": "B", "decided_by": "agent", "margin": 0.5, "reason": "x", "built": True,
                      "model": "m", "round": 1},
                     {"region": "r2", "block": "A", "decided_by": "title", "margin": 1.0, "reason": "title", "built": False}],
           "not_built": [{"region": "r2", "block": "A", "reason": "another block, not built"}], "typical": [],
           "merged": [{"region": "r1", "into": "r2", "level_id": "L1"}], "levels_moved": [{"region": "r1", "was": "L0", "now": "L1"}],
           "undecided": [], "blocks": [{"tag": "B", "plans": ["r1"]}, {"tag": "A", "plans": ["r2"]}],
           "open_point": {"key": BK.OPEN_POINT_KEY, "default": "B", "options": ["A", "B"], "question": "which?"}}
    assert CT.check_blocks(rec) == []
    bad = json.loads(json.dumps(rec))
    bad["plans"][0].pop("model")
    bad["merged"][0]["into"] = "r9"
    bad["levels_moved"][0].pop("now")
    bad["undecided"] = ["r7"]
    bad["blocks"][0]["plans"] = ["r8"]
    problems = "\n".join(CT.check_blocks(bad))
    for key in ("model and the round", "merged/0", "levels_moved/0", "undecided", "blocks/0"):
        assert key in problems, (key, problems)


# ------------------------------------------------------------------------------- the representative copy and its labels
def copies_project(tmp_path, lower, upper, name="c"):
    """One block of two copies of one typical floor, the 1st storey with the room labels ``lower``, the 3rd with ``upper``."""
    return project(tmp_path, [("ZEMİN KAT PLANI", "A", A, (500, 2500), True, True), ("1. KAT PLANI", "A", A, (2500, 2500), True, True, lower),
                              ("2. KAT PLANI", "B", B, (500, 800)), ("3. KAT PLANI", "A", A, (2500, 800), True, True, upper)], None, name)


def test_the_representative_copy_is_the_one_with_the_most_labelled_rooms(tmp_path):
    from wenart.ingest import pipeline as P

    d = copies_project(tmp_path, LABELS, ())              # the lower copy is labelled, the higher one is not
    doc = SH.run(d, tmp_path / "out_c", no_ai=True).doc
    rec = doc["blocks"]
    assert rec["built"] == "A" and rec["typical"][0]["region"] == "r2" and rec["typical"][0]["merged"] == ["r4"]   # not the highest
    assert use_of(doc)["r4"][0] == "ignored" and use_of(doc)["r2"][0] == "read"
    out = tmp_path / "pipe_c"
    out.mkdir()
    P.run_project(d, out, no_ai=True)
    b = json.loads((out / "building.json").read_text(encoding="utf-8"))
    named = {lv: sorted({r["label"] for r in b["rooms"] if r["level_id"] == lv and r.get("label")}) for lv in ("L1", "L2", "L3")}
    assert all(any("alon" in x or "ALON" in x for x in names) for names in named.values()), named   # the labels reach every storey
    assert CT.check_building(b) == [] and CT.check_blocks(b["level_inference"]["storeys"]["blocks"]) == []


def test_the_labels_of_a_copy_are_carried_into_the_representative_where_it_lacks_them(tmp_path):
    from wenart.ingest import pipeline as P

    lower = (("SALON", 0.25, 0.5), ("MUTFAK", 0.75, 0.5))                 # the lower copy names the right-hand room, the higher one does not
    upper = (("SALON", 0.25, 0.5), ("BANYO", 0.25, 0.85))                 # a tie in labels: the highest copy is the representative
    d = copies_project(tmp_path, lower, upper, "c2")
    doc = SH.run(d, tmp_path / "out_c2", no_ai=True).doc
    region = next(r for r in doc["regions"] if r["id"] == "r4")
    carried = region["carried_texts"]
    assert [c["text"].split()[0] for c in carried] == ["MUTFAK"]     # only what the representative lacks (its SALON is its own)
    c = carried[0]
    assert c["from_region"] == "r2" and c["into_region"] == "r4" and c["method"] == "copy_plan" and c["label"] == "inferred"
    assert c["evidence"]["source_plan"] == "r2" and c["evidence"]["method"] == "inferred"
    assert CT.check_carried_texts(carried) == []
    box = region["box"]
    assert box[0] <= c["box"][0] and c["box"][2] <= box[2] and box[1] <= c["box"][1] and c["box"][3] <= box[3]   # in its own frame
    assert doc["blocks"]["typical"][0]["carried_labels"][0]["from_region"] == "r2"
    assert "carried" in doc["blocks"]["typical"][0]["reason"] and CT.check_blocks(doc["blocks"]) == []
    out = tmp_path / "pipe_c2"
    out.mkdir()
    P.run_project(d, out, no_ai=True)
    b = json.loads((out / "building.json").read_text(encoding="utf-8"))
    assert any("carried from r2" in w for w in b.get("warnings") or [])
    for lv in ("L1", "L2", "L3"):                                          # the carried name reaches every storey of the typical floor
        assert any("utfak" in (r.get("label") or "").lower() for r in b["rooms"] if r["level_id"] == lv), \
            (lv, [r.get("label") for r in b["rooms"] if r["level_id"] == lv])


def test_a_carried_label_record_the_contract_refuses_is_named():
    good = {"id": "copy_plan:r1:T1", "text": "MUTFAK", "box": [0.0, 0.0, 1.0, 0.2], "height": 0.15, "rotation_deg": 0.0,
            "from_region": "r1", "from_entity": "T1", "into_region": "r3", "method": "copy_plan", "label": "inferred",
            "evidence": {"method": "inferred", "source_plan": "r1"}}
    assert CT.check_carried_texts([good]) == []
    bad = dict(good, method="vector", evidence={"method": "vector"}, box=[0.0, 1.0])
    problems = "\n".join(CT.check_carried_texts([bad]))
    assert "box" in problems and "copy_plan" in problems and "source plan" in problems


# ----------------------------------------------------------------------------------- review pass 2 of S1 (13 Dec 2026)
def test_two_titles_of_one_tag_at_one_distance_do_not_crash_the_title_search():
    # real14: a title and the same title from a block definition, both outside the plan at the same distance
    from types import SimpleNamespace as N

    r = N(id="r1", file="f", box=(0, 0, 100, 100), metres_per_unit=0.01)
    t1 = N(text="A BLOK", point=(50, 150), height=10, entity="TEXT:1", box=(40, 145, 60, 155), id="TEXT:1")
    t2 = N(text="A BLOK", point=(50, 150), height=12, entity="TEXT:2", box=(40, 145, 60, 155), id="TEXT:2")
    tag, method, margin, ev = BK.plan_title(r, [("A", t1, "f"), ("A", t2, "f")], BK.params())
    assert tag == "A" and method == "title_near" and ev


@pytest.mark.parametrize("text", ["A-B BLOK", "A+B BLOK", "A/B BLOK", "A VE B BLOK", "A, B BLOK", "BLOK A-B", "BLOK A VE B",
                                  "A BLOK - B BLOK", "A-B BLOK BODRUM KAT PLANI"])
def test_a_title_that_names_several_blocks_is_a_shared_plans_title(text):
    assert BK.tags_of(text) == ["A", "B"] and BK.tag_of(text) == "A+B"


@pytest.mark.parametrize("text,tag", [("A-BLOK NORMAL KAT PLANI", "A"), ("C BLOK BODRUM KAT PLANI", "C"), ("B BLOK 19581", "B"),
                                      ("2-3 BLOK", "2+3")])
def test_a_hyphen_before_the_block_word_is_no_second_tag(text, tag):
    assert BK.tag_of(text) == tag


@pytest.mark.parametrize("text,tags", [("KAT 1-2 BLOK A", ["A"]), ("1-2 KAT BLOK B", ["B"]), ("BLOK 1/100", []), ("BLOK 1/50", []),
                                       ("SCALE 1/100 BLOK B", ["B"]), ("BLOK 2/3", ["2", "3"]), ("2-3 BLOK", ["2", "3"]),
                                       ("BLOK 2", ["2"]), ("1. BLOK", ["1"]),
                                       ("1. BLOK A TIPI KAT PLANI", ["1"]), ("2. BLOK B TIPI NORMAL KAT", ["2"]), ("1 BLOK A-B TIPI", ["1"]),
                                       ("FLOOR 3 BLOCK C", ["C"]), ("3. KAT BLOK 2", ["2"]), ("A BLOK B TIPI", ["A"]),
                                       ("ZEMİN KAT 1. BLOK PLANI", ["1"]), ("NORMAL KAT 2 BLOK", ["2"]), ("BODRUM KAT 1-2 BLOK", ["1", "2"]),
                                       ("1. BLOK A TİPİ KAT PLANI", ["1"])])
def test_a_storey_range_and_a_drawing_scale_are_no_block_tags(text, tags):
    assert BK.tags_of(text) == tags


def test_a_plan_shared_by_two_blocks_belongs_to_each_and_stays_with_the_one_built(tmp_path):
    shared = dict(w=1800.0, d=800.0, ground=150, typical=150)               # 18 x 8 m = 144 m2: the sum of A's 60 and B's 90 ground areas
    rows = [("BODRUM KAT PLANI", "A-B", shared, (500, 4400), True, False), ("ZEMİN KAT PLANI", "A", A, (2500, 2500)),
            ("1. KAT PLANI", "A", A, (2500, 800)), ("2. KAT PLANI", "B", B, (500, 800))]
    for brief, built in ((None, "A"), ({"blocks": {"build": "B"}}, "B")):
        doc = read(tmp_path, rows, brief=brief, name=f"sh{built}")
        rec = doc["blocks"]
        row = next(x for x in rec["plans"] if x["region"] == "r1")
        assert rec["built"] == built and row["shared"] == ["A", "B"] and row["block"] is None and row["decided_by"] == "title"
        assert row["built"] is True and use_of(doc)["r1"][0] == "read"        # the shared basement stays with either block
        assert "r1" not in [n["region"] for n in rec["not_built"]] and "r1" not in rec["undecided"]
        assert all("r1" in b["plans"] for b in rec["blocks"])
        assert row["role"] == "ground", row                                  # its area is compared with the sum of the blocks' areas
        assert CT.check_blocks(rec) == []
        # S1 of pass 3: the shared plan is built whole; the part outside the built block's outline is recorded, not cut
        lo, hi = {"A": (0.4, 0.6), "B": (0.1, 0.3)}[built]                     # 18 x 8 m against 10 x 8 m (A) or 14 x 8 m (B)
        assert lo <= row["outside_built_share"] <= hi and row["outside_built_m2"] > 20.0, row
        assert "stands outside" in row["outside_built_reason"] and row["built"] is True
        found = [f for f in block_findings({"level_inference": {"storeys": {"blocks": rec}}}) if "shared by blocks A, B" in f["message"]]
        assert len(found) == 1 and found[0]["check"] == "RC6" and found[0]["severity"] == "minor" and row["outside_built_reason"] in found[0]["message"]
        assert "r1 is shared by blocks A, B" in rec["open_point"]["question"] or not rec["undecided"] and "outline" in rec["open_point"]["question"]
    assert BK.is_shared(row)


def test_the_outside_reason_says_what_is_the_other_blocks_and_what_belongs_to_no_block(tmp_path):
    big = dict(w=3000.0, d=1000.0, ground=300, typical=300)                 # 30 x 10 m = 300 m2, larger than A (80) + B (112) together
    rows = [("BODRUM KAT PLANI", "A-B", big, (500, 4400), True, False), ("ZEMİN KAT PLANI", "A", A, (2500, 2500)),
            ("1. KAT PLANI", "A", A, (2500, 800)), ("2. KAT PLANI", "B", B, (500, 800))]
    rec = read(tmp_path, rows, name="shbig")["blocks"]
    row = next(x for x in rec["plans"] if x["region"] == "r1")
    assert row["outside_built_unowned_m2"] > 50.0 and "belong to no block" in row["outside_built_reason"], row
    assert "larger than the blocks it names" in row["outside_built_reason"] and "the part that is" not in row["outside_built_reason"]
    assert "belong to no block" in rec["open_point"]["question"] and CT.check_blocks(rec) == []
    fitting = read(tmp_path, [("BODRUM KAT PLANI", "A-B", dict(w=1800.0, d=800.0, ground=150, typical=150), (500, 4400), True, False)]
                   + rows[1:], name="shfit2")["blocks"]
    row2 = next(x for x in fitting["plans"] if x["region"] == "r1")
    assert "unowned" not in str(row2.keys()) and "other block" not in row2["outside_built_reason"].replace("the other block(s)", "")
    assert "the part that is block(s) B's" in row2["outside_built_reason"]


def test_outside_built_at_zero_and_when_nothing_can_be_measured(plain_rooms):
    p = BK.params()
    a = _flat("a", [], outline=(10.0, 8.0))
    same = _flat("same", [], outline=(10.0, 8.0))
    out = BK.outside_built(same, [a], p, ("B", 112.0))
    assert out["outside_m2"] == 0.0 and out["unowned_m2"] is None
    assert "nothing of it stands outside" in out["reason"] and "other block" not in out["reason"] and "block(s)" not in out["reason"]
    assert "not known" in BK.outside_built(_flat("w", [], outline=(18.0, 8.0)), [a], p, None)["reason"]
    none = _flat("n", [])
    none._outline_metres = None
    assert BK.outside_built(none, [a], p) is None and BK.outside_built(same, [none], p) is None


def test_nothing_measured_is_recorded_and_noted(tmp_path, monkeypatch):
    real = BK.outline_of
    monkeypatch.setattr(BK, "outline_of", lambda r, p=None: None if r.id != "r1" else real(r, p))   # every plan but the shared one: the built block's own plans have no outline
    rows = [("BODRUM KAT PLANI", "A-B", A, (500, 4400), True, False), ("ZEMİN KAT PLANI", "A", A, (2500, 2500)),
            ("1. KAT PLANI", "A", A, (2500, 800)), ("2. KAT PLANI", "B", B, (500, 800))]
    doc = read(tmp_path, rows, name="shnone")
    row = next(x for x in doc["blocks"]["plans"] if x["region"] == "r1")
    assert "outside_built_m2" not in row and "nothing could be measured" in row["outside_built_reason"]
    assert CT.check_blocks(doc["blocks"]) == []


def test_a_shared_plan_that_fits_the_built_block_records_no_outside_part_and_raises_no_finding(tmp_path):
    rows = [("BODRUM KAT PLANI", "A-B", A, (500, 4400), True, False), ("ZEMİN KAT PLANI", "A", A, (2500, 2500)),
            ("1. KAT PLANI", "A", A, (2500, 800)), ("2. KAT PLANI", "B", B, (500, 800))]
    rec = read(tmp_path, rows, name="shfit")["blocks"]
    row = next(x for x in rec["plans"] if x["region"] == "r1")
    assert row["outside_built_share"] <= rec["params"]["size_match"] and CT.check_blocks(rec) == []
    assert not [f for f in block_findings({"level_inference": {"storeys": {"blocks": rec}}}) if "shared by blocks" in f["message"]]


def test_a_shared_plan_alone_does_not_make_two_blocks(tmp_path):
    # one block's plans and one plan titled for two blocks: no second block has a plan of its own
    rows = [("BODRUM KAT PLANI", "A-B", A, (500, 4400)), ("ZEMİN KAT PLANI", "A", A, (2500, 2500)), ("1. KAT PLANI", "A", A, (2500, 800))]
    doc = read(tmp_path, rows, name="alone")
    assert "blocks" not in doc and all(v[0] == "read" for v in use_of(doc).values())


def test_a_shared_plan_not_naming_the_built_block_is_not_built():
    row = {"block": None, "shared": ["A", "B"]}
    assert BK.owns(row, "A") and BK.owns(row, "B") and not BK.owns(row, "C")


def test_the_other_blocks_plans_do_not_set_the_built_blocks_storey_count(tmp_path):
    rows = [("ZEMİN KAT PLANI", "B", B, (500, 4400)), ("1. KAT PLANI", "B", B, (500, 2500)),
            ("2. KAT PLANI", "B", B, (500, 800)), ("4. KAT PLANI", "A", A, (2500, 2500))]
    out = read(tmp_path, rows, brief={"blocks": {"build": "B"}})
    assert out["blocks"]["levels_count"] == 3 and out["storeys"]["count"] == 3
    names = [x["rung"] for x in out["storeys"]["ladder"]]
    assert names.index("plan_levels") > max(names.index(r) for r in ("section", "title", "area_table", "zoning"))   # after the drawn rungs


def _flat(rid, labels, outline=(10.0, 8.0), order=1):
    from types import SimpleNamespace as N

    r = N(id=rid, file="f.dxf", metres_per_unit=1.0, use="read", level={"order": order, "label": f"{order}. Kat", "id": f"L{order}"})
    r._outline_metres = shp_box(0, 0, *outline)
    r.ents = []
    r.texts = [N(id=f"{rid}:{i}", text=t, point=p, box=(p[0] - 0.5, p[1] - 0.2, p[0] + 0.5, p[1] + 0.2), height=0.3, rotation_deg=0.0)
               for i, (t, p) in enumerate(labels)]
    return r


@pytest.fixture
def plain_rooms(monkeypatch):
    monkeypatch.setattr(BK, "room_texts", lambda r: list(r.texts))          # the room-name filter, bypassed for the pure checks


def test_a_copy_drawn_turned_puts_its_labels_on_the_rooms_they_name(plain_rooms):
    rep = _flat("rep", [("SALON", (2.5, 4.0))])
    cp = _flat("cp", [("SALON", (7.5, 4.0)), ("YATAK ODASI", (2.5, 4.0))])        # the same floor turned 180 degrees (labels on the axis)
    out, notes = BK.carry_labels(rep, [cp], BK.params())
    assert [c["text"] for c in out] == ["YATAK ODASI"] and notes == []             # no second SALON in the bedroom
    assert out[0]["transform"]["rotation_deg"] == 180.0 and out[0]["transform"]["shared_labels"] == ["SALON"]
    assert 7.0 <= (out[0]["box"][0] + out[0]["box"][2]) / 2 <= 8.0                  # the east room


def test_one_shared_label_on_the_outlines_symmetry_axis_carries_nothing_and_names_both_fits(plain_rooms):
    rep = _flat("rep", [("HOL", (5.0, 4.0))])                                      # the hall in the middle, the side rooms unlabelled
    cp = _flat("cp", [("HOL", (5.0, 4.0)), ("MUTFAK", (2.0, 4.0))])                # kitchen west, or east if the copy is drawn turned
    tr, agree, why, tied = BK.label_fit(rep, cp, BK.params())
    assert tr is not None and tied is not None and len(agree) == 1                      # two transforms fit the one shared label equally
    out, notes = BK.carry_labels(rep, [cp], BK.params())
    assert out == [] and len(notes) == 1
    assert "ambiguous" in notes[0] and "rotation 0" in notes[0] and "rotation 180" in notes[0] and "MUTFAK" in notes[0], notes
    assert "no label carried" in notes[0] or "nothing" in notes[0]


def test_a_copy_pasted_rectangle_with_a_shared_label_near_its_axis_is_not_a_tie(plain_rooms):
    # the true fit has residual 0; the mirror lands the shared label 1.0 m away (inside carry_near_m, so it agrees too) but is no tie
    rep = _flat("rep", [("SALON", (2.5, 3.5))])
    cp = _flat("cp", [("SALON", (2.5, 3.5)), ("BANYO", (7.5, 6.5))])
    tr, agree, _why, tied = BK.label_fit(rep, cp, BK.params())
    assert tr["rotation_deg"] == 0.0 and tr["mirrored"] is False and tied is None and len(agree) == 1
    out, notes = BK.carry_labels(rep, [cp], BK.params())
    assert [c["text"] for c in out] == ["BANYO"] and notes == []
    two = _flat("rep2", [("SALON", (2.5, 3.6)), ("MUTFAK", (7.5, 4.4))])           # two shared labels 0.4 m off the axis
    cp2 = _flat("cp2", [("SALON", (2.5, 3.6)), ("MUTFAK", (7.5, 4.4)), ("BANYO", (2.5, 6.5))])
    assert BK.label_fit(two, cp2, BK.params())[3] is None
    assert [c["text"] for c in BK.carry_labels(two, [cp2], BK.params())[0]] == ["BANYO"]


def test_two_fits_that_land_every_other_label_alike_are_no_tie(plain_rooms):
    rep = _flat("rep", [("SALON", (2.5, 4.0))])
    cp = _flat("cp", [("SALON", (2.5, 4.0)), ("YATAK ODASI", (7.5, 4.0))])          # mirrored about the axis or not: YATAK lands at (7.5, 4)
    assert BK.label_fit(rep, cp, BK.params())[3] is None
    assert [c["text"] for c in BK.carry_labels(rep, [cp], BK.params())[0]] == ["YATAK ODASI"]


def test_the_label_residual_is_in_the_sort_key_before_the_outline_rms(plain_rooms, monkeypatch):
    rep = _flat("rep", [("SALON", (2.5, 3.5))])
    cp = _flat("cp", [("SALON", (2.5, 3.5))])
    real = BK._transforms

    def mirror_fits_the_outline_better(moving, reference, p):             # the mirror's outline RMS is the lower one, its label residual 1.0 m
        return [dict(t, rms_m=0.001 if t["mirrored"] else 0.12) for t in real(moving, reference, p)]

    monkeypatch.setattr(BK, "_transforms", mirror_fits_the_outline_better)
    tr = BK.label_fit(rep, cp, BK.params())[0]
    assert tr["rotation_deg"] == 0.0 and tr["mirrored"] is False and tr["rms_m"] == 0.12      # residual 0 beats the lower RMS


def test_the_label_fit_of_a_pair_is_computed_once(plain_rooms, monkeypatch):
    rep = _flat("rep", [("SALON", (2.5, 3.0)), ("HOL", (5.0, 6.0))])
    cp = _flat("cp", [("SALON", (2.5, 3.0)), ("HOL", (5.0, 6.0)), ("MUTFAK", (7.5, 3.0))])
    calls = []
    real = BK._transforms
    monkeypatch.setattr(BK, "_transforms", lambda a, b, p: (calls.append(1), real(a, b, p))[1])
    assert BK._copies(rep, cp, BK.params())["copy"] is True
    BK.carry_labels(rep, [cp], BK.params())
    assert len(calls) == 1, calls                                                 # the same pair is fitted once, not once per use


def test_a_mirrored_copy_puts_its_labels_on_the_rooms_they_name(plain_rooms):
    rep = _flat("rep", [("SALON", (2.5, 3.0))])
    cp = _flat("cp", [("SALON", (7.5, 3.0)), ("BANYO", (2.5, 6.0))])               # mirrored about the vertical axis
    out, _notes = BK.carry_labels(rep, [cp], BK.params())
    assert [c["text"] for c in out] == ["BANYO"] and out[0]["transform"]["mirrored"] is True
    cx, cy = (out[0]["box"][0] + out[0]["box"][2]) / 2, (out[0]["box"][1] + out[0]["box"][3]) / 2
    assert 7.0 <= cx <= 8.0 and 5.5 <= cy <= 6.5


def test_nothing_is_carried_when_no_shared_label_agrees(plain_rooms):
    rep = _flat("rep", [("SALON", (2.5, 4.0))])
    cp = _flat("cp", [("MUTFAK", (7.5, 4.0)), ("BANYO", (2.5, 7.0))])               # no label the plans share
    out, notes = BK.carry_labels(rep, [cp], BK.params())
    assert out == [] and len(notes) == 1 and "no label carried" in notes[0]


def test_two_labelled_plans_whose_rooms_do_not_agree_are_not_copies(plain_rooms):
    a = _flat("a", [("SALON", (2.5, 4.0)), ("MUTFAK", (7.5, 4.0))], order=1)
    b = _flat("b", [("YATAK ODASI", (2.5, 4.0)), ("BANYO", (7.5, 4.0))], order=3)   # the same outline, another floor
    c = BK._copies(a, b, BK.params())
    assert c["copy"] is False and "not copies" in c["labels"]
    same = _flat("same", [("SALON", (2.5, 4.0)), ("MUTFAK", (7.5, 4.0))], order=3)
    assert BK._copies(a, same, BK.params())["copy"] is True


def test_the_representative_choice_is_logged_with_the_counts_and_a_tie_names_the_texts(plain_rooms):
    a = _flat("a", [("SALON", (2.5, 4.0)), ("MUTFAK", (7.5, 4.0))], order=1)
    b = _flat("b", [("SALON", (2.5, 4.0)), ("BANYO", (7.5, 4.0))], order=3)         # as many labels, not the same ones
    runs, merged = BK.typical_runs([a, b], BK.params(), {})
    rp = runs[0]["representative"]
    assert rp["region"] == "b" and rp["labelled_rooms"] == {"a": 2, "b": 2} and rp["tie"] is True
    assert rp["tie_texts"] == {"a": ["MUTFAK"], "b": ["BANYO"]} and "highest" in rp["reason"]
    c = _flat("c", [("SALON", (2.5, 4.0))], order=1)
    d = _flat("d", [("SALON", (2.5, 4.0)), ("MUTFAK", (7.5, 4.0))], order=2)
    rp = BK.typical_runs([c, d], BK.params(), {})[0][0]["representative"]
    assert rp["region"] == "d" and rp["tie"] is False and "labels the most rooms" in rp["reason"]


def test_a_carried_label_is_never_a_drawn_text():
    from types import SimpleNamespace as N
    from wenart.ingest.generic import core, labels as LB, model as GM, scale

    assert "inferred" in GM.TEXT_SOURCES
    run = GM.TextRun(id="c", text="MUTFAK", box=(0, 0, 1, 1), height=500.0, source="inferred")
    real = GM.TextRun(id="d", text="SALON", box=(0, 0, 1, 1), height=10.0)
    assert scale._median_text_height(N(texts=[run, real])) == scale._text_height(real)   # the carried height never counts
    assert core._text_evidence(N(file="f", page=1, source_kind="dxf"), run)["method"] == "inferred"
    assert LB._evidence(run, "f", None)[0]["method"] == "inferred"
    carried = GM.TextRun(id="e", text="3.50", box=(0, 0, 1, 1), height=10.0, source="inferred")
    assert scale._median_text_height(N(texts=[carried])) is None


def test_the_sheets_schema_gives_the_block_record_its_required_keys(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((ROOT / "wenart" / "schema" / "sheets.schema.json").read_text(encoding="utf-8"))
    doc = read(tmp_path)
    jsonschema.validate(doc["blocks"], schema["properties"]["blocks"])
    bad = dict(doc["blocks"])
    bad.pop("built_reason")
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bad, schema["properties"]["blocks"])


def test_the_site_plan_check_reads_the_block_record():
    from wenart.reading_check import crossdoc

    rec = {"built": "A", "n_blocks": 2, "tags": ["A", "B"], "open_point": {"key": BK.OPEN_POINT_KEY}}
    b = {"site": {}, "level_inference": {"storeys": {"blocks": rec}}}
    found = crossdoc.rc10(b, {}, ["A BLOK", "B BLOK"])
    assert [f["severity"] for f in found if f["check"] == "RC10"] == ["minor"] and "another block, not built" in found[0]["message"]
    plain = crossdoc.rc10({"site": {}}, {}, ["A BLOK", "B BLOK"])
    assert [f["severity"] for f in plain if f["check"] == "RC10"] == ["major"]


# ---------------------------------------------------------------------------------------------- review pass 4: real08's cost
def _ent(i, box, closed=False):
    from types import SimpleNamespace as N

    stroke = N(closed=closed, pts=[(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3]), (box[0], box[1])] if closed
               else [(box[0], box[1]), (box[2], box[3])])
    return N(id=f"e{i}", box=box, rect=None, strokes=[stroke], layer="L")


def _big_region(n):
    from types import SimpleNamespace as N

    ents = [_ent(i, (10.0 + i % 50, 10.0 + i // 50, 10.5 + i % 50, 10.5 + i // 50), closed=i % 2 == 0) for i in range(n)]
    ents.append(_ent("frame", (0.0, 0.0, 100.0, 100.0), closed=True))
    return N(ents=ents, geometry_box=(0.0, 0.0, 100.0, 100.0))


def test_the_enclosing_outline_test_is_not_quadratic_in_the_entities(monkeypatch):
    from wenart.sheets import register as RG

    calls = []
    real = RG._ends_on
    monkeypatch.setattr(RG, "_ends_on", lambda o, b, rel=0.005: (calls.append(1), real(o, b, rel))[1])
    region = _big_region(400)
    RG.enclosing_outlines(region, 1.0)
    assert len(calls) <= 2 * len(region.ents), len(calls)          # the entities that cannot be the outline are not compared with every other


def test_the_enclosing_outline_is_still_found():
    from wenart.sheets import register as RG

    region = _big_region(40)
    assert RG.enclosing_outlines(region, 1.0, max_margin_m=100.0) == ["eframe"]
    plain = _big_region(40)
    plain.ents = plain.ents[:-1]                                    # no frame: nothing encloses the strokes
    assert RG.enclosing_outlines(plain, 1.0) == []


def test_the_frame_test_leaves_at_the_first_stroke_outside(monkeypatch):
    from wenart.sheets import register as RG

    inner = _ent("in", (20.0, 20.0, 30.0, 30.0), closed=True)
    inner.rect = (20.0, 20.0, 30.0, 30.0)
    outside = [_ent(i, (40.0 + i % 50, 40.0, 41.0 + i % 50, 41.0)) for i in range(2000)]
    outside.insert(0, _ent("far", (400.0, 400.0, 401.0, 401.0)))
    seen = []
    real = RG._ends_on
    monkeypatch.setattr(RG, "_ends_on", lambda o, b, rel=0.005: (seen.append(1), real(o, b, rel))[1])
    assert RG.encloses_all(inner, [inner] + outside) is False
    assert len(seen) <= 3, len(seen)                                # stopped at the first stroke outside the frame
    frame = _ent("fr", (0.0, 0.0, 100.0, 100.0), closed=True)
    assert RG.encloses_all(frame, [frame] + outside[1:]) is True
    assert RG.encloses_all(frame, [frame]) is False                 # nothing inside it


def test_a_plan_drawn_with_too_many_entities_is_measured_by_its_geometry_box(monkeypatch):
    big = SimpleNamespace(id="rb", ents=[0] * 11, geometry_box=(0.0, 0.0, 2000.0, 1000.0), metres_per_unit=0.01)
    p = dict(BK.params(), outline_ents_max=10)
    monkeypatch.setattr(ST, "_outline_m", lambda r: pytest.fail("the outline of a plan over the bound must not be measured"))
    monkeypatch.setattr(ST, "gross_area", lambda r: pytest.fail("nor its gross area"))
    f = BK.facts(big, p)
    assert f["outline_from"] == "geometry_box" and f["ents"] == 11
    assert f["gross_m2"] == pytest.approx(200.0) and f["long_m"] == 20.0 and f["short_m"] == 10.0
    assert BK.outline_of(big, p) is BK.outline_of(big, p)           # cached
    small = SimpleNamespace(id="rs", ents=[0] * 3, geometry_box=(0, 0, 1, 1), metres_per_unit=1.0)
    monkeypatch.setattr(ST, "_outline_m", lambda r: shp_box(0, 0, 4, 2))
    monkeypatch.setattr(ST, "gross_area", lambda r: 8.0)
    g = BK.facts(small, p)
    assert g["outline_from"] == "outline" and g["gross_m2"] == 8.0 and g["long_m"] == 4.0


def test_the_bound_is_a_named_threshold_of_defaults_and_builtin():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["block_reading"]
    assert data["outline_ents_max"] == BK.BUILTIN["outline_ents_max"] and data["tie_residual_m"] == BK.BUILTIN["tie_residual_m"]


def test_the_gross_area_and_the_outline_share_one_measurement(monkeypatch):
    from wenart.sheets import register as RG

    calls = []
    monkeypatch.setattr(RG, "outline", lambda r, mpu, skip: (calls.append(1), shp_box(0, 0, 400, 200))[1])
    monkeypatch.setattr(RG, "cut_line_entities", lambda r: set())
    monkeypatch.setattr(ST, "frames", lambda r, mpu: set())
    r = SimpleNamespace(id="r", ents=[1], metres_per_unit=0.01)
    assert ST.gross_area(r) == 8.0 and ST._outline_m(r).bounds == (0.0, 0.0, 4.0, 2.0)
    assert len(calls) == 1                                           # the frames test and the outline ran once
