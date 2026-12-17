"""The sloped top of a section (round S17, 17 Dec 2026; diagnosis D21 row 26-2: a tiled pitched roof with dormers and a stair
tower was stored as ``roof.type: flat`` because the one section the heights are read from was a region holding three drawings
and its roof lines were none).

What: ``sloped_top(section, datum_rel) -> dict | None``: whether the top of a section draws a sloped roof, and what it says about
it. A section's top is sloped when

- the region draws at least ``roof_top_slant_lines_min`` slanted lines over its top slab band (``SectionGeometry.roof_lines``),
- its roof profile (``heights._envelope``) holds a run of pieces of one pitch (within ``roof_top_run_pitch_tol_deg``) whose
  horizontal span is at least ``roof_top_run_min_m`` (a stair flight inside a tower is a short run of changing pitch), and
- the section prints level marks (at least four: the fit of printed value against drawing height) and one of them stands at
  least ``roof_top_ridge_over_run_m`` over the run's highest point (the section cuts the roof below its ridge): the ridge mark.

The run must spring from an outer wall of the section (within ``roof_top_run_wall_m``, the eaves overhang) or start at the floor mark of a
roof storey the section names.

It returns ``{"region_id", "pitch_deg", "run": {...}, "eaves_mark", "ridge_mark", "marks_above", "evidence", "reason"}``: the
eaves mark is the printed mark within ``roof_top_eaves_snap_m`` of the run's low end (else the run's own height, no mark), the
ridge mark the lowest mark that is repeated in two columns, has no drawn line at its height, and stands at least
``roof_top_ridge_over_run_m`` over the run's high end; the marks above the top storey that are neither (a tower's top that
a line closes, a stair-landing mark) are listed in ``marks_above`` with their role.

Why: ``exterior.roof_from_section`` took 'outer walls and no roof line' for a flat roof, so a section that cuts the roof
nowhere (or a region that mixes drawings) gave ``flat``; the other sections of the project were never asked.

How: pure geometry on a ``SectionGeometry`` (the sheets stage's own reader); no word of any language; thresholds
``ROOF_TOP_BUILTIN`` over the ``roof:`` block of ``defaults.yaml`` (``params()``, pinned by a test).
"""
from __future__ import annotations

import math
from typing import Optional

# A copy of the ``roof:`` block's keys of defaults.yaml (a test pins it, and proves ``params()`` reads the file).
ROOF_TOP_BUILTIN = {
    "roof_top_slant_lines_min": 2,       # a section's top is sloped when it draws at least this many slanted lines over its top slab band ...
    "roof_top_run_min_m": 3.0,           # ... that form a run of one pitch spanning at least this far along the section ...
    "roof_top_run_pitch_tol_deg": 2.0,   # ... (pieces whose pitch differs by at most this are one run) ...
    "roof_top_ridge_over_run_m": 0.75,   # ... and a ridge mark stands at least this far over the run's highest point (a section cuts the roof under its ridge)
    "roof_top_eaves_snap_m": 0.50,       # the run's low end is at the printed mark within this (else its own height)
    "roof_top_marks_min": 4,             # the printed marks needed to fit value against height
    "roof_top_run_wall_m": 0.6,          # the run's low end stands at an outer wall of the section within this (the eaves overhang): a roof springs from the wall face; a run that starts away from it counts only at the floor mark of a roof storey the section names
}


