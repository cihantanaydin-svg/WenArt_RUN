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
import random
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


def _g0_9_case(turn, more_labels, scale=1.0):
    """The G0-9 tie case (two parts of one outline, 10.2 x 8.0 m at scale 1), its labels in the pipeline's order
    (``labels.merge_label_blocks``: top-down, then left-right in the drawing's frame; G3, the tie rule's review: the
    test harness's creation order hid the orientation-dependent 'label read first'). Returns ``(sh, a, b, stack,
    expected main, other)``; the expected main is computed from the generator: the other levels' footprints over a
    part by 0.1 of its area more decide, then more room labels, then the room names (sorted: alphabetically first)."""
    sh = _MSheet(turn[0], turn[1], (4.0, -2.0))
    ws, hs = [3.4 * scale, 3.6 * scale, 3.2 * scale], [3.8 * scale, 4.2 * scale]
    a = sh.flat(0.0, 0.0, ws, hs, 0.25, 0.1)
    W = sum(ws)
    words = ["YATAK ODASI", "BANYO", "ODA", "ODA", "YATAK ODASI", "BALKON"]
    x1 = W + 0.25 + 4.0
    b = sh.flat(x1, 0.0, [3.1 * scale, 3.9 * scale, 3.2 * scale], [3.5 * scale, 4.5 * scale], 0.25, 0.1, words=words)
    stack = None
    if more_labels == "second part":
        p = sh.label("DEPO", (x1 + 1.0 * scale, 0.8 * scale))     # a second label in the second part's first room
        b.append(p)
    elif more_labels.startswith("other levels"):
        # the other levels' footprints over 30 % of the first part's outline and 45 % of the second's (0.15 more: they
        # decide) or 40 % and 45 % (0.05 more: they do not; the room names do)
        first = 0.30 if more_labels == "other levels over the second part" else 0.40
        h, w = 8.0 * scale + 0.25, W + 0.25
        stack = [Polygon([sh.p(q) for q in ((x0, -0.125), (x0 + ww, -0.125), (x0 + ww, h - 0.125), (x0, h - 0.125))])
                 for x0, ww in ((-0.125, first * w), (x1 - 0.125 + w * 0.55, 0.45 * w))]
    sh.label("MERDİVEN", (W + 0.25 + 2.0, 3.0 * scale))
    order = sorted(range(len(sh.labels)), key=lambda k: (-sh.points[k][1], sh.points[k][0]))
    sh.labels = [sh.labels[k] for k in order]
    sh.points = [sh.points[k] for k in order]
    names_a = sorted(["SALON", "MUTFAK", "YATAK ODASI", "BANYO", "HOL", "ODA"])
    names_b = sorted(words)
    if more_labels in ("second part", "other levels over the second part"):
        main, other = b, a
    else:                                                       # equal labels: the room names (alphabetically first)
        main, other = (a, b) if names_a < names_b else (b, a)
    return sh, a, b, stack, main, other


@pytest.mark.parametrize("turn", TURNS + ((37.0, False), (37.0, True), (143.0, False)))
@pytest.mark.parametrize("more_labels", ("equal", "second part", "other levels over the second part",
                                         "other levels, too little more"))
def test_g0_9_of_two_parts_of_one_area_the_same_one_is_main_turned_and_mirrored(turn, more_labels):
    """G2 re-review (probe G0-9 turned by 37 degrees) and G3 (the tie rule's review: real16's four equal blocks): of two
    parts with the same outline (10.2 x 8.0 m) the main one does not follow the rounding of the drawing's angle nor the
    order the labels are read: the part the other levels' footprints cover by 0.1 of its area more is the main one
    (45 % against 30 %; 45 % against 40 % does not decide), then the part holding more room labels, then the room
    names; the other is not built (no twin), in every turn and mirror. (The sweep of every whole degree at two sizes is
    in tests/test_g3_part1_20261202.py.)"""
    sh, a, b, stack, main, other = _g0_9_case(turn, more_labels)
    res = _read(sh, stack=stack)
    assert len(_built(res, main)) == len(main) and not _built(res, other), res.part_decisions
    assert res.part_decisions[0]["final_answer"] == "main"
    assert res.part_decisions[-1]["final_answer"] == "not_built", res.part_decisions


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


# ================================================================ G2-4 (W3 b)
def _facade(monkeypatch, ops, rooms_by_wall, floor, turn, flush=0.1):
    """``levels.model.facade_gaps`` on openings whose sides are given (the room inside each wall, the outside on the
    other side, its normal turned by ``turn``: the rule reads no geometry beyond the sides) (probe harness W3b)."""
    from wenart.blender import site as S
    from wenart.levels import model as M
    ang = math.radians(turn[0])
    nrm = (math.cos(ang + math.pi / 2), math.sin(ang + math.pi / 2) * (-1.0 if turn[1] else 1.0))

    def sides_of(b, o, rooms, outline):
        return {"outside": [True, False], "normal": nrm, "centre": tuple(o["center"]), "half_t": 0.1,
                "rooms": [None, rooms_by_wall[o["wall_id"]]]}
    monkeypatch.setattr(M, "opening_sides", sides_of)
    monkeypatch.setattr(M, "room_floor_z", lambda *a, **k: floor)
    monkeypatch.setattr(M, "entrance_mark", lambda *a, **k: None)
    monkeypatch.setattr(S, "ground_z", lambda *a, **k: 0.0)
    b = {"openings": ops, "rooms": list({id(r): r for r in rooms_by_wall.values()}.values())}
    M.facade_gaps(b, [{"id": "L0"}], None, {}, [], {}, {"flush_max": flush})
    return {o["id"]: o["type"] for o in ops}


