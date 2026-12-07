"""Round R26-B (7 Dec 2026): the sheet frame wins the wall-layer vote (real26's basement r3 and ground floor r4).

real26 draws its sheet frame as closed rectangles on one layer ('glass': a double line 0.20 m apart, a title strip below,
the same box as the drawing) and its walls as face lines on another ('DUVAR-1'). A rectangle round the whole plan closes in
every room label trivially: the vote chose the frame, one 576 m2 room of paper held every label and the drawn walls were
left out. The tests hold the rules (all geometry, no project, layer or block name):

(a) ``frame.frame_strokes``: closed rectangles that span the drawing, that nothing crosses and that (almost) nothing touches
    are a frame (double line and title strip with it); a building's outer walls carry doors, windows and partitions that
    end on them: not a frame; a plan with no frame has none;
(b) the wall-layer vote leaves the frame out (never a wall layer, never a room boundary) and says so in the evidence note;
    one face that holds every label is no evidence of separate rooms (``counted_rooms``);
(c) a plan with no frame reads as before; a hatch-comb plan reads as before;
(d) a closed polygon of a wall's size on a furniture layer is logged as a conflict, never silently dropped;
(e) a room larger than the plan's labelled rooms together is a paper room: the vote runs again without that layer, logged;
(f) the region features record the frame (``frame_layer``, ``frame_box``); ``core.extract`` drops its strokes.

Pure tests on fixtures built with the synthetic failure-class helpers; no pod.
"""
from __future__ import annotations

import ezdxf
import pytest

from wenart.ingest import dxf_generic
from wenart.ingest.generic import core as CORE
from wenart.ingest.generic import frame as FRM
from wenart.ingest.generic import walls as W
from wenart.ingest.generic.model import Stroke
from wenart.synthetic import failure_classes as FC
from wenart.synthetic.failure_classes import FailureProject, Label, Prim
from wenart.synthetic.failure_projects import BRIEF, GROUND, base_house

FRAME_LAYER = "glass"


def frame_prims(x0=-1.0, y0=-3.0, x1=13.0, y1=10.5, layer=FRAME_LAYER) -> list:
    """The real26 frame: an outer rectangle, an inner one 0.20 m inside, a title strip along the bottom edge."""
    o, i = 0.2, 0.2
    return [Prim("poly", layer, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True),
            Prim("poly", layer, [(x0 + i, y0 + i), (x1 - i, y0 + i), (x1 - i, y1 - i), (x0 + i, y1 - i)], closed=True),
            Prim("poly", layer, [(x0, y0), (x1, y0), (x1, y0 + 1.8), (x0, y0 + 1.8)], closed=True),
            Prim("poly", layer, [(x0 + o, y0 + o), (x1 - o, y0 + o), (x1 - o, y0 + 1.6), (x0 + o, y0 + 1.6)], closed=True)]


def basement(drop=("e3", "i6"), frame=True, ticks=0, areas=False):
    """The base flat with some walls not there (a basement: the north side is a retaining wall on another sheet) inside a
    sheet frame; ``ticks`` strokes of another layer touch the frame (not a frame then); ``areas``: area texts under the
    room labels."""
    plan = base_house()
    plan.walls = [w for w in plan.walls if w.id not in drop]
    plan.openings = [o for o in plan.openings if o.wall not in drop]
    sheet = [Prim(p.kind, p.layer, [(q[0] + 10.0, q[1] + 10.0) for q in p.pts], closed=p.closed) for p in frame_prims()] \
        if frame else []
    for k in range(ticks):
        x = 10.0 + 1.0 + 1.5 * k
        sheet.append(Prim("line", "OLCU", [(x, 10.0 - 3.0 - 0.5), (x, 10.0 - 3.0 + 0.05)]))
    if areas:
        for lb in list(plan.labels):
            plan.labels.append(Label("12,50 m2", (lb.at[0], lb.at[1] - 0.35), height=0.12))
    return FailureProject("x", "x", "x", "x", [plan], [GROUND], BRIEF, sheet_prims=sheet)


def read(tmp_path, project, name="plan.dxf"):
    path = tmp_path / name
    FC.write_dxf(project, path)
    return dxf_generic.read_page(str(path), name)


