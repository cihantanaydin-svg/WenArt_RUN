"""Levels of the plan regions (docs/milestone10.md §3.1 item 3).

What: ``assign_levels(plans, needs_review, warnings)`` gives every plan region (``use: read``) its level from its
title: order, label, kind (``basement``, ``floor``, ``attic``) and how it was decided (``title`` or ``assumed``).

Why: the pipeline stacks the levels by order and the heights map the section's slab bands to them bottom-up.

How: ``level_of`` reads the level word through the M10 level-word table here (Turkish, English, German, French;
``wenart.building.normalise_level_label`` of M2-M9 is unchanged): ``BODRUM`` = -1, ``ZEMİN`` = 0, ``1. KAT`` = 1, ...
An attic (``ÇATI KAT``, ``ATTIC``, ``DACHGESCHOSS``, ``COMBLES``) is the top level: one above the highest other
titled level (at least 1). An untitled plan gets a level only when it is the project's only plan (``L0``
"Ground floor", as M7), when exactly one level between the titled ones is free, or (real06, 24 Oct 2026: two
untitled plans) when no plan is titled and the plans' own floor marks order them: each plan's floor mark (its most
frequent level mark, ``floor_mark``) at least ``FLOOR_STEP_M`` apart, the lowest one within ``GROUND_BAND_M`` of
±0.00 the ground floor, the others counted from it (``assumed``, listed as inferred); otherwise it needs review.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Optional

from wenart import building as B

# 27 Nov 2026 (audit fix round 4, R06): the titles of a habitable attic's plan, on the ASCII-folded upper-case text.
# 27 Nov 2026 (audit fix round 4b, defect 1): 'DUBLEKS ÜST KAT' is no attic word: a duplex's upper floor is a storey
# (a ground-floor duplex's upper floor is the 1st floor, normal flats above it); its order comes from its number or
# from the free place between the titled storeys
# 17 Dec 2026 (round S17): the section's own name of the same storey abbreviates the middle word, 'ÇATI A. PİYESİ'
ATTIC_PLAN_RE_TEXT = (r"(?<![A-Z])C\s*\.\s*A\s*\.\s*P\b\.?|\bCATI\s+ARASI\s+PIYES(?:I|LERI)\b|"
                      r"\bCATI\s+A\s*\.\s*PIYES(?:I|LERI)\b")
ATTIC_PLAN_RE = re.compile(ATTIC_PLAN_RE_TEXT)
# Level words (§3.1 item 3): (order or "top", kind, label, pattern, language).
LEVEL_WORDS: list[tuple[object, str, str, str, str]] = [
    # real10 (1 Nov 2026): the roof terrace floor of an apartment block (its stair house over a flat roof) is the top
    ("top", "roof_terrace", "Teras Katı", r"\bTERAS\.?\s*KATI?\b|\bCATI TERASI\b", "tr"),
    ("top", "roof_terrace", "Roof Terrace", r"\bROOF TERRACE\b", "en"),
    ("top", "roof_terrace", "Dachterrasse", r"\bDACHTERRASSE\b", "de"),
    ("top", "roof_terrace", "Toit-terrasse", r"\bTOIT-TERRASSE\b|\bTOIT TERRASSE\b", "fr"),
    # 24 Nov 2026: 'ÇATI ARASI KATI' / 'ÇATI ARASI PLANI' title the roof storey; 'ÇATI ARASI' alone is a room or space
    # label (real12's sections label the roof space so), never a level title (``SECTION_TOP_RE`` reads it on sections)
    ("top", "attic", "Çatı Katı", r"\bCATI KATI?\b|\bCATI ARASI\s*(?:KATI?|PLANI)\b", "tr"),
    # 27 Nov 2026 (audit fix round 4, R06): a habitable attic's plan is titled 'Ç.A.P.' (çatı arası piyesi) or 'ÇATI
    # ARASI PİYESİ (PLANI)': a level above the top storey. The bare 'ÇATI ARASI' (a roof space) stays no level
    ("top", "attic", "Çatı Arası Piyesi", ATTIC_PLAN_RE_TEXT, "tr"),
    ("top", "attic", "Attic", r"\bATTIC\b|\bLOFT\b", "en"),
    ("top", "attic", "Dachgeschoss", r"\bDACHGESCHOSS\b", "de"),
    ("top", "attic", "Combles", r"\bCOMBLES\b", "fr"),
    (-1, "basement", "Bodrum Kat", r"\bBODRUM\b", "tr"),
    (-1, "basement", "Basement", r"\bBASEMENT\b", "en"),
    (-1, "basement", "Untergeschoss", r"\bUNTERGESCHOSS\b|\bKELLER(?:GESCHOSS)?\b", "de"),
    (-1, "basement", "Sous-sol", r"\bSOUS-SOL\b|\bSOUS SOL\b", "fr"),
    (0, "floor", "Zemin Kat", r"\bZEMIN\b", "tr"),
    (0, "floor", "Ground Floor", r"\bGROUND\b", "en"),
    (0, "floor", "Erdgeschoss", r"\bERDGESCHOSS\b", "de"),
    (0, "floor", "Rez-de-chaussée", r"\bREZ-DE-CHAUSSEE\b|\bREZ DE CHAUSSEE\b", "fr"),
]
_LEVEL_RE = [(o, k, lab, re.compile(p), lang) for o, k, lab, p, lang in LEVEL_WORDS]
# real10 (1 Nov 2026): basements counted downwards (``2. BODRUM KAT`` = -2) and a typical floor plan (``NORMAL KAT``,
# ``TİP KAT``: one plan for every upper floor the sections list); a numbered normal floor (``3. NORMAL KAT``) is that
# floor.
_NTH_BASEMENT_RE = [
    (re.compile(r"\b(\d{1,2})\s*\.\s*BODRUM\b"), "tr", "{n}. Bodrum Kat"),
    (re.compile(r"\b(\d{1,2})\s*(?:ST|ND|RD|TH)\s+BASEMENT\b"), "en", "Basement {n}"),
    (re.compile(r"\bBASEMENT\s+(\d{1,2})\b"), "en", "Basement {n}"),
    (re.compile(r"\b(\d{1,2})\s*\.\s*(?:UG|UNTERGESCHOSS)\b"), "de", "{n}. Untergeschoss"),
    (re.compile(r"\b(\d{1,2})\s*(?:ER|E|EME)\s+SOUS-SOL\b"), "fr", "{n}e sous-sol"),
]
# 24 Nov 2026 (real17's section: '(1.NOR. KAT)' ... '(3.NOR. KAT)'): the abbreviation NOR. is NORMAL
_NTH_NORMAL_RE = re.compile(r"\b(\d{1,2})\s*\.\s*(?:NORMAL\s+|NOR\.\s*|TIP\s+)KAT\b")
# 4 Nov 2026 (real17: '1.2. NORMAL KAT PLANI' read as the 2nd floor only): a title listing its floors ('1.2.', '1-2',
# '2-3-4.', '1,2.') before (NORMAL / TIP) KAT stands for those floors; two numbers joined by '-' are a range
_LISTED_RE = re.compile(r"(?<![\d.,])(\d{1,2}(?:\s*[.,\-/]+\s*\d{1,2})+)\s*\.?\s*((?:NORMAL|TIP)\s+)?KAT\b")
_TYPICAL_RE = [
    (re.compile(r"\bNORMAL KAT\b|\bNOR\.\s*KAT\b|\bTIP KAT\b"), "tr", "Normal Kat"),
    (re.compile(r"\bTYPICAL FLOOR\b|\bTYPICAL PLAN\b"), "en", "Typical Floor"),
    (re.compile(r"\bREGELGESCHOSS\b|\bNORMALGESCHOSS\b"), "de", "Regelgeschoss"),
    (re.compile(r"\bETAGE COURANT\b"), "fr", "Étage courant"),
]
_NTH_RE = [
    (re.compile(r"\b(\d{1,2})\s*\.\s*KAT\b"), "tr", "{n}. Kat"),
    # 2 Nov 2026 (real07: 'I.KAT PLANI'): a floor numbered in Roman numerals
    (re.compile(r"\b(I{1,3}|IV|VI{0,3}|IX|X)\s*\.\s*KAT\b"), "tr", "{n}. Kat"),
    (re.compile(r"\b(I{1,3}|IV|VI{0,3}|IX|X)\s*\.\s*(?:OG|OBERGESCHOSS)\b"), "de", "{n}. Obergeschoss"),
    (re.compile(r"\b(\d{1,2})\s*(?:ST|ND|RD|TH)\s+FLOOR\b"), "en", "{n}th Floor"),
    (re.compile(r"\b(FIRST|SECOND|THIRD|FOURTH)\s+FLOOR\b"), "en", "{w} Floor"),
    (re.compile(r"\b(\d{1,2})\s*\.\s*(?:OG|OBERGESCHOSS)\b"), "de", "{n}. Obergeschoss"),
    (re.compile(r"\b(\d{1,2})\s*(?:ER|E|EME)\s+ETAGE\b"), "fr", "{n}e étage"),
]
_ORDINALS = {"FIRST": 1, "SECOND": 2, "THIRD": 3, "FOURTH": 4, "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5,
             "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}
# 24 Nov 2026 (real17's section prints its storey names in brackets, '(1.BODRUM KAT)', '(3.NOR. KAT)'; the old pattern
# took any bracket holding a digit for a level mark and the storey's name was lost): only a bracket holding a level
# mark ('+5.20', '±0.00', '98,50', a number before KOT / KOTU) is left out
_LEVEL_MARK_IN_BRACKETS_RE = re.compile(r"\([^()]*(?:\d[.,]\d{2}(?!\d)|\d\s*KOTU?\b)[^()]*\)")


@dataclass
class LevelWord:
    order: Optional[int]          # None = the top level (attic)
    kind: str                     # basement | floor | attic
    label: str
    word: str
    language: str
    typical: bool = False         # a typical floor plan: it stands for every upper floor without a plan of its own
    orders: tuple = ()            # 4 Nov 2026: the floors a typical plan's title lists ('1.2. NORMAL KAT' -> (1, 2))


def level_of(text: str) -> Optional[LevelWord]:
    """The level a title names: basement -1, ground 0, ``n. KAT`` / ``n-th FLOOR`` / ``n. OG`` n, attic = the top.
    2 Nov 2026 (real13: ``1.(+5.20 KOTU) KAT PLANI``, ``TERAS.(+13.30 KOTU) KAT PLANI``): a level mark in brackets
    inside the title is left out before the words are read."""
    folded = " ".join(_LEVEL_MARK_IN_BRACKETS_RE.sub(" ", _fold(text)).split())
    for order, kind, label, pattern, lang in _LEVEL_RE:
        if kind != "roof_terrace":                                     # the roof terrace floor first (the top)
            continue
        m = pattern.search(folded)
        if m:
            return LevelWord(order=None, kind=kind, label=label, word=m.group(0), language=lang)
    for pattern, lang, label in _NTH_BASEMENT_RE:
        m = pattern.search(folded)
        if m and int(m.group(1)) > 0:
            n = int(m.group(1))
            return LevelWord(order=-n, kind="basement", label=label.format(n=n), word=m.group(0), language=lang)
    listed = _listed_floors(folded)
    if listed is not None:
        orders, word = listed
        return LevelWord(order=orders[0], kind="floor", label="Normal Kat" if "NORMAL" in word or "TIP" in word
                         else "Kat", word=word, language="tr", typical=True, orders=tuple(orders))
    m = _NTH_NORMAL_RE.search(folded)
    if m and int(m.group(1)) > 0:
        n = int(m.group(1))
        return LevelWord(order=n, kind="floor", label=f"{n}. Normal Kat", word=m.group(0), language="tr")
    for pattern, lang, label in _TYPICAL_RE:
        m = pattern.search(folded)
        if m:
            return LevelWord(order=1, kind="floor", label=label, word=m.group(0), language=lang, typical=True)
    nth = _nth_floor(folded)
    for order, kind, label, pattern, lang in _LEVEL_RE:
        if kind == "roof_terrace":
            continue
        m = pattern.search(folded)
        if m:
            if order == "top" and nth is not None:
                # 27 Nov 2026 (audit fix round 4b, defect 1): a title that numbers its floor ('3. KAT (ÇATI ARASI
                # PİYESİ)') is that floor; the attic word gives only its kind (an attic goes to the top only unnumbered)
                return LevelWord(order=nth.order, kind=kind, label=nth.label, word=nth.word, language=nth.language)
            return LevelWord(order=None if order == "top" else int(order), kind=kind, label=label, word=m.group(0),
                             language=lang)
    return nth


def _nth_floor(folded: str) -> Optional[LevelWord]:
    """The floor a title numbers (``n. KAT``, ``n-th FLOOR``, ``n. OG``, Roman numerals), or None (pure)."""
    for pattern, lang, label in _NTH_RE:
        m = pattern.search(folded)
        if m:
            g = m.group(1)
            n = _ORDINALS[g] if g in _ORDINALS else int(g)
            if n == 0:
                continue
            text_label = label.format(n=n, w=g.capitalize())
            if lang == "en" and label.startswith("{n}"):
                text_label = f"{n}{_suffix(n)} Floor"
            return LevelWord(order=n, kind="floor", label=text_label, word=m.group(0), language=lang)
    return None


def _suffix(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def _fold(text: str) -> str:
    return " ".join(B.fold_ascii(text).upper().split())


ASSUMED_GROUND = ("Ground floor", 0)
FLOOR_STEP_M = 2.0                  # untitled plans ordered by floor marks: marks >= one storey apart
GROUND_BAND_M = (-1.2, 1.5)         # the lowest floor mark in this band (metres from ±0.00) is the ground floor


def floor_mark(region) -> Optional[float]:
    """The floor level a plan's level marks give (real06: ``+0,50`` three times and ``±0,00`` outside -> 0.50): the
    most frequent value among the marks that point at a mark symbol, the highest one on a tie; None without one."""
    from wenart.sheets import units_check as UC

    segs = UC.segments(region.strokes())
    values = [round(rec["value"], 2) for t, rec in UC.mark_records(region.texts) if UC.mark_point(t, segs)]
    if not values:
        return None
    counts = Counter(values)
    return max(counts, key=lambda v: (counts[v], v))


def _by_floor_marks(untitled: list, warnings: list) -> bool:
    """Levels of untitled plans from their floor marks (no plan titled); False (nothing set) when a plan has no
    floor mark, two marks are less than a storey apart, or no mark is near ±0.00."""
    marks = {id(r): floor_mark(r) for r in untitled}
    if any(m is None for m in marks.values()):
        return False
    ordered = sorted(untitled, key=lambda r: marks[id(r)])
    values = [marks[id(r)] for r in ordered]
    if any(b - a < FLOOR_STEP_M for a, b in zip(values, values[1:])):
        return False
    ground = next((i for i, v in enumerate(values) if GROUND_BAND_M[0] <= v <= GROUND_BAND_M[1]), None)
    if ground is None:
        return False
    for i, r in enumerate(ordered):
        order = i - ground
        label = ASSUMED_GROUND[0] if order == 0 else f"Level {order}"
        r.level = {"order": order, "label": label, "id": B.level_id(order), "kind": _kind("floor", order),
                   "method": "assumed", "evidence": [dict(e) for e in r.evidence[:1]]}
        warnings.append(f"{r.file} {r.id}: plan without a level title: level {B.level_id(order)} '{label}' inferred "
                        f"from its floor mark {values[i]:+.2f} m ({len(ordered)} untitled plans ordered by their "
                        f"floor marks)")
    return True


def storey_name_of(text: str) -> Optional[LevelWord]:
    """The storey a text of a SECTION names (17 Dec 2026, round S17): ``level_of`` unless the text titles a plan
    (``titles.is_plan_title``: 'ÇATI KATI PLANI', '1. KAT PLANI'). A region that holds several drawings (real26's section
    region holds the attic plan, the roof plan and the section) carries the plan's title near its sheet's foot; read as a
    storey name on the section's mark line it named the top storey at the ground floor's mark. Pure."""
    lw = level_of(text)
    if lw is None:
        return None
    from wenart.sheets import titles as T

    return None if T.is_plan_title(text) else lw


def storey_words(regions: list) -> dict[int, str]:
    """The storeys the sections name (real10: ``2. BODRUM KAT`` ... ``ZEMİN KAT``, ``1. NORMAL KAT`` ... ``6. NORMAL
    KAT`` beside the slab bands): order -> label, from the level words of the regions' texts (a typical-floor word
    or the top floor names no storey of its own)."""
    out: dict[int, str] = {}
    for r in regions:
        for t in getattr(r, "texts", None) or []:
            lw = storey_name_of(t.text)
            if lw is not None and lw.order is not None and not lw.typical:
                out.setdefault(lw.order, lw.label)
    return dict(sorted(out.items()))


STOREY_MARK_TOL_M = 0.4            # a storey name sits on its floor: the floor mark at most this far above its level


FLOOR_LINE_MIN_M = 2.5              # a storey's floor or slab line in a section runs at least a room's width ...
FLOOR_LINE_TOL_M = 0.05             # ... at the mark's height within this ...


FLOOR_LINE_JOIN_M = 0.3             # ... its pieces (cut at the walls) joined across gaps up to this
SECTION_STOREY_MIN_M = 1.5          # storeys a section names rise at least this much (heights.STOREY_MIN_M)


def mark_evidence(region, marks: list, alpha: float, beta: float) -> dict:
    """``{value: {"on_line": bool, "repeated": bool}}`` of a section's level marks (pure; 12 Nov 2026, review of the
    reader targets): ``on_line`` when the mark stands on a storey's floor or slab line, a horizontal line of the section
    at least ``FLOOR_LINE_MIN_M`` long (its pieces joined across ``FLOOR_LINE_JOIN_M``) that reaches the mark, at its
    symbol's apex (``units_check.mark_point``; else where the straight fit ``value = alpha + beta * y`` puts it);
    ``repeated`` when the section prints the value in two columns at least three text heights apart (both sides of
    the cut, the storey marks of a section). {} when the region has no strokes (the caller then trusts every mark)."""
    from wenart.sheets import units_check as UC

    strokes = getattr(region, "strokes", None)
    segs = UC.segments(strokes()) if callable(strokes) else []
    if not segs or beta <= 0:
        return {}
    tol = FLOOR_LINE_TOL_M / beta
    gap = FLOOR_LINE_JOIN_M / beta
    pieces = sorted(((a[1] + b[1]) / 2.0, min(a[0], b[0]), max(a[0], b[0])) for a, b, _ in segs
                    if abs(a[1] - b[1]) <= tol and abs(b[0] - a[0]) > 0)
    lines: list = []
    for y, x0, x1 in pieces:                           # join the pieces of one line (cut at its walls)
        for ln in lines:
            if abs(ln[0] - y) <= tol and x0 <= ln[2] + gap and x1 >= ln[1] - gap:
                ln[1], ln[2] = min(ln[1], x0), max(ln[2], x1)
                break
        else:
            lines.append([y, x0, x1])
    flat = [ln for ln in lines if ln[2] - ln[1] >= FLOOR_LINE_MIN_M / beta]
    out: dict = {}
    seen: dict = {}
    for t, v in marks:
        mp = UC.mark_point(t, segs)
        x, y = (mp[0], mp[1]) if mp is not None else (t.point[0], (v - alpha) / beta)
        h = max(getattr(t, "height", 0.0) or 0.0, 1e-9)
        key = round(v, 2)
        rec = out.setdefault(key, {"on_line": False, "repeated": False})
        if any(abs(fy - y) <= tol and fx0 - gap <= x <= fx1 + gap for fy, fx0, fx1 in flat):
            rec["on_line"] = True
        if any(abs(x2 - t.point[0]) > 3.0 * max(h, h2) for x2, h2 in seen.get(key, [])):
            rec["repeated"] = True
        seen.setdefault(key, []).append((t.point[0], h))
    return out


def _storey_mark(raw: float, ev: dict, vals: list, floor_below: Optional[float]) -> float:
    """The mark a storey name takes (12 Nov 2026): the highest mark at or just above its floor (``raw``) unless that
    mark is a lone mark inside the storey (a landing, a sill: printed once and on no floor line, ``mark_evidence``);
    then the highest mark below it that the section prints as a storey mark (repeated or on a floor line) and that
    stands above the storey below's mark. A storey mark is never replaced."""
    e = ev.get(round(raw, 2))
    if not ev or e is None or e["on_line"] or e["repeated"]:
        return raw
    cands = [v for v in vals if v < raw - 1e-6 and (floor_below is None or v > floor_below + 1e-6)
             and ((ev.get(round(v, 2)) or {}).get("on_line") or (ev.get(round(v, 2)) or {}).get("repeated"))]
    return max(cands) if cands else raw


