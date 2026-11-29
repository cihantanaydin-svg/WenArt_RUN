"""Wet-room fixture classifier (29 Nov 2026, audit fix round 5a4; the coordinator's decision after rounds 5a2 / 5a3).

What: one evidence-scored classifier for every candidate drawn part or untyped piece of a wet room (``candidates``:
the closed sub-outlines the reader keeps, ``drawn_parts``, and the piece's own outline). It scores each type of
``WET_TYPES`` (shower tray, bathtub, washbasin, WC, bidet, washing machine, heater or technical, cabinet, not a
fixture) from named evidence and decides only when the best type leads the second by ``MARGIN`` (the Milestone 14
candidate / score / margin pattern); the scores, the margin and every evidence term go into the decision record
(``Decision.as_dict``), which the callers log. Below the margin nothing is decided: the piece stays untyped and its AI
question is kept (code never withdraws a question on weak evidence).

The evidence (``score``):
- a text or a block name inside the piece (``drawn_texts``, ``TEXT_WORDS``: 'LAVABO', 'KLOZET', 'DUŞ TEKNESİ', 'KÜVET',
  'BİDE', 'ÇAMAŞIR MAK.', 'ELK.ŞOFBEN', 'KOMBİ' ...) wins over every shape (``TEXT_SCORE``);
- the signs the reader read in its strokes (``symbols.fixture_signs``): a drain circle, a tray's quadrant, a fall line on
  a diagonal, an X with a drain (a tray's falls in a wet room; an X with no drain is a shaft's cross), a rounded outline
  ('curved': a basin's oval, a WC's bowl, a tub's ends), a tub's or tray's double rim (an inner outline of the same
  shape, ``rim``), a cistern rectangle at the wall end of a bowl (``cistern``);
- its size against the product ranges (``FITS``: a type whose range the size leaves is out); tile-, grate- and
  knob-sized parts (``TILE_M``) are never fixtures;
- its wall contact (``back``: a long side on a wall, a short side, both in a corner);
- a door tag written inside it ('80/210', ``door_tag``) counts against every fixture type: the outline is a door's
  passage or swing (round 5a4, point 5: real10's 'Lav.-w.c' box with its door tag is no bathtub);
- the room's set: a role it misses (bath, basin, WC) counts for the types that fill it, a role a built piece fills
  counts against them (``CONTEXT``); within one room a role a decided candidate takes is no option of the others
  (``decide_room``).

Who calls it: ``infer.wet_cluster_members`` (the members of a wet room's clusters), ``generic.reading.wet_room_vanities``
(a counter that is a tray), ``infer.type_by_code`` (a text inside a piece vetoes another type, every code path) and
``infer.infer_types`` (a wet piece with a fixture part is no rug).

Why (round 5a4 check): each round's per-case rule fixed one drawing style and broke another (a tub veto over a drawn
tray, a tile with a floor drain made a basin, a plain tray with a drain got nothing, a heater typed a basin); the case
table ``tests/test_audit_round5a_20261127.py::test_5a4_case_table`` holds every case seen, positive and negative.
"""
from __future__ import annotations

import dataclasses
import math
import re
from typing import Optional

from wenart import geometry as G

WET_TYPES = ("shower", "bathtub", "washbasin", "toilet", "bidet", "washing_machine", "technical", "cabinet", "none")
ROLE_OF = {"shower": "bath", "bathtub": "bath", "washbasin": "basin", "toilet": "wc"}
ROLE_TYPES = {"bath": ("shower", "bathtub", "shower_tray"), "basin": ("washbasin",), "wc": ("toilet",)}
MIN_SCORE = 2.0                   # a decision needs at least this score ...
MARGIN = 1.5                      # ... and this lead over the second type
TEXT_SCORE = 100.0                # a text or block name inside the piece wins over every shape
TILE_M = 0.40                     # a part shorter than this both ways is a tile, a grate or a knob, never a fixture
NEST_SHARE = 0.6                  # a part this share inside a larger one is its inner outline
RIM_AREA = 0.5                    # ... a rim (double outline) when it covers this share of the outer one's area
BACK_REACH_M = 0.15               # a side this close to the room's outline stands on its wall
CONTEXT = (0.5, -0.5)             # a role the room misses / a role a built piece fills
FIXTURE_SIGNS = ("drain", "quadrant", "diagonal", "cross", "curved")

