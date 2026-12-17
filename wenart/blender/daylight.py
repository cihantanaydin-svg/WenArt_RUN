"""Looks round L7 (15 Dec 2026): the hour of day and the sky turned per exterior view, so every view shows a sunny day.

Why. Round L5 gave every view of a project the same sky class and the same sun azimuth (a drawn north is never turned), so a
view looked into whatever the HDRI had there: the views whose camera faces the sun's side, or whose sky behind the building was
the HDRI's hazy horizon band, still read as a flat grey day with the facade in shade (user, 14 Dec 2026: "Terrible renders";
the L5 meter judged them fine: sky saturation 0.17 against its floor 0.12). A photographer picks the hour for the facade, not
the facade for the hour: the north is drawn, the hour is free.

What (pure functions here, bpy only in ``apply_view``; ``build.main`` calls ``choose_project`` after the exterior set is
planned and ``sky_candidates`` after the cloud layer is built; ``render.RenderRun.render`` applies and meters one view):

1. The hour (``solar_position``, ``choose_hour``, ``choose_project``). The sun follows the real sun path of the site: its
   latitude band (``latitude_by_climate``: the project's climate, ``site.climate_of``, else ``latitude_deg``) on the design day
   ``declination_deg`` (0 = an equinox: a sunny day every project can have), hour by hour inside ``hour_range`` (solar time).
   Per view the hour is chosen so that the sun stands behind the camera within ``sun_behind_camera_max_deg`` of straight behind
   (the facade the camera sees is lit from the camera's side) and ``sun_elevation_min_deg`` or more above the horizon (at most
   ``sun_elevation_max_deg``); among those the hour whose sun models the seen facades best (``sunny.modelling_record``), then
   the one in round L5's elevation band, then the one whose sun stands nearest ``sun_elevation_preferred_deg`` (35). A view that faces the sun's side (no hour qualifies) gets
   the hour whose sun is nearest to behind the camera, and a note. The north is the drawn north (the path is turned by it); where
   none is drawn the compass means nothing and the path is turned the least angle (steps of ``north_step_deg``, at most
   ``north_turn_max_deg``) that gives the most views an hour: one north for the project. A drawn north keeps round L5's sun
   (``retime_north_drawn`` false: ``held_hour``), as does a view whose every tried hour the model's sunlit check refused (a note and a
   build warning). Every choice is ``decided_by: code``.
2. The sky turned (``sky_choices``, ``sky_profile``, ``choose_rotation``, ``sky_candidates``). The HDRI is measured on itself:
   a low-resolution copy (``sample_px``), the share of saturated blue (blue the largest channel, its saturation) per image column
   over the elevations the view sees above the horizon haze (``view_sky_window``: from ``sky_band_deg`` lower edge to the top of
   the frame). The rotation is the one (steps of ``rotation_step_deg``) that puts the bluest part of the sky in the view's
   horizontal field, where the HDRI's own sun either stands at the chosen sun's azimuth (within ``sun_azimuth_tol_deg``, the
   L5 rule: one sun) or outside the view's field by ``hdri_sun_clear_deg`` (its glow is not in the image; the lamp is the one
   sun). A turn that gains less than ``rotation_gain_min`` over the consistent one is not made. Per view a list of candidates
   (a sky of each allowed class near the view's sun elevation, its best rotation, its blue score), best first.
3. The meter (``sunny_meter``): a view whose sky is at least ``sky_sunny_min_share`` of the frame must show a sky as rendered
   with median saturation at least ``sky_saturation_sunny_min`` and median luminance between ``sky_median_sunny_min`` and
   ``sky_median_sunny_max``. A miss renders the view again with the next candidate (at most ``max_tries`` renders); the view
   keeps the best one; every try is recorded.

All thresholds are named in ``BUILTIN`` here and in ``wenart/defaults.yaml`` ``daylight:`` (Blender's Python has no PyYAML;
tests/test_looks_L7_daylight_20261215.py pins the copy). Every record is ``inferred`` (the documents draw no hour and no sky).
"""
from __future__ import annotations

import math
from typing import Callable, Optional, Sequence

from wenart.blender import sunny as SU

