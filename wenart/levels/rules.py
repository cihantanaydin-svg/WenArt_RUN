"""The level rules the build and the levels share (pure; 28 Oct 2026).

``BUILTIN_PARAMS`` (a copy of the ``levels:`` block of wenart/defaults.yaml and the brief's ``levels:`` defaults),
``level_params`` (the rules with a brief's ``levels:`` block over them), ``steps_for`` (an outdoor or inner flight for
a rise) and ``ramp_for`` (a ramp by the slope table). ``wenart.levels.model`` re-exports them.

Why here: the site grading (``wenart.blender.grading``, user feedback on real04 run 20261028-005318-full: "Better
solutions needed for the elevation difference outside") builds garden flights and ramps by these rules inside
Blender; ``wenart.levels.model`` also reads the sheets, so the build would carry the whole sheet pipeline in its
import closure (the build fingerprint, tests/test_blender_look.py) if it imported the rules from there.
"""
from __future__ import annotations

import copy
import math
from typing import Optional


def _r(v: float, nd: int = 3) -> float:
    return round(float(v), nd) + 0.0


# A copy of the ``levels:`` block of wenart/defaults.yaml and of the brief's ``levels:`` defaults (tests pin it): the
# code runs where PyYAML is missing.
# One list of the room types that are open air (round S7, review pass 1: it stood in two modules): a drawn open-air room is
# no part of the building (``levels.outdoor``, ``ingest.outdoor_checks``)
OPEN_AIR_ROOM_TYPES = ("balcony", "terrace", "roof_terrace", "loggia", "veranda", "patio", "porch", "garden", "deck")

