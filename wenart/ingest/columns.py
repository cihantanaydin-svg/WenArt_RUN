"""Drawn columns are built (15 Dec 2026, structure round S12; the case: real19, whose upper storeys overhang a smaller
ground storey on four drawn corner columns).

What: ``apply(build, drawn_by_level)`` runs in ``completion.complete`` after the storeys and the cut of an inferred
ground floor, on the strokes of every drawn level. A drawn column, a small closed square or rectangle with both sides in
``column_side_m`` (0.2-0.8 m) and its corners right-angled, becomes a ``column`` item of the building (``building.columns``,
one per level it is drawn on; contract ``schemas.contracts.check_column``): its footprint (centre, size, rotation), its
height (the storey's floor-to-floor height), its evidence (the entity, the layer, the block names) and its label.

Which squares are columns (shared word classes only, ``generic.layer_names``; no project, layer or block word here):

- the layer's (or a block name's) role is ``structure`` (kolon, column, Stütze, poteau, ...): ``from_documents``;
- no role at all (a layer whose name says nothing) and the square stands at a vertex of a drawn closed outline (a
  set-back facade's footprint: ``ground_floor._chains``, at least ``footprint_min_m2``): ``inferred`` ("at the corner of
  the drawn footprint"), with the reason and the alternatives (a shaft, a pier);
- no role and at least ``column_set_min`` squares of one size (within ``column_size_tol``) on one layer, none joined to a
  wall: a column grid, ``inferred`` ("a regular set of equal squares");
- any other square is no column of this rule: a wall, door, window, furniture, dimension, stair, hatch or text layer (a
  stroke with another role), a square inside a shaft, lift or stair room, one that lies over a drawn piece of
  furniture, or one that no wall or outline ties to a structure. It is listed under ``skipped`` with its reason.

How it stands with the walls: the wall reader already takes a column that wall pieces end on into the wall network as a
thick stub (``wall.evidence.entity`` names the square's stroke id, alone or with lines it was paired with, and the wall's
band lies inside the square). That stub is the same drawn square: the column
item replaces it (the wall stays in the building JSON with ``replaced_by_column``; the build leaves it out and builds the
whole square). A square that the other walls' bands (stubs of the square itself not counted) cover to
``column_wall_covered_max`` or more is modelled whole by walls and gets no item (listed under ``skipped``).

Why: a column drawn free of the walls, or at the corner of a set-back facade, was not in the model at all (real19: the
four 0.5 m squares at the corners of the dashed 172 m2 footprint carry the 1.5 m overhang of the three typical storeys);
one a wall ends on stood as a part-thickness wall stub.

The columns' records go to ``level_inference.columns`` (counts, the items, what was skipped and why); the reading check
lists every ``inferred`` column. Pure on the building JSON and the page's strokes; shapely; no AI.
"""
from __future__ import annotations

import math
import re
from typing import Optional

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from wenart import building as B
from wenart import geometry as G

# A copy of the ``columns:`` block of wenart/defaults.yaml (a test pins it; Blender's Python has no PyYAML).
BUILTIN = {
    "column_side_m": [0.2, 0.8],           # both sides of a drawn square or rectangle are in this range
    "column_aspect_max": 2.0,              # the long side is at most this many times the short one (a pier, not a wall)
    "column_square_deg": 4.0,              # the corners are right angles within this
    "column_wall_covered_max": 0.9,        # the other walls' bands cover the square to this share: walls model it whole
    "column_corner_m": 0.25,               # a square's corner this near a drawn footprint's vertex stands at its corner
    "column_set_min": 3,                   # this many equal free squares on one layer are a column grid
    "column_size_tol": 0.05,               # ... equal within this share of the side
    "column_free_cover_max": 0.25,         # a square of a grid is free of walls: their bands cover at most this share
    "column_furniture_share": 0.5,         # a square this much inside a drawn piece of furniture is no column
    "column_outline_min_m2": 20.0,         # a closed outline of this area or more is a footprint a corner can stand on
    "column_stub_inside_m": 0.03,          # a wall piece inside the square (its band within this of it) is its stub
    "column_inferred_confidence": 0.5,     # the confidence of an inferred column
    "column_drawn_confidence": 0.8,        # ... of a column on a structure layer
}

