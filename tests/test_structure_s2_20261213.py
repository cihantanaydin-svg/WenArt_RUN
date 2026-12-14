"""Structure round S2 (13 Dec 2026): a wall drawn a little off the plan's axes is built on its drawn angle.

One test of every wall kind (``walls.angled_enough``: above ``ANGLED_DEG`` always, below ``ANGLED_MIN_OFF_DEG`` never,
between the two when an axis rectangle over the wall's length would drift past ``ANGLED_DRIFT_SHARE`` of its thickness);
collinear angled pieces of one drawn line are one wall (``walls.join_collinear_angled``); the openings reader reads such
a wall in its own frame (``openings.in_frame``, ``pieces_of``, ``angled_frames``) instead of snapping it to the axis.
Generated plans only, no project words.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import _real01_page as R  # noqa: E402

from wenart.ingest.generic import openings as O  # noqa: E402
from wenart.ingest.generic import walls as W  # noqa: E402
from wenart.ingest.model import WallItem  # noqa: E402


def _band(length, deg, t=0.2):
    a = math.radians(deg)
    ux, uy, nx, ny = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    return [(0, 0), (length * ux, length * uy), (length * ux + t * nx, length * uy + t * ny), (t * nx, t * ny)]


def _wall(a, b, t=0.2, entity="w"):
    return WallItem(start=a, end=b, thickness=t, box=[min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]),
                                                      max(a[1], b[1])], entity=entity, evidence={})


def _ang(w):
    d = math.degrees(math.atan2(w.end[1] - w.start[1], w.end[0] - w.start[0])) % 90.0
    return min(d, 90.0 - d)


def test_one_test_for_every_wall_kind():
    assert W.angled_enough(4.0, 0.5, 0.2)                    # above the plain limit: always
    assert not W.angled_enough(0.2, 40.0, 0.2)               # below the lower limit: never, however long
    assert W.angled_enough(2.2, 12.5, 0.2)                   # drifts 0.48 m over 12.5 m: more than half the thickness
    assert not W.angled_enough(2.2, 2.0, 0.2)                # drifts 0.08 m over 2 m: an axis rectangle holds it
    assert not W.angled_enough(0.6, 4.0, 0.2) and W.angled_enough(0.6, 12.0, 0.2)
    assert W.angled_enough(1.5, 6.0, 0.2) and not W.angled_enough(1.5, 6.0, 0.6)   # a thicker wall tolerates more


def test_a_face_pair_band_one_and_a_half_degrees_off_is_one_angled_wall():
    piece = W.angled_piece(_band(8.0, 1.5), 0.0)
    assert piece is not None and abs(piece["angle_deg"] - 1.5) < 0.01 and abs(math.dist(piece["start"], piece["end"]) - 8.0) < 1e-6
    assert W.angled_piece(_band(8.0, 0.0), 0.0) is None                   # an axis wall: unchanged
    assert W.angled_piece(_band(8.0, 0.3), 0.0) is None                   # under the lower limit
    assert W.angled_piece(_band(2.0, 1.5), 0.0) is None                   # drifts 0.05 m: an axis wall holds it
    assert W.angled_piece(_band(5.0, 16.0), 0.0) is not None              # the earlier rule (R35) is unchanged
    assert W.angled_piece(_band(8.0, 1.5), 1.5) is None                   # on the plan's own turned axes


def test_a_filled_band_keeps_its_behaviour():
    """``angled_bands`` and ``angled_piece`` decide by the same test: the same strip is angled in both or in neither."""
    for length, deg in ((8.0, 1.5), (2.0, 1.5), (8.0, 0.3), (6.0, 4.0), (12.0, 0.6)):
        poly = _band(length, deg)
        prim = W.WallPrim(kind="dxf_hatch", entity="h", stroke_ids=[], method="vector", confidence=0.9, polygons=[poly])
        by_band = bool(W.angled_bands([prim], 0.0))
        by_pair = W.angled_piece(poly, 0.0) is not None
        assert by_band == by_pair == W.angled_enough(deg, length, 0.2), (length, deg)


def test_collinear_angled_pieces_of_one_drawn_line_are_one_wall():
    a = _wall((0.0, 0.0), (4.0, 0.14), entity="A")
    b = _wall((4.0, 0.14), (8.0, 0.28), entity="B")                       # on the same line, touching
    c = _wall((8.03, 0.2808), (12.0, 0.42), entity="C")                   # 3 cm further on: a stub step
    d = _wall((0.0, 3.0), (6.0, 3.21), entity="D")                        # another line
    e = _wall((14.0, 0.49), (16.0, 0.56), entity="E")                     # 2 m of gap: no join
    out, joins = W.join_collinear_angled([(1, a), (2, b), (3, c), (4, d), (5, e)])
    assert joins == 2 and len(out) == 3
    big = [w for _k, w in out if "A" in w.entity][0]
    assert big.entity == "A,B,C" and big.start == (0.0, 0.0) and big.end == (12.0, 0.42)
    assert "S2" in big.evidence["note"]
    # a different thickness or a line 10 cm off is another wall
    thick = _wall((4.0, 0.14), (8.0, 0.28), t=0.4)
    off = _wall((4.0, 0.34), (8.0, 0.48))
    assert W.join_collinear_angled([(1, a), (2, thick)])[1] == 0 and W.join_collinear_angled([(1, a), (2, off)])[1] == 0


def test_the_openings_reader_gives_a_near_axis_angled_wall_its_own_frame():
    facade = _wall((0.0, 0.0), (12.5, 0.4))                               # 1.8 deg, 12.5 m: drifts 0.39 m
    axis = [_wall((0, 0), (0, 5)), _wall((12.5, 0.4), (12.5, 5)), _wall((0, 5), (12.5, 5))]
    short = _wall((6.0, 0.2), (6.0, 5.0), t=0.1)
    walls = [facade] + axis + [short]
    plan = O.dominant_angle(walls)
    assert O.at_angle(facade, plan) and not any(O.at_angle(w, plan) for w in axis + [short])
    pieces, others = O.pieces_of(walls, plan)
    assert others == [0] and len(pieces) == 4                              # the facade is no axis piece
    frames = O.angled_frames(walls, plan)
    assert len(frames) == 1 and abs(frames[0] - 1.83) < 0.05              # read at its own angle, not rounded to 2
    pieces2, others2 = O.pieces_of(walls, frames[0])
    assert [p.k for p in pieces2] == [0] and sorted(others2) == [1, 2, 3, 4]
    # a wall that an axis rectangle holds stays a piece of the plan's frame
    holdable = _wall((0.0, 0.0), (2.0, 0.07))
    assert O.angled_frames([holdable] + axis, 0.0) == [] and O.pieces_of([holdable] + axis, 0.0)[1] == []


def test_the_rule_off_gives_the_old_snap(monkeypatch):
    facade = _wall((0.0, 0.0), (12.5, 0.4))
    axis = [_wall((0, 0), (0, 5)), _wall((12.5, 0.4), (12.5, 5)), _wall((0, 5), (12.5, 5))]
    monkeypatch.setenv("WENART_RULES_OFF", "angled_wall")
    assert O.pieces_of([facade] + axis, 0.0)[1] == [] and O.angled_frames([facade] + axis, 0.0) == []


def _tilted_house(deg: float):
    """An 8 m x 5 m house, walls drawn as face lines (0.20 m), whose north wall is drawn ``deg`` off the axes; a 0.10 m
    partition with a door gap; two labelled rooms (generated)."""
    from wenart.ingest.generic.model import TextRun

    s = math.tan(math.radians(deg))

    def top(x):                                      # the inner face of the tilted wall
        return 5.0 - 0.2 + s * x

    def on(layer, strokes):
        for st in strokes:
            st.layer = layer
        return strokes
    faces = [R.stroke([(0, 0), (8, 0), (8, 5 + s * 8), (0, 5)], closed=True),
             R.stroke([(0.2, 0.2), (3.95, 0.2)]), R.stroke([(4.05, 0.2), (7.8, 0.2)]),
             R.stroke([(0.2, top(0.2)), (3.95, top(3.95))]), R.stroke([(4.05, top(4.05)), (7.8, top(7.8))]),
             R.stroke([(0.2, 0.2), (0.2, top(0.2))]), R.stroke([(7.8, 0.2), (7.8, top(7.8))]),
             R.stroke([(3.95, 0.2), (3.95, 1.0), (4.05, 1.0), (4.05, 0.2)]),
             R.stroke([(3.95, top(3.95)), (3.95, 1.9), (4.05, 1.9), (4.05, top(4.05))])]
    door = [R.arc((4.0, 1.0), 0.9, 90, 180, prefix="door")]
    strokes = on("W1", faces) + on("KAPI", door)
    runs = [TextRun(id="t1", text="SALON", box=(1.4, 2.4, 2.4, 2.6), height=0.2),
            TextRun(id="t2", text="YATAK ODASI", box=(5.2, 2.4, 6.8, 2.6), height=0.2)]
    return R.synthetic_page(strokes, runs)


def _read(page):
    prims = W.wall_primitives(page, 1.0)
    prims, _choice = W.face_pair_walls(page, 1.0, prims)
    mask = W.wall_mask(page, prims, 1.0)
    ids = {i for p in prims for i in p.stroke_ids}
    rest = [s for s in page.strokes if s.id not in ids]
    walls, info = W.walls_from_mask(mask, rest, "test.pdf", 1)
    return walls, info, rest


def test_a_facade_drawn_one_and_a_half_degrees_off_is_built_as_one_wall_on_its_angle():
    from shapely.geometry import Point

    from wenart.ingest.generic import topology as TP
    walls, info, rest = _read(_tilted_house(1.5))
    angled = [w for w in walls if 1.0 < _ang(w) < 2.0 and math.dist(w.start, w.end) > 1.0]
    assert info.get("angled_walls", 0) >= 1
    assert len(angled) == 1 and math.dist(angled[0].start, angled[0].end) > 7.5      # one wall, not axis stubs
    assert abs(_ang(angled[0]) - 1.5) < 0.1
    walls2, openings, _, _ = O.gaps_and_openings(walls, rest, "test.pdf", 1)
    angled2 = [w for w in walls2 if 1.0 < _ang(w) < 2.0 and math.dist(w.start, w.end) > 1.0]
    assert len(angled2) == 1 and abs(_ang(angled2[0]) - 1.5) < 0.1                   # kept through the openings reader
    assert [o.kind for o in openings] == ["door"] and abs(openings[0].center[0] - 4.0) < 0.2 and openings[0].center[1] < 2.0
    faces = TP.faces(walls2, openings)
    for anchor in ((1.9, 2.5), (6.0, 2.5)):
        assert sum(f.contains(Point(anchor)) for f in faces) == 1, anchor


def test_an_axis_facade_is_unchanged():
    walls, info, rest = _read(_tilted_house(0.0))
    assert info.get("angled_walls", 0) == 0
    assert all(_ang(w) < 1e-6 for w in walls)
    walls2, _openings, _, _ = O.gaps_and_openings(walls, rest, "test.pdf", 1)
    assert all(_ang(w) < 1e-6 for w in walls2)


def test_a_short_slightly_turned_wall_stays_on_the_axis():
    walls, info, _rest = _read(_tilted_house(0.3))                                   # 0.3 deg: under the lower limit
    assert info.get("angled_walls", 0) == 0


def test_the_angled_record_has_a_contract():
    from wenart.schema import contracts as C
    walls, _info, _rest = _read(_tilted_house(1.5))
    angled = [w for w in walls if 1.0 < _ang(w) < 2.0 and math.dist(w.start, w.end) > 1.0][0]
    rec = angled.evidence["angled"]
    assert rec["rule"] == "angled_wall" and 1.0 < rec["off_deg"] < 2.0 and rec["drift_m"] > 0.1
    assert C.check_evidence_entry(angled.evidence, "w") == []
    bad = dict(angled.evidence, angled={"off_deg": "x", "length_m": 1.0})
    problems = C.check_evidence_entry(bad, "w")
    assert any("off_deg" in p for p in problems) and any("drift_m" in p for p in problems) and any("rule" in p for p in problems)


def test_a_line_an_axis_rectangle_holds_is_kept_on_the_axis_and_logged():
    """3 m drawn 1.2 deg off drifts 0.063 m: under half its 0.2 m thickness; each of the two face pieces on it is short."""
    from wenart.ingest.generic.model import TextRun
    s = math.tan(math.radians(1.2))
    faces = [R.stroke([(0, 0), (3, 0), (3, 3 + 3 * s), (0, 3)], closed=True),
             R.stroke([(0.2, 0.2), (2.8, 0.2)]), R.stroke([(0.2, 2.8 + 0.2 * s), (2.8, 2.8 + 2.8 * s)]),
             R.stroke([(0.2, 0.2), (0.2, 2.8 + 0.2 * s)]), R.stroke([(2.8, 0.2), (2.8, 2.8 + 2.8 * s)])]
    for st in faces:
        st.layer = "W1"
    page = R.synthetic_page(faces, [TextRun(id="t1", text="SALON", box=(1.2, 1.4, 1.8, 1.6), height=0.2)])
    walls, info, _rest = _read(page)
    assert info.get("angled_walls", 0) == 0
    assert any("kept on the axis (S2)" in n for n in info["notes"])


def test_the_thresholds_match_defaults_yaml():
    import yaml
    from wenart.brief import DEFAULTS_PATH
    block = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["angled_walls"]
    assert block == {"angled_deg": W.ANGLED_DEG, "min_off_deg": W.ANGLED_MIN_OFF_DEG, "drift_share": W.ANGLED_DRIFT_SHARE,
                     "join_angle_deg": W.ANGLED_JOIN_ANGLE_DEG, "join_off_m": W.ANGLED_JOIN_OFF_M,
                     "join_gap_m": W.ANGLED_JOIN_GAP_M, "join_overlap_m": W.ANGLED_JOIN_OVERLAP_M, "small_bin_deg": O.ANGLED_SMALL_BIN_DEG,
                     "join_touch_m": W.ANGLED_JOIN_TOUCH_M, "line_gap_m": W.ANGLED_LINE_GAP_M,
                     "join_slack_m": W.ANGLED_JOIN_SLACK_M,
                     "recess_door_setback_m": O.RECESS_DOOR_SETBACK_M, "recess_door_slack_m": O.RECESS_DOOR_SLACK_M}
    assert W.ANGLED_LINE_GAP_M == O.GAP_MAX_M


def test_near_axis_walls_meet_face_to_face():
    facade = _wall((0.0, 5.0), (12.0, 5.42))                              # 2 deg off, 12 m
    touching = _wall((4.0, 0.0), (4.0, 4.9 + 4.0 * 0.035 + 0.03), t=0.1)   # already 3 cm into the facade's near face
    short = _wall((8.0, 0.0), (8.0, 5.0 + 8.0 * 0.035 - 0.1 - 0.03), t=0.1)   # 3 cm short of the face
    assert W.join_angled_ends([facade, touching, short], [facade], theta=0.0) == 1
    assert touching.end[1] == pytest.approx(4.9 + 4.0 * 0.035 + 0.03)         # unchanged
    face = lambda x: 5.0 + x * 0.035 - 0.1                                     # noqa: E731 - the facade's near face
    assert short.end[1] == pytest.approx(face(8.0) + W.ANGLED_JOIN_OVERLAP_M, abs=0.003)   # just inside the face, not the centre line
    # a 16 deg wall keeps the earlier rule: the end runs on to the centre line
    slanted = _wall((0.0, 5.0), (8.0, 7.3))
    post = _wall((4.0, 0.0), (4.0, 5.9), t=0.1)
    assert W.join_angled_ends([slanted, post], [slanted], theta=0.0) == 1 and abs(post.end[1] - 6.15) < 0.01


# ---------------------------------------------------------------------------------------------------- review pass 1
def _band_wall(a, b, t=0.2):
    return _wall(a, b, t)


def _corner_square_cover(walls, w1, w2):
    """The share of the square where the two walls' bands cross (the lines extended) that the walls' union covers."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    def line(w):
        dx, dy = w.end[0] - w.start[0], w.end[1] - w.start[1]
        n = math.hypot(dx, dy)
        return LineString([(w.start[0] - dx / n * 50, w.start[1] - dy / n * 50), (w.end[0] + dx / n * 50, w.end[1] + dy / n * 50)])
    a = line(w1).buffer(w1.thickness / 2.0, cap_style=2)
    b = line(w2).buffer(w2.thickness / 2.0, cap_style=2)
    sq = a.intersection(b)
    u = unary_union([LineString([w.start, w.end]).buffer(w.thickness / 2.0, cap_style=2) for w in walls])
    return u.intersection(sq).area / sq.area


