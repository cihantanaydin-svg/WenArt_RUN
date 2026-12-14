"""Robust shape operations and stage guards (robustness round R1, 4 Dec 2026: no building lost to a crash).

What:
- ``overlay(op, a, b)``: a shapely overlay (``difference``, ``intersection``, ``union``, ``symmetric_difference``) that
  GEOS cannot finish (``TopologyException``: "side location conflict", "found non-noded intersection", on a turned or
  nearly degenerate outline) is made again on valid inputs (``polygonal``: ``make_valid``, its areas kept), then, if it
  still fails, snap-rounded to ``grid`` (1 µm in building metres; a caller in drawing units passes its own unit's
  grid). The result is the true overlay to that grid, never a guess (rule ``r1_overlay_snap``);
- ``run_stage(stage, fn, record, warnings, ...)``: an optional inference stage (the outdoor spaces, a site's details)
  that still raises is left out: ``record["stage_failed"]`` gets ``{"stage", "error", "message", "level_id", "rule"}``,
  the reading's warnings a line, the reading check an RC6 finding (``reading_check.stage_failed_findings``); the
  caller's ``restore`` undoes the stage's half-made changes, the levels keep their walls, rooms and openings (rule
  ``r1_stage_failed``; Milestone 14: a level is never left out while it has a scale, a transform and walls).

- round D2 (14 Dec 2026, "a code rule never crashes on a MultiPolygon"): ``polygon_parts``, ``largest_polygon``,
  ``exterior_coords``, ``valid_outline``, ``outline_polygon``, ``round_outline`` and ``sanitise_room_outlines``: a room
  outline (or a boolean result: a buffer, a difference, an intersection) is a Polygon, a MultiPolygon, a collection or
  empty; the consumers take its parts or its largest part through these helpers, never ``.exterior`` on the raw result
  (real20: a ground-floor outline cut at the footprint line, rounded to 4 decimals, crossed itself and ``buffer(0)``
  made it two polygons; real26: a room shrunk by its inset is several parts). A room outline is reduced to its largest
  part by code, logged, with the part areas and the dropped area, and recorded on the room (``outline_reduced``,
  ``adjusted_by_ai`` by code).

Why: one GEOS error in an optional step (swiss-b1060, b1074, b1739 drawn in millimetres, mirrored and turned 37 degrees)
lost the whole building (score 0, nothing to render). The source of that error is fixed where it starts (the wall
outline, ``blender.geom2d._wall_outline``); these two guards keep the next unknown one from losing a building, and
log it so that it is fixed at its source too.

How: shapely 2 (``make_valid``, ``grid_size``); both behind their rule switches (``ingest.rule_guards``: with a rule
off the error is raised as before).
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

GRID_M = 1e-6                    # the snap grid in building metres (a micrometre: far below any drawn size)


def polygonal(g):
    """``g`` valid: an invalid area (a self-touching or self-crossing ring) made valid with its areas kept (lines and
    points a repair leaves are dropped); a valid geometry or a non-area one unchanged."""
    import shapely
    from shapely.geometry import GeometryCollection, MultiPolygon

    if g is None or g.is_empty or g.is_valid or g.geom_type not in ("Polygon", "MultiPolygon"):
        return g
    v = shapely.make_valid(g)
    if v.geom_type in ("Polygon", "MultiPolygon"):
        return v
    parts = [p for p in getattr(v, "geoms", [v]) if p.geom_type == "Polygon" and not p.is_empty]
    parts += [q for p in getattr(v, "geoms", []) if p.geom_type == "MultiPolygon" for q in p.geoms]
    return MultiPolygon(parts) if len(parts) > 1 else (parts[0] if parts else GeometryCollection())


def overlay(op: str, a, b, grid: float = GRID_M):
    """``a.<op>(b)``, made again on valid inputs and then snapped to ``grid`` when GEOS cannot finish it (module
    docstring)."""
    import shapely
    from shapely.errors import GEOSException

    fn = getattr(shapely, op)
    try:
        return fn(a, b)
    except GEOSException:
        from wenart.ingest import rule_guards as RG
        if not RG.active("r1_overlay_snap"):
            raise
    a2, b2 = polygonal(a), polygonal(b)
    try:
        return fn(a2, b2)
    except GEOSException:
        return fn(a2, b2, grid_size=grid)


def run_stage(stage: str, fn: Callable, record: dict, warnings: list, default=None, level_id: Optional[str] = None,
              restore: Optional[Callable] = None):
    """``fn()``, or ``default`` with the failure logged when it raises (module docstring)."""
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001 - an optional stage never loses the building; logged below, never silent
        from wenart.ingest import rule_guards as RG
        if not RG.active("r1_stage_failed"):
            raise
        if restore is not None:
            restore()
        msg = str(exc).splitlines()[0][:240] if str(exc) else ""
        entry = {"stage": stage, "error": type(exc).__name__, "message": msg, "level_id": level_id,
                 "rule": "r1_stage_failed"}
        record.setdefault("stage_failed", []).append(entry)
        warnings.append(f"stage {stage} failed ({type(exc).__name__}{': ' + msg if msg else ''})"
                        + (f" on {level_id}" if level_id else "") + ": its items are left out (R1, a finding to "
                        "review)")
        return default


# --------------------------------------------------------------------------
# Round D2 (14 Dec 2026): polygons that may be several parts
# --------------------------------------------------------------------------

# The thresholds are defaults.yaml ``room_outline:`` (a copy is BUILTIN here, Blender has no PyYAML;
# tests/test_d2_review1a_20261214.py pins the two; ``outline_params()`` reads the BUILTIN, then the yaml block where PyYAML and
# the file are there, the pattern of ``ingest.storey_labels.params``; the module constants below are the BUILTIN values). ``drop_suspect_share``: a dropped part larger than this share of the
# whole outline may be a second room read as one; ``outline_part_min_m2`` (= ``ingest.ground_floor.ROOM_MIN_M2``, pinned)
# and ``outline_part_min_width_m`` (a passable width: twice the largest inscribed disc): a part is a room only when it has
# both (one rule, ``keep_part``, for the ground-floor cut and the reading's net; lesson UL850: the share is the second
# guard, the named situation "a room" is the rule). A room part is kept as a second room labelled ``inferred`` (a major
# finding of the reading check, never a stop); ``outline_drop_sliver_m2``: a dropped total under this area is a sliver
# (recorded, called one); any other dropped part is a part dropped (recorded with its area, width and share, never called a
# sliver). ``OUTLINE_NOISE_M2``: a part of this area or less is a GEOS artefact, not a part (no record).
OUTLINE = {"drop_suspect_share": 0.10, "outline_drop_sliver_m2": 0.05, "outline_part_min_m2": 1.0,
           "outline_part_min_width_m": 0.9}
OUTLINE_NOISE_M2 = 1e-6
DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"
OUTLINE_DROP_SUSPECT = OUTLINE["drop_suspect_share"]
OUTLINE_DROP_SLIVER_M2 = OUTLINE["outline_drop_sliver_m2"]
OUTLINE_PART_MIN_M2 = OUTLINE["outline_part_min_m2"]
OUTLINE_PART_MIN_WIDTH_M = OUTLINE["outline_part_min_width_m"]


def _yaml_block(path: str, mtime: int, _cache: dict = {}) -> dict:
    """The numeric keys of defaults.yaml's ``room_outline:`` block (read once per file version). No PyYAML (Blender) or no
    file: ``{}`` (the BUILTIN stays, as in ``storey_labels.params``). A file PyYAML cannot parse, a block that is no mapping, a
    value that is no number or a key that is no threshold is a warning (logger ``wenart.robust``) that names it, and that
    key keeps its BUILTIN value: nothing changes silently."""
    import logging

    key = (path, mtime)
    if key in _cache:
        return _cache[key]
    _cache.clear()
    log = logging.getLogger("wenart.robust")
    block: dict = {}
    try:
        import yaml

        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
    except (ImportError, OSError):
        _cache[key] = block
        return block
    except Exception as exc:                                   # yaml.YAMLError: the file is broken
        log.warning("room_outline thresholds: %s cannot be read (%s: %s): the BUILTIN values are used", path,
                    type(exc).__name__, str(exc).splitlines()[0] if str(exc) else "")
        _cache[key] = block
        return block
    raw = data.get("room_outline") if isinstance(data, dict) else None
    if raw is not None and not isinstance(raw, dict):
        log.warning("room_outline thresholds: room_outline is %r, not a mapping: the BUILTIN values are used", raw)
        raw = None
    for k, v in (raw or {}).items():
        if k in OUTLINE and isinstance(v, (int, float)) and not isinstance(v, bool):
            block[k] = float(v)
        elif k in OUTLINE:
            log.warning("room_outline thresholds: %s is %r, not a number: the BUILTIN value %s is used", k, v, OUTLINE[k])
        else:
            log.warning("room_outline thresholds: %s=%r is no threshold of the room outline (ignored)", k, v)
    _cache[key] = block
    return block


def outline_params() -> dict:
    """The thresholds of the room-outline reduction: ``OUTLINE`` (BUILTIN) over defaults.yaml's ``room_outline:`` block where
    PyYAML and the file are there (Blender has no PyYAML: the BUILTIN stays; ``_yaml_block`` warns about what it cannot use).
    Read again when the file changes."""
    out = dict(OUTLINE)
    try:
        out.update(_yaml_block(str(DEFAULTS_PATH), DEFAULTS_PATH.stat().st_mtime_ns))
    except OSError:
        pass
    return out


RULE_REDUCED = "d2_outline_largest_part"
RULE_SPLIT = "d2_outline_split"


def polygon_parts(geom) -> list:
    """The non-empty polygons of any shapely geometry, a Polygon, a MultiPolygon or a collection (lines and points are
    not parts); ``[]`` for None or an empty geometry."""
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    return [g for part in getattr(geom, "geoms", []) for g in polygon_parts(part)]


def largest_polygon(geom):
    """The largest-area Polygon of ``geom`` (an empty Polygon when it has none): ``geom`` itself when it is one."""
    from shapely.geometry import Polygon

    if geom is not None and geom.geom_type == "Polygon":
        return geom
    parts = polygon_parts(geom)
    return max(parts, key=lambda g: g.area) if parts else Polygon()


def exterior_coords(geom) -> list:
    """Every exterior-ring vertex of every part of ``geom`` (closing vertex of each ring dropped): the points a
    bounding box or a projection needs; ``[]`` for an empty geometry. Never ``geom.exterior`` on a geometry that a
    boolean operation made."""
    return [tuple(c) for part in polygon_parts(geom) for c in list(part.exterior.coords)[:-1]]


def exterior_distance(geom, other) -> float:
    """Distance from ``other`` to the nearest exterior ring of any part of ``geom`` (``inf`` for no part): what
    ``geom.exterior.distance(other)`` means for a geometry that may be several parts."""
    return min((part.exterior.distance(other) for part in polygon_parts(geom)), default=float("inf"))


def part_width(part, steps: int = 24) -> float:
    """The width of a part: twice the radius of the largest disc inside it (found by halving on ``buffer(-r)``); a
    0.2 m strip is 0.2 m wide however long it is."""
    if part is None or part.is_empty or part.area <= 1e-9:
        return 0.0
    lo, hi = 0.0, max(part.bounds[2] - part.bounds[0], part.bounds[3] - part.bounds[1]) / 2.0
    for _ in range(steps):
        mid = (lo + hi) / 2.0
        if part.buffer(-mid).is_empty:
            hi = mid
        else:
            lo = mid
    return 2.0 * lo


def keep_part(share: Optional[float] = None) -> Callable:
    """The one rule that makes a dropped part a room (the ground-floor cut and the reading's net): it has at least
    ``OUTLINE_PART_MIN_M2`` and ``OUTLINE_PART_MIN_WIDTH_M`` (``part_width``) and, when ``share`` is not 0, is larger than
    ``share`` (default ``OUTLINE_DROP_SUSPECT``) of the whole outline. The cut passes ``share=0``: a footprint line
    through a room leaves rooms, whatever their share."""
    P = outline_params()
    share = P["drop_suspect_share"] if share is None else share
    return lambda part, total: (part.area >= P["outline_part_min_m2"] and part.area > share * total
                                and part_width(part) >= P["outline_part_min_width_m"])


def _ring(part, digits: int = 4) -> list:
    return [[round(x, digits), round(y, digits)] for x, y in list(part.exterior.coords)[:-1]]


def _classify(parts: list, keep: Optional[Callable], sliver_m2: Optional[float], kind: str) -> dict:
    """The record of a reduction to ``parts[0]`` (parts sorted largest first)."""
    P = outline_params()
    sliver_m2 = P["outline_drop_sliver_m2"] if sliver_m2 is None else sliver_m2
    keep = keep or keep_part()
    best, rest = parts[0], parts[1:]
    dropped = sum(g.area for g in rest)
    total = best.area + dropped
    kept = [g for g in rest if g.area >= sliver_m2 and keep(g, total)]
    gone = [g for g in rest if g not in kept]
    dropped_gone = sum(g.area for g in gone)
    share = dropped / total if total > 0 else 0.0
    areas = [round(g.area, 4) for g in parts]
    what = "a self-crossing ring" if kind == "invalid" else "several parts"
    head = f"the outline was {what} ({len(parts)} part(s), {', '.join(f'{a:.4f}' for a in areas)} m2)"
    seen = [g for g in gone if g.area >= sliver_m2]
    sizes = [{"area_m2": round(g.area, 4), "width_m": round(part_width(g), 3)} for g in seen]
    detail = "; ".join(f"{x['area_m2']:.2f} m2, {x['width_m']:.2f} m wide" for x in sizes)
    note = (f"a room part needs {P['outline_part_min_m2']:g} m2 and {P['outline_part_min_width_m']:g} m of width"
            if seen else "")
    if kept:
        level = "split"
        reason = (f"{head}: the largest part, {best.area:.2f} m2, stays the room; "
                  f"{', '.join(f'{g.area:.2f}' for g in kept)} m2 ({sum(g.area for g in kept) / total:.0%} of the outline) "
                  f"is another part: kept as a second room labelled inferred (the room was read as one)"
                  + (f"; part dropped ({detail}; {note})" if seen else (f"; {dropped_gone:.4f} m2 more dropped" if gone else "")))
    elif dropped < sliver_m2:
        level = "sliver"
        reason = f"{head}: reduced to its largest part, {dropped:.4f} m2 dropped (a sliver: under {sliver_m2:g} m2)"
    else:
        level = "part"
        reason = (f"{head}: reduced to its largest part, part dropped ({dropped:.2f} m2, {share:.1%} of the outline; "
                  f"{detail}; {note})")
    return {"kind": kind, "level": level, "suspect": level == "split", "parts_m2": areas,
            "dropped_m2": round(dropped_gone if kept else dropped, 4), "dropped_share": round(share, 4),
            "dropped_parts": sizes, "dropped_rings": [_ring(g) for g in seen], "kept_m2": round(best.area, 4), "kept_rings": [_ring(g) for g in kept],
            "kept_parts_m2": [round(g.area, 4) for g in kept], "reason": reason}


def valid_outline(geom, keep: Optional[Callable] = None, sliver_m2: Optional[float] = None):
    """``(polygon, record)``: the outline ``geom`` made one valid Polygon. A valid Polygon is returned unchanged with
    ``record`` None. Else the invalid or multi-part area is repaired (``make_valid``, its areas kept) and reduced to its
    largest part. ``keep(part, total_m2)`` says which dropped parts are kept as rooms (default ``keep_part()``: a room's
    size and width and over ``OUTLINE_DROP_SUSPECT`` of the whole). A part of ``OUTLINE_NOISE_M2`` or less is a GEOS
    artefact: when nothing else is dropped the polygon is returned with ``record`` None. ``record``: ``{"kind", "level": sliver | part | split, "suspect",
    "parts_m2", "dropped_m2", "dropped_share", "kept_m2", "kept_rings", "reason"}``; ``dropped_m2`` is what is lost (the
    kept parts are not)."""
    from shapely.geometry import Polygon

    if geom is None or geom.is_empty:
        return Polygon(), None
    if geom.geom_type == "Polygon" and geom.is_valid:
        return geom, None
    fixed = polygonal(geom)
    parts = sorted(polygon_parts(fixed), key=lambda g: -g.area)
    if parts and parts[0].area > OUTLINE_NOISE_M2:
        if len([g for g in parts if g.area > OUTLINE_NOISE_M2]) == 1:
            return parts[0], None
        parts = [g for g in parts if g.area > OUTLINE_NOISE_M2]
    if not parts:
        return Polygon(), {"kind": "empty", "level": "sliver", "suspect": False, "parts_m2": [], "dropped_m2": 0.0,
                           "dropped_share": 0.0, "kept_m2": 0.0, "kept_rings": [], "kept_parts_m2": [],
                           "reason": "the outline has no area once repaired"}
    return parts[0], _classify(parts, keep, sliver_m2, "invalid" if geom.geom_type == "Polygon" else "multipolygon")


def _merge(a: Optional[dict], b: Optional[dict]) -> Optional[dict]:
    """Two records of one reduction (the repair, then the repair after the rounding)."""
    if a is None or b is None:
        return a or b
    out = dict(b)
    out["dropped_m2"] = round(a["dropped_m2"] + b["dropped_m2"], 4)
    out["kept_rings"] = list(a.get("kept_rings") or []) + list(b.get("kept_rings") or [])
    out["kept_parts_m2"] = list(a.get("kept_parts_m2") or []) + list(b.get("kept_parts_m2") or [])
    out["dropped_parts"] = list(a.get("dropped_parts") or []) + list(b.get("dropped_parts") or [])
    out["dropped_rings"] = list(a.get("dropped_rings") or []) + list(b.get("dropped_rings") or [])
    out["suspect"] = bool(out["kept_rings"])
    out["level"] = "split" if out["suspect"] else ("part" if out["dropped_m2"] >= outline_params()["outline_drop_sliver_m2"] else "sliver")
    out["reason"] = f"{a['reason']}; then {b['reason']}"
    return out


def round_outline(geom, digits: int = 4, keep: Optional[Callable] = None):
    """``(coords, record)``: the exterior ring of the largest part of ``geom`` as rounded ``[x, y]`` lists (closing
    vertex dropped), valid after the rounding: rounding a cut outline can fold a hairline spike over itself (real20,
    ``r_L0_oda_2``: 14.3519 and 14.3518), the ring is then repaired and reduced to its largest part (``valid_outline``).
    ``record`` None when nothing changed beyond the rounding."""
    from shapely.geometry import Polygon

    part = largest_polygon(geom)
    if part.is_empty:
        return [], None
    ring = []
    for x, y in list(part.exterior.coords)[:-1]:
        q = [round(x, digits), round(y, digits)]
        if not ring or q != ring[-1]:
            ring.append(q)
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring.pop()
    record = None
    for _ in range(3):
        if len(ring) < 3:
            return ring, record
        poly, rec = valid_outline(Polygon(ring), keep=keep)
        if rec is None and Polygon(ring).is_valid:
            return ring, record
        if rec is not None:                 # (None and invalid: the repair left one real part and noise, nothing to record)
            record = _merge(record, rec)
        ring = [[round(x, digits), round(y, digits)] for x, y in list(poly.exterior.coords)[:-1]]
    return ring, record


def _log_reduction(room_id, record: dict, where: str, building: Optional[dict] = None) -> str:
    """The warning of a reduction: the python log always, the building's warnings when it is given (nothing changes
    silently)."""
    import logging

    text = f"{room_id}: {record['reason']} ({where})"
    logging.getLogger("wenart.robust").warning("room outline reduced: %s", text)
    if building is not None:
        warnings = building.setdefault("warnings", [])
        if text not in warnings:
            warnings.append(text)
    return text


def record_outline_reduction(room: dict, record: dict, where: str) -> None:
    """Writes the reduction on the room (nothing changes silently): ``outline_reduced`` (the record, ``where``, the rule)
    and ``adjusted_by_ai`` by code with the reason and the dropped area. A room that already carries another label keeps
    it: its ``rule`` joins ``rules`` (the convention of ``furniture.fit``: the earlier rule first, then this one) and
    the reason is chained in ``outline_reason`` (each reduction after the first adds to it, never replaces it)."""
    from wenart.drawn import keep_drawn

    rule = RULE_SPLIT if record.get("kept_rings") else RULE_REDUCED
    old = room.get("outline_reduced") if isinstance(room.get("outline_reduced"), dict) else None
    room["outline_reduced"] = dict(record, where=where, rule=rule,
                                   **({"previous": old.get("previous", []) + [{k: old.get(k) for k in
                                                                                ("where", "reason", "dropped_m2")}]}
                                      if old else {}))
    text = f"{record['reason']} ({where})"
    label = room.get("adjusted_by_ai")
    if not isinstance(label, dict):
        room["adjusted_by_ai"] = {"by": "code", "rule": rule, "reason": f"{room.get('id')}: {text}",
                                  "changed": {"dropped_m2": record["dropped_m2"]}}
        return
    if label.get("rule") != rule or label.get("rules"):
        rules = list(label.get("rules") or ([label["rule"]] if label.get("rule") else []))
        if rule not in rules:
            rules.append(rule)
        label["rules"] = rules
    label["outline_reason"] = f"{label['outline_reason']}; {text}" if label.get("outline_reason") else text


def outline_polygon(room_or_coords, where: Optional[str] = None):
    """The valid single Polygon of a room's outline (``room["polygon"]`` or the coordinates): the one rule every
    consumer takes instead of ``Polygon(...).buffer(0)`` followed by ``.exterior``. An empty Polygon for an outline
    that has no area. A consumer that passes a room dict and ``where`` and reduces an outline that carries no
    ``outline_reduced`` yet records the reduction on the room and logs a warning (the reading's end already did it for
    every room it wrote; rooms made after it are caught here)."""
    from shapely.geometry import Polygon

    room = room_or_coords if isinstance(room_or_coords, dict) else None
    coords = room.get("polygon") if room is not None else room_or_coords
    if len(coords or []) < 3:
        return Polygon()
    poly, rec = valid_outline(Polygon([tuple(p[:2]) for p in coords]))
    if rec is not None and room is not None and where and not room.get("outline_reduced"):
        record_outline_reduction(room, rec, where)
        _log_reduction(room.get("id"), rec, where)
    return poly


def _second_room(building: dict, room: dict, ring: list, area: float, record: dict, where: str) -> dict:
    """The part a room was read together with, kept as its own room labelled ``inferred`` (CLAUDE.md: what the
    drawing does not contradict is built and labelled inferred): same label and type as the room it was read with, its
    evidence the part areas and the plan crop of the room, ``adjusted_by_ai`` by code, ``drawn_polygon`` kept."""
    import copy

    from wenart.drawn import keep_drawn

    ids = {r.get("id") for r in building.get("rooms") or []}
    n = 2
    while f"{room['id']}_part{n}" in ids:
        n += 1
    rid = f"{room['id']}_part{n}"
    ev0 = next((e for e in room.get("evidence") or [] if isinstance(e, dict) and e.get("file")), {})
    reason = f"part of {room['id']} read as one room ({area:.2f} m2 of {sum(record['parts_m2']):.2f} m2)"
    new = {"id": rid, "level_id": room.get("level_id"), "label": room.get("label"), "label_raw": room.get("label_raw"),
           "room_type": room.get("room_type"), "polygon": [list(p) for p in ring], "area_computed": round(area, 3),
           "area_label": None, "has_documented_furniture": False, "status": "unverified", "inferred": True,
           "part_of": room["id"], "twin_of": None, "same_as": None, "style_override": None,
           "floor_offset_m": room.get("floor_offset_m", 0.0), "floor_source": room.get("floor_source", "level"),
           "floor_evidence": copy.deepcopy(room.get("floor_evidence") or []),
           "evidence": [{"file": ev0.get("file") or "building", "page": ev0.get("page"), "layer": ev0.get("layer"),
                         "method": "inferred", "confidence": 0.5, "reason": reason, "part_of": room["id"],
                         "parts_m2": record["parts_m2"], "plan_crop": {"room_id": room["id"], "polygon": ring}}]}
    if room.get("room_subtype"):
        new["room_subtype"] = room["room_subtype"]
    keep_drawn(new, "polygon", copy.deepcopy(room.get("drawn_polygon") or room.get("polygon")))
    new["adjusted_by_ai"] = {"by": "code", "rule": RULE_SPLIT, "reason": f"{rid}: {reason} ({where})",
                             "changed": {"area": round(area, 3)}}
    new["outline_reduced"] = dict(record, where=where, rule=RULE_SPLIT, part_of=room["id"])
    return new


LINK_LISTS = ("furniture", "decor", "symbols", "furniture_texts", "chimney_texts", "zone_labels", "level_marks",
              "needs_review", "decor_dropped", "walls")        # the lists whose records name a room and stand at a place
LINK_FIELD = {"walls": "guard_of"}                    # the field that names the room: ``room_id``, but a guard wall's ``guard_of``
DOOR_REACH_M = 0.3                                    # a door belongs to the part its centre lies in or touches within this
RULE_MOVED = "d2_outline_split_move"


def _place(rec: dict):
    """The point a record stands at (a piece's footprint centre, a centre, a text's place, a wall's middle) or None."""
    for src in (rec.get("footprint"), rec):
        if not isinstance(src, dict):
            continue
        for key in ("center", "at", "pos", "position", "anchor"):
            v = src.get(key)
            if isinstance(v, (list, tuple)) and len(v) >= 2 and all(isinstance(x, (int, float)) for x in v[:2]):
                return float(v[0]), float(v[1])
    a, b = rec.get("start"), rec.get("end")
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) >= 2 and len(b) >= 2:
        try:
            return (float(a[0]) + float(b[0])) / 2.0, (float(a[1]) + float(b[1])) / 2.0
        except (TypeError, ValueError):
            return None
    return None


