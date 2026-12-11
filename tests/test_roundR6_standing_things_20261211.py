"""Round R6, cause 3 (11 Dec 2026): a standing decision is dropped as "no thing of this reading" only when no locator finds the thing.

Real13, round 5: ``st019`` (a kept answer about the slab ``sl_L4``) and ``st036`` (a kept answer about the open terrace ``sa_L3_gezilemeyen_teras``)
were dropped as "no thing of this reading" although both ids stand in the fresh building: the locator of the reader's source (``Source.resolve``)
knew no slabs, and an outdoor-space item with a label and no outline was "a thing with no outline: it cannot be pointed at". ``st045`` (a merge of
``win_L-1_001`` and ``d_L-1_002``) was dropped as "no opening lies at its place now" because the pinned packet reading holds the merge already
(``o_L-1_m1``, ``merged_from`` both): a decision whose product stands is carried as it was. No pod, no model, no network.
"""
from __future__ import annotations

import pytest

from wenart.reading_agent import params
from wenart.reading_agent import pointed as PT
from wenart.reading_agent import standing as ST
from wenart.reading_agent.source import ResolveError, Source


def _building(merged: bool = True) -> dict:
    return {"project": {"id": "t"}, "levels": [{"id": "L3", "order": 3, "elevation": 9.0}, {"id": "L4", "order": 4, "elevation": 12.0}],
            "walls": [], "rooms": [], "furniture": [],
            "openings": ([{"id": "o_L3_m1", "type": "door", "level_id": "L3", "center": [1.0, 1.0], "width": 1.5, "merged_from": ["win_L3_001", "d_L3_002"]}]
                         if merged else
                         [{"id": "win_L3_001", "type": "window", "level_id": "L3", "center": [0.6, 1.0], "width": 0.5},
                          {"id": "d_L3_002", "type": "door", "level_id": "L3", "center": [1.4, 1.0], "width": 1.0}]),
            "slabs": [{"id": "sl_L4", "below_level_id": "L3", "above_level_id": "L4", "outline": [[0, 0], [4, 0], [4, 3], [0, 3]], "openings": []}],
            "site": {"areas": [{"id": "sa_L3_terrace", "level_id": "L3", "label": "GEZILEMEYEN TERAS", "polygon": None, "anchor": [1.8, 7.8], "kind": "terrace"}],
                     "outdoor_spaces": []}}


def _keep(ref):
    return {"id": "p", "kind": "question_answer", "points_at": [ref], "answer": {"question": "q1", "as": "keep"},
            "effect": {"op": "keep", "question": "q1", "pointed": {}}}


@pytest.fixture
def src():
    return Source("t", _building(), {})


def test_every_kind_a_decision_may_point_at_is_resolved_by_the_one_locator(src):
    for ref, kind, level in (("sl_L4", "slab", "L4"), ("sa_L3_terrace", "site_item", "L3"), ("L3", "level", "L3")):
        t = src.resolve(ref)
        assert (t.kind, t.level) == (kind, level), ref
        assert PT.signature(src, ref)["kind"] == kind
    assert "slab" in PT.NUMBERED_KINDS and PT.pool(src, "slab") == ["sl_L4"]
    with pytest.raises(ResolveError):
        src.resolve("sl_L9")


def test_a_standing_keep_on_a_slab_and_on_an_outdoor_space_survives_a_fresh_reading(src):
    p = params()
    for ref in ("sl_L4", "sa_L3_terrace"):
        new, moved, why = PT.map_points(src, _keep(ref), p, {})
        assert new == [ref] and why is None, (ref, why)
    # the id is a different thing now: found by its place or said, never "no thing of this reading" while the id stands
    new, _, why = PT.map_points(src, _keep("sl_L9"), p, {})
    assert new is None and "no thing of this reading" in why


def _merge(ids=("win_L3_001", "d_L3_002")):
    return {"id": "p45", "kind": "opening_add", "points_at": list(ids), "answer": {"type": "door"}, "reason": "one double door", "confidence": 0.8,
            "verdict": "accepted_from_documents", "label": "from_documents", "message": "one double door", "changes_draft": True,
            "effect": {"op": "opening_merge", "target": ids[0], "targets": list(ids), "level": "L3", "type": "door", "pointed": {}}}


