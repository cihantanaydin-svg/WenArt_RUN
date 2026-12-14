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
        _prop("comp_roof", "completion", ["L3"], {"completion": "roof_outline"}, "the top storey has no roof"),
        _prop("comp_bad", "completion", ["L1"], {"completion": "roof_outline"}, "a roof"),
        _prop("class_same", "region_class", ["r2"], {"class": "floor_plan"}, "the title names a plan"),
        _prop("class_bad", "region_class", ["r3"], {"class": "section"}, "looks like a section"),
    ]
    path = tmp / "proposals.json"
    path.write_text(json.dumps({"model": "test reader", "round": 1, "project": PROJECT, "proposals": props}), encoding="utf-8")
    vdir = tmp / "round1"
    VF.verify(PROJECT, packet, path, vdir, PROJECTS)
    res = AP.apply(PROJECT, packet, vdir / "verdicts.json", vdir / "apply", PROJECTS)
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
    assert {"stair_ok", "open_ok", "comp_roof", "class_same", "open_same"} <= ids
    assert not ({"stair_bad", "open_bad", "comp_bad", "class_bad", "comp_slab"} & ids)       # comp_slab: it would cover a stair well
    assert {r["id"] for r in doc["rejected"]} == {"stair_bad", "open_bad", "comp_bad", "class_bad", "comp_slab"}
    assert all(d["decided_by"] == "agent" and d["model"] == "test reader" and d["round"] == 1 for d in doc["decisions"])
    assert "published" not in applied.res and not (applied.tmp / "results").exists()          # apply never writes results/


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


def test_a_slab_decision_lands_in_the_build_and_a_rejected_one_changes_nothing(applied, tmp_path):
    out = {o["id"]: o for o in applied.building["agent_reading"]["decisions"]}
    assert out["comp_roof"]["outcome"] == "recorded"                      # a roof is the build planner's rule
    assert "comp_slab" not in out and "comp_bad" not in out and "stair_bad" not in out and "open_bad" not in out
    doc = _accepted({"op": "completion", "target": "r_L0_hol", "level": "L0", "completion": "slab"})
    b, _ = P.run_project(PROJECTS / PROJECT, tmp_path, no_ai=True, agent_pins=doc)
    assert [r["id"] for r in b["agent_completions"]] == ["x0"]
    assert b["agent_completions"][0]["action"] == "slab" and b["agent_completions"][0]["model"] == "m"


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


def test_review4_publish_is_a_separate_step_that_needs_the_gate_of_that_round_to_hold(packet, applied, tmp_path):
    from wenart.reading_agent import gate as GT

    w, folder = _work(tmp_path, packet)
    results = tmp_path / "results"
    target = results / PROJECT / "accepted.json"
    (folder / "round1").symlink_to((applied.tmp / "round1").resolve())
    with pytest.raises(ValueError, match="no gate result"):
        AP.publish(w, PROJECT, results_dir=results)                                  # never gated
    GT.gate(w)                                                                      # round 1 loses a correction of the user: it falls
    with pytest.raises(ValueError, match="FALLS"):
        AP.publish(w, PROJECT, results_dir=results)
    vdir = _round(packet, [_prop("c1", "region_class", ["r2"], {"class": "floor_plan"})], tmp_path, n=2)
    (folder / "round2").symlink_to(vdir.resolve())
    with pytest.raises(ValueError, match="no gate result"):
        AP.publish(w, PROJECT, 2, results_dir=results)
    GT.gate(w, round_n=2)
    assert not target.exists()
    res = AP.publish(w, PROJECT, 2, results_dir=results)
    assert res["published"] == target.as_posix()
    assert json.loads(target.read_text(encoding="utf-8")) == json.loads((vdir / "apply" / "accepted.json").read_text(encoding="utf-8"))
    # a gate of another accepted.json than the one on disk refuses
    acc = vdir / "apply" / "accepted.json"
    doc = json.loads(acc.read_text(encoding="utf-8"))
    doc["model"] = "somebody else"
    target.unlink()
    acc.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="another accepted.json"):
        AP.publish(w, PROJECT, 2, results_dir=results)
    assert not target.exists()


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
    b["agent_completions"] = [{"id": "v", "action": "none", "level": "L0", "target": "L0"}]         # a level's veto drops no slab
    assert [r["id"] for r, _ in SL.level_rooms(b, "L0", p)] == ["r_a", "r_b"]
    b["agent_completions"] = [{"id": "f", "action": "slab", "level": "L0", "target": "r_w"}]         # a void is never floored
    assert [r["id"] for r, _ in SL.level_rooms(b, "L0", p)] == ["r_a", "r_b"]
    b["rooms"].append({"id": "r_s", "level_id": "L0", "polygon": [[20, 0], [20.3, 0], [20.3, 0.3], [20, 0.3]], "room_type": "wc", "label": "WC"})
    assert "r_s" not in [r["id"] for r, _ in SL.level_rooms(b, "L0", p)]                           # 0.09 m2: under the minimum
    b["agent_completions"] = [{"id": "f", "action": "slab", "level": "L0", "target": "r_s"}]
    assert "r_s" in [r["id"] for r, _ in SL.level_rooms(b, "L0", p)]
    b["agent_completions"] = [{"id": "f", "action": "slab", "level": "L1", "target": "r_w"}]       # another level: nothing
    assert [r["id"] for r, _ in SL.level_rooms(b, "L0", p)] == ["r_a", "r_b"]


