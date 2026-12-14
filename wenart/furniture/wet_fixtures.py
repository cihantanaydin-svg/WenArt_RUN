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
from wenart import robust as RB

WET_TYPES = ("shower", "bathtub", "washbasin", "toilet", "bidet", "washing_machine", "technical", "cabinet", "none")
ROLE_OF = {"shower": "bath", "bathtub": "bath", "washbasin": "basin", "toilet": "wc"}
ROLE_TYPES = {"bath": ("shower", "bathtub", "shower_tray"), "basin": ("washbasin",), "wc": ("toilet",)}
MIN_SCORE = 2.0                   # a decision needs at least this score ...
MARGIN = 1.5                      # ... and this lead over the second type
TEXT_SCORE = 100.0                # a text or block name inside the piece wins over every shape
TILE_M = 0.40                     # a part shorter than this both ways is a tile, a grate or a knob, never a fixture
NEST_SHARE = 0.6                  # a part this share inside a larger one is its inner outline
RIM_AREA = 0.5                    # ... a rim (double outline) when it covers this share of the outer one's area
BACK_REACH_M = 0.15               # a side this close to the room's outline stands on its wall (half of the ramp)
FLUSH_RAMP_M = (0.09, 0.15)       # a long side standing on its wall: fully this close, not at all from this far
NEAR_RAMP_M = (0.15, 0.25)        # a side at its wall with a gap (a cistern frame): fully / not at all (``wall_contact``)
CONTEXT = (0.5, -0.5)             # a role the room misses / a role a built piece fills
FIXTURE_SIGNS = ("drain", "quadrant", "diagonal", "cross", "curved")
TRAY_SIGNS = ("diagonal", "quadrant", "cross")   # a tray's falls or its quarter-circle
TRAY_OVERRIDE_MAX_M = 1.9         # a drain with falls decides a tray of any size up to this long (a tub is longer)
# 30 Nov 2026 (round 5c-B, B8 a: the round 5a4 review's probe: a 0.45-0.60 m square with a drain and an X in a bathroom
# became a shower): an X across a square smaller than any real tray (the shower's short side, ``fits``) is a floor drain
# box or a washer drawn with an X, never a tray; the classifier then leaves it to the AI (``SMALL_X_NONE``)
TRAY_MIN_SHORT_M = 0.67
SMALL_X_NONE = 2.0
# 30 Nov 2026 (B8 b: walk-in trays of 1.6-1.8 x 0.8-0.9 m with falls became bathtubs): fall lines that end at the drain
# (the reader's sign ``falls``; an X falling to its drain) on a tub-long outline are a walk-in tray's falls, never a tub's
# (a tub's drain takes no fall lines; a bath screen's diagonal does not end at the drain: real15's tub stays a tub)
WALK_IN_FALLS = 2.0
# 30 Nov 2026 (B8 e: a washer's or dishwasher's bay label vetoed a sink on an outline of any size): a bay label keeps a
# sink or an appliance out of a bay-sized outline only (two appliances side by side at most: real14's 1.28 x 0.54 m
# 'Ç.M.' + 'H.KOMBİ.' bay); on a longer run it is a note on the run (its sink stands elsewhere in it)
BAY_MAX_M = (1.35, 0.70)
FLOOR_TANK_M = (0.45, 0.90)       # B8 d: a floor boiler's or a hot-water tank's square box (each side)
FLOOR_TANK_RATIO = 1.3            # ... about square

