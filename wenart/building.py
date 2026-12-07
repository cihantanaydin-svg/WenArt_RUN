"""Helpers for the building JSON (``wenart/schema/building.schema.json``).

What lives here:
- ``empty_building``: a dict with every required top-level key, so modules
  only fill in what they know.
- ``evidence``: the one constructor for evidence objects (every element in the
  building JSON carries at least one).
- ID generation following the convention in docs/milestone2.md
  (``L0``, ``w_L0_001``, ``d_L0_001``, ``win_L0_001``, ``o_L0_001``,
  ``r_L0_salon``, ``f_L0_001``, ``c_001``).
- Label normalisation for room labels (Turkish and, since Milestone 7, English:
  vocabulary, type priority, casing) and Turkish level titles.
- ``validate`` against the schema with jsonschema, plus ``save``/``load``.

Why a module and not ad-hoc dicts: three code paths (synthetic truth, vector
ingest, raster recognition) must produce the same shapes and the same IDs so
the tests can compare them element by element.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import jsonschema

from wenart import textfold as _textfold
from wenart import units

SCHEMA_PATH = Path(__file__).resolve().parent / "schema" / "building.schema.json"
SCHEMA_VERSION = "0.1"

METHODS = ("vector", "raster", "ocr", "ai", "derived", "inferred")   # inferred: Milestone 11
ROOM_TYPES = ("living", "dining", "bedroom", "kitchen", "bathroom", "wc", "hall", "balcony", "storage", "prayer", "stair",
              "shaft", "garage", "technical", "other",
              "unknown", "porch")   # porch: 27 Nov 2026 (R08), an open entrance porch under the slab above

# Element kind -> ID prefix. Rooms and levels have their own functions.
ID_PREFIX = {
    "wall": "w",
    "door": "d",
    "window": "win",
    "opening": "o",
    "furniture": "f",
    "conflict": "c",
}

# Keyword (lower-case, Turkish letters folded to ASCII) -> room_type
# (docs/milestone2.md, extended in docs/milestone6.md §3.3). A Turkish keyword
# matches at the start of a word, so inflected forms count (``banyosu`` -> ``banyo``).
_TURKISH_ROOM_KEYWORDS = [
    ("salon", "living"),
    ("yasama", "living"),        # real03 (10 Oct 2026): YAŞAMA (living space)
    ("oturma", "living"),
    ("gunluk", "living"),        # real10 (1 Nov 2026): GÜNLÜK ODA (the family room beside the salon)
    ("yatak", "bedroom"),
    ("cocuk", "bedroom"),
    ("ebeveyn", "bedroom"),
    ("mutfak", "kitchen"),
    ("banyo", "bathroom"),
    ("dus", "bathroom"),
    ("wc", "wc"),
    ("lavabo", "wc"),
    ("tuvalet", "wc"),
    ("hol", "hall"),
    ("antre", "hall"),
    ("koridor", "hall"),
    ("giris", "hall"),
    ("ruzgarlik", "hall"),       # real03: RÜZGARLIK (wind lobby at the entrance)
    ("sahanlik", "hall"),        # G2 re-review (probe W3b-4): a stair landing is a hall, as the English 'landing' ...
    ("sahanlig", "hall"),        # ... (KAT SAHANLIĞI) ...
    ("lobi", "hall"),            # ... and a lobby (LOBİ) as 'lobby'
    ("merdiven", "stair"),       # real03: KAT / YANGIN MERDİVENİ (stair rooms are not furnished)
    ("saft", "shaft"),           # real03: ELEKTRİK / MEKANİK ŞAFT, HAVA BACASI (shafts are not furnished)
    ("baca", "shaft"),
    ("asansor", "shaft"),        # a lift shaft
    ("galeri", "shaft"),         # 3 Nov 2026 (real09, user: the duplex flats' 'galeri' over the floor below): a void
    ("bosluk", "shaft"),         # BOŞLUK / GALERİ BOŞLUĞU (a void: no floor, never furnished, see VOID_WORDS)
    ("boslug", "shaft"),
    ("balkon", "balcony"),
    ("teras", "balcony"),
    ("kiler", "storage"),
    ("depo", "storage"),
    ("siginak", "storage"),      # real10: SIĞINAK (the basement shelter)
    # 4 Nov 2026 (real07, user: "If this is a garage (garaj) there will be a car inside ... it requires a garage door";
    # "this is kat kalaruferi, it is like a heating room"): garages and the boiler / plant rooms
    ("garaj", "garage"),
    ("otopark", "garage"),
    ("kat kal", "technical"),    # KAT KAL. = kat kaloriferi, the flat's own boiler
    ("kalorifer", "technical"),
    ("kazan", "technical"),      # KAZAN DAİRESİ, the boiler room
    ("tesisat", "technical"),
    ("hidrofor", "technical"),
    ("calisma", "other"),
    # 12 Nov 2026 (review of the reader targets, real15 F6: 'SPOR ODASI' 43.00 m2 was no label): '<word> ODASI' is
    # Turkish for 'the room of <word>', a room name of its own (SPOR, OYUN, HOBİ ODASI); a known word before it decides
    # the type (YATAK ODASI a bedroom), else it is other (last in ROOM_TYPE_PRIORITY). ODA alone stays generic.
    ("odasi", "other"),
    # 12 Nov 2026 (round-2 review, G1: 'ELK. PANO ODASI' was furnished with a corner sofa): '<a plant or service
    # word> ODASI' is a technical room, never furnished (``TECHNICAL_ODASI_WORDS`` in ``room_type_for``); the plant
    # words alone are no room words (a 'PANO' or 'POMPA' note names no room)
]
# English room names (docs/milestone7.md §2.7.2). An English keyword is a whole word (an
# optional plural ``s``/``es`` allowed); the words of a two-word keyword may be written
# together or joined by a space, hyphen or underscore (``bed room``, ``bedroom``, ``bed-room``).
# ``hall`` alone is a living room in a large face (``room_type_for`` with the face size).
# The few one-word compounds (``kitchenette``, ``storeroom``, ``hallway``) are listed as such.
_ENGLISH_ROOM_KEYWORDS = [
    ("drawing", "living"), ("living", "living"), ("lounge", "living"), ("family", "living"),
    ("sitting", "living"),
    ("dining", "dining"),
    ("bed room", "bedroom"), ("master", "bedroom"), ("guest room", "bedroom"), ("kids", "bedroom"),
    ("children", "bedroom"), ("nursery", "bedroom"), ("br", "bedroom"),
    ("kitchen", "kitchen"), ("kitchenette", "kitchen"), ("kit", "kitchen"), ("pantry", "kitchen"),
    ("bath", "bathroom"), ("bath room", "bathroom"), ("shower", "bathroom"),
    ("toilet", "wc"), ("wc", "wc"), ("w.c", "wc"), ("powder", "wc"),
    ("hall", "hall"), ("hallway", "hall"), ("lobby", "hall"), ("passage", "hall"), ("corridor", "hall"),
    ("foyer", "hall"), ("entrance", "hall"), ("entry", "hall"), ("landing", "hall"),
    ("balcony", "balcony"), ("terrace", "balcony"), ("deck", "balcony"), ("verandah", "balcony"),
    ("veranda", "balcony"),
    ("store", "storage"), ("storeroom", "storage"), ("storage", "storage"), ("closet", "storage"),
    ("box room", "storage"),
    ("garage", "garage"), ("carport", "garage"), ("boiler room", "technical"), ("plant room", "technical"),
    ("boiler", "technical"), ("technical room", "technical"), ("mechanical room", "technical"),
    ("pooja", "prayer"), ("puja", "prayer"), ("prayer", "prayer"), ("mandir", "prayer"),
    ("stair", "stair"), ("staircase", "stair"), ("stairwell", "stair"), ("shaft", "shaft"), ("lift", "shaft"),
    ("elevator", "shaft"),
    ("void", "shaft"), ("open to below", "shaft"), ("double height", "shaft"), ("luftraum", "shaft"),
    ("vide", "shaft"), ("vacio", "shaft"), ("doble altura", "shaft"), ("vuoto", "shaft"), ("doppia altezza", "shaft"),
    ("study", "other"), ("office", "other"), ("utility", "other"), ("laundry", "other"),
    ("servant", "other"), ("maid", "other"),
]
_ROOM_TYPE_KEYWORDS = _TURKISH_ROOM_KEYWORDS + _ENGLISH_ROOM_KEYWORDS
# 3 Nov 2026 (real09, user: "each duplex flat has its inner stair and a 'galeri' void over the floor below"): a room
# whose label means a void over the floor below (a gallery space, double height) has no floor of its own: its outline
# is an opening in its level's floor slab (``sheets.to_building``: kind ``void``, source ``drawn``) with guards on its
# free edges; it is typed ``shaft`` (never furnished). Turkish words at the start of a word, the others whole words.
VOID_WORDS_TURKISH = ("galeri", "bosluk", "boslug")
VOID_WORDS = ("void", "open to below", "double height", "luftraum", "vide", "vacio", "doble altura", "vuoto",
              "doppia altezza")


def is_void_label(label: Optional[str]) -> bool:
    """A room label that means a void over the floor below (``VOID_WORDS``). 19 Nov 2026 (review A3, OA3-03 (2): real13's
    'ASANSÖR BOŞLUĞU', the lift's shaft and pit, became a slab void and its room an unlabelled 'Oda'): a lift's void is
    its shaft, no void label."""
    if not label:
        return False
    text = fold_ascii(str(label)).lower()
    if any(re.search(rf"(?<![a-z]){w}", text) for w in LIFT_KEYWORDS):
        return False
    if any(re.search(rf"(?<![a-z]){w}(?!e)", text) for w in VOID_WORDS_TURKISH):   # not 'Galerie' (a mezzanine)
        return True
    return any(english_keyword_re(w).search(text) for w in VOID_WORDS)
# English words for the bathroom rule: a bath or shower word together with a toilet word is a
# bathroom (``Bath+ Toilet``, ``Bath/WC``); Turkish labels keep wc first (``Banyo/WC`` -> wc).
_ENGLISH_BATH_WORDS = ("bath", "bath room", "shower")
_ENGLISH_TOILET_WORDS = ("toilet", "wc", "w.c")
# Keywords that say nothing about the language (for the casing rule of normalise_room_label).
_NEUTRAL_KEYWORDS = ("wc",)
# Turkish words that are no room-type keyword but show a Turkish label (``YEMEK ODASI``).
_TURKISH_MARKERS = ("oda", "yemek", "giyinme", "camasir", "merdiven", "asansor")
_TURKISH_LETTERS = set("çğıöşüÇĞİÖŞÜ")
# When several keywords match, the room type that comes first here wins:
# ``EBEVEYN BANYO`` is a bathroom, ``SALON + MUTFAK`` a living room (its
# documented kitchen pieces stay kitchen pieces), ``Kitchen & Dining`` a kitchen.
ROOM_TYPE_PRIORITY = ("wc", "bathroom", "storage", "balcony", "stair", "shaft", "garage", "technical", "bedroom", "living",
                      "kitchen", "dining", "prayer", "hall", "other")
LIFT_KEYWORDS = {"asansor", "lift", "elevator"}
# 12 Nov 2026 (round-2 review, G1): '<word> ODASI' with one of these words is a technical room, never furnished
TECHNICAL_ODASI_WORDS = ("pano", "elk", "elektrik", "kazan", "jenerator", "trafo", "pompa", "siginak", "tesisat",
                         "makine", "makina", "arsiv", "depo", "hidrofor", "kalorifer", "ups", "server")
# 19 Nov 2026 (review A3, A3FC-4: real11's 'ELEKTR.ODASI', and 'SAYAÇ ODASI', 'TEKNİK ODA', 'MAKİNE DAİRESİ', 'AS.MAK.
# DAIRESI' stayed 'other' and were furnished): the plant words, with ODASI, ODA or DAIRESI. Review A4 (A4C-07:
# 'PANORAMA ODASI', 'KLİMALI ODA', 'DEPOLU ODA', 'ELEK.ŞOH. YATAK ODASI' and 'YATAK ODASI KLİMA' became plant rooms;
# SW-A4-04: real16's 'TEKNİK HACİM' did not): a plant word as a whole word (the abbreviations ELEK., ELEKTR..., JENERAT...
# as word starts; MAKİNA / MAKİNE only right before its noun), at most two of them, right before a space noun (ODASI,
# ODA, DAİRESİ, HACİM / HACMİ, ALAN / ALANI, MAHAL / MAHALLİ, BÖLÜM / BÖLÜMÜ)
TECHNICAL_WORD_RE = re.compile(r"(?<![a-z])(?:(?:elek|elektr|jenerat)[a-z]*\.?|(?:pano|elk|kazan|trafo|pompa|siginak|"
                               r"tesisat|mak|makn|arsiv|depo|hidrofor|kalorifer|ups|server|sayac|teknik|santral|klima|"
                               r"motor)(?![a-z])\.?)")
TECHNICAL_ROOM_RE = re.compile(r"(?<![a-z])(?:odasi|oda|dairesi|hacim|hacmi|alan|alani|mahal|mahalli|mahali|bolum|bolumu)"
                               r"(?![a-z])")
TECHNICAL_RUN_RE = re.compile(r"(?<![a-z])(?:(?:" + TECHNICAL_WORD_RE.pattern + r")[\s.]*){1,2}(?:"
                              + TECHNICAL_ROOM_RE.pattern + r")|(?<![a-z])makin[ae][\s.]*(?:odasi|dairesi)(?![a-z])")
# 19 Nov 2026 (review A3, OA3-03: real13's 'ASANSÖR MAKİNA HİDROLİK' and 'ASANSÖR MAK.DAİR.', real14's 'ASANSÖR
# MAKN.DAİRESİ' were lift shafts with sliding landing doors): a lift's machine room, in its abbreviations; one test for
# the reader's type, the lift rules and the checks (``labels.SENSE_WORDS`` technical says the same)
# Review A4 (19 Nov 2026, A4C-07: 'ASANSÖR MAKSIMUM 8 KİŞİ' and 'MAKİNE DAİRESİZ ASANSÖR', a lift with no machine room,
# became machine rooms; POD-A4-01: real10's 13.3 m2 'Asansör Mahali' on the roof stayed a shaft): word ends, and
# 'dairesiz' (without a machine room) names none
MACHINE_ROOM_RE = re.compile(r"(?<![a-z])(?:asansor\s*(?:mak(?:\.|(?![a-z]))|makin[ae]?(?![a-z])|makn(?![a-z]))|"
                             r"makin?a?e?\s*dair(?:esi)?(?![a-z])|makn(?![a-z])|mak\.?\s*dair(?:esi)?(?![a-z])|"
                             r"machine\s*room|motor\s*(?:room|odasi)(?![a-z])|maschinenraum|"
                             r"mahal(?:li)?\s*(?:asansor|makin))")
# ... and 'ASANSÖR MAHALLİ' ('the lift's space') names the shaft when it is a lift's size, its machine room when larger
LIFT_SPACE_RE = re.compile(r"(?<![a-z])(?:asansor|lift|elevator)\s*(?:makin[ae]\s*)?mahal(?:li|i)?(?![a-z])")
LIFT_SPACE_MAX_M2 = 8.0          # ``labels.AREA_RANGES['lift']``'s upper end: a larger lift space is its machine room


# 19 Nov 2026 (merge with the building-sense branch, review CODE-05): 'without a machine room' (makinesiz, makinasız,
# makine dairesiz, MRL, machine-room-less) names a lift, never its machine room
MACHINE_LESS_RE = re.compile(r"(?<![a-z])(?:makin[ae]s[iu]z\w*|makin?a?e?\s*dairesiz\w*|mak\.?\s*dairesiz\w*|mrl|"
                             r"machine[\s-]*room[\s-]*less)(?![a-z])")


def machine_room(label: Optional[str], area_m2: Optional[float] = None) -> bool:
    """19 Nov 2026 (review A3, OA3-03): a label naming a lift's (or a plant's) machine room (``MACHINE_ROOM_RE``), never
    one that says the lift has none (``MACHINE_LESS_RE``, its words left out before the search). Review A4 (POD-A4-01):
    a lift space ('ASANSÖR MAHALLİ', ``LIFT_SPACE_RE``) larger than a lift (``area_m2`` over ``LIFT_SPACE_MAX_M2``) is
    one too."""
    if not label:
        return False
    text = MACHINE_LESS_RE.sub(" ", " ".join(fold_ascii(str(label)).lower().split()))
    if MACHINE_ROOM_RE.search(text):
        return True
    return area_m2 is not None and float(area_m2) > LIFT_SPACE_MAX_M2 and bool(LIFT_SPACE_RE.search(text))
BEDROOM_MIN_M2 = 6.0          # a room an abbreviation alone calls a bedroom (Y. / Ç. ODASI) is one only from this size
# ``hall`` alone names a living room when its face is at least this large and this compact (§2.7.2).
HALL_AS_LIVING_MIN_AREA = 9.0
HALL_AS_LIVING_MAX_ASPECT = 2.5


def english_keyword_re(keyword: str) -> re.Pattern:
    """Whole-word pattern for an English keyword on ``fold_ascii`` text (see ``_ENGLISH_ROOM_KEYWORDS``)."""
    words = [re.escape(w) for w in keyword.split()]
    body = r"[\s\-_]*".join(words)
    return re.compile(rf"(?<![a-z]){body}(?:s|es)?(?![a-z])")


_ENGLISH_PATTERNS = [(english_keyword_re(k), k, t) for k, t in _ENGLISH_ROOM_KEYWORDS]

# Area suffix such as "24,50 m²", "24.5 m2", "24,50m²", "110 sq ft" (wenart.units).
_AREA_RE = units.AREA_SUFFIX_RE
_LEVEL_NUMBER_RE = re.compile(r"(\d+)\s*\.?\s*KAT")


# --------------------------------------------------------------------------
# Building skeleton, evidence
# --------------------------------------------------------------------------

def empty_building(project_id: str, source_folder: str, pipeline_commit: str,
                   created_utc: Optional[str] = None, brief: Optional[dict] = None,
                   status: str = "ok") -> dict:
    """A building dict with all required top-level keys and empty lists."""
    if created_utc is None:
        created_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    project = {
        "id": project_id,
        "source_folder": source_folder,
        "created_utc": created_utc,
        "pipeline_commit": pipeline_commit,
    }
    if brief is not None:
        project["brief"] = brief
    return {
        "schema_version": SCHEMA_VERSION,
        "project": project,
        "status": status,
        "documents": [],
        "levels": [],
        "walls": [],
        "openings": [],
        "rooms": [],
        "furniture": [],
        "conflicts": [],
        "unverified": [],
        "warnings": [],
    }


def evidence(file: str, method: str, confidence: float, *, page: Optional[int] = None,
             layer: Optional[str] = None, entity: Optional[str] = None, block: Optional[str] = None,
             pixel_box: Optional[list] = None, dpi: Optional[float] = None, model: Optional[str] = None,
             pass_: Optional[int] = None, text: Optional[str] = None, region_id: Optional[str] = None,
             rule: Optional[str] = None) -> dict:
    """Build an evidence object. Only the keys that are given are written, so
    JSON stays short; the schema treats missing and null the same.

    ``pass_`` has a trailing underscore because ``pass`` is a Python keyword;
    it is written as ``pass`` in the JSON.
    """
    if method not in METHODS:
        raise ValueError(f"unknown evidence method {method!r}")
    if not 0.0 <= confidence <= 1.0:
        raise ValueError(f"confidence out of range: {confidence}")
    ev: dict[str, Any] = {"file": file, "method": method, "confidence": confidence}
    optional = {
        "page": page, "layer": layer, "entity": entity, "block": block,
        "pixel_box": pixel_box, "dpi": dpi, "model": model, "pass": pass_, "text": text,
        "region_id": region_id, "rule": rule,          # Milestone 10: the sheets.json region, the deciding rule
    }
    for key, value in optional.items():
        if value is not None:
            ev[key] = value
    return ev


# --------------------------------------------------------------------------
# Text normalisation (Turkish aware)
# --------------------------------------------------------------------------

_TR_LOWER = str.maketrans({"I": "ı", "İ": "i"})
_TR_UPPER = str.maketrans({"i": "İ", "ı": "I"})
_TR_ASCII = _textfold.TR_ASCII

def turkish_lower(text: str) -> str:
    """Lower-case with Turkish dotted/dotless i rules (``I`` -> ``ı``, ``İ`` -> ``i``)."""
    return text.translate(_TR_LOWER).lower()


def turkish_upper(text: str) -> str:
    """Upper-case with Turkish rules (``i`` -> ``İ``, ``ı`` -> ``I``)."""
    return text.translate(_TR_UPPER).upper()


def turkish_title(text: str) -> str:
    """Title case word by word with Turkish rules: ``YATAK ODASI`` -> ``Yatak Odası``."""
    words = []
    for word in turkish_lower(text).split():
        words.append(turkish_upper(word[0]) + word[1:])
    return " ".join(words)


fold_ascii = _textfold.fold_ascii       # 29 Oct 2026: in wenart.textfold (Blender's Python reads it there)


slugify = _textfold.slugify           # 27 Nov 2026 (audit O1): in wenart.textfold too (Blender's Python reads it there)


def variant_slug(text: str) -> str:
    """Milestone 10: the ASCII slug of an alternative plan's name, hyphens (``( Açık mutfak)`` -> ``acik-mutfak``;
    the base: ``base``); building.schema ``levels[].variant_slug``."""
    return slugify(str(text).strip(" ()")).replace("_", "-")


def variant_id(level_id: str, slug: str) -> str:
    """Milestone 10: the variant id of an alternative level (``L-1b``, ``acik-mutfak`` -> ``l-1b-acik-mutfak``);
    ``base`` for the base. Used in outputs/<p>/variants/<id>/ and <p>-<id>.blend/.glb."""
    return "base" if slug == "base" else f"{level_id.lower()}-{slug}"


# building.schema.json $defs/variant id (filesystem-safe: a folder name under outputs/<p>/variants/).
VARIANT_ID_RE = re.compile(r"^(base|l-?[0-9]+[b-z]-[a-z0-9]+(-[a-z0-9]+)*)$")


def alternative_ids(building: Optional[dict]) -> list[str]:
    """Milestone 10: the ids of the building's alternatives (``variants[]`` without ``base``), in file order; an id
    that does not match the schema pattern is left out (it names a folder)."""
    out: list[str] = []
    for v in (building or {}).get("variants") or []:
        vid = v.get("id") if isinstance(v, dict) else None
        if isinstance(vid, str) and vid != "base" and VARIANT_ID_RE.match(vid) and vid not in out:
            out.append(vid)
    return out


# --------------------------------------------------------------------------
# Room and level labels
# --------------------------------------------------------------------------

def parse_area_label(text: str) -> tuple[str, Optional[float]]:
    """Split an optional area suffix off a label: ``SALON 24,50 m²`` -> (``SALON``, 24.5).

    The area is parsed by ``wenart.units`` (m² or sq ft, returned in m²).
    """
    split = units.area_suffix(text)
    if split is None:
        return text.strip(), None
    head, m2, _system, _area_text = split
    return head, m2


# 12 Nov 2026 (review of the reader targets, real18: 'Y.ODASI' rooms typed other, 'SUDEPOSU' no room word): the
# abbreviations of the Turkish room words before ODA / ODASI / OD. (a letter and a dot; ``Y.ODASI`` yatak odası, ``Ç.ODASI``
# çocuk odası, ``O.ODASI`` oturma odası, ``E.YAT.OD.`` ebeveyn yatak odası, ``YAT.OD.`` yatak odası) ...
_TURKISH_ABBREVIATIONS = ((re.compile(r"(?<![a-z.])y\s*\.\s*(?=od)"), "yatak "),
                          (re.compile(r"(?<![a-z.])c\s*\.\s*(?=od)"), "cocuk "),
                          (re.compile(r"(?<![a-z.])o\s*\.\s*(?=od)"), "oturma "),
                          (re.compile(r"(?<![a-z.])e\s*\.\s*(?=yat)"), "ebeveyn "),
                          (re.compile(r"(?<![a-z])yat\s*\.\s*(?=od)"), "yatak "))
# 24 Nov 2026 (real15: 'Lav.', the guest WC, typed other; review of f706c8a1: 'LAV.+DUŞ' is a bathroom): LAV. is
# lavabo (a WC) when the label names no shower or bath
_LAV_RE = re.compile(r"(?<![a-z])lav\s*\.(?![a-z])")
_BATH_WORDS_RE = re.compile(r"(?<![a-z])(?:dus|banyo|kuvet|kuvvet|jakuzi|bath|shower)")
# ... and a two-word room name written as one word (``SUDEPOSU`` su deposu, ``YANGINMERDIVENI``): a word starting with
# one of these modifiers whose rest starts with a Turkish room keyword is read as the two words
_TURKISH_COMPOUND_HEADS = ("su", "yangin", "kat", "cop", "asansor", "elektrik", "yakit", "isi", "hava", "servis",
                           "ana", "giris", "dis", "ic")


def _room_words(folded: str) -> str:
    """The folded label with the Turkish abbreviations written out and compound room names split (see above)."""
    for rx, word in _TURKISH_ABBREVIATIONS:
        folded = rx.sub(word, folded)
    if not _BATH_WORDS_RE.search(folded):
        folded = _LAV_RE.sub("lavabo ", folded)
    words = []
    for w in folded.split(" "):
        for head in _TURKISH_COMPOUND_HEADS:
            rest = w[len(head):]
            if w.startswith(head) and len(rest) >= 3 and any(rest.startswith(k) for k, _ in _TURKISH_ROOM_KEYWORDS
                                                              if len(k) >= 3 and " " not in k):
                w = f"{head} {rest}"
                break
        words.append(w)
    return " ".join(words)


def _plain_keyword_hits(label: str) -> tuple[list, list]:
    """``room_keyword_hits`` without the abbreviations and compounds written out."""
    folded = fold_ascii(label)
    turkish = [(keyword, room_type) for keyword, room_type in _TURKISH_ROOM_KEYWORDS
               if re.search(rf"(^|[^a-z]){keyword}", folded)]
    english = [(keyword, room_type) for pattern, keyword, room_type in _ENGLISH_PATTERNS if pattern.search(folded)]
    return turkish, english


# 12 Nov 2026 (round-2 review, A2-FC7 / F2): the room words that only type a room (the generic '<word> ODASI'; the
# plant-room words, should they ever become room words): a label named by these alone is no evidence for the wall-layer
# choice
NO_VOTE_WORDS = frozenset({"odasi", "pano", "elektrik", "jenerator", "trafo", "pompa", "makine", "makina"})


def generic_odasi_only(label: Optional[str]) -> bool:
    """12 Nov 2026 (round-2 review, A2-FC7: 'ELK. PANO ODASI' became a fourth label of real10's basement and flipped its
    wall layers; coordinator, round 3: "label words must never vote in the wall-layer choice"): a label named only by
    the generic '<word> ODASI' or a plant-room word (``NO_VOTE_WORDS``; no other room word) names a room, but is no
    evidence for the wall-layer choice (``walls._labels_m``)."""
    if not label:
        return False
    turkish, english = room_keyword_hits(label)
    return bool(turkish) and not english and {k for k, _ in turkish} <= NO_VOTE_WORDS


def room_keyword_hits(label: str) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(Turkish hits, English hits) as (keyword, room_type) pairs found in a label."""
    folded = _room_words(fold_ascii(label))
    turkish = [(keyword, room_type) for keyword, room_type in _TURKISH_ROOM_KEYWORDS
               if re.search(rf"(^|[^a-z]){keyword}", folded)]
    english = [(keyword, room_type) for pattern, keyword, room_type in _ENGLISH_PATTERNS if pattern.search(folded)]
    return turkish, english