def test_a_veto_that_names_no_slab_and_a_target_the_build_does_not_know_are_recorded_not_applied():
    b = _building()
    decs = [_decision(id="v1", effect={"op": "completion", "target": "L0", "level": "L0", "completion": "none", "veto_kinds": ["roof_flat"]}),
            _decision(id="v2", effect={"op": "completion", "target": "r_zzz", "level": "L0", "completion": "slab"}),
            _decision(id="v3", effect={"op": "completion", "target": "r_b", "level": "L0", "completion": "none", "veto_kinds": ["slab"]}),
            _decision(id="v4", effect={"op": "completion", "target": "L0", "level": "L0", "completion": "none", "veto_kinds": ["slab"]})]
    outs = AGR.keep_completions(b, decs)
    assert [o["outcome"] for o in outs] == ["recorded", "recorded", "applied", "failed"]
    assert [r["id"] for r in b["agent_completions"]] == ["v3"]


def test_the_thresholds_the_apply_uses_are_in_defaults_yaml():
    from wenart import reading_agent as RA

    p = AGR.params()
    for k in ("door_height_m", "window_height_m", "window_sill_m", "place_tol_m"):
        assert p[k] == RA.params()["apply_" + k] == RA.BUILTIN["apply_" + k]


# ---------------------------------------------------------------------------------------------------- item 6: storey_from_section
def _agent(order=1, name="1. Kat", plan="r1", pitch=3.0, sid="s1"):
    return {"id": sid, "level_name": name, "order": order, "repeat_plan": plan, "section": "r9", "pitch_m": pitch, "message": "measured",
            "model": "test reader", "round": 1, "confidence": 0.7, "label": "inferred"}


def _infer_with(agent, extra=()):
    from tests.test_completion_20261106 import docs_of, plan_region
    from wenart.sheets import storeys as ST

    region = plan_region(rid="r1")
    warns, confl = [], []
    rec = ST.infer([region], [region], docs_of(region, extra=extra), {}, warns, lambda *a: confl.append(a) or "sc", {}, None, agent=agent)
    return rec, region, warns


def test_the_agent_rung_builds_a_storey_no_plan_draws_from_the_top_drawn_plan_and_labels_it_inferred():
    rec, region, warns = _infer_with([_agent(1, "1. Kat"), _agent(2, "2. Kat", sid="s2")])
    assert rec["rule"] == "agent" and rec["count"] == 3 and rec["guess"] is False
    got = {i["level_id"]: i for i in rec["inferred"]}
    assert set(got) == {"L1", "L2"} and all(i["rule"] == "agent" and i["copy_of_region"] == "r1" for i in got.values())
    assert [i["label"] for i in rec["inferred"]] == ["1. Kat", "2. Kat"]               # the labels the reader read in the section
    assert region.level["typical"]["ids"] == ["L0", "L1", "L2"] and region.level["typical"]["inferred"] == ["L1", "L2"]
    assert rec["pitch_m"] == 3.0 and [r["rung"] for r in rec["ladder"]][-2:] == ["agent", "type_default"]
    assert [o["outcome"] for o in rec["agent"]] == ["applied", "applied"]


