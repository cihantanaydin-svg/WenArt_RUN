"""Round A2 (4 Dec 2026): stroke roles learned from real drawings' own layer names (``wenart.ingest.generic.stroke_learn``
and its use in ``stroke_roles``). Generated-variation tests (lesson UL600: the expected outcome comes from the generator,
never from the code under test).

Each scene is a flattened plan on one silent layer ("0", "", a pen number or none), in mm, cm or m, turned and mirrored,
whose objects are block inserts as a CAD drawing keeps them: door blocks inserted at several places, a window block, a
furniture block, a toilet nested in a plan block, an anonymous symbol inserted four times, and the look-alikes: a column
block (a small squat box with its hatch) inserted six times, a building-size block inserted three times, a dimension block,
a one-letter block name ('d3', real13's table), and a door swing with its leaf inside an anonymous repeated block. The
same scene on named layers is never touched; the switches off give round A's roles; the private member lists never leave
the pass; the verifier accepts only the roles its model has on, at their thresholds; the committed model (if any) is
reproduced bit for bit from its committed table. Pure, CPU only."""
from __future__ import annotations

import math
import os
import random

import pytest

from wenart.ingest.generic.model import GenericPage, Stroke

UNITS = (("mm", 0.001), ("cm", 0.01), ("m", 1.0))
N = 18
WORDS = {"door": ["KAPI", "door", "Tuer", "porte", "fm-door1", "KAPI-90"],
         "window": ["PENCERE", "window", "fm-win1", "Fenster", "DOGRAMA_120", "cam"],
         "stair": ["merdiven", "STAIR", "treppe", "basamak"],
         "sanitary": ["klozet", "WC", "lavabo", "ebeveynlavabo", "klz1", "Dus-teknesi", "bathtub"],
         "furniture": ["masa", "YATAK 1", "Firin-2", "Evye-2", "sofa", "koltuk", "dolap"]}


