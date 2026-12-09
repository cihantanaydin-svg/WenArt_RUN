"""Round R1, item 5 (9 Dec 2026): ``reading_agent apply`` pins the accepted proposals; the pipeline's stages run again with them.

The producer is ``wenart.reading_agent.apply`` (``accepted.json``, contract ``check_accepted``); the consumer is
``wenart.ingest.agent_reading`` (the sheets stage and the ingest's end, switch ``p2_agent_reading``) and the F1 slab rule. The test
case is the synthetic project of the harness tests; no pod, no model, no network.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from wenart import sheets as SH
from wenart.blender.complete import slabs as SL
from wenart.ingest import agent_reading as AGR
from wenart.ingest import pipeline as P
from wenart.reading_agent import apply as AP
from wenart.reading_agent import packet as PK
from wenart.reading_agent import verify as VF
from wenart.schema import contracts as C

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "synthetic-43-storey-twice"
PROJECTS = ROOT / "projects"
pytestmark = pytest.mark.skipif(not (PROJECTS / PROJECT).exists(), reason=f"projects/{PROJECT} not present")


@pytest.fixture(scope="module")
def reading(tmp_path_factory):
    out = tmp_path_factory.mktemp("r1apply_reading") / PROJECT
    out.mkdir(parents=True)
    P.run_project(PROJECTS / PROJECT, out, no_ai=True)
    return out


@pytest.fixture(scope="module")
def packet(reading, tmp_path_factory):
    out = tmp_path_factory.mktemp("r1apply_packet") / PROJECT
    PK.make(PROJECT, out, reading=reading, projects_dir=PROJECTS, loop_dir=out / "no_loop", log=lambda *_: None)
    return out


def _prop(pid, kind, points, answer, reason="the reader's reason", confidence=0.6):
    return {"id": pid, "kind": kind, "points_at": points, "answer": answer, "reason": reason, "confidence": confidence}


@pytest.fixture(scope="module")
def applied(packet, tmp_path_factory):
    """One right proposal of each kind the pipeline pins, one wrong one and one the draft already holds, through verify and apply."""
    tmp = tmp_path_factory.mktemp("r1apply_run")
    props = [
        _prop("stair_ok", "stair_route", ["f_L0_001"], {"from": "L0", "to": "L1", "direction": "left"}, "the flights climb to the left"),
        _prop("stair_bad", "stair_route", ["f_L0_001"], {"from": "L0", "to": "L0b", "direction": "left"}, "same storey"),
        _prop("open_ok", "opening_type", ["win_L0_001"], {"type": "opening"}, "an open passage"),
        _prop("open_bad", "opening_type", ["d_L0_004"], {"type": "window"}, "a window"),
        _prop("open_same", "opening_type", ["d_L0_004"], {"type": "door"}, "a door"),
        _prop("comp_slab", "completion", ["L3"], {"completion": "slab"}, "floor under the top storey"),
        _prop("comp_bad", "completion", ["L1"], {"completion": "roof_flat"}, "a roof"),
        _prop("class_same", "region_class", ["r2"], {"class": "floor_plan"}, "the title names a plan"),
        _prop("class_bad", "region_class", ["r3"], {"class": "section"}, "looks like a section"),
    ]
    path = tmp / "proposals.json"
    path.write_text(json.dumps({"model": "test reader", "round": 1, "project": PROJECT, "proposals": props}), encoding="utf-8")
    vdir = tmp / "round1"
    VF.verify(PROJECT, packet, path, vdir, PROJECTS)
    res = AP.apply(PROJECT, packet, vdir / "verdicts.json", vdir / "apply", PROJECTS, results_dir=tmp / "results")
    building = json.loads((vdir / "apply" / "rerun" / "building.json").read_text(encoding="utf-8"))
    return SimpleNamespace(res=res, out=vdir / "apply", building=building, tmp=tmp,
                           verdicts={v["id"]: v for v in json.loads((vdir / "verdicts.json").read_text(encoding="utf-8"))["verdicts"]})


# ---------------------------------------------------------------------------------------------------- the contract
def _decision(**kw):
    d = {"id": "d1", "kind": "region_class", "points_at": ["r1"], "answer": {"class": "floor_plan"}, "reason": "the title", "message": "measured",
         "confidence": 0.8, "label": "inferred", "verdict": "accepted_inferred", "effect": {"op": "region_class", "region": "r1", "class": "section"},
         "changes_draft": True, "decided_by": "agent", "model": "m", "round": 1}
    d.update(kw)
    return d


def _doc(*decs):
    return {"version": 1, "project": "p", "round": 1, "model": "m", "decisions": list(decs)}


def test_the_accepted_contract_takes_a_right_file_and_names_every_fault():
    assert C.check_accepted(_doc(_decision())) == []
    bad = C.check_accepted(_doc(_decision(decided_by="rule"), _decision(id="d2", label="rejected"), _decision(id="d3", effect={"op": "region_class"}),
                                _decision(id="d4", effect={"op": "nothing"}), _decision(id="d1")))
    text = "\n".join(bad)
    assert "decided_by is 'rule'" in text and "label 'rejected'" in text and "effect.region is missing" in text
    assert "effect.op is none of" in text and "used twice" in text
    assert C.check_accepted([]) and C.check_accepted({"decisions": "x"})


def test_an_accepted_file_is_written_only_from_accepted_proposals_and_passes_its_contract(applied):
    doc = json.loads((applied.out / "accepted.json").read_text(encoding="utf-8"))
    assert C.check_accepted(doc) == []
    ids = {d["id"] for d in doc["decisions"]}
    assert {"stair_ok", "open_ok", "comp_slab", "class_same", "open_same"} <= ids
    assert not ({"stair_bad", "open_bad", "comp_bad", "class_bad"} & ids)
    assert {r["id"] for r in doc["rejected"]} == {"stair_bad", "open_bad", "comp_bad", "class_bad"}
    assert all(d["decided_by"] == "agent" and d["model"] == "test reader" and d["round"] == 1 for d in doc["decisions"])
    assert applied.res["published"] is None


# ---------------------------------------------------------------------------------------------------- the pipeline takes them
def test_the_pipeline_takes_a_right_stair_and_opening_decision_and_labels_them_agent(applied):
    out = {o["id"]: o for o in applied.building["agent_reading"]["decisions"]}
    assert out["stair_ok"]["outcome"] == "applied" and out["open_ok"]["outcome"] == "applied"
    stair = next(f for f in applied.building["furniture"] if f["id"] == "f_L0_001")
    assert stair["adjusted_by_ai"]["by"] == "agent" and stair["adjusted_by_ai"]["model"] == "test reader"
    assert stair["adjusted_by_ai"]["decision"] == "stair_ok" and "direction" in stair["adjusted_by_ai"]["changed"]
    op = next(o for o in applied.building["openings"] if o["id"] == "win_L0_001")
    assert op["type"] == "opening" and op["adjusted_by_ai"]["by"] == "agent" and op["adjusted_by_ai"]["changed"]["type"] == ["window", "opening"]
    assert any(e.get("rule") == "reading_agent_opening_type" and e["method"] == "inferred" for e in op["evidence"])
    assert op["status"] == "unverified"


def test_a_decision_the_draft_already_holds_is_confirmed_and_changes_nothing(applied):
    out = {o["id"]: o for o in applied.building["agent_reading"]["decisions"]}
    assert out["open_same"]["outcome"] == "confirmed" and out["class_same"]["outcome"] == "confirmed"
    op = next(o for o in applied.building["openings"] if o["id"] == "d_L0_004")
    assert op["type"] == "door" and "adjusted_by_ai" not in op


def test_a_slab_decision_lands_in_the_build_and_a_rejected_one_changes_nothing(applied):
    out = {o["id"]: o for o in applied.building["agent_reading"]["decisions"]}
    assert out["comp_slab"]["outcome"] == "applied"
    assert [r["id"] for r in applied.building["agent_completions"]] == ["comp_slab"]
    assert applied.building["agent_completions"][0]["action"] == "slab" and applied.building["agent_completions"][0]["model"] == "test reader"
    assert "comp_bad" not in out and "stair_bad" not in out and "open_bad" not in out


def test_the_counts_the_gate_reads_add_up_and_the_building_still_passes_its_contracts(applied):
    ar = applied.building["agent_reading"]
    assert sum(ar["counts"].values()) == len(ar["decisions"]) == applied.res["counts"]["accepted"]
    assert applied.building["status"] in ("ok", "needs_review")
    assert C.check_building(applied.building) == []
    md = (applied.out / "apply.md").read_text(encoding="utf-8")
    assert "| self-check |" in md and "stair_ok" in md


def test_the_stored_reading_and_the_fresh_reading_are_never_overwritten(applied, reading):
    assert (applied.out / "rerun" / "building.json").resolve() != (reading / "building.json").resolve()
    before = json.loads((reading / "building.json").read_text(encoding="utf-8"))
    assert "agent_reading" not in before and "agent_completions" not in before
    assert not (ROOT / "results" / "reading_agent" / PROJECT).exists()


def test_publish_copies_accepted_json_where_the_pipeline_reads_it(packet, applied):
    out = applied.tmp / "published"
    res = AP.apply(PROJECT, packet, applied.tmp / "round1" / "verdicts.json", out, PROJECTS, publish=True, do_rerun=False,
                   results_dir=applied.tmp / "results")
    target = applied.tmp / "results" / PROJECT / "accepted.json"
    assert res["published"] == target.as_posix() and target.is_file()
    assert json.loads(target.read_text(encoding="utf-8")) == json.loads((out / "accepted.json").read_text(encoding="utf-8"))


def test_apply_refuses_a_verdicts_file_of_another_project_or_a_refused_proposals_file(packet, applied, tmp_path):
    vd = json.loads((applied.tmp / "round1" / "verdicts.json").read_text(encoding="utf-8"))
    other = tmp_path / "v.json"
    other.write_text(json.dumps(dict(vd, project="other")), encoding="utf-8")
    with pytest.raises(ValueError, match="is of other"):
        AP.apply(PROJECT, packet, other, tmp_path / "o1", PROJECTS, do_rerun=False)
    whole = dict(copy.deepcopy(vd), verdicts=[], rejected_whole=["line 1: not json"])
    other.write_text(json.dumps(whole), encoding="utf-8")
    with pytest.raises(ValueError, match="rejected whole"):
        AP.apply(PROJECT, packet, other, tmp_path / "o2", PROJECTS, do_rerun=False)
    broken = dict(vd, verdicts=[dict(vd["verdicts"][0], label="nonsense")])
    other.write_text(json.dumps(broken), encoding="utf-8")
    with pytest.raises(ValueError, match="not a valid record"):
        AP.apply(PROJECT, packet, other, tmp_path / "o3", PROJECTS, do_rerun=False)


# ---------------------------------------------------------------------------------------------------- the file's finding and the switch
def test_the_file_is_found_by_path_environment_or_repository_and_a_wrong_one_is_refused(applied, monkeypatch, tmp_path):
    doc = json.loads((applied.out / "accepted.json").read_text(encoding="utf-8"))
    warns = []
    assert AGR.load(PROJECT, tmp_path / "none", None, warn=warns.append) is None and not warns      # no file: the rule reader alone
    folder = tmp_path / "env" / PROJECT
    folder.mkdir(parents=True)
    (folder / "accepted.json").write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv(AGR.ENV_DIR, str(tmp_path / "env"))
    got = AGR.load(PROJECT, tmp_path / "none", None, warn=warns.append)
    assert got and got["model"] == "test reader" and got["_path"].endswith("accepted.json")
    assert AGR.load("another-project", tmp_path / "none", None, warn=warns.append) is None          # a file of another project
    (folder / "accepted.json").write_text(json.dumps(dict(doc, decisions="x")), encoding="utf-8")
    warns.clear()
    assert AGR.load(PROJECT, tmp_path / "none", None, warn=warns.append) is None
    assert warns and "not used" in warns[0]
    (folder / "accepted.json").write_text("{not json", encoding="utf-8")
    warns.clear()
    assert AGR.load(PROJECT, tmp_path / "none", None, warn=warns.append) is None and "cannot be read" in warns[0]


def test_the_switch_turns_the_file_off(applied, monkeypatch, tmp_path):
    folder = tmp_path / "env" / PROJECT
    folder.mkdir(parents=True)
    (folder / "accepted.json").write_text((applied.out / "accepted.json").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv(AGR.ENV_DIR, str(tmp_path / "env"))
    assert AGR.load(PROJECT, tmp_path / "none") is not None
    monkeypatch.setenv("WENART_RULES_OFF", AGR.SWITCH)
    warns = []
    assert AGR.load(PROJECT, tmp_path / "none", warn=warns.append) is None
    assert "switched off" in warns[0]
    from wenart.ingest import rule_guards as RG

    assert AGR.SWITCH in RG.RULES and AGR.SWITCH not in RG.STAGED


def test_an_accepted_file_in_the_environment_reaches_the_sheets_stage_and_its_inputs_change(applied, monkeypatch, tmp_path):
    base = SH.inputs_of(PROJECTS / PROJECT, tmp_path / "out")
    assert not any(i["file"].startswith("reading_agent") for i in base)
    folder = tmp_path / "env" / PROJECT
    folder.mkdir(parents=True)
    (folder / "accepted.json").write_text((applied.out / "accepted.json").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv(AGR.ENV_DIR, str(tmp_path / "env"))
    pinned = SH.inputs_of(PROJECTS / PROJECT, tmp_path / "out")
    assert [i for i in pinned if i["file"] == "reading_agent/accepted.json"] and len(pinned) == len(base) + 1


# ---------------------------------------------------------------------------------------------------- the sheets stage
def _accepted(*effects, round_n=1):
    decs = []
    for i, e in enumerate(effects):
        decs.append(_decision(id=f"x{i}", effect=e, label="inferred", message="measured", reason="the reader's reason"))
    return _doc(*decs) | {"project": PROJECT, "round": round_n}


def test_a_region_class_decision_changes_the_sheets_stage_and_is_recorded(tmp_path):
    doc = _accepted({"op": "region_class", "region": "r9", "class": "section"}, {"op": "region_class", "region": "r2", "class": "floor_plan"},
                    {"op": "region_class", "region": "nowhere", "class": "section"})
    res = SH.run(PROJECTS / PROJECT, tmp_path, no_ai=True, agent_pins=doc)
    regs = {r["id"]: r for r in res.doc["regions"]}
    assert regs["r9"]["class"] == "section" and regs["r9"]["class_method"] == "agent"
    assert regs["r2"]["class"] == "floor_plan" and regs["r2"]["class_method"] == "title"
    out = {o["id"]: o["outcome"] for o in res.doc["agent_reading"]["outcomes"]}
    assert out == {"x0": "applied", "x1": "confirmed", "x2": "not_found"}
    assert any("reasoning reader" in w for w in res.doc["warnings"])
    assert res.doc["inputs"][-1]["file"] == "reading_agent/accepted.json"


def test_storey_and_repeat_decisions_become_plan_levels_only_for_a_plan_with_no_level_title():
    titled = SimpleNamespace(id="r1", box=[0, 0, 10, 10], title={"text": "ZEMİN KAT PLANI"})
    bare = SimpleNamespace(id="r2", box=[20, 0, 30, 10], title={"text": "PLAN"})
    other = SimpleNamespace(id="r3", box=[40, 0, 50, 10], title={"text": "1. KAT PLANI"})
    doc = _accepted({"op": "storey", "region": "r1", "level_name": "1. Kat"}, {"op": "storey", "region": "r2", "level_name": "2. Kat"},
                    {"op": "repeat_of", "region": "r2", "of": "r3"}, {"op": "repeat_of", "region": "r2", "of": "r2"})
    got = AGR.user_levels([titled, bare, other], doc)
    assert [(g["region"], g["level"], g["agent"]) for g in got] == [("r2", "2. Kat", "x1"), ("r2", "1. KAT PLANI", "x2")]
    assert got[0]["box"] == [20, 0, 30, 10]


# ---------------------------------------------------------------------------------------------------- the slab rule
def _building():
    sq = lambda x0, x1: [[x0, 0], [x1, 0], [x1, 4], [x0, 4]]  # noqa: E731
    return {"rooms": [{"id": "r_a", "level_id": "L0", "polygon": sq(0, 4), "room_type": "living_room", "label": "Salon"},
                      {"id": "r_b", "level_id": "L0", "polygon": sq(5, 9), "room_type": "bedroom", "label": "Oda"},
                      {"id": "r_w", "level_id": "L0", "polygon": sq(10, 14), "room_type": "void", "label": "Bosluk"}],
            "levels": [{"id": "L0"}]}


def test_the_slab_rule_reads_a_veto_and_a_forced_slab_of_the_agent():
    from wenart.blender.complete import params as CP

    p = CP()
    b = _building()
    assert [r["id"] for r, _ in SL.level_rooms(b, "L0", p)] == ["r_a", "r_b"]
    b["agent_completions"] = [{"id": "v", "action": "none", "level": "L0", "target": "r_b"}]
    assert [r["id"] for r, _ in SL.level_rooms(b, "L0", p)] == ["r_a"]
    b["agent_completions"] = [{"id": "v", "action": "none", "level": "L0", "target": "L0"}]
    assert SL.level_rooms(b, "L0", p) == []
    b["agent_completions"] = [{"id": "f", "action": "slab", "level": "L0", "target": "r_w"}]
    assert [r["id"] for r, _ in SL.level_rooms(b, "L0", p)] == ["r_a", "r_b", "r_w"]
    b["agent_completions"] = [{"id": "f", "action": "slab", "level": "L1", "target": "r_w"}]       # another level: nothing
    assert [r["id"] for r, _ in SL.level_rooms(b, "L0", p)] == ["r_a", "r_b"]


def test_a_veto_that_names_no_slab_and_a_target_the_build_does_not_know_are_recorded_not_applied():
    b = _building()
    decs = [_decision(id="v1", effect={"op": "completion", "target": "L0", "level": "L0", "completion": "none", "veto_kinds": ["roof_flat"]}),
            _decision(id="v2", effect={"op": "completion", "target": "r_zzz", "level": "L0", "completion": "slab"}),
            _decision(id="v3", effect={"op": "completion", "target": "r_b", "level": "L0", "completion": "none", "veto_kinds": ["slab"]})]
    outs = AGR.keep_completions(b, decs)
    assert [o["outcome"] for o in outs] == ["recorded", "recorded", "applied"]
    assert [r["id"] for r in b["agent_completions"]] == ["v3"]


def test_the_thresholds_the_apply_uses_are_in_defaults_yaml():
    from wenart import reading_agent as RA

    p = AGR.params()
    for k in ("door_height_m", "window_height_m", "window_sill_m", "place_tol_m"):
        assert p[k] == RA.params()["apply_" + k] == RA.BUILTIN["apply_" + k]