RULE = "drawn_column"
# roles that say a stroke is something else (the shared word classes; ``structure`` is the column's own)
OTHER_ROLES = ("wall", "plaster", "door", "window", "glass", "finish", "furniture", "dimension", "axis", "stair",
               "section", "text", "hatch", "site", "sanitary", "sill")
SHAFT_TYPES = ("shaft", "lift", "elevator", "stair", "stairs", "chimney", "flue", "duct")


def thresholds() -> dict:
    """``BUILTIN`` over the ``columns:`` block of ``defaults.yaml`` (where PyYAML and the file are there)."""
    out = dict(BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        block = (yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("columns") or {}
        for k, v in block.items():
            if k in BUILTIN:
                out[k] = list(v) if isinstance(v, (list, tuple)) else (int(v) if isinstance(BUILTIN[k], int) else float(v))
    except (ImportError, OSError, ValueError, TypeError):
        pass
    return out


def _roles(layer, block) -> set:
    """The roles of the layer name and of every block name of the chain (``generic.layer_names``)."""
    from wenart.ingest.generic import layer_names as LN

    roles = set(LN.layer_roles(layer))
    for name in str(block or "").split("/"):
        if name:
            roles |= {r for r in [LN.name_role(name)] if r}
    return roles


def squares(drawn, th: Optional[dict] = None) -> list:
    """The closed right-angled four-cornered strokes of a page whose sides are in ``column_side_m`` and whose aspect is at
    most ``column_aspect_max``: ``[{id, layer, block, polygon, center, size, rotation_deg}]`` (building metres; pure)."""
    th = th or thresholds()
    lo, hi = th["column_side_m"]
    out = []
    for st in getattr(drawn, "strokes", None) or []:
        if getattr(st, "arc", None) or len(getattr(st, "pts", None) or []) < 4:
            continue
        pts = [G.apply_affine(drawn.m6, p) for p in st.pts]
        if math.dist(pts[0], pts[-1]) < 1e-6:
            pts = pts[:-1]
        closed = bool(getattr(st, "closed", False)) or len(st.pts) == len(pts) + 1
        if len(pts) != 4 or not closed:
            continue
        sides = [math.dist(pts[k], pts[(k + 1) % 4]) for k in range(4)]
        if min(sides) < 1e-6:
            continue
        ok = True
        for k in range(4):
            a, b, c = pts[k - 1], pts[k], pts[(k + 1) % 4]
            v1, v2 = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
            n1, n2 = math.hypot(*v1), math.hypot(*v2)
            cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
            if abs(math.degrees(math.acos(max(-1.0, min(1.0, cos)))) - 90.0) > th["column_square_deg"]:
                ok = False
                break
        if not ok or abs(sides[0] - sides[2]) > 0.05 * max(sides) or abs(sides[1] - sides[3]) > 0.05 * max(sides):
            continue
        w, d = (sides[0] + sides[2]) / 2.0, (sides[1] + sides[3]) / 2.0
        if not (lo <= min(w, d) and max(w, d) <= hi) or max(w, d) > th["column_aspect_max"] * min(w, d):
            continue
        cx, cy = sum(p[0] for p in pts) / 4.0, sum(p[1] for p in pts) / 4.0
        rot = math.degrees(math.atan2(pts[1][1] - pts[0][1], pts[1][0] - pts[0][0])) % 180.0
        out.append({"id": st.id, "layer": getattr(st, "layer", None), "block": getattr(st, "block", None),
                    "polygon": Polygon(pts), "center": (cx, cy), "size": (w, d), "rotation_deg": rot})
    return out


def _band(w: dict) -> Optional[Polygon]:
    (sx, sy), (ex, ey) = w["start"][:2], w["end"][:2]
    length = math.hypot(ex - sx, ey - sy)
    if length < 1e-9:
        return None
    ux, uy = (ex - sx) / length, (ey - sy) / length
    h = float(w.get("thickness") or 0.15) / 2.0
    nx, ny = -uy * h, ux * h
    return Polygon([(sx - nx, sy - ny), (ex - nx, ey - ny), (ex + nx, ey + ny), (sx + nx, sy + ny)])


def _tokens(wall: dict) -> set:
    """The stroke ids of a wall's evidence (``entity`` strings join strokes with ``,`` and ``+``)."""
    out = set()
    for e in wall.get("evidence") or []:
        out |= {t.strip() for t in re.split(r"[,+]", str(e.get("entity") or "")) if t.strip()}
    return out


def _outlines(drawn, th: dict) -> list:
    """The drawn closed outlines (footprints) of a page of at least ``column_outline_min_m2``."""
    from wenart.ingest import ground_floor as GF

    try:
        return [(poly, ids) for poly, ids, _layer, _lt in GF._chains(drawn) if poly.area >= th["column_outline_min_m2"]]
    except Exception:  # noqa: BLE001 - a page whose strokes the chain rule cannot read has no footprint to stand on
        return []


def _height(b: dict, lid: str) -> float:
    lv = next((x for x in b.get("levels") or [] if x["id"] == lid), {}) or {}
    ftf = (lv.get("floor_to_floor") or {}).get("value")
    above = [x for x in b.get("levels") or [] if not x.get("base_level_id") and float(x.get("elevation") or 0.0)
             > float(lv.get("elevation") or 0.0)]
    if above and ftf:
        return round(float(ftf), 3)
    return round(float(lv.get("ceiling_height") or 2.7), 3)


def _ev(b: dict, lid: str, sq: dict, method: str, confidence: float, text: str) -> dict:
    from wenart.ingest import completion as CP

    lv = next((x for x in b.get("levels") or [] if x["id"] == lid), {}) or {}
    region = next((e.get("region_id") for e in lv.get("evidence") or [] if e.get("region_id")), None)
    ev = {"file": CP._ev_file(b, lid) or "drawing", "method": method, "confidence": confidence, "entity": sq["id"],
          "layer": sq.get("layer"), "rule": RULE, "text": text}
    if sq.get("block"):
        ev["block"] = sq["block"]
    if region:
        ev["region_id"] = region
    return ev


def read(b: dict, lid: str, drawn, th: Optional[dict] = None) -> dict:
    """``{"columns": [...], "skipped": [...]}`` for one level (pure: the building is not changed). A column record is
    ``{square, label, rule, reason, ...}`` before ``apply`` turns it into an item."""
    th = th or thresholds()
    sqs = squares(drawn, th)
    if not sqs:
        return {"columns": [], "skipped": []}
    outlines = _outlines(drawn, th)
    walls = [w for w in b.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
    rooms = [(r, Polygon(r["polygon"])) for r in b.get("rooms") or [] if r.get("level_id") == lid
             and len(r.get("polygon") or []) >= 3]
    pieces = []
    for f in b.get("furniture") or []:
        fp = f.get("footprint") or {}
        if f.get("level_id") == lid and fp.get("center") and fp.get("size") and str(f.get("type")) != "column":
            pieces.append((f, _rect(fp)))
    shaft_polys = [p.buffer(0.02) for r, p in rooms if str(r.get("room_type") or "") in SHAFT_TYPES]
    out, skipped = [], []
    bands = [(w, _band(w), _tokens(w)) for w in walls]
    for sq in sqs:
        roles = _roles(sq["layer"], sq["block"])
        poly, area = sq["polygon"], sq["polygon"].area
        why = None
        if roles & set(OTHER_ROLES) and "structure" not in roles:
            why = f"drawn on a {sorted(roles & set(OTHER_ROLES))[0]} layer: not a column of this rule"
        elif any(p.contains(Point(sq["center"])) for p in shaft_polys):
            why = "inside a shaft, lift or stair room: the room is the shaft"
        elif any(fp is not None and fp.intersection(poly).area >= th["column_furniture_share"] * area
                 for _f, fp in pieces):
            why = "lies over a drawn piece of furniture: not a column"
        if why:
            skipped.append({"entity": sq["id"], "layer": sq["layer"], "level_id": lid,
                            "center": [round(sq["center"][0], 3), round(sq["center"][1], 3)], "reason": why})
            continue
        stubs = [w["id"] for w, band, toks in bands if band is not None and sq["id"] in toks
                 and band.difference(poly.buffer(th["column_stub_inside_m"])).area < 0.02 * band.area]
        others = [band for w, band, toks in bands if band is not None and w["id"] not in stubs
                  and band.intersects(poly)]
        cover = unary_union(others).intersection(poly).area / area if others else 0.0
        near = [ids for o, ids in outlines if min(math.dist(c, v) for c in poly.exterior.coords[:-1]
                                                  for v in o.exterior.coords[:-1]) <= th["column_corner_m"]]
        if "structure" in roles:
            label, rule = "from_documents", "structure_layer"
            reason = (f"a closed {sq['size'][0]:.2f} x {sq['size'][1]:.2f} m square drawn on a structure layer "
                      f"({sq['layer']}): a column")
        elif near:
            label, rule = "inferred", "footprint_corner"
            reason = (f"a closed {sq['size'][0]:.2f} x {sq['size'][1]:.2f} m square at a corner of the drawn footprint "
                      f"outline {','.join(near[0][:2])} (a set-back facade's corner), its layer says nothing: a column "
                      f"(could also be a pier or a shaft)")
        else:
            label, rule, reason = None, "set", None
        out.append({"square": sq, "label": label, "rule": rule, "reason": reason, "stubs": stubs, "cover": cover,
                    "roles": sorted(roles)})
    # a grid: equal squares of one layer with no role, free of walls
    free = [c for c in out if c["label"] is None and c["cover"] <= th["column_free_cover_max"]]
    keep = []
    for c in out:
        if c["label"] is not None:
            keep.append(c)
            continue
        sq = c["square"]
        same = [d for d in free if d["square"]["layer"] == sq["layer"]
                and abs(d["square"]["size"][0] - sq["size"][0]) <= th["column_size_tol"] * max(sq["size"])
                and abs(d["square"]["size"][1] - sq["size"][1]) <= th["column_size_tol"] * max(sq["size"])]
        if c in free and len(same) >= int(th["column_set_min"]):
            c["label"], c["rule"] = "inferred", "column_set"
            c["reason"] = (f"{len(same)} equal {sq['size'][0]:.2f} x {sq['size'][1]:.2f} m squares free of the walls "
                           f"on one layer ({sq['layer']}), its name says nothing: a column grid (could also be piers)")
            keep.append(c)
        else:
            skipped.append({"entity": sq["id"], "layer": sq["layer"], "level_id": lid,
                            "center": [round(sq["center"][0], 3), round(sq["center"][1], 3)],
                            "reason": "a square whose layer says nothing, at no footprint corner and in no set of "
                                      "equal squares: nothing ties it to a structure"})
    final = []
    for c in keep:
        if c["cover"] >= th["column_wall_covered_max"]:
            sq = c["square"]
            skipped.append({"entity": sq["id"], "layer": sq["layer"], "level_id": lid,
                            "center": [round(sq["center"][0], 3), round(sq["center"][1], 3)],
                            "reason": f"modelled whole by the walls ({c['cover']:.0%} of it in their bands)"})
            continue
        final.append(c)
    return {"columns": final, "skipped": skipped}


def _rect(fp: dict) -> Optional[Polygon]:
    try:
        cx, cy = fp["center"][:2]
        w, d = fp["size"][:2]
        a = math.radians(float(fp.get("rotation_deg") or 0.0))
        ca, sa = math.cos(a), math.sin(a)
        pts = [(cx + ca * x - sa * y, cy + sa * x + ca * y) for x, y in
               ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
        return Polygon(pts)
    except (KeyError, TypeError, ValueError):
        return None


def _inside_footprint(b: dict, lid: str, got: dict, th: dict) -> dict:
    """On the ground storey an inferred floor cut to a drawn footprint (``ground_floor.cut``), a square past the footprint
    stood in the band that was cut away: no column of that storey (listed under ``skipped``)."""
    gf = ((b.get("level_inference") or {}).get("storeys") or {}).get("ground_floor") or {}
    ring = (gf.get("footprint") or {}).get("polygon")
    lows = sorted((x for x in b.get("levels") or [] if not x.get("base_level_id")), key=lambda x: float(x.get("elevation") or 0.0))
    if not ring or not lows or lows[0]["id"] != lid or not gf.get("cut"):
        return got
    foot = Polygon(ring).buffer(th["column_corner_m"])
    keep, skipped = [], list(got["skipped"])
    for c in got["columns"]:
        sq = c["square"]
        if foot.contains(Point(sq["center"])):
            keep.append(c)
        else:
            skipped.append({"entity": sq["id"], "layer": sq["layer"], "level_id": lid,
                            "center": [round(sq["center"][0], 3), round(sq["center"][1], 3)],
                            "reason": "stands past the drawn footprint the ground storey was cut to: in the band that was cut away"})
    return {"columns": keep, "skipped": skipped}


def apply(build, drawn_by_level: dict) -> dict:
    """The rule of the module docstring on a building (in place): ``building.columns`` and the record
    ``level_inference.columns``. A level read twice (the same entity on the same place) gets its columns once."""
    b = build.building
    th = thresholds()
    rec = {"rule": RULE, "thresholds": {k: th[k] for k in ("column_side_m", "column_aspect_max")}, "items": [],
           "skipped": [], "levels": {}}
    items = list(b.get("columns") or [])
    have = {(c.get("level_id"), tuple(round(v, 2) for v in (c.get("footprint") or {}).get("center", ()))) for c in items}
    for lid in sorted(drawn_by_level, key=lambda k: (len(k), k)):
        drawn = drawn_by_level[lid]
        if drawn is None or not any(lv["id"] == lid for lv in b.get("levels") or []):
            continue
        got = read(b, lid, drawn, th)
        got = _inside_footprint(b, lid, got, th)
        rec["skipped"] += got["skipped"]
        made = []
        height = _height(b, lid)
        for c in got["columns"]:
            sq = c["square"]
            key = (lid, (round(sq["center"][0], 2), round(sq["center"][1], 2)))
            if key in have:
                continue
            have.add(key)
            cid = build.ids.next("column", lid)
            conf = th["column_drawn_confidence"] if c["label"] == "from_documents" else th["column_inferred_confidence"]
            item = {"id": cid, "level_id": lid, "kind": "column",
                    "footprint": {"center": [round(sq["center"][0], 4), round(sq["center"][1], 4)],
                                  "size": [round(sq["size"][0], 3), round(sq["size"][1], 3)],
                                  "rotation_deg": round(sq["rotation_deg"], 2)},
                    "height": height, "label": c["label"], "status": "verified" if c["label"] == "from_documents"
                    else "unverified", "from_documents": c["label"] == "from_documents",
                    "evidence": [_ev(b, lid, sq, "vector" if c["label"] == "from_documents" else "inferred", conf,
                                     c["reason"])]}
            if c["label"] == "inferred":
                item["inferred"] = True
                item["inference"] = {"rule": c["rule"], "reason": c["reason"], "alternatives": ["pier", "shaft"],
                                     "confidence": conf}
            if c["stubs"]:
                hosting = {o.get("wall_id") for o in b.get("openings") or []}
                item["replaces_walls"] = [s for s in c["stubs"] if s not in hosting]
                for w in b.get("walls") or []:
                    if w["id"] in item["replaces_walls"]:
                        w["replaced_by_column"] = cid
                        w["replaced_by"] = cid
                        w["build"] = False
                        w["not_built_reason"] = (f"the reader's stub of the drawn square {c['square']['id']}: built whole "
                                                 f"as the column {cid}")
            items.append(item)
            made.append(cid)
        rec["levels"][lid] = {"columns": made, "squares": len(squares(drawn, th))}
    rec["items"] = [c["id"] for c in items]
    rec["inferred"] = [{"id": c["id"], "level_id": c["level_id"], "rule": c["inference"]["rule"],
                        "reason": c["inference"]["reason"]} for c in items if c.get("inferred")]
    from wenart.schema import contracts as K

    K.enforce([p for i, c in enumerate(items) for p in K.check_column(c, f"columns/{i} {c.get('id')}")],
              "ingest.columns")
    if items:
        b["columns"] = items
    li = b.setdefault("level_inference", {})
    if isinstance(li, dict) and (items or rec["skipped"]):
        li["columns"] = rec
    if items:
        n_inf = sum(1 for c in items if c.get("inferred"))
        build.warn(f"columns: {len(items)} drawn column(s) built ({n_inf} inferred)")
    return rec
