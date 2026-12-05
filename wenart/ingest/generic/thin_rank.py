"""Round B3 (5 Dec 2026): the thin-partition decider (rule ``rb3_thin_decider``, id RB3-DECIDER).

What:
- ``Context(page, s, prims, got, extras, every)``: what the features of a level's thin-wall candidates look at, built
  once per level: the walls found before, the room labels, the door swings, the texts, the dimension strokes, the
  hatches, the short strokes, every candidate band (for its neighbours) and the level's typical wall thickness.
- ``features(b, ctx, reason, judged)``: the decider's features of one candidate band (``x_`` keys), metric or
  scale-free, never a project id or a coordinate: its width and length (in metres and in wall thicknesses), how its
  two ends meet the wall network (along its axis, across, at a door, a passage or a window, free; the gap from a free
  end to the network), door swings at its ends, room labels on each side, the pre-judge's evidence (rooms of their
  own, area texts, a door in its gap, the drafting evidence, counter-evidence) and the rule that refused it, parallel
  neighbours, texts, dimension strokes, hatches and short strokes beside or inside it, its angle to the plan.
- ``load_model()`` / ``probability(model, feats)``: the logistic model (``wenart/reading_check/models/thin_wall.json``,
  trained by ``wenart.reading_check.thin_train``); ``WENART_RB3_MODEL`` names another file, ``none`` the rules alone
  (the features are still recorded: the training readings).
- ``read_budget(page)``: the level's reads with partitions: the reading time a level may spend on them, as the number
  of level reads its size allows (``RB3_READ_UNITS`` strokes of reading, at least ``core.G4_READS_PER_LEVEL``, at most
  ``RB3_READS_MAX``): deterministic, unlike a wall-clock budget on a shared machine.

Why: the user, 4-5 Dec 2026: "We need bigger general improvements", "continue improving". Round B2 measured the
lever: with the truth deciding the candidates the thin_pairs sample lies +1.7 above the rules; 625 true thin walls were
refused for a free end, 428 for no labelled rooms apart, 172 for counter-evidence, 126 undecided.

How: pure geometry (shapely) and numpy-free arithmetic; the model is plain JSON (standardisation, one coefficient
vector, an intercept). Hard constraints stay rules (``hard``): inside or along wall material, between jambs, across an
opening read on its line; a pair on a dimension or axis layer never becomes a candidate; the decider overturns only
the candidate stage's refusals for want of a connection (``OVERTURN_REASONS``: a free end, short), never the
pre-judge's or
evidence against the band (a void or balcony side, a low wall's text, a stair or posts beside it, a fixture front, a
wall already read).
"""
from __future__ import annotations

import json
import math
import os
import statistics
from pathlib import Path
from typing import Optional

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from wenart.ingest import rule_guards as RG

RULE = "rb3_thin_decider"
MODEL_ENV = "WENART_RB3_MODEL"     # another model file, or ``none`` (the rules decide; the features are recorded)
MODEL_PATH = Path(__file__).resolve().parents[2] / "reading_check" / "models" / "thin_wall.json"
RB3_THRESHOLD = 0.5               # a candidate whose probability reaches this is read as a wall
RB3_READ_UNITS = 40000            # the level's read budget: this many strokes of level reading ...
RB3_READS_MAX = 12                # ... at most this many reads with partitions (at least the core's cap)
HARD_REASONS = frozenset({"w7_along_material", "w7_inside_material", "w7_between_jambs", "w7_across_opening"})
DECIDABLE_REASONS = frozenset({"w7_free_end", "w7_short"})   # candidate-stage refusals the decider may overturn
# the refusals for want of evidence the decider may overturn (the candidate stage's and the pre-judge's); a refusal for
# evidence against the band (a void or balcony side, a low wall's text, a stair or posts beside it, a fixture front, a
# room split with no door, a wall already read: ``Band.counter``) stays the rules': the bench cannot teach them
# (round B3, measured: overturning the pre-judge's "no labelled rooms apart" and "undecided" built the G3/G4 review's
# look-alike families (a curtain, a sliding track, a floor strip, a landing edge, a low wall drawn wall to wall): those
# stay the rules'; the decider decides the bands the candidate stage refused for a free end or for being short)
OVERTURN_REASONS = DECIDABLE_REASONS
ON_WALL = "it lies on a wall already read"
REASON_KEYS = ("w7_free_end", "w7_short", "w7_no_labelled_rooms_apart", "w7_undecided", "g4_counter_evidence",
               "w7_void_edge")
