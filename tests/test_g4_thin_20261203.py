"""Round G4 (3 Dec 2026): thin partitions drawn as two unfilled lines, decided by drafting evidence.

Generated drawings (after ``tests/_w7_lookalikes.py``): a 12 x 8 m house, outer walls 0.25 m hatched on the wall layer;
an interior hatched wall at x 7.9..8.05 with a door into the right room at y 2.0..2.9; the entrance door in the bottom
wall at x 1.0..1.9. The thing under test is a pair of unfilled face lines along y = 4.0 from the outer wall's inner face
(x 0.25) to the interior wall's face (x 7.9), on the wall layer unless the case says otherwise. Options: a door in the
band (two spans and a swing, or two leaves), a door of its own into the upper space, a passage (the band stops short of
the interior wall), room labels, a height text beside the band, a second unfilled outer wall with a window.

Each drawing is written in the named ways of ``TRANSFORMS`` (0 deg in metres; 37 deg mirrored in mm; 90 deg in cm;
211 deg mirrored in metres) and, for the layer-0 control, with every entity on layer '0'.
"""
from __future__ import annotations

import math
from pathlib import Path

import ezdxf
import pytest
from shapely.geometry import box
from shapely.ops import unary_union

TRANSFORMS = [(0.0, False, "m"), (37.0, True, "mm"), (90.0, False, "cm"), (211.0, True, "m")]
TIDS = ["0m", "37mir_mm", "90cm", "211mir_m"]