def test_the_documents_outrank_the_agent_rung_and_a_wrong_typical_floor_or_a_drawn_storey_fails_with_the_reason():
    from tests.test_completion_20261106 import txt

    rec, _, _ = _infer_with([_agent(1)], extra=[txt("Z+3")])
    assert rec["rule"] == "title" and rec["count"] == 4                                  # a drawn text counts the storeys
    assert rec["agent"][0]["outcome"] == "confirmed" and "title counts 4" in rec["agent"][0]["message"]
    rec, _, _ = _infer_with([_agent(1, plan="r7")])
    assert rec["agent"][0]["outcome"] == "failed" and "copies of the top drawn plan r1" in rec["agent"][0]["message"]
    rec, _, _ = _infer_with([_agent(0, "Zemin Kat")])
    assert rec["agent"][0]["outcome"] == "failed" and "L0 is drawn" in rec["agent"][0]["message"]
    assert rec["count"] is None and not rec["inferred"]


def test_storey_decisions_take_the_order_from_the_level_word_and_the_levels_are_marked_low():
    eff = {"op": "storey_from_section", "section_region": "r9", "level_name": "2. Kat", "repeat_plan": "r1"}
    doc = _accepted(eff)
    got = AGR.storey_decisions(doc)
    assert [(g["id"], g["order"], g["repeat_plan"], g["section"]) for g in got] == [("x0", 2, "r1", "r9")]
    building = {"levels": [{"id": "L2", "label": "2. Kat", "evidence": []}, {"id": "L0", "label": "Zemin Kat"}],
                "level_inference": {"storeys": {"inferred": [{"level_id": "L2", "label": "2. Kat", "rule": "agent", "copy_of_region": "r1"},
                                                              {"level_id": "L1", "label": "1. Kat", "rule": "title"}]}}}
    assert AGR.mark_levels(building, doc) == ["L2"]
    lv = building["levels"][0]
    assert lv["reading_confidence"] == "low" and "typical floor r1" in lv["reading_review"][0]
    assert lv["evidence"][-1]["method"] == "inferred" and "reading_agent" in lv["evidence"][-1]["rule"]
    assert "reading_confidence" not in building["levels"][1]


def test_without_a_decision_the_ladder_has_no_agent_rung():
    from wenart.sheets import storeys as ST

    rungs, _ = ST.ladder({}, {}, [], [], None, {"lifts": 0, "flat_words": 0, "kitchens": 0, "stairs": 0, "stair_words": 0}, 1)
    assert "agent" not in [r["rung"] for r in rungs]


@pytest.fixture(scope="module")
def applied07(tmp_path_factory):
    """synthetic-07: a section, a site plan and the elevations; its top storey is an attic that is drawn."""
    name = "synthetic-07"
    if not (PROJECTS / name).exists():
        pytest.skip("synthetic-07 not present")
    tmp = tmp_path_factory.mktemp("r1apply07")
    reading = tmp / "reading"
    reading.mkdir()
    P.run_project(PROJECTS / name, reading, no_ai=True)
    pk = tmp / "packet"
    PK.make(name, pk, reading=reading, projects_dir=PROJECTS, loop_dir=pk / "no_loop", log=lambda *_: None)
    props = [_prop("sx_ok", "storey_from_section", ["r6"], {"level_name": "2. Kat", "repeat_plan": "r3"}, "the section names a second floor")]
    path = tmp / "proposals.json"
    path.write_text(json.dumps({"model": "test reader", "round": 1, "project": name, "proposals": props}), encoding="utf-8")
    vdir = tmp / "round1"
    VF.verify(name, pk, path, vdir, PROJECTS)
    res = AP.apply(name, pk, vdir / "verdicts.json", vdir / "apply", PROJECTS)
    return SimpleNamespace(res=res, vdir=vdir, verdicts={v["id"]: v for v in json.loads((vdir / "verdicts.json").read_text())["verdicts"]})


def test_verify_gives_the_new_storey_its_order_and_the_apply_refuses_it_where_the_top_of_the_building_is_drawn(applied07):
    eff = applied07.verdicts["sx_ok"]["effect"]
    assert applied07.verdicts["sx_ok"]["label"] == "inferred" and eff["order"] == 2 and eff["repeat_plan"] == "r3"
    out = {o["id"]: o for o in applied07.res["rerun"]["outcomes"]}
    assert out["sx_ok"]["outcome"] == "failed" and "top of the building is drawn" in out["sx_ok"]["message"]