def room_type_for(label: str, face_area_m2: Optional[float] = None, face_aspect: Optional[float] = None) -> str:
    """Map a (normalised or raw) room label to the schema ``room_type``.

    Every Turkish keyword that starts a word of the folded label matches
    (``EBEVEYN BANYOSU`` -> ``ebeveyn`` and ``banyo``), every English keyword
    that is a whole word of it (``Bath+ Toilet`` -> ``bath`` and ``toilet``).
    An English bath or shower word with a toilet word is a bathroom (before the
    priority; Turkish labels keep wc first: ``Banyo/WC`` -> wc). Otherwise the
    type earliest in ``ROOM_TYPE_PRIORITY`` wins. ``hall`` alone is a living
    room when the face is given and is at least ``HALL_AS_LIVING_MIN_AREA`` m²
    with an aspect of at most ``HALL_AS_LIVING_MAX_ASPECT``. No match -> ``other``.
    """
    turkish, english = room_keyword_hits(label)
    english_words = {keyword for keyword, _ in english}
    if english_words & set(_ENGLISH_BATH_WORDS) and english_words & set(_ENGLISH_TOILET_WORDS):
        return "bathroom"
    if not turkish and english_words == {"hall"} and face_area_m2 is not None and face_aspect is not None:
        if face_area_m2 >= HALL_AS_LIVING_MIN_AREA and face_aspect <= HALL_AS_LIVING_MAX_ASPECT:
            return "living"
    matched = {room_type for _, room_type in turkish + english}
    words = {keyword for keyword, _ in turkish + english}
    folded_l = fold_ascii(label).lower()
    if machine_room(label, face_area_m2):
        return "technical"                         # 19 Nov 2026 (review A3, OA3-03): a machine room, never a shaft
    if TECHNICAL_RUN_RE.search(folded_l):
        return "technical"                         # 12 Nov 2026: a plant or service room (ELK. PANO ODASI)
    if "bedroom" in matched and face_area_m2 is not None and face_area_m2 < BEDROOM_MIN_M2:
        plain_t, plain_e = _plain_keyword_hits(label)
        if "bedroom" not in {t for _, t in plain_t + plain_e}:
            # 12 Nov 2026 (round-2 review, G8): a one-letter abbreviation (Y. yatak or yemek, Ç. çocuk, çalışma or
            # çamaşır) names a bedroom only in a face a bed fits
            matched.discard("bedroom")
    if words & LIFT_KEYWORDS and "stair" not in matched and (
            matched & {"hall"} or re.search(r"(?<![a-z])onu(?![a-z])", fold_ascii(label))):
        # 12 Nov 2026 (review of the reader targets, A3): a lift lobby (ASANSÖR HOLÜ, ASANSÖR ÖNÜ, LIFT LOBBY) is a hall
        return "hall"
    for room_type in ROOM_TYPE_PRIORITY:
        if room_type in matched:
            return room_type
    if re.fullmatch(r"oda\s*[-_.]?\s*\d*", fold_ascii(label).strip()):
        # real03: ODA-01 ("room 1") in a flat is a bedroom. 26 Oct 2026 (user: "fix should be general"): only the
        # default of a generic word (``generic_room_label``); the furniture reading
        # (``ingest.generic.reading.generic_rooms``) gives such a room the type its agreed drawn anchors name when no
        # bed is drawn (real06's "ODA" with a sofa is a living room), logged corrected_by_ai.
        return "bedroom"
    return "other"


