"""G3, part 1, fix round (3 Dec 2026): the independent review's findings F1-F10 as tests.

F1 (W7 false walls): the review's look-alike families and this round's own, each written four ways (turned, mirrored,
in m / cm / mm, on named layers or everything on layer '0'): no wall; real partitions kept. F2: a PDF's dash array is
read. F7: a plan inserted as one block. F8: the width bounds at every whole degree. F9: a level is read again only for
candidates that pass the pre-judge, and a group that breaks the reading is refused alone. F3-F6, F10 below.
"""
from __future__ import annotations

import math
import sys
import warnings
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import _w7_lookalikes as G  # noqa: E402

warnings.filterwarnings("ignore")


# ---------------------------------------------------------------------------------------------------------------- F1
@pytest.mark.parametrize("transform", G.TRANSFORMS, ids=lambda t: f"{int(t[0])}{'m' if t[1] else ''}_{t[2]}_"
                                                                   f"{'named' if t[3] else 'zero'}")
@pytest.mark.parametrize("case", sorted(G.LOOK_ALIKES))
def test_f1_a_look_alike_is_never_a_wall(tmp_path, case, transform):
    el, up, down, opts = G.LOOK_ALIKES[case]
    dxf = G.make(tmp_path / case, el, up, down, opts, *transform)
    assert G.w7_walls(dxf) == []


@pytest.mark.parametrize("transform", G.TRANSFORMS, ids=lambda t: f"{int(t[0])}{'m' if t[1] else ''}_{t[2]}_"
                                                                   f"{'named' if t[3] else 'zero'}")
@pytest.mark.parametrize("case", sorted(G.PARTITIONS))
def test_f1_a_real_partition_is_kept(tmp_path, case, transform):
    el, up, down, opts = G.PARTITIONS[case]
    dxf = G.make(tmp_path / case, el, up, down, opts, *transform)
    walls = G.w7_walls(dxf)
    if case == "closed_kitchen_wall_layer" and not transform[3]:
        # on layer '0' with everything else, a closed kitchen's wall with no door on it and no area texts is drawn
        # exactly like a parapet between two zones of one open space (parapet_upper_door): refused, by design
        assert walls == []
        return
    assert walls and all(abs(w.thickness - el[1]) <= 0.003 for w in walls)


def test_f1_label_roles():
    from wenart.ingest.generic import thin_walls as TW

    class Lb:
        def __init__(self, name):
            self.name, self.room_type = name, None
    role = {n: TW.label_role(Lb(n)) for n in ("SALON", "MUTFAK", "YEMEK ODASI", "HOL", "ANTRE", "LIVING ROOM",
                                               "GALERİ BOŞLUĞU", "VOID", "OPEN TO BELOW", "DUŞ", "SHOWER",
                                               "YATAK ODASI", "WC", "BANYO", "DEPO", "STUDY", "DUŞ/WC")}
    assert {n for n, r in role.items() if r == "void"} == {"GALERİ BOŞLUĞU", "VOID", "OPEN TO BELOW"}
    assert {n for n, r in role.items() if r == "zone"} == {"SALON", "MUTFAK", "YEMEK ODASI", "HOL", "ANTRE",
                                                           "LIVING ROOM", "DUŞ", "SHOWER"}


@pytest.mark.parametrize("layer", ["KIRIS", "S-BEAM", "A-FLOR-HRAL", "A-WALL-PRHT", "ASMA TAVAN", "A-CLNG",
                                   "KORKULUK", "PARAPET", "PERDE RAYI", "A-FLOR-OVHD", "HIDDEN", "GIZLI"])
def test_f1_a_partial_height_layer_gives_no_candidate(layer):
    from wenart.ingest.generic import thin_walls as TW

    assert TW.partial_height_layer(layer) and TW._refused_layer(layer)
    assert not TW.wall_layer_of([layer])


@pytest.mark.parametrize("layers,expect", [(["DUVAR"], True), (["A-WALL"], True), (["SIVA", "DUVAR"], True),
                                           (["0"], False), ([None], False), (["DUVAR", "0"], False),
                                           (["KOLON"], False), (["PERDE"], False), (["A-WALL-PRHT"], False),
                                           (["MIMARI"], False)])
def test_f1_wall_layer_evidence(layers, expect):
    from wenart.ingest.generic import thin_walls as TW

    assert TW.wall_layer_of(layers) is expect
    assert TW.wall_layer_of(["MIMARI"], by_content={"MIMARI"}) is True