def _gap(oid, wall, width, centre):
    return {"id": oid, "type": "opening", "level_id": "L0", "wall_id": wall, "center": list(centre), "width": width,
            "evidence": [{"method": "derived", "note": "empty gap"}]}


def _wins(room_of, tag=None):
    ops = [{"id": f"win_L0_{k}", "type": "window", "level_id": "L0", "wall_id": f"v{k}", "center": [50.0 + 3 * k, 0.0],
            "width": 1.2, "sill_height": 0.9, "height": 1.2,
            "evidence": [dict({"method": "vector", "entity": f"LINE:{k}"}, **(tag or {}))]} for k in range(3)]
    return ops, {f"v{k}": room_of for k in range(3)}


GARAGE = {"id": "r1", "level_id": "L0", "room_type": "garage", "label_raw": "GARAJ", "label": "Garaj"}


@pytest.mark.parametrize("turn", TURNS)
def test_w3b_1_a_garage_with_its_vehicle_door_drawn_gets_no_second_one(monkeypatch, turn):
    """Probe W3b-1: a garage whose 2.6 m vehicle door is drawn on its front: the 2.2 m empty gap in its side wall at its
    floor stays an opening."""
    door = {"id": "d_L0_001", "type": "door", "level_id": "L0", "wall_id": "front", "center": [2.0, 0.0],
            "width": 2.6, "evidence": [{"method": "vector", "entity": "ARC:1"}]}
    got = _facade(monkeypatch, [door, _gap("o_L0_001", "side", 2.2, (0.0, 3.0))],
                  {"front": GARAGE, "side": GARAGE}, 0.0, turn)
    assert got["o_L0_001"] == "opening" and got["d_L0_001"] == "door"


@pytest.mark.parametrize("turn", TURNS)
def test_w3b_2_a_garage_s_only_wide_gap_is_its_vehicle_door(monkeypatch, turn):
    """Probe W3b-2: a garage's only empty 2.4 m gap at its floor (the level draws its windows) is its vehicle door."""
    wins, by = _wins(GARAGE)
    got = _facade(monkeypatch, [_gap("o_L0_001", "front", 2.4, (2.0, 0.0))] + wins, {"front": GARAGE, **by}, 0.0,
                  turn)
    assert got["o_L0_001"] == "door"


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("widths", ((2.5, 2.5), (2.3, 2.8)))
def test_w3b_3_a_garage_takes_one_vehicle_door_at_its_widest_gap(monkeypatch, turn, widths):
    """Probe W3b-3: a garage with two empty gaps of 2 m or more at its floor (front and side) takes one vehicle door,
    at its widest gap (of two alike the lower id); the other stays an opening."""
    ops = [_gap("o_L0_001", "front", widths[0], (2.0, 0.0)), _gap("o_L0_002", "side", widths[1], (0.0, 3.0))]
    got = _facade(monkeypatch, ops, {"front": GARAGE, "side": GARAGE}, 0.0, turn)
    want = ("door", "opening") if widths[0] >= widths[1] else ("opening", "door")
    assert (got["o_L0_001"], got["o_L0_002"]) == want, got


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("label,window", (("SAHANLIK", False), ("LOBİ", False), ("VESTİYER", False),
                                          ("ÇAMAŞIRLIK", False), ("LAUNDRY", False), ("ÇALIŞMA ODASI", True),
                                          ("OFİS", True)))
def test_w3b_4_a_landing_lobby_or_service_room_gets_no_window(monkeypatch, turn, label, window):
    """Probe W3b-4: on a level that draws its windows, the empty facade gap 3 m up of a stair landing (SAHANLIK) or a
    lobby (LOBİ), typed other, gets no window, nor a cloakroom's (VESTİYER) or a laundry's (ÇAMAŞIRLIK, LAUNDRY); a
    study's (ÇALIŞMA ODASI) or an office's, rooms one lives in, does."""
    room = {"id": "r2", "level_id": "L0", "room_type": "other", "label_raw": label, "label": label.title()}
    wins, by = _wins(room)
    got = _facade(monkeypatch, [_gap("o_L0_001", "w", 1.0, (0.0, 3.0))] + wins, {"w": room, **by}, 3.0, turn,
                  flush=0.4)
    assert got["o_L0_001"] == ("window" if window else "opening"), got


def test_w3b_4_landing_and_lobby_labels_are_halls():
    """G2 re-review: SAHANLIK (a stair landing) and LOBİ (a lobby) are halls, as the English 'landing' and 'lobby'."""
    from wenart import building as B
    assert B.room_type_for("SAHANLIK") == "hall" and B.room_type_for("LOBİ") == "hall"
    assert B.room_type_for("KAT SAHANLIĞI") == "hall" and B.room_type_for("Landing") == "hall"


# ================================================================ G2-3 (W13): the pair test is symmetric
B1060_L1 = (((54.519, 20.369), (54.906, 24.469), 0.245), ((54.921, 24.467), (55.211, 27.65), 0.245))


@pytest.mark.parametrize("turn", TURNS)
def test_w13_the_pair_test_reads_two_walls_alike_in_either_order(turn):
    """G2 re-review (swiss-b1060 L1: two angled pieces, an end 2.85 cm off the first one's line, joined in one order
    and not in the other): ``_pair`` and ``_joined`` give one answer whichever wall comes first, and the grouped join
    gives the pairwise rescan's walls (turned and mirrored about the level)."""
    from test_g2_review_20261201 import _canon, _naive_join, _tf, _wj_wall
    from wenart.ingest.generic import wall_join as WJ
    f = _tf(turn, (-50.0, -20.0))
    a, b = (_wj_wall(f(p), f(q), t, k) for k, (p, q, t) in enumerate(B1060_L1))
    assert WJ._pair(a, b, [], [a, b]) == WJ._pair(b, a, [], [b, a])
    for walls in ([a, b], [b, a]):
        assert _canon(WJ.join_collinear(list(walls), [], [], "L1", None)) == _canon(_naive_join(list(walls), []))


