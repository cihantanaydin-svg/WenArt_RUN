"""A building that makes sense, second series (12 Nov 2026; the architect's audit of 8 buildings, user: "Make sense of
the building", "This is for all the projects").

What: ``apply(build, texts_by_level)`` runs in ``completion.complete`` after the core rules and the windows; it changes
the building in place and returns the record written to ``level_inference.sense_rules``:

1. **Exterior flags from the outline** (``exterior``; the staged rule ``exterior_spans`` replaces it when switched
   on): a wall is exterior where a room lies on one side and the open air (beyond the level's filled outline, a
   balcony out there, or a light well: one definition with the windows, the amended R14) on the other, interior where
   rooms lie on both sides. An open-air room inside the outline (a terrace, a loggia) is unknown, never a room: a drawn
   flag stays (review MF8). The flag changes only when one of the two holds along at least ``CLEAR_SHARE`` of all the
   wall's stations (stations with no room on either side count too); else the drawn flag stays. Each change keeps
   ``drawn_exterior`` (``adjusted_by_ai`` by code).
2. **A stair rises only into a storey over it** (``stairs``): a stair whose storey above exists and covers less than
   ``STAIR_COVER`` of its footprint (outside the storey's outline: an open roof), or whose storey above is an open roof
   terrace that draws no stair or stair head over it (S1-10c), is the arriving flight drawn on its storey: it is not
   built upward (``build: false``) and its void in the slab above is removed. It stays (a review record, nothing
   changed) when the storey above draws a stair of about its size near it (also misregistered, within
   ``STAIR_NEAR_M``), a riser tag on it climbs the full storey, the storey above is read too thinly to tell, or it
   arrives on a terrace drawn over it (review MF1, REG-07). The variants follow their base level. The top storey's
   stairs are the builder's (``shell.plan_stairs``: an arrival or capped under the roof).
3. **Shafts are voids** (``shafts``): a face named or holding a shaft word (``SHAFT_RE``: ŞAFT, Ş., TESİSAT, BACA,
   HAVALANDIRMA, duct, riser) that no door reaches and at most ``SHAFT_MAX_M2`` is a shaft (room type ``shaft``, never
   furnished), with its void in the slab of every storey above where the storey below has the shaft too.
4. **Balconies have a door** (``balconies``): a balcony (outdoor space) deeper than ``SERVICE_DEPTH_M`` that no door
   touches (any door within its wall's half thickness and ``DOOR_TOUCH_M`` of it, from any room or none, or an
   entrance onto it) gets one: an opening between it and a habitable room (its probe in this balcony, on any face)
   becomes its door only when a door's swing is drawn at it (an arc of about its width at one of its jambs, sweeping
   at least ``SWING_SWEEP_DEG``: the coordinator's decision of 12 Nov 2026) and it carries no drawn window evidence (a
   W/H tag under 1.8 m high, a window layer or block); a doorless gap there becomes its door; else nothing is changed
   and a review record is written (never a door through a solid drawn wall, never a tagged window retyped: review
   POD-01, REG-06, CS1-03, MF2). A level read with low confidence is left as it is. A shallower balcony is a service
   balcony (an AC ledge reached through its window): its window stays (audit real03-14).
   6 Dec 2026 (round B1, rule R27-CONV, ``conventions``, switch ``balcony_door_convention``, UL703): the drawing's own
   balcony-door convention. On a drawing (a file, else a region) with at least ``CONV_MIN_BALCONIES`` deeper balconies
   none of which has a door (a door at it, an entrance, a doorless gap), where at least ``CONV_SHARE`` of their openings
   onto habitable rooms are one drawn element (``element_kind``: the same block definition, xref prefix removed, else the
   same layers and stroke pattern, read from the strokes of the opening's own evidence), that stands (at least
   ``CONV_SHARE`` of its places) at these balconies and nowhere else, and whose own block or layer names do not say
   a plain window word (``_says_window``; a glass word or a door word does not), every such opening becomes the glazed balcony door (``_convention_door``, ``adjusted_by_ai``,
   the convention record in ``level_inference.balcony_conventions`` and in the door's evidence). A tag under 1.8 m high or
   a drawn sill over ``CONV_SILL_MAX_M`` keeps that window; a mixed drawing keeps the swing rule above. Every scope judged
   is recorded, held or not, with its reason.
5. **An upper-floor door onto nothing** (``doors_onto_nothing``, 22 Nov 2026, S3, UL356): a door that RC17 finds
   opening into the air, drawn without a swing or a door block, is a window when its gap lies on a window layer or it
   carries a window's evidence; else it stays and becomes a question (``needs_review`` kind ``door_onto_nothing``).
   23 Nov 2026 (UL371, the user's C0097 on real15, "Wall or column"): such a door narrower than any door
   (``NARROW_DOOR_M``) with no door-high tag is no door: it is closed (``openings_merged``, ``corrected_by_ai`` rule
   ``narrow_door``) with what the drawing holds in its gap (``narrow_gap_content``: a column, wall material), the wall
   runs on.
6. **A fire stair's enclosure is closed** (``fire_stairs``, 22 Nov 2026, S4, UL357): a doorless gap of a fire stair's
   enclosure is its door read again on a stacked wall run (merged), its door (a door-high tag, or the only way to the
   hall when empty), or wall (empty, to a flat).
7. **An empty gap's note follows the building's outline** (``empty_gap_notes``, 23 Nov 2026, UL372): once the walls and
   flags are final, an empty gap is noted 'in an exterior wall' (a possible undrawn door or window, unverified) only
   where a room lies on one side and the open air on the other, 'in an inner wall' where rooms lie on both sides.

Why: the audit's real21-4 and real20-9 (interior walls flagged exterior, where inferred windows would go), real10-5 (a
stair copied onto the top normal floor rising onto the open roof), real20-11, real03-4 and real06-10 (shafts read as
rooms or lost), real20-10 (balconies with no door). Each is a general rule.

How: pure geometry on the building dict (``completion.Level`` probes); no AI. Every change passes
``rule_guards.blocked`` first (rule keys ``exterior_flag``, ``stair_over_nothing``, ``shaft``, ``balcony_door``): a
guard or a rule switched off stops it, logged in ``level_inference.guarded``.
"""
from __future__ import annotations

import collections
import re
from typing import Optional

from shapely.geometry import Point

from wenart import building as B
from wenart import common_areas as CA
from wenart import geometry as G
from wenart.ingest import completion as CP
from wenart.ingest import rule_guards as RG
from wenart.ingest import structure_type as ST  # noqa: E402  (G3 second fix round, S3: the structure type)

STAIR_COVER = 0.3
STAIR_SIZE_TOL_M = 0.2          # a stair the storey above draws is the same one when each side is this close ...
STAIR_NEAR_M = 4.0              # ... and it lies this near (a misregistered storey: about 3 m off; REG-07)
STAIR_REG_M = 1.0               # ... farther than this: the storeys do not register (a finding)
RISE_TOL_M = 0.10               # a riser tag climbing the storey height within this keeps the stair
STATION_M = 0.25
CLEAR_SHARE = 0.75              # the share of a wall's stations one side must hold before its flag changes
DOOR_TOUCH_M = 0.30             # a door this far beyond its wall's half thickness from a balcony opens onto it
SWING_SWEEP_DEG = 75.0          # a door's swing sweeps at least this (a quarter); a tick or a sill arc less
# size tags: ``wenart.ingest.tag_grammar`` (27 Nov 2026, R09: one parser for the pipeline; ``_tag_cm`` below)
def _tag_cm(text, door: bool = False, window: bool = False):
    """``(width, height)`` in cm of the size tag ``text`` writes (``tag_grammar.parse``), or None; ``door``: not a tag
    whose code or words say window; ``window``: not one whose code or words say door (pure)."""
    from wenart.ingest import tag_grammar as TG

    t = TG.parse(text)
    if t is None or (door and t.says_window) or (window and t.says_door):
        return None
    return t.w_cm, t.h_cm


WINDOW_LAYER_RE = re.compile(r"pencere|penc|window|glass|glazing|(?<![a-z])cam(?![a-z])|fenster|fenetre|ventana")
# 6 Dec 2026 (round B1 review): the words that make a drawn element the drawing's window for the balcony-door convention:
# plain window words only. A glass word (glass, cam, glazing) or a glazing geometry role does not: drafters name a glazed
# balcony door 'pencere-kapi', 'camli balkon kapisi', 'glass door'. A door word in the same name overrides a window word.
PLAIN_WINDOW_RE = re.compile(r"pencere|penc|window|fenster|fenetre|ventana")
DOOR_WORD_RE = re.compile(r"kapi|door|(?<![a-z])tur(?![a-z])|porte|puerta")
TERRACE_RE = re.compile(r"(?<![a-z])(?:teras|terasi|terrace|dachterrasse|roof\s+terrace)(?![a-z])")
SHAFT_RE = re.compile(r"(?<![a-z])(?:saft|s\.|tesisat|baca|havalandirma|hava\s+bacasi|duct|riser|vent\s+shaft)"
                      r"(?![a-z])")
SHAFT_MAX_M2 = 3.0
SWING_RADIUS = (0.3, 1.3)       # a door's swing: an arc whose radius is this share of the opening's width ...
SWING_REACH_M = 0.30            # ... with its centre or one of its ends this close to one of its jambs
SERVICE_DEPTH_M = 1.0           # a balcony this shallow or less is a service balcony (an AC ledge): its window stays
HABITABLE = ("bedroom", "living", "kitchen", "office", "study", "dining")


def _fold(t) -> str:
    return CP._fold(t)


