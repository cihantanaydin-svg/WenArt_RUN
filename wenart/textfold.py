"""Text folding without dependencies (29 Oct 2026): ``fold_ascii`` here, so code that runs inside Blender's own Python
(no jsonschema: ``wenart.building`` imports it at the top) folds room labels too (``door_states``, ``wardrobe_fronts``).
``wenart.building.fold_ascii`` is this function. 8 Dec 2026 (round F1 review, R19: one check for voids): ``is_void_label``
and the words it reads live here too (``wenart.building`` re-exports them), so ``wenart.blender.complete.slabs`` asks the
same question as the slab plan and the sheets reader."""
from __future__ import annotations

import re
import unicodedata

TR_ASCII = str.maketrans({
    "ç": "c", "Ç": "C", "ğ": "g", "Ğ": "G", "ı": "i", "İ": "I", "ö": "o", "Ö": "O",
    "ş": "s", "Ş": "S", "ü": "u", "Ü": "U", "²": "2",
})


# 4 Nov 2026 (real07, user: "where is the havuz (pool) ?", "there should have been 2 villas right?"): the drawing writes
# its labels letter-spaced ('H A V U Z', '12.00 Y O L'); three or more single letters a space apart are one word
_SPACED = re.compile(r"(?<!\S)(?:[^\W\d_] ){2,}[^\W\d_](?!\S)")


def despaced(text: str) -> str:
    """``text`` with its letter-spaced words joined (``'H A V U Z'`` -> ``'HAVUZ'``, ``'12.00 Y O L'`` ->
    ``'12.00 YOL'``); any other text as it is."""
    return _SPACED.sub(lambda m: m.group(0).replace(" ", ""), text) if " " in text else text


def fold_ascii(text: str) -> str:
    """Turkish letters -> ASCII look-alikes, other accents stripped, lower-case; letter-spaced words joined
    (``despaced``)."""
    folded = despaced(text).translate(TR_ASCII)
    folded = unicodedata.normalize("NFKD", folded)
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return folded.lower()


# 13 Dec 2026 (looks round L3, review pass 3, S1: a street text with a house number is an address, never a street beside
# the plot): the words that introduce a number on fold_ascii text (Turkish, German, English), one table for the street
# reader (``sheets.storeys.side_texts``) and the flat-type words of ``generic.labels``
NUMBER_WORDS = ("no", "nr", "numara", "number")
_HOUSE_NUMBER = re.compile(r"(?<![^\W\d_])(?:" + "|".join(NUMBER_WORDS) + r")(?![^\W\d_])[\s:.\-/#]*\d")


def has_house_number(text: str) -> bool:
    """Whether ``text`` carries a number word with a number after it (``CAD.NO:101``, ``No: 22/78``): an address."""
    return bool(_HOUSE_NUMBER.search(fold_ascii(str(text))))


def slugify(text: str) -> str:
    """ASCII slug for IDs: ``Yatak Odası`` -> ``yatak_odasi``. Empty input -> ``room`` (27 Nov 2026, audit O1: here, so
    ``wenart.levels.outdoor``, which the architect's actions call inside Blender, needs no jsonschema;
    ``wenart.building.slugify`` is this function)."""
    folded = fold_ascii(text)
    slug = re.sub(r"[^a-z0-9]+", "_", folded).strip("_")
    return slug or "room"


# --- one check for a void label (moved from wenart.building, 8 Dec 2026: the F1 slab completion runs in Blender too)
LIFT_KEYWORDS = {"asansor", "lift", "elevator"}
# 3 Nov 2026 (real09, user: "each duplex flat has its inner stair and a 'galeri' void over the floor below"): a room
# whose label means a void over the floor below (a gallery space, double height) has no floor of its own: its outline
# is an opening in its level's floor slab (``sheets.to_building``: kind ``void``, source ``drawn``) with guards on its
# free edges; it is typed ``shaft`` (never furnished). Turkish words at the start of a word, the others whole words.
VOID_WORDS_TURKISH = ("galeri", "bosluk", "boslug")
VOID_WORDS = ("void", "open to below", "double height", "luftraum", "vide", "vacio", "doble altura", "vuoto",
              "doppia altezza")


# 13 Dec 2026 (structure round S1): the words that name a block of a project of several blocks in a title text (``A BLOK``,
# ``BLOCK B``, ``BAU 2``); upper case on ``fold_ascii`` text. ``wenart.sheets.blocks`` builds its title pattern from them.
BLOCK_TITLE_WORDS = ("BLOK", "BLOCK", "BLOC", "BLOCCO", "BAU", "BUILDING", "BINA", "HAUS", "BATIMENT", "GEBAUDE", "TORRE",
                     "TOWER", "KULE", "TURM")


# 13 Dec 2026 (structure round S1, review pass 4): the words that name a storey in a title text (``KAT 1-2``, ``FLOOR 3``): a number
# after one is a storey number or range, never a block's tag; upper case on ``fold_ascii`` text.
STOREY_TITLE_WORDS = ("KAT", "KATI", "FLOOR", "LEVEL", "STOREY", "STOREYS", "STORY", "STORIES", "GESCHOSS", "ETAGE", "NIVEAU",
                      "PIANO", "NIVEL", "PISO", "PLANTA")


