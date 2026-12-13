"""Round S6 (reader round R11, cause 1): the reader's accepted ``hull_wall`` completion at a level is APPLIED, never only recorded.

The reader says "close the hull of this level along the drawn lines" (``completion`` ``hull_wall`` with a level as its target). Until round S6 the pipeline
recorded that and did nothing (``verify.recorded_only``), so a storey whose walls the reader had built along a frame stayed open at the corners (a
blind wall, a balcony in front of nothing, a room whose label lies "outside the walls"). The rule, one function for both sides (``measure``; ``verify`` measures
it on the dry reading, ``apply`` runs it on the finished one, so the same reading gives the same verdict in the next round):

1. The gaps of the level's outer hull that the build's own hull closer (``wenart.blender.complete.hulls``, the F1 rule with all its guards: an
   opening symbol, a column, an open-air room, a wall that crosses, a room it would cut, a facade already behind it) allows to close, with
   the walls a decision made counting as outer walls, not as columns by length and not as recess walls (``made_ok``: the reader built them as the
   building's edge), and with the places of the room labels that lie in no closed face counting as the room behind the line (``anchors``,
   ``hull_label_m``). Free diagonals are never built.
2. Each gap is closed by walls on the drawn lines (an L corner or a line), ``inferred``, with the proposal as evidence (``made_by``, the model, the round,
   the reason); a drawn wall is never moved or deleted. The walls the closures join are marked ``exterior``.
3. Every room label that lies in no closed face and whose closed face (``agent_build.room_face``, the gap snap included) now exists becomes a room of that
   face (``agent_build.add_room``), when the face holds that label's words only (two different names in one face is no room: it is left to a
   ``room_add``), lies in the room area range, overlaps no room. Nothing else is built.

Everything it does is in the outcome (``changed``: walls, rooms, what was left open and why).
"""
from __future__ import annotations

from typing import Optional

from wenart.ingest import agent_build as AB
from wenart.ingest import agent_reading as AR


def labels_of(building: dict, lid: str) -> list:
    """``[{"text", "at"}]``: the room labels of level ``lid`` that lie in no closed face (``reading_places``, kind ``unplaced_label``), building metres."""
    lv = next((x for x in building.get("levels") or [] if x.get("id") == lid), None) or {}
    out = []
    for r in lv.get("reading_places") or []:
        at = r.get("at")
        if r.get("kind") == "unplaced_label" and r.get("text") and isinstance(at, (list, tuple)) and len(at) >= 2:
            out.append({"text": str(r["text"]), "at": [float(at[0]), float(at[1])]})
    return out


def _covered(building: dict, lid: str, at) -> Optional[str]:
    from shapely.geometry import Point, Polygon

    for r in building.get("rooms") or []:
        if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3:
            g = Polygon(r["polygon"])
            if g.is_valid and g.contains(Point(at[0], at[1])):
                return r.get("id")
    return None


def _words(text) -> frozenset:
    from wenart.reading_agent import verify as V

    return frozenset(V._label_words(text))


def measure(building: dict, lid: str, p: dict, cp: Optional[dict] = None) -> dict:
    """What the hull completion of level ``lid`` would do on this reading (nothing is changed): ``{"level", "gaps": [closable gaps of ``hulls.gaps``],
    "rejected": [{"wall_a", "wall_b", "reason"}], "labels": [{"text", "at"}]}``."""
    from wenart.blender import complete as C
    from wenart.blender.complete import hulls as HU

    cp = cp or C.params()
    labels = labels_of(building, lid)
    rej: list = []
    rows = HU.gaps(building, cp, rej, [lid], True, {lid: [x["at"] for x in labels]})
    return {"level": lid, "gaps": rows, "rejected": [x for x in rej if x["level_id"] == lid
                                                       and x.get("kind") != "column"][:12], "labels": labels}


def _faces(building: dict, lid: str, labels: list, p: dict, decisions) -> tuple:
    """``(rooms, left)``: the rooms the labels of ``labels`` get from the faces of the walls now (``[{"label", "at", "ring", "area", "face"}]``) and the
    labels left out with why (``[{"text", "why"}]``)."""
    from shapely.geometry import Point, Polygon

    from wenart.reading_agent import verify as V

    lo, hi = float(p["room_small_m2"][0]), float(p["room_large_m2"][1])
    drawn = AB.drawn_wall_lines((decisions or {}).get(lid))
    out, left = [], []
    for lab in labels:
        if V.room_name_of(lab["text"]) is None:
            left.append({"text": lab["text"], "why": "no room name"})
            continue
        room = _covered(building, lid, lab["at"])
        if room:
            left.append({"text": lab["text"], "why": f"{room} holds it already"})
            continue
        info: dict = {}
        ring, area, why = AB.room_face(building, lid, lab["at"], lo, hi, p, drawn, info=info)
        if ring is None:
            left.append({"text": lab["text"], "why": why})
            continue
        g = Polygon(ring)
        same = _words(lab["text"])
        other = [x["text"] for x in labels if x is not lab and g.contains(Point(*x["at"])) and _words(x["text"]) != same]
        if other:
            left.append({"text": lab["text"], "why": f"the face of {area:.1f} m2 holds other names too ({', '.join(other[:3])}): left to a room_add"})
            continue
        out.append({"label": lab["text"], "at": lab["at"], "ring": ring, "area": area, "face": info})
    return out, left