def _l_corner():
    south = _wall((0.0, 0.0), (10.0, 0.35), entity="S")                  # 2 deg off, the longer wall
    east = _wall((10.15, 0.45), (10.05, -7.0), entity="E")               # 0.8 deg off, meets its end
    # each stops 5 cm short of the other's centre line
    return south, east


def test_an_l_corner_of_two_near_axis_walls_is_closed_by_the_longer_wall_running_through():
    south, east = _l_corner()
    south.end = (10.1, 0.3535)
    east.start = (10.145, 0.3)
    assert W.join_angled_ends([south, east], [south, east], theta=0.0) >= 1
    assert _corner_square_cover([south, east], south, east) > 0.98
    assert any(r["kind"].startswith("L corner") for w in (south, east) for r in w.evidence.get("run_on", []))
    # the longer wall went on past the other's centre line to its far face, the shorter one only to the near face
    assert south.end[0] > 10.15 and east.start[1] < 0.3 + 0.2


def test_a_t_junction_still_runs_on_only_to_the_face():
    facade = _wall((0.0, 5.0), (12.0, 5.42))
    stub = _wall((6.0, 0.0), (6.0, 5.0), t=0.1)                           # 21 cm short of the facade's centre line
    assert W.join_angled_ends([facade, stub], [facade], theta=0.0) == 1
    run = stub.evidence["run_on"][0]
    assert run["kind"].startswith("T junction") and run["onto"] == "w" and run["metres"] > 0.0
    assert stub.end[1] == pytest.approx(5.21 - 0.1 + W.ANGLED_JOIN_OVERLAP_M, abs=0.01)


