"""Drawn fixed equipment read in the context of its room (27 Nov 2026, audit fix round 5a, rule R18).

What: ``kitchen_context(b)`` runs after the furniture types are inferred and judges each room's kitchen kit as a whole
(28 Nov 2026, round 5a fix-up FIX-1/FIX-2/GENERAL-8): kitchen kit (a counter run, a hob, a kitchen sink, a hood, a
dishwasher) belongs to a kitchen, a kitchen-living room, a living room with a kitchen part or a utility room. A room is
read again only when it is typed bedroom, or labelled a hall or a dressing room by a drawn text (never a face that got
the hall type from its door count, never a role name), carries no kitchen word ('MUTFAK', 'MUTFAĞI', 'MUTF.', 'MTF',
'KITCHEN', 'AÇIK MUTFAK') and holds no kitchen sink, no hob and no kitchen zone a text names: a counter run with a sink
or a hob on it is a kitchen, never a wardrobe. In such a room a piece the reading typed as kitchen kit by its shape or a
vision pass (never by its block or name text) is read again: a run ``WARDROBE_DEPTH_M`` deep along a wall is a wardrobe
(``adjusted_by_ai`` by code merged into any earlier record, ``drawn_*`` kept, an evidence entry, ``type_method``
inferred); any other kitchen piece there is re-typed within the room's types by its drawn size (a console, a shoe
cabinet, a chest; 5a2 FIX2-1), and only one no type of the room fits is not built (``not_built_reason``,
``needs_review`` with its plan crop: FIX-3).
The room's kitchen zone the reading made from those pieces is dropped, or keeps the pieces left (FIX-1: a bedroom never
plans a kitchen run for a counter that became a wardrobe).

Why: real10's bedrooms and halls got kitchen counters and hoods from wardrobe runs drawn 0.6 m deep along a wall.

How: pure on the building JSON; the room's type, its label words, its pieces and the piece's footprint against the
room's outline.
"""
from __future__ import annotations

import copy
import logging
import math
import re
from typing import Optional
from wenart.drawn import keep_drawn

log = logging.getLogger(__name__)

KITCHEN_KIT = ("kitchen_counter", "stove", "sink_kitchen", "hood", "dishwasher", "kitchen_island")
KITCHEN_PROOF = ("sink_kitchen", "stove", "oven", "cooktop")    # a run with one of these is a kitchen (any method)
NOT_KITCHEN_TYPES = ("bedroom",)
LABELLED_TYPES = ("hall",)      # ... and these only when a drawn label names them (never a door count's hall)
STRONG_METHODS = ("block_name", "name_text", "zone_label", "block")
WARDROBE_DEPTH_M = (0.50, 0.70)
WALL_REACH_M = 0.15             # a run's back this close to the room's outline stands on a wall
KITCHEN_WORD_RE = re.compile(r"(?<![a-z])(?:mutfa[kg]\w*|mutf\.?|mtf\.?|kitchen\w*|kuche|cuisine|cocina|"
                             r"camasir\w*|utility|laundry|kiler\w*|pantry)(?![a-z])")
DRESSING_RE = re.compile(r"(?<![a-z])(?:soyunma|giyinme|dressing|walk\s*-?\s*in\s+(?:closet|wardrobe))(?![a-z])")
RULE = "kitchen_context"


def _fold(text) -> str:
    from wenart.textfold import fold_ascii
    return " ".join(fold_ascii(str(text or "")).lower().split())


def not_a_kitchen(room: Optional[dict]) -> Optional[str]:
    """Why the room holds no kitchen kit by its type and words (a bedroom; a hall or a dressing room a drawn label
    names; no kitchen word), or None (pure)."""
    if not room:
        return None
    drawn = "" if room.get("label_role") else str(room.get("label_raw") or "")
    words = _fold(f"{drawn} {'' if room.get('label_role') else room.get('label') or ''}")
    if KITCHEN_WORD_RE.search(words):
        return None
    if drawn and DRESSING_RE.search(words):
        return "a dressing room"
    if room.get("room_type") in NOT_KITCHEN_TYPES:
        return f"a {room.get('room_type')}"
    if room.get("room_type") in LABELLED_TYPES and drawn.strip():
        return f"a {room.get('room_type')} its label names"
    return None


