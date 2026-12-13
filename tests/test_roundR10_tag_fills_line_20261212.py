"""Round R10, cause 3 (12 Dec 2026): a size tag as wide as its drawn line is the whole line.

Real13, round 6: on a glazed front the tags ``P10`` and ``P9`` (470) stand on a 4.70 m line, ``P9`` (450) on a 4.49 m line; the 0.2 m solid margin
(``build_opening_margin_m``) refused them ("does not fit a wall of 4.70 m"), so the reader had to propose solid walls for a shop front. A glazed
wall (a shop front) whose tag is as wide as the line has no solid margin: the opening is the line, ``inferred``, the tag its evidence. A tag wider
than its line by more than ``tag_fills_line_tol_m`` stays refused (a tag that names more than the line holds). No pod, no model, no network.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from wenart.ingest import agent_build as AB
from wenart.reading_agent import params
from wenart.reading_agent import verify as VF
from wenart.reading_agent.source import Source
from wenart.schema import contracts as C

MPU = 0.01


def _cx(length_m: float):
    b = {"project": {"id": "t"}, "levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "walls": [], "rooms": [], "furniture": [], "openings": []}
    s = Source("t", b, {})
    fr = SimpleNamespace(file="f.dxf", metres_per_unit=MPU, region_id="r1", to_building=lambda p: (p[0] * MPU, p[1] * MPU),
                         to_dxf=lambda bp: (bp[0] / MPU, bp[1] / MPU))
    s.frame = lambda lid: fr
    s.decisions = lambda lid: []
    return VF.Ctx(s, {}, [], params())


def _thing(cx, length_m):
    from wenart.reading_agent.source import Thing
    a, b = (0.0, 0.0), (length_m, 0.0)
    return Thing(id="ls_L0_001", kind="line_set", level="L0", file="f.dxf", mpu=MPU, points=[(0.0, 0.0), (length_m / MPU, 0.0)], bpoints=[a, b],
                 box=(0.0, -10.0, length_m / MPU, 10.0), data={"id": "ls_L0_001"})


def _ops(cx, text, length_m):
    cx.src.texts_in = lambda f, box, limit=0: [{"id": "TEXT:T1", "text": text, "at": [length_m / 2 / MPU, 30.0], "layer": "TAG", "height": 8.0}]
    return VF.glazed_openings(cx, _thing(cx, length_m), [[0.0, 0.0], [length_m, 0.0]], "L0")


def test_a_tag_as_wide_as_its_line_is_the_whole_line():
    """The wrong case: before the fix ``P10 470`` on a 4.70 m line was left out ("does not fit a wall of 4.70 m"), the verdict had no opening and was
    refused."""
    cx = _cx(4.70)
    ops, notes = _ops(cx, "P10 470/150", 4.70)
    assert len(ops) == 1, notes
    o = ops[0]
    assert o["fills_line"] is True and o["width"] == pytest.approx(4.70) and o["place"] == pytest.approx([2.35, 0.0])
    assert o["type"] == "window" and o["tag"] == "P10 470/150"


def test_a_tag_a_little_narrower_or_wider_than_the_line_within_the_tolerance_fills_it():
    p = params()
    tol = p["tag_fills_line_tol_m"]
    for tag_w, line in ((4.50, 4.49), (4.50, 4.50 + tol - 0.01), (4.50, 4.50 - tol + 0.01)):
        ops, notes = _ops(_cx(line), f"P9 {round(tag_w * 100)}/150", line)
        assert len(ops) == 1 and ops[0]["fills_line"] is True and ops[0]["width"] == pytest.approx(line), (tag_w, line, notes)


def test_a_tag_wider_than_its_line_beyond_the_tolerance_is_the_whole_line_only_when_it_covers_it():
    """Round S6 (cause 3) supersedes the round R10 refusal: a tag wider than the line it stands on, centred on it, names a run of panes of which the
    line is one: the whole line is the opening. A tag whose extent covers nothing of the line (it stands past its end) stays refused."""
    p = params()
    line = 3.15
    ops, notes = _ops(_cx(line), "P11 373/150", line)
    assert len(ops) == 1 and ops[0]["fills_line"] is True and ops[0]["tag_wider_than_line"] is True and ops[0]["width"] == pytest.approx(line), notes
    ops, notes = _ops(_cx(4.0), f"P9 {round((4.0 + p['tag_fills_line_tol_m'] + 0.05) * 100)}/150", 4.0)
    assert len(ops) == 1 and ops[0]["tag_wider_than_line"] is True, "wider than the line by more than the tolerance, centred on it"
    cx = _cx(line)
    far = line / MPU + 600.0          # 6 m past the end: its extent (3.73 m wide) covers none of the 3.15 m line
    cx.src.texts_in = lambda f, box, limit=0: [{"id": "TEXT:T1", "text": "P11 373/150", "at": [far, 30.0], "layer": "TAG", "height": 8.0}]
    ops, _ = VF.glazed_openings(cx, _thing(cx, line), [[0.0, 0.0], [line, 0.0]], "L0")
    assert ops == []


def test_a_tag_between_the_margin_and_the_tolerance_is_not_the_whole_line():
    """A tag 0.15 m under its line leaves a solid strip too thin to be a wall: neither a margin fit nor a whole line: refused, as before."""
    p = params()
    gap = (p["build_opening_margin_m"] + p["tag_fills_line_tol_m"]) / 2.0
    assert p["tag_fills_line_tol_m"] < gap < p["build_opening_margin_m"]
    line = 4.0
    ops, notes = _ops(_cx(line), f"P9 {round((line - gap) * 100)}/150", line)
    assert ops == [] and any("does not fit" in n and "so not the whole line" in n and "no solid wall on both sides" in n for n in notes), notes   # review C2


def test_a_tag_that_fits_with_a_margin_is_cut_as_before():
    ops, notes = _ops(_cx(4.0), "P9 200/150", 4.0)
    assert len(ops) == 1 and not ops[0].get("fills_line") and ops[0]["width"] == pytest.approx(2.0)


def test_the_threshold_is_named_in_the_yaml_and_the_builtin():
    import yaml
    from wenart.brief import DEFAULTS_PATH
    from wenart.reading_agent import BUILTIN
    data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["reading_agent"]
    assert data["tag_fills_line_tol_m"] == BUILTIN["tag_fills_line_tol_m"] == pytest.approx(0.1)


def test_the_opening_the_tag_makes_spans_the_line_and_carries_the_tag_as_evidence():
    ops, _ = _ops(_cx(4.70), "P10 470/150", 4.70)
    host = {"id": "w_L0_a1", "level_id": "L0", "start": [0.0, 0.0], "end": [4.70, 0.0], "thickness": 0.2, "height": 2.8}
    b = {"walls": [host], "openings": [], "rooms": []}
    dec = {"id": "p9", "round": 6, "label": "inferred", "model": "m", "reason": "a shop front"}
    ids, skipped = AB.cut_glazed_openings(b, host, ops, dec, None)
    o = b["openings"][0]
    assert ids == [o["id"]] and skipped == [] and o["width"] == pytest.approx(4.70) and o["center"] == pytest.approx([2.35, 0.0])
    assert o["inferred"] is True and o["size_tag"]["text"] == "P10 470/150"
    assert "as wide as" in o["evidence"][0]["note"] and "P10 470/150" in o["evidence"][0]["note"]
    effect = {"op": "line_role", "target": "ls_L0_001", "level": "L0", "role": "wall", "glazed_wall": True, "openings": ops}
    doc = {"project": "t", "round": 6, "model": "m", "decisions": [{"id": "p9", "kind": "line_role", "label": "inferred", "model": "m", "reason": "r", "message": "m",
                                                                    "round": 6, "decided_by": "agent", "effect": effect}]}
    assert C.check_accepted(doc) == []
    effect["openings"] = [dict(ops[0], fills_line="yes")]
    assert any("fills_line" in x for x in C.check_accepted(doc))


def test_a_glazed_verdict_with_a_tag_as_wide_as_the_line_is_inferred_and_says_so():
    cx = _cx(4.70)
    cx.src.texts_in = lambda f, box, limit=0: [{"id": "TEXT:T1", "text": "P10 470/150", "at": [235.0, 30.0], "layer": "TAG", "height": 8.0}]
    cx.src.decisions = lambda lid: [{"kind": "wall_or_notation", "id": "LINE:1+LINE:2", "layer": "DUVAR", "rule": "wall_chosen_layer", "final_answer": "notation",
                                     "level_id": "L0", "line": [[0.0, 0.0], [4.70, 0.0]], "place": [2.35, 0.0], "features": {"width": 0.2}}]
    cx.src._line_sets = {}
    verdict, msg, checks, effect, changes = VF.v_line_role(cx, {"id": "p9", "kind": "line_role", "points_at": ["ls_L0_001"], "answer": {"role": "glazed_wall"}})
    assert verdict == VF.INFERRED and changes, (verdict, msg)
    assert effect["openings"][0]["fills_line"] is True and "whole line is the opening" in msg and "P10 470/150" in msg


# ---- review pass 1, S2: a fills_line opening is clamped to the host of THIS run ---------------------------------------------------------------------------
def _fills_op(ln=4.70):
    ops, _ = _ops(_cx(ln), "P10 470/150" if ln > 4.6 else "P9 450/150", ln)
    return ops[0]


def _glazed_line_role(op, host):
    effect = {"op": "line_role", "target": host["id"], "level": "L0", "role": "wall", "was": "wall", "glazed_wall": True, "openings": [op]}
    return {"id": "i6_p009", "kind": "line_role", "label": "inferred", "model": "m", "round": 6, "reason": "a shop front", "effect": effect}


def test_s2_an_opening_wider_than_the_host_of_this_run_is_refused_with_the_reason():
    """The wrong case: a 4.70 m opening was cut in a 4.30 m wall (wider than the wall that carries it)."""
    host = {"id": "w_L0_a1", "level_id": "L0", "start": [0.2, 0.0], "end": [4.5, 0.0], "thickness": 0.2, "height": 2.8}
    b = {"walls": [host], "openings": [], "rooms": []}
    refused: list = []
    ids, skipped = AB.cut_glazed_openings(b, host, [_fills_op()], {"id": "p9", "round": 6, "label": "inferred", "model": "m", "reason": "r"}, None, refused)
    assert ids == [] and b["openings"] == [] and "4.30" in refused[0] and "not this wall" in refused[0], refused
    # through the decision: the outcome is failed and says why
    b = {"walls": [dict(host, start=[0.0, 0.0], end=[4.3, 0.0])], "openings": [], "rooms": []}
    out = AB.set_line_role(b, _glazed_line_role(_fills_op(), host) | {}, {}, None, None)
    assert out["outcome"] == "failed" and "not this wall" in out["message"] and b["openings"] == [], out


def test_s2_a_host_a_little_shorter_clamps_the_opening_to_the_wall_between_its_ends():
    op = _fills_op(4.70)
    host = {"id": "w_L0_a1", "level_id": "L0", "start": [0.0, 0.0], "end": [4.65, 0.0], "thickness": 0.2, "height": 2.8}
    b = {"walls": [host], "openings": [], "rooms": []}
    ids, _ = AB.cut_glazed_openings(b, host, [op], {"id": "p9", "round": 6, "label": "inferred", "model": "m", "reason": "r"}, None)
    o = b["openings"][0]
    assert ids and o["width"] == pytest.approx(4.65) and o["center"] == pytest.approx([2.325, 0.0])


def test_s2_an_opening_as_wide_as_its_host_is_cut_whole():
    host = {"id": "w_L0_a1", "level_id": "L0", "start": [0.0, 0.0], "end": [4.70, 0.0], "thickness": 0.2, "height": 2.8}
    b = {"walls": [host], "openings": [], "rooms": []}
    ids, _ = AB.cut_glazed_openings(b, host, [_fills_op()], {"id": "p9", "round": 6, "label": "inferred", "model": "m", "reason": "r"}, None)
    assert ids and b["openings"][0]["width"] == pytest.approx(4.70)
