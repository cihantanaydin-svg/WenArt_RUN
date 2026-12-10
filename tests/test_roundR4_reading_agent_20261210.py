"""Round R4 (10 Dec 2026): what the reasoning reader proposes must close the room, not open new findings (phase 2).

One section per cause of ``docs/progress.md`` "Round R4"; each test has the wrong case that failed on the code of round R3.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest


# ------------------------------------------------------------------------------------------------------ cause 1: applied walls
def _stroke(i, layer, a, b):
    return SimpleNamespace(id=i, layer=layer, pts=[a, b], closed=False, arc=None, kind="line", linetype=None)


def _page(strokes):
    return SimpleNamespace(strokes=strokes, texts=[])


def _wall(wid, a, b, t=0.2, layer=None, rule=None, lid="L0"):
    ev = {"file": "x.dxf", "method": "vector", "confidence": 0.9}
    if layer:
        ev["layer"] = layer
    if rule:
        ev["rule"] = rule
    return {"id": wid, "level_id": lid, "start": list(a), "end": list(b), "thickness": t, "evidence": [ev]}


def test_cause1_a_wall_the_reader_built_is_no_vote_that_its_layer_draws_walls():
    from wenart import reading_check as RC

    drawn = _wall("w1", (0, 0), (5, 0), layer="WALL")
    agent = _wall("w2", (0, 3), (5, 3), layer="DOORS", rule="reading_agent_line_role")
    assert RC.model_wall_layers([drawn, agent]) == {"WALL"}, "the layer of the reader's wall says nothing about the layer"
    # a drawn wall on the same layer is a vote, as before
    assert RC.model_wall_layers([drawn, _wall("w3", (0, 6), (5, 6), layer="DOORS")]) == {"WALL", "DOORS"}


def test_cause1_applied_walls_do_not_open_rc4_on_the_other_strokes_of_their_layer():
    """The real13 fall: 31 walls built from a door layer's line sets made every stroke of that layer a drawn wall face."""
    from wenart import reading_check as RC

    tf = (1, 0, 0, 0, 1, 0)
    # a door layer: two pairs of lines far from every wall (door leaves drawn as parallel lines 0.2 m apart)
    strokes = [_stroke("a", "DOORS", (10, 0), (10, 4)), _stroke("b", "DOORS", (10.2, 0), (10.2, 4)),
               _stroke("c", "DOORS", (12, 0), (12, 4)), _stroke("d", "DOORS", (12.2, 0), (12.2, 4))]
    page = _page(strokes)
    base = [_wall("w1", (0, 0), (5, 0), layer="WALL")]
    agent = _wall("w2", (0, 3), (5, 3), layer="DOORS", rule="reading_agent_line_role")
    before = RC.wall_findings(RC.drawn_wall_segments(page, tf, RC.model_wall_layers(base)), base, "L0")
    after = RC.wall_findings(RC.drawn_wall_segments(page, tf, RC.model_wall_layers(base + [agent])), base + [agent], "L0")
    assert not [f for f in before if f["check"] == "RC4"]
    assert not [f for f in after if f["check"] == "RC4"], "the reader's wall opened RC4 on its layer's other strokes"
    # the wrong case: a DRAWN wall on that layer is a vote, and the strokes elsewhere on it are faces the model lacks
    drawn = _wall("w2", (0, 3), (5, 3), layer="DOORS")
    votes = RC.wall_findings(RC.drawn_wall_segments(page, tf, RC.model_wall_layers(base + [drawn])), base + [drawn], "L0")
    assert [f for f in votes if f["check"] == "RC4"], "a drawn wall's layer still counts"


def _net():
    return {"walls": [_wall("wa", (0, 0), (0, 5), 0.3), _wall("wb", (5, 0), (5, 5), 0.3)]}