# --------------------------------------------------------------------------------------------- 1. exterior flags
def exterior_flags(b: dict) -> list:
    """Rule 1 (the module docstring); returns the changes ``[{wall, level_id, exterior, reason}]``."""
    from shapely.prepared import prep

    from wenart.ingest import ground_floor as GF

    out = []
    for lv in b.get("levels") or []:
        level = CP.Level(b, lv["id"])
        if level.outline is None:
            continue
        bands = {wid: GF._band(ww) for wid, ww in level.walls.items() if CP._axis(ww)[2] >= 0.05}
        for w in level.walls.values():
            a, u, length = CP._axis(w)
            if length < 0.3:
                continue
            n = (-u[1], u[0])
            reach = float(w.get("thickness") or 0.15) / 2.0 + CP.PROBE_M
            ext = inner = other = 0
            steps = max(1, int(length / STATION_M))
            # (20 Nov 2026, pre-pod review R03-07: short wall stubs at the corridor ends kept walls between rooms below
            # the share) a station whose probe falls inside another wall's solid is not counted
            solid = [prep(p) for wid, p in bands.items() if wid != w["id"] and p.distance(
                Point((a[0] + u[0] * length / 2.0, a[1] + u[1] * length / 2.0))) <= length / 2.0 + reach + 0.5]
            for k in range(steps + 1):
                t = length * (k + 0.5) / (steps + 1)
                c = (a[0] + u[0] * t, a[1] + u[1] * t)
                qs = [(c[0] + s * n[0] * reach, c[1] + s * n[1] * reach) for s in (1, -1)]
                if any(s.contains(Point(q)) for s in solid for q in qs):
                    continue
                kinds = [level.kind_at(q, "") for q in qs]
                # an open-air room inside the outline (a terrace, a loggia) is unknown: never a room (MF8)
                kinds = ["unknown" if x == "balcony" and level._inside is not None and level._inside.contains(Point(q))
                         else x for x, q in zip(kinds, qs)]
                inside = [x == "room" for x in kinds]
                # a light well is open air, as for the windows (the amended R14; POD-07)
                outside = [x in ("outside", "balcony", "light_well") for x in kinds]
                if any(inside) and any(outside):
                    ext += 1
                elif all(inside):
                    inner += 1
                else:
                    other += 1
            total = ext + inner + other
            if ext + inner < 3:
                continue
            if ext >= CLEAR_SHARE * total:
                flag = True
            elif inner >= CLEAR_SHARE * total:
                flag = False
            else:
                continue                                    # partly on the outline or unknown: the drawn flag stays
            if bool(w.get("exterior")) == flag or RG.blocked(
                    "exterior_flag", b, {"level_id": lv["id"], "wall": w["id"], "exterior": flag,
                                         "stations": [ext, inner, other]}):
                continue
            reason = (f"{w['id']}: {'the open air' if flag else 'rooms'} on {'one side' if flag else 'both sides'} along "
                      f"{max(ext, inner)} of {total} stations: {'exterior' if flag else 'interior'} by the building "
                      f"outline (drawn flag {bool(w.get('exterior'))})")
            for ww in b.get("walls") or []:
                if ww["id"] == w["id"]:
                    ww["drawn_exterior"] = bool(ww.get("exterior"))
                    ww["exterior"] = flag
                    ww["adjusted_by_ai"] = {"by": "code", "rule": "exterior_from_outline", "reason": reason,
                                            "changed": {"exterior": ww["drawn_exterior"]}}
            out.append({"wall": w["id"], "level_id": lv["id"], "exterior": flag, "reason": reason})
    return out


# ------------------------------------------------------------------------------------------------------ 2. stairs
def _flights_of(f: dict) -> Optional[list]:
    """``[(run, width, lines)]`` of a stair's drawn flights, or None (pure)."""
    st = f.get("stair") if isinstance(f.get("stair"), dict) else {}
    fl = st.get("flights") or []
    if not fl:
        return None
    try:
        return [(G.distance(x["start"][:2], x["end"][:2]), float(x.get("width") or 0), int(x.get("lines") or 0))
                for x in fl]
    except (KeyError, TypeError, ValueError):
        return None


def _same_flights(f: dict, g: dict) -> bool:
    """20 Nov 2026 (pre-pod review OL-03: real14's fire stair on the terrace storey was read 0.61 m shallower, its
    landing not read, and the stair under it was cut): the same stair by its flights: the same turn and number of
    flights, each flight's width and run within ``STAIR_SIZE_TOL_M`` and its tread lines within one (pure)."""
    a, c = _flights_of(f), _flights_of(g)
    if not a or not c or len(a) != len(c):
        return False
    ta, tc = (f.get("stair") or {}).get("turn"), (g.get("stair") or {}).get("turn")
    if ta and tc and ta != tc:
        return False
    return all(abs(x[0] - y[0]) <= STAIR_SIZE_TOL_M and abs(x[1] - y[1]) <= STAIR_SIZE_TOL_M and abs(x[2] - y[2]) <= 1
               for x, y in zip(sorted(a), sorted(c)))


def _same_stair_above(b: dict, f: dict, above: str) -> Optional[tuple]:
    """``(stair, distance)``: a stair the storey above draws of about ``f``'s size (``STAIR_SIZE_TOL_M``) or with the
    same flights (``_same_flights``, OL-03) within ``STAIR_NEAR_M`` (pure)."""
    fp = f["footprint"]
    mine = sorted(float(v) for v in fp["size"])
    best = None
    for g in b.get("furniture") or []:
        gp = g.get("footprint") or {}
        if g.get("level_id") != above or not ST.is_stair(g) or not gp.get("size"):
            continue
        other = sorted(float(v) for v in gp["size"])
        d = G.distance(fp["center"][:2], gp["center"][:2])
        same = all(abs(x - y) <= STAIR_SIZE_TOL_M for x, y in zip(mine, other)) or _same_flights(f, g)
        if same and d <= STAIR_NEAR_M and (best is None or d < best[1]):
            best = (g, d)
    return best


def _thin(b: dict, lv: dict) -> Optional[str]:
    """Why the storey ``lv`` is read too thinly to say what is over a stair (pure): most of its room labels lie in no
    room, or it has 3 rooms or fewer while its plan has 10 or more room labels; None otherwise."""
    rooms = sum(1 for r in b.get("rooms") or [] if r.get("level_id") == lv["id"])
    lost = sum(1 for p in lv.get("reading_places") or [] if p.get("kind") == "unplaced_label")
    if rooms == 0:
        return f"{lv['id']} has no room read"
    if lost > rooms:
        return f"{lv['id']} has {lost} room labels in no room against {rooms} rooms read"
    if rooms <= 3 and rooms + lost >= 10:
        return f"{lv['id']} has {rooms} rooms read for {rooms + lost} room labels"
    return None


def _terrace_over(b: dict, above: dict, poly, texts: list) -> Optional[str]:
    """A terrace drawn over the stair on the storey above (a terrace space or room, or a TERAS word over it), or None."""
    for s in (b.get("site") or {}).get("outdoor_spaces") or []:
        p = CP._poly(s.get("polygon"))
        if s.get("level_id") == above["id"] and p is not None and str(s.get("kind") or "") in CP.OPEN_AIR and \
                p.intersects(poly):
            return f"the {s.get('kind')} {s['id']}"
    for r in b.get("rooms") or []:
        p = CP._poly(r.get("polygon"))
        if r.get("level_id") == above["id"] and p is not None and str(r.get("room_type") or "") in CP.OPEN_AIR and \
                p.intersects(poly):
            return f"the {r.get('room_type')} {r['id']}"
    for t in texts or []:
        if TERRACE_RE.search(_fold(t.get("text"))) and poly.buffer(1.0).contains(Point(t["x"], t["y"])):
            return f"the word '{t['text']}'"
    return None


