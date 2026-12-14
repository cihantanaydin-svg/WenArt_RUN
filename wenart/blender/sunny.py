"""Looks round L5 (14 Dec 2026): the sun models the facades the exterior views show.

Why. The user judged every exterior view an overcast winter afternoon: flat light, no visible sun direction on the facades.
Round L2 chose the view set with the sun (no view into the sun, every view mostly lit), but nothing asked how the sun
stands on the facade a view shows: a sun square on to a wall flattens it, a grazing one leaves it in shade, one behind it
lights nothing. A sunny day models: the sun 30-50 degrees up and 30-60 degrees (horizontally) off the normal of a seen
facade, on the camera's side of it.

What (pure functions here; ``build.main`` calls them after the exterior set is planned):

- ``facade_offset_deg`` / ``facade_state``: the horizontal angle between the sun's azimuth and a facade's outward normal, and
  its state: ``frontal`` (under ``modelling_deg[0]``: flat), ``modelled`` (inside the band), ``grazing`` (above the band, under
  90: long shadows, a thin lit strip) or ``behind`` (90 or more: the facade is in shade).
- ``view_facades`` (needs the exterior model): the facades a view shows, from the building rays of its ``RAY_GRID`` (the
  wall hits' horizontal normals grouped in ``normal_bin_deg`` steps, each with its share of the wall rays). The sun does not
  enter, so the same list serves every candidate azimuth.
- ``modelling_record``: per view, the share of its wall rays whose facade is ``modelled`` for a sun azimuth; the view is
  ``ok`` when that share reaches ``min_modelled_share``; the sun is on the camera's side (``camera_side``: the sun is at
  least 90 degrees off the view's direction).
- ``turn_sun``: where no view of the set is ``ok``, the sun is turned the least angle (steps of ``turn_step_deg``, at most
  ``turn_max_deg`` where the north is not drawn: the sun is inferred) that makes the most views ok without putting a view into
  the sun; a drawn north keeps its weight (the rule of L2: ``turn_max_deg_north_drawn`` is 0) and is only logged. ``sun_elevation`` keeps the lamp's elevation inside
  ``elevation_deg`` where the brief did not name the mood.

Every result is a record with ``inferred: True`` for the manifest (``sun: inferred``), per view. The thresholds are named
here (``BUILTIN``) and in ``wenart/defaults.yaml`` ``sunny:`` (Blender's Python has no PyYAML;
tests/test_looks_L5_sunny_20261214.py pins the copy).
"""
from __future__ import annotations

import math
from typing import Optional, Sequence

BUILTIN = {
    "elevation_deg": [30.0, 50.0],      # the sun's altitude that models a facade (the default mood's 35 is inside)
    "modelling_deg": [30.0, 60.0],      # the horizontal angle between the sun and a seen facade's normal that models it
    "min_modelled_share": 0.25,         # a view models its facades when this share of its wall rays is in the band
    "normal_bin_deg": 15.0,             # the wall rays' normals are grouped in steps of this
    "wall_nz_max": 0.3,                 # a hit whose normal has |z| under this is a wall (not a roof or the ground)
    "turn_step_deg": 5.0,               # the sun is turned in steps of this ...
    "turn_max_deg": 90.0,               # ... at most this far from where it stood where the north is not drawn (the sun is inferred: it may go the whole way into the band)
    "turn_max_deg_north_drawn": 0.0,    # ... and this far where a north is drawn: 0 = the drawn sun keeps its weight, logged only (the rule of round L2; a cap above 0 would be the user's decision, raise it here then)
    "camera_side_min_offset_deg": 90.0,  # the sun is on the camera's side of the facades when it is this far off the view's direction
}
ELEVATION_DEG = tuple(BUILTIN["elevation_deg"])
MODELLING_DEG = tuple(BUILTIN["modelling_deg"])
MIN_MODELLED_SHARE = BUILTIN["min_modelled_share"]
NORMAL_BIN_DEG = BUILTIN["normal_bin_deg"]
WALL_NZ_MAX = BUILTIN["wall_nz_max"]
TURN_STEP_DEG = BUILTIN["turn_step_deg"]
TURN_MAX_DEG = BUILTIN["turn_max_deg"]
TURN_MAX_DEG_NORTH_DRAWN = BUILTIN["turn_max_deg_north_drawn"]
CAMERA_SIDE_MIN_OFFSET_DEG = BUILTIN["camera_side_min_offset_deg"]      # the sun is on the camera's side of the facades when it is this far off the view's direction