BUILTIN = {
    "enabled": True,                      # the switch: false = the L5 sun and sky for every view (no hour, no turned sky)
    "hour_range": [9.0, 17.0],            # solar time, the hours a view may be lit at
    "hour_step": 0.5,                     # hours tried in steps of this
    "declination_deg": 0.0,               # the design day's solar declination (0 = an equinox: a sunny day at any latitude)
    "latitude_deg": 50.0,                 # the site's latitude band where the climate is not known (temperate Europe)
    "latitude_by_climate": {"temperate": 50.0, "mediterranean": 40.0},   # ... from the project's climate (site.climate_of)
    "sun_behind_camera_max_deg": 60.0,    # the sun stands within this of straight behind the camera
    "sun_elevation_min_deg": 25.0,        # ... and at least this far above the horizon (a sun lower than this casts long shade)
    "sun_elevation_max_deg": 50.0,        # ... and at most this (round L5's upper end)
    "sun_elevation_preferred_deg": None,  # of equal hours the one whose sun stands nearest this; None = materials.EXTERIOR_SKY_LOOK["default_elevation_deg"] (35, the pipeline's sun), read there
    "north_step_deg": 15.0,               # where no north is drawn the sun path is turned in steps of this ...
    "north_turn_max_deg": 180.0,          # ... at most this far (the compass means nothing without a drawn north)
    "retime_north_drawn": False,          # a drawn north keeps round L5's sun (sunny.turn_max_deg_north_drawn 0): no hour is chosen; true = the hour is free (a proposal for the user)
    "verify_tries": 3,                    # the hours tried per view until one is sunlit on the model (exterior.sun_view_record)
    "sample_px": [128, 64],               # the HDRI is measured on a copy of this size (width, height)
    "sky_band_deg": [None, 45.0],         # the elevations of the sky measured: from the lower edge, None = materials.EXTERIOR_CLOUDS["fade_deg"][1] (6: the cloud layer's fade ends there, above the horizon haze), read there, up to this
    "rotation_step_deg": 15.0,            # the HDRI is turned in steps of this
    "rotation_gain_min": 0.02,            # a turn off the sun-consistent one must gain this much blue score
    "hdri_sun_clear_deg": 20.0,           # a turned HDRI's sun stands at least this outside the view's horizontal field
    "sky_blue_min": 0.45,                 # a sky whose best blue score is under this goes behind the others (a hazy or grey sky)
    "max_candidates": 6,                  # skies kept per view (the tries run through them)
    "max_tries": 3,                       # renders of one view at most while the sky misses the sunny targets
    "sky_saturation_sunny_min": 0.16,     # the sky as rendered: median HSV saturation at least this (a blue sky; L5's pull floor is 0.12)
    "sky_median_sunny_min": 0.50,         # ... and median luminance at least this (bright, not a stormy dark sky) ...
    "sky_median_sunny_max": 0.68,         # ... and at most this (a pale, milky sky is not a sunny blue one; the pull's own top, 0.8, stays)
    "share_bin": 0.05,                    # hours whose modelled facade share differs by less than this rank as equal (then the elevation decides)
    "median_miss_weight": 4.0,            # meter_score: a median this many times its miss from the target window costs this much of the saturation ratio
    "sky_sunny_min_share": 0.20,          # the meter judges a view whose sky is at least this share of the frame (an aerial's sliver of horizon is not judged)
}
ENABLED = BUILTIN["enabled"]
HOUR_RANGE = tuple(BUILTIN["hour_range"])
HOUR_STEP = BUILTIN["hour_step"]
DECLINATION_DEG = BUILTIN["declination_deg"]
LATITUDE_DEG = BUILTIN["latitude_deg"]
LATITUDE_BY_CLIMATE = dict(BUILTIN["latitude_by_climate"])
SUN_BEHIND_CAMERA_MAX_DEG = BUILTIN["sun_behind_camera_max_deg"]
SUN_ELEVATION_MIN_DEG = BUILTIN["sun_elevation_min_deg"]
SUN_ELEVATION_MAX_DEG = BUILTIN["sun_elevation_max_deg"]
NORTH_STEP_DEG = BUILTIN["north_step_deg"]
NORTH_TURN_MAX_DEG = BUILTIN["north_turn_max_deg"]
VERIFY_TRIES = BUILTIN["verify_tries"]
SAMPLE_PX = tuple(BUILTIN["sample_px"])
ROTATION_STEP_DEG = BUILTIN["rotation_step_deg"]
ROTATION_GAIN_MIN = BUILTIN["rotation_gain_min"]
HDRI_SUN_CLEAR_DEG = BUILTIN["hdri_sun_clear_deg"]
SKY_BLUE_MIN = BUILTIN["sky_blue_min"]
MAX_CANDIDATES = BUILTIN["max_candidates"]
MAX_TRIES = BUILTIN["max_tries"]
SKY_SATURATION_SUNNY_MIN = BUILTIN["sky_saturation_sunny_min"]
SKY_MEDIAN_SUNNY_MIN = BUILTIN["sky_median_sunny_min"]
SKY_MEDIAN_SUNNY_MAX = BUILTIN["sky_median_sunny_max"]
SKY_SUNNY_MIN_SHARE = BUILTIN["sky_sunny_min_share"]

# the nodes of the exterior world that a view's sun and sky touch (materials.exterior_world_nodes / _cloud_nodes)
NODE_SKY_CAMERA = "wenart_sky_camera_texture"       # = materials.SKY_CAMERA_TEXTURE
NODE_SKY_LIGHTING = "wenart_sky_lighting_texture"   # = materials.SKY_LIGHTING_TEXTURE
NODE_BG_CAMERA = "wenart_sky_camera"
NODE_BG_LIGHTING = "wenart_sky_lighting"
NODE_BG_CLOUD_LIGHTING = "wenart_clouds_lighting"
NODE_MAPPING = "wenart_clouds_mapping"
NODE_ENV = "wenart_clouds_hdri"
NODE_CLIP = "wenart_clouds_clip"
NODE_GAIN = "wenart_clouds_gain"


def cfg_of(cfg: Optional[dict] = None) -> dict:
    """``BUILTIN`` with the keys of ``cfg`` over it (pure)."""
    return dict(BUILTIN, **(cfg or {}))


def preferred_elevation(cfg: Optional[dict] = None) -> float:
    """The sun elevation of equal hours' tie-break (pure): ``sun_elevation_preferred_deg``, or where it is None the pipeline's own
    sun, ``materials.EXTERIOR_SKY_LOOK["default_elevation_deg"]`` (review L7 F10: read, not copied)."""
    v = cfg_of(cfg)["sun_elevation_preferred_deg"]
    if v is None:
        from wenart.blender import materials as M

        return float(M.EXTERIOR_SKY_LOOK["default_elevation_deg"])
    return float(v)


def sky_band(cfg: Optional[dict] = None) -> tuple[float, float]:
    """``(lower, upper)`` elevation of the sky measured (pure): ``sky_band_deg``; a lower edge of None is where the cloud layer's fade
    ends (``materials.EXTERIOR_CLOUDS["fade_deg"][1]``: above the horizon haze; review L7 F10: read, not copied)."""
    lo, hi = cfg_of(cfg)["sky_band_deg"]
    if lo is None:
        from wenart.blender import materials as M

        lo = M.EXTERIOR_CLOUDS["fade_deg"][1]
    return float(lo), float(hi)


# --------------------------------------------------------------------------
# 1. the hour
# --------------------------------------------------------------------------

def solar_position(hour: float, latitude_deg: float, declination_deg: float) -> dict:
    """The sun's compass azimuth (clockwise from true north) and elevation at a solar ``hour`` (12.0 = noon) for a northern
    ``latitude_deg`` and a solar ``declination_deg`` (pure; the textbook formulas: sin e = sin lat sin dec + cos lat cos dec cos H,
    azimuth = atan2(sin H, cos H sin lat - tan dec cos lat) + 180, H = 15 degrees x (hour - 12))."""
    lat, dec = math.radians(float(latitude_deg)), math.radians(float(declination_deg))
    h = math.radians(15.0 * (float(hour) - 12.0))
    sin_e = math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(h)
    elevation = math.degrees(math.asin(max(-1.0, min(1.0, sin_e))))
    az = math.degrees(math.atan2(math.sin(h), math.cos(h) * math.sin(lat) - math.tan(dec) * math.cos(lat))) + 180.0
    return {"hour": float(hour), "azimuth_deg": round(az % 360.0, 3), "elevation_deg": round(elevation, 3)}


