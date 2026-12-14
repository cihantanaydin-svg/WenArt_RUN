"""Names of the rooms no text names (27 Nov 2026, audit fix round 5a, rule R28).

What: ``name_faces(b)`` runs at the end of the reading: a room the drawing gives no label (``label_raw`` empty, its name
the reader's placeholder 'Oda' / 'Room') takes

1. the label of the labelled room of the same kind (a hall, or its own type) it opens onto without a door (a doorless
   gap, ``type`` opening or a virtual separator, between them: real06's L1 corridor is part of HOL), else
2. a role name from its type (``ROLE_NAMES``: Hol, Koridor, Giriş, Merdiven, Depo ...), never the bare 'Oda' that
   collides with real ODA rooms (real06's bedroom became r_L1_oda_2 beside an unlabelled 'Oda' corridor).

The new name is ``label_inferred`` (method ``open_neighbour`` or ``role``) and ``label_role: true``; ``label_raw`` stays
empty (no text names it) and ``label_placeholder`` keeps the reader's name ('Oda'), so every check that asks whether a
room is labelled sees it unlabelled as before: every consumer reads ``label_of`` (empty for a role name: Argus's
plan-vs-model and ledger, the critic's and the architect's facts; 28 Nov 2026, ROOMS-2), the reading score and the
furniture program read the placeholder as before (``reader_label``: no silent change of the score or of what is
furnished, ROOMS-4). Only a hall-like face (a hall, a corridor, an entry, an unknown face) takes its open neighbour's
label (ROOMS-1). A room whose label names a dressing room ('SOYUNMA ODASI', 'GİYİNME BÖL.', 'dressing', 'walk-in
closet') keeps its name and gets ``room_use: dressing`` with ``dressing_of``: the bedroom it opens into (never
storage); the furniture program furnishes it as a dressing room (ROOMS-5).

Why: names feed the cameras, the room programs and the reports; two 'Oda' rooms beside a real ODA confused all three.

How: pure on the building JSON; no AI.
"""
from __future__ import annotations

import math
import re
from typing import Optional

from shapely.geometry import Point

