"""The bench's level alignment (3 Dec 2026, bench styles review F1): the exact move from the two drawing frames, the
line-shift votes up to the level's diagonal, the wall cross-correlation, every level's move offered to every level.
"""
from __future__ import annotations

import copy
import math

from wenart.datasets import bench as BE


def _level(turn: float = 0.0, w: float = 18.0, h: float = 11.0) -> dict:
    """A box with partitions, doors and windows, turned by ``turn`` degrees about the origin."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def T(p):
        return [round(c * p[0] - s * p[1], 4), round(s * p[0] + c * p[1], 4)]
    segs = [((0, 0), (w, 0), 0.3), ((w, 0), (w, h), 0.3), ((w, h), (0, h), 0.3), ((0, h), (0, 0), 0.3),
            ((5, 0), (5, h), 0.12), ((11, 0), (11, h), 0.12), ((11, 5), (w, 5), 0.12), ((0, 6), (5, 6), 0.1)]
    walls = [{"start": T(a), "end": T(b), "thickness": t} for a, b, t in segs]
    doors = [{"center": T(p), "width": 0.9} for p in ((5, 2), (11, 8), (14, 5), (2.5, 6))]
    windows = [{"center": T(p), "width": 1.4} for p in ((2.5, 0), (8, 0), (15, 0), (8, h), (w, 2.5), (0, 3))]
    return {"walls": walls, "doors": doors, "windows": windows, "rooms": []}


def test_turned_plan_missing_a_facade_far_away_is_aligned():
    """A turned plan whose reading misses one facade, its frame 5.6 m off (the old 5 m line-shift cap left it
    misaligned): the vote finds the move."""
    tl = _level(37.0)
    rl = copy.deepcopy(tl)
    rl["walls"] = [w for i, w in enumerate(rl["walls"]) if i != 3]           # the west facade not read
    move = (-0.555, -5.564)
    read = {"levels": [{"id": "L0"}], "per_level": {"L0": BE._shift_level(rl, move[0], move[1], 0.0)}}
    out, moves = BE.align({"levels": [{"id": "L0"}], "per_level": {"L0": tl}}, read)
    got = moves["L0"]["shift_m"]                 # the move undoes the reading's offset
    assert abs(got[0] + move[0]) <= 0.02 and abs(got[1] + move[1]) <= 0.02, got
    assert moves["L0"]["method"] == "vote"
    assert BE._matches(tl, out["per_level"]["L0"]) == BE._matches(tl, rl)


def test_a_level_takes_the_move_found_on_another_level(monkeypatch):
    """Two levels, the move found only on the second (its min corner is right, the first level misses the facade that
    sets its min corner): the first level takes it (was: only the first level's move went to the levels after it)."""
    monkeypatch.setattr(BE, "_line_shifts", lambda *a, **k: [])
    monkeypatch.setattr(BE, "_xcorr_shifts", lambda *a, **k: [])
    monkeypatch.setattr(BE, "_opening_shifts", lambda *a, **k: [])
    t0, t1 = _level(), _level()
    r0 = copy.deepcopy(t0)
    r0["walls"] = [w for i, w in enumerate(r0["walls"]) if i not in (0, 3)]  # south and west facades not read
    move = (2.37, -1.41)
    read = {"levels": [{"id": "L0"}, {"id": "L1"}],
            "per_level": {"L0": BE._shift_level(r0, *move, 0.0), "L1": BE._shift_level(copy.deepcopy(t1), *move, 0.0)}}
    truth = {"levels": [{"id": "L0"}, {"id": "L1"}], "per_level": {"L0": t0, "L1": t1}}
    out, moves = BE.align(truth, read)
    for lid in ("L0", "L1"):
        assert moves[lid]["shift_m"] == [round(-move[0], 3), round(-move[1], 3)], (lid, moves)


def _drawing_case(stack_off: float = 0.0):
    """A truth of two levels on one sheet (plan origins) and a reading whose page transforms place each level: the
    reader's origin is the min corner of its walls; ``stack_off`` misplaces the second level."""
    t0, t1 = _level(), _level()
    truth = {"levels": [{"id": "L0"}, {"id": "L1"}], "per_level": {"L0": t0, "L1": t1},
             "drawing": {"units_per_metre": 100.0, "plans": [{"origin_m": [10.0, 12.0], "levels": ["L0"]},
                                                              {"origin_m": [42.0, 12.0], "levels": ["L1"]}]}}
    ro = (-0.15, -0.15)                       # the reader's origin: the outer faces' min corner (truth frame)
    pages = []
    per = {}
    for lid, (ox, oy), extra in (("L0", (10.0, 12.0), 0.0), ("L1", (42.0, 12.0), stack_off)):
        # building = page_units * 0.01 + t, the reader's origin at truth (ro) [+ the misplacement]
        t = (-(ox + ro[0] + extra), -(oy + ro[1]))
        pages.append({"level_id": lid, "transform_to_building": [0.01, 0.0, t[0], 0.0, 0.01, t[1]]})
        # a read point = truth point - reader origin (- the misplacement)
        per[lid] = BE._shift_level(copy.deepcopy(truth["per_level"][lid]), ro[0] + extra, ro[1], 0.0)
    building = {"documents": [{"pages": pages}]}
    read = {"levels": [{"id": "L0"}, {"id": "L1"}], "per_level": per}
    return truth, read, building


def test_exact_move_from_the_drawing_frames():
    truth, read, building = _drawing_case()
    ex = BE.exact_moves(truth, building)
    assert ex["L0"] == (0.15, 0.15, 0.0) and ex["L1"] == (0.15, 0.15, 0.0)
    out, moves = BE.align(truth, read, building)
    for lid in ("L0", "L1"):
        assert BE._matches(truth["per_level"][lid], out["per_level"][lid]) == \
            BE._matches(truth["per_level"][lid], truth["per_level"][lid])
        assert moves[lid]["method"] == "exact" and "stacked_off_m" not in moves[lid]


def test_two_levels_that_disagree_blame_neither():
    """The reader places the second of two levels 0.8 m off the first: with two levels there is no move most levels
    share, so neither is listed as stacked off; both are 'levels disagree' (third review); each is compared in the
    reader's own frame."""
    truth, read, building = _drawing_case(stack_off=0.8)
    out, moves = BE.align(truth, read, building)
    assert out["frames"]["levels_disagree"] == ["L0", "L1"] and out["frames"]["reference_level"] is None
    assert all("stacked_off_m" not in m for m in moves.values())
    assert BE._matches(truth["per_level"]["L1"], out["per_level"]["L1"]) == \
        BE._matches(truth["per_level"]["L1"], truth["per_level"]["L1"])


def test_no_frames_no_exact_move_and_a_reading_on_the_frame_stays():
    truth, read, _b = _drawing_case()
    assert BE.exact_moves(truth, None) == {} and BE.exact_moves(dict(truth, drawing={}), _b) == {}
    on = {"levels": truth["levels"], "per_level": copy.deepcopy(truth["per_level"])}
    out, moves = BE.align(truth, on)
    assert moves == {}