# ---------------------------------------------------------------------------------------------------------------- F2
def _pdf_house(path, labels, dashed, deg=0.0):
    from reportlab.lib.pagesizes import A3, landscape
    from reportlab.pdfgen import canvas
    from shapely.geometry import box
    from shapely.ops import unary_union

    K = 1000.0 / 50.0 / 25.4 * 72.0
    c = canvas.Canvas(str(path), pagesize=landscape(A3))
    ang = math.radians(deg)

    def P(x, y):
        X, Y = x * math.cos(ang) - y * math.sin(ang), x * math.sin(ang) + y * math.cos(ang)
        return (X * K + 300.0, Y * K + 250.0)
    W, H, to, xi = 12.0, 8.0, 0.25, 7.9
    mat = unary_union([box(0, 0, W, H).difference(box(to, to, W - to, H - to)), box(xi, to, xi + 0.15, H - to)])
    mat = mat.difference(box(1.0, -0.1, 1.9, to + 0.01)).difference(box(xi - 0.01, 2.0, xi + 0.16, 2.9))
    for g in getattr(mat, "geoms", [mat]):
        p = c.beginPath()
        for ring in [g.exterior] + list(g.interiors):
            pts = [P(*q) for q in list(ring.coords)[:-1]]
            p.moveTo(*pts[0])
            for q in pts[1:]:
                p.lineTo(*q)
            p.close()
        c.setFillGray(0.0)
        c.drawPath(p, stroke=1, fill=1, fillMode=0)
    c.setLineWidth(0.25)
    if dashed:
        c.setDash([6, 3], 0)
    for dy in (-0.05, 0.05):
        c.line(*P(to, 4.0 + dy), *P(xi, 4.0 + dy))
    c.setDash([], 0)
    c.setFont("Helvetica", 8)
    for t, (x, y) in ((labels[0], (3.0, 6.0)), (labels[1], (3.0, 2.0)), ("BANYO", (9.8, 4.0))):
        c.drawString(*P(x, y), t)
    c.setFont("Helvetica", 14)
    c.drawString(300, 120, "ZEMIN KAT PLANI")
    c.setFont("Helvetica", 9)
    c.drawString(300, 105, "OLCEK: 1/50")
    c.showPage()
    c.save()


def test_f2_the_pdf_reader_keeps_the_dash_array(tmp_path):
    from wenart.ingest import cad_pdf as CP

    p = tmp_path / "d.pdf"
    _pdf_house(p, ("YATAK ODASI 1", "YATAK ODASI 2"), dashed=True)
    page = CP.read_page(p, 1, p.name)
    dashed = [st for st in page.strokes if st.dash]
    assert len(dashed) == 2 and all(st.dash == (6.0, 3.0) for st in dashed)
    assert all(st.linetype is None for st in page.strokes)       # the other readers read as before


@pytest.mark.parametrize("deg", [0.0, 37.0])
@pytest.mark.parametrize("dashed,expect", [(True, 0), (False, 1)])
def test_f2_a_dashed_pair_in_a_pdf_is_no_partition(tmp_path, deg, dashed, expect):
    from wenart.ingest import cad_pdf as CP
    from wenart.ingest.generic import core

    p = tmp_path / f"b_{dashed}_{int(deg)}.pdf"
    _pdf_house(p, ("YATAK ODASI 1", "YATAK ODASI 2"), dashed=dashed, deg=deg)
    ex = core.extract(CP.read_page(p, 1, p.name), "L0", p.name, no_ai=True)
    rule = [w for w in ex.walls if isinstance(w.evidence, dict) and w.evidence.get("rule") == "w7_thin_partition"]
    assert len(rule) == expect


# ---------------------------------------------------------------------------------------------------------------- F7
@pytest.mark.parametrize("named", [True, False])
def test_f7_a_plan_inserted_as_one_block_keeps_its_partitions_and_skips_its_furniture_blocks(tmp_path, named):
    import ezdxf

    el, up, down, opts = G.PARTITIONS["drywall_two_bedrooms_0"]
    p = G.make(tmp_path / "blk", el, up, down, opts, 0.0, False, "m", named)
    doc = ezdxf.readfile(p)
    blk = doc.blocks.new("PLAN_XREF")
    msp = doc.modelspace()
    for e in list(msp):
        msp.unlink_entity(e)
        blk.add_entity(e)
    # a furniture block inside the plan block: a wardrobe drawn as two lines 0.06 m apart from wall to wall
    sofa = doc.blocks.new("DOLAP_X")
    for y in (5.47, 5.53):
        sofa.add_line((40.25, 25.0 + y), (47.9, 25.0 + y), dxfattribs={"layer": "0"})
    blk.add_blockref("DOLAP_X", (0, 0))
    msp.add_blockref("PLAN_XREF", (0, 0), dxfattribs={"layer": "0"})
    doc.saveas(p)
    walls = G.w7_walls(p)
    assert len(walls) == 1 and abs(walls[0].thickness - 0.10) < 0.003
    mid = [(w.start[1] + w.end[1]) / 2.0 for w in walls]
    assert all(abs(m - mid[0]) < 0.01 for m in mid)


# ---------------------------------------------------------------------------------------------------------------- F8
@pytest.mark.parametrize("t,expect", [(0.30, True), (0.302, True), (0.048, True), (0.05, True), (0.31, False),
                                      (0.045, False)])