def _windowed_house(deg, gap, xs, width=12.0):
    """A house whose north facade is drawn ``deg`` off the axes as face lines broken at window gaps (``gap`` wide, centred
    at ``xs``), three window lines across each gap on a window layer (generated)."""
    from wenart.ingest.generic.model import TextRun
    s = math.tan(math.radians(deg))
    top_in, top_out = (lambda x: 5.0 - 0.2 + s * x), (lambda x: 5.0 + s * x)
    faces = [R.stroke([(0, 0), (width, 0), (width, 5 + s * width)]), R.stroke([(0, 5), (0, 0)]),
             R.stroke([(0.2, 0.2), (width - 0.2, 0.2)]), R.stroke([(0.2, 0.2), (0.2, top_in(0.2))]),
             R.stroke([(width - 0.2, 0.2), (width - 0.2, top_in(width - 0.2))])]
    cuts = [0.0] + [v for x in xs for v in (x - gap / 2, x + gap / 2)] + [width]
    wins = []
    for i in range(0, len(cuts), 2):
        a, b = cuts[i], cuts[i + 1]
        faces.append(R.stroke([(a, top_out(a)), (b, top_out(b))]))
        ai, bi = max(a, 0.2), min(b, width - 0.2)
        faces.append(R.stroke([(ai, top_in(ai)), (bi, top_in(bi))]))
        if i > 0:
            faces.append(R.stroke([(a, top_in(a)), (a, top_out(a))]))
        if i + 1 < len(cuts) - 1:
            faces.append(R.stroke([(b, top_in(b)), (b, top_out(b))]))
    for x in xs:
        a, b = x - gap / 2, x + gap / 2
        for f in (0.0, 0.1, 0.2):
            wins.append(R.stroke([(a, top_in(a) + f), (b, top_in(b) + f)]))
    for st in faces:
        st.layer = "W1"
    for st in wins:
        st.layer = "WINDOW"
    return R.synthetic_page(faces + wins, [TextRun(id="t1", text="SALON", box=(3.4, 2.4, 4.4, 2.6), height=0.2)])


