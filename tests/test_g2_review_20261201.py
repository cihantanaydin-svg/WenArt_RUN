"""G2 review (1 Dec 2026): the reviewer's probes of generality round G2 as tests, every one turned and mirrored (the
user's rule of 30 Nov, lesson UL600; UL610: look-alikes and the answer already present). Each probe's expected outcome
is the reviewer's, computed from the drawing, never from the code under test. Pure, CPU only.

- G2-0: a part across an entrance label, a void, outside steps or a label beside the strip between the facing sides is
  no wing and no twin; a twin across a common core lands on the flat face by face (shifted, mirrored or turned), up to
  12 m (a floor hall); a small part the other levels stack on stays a question, the largest part the main one.
- G2-2 (W4): a door's wall takes its band from the same line's wall beyond the jamb, a jamb along the axis or the cut
  through a material outline, never from a wall across the axis (b18033, b535, b2440); a swing's chord on an outline's
  face or just outside it stands against it; a pier drawn as an outline separates two spans of a facade line.
- G2-3 (W13/W14): only an X junction or an opening spans a gap (a wall ending at the line, a T, joins nothing); the
  facets of a curved wall stay apart; the grouped join gives the pairwise rescan's result, fast.
- G2-4 (W3): a passage is at least 0.6 m wide and never between two legs of one drawn entity; the door-size arc test
  reads its ratio as a share of the gap; an empty facade gap of a hall or stair gets no window, a lived-in room's
  does, and a level draws its windows only when they are at least half of its windows and empty gaps; a door tag on an
  upper storey makes no entrance door.
- G2-5: ``merged_into`` is the id kept; a coverer already merged holds nothing; an inferred window is named so.
"""
from __future__ import annotations

import math
import random
import time
from types import SimpleNamespace

import pytest

from test_g2_generality_20261201 import _Plan, _Sheet, _built, _mirrored_words, _rot, _st

TURNS = ((0.0, False), (30.0, True), (115.0, False), (250.0, True))


# ================================================================ G2-0
class _MSheet(_Sheet):
    """``_Sheet`` turned by ``ang_deg`` and mirrored across its local x axis when ``mirror``."""

    def __init__(self, ang_deg, mirror, origin):
        super().__init__(math.radians(ang_deg), origin)
        self.mirror = mirror

    def p(self, q):
        q = (q[0], -q[1]) if self.mirror else q
        return _rot(q, self.ang, self.origin)


HOUSE_WS, HOUSE_HS = [3.0, 4.6, 3.4], [3.6, 4.8]
HOUSE_W = sum(HOUSE_WS)
WORDS_B = ["GARAJ", "DEPO", "ATOLYE", "WC"]
FLAT_WS, FLAT_HS = [3.0, 4.8], [3.6, 5.0]


def _read(sh, stack=None):
    from wenart.ingest import rooms as R
    return R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs, stack=stack)


def _house_and_annex(turn, gap=6.0):
    sh = _MSheet(turn[0], turn[1], (5.0, -3.0))
    a = sh.flat(0.0, 0.0, HOUSE_WS, HOUSE_HS, 0.25, 0.1)
    b = sh.flat(HOUSE_W + 0.25 + gap, 0.0, [4.0, 2.0], [3.0], 0.25, 0.1, words=WORDS_B)
    return sh, a, b


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("lab", ("GİRİŞ", "ENTRANCE", "GALERİ", "BAHÇE", None, "MERDİVEN", "ASANSÖR HOLÜ"))
def test_g0_1_an_entrance_label_or_a_void_between_a_house_and_an_annex_is_no_core(turn, lab):
    """Probe G0-1: an annex 6 m beside the house with an entrance label (GİRİŞ, ENTRANCE), a void (GALERİ), a garden
    label or nothing in the strip between them is not built (another building); a stair or a lift lobby there is a
    common core and the annex a wing across it."""
    sh, a, b = _house_and_annex(turn)
    if lab:
        sh.label(lab, (HOUSE_W + 0.25 + 1.5, 2.0))
    res = _read(sh)
    assert len(_built(res, a)) == len(a)
    if lab in ("MERDİVEN", "ASANSÖR HOLÜ"):
        assert len(_built(res, b)) == len(b) and res.part_decisions[-1]["rule"] == "r1_wing_across_core"
    else:
        assert _built(res, b) == [] and res.part_decisions[-1]["rule"] == "r1_far", res.part_decisions
        assert len(res.unbuilt_parts) == 1 and res.unbuilt_parts[0]["question"]


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("where", ("beside_the_strip", "short_steps_in_the_strip", "a_flight_in_the_strip"))
def test_g0_2_outside_steps_are_no_core(turn, where):
    """Probe G0-2: steps up to the house's door drawn beside the strip between the house and the annex, or short
    outside steps (their longer side under 2 m) in it, make no core; a stair flight of a storey's length in the strip
    does."""
    sh, a, b = _house_and_annex(turn)
    x = HOUSE_W + 0.25
    if where == "beside_the_strip":
        sh.stairs.append(SimpleNamespace(center=sh.p((x + 1.0, 4.0)), type="stair"))
    elif where == "short_steps_in_the_strip":
        sh.stairs.append(SimpleNamespace(center=sh.p((x + 0.6, 1.5)), size=(1.2, 1.0), type="stair"))
    else:
        sh.stairs.append(SimpleNamespace(center=sh.p((x + 3.0, 1.5)), size=(1.2, 2.8), type="stair",
                                         details={"stair": {"flights": [{"start": sh.p((x + 3.0, 0.1)),
                                                                         "end": sh.p((x + 3.0, 2.9)), "lines": 10}]}}))
    res = _read(sh)
    assert len(_built(res, a)) == len(a)
    assert (len(_built(res, b)) == len(b)) == (where == "a_flight_in_the_strip"), res.part_decisions


def _one_of(res, a, b) -> bool:
    """Exactly one of two equal flats built whole (either may be the main part), nothing of the other."""
    ba, bb = len(_built(res, a)), len(_built(res, b))
    return (ba, bb) in ((len(a), 0), (0, len(b)))


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("lab", ("GİRİŞ", None))
def test_g0_3_a_first_floor_drawn_beside_the_ground_floor_is_not_a_twin(turn, lab):
    """Probes G0-3 and G0-3b: the first floor drawn 4 m beside the ground floor (the same outline, other rooms) is not
    built with the ground floor's entrance label between them, nor with nothing between."""
    sh = _MSheet(turn[0], turn[1], (0.0, 0.0))
    a = sh.flat(0.0, 0.0, HOUSE_WS, HOUSE_HS, 0.25, 0.1)
    b = sh.flat(HOUSE_W + 0.25 + 4.0, 0.0, [5.0, 3.0, 3.0], [4.2, 4.2], 0.25, 0.1,
                words=["YATAK ODASI", "BANYO", "ODA", "ODA", "YATAK ODASI", "BALKON"])
    if lab:
        sh.label(lab, (HOUSE_W + 0.25 + 1.2, 2.0))
    res = _read(sh)
    assert _one_of(res, a, b), res.part_decisions
    assert res.part_decisions[-1]["rule"] in ("r1_far_repeat", "r1_copy_beside")


@pytest.mark.parametrize("turn", TURNS)
def test_g0_3c_a_repeat_across_a_core_whose_rooms_do_not_land_is_not_a_twin(turn):
    """G2 review (a twin across a core matches face by face): the same outline 4 m beside the flat across a stair label
    but drawn as two large rooms (another floor's plan): its faces do not land on the flat's, it is not built and its
    question says so."""
    sh = _MSheet(turn[0], turn[1], (0.0, 0.0))
    a = sh.flat(0.0, 0.0, HOUSE_WS, HOUSE_HS, 0.25, 0.1)
    b = sh.flat(HOUSE_W + 0.25 + 4.0, 0.0, [5.5, 5.5], [8.4], 0.25, 0.1, words=["SALON", "YATAK ODASI"])
    sh.label("MERDİVEN", (HOUSE_W + 0.25 + 1.2, 2.0))
    res = _read(sh)
    assert _one_of(res, a, b), res.part_decisions
    assert res.part_decisions[-1]["rule"] in ("r1_far_repeat", "r1_copy_beside")
    assert "do not land on the neighbour's" in res.unbuilt_parts[0]["why"]


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("case", ("G0-4 mirror 2 m", "G0-6 mirror across MERDİVEN", "G0-7 copy across a stair",
                                  "G0-8 mirror across a 9 m KAT HOLÜ", "13 m KAT HOLÜ", "label beside the strip"))