def _rises_ok(found: dict) -> bool:
    """The storeys a section names rise by at least ``SECTION_STOREY_MIN_M`` a storey."""
    seq = sorted((k, v) for k, v in found.items() if k != "top")
    if "top" in found and seq:
        seq.append((seq[-1][0] + 1, found["top"]))
    return all(b[1] - a[1] >= SECTION_STOREY_MIN_M * (b[0] - a[0]) for a, b in zip(seq, seq[1:]))


# 24 Nov 2026 (real17's section: '+12.50 (ÇATI ARASI DÖŞEMESİ)'): on a section, the floor of the roof space over the
# top storey names the top of the storeys
SECTION_TOP_RE = re.compile(r"\(\s*CATI ARASI\b|\bCATI ARASI\s+(?:DOSEME|PIYES|KOTU)")
FIT_OUTLIER_M = 1.0                # a mark this far (and five times the median residual) off the others' line is no
                                   # mark of this height frame (an absolute level printed beside the relative ones)


def robust_line(marks: list) -> Optional[tuple[float, float]]:
    """``(alpha, beta)`` of ``value = alpha + beta * height`` most of ``marks`` (height, value) fit (pure): the
    median of the pairwise slopes and the median offset (Theil-Sen, so a few absolute levels or a mark of another
    drawing in the region cannot pull it); None with fewer than four marks or no two heights apart."""
    if len(marks) < 4:
        return None
    slopes = sorted((v2 - v1) / (y2 - y1) for k, (y1, v1) in enumerate(marks) for y2, v2 in marks[k + 1:]
                    if abs(y2 - y1) > 1e-9)
    if not slopes:
        return None
    beta = slopes[len(slopes) // 2]
    offsets = sorted(v - beta * y for y, v in marks)
    return offsets[len(offsets) // 2], beta


def fit_outliers(marks: list) -> set:
    """The indices of ``marks`` (height, value) that lie far off their ``robust_line``: more than ``FIT_OUTLIER_M``
    and five median residuals (pure)."""
    line = robust_line(marks)
    if line is None:
        return set()
    alpha, beta = line
    res = [abs(v - (alpha + beta * y)) for y, v in marks]
    med = sorted(res)[len(res) // 2]
    return {k for k, r in enumerate(res) if r > max(FIT_OUTLIER_M, 5.0 * med)}


def _roof_storey_min_rise() -> float:
    """The rise a roof storey's floor mark needs over the storey below's: the one named value of ``roof_storey.params`` (yaml)."""
    from wenart.sheets import roof_storey as RSY

    return float(RSY.params()["roof_storey_min_rise_m"])


def storey_elevations(regions: list, notes: Optional[list] = None, detail: Optional[dict] = None) -> dict:
    """3 Nov 2026 (real09, user: "You can understand this by checking the other sections in the drawing like this one":
    B-B KESİTİ names 1.BODRUM KAT 0.00, ZEMİN KAT +2.50, 1.NORMAL KAT +5.50, 2.NORMAL KAT +8.50, ÇATI KAT +11.50):
    ``{order or "top": floor elevation}`` from the sections: the level marks' values against their height on the
    section (a straight fit), and each storey name the highest mark at most ``STOREY_MARK_TOL_M`` above its own
    height (the floor it stands on). The first section that names a storey wins.

    12 Nov 2026 (reviews of the reader targets; real07: the stair-landing mark '+2.00' under 'ZEMİN KAT', written
    mid-storey, became the ground floor's mark; real13: storey marks printed in four columns with no long line at
    their apex, the slab marks 0.3 m lower on long lines; real09: the roof storey's '+11.50' on a 2.2 m line): the
    floor-line test only drops a lone mark inside a storey (``_storey_mark``), storey by storey from the bottom; a
    storey name never takes the storey below's mark, and when the result fails the storey check
    (``SECTION_STOREY_MIN_M``) the section's plain reading (every mark) is used."""
    from wenart.sheets import units_check as UC

    out: dict = {}
    for r in regions:
        texts = getattr(r, "texts", None) or []
        # 24 Nov 2026 (real17: its section prints the absolute levels 160.64 / 161.18 / 161.64 beside the relative storey
        # marks; fitted together, the straight line of value against height failed and no storey was named): marks far
        # off the line of the others (``fit_outliers``) are left out of the fit (real09's unsigned 11.50 of its ÇATI
        # KAT is no outlier: it lies on the line)
        allm = UC.mark_texts(texts)
        off = fit_outliers([(t.point[1], v) for t, v in allm])
        pairs = [pr for k, pr in enumerate(allm) if k not in off]
        if off and notes is not None:
            dropped = ", ".join(allm[k][0].text for k in sorted(off))
            notes.append(f"section {getattr(r, 'id', '?')}: the level marks {dropped} lie off the line of its other "
                         f"marks (absolute levels): left out of the storey fit")
        marks = [(t.point[1], v) for t, v in pairs]
        if len(marks) < 3:
            continue
        ys = [m[0] for m in marks]
        vs = [m[1] for m in marks]
        my, mv = sum(ys) / len(ys), sum(vs) / len(vs)
        sxx = sum((y - my) ** 2 for y in ys)
        if sxx <= 0:
            continue
        beta = sum((y - my) * (v - mv) for y, v in zip(ys, vs)) / sxx
        alpha = mv - beta * my
        if off:
            # 24 Nov 2026 (review of f706c8a1, real13: with marks of another drawing in the region, the least-squares
            # line of the rest put 'ÇATI KAT' at +13.30 instead of +14.20): where marks were left out, the robust line
            line = robust_line([(t.point[1], v) for t, v in allm])
            if line is not None:
                alpha, beta = line
        if beta <= 0:
            continue                                   # marks rise with the section's height
        vals = sorted(set(round(v, 2) for v in vs))
        ev = mark_evidence(r, pairs, alpha, beta)
        names = []
        roof_space = []
        for t in texts:
            lw = storey_name_of(t.text)
            if lw is None and SECTION_TOP_RE.search(_fold(t.text)):
                roof_space.append((alpha + beta * t.point[1], "top", t))
                continue
            if lw is None or lw.typical:
                continue
            names.append((alpha + beta * t.point[1], "top" if lw.order is None else lw.order, t))
        if not any(n[1] == "top" for n in names):
            names += roof_space                        # a named roof storey (ÇATI KAT) outranks the roof space's floor
        plain: dict = {}
        found: dict = {}
        floor_below = None
        # round S17: the roof storey's names come after the numbered storeys (a flat's own attic label low on a mixed region
        # names no storey of the section), and its mark stands at least ``roof:roof_storey_min_rise_m`` (``roof_storey.params``, one source) over the storey below's
        named_by: dict = {}
        for here, key, name_t in sorted(names, key=lambda n: (n[1] == "top", n[0])):
            below = [v for v in vals if v <= here + STOREY_MARK_TOL_M]
            if not below or key in found:
                continue
            raw = max(below)
            got = _storey_mark(raw, ev, vals, floor_below)
            if key == "top" and floor_below is not None and got < floor_below + _roof_storey_min_rise():
                continue
            plain.setdefault(key, raw)
            if floor_below is not None and got <= floor_below + 1e-6:
                continue                               # the storey below's mark: no mark from this section
            found[key] = got
            named_by[key] = name_t
            floor_below = got
        use = found if _rises_ok(found) or not _rises_ok(plain) else plain
        for key, v in use.items():
            if key == "top" and "top" not in out and detail is not None and key in named_by:
                flags = ev.get(round(float(v), 2)) or {}
                detail["top"] = {"region_id": getattr(r, "id", None), "text": str(named_by[key].text).strip(),
                                 "entity": getattr(named_by[key], "id", None), "mark": float(v),
                                 "on_line": bool(flags.get("on_line")), "repeated": bool(flags.get("repeated"))}
            out.setdefault(key, v)
    return out


def roof_terrace_heights(regions: list) -> Optional[dict]:
    """real10 (1 Nov 2026): the roof terrace floor's heights from a section's level marks. Each storey label of the
    section (``6. NORMAL KAT``) is paired with the level mark beside it (the nearest in height, within three text
    heights); the terrace floor is one storey step (their median) above the top labelled storey, at the mark there
    (within 0.3 m; real10: +23.50 above +20.50); the parapet top is the mark nearest 1 m above it (0.5-1.5 m: +24.40,
    0.90 m), the stair house's roof the mark nearest a storey above it (2.4-4.0 m: +26.50, 3.00 m). Window heads and
    other marks between storeys are not storeys. ``{"floor_mark", "parapet_height", "house_height", "storey_marks",
    "marks"}`` or None when no section pairs two storeys with marks."""
    import statistics as _st

    from wenart.sheets import units_check as UC

    storey: dict[int, float] = {}
    values: set[float] = set()
    for r in regions:
        texts = getattr(r, "texts", None) or []
        marks = [(t, round(v, 2)) for t, v in UC.mark_texts(texts)]
        values.update(v for _, v in marks)
        for t in texts:
            lw = storey_name_of(t.text)
            if lw is None or lw.order is None or lw.typical or not marks:
                continue
            reach = 3.0 * max(getattr(t, "height", 0.0) or 0.0, 1e-9)
            near = min(marks, key=lambda m: abs(m[0].point[1] - t.point[1]))
            if abs(near[0].point[1] - t.point[1]) <= reach:
                storey.setdefault(lw.order, near[1])
    if len(storey) < 2:
        return None
    orders = sorted(storey)
    steps = [(storey[b] - storey[a]) / (b - a) for a, b in zip(orders, orders[1:]) if storey[b] > storey[a]]
    if not steps:
        return None
    step = _st.median(steps)
    guess = storey[orders[-1]] + step
    marks_sorted = sorted(values)
    floor = min(marks_sorted, key=lambda v: abs(v - guess))
    if abs(floor - guess) > 0.3:
        floor = round(guess, 2)

    def nearest(target: float, lo: float, hi: float) -> Optional[float]:
        cands = [v - floor for v in marks_sorted if lo <= v - floor <= hi]
        return round(min(cands, key=lambda d: abs(d - target)), 3) if cands else None

    return {"floor_mark": floor, "parapet_height": nearest(1.0, 0.5, 1.5), "house_height": nearest(step, 2.4, 4.0),
            "storey_marks": {str(k): v for k, v in sorted(storey.items())}, "marks": marks_sorted}


def _listed_floors(folded: str) -> Optional[tuple[list[int], str]]:
    """(orders, word) of a title that lists its floors (``_LISTED_RE``), or None."""
    m = _LISTED_RE.search(folded)
    if not m:
        return None
    nums = [int(x) for x in re.findall(r"\d{1,2}", m.group(1))]
    if "-" in m.group(1) and len(nums) == 2 and nums[1] > nums[0]:
        nums = list(range(nums[0], nums[1] + 1))
    nums = sorted(set(nums))
    if len(nums) < 2 or nums[0] < 1 or nums[-1] > 60:
        return None
    return nums, m.group(0)


def typical_orders(own: set, storeys: dict[int, str]) -> tuple[list[int], list[int], str]:
    """``(orders, inferred, how)``: the levels a typical floor plan stands for. With storeys named on the sections:
    every one at or above the ground floor without a plan of its own, in one run from the lowest (the ground floor
    among them only when it has no plan: inferred); without them one level, the ground floor when it has no plan,
    else the first floor (how = ``assumed``)."""
    if storeys:
        free = [o for o in storeys if o >= 0 and o not in own]
        run = []
        for o in free:
            if run and o != run[-1] + 1:
                break
            run.append(o)
        if run:
            inferred = [o for o in run if o == 0]
            return run, inferred, "section"
    first = 0 if 0 not in own else 1
    return [first], [first] if first == 0 else [], "assumed"


_ELEVATION_RE = re.compile(r"\(\s*([+\-±]?\s*\d{1,3}[.,]\d{1,3})(?:\s*[-/]\s*([+\-±]?\s*\d{1,3}[.,]\d{1,3}))?"
                           r"\s*(?:KOTU?|KOT|M)?\s*\)")


STOREY_M = 3.0                      # a typical plan's elevation range: its storeys at about this height
ELEVATION_REACH = 15.0              # a bare elevation text this many title heights right of the title is its own


def title_elevations(text: Optional[str]) -> Optional[tuple[float, float]]:
    """The floor elevation(s) a title gives in brackets: ``(8,50)`` -> (8.5, 8.5), ``(2,50-5,50)`` -> (2.5, 5.5),
    ``(+5.20 KOTU)`` -> (5.2, 5.2); or as a level mark named KOT / KOTU (real12: ``+3.00 KOTU KAT PLANI``); None
    without one. 6 Dec 2026 (round S1): a range is read here; every single mark by the one reader of title marks
    (``titles.marks_of``: ``(KOT +3.50)``, ``(EL +3.50)``, ``(+3.50m)``; never ``(Alternatif 1.2)`` or ``(1.5 x 2.0)``)."""
    from wenart.sheets import titles as TT

    m = _ELEVATION_RE.search(_fold(text or ""))
    if m and m.group(2):
        vals = [float(g.replace(" ", "").replace("±", "").replace(",", ".")) for g in m.groups() if g]
        return min(vals), max(vals)
    marks = TT.marks_of(text)
    return (marks[0], marks[0]) if marks else None


_BARE_ELEVATION_RE = re.compile(r"^\(?\s*([+\-±]?\s*\d{1,3}[.,]\d{1,3})(?:\s*[-/]\s*([+\-±]?\s*\d{1,3}[.,]\d{1,3}))?"
                                r"\s*\)?$")


def region_elevations(r) -> Optional[tuple[float, float]]:
    """A plan's floor elevation(s) from its title (``title_elevations``), else from a bare elevation text just right
    of the title (real09: ``( 8,50 )`` written as three texts beside ``DUBLEKS KAT PLANI``): within ``ELEVATION_REACH``
    title heights to the right of its end and 2 heights up or down."""
    if not r.title:
        return None
    el = title_elevations(r.title["text"])
    if el is not None:
        return el
    tb = r.title.get("box")
    if not tb:
        return None
    h = max(tb[3] - tb[1], 1e-9)
    cy = (tb[1] + tb[3]) / 2.0
    vals = []
    for t in getattr(r, "texts", []) or []:
        if not (tb[2] - h <= t.box[0] <= tb[2] + ELEVATION_REACH * h) or abs((t.box[1] + t.box[3]) / 2.0 - cy) > 2.0 * h:
            continue
        m = _BARE_ELEVATION_RE.match(t.text.strip())
        if m:
            vals.extend(float(g.replace(" ", "").replace("±", "").replace(",", ".")) for g in m.groups() if g)
    return (min(vals), max(vals)) if vals else None


def _by_storey_elevation(plans: list, words: dict, storey_el: dict, storeys: dict,
                         warnings: Optional[list] = None) -> None:
    """3 Nov 2026 (real09: 'DUBLEKS KAT PLANI (8,50)'; the section names 2.NORMAL KAT at +8.50): a plan with no level
    word whose title elevation is a storey's floor elevation on the sections (``storey_elevations``, within
    ``STOREY_MARK_TOL_M``) is that storey."""
    taken = {lw.order for lw in words.values() if lw is not None and lw.order is not None and not lw.typical}
    for r in plans:
        if words[id(r)] is not None or not r.title:
            continue
        el = region_elevations(r)
        if el is None or abs(el[1] - el[0]) > 1e-6:
            continue
        hit = [k for k, e in storey_el.items() if k != "top" and abs(e - el[0]) <= STOREY_MARK_TOL_M and k not in taken]
        if len(hit) != 1:
            continue
        order = hit[0]
        name = re.sub(r"\(.*?\)|O\s*:\s*1\s*/\s*\d+|\bPLANI?\b", " ", _fold(r.title["text"]))
        own = " ".join(w.capitalize() for w in name.split())
        label = storeys.get(order) or own or f"{order}. Kat"
        words[id(r)] = LevelWord(order=order, kind="floor", label=label, word=r.title["text"].strip(), language="tr")
        taken.add(order)
        if warnings is not None:
            warnings.append(f"{getattr(r, 'file', '')} {getattr(r, 'id', '')}: plan '{r.title['text'].strip()}' at "
                            f"{el[0]:+.2f} m is the storey '{label}' the sections name at {storey_el[order]:+.2f} m "
                            f"(level {B.level_id(order)})")


def _by_title_elevation(plans: list, words: dict, warnings: Optional[list] = None) -> None:
    """2 Nov 2026 (real09: '1.BODRUM KAT PLANI (0,00)', 'NORMAL KAT PLANI (2,50-5,50)', 'DUBLEKS KAT PLANI (8,50)',
    'ÇATI KAT PLANI (11,50)'): a plan whose title names no level but gives its floor elevation in brackets takes the
    storey right above the titled plan whose elevation lies below it (a typical plan: its highest storey), when the
    titled plan above it (if any) lies higher. Its label is its own title's name ('Dubleks Kat')."""
    titled = []
    for r in plans:
        lw = words[id(r)]
        if lw is None:
            continue
        el = region_elevations(r)
        if el is None:
            try:                                           # real12: 'ZEMİN KAT PLANI' with no elevation in its title
                fm = floor_mark(r)
            except Exception:  # noqa: BLE001 - a plan without readable marks has no elevation
                fm = None
            el = (fm, fm) if fm is not None else None
        if el is not None:
            titled.append((el, r, lw))
        elif lw.order is not None:
            return          # a titled storey of unknown elevation: where an untitled plan stands cannot be told (real09)
    if not titled:
        return
    untitled = [(region_elevations(r), r) for r in plans if words[id(r)] is None and r.title]
    for el, r in sorted(((e, r) for e, r in untitled if e is not None), key=lambda t: t[0][0]):
        below = [(e, x, lw) for e, x, lw in titled if e[1] < el[0] and lw.order is not None]
        above = [(e, x, lw) for e, x, lw in titled if e[0] > el[1]]
        if not below:
            continue
        e_b, x_b, lw_b = max(below, key=lambda t: t[0][1])
        span = max(1, round((e_b[1] - e_b[0]) / STOREY_M) + 1) if lw_b.typical else 1   # a typical plan's storeys
        order = lw_b.order + span if lw_b.typical else lw_b.order + 1
        if any(lw.order is not None and lw.order <= order for e, x, lw in above):
            continue
        name = re.sub(r"\(.*?\)|O\s*:\s*1\s*/\s*\d+|\bPLANI?\b", " ", _fold(r.title["text"]))
        label = " ".join(w.capitalize() for w in name.split()) or f"{order}. Kat"
        words[id(r)] = LevelWord(order=order, kind="floor", label=label, word=r.title["text"].strip(),
                                 language="tr")
        titled.append((el, r, words[id(r)]))               # the next plan up stands above this one
        if warnings is not None:
            warnings.append(f"{getattr(r, 'file', '')} {getattr(r, 'id', '')}: plan without a level word: level "
                            f"{B.level_id(order)} '{label}' inferred from its title elevation {el[0]:+.2f} m (the storey "
                            f"above '{x_b.title['text'].strip()}' at {e_b[1]:+.2f} m)")


USER_BOX_IOU = 0.5              # 3 Nov 2026: a brief's plan box names the region it overlaps this much


def _iou_box(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    area = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / area if area > 0 else 0.0


def user_level(r, user_levels) -> Optional[dict]:
    """The brief's ``plan_levels`` entry for plan region ``r`` (its box overlapping the region's by ``USER_BOX_IOU``,
    the best one), else None."""
    box = getattr(r, "box", None)
    if not box or not user_levels:
        return None
    best = max(((_iou_box(box, e["box"]), e) for e in user_levels if e.get("box")), key=lambda t: t[0],
               default=(0.0, None))
    return best[1] if best[0] >= USER_BOX_IOU else None


def assign_levels(plans: list, needs_review: list, warnings: list,
                  storeys: Optional[dict[int, str]] = None, storey_el: Optional[dict] = None,
                  user_levels: Optional[list] = None) -> None:
    """``user_levels`` (3 Nov 2026, the brief's ``plan_levels``): the user's level of a plan the drawing gives no level
    title (real19: "r3 ground, r4-r6 upper"; real20: two buildings, one plan each): its level word as if the plan
    were titled so (``method`` user), or ``ignore`` (the plan is left out)."""
    words = {}
    for r in plans:
        lw = level_of(r.title["text"]) if r.title else None
        if lw is None:
            entry = user_level(r, user_levels)
            if entry is not None:
                if entry["level"].strip().lower() == "ignore":
                    r.use, r.ignored_reason = "ignored", "the user's brief leaves this plan out (plan_levels: ignore)"
                    warnings.append(f"{r.file} {r.id}: left out by the user's brief (plan_levels)")
                    continue
                lw = level_of(entry["level"])
                if lw is not None:
                    r.user_level = entry["level"]
                    warnings.append(f"{r.file} {r.id}: plan without a level title: level '{entry['level']}' from the "
                                    f"user's brief (plan_levels)")
        words[id(r)] = lw
    plans[:] = [r for r in plans if id(r) in words]
    if storey_el:
        _by_storey_elevation(plans, words, storey_el, storeys or {}, warnings)
    _by_title_elevation(plans, words, warnings)
    storeys = storeys or {}
    own = {lw.order for lw in words.values() if lw is not None and lw.order is not None and not lw.typical}
    typical = {}
    for r in plans:
        lw = words[id(r)]
        if lw is not None and lw.typical:
            typical[id(r)] = (list(lw.orders), [], "title") if lw.orders else typical_orders(own, storeys)
            own |= set(typical[id(r)][0])
    orders = sorted(own)
    top = max(max(orders) + 1, 1) if orders else 0
    untitled = [r for r in plans if words[id(r)] is None]
    for r in plans:
        lw = words[id(r)]
        if lw is None:
            continue
        ev = [dict(r.evidence[0])] if r.evidence else []
        if lw.typical:
            run, inferred, how = typical[id(r)]
            labels = [storeys.get(o) or ("Zemin Kat" if o == 0 else f"{o}. {lw.label}") for o in run]
            r.level = {"order": run[0], "label": labels[0], "id": B.level_id(run[0]), "kind": "floor",
                       "method": "title", "evidence": ev,
                       "typical": {"label": lw.label, "orders": run, "ids": [B.level_id(o) for o in run],
                                   "labels": labels, "inferred": [B.level_id(o) for o in inferred], "how": how}}
            text = (f"{r.file} {r.id}: typical floor plan '{r.title['text'].strip()}' stands for "
                    f"{len(run)} level(s) {', '.join(f'{B.level_id(o)} {lab}' for o, lab in zip(run, labels))}"
                    + (" (the storeys the sections name)" if how == "section" else
                       " (no section names the storeys: one level assumed)"))
            if inferred:
                text += (f"; {', '.join(B.level_id(o) for o in inferred)} has no plan of its own: the typical plan "
                         f"is used (inferred)")
            warnings.append(text)
            continue
        order = top if lw.order is None else lw.order
        r.level = {"order": order, "label": lw.label, "id": B.level_id(order), "kind": _kind(lw.kind, order),
                   "method": "title", "evidence": ev}
        if lw.kind == "roof_terrace":
            r.level["roof_terrace"] = True
    if not untitled:
        return
    titled = sorted({r.level["order"] for r in plans if r.level})
    if not titled and len(untitled) == 1:
        r = untitled[0]
        r.level = {"order": 0, "label": ASSUMED_GROUND[0], "id": "L0", "kind": "floor", "method": "assumed",
                   "evidence": [dict(e) for e in r.evidence[:1]]}
        warnings.append(f"{r.file} {r.id}: plan without a level title, the project's only plan: level L0 "
                        f"'{ASSUMED_GROUND[0]}' assumed")
        return
    if not titled and len(untitled) >= 2 and _by_floor_marks(untitled, warnings):
        return
    free = [o for o in range(titled[0], titled[-1] + 1) if o not in titled] if titled else []
    if len(untitled) == 1 and len(free) == 1:
        r = untitled[0]
        order = free[0]
        r.level = {"order": order, "label": f"Level {order}", "id": B.level_id(order), "kind": _kind("floor", order),
                   "method": "assumed", "evidence": [dict(e) for e in r.evidence[:1]]}
        warnings.append(f"{r.file} {r.id}: plan without a level title in the only free level slot: level "
                        f"{B.level_id(order)} assumed")
        return
    for r in untitled:
        r.use, r.ignored_reason = "ignored", "plan without a level title (its level cannot be told)"
        if titled and not free and getattr(r, "class_method", None) == "geometry":
            # 4 Nov 2026 (real04 r14, after the letter-spaced labels were read): an untitled drawing that only its
            # geometry calls a plan, while every level between the titled ones has its plan, is an extra drawing (a key
            # plan, a copy): listed, never a stop
            warnings.append(f"{r.file} {r.id}: a plan by its geometry without a level title while every level has its "
                            f"plan: an extra drawing, not read")
            continue
        needs_review.append({"region": r.id, "file": r.file,
                             "reason": f"{r.file} {r.id}: plan without a level title; {len(untitled)} untitled plans, "
                                       f"{len(free)} free level slot(s)"})


def _kind(kind: str, order: int) -> str:
    if kind == "attic":
        return "attic"
    return "basement" if order < 0 else "floor"