# 24 Nov 2026 (real17: 'S.ODASI', two rooms of 7-9 m2 with a window per flat beside its one ODA, typed other; review of
# f706c8a1: the letter alone may be makine, hidrofor, pano, depo, sandık or ütü): a room labelled with an abbreviation
# the vocabulary does not know before ODASI / OD. is a bedroom only in a flat's context: a kitchen or living room on its
# floor, a window to the outside and a bed's size (``BEDROOM_MIN_M2``); typed so it is ``inferred`` and listed; without
# that context it stays other and is listed for review
ABBREVIATED_ROOM_RE = re.compile(r"^\s*([a-z])\s*\.\s*(?:odasi|od\.?)\s*\d*\s*$")
FLAT_ROOM_TYPES = ("kitchen", "living")


def _poly_area(poly) -> float:
    return abs(0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                         for i in range(len(poly))))


def window_to_outside(room: dict, rooms: list[dict], openings: list[dict]) -> Optional[str]:
    """The id of a window on ``room``'s outline whose other side lies in no indoor room of its level (pure), or None."""
    from shapely.geometry import Point, Polygon

    poly = Polygon(room["polygon"])
    if not poly.is_valid or poly.area <= 0:
        return None
    others = [Polygon(r["polygon"]) for r in rooms if r is not room and r.get("level_id") == room.get("level_id")
              and len(r.get("polygon") or []) >= 3 and r.get("room_type") not in ("balcony",)]
    for o in openings:
        if o.get("type") != "window" or o.get("level_id") != room.get("level_id") or not o.get("center"):
            continue
        c = Point(o["center"])
        if poly.exterior.distance(c) > 0.4:
            continue
        near = poly.exterior.interpolate(poly.exterior.project(c))
        dx, dy = c.x - near.x, c.y - near.y
        if abs(dx) + abs(dy) < 1e-6:
            inner = poly.representative_point()
            dx, dy = c.x - inner.x, c.y - inner.y
        n = (dx * dx + dy * dy) ** 0.5 or 1.0
        probe = Point(c.x + 0.6 * dx / n, c.y + 0.6 * dy / n)
        if poly.contains(probe):
            probe = Point(c.x - 0.6 * dx / n, c.y - 0.6 * dy / n)
        if not any(p.is_valid and p.contains(probe) for p in others):
            return o["id"]
    return None