def stairs_over_nothing(b: dict, texts_by_level: Optional[dict] = None) -> list:
    """Rule 2 (the module docstring); returns the records ``[{stair, level_id, reason}]`` (``kept`` True for a stair
    left as it is with a review reason)."""
    from shapely.geometry import Polygon

    storeys = sorted((lv for lv in b.get("levels") or [] if not lv.get("base_level_id")),
                     key=lambda lv: (lv.get("order") or 0, lv["id"]))
    ids = [lv["id"] for lv in storeys]
    by_id = {lv["id"]: lv for lv in storeys}
    out, stopped = [], []
    for f in b.get("furniture") or []:
        if not ST.is_stair(f) or f.get("build") is False or f.get("level_id") not in ids or \
                not (f.get("footprint") or {}).get("size"):
            continue
        k = ids.index(f["level_id"])
        if k + 1 >= len(ids):
            continue
        above = by_id[ids[k + 1]]
        if not any(r.get("level_id") == above["id"] for r in b.get("rooms") or []):
            continue
        outline = CP.Level(b, above["id"]).outline
        if outline is None:
            continue
        fp = f["footprint"]
        poly = Polygon(G.rotated_rectangle(fp["center"], fp["size"], fp["rotation_deg"]))
        if poly.area <= 0:
            continue
        cover = outline.intersection(poly).area / poly.area
        texts = (texts_by_level or {}).get(above["id"]) or []
        over_roof = cover < STAIR_COVER
        # S1-10c: an open roof terrace storey that draws no stair or stair head over it (a stair head: any enclosed
        # room of that storey over at least half of the stair, whatever its label: real10's 'Oda' over its core stair)
        heads = [r for r in b.get("rooms") or [] if r.get("level_id") == above["id"]
                 and str(r.get("room_type") or "") not in CP.OPEN_AIR
                 and (CP._poly(r.get("polygon")) or Polygon()).intersection(poly).area >= 0.5 * poly.area]
        open_top = bool(above.get("roof_terrace")) and k + 2 >= len(ids) and not heads
        if not over_roof and not open_top:
            continue
        # what keeps it (review MF1, REG-07): the same stair drawn above, a riser tag for the full storey, a storey read
        # too thinly, a terrace it arrives on
        keep = None
        same = _same_stair_above(b, f, above["id"])
        if same is not None:
            keep = (f"{above['id']} draws the stair {same[0]['id']} of its size {same[1]:.1f} m away"
                    + (" (the storeys do not register: a finding)" if same[1] > STAIR_REG_M else ""))
        rise = None
        if isinstance(above.get("elevation"), (int, float)) and isinstance(by_id[f["level_id"]].get("elevation"),
                                                                           (int, float)):
            rise = float(above["elevation"]) - float(by_id[f["level_id"]]["elevation"])
        if keep is None and rise and f.get("risers") and f.get("riser_m") and \
                abs(float(f["risers"]) * float(f["riser_m"]) - rise) <= RISE_TOL_M:
            keep = f"its riser tag climbs {float(f['risers']) * float(f['riser_m']):.2f} m, the storey height"
        if keep is None:
            keep = _thin(b, above)
        if keep is None and over_roof:
            ter = _terrace_over(b, above, poly, texts)
            keep = f"it arrives on {ter} drawn over it on {above['id']}" if ter else None
        if keep is not None:
            out.append({"stair": f["id"], "level_id": f["level_id"], "kept": True,
                        "reason": f"the stair {f['id']} of {f['level_id']} is "
                                  + (f"{cover * 100:.0f} % under {above['id']}" if over_roof else
                                     f"under the open roof terrace {above['id']}")
                                  + f", but {keep}: kept (to review)"})
            continue
        if RG.blocked("stair_over_nothing", b, {"level_id": f["level_id"], "stair": f["id"], "above": above["id"]}):
            continue
        what = (f"has no storey over it ({above['id']} covers {cover * 100:.0f} % of it)" if over_roof else
                f"rises into the open roof terrace {above['id']}, which draws no stair or stair head over it")
        reason = (f"the stair {f['id']} of {f['level_id']} {what}: the arriving flight drawn on {f['level_id']}, not "
                  f"built upward; its void in the slab above is removed")
        stopped.append((f, reason))
    for f, reason in stopped:
        _stop(b, f, reason)
        out.append({"stair": f["id"], "level_id": f["level_id"], "reason": reason})
        # the variants of its level follow it (a variant's copy of the same stair)
        for g in b.get("furniture") or []:
            lv = next((x for x in b.get("levels") or [] if x["id"] == g.get("level_id")), {})
            gp = g.get("footprint") or {}
            if g is not f and ST.is_stair(g) and lv.get("base_level_id") == f["level_id"] and \
                    gp.get("center") and g.get("build") is not False and \
                    G.distance(gp["center"][:2], f["footprint"]["center"][:2]) <= 0.5:
                _stop(b, g, reason + f" (the variant {lv['id']} follows {f['level_id']})")
                out.append({"stair": g["id"], "level_id": g["level_id"], "reason": reason + " (variant)"})
    return out


def _stop(b: dict, f: dict, reason: str) -> None:
    f["build"] = False
    f["adjusted_by_ai"] = {"by": "code", "rule": "stair_over_nothing", "reason": reason}
    for s in b.get("slabs") or []:
        if s.get("below_level_id") == f["level_id"]:
            s["openings"] = [o for o in s.get("openings") or [] if o.get("furniture_id") != f["id"]]



# ------------------------------------------------------------------------------------------------------ 3. shafts
def shaft_word(room: dict, texts: Optional[list]) -> Optional[str]:
    for key in ("label_raw", "label"):
        if SHAFT_RE.search(_fold(room.get(key)).lower()):
            return str(room.get(key))
    p = CP._poly(room.get("polygon"))
    if p is None or not texts:
        return None
    for t in texts:
        if SHAFT_RE.search(_fold(t["text"]).lower()) and p.buffer(0.05).contains(Point(t["x"], t["y"])):
            return str(t["text"]).strip()
    return None


def shafts(b: dict, texts_by_level: dict) -> list:
    """Rule 3 (the module docstring); returns the records ``[{room, level_id, reason}]``."""
    out, by_level = [], {}
    for lv in b.get("levels") or []:
        lid = lv["id"]
        doors = [o for o in b.get("openings") or [] if o.get("level_id") == lid and o.get("type") == "door"
                 and o.get("center")]
        for r in b.get("rooms") or []:
            if r.get("level_id") != lid or r.get("room_subtype") == "light_well" or CP.is_lift(r):
                continue
            p = CP._poly(r.get("polygon"))
            if p is None or p.area > SHAFT_MAX_M2:
                continue
            word = shaft_word(r, texts_by_level.get(lid))
            if word is None or any(p.distance(Point(o["center"][:2])) <= 0.25 for o in doors):
                continue
            # every shaft, retyped or already one, passes the guard before it gets slab voids (review CS1-09)
            if RG.blocked("shaft", b, {"level_id": lid, "room": r["id"], "why": word}):
                continue
            by_level.setdefault(lid, []).append(r)
            if r.get("room_type") == "shaft":
                continue
            reason = (f"'{word}' names a shaft (a duct or riser through the storeys, never a room); read as "
                      f"'{r.get('label')}' ({r.get('room_type')})")
            r["adjusted_by_ai"] = {"by": "code", "rule": "shaft_word", "reason": reason,
                                   "changed": {"room_type": r.get("room_type"), "label": r.get("label")}}
            r["room_type"] = "shaft"
            out.append({"room": r["id"], "level_id": lid, "reason": reason})
    for s in b.get("slabs") or []:
        above, below = s.get("above_level_id"), s.get("below_level_id")
        if not above or not below or above not in by_level or below not in by_level:
            continue
        under = [CP._poly(r["polygon"]) for r in by_level[below]]
        for r in by_level[above]:
            p = CP._poly(r["polygon"])
            if p is None or not any(q is not None and q.intersection(p).area >= 0.5 * p.area for q in under):
                continue
            if any(o.get("room_id") == r["id"] for o in s.get("openings") or []):
                continue
            s.setdefault("openings", []).append(
                {"id": f"so_{above}_sh_{len(s['openings']) + 1:02d}", "kind": "void", "room_id": r["id"],
                 "furniture_id": None, "polygon": [[round(float(x), 4), round(float(y), 4)] for x, y in r["polygon"]],
                 "source": "derived", "reason": f"the shaft {r['id']} runs through {below} and {above} (inferred)",
                 "entity": None})
    return out


# --------------------------------------------------------------------------------------------------- 4. balconies
def swing_at(o: dict, wall: dict, drawn) -> Optional[dict]:
    """The door swing drawn at an opening (pure but for the drawing's query): an arc whose radius is ``SWING_RADIUS``
    of the opening's width (a leaf, or one of a pair of leaves), with its centre or one of its ends within
    ``SWING_REACH_M`` of one of its jambs (real09 draws the swing from its jamb), sweeping at least
    ``SWING_SWEEP_DEG`` (a quarter: a tick or a sill arc is far less); None without one or without the drawing."""
    if drawn is None or not o.get("center"):
        return None
    import math

    from shapely.geometry import Point as P
    a, u, _ = CP._axis(wall)
    width = float(o.get("width") or 0.0)
    c = o["center"][:2]
    jambs = [(c[0] + u[0] * k * width / 2.0, c[1] + u[1] * k * width / 2.0) for k in (-1, 1)]
    for arc in drawn.arcs(P(c).buffer(width / 2.0 + SWING_REACH_M + 0.05)):
        if not SWING_RADIUS[0] * width <= arc["radius"] <= SWING_RADIUS[1] * width:
            continue
        ends = list(arc.get("ends") or [])
        if len(ends) == 2:
            v1 = (ends[0][0] - arc["center"][0], ends[0][1] - arc["center"][1])
            v2 = (ends[1][0] - arc["center"][0], ends[1][1] - arc["center"][1])
            n1, n2 = math.hypot(*v1), math.hypot(*v2)
            if n1 > 1e-9 and n2 > 1e-9:
                sweep = math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))))
                if sweep < SWING_SWEEP_DEG:
                    continue
        if min(G.distance(q, j) for q in [arc["center"]] + ends for j in jambs) <= SWING_REACH_M:
            return arc
    return None


def _glazing_by_geometry(layer) -> bool:
    """22 Nov 2026 (S5): a layer whose name says nothing and whose geometry draws windows (``layer_names``)."""
    from wenart.ingest.generic import layer_names as LN

    return LN.geometry_role(layer) in ("window", "glass")


def plain_window_name(name) -> bool:
    """True when a block or layer name carries a plain window word and no door word (pure; 'Pencere - 160x20' yes,
    'pencere-kapi', 'glass door', 'cam' no)."""
    t = B.fold_ascii(str(name or "")).lower()
    return bool(PLAIN_WINDOW_RE.search(t)) and not DOOR_WORD_RE.search(t)


def window_evidence(o: dict, texts: list, plain: bool = False) -> Optional[str]:
    """The drawn evidence that an opening is a window (pure): a W/H size tag with a height under 1.8 m at it, an entity
    on a window layer, or a window block; None without one (review POD-01, MF2). ``plain``: the convention's reading of
    the names (``plain_window_name``: no glass word, no glazing geometry, a door word overrides)."""
    for e in o.get("evidence") or []:
        layer = B.fold_ascii(str(e.get("layer") or "")).lower()
        block = B.fold_ascii(str(e.get("block") or e.get("block_name") or "")).lower()
        if plain:
            if plain_window_name(layer):
                return f"its entity on the window layer '{e.get('layer')}'"
            if plain_window_name(block):
                return f"the window block '{e.get('block') or e.get('block_name')}'"
        else:
            if WINDOW_LAYER_RE.search(layer) or _glazing_by_geometry(e.get("layer")):
                return f"its entity on the window layer '{e.get('layer')}'"
            if WINDOW_LAYER_RE.search(block):
                return f"the window block '{e.get('block') or e.get('block_name')}'"
        m = _tag_cm(e.get("text"), window=True)
        if m and m[1] < 180:
            return f"its size tag '{e.get('text')}'"
    c = o.get("center")
    if c:
        reach = float(o.get("width") or 0.0) / 2.0 + 0.6
        for t in texts or []:
            m = _tag_cm(t.get("text"), window=True)
            if m and m[1] < 180 and G.distance((t["x"], t["y"]), c[:2]) <= reach:
                return f"the size tag '{t['text']}' at it"
    return None