def vote(page):
    """``(prims, choice)`` of the page's wall-layer vote."""
    cap = {}
    orig = W.face_pair_walls

    def spy(*a, **k):
        out = orig(*a, **k)
        cap["choice"] = out[1]
        return out

    W.face_pair_walls = spy
    try:
        prims = W.wall_primitives(page, float(page.units_to_m or 0.01))
    finally:
        W.face_pair_walls = orig
    return prims, cap.get("choice", {})


def rect_stroke(sid, box, layer):
    x0, y0, x1, y1 = box
    return Stroke(id=sid, kind="polyline", pts=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True, layer=layer)


def line_stroke(sid, a, b, layer):
    return Stroke(id=sid, kind="line", pts=[a, b], layer=layer)


# ------------------------------------------------------------------------------------------------------------- (a)
def _sheet_strokes():
    out = [rect_stroke("F1", (0, 0, 2128, 3000), "glass"), rect_stroke("F2", (20, 20, 2108, 2980), "glass"),
           rect_stroke("F3", (0, 0, 2128, 180), "glass")]
    out += [line_stroke(f"W{k}", (200, 300 + 200 * k), (1800, 300 + 200 * k), "DUVAR") for k in range(10)]
    return out


def test_a_closed_rectangles_round_the_drawing_are_a_frame():
    found = FRM.frame_strokes(_sheet_strokes())
    assert len(found) == 1
    f = found[0]
    assert f["layer"] == "glass" and f["box"] == [0, 0, 2128, 3000] and f["method"] == "closed_rectangles"
    assert set(f["stroke_ids"]) == {"F1", "F2", "F3"} and f["crossings"] == 0     # the inner line and the strip go with it


def test_a_a_stroke_crossing_the_frame_means_no_frame():
    strokes = _sheet_strokes() + [line_stroke("X", (1000, -50), (1000, 500), "AKS")]
    assert FRM.frame_strokes(strokes) == []


def test_a_walls_with_openings_on_them_are_no_frame():
    """A building's outer walls (two closed rings, the faces) carry windows that end on them, as many as a house has."""
    strokes = [rect_stroke("O", (0, 0, 1200, 900), "DUVAR"), rect_stroke("I", (25, 25, 1175, 875), "DUVAR")]
    strokes += [line_stroke(f"w{k}", (100 + 200 * k, 0), (100 + 200 * k, 25), "PENCERE") for k in range(5)]
    strokes += [line_stroke(f"i{k}", (100 + 200 * k, 300), (400 + 200 * k, 300), "DUVAR") for k in range(3)]
    assert FRM.frame_strokes(strokes) == []


def test_a_a_plan_without_a_frame_has_none(tmp_path):
    page = read(tmp_path, base_house_project())
    assert FRM.frame_strokes(page.strokes) == []


def base_house_project():
    return FailureProject("x", "x", "x", "x", [base_house()], [GROUND], BRIEF)


# ------------------------------------------------------------------------------------------------------------- (b)
def test_b_the_frame_is_left_out_of_the_vote_and_the_drawn_walls_win(tmp_path):
    page = read(tmp_path, basement())
    prims, choice = vote(page)
    assert choice["used"] and choice["layer"] == "DUVAR"
    assert [f["layer"] for f in choice["frames"]] == [FRAME_LAYER]
    assert FRAME_LAYER not in [r["layer"] for r in choice["layers"]]
    assert "sheet frame left out" in choice["note"] and f"layer '{FRAME_LAYER}'" in choice["note"]
    assert prims and all(FRAME_LAYER not in p.entity for p in prims)
    assert "wall_layer_revote" not in choice


def test_b_without_the_frame_rule_the_frame_layer_closes_in_every_label(tmp_path, monkeypatch):
    """What the vote saw before: the frame layer closes in every label (one face holds all of them)."""
    page = read(tmp_path, basement())
    monkeypatch.setattr(FRM, "frame_strokes", lambda strokes: [])
    _prims, choice = vote(page)
    row = next(r for r in choice["layers"] if r["layer"] == FRAME_LAYER)
    assert row["closed_in"] == choice["labels"] and row["one_face"] is True and row["rooms"] == 0


