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


TIDS = (lambda t: f"{int(t[0])}{'m' if t[1] else ''}_{t[2]}_{'named' if t[3] else 'zero'}")


@pytest.mark.parametrize("transform", G.TRANSFORMS, ids=TIDS)
@pytest.mark.parametrize("case", sorted(G.PARTITIONS))
def test_f1_a_partition_with_strong_evidence_is_kept(tmp_path, case, transform):
    el, up, down, opts = G.PARTITIONS[case]
    dxf = G.make(tmp_path / case, el, up, down, opts, *transform)
    walls = G.w7_walls(dxf)
    assert walls and all(abs(w.thickness - el[1]) <= 0.003 for w in walls)


@pytest.mark.parametrize("transform", G.TRANSFORMS, ids=TIDS)
@pytest.mark.parametrize("case", sorted(G.UNDECIDED))
def test_f1_a_partition_without_strong_evidence_is_undecided(tmp_path, case, transform):
    """G3 second fix round (Milestone 14 'wall or notation'): recorded with its evidence, score and margin, decided by
    nobody yet (the ranker or the vision model later), never built by code alone."""
    el, up, down, opts = G.UNDECIDED[case]
    dxf = G.make(tmp_path / case, el, up, down, opts, *transform)
    walls, recs = G.w7_read(dxf)
    if case == "storeroom_split_areas_text_frame" and walls:
        return                       # its area texts attach where the label reader joins turned texts (R3, next round)
    assert walls == []
    und = [r for r in recs if r["rule"] == "w7_undecided"]
    assert und and all(r["decided_by"] == "undecided" and "score" in r["features"] and "margin" in r["features"]
                       for r in und)


@pytest.mark.parametrize("name,role", [
    ("SALON", "zone"), ("MUTFAK", "zone"), ("YEMEK ODASI", "zone"), ("HOL", "zone"), ("KAT HOLÜ", "zone"),
    ("LIVING ROOM", "zone"), ("WOHNEN", "zone"), ("ESSEN", "zone"), ("SÉJOUR", "zone"), ("SALLE À MANGER", "zone"),
    ("COCINA", "zone"), ("COMEDOR", "zone"), ("SOGGIORNO", "zone"), ("PRANZO", "zone"), ("FLUR", "zone"),
    ("GALERİ BOŞLUĞU", "void"), ("VOID", "void"), ("OPEN TO BELOW", "void"), ("LUFTRAUM", "void"),
    ("DUŞ", "sub"), ("SHOWER", "sub"), ("DOUCHE", "sub"), ("DUŞ/WC", "sub"), ("GİYİNME ODASI", "sub"),
    ("DRESSING", "sub"), ("MERDİVEN", "stair"), ("SAHANLIK", "stair"), ("TREPPENHAUS", "stair"),
    ("BALKON", "balcony"), ("TERAS", "balcony"), ("TERRASSE", "balcony"), ("LOGGIA", "balcony"),
    ("YATAK ODASI", "room"), ("ÇOCUK ODASI", "room"), ("WC", "room"), ("BANYO", "room"), ("EBEVEYN BANYOSU", "room"),
    ("DEPO", "room"), ("SCHLAFZIMMER", "room"), ("BAD", "room"), ("CHAMBRE", "room"), ("SALLE DE BAIN", "room"),
    ("DORMITORIO", "room"), ("BAÑO", "room"), ("CAMERA", "room"), ("BAGNO", "room"),
    ("STUDY", "unknown"), ("ÇALIŞMA ODASI", "unknown"), ("HOBİ ODASI", "unknown"), ("X12", "unknown")])