def test_a_thing_the_published_file_consumed_is_found_by_the_pinned_reading_records():
    """Review pass 1 of round R6 (finding 9): consumption is read from what the pinned reading records, for every consuming kind (a merge, a wall taken out)."""
    pinned, raw = Source("t", _building(True), {}), Source("t", _building(False), {})
    merge = _merge()
    assert PT.consumed(pinned, merge) == ["win_L3_001", "d_L3_002"] and PT.consumed(raw, merge) == []
    assert PT.consumed(pinned, _merge(("win_L3_001", "d_L3_009"))) == ["win_L3_001"], "only the id the merge consumed"
    from wenart.schema import contracts as C
    b = _removed_wall_building()
    assert C.check_agent_removed_walls(b) == [], "the shape the test feeds is the shape agent_build writes and the contract demands"
    assert PT.consumed(Source("t", b, {}), _line_role()) == ["w_L3_007"]
    assert PT.removed_wall_id({"wall": "w_L3_007"}) is None, "a bare string is not the record of a removed wall"


def _removed_wall_building() -> dict:
    """A reading in which a ``line_role`` of the published file took the wall ``w_L3_007`` out (the record ``agent_build.set_line_role`` writes)."""
    b = _building(False)
    b["agent_removed_walls"] = [{"wall": {"id": "w_L3_007", "level_id": "L3", "start": [0, 0], "end": [2, 0], "thickness": 0.2},
                                 "role": "notation", "decision": "p12", "model": "m", "reason": "a frame line"}]
    return b


def _line_role() -> dict:
    return {"id": "p12", "kind": "line_role", "points_at": ["w_L3_007"], "answer": {"role": "notation"}, "reason": "x", "confidence": 0.8,
            "effect": {"op": "line_role", "target": "w_L3_007"}}


def test_a_decision_on_a_wall_a_line_role_removed_is_measured_on_the_unpinned_reading(monkeypatch):
    """Review pass 2 (finding B): ``consumed`` read the removed wall as text of a dict and never saw one; now the line_role is measured by its own id on
    the reading without the agent's decisions (where the wall stands), a stale one is refused there."""
    from wenart.reading_agent import verify as VF
    p = params()
    pinned = Source("t", _removed_wall_building(), {})
    cx = type("Cx", (), {"src": pinned, "p": p})()
    standing = {"standing": [{"id": "st012", "from": "p12", "round": 4, "kind": "line_role", "decision": _line_role()}]}
    recs, metas, skipped = ST.inheritable(cx, standing, [], {})
    assert skipped == [] and len(recs) == 1 and metas[0]["consumed"] == ["w_L3_007"]
    seen = []

    def fake(cx_, rec):
        seen.append("w_L3_007" in cx_.src.walls)
        ok = "w_L3_007" in cx_.src.walls
        return (VF.FROM_DOCUMENTS if ok else VF.REJECTED), "x", [], {"op": "line_role", "target": "w_L3_007", "level": "L3"}, True
    monkeypatch.setitem(VF.DISPATCH, "line_role", fake)
    raw = _building(False)
    raw["walls"] = [{"id": "w_L3_007", "level_id": "L3", "start": [0, 0], "end": [2, 0], "thickness": 0.2}]
    done = VF.verify_all(VF.Ctx(pinned, {}, [], p), list(recs), VF.Ctx(Source("t", raw, {}), {}, [], p), {recs[0]["id"]})
    assert seen == [True] and done[0]["verdict"] != VF.REJECTED and done[0]["effect"]["frame"] == "unpinned"
    stale = VF.verify_all(VF.Ctx(pinned, {}, [], p), list(recs), VF.Ctx(Source("t", _building(False), {}), {}, [], p), {recs[0]["id"]})
    assert stale[0]["verdict"] == VF.REJECTED, "the wall is not in the reading without the decisions: refused there, not carried"


def test_a_decision_on_a_consumed_thing_is_measured_not_carried_as_it_stands():
    pinned = Source("t", _building(True), {})
    cx = type("Cx", (), {"src": pinned, "p": params()})()
    standing = {"standing": [{"id": "st045", "from": "p45", "round": 4, "kind": "opening_add", "decision": _merge()}]}
    recs, metas, skipped = ST.inheritable(cx, standing, [], {})
    assert skipped == [] and len(recs) == 1 and recs[0]["points_at"] == ["win_L3_001", "d_L3_002"], "to be measured, by its own ids"
    assert metas[0]["rec"] is recs[0] and metas[0]["consumed"] == ["win_L3_001", "d_L3_002"] and "carried_out" not in metas[0]


def _drawn(gap_m: float) -> dict:
    """The reading without the agent's decisions: a 100/220 door and a 50/220 leaf side by side in one wall (``gap_m`` between them)."""
    b = _building(False)
    b["walls"] = [{"id": "w_L3_001", "level_id": "L3", "start": [-5.0, 1.0], "end": [8.0, 1.0], "thickness": 0.2}]
    b["openings"] = [{"id": "win_L3_001", "type": "window", "level_id": "L3", "wall_id": "w_L3_001", "center": [0.0, 1.0], "width": 0.5, "height": 2.2,
                      "size_tag": {"text": "K1 50/220", "w": 0.5, "h": 2.2}},
                     {"id": "d_L3_002", "type": "door", "level_id": "L3", "wall_id": "w_L3_001", "center": [0.75 + gap_m, 1.0], "width": 1.0, "height": 2.2,
                      "size_tag": {"text": "K1 100/220", "w": 1.0, "h": 2.2}}]
    return b