def test_b_one_face_holding_every_label_is_no_separate_rooms():
    from shapely.geometry import Polygon

    ring = [Polygon([(0, 0), (10, 0), (10, 0.2), (0, 0.2)]), Polygon([(0, 0), (0.2, 0), (0.2, 10), (0, 10)]),
            Polygon([(0, 9.8), (10, 9.8), (10, 10), (0, 10)]), Polygon([(9.8, 0), (10, 0), (10, 10), (9.8, 10)])]
    anchors = [(2.0, 2.0), (7.0, 7.0)]
    assert W.separate_rooms(anchors, ring) == 1                  # unchanged: the count of faces holding a label
    assert W.encloses_all_labels(anchors, ring) and W.counted_rooms(anchors, ring) == 0
    part = ring + [Polygon([(5, 0), (5.2, 0), (5.2, 10), (5, 10)])]
    assert W.counted_rooms(anchors, part) == 2 and not W.encloses_all_labels(anchors, part)
    assert W.counted_rooms(anchors[:1], ring) == 1               # one label: nothing to part


def test_b_a_frame_that_touches_many_strokes_is_none(tmp_path):
    """Strokes of other layers that end on it make it a wall ring, not a frame (the vote keeps it as a candidate)."""
    page = read(tmp_path, basement(ticks=8))
    assert FRM.frame_strokes(page.strokes) == []


# ------------------------------------------------------------------------------------------------------------- (c)
def test_c_a_plan_with_no_frame_reads_as_before(tmp_path):
    page = read(tmp_path, basement(frame=False))
    _prims, choice = vote(page)
    assert choice["used"] and choice["layer"] == "DUVAR" and "frames" not in choice
    assert "sheet frame left out" not in choice["note"]


def test_c_the_whole_flat_reads_as_before(tmp_path):
    page = read(tmp_path, base_house_project())
    _prims, choice = vote(page)
    assert choice["layer"] == "DUVAR" and "frames" not in choice and choice["layers"][0]["rooms"] == 5


def test_c_a_hatch_comb_plan_reads_as_before(tmp_path):
    """Walls drawn as a hatch comb: a primitive of its own; the vote is not needed and no frame is found."""
    doc = ezdxf.new("R2000")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    for k in range(60):                              # a wall band 0.30 m wide: 60 lines 5 mm apart, 0.25 m long
        x = 1000 + 5 * k
        msp.add_line((x, 1000), (x, 1250), dxfattribs={"layer": "TARAMA"})
    path = tmp_path / "comb.dxf"
    doc.saveas(path)
    page = dxf_generic.read_page(str(path), "comb.dxf")
    assert FRM.frame_strokes(page.strokes) == []
    prims, choice = vote(page)
    assert prims and not choice.get("frames") and not choice.get("wall_layer_revote")


# ------------------------------------------------------------------------------------------------------------- (d)
def test_d_a_closed_thin_polygon_on_a_furniture_layer_is_a_logged_conflict(tmp_path):
    plan = base_house()
    box = lambda x, y: Prim("poly", "MOBILYA", [(x, y), (x + 3.0, y), (x + 3.0, y + 0.3), (x, y + 0.3)], closed=True)
    plan.prims += [box(1.0, 1.0), box(1.0, 6.5)]
    page = read(tmp_path, FailureProject("x", "x", "x", "x", [plan], [GROUND], BRIEF))
    before = len(page.warnings)
    W.wall_primitives(page, float(page.units_to_m or 0.01))
    found = [w for w in page.warnings[before:] if "thin_polygon_layer" in w]
    assert len(found) == 1 and "'MOBILYA'" in found[0] and "2 closed polygon(s)" in found[0]


def test_d_a_closed_thin_polygon_on_a_wall_layer_is_wall_material(tmp_path):
    plan = base_house()
    plan.prims += [Prim("poly", "DUVAR", [(1.0, 1.0), (4.0, 1.0), (4.0, 1.3), (1.0, 1.3)], closed=True)]
    page = read(tmp_path, FailureProject("x", "x", "x", "x", [plan], [GROUND], BRIEF))
    before = len(page.warnings)
    W.wall_primitives(page, float(page.units_to_m or 0.01))
    assert not [w for w in page.warnings[before:] if "thin_polygon_layer" in w]


# ------------------------------------------------------------------------------------------------------------- (e)
def test_e_a_paper_room_runs_the_vote_again_without_that_layer(tmp_path, monkeypatch):
    """The frame rule misses a frame that strokes touch (here: 8 ticks); its room is 140 m2 round six labels whose area
    texts say 75 m2: a room of paper, the vote runs again without the layer and logs it."""
    page = read(tmp_path, basement(drop=("e3", "i4", "i6"), ticks=8, areas=True))
    _prims, choice = vote(page)
    rv = choice.get("wall_layer_revote")
    assert rv is not None and rv["layer"] == FRAME_LAYER and rv["room_m2"] > rv["labelled_m2"] * W.PAPER_FACTOR
    assert "a room of paper" in rv["reason"] and rv["result"] == "no other layer decides: the vote stands"
    assert choice["layer"] == FRAME_LAYER                  # nothing else closes in the labels: the vote stands, logged


