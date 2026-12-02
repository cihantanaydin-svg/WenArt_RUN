"""G2 re-review (2 Dec 2026): the reviewer's new probes of generality round G2 as tests, every one turned and mirrored
(the user's rule of 30 Nov, lesson UL600). Each probe's expected outcome is the reviewer's, computed from the drawing,
never from the code under test. Pure, CPU only.

- G2-0: outside steps are no core however wide (a stair is a core by its risers, a flight's run or the walls around
  it); a first floor of a similar room grid is no twin (a twin lands face by face at 0.9 overlap or holds the same
  rooms); a stack decision never drops the largest part.
- G2-4 (W3 a): a corridor between two crossing walls is a passage whatever entity the walls share (a drawing's poche
  in one hatch); two walls joined on one side of the gap (a U) are one outline.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest
from shapely.geometry import Polygon

from test_g2_generality_20261201 import _built, _mirrored_words
from test_g2_review_20261201 import TURNS, WORDS_B, _MSheet, _one_of, _read

HOUSE_WS, HOUSE_HS = [3.0, 4.6, 3.4], [3.6, 4.8]


def _steps(sh, q, size, lines=None, run=None):
    """A drawn stair at ``q``: its size only (outside steps drawn as a block), or with one flight running ``run``
    along the walking direction (local y) with ``lines`` tread lines."""
    st = SimpleNamespace(center=sh.p(q), type="stair", size=size)
    if run is not None:
        st.details = {"stair": {"flights": [{"start": sh.p((q[0], q[1] - run / 2)),
                                             "end": sh.p((q[0], q[1] + run / 2)), "lines": lines or 3}]}}
    sh.stairs.append(st)


def _box(sh, x0, y0, w, h, t):
    """Four walls of a closed unlabelled outline (a stair hall, a carport)."""
    for p0, p1 in (((0, 0), (w, 0)), ((w, 0), (w, h)), ((w, h), (0, h)), ((0, h), (0, 0))):
        sh.wall((x0 + p0[0], y0 + p0[1]), (x0 + p1[0], y0 + p1[1]), t)


# ================================================================ G2-0
@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("steps", ("3.0 x 1.2 block", "1.2 x 1.0 block", "3.0 wide, 4 risers, 1.1 m run",
                                   "storey flight 2.8 m", "16 risers"))
def test_g0_10_outside_steps_are_no_core_however_wide(turn, steps):
    """Probe G0-10: a house and a different annex 6 m apart with outside steps in the strip between them: a 3.0 x 1.2 m
    flight (its longer side across the walking direction) or a 1.2 x 1.0 m one makes no core; a storey's stair (a
    flight of 2.8 m along its walking direction, or 16 risers) does."""
    sh = _MSheet(turn[0], turn[1], (0.0, 0.0))
    a = sh.flat(0.0, 0.0, HOUSE_WS, HOUSE_HS, 0.25, 0.1)
    b = sh.flat(11.0 + 0.25 + 6.0, 0.0, [4.0, 2.0], [3.0], 0.25, 0.1, words=WORDS_B)
    q = (11.25 + 1.5, 1.5)
    if steps == "3.0 x 1.2 block":
        _steps(sh, q, (3.0, 1.2))
    elif steps == "1.2 x 1.0 block":
        _steps(sh, q, (1.2, 1.0))
    elif steps == "3.0 wide, 4 risers, 1.1 m run":
        _steps(sh, q, (3.0, 1.2), lines=4, run=1.1)
    elif steps == "storey flight 2.8 m":
        _steps(sh, q, (1.2, 2.8), lines=10, run=2.8)
    else:
        _steps(sh, q, (1.2, 2.2), lines=16, run=2.2)
    res = _read(sh)
    assert len(_built(res, a)) == len(a)
    core = steps in ("storey flight 2.8 m", "16 risers")
    assert (len(_built(res, b)) == len(b)) == core, res.part_decisions
    if not core:
        assert res.part_decisions[-1]["rule"] == "r1_far" and res.unbuilt_parts


@pytest.mark.parametrize("turn", TURNS)
def test_g0_10_a_walled_stair_hall_between_two_parts_is_a_core(turn):
    """G2 re-review (a stair is a core when walls enclose it): a stair drawn by its size only inside a walled stair
    hall lying in the strip between a house and its annex is a common core; the annex is a wing across it."""
    sh = _MSheet(turn[0], turn[1], (0.0, 0.0))
    a = sh.flat(0.0, 0.0, HOUSE_WS, HOUSE_HS, 0.25, 0.1)
    b = sh.flat(11.25 + 6.0, 0.0, [4.0, 2.0], [3.0], 0.25, 0.1, words=WORDS_B)
    _box(sh, 11.25 + 1.5, 0.5, 3.0, 2.4, 0.2)                          # the hall's walls, apart from both parts
    _steps(sh, (11.25 + 3.0, 1.7), (1.2, 2.2))
    res = _read(sh)
    assert len(_built(res, a)) == len(a) and len(_built(res, b)) == len(b), res.part_decisions


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("between", ("MERDİVEN", "SAHANLIK", "storey stair", "outside stair"))
def test_g0_9_a_first_floor_of_a_similar_grid_is_no_twin(turn, between):
    """Probe G0-9: the ground floor and the first floor drawn 4 m apart, a similar 3 x 2 room grid (the first floor's
    partitions 0.3 m off, other room names), with MERDİVEN, SAHANLIK, a storey stair or wide outside steps between
    them: the first floor is not built as rooms of the ground floor (one of the two equal parts is the main one)."""
    sh = _MSheet(turn[0], turn[1], (4.0, -2.0))
    ws, hs = [3.4, 3.6, 3.2], [3.8, 4.2]
    a = sh.flat(0.0, 0.0, ws, hs, 0.25, 0.1)
    W = sum(ws)
    b = sh.flat(W + 0.25 + 4.0, 0.0, [3.1, 3.9, 3.2], [3.5, 4.5], 0.25, 0.1,
                words=["YATAK ODASI", "BANYO", "ODA", "ODA", "YATAK ODASI", "BALKON"])
    q = (W + 0.25 + 2.0, 3.0)
    if between in ("MERDİVEN", "SAHANLIK"):
        sh.label(between, q)
    elif between == "storey stair":
        _steps(sh, q, (1.2, 2.8), lines=17, run=2.8)
    else:
        _steps(sh, q, (3.0, 1.2))
    res = _read(sh)
    assert _one_of(res, a, b), res.part_decisions
    assert res.part_decisions[-1]["rule"] in ("r1_far_repeat", "r1_copy_beside"), res.part_decisions


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("how", ("same grid mirrored", "same rooms, grid 0.3 m off"))
def test_g0_9_a_twin_lands_tightly_or_holds_the_same_rooms(turn, how):
    """G2 re-review (a twin needs a tight face fit or the same set of room names): twin flats mirrored across a stair
    hall (MERDİVEN) are built when their faces land at 0.9 overlap, or when their grid differs by 0.3 m but they hold
    the same room names."""
    sh = _MSheet(turn[0], turn[1], (0.0, 0.0))
    ws, hs = [3.0, 4.8], [3.6, 5.0]
    a = sh.flat(0.0, 0.0, ws, hs, 0.25, 0.1)
    x1 = sum(ws) + 0.25 + 3.0
    if how == "same grid mirrored":
        b = sh.flat(x1, 0.0, list(reversed(ws)), hs, 0.25, 0.1, words=_mirrored_words(2, 2))
    else:
        b = sh.flat(x1, 0.0, [3.3, 4.5], [3.9, 4.7], 0.25, 0.1)
    sh.label("MERDİVEN", (sum(ws) + 0.25 + 1.5, 4.0))
    res = _read(sh)
    assert len(_built(res, a)) == len(a) and len(_built(res, b)) == len(b), res.part_decisions
    assert res.part_decisions[-1]["rule"] == "r1_twin_flat"


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("share", (0.53, 0.70))
def test_g0_11_a_stack_decision_never_drops_the_largest_part(turn, share):
    """Probe G0-11: a house (11 x 8.4 m) and a detached garage-studio of 53 % (or 70 %) of its area 10 m away, the
    upper level only over the garage: the garage-studio the other levels stack on is the main part and the house, the
    largest part, is built beside it."""
    sh = _MSheet(turn[0], turn[1], (0.0, 0.0))
    a = sh.flat(0.0, 0.0, HOUSE_WS, HOUSE_HS, 0.25, 0.1)
    gx = 11.25 + 10.0
    side = math.sqrt(share * 11.25 * 8.65)
    gw, gh = round(side * 0.9, 2), round(side / 0.9, 2)
    b = sh.flat(gx, 0.0, [gw / 2, gw / 2], [gh], 0.25, 0.1, words=WORDS_B[:2])
    foot = Polygon([sh.p(q) for q in ((gx - 0.125, -0.125), (gx + gw + 0.125, -0.125), (gx + gw + 0.125, gh + 0.125),
                                      (gx - 0.125, gh + 0.125))])
    res = _read(sh, stack=[foot])
    assert len(_built(res, a)) == len(a), res.part_decisions
    assert len(_built(res, b)) == len(b), res.part_decisions
    rules = [d["rule"] for d in res.part_decisions]
    assert rules[0] == "r1_main_stacked" and "r1_largest_kept" in rules, rules


@pytest.mark.parametrize("turn", TURNS)
def test_g0_11_an_unlabelled_stacked_part_stays_a_question(turn):
    """G2 re-review: a stacked part with no room label (a carport outline the upper level overhangs) is not promoted:
    the house stays the main part and the architect is asked about the other part."""
    sh = _MSheet(turn[0], turn[1], (0.0, 0.0))
    a = sh.flat(0.0, 0.0, HOUSE_WS, HOUSE_HS, 0.25, 0.1)
    gx = 11.25 + 10.0
    _box(sh, gx, 0.0, 6.8, 7.0, 0.25)
    foot = Polygon([sh.p(q) for q in ((gx - 0.125, -0.125), (gx + 6.925, -0.125), (gx + 6.925, 7.125),
                                      (gx - 0.125, 7.125))])
    res = _read(sh, stack=[foot])
    assert len(_built(res, a)) == len(a)
    assert res.part_decisions[0]["rule"] == "r1_main_largest", res.part_decisions
    assert any("holds no room label" in w for w in res.warnings), res.warnings


# ================================================================ G2-4 (W3 a)
@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("ents", ("distinct", "HATCH:1", "HATCH:1,LINE:7"))
def test_w3a_6_a_corridor_is_a_passage_whatever_entity_its_walls_share(turn, ents):
    """Probe W3a-6: a 1.2 m corridor between two crossing walls through a wall line is a passage when every wall of the
    drawing is one hatch (entity HATCH:1, its many loops) or the crossing walls carry HATCH:1 with a line of their own:
    the U test is by geometry, and nothing joins the two crossing walls."""
    import dataclasses

    from test_g2_review_20261201 import P
    from wenart.ingest.generic import openings as O
    pl = P(turn[0], turn[1], (2.0, 3.0))
    a, tc, gap, t = 3.0, 0.15, 1.2, 0.2
    b0 = a + tc + gap + tc
    pl.wall((-1.0, 0.0), (a, 0.0), t)
    pl.wall((b0, 0.0), (b0 + 3.0, 0.0), t)
    pl.wall((-1.0, -3.0), (-1.0, 3.0), 0.2)
    pl.wall((b0 + 3.0, -3.0), (b0 + 3.0, 3.0), 0.2)
    pl.wall((a + tc / 2, -3.0), (a + tc / 2, 3.0), tc)
    pl.wall((b0 - tc / 2, -3.0), (b0 - tc / 2, 3.0), tc)
    if ents != "distinct":
        pl.walls = [dataclasses.replace(w, entity=ents if k in (4, 5) else "HATCH:1") for k, w in enumerate(pl.walls)]
    _walls, openings, log, _owned = O.gaps_and_openings(pl.walls, pl.strokes, "plan.dxf", 1,
                                                        wall_strokes=pl.wall_strokes)
    assert [e for e in log if e.get("kind") == "corridor"], log
    assert [o for o in openings if not o.virtual] == []