def test_a_stale_merge_whose_openings_no_longer_line_up_is_refused_and_a_live_one_is_accepted():
    """The measure is the merge's own (``v_opening_merge``), on the reading WITHOUT the agent's decisions, where the openings are as drawn."""
    from wenart.reading_agent import verify as VF
    p = params()
    rec = {"id": "i4_p45", "kind": "opening_add", "points_at": ["win_L3_001", "d_L3_002"], "answer": {"type": "door"}, "reason": "x", "confidence": 0.8}
    cx = VF.Ctx(Source("t", _building(True), {}), {}, [], p)                      # the packet's reading: the merge is made in it already
    for gap, want in ((0.0, "accepted"), (4.0, "rejected")):
        unp = VF.Ctx(Source("t", _drawn(gap), {}), {}, [], p)
        v = VF.verify_all(cx, [dict(rec)], unp, {rec["id"]})[0]
        assert (v["verdict"] == "rejected") == (want == "rejected"), (gap, v["verdict"], v["message"])
        if want == "accepted":
            assert v["effect"]["frame"] == "unpinned" and v["effect"]["pointed"], "what the reading without the decisions calls the things is kept for the next round"


# ---------------------------------------------------------------------------------------------------- through verify (finding 9)
from tests.test_roundR1_apply_20261209 import PROJECT, PROJECTS, packet, reading  # noqa: E402,F401  (fixtures)
from tests.test_roundR4_standing_20261210 import _verify  # noqa: E402
from tests.test_roundR6_standing_anchor_20261211 import NO_BASELINE, _published_anchor  # noqa: E402
from wenart.reading_agent import verify as VF  # noqa: E402


def _results_with_a_merge(packet, tmp_path):
    import json
    results = _published_anchor(packet, tmp_path, True)
    f = results / PROJECT / "accepted.json"
    doc = json.loads(f.read_text(encoding="utf-8"))
    d = dict(_merge(("win_X_001", "d_X_002")), id="p45", model="test reader", round=1, decided_by="agent", changes_draft=True)
    d["effect"] = dict(d["effect"], level=doc["decisions"][0]["effect"]["levels"][0], width=1.5, height=2.2, tags=["K1 50/220", "K1 100/220"],
                       was=[0.5, 1.0], wall="w_x", place=[1.0, 1.0], was_types=["window", "door"])
    doc["decisions"].append(d)
    f.write_text(json.dumps(doc), encoding="utf-8")
    return results


def test_a_consumed_merge_without_a_baseline_stands_labelled_inferred_and_says_so(packet, tmp_path, monkeypatch):
    results = _results_with_a_merge(packet, tmp_path)
    monkeypatch.setattr(VF, "unpinned_ctx", lambda *a, **k: NO_BASELINE)
    monkeypatch.setattr(PT, "consumed", lambda src, d: ["win_X_001", "d_X_002"] if d.get("effect", {}).get("op") == "opening_merge" else [])
    _, res = _verify(packet, [], tmp_path, results)
    v = next(x for x in res["verdicts"] if x.get("inherited") and x["kind"] == "opening_add")
    assert v["verdict"] == "accepted_inferred" and v["label"] == "inferred", v
    assert v["effect"]["measured_on_this_packet"] is False and "not measured again" in v["message"], v["message"]
    assert [k["standing"] for k in res["baseline_unavailable"]["anchors_kept_not_measured_again"] if k.get("kind") == "opening_add"]


def test_a_consumed_merge_with_a_baseline_that_does_not_hold_its_openings_is_dropped(packet, tmp_path, monkeypatch):
    results = _results_with_a_merge(packet, tmp_path)
    monkeypatch.setattr(VF, "unpinned_ctx", lambda packet_, project, pd, cx, qs: (VF.Ctx(cx.src, cx.draft, qs, cx.p), "kept"))
    monkeypatch.setattr(VF, "anchor_ids_agree", lambda *a, **k: {}, raising=False)
    monkeypatch.setattr(PT, "consumed", lambda src, d: ["win_X_001", "d_X_002"] if d.get("effect", {}).get("op") == "opening_merge" else [])
    _, res = _verify(packet, [], tmp_path, results)
    assert not [x for x in res["verdicts"] if x.get("inherited") and x["kind"] == "opening_add" and x["verdict"] != "rejected"]
    assert [s for s in res["standing"]["skipped"] if s["how"] == "dropped" and "not measured again" in s["why"]], res["standing"]["skipped"]