def clock_text(hour: float) -> str:
    """``14.5`` -> ``"14:30"`` (pure)."""
    minutes = int(round(float(hour) * 60.0))
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def latitude_of(climate: Optional[str], cfg: Optional[dict] = None) -> tuple[float, str]:
    """``(latitude, source)`` for a project's climate (pure): ``latitude_by_climate`` when it names it, else ``latitude_deg``."""
    c = cfg_of(cfg)
    by = c["latitude_by_climate"]
    if climate and climate in by:
        return float(by[climate]), f"the {climate} climate's latitude band"
    return float(c["latitude_deg"]), "the default latitude band" + (f" (climate {climate!r} has none)" if climate else "")


def sun_path(latitude_deg: float, cfg: Optional[dict] = None) -> list[dict]:
    """The day's sun every ``hour_step`` hours of ``hour_range`` (pure): ``[{hour, azimuth_deg (compass), elevation_deg}]``."""
    c = cfg_of(cfg)
    lo, hi = (float(v) for v in c["hour_range"])
    step = float(c["hour_step"])
    out, k = [], 0
    while lo + k * step <= hi + 1e-9:
        out.append(solar_position(lo + k * step, latitude_deg, float(c["declination_deg"])))
        k += 1
    return out


def behind_camera_deg(sun_az: float, view_az: float) -> float:
    """The angle (0..180) between the sun's azimuth and straight behind the camera (pure): 0 = the sun exactly behind the
    camera, 180 = the camera looks into the sun."""
    return round(SU.angle_diff_deg(float(sun_az), float(view_az) + 180.0), 3)


def hour_candidates(view_az: float, facades: Sequence[dict], path: Sequence[dict], frame_offset_deg: float,
                    cfg: Optional[dict] = None) -> list[dict]:
    """Every hour of ``path`` for one view, best first (pure). ``frame_offset_deg``: compass to building frame (the building's
    azimuth = compass azimuth + this: ``-north`` plus the turn of the path where no north is drawn). Each candidate:
    ``{hour, clock, azimuth_deg (building frame), compass_azimuth_deg, elevation_deg, behind_deg, feasible,
    elevation_ok, modelled_share, in_l5_band}``. Order: feasible hours first (behind within ``sun_behind_camera_max_deg`` and
    the elevation inside ``sun_elevation_min_deg`` .. ``sun_elevation_max_deg``) by the modelled share of the seen facades (to
    ``share_bin``), the L5 elevation band, the sun nearest ``sun_elevation_preferred_deg``, the earlier hour; then the others by the angle off straight behind the camera. Hours with
    the sun under ``sun_elevation_min_deg`` are never first when any other exists."""
    c = cfg_of(cfg)
    emin, emax = float(c["sun_elevation_min_deg"]), float(c["sun_elevation_max_deg"])
    band = SU.ELEVATION_DEG
    out = []
    for p in path:
        az = (float(p["azimuth_deg"]) + float(frame_offset_deg)) % 360.0
        e = float(p["elevation_deg"])
        behind = behind_camera_deg(az, view_az)
        elevation_ok = emin - 1e-9 <= e <= emax + 1e-9
        rec = SU.modelling_record(facades, view_az, az)
        out.append({"hour": float(p["hour"]), "clock": clock_text(p["hour"]), "azimuth_deg": round(az, 3),
                    "compass_azimuth_deg": float(p["azimuth_deg"]), "elevation_deg": e, "behind_deg": behind,
                    "feasible": bool(elevation_ok and behind <= float(c["sun_behind_camera_max_deg"]) + 1e-9),
                    "elevation_ok": bool(elevation_ok), "modelled_share": float(rec["modelled_share"]),
                    "in_l5_band": bool(band[0] - 1e-9 <= e <= band[1] + 1e-9)})
    pref = preferred_elevation(c)
    bin_ = float(c["share_bin"])
    out.sort(key=lambda r: ((0, -round(r["modelled_share"] / bin_) * bin_, not r["in_l5_band"], abs(r["elevation_deg"] - pref), r["hour"])
                            if r["feasible"] else
                            (1, not r["elevation_ok"], r["behind_deg"], abs(r["elevation_deg"] - pref), r["hour"])))
    return out


def held_hour(view_az: float, facades: Sequence[dict], sun_az: float, sun_el: float, why: str, kind: str,
              cfg: Optional[dict] = None, refused: Optional[Sequence[dict]] = None) -> dict:
    """A view that keeps round L5's sun, no hour chosen (pure): the same record as ``choose_hour`` returns, with ``hour`` None,
    ``clock`` "L5 sun", ``fallback`` ``kind`` (``"north_drawn"``: a drawn north keeps the sun, ``daylight.retime_north_drawn`` off;
    ``"refused"``: every hour tried was refused by the sunlit check) and a ``note`` that says why (``why``). ``sun_az`` /
    ``sun_el``: the L5 sun, building frame. ``feasible`` tells whether that sun stands behind the camera as an hour would need."""
    c = cfg_of(cfg)
    az = float(sun_az) % 360.0
    behind = behind_camera_deg(az, view_az)
    elevation_ok = float(c["sun_elevation_min_deg"]) - 1e-9 <= float(sun_el) <= float(c["sun_elevation_max_deg"]) + 1e-9
    limit = float(c["sun_behind_camera_max_deg"])
    band = SU.ELEVATION_DEG
    share = float(SU.modelling_record(facades, view_az, az)["modelled_share"])
    return {"hour": None, "clock": "L5 sun", "azimuth_deg": round(az, 3), "compass_azimuth_deg": None,
            "elevation_deg": float(sun_el), "behind_deg": behind, "feasible": bool(elevation_ok and behind <= limit + 1e-9),
            "elevation_ok": bool(elevation_ok), "modelled_share": share,
            "in_l5_band": bool(band[0] - 1e-9 <= float(sun_el) <= band[1] + 1e-9),
            "rule": f"round L5's sun kept (no hour): azimuth {az:g}, {float(sun_el):g} degrees up, {behind:g} degrees off straight "
                    f"behind the camera, models {share:.0%} of the seen facades",
            "note": why, "refused": list(refused or []), "decided_by": "code", "inferred": True, "candidates": 0,
            "behind_max_deg": limit, "fallback": kind, "planned": False, "planned_note": None}