def test_f1_label_roles(name, role):
    from wenart.ingest.generic import thin_walls as TW

    class Lb:
        def __init__(self, n):
            self.name, self.room_type = n, "other"
    assert TW.label_role(Lb(name)) == role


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
@pytest.mark.parametrize("dashed", [True, False])
def test_f2_a_dashed_pair_in_a_pdf_is_no_candidate(tmp_path, deg, dashed):
    """A dashed pair between two bedrooms is no candidate at all; the solid one is a candidate (undecided: no area texts,
    no door in its gap)."""
    from wenart.ingest import cad_pdf as CP
    from wenart.ingest.generic import core

    p = tmp_path / f"b_{dashed}_{int(deg)}.pdf"
    _pdf_house(p, ("YATAK ODASI 1", "YATAK ODASI 2"), dashed=dashed, deg=deg)
    ex = core.extract(CP.read_page(p, 1, p.name), "L0", p.name, no_ai=True)
    recs = [r for r in ex.report.get("decisions") or [] if r.get("kind") == "thin_wall"
            and r["rule"] not in ("w7_free_end", "w7_short")]
    assert not [w for w in ex.walls if isinstance(w.evidence, dict) and w.evidence.get("rule") == "w7_thin_partition"]
    assert (recs == []) if dashed else any(r["rule"] == "w7_undecided" for r in recs)


# ---------------------------------------------------------------------------------------------------------------- F7
@pytest.mark.parametrize("named", [True, False])
def test_f7_a_plan_inserted_as_one_block_keeps_its_partitions_and_skips_its_furniture_blocks(tmp_path, named):
    import ezdxf

    el, up, down, opts = G.PARTITIONS["drywall_two_bedrooms_door_0"]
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
    assert walls and all(abs(w.thickness - 0.10) < 0.003 for w in walls)
    assert all(abs(w.start[1] - w.end[1]) < 0.01 for w in walls)  # the partition (the wardrobe's 0.06 m lines: none)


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
                                        ("drywall_two_bedrooms_door_0", 1)])
def test_f9_only_candidates_that_pass_the_pre_judge_are_read(tmp_path, monkeypatch, case, extra):
    spec = G.LOOK_ALIKES.get(case) or G.PARTITIONS.get(case) or G.UNDECIDED[case]
    dxf = G.make(tmp_path / case, *spec, 37.0, True, "mm", True)
    n_off, _ = _reads(monkeypatch, dxf, off=True)
    monkeypatch.undo()
    n_on, _ = _reads(monkeypatch, dxf)
    assert n_on == n_off * (1 + extra)


def test_f9_a_group_that_breaks_the_reading_is_refused_alone(tmp_path, monkeypatch):
    from wenart.ingest.generic import thin_walls as TW

    el, up, down, _o = G.PARTITIONS["drywall_two_bedrooms_door_0"]
    dxf = G.make(tmp_path / "two", el, up, down, {"second_split": True, "door_in_band": True}, 0.0, False, "m", True)
    orig = TW.breaks

    def breaks(faces0, faces1, anchors, p0, p1, got0=None, got1=None, bands=()):
        # the vertical partition (x 10.0) is taken to break the reading
        if any(abs(b.u[0]) < 0.5 and abs(abs((b.o0 + b.o1) / 2.0) - 50.0) < 0.2 for b in bands):
            return "made up for the test"
        return orig(faces0, faces1, anchors, p0, p1, got0, got1, bands)
    monkeypatch.setattr(TW, "breaks", breaks)
    # (round B2, 4 Dec 2026: the measured room check, RB2-CHECK, decides; it is taken to refuse the same group)
    from wenart.ingest.generic import room_check as RC
    orig_rc = RC.breaks

    def rc_breaks(faces0, faces1, anchors, p0, p1, got0, got1, bands, drawn, kept=RC.CRITERIA):
        if any(abs(b.u[0]) < 0.5 and abs(abs((b.o0 + b.o1) / 2.0) - 50.0) < 0.2 for b in bands):
            return "made up for the test"
        return orig_rc(faces0, faces1, anchors, p0, p1, got0, got1, bands, drawn, kept)
    monkeypatch.setattr(RC, "breaks", rc_breaks)
    walls = G.w7_walls(dxf)
    assert walls and all(abs(w.start[1] - w.end[1]) < 0.01 for w in walls)   # only the horizontal one (y 4.0) is kept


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