# words folded to ASCII lower case (``building.fold_ascii``); a whole-token match
TEXT_WORDS = (
    ("technical", r"(?:elk\.?\s*)?s[o]?[hf]ben|sofben|kombi|termosifon|boyler|sicak\s*su|water\s*heater|boiler|"
                  r"kazan|heizung|chauffe[- ]eau"),
    ("washing_machine", r"camasir(?:\s*mak\w*)?|c\.\s*mak\.?|w/m|washing\s*machine|waschmaschine|lave[- ]linge"),
    ("bidet", r"bide|bidet"),
    ("toilet", r"wc|w\.c\.?|klozet|alaturka|toilet|toilette"),
    ("washbasin", r"lavabo|washbasin|wash\s*basin|waschbecken|lavandino"),
    ("bathtub", r"kuvet|kuveti|bathtub|bath\s*tub|badewanne|baignoire"),
    ("shower", r"dus\s*teknesi|dusakabin|shower\s*tray|duschtasse|receveur"),
)
_TEXT_RE = [(t, re.compile(rf"(?<![a-z0-9])(?:{rx})(?![a-z0-9])")) for t, rx in TEXT_WORDS]
# a door tag: width / height in cm ('80/210', '85 / 210'); inside a candidate it counts against every fixture type
DOOR_TAG_RE = re.compile(r"^\s*(\d{2,3})\s*/\s*(\d{3})\s*$")
DOOR_TAG_CM = ((50, 250), (180, 300))         # the widths and heights a door tag gives
DOOR_TAG_PENALTY = 2.0
FIXTURE_TYPES = ("shower", "bathtub", "washbasin", "toilet", "bidet", "washing_machine")


def door_tag(text) -> bool:
    """True for a door tag ('80/210': a width and a height in cm within ``DOOR_TAG_CM``)."""
    m = DOOR_TAG_RE.match(str(text or ""))
    if m is None:
        return False
    (w0, w1), (h0, h1) = DOOR_TAG_CM
    return w0 <= int(m.group(1)) <= w1 and h0 <= int(m.group(2)) <= h1


def _fold(text) -> str:
    from wenart import building as B

    return " ".join(B.fold_ascii(str(text or "")).lower().split())


def text_types(texts) -> list[str]:
    """The types the texts name (``TEXT_WORDS``; the first match of each text), in order."""
    out: list[str] = []
    for t in texts or []:
        word = _fold(t.get("text") if isinstance(t, dict) else t)
        for ftype, rx in _TEXT_RE:
            if rx.search(word):
                if ftype not in out:
                    out.append(ftype)
                break
    return out


def piece_text_types(piece: dict) -> list[str]:
    """The types the texts drawn inside a piece name (``drawn_texts``, the reader's)."""
    return text_types(piece.get("drawn_texts") or [])


QUESTION_ROOMS = ("bathroom", "shower", "wc", "toilet")     # the wet rooms whose pieces' parts add question choices


def question_types(parts, texts, room_type: Optional[str]) -> list[str]:
    """Round 5a4: the extra choices of a piece's AI question (``recognition.symbols.question_facts``): the types the
    words written inside it name (a heater or boiler word: ``technical_equipment``; a bidet word names no schema type)
    and, in a wet room, the fixture types a drawn part with a fixture sign fits (a cluster holding a basin's oval offers
    the basin, which its outer size alone would not)."""
    from wenart.recognition import schemas as RSC

    out: list[str] = []
    for t in text_types(texts):
        choice = RSC.TECHNICAL_EQUIPMENT if t == "technical" else t
        if choice in RSC.SYMBOL_ANSWER_CHOICES and choice not in out:
            out.append(choice)
    if str(room_type or "") not in QUESTION_ROOMS:
        return out
    for p in parts or []:
        signs = (p.get("signs") or {}) if isinstance(p, dict) else {}
        if not any(signs.get(k) for k in FIXTURE_SIGNS) or (signs.get("cross") and not signs.get("drain")):
            continue
        try:
            long_, short = sorted((float(v) for v in p["size"][:2]), reverse=True)
        except (KeyError, TypeError, ValueError):
            continue
        if long_ < TILE_M:
            continue
        for t in ("shower", "bathtub", "washbasin", "toilet"):
            if fits(t, long_, short) and t not in out:
                out.append(t)
    return out