def kitchen_proof(b: dict, room: dict) -> Optional[str]:
    """What in the room says kitchen whatever its type (pure): a kitchen sink or a hob (any method), or a kitchen zone a
    text names (not the one the reading makes from the pieces themselves)."""
    from wenart.ingest.generic import reading as RDG

    for f in b.get("furniture") or []:
        if f.get("room_id") == room.get("id") and f.get("type") in KITCHEN_PROOF and f.get("build") is not False:
            return f"its {f['type'].replace('_', ' ')} {f['id']}"
    for z in room.get("zones") or []:
        if z.get("kind") != "kitchen":
            continue
        rules = {str((e or {}).get("rule") or "") for e in z.get("evidence") or [] if isinstance(e, dict)}
        if rules - {RDG.ZONE_RULE, ""}:
            return f"its kitchen zone {z.get('zone_id')}"
    return None


def _against_wall(piece: dict, room: dict) -> bool:
    from wenart.ingest import completion as CP

    p = CP._poly(room.get("polygon"))
    fp = piece.get("footprint") or {}
    if p is None or not fp.get("center") or not fp.get("size"):
        return False
    w, d = float(fp["size"][0]), float(fp["size"][1])
    r = math.radians(float(fp.get("rotation_deg") or 0.0))
    ux, uy = math.cos(r), math.sin(r)
    cx, cy = float(fp["center"][0]), float(fp["center"][1])
    long_ = (ux, uy) if w >= d else (-uy, ux)
    short = (-long_[1], long_[0])
    half_d = min(w, d) / 2.0
    from shapely.geometry import Point
    ring = p.exterior
    return any(ring.distance(Point(cx + s * short[0] * half_d, cy + s * short[1] * half_d)) <= WALL_REACH_M
               for s in (1, -1))


def _label(f: dict, reason: str, changed: dict, rule: str = RULE) -> None:
    from wenart.furniture import infer as IF

    crop = IF._crop_of(f)
    lab = {"by": "code", "rule": rule, "reason": reason, "changed": changed}
    if crop:
        lab["crop"] = crop
    IF.merge_code_label(f, lab)
    ev = f.setdefault("evidence", [])
    if isinstance(ev, list):
        ev.append({"file": "building.json", "method": "inferred", "confidence": 0.7, "rule": rule, "note": reason})