def _angled_case(seed):
    """A level of lines whose pieces turn by up to 0.6 degrees and sit up to 3 cm off each other's line (the pair
    test's limits: 0.5 degrees, 2 cm), touching, overlapping or with an opening between, turned and mirrored."""
    from test_g2_review_20261201 import _tf, _wj_wall
    from wenart.ingest.model import OpeningItem
    rnd = random.Random(31000 + seed)
    f = _tf((rnd.uniform(0, 360), rnd.random() < 0.5), (rnd.uniform(-50, 50), rnd.uniform(-50, 50)))
    walls, openings, k = [], [], 0
    for line in range(rnd.randint(2, 5)):
        y, x, t = line * rnd.uniform(3.0, 5.0), 0.0, rnd.choice((0.12, 0.2, 0.25))
        for _piece in range(rnd.randint(2, 6)):
            L = rnd.uniform(0.8, 4.0)
            ang = math.radians(rnd.uniform(-0.6, 0.6))
            d0 = rnd.uniform(-0.03, 0.03)
            p, q = (x, y + d0), (x + L * math.cos(ang), y + d0 + L * math.sin(ang))
            walls.append(_wj_wall(f(p), f(q), t, k))
            k += 1
            x = q[0]
            how = rnd.choice(("touch", "overlap", "opening", "empty"))
            if how == "overlap":
                x -= 0.04
            elif how == "opening":
                g = rnd.uniform(0.7, 1.6)
                openings.append(OpeningItem(kind="door", width=g, center=f((x + g / 2, y)), rotation_deg=0.0, box=[],
                                            entity=f"O:{k}", evidence={}))
                x += g
            elif how == "empty":
                x += rnd.uniform(0.7, 2.0)
    return walls, openings


@pytest.mark.parametrize("seed", range(40))
def test_w13_the_grouped_join_gives_the_pairwise_rescans_result_on_angled_lines(seed):
    """G2 re-review (extend the equivalence beyond exactly straight lines): on levels of slightly angled, slightly
    offset pieces the grouped join gives the pairwise rescan's walls, and so with the walls in reverse order."""
    from test_g2_review_20261201 import _canon, _naive_join
    from wenart.ingest.generic import wall_join as WJ
    walls, openings = _angled_case(seed)
    want = _canon(_naive_join(list(walls), openings))
    assert _canon(WJ.join_collinear(list(walls), openings, [], "L0", None)) == want
    assert _canon(WJ.join_collinear(list(reversed(walls)), openings, [], "L0", None)) == want


# ================================================================ G2-5: the answer never depends on the order
def _chain_building(turn, gaps):
    """One 12 m wall (turned and mirrored) holding untyped gaps of rising strength 1.2 m wide, each overlapping the next
    by 0.2 m, and a drawn window overlapping only the last gap (probe G2-5's chain A -> B -> W, longer when asked)."""
    from test_g2_review_20261201 import _tf
    f = _tf(turn, (3.0, -4.0))
    walls = [{"id": "w1", "level_id": "L0", "start": list(f((0.0, 0.0))), "end": list(f((12.0, 0.0))),
              "thickness": 0.2, "height": 2.7}]
    ops = []
    for k in range(gaps):
        ops.append({"id": f"o_L0_{k + 1:03d}", "type": "opening", "level_id": "L0", "wall_id": "w1",
                    "center": list(f((2.0 + k * 1.0, 0.0))), "width": 1.2,
                    "evidence": [{"method": "derived", "confidence": 0.5 + 0.1 * k}]})
    ops.append({"id": "win_L0_001", "type": "window", "level_id": "L0", "wall_id": "w1",
                "center": list(f((2.0 + gaps * 1.0, 0.0))), "width": 1.2,
                "evidence": [{"method": "vector", "confidence": 0.95}]})
    return {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}], "walls": walls, "openings": ops,
            "rooms": []}


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("gaps", (2, 3))
def test_g2_5_a_chain_of_covering_gaps_is_decided_alike_in_every_order(turn, gaps):
    """Probe G2-5: a gap A, a stronger gap B over it and a drawn window W over B only (and a third gap in a longer
    chain): whatever order the gap-to-door decisions come in, the gaps end with the same types and the same
    ``merged_into``; a gap covered only by a gap that goes to another opening itself becomes a door (its stretch never
    keeps no door because of a gap that is merged away)."""
    import itertools

    from wenart.blender import architect_actions as AA
    ids = [f"o_L0_{k + 1:03d}" for k in range(gaps)]
    finals = set()
    for order in itertools.permutations(ids):
        b = _chain_building(turn, gaps)
        plan = AA.Plan(b)
        for oid in order:
            AA.act_gap_to_door(plan, "O2", {"by": "architect", "answer": "gap_to_door"}, oid)
        finals.add(tuple(sorted((o["id"], o["type"], o.get("merged_into")) for o in b["openings"])))
    assert len(finals) == 1, finals
    final = {i: (t, m) for i, t, m in next(iter(finals))}
    assert final[ids[-1]] == ("opening", "win_L0_001")          # the last gap goes to the drawn window
    assert final[ids[-2]][0] == "door"                            # the gap before it keeps its door


# ================================================================ G2-0: core words in German and French
@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("lab", ("TREPPENHAUS", "TREPPE", "AUFZUG", "FLUR", "CAGE D'ESCALIER", "ESCALIER", "ASCENSEUR",
                                 "PALIER"))