ROLE_NAMES = {
    "tr": {"hall": "Hol", "corridor": "Koridor", "porch": "Giriş", "stair": "Merdiven", "storage": "Depo",
           "shaft": "Şaft", "wc": "WC", "bathroom": "Banyo", "kitchen": "Mutfak", "balcony": "Balkon", "terrace": "Teras", "void": "Boşluk",
           "garage": "Garaj", "technical": "Teknik Hacim", "living": "Oturma Odası", "bedroom": "Yatak Odası",
           "dining": "Yemek Alanı", "prayer": "Mescit", "shop": "Dükkan", "other": "Alan", "unknown": "Alan"},
    "en": {"hall": "Hall", "corridor": "Corridor", "porch": "Porch", "stair": "Stair", "storage": "Storage",
           "shaft": "Shaft", "wc": "WC", "bathroom": "Bathroom", "kitchen": "Kitchen", "balcony": "Balcony", "terrace": "Terrace", "void": "Void",
           "garage": "Garage", "technical": "Technical room", "living": "Living room", "bedroom": "Bedroom",
           "dining": "Dining area", "prayer": "Prayer room", "shop": "Shop", "other": "Space", "unknown": "Space"},
}
# Round R5 (cause 4d): further words of a role the drawing uses (data, one table for the whole pipeline): an entrance is also written 'Bina
# Girişi', 'Entrance'; a canopy and a duct are roles of things that are no room. A role's own name (``ROLE_NAMES``) stays the first word list.
ROLE_WORDS = {
    "tr": {"porch": ["Girişi", "Giriş Kapısı", "Bina Girişi"], "canopy": ["Saçak", "Saçağı", "Sundurma"], "duct": ["Baca", "Bacası"]},
    "en": {"porch": ["Entrance", "Entry", "Main Entrance"], "canopy": ["Canopy", "Awning", "Porch Roof"], "duct": ["Duct", "Flue", "Chimney"]},
}
# Round S10 (14 Dec 2026, review B1): the words of a shop, of the door of a building or a unit, and the missing words of a flue, a canopy and a hall, in
# the same table (every language here, none in the code that asks, ``names_role``); a role's own name (``ROLE_NAMES``) stays the first word list. A
# Turkish noun takes its endings, so the table lists the forms a drawing writes (``Dükkanı``, ``Mağazası``).
_S10_WORDS = {
    "tr": {"shop": ["Dükkanı", "Dükkanlar", "Mağaza", "Mağazası", "Mağazalar", "İşyeri", "İşyerleri", "Ticari", "Ticari Alan", "Ticarethane"],
           "entrance": ["Giriş", "Girişi", "Bina Girişi", "Giriş Kapısı", "Çıkış", "Çıkışı", "Kaçış", "Kaçışı", "Yangın Çıkışı", "Kapısı"],
           "hall": ["Holü", "Antre", "Antresi", "Lobi"],
           "annex": ["Eklenti", "Eklentisi", "Ek Bina", "Ek Binası", "Çay Ocağı", "Ofis", "Ofisi", "Büro", "Bürosu"]},
    "en": {"shop": ["Retail", "Retail Unit", "Commercial Unit", "Commercial Space", "Showroom", "Boutique", "Store Front", "Shopfront"],
           "entrance": ["Entrance", "Main Entrance", "Entry", "Exit", "Escape", "Fire Exit", "Door"], "hall": ["Lobby", "Foyer", "Vestibule"],
           "annex": ["Annex", "Annexe", "Extension", "Office", "Back Office", "Tea Kitchen", "Tea Room", "Staff Room"]},
    "de": {"shop": ["Laden", "Ladenlokal", "Geschäft", "Verkaufsraum"], "entrance": ["Eingang", "Ausgang", "Notausgang"], "hall": ["Flur", "Diele", "Halle"],
           "annex": ["Anbau", "Nebenraum", "Büro", "Teeküche"],
           "duct": ["Schornstein", "Abluft"], "canopy": ["Vordach", "Markise"]},
    "fr": {"shop": ["Magasin", "Boutique", "Local Commercial", "Commerce"], "entrance": ["Entrée", "Sortie"], "hall": ["Hall", "Couloir"],
           "annex": ["Annexe", "Bureau", "Arrière-boutique"],
           "duct": ["Conduit", "Cheminée"], "canopy": ["Auvent", "Marquise"]},
    "es": {"shop": ["Tienda", "Local Comercial", "Comercio"], "entrance": ["Entrada", "Salida"], "hall": ["Vestíbulo", "Recibidor", "Pasillo"],
           "annex": ["Anexo", "Oficina", "Trastienda"],
           "duct": ["Chimenea", "Conducto"], "canopy": ["Marquesina", "Toldo"]},
    "it": {"shop": ["Negozio", "Locale Commerciale", "Bottega"], "entrance": ["Ingresso", "Uscita"], "hall": ["Atrio", "Corridoio"],
           "annex": ["Annesso", "Ufficio", "Retrobottega"],
           "duct": ["Canna Fumaria", "Comignolo"], "canopy": ["Tettoia", "Pensilina"]},
    "nl": {"entrance": ["Ingang", "Uitgang"], "shop": ["Winkel"], "annex": ["Bijgebouw", "Kantoor", "Theekeuken"]},
}
for _lang_key, _table in _S10_WORDS.items():
    for _role_key, _words in _table.items():
        ROLE_WORDS.setdefault(_lang_key, {}).setdefault(_role_key, []).extend(_words)
