"""The openings an elevation draws, matched to the plan's openings of that facade (structure round S14, 17 Dec 2026).

What:
1. ``split_views(region)``: a region that holds several titled views (real13's r2: four elevations, each with its title) is cut
   at the midpoints between its titles, one sub-region per view with its own title, so every view has its side, its left end
   and its own openings (``exterior.facade_of`` reads each view). A region with one title (or none) is returned whole.
2. ``match(b)`` (``apply(build)`` calls it): for each elevation of ``facade.elevations`` that knows the walls facing its side
   (``plan_check.walls``) and its viewing bearing, the plan openings of those walls are projected along the facade (the
   viewer's right) and paired with the elevation's openings of the same storey band by their x position: the offset between
   the two frames is the one that pairs the most openings, within ``x_tol_m``. A pair gives the plan opening its height and
   sill from the elevation (``size_from_elevation``: the elevation's frame is the window and its trim, so the trim, half of
   the elevation's extra width, is taken off both sides), unless a size tag gave them (``size_from_tag`` wins) or the drawing
   gave them. An elevation opening no plan opening pairs with, on a facing wall that has no opening there, is a finding
   (``shopfront`` for a wide opening at a floor, else ``opening_missing_in_plan``) and is built (``inferred``, a fixed pane
   or a window, ``adjusted_by_ai`` rule ``elevation_opening_missing_in_plan``) unless ``build_missing`` is off.

Why: real13's windows were built 1.20 m high on a 0.90 m sill whatever the elevations draw, and the shop floor's east
shopfronts, drawn on the east elevation, are no opening of the plan. The facade's elevation was only counted
(``to_building.plan_check``), never used.

How: pure geometry on the building JSON and the elevation records (no AI, no word of a language or a project). The
thresholds are the ``elevation_match:`` block of ``wenart/defaults.yaml`` (``params()``; ``BUILTIN`` is its copy, pinned by a
test). A model's reading of the facade, when one exists, enters through the same records.
"""
from __future__ import annotations

import copy
import dataclasses
import math
from typing import Optional

RULE_SIZE = "elevation_size"
RULE_MISSING = "elevation_opening_missing_in_plan"
KIND_SHOP = "shopfront"
KIND_MISSING = "opening_missing_in_plan"

BUILTIN = {
    "title_height_ratio": 1.5,     # a view's title letters are this many times the region's median text height
    "x_tol_m": 0.35,               # a plan opening and an elevation opening this close along the facade are one
    "calibrate_share": 0.5,        # the plan openings that must pair before the elevation is trusted on this facade
    "pairs_min": 2,                # ... and at least this many pairs
    "trim_max_m": 0.35,            # the trim the elevation draws round a window: at most this each side
    "height_min_m": 0.3,           # an elevation opening lower than this gives no size
    "band_margin_m": 0.1,          # an elevation opening belongs to a storey when its middle lies in the storey's band grown by this
    "shop_min_w_m": 1.8,           # a missing opening this wide at a floor is a shopfront
    "shop_sill_max_m": 0.3,        # ... whose sill is at most this over the floor
    "missing_min_w_m": 0.6,        # a missing opening narrower than this is not built
    "missing_door_max_w_m": 1.3,   # ... and at most this wide; a wider door-kind opening is a question, never a fixed pane
    "wall_margin_m": 0.1,          # a missing opening needs this much wall at either end
    "carrier_depth_tol_m": 0.3,    # outer walls this close in depth to the first one the view sees are all first (two carriers: a question)
    "build_missing": True,         # build the missing openings (inferred); False only lists them
    "north_depth_m": 3.0,          # no north arrow: the outer walls within this of the building's extreme towards a side face that side
    "north_angle_deg": 20.0,       # ... and their normals lie within this of it
    "north_gain": 1.5,             # ... the best of the four north hypotheses must pair this many times the second's openings
    "floor_sill_m": 0.05,          # an elevation opening whose sill is within this of its storey's floor reaches the floor
    "ceiling_default_m": 3.0,      # a storey with no ceiling height is this high ...
    "top_band_extra_m": 0.3,       # ... and the top storey's band reaches this far over its ceiling
    "door_min_w_m": 0.7,           # a door the elevation draws and the plan has not is built at this width at least ...
    "confidence_size": 0.7,        # confidence of a size an elevation gave a plan opening
    "confidence_missing": 0.6,     # confidence of an opening built from an elevation alone
}