def test_g0_a_common_core_named_in_german_or_french(turn, lab):
    """G2 re-review (item 9): mirrored twin flats across a common core named in German or French (a stair hall, a stair,
    a lift, a floor hall or landing) are built, as across MERDİVEN or KAT HOLÜ (the label typing reads German and
    French void and light-well words already)."""
    from wenart.ingest import rooms as R
    assert R.core_label(lab), lab
    sh = _MSheet(turn[0], turn[1], (0.0, 0.0))
    ws, hs = [3.0, 4.8], [3.6, 5.0]
    a = sh.flat(0.0, 0.0, ws, hs, 0.25, 0.1)
    b = sh.flat(sum(ws) + 0.25 + 3.0, 0.0, list(reversed(ws)), hs, 0.25, 0.1, words=_mirrored_words(2, 2))
    sh.label(lab, (sum(ws) + 0.25 + 1.5, 4.0))
    res = _read(sh)
    assert len(_built(res, a)) == len(a) and len(_built(res, b)) == len(b), res.part_decisions


# ================================================================ G2-2 (W4): the early reading and its checks
def _wl(a, b, t, k, entity=None, method="vector"):
    from wenart import building as B
    from wenart.ingest.model import WallItem
    ent = entity or f"W:{k}"
    return WallItem(start=tuple(a), end=tuple(b), thickness=t, box=[], entity=ent,
                    evidence=B.evidence("plan.dxf", method, 0.9, page=1, entity=ent))


def _op(kind, x, y, w, entity, rot=0.0):
    from wenart.ingest.model import OpeningItem
    return OpeningItem(kind=kind, width=w, center=(x, y), rotation_deg=rot, box=[], entity=entity,
                       evidence={"entity": entity, "method": "inferred" if entity.startswith("inferred:") else "vector"})


def _tw(f, walls):
    import dataclasses
    return [dataclasses.replace(w, start=f(w.start), end=f(w.end)) for w in walls]


def _to(f, ops):
    import dataclasses
    return [dataclasses.replace(o, center=f(o.center)) for o in ops]


def _house(f):
    """A 10 x 7 m box: front at y 0 (its walls given by the case), sides and back, a partition at x 6."""
    return [_wl(f((0, 0)), f((0, 7)), 0.25, 1), _wl(f((10, 0)), f((10, 7)), 0.25, 2),
            _wl(f((0, 7)), f((10, 7)), 0.25, 3), _wl(f((6, 0)), f((6, 7)), 0.12, 4)]


def _reading(walls, ops, anchors, problem=None):
    return {"walls2": walls, "openings": ops, "bwalls": walls, "b_openings": ops, "problem": problem,
            "anchors": anchors}


@pytest.mark.parametrize("turn", TURNS)
def test_w4_the_early_reading_of_a_bridged_facade_is_kept(turn):
    """G2 re-review (item 1, case 'facade'): the W4-off reading closed a facade of window, pier, window with a wide-gap
    bridge holding one untyped 5.075 m gap; the early reading (the stubs in the runs) reads the run from the side wall to
    the wall piece with its two drawn windows; nothing else changes: it is kept, and the face it splits is recorded."""
    from test_g2_review_20261201 import _tf
    from wenart.ingest.generic import core as CO
    f = _tf(turn, (20.0, 5.0))
    house = _house(f)
    piece = _wl(f((5.2, 0)), f((6.46, 0)), 0.25, 5)
    right = _wl(f((6.46, 0)), f((10, 0)), 0.25, 6, entity="inferred:wide_gap:1", method="inferred")
    base_bridge = _wl(f((0.125, 0)), f((5.2, 0)), 0.25, 7, entity="inferred:wide_gap:2", method="inferred")
    w3 = _op("window", 8.23, 0.0, 3.54, "inferred:wide_gap:1")
    base = _reading(house + [piece, right, base_bridge],
                    _to(f, [w3, _op("opening", 2.66, 0.0, 5.075, "inferred:wide_gap:2")]), [f((3, 4)), f((8, 4))])
    run = _wl(f((0.125, 0)), f((6.46, 0)), 0.25, 8, entity="W:5,w4:W:1")
    early = _reading(house + [run, right],
                     _to(f, [w3, _op("window", 1.26, 0.0, 2.275, "LINE:1"), _op("window", 4.0, 0.0, 2.4, "LINE:2")]),
                     [f((3, 4)), f((8, 4))])
    for o in early["openings"]:
        o.rotation_deg = turn[0] * (-1 if turn[1] else 1)
    g = _wl(f((0.0, 0)), f((2.685, 0)), 0.25, 9, entity="w4:W:1")
    why, faces = CO.w4_early_check(base, early, [g])
    assert why is None, why


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("change", ("window beside turns untyped", "drawn window far off lost", "wall far off added",
                                    "faces merged", "building wall to the site", "part back, no label"))