def test_e_the_vote_can_leave_layers_out(tmp_path):
    page = read(tmp_path, basement(ticks=8))
    _prims, choice = vote(page)
    assert choice["layer"] == FRAME_LAYER or choice["layers"][0]["layer"] == "DUVAR"
    prims, choice = (lambda c: (c[0], c[1]))(W.face_pair_walls(page, float(page.units_to_m or 0.01), [],
                                                               exclude_layers=frozenset({FRAME_LAYER})))
    assert choice["used"] and choice["layer"] == "DUVAR"
    assert "wall_layer_revote" in choice["note"] and FRAME_LAYER not in [r["layer"] for r in choice["layers"]]


def test_e_paper_room_needs_area_texts(tmp_path):
    page = read(tmp_path, basement(drop=("e3", "i4", "i6"), ticks=8, areas=False))
    _prims, choice = vote(page)
    assert choice["layer"] == FRAME_LAYER and "wall_layer_revote" not in choice


# ------------------------------------------------------------------------------------------------------------- (f)
def test_f_core_drops_the_frame_strokes_and_records_the_frame(tmp_path):
    page = read(tmp_path, basement())
    ex = CORE.extract(page, "L-1", "plan.dxf", no_ai=True)
    frames = ex.report.get("sheet_frames") or []
    assert [f["layer"] for f in frames] == [FRAME_LAYER] and frames[0]["method"] == "closed_rectangles"
    assert any("sheet frame drawn as" in n and "rule sheet_frame" in n for n in ex.notes)
    assert not any(isinstance(w.evidence, dict) and w.evidence.get("layer") == FRAME_LAYER for w in ex.walls)
    assert ex.walls, "the drawn walls are built"


def test_f_the_region_features_name_the_frame():
    from wenart.sheets import classify as CL
    from wenart.sheets.model import Ent, Region, Sheet
    from wenart.ingest.generic.model import GenericPage

    sheet = Sheet(id="s1", space="model", file="x.dxf", page=1,
                  generic_page=GenericPage(file="x.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=0.01,
                                           size=(1, 1)))
    strokes = _sheet_strokes()
    ents = [Ent(id=st.id, kind="LWPOLYLINE", layer=st.layer, box=st.bbox(), strokes=[st]) for st in strokes]
    region = Region(id="r1", file="x.dxf", sheet=sheet, box=(0, 0, 2128, 3000), geometry_box=(0, 0, 2128, 3000),
                    ents=ents, texts=[])
    f = CL.features(region, 0.01)
    assert f["frame_layer"] == "glass" and f["frame_box"] == [0, 0, 2128, 3000] and f["frame_size_m"] == [21.28, 30.0]


# ------------------------------------------------------------------------------------------------------------- (g)
def test_g_a_frame_ring_is_left_out_when_no_other_layer_decides_but_the_walls_lie_inside(tmp_path):
    """The wall layer closes in 4 of 6 labels only (under 70 %): no layer decides without the frame, but the frame layer
    voting with it is one ring holding every label in one face and the best wall layer lies well inside it: the frame
    is confirmed (logged ``frame_confirmed``), the vote stays undecided as it is without the frame, strokes go in core."""
    page = read(tmp_path, basement(drop=("e3", "i4", "i6")))
    _prims, choice = vote(page)
    assert not choice.get("used") and "frame_confirmed" in choice
    assert "left out" in choice["frame_confirmed"] and "ring" in choice["frame_confirmed"]
    assert [f["layer"] for f in page.frames_confirmed] == [FRAME_LAYER]


def test_g_a_rectangle_that_hugs_the_chosen_walls_is_the_building_outline(tmp_path):
    """A rectangle 0.3 m outside the walls (the plan's own outline on its own layer) is no frame: the walls lie under 1 m
    inside it. The vote keeps it as a candidate (logged) and drops nothing."""
    plan = base_house()
    sheet = [Prim(p.kind, p.layer, [(q[0] + 10.0, q[1] + 10.0) for q in p.pts], closed=p.closed)
             for p in frame_prims(-0.3, -0.3, 12.3, 9.3)]
    page = read(tmp_path, FailureProject("x", "x", "x", "x", [plan], [GROUND], BRIEF, sheet_prims=sheet))
    _prims, choice = vote(page)
    assert choice["frames_kept"]["frames"] and "building's outline" in choice["frames_kept"]["reason"]
    assert not page.frames_confirmed