# ------------------------------------------------------------------------- 4b. the drawing's balcony-door convention
CONV_RULE = "R27-CONV"
CONV_MIN_BALCONIES = 3          # a drawing needs this many deeper balconies (with an opening onto a habitable room)
CONV_SHARE = 0.80               # ... and this share of their openings (and of the element's own places) the same element
CONV_SILL_MAX_M = 0.30          # a drawn sill above this is a window's (a tag under 1.8 m high too: ``window_evidence``)
DOOR_HEIGHT_M = 2.10            # the default door height (a door-high size tag in reach gives the drawn one)


def _depth(poly) -> float:
    """The shorter side of the polygon's minimum rotated rectangle (a balcony's depth; pure)."""
    pts = list(poly.minimum_rotated_rectangle.exterior.coords)
    edges = sorted({round(G.distance(a, c), 3) for a, c in zip(pts[:-1], pts[1:])})
    return edges[0] if edges else 0.0


def _kind_name(name) -> str:
    """A block or layer name without its xref prefix (``xref_1+1_A1_PLAN$0$Pencere - 160x20`` -> ``Pencere - 160x20``:
    the same definition in each xref of one drawing is one element kind)."""
    from wenart.ingest.generic import layer_names as LN

    return str(LN.base_layer(str(name)) or "").rsplit("$", 1)[-1].strip()


def _says_window(block, layers) -> Optional[str]:
    """Why the drawn element's own names say it is a window (pure): its block name or one of its layers carries a
    plain window word and no door word (``plain_window_name``: glass, cam and glazing words and the glazing geometry roles
    do not refuse the kind, a door word overrides a window word); None when the names say nothing (a numbered block,
    layer ``0``) or say door."""
    if block and plain_window_name(block):
        return f"its block '{block}' is named a window"
    for ly in layers:
        if plain_window_name(ly):
            return f"its layer '{ly}' is a window layer"
    return None


def _base_id(x) -> str:
    """A stroke id as its entity (``LWPOLYLINE:2F:1`` -> ``LWPOLYLINE:2F``, ``HATCH:5C#0`` -> ``HATCH:5C``; an INSERT
    path stays)."""
    x = str(x).split("#")[0].strip()
    return x if x.startswith("INSERT") else ":".join(x.split(":")[:2])


def element_kind(o: dict, level, drawn) -> Optional[dict]:
    """The drawn element an opening was read from (the census pattern of ``window_census``: what the drawing itself
    draws there, no name list in code): the strokes of its evidence found in its box. ``block`` is their innermost
    INSERT name (xref prefix removed), else their layers and their number are the kind (``key``). ``says_window`` is
    the reason the element's own names say window (or None). None without the drawing's strokes or without a stroke
    of the opening's evidence (an unknown kind counts against a convention)."""
    from wenart.ingest import window_census as WC

    wall = level.walls.get(o.get("wall_id")) if level is not None else None
    if drawn is None or wall is None or not o.get("center"):
        return None
    ids = {x.strip() for e in o.get("evidence") or [] for x in re.split(r"[,+]", str(e.get("entity") or ""))
           if x.strip()}
    bases = {_base_id(x) for x in ids}
    if not ids:
        return None
    a, u, _ = CP._axis(wall)
    c = o["center"]
    t = (c[0] - a[0]) * u[0] + (c[1] - a[1]) * u[1]
    half = float(o.get("width") or 0.0) / 2.0 + WC.BOX_PAD_M
    hits = [h for h in drawn.strokes_in(WC.band(wall, t - half, t + half))
            if (h["id"] in ids or _base_id(h["id"]) in bases) and h["extent"] <= WC.MAX_STROKE_M]
    if not hits:
        return None
    blocks = [_kind_name(WC._names(h["block"])[-1]) for h in hits if WC._names(h["block"])]
    raw_layers = sorted({str(h["layer"]) for h in hits if h.get("layer")})
    layers = sorted({_kind_name(x) for x in raw_layers})
    block = max(set(blocks), key=blocks.count) if blocks else None
    key = f"block:{block}" if block else f"layers:{'+'.join(layers)}/{len(hits)}"
    return {"key": key, "block": block, "layers": layers, "strokes": len(hits),
            "says_window": _says_window(block, raw_layers)}


def _excl_key(k: dict) -> str:
    """The key of an element kind for the exclusivity share: its block, else its layers (no stroke count)."""
    return f"block:{k['block']}" if k.get("block") else f"layers:{'+'.join(k['layers'])}"


def _scope(s: dict) -> tuple:
    """The drawing a space was read from: ``(file, region)`` of its first evidence entry that names a file."""
    for e in s.get("evidence") or []:
        if e.get("file"):
            return str(e["file"]), e.get("region_id")
    return "", None


def _opening_refusal(o: dict, texts: list) -> Optional[str]:
    """Why an opening of the convention's element stays a window all the same (pure): a window layer or block in its own
    evidence or a size tag under 1.8 m high (``window_evidence``), or a drawn sill above ``CONV_SILL_MAX_M``."""
    ev = window_evidence(o, texts, plain=True)
    if ev:
        return f"{o['id']} is a window ({ev})"
    sill = o.get("sill_height")
    if sill is not None and "sill_height" not in (o.get("assumed") or []) and float(sill) > CONV_SILL_MAX_M:
        return f"{o['id']} has a drawn sill of {float(sill):.2f} m"
    return None


def _scope_record(file: str, region, group: list, held: bool, why: str, **more) -> dict:
    rec = {"id": "conv_" + re.sub(r"[^A-Za-z0-9]+", "_", file).strip("_") + (f"_{region}" if region else ""),
           "rule": CONV_RULE, "drawing": file, "region": region, "balconies": [g["space"]["id"] for g in group],
           "held": held, "reason": why, "decided_by": "rule"}
    rec.update(more)
    return rec


def _judge(file: str, region, group: list, level_of, drawn_by_level: dict) -> dict:
    """The convention of one drawing scope (``group``: its deeper balconies on reliable levels, each ``{space, lid,
    doored, cands}``): the record, ``held`` or not with the reason; a held one names the element, its ``share`` of the
    openings onto the balconies, the number of openings and its ``exclusive`` share (of its own places, the balconies)."""
    n = len(group)
    doored = [g for g in group if g["doored"]]
    if doored:
        return _scope_record(file, region, group, False,
                             f"{len(doored)} of {n} deeper balconies have a drawn door or a doorless gap onto them "
                             f"({', '.join(g['space']['id'] for g in doored[:4])}): a mixed drawing, the rule of "
                             f"12 Nov 2026 stays (a door's swing is required)")
    with_open = [g for g in group if g["cands"]]
    if len(with_open) < CONV_MIN_BALCONIES:
        return _scope_record(file, region, group, False,
                             f"only {len(with_open)} of {n} deeper balconies have an opening onto a habitable room "
                             f"(at least {CONV_MIN_BALCONIES} are needed to learn a convention)")
    kinds = {o["id"]: element_kind(o, level_of(g["lid"]), drawn_by_level.get(g["lid"]))
             for g in with_open for o, _room in g["cands"]}
    total = len(kinds)
    count = collections.Counter(k["key"] for k in kinds.values() if k)
    if not count:
        return _scope_record(file, region, group, False,
                             f"the drawn element of the {total} opening(s) onto the balconies cannot be found in the "
                             f"drawing's strokes (no strokes, or none of their evidence)")
    key, k_n = count.most_common(1)[0]
    share = k_n / total
    kind = next(k for k in kinds.values() if k and k["key"] == key)
    if share < CONV_SHARE:
        return _scope_record(file, region, group, False,
                             f"the most common element ({key}) is {k_n} of {total} openings ({share:.0%}), under "
                             f"{CONV_SHARE:.0%}: the drawing has no one balcony-door element", share=round(share, 3))
    if kind["says_window"]:
        return _scope_record(file, region, group, False,
                             f"the element {key} of {k_n} of {total} openings ({share:.0%}) is the drawing's own "
                             f"window: {kind['says_window']}", share=round(share, 3), element=key)
    # it is the drawing's balcony door, not its window, only when it stands at the balconies and (nearly) nowhere else
    # (review B1: the exclusivity key leaves the stroke count out, so a facade window of the same unblocked element with
    # one more or fewer stroke is still "elsewhere"; an opening whose element cannot be found but whose evidence lies on
    # the element's own layers counts as elsewhere too: an unknown opening never argues for the convention)
    ekey = _excl_key(kind)
    at_balcony = {oid for oid, k in kinds.items() if k and _excl_key(k) == ekey}
    elsewhere = []
    for lid in sorted({g["lid"] for g in with_open}):
        lvl = level_of(lid)
        for o in lvl.openings:
            if o["id"] in kinds or o.get("virtual") or not o.get("center") or o.get("wall_id") not in lvl.walls or \
                    o.get("type") not in ("window", "opening", "door"):
                continue
            k = element_kind(o, lvl, drawn_by_level.get(lid))
            if k is None:
                own = {_kind_name(e.get("layer")) for e in o.get("evidence") or [] if e.get("layer")}
                if own & set(kind["layers"]):
                    elsewhere.append(o["id"])
            elif _excl_key(k) == ekey:
                elsewhere.append(o["id"])
    excl = len(at_balcony) / (len(at_balcony) + len(elsewhere))
    if excl < CONV_SHARE:
        return _scope_record(file, region, group, False,
                             f"the element {key} also stands in {len(elsewhere)} other opening(s) of these storeys "
                             f"({', '.join(elsewhere[:4])}): only {excl:.0%} of its places are these balconies, it is "
                             f"the drawing's window, not a balcony door", share=round(share, 3), element=key,
                             exclusive=round(excl, 3))
    return _scope_record(file, region, group, True,
                         f"the drawing's {n} deeper balconies have no drawn door, {k_n} of {total} openings onto them "
                         f"({share:.0%}) are the one element {key} and it stands nowhere else ({excl:.0%} of its "
                         f"places are these balconies): that element is how this drawing draws a balcony door",
                         share=round(share, 3), element=key, block=kind["block"], layers=kind["layers"],
                         count=k_n, openings=total, exclusive=round(excl, 3), kind_key=key)