def abbreviated_room_types(b: dict) -> list[str]:
    """The rule above on a building (rooms typed in place); returns the warning lines (one per room it looked at)."""
    rooms = b.get("rooms") or []
    lines = []
    for r in rooms:
        if r.get("room_type") not in ("other", "unknown") or len(r.get("polygon") or []) < 3:
            continue
        m = ABBREVIATED_ROOM_RE.match(fold_ascii(str(r.get("label_raw") or r.get("label") or "")).lower())
        if not m or m.group(1) in ("y", "c", "o", "e"):
            continue
        area = _poly_area(r["polygon"])
        flat = [x["id"] for x in rooms if x.get("level_id") == r.get("level_id")
                and x.get("room_type") in FLAT_ROOM_TYPES]
        win = window_to_outside(r, rooms, b.get("openings") or [])
        if flat and win and area >= BEDROOM_MIN_M2:
            r["room_type"] = "bedroom"
            r["inferred"] = True
            r["type_reason"] = (f"'{r.get('label')}': an abbreviation before ODASI the vocabulary does not "
                                f"know, in a flat (kitchen or living room on its floor: {flat[0]}), with the window "
                                f"{win} to the outside and {area:.1f} m2: a bedroom (inferred)")
            lines.append(f"room {r['id']} {r['type_reason']}")
        else:
            why = ("no kitchen or living room on its floor" if not flat else "no window to the outside" if not win
                   else f"{area:.1f} m2, under a bed's room")
            lines.append(f"room {r['id']} '{r.get('label')}': an abbreviation before ODASI the vocabulary does "
                         f"not know; {why}: stays {r.get('room_type')} (listed for review)")
    return lines


