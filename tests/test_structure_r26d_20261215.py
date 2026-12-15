"""Round R26-D (15 Dec 2026): rebuilding a near-axis wall on its drawn angle never loses drawn wall material.

The S2 rule (a wall drawn a little off the plan's axes is built on its angle, ``walls.angled_face_walls``) used to take every pixel
of the face pairs it replaced out of the axis mask. On a plan drawn about 1.5 deg off its axes everywhere, the short returns and stubs
that touch such a wall were left as orphans, dropped, and the rooms behind them stayed open. The rule now takes out only what the
wall covers (its footprint), keeps a remnant that touches it, runs its ends on to the wall they meet, and measures the page
(``walls.rebuild_check``: drawn wall length and closed faces against the axis-only walls; a refusal is a reading decision of code).
Generated plans only, no project words.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest
from shapely import affinity
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).parent))
import _real01_page as R  # noqa: E402

from wenart.ingest.generic import openings as O  # noqa: E402
from wenart.ingest.generic import topology as TP  # noqa: E402
from wenart.ingest.generic import walls as W  # noqa: E402
from wenart.ingest.generic.model import TextRun  # noqa: E402
from wenart.ingest.model import WallItem  # noqa: E402

DEG = 1.5

# (start, end, thickness) of the wall centre lines of a 12 x 8 m house before it is turned: the outer walls, a partition with a
# door gap, a second partition, a return off the north wall, and three short stubs (pilasters) that a face pair of its own marks
HOUSE = [((0, 0), (12, 0), 0.2), ((12, 0), (12, 8), 0.2), ((12, 8), (0, 8), 0.2), ((0, 8), (0, 0), 0.2),
         ((6, 0), (6, 3), 0.1), ((6, 4), (6, 8), 0.1), ((6, 4), (12, 4), 0.1), ((9, 8), (9, 6.7), 0.2),
         ((3, 7.9), (3, 7.55), 0.2), ((8, 0.1), (8, 0.45), 0.2), ((11.9, 8), (11.9, 7.6), 0.2)]
ROOMS = [("SALON", (3, 2)), ("ODA", (9, 2)), ("MUTFAK", (3, 6)), ("YATAK", (7.5, 6))]


def _turned_house(deg: float = DEG):
    """A page whose every wall is drawn as face lines (the rings of the union of the walls) ``deg`` off the axes; long notation
    lines on their own layers keep the plan's frame on the axes (as a title block does on a real sheet)."""
    union = affinity.rotate(unary_union([LineString([a, b]).buffer(t / 2, cap_style=2, join_style=2) for a, b, t in HOUSE]),
                            deg, origin=(0, 0))
    strokes = []
    for g in getattr(union, "geoms", [union]):
        for ring in [g.exterior] + list(g.interiors):
            st = R.stroke(list(ring.coords)[:-1], closed=True)
            st.layer = "W1"
            strokes.append(st)
    for i in range(12):
        st = R.stroke([(-5, -4 - 0.5 * i), (30, -4 - 0.5 * i)])
        st.layer = f"N{i}"
        strokes.append(st)
    anchors = [affinity.rotate(Point(x, y), deg, origin=(0, 0)).coords[0] for _n, (x, y) in ROOMS]
    runs = [TextRun(id=f"t{i}", text=n, box=(x - 0.5, y - 0.1, x + 0.5, y + 0.1), height=0.2)
            for i, ((n, _p), (x, y)) in enumerate(zip(ROOMS, anchors))]
    return R.synthetic_page(strokes, runs), anchors


def _read(page):
    prims = W.wall_primitives(page, 1.0)
    prims, _choice = W.face_pair_walls(page, 1.0, prims)
    mask = W.wall_mask(page, prims, 1.0)
    ids = {i for p in prims for i in p.stroke_ids}
    rest = [s for s in page.strokes if s.id not in ids]
    walls, info = W.walls_from_mask(mask, rest, "test.pdf", 1)
    return walls, info, rest


def _length(walls):
    return sum(math.dist(w.start, w.end) for w in walls)