def conventions(spaces: list, onto: set, levels: dict, level_of, drawn_by_level: Optional[dict]) -> tuple:
    """The balcony-door conventions of the drawings (rule R27-CONV, the module docstring): ``(by_space, records)``.
    ``by_space[space id]`` is the held convention's record of a balcony it covers; ``records`` has every scope judged
    (held or not: nothing silent). A scope is a file; where the file does not hold, each of its regions is judged alone
    (a sheet that pastes the plans of two drafters). Pure but for ``level_of`` (a cached ``completion.Level``)."""
    from wenart.ingest import core_rules as CR

    drawn_by_level = drawn_by_level or {}
    scopes: dict = {}
    for s in spaces:
        lid = s.get("level_id")
        p = CP._poly(s.get("polygon"))
        if p is None or not lid or lid not in levels or _depth(p) <= SERVICE_DEPTH_M:
            continue
        lv = levels[lid]
        base = levels.get(lv.get("typical_of")) if lv.get("typical_of") else None
        if (base or lv).get("reading_confidence") == "low":
            continue
        level = level_of(lid)
        inside = p.buffer(1e-6)
        doored, cands = s["id"] in onto, []        # an entrance onto it is a door too
        for o in level.openings:
            w = level.walls.get(o.get("wall_id"))
            if o.get("type") == "door" and o.get("center") and not o.get("virtual") and \
                    p.distance(Point(o["center"][:2])) <= (float(w.get("thickness") or 0.15) / 2.0 if w else 0.1) \
                    + DOOR_TOUCH_M:
                doored = True
                break
        if not doored:
            for o in level.openings:
                if o.get("virtual") or o.get("type") not in ("window", "opening") or o.get("wall_id") not in level.walls:
                    continue
                sides = CR._sides(level, o)
                ins = [k for k, x in enumerate(sides) if inside.contains(Point(x[2]))]
                room = sides[1 - ins[0]][1] if len(ins) == 1 else None
                if room is not None and room.get("room_type") in HABITABLE:
                    doored = doored or o.get("type") == "opening"      # a doorless gap onto it is its door (rule 4)
                    cands.append((o, room))
        scopes.setdefault(_scope(s), []).append({"space": s, "lid": lid, "doored": doored, "cands": cands})
    by_file: dict = {}
    for (file, region), group in scopes.items():
        by_file.setdefault(file, {}).setdefault(region, []).extend(group)
    by_space, records = {}, []
    for file, regions in sorted(by_file.items()):
        group = [g for grp in regions.values() for g in grp]
        if len(group) < CONV_MIN_BALCONIES or not any(g["cands"] for g in group):
            continue                     # too few, or nothing opens onto any: an opening_missing cause, not this rule
        rec = _judge(file, None, group, level_of, drawn_by_level)
        records.append(rec)
        judged = [(rec, group)]
        if not rec["held"] and len([r for r in regions if r is not None]) > 1:
            judged = []
            for region, grp in sorted(regions.items(), key=lambda kv: str(kv[0])):
                if len(grp) >= CONV_MIN_BALCONIES and any(g["cands"] for g in grp):
                    r2 = _judge(file, region, grp, level_of, drawn_by_level)
                    records.append(r2)
                    judged.append((r2, grp))
        for r, grp in judged:
            if r["held"]:
                by_space.update({g["space"]["id"]: r for g in grp})
    return by_space, records


def _convention_door(b: dict, s: dict, o: dict, room: dict, cv: dict, texts: list) -> dict:
    """A window of the drawing's balcony-door element becomes the balcony's glazed door (in place; rule R27-CONV): the
    drawn width stays, the sill is 0 (a door's), the height comes from a door-high size tag in reach, else the type's
    default (``DOOR_HEIGHT_M``, listed in ``assumed``). ``adjusted_by_ai`` and the evidence carry the convention (the
    drawing, the element, its count and share), ``decided_by: rule``, the margin is the share. The space's door list
    and reason say it. Returns the record."""
    tag = door_tag(o, texts)
    m = _tag_cm(tag, door=True) if tag else None
    height = round(m[1] / 100.0, 3) if m else max(float(o.get("height") or 0.0), DOOR_HEIGHT_M)
    assumed = [x for x in (o.get("assumed") or []) if x not in ("height", "sill_height")]
    assumed += ([] if m else ["height"]) + ["sill_height"]
    share = float(cv["share"])
    reason = (f"the balcony {s['id']} has no door, and the drawing {cv['drawing']} draws every balcony opening as the "
              f"element {cv['element']} ({cv['count']} of {cv['openings']} openings, {share:.0%}; it stands nowhere "
              f"else): the {o.get('type')} {o['id']} of {room['id']} '{room.get('label')}' onto it is its balcony door "
              f"({CONV_RULE}, adjusted_by_ai)")
    ev0 = (o.get("evidence") or [{}])[0]
    o.update(drawn_type=o.get("type"), type="door", sill_height=None, height=height,
             operation="double" if float(o.get("width") or 0) >= 1.2 else "swing",
             operation_source="size_tag" if m else "assumed", assumed=assumed,
             adjusted_by_ai={"by": "code", "rule": CONV_RULE, "reason": reason, "decided_by": "rule",
                             "margin": round(share, 3), "convention": cv["id"]},
             inference={"rule": CONV_RULE, "decided_by": "rule", "margin": round(share, 3), "convention": cv["id"],
                        "drawing": cv["drawing"], "element": cv["element"], "count": cv["count"],
                        "openings": cv["openings"], "exclusive": cv["exclusive"], "balconies": list(cv["balconies"]),
                        "reason": reason})
    o.setdefault("evidence", []).append(
        {"file": ev0.get("file") or cv["drawing"], "method": "inferred", "confidence": round(share, 3),
         "rule": "balcony_door_convention", "rule_id": CONV_RULE, "decided_by": "rule", "margin": round(share, 3),
         "text": reason, "region_id": ev0.get("region_id")})
    if o["id"] not in (s.get("doors") or []):
        s.setdefault("doors", []).append(o["id"])
    if isinstance(s.get("reason"), str) and "no door opens onto it" in s["reason"]:
        s["reason"] = s["reason"].replace("no door opens onto it", f"door {o['id']} opens onto it (the drawing's "
                                                                  f"balcony-door convention {CONV_RULE}, adjusted_by_ai)")
    return {"space": s["id"], "opening": o["id"], "how": f"{o['drawn_type']} to door (convention)", "reason": reason,
            "convention": cv["id"]}