def params() -> dict:
    """``ROOF_TOP_BUILTIN`` over the ``roof:`` block of ``defaults.yaml`` where PyYAML and the file are there."""
    out = dict(ROOF_TOP_BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        block = (yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("roof") or {}
        out.update({k: type(ROOF_TOP_BUILTIN[k])(v) for k, v in block.items() if k in ROOF_TOP_BUILTIN})
    except (ImportError, OSError, ValueError, TypeError):
        pass
    return out


def _runs(profile: list, ids: list, tol_deg: float) -> list:
    """Runs of consecutive profile pieces of one pitch (pure): ``[{"points", "ids", "pitch_deg", "span", "pieces"}]``, x in drawing units;
    a piece is a rising or falling non-vertical piece (its angle off the horizontal is taken absolute, its direction kept)."""
    runs: list = []
    cur: Optional[dict] = None
    for k, ((ax, ay), (bx, by)) in enumerate(zip(profile, profile[1:])):
        dx, dy = bx - ax, by - ay
        if dx <= 1e-9:
            cur = None
            continue
        ang = math.degrees(math.atan2(dy, dx))                     # signed: a rising piece and a falling one never join
        if abs(ang) < 1.0 or abs(ang) > 80.0:
            cur = None
            continue
        lid = ids[k] if k < len(ids) else None
        if cur is not None and abs(ang - cur["angles"][-1]) <= tol_deg and cur["points"][-1] == (ax, ay):
            cur["points"].append((bx, by))
            cur["angles"].append(ang)
            cur["ids"].append(lid)
        else:
            cur = {"points": [(ax, ay), (bx, by)], "angles": [ang], "ids": [lid]}
            runs.append(cur)
    out = []
    for r in runs:
        xs = [p[0] for p in r["points"]]
        out.append({"points": r["points"], "ids": [i for i in dict.fromkeys(r["ids"]) if i],
                    "pitch_deg": round(abs(sum(r["angles"]) / len(r["angles"])), 1),
                    "span": max(xs) - min(xs), "pieces": len(r["angles"])})
    return out


def _roof_storey_marks(section) -> list:
    """The printed values at which the section names a roof storey (the attic word class of the label table, plan titles left out):
    ``levels.storey_elevations``' own reading of one section: a name text stands over the mark line of its floor (pure)."""
    from wenart.sheets import levels as LV

    marks = [(m[2][1], float(m[1])) for m in getattr(section, "marks", None) or []]
    if len(marks) < 2:
        return []
    alpha, beta = LV.robust_line(marks)
    flags = LV.mark_evidence(section.region, [(m[0], float(m[1])) for m in section.marks], alpha, beta)
    # a floor's mark: a floor line is drawn at it and it is printed in both columns (a lone mark just under the name is no floor)
    vals = sorted({round(float(m[1]), 2) for m in section.marks
                   if (flags.get(round(float(m[1]), 2)) or {}).get("on_line") and (flags.get(round(float(m[1]), 2)) or {}).get("repeated")})
    out = []
    for t in getattr(section.region, "texts", None) or []:
        w = LV.storey_name_of(str(t.text))
        if w is None or w.kind != "attic":
            continue
        here = alpha + beta * float(t.point[1])
        below = [v for v in vals if v <= here + LV.STOREY_MARK_TOL_M]
        if below:
            out.append(max(below))
    return out


def _roof_runs(section, p: dict) -> list:
    """The runs that can be a roof (pure): of one pitch, at least ``roof_top_run_min_m`` long, and springing from an outer wall of the
    section (low end within ``roof_top_run_wall_m``, the eaves overhang, of a wall face), or starting away from the wall at the floor
    mark of a roof storey the section names (the attic word class: real26's 'ÇATI A. PİYESİ' at +12.78 stands at its run's low end).
    A sloped canopy, a lift overrun or a parapet inside a flat section's width is none of these (review R2, pass 2)."""
    mpu = float(section.mpu)
    runs = [r for r in _runs(section.profile, section.profile_ids, float(p["roof_top_run_pitch_tol_deg"]))
            if r["span"] * mpu >= float(p["roof_top_run_min_m"])]
    walls = getattr(section, "walls", None)
    if not walls:
        return []                                  # no outer wall to measure from: a roof is not claimed
    named = None
    out = []
    for r in runs:
        low = min(r["points"], key=lambda q: q[1])
        if min(abs(low[0] - walls[0]), abs(low[0] - walls[1])) * mpu <= float(p["roof_top_run_wall_m"]):
            out.append(r)
            continue
        if named is None:
            named = _roof_storey_marks(section)
            marks = [(m[2][1], float(m[1])) for m in section.marks]
            from wenart.sheets import levels as LV
            alpha, beta = LV.robust_line(marks) if len(marks) >= 2 else (0.0, 0.0)
        if any(abs((alpha + beta * low[1]) - v) <= float(p["roof_top_eaves_snap_m"]) for v in named):
            out.append(r)
    return out


def sloped_top(section, params_: Optional[dict] = None) -> Optional[dict]:
    """The module docstring. ``section``: a ``heights.SectionGeometry``; None when its top is no sloped roof (the reason is then
    in ``sloped_top_why``)."""
    from wenart.sheets import levels as LV

    p = params_ or params()
    why = sloped_top_why(section, p)
    if why is not None:
        return None
    mpu = float(section.mpu)
    runs = _roof_runs(section, p)
    run = max(runs, key=lambda r: (max(q[1] for q in r["points"]), r["span"]))
    pairs = [(m[2][1], float(m[1])) for m in section.marks]
    fit = LV.robust_line(pairs)
    alpha, beta = fit

    def val(y: float) -> float:
        return alpha + beta * y

    low = min(run["points"], key=lambda q: q[1])
    high = max(run["points"], key=lambda q: q[1])
    low_v, high_v = val(low[1]), val(high[1])
    flags = LV.mark_evidence(section.region, [(m[0], float(m[1])) for m in section.marks], alpha, beta)
    seen: dict = {}
    for t, v, _pt, *_rest in section.marks:
        seen.setdefault(round(float(v), 2), t)
    over = float(p["roof_top_ridge_over_run_m"])
    marks_above = []
    for v, t in sorted(seen.items()):
        fl = flags.get(v) or {}
        if v < low_v - float(p["roof_top_eaves_snap_m"]):
            continue
        role = None
        if fl.get("repeated") and not fl.get("on_line") and v >= high_v + over:
            role = "ridge_candidate"
        elif fl.get("on_line"):
            role = "line_mark"                                       # a floor, a slab, a housing's top: a line is drawn at it
        else:
            role = "other_mark"                                      # no line at it and not over the ridge margin: a landing, a window head, the cut roof's own top
        marks_above.append({"value": v, "role": role, "on_line": bool(fl.get("on_line")), "repeated": bool(fl.get("repeated")),
                            "text": str(t.text).strip(), "entity": getattr(t, "id", None)})
    cands = [m for m in marks_above if m["role"] == "ridge_candidate"]
    ridge = min(cands, key=lambda m: m["value"]) if cands else None
    near = [m for m in marks_above if m["on_line"] and m["repeated"] and abs(m["value"] - low_v) <= float(p["roof_top_eaves_snap_m"])]
    eaves = min(near, key=lambda m: abs(m["value"] - low_v)) if near else None
    if ridge is None:
        return None
    rid = getattr(section.region, "id", None)
    under = [m for m in marks_above if m["role"] == "other_mark" and m["repeated"] and m["value"] > high_v]
    margin_note = (f"; the margin is {over:.2f} m"
                   + (f" (the repeated mark {', '.join(m['text'] for m in under)} stands {min(m['value'] for m in under) - high_v:.2f} m over the run and is under it: "
                      f"no ridge)" if under else "")
                   + (f"; the lowest of {len(cands)} ridge candidates is taken, the others listed" if len(cands) > 1 else "")
                   + " (both are tuned on one project: open user decision)")
    return {"region_id": rid, "pitch_deg": run["pitch_deg"],
            "run": {"low_value": round(low_v, 3), "high_value": round(high_v, 3), "span_m": round(run["span"] * mpu, 2),
                    "line_ids": run["ids"] or list(section.profile_ids or [])[:4], "pieces": run["pieces"], "slant_lines": int(section.roof_lines)},
            "eaves_mark": eaves, "ridge_mark": ridge, "marks_above": marks_above,
            "reason": (f"section {rid} draws {int(section.roof_lines)} slanted lines over its top slab band; a run of "
                       f"{run['pieces']} piece(s) of {run['pitch_deg']:.1f} degrees spans {run['span'] * mpu:.1f} m, rising from "
                       f"{low_v:+.2f} to {high_v:+.2f}, and the mark {ridge['text']} (repeated, no line at it) stands "
                       f"{ridge['value'] - high_v:.2f} m over its high end: a pitched roof, its ridge at that mark" + margin_note)}


def sloped_top_why(section, p: Optional[dict] = None) -> Optional[str]:
    """Why a section's top is no sloped roof (None when the first three tests hold; the ridge mark is tested by ``sloped_top``)."""
    p = p or params()
    if section is None or not getattr(section, "mpu", None):
        return "no section with a unit"
    if int(getattr(section, "roof_lines", 0) or 0) < int(p["roof_top_slant_lines_min"]):
        return f"{int(getattr(section, 'roof_lines', 0) or 0)} slanted line(s) over the top slab band (needs {int(p['roof_top_slant_lines_min'])})"
    prof = getattr(section, "profile", None) or []
    if len(prof) < 2:
        return "no roof profile"
    mpu = float(section.mpu)
    if not any(r["span"] * mpu >= float(p["roof_top_run_min_m"])
               for r in _runs(prof, section.profile_ids, float(p["roof_top_run_pitch_tol_deg"]))):
        return f"no run of one pitch spanning {float(p['roof_top_run_min_m']):.1f} m in its roof profile"
    if not _roof_runs(section, p):
        return (f"no run of one pitch starts at an outer wall (within {float(p['roof_top_run_wall_m']):.1f} m) or at the floor mark "
                f"of a roof storey the section names: a canopy, a lift overrun or a parapet, no roof")
    if len(getattr(section, "marks", None) or []) < int(p["roof_top_marks_min"]):
        return "too few level marks to fit printed values against height"
    return None