# 26 Oct 2026: a room label made only of a generic word ("room") and a number names no use of its own
GENERIC_ROOM_RE = re.compile(r"(oda|room)\s*[-_.]?\s*\d*")


def generic_room_label(label: Optional[str]) -> bool:
    """26 Oct 2026: True when ``label`` is only a generic room word with an optional number (``ODA``, ``Oda 2``,
    ``ODA-01``, ``Room 3``; Turkish letters folded): the room's use must come from what is drawn in it."""
    return bool(label) and bool(GENERIC_ROOM_RE.fullmatch(fold_ascii(str(label)).strip()))


def has_turkish_letters(text: str) -> bool:
    """``ç ğ ı ö ş ü`` (either case) or a dotted capital ``İ`` in the text."""
    return any(ch in _TURKISH_LETTERS for ch in text)


def is_turkish_label(text: str) -> bool:
    """Whether a label is written in Turkish (for casing): Turkish letters, a Turkish word that
    is no keyword (``ODASI``, ``YEMEK``), or a Turkish keyword without any English one
    (``wc`` counts for neither language)."""
    if has_turkish_letters(text):
        return True
    folded = fold_ascii(text)
    if any(re.search(rf"(^|[^a-z]){marker}", folded) for marker in _TURKISH_MARKERS):
        return True
    if re.search(r"(^|[^a-z])ve($|[^a-z])", folded):
        return True                                   # "BANYO VE WC"
    turkish, english = room_keyword_hits(text)
    turkish = [k for k, _ in turkish if k not in _NEUTRAL_KEYWORDS]
    english = [k for k, _ in english if k not in _NEUTRAL_KEYWORDS]
    return bool(turkish) and not english