def test_g0_4_to_8_twin_flats_across_a_core(turn, case):
    """Probes G0-4, G0-6, G0-7, G0-8: a mirrored repeat 2 m beside the flat, mirrored flats across a stair core
    labelled MERDİVEN, copied flats across a core with its stair drawn and mirrored flats across a 9 m floor hall (KAT
    HOLÜ) are twin flats of one floor; across a 13 m hall (past 12 m) or with the hall label beside the strip between
    their facing sides they are not."""
    sh = _MSheet(turn[0], turn[1], (2.0, 7.0))
    a = sh.flat(0.0, 0.0, FLAT_WS, FLAT_HS, 0.25, 0.1)
    W, H = sum(FLAT_WS), sum(FLAT_HS)
    gap = {"G0-4 mirror 2 m": 2.0, "G0-6 mirror across MERDİVEN": 3.0, "G0-7 copy across a stair": 3.0,
           "G0-8 mirror across a 9 m KAT HOLÜ": 9.0, "13 m KAT HOLÜ": 13.0, "label beside the strip": 5.0}[case]
    x1 = W + 0.25 + gap
    if case == "G0-7 copy across a stair":
        b = sh.flat(x1, 0.0, FLAT_WS, FLAT_HS, 0.25, 0.1)
        sh.stair((W + 0.25 + gap / 2, 4.0))
    else:
        b = sh.flat(x1, 0.0, list(reversed(FLAT_WS)), FLAT_HS, 0.25, 0.1, words=_mirrored_words(2, 2))
        if case == "G0-6 mirror across MERDİVEN":
            sh.label("MERDİVEN", (W + 0.25 + 1.5, 4.0))
        elif case in ("G0-8 mirror across a 9 m KAT HOLÜ", "13 m KAT HOLÜ"):
            sh.label("KAT HOLÜ", (W + 0.25 + gap / 2, 4.0))
        elif case == "label beside the strip":
            sh.label("KAT HOLÜ", (W + 0.25 + gap / 2, H + 3.0))
    res = _read(sh)
    expect = case not in ("13 m KAT HOLÜ", "label beside the strip")
    if expect:
        assert len(_built(res, a)) == len(a) and len(_built(res, b)) == len(b), (case, res.part_decisions)
        assert res.part_decisions[-1]["rule"] == "r1_twin_flat"
    else:
        assert _one_of(res, a, b), (case, res.part_decisions)


@pytest.mark.parametrize("turn", TURNS)
def test_g0_5_a_small_part_the_levels_stack_on_stays_a_question(turn):
    """Probe G0-5: the house and a detached garage 10 m away, the studio level only over the garage (a third of the
    house's area): the house stays the main part and is built, the garage is not and its question says the other levels
    stack on it."""
    sh = _MSheet(turn[0], turn[1], (0.0, 0.0))
    from shapely.geometry import Polygon
    a = sh.flat(0.0, 0.0, HOUSE_WS, HOUSE_HS, 0.25, 0.1)
    gx = HOUSE_W + 0.25 + 10.0
    b = sh.flat(gx, 0.0, [3.5, 2.5], [5.5], 0.25, 0.1, words=WORDS_B)
    stack = [Polygon([sh.p(q) for q in ((gx - 0.125, -0.125), (gx + 6.125, -0.125), (gx + 6.125, 5.625),
                                         (gx - 0.125, 5.625))])]
    res = _read(sh, stack=stack)
    assert len(_built(res, a)) == len(a) and _built(res, b) == []
    assert res.part_decisions[0]["rule"] == "r1_main_largest"
    assert len(res.unbuilt_parts) == 1 and "the other levels stack on it" in res.unbuilt_parts[0]["question"]
    assert res.part_decisions[-1]["features"]["stacked"]


# ================================================================ G2-2 (W4)
class P(_Plan):
    def __init__(self, ang=0.0, mirror=False, o=(0.0, 0.0)):
        self.ang, self.o, self.mirror = math.radians(ang), o, mirror
        self.walls, self.strokes, self.wall_strokes = [], [], []

    def local(self, q):
        d = (q[0] - self.o[0], q[1] - self.o[1])
        c, s = math.cos(-self.ang), math.sin(-self.ang)
        loc = (d[0] * c - d[1] * s, d[0] * s + d[1] * c)
        return (loc[0], -loc[1]) if self.mirror else loc


def _gaps(pl):
    from wenart.ingest.generic import openings as O
    walls, openings, log, _owned = O.gaps_and_openings(pl.walls, pl.strokes, "plan.dxf", 1,
                                                       wall_strokes=pl.wall_strokes)
    return walls, openings, [e for e in log if e.get("kind") == "opening_wall"]


def _w4_probe(name, pl):
    """The reviewer's W4 probes 1-7 (probe_w4.py, probe_w4b.py, probe_w4c.py) drawn into ``pl``; returns whether stubs
    are expected."""
    if name.startswith("W4-1"):                          # a frameless glass balustrade at a balcony's edge
        layer = "CAM" if name.endswith("CAM") else "A-GLAZ"
        L, D, t = 2.8, 1.4, 0.2
        pl.wall((-2.0, 0.0), (L + 2.0, 0.0), t)
        pl.wall((-t / 2, 0.0), (-t / 2, D + t / 2), t)
        pl.wall((L + t / 2, 0.0), (L + t / 2, D + t / 2), t)
        pl.line((0.0, D + 0.07), (L, D + 0.07), layer)
        pl.line((0.0, D + 0.13), (L, D + 0.13), layer)
        return False
    if name == "W4-2":                                   # a framed shower screen across a shower niche
        t = 0.1
        pl.wall((-1.5, 2.0), (2.5, 2.0), 0.2)
        pl.wall((-t / 2, 1.0), (-t / 2, 2.0), t)
        pl.wall((0.9 + t / 2, 1.0), (0.9 + t / 2, 2.0), t)
        pl.line((0.0, 1.0 - 0.025), (0.9, 1.0 - 0.025), "CAM")
        pl.line((0.0, 1.0 + 0.025), (0.9, 1.0 + 0.025), "CAM")
        return False
    if name == "W4-3":                                   # a wardrobe niche with two 0.6 m swing doors on layer 0
        t = 0.1
        pl.wall((-1.0, 3.0), (2.2, 3.0), 0.2)
        pl.wall((-t / 2, 2.4), (-t / 2, 3.0), t)
        pl.wall((1.2 + t / 2, 2.4), (1.2 + t / 2, 3.0), t)
        pl.door((0.0, 2.4), (0.6, 2.4), "0", side=-1.0)
        pl.door((1.2, 2.4), (0.6, 2.4), "0", side=-1.0)
        return False
    if name == "W4-4":                                   # a wardrobe between two columns, doors on layer 0
        pl.wall((-2.0, 3.0), (3.6, 3.0), 0.2)
        pl.box(-0.4, 2.3, 0.0, 2.9, "KOLON")
        pl.box(1.2, 2.3, 1.6, 2.9, "KOLON")
        pl.door((0.0, 2.3), (0.6, 2.3), "0", side=-1.0)
        pl.door((1.2, 2.3), (0.6, 2.3), "0", side=-1.0)
        return False
    if name == "W4-5":                                   # a window frame + glass between two pier outlines
        t = 0.25
        pl.wall((-3.0, 0.0), (-0.5, 0.0), t)
        pl.wall((2.3, 0.0), (5.0, 0.0), t)
        pl.wall((-3.0, 0.0), (-3.0, -4.0), t)
        pl.wall((5.0, 0.0), (5.0, -4.0), t)
        pl.wall((-3.0, -4.0), (5.0, -4.0), t)
        pl.box(-0.5, -t / 2, 0.0, t / 2, "DUVAR", material=True)
        pl.box(1.8, -t / 2, 2.3, t / 2, "DUVAR", material=True)
        pl.strokes.append(_st([pl.p(q) for q in ((0.0, -t / 2), (1.8, -t / 2), (1.8, t / 2), (0.0, t / 2))],
                              "PENCERE", closed=True))
        pl.line((0.0, 0.0), (1.8, 0.0), "PENCERE")
        return True
    if name.startswith("W4-6"):                          # a partition of two outlines holding a door
        off = {"W4-6 centre line": 0.0, "W4-6 1 cm inside the face": 0.05, "W4-6 on the face": 0.06,
               "W4-6 1 cm outside": 0.07}[name]
        t = 0.12
        pl.wall((-2.0, 0.0), (-2.0, 4.0), 0.2)
        pl.wall((3.0, 0.0), (3.0, 4.0), 0.2)
        pl.wall((-2.0, 0.0), (3.0, 0.0), 0.2)
        pl.wall((-2.0, 4.0), (3.0, 4.0), 0.2)
        pl.box(-1.9, 2.0 - t / 2, 0.0, 2.0 + t / 2, "DUVAR", material=True)
        pl.box(0.9, 2.0 - t / 2, 2.9, 2.0 + t / 2, "DUVAR", material=True)
        pl.door((0.0, 2.0 + off), (0.9, 2.0 + off), "A-DOOR", side=1.0)
        return True
    # W4-7: window A between two pier outlines, with or without window B beyond the middle pier, its far end free
    t = 0.25
    pl.wall((-3.0, 0.0), (-0.5, 0.0), t)
    pl.wall((-3.0, 0.0), (-3.0, -4.0), t)
    pl.wall((-3.0, -4.0), (5.0, -4.0), t)
    pl.wall((5.0, -4.0), (5.0, -1.0), t)
    pl.box(-0.5, -t / 2, 0.0, t / 2, "DUVAR", material=True)
    pl.box(1.8, -t / 2, 2.4, t / 2, "DUVAR", material=True)
    for y in (-t / 2, 0.0, t / 2):
        pl.line((0.0, y), (1.8, y), "PENCERE")
    if name.endswith("+ B"):
        for y in (-t / 2, 0.0, t / 2):
            pl.line((2.4, y), (4.4, y), "PENCERE")
    return True