def test_end_to_end_a_storey_the_plans_do_not_draw_is_built_from_the_typical_floor_inferred_and_low(tmp_path):
    name = "synthetic-19-symmetric-house"
    if not (PROJECTS / name).exists():
        pytest.skip("synthetic-19 not present")
    doc = {"version": 1, "project": name, "round": 1, "model": "test reader",
           "decisions": [_decision(id="sx1", kind="storey_from_section", points_at=["r1"], label="inferred",
                                   effect={"op": "storey_from_section", "section_region": "r1", "level_name": "1. Kat", "repeat_plan": "r1",
                                           "pitch_m": 3.0})]}
    assert C.check_accepted(doc) == []
    b, _ = P.run_project(PROJECTS / name, tmp_path, no_ai=True, agent_pins=doc)
    lv = {x["id"]: x for x in b["levels"]}
    assert set(lv) == {"L0", "L1"} and lv["L1"]["label"] == "1. Kat" and lv["L1"]["reading_confidence"] == "low"
    assert lv["L1"]["elevation"] == 3.0 and "reading_confidence" not in lv["L0"]            # the pitch the section's marks gave
    assert lv["L1"]["typical_of"] and any(e["method"] == "inferred" for e in lv["L1"]["evidence"])
    walls = {k: sum(1 for w in b["walls"] if w["level_id"] == k) for k in lv}
    assert walls["L1"] == walls["L0"] > 0                                                   # walls copied from the typical floor
    out = {o["id"]: o for o in b["agent_reading"]["decisions"]}
    assert out["sx1"]["outcome"] == "applied" and b["agent_reading"]["levels_marked_low"] == ["L1"]
    assert b["level_inference"]["storeys"]["inferred"][0]["rule"] == "agent"
    assert C.check_building(b) == []
    plain, _ = P.run_project(PROJECTS / name, tmp_path / "plain", no_ai=True)
    assert [x["id"] for x in plain["levels"]] == ["L0"] and "agent_reading" not in plain       # no pin, no change


# ---------------------------------------------------------------------------------------------------- item 7: gate
def _work(tmp, packet, name="w"):
    """A work folder in the layout the gate reads: W/<project>/ = the packet, with the rounds of the apply beside it."""
    w = tmp / name
    folder = w / PROJECT
    folder.mkdir(parents=True)
    for f in ("packet.json", "draft.json", "reading"):
        (folder / f).symlink_to((packet / f).resolve())
    (folder / "unpinned").symlink_to((packet / "reading").resolve())            # the packet's reading: made at this code, unpinned
    return w, folder


def _round(packet, props, tmp, n=1):
    from wenart.reading_agent import gate as GT  # noqa: F401  (the module imports)

    path = tmp / f"p{n}.json"
    path.write_text(json.dumps({"model": "test reader", "round": n, "project": PROJECT, "proposals": props}), encoding="utf-8")
    vdir = tmp / f"round{n}"
    VF.verify(PROJECT, packet, path, vdir, PROJECTS)
    AP.apply(PROJECT, packet, vdir / "verdicts.json", vdir / "apply", PROJECTS)
    return vdir


def test_the_gate_says_a_round_that_only_confirms_holds_and_a_round_that_loses_a_correction_falls(packet, applied, tmp_path):
    from wenart.reading_agent import gate as GT

    w, folder = _work(tmp_path, packet)
    (folder / "round1").symlink_to((applied.tmp / "round1").resolve())            # the round that turned a stair and retyped an opening
    doc = GT.gate(w)
    row = doc["projects"][0]
    assert C.check_gate(doc) == [] and row["project"] == PROJECT and row["round"] == 1
    assert row["decisions"]["outcomes"].get("applied", 0) >= 2 and row["truth"]["measured"]
    assert row["truth"]["after"] < row["truth"]["before"] and row["holds"] is False and doc["falls"] == [PROJECT]
    assert "FALLS" in (w / "gate.md").read_text(encoding="utf-8") and (w / "gate.json").is_file()
    # a round that only confirms what the draft says
    vdir = _round(packet, [_prop("c1", "region_class", ["r2"], {"class": "floor_plan"}), _prop("c2", "opening_type", ["d_L0_004"], {"type": "door"})],
                  tmp_path, n=2)
    (folder / "round2").symlink_to(vdir.resolve())
    doc = GT.gate(w, round_n=2)
    row = doc["projects"][0]
    assert row["holds"] is True and row["truth"]["before"] == row["truth"]["after"] and not row["self_check"]["new"]
    assert row["decisions"]["outcomes"] == {"applied": 0, "confirmed": 2, "recorded": 0, "failed": 0, "not_found": 0}
    assert doc["holds"] == [PROJECT] and C.check_gate(doc) == []