def balcony_doors(b: dict, next_id, drawn_by_level: Optional[dict] = None,
                  texts_by_level: Optional[dict] = None) -> list:
    """Rule 4 (the module docstring); returns the records ``[{space, opening, how, reason}]``."""
    from wenart.ingest import core_rules as CR

    out = []
    levels = {lv["id"]: lv for lv in b.get("levels") or []}
    spaces = [s for s in (b.get("site") or {}).get("outdoor_spaces") or [] if str(s.get("kind")) == "balcony"]
    onto = {e.get("onto") for e in (b.get("site") or {}).get("entrances") or [] if e.get("onto")}
    # 6 Dec 2026 (round B1): the drawing's own balcony-door convention, learned before any balcony is judged
    conv, conv_cache = {}, {}
    if spaces:
        def level_of(lid):
            if lid not in conv_cache:
                conv_cache[lid] = CP.Level(b, lid)
            return conv_cache[lid]

        conv, conv_records = conventions(spaces, onto, levels, level_of, drawn_by_level)
        for r in conv_records:
            why = RG.blocked("balcony_door_convention", b, {"level_id": None, "drawing": r["drawing"],
                                                              "convention": r["id"]}) if r["held"] else None
            if why:
                r.update(held=False, blocked=why, reason=f"not applied ({why}): " + r["reason"])
                conv = {k: v for k, v in conv.items() if v is not r}
        if conv_records:
            b.setdefault("level_inference", {})["balcony_conventions"] = conv_records
            for r in conv_records:
                out.append({"space": None, "opening": None, "how": "convention " + ("held" if r["held"] else "not held"),
                            "reason": f"balcony-door convention of {r['drawing']}"
                                      + (f" (region {r['region']})" if r.get("region") else "") + f": {r['reason']}",
                            "convention": r["id"]})
    for s in spaces:
        lid = s.get("level_id")
        p = CP._poly(s.get("polygon"))
        if p is None or not lid or s["id"] in onto:
            continue
        level = CP.Level(b, lid)
        inside = p.buffer(1e-6)
        # a door on the balcony's edge, whatever room is behind it (one the reading lost, a WC, a hall, none)
        touching = []
        for o in level.openings:
            w = level.walls.get(o.get("wall_id"))
            if o.get("type") == "door" and o.get("center") and not o.get("virtual") and \
                    p.distance(Point(o["center"][:2])) <= (float(w.get("thickness") or 0.15) / 2.0 if w else 0.1) \
                    + DOOR_TOUCH_M:
                touching.append(o)
        if touching:
            continue
        if RG.switched_off("balcony_door", b):
            RG.blocked("balcony_door", b, {"level_id": lid, "space": s["id"]})
            continue
        # the openings between this balcony and a habitable room, on any face
        cands = []
        for o in level.openings:
            if o.get("virtual") or o.get("type") not in ("window", "opening") or o.get("wall_id") not in level.walls:
                continue
            sides = CR._sides(level, o)
            ins = [k for k, x in enumerate(sides) if inside.contains(Point(x[2]))]
            if len(ins) != 1:
                continue
            room = sides[1 - ins[0]][1]
            if room is not None and room.get("room_type") in HABITABLE:
                cands.append((o, room))
        mrr = p.minimum_rotated_rectangle
        edges = sorted({round(G.distance(a, c), 3) for a, c in zip(list(mrr.exterior.coords)[:-1],
                                                                    list(mrr.exterior.coords)[1:])})
        depth = edges[0] if edges else 0.0
        if depth <= SERVICE_DEPTH_M:
            # a service balcony (an AC ledge) reached through its window keeps the window: no door (audit real03-14)
            out.append({"space": s["id"], "opening": None, "how": "service balcony",
                        "reason": f"the balcony {s['id']} is {depth:.2f} m deep: a service balcony, its window stays "
                                  f"(a guard on upper floors, no door)"})
            continue
        lv = levels.get(lid) or {}
        base = levels.get(lv.get("typical_of")) if lv.get("typical_of") else None
        if (base or lv).get("reading_confidence") == "low":
            out.append({"space": s["id"], "opening": None, "how": "review",
                        "reason": f"the balcony {s['id']} has no door, but {lid} is read with low confidence: nothing "
                                  f"is changed (review)"})
            continue
        drawn = (drawn_by_level or {}).get(lid)
        texts = (texts_by_level or {}).get(lid) or []
        cv = conv.get(s["id"])
        if cv is not None:                    # 6 Dec 2026 (round B1): the drawing's balcony-door convention
            todo, kept = [], []
            for o, room in sorted(cands, key=lambda c: -float(c[0].get("width") or 0)):
                k = element_kind(o, level, drawn)
                if not k or k["key"] != cv["kind_key"]:
                    continue                  # another element: the rule of 12 Nov 2026 (below) judges it
                why = _opening_refusal(o, texts)
                (kept if why else todo).append((o, room, why))
            made = []
            for o, room, _ in todo:
                if RG.blocked("balcony_door", b, {"level_id": lid, "space": s["id"], "opening": o["id"]}) or \
                        RG.blocked("balcony_door_convention", b, {"level_id": lid, "space": s["id"],
                                                                  "opening": o["id"]}):
                    continue
                made.append(_convention_door(b, s, o, room, cv, texts))
            out += made
            if todo and not made:
                continue                      # every one stopped by a guard (logged in level_inference.guarded)
            if made:
                if kept:
                    out.append({"space": s["id"], "opening": None, "how": "review",
                                "reason": f"the balcony {s['id']}: " + "; ".join(why for _o, _r, why in kept)
                                          + ": kept as windows (review)"})
                continue
            if kept:
                out.append({"space": s["id"], "opening": None, "how": "review",
                            "reason": f"the balcony {s['id']} has no door and the drawing's balcony-door element "
                                      f"({cv['element']}) is at it, but " + "; ".join(why for _o, _r, why in kept)
                                      + ": the window stays, nothing is changed (review)"})
                continue
        choice, notes = None, []
        for o, room in sorted(cands, key=lambda c: -float(c[0].get("width") or 0)):
            ev = window_evidence(o, texts) if o.get("type") == "window" else None
            if ev:
                notes.append(f"{o['id']} is a window ({ev})")
                continue
            if o.get("type") == "opening":
                choice = (o, room, None)
                break
            swing = swing_at(o, level.walls[o["wall_id"]], drawn)
            if swing is not None:
                choice = (o, room, swing)
                break
            notes.append(f"{o['id']} has no door's swing drawn")
        if choice is None:
            out.append({"space": s["id"], "opening": None, "how": "review",
                        "reason": f"the balcony {s['id']} has no door: "
                                  + ("; ".join(notes) if notes else "no opening joins it to a room")
                                  + ": nothing is changed, a door is never cut through a drawn wall nor a drawn "
                                    "window made a door (review)"})
            continue
        o, room, swing = choice
        if RG.blocked("balcony_door", b, {"level_id": lid, "space": s["id"], "opening": o["id"]}):
            continue
        what = (f"has a door's swing drawn at its jamb ({swing['id']}, {swing['radius']:.2f} m)" if swing else
                "is a doorless gap")
        reason = (f"the balcony {s['id']} has no door: the {o.get('type')} {o['id']} of {room['id']} "
                  f"'{room.get('label')}' onto it {what}: it is the balcony door (adjusted_by_ai)")
        o.update(drawn_type=o.get("type"), type="door", sill_height=None, height=max(float(o.get("height") or 0), 2.1),
                 operation="double" if float(o.get("width") or 0) >= 1.2 else "swing", operation_source="assumed",
                 adjusted_by_ai={"by": "code", "rule": "balcony_door", "reason": reason})
        out.append({"space": s["id"], "opening": o["id"], "how": f"{o['drawn_type']} to door", "reason": reason})
    return out



GLAZING_ROLES = ("window", "glass", "sill")
GAP_LAYER_SHARE = 0.5           # S3: this share of the strokes drawn in a door's gap on a window layer: it lies on it
NOTHING_ASK = ("Is this an exterior door onto a balcony, a terrace or a roof the drawing does not show, or a window? "
               "Nothing is drawn outside it to step onto.")


def _gap_strokes(o: dict, wall: dict, drawn) -> list:
    """The drawn straight pieces inside an opening's gap (between its jambs, within its wall's band)."""
    from shapely.geometry import Polygon

    a, u, _ = CP._axis(wall)
    n = (-u[1], u[0])
    c = o["center"][:2]
    hw, ht = float(o.get("width") or 0.0) / 2.0 - 0.02, float(wall.get("thickness") or 0.2) / 2.0 + 0.02
    if hw <= 0:
        return []
    pts = [(c[0] + u[0] * s + n[0] * t, c[1] + u[1] * s + n[1] * t) for s, t in ((-hw, -ht), (hw, -ht), (hw, ht),
                                                                                  (-hw, ht))]
    return drawn.segments(Polygon(pts)) if drawn is not None else []


NARROW_DOOR_M = 0.60            # 23 Nov 2026 (UL371): no door is narrower (a shaft hatch or a WC door drawn narrower
                                # carries its swing, its door block or its door-high tag)
NARROW_ROLES = (("structure", "a column"), ("wall", "wall material"), ("plaster", "wall material"),
                ("hatch", "a hatched solid"))


def door_tag(o: dict, texts: list) -> Optional[str]:
    """A door-high W/H size tag (``DOOR_TAG_H_CM``) on the opening or beside it (its width / 2 + 0.6 m), or None
    (pure)."""
    for e in o.get("evidence") or []:
        m = _tag_cm(e.get("text"), door=True)
        if m and m[1] >= DOOR_TAG_H_CM:
            return str(e.get("text"))
    c = o.get("center")
    if c:
        reach = float(o.get("width") or 0.0) / 2.0 + 0.6
        for t in texts or []:
            m = _tag_cm(t.get("text"), door=True)
            if m and m[1] >= DOOR_TAG_H_CM and "x" in t and G.distance((t["x"], t["y"]), c[:2]) <= reach:
                return str(t["text"])
    return None


def narrow_gap_content(o: dict, wall: dict, drawn, walls: list) -> str:
    """What the drawing holds in a narrow door's gap (23 Nov 2026, UL371; pure but for the drawing's query): the
    reading's other walls across it (wall material read as a wall piece), the strokes in its band by their layers'
    roles (a column, wall material, a hatched solid), else 'nothing a door needs'."""
    from shapely.geometry import LineString, Polygon

    from wenart.ingest.generic import layer_names as LN

    a, u, _ = CP._axis(wall)
    n = (-u[1], u[0])
    c = o["center"][:2]
    hw, ht = float(o.get("width") or 0.0) / 2.0, float(wall.get("thickness") or 0.2) / 2.0
    band = Polygon([(c[0] + u[0] * s + n[0] * t, c[1] + u[1] * s + n[1] * t)
                    for s, t in ((-hw, -ht), (hw, -ht), (hw, ht), (-hw, ht))])
    parts = []
    pieces = []
    for x in walls:
        if x is wall or x.get("id") == wall.get("id") or x.get("start") == x.get("end"):
            continue
        solid = LineString([x["start"][:2], x["end"][:2]]).buffer(float(x.get("thickness") or 0.1) / 2.0, cap_style=2)
        if band.area > 0 and solid.intersection(band).area >= 0.5 * band.area:
            pieces.append(x["id"])
    if pieces:
        parts.append(f"wall material read as {', '.join(pieces[:3])}")
    seen = {}
    for s in _gap_strokes(o, wall, drawn):
        roles = LN.layer_roles(s.get("layer"))
        what = next((name for role, name in NARROW_ROLES if role in roles), None)
        if what:
            seen.setdefault(what, set()).add(str(s.get("layer")))
    parts += [f"{what} ({', '.join(sorted(layers)[:2])})" for what, layers in seen.items()]
    return "; ".join(parts) if parts else "nothing a door needs (no leaf, swing or tag)"