def _north(walls):
    return sorted((w for w in walls if min(w.start[1], w.end[1]) > 4.0 and math.dist(w.start, w.end) > 1.0),
                  key=lambda w: min(w.start[0], w.end[0]))


@pytest.mark.parametrize("deg,gap,xs", [(2.0, 1.0, [3.0, 6.5, 9.0]), (2.0, 1.0, [4.0, 8.0]), (1.5, 1.2, [4.0, 8.0])])
def test_a_facade_with_windows_is_decided_as_one_drawn_line(deg, gap, xs):
    """Every pier is shorter than the length an axis rectangle holds, the line as a whole is not: one angle for all of
    them and every window read."""
    walls, info, rest = _read(_windowed_house(deg, gap, xs))
    north = _north(walls)
    assert north and all(abs(_ang(w) - deg) < 0.1 for w in north), [(round(_ang(w), 2), round(math.dist(w.start, w.end), 2)) for w in north]
    walls2, openings, _, _ = O.gaps_and_openings(walls, rest, "t.pdf", 1)
    assert sorted(round(o.center[0], 1) for o in openings if o.kind == "window") == sorted(xs)
    assert all(abs(_ang(w) - deg) < 0.1 for w in _north(walls2))


def test_a_mixed_facade_keeps_its_windows_and_builds_every_piece_at_the_lines_angle():
    walls, info, rest = _read(_windowed_house(2.0, 0.6, [2.0, 6.0]))
    assert all(abs(_ang(w) - 2.0) < 0.1 for w in _north(walls))
    walls2, openings, _, _ = O.gaps_and_openings(walls, rest, "t.pdf", 1)
    assert len([o for o in openings if o.kind == "window"]) == 2


def test_a_short_slightly_turned_line_with_windows_stays_on_the_axis():
    walls, info, rest = _read(_windowed_house(0.4, 1.0, [4.0, 8.0]))
    assert info.get("angled_walls", 0) == 0 and all(_ang(w) < 1e-6 for w in walls)


def test_a_line_is_decided_on_its_drawn_span_through_a_window_gap():
    page = _windowed_house(2.0, 1.0, [3.0, 6.5, 9.0])
    prims = W.wall_primitives(page, 1.0)
    prims, _ = W.face_pair_walls(page, 1.0, prims)
    out, used, notes = W.angled_face_walls(prims, 0.0, "t.pdf", 1, None)
    north = [w for _k, w in out if min(w.start[1], w.end[1]) > 4.0]
    assert len(north) >= 2 and all(abs(_ang(w) - 2.0) < 0.1 for w in north)         # piers: gaps of a window stay gaps
    assert all(w.evidence["angled"]["length_m"] > 11.0 for w in north)              # but the decision is on the line
    assert notes == []
    short = _windowed_house(0.8, 1.0, [3.0], width=6.0)
    prims = W.wall_primitives(short, 1.0)
    prims, _ = W.face_pair_walls(short, 1.0, prims)
    out, used, notes = W.angled_face_walls(prims, 0.0, "t.pdf", 1, None)
    assert out == [] and any("kept on the axis" in n for n in notes)


def test_one_and_a_half_degrees_on_the_production_path():
    page = _tilted_house(1.5)
    prims = W.wall_primitives(page, 1.0)
    prims, _ = W.face_pair_walls(page, 1.0, prims)
    out, used, notes = W.angled_face_walls(prims, 0.0, "t.pdf", 1, None)
    assert len(out) == 1 and used and abs(_ang(out[0][1]) - 1.5) < 0.1 and abs(out[0][1].evidence["angled"]["off_deg"] - 1.5) < 0.1


def test_the_frame_of_a_bin_takes_every_wall_of_its_bin():
    long_ = _wall((0.0, 0.0), (14.0 * math.cos(math.radians(2.13)), 14.0 * math.sin(math.radians(2.13))))
    short = _wall((0.0, 10.0), (8.0 * math.cos(math.radians(2.37)), 10.0 + 8.0 * math.sin(math.radians(2.37))))
    axis = [_wall((0, 0), (0, 12)), _wall((14, 0), (14, 12)), _wall((0, 12), (14, 12)), _wall((3, 0), (3, 12)),
            _wall((6, 0), (6, 12))]
    walls = [long_, short] + axis
    plan = O.dominant_angle(walls)
    frames = O.angled_frames(walls, plan)
    assert len(frames) == 1
    covered = set()
    for f in [plan] + frames:
        covered |= {p.k for p in O.pieces_of(walls, f)[0]}
    assert covered == set(range(len(walls)))                                  # no wall falls into no frame
    on_frame = {p.k for p in O.pieces_of(walls, frames[0])[0]}
    assert on_frame == {0, 1}                                                 # both walls of the bin, none of the axis walls


def test_the_join_of_collinear_pieces_follows_the_switch_and_only_near_axis_walls(monkeypatch):
    a = _wall((0.0, 0.0), (4.0, 0.14), entity="A")
    b = _wall((4.0, 0.14), (8.0, 0.28), entity="B")
    assert W.join_collinear_angled([(1, a), (2, b)], 0.0)[1] == 1
    steep_a = _wall((0.0, 0.0), (4.0, 1.2), entity="A")                         # 16.7 deg
    steep_b = _wall((4.0, 1.2), (8.0, 2.4), entity="B")
    assert W.join_collinear_angled([(1, steep_a), (2, steep_b)], 0.0)[1] == 0
    gap = _wall((4.3, 0.1505), (8.0, 0.28), entity="G")                         # a 0.3 m gap: a window, stays a gap
    assert W.join_collinear_angled([(1, a), (2, gap)], 0.0)[1] == 0
    monkeypatch.setenv("WENART_RULES_OFF", "angled_wall")
    assert W.join_collinear_angled([(1, a), (2, b)], 0.0)[1] == 0


def test_a_filled_band_wall_carries_the_angled_record():
    t = 0.2
    prim = W.WallPrim(kind="dxf_hatch", entity="h", stroke_ids=[], method="vector", confidence=0.9, polygons=[_band(8.0, 1.5, t)])
    out = W.angled_band_walls([prim], 0.0, "t.pdf", 1, None)
    assert len(out) == 1 and out[0][1].evidence["angled"]["rule"] == "angled_wall"