def _axis_only(monkeypatch, page):
    """The same page with no wall rebuilt on its angle (what S2 replaced): the reference of the length check."""
    with monkeypatch.context() as m:
        m.setattr(W, "angled_face_walls", lambda *a, **k: ([], [], []))
        return _read(page)


def _faces_of(walls, rest, anchors):
    walls2, openings, _gap, _own = O.gaps_and_openings(walls, rest, "test.pdf", 1)
    faces = TP.faces(walls2, openings)
    return [sum(f.contains(Point(a)) for f in faces) for a in anchors]


# ------------------------------------------------------------------------------------------------------------ the wrong case
def test_a_plan_turned_one_and_a_half_degrees_keeps_its_drawn_wall_material(monkeypatch):
    """Every wall of the house is 1.5 deg off the axes: the long walls are built on their angle (S2), and the short returns and
    stubs that touch them stay (59608af7 dropped them as orphans, took the rooms behind them open and lost more than 2 % of the
    drawn wall length)."""
    page, anchors = _turned_house()
    walls, info, rest = _read(page)
    axis, _info_axis, _rest = _axis_only(monkeypatch, page)
    assert info.get("angled_walls", 0) >= 1                                         # the S2 rule still builds the long walls on their angle
    assert _length(walls) >= 0.98 * _length(axis), (_length(walls), _length(axis))
    assert _faces_of(walls, rest, anchors) == [1, 1, 1, 1]                           # every room is a closed face
    assert not [n for n in info["notes"] if "main-style part dropped" in n], info["notes"]
    assert info["angled_rebuild"]["kept"] is True and info["angled_rebuild"]["decided_by"] == "code"
    # the three stubs (0.35 / 0.40 m) and the return (1.3 m) are walls
    for x, y0, y1 in ((8.0, 0.1, 0.45), (3.0, 7.55, 7.9), (9.0, 6.7, 8.0)):
        mid = affinity.rotate(Point(x, (y0 + y1) / 2), DEG, origin=(0, 0))
        assert any(LineString([w.start, w.end]).distance(mid) <= w.thickness / 2 + 0.05 for w in walls), (x, y0, y1)


def test_the_footprint_of_an_angled_wall_is_the_wall_and_a_little_more_never_its_whole_primitive():
    """What leaves the axis mask is the wall's own footprint: its centre line, half its thickness and ``cover_dilate_m`` (never
    more than its thickness) on each side, run on by ``cover_dilate_m`` at both ends; a return beyond its end stays."""
    grid = W._Grid(0.0, 3.0, 0.01, 300, 800)
    wall = WallItem(start=(1.0, 1.0), end=(5.0, 1.07), thickness=0.2, box=[1, 1, 5, 1.07], entity="w", evidence={})
    fp = W._footprint(wall, grid)

    def at(x, y):
        c, r = grid.to_px((x, y))
        return bool(fp[r, c])
    assert at(3.0, 1.035) and at(1.0, 1.0) and at(5.0, 1.07)                          # the wall
    assert at(3.0, 1.035 + 0.1 + 0.02) and not at(3.0, 1.035 + 0.1 + 0.06)             # 2 cm past its face is in, 6 cm is not
    assert at(5.02, 1.07) and not at(5.1, 1.07)                                        # run on by the dilation, not by a corner square
    assert not at(5.1, 1.5) and not at(3.0, 2.0)                                       # the return beyond its end and a wall beside it stay
    thin = WallItem(start=(1.0, 1.0), end=(5.0, 1.0), thickness=0.02, box=[1, 1, 5, 1], entity="w", evidence={})
    fp = W._footprint(thin, grid)
    assert not at(3.0, 1.0 + 0.08)                                                     # grown by at most its own thickness (0.02), not 0.03