BUILTIN_PARAMS = {
    "ground_rise": 0.15, "accessible_entrance": False,
    "flush_max": 0.05, "riser_max_outdoor": 0.15, "riser_min_outdoor": 0.10, "riser_max_indoor": 0.18, "tread": 0.30,
    "tread_min": 0.28, "step_rule": [0.58, 0.66], "landing_depth": 1.20, "landing_extra_width": 0.60,
    "landing_every_risers": 12, "handrail_from": 0.45, "cheek_wall_from": 0.45,
    "ramp_slopes": [[0.15, 0.0833], [0.50, 0.0714], [1.00, 0.0625], [99.0, 0.05]], "ramp_handrail_from": 0.15,
    "ramp_width": 1.20, "drive_slope": 0.12, "drive_extra_width": 0.60, "door_into_air": 1.50, "door_ground_reach": 5.0, "door_mark_reach": 1.5, "ground_reach": 25.0,
    "ground_outlier": 3.0, "room_offset_max": 1.0, "plane_residual": 0.10, "terrain_blend": 20.0, "plinth_min": 0.15,
    "mark_tol": 0.02, "parapet": 0.30,
    "railing_height_m": 1.00, "railing_facade_min_m": 1.0, "partner_gap_m": [0.05, 0.60], "partner_overlap_m": 0.3,   # round R5 (cause 5): ``levels.outdoor.SPACE`` reads them from here
    # round S3 (13 Dec 2026): an open-air region closed by the drawn outer line of the slab (``levels.outdoor.close_region``, pass ``outer_line``)
    "outer_line_gap_m": 0.5, "outer_line_area_tol": 0.15, "outer_line_area_max_off": 0.35,
    "slab_box_tol_m": 0.25,
    # round S15 (17 Dec 2026): the drawn rectangle of an outdoor space (``levels.outdoor.drawn_rectangle``) and the printed-area conformance (``outdoor_area``)
    "outdoor_area_tol": 0.10, "rect_side_cover": 0.75, "rect_ends_cover": 0.3, "rect_sides_min": 4, "rect_sides_min_candidate": 3, "rect_finish_max": 400, "rect_object_unstated_kinds": [], "rect_short_lines_max": 5, "rect_snap_m": 0.03, "rect_axis_tol": 0.02,
    "rect_facade_overlap_max": 0.05, "rect_coords_max": 30, "rect_min_side_m": 0.6, "rect_max_side_m": 15.0, "rect_lean_m": 0.35, "outline_candidate_band": 0.35, "outline_candidates_max": 4,
    "rect_unstated_m2": {"balcony": [1.5, 12.0], "porch": [1.5, 15.0], "canopy": [1.0, 30.0]},
    "balcony_door_edge_m": 0.10,   # round S3: an inferred balcony door keeps this far from the corner its face ends in (``ingest.completion``)
    # round S7 (13 Dec 2026): a canopy label is a roof over its door (``levels.outdoor.canopy_space``; a brief's ``levels:`` block may set them: the levels stage runs after the brief)
    "canopy_door_reach_m": 4.5, "canopy_depth_m": 1.5, "canopy_depth_min_m": 0.8, "canopy_depth_max_m": 4.0,
    "canopy_side_m": 0.5, "canopy_head_gap_m": 0.10, "canopy_label_margin_m": 0.3,
    "canopy_storey_reach_m": 3.0, "canopy_door_height_m": 2.1, "canopy_min_area_m2": 0.3, "canopy_open_edge_m": 0.3,
    "canopy_mark_reach_m": 1.0, "canopy_slab_max_m": 0.5, "canopy_span_reach_m": 8.0, "canopy_span_max_m": 7.0, "canopy_wing_m": 0.5, "door_probe_m": 0.3,
    "roof_surface_support_min": 0.5, "roof_surface_parapet_m": 0.30, "roof_surface_parapet_t_m": 0.2,
    # round S21 (18 Dec 2026): an unlabelled strip between a glazing wall and a continuous drawn outer line, holding outdoor furniture
    # (``ingest.outdoor_strips``; read at reading time through ``outdoor_strips.strip_params``, which reads the defaults.yaml ``levels:`` block)
    "strip_depth_min_m": 0.6, "strip_depth_max_m": 3.0, "strip_glazing_share_min": 0.5, "strip_outer_cover_min": 0.9,
    "strip_end_cover_min": 0.8, "strip_double_gap_m": 0.30, "strip_double_gap_min_m": 0.03, "strip_line_snap_m": 0.03, "strip_axis_tol": 0.02,
    "strip_line_min_m": 0.3, "strip_furniture_min": 1, "strip_above_cover_min": 0.8, "strip_cell_min_m": 0.6,
    "strip_cell_min_m2": 1.5, "strip_cell_max_m2": 40.0, "strip_span_tol_m": 0.15, "strip_obstacle_m2": 0.02,
    "strip_parapet_m": 1.00, "strip_parapet_t_min_m": 0.10, "strip_room_share_max": 0.5,
    "strip_wall_min_m": 1.0, "strip_wall_t_m": 0.1, "strip_wall_t_min_m": 0.02, "strip_window_tol_m": 0.1, "strip_cross_axis_tol": 0.1, "strip_outer_min_m": 1.0, "strip_inset_m": 0.02, "strip_partner_cover_min": 0.81, "strip_confidence": 0.7,
    "street_door_tol_m": 1.0, "entrance_pin_reach_m": 0.3,    # round S5 (13 Dec 2026): ``levels.model.street_storey`` and ``_entrance_pins``
}


