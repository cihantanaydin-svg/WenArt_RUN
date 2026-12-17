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

Why: a column the walls do not end on (free in a room, at a set-back facade) was not in the model at all, and one a wall
ends on stood as a part-thickness wall stub with no record of its own. Case real19: the four 0.5 m squares at the corners of
the dashed 172 m2 footprint carry the 1.5 m overhang of the three typical storeys; the reader had already built them as
wall stubs (24 of them in the four storeys), so the round gives them a typed, evidenced item and replaces the stubs; it
adds no solid there that was missing.

Review S12 (pass 1) additions: a set of silent squares is a column grid only with a structural tie (aligned on an axis line
and filled / hatched, or one of at least ``column_set_min`` aligned DISTINCT places (the inserts of one block are one place):
``column_set``; else it is listed under ``candidates``, not built); a column over a
drawn stair or fixed equipment is a ``conflict`` (the drawing's own stair wins: not built, listed with both evidences); a drawn
piece of furniture a column stands in is moved clear by at most ``column_piece_move_max_m`` (``adjusted_by_ai``) or the
overlap is listed; every kind of column has a switch in ``rule_guards`` (``drawn_column``, ``footprint_corner``,
``column_set``); a rectangle whose sides are in range but whose aspect says pier is listed under ``skipped``.

The columns' records go to ``level_inference.columns`` (counts, the items, what was skipped and why); the reading check
lists every ``inferred`` column. Pure on the building JSON and the page's strokes; shapely; no AI.
"""
from __future__ import annotations

import copy
import math
import re
from typing import Optional

from shapely import affinity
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
    "column_opening_clear_m": 0.10,        # an inferred door or window, and a window moved onto a cut facade, keeps this far from a drawn column
    "column_at_wall_m": 0.30,              # a drawn column whose outline is this near a wall's band stands at that wall (openings keep clear)
    "column_inside_min": 0.5,              # a silent square needs at least this share of it in a room or a wall's band of the storey
    "column_nested_share": 0.9,            # a square under this share of the area of another that holds it is that one's inner frame
    "column_tol_m": 1e-6,                  # float tolerance at the bounds of column_side_m (a 0.2 m side measures 0.19999999999999973)
    "column_grid_tol_m": 0.05,             # two squares share an axis line when their centres differ by at most this on that axis
    "column_touch_m": 0.03,                # a drawn text within this of a square is held or touched by it
    "column_stair_overlap_m2": 0.01,       # a column over a drawn stair or fixed equipment by this much is a conflict (the stair wins)
    "column_piece_overlap_m2": 0.01,       # a drawn piece of furniture a column stands in by this much is moved clear
    "column_piece_move_max_m": 0.5,        # ... by at most this (CLAUDE.md: a move of at most 0.5 m)
    "column_piece_margin_m": 0.01,         # ... and ends this far from the column
}

RULE = "drawn_column"
# roles that say a stroke is something else (the shared word classes; ``structure`` is the column's own)
OTHER_ROLES = ("wall", "plaster", "door", "window", "glass", "finish", "furniture", "dimension", "axis", "stair",
               "section", "text", "hatch", "site", "sanitary", "sill")
SHAFT_TYPES = ("shaft", "lift", "elevator", "stair", "stairs", "chimney", "flue", "duct")


COLUMN_PASS_TYPES = ("rug", "wall_cabinet", "curtain", "mirror", "picture", "painting", "lamp_ceiling", "pendant",
                     "ceiling_light", "light_fixture", "plant", "decor")



_CACHE: dict = {}


def thresholds() -> dict:
    """``BUILTIN`` over the ``columns:`` block of ``defaults.yaml`` (where PyYAML and the file are there). Parsed once per file
    state (path and modification time): the block is read per face by the opening rules (review pass 3, 90 ms a call)."""
    try:
        from wenart.brief import DEFAULTS_PATH

        key = (str(DEFAULTS_PATH), DEFAULTS_PATH.stat().st_mtime_ns)
    except (ImportError, OSError):
        key = None
    if key is not None and key in _CACHE:
        return {k: (list(v) if isinstance(v, list) else v) for k, v in _CACHE[key].items()}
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
    if key is not None:
        _CACHE.clear()
        _CACHE[key] = {k: (list(v) if isinstance(v, list) else v) for k, v in out.items()}
    return out


def _roles(layer, block) -> set:
    """The roles of the layer name and of every block name of the chain (``generic.layer_names``)."""
    from wenart.ingest.generic import layer_names as LN

    roles = set(LN.layer_roles(layer))
    for name in str(block or "").split("/"):
        if name:
            roles |= {r for r in [LN.name_role(name)] if r}
    return roles


def _filled(st) -> bool:
    """A stroke that is the boundary of a hatch or a filled path (a drawn solid fill: how a column is often shown)."""
    return getattr(st, "fill", None) is not None or str(getattr(st, "id", "")).startswith("HATCH:") \
        or "#" in str(getattr(st, "id", ""))


def squares(drawn, th: Optional[dict] = None, rejected: Optional[list] = None) -> list:
    """The closed right-angled four-cornered strokes of a page whose sides are in ``column_side_m`` (``column_tol_m`` at both
    ends: a 0.20 m side measures 0.19999999999999973 after the transform) and whose aspect is at most ``column_aspect_max``:
    ``[{id, layer, block, polygon, center, size, rotation_deg, filled}]`` (building metres; pure). A rectangle whose sides are
    in range but whose aspect says pier is appended to ``rejected`` (when given) with the reason."""
    th = th or thresholds()
    lo, hi = th["column_side_m"]
    tol = float(th["column_tol_m"])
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
        if not (lo - tol <= min(w, d) and max(w, d) <= hi + tol):
            continue
        cx, cy = sum(p[0] for p in pts) / 4.0, sum(p[1] for p in pts) / 4.0
        if max(w, d) > th["column_aspect_max"] * min(w, d) + tol:
            if rejected is not None:
                rejected.append({"id": st.id, "layer": getattr(st, "layer", None), "block": getattr(st, "block", None),
                                 "center": (cx, cy),
                                 "reason": f"a {max(w, d):.2f} x {min(w, d):.2f} m rectangle, aspect {max(w, d) / min(w, d):.1f} "
                                           f"(over {th['column_aspect_max']:g}): a pier or a wall piece, left to the wall reader"})
            continue
        rot = math.degrees(math.atan2(pts[1][1] - pts[0][1], pts[1][0] - pts[0][0])) % 180.0
        out.append({"id": st.id, "layer": getattr(st, "layer", None), "block": getattr(st, "block", None),
                    "polygon": Polygon(pts), "center": (cx, cy), "size": (w, d), "rotation_deg": rot,
                    "filled": _filled(st)})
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


RULE_KEYS = {"structure_layer": "drawn_column", "footprint_corner": "footprint_corner", "column_set": "column_set"}


def _fixed_types() -> tuple:
    """Stairs and fixed equipment (the drawn pieces a column never stands in): ``furniture.schemas.FIXED_TYPES``."""
    try:
        from wenart.furniture import schemas as SC

        return tuple(SC.FIXED_TYPES)
    except Exception:  # noqa: BLE001 - the table is optional here
        return ("stair", "kitchen_counter", "kitchen_island", "sink_kitchen", "stove", "fridge", "washing_machine",
                "toilet", "washbasin", "shower", "bathtub")


def _switched_off(key: str, b: dict, log: bool, item: dict) -> Optional[str]:
    """Why the column rule ``key`` may not build this one (``rule_guards``: ``WENART_RULES_OFF``, the brief's ``rules_off``);
    ``log`` writes it to ``level_inference.guarded`` (``apply`` does; the pure ``read`` of the ground cut does not)."""
    from wenart.ingest import rule_guards as RG

    if not log:
        return RG.switched_off(key, b)
    if key == "drawn_column":
        return RG.blocked("drawn_column", b, item)
    if key == "footprint_corner":
        return RG.blocked("footprint_corner", b, item)
    if key == "column_conflict":
        return RG.blocked("column_conflict", b, item)
    if key == "column_clearance":
        return RG.blocked("column_clearance", b, item)
    return RG.blocked("column_set", b, item)


def _shares_axis(sq: dict, others: list, tol: float) -> bool:
    """Whether another square's centre lies on an axis line of ``sq`` (its own frame) within ``tol``."""
    a = math.radians(sq["rotation_deg"])
    ca, sa = math.cos(a), math.sin(a)
    for d in others:
        dx, dy = d["center"][0] - sq["center"][0], d["center"][1] - sq["center"][1]
        u, v = dx * ca + dy * sa, -dx * sa + dy * ca
        if abs(u) <= tol or abs(v) <= tol:
            return True
    return False


def read(b: dict, lid: str, drawn, th: Optional[dict] = None, log: bool = False, texts: Optional[list] = None) -> dict:
    """``{"columns", "skipped", "candidates", "conflicts"}`` for one level (pure: the building is not changed, but with
    ``log`` a switched-off rule is written to ``level_inference.guarded``). A column record is ``{square, label, rule,
    reason, ...}`` before ``apply`` turns it into an item. ``candidates``: squares of a would-be set that nothing ties to a
    structure (not built; listed for review). ``texts``: the level's drawn texts ``[{text, x, y}]`` (building metres): a square
    that holds or touches one of them is never a column of a silent layer (review pass 2 R1: the "klima" units). ``conflicts``: a column over a drawn stair or fixed equipment (the drawing's own
    stair wins: not built)."""
    th = th or thresholds()
    rej: list = []
    sqs = squares(drawn, th, rej)
    skipped, candidates, conflicts = [], [], []
    for r in rej:
        roles = _roles(r["layer"], r["block"])
        if roles & set(OTHER_ROLES) and "structure" not in roles:
            continue
        skipped.append({"entity": r["id"], "layer": r["layer"], "level_id": lid,
                        "center": [round(r["center"][0], 3), round(r["center"][1], 3)], "reason": r["reason"]})
    if not sqs:
        return {"columns": [], "skipped": skipped, "candidates": [], "conflicts": []}
    # one symbol, two outlines: a square lying wholly inside a larger one is its inner frame, not a second column
    nested = {id(a) for a in sqs for o in sqs if o is not a and a["polygon"].area < th["column_nested_share"] * o["polygon"].area
              and o["polygon"].buffer(th["column_tol_m"]).contains(a["polygon"])}
    for a in sqs:
        if id(a) in nested:
            skipped.append({"entity": a["id"], "layer": a["layer"], "level_id": lid,
                            "center": [round(a["center"][0], 3), round(a["center"][1], 3)],
                            "reason": "lies wholly inside a larger square: the inner outline of one symbol, not a column"})
    sqs = [a for a in sqs if id(a) not in nested]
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
    fixed = set(_fixed_types())
    out = []
    bands = [(w, _band(w), _tokens(w)) for w in walls]
    # the ground the plan holds: the rooms and the walls' bands (a silent square standing outside all of it is no column of the
    # storey: a unit on a balcony, a planter) and the drawn texts (a square that holds one is a labelled thing)
    ground = unary_union([p for _r, p in rooms] + [band for _w, band, _t in bands if band is not None])
    text_pts = [(Point(float(t["x"]), float(t["y"])), str(t.get("text") or "")) for t in texts or []
                if t.get("x") is not None and t.get("y") is not None and str(t.get("text") or "").strip()]

    def where(sq: dict) -> dict:
        return {"entity": sq["id"], "layer": sq["layer"], "level_id": lid,
                "center": [round(sq["center"][0], 3), round(sq["center"][1], 3)]}

    for sq in sqs:
        roles = _roles(sq["layer"], sq["block"])
        poly, area = sq["polygon"], sq["polygon"].area
        hit = [(f, fp.intersection(poly).area) for f, fp in pieces if fp is not None and str(f.get("type")) in fixed
               and fp.intersection(poly).area >= th["column_stair_overlap_m2"]]
        why = None
        if roles & set(OTHER_ROLES) and "structure" not in roles:
            why = f"drawn on a {sorted(roles & set(OTHER_ROLES))[0]} layer: not a column of this rule"
        elif any(p.contains(Point(sq["center"])) for p in shaft_polys):
            why = "inside a shaft, lift or stair room: the room is the shaft"
        elif not (hit and "structure" in roles) and any(
                fp is not None and fp.intersection(poly).area >= th["column_furniture_share"] * area for _f, fp in pieces):
            why = "lies over a drawn piece of furniture: not a column"
        if why:
            skipped.append(dict(where(sq), reason=why))
            continue
        if hit and _switched_off("column_conflict", b, log, {"level_id": lid, "entity": sq["id"], "why": "conflict"}):
            hit = []                         # the conflict rule is off: the square is read as if nothing drawn stood there
        if hit:
            f, ov = max(hit, key=lambda x: x[1])
            if any(c["with"] == f.get("id") and math.dist(c["center"], (sq["center"][0], sq["center"][1])) <= 0.01
                   for c in conflicts):
                continue                    # the same square drawn twice over one place: one conflict (review pass 2 M1)
            row = dict(where(sq))
            row.update({"reason": (f"the square overlaps the drawn {f.get('type')} {f.get('id')} by {ov:.2f} m2: the "
                                   f"drawing's own {'stair' if f.get('type') == 'stair' else 'fixed equipment'} wins, the "
                                   f"column is not built (a conflict of two drawn things, for review)"),
                        "with": f.get("id"), "with_type": f.get("type"), "overlap_m2": round(ov, 3),
                        "evidence": [_ev(b, lid, sq, "vector", th["column_drawn_confidence"],
                                         f"a closed {sq['size'][0]:.2f} x {sq['size'][1]:.2f} m square"),
                                     (f.get("evidence") or [{}])[0]]})
            conflicts.append(row)
            continue
        if "structure" not in roles:
            near_txt = [t for pt, t in text_pts if poly.buffer(th["column_touch_m"]).intersects(pt)]
            if near_txt:
                from wenart.furniture import names as FN

                named = next((t for t in near_txt if FN.name_type(t)), None)
                candidates.append(dict(where(sq), rule="drawn_text", text=(named or near_txt[0])[:40], reason=(
                    f"the square holds or touches the drawn text '{(named or near_txt[0])[:40]}'"
                    f"{' (it names furniture)' if named else ''}: a labelled thing (unit, cupboard, fixture), not built as a "
                    f"column, listed for review")))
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
        if label is not None:
            off = _switched_off(RULE_KEYS[rule], b, log, {"level_id": lid, "entity": sq["id"], "why": rule})
            if off:
                skipped.append(dict(where(sq), reason=f"the rule {RULE_KEYS[rule]} is switched off ({off})"))
                continue
        inside = ground.intersection(poly).area / area if not ground.is_empty else 0.0
        out.append({"square": sq, "label": label, "rule": rule, "reason": reason, "stubs": stubs, "cover": cover,
                    "roles": sorted(roles), "inside": inside})
    # a grid: equal squares of one layer with no role, free of walls, that a structure ties (aligned on an axis line, and drawn
    # filled or hatched, or a place in an aligned set of distinct places); a set with no such tie is listed, never built (review S12, M1)
    for c in [c for c in out if c["label"] is None and c["inside"] < th["column_inside_min"]]:
        candidates.append(dict(where(c["square"]), rule="column_set", reason=(
            f"only {c['inside']:.0%} of the square lies in a room or a wall of the storey (under {th['column_inside_min']:.0%}): "
            f"outside the building, not built as a column, listed for review")))
        c["label"] = "outside"
    out = [c for c in out if c["label"] != "outside"]
    free = [c for c in out if c["label"] is None and c["cover"] <= th["column_free_cover_max"]]
    keep, done = [], set()
    for c in out:
        if id(c) in done:
            continue
        if c["label"] is not None:
            keep.append(c)
            continue
        sq = c["square"]
        same = [d for d in free if d["square"]["layer"] == sq["layer"]
                and abs(d["square"]["size"][0] - sq["size"][0]) <= th["column_size_tol"] * max(sq["size"])
                and abs(d["square"]["size"][1] - sq["size"][1]) <= th["column_size_tol"] * max(sq["size"])]
        if c not in free or len(same) < int(th["column_set_min"]):
            skipped.append(dict(where(sq), reason="a square whose layer says nothing, at no footprint corner and in no set "
                                                  "of equal squares: nothing ties it to a structure"))
            continue
        for d in same:
            done.add(id(d))
        tol = th["column_grid_tol_m"]
        aligned = [d for d in same if _shares_axis(d["square"], [e["square"] for e in same if e is not d], tol)]
        # a tie: a filled square, or a place in an aligned set of DISTINCT places (the inserts of one block are one place:
        # they repeat a symbol, they are not a grid); touching a wall ties nothing (cupboards and units touch walls)
        places = {("block", str(d["square"]["block"])) if d["square"]["block"] else ("stroke", d["square"]["id"])
                  for d in aligned}
        tied = list(aligned) if len(places) >= int(th["column_set_min"]) else [d for d in aligned if d["square"]["filled"]]
        label_txt = (f"{len(same)} equal {sq['size'][0]:.2f} x {sq['size'][1]:.2f} m squares free of the walls on one "
                     f"layer ({sq['layer']}), its name says nothing")
        if len(tied) >= int(th["column_set_min"]):
            off = _switched_off("column_set", b, log, {"level_id": lid, "entity": sq["id"], "why": "set"})
            for d in same:
                if d not in tied:
                    candidates.append(dict(where(d["square"]), rule="column_set", reason=(
                        f"{label_txt}: this one is not aligned on an axis line with another or is not filled: not built, "
                        f"listed for review")))
                elif off:
                    skipped.append(dict(where(d["square"]), reason=f"the rule column_set is switched off ({off})"))
                else:
                    d["label"], d["rule"] = "inferred", "column_set"
                    d["reason"] = (f"{label_txt}; {len(tied)} of them are aligned on an axis line and in "
                                   f"{len(places)} distinct places or filled: a column grid (could also be piers)")
                    keep.append(d)
        else:
            for d in same:
                candidates.append(dict(where(d["square"]), rule="column_set", reason=(
                    f"{label_txt}: {len(aligned)} aligned on an axis line in {len(places)} distinct place(s) "
                    f"(a set needs {int(th['column_set_min'])}; the inserts of one block are one place) and none filled: "
                    f"nothing ties them to a structure (ducts, nightstands, units, symbols look the same): not built, "
                    f"listed for review")))
    final = []
    for c in keep:
        if c["cover"] >= th["column_wall_covered_max"]:
            skipped.append(dict(where(c["square"]), reason=f"modelled whole by the walls ({c['cover']:.0%} of it in their bands)"))
            continue
        final.append(c)
    return {"columns": final, "skipped": skipped, "candidates": candidates, "conflicts": conflicts}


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
    return dict(got, columns=keep, skipped=skipped)


def _placement_gate(b: dict, lid: str, f: dict):
    """``gate(dx, dy)`` -> None when moving the drawn piece ``f`` by ``(dx, dy)`` passes the code checks every placement
    passes (``furniture.placer``: ``check_all`` on the room's pieces with its doors, windows, walls, columns and walkways), else
    the failed check as text. A move may break no check that held before (a drawn layout's own failures stay); a piece against
    a wall keeps its contact. None (no gate) when the room's checks cannot be built (review pass 2 R2)."""
    from wenart.furniture import placer as PLC

    room = next((r for r in b.get("rooms") or [] if r.get("id") == f.get("room_id") and r.get("level_id") == lid), None)
    if room is None:
        return None
    try:
        ctx = PLC.room_context(b, room)
        items = [g for g in b.get("furniture") or [] if g.get("level_id") == lid and g.get("room_id") == room["id"]
                 and g.get("build") is not False and str(g.get("type")) != "column"
                 and (g.get("footprint") or {}).get("center") and (g.get("footprint") or {}).get("size")]
        plist = [PLC.drawn_piece(g, i) for i, g in enumerate(items)]
        k = next(i for i, g in enumerate(items) if g is f)
        for i, pc in enumerate(plist):
            pc.index = i
        before = {(i, c) for i, chk in enumerate(PLC.check_all(plist, ctx)) for c in PLC.failed_checks(chk)}
    except Exception:  # noqa: BLE001 - a room whose checks cannot be built has no gate: the move is refused by the caller
        return None
    touch = ctx.ring.distance(plist[k].polygon()) <= PLC.WALL_TOUCH_M

    def gate(dx: float, dy: float) -> Optional[str]:
        import copy as _copy

        moved = _copy.copy(plist[k])
        moved.center = (moved.center[0] + dx, moved.center[1] + dy)
        if moved.planned_center is not None:
            moved.planned_center = (moved.planned_center[0] + dx, moved.planned_center[1] + dy)
        trial = list(plist)
        trial[k] = moved
        new = {(i, c) for i, chk in enumerate(PLC.check_all(trial, ctx)) for c in PLC.failed_checks(chk)} - before
        if new:
            i, c = sorted(new)[0]
            return f"{c} fails for {items[i].get('id')}"
        if touch and ctx.ring.distance(moved.polygon()) > PLC.WALL_TOUCH_M:
            return "the piece would leave the wall it stands against"
        return None

    return gate


def _clear_pieces(b: dict, lid: str, cols: list, th: dict) -> tuple:
    """Review S12 (R2 b): a drawn piece of furniture a column stands in is moved clear, by at most
    ``column_piece_move_max_m`` along its own axes (the smallest move that ends ``column_piece_margin_m`` from the column),
    when the new place is inside its room and clear of every other piece and column; it is then ``adjusted_by_ai`` (by code,
    rule ``column_clearance``) with its drawn footprint kept (CLAUDE.md: a drawn piece snapped by at most 0.5 m). Stairs and
    fixed equipment are never moved (the column is the conflict, see ``read``); flat or hung pieces are no obstacle.
    Returns ``(moved, left)``: the records of the moves and of the overlaps no move clears (listed; RC17 names them)."""
    from wenart import drawn as D
    from wenart.blender import columns as BC

    cps = []
    for c in cols:
        try:
            cps.append((c, Polygon(BC.footprint_polygon(c))))
        except (KeyError, TypeError, ValueError):
            continue
    if not cps:
        return [], []
    fixed = set(_fixed_types())
    rooms = {r["id"]: Polygon(r["polygon"]).buffer(0) for r in b.get("rooms") or [] if r.get("level_id") == lid
             and len(r.get("polygon") or []) >= 3}
    pieces = [(f, _rect(f["footprint"])) for f in b.get("furniture") or [] if f.get("level_id") == lid
              and f.get("build") is not False and (f.get("footprint") or {}).get("center")
              and (f.get("footprint") or {}).get("size") and str(f.get("type")) != "column"]
    pieces = [(f, p) for f, p in pieces if p is not None and not p.is_empty]
    moved, left = [], []
    for f, poly in pieces:
        if str(f.get("type")) in fixed or str(f.get("type")) in COLUMN_PASS_TYPES:
            continue
        hit = [(c, cp) for c, cp in cps if poly.intersection(cp).area >= th["column_piece_overlap_m2"]]
        if not hit:
            continue
        off = _switched_off("column_clearance", b, True, {"level_id": lid, "piece": f.get("id"), "why": "move"})
        if off:
            left.append({"piece": f["id"], "type": f.get("type"), "level_id": lid, "columns": [c["id"] for c, _ in hit],
                         "overlap_m2": round(sum(poly.intersection(cp).area for _c, cp in hit), 3),
                         "reason": f"the rule column_clearance is switched off ({off}): the drawn piece stays where it is drawn"})
            continue
        fp = f["footprint"]
        ang = math.radians(float(fp.get("rotation_deg") or 0.0))
        axes = [(math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))]
        room = rooms.get(f.get("room_id"))
        others = [p for g, p in pieces if g is not f and str(g.get("type")) not in COLUMN_PASS_TYPES]
        gate = _placement_gate(b, lid, f)
        best = None
        refused = None
        for ex, ey in axes:
            for sgn in (1.0, -1.0):
                step = 0.01
                t = step
                while t <= th["column_piece_move_max_m"] + 1e-9:
                    moved_poly = affinity.translate(poly, sgn * ex * t, sgn * ey * t)
                    if all(moved_poly.intersection(cp.buffer(th["column_piece_margin_m"])).area < 1e-9 for _c, cp in cps):
                        ok = (room is None or room.buffer(0.01).contains(moved_poly)) and \
                            all(moved_poly.intersection(o).area < th["column_piece_overlap_m2"] for o in others)
                        if ok:
                            # the code checks every placement passes (inside the room, no collision, clearances, door swings
                            # and windows free, walkways): a clear move that breaks one is no move, the next step is tried
                            why = gate(sgn * ex * t, sgn * ey * t) if gate else "the room's checks cannot be run"
                            if why is None:
                                if best is None or t < best[0]:
                                    best = (t, sgn * ex * t, sgn * ey * t)
                                break
                            refused = refused or why
                    t = round(t + step, 4)
        names = ", ".join(c["id"] for c, _ in hit)
        if best is None:
            left.append({"piece": f["id"], "type": f.get("type"), "level_id": lid, "columns": [c["id"] for c, _ in hit],
                         "overlap_m2": round(sum(poly.intersection(cp).area for _c, cp in hit), 3),
                         "reason": f"no move of at most {th['column_piece_move_max_m']:g} m along its axes clears the "
                                   f"column(s) {names} inside its room, clear of the other pieces and passing the placement "
                                   f"checks{' (' + refused + ')' if refused else ''}: the piece stays where it is drawn"})
            continue
        t, dx, dy = best
        before = {"footprint": {"center": list(fp["center"][:2]), "size": list(fp["size"][:2]),
                                "rotation_deg": fp.get("rotation_deg")}}
        D.keep_drawn(f, "footprint", copy.deepcopy(fp))
        fp["center"] = [round(fp["center"][0] + dx, 4), round(fp["center"][1] + dy, 4)]
        mine = {"by": "code", "rule": "column_clearance", "changed": before,
                "reason": (f"the drawn {f.get('type')} {f.get('id')} stood {poly.intersection(hit[0][1]).area:.2f} "
                           f"m2 in the drawn column {names}: moved {t:.2f} m clear of it, inside its room "
                           f"(at most {th['column_piece_move_max_m']:g} m)")}
        earlier = f.get("adjusted_by_ai")
        if isinstance(earlier, dict) and earlier:
            # an earlier adjustment of the piece stays: its record keeps its rule and changes, ours is appended (pass 2 M4)
            changed = dict(mine["changed"], **(earlier.get("changed") if isinstance(earlier.get("changed"), dict) else {}))
            f["adjusted_by_ai"] = dict(earlier, changed=changed,
                                       rules=list(earlier.get("rules") or [earlier.get("rule")]) + [mine["rule"]],
                                       reason=f"{earlier.get('reason') or ''}; {mine['reason']}".lstrip("; "))
        else:
            f["adjusted_by_ai"] = mine
        moved.append({"piece": f["id"], "type": f.get("type"), "level_id": lid, "columns": [c["id"] for c, _ in hit],
                      "moved_m": round(t, 3), "from": before["footprint"]["center"], "to": fp["center"]})
    return moved, left


def apply(build, drawn_by_level: dict, texts_by_level: Optional[dict] = None) -> dict:
    """The rule of the module docstring on a building (in place): ``building.columns`` and the record
    ``level_inference.columns``. A level read twice (the same entity on the same place) gets its columns once."""
    b = build.building
    th = thresholds()
    rec = {"rule": RULE, "thresholds": {k: th[k] for k in ("column_side_m", "column_aspect_max")}, "items": [],
           "skipped": [], "candidates": [], "conflicts": [], "moved_pieces": [], "piece_overlaps": [], "levels": {}}
    items = list(b.get("columns") or [])
    have = {(c.get("level_id"), tuple(round(v, 2) for v in (c.get("footprint") or {}).get("center", ()))) for c in items}
    for lid in sorted(drawn_by_level, key=lambda k: (len(k), k)):
        drawn = drawn_by_level[lid]
        if drawn is None or not any(lv["id"] == lid for lv in b.get("levels") or []):
            continue
        got = read(b, lid, drawn, th, log=True, texts=(texts_by_level or {}).get(lid))
        got = _inside_footprint(b, lid, got, th)
        rec["skipped"] += got["skipped"]
        rec["candidates"] += got.get("candidates") or []
        rec["conflicts"] += got.get("conflicts") or []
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
        moved, left = _clear_pieces(b, lid, [c for c in items if c["level_id"] == lid], th)
        rec["moved_pieces"] += moved
        rec["piece_overlaps"] += left
        rec["levels"][lid] = {"columns": made, "squares": len(squares(drawn, th))}
    rec["items"] = [c["id"] for c in items]
    rec["inferred"] = [{"id": c["id"], "level_id": c["level_id"], "rule": c["inference"]["rule"],
                        "reason": c["inference"]["reason"]} for c in items if c.get("inferred")]
    from wenart.schema import contracts as K

    K.enforce([p for i, c in enumerate(items) for p in K.check_column(c, f"columns/{i} {c.get('id')}")]
              + K.check_columns_record(rec, "level_inference/columns"), "ingest.columns")
    if items:
        b["columns"] = items
    li = b.setdefault("level_inference", {})
    if isinstance(li, dict) and (items or rec["skipped"] or rec["candidates"] or rec["conflicts"]):
        li["columns"] = rec
    if items:
        n_inf = sum(1 for c in items if c.get("inferred"))
        build.warn(f"columns: {len(items)} drawn column(s) built ({n_inf} inferred)")
    if rec["conflicts"]:
        build.warn(f"columns: {len(rec['conflicts'])} drawn square(s) overlap a drawn stair or fixed equipment: not built "
                   f"({', '.join(c['entity'] for c in rec['conflicts'][:6])})")
    if rec["candidates"]:
        build.warn(f"columns: {len(rec['candidates'])} square(s) of a possible column set have no structural tie: not built, "
                   f"listed for review")
    if rec["moved_pieces"]:
        build.warn(f"columns: {len(rec['moved_pieces'])} drawn piece(s) moved clear of a column (adjusted_by_ai): "
                   f"{', '.join(m['piece'] for m in rec['moved_pieces'][:6])}")
    if rec["piece_overlaps"]:
        build.warn(f"columns: {len(rec['piece_overlaps'])} drawn piece(s) stand in a column and no move clears them: "
                   f"{', '.join(m['piece'] for m in rec['piece_overlaps'][:6])}")
    return rec