# ------------------------------------------------------------------------------------------------------------ the fallback
def test_a_page_that_loses_drawn_wall_material_falls_back_to_the_axis_only_walls(monkeypatch):
    page, anchors = _turned_house()
    axis, _info_axis, rest = _axis_only(monkeypatch, page)
    real = W._filter_components

    def old_filter(*a, **k):                    # the old behaviour: a remnant touching an angled wall is an orphan
        k["anchor"] = None
        return real(*a, **k)
    monkeypatch.setattr(W, "_filter_components", old_filter)
    monkeypatch.setattr(W, "rebuild_params", lambda: dict(W.REBUILD_BUILTIN, angled_rebuild_max_loss_share=0.001))
    walls, info, rest2 = _read(page)
    rec = info["angled_rebuild"]
    assert rec["kept"] is False and rec["answer"] == "axis_only" and rec["decided_by"] == "code"
    assert rec["loss_share"] > rec["max_loss_share"] or rec["faces_angled"] < rec["faces_axis"]
    assert rec["near_axis_walls"] >= 1 and "lie under no rebuilt wall" in rec["reason"]
    assert any("not built" in w and "axis-only" in w for w in info["warnings"])             # in the warnings ...
    assert any("refused" in n and rec["reason"] in n for n in info["notes"])                # ... and the notes
    assert "near_axis_angled" not in info or info["near_axis_angled"] == 0                  # the axis-only reading stands
    assert len(walls) == len(axis) and info.get("angled_walls", 0) == 0
    assert all(math.dist(a.start, a.end) == pytest.approx(math.dist(b.start, b.end)) for a, b in zip(walls, axis))


def test_the_rebuild_check_measures_length_and_closed_faces():
    def wall(a, b, t=0.2):
        return WallItem(start=a, end=b, thickness=t, box=[0, 0, 1, 1], entity="w", evidence={})
    box = [wall((0, 0), (4, 0)), wall((4, 0), (4, 3)), wall((4, 3), (0, 3)), wall((0, 3), (0, 0))]
    assert W.closed_faces(box) == 1 and W.closed_faces([wall((0, 0), (4, 0))]) == 0
    assert W.closed_faces([wall((0, 0), (4, 0)), wall((4, 0.02), (4, 3)), wall((4, 3), (0, 3)), wall((0, 3), (0, 0.02))]) == 1   # a wedge is no gap
    ok = W.rebuild_check(box, box, 2)
    assert ok["kept"] and ok["answer"] == "kept" and ok["loss_share"] == 0.0 and ok["faces_angled"] == ok["faces_axis"] == 1
    shorter = W.rebuild_check(box[:3] + [wall((0, 3), (0, 1.5))], box, 2)                 # a wall shortened: length and the face fall
    assert not shorter["kept"] and shorter["loss_share"] > 0.02 and shorter["faces_angled"] < shorter["faces_axis"]
    assert "lie under no rebuilt wall" in shorter["reason"] and "closed faces fall" in shorter["reason"]
    just = W.rebuild_check([wall((0, 0), (9.8, 0))], [wall((0, 0), (10.0, 0))], 1)          # 0.2 m short: the 0.13 m of the end is no loss, 0.07 m is under the share
    assert just["kept"] and 0.0 < just["loss_share"] < 0.02
    more = W.rebuild_check([wall((0, 0), (9.5, 0))], [wall((0, 0), (10.0, 0))], 1)          # 0.5 m short: 0.37 m under no wall
    assert not more["kept"] and more["loss_share"] == pytest.approx(0.037, abs=1e-3)
    longer = W.rebuild_check([wall((0, 0), (10.0, 0)), wall((10, 0), (10, 6))], [wall((0, 0), (10.0, 0)), wall((10, 0), (10, 6))], 1)
    assert longer["kept"] and longer["loss_share"] == 0.0 and longer["uncovered_m"] == 0.0
    merged = W.rebuild_check([wall((0, 0), (10, 0))], [wall((0, 0), (4, 0)), wall((4.3, 0), (10, 0))], 1)   # pieces merged over a gap: net length rises, nothing lost
    assert merged["kept"] and merged["length_angled_m"] > merged["length_axis_m"] and merged["loss_share"] == 0.0


