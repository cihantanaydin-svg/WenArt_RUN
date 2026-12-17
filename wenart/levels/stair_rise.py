"""Structure round S18 (17 Dec 2026, diagnosis D21 rows 26-3 and R3 / R6): the rise of a stair comes from the drawn evidence
before the storey height.

What: ``annotate(b, levels, marks)`` writes ``stair["rise"]`` on every drawn stair piece (the record is ``rise_record``): ``kind``
``storey`` (the flight climbs to the storey above) or ``steps`` (an entrance or landing flight: it joins the outside grade, or a
landing, to the floor it stands on and never reaches the storey above), ``rise_m``, ``risers``, ``riser_m``, ``rise_source``
(``marks``: the level marks at the flight's two ends; ``treads``: the numbered treads times a plausible riser; ``storey_height``:
nothing else is drawn, the storey above gives it, ``inferred``), the lower and upper end (``low`` / ``high``: ``z`` and the ``mark``
id, None for the floor the stair stands on), ``storey_m``, ``inferred``, ``reason`` and ``evidence`` (mark ids). The evidence, in
this order:

1. the level marks within ``mark_reach_m`` of the flight's two ends (kinds ``mark_kinds``; the floor the stair stands on counts for
   an end that has no mark of its own): two ends that differ by more than ``mark_tol_m`` give the rise;
2. the numbered treads (``steps_drawn``) times a plausible riser (``riser_min_m`` to ``riser_max_m``);
3. the storey height (the floor of the level above less the stair's floor), the fallback: ``inferred``.

A flight is ``steps`` when its marks give a rise under ``steps_share`` of the storey height and it stands in the open (outside every
room of its level) or both its ends are marked; or when it stands in the open, its upper end is the floor it stands on, its lower
end lies lower (the outside grade) and the rise is under ``arrival_share`` of the storey; or when it stands in the open and its numbered treads cannot reach ``steps_share`` of the storey
at the highest plausible riser. A short run the symbol rule read (``short_steps``) is steps too. A flight in a room without marks
stays a storey stair (its rise is the storey height, ``inferred``, its riser count the build's business).

Why: real26's two street entrances are flights of 7 numbered steps from the street grade (-0.55) to the ground floor (+0.60), 1.15 m,
risers 0.164 m; the reader took them for storey stairs to the first floor (7 risers of 0.489 m, built 3.165 m tall into the slab).

No project, layer, block or language word. The thresholds are ``PARAMS_BUILTIN`` (a copy of the ``stair_rise:`` block of
wenart/defaults.yaml, a test pins the two) read through ``params()``.
"""
from __future__ import annotations

import math
from typing import Optional

RULE = "s18_stair_rise"
KINDS = ("storey", "steps")
RISE_SOURCES = ("marks", "treads", "storey_height")
# The thresholds: BUILTIN is a copy of the ``stair_rise:`` block of wenart/defaults.yaml (Blender's Python has no PyYAML).
PARAMS_BUILTIN = {
    "riser_min_m": 0.14,        # a plausible riser (the lowest the numbered treads of a flight may have)
    "riser_max_m": 0.20,        # ... and the highest
    "riser_default_m": 0.17,    # the riser a flight with no rise drawn takes (the middle of the plausible range; the short run's)
    "steps_share": 0.6,         # a rise under this share of the storey height is a flight of steps, not the storey's stair
    "arrival_share": 0.85,      # a flight in the open that ends on its own floor from below is steps only under this share of the storey (a flight of a whole storey is the stair of the storey below)
    "door_reach_m": 0.6,        # a flight of steps whose upper end is within this of an outside door's face (along the door's outward axis) is that entrance's flight
    "door_axis_dot": 0.9,       # ... and its direction is this close to the door's outward axis
    "above_share": 0.5,         # a flight is never steps (but with a mark at each end) when a stair of the plan above stands over this share of the smaller footprint: it is that stair's lower part
    "steps_riser_max_m": 0.22,  # the highest riser a drawn flight of steps may have (its lowest is the outdoor riser of levels.rules, ``riser_min_outdoor``)
    "door_back_m": 0.2,         # a flight of steps may end this far behind an outside door's face (a flight outside the wall)
    "tread_agree_tol_m": 0.05,  # the numbered treads agree with the storey height when it lies within this of their reach
    "riser_slack_m": 0.03,      # a riser may lie this far outside the plausible range and still be the drawn count's riser
    "mark_reach_m": 1.5,        # a level mark within this of a flight's end belongs to that end
    "mark_tol_m": 0.05,         # two heights within this are the same height
    "storey_tol_m": 0.15,       # a rise within this of the storey height is that storey
    "storey_default_m": 3.0,    # the storey height where the stair's level has no level above
    "mark_kinds": ["floor", "entrance", "ground_finished", "threshold"],   # the marks that give a walking height
}