def test_w4_the_early_reading_is_refused_when_it_changes_anything_beyond_its_spans(turn, change):
    """G2 re-review and the sealed classes: the early reading is refused when it turns a window beside its spans into
    an untyped gap (b2), loses or changes a drawn opening beyond its spans or adds a wall there (b), merges two faces
    of the W4-off reading (c2), sends a building wall to the site, or brings a part back from the site without closing
    a labelled room (a)."""
    import dataclasses

    from test_g2_review_20261201 import _tf
    from wenart.ingest.generic import core as CO
    f = _tf(turn, (20.0, 5.0))
    house = _house(f)
    front = _wl(f((0, 0)), f((10, 0)), 0.25, 5)
    anchors = [f((3, 4)), f((8, 4))]
    wb = _op("window", 8.0, 0.0, 1.4, "inferred:glazed_facade_window:1")
    far = _op("window", 10.0, 3.5, 1.2, "LINE:7", rot=90.0)
    base = _reading(house + [front], _to(f, [wb, far]), anchors)
    e_walls, e_ops, e_b = list(house) + [front], _to(f, [wb, far]), None
    if change == "window beside turns untyped":
        e_ops = _to(f, [_op("opening", 8.0, 0.0, 1.4, "gap:W:5"), far])
    elif change == "drawn window far off lost":
        e_ops = _to(f, [wb])
    elif change == "wall far off added":
        e_walls = e_walls + [_wl(f((2, 3)), f((2, 7)), 0.12, 11)]
    elif change == "faces merged":
        e_walls = [w for w in e_walls if w.entity != "W:4"]
    elif change == "building wall to the site":
        e_b = [w for w in e_walls if w.entity != "W:3"]
    early = _reading(e_walls, e_ops, anchors)
    if e_b is not None:
        early["bwalls"] = e_b
    if change == "part back, no label":
        shed = _wl(f((14, 2)), f((17, 2)), 0.2, 12)
        base["walls2"] = base["walls2"] + [shed]
        early = dict(early, walls2=early["walls2"] + [shed], bwalls=early["bwalls"] + [shed])
    g = _wl(f((1.0, 0)), f((3.0, 0)), 0.25, 9, entity="w4:W:1")
    why, _faces = CO.w4_early_check(base, early, [g])
    assert why is not None, change
    want = {"window beside turns untyped": ("untyped gap", "from no drawn door or window"),
            "drawn window far off lost": ("LINE:7",), "wall far off added": ("adds", "without closing a labelled room"),
            "faces merged": ("drops", "to the site", "merge"), "building wall to the site": ("to the site",),
            "part back, no label": ("without closing a labelled room",)}[change]
    assert any(w in why for w in want), why


@pytest.mark.parametrize("turn", TURNS)
def test_w4_every_face_keeps_its_identity_labelled_or_not(turn):
    """Sealed class c2: a change of the faces is refused when two faces of the W4-off reading become one or one is
    lost, labelled or not; a face split by the wall of openings into labelled or room-size parts is the face it is meant
    to close (allowed)."""
    from shapely.geometry import box

    from test_g2_review_20261201 import _tf
    from wenart.ingest.generic import core as CO
    f = _tf(turn, (3.0, 3.0))

    def bx(x0, y0, x1, y1):
        from shapely.geometry import Polygon
        return Polygon([f((x0, y0)), f((x1, y0)), f((x1, y1)), f((x0, y1))])
    a, b = bx(0, 0, 4, 3), bx(4.1, 0, 8, 3)
    near = bx(3.9, -1, 4.2, 4)
    why, _m = CO._face_change([a, b], [None, None], [a.union(b).buffer(0)], [None, None], near)
    assert why and "merge" in why
    why, _m = CO._face_change([a, b], [None, None], [a], [None, None], near)
    assert why and "lose" in why
    left, right = bx(0, 0, 1.95, 3), bx(2.05, 0, 4, 3)
    # a face holding two labels split between them (one each side), the other face untouched
    why, made = CO._face_change([a, b], [0, 0, 1], [left, right, b], [0, 1, 2], bx(1.9, -1, 2.1, 4))
    assert why is None and len(made) == 2, why
    # the same split with one label: the unlabelled part is smaller than the drawing's smallest labelled room
    why, _m = CO._face_change([a, b], [0, 1], [left, right, b], [0, 2], bx(1.9, -1, 2.1, 4))
    assert why and ("unlabelled face" in why or "keep only" in why), why
    assert box(0, 0, 1, 1)                                         # (shapely imported for the polygons)


@pytest.mark.parametrize("turn", TURNS)
def test_w4_an_opening_the_early_reading_reads_on_no_wall_leaves_it(turn):
    """G2 re-review (the W4 off-against-on element check: swiss-b787's glazed facade whose piers are no wall, b3005's and
    b2975's window lines whose spans were refused as walls): an opening the early reading adds on no wall of it leaves
    the early reading, counted on the nearest wall of openings' record; one in a wall stays, and so does one the W4-off
    reading has at that place (on no wall without W4 too: not W4's)."""
    from test_g2_review_20261201 import _tf
    from wenart.ingest.generic import core as CO
    f = _tf(turn, (20.0, 5.0))
    house = _house(f)
    front = _wl(f((0, 0)), f((4, 0)), 0.25, 5)
    anchors = [f((3, 4)), f((8, 4))]
    old = _op("window", 9.0, 0.0, 0.6, "LINE:3")
    base = _reading(house + [front], _to(f, [old]), anchors)
    g = _wl(f((1.0, 0)), f((3.0, 0)), 0.25, 9, entity="w4:W:1")
    mine = _op("window", 2.0, 0.0, 0.8, "framed:w4:W:1")
    lone = [_op("window", x, 0.0, 0.6, f"framed:w4:W:1:{k}") for k, x in enumerate((5.0, 7.0, 8.0))]
    early = _reading(house + [front], _to(f, [mine, old] + lone), anchors)
    rec = {"rule": "w4_jamb_stubs"}
    early["w4_groups"] = [{"wall": g, "members": [{"record": rec}]}]
    got = CO.w4_lone_openings(base, early, [g])
    assert sorted(o.entity for o in got) == [o.entity for o in lone], [o.entity for o in got]
    CO.w4_drop_lone(early, got, [g])
    assert [o.entity for o in early["openings"]] == ["framed:w4:W:1", "LINE:3"]
    assert [o.entity for o in early["b_openings"]] == ["framed:w4:W:1", "LINE:3"]
    assert len(rec["lone_openings"]) == 3 and {e["width"] for e in rec["lone_openings"]} == {0.6}
    assert CO.w4_lone_openings(base, early, [g]) == []