def _label_moved(rec: dict, field: str, old: str, new_id: str) -> None:
    """The label of a moved record (``adjusted_by_ai`` by code with the reason, the drawn value kept by the caller): an
    existing label keeps its rule, ours joins ``rules`` (the convention of ``furniture.fit``) and the reason is chained
    in ``move_reason``."""
    text = f"moved to {new_id} by the outline split of {old}"
    label = rec.get("adjusted_by_ai")
    if not isinstance(label, dict):
        rec["adjusted_by_ai"] = {"by": "code", "rule": RULE_MOVED, "reason": f"{rec.get('id')}: {text}",
                                 "changed": {field: old}}
        return
    rules = list(label.get("rules") or ([label["rule"]] if label.get("rule") else []))
    if RULE_MOVED not in rules:
        rules.append(RULE_MOVED)
    label["rules"] = rules
    label["move_reason"] = f"{label['move_reason']}; {text}" if label.get("move_reason") else text
    if isinstance(label.get("changed"), dict):
        label["changed"].setdefault(field, old)


def _door_in(op: dict, part, main):
    """Does the door open into ``part`` (its centre in or within ``DOOR_REACH_M`` of it, nearer it than ``main``)?"""
    from shapely.geometry import Point

    if not op.get("center"):
        return False
    pt = Point(float(op["center"][0]), float(op["center"][1]))
    dp, dm = part.distance(pt), main.distance(pt)
    return dp <= DOOR_REACH_M and dp + 1e-9 < dm