def test_cause1_the_reader_wall_joins_the_walls_it_nearly_meets():
    from wenart.ingest import agent_build as AB

    b = _net()
    w = _wall("n", (0.1, 2.0), (4.8, 2.0), 0.08)
    joins = AB.join_wall(b, w, measured_width=False)
    assert w["start"] == [0.0, 2.0] and w["end"] == [5.0, 2.0], "both ends move along the axis onto the centre lines"
    assert {j["to"] for j in joins} == {"wa", "wb"} and all(j["how"] == "meets" for j in joins)
    assert w["thickness"] == 0.3, "a single line takes the thickness of the walls it joins"


def test_cause1_a_measured_pair_keeps_its_thickness_and_a_far_end_stays_free():
    from wenart.ingest import agent_build as AB

    b = _net()
    w = _wall("n", (0.1, 2.0), (3.0, 2.0), 0.08)           # the east end is 2 m from any wall: free
    joins = AB.join_wall(b, w, measured_width=True)
    assert [j["end"] for j in joins] == ["start"] and w["end"] == [3.0, 2.0] and w["thickness"] == 0.08
    far = _wall("f", (1.0, 2.0), (4.0, 2.0), 0.08)         # both ends 1.0 m from the walls: more than the builder's join tolerance
    assert AB.join_wall(b, far, measured_width=False) == [] and far["start"] == [1.0, 2.0] and far["thickness"] == 0.08


def test_cause1_the_join_tolerance_is_the_builders_and_a_wall_is_never_swallowed():
    from wenart.ingest import agent_build as AB
    from wenart.ingest.generic import core

    assert AB.wall_join_m() == core.JOIN_MAX_M
    b = {"walls": [_wall("wa", (0, 0), (0, 5), 0.2), _wall("wb", (0.3, 0), (0.3, 5), 0.2)]}
    short = _wall("s", (0.05, 2.0), (0.25, 2.0), 0.1)      # 0.2 m long between two walls: moving both ends would flip it
    AB.join_wall(b, short, measured_width=True)
    assert math.hypot(short["end"][0] - short["start"][0], short["end"][1] - short["start"][1]) >= 0.05
    parallel = _wall("p", (0.0, 1.0), (0.0, 4.0), 0.1)     # runs along wa: never "met" by it
    assert AB.join_wall({"walls": [_wall("wa", (0, 0), (0, 5), 0.2)]}, parallel, measured_width=True) == []


def test_cause1_the_collinear_run_snaps_onto_the_end_it_continues():
    from wenart.ingest import agent_build as AB

    b = {"walls": [_wall("wa", (0, 0), (4, 0), 0.2)]}
    w = _wall("n", (4.25, 0.02), (9.0, 0.02), 0.2)
    joins = AB.join_wall(b, w, measured_width=True)
    assert joins and joins[0]["how"] == "end" and abs(w["start"][0] - 4.0) < 1e-6 and abs(w["start"][1] - 0.02) < 1e-6


def _dec(**eff):
    e = {"op": "line_role", "level": "L0", "role": "wall", "was": "notation", "target": "ls_L0_1", "entities": "LINE:A1", "from_box": True,
         "line": [[0.1, 2.0], [4.8, 2.0]], "width": 0.08, "pair": False, "layer": "DOORS"}
    e.update(eff)
    return {"id": "p1", "kind": "line_role", "label": "inferred", "reason": "r", "effect": e, "model": "m", "round": 3, "confidence": 0.7}


def test_cause1_set_line_role_joins_the_wall_and_says_so():
    from wenart.ingest import agent_build as AB

    b = _net()
    b["levels"] = [{"id": "L0"}]
    out = AB.set_line_role(b, _dec(), {}, None)
    assert out["outcome"] == "applied" and "joined at 2 end(s)" in out["message"], out
    new = [w for w in b["walls"] if w["id"].startswith("w_L0_a")][0]
    assert new["start"] == [0.0, 2.0] and new["end"] == [5.0, 2.0] and new["thickness"] == 0.3
    assert new["adjusted_by_ai"]["changed"]["joined"] and out["changed"]["joined"]
    assert new["evidence"][0]["rule"] == "reading_agent_line_role" and new["evidence"][0]["layer"] == "DOORS"