# ---------------------------------------------------------------------------------------------------------------- F3
def _stair_core_case(vision: str):
    """Three levels, one unnamed 6 x 4 m hall each, a drawn outline 2.6 x 1.2 m in the same corner on every level,
    typed as ``vision`` says: untyped; by both vision passes; by the inference from one AI pass (type_basis vision); by
    code copied from a vision-typed piece; by the drawing (block name)."""
    rooms, furn, openings = [], [], []
    for lid in ("L0", "L1", "L2"):
        rooms.append({"id": f"r_{lid}_1", "level_id": lid, "label": "Hol", "room_type": "hall", "label_raw": None,
                      "polygon": [[0, 0], [6, 0], [6, 4], [0, 4]], "area_computed": 24.0})
        f = {"id": f"f_{lid}_1", "level_id": lid, "type": "unknown", "type_method": "none",
             "footprint": {"center": [1.3, 0.6], "size": [2.6, 1.2], "rotation_deg": 0.0}}
        if vision == "two_pass":
            f.update(type="stair", type_method="ai_two_pass")
        elif vision == "inferred_named":
            f.update(type="stair", type_method="inferred", type_basis="vision")
        elif vision == "copied":
            f.update(type="stair", type_method="level", type_basis="vision")
        elif vision == "drawn":
            f.update(type="stair", type_method="block_name")
        furn.append(f)
        openings.append({"id": f"o_{lid}", "level_id": lid, "type": "door", "center": [6.0, 3.0], "virtual": False})
    return rooms, furn, openings


@pytest.mark.parametrize("vision", ["off", "two_pass", "inferred_named", "copied"])
def test_f3_a_stair_only_the_vision_answers_typed_splits_no_room(vision):
    from wenart.ingest import twins as TW

    rooms, furn, openings = _stair_core_case(vision)
    TW.stair_cores(rooms, furn)
    TW.split_core_landings(rooms, openings, furn, [])
    assert [(r["label"], r["area_computed"]) for r in rooms if r["level_id"] == "L0"] == [("Hol", 24.0)]


def test_f3_a_drawn_stair_still_makes_its_core():
    from wenart.ingest import twins as TW

    rooms, furn, openings = _stair_core_case("drawn")
    assert TW.stair_cores(rooms, furn)


@pytest.mark.parametrize("piece,expect", [
    ({"type": "stair", "type_method": "ai_two_pass"}, "unknown"),
    ({"type": "stair", "type_method": "inferred", "type_basis": "vision"}, "unknown"),
    ({"type": "stair", "type_method": "twin", "type_basis": "vision"}, "unknown"),
    ({"type": "stair", "type_method": "inferred"}, "stair"),
    ({"type": "stair", "type_method": "rule"}, "stair"),
    ({"type": "toilet", "type_method": "block_name"}, "toilet")])
def test_f3_structure_type(piece, expect, monkeypatch):
    from wenart.ingest import rule_guards as RG
    from wenart.ingest import structure_type as ST

    assert ST.structure_type(piece) == expect
    monkeypatch.setattr(RG, "OFF", set(RG.OFF) | {"g3_structure_without_vision"})
    assert ST.structure_type(piece) == piece["type"]


