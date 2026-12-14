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

Rules (one function each; thresholds in the ``complete:`` block of ``wenart/defaults.yaml`` and ``wenart.blender.complete.BUILTIN``; switches
``s10_label_room`` and ``s10_shopfront`` in ``rule_guards.RULES``):

1. ``mark_uses``: a drawn room whose label names a shop or commercial unit (``is_shop_label``: the shop role of ``room_names.ROLE_WORDS``, read through
   ``room_names.names_role``; a label that types to another room type, 'DÜKKAN WC', 'MAĞAZA DEPOSU', keeps it) and that has no use is ``room_use: shop``
   (room type ``other``: the schema has no shop type, the reader's ``agent_build.SCHEMA_ROOM_TYPE`` says the same). The change is logged: an evidence
   entry, ``adjusted_by_ai`` (by code, with the reason), a warning line and a row of ``level_inference.label_rooms.marked``.
2. ``complete_labels``: a room label that lies in no room of its level (with an area text, the face must match it; without one, the type's range
   decides: a closed face of a plausible size for a room of that type is enough, real14's two ``MUTFAK`` rooms are built so), in the closed face of the
   level's walls (``agent_build.room_face``: the walls, their gap snap, the drawn lines of the level's decision records as cuts), is a room of that
   face: typed by the label (``building.room_type_for``; a shop is ``other`` + ``room_use: shop``), ``inferred``, evidence = the label's text and the
   rule, the face checked against the drawn area (the reader's ``room_area_text_tol``: a face further off is refused with the reason; the self-check's own
   ``reading_check.AREA_TOL_SHARE`` / ``AREA_TOL_M2``: a built face further off than that is listed as not matching its text). A face that holds another room's name is left
   to the reasoning reader (two names in one face is no room), a face over a room is cut to what is free (``label_room_overlap_max``), a label outside
   every closed face is no room. An entrance, a flue, a canopy and an outdoor label are no rooms.
3. ``shopfronts``: on the street storey (``levels.model.ground_level``), a wall built thin (``shopfront_wall_max_m``) on a line of a door or window frame
   layer, with no opening in it, on the outside of a shop (a room of ``room_use: shop`` on one side, none on the other: a living room with a glazing run
   keeps the reader's ordinary windows), in a run of at least ``shopfront_bays_min`` such walls
   end to end (or ``shopfront_run_min_m`` long), is a glazing bay: one fixed, full-height window the width of the line less the frame
   (``type_raw: shopfront``, sill ``shopfront_sill_m``, height up to the ceiling less ``shopfront_head_m``), ``inferred``. A bay that already has an
   opening (the reasoning reader's glazed wall, a door) is left as it is.

Every change is a record of ``building["completions"]`` (kinds ``label_room`` and ``shopfront``, contract ``schema.contracts.check_completion``), the
thing it makes carries ``inferred: true`` and its evidence, and ``building["level_inference"]["label_rooms"]`` lists the labels it left out and why.
Pure Python and shapely; no AI. The reading's own self-check (``reading_check.label_no_room_findings``) lists every labelled area that has no room.
"""
from __future__ import annotations

import math
import re
from typing import Optional

RULE_ROOM = "s10_label_room"
RULE_FRONT = "s10_shopfront"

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


def _names(text, role: str) -> bool:
    """Whether ``text`` names ``role`` of the one role table (``room_names.ROLE_WORDS``, every language, read by ``room_names.names_role``)."""
    from wenart.ingest import room_names as RN

    return RN.names_role(text, role)


def is_part_label(text: str) -> bool:
    """Whether a drawn text names a door of the building or a part of it (an entrance, an exit, a flue, a duct, a canopy): no room and no space of one."""
    return any(_names(text, role) for role in ("entrance", "duct", "canopy"))


def is_shop_label(text: str) -> bool:
    """Whether a room label names a shop or commercial unit: the table's shop role, no door of one (``9. NOLU DÜKKAN GİRİŞİ``, ``SHOP ENTRANCE``), and a
    label that types to nothing else (``DÜKKAN WC`` is a WC, ``MAĞAZA DEPOSU`` and ``SHOP STORAGE`` a storage, ``7 NOLU DÜKKAN AİT DEPO`` a storage)."""
    from wenart import building as B
    from wenart import textfold as TF

    text = TF.decode_cad_text(str(text or ""))
    return _names(text, "shop") and not is_part_label(text) and B.room_type_for(text) in ("other", "unknown", None, "")


def is_room_label(text: str) -> bool:
    """Whether a drawn text names a room (not an entrance, a flue, a canopy, an outdoor space, an area or a number alone)."""
    from wenart import building as B
    from wenart.reading_agent import verify as V

    name = V.room_name_of(text)
    if name is None:
        return False
    if is_part_label(str(name[0])):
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


def mark_uses(building: dict, warn=None) -> list:
    """Rule 1 (module docstring): ``room_use: shop`` on every drawn room whose label names a shop and that has no use yet; returns the ids marked.
    A use is never changed silently: the room gets an evidence entry (the label's text, file, entity), ``adjusted_by_ai`` (by code, with the reason),
    a warning line and a row in ``level_inference.label_rooms.marked``."""
    from wenart.blender import complete as C
    from wenart.ingest import rule_guards as RG

    if not RG.active("s10_label_room", building):     # the key by its name: test_rule_guards lists the asked keys
        return []
    made = []
    for r in building.get("rooms") or []:
        if r.get("room_use") or r.get("room_type") not in ("other", "unknown", None, ""):
            continue
        label = r.get("label_raw") or r.get("label") or ""
        if not is_shop_label(label):
            continue
        reason = (f"the label {label!r} names a shop (the shop role of the room-name table) and the room has no use: room_use shop "
                  f"(the schema has no shop room type, so the type stays {r.get('room_type') or 'other'})")
        r["room_use"] = "shop"
        src = next((e for e in r.get("evidence") or [] if isinstance(e, dict) and e.get("file")), None)
        ev = {"file": (src or {}).get("file") or _files(building), "page": (src or {}).get("page"), "method": "inferred", "confidence": 0.9,
              "text": str(label), "rule": "room label text"}
        for k in ("layer", "entity"):
            if src and src.get(k):
                ev[k] = src[k]
        r.setdefault("evidence", []).extend([ev, C.evidence(RULE_ROOM, reason)])
        change = {"room_use": [None, "shop"]}
        if isinstance(r.get("adjusted_by_ai"), dict):
            r["adjusted_by_ai"].setdefault("changed", {}).update(change)
            r["adjusted_by_ai"]["reason"] = f"{r['adjusted_by_ai'].get('reason') or ''}; {reason}".lstrip("; ")
        else:
            r["adjusted_by_ai"] = {"by": "code", "rule": RULE_ROOM, "reason": reason, "changed": change}
        li = building.setdefault("level_inference", {}).setdefault("label_rooms", {"rule": RULE_ROOM})
        li.setdefault("marked", []).append({"room_id": r["id"], "level_id": r.get("level_id"), "label": str(label), "room_use": "shop"})
        if warn:
            warn(f"{RULE_ROOM}: {r['id']} ({label}) is a shop: {reason}")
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


def _range(label: dict, shop: bool, cp: dict, room_type: str, p: dict) -> tuple:
    """``(lo, hi)`` m2 the face of a label must fall in: round the drawn area text when there is one (the reader's ``room_area_text_tol``, ``p``),
    else the type's range (a shop's is the reader's ``room_shop_m2``)."""
    lo_all, hi_all = float(cp["label_room_min_m2"]), float(cp["label_room_max_m2"])
    area = label.get("area_m2")
    if area:
        tol = float(p["room_area_text_tol"])
        return max(lo_all, area * (1.0 - tol)), min(hi_all, area * (1.0 + tol))
    if shop:
        lo, hi = p["room_shop_m2"]
    else:
        from wenart.ingest.generic import labels as LB

        rng = LB.AREA_RANGES.get(room_type)
        lo, hi = (rng[0], rng[1]) if rng else cp["label_room_no_area_m2"]
    return max(lo_all, float(lo)), min(hi_all, float(hi))


def _files(building: dict) -> str:
    docs = building.get("documents") or []
    return str(docs[0].get("file")) if docs and isinstance(docs[0], dict) and docs[0].get("file") else "the drawing"


def _room_id(building: dict, lid: str, label: str) -> str:
    """``r_<level>_<slug of the label>`` as the readers name their rooms (``r_L0_dukkan``), ``_2``, ``_3`` ... on a clash."""
    from wenart import textfold as TF

    base = f"r_{lid}_{TF.slugify(label)}"
    taken = {r.get("id") for r in building.get("rooms") or []}
    rid, n = base, 1
    while rid in taken:
        n += 1
        rid = f"{base}_{n}"
    return rid


def complete_labels(building: dict, decisions=None, warn=None) -> list:
    """Rule 2 (module docstring): the rooms of the labels that lie in no room; returns the records appended to ``building["completions"]``."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union

    from wenart import building as B
    from wenart import reading_check as RC
    from wenart import textfold as TF
    from wenart.blender import complete as C
    from wenart.ingest import agent_build as AB
    from wenart.ingest import rule_guards as RG

    if not RG.active("s10_label_room", building):     # the key by its name: test_rule_guards lists the asked keys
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
            shop = is_shop_label(lab["text"])
            rtype = "other" if shop else B.room_type_for(lab["text"], lab.get("area_m2"))
            lo, hi = _range(lab, shop, cp, rtype, p)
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
            label, _t, area_label = B.normalise_room_label(lab["text"])
            rid = _room_id(building, lid, label or lab["text"])
            reason = (f"the label {lab['text']!r} at ({lab['at'][0]:.2f}, {lab['at'][1]:.2f}) m lies in no room of {lid}; the closed face of the walls round it is "
                      f"{area:.1f} m2" + (f" against the {text_area:.1f} m2 the drawing writes with it ({share:.0%} off)" if text_area else " (no area text is drawn with it)")
                      + AB.face_evidence(info))
            ev_label = [{**e, "method": e.get("method") or "vector", "confidence": float(e.get("confidence") or 1.0), "text": lab["text"],
                         "rule": "room label text"} for e in lab.get("evidence") or [] if isinstance(e, dict) and e.get("file")]
            if not ev_label:
                ev_label = [{"file": _files(building), "page": None, "method": "vector", "confidence": 0.9, "text": lab["text"], "rule": "room label text"}]
            room = {"id": rid, "level_id": lid, "label": label or lab["text"].title(), "label_raw": lab["text"], "room_type": rtype,
                    "polygon": ring2, "area_computed": round(area, 3), "area_label": area_label or text_area, "status": "unverified", "inferred": True,
                    "evidence": ev_label + [C.evidence(RULE_ROOM, reason)],
                    "has_documented_furniture": False, "style_override": None,
                    "adjusted_by_ai": {"by": "code", "rule": RULE_ROOM, "reason": reason, "changed": {"added": [None, rid]}}}
            if shop:
                room["room_use"] = "shop"
            if share is not None:
                room["area_check"] = {"text_m2": round(text_area, 3), "face_m2": round(area, 3), "share": round(share, 4),
                                      "within_text_tol": abs(area - text_area) <= max(RC.AREA_TOL_SHARE * text_area, RC.AREA_TOL_M2)}
            building.setdefault("rooms", []).append(room)
            rec = C.record(building, RULE_ROOM, "label_room", lid, [room["id"]], reason,
                           measured={"label": lab["text"], "face_m2": round(area, 3), "text_m2": text_area, "room_type": rtype,
                                     "room_use": room.get("room_use")}, by="code")
            made.append(rec)
            if warn:
                warn(f"completion {RULE_ROOM}: {room['id']} ({room['label']}) {area:.1f} m2 on {lid}: {reason}")
    if left or made:
        li = building.setdefault("level_inference", {}).setdefault("label_rooms", {"rule": RULE_ROOM})
        li.update({"left_out": left, "built": [r["items"][0] for r in made]})
    return made


# ------------------------------------------------------------------------------------------------------------------ the shopfront
def _is_shop_room(room: dict) -> bool:
    """A room of ``room_use: shop``, or one whose label names a shop (the shop role of the room-name table)."""
    return room.get("room_use") == "shop" or is_shop_label(room.get("label_raw") or room.get("label") or "")


def _frame_wall(w: dict, cp: dict) -> bool:
    """Whether wall ``w`` is a glazing line built as a wall: thin, and built on a line of a door or window frame layer (its evidence)."""
    from wenart.ingest import agent_build as AB

    if not w.get("start") or not w.get("end"):
        return False
    if float(w.get("thickness") or 0.0) > float(cp["shopfront_wall_max_m"]) + 1e-9:
        return False
    return any(isinstance(e, dict) and (e.get("frame_unpaired") or AB.is_frame_layer(e.get("layer"))) for e in w.get("evidence") or [])


def _runs(walls: list, join: float) -> list:
    """The groups of ``walls`` that meet end to end (ends within ``join``), as lists of walls."""
    ends = [(tuple(w["start"][:2]), tuple(w["end"][:2])) for w in walls]
    parent = list(range(len(walls)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(walls)):
        for j in range(i + 1, len(walls)):
            if any(math.dist(a, b) <= join for a in ends[i] for b in ends[j]):
                parent[find(i)] = find(j)
    groups: dict = {}
    for i, w in enumerate(walls):
        groups.setdefault(find(i), []).append(w)
    return list(groups.values())


def shopfronts(building: dict, warn=None) -> list:
    """Rule 3 (module docstring): the glazing bays of the street storey's outer front; returns the records appended to ``building["completions"]``."""
    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import unary_union

    from wenart.blender import complete as C
    from wenart.ingest import rule_guards as RG
    from wenart.levels import model as LM

    if not RG.active("s10_shopfront", building):     # the key by its name: test_rule_guards lists the asked keys
        return []
    cp = _p()
    g = LM.ground_level(building)
    if not g:
        return []
    lid = g["id"]
    walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid]
    carrying = {o.get("wall_id") for o in building.get("openings") or [] if o.get("level_id") == lid}
    room_rows = [r for r in building.get("rooms") or [] if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3]
    rooms = [Polygon(r["polygon"]).buffer(0) for r in room_rows]
    shops = [g for g, r in zip(rooms, room_rows) if _is_shop_room(r)]
    if not walls or not shops:
        return []                                                      # no shop behind a glazing run: the reader's own glazing rules stay
    solid = unary_union(rooms + [LineString([tuple(w["start"][:2]), tuple(w["end"][:2])]).buffer(float(w.get("thickness") or 0.2) / 2.0) for w in walls])
    filled = unary_union([Polygon(x.exterior) for x in getattr(solid, "geoms", [solid]) if x.geom_type == "Polygon"])
    probe = float(cp["shopfront_probe_m"])

    def side(w, sign):
        (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
        ln = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
        mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        return Point(mx + sign * nx * probe, my + sign * ny * probe)

    cands = []
    for w in walls:
        if not _frame_wall(w, cp):
            continue
        ln = math.dist(w["start"][:2], w["end"][:2])
        if ln < float(cp["shopfront_bay_min_m"]):
            continue
        a, b = side(w, 1), side(w, -1)
        in_a, in_b = any(r.contains(a) for r in rooms), any(r.contains(b) for r in rooms)
        if in_a == in_b:
            continue                                                   # a room on both sides (a partition) or on none
        if not any(r.contains(a if in_a else b) for r in shops):
            continue                                                   # the room behind the glazing is no shop (a salon keeps its windows)
        out_pt = b if in_a else a
        if filled.contains(out_pt):
            continue                                                   # the other side is inside the building's outline: not the street front
        cands.append(w)
    made: list = []
    ceil = float(g.get("ceiling_height") or 2.8)
    for run in _runs(cands, float(cp["shopfront_join_m"])):
        total = sum(math.dist(w["start"][:2], w["end"][:2]) for w in run)
        if len(run) < int(cp["shopfront_bays_min"]) and total < float(cp["shopfront_run_min_m"]):
            continue
        ids = []
        for w in sorted(run, key=lambda x: x["id"]):
            if w["id"] in carrying:
                continue                                                   # a bay with an opening already (a door, a glazed wall of the reader) stays as drawn
            (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
            ln = math.hypot(x1 - x0, y1 - y0)
            width = round(ln - 2 * float(cp["shopfront_margin_m"]), 3)
            n = sum(1 for o in building.get("openings") or [] if str(o.get("id", "")).startswith(f"o_{lid}_s")) + 1
            height = round(min(float(cp["shopfront_height_max_m"]), ceil - float(cp["shopfront_head_m"])), 3)
            reason = (f"{w['id']} ({ln:.2f} m, {float(w.get('thickness') or 0):.2f} m thick) is built on a line of a door or window frame layer on the outer front of "
                      f"{lid}, the street storey, in a run of {len(run)} such line(s) ({total:.1f} m): a glazing bay of a shopfront, one fixed pane {width:.2f} x {height:.2f} m "
                      f"from the floor (inferred; the drawing draws the glazing as a line)")
            o = {"id": f"o_{lid}_s{n}", "type": "window", "type_raw": "shopfront", "level_id": lid, "wall_id": w["id"],
                 "center": [round((x0 + x1) / 2.0, 4), round((y0 + y1) / 2.0, 4)], "width": width, "height": height,
                 "sill_height": float(cp["shopfront_sill_m"]), "assumed": ["height", "sill_height"], "operation": "fixed", "operation_source": "assumed",
                 "swing_side": None, "status": "unverified", "inferred": True, "shopfront": True,
                 "evidence": list(w.get("evidence") or [])[:1] + [C.evidence(RULE_FRONT, reason, entity=w["id"])],
                 "adjusted_by_ai": {"by": "code", "rule": RULE_FRONT, "reason": reason, "changed": {"added": [None, f"o_{lid}_s{n}"]}}}
            building.setdefault("openings", []).append(o)
            ids.append(o["id"])
        if not ids:
            continue
        reason = f"{len(ids)} glazing bay(s) on the outer front of {lid} ({total:.1f} m of frame-layer lines end to end): a shopfront"
        made.append(C.record(building, RULE_FRONT, "shopfront", lid, ids, reason, measured={"bays": len(ids), "run_m": round(total, 2)}, by="code"))
        if warn:
            warn(f"completion {RULE_FRONT}: {reason}")
    return made


def run(building: dict, warn=None, decisions=None) -> dict:
    """The three rules in order (module docstring); returns ``{"marked": [...], "rooms": [records], "shopfronts": [records]}``. A rule that cannot run is a warning."""
    out = {"marked": [], "rooms": [], "shopfronts": []}
    for key, fn in (("marked", lambda: mark_uses(building, warn)), ("rooms", lambda: complete_labels(building, decisions, warn)),
                    ("shopfronts", lambda: shopfronts(building, warn))):
        try:
            out[key] = fn()
        except Exception as exc:  # noqa: BLE001 - a completion that cannot run never stops the reading
            if warn:
                warn(f"label rooms ({key}) could not run: {type(exc).__name__}: {str(exc)[:160]}")
    return out