def kitchen_context(b: dict) -> list[dict]:
    """The kitchen kit out of its context (module docstring), in place; one record per piece changed or not built and
    per kitchen zone dropped."""
    out = []
    by_room: dict = {}
    for f in b.get("furniture") or []:
        if f.get("type") in KITCHEN_KIT and f.get("source") == "from_documents" and f.get("build") is not False:
            by_room.setdefault(f.get("room_id"), []).append(f)
    rooms = {r.get("id"): r for r in b.get("rooms") or []}
    for rid, kit in sorted(by_room.items(), key=lambda x: str(x[0])):
        room = rooms.get(rid)
        why_not = not_a_kitchen(room)
        if why_not is None or kitchen_proof(b, room) is not None:
            continue                              # a kitchen word, a sink or a hob: the run is a kitchen (GENERAL-8)
        gone = set()
        for f in kit:
            if str(f.get("type_method") or "") in STRONG_METHODS:
                continue                          # a block or a name says kitchen: the drawing's word stands
            fp = f.get("footprint") or {}
            size = sorted(float(v) for v in fp.get("size") or [0, 0])
            drawn = f.get("type")
            keep_drawn(f, "type", drawn, fill_silent=True)
            keep_drawn(f, "footprint", copy.deepcopy(fp), fill_silent=True)
            keep_drawn(f, "front_deg", f.get("front_deg"), fill_silent=True)
            keep_drawn(f, "height", f.get("height"), fill_silent=True)
            if drawn == "kitchen_counter" and WARDROBE_DEPTH_M[0] <= size[0] <= WARDROBE_DEPTH_M[1] \
                    and size[1] >= 0.8 and _against_wall(f, room):
                reason = (f"{f['id']}: a {size[1]:.2f} x {size[0]:.2f} m run along a wall of {room['id']} "
                          f"'{room.get('label')}' ({why_not}, no kitchen word, no sink or hob there): a wardrobe, not a "
                          f"kitchen counter (R18)")
                method = f.get("type_method")
                f["type"] = "wardrobe"
                f["type_method"] = "inferred"             # FIX-4: code retyped it (the label names the rule)
                _label(f, reason, {"type": drawn, "type_method": method})
                out.append({"piece": f["id"], "room": room["id"], "type": "wardrobe", "reason": reason})
            else:
                # 28 Nov 2026 (round 5a2, FIX2-1): drawn furniture with a wrong type is re-typed within the room's
                # types by its size (a console, a shoe cabinet, a chest); only what no type of the room fits is left
                # out, for review with its plan crop
                method = f.get("type_method")
                new = retype_in_room(b, room, f)
                if new is not None:
                    reason = (f"{f['id']}: typed {drawn} in {room['id']} '{room.get('label')}' ({why_not}, no kitchen "
                              f"word, no sink or hob there): kitchen kit only in a kitchen; a {new} of the room's types "
                              f"by its drawn size (R18)")
                    f["type"], f["type_method"] = new, "inferred"
                    _label(f, reason, {"type": drawn, "type_method": method})
                    out.append({"piece": f["id"], "room": room["id"], "type": new, "reason": reason})
                else:
                    reason = (f"{f['id']}: typed {drawn} in {room['id']} '{room.get('label')}' ({why_not}, no kitchen "
                              f"word, no sink or hob there): kitchen kit only in a kitchen and no type of the room fits "
                              f"its drawn size; not built, listed for review (R18)")
                    f.update(build=False, not_built_reason=reason)
                    _label(f, reason, {"build": True})
                    from wenart.furniture import infer as IF
                    b.setdefault("needs_review", []).append({"id": f["id"], "reason": reason, "kind": "kitchen_context",
                                                             "crop": IF._crop_of(f)})
                    out.append({"piece": f["id"], "room": room["id"], "type": drawn, "reason": reason,
                                "review": True})
            gone.add(f["id"])
        if gone:
            out += _zone_left(b, room, gone)
    return out


NEVER_RETYPE = KITCHEN_KIT + ("sink", "oven", "fridge", "cooktop", "tall_cabinet")
# 28 Nov 2026 (round 5a3, A6): drawn kitchen kit out of its context is a case or storage piece of the room, never a bed,
# a seat or a lamp, and never an anchor the room has already (CLAUDE.md: never a second anchor piece)
RETYPE_TYPES = ("console_table", "shoe_cabinet", "dresser", "sideboard", "desk", "wardrobe", "bookshelf",
                "display_cabinet", "tv_unit", "nightstand")


def retype_in_room(b: dict, room: dict, f: dict) -> Optional[str]:
    """The case or storage type (``RETYPE_TYPES``) of the room's allowed types (``plausibility.allowed_in``) whose size
    range fits the drawn piece and whose real product lies nearest its size, never an anchor type of the room that a
    built piece there has already; None when none fits (pure)."""
    from wenart.furniture import infer as IF
    from wenart.furniture import plausibility as PL
    from wenart.furniture import schemas

    size = [float(v) for v in (f.get("footprint") or {}).get("size") or [0, 0]]
    try:
        allowed = PL.allowed_in(b, room)
    except (KeyError, TypeError, ValueError) as exc:
        log.warning("retype_in_room: the room rules cannot read %s (%s): no type", room.get("id"), exc)
        return None
    rtype = room.get("room_type") or ""
    anchors = set(schemas.ANCHOR_TYPES.get(rtype, ())) | set(schemas.anchor_types(rtype, room.get("room_subtype")))
    present = {g.get("type") for g in b.get("furniture") or [] if g.get("room_id") == room.get("id")
               and g is not f and g.get("build") is not False}
    fits = [t for t in RETYPE_TYPES if t in allowed and t not in NEVER_RETYPE and t in PL._size_table()
            and PL._fits(t, size) and IF._shape_ok(t, size) and not (t in anchors and t in present)]
    if not fits:
        return None
    return min(fits, key=lambda t: (round(IF._product_distance(t, size), 6), t))


