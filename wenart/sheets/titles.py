"""Title words of drawing regions: class, level and alternative keywords in Turkish, English, German and French
(docs/milestone10.md §3.1 items 2-4).

What: ``class_of(text) -> (class, keywords, language) | None``, ``level_of(text) -> LevelWord | None``,
``alternative_of(text) -> (name, how) | None`` and ``pick_title(region_texts, geometry_box)``.

Why: the region's own title decides its class and level before any geometry or AI (trust order). One table per
language keeps the words in one place; nothing else is matched (an unknown word gives no class, never a guess).

How: texts are ASCII-folded and upper-cased (``wenart.building.fold_ascii``: ``ÇATI KAT PLANI`` -> ``CATI KAT
PLANI``) and matched as whole words, most specific class first (``ÇATI KAT PLANI`` is an attic floor plan, ``ÇATI
PLANI`` a roof plan; ``MOBİLYA PLANI`` a furniture plan before ``KAT PLANI``). The title of a region is its text with
a class or level word (the tallest such text); without one, nothing is a title. Room labels (``SALON 46M2``) carry
no class word and never become titles.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from wenart import building as B
from wenart.sheets.levels import ATTIC_PLAN_RE_TEXT, LevelWord, level_of  # noqa: F401 - re-exported
from wenart.textfold import decode_cad_text

# (class, pattern on the ASCII-folded upper-case text, language), most specific first.
CLASS_WORDS: list[tuple[str, str, str]] = [
    # roof plans before the attic floor plans and before the generic PLAN words
    ("roof_plan", r"\bCATI PLANI\b", "tr"),
    ("roof_plan", r"\bROOF PLAN\b", "en"),
    ("roof_plan", r"\bDACH(?:DR)?AUFSICHT\b", "de"),
    ("roof_plan", r"\bPLAN DE(?:S)? TOITURES?\b", "fr"),
    ("site_plan", r"\bVAZIYET(?: PLANI)?\b", "tr"),
    # 4 Nov 2026 (real07, user: "there should have been 2 villas right?"): the layout and setting-out plans of a site
    ("site_plan", r"\b(?:YERLESIM|APLIKASYON|KONUM|YERLESIM VE APLIKASYON) PLANI\b", "tr"),
    ("site_plan", r"\bSITE PLAN\b", "en"),
    ("site_plan", r"\bLAGEPLAN\b", "de"),
    ("site_plan", r"\bPLAN DE MASSE\b", "fr"),
    ("site_plan", r"\bPLAN DE SITUATION\b", "fr"),
    ("furniture_plan", r"\bMOBILYA(?: PLANI)?\b", "tr"),
    ("furniture_plan", r"\bFURNITURE (?:LAYOUT )?PLAN\b", "en"),
    ("furniture_plan", r"\bMOEBLIERUNG(?:SPLAN)?\b|\bMOBLIERUNG(?:SPLAN)?\b", "de"),
    ("furniture_plan", r"\bPLAN D'AMEUBLEMENT\b", "fr"),
    ("section", r"\bKESIT(?:I)?\b", "tr"),
    ("section", r"\bSECTION\b", "en"),
    ("section", r"\bSCHNITT\b", "de"),
    ("section", r"\bCOUPE\b", "fr"),
    ("elevation", r"\bGORUNUS(?:U)?\b", "tr"),
    ("elevation", r"\bCEPHE(?:SI|LERI)?\b", "tr"),           # real13: GUNEY CEPHESI (south facade)
    ("elevation", r"\bELEVATION\b", "en"),
    ("elevation", r"\bANSICHT\b", "de"),
    ("elevation", r"\bFACADE\b", "fr"),
    # 4 Nov 2026 (real17: the sheet 'DETAYLAR' (details) of window, door and stair details read as a floor): the plural
    # and the possessive (DETAYI, DETAYLAR, DETAYLARI; DETAILS) too
    ("detail", r"\bDETAY(?:I|LAR|LARI)?\b", "tr"),
    ("detail", r"\bDETAILS?\b", "en"),
    ("legend", r"\bLEJANT\b", "tr"),
    ("legend", r"\bLEGEND\b", "en"),
    ("legend", r"\bLEGENDE\b", "de"),
    ("3d_view", r"\bPERSPEKTIF\b", "tr"),
    ("3d_view", r"\bPERSPECTIVE\b", "en"),
    ("3d_view", r"\b3D\b", "en"),
    ("floor_plan", r"\bKAT PLANI\b", "tr"),
    # 27 Nov 2026 (audit fix round 4, R06): a habitable attic's plan ('Ç.A.P. PLANI', 'ÇATI ARASI PİYESİ PLANI') is a
    # floor plan (its level word, ``levels.ATTIC_PLAN_RE``, makes it the level above the top storey)
    ("floor_plan", r"(?:" + ATTIC_PLAN_RE_TEXT + r")\s*PLANI?\b", "tr"),    # one attic word (levels.ATTIC_PLAN_RE_TEXT), written once
    ("floor_plan", r"\bFLOOR PLAN\b", "en"),
    ("floor_plan", r"\bGRUNDRISS\b", "de"),
    ("floor_plan", r"\bPLAN DU\b|\bPLAN D'ETAGE\b", "fr"),
    ("floor_plan", r"\bPLAN\b", "en"),
]
_CLASS_RE = [(cls, re.compile(pat), lang) for cls, pat, lang in CLASS_WORDS]

# 17 Dec 2026 (round S17): the word that makes a text the title of a PLAN, whatever precedes it ('ÇATI KATI PLANI'); a text of a
# section's mark line that holds it names a drawing, never a storey of the section
PLAN_TITLE_WORDS: list[tuple[str, str]] = [
    (r"\bPLANI\b", "tr"), (r"\bPLAN\b", "en"), (r"\bGRUNDRISS\b", "de"), (r"\bPLAN\b", "fr"),
]
_PLAN_TITLE_RE = [(re.compile(pat), lang) for pat, lang in PLAN_TITLE_WORDS]


def is_plan_title(text: str) -> bool:
    """Whether a text holds a plan-title word (``PLAN_TITLE_WORDS``) or has a plan class (pure)."""
    folded = fold(text)
    if any(rx.search(folded) for rx, _lang in _PLAN_TITLE_RE):
        return True
    cls = class_of(text)
    return cls is not None and cls[0] in ("floor_plan", "roof_plan", "site_plan", "furniture_plan")

# Alternative words (§3.1 item 4).
ALTERNATIVE_WORDS = ("ALTERNATIF", "SECENEK", "OPSIYON", "VARYANT", "ALTERNATIVE", "OPTION", "VARIANT", "VARIANTE")
_ALT_RE = re.compile(r"\b(" + "|".join(ALTERNATIVE_WORDS) + r")\b\s*[:\-]?\s*(.*)$")
_BRACKET_RE = re.compile(r"[\(\[]\s*([^\)\]]*?)\s*[\)\]]")

# English glosses of alternative names (ASCII-folded lower case keys).
GLOSS = {
    "acik mutfak": "open kitchen",
    "kapali mutfak": "closed kitchen",
    "amerikan mutfak": "open kitchen",
    "acik plan": "open plan",
    "acik salon": "open living room",
    "ek oda": "extra room",
    "ofis": "office",
    "calisma odasi": "study",
    "stüdyo": "studio",
    "studyo": "studio",
    "dubleks": "duplex",
}


# The words of a zoning sheet's block-area table (round S13, review D20: real19's block diagram "A BLOK 19581 OTURUM 172 M2 NORMAL 253 M2" and its
# cadastral map): (word class, pattern on the ASCII-folded upper-case text, language). A sheet whose texts hold two classes and two area texts is a
# site sheet, never an elevation. ``site_area_sheet`` counts them.
SITE_AREA_WORDS: list[tuple[str, str, str]] = [
    ("block", r"\bBLOK\b", "tr"), ("block", r"\bBLOCK\b", "en"), ("block", r"\bBAUKORPER\b", "de"), ("block", r"\bBLOC\b", "fr"),
    ("footprint", r"\bOTURUM\b", "tr"), ("footprint", r"\bFOOTPRINT\b", "en"), ("footprint", r"\bGRUNDFLACHE\b", "de"),
    ("footprint", r"\bEMPRISE\b", "fr"),
    ("typical", r"\bNORMAL(?: KAT)?\b", "tr"), ("typical", r"\bTYPICAL FLOOR\b", "en"), ("typical", r"\bREGELGESCHOSS\b", "de"),
    ("typical", r"\bETAGE COURANT\b", "fr"),
    ("parcel", r"\bPARSEL\b", "tr"), ("parcel", r"\bPARCEL\b", "en"), ("parcel", r"\bGRUNDSTUCK\b", "de"), ("parcel", r"\bPARCELLE\b", "fr"),
]
_SITE_AREA_RE = [(cls, re.compile(pat), lang) for cls, pat, lang in SITE_AREA_WORDS]
_AREA_TEXT_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:M2|M\u00b2|SQM)\b")


def site_area_sheet(texts, classes_min: int, areas_min: int) -> Optional[dict]:
    """``{classes, areas}`` when the texts of a sheet hold ``classes_min`` word classes of the block-area table and ``areas_min`` area texts, else None."""
    classes, areas = set(), 0
    for t in texts:
        folded = fold(t.get("text") or "" if isinstance(t, dict) else getattr(t, "text", t))
        hit = {cls for cls, rx, _lang in _SITE_AREA_RE if rx.search(folded)}
        classes |= hit
        if _AREA_TEXT_RE.search(folded):
            areas += 1
    return {"classes": sorted(classes), "areas": areas} if len(classes) >= classes_min and areas >= areas_min else None


def fold(text: str) -> str:
    return " ".join(B.fold_ascii(text).upper().split())


def class_of(text: str) -> Optional[tuple[str, list[str], str]]:
    """(class, matched words, language) of a title text, or None."""
    folded = fold(text)
    for cls, pattern, lang in _CLASS_RE:
        m = pattern.search(folded)
        if m:
            if cls == "roof_plan" and re.search(r"\bCATI KAT", folded):
                continue                          # ÇATI KAT PLANI: the attic floor plan, not a roof plan
            if cls == "floor_plan" and _detail_scale(folded):
                # 4 Nov 2026 (real17: 'PLAN 1:20', the plan of a window and a door at 1:20, read as the 1st floor): a
                # plan at a detail scale is a detail drawing (floors are drawn at 1:50 or smaller)
                return "detail", [m.group(0), _detail_scale(folded)], lang
            words = [m.group(0)]
            level = level_of(text)
            if level is not None:
                words.insert(0, level.word)
            return cls, words, lang
    return None


# Round S8 (review 1, M1/M5): the words of a roof in a drawing's texts, by class (language tables like ``CLASS_WORDS``; folded,
# upper case). A region's texts that hold them say what the region draws, whatever its title or its class says.
ROOF_WORDS: list[tuple[str, str, str]] = [
    ("roof_plan_title", r"\bCATI(?: KAT)? PLANI\b", "tr"),
    ("roof_plan_title", r"\bROOF PLAN\b", "en"),
    ("roof_plan_title", r"\bDACH(?:DR)?AUFSICHT\b", "de"),
    ("roof_plan_title", r"\bPLAN DE(?:S)? TOITURES?\b", "fr"),
    ("ridge_mark", r"\bMAHYA\b", "tr"),
    ("ridge_mark", r"\bRIDGE\b", "en"),
    ("ridge_mark", r"\bFIRSTH[OÖ]HE\b|\bFIRST\b(?!\s+(?:FLOOR|STOREY|STORY|LEVEL|PLAN|FL\b))", "de"),
    ("ridge_mark", r"\bFAITAGE\b", "fr"),
    ("ridge_mark", r"\bCOLMO\b", "it"),
    ("attic_space", r"\bCATI ARASI\b", "tr"),
    ("attic_space", r"\bATTIC(?: SPACE)?\b|\bROOF SPACE\b|\bLOFT\b", "en"),
    ("attic_space", r"\bDACHRAUM\b|\bDACHGESCHOSS\b|\bSPITZBODEN\b", "de"),
    ("attic_space", r"\bCOMBLES\b", "fr"),
    ("roof_housing", r"\bASANSOR (?:KULESI|MAKINE|DAIRESI)\b|\bMERDIVEN (?:KULESI|EVI|KAFESI)\b", "tr"),
    ("roof_housing", r"\bLIFT (?:OVERRUN|MOTOR ROOM|HOUSING)\b|\bELEVATOR PENTHOUSE\b|\bSTAIR(?:CASE)? (?:HOUSE|TOWER|HEAD)\b", "en"),
    ("roof_housing", r"\bAUFZUGSUEBERFAHRT\b|\bAUFZUGSMASCHINENRAUM\b", "de"),
    ("parapet", r"\bPARAPET\b|\bATTIKA\b|\bPARAPE\b", "tr"),
    ("parapet", r"\bACROTERE\b", "en"),
    ("parapet", r"\bBRUESTUNG\b|\bATTIKA\b", "de"),
    ("vault_shape", r"\bTONOZ\b", "tr"),
    ("vault_shape", r"\bVAULT(?:ED)?\b|\bBARREL\b", "en"),
    ("vault_shape", r"\bVOUTE\b", "fr"),
    ("vault_shape", r"\bGEWOELBE\b|\bTONNENDACH\b", "de"),
]
_ROOF_WORD_RE = [(cls, re.compile(pat), lang) for cls, pat, lang in ROOF_WORDS]


_LANGUAGE_TABLE_WARNED: list = []          # filled after the first warning (a list: no global statement)


def drawing_languages(texts, min_hits: int) -> Optional[set]:
    """The language(s) of a drawing from its texts (pure; pass 4, S1): the languages of the shared table ``blender.site.LANGUAGE_WORDS``
    (the room words ``complete.roofs.region_of`` reads too) with the most distinct words in the texts, when that number is at least
    ``min_hits`` (a tie keeps both languages); None when no language reaches it (then no language is excluded)."""
    try:
        from wenart.blender import site as SITE
    except Exception as exc:  # noqa: BLE001 - no language table: no language is excluded, said once in the log
        if not _LANGUAGE_TABLE_WARNED:                  # once per process, whatever the number of drawings
            _LANGUAGE_TABLE_WARNED.append(True)
            logging.getLogger(__name__).warning("drawing_languages: the room-word table blender.site.LANGUAGE_WORDS could not be read "
                                                "(%s: %s); no roof word is excluded by language", type(exc).__name__, exc)
        return None
    blob = SITE._plain(" ".join(str(t) for t in texts or []))
    count = {lang: len(set(SITE._words_in(blob, words))) for lang, words in SITE.LANGUAGE_WORDS.items()}
    top = max(count.values()) if count else 0
    return {lang for lang, n in count.items() if n == top} if top >= min_hits else None


def roof_words(text: str, languages: Optional[set] = None) -> list[dict]:
    """The roof words of a text: ``[{"class", "word", "language"}]`` (pure; classes of ``ROOF_WORDS`` and ``roof_slope`` for a
    slope text that names the roof: 'ÇATI EĞİMİ %35'). ``languages``: only the words of these languages count (the drawing's own,
    ``drawing_languages``); None: every language's."""
    folded = fold(text)
    out = [{"class": cls, "word": m.group(0), "language": lang} for cls, pat, lang in _ROOF_WORD_RE for m in [pat.search(folded)]
           if m and (languages is None or lang in languages)]
    if re.search(r"\bCATI\b|\bROOF\b|\bDACH\b|\bTOIT(?:URE)?\b", folded) and slope_reading(text) is not None:
        out.append({"class": "roof_slope", "word": slope_reading(text)["form"], "language": ""})
    return out


