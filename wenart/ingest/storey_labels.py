"""A room no text names takes the name of the same room on another storey of its stack (13 Dec 2026, structure round S4).

What: ``storey_twin_labels(rooms, levels) -> (notes, record)`` names an unlabelled room after the room that has the same
footprint, in the same place of the building frame, with the same labelled neighbours, on another storey of the same stack.
The room takes the label, the type and the subtype of that room, ``inferred`` (``label_raw`` stays empty: no text names it);
``label_inferred`` is ``{"method": "storey_twin", "of", "of_level", "iou", "hausdorff_m", "neighbours", "votes", "reason"}``
(the room and the storey it is read from, the numbers that matched and every storey that voted).

Why: real19's four plans draw one typical flat pair on three storeys, but the drafter wrote the room names on some of them
only: L1's east flat had seven rooms no text names, four of them (salon, kitchen, hall, shower) equal to the labelled rooms of
L3 within 2 cm. The mirror rule (``twins.mirror_labels``) copies a name only inside one storey, so those rooms stayed "unknown"
and empty in the renders.

How (pure on the building JSON, deterministic, no AI; the thresholds are ``BUILTIN`` here and ``defaults.yaml``
``storey_labels:``):
- a blank room is one with no ``label_raw`` and no ``label_inferred`` (an earlier rule's type for it, e.g. a store typed from
  its size, is replaced by the twin's: "the same room" is the stronger evidence);
- two storeys are a "stack" (not the titled building of the sheets' block reading) when they are two storeys (another elevation:
  a variant of the same storey is no other storey) that share ``stack_rooms_min`` rooms of equal footprint (``iou_min`` and
  ``hausdorff_max_m``), at least ``stack_share_min`` of the smaller storey's rooms: storeys that draw other buildings share no
  footprint. ``same_block(level_a, level_b)`` (default: always true) lets a caller that knows the built blocks (round S1)
  also require both storeys to be in one built block;
- on such a storey, a room that carries a text (``label_raw``) and has the blank room's footprint (intersection over union at
  least ``iou_min`` and Hausdorff distance at most ``hausdorff_max_m``, in the building frame: the same position) is the
  candidate; its labelled neighbours (rooms within ``neighbour_reach_m``) must be the blank room's labelled neighbours: at
  least ``neighbour_share_min`` of the blank room's labelled neighbours find a neighbour of the same label. The check only
  bites where the blank room has labelled neighbours; when the whole flat is blank the footprint alone decides
  (IoU >= 0.97, Hausdorff <= 0.05 m);
- one vote per drawing: the copies of one plan (levels linked by ``typical_of`` / ``base_level_id``, or twins that carry one
  ``region_id``) cast one vote together (the vote lists them as ``copies``), so a typical floor repeated N times never
  outvotes another drawn plan;
- the label with more than half of the votes wins, the room is named after the nearest winning twin; a vote that is not
  unanimous is listed (``split``: the dissenting storeys, a minor review row); storeys that disagree without a majority name
  nothing and the room is a finding (``disagree``);
- a room that stays blank and unknown is listed (``unnamed``), so the report names it.
"""
from __future__ import annotations

import copy
from collections import Counter
from typing import Optional

from shapely.geometry import Polygon

from wenart.textfold import fold_ascii

BUILTIN = {
    "iou_min": 0.97,                 # the twin's footprint overlaps the blank room's by this much (intersection over union) ...
    "hausdorff_max_m": 0.05,         # ... and no point of one outline is farther than this from the other's (same place in the frame)
    "stack_rooms_min": 3,            # two storeys are a stack when they share this many rooms of equal footprint ...
    "stack_share_min": 0.4,          # ... and at least this share of the smaller storey's rooms
    "neighbour_reach_m": 0.30,       # a room within this of another is its neighbour (the width of a wall)
    "neighbour_share_min": 0.75,     # this share of the blank room's labelled neighbours has a neighbour of the same label at the twin
    "level_gap_m": 0.5,              # two storeys closer than this in elevation are no two storeys (a variant of one storey)
}