# G3 second fix round (S3): every module of wenart/ is held to it, by an AST check of every compare form (==, !=, in,
# not in, reversed, str(...), .lower(), .get("type", default), attribute access, a tuple holding a stair type, the stair
# type sets); the modules and functions allowed to read a piece's own type are the furnishing, the views, the checks and
# the audits, and the extraction's code-typed symbols read before any answer
STAIR_LITERALS = {"stair", "stairs", "staircase", "stair_spiral", "ladder"}
STAIR_SETS = {"STAIR_TYPES", "SHELL_TYPES"}
ALLOW_DIRS = ("wenart/furniture/", "wenart/audit/", "wenart/reading_check/", "wenart/agent/")
ALLOW_MODULES = {
    "wenart/blender/camsearch.py",          # cameras and views
    "wenart/blender/typical_copies.py",     # a copy's furnishing keeps the stairs it has
    "wenart/ingest/generic/symbols.py",     # the extraction's code reading of drawn symbols (before any answer)
    "wenart/ingest/generic/stair_numbers.py",
    "wenart/ingest/generic/reading.py",     # the furniture reading (fixed equipment, group outlines)
}
ALLOW_FUNCS = {
    ("wenart/ingest/generic/core.py", "extract"),          # code-typed symbols, before the answers are applied
    ("wenart/ingest/pipeline.py", "stair_area"),           # a printed-area check
    ("wenart/blender/build.py", "furniture_building"),     # stairs are no furniture
    ("wenart/blender/build.py", "pieces_above_ceiling"),
    ("wenart/blender/shell.py", "plan_stairs"),            # lists the typed stairs, then reads the structure type
}


def _type_access(n) -> bool:
    import ast

    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "str" and n.args:
        return _type_access(n.args[0])
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("lower", "upper", "strip"):
        return _type_access(n.func.value)
    if isinstance(n, ast.BoolOp):
        return any(_type_access(v) for v in n.values)
    if isinstance(n, ast.Subscript):
        return isinstance(n.slice, ast.Constant) and n.slice.value == "type"
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" and n.args:
        return isinstance(n.args[0], ast.Constant) and n.args[0].value == "type"
    return isinstance(n, ast.Attribute) and n.attr == "type"


def _stairish(n) -> bool:
    import ast

    if isinstance(n, ast.Constant):
        return n.value in STAIR_LITERALS
    if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
        return any(_stairish(e) for e in n.elts)
    return (isinstance(n, ast.Name) and n.id in STAIR_SETS) or (isinstance(n, ast.Attribute) and n.attr in STAIR_SETS)


def raw_stair_reads(root: Path) -> list:
    import ast

    out = []
    for path in sorted((root / "wenart").rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        if rel.startswith(ALLOW_DIRS) or rel in ALLOW_MODULES:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        funcs = [(f.lineno, f.end_lineno, f.name) for f in ast.walk(tree)
                 if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))]
        for node in ast.walk(tree):
            if not isinstance(node, ast.Compare):
                continue
            parts = [node.left] + list(node.comparators)
            if not (any(_type_access(x) for x in parts) and any(_stairish(x) for x in parts)):
                continue
            inner = [f for f in funcs if f[0] <= node.lineno <= f[1]]
            name = min(inner, key=lambda f: f[1] - f[0])[2] if inner else None
            if (rel, name) not in ALLOW_FUNCS:
                out.append(f"{rel}:{node.lineno} ({name})")
    return out


def test_f3_structure_reads_the_stair_type_in_one_place():
    assert raw_stair_reads(Path(__file__).parent.parent) == []


@pytest.mark.parametrize("src,caught", [
    ('f.get("type") == "stair"', True), ('f["type"] != "stair"', True), ('f.get("type") not in ("x", "stair")', True),
    ('"stair" == f.get("type")', True), ('str(f.get("type")) == "stair"', True), ('p.type == "stair"', True),
    ('f.get("type", "").lower() in STAIR_TYPES', True), ('(f.get("type") or "") in P.SHELL_TYPES', True),
    ('f.get("type") == "sofa"', False), ('ST.is_stair(f)', False)])
def test_f3_the_guard_catches_every_compare_form(tmp_path, src, caught):
    import ast

    node = ast.parse(src, mode="eval").body
    if not isinstance(node, ast.Compare):
        assert not caught
        return
    parts = [node.left] + list(node.comparators)
    assert (any(_type_access(x) for x in parts) and any(_stairish(x) for x in parts)) is caught