# 13 Dec 2026 (structure round S1, review pass 2): the words that join the tags of a title that names several blocks
# (``A VE B BLOK``); upper case on ``fold_ascii`` text. The punctuation joins (``-``, ``+``, ``/``, ``&``, ``,``) are in
# ``wenart.sheets.blocks``.
TAG_CONJUNCTION_WORDS = ("VE", "AND", "UND", "ET")


def english_keyword_re(keyword: str) -> "re.Pattern":
    """Whole-word pattern for an English keyword on ``fold_ascii`` text (see ``wenart.building._ENGLISH_ROOM_KEYWORDS``)."""
    words = [re.escape(w) for w in keyword.split()]
    body = r"[\s\-_]*".join(words)
    return re.compile(rf"(?<![a-z]){body}(?:s|es)?(?![a-z])")


def is_void_label(label) -> bool:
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


# --- 14 Dec 2026 (round S10; real13's 'D\U+00DCKKAN 127.00m\U+00B2' stood as written in the self-check's drawing panel): the
# escapes of the CAD text formats, decoded once, here, before any word lookup (``wenart.cad_text`` applies it to a document)
_UNICODE_ESCAPE = re.compile(r"\\U\+([0-9A-Fa-f]{4})")
_PERCENT_CODE = re.compile(r"%%(?:([cCdDpP%])|(\d{3})|([uUoOkK]))")
_PERCENT_SYMBOL = {"c": "\u00d8", "d": "\u00b0", "p": "\u00b1", "%": "%"}   # %%c Ø, %%d °, %%p ±, %%% %


def decode_cad_text(text):
    """``text`` with the AutoCAD / DXF escapes decoded: ``\\U+XXXX`` (the unicode escape of an R2000 file: ``D\\U+00DCKKAN`` is
    ``DÜKKAN``), ``%%c`` Ø, ``%%d`` °, ``%%p`` ±, ``%%%`` %, ``%%nnn`` (the character of that decimal code), and ``%%u`` ``%%o`` ``%%k``
    (underline, overline, strike-through switches) taken out. Text with no escape is returned as it is (same object); a non-string
    too. The MTEXT formatting codes (``\\P``, ``\\f..;``, braces) are left to ``plain_text`` of the reader; the multi-byte ``\\M+``
    escape names a code page and is left as written (no code page is known here)."""
    if not isinstance(text, str) or ("\\U+" not in text and "%%" not in text):
        return text
    out = _UNICODE_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), text)

    def percent(m):
        if m.group(1):
            return _PERCENT_SYMBOL[m.group(1).lower()]
        if m.group(2):
            return chr(int(m.group(2)))
        return ""

    return _PERCENT_CODE.sub(percent, out)


# --- 14 Dec 2026 (round S10; real13's 'DÜKKAN 127.00 m2' was no room type): the words of a commercial unit, one table for the
# readers (``wenart.ingest.label_rooms``, ``wenart.building.room_use_for``). Turkish words at the start of a word, the others as whole
# words or whole phrases on ``fold_ascii`` text. An entrance word beside it ('9. NOLU DÜKKAN GİRİŞİ') names the door of the unit, not the unit.
SHOP_WORDS_TURKISH = ("dukkan", "magaza", "isyeri", "ticari", "ticarethane")
SHOP_WORDS = ("shop", "retail", "retail unit", "commercial unit", "commercial space", "showroom", "boutique", "ladenlokal", "laden",
              "geschaft", "verkaufsraum", "magasin", "commerce", "local commercial", "negozio", "tienda", "local comercial")
ENTRANCE_WORDS_TURKISH = ("giris", "kapi", "cikis")
ENTRANCE_WORDS = ("entrance", "entry", "eingang", "entree", "ingresso", "entrada", "door")
_SHOP_RE = re.compile(r"(?<![^\W\d_])(?:(?:" + "|".join(SHOP_WORDS_TURKISH) + r")[^\W\d_]*|(?:"
                      + "|".join(sorted((re.escape(w).replace(r"\ ", r"[\s\-_]+") for w in SHOP_WORDS), key=len, reverse=True)) + r"))(?![^\W\d_])")
_ENTRANCE_RE = re.compile(r"(?<![^\W\d_])(?:(?:" + "|".join(ENTRANCE_WORDS_TURKISH) + r")[^\W\d_]*|(?:" + "|".join(ENTRANCE_WORDS) + r"))(?![^\W\d_])")


def is_shop_label(text: str) -> bool:
    """Whether a room label names a shop or commercial unit (``SHOP_WORDS_TURKISH``, ``SHOP_WORDS``) and no entrance to one
    (``DÜKKAN`` and ``Ladenlokal 40 m2`` are shops; ``9. NOLU DÜKKAN GİRİŞİ`` and ``SHOP ENTRANCE`` are doors)."""
    folded = fold_ascii(decode_cad_text(str(text or "")))
    return bool(_SHOP_RE.search(folded)) and not _ENTRANCE_RE.search(folded)
