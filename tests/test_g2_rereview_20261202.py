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