def test_g_the_walls_inside_the_frame_confirm_it(tmp_path):
    page = read(tmp_path, basement())
    vote(page)
    assert [f["layer"] for f in page.frames_confirmed] == [FRAME_LAYER]
    assert page.frames_confirmed[0]["stroke_ids"]


# ------------------------------------------------------------------------------------------------------------- (h)
# Review of round R26-B (7 Dec 2026): the outer walls of an open plan are no frame; kept and re-vote decisions reach the reading
def _open_plan_with_core(tmp_path, windows=True, furniture=300):
    """A 10 x 8 m house whose outer wall is a closed double rectangle on one layer (the outermost stroke), a free-standing 2 x
    2 m core 3 m inside on another layer, labels, 3 windows, a door leaf and its swing, furniture strokes."""
    doc = ezdxf.new("R2000")
    doc.header["$INSUNITS"] = 5
    msp = doc.modelspace()
    for box in ((0, 0, 1000, 800), (25, 25, 975, 775)):
        x0, y0, x1, y1 = box
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": "OUTER"})
    for box in ((400, 300, 600, 500), (415, 315, 585, 485)):
        x0, y0, x1, y1 = box
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": "CORE"})
    for text, at in (("SALON", (150, 400)), ("WC", (500, 400)), ("MUTFAK", (800, 400))):
        msp.add_text(text, dxfattribs={"height": 15, "layer": "TXT", "insert": at})
    for k in range(furniture):
        msp.add_line((120 + 0.5 * k, 600), (120 + 0.5 * k, 700), dxfattribs={"layer": "FURN"})
    if windows:
        for x in (150, 650, 850):
            msp.add_line((x, 0), (x, 25), dxfattribs={"layer": "WIN"})
            msp.add_line((x + 100, 0), (x + 100, 25), dxfattribs={"layer": "WIN"})
            msp.add_line((x, 12), (x + 100, 12), dxfattribs={"layer": "WIN"})
    msp.add_line((200, 25), (200, 105), dxfattribs={"layer": "DOOR"})
    msp.add_arc((200, 25), 80, 0, 90, dxfattribs={"layer": "DOOR"})
    path = tmp_path / "open.dxf"
    doc.saveas(path)
    return dxf_generic.read_page(str(path), "open.dxf")


def test_h_the_outer_walls_of_an_open_plan_with_windows_and_a_door_are_no_frame(tmp_path):
    page = _open_plan_with_core(tmp_path)
    assert FRM.frame_strokes(page.strokes) == []                 # 3 windows, a door leaf and its swing touch the ring
    ex = CORE.extract(page, "L0", "open.dxf", no_ai=True)
    assert not ex.report.get("sheet_frames") and len(ex.walls) == 4
    assert {w.evidence.get("layer") for w in ex.walls} == {"OUTER"}


def test_h_a_door_swing_touching_the_ring_is_counted():
    strokes = [rect_stroke("F1", (0, 0, 1000, 800), "R"), rect_stroke("F2", (25, 25, 975, 775), "R")]
    strokes += [line_stroke(f"L{k}", (100 + k, 300), (100 + k, 400), "X") for k in range(10)]
    assert FRM.frame_strokes(strokes)                            # a frame: nothing touches it
    swing = Stroke(id="A1", kind="arc", pts=[(280, 25), (260, 60), (230, 90), (200, 105)], layer="D",
                   arc={"center": (200, 25), "radius": 80, "start_deg": 0, "end_deg": 90})
    leaf = line_stroke("D1", (200, 25), (200, 105), "D")
    tick = line_stroke("T1", (600, 25), (600, 5), "D")
    assert FRM.frame_strokes(strokes + [swing, leaf, tick]) == []     # three strokes touch the inner line: its walls