def test_the_page_decision_has_a_contract_and_an_rc6_finding():
    from wenart import reading_check as RC
    from wenart.schema import contracts as C
    refused = {"kind": "angled_rebuild", "rule": "angled_rebuild_check", "decided_by": "code", "answer": "axis_only", "kept": False,
               "near_axis_walls": 3, "length_angled_m": 40.0, "length_axis_m": 45.0, "uncovered_m": 5.0, "loss_share": 0.1111, "max_loss_share": 0.02,
               "faces_angled": 1, "faces_axis": 2, "reason": "the drawn wall length falls from 45.00 m to 40.00 m (11.1 % lost)"}
    assert C.check_wall_decision_row(refused, "r") == []
    assert C.check_wall_decision_row(dict(refused, kept=True), "r") != []                  # answer says axis_only
    assert any("decided_by" in p for p in C.check_wall_decision_row(dict(refused, decided_by="agent"), "r"))
    assert any("loss_share" in p for p in C.check_wall_decision_row(dict(refused, loss_share="x"), "r"))
    assert any("uncovered_m" in p for p in C.check_wall_decision_row({k: v for k, v in refused.items() if k != "uncovered_m"}, "r"))
    assert any("negative" in p for p in C.check_wall_decision_row(dict(refused, uncovered_m=-1.0), "r"))
    assert any("not uncovered_m" in p for p in C.check_wall_decision_row(dict(refused, uncovered_m=1.0), "r"))   # loss_share says 5 m
    assert any("neither" in p for p in C.check_wall_decision_row(dict(refused, loss_share=0.0, uncovered_m=0.0, faces_angled=2), "r"))
    building = {"levels": [{"id": "L0", "wall_decisions": [refused, dict(refused, kept=True, answer="kept", loss_share=0.0, uncovered_m=0.0)]}]}
    assert C.check_wall_decisions(building) == []
    assert C.check_wall_decisions({"levels": [{"id": "L0", "wall_decisions": [dict(refused, near_axis_walls=0)]}]})
    found = RC.wall_decision_findings(building)
    assert len(found) == 1                                                                 # the kept one is no finding
    f = found[0]
    assert f["check"] == "RC6" and f["severity"] == "minor" and f["level_id"] == "L0" and f["claim"] == "angled_rebuild_refused"
    assert "axis-only" in f["message"] and "11.1 % lost" in f["message"]
    bad = {"levels": [{"id": "L0", "wall_decisions": [dict(refused, kind="x")]}]}
    assert RC.wall_decision_findings(bad) == []                                            # a malformed row is a contract problem, no finding


# ------------------------------------------------------------------------------------------------------------ the corner
def test_an_angled_wall_runs_on_to_the_wall_it_returns_into():
    facade = WallItem(start=(0.0, 5.0), end=(11.5, 5.4), thickness=0.2, box=[0, 5, 11.5, 5.4], entity="f", evidence={})
    corner = WallItem(start=(12.0, 0.0), end=(12.0, 5.6), thickness=0.2, box=[11.9, 0, 12.1, 5.6], entity="c", evidence={})
    assert W.join_angled_ends([facade, corner], [facade], theta=0.0) == 0           # 0.5 m short, nothing says wall material lies along the run
    assert W.join_angled_ends([facade, corner], [facade], theta=0.0, run_ok=lambda p, q: True) == 1
    assert facade.end[0] > 11.9                                                            # 0.5 m short, now into the corner wall's face
    assert facade.evidence["run_on"][0]["end"] == "end"
    far = WallItem(start=(0.0, 5.0), end=(11.0, 5.38), thickness=0.2, box=[0, 5, 11, 5.4], entity="g", evidence={})
    corner2 = WallItem(start=(12.0, 0.0), end=(12.0, 5.6), thickness=0.2, box=[11.9, 0, 12.1, 5.6], entity="c", evidence={})
    assert W.join_angled_ends([far, corner2], [far], theta=0.0, run_ok=lambda p, q: True) == 0                       # 1 m short: further than end_reach_m
    assert far.end == (11.0, 5.38)


def test_the_thresholds_match_defaults_yaml_and_are_read_through_the_params_function(monkeypatch):
    import yaml
    from wenart.brief import DEFAULTS_PATH
    block = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["angled_rebuild"]
    assert block == W.REBUILD_BUILTIN
    assert W.rebuild_params() == W.REBUILD_BUILTIN and W.REBUILD_BUILTIN["angled_rebuild_max_loss_share"] == 0.02
    assert block["cover_dilate_m"] <= 0.2                                                  # never more than the wall thickness it grows
    monkeypatch.setattr(W, "REBUILD_BUILTIN", dict(W.REBUILD_BUILTIN, end_reach_m=9.0))
    assert W.rebuild_params()["end_reach_m"] == 0.60                                       # the file wins over the BUILTIN