def test_the_gate_says_so_when_nothing_was_applied_and_the_contract_names_a_row_without_a_reason(packet, tmp_path):
    from wenart.reading_agent import gate as GT

    w, _ = _work(tmp_path, packet)
    doc = GT.gate(w)
    assert doc["not_measured"] == [PROJECT] and "no applied round" in doc["projects"][0]["why"][0] and C.check_gate(doc) == []
    bad = {"projects": [{"project": "p", "holds": False, "why": [], "decisions": {}, "self_check": {}, "loop": {}, "truth": {}},
                        {"project": "q", "holds": None}], "falls": [], "holds": []}
    text = "\n".join(C.check_gate(bad))
    assert "falls and says no reason" in text and "not measured and no reason" in text and "falls lists" not in text.split("gate/0")[0]


def test_the_gate_cli_returns_one_when_a_project_falls(packet, applied, tmp_path, capsys):
    from wenart.reading_agent.__main__ import main

    w, folder = _work(tmp_path, packet)
    (folder / "round1").symlink_to((applied.tmp / "round1").resolve())
    assert main(["gate", "--work", str(w)]) == 1
    assert "| synthetic-43-storey-twice | 1 |" in capsys.readouterr().out


def test_a_finding_whose_place_is_no_point_is_asked_without_one(packet):
    """real13's stored self-check had a finding with a bare number as its place: the packet crashed before this."""
    from wenart.reading_agent import questions as QS
    from wenart.reading_agent.source import Source

    src = Source.from_packet(packet, PROJECTS)
    assert QS._place_of(src, "L0", [], 5) is None and QS._place_of(src, "L0", [], True) is None
    assert QS._place_of(src, "L0", [], [1.0, 2.5]) == [1.0, 2.5] and QS._place_of(src, "L0", [], [1.0, True]) is None


# ---------------------------------------------------------------------------------------------------- review of 9 Dec 2026
def _cx(packet, completions=(), slabs=False):
    from wenart.reading_agent.source import Source

    src = Source.from_packet(packet, PROJECTS)
    if not slabs:
        src.building["slabs"] = []
    draft = json.loads((packet / "draft.json").read_text(encoding="utf-8"))
    cx = VF.Ctx(src, draft, [], VF.params())
    cx.completions = list(completions)
    return cx


def _comp(ref, kind):
    return {"id": "c", "kind": "completion", "points_at": [ref], "answer": {"completion": kind}, "reason": "r", "confidence": 0.5}


def test_review1_a_veto_of_a_whole_level_is_rejected_and_a_rooms_veto_carries_its_evidence(packet):
    planner = [{"id": "c1", "kind": "slab", "level": "L0", "items": ["r_L0_salon", "r_L0_merdiven"]},
               {"id": "c2", "kind": "slab", "level": "L1", "items": ["r_L1_merdiven"]}]
    cx = _cx(packet, planner)
    verdict, msg, checks, effect, _ = VF.v_completion(cx, _comp("L0", "none"))
    assert verdict == VF.REJECTED and "drops every floor of L0" in msg and "stair wells" in msg
    assert any(c["name"] == "veto_is_one_room" and not c["ok"] for c in checks) and "evidence" not in effect
    # pass 2: a stair stands on its own level's slab and opens the slab of the level ABOVE: the stair room of the lowest level has
    # a slab under it, so its veto is no drawn fact
    verdict, msg, checks, effect, _ = VF.v_completion(cx, _comp("r_L0_merdiven", "none"))
    assert verdict == VF.INFERRED and "one room only" in msg and effect["evidence"]["wells"] == []
    # the stair room of the level above is the well of the stair below: it covers 43 % of the room
    verdict, msg, checks, effect, _ = VF.v_completion(cx, _comp("r_L1_merdiven", "none"))
    assert verdict == VF.FROM_DOCUMENTS and "stair well" in msg and effect["evidence"]["wells"][0]["stair"] == "f_L0_001"
    assert effect["evidence"]["wells"][0]["share"] >= VF.params()["slab_well_room_share"]
    # a well that covers only a corner of the room: the slab plan cuts that opening, the veto would drop the rest of the floor
    cx.p = dict(cx.p, slab_well_room_share=0.6)
    verdict, msg, checks, effect, _ = VF.v_completion(cx, _comp("r_L1_merdiven", "none"))
    assert verdict == VF.REJECTED and "opens only 43%" in msg and any(c["name"] == "stair_well_covers_the_room" and not c["ok"] for c in checks)
    verdict, msg, checks, effect, _ = VF.v_completion(cx, _comp("r_L0_salon", "none"))
    assert verdict == VF.INFERRED and "one room only" in msg and not effect["evidence"]["voids"] and not effect["evidence"]["wells"]