@dataclasses.dataclass
class Decision:
    type: Optional[str]
    score: float
    margin: float
    scores: dict
    evidence: dict
    decided: bool
    candidate: dict

    def as_dict(self) -> dict:
        return {"type": self.type, "score": round(self.score, 2), "margin": round(self.margin, 2),
                "decided": self.decided, "scores": {k: round(v, 2) for k, v in self.scores.items()},
                "evidence": {k: list(v) for k, v in self.evidence.items() if k == self.type},
                "part": {k: self.candidate[k] for k in ("center", "size", "rotation_deg")},
                "own_outline": bool(self.candidate.get("own"))}


def _rect(c: dict):
    from shapely.geometry import Polygon

    return Polygon(G.rotated_rectangle(tuple(c["center"][:2]), (float(c["size"][0]), float(c["size"][1])),
                                       float(c["rotation_deg"])))


def own_part(f: dict) -> dict:
    """The piece's own footprint as a candidate (long side first, the rotation of the long side)."""
    fp = f["footprint"]
    w, d = (float(v) for v in fp["size"])
    rot = float(fp.get("rotation_deg") or 0.0) + (0.0 if w >= d else 90.0)
    signs = dict(f.get("drawn_signs") or {})
    return {"center": list(fp["center"][:2]), "size": [max(w, d), min(w, d)], "rotation_deg": rot % 180.0,
            "signs": signs, "own": True}


def candidates(f: dict) -> list[dict]:
    """The piece's candidate outlines: its drawn sub-outlines, outer outlines only (an inner outline, ``NEST_SHARE``
    inside a larger part, gives its signs to it and makes a double rim of a similar shape: ``rim``), and its own outline
    unless a part carries a fixture sign (then the outline is a cluster's box) or a part is that outline; each with the
    texts drawn inside it and its sibling parts (``siblings``)."""
    parts = [dict(p, signs=dict(p.get("signs") or {})) for p in f.get("drawn_parts") or []
             if isinstance(p, dict) and p.get("size") and min(float(v) for v in p["size"]) > 0]
    parts.sort(key=lambda p: -float(p["size"][0]) * float(p["size"][1]))
    outer: list[tuple[dict, object]] = []
    for p in parts:
        r = _rect(p)
        host = next(((q, rq) for q, rq in outer if r.area > 0 and r.intersection(rq).area >= NEST_SHARE * r.area), None)
        if host is None:
            outer.append((p, r))
            continue
        q, rq = host
        q["signs"].update(p["signs"])
        ratio_p = float(p["size"][0]) / float(p["size"][1])
        ratio_q = float(q["size"][0]) / float(q["size"][1])
        if r.area >= RIM_AREA * rq.area and abs(ratio_p - ratio_q) <= 0.5:
            q["rim"] = True
    out = [p for p, _r in outer]
    own = own_part(f)
    same = next((p for p in out if math.dist(p["center"], own["center"]) <= 0.05
                 and abs(float(p["size"][0]) - own["size"][0]) <= 0.05
                 and abs(float(p["size"][1]) - own["size"][1]) <= 0.05), None)
    if same is not None:
        same["signs"].update(own["signs"])
        same["own"] = True
    elif not any(any(p["signs"].get(k) for k in FIXTURE_SIGNS) for p in out):
        out.append(own)
    texts = [t for t in f.get("drawn_texts") or [] if isinstance(t, dict)]
    for c in out:
        c["texts"] = []
        c["siblings"] = [p for p in out if p is not c and not p.get("own")]
    for t in texts:
        pos = t.get("pos")
        holders = [c for c in out if pos is not None and _rect(c).buffer(0.02).contains(_point(pos))]
        if pos is None:
            holders = [c for c in out if c.get("own")]
        if holders:
            min(holders, key=lambda c: _rect(c).area)["texts"].append(t)     # a text outside every candidate: none
    return out


def _point(pos):
    from shapely.geometry import Point

    return Point(float(pos[0]), float(pos[1]))


def back_side(c: dict, room_poly) -> Optional[str]:
    """Which sides of the candidate stand on a wall of the room: 'long', 'short', 'both' (a corner) or None."""
    if room_poly is None:
        return None
    ring = room_poly.exterior
    pts = G.rotated_rectangle(tuple(c["center"][:2]), (float(c["size"][0]), float(c["size"][1])),
                              float(c["rotation_deg"]))
    on = set()
    for k in range(4):
        a, b = pts[k], pts[(k + 1) % 4]
        if ring.distance(_point(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))) <= BACK_REACH_M:
            on.add("long" if k % 2 == 0 else "short")
    if not on:
        return None
    return "both" if len(on) == 2 else on.pop()