# ------------------------------------------------------------------------------------------------------------ the level
def test_the_level_carries_the_wall_decision(tmp_path):
    import ezdxf
    from wenart.ingest import dxf_generic as DG
    from wenart.ingest.generic import core
    page, anchors = _turned_house()
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    for st in page.strokes:
        if st.layer not in doc.layers:
            doc.layers.add(st.layer)
        msp.add_lwpolyline(st.pts, close=st.closed, dxfattribs={"layer": st.layer})
    doc.layers.add("TEXT")
    for (name, _p), (x, y) in zip(ROOMS, anchors):
        msp.add_text(name, height=0.25, dxfattribs={"layer": "TEXT", "insert": (x - 0.4, y)})
    path = tmp_path / "plan.dxf"
    doc.saveas(path)
    ex = core.extract(DG.read_page(path, "plan.dxf"), "L0", "plan.dxf", no_ai=True)
    rows = ex.wall_decisions
    assert len(rows) == 1 and rows[0]["kept"] is True and rows[0]["level_id"] == "L0"
    from wenart.schema import contracts as C
    assert C.check_wall_decision_row(rows[0], "row") == []
    assert any("near-axis angled walls kept" in n for n in ex.notes)


# ------------------------------------------------------------------------------------------------------------ the closure judge
def test_the_labels_in_no_closed_face_are_counted_when_no_label_is_enclosed_at_all():
    """``split_plot`` has no hull of a labelled building when no wall component encloses an indoor label: it counts no label then, and
    a closure round a few rooms was read 0 -> 4. ``core._unplaced`` counts the labels in no closed face of the walls in that case."""
    from types import SimpleNamespace

    from wenart.ingest.generic import core as C

    def wall(a, b, t=0.2):
        return WallItem(start=a, end=b, thickness=t, box=[0, 0, 1, 1], entity="w", evidence={})
    box = [wall((0, 0), (4, 0)), wall((4, 0), (4, 3)), wall((4, 3), (0, 3)), wall((0, 3), (0, 0))]
    blocks = [SimpleNamespace(anchor=(2.0, 1.5), exterior=False, room_type="living"),
              SimpleNamespace(anchor=(8.0, 1.5), exterior=False, room_type="living"),
              SimpleNamespace(anchor=(9.0, 5.5), exterior=False, room_type="bedroom"),
              SimpleNamespace(anchor=(7.0, 7.5), exterior=True, room_type="balcony")]
    none_enclosed = [TP.NO_LABELLED_BUILDING + ": every wall is kept as a building wall"]
    assert C._unclosed(none_enclosed) == 0
    assert C._unplaced(none_enclosed, box, [], blocks) == 2                          # two indoor labels outside the one face
    assert C._unplaced([], box, [], blocks) == 0                                     # a labelled building: the hull-based count stands
    counted = [TP.REVIEW_PREFIX + "outer walls do not close: room label 'X' at (1.00, 1.00) m lies inside the walls' hull but in no closed face"]
    assert C._unplaced(counted, box, [], blocks) == 1
    assert C._unplaced(counted + none_enclosed, box, [], blocks) == 2
    # a judge asks both sides with the measure of the walls before: the walls after have a labelled building, a hull-based count
    assert C._unplaced([], box, [], blocks, whole=True) == 2 and C._unplaced(none_enclosed, box, [], blocks, whole=False) == 0


def _read_fuzz(tmp_path, k, base, conventions):
    """Generate the fuzz plan ``(base, conventions)`` of the seeded fuzz and read it (the regression set's reader, no AI);
    ``(building, score result, kinds)`` against the generated truth (the fuzz gate's own measure)."""
    import json

    from wenart.reading_check import regress as RG, score as SC, truth as TR
    from wenart.synthetic import failure_classes as FCL, fuzz as FZ

    sel = FZ.Selection(f"fuzz-r26d-{k}", 20261207, k, base, conventions)
    FZ.generate(sel, tmp_path / "projects")
    folder = RG.read_project(sel.name, tmp_path / "readings", projects_dir=tmp_path / "projects")
    building = json.loads((folder / "building.json").read_text(encoding="utf-8"))
    truth = TR.synthetic_truth(sel.name, tmp_path / "projects" / sel.name / FCL.TRUTH_FILE)
    res = SC.match(truth, SC.reading_for(truth, building, sel.name), building)
    return building, res, FZ.kinds_of(res, building.get("status"))