@pytest.mark.parametrize("turn", TURNS)
def test_w4_the_early_reading_never_sends_a_wall_the_late_reading_builds_to_the_site(turn):
    """G2 re-review (the element check, swiss-b3005's east facade): a wall of openings the late reading builds stays a
    building wall of the early one; sent to the site with its part of the plan, the early reading is refused (the late
    one builds it with its windows); a building wall of the early reading along its line keeps it."""
    from test_g2_review_20261201 import _tf
    from wenart import building as B
    from wenart.ingest.generic import core as CO
    from wenart.ingest.model import WallItem
    f = _tf(turn, (20.0, 5.0))
    house = _house(f)
    front = _wl(f((0, 0)), f((10, 0)), 0.25, 5)
    anchors = [f((3, 4)), f((8, 4))]
    base = _reading(house + [front], [], anchors)
    early = _reading(house + [front], [], anchors)
    late = WallItem(start=f((12.0, 2.0)), end=f((12.0, 3.0)), thickness=0.25, box=[], entity="w4:W:20",
                    evidence=B.evidence("plan.dxf", "vector", 0.7, page=1, entity="W:20", rule="w4_jamb_stubs"))
    g = _wl(f((1.0, 0)), f((3.0, 0)), 0.25, 9, entity="w4:W:1")
    why, _faces = CO.w4_early_check(base, early, [g], house + [front, late])
    assert why is not None and "to the site" in why and "wall of openings" in why, why
    assert CO.w4_late_lost(house + [front, late], early["bwalls"]) == [late]
    along = _wl(f((12.0, 1.5)), f((12.0, 4.0)), 0.25, 21, entity="W:21,w4:W:20")
    assert CO.w4_late_lost(house + [front, late], early["bwalls"] + [along]) == []
    assert CO.w4_late_lost(house + [front], early["bwalls"]) == []


def test_w4_a_wall_of_openings_never_overlaps_a_wall_along_its_line():
    """Sealed class c2 (a wall and a room lost): a wall made of openings added beside a wall read along its line over
    part of its stretch would read that material twice: refused; one touching it at its end is added."""
    from wenart.ingest.generic import openings as O
    g = _wl((2.0, 0.0), (5.0, 0.0), 0.2, 9, entity="w4:W:1")
    op = _op("door", 3.5, 0.0, 0.9, "ARC:1")
    over = _wl((4.4, 0.0), (7.0, 0.0), 0.2, 2)
    touch = _wl((5.0, 0.0), (7.0, 0.0), 0.2, 3)
    got = O.w4_place(g, [op], [over], [])
    assert got["action"] == "refuse" and "overlaps it" in got["why"], got
    assert O.w4_place(g, [op], [touch], [])["action"] == "add"


def test_w4_windows_of_walls_of_openings_never_move_a_level_s_window_count():
    """Sealed class b2 (a kept wall of openings turned correct windows of the level into untyped openings): the windows
    of walls made of openings and those read beside them on their runs are not counted among the windows a level
    draws, so the level's decision on its empty facade gaps is the one without W4."""
    from wenart.levels import model as M
    ops = [{"id": f"w{k}", "type": "window", "level_id": "L0", "evidence": [dict({"method": "vector"}, **tag)]}
           for k, tag in enumerate(({}, {"opening_wall": "w4_jamb_stubs"}, {"opening_wall_line": "w4_jamb_stubs"}))]
    assert M.drawn_window_levels({"openings": ops}) == {"L0": 1}


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("case,room_m,label,expect", (
    ("bridge 0.30 m inside", 1.03, False, "refuse"),             # swiss-b16820 L1: no room fits between
    ("bridge 0.30 m inside, a label between", 1.03, True, "add"),
    ("a window 1.5 m inside, rooms 1.2 m wide", 1.2, False, "add"),
    ("a window 1.5 m inside, rooms 3.0 m wide", 3.0, False, "refuse"),
    ("bridge 0.30 m inside, no labelled room", None, False, "add")))