def angle_diff_deg(a: float, b: float) -> float:
    """The smaller angle (0..180) between two compass directions (pure)."""
    d = abs(float(a) - float(b)) % 360.0
    return min(d, 360.0 - d)


def facade_offset_deg(sun_azimuth_deg: float, normal_azimuth_deg: float) -> float:
    """The horizontal angle (0..180) between the sun's azimuth and a facade's outward normal azimuth, both clockwise from
    +Y in the same frame (pure)."""
    return round(angle_diff_deg(sun_azimuth_deg, normal_azimuth_deg), 3)


def facade_state(offset_deg: float, band=MODELLING_DEG) -> str:
    """``frontal`` / ``modelled`` / ``grazing`` / ``behind`` for a ``facade_offset_deg`` (pure; the module docstring)."""
    lo, hi = float(band[0]), float(band[1])
    off = float(offset_deg)
    if off >= 90.0:
        return "behind"
    if off < lo - 1e-9:
        return "frontal"
    if off <= hi + 1e-9:
        return "modelled"
    return "grazing"


def sun_elevation(elevation_deg: float, mood_named: bool, band=ELEVATION_DEG) -> dict:
    """The lamp's elevation for the exterior views (pure): inside ``band`` (30-50 degrees) it stays; outside it, where the
    brief did not name the mood (``mood_named`` False), it is moved to the nearest edge (inferred); a named mood keeps its
    own (``bright noon`` 65, ``golden evening`` 12) and the record says the elevation is outside the band. Returns
    ``{"elevation_deg", "from_deg", "changed", "in_band", "reason", "inferred"}``."""
    e = float(elevation_deg)
    lo, hi = float(band[0]), float(band[1])
    inside = lo - 1e-9 <= e <= hi + 1e-9
    if inside:
        return {"elevation_deg": e, "from_deg": e, "changed": False, "in_band": True, "inferred": True,
                "reason": f"the sun stands {e:g} degrees up, inside {lo:g}-{hi:g} (a sun that models a facade)"}
    if mood_named:
        return {"elevation_deg": e, "from_deg": e, "changed": False, "in_band": False, "inferred": True,
                "reason": f"the sun stands {e:g} degrees up, outside {lo:g}-{hi:g}, but the brief names the mood: kept"}
    new = min(hi, max(lo, e))
    return {"elevation_deg": new, "from_deg": e, "changed": True, "in_band": True, "inferred": True,
            "reason": f"the sun stood {e:g} degrees up (outside {lo:g}-{hi:g}), the brief names no mood: moved to {new:g}"}


def facade_groups(normals_xy: Sequence[Sequence[float]], bin_deg: float = NORMAL_BIN_DEG) -> list[dict]:
    """The facades a set of wall rays shows (pure): ``normals_xy`` the horizontal normals (x, y; not necessarily unit) of the
    wall hits; groups by compass azimuth (clockwise from +Y) in ``bin_deg`` steps, each ``{"normal_az", "share"}`` (the
    group's mean azimuth, its share of the rays), largest first. Empty without rays."""
    n = len(normals_xy)
    if n == 0:
        return []
    bins: dict[int, list] = {}
    for x, y in normals_xy:
        if math.hypot(float(x), float(y)) < 1e-9:
            continue
        az = math.degrees(math.atan2(float(x), float(y))) % 360.0
        bins.setdefault(int(round(az / bin_deg)) % int(round(360.0 / bin_deg)), []).append(az)
    out = []
    for key, azs in bins.items():
        centre = key * bin_deg
        mean = centre + sum(((a - centre + 180.0) % 360.0) - 180.0 for a in azs) / len(azs)
        out.append({"normal_az": round(mean % 360.0, 3), "share": round(len(azs) / n, 4)})
    return sorted(out, key=lambda g: (-g["share"], g["normal_az"]))


def view_facades(model, plan: dict) -> list[dict]:
    """The facades a planned exterior view shows (``facade_groups`` of the wall hits of its building rays; needs the
    exterior model; the same rays as ``exterior.sunlit_stats``; the sun does not enter)."""
    import numpy as np

    from wenart.blender import camsearch
    from wenart.blender import exterior as E

    a, b = camsearch.ray_grid(E.RAY_GRID, lens_mm=float(plan["lens_mm"]), sensor_mm=E.SENSOR_MM, resolution=E.RESOLUTION,
                              shift_y=float(plan.get("shift_y") or 0.0))
    dirs = camsearch.camera_directions(plan["position"], plan["target"], a, b)
    labels, t, nrm = model.cast(plan["position"], dirs, want_normals=True)
    hit = (labels == E.LABELS["building"]) & np.isfinite(t)
    wall = hit & (np.abs(nrm[:, 2]) < WALL_NZ_MAX)
    return facade_groups([(float(v[0]), float(v[1])) for v in nrm[wall]]) if wall.any() else []