# The drawing vocabulary of fixtures and equipment, matched on the text folded to ASCII lower case
# (``building.fold_ascii``: 'İ', 'ı' and 'I' are all 'i'), with its punctuation read as spaces ('ELEK.ŞOH.', 'elek. şoh.'
# and 'Elek Şoh' are one word pair); a whole-token match. General drawing words, never a project's names.
TEXT_WORDS = (
    ("technical", r"so[hf]ben|(?:elk|elek|elektrik|e)\s+so[hf]|kombi|termosifon|boyler|sicak\s+su|water\s+heater|boiler|"
                  r"kazan|heizung|chauffe\s+eau"),
    ("washing_machine", r"camasir(?:\s+mak\w*)?|w\s+m|washing\s+machine|waschmaschine|lave\s+linge"),
    ("dishwasher", r"bulasik(?:\s+mak\w*)?|dish\s*washer|geschirrspuler|lave\s+vaisselle"),
    ("bidet", r"bide|bidet"),
    ("toilet", r"wc|w\s+c|klozet|alaturka|hela|toilet|toilette"),
    ("washbasin", r"lavabo|washbasin|wash\s+basin|waschbecken|lavandino"),
    ("bathtub", r"kuvet|kuveti|bathtub|bath\s+tub|badewanne|baignoire"),
    ("shower", r"dus\s+teknesi|dusakabin|shower\s+tray|duschtasse|receveur"),
)
_TEXT_RE = [(t, re.compile(rf"(?<![a-z0-9])(?:{rx})(?![a-z0-9])")) for t, rx in TEXT_WORDS]
# two-letter appliance abbreviations need their dots or the Turkish letter ('Ç.M.', 'ÇM', 'C.MAK.', 'B.M.'), so a unit
# ('cm') or a stray pair of letters is never one
_ABBREV_RE = (
    ("washing_machine", re.compile(r"(?<![a-z0-9])c\.\s*m(?:ak\w*)?(?:\.|(?![a-z0-9]))")),
    ("dishwasher", re.compile(r"(?<![a-z0-9])b\.\s*m(?:ak\w*)?(?:\.|(?![a-z0-9]))")),
)
_CEDILLA_CM_RE = re.compile(r"(?<![^\W\d_])[Çç]\s*\.?\s*[Mm](?:\.|(?![^\W_]))")
_PUNCT_RE = re.compile(r"[.\-_/,:;()'\"+*]+")
# what a named type is: the piece itself when it fits the type, else a text about something on, over or in it
FLOOR_APPLIANCES = ("washing_machine", "dishwasher")    # stand in a counter's bay: the bay holds no sink or appliance
HUNG_EQUIPMENT = ("technical",)                         # hang on a wall: over a tub, a counter, a WC
BAY_EXCLUDES = ("sink_kitchen", "washbasin", "stove", "fridge", "washing_machine")   # what would take the bay
# a door tag ('80/210', 'K1-80/210'): ``tag_grammar.door_size`` (at least ``tag_grammar.DOOR_HIGH_CM`` high, the
# reader's and the architect's one definition) with a door's width; inside a candidate it counts against every fixture
DOOR_TAG_W_CM = (50, 250)
SIZE_LABEL_CM = 5                                       # a W/H text this close to the piece's two sizes is its size
DOOR_TAG_PENALTY = 2.0
FIXTURE_TYPES = ("shower", "bathtub", "washbasin", "toilet", "bidet", "washing_machine")


def size_label(text, size) -> bool:
    """True for a size text whose two numbers are the piece's own two sizes within ``SIZE_LABEL_CM`` ('75/180' on a
    1.80 x 0.75 m tub, '100/200' on a 2.00 x 1.00 m one): the piece's size label (pure)."""
    if not size:
        return False
    m = re.match(r"^\s*(\d{2,3})\s*[/x×*]\s*(\d{2,3})\s*$", str(text or ""))
    if m is None:
        return False
    a, b = sorted((int(m.group(1)), int(m.group(2))))
    s, l_ = sorted(float(v) * 100.0 for v in size[:2])
    return abs(a - s) <= SIZE_LABEL_CM and abs(b - l_) <= SIZE_LABEL_CM


def door_tag(text, size=None) -> bool:
    """True for a door tag ('80/210', 'K1-80/210': ``tag_grammar.door_size``, a door's width ``DOOR_TAG_W_CM``); never
    the piece's own size label (``size_label`` with the piece's ``size`` in m)."""
    from wenart.ingest import tag_grammar as TG

    t = TG.door_size(str(text or ""))
    if t is None or not DOOR_TAG_W_CM[0] <= t.w_cm <= DOOR_TAG_W_CM[1]:
        return False
    return not size_label(text, size)


def _fold(text) -> str:
    from wenart import building as B

    return " ".join(B.fold_ascii(str(text or "")).lower().split())