DETAIL_SCALE_MAX = 25            # a drawing at 1:25 or larger (1:20, 1:10, 1:5) is a detail
_SCALE_RE = re.compile(r"\b1\s*[:/]\s*(\d+)\b")


def _detail_scale(folded: str) -> Optional[str]:
    """The scale text ('1:20') of a title at a detail scale (``DETAIL_SCALE_MAX``), or None."""
    m = _SCALE_RE.search(folded)
    return m.group(0) if m and 1 < int(m.group(1)) <= DETAIL_SCALE_MAX else None


def alternative_of(text: str) -> Optional[tuple[str, str]]:
    """(name as titled, how: word | bracket) of an alternative plan title, or None for a base title.

    ``BODRUM KAT PLANI BRÜT 92 M2 ( Açık mutfak)`` -> (``Açık mutfak``, ``bracket``); ``ZEMİN KAT PLANI
    ALTERNATİF 2`` -> (``2``, ``word``); a bracket holding only an area or a scale (``(92 m²)``, ``(1/100)``) is no
    alternative. A name written in capitals is given in sentence case (``(AÇIK MUTFAK)`` -> ``Açık mutfak``, Turkish
    dotless i kept); the slug is the same either way."""
    folded = fold(text)
    m = _ALT_RE.search(folded)
    if m:
        start = m.start(2)
        name = _original_slice(text, folded, start).strip(" :-()[]") or m.group(1).title()
        return sentence_case(name, text), "word"
    for bm in _BRACKET_RE.finditer(text):
        inner = bm.group(1).strip()
        if not inner or re.fullmatch(r"[\d\s.,/:]*(m2|m²|sq ?ft)?", inner, re.IGNORECASE):
            continue
        mark = mark_in(inner)
        if mark is not None:
            # 6 Dec 2026 (round S1, real14: '(+0.50)ZEMİN PLANI', '(+3.50) 1. KAT PLANI' ... made every plan 'titled as an
            # alternative' named '+0.50' ...): a level mark is the storey's elevation, never an alternative's name; what
            # stays of the bracket besides the mark ('(+3.50 Açık mutfak)') is the name
            if not re.search(r"[^\W\d_]", mark[1]):
                continue
            inner = _original_without_mark(inner)
            if not inner:
                continue
        return sentence_case(inner, text), "bracket"
    return None