def choose_hour(view_az: float, facades: Sequence[dict], path: Sequence[dict], frame_offset_deg: float,
                cfg: Optional[dict] = None, accept: Optional[Callable[[dict], Optional[str]]] = None,
                held: Optional[dict] = None, first_hour: Optional[float] = None, first_as_measured: bool = False) -> dict:
    """The hour of one view (pure). ``accept(candidate)`` returns None when the caller's own check (the build's sunlit check on
    the model) lets the hour stand, else why not; the next candidate is tried (``verify_tries`` at most), the refusals are kept.
    Returns the chosen candidate (``hour_candidates``) plus ``rule`` (text), ``note`` (None, or why no hour gives a sun behind the
    camera), ``refused``, ``decided_by: "code"``, ``inferred: True``. ``feasible`` False means the nearest hour was taken.
    Review L7 R2: when the first ``verify_tries`` hours are all refused, ``held`` (``{azimuth_deg, elevation_deg}``, round L5's sun
    in the building frame, which passed the sunlit check) is kept (``held_hour``, ``fallback: "refused"``); without it the hours
    further down the list are asked, the first not refused is taken (``fallback: "next_hour"``), and when every hour is refused
    the first is kept with ``fallback: "refused"``. Each of these has a ``note``.
    Looks round L9: ``first_hour`` (the hour the exterior planner chose for this view, ``exterior.plan_exterior``: its sunlit
    share was measured with that sun) is taken as the FIRST try, ahead of the ranking: there is no second search; the ranking
    runs on only when ``accept`` refuses it. The record then has ``planned: True`` (the hour stood) and its rule says so.
    Review L9 R5: the plan's hour and the rendered hour never disagree silently: a ``first_hour`` that the check refuses, or that
    is not in the day's ranking, gives a ``planned_note`` (also in ``note``, so ``build.daylight_warnings`` reports it). With
    ``first_as_measured`` (the planner found no hour that is sunlit, and kept the best share of the day) the hour is taken as
    the planner measured it: ``accept`` is not asked again, the ranking is not searched, and ``planned_note`` says so."""
    c = cfg_of(cfg)
    ranked = hour_candidates(view_az, facades, path, frame_offset_deg, c)
    if not ranked:
        raise ValueError("choose_hour: the sun path has no hour")
    planned, planned_note = False, None
    if first_hour is not None:
        at = next((i for i, r in enumerate(ranked) if abs(float(r["hour"]) - float(first_hour)) < 1e-6), None)
        if at is not None:
            ranked = [ranked[at]] + ranked[:at] + ranked[at + 1:]
            planned = True
        else:
            planned_note = (f"the hour the exterior view planner chose, {clock_text(first_hour)}, is not in the day's ranking: "
                            f"the ranking is searched")
    chosen, refused, fallback = ranked[0], [], None
    if planned and first_as_measured:
        planned_note = (f"the exterior view planner found no hour of the day that is sunlit on the model; its best, "
                        f"{ranked[0]['clock']}, is kept as it measured it (not asked again, not searched again)")
    elif accept is not None:
        tries = max(1, int(c["verify_tries"]))
        for cand in ranked[:tries]:
            why = accept(cand)
            if not why:
                chosen = cand
                break
            refused.append({"hour": cand["hour"], "why": why})
        else:
            names = ", ".join(clock_text(r["hour"]) for r in refused)
            if held is not None:
                rec = held_hour(view_az, facades, held["azimuth_deg"], held["elevation_deg"],
                                f"the sunlit check on the model refused the hours tried ({names}): round L5's sun is kept", "refused",
                                c, refused)
                if planned:        # review L9 (pass 2, M1): the plan's hour and the rendered sun are linked in the note, not silently apart
                    pn = (f"the first hour tried was the one the exterior view planner chose, {clock_text(first_hour)}; every hour "
                          f"tried was refused, so the fallback sun is round L5's, not an hour")
                    rec = dict(rec, note=f"{rec['note']}; {pn}", planned_note=pn)
                elif planned_note:
                    rec = dict(rec, note=f"{rec['note']}; {planned_note}", planned_note=planned_note)
                return rec
            for cand in ranked[tries:]:
                why = accept(cand)
                if not why:
                    chosen, fallback = cand, "next_hour"
                    break
                refused.append({"hour": cand["hour"], "why": why})
            else:
                chosen, fallback = ranked[0], "refused"
    limit = float(c["sun_behind_camera_max_deg"])
    if chosen["feasible"]:
        note = None
        rule = (f"{chosen['clock']} solar time: the sun {chosen['behind_deg']:g} degrees off straight behind the camera (at most "
                f"{limit:g}), {chosen['elevation_deg']:g} degrees up, models {chosen['modelled_share']:.0%} of the seen facades")
    else:
        why = ("the sun stays under " + f"{float(c['sun_elevation_min_deg']):g}" + " degrees at the hours that fit"
               if not any(r["elevation_ok"] for r in ranked) else
               f"no hour of {clock_text(c['hour_range'][0])}-{clock_text(c['hour_range'][1])} puts the sun within {limit:g} degrees "
               f"of straight behind the camera (the view looks towards the sun's side of the sky)")
        note = (f"{why}: the nearest hour, {chosen['clock']}, has the sun {chosen['behind_deg']:g} degrees off straight behind the "
                f"camera, {chosen['elevation_deg']:g} degrees up")
        rule = f"nearest hour to a sun behind the camera: {chosen['clock']} ({chosen['behind_deg']:g} degrees off)"
    if fallback:
        asked = ", ".join(clock_text(r["hour"]) for r in refused)
        extra = (f"the sunlit check on the model refused {asked}; the next hour it does not refuse, {chosen['clock']}, is taken"
                 if fallback == "next_hour" else
                 f"the sunlit check on the model refused every hour ({asked}): the first, {chosen['clock']}, is kept unchecked")
        note = f"{note}; {extra}" if note else extra
    planned = bool(planned and chosen is ranked[0] and first_hour is not None
                   and abs(float(chosen["hour"]) - float(first_hour)) < 1e-6 and not fallback)
    if planned:
        rule = f"{rule}; the hour the exterior view planner chose with the sunlit share of the model (round L9), taken as the first try"
    elif first_hour is not None and planned_note is None:
        why_ = next((r["why"] for r in refused if abs(float(r["hour"]) - float(first_hour)) < 1e-6), "refused")
        planned_note = (f"the hour the exterior view planner chose, {clock_text(first_hour)}, was refused by the sunlit check "
                        f"({why_}): {chosen['clock']} is taken")
    if planned_note:
        note = f"{note}; {planned_note}" if note else planned_note
    return dict(chosen, rule=rule, note=note, refused=refused, decided_by="code", inferred=True,
                candidates=len(ranked), behind_max_deg=limit, fallback=fallback, planned=planned, planned_note=planned_note)