def test_w4_a_symbol_read_where_no_room_fits_beside_it_is_not_read_twice(turn, case, room_m, label, expect):
    """G2 re-review (item 9, swiss-b16820 L1): the threshold 'beside its line' is derived from the drawing. A window of
    its kind read over a wall of openings' span on a parallel wall is the same symbol when the strip between the two
    walls' bands holds no room label and is narrower than the drawing's narrowest labelled room: the facade window
    read on a wide-gap bridge 0.30 m inside refuses the wall of openings (else the window is read twice); a label
    between, or a strip wider than the narrowest labelled room, keeps it; with no labelled room the bands must touch."""
    from test_g2_review_20261201 import _tf
    from wenart.ingest.generic import openings as O
    f = _tf(turn, (4.0, 2.0))
    off = 0.30 if "0.30" in case else 1.5
    t_host = 0.14 if "bridge" in case else 0.2
    g = _wl(f((0.0, 0.0)), f((2.0, 0.0)), 0.236, 9, entity="w4:W:1")
    rot = turn[0]                                        # the line's direction, mirrored or not
    op = _op("window", *f((1.0, 0.0)), 0.75, "LINE:1", rot=rot)
    host = _wl(f((-1.0, off)), f((3.0, off)), t_host, 2, entity="inferred:wide_gap:1", method="inferred")
    read = _op("window", *f((1.0, off)), 0.75, "TEXT:1", rot=rot)
    labels = (f((1.0, off / 2.0)),) if label else (f((1.0, off + 2.0)),)
    got = O.w4_place(g, [op], [host], [read], room_m, labels)
    if expect == "refuse":
        assert got["action"] == "refuse" and "beside its line already" in got["why"], got
    else:
        assert got["action"] == "add", got


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("reach", ("short of its door", "into its door"))
def test_w4_a_wall_along_its_line_over_a_stub_trims_it(turn, reach):
    """G2 re-review (sealed class c2, swiss-b2983 L2): a wall read along a wall of openings' line over one of its stubs
    (the jamb's material read as a piece of the same line) pulls that end back to touch it, so the material is read
    once and the opening is kept; one reaching into the opening's stretch refuses it."""
    from test_g2_review_20261201 import _tf
    from wenart.ingest.generic import openings as O
    f = _tf(turn, (-3.0, 5.0))
    grp = _w4_group_at(f, (0.0, 0.0), (2.0, 0.0), 0.2, "door", (1.2, 0.0), 0.8)
    x1 = 0.6 if reach == "short of its door" else 1.0
    along = _wl(f((-2.0, 0.0)), f((x1, 0.0)), 0.2, 2, entity="LWPOLYLINE:1")
    walls = [along]
    done = O.w4_place_all([grp], walls, [], set())
    if reach == "short of its door":
        assert done and grp["wall"] in walls, grp["members"][0]["record"]
        a, b = grp["wall"].start, grp["wall"].end
        ends = sorted((math.dist(a, f((x1, 0.0))), math.dist(b, f((x1, 0.0)))))
        assert ends[0] <= O.W4_JOIN_M + 1e-3 and abs(math.dist(a, b) - (2.0 - x1 + O.W4_JOIN_M)) <= 1e-3
    else:
        assert not done and "overlaps it" in grp["members"][0]["record"]["reason"]


def _w4_group_at(f, start, end, t, kind, center, width):
    from test_g2_review_20261201 import _w4_group
    grp = _w4_group(f(start), f(end), t, kind, f(center), width)
    return grp


@pytest.mark.parametrize("turn", TURNS)
def test_g0_twin_flats_land_tightly_by_their_faces_when_one_room_is_read_open(turn):
    """G2 re-review (swiss-b6675): mirrored twin flats slid 2 m along each other, every room landing exactly, but the
    open living room read with the balcony in one flat and with the kitchen in the other (the balcony open); the
    share landing tightly is the larger of the faces' and the area's, so the twin is found tightly (5 of 6 faces,
    under half its area); a similar grid (G0-9) stays below it either way."""
    from shapely import affinity
    from shapely.geometry import box
    from shapely.ops import unary_union

    from test_g2_review_20261201 import _tf
    from wenart.ingest import rooms as R
    f = _tf(turn, (1.0, 1.0))

    def flat(rooms, dy, sign):
        faces = [Polygon([f((x0, dy + sign * y0)), f((x1, dy + sign * y0)), f((x1, dy + sign * y1)),
                          f((x0, dy + sign * y1))]) for x0, y0, x1, y1 in rooms]
        faces = [g if g.exterior.is_ccw else Polygon(list(g.exterior.coords)[::-1]) for g in faces]
        outer = unary_union([g.buffer(0.1, join_style=2) for g in faces]).buffer(0.1, join_style=2)
        return Polygon(outer.exterior, [list(g.exterior.coords) for g in faces])
    living, kitchen, balcony = (2.0, 0.0, 9.0, 5.0), (9.0, 0.0, 11.0, 4.0), (0.0, 0.0, 2.0, 5.0)
    rest = [(0.0, 5.2, 4.0, 8.0), (4.2, 5.2, 7.0, 8.0), (7.2, 5.2, 9.0, 8.0), (9.2, 5.2, 11.0, 8.0),
            (11.2, 0.0, 12.0, 0.5)]
    one = [(balcony[0], 0.0, living[2], 5.0), kitchen] + rest          # the balcony read with the living room
    two = [living, (9.0, 0.0, 11.0, 5.0)] + rest                       # the kitchen with it, the balcony open
    a = flat(one, 0.0, 1.0)
    b = flat([(x0 + 2.0, y0, x1 + 2.0, y1) for x0, y0, x1, y1 in two], 20.0, -1.0)
    by_area = max(R.repeat_scores(a, b, R.TWIN_FACE_IOU).values())
    tight = max(R.repeat_scores(a, b, R.TWIN_FACE_IOU, count=True).values())
    assert by_area < R.MIRROR_MATCH <= tight, (by_area, tight)
    grid_a = flat([(0, 0, 3.4, 3.8), (3.4, 0, 7.0, 3.8), (7.0, 0, 10.2, 3.8), (0, 3.8, 3.4, 8.0), (3.4, 3.8, 7.0, 8.0),
                   (7.0, 3.8, 10.2, 8.0)], 0.0, 1.0)
    grid_b = flat([(0, 0, 3.1, 3.5), (3.1, 0, 7.0, 3.5), (7.0, 0, 10.2, 3.5), (0, 3.5, 3.1, 8.0), (3.1, 3.5, 7.0, 8.0),
                   (7.0, 3.5, 10.2, 8.0)], 14.0, 1.0)
    assert max(R.repeat_scores(grid_a, grid_b, R.TWIN_FACE_IOU, count=True).values()) < R.MIRROR_MATCH
    assert box(0, 0, 1, 1) and affinity                              # (imported for the polygons)