W4_PROBES = ("W4-1 CAM", "W4-1 A-GLAZ", "W4-2", "W4-3", "W4-4", "W4-5", "W4-6 centre line", "W4-6 1 cm inside the face",
             "W4-6 on the face", "W4-6 1 cm outside", "W4-7 A", "W4-7 A + B")


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("name", W4_PROBES)
def test_w4_1_to_7_look_alikes_and_off_bench_walls_of_openings(turn, name):
    """Probes W4-1..W4-7: a glass balustrade, a shower screen and wardrobes get no stubs; a window between two pier
    outlines, a partition of two outlines holding a door (its chord on the centre line, on the face or 1 cm outside
    it: within the jamb tolerance) and window A between two pier outlines with window B beyond the middle pier (the
    pier separates the two spans) do, with their opening read."""
    pl = P(turn[0], turn[1], (3.0, 4.0))
    expect = _w4_probe(name, pl)
    walls, openings, w4 = _gaps(pl)
    made = [e for e in w4 if e["made"]]
    assert bool(made) == expect, (name, [e["note"] for e in w4])
    if expect:
        kind = "door" if name.startswith("W4-6") else "window"
        assert any(o.kind == kind and not o.virtual for o in openings), (name, [(o.kind, o.width) for o in openings])


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("split", (0.48, 0.70))
def test_w4_8_a_doors_wall_takes_the_band_of_its_own_line_never_a_piece_across_it(turn, split):
    """Probe W4-8 (b18033, b535, b2440): a door whose chord lies on the face of a partition that goes on past the left
    side wall, the side wall read in two pieces split 0.48 or 0.70 m from the partition (at a T): the wall made of
    openings lies on the partition's line with its thickness (y 2.00, 12 cm), never the side wall piece's length."""
    pl = P(turn[0], turn[1], (1.0, 1.0))
    tw, tp = 0.12, 0.12
    c_face = 2.0 - tp / 2
    y_split = 2.0 + tp / 2 - split
    pl.wall((-tw / 2, -1.0), (-tw / 2, y_split), tw)
    pl.wall((-tw / 2, y_split), (-tw / 2, 2.0 + tp / 2), tw)
    pl.wall((-3.0, y_split), (-tw, y_split), tw)
    pl.wall((0.9 + tw / 2, -1.0), (0.9 + tw / 2, 4.0), tw)
    pl.wall((-3.0, -1.0), (3.0, -1.0), 0.2)
    pl.wall((-tw, 2.0), (-3.0, 2.0), tp)
    pl.door((0.0, c_face), (0.9, c_face), "KAPI", side=-1.0)
    walls, openings, w4 = _gaps(pl)
    # made, or left because the gap reader reads the door already (the partition's end gap): never another band
    assert len(w4) == 1 and (w4[0]["made"] or "read already" in w4[0]["note"]), [e["note"] for e in w4]
    door = [o for o in openings if o.kind == "door" and not o.virtual]
    assert len(door) == 1 and abs(pl.local(door[0].center)[1] - 2.0) <= 0.01
    host = []
    for w in walls:
        a, b = pl.local(w.start), pl.local(w.end)
        if abs(a[1] - 2.0) <= 0.01 and abs(b[1] - 2.0) <= 0.01 and min(a[0], b[0]) <= 0.01 and max(a[0], b[0]) >= 0.89:
            host.append(w)
    assert len(host) == 1 and abs(host[0].thickness - tp) <= 0.005, [(pl.local(w.start), pl.local(w.end),
                                                                      w.thickness) for w in walls]


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("length", (0.35, 0.45, 0.58))
def test_w4_9_a_windows_band_is_never_the_length_of_a_wall_across_it(turn, length):
    """G2 review (b16820: window walls of openings 7-20 cm too thick): a window of three lines 20 cm apart between two
    short wall pieces across its axis (0.35-0.58 m long, within a band's range): its wall of openings takes the lines'
    spread, never the length of the pieces across it."""
    pl = P(turn[0], turn[1], (-2.0, 6.0))
    t_lines, tw, L, H = 0.20, 0.15, 1.8, 3.0
    pl.wall((-tw / 2, H + t_lines / 2 - length), (-tw / 2, H + t_lines / 2), tw)
    pl.wall((L + tw / 2, H + t_lines / 2 - length), (L + tw / 2, H + t_lines / 2), tw)
    pl.wall((-tw / 2, 0.0), (-tw / 2, H + t_lines / 2 - length), tw)
    pl.wall((L + tw / 2, 0.0), (L + tw / 2, H + t_lines / 2 - length), tw)
    pl.wall((-tw, 0.0), (L + tw, 0.0), tw)
    for y in (H - t_lines / 2, H, H + t_lines / 2):
        pl.line((0.0, y), (L, y), "PENCERE")
    walls, openings, w4 = _gaps(pl)
    made = [e for e in w4 if e["made"]]
    assert made, [e["note"] for e in w4]
    host = [w for w in walls if abs(pl.local(w.start)[1] - H) <= 0.02 and abs(pl.local(w.end)[1] - H) <= 0.02]
    assert host and all(abs(w.thickness - t_lines) <= 0.012 for w in host), [w.thickness for w in host]


# ================================================================ G2-3 (W13/W14)
def _wj_wall(a, b, t, k, layer="DUVAR"):
    from wenart import building as B
    from wenart.ingest.model import WallItem
    ev = B.evidence("plan.dxf", "vector", 0.95, page=1, entity=f"W:{k}")
    ev["layer"] = layer
    return WallItem(start=tuple(a), end=tuple(b), thickness=t, box=[], entity=f"W:{k}", evidence=ev)


def _tf(turn, origin=(7.0, -3.0)):
    ang = math.radians(turn[0])

    def f(q):
        q = (q[0], -q[1]) if turn[1] else q
        return _rot(q, ang, origin)
    return f


W13_PROBES = {
    "W13-1 two walls across a corridor, nothing between": ([((0, 0), (4, 0), 0.2), ((5.2, 0), (9, 0), 0.2)], 2),
    "W13-2 two walls across a corridor with T corridor walls": ([((0, 0), (4, 0), 0.2), ((5.2, 0), (9, 0), 0.2),
                                                                ((4.1, 0), (4.1, -5), 0.2), ((5.1, 0), (5.1, -5), 0.2)],
                                                               4),
    "W14-3 two pieces split at a crossing wall": ([((0, 0), (4, 0), 0.2), ((4.12, 0), (9, 0), 0.2),
                                                  ((4.06, -3), (4.06, 3), 0.12)], 2),
    # two walls of other thicknesses (never joined to each other) meeting the line from either side: an X in two
    # pieces, the pieces of the line one wall
    "W14-3b two pieces split where two walls meet the line from both sides": (
        [((0, 0), (4, 0), 0.2), ((4.12, 0), (9, 0), 0.2), ((4.06, -3), (4.06, 0.1), 0.12),
         ((4.06, -0.1), (4.06, 3), 0.16)], 3),
    "W14-4 two buildings' facades across a party joint": ([((0, 0), (10, 0), 0.25), ((10.45, 0), (20, 0), 0.25),
                                                          ((10.1, -8), (10.1, 0.125), 0.2),
                                                          ((10.35, -8), (10.35, 0.125), 0.2)], 4),
    "W14-5 a facade and a garden wall beyond the corner wall (a T)": ([((0, 0), (10, 0), 0.2), ((10.2, 0), (16, 0), 0.2),
                                                                      ((10.1, -8), (10.1, 0.1), 0.2)], 3),
}


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("name", sorted(W13_PROBES))
def test_w13_probes_only_an_x_junction_spans_a_gap(turn, name):
    """Probes W13-1, W13-2, W14-3..W14-5: two walls across an empty corridor or a corridor's T walls stay two; two
    pieces split at a crossing wall, or where two walls meet the line from both sides (an X in two pieces), are one; two
    facades across a party joint, and a facade and a garden wall beyond the corner wall (a wall ending at the line: a
    T), stay apart."""
    from wenart.ingest.generic import wall_join as WJ
    f = _tf(turn)
    spec, expect = W13_PROBES[name]
    walls = [_wj_wall(f(a), f(b), t, k) for k, (a, b, t) in enumerate(spec)]
    out = WJ.join_collinear(walls, [], [], "L0", None)
    assert len(out) == expect, (name, [(w.start, w.end) for w in out])