def view_direction_az(plan: dict) -> float:
    """The compass azimuth (clockwise from +Y) of the horizontal direction a plan looks along (pure)."""
    dx, dy = float(plan["target"][0]) - float(plan["position"][0]), float(plan["target"][1]) - float(plan["position"][1])
    return math.degrees(math.atan2(dx, dy)) % 360.0


def modelling_record(facades: Sequence[dict], view_az: float, sun_az: float, band=MODELLING_DEG,
                     min_share: float = MIN_MODELLED_SHARE) -> dict:
    """How the sun at ``sun_az`` stands on the facades of one view (pure): per facade its offset and state, the
    ``modelled_share`` (the share of the wall rays whose facade is ``modelled``), whether the sun is on the camera's side
    (``camera_side``: at least ``CAMERA_SIDE_MIN_OFFSET_DEG`` off the view's direction) and ``ok`` (modelled share at least
    ``min_share``, sun on the camera's side). ``dominant`` is the facade with most wall rays that the sun reaches (state
    not ``behind``), or None."""
    rows = []
    for f in facades:
        off = facade_offset_deg(sun_az, f["normal_az"])
        rows.append({"normal_az": f["normal_az"], "share": f["share"], "offset_deg": off, "state": facade_state(off, band)})
    modelled = round(sum(r["share"] for r in rows if r["state"] == "modelled"), 4)
    side = angle_diff_deg(sun_az, view_az)
    lit = [r for r in rows if r["state"] != "behind"]
    return {"sun_azimuth_deg": round(float(sun_az) % 360.0, 3), "view_azimuth_deg": round(float(view_az) % 360.0, 3),
            "sun_offset_from_view_deg": round(side, 3), "camera_side": side >= CAMERA_SIDE_MIN_OFFSET_DEG - 1e-9,
            "modelled_share": modelled, "facades": rows, "dominant": max(lit, key=lambda r: r["share"]) if lit else None,
            "ok": modelled >= float(min_share) - 1e-9 and side >= CAMERA_SIDE_MIN_OFFSET_DEG - 1e-9,
            "inferred": True}


def turn_candidates(views: dict, sun_az: float, min_offset_deg: float = 45.0, band=MODELLING_DEG,
                    min_share: float = MIN_MODELLED_SHARE, step: float = TURN_STEP_DEG, max_turn: float = TURN_MAX_DEG) -> list[dict]:
    """The azimuths a sun at ``sun_az`` may be turned to (pure): ``sun_az`` +/- k x ``step`` (k x step at most ``max_turn``)
    that make at least one view ``ok`` and put no view into the sun that was not already (``min_offset_deg``), ordered by
    the turn, then by the number of ok views (most first), the clockwise turn first on a tie:
    ``[{"azimuth_deg", "turn_deg", "n_ok", "views": {name: modelling_record}}]``."""
    out: list[dict] = []
    k = 1
    while k * step <= max_turn + 1e-9:
        for sign in (1, -1):
            az = (float(sun_az) + sign * k * step) % 360.0
            if any(angle_diff_deg(az, v["view_az"]) <= min_offset_deg + 1e-9 < angle_diff_deg(sun_az, v["view_az"]) + 2e-9
                   for v in views.values()):
                continue                                           # a view that does not look into the sun now would
            rec = {n: modelling_record(v["facades"], v["view_az"], az, band, min_share) for n, v in views.items()}
            n_ok = sum(1 for r in rec.values() if r["ok"])
            if n_ok:
                out.append({"azimuth_deg": round(az, 3), "turn_deg": round(k * step, 3), "n_ok": n_ok, "views": rec})
        k += 1
    out.sort(key=lambda c: (c["turn_deg"], -c["n_ok"]))
    return out