def text_types(texts) -> list[str]:
    """The types the texts name (``TEXT_WORDS``, ``_ABBREV_RE``; the first match of each text), in order."""
    out: list[str] = []
    for t in texts or []:
        raw = str((t.get("text") if isinstance(t, dict) else t) or "")
        dotted = _fold(raw)
        bare = " ".join(_PUNCT_RE.sub(" ", dotted).split())
        found = next((ftype for ftype, rx in _TEXT_RE if rx.search(bare)), None)
        if found is None:
            found = next((ftype for ftype, rx in _ABBREV_RE if rx.search(dotted)), None)
        if found is None and _CEDILLA_CM_RE.search(raw):
            found = "washing_machine"
        if found is not None and found not in out:
            out.append(found)
    return out


def _long_short(size) -> tuple[float, float]:
    a, b = (float(v) for v in size[:2])
    return max(a, b), min(a, b)


# 30 Nov 2026 (round 5c-B, B8 d: a 0.7-0.8 m square floor boiler or hot-water tank with its word kept the word only as a
# note): the words of floor-standing equipment (a boiler, a hot-water cylinder or tank), never a wall-hung heater's
# ('şofben', 'kombi': real15's 0.89 x 0.87 m tray with 'E.ŞOFBEN' over it stays a tray)
FLOOR_WORDS_RE = re.compile(r"(?<![a-z0-9])(?:kazan|boyler|sicak\s+su(?:\s+deposu)?|boiler|heizkessel|"
                            r"chaudiere|ballon(?:\s+d\s+eau\s+chaude)?|hot\s+water\s+(?:tank|cylinder)|"
                            r"water\s+heater)(?![a-z0-9])")


def floor_tank(text, long_: float, short: float) -> bool:
    """A floor boiler's or a hot-water tank's word (``FLOOR_WORDS_RE``) inside an about square box of its size
    (``FLOOR_TANK_M``, ``FLOOR_TANK_RATIO``) names the box (pure)."""
    raw = str((text.get("text") if isinstance(text, dict) else text) or "")
    bare = " ".join(_PUNCT_RE.sub(" ", _fold(raw)).split())
    return bool(FLOOR_WORDS_RE.search(bare)) and FLOOR_TANK_M[0] <= short and long_ <= FLOOR_TANK_M[1] \
        and long_ <= FLOOR_TANK_RATIO * short


def text_names(texts, size, signs=None) -> tuple[list[str], list[dict]]:
    """Round 5a4 review (M1): ``(names, notes)`` of the texts written inside an outline of ``size`` (m). A text names
    the outline itself only when the outline fits the type it names (``fits_named``: a heater or boiler at most 1.2 x
    0.65 m and drawn with no fixture sign, ``signs``: a drain, a bowl, falls; a washer's or dishwasher's bay, a tub's
    size ...); a text inside a bigger outline, or a heater word inside a drawn fixture, names something on, over or in
    it, recorded as a note: ``mounted_over`` (a heater or boiler hung over a tub, a tray, a WC or a counter),
    ``bay_label`` (a washer or dishwasher standing in a counter's bay) or ``part_label`` (a fixture word written on a
    run or cluster)."""
    names: list[str] = []
    notes: list[dict] = []
    long_, short = _long_short(size) if size else (0.0, 0.0)
    fixture = any((signs or {}).get(k) for k in FIXTURE_SIGNS)
    for t in texts or []:
        named = text_types([t])
        if not named:
            continue
        ftype = named[0]
        fits_it = size and (fits_named(ftype, long_, short) or (ftype in HUNG_EQUIPMENT and floor_tank(t, long_, short)))
        if fits_it and not (fixture and ftype in HUNG_EQUIPMENT):
            if ftype not in names:
                names.append(ftype)
            continue
        kind = "mounted_over" if ftype in HUNG_EQUIPMENT else ("bay_label" if ftype in FLOOR_APPLIANCES
                                                               else "part_label")
        notes.append({"id": t.get("id") if isinstance(t, dict) else None,
                      "text": t.get("text") if isinstance(t, dict) else str(t), "kind": kind, "names": ftype})
    return names, notes


def _piece_size(piece: dict):
    g = piece.get("drawn_footprint") or piece.get("footprint") or {}
    return g.get("size") or None