def plain_title(text: str) -> str:
    """Title case without Turkish rules: ``LIVING ROOM`` -> ``Living Room``, ``BATH+TOILET`` ->
    ``Bath+Toilet``, ``children's room`` -> ``Children's Room``; the word ``WC`` stays upper-case."""
    lowered = text.lower()
    titled = re.sub(r"(?<![^\W_])(?<!['’])[^\W\d_]", lambda m: m.group(0).upper(), lowered)
    return re.sub(r"(?<![^\W_])wc(?![^\W_])", "WC", titled, flags=re.IGNORECASE)


def normalise_room_label(label_raw: str, turkish: Optional[bool] = None) -> tuple[str, str, Optional[float]]:
    """``label_raw`` as read -> (``label``, ``room_type``, ``area_label``).

    ``label`` is the title-case label without the area: Turkish title case
    (``YATAK ODASI`` -> ``Yatak Odası``) for Turkish labels, plain title case
    otherwise (``LIVING ROOM`` -> ``Living Room``); ``WC`` stays upper-case.
    ``turkish`` forces the language (e.g. from the page); None decides by
    ``is_turkish_label``. ``area_label`` is a float in m² or None.
    """
    text, area = parse_area_label(_textfold.despaced(label_raw.strip()))   # 'H A V U Z' -> 'HAVUZ' (4 Nov 2026)
    text = re.sub(r"\s+", " ", text)
    if turkish is None:
        turkish = is_turkish_label(text)
    if fold_ascii(text) == "wc":
        label = "WC"
    elif turkish:
        label = turkish_title(text)
    else:
        label = plain_title(text)
    return label, room_type_for(label), area