def params() -> dict:
    """The thresholds: ``PARAMS_BUILTIN`` over which wenart/defaults.yaml's ``stair_rise:`` block is read where PyYAML and the file
    are there (the one accessor every function of the module and its callers use)."""
    out = dict(PARAMS_BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        out.update((yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("stair_rise") or {})
    except (ImportError, OSError):
        pass
    return out


# --------------------------------------------------------------------------------------------------------------- the record
def stair_data(piece: dict) -> dict:
    """The stair record of a piece (``stair`` in the building JSON, ``details.stair`` in a reading), {} without one (pure)."""
    for rec in (piece.get("stair"), (piece.get("details") or {}).get("stair") if isinstance(piece.get("details"), dict) else None):
        if isinstance(rec, dict):
            return rec
    return {}


def rise_of(piece: dict) -> Optional[dict]:
    """The ``rise`` record of a piece's stair (``annotate``), or None (pure)."""
    rec = stair_data(piece).get("rise")
    return rec if isinstance(rec, dict) and rec.get("kind") in KINDS else None


def steps_risers(piece: dict) -> int:
    """The risers of a flight of steps (a short run the symbol rule read, or a flight ``annotate`` called ``steps``), 0 for a storey
    stair (pure). The one test every stage uses for "this flight never reaches the storey above"."""
    data = stair_data(piece)
    try:
        short = int(data.get("short_steps") or 0)
    except (TypeError, ValueError):
        short = 0
    if short > 0:
        return short
    rec = rise_of(piece)
    if rec is not None and rec.get("kind") == "steps":
        try:
            return max(1, int(rec.get("risers") or 1))
        except (TypeError, ValueError):
            return 1
    return 0


def is_steps(piece: dict) -> bool:
    """True for a flight of steps (``steps_risers``; pure)."""
    return steps_risers(piece) > 0


def steps_rise(piece: dict) -> Optional[float]:
    """The rise (m) of a flight of steps: the rise record's, else the short run's risers times the default riser (pure; None for a
    storey stair)."""
    if not is_steps(piece):
        return None
    rec = rise_of(piece)
    if rec is not None and rec.get("kind") == "steps" and isinstance(rec.get("rise_m"), (int, float)):
        return float(rec["rise_m"])
    return round(steps_risers(piece) * float(params()["riser_default_m"]), 4)


def steps_base_offset(piece: dict) -> float:
    """How far below the floor of its level a flight of steps starts (m, <= 0): where its lower end is the outside grade the flight
    climbs from there to the floor; 0 where it starts on the floor (pure)."""
    rec = rise_of(piece)
    if rec is None or rec.get("kind") != "steps":
        return 0.0
    low = (rec.get("low") or {}).get("z")
    floor = rec.get("floor_z")
    if isinstance(low, (int, float)) and isinstance(floor, (int, float)):
        return round(min(0.0, float(low) - float(floor)), 4)
    return 0.0


def stair_steps(piece: dict) -> int:
    """The treads a stair piece draws: ``steps_drawn``, else its flights' lines and winders (pure; 0 unknown)."""
    st = stair_data(piece)
    try:
        if st.get("steps_drawn"):
            return int(st["steps_drawn"])
        return int(sum(int(fl.get("lines") or 0) for fl in st.get("flights") or [] if isinstance(fl, dict))
                   + int(st.get("winders") or 0))
    except (TypeError, ValueError):
        return 0


def steps_riser_limits() -> tuple:
    """``(lowest, highest)`` riser of a drawn flight of steps: the outdoor lower limit of ``levels.rules`` and ``steps_riser_max_m`` (one place)."""
    from wenart.levels import rules as R

    return float(R.level_params()["riser_min_outdoor"]), float(params()["steps_riser_max_m"])


def numbered_treads(piece: dict) -> int:
    """The treads the drawing NUMBERS (``steps_drawn``; 0 when none are read). A flight's drawn lines are not numbers: a stair drawn to the
    plan's cut has lines and no complete count (pure)."""
    try:
        return int(stair_data(piece).get("steps_drawn") or 0)
    except (TypeError, ValueError):
        return 0


def stair_above(piece: dict, up_id, stairs: list, params_: Optional[dict] = None) -> Optional[str]:
    """The id of a stair of the level ``up_id`` that stands over ``above_share`` of the smaller of the two footprints (pure): the plan above
    draws this flight as part of its own stair, so it is the lower part of a storey stair and no flight of steps. None otherwise."""
    p = params_ or params()
    mine = _poly(piece)
    if mine is None or up_id is None:
        return None
    for g in stairs or []:
        if g is piece or g.get("level_id") != up_id:
            continue
        other = _poly(g)
        if other is None:
            continue
        small = min(mine.area, other.area)
        if small > 0 and mine.intersection(other).area / small >= float(p["above_share"]):
            return g.get("id")
    return None


def _poly(piece: dict):
    from shapely.affinity import rotate
    from shapely.geometry import box

    fp = piece.get("footprint") or {}
    c, size = fp.get("center"), fp.get("size")
    if not (isinstance(c, (list, tuple)) and isinstance(size, (list, tuple)) and len(c) >= 2 and len(size) >= 2):
        return None
    g = rotate(box(c[0] - size[0] / 2.0, c[1] - size[1] / 2.0, c[0] + size[0] / 2.0, c[1] + size[1] / 2.0), float(fp.get("rotation_deg") or 0.0),
               origin=(c[0], c[1]))
    return g if g.area > 0 else None


# --------------------------------------------------------------------------------------------------------------- the evidence
def _ends(piece: dict) -> Optional[tuple]:
    """The flight's two ends: the start of its first drawn flight and the end of its last (None without drawn flights)."""
    flights = [f for f in stair_data(piece).get("flights") or [] if isinstance(f, dict) and f.get("start") and f.get("end")]
    if not flights:
        return None
    try:
        a = (float(flights[0]["start"][0]), float(flights[0]["start"][1]))
        c = (float(flights[-1]["end"][0]), float(flights[-1]["end"][1]))
    except (TypeError, ValueError, IndexError):
        return None
    return a, c


def _mark_at(point: tuple, marks: list, p: dict, other: Optional[dict] = None) -> Optional[dict]:
    """The nearest walking-height mark within ``mark_reach_m`` of a flight end (not the mark the other end took), or None."""
    best = None
    for m in marks:
        if not isinstance(m, dict) or m.get("kind") not in p["mark_kinds"] or not isinstance(m.get("z"), (int, float)):
            continue
        pt = m.get("point")
        if not isinstance(pt, (list, tuple)) or len(pt) < 2 or (other is not None and m.get("id") == other.get("id")):
            continue
        d = math.hypot(float(pt[0]) - point[0], float(pt[1]) - point[1])
        if d <= float(p["mark_reach_m"]) and (best is None or d < best[0]):
            best = (d, m)
    return None if best is None else best[1]


def _storey(levels: list, level: dict) -> tuple:
    """The storey height above ``level`` (the next higher base level's elevation less its own) and that level's id."""
    z = float(level.get("elevation") or 0.0)
    above = [lv for lv in levels if isinstance(lv.get("elevation"), (int, float)) and float(lv["elevation"]) > z + 1e-6]
    if not above:
        return None, None
    up = min(above, key=lambda lv: float(lv["elevation"]))
    return round(float(up["elevation"]) - z, 4), up.get("id")


def _in_the_open(piece: dict, rooms: list, level_id) -> bool:
    """True when the flight's footprint centre lies in none of its level's rooms (a flight outside the walls)."""
    c = (piece.get("footprint") or {}).get("center")
    if not isinstance(c, (list, tuple)) or len(c) < 2:
        return False
    from shapely.geometry import Point, Polygon

    pt = Point(float(c[0]), float(c[1]))
    for r in rooms or []:
        if r.get("level_id") != level_id or len(r.get("polygon") or []) < 3:
            continue
        try:
            poly = Polygon(r["polygon"])
            if poly.is_valid and poly.contains(pt):
                return False
        except (TypeError, ValueError):
            continue
    return True


def rise_record(piece: dict, level: dict, levels: list, marks: list, rooms: list, stairs: Optional[list] = None) -> dict:
    """The ``stair["rise"]`` record of one stair piece on ``level`` (the module docstring; pure). ``levels`` are the base levels,
    ``marks`` the building's ``level_marks``, ``rooms`` its rooms, ``stairs`` its stair pieces (the plan above's stair over this one)."""
    p = params()
    floor_z = float(level.get("elevation") or 0.0)
    storey, up_id = _storey(levels, level)
    storey_ref = storey if storey is not None else float(p["storey_default_m"])
    n = numbered_treads(piece)                 # numbered treads only: the drawn lines of a flight cut by the plan are no count
    lines_n = stair_steps(piece)
    above = stair_above(piece, up_id, stairs or [], p)
    try:
        short = int(stair_data(piece).get("short_steps") or 0)
    except (TypeError, ValueError):
        short = 0
    open_air = _in_the_open(piece, rooms, level.get("id"))
    tol = float(p["mark_tol_m"])
    ends = _ends(piece)
    # the marks of the stair's own plan: another storey's marks stand over the same place in the plan
    marks = [m for m in marks if isinstance(m, dict) and m.get("level_id") == level.get("id")]
    lo = hi = None                      # the lower and upper end: {"z", "mark"}
    marked = 0                          # the ends that carry a mark of their own (a mark at the floor it stands on counts)
    if ends is not None:
        a = _mark_at(ends[0], marks, p)
        c = _mark_at(ends[1], marks, p, other=a)
        za = float(a["z"]) if a else None
        zc = float(c["z"]) if c else None
        marked = (a is not None) + (c is not None)
        if za is not None and zc is not None and abs(za - zc) > tol:
            lo, hi = ({"z": za, "mark": a["id"]}, {"z": zc, "mark": c["id"]}) if za < zc else \
                     ({"z": zc, "mark": c["id"]}, {"z": za, "mark": a["id"]})
        elif (za is None) != (zc is None):
            # one end marked: the other end is the floor the stair stands on, when the mark is a different height
            m, z = (a, za) if za is not None else (c, zc)
            if abs(z - floor_z) > tol:
                lo, hi = ({"z": z, "mark": m["id"]}, {"z": floor_z, "mark": None}) if z < floor_z else \
                         ({"z": floor_z, "mark": None}, {"z": z, "mark": m["id"]})
    rise = None
    source = "storey_height"
    reason = ""
    kind = "storey"
    ev: list = []
    rmin, rmax = float(p["riser_min_m"]), float(p["riser_max_m"])
    reach = (n * rmin, n * rmax) if n else None
    if lo is not None and hi is not None and hi["z"] - lo["z"] > tol:
        rise = round(hi["z"] - lo["z"], 4)
        source = "marks"
        ev = [x["mark"] for x in (lo, hi) if x.get("mark")]
        arrives_on_floor = abs(hi["z"] - floor_z) <= tol and lo["z"] < floor_z - tol
        if marked == 2 and rise / storey_ref < float(p["steps_share"]) \
                or above is None and (short > 0 or (rise / storey_ref < float(p["steps_share"]) and open_air)
                                      or (open_air and arrives_on_floor and rise / storey_ref < float(p["arrival_share"]))):
            kind = "steps"
            reason = (f"its level marks give {rise:.2f} m, from {lo['z']:+.2f} to {hi['z']:+.2f} (the storey above is "
                      f"{storey_ref:.2f} m): a flight of steps to the floor it stands on, never to the storey above")
        elif abs(rise - storey_ref) <= float(p["storey_tol_m"]):
            reason = f"its level marks give {rise:.2f} m: the storey ({storey_ref:.2f} m)"
        else:
            reason = (f"its level marks give {rise:.2f} m and the storey above is {storey_ref:.2f} m: kept as the storey's "
                      f"stair (not a flight in the open, its marks are not both ends)")
    elif short > 0 and above is None:
        kind, source = "steps", "treads"
        rise = round(short * float(p["riser_default_m"]), 4)
        reason = f"a short run of {short} risers: {rise:.2f} m at {float(p['riser_default_m']):.2f} m a riser"
    elif open_air and above is None and reach is not None and reach[1] < float(p["steps_share"]) * storey_ref:
        kind, source = "steps", "treads"
        rise = round(n * float(p["riser_default_m"]), 4)
        reason = (f"{n} numbered treads in the open climb {reach[0]:.2f}-{reach[1]:.2f} m at {rmin:.2f}-{rmax:.2f} m a riser, "
                  f"under {float(p['steps_share']):.0%} of the storey ({storey_ref:.2f} m): a flight of steps, {rise:.2f} m at "
                  f"{float(p['riser_default_m']):.2f} m a riser")
    else:
        rise = round(storey_ref, 4)
        agree = bool(reach and reach[0] - float(p["tread_agree_tol_m"]) <= storey_ref <= reach[1] + float(p["tread_agree_tol_m"]))
        reason = ("no level mark at the ends of the flight: the storey height " + f"{storey_ref:.2f} m"
                  + ("" if storey is not None else " (assumed, no level above)")
                  + (f"; its {n} numbered treads {'agree' if agree else 'do not agree'} ({reach[0]:.2f}-{reach[1]:.2f} m at "
                     f"{rmin:.2f}-{rmax:.2f} m a riser)" if reach else ""))
    risers = riser = None
    if kind == "steps":
        if short > 0:
            risers = short
        elif n and rmin - float(p["riser_slack_m"]) <= rise / n <= rmax + float(p["riser_slack_m"]):
            risers = n
        else:
            risers = max(1, int(round(rise / float(p["riser_default_m"]))))
        riser = round(rise / risers, 4)
        if lo is None:
            # no mark: a flight in the open arrives at the floor from the grade, a short run in a room climbs from the floor
            lo, hi = (({"z": round(floor_z - rise, 4), "mark": None}, {"z": round(floor_z, 4), "mark": None}) if open_air else
                      ({"z": round(floor_z, 4), "mark": None}, {"z": round(floor_z + rise, 4), "mark": None}))
    inferred = source != "marks" or marked != 2
    return {"kind": kind, "rule": RULE, "rise_m": rise, "risers": risers, "riser_m": riser, "rise_source": source,
            "low": lo, "high": hi, "floor_z": round(floor_z, 4), "storey_m": storey, "level_above": up_id,
            "in_the_open": bool(open_air), "numbered_treads": n or None, "drawn_lines": lines_n or None, "stair_above": above, "inferred": bool(inferred),
            "method": "vector" if not inferred else "inferred", "reason": reason, "evidence": ev}


def annotate(b: dict, levels: list, marks: list) -> list:
    """Write ``stair["rise"]`` on every stair piece of ``b`` (in place) and settle a flight of steps: it is no storey stair, so the
    slab openings and the ``stair_blocked`` / ``stairs_not_stacked`` records the storey reading wrote for it go. Returns the flights
    of steps as ``[{"id", "level_id", "rise", "reason", "changed"}]`` (``changed``: they were storey stairs before; the caller logs)."""
    from wenart.ingest import structure_type as ST

    by_id = {lv.get("id"): lv for lv in levels}
    out = []
    stairs = [g for g in b.get("furniture") or [] if ST.is_stair(g)]
    for f in b.get("furniture") or []:
        if not ST.is_stair(f) or f.get("level_id") not in by_id:
            continue
        data = stair_data(f)
        if not data:
            continue
        was_steps = bool((data.get("rise") or {}).get("kind") == "steps") or int(data.get("short_steps") or 0) > 0
        before = data.pop("rise", None) or {}
        rec = rise_record(f, by_id[f["level_id"]], levels, marks, b.get("rooms") or [], stairs)
        data["rise"] = rec
        if rec["kind"] != "steps":
            continue
        retired = retire_storey_records(b, f)
        # drawn values kept (review M4): what the flight was read as before, and the records that went, stay on its rise record across both passes
        was = "steps" if was_steps else "storey"
        rec["previous_kind"] = before.get("previous_kind") or was
        gone = {k: (before.get("retired") or {}).get(k) or v for k, v in retired.items()}
        if any(gone.values()):
            rec["retired"] = gone
        out.append({"id": f.get("id"), "level_id": f.get("level_id"), "rise": rec, "reason": rec["reason"],
                    "changed": not was_steps, "retired": retired})
    return out


def retire_storey_records(b: dict, piece: dict) -> dict:
    """A flight of steps has no opening in a slab, never "does not stack" and is never blocked: the slab openings it cut
    (``furniture_id``), its ``stairs_not_stacked`` rows and its ``stair_blocked`` flag go (the storey reading wrote them before the
    rise was known). Returns what went (``{"openings": [slab ids], "not_stacked": [slab ids], "stair_blocked": bool}``, the log's evidence)."""
    pid = piece.get("id")
    gone = {"openings": [], "not_stacked": [], "stair_blocked": piece.pop("stair_blocked", None) is not None}
    for s in b.get("slabs") or []:
        if not isinstance(s, dict):
            continue
        if s.get("openings"):
            kept = [o for o in s["openings"] if not (isinstance(o, dict) and o.get("furniture_id") == pid)]
            if len(kept) != len(s["openings"]):
                gone["openings"].append(s.get("id"))
            s["openings"] = kept
        if s.get("stairs_not_stacked"):
            if any(isinstance(r, dict) and r.get("stair") == pid for r in s["stairs_not_stacked"]):
                gone["not_stacked"].append(s.get("id"))
            s["stairs_not_stacked"] = [r for r in s["stairs_not_stacked"] if not (isinstance(r, dict) and r.get("stair") == pid)]
            if not s["stairs_not_stacked"]:
                s.pop("stairs_not_stacked")
    return gone


# --------------------------------------------------------------------------------------------------------------- at a door
def _going(piece: dict) -> Optional[float]:
    """The depth of one tread of the piece's first drawn flight (its drawn spacing, else its length over its lines)."""
    flights = [f for f in stair_data(piece).get("flights") or [] if isinstance(f, dict)]
    if not flights:
        return None
    f = flights[0]
    try:
        if f.get("spacing"):
            return float(f["spacing"])
        n = int(f.get("lines") or 0)
        return math.hypot(f["end"][0] - f["start"][0], f["end"][1] - f["start"][1]) / (n - 1) if n > 1 else None
    except (TypeError, ValueError, KeyError, IndexError):
        return None


def flight_at_door(b: dict, level_id, face, outward, p: Optional[dict] = None) -> Optional[dict]:
    """The flight of steps (``annotate``) that stands at an outside door: its upper end within ``door_reach_m`` of the door's ``face``
    along the ``outward`` axis (a flight outside the wall: the end may lie a little behind the face), the door inside its width, its
    direction along the axis (``door_axis_dot``); the nearest wins. None when no flight of steps is there (pure)."""
    p = p or params()
    best = None
    for f in b.get("furniture") or []:
        rec = rise_of(f)
        if f.get("level_id") != level_id or rec is None or rec.get("kind") != "steps" or int(stair_data(f).get("short_steps") or 0):
            continue
        ends = _ends(f)
        if ends is None:
            continue
        axis = (ends[1][0] - ends[0][0], ends[1][1] - ends[0][1])
        norm = math.hypot(*axis)
        if norm < 1e-6 or abs((axis[0] * outward[0] + axis[1] * outward[1]) / norm) < float(p["door_axis_dot"]):
            continue
        end = min(ends, key=lambda e: abs((e[0] - face[0]) * outward[0] + (e[1] - face[1]) * outward[1]))
        t = (end[0] - face[0]) * outward[0] + (end[1] - face[1]) * outward[1]
        if not -float(p["door_back_m"]) <= t <= float(p["door_reach_m"]):
            continue
        if best is None or abs(t) < best[0]:
            best = (abs(t), f)
    return None if best is None else best[1]


def entrance_numbers(piece: dict, rise: float, door_width: float, handrail_from: float, cheek_from: float) -> Optional[dict]:
    """The ``steps`` and ``landing`` of a ``site.entrances`` record that takes a drawn flight of steps for its way up (pure): its risers,
    its drawn tread depth, its width; the top tread is the landing (the flight meets the facade), at least the door wide."""
    n, tread = steps_risers(piece), _going(piece)
    flights = [f for f in stair_data(piece).get("flights") or [] if isinstance(f, dict)]
    if n < 1 or not tread or not flights or rise <= 0:
        return None
    width = max(float(flights[0].get("width") or 0.0), float(door_width))
    riser = rise / n
    return {"steps": {"count": n, "riser": round(riser, 4), "tread": round(tread, 3), "rule_2r_t": round(2 * riser + tread, 4),
                      "flights": [n], "intermediate_landings": 0, "width": round(width, 3), "handrails": rise > handrail_from,
                      "cheek_walls": rise > cheek_from, "run": round((n - 1) * tread, 3), "source": "drawn", "piece": piece.get("id")},
            "landing": {"width": round(width, 3), "depth": round(tread, 3)}}