def piece_signs(piece: dict) -> dict:
    """The fixture signs the piece's strokes draw (``drawn_signs``) and those of its drawn sub-outlines."""
    out = {k: v for k, v in (piece.get("drawn_signs") or {}).items() if v}
    for p in piece.get("drawn_parts") or []:
        if isinstance(p, dict):
            out.update({k: v for k, v in (p.get("signs") or {}).items() if v})
    return out


def piece_text_types(piece: dict) -> list[str]:
    """The types the texts drawn inside a piece name as the piece itself (``drawn_texts``, ``text_names``: only those
    whose product range the piece's drawn outline fits)."""
    return text_names(piece.get("drawn_texts") or [], _piece_size(piece), piece_signs(piece))[0]


def piece_text_notes(piece: dict) -> list[dict]:
    """The texts drawn inside a piece that name something on, over or in it (``text_names``' notes)."""
    return text_names(piece.get("drawn_texts") or [], _piece_size(piece), piece_signs(piece))[1]


def text_excludes(piece: dict, ftype: str) -> bool:
    """True when the texts inside the piece rule ``ftype`` out: a text naming the piece itself names another type, or a
    washer's or dishwasher's bay label keeps a sink or another appliance out of the bay (M1 / point 7 of the round 5a4
    review). A heater hung over it, or a fixture word on a run, never does."""
    names = piece_text_types(piece)
    if names:
        return ftype not in names
    size = _piece_size(piece)
    if not size:
        return False
    long_, short = _long_short(size)
    if long_ > BAY_MAX_M[0] + 1e-9 or short > BAY_MAX_M[1] + 1e-9:
        return False                       # B8 e: a run, not a bay: the label is a note on it
    return any(n["kind"] == "bay_label" and ftype in BAY_EXCLUDES and ftype != n["names"]
               for n in piece_text_notes(piece))


QUESTION_ROOMS = ("bathroom", "shower", "wc", "toilet")     # the wet rooms whose pieces' parts add question choices


TUB_SHAPE = (1.4, 1.8, 1.2)       # an outline at least this long, this elongated and at most this deep is a tub's


def explains_parts(size) -> bool:
    """True when an outline of ``size`` is itself a bath fixture whose shape explains the parts drawn inside it (a tub's
    rounded end with its drain, a tray's corner): it fits a bathtub or a shower tray, or it is tub-shaped
    (``TUB_SHAPE``: real06's 2.54 x 1.01 m tub with its 1.19 x 0.54 m end)."""
    if not size:
        return False
    long_, short = _long_short(size)
    if short <= 0:
        return False
    tub_like = long_ >= TUB_SHAPE[0] and long_ / short >= TUB_SHAPE[1] and short <= TUB_SHAPE[2]
    return tub_like or fits_named("bathtub", long_, short) or fits_named("shower", long_, short)


def question_types(parts, texts, room_type: Optional[str], size=None) -> list[str]:
    """Round 5a4: the extra choices of a piece's AI question (``recognition.symbols.question_facts``) for an outline of
    ``size`` (m): the type a word written inside it names when the outline fits that type (``text_names``: a heater or
    boiler word gives ``technical_equipment`` only to an outline of at most 1.2 m, never to a 5.75 m counter run or a
    2.00 x 1.73 m bathroom cluster; a bidet or dishwasher word names no schema type) and, in a wet room, the fixture
    types a drawn part with a fixture sign fits (a cluster holding a basin's oval offers the basin), unless the outline
    is itself a bath whose shape explains its parts (``explains_parts``: a tub's end is no basin)."""
    from wenart.recognition import schemas as RSC

    out: list[str] = []
    signs = {}
    for p in parts or []:
        if isinstance(p, dict):
            signs.update({k: v for k, v in (p.get("signs") or {}).items() if v})
    for t in text_names(texts, size, signs)[0]:
        choice = RSC.TECHNICAL_EQUIPMENT if t == "technical" else t
        if choice in RSC.SYMBOL_ANSWER_CHOICES and choice not in out:
            out.append(choice)
    if str(room_type or "") not in QUESTION_ROOMS or explains_parts(size):
        return out
    for p in parts or []:
        signs = (p.get("signs") or {}) if isinstance(p, dict) else {}
        if not any(signs.get(k) for k in FIXTURE_SIGNS) or (signs.get("cross") and not signs.get("drain")):
            continue
        try:
            long_, short = _long_short(p["size"])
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