def make(out: Path, w: float = 0.10, layer: str = "DUVAR", deg: float = 0.0, mirror: bool = False, unit: str = "m",
         door: str = "", upper_door: bool = False, passage: float = 0.0, labels=(None, None), cue: str = "",
         named: bool = True, whole_area: bool = False, lines3: bool = False, window_block: bool = False) -> Path:
    """Write ``out/plan.dxf``; ``door``: "" | "single" | "double" (in the band's gap at x 3.0..3.9)."""
    k = {"m": 1.0, "cm": 100.0, "mm": 1000.0}[unit]
    ins = {"m": 6, "cm": 5, "mm": 4}[unit]
    ang = math.radians(deg)

    def P(x, y):
        y = -y if mirror else y
        X, Y = x * math.cos(ang) - y * math.sin(ang), x * math.sin(ang) + y * math.cos(ang)
        return ((X + 40.0) * k, (Y + 25.0) * k)

    def L(name):
        return name if named else "0"

    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = ins
    for name in ("DUVAR", "KAPI", "YAZI", layer):
        if name != "0" and name not in doc.layers:
            doc.layers.add(name)
    msp = doc.modelspace()
    W, H, to, ti, xi = 12.0, 8.0, 0.25, 0.15, 7.9
    mat = unary_union([box(0, 0, W, H).difference(box(to, to, W - to, H - to)), box(xi, to, xi + ti, H - to)])
    mat = mat.difference(box(1.0, -0.1, 1.9, to + 0.01)).difference(box(xi - 0.01, 2.0, xi + ti + 0.01, 2.9))
    if upper_door:
        mat = mat.difference(box(4.0, H - to - 0.01, 4.9, H + 0.1))
    if window_block:
        mat = mat.difference(box(9.0, H - to - 0.01, 10.1, H + 0.1))
    for g in getattr(mat, "geoms", [mat]):
        pts = [P(*q) for q in list(g.exterior.coords)[:-1]]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": L("DUVAR")})
        h = msp.add_hatch(dxfattribs={"layer": L("DUVAR")})
        h.set_solid_fill()
        h.paths.add_polyline_path(pts, is_closed=True)
        for r in g.interiors:
            rp = [P(*q) for q in list(r.coords)[:-1]]
            msp.add_lwpolyline(rp, close=True, dxfattribs={"layer": L("DUVAR")})
            h.paths.add_polyline_path(rp, is_closed=True)

    def swing(hinge, r, a0, a1, leaf_end):
        c = P(*hinge)
        pts = [P(hinge[0] + r * math.cos(math.radians(a)), hinge[1] + r * math.sin(math.radians(a))) for a in (a0, a1)]
        s_, e_ = (math.degrees(math.atan2(q[1] - c[1], q[0] - c[0])) for q in pts)
        if mirror:
            s_, e_ = e_, s_
        msp.add_arc(c, r * k, s_, e_, dxfattribs={"layer": L("KAPI")})
        msp.add_line(c, P(*leaf_end), dxfattribs={"layer": L("KAPI")})
    swing((1.0, to), 0.9, 0, 90, (1.0, to + 0.9))
    swing((xi, 2.0), 0.9, 90, 180, (xi - 0.9, 2.0))
    if upper_door:
        swing((4.0, H - to), 0.9, 270, 360, (4.0, H - to - 0.9))
    y, x0, x1 = 4.0, to, xi - passage
    spans = [(x0, 3.0), (3.9, x1)] if door else [(x0, x1)]
    offs = (-w, 0.0, w) if lines3 else (-w / 2, w / 2)
    if window_block:
        # real18 form: a window symbol (frame and glass lines at a 3.75 cm pitch) drawn
        # in a small block in a gap of the outer wall at x 9.0..10.1 of the top wall
        blk = doc.blocks.new(name="SYM_1")
        o = P(0.0, 0.0)

        def Q(x, yy):
            px, py = P(x, yy)
            return (px - o[0], py - o[1])
        for dy, a, b in ((-0.0375, 9.0, 10.1), (0.0, 9.0, 10.1), (0.0375, 9.0, 10.1)):
            blk.add_line(Q(a, H - to / 2 + dy), Q(b, H - to / 2 + dy), dxfattribs={"layer": L(layer)})
        msp.add_blockref("SYM_1", o, dxfattribs={"layer": L(layer)})
        spans = []
    for a, b in spans:
        for dy in offs:
            msp.add_line(P(a, y + dy), P(b, y + dy), dxfattribs={"layer": L(layer)})
        for x in (a, b):                     # the jamb caps at a gap (none against the hatched walls)
            if to + 1e-6 < x < xi - 1e-6:
                msp.add_line(P(x, y - w / 2), P(x, y + w / 2), dxfattribs={"layer": L(layer)})
    if door == "single":
        swing((3.0, y), 0.9, 0, 90, (3.0, y + 0.9))
    elif door == "double":
        swing((3.0, y), 0.45, 0, 90, (3.0, y + 0.45))
        swing((3.9, y), 0.45, 90, 180, (3.9, y + 0.45))
    for j, (text, (tx, ty)) in enumerate(((labels[0], (3.0, 6.0)), (labels[1], (3.0, 2.0)))):
        if text:
            msp.add_text(text, dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": P(tx, ty)})
            if whole_area and j == 0:          # the area text of the whole left space, upright under the name
                lx, ly = P(tx, ty)
                msp.add_text(f"{(xi - to) * (H - 2 * to):.2f} m2", dxfattribs={"layer": L("YAZI"), "height": 0.15 * k,
                                                                             "insert": (lx, ly - 0.3 * k)})
    if cue:
        msp.add_text(cue, dxfattribs={"layer": L("YAZI"), "height": 0.09 * k, "insert": P(5.5, y + w / 2 + 0.1)})
    msp.add_text("YATAK ODASI", dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": P(9.8, 4.0)})
    msp.add_text("ZEMİN KAT PLANI", dxfattribs={"layer": L("YAZI"), "height": 0.25 * k, "insert": P(4.0, -2.0)})
    msp.add_text("ÖLÇEK:1/50", dxfattribs={"layer": L("YAZI"), "height": 0.15 * k, "insert": P(4.0, -2.5)})
    out.mkdir(parents=True, exist_ok=True)
    doc.saveas(out / "plan.dxf")
    (out / "brief.yaml").write_text("style: Modern\n")
    return out / "plan.dxf"


def read(dxf: Path) -> tuple:
    """``(walls rule W7 built, W7 decision records)`` (``core.extract``, no AI)."""
    from wenart.ingest import dxf_generic as DG
    from wenart.ingest.generic import core

    ex = core.extract(DG.read_page(dxf, "plan.dxf"), "L0", "plan.dxf", no_ai=True)
    walls = [w for w in ex.walls if isinstance(w.evidence, dict) and w.evidence.get("rule") == "w7_thin_partition"]
    recs = [r for r in (ex.report.get("decisions") or []) if r.get("kind") == "thin_wall"]
    return walls, recs


# kept by drafting evidence alone (no room label)
KEPT = {
    "door_single_no_labels": dict(door="single"),                          # G4-DOOR
    "door_double_no_labels": dict(door="double"),                          # G4-DOOR: two leaves
    "own_access_no_labels": dict(upper_door=True),                         # G4-DRAFT: each side its own door
    "own_access_A_WALL_12cm": dict(upper_door=True, w=0.12, layer="A-WALL"),
    "narrow_4cm_door": dict(door="single", w=0.04),                        # G4-NARROW
    "passage_upper_door": dict(upper_door=True, passage=0.9),              # G4-PASS: an open passage at its end
}
# never built: counter-evidence, a side without access, no drawn-as-walls evidence
NOT_BUILT = {
    "height_text_h90": dict(upper_door=True, cue="h=90"),
    "height_text_parapet": dict(upper_door=True, cue="PARAPET h:100"),
    "upper_side_no_access": dict(),                                        # one side has no door of its own
    "layer_0_own_access": dict(upper_door=True, layer="0"),                # not drawn as the drawing's walls
    "furniture_layer_door": dict(door="single", layer="MOBILYA"),
    "zones_own_access": dict(upper_door=True, labels=("SALON", "MUTFAK")), # two zones of one open space
    "shower_named_door": dict(door="single", labels=("DUŞ", "BANYO")),     # a part of a room on one side
    "stair_named_own_access": dict(upper_door=True, labels=("MERDİVEN", "HOL")),
    "balcony_named_own_access": dict(upper_door=True, labels=("BALKON", "SALON")),
    "split_labelled_room": dict(labels=("SALON", None)),                   # one labelled room split, no door between
    "split_labelled_room_own_doors": dict(upper_door=True, labels=("YATAK ODASI", None)),
    # the drawing measured the space whole: the area text matched without the band and no longer with it
    "whole_area_text_own_doors": dict(upper_door=True, labels=("YATAK ODASI 1", "YATAK ODASI 2"), whole_area=True),
    # the review of the regression set (real18, real14 L7): three parallel lines at a band's pitch (a duct, a window's
    # frame and glass) and a window symbol's lines inside a small block, both on the wall layer
    "three_lines_own_access": dict(upper_door=True, lines3=True, w=0.10),
    "three_lines_narrow_own_access": dict(upper_door=True, lines3=True, w=0.0375),
    "window_block_lines": dict(upper_door=True, window_block=True, door="single"),
}


@pytest.mark.parametrize("transform", TRANSFORMS, ids=TIDS)
@pytest.mark.parametrize("case", sorted(KEPT))
def test_g4_drafting_evidence_builds_the_partition(tmp_path, case, transform):
    deg, mir, unit = transform
    opts = dict(KEPT[case])
    walls, recs = read(make(tmp_path / case, deg=deg, mirror=mir, unit=unit, **opts))
    assert walls, (case, [(r["rule"], r["features"]) for r in recs])
    w = opts.get("w", 0.10)
    assert all(abs(x.thickness - w) <= 0.003 for x in walls)
    assert all("w7_thin_partition" == x.evidence.get("rule") for x in walls)


@pytest.mark.parametrize("transform", TRANSFORMS, ids=TIDS)
@pytest.mark.parametrize("case", sorted(NOT_BUILT))
def test_g4_counter_evidence_or_weak_evidence_builds_nothing(tmp_path, case, transform):
    deg, mir, unit = transform
    walls, recs = read(make(tmp_path / case, deg=deg, mirror=mir, unit=unit, **NOT_BUILT[case]))
    assert walls == [], (case, [(r["rule"], r["features"]) for r in recs])


@pytest.mark.parametrize("case", ["own_access_no_labels", "door_single_no_labels"])
def test_g4_everything_on_layer_0_is_not_drafting_evidence(tmp_path, case):
    """A drawing with every entity on layer '0' (a flattened export) says nothing of how its walls are drawn: no G4."""
    walls, _recs = read(make(tmp_path / case, named=False, **KEPT[case]))
    assert walls == []


def test_g4_undecided_records_carry_score_and_margin(tmp_path):
    """Two zones of one open space with their own doors: undecided (recorded with score and margin), not refused."""
    walls, recs = read(make(tmp_path / "z", upper_door=True, labels=("SALON", "MUTFAK")))
    assert walls == []
    und = [r for r in recs if r["rule"] == "w7_undecided"]
    assert und and all(r["decided_by"] == "undecided" and "score" in r["features"] and "margin" in r["features"]
                       for r in und)


def test_g4_counter_evidence_is_recorded(tmp_path):
    walls, recs = read(make(tmp_path / "c", upper_door=True, cue="h=90"))
    assert walls == [] and any(r["rule"] == "g4_counter_evidence" and r["final_answer"] == "notation" for r in recs)


@pytest.mark.parametrize("case", ["door_single_no_labels", "own_access_no_labels", "passage_upper_door",
                                  "narrow_4cm_door", "door_double_no_labels"])
def test_g4_switches_off_give_the_g3_reading(tmp_path, case, monkeypatch):
    """With every G4 key off (``WENART_RULES_OFF``) the reading is G3's: no label, no wall."""
    monkeypatch.setenv("WENART_RULES_OFF", "g4_thin_drafted,g4_thin_door,g4_thin_passage,g4_thin_narrow,"
                                           "g4_thin_window,g4_thin_edge")
    walls, recs = read(make(tmp_path / case, **KEPT[case]))
    assert walls == []
    assert not any(r["rule"] == "g4_counter_evidence" for r in recs)


@pytest.mark.parametrize("key,case", [("g4_thin_door,g4_thin_drafted", "door_single_no_labels"),
                                      ("g4_thin_drafted", "own_access_no_labels"),
                                      ("g4_thin_narrow", "narrow_4cm_door"),
                                      ("g4_thin_passage", "passage_upper_door")])
def test_g4_each_rule_has_its_own_switch(tmp_path, key, case, monkeypatch):
    monkeypatch.setenv("WENART_RULES_OFF", key)
    walls, _recs = read(make(tmp_path / case, **KEPT[case]))
    assert walls == []


def test_g4_low_height_text():
    from wenart.ingest.generic import thin_walls as TW

    for t in ("h=90", "h:100", "PARAPET h:100", "H=1.10", "Y:90", "h=0.90", "PARAPET", "Brüstung"):
        assert TW.low_height_text(t), t
    for t in ("K:90/210", "h=210", "H=2.40", "a:12.30m2", "YATAK ODASI", "P:120/150", "h=2100"):
        assert not TW.low_height_text(t), t


def test_g4_review_lookalikes_stay_unbuilt(tmp_path):
    """G3's look-alike families (``tests/_w7_lookalikes.py``) in their first two ways: no wall with the G4 rules on."""
    import _w7_lookalikes as LK

    for fam, (el, up, down, opts) in sorted(LK.LOOK_ALIKES.items()):
        for t in LK.TRANSFORMS[:2]:
            walls = LK.w7_walls(LK.make(tmp_path / f"{fam}_{int(t[0])}", el, up, down, opts, *t))
            assert walls == [], fam


def test_g4_edge_side_must_be_open_space():
    """Two bands side by side (a duct or a wall drawn with a middle line): each one's 'no face' side is the other band,
    not the outside (real14 L7 in the regression set): no edge evidence."""
    from wenart.ingest.generic import thin_walls as TW

    a = TW.Band("DUVAR", (0.0, 1.0), (-1.0, 0.0), 0.0, 1.2, 0.0, 0.25, ["a1", "a2"])
    b = TW.Band("DUVAR", (0.0, 1.0), (-1.0, 0.0), 0.0, 1.2, 0.25, 0.5, ["b1", "b2"])
    assert not TW._open_side(a, 0.5, False, [], {"bands": [a, b]})
    assert TW._open_side(a, 0.5, False, [], {"bands": [a]})
    assert TW._open_side(a, 0.5, True, [], {"bands": [a, b]})


def test_g4_on_wall_is_counter_evidence():
    """A band lying on a wall the reading built (its face lines or finish) is never a partition by G4."""
    from wenart import building as B
    from wenart.ingest.generic import thin_walls as TW
    from wenart.ingest.model import WallItem

    band = TW.Band("02", (1.0, 0.0), (0.0, 1.0), 8.0, 9.2, 12.42, 12.46, ["x/1", "x/2"])
    ev = B.evidence("p.dxf", "inferred", 0.6, rule="room_outlines")
    on = WallItem(start=(8.08, 12.49), end=(9.85, 12.49), thickness=0.12, box=[0, 0, 0, 0], entity="LW:1", evidence=ev)
    off = WallItem(start=(8.08, 13.49), end=(9.85, 13.49), thickness=0.12, box=[0, 0, 0, 0], entity="LW:2", evidence=ev)
    own = WallItem(start=(8.0, 12.44), end=(9.2, 12.44), thickness=0.04, box=[0, 0, 0, 0], entity="w7:x/1+x/2",
                   evidence=ev)
    assert TW.on_wall(band, [on]) and not TW.on_wall(band, [off]) and not TW.on_wall(band, [own])


def test_g4_two_pieces_of_one_band_are_no_multi_line():
    """Two pieces of one partition on one line (a T junction splits it; they share the continuous face line) keep
    their evidence; two bands side by side sharing a line are a multi-line symbol."""
    from wenart.ingest.generic import thin_walls as TW

    a = TW.Band("D", (1.0, 0.0), (0.0, 1.0), 0.0, 2.0, 0.0, 0.1, ["L1", "L2"])
    b = TW.Band("D", (1.0, 0.0), (0.0, 1.0), 2.1, 4.0, 0.0, 0.1, ["L1", "L3"])
    TW.multi_line([a, b])
    assert a.counter is None and b.counter is None
    c = TW.Band("D", (1.0, 0.0), (0.0, 1.0), 0.0, 2.0, 0.1, 0.2, ["L2", "L4"])
    TW.multi_line([a, c])
    assert a.counter and c.counter


def test_g4_symbol_block_lines_are_no_partition():
    """A band drawn wholly inside one small block instance (a window, door or furniture symbol) is the symbol's lines;
    a band of model-space lines or of the plan's large block is not affected."""
    from types import SimpleNamespace

    from wenart.ingest.generic import thin_walls as TW

    def st(i, pts):
        return SimpleNamespace(id=i, pts=pts)
    page = SimpleNamespace(strokes=[st("INSERT:AA/1", [(0.0, 0.0), (1.1, 0.0)]), st("INSERT:AA/2", [(0.0, 0.0375), (1.1, 0.0375)]),
                                    st("INSERT:PL/1", [(0.0, 5.0), (12.0, 5.0)]), st("INSERT:PL/2", [(0.0, 5.1), (12.0, 13.0)]),
                                    st("LINE:1", [(0.0, 9.0), (3.0, 9.0)]), st("LINE:2", [(0.0, 9.1), (3.0, 9.1)])])
    sym = TW.Band("02", (1.0, 0.0), (0.0, 1.0), 0.0, 1.1, 0.0, 0.0375, ["INSERT:AA/1", "INSERT:AA/2"])
    plan = TW.Band("02", (1.0, 0.0), (0.0, 1.0), 0.0, 12.0, 5.0, 5.1, ["INSERT:PL/1", "INSERT:PL/2"])
    msp = TW.Band("02", (1.0, 0.0), (0.0, 1.0), 0.0, 3.0, 9.0, 9.1, ["LINE:1", "LINE:2"])
    TW.symbol_block([sym, plan, msp], page, 1.0)
    assert sym.counter and plan.counter is None and msp.counter is None