@pytest.mark.parametrize("turn", TURNS)
def test_w13_6_and_7_a_kink_and_a_curved_wall_stay_apart(turn):
    """Probes W13-6 and W13-7: two 6 m walls meeting with a 0.4 degree kink stay two; a curved wall drawn as 40 chords
    of 0.1 m on a 20 m radius stays 40 walls (its facets turn the same way at every joint)."""
    from wenart.ingest.generic import wall_join as WJ
    f = _tf(turn)
    ang = math.radians(0.4)
    kink = [_wj_wall(f((0, 0)), f((6, 0)), 0.2, 1),
            _wj_wall(f((6, 0)), f((6 + 6 * math.cos(ang), 6 * math.sin(ang))), 0.2, 2)]
    assert len(WJ.join_collinear(kink, [], [], "L0", None)) == 2
    R, n = 20.0, 40
    chords = []
    for i in range(n):
        t0, t1 = i * 0.1 / R, (i + 1) * 0.1 / R
        chords.append(_wj_wall(f((R * math.sin(t0), R - R * math.cos(t0))), f((R * math.sin(t1), R - R * math.cos(t1))),
                               0.2, i))
    assert len(WJ.join_collinear(chords, [], [], "L0", None)) == n
    straight = [_wj_wall(f((0.1 * i, 0.0)), f((0.1 * (i + 1), 0.0)), 0.2, i) for i in range(n)]
    out = WJ.join_collinear(straight, [], [], "L0", None)     # the same pieces on a straight line: one wall
    assert len(out) == 1 and abs(math.dist(out[0].start, out[0].end) - 4.0) <= 1e-3


def _naive_join(walls, openings):
    """The pairwise rescan the grouped join replaced (the round's first version with the review's rules): every pair
    in list order, all walls and openings as context, from the start after every join."""
    from wenart.ingest.generic import wall_join as WJ
    out = list(walls)
    arcs = {id(walls[k]) for k in WJ.arc_facets(walls)}
    changed = True
    while changed:
        changed = False
        for i in range(len(out)):
            for j in range(i + 1, len(out)):
                tr = WJ._turn(out[i], out[j])
                if (id(out[i]) in arcs or id(out[j]) in arcs) and tr is not None and abs(tr) >= WJ.ARC_TURN_DEG[0]:
                    continue
                how, _kept = WJ._pair(out[i], out[j], openings, out)
                if how is None:
                    continue
                new = WJ._joined(out[i], out[j], how)
                if id(out[i]) in arcs or id(out[j]) in arcs:
                    arcs.add(id(new))
                out[i] = new
                del out[j]
                changed = True
                break
            if changed:
                break
    return out


def _level_case(seed):
    """A level of walls on a grid of lines (turned, moved, mirrored): each line cut into pieces that touch, overlap,
    leave a gap holding an opening read on the line, a gap crossed by a wall of the other direction, an empty gap or a
    thickness step; some pieces on another layer; crossing walls of the other direction."""
    from wenart.ingest.model import OpeningItem
    rnd = random.Random(12000 + seed)
    f = _tf((rnd.uniform(0, 360), rnd.random() < 0.5), (rnd.uniform(-50, 50), rnd.uniform(-50, 50)))
    walls, openings, k = [], [], 0
    for line in range(rnd.randint(3, 6)):
        y = line * rnd.uniform(3.0, 5.0)
        x, t = 0.0, rnd.choice((0.12, 0.2, 0.25))
        for _piece in range(rnd.randint(2, 6)):
            L = rnd.uniform(0.8, 4.0)
            walls.append(_wj_wall(f((x, y)), f((x + L, y)), t, k, layer=rnd.choice(("DUVAR", "DUVAR", "BETON"))))
            k += 1
            x += L
            how = rnd.choice(("touch", "overlap", "opening", "crossing", "empty", "step"))
            if how == "overlap":
                x -= 0.05
            elif how == "opening":
                g = rnd.uniform(0.7, 1.6)
                openings.append(OpeningItem(kind=rnd.choice(("door", "window")), width=g, center=f((x + g / 2, y)),
                                            rotation_deg=0.0, box=[], entity=f"O:{k}", evidence={}))
                x += g
            elif how == "crossing":
                tc = rnd.choice((0.1, 0.15, 0.2))
                walls.append(_wj_wall(f((x + tc / 2, y - 2.0)), f((x + tc / 2, y + 2.0)), tc, k))
                k += 1
                x += tc
            elif how == "empty":
                x += rnd.uniform(0.7, 2.0)
            elif how == "step":
                t = round(t + rnd.choice((-0.05, 0.05, 0.02)), 3)
    return walls, openings


def _canon(walls):
    out = []
    for w in walls:
        a, b = sorted((tuple(round(v, 3) for v in w.start), tuple(round(v, 3) for v in w.end)))
        out.append((a, b, round(w.thickness, 3)))
    return sorted(out)


@pytest.mark.parametrize("seed", range(24))
def test_w13_8_the_grouped_join_gives_the_pairwise_rescans_result(seed):
    """G2 review (item 5: the rescan took 52 s for 2020 walls): on generated levels the grouped join (each line's
    pieces in one ordered pass, the context from a spatial index) gives the same walls as the pairwise rescan."""
    from wenart.ingest.generic import wall_join as WJ
    walls, openings = _level_case(seed)
    assert _canon(WJ.join_collinear(walls, openings, [], "L0", None)) == _canon(_naive_join(walls, openings))


def test_w13_8_the_grouped_join_is_fast():
    """G2 review (item 5): 619 touching grid pieces join into the 41 grid lines, and 2020 scattered walls with 24
    joins are done, each well within seconds (the rescan took 15 s and 52 s)."""
    from wenart.ingest.generic import wall_join as WJ
    walls, k = [], 0
    for row in range(30):
        for c in range(10):
            walls.append(_wj_wall((c * 3.0, row * 3.0), (c * 3.0 + 3.0, row * 3.0), 0.2, k))
            k += 1
    for col in range(11):
        for r in range(29):
            walls.append(_wj_wall((col * 3.0, r * 3.0), (col * 3.0, r * 3.0 + 3.0), 0.2, k))
            k += 1
    t0 = time.time()
    out = WJ.join_collinear(walls, [], [], "L0", None)
    assert len(out) == 41 and time.time() - t0 < 10.0
    rnd = random.Random(1)
    walls = []
    for k in range(1996):
        x, y = rnd.uniform(0, 200), rnd.uniform(0, 200)
        L = rnd.uniform(0.5, 4)
        walls.append(_wj_wall((x, y), (x + L, y) if k % 2 else (x, y + L), 0.2, k))
    for j in range(12):
        x = 300 + 10 * j
        walls += [_wj_wall((x + 2, 300.0), (x + 4, 300.0), 0.2, 5000 + 2 * j),
                  _wj_wall((x, 300.0), (x + 2, 300.0), 0.2, 5001 + 2 * j)]
    t0 = time.time()
    out = WJ.join_collinear(walls, [], [], "L0", None)
    assert time.time() - t0 < 10.0 and len(out) <= len(walls) - 12


# ================================================================ G2-4 (W3 a): passages
def _w3_case(turn, gap, extra=None, t=0.2, tc=0.15, same_entity=False):
    pl = P(turn[0], turn[1], (2.0, 3.0))
    a = 3.0
    b0 = a + tc + gap + tc
    pl.wall((-1.0, 0.0), (a, 0.0), t)
    pl.wall((b0, 0.0), (b0 + 3.0, 0.0), t)
    pl.wall((-1.0, -3.0), (-1.0, 3.0), 0.2)
    pl.wall((b0 + 3.0, -3.0), (b0 + 3.0, 3.0), 0.2)
    pl.wall((a + tc / 2, -3.0), (a + tc / 2, 3.0), tc)
    pl.wall((b0 - tc / 2, -3.0), (b0 - tc / 2, 3.0), tc)
    if same_entity:                                      # two legs of one drawn outline (a hatch's boundary) ...
        pl.walls[-1].entity = pl.walls[-2].entity = "HATCH:7F"
        # ... joined on one side of the gap (G2 re-review: the U is read by geometry, not by the entity)
        pl.wall((a + tc, 2.0), (b0 - tc, 2.0), tc)
        pl.walls[-1].entity = "HATCH:7F"
    if extra:
        extra(pl, a + tc, b0 - tc, t)
    from wenart.ingest.generic import openings as O
    walls, openings, log, _owned = O.gaps_and_openings(pl.walls, pl.strokes, "plan.dxf", 1,
                                                       wall_strokes=pl.wall_strokes)
    return [o for o in openings if not o.virtual], [e for e in log if e.get("kind") == "corridor"]


