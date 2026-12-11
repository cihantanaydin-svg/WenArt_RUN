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


def test_a_merge_whose_product_stands_in_the_pinned_reading_is_carried_as_it_was():
    merge = {"id": "p45", "kind": "opening_merge", "points_at": ["win_L3_001", "d_L3_002"],
             "effect": {"op": "opening_merge", "target": "win_L3_001", "targets": ["win_L3_001", "d_L3_002"], "level": "L3", "type": "door"}}
    pinned, raw = Source("t", _building(True), {}), Source("t", _building(False), {})
    assert PT.carried_out(pinned, merge) is True and PT.carried_out(raw, merge) is False
    other = dict(merge, effect=dict(merge["effect"], targets=["win_L3_001", "d_L3_009"]), points_at=["win_L3_001", "d_L3_009"])
    assert PT.carried_out(pinned, other) is False, "a merge of other openings is not this decision's product"
    # through ``standing.inheritable``: carried out, not dropped; the record of what it pointed at is kept
    cx = type("Cx", (), {"src": pinned, "p": params()})()
    standing = {"standing": [{"id": "st045", "from": "p45", "round": 4, "kind": "opening_merge", "decision": merge}]}
    recs, metas, skipped = ST.inheritable(cx, standing, [], {})
    assert skipped == [] and recs == [] and metas[0]["carried_out"] is True and metas[0]["rec"] is None and metas[0]["points"] == ["win_L3_001", "d_L3_002"]
    # the same decision on a reading where neither the product nor the things stand is dropped with the reason
    cx2 = type("Cx", (), {"src": Source("t", dict(_building(False), openings=[]), {}), "p": params()})()
    _, metas2, skipped2 = ST.inheritable(cx2, standing, [], {})
    assert metas2 == [] and "no thing of this reading" in skipped2[0]["why"] or "not in this reading" in skipped2[0]["why"]