def _cistern(c: dict, room_poly) -> bool:
    """A straight rectangle 0.30-0.60 x 0.10-0.30 m among the siblings touching the bowl's short end at a wall."""
    r = _rect(c).buffer(0.03)
    for s in c.get("siblings") or []:
        sl, ss = float(s["size"][0]), float(s["size"][1])
        if s["signs"].get("curved") or not (0.30 <= sl <= 0.60 and 0.10 <= ss <= 0.30):
            continue
        if r.intersects(_rect(s)) and back_side(s, room_poly) in ("long", "both"):
            return True
    return False


def fits(ftype: str, long_: float, short: float) -> bool:
    """The candidate's size lies in the type's product range (with the drawing tolerance)."""
    tub_shaped = long_ >= 1.4 and short <= 0.9
    if ftype == "shower":
        return short >= 0.67 and long_ <= 1.65 and not tub_shaped
    if ftype == "bathtub":
        return 1.35 <= long_ <= 2.05 and 0.5 <= short <= 0.95
    if ftype == "washbasin":
        return 0.40 <= long_ <= 1.25 and 0.30 <= short <= 0.65
    if ftype in ("toilet", "bidet"):
        return 0.45 <= long_ <= 0.85 and 0.30 <= short <= 0.55
    if ftype == "washing_machine":
        return short >= 0.55 and long_ <= 0.66
    if ftype == "technical":
        return long_ <= 1.2
    if ftype == "cabinet":
        return short >= 0.25
    return True


@dataclasses.dataclass
class Context:
    room_poly: object = None
    wet: bool = True
    missing: frozenset = frozenset()        # roles the room misses (bath, basin, wc)
    filled: frozenset = frozenset()         # roles a built piece of the room fills
    wc_built: bool = False