def _leaf_only(layer):
    def f(pl, lo, hi, t):
        w = hi - lo
        pl.strokes.append(_st([pl.p(q) for q in ((lo, t / 2), (lo + 0.04, t / 2), (lo + 0.04, t / 2 + w),
                                                  (lo, t / 2 + w))], layer, closed=True))
    return f


def _sliding(layer):
    def f(pl, lo, hi, t):
        mid = (lo + hi) / 2
        pl.strokes.append(_st([pl.p(q) for q in ((lo, -0.03), (mid + 0.05, -0.03), (mid + 0.05, 0.0), (lo, 0.0))],
                              layer, closed=True))
        pl.strokes.append(_st([pl.p(q) for q in ((mid - 0.05, 0.0), (hi, 0.0), (hi, 0.03), (mid - 0.05, 0.03))],
                              layer, closed=True))
    return f


W3A_PROBES = {"W3a-1 a 1.2 m corridor through the wall line": (1.2, None, False, True),
              "W3a-2 a 0.35 m slot between two crossing walls": (0.35, None, False, False),
              "W3a-2 a 0.53 m slot between two crossing walls": (0.53, None, False, False),
              "W3a-3 a door shown by its open leaf on layer 0": (0.9, _leaf_only("0"), False, False),
              "W3a-4 a door shown by its open leaf on a door layer": (0.9, _leaf_only("KAPI"), False, False),
              "W3a-5 sliding leaves on layer 0 in the band": (1.6, _sliding("0"), False, False),
              "b637 two crossing legs of one hatch, joined on one side": (1.2, None, True, False)}


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("name", sorted(W3A_PROBES))
def test_w3a_a_passage_is_walkable_and_between_two_walls(turn, name):
    """Probes W3a-1..W3a-5 and b637: an empty 1.2 m gap between two crossing walls is a passage; a 0.35 or 0.53 m slot
    (narrower than 0.6 m), a door shown by its open leaf (layer 0 or a door layer), sliding leaves in the band, and two
    crossing pieces joined on one side of the gap (two legs of one hatch's outline) are not."""
    gap, extra, same, expect = W3A_PROBES[name]
    _ops, corridor = _w3_case(turn, gap, extra, same_entity=same)
    assert bool(corridor) == expect, (name, corridor)


def test_w3a_the_door_size_arc_test_reads_its_ratio_as_a_share_of_the_gap():
    """G2 review (``DOOR_LIKE_RADIUS[0]`` used as metres): in a 2.4 m gap an arc of 0.45 m (under 0.4 of the gap) is
    no door symbol of the gap, an arc of 1.0 m (a door narrower than the gap) is; in a 0.9 m gap an arc of 0.45 m is."""
    from wenart.ingest.generic import openings as O
    from wenart.ingest.model import WallItem
    w = WallItem(start=(0.0, 0.0), end=(1.0, 0.0), thickness=0.2, box=[], entity="W:1", evidence={})

    def has(gap, r):
        p = O.Piece(0, "h", 0.0, 0.2, -2.0, 0.0, w)
        q = O.Piece(1, "h", 0.0, 0.2, gap, gap + 2.0, w)
        pts = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(0, 91, 5)]
        st = _st(pts, "0", kind="curve", arc={"center": (0.0, 0.0), "radius": r})
        return O._gap_symbols(p, q, O.StrokeIndex([st], 0.0))
    assert not has(2.4, 0.45) and has(2.4, 1.0) and has(0.9, 0.45)


# ================================================================ G2-4 (W3 b): empty facade gaps
def _facade(monkeypatch, room, drawn, gaps, label=None):
    from wenart.blender import site as S
    from wenart.levels import model as M
    sides = {"outside": [True, False], "normal": (0.0, 1.0), "centre": (0.0, 0.0), "half_t": 0.1,
             "rooms": [None, room]}
    monkeypatch.setattr(M, "opening_sides", lambda *a, **k: sides)
    monkeypatch.setattr(M, "room_floor_z", lambda *a, **k: 3.0)
    monkeypatch.setattr(M, "entrance_mark", lambda *a, **k: None)
    monkeypatch.setattr(S, "ground_z", lambda *a, **k: 0.0)
    ops = [{"id": f"o_L1_{k:03d}", "type": "opening", "level_id": "L1", "wall_id": f"w{k}", "center": [k * 3.0, 0.0],
            "width": 1.2, "evidence": [{"method": "derived", "note": "empty gap"}]} for k in range(gaps)]
    ops += [{"id": f"win_L1_{k:03d}", "type": "window", "level_id": "L1", "wall_id": f"v{k}",
             "center": [100.0 + k * 3, 0.0], "width": 1.2, "sill_height": 0.9, "height": 1.2,
             "evidence": [{"method": "vector", "entity": f"LINE:{k}"}]} for k in range(drawn)]
    b = {"openings": ops, "rooms": [room]}
    M.facade_gaps(b, [{"id": "L1"}], None, {}, [], {}, {"flush_max": 0.4})
    return [o["type"] for o in ops if o["id"].startswith("o_")]


@pytest.mark.parametrize("room", (("hall", "HOL"), ("stair", "MERDİVEN"), ("hall", None), ("bedroom", "YATAK ODASI"),
                                  ("kitchen", "MUTFAK"), ("living", "SALON"), ("other", "BÜRO"), ("other", None)))
def test_w3b_an_empty_facade_gap_gets_a_window_only_in_a_room_one_lives_in(monkeypatch, room):
    """G2 review (W3 b): on a level that draws its windows, an empty facade gap high over the ground stays an opening
    in a hall or a stair (HOL, MERDİVEN: a label is not enough) and in an unnamed face; a named bedroom's, kitchen's,
    living room's or office's gap is typed a window (a room one lives in is lit)."""
    rtype, label = room
    r = {"id": "r1", "level_id": "L1", "room_type": rtype, "label_raw": label, "label": label or "Oda"}
    got = _facade(monkeypatch, r, drawn=3, gaps=1)
    lived = label is not None and rtype in ("bedroom", "kitchen", "living", "other")
    assert got == (["window"] if lived else ["opening"]), (room, got)


@pytest.mark.parametrize("drawn,gaps", ((1, 1), (2, 2), (3, 1), (1, 2), (1, 4), (2, 5), (0, 2)))
def test_w3b_a_level_draws_its_windows_when_they_are_half_of_its_windows_and_empty_gaps(monkeypatch, drawn, gaps):
    """G2 review (W3 b, the ratio of drawn windows to empty facade gaps): an unnamed face's empty gaps stay openings
    only on a level whose drawn windows are at least half of them and its empty facade gaps together; one window among
    many empty gaps (or none) says the level does not draw its windows, and its gaps are typed windows."""
    r = {"id": "r1", "level_id": "L1", "room_type": "hall", "label_raw": None, "label": "Oda"}
    got = _facade(monkeypatch, r, drawn=drawn, gaps=gaps)
    draws = drawn > 0 and drawn >= 0.5 * (drawn + gaps)
    assert got == ["opening" if draws else "window"] * gaps, (drawn, gaps, got)


def _tag_building(elevation, order):
    from shapely.geometry import Polygon

    def rect(x0, y0, x1, y1):
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]

    def wall(wid, a, b, exterior=True):
        return {"id": wid, "level_id": "L1", "start": list(a), "end": list(b), "thickness": 0.2, "exterior": exterior}
    walls = [wall("s", (0, 0), (10, 0)), wall("e", (10, 0), (10, 6)), wall("n", (10, 6), (0, 6)),
             wall("w", (0, 6), (0, 0)), wall("m", (5, 0), (5, 6), exterior=False)]
    rooms = [{"id": "r_hol", "level_id": "L1", "label": "Kat Holü", "room_type": "hall",
              "polygon": rect(0.1, 0.1, 4.9, 5.9), "area_computed": round(Polygon(rect(0.1, 0.1, 4.9, 5.9)).area, 3)},
             {"id": "r_bed", "level_id": "L1", "label": "Yatak Odası", "room_type": "bedroom",
              "polygon": rect(5.1, 0.1, 9.9, 5.9), "area_computed": round(Polygon(rect(5.1, 0.1, 9.9, 5.9)).area, 3)}]
    ops = [{"id": "o_gap", "type": "opening", "level_id": "L1", "wall_id": "s", "center": [2.5, 0.0], "width": 0.9,
            "evidence": [{"method": "derived"}]}]
    return {"levels": [{"id": "L1", "label": "1. Kat", "order": order, "elevation": elevation}], "walls": walls,
            "rooms": rooms, "openings": ops, "furniture": [],
            "site": {"entrances": [], "ground": {"levels": [{"z": {"value": 0.0}}]}}, "level_inference": {}}


