"""F1 item 3: a roof over the top storey where none is read (switch ``f1_roof_cover``, lesson UL721).

A building of several storeys that shows no roof (no roof drawn, none in a section or on a site plan: ``roof: null``) is
completed with a flat roof over its top storey (``roof.flat_roof``; height, outline and thickness assumed by
``roof.derive``), labelled ``inferred`` with the rule and the reason, listed in ``building["completions"]`` (before this
round the build only warned "roof: null"). A roof that is read keeps what is read (drawn planes, type, heights); when its
stored outline leaves rooms of the top storey outside it (a room of an inhabited type with at least ``roof_room_min_m2`` of
its floor farther than ``roof_tol_m`` outside), the outline grows to the union of the outline and those rooms (not their
convex hull: an L-shaped storey gets no roof over the notch of its terrace; a room that touches nothing of the outline within
``roof_tol_m`` stays outside and is named in the record) (``outline_before`` and ``completed_by`` kept on the roof record; the drawn planes are never changed). A roof without a stored
outline is derived from the top storey's walls and covers its rooms by construction. Pure (shapely); no AI; no project name."""
from __future__ import annotations

import copy
from typing import Optional

from shapely.geometry import Polygon
from shapely.ops import unary_union

from wenart.blender import complete as C

RULE = "f1_roof_cover"


def _poly(points) -> Optional[Polygon]:
    try:
        p = Polygon([(float(x), float(y)) for x, y, *_ in points])
    except (TypeError, ValueError):
        return None
    if len(p.exterior.coords) < 4:
        return None
    return p if p.is_valid else p.buffer(0)


def top_level(building: dict) -> Optional[dict]:
    levels = [lv for lv in building.get("levels") or [] if lv.get("id")]
    return max(levels, key=lambda lv: float(lv.get("elevation") or 0.0)) if levels else None


def off_rooms(vb: dict, roof: dict, p: dict) -> list:
    """``[(room id, m2 off)]``: rooms of the roof's storey of an inhabited type with floor beyond the stored outline."""
    from wenart.blender import outdoor as OD

    out_poly = _poly(roof.get("outline") or [])
    if out_poly is None:
        return []
    lid = roof.get("over_level_id")
    no_types = {str(t) for t in p["slab_no_types"]}
    tol = float(p["roof_tol_m"])
    rows = []
    for r in vb.get("rooms") or []:
        if r.get("level_id") != lid or str(r.get("room_type") or "").lower() in no_types or OD.open_air_room(r):
            continue
        rp = _poly(r.get("polygon") or [])
        if rp is None:
            continue
        off = rp.difference(out_poly.buffer(tol)).area
        if off >= float(p["roof_room_min_m2"]):
            rows.append((r["id"], round(off, 3)))
    return rows


def complete(vb: dict, p: Optional[dict] = None) -> list:
    """Complete the roof of the build's building ``vb`` (in place; returns the new records)."""
    from wenart.blender import roof as R

    p = p or C.params()
    made = []
    levels = vb.get("levels") or []
    if len(levels) < 1:
        return made
    roof = vb.get("roof")
    if not isinstance(roof, dict):
        top = top_level(vb)
        flat = R.flat_roof(vb)
        reason = (f"no roof is read (none drawn, none in a section or on a site plan): a flat roof over the top storey "
                  f"{top['id']} is completed, its height, outline and thickness assumed ({RULE})")
        flat["inferred"] = True
        flat["inference"] = {"rule": RULE, "reason": reason}
        flat["evidence"] = [C.evidence(RULE, reason)]
        vb["roof"] = flat
        made.append(C.record(vb, RULE, "roof_flat", top["id"], ["roof"], reason, {"over_level_id": top["id"]}))
        return made
    rows = off_rooms(vb, roof, p)
    if rows:
        tol = float(p["roof_tol_m"])
        base = _poly(roof["outline"])
        rp = {rid: _poly(next(r for r in vb["rooms"] if r["id"] == rid)["polygon"]) for rid, _ in rows}
        # the union, its hairline gaps closed (a room that leaves a few cm to the outline): the outline stays one polygon
        merged = unary_union([q.buffer(tol / 2.0, join_style=2) for q in [base] + [q for q in rp.values() if q is not None]]).buffer(-tol / 2.0, join_style=2)
        parts = [g for g in ([merged] if merged.geom_type == "Polygon" else list(getattr(merged, "geoms", [])))
                 if g.geom_type == "Polygon" and g.area > 1e-6]
        keep = next((g for g in parts if g.intersects(base)), None)
        if keep is None:
            return made
        apart = [rid for rid, _ in rows if rp[rid] is None or rp[rid].intersection(keep).area < 0.5 * rp[rid].area]
        rows = [(rid, a) for rid, a in rows if rid not in apart]
        if not rows:
            return made
        roof = copy.deepcopy(roof)
        roof["outline_before"] = copy.deepcopy(roof["outline"])
        roof["outline"] = [[round(x, 3), round(y, 3)] for x, y in list(keep.exterior.coords)[:-1]]
        reason = (f"the roof's outline leaves {len(rows)} room(s) of {roof.get('over_level_id')} outside it "
                  f"({', '.join(r for r, _ in rows[:4])}{' ...' if len(rows) > 4 else ''}): it grows to the union of the outline "
                  f"and those rooms; the drawn planes stay ({RULE})"
                  + (f"; {', '.join(apart)} touch nothing of the outline and stay outside it" if apart else ""))
        roof["completed_by"] = {"rule": RULE, "reason": reason, "rooms": [r for r, _ in rows]}
        vb["roof"] = roof
        made.append(C.record(vb, RULE, "roof_outline", roof.get("over_level_id"), ["roof"] + [r for r, _ in rows], reason,
                             {"rooms": dict(rows), "left_apart": apart}))
    return made
