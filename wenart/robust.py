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