@pytest.mark.parametrize("elevation,order,door", ((3.0, 1, False), (0.0, 0, True), (0.3, 0, True)))
def test_w3b_a_door_tag_on_an_upper_storey_makes_no_entrance_door(elevation, order, door):
    """G2 review (b1167 L1: a facade gap left open 3.00 m over the ground became 'the building's entrance door' by its
    door tag): a doorless outer gap of a hall with a door tag is the entrance door only on a storey an entrance may be on
    (at grade); 3 m over the ground it stays a gap."""
    from wenart import building as B
    from wenart.ingest import core_rules as CR
    b = _tag_building(elevation, order)
    CR.fix_entrances(b, B.IdCounter().next, {}, {"L1": [{"text": "K:90/220", "x": 2.6, "y": 0.5}]})
    gap = b["openings"][0]
    assert (gap["type"] == "door") == door, gap


# ================================================================ G2-5
def _g25(kind):
    walls = [{"id": "w1", "level_id": "L0", "start": [0.0, 0.0], "end": [9.0, 0.0], "thickness": 0.2, "height": 2.7}]
    gap = {"id": "o_L0_001", "type": "opening", "level_id": "L0", "wall_id": "w1", "center": [3.0, 0.0], "width": 1.2,
           "evidence": [{"method": "derived", "confidence": 0.5}]}
    other = {"id": "o_L0_002", "level_id": "L0", "wall_id": "w1", "center": [3.8, 0.0], "width": 1.0}
    if kind == "merged_coverer":                         # a stronger gap already merged into another opening
        other.update(type="opening", evidence=[{"method": "derived", "confidence": 0.9}], merged_into="d_L0_009")
    else:                                                # a window the facade rule typed from a gap
        other.update(type="window", drawn_type="opening", evidence=[{"method": "derived", "confidence": 0.6}],
                     type_inferred={"method": "facade_gap", "reason": "a gap ... a window"})
    return {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}], "walls": walls,
            "openings": [gap, other], "rooms": []}


def test_g2_5_a_coverer_already_merged_holds_nothing_and_merged_into_is_an_id():
    """G2 review (item 10): a gap covered only by an opening already merged into another is free to become a door; a
    gap covered by a window the facade rule inferred is refused, its reason naming the window inferred (not drawn), its
    ``merged_into`` the kept id (a string the audit follows) and the overlap and reason in ``merged_detail``."""
    from wenart.audit import plan_vs_model as PM
    from wenart.blender import architect_actions as AA
    b = _g25("merged_coverer")
    ok, text = AA.act_gap_to_door(AA.Plan(b), "O2", {"by": "architect", "answer": "gap_to_door"}, "o_L0_001")
    assert ok and b["openings"][0]["type"] == "door", text
    b = _g25("inferred_window")
    ok, text = AA.act_gap_to_door(AA.Plan(b), "O2", {"by": "architect", "answer": "gap_to_door"}, "o_L0_001")
    gap = b["openings"][0]
    assert not ok and "the window inferred there" in text and "drawn window" not in text
    assert gap["merged_into"] == "o_L0_002" and gap["merged_detail"]["overlap_m"] > 0
    idx = {"o_L0_001": {"record": gap, "built": False}, "o_L0_002": {"record": b["openings"][1], "built": True}}
    assert PM.built_as("o_L0_001", idx) == "o_L0_002"


def test_g2_5_the_self_check_skips_a_pair_already_merged():
    """G2 review: the reading self-check's openings_overlap lists two openings covering one stretch, but not once one is
    merged into the other (the merge is logged)."""
    from wenart.reading_check import sense as SN
    b = _g25("inferred_window")
    assert len(SN.openings_overlap(b)) == 1
    b["openings"][0]["merged_into"] = "o_L0_002"
    assert SN.openings_overlap(b) == []


# ================================================================ G2-1
def test_g2_1_every_bench_total_uses_the_empty_kind_weight(tmp_path, monkeypatch):
    """G2 review (item 11): the bench's unaligned total and its total with the score's wall matching use the same
    empty-kind weight as the project total (``bench_total``): one false opening on a building with no openings in its
    truth costs each of them the same small share, never the old cliff."""
    from wenart.datasets import bench as BN
    from wenart.reading_check import score as SC

    def stats(read_openings):
        st = {k: {"truth": 10, "read": 10, "matched": 10, "f1": 1.0, "recall": 1.0, "precision": 1.0}
              for k in SC.WEIGHTS}
        st["openings"] = {"truth": 0, "read": read_openings, "matched": 0, "f1": 0.0, "recall": 0.0, "precision": 0.0}
        return st
    n = 60
    one = BN.bench_total(stats(1), n)
    assert 99.0 < one < 100.0 and BN.bench_total(stats(0), n) == 100.0
    calls = []
    real = BN.bench_total

    def spy(per_type, n_truth):
        calls.append(sorted(per_type))
        return real(per_type, n_truth)
    monkeypatch.setattr(BN, "bench_total", spy)
    import inspect
    src = inspect.getsource(BN.score_one)
    assert src.count("bench_total(") >= 3 and 'SC.match(truth, raw, b)["total"]' not in src
    assert 'res["total_gate"] = res["total"]' not in src


# ================================================================ W4 invariants (the coordinator's W4 side effects)
def _frame_read(pl, w4):
    from wenart.ingest.generic import openings as O
    return O.gaps_and_openings_frame(pl.walls, pl.strokes, "plan.dxf", 1, wall_strokes=pl.wall_strokes,
                                     opening_walls=w4)


def _key_w(w):
    return (tuple(w.start), tuple(w.end), round(float(w.thickness), 6))


def _key_o(o):
    return (o.kind, tuple(o.center), round(float(o.width), 6))


def _w4_invariant(pl):
    """W4 off against W4 on for one drawing: every wall read without W4 is read with it, unchanged; every opening read
    without W4 is read with it unchanged, or was taken over by a W4 opening (listed in its ``replaces``); every new
    opening is a W4 opening; with no W4 wall kept, everything is the same. Returns the W4 log."""
    w_off, o_off, _l, _ = _frame_read(pl, False)
    w_on, o_on, log, _ = _frame_read(pl, True)
    on_w = {_key_w(w) for w in w_on}
    assert all(_key_w(w) in on_w for w in w_off), "a wall read without W4 changed or went"
    replaced = {r for o in o_on for r in (o.evidence or {}).get("replaces") or []}
    on_o = {_key_o(o) for o in o_on}
    for o in o_off:
        assert _key_o(o) in on_o or str(o.entity) in replaced, ("an opening changed", o.kind, o.width, o.entity)
    off_o = {_key_o(o) for o in o_off}
    for o in o_on:
        assert _key_o(o) in off_o or (o.evidence or {}).get("opening_wall") == "w4_jamb_stubs", ("a new opening", o)
    w4 = [e for e in log if e.get("kind") == "opening_wall"]
    if not any(e["made"] for e in w4):
        assert [_key_w(w) for w in w_on] == [_key_w(w) for w in w_off]
        assert [_key_o(o) for o in o_on] == [_key_o(o) for o in o_off]
    off_w = {_key_w(x) for x in w_off}
    for w in w_on:
        if _key_w(w) not in off_w:
            assert (w.evidence or {}).get("rule") == "w4_jamb_stubs"
    return w4


@pytest.mark.parametrize("seed", range(64))
def test_w4_invariant_a_wall_of_openings_changes_nothing_but_its_own_span(seed):
    """Coordinator (b), on every generated W4 drawing (walls of openings, look-alikes, the answer already present):
    with W4 on, the walls and openings read without it stay exactly as they were (type, place, width); a span with no
    wall kept changes nothing; the only changes are the W4 walls and their openings (in place of an untyped gap or of an
    opening that read their very symbol on another wall)."""
    from test_g2_generality_20261201 import _w4_case, _w4_neg_case
    pl = _w4_case(seed)[0]
    _w4_invariant(pl)
    pl2 = _w4_neg_case(seed)[0]
    _w4_invariant(pl2)


def _line_goes_on(turn, kind):
    """A facade line read in pieces with its own window in a run gap (left), then a span between two pier outlines
    holding a window or a door (a wall of openings), then the facade going on (right): the stubs of the span once
    joined the pieces of the line and changed their gaps' openings."""
    pl = P(turn[0], turn[1], (4.0, -2.0))
    t = 0.25
    pl.wall((-7.0, 0.0), (-5.0, 0.0), t)
    pl.wall((-3.6, 0.0), (-1.0, 0.0), t)
    for y in (-t / 2, 0.0, t / 2):
        pl.line((-5.0, y), (-3.6, y), "PENCERE")          # a window read in the run gap between two pieces
    pl.box(-1.0, -t / 2, -0.5, t / 2, "DUVAR", material=True)
    pl.box(1.3, -t / 2, 1.8, t / 2, "DUVAR", material=True)
    if kind == "window":
        for y in (-t / 2, 0.0, t / 2):
            pl.line((-0.5, y), (1.3, y), "PENCERE")
    else:
        pl.door((-0.5, t / 2), (0.4, t / 2), "KAPI", side=1.0)
    pl.wall((1.8, 0.0), (6.0, 0.0), t)
    pl.wall((-7.0, 0.0), (-7.0, -5.0), t)
    pl.wall((6.0, 0.0), (6.0, -5.0), t)
    pl.wall((-7.0, -5.0), (6.0, -5.0), t)
    return pl


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("kind", ("window", "door"))
def test_w4_invariant_the_rest_of_the_line_keeps_its_openings(turn, kind):
    """Coordinator (b): a span between two pier outlines on a facade line whose other window is read in a run gap: the
    other window stays exactly as read without W4, whatever happens to the span."""
    pl = _line_goes_on(turn, kind)
    _w4_invariant(pl)
    _w, o_on, _l, _ = _frame_read(pl, True)
    left = [o for o in o_on if pl.local(o.center)[0] < -3.0]
    assert len(left) == 1 and left[0].kind == "window" and abs(left[0].width - 1.4) <= 0.02