def normalise_level_label(title_raw: str) -> Optional[tuple[str, int]]:
    """Level title as drawn -> (normalised label, order) or None if it is not a level.

    ``ZEMİN KAT PLANI`` -> (``Zemin Kat``, 0); ``1. KAT PLANI`` -> (``1. Kat``, 1);
    ``BODRUM KAT PLANI`` -> (``Bodrum Kat``, -1); ``ZEMİN KAT MOBİLYA PLANI`` ->
    (``Zemin Kat``, 0). ``MOBİLYA PLANI`` alone or ``ÖLÇEK 1/100`` -> None.
    English titles (docs/milestone7.md §2.1), title case like the Turkish ones: ``GROUND FLOOR PLAN`` ->
    (``Ground Floor``, 0); ``FIRST FLOOR`` -> (``First Floor``, 1); ``3RD FLOOR`` -> (``3rd Floor``, 3);
    ``BASEMENT`` -> (``Basement``, -1). (An untitled plan page gets the assumed label "Ground floor" instead.)
    """
    folded = fold_ascii(title_raw)
    upper = folded.upper()
    if "BODRUM" in upper:
        return "Bodrum Kat", -1
    if "ZEMIN" in upper:
        return "Zemin Kat", 0
    match = _LEVEL_NUMBER_RE.search(upper)
    if match:
        n = int(match.group(1))
        return f"{n}. Kat", n
    return english_level_label(upper)


_EN_LEVEL_ORDINALS = {"GROUND": 0, "FIRST": 1, "SECOND": 2, "THIRD": 3}
_EN_LEVEL_WORD_RE = re.compile(r"\b(GROUND|FIRST|SECOND|THIRD)\s+FLOOR\b")
_EN_LEVEL_NUMBER_RE = re.compile(r"\b(\d+)\s*(ST|ND|RD|TH)\s+FLOOR\b")
_EN_BASEMENT_RE = re.compile(r"\bBASEMENT\b")