def _door_block(o: dict) -> Optional[str]:
    from wenart.ingest.generic import layer_names as LN

    for e in o.get("evidence") or []:
        for name in str(e.get("block") or e.get("block_name") or "").split("/"):
            if name and LN.layer_role(name) == "door":
                return name
    return None


def doors_onto_nothing(b: dict, drawn_by_level: Optional[dict] = None, texts_by_level: Optional[dict] = None) -> list:
    """Rule 5 (22 Nov 2026, S3; the user's C0089 "there is no doors to outside", RC17 ``door_into_air``): a door in an
    outer wall of a storey above the ground with nothing outside to step onto (``reading_check.structure.doors_into_air``:
    no balcony, terrace or open-air room of its storey, not the roof of the storey right under it), drawn without a
    swing arc (``swing_at``) or a door block (its leaves as lines only), is a window when it lies on a window layer
    (``GAP_LAYER_SHARE`` of the strokes in its gap on a window, glass or sill layer) or carries a window's evidence
    (``window_evidence``: a W/H tag under 1.8 m, a window layer or block); otherwise it stays a door and becomes a
    question for the user (``needs_review`` kind ``door_onto_nothing``), never silently built as a door into the air.
    A door with a drawn swing or door block is left as drawn (RC17 still names it). 23 Nov 2026 (UL371): one narrower
    than any door (``NARROW_DOOR_M``) with no window evidence and no door-high tag (``door_tag``) is no door: closed,
    the wall runs on (rule ``narrow_door``). Returns the records."""
    from wenart.ingest.generic import layer_names as LN
    from wenart.reading_check import structure as STR

    out = []
    levels = {lv["id"]: lv for lv in b.get("levels") or []}
    walls = {w["id"]: w for w in b.get("walls") or [] if w.get("id")}
    ops = {o["id"]: o for o in b.get("openings") or [] if o.get("id")}
    for f in STR.doors_into_air(b):
        lid = f.get("level_id")
        o = ops.get((f.get("element_ids") or [None])[0])
        if o is None or o.get("type") != "door" or o.get("virtual"):
            continue
        w = walls.get(o.get("wall_id"))
        lv = levels.get(lid) or {}
        base = levels.get(lv.get("typical_of")) if lv.get("typical_of") else None
        if w is None or (base or lv).get("reading_confidence") == "low":
            continue
        drawn = (drawn_by_level or {}).get(lid)
        texts = (texts_by_level or {}).get(lid) or []
        if drawn is None:
            continue
        swing = swing_at(o, w, drawn)
        block = _door_block(o)
        if swing is not None or block:
            continue
        segs = _gap_strokes(o, w, drawn)
        glazing = [s for s in segs if LN.layer_roles(s.get("layer")) & set(GLAZING_ROLES)]
        why = None
        if segs and len(glazing) >= GAP_LAYER_SHARE * len(segs):
            why = (f"{len(glazing)} of the {len(segs)} strokes in its gap lie on a window layer "
                   f"({', '.join(sorted({str(s.get('layer')) for s in glazing})[:3])})")
        else:
            why = window_evidence(o, texts)
        if why and RG.blocked("door_onto_nothing", b, {"level_id": lid, "opening": o["id"]}):
            continue
        width = float(o.get("width") or 0.0)
        if not why and width < NARROW_DOOR_M and not door_tag(o, texts) \
                and not RG.blocked("narrow_door", b, {"level_id": lid, "opening": o["id"]}):
            # 23 Nov 2026 (UL371, the user's C0097 on real15 L1 d_L1_011, "Wall or column"): narrower than any door,
            # no swing, door block or door-high tag, nothing outside to step onto: no door; what the drawing holds
            # there is read (a column, wall material), and the wall runs on
            held = narrow_gap_content(o, w, drawn, [x for x in walls.values() if x.get("level_id") == lid])
            reason = (f"the door {o['id']} ({width:.2f} m) in an outer wall of {lid} is narrower than any door "
                      f"({NARROW_DOOR_M:.2f} m), has no swing, door block or door-high tag and nothing outside to step "
                      f"onto: no door; the drawing holds {held} there: the wall {w['id']} runs on (UL371)")
            b["openings"] = [x for x in b.get("openings") or [] if x is not o]
            b.setdefault("openings_merged", []).append(dict(o, merged_into=None, closed=True, corrected_by_ai={
                "by": "code", "rule": "narrow_door", "reason": reason}))
            out.append({"opening": o["id"], "level_id": lid, "how": "closed", "reason": reason})
            continue
        if why:
            reason = (f"the door {o['id']} ({float(o.get('width') or 0):.2f} m) in an outer wall of {lid} has nothing "
                      f"outside to step onto and no swing or door block drawn; {why}: it is a window (adjusted_by_ai)")
            high = float(o.get("height") or 0.0) >= 1.9           # a door-high glazing: a French window, sill 0
            o.update(drawn_type="door", type="window", adjusted_by_ai={"by": "code", "rule": "door_onto_nothing",
                                                                     "reason": reason},
                     sill_height=0.0 if high else (o.get("sill_height") or 0.9),
                     height=float(o.get("height") or 0.0) if high else min(float(o.get("height") or 1.4), 1.5))
            out.append({"opening": o["id"], "level_id": lid, "how": "door to window", "reason": reason})
            continue
        reason = (f"the door {o['id']} ({float(o.get('width') or 0):.2f} m) in an outer wall of {lid} has nothing "
                  f"outside to step onto, no swing or door block, and nothing says window: kept as drawn, asked")
        b.setdefault("needs_review", []).append({"id": f"door_onto_nothing:{o['id']}", "kind": "door_onto_nothing",
                                                 "reason": reason, "ask": NOTHING_ASK, "crop": None, "room_id": None,
                                                 "level_id": lid, "element_ids": [o["id"]], "place": f.get("place")})
        out.append({"opening": o["id"], "level_id": lid, "how": "question", "reason": reason})
    return out


FIRE_STAIR_RE = re.compile(r"(?<![a-z])(?:yangin|kacis|fire|escape|evacuation|notausgang|nottreppe|"
                           r"sicherheitstreppe|secours|incendio|emergencia)")
STAIR_LABEL_RE = re.compile(r"(?<![a-z])(?:merdiven\w*|stair\w*|treppe\w*|escalier\w*|escalera\w*|scala)(?![a-z])")
ENCLOSURE_REACH_M = 0.35       # S4: an opening this near a stair room's outline (plus half its wall) is in its enclosure
STACK_ACROSS_M = 0.6           # ... and a doorless gap this far across from a door of the enclosure, in its span, ...
DOOR_TAG_H_CM = 200            # ... is the door read again; a size tag this high names a door


def _is_stair_room(r: dict) -> bool:
    return str(r.get("room_type") or "") == "stair" or bool(STAIR_LABEL_RE.search(_fold(r.get("label"))))