def _move_links(building: dict, room: dict, new: dict, main, part) -> dict:
    """What a split moves with the part (round D2, review passes 2 and 3): the records of the lists in ``LINK_LISTS`` whose
    place lies in the part (not in the room that stays) get the new room's id (``room_id``; a guard wall's ``guard_of``) and
    their own ``adjusted_by_ai`` label with the reason (the drawn value kept: ``keep_drawn``), the doors whose centre lies
    in or touches the part (and is nearer it than the room that stays) open into the new room (``swing_side``, labelled
    the same), and ``has_documented_furniture`` of both rooms is computed from the furniture each now holds."""
    from shapely.geometry import Point

    from wenart.drawn import keep_drawn

    moved: dict = {}
    for key in LINK_LISTS:
        field = LINK_FIELD.get(key, "room_id")
        for rec in building.get(key) or []:
            if not isinstance(rec, dict) or rec.get(field) != room["id"]:
                continue
            at = _place(rec)
            if at is None:
                continue
            pt = Point(at)
            if part.contains(pt) and not main.contains(pt):
                keep_drawn(rec, field, room["id"])
                rec[field] = new["id"]
                _label_moved(rec, field, room["id"], new["id"])
                moved.setdefault(key, []).append(rec.get("id"))
    for op in building.get("openings") or []:
        if isinstance(op, dict) and op.get("swing_side") == room["id"] and _door_in(op, part, main):
            keep_drawn(op, "swing_side", room["id"])
            op["swing_side"] = new["id"]
            _label_moved(op, "swing_side", room["id"], new["id"])
            moved.setdefault("openings", []).append(op.get("id"))
    furn = building.get("furniture") or []
    new["has_documented_furniture"] = any(f.get("room_id") == new["id"] for f in furn)
    if room.get("has_documented_furniture") and not any(f.get("room_id") == room["id"] for f in furn):
        room["has_documented_furniture"] = False
    return moved