def test_review1_a_forced_slab_over_a_stair_well_or_a_void_is_rejected_with_the_numbers(packet):
    cx = _cx(packet)
    # the lowest level has no well: a slab under its stair room (and under the level) is the floor the stair stands on
    verdict, msg, checks, effect, _ = VF.v_completion(cx, _comp("r_L0_merdiven", "slab"))
    assert verdict == VF.INFERRED and effect["obstacles"]["wells"] == []
    verdict, msg, _, effect, _ = VF.v_completion(cx, _comp("L0", "slab"))
    assert verdict == VF.INFERRED and effect["obstacles"]["rooms"] == 6 and effect["obstacles"]["wells"] == []
    # an upper level: the stair of the level below opens its slab, a forced slab over that room or level is rejected
    verdict, msg, checks, effect, _ = VF.v_completion(cx, _comp("r_L1_merdiven", "slab"))
    assert verdict == VF.REJECTED and "stair well" in msg and effect["obstacles"]["wells"][0]["overlap_m2"] >= 8.0
    assert any(c["name"] == "no_stair_well_covered" and not c["ok"] for c in checks)
    verdict, msg, _, effect, _ = VF.v_completion(cx, _comp("L1", "slab"))
    assert verdict == VF.REJECTED and effect["obstacles"]["wells"][0]["room"] == "r_L1_merdiven"
    verdict, msg, _, effect, _ = VF.v_completion(cx, _comp("r_L0_salon", "slab"))
    assert verdict == VF.INFERRED and "no void and no stair well" in msg
    cx.src.rooms["r_L0_salon"]["room_type"] = "void"                                            # a room open to the floors
    verdict, msg, checks, effect, _ = VF.v_completion(cx, _comp("r_L0_salon", "slab"))
    assert verdict == VF.REJECTED and "open to the floors" in msg and effect["obstacles"]["voids"]


def test_review3_a_pin_with_a_box_or_title_that_is_not_the_regions_in_this_reading_is_refused(tmp_path):
    r = SimpleNamespace(id="r2", box=[20, 0, 30, 10], title={"text": "PLAN"}, file="a.dxf", cls="other", class_method="none",
                        class_confidence=0.0, status="unverified", ai=[], evidence=[], sheet=None)
    same = {"op": "region_class", "region": "r2", "class": "section", "pin": {"box": [20.0, 0.0, 30.0, 10.0], "title": "PLAN"}}
    moved = {"op": "region_class", "region": "r2", "class": "section", "pin": {"box": [120, 0, 130, 10], "title": "PLAN"}}
    retitled = {"op": "region_class", "region": "r2", "class": "section", "pin": {"box": [20, 0, 30, 10], "title": "SECTION A-A"}}
    assert AGR.region_matches(r, same) is None and AGR.region_matches(r, {"op": "region_class"}) is None
    assert "not the pinned box" in AGR.region_matches(r, moved) and "title" in AGR.region_matches(r, retitled)
    warns: list = []
    outs = AGR.apply_classes([r], _accepted(moved, retitled), warns)
    assert [o["outcome"] for o in outs] == ["failed", "failed"] and r.cls == "other"
    assert all(o["message"].startswith("refused:") for o in outs) and len(warns) == 2
    outs = AGR.apply_classes([r], _accepted(same), warns)
    assert outs[0]["outcome"] == "applied" and r.cls == "section"
    # a storey decision with a moved box makes no plan level and says so
    bare = SimpleNamespace(id="r2", box=[20, 0, 30, 10], title={"text": "PLAN"}, file="a.dxf")
    st = _accepted({"op": "storey", "region": "r2", "level_name": "2. Kat", "pin": {"box": [0, 0, 5, 5], "title": "PLAN"}})
    assert AGR.user_levels([bare], st) == []
    assert AGR.level_outcomes([bare], [], st, warns)[0]["outcome"] == "failed"