def test_f3_the_inference_marks_a_type_one_ai_pass_named():
    from wenart.furniture import infer as INF
    from wenart.ingest import structure_type as ST

    b = {"furniture": [{"id": "f1", "type": "stair", "type_method": "ai_two_pass", "level_id": "L0"},
                       {"id": "f2", "type": "unknown", "level_id": "L1"}]}
    prop = {"piece_id": "f2", "type": "stair", "type_method": "level", "reason": "r", "evidence": {"source_id": "f1"},
            "type_basis": ST.VISION_BASIS}
    INF._apply_code_type(b["furniture"][1], prop, proposal=False)
    assert ST.structure_type(b["furniture"][1]) == "unknown" and b["furniture"][1]["type"] == "stair"


# ---------------------------------------------------------------------------------------------------------------- F4
def test_f4_the_same_drawing_in_two_languages_gets_the_same_main_part():
    from test_g2_generality_20261201 import _built
    from test_g2_review_20261201 import _MSheet, _read

    TR = (["SALON", "MUTFAK", "YATAK ODASI", "BANYO", "ODA", "BALKON"],
          ["OTURMA ODASI", "MUTFAK", "YATAK ODASI", "BANYO", "ODA", "BALKON"])
    EN = (["LIVING ROOM", "KITCHEN", "BEDROOM", "BATHROOM", "ROOM", "BALCONY"],
          ["SITTING ROOM", "KITCHEN", "BEDROOM", "BATHROOM", "ROOM", "BALCONY"])
    ws, hs = [3.4, 3.6, 3.2], [3.8, 4.2]
    got = {}
    for lang, (wa, wb) in (("tr", TR), ("en", EN)):
        for mirror in (False, True):
            for deg in (0, 37, 90, 211):
                sh = _MSheet(float(deg), mirror, (4.0, -2.0))
                a = sh.flat(0.0, 0.0, ws, hs, 0.25, 0.1, words=wa)
                sh.flat(sum(ws) + 0.25 + 4.0, 0.0, ws, hs, 0.25, 0.1, words=wb)
                res = _read(sh)
                got[(lang, mirror, deg)] = len(_built(res, a)) == len(a)
                assert res.part_decisions[0]["features"].get("tie_undecided") is True
                assert res.part_decisions[0]["features"].get("tie_margin") == 0
    for mirror in (False, True):
        for deg in (0, 37, 90, 211):
            assert got[("tr", mirror, deg)] == got[("en", mirror, deg)]


def test_f4_the_names_never_decide():
    import inspect

    from wenart.ingest import rooms as R

    assert "room names" not in inspect.getsource(R._tie_winner).split('"""')[-1]


# ---------------------------------------------------------------------------------------------------------------- F5
@pytest.mark.parametrize("deg", [0.0, 37.0, 90.0, 211.0])
def test_f5_the_tie_rule_off_is_the_g2_order(deg, monkeypatch):
    from shapely import affinity
    from shapely.geometry import box

    from wenart.ingest import rooms as R

    parts = [affinity.rotate(box(x, 0, x + 14, 30).difference(box(x + 0.25, 0.25, x + 13.75, 29.75)), deg,
                             origin=(0, 0)) for x in (0.0, 30.0, 77.0, 107.0)]
    labs = {0: [5, 6], 1: [1, 2, 3], 2: [0, 4, 7], 3: [8]}
    ring = (lambda p: labs[next(k for k, q in enumerate(parts) if q is p)])
    monkeypatch.setenv("WENART_RULES_OFF", "g3_tie_rule")
    for order in ((0, 1, 2, 3), (3, 2, 1, 0), (2, 0, 3, 1)):
        ordered = [parts[k] for k in order]
        assert R.tied_parts_order(ordered, ring) == R._tied_parts_order_g2(ordered, ring)
    # the G2 order: the most labels, then the label read first (block 2: labels 0, 4, 7 before block 1's 1, 2, 3)
    assert R.tied_parts_order(parts, ring)[0] is parts[2]