def _tub_shaped(size) -> bool:
    """An outline at least ``TUB_SHAPE`` long and elongated and at most that deep (pure)."""
    long_, short = _long_short(size)
    return short > 0 and long_ >= TUB_SHAPE[0] and long_ / short >= TUB_SHAPE[1] and short <= TUB_SHAPE[2]


def _outer_parts(raw: list, skip: set, drained=frozenset()) -> tuple[list[dict], set, set]:
    """The outer drawn parts (``candidates``) without the parts of index ``skip`` (those of index ``drained`` with the
    drain of the box they stood in), the indexes of the parts that turn out to be a box round a smaller inner tray (an
    inner outline under ``RIM_AREA`` of it with a tray's sign) and of the trays that take its drain."""
    parts = [(k, dict(p, signs=dict(p.get("signs") or {}, **({"drain": True} if k in drained else {}))))
             for k, p in enumerate(raw) if k not in skip]
    parts.sort(key=lambda kp: -float(kp[1]["size"][0]) * float(kp[1]["size"][1]))
    outer: list[tuple[int, dict, object]] = []
    boxes: set = set()
    takes: set = set()
    for k, p in parts:
        r = _rect(p)
        host = next(((j, q, rq) for j, q, rq in outer if r.area > 0
                     and r.intersection(rq).area >= NEST_SHARE * r.area), None)
        if host is None:
            outer.append((k, p, r))
            continue
        j, q, rq = host
        # 30 Nov 2026 (round 5c-B, B8 c: a tub holding a 0.70 m square with a diagonal became a 0.70 m shower and no
        # tub): a tub-shaped host with its own drain is the fixture itself; the square at its end (its shower end, its
        # screen) gives its signs to it like any inner outline
        tub_host = bool(q["signs"].get("drain")) and _tub_shaped(q["size"])
        if r.area < RIM_AREA * rq.area and any(p["signs"].get(s) for s in TRAY_SIGNS) \
                and max(float(v) for v in p["size"][:2]) >= TILE_M and not tub_host:
            boxes.add(j)
            if q["signs"].get("drain"):
                p["signs"]["drain"] = True          # one drain: the falls run to it
                takes.add(k)
            outer.append((k, p, r))
            continue
        q["signs"].update(p["signs"])
        ratio_p = float(p["size"][0]) / float(p["size"][1])
        ratio_q = float(q["size"][0]) / float(q["size"][1])
        if r.area >= RIM_AREA * rq.area and abs(ratio_p - ratio_q) <= 0.5:
            q["rim"] = True
    return [p for _k, p, _r in outer], boxes, takes


def candidates(f: dict) -> list[dict]:
    """The piece's candidate outlines: its drawn sub-outlines, outer outlines only (an inner outline, ``NEST_SHARE``
    inside a larger part, gives its signs to it and makes a double rim of a similar shape: ``rim``), and its own outline
    unless a part carries a fixture sign (then the outline is a cluster's box) or a part is that outline; each with the
    texts drawn inside it and its sibling parts (``siblings``)."""
    raw = [p for p in f.get("drawn_parts") or []
           if isinstance(p, dict) and p.get("size") and min(float(v) for v in p["size"]) > 0]
    out, boxes, takes = _outer_parts(raw, set())
    if boxes:
        # round 5a4 review (point 8): a much smaller inner outline with a tray's falls is the tray itself, the larger
        # outline round it a box round the tray and its neighbours (real14's 'Y.banyo': the 0.57 m tray inside a
        # 1.05 x 0.81 m outline running over the wall band): the box is no candidate, the parts it held stand alone
        out, _boxes, _takes = _outer_parts(raw, boxes, takes)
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


def _ramp(d: float, lo: float, hi: float) -> float:
    """1 for a distance at most ``lo``, 0 from ``hi``, linear between."""
    return 1.0 if d <= lo else (0.0 if d >= hi else (hi - d) / (hi - lo))