def params() -> dict:
    """The thresholds (``BUILTIN`` over ``defaults.yaml``'s ``storey_labels:`` block where PyYAML and the file are there)."""
    out = copy.deepcopy(BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        out.update(copy.deepcopy(data.get("storey_labels") or {}))
    except (ImportError, OSError):
        pass
    return out


def _poly(room: dict) -> Optional[Polygon]:
    pts = room.get("polygon") or []
    if len(pts) < 3:
        return None
    p = Polygon(pts)
    if not p.is_valid:
        p = p.buffer(0)
    return p if (not p.is_empty and p.area > 0) else None


def _iou(a: Polygon, b: Polygon) -> float:
    u = a.union(b).area
    return float(a.intersection(b).area / u) if u > 0 else 0.0


def _same_footprint(a: Polygon, b: Polygon, p: dict) -> Optional[tuple]:
    """``(iou, hausdorff)`` when the two footprints are one room's, else None."""
    if abs(a.area - b.area) > (1.0 - p["iou_min"]) * max(a.area, b.area):
        return None
    q = _iou(a, b)
    if q < p["iou_min"]:
        return None
    h = float(a.hausdorff_distance(b))
    return (q, h) if h <= p["hausdorff_max_m"] else None


def _key(room: dict) -> str:
    return " ".join(fold_ascii(str(room.get("label_raw") or "")).lower().split())


def _blank(room: dict) -> bool:
    return not room.get("label_raw") and not room.get("label_inferred")


def _neighbours(room: dict, level_rooms: list, polys: dict, reach: float) -> list:
    p = polys[room["id"]]
    return [x for x in level_rooms if x["id"] != room["id"] and p.distance(polys[x["id"]]) <= reach]


def _stack_levels(by_level: dict, polys: dict, elevation: dict, p: dict, same_block=None) -> dict:
    """``{(level, other level): number of rooms of equal footprint}`` for the pairs that are one stack (module docstring)."""
    out: dict = {}
    ids = sorted(by_level)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if abs(elevation.get(a, 0.0) - elevation.get(b, 1e9)) < p["level_gap_m"]:
                continue
            if same_block is not None and not same_block(a, b):
                continue
            shared = 0
            used: set = set()
            for rb in by_level[b]:
                for ra in by_level[a]:
                    if ra["id"] not in used and _same_footprint(polys[ra["id"]], polys[rb["id"]], p):
                        used.add(ra["id"])
                        shared += 1
                        break
            smaller = min(len(by_level[a]), len(by_level[b]))
            if shared >= p["stack_rooms_min"] and shared >= p["stack_share_min"] * smaller:
                out[(a, b)] = out[(b, a)] = shared
    return out


def _roots(levels: Optional[list]) -> dict:
    """``{level id: the level its plan is copied from}`` (``typical_of`` / ``base_level_id`` followed to the drawn plan)."""
    up = {lv["id"]: (lv.get("typical_of") or lv.get("base_level_id")) for lv in levels or [] if isinstance(lv, dict) and "id" in lv}
    out = {}
    for lid in up:
        seen, cur = {lid}, lid
        while up.get(cur) and up[cur] not in seen and up[cur] in up:
            cur = up[cur]
            seen.add(cur)
        out[lid] = cur
    return out


def _region(room: dict) -> Optional[str]:
    for ev in room.get("evidence") or []:
        if isinstance(ev, dict) and ev.get("region_id"):
            return str(ev["region_id"])
    return None


def _one_vote_per_drawing(votes: list, root: dict) -> list:
    """The copies of one plan (one ``typical_of`` root, or one ``region_id`` of the twin) are one vote: the drawn plan's own
    level first, the others listed in ``copies``."""
    kept: list = []
    by_key: dict = {}
    for v in sorted(votes, key=lambda v: (root.get(v["level_id"], v["level_id"]) != v["level_id"], v["hausdorff_m"], v["level_id"])):
        keys = [("root", root.get(v["level_id"], v["level_id"]))] + ([("region", _region(v["_room"]))] if _region(v["_room"]) else [])
        hit = next((by_key[k] for k in keys if k in by_key), None)
        if hit is not None:
            hit.setdefault("copies", []).append(v["level_id"])
            continue
        for k in keys:
            by_key[k] = v
        kept.append(v)
    return sorted(kept, key=lambda v: v["level_id"])


def storey_twin_labels(rooms: list, levels: Optional[list] = None, params_: Optional[dict] = None, same_block=None) -> tuple:
    """Name the blank rooms after their storey twins, in place. Returns ``(notes, record)``: one note per room named or left
    to a finding, and ``{"named": [...], "disagree": [...], "split": [...], "unnamed": [...]}`` (module docstring);
    ``same_block(level_a, level_b) -> bool`` (default None: every pair) is the hook for the built blocks of the sheets."""
    p = params_ or params()
    elevation = {lv["id"]: float(lv.get("elevation") or 0.0) for lv in levels or [] if isinstance(lv, dict) and "id" in lv}
    by_level: dict = {}
    polys: dict = {}
    for r in rooms:
        poly = _poly(r)
        if poly is not None and r.get("level_id") is not None:
            by_level.setdefault(r["level_id"], []).append(r)
            polys[r["id"]] = poly
    notes: list = []
    record: dict = {"named": [], "disagree": [], "split": [], "unnamed": []}
    if len(by_level) < 2:
        return notes, record
    for lid in by_level:
        elevation.setdefault(lid, float(len(elevation)) * 10.0)
    stack = _stack_levels(by_level, polys, elevation, p, same_block)
    root = _roots(levels)
    named: list = []                      # decided after every room has voted, so a room named here never votes for another
    for lid in sorted(by_level):
        for room in by_level[lid]:
            if not _blank(room):
                continue
            votes = []
            for other in sorted(by_level):
                if (lid, other) not in stack:
                    continue
                best = None
                for cand in by_level[other]:
                    if not cand.get("label_raw"):
                        continue
                    m = _same_footprint(polys[room["id"]], polys[cand["id"]], p)
                    if m is None:
                        continue
                    theirs = Counter(_key(x) for x in _neighbours(cand, by_level[other], polys, p["neighbour_reach_m"])
                                     if x.get("label_raw"))
                    mine = [_key(x) for x in _neighbours(room, by_level[lid], polys, p["neighbour_reach_m"]) if x.get("label_raw")]
                    found = 0
                    for k in mine:
                        if theirs[k] > 0:
                            theirs[k] -= 1
                            found += 1
                    if mine and found < p["neighbour_share_min"] * len(mine):
                        continue
                    if best is None or m[1] < best[1][1]:
                        best = (cand, m, f"{found}/{len(mine)}")
                if best is not None:
                    votes.append({"level_id": other, "room_id": best[0]["id"], "label": best[0]["label"],
                                  "iou": round(best[1][0], 4), "hausdorff_m": round(best[1][1], 4),
                                  "neighbours": best[2], "_room": best[0]})
            if not votes:
                continue
            votes = _one_vote_per_drawing(votes, root)
            tally = Counter(_key(v["_room"]) for v in votes)
            top, n = tally.most_common(1)[0]
            clean = [{k: v for k, v in x.items() if k != "_room"} for x in votes]
            if n * 2 > len(votes):
                src = min((v for v in votes if _key(v["_room"]) == top), key=lambda v: (v["hausdorff_m"], v["level_id"]))
                named.append((room, src, clean))
                if n < len(votes):
                    dissent = [{k: v for k, v in x.items() if k != "_room"} for x in votes if _key(x["_room"]) != top]
                    record["split"].append({"room": room["id"], "level_id": lid, "label": src["label"], "dissent": dissent,
                                            "votes": clean})
                    notes.append(f"{lid}: room {room['id']} is named '{src['label']}' by {n} of {len(votes)} drawings; "
                                 "the others say " + ", ".join("%s %s %r" % (v["level_id"], v["room_id"], v["label"])
                                                               for v in dissent) + " (storey_label_split)")
            else:
                record["disagree"].append({"room": room["id"], "level_id": lid, "votes": clean})
                said = ", ".join("%s %s %r" % (v["level_id"], v["room_id"], v["label"]) for v in clean)
                notes.append(f"{lid}: room {room['id']} stays unnamed: the storeys of its stack name it differently "
                             f"({said}), no majority")
    for room, src, clean in named:
        s = src["_room"]
        room["label"], room["room_type"] = s["label"], s["room_type"]
        if s.get("room_subtype") is not None:
            room["room_subtype"] = s["room_subtype"]
        room["inferred"] = True
        room["label_inferred"] = {
            "method": "storey_twin", "of": s["id"], "of_level": s["level_id"], "iou": src["iou"],
            "hausdorff_m": src["hausdorff_m"], "neighbours": src["neighbours"], "votes": clean,
            "reason": f"no text names it; the same room on {s['level_id']} ({s['id']} '{s['label']}', footprint within "
                      f"{src['hausdorff_m']:.3f} m, same place in the frame, same labelled neighbours) is named; "
                      f"{sum(1 for v in clean if v['label'] == s['label'])} of {len(clean)} storey(s) of its stack agree"}
        record["named"].append({"room": room["id"], "level_id": room["level_id"], "label": s["label"], "of": s["id"],
                                "of_level": s["level_id"]})
        notes.append(f"{room['level_id']}: unlabelled room {room['id']} takes the label '{s['label']}' of {s['id']} on "
                     f"{s['level_id']} (same footprint within {src['hausdorff_m']:.3f} m, same place, same neighbours; "
                     f"{len(clean)} drawing(s) voted): the plan names it on another storey only (inferred)")
    for lid in sorted(by_level):
        for room in by_level[lid]:
            if _blank(room) and str(room.get("room_type") or "unknown") in ("unknown", ""):
                record["unnamed"].append({"room": room["id"], "level_id": lid,
                                          "area_m2": round(float(polys[room["id"]].area), 2)})
    return notes, record
