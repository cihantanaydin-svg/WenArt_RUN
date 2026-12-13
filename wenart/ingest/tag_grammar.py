"""One size-tag grammar for the whole pipeline (27 Nov 2026, audit fix round 5a, rule R09).

What: ``parse(text, layer=None) -> SizeTag | None`` reads a door or window size tag as the drawings write it: an
optional code (one to three letters and up to two digits, then '-', ':', '.', '=' or a space: 'CK3 350/220',
'K3-100/210', 'P2:60/60', 'K 100/210', 'K1: 90/210'), the width and the height in cm ('70/150') and optional trailing
words ('180/210 FRANSIZ PENCERE', '200/210 SÜRGÜ KAPI', 'PORTE-FENÊTRE', 'French window'). It returns the width, the
height, the code, the kind the code or the words name (``door``, ``window``, ``french_window`` or None when the tag does
not say), the operation they name (``sliding``, ``folding`` or None) and whether they say glass.

A code whose type number runs straight into the width (28 Nov 2026, round 5a fix-up TAGS-1: real14's POZ layer writes
'K290/210', 'K180/210', 'P150/50' beside 'K2100/210' and 'P3130/150'): a glued 4- or 5-digit group is the type number
and a 3-digit width ('K2100' = K2 + 100, 'P3130' = P3 + 130); a glued 3-digit group reads both ways: the type number
and a 2-digit width first ('K290' = K2 + 90, the old readers' reading), the 3-digit width as ``w_alt_cm`` ('K290' =
2.90 m). ``glued_convention(texts)`` decides per drawing and per code: a glued 4-digit group a door or window code
names, read one way only, proves the type-number convention for that code and ``parse(text, convention=...)`` then
reads its 3-digit groups one way only. A glued 4-digit group reads two ways too (1 + 3 and 2 + 2 digits, each width
30-600 cm). An ambiguous tag
never sets a width alone: a reader takes the reading an opening's own width agrees with (``pick``) or leaves the width
as read.

Not tags: stair formulas ('(19X17.36Rh=330/27)', '17x17.64Rh=300/27': ``stair_formula.FORMULA_RE`` and every text with
'Rh', 'H=' or brackets; they go to the stair reader, R24), texts on a dimension or axis layer, numbers of one digit
('1/50' is a scale) and codes of the formula letters (R, RH, H, G, N).

Why: about fourteen regular expressions read size tags, each with its own prefix rule; three of them rejected
'CK3 350/220' and 'K3-100/210' and none accepted '180/210 FRANSIZ PENCERE' (real15's glass doors built as windows,
real17's French windows built as pairs of small windows, real06's 'K3-100/210' entrance door). Every reader of the
pipeline now asks this module and decides by the kind it returns.

How: pure text parsing on ``textfold.fold_ascii`` text, upper case; the layer's role from ``layer_names``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Optional

from wenart.textfold import fold_ascii

# the code: 1-3 letters, then its type number (1-2 digits) and a separator ('-', ':', '.', '=' or a space), or a
# separator alone, or the digits glued to the width (``run``: 'K290', 'K2100', read by ``_glued``)
TAG_RE = re.compile(r"^\s*(?:(?P<code>[A-Z]{1,3})(?P<gap>\s*)"
                    r"(?:(?P<num>\d{1,2})(?:\s*(?P<sep>[-:.=])\s*|\s+)|(?P<sep0>[-:.=])\s*)?)?"
                    r"(?P<run>\d{2,5})\s*/\s*(?P<h>\d{2,3})"
                    r"(?P<words>(?:\s+[A-Z][A-Z0-9 .'\-]*)?)\s*$")
GLUED_MIN_W_CM = 30             # a glued 3-digit group reads as type number + width when its last two digits are this
GLUED_MAX_W_CM = 600            # ... and as one width when it is at most this (every reading of a width: 30-600 cm)
WINDOW_MIN_H_CM = 30            # 5a3 (B7): a window tag proving the convention is at least this high
GLUED_MIN_W2_CM = 40            # 28 Nov 2026 (OPENINGS2-4): a glued 4-digit group reads K12 + 2-digit width only from
#                                 this width ('P3130' is P3 + 130, never P31 + 30)
TYPE_WORDS = ("TIP", "TYPE", "TYP", "TUR", "TURU")    # 'TİP A', 'TÜR B': a type note, it names no door or window
FORMULA_CODES = ("R", "RH", "H", "G", "N")
# kind from the code (first match wins): door codes (kapı, door, cam kapı, sürgü kapı, balkon kapısı), window codes
DOOR_CODES = ("K", "KP", "CK", "SK", "DK", "GK", "YK", "BK", "PK", "AK", "D", "DR", "T")
WINDOW_CODES = ("P", "W", "F", "CP", "SP", "V", "PN", "PE")
GLAZED_CODES = ("CK", "CP")
SLIDING_CODES = ("SK", "SP")
# kind and operation from the trailing words
FRENCH_WORDS = ("FRANSIZ", "FRENCH", "PORTE-FENETRE", "PORTEFENETRE", "FENETRE-PORTE", "BALKONTUR")
WINDOW_WORDS = ("PENCERE", "PENCERESI", "WINDOW", "FENSTER", "FENETRE", "VITRIN", "VITRINE")
DOOR_WORDS = ("KAPI", "KAPISI", "DOOR", "PORTE")     # never TUR: the Turkish TÜR is a type (TAGS-9)
SLIDING_WORDS = ("SURGU", "SURGULU", "SLIDING", "SCHIEBE", "SCHIEBETUR", "COULISSANTE")
FOLDING_WORDS = ("KATLANIR", "FOLDING", "FALT", "FALTTUR")
GLASS_WORDS = ("CAM", "CAMLI", "GLASS", "GLAZED", "GLAS", "VITRE")
NOT_TAG_ROLES = ("dimension", "axis")
DOOR_HIGH_CM = 180              # a tag this high names a door's size when its code and words do not say
FULL_HEIGHT_CM = 200            # a window tag this high is floor-level glass (a French window)


@dataclass(frozen=True)
class SizeTag:
    text: str                   # the text as written (stripped)
    w_cm: int
    h_cm: int
    code: str = ""              # the letters of the code ('', 'K', 'CK', 'P')
    number: str = ""            # the digits after them ('', '3')
    kind: Optional[str] = None  # 'door' | 'window' | 'french_window' | None (the tag does not say)
    operation: Optional[str] = None   # 'sliding' | 'folding' | None
    glazed: bool = False
    words: str = ""             # the trailing words, folded upper case
    w_alt_cm: Optional[int] = None    # a glued 3-digit group's other reading ('K290/210': 90 cm, alt 290 cm; TAGS-1)

    @property
    def w(self) -> float:
        return self.w_cm / 100.0

    @property
    def h(self) -> float:
        return self.h_cm / 100.0

    @property
    def ambiguous(self) -> bool:
        """A glued 3-digit group the drawing does not decide: the width reads two ways (``w_alt_cm``)."""
        return self.w_alt_cm is not None

    @property
    def widths(self) -> tuple:
        """The width readings in m: the first reading, then the other one of an ambiguous tag."""
        return (self.w,) + ((self.w_alt_cm / 100.0,) if self.w_alt_cm is not None else ())

    def pick(self, width_m, tol: Optional[float] = None) -> Optional["SizeTag"]:
        """The tag read with the width reading nearest ``width_m`` (an opening's own width), one way only; None when
        ``tol`` is given and no reading is within it."""
        try:
            ref = float(width_m)
        except (TypeError, ValueError):
            return None if self.ambiguous else self
        best = min(self.widths, key=lambda w: abs(w - ref))
        if tol is not None and abs(best - ref) > tol:
            return None
        if not self.ambiguous:
            return self
        return replace(self, w_cm=int(round(best * 100)), w_alt_cm=None)

    @property
    def bare(self) -> bool:
        """No code and no words: a plain 'W/H'."""
        return not self.code and not self.words

    @property
    def says_door(self) -> bool:
        return self.kind == "door"

    @property
    def says_window(self) -> bool:
        return self.kind in ("window", "french_window")

    @property
    def floor_level(self) -> bool:
        """Floor-level glass: a French window by its words, or a window or door tag this high (``FULL_HEIGHT_CM``)."""
        return self.kind == "french_window" or self.h_cm >= FULL_HEIGHT_CM

    def as_dict(self) -> dict:
        out = {"text": self.text, "w": self.w, "h": self.h, "code": self.code + self.number, "kind": self.kind,
               "operation": self.operation, "glazed": self.glazed, "words": self.words}
        if self.w_alt_cm is not None:
            out["w_alt"] = self.w_alt_cm / 100.0
        return out


def _fold(text) -> str:
    return " ".join(fold_ascii(str(text or "")).upper().split())


def is_formula(text) -> bool:
    """A stair formula or a text of one ('19X17.36Rh=330/27', 'Rh=330/27', '(17x 17.65 / 28)') (pure)."""
    from wenart.ingest.generic import stair_formula as SF

    up = _fold(text)
    if not up:
        return False
    if "(" in up or ")" in up or re.search(r"(?<![A-Z])R\s*H?\s*[=:]|(?<![A-Z])H\s*=", up):
        return True
    return SF.FORMULA_RE.search(up) is not None and SF.parse(up) is not None


def _layer_skipped(layer) -> bool:
    if not layer:
        return False
    from wenart.ingest.generic import layer_names as LN

    return LN.layer_role(layer) in NOT_TAG_ROLES


def _conv_of(convention, code: str) -> Optional[str]:
    """The drawing's convention for one code (``glued_convention``: per code; a plain string applies to every code)."""
    if isinstance(convention, dict):
        return convention.get(code)
    return convention


def _glued(run: str, coded: bool, glued: bool, convention: Optional[str]):
    """``(number, width_cm, alt_cm)`` of the digits before '/' (module docstring, TAGS-1), or None: not a tag.
    28 Nov 2026 (round 5a2, OPENINGS2-4): a glued 4-digit group reads two ways too, a 1-digit type and a 3-digit width
    first, a 2-digit type and a 2-digit width (from ``GLUED_MIN_W2_CM``), each only with a width of
    ``GLUED_MIN_W_CM``-``GLUED_MAX_W_CM``; a 5-digit one a 2-digit type and a 3-digit width; a group of 4 or more digits
    spaced from its code ('ADA 1250/12') is no tag."""
    if len(run) == 2:
        return "", int(run), None
    if len(run) == 3:
        if not glued or run[1] == "0" or int(run[1:]) < GLUED_MIN_W_CM:
            return "", int(run), None
        alt = int(run) if int(run) <= GLUED_MAX_W_CM and convention != "type_number" else None
        return run[0], int(run[1:]), alt
    if not coded or not glued:
        return None                         # '2100/210', 'ADA 1250/12' are no tags
    if len(run) == 5:
        w = int(run[2:])
        return (run[:2], w, None) if GLUED_MIN_W_CM <= w <= GLUED_MAX_W_CM else None
    one = int(run[1:]) if GLUED_MIN_W_CM <= int(run[1:]) <= GLUED_MAX_W_CM else None
    two = int(run[2:]) if GLUED_MIN_W2_CM <= int(run[2:]) <= GLUED_MAX_W_CM else None
    if one is not None and two is not None and one != two:
        # 5a3 (B7): both readings are type-number readings; the convention cannot choose between them (a drawing
        # with 'K2100/210' and 'K1290/210': K12 + 90 or K1 + 290), the opening's width picks
        return run[:1], one, two
    if one is not None:
        return run[:1], one, None
    if two is not None:
        return run[:2], two, None
    return None


def parse(text, layer=None, convention=None) -> Optional[SizeTag]:
    """The size tag ``text`` writes (module docstring), or None (pure). ``layer``: the text's layer; a text on a
    dimension or axis layer is never a tag. ``convention``: the drawing's (``glued_convention``); 'type_number' reads a
    glued 3-digit group as the type number and a 2-digit width only."""
    up = _fold(text)
    if not up or "/" not in up or _layer_skipped(layer) or is_formula(up):
        return None
    m = TAG_RE.match(up)
    if not m:
        return None
    code, num = (m.group("code") or ""), (m.group("num") or "")
    if code in FORMULA_CODES:
        return None
    sep = m.group("sep") or m.group("sep0")
    if sep == "=" and code not in DOOR_CODES + WINDOW_CODES:
        return None
    run = m.group("run")
    if num and len(run) > 3:
        return None
    if num:
        got = ("", int(run), None)
    else:
        got = _glued(run, bool(code), bool(code) and not sep and not m.group("gap"), _conv_of(convention, code))
    if got is None:
        return None
    num = num or got[0]
    words = " ".join(m.group("words").split())
    toks = set(words.replace("-", " ").split()) | ({words.replace(" ", "")} if words else set())
    kind = operation = None
    glazed = code in GLAZED_CODES
    if code in DOOR_CODES:
        kind = "door"
    elif code in WINDOW_CODES:
        kind = "window"
    if code in SLIDING_CODES:
        operation = "sliding"
    if toks & set(FRENCH_WORDS) or ("PORTE" in toks and "FENETRE" in toks):
        kind, glazed = "french_window", True
    elif toks & set(DOOR_WORDS):
        kind = "door"
    elif toks & set(WINDOW_WORDS):
        kind = "window"
    if toks & set(SLIDING_WORDS):
        operation = "sliding"
    elif toks & set(FOLDING_WORDS):
        operation = "folding"
    if toks & set(GLASS_WORDS):
        glazed = True
    typed = bool(words) and words.split()[0] in TYPE_WORDS and len(words.split()) <= 2
    if words and kind is None and operation is None and not glazed and not typed:
        return None                         # words that name no door or window: not a size tag ('120/90 TEZGAH')
    return SizeTag(text=str(text).strip(), w_cm=got[1], h_cm=int(m.group("h")), code=code, number=num,
                   kind=kind, operation=operation, glazed=glazed, words=words, w_alt_cm=got[2])


def _text_of(t) -> str:
    if isinstance(t, dict):
        return str(t.get("text") or "")
    return str(getattr(t, "text", t) or "")


def glued_convention(texts) -> Optional[dict]:
    """``{code: 'type_number'}`` for every door or window code (``DOOR_CODES``, ``WINDOW_CODES``) the drawing glues to a
    3-digit width in a group read one way only ('K2100/210': 'K'; 'P3130/150': 'P'): that code's glued 3-digit groups
    ('K290/210') are the type number and a 2-digit width; None when no code is proven (pure; TAGS-1; round 5a2,
    OPENINGS2-4: per code and only from glued texts a door or window code names, never 'ADA 1250/12')."""
    out: dict = {}
    for t in texts or []:
        up = _fold(_text_of(t))
        if "/" not in up or not up[:1].isalpha():
            continue
        m = TAG_RE.match(up)
        if not m or not m.group("code") or m.group("num") or m.group("sep") or m.group("sep0") or m.group("gap") \
                or len(m.group("run")) < 4:
            continue
        code = m.group("code")
        if code not in DOOR_CODES + WINDOW_CODES or code in out:
            continue
        tag = parse(up)
        if tag is None or tag.ambiguous or len(tag.number) != 1:
            continue
        if code in DOOR_CODES and tag.h_cm < DOOR_HIGH_CM:
            continue                            # 'D1200/50' names no door: it proves nothing
        if code in WINDOW_CODES and tag.h_cm < WINDOW_MIN_H_CM:
            continue                            # 5a3 (B7): 'P2100/12' names no window
        out[code] = "type_number"
    return out or None


# Round R5 (cause 6): a size tag the drafter wrote as several short texts ('P10', '470', '205': the code with its number, the width, the
# height), side by side or one under the other. ``join_split`` reads them as one tag.
TAG_JOIN_GAP_M = 0.30           # parts of one tag stand this close (the clear gap between their boxes), no farther (= defaults.yaml reading_agent.tag_join_gap_m)
TAG_PART_RE = re.compile(r"^[A-Za-z]{0,3}\d{1,4}$")      # one part: a code with its number ('P10'), or a number ('470')
TAG_PART_MAX = 4                # a tag is written as at most this many parts
TAG_PART_HEIGHT_TOL = 0.25      # the parts' text heights agree within this share
TAG_PART_ANGLE_DEG = 5.0        # ... and so do their rotations
TAG_PART_WIDTH_PER_HEIGHT = 0.6   # the width of a character in text heights, where a text carries no box
TAG_PART_SIZE_CM = (30, 600, 400)   # parts read as a tag only when the width is 30-600 cm and the height 30-400 cm ('P10/470' is no size)


def join_split(items, text_of, centre_of, height_of, layer_of=lambda t: None, rotation_of=lambda t: 0.0, gap: float = TAG_JOIN_GAP_M,
               width_per_height: float = TAG_PART_WIDTH_PER_HEIGHT, convention=None) -> list:
    """The size tags written as several short texts (pure; all lengths in the unit of ``centre_of`` and ``height_of``, ``gap`` too): texts
    of one layer, one rotation and one height (``TAG_PART_HEIGHT_TOL``), each a ``TAG_PART_RE`` part that is no tag alone, whose boxes (the
    text's width from its characters and height) are at most ``gap`` apart, on one line or one under the other, form a group of two to
    ``TAG_PART_MAX`` parts that holds a code (a part that starts with a letter: never bare numbers alone, review 1.1). The group in reading order (top to bottom, left to right) is a tag when its parts read as one: joined by a
    space, as a code and ``W/H``, or as ``W/H`` (``parse``, never an ambiguous width). Each text joins at most one group.
    ``[{"items": [...], "text": the tag, "centre": (x, y), "height": h}]``."""
    import math

    parts = []
    for it in items or []:
        text = str(text_of(it) or "").strip()
        h = float(height_of(it) or 0.0)
        if text and h > 0 and TAG_PART_RE.match(text) and parse(text, layer_of(it), convention) is None:
            parts.append((it, text, h, tuple(centre_of(it)), float(rotation_of(it) or 0.0), layer_of(it)))
    parent = list(range(len(parts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (_a, ta, ha, ca, ra, la) in enumerate(parts):
        for j in range(i + 1, len(parts)):
            _b, tb, hb, cb, rb, lb = parts[j]
            if la != lb or abs((ra - rb + 180.0) % 360.0 - 180.0) > TAG_PART_ANGLE_DEG or abs(ha - hb) > TAG_PART_HEIGHT_TOL * max(ha, hb):
                continue
            r = math.radians(ra)
            ux, uy, nx, ny = math.cos(r), math.sin(r), -math.sin(r), math.cos(r)
            dx, dy = cb[0] - ca[0], cb[1] - ca[1]
            along, across = abs(dx * ux + dy * uy), abs(dx * nx + dy * ny)
            wa, wb = len(ta) * ha * width_per_height, len(tb) * hb * width_per_height
            h = max(ha, hb)
            same_line = across <= 0.5 * h and along - (wa + wb) / 2.0 <= gap
            stacked = along <= (max(wa, wb) / 2.0 + 0.5 * h) and across - (ha + hb) / 2.0 <= gap and across > 0.5 * h
            if same_line or stacked:
                parent[find(i)] = find(j)
    groups: dict = {}
    for i in range(len(parts)):
        groups.setdefault(find(i), []).append(parts[i])
    out = []
    for g in groups.values():
        if not 2 <= len(g) <= TAG_PART_MAX:
            continue
        r = math.radians(g[0][4])
        ux, uy, nx, ny = math.cos(r), math.sin(r), -math.sin(r), math.cos(r)
        h = max(x[2] for x in g)
        g = sorted(g, key=lambda x: (-round((x[3][0] * nx + x[3][1] * ny) / (0.5 * h)), x[3][0] * ux + x[3][1] * uy))
        texts = [x[1] for x in g]
        if not any(t[:1].isalpha() for t in texts):
            # review 1.1: bare numbers are no tag (two chain-dimension values side by side are not a door's size); the stacked width over height of
            # a plain text layer is the ingest's pair rule (``core.paired_size_tags``), which keeps its own checks. A tag of several texts holds its code.
            continue
        forms = [" ".join(texts)]
        if texts[0][:1].isalpha() and len(texts) >= 3:
            forms.append(texts[0] + " " + "/".join(texts[1:]))
        forms.append("/".join(texts))
        # round S6 (cause: a tag whose code stands UNDER its numbers, 'P11' below '373' '205', was never joined): the code is the one
        # part that starts with a letter; written first it is the same tag. Reading order is only the order of the other forms.
        codes = [t for t in texts if t[:1].isalpha()]
        nums = [t for t in texts if not t[:1].isalpha()]
        if len(codes) == 1 and len(nums) >= 2 and texts[0] != codes[0]:
            forms.insert(1, codes[0] + " " + "/".join(nums))
        layer = g[0][5]
        text = next((f for f in forms if (t := parse(f, layer, convention)) is not None and not t.ambiguous
                     and TAG_PART_SIZE_CM[0] <= t.w_cm <= TAG_PART_SIZE_CM[1] and TAG_PART_SIZE_CM[0] <= t.h_cm <= TAG_PART_SIZE_CM[2]), None)
        if text is None:
            continue
        out.append({"items": [x[0] for x in g], "text": text, "height": h, "layer": layer,
                    "centre": (sum(x[3][0] for x in g) / len(g), sum(x[3][1] for x in g) / len(g))})
    return out


def size_cm(text, layer=None, convention=None) -> Optional[tuple[int, int]]:
    """``(width, height)`` in cm of the tag ``text`` writes (the first reading of an ambiguous one), or None (pure)."""
    t = parse(text, layer, convention)
    return (t.w_cm, t.h_cm) if t else None


def door_size(text, min_h_cm: int = DOOR_HIGH_CM, layer=None, convention=None) -> Optional[SizeTag]:
    """The tag when it can be a door's: its code or words do not say window, and it is at least ``min_h_cm`` high
    (pure)."""
    t = parse(text, layer, convention)
    if t is None or t.says_window or t.h_cm < min_h_cm:
        return None
    return t


def window_size(text, layer=None, convention=None) -> Optional[SizeTag]:
    """The tag when it can be a window's: its code or words do not say door (pure)."""
    t = parse(text, layer, convention)
    return None if t is None or t.says_door else t


def says_window(text, layer=None) -> bool:
    """The text is a size tag whose code or words say window ('P:120/150', '180/210 FRANSIZ PENCERE') (pure)."""
    t = parse(text, layer)
    return t is not None and t.says_window


def says_door(text, layer=None) -> bool:
    """The text is a size tag whose code or words say door ('K3-100/210', 'CK3 260/240', '200/210 SÜRGÜ KAPI')."""
    t = parse(text, layer)
    return t is not None and t.says_door