@pytest.mark.parametrize("first", (True, False))
def test_w4_invariant_the_rule_tag_survives_the_join(first):
    """Coordinator (c): a wall made of openings joined by the level's last wall pass (W13) to a collinear wall of its
    line keeps its rule tag, whichever piece comes first."""
    from wenart import building as B
    from wenart.ingest.generic import wall_join as WJ
    from wenart.ingest.model import WallItem
    ev_w4 = B.evidence("plan.dxf", "vector", 0.7, page=1, entity="w4:W:1", rule="w4_jamb_stubs")
    ev_w4["layer"] = "DUVAR"
    w4 = WallItem(start=(2.0, 0.0), end=(3.5, 0.0), thickness=0.2, box=[], entity="w4:W:1", evidence=ev_w4)
    drawn = _wj_wall((0.0, 0.0), (2.0, 0.0), 0.2, 7)
    walls = [w4, drawn] if first else [drawn, w4]
    out = WJ.join_collinear(walls, [], [], "L0", None)
    assert len(out) == 1
    ev = out[0].evidence
    assert ev.get("opening_wall") == "w4_jamb_stubs" or ev.get("rule") == "w4_jamb_stubs"
    assert "w4_jamb_stubs" in (ev.get("joined_rules") or [ev.get("rule")])


def _room_walls():
    from test_g2_generality_20261201 import _wall
    return [_wall((0, 0), (6, 0), 0.2, 1), _wall((6, 0), (6, 4), 0.2, 2), _wall((6, 4), (0, 4), 0.2, 3),
            _wall((0, 4), (0, 0), 0.2, 4), _wall((3, 0), (3, 1.5), 0.1, 5)]


def _w4_group(start, end, t, op_kind, op_center, op_width):
    from wenart import building as B
    from wenart.ingest.model import OpeningItem, WallItem
    ev = B.evidence("plan.dxf", "vector", 0.7, page=1, entity="w4:W:5", rule="w4_jamb_stubs")
    wall = WallItem(start=start, end=end, thickness=t, box=[], entity="w4:W:5", evidence=ev)
    op = OpeningItem(kind=op_kind, width=op_width, center=op_center, rotation_deg=0.0, box=[], entity="ARC:9",
                     evidence={"entity": "ARC:9,LINE:9", "opening_wall": "w4_jamb_stubs"})
    rec = {"kind": "opening_wall", "rule": "w4_jamb_stubs", "features": {}}
    entry = {"kind": "opening_wall", "made": True, "note": "stubs made"}
    return {"wall": wall, "openings": [op], "ids": ["ARC:9", "LINE:9"],
            "members": [{"gap": None, "ids": ["ARC:9", "LINE:9"], "entry": entry, "record": rec, "kind": op_kind}]}


def test_w4_invariant_added_after_the_ring_never_removes_and_records_its_faces():
    """Coordinator (a) and (c), the page step (``core.opening_walls_after``): a wall of openings put in after the outer
    ring's passes keeps every wall and opening the passes made; it is added only touching a building wall; the faces it
    splits are recorded; an untyped gap a wall read there holds between its jambs (a bridge's) is replaced by its
    opening and that wall stays; a typed opening there refuses it."""
    from types import SimpleNamespace

    from test_g2_generality_20261201 import _wall
    from wenart.ingest.generic import core as CO
    from wenart.ingest.model import OpeningItem
    ex = SimpleNamespace(notes=[])
    walls = _room_walls()
    grp = _w4_group((3.0, 1.5), (3.0, 4.0), 0.1, "door", (3.0, 2.3), 0.8)
    w2, o2, bw, bo, n = CO.opening_walls_after(ex, "p1", [grp], list(walls), [], list(walls), [], set())
    assert n == 1 and all(w in w2 for w in walls) and grp["wall"] in bw and len(o2) == 1
    rec = grp["members"][0]["record"]
    assert rec["features"]["faces_made"] == 2 and len(rec["faces"]) == 2
    assert any("closes or splits" in t for t in ex.notes)
    far = _w4_group((20.0, 1.5), (20.0, 4.0), 0.1, "door", (20.0, 2.3), 0.8)        # touching no building wall
    _w, _o, _b, _bo, n = CO.opening_walls_after(SimpleNamespace(notes=[]), "p1", [far], list(walls), [], list(walls),
                                                [], set())
    assert n == 0 and far["members"][0]["entry"]["made"] is False
    assert far["members"][0]["record"]["rule"] == "w4_refused"
    bridge = _wall((3.0, 1.5), (3.0, 4.0), 0.1, 9)
    gap = OpeningItem(kind="opening", width=0.9, center=(3.0, 2.3), rotation_deg=90.0, box=[], entity="gap:W:9",
                      evidence={"rule": "wide_gap"})
    grp2 = _w4_group((3.0, 1.5), (3.0, 4.0), 0.1, "door", (3.0, 2.3), 0.8)
    w2, o2, bw, bo, n = CO.opening_walls_after(SimpleNamespace(notes=[]), "p1", [grp2], walls + [bridge], [gap],
                                               walls + [bridge], [gap], set())
    assert n == 1 and bridge in w2 and grp2["wall"] not in w2 and [o.kind for o in o2] == ["door"]
    assert [o.kind for o in bo] == ["door"] and o2[0].evidence["replaces"] == ["gap:W:9"]
    typed = OpeningItem(kind="window", width=0.9, center=(3.0, 2.3), rotation_deg=90.0, box=[], entity="win:W:9",
                        evidence={})
    grp3 = _w4_group((3.0, 1.5), (3.0, 4.0), 0.1, "door", (3.0, 2.3), 0.8)
    w2, o2, bw, bo, n = CO.opening_walls_after(SimpleNamespace(notes=[]), "p1", [grp3], walls + [bridge], [typed],
                                               walls + [bridge], [typed], set())
    assert n == 0 and o2 == [typed] and grp3["members"][0]["record"]["rule"] == "w4_refused"


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("length", (0.3, 0.45))
def test_w4_invariant_a_wall_of_openings_never_swallows_its_jamb_walls(turn, length):
    """Coordinator (a), b2294: a window between two short returns read as walls across its axis (0.3-0.45 m, a bay's
    sides): the wall of openings touches each return (so the rooms close) but covers at most a sliver of it, so no later
    pass drops the drawn return as wall material read twice."""
    from wenart.ingest.generic import topology as TP
    pl = P(turn[0], turn[1], (-2.0, 6.0))
    t_lines, tw, L, H = 0.30, 0.2, 1.3, 3.0
    pl.wall((-tw / 2, H + t_lines / 2 - length), (-tw / 2, H + t_lines / 2), tw)          # the returns
    pl.wall((L + tw / 2, H + t_lines / 2 - length), (L + tw / 2, H + t_lines / 2), tw)
    pl.wall((-tw / 2, 0.0), (-tw / 2, H + t_lines / 2 - length), 0.12)       # the side walls the returns stand on
    pl.wall((L + tw / 2, 0.0), (L + tw / 2, H + t_lines / 2 - length), 0.12)
    pl.wall((-tw, 0.0), (L + tw, 0.0), 0.2)
    for y in (H - t_lines / 2, H, H + t_lines / 2):
        pl.line((0.0, y), (L, y), "PENCERE")
    walls, openings, w4 = _gaps(pl)
    made = [w for w in walls if (w.evidence or {}).get("rule") == "w4_jamb_stubs"]
    assert made and any(o.kind == "window" for o in openings), [e["note"] for e in w4]
    poly = TP.wall_polygon(made[0])
    for ret in pl.walls[:2]:
        rp = TP.wall_polygon(ret)
        share = poly.intersection(rp).area / rp.area
        assert 0.0 < share <= 0.2, share