def _zone_left(b: dict, room: dict, gone: set) -> list[dict]:
    """FIX-1: the room's kitchen zones keep only the kitchen pieces left; a zone with none left is dropped (logged)."""
    from wenart.ingest.generic import reading as RDG

    left = {f["id"] for f in b.get("furniture") or [] if f.get("room_id") == room.get("id")
            and f.get("type") in RDG.KITCHEN_ZONE_TYPES and f.get("build") is not False}
    out, zones = [], []
    for z in room.get("zones") or []:
        if z.get("kind") != "kitchen" or not set(z.get("piece_ids") or ()) & gone:
            zones.append(z)
            continue
        ids = [i for i in z.get("piece_ids") or [] if i in left]
        if ids:
            zones.append(dict(z, piece_ids=ids))
            continue
        reason = (f"{room['id']}: its kitchen zone {z.get('zone_id')} held only {', '.join(sorted(gone))}, read again "
                  f"(no kitchen kit left): the zone is dropped (R18)")
        out.append({"zone": z.get("zone_id"), "room": room["id"], "reason": reason, "dropped": copy.deepcopy(z)})
    room["zones"] = zones
    return out


CELL_MAX_M2 = 3.5               # ``topology.CLOSET_M2``: a cell this small is read by its words, then by its fixtures
CELL_MIN_M2 = 0.64              # 5a3 (B1): a shower cell holds at least the smallest shower product (0.80 x 0.80 m)
CELL_RULE = "wet_cell_tray"     # 5a3 (B4): the rule that types a cell's tray (never logged as the kitchen context)
CELL_COVER = 0.5                # an untyped drawn piece covering this share of a cell's floor ...
TRAY_MIN_M = 0.7                # ... at least this both ways, with a drain or a tray's strokes, is the cell's shower
CELL_FIXTURES = {"shower": "bathroom", "bathtub": "bathroom", "shower_tray": "bathroom", "toilet": "wc"}


def _cell_tray(b: dict, room: dict, cell) -> Optional[dict]:
    """WET2-4: the untyped drawn piece that is the cell's shower tray (``wet_cells`` docstring), typed shower in place;
    None when there is none."""
    from wenart.furniture import infer as IF
    from wenart.furniture import placer
    from wenart.furniture import sizes as SZ

    if cell.area < CELL_MIN_M2:
        return None
    for f in b.get("furniture") or []:
        if f.get("room_id") != room.get("id") or not IF.untyped_drawn(f):
            continue
        size = sorted(float(v) for v in (f.get("footprint") or {}).get("size") or [0, 0])
        if size[0] < TRAY_MIN_M:
            continue
        try:
            poly = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        if poly.intersection(cell).area < CELL_COVER * cell.area:
            continue
        # 5a3 (B1): the piece's own signs or a tray-sized sub-outline's, a drain or a quadrant (a fall line alone is no
        # tray), never with a shaft's cross; a terminator circle is no drain (``symbols.fixture_signs``)
        own = dict(f.get("drawn_signs") or {})
        signs = own if IF.tray_signs(own, strong=False) else {}
        for part in f.get("drawn_parts") or []:
            ps = part.get("signs") or {}
            if min(float(v) for v in part.get("size") or [0, 0]) >= TRAY_MIN_M and IF.tray_signs(ps, strong=False):
                signs = dict(signs, **ps)
        if not signs or own.get("cross") or any((part.get("signs") or {}).get("cross")
                                                for part in f.get("drawn_parts") or []):
            continue
        drawn = [float(v) for v in f["footprint"]["size"]]
        reason = (f"{f['id']}: an untyped {drawn[0]:.2f} x {drawn[1]:.2f} m piece covering the cell {room['id']} "
                  f"({cell.area:.2f} m²) with a shower tray's strokes ({', '.join(sorted(signs))}): the cell's shower "
                  f"(R21: the drawing before a word; inferred)")
        f.update(type="shower", type_method="inferred", inferred=True, inferred_reason=reason, build=True)
        f.pop("not_built_reason", None)
        keep_drawn(f, "type", "unknown", fill_silent=True)
        if not IF._part_fits("shower", IF._footprint_part(f)) or not SZ.fits("shower", drawn, 0.05):
            got = IF.product_inside("shower", drawn)
            if got:
                keep_drawn(f, "footprint", copy.deepcopy(f["footprint"]), fill_silent=True)
                f["footprint"] = dict(f["footprint"], size=[round(float(got[1][0]), 4), round(float(got[1][1]), 4)])
                reason += (f"; the drawn size is outside the shower's ranges: the nearest real product inside it, "
                           f"{got[1][0]:.2f} x {got[1][1]:.2f} m, drawn_footprint kept")
        _label(f, reason, {"type": "unknown", "build": False}, rule=CELL_RULE)
        return f
    return None