# 6 Dec 2026 (round S1): level marks in a title, in one place for the alternative reading (above), the plan copies
# (``wenart.sheets.copies``) and the floor elevations (``levels.title_elevations``). A mark carries a sign, decimals or a
# level word (KOT, EL, FFL, LEVEL, NIV): '+0.50', '-3,20', '±0.00', '0.00', '8,50', '+3.50m', 'KOT +3.50', 'EL +3.50',
# 'FFL +3.500', '+3.50 KOTU'; a bare integer, an area ('92 m2'), a scale ('1/100'), a size ('1.5 x 2.0') and an
# alternative's number ('Alternatif 1.2') are none.
_MARK_WORD = r"(?:KOTU?|EL|FFL|LEVEL|NIV)"
_MARK_BODY = r"[+\-\u00b1]?\s*\d{1,3}(?:[.,]\d{1,3})?"
_MARK_TOKEN_RE = re.compile(r"(?:\b" + _MARK_WORD + r"\b\s*[:=]?\s*)?(?<![\w.,])(" + _MARK_BODY
                            + r")(?![\w.,]*\d)\s*(?:\b" + _MARK_WORD + r"\b|M(?![2\u00b2\w]))?", re.IGNORECASE)
_MARK_WORD_RE = re.compile(r"\b" + _MARK_WORD + r"\b", re.IGNORECASE)
_AREA_OR_SCALE_RE = re.compile(r"\s*(?:M2|M\u00b2|SQ|/\d|:\d)", re.IGNORECASE)
_SIZE_RE = re.compile(r"\d\s*[x\u00d7]\s*\d", re.IGNORECASE)
_SCALE_TEXT_RE = re.compile(r"(?:\b(?:\u00d6|OLCEK|\u00d6L\u00c7EK|SCALE)\s*[.:=]?\s*)?\b1\s*[/:]\s*\d+\b", re.IGNORECASE)
_KOT_BARE_RE = re.compile(r"(?<![\d.,])([+\-\u00b1]?\s*\d{1,3}[.,]\d{2})\s*KOTU?\b")