def _gap_item(w, c, deg=0.0):
    from wenart.ingest.model import OpeningItem
    return OpeningItem(kind="opening", width=w, center=c, rotation_deg=deg, box=[0, 0, 1, 1], entity="g", evidence={},
                       type_raw="unclassified gap content")


def test_a_bare_gap_with_a_drawn_door_set_back_in_it_is_a_recess_mouth_not_an_opening():
    """real17's porch: the facade is one 1.9 deg line, its 2.1 m mouth a gap, the double door stands a metre behind it."""
    s = math.tan(math.radians(1.9))
    host = _wall((0.0, 5.0), (12.0, 5.0 + 12.0 * s))
    gap = _gap_item(2.1, (6.0, 5.0 + 6.0 * s), 1.9)
    walls = [host]
    why = O.recess_cut(gap, walls, 1.9, (), [((6.0, 4.0 + 6.0 * s), 1.5)])        # a door 1 m behind, in the span
    assert why and "set back" in why and len(walls) == 2 and walls[0].end[0] < 5.0 and walls[1].start[0] > 7.0
    # a door on the wall's own line, one outside the span, one as wide as the gap: the gap stays
    for doors in ([((6.0, 5.0 + 6.0 * s), 0.9)], [((9.5, 4.0 + 9.5 * s), 0.9)], [((6.0, 4.0 + 6.0 * s), 2.0)],
                  [((6.0, 3.0 + 6.0 * s), 0.9)]):
        walls = [_wall((0.0, 5.0), (12.0, 5.0 + 12.0 * s))]
        assert O.recess_cut(_gap_item(2.1, (6.0, 5.0 + 6.0 * s), 1.9), walls, 1.9, (), doors) is None and len(walls) == 1



def test_a_wide_gap_with_a_drawn_door_set_back_in_it_is_no_bridge():
    """The outer ring's wide-gap bridging leaves the mouth of a porch open: ``openings.door_behind_span``."""
    p0, p1 = (0.0, 0.0), (0.0, 2.1)
    assert O.door_behind_span(p0, p1, 0.2, [((-1.0, 1.0), 1.5)]) == ((-1.0, 1.0), 1.5)
    assert O.door_behind_span(p0, p1, 0.2, [((1.0, 1.0), 0.9)]) is not None             # behind on the other side too
    for door in (((0.0, 1.0), 0.9), ((-1.0, 3.0), 0.9), ((-3.0, 1.0), 0.9), ((-1.0, 1.0), 2.0)):
        assert O.door_behind_span(p0, p1, 0.2, [door]) is None                          # on the line, outside, far, as wide


# ---------------------------------------------------------------------------------------------------- review pass 2: the ring
def _ring_building(top_order=1, ring_label="Oda", furniture=(), openings=(), ring_pts=None):
    """Two storeys; the top one holds a bedroom and an L-shaped band round its north and east sides (a terrace the drawing
    closes with a parapet line), both read as 'Oda'."""
    bed = [(4, 4), (8, 4), (8, 12), (4, 12)]
    band = ring_pts or [(2, 2), (10, 2), (10, 14), (8.8, 14), (8.8, 4), (2, 4)]

    def room(i, lid, pts, typ="unknown", label="Oda"):
        return {"id": i, "level_id": lid, "label": label, "label_raw": None if label == "Oda" else label, "room_type": typ,
                "polygon": [list(p) for p in pts], "evidence": [{"file": "x.dwg", "method": "derived", "confidence": 1.0}]}
    rooms = [room("r_L1_bed", "L1", bed, "bedroom"), room("r_L1_band", "L1", band, "unknown", ring_label),
             room("r_L0_a", "L0", band), room("r_L0_b", "L0", bed, "bedroom")]
    return {"levels": [{"id": "L0", "order": 0}, {"id": "L1", "order": top_order}], "rooms": rooms, "walls": [],
            "openings": list(openings), "furniture": list(furniture), "level_inference": {}}


def test_an_unnamed_band_round_the_top_storeys_rooms_is_its_terrace():
    from wenart.ingest import open_ring as OR
    b = _ring_building()
    out = OR.apply(b)
    band = next(r for r in b["rooms"] if r["id"] == "r_L1_band")
    assert [o["room"] for o in out] == ["r_L1_band"] and band["room_type"] == "terrace"
    assert band["type_inferred"]["method"] == "open_ring" and band["room_type_drawn"] == "unknown"
    assert band["evidence"][-1]["method"] == "inferred" and b["level_inference"]["open_ring"] == out
    # the same shape on a storey with another storey above it is a floor of the house: left as read
    lower = next(r for r in b["rooms"] if r["id"] == "r_L0_a")
    assert lower["room_type"] == "unknown"


def test_the_terrace_keeps_the_bedrooms_wall_an_outside_wall_for_its_window():
    """A bedroom beside the band looks onto a terrace (a window there is on its own wall); read as an indoor room the
    band made the wall interior (the completion put the window on the band's outer wall)."""
    from wenart.ingest import completion as CP, open_ring as OR
    b = _ring_building()
    b["walls"] = [{"id": "w1", "level_id": "L1", "start": [4, 4], "end": [8, 4], "thickness": 0.2}]
    probe, own = (6, 3.0), "r_L1_bed"
    assert CP.Level(b, "L1").kind_at(probe, own) == "room"
    OR.apply(b)
    assert CP.Level(b, "L1").kind_at(probe, own) == "balcony"


@pytest.mark.parametrize("what", ["named", "typed", "furniture", "window", "wide", "lower"])
def test_a_band_is_left_alone_when_the_drawing_says_it_is_indoor(what):
    from wenart.ingest import open_ring as OR
    kw = {}
    if what == "named":
        kw["ring_label"] = "Koridor"
    if what == "typed":
        pass
    if what == "furniture":
        kw["furniture"] = [{"id": "f1", "level_id": "L1", "room_id": "r_L1_band", "type": "sofa"}]
    if what == "window":
        kw["openings"] = [{"id": "o1", "level_id": "L1", "type": "window", "center": [6.0, 2.0]}]    # in its outer edge
    if what == "wide":
        kw["ring_pts"] = [(0, 0), (11, 0), (11, 15), (7.0, 15), (7.0, 4), (0, 4)]                # a disc of 1.5 m fits
    if what == "lower":
        kw["top_order"] = -1                                                                        # L0 is the top storey
    b = _ring_building(**kw)
    if what == "typed":
        next(r for r in b["rooms"] if r["id"] == "r_L1_band")["room_type"] = "corridor"
    OR.apply(b)
    band = next(r for r in b["rooms"] if r["id"] == "r_L1_band")
    assert band["room_type"] in ("unknown", "corridor") and "type_inferred" not in band