# The ``levels:`` keys the drawing's outdoor-space reading (``levels.outdoor.SPACE``, ``reading_check``) takes from here at import: a brief
# cannot reach them (the reading runs before the brief is applied), so ``level_params`` warns when a brief sets one to another value.
# Round S3 (13 Dec 2026) added the ``outer_line_*`` / ``slab_box_tol_m`` keys of the outer-line pass and of the slab clip and ``balcony_door_edge_m`` of the inferred balcony door.
READING_TIME_KEYS = ("railing_height_m", "railing_facade_min_m", "partner_gap_m", "partner_overlap_m",
                     "outer_line_gap_m", "outer_line_area_tol", "outer_line_area_max_off",
                     "slab_box_tol_m", "balcony_door_edge_m",
                     "outdoor_area_tol", "outline_candidate_band", "outline_candidates_max", "rect_side_cover", "rect_ends_cover", "rect_sides_min", "rect_sides_min_candidate", "rect_finish_max", "rect_object_unstated_kinds", "rect_short_lines_max", "rect_snap_m", "rect_axis_tol",
                     "rect_facade_overlap_max", "rect_coords_max", "rect_min_side_m", "rect_max_side_m", "rect_lean_m", "rect_unstated_m2",
                     # round S21: the strip reading (``ingest.outdoor_strips``) and the strip's guard (``levels.outdoor``)
                     "strip_depth_min_m", "strip_depth_max_m", "strip_glazing_share_min", "strip_outer_cover_min", "strip_end_cover_min",
                     "strip_double_gap_m", "strip_double_gap_min_m", "strip_line_snap_m", "strip_axis_tol", "strip_line_min_m", "strip_furniture_min",
                     "strip_above_cover_min", "strip_cell_min_m", "strip_cell_min_m2", "strip_cell_max_m2", "strip_span_tol_m", "strip_obstacle_m2", "strip_parapet_m", "strip_parapet_t_min_m", "strip_room_share_max",
                     "strip_wall_min_m", "strip_wall_t_m", "strip_wall_t_min_m", "strip_window_tol_m", "strip_cross_axis_tol", "strip_outer_min_m", "strip_inset_m", "strip_partner_cover_min", "strip_confidence")


def entrance_eligible(rec) -> bool:
    """Whether a ``site.entrances`` record can be the building's entrance (pure; 13 Dec 2026, round S5, review 3: the one
    rule every module takes): not a door into the air, and not a door under the ground unless the drawing gives it a way
    down (``reached_by``: a drawn ramp or flight, written by ``levels.model._entrances``)."""
    return (isinstance(rec, dict) and not rec.get("into_air")
            and not (rec.get("below_ground") and not rec.get("reached_by")))


def eligible_entrances(building: dict) -> list:
    """The ``site.entrances`` records that ``entrance_eligible`` keeps, in order."""
    site = (building or {}).get("site")
    return [r for r in ((site or {}).get("entrances") or []) if entrance_eligible(r)] if isinstance(site, dict) else []


def main_entrance_of(building: dict) -> Optional[dict]:
    """The main entrance record: the eligible one marked ``main``, else the first eligible one, else None."""
    recs = eligible_entrances(building)
    return next((r for r in recs if r.get("main")), None) or (recs[0] if recs else None)


def ground_floor_of(levels, level_inference: Optional[dict] = None) -> Optional[dict]:
    """The ground floor among ``levels`` (pure; 13 Dec 2026, round S5: the one rule every module takes, none keeps its own
    copy): the street storey the levels model decided when it differs from the title's
    (``level_inference["street_storey"]`` with ``changed``), else the level of order 0, else the lowest at or above -0.5 m,
    else the lowest. ``levels`` need not be sorted; None for none."""
    order = sorted((lv for lv in levels or [] if isinstance(lv, dict) and lv.get("id")),
                   key=lambda lv: (float(lv.get("elevation") or 0.0), str(lv["id"])))
    if not order:
        return None
    st = (level_inference or {}).get("street_storey") if isinstance(level_inference, dict) else None
    if isinstance(st, dict) and st.get("changed"):
        named = [lv for lv in order if lv["id"] == st.get("id")]
        if named:
            return named[0]
    zero = [lv for lv in order if lv.get("order") == 0]
    up = [lv for lv in order if float(lv.get("elevation") or 0.0) >= -0.5]
    return (zero or up or order)[0]


def at_or_above_street(level: dict, levels, level_inference: Optional[dict] = None) -> bool:
    """Whether ``level`` stands at or above the street storey (pure; merge round M2, 13 Dec 2026): its floor is not below the floor of
    ``ground_floor_of`` (the street storey the levels model decided, else the one of order 0 ...). The one test every module takes
    for "this storey is below the street"; a variant of a level counts as the base level it repeats."""
    base = [lv for lv in levels or [] if isinstance(lv, dict) and not lv.get("base_level_id")]
    gf = ground_floor_of(base, level_inference)
    if gf is None or not isinstance(level, dict) or level.get("elevation") is None:
        return False
    return float(level["elevation"]) >= float(gf.get("elevation") or 0.0) - 1e-6