def _placeholder(b: dict, room: dict, before_label) -> str:
    """5a3 (B9): the reader's placeholder for the cell: its own when it is one, the label it had when that was the
    reader's placeholder, else the drawing's language ('Oda' for a Turkish drawing, 'Room' otherwise)."""
    from wenart import building as B
    from wenart.ingest import rooms as RMS

    readers = (RMS.UNLABELLED_LABEL, "Room")
    if room.get("label_placeholder") in readers:
        return room["label_placeholder"]
    if before_label in readers:
        return before_label
    turkish = any(B.is_turkish_label(str(r.get("label_raw") or "")) for r in b.get("rooms") or [] if r.get("label_raw"))
    return RMS.UNLABELLED_LABEL if turkish else "Room"


def wet_cells(b: dict) -> list[dict]:
    """28 Nov 2026 (round 5a fix-up, WET-1): a small cell no text names (no ``label_raw``) that the reader typed by its
    size or its words as storage, technical or other, holding a drawn shower or bath (a bathroom) or toilet (a WC) after
    the furniture is read, is that wet cell (``adjusted_by_ai`` by code, its role name 'Duş' / 'WC' with ``label_role``):
    real15's shower cell with its tray and 'E.ŞOFBEN' is a shower cell, a boiler closet with nothing drawn stays
    technical. In place; one record per room.

    28 Nov 2026 (round 5a2 decision, WET2-4: drawn vector evidence beats a word): an untyped drawn piece that covers
    most of the cell (``CELL_COVER``), at least ``TRAY_MIN_M`` both ways, with a drain circle or a tray's strokes drawn in
    it (``drawn_signs``, ``drain``, a sub-outline's signs) is the cell's shower (typed shower, inferred, built, its
    evidence; a size outside the shower's ranges takes the nearest real product inside it, ``drawn_footprint`` kept);
    the cell is then a shower room, the heater word a note of it (real15's 1.5 x 1.5 m cell with 'E.ŞOFBEN' and its
    1.46 x 1.27 m tray)."""
    from wenart.ingest import completion as CP

    out = []
    for room in b.get("rooms") or []:
        if room.get("label_raw") or str(room.get("room_type") or "") not in ("storage", "technical", "other", "unknown"):
            continue
        p = CP._poly(room.get("polygon"))
        if p is None or p.area > CELL_MAX_M2:
            continue
        tray = _cell_tray(b, room, p)
        held = [f for f in b.get("furniture") or [] if f.get("room_id") == room.get("id")
                and f.get("build") is not False and f.get("source") == "from_documents" and f.get("type") in CELL_FIXTURES]
        if not held:
            continue
        rtype = "bathroom" if any(CELL_FIXTURES[f["type"]] == "bathroom" for f in held) else "wc"
        before = {"room_type": room.get("room_type"), "label": room.get("label")}
        if tray is not None and before["label"]:
            room.setdefault("notes", []).append(f"the word read in it, its role name before: '{before['label']}' "
                                                f"(a heater or a drain beside the shower)")
        why = (f"{room['id']} ({p.area:.2f} m², no text names it) holds the drawn "
               f"{', '.join(sorted({f['type'] for f in held}))} {', '.join(f['id'] for f in held[:3])}: a "
               f"{'shower cell' if rtype == 'bathroom' else 'WC'} (R21)")
        room["room_type"] = rtype
        room["label"] = "Duş" if rtype == "bathroom" else "WC"
        room["label_role"] = True
        room["label_placeholder"] = _placeholder(b, room, before["label"])   # ROOMS2-2 / B9: never a role name
        room["adjusted_by_ai"] = {"by": "code", "rule": "wet_cell_fixtures", "reason": why, "changed": before}
        out.append({"room": room["id"], "room_type": rtype, "reason": why})
    return out
