"""Round A (4 Dec 2026): layer-free reading by stroke roles (``wenart.ingest.generic.stroke_roles``). Generated-variation
tests (the user's rule of 30 Nov, lesson UL600; look-alikes in every family, the expected outcome computed from the
generator, never from the code under test).

Each scene is a small plan drawn on one silent layer ("0", "", a pen number, or no layer at all), in mm, cm or m, turned
and mirrored: hatched wall bands with their outlines, a window bundle in a wall gap closed by the jambs, a door swing
with its leaf, a stair's tread run between stringers, a bathtub box holding a drain circle and a table box. Look-alikes:
a hatch comb of equal-pitch lines with no jambs, three parallel lines with open ends, a tile grid, a column-size empty
box, a closet box set in a wall run and a room-sized floor hatch. The same scene on named layers is never touched; a
page mostly on named layers is returned as it is with every switch on. Pure, CPU only."""
from __future__ import annotations

import math
import os
import random

import pytest

from wenart.ingest.generic.model import GenericPage, Stroke

ALL_ON = ("stroke_roles,sr_window,sr_poche,sr_stair,sr_door,sr_fixture,sr_residue_pairs,framed_jamb_structure")
UNITS = (("mm", 0.001), ("cm", 0.01), ("m", 1.0))
N = 24