def test_f8_the_width_bounds_hold_at_every_whole_degree(t, expect):
    from wenart.ingest.generic import thin_walls as TW

    bad = []
    for deg in range(0, 360):
        a = math.radians(deg)
        u = (math.cos(a), math.sin(a))
        n = (-u[1], u[0])
        off0 = 31.7 * n[0] - 12.3 * n[1]          # an offset of a turned drawing (far from the origin)
        d = (off0 + t) - off0
        if TW._width_in(d, TW.W7_WIDTH_M) is not expect:
            bad.append(deg)
    assert bad == []


@pytest.mark.parametrize("deg", [0.0, 37.0, 149.0, 211.0, 300.0])
@pytest.mark.parametrize("t", [0.30, 0.25])
def test_f8_a_pair_at_the_upper_bound_is_a_candidate_at_every_turn(tmp_path, deg, t):
    from wenart.ingest import dxf_generic as DG
    from wenart.ingest.generic import thin_walls as TW
    from wenart.ingest.generic import walls as W

    p = G.make(tmp_path / "w", ("pair", t, "0"), "LIVING", "KITCHEN", {}, deg, True, "m", False)
    page = DG.read_page(p, "plan.dxf")
    bands, _r = TW.candidates(page, page.units_to_m, W.wall_primitives(page, page.units_to_m))
    assert len(bands) == 1


# ---------------------------------------------------------------------------------------------------------------- F9
def _reads(monkeypatch, dxf, off=False):
    from wenart.ingest import dxf_generic as DG
    from wenart.ingest import rule_guards as RG
    from wenart.ingest.generic import core

    n = [0]
    orig = core.O.gaps_and_openings

    def count(*a, **k):
        n[0] += 1
        return orig(*a, **k)
    monkeypatch.setattr(core.O, "gaps_and_openings", count)
    if off:
        monkeypatch.setattr(RG, "OFF", set(RG.OFF) | {"w7_thin_partition"})
    ex = core.extract(DG.read_page(dxf, "plan.dxf"), "L0", "plan.dxf", no_ai=True)
    return n[0], ex


@pytest.mark.parametrize("case,extra", [("low_parapet_12cm", 0), ("void_rail_0", 0), ("parapet_upper_door", 0),
                                        ("drywall_two_bedrooms_0", 1)])
def test_f9_only_candidates_that_pass_the_pre_judge_are_read(tmp_path, monkeypatch, case, extra):
    spec = G.LOOK_ALIKES.get(case) or G.PARTITIONS[case]
    dxf = G.make(tmp_path / case, *spec, 37.0, True, "mm", True)
    n_off, _ = _reads(monkeypatch, dxf, off=True)
    monkeypatch.undo()
    n_on, _ = _reads(monkeypatch, dxf)
    assert n_on == n_off * (1 + extra)


def test_f9_a_group_that_breaks_the_reading_is_refused_alone(tmp_path, monkeypatch):
    from wenart.ingest.generic import thin_walls as TW

    el, up, down, _o = G.PARTITIONS["drywall_two_bedrooms_0"]
    dxf = G.make(tmp_path / "two", el, up, down, {"second_split": True}, 0.0, False, "m", True)
    orig = TW.breaks

    def breaks(faces0, faces1, anchors, p0, p1, got0=None, got1=None, bands=()):
        # the vertical partition (x 10.0) is taken to break the reading
        if any(abs(b.u[0]) < 0.5 and abs(abs((b.o0 + b.o1) / 2.0) - 50.0) < 0.2 for b in bands):
            return "made up for the test"
        return orig(faces0, faces1, anchors, p0, p1, got0, got1, bands)
    monkeypatch.setattr(TW, "breaks", breaks)
    walls = G.w7_walls(dxf)
    assert len(walls) == 1
    w = walls[0]
    assert abs(w.start[1] - w.end[1]) < 0.01                       # the horizontal one (y 4.0) is kept


def test_f9_groups_are_connected_bands():
    from wenart.ingest.generic import thin_walls as TW

    def band(x0, y0, x1, y1, t=0.1):
        L = math.hypot(x1 - x0, y1 - y0)
        u = ((x1 - x0) / L, (y1 - y0) / L)
        n = (-u[1], u[0])
        s0, s1 = x0 * u[0] + y0 * u[1], x1 * u[0] + y1 * u[1]
        o = x0 * n[0] + y0 * n[1]
        return TW.Band("0", u, n, s0, s1, o - t / 2, o + t / 2, [f"{x0},{y0}"])
    a, b, c = band(0, 0, 4, 0), band(4.05, 0, 4.05, 3), band(10, 0, 10, 3)
    parts = TW.groups([c, a, b])
    assert [len(g) for g in parts] == [2, 1] and parts[1][0] is c