def turn_choices(north_drawn: bool, cfg: Optional[dict] = None) -> list[float]:
    """The turns of the sun path tried (pure): 0 for a drawn north (its frame is fixed), else ``north_step_deg`` steps both ways up
    to ``north_turn_max_deg`` (the compass means nothing without a drawn north)."""
    c = cfg_of(cfg)
    turns = [0.0]
    if not north_drawn:
        step, top = float(c["north_step_deg"]), float(c["north_turn_max_deg"])
        k = 1
        while k * step <= top + 1e-9:
            turns += [k * step, -k * step]
            k += 1
    return turns


def best_turn(views: dict, north_deg: float, north_drawn: bool, path: Sequence[dict], cfg: Optional[dict] = None) -> tuple[float, float]:
    """``(turn_deg, frame_offset_deg)`` of the project's sun path (pure; the choice ``choose_project`` made inline until round L9):
    the turn that gives the most views a feasible hour, then the most modelled facade, then the least turn. ``views``: as
    ``choose_project``. A drawn north has the one turn 0."""
    c = cfg_of(cfg)
    best = None
    for turn in turn_choices(north_drawn, c):
        offset = (-float(north_deg) + turn) % 360.0
        first = {n: hour_candidates(v["view_az"], v["facades"], path, offset, c)[0] for n, v in views.items()}
        score = (sum(1 for r in first.values() if r["feasible"]),
                 round(sum(r["modelled_share"] for r in first.values() if r["feasible"]), 3))
        if best is None or score > best[0]:
            best = (score, turn, offset)
    _score, turn, offset = best
    return float(turn), float(offset)


def choose_project(views: dict, north_deg: float, north_drawn: bool, latitude_deg: float, cfg: Optional[dict] = None,
                   accept: Optional[Callable[[str, dict], Optional[str]]] = None, held: Optional[dict] = None,
                   turn_deg: Optional[float] = None, first_hours: Optional[dict] = None,
                   first_measured: Optional[Sequence[str]] = None) -> dict:
    """The hours of every exterior view of a project (pure). ``views``: ``{name: {"facades": [...], "view_az"}}`` (the
    ``sunny.view_facades`` groups and ``sunny.view_direction_az``, building frame). ``north_deg``: the compass bearing of the
    building's +Y axis (``site.north_deg``). A drawn north fixes the sun path's frame; where none is drawn the path is
    turned (``north_step_deg`` steps, at most ``north_turn_max_deg``) to the frame that gives the most views a feasible hour,
    then the most modelled facade, then the least turn (one north for the project; ``best_turn``). ``accept(name, candidate)``: see
    ``choose_hour``; ``held``: round L5's sun (``{azimuth_deg, elevation_deg}``, building frame) for a view whose hours are all
    refused. Looks round L9: ``turn_deg`` fixes the turn (the one the exterior planner measured its views with: the project
    has one north) and ``first_hours`` (``{name: hour}``) the hour each planned view is tried at first (``choose_hour``'s
    ``first_hour``); ``first_measured`` names the views whose planned hour is taken as the planner measured it (``first_as_measured``). Returns ``{"latitude_deg", "declination_deg", "north_deg", "north_drawn", "north_turn_deg", "frame_offset_deg",
    "hour_range", "views": {name: choose_hour record}, "feasible_views": [names with an hour and a sun behind the camera], "held_views": [names that kept round L5's sun: every hour
    tried was refused], "inferred": True, "decided_by": "code"}``."""
    c = cfg_of(cfg)
    path = sun_path(latitude_deg, c)
    if not views:
        return {"latitude_deg": float(latitude_deg), "declination_deg": float(c["declination_deg"]), "north_deg": float(north_deg),
                "north_drawn": bool(north_drawn), "north_turn_deg": 0.0, "frame_offset_deg": -float(north_deg) % 360.0,
                "hour_range": list(c["hour_range"]), "views": {}, "feasible_views": [], "held_views": [], "inferred": True, "decided_by": "code"}
    if turn_deg is not None:
        turn, offset = float(turn_deg), (-float(north_deg) + float(turn_deg)) % 360.0
    else:
        turn, offset = best_turn(views, north_deg, north_drawn, path, c)
    out_views = {}
    for n, v in views.items():
        out_views[n] = choose_hour(v["view_az"], v["facades"], path, offset, c,
                                   accept=(lambda cand, n=n: accept(n, cand)) if accept else None, held=held,
                                   first_hour=(first_hours or {}).get(n), first_as_measured=n in (first_measured or ()))
    return {"latitude_deg": float(latitude_deg), "declination_deg": float(c["declination_deg"]), "north_deg": float(north_deg),
            "north_drawn": bool(north_drawn), "north_turn_deg": float(turn), "frame_offset_deg": round(offset, 3),
            "hour_range": list(c["hour_range"]), "views": out_views,
            "feasible_views": [n for n, r in out_views.items() if r["feasible"] and r["hour"] is not None],
            "held_views": [n for n, r in out_views.items() if r["hour"] is None], "inferred": True, "decided_by": "code"}


# --------------------------------------------------------------------------
# 2. the sky turned
# --------------------------------------------------------------------------

def view_sky_window(plan: dict, sensor_mm: float = 36.0, aspect: float = 9.0 / 16.0, cfg: Optional[dict] = None) -> dict:
    """The part of the sky a planned view sees (pure): ``{"view_az", "fov_h_deg", "fov_v_deg", "pitch_deg" (the optical axis), "top_deg" (the frame's top ray, with the lens shift), "band_deg"}``.
    ``view_az``: the compass azimuth (building frame, clockwise from +Y) of its horizontal direction; ``fov_h_deg`` /
    ``fov_v_deg`` from the lens; ``band_deg``: the elevations above the horizon from ``sky_band_deg``'s lower edge (over the
    horizon haze) to the top of the frame (the optical axis' pitch, the lens shift and half the vertical field, at most ``sky_band_deg``'s upper edge); a
    camera that looks so far down that no sky is in the frame has a band of its lower edge plus 1 degree."""
    c = cfg_of(cfg)
    lens = float(plan["lens_mm"])
    fov_h = math.degrees(2.0 * math.atan(float(sensor_mm) / (2.0 * lens)))
    fov_v = math.degrees(2.0 * math.atan(float(sensor_mm) * float(aspect) / (2.0 * lens)))
    px, py, pz = (float(v) for v in plan["position"])
    tx, ty, tz = (float(v) for v in plan["target"])
    horiz = math.hypot(tx - px, ty - py)
    pitch = math.degrees(math.atan2(tz - pz, horiz)) if horiz > 1e-9 else 0.0
    # review L7 R4: Blender's shift_y is in units of the sensor width (``exterior.py``: shift_y = bc x lens / SENSOR_MM); the frame's
    # top ray stands atan((shift_y x sensor + sensor x aspect / 2) / lens) above the optical axis (not atan(shift_y x aspect))
    shift = float(plan.get("shift_y") or 0.0)
    top_ray = pitch + math.degrees(math.atan((shift * float(sensor_mm) + float(sensor_mm) * float(aspect) / 2.0) / lens))
    lo, hi = sky_band(c)
    top = min(hi, max(lo + 1.0, top_ray))
    return {"view_az": round(SU.view_direction_az(plan), 3), "fov_h_deg": round(fov_h, 3), "fov_v_deg": round(fov_v, 3),
            "pitch_deg": round(pitch, 3), "top_deg": round(top_ray, 3), "band_deg": [lo, round(top, 3)]}