def test_a_drawn_window_between_the_band_and_a_room_does_not_make_it_indoor():
    """The window of the bedroom onto the band is the bedroom's own; only a window in the band's outer edge is its facade."""
    from wenart.ingest import open_ring as OR
    b = _ring_building(openings=[{"id": "o1", "level_id": "L1", "type": "window", "center": [6.0, 4.0]}])
    assert [o["room"] for o in OR.apply(b)] == ["r_L1_band"]


def test_the_open_ring_rule_has_a_switch(monkeypatch):
    from wenart.ingest import open_ring as OR
    monkeypatch.setenv("WENART_RULES_OFF", "open_ring")
    b = _ring_building()
    assert OR.apply(b) == [] and b["level_inference"]["guarded"][0]["rule"] == "open_ring"


def test_the_open_ring_thresholds_match_defaults_yaml():
    import yaml
    from wenart.brief import DEFAULTS_PATH
    from wenart.ingest import open_ring as OR
    block = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["open_ring"]
    assert block == {"half_width_max_m": OR.HALF_WIDTH_MAX_M, "fill_max": OR.FILL_MAX, "wraps_min": OR.WRAPS_MIN,
                     "opening_near_m": OR.OPENING_NEAR_M, "wrap_share": OR.WRAP_SHARE,
                     "outer_share_min": OR.OUTER_SHARE_MIN, "outline_close_m": OR.OUTLINE_CLOSE_M,
                     "roof_cover_min": OR.ROOF_COVER_MIN, "roof_clear_m": block["roof_clear_m"],
                     "band_face_min": OR.BAND_FACE_MIN, "room_side_min_m": OR.ROOM_SIDE_MIN_M}
    from wenart.ingest import edge_guards as EG
    assert OR.ROOF_COVER_MIN == EG.ROOF_COVER_MIN and block["roof_clear_m"] == EG.ROOF_CLEAR_M


# ---------------------------------------------------------------------------------------------------- review pass 3
def _sq(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


_GABLE = {"type": "gable", "over_level_id": "L1", "outline": [(-1, -1), (15, -1), (15, 20), (-1, 20)],
          "planes": [{"points": [(-1, -1, 3.0), (15, -1, 3.0), (15, 9.5, 5.0), (-1, 9.5, 5.0)]},
                     {"points": [(-1, 20, 3.0), (15, 20, 3.0), (15, 9.5, 5.0), (-1, 9.5, 5.0)]}]}


def _roofed(roof=None, opening_over_band=False):
    b = _ring_building()
    b["levels"] = [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}]
    if roof is not None:
        b["roof"] = dict(roof)
        if opening_over_band:
            band = next(r for r in b["rooms"] if r["id"] == "r_L1_band")
            b["roof"]["openings"] = [{"id": "ro_1", "kind": "terrace", "room_id": band["id"], "polygon": band["polygon"]}]
    return b


def test_a_band_under_a_closed_roof_is_an_eaves_void_not_a_terrace():
    from wenart.ingest import open_ring as OR
    b = _roofed(_GABLE)
    out = OR.apply(b)
    band = next(r for r in b["rooms"] if r["id"] == "r_L1_band")
    assert band["room_type"] == "void" and out[0]["decision"] == "eaves_void" and out[0]["roof_cover"] >= OR.ROOF_COVER_MIN
    assert band["type_inferred"]["decision"] == "eaves_void" and "closed roof" in band["type_inferred"]["reason"]


@pytest.mark.parametrize("roof,opening", [(None, False), (_GABLE, True)])
def test_a_band_under_the_open_sky_is_a_terrace(roof, opening):
    """No roof at all, or a roof opening over the whole band: open air."""
    from wenart.ingest import open_ring as OR
    b = _roofed(roof, opening)
    out = OR.apply(b)
    assert out[0]["decision"] == "terrace" and next(r for r in b["rooms"] if r["id"] == "r_L1_band")["room_type"] == "terrace"


def test_the_walls_round_an_eaves_void_face_what_they_faced_without_a_room():
    from wenart.ingest import completion as CP, open_ring as OR
    b = _roofed(_GABLE)
    b["walls"] = [{"id": "w1", "level_id": "L1", "start": [4, 4], "end": [8, 4], "thickness": 0.2}]
    OR.apply(b)
    assert CP.Level(b, "L1").kind_at((6, 3.0), "r_L1_bed") != "room"          # not a room (and not a balcony)
    assert CP.Level(b, "L1").kind_at((6, 3.0), "r_L1_bed") != "balcony"


def _guard_building(roof=None, opening=False):
    r = lambda i, lv, pts, t: {"id": i, "level_id": lv, "room_type": t, "label": i, "polygon": [list(p) for p in pts], "evidence": []}  # noqa: E731
    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}],
         "rooms": [r("a", "L0", _sq(0, 0, 4, 4), "bedroom"), r("bed", "L1", _sq(0, 0, 4, 4), "bedroom"),
                   r("bal", "L1", _sq(4, 0, 7, 4), "balcony")],
         "walls": [{"id": "w1", "level_id": "L1", "start": [7, 0], "end": [7, 4], "thickness": 0.2, "height": 2.7,
                    "exterior": True, "evidence": []}], "openings": [], "furniture": [], "level_inference": {}}
    if roof is not None:
        b["roof"] = dict(roof, outline=[(-1, -1), (9, -1), (9, 5), (-1, 5)],
                         planes=[{"points": [(-1, -1, 3.0), (9, -1, 3.0), (9, 2, 5.0), (-1, 2, 5.0)]},
                                 {"points": [(-1, 5, 3.0), (9, 5, 3.0), (9, 2, 5.0), (-1, 2, 5.0)]}])
        if opening:
            b["roof"]["openings"] = [{"id": "ro_1", "kind": "terrace", "room_id": "bal", "polygon": _sq(4, 0, 7, 4)}]
    return b


def test_no_guard_is_made_of_a_wall_a_closed_roof_covers():
    from types import SimpleNamespace
    from wenart.ingest import edge_guards as EG
    for name, kw, expect in (("open sky", {}, ["w1"]), ("closed gable", {"roof": _GABLE}, []),
                             ("roof opening: the roof's own parapet", {"roof": _GABLE, "opening": True}, [])):
        b = _guard_building(**kw)
        got = [o["wall"] for o in EG.apply(SimpleNamespace(building=b, warn=lambda m: None))]
        assert got == expect, name
    closed = _guard_building(_GABLE)
    EG.apply(SimpleNamespace(building=closed, warn=lambda m: None))
    assert "closed roof" in closed["level_inference"]["edge_guards"]["kept"][0]["reason"]
    assert not closed["walls"][0].get("parapet")