def test_a_closure_that_the_drawing_confirms_is_kept_in_a_plan_with_no_labelled_building(tmp_path):
    """fuzz-92 (upper plan, double walls 0.08): no wall component encloses an indoor label, so every label is open. The glazed
    facades close the two south rooms (6 -> 5 open labels): the reading keeps them (perfect score, no invented element). A rule
    that refused such a closure by its count of open labels cost three perfect readings (review pass 2, Q1)."""
    building, res, kinds = _read_fuzz(tmp_path, 92, "upper", {"double_wall": {"cavity": 0.08, "shaft": False}})
    l0 = {r["label"] for r in building["rooms"] if r["level_id"] == "L0"}
    assert {"Salon", "Yatak Odası"} <= l0, l0
    assert kinds == {} and not res.get("inferred_beyond")


def test_an_inferred_wall_never_bridges_a_blank_to_close_a_hall_the_drawing_does_not_close(tmp_path):
    """fuzz-62 (upper plan, double walls, the corridor's north wall and end left out): the outer-ring closure bridged the 3.25 m
    gap with nothing drawn along it and closed a 14 m2 hall that the drawing leaves open (``room_invented``, six more fuzz
    cases read the same). A bridge from a free end needs the building's drawn lines along some of it (``free_support_min``)."""
    building, res, kinds = _read_fuzz(tmp_path, 62, "upper", {"double_wall": {"cavity": 0.08, "shaft": False},
                                                                "partial_walls": {"missing": "north_and_corridor_end"},
                                                                "title_marks": {"mark": "plain", "suffix": "scale"}})
    l0 = sorted(r["label"] for r in building["rooms"] if r["level_id"] == "L0")
    assert l0 == ["Salon", "Yatak Odası"], l0                                   # no hall on the ground floor
    assert not [w for w in building["walls"] if w.get("level_id") == "L0"
                and "outline_closure" in str((w.get("evidence") or [{}])[0] if isinstance(w.get("evidence"), list) else w.get("evidence"))]
    assert kinds == {} and not res.get("inferred_beyond")


def test_the_closure_judge_threshold_matches_defaults_yaml_and_is_read_through_the_params_function():
    import yaml
    from wenart.brief import DEFAULTS_PATH
    from wenart.ingest.generic import core as C

    block = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["closure_judge"]
    assert block == C.CLOSURE_BUILTIN and C.closure_params() == C.CLOSURE_BUILTIN
    assert 0.0 < block["free_support_min"] < 0.5


def test_a_slit_between_offset_corners_closes_a_face_only_where_the_first_closing_found_none():
    """The south piece ends 6 cm short of the east piece and 1 cm below its foot (a wall turned off the plan's axes
    beside a frame band): the square-join closing leaves the room open, the second closing (cut corners) closes it;
    a room that is closed with the first closing is read as before."""
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    from wenart.ingest.generic import facade as FC

    pieces = [box(0, 0, 3.94, 0.2), box(4.0, 0.21, 4.2, 4.2), box(0, 4.0, 4.2, 4.2), box(-0.2, 0, 0, 4.2)]
    u0 = unary_union(pieces)
    first = unary_union([u0, u0.buffer(FC.SLIT_M, join_style=2).buffer(-FC.SLIT_M, join_style=2)])
    assert not any(Polygon(r).contains(Point(2, 2)) for r in getattr(first, "interiors", []))
    face = FC.face_of(pieces, (2, 2))
    assert face is not None and 14.0 < face.area < 16.0
    closed = [box(0, 0, 4.2, 0.2), box(4.0, 0, 4.2, 4.2), box(0, 4.0, 4.2, 4.2), box(-0.2, 0, 0, 4.2)]
    assert abs(FC.face_of(closed, (2, 2)).area - 4.0 * 3.8) < 1e-6
    assert FC.face_of(pieces, (9, 9)) is None