def test_h_a_ring_with_labels_outside_the_chosen_walls_is_kept_whatever_touches_it(tmp_path):
    """No window touches the ring (a plan of its outer wall only) but a label lies outside the only other walls (the core):
    a sheet frame bounds no labelled room, the ring stays the walls' candidate (logged) and the walls are built."""
    page = _open_plan_with_core(tmp_path, windows=False)
    ex = CORE.extract(page, "L0", "open.dxf", no_ai=True)
    assert not ex.report.get("sheet_frames") and len(ex.walls) >= 4
    assert any("sheet frame kept as a wall candidate" in n and "room labels" in n for n in ex.notes)


def test_h_the_kept_frame_reaches_the_notes_with_its_margin(tmp_path):
    plan = base_house()
    sheet = [Prim(p.kind, p.layer, [(q[0] + 10.0, q[1] + 10.0) for q in p.pts], closed=p.closed)
             for p in frame_prims(-0.3, -0.3, 12.3, 9.3)]
    page = read(tmp_path, FailureProject("x", "x", "x", "x", [plan], [GROUND], BRIEF, sheet_prims=sheet))
    ex = CORE.extract(page, "L0", "plan.dxf", no_ai=True)
    kept = [n for n in ex.notes if "sheet frame kept" in n]
    assert len(kept) == 1 and "building's outline" in kept[0] and "0.3" in kept[0] and FRAME_LAYER in kept[0]


def test_h_a_standing_revote_reaches_the_notes_with_its_areas(tmp_path):
    page = read(tmp_path, basement(drop=("e3", "i4", "i6"), ticks=8, areas=True))
    ex = CORE.extract(page, "L-1", "plan.dxf", no_ai=True)
    rv = [n for n in ex.notes if "wall_layer_revote" in n]
    assert len(rv) == 1 and "m2" in rv[0] and "the vote stands" in rv[0] and "a room of paper" in rv[0]


def test_h_the_thin_polygon_conflict_names_its_role_and_keeps_every_id(tmp_path):
    plan = base_house()
    box = lambda x, y: Prim("poly", "MOBILYA", [(x, y), (x + 3.0, y), (x + 3.0, y + 0.3), (x, y + 0.3)], closed=True)
    plan.prims += [box(1.0, 1.0), box(1.0, 6.5), box(5.0, 6.5), box(5.0, 7.5), box(6.5, 6.5)]
    page = read(tmp_path, FailureProject("x", "x", "x", "x", [plan], [GROUND], BRIEF))
    W.wall_primitives(page, float(page.units_to_m or 0.01))
    rec = [r for r in page.wall_records if r["kind"] == "thin_polygon_layer"]
    assert len(rec) == 1 and rec[0]["roles"] == ["furniture"] and rec[0]["count"] == 5 and len(rec[0]["stroke_ids"]) == 5
    assert any("whose name says furniture" in w for w in page.warnings)


def test_h_a_polygon_on_a_dimension_or_stair_layer_logs_no_conflict(tmp_path):
    plan = base_house()
    plan.prims += [Prim("poly", "OLCU", [(1.0, 1.0), (4.0, 1.0), (4.0, 1.3), (1.0, 1.3)], closed=True),
                   Prim("poly", "MERDIVEN", [(1.0, 2.0), (4.0, 2.0), (4.0, 2.3), (1.0, 2.3)], closed=True)]
    page = read(tmp_path, FailureProject("x", "x", "x", "x", [plan], [GROUND], BRIEF))
    W.wall_primitives(page, float(page.units_to_m or 0.01))
    assert not [w for w in page.warnings if "thin_polygon_layer" in w] and not page.wall_records


def test_h_core_keeps_the_block_frame_notes_when_a_free_frame_is_dropped(tmp_path, monkeypatch):
    page = read(tmp_path, basement())
    fake = {"entity": "INSERT:1", "block": "TITLE", "layer": "TB", "strokes": 3, "stroke_ids": [], "frame_box": [0, 0, 1, 1]}
    calls = {"n": 0}

    def once(p):
        calls["n"] += 1
        return [fake] if calls["n"] == 1 else []

    monkeypatch.setattr(CORE.FR, "frame_blocks", once)
    ex = CORE.extract(page, "L-1", "plan.dxf", no_ai=True)
    assert calls["n"] == 2                                       # the page was read again without the free frame
    assert any("sheet frame block INSERT:1" in n for n in ex.notes) and any("sheet frame drawn as" in n for n in ex.notes)
    assert [f.get("entity") or f.get("layer") for f in ex.report["sheet_frames"]] == ["INSERT:1", FRAME_LAYER]