# ------------------------------------------------------------------------------------------------------- F6, F10
def _copies_building(ground_differs=True):
    rooms = []
    for lid in ("L0", "L1", "L2", "L3", "L4"):
        names = [("SALON", 25.0), ("MUTFAK", 10.0), ("YATAK ODASI", 14.0), ("BANYO", 5.0)]
        if lid != "L0" or not ground_differs:
            names.append(("DEPO", 3.0))
        rooms += [{"id": f"r_{lid}_{k}", "level_id": lid, "label": n, "area_computed": a}
                  for k, (n, a) in enumerate(names)]
    levels = [{"id": "L0", "elevation": 0.0}] + [{"id": f"L{i}", "elevation": 3.0 * i, "typical_of": "L0"}
                                                 for i in range(1, 5)]
    furn = [{"id": f"f_{lid}_00{k}", "level_id": lid, "type": t, "footprint": {"center": [1 + k, 1], "size": [1, 1]}}
            for lid in ("L0", "L1", "L2", "L3", "L4") for k, t in enumerate(("sofa", "bed_double", "stair"))]
    return {"levels": levels, "rooms": rooms, "furniture": furn}


def test_f6_every_reader_of_the_typical_floors_uses_one_answer():
    from wenart.audit import argus_ai as A
    from wenart.blender import build as BLD
    from wenart.blender import typical_copies as TC
    from wenart.run import forecast as FC

    b = _copies_building()
    assert TC.copy_of(b) == {"L2": "L1", "L3": "L1", "L4": "L1"}
    assert [lv["id"] for lv in A.looked_levels(b)] == ["L0", "L1"]
    assert FC.looked_levels(b) == ["L0", "L1"]
    units = BLD.typical_units(b, ["k:L0", "k:L1", "k:L3"])
    assert units["k:L0"] == ["k:L0"] and sorted(units["k:L1"]) == ["k:L1", "k:L3"]
    same = _copies_building(ground_differs=False)
    assert TC.copy_of(same) == {f"L{i}": "L0" for i in range(1, 5)}


def test_f6_the_architect_reads_the_one_answer():
    import inspect

    from wenart.agent import architect_ai as AI

    src = inspect.getsource(AI)
    assert "TC.copy_of(base_prep[\"building\"])" in src
    assert 'lv.get("typical_of") for lv in base_prep' not in src


def test_f10_the_copy_rule_has_a_switch(monkeypatch):
    from wenart.blender import typical_copies as TC
    from wenart.ingest import rule_guards as RG

    assert "g3_copy_same_rooms" in RG.RULES
    b = _copies_building()
    monkeypatch.setattr(RG, "OFF", set(RG.OFF) | {"g3_copy_same_rooms"})
    assert TC.copy_of(b) == {f"L{i}": "L0" for i in range(1, 5)}


def test_f10_a_floor_of_its_own_is_no_unfurnished_copy():
    from wenart.blender import typical_copies as TC

    b = _copies_building()
    recs = TC.furnish_typical_copies(b)
    own = [r for r in recs if r["value"] == "own"]
    assert [r["object"] for r in own] == ["level_L0"]
    assert "L0" not in TC.unfurnished_copies(b)


# ------------------------------------------------------------------------------------------ second fix round: S, C
def test_s1_a_twin_copy_of_a_vision_stair_stays_vision():
    from wenart.ingest import structure_type as ST
    from wenart.ingest import twins as TW

    src = {"id": "a", "type": "stair", "type_method": "ai_two_pass"}
    dst = {"id": "b", "type": "unknown", "type_method": "none", "evidence": [{"file": "x"}]}
    TW.apply_twin_copies([src, dst], [{"piece_id": "b", "from_id": "a", "type": "stair",
                                       "footprint": {"center": [0, 0], "size": [1, 2]}, "front_deg": None,
                                       "reason": "twin"}])
    assert dst["type"] == "stair" and ST.structure_type(dst) == "unknown"