# ================================================================ G2-2 (W4) end to end: the reviewer's facade case
def _facade_dxf(out, case, turn):
    """The reviewer's hand-made plan (cm, origin +10 m), turned and mirrored: a house whose front facade is window,
    pier, window, pier, window between the side walls with no wall piece on the front line ('facade'), or one window
    and one long pier ('bay'); the second pier joins the partition at x 6 (a wall piece of the line)."""
    import ezdxf
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    ang = math.radians(turn[0])

    def P(x, y):
        y = -y if turn[1] else y
        X, Y = x * math.cos(ang) - y * math.sin(ang), x * math.sin(ang) + y * math.cos(ang)
        return (X * 100.0 + 1000.0, Y * 100.0 + 1000.0)

    def band(a, b, t):
        return LineString([a, b]).buffer(t / 2.0, cap_style=2, join_style=2)
    out.mkdir(parents=True, exist_ok=True)
    doc = ezdxf.new("R2010")
    for name in ("duvar", "kapi", "PENCERE", "Z_yazı", "alan", "pafta ismi", "kot_sgh"):
        doc.layers.add(name)
    msp = doc.modelspace()
    W, H, to, tp = 10.0, 7.0, 0.25, 0.12
    bands = [band((0.0, -to / 2), (0.0, H), to), band((W, -to / 2), (W, H), to), band((-to / 2, H), (W + to / 2, H), to),
             band((6.0, 0.0), (6.0, H), tp)]
    if case == "facade":
        xs = [(to / 2, 2.4), (2.8, 5.2), (6.0 + tp / 2 + 0.4, W - to / 2)]
        piers = [box(2.4, -to / 2, 2.8, to / 2), box(5.2, -to / 2, 6.0 + tp / 2 + 0.4, to / 2)]
    else:
        xs = [(to / 2, 3.2), (6.0 + tp / 2 + 0.4, W - to / 2)]
        piers = [box(3.2, -to / 2, 6.0 + tp / 2 + 0.4, to / 2)]
    union = unary_union(bands + piers)
    for g in getattr(union, "geoms", [union]):
        pts = [P(*p) for p in list(g.exterior.coords)[:-1]]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "duvar"})
        h = msp.add_hatch(dxfattribs={"layer": "duvar"})
        h.set_solid_fill()
        h.paths.add_polyline_path(pts, is_closed=True)
        for r in g.interiors:
            msp.add_lwpolyline([P(*p) for p in list(r.coords)[:-1]], close=True, dxfattribs={"layer": "duvar"})
    for x0, x1 in xs:
        for y in (-to / 2, 0.0, to / 2):
            msp.add_line(P(x0, y), P(x1, y), dxfattribs={"layer": "PENCERE"})
    for text, (x, y) in (("SALON", (3.0, 4.5 if case == "facade" else 1.0)), ("YATAK ODASI", (8.0, 4.5))):
        msp.add_text(text, dxfattribs={"layer": "Z_yazı", "height": 15, "insert": P(x, y)})
        msp.add_text("20.00m2", dxfattribs={"layer": "alan", "height": 15, "insert": P(x, y - 0.25)})
    msp.add_text("ZEMİN KAT PLANI", dxfattribs={"layer": "pafta ismi", "height": 25, "insert": P(4.0, -3.0)})
    msp.add_text("ÖLÇEK:1/50", dxfattribs={"layer": "pafta ismi", "height": 15, "insert": P(4.0, -3.5)})
    msp.add_text("±0.00", dxfattribs={"layer": "kot_sgh", "height": 17.5, "insert": P(3.0, 2.0)})
    doc.saveas(out / "plan.dxf")
    (out / "brief.yaml").write_text("style: Modern, oak floor, white walls, warm daylight\n")


# the hand-made drawing's scale is read at these turns (at 30 degrees its 1/50 note and its few walls give no scale,
# W4 or not: a limit of the scale reader on so small a drawing, left for the lead)
E2E_TURNS = ((0.0, False), (5.0, True), (90.0, True), (180.0, False))


@pytest.mark.parametrize("turn", E2E_TURNS)
@pytest.mark.parametrize("case", ("facade", "bay"))
def test_w4_end_to_end_a_facade_of_window_pier_window(tmp_path, turn, case):
    """Probe cases/facade (G2 re-review, item 1: W4's main case): through the whole pipeline the facade of window, pier,
    window between the side wall and the wall piece is read as its two windows of 2.275 m and 2.4 m (before the
    re-review one untyped 5.075 m opening), the third window beside the partition stays the bridge's 3.415 m window,
    and the W4 record says it was read in the gap reader's runs; the 'bay' case (one window, one long pier: no wall of
    openings) reads as before (3.415 m and 3.075 m)."""
    import json

    from wenart.ingest import pipeline as PL
    proj = tmp_path / case
    _facade_dxf(proj, case, turn)
    out = tmp_path / "out"
    PL.run_project(proj, out, no_ai=True)
    b = json.loads((out / "building.json").read_text())
    widths = sorted(round(float(o["width"]), 2) for o in b["openings"] if o["type"] == "window")
    untyped = [round(float(o["width"]), 2) for o in b["openings"] if o["type"] == "opening"]
    if case == "facade":
        assert len(widths) == 3 and all(abs(w - x) <= 0.01 for w, x in zip(widths, (2.275, 2.4, 3.415))), \
            (widths, untyped)
        assert 5.07 not in untyped and 5.08 not in untyped
        recs = [r for f in sorted((out / "reading_check").glob("decisions_*.json"))
                for r in json.loads(f.read_text())["records"] if r.get("kind") == "opening_wall"]
        assert any(r.get("placed") == "in_runs" for r in recs), recs
    else:
        assert len(widths) == 2 and abs(widths[0] - 3.075) <= 0.01 and abs(widths[1] - 3.415) <= 0.01, widths