def _block() -> dict:
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        return (yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("elevation_match") or {}
    except (ImportError, OSError, ValueError):
        return {}


def params() -> dict:
    """``BUILTIN`` over defaults.yaml's ``elevation_match:`` block."""
    out = copy.deepcopy(BUILTIN)
    out.update({k: v for k, v in _block().items() if k in BUILTIN})
    return out


# ------------------------------------------------------------------------------------------------------------ the views
def split_views(region, p: Optional[dict] = None) -> list:
    """The views of an elevation region (module docstring, 1): ``[region]`` when it holds fewer than two titles that name a
    side, else one sub-region per title (id ``<region>.<side>``), its entities and texts those whose middle lies between the
    midpoints to the neighbouring titles, ``title`` its own."""
    from wenart.sheets import exterior as EX

    p = p or params()
    texts = list(getattr(region, "texts", None) or [])
    heights = sorted(float(t.height) for t in texts if getattr(t, "height", None))
    if not heights:
        return [region]
    med = heights[len(heights) // 2]
    titles = [t for t in texts if EX.side_of(t.text) and float(t.height or 0) >= float(p["title_height_ratio"]) * med]
    if len({EX.side_of(t.text) for t in titles}) < 2:
        return [region]
    titles.sort(key=lambda t: t.box[0])
    cx = [(t.box[0] + t.box[2]) / 2.0 for t in titles]
    cuts = [-math.inf] + [(a + b) / 2.0 for a, b in zip(cx, cx[1:])] + [math.inf]
    out = []
    for k, t in enumerate(titles):
        lo, hi = cuts[k], cuts[k + 1]
        ents = [e for e in region.ents if e.strokes and lo <= 0.5 * (e.box[0] + e.box[2]) < hi]
        if not ents:
            continue
        tx = [q for q in texts if lo <= 0.5 * (q.box[0] + q.box[2]) < hi]
        gb = (min(e.box[0] for e in ents), min(e.box[1] for e in ents), max(e.box[2] for e in ents), max(e.box[3] for e in ents))
        out.append(dataclasses.replace(region, id=f"{region.id}.{EX.side_of(t.text)}", ents=ents, texts=tx, geometry_box=gb, box=gb,
                                       title={"text": t.text}, title_txt=t))
    return out or [region]


def to_parent(rec, view_id: str, parent_id: str, view: Optional[str]):
    """Write the drawn region's id, not the view's, into a record read from view ``view_id`` of region ``parent_id`` (in place; review R8): a
    later stage looks regions up by their ``sheets.json`` id, so a view is a ``view`` field (its side word) beside the region id. Every
    ``region`` / ``region_id`` equal to ``view_id`` becomes ``parent_id``; a dict that held it gains ``view``. Returns ``rec``."""
    if view_id == parent_id:
        return rec
    if isinstance(rec, dict):
        hit = False
        for k in ("region", "region_id"):
            if rec.get(k) == view_id:
                rec[k], hit = parent_id, True
        if hit:
            rec["view"] = view
        for v in rec.values():
            to_parent(v, view_id, parent_id, view)
    elif isinstance(rec, list):
        for v in rec:
            to_parent(v, view_id, parent_id, view)
    return rec


# ------------------------------------------------------------------------------------------------------------- the match
def _along(bearing_deg: float) -> tuple:
    """The viewer's right along the facade: the viewer looks along ``bearing_deg`` (towards the building), so the right hand is
    the bearing turned by minus 90 degrees."""
    a = math.radians(bearing_deg)
    return math.sin(a), -math.cos(a)


def _levels(b: dict, p: Optional[dict] = None) -> list:
    p = p or params()
    base = [lv for lv in b.get("levels") or [] if not lv.get("base_level_id")]
    base.sort(key=lambda lv: float(lv.get("elevation") or 0.0))
    out = []
    for k, lv in enumerate(base):
        lo = float(lv.get("elevation") or 0.0)
        hi = float(base[k + 1]["elevation"]) if k + 1 < len(base) else lo + float(lv.get("ceiling_height") or p["ceiling_default_m"]) + float(p["top_band_extra_m"])
        out.append((lv, lo, hi))
    return out


def _band(e: dict, lo: float, hi: float, margin: float) -> list:
    return [q for q in e.get("positions_m") or [] if q.get("sill") is not None and q.get("head") is not None
            and lo - margin <= (float(q["sill"]) + float(q["head"])) / 2.0 <= hi + margin]


def _pair(xs: list, ps: list, offset: float, tol: float) -> list:
    """Nearest pairs first, one each: ``[(plan opening, elevation opening, distance)]``."""
    cands = sorted(((abs(x + offset - float(q["x"])), i, j) for i, (x, _o) in enumerate(xs) for j, q in enumerate(ps)
                    if abs(x + offset - float(q["x"])) <= tol), key=lambda c: c[0])
    used_i, used_j, out = set(), set(), []
    for d, i, j in cands:
        if i in used_i or j in used_j:
            continue
        used_i.add(i)
        used_j.add(j)
        out.append((xs[i][1], ps[j], d))
    return out


def _plan_xs(b: dict, lid: str, walls: set, u: tuple) -> list:
    return [(o["center"][0] * u[0] + o["center"][1] * u[1], o) for o in b.get("openings") or []
            if o.get("level_id") == lid and o.get("wall_id") in walls and o.get("type") in ("window", "door", "opening")
            and o.get("center") is not None and not o.get("virtual")]


def _keep(o: dict, field: str) -> None:
    from wenart.drawn import keep_drawn

    keep_drawn(o, field, o.get(field))


def _apply_size(o: dict, q: dict, lo: float, dist: float, e: dict, p: dict, b: Optional[dict] = None, conflict=None) -> Optional[dict]:
    """The elevation opening ``q``'s size on plan opening ``o`` (module docstring, 2), or None when it does not apply."""
    if (o.get("type") not in ("window", "opening") or o.get("size_from_elevation")
            or (o.get("size_from_tag") and not (o["size_from_tag"].get("doubtful") if isinstance(o["size_from_tag"], dict) else False))):
        return None                                   # a size tag gave it (a doubtful tag gave nothing: the elevation may)
    listed = [x for x in (o.get("assumed") or [])] if isinstance(o.get("assumed"), (list, tuple)) else []
    if o.get("height") is not None and "height" not in listed:
        return None                                   # the drawing gave the height
    hq = float(q["head"]) - float(q["sill"])
    if hq < float(p["height_min_m"]):
        return None
    wq = float(q.get("width") or 0.0)
    wp = float(o.get("width") or 0.0)
    trim = min(float(p["trim_max_m"]), max(0.0, (wq - wp) / 2.0)) if wp > 0 else 0.0
    sill_e = float(q["sill"]) - lo
    at_floor = sill_e <= float(p["floor_sill_m"])
    sill = 0.0 if at_floor else sill_e + trim
    height = hq - trim * (1 if at_floor else 2)
    if height < float(p["height_min_m"]):
        return None
    before = {"height": o.get("height"), "sill_height": o.get("sill_height")}
    _keep(o, "height")
    _keep(o, "sill_height")
    o["height"], o["sill_height"] = round(height, 3), round(sill, 3)
    o["assumed"] = [x for x in listed if x not in ("height", "sill_height")]
    src = f"elevation {e.get('region_id')} ({e.get('side')})"
    o["height_source"] = o["sill_height_source"] = src
    orient = dict(e.get("orientation") or {})
    guessed = bool(orient.get("guessed"))
    ev = {"file": next((x.get("file") for x in o.get("evidence") or [] if isinstance(x, dict) and x.get("file")), "") or "elevation",
          "method": "inferred" if guessed else "vector", "confidence": float(p["confidence_size"]), "rule": RULE_SIZE, "entity": q.get("entity"),
          "region_id": e.get("region_id"), "view": e.get("view"),
          "note": f"the elevation draws an opening {wq:.2f} x {hq:.2f} m ({dist:.2f} m from it along the facade), trim {trim:.2f} m each side"
                  + ("; the side of this view was placed by the north hypothesis (side guessed)" if guessed else "")}
    if orient:
        ev["orientation"] = orient
    o.setdefault("evidence", []).append(ev)
    o["size_from_elevation"] = {"region_id": e.get("region_id"), "side": e.get("side"), "entity": q.get("entity"), "x": q.get("x"),
                                "elevation_width": round(wq, 3), "elevation_sill_z": q.get("sill"), "elevation_head_z": q.get("head"),
                                "trim_m": round(trim, 3), "height": o["height"], "sill": o["sill_height"], "distance": round(dist, 3),
                                "rule": RULE_SIZE, "before": before, "evidence": list(q.get("evidence") or [])[:2]}
    if orient:
        o["size_from_elevation"]["orientation"] = orient
        o["size_from_elevation"]["side_guessed"] = guessed
        if guessed:
            o["height_source"] = o["sill_height_source"] = src + " (side guessed)"
    if b is not None:
        from wenart.ingest import tag_binding as TBN

        over = TBN.cap_to_wall(b, o, conflict, f"elevation {e.get('region_id')} ({e.get('side')})")
        if over:
            o["size_from_elevation"].update(height_built=o["height"], sill_built=o["sill_height"])
    return o["size_from_elevation"]


def _missing_row(e: dict, lid: str, q: dict, lo: float, p: dict) -> dict:
    wq, sill_e = float(q.get("width") or 0.0), float(q["sill"]) - lo
    kind = KIND_SHOP if (wq >= float(p["shop_min_w_m"]) and sill_e <= float(p["shop_sill_max_m"])) else KIND_MISSING
    return {"kind": kind, "level_id": lid, "region_id": e.get("region_id"), "view": e.get("view"), "side": e.get("side"), "x": q.get("x"),
            "width": round(wq, 3), "sill": round(sill_e, 3), "head": round(float(q["head"]) - lo, 3), "elevation_kind": q.get("kind"),
            "entity": q.get("entity"), "entities": sorted({v for v in [q.get("entity"), *(q.get("sides") or {}).values()] if v}),
            "evidence": list(q.get("evidence") or [])[:2], "built": None, "not_built": None}


def _outer_walls(b: dict) -> set:
    """The outer walls of every level (pure): a wall flagged ``exterior``, or one with a room on one side and the outside, a balcony or a
    light well on the other (``completion.Level.kind_at``, the probe the glazed bay uses). A partition has a room on both sides."""
    from wenart.ingest import completion as CP
    from wenart.ingest import tag_binding as TBN

    out, levels = set(), {}
    for w in b.get("walls") or []:
        if not (w.get("start") and w.get("end")):
            continue
        if w.get("exterior"):
            out.add(w["id"])
            continue
        axis = TBN._axis(w)
        if axis is None:
            continue
        lid = w.get("level_id")
        try:
            if lid not in levels:
                levels[lid] = CP.Level(b, lid, [])
            (ax, ay), (ux, uy), ln = axis
            c = (ax + ux * ln / 2.0, ay + uy * ln / 2.0)
            r = float(w.get("thickness") or 0.2) / 2.0 + CP.PROBE_M
            kinds = [levels[lid].kind_at((c[0] - k * uy * r, c[1] + k * ux * r), "") for k in (1, -1)]
        except Exception:  # noqa: BLE001 - a level that cannot be probed keeps the wall's own flag
            continue
        if kinds.count("room") == 1 and any(k in TBN.FACADE_SIDES for k in kinds):
            out.add(w["id"])
    return out


def _carriers(b: dict, row: dict, wall_ids: set, u: tuple, offset: float, p: dict) -> tuple:
    """``(walls, why)``: the outer wall the elevation can see at the missing opening's place, and why none carries it (pure). The
    viewer looks along ``d`` (towards the building); of the outer walls of ``row``'s level among ``wall_ids`` whose span holds the
    opening's middle, the first one along ``d`` is the wall seen (walls within ``carrier_depth_tol_m`` of it are all first); a wall
    behind it (a courtyard, a light well, a recess) is never a carrier. The seen wall carries the opening when it holds it with the
    margin and has no plan opening there; when it has one, nothing is built (``why`` names it)."""
    x, w, m = float(row["x"]) - offset, float(row["width"]), float(p["wall_margin_m"])
    d = (-u[1], u[0])
    seen = []
    for wall in b.get("walls") or []:
        if wall.get("id") not in wall_ids or wall.get("level_id") != row["level_id"] or not wall.get("start"):
            continue
        (ax, ay), (bx, by) = wall["start"][:2], wall["end"][:2]
        s0, s1 = ax * u[0] + ay * u[1], bx * u[0] + by * u[1]
        if not min(s0, s1) <= x <= max(s0, s1):
            continue
        f = 0.0 if abs(s1 - s0) < 1e-9 else (x - s0) / (s1 - s0)
        seen.append(((ax + f * (bx - ax)) * d[0] + (ay + f * (by - ay)) * d[1], wall, (s0, s1)))
    if not seen:
        return [], None
    first = min(t[0] for t in seen)
    out, why = [], None
    for depth, wall, (s0, s1) in sorted(seen, key=lambda t: t[0]):
        if depth > first + float(p["carrier_depth_tol_m"]):
            continue
        if not (min(s0, s1) + m <= x - w / 2.0 and x + w / 2.0 <= max(s0, s1) - m):
            why = f"the wall seen there, {wall['id']}, is too short to hold it"
            continue
        if any(o.get("wall_id") == wall["id"] and o.get("center") is not None
               and abs((o["center"][0] * u[0] + o["center"][1] * u[1]) - x) < (float(o.get("width") or 0.0) + w) / 2.0
               for o in b.get("openings") or []):
            why = f"the wall seen there, {wall['id']}, already has an opening of the plan there: a reader question, nothing built"
            continue
        out.append(wall)
    return out, (None if out else why)


def _build_missing(b: dict, row: dict, wall_ids: set, u: tuple, offset: float, p: dict, next_id, orient: dict, conflict=None,
                   removed: Optional[list] = None) -> Optional[dict]:
    """The opening of a ``missing`` row, built on the one outer wall of its level that can carry it; None (and ``row["not_built"]`` says
    why) when the side was guessed, the opening is too narrow, a door-kind opening is wider than a door, no outer wall or more than one
    carries it. A door-kind opening is built as a door, anything else as a fixed window (a shopfront pane when wide and at the floor)."""
    w = float(row["width"])
    door = row["elevation_kind"] == "door"
    if orient.get("guessed"):
        row["not_built"] = "the side of this view was placed by the north hypothesis (a guess): a reader question, not built"
        return None
    if w < float(p["missing_min_w_m"]):
        row["not_built"] = f"narrower than {float(p['missing_min_w_m']):.2f} m"
        return None
    if door and not float(p["door_min_w_m"]) <= w <= float(p["missing_door_max_w_m"]):
        row["not_built"] = "a door the elevation draws outside the door width range: a reader question, never a fixed pane"
        return None
    cars, why = _carriers(b, row, wall_ids & _outer_walls(b), u, offset, p)
    if len(cars) != 1:
        row["not_built"] = (why or "no outer wall of this side carries it" if not cars else
                            f"{len(cars)} outer walls could carry it ({', '.join(c['id'] for c in cars)}): a reader question")
        row["carriers"] = [c["id"] for c in cars]
        return None
    wall = cars[0]
    x = float(row["x"]) - offset
    (ax, ay), (bx, by) = wall["start"][:2], wall["end"][:2]
    s0, s1 = ax * u[0] + ay * u[1], bx * u[0] + by * u[1]
    f = 0.0 if abs(s1 - s0) < 1e-9 else (x - s0) / (s1 - s0)
    centre = [round(ax + f * (bx - ax), 4), round(ay + f * (by - ay), 4)]
    for r in removed or []:
        if r["level"] == row["level_id"] and math.dist(centre, r["place"]) <= float(r["tol"]):
            row["removed_by"] = {k: r[k] for k in ("decision", "model", "round", "reason")}
            row["not_built"] = f"removed by the reader's decision {r['decision']}: {r['reason']} (not built again)"
            return None
    sill, head = float(row["sill"]), float(row["head"])
    shop = row["kind"] == KIND_SHOP
    kind = "door" if door else "window"
    oid = next_id(kind, row["level_id"])
    view = f"{row['region_id']}" + (f" view {row['view']}" if row.get("view") else "")
    reason = (f"the {row['side']} elevation ({view}) draws {'a door' if door else 'an opening'} {w:.2f} m wide, sill {sill:.2f} m, head {head:.2f} m "
              f"over {row['level_id']}'s floor at {x:.2f} m along the facade; no opening of the plan stands there and {wall['id']} (the one outer "
              f"wall facing that side that can carry it) has none: {'a door' if door else 'a shopfront pane' if shop else 'a window'} (inferred)")
    ev0 = (row.get("evidence") or [{}])[0]
    ev = {"file": ev0.get("file") or "elevation", "page": ev0.get("page"), "method": "inferred", "confidence": float(p["confidence_missing"]),
          "rule": RULE_MISSING, "entity": row["entity"], "entities": row.get("entities"), "region_id": row["region_id"], "view": row.get("view"),
          "orientation": dict(orient), "note": reason}
    o = {"id": oid, "type": kind, "level_id": row["level_id"], "wall_id": wall["id"], "center": centre, "width": round(w, 3),
         "height": round(head - sill, 3), "sill_height": round(sill, 3), "swing_side": None, "status": "unverified", "inferred": True,
         "doubtful": True, "assumed": ["swing_side"] if door else [],
         "height_source": f"elevation {row['region_id']}", "sill_height_source": f"elevation {row['region_id']}",
         **({"operation": "swing", "operation_source": "assumed"} if door else
            {"operation": "fixed", "operation_source": "assumed", **({"type_raw": KIND_SHOP, "shopfront": True} if shop else {})}),
         "size_from_elevation": {"region_id": row["region_id"], "view": row.get("view"), "side": row["side"], "entity": row["entity"],
                                 "entities": row.get("entities"), "x": row["x"], "elevation_width": w, "height": round(head - sill, 3),
                                 "sill": round(sill, 3), "rule": RULE_MISSING, "orientation": dict(orient)},
         "evidence": [ev], "adjusted_by_ai": {"by": "code", "rule": RULE_MISSING, "reason": reason, "changed": {"added": [None, oid]}}}
    b.setdefault("openings", []).append(o)
    from wenart.ingest import tag_binding as TBN

    TBN.cap_to_wall(b, o, conflict, f"elevation {row['region_id']} ({row['side']})")
    return o


def _fit_pairs(b: dict, e: dict, walls: set, bearing: float, levels: list, p: dict) -> tuple:
    """(pairs, plan openings) of the best offset of view ``e`` on facing walls ``walls`` seen along ``bearing`` (pure)."""
    u = _along(float(bearing))
    per = []
    for lv, lo, hi in levels:
        xs, ps = _plan_xs(b, lv["id"], walls, u), _band(e, lo, hi, float(p["band_margin_m"]))
        if xs and ps:
            per.append((xs, ps))
    cand = sorted({round(float(q["x"]) - x, 3) for xs, ps in per for x, _o in xs for q in ps})
    best = max((sum(len(_pair(xs, ps, d, float(p["x_tol_m"]))) for xs, ps in per) for d in cand), default=0)
    return best, sum(len(_plan_xs(b, lv["id"], walls, u)) for lv, _lo, _hi in levels)


def _facing_walls(b: dict, normal: float, p: dict, outer: Optional[set] = None) -> set:
    """The outer walls of each base level that face ``normal`` (degrees ccw from +X) near the building's extreme that way (pure): a wall
    whose own normal is within ``north_angle_deg`` of it, standing within ``north_depth_m`` of the level's walls' extreme along it.
    A partition is never a facing wall (``outer``: ``_outer_walls``)."""
    outer = _outer_walls(b) if outer is None else outer
    nx, ny = math.cos(math.radians(normal)), math.sin(math.radians(normal))
    out = set()
    for lv in b.get("levels") or []:
        if lv.get("base_level_id"):
            continue
        ws = [w for w in b.get("walls") or [] if w.get("level_id") == lv["id"] and w.get("start") and w.get("end")]
        if not ws:
            continue
        top = max(max(w["start"][0] * nx + w["start"][1] * ny, w["end"][0] * nx + w["end"][1] * ny) for w in ws)
        for w in ws:
            if w["id"] not in outer:
                continue
            dx, dy = w["end"][0] - w["start"][0], w["end"][1] - w["start"][1]
            n = math.hypot(dx, dy)
            if n < 1e-9:
                continue
            c = abs(-dy / n * nx + dx / n * ny)
            if math.degrees(math.acos(min(1.0, c))) > float(p["north_angle_deg"]):
                continue
            at = ((w["start"][0] + w["end"][0]) / 2.0) * nx + ((w["start"][1] + w["end"][1]) / 2.0) * ny
            if at >= top - float(p["north_depth_m"]):
                out.add(w["id"])
    return out


def _north_guess(b: dict, elevs: list, levels: list, p: dict) -> dict:
    """No north arrow, so a view titled by a compass side has no walls to face (``plan_check`` None): the four hypotheses (the plan's
    up is north, east, south or west) are each measured by how many plan openings of the outer facing walls pair with the openings the
    views that calibrate on them draw; the best is taken when it pairs ``north_gain`` times the second's (else the views stay
    unplaced). ``decided_by`` code, ``margin`` the best's pairs over the second's, ``guessed`` true: nothing is built on such a side. Pure."""
    from wenart.sheets import exterior as EX

    todo = [k for k, e in enumerate(elevs) if e.get("positions_m") and e.get("side") in EX.COMPASS_DEG
            and not ((e.get("plan_check") or {}).get("walls") and e.get("view_bearing_deg") is not None)]
    if not todo:
        return {}
    outer = _outer_walls(b)
    results = []
    for north in (0.0, 90.0, 180.0, 270.0):
        views, pairs = {}, 0
        for k in todo:
            normal = EX.normal_deg(elevs[k]["side"], north)
            walls = _facing_walls(b, normal, p, outer)
            if not walls:
                continue
            bearing = (normal + 180.0) % 360.0
            n, total = _fit_pairs(b, elevs[k], walls, bearing, levels, p)
            if n < int(p["pairs_min"]) or n < float(p["calibrate_share"]) * total:
                continue                              # a view that would not be trusted on these walls scores nothing
            views[k] = (walls, bearing)
            pairs += n
        results.append((pairs, north, views))
    results.sort(key=lambda r: -r[0])
    top, second = results[0], results[1]
    if top[0] < int(p["pairs_min"]) or top[0] < float(p["north_gain"]) * max(second[0], 1):
        return {}
    return {"north": top[1], "pairs": top[0], "second_pairs": second[0], "views": top[2],
            "candidates": [{"north": r[1], "pairs": r[0]} for r in results],
            "orientation": {"decided_by": "code", "rule": "north_hypothesis", "north_deg": top[1], "pairs": top[0],
                            "second_pairs": second[0], "margin": round(top[0] / second[0], 3) if second[0] else None, "guessed": True}}


def match(b: dict, next_id=None, p: Optional[dict] = None, conflict=None, removed: Optional[list] = None) -> list:
    """The rows of ``level_inference.elevation_openings`` (module docstring, 2); the plan openings change in place."""
    p = p or params()
    rows = []
    levels = _levels(b, p)
    elevs = (b.get("facade") or {}).get("elevations") or []
    guess = _north_guess(b, elevs, levels, p)
    for k, e in enumerate(elevs):
        walls = set(((e.get("plan_check") or {}).get("walls")) or [])
        bearing = e.get("view_bearing_deg")
        orient = {"decided_by": "north_arrow", "guessed": False}
        if (not walls or bearing is None) and k in guess.get("views", {}):
            walls, bearing = guess["views"][k]
            orient = dict(guess["orientation"])
        if not walls or bearing is None or not e.get("positions_m"):
            continue
        e["orientation"] = orient
        u = _along(float(bearing))
        per = []
        for lv, lo, hi in levels:
            xs, ps = _plan_xs(b, lv["id"], walls, u), _band(e, lo, hi, float(p["band_margin_m"]))
            if xs or ps:
                per.append((lv, lo, hi, xs, ps))
        cand = sorted({round(float(q["x"]) - x, 3) for _lv, _lo, _hi, xs, ps in per for x, _o in xs for q in ps})
        best = None
        for d in cand:
            n = sum(len(_pair(xs, ps, d, float(p["x_tol_m"]))) for _lv, _lo, _hi, xs, ps in per)
            if best is None or n > best[0]:
                best = (n, d)
        total = sum(len(xs) for _lv, _lo, _hi, xs, _ps in per)
        row = {"region_id": e.get("region_id"), "view": e.get("view"), "side": e.get("side"), "walls": sorted(walls), "plan_openings": total,
               "offset_m": None, "calibrated": False, "matched": [], "missing_in_plan": [], "not_drawn": [], "orientation": orient}
        if orient.get("guessed"):
            row["north_candidates"] = guess.get("candidates")
        rows.append(row)
        if best is None or best[0] < int(p["pairs_min"]) or best[0] < float(p["calibrate_share"]) * total:
            row["note"] = (f"{0 if best is None else best[0]} of {total} plan openings pair with the elevation's: it is not trusted on "
                           f"this facade")
            continue
        pairs_all = [(lv, lo, _pair(xs, ps, best[1], float(p["x_tol_m"]))) for lv, lo, _hi, xs, ps in per]
        offs = sorted(float(q["x"]) - (o["center"][0] * u[0] + o["center"][1] * u[1]) for _lv, _lo, pr in pairs_all for o, q, _d in pr)
        offset = offs[len(offs) // 2]
        row.update(offset_m=round(offset, 3), calibrated=True)
        for lv, lo, hi, xs, ps in per:
            prs = _pair(xs, ps, offset, float(p["x_tol_m"]))
            paired_o = {id(o) for o, _q, _d in prs}
            paired_q = {id(q) for _o, q, _d in prs}
            for o, q, d in prs:
                got = _apply_size(o, q, lo, d, e, p, b, conflict)
                row["matched"].append({"opening": o["id"], "level_id": lv["id"], "x_plan": round(o["center"][0] * u[0] + o["center"][1] * u[1], 3),
                                       "x_elevation": q.get("x"), "distance": round(d, 3), "applied": bool(got),
                                       "height": got and got["height"], "sill": got and got["sill"]})
            row["not_drawn"] += [o["id"] for _x, o in xs if id(o) not in paired_o]
            for q in ps:
                if id(q) in paired_q:
                    continue
                m = _missing_row(e, lv["id"], q, lo, p)
                m["id"] = f"elm_{len(rows):02d}_{len(row['missing_in_plan']) + 1:03d}"
                m["orientation"] = orient
                if p.get("build_missing") and next_id is not None:
                    made = _build_missing(b, m, walls, u, offset, p, next_id, orient, conflict, removed)
                    if made is not None:
                        m["built"] = made["id"]
                elif next_id is None or not p.get("build_missing"):
                    m["not_built"] = "building is off" if not p.get("build_missing") else "listed only: no id source"
                row["missing_in_plan"].append(m)
    return rows


def apply(build) -> list:
    """The pipeline's step after the size tags (``completion.complete``): ``match`` on the building, the rows in
    ``level_inference.elevation_openings``, every size or opening it set listed in the warnings and the completions."""
    b = build.building
    removed = []
    try:
        from wenart.ingest import agent_reading as AGR

        removed = AGR.opening_removals(AGR.load(b.get("project"), getattr(build, "out_dir", None), getattr(build, "agent_pins", None), b, None))
    except Exception as exc:  # noqa: BLE001 - the reader's file never stops the reading
        build.warn(f"the reasoning reader's removals were not read ({type(exc).__name__}: {str(exc)[:120]})")
    try:
        rows = match(b, lambda kind, lid: build.ids.next(kind, lid), conflict=getattr(build, "conflict", None), removed=removed)
    except Exception as exc:  # noqa: BLE001 - logged: the plan's openings stay as read
        build.warn(f"elevation openings not matched to the plan ({type(exc).__name__}: {str(exc)[:160]})")
        return []
    if rows:
        b.setdefault("level_inference", {})["elevation_openings"] = rows
    for r in rows:
        done = [m for m in r["matched"] if m["applied"]]
        if done:
            build.warn(f"elevation {r['region_id']} ({r['side']}): {len(done)} plan opening(s) took their height and sill from it")
        for m in r["missing_in_plan"]:
            build.warn(f"elevation {r['region_id']} ({r['side']}): {m['kind']} {m['width']:.2f} m wide over {m['level_id']} at x {m['x']} "
                       f"has no opening in the plan" + (f"; built as {m['built']} (doubtful: asked of the reader)" if m["built"]
                                                         else f" (not built{': ' + m['not_built'] if m.get('not_built') else ''})"))
    return rows