def fire_stairs(b: dict, texts_by_level: Optional[dict] = None) -> list:
    """Rule 6 (22 Nov 2026, S4; the user's C0035 "There should have been fire escape ladders here, and a door to reach
    there via Hall halls the common use area", C0040, UL307, UL316): a fire stair (a stair room labelled with a fire
    word, ``FIRE_STAIR_RE``: YANGIN MERDİVENİ, KAÇIŞ, fire escape ...; or, on a storey with two or more stair rooms,
    each of them: the second stair of a core) is a closed enclosure: its only openings are doors. A doorless gap in its
    enclosure (``ENCLOSURE_REACH_M``) whose centre lies in the span of a door of the enclosure on a stacked wall run
    (``STACK_ACROSS_M``) is that door read again (merged into it, ``openings_merged``); one with a door-high size tag
    beside it is its door; an empty one (nothing drawn in it) becomes wall, except the stair's only way to a hall or
    corridor, which becomes its entrance door (inferred). A gap with drawn content stays (listed). Every typical storey
    gets the rule on its own openings. Returns the records."""
    out = []
    ops = b.get("openings") or []
    merged = b.setdefault("openings_merged", [])
    walls = {w["id"]: w for w in b.get("walls") or [] if w.get("id")}
    by_level: dict = {}
    for r in b.get("rooms") or []:
        if _is_stair_room(r) and len(r.get("polygon") or []) >= 3:
            by_level.setdefault(r.get("level_id"), []).append(r)
    for lid, stairs in sorted(by_level.items(), key=lambda kv: str(kv[0])):
        texts = (texts_by_level or {}).get(lid) or []
        rooms = [r for r in b.get("rooms") or [] if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3]
        # the second stair of a core: two stair rooms on a storey of a building of flats (a common area on it)
        core = len(stairs) >= 2 and any(CA.is_common_room(r) for r in rooms)
        fire = [r for r in stairs if FIRE_STAIR_RE.search(_fold(r.get("label")))] or (stairs if core else [])
        for f in fire:
            poly = CP._poly(f.get("polygon"))
            if poly is None:
                continue

            def near(o):
                w = walls.get(o.get("wall_id")) or {}
                return poly.exterior.distance(Point(o["center"][:2])) <= ENCLOSURE_REACH_M + \
                    float(w.get("thickness") or 0.2) / 2.0
            mine = [o for o in ops if o.get("level_id") == lid and o.get("center") and not o.get("virtual") and near(o)]
            doors = [o for o in mine if o.get("type") == "door"]
            # the doorless gaps of the enclosure, and those of the stacked wall runs at one of its doors (the far leaf of
            # a thick wall stack lies beyond the enclosure's reach: real10's 140/230 door, C0035)
            cands = [o for o in mine if o.get("type") == "opening"] + [
                o for o in ops if o.get("level_id") == lid and o.get("type") == "opening" and o.get("center")
                and not o.get("virtual") and o not in mine
                and any(G.distance(o["center"][:2], d["center"][:2]) <= STACK_ACROSS_M for d in doors)]
            for g in cands:
                if RG.blocked("fire_stair_closed", b, {"level_id": lid, "opening": g["id"], "stair_room": f["id"]}):
                    continue
                gw = walls.get(g.get("wall_id"))
                host = None
                for d in doors:
                    dw = walls.get(d.get("wall_id"))
                    if gw is None or dw is None:
                        continue
                    _a, u, _l = CP._axis(dw)
                    v = (g["center"][0] - d["center"][0], g["center"][1] - d["center"][1])
                    along, across = abs(v[0] * u[0] + v[1] * u[1]), abs(-v[0] * u[1] + v[1] * u[0])
                    _a2, u2, _l2 = CP._axis(gw)
                    if abs(u[0] * u2[0] + u[1] * u2[1]) >= 0.98 and along <= float(d.get("width") or 0) / 2.0 \
                            and across <= STACK_ACROSS_M:
                        host = d
                        break
                label = f"{f['id']} '{f.get('label')}'"
                if host is not None:
                    reason = (f"the doorless gap {g['id']} lies in the span of the door {host['id']} of the fire stair "
                              f"{label} on a stacked wall run: the same door read again, merged into it")
                    ops.remove(g)
                    merged.append(dict(g, merged_into=host["id"], corrected_by_ai={"by": "code", "rule": "fire_stair_closed",
                                                                                    "reason": reason}))
                    host.setdefault("evidence", []).append({"file": "building.json", "method": "derived",
                                                            "confidence": 0.8, "rule": "fire_stair_closed",
                                                            "note": f"{g['id']} merged into it (S4)"})
                    out.append({"opening": g["id"], "level_id": lid, "how": "merged into door", "reason": reason})
                    continue
                if g not in mine:
                    continue                            # a stacked run beyond the enclosure: merged or left
                tag = None
                for t in texts:
                    m = _tag_cm(t.get("text"), door=True)
                    if m and m[1] >= DOOR_TAG_H_CM and "x" in t and \
                            G.distance((t["x"], t["y"]), g["center"][:2]) <= float(g.get("width") or 0) / 2.0 + 0.6:
                        tag = t["text"]
                        break
                notes = " ".join(str(e.get("note") or "") for e in g.get("evidence") or [])
                empty = "gap content" not in notes and not any(e.get("layer") or e.get("text")
                                                               for e in g.get("evidence") or [])
                beyond = [r for r in rooms if r is not f and CP._poly(r.get("polygon")) is not None
                          and CP._poly(r.get("polygon")).distance(Point(g["center"][:2])) <= 0.6]
                to_hall = any(str(r.get("room_type") or "") in ("hall", "corridor") or CA.is_common_room(r)
                              for r in beyond)
                hall_door = any(any(str(r.get("room_type") or "") in ("hall", "corridor")
                                    and CP._poly(r.get("polygon")).distance(Point(d["center"][:2])) <= 0.6
                                    for r in rooms if r is not f) for d in doors)
                if tag or (empty and to_hall and not hall_door):
                    why = (f"the door-high size tag '{tag}' beside it" if tag else
                           "its only way to the shared hall: the entrance (inferred)")
                    reason = f"the doorless gap {g['id']} in the enclosure of the fire stair {label}: {why}: a door"
                    g.update(drawn_type="opening", type="door", height=max(float(g.get("height") or 0), 2.1),
                             adjusted_by_ai={"by": "code", "rule": "fire_stair_closed", "reason": reason})
                    doors.append(g)
                    out.append({"opening": g["id"], "level_id": lid, "how": "opening to door", "reason": reason})
                elif empty and beyond and not to_hall:            # to a flat's room only (never to the outside)
                    reason = (f"the empty gap {g['id']} (nothing drawn in it) in the enclosure of the fire stair "
                              f"{label}: a fire stair has no doorless opening, the wall is closed there")
                    ops.remove(g)
                    merged.append(dict(g, merged_into=None, closed=True, corrected_by_ai={
                        "by": "code", "rule": "fire_stair_closed", "reason": reason}))
                    out.append({"opening": g["id"], "level_id": lid, "how": "closed", "reason": reason})
                else:
                    out.append({"opening": g["id"], "level_id": lid, "how": "listed",
                                "reason": f"the gap {g['id']} in the enclosure of the fire stair {label} has drawn "
                                          f"content and no door: kept (review)"})
    return out


EMPTY_EXTERIOR_NOTE = "possible undrawn door or window (empty gap in an exterior wall)"   # = openings._opening's


def empty_gap_notes(b: dict) -> list:
    """Rule 7 (23 Nov 2026, UL372; the user's C0098 on real15 L0 o_L0_006, an open passage between the kitchen and the
    hall noted 'empty gap in an exterior wall'): the reader notes an empty gap (nothing drawn in it) as a possible
    undrawn door or window, unverified, when it touches the outer ring of the walls it has read so far
    (``openings._exterior_test``); there the outline is often still open (a facade the reader closes later, a gap not
    bridged), so rooms behind an open facade count as outside (the bench: 63 of 100 such notes on walls the final
    outline calls interior). Once the building's walls and flags are final, each empty gap's note follows the
    building's outline at the gap, the same definition as rule 1 (``Level.kind_at`` past both faces): a room one stands
    in on both sides (no balcony, light well or open air): an inner wall's gap (the note says so, the opening is no
    longer unverified for that); a room on one side and the open air on the other: the exterior note. Anything else
    keeps the reader's note. Returns the changes."""
    out = []
    walls = {w["id"]: w for w in b.get("walls") or [] if w.get("id")}
    levels: dict = {}
    for o in b.get("openings") or []:
        if o.get("type") != "opening" or o.get("virtual") or not o.get("center"):
            continue
        ev = next((e for e in o.get("evidence") or [] if isinstance(e, dict) and e.get("method") == "derived"
                   and str(e.get("entity") or "").startswith("gap:")), None)
        w = walls.get(o.get("wall_id"))
        if ev is None or w is None or (ev.get("note") and ev.get("note") != EMPTY_EXTERIOR_NOTE):
            continue                                       # an unclassified gap, a gap read by another rule
        lid = o.get("level_id")
        level = levels.get(lid) or levels.setdefault(lid, CP.Level(b, lid))
        a, u, length = CP._axis(w)
        if length < 1e-6:
            continue
        n = (-u[1], u[0])
        reach = float(w.get("thickness") or 0.15) / 2.0 + CP.PROBE_M
        c = o["center"][:2]
        kinds = [level.kind_at((c[0] + s * n[0] * reach, c[1] + s * n[1] * reach), "") for s in (1, -1)]
        noted = ev.get("note") == EMPTY_EXTERIOR_NOTE
        if noted and kinds == ["room", "room"]:
            rooms = [level.room_at((c[0] + s * n[0] * reach, c[1] + s * n[1] * reach)) for s in (1, -1)]
            ev["note"] = (f"empty gap in an inner wall: rooms on both sides ({rooms[0]['id']}, {rooms[1]['id']}) by "
                          f"the building's outline (read as an exterior wall's gap before the outline was final)")
            ev["exterior_note_was"] = EMPTY_EXTERIOR_NOTE
            if o.get("status") == "unverified":
                o["status"] = "verified"
            out.append({"opening": o["id"], "level_id": lid, "exterior": False, "reason": ev["note"]})
        elif not noted and "room" in kinds and any(k in ("outside", "balcony", "light_well") for k in kinds):
            ev["note"] = EMPTY_EXTERIOR_NOTE
            o["status"] = "unverified"
            out.append({"opening": o["id"], "level_id": lid, "exterior": True,
                        "reason": f"a room on one side, {[k for k in kinds if k != 'room'][0]} on the other"})
    return out


def apply(build, texts_by_level: dict, drawn_by_level: Optional[dict] = None) -> dict:
    """The seven rules (the module docstring); the record for ``level_inference.sense_rules``."""
    b = build.building
    rec = {"shafts": shafts(b, texts_by_level), "stairs": stairs_over_nothing(b, texts_by_level),
           "balconies": balcony_doors(b, build.ids.next, drawn_by_level, texts_by_level),
           # the staged per-stretch rule (exterior.apply, before the windows) replaces this one when switched on
           "exterior": [] if RG.active("exterior_spans", b) else exterior_flags(b)}
    rec["doors_onto_nothing"] = doors_onto_nothing(b, drawn_by_level, texts_by_level)
    rec["fire_stairs"] = fire_stairs(b, texts_by_level)
    rec["empty_gap_notes"] = empty_gap_notes(b)            # 23 Nov 2026 (UL372): after the flags and the closures
    for k, word in (("shafts", "shaft"), ("stairs", "stair"), ("balconies", "balcony"),
                    ("doors_onto_nothing", "door onto nothing"), ("fire_stairs", "fire stair")):
        for x in rec[k]:
            build.warn(f"{word}: {x['reason']}")
    if rec["empty_gap_notes"]:
        build.warn(f"empty gap notes: {len(rec['empty_gap_notes'])} empty gap(s) noted by the building's outline "
                   f"({sum(1 for x in rec['empty_gap_notes'] if not x['exterior'])} in an inner wall, "
                   f"{sum(1 for x in rec['empty_gap_notes'] if x['exterior'])} in an exterior wall)")
    if rec["exterior"]:
        build.warn(f"exterior flags: {len(rec['exterior'])} wall(s) set from the building outline "
                   f"({sum(1 for x in rec['exterior'] if not x['exterior'])} interior, "
                   f"{sum(1 for x in rec['exterior'] if x['exterior'])} exterior)")
    return rec