def side_distances(c: dict, room_poly) -> tuple[float, float]:
    """``(long, short)``: the distance of the candidate's nearer long side and nearer short side to the room's outline
    (9 m without a room)."""
    if room_poly is None:
        return 9.0, 9.0
    ring = room_poly.exterior
    pts = G.rotated_rectangle(tuple(c["center"][:2]), (float(c["size"][0]), float(c["size"][1])),
                              float(c["rotation_deg"]))
    d = [9.0, 9.0]
    for k in range(4):
        a, b = pts[k], pts[(k + 1) % 4]
        d[k % 2] = min(d[k % 2], ring.distance(_point(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))))
    return d[0], d[1]


def wall_contact(c: dict, room_poly) -> tuple[float, float, float]:
    """``(flush_long, near_long, near_short)``, each 0..1 (round 5a4 review point 9: ramps, so a decision never flips
    on millimetres of a wall distance): a long side standing on its wall (``FLUSH_RAMP_M``: a basin's back, a counter),
    and a long or a short side at a wall with a gap (``NEAR_RAMP_M``: a WC's short side behind its cistern frame, a
    tray in its corner). real09's wall-hung WC (its short side 0.13 m from the wall, a long side 0.15 m from a side
    wall) and real10's 'Duş' WC (0.14 m and 0.12 m) both read as standing on their short side."""
    dl, ds = side_distances(c, room_poly)
    return _ramp(dl, *FLUSH_RAMP_M), _ramp(dl, *NEAR_RAMP_M), _ramp(ds, *NEAR_RAMP_M)


def back_side(c: dict, room_poly) -> Optional[str]:
    """Which sides of the candidate stand on a wall of the room (within ``BACK_REACH_M``): 'long', 'short', 'both' (a
    corner) or None."""
    dl, ds = side_distances(c, room_poly)
    on = {s for s, d in (("long", dl), ("short", ds)) if d <= BACK_REACH_M}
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
        return long_ <= 1.2 and short <= 0.65         # a wall-hung heater or boiler, or its cupboard, is shallow
    if ftype == "dishwasher":
        return 0.40 <= short and long_ <= 0.66
    if ftype == "cabinet":
        return short >= 0.25
    return True


NAMED_TOLERANCE = 1.15           # a fixture or appliance a text names may be drawn this much off its product range