def turn_sun(views: dict, sun_az: float, north_drawn: bool, min_offset_deg: float = 45.0, band=MODELLING_DEG,
             min_share: float = MIN_MODELLED_SHARE, step: float = TURN_STEP_DEG, max_turn: Optional[float] = None,
             locked_by: Optional[str] = None, accept=None) -> dict:
    """The sun's azimuth for a set of views (pure). ``views``: ``{name: {"facades": [...], "view_az"}}``. Returns
    ``{"azimuth_deg", "from_deg", "turned", "reason", "ok_views": [names], "views": {name: modelling_record},
    "refused": [{"azimuth_deg", "why"}], "max_turn_deg", "inferred": True}``. The sun stays where at least one view of the
    set is already ``ok`` (a sunny set needs one view that models, not every view: the others show other facades) and where
    ``locked_by`` names who fixed it (an agent's azimuth: logged only). Otherwise the candidates of ``turn_candidates`` are
    tried in order, the smallest turn first, up to ``max_turn`` degrees: ``TURN_MAX_DEG`` (90, the whole way into the band)
    where no north is drawn, ``TURN_MAX_DEG_NORTH_DRAWN`` (0: the drawn sun keeps its weight, logged only) where one is.
    Whenever a north is drawn the reason names it and the cap. ``accept(azimuth_deg)`` returns None when the
    caller's own check (the build's sunlit guard) lets the candidate stand, else the reason it refuses; a refused candidate
    does not stop the search, the next one is tried. None accepted: the sun stays and the record says so."""
    if max_turn is None:
        max_turn = TURN_MAX_DEG_NORTH_DRAWN if north_drawn else TURN_MAX_DEG
    now = {n: modelling_record(v["facades"], v["view_az"], sun_az, band, min_share) for n, v in views.items()}
    ok_now = [n for n, r in now.items() if r["ok"]]
    base = {"from_deg": round(float(sun_az) % 360.0, 3), "inferred": True, "refused": [], "max_turn_deg": float(max_turn)}
    if not views:
        return dict(base, azimuth_deg=base["from_deg"], turned=False, ok_views=[], views={},
                    reason="no exterior view to model: the sun stays")
    if ok_now:
        return dict(base, azimuth_deg=base["from_deg"], turned=False, ok_views=ok_now, views=now,
                    reason=f"{len(ok_now)} of {len(views)} view(s) show a facade the sun models "
                           f"({band[0]:g}-{band[1]:g} degrees off its normal, on the camera's side): the sun stays")
    cap_note = " (north drawn: turn_max_deg_north_drawn)" if north_drawn else ""
    if north_drawn and max_turn <= 0.0:
        return dict(base, azimuth_deg=base["from_deg"], turned=False, ok_views=[], views=now,
                    reason=f"no view shows a facade the sun models, but the north is drawn: the drawn sun keeps its weight "
                           f"(logged only; turn_max_deg_north_drawn {max_turn:g})")
    if locked_by:
        return dict(base, azimuth_deg=base["from_deg"], turned=False, ok_views=[], views=now,
                    reason=f"no view shows a facade the sun models, but {locked_by}: that sun keeps its weight "
                           f"(logged only)")
    refused = []
    for cand in turn_candidates(views, sun_az, min_offset_deg, band, min_share, step, max_turn):
        why = accept(cand["azimuth_deg"]) if accept else None
        if why:
            refused.append({"azimuth_deg": cand["azimuth_deg"], "why": why})
            continue
        base["refused"] = refused
        return dict(base, azimuth_deg=cand["azimuth_deg"], turned=True,
                    ok_views=[n for n, r in cand["views"].items() if r["ok"]], views=cand["views"],
                    reason=(f"no view showed a facade the sun models: turned {cand['turn_deg']:g} degrees to "
                            f"{cand['azimuth_deg']:.1f}, which models {cand['n_ok']} of {len(views)} view(s) (no view into "
                            f"the sun)" + (f"; north drawn: turned {cand['turn_deg']:g} of at most {max_turn:g} degrees (turn_max_deg_north_drawn)" if north_drawn else "") + (f"; {len(refused)} nearer candidate(s) refused" if refused else "")))
    base["refused"] = refused
    return dict(base, azimuth_deg=base["from_deg"], turned=False, ok_views=[], views=now,
                reason=(f"no view shows a facade the sun models and no turn of at most {max_turn:g} degrees gives one "
                        f"without a view into the sun" + cap_note + (f" or a view losing its sun ({len(refused)} candidate(s) refused: "
                                                         + "; ".join(f"{r['azimuth_deg']:g}: {r['why']}" for r in refused[:3]) + ")"
                                                         if refused else "") + ": the sun stays"))