def english_level_label(title_raw: str) -> Optional[tuple[str, int]]:
    """English level title -> (label, order), or None: ``GROUND FLOOR``, ``FIRST/SECOND/THIRD FLOOR``,
    ``<n>(st|nd|rd|th) FLOOR``, ``BASEMENT`` (case-insensitive, docs/milestone7.md §2.1)."""
    upper = fold_ascii(title_raw).upper()
    if _EN_BASEMENT_RE.search(upper):
        return "Basement", -1
    match = _EN_LEVEL_WORD_RE.search(upper)
    if match:
        word = match.group(1)
        return f"{word.capitalize()} Floor", _EN_LEVEL_ORDINALS[word]
    match = _EN_LEVEL_NUMBER_RE.search(upper)
    if match:
        n = int(match.group(1))
        return f"{n}{match.group(2).lower()} Floor", n
    return None


# --------------------------------------------------------------------------
# IDs
# --------------------------------------------------------------------------

def level_id(order: int) -> str:
    """Level ID from the level order: 0 -> ``L0``, 1 -> ``L1``, -1 -> ``L-1``."""
    return f"L{order}"


def element_id(kind: str, lvl_id: Optional[str], number: int) -> str:
    """``element_id("wall", "L0", 1)`` -> ``w_L0_001``; conflicts have no level: ``c_001``."""
    prefix = ID_PREFIX[kind]
    if kind == "conflict":
        return f"{prefix}_{number:03d}"
    if not lvl_id:
        raise ValueError(f"{kind} ids need a level id")
    return f"{prefix}_{lvl_id}_{number:03d}"


def room_id(lvl_id: str, label: str, taken: Optional[set] = None) -> str:
    """``r_<level>_<slug>``; repeats get ``_2``, ``_3`` ... ``taken`` is updated in place."""
    base = f"r_{lvl_id}_{slugify(label)}"
    if taken is None:
        taken = set()
    candidate = base
    n = 2
    while candidate in taken:
        candidate = f"{base}_{n}"
        n += 1
    taken.add(candidate)
    return candidate


class IdCounter:
    """Hands out sequential IDs per (kind, level) and unique room IDs.

    >>> ids = IdCounter()
    >>> ids.next("wall", "L0"), ids.next("wall", "L0"), ids.next("door", "L0")
    ('w_L0_001', 'w_L0_002', 'd_L0_001')
    >>> ids.room("L0", "Kiler"), ids.room("L0", "Kiler")
    ('r_L0_kiler', 'r_L0_kiler_2')
    """

    def __init__(self) -> None:
        self._counts: dict[tuple[str, Optional[str]], int] = {}
        self._rooms: set[str] = set()

    def next(self, kind: str, lvl_id: Optional[str] = None) -> str:
        key = (kind, None if kind == "conflict" else lvl_id)
        self._counts[key] = self._counts.get(key, 0) + 1
        return element_id(kind, lvl_id, self._counts[key])

    def room(self, lvl_id: str, label: str) -> str:
        return room_id(lvl_id, label, self._rooms)


# --------------------------------------------------------------------------
# Schema validation, save, load
# --------------------------------------------------------------------------

_schema_cache: Optional[dict] = None


def load_schema() -> dict:
    """The building JSON schema (cached)."""
    global _schema_cache
    if _schema_cache is None:
        _schema_cache = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return _schema_cache


def validation_errors(building: dict) -> list[str]:
    """All schema violations as readable strings (empty list = valid).

    Note: ``format: date-time`` is not enforced because jsonschema has no
    date-time checker installed here; it stays an annotation.
    """
    validator = jsonschema.Draft202012Validator(load_schema())
    errors = sorted(validator.iter_errors(building), key=lambda e: list(e.absolute_path))
    out = []
    for err in errors:
        path = "/".join(str(p) for p in err.absolute_path) or "<root>"
        out.append(f"{path}: {err.message}")
    return out


def validate(building: dict) -> None:
    """Raise ``jsonschema.ValidationError`` (with all messages joined) if invalid."""
    errors = validation_errors(building)
    if errors:
        raise jsonschema.ValidationError("building JSON is invalid:\n" + "\n".join(errors))


def contract_errors(building: dict, schema_errors: Optional[list] = None) -> list[str]:
    """The record contracts (``wenart.schema.contracts``) the building breaks, without the ones the schema already
    names: the same record (``<list>/<index>``, the head of a schema path ``furniture/3/adjusted_by_ai`` and of a
    contract path ``furniture/3 f_L0_001``) and the same key (the schema path's third part is in the contract's line), so
    a problem is listed once (round P2, 7 Dec 2026)."""
    from wenart.schema import contracts as K

    seen: dict = {}
    for e in (validation_errors(building) if schema_errors is None else schema_errors):
        head = e.split(":", 1)[0].split()
        parts = head[0].split("/") if head else []
        if len(parts) >= 2:
            seen.setdefault("/".join(parts[:2]), set()).add(parts[2] if len(parts) > 2 else "")
    out = []
    for p in K.check_building(building):
        head = p.split(":", 1)[0].split()
        keys = seen.get("/".join(head[0].split("/")[:2])) if head else None
        if keys is not None and any(k in p for k in keys):     # "" (a schema error on the record itself) is in every line
            continue
        out.append(p)
    return out


def save(building: dict, path: str | Path, check: bool = True) -> Path:
    """Write the building JSON (UTF-8, indented, stable key order). Validates first by default: the schema and (round
    P2, 7 Dec 2026) the record contracts a later stage relies on (``wenart/schema/contracts.py``); a stage that writes
    a record in a shape its consumers do not read fails here, naming the record and the key."""
    if check:
        from wenart.schema import contracts as K

        validate(building)
        K.enforce(K.check_building(building), f"{Path(path).name}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(building, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


def load(path: str | Path, check: bool = True) -> dict:
    """Read a building JSON; validates by default."""
    building = json.loads(Path(path).read_text(encoding="utf-8"))
    if check:
        validate(building)
    return building


# 4 Nov 2026 (lesson UL305): the common areas (shared halls ...) live in ``wenart.common_areas`` (Blender imports it)
from wenart.common_areas import COMMON_SUBTYPE, COMMON_ROOM_WORDS, is_common_room  # noqa: E402,F401