def _mark_value(token: str) -> float:
    return float(token.replace(" ", "").replace("\u00b1", "").replace(",", "."))


def _mark_hit(inner: str) -> Optional[tuple[float, int, int]]:
    """``(value, start, end)`` of the first level mark of a bracket text, its span in ``inner`` (pure)."""
    if _SIZE_RE.search(inner):
        return None                                        # '(1.5 x 2.0)': a size
    has_alt = _ALT_RE.search(fold(inner)) is not None
    for m in _MARK_TOKEN_RE.finditer(inner):
        body = m.group(1).strip()
        signed = body[:1] in "+-\u00b1"
        has_decimal = bool(re.search(r"\d[.,]\d", body))
        has_word = bool(_MARK_WORD_RE.search(m.group(0)))
        if not (signed or has_decimal or has_word):
            continue
        if has_alt and not (signed or has_word):
            continue                                       # 'Alternatif 1.2': the number names the alternative
        if _AREA_OR_SCALE_RE.match(inner[m.end():m.end() + 3]):
            continue                                       # an area or a scale ('92 m2', '1/100'); '/ +3.65' is a separator
        return _mark_value(body), m.start(), m.end()
    return None


def mark_in(inner: str) -> Optional[tuple[float, str]]:
    """``(value, rest)`` of a bracket text that holds a level mark, or None (pure): ``rest`` is what stays of the text
    besides the mark (an alternative's name, or empty; a scale text such as ``Ö:1/50`` is no name). Marks: ``+3.50``,
    ``-3,20``, ``±0.00``, ``0.00``, ``8,50``, ``+3.50m``, ``KOT +3.50``, ``EL +3.50``, ``FFL +3.500``, ``+3.50 KOTU``;
    of ``+3.50 / +3.65`` the first. Not marks: an area (``92 m2``), a scale (``1/100``), a bare integer (``2``), a size
    (``1.5 x 2.0``), the number of ``Alternatif 1.2``, a name."""
    hit = _mark_hit(inner)
    if hit is None:
        return None
    value, start, end = hit
    rest = _SCALE_TEXT_RE.sub(" ", inner[:start] + " " + inner[end:]).strip(" :-()[]+\u00b1")
    return value, " ".join(rest.split())