def _door_page(gap: float, deg: float = 8.0):
    """A 10 x 6 m box with a partition ``deg`` off the vertical that stops ``gap`` m short of the north wall's inner face;
    the door's leaf and swing arc are drawn in the gap (a narrow door, the run-on must not close it)."""
    L = (5.9 - gap) / math.cos(math.radians(deg))
    a = (5.0, 0.0)
    b = (5.0 + L * math.sin(math.radians(deg)), L * math.cos(math.radians(deg)))
    walls = [((0, 0), (10, 0), 0.2), ((10, 0), (10, 6), 0.2), ((10, 6), (0, 6), 0.2), ((0, 6), (0, 0), 0.2), (a, b, 0.1)]
    u = unary_union([LineString([p, q]).buffer(t / 2, cap_style=2, join_style=2) for p, q, t in walls])
    strokes = []
    for g in getattr(u, "geoms", [u]):
        for ring in [g.exterior] + list(g.interiors):
            st = R.stroke(list(ring.coords)[:-1], closed=True)
            st.layer = "W1"
            strokes.append(st)
    leaf = R.stroke([b, (b[0] - gap, b[1])])
    leaf.layer = "D"
    strokes.append(leaf)
    arcst = R.arc(b, gap, 90, 180)
    arcst.layer = "D"
    strokes.append(arcst)
    for i in range(12):
        st = R.stroke([(-5, -4 - 0.5 * i), (30, -4 - 0.5 * i)])
        st.layer = f"N{i}"
        strokes.append(st)
    runs = [TextRun(id="t0", text="SALON", box=(2, 3, 3, 3.2), height=0.2), TextRun(id="t1", text="ODA", box=(7, 3, 8, 3.2),
                                                                                    height=0.2)]
    return R.synthetic_page(strokes, runs)


@pytest.mark.parametrize("gap", [0.45, 0.55, 0.60])
def test_an_angled_partition_stopping_at_a_drawn_door_is_not_run_on_through_the_door(gap):
    page = _door_page(gap)
    prims = W.wall_primitives(page, 1.0)
    prims, _c = W.face_pair_walls(page, 1.0, prims)
    mask = W.wall_mask(page, prims, 1.0)
    ids = {i for p in prims for i in p.stroke_ids}
    rest = [s for s in page.strokes if s.id not in ids]
    ws, _info = W.walls_from_mask(mask, rest, "test.pdf", 1)
    _w, ops, _g, _o = O.gaps_and_openings(ws, rest, "test.pdf", 1)
    doors = [o for o in ops if o.kind == "door"]
    assert len(doors) == 1 and abs(float(doors[0].width) - gap) < 0.05, [(o.kind, o.width) for o in ops]
    ang = [w for w in ws if 2 < abs(math.degrees(math.atan2(w.end[1] - w.start[1], w.end[0] - w.start[0]))) % 90 < 88]
    assert ang and all(not any(r.get("metres", 0) > W.ANGLED_JOIN_M for r in (w.evidence or {}).get("run_on", []))
                       for w in ang)


def test_a_run_on_beyond_the_old_reach_needs_drawn_wall_material_along_it_and_no_door_arc():
    import numpy as np

    grid = W._Grid(0.0, 1.0, 0.01, 100, 100)
    m = np.zeros((100, 100), bool)
    m[49:52, 20:80] = True                                     # ink along y = 0.5 from x 0.2 to 0.8
    prm = W.rebuild_params()
    ok = W._run_ok(m, grid, [], prm)
    assert ok((0.3, 0.5), (0.7, 0.5))                           # along ink
    assert not ok((0.3, 0.5), (0.99, 0.5))                      # past the ink: a gap
    assert not ok((0.3, 0.7), (0.7, 0.7))                       # no ink at all
    arc = R.arc((0.5, 0.5), 0.3, 0, 90)
    assert not W._run_ok(m, grid, [arc], prm)((0.3, 0.5), (0.7, 0.5))   # a swing over the run