def is_base_storey(level: dict, levels, level_inference: Optional[dict] = None) -> bool:
    """Whether the facade scheme's base cladding covers ``level`` (pure; merge round M5, 14 Dec 2026, finding 9 of the combined review):
    the street storey itself and every storey under it, whatever its title says (``ground_floor_of``, the street storey the levels
    model decided). Round M2 relabelled real13's drawn basement L-1, the street storey, as a floor, and the cladding that chose by
    ``kind == "basement"`` gave it no stone base. A roof, site or terrain level has none; the storeys above the street storey take the
    scheme's upper cladding as before."""
    if not isinstance(level, dict) or level.get("elevation") is None or level.get("kind") in ("roof", "site", "terrain"):
        return False
    base = [lv for lv in levels or [] if isinstance(lv, dict) and not lv.get("base_level_id")]
    gf = ground_floor_of(base, level_inference)
    return gf is not None and float(level["elevation"]) <= float(gf.get("elevation") or 0.0) + 1e-6


def is_basement(level: dict, levels, level_inference: Optional[dict] = None) -> bool:
    """Whether ``level`` is a basement (pure; merge round M2, finding 3 of the combined review: round S5 made real13's titled
    basement L-1 the street storey, and round L4 still took it for a basement, so the open-sky parts of the slab over it had no roof
    finish and ``_basements`` listed it): a storey the drawing or the reading calls a basement (``kind``) that lies below the street
    storey. A storey at or above the street storey is no basement, whatever its title says (``relabel_street_basements``)."""
    return isinstance(level, dict) and level.get("kind") == "basement" and not at_or_above_street(level, levels, level_inference)


def relabel_street_basements(levels, level_inference: Optional[dict] = None) -> list:
    """In place: the levels typed ``basement`` that stand at or above the street storey become ``floor`` (merge round M2); the
    title stays as drawn: ``drawn_kind`` keeps the kind the reading gave, ``adjusted_by_ai`` carries the reason (by code), the
    ``label`` is never touched. ``[{"level_id", "drawn_kind", "kind", "reason"}]`` for the log (empty when none changed)."""
    out = []
    base = [lv for lv in levels or [] if isinstance(lv, dict) and not lv.get("base_level_id")]
    gf = ground_floor_of(base, level_inference)
    for lv in levels or []:
        if not (isinstance(lv, dict) and lv.get("kind") == "basement" and at_or_above_street(lv, levels, level_inference)):
            continue
        why = (f"{lv.get('id')} (titled {lv.get('label')!r}, kind basement) stands at or above the street storey "
               f"{gf.get('id') if gf else '?'}: a storey at the street is no basement, whatever its title says")
        lv["drawn_kind"] = lv.get("drawn_kind") or "basement"
        lv["kind"] = "floor"
        lv["adjusted_by_ai"] = {"reason": why, "by": "code", "changed": {"kind": "basement"}}
        out.append({"level_id": lv.get("id"), "drawn_kind": lv["drawn_kind"], "kind": "floor", "reason": why})
    return out


def _default_params() -> dict:
    out = copy.deepcopy(BUILTIN_PARAMS)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        out.update(copy.deepcopy(data.get("levels") or {}))
        out.update(copy.deepcopy((data.get("brief") or {}).get("levels") or {}))
    except (ImportError, OSError):              # Blender's Python: the built-in copy
        pass
    return out


def _brief_values(brief: Optional[dict]) -> dict:
    from wenart.brief import levels_block

    return levels_block(brief)