def _original_without_mark(inner: str) -> str:
    """The bracket text with the level mark ``mark_in`` chose and its scale text cut out, in its own letters
    (``+3.50 Açık mutfak`` -> ``Açık mutfak``; ``Ö:1/50 +3.50`` -> empty)."""
    hit = _mark_hit(inner)
    if hit is None:
        return inner.strip()
    rest = _SCALE_TEXT_RE.sub(" ", inner[:hit[1]] + " " + inner[hit[2]:]).strip(" :-()[]+\u00b1")
    return " ".join(rest.split())


def marks_of(text: Optional[str]) -> list[float]:
    """The level marks a title text holds in brackets (``(+3.50) 1. KAT PLANI`` -> [3.5]) or as a KOT word
    (``+3.00 KOTU KAT PLANI``), in reading order (pure)."""
    if not text:
        return []
    out = []
    for m in _BRACKET_RE.finditer(text):
        got = mark_in(m.group(1))
        if got is not None:
            out.append(got[0])
    if not out:
        out = [_mark_value(m.group(1)) for m in _KOT_BARE_RE.finditer(B.fold_ascii(text).upper())]
    return out


def sentence_case(name: str, title: str = "") -> str:
    """A name in capitals -> sentence case (Turkish capitals ``I`` / ``İ`` -> ``ı`` / ``i`` when the title is
    Turkish); any other name as written."""
    letters = [c for c in name if c.isalpha()]
    if not letters or any(c.islower() for c in letters):
        return name
    if language_of(title or name) == "tr" or any(c in name for c in "ÇĞİÖŞÜ"):
        name = name.replace("I", "ı").replace("İ", "i")
    low = name.lower()
    return low[:1].upper() + low[1:]