def score(c: dict, ctx: Context) -> tuple[dict, dict]:
    """``({type: score}, {type: [evidence]})`` of a candidate: only the types whose size range it fits."""
    long_, short = float(c["size"][0]), float(c["size"][1])
    ratio = long_ / short if short > 0 else 9.0
    s = c.get("signs") or {}
    ev: dict = {t: [] for t in WET_TYPES}
    sc: dict = {}

    def add(t: str, v: float, why: str) -> None:
        if t in sc:
            sc[t] += v
            ev[t].append(f"{why} {v:+g}")

    named = text_types(c.get("texts") or [])
    if named:
        t = named[0]
        sc = {t: TEXT_SCORE}
        ev[t].append(f"the text {c['texts'][0].get('text')!r} inside it names a {t}")
        return sc, ev
    for t in WET_TYPES:
        if t != "technical" and fits(t, long_, short):
            sc[t] = 0.0
    if long_ < TILE_M:
        add("none", 3.0, "tile, grate or knob size")
        if s.get("drain"):
            add("none", 3.0, "a floor drain on a small square")
    drain, quad, diag, curved = bool(s.get("drain")), bool(s.get("quadrant")), bool(s.get("diagonal")), \
        bool(s.get("curved"))
    cross = bool(s.get("cross"))
    if cross and not (drain and ctx.wet):
        # an X with no drain, or outside a wet room, is a shaft's cross: no fixture
        for t in list(sc):
            if t not in ("none", "technical"):
                sc.pop(t)
        sc["none"] = sc.get("none", 0.0) + 3.0
        ev["none"].append("a cross with no drain: a shaft or a void +3")
        return sc, ev
    back = back_side(c, ctx.room_poly)
    wet_sign = drain or quad or diag or cross or curved
    # shower tray
    if drain:
        add("shower", 2.0, "drain")
    if quad:
        add("shower", 2.0, "quadrant")
    if diag:
        add("shower", 1.5, "fall line on a diagonal")
    if cross and drain:
        add("shower", 1.5, "an X falling to its drain")
    if ratio <= 1.35:
        add("shower", 0.5, "about square")
    if c.get("rim"):
        add("shower", 0.5, "double rim")
    if back == "both":
        add("shower", 0.5, "in a corner")
    # bathtub
    if "bathtub" in sc:
        add("bathtub", 1.5, "a tub's shape")
        if short >= 0.65:
            add("bathtub", 1.0, "a tub's depth")
        if curved:
            add("bathtub", 1.0, "rounded ends")
        if drain:
            add("bathtub", 1.0, "drain")
        if c.get("rim"):
            add("bathtub", 1.5, "double rim")
    # washbasin
    if curved:
        add("washbasin", 1.5, "a rounded bowl")
        if drain:
            add("washbasin", 0.5, "its drain")
    elif drain:
        add("washbasin", 0.5, "a drain in a straight outline")
    if back == "long":
        add("washbasin", 1.0, "a long side on its wall")
    elif back == "short":
        add("washbasin", -1.0, "a short side on its wall")
    if 1.15 <= ratio <= 1.45:
        add("washbasin", 0.5, "wider than deep")
    elif ratio < 1.1:
        add("washbasin", -0.5, "square")
    # WC and bidet
    if curved:
        add("toilet", 1.5, "a rounded bowl")
        add("bidet", 0.5, "a rounded bowl")
    if back == "short":
        add("toilet", 1.5, "its short (cistern) side on its wall")
        add("bidet", 0.5, "its short side on its wall")
    elif back == "long":
        add("toilet", -1.0, "a long side on its wall")
    if ratio >= 1.6:
        add("toilet", 1.0, "an elongated bowl")
    if _cistern(c, ctx.room_poly):
        add("toilet", 2.0, "a cistern rectangle at its wall end")
    if ctx.wc_built:
        add("bidet", 1.5, "beside the room's WC")
    # washing machine
    if ratio <= 1.1:
        add("washing_machine", 2.0, "a square cabinet")
        if back:
            add("washing_machine", 0.5, "on a wall")
        if drain and not curved:
            add("washing_machine", 0.5, "knob circles")
        if curved:
            add("washing_machine", 0.5, "rounded corners")
    # cabinet: a plain rectangle
    if not wet_sign:
        add("cabinet", 1.0, "a plain rectangle")
    # a door tag inside it ('80/210'): the outline is a door's passage or swing, no fixture (round 5a4, point 5)
    tag = next((t.get("text") for t in c.get("texts") or [] if isinstance(t, dict) and door_tag(t.get("text"))), None)
    if tag is not None:
        for t in FIXTURE_TYPES:
            add(t, -DOOR_TAG_PENALTY, f"the door tag {tag!r} inside it")
        add("none", DOOR_TAG_PENALTY, f"the door tag {tag!r} inside it: a door's passage, no fixture")
    # the room's set
    for t in list(sc):
        role = ROLE_OF.get(t)
        if role is None:
            continue
        if role in ctx.missing:
            add(t, CONTEXT[0], f"the room misses its {role}")
        elif role in ctx.filled:
            add(t, CONTEXT[1], f"the room's {role} is built")
    return sc, ev


def decide(c: dict, ctx: Context, exclude: frozenset = frozenset()) -> Decision:
    """The candidate's decision: the best type when it scores ``MIN_SCORE`` and leads the second by ``MARGIN``."""
    sc, ev = score(c, ctx)
    sc = {t: v for t, v in sc.items() if t not in exclude}
    ranked = sorted(sc.items(), key=lambda kv: (-kv[1], kv[0]))
    if not ranked:
        return Decision(None, 0.0, 0.0, {}, ev, False, c)
    best, top = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0.0
    margin = top - max(second, 0.0) if len(ranked) > 1 else top
    ok = top >= MIN_SCORE and margin >= MARGIN - 1e-9
    return Decision(best, top, margin, dict(sc), ev, ok, c)


def room_context(building: dict, room: dict, mates: list, missing: Optional[set] = None) -> Context:
    """The room's context for ``score``: its outline, whether it is a wet room, the roles a built piece fills and the
    roles its set misses (``missing``: from the set when it has an anchor; else every role nobody fills)."""
    from shapely.geometry import Polygon

    try:
        poly = Polygon(room["polygon"]).buffer(0)
    except (KeyError, TypeError, ValueError):
        poly = None
    filled = {role for role, types in ROLE_TYPES.items()
              if any(g.get("type") in types and g.get("build") is not False for g in mates)}
    miss = set(missing) if missing is not None else {r for r in ROLE_TYPES if r not in filled}
    return Context(room_poly=poly if poly is not None and not poly.is_empty else None,
                   wet=str(room.get("room_type") or "") in ("bathroom", "shower", "wc", "toilet"),
                   missing=frozenset(miss - filled), filled=frozenset(filled),
                   wc_built=any(g.get("type") == "toilet" and g.get("build") is not False for g in mates))