def level_params(brief: Optional[dict] = None) -> dict:
    """The level rules (``wenart/defaults.yaml`` ``levels:`` and the brief's ``levels:`` defaults) with the brief's
    ``levels:`` block over them (a ``load_brief`` result or a raw brief). A brief value of the wrong type is not
    used (``_warnings``); ``_from_brief`` lists the keys the brief set."""
    params = _default_params()
    params["_from_brief"], params["_warnings"] = [], []
    for key, given in sorted(_brief_values(brief).items()):
        if key not in params or key.startswith("_"):
            params["_warnings"].append(f"brief levels.{key}: unknown key, not used")
            continue
        want = params[key]
        ok = (isinstance(want, bool) and isinstance(given, bool)) or \
            (isinstance(want, (int, float)) and not isinstance(want, bool) and isinstance(given, (int, float))
             and not isinstance(given, bool) and given >= 0) or \
            (isinstance(want, list) and isinstance(given, list) and len(given) == len(want) or
             (key == "ramp_slopes" and isinstance(given, list) and given))
        if not ok:
            params["_warnings"].append(f"brief levels.{key}: {given!r} is not a {type(want).__name__}; "
                                       f"{want!r} used")
            continue
        if key in READING_TIME_KEYS:
            # round R7 (cause 4): the outdoor-space reading (``levels.outdoor.SPACE``) runs on the drawing before any brief is applied: the default stands
            # and the warning says so (a value equal to the default is no news)
            if given != params[key]:
                params["_warnings"].append(f"brief levels.{key}: {given!r} is read by the drawing's outdoor-space reading, which runs before the brief: "
                                           f"not used in this run ({params[key]!r} stands; change it in levels.rules.BUILTIN_PARAMS and defaults.yaml levels:)")
            continue
        params[key] = copy.deepcopy(given)
        params["_from_brief"].append(key)
    return params


def steps_for(rise: float, width: float, params: dict, outdoor: bool = True) -> Optional[dict]:
    """The flight for ``rise`` (m): ``n = ceil(rise / riser_max)`` risers of ``rise / n``, ``tread`` deep, in flights
    of at most ``landing_every_risers`` (intermediate landings between them); handrails and cheek walls above their
    thresholds. None for a flush rise."""
    if rise <= float(params["flush_max"]):
        return None
    rmax = float(params["riser_max_outdoor" if outdoor else "riser_max_indoor"])
    n = max(1, int(math.ceil(rise / rmax - 1e-9)))
    riser = rise / n
    # tread: the rule's at least, deeper when low risers need it to keep 2 R + T within the step rule
    tread = max(float(params["tread"]), math.ceil((float(params["step_rule"][0]) - 2 * riser) * 100 - 1e-6) / 100.0)
    per = max(1, int(params["landing_every_risers"]))
    flights, left = [], n
    while left > 0:
        k = min(per, left)
        flights.append(k)
        left -= k
    return {"count": n, "riser": _r(riser, 4), "tread": _r(tread), "rule_2r_t": _r(2 * riser + tread, 4),
            "flights": flights, "intermediate_landings": len(flights) - 1,
            "width": _r(width), "handrails": rise > float(params["handrail_from"]),
            "cheek_walls": rise > float(params["cheek_wall_from"]),
            "run": _r((n - len(flights)) * tread + (len(flights) - 1) * float(params["landing_depth"]))}


def drive_for(rise: float, width: float, params: dict) -> Optional[dict]:
    """12 Nov 2026 (real07, user correction C0045: "a car should be able to enter and exit"): the drive of a garage
    door ``rise`` above the ground: a ramp straight out from the door, the door's ``width`` + ``drive_extra_width``
    wide, at ``drive_slope``; no landing, no handrails. None for a flush rise."""
    if rise <= float(params["flush_max"]):
        return None
    slope = float(params["drive_slope"])
    return {"slope": _r(slope, 4), "ratio": f"1:{round(1.0 / slope):d}", "length": _r(rise / slope),
            "width": _r(width + float(params["drive_extra_width"])), "handrails": False, "along": "straight_out",
            "drive": True}


def ramp_for(rise: float, params: dict) -> Optional[dict]:
    """The ramp for ``rise`` by the slope table (``ramp_slopes``: rise up to -> slope), None for a flush rise."""
    if rise <= float(params["flush_max"]):
        return None
    slope = None
    for limit, s in params["ramp_slopes"]:
        if rise <= float(limit) + 1e-9:
            slope = float(s)
            break
    slope = slope if slope is not None else float(params["ramp_slopes"][-1][1])
    return {"slope": _r(slope, 4), "ratio": f"1:{round(1.0 / slope):d}", "length": _r(rise / slope),
            "width": _r(params["ramp_width"]), "handrails": rise > float(params["ramp_handrail_from"]),
            "along": "facade"}