def _original_slice(text: str, folded: str, start: int) -> str:
    """The part of the original text from the word at ``start`` of its folded form (same word count)."""
    words_before = len(folded[:start].split())
    return " ".join(text.split()[words_before:])


def slug(name: str) -> str:
    """ASCII slug of an alternative name: ``Açık mutfak`` -> ``acik-mutfak``."""
    s = re.sub(r"[^a-z0-9]+", "-", B.fold_ascii(name).lower()).strip("-")
    return s or "alt"


def gloss(name: str) -> Optional[str]:
    return GLOSS.get(" ".join(B.fold_ascii(name).lower().split()))


def language_of(text: str) -> Optional[str]:
    hit = class_of(text)
    if hit:
        return hit[2]
    level = level_of(text)
    return level.language if level else None


MANY_LEVELS = 3
LINE_HEIGHT_TOL = 0.15        # title lines: runs of the same height (within 15 %) ...
LINE_BASELINE_TOL = 0.35      # ... on one baseline (within 0.35 x the height) ...
LINE_GAP = 1.5                # ... at most 1.5 x the height apart join into one line


def join_lines(texts) -> list:
    """2 Nov 2026 (real09: '1.BODRUM' + 'KAT PLANI' + 'Ö:1/50' + '(0,00)', 'ÇATI' + 'KAT PLANI', each a text of its
    own; the plans read 'KAT PLANI' with no level): the texts of one title line joined, left to right (same height
    within ``LINE_HEIGHT_TOL``, same rotation, baselines within ``LINE_BASELINE_TOL`` heights, gaps up to ``LINE_GAP``
    heights). A joined line is a new ``Txt`` with the id, layer and evidence of its class-word run (else its first) and
    the union box; a text alone stays as it is. O(n log n): a sweep over the baselines."""
    import dataclasses

    items = sorted((t for t in texts if getattr(t, "height", 0) > 0),
                   key=lambda t: (round(t.rotation_deg), t.box[1]))
    out = [t for t in texts if not getattr(t, "height", 0) > 0]
    k = 0
    while k < len(items):
        # one baseline band: texts of one rotation whose baselines lie within the tolerance of the band's first
        first = items[k]
        band = [first]
        k += 1
        while k < len(items) and round(items[k].rotation_deg) == round(first.rotation_deg) \
                and items[k].box[1] - first.box[1] <= LINE_BASELINE_TOL * max(first.height, items[k].height):
            band.append(items[k])
            k += 1
        band.sort(key=lambda t: t.box[0])
        used: set = set()
        for i, t in enumerate(band):
            if id(t) in used:
                continue
            line, last = [t], t
            used.add(id(t))
            for u in band[i + 1:]:
                if id(u) in used or abs(u.height - t.height) > LINE_HEIGHT_TOL * t.height:
                    continue
                gap = u.box[0] - last.box[2]
                if gap > LINE_GAP * max(last.height, u.height):
                    break
                if gap < -0.5 * max(last.height, u.height):
                    continue
                line.append(u)
                used.add(id(u))
                last = u
            if len(line) == 1:
                out.append(t)
                continue
            key = next((x for x in line if class_of(x.text) is not None), line[0])
            box = (min(x.box[0] for x in line), min(x.box[1] for x in line), max(x.box[2] for x in line),
                   max(x.box[3] for x in line))
            out.append(dataclasses.replace(key, text=" ".join(x.text.strip() for x in line), box=box,
                                           height=max(x.height for x in line)))
    return out