def _inside_case(pts, rooms):
    r = lambda i, pts_, t="bedroom", label=None: {"id": i, "level_id": "L1", "room_type": t, "label": label or "Yatak",  # noqa: E731
                                                  "label_raw": label or "Yatak", "polygon": [list(p) for p in pts_], "evidence": []}
    band = r("r_L1_band", pts, "unknown", "Oda")
    band["label_raw"] = None
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}],
            "rooms": [band] + [r(f"r_L1_{k}", q) for k, q in enumerate(rooms)], "walls": [], "openings": [],
            "furniture": [], "level_inference": {}}


@pytest.mark.parametrize("what", ["l_corridor", "u_hall"])
def test_an_unnamed_corridor_between_rooms_is_no_terrace(what):
    """A 1.2 m L corridor round a room, or a 1.5 m U hall, with rooms on its outer side too: little outer edge."""
    from wenart.ingest import open_ring as OR
    if what == "l_corridor":
        pts = [(2, 2), (12, 2), (12, 3.2), (3.2, 3.2), (3.2, 12), (2, 12)]
        rooms = [_sq(3.2, 3.2, 12, 12), _sq(0, 2, 2, 12), _sq(2, 0, 12, 2)]
    else:
        pts = [(2, 2), (12, 2), (12, 12), (10.5, 12), (10.5, 3.5), (3.5, 3.5), (3.5, 12), (2, 12)]
        rooms = [_sq(3.5, 3.5, 10.5, 12), _sq(0, 0, 14, 2), _sq(0, 2, 2, 12), _sq(12, 2, 14, 12)]
    b = _inside_case(pts, rooms)
    from shapely.geometry import Polygon
    assert OR.is_band(Polygon(pts), [Polygon(q) for q in rooms])             # the shape alone fires ...
    assert OR.outer_share(Polygon(pts), [Polygon(q) for q in rooms]) < OR.OUTER_SHARE_MIN
    assert OR.apply(b) == [] and b["rooms"][0]["room_type"] == "unknown"       # ... the outer edge says indoor


def test_the_outer_edge_of_a_real_band_is_most_of_its_perimeter():
    from shapely.geometry import Polygon
    from wenart.ingest import open_ring as OR
    b = _ring_building()
    band = Polygon(next(r for r in b["rooms"] if r["id"] == "r_L1_band")["polygon"])
    bed = Polygon(next(r for r in b["rooms"] if r["id"] == "r_L1_bed")["polygon"])
    assert OR.outer_share(band, [bed]) > 0.5


def test_a_guard_stays_where_the_roof_over_the_space_is_high_above_it():
    """A balcony under a roof overhang 2.9 m over its floor (a gambrel's eaves) is a fall edge: the guard stays."""
    from types import SimpleNamespace
    from wenart.ingest import edge_guards as EG
    b = _guard_building(dict(_GABLE))
    for pl in b["roof"]["planes"]:
        pl["points"] = [(x, y, z + 2.9) for x, y, z in pl["points"]]
    got = [o["wall"] for o in EG.apply(SimpleNamespace(building=b, warn=lambda m: None))]
    assert got == ["w1"]
    flat = _guard_building(dict(_GABLE, type="flat"))                           # a flat roof is the terrace's own floor
    assert [o["wall"] for o in EG.apply(SimpleNamespace(building=flat, warn=lambda m: None))] == ["w1"]


# ---------------------------------------------------------------------------------------------------- review pass 4
def _room_errors(room):
    import json
    import jsonschema
    from wenart import building as B
    schema = json.loads(B.SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator({"$ref": "#/$defs/room", "$defs": schema["$defs"]})
    return [f"{'/'.join(str(p) for p in e.path)}: {e.message}" for e in validator.iter_errors(room)]


@pytest.mark.parametrize("roof,decision", [(None, "terrace"), (_GABLE, "eaves_void")])
def test_the_rooms_open_ring_types_validate_against_the_building_schema(roof, decision):
    from wenart.ingest import open_ring as OR
    b = _roofed(roof)
    for r in b["rooms"]:
        r.update(area_computed=10.0, has_documented_furniture=False, status="unverified")
    assert [o["decision"] for o in OR.apply(b)] == [decision]
    band = next(r for r in b["rooms"] if r["id"] == "r_L1_band")
    assert band["room_type"] == ("void" if decision == "eaves_void" else "terrace")
    assert _room_errors(band) == []


def test_a_void_room_is_never_furnished_and_a_terrace_has_the_outdoor_program():
    from wenart.furniture import program as P
    poly = [[0, 0], [6, 0], [6, 3], [0, 3]]

    def program(kind, label):
        b = {"rooms": [{"id": "r", "level_id": "L1", "label": label, "room_type": kind, "polygon": poly, "area_computed": 18.0,
                        "has_documented_furniture": False}], "furniture": [], "openings": [], "walls": []}
        return P.room_program(b, "r")
    void = program("void", "Boşluk")
    assert not void["groups"] and "no furniture" in void["reason"]
    terrace = program("terrace", "Alan")
    assert terrace["kind"] == "balcony" and terrace["groups"]


def _terrace_beside_a_facade(slope_deg):
    """An L-shaped roof terrace on a gable roof whose ridge runs across the south facade wall, the wall ``slope_deg`` off the
    axis (round S2 builds it at its drawn angle): the roof opening and the parapet cuts the build makes from it."""
    from wenart.blender import roof as R
    from wenart.sheets import to_building as TB
    k = math.tan(math.radians(slope_deg))

    def wall(i, a, b):
        return {"id": i, "level_id": "L1", "start": list(a), "end": list(b), "thickness": 0.2, "height": 2.7, "exterior": True,
                "evidence": []}
    y = lambda x: -k * x                                                           # noqa: E731
    walls = [wall("w_s", (0, y(0)), (14, y(14))), wall("w_w", (2.9, y(2.9)), (2.9, 4.2)), wall("w_e", (11.1, y(11.1)), (11.1, 4.2))]
    d = 0.1 / math.cos(math.radians(slope_deg))
    room = {"id": "t", "level_id": "L1", "room_type": "balcony",
            "polygon": [[3, y(3) + d], [11, y(11) + d], [11, 3], [8, 3], [8, 4], [3, 4]]}
    polygon, parapets = TB.terrace_opening(room, walls, None)
    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}], "walls": walls,
         "rooms": [room], "openings": []}
    b["roof"] = {"type": "gable", "over_level_id": "L1", "outline": [(-1, -2), (15, -2), (15, 6), (-1, 6)],
                 "planes": [{"points": [(-1, -2, 3.0), (7, -2, 5.0), (7, 6, 5.0), (-1, 6, 3.0)]},
                            {"points": [(15, -2, 3.0), (7, -2, 5.0), (7, 6, 5.0), (15, 6, 3.0)]}],
                 "openings": [{"id": "ro_1", "kind": "terrace", "room_id": "t", "polygon": polygon,
                               "parapet_height": {"value": 1.0, "method": "drawn"}, "parapet_wall_ids": parapets}],
                 "thickness": {"value": 0.2, "method": "drawn"}}
    cuts = R.parapet_cuts(R.roof_model(b["roof"], b), b, b["levels"][1])
    return polygon, parapets, cuts


