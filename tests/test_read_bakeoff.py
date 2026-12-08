"""Round P0, the reading bake-off (wenart/read_bakeoff, scripts/jobs/read_bakeoff.sh; docs/roadmap_structure.md phase 0).

CPU only, no network, no pod. A tiny project is made on the fly (a DXF with ezdxf, a stored reading and a sheets reading, a
loop findings file, a pre-flight table, a truth file) and the real `build` runs on it twice.
"""
from __future__ import annotations

import gzip
import json
import re
import subprocess
from pathlib import Path

import pytest

from wenart.read_bakeoff import arms as AR
from wenart.read_bakeoff import build as BD
from wenart.read_bakeoff import builder as B
from wenart.read_bakeoff import readings as RD
from wenart.read_bakeoff import render as RN
from wenart.read_bakeoff import schemas as S
from wenart.read_bakeoff import score as SC
from wenart.read_bakeoff import selection as SEL
from wenart.read_bakeoff import synthetic as SY

REPO = Path(__file__).resolve().parents[1]


# ----------------------------------------------------------------------------------------------------------- fixture
def make_fixture(root: Path) -> dict:
    """One project ``p1`` with two plan regions on one sheet, one section, an opening, a stair, a room and a wall."""
    import ezdxf

    projects = root / "projects" / "p1"
    projects.mkdir(parents=True)
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    # two plans 400 x 300 cm at x = 1000 and x = 2000, y = 1000 (units: cm)
    wall_handles = []
    for x0 in (1000, 2000):
        pts = [(x0, 1000), (x0 + 400, 1000), (x0 + 400, 1300), (x0, 1300), (x0, 1000)]
        for a, b in zip(pts, pts[1:]):
            wall_handles.append(msp.add_line(a, b).dxf.handle)
        msp.add_text("PLAN", dxfattribs={"insert": (x0 + 20, 1100), "height": 20})
        msp.add_text("SALON", dxfattribs={"insert": (x0 + 100, 1150), "height": 20})
        msp.add_text("STAIR", dxfattribs={"insert": (x0 + 300, 1150), "height": 20})
    msp.add_text("GRID A", dxfattribs={"insert": (1100, 900), "height": 20})
    doc.saveas(str(projects / "p1.dxf"))

    tr = [0.01, 0.0, -10.0, 0.0, 0.01, -10.0]
    tr2 = [0.01, 0.0, -20.0, 0.0, 0.01, -10.0]

    def region(rid, cls, box, level=None, title="", tr_=None, conf=0.9):
        return {"id": rid, "file": "p1.dxf", "sheet": "s1", "box": box, "class": cls, "class_method": "title",
                "class_confidence": conf, "title": {"text": title} if title else None, "level": level,
                "transform_to_building": tr_, "registration": {"method": "stairs", "shift_m": [0.0, 0.0],
                                                                "rotation_deg": 0.0, "stairs_aligned": True}}

    sheets = {"project": "p1", "regions": [
        region("r1", "floor_plan", [900, 900, 1500, 1400], {"id": "L0", "label": "Zemin Kat", "method": "title"},
               "(+0.00) ZEMIN KAT PLANI", tr),
        region("r2", "floor_plan", [1900, 900, 2500, 1400], {"id": "L1", "label": "1. Kat", "method": "title"},
               "(+3.00) 1. KAT PLANI", tr2),
        region("r3", "section", [2600, 900, 3000, 1400], None, "A-A KESITI", None, 0.6)],
        "levels": [{"id": "L0", "order": 0, "base_region": "r1", "copies": []},
                   {"id": "L1", "order": 1, "base_region": "r2", "copies": [{"region": "r2", "base": "r1", "verdict": "revision"}]}],
        "storey_splits": [{"kind": "storeys_split", "levels": ["L0", "L1"], "marks": [0.0, 3.0]}]}

    def level(lid, order, rid, label):
        return {"id": lid, "order": order, "region_id": rid, "label": label}

    building = {
        "levels": [level("L0", 0, "r1", "Zemin Kat"), level("L1", 1, "r2", "1. Kat")],
        "walls": [{"id": "w1", "level_id": "L0", "start": [0.0, 0.0], "end": [4.0, 0.0]}],
        "openings": [{"id": "d1", "type": "door", "level_id": "L0", "center": [2.0, 0.0], "wall_id": "w1"},
                     {"id": "win1", "type": "window", "level_id": "L0", "center": [3.5, 3.0]}],
        "rooms": [{"id": "ro1", "level_id": "L0", "label": "Salon", "room_type": "living",
                   "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]},
                  {"id": "ro2", "level_id": "L1", "label": "Salon", "room_type": "living",
                   "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}],
        "furniture": [{"id": "f1", "level_id": "L0", "type": "stair", "footprint": {"center": [3.0, 2.0]},
                       "stair": {"turn": "U", "direction": [1.0, 0.0]}},
                      {"id": "f2", "level_id": "L1", "type": "stair", "footprint": {"center": [3.0, 2.0]},
                       "stair": {"turn": None, "direction": [0.0, 1.0]}}],
        "slabs": [{"id": "sl1", "above_level_id": "L0", "outline": [[0, 0], [4, 0], [4, 3], [0, 3]], "openings": []}],
        "site": {"outdoor_spaces": []}, "documents": []}

    readings = root / "readings"
    readings.mkdir()
    for name, data in (("p1.json.gz", building), ("p1.sheets.json.gz", sheets)):
        with gzip.open(readings / name, "wt", encoding="utf-8") as fh:
            json.dump(data, fh)

    def finding(i, cause, kind, place, level="L0", decision=None):
        return {"id": f"loop/p1/{level}|x|{kind}:{i}", "project": "p1", "level": level, "place": place, "element_ids": [],
                "check": "inventory", "kind": kind, "cause": cause, "status": "open", "decision": decision,
                "description": "the model says so", "answer": None}

    findings = {"findings": [
        finding(1, "slab", "balcony_missing", [2.0, 1.5]),
        finding(2, "stair", "stair_missing", [3.0, 2.0]),
        finding(3, "opening_type", "opening_type_differs", [2.0, 0.0], decision={"kind": "gap_kind", "final_answer": "door"}),
        finding(4, "room_missing", "room_missing", [1.0, 1.0]),
        finding(5, "wall_missing", "angled_wall_straight", [2.0, 0.0],
                decision={"kind": "wall_or_notation", "id": f"LINE:{wall_handles[0]}", "final_answer": "wall"}),
        finding(6, "slab", "door_into_air", [9.0, 9.0], level="L0"),
        {"id": "x", "project": "p1", "level": "L0", "place": [1, 1], "cause": "slab", "status": "by_design"}]}
    (root / "findings.json").write_text(json.dumps(findings), encoding="utf-8")
    (root / "preflight.md").write_text("| project | verdict |\n|---|---|\n| p1 | fix before a pod run |\n| p9 | ready |\n",
                                       encoding="utf-8")
    truth = root / "truth"
    truth.mkdir()
    (truth / "p1.json").write_text(json.dumps({"project": "p1", "source": "user_corrections", "per_level": {"L0": {
        "doors": [{"id": "u1", "type": "door", "center": [2.0, 0.0], "correction": "C1"}],
        "windows": [{"id": "u2", "type": "window", "center": [3.5, 3.0], "correction": "C2", "absent": True}],
        "stairs": [{"id": "u3", "center": [3.0, 2.0], "turn": "U", "correction": "C3"}],
        "rooms": [{"id": "u4", "label": "Salon", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]], "correction": "C4"}],
        "walls": [{"id": "u5", "start": [0.0, 0.0], "end": [4.0, 0.0], "correction": "C5"}]}}}), encoding="utf-8")
    return {"root": root, "readings": readings, "projects": root / "projects", "findings": root / "findings.json",
            "preflight": root / "preflight.md", "truth": truth, "handle": wall_handles[0]}


def build_fixture(root: Path, out: Path) -> dict:
    fx = make_fixture(root)
    BD.build(out, root=root, readings_dir=fx["readings"], projects_dir=fx["projects"], preflight=fx["preflight"],
             loop_findings=fx["findings"], truth_dir=fx["truth"], work=root / "work", synthetic=False, log=lambda *_: None)
    return fx


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("bakeoff")
    out = base / "out"
    fx = build_fixture(base / "src", out)
    return {"out": out, "fx": fx, "base": base}


def items_of(out: Path) -> list:
    return json.loads((out / "items.json").read_text(encoding="utf-8"))["items"]


# ------------------------------------------------------------------------------------------------------------ schemas
@pytest.mark.parametrize("kind", S.KINDS)
def test_every_schema_is_strict_json(kind):
    assert S.strict_errors(S.SCHEMAS[kind]) == []
    import jsonschema
    jsonschema.Draft202012Validator.check_schema(S.SCHEMAS[kind])
    json.dumps(S.SCHEMAS[kind])
    assert S.validate(kind, S.EMPTY_ANSWERS[kind]) == []


def test_strict_errors_name_an_open_object_and_a_missing_required():
    bad = {"type": "object", "properties": {"a": {"type": "string"}, "b": {"type": "integer", "minimum": 0}},
           "required": ["a"]}
    errs = S.strict_errors(bad)
    assert any("additionalProperties" in e for e in errs)
    assert any("required" in e for e in errs)
    assert any("minimum" in e for e in errs)


def test_validate_rejects_an_unknown_value_and_an_extra_field():
    assert S.validate(S.Q1, {"region_class": "garden", "reason": "x"})
    assert S.validate(S.Q1, {"region_class": "section", "reason": "x", "extra": 1})
    assert not S.validate(S.Q1, {"region_class": "section", "reason": "x"})


def test_prompts_ask_for_no_coordinates():
    for k in S.KINDS:
        assert "Never give coordinates" in S.prompt_of(k)


# --------------------------------------------------------------------------------------------------------- selection
def test_fix_projects_read_from_the_preflight_table(tmp_path):
    md = tmp_path / "p.md"
    md.write_text("| project | verdict | stage |\n|---|---|---|\n| real1 | ready | s |\n| real2 | fix before a pod run | s |\n"
                  "| real3 | fix before a pod run | s |\n", encoding="utf-8")
    assert SEL.fix_projects(md) == ["real2", "real3"]


def test_balanced_is_a_round_robin_with_the_fix_projects_first():
    c = [("b", 1), ("b", 2), ("a", 1), ("a", 2), ("c", 1)]
    got = SEL.balanced(c, 4, lambda x: x[0], first=["c"], key=lambda x: x[1])
    assert got == [("c", 1), ("a", 1), ("b", 1), ("a", 2)]


def test_loop_kind_follows_the_logged_decision_then_the_cause():
    f = {"cause": "wall_missing", "decision": {"kind": "wall_or_notation", "id": "LINE:AB+LINE:AC"}}
    assert SEL.loop_kind(f) == S.Q5
    assert SEL.loop_kind({"cause": "opening_type", "decision": {"kind": "gap_kind"}}) == S.Q6
    assert SEL.loop_kind({"cause": "slab"}) == S.Q8
    assert SEL.loop_kind({"cause": "stair"}) == S.Q7
    assert SEL.loop_kind({"cause": "room_merged"}) == S.Q9
    assert SEL.loop_kind({"cause": "no_sense"}) is None
    nested = {"cause": "room_merged", "decision": {"kind": "wall_or_notation", "id": "INSERT:7C9C9/10/147"}}
    assert SEL.loop_kind(nested) == S.Q9                # a nested block path names no plain handle


def test_loop_candidates_keep_only_open_findings_of_the_asked_causes():
    fs = [{"status": "open", "cause": "slab", "place": [1, 1], "project": "p"},
          {"status": "by_design", "cause": "slab", "place": [1, 1], "project": "p"},
          {"status": "open", "cause": "wall_missing", "place": [1, 1], "project": "p"},      # no decision: not a Q5
          {"status": "open", "cause": "no_sense", "place": [1, 1], "project": "p"}]
    by = SEL.loop_candidates(fs)
    assert len(by[S.Q8]) == 1 and not by[S.Q5]


def test_parse_handles_forms_of_the_evidence():
    assert RN.parse_handles("LINE:2574F5/F6/F7,LINE:182002-182003") == ["2574F5", "2574F6", "2574F7", "182002", "182003"]
    assert RN.parse_handles("LINE:A1+LINE:B2,HATCH:C3#0") == ["A1", "B2", "C3"]
    assert RN.parse_handles("INSERT:7C9C9/10/147/5/14") == []
    assert RN.parse_handles(None) == []


def test_level_frame_is_the_transform_the_building_was_made_with_not_the_sheets_regions():
    sheets = {"regions": [{"id": "r1", "file": "a.dxf", "box": [0, 0, 9, 9], "transform_to_building": [0.01, 0, -10, 0, 0.01, -10]}]}
    building = {"levels": [{"id": "L0", "order": 0, "region_id": "r1"}, {"id": "L1", "order": 1, "region_id": "r1"}],
                "documents": [{"file": "a.dxf", "pages": [{"level_id": "L0", "region_id": "r1",
                                                          "transform_to_building": [0.01, 0, -12, 0, 0.01, -9]}]}]}
    r = RD.Reading("p", building, sheets)
    assert r.frame("L0").transform == [0.01, 0, -12, 0, 0.01, -9]            # the page's, registered after the sheets stage
    assert r.frame("L1").transform == [0.01, 0, -10, 0, 0.01, -10]           # no page: the region's
    assert r.frame("L0").file == "a.dxf" and r.frame("L0").box == [0, 0, 9, 9]


def test_frame_inverts_the_transform():
    fr = RD.Frame("L0", "r1", "f.dxf", [0.01, 0.0, -10.0, 0.0, 0.01, -10.0])
    x, y = fr.to_dxf((2.0, 1.0))
    assert (round(x, 6), round(y, 6)) == (1200.0, 1100.0)
    assert fr.metres_per_unit == pytest.approx(0.01)
    w = fr.window((2.0, 1.0), 2.5)
    assert w == pytest.approx((950.0, 850.0, 1450.0, 1350.0))
    rot = RD.Frame("L0", None, None, [0.0, -0.01, 5.0, 0.01, 0.0, 6.0])
    px = rot.to_dxf((5.0 + 0.01 * -300, 6.0 + 0.01 * 200))
    assert px == pytest.approx((200.0, 300.0))


# ------------------------------------------------------------------------------------------------------------- build
def test_build_makes_items_of_every_kind_with_images_and_evidence(built):
    items = items_of(built["out"])
    kinds = {i["kind"] for i in items}
    assert kinds == set(S.KINDS)
    for it in items:
        assert it["schema"] == S.SCHEMAS[it["kind"]]
        assert S.strict_errors(it["schema"]) == []
        assert it["images"] and len(it["images"]) == len(it["labels"]) <= 4
        for img in it["images"]:
            assert (built["out"] / img).is_file()
        ev = it["evidence"]
        assert ev["project"] == "p1"
        assert ev.get("region") or ev.get("regions") or ev.get("candidates")
        if it["source"] in ("loop", "revision"):
            assert ev["level"] and ev["window_dxf"] and ev["place_m"]
        json.dumps(it)


SECRET_KEYS = ("decision", "rule", "margin", "decided_by", "final_answer", "reader_ok", "cause", "finding", "finding_kind",
               "correction", "truth_entry", "flagged_by", "levels", "truth", "truth_not", "answer")


def keys_of(node) -> set:
    if isinstance(node, dict):
        return set(node) | {k for v in node.values() for k in keys_of(v)}
    if isinstance(node, list):
        return {k for v in node for k in keys_of(v)}
    return set()


def test_build_items_carry_no_label_and_no_reader_answer(built):
    text = (built["out"] / "items.json").read_text(encoding="utf-8")
    truth = json.loads((built["out"] / "truth.json").read_text(encoding="utf-8"))
    assert truth and all(k in v for v in truth.values() for k in ("truth", "truth_not", "truth_source"))
    assert '"truth"' not in text and "reader:" not in text and "the model says so" not in text
    items = items_of(built["out"])
    for it in items:                       # the evidence too: what the reader decided is not in an item
        leaked = keys_of(it["evidence"]) & set(SECRET_KEYS)
        assert not leaked, (it["id"], leaked)
        assert not (set(it) & set(SECRET_KEYS))
    for needle in ("balcony_missing", "gap_kind", "storeys split", "C1"):
        assert needle not in text
    reading = json.loads((built["out"] / "reading.json").read_text(encoding="utf-8"))
    priv = [v["private"] for v in reading.values() if v.get("private")]
    assert any("decision" in x for x in priv) and any("truth_entry" in x for x in priv) and any("flagged_by" in x for x in priv)


def test_build_leaves_no_unreferenced_image_and_keeps_the_work_out_of_the_output_images(built):
    out = built["out"]
    used = {img for it in items_of(out) for img in it["images"]}
    on_disk = {p.relative_to(out).as_posix() for p in (out / "images").rglob("*") if p.is_file()}
    assert on_disk == used                                          # the Q2 thumbnails live in the work folder
    assert (out / ".gitignore").read_text(encoding="utf-8").strip() == "_work/"


def test_rebuilding_wipes_stale_images(tmp_path):
    out = tmp_path / "out"
    (out / "images").mkdir(parents=True)
    (out / "images" / "stale.jpg").write_bytes(b"x")
    build_fixture(tmp_path / "src", out)
    assert not (out / "images" / "stale.jpg").exists()


def test_build_is_deterministic_two_builds_are_byte_equal(built, tmp_path):
    out2 = tmp_path / "out2"
    build_fixture(tmp_path / "src2", out2)
    out1 = built["out"]
    for name in ("items.json", "truth.json", "reading.json", "build_report.md"):
        assert (out1 / name).read_bytes() == (out2 / name).read_bytes(), name
    files1 = sorted(p.relative_to(out1).as_posix() for p in (out1 / "images").rglob("*.jpg"))
    files2 = sorted(p.relative_to(out2).as_posix() for p in (out2 / "images").rglob("*.jpg"))
    assert files1 == files2 and files1
    for rel in files1:
        assert (out1 / rel).read_bytes() == (out2 / rel).read_bytes(), rel


def test_build_labels_come_from_the_users_revisions_and_the_anchor_check(built):
    truth = json.loads((built["out"] / "truth.json").read_text(encoding="utf-8"))
    items = {i["id"]: i for i in items_of(built["out"])}
    by_src = {}
    for iid, t in truth.items():
        by_src.setdefault(items[iid]["source"], []).append((items[iid]["kind"], t))
    kinds = {k for k, _t in by_src["revision"]}
    assert kinds == {S.Q5, S.Q6, S.Q7, S.Q9}
    q6 = [t for k, t in by_src["revision"] if k == S.Q6]
    assert {"opening_type": "door"} in [t["truth"] for t in q6]
    assert {"opening_type": ["window"]} in [t["truth_not"] for t in q6]          # an absent window
    q4 = [t for k, t in by_src["sheets"] if k == S.Q4][0]
    assert "anchor_check" in q4 and "GRID A" in q4["anchor_check"]["texts"] and q4["anchor_check"]["stair"]
    assert not q4["anchor_check"]["lift"] and "room_labels" not in q4["anchor_check"]   # the drawing only, never the reading
    counts = BD.counts_of(B_items_from(built["out"]))
    assert counts[S.Q4]["labelled"] == 0                                           # Q4 has no accuracy


def B_items_from(out: Path):
    it = B.Items()
    for i in items_of(out):
        it.items[i["id"]] = i
    it.truth = json.loads((out / "truth.json").read_text(encoding="utf-8"))
    return it


def test_build_skips_what_it_cannot_make_and_lists_it(built):
    report = (built["out"] / "build_report.md").read_text(encoding="utf-8")
    assert "| Q1 region_class |" in report and "Skipped picks:" in report


# --------------------------------------------------------------------------------------------------------- the arms
def test_rules_arm_answers_every_item_with_a_valid_answer(built, tmp_path):
    import shutil
    out = tmp_path / "rules"
    shutil.copytree(built["out"], out)
    data = AR.run_rules(out)
    items = items_of(out)
    assert set(data["answers"]) == {i["id"] for i in items}
    for it in items:
        rec = data["answers"][it["id"]]
        assert rec["answer"] is not None and rec["errors"] == []
        assert S.validate(it["kind"], rec["answer"]) == []
    ans = {i["id"]: data["answers"][i["id"]]["answer"] for i in items}
    q1 = [a for i, a in ans.items() if i.startswith("q1-")]
    assert {a["region_class"] for a in q1} <= {"floor_plan", "section"}
    q6 = next(a for i, a in ans.items() if i.startswith("q6-") and "door" in a["reason"])
    assert q6["opening_type"] == "door"


def test_rules_arm_follows_the_stored_decisions():
    sheets = {"regions": [{"id": "r1", "level": {"id": "L0", "label": "Zemin Kat", "mark": None},
                           "title": {"text": "(+0.50) ZEMIN KAT"}}, {"id": "r2"}],
              "levels": [{"copies": [{"region": "r1", "base": "r2", "verdict": "identical"}]}]}
    a = RD.rules_storey(sheets, sheets["regions"][0], ["r2"])
    assert a == {"storey_name": "Zemin Kat", "elevation_m": 0.5, "repeat_of": 1, "reason": "reader: level L0 by None"}
    assert RD.rules_storey({"levels": []}, {"id": "r9"}, []) is None          # nothing decided: the item abstains
    assert RD.rules_same_or_two(sheets, "r1", "r2")["relation"] == "same_storey_drawn_twice"
    assert RD.mark_of("(+21.50) TERAS") == 21.5 and RD.mark_of("ZEMIN") is None


def test_pod_arm_with_a_mock_model_stores_validated_answers_and_resumes(built, tmp_path):
    from wenart.agent import model as AM

    out = tmp_path / "pod"
    import shutil
    shutil.copytree(built["out"], out)
    items = items_of(out)

    def answer(body):
        return dict(S.EMPTY_ANSWERS[AM.MockModel.schema_name(body)])
    mock = AM.MockModel(critic=[answer] * (len(items) * 2), model="mock/qwen")
    AR.run_pod(out, "qwen", model=mock, log=lambda *_: None)
    d = json.loads((out / "pod-qwen.json").read_text(encoding="utf-8"))
    assert d["arm"] == "pod-qwen" and d["model"] == "mock/qwen"
    assert len(d["answers"]) == len(items)
    assert all(a["answer"] is not None and a["prompt_tokens"] == 100 for a in d["answers"].values())
    first = mock.requests[0]
    content = first["messages"][0]["content"]
    assert any(p.get("type") == "image_url" for p in content) and content[-1]["type"] == "text"
    assert first["response_format"]["json_schema"]["strict"] is True
    n = len(mock.requests)
    AR.run_pod(out, "qwen", model=mock, log=lambda *_: None)            # nothing left to ask
    assert len(mock.requests) == n


def test_pod_arm_records_a_failed_call_as_an_error_not_an_abort(built, tmp_path):
    from wenart.agent import model as AM
    from wenart.recognition.vlm_client import VLMError

    out = tmp_path / "pod2"
    import shutil
    shutil.copytree(built["out"], out)

    def boom(body):
        raise VLMError("HTTP 400 from http://mock: bad request")
    mock = AM.MockModel(critic=[boom] * 200, model="mock/glm")
    AR.run_pod(out, "glm", model=mock, limit=3, log=lambda *_: None)
    d = json.loads((out / "pod-glm.json").read_text(encoding="utf-8"))
    assert len(d["answers"]) == 3 and all(a["answer"] is None and a["errors"] for a in d["answers"].values())


def test_session_arm_exports_a_blind_packet_in_its_own_folder_and_imports_validated_answers(built, tmp_path):
    import shutil
    out = tmp_path / "ses"
    shutil.copytree(built["out"], out)
    to = tmp_path / "to_session"
    packet = AR.export_packet(out, to)
    assert packet == to / "packet.md"
    text = packet.read_text(encoding="utf-8")
    items = items_of(out)
    ids = json.loads((out / "idmap.json").read_text(encoding="utf-8"))
    assert sorted(ids.values()) == sorted(i["id"] for i in items) and all(re.fullmatch(r"p\d{3}", k) for k in ids)
    # only packet.md and images/ in the folder; no real id, no source, no project, no label anywhere in it
    names = sorted(p.relative_to(to).as_posix() for p in to.rglob("*") if p.is_file())
    assert "packet.md" in names and all(n == "packet.md" or re.fullmatch(r"images/p\d{3}-\d\.jpg", n) for n in names)
    for pid in ids:
        assert f"## {pid}" in text and f"images/{pid}-1.jpg" in text
    assert "```json" in text and "truth" not in text.replace("`truth.json`", "")
    assert "reader:" not in text and "the model says so" not in text
    assert not any(iid in text for iid in ids.values())
    assert not (to / "idmap.json").exists()
    inv = {v: k for k, v in ids.items()}
    good = {inv[i["id"]]: dict(S.EMPTY_ANSWERS[i["kind"]]) for i in items[:4]}
    bad_id = inv[items[4]["id"]]
    good[bad_id] = {"nonsense": 1}
    good["no-such-item"] = {"x": 1}
    path = tmp_path / "answers.json"
    path.write_text(json.dumps(good), encoding="utf-8")
    rep = AR.import_answers(out, "session", path)
    assert rep["stored"] == 4 and list(rep["invalid"]) == [bad_id] and rep["unknown"] == ["no-such-item"]
    d = json.loads((out / "session.json").read_text(encoding="utf-8"))
    assert d["arm"] == "session" and set(d["answers"]) == {i["id"] for i in items[:4]}      # stored under the real ids
    assert AR.arms_present(out) == ["session"]
    AR.run_rules(out)
    assert AR.arms_present(out) == ["rules", "session"]


def test_several_session_arms_share_one_packet_and_are_listed_apart(built, tmp_path, capsys):
    import shutil

    from wenart.read_bakeoff import cli
    out = tmp_path / "multi"
    shutil.copytree(built["out"], out)
    assert AR.is_session_arm("session") and AR.is_session_arm("session_opus") and AR.is_session_arm("session_fable-5.1".replace(".", ""))
    assert not AR.is_session_arm("pod-qwen") and not AR.is_session_arm("session_") and not AR.is_session_arm("sessions")
    to = tmp_path / "pk"
    assert cli.main(["export", "--out", str(out), "--arm", "session_opus", "--to", str(to)]) == 0
    first = ((to / "packet.md").read_bytes(), (out / "idmap.json").read_bytes())
    assert cli.main(["export", "--out", str(out), "--arm", "session_fable", "--to", str(to)]) == 0
    assert first == ((to / "packet.md").read_bytes(), (out / "idmap.json").read_bytes())      # the same packet, the same map
    ids = json.loads((out / "idmap.json").read_text(encoding="utf-8"))
    items = {i["id"]: i for i in items_of(out)}
    for arm in ("session_opus", "session_fable"):
        ans = {pid: dict(S.EMPTY_ANSWERS[items[iid]["kind"]]) for pid, iid in list(ids.items())[:3]}
        path = tmp_path / f"{arm}.json"
        path.write_text(json.dumps(ans), encoding="utf-8")
        assert cli.main(["import", "--out", str(out), "--arm", arm, "--answers", str(path)]) == 0
    assert AR.arms_present(out) == ["session_fable", "session_opus"]
    AR.run_rules(out)
    assert AR.arms_present(out) == ["rules", "session_fable", "session_opus"]
    SC.summary(out)
    text = (out / "summary.md").read_text(encoding="utf-8")
    assert "| session_opus |" in text and "| session_fable |" in text
    assert "| session_opus |" in SC.review(out, everything=True).read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.main(["import", "--out", str(out), "--arm", "pod-qwen", "--answers", str(path)])
    with pytest.raises(ValueError):
        AR.import_answers(out, "claude", path)


def test_session_packet_order_and_ids_do_not_tell_the_source():
    items = [{"id": f"q6-{src}-{n}"} for src in ("fuzz", "real", "sheets") for n in range(5)]
    ids = AR.anonymous_ids(items)
    assert ids == AR.anonymous_ids(list(reversed(items)))                    # a pure function of the ids
    order = [next(src for src in ("fuzz", "real", "sheets") if f"-{src}-" in iid)
             for _pid, iid in sorted((pid, iid) for iid, pid in ids.items())]
    assert order != sorted(order)                                            # the sources are mixed in the numbering


# ------------------------------------------------------------------------------------------------------------ scoring
def item(kind):
    return {"id": f"{kind}-x", "kind": kind}


def entry(truth=None, not_in=None, check=None):
    return {"truth": truth or {}, "truth_not": not_in or {}, "anchor_check": check}


def test_scorer_exact_enums_and_forbidden_values():
    t = entry({"opening_type": "door"})
    assert SC.score_answer(item(S.Q6), t, {"opening_type": "door"}) == 1.0
    assert SC.score_answer(item(S.Q6), t, {"opening_type": "window"}) == 0.0
    assert SC.score_answer(item(S.Q6), t, None) == 0.0
    assert SC.score_answer(item(S.Q6), None, {"opening_type": "door"}) is None
    assert SC.score_answer(item(S.Q6), entry(), {"opening_type": "door"}) is None
    n = entry(not_in={"line_class": ["wall"]})
    assert SC.score_answer(item(S.Q5), n, {"line_class": "notation"}) == 1.0
    assert SC.score_answer(item(S.Q5), n, {"line_class": "wall"}) == 0.0


def test_scorer_rooms_count_within_one_and_names_by_overlap():
    t = entry({"room_count": 4, "room_names": ["Salon", "Mutfak"]})
    assert SC.score_answer(item(S.Q9), t, {"room_count": 3, "room_names": ["SALON", "mutfak"]}) == 1.0
    assert SC.score_answer(item(S.Q9), t, {"room_count": 6, "room_names": ["Salon", "Mutfak"]}) == 0.5
    assert SC.score_answer(item(S.Q9), t, {"room_count": 4, "room_names": ["Salon"]}) == 0.75
    assert SC.norm("İŞLİK Ödası") == SC.norm("islik odasi")


def test_scorer_room_count_is_exact_for_one_or_two_rooms_and_zero_is_always_wrong():
    one = entry({"room_count": 1, "room_names": ["Salon"]})
    assert SC.score_answer(item(S.Q9), one, {"room_count": 1, "room_names": ["Salon"]}) == 1.0
    assert SC.score_answer(item(S.Q9), one, {"room_count": 2, "room_names": ["Salon"]}) == 0.5   # the count is wrong
    assert SC.score_answer(item(S.Q9), one, {"room_count": 0, "room_names": ["Salon"]}) == 0.5
    two = entry({"room_count": 2})
    assert SC.score_answer(item(S.Q9), two, {"room_count": 3}) == 0.0
    assert SC.score_answer(item(S.Q9), two, {"room_count": 1}) == 0.0
    assert SC.field_score(S.Q9, "room_count", 1, 0) == 0.0 and SC.field_score(S.Q9, "room_count", 5, 4) == 1.0


def test_scorer_a_list_of_truth_values_accepts_any_of_them():
    door = entry({"opening_type": ["door", "balcony_door"]})
    assert SC.score_answer(item(S.Q6), door, {"opening_type": "balcony_door"}) == 1.0
    assert SC.score_answer(item(S.Q6), door, {"opening_type": "door"}) == 1.0
    assert SC.score_answer(item(S.Q6), door, {"opening_type": "window"}) == 0.0
    curved = entry({"stair_kind": ["spiral", "winder"]})
    assert SC.score_answer(item(S.Q7), curved, {"stair_kind": "winder"}) == 1.0
    assert SC.score_answer(item(S.Q7), curved, {"stair_kind": "U"}) == 0.0


def test_scorer_storey_and_stair_fields():
    t = entry({"storey_name": "1. Kat", "elevation_m": 3.0, "repeat_of": None})
    assert SC.score_answer(item(S.Q2), t, {"storey_name": "1. KAT", "elevation_m": 3.005, "repeat_of": None}) == 1.0
    assert SC.score_answer(item(S.Q2), t, {"storey_name": "2. Kat", "elevation_m": None, "repeat_of": 1}) == 0.0
    s = entry({"stair_kind": "U", "connects": ["Zemin", "1. Kat"]})
    assert SC.score_answer(item(S.Q7), s, {"stair_kind": "U", "connects": ["zemin"]}) == 0.75


def test_scorer_stacking_has_no_accuracy_only_the_anchor_check_apart():
    check = {"texts": ["A", "B", "SALON", "MUTFAK"], "stair": True, "lift": False}
    t = entry(check=check)
    one = {"shared_anchors": [{"kind": "grid_axis", "name": "A"}], "upper_plan_placement": "same_place"}
    assert SC.score_answer(item(S.Q4), t, one) is None                 # no label: it is no accuracy
    assert SC.has_label(t) is False
    assert SC.anchor_score(t, one) == 1.0 and SC.anchor_score(None, one) is None
    assert SC.anchor_score(t, None) == 0.0
    both = entry({"upper_plan_placement": "shifted"}, check=check)
    assert SC.score_answer(item(S.Q4), both, one) == 0.0                # a placement truth, if one is ever given
    ans = {"shared_anchors": [{"kind": "grid_axis", "name": "A"}, {"kind": "grid_axis", "name": "Z"},
                              {"kind": "stair", "name": "stair"}, {"kind": "lift_shaft", "name": "lift"}],
           "upper_plan_placement": "same_place"}
    assert SC.anchor_score(t, ans) == 0.5
    assert SC.anchor_score(t, {"shared_anchors": [], "upper_plan_placement": "unclear"}) == 0.0
    assert SC.anchor_score(t, {"shared_anchors": [{"kind": "named_room", "name": "Mutfak"}],
                               "upper_plan_placement": "same_place"}) == 1.0


# ---------------------------------------------------------------------------------------- summary, grade, review
def test_summary_grade_and_review_treat_every_arm_the_same(built, tmp_path, capsys):
    import shutil
    out = tmp_path / "sum"
    shutil.copytree(built["out"], out)
    AR.run_rules(out)
    items = items_of(out)
    truth = json.loads((out / "truth.json").read_text(encoding="utf-8"))
    # a session arm that answers every labelled item exactly as its truth says, the rest with the empty answer
    answers = {}
    for it in items:
        ans = dict(S.EMPTY_ANSWERS[it["kind"]])
        ans.update((truth.get(it["id"]) or {}).get("truth") or {})
        answers[it["id"]] = ans
    path = tmp_path / "a.json"
    path.write_text(json.dumps(answers), encoding="utf-8")
    rep = AR.import_answers(out, "session", path)
    assert not rep["invalid"]
    unlabelled = next(i for i in items if not SC.has_label(truth.get(i["id"])))
    SC.grade(out, unlabelled["id"], "session", "right")
    SC.grade(out, unlabelled["id"], "rules", "partial")
    with pytest.raises(KeyError):
        SC.grade(out, "nope", "session", "right")
    with pytest.raises(KeyError):
        SC.grade(out, unlabelled["id"], "nosuch", "right")
    with pytest.raises(ValueError):
        SC.grade(out, unlabelled["id"], "session", "maybe")
    data = SC.summary(out)
    text = (out / "summary.md").read_text(encoding="utf-8")
    assert "| session | opening_type |" in text and "| rules | opening_type |" in text
    assert "### By source" in text and "dollar" not in text.lower() and "$" not in text
    assert "| rules | revision |" in text and "Q4 anchor check" in text
    sess = [r for r in data["session"] if r["item"] in truth and SC.has_label(truth[r["item"]])]
    assert sess and all(r["score"] == 1.0 for r in sess)
    assert any(r["grade"] == 1.0 for r in data["session"]) and any(r["grade"] == 0.5 for r in data["rules"])
    page = SC.review(out)
    rv = page.read_text(encoding="utf-8")
    assert f"### {unlabelled['id']}" in rv and "![" in rv and "| session |" in rv and "| rules |" in rv
    labelled = next(i for i in items if SC.has_label(truth.get(i["id"])))
    assert f"### {labelled['id']}" not in rv
    assert f"### {labelled['id']}" in SC.review(out, everything=True).read_text(encoding="utf-8")


# -------------------------------------------------------------------------------------------------------- synthetic
def test_synthetic_candidates_compare_the_reading_with_the_exact_truth():
    building = {"levels": [{"id": "L0", "order": 0, "region_id": "r1"}],
                "walls": [{"id": "w1", "level_id": "L0", "start": [0, 0], "end": [4, 0]},
                          {"id": "w9", "level_id": "L0", "start": [0, 8], "end": [4, 8]}],
                "openings": [{"id": "o1", "level_id": "L0", "type": "opening", "center": [2.0, 0.0]}],
                "rooms": [{"id": "ro", "level_id": "L0", "label": "SALON", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}],
                "furniture": []}
    sheets = {"regions": [{"id": "r1", "file": "plan.dxf", "transform_to_building": [0.01, 0, 0, 0, 0.01, 0], "box": [0, 0, 500, 500]}]}
    truth = {"per_level": {"L0": {
        "doors": [{"id": "d1", "center": [2.0, 0.0], "type": "door"}],
        "windows": [{"id": "wi1", "center": [3.0, 3.0], "type": "window"}],
        "walls": [{"id": "tw1", "start": [0, 0], "end": [4, 0]}, {"id": "tw2", "start": [0, 3], "end": [4, 3]}],
        "stairs": [{"id": "s1", "kind": "u_landing", "center": [3.0, 5.0]}, {"id": "s2", "kind": "mystery", "center": [1, 1]}],
        "rooms": [{"id": "r", "label": "SALON", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}]}}}
    r = RD.Reading("syn", building, sheets, origin="synthetic")
    c = SY.candidates(r, truth)
    q6 = {tag: (payload["truth"], ok) for _lv, tag, payload, ok in c[S.Q6]}
    assert q6["d1"] == ({"opening_type": ["door", "balcony_door"]}, False)     # read as an opening: wrong type
    assert q6["wi1"] == ({"opening_type": "window"}, False)        # missed
    q5 = {tag: (payload["truth"] or payload["truth_not"], ok) for _lv, tag, payload, ok in c[S.Q5]}
    assert q5["tw1"][1] is True and q5["tw2"][1] is False
    assert q5["w9"] == ({"line_class": ["wall"]}, False)           # a built wall on no truth wall
    q7 = {tag: ok for _lv, tag, _p, ok in c[S.Q7]}
    assert q7 == {"s1": False}                                      # an unknown kind is no question
    assert c[S.Q9][0][3] is True and c[S.Q9][0][2]["truth"]["room_names"] == ["SALON"]


def small_reading(label="SALON", opening="door", stair_turn="U", opening_x=2.0, tr=(0.01, 0, 0, 0, 0.01, 0)):
    building = {"levels": [{"id": "L0", "order": 0, "region_id": "r1"}],
                "walls": [], "openings": [{"id": "o1", "level_id": "L0", "type": opening, "center": [opening_x, 0.0]}],
                "rooms": [{"id": "ro", "level_id": "L0", "label": label, "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}],
                "furniture": [{"id": "f1", "level_id": "L0", "type": "stair", "footprint": {"center": [3.0, 5.0]},
                               "stair": {"turn": stair_turn, "direction": [1, 0]}}]}
    sheets = {"regions": [{"id": "r1", "file": "plan.dxf", "transform_to_building": list(tr),
                           "box": [0, 0, 500, 500]}]}
    return RD.Reading("syn", building, sheets, origin="synthetic")


def test_synthetic_vocabulary_balcony_door_curved_stair_and_the_turkish_dotted_i():
    r = small_reading(label="Salon", opening="door")
    truth = {"per_level": {"L0": {
        "doors": [{"id": "d1", "center": [2.0, 0.0], "type": "door"}],
        "stairs": [{"id": "s1", "kind": "curved", "center": [3.0, 5.0]}],
        "rooms": [{"id": "r", "label": "SALON", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]},
                  {"id": "r2", "label": "İ\u015eLİK", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}]}}}
    c = SY.candidates(r, truth)
    d = c[S.Q6][0]
    assert d[2]["truth"] == {"opening_type": ["door", "balcony_door"]} and d[3] is True      # a balcony door answers a door
    assert c[S.Q7][0][2]["truth"] == {"stair_kind": ["spiral", "winder"]}
    r2 = small_reading(label="islik")
    r2.building["furniture"][0]["stair"] = {"turn": None, "turn_winders": 3, "direction": [1, 0]}
    c2 = SY.candidates(r2, {"per_level": {"L0": {"rooms": [
        {"id": "r2", "label": "İ\u015eLİK", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}],
        "stairs": [{"id": "s1", "kind": "curved", "center": [3.0, 5.0]}]}}})
    assert c2[S.Q9][0][3] is True                                    # dotted capital I against a plain i: the same room
    assert c2[S.Q7][0][3] is True                                    # a winder read for a curved stair


def test_synthetic_candidates_look_up_the_reading_where_the_truth_element_is_in_the_readers_frame():
    # the reader's frame is shifted 1 m from the plan's metres: the truth door at (2, 0) is at (3, 0) in the reading
    r = small_reading(opening_x=3.0, tr=(0.01, 0, -9.0, 0, 0.01, -10.0))
    truth = {"drawing": {"file": "plan.dxf", "units_per_metre": 100.0,
                         "plans": [{"key": "p0", "origin_m": [10.0, 10.0], "levels": ["L0"]}]},
             "per_level": {"L0": {"doors": [{"id": "d1", "center": [2.0, 0.0], "type": "door"}]}}}
    c = SY.candidates(r, truth)
    assert c[S.Q6][0][3] is True and c[S.Q6][0][2]["place"] == [2.0, 0.0]


def test_synthetic_pick_takes_one_item_per_element_across_convention_variants():
    cands = [(f"fuzz-{k}", "L0", "d1", {"key": "upper:L0:door:d1"}, False) for k in range(5)]
    cands += [(f"fuzz-{k}", "L0", "d2", {"key": "upper:L0:door:d2"}, False) for k in range(5)]
    got = SY.pick(cands, 10)
    assert sorted(c[2] for c in got) == ["d1", "d2"]


def test_synthetic_items_are_placed_on_the_element_with_the_generators_units_and_origin(tmp_path):
    """The ring of a synthetic crop sits on its element: every door and window of the generated drawing has linework at
    the place the truth frame gives (the reader's transform is off by about 1 m on some of these projects)."""
    from wenart.synthetic import fuzz as FZ

    for k in (1, 23):
        sel = FZ.draw(20261207, k)
        FZ.generate(sel, tmp_path)
        truth = json.loads((tmp_path / sel.name / "truth" / "reading_truth.json").read_text(encoding="utf-8"))
        frames = SY.truth_frames(truth)
        doc = RN.DxfDoc(tmp_path / sel.name / "plan.dxf")
        checked = 0
        for lv, per in truth["per_level"].items():
            fr = frames[lv]
            for key in ("doors", "windows"):
                for e in per.get(key) or []:
                    if not e.get("center") or e.get("absent"):
                        continue
                    x, y = fr.to_dxf(e["center"])
                    h = 0.3 / fr.metres_per_unit
                    assert doc.entities_in((x - h, y - h, x + h, y + h)), (sel.name, lv, e["id"], (x, y))
                    checked += 1
        assert checked >= 4


def test_synthetic_pick_mixes_failures_and_controls():
    cands = [("p", "L0", f"f{i}", {}, False) for i in range(6)] + [("p", "L0", f"g{i}", {}, True) for i in range(4)]
    got = SY.pick(cands, 6)
    assert len(got) == 6 and sum(1 for c in got if c[4]) == 2


# ----------------------------------------------------------------------------------------------- rules of the project
def test_no_closed_model_or_api_anywhere_in_the_package_or_the_job():
    for path in list((REPO / "wenart" / "read_bakeoff").glob("*.py")) + [REPO / "scripts" / "jobs" / "read_bakeoff.sh"]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(import|from)\s+anthropic", text, re.M), path
        assert "ANTHROPIC_API_KEY" not in text, path
        assert "api.anthropic.com" not in text, path
    for path in list((REPO / "wenart").rglob("*.py")) + list((REPO / "scripts").rglob("*.py")):
        assert not re.search(r"^\s*(import|from)\s+anthropic\b", path.read_text(encoding="utf-8"), re.M), path


def test_job_script_is_valid_bash_and_registered_with_the_runner():
    job = REPO / "scripts" / "jobs" / "read_bakeoff.sh"
    assert subprocess.run(["bash", "-n", str(job)]).returncode == 0
    text = job.read_text(encoding="utf-8")
    assert "set -Eeuo pipefail" in text and "trap" in text and "--arm pod" in text and "--serve" in text
    assert "ANTHROPIC" not in text
    assert "--max-model-len" not in text and "--gpu-memory-utilization" not in text       # servers.py sets them
    import importlib.util
    spec = importlib.util.spec_from_file_location("gpu_run_for_test", REPO / "scripts" / "gpu_run.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.job_min_vram("scripts/jobs/read_bakeoff.sh") == 48
    assert mod.job_disk("scripts/jobs/read_bakeoff.sh", None) == 100


def test_cli_lists_the_arms_and_commands():
    from wenart.read_bakeoff import cli
    with pytest.raises(SystemExit):
        cli.main(["run", "--arm", "nosuch", "--out", "x"])           # no such arm
    with pytest.raises(SystemExit):
        cli.main([])


# ------------------------------------------------------------------------------------------------------------ render
def test_render_draws_all_linework_dark_and_leaves_red_to_the_mark(tmp_path):
    import ezdxf
    from PIL import Image

    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((0, 0), (10, 0), dxfattribs={"color": 7})                       # ACI 7 is white on a white page
    msp.add_line((0, 4), (10, 4), dxfattribs={"color": 1})                       # a red CAD line must not look like the mark
    msp.add_line((0, 8), (10, 8), dxfattribs={"true_color": 0xE6194B})
    doc.saveas(str(tmp_path / "t.dxf"))
    dxf = RN.DxfDoc(tmp_path / "t.dxf")
    dxf.render((-1, -2, 11, 10), tmp_path / "plain.jpg")
    px = Image.open(tmp_path / "plain.jpg").convert("RGB")
    w, h = px.size
    pts = [px.getpixel((x, y)) for x in range(w) for y in range(h)]
    assert sum(1 for c in pts if sum(c) < 200) > 300                             # the colour-7 line is dark
    assert not any(c[0] > 150 and c[1] < 110 and c[2] < 130 for c in pts)        # no red anywhere without a highlight
    dxf.render((-1, -2, 11, 10), tmp_path / "ringed.jpg", rings=[(5.0, 4.0, 1.5)])
    px2 = Image.open(tmp_path / "ringed.jpg").convert("RGB")
    assert any(c[0] > 180 and c[1] < 90 and c[2] < 110 for c in px2.getdata())   # the mark is red


def test_region_classes_of_the_reader_map_to_the_questions_classes():
    for given, want in (("schedule", "table"), ("alternative_floor_plan", "floor_plan"), ("furniture_plan", "floor_plan"),
                        ("roof_plan", "site_plan"), ("elevation", "elevation"), ("strange", "other")):
        assert RD.rules_region_class({"class": given})["region_class"] == want


# ------------------------------------------------------------------------------------------------------- loop snapping
def test_loop_places_snap_to_the_element_asked_about_or_are_dropped():
    r = small_reading()
    r.building["walls"] = [{"id": "w1", "level_id": "L0", "start": [0.0, 0.0], "end": [4.0, 0.0]}]

    def f(kind, place, **kw):
        return dict({"level": "L0", "place": place, "kind": kind, "element_ids": []}, **kw)
    # Q6: the named opening, else the nearest within a metre, else dropped (a wall line or a room's middle is no opening)
    assert B.snap_loop_place(S.Q6, f("x", [9, 9], element_ids=["o1"]), r) == [2.0, 0.0]
    assert B.snap_loop_place(S.Q6, f("x", [2.4, 0.3]), r) == [2.0, 0.0]
    assert B.snap_loop_place(S.Q6, f("x", [3.5, 0.1]), r) is None
    assert B.snap_loop_place(S.Q6, f("x", [2.0, 1.5]), r) is None
    # Q7: the nearest stair of the reading; a stair the reading lacks, a lift or a room's middle is no stair question
    assert B.snap_loop_place(S.Q7, f("stair_no_landing_door", [3.5, 4.5]), r) == [3.0, 5.0]
    assert B.snap_loop_place(S.Q7, f("stair_missing", [9.0, 9.0]), r) is None
    assert B.snap_loop_place(S.Q7, f("lift_missing", [3.0, 5.0]), r) is None
    assert B.snap_loop_place(S.Q7, f("storey_no_stair_access", [3.0, 5.0]), r) is None
    assert B.snap_loop_place(S.Q7, f("stair_no_landing_door", [9.0, 9.0]), r) is None
    assert B.snap_loop_place(S.Q9, f("room_missing", [1.0, 1.0]), r) == [1.0, 1.0]