def pick_title(texts, geometry_box, region_height: Optional[float] = None, fallback: bool = True):
    """The region's title: among its texts with a class or level word, the tallest (ties: the lowest, then the
    leftmost). Texts inside the drawing count only when they are clearly larger than its labels (>= 2 x the median
    text height); below or above the drawing (within 0.3 x its height) any keyword text counts. ``fallback``: a
    keyword text inside at label size counts when nothing else does (drawings only, not a title block's field)."""
    import statistics

    if not texts:
        return None
    median_h = statistics.median(t.height for t in texts) if texts else 0.0
    texts = join_lines(texts) if len(texts) > 1 else texts
    h = region_height if region_height is not None else (geometry_box[3] - geometry_box[1])
    # 2 Nov 2026 (real13: the elevations' and a wall section's floor names, '2.3.Bodrum Kat' 58 units high, outranked
    # the title 'MERDİVEN KESİTİ DETAYI' and made a floor plan of them): a region whose texts name
    # ``MANY_LEVELS`` or more levels is a section or an elevation; its level words are floor names, never its title.
    named = {lw.label for t in texts if class_of(t.text) is None for lw in (level_of(t.text),) if lw is not None}
    many = len(named) >= MANY_LEVELS
    cands = []
    for t in texts:
        if class_of(t.text) is None and (level_of(t.text) is None or many):
            continue
        p = t.point
        outside = p[1] < geometry_box[1] or p[1] > geometry_box[3] or p[0] < geometry_box[0] or p[0] > geometry_box[2]
        near = (geometry_box[1] - 0.3 * h - t.height <= p[1] <= geometry_box[3] + 0.3 * h + t.height)
        if outside and near or (not outside and t.height >= 2.0 * median_h) or len(texts) == 1:
            cands.append(t)
    if not cands and fallback:
        # A drawing whose only keyword text sits inside it at label size (a synthetic title inside the frame).
        cands = [t for t in texts if class_of(t.text) is not None]
    if not cands:
        return None
    return max(cands, key=lambda t: (t.height, -t.point[1], -t.point[0]))


# 27 Nov 2026 (audit fix round 4, R07 a): one slope text pattern for every reader, the number before or after the word
# ('EĞİM %33', 'EĞİM:33%', 'EĞİM%33', '%30 EĞİM', '%33 EGIM', '30% SLOPE'); only a number next to a slope word (a
# dimension text holding '%' is no slope)
_SLOPE_WORD = r"(?:EGIMI?|SLOPE|PENTE|NEIGUNG|GEFALLE)"   # round 4b: also "CATI EGIMI %30"
_PCT = r"(\d{1,3}(?:[.,]\d+)?)"
SLOPE_PCT_RE = re.compile(r"\b" + _SLOPE_WORD + r"\b\s*[:=]?\s*%\s*" + _PCT
                          + r"|\b" + _SLOPE_WORD + r"\b\s*[:=]?\s*" + _PCT + r"\s*%"
                          + r"|%\s*" + _PCT + r"\s*" + _SLOPE_WORD + r"\b"
                          + r"|(?<![\d.,])" + _PCT + r"\s*%\s*" + _SLOPE_WORD + r"\b")


def slope_pct(text: str, roof: bool = False) -> Optional[float]:
    """The slope in per cent a slope text gives (``slope_reading``), or None (pure). ``roof``: the text stands on a roof
    plan, where a bare angle ('30°') is a slope too."""
    rd = slope_reading(text, roof)
    return None if rd is None else rd["pct"]


# 27 Nov 2026 (audit fix round 5b, R07 f: 'EĞİM 30' and 'EĞİM 30°' were not read): a slope in degrees ('EĞİM 30°',
# '30 DERECE', on a roof plan a bare '30°') and a slope word with a bare number ('EĞİM 30', 'EĞİM:30'); a bare number is
# per cent (28 Nov 2026 fix-up: over the whole of ``SLOPE_BARE_PCT``, never degrees); a length unit after it is no slope
_DEG = r"(\d{1,2}(?:[.,]\d+)?)\s*(?:DEG\b|DERECE\b)"
SLOPE_DEG_RE = re.compile(r"\b" + _SLOPE_WORD + r"\b\s*[:=]?\s*" + _DEG + r"|" + _DEG + r"\s*" + _SLOPE_WORD + r"\b")
SLOPE_BARE_DEG_RE = re.compile(r"^\s*" + _DEG + r"\s*$")
# 28 Nov 2026 (fix-up, SECTIONS-7: 'EĞİM 30 MT' read as 30 %): every length, area, volume or count word after the number
# is no slope
UNIT_WORDS = r"(?:CM|MM|MT|MTR|METRESI|METRES|METERS|METRE|METER|M2|M3|M²|M³|M|ADET|AD|KG|LT)"
SLOPE_BARE_RE = re.compile(r"\b" + _SLOPE_WORD + r"\b\s*[:=]?\s*(\d{1,3}(?:[.,]\d+)?)(?![\d.,%])(?!\s*" + UNIT_WORDS
                           + r"(?![A-Z0-9]))")