def apply_hull(building: dict, dec: dict, p: dict, decisions=None) -> dict:
    """``completion`` ``hull_wall`` at a level, applied (module docstring); returns the outcome (``applied``, ``confirmed``, ``not_found`` or ``failed``)."""
    from wenart.blender import complete as C
    from wenart.blender.complete import hulls as HU

    e = dec["effect"]
    lid = e.get("level") or e.get("target")
    if lid not in {lv.get("id") for lv in building.get("levels") or []}:
        return AR.outcome(dec, "not_found", f"{lid} is no level of this reading: no hull is closed")
    cp = C.params()
    m = measure(building, lid, p, cp)
    key = AB.made_fields(dec)
    walls_made, rooms_made, joined = [], [], []
    if m["gaps"]:
        before = {w["id"] for w in building.get("walls") or []}
        extra = {**key, "evidence": [AR.evidence(dec, "reading_agent_hull")],
                 "measured": {"decision": dec.get("id"), "model": dec.get("model"), "round": dec.get("round")}}
        recs = HU.complete(building, cp, [lid], True, {lid: [x["at"] for x in m["labels"]]}, m["gaps"], "reading_agent", extra)
        for rec in recs:
            rec.update(decision=dec.get("id"), model=dec.get("model"), round=dec.get("round"), reason=f"{rec['reason']} [the reader's hull_wall completion "
                       f"{dec.get('id')}: {str(dec.get('reason') or '')[:200]}]")
        byid = {w["id"]: w for w in building["walls"]}
        walls_made = sorted(w["id"] for w in building["walls"] if w["id"] not in before)
        drawn = AB.drawn_wall_lines((decisions or {}).get(lid))
        tol = float(cp["hull_confirm_m"])
        for wid in walls_made:
            byid[wid]["adjusted_by_ai"] = AR.adjusted(dec, "reading_agent_hull", {"added": [None, wid]})
            # round S6 (review 1, S9): whether a drawn wall line of the level lies on the leg (then the drawing confirms it), recorded on the wall
            w = byid[wid]
            on = any(AB._seg_inside(tuple(w["start"][:2]), tuple(w["end"][:2]), a, b, tol) or AB._seg_inside(a, b, tuple(w["start"][:2]), tuple(w["end"][:2]), tol)
                     for a, b in drawn)
            w["inference"]["drawn_line_confirms"] = bool(on)
        for g in m["gaps"]:                       # the walls a closure joins stand on the building's edge
            for wid in (g["wall_a"], g["wall_b"]):
                if wid in byid and not byid[wid].get("exterior"):
                    byid[wid]["exterior"] = True
                    if key.get("made_by"):
                        byid[wid]["exterior_by"] = key["made_by"]          # the decision that set the flag: verify measures the draft without it
                    joined.append(wid)
    rooms, left = _faces(building, lid, m["labels"], p, decisions)
    for r in rooms:
        sub = {"id": dec["id"], "kind": "room_add", "label": dec.get("label"), "reason": f"{dec.get('reason') or ''} [the hull of {lid} is closed: the label "
               f"{r['label']!r} has a closed face of {r['area']:.1f} m2]", "model": dec.get("model"), "round": dec.get("round"),
               "confidence": dec.get("confidence"), "inherited": dec.get("inherited"),
               "effect": {"op": "room_add", "target": f"label:{r['label']}", "level": lid, "label": r["label"], "size": "large", "at": r["at"],
                          "area_limits": [float(p["room_small_m2"][0]), float(p["room_large_m2"][1])], "face": r["face"], "alias_of": e.get("alias_of")}}
        out = AB.add_room(building, sub, p, decisions)
        if out["outcome"] == "applied":
            rooms_made.append(out["changed"]["room"])
        else:
            left.append({"text": r["label"], "why": out["message"]})
    if not (walls_made or rooms_made):
        why = "; ".join(f"{x['wall_a']}/{x['wall_b']}: {x['reason']}" for x in m["rejected"][:4])
        return AR.outcome(dec, "confirmed", f"the hull of {lid} has no gap the checks allow to close and no label that has a closed face"
                          + (f" (left open: {why})" if why else ""), {"left_open": m["rejected"], "labels_left": left})
    return AR.outcome(dec, "applied", f"the hull of {lid} is closed along the drawn lines: {len(walls_made)} wall(s) {', '.join(walls_made[:6])} (inferred)"
                      + (f"; {len(rooms_made)} room(s) {', '.join(rooms_made[:6])} for the labels that now have a closed face" if rooms_made else ""),
                      {"walls": walls_made, "rooms": rooms_made, "exterior": joined, "left_open": m["rejected"], "labels_left": left})


def merge_passes(first: dict, second: dict) -> dict:
    """Round S6 (review 3): the hull of a level is applied twice, once after the walls of the file (tier 1.5: a room of the file may rest on it) and once
    after the rest (the rooms a ``room_add`` of the file built are rooms behind a line that no label or room held at the first pass). One outcome:
    the walls, rooms and joined walls of both passes, what is left open and the labels left as the second pass says (it sees the most). ``applied``
    when either pass built something, else ``confirmed``. ``first`` and ``second`` are ``apply_hull`` outcomes of the same decision on the same reading."""
    a, b = first.get("changed") or {}, second.get("changed") or {}
    built = second.get("outcome") == "applied"
    out = dict(first)
    changed = {k: list(a.get(k) or []) + [x for x in (b.get(k) or []) if x not in (a.get(k) or [])] for k in ("walls", "rooms", "exterior")}
    changed["left_open"] = b.get("left_open") if second.get("outcome") in ("applied", "confirmed") else a.get("left_open") or []
    changed["labels_left"] = b.get("labels_left") if second.get("outcome") in ("applied", "confirmed") else a.get("labels_left") or []
    if built:
        out["outcome"] = "applied"
        out["message"] = (first["message"] + "; after the rooms of the file, once more: " + second["message"]) if first.get("outcome") == "applied" else second["message"]
    out["changed"] = changed if (changed["walls"] or changed["rooms"] or changed["left_open"] or changed["labels_left"]) else None
    if out["changed"] is None:
        out.pop("changed")
    return out
