"""A labelled floor area is a room, never an empty basement; a run of glazing bays on the street front is a shopfront (round S10, 14 Dec 2026).

The user, 14 Dec 2026: "the problem is ... the wrong geometry". Real13's level L-1 ("1.BODRUM (-0.50 KOTU) KAT PLANI") is a shop floor at street
level: the drawing writes ``DÜKKAN 127.00 m²`` over the whole floor, draws a chamfered south front of five glazed bays and the entrance "9. NOLU DÜKKAN
GİRİŞİ". The reading built only the core (shaft, stair, hall); the 127 m2 shop was no room at all and the render showed a blank stone base with two
doors where the drawing has a shop arcade.

Cause (measured on the stored reading and the pre-flight's building): the rule reader leaves the thin glazing lines of the front (layer KAPI-GOR, 0.05 m
apart) as notation, so when it makes the rooms no closed face holds the label ("a room label outside the walls read as the building"); the reasoning
reader's walls on those lines come after the rooms were made, and nothing made the rooms again. With those walls the face exists (131 m2 against the
text's 127 m2). Two more places lacked the word: ``dükkan`` was no room word (type ``other``, no use), and a wall built on a glazing line stayed a solid
wall.

Rules (one function each; thresholds in the ``complete:`` block of ``wenart/defaults.yaml`` and ``wenart.blender.complete.BUILTIN``; switch
``s10_label_room`` in ``rule_guards.RULES``):

1. ``mark_uses``: a room whose label names a shop or commercial unit (``textfold.is_shop_label``: the one word table) is ``room_use: shop`` (room type
   ``other``: the schema has no shop type, the reader's ``agent_build.SCHEMA_ROOM_TYPE`` says the same).
2. ``complete_labels``: a room label that has an area text (or none, then the type's range) and lies in no room of its level, in the closed face of the
   level's walls (``agent_build.room_face``: the walls, their gap snap, the drawn lines of the level's decision records as cuts), is a room of that
   face: typed by the label (``building.room_type_for``; a shop is ``other`` + ``room_use: shop``), ``inferred``, evidence = the label's text and the
   rule, the face checked against the drawn area (``label_room_face_tol``: a face further off is refused with the reason; ``label_room_text_tol`` is the
   self-check's own tolerance: a built face further off than that is listed as not matching its text). A face that holds another room's name is left
   to the reasoning reader (two names in one face is no room), a face over a room is cut to what is free (``label_room_overlap_max``), a label outside
   every closed face is no room. An entrance, a flue, a canopy and an outdoor label are no rooms.
Every change is a record of ``building["completions"]`` (kind ``label_room``, contract ``schema.contracts.check_completion``), the
thing it makes carries ``inferred: true`` and its evidence, and ``building["level_inference"]["label_rooms"]`` lists the labels it left out and why.
Pure Python and shapely; no AI. The reading's own self-check (``reading_check.label_no_room_findings``) lists every labelled area that has no room.
"""
from __future__ import annotations

import math
import re
from typing import Optional

RULE_ROOM = "s10_label_room"

# a label that ends on an entrance or exit word names a door ('9. NOLU DÜKKAN GİRİŞİ', 'BİNA GİRİŞİ'); 'GİRİŞ HOLÜ' is a hall
ENTRANCE_END_RE = re.compile(r"(?:giris|girisi|entrance|entry|eingang|entree|ingresso|entrada|ingang|cikis|cikisi|kacis|kacisi|exit|escape|ausgang|"
                             r"sortie|uscita|salida)$")
# a flue, a duct and a canopy are parts of the building, no rooms (``room_names.ROLE_WORDS``)
PART_WORD_RE = re.compile(r"(?<![a-z])(?:baca|bacasi|sacak|sacagi|sundurma|duct|flue|chimney|canopy|awning|kamin)(?![a-z])")


def _p() -> dict:
    from wenart.blender import complete as C

    return C.params()