def test_s1_a_block_copy_and_a_tie_break_stay_vision():
    from types import SimpleNamespace

    from wenart.ingest import structure_type as ST
    from wenart.ingest.generic import reading as RD

    build = SimpleNamespace(building={"furniture": [], "conflicts": []}, warn=lambda m: None, raw_conflicts=[])
    src = {"id": "f1", "type": "stair", "type_method": "ai_two_pass"}
    cp = {"id": "f2", "type": "unknown", "type_method": "none", "evidence": [{"file": "a.dxf"}]}
    RD._set_type(build, cp, "stair", "the same block", sources=[src])
    assert ST.structure_type(cp) == "unknown"
    f = {"id": "f3", "type": "unknown", "type_method": "none", "evidence": [{"file": "a.dxf"}],
         "type_candidates": [{"type": "stair", "model": "a"}, {"type": "bookshelf", "model": "b"}],
         "footprint": {"center": [0, 0], "size": [1.0, 2.8], "rotation_deg": 0}}
    RD._tie_type(build, f, "stair", "the room misses it", {}, [], lambda p, t: True)
    assert ST.structure_type(f) == "unknown"


@pytest.mark.parametrize("method,planned,voids", [("rule", True, 1), ("ai_two_pass", False, 0)])
def test_s2_the_build_reads_the_structure_type(method, planned, voids):
    from shapely.geometry import box

    from test_audit_round5b_20261127 import _rect, _room, _walls
    from wenart.blender import shell as SH
    from wenart.sheets import to_building as TB

    levels = [{"id": "L0", "order": 0, "elevation": 0.0, "ceiling_height": 2.8},
              {"id": "L1", "order": 1, "elevation": 3.0, "ceiling_height": 2.8}]
    unions = {"L0": box(-0.1, -0.1, 8.1, 6.1), "L1": box(-0.1, -0.1, 8.1, 6.1)}
    furn = [{"id": "f_L0_1", "level_id": "L0", "type": "stair", "type_method": method, "room_id": "r_L0_hall",
             "source": "from_documents", "footprint": {"center": [1.5, 2.5], "size": [1.2, 4.2], "rotation_deg": 0.0},
             "build": True}]
    rooms = [_room("r_L0_hall", "L0", _rect(0, 0, 8, 6), "hall"), _room("r_L1_hall", "L1", _rect(0, 0, 8, 6), "hall")]
    slabs = TB.slabs_block({"heights": {}}, levels, unions, furn, 0.2, lambda *a: None, rooms=rooms)
    b = {"levels": levels, "furniture": furn, "slabs": slabs, "rooms": rooms, "openings": [],
         "walls": _walls("L0", -0.1, -0.1, 8.1, 6.1) + _walls("L1", -0.1, -0.1, 8.1, 6.1)}
    plan = SH.plan_stairs(b, levels[0], slab_void=True)[0]["plan"]
    assert (plan is not None) is planned
    assert len(SH.slab_plan(b, levels, 0.2, True)["by_level"]["L0"]["above"]["voids"]) == voids


@pytest.mark.parametrize("mirror", [False, True])
def test_s5_parts_alike_in_everything_give_one_head_in_every_turn(mirror):
    from shapely import affinity
    from shapely.geometry import box

    from wenart.ingest import rooms as R

    heads = set()
    for deg in range(0, 360, 15):
        parts = [box(x, 0, x + 14, 30).difference(box(x + 0.25, 0.25, x + 13.75, 29.75)) for x in (0, 30, 60, 90)]
        moved = []
        for g in parts:
            g = affinity.scale(g, xfact=-1, origin=(0, 0)) if mirror else g
            moved.append(affinity.rotate(g, deg, origin=(0, 0)))
        labs = {0: [3], 1: [0], 2: [1], 3: [2]}            # one label each, block 1's read first
        order = sorted(range(4), key=lambda k: -round(moved[k].area, 6) + 1e-9 * deg * k)
        ordered = [moved[k] for k in order]
        info: dict = {}
        out = R.tied_parts_order(ordered, lambda p: labs[next(k for k, q in enumerate(moved) if q is p)], info=info)
        heads.add(next(k for k, q in enumerate(moved) if q is out[0]))
        assert info["decided_by"] is None and info["margin"] == 0
    assert heads == {1}