# a label that names one of these roles is not the role on the left, whatever else it says ('Giriş Saçağı' is a canopy, no entrance; 'Entrance Hall',
# 'Giriş Holü' are halls; 'Dükkan Girişi' is the shop's door, no shop; 'Dükkan Eklentisi', 'Shop Office' belong to a shop and are no sales floor: annex)
ROLE_EXCLUDES = {"porch": ("canopy",), "entrance": ("canopy", "hall"), "shop": ("entrance", "annex")}
PLACEHOLDERS = ("oda", "room")
CORRIDOR_ASPECT = 3.0           # a hall face this many times longer than wide is a corridor
# 28 Nov 2026 (ROOMS-5): 'walk-in' names a dressing room only with closet / wardrobe or alone ('WALK-IN SHOWER',
# 'WALK-IN PANTRY' do not); 'vestiyer' is an entrance's coat closet, no dressing room
DRESSING_RE = re.compile(r"(?<![a-z])(?:soyunma|giyinme|giyinme\s+bol\w*|dressing|walk\s*-?\s*in"
                         r"(?!\s*-?\s*(?:shower|pantry|bath|dus|kiler|cooler|freezer|fridge)))(?![a-z])")
OPEN_LINK_M = 0.35              # a doorless gap this close to two rooms' outlines joins them
OPEN_JOIN_TYPES = ("hall",)     # an unnamed face takes the label of an open neighbour of these types (or of its own)
HALL_LIKE = ("hall", "corridor", "entry", "unknown", "")    # ... when it is one of these itself (ROOMS-1)