def _in_dropped_part(building: dict, room: dict, main, rings: list) -> dict:
    """The records of the room that stand in a part that was dropped (and not in the room that stays): they keep the room
    (nothing is moved to a part that is no room) and are listed, so the reduction does not leave them silent
    (``{list: [ids]}``; a door by its centre, the others by their place)."""
    from shapely.geometry import Point, Polygon

    parts = [Polygon(r) for r in rings if len(r) >= 3]
    found: dict = {}
    for part in parts:
        if part.is_empty:
            continue
        for key in LINK_LISTS:
            field = LINK_FIELD.get(key, "room_id")
            for rec in building.get(key) or []:
                if not isinstance(rec, dict) or rec.get(field) != room["id"]:
                    continue
                at = _place(rec)
                if at is not None and part.contains(Point(at)) and not main.contains(Point(at)):
                    found.setdefault(key, []).append(rec.get("id"))
        for op in building.get("openings") or []:
            if isinstance(op, dict) and op.get("swing_side") == room["id"] and _door_in(op, part, main):
                found.setdefault("openings", []).append(op.get("id"))
    return {k: list(dict.fromkeys(v)) for k, v in found.items()}


def stranded_text(record: dict) -> str:
    """The records of a reduction that stand in a part that was dropped, as text for the report and the reading check's
    finding ("" when none): ``furniture f1, f2; openings d3``."""
    found = record.get("in_dropped_part") if isinstance(record, dict) else None
    if not found or not isinstance(found, dict):
        return ""
    return "records standing in the dropped part (they keep the room, outside its outline): " + "; ".join(
        f"{k} {', '.join(str(i) for i in ids)}" for k, ids in found.items())