def test_review3_the_verify_pins_the_region_and_a_changed_document_or_commit_is_warned(applied, packet, tmp_path):
    doc = json.loads((applied.out / "accepted.json").read_text(encoding="utf-8"))
    pin = applied.verdicts["class_same"]["effect"]["pin"]
    assert pin["box"] and len(pin["box"]) == 4 and pin["title"]
    assert [d for d in doc["decisions"] if d["id"] == "class_same"][0]["effect"]["pin"] == pin
    assert doc["documents"] and all(len(v) == 64 for v in doc["documents"].values())
    assert AGR.drift(doc, PROJECTS / PROJECT) == [x for x in AGR.drift(doc, PROJECTS / PROJECT) if "commit" in x]
    fake = dict(doc, documents={"no-such-file.pdf": "0" * 64}, reading_commit="0000000")
    lines = AGR.drift(fake, PROJECTS / PROJECT)
    assert any("gone from the project" in x for x in lines) and any("commit 0000000" in x for x in lines)


def test_review5_a_recorded_decision_is_warned_about_in_the_run(tmp_path):
    # round R2 item 6 applies line_role; the ops a run only records are the anchor (the sheets stage's) and keep
    doc = _accepted({"op": "stacking_anchor", "levels": ["L0", "L1"]}, {"op": "keep"})
    warns: list = []
    outs = AGR.apply_building({"levels": []}, doc, [], warns.append)
    assert [o["outcome"] for o in outs] == ["recorded", "recorded"]
    assert len(warns) == 2 and all("recorded" in w for w in warns)


def test_review8_the_gate_measures_against_an_unpinned_rerun_and_says_not_measured_without_a_self_check(packet, applied, tmp_path):
    from wenart.reading_agent import gate as GT

    w, folder = _work(tmp_path, packet)
    (folder / "round1").symlink_to((applied.tmp / "round1").resolve())
    row = GT.gate(w)["projects"][0]
    assert row["baseline"]["how"] == "kept" and row["baseline"]["code"] == row["baseline"]["rerun_code"]
    assert row["building_status"]["before"] == row["building_status"]["after"] and row["building_status"]["worse"] is False
    assert "target_met" in row["loop"] and "phase-2 target" in (w / "gate.md").read_text(encoding="utf-8")
    # a worse building status falls
    import shutil

    w2, f2 = _work(tmp_path, packet, "w2")
    rd = f2 / "round1"
    shutil.copytree(applied.tmp / "round1", rd, symlinks=True)
    bpath = rd / "apply" / "rerun" / "building.json"
    b = json.loads(bpath.read_text(encoding="utf-8"))
    b["status"] = "needs_review"
    bpath.write_text(json.dumps(b), encoding="utf-8")
    row2 = GT.gate(w2)["projects"][0]
    assert row2["holds"] is False and any("building status is worse" in x for x in row2["why"])
    # the re-run has no reading_check.json: not measured (no crash)
    (rd / "apply" / "rerun" / "reading_check" / "reading_check.json").unlink()
    row3 = GT.gate(w2)["projects"][0]
    assert row3["holds"] is None and "reading_check.json" in row3["why"][0]
    assert C.check_gate({"projects": [row3], "falls": [], "holds": []}) == []


def test_review9_a_stair_turn_is_applied_only_when_the_asked_side_is_reached(reading, monkeypatch):
    from wenart.blender import stair_access as SA

    building = json.loads((reading / "building.json").read_text(encoding="utf-8"))
    piece = next(f for f in building["furniture"] if f.get("id") == "f_L0_001")
    piece["stair"]["direction_assumed"] = True
    have = AGR._side(piece["stair"]["direction"])
    asked_other = "up" if have in ("left", "right") else "left"                  # a sideways ask: a half turn cannot reach it
    dec = {"id": "s1", "kind": "stair_route", "model": "m", "round": 1, "reason": "r", "label": "inferred",
           "effect": {"op": "stair_route", "stair": "f_L0_001", "level": "L0", "climbs_toward": asked_other}}
    before = json.dumps(piece["stair"]["direction"])
    out = AGR.turn_stair(building, dec, AGR.params())
    assert out["outcome"] == "failed" and "a turn gives" in out["message"]
    assert json.dumps(piece["stair"]["direction"]) == before and "adjusted_by_ai" not in piece              # nothing changed, nothing labelled
    # the flip arrives on another side than the one asked: the piece is labelled, the outcome is not "applied"
    def fake_flip(b, pc, why="", rule=""):
        pc["stair"]["direction"] = [0.0, 1.0] if have in ("left", "right") else [1.0, 0.0]
        return True, "turned"

    monkeypatch.setattr(SA, "flip", fake_flip)
    dec["effect"]["climbs_toward"] = AGR.OPPOSITE[have]
    warns: list = []
    slabs0 = building.get("slabs")
    out = AGR.turn_stair(building, dec, AGR.params(), warns.append)
    # pass 2: "failed" means nothing changed: the direction is back, the attempt stays as a label and a warning
    assert out["outcome"] == "failed" and "not carried out" in out["message"] and "put back" in out["message"]
    assert json.dumps(piece["stair"]["direction"]) == before and building.get("slabs") is slabs0
    assert piece["adjusted_by_ai"]["by"] == "agent" and piece["adjusted_by_ai"]["decision"] == "s1" and piece["adjusted_by_ai"]["reverted"]
    assert piece["adjusted_by_ai"]["changed"] == {} and warns and "put back" in warns[0]