@pytest.fixture
def switches(monkeypatch):
    monkeypatch.setenv("WENART_RULES_ON", ALL_ON)
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    yield


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class Scene:
    """A plan (metres, local frame) with the expected role of every stroke it draws (None: left as it is)."""

    def __init__(self, rng: random.Random, k: int):
        self.rng = rng
        self.turn = [0.0, 37.0, rng.uniform(-90.0, 90.0)][k % 3]
        self.mirror = bool((k // 3) % 2)
        self.shift = (rng.uniform(-50, 50), rng.uniform(-50, 50))
        self.items: list = []          # (id, kind, pts, closed, hatch, expected role, arc)
        t = rng.choice([0.20, 0.25, 0.30])
        W, H = rng.uniform(8.0, 10.0), rng.uniform(6.0, 8.0)
        # outer walls: four hatched bands with their outlines; the south wall has a window gap and the west one a door
        wx0 = rng.uniform(2.0, 3.0)
        ww = rng.choice([1.0, 1.2, 1.5])
        dy0 = rng.uniform(2.0, 3.0)
        dw = rng.choice([0.8, 0.9, 1.0])
        bands = [(-t, -t, wx0, 0.0), (wx0 + ww, -t, W + t, 0.0), (-t, H, W + t, H + t),
                 (W, 0.0, W + t, H), (-t, 0.0, 0.0, dy0), (-t, dy0 + dw, 0.0, H)]
        for j, b in enumerate(bands):
            self.add(f"HATCH:W{j}#0", "polyline", _rect(*b), True, hatch=True, role="wall")
            self.add(f"LWPOLYLINE:O{j}", "polyline", _rect(*b), True, role="wall")
        # a window bundle across the gap: n lines over the wall's thickness, jambs drawn by the outlines
        n = rng.choice([3, 4])
        for j in range(n):
            y = -t + t * j / (n - 1)
            self.add(f"LINE:WIN{j}", "line", [(wx0, y), (wx0 + ww, y)], False, role="window")
        # a door swing hinged at the gap's lower jamb, opening into the room, its leaf drawn open
        hinge = (0.0, dy0)
        pts = [(hinge[0] + dw * math.cos(math.radians(90.0 - 90.0 * i / 16.0)),
                hinge[1] + dw * math.sin(math.radians(90.0 - 90.0 * i / 16.0))) for i in range(17)]
        self.add("ARC:D0", "arc", pts, False, role="door",
                 arc={"center": hinge, "radius": dw, "start_deg": 0.0, "end_deg": 90.0})
        self.add("LINE:L0", "line", [hinge, (hinge[0] + dw, hinge[1])], False, role="door")
        # a stair: treads at an even pitch between two stringers
        sx0, sy0 = W - 2.0, 1.0
        pitch = rng.choice([0.25, 0.28, 0.30])
        ntr = rng.choice([6, 8, 10])
        sw = rng.choice([0.9, 1.0, 1.1])
        for j in range(ntr):
            y = sy0 + pitch * j
            self.add(f"LINE:T{j}", "line", [(sx0, y), (sx0 + sw, y)], False, role="stair")
        top = sy0 + pitch * (ntr - 1)
        self.add("LINE:S0", "line", [(sx0, sy0), (sx0, top)], False, role="stair")
        self.add("LINE:S1", "line", [(sx0 + sw, sy0), (sx0 + sw, top)], False, role="stair")
        # a bathtub box with its drain, and a table box
        bx, by = 1.0, H - 1.2
        self.add("LWPOLYLINE:BATH", "polyline", _rect(bx, by, bx + 1.7, by + 0.75), True, role="sanitary")
        self.add("CIRCLE:DRAIN", "circle", [(bx + 0.2 + 0.03 * math.cos(a / 8 * math.pi), by + 0.37 +
                                             0.03 * math.sin(a / 8 * math.pi)) for a in range(17)], True,
                 role="sanitary")
        self.add("LWPOLYLINE:TABLE", "polyline", _rect(4.0, 3.0, 5.6, 3.9), True, role="furniture")
        # a shower tray: a box with its X, a shower tray's size
        tx, ty, ts = 3.0, H - 1.1, rng.choice([0.8, 0.9])
        self.add("LWPOLYLINE:TRAY", "polyline", _rect(tx, ty, tx + ts, ty + ts), True, role="sanitary")
        self.add("LINE:TX0", "line", [(tx, ty), (tx + ts, ty + ts)], False, role="sanitary")
        self.add("LINE:TX1", "line", [(tx + ts, ty), (tx, ty + ts)], False, role="sanitary")

    def add(self, sid, kind, pts, closed, hatch=False, role=None, arc=None):
        self.items.append((sid, kind, pts, closed, hatch, role, arc))

    def tf(self, p):
        x, y = p
        if self.mirror:
            x = -x
        c, s = math.cos(math.radians(self.turn)), math.sin(math.radians(self.turn))
        return (c * x - s * y + self.shift[0], s * x + c * y + self.shift[1])

    def page(self, unit_m: float = 1.0, layer="0", source_kind="dxf", extra=()) -> GenericPage:
        k = 1.0 / unit_m
        strokes = []
        for sid, kind, pts, closed, hatch, _role, arc in list(self.items) + list(extra):
            q = [tuple(v * k for v in self.tf(p)) for p in pts]
            a = None
            if arc is not None:
                c = self.tf(arc["center"])
                e0 = self.tf((arc["center"][0] + arc["radius"], arc["center"][1]))
                e1 = self.tf((arc["center"][0], arc["center"][1] + arc["radius"]))
                d0 = math.degrees(math.atan2(e0[1] - c[1], e0[0] - c[0])) % 360.0
                d1 = math.degrees(math.atan2(e1[1] - c[1], e1[0] - c[0])) % 360.0
                if self.mirror:
                    d0, d1 = d1, d0
                a = {"center": (c[0] * k, c[1] * k), "radius": arc["radius"] * k, "start_deg": d0, "end_deg": d1}
            lay = layer(sid) if callable(layer) else layer
            strokes.append(Stroke(id=sid, kind=kind, pts=q, closed=closed, layer=lay, arc=a,
                                  colour=(0.0, 0.0, 0.0) if lay is None else None))
        return GenericPage(file="plan.dxf", page=1, source_kind=source_kind, units="dxf", units_to_m=unit_m,
                           size=(100.0 * k, 100.0 * k), strokes=strokes)

    def expected(self) -> dict:
        return {sid: role for sid, _k, _p, _c, _h, role, _a in self.items}


def _roles(page) -> dict:
    from wenart.ingest.generic import stroke_roles as SR
    return {st.id: SR.pseudo_role(st.layer) for st in page.strokes}


# ------------------------------------------------------------------------------------------------ the roles
@pytest.mark.parametrize("k", range(N))
def test_every_motif_gets_its_role_on_a_silent_layer(k, switches):
    """Layer "0", "", a pen number or none; mm, cm or m; turned and mirrored: every motif's strokes get their role."""
    from wenart.ingest.generic import stroke_roles as SR
    rng = random.Random(4120 + k)
    sc = Scene(rng, k)
    unit = UNITS[k % 3][1]
    layer = ["0", "", "7", "PEN_3"][(k // 3) % 4]
    page = sc.page(unit, layer=layer)
    out, recs = SR.assign(page, unit)
    got = _roles(out)
    for sid, want in sc.expected().items():
        assert got[sid] == want, (sid, want, got[sid], k)
    assert SR.page_summary(recs)["silent_share"] == 1.0
    assert all(st.layer == layer for st in page.strokes), "the input page is never changed"


@pytest.mark.parametrize("k", range(6))
def test_pdf_strokes_without_a_layer_only_with_sr_pdf(k, switches, monkeypatch):
    from wenart.ingest.generic import stroke_roles as SR
    sc = Scene(random.Random(4300 + k), k)
    page = sc.page(1.0, layer=None, source_kind="cad_pdf")
    out, _recs = SR.assign(page, 1.0)
    assert out is page, "a vector PDF page is read as before without sr_pdf"
    monkeypatch.setenv("WENART_RULES_ON", ALL_ON + ",sr_pdf")
    out, _recs = SR.assign(page, 1.0)
    got = _roles(out)
    assert all(got[sid] == want for sid, want in sc.expected().items())
    assert {st.layer for st in out.strokes if got[st.id] == "window"} == {"§window"}


def test_the_rest_reads_the_pseudo_layers():
    """The layer-role gates read the role after '§' unedited; ``base_layer`` gives the drawing's own layer back."""
    from wenart.ingest import dxf_generic
    from wenart.ingest.generic import layer_names as LN
    for role in ("window", "door", "stair", "sanitary", "furniture", "wall", "structure"):
        for base in ("0", "", "7", "PEN_3"):
            name = f"{base}§{role}"
            assert LN.name_role(name) == role and LN.layer_role(name) == role and LN.layer_roles(name) == {role}
            assert LN.base_layer(name) == (base or None)
            assert dxf_generic.is_wall_hint_layer(name) == (role in ("wall", "structure"))
    assert LN.base_layer("DUVAR") == "DUVAR" and LN.base_layer(None) is None


# ------------------------------------------------------------------------------------------------ named layers
NAMES = {"wall": "DUVAR", "window": "PENCERE", "door": "KAPI", "stair": "MERDIVEN", "sanitary": "VITRIFIYE",
         "furniture": "MOBILYA"}


@pytest.mark.parametrize("k", range(6))
def test_named_layers_keep_their_reading_and_are_audited(k, switches):
    """The same scene on named layers: no stroke moves (a named layer keeps its reading); the audit finds every motif's
    geometry agreeing with its name (layer trust 1.0, no conflict record)."""
    from wenart.ingest.generic import stroke_roles as SR
    sc = Scene(random.Random(4400 + k), k)
    role_of = sc.expected()
    page = sc.page(1.0, layer=lambda sid: NAMES[role_of[sid]])
    out, recs = SR.assign(page, 1.0)
    assert [st.layer for st in out.strokes] == [st.layer for st in page.strokes]
    audit = SR.page_summary(recs)["audit"]
    assert audit["layer_trust"] == 1.0 and not audit["conflict"], audit
    assert not [r for r in recs if r.get("kind") == "stroke_role_conflict"]


@pytest.mark.parametrize("k", range(6))
def test_a_mixed_page_gives_its_silent_strokes_roles_never_a_wrong_one(k, switches):
    """Real drawings are mixed (windows and doors on "0" among named walls): every page is looked at; a silent stroke
    gets its own role or none, never another; the named strokes keep their layers."""
    from wenart.ingest.generic import stroke_roles as SR
    sc = Scene(random.Random(4500 + k), k)
    role_of = sc.expected()
    kinds = sorted(set(role_of.values()))
    zero = set(random.Random(k).sample(kinds, 2))                  # two kinds drawn on "0", the rest named
    page = sc.page(1.0, layer=lambda sid: "0" if role_of[sid] in zero else NAMES[role_of[sid]])
    out, recs = SR.assign(page, 1.0)
    got = _roles(out)
    for st0, st in zip(page.strokes, out.strokes):
        if st0.layer == "0":
            assert got[st.id] in (None, role_of[st.id]), (st.id, got[st.id], role_of[st.id])
        else:
            assert st.layer == st0.layer
    assert any(got[sid] for sid in role_of if role_of[sid] in zero and role_of[sid] != "wall"), zero


@pytest.mark.parametrize("k", range(6))
def test_a_window_drawn_on_a_wall_layer_is_a_conflict(k, switches, monkeypatch):
    """Window lines on the wall layer: the reading keeps the name (the strokes stay on DUVAR), the audit records a
    ``stroke_role_conflict`` (geometry window, name wall) and a layer trust under 1; only with ``sr_name_conflict`` are
    they left out of the wall face pairs."""
    from wenart.ingest.generic import stroke_roles as SR
    sc = Scene(random.Random(4600 + k), k)
    role_of = sc.expected()
    page = sc.page(1.0, layer=lambda sid: "DUVAR" if role_of[sid] == "window" else NAMES[role_of[sid]])
    out, recs = SR.assign(page, 1.0)
    wins = {sid for sid, r in role_of.items() if r == "window"}
    assert all(st.layer == "DUVAR" for st in out.strokes if st.id in wins)
    conf = [r for r in recs if r.get("kind") == "stroke_role_conflict"]
    assert conf and conf[0]["geometry_role"] == "window" and conf[0]["name_roles"] == ["wall"]
    assert set(conf[0]["members"]) <= wins and conf[0]["decided_by"] == "code" and "margin" in conf[0]
    assert SR.page_summary(recs)["audit"]["layer_trust"] < 1.0
    assert not SR.face_pair_skip(out)
    monkeypatch.setenv("WENART_RULES_ON", ALL_ON + ",sr_name_conflict")
    out2, _r = SR.assign(page, 1.0)
    assert SR.face_pair_skip(out2) == wins


def test_one_accessor_and_the_public_layers():
    """``stroke_role`` is the one accessor (role, role_source, the drawing's own layer); ``public_layers`` writes the
    drawing's own layer with role_source geometry wherever a pseudo-layer would leave the reader."""
    from wenart.ingest.generic import stroke_roles as SR
    assert SR.stroke_role("0§window") == ("window", "geometry", "0")
    assert SR.stroke_role("§door") == ("door", "geometry", None)
    assert SR.stroke_role("KAPI") == ("door", "name", "KAPI")
    assert SR.stroke_role("0") == (None, None, "0")
    b = {"walls": [{"evidence": [{"file": "a.dxf", "layer": "0§window", "method": "vector"}, {"layer": "DUVAR"}]}],
         "records": [{"layer": "7§stair"}]}
    assert SR.public_layers(b) == 2
    assert b["walls"][0]["evidence"][0] == {"file": "a.dxf", "layer": "0", "method": "vector",
                                            "role_source": "geometry", "geometry_role": "window"}
    assert b["walls"][0]["evidence"][1] == {"layer": "DUVAR"} and b["records"][0]["layer"] == "7"
    assert "§" not in str(b)


def test_master_switch_off_changes_nothing(monkeypatch):
    from wenart.ingest.generic import stroke_roles as SR
    monkeypatch.delenv("WENART_RULES_ON", raising=False)
    monkeypatch.setenv("WENART_RULES_OFF", "stroke_roles")
    page = Scene(random.Random(1), 0).page(1.0)
    assert SR.assign(page, 1.0) == (page, [])


# ------------------------------------------------------------------------------------------------ look-alikes
def _extra_lines(sid, lines):
    return [(f"LINE:{sid}{j}", "line", ln, False, False, None, None) for j, ln in enumerate(lines)]


@pytest.mark.parametrize("k", range(12))
def test_lookalikes_keep_their_layer(k, switches):
    """A hatch comb (equal-pitch lines, no jambs), three parallel lines with open ends, a tile grid, a column-size empty
    box, a closet set in a wall run and a room-sized floor hatch get no role; the scene's motifs keep theirs."""
    from wenart.ingest.generic import stroke_roles as SR
    rng = random.Random(4600 + k)
    sc = Scene(rng, k)
    unit = UNITS[k % 3][1]
    pitch = rng.choice([0.08, 0.10, 0.12])
    comb = _extra_lines("C", [[(3.0, 4.5 + pitch * j), (4.2, 4.5 + pitch * j)] for j in range(8)])
    loose = _extra_lines("P", [[(5.0, 5.0 + 0.1 * j), (6.4, 5.0 + 0.1 * j)] for j in range(3)])
    gx, gy, g = 1.0, 1.0, rng.choice([0.3, 0.4])
    grid = _extra_lines("G", [[(gx, gy + g * j), (gx + 1.6, gy + g * j)] for j in range(5)] +
                        [[(gx + g * j, gy), (gx + g * j, gy + 1.6)] for j in range(5)])
    col = [("LWPOLYLINE:COL", "polyline", _rect(6.5, 2.0, 6.85, 2.35), True, False, None, None)]
    W = max(p[0] for it in sc.items for p in it[2]) - 0.3
    closet = [("LWPOLYLINE:CLO", "polyline", _rect(3.0, 6.0, 4.2, 6.6), True, False, None, None)] + \
        _extra_lines("CW", [[(1.8, 6.0), (3.0, 6.0)], [(4.2, 6.0), (5.6, 6.0)]])
    floor = [("HATCH:F#0", "polyline", _rect(0.0, 0.0, W, 3.0), True, True, None, None)]
    # a column box filled by an exploded hatch (its diagonal pattern lines, no hatch left): material, never furniture
    hx, hy, hs = 5.0, 6.2, 0.5
    hatched = [("LWPOLYLINE:HCOL", "polyline", _rect(hx, hy, hx + hs, hy + hs), True, False, None, None)] + \
        _extra_lines("HL", [[(hx + 0.1 * j, hy + 0.005), (hx + 0.005, hy + 0.1 * j)] for j in range(2, 6)])
    # a column or shaft box with its X (narrower than a shower tray): no role
    cx_, cy_ = 6.5, 4.0
    xcol = [("LWPOLYLINE:XCOL", "polyline", _rect(cx_, cy_, cx_ + 0.4, cy_ + 0.4), True, False, None, None)] + \
        _extra_lines("XC", [[(cx_, cy_), (cx_ + 0.4, cy_ + 0.4)], [(cx_ + 0.4, cy_), (cx_, cy_ + 0.4)]])
    extra = comb + loose + grid + col + closet + floor + hatched + xcol
    page = sc.page(unit, extra=extra)
    out, recs = SR.assign(page, unit)
    got = _roles(out)
    for sid, *_ in extra:
        assert got[sid] is None, (sid, got[sid], k)
    for sid, want in sc.expected().items():
        assert got[sid] == want, (sid, want, got[sid], k)
    kinds = {r.get("undecided") for r in recs if r.get("kind") == "stroke_role" and r.get("role") is None}
    assert kinds, "the comb and the loose lines are recorded undecided, with their rivals"


# ------------------------------------------------------------------------------------------------ the records
def test_records_are_milestone_14_decisions(switches):
    from wenart.ingest.generic import stroke_roles as SR
    sc = Scene(random.Random(7), 1)
    out, recs = SR.assign(sc.page(0.01), 0.01)
    rows = [r for r in recs if r.get("kind") == "stroke_role"]
    assert rows and all(r["decided_by"] == "code" and "margin" in r and "why" in r and len(r["members"]) <= 50
                        for r in rows)
    assert out.stroke_roles == recs
    assert any("stroke roles (round A)" in w for w in out.warnings)


def test_the_switches_are_listed():
    from wenart.ingest import rule_guards as RG
    from wenart.ingest.generic import stroke_roles as SR
    for key in SR.SWITCHES + ("framed_jamb_structure", "stroke_linetype"):
        assert key in RG.RULES


def test_residue_layers_of_a_poche_page(switches):
    from wenart.ingest.generic import stroke_roles as SR
    from wenart.ingest.generic import thin_walls as TW
    out, _r = SR.assign(Scene(random.Random(3), 0).page(1.0), 1.0)
    assert SR.residue_wall_layers(out) == {"0"}
    assert TW.wall_layer_of(["0"], {"0"}) and not TW.wall_layer_of(["0"], set())


# ------------------------------------------------------------------------------------------------ the gap-log fix
def test_a_gap_entry_without_its_width_never_crashes_the_notes():
    """A held-out layer-0 drawing lost its building to KeyError 'width' in ``core.gap_rule_notes``: every rule entry
    with end points is noted, with its width or, logged as such, the end points' distance."""
    from wenart.ingest.generic import core as CO
    rng = random.Random(11)
    log = []
    for j in range(12):
        p0 = (rng.uniform(0, 9), rng.uniform(0, 9))
        p1 = (p0[0] + rng.uniform(0.6, 1.4), p0[1])
        e = {"kind": "misfit_swing", "rule": ["angled_door_misfit", "no_glass", "lined_gap"][j % 3], "p0": p0, "p1": p1}
        if j % 2:
            e["width"] = round(p1[0] - p0[0], 4)
        log.append(e)
    notes = CO.gap_rule_notes(log, [], (0.0, 0.0))
    text = " ".join(notes)
    assert "no width logged" in text and len(notes) == 3


def test_the_misfit_entry_carries_its_width():
    from wenart.ingest.generic import openings as O
    g = O.Gap("end", "h", 0.0, 0.2, 1.0, 1.9, [])
    e = O._misfit_entry(g, 0.0, ["ARC:1"])
    assert e["width"] == pytest.approx(0.9) and e["thickness"] == pytest.approx(0.2)


# ------------------------------------------------------------------------------------------------ the delivered switches
@pytest.mark.parametrize("k", range(4))
def test_by_default_only_doors_get_a_role_and_every_role_is_audited(k, monkeypatch):
    """The switches as delivered: on a layer-0 page only the door swings and leaves get a role (the window, stair and
    fixture motifs are staged: their precision on real named strokes is under the .90 gate); the audit of the named
    layers still runs every detector (a window drawn on the wall layer is a conflict)."""
    from wenart.ingest.generic import stroke_roles as SR
    monkeypatch.delenv("WENART_RULES_ON", raising=False)
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    sc = Scene(random.Random(4700 + k), k)
    role_of = sc.expected()
    out, _recs = SR.assign(sc.page(1.0), 1.0)
    got = _roles(out)
    assert {sid for sid, r in got.items() if r} == {sid for sid, r in role_of.items() if r == "door"}
    page = sc.page(1.0, layer=lambda sid: "DUVAR" if role_of[sid] == "window" else NAMES[role_of[sid]])
    _out, recs = SR.assign(page, 1.0)
    assert any(r.get("kind") == "stroke_role_conflict" and r.get("geometry_role") == "window" for r in recs)
