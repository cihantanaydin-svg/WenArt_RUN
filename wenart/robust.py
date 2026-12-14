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

OUTLINE_DROP_SUSPECT = 0.10      # a dropped part larger than this share of the outline: two rooms read as one, reported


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


def valid_outline(geom, tol_share: float = OUTLINE_DROP_SUSPECT):
    """``(polygon, record)``: the outline ``geom`` made one valid Polygon. A valid Polygon is returned unchanged with
    ``record`` None. Else the invalid or multi-part area is repaired (``make_valid``, its areas kept) and reduced to its
    largest part; ``record`` = ``{"kind", "parts_m2", "dropped_m2", "kept_m2", "suspect", "reason"}``
    (``suspect``: the dropped area is more than ``tol_share`` of the whole: more than a sliver, a reading to review)."""
    from shapely.geometry import Polygon

    if geom is None or geom.is_empty:
        return Polygon(), None
    if geom.geom_type == "Polygon" and geom.is_valid:
        return geom, None
    fixed = polygonal(geom)
    parts = sorted(polygon_parts(fixed), key=lambda g: -g.area)
    if not parts:
        return Polygon(), {"kind": "empty", "parts_m2": [], "dropped_m2": 0.0, "kept_m2": 0.0, "suspect": False,
                           "reason": "the outline has no area once repaired"}
    best = parts[0]
    dropped = sum(g.area for g in parts[1:])
    total = best.area + dropped
    kind = "invalid" if geom.geom_type == "Polygon" else "multipolygon"
    suspect = bool(total > 0 and dropped > tol_share * total)
    areas = [round(g.area, 4) for g in parts]
    reason = (f"the outline was {'a self-crossing ring' if kind == 'invalid' else 'several parts'} "
              f"({len(parts)} part(s), {', '.join(f'{a:.4f}' for a in areas)} m2): reduced to its largest part, "
              f"{dropped:.4f} m2 dropped" + ("; MORE THAN A SLIVER: two rooms read as one? (a reading to review)"
                                             if suspect else " (a sliver)"))
    return best, {"kind": kind, "parts_m2": areas, "dropped_m2": round(dropped, 4), "kept_m2": round(best.area, 4),
                  "suspect": suspect, "reason": reason}


def outline_polygon(room_or_coords):
    """The valid single Polygon of a room's outline (``room["polygon"]`` or the coordinates): the one rule every
    consumer takes instead of ``Polygon(...).buffer(0)`` followed by ``.exterior``. An empty Polygon for an outline
    that has no area."""
    from shapely.geometry import Polygon

    coords = room_or_coords.get("polygon") if isinstance(room_or_coords, dict) else room_or_coords
    return valid_outline(Polygon([tuple(p[:2]) for p in coords or []]))[0] if len(coords or []) >= 3 else Polygon()


def round_outline(geom, digits: int = 4):
    """``(coords, record)``: the exterior ring of ``geom`` as rounded ``[x, y]`` lists (closing vertex dropped), valid
    after the rounding: rounding a cut outline can fold a hairline spike over itself (real20, ``r_L0_oda_2``: 14.3519 and
    14.3518), the ring is then repaired and reduced to its largest part (``valid_outline``). ``record`` None when
    nothing changed beyond the rounding."""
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
        poly, rec = valid_outline(Polygon(ring))
        if rec is None:
            return ring, record
        record = rec if record is None else dict(rec, dropped_m2=round(rec["dropped_m2"] + record["dropped_m2"], 4),
                                                 suspect=rec["suspect"] or record["suspect"])
        ring = [[round(x, digits), round(y, digits)] for x, y in list(poly.exterior.coords)[:-1]]
    return ring, record


def record_outline_reduction(room: dict, record: dict, where: str) -> None:
    """Writes the reduction on the room (nothing changes silently): ``outline_reduced`` (the record) and, when the
    room carries no other change, ``adjusted_by_ai`` by code with the reason and the dropped area; the drawn outline is
    kept in ``drawn_polygon``."""
    room["outline_reduced"] = dict(record, where=where, rule="d2_outline_largest_part")
    if not isinstance(room.get("adjusted_by_ai"), dict):
        room["adjusted_by_ai"] = {"by": "code", "rule": "d2_outline_largest_part",
                                  "reason": f"{room.get('id')}: {record['reason']} ({where})",
                                  "changed": {"dropped_m2": record["dropped_m2"]}}
    else:
        room["adjusted_by_ai"].setdefault("rules", []).append("d2_outline_largest_part")
        room["adjusted_by_ai"]["outline_reason"] = f"{record['reason']} ({where})"


def sanitise_room_outlines(building: dict, where: str = "") -> list:
    """Every room whose outline is not one valid Polygon is reduced to its largest part (``valid_outline``), the old
    outline kept in ``drawn_polygon`` when none is kept yet, the change recorded on the room
    (``record_outline_reduction``). Returns the records ``{"room_id", "level_id", ...}`` (also in
    ``building["outline_reductions"]`` for the report); a room that has no area left stays as it is (a finding of the
    reading check, never a crash)."""
    from shapely.geometry import Polygon

    out = []
    for room in building.get("rooms") or []:
        coords = room.get("polygon") or []
        if len(coords) < 3:
            continue
        poly = Polygon([tuple(p[:2]) for p in coords])
        if poly.is_valid:
            continue
        best, rec = valid_outline(poly)
        if rec is None or best.is_empty:
            continue
        ring, rec2 = round_outline(best, 4)
        if len(ring) < 3:
            continue
        rec = dict(rec, dropped_m2=round(rec["dropped_m2"] + (rec2 or {}).get("dropped_m2", 0.0), 4))
        room.setdefault("drawn_polygon", [list(p[:2]) for p in coords])
        room["polygon"] = ring
        room["area_computed"] = round(Polygon(ring).area, 3)
        record_outline_reduction(room, rec, where or "building")
        out.append(dict(rec, room_id=room.get("id"), level_id=room.get("level_id")))
    if out:
        building.setdefault("outline_reductions", []).extend(out)
    return out