def fits_named(ftype: str, long_: float, short: float) -> bool:
    """The outline fits the type a text inside it names: the product range with the drawing tolerance
    (``NAMED_TOLERANCE``, as the AI's choices); a heater or boiler is at most 1.2 m (``fits``), never more."""
    if ftype in HUNG_EQUIPMENT:
        return fits(ftype, long_, short)
    k = NAMED_TOLERANCE
    steps = (1.0, k, 1.0 / k)                         # each side on its own (real14's 0.65 x 0.5499 m washer bay)
    return any(fits(ftype, max(long_ * a, short * b), min(long_ * a, short * b)) for a in steps for b in steps)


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
        if t in sc and abs(v) > 1e-9:
            sc[t] += v
            ev[t].append(f"{why} {round(v, 2):+g}")

    # a text names the candidate only when the candidate fits the type it names (M1 of the round 5a4 review); a heater
    # word at a tub's end, a washer's bay label on a run, a fixture word on a cluster are notes, never its type
    named, _notes = text_names(c.get("texts") or [], c["size"], c.get("signs"))
    if named:
        t = named[0]
        word = next((x.get("text") for x in c.get("texts") or [] if text_types([x]) == [t]), None)
        sc = {t: TEXT_SCORE}
        ev.setdefault(t, []).append(f"the text {word!r} inside it names a {t}")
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
    flush_long, near_long, near_short = wall_contact(c, ctx.room_poly)
    corner = min(near_long, near_short)                       # a tray in its corner
    short_back = near_short * (1.0 - flush_long)              # standing on its short side (a WC's cistern side)
    wl, ws = near_long, near_short
    wet_sign = drain or quad or diag or cross or curved
    # a drain with fall lines (a diagonal, or an X falling to it) is a shower tray whatever its drawn size (round 5a4
    # review M2: size never vetoes it; the seat takes the nearest real tray, drawn_footprint kept)
    # (never a tub-sized outline: real15's 2.05 x 0.99 m tub with its drain and the diagonal of its bath screen)
    # 30 Nov 2026 (B8 a): never an X on a square smaller than any tray (a floor drain box, a washer drawn with an X)
    small_x = cross and drain and short < TRAY_MIN_SHORT_M
    # 30 Nov 2026 (B8 b): fall lines ending at the drain (or an X falling to it) on a tub-long outline: a walk-in tray
    tub_long = long_ >= TUB_SHAPE[0] and short <= 0.95
    walk_in = drain and (bool(s.get("falls")) or cross) and tub_long and long_ <= TRAY_OVERRIDE_MAX_M
    if drain and (diag or cross) and TILE_M <= long_ <= TRAY_OVERRIDE_MAX_M and not (long_ >= TUB_SHAPE[0]
                                                                                   and short <= 0.9) \
            and "shower" not in sc and not small_x:
        sc["shower"] = 0.0
        ev["shower"].append("a drain with fall lines: a tray whatever its drawn size (a misread size)")
    if walk_in and "shower" not in sc:
        sc["shower"] = 0.0
        ev["shower"].append("fall lines to its drain on a tub-long outline: a walk-in tray (a misread size)")
    if small_x:
        add("none", SMALL_X_NONE, "an X with a drain on a square smaller than any tray: a floor drain box or a washer "
                                  "drawn with an X")
    if walk_in:
        add("shower", WALK_IN_FALLS, "its fall lines end at the drain (a walk-in tray)")
        add("bathtub", -WALK_IN_FALLS, "fall lines to its drain: a tub's drain takes none")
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
    add("shower", 0.5 * corner, "in a corner")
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
    add("washbasin", 1.0 * flush_long, "a long side on its wall")
    add("washbasin", -1.0 * short_back, "a short side on its wall")
    if 1.15 <= ratio <= 1.45:
        add("washbasin", 0.5, "wider than deep")
    elif ratio < 1.1:
        add("washbasin", -0.5, "square")
    # WC and bidet
    if curved:
        add("toilet", 1.5, "a rounded bowl")
        add("bidet", 0.5, "a rounded bowl")
    add("toilet", 1.5 * short_back, "its short (cistern) side on its wall")
    add("bidet", 0.5 * short_back, "its short side on its wall")
    add("toilet", -1.0 * flush_long, "a long side on its wall")
    if ratio >= 1.6:
        add("toilet", 1.0, "an elongated bowl")
    if _cistern(c, ctx.room_poly):
        add("toilet", 2.0, "a cistern rectangle at its wall end")
    if ctx.wc_built:
        add("bidet", 1.5, "beside the room's WC")
    # washing machine
    if ratio <= 1.1:
        add("washing_machine", 2.0, "a square cabinet")
        add("washing_machine", 0.5 * max(wl, ws), "on a wall")
        if drain and not curved:
            add("washing_machine", 0.5, "knob circles")
        if curved:
            add("washing_machine", 0.5, "rounded corners")
    # cabinet: a plain rectangle
    if not wet_sign:
        add("cabinet", 1.0, "a plain rectangle")
    # a door tag inside it ('80/210'): the outline is a door's passage or swing, no fixture (round 5a4, point 5)
    tag = next((t.get("text") for t in c.get("texts") or [] if isinstance(t, dict)
                and door_tag(t.get("text"), (long_, short))), None)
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
        poly = RB.outline_polygon(room, "wet_fixtures.room_context")
    except (KeyError, TypeError, ValueError):
        poly = None
    filled = {role for role, types in ROLE_TYPES.items()
              if any(g.get("type") in types and g.get("build") is not False for g in mates)}
    miss = set(missing) if missing is not None else {r for r in ROLE_TYPES if r not in filled}
    return Context(room_poly=poly if poly is not None and not poly.is_empty else None,
                   wet=str(room.get("room_type") or "") in ("bathroom", "shower", "wc", "toilet"),
                   missing=frozenset(miss - filled), filled=frozenset(filled),
                   wc_built=any(g.get("type") == "toilet" and g.get("build") is not False for g in mates))