def downsample(pixels, size: Optional[Sequence[int]] = None):
    """A low-resolution copy of an equirectangular image (pure numpy): the block mean over ``size`` = (width, height) blocks
    (rows and columns that do not fill a block are cut); an image smaller than ``size`` is returned as it is. Row 0 is straight
    down, as in ``materials.puresky_stats``."""
    import numpy as np

    a = np.asarray(pixels, dtype=np.float64)[..., :3]
    w_out, h_out = (int(v) for v in (size or SAMPLE_PX))
    h, w = a.shape[:2]
    bh, bw = max(1, h // h_out), max(1, w // w_out)
    hh, ww = (h // bh) * bh, (w // bw) * bw
    return a[:hh, :ww].reshape(hh // bh, bh, ww // bw, bw, 3).mean(axis=(1, 3))


def blue_amount(rgb):
    """Per pixel, the saturated blue of a linear-RGB array (pure numpy): ``(max - min) / max`` where blue is the largest channel,
    else 0 (a white cloud, the hazy horizon band, the sun's glow and a grey layer give little or none)."""
    import numpy as np

    a = np.asarray(rgb, dtype=np.float64)[..., :3]
    hi, lo = a.max(axis=-1), a.min(axis=-1)
    sat = np.where(hi > 1e-9, (hi - lo) / np.where(hi > 1e-9, hi, 1.0), 0.0)
    return np.where(a[..., 2] >= a.max(axis=-1) - 1e-12, sat, 0.0)


def sky_profile(pixels, band_deg: Sequence[float]):
    """The blue amount of an equirectangular sky per image column over the elevations ``band_deg`` (pure numpy; row 0 straight
    down): a vector of ``width`` numbers (solid-angle weighted mean of ``blue_amount`` over the band's rows; a band narrower than
    one row reads the row nearest its middle)."""
    import numpy as np

    a = np.asarray(pixels, dtype=np.float64)[..., :3]
    h = a.shape[0]
    elev = ((np.arange(h) + 0.5) / h - 0.5) * 180.0
    rows = (elev >= float(band_deg[0])) & (elev <= float(band_deg[1]))
    if not rows.any():                                    # a band narrower than one row: the row nearest its middle
        rows = np.arange(h) == int(np.argmin(np.abs(elev - (float(band_deg[0]) + float(band_deg[1])) / 2.0)))
    wts = np.cos(np.radians(elev[rows]))[:, None]
    return (blue_amount(a[rows]) * wts).sum(axis=0) / wts.sum()


def column_azimuth_deg(width: int, rotation_deg: float):
    """The world compass azimuth (clockwise from +Y, in the frame of ``materials.hdri_sun_world_azimuth_deg``) of each image
    column of an HDRI turned by the Mapping node's Z ``rotation_deg`` (pure numpy): ``360 u - 90 + rotation`` with
    ``u = (i + 0.5) / width``."""
    import numpy as np

    return (360.0 * (np.arange(int(width)) + 0.5) / int(width) - 90.0 + float(rotation_deg)) % 360.0


def window_score(profile, view_az: float, fov_h_deg: float, rotation_deg: float) -> float:
    """The mean of a sky profile over the columns inside a view's horizontal field when the HDRI is turned by ``rotation_deg``
    (pure numpy)."""
    import numpy as np

    az = column_azimuth_deg(len(profile), rotation_deg)
    diff = np.abs((az - float(view_az) + 180.0) % 360.0 - 180.0)
    inside = diff <= float(fov_h_deg) / 2.0
    return float(np.asarray(profile)[inside].mean()) if inside.any() else 0.0


def choose_rotation(profile, sun_u: float, lamp_az: float, win: dict, cfg: Optional[dict] = None) -> dict:
    """The HDRI's Z rotation for one view (pure numpy). ``profile``: ``sky_profile`` of the view's band; ``sun_u``: the image
    column of the HDRI's own sun (``puresky_stats``); ``lamp_az``: the chosen sun's azimuth (building frame); ``win``:
    ``view_sky_window``. A rotation is allowed when the HDRI's sun then stands within ``materials.EXTERIOR_SKY_LOOK
    ["sun_azimuth_tol_deg"]`` of the lamp (the consistent one, always) or at least ``hdri_sun_clear_deg`` outside the view's
    horizontal field. Chosen: the allowed rotation with the highest blue score in the field; the consistent one unless another
    gains ``rotation_gain_min``. Returns ``{"rotation_deg", "score", "consistent_rotation_deg", "consistent_score",
    "hdri_sun_azimuth_deg", "consistent", "rule"}``."""
    from wenart.blender import materials as M

    c = cfg_of(cfg)
    tol = float(M.EXTERIOR_SKY_LOOK["sun_azimuth_tol_deg"])
    phi = (0.5 - float(sun_u)) * 360.0
    consistent = M.puresky_rotation_deg(phi, lamp_az)
    base = window_score(profile, win["view_az"], win["fov_h_deg"], consistent)
    best_r, best = consistent, base
    step = float(c["rotation_step_deg"])
    half = float(win["fov_h_deg"]) / 2.0 + float(c["hdri_sun_clear_deg"])
    k = 0
    while k * step < 360.0 - 1e-9:
        r = k * step - 180.0 + 0.0
        k += 1
        sun_az = M.hdri_sun_world_azimuth_deg(sun_u, r)
        if M.azimuth_error_deg(sun_az, lamp_az) > tol and M.azimuth_error_deg(sun_az, win["view_az"]) <= half:
            continue                                   # the HDRI's sun would stand in the image, away from the lamp's
        s = window_score(profile, win["view_az"], win["fov_h_deg"], r)
        if s > best + 1e-9:
            best_r, best = r, s
    gain = best - base
    if best_r != consistent and gain >= float(c["rotation_gain_min"]) - 1e-9:
        rotation, score, is_consistent = best_r, best, False
        sun_az = M.hdri_sun_world_azimuth_deg(sun_u, rotation)
        rule = (f"turned {rotation:+g} degrees: the field of view shows a blue score {score:.2f} instead of {base:.2f} at the "
                f"sun-consistent turn; the HDRI's sun stands at {sun_az:.0f}, {M.azimuth_error_deg(sun_az, win['view_az']):.0f} "
                f"degrees off the view (outside its field)")
    else:
        rotation, score, is_consistent = consistent, base, True
        rule = f"the HDRI's sun at the lamp's azimuth (the consistent turn {rotation:+g}); blue score {score:.2f}" + \
               (f"; no allowed turn gains {float(c['rotation_gain_min']):g} or more" if best_r != consistent else "")
    return {"rotation_deg": round(float(rotation), 3), "score": round(float(score), 4),
            "consistent_rotation_deg": round(float(consistent), 3), "consistent_score": round(float(base), 4),
            "hdri_sun_azimuth_deg": round(M.hdri_sun_world_azimuth_deg(sun_u, rotation), 3), "consistent": bool(is_consistent),
            "rule": rule}


def sky_choices(classes: Sequence[str], elevation_deg: float, tol_deg: float, table: Optional[dict] = None) -> list[dict]:
    """The pure skies a view may be given (pure): per class in order, every HDRI of the class whose sun stands within
    ``tol_deg`` of the view's sun elevation, the nearest first: ``[{"hdri", "class", "sun_deg", "sun_offset_deg"}]``."""
    from wenart.blender import materials as M

    sky = M.PURESKY_HDRIS if table is None else table
    out = []
    for cls in classes:
        pool = sorted((abs(float(e["sun_deg"]) - float(elevation_deg)), hid) for hid, e in sky.items()
                      if e.get("class") == cls and e.get("sun_deg") is not None)
        for off, hid in pool:
            if off <= float(tol_deg) + 1e-9:
                e = sky[hid]
                out.append({"hdri": hid, "class": cls, "sun_deg": float(e["sun_deg"]),
                            "sun_offset_deg": round(float(e["sun_deg"]) - float(elevation_deg), 3)})
    return out


def rank_candidates(cands: Sequence[dict], cfg: Optional[dict] = None) -> list[dict]:
    """The candidates of a view in the order the tries run (pure): the class order of ``cands`` is kept for every sky whose blue
    score reaches ``sky_blue_min``; the others follow by their score, best first; at most ``max_candidates``."""
    c = cfg_of(cfg)
    good = [x for x in cands if x["score"] >= float(c["sky_blue_min"]) - 1e-9]
    rest = sorted((x for x in cands if x["score"] < float(c["sky_blue_min"]) - 1e-9), key=lambda x: -x["score"])
    return (good + rest)[:int(c["max_candidates"])]


# --------------------------------------------------------------------------
# 3. the meter
# --------------------------------------------------------------------------

def sunny_meter(sky_median: float, sky_saturation: float, sky_share: float, cfg: Optional[dict] = None) -> dict:
    """Whether the sky of a rendered view reads as a sunny day (pure): ``{"applies", "ok", "median", "saturation", "share",
    "targets": {...}, "reason"}``. It applies (``applies`` True) to a view whose sky is at least ``sky_sunny_min_share`` of the
    frame; it is ``ok`` when the median saturation reaches ``sky_saturation_sunny_min`` and the median luminance lies in
    ``sky_median_sunny_min`` .. ``sky_median_sunny_max``. A view it does not apply to is ``ok`` (nothing to judge)."""
    c = cfg_of(cfg)
    t = {"saturation_min": float(c["sky_saturation_sunny_min"]), "median_min": float(c["sky_median_sunny_min"]),
         "median_max": float(c["sky_median_sunny_max"]), "min_share": float(c["sky_sunny_min_share"]),
         "median_miss_weight": float(c["median_miss_weight"])}
    rec = {"median": round(float(sky_median), 4), "saturation": round(float(sky_saturation), 4), "share": round(float(sky_share), 4),
           "targets": t, "applies": float(sky_share) >= t["min_share"] - 1e-9}
    if not rec["applies"]:
        return dict(rec, ok=True, reason=f"the sky is {rec['share']:.0%} of the frame, under {t['min_share']:.0%}: not judged")
    misses = []
    if float(sky_saturation) < t["saturation_min"] - 1e-9:
        misses.append(f"saturation {rec['saturation']:g} under {t['saturation_min']:g} (a grey or hazy sky)")
    if float(sky_median) < t["median_min"] - 1e-9:
        misses.append(f"median {rec['median']:g} under {t['median_min']:g} (a dark sky)")
    if float(sky_median) > t["median_max"] + 1e-9:
        misses.append(f"median {rec['median']:g} over {t['median_max']:g} (above the shoulder)")
    return dict(rec, ok=not misses, reason=("a blue, bright sky" if not misses else "; ".join(misses)))


def meter_score(rec: dict) -> float:
    """A number to compare two tries of one view (pure): the saturation over its target, less the miss of the median from its
    window times ``median_miss_weight`` (so a blue sky in the window beats a grey or a dark one)."""
    t = rec["targets"]
    med = float(rec["median"])
    miss = max(0.0, t["median_min"] - med, med - t["median_max"])
    return round(float(rec["saturation"]) / max(t["saturation_min"], 1e-9) - miss * float(t.get("median_miss_weight", BUILTIN["median_miss_weight"])), 4)


# --------------------------------------------------------------------------
# 4. one view in Blender
# --------------------------------------------------------------------------

def view_record(rec: dict, candidate: int) -> dict:
    """What ``apply_view`` sets for a view's daylight record ``rec`` (``build`` wrote it) and candidate index (pure): the sun
    (azimuth, elevation in the building frame), the world numbers of that elevation and the sky candidate."""
    sky = (rec.get("sky") or {}).get("candidates") or []
    cand = sky[candidate] if 0 <= candidate < len(sky) else None
    return {"sun": rec["sun"], "world": rec.get("world"), "candidate": cand}


def apply_view(scene, rec: dict, candidate: int = 0) -> dict:
    """``_apply_view`` that puts the scene back when it raises half-way (a sky file that does not load): the lamp, the nodes and
    the image are as they were before the exception leaves (review L7 F12). Returns what ``_apply_view`` returns."""
    saved: dict = {"lamp": None, "nodes": {}, "env_swapped": False, "env_image": None}
    try:
        _apply_view(scene, rec, candidate, saved)
    except Exception:
        restore_view(scene, saved)
        raise
    return saved


def _apply_view(scene, rec: dict, candidate: int, saved: dict) -> None:
    """Set the lamp, the exterior world's sky and the cloud layer to a view's daylight (bpy) and return what was there before
    (``restore_view`` puts it back) with what the nodes hold after (``measured``). ``rec``: the per-view daylight record
    (``sun`` {azimuth_deg, elevation_deg in the building frame}, ``world`` {strength, sun_intensity}, ``sky.candidates``).
    The lamp stands at ``lighting.sun_direction``; both ``ShaderNodeTexSky`` nodes get the sun's elevation and rotation
    (``materials.sky_sun_rotation_rad``), the camera sky's disc its intensity, the Backgrounds their strength; the cloud layer
    its HDRI, rotation, clip and gain. A node that is not there is skipped (a world without the cloud layer). ``saved`` is filled as
    each thing is changed (``apply_view`` restores it on an exception)."""
    import bpy
    from mathutils import Vector

    from wenart.blender import lighting as LI
    from wenart.blender import materials as M

    sun = rec["sun"]
    az, el = float(sun["azimuth_deg"]), float(sun["elevation_deg"])
    for ob in scene.objects:
        if ob.type == "LIGHT" and ob.data.type == "SUN" and ob.get("wenart_id") == "sun":
            saved["lamp"] = (ob.name, tuple(ob.location), tuple(ob.rotation_euler))
            d = Vector(LI.sun_direction(el, az))
            ob.location = d * 30.0
            ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    world = bpy.data.worlds.get(scene.get("wenart_world_exterior") or M.EXTERIOR_WORLD)
    measured: dict = {"azimuth_deg": az, "elevation_deg": el}
    if world is not None and world.node_tree is not None:
        nodes = world.node_tree.nodes
        w = rec.get("world") or {}

        def keep(node, attr, value, index=None):
            if node is None:
                return
            target = node.inputs[attr] if index == "input" else node
            old = target.default_value if index == "input" else getattr(node, attr)
            saved["nodes"].setdefault(node.name, {}).setdefault(attr, tuple(old) if hasattr(old, "__len__") else old)
            if index == "input":
                node.inputs[attr].default_value = value
            else:
                setattr(node, attr, value)

        for name in (NODE_SKY_CAMERA, NODE_SKY_LIGHTING):
            node = nodes.get(name)
            keep(node, "sun_elevation", math.radians(max(1.0, el)))
            keep(node, "sun_rotation", M.sky_sun_rotation_rad(az))
        if w.get("sun_intensity") is not None:
            keep(nodes.get(NODE_SKY_CAMERA), "sun_intensity", float(w["sun_intensity"]))
        if w.get("strength") is not None:
            for name in (NODE_BG_CAMERA, NODE_BG_LIGHTING, NODE_BG_CLOUD_LIGHTING):
                node = nodes.get(name)
                if node is not None:
                    keep(node, "Strength", float(w["strength"]), index="input")
        cand = view_record(rec, candidate)["candidate"]
        mapping, env = nodes.get(NODE_MAPPING), nodes.get(NODE_ENV)
        if cand is not None and mapping is not None and env is not None:
            rot = mapping.inputs["Rotation"]
            saved["nodes"].setdefault(mapping.name, {}).setdefault("Rotation", tuple(rot.default_value))
            rot.default_value = (0.0, 0.0, math.radians(float(cand["rotation_deg"])))
            if cand.get("file"):
                import os
                if os.path.exists(cand["file"]):
                    image = bpy.data.images.load(os.path.abspath(cand["file"]), check_existing=True)
                    saved["env_swapped"], saved["env_image"] = True, env.image        # None too: the old image may be none
                    env.image = image
            clip, gain = nodes.get(NODE_CLIP), nodes.get(NODE_GAIN)
            if clip is not None and cand.get("clip") is not None:
                old = tuple(clip.inputs[1].default_value)
                saved["nodes"].setdefault(clip.name, {}).setdefault("clip", old)
                clip.inputs[1].default_value = (cand["clip"],) * 3
            if gain is not None and cand.get("gain") is not None:
                saved["nodes"].setdefault(gain.name, {}).setdefault("gain", float(gain.inputs["Scale"].default_value))
                gain.inputs["Scale"].default_value = float(cand["gain"])
            measured.update(hdri=cand.get("hdri"), rotation_node_deg=round(math.degrees(float(rot.default_value[2])), 4))
            if cand.get("sun_u") is not None:
                at = M.hdri_sun_world_azimuth_deg(float(cand["sun_u"]), measured["rotation_node_deg"])
                measured.update(hdri_sun_azimuth_deg=round(at, 3))
    saved["measured"] = measured


def restore_view(scene, saved: dict) -> None:
    """Put back what ``apply_view`` changed (bpy): the lamp, the node values and the cloud layer's image."""
    import bpy
    from mathutils import Vector  # noqa: F401 - the lamp is restored from its stored location and rotation

    from wenart.blender import materials as M

    if saved.get("lamp"):
        name, loc, rot = saved["lamp"]
        ob = scene.objects.get(name)
        if ob is not None:
            ob.location, ob.rotation_euler = loc, rot
    world = bpy.data.worlds.get(scene.get("wenart_world_exterior") or M.EXTERIOR_WORLD)
    if world is None or world.node_tree is None:
        return
    nodes = world.node_tree.nodes
    for name, attrs in (saved.get("nodes") or {}).items():
        node = nodes.get(name)
        if node is None:
            continue
        for attr, value in attrs.items():
            if attr == "Strength":
                node.inputs["Strength"].default_value = value
            elif attr == "Rotation":
                node.inputs["Rotation"].default_value = value
            elif attr == "clip":
                node.inputs[1].default_value = value
            elif attr == "gain":
                node.inputs["Scale"].default_value = value
            else:
                setattr(node, attr, value)
    if saved.get("env_swapped"):                   # an image that was None is put back as None (review L7 F12)
        env = nodes.get(NODE_ENV)
        if env is not None:
            env.image = saved["env_image"]