def test_w4_invariant_the_labelled_rooms_built_never_fall():
    """Coordinator (a), b6316: a wall of openings that takes over an opening read on another wall (its very symbol)
    would remove that opening; when it closed a face (the gap it bridged), two labelled rooms run into one: the wall is
    taken out again and given up, the page as without it; the same wall with its symbol free is put in."""
    from types import SimpleNamespace

    from test_g2_generality_20261201 import _wall
    from wenart.ingest.generic import core as CO
    from wenart.ingest.model import OpeningItem
    # the partition at x = 3 has a gap from 1.6 to 2.0 m that only the door read on it closes
    walls = [_wall((0, 0), (6, 0), 0.2, 1), _wall((6, 0), (6, 3), 0.2, 2), _wall((6, 3), (0, 3), 0.2, 3),
             _wall((0, 3), (0, 0), 0.2, 4), _wall((3, 0), (3, 1.6), 0.1, 5), _wall((3, 2.0), (3, 3), 0.1, 6)]
    bridging = OpeningItem(kind="door", width=1.0, center=(3.0, 1.5), rotation_deg=90.0, box=[], entity="ARC:9",
                           evidence={"entity": "ARC:9,LINE:9"})
    anchors = [(1.5, 1.5), (3.8, 1.5)]
    grp = _w4_group((4.5, 0.0), (4.5, 3.0), 0.1, "door", (4.5, 1.5), 0.9)
    w2, o2, bw, bo, n = CO.opening_walls_after(SimpleNamespace(notes=[]), "p1", [grp], list(walls), [bridging],
                                               list(walls), [bridging], {"ARC:9", "LINE:9"}, anchors=anchors)
    assert n == 0 and o2 == [bridging] and bo == [bridging] and len(w2) == len(walls)
    assert grp["members"][0]["record"]["rule"] == "w4_refused"
    assert "closes a gap there" in grp["members"][0]["record"]["reason"]
    free = _w4_group((4.5, 0.0), (4.5, 3.0), 0.1, "door", (4.5, 1.5), 0.9)
    free["ids"] = free["members"][0]["ids"] = ["ARC:7", "LINE:7"]
    free["openings"][0].evidence["entity"] = "ARC:7,LINE:7"
    # (G2 re-review: the wall parts a room holding two labels, one each side; an unlabelled part smaller than the
    # drawing's smallest labelled room would be a sliver and is undone)
    w2, o2, bw, bo, n = CO.opening_walls_after(SimpleNamespace(notes=[]), "p1", [free], list(walls), [bridging],
                                               list(walls), [bridging], {"ARC:9", "LINE:9"},
                                               anchors=anchors + [(5.25, 1.5)])
    assert n == 1 and bridging in o2 and free["wall"] in w2


def test_w4_invariant_a_placement_that_merges_labelled_rooms_is_taken_out(monkeypatch):
    """Coordinator (a): whatever a placement does (here one that drops the opening closing a gap), when a room label
    leaves its face or two labelled faces become one, the wall of openings is taken out again: every list as before,
    its spans given up with the reason."""
    from types import SimpleNamespace

    from test_g2_generality_20261201 import _wall
    from wenart.ingest.generic import core as CO
    from wenart.ingest.generic import openings as O
    from wenart.ingest.model import OpeningItem
    walls = [_wall((0, 0), (6, 0), 0.2, 1), _wall((6, 0), (6, 3), 0.2, 2), _wall((6, 3), (0, 3), 0.2, 3),
             _wall((0, 3), (0, 0), 0.2, 4), _wall((3, 0), (3, 1.6), 0.1, 5), _wall((3, 2.0), (3, 3), 0.1, 6)]
    bridging = OpeningItem(kind="door", width=1.0, center=(3.0, 1.5), rotation_deg=90.0, box=[], entity="ARC:9",
                           evidence={"entity": "ARC:9,LINE:9"})
    real = O.w4_place_all

    def dropping(made, walls_, openings_, owned_, why_tail="", extra=(), **kw):
        done = real(made, walls_, openings_, owned_, why_tail, extra, **kw)
        for lst in (openings_,) + tuple(extra):
            lst[:] = [o for o in lst if o is not bridging]
        return done
    monkeypatch.setattr(O, "w4_place_all", dropping)
    grp = _w4_group((4.5, 0.0), (4.5, 3.0), 0.1, "door", (4.5, 1.5), 0.9)
    w2, o2, bw, bo, n = CO.opening_walls_after(SimpleNamespace(notes=[]), "p1", [grp], list(walls), [bridging],
                                               list(walls), [bridging], set(), anchors=[(1.5, 1.5), (3.8, 1.5)])
    assert n == 0 and o2 == [bridging] and bo == [bridging] and w2 == walls and bw == walls
    assert "labelled rooms built never fall" in grp["members"][0]["record"]["reason"]


@pytest.mark.parametrize("width,floor,expect", ((3.4, 0.15, "door"), (2.4, 0.6, "door"), (1.2, 0.15, "window"),
                                                (3.0, 3.0, "window")))
def test_w3b_a_garages_wide_gap_at_its_floor_is_its_door(monkeypatch, width, floor, expect):
    """G2 review (synthetic-17: once the window is kept for rooms one lives in, the garage's 3.4 m gap would stay an
    untyped opening): a garage's gap of 2 m or more in the outside wall at its floor, a few steps or less over the
    ground, is its vehicle door; a narrow garage gap and a gap 3 m up are typed as before (a window here: the level draws
    no window of its own)."""
    from wenart.blender import site as S
    from wenart.levels import model as M
    room = {"id": "r1", "level_id": "L0", "room_type": "garage", "label_raw": "GARAJ", "label": "Garaj"}
    sides = {"outside": [True, False], "normal": (0.0, 1.0), "centre": (0.0, 0.0), "half_t": 0.1,
             "rooms": [None, room]}
    monkeypatch.setattr(M, "opening_sides", lambda *a, **k: sides)
    monkeypatch.setattr(M, "room_floor_z", lambda *a, **k: floor)
    monkeypatch.setattr(M, "entrance_mark", lambda *a, **k: None)
    monkeypatch.setattr(S, "ground_z", lambda *a, **k: 0.0)
    gap = {"id": "o_L0_001", "type": "opening", "level_id": "L0", "wall_id": "w1", "center": [1.0, 0.0],
           "width": width, "evidence": [{"method": "derived", "rule": "wide_gap"}]}
    b = {"openings": [gap], "rooms": [room]}
    M.facade_gaps(b, [{"id": "L0"}], None, {}, [], {}, {"flush_max": 0.1})
    assert gap["type"] == expect, gap
    if expect == "door":
        assert "garage door" in gap["type_inferred"]["reason"] and gap["height"] == M.GARAGE_DOOR_HEIGHT_M


@pytest.mark.parametrize("offset,host_t,expect", ((0.27, 0.36, 0), (0.24, 0.2, 0), (0.15, 0.12, 0), (0.45, 0.2, 1),
                                                  (0.9, 0.2, 1), (0.27, None, 1)))
def test_w4_invariant_a_symbol_read_beside_its_line_is_never_read_twice(offset, host_t, expect):
    """Coordinator (c), b16820: the facade windows were read on the inner face's line 0.27 m inside; a wall of openings
    on the outer line would read each window a second time and double the facade (a sliver room behind it): a window
    of its kind read over its span on a wall whose band touches the wall of openings' own refuses it (G2 re-review:
    their half thicknesses and 5 cm, from the drawing, no fixed distance); one on a wall apart from it (0.45 m away
    behind a 0.2 m wall, 0.9 m away) does not, nor one read on no wall 0.27 m away (the wall of openings' own band
    alone)."""
    from types import SimpleNamespace

    from test_g2_generality_20261201 import _wall
    from wenart.ingest.generic import core as CO
    from wenart.ingest.model import OpeningItem
    walls = [_wall((0, 0), (6, 0), 0.2, 1), _wall((6, 0), (6, 4), 0.2, 2), _wall((6, 4), (4, 4), 0.2, 3),
             _wall((2, 4), (0, 4), 0.2, 5), _wall((0, 4), (0, 0), 0.2, 4)]       # the facade open from 2 to 4 m
    if host_t is not None:                               # the wall the window is read on, beside the facade line
        walls.append(_wall((1.5, 4.0 - offset), (4.5, 4.0 - offset), host_t, 6))
    read = OpeningItem(kind="window", width=1.0, center=(3.0, 4.0 - offset), rotation_deg=0.0, box=[], entity="LINE:3",
                       evidence={"entity": "LINE:3"})
    grp = _w4_group((2.0, 4.0), (4.0, 4.0), 0.2, "window", (3.0, 4.0), 1.0)
    grp["openings"][0].rotation_deg = 0.0
    w2, o2, bw, bo, n = CO.opening_walls_after(SimpleNamespace(notes=[]), "p1", [grp], list(walls), [read],
                                               list(walls), [read], set())
    if not expect:
        assert n == 0, grp["members"][0]["record"]
        assert "already" in grp["members"][0]["record"]["reason"] and o2 == [read]   # beside it, or on its stretch
    else:
        assert "beside its line already" not in (grp["members"][0]["record"].get("reason") or "")
