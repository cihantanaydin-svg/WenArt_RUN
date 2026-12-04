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
        # a role is on only with a threshold and a leave-one-project-out precision of .90 or more
        for role in model.get("on") or ():
            rm = model["roles"][role]
            assert rm["threshold"] is not None and rm["lopo"]["precision"] >= 0.90, role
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