SLOPE_PCT_PLAUSIBLE = (10.0, 150.0)
SLOPE_BARE_PCT = (5.0, 150.0)       # 28 Nov 2026 (fix-up, SECTIONS-7): a bare number is per cent over this whole range
PLAN_ANGLES_DEG = (45.0, 90.0)      # ... and a bare angle on a roof plan of 45 or 90 degrees is a plan angle, no pitch


def unescape_dxf(text: str) -> str:
    """A DXF text with its escapes read (pure; round S8 pass 2, B2: ``'%%% 35'`` is ``'% 35'``, ``%%d`` a degree sign): the
    one place of the slope and roof readers, and since the merge of rounds S8 and S10 (15 Dec 2026) a call of the project's
    one text decoder, ``wenart.textfold.decode_cad_text`` (the ``%%`` family and the ``\\U+XXXX`` escapes alike)."""
    return decode_cad_text(text or "")


_SLOPE_WORD_RE = re.compile(r"\b" + _SLOPE_WORD + r"\b")
_SLOPE_NUMBER_RE = re.compile(r"^\s*(?:%\s*[:=]?\s*\d{1,3}(?:[.,]\d+)?|\d{1,3}(?:[.,]\d+)?\s*%)\s*$")


def has_slope_word(text: str) -> bool:
    """True when the text holds a slope word ('EĞİMİ', 'SLOPE', 'PENTE', 'NEIGUNG') (pure)."""
    return bool(_SLOPE_WORD_RE.search(fold(unescape_dxf(text))))


def is_slope_number(text: str) -> bool:
    """True when the text is a slope's number alone with its percent sign ('%35', '% 35', '35 %'; DXF escapes read; pass 3, m1: a bare
    number ('26.56' is a level mark, '12.50' an area) is no slope) (pure)."""
    return bool(_SLOPE_NUMBER_RE.match(unescape_dxf(text)))


def slope_reading(text: str, roof: bool = False) -> Optional[dict]:
    """``{"pct", "deg", "unit": "percent" | "degrees", "form"}`` of a slope text, or None (pure): ``SLOPE_PCT_RE`` (a
    '%' sign), then degrees (a degree sign or 'DERECE' next to a slope word; on a roof plan, ``roof``, a bare angle),
    then a slope word with a bare number (per cent when plausible as a roof's per cent, degrees when only plausible as
    a roof's angle).
    28 Nov 2026 (fix-up, SECTIONS-7: 'EĞİM 9.5' gave 16.7 % and 'EĞİM 12' 12 %, a larger number a flatter roof; '45°' on
    a roof plan gave a 45 degree roof): a bare number is always per cent (``SLOPE_BARE_PCT``: monotonic; a low one is a
    low pitch that the roof readers list as no roof pitch), a bare angle on a roof plan is never 45 or 90 degrees (a
    plan's corner or hip angle) and has the form "bare angle" (the roof plan reader counts it only inside the eaves
    loop and never on a dimension layer)."""
    import math as _m
    raw = unescape_dxf(text or "").replace("°", " DEG ").replace("º", " DEG ").replace("˚", " DEG ")
    folded = fold(raw)
    m = SLOPE_PCT_RE.search(folded)
    if m:
        v = float(next(g for g in m.groups() if g).replace(",", "."))
        return {"pct": v, "deg": _m.degrees(_m.atan(v / 100.0)), "unit": "percent", "form": "percent sign"}
    m = SLOPE_DEG_RE.search(folded)
    bare = None if m else (SLOPE_BARE_DEG_RE.search(folded) if roof else None)
    if m or bare:
        d = float(next(g for g in (m or bare).groups() if g).replace(",", "."))
        if bare and any(abs(d - a) <= 0.5 for a in PLAN_ANGLES_DEG):
            return None
        if 0.0 < d < 80.0:
            return {"pct": round(_m.tan(_m.radians(d)) * 100.0, 3), "deg": d, "unit": "degrees",
                    "form": "bare angle" if bare else "degree sign"}
        return None
    m = SLOPE_BARE_RE.search(folded)
    if m:
        v = float(m.group(1).replace(",", "."))
        if SLOPE_BARE_PCT[0] <= v <= SLOPE_BARE_PCT[1]:
            return {"pct": v, "deg": _m.degrees(_m.atan(v / 100.0)), "unit": "percent", "form": "bare number"}
    return None