def test_pass2_s1_the_other_regions_of_a_decision_are_pinned_and_checked_too():
    mk = lambda i, box, title: SimpleNamespace(id=i, box=box, title={"text": title}, file="a.dxf")  # noqa: E731
    a, b = mk("r2", [20, 0, 30, 10], "PLAN"), mk("r3", [40, 0, 50, 10], "1. KAT PLANI")
    pin = lambda r: {"box": list(r.box), "title": r.title["text"]}  # noqa: E731
    good = {"op": "repeat_of", "region": "r2", "of": "r3", "pin": pin(a), "of_pin": pin(b)}
    moved = dict(good, of_pin={"box": [400, 0, 410, 10], "title": "1. KAT PLANI"})
    assert AGR.user_levels([a, b], _accepted(good))[0]["level"] == "1. KAT PLANI"
    assert AGR.user_levels([a, b], _accepted(moved)) == []
    out = AGR.level_outcomes([a, b], [], _accepted(moved), [])
    assert out[0]["outcome"] == "failed" and "refused" in out[0]["message"] and "not the pinned box" in out[0]["message"]
    # the section and the typical floor of a storey read from a section
    sec = {"op": "storey_from_section", "section_region": "r2", "level_name": "2. Kat", "repeat_plan": "r3", "pin": pin(a), "plan_pin": pin(b)}
    assert [d["id"] for d in AGR.storey_decisions(_accepted(sec), [a, b])] == ["x0"]
    for bad in (dict(sec, pin={"box": [0, 0, 1, 1], "title": "PLAN"}), dict(sec, plan_pin={"box": list(b.box), "title": "ROOF"})):
        doc = _accepted(bad)
        assert AGR.storey_decisions(doc, [a, b]) == []
        warns: list = []
        out = AGR.storey_outcomes(doc, {}, warns, [a, b])
        assert out[0]["outcome"] == "failed" and out[0]["message"].startswith("refused:") and warns
    # the tolerance is a named key
    assert AGR.params()["pin_box_tol"] == 0.01


def test_pass2_s5_a_baseline_of_other_code_is_never_kept_and_a_rerun_is_reused(tmp_path, monkeypatch):
    from wenart.ingest import pipeline as PL
    from wenart.reading_agent import gate as GT

    def make(d, commit):
        (d / "reading_check").mkdir(parents=True, exist_ok=True)
        (d / "building.json").write_text("{}", encoding="utf-8")
        (d / "sheets.json").write_text(json.dumps({"code_commit": commit} if commit else {}), encoding="utf-8")

    folder, rerun = tmp_path / "p", tmp_path / "rerun"
    folder.mkdir()
    make(rerun, None)
    with pytest.raises(ValueError, match="does not say which code"):
        GT.unpinned_reading(folder, "p", rerun)                       # no commit to match: not measured, whatever is lying there
    make(rerun, "aaa")
    make(folder / "unpinned", "old")                                  # a stale baseline is not kept
    calls = []

    def fake_run(pd, out, no_ai=True, **kw):
        calls.append(Path(out).name)
        make(Path(out), "aaa")
        return {}, None

    monkeypatch.setattr(PL, "run_project", fake_run)
    got, how = GT.unpinned_reading(folder, "p", rerun)
    assert how == "run" and got.name == "unpinned_run" and calls == ["unpinned_run"] and (folder / "unpinned" / "sheets.json").read_text() \
        == json.dumps({"code_commit": "old"})
    got2, how2 = GT.unpinned_reading(folder, "p", rerun)              # the run of the first call is reused
    assert how2 == "kept" and got2 == got and calls == ["unpinned_run"]
    # a run of other code than the re-run's is no baseline
    make(rerun, "bbb")
    with pytest.raises(ValueError, match="not of the same code"):
        GT.unpinned_reading(folder, "p", rerun)