@pytest.fixture
def defaults(monkeypatch):
    monkeypatch.delenv("WENART_RULES_ON", raising=False)
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    yield


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class Scene:
    """Block inserts (metres, local frame) with each stroke's expected role (None: no role from the blocks)."""

    def __init__(self, rng: random.Random, k: int):
        self.rng = rng
        self.turn = [0.0, 33.0, rng.uniform(-90.0, 90.0)][k % 3]
        self.mirror = bool((k // 3) % 2)
        self.shift = (rng.uniform(-40, 40), rng.uniform(-40, 40))
        self.items: list = []       # (id, kind, pts, closed, block, expected, arc)
        self.n = 0
        x = 0.0
        # door blocks at three places: a frame, a leaf and its swing
        name = rng.choice(WORDS["door"])
        for j in range(3):
            self.insert(name, f"D{j}", x, 0.0, "door", door=True)
            x += 2.0
        self.insert(rng.choice(WORDS["window"]), "W0", x, 0.0, "window", w=1.2, d=0.2, lines=3)
        x += 2.0
        self.insert(rng.choice(WORDS["furniture"]), "F0", x, 0.0, "furniture", w=1.6, d=0.9, lines=0, box=True)
        x += 2.5
        # a toilet nested in a plan block inserted once: the innermost named block decides; the plan's own lines none
        self.add("INSERT:P1/0", "line", [(x, 3.0), (x + 4.0, 3.0)], False, "PLAN", None)
        self.add("INSERT:P1/1/0", "polyline", _rect(x, 0.0, x + 0.4, 0.6), True, f"PLAN/{rng.choice(WORDS['sanitary'])}",
                 "sanitary")
        self.add("INSERT:P1/1/1", "circle", self.circle(x + 0.2, 0.35, 0.12), True,
                 "PLAN/" + self.items[-1][4].split("/")[1], "sanitary")
        x += 2.0
        # an anonymous symbol inserted four times (repeated: never wall faces)
        anon = "A$C" + "".join(rng.choice("0123456789abcdef") for _ in range(8))
        for j in range(4):
            self.insert(anon, f"S{j}", x, 0.0, "symbol", w=0.6, d=0.5, lines=2, box=True)
            x += 1.0
        # look-alikes: a column block (squat box with its hatch) inserted six times: never a symbol
        for j in range(6):
            self.add(f"INSERT:C{j}/0", "polyline", _rect(x, 0.0, x + 0.3, 0.3), True, "C30", None)
            self.add(f"INSERT:C{j}/1#0", "polyline", _rect(x, 0.0, x + 0.3, 0.3), True, "C30", None)
            x += 0.8
        # a building-size block (a flat) inserted three times: never a symbol
        for j in range(3):
            self.add(f"INSERT:B{j}/0", "polyline", _rect(x, 0.0, x + 6.0, 4.0), True, "DAIRE-TIP", None)
            x += 7.0
        # a one-letter name ('d3', a table) inserted once: no door, nothing
        self.add("INSERT:T1/0", "polyline", _rect(x, 0.0, x + 0.7, 0.7), True, "d3", None)
        x += 1.5
        # a door swing with its leaf inside an anonymous repeated block: the motif's door stays (a symbol never
        # overrides a geometric role)
        anon2 = "*U" + str(rng.randint(10, 99))
        for j in range(3):
            r = rng.choice([0.8, 0.9])
            self.add(f"INSERT:U{j}/0", "arc", self.arc_pts(x, 0.0, r), False, anon2, "door",
                     arc={"center": (x, 0.0), "radius": r})
            self.add(f"INSERT:U{j}/1", "line", [(x, 0.0), (x, r)], False, anon2, "door")
            x += 2.0

    def add(self, sid, kind, pts, closed, block, role, arc=None):
        self.items.append((sid, kind, pts, closed, block, role, arc))

    def circle(self, cx, cy, r):
        return [(cx + r * math.cos(t * math.pi / 8), cy + r * math.sin(t * math.pi / 8)) for t in range(17)]

    def arc_pts(self, cx, cy, r):
        return [(cx + r * math.cos(t * math.pi / 16), cy + r * math.sin(t * math.pi / 16)) for t in range(9)]

    def insert(self, name, key, x, y, role, w=0.9, d=0.1, lines=2, box=False, door=False):
        k = 0
        if door:
            r = self.rng.choice([0.8, 0.9, 1.0])
            self.add(f"INSERT:{key}/{k}", "arc", self.arc_pts(x, y, r), False, name, role,
                     arc={"center": (x, y), "radius": r})
            k += 1
            self.add(f"INSERT:{key}/{k}", "line", [(x, y), (x, y + r)], False, name, role)
            k += 1
            self.add(f"INSERT:{key}/{k}", "line", [(x - 0.05, y), (x + r + 0.05, y)], False, name, role)
            return
        if box:
            self.add(f"INSERT:{key}/{k}", "polyline", _rect(x, y, x + w, y + d), True, name, role)
            k += 1
        for j in range(lines):
            yy = y + d * (j + 1) / (lines + 1) if box else y + d * j / max(1, lines - 1)
            self.add(f"INSERT:{key}/{k}", "line", [(x, yy), (x + w, yy)], False, name, role)
            k += 1

    def tf(self, p):
        x, y = p
        if self.mirror:
            x = -x
        c, s = math.cos(math.radians(self.turn)), math.sin(math.radians(self.turn))
        return (c * x - s * y + self.shift[0], s * x + c * y + self.shift[1])

    def page(self, unit_m=1.0, layer="0") -> GenericPage:
        k = 1.0 / unit_m
        strokes = []
        for sid, kind, pts, closed, block, _role, arc in self.items:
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
            strokes.append(Stroke(id=sid, kind=kind, pts=q, closed=closed, layer=lay, block=block, arc=a))
        return GenericPage(file="plan.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=unit_m,
                           size=(400.0 * k, 400.0 * k), strokes=strokes)

    def expected(self) -> dict:
        return {sid: role for sid, _k, _p, _c, _b, role, _a in self.items}


def _roles(page) -> dict:
    from wenart.ingest.generic import stroke_roles as SR
    return {st.id: SR.pseudo_role(st.layer) for st in page.strokes}


# ------------------------------------------------------------------------------------------------ the block vote
@pytest.mark.parametrize("k", range(N))
def test_block_vote_and_symbols_on_flattened_pages(defaults, k):
    from wenart.ingest.generic import stroke_roles as SR
    rng = random.Random(20261204 + k)
    sc = Scene(rng, k)
    _name, unit = UNITS[k % 3]
    layer = ["0", "", "P7", None][k % 4]
    out, recs = SR.assign(sc.page(unit, layer), unit)
    got = _roles(out)
    for sid, want in sc.expected().items():
        assert got[sid] == want, (sid, want, got[sid])
    votes = [r for r in recs if r.get("rule") in ("sr_block_vote", "sr_block_symbol")]
    assert votes and all(r["kind"] == "stroke_role" and r["decided_by"] == "code" and r["members"] for r in votes)
    assert all("_idx" not in r for r in recs)          # the private member lists never leave the pass


@pytest.mark.parametrize("k", range(6))
def test_named_layers_untouched_and_switches_off_give_round_a(defaults, monkeypatch, k):
    from wenart.ingest.generic import stroke_roles as SR
    sc = Scene(random.Random(77 + k), k)
    named, _r = SR.assign(sc.page(1.0, "A-MOBILYA"), 1.0)
    assert all(st.layer == "A-MOBILYA" for st in named.strokes)
    monkeypatch.setenv("WENART_RULES_OFF", "sr_block_vote,sr_block_symbol")
    off, recs = SR.assign(sc.page(1.0, "0"), 1.0)
    got = _roles(off)
    # round A: only the door motif (arc and leaf) gives a role; no block evidence is read
    for sid, want in sc.expected().items():
        assert got[sid] in (None, "door"), (sid, got[sid])
    assert not [r for r in recs if r.get("rule") in ("sr_block_vote", "sr_block_symbol")]


@pytest.mark.parametrize("name,role", [(w, r) for r, ws in WORDS.items() for w in ws] + [
    ("d3", None), ("D90", None), ("W 120", None), ("A$C7972de8d", None), ("*U12", None), ("OLCU", None),
    ("YAZI-1", None), ("AKS", None), ("KOLON", "structure"), ("DUVAR", "wall"), ("", None), (None, None)])
def test_block_role_words(name, role):
    from wenart.ingest.generic import stroke_learn as SL
    assert SL.block_role(name) == role


def test_insert_levels():
    from wenart.ingest.generic import stroke_learn as SL
    st = Stroke(id="INSERT:4B/3/0", kind="line", pts=[(0, 0), (1, 0)], block="A/B")
    assert SL.insert_levels(st) == [("INSERT:4B", "A"), ("INSERT:4B/3", "B")]
    assert SL.insert_levels(Stroke(id="LINE:2F", kind="line", pts=[(0, 0), (1, 0)])) == []
    mi = Stroke(id="INSERT:4B[2]/3", kind="line", pts=[(0, 0), (1, 0)], block="A")
    assert SL.insert_levels(mi) == [("INSERT:4B[2]", "A")]


@pytest.mark.parametrize("layer,want", [("DUVAR", "other:wall"), ("SIVA", "other:wall"), ("KAPI", "door"),
                                        ("PENCERE", "window"), ("DENIZLIK", "window"), ("A-TEFRIS", "furniture"),
                                        ("S-TEF", "furniture"), ("merdiven", "stair"), ("OLCU", "other:dimension"),
                                        ("kapı-pencere", None), ("0", None), ("P7", None), (None, None)])
def test_label_of(layer, want):
    from wenart.ingest.generic import stroke_learn as SL
    assert SL.label_of(layer)[0] == want


# ------------------------------------------------------------------------------------------------ the verifier
def test_verdict_only_on_roles_at_their_threshold():
    from wenart.ingest.generic import stroke_learn as SL
    names = ["x"]
    model = {"kind": SL.KIND, "features": names, "mean": [0.0], "std": [1.0], "classes": list(SL.CLASSES),
             "coef": [[3.0], [0.0], [0.0], [0.0], [0.0], [-3.0]], "intercept": [0.0] * 6,
             "thresholds": {"window": 0.3, "stair": None}, "on": ["window"]}
    ok, s, m = SL.verdict(model, "window", {"x": 2.0})
    assert ok and s >= 0.3 and m > 0
    assert not SL.verdict(model, "window", {"x": -2.0})[0]
    assert not SL.verdict(model, "stair", {"x": 2.0})[0]               # no threshold: never
    assert not SL.verdict(dict(model, on=[]), "window", {"x": 2.0})[0]   # off in the model: never
    assert SL.verdict(None, "window", {"x": 2.0}) == (False, 0.0, 0.0)
    # the per-role form: a probability against the role's threshold
    binary = {"kind": SL.KIND, "form": SL.BINARY, "on": ["window"],
              "roles": {"window": {"features": names, "mean": [0.0], "std": [1.0], "coef": [2.0], "intercept": 0.0,
                                   "threshold": 0.8},
                        "stair": {"features": names, "mean": [0.0], "std": [1.0], "coef": [2.0], "intercept": 0.0,
                                  "threshold": 0.8}}}
    assert SL.verdict(binary, "window", {"x": 1.0})[0]                  # p = 0.88
    assert not SL.verdict(binary, "window", {"x": 0.5})[0]              # p = 0.73
    assert not SL.verdict(binary, "stair", {"x": 3.0})[0]               # off in the model
    assert not SL.verdict(binary, "furniture", {"x": 3.0})[0]           # no model for the role


def test_committed_model_reproduced_from_its_table():
    from wenart.reading_check import ranker as RK
    from wenart.ingest.generic import stroke_learn as SL
    model = RK.load_model(SL.KIND)
    table = RK.read_table(SL.KIND)
    if model is None:
        pytest.skip("no committed stroke_role model")
    assert table is not None
    if model.get("form") == SL.BINARY:
        import numpy as np
        for role, rm in model["roles"].items():
            t = table["roles"][role]
            X = np.array(t["rows"], dtype=np.float64).reshape(len(t["rows"]), len(t["features"]))
            y = np.array(t["labels"], dtype=np.float64)
            mean = X.mean(axis=0)
            std = np.where(X.std(axis=0) < 1e-12, 1.0, X.std(axis=0))
            coef, b0 = RK.fit_binary((X - mean) / std, y, np.ones(len(y)), l2=float(model["l2"]),
                                     iterations=int(model["iterations"]))
            assert t["features"] == rm["features"]
            assert [round(float(v), RK.ROUND) for v in mean] == rm["mean"], role
            assert [round(float(v), RK.ROUND) for v in std] == rm["std"], role
            assert [round(float(v), RK.ROUND) for v in coef] == rm["coef"], role
            assert round(float(b0), RK.ROUND) == rm["intercept"], role
        # a role is on only with a threshold and a precision of .90 or more both leave-one-project-out and
        # leave-one-group-out (a building or an office held out), each with enough right strokes
        from wenart.reading_check import stroke_role_train as TR
        for role in model.get("on") or ():
            assert TR.passes(model["roles"][role]), role
        assert not TR.passes(model["roles"]["window"])     # .917 by project, 0 of 248 by office: never on
        return
    again = RK.fit(table, iterations=int(model["iterations"]))
    for key in ("features", "mean", "std", "classes", "coef", "intercept"):
        assert again[key] == model[key], key
    # the committed model gives no role unless its leave-one-project-out precision reached .90 (its "on" list)
    for role in model.get("on") or ():
        assert (model.get("thresholds") or {}).get(role) is not None


def test_group_features_scale_free():
    """The same group drawn in mm and in m gives the same features (no unit, coordinate or colour in them)."""
    from wenart.ingest.generic import stroke_learn as SL
    from wenart.ingest.generic import stroke_roles as SR
    import time
    sc = Scene(random.Random(5), 1)
    feats = []
    for unit in (0.001, 1.0):
        page = sc.page(unit, "0")
        view = SR._View(page.strokes, unit, [True] * len(page.strokes), time.monotonic() + 60)
        ctx = SL.PageContext(view, page)
        idx = [i for i, st in enumerate(page.strokes) if st.id.startswith("INSERT:W0/")]
        feats.append(SL.group_features(ctx, idx, "window", None, "block"))
    a, b = feats
    assert set(a) == set(b)
    for key in a:
        assert a[key] == pytest.approx(b[key], rel=1e-6, abs=1e-6), key


def test_training_table_rows_label_by_name_with_names_stripped():
    """The training table of a page: the candidates are made with every layer name stripped (the block vote's rows are
    there) and each member carries the label its own layer name gives (never a synthetic or bench project: this is a
    generated scene for the test only)."""
    from wenart.reading_check import stroke_role_train as T
    sc = Scene(random.Random(11), 0)
    want = sc.expected()
    names = {"door": "KAPI", "window": "PENCERE", "furniture": "MOBILYA", "sanitary": "VITRIFIYE", "symbol": "MOBILYA"}
    page = sc.page(1.0, lambda sid: names.get(want.get(sid), "DUVAR"))
    rows, totals, _totals_m, _dropped = T.page_rows(page, 1.0)
    assert totals.get("door") and totals.get("window") and totals.get("other:wall")
    blocks = [r for r in rows if r["source"] == "block"]
    assert {r["role"] for r in blocks} >= {"door", "window", "furniture", "sanitary", "symbol"}
    for r in blocks:
        if r["role"] in ("door", "window"):
            assert {m[1] for m in r["members"]} == {r["role"]}, r["role"]
    assert all(m[2] >= 0 for r in rows for m in r["members"])


# ------------------------------------------------------------------------------------------------ fix round (review)
# Flattened drawings built with ezdxf (every entity on layer "0", objects as block inserts), read by the DXF adapter
# and the reader's page path (the stroke-role pass, core.extract), as the default switches deliver them and with the
# round-A2 switches off (round A). The house: 12 x 8 m, 0.25 m outer walls, an inner wall at x = 6 with a door.
HOUSE_L, HOUSE_W, HOUSE_T = 12.0, 8.0, 0.25
A2_OFF = "sr_block_vote,sr_block_symbol,sr_fixture_no_window"


def _house_doc(gaps_x=(), gaps_y=()):
    """An ezdxf drawing (metres) of the house's walls on layer "0" with gaps in its outer walls: ``gaps_x`` [(x0, x1,
    side)] in the bottom (side 0) or top (side 1) wall, ``gaps_y`` [(y0, y1, side)] in the left (0) or right (1) wall;
    the inner wall at x = 6 with a 0.9 m door (swing and leaf) at y 1..1.9; two room names."""
    import ezdxf

    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    L, W, T = HOUSE_L, HOUSE_W, HOUSE_T

    def run(lo, hi, cuts):
        cuts = sorted(cuts)
        pts, a = [], lo
        for c0, c1 in cuts:
            pts.append((a, c0))
            a = c1
        pts.append((a, hi))
        return [(p, q) for p, q in pts if q - p > 1e-6]

    for y, side, outer in ((0.0, 0, True), (T, 0, False), (W - T, 1, False), (W, 1, True)):
        lo, hi = (0.0, L) if outer else (T, L - T)
        for p, q in run(lo, hi, [(g0, g1) for g0, g1, s in gaps_x if s == side]):
            msp.add_line((p, y), (q, y), dxfattribs={"layer": "0"})
    for x, side, outer in ((0.0, 0, True), (T, 0, False), (L - T, 1, False), (L, 1, True)):
        lo, hi = (0.0, W) if outer else (T, W - T)
        for p, q in run(lo, hi, [(g0, g1) for g0, g1, s in gaps_y if s == side]):
            msp.add_line((x, p), (x, q), dxfattribs={"layer": "0"})
    for x in (5.925, 6.075):
        msp.add_line((x, T), (x, 1.0), dxfattribs={"layer": "0"})
        msp.add_line((x, 1.9), (x, W - T), dxfattribs={"layer": "0"})
    msp.add_arc((6.075, 1.0), 0.9, 0.0, 90.0, dxfattribs={"layer": "0"})
    msp.add_line((6.075, 1.0), (6.975, 1.0), dxfattribs={"layer": "0"})
    msp.add_text("SALON", dxfattribs={"layer": "0", "height": 0.3, "insert": (2.5, 4.0)})
    msp.add_text("YATAK ODASI", dxfattribs={"layer": "0", "height": 0.3, "insert": (8.0, 4.0)})
    return doc


def _read(doc, tmp_path, off=None, name="plan.dxf"):
    """``(page with roles, extraction)`` of an ezdxf drawing read through the DXF adapter and the reader's page path."""
    from wenart.ingest import dxf_generic as DG
    from wenart.ingest.generic import core
    from wenart.ingest.generic import stroke_roles as SR

    path = tmp_path / name
    doc.saveas(path)
    page = DG.read_page(path, name)
    old = os.environ.get("WENART_RULES_OFF")
    try:
        if off:
            os.environ["WENART_RULES_OFF"] = off
        else:
            os.environ.pop("WENART_RULES_OFF", None)
        out, _recs = SR.assign(page, page.units_to_m)
        ex = core.extract(out, "L0", name, no_ai=True, origin=(0.0, 0.0))
    finally:
        if old is None:
            os.environ.pop("WENART_RULES_OFF", None)
        else:
            os.environ["WENART_RULES_OFF"] = old
    return out, ex


def _kinds(ex):
    return sorted(o.kind for o in ex.openings)


@pytest.mark.parametrize("name", ["P1", "W-120", "P120x150", "A$C1BED2F3A", "FAFA", "PVC-120"])
def test_repeated_window_block_with_a_code_name_stays_windows(defaults, tmp_path, name):
    """Finding 1: a window block whose name says nothing, inserted three times in wall gaps, is a symbol (never wall
    faces) and still reads as three windows (a symbol is no fixture: its lines stay window lines)."""
    from wenart.ingest.generic import stroke_roles as SR
    doc = _house_doc(gaps_x=[(2.0, 3.2, 0), (8.0, 9.2, 0), (2.0, 3.2, 1)])
    blk = doc.blocks.new(name=name)
    for dy in (0.0, 0.1, 0.15, HOUSE_T):
        blk.add_line((0.0, dy), (1.2, dy), dxfattribs={"layer": "0"})
    for x in (0.0, 1.2):
        blk.add_line((x, 0.0), (x, HOUSE_T), dxfattribs={"layer": "0"})
    msp = doc.modelspace()
    for x, y in ((2.0, 0.0), (8.0, 0.0), (2.0, HOUSE_W - HOUSE_T)):
        msp.add_blockref(name, (x, y), dxfattribs={"layer": "0"})
    out, ex = _read(doc, tmp_path)
    roles = {SR.pseudo_role(st.layer) for st in out.strokes if st.block}
    assert roles == {"symbol"}
    assert _kinds(ex).count("window") == 3, _kinds(ex)
    assert "opening" not in _kinds(ex)


def _core_doc(name):
    """The house with a 3 x 5.2 m stair core drawn as one block (its 0.2 m walls, a 1 m door gap in its front wall,
    a flight of ten treads and a stringer) inserted once."""
    doc = _house_doc()
    blk = doc.blocks.new(name=name)
    t, T = 0.2, HOUSE_T
    for x in (4.0, 4.0 + t, 7.0 - t, 7.0):
        y_hi = 5.0 + (t if x in (4.0, 7.0) else 0.0)
        blk.add_line((x, T), (x, y_hi), dxfattribs={"layer": "0"})
    for y in (5.0, 5.0 + t):
        x_lo = 4.0 if y == 5.0 + t else 4.0 + t
        x_hi = 7.0 if y == 5.0 + t else 7.0 - t
        blk.add_line((x_lo, y), (5.0, y), dxfattribs={"layer": "0"})
        blk.add_line((6.0, y), (x_hi, y), dxfattribs={"layer": "0"})
    for j in range(10):
        blk.add_line((4.0 + t, 1.0 + 0.28 * j), (5.4, 1.0 + 0.28 * j), dxfattribs={"layer": "0"})
    blk.add_line((5.4, 1.0), (5.4, 1.0 + 0.28 * 9), dxfattribs={"layer": "0"})
    doc.modelspace().add_blockref(name, (0.0, 0.0), dxfattribs={"layer": "0"})
    return doc


def _core_walls(ex):
    return sum(math.dist(w.start, w.end) for w in ex.walls
               if 3.5 < (w.start[0] + w.end[0]) / 2 < 7.5 and (w.start[1] + w.end[1]) / 2 > 0.4
               and abs(w.thickness - 0.2) < 0.03)


@pytest.mark.parametrize("name", ["MERDIVEN", "STAIR-CORE", "TREPPENHAUS", "MERDIVEN DUVARI", "WC-TRAKT", "TOILETS",
                                  "MUTFAK", "B KANAT"])
def test_a_block_drawn_with_its_walls_keeps_its_walls(defaults, tmp_path, name):
    """Finding 2: a stair core, a toilet wing, a kitchen or a building wing drawn as one block with its walls keeps
    every wall the reading builds with the round-A2 switches off: a block over its role's size cap gets no vote
    (logged), the strokes that are a wall's faces are left out of a vote, and a building word names no role."""
    from wenart.ingest.generic import stroke_roles as SR
    out_a, ex_a = _read(_core_doc(name), tmp_path, off=A2_OFF)
    out, ex = _read(_core_doc(name), tmp_path, name="plan2.dxf")
    assert _core_walls(ex_a) > 9.0
    assert _core_walls(ex) == pytest.approx(_core_walls(ex_a), abs=0.05)
    walls_voted = {SR.pseudo_role(st.layer) for st in out.strokes if st.block and st.pts and
                   abs(st.pts[0][0] - st.pts[-1][0]) < 1e-6 and abs(st.pts[0][0] - 4.0) < 1e-6}
    assert walls_voted == {None}                   # the core's outer wall face line keeps no role


def test_a_room_block_over_its_cap_is_skipped_and_logged(defaults):
    """A 'TOILETS' or 'MUTFAK' block 3 x 6 m is a room, not a fixture: no stroke of it takes a role; the record says
    why."""
    from wenart.ingest.generic import stroke_roles as SR
    for name in ("TOILETS", "MUTFAK"):
        sts = []
        for k, (a, b) in enumerate((((0, 0), (3, 0)), ((3, 0), (3, 6)), ((3, 6), (0, 6)), ((0, 6), (0, 0)))):
            sts.append(Stroke(id=f"INSERT:R/{k}", kind="line", pts=[a, b], layer="0", block=name))
        sts.append(Stroke(id="INSERT:R/9", kind="polyline", pts=_rect(0.5, 0.5, 1.0, 1.2), closed=True, layer="0",
                          block=name))
        page = GenericPage(file="p.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=1.0, size=(10.0, 10.0),
                           strokes=sts)
        out, recs = SR.assign(page, 1.0)
        assert all(SR.pseudo_role(st.layer) is None for st in out.strokes), name
        skipped = [r for r in recs if r.get("rule") == "sr_block_vote" and r.get("role") is None]
        assert skipped and "no vote" in skipped[0]["why"], name


@pytest.mark.parametrize("name,role", [
    ("PIANO TERRA", None), ("PIANTA_PIANO_PRIMO", None), ("PianoTerra", None), ("A KANAT", None),
    ("HARPUSTA TASI", None), ("BORDUR TASI", None), ("OUTDOORS", None), ("PORTAL FRAME", None), ("PORTAL", None),
    ("SCALA_GRAFICA", None), ("ESCALA GRAFICA", None), ("SCALA 1:100", None), ("TABLE OF AREAS", None),
    ("BENCHMARK", None), ("TABLETTE", None), ("TABLEAU", None), ("SURME", None), ("SLIDING", None),
    ("SURME DOLAP", "furniture"), ("SLIDING-WARDROBE", "furniture"), ("A$C1BED2F3A", None), ("*U12", None),
    ("MERDIVEN DUVARI", None), ("KAPI PENCERE", None), ("LAVABO DOLABI", "sanitary"), ("Tür", "door"),
    ("ebeveynlavabo", "sanitary"), ("SCALA", "stair"), ("fm-door1", "door"), ("fm-win2", "window"),
    ("YATAK 1", "furniture"), ("Klozet-3", "sanitary"), ("merdiven", "stair"), ("KAPI-90", "door"),
    ("xref_1+1_B_PLAN$0$klozet1", "sanitary"), ("D BLOK_MERDİVEN_NK", "stair"), ("eb_banyo_ustdolap", "furniture"),
    ("XREF|KAPI-90", "door"), ("xref_1+1_B_TEXT$0$A$C301f9daf", None), ("A BLOK", None)])
def test_block_words_false_friends(name, role):
    """Finding 3: words that are also building or drawing words (an Italian floor, a Turkish wing or stone, a scale bar,
    a table of areas, a benchmark, a portal frame) and operation words alone give no role; object words keep theirs."""
    from wenart.ingest.generic import stroke_learn as SL
    assert SL.block_role(name) == role


def test_a_floor_plan_block_named_for_a_floor_keeps_its_walls(defaults, tmp_path):
    """Finding 3, end to end: the whole house inserted as one block 'PIANO TERRA' gives no stroke a role and reads the
    walls round A reads."""
    import ezdxf
    from wenart.ingest.generic import stroke_roles as SR
    house = _house_doc()
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6
    blk = doc.blocks.new(name="PIANO TERRA")
    for e in house.modelspace():
        if e.dxftype() in ("LINE", "ARC"):
            blk.add_entity(e.copy())
    doc.modelspace().add_blockref("PIANO TERRA", (0.0, 0.0), dxfattribs={"layer": "0"})
    out, ex = _read(doc, tmp_path)
    assert all(SR.pseudo_role(st.layer) in (None, "door") for st in out.strokes)
    _o, ex_a = _read(doc, tmp_path, off=A2_OFF, name="plan2.dxf")
    assert sum(math.dist(w.start, w.end) for w in ex.walls) == pytest.approx(
        sum(math.dist(w.start, w.end) for w in ex_a.walls), abs=0.05)


@pytest.mark.parametrize("kind", ["hatched shear wall", "bare shear wall band", "hatched L-column"])
def test_repeated_structure_blocks_are_never_symbols(defaults, tmp_path, kind):
    """Finding 4: a repeated shear-wall (0.25 x 2 m) or L-column (1.2 m) block standing in the outer walls is
    structure: never a symbol, so the outer walls stay closed (no opening at a shear wall)."""
    from wenart.ingest.generic import stroke_roles as SR
    if kind == "hatched L-column":
        gaps_x, gaps_y = [(5.0, 6.2, 0), (5.0, 6.2, 1)], [(3.0, 4.2, 0), (3.0, 4.2, 1)]
    else:
        gaps_x, gaps_y = [(5.0, 7.0, 0), (5.0, 7.0, 1)], [(3.0, 5.0, 0), (3.0, 5.0, 1)]
    doc = _house_doc(gaps_x=gaps_x, gaps_y=gaps_y)
    T = HOUSE_T
    for side in ("h", "v"):
        blk = doc.blocks.new(name=f"P1{side}")
        if kind == "hatched L-column":
            outline = [(0, 0), (1.2, 0), (1.2, T), (T, T), (T, 1.2), (0, 1.2)] if side == "h" else \
                [(0, 0), (T, 0), (T, 1.2), (0, 1.2)]
        else:
            outline = [(0, 0), (2.0, 0), (2.0, T), (0, T)] if side == "h" else [(0, 0), (T, 0), (T, 2.0), (0, 2.0)]
        blk.add_lwpolyline(outline, close=True, dxfattribs={"layer": "0"})
        if kind != "bare shear wall band":
            h = blk.add_hatch(dxfattribs={"layer": "0"})
            h.paths.add_polyline_path(outline, is_closed=True)
    msp = doc.modelspace()
    span = 1.2 if kind == "hatched L-column" else 2.0
    for x, y, side in ((5.0, 0.0, "h"), (5.0, HOUSE_W - T, "h"), (0.0, 3.0, "v"), (HOUSE_L - T, 3.0, "v"),
                       (5.0 + span + 0.5, HOUSE_W - T, "h")):
        msp.add_blockref(f"P1{side}", (x, y), dxfattribs={"layer": "0"})
    out, ex = _read(doc, tmp_path)
    assert not any(SR.pseudo_role(st.layer) == "symbol" for st in out.strokes)
    _o, ex_a = _read(doc, tmp_path, off=A2_OFF, name="plan2.dxf")
    assert _kinds(ex) == _kinds(ex_a)


def test_a_door_swing_in_a_fixture_block_stays_a_door(defaults):
    """A swing with its leaf inside a toilet block is a door (a hard rule): the block vote never overrides it."""
    from wenart.ingest.generic import stroke_roles as SR
    pts = [(0.8 + 0.8 * math.cos(math.radians(a)), 0.05 + 0.8 * math.sin(math.radians(a))) for a in range(90, 181, 10)]
    sts = [Stroke(id="INSERT:T/0", kind="arc", pts=pts, layer="0", block="TOILETTE",
                  arc={"center": (0.8, 0.05), "radius": 0.8, "start_deg": 90.0, "end_deg": 180.0}),
           Stroke(id="INSERT:T/1", kind="line", pts=[(0.8, 0.05), (0.8, 0.85)], layer="0", block="TOILETTE"),
           Stroke(id="INSERT:T/2", kind="polyline", pts=_rect(1.2, 1.0, 1.6, 1.6), closed=True, layer="0",
                  block="TOILETTE")]
    page = GenericPage(file="p.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=1.0, size=(10.0, 10.0),
                       strokes=sts)
    got = _roles(SR.assign(page, 1.0)[0])
    assert got == {"INSERT:T/0": "door", "INSERT:T/1": "door", "INSERT:T/2": "sanitary"}


def test_train_refuses_a_role_that_fails_by_office(tmp_path):
    """Finding 5: ``train`` switches a role on only when it reaches .90 both leave-one-project-out and
    leave-one-group-out; the committed window model (.917 by project, 0 of 248 by office) never passes."""
    from wenart.reading_check import stroke_role_train as TR
    ok = {"threshold": 0.9, "lopo": {"precision": 0.95, "correct": 50, "assigned": 52},
          "logo": {"precision": 0.92, "correct": 40, "assigned": 43}}
    assert TR.passes(ok)
    assert not TR.passes(dict(ok, logo={"precision": 0.0, "correct": 0, "assigned": 248}))
    assert not TR.passes(dict(ok, lopo={"precision": 0.95, "correct": 5, "assigned": 5}))
    assert not TR.passes(dict(ok, threshold=None))


def test_train_drops_a_refused_role_from_on(tmp_path, monkeypatch):
    from wenart.reading_check import stroke_role_train as TR
    good = {"threshold": 0.9, "lopo": {"precision": 0.95, "correct": 50, "assigned": 52},
            "logo": {"precision": 0.92, "correct": 40, "assigned": 43}}
    bad = dict(good, logo={"precision": 0.0, "correct": 0, "assigned": 248})
    monkeypatch.setattr(TR, "load", lambda tab: ([], {}, ["real01"]))
    monkeypatch.setattr(TR, "train_role", lambda rows, role, **kw: ((good if role == "door" else bad), {"rows": []}))
    model, _table = TR.train(tmp_path, ["window", "door"])
    assert model["on"] == ["door"]


# ------------------------------------------------------------------------------------------------ round A2b
# Named objects whose own lines pair like a wall (a backrest, a rail, a headboard, a shelf, glass lines, treads, a long
# counter) keep their vote and build no wall: a pair of the block counts as a wall's faces only when both its lines meet
# a wall (outside the block, or another wall pair of the block) and it is no run of parallels; a run (short side up to
# 1 m) may be long. The house of the fix-round tests; every object read against the empty house.
def _object_doc(kind, name):
    doc = _house_doc(gaps_x=[(2.0, 3.8, 0), (8.0, 9.8, 0), (2.0, 3.8, 1)] if kind == "window" else [])
    blk = doc.blocks.new(name=name)
    T = HOUSE_T

    def ln(a, b):
        blk.add_line(a, b, dxfattribs={"layer": "0"})

    def box(x0, y0, x1, y1):
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            ln(a, b)

    inserts = [(1.0, 2.0)]
    if kind == "sofa":                   # 2.2 x 0.9 m against the bottom wall: backrest 0.2, arms
        box(0, 0, 2.2, 0.9)
        ln((0.2, 0.2), (2.0, 0.2)); ln((0.2, 0.2), (0.2, 0.9)); ln((2.0, 0.2), (2.0, 0.9)); ln((1.1, 0.2), (1.1, 0.9))
        inserts = [(1.0, T)]
    elif kind == "wardrobe":             # 2.4 x 0.6 m in the bottom-left corner, hanging rail at 0.3
        box(0, 0, 2.4, 0.6)
        ln((0.05, 0.3), (2.35, 0.3))
        for x in (0.6, 1.2, 1.8):
            ln((x, 0.55), (x, 0.6))
        inserts = [(T, T)]
    elif kind == "bed":                  # 1.6 x 2.0 m, headboard 0.08 against the top wall
        box(0, 0, 1.6, 2.0)
        ln((0, 1.92), (1.6, 1.92)); ln((0.1, 1.5), (0.75, 1.5)); ln((0.85, 1.5), (1.5, 1.5)); ln((0, 0.6), (1.6, 0.6))
        inserts = [(8.0, HOUSE_W - T - 2.0)]
    elif kind == "bookcase":             # 2.0 x 0.3 m, free-standing and against the bottom wall
        box(0, 0, 2.0, 0.3)
        for x in (0.8, 1.6):
            ln((x, 0), (x, 0.3))
        inserts = [(1.0, 3.0), (8.0, T)]
    elif kind == "window":               # 1.8 m windows: frame lines at the faces, two glass lines, jambs
        for dy in (0.0, 0.1, 0.15, T):
            ln((0.0, dy), (1.8, dy))
        ln((0.0, 0.0), (0.0, T)); ln((1.8, 0.0), (1.8, T))
        inserts = [(2.0, 0.0), (8.0, 0.0), (2.0, HOUSE_W - T)]
    elif kind == "flight":               # a 1.6 m flight of 12 treads with stringers against the left wall
        for j in range(13):
            ln((0.0, 0.28 * j), (1.6, 0.28 * j))
        ln((0.0, 0.0), (0.0, 0.28 * 12)); ln((1.6, 0.0), (1.6, 0.28 * 12)); ln((0.8, 0.3), (0.8, 3.0))
        inserts = [(T, 2.0)]
    elif kind == "kitchen":              # a 5.4 m run 0.6 m deep along the bottom wall: counter, sink, hob, divisions
        ln((0, 0.6), (5.4, 0.6)); ln((0, 0), (0, 0.6)); ln((5.4, 0), (5.4, 0.6)); ln((0, 0.55), (5.4, 0.55))
        box(1.0, 0.1, 1.8, 0.5)
        ln((2.4, 0.05), (3.0, 0.05)); ln((3.0, 0.05), (3.0, 0.55)); ln((2.4, 0.05), (2.4, 0.55))
        x = 0.6
        while x < 5.3:
            ln((x, 0.0), (x, 0.55))
            x += 0.6
        inserts = [(0.3, T)]
    msp = doc.modelspace()
    for x, y in inserts:
        msp.add_blockref(name, (x, y), dxfattribs={"layer": "0"})
    return doc


def _wall_length(ex):
    return round(sum(math.dist(w.start, w.end) for w in ex.walls), 2)


@pytest.mark.parametrize("kind,name,role", [("sofa", "KANEPE", "furniture"), ("sofa", "SOFA PLAN", "furniture"),
                                            ("wardrobe", "DOLAP", "furniture"), ("bed", "YATAK", "furniture"),
                                            ("bookcase", "KITAPLIK", "furniture"), ("window", "PENCERE", "window"),
                                            ("flight", "MERDIVEN", "stair"), ("kitchen", "MUTFAK", "furniture")])
def test_named_objects_keep_their_vote_and_build_no_wall(defaults, tmp_path, kind, name, role):
    """Round A2b: every stroke of a named sofa, wardrobe (in a corner), bed, bookcase, a 1.8 m window, a 1.6 m flight and
    a 5.4 m kitchen run takes its role, and the reading builds the walls of the empty house (the windows as windows)."""
    from wenart.ingest.generic import stroke_roles as SR
    out, ex = _read(_object_doc(kind, name), tmp_path)
    roles = {SR.pseudo_role(st.layer) for st in out.strokes if st.block}
    assert roles == {role}, roles
    gaps = [(2.0, 3.8, 0), (8.0, 9.8, 0), (2.0, 3.8, 1)] if kind == "window" else []
    _o, empty = _read(_house_doc(gaps_x=gaps), tmp_path, name="empty.dxf")
    assert len(ex.walls) == len(empty.walls) and _wall_length(ex) == pytest.approx(_wall_length(empty), abs=0.05)
    if kind == "window":
        assert _kinds(ex).count("window") == 3, _kinds(ex)
    assert "opening" not in _kinds(ex)


def test_a_core_drawn_as_a_ring_of_walls_keeps_its_walls(defaults):
    """Round A2b: a stair core drawn as one block, a closed ring of 0.25 m walls round a flight, standing alone: its walls
    meet each other (wall pairs of the block anchor each other), its treads stay a run: the walls take no role."""
    from wenart.ingest.generic import stroke_roles as SR
    sts = []
    k = 0
    for ring in (((0, 0), (3, 0), (3, 6), (0, 6)), ((0.25, 0.25), (2.75, 0.25), (2.75, 5.75), (0.25, 5.75))):
        for a, b in zip(ring, ring[1:] + ring[:1]):
            sts.append(Stroke(id=f"INSERT:C/{k}", kind="line", pts=[a, b], layer="0", block="STAIR-CORE"))
            k += 1
    walls = {st.id for st in sts}
    for j in range(10):
        sts.append(Stroke(id=f"INSERT:C/{k}", kind="line", pts=[(0.25, 0.55 + 0.28 * j), (2.75, 0.55 + 0.28 * j)],
                          layer="0", block="STAIR-CORE"))
        k += 1
    page = GenericPage(file="p.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=1.0, size=(10.0, 10.0),
                       strokes=sts)
    got = _roles(SR.assign(page, 1.0)[0])
    assert all(got[s] is None for s in walls), {s: got[s] for s in walls}
    assert {got[s] for s in got if s not in walls} == {"stair"}


@pytest.mark.parametrize("name,role", [("WC PLAN", "sanitary"), ("Double Bed - Plan", "furniture"),
                                       ("Badewanne Grundriss", "sanitary"), ("WC pianta", "sanitary"),
                                       ("Floor-standing WC", "sanitary"), ("KAT MERDIVENI", "stair"),
                                       ("WING CHAIR", "furniture"), ("DAIRE MASA", "furniture"), ("TÜR 90", "door"),
                                       ("Tür-1flg", "door"), ("LAVABO 1-50", "sanitary"), ("KAPI 1/50", "door"),
                                       ("Shower tray floor level", "sanitary"), ("PLAN-KAPI-90", "door"),
                                       ("letto pianta", "furniture"), ("PIANO TERRA", None), ("SCALA 1:100", None),
                                       ("SCALA_GRAFICA", None), ("TABLE OF AREAS", None), ("A KANAT", None)])
def test_view_and_building_words_are_qualifiers(name, role):
    """Round A2b: view and building-part words are stripped, not vetoes; a name left with no object word names none;
    German 'Tür' is a door (the door's size cap guards the Turkish 'tür', a type)."""
    from wenart.ingest.generic import stroke_learn as SL
    assert SL.block_role(name) == role


def test_a_run_may_be_long_a_room_may_not(defaults):
    """Round A2b: the caps by shape: a 5.4 x 0.6 m kitchen run or a 4.0 x 0.6 m vanity row is voted; a 5.4 x 3.0 m
    'MUTFAK' or a 4.0 x 3.0 m 'TOILETS' block is a room (no vote, logged)."""
    from wenart.ingest.generic import stroke_roles as SR
    for name, (w, d), voted in (("MUTFAK", (5.4, 0.6), True), ("LAVABO", (4.0, 0.6), True),
                                ("MUTFAK", (5.4, 3.0), False), ("TOILETS", (4.0, 3.0), False)):
        sts = [Stroke(id=f"INSERT:R/{k}", kind="line", pts=[a, b], layer="0", block=name)
               for k, (a, b) in enumerate((((0, 0), (w, 0)), ((w, 0), (w, d)), ((w, d), (0, d)), ((0, d), (0, 0)),
                                           ((0.5, 0.1), (0.5, d - 0.1))))]
        page = GenericPage(file="p.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=1.0, size=(10.0, 10.0),
                           strokes=sts)
        got = set(_roles(SR.assign(page, 1.0)[0]).values())
        assert (got == {SR.pseudo_role(f"0§{'sanitary' if name == 'LAVABO' else 'furniture'}")}) == voted, (name, got)
        assert (got == {None}) == (not voted), (name, got)