def names_role(text, role: str) -> bool:
    """True when ``text`` carries the name the ``ROLE_NAMES`` table gives ``role`` in ANY language of the table (every word of that
    name is a word of the text, folded): the one place a room's kind is read from its words (round R4, review B3: an entrance label
    is the table's porch role, no word of a language in the code that asks)."""
    words = set(re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", _fold(text).replace("-", " ")).split())     # 'dukkan2' is 'dukkan 2'
    if not words or any(_has_role(words, other) for other in ROLE_EXCLUDES.get(role, ())):
        return False
    return _has_role(words, role)


def _has_role(words: set, role: str) -> bool:
    """Every word of one of the role's names (``ROLE_NAMES``, ``ROLE_WORDS``, any language) is a word of ``words`` (folded)."""
    names = [n[role] for n in ROLE_NAMES.values() if role in n] + [w for table in ROLE_WORDS.values() for w in table.get(role, [])]
    return any(set(_fold(n).replace("-", " ").split()) <= words for n in names)


def _fold(text) -> str:
    from wenart import building as B
    return " ".join(B.fold_ascii(str(text or "")).lower().split())


def _poly(room: dict):
    from wenart.ingest import completion as CP
    return CP._poly(room.get("polygon"))


def unnamed(room: dict) -> bool:
    """No text names the room: no ``label_raw``, its name the placeholder (or none), no label inferred elsewhere."""
    if room.get("label_raw") or room.get("label_inferred"):
        return False
    return _fold(room.get("label")) in PLACEHOLDERS + ("",)


def _lang(room: dict) -> str:
    return "en" if _fold(room.get("label")) == "room" else "tr"


def _links(b: dict, room: dict, rooms: list) -> list:
    """The rooms ``room`` opens onto through a doorless gap (``type`` opening or virtual), nearest first."""
    p = _poly(room)
    if p is None:
        return []
    out = []
    for o in b.get("openings") or []:
        if o.get("level_id") != room.get("level_id") or not o.get("center"):
            continue
        if not (o.get("virtual") or o.get("type") == "opening"):
            continue
        c = Point(o["center"][:2])
        if p.exterior.distance(c) > OPEN_LINK_M:
            continue
        for r in rooms:
            if r is room:
                continue
            q = _poly(r)
            if q is not None and q.exterior.distance(c) <= OPEN_LINK_M:
                out.append((q.exterior.distance(c), r))
    return [r for _d, r in sorted(out, key=lambda x: x[0])]


def _aspect(room: dict) -> float:
    p = _poly(room)
    if p is None or p.area <= 0:
        return 1.0
    mrr = p.minimum_rotated_rectangle
    xs = list(mrr.exterior.coords)
    a, c = math.dist(xs[0], xs[1]), math.dist(xs[1], xs[2])
    return max(a, c) / max(min(a, c), 1e-6)


def name_faces(b: dict) -> list[dict]:
    """The names of the unnamed rooms and the dressing rooms (module docstring), in place; one record per change."""
    out: list[dict] = []
    by_level: dict = {}
    for r in b.get("rooms") or []:
        by_level.setdefault(r.get("level_id"), []).append(r)
    for lid, rooms in sorted(by_level.items(), key=lambda kv: str(kv[0])):
        for r in rooms:
            if not unnamed(r):
                continue
            lang = _lang(r)
            placeholder = str(r.get("label") or "")
            # the open neighbour's label when it is the same kind of space (a corridor that is part of the HOL), never
            # a room of another use beside an open hall (a hall holding the stair beside the drawing room)
            named = [x for x in _links(b, r, rooms) if x.get("label_raw") and not unnamed(x)
                     and (x.get("room_type") in OPEN_JOIN_TYPES or x.get("room_type") == r.get("room_type"))] \
                if str(r.get("room_type") or "") in HALL_LIKE else []
            if named:
                src = named[0]
                r["label"] = src.get("label")
                r["label_inferred"] = {"method": "open_neighbour", "of": src["id"],
                                       "reason": f"no text names it; it opens onto {src['id']} "
                                                 f"'{src.get('label')}' without a door: part of that room (R28)"}
            else:
                rtype = str(r.get("room_type") or "unknown")
                if rtype == "hall" and _aspect(r) >= CORRIDOR_ASPECT:
                    rtype = "corridor"
                name = ROLE_NAMES[lang].get(rtype, ROLE_NAMES[lang]["unknown"])
                r["label"] = name
                r["label_inferred"] = {"method": "role", "role": rtype,
                                       "reason": f"no text names it: the role name of a {rtype} (never the "
                                                 f"placeholder 'Oda', R28)"}
            r["label_role"] = True
            r["label_placeholder"] = placeholder
            out.append({"room": r["id"], "level_id": lid, "label": r["label"],
                        "method": r["label_inferred"]["method"]})
        for r in rooms:
            f = _fold(f"{r.get('label_raw') or ''} {r.get('label') or ''}")
            if not DRESSING_RE.search(f) or r.get("room_use") == "dressing":
                continue
            r["room_use"] = "dressing"
            bed = next((x for x in _door_links(b, r, rooms) if x.get("room_type") == "bedroom"), None)
            if bed is not None:
                r["dressing_of"] = bed["id"]
            out.append({"room": r["id"], "level_id": lid, "room_use": "dressing",
                        "dressing_of": bed["id"] if bed else None})
    return out


def _door_links(b: dict, room: dict, rooms: list) -> list:
    """The rooms ``room`` opens onto through a door or a doorless gap."""
    p = _poly(room)
    if p is None:
        return []
    out = []
    for o in b.get("openings") or []:
        if o.get("level_id") != room.get("level_id") or not o.get("center") or o.get("type") == "window":
            continue
        c = Point(o["center"][:2])
        if p.exterior.distance(c) > OPEN_LINK_M:
            continue
        for r in rooms:
            q = _poly(r)
            if r is not room and q is not None and q.exterior.distance(c) <= OPEN_LINK_M:
                out.append(r)
    return out


def label_of(room: Optional[dict]) -> str:
    """The room's label as a check reads it: empty for a role name (``label_role``; no text names the room)."""
    if not room or room.get("label_role"):
        return ""
    return str(room.get("label") or room.get("label_raw") or "")


def reader_label(room: Optional[dict]) -> str:
    """The label the reader gave the room before R28's role names (its placeholder 'Oda' for a role-named room): what
    the reading score and the furniture program read, as before the round (ROOMS-2, ROOMS-4)."""
    if not room:
        return ""
    if room.get("label_role"):
        return str(room.get("label_placeholder") or "")
    return str(room.get("label") or room.get("label_raw") or "")