def test_a_terrace_beside_a_near_axis_facade_wall_gets_its_parapet_and_gable_closure_as_a_square_one_does():
    square = _terrace_beside_a_facade(0.0)
    slanted = _terrace_beside_a_facade(0.72)
    assert slanted[1] == square[1] == ["w_s", "w_w", "w_e"]
    assert sorted(slanted[2]) == sorted(square[2]) == ["w_e", "w_s", "w_w"]
    assert "gable_from" in slanted[2]["w_s"][0] and "gable_from" in square[2]["w_s"][0]      # the gable end stays closed
    # the opening covers the slanted wall's centre line over the room's whole span (it stopped 10 cm short of it before)
    from wenart.blender import roof as R
    assert R.segment_inside([0.0, 0.0], [14.0, -0.176], slanted[0])


def test_the_near_axis_terrace_test_is_the_one_wall_angle_threshold():
    from wenart.sheets import to_building as TB
    from wenart.ingest.generic import walls as GW
    ok = [(0, 0), (10, 10 * math.tan(math.radians(GW.ANGLED_DEG - 0.2))), (10, 5), (0, 5)]
    assert TB.near_axis_polygon(ok)
    assert not TB.near_axis_polygon([(0, 0), (10, 10 * math.tan(math.radians(GW.ANGLED_DEG + 0.5))), (10, 5), (0, 5)])


def test_a_band_that_becomes_a_void_makes_the_walls_facing_it_exterior_and_the_roof_terrace_next_to_it_is_opened_again():
    from wenart.ingest import open_ring as OR
    b = _roofed(_GABLE)
    b["walls"] = [{"id": "w_in", "level_id": "L1", "start": [4, 4], "end": [8, 4], "thickness": 0.2, "exterior": False,
                   "evidence": []}]
    OR.apply(b)
    wall = b["walls"][0]
    assert wall["exterior"] is True and wall["drawn_exterior"] is False and wall["adjusted_by_ai"]["rule"] == "open_ring"
    assert b["level_inference"]["open_ring"][0]["walls_exterior"] == ["w_in"]


def test_a_roof_model_that_cannot_be_derived_is_logged_not_silent(monkeypatch):
    from wenart.blender import roof as R
    from wenart.ingest import edge_guards as EG

    def boom(roof, building):
        raise ValueError("no planes")
    monkeypatch.setattr(R, "roof_model", boom)
    b = _roofed(_GABLE)
    seen = []
    assert EG.roof_model_of(b, seen.append, "open_ring") is None
    assert b["level_inference"]["roof_model_errors"][0] == {"where": "open_ring", "error": "ValueError: no planes"}
    assert seen and "no planes" in seen[0]


def _facade_rooms(band_to, terrace_from, thickness=0.2):
    """A band above a wall along y = 2 (x 0-10), a terrace beside it, an indoor room below the whole wall."""
    from shapely.geometry import box
    wall = {"id": "w", "level_id": "L1", "start": [0, 2], "end": [10, 2], "thickness": thickness, "exterior": False}
    band = box(0, 0, band_to, 2)
    terrace = box(terrace_from, 0, 10, 2)
    room = box(0, 2, 10, 6)
    return wall, band, terrace, room


def test_a_wall_with_a_room_on_one_side_and_a_terrace_on_the_other_is_never_flagged_whatever_the_band_share():
    from wenart.ingest import open_ring as OR
    # the band is the face of 0.9 of the wall (over the threshold), a 1 m stretch has the terrace over the room
    wall, band, terrace, room = _facade_rooms(9, 9)
    assert OR._wall_faces_band(wall, band, [room, terrace], [room], [terrace]) is False
    # the same wall with no terrace beside the band is flagged (0.9 of it is the band's face): the room rule kept it interior
    wall, band, _t, room = _facade_rooms(9, 9)
    assert OR._wall_faces_band(wall, band, [room], [room], []) is True


def test_a_room_wall_with_a_0_7_band_share_stays_interior_even_if_the_share_threshold_is_lowered(monkeypatch):
    from wenart.ingest import open_ring as OR
    wall, band, terrace, room = _facade_rooms(7, 7)
    assert OR._wall_faces_band(wall, band, [room, terrace], [room], [terrace]) is False
    monkeypatch.setattr(OR, "BAND_FACE_MIN", 0.5)
    assert OR._wall_faces_band(wall, band, [room, terrace], [room], [terrace]) is False     # the rule, not the threshold
    # without the terrace stretch the lower threshold would flip it: the share is the second guard
    assert OR._wall_faces_band(wall, band, [room], [room], []) is True
    monkeypatch.setattr(OR, "BAND_FACE_MIN", 0.8)
    assert OR._wall_faces_band(wall, band, [room], [room], []) is False


def test_the_room_side_stretch_is_a_named_pinned_length():
    from wenart.ingest import open_ring as OR
    assert OR.ROOM_SIDE_MIN_M == 0.5
    wall, band, terrace, room = _facade_rooms(9.8, 9.8)        # a 0.2 m sliver of terrace is no room's wall
    assert OR._wall_faces_band(wall, band, [room, terrace], [room], [terrace]) is True


def test_a_wall_next_to_a_band_keeps_an_earlier_adjusted_by_ai_under_previous():
    from wenart.ingest import open_ring as OR
    b = _roofed(_GABLE)
    earlier = {"by": "code", "rule": "earlier rule", "reason": "an earlier change", "changed": {"x": 1},
               "previous": [{"by": "architect", "reason": "first"}]}
    b["walls"] = [{"id": "w_in", "level_id": "L1", "start": [4, 4], "end": [8, 4], "thickness": 0.2, "exterior": False,
                   "adjusted_by_ai": dict(earlier), "evidence": []}]
    OR.apply(b)
    rec = b["walls"][0]["adjusted_by_ai"]
    assert rec["rule"] == "open_ring" and [p["reason"] for p in rec["previous"]] == ["first", "an earlier change"]
    from wenart.schema import contracts as C
    assert C.check_adjusted(rec, "w_in") == []