def label_fields(block) -> dict:
    """What a room-label record carries of its block (``generic.labels.LabelBlock``) beyond its name and place: the area text (``area_m2``,
    ``area_text``) and the label's own evidence (file, entity, layer); ``{}`` for a record without a block."""
    if block is None:
        return {}
    out: dict = {}
    area = getattr(block, "area_m2", None)
    if area:
        out["area_m2"] = round(float(area), 3)
        if getattr(block, "area_text", None):
            out["area_text"] = str(block.area_text)
    ev = []
    for e in (getattr(block, "evidence", None) or [])[:4]:
        if isinstance(e, dict):
            ev.append({k: e[k] for k in ("file", "page", "layer", "entity", "method", "confidence", "region_id") if k in e})
    if ev:
        out["evidence"] = ev
    return out


def is_room_label(text: str) -> bool:
    """Whether a drawn text names a room (not an entrance, a flue, a canopy, an outdoor space, an area or a number alone)."""
    from wenart import building as B
    from wenart.reading_agent import verify as V

    name = V.room_name_of(text)
    if name is None:
        return False
    folded = " ".join(B.fold_ascii(str(name[0])).split())
    if ENTRANCE_END_RE.search(folded) or PART_WORD_RE.search(folded):
        return False
    if B.room_type_for(str(name[0])) in ("balcony", "terrace", "porch", "stair", "shaft", "void"):
        return False                      # the open air is the site's, a stair or a shaft is the core's (they have rooms of their own)
    try:
        from wenart.ingest.generic import labels as LB

        if LB.room_type_for(str(name[0]))[1]:
            return False                  # named only by exterior words (a parking, a garden)
    except Exception:  # noqa: BLE001 - the label table is an extra guard
        pass
    return True


def mark_uses(building: dict) -> list:
    """Rule 1 (module docstring): ``room_use: shop`` on every room whose label names a shop and that has no use yet; returns the ids marked."""
    from wenart import textfold as TF
    from wenart.ingest import rule_guards as RG

    if RG.switched_off(RULE_ROOM, building):
        return []
    made = []
    for r in building.get("rooms") or []:
        if r.get("room_use") or r.get("room_type") not in ("other", "unknown", None, ""):
            continue
        if TF.is_shop_label(r.get("label_raw") or r.get("label") or ""):
            r["room_use"] = "shop"
            made.append(r["id"])
    return made


def _level(building: dict, lid: str) -> dict:
    return next((x for x in building.get("levels") or [] if x.get("id") == lid), None) or {}


def labels_of(building: dict, lid: str) -> list:
    """``[{"text", "at", "area_m2"?, "evidence"?}]``: the room labels of level ``lid`` the reading placed in no closed face (``reading_places`` of kind
    ``unplaced_label`` and ``label_outside``), once each, building metres. A record from before round S10 carries no area text: the one in the label's
    own text (``SALON 18.00 m2``), when there is one."""
    from wenart.reading_agent import verify as V

    lv = _level(building, lid)
    rows = [r for r in lv.get("reading_places") or [] if r.get("kind") == "unplaced_label"] + list(lv.get("label_outside") or [])
    out: list = []
    for r in rows:
        at, text = r.get("at"), r.get("text")
        if not text or not isinstance(at, (list, tuple)) or len(at) < 2:
            continue
        if any(o["text"] == str(text) and math.hypot(o["at"][0] - float(at[0]), o["at"][1] - float(at[1])) < 1.5 for o in out):
            continue
        rec = {"text": str(text), "at": [float(at[0]), float(at[1])]}
        for k in ("area_m2", "area_text", "evidence"):
            if r.get(k):
                rec[k] = r[k]
        if not rec.get("area_m2"):
            named = V.room_name_of(text)
            if named and named[1]:
                rec["area_m2"] = float(named[1])
        out.append(rec)
    return out


def _covered(building: dict, lid: str, at) -> Optional[str]:
    from shapely.geometry import Point, Polygon

    for r in building.get("rooms") or []:
        if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3:
            g = Polygon(r["polygon"])
            if g.is_valid and g.contains(Point(at[0], at[1])):
                return r.get("id")
    return None


