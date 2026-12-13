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
                     "join_gap_m": W.ANGLED_JOIN_GAP_M, "join_overlap_m": W.ANGLED_JOIN_OVERLAP_M, "small_bin_deg": O.ANGLED_SMALL_BIN_DEG}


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