def reduce_room(building: dict, room: dict, geom, where: str, keep: Optional[Callable] = None,
                digits: int = 4) -> Optional[dict]:
    """The one reduction of a room to one valid polygon: ``geom`` (the room's new outline, a Polygon, a MultiPolygon or
    a self-crossing ring) becomes the largest part, rounded to ``digits`` and valid; the room's outline before is kept
    (``drawn_polygon``); a dropped part ``keep`` names (default: over ``OUTLINE_DROP_SUSPECT`` of the outline) is kept
    as a second room labelled inferred (``_second_room``). Everything is recorded on the room(s)
    (``record_outline_reduction``), in ``building["outline_reductions"]`` and in the warnings. Returns the record
    (None when ``geom`` is one valid polygon and rounding changed nothing)."""
    from shapely.geometry import Polygon

    from wenart.drawn import keep_drawn

    best, rec = valid_outline(geom, keep=keep)
    ring, rec2 = round_outline(best, digits, keep=keep)
    rec = _merge(rec, rec2)
    if len(ring) < 3:
        return None
    area = Polygon(ring).area
    keep_drawn(room, "polygon", [list(p[:2]) for p in room.get("polygon") or []])
    room["polygon"] = ring
    room["area_computed"] = round(area, 3)
    if rec is None:
        return None
    record_outline_reduction(room, rec, where)
    entry = dict(rec, room_id=room.get("id"), level_id=room.get("level_id"), where=where)
    building.setdefault("outline_reductions", []).append(entry)
    _log_reduction(room.get("id"), rec, where, building)
    added = []
    for part_ring, part_area in zip(rec.get("kept_rings") or [], rec.get("kept_parts_m2") or []):
        new = _second_room(building, room, part_ring, part_area, rec, where)
        building.setdefault("rooms", []).append(new)
        added.append(new["id"])
        moved = _move_links(building, room, new, Polygon(ring), Polygon(part_ring))
        if moved:
            entry.setdefault("moved", {})[new["id"]] = moved
            new["outline_reduced"]["moved_here"] = moved
        building["outline_reductions"].append(dict(rec, room_id=new["id"], level_id=new.get("level_id"), where=where,
                                                    part_of=room.get("id")))
        _log_reduction(new["id"], rec, where, building)
    stranded = _in_dropped_part(building, room, Polygon(ring), rec.get("dropped_rings") or [])
    if stranded:
        entry["in_dropped_part"] = stranded
        room["outline_reduced"]["in_dropped_part"] = stranded
    if added:
        entry["second_rooms"] = added
        room["outline_reduced"]["second_rooms"] = added
    return rec


def sanitise_room_outlines(building: dict, where: str = "") -> list:
    """Every room whose outline is not one valid Polygon is reduced to its largest part (``reduce_room``): the outline
    before is kept in ``drawn_polygon``, a part over the suspect share is kept as a second room labelled inferred, the
    change is recorded on the room, in ``building["outline_reductions"]`` (read by the report and the reading check)
    and in the warnings. Returns the records ``{"room_id", "level_id", "where", ...}``; a room that has no area left stays
    as it is (a finding of the reading check, never a crash)."""
    from shapely.geometry import Polygon

    out = []
    for room in list(building.get("rooms") or []):
        coords = room.get("polygon") or []
        if len(coords) < 3:
            continue
        poly = Polygon([tuple(p[:2]) for p in coords])
        if poly.is_valid:
            continue
        before = len(building.get("outline_reductions") or [])
        rec = reduce_room(building, room, poly, where or "building")
        if rec is not None:
            out += (building.get("outline_reductions") or [])[before:]
    return out