LABEL_REACH_M = 8.0               # a room label this far from a band's side (within its extent) lies on that side
END_REACH_M = 5.0                 # gaps from a free end to the network are capped here
ARC_END_M = 0.3                   # a door swing hinged this near an end, or reaching it, is at that end
NEIGHBOUR_M = 1.0                 # a parallel band this near (across) and overlapping half its run is a neighbour
TEXT_REACH_M = 0.5
DIM_REACH_M = 0.3
HATCH_REACH_M = 0.1
_MODEL: dict = {}


def active() -> bool:
    return RG.active("rb3_thin_decider")


def load_model() -> Optional[dict]:
    """The stored model, read once per process; None when there is none or ``WENART_RB3_MODEL`` says ``none``."""
    path = os.environ.get(MODEL_ENV, "").strip()
    if path.lower() in ("none", "off", "0"):
        return None
    path = path or str(MODEL_PATH)
    if path not in _MODEL:
        try:
            _MODEL[path] = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _MODEL[path] = None
    return _MODEL[path]


def probability(model: dict, feats: dict) -> float:
    """The model's probability that the band is a wall (pure)."""
    z = float(model["intercept"])
    for name, m, sd, c in zip(model["features"], model["mean"], model["std"], model["coef"]):
        v = feats.get(name)
        v = 0.0 if v is None else float(v)
        z += float(c) * (v - float(m)) / (float(sd) or 1.0)
    z = max(-35.0, min(35.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def group_of(reason: Optional[str]) -> str:
    """The decision group of a candidate: ``passed`` (the rules would read it), ``candidate`` (the candidate stage
    refused it: a free end, short) or ``judged`` (the pre-judge refused it)."""
    if reason is None:
        return "passed"
    return "candidate" if reason in DECIDABLE_REASONS else "judged"


def hard(b) -> bool:
    """Whether a rule refuses the band whatever the decider says: a hard reason (``HARD_REASONS``), a refusal that is
    not for want of evidence (``OVERTURN_REASONS``), or counter-evidence beside it (``Band.counter``)."""
    r = getattr(b, "reason", None)
    if r in HARD_REASONS or (r is not None and r not in OVERTURN_REASONS):
        return True
    return bool(getattr(b, "counter", None))


def threshold(model: dict, reason: Optional[str]) -> float:
    """The probability a candidate of ``reason``'s group must reach to be read: the model's own per group
    (``thresholds``, chosen on held-out folds by ``reading_check.thin_train``), else ``RB3_THRESHOLD``."""
    return float((model.get("thresholds") or {}).get(group_of(reason), RB3_THRESHOLD))


def read_budget(page, default: int) -> int:
    """The level's reads with partitions (the module docstring)."""
    n = max(1, len(getattr(page, "strokes", None) or ()))
    return max(int(default), min(RB3_READS_MAX, int(RB3_READ_UNITS // n)))


class Context:
    """What the features of one level's candidates look at (page metres), built once."""

    def __init__(self, page, s: float, prims: list, got: dict, extras: Optional[dict], every: list,
                 dim_ids=frozenset()):
        from wenart.ingest.generic import thin_walls as TW

        geoms = TW.material_of(prims)
        self.parts = [g for g in geoms if g is not None and not g.is_empty]
        self.material = unary_union(self.parts) if self.parts else None
        self.anchors = [tuple(b.anchor) for b in got.get("blocks") or [] if not getattr(b, "exterior", False)]
        self.arcs = list((extras or {}).get("arcs") or TW.door_arcs(page, s))
        ts = [float(w.thickness) for w in got.get("bwalls") or [] if float(w.thickness) > 0.03]
        self.t_wall = statistics.median(ts) if ts else 0.2
        texts = []
        for t in getattr(page, "texts", None) or ():
            x0, y0, x1, y1 = t.box
            texts.append(box(min(x0, x1) * s, min(y0, y1) * s, max(x0, x1) * s, max(y0, y1) * s))
        self.texts = texts
        self.t_tree = STRtree(texts) if texts else None
        dims, hatch, short = [], [], []
        dset = set(dim_ids or ())
        own = {i for b in every for i in b.ids}
        for st in getattr(page, "strokes", None) or ():
            if len(st.pts) < 2 or st.id in own:
                continue
            g = LineString([(x * s, y * s) for x, y in st.pts])
            if g.length <= 1e-6:
                continue
            if st.id in dset:
                dims.append(g)
            elif st.fill is not None or TW.hatch_boundary(st):
                hatch.append(g)
            elif g.length <= 0.4:
                short.append(g)
        self.dims, self.hatch, self.short = dims, hatch, short
        self.d_tree = STRtree(dims) if dims else None
        self.h_tree = STRtree(hatch) if hatch else None
        self.k_tree = STRtree(short) if short else None
        self.every = list(every)
        self.rects = [b.rect() for b in self.every]
        self.r_tree = STRtree(self.rects) if self.rects else None
        net = list(self.parts) + self.rects
        self.net_tree = STRtree(net) if net else None
        self.net = net
        self.theta = None
        if got.get("bwalls"):
            angs = {}
            for w in got["bwalls"]:
                (x0, y0), (x1, y1) = w.start, w.end
                L = math.hypot(x1 - x0, y1 - y0)
                if L > 0.3:
                    a = round(math.degrees(math.atan2(y1 - y0, x1 - x0)) % 90.0)
                    angs[a % 90] = angs.get(a % 90, 0.0) + L
            if angs:
                self.theta = max(angs, key=angs.get)

    def gap(self, p, own_rect) -> float:
        """The distance from ``p`` to the wall network (walls found before and the other candidates)."""
        if self.net_tree is None:
            return END_REACH_M
        q = Point(p)
        best = END_REACH_M
        for k in self.net_tree.query(q.buffer(END_REACH_M)):
            g = self.net[int(k)]
            if g.equals(own_rect):
                continue
            best = min(best, g.distance(q))
        return best


def _count(tree, geoms, zone) -> int:
    if tree is None:
        return 0
    return sum(1 for k in tree.query(zone) if geoms[int(k)].intersects(zone))


def features(b, ctx: Context, reason: Optional[str], judged: Optional[dict] = None) -> dict:
    """The decider's features of one candidate band (the module docstring; pure)."""
    f: dict = {}
    w, L = max(float(b.width), 1e-3), max(float(b.length), 1e-3)
    tw = max(ctx.t_wall, 0.03)
    f.update(x_width=round(w, 4), x_length=round(L, 3), x_log_len=round(math.log(L), 4),
             x_len_over_w=round(min(L / w, 200.0), 3), x_width_rel=round(min(w / tw, 5.0), 4),
             x_len_rel=round(min(L / tw, 200.0), 3), x_kind_line=b.kind == "line", x_wall_layer=bool(b.wall_layer),
             x_layers=min(len(b.layers or ()), 4), x_connectors=len(b.extra or ()))
    ends = dict(b.ends or {})
    for k in ("axis", "runon", "across", "door", "passage", "window"):
        f["x_end_" + k] = sum(1 for v in ends.values() if v == k)
    m = (b.o0 + b.o1) / 2.0
    pts = {"lo": b.point(b.lo, m), "hi": b.point(b.hi, m)}
    rect = b.rect()
    free, gaps = 0, []
    for side in ("lo", "hi"):
        if side in ends:
            gaps.append(0.0)
            continue
        free += 1
        gaps.append(ctx.gap(pts[side], rect))
    f.update(x_free_ends=free, x_gap_min=round(min(gaps), 3), x_gap_max=round(max(gaps), 3),
             x_gap_max_rel=round(min(max(gaps) / tw, 50.0), 3))
    arcs = 0
    for side in ("lo", "hi"):
        p = pts[side]
        if any(math.dist(c, p) <= ARC_END_M or abs(math.dist(c, p) - r) <= ARC_END_M for c, r in ctx.arcs):
            arcs += 1
    f["x_arc_ends"] = arcs
    # room labels on each side, within the band's extent
    near = [LABEL_REACH_M + 1.0, LABEL_REACH_M + 1.0]
    for a in ctx.anchors:
        sv = a[0] * b.u[0] + a[1] * b.u[1]
        ov = a[0] * b.n[0] + a[1] * b.n[1]
        if not (b.lo - 0.5 <= sv <= b.hi + 0.5):
            continue
        d = ov - b.o1 if ov >= m else b.o0 - ov
        k = 1 if ov >= m else 0
        if 0 <= d <= LABEL_REACH_M:
            near[k] = min(near[k], d)
    f.update(x_lab_sides=sum(1 for d in near if d <= LABEL_REACH_M),
             x_lab_near=round(min(min(near), LABEL_REACH_M + 1.0), 3),
             x_lab_far=round(min(max(near), LABEL_REACH_M + 1.0), 3))
    # the pre-judge's evidence (or a judge's run on a band the candidates refused)
    jf = dict(judged or {})
    for k in ("e_area", "e_door", "e_rooms", "e_layer", "e_reach", "e_shaft", "e_edge", "e_draft", "e_door_draft",
              "e_counter", "e_access", "e_plausible", "rooms_pair", "shaft_side"):
        v = jf.get(k)
        f["x_" + k] = bool(v) if isinstance(v, bool) else (float(v) if isinstance(v, (int, float)) else False)
    f["x_score"] = float(jf.get("score") or 0.0)
    f["x_counter"] = bool(getattr(b, "counter", None))
    f["x_counter_on_wall"] = bool(getattr(b, "counter", None)) and ON_WALL in str(b.counter)
    for k in REASON_KEYS:
        f["x_r_" + k] = reason == k
    f["x_r_passed"] = reason is None
    f["x_r_other"] = reason is not None and reason not in REASON_KEYS
    # neighbours, texts, dimensions, hatches, short strokes
    par = same = 0
    if ctx.r_tree is not None:
        zone = rect.buffer(NEIGHBOUR_M)
        for k in ctx.r_tree.query(zone):
            o = ctx.every[int(k)]
            if o is b or list(o.ids) == list(b.ids):
                continue
            if abs(o.u[0] * b.u[0] + o.u[1] * b.u[1]) < 0.99:
                continue
            lo = max(b.lo, min(o.point(o.lo, 0)[0] * b.u[0] + o.point(o.lo, 0)[1] * b.u[1],
                               o.point(o.hi, 0)[0] * b.u[0] + o.point(o.hi, 0)[1] * b.u[1]))
            hi = min(b.hi, max(o.point(o.lo, 0)[0] * b.u[0] + o.point(o.lo, 0)[1] * b.u[1],
                               o.point(o.hi, 0)[0] * b.u[0] + o.point(o.hi, 0)[1] * b.u[1]))
            if hi - lo >= 0.5 * L:
                par += 1
                same += abs(o.width - b.width) <= 0.01
    f.update(x_par=min(par, 10), x_par_same_w=min(same, 10))
    f["x_texts"] = min(_count(ctx.t_tree, ctx.texts, rect.buffer(TEXT_REACH_M)), 10)
    f["x_dims"] = min(_count(ctx.d_tree, ctx.dims, rect.buffer(DIM_REACH_M)), 10)
    f["x_hatch"] = min(_count(ctx.h_tree, ctx.hatch, rect.buffer(HATCH_REACH_M)), 10)
    inner = rect.buffer(0.01, join_style=2)
    k_in = 0
    if ctx.k_tree is not None:
        for k in ctx.k_tree.query(inner):
            g = ctx.short[int(k)]
            if g.intersection(inner).length >= 0.7 * g.length:
                k_in += 1
    f["x_inside"] = min(k_in, 20)
    ang = math.degrees(math.atan2(b.u[1], b.u[0])) % 90.0
    if ctx.theta is not None:
        d = abs(ang - ctx.theta) % 90.0
        f["x_angle"] = round(min(d, 90.0 - d), 3)
    else:
        f["x_angle"] = round(min(ang, 90.0 - ang), 3)
    if ctx.material is not None:
        f["x_in_material"] = round(min(1.0, rect.intersection(ctx.material).area / max(rect.area, 1e-9)), 4)
    else:
        f["x_in_material"] = 0.0
    return f
