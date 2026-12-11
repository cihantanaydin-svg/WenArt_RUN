"""Round R4, cause 8 (10 Dec 2026): a round's accepted.json inherits the decisions of the published file that still fit.

The case (real19, round 3): the packet is made on the PINNED reading, so the stacking questions the published decisions answered are gone;
the reader wrote only what was still open; ``publish`` replaced the whole file and the project lost its anchors (three critical RC2: the
storeys do not stack); the gate compared the unpinned baseline with the applied file and saw nothing. Rule: (a) inherited decisions, measured
again by code; (b) the packet lists them (``standing.json``) and the reader may veto one; (c) the gate compares with the published state;
(d) ``publish`` refuses a file whose gate lacks that comparison. The producers are ``wenart.reading_agent.standing``, ``verify``, ``apply``,
``gate``. No pod, no model, no network.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.test_roundR1_apply_20261209 import PROJECT, PROJECTS, _prop, packet, reading  # noqa: F401  (fixtures)
from wenart.reading_agent import apply as AP
from wenart.reading_agent import gate as GT
from wenart.reading_agent import standing as ST
from wenart.reading_agent import verify as VF
from wenart.reading_agent import schemas as SC
from wenart.schema import contracts as C

pytestmark = pytest.mark.skipif(not (PROJECTS / PROJECT).exists(), reason=f"projects/{PROJECT} not present")


def _verify(packet, props, tmp, results, n=2):
    path = tmp / f"p{n}.json"
    path.write_text(json.dumps({"model": "test reader", "round": n, "project": PROJECT, "proposals": props}), encoding="utf-8")
    vdir = tmp / f"round{n}"
    ST.write(packet, PROJECT, results)                         # what the packet of this round lists (``packet.make`` writes it from the published file)
    res = VF.verify(PROJECT, packet, path, vdir, PROJECTS, published=results)
    return vdir, res


def _publish_round1(packet, tmp):
    """Round 1: two decisions the draft holds (a region class and an opening type), applied without a re-run and published to ``tmp/results``."""
    path = tmp / "p1.json"
    props = [_prop("c1", "region_class", ["r2"], {"class": "floor_plan"}), _prop("c2", "opening_type", ["d_L0_004"], {"type": "door"})]
    path.write_text(json.dumps({"model": "test reader", "round": 1, "project": PROJECT, "proposals": props}), encoding="utf-8")
    vdir = tmp / "round1"
    VF.verify(PROJECT, packet, path, vdir, PROJECTS, published=tmp / "no_results")
    AP.apply(PROJECT, packet, vdir / "verdicts.json", vdir / "apply", PROJECTS, do_rerun=False)
    results = tmp / "results"
    (results / PROJECT).mkdir(parents=True)
    (results / PROJECT / "accepted.json").write_text((vdir / "apply" / "accepted.json").read_text(encoding="utf-8"), encoding="utf-8")
    return results


def test_cause8_a_round_that_says_nothing_of_a_published_decision_still_carries_it(packet, tmp_path):
    results = _publish_round1(packet, tmp_path)
    vdir, res = _verify(packet, [_prop("n1", "region_class", ["r3"], {"class": "floor_plan"})], tmp_path, results)
    assert res["standing"]["items"] == 2 and res["standing"]["inherited"] == 2, res["standing"]
    ids = {v["id"]: v for v in res["verdicts"]}
    assert ids["i1_c1"]["inherited"]["round"] == 1 and ids["i1_c1"]["verdict"] != "rejected" and "[inherited from round 1" in ids["i1_c1"]["message"]
    AP.apply(PROJECT, packet, vdir / "verdicts.json", vdir / "apply", PROJECTS, do_rerun=False)
    doc = json.loads((vdir / "apply" / "accepted.json").read_text(encoding="utf-8"))
    assert C.check_accepted(doc) == []
    inh = [d for d in doc["decisions"] if d.get("inherited")]
    assert {d["inherited"]["from"] for d in inh} == {"c1", "c2"} and all(d["round"] == 1 and d["inherited"]["confirmed_in"] == 2 for d in inh)
    assert doc["counts"]["inherited"] == 2 and doc["counts"]["accepted"] == len(doc["decisions"]) == 3 and doc["round"] == 2
    assert "inherited" in (vdir / "feedback.md").read_text(encoding="utf-8")
    assert "2 inherited" in (vdir / "apply" / "apply.md").read_text(encoding="utf-8")
    # a round of no proposals at all carries all of them (silence never drops a decision)
    vdir2, res2 = _verify(packet, [], tmp_path, results, n=3)
    assert res2["standing"]["inherited"] == 2


def test_cause8_the_reader_vetoes_a_standing_decision_with_a_reason_and_answering_it_again_replaces_it(packet, tmp_path):
    results = _publish_round1(packet, tmp_path)
    vdir, res = _verify(packet, [_prop("v1", "standing_veto", ["st001"], {"because": "this region is a section on the sheet"}),
                                 _prop("again", "opening_type", ["d_L0_004"], {"type": "door"})], tmp_path, results)
    how = {x["standing"]: x for x in res["standing"]["skipped"]}
    assert how["st001"]["how"] == "vetoed" and "section" in how["st001"]["why"], how
    assert how["st002"]["how"] == "superseded" and "again" in how["st002"]["why"], how
    assert res["standing"]["inherited"] == 0
    AP.apply(PROJECT, packet, vdir / "verdicts.json", vdir / "apply", PROJECTS, do_rerun=False)
    doc = json.loads((vdir / "apply" / "accepted.json").read_text(encoding="utf-8"))
    assert [d["id"] for d in doc["decisions"]] == ["again"] and doc["vetoed"][0]["from"] == "c1" and doc["counts"]["vetoed"] == 1
    assert {x["how"] for x in doc["dropped_inherited"]} == {"vetoed", "superseded"}
    assert "vetoed" in (vdir / "apply" / "apply.md").read_text(encoding="utf-8")
    # a veto of an item the packet does not list is rejected with the list
    _, res2 = _verify(packet, [_prop("v2", "standing_veto", ["st099"], {"because": "no such item"})], tmp_path, results, n=4)
    bad = next(v for v in res2["verdicts"] if v["id"] == "v2")
    assert bad["verdict"] == "rejected" and "no standing item" in bad["message"]


def test_cause8_a_standing_decision_that_no_longer_fits_is_dropped_with_the_reason(packet, tmp_path):
    results = _publish_round1(packet, tmp_path)
    f = results / PROJECT / "accepted.json"
    doc = json.loads(f.read_text(encoding="utf-8"))
    doc["decisions"][0]["answer"] = {"class": "section"}                       # r2 is a plan: this decision no longer fits the drawing
    doc["decisions"][0]["effect"]["class"] = "section"
    f.write_text(json.dumps(doc), encoding="utf-8")
    vdir, res = _verify(packet, [], tmp_path, results)
    drop = [x for x in res["standing"]["skipped"] if x["how"] == "dropped"]
    assert len(drop) == 1 and drop[0]["from"] == "c1" and "no longer fits" in drop[0]["why"], res["standing"]
    assert res["standing"]["inherited"] == 1
    # a finding verdict whose finding is not in this packet is dropped too, not carried blind
    row = {"id": "i1_f", "kind": "finding_verdict", "points_at": ["r2"], "answer": {"finding": "sc999", "verdict": "false", "because": "x"},
           "reason": "r", "message": "m", "confidence": 0.5, "label": "inferred", "verdict": "accepted_inferred", "changes_draft": True, "decided_by": "agent",
           "model": "m", "round": 1, "effect": {"op": "finding_verdict", "finding": "sc999", "verdict": "false", "because": "x", "evidence": ["r2"],
                                                "fingerprint": {"source": "self_check", "check": "RC4", "level": "L9", "message": "no such finding", "element_ids": [], "place": None},
                                                "fit_rule": "RC4", "source": "self_check"}}
    doc["decisions"].append(row)
    f.write_text(json.dumps(doc), encoding="utf-8")
    _, res2 = _verify(packet, [], tmp_path, results, n=5)
    assert any(x["how"] == "dropped" and "not in this packet" in x["why"] for x in res2["standing"]["skipped"])


def test_cause8_the_packet_lists_the_standing_decisions_and_the_veto_kind_is_in_the_format(packet, tmp_path):
    results = _publish_round1(packet, tmp_path)
    (tmp_path / "pk").mkdir()
    doc = ST.write(tmp_path / "pk", PROJECT, results)
    assert [it["id"] for it in doc["standing"]] == ["st001", "st002"] and doc["standing"][0]["decision"]["id"] == "c1"
    assert (tmp_path / "pk" / ST.STANDING_NAME).is_file()
    text = "\n".join(ST.md(doc) + ST.table_md(doc))
    assert "STAY unless you veto" in text and "| st001 | c1 | 1 |" in text and "`standing_veto`" in text
    assert ST.md(ST.standing_doc(PROJECT, tmp_path / "none"))[0].startswith("- standing decisions: none")
    assert "`standing_veto`" in SC.FORMAT_MD and SC.problems({"model": "m", "round": 1, "project": PROJECT, "proposals": [SC.EXAMPLES["standing_veto"]]}) == []
    # a decision inherited twice keeps the first round and id it came from
    d = {"id": "i1_c1", "round": 1, "inherited": {"round": 1, "from": "c1"}}
    assert ST.origin_of(d) == {"round": 1, "id": "c1"}


# ---------------------------------------------------------------------------------------------------- (c) and (d): the gate and publish
def _check_doc(folder: Path, critical: int):
    (folder / "reading_check").mkdir(parents=True, exist_ok=True)
    findings = [{"check": "RC2", "severity": "critical", "level_id": f"L{k}", "message": f"L{k} does not stack on L0", "element_ids": [], "advisory": False}
                for k in range(1, critical + 1)]
    (folder / "reading_check" / "reading_check.json").write_text(json.dumps(
        {"verdict": "ready" if not critical else "fix before a pod run", "counts": {"critical": critical}, "findings": findings}), encoding="utf-8")
    (folder / "sheets.json").write_text(json.dumps({"code_commit": "abc"}), encoding="utf-8")


def _published(tmp_path, monkeypatch, critical_published: int, critical_applied: int, open_published: int = 5, open_applied: int = 5):
    results = tmp_path / "results"
    (results / "p").mkdir(parents=True)
    (results / "p" / "accepted.json").write_text(json.dumps(
        {"version": 1, "project": "p", "round": 2, "model": "m", "decisions": [
            {"id": "p001", "kind": "stacking_anchor", "points_at": ["a", "b"], "answer": {"levels": ["L0", "L1"]}, "reason": "r", "message": "m", "label": "inferred",
             "verdict": "accepted_inferred", "decided_by": "agent", "model": "m", "round": 2, "changes_draft": True,
             "effect": {"op": "stacking_anchor", "levels": ["L0", "L1"], "things": [], "shift_m": [0, 0]}}]}), encoding="utf-8")
    folder, rerun, run = tmp_path / "w" / "p", tmp_path / "rerun", tmp_path / "published_run"
    _check_doc(rerun, critical_applied)
    _check_doc(run, critical_published)
    monkeypatch.setattr(GT, "published_run", lambda *a, **k: (run, "kept"))
    monkeypatch.setattr(GT, "_loop_open", lambda project, f, loop_dir: open_published if Path(f) == run else open_applied)
    return results, folder, rerun


def test_cause8_the_gate_falls_when_the_applied_state_has_a_critical_the_published_state_does_not(tmp_path, monkeypatch):
    # the round that dropped the anchors: three critical RC2 against none in the published state (the real19 case)
    results, folder, rerun = _published(tmp_path, monkeypatch, 0, 3)
    got = GT.published_compare(folder, "p", rerun, results_dir=results)
    assert got["evaluated"] and got["self_check"]["critical_published"] == 0 and got["self_check"]["critical_applied"] == 3
    assert len(got["self_check"]["new_critical"]) == 3 and any("3 critical" in w for w in got["worse"]), got
    assert any("verdict falls" in w for w in got["worse"])
    # the round that keeps them: nothing worse
    (tmp_path / "ok").mkdir()
    results, folder, rerun = _published(tmp_path / "ok", monkeypatch, 0, 0)
    assert GT.published_compare(folder, "p", rerun, results_dir=results)["worse"] == []
    # loop findings that rise fall too; fewer is no fall
    (tmp_path / "lp").mkdir()
    results, folder, rerun = _published(tmp_path / "lp", monkeypatch, 0, 0, 5, 7)
    assert any("loop's open findings rise from 5" in w for w in GT.published_compare(folder, "p", rerun, results_dir=results)["worse"])
    (tmp_path / "lq").mkdir()
    results, folder, rerun = _published(tmp_path / "lq", monkeypatch, 2, 1, 5, 3)
    assert GT.published_compare(folder, "p", rerun, results_dir=results)["worse"] == []
    # a project with no published file has nothing to compare with
    none = GT.published_compare(folder, "q", rerun, results_dir=results)
    assert none["evaluated"] is True and none["published"] is None and none["worse"] == []


def test_cause8_a_published_state_that_cannot_be_made_is_not_judged(tmp_path, monkeypatch):
    results, folder, rerun = _published(tmp_path, monkeypatch, 0, 0)

    def boom(*a, **k):
        raise ValueError("no code")
    monkeypatch.setattr(GT, "published_run", boom)
    got = GT.published_compare(folder, "p", rerun, results_dir=results)
    assert got["evaluated"] is False and "could not be made" in got["note"]


def _gate_file(work, project, n, accepted: Path, published):
    d = work / project / f"round{n}"
    (d / "apply").mkdir(parents=True, exist_ok=True)
    (d / "apply" / "apply.json").write_text("{}", encoding="utf-8")
    (d / "apply" / "accepted.json").write_text(accepted.read_text(encoding="utf-8"), encoding="utf-8")
    row = {"project": project, "round": n, "holds": True, "self_check": {"evaluated": True}, "accepted_sha256": GT.sha256_of(d / "apply" / "accepted.json")}
    if published is not None:
        row["published"] = published
    row["fresh"] = {"evaluated": True, "critical_fresh": 0, "critical_applied": 0, "new_critical": []}      # round R6 (cause 1): the pod's own path read it too
    (d / GT.GATE_NAME).write_text(json.dumps(row), encoding="utf-8")


def test_cause8_publish_refuses_a_gate_without_the_comparison_and_a_published_file_that_changed(tmp_path, monkeypatch):
    results, folder, rerun = _published(tmp_path, monkeypatch, 0, 0)
    acc = tmp_path / "acc.json"
    acc.write_text((results / "p" / "accepted.json").read_text(encoding="utf-8"), encoding="utf-8")
    work = tmp_path / "work"
    target = tmp_path / "target"
    _gate_file(work, "p", 3, acc, None)                                        # a gate of the old kind: no comparison
    with pytest.raises(ValueError, match="lacks the comparison with the published state"):
        AP.publish(work, "p", 3, results_dir=target)
    assert not (target / "p" / "accepted.json").exists()
    cmp_ = GT.published_compare(folder, "p", rerun, results_dir=target)           # compared with the file in the target folder
    assert cmp_["evaluated"] is True and cmp_["published"] is None
    (work / "p" / "round3" / GT.GATE_NAME).unlink()
    _gate_file(work, "p", 3, acc, cmp_)
    assert AP.publish(work, "p", 3, results_dir=target)["round"] == 3             # nothing published before: the comparison said so, and it holds
    # the gate compared with a published file that is not the one there now: run the gate again
    comp2 = dict(cmp_, published={"round": 2, "decisions": 1, "sha256": "0" * 64})
    (work / "p" / "round3" / GT.GATE_NAME).unlink()
    _gate_file(work, "p", 3, acc, comp2)
    with pytest.raises(ValueError, match="not the one the gate of round 3 compared with"):
        AP.publish(work, "p", 3, results_dir=target)
    # a gate that could not make the published state does not hold
    comp3 = {"evaluated": False, "note": "x"}
    (work / "p" / "round3" / GT.GATE_NAME).unlink()
    _gate_file(work, "p", 3, acc, comp3)
    with pytest.raises(ValueError, match="lacks the comparison"):
        AP.publish(work, "p", 3, results_dir=target)


def test_cause8_a_finding_verdict_is_matched_to_the_finding_of_the_new_packet_by_its_fingerprint():
    from types import SimpleNamespace

    row = {"id": "sc044", "check": "RC4", "level": "L0", "message": "place 3: a wall is not built", "element_ids": ["w1"], "place": 3}
    new = dict(row, id="sc051", place=7, message="place 7: a wall is not built")
    cx = SimpleNamespace(p={"ident_place_tol_m": 0.5}, draft={"self_check": {"findings": [new]}, "loop_findings": {"rows": []}})
    fp = VF.finding_print("self_check", row)
    assert ST._finding_match(cx, fp) == "sc051", "the ids and the place numbers differ, the finding is the same"
    assert ST._finding_match(cx, dict(fp, level="L1")) is None and ST._finding_match(cx, dict(fp, source="loop")) is None
    assert ST._finding_match(cx, dict(fp, element_ids=["w2"])) is None and ST._finding_match(cx, "x") is None
    # a finding at a place: the same place within the tolerance is the same finding, a place 5 m off is another
    at = {"id": "lf_1", "check": "inventory", "level": "L0", "message": "no room here", "element_ids": [], "place": [4.0, 5.0]}
    cx2 = SimpleNamespace(p={"ident_place_tol_m": 0.5}, draft={"self_check": {"findings": []}, "loop_findings": {"rows": [dict(at, id="lf_9", place=[4.2, 5.1])]}})
    assert ST._finding_match(cx2, VF.finding_print("loop", at)) == "lf_9"
    assert ST._finding_match(cx2, VF.finding_print("loop", dict(at, place=[9.0, 5.0]))) is None