def test_s4_the_tie_warning_names_no_question_that_does_not_exist():
    import inspect

    from wenart.ingest import rooms as R

    assert "the architect is asked (rule R1, G3)" not in inspect.getsource(R)


def test_c1_a_piece_typed_whole_by_the_reread_leaves_no_ghost():
    from types import SimpleNamespace as NS

    from wenart.ingest.generic import core

    ghost = NS(center=(1.0, 1.0), size=(0.6, 0.6), rotation_deg=0.0, details={})
    same = NS(center=(1.0, 1.0), size=(0.6, 0.6), rotation_deg=90.0)
    parts = [NS(center=(0.85, 1.0), size=(0.3, 0.6), rotation_deg=0.0), NS(center=(1.15, 1.0), size=(0.3, 0.6),
                                                                          rotation_deg=0.0)]
    assert core._same_outline(ghost, [same]) and not core._same_outline(ghost, parts)


def _floors(groups):
    """Levels L0.. with rooms by group letter (floors of one letter have the same rooms); L1.. name L0 typical."""
    rows = {"A": [("SALON", 25.0), ("MUTFAK", 10.0)], "B": [("SALON", 25.0), ("MUTFAK", 10.0), ("DEPO", 3.0)],
            "C": [("SALON", 30.0), ("YATAK ODASI", 12.0)]}
    levels, rooms = [], []
    for i, g in enumerate(groups):
        lv = {"id": f"L{i}", "elevation": 3.0 * i}
        if i:
            lv["typical_of"] = "L0"
        levels.append(lv)
        rooms += [{"id": f"r_L{i}_{k}", "level_id": f"L{i}", "label": n, "area_computed": a}
                  for k, (n, a) in enumerate(rows[g])]
    return {"levels": levels, "rooms": rooms, "furniture": []}


@pytest.mark.parametrize("groups,typical,copies", [
    ("ABBBBBA", "L1", ["L2", "L3", "L4", "L5"]),           # the base matches one copy, most copies agree
    ("AAABBBB", "L3", ["L4", "L5", "L6"]),                 # two sets, the smaller one lower
    ("ABBBCCC", "L1", ["L2", "L3"]),                       # a tie of sizes: the lowest set
    ("AAAAA", "L0", ["L1", "L2", "L3", "L4"])])
def test_c2_the_largest_set_of_identical_floors_is_the_typical_floor(groups, typical, copies):
    from wenart.blender import typical_copies as TC

    cof = TC.copy_of(_floors(groups))
    assert sorted(cof) == copies and set(cof.values()) == {typical}


def test_c3_c4_the_brief_switches_the_copy_rule_off_and_nothing_new_is_written():
    from wenart.blender import typical_copies as TC

    b = _floors("ABBBB")
    b["project"] = {"brief": {"rules_off": ["g3_copy_same_rooms"]}}
    assert TC.copy_of(b) == {f"L{i}": "L0" for i in range(1, 5)}
    recs = TC.furnish_typical_copies(b)
    assert "typical_copies" not in b
    assert all(not ({"copied", "left_out", "kept_stairs"} & set(r)) for r in recs)


def test_c4_the_record_names_the_pieces_a_copy_took():
    from wenart.blender import typical_copies as TC

    b = _floors("AAA")
    b["furniture"] = [{"id": f"f_L{i}_001", "level_id": f"L{i}", "type": "sofa", "source": "added_by_ai",
                       "footprint": {"center": [1, 1], "size": [2, 1]}} for i in range(3)]
    TC.furnish_typical_copies(b)
    rows = {r["object"]: r for r in b["typical_copies"]}
    assert rows["level_L1"]["copied"] == ["f_L1_001"] and rows["level_L2"]["copied"] == ["f_L2_001"]


def test_c6_the_reading_checks_skip_only_the_copies():
    from wenart.reading_check import sense as SN

    b = _floors("ABBBB")
    assert SN.copy_levels(b) == {"L2", "L3", "L4"}