def _range(label: dict, shop: bool, cp: dict, room_type: str) -> tuple:
    """``(lo, hi)`` m2 the face of a label must fall in: round the drawn area text when there is one, else the type's range."""
    lo_all, hi_all = float(cp["label_room_min_m2"]), float(cp["label_room_max_m2"])
    area = label.get("area_m2")
    if area:
        tol = float(cp["label_room_face_tol"])
        return max(lo_all, area * (1.0 - tol)), min(hi_all, area * (1.0 + tol))
    if shop:
        lo, hi = cp["label_room_shop_m2"]
    else:
        from wenart.ingest.generic import labels as LB

        rng = LB.AREA_RANGES.get(room_type)
        lo, hi = (rng[0], rng[1]) if rng else cp["label_room_no_area_m2"]
    return max(lo_all, float(lo)), min(hi_all, float(hi))


def _files(building: dict) -> str:
    docs = building.get("documents") or []
    return str(docs[0].get("file")) if docs and isinstance(docs[0], dict) and docs[0].get("file") else "the drawing"


def complete_labels(building: dict, decisions=None, warn=None) -> list:
    """Rule 2 (module docstring): the rooms of the labels that lie in no room; returns the records appended to ``building["completions"]``."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union

    from wenart import building as B
    from wenart import textfold as TF
    from wenart.blender import complete as C
    from wenart.ingest import agent_build as AB
    from wenart.ingest import rule_guards as RG

    if RG.switched_off(RULE_ROOM, building):
        return []
    cp = _p()
    p = AB._p()
    made: list = []
    left: list = []
    for lv in building.get("levels") or []:
        lid = lv.get("id")
        labels = [x for x in labels_of(building, lid) if is_room_label(x["text"])]
        drawn = AB.drawn_wall_lines((decisions or {}).get(lid))
        for lab in labels:
            if _covered(building, lid, lab["at"]):
                continue                                              # a room covers it now (the reading's own, or an earlier label's face)
            shop = TF.is_shop_label(lab["text"])
            rtype = "other" if shop else B.room_type_for(lab["text"], lab.get("area_m2"))
            lo, hi = _range(lab, shop, cp, rtype)
            info: dict = {}
            ring, area, why = AB.room_face(building, lid, lab["at"], lo, hi, p, drawn, info=info)
            if ring is None:
                left.append({"level_id": lid, "text": lab["text"], "at": lab["at"], "why": why})
                continue
            face = Polygon(ring).buffer(0)
            existing = [Polygon(r["polygon"]).buffer(0) for r in building.get("rooms") or []
                        if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3]
            taken = unary_union(existing) if existing else None
            if taken is not None and not taken.is_empty:
                over = face.intersection(taken).area
                if over > float(cp["label_room_overlap_max"]) * face.area:
                    left.append({"level_id": lid, "text": lab["text"], "at": lab["at"],
                                 "why": f"the face of {area:.1f} m2 lies {over / face.area:.0%} over the rooms of {lid}: not built"})
                    continue
                if over > 1e-6:
                    rest = face.difference(taken)
                    parts = [g for g in getattr(rest, "geoms", [rest]) if g.geom_type == "Polygon" and not g.is_empty]
                    hold = [g for g in parts if g.contains(Point(*lab["at"]))] or sorted(parts, key=lambda g: -g.area)[:1]
                    if not hold:
                        continue
                    if not hold[0].interiors:                       # a room standing free inside the face would leave a hole, which a room polygon cannot hold: it stays an overlap
                        face = hold[0]
                        area = round(face.area, 3)
            others = []
            for x in labels_of(building, lid):
                if x is lab or not face.contains(Point(*x["at"])) or not is_room_label(x["text"]):
                    continue
                if TF.fold_ascii(x["text"]) != TF.fold_ascii(lab["text"]):
                    others.append(x["text"])
            if others:
                left.append({"level_id": lid, "text": lab["text"], "at": lab["at"],
                             "why": f"the face of {area:.1f} m2 holds other names too ({', '.join(others[:3])}): left to a room_add"})
                continue
            ring2 = [[round(x, 4), round(y, 4)] for x, y in list(face.exterior.coords)[:-1]]
            text_area = lab.get("area_m2")
            share = abs(area - text_area) / text_area if text_area else None
            n = sum(1 for r in building.get("rooms") or [] if str(r.get("id", "")).startswith(f"r_{lid}_l")) + 1
            label, _t, area_label = B.normalise_room_label(lab["text"])
            reason = (f"the label {lab['text']!r} at ({lab['at'][0]:.2f}, {lab['at'][1]:.2f}) m lies in no room of {lid}; the closed face of the walls round it is "
                      f"{area:.1f} m2" + (f" against the {text_area:.1f} m2 the drawing writes with it ({share:.0%} off)" if text_area else " (no area text is drawn with it)")
                      + AB.face_evidence(info))
            ev_label = [{**e, "method": e.get("method") or "vector", "confidence": float(e.get("confidence") or 1.0), "text": lab["text"],
                         "rule": "room label text"} for e in lab.get("evidence") or [] if isinstance(e, dict) and e.get("file")]
            if not ev_label:
                ev_label = [{"file": _files(building), "page": None, "method": "vector", "confidence": 0.9, "text": lab["text"], "rule": "room label text"}]
            room = {"id": f"r_{lid}_l{n}", "level_id": lid, "label": label or lab["text"].title(), "label_raw": lab["text"], "room_type": rtype,
                    "polygon": ring2, "area_computed": round(area, 3), "area_label": area_label or text_area, "status": "unverified", "inferred": True,
                    "evidence": ev_label + [C.evidence(RULE_ROOM, reason)],
                    "has_documented_furniture": False, "style_override": None,
                    "adjusted_by_ai": {"by": "code", "rule": RULE_ROOM, "reason": reason, "changed": {"added": [None, f"r_{lid}_l{n}"]}}}
            if shop:
                room["room_use"] = "shop"
            if share is not None:
                room["area_check"] = {"text_m2": round(text_area, 3), "face_m2": round(area, 3), "share": round(share, 4),
                                      "within_text_tol": share <= float(cp["label_room_text_tol"]) or abs(area - text_area) <= float(cp["label_room_text_tol_m2"])}
            building.setdefault("rooms", []).append(room)
            rec = C.record(building, RULE_ROOM, "label_room", lid, [room["id"]], reason,
                           measured={"label": lab["text"], "face_m2": round(area, 3), "text_m2": text_area, "room_type": rtype,
                                     "room_use": room.get("room_use")}, by="code")
            made.append(rec)
            if warn:
                warn(f"completion {RULE_ROOM}: {room['id']} ({room['label']}) {area:.1f} m2 on {lid}: {reason}")
    if left:
        li = building.setdefault("level_inference", {})
        li["label_rooms"] = {"rule": RULE_ROOM, "left_out": left, "built": [r["items"][0] for r in made]}
    return made


def run(building: dict, warn=None, decisions=None) -> dict:
    """The rules in order (module docstring); returns ``{"marked": [...], "rooms": [records], "shopfronts": [records]}``. A rule that cannot run is a warning."""
    out = {"marked": [], "rooms": [], "shopfronts": []}
    for key, fn in (("marked", lambda: mark_uses(building)), ("rooms", lambda: complete_labels(building, decisions, warn)),
                    ("marked_after", lambda: mark_uses(building))):
        try:
            res = fn()
            if key == "marked_after":
                out["marked"] += res
            else:
                out[key] = res
        except Exception as exc:  # noqa: BLE001 - a completion that cannot run never stops the reading
            if warn:
                warn(f"label rooms ({key}) could not run: {type(exc).__name__}: {str(exc)[:160]}")
    return out
