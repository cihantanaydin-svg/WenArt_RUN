"""From ``sheets.json`` to the Milestone 10 blocks of ``building.json`` (docs/milestone10.md §1.1, §1.6a, §1.6b).

What: pure functions the pipeline calls in a multi-region project: ``level_fields`` (kind, variant, region,
elevation and ceiling from the section, floor to floor), ``variants_block`` (with ``rooms_changed`` and
``exterior_changed``), ``slabs_block`` (outline = the outer face of the outer walls, stair voids, thickness from the
section; a slab that differs for an alternative again as ``sl_<above>__<variant id>``), ``roof_block`` (type,
heights, outline, break line, ridge lines, profile, terrace openings; ``planes`` left empty for track E; 27 Oct
2026: a roof plan's eaves loop put on the top level's walls and checked, ``roof_outline_record``, recorded as
``roof_plan_outline`` and used as the outline when it passes),
``facade_block`` (drawn faces and one ``elevations`` entry per elevation with its ``plan_check``) and
``site_block`` (drawn ground levels per side, north, label records, plot / paving / grass / parking / trees from
the registered site plan).

Why: the sheets stage reads heights and exterior evidence once; the building JSON carries them with their evidence.
Only drawn looks are written (§1.6b row 12): every other look is resolved by the build and listed there.
"""
from __future__ import annotations

import math
import re
from typing import Callable, Optional

from shapely.geometry import LineString, Point, Polygon

from wenart import building as B
from wenart import geometry as G
from wenart import robust as RB
from wenart.sheets import exterior as EX
from wenart.drawn import keep_drawn

MATCH_M = 0.02                 # exterior_changed: walls and openings match within 2 cm
STAIR_MATCH_M = 0.10           # an alternative's stair at the base stair's position (within 0.1 m) keeps the slab
SIDE_ANGLE_DEG = 45.0          # plan_check: a wall faces a side when its outward normal is within 45 degrees
AREA_TARGET = {"paving": "paving", "garden": "grass", "parking": "parking"}
SURFACE_PREFIX = {"paving": "sp", "grass": "sg", "parking": "spk"}
DUPLICATE_M = 0.10             # site plan vs ground-floor plan: duplicates within 0.1 m merge


Shift = tuple[float, float]


def moved(points: Optional[list], shift: Shift) -> Optional[list]:
    """Sheets building metres -> the pipeline's frame: minus ``shift`` (how far the reference's outer wall faces lie
    from the sheets outline corner, ``ProjectBuild.frame_shift``)."""
    if not points or not (shift[0] or shift[1]):
        return points
    return [[round(p[0] - shift[0], 4) + 0.0, round(p[1] - shift[1], 4) + 0.0] for p in points]


def _heights_by_level(sheets: dict) -> dict[str, dict]:
    return {h["level_id"]: h for h in (sheets.get("heights") or {}).get("levels") or []}


def level_fields(level: dict, record, sheets: dict, warn) -> None:
    """Add the M10 level fields to a level dict (mutated) from its region record and the section heights."""
    base_id = record.base_level_id or level["id"]
    level["kind"] = record.level_kind or ("basement" if (level.get("order") or 0) < 0 else "floor")
    level["variant_group"] = record.variant_group
    level["variant"] = record.variant or "base"
    level["variant_slug"] = record.variant_slug or ("base" if not record.base_level_id else None)
    level["base_level_id"] = record.base_level_id
    level["region_id"] = record.region_id
    block = next((lv.get("block") for lv in sheets.get("levels") or [] if lv.get("id") == base_id and lv.get("block")), None)
    if block:
        level["block"] = block                    # round S15: the building the level belongs to (the build and the report read it)
    if any(lv.get("id") == base_id and lv.get("roof_terrace") for lv in sheets.get("levels") or []):
        level["roof_terrace"] = True              # real10: the roof terrace floor (its stair house over a flat roof)
    h = _heights_by_level(sheets).get(base_id)
    if not h:
        level["elevation_source"] = "assumed_default"
        level["floor_to_floor"] = None
        return
    floor = h.get("floor_z") or {}
    if floor.get("value") is not None:
        level["elevation"] = round(float(floor["value"]), 3)
    level["elevation_source"] = "section" if floor.get("method") not in (None, "assumed") else "assumed_default"
    if level["elevation_source"] == "section" and any(isinstance(e, dict) and e.get("rule") == "plan_title_marks"
                                                       for e in floor.get("evidence") or []):
        level["elevation_source"] = "level_mark"   # 19 Nov 2026 (review A3, A3FC-5): the plan's title prints it
    rules = [e.get("rule") for e in floor.get("evidence") or [] if isinstance(e, dict) and e.get("rule")]
    if rules and level["elevation_source"] != "assumed_default":
        # 27 Nov 2026 (audit H1/H2): which drawing gave the elevation (a section's slab bands, the storey marks a section
        # names, a plan's title mark): a printed storey mark is already the plans' height frame (``levels.model``)
        level["elevation_rule"] = rules[0]
    inferred_rule = next((e.get("rule") for e in floor.get("evidence") or []
                          if isinstance(e, dict) and e.get("rule") in ("dwg_block_marks", "pitch_between_marks", "elevation_storey_lines", "elevation_storey_lines_agent")), None)
    if inferred_rule:
        # 20 Nov 2026 (R03-01): the storey pitch of the drawing's unused section blocks (``storeys.dwg_rung``): the
        # schema's source stays 'section', the inference is stated beside it. 15 Dec 2026 (round S11): the same for a
        # storey with no mark of its own, placed by the storey height the marks of the others measure (it stays an
        # assumed floor, so the levels model's own floor marks may still move it)
        level["elevation_inference"] = {"inferred": True, "rule": inferred_rule, "note": floor.get("note")}
    ceiling = h.get("ceiling_height") or {}
    if ceiling.get("value") is not None:
        level["ceiling_height"] = round(float(ceiling["value"]), 3)
        level["ceiling_height_source"] = "section" if ceiling.get("method") != "assumed" else "assumed_default"
    level["floor_to_floor"] = h.get("floor_to_floor")
    if level["elevation_source"] == "assumed_default":
        warn(f"Level {level['id']}: elevation {level['elevation']:.2f} m assumed ({floor.get('note') or 'no section'})")
    if level["ceiling_height_source"] == "assumed_default":
        warn(f"Level {level['id']}: ceiling height {level['ceiling_height']:.2f} m assumed "
             f"({ceiling.get('note') or 'no section'})")


# ----------------------------------------------------------------------------------------------------------------
# Variants
# ----------------------------------------------------------------------------------------------------------------

def _close(a, b, tol: float = MATCH_M) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= tol


def _same_wall(a: dict, b: dict) -> bool:
    ends = (G.distance(a["start"], b["start"]) <= MATCH_M and G.distance(a["end"], b["end"]) <= MATCH_M) or \
        (G.distance(a["start"], b["end"]) <= MATCH_M and G.distance(a["end"], b["start"]) <= MATCH_M)
    return ends and _close(a["thickness"], b["thickness"])


def _same_opening(a: dict, b: dict) -> bool:
    return a["type"] == b["type"] and G.distance(a["center"], b["center"]) <= MATCH_M \
        and _close(a["width"], b["width"]) and _close(a.get("height"), b.get("height")) \
        and _close(a.get("sill_height"), b.get("sill_height"))


def exterior_changed(alt_id: str, base_id: str, walls: list[dict], openings: list[dict]) -> bool:
    """True when an exterior wall of the alternative level (start/end within 2 cm, thickness) or an opening on one
    (type, centre, width, height, sill within 2 cm) has no base match, or a base one has no match on the
    alternative (a window walled up changes the outside too)."""
    def outside(level_id: str) -> tuple[list[dict], list[dict]]:
        ws = [w for w in walls if w["level_id"] == level_id and w.get("exterior")]
        ids = {w["id"] for w in ws}
        return ws, [o for o in openings if o["level_id"] == level_id and o.get("wall_id") in ids]

    aw, ao = outside(alt_id)
    bw, bo = outside(base_id)
    for mine, theirs, same in ((aw, bw, _same_wall), (bw, aw, _same_wall), (ao, bo, _same_opening),
                               (bo, ao, _same_opening)):
        if any(not any(same(x, y) for y in theirs) for x in mine):
            return True
    return False


def variants_block(sheets: dict, levels: list[dict], rooms: list[dict], walls: Optional[list[dict]] = None,
                   openings: Optional[list[dict]] = None) -> list[dict]:
    """``variants[]`` for the levels that were built: the base and every alternative whose level was built."""
    built = {lv["id"] for lv in levels}
    out = []
    for v in sheets.get("variants") or []:
        ids = [i for i in v["levels"] if i in built]
        if not v["base"] and not all(i in built for i in v["levels"] if i not in _base_ids(sheets)):
            continue
        if not ids:
            continue
        entry = {"id": v["id"], "label": v["label"], "levels": ids, "base": bool(v["base"]), "changes": [],
                 "rooms_changed": [], "exterior_changed": False, "evidence": list(v.get("evidence") or [])}
        if not v["base"]:
            for lv in levels:
                if lv["id"] in ids and lv.get("base_level_id"):
                    entry["changes"].append({"variant_group": lv.get("variant_group") or f"vg_{lv['base_level_id']}",
                                             "level_id": lv["id"], "replaces": lv["base_level_id"]})
                    entry["rooms_changed"] += [r["id"] for r in rooms if r["level_id"] == lv["id"]
                                               and not r.get("same_as")]
                    if walls is not None and openings is not None and lv["base_level_id"] in built:
                        entry["exterior_changed"] = entry["exterior_changed"] or \
                            exterior_changed(lv["id"], lv["base_level_id"], walls, openings)
                    else:
                        entry["exterior_changed"] = None        # no base level to compare with: not computed
        out.append(entry)
    return out


def _base_ids(sheets: dict) -> set:
    return {lv["id"] for lv in sheets.get("levels") or []}


# ----------------------------------------------------------------------------------------------------------------
# Slabs
# ----------------------------------------------------------------------------------------------------------------

def _outline(union) -> Optional[list]:
    if union is None or getattr(union, "geom_type", None) != "Polygon":
        return None
    return [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in list(union.exterior.coords)[:-1]]


def _stairs(level_id: Optional[str], furniture: list[dict]) -> list[dict]:
    from wenart.ingest.structure_type import is_stair      # G3 fix round (F3): the structure type, never vision's
    return [f for f in furniture if level_id is not None and f["level_id"] == level_id and is_stair(f)]


def _footprint_poly(f: dict) -> Polygon:
    fp = f["footprint"]
    return Polygon(G.rotated_rectangle(fp["center"], fp["size"], fp["rotation_deg"]))


# 24 Nov 2026 (review of f706c8a1: a 3-riser step under a main stair made the stair 'the top of the stair below'): the
# stair below is a full storey's stair (its drawn steps at least STOREY_STEP_SHARE of the storey's rise over
# STAIR_RISER_MAX_M) and covers at least half of this stair's own box
STOREY_STEP_SHARE = 0.6
STAIR_RISER_MAX_M = 0.19


def short_run(f: dict) -> bool:
    """24 Nov 2026 (the walls round's short steps, UL381): a piece read as a short run of 2-3 risers
    (``stair.short_steps``) is never a storey's stair: no slab opening, never the stair below an arrival nor one. 17 Dec 2026 (round S18): the
    same for a flight of steps the reading's rise evidence found (``levels.stair_rise``: an entrance flight from the grade to its floor)."""
    from wenart.levels import stair_rise as SR       # 17 Dec 2026 (round S18): and a flight the level marks and its treads call steps
    return SR.is_steps(f)


def stair_steps(f: dict) -> int:
    """The steps a stair piece draws (``stair.steps_drawn``, else its flights' tread lines and winders), 0 unknown."""
    st = f.get("stair") or {}
    if st.get("steps_drawn"):
        return int(st["steps_drawn"])
    return int(sum(int(fl.get("lines") or 0) for fl in st.get("flights") or []) + int(st.get("winders") or 0))


def arrival_only(f: dict, below2_id: Optional[str], above_id: str, furniture: list[dict],
                 rooms: Optional[list[dict]], rise_below: Optional[float] = None) -> bool:
    """4 Nov 2026 (real17: the two shop stairs of the ground floor go down to the shops' basement stores; the first
    floor got holes for them in its bedrooms): a stair drawn on a level that is the top of the stair from the level
    under it (a stair there on at least half its footprint), with no stair over it on the level above and a room there
    (not a stair, not a void) on at least half its footprint, ends on this level: no opening in the slab above."""
    if below2_id is None or not rooms or short_run(f):
        return False
    fp = _footprint_poly(f)
    # 24 Nov 2026 (real17's shop stair f_L0_001 held a flight of the core stair beside it: its box reached under the
    # core stair of L1 and the shop stair was taken for a stair up, with a hole and glass guards in L1's hall): the
    # parts of its box that other stairs of its own level cover are theirs
    from wenart.ingest.structure_type import is_stair
    own_level = [g for g in furniture if g is not f and g.get("level_id") == f.get("level_id") and is_stair(g)]
    for g in own_level:
        gp = _footprint_poly(g)
        if gp.area > 0 and gp.intersection(fp).area < 0.5 * fp.area:
            fp = fp.difference(gp)
    if fp.is_empty or fp.area <= 0:
        return False
    need = STOREY_STEP_SHARE * float(rise_below) / STAIR_RISER_MAX_M if rise_below else 0.0
    if not any(_footprint_poly(g).intersection(fp).area >= 0.5 * fp.area and stair_steps(g) >= need
               and not short_run(g) for g in _stairs(below2_id, furniture)):
        return False
    if any(_footprint_poly(g).intersection(fp).area > 0.2 * fp.area for g in _stairs(above_id, furniture)):
        return False
    cover = 0.0
    for r in rooms:
        if r.get("level_id") != above_id or r.get("room_type") == "stair" or B.is_void_label(r.get("label")) \
                or len(r.get("polygon") or []) < 3:
            continue
        poly = Polygon(r["polygon"])
        if poly.is_valid:
            cover += poly.intersection(fp).area
    return cover >= 0.5 * fp.area


def _slab(lv: dict, below: Optional[dict], unions: dict, furniture: list[dict], sec: Optional[dict],
          slab_default: float, slab_id: str, rooms: Optional[list[dict]] = None,
          voids: Optional[list[dict]] = None, below2_id: Optional[str] = None,
          under_fallback=None, rise_below: Optional[float] = None) -> Optional[dict]:
    """The slab under ``lv`` (over ``below``): outline = the larger of the two outer-wall outlines, stair voids over
    the stairs of the level below (not over a stair that only arrives there from ``below2_id``: ``arrival_only``), and
    the voids ``lv``'s plan draws (``void_openings``). ``under_fallback``: the level below's outline when its walls close
    no union (``slabs_block``)."""
    below_id = below["id"] if below else None
    own = _outline(unions.get(lv["id"]))
    under = _outline(unions.get(below_id)) if below_id else None
    fell_back = False
    if under is None and under_fallback is not None:
        under = _outline(under_fallback)
        fell_back = under is not None
    outline = own
    if own and under and G.polygon_area(under) > G.polygon_area(own) * 1.001:
        outline = under
    if outline is None:
        return None
    thick = (sec or {}).get("thickness") or {}
    from_section = thick.get("method") not in (None, "assumed") and thick.get("value") is not None
    thickness = float(thick["value"]) if from_section else slab_default
    openings = []
    # 27 Oct 2026 (real06's first floor: the opening cut out the whole stair footprint, its arrival floor too, and cut
    # the arrival off from the hall): a stair with drawn flights gets the opening it needs (its flights where the
    # headroom under this slab asks for it, its half landing, its last flight up to its last riser; never its arrival:
    # ``stair_access.opening_polygon``); a stair without drawn flights keeps its footprint
    from wenart.blender import stair_access as SA
    rise = float(lv.get("elevation") or 0.0) - float(below.get("elevation") or 0.0) if below else None
    ended = []
    not_stacked: list = []
    for f in _stairs(below_id, furniture):
        if short_run(f):
            continue                         # a short run of steps reaches no floor above: no opening
        if arrival_only(f, below2_id, lv["id"], furniture, rooms, rise_below=rise_below):
            ended.append(f["id"])
            # 24 Nov 2026 (real17): the top of the stair from the level under it, drawn again on its upper plan, is
            # built once (from below); this drawing of it is not built (the same piece drawn twice)
            if f.get("build") is not False:
                f["build"] = False
                f.setdefault("evidence", []).append(B.evidence(
                    lv["evidence"][0]["file"] if lv.get("evidence") else "", "inferred", 0.8,
                    entity=f["id"], region_id=lv.get("region_id"), rule="stair_ends_below"))
                f["evidence"][-1]["text"] = (f"the top of the stair from {below2_id} under it, drawn again on "
                                             f"{below_id}'s plan; {lv['id']} draws rooms over it: built once, from "
                                             f"{below2_id} (not built here)")
            continue
        fp = f["footprint"]
        poly = SA.derived_opening(f, rise, rise - thickness) if rise and rise > thickness else None
        if poly is None:
            poly = [[round(x, 4), round(y, 4)] for x, y in G.rotated_rectangle(fp["center"], fp["size"],
                                                                                  fp["rotation_deg"])]
        # 27 Nov 2026 (audit fix round 5b: real19's stair opened a bedroom of the floor above, real18's a store room):
        # the opening stays in the rooms of the level above a stair can arrive in (``void_fit``)
        ups = _stairs(lv["id"], furniture)
        fit = void_fit(poly, lv["id"], rooms or [], [_footprint_poly(g) for g in ups], f, ups)
        # 28 Nov 2026 (round 5b2, SLABSOUT2-4): an alternative plan's slab never writes the base piece's flag: its
        # verdict stays on its own slab record (``stairs_not_stacked``)
        variant_slab = "__" in slab_id
        if not variant_slab:
            f.pop("stair_blocked", None)
        if fit["stacks"] is False:
            not_stacked.append((f["id"], fit))
        if fit["stacks"] is False and not variant_slab:
            # 28 Nov 2026 (fix-up, SLABS-2): a stair that does not stack is blocked (the build and M9 see it)
            f["stair_blocked"] = {"level_above": lv["id"], "closed_rooms": list(fit["closed"]),
                                  "reason": f"the level above ({lv['id']}) cannot be reached by this stair: its "
                                            f"opening would stand {fit['closed_m2']:.2f} of {fit['closed_m2'] + fit['open_m2']:.2f} "
                                            f"m2 in {', '.join(fit['closed'])} of {lv['id']}"}
        if fit["stacks"] is False:
            continue
        head = None
        if fit["clipped"]:
            # 28 Nov 2026 (fix-up, SLABS-4): the clear height over the flights the clip leaves under the slab
            from shapely.ops import unary_union as _uu
            left_out = Polygon(poly).buffer(0).difference(_uu([Polygon(q).buffer(0) for q in fit["polygons"]]))
            head = SA.headroom_under(f, rise, rise - thickness, left_out) if rise and rise > thickness else None
        for k, ring in enumerate(fit["polygons"]):
            rec_o = {"id": f"sv_{slab_id[3:]}_{len(openings) + 1:03d}", "kind": "stair_void",
                     "furniture_id": f["id"], "polygon": ring, "source": "derived"}
            if fit["clipped"]:
                short = head is not None and head < SA.HEADROOM_M - 1e-9
                rec_o.update(clipped_rooms=fit["clipped"], clipped_m2=fit["clipped_m2"], headroom_m=head,
                             headroom_short=bool(short) if head is not None else None,
                             reason=f"the stair's opening clipped to the rooms of {lv['id']} a stair arrives in: the "
                                    f"{fit['clipped_m2']:.2f} m2 in {', '.join(fit['clipped'])} left out; the flights "
                                    f"under that part run under the slab: "
                                    + (f"{head:.2f} m clear height over them ("
                                       + ("under" if short else "at least") + f" the {SA.HEADROOM_M:.2f} m a stair "
                                       f"needs)" if head is not None else "their clear height is not known (no drawn "
                                       "flights)"))
            if fit.get("registration"):
                rec_o["registration"] = dict(fit["registration"], reason=(
                    f"the same stair {fit['registration']['stair']} stands {fit['registration']['offset_m']:.2f} m off on "
                    f"{lv['id']}: the level above is registered off (a reading finding); the opening is kept"))
            openings.append(rec_o)
    if below is not None:
        for o in void_openings(lv["id"], rooms or [], voids):
            openings.append(dict(o, id=f"sv_{slab_id[3:]}_{len(openings) + 1:03d}"))
    ev = list(thick.get("evidence") or [])
    ev.append(B.evidence(lv["evidence"][0]["file"] if lv.get("evidence") else "", "derived", 1.0,
                         entity=f"outline of the outer walls of {lv['id']}" + (
                             (f" (larger {below_id} below: its walls' outline, or its typical floor's, as its walls "
                              f"close no union; inferred)" if fell_back else f" (larger {below_id} below)")
                             if outline is under else ""),
                         region_id=lv.get("region_id"), rule="outer_wall_outline"))
    if ended:
        e = B.evidence(lv["evidence"][0]["file"] if lv.get("evidence") else "", "derived", 1.0,
                       entity=", ".join(ended), region_id=lv.get("region_id"), rule="stair_ends_below")
        e["reason"] = (f"the stair(s) {', '.join(ended)} of {below_id} arrive from {below2_id} and {lv['id']} draws "
                       f"rooms over them: no opening in this slab")
        ev.append(e)
    if fell_back and outline is under:
        for e in ev:
            if e.get("rule") == "outer_wall_outline":
                e["method"] = "inferred"
    out = {"id": slab_id, "below_level_id": below_id, "above_level_id": lv["id"], "z_top": float(lv["elevation"]),
           "thickness": round(thickness, 3), "thickness_source": "section" if from_section else "assumed_default",
           "outline": outline, "openings": openings, "variants": [],
           "status": "verified" if from_section else "assumed", "evidence": ev}
    if not_stacked:
        # 27 Nov 2026 (round 5b): a stair whose opening would stand in the closed rooms of the level above does not
        # stack with that level's plan: reported, it cuts no slab (the build adds none either: ``stairs_not_stacked``)
        out["stairs_not_stacked"] = [{"stair": sid, "closed_rooms": fit["closed"], "closed_m2": fit["closed_m2"],
                                      "open_m2": fit["open_m2"],
                                      "reason": f"the opening of stair {sid} of {below_id} would stand "
                                                f"{fit['closed_m2']:.2f} m2 in {', '.join(fit['closed'])} of "
                                                f"{lv['id']} and {fit['open_m2']:.2f} m2 in rooms a stair arrives in: "
                                                f"the stair does not stack with the plan above; no opening (listed)"}
                                     for sid, fit in not_stacked]
    return out


# 27 Nov 2026 (audit fix round 5b): rooms a stair's floor opening never stands in (the plan above draws them closed).
# 28 Nov 2026 (fix-up, SLABS-5): an open-plan kitchen, a generic 'ODA', a garage and a store are common stair arrivals:
# they close the opening only where a room edge (a wall between rooms) crosses it
CLOSED_ROOM_TYPES = ("bedroom", "kitchen", "bathroom", "wc", "prayer", "shaft", "technical")
SOFT_ROOM_TYPES = ("garage", "storage")
OPEN_PLAN_RE = re.compile(r"SALON|YASAM|OTURMA|YEMEK|DINING|LIVING|ACIK|OPEN|LOUNGE|WOHN|ESS")
GENERIC_ROOM_RE = re.compile(r"^\s*(?:ODA|ROOM|RAUM|PIECE)\s*[0-9]*\s*$")
EDGE_CROSS_M = 0.5               # a room edge this long inside the opening is a wall across the flights
VOID_CLIP_MIN_M2 = 0.05          # less than this of the opening in closed rooms is a drawing tolerance: kept as it is
STAIR_ABOVE_REACH_M = 0.30       # a stair the plan above draws keeps the opening this far round its footprint open
NOT_STACKED_SHARE = 0.5          # SLABS-1: the opening "does not stack" only when closed rooms hold over this share of it
REGISTRATION_REACH_M = 3.0       # SLABS-4: the same stair this far off on the level above is a registration finding
PIECE_MIN_M2 = 0.5               # a part of a clipped opening smaller than this is a sliver the clip left
CLOSED_WALL_M = 0.15             # a closed room's walls round it (half a partition and a little more) stay slab
SPLIT_PIECE_MIN_M2 = 0.01        # ... but a piece of an opening split round a hole is kept down to this


def _closedness(r: dict) -> str:
    """'closed', 'soft' (closed only where a room edge crosses the opening) or 'open' for a stair's arrival (pure)."""
    if B.is_void_label(r.get("label_raw")) or B.is_void_label(r.get("label")):
        return "open"
    t = r.get("room_type")
    label = B.fold_ascii(str(r.get("label_raw") or r.get("label") or "")).upper()
    if t in SOFT_ROOM_TYPES:
        return "soft"
    if t == "kitchen" and OPEN_PLAN_RE.search(label):
        return "soft"
    if t == "bedroom" and GENERIC_ROOM_RE.match(label):
        return "soft"
    return "closed" if t in CLOSED_ROOM_TYPES else "open"


def _same_stair_offset(stair: Optional[dict], above: list) -> Optional[dict]:
    """``{"stair", "offset_m"}`` of a stair of the same size and turn on the level above within
    ``REGISTRATION_REACH_M`` of ``stair`` that does not stand over it (pure), else None."""
    if not stair or not above:
        return None
    fp = stair.get("footprint") or {}
    try:
        size = sorted(float(v) for v in fp["size"][:2])
        rot = float(fp.get("rotation_deg") or 0.0) % 180.0
        c = (float(fp["center"][0]), float(fp["center"][1]))
    except (KeyError, TypeError, ValueError):
        return None
    best = None
    for g in above:
        gf = g.get("footprint") or {}
        try:
            gs = sorted(float(v) for v in gf["size"][:2])
            gr = float(gf.get("rotation_deg") or 0.0) % 180.0
            gc = (float(gf["center"][0]), float(gf["center"][1]))
        except (KeyError, TypeError, ValueError):
            continue
        d = math.dist(c, gc)
        turn = min(abs(gr - rot), 180.0 - abs(gr - rot))
        if abs(gs[0] - size[0]) <= 0.10 and abs(gs[1] - size[1]) <= 0.10 and turn <= 5.0 and 0.5 < d <= \
                REGISTRATION_REACH_M and (best is None or d < best["offset_m"]):
            best = {"stair": g.get("id"), "offset_m": round(d, 2),
                    "shift": [round(gc[0] - c[0], 3), round(gc[1] - c[1], 3)]}
    return best


def _pieces(geom) -> list:
    """The simple polygons of ``geom`` (pure): every part of at least ``PIECE_MIN_M2`` (a smaller part is a sliver the
    clip left), a part with a hole split through the hole into pieces that are all kept (SLABS-3: a closed room inside
    the opening stays a hole, never quietly open; no piece of the opening round it is lost)."""
    from shapely.geometry import LineString as _L
    from shapely.ops import split
    todo = [(g, False) for g in getattr(geom, "geoms", [geom]) if g.geom_type == "Polygon"]
    out = []
    while todo:
        g, cut = todo.pop()
        if g.is_empty or g.area < (SPLIT_PIECE_MIN_M2 if cut else PIECE_MIN_M2):
            continue
        if not g.interiors:
            out.append(g)
            continue
        cx = g.interiors[0].centroid.x
        parts = split(g, _L([(cx, g.bounds[1] - 1.0), (cx, g.bounds[3] + 1.0)]))
        todo.extend((q, True) for q in parts.geoms if q.geom_type == "Polygon")
    return sorted(out, key=lambda q: -q.area)


def void_fit(poly: list, level_id: str, rooms: list, stairs_above: Optional[list] = None,
             stair: Optional[dict] = None, stair_pieces_above: Optional[list] = None) -> dict:
    """27 Nov 2026 (audit fix round 5b): a stair's floor opening is its flights and landing on the level below, clipped
    to the rooms of the level above a stair can arrive in. 28 Nov 2026 (fix-up, SLABS-1/-3/-4/-5, GENERAL-7): the part
    no room covers is open; a room is closed (``CLOSED_ROOM_TYPES``) or soft (``_closedness``: closed only where one of
    its edges crosses the opening); a stair the plan above draws there (``stairs_above``) keeps its place open; the
    stair does not stack (``stacks`` False: no opening, the stair is blocked) only when closed rooms hold over
    ``NOT_STACKED_SHARE`` of the opening, and never when the same stair stands a few metres off on the level above
    (``registration``: a registration finding, the opening kept); a clip keeps holes (the opening split round them).
    Returns ``{"polygon", "polygons", "stacks", "clipped", "clipped_m2", "closed", "closed_m2", "open_m2",
    "registration"}`` (pure)."""
    from shapely.geometry import LineString as _L
    from shapely.ops import unary_union
    p = Polygon(poly)
    p = p if p.is_valid else p.buffer(0)
    above = [q if q.is_valid else q.buffer(0) for q in stairs_above or [] if q is not None and not q.is_empty]
    drawn_up = unary_union([q.buffer(STAIR_ABOVE_REACH_M, join_style=2) for q in above]) if above else None
    closed, closed_polys = [], []
    for r in rooms:
        if r.get("level_id") != level_id or len(r.get("polygon") or []) < 3:
            continue
        rp = RB.outline_polygon(r, "to_building.void_fit")      # round D2: one valid polygon (a MultiPolygon has no exterior)
        if rp.intersection(p).area <= 0.01:                # a sliver along a shared wall face is no overlap
            continue
        kind = _closedness(r)
        if kind == "open":
            continue
        if kind == "soft":
            edge = _L(list(rp.exterior.coords)).intersection(p)
            if edge.length < EDGE_CROSS_M:
                continue                                   # no wall of it crosses the flights: an open arrival
        rest = rp.difference(drawn_up) if drawn_up is not None else rp
        if rest.intersection(p).area <= 0.01:
            continue                                       # the stair above stands there: its own place
        closed.append(r["id"])
        closed_polys.append(rest)
    out = {"polygon": poly, "polygons": [poly], "stacks": True, "clipped": [], "clipped_m2": 0.0, "closed": closed,
           "closed_m2": 0.0, "open_m2": round(p.area, 3), "registration": None}
    if not closed_polys:
        return out
    shut = unary_union(closed_polys)
    closed_m2 = shut.intersection(p).area
    out["closed_m2"] = round(closed_m2, 3)
    out["open_m2"] = round(p.area - closed_m2, 3)
    if closed_m2 < VOID_CLIP_MIN_M2:
        return out
    if closed_m2 > NOT_STACKED_SHARE * p.area:
        reg = _same_stair_offset(stair, stair_pieces_above or [])
        if reg is not None:
            out["registration"] = reg                      # the opening stays: the level above is misregistered
            return out
        out["stacks"] = False
        return out
    # 28 Nov 2026 (round 5b2, SLABSOUT2-6: a 5-15 cm strip under a store's walls was kept as an opening): the clip
    # takes the closed rooms with their walls (``CLOSED_WALL_M``), so no slot is left under them
    pieces = _pieces(p.difference(shut.buffer(CLOSED_WALL_M, join_style=2)))
    if not pieces:
        out["stacks"] = False
        return out
    ring = lambda q: [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in list(q.simplify(0.005).exterior.coords)[:-1]]
    out["polygons"] = [ring(q) for q in pieces]
    out["polygon"] = out["polygons"][0]
    out["clipped"] = closed
    out["clipped_m2"] = round(p.area - sum(q.area for q in pieces), 3)
    return out


def void_openings(level_id: str, rooms: list[dict], voids: Optional[list[dict]] = None) -> list[dict]:
    """3 Nov 2026 (real09, user: "each duplex flat has its inner stair and a 'galeri' void over the floor below"): the
    voids the plan of ``level_id`` labels (``generic.voids``: a drawn outline around a label galeri, boşluk, void, open
    to below, Luftraum ...) and its rooms whose label means a void (``building.is_void_label``) are openings of the
    floor slab under them (kind ``void``, source ``drawn``; the build cuts them out of the floor and the ceiling below
    and guards their free edges)."""
    out = []
    for v in voids or []:
        if v.get("level_id") != level_id or len(v.get("polygon") or []) < 3:
            continue
        out.append({"kind": "void", "room_id": None, "polygon": [[round(float(x), 4), round(float(y), 4)]
                                                                 for x, y in v["polygon"]],
                    "source": "drawn", "reason": v.get("reason"), "entity": v.get("entity")})
    for r in rooms:
        if r.get("level_id") != level_id or len(r.get("polygon") or []) < 3:
            continue
        if not (B.is_void_label(r.get("label_raw")) or B.is_void_label(r.get("label"))):
            continue
        out.append({"kind": "void", "room_id": r["id"], "polygon": [[round(float(x), 4), round(float(y), 4)]
                                                                     for x, y in r["polygon"]],
                    "source": "drawn", "reason": f"the room labelled '{r.get('label_raw') or r.get('label')}' is a "
                                                 f"void over the floor below"})
    return out


WELL_PART_MIN_M2 = 0.5        # 30 Nov 2026 (round 5c-B, B5): a cut-off floor part this big or bigger is judged ...
WELL_DOOR_REACH_M = 0.35      # ... a door (or a passage) of its level this close to it reaches it ...
WELL_PART_MAX_M2 = 10.0       # ... and a part this big or smaller of a stair room is the stair's well (a larger one, a
#                               terrace a roof stair cuts, real13 L4: 44.5 m2, is no well; the other rooms are not judged)
WELL_PART_NARROW_M = 0.30     # ... and a part narrower than this all along is a sliver along a wall face, not judged
WELL_WEAK_METHODS = ("ai_two_pass", "ai_one_pass", "ai", "inferred", "tie_break")   # types no drawing gave
WELL_RULE = "stair_well_part"
# the round's review (5): a part is reached through an open side too (an edge of this length it shares with another
# room of the level, no wall standing on it); a window, inner or not, reaches nothing (real10's kitchen windows) ...
WELL_OPEN_EDGE_M = 0.6
WELL_WALL_TOL_M = 0.03
# ... and a strip beyond a half landing that makes the landing at most the flights' width (plus this) deep is the
# landing read short: the landing reaches the end wall (and the stair's opening with it), no hole beside it
WELL_LANDING_TOL_M = 0.15
WELL_LANDING_RULE = "stair_landing_to_end_wall"


def _open_side(part, room: dict, rooms: list, level_id: str, wall_bands) -> Optional[str]:
    """The id of another room of the level the floor part opens onto: an edge of ``WELL_OPEN_EDGE_M`` or more it shares
    with that room (within ``WELL_WALL_TOL_M``) on which no wall stands (``wall_bands``: the level's walls, each its
    thickness wide), or None (pure)."""
    edge = part.boundary
    for r2 in rooms:
        if r2 is room or r2.get("level_id") != level_id or len(r2.get("polygon") or []) < 3:
            continue
        try:
            p2 = Polygon(r2["polygon"]).buffer(0)
        except (ValueError, TypeError):
            continue
        shared = edge.intersection(p2.buffer(WELL_WALL_TOL_M, join_style=2))
        if shared.is_empty or shared.length < WELL_OPEN_EDGE_M:
            continue
        free = shared.difference(wall_bands) if wall_bands is not None else shared
        if not free.is_empty and free.length >= WELL_OPEN_EDGE_M:
            return r2.get("id")
    return None


def _landing_short(stair: Optional[dict], part) -> Optional[dict]:
    """When the floor part lies beyond the half landing of ``stair`` (touching the landing's far side, within its width):
    ``{"stair", "landing_m", "width_m", "depth_m" (the landing and the part together, along the stair), "extend": the
    two together are at most the flights' width plus WELL_LANDING_TOL_M deep (the landing read short), "reason"}``;
    None when the part lies elsewhere or the stair records no landing (pure)."""
    st = (stair or {}).get("stair") or {}
    land = (st.get("landing") or {}).get("polygon")
    flights = st.get("flights") or []
    if not land or len(land) < 3 or not flights:
        return None
    lp = Polygon(land).buffer(0)
    if lp.is_empty or part.distance(lp) > 0.05:
        return None
    width = max(float(f.get("width") or 0.0) for f in flights)
    # the stair's direction: across the landing's far side (its long side runs across the flights)
    rect = lp.minimum_rotated_rectangle
    pts = list(rect.exterior.coords)[:4]
    e0, e1 = math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])
    (ax, ay), (bx, by) = (pts[0], pts[1]) if e0 >= e1 else (pts[1], pts[2])
    ln = math.hypot(bx - ax, by - ay) or 1e-9
    ux, uy = (bx - ax) / ln, (by - ay) / ln                # along the landing (across the stair)
    nx, ny = -uy, ux                                      # along the stair

    def span(geom, ax_x, ax_y):
        cs = [q for g in getattr(geom, "geoms", [geom]) for q in list(g.exterior.coords)]
        vals = [q[0] * ax_x + q[1] * ax_y for q in cs]
        return min(vals), max(vals)
    la, lb = span(lp, ux, uy)
    pa, pb = span(part, ux, uy)
    within = pa >= la - 0.15 and pb <= lb + 0.15          # no wider than the landing: a strip beyond it
    la_n, lb_n = span(lp, nx, ny)
    pa_n, pb_n = span(part, nx, ny)
    if not (pa_n >= lb_n - 0.05 or pb_n <= la_n + 0.05):
        return None                                       # beside the landing's end, not beyond its far side
    # measured from the flights' far ends (a landing polygon may begin a tread before them: real14)
    ends = [float(p[0]) * nx + float(p[1]) * ny for f in flights for p in (f.get("start"), f.get("end")) if p]
    if pa_n >= lb_n - 0.05:
        f_end = min(max(ends), lb_n) if ends else la_n
        landing, depth = lb_n - f_end, pb_n - f_end
    else:
        f_end = max(min(ends), la_n) if ends else lb_n
        landing, depth = f_end - la_n, f_end - pa_n
    extend = within and depth <= width + WELL_LANDING_TOL_M
    reason = (f"{part.area:.2f} m2 beyond the half landing of {stair.get('id')} ({landing:.2f} m deep): with it "
              f"{depth:.2f} m, {'at most' if extend else 'more than'} the flights' width ({width:.2f} m) "
              f"{'+ ' + format(WELL_LANDING_TOL_M, '.2f') + ' m' if extend else ''}")
    return {"stair": stair.get("id"), "landing_m": round(landing, 3), "width_m": round(width, 3),
            "depth_m": round(depth, 3), "extend": extend, "reason": reason}


def _extend_landing(stair: dict, slab: dict, part, got: dict, level_id: str, room: dict) -> None:
    """The half landing of ``stair`` reaches the end wall over ``part`` (its polygon the rectangle of both, its depth
    ``got["depth_m"]``, the drawn landing kept as ``drawn_landing``), and the stair's opening of ``slab`` with it (in
    place; ``adjusted_by_ai`` by code, ``WELL_LANDING_RULE``)."""
    from shapely.ops import unary_union
    st = stair["stair"]
    old = dict(st["landing"])
    lp = Polygon(old["polygon"]).buffer(0)
    both = unary_union([lp, part]).minimum_rotated_rectangle
    keep_drawn(st, "landing", old)
    st["landing"] = dict(old, polygon=[[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in
                                       list(both.exterior.coords)[:-1]], depth=got["depth_m"])
    st["landing_assumed"] = True
    why = (f"the half landing read {got['landing_m']:.2f} m deep leaves a {part.area:.2f} m2 strip to the end wall of "
           f"{room['id']} on {level_id} that no door reaches: a half landing is at least the flights' width "
           f"({got['width_m']:.2f} m), so it reaches the end wall ({got['depth_m']:.2f} m; rule {WELL_LANDING_RULE})")
    stair.setdefault("adjustments", []).append({"by": "code", "rule": WELL_LANDING_RULE, "reason": why,
                                                "changed": {"landing": old}})
    for o in slab.get("openings") or []:
        if o.get("kind") == "stair_void" and o.get("furniture_id") == stair.get("id") and len(o.get("polygon") or []) >= 3:
            # the part was cut 0.01 m off the opening: closed across that seam
            grown = unary_union([Polygon(o["polygon"]).buffer(0.015, join_style=2),
                                 part.buffer(0.015, join_style=2)]).buffer(-0.015, join_style=2)
            if grown.geom_type == "Polygon":
                keep_drawn(o, "polygon", o["polygon"])
                o["polygon"] = [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in
                                list(grown.simplify(0.003).exterior.coords)[:-1]]
                o["landing_extended"] = WELL_LANDING_RULE
    got["reason"] = why


def stair_well_parts(b: dict, warn=lambda _m: None) -> list[dict]:
    """30 Nov 2026 (round 5c-B, B5; real10's escape stair on L2-L6, the pod's M9 'critical': 5.69 m2 of each floor
    south of the stair, between its turn and the facade, cut off by the stair's opening: the stair fills its room's
    width, no door opens there, and section A-A draws no slab there on those storeys): a part of a stair room's floor
    that a stair opening of its slab cuts off from every door and every stair of the level (``WELL_DOOR_REACH_M``;
    ``WELL_PART_MIN_M2`` to ``WELL_PART_MAX_M2``; no built piece standing in it) is no floor: it is the stair's well
    beyond its turn, open over
    the floor below (an opening of the slab, kind ``void``, rule ``WELL_RULE``, listed). The rooms stay as read. Returns
    the parts opened (in place). The round's review (5): a part opening onto a neighbouring room with no wall on the
    shared edge (``_open_side``) is floor (a window, inner or not, lends light only); a strip beyond a
    half landing that the landing would fill at the flights' width is the landing read short: the landing and the
    stair's opening reach the end wall (``_extend_landing``, ``WELL_LANDING_RULE``); a well beside a landing carries a
    finding (``beside_landing``)."""
    from shapely.ops import unary_union

    from wenart.ingest import structure_type as ST     # G3 fix round (F3): the structure type, never vision's alone
    out = []
    opening_types = ("door", "opening")
    for slab in b.get("slabs") or []:
        lid = slab.get("above_level_id")
        holes = [Polygon(o["polygon"]).buffer(0) for o in slab.get("openings") or []
                 if o.get("kind") == "stair_void" and len(o.get("polygon") or []) >= 3]
        if not lid or not holes or slab.get("variants"):
            continue
        cut = unary_union(holes)
        walls_lv = [w for w in b.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
        # a door or an unclassified gap (W2 builds an inner one as a passage) reaches a part; a window, inner or not,
        # lends light only (real10's kitchen windows into the escape stair's well)
        doors = [Point(o["center"][:2]) for o in b.get("openings") or [] if o.get("level_id") == lid
                 and o.get("center") is not None and o.get("type") in opening_types]
        wall_bands = unary_union([LineString([w["start"][:2], w["end"][:2]]).buffer(
            float(w.get("thickness") or 0.0) / 2.0 + WELL_WALL_TOL_M, cap_style=2) for w in walls_lv]) \
            if walls_lv else None
        stair_by_id = {f.get("id"): f for f in b.get("furniture") or [] if ST.is_stair(f)}
        stairs = [_footprint_poly(f) for f in b.get("furniture") or [] if f.get("level_id") == lid
                  and ST.is_stair(f) and f.get("build") is not False]
        # a piece the drawing types (its block, its word, a rule) stands on floor; a type only the AI or the size gave
        # does not hold a part the geometry cuts off (CLAUDE.md trust order): it stands in the well and is not built
        built = [f for f in b.get("furniture") or [] if f.get("level_id") == lid
                 and not ST.is_stair(f) and f.get("type") != "unknown" and f.get("build") is not False]
        pieces_on = [_footprint_poly(f) for f in built if f.get("type_method") not in WELL_WEAK_METHODS]
        weak = [f for f in built if f.get("type_method") in WELL_WEAK_METHODS]
        for r in b.get("rooms") or []:
            if r.get("level_id") != lid or len(r.get("polygon") or []) < 3 or r.get("room_type") != "stair":
                continue                           # only a stair's own room holds its well
            rp = Polygon(r["polygon"]).buffer(0)
            if rp.intersection(cut).area <= 0.05:
                continue
            # the connected parts the opening leaves (a part round the opening, with it as a hole, is one part; a strip
            # narrower than a way along a wall face is no floor part)
            rest = rp.difference(cut.buffer(0.01, join_style=2))
            half = WELL_PART_NARROW_M / 2.0
            rest = rest.buffer(-half, join_style=2).buffer(half, join_style=2).intersection(rp)   # strips cut off
            parts = [g for g in getattr(rest, "geoms", [rest]) if g.geom_type == "Polygon" and not g.is_empty]
            if len(parts) < 2:
                continue
            for part in parts:
                if not WELL_PART_MIN_M2 <= part.area <= WELL_PART_MAX_M2:
                    continue
                if any(part.distance(d) <= WELL_DOOR_REACH_M for d in doors):
                    continue
                if _open_side(part, r, b.get("rooms") or [], lid, wall_bands) is not None:
                    continue                       # it opens onto a neighbouring room, no wall between: floor
                if any(part.intersection(s).area > 0.1 for s in stairs if s is not None and not s.is_empty):
                    continue                       # a stair of the level stands in it (its start or its arrival)
                if any(p_ is not None and part.intersection(p_).area > 0.05 for p_ in pieces_on):
                    continue
                ring = [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in
                        list(part.simplify(0.005).exterior.coords)[:-1]]
                stair_ids = sorted({o.get("furniture_id") for o in slab.get("openings") or []
                                    if o.get("kind") == "stair_void" and Polygon(o["polygon"]).buffer(0.02)
                                    .intersects(part)})
                beside = None
                for sid in stair_ids:
                    got = _landing_short(stair_by_id.get(sid), part)
                    if got is not None and got.get("extend"):
                        _extend_landing(stair_by_id[sid], slab, part, got, lid, r)
                        out.append({"slab": slab["id"], "level_id": lid, "room": r["id"], "stair": sid,
                                    "area_m2": round(part.area, 2), "landing_extended": got["depth_m"],
                                    "rule": WELL_LANDING_RULE})
                        warn(f"slab {slab['id']}: {got['reason']}")
                        beside = "extended"
                        break
                    if got is not None:
                        beside = got
                if beside == "extended":
                    continue
                reason = (f"{part.area:.2f} m2 of {r['id']} ({r.get('label')}) on {lid} lie beyond the opening of "
                          f"{', '.join(map(str, stair_ids)) or 'a stair'}: no door and no stair of {lid} reaches them, "
                          f"so they are no floor: the stair's well beyond its turn, open over the floor below (rule "
                          f"{WELL_RULE}; the room stays as read)")
                if isinstance(beside, dict):
                    # a hole beside a landing is never silent: a finding with the landing's depth
                    reason += (f"; finding: it lies beside the half landing of {beside['stair']} "
                               f"({beside['landing_m']:.2f} m deep, the flights {beside['width_m']:.2f} m wide), "
                               f"{beside['depth_m']:.2f} m deep with it: deeper than a landing, so a well; check the "
                               f"section")
                o = {"id": f"sv_{slab['id'][3:]}_{len(slab.get('openings') or []) + 1:03d}", "kind": "void",
                     "room_id": r["id"], "polygon": ring, "source": "derived", "rule": WELL_RULE, "reason": reason,
                     "stairs": stair_ids, "area_m2": round(part.area, 3)}
                slab.setdefault("openings", []).append(o)
                gone = []
                for f in weak:
                    if part.intersection(_footprint_poly(f)).area > 0.5 * max(_footprint_poly(f).area, 1e-9):
                        f.update(build=False, not_built_reason=f"stands in the stair's well {o['id']} (no floor there; "
                                                               f"rule {WELL_RULE})")
                        gone.append(f["id"])
                if isinstance(beside, dict):
                    o["beside_landing"] = beside["stair"]
                out.append({"slab": slab["id"], "opening": o["id"], "level_id": lid, "room": r["id"],
                            "area_m2": round(part.area, 2), "stairs": stair_ids,
                            **({"pieces_not_built": gone} if gone else {}),
                            **({"beside_landing": beside["stair"]} if isinstance(beside, dict) else {})})
                warn(f"slab {slab['id']}: {reason}" + (f"; not built there: {', '.join(gone)}" if gone else ""))
    if out:
        b.setdefault("level_inference", {})["stair_well_parts"] = out
    return out


def _same_slab(a: dict, b: dict, furniture: list[dict]) -> bool:
    pa, pb = Polygon(a["outline"]), Polygon(b["outline"])
    if not pa.is_valid or not pb.is_valid or pa.hausdorff_distance(pb) > MATCH_M:
        return False
    if len(a["openings"]) != len(b["openings"]):
        return False
    centres = {f["id"]: f["footprint"]["center"] for f in furniture}
    for o in a["openings"]:
        c = centres.get(o.get("furniture_id"))
        if c is None or not any(G.distance(c, centres.get(p.get("furniture_id"), (1e9, 1e9))) <= STAIR_MATCH_M
                                for p in b["openings"]):
            return False
    return True


def slabs_block(sheets: dict, levels: list[dict], unions: dict, furniture: list[dict], slab_default: float,
                warn, variants: Optional[list[dict]] = None, rooms: Optional[list[dict]] = None,
                voids: Optional[list[dict]] = None, outline_of=None) -> list[dict]:
    """One slab under every built base level (``sl_<level id>``); for each alternative, the slabs under and over its
    level again as ``sl_<above>__<variant id>`` (``variants: [id]``, level ids naming the base levels) when their
    outline or stair voids differ (an alternative's stair within 0.1 m of the base stair keeps the base slab); when the
    base level was left out, the alternative's slabs are always written (listed)."""
    by_base = {}
    for s in (sheets.get("heights") or {}).get("slabs") or []:
        if s["between"][1]:
            by_base[s["between"][1]] = s
    ordered = sorted(levels, key=lambda lv: (lv.get("order") or 0, lv["id"]))
    base = [lv for lv in ordered if not lv.get("base_level_id")]

    def below_of(lv: dict) -> Optional[dict]:
        under = [b for b in base if (b.get("order") or 0) < (lv.get("order") or 0)]
        return under[-1] if under and (under[-1].get("order") or 0) == (lv.get("order") or 0) - 1 else None

    by_id_lv = {lv["id"]: lv for lv in levels}

    def _rise(upper: Optional[dict], lower: Optional[dict]) -> Optional[float]:
        if upper is None or lower is None:
            return None
        return float(upper.get("elevation") or 0.0) - float(lower.get("elevation") or 0.0)

    def fallback_outline(lv: Optional[dict]):
        """24 Nov 2026 (real10's roof terrace floor L7: its slab covered only the stair house, 30.6 of the 333 m2 of
        the typical copy L6 under it, whose walls close no union; the terrace was only L6's ceilings): the outline of a
        level below without a closed union (none, or no single polygon): its walls' outline, else the one of the
        typical floor it copies."""
        if lv is None:
            return None
        for x in (lv, by_id_lv.get(lv.get("typical_of"))):
            if x is None:
                continue
            u = unions.get(x["id"])
            if _outline(u) is not None:
                return u
            pts = outline_of(x["id"]) if outline_of is not None else None
            if pts and len(pts) >= 3 and Polygon(pts).is_valid and Polygon(pts).area > 1.0:
                return Polygon(pts)
        return None

    out = []
    for lv in base:
        b1 = below_of(lv)
        b2 = below_of(b1) if b1 is not None else None
        slab = _slab(lv, b1, unions, furniture, by_base.get(lv["id"]), slab_default, f"sl_{lv['id']}",
                     rooms, voids, below2_id=b2["id"] if b2 else None, rise_below=_rise(b1, b2),
                     under_fallback=fallback_outline(b1) if b1 is not None and _outline(unions.get(b1["id"])) is None
                     else None)
        if slab is None and outline_of is not None:
            # 20 Nov 2026 (pre-pod review R03-02 / BP-02: real03's three storeys had no slab at all, their wall unions
            # not closed): the level's outline from its walls (``levels.model.level_outline``), inferred, assumed
            fall = {}
            for x in (lv, b1):
                pts = outline_of(x["id"]) if x is not None else None
                if pts and len(pts) >= 3 and Polygon(pts).is_valid and Polygon(pts).area > 1.0:
                    fall[x["id"]] = Polygon(pts)
            slab = _slab(lv, b1, fall, furniture, by_base.get(lv["id"]), slab_default, f"sl_{lv['id']}",
                         rooms, voids, below2_id=b2["id"] if b2 else None, rise_below=_rise(b1, b2)) \
                if lv["id"] in fall else None
            if slab is not None:
                slab.update(inferred=True, status="assumed",
                            inference={"rule": "level_outline", "reason": f"no closed outer wall union on {lv['id']}: "
                                       f"the outline of its walls (levels.model.level_outline), inferred"})
                warn(f"slab under {lv['id']}: no closed outer wall union; the outline of its walls used (inferred)")
        if slab is None:
            warn(f"slab under {lv['id']}: no closed outer wall outline; slab not written")
            continue
        if slab["thickness_source"] != "section":
            warn(f"slab under {lv['id']}: thickness {slab['thickness']:.2f} m assumed (brief slab_thickness)")
        for o in slab.get("openings") or []:
            if o.get("clipped_rooms"):
                warn(f"slab under {lv['id']}: {o['id']} over stair {o.get('furniture_id')}: {o['reason']}")
            if o.get("registration"):
                warn(f"slab under {lv['id']}: {o['id']} over stair {o.get('furniture_id')}: "
                     f"{o['registration']['reason']}")
        for ns in slab.get("stairs_not_stacked") or []:
            warn(f"slab under {lv['id']}: {ns['reason']}")
        out.append(slab)
    by_id = {s["id"]: s for s in out}
    for v in variants or []:
        if v["base"]:
            continue
        for ch in v.get("changes") or []:
            alt = next((lv for lv in levels if lv["id"] == ch["level_id"]), None)
            base_lv = next((lv for lv in base if lv["id"] == ch["replaces"]), None)
            if alt is None:
                continue
            if base_lv is None:
                warn(f"variant {v['id']}: base level {ch['replaces']} left out; the slabs under and over "
                     f"{alt['id']} are built from the alternative")
            alt_as_base = dict(alt, id=alt["id"])
            ref = base_lv or alt                        # the level whose order places the alternative
            above = next((b for b in base if (b.get("order") or 0) == (ref.get("order") or 0) + 1), None)
            pairs = [(f"sl_{ch['replaces']}", alt_as_base, below_of(ref), ch["replaces"])]
            if above is not None:
                pairs.append((f"sl_{above['id']}", above, alt_as_base, above["id"]))
            for base_slab_id, top, under, above_id in pairs:
                mine = _slab(top, under, unions, furniture, by_base.get(above_id), slab_default,
                             f"{base_slab_id}__{v['id']}", rooms, voids)
                theirs = by_id.get(base_slab_id)
                if mine is None or (theirs is not None and _same_slab(mine, theirs, furniture)):
                    continue
                # Level ids name base ids; the variant maps them through its changes (§1.6b row 8).
                mine["above_level_id"] = above_id
                mine["below_level_id"] = ch["replaces"] if under is alt_as_base else (under or {}).get("id")
                mine["variants"] = [v["id"]]
                out.append(mine)
    return out


# ----------------------------------------------------------------------------------------------------------------
# Roof
# ----------------------------------------------------------------------------------------------------------------

# 27 Oct 2026 (real06's roof plan drew the hip roof over the first-floor balcony; the roof was built over the outer
# walls + overhang): the roofs a roof plan draws (``exterior.roof_plan_outline``, in the roof plan's own metres) are
# put on the top level's outer walls and checked before the build uses them. Every value has a physical reason.
ROOF_FIT = {
    # a roof plan and a floor plan of one set agree to about a plaster layer: the drawn wall line (else the eaves loop
    # moved in by the overhang) lies on the top level's outer wall faces within this RMS ...
    "rms_max_m": 0.10,
    # ... along at least this share of its length (the rest: a balcony, terrace or porch the roof reaches over, piers)
    "share_min": 0.5,
    # the roof covers the top level's outer wall faces: at most this much of their plan may stick out (a pier, a few
    # cm of drawing error along a facade)
    "uncovered_max_m2": 0.5, "uncovered_max_share": 0.01,
    # eaves stand at most this far out of the walls; a roof that reaches farther covers something under it
    "overhang_max_m": 1.5,
    # ... a drawn outdoor space (a balcony, terrace, veranda, porch): its label or outline this close to that part
    "space_reach_m": 1.0,
    # a piece past the overhang smaller than this is the corner of the overhang, not a reach
    "piece_min_m2": 0.5,
    # a roof more than this many times the plan of the walls under it is no roof of this building (a plot line)
    "area_max_ratio": 3.0,
    # the overhangs tried when the roof plan draws no wall line and no section gives the overhang (usual eaves)
    "overhang_tries_m": (0.3, 0.4, 0.5, 0.6, 0.75, 1.0),
}


def _space_anchors(site: Optional[dict], rooms: list[dict], level_ids: set) -> list[tuple[str, object]]:
    """``[(id, shapely geometry)]`` of the drawn outdoor spaces of ``level_ids``: labelled site areas whose label
    names one (``wenart.levels.outdoor.space_kind``: their outline, else their label point) and balcony or terrace
    rooms (pure apart from shapely)."""
    from shapely.geometry import Point
    from wenart.levels import outdoor as OD

    out = []
    for a in (site or {}).get("areas") or []:
        if not isinstance(a, dict) or (a.get("level_id") not in level_ids and a.get("level_id") is not None):
            continue
        if OD.space_kind(a.get("label_raw") or a.get("label")) is None:
            continue
        poly = a.get("polygon") or ((a.get("outline_inferred") or {}).get("polygon")
                                    if isinstance(a.get("outline_inferred"), dict) else None)
        if poly and len(poly) >= 3 and Polygon(poly).is_valid:
            out.append((str(a.get("id")), Polygon(poly)))
        elif a.get("anchor"):
            out.append((str(a.get("id")), Point(a["anchor"])))
    for r in rooms:
        if r.get("level_id") in level_ids and r.get("room_type") in ("balcony", "terrace") \
                and len(r.get("polygon") or []) >= 3:
            out.append((str(r["id"]), Polygon(r["polygon"])))
    return out


def roof_outline_record(plan: dict, walls: list[dict], level_id: str, site: Optional[dict] = None,
                        rooms: Optional[list[dict]] = None, overhang: Optional[float] = None,
                        levels: Optional[list[dict]] = None, every_floor: bool = False) -> dict:
    """The roof plan's roofs put on the building (pure apart from shapely; ``ROOF_FIT``).

    How: the drawn wall line of the roof plan (else its eaves loop moved in by ``overhang``, else by each of
    ``overhang_tries_m``) is fitted onto the outer wall faces of ``level_id`` (``geom2d.wall_outline``) by the trimmed
    ICP of the plan registration (``register.fit_ring``: 0/90/180/270 degrees); the eaves loop and every other roof
    move with it. The eaves loop is used as the roof's outline when: the fit is close (``rms_max_m`` along at least
    ``share_min`` of the line); it covers the outer wall faces (``uncovered_max_*``); it is not much larger than the
    walls' plan (``area_max_ratio``); and every part of it farther than ``overhang_max_m`` from the walls covers a drawn
    outdoor space of the level or one below (``space_reach_m``: the balcony a roof plan draws the roof over). Else the
    reason is given and the build keeps the walls + overhang (assumed).

    ``{"region_id", "used", "reason", "points" (building metres, None when not placed), "others": [{"points",
    "area_m2", "touches_main", "layers", "entities"}], "fit": {"rotation_deg", "shift", "rms_m", "within_m", "line"},
    "reaches": [{"area_m2", "spaces"}], "min_overhang_m", "drawn_overhang_m", "evidence", "note"}``."""
    from shapely.geometry import Polygon as SPolygon

    from wenart.blender import geom2d
    from wenart.sheets import register as RG

    cfg = ROOF_FIT
    rec = {"region_id": plan.get("region_id"), "used": False, "reason": None, "points": None, "others": [],
           "fit": None, "reaches": [], "min_overhang_m": None, "drawn_overhang_m": plan.get("overhang_m"),
           "evidence": [dict(e, rule="roof_plan_outline") for e in plan.get("evidence") or []],
           "note": plan.get("note")}
    # 4 Nov 2026 (real07, user: "also why didn't you use this to model the roof"): a roof plan draws the roof of the
    # whole house, over the lower wings and the garage too; when it does not fit the top floor's walls it is fitted on
    # the outer walls of every floor together (``every_floor``)
    wall_line, _how = geom2d.wall_outline([w for w in walls if every_floor or w.get("level_id") == level_id])
    if len(wall_line) < 3:
        rec["reason"] = f"no outer walls of {level_id} to put the roof plan on"
        return rec
    ref = SPolygon(wall_line)
    eaves = SPolygon(plan["points"])
    if not eaves.is_valid or eaves.area <= 0:
        rec["reason"] = "the roof plan's eaves loop is no valid polygon"
        return rec
    tries = []
    if plan.get("wall_line"):
        tries.append((SPolygon(plan["wall_line"]), "the drawn wall line"))
    offsets = [] if tries else ([overhang] if overhang else []) + list(cfg["overhang_tries_m"])
    for d in offsets:
        moved_in = eaves.buffer(-float(d), join_style=2)
        if moved_in.geom_type == "Polygon" and not moved_in.is_empty:
            tries.append((moved_in, f"the eaves loop {float(d):.2f} m in"))
    best = None
    for poly, what in tries:
        fit = RG.fit_ring(poly, ref)
        if best is None or fit["rms_m"] < best[0]["rms_m"]:
            best = (fit, what)
    if best is None:
        rec["reason"] = "nothing of the roof plan to fit on the walls"
        return rec
    fit, what = best
    rec["fit"] = dict(fit, line=what, within_m={str(k): v for k, v in fit["within_m"].items()})
    if (fit["rms_m"] > cfg["rms_max_m"] or fit["within_m"][0.10] < cfg["share_min"]) and not every_floor:
        alt = roof_outline_record(plan, walls, level_id, site, rooms, overhang, levels, every_floor=True)
        if alt.get("used"):
            alt["note"] = ((alt.get("note") or "") + f"; put on the outer walls of every floor (the top floor "
                           f"{level_id} alone: RMS {fit['rms_m']:.2f} m)").lstrip("; ")
            return alt
    if fit["rms_m"] > cfg["rms_max_m"] or fit["within_m"][0.10] < cfg["share_min"]:
        rec["reason"] = (f"{what} of {plan.get('region_id')} does not fit on the outer walls of "
                         f"{'every floor' if every_floor else level_id} (RMS "
                         f"{fit['rms_m']:.2f} m, {fit['within_m'][0.10]:.0%} of it within 0.10 m; needs "
                         f"{cfg['rms_max_m']:.2f} m along {cfg['share_min']:.0%})")
        return rec
    th = math.radians(fit["rotation_deg"])
    ca, sa = math.cos(th), math.sin(th)
    tx, ty = fit["shift"]

    def place(pts: list) -> list:
        return [[round(ca * x - sa * y + tx, 4) + 0.0, round(sa * x + ca * y + ty, 4) + 0.0] for x, y in pts]

    rec["points"] = place(plan["points"])
    rec["others"] = [dict({k: o.get(k) for k in ("area_m2", "touches_main", "layers", "entities", "hip_lines")},
                          points=place(o["points"])) for o in plan.get("others") or []]
    roof_poly = SPolygon(rec["points"])
    over = roof_poly.exterior.distance(ref.exterior) if roof_poly.contains(ref) else None
    rec["min_overhang_m"] = round(over, 3) if over is not None else None       # the least eaves-to-wall distance
    uncovered = ref.difference(roof_poly).area
    if uncovered > max(cfg["uncovered_max_m2"], cfg["uncovered_max_share"] * ref.area):
        rec["reason"] = (f"placed on the walls, the roof plan's eaves loop leaves {uncovered:.2f} m2 of the outer "
                         f"walls of {level_id} uncovered")
        return rec
    if roof_poly.area > cfg["area_max_ratio"] * ref.area:
        rec["reason"] = (f"the roof plan's eaves loop ({roof_poly.area:.1f} m2) is more than "
                         f"{cfg['area_max_ratio']:g} times the plan of the walls of {level_id} ({ref.area:.1f} m2)")
        return rec
    order = {lv["id"]: float(lv.get("elevation") or 0.0) for lv in levels or []}
    top_z = order.get(level_id)
    under = {lid for lid, z in order.items() if top_z is None or z <= top_z + 1e-6} | {level_id}
    spaces = _space_anchors(site, rooms or [], under)
    far = roof_poly.difference(ref.buffer(cfg["overhang_max_m"], join_style=2))
    lost = []
    for piece in getattr(far, "geoms", [far]):
        if piece.is_empty or piece.area < cfg["piece_min_m2"]:
            continue
        near = sorted({sid for sid, g in spaces if g.distance(piece) <= cfg["space_reach_m"]})
        rec["reaches"].append({"area_m2": round(piece.area, 3), "spaces": near})
        if not near:
            lost.append(piece.area)
    if lost:
        rec["reason"] = (f"placed on the walls, the roof plan's eaves loop reaches more than "
                         f"{cfg['overhang_max_m']:.1f} m past the walls of {level_id} over {sum(lost):.2f} m2 where no "
                         f"balcony, terrace, veranda or porch is drawn")
        return rec
    rec["used"] = True
    rec["note"] = (plan.get("note") or "") + (f"; put on the outer walls of {level_id} by {what} (RMS "
                                              f"{fit['rms_m']:.3f} m, turned {fit['rotation_deg']:.0f} deg)")
    return rec


def roof_frame_guard(roof: Optional[dict], levels: list[dict], sheets: dict) -> Optional[str]:
    """20 Nov 2026 (pre-pod check, R09-10: real09's roof came 6 m low, under its attic floor, and the build raised ten
    slopes for door head room): a roof read from a section whose eaves lie under the floor of the level it covers is a
    frame error, not a roof: it is moved up so its eaves stand at that floor plus their rise over the section's own top
    floor line (none below 0), its eaves, ridge and profile together; the line returned is the conflict to log (None
    when the roof stands right). Mutates ``roof``."""
    if not isinstance(roof, dict):
        return None
    over = next((lv for lv in levels if lv.get("id") == roof.get("over_level_id")), None)
    eaves = roof.get("eaves_height") or {}
    if over is None or over.get("elevation") is None or eaves.get("value") is None:
        return None
    floor = float(over["elevation"])
    if float(eaves["value"]) >= floor - 0.05:
        return None
    rise = ((sheets.get("heights") or {}).get("roof") or {}).get("eaves_rise_m")
    rise = max(0.0, float(rise)) if isinstance(rise, (int, float)) else 0.0
    delta = round(floor + rise - float(eaves["value"]), 3)
    for key in ("eaves_height", "ridge_height"):
        zv = roof.get(key)
        if isinstance(zv, dict) and zv.get("value") is not None:
            roof[key] = dict(zv, value=round(float(zv["value"]) + delta, 3),
                             note=((zv.get("note") + "; ") if zv.get("note") else "") +
                             f"moved {delta:+.2f} m: its eaves stood under the floor of {over['id']}")
    prof = roof.get("profile")
    if isinstance(prof, dict) and prof.get("points"):
        prof["points"] = [[q[0], round(float(q[1]) + delta, 3)] for q in prof["points"]]
    return (f"the section's roof eaves stood at {float(eaves['value']):.2f} m, under the floor of {over['id']} "
            f"({floor:.2f} m): a frame error; the roof is moved {delta:+.2f} m (its eaves {rise:.2f} m over that floor)")


def roof_over_attic(sheets: dict) -> bool:
    """Round S8: the sheets' exterior roof is a roof the section or an elevation draws over an attic (a roof of any type with an
    attic word under its line, review S3): it outranks a terrace plan's title (decision (d); pure)."""
    ex = (sheets.get("exterior") or {}).get("roof")
    return isinstance(ex, dict) and bool(ex.get("roof_over_attic"))


def _vault_fields(roof: dict, ex: dict, top: Optional[dict], walls: Optional[list], shift: Shift,
                  levels: Optional[list] = None) -> None:
    """Round S8: a vault roof's record: the vault (profile in building z), its eaves overhang from the chord and the
    top level's walls along the span axis, its covering (a drawn one, else the region's standing seam, inferred), its
    thickness and decision (in place)."""
    import copy as _copy
    from wenart.sheets import roof_curve as RC

    p = RC.params()
    vault = _copy.deepcopy(ex["vault"])
    roof["vault"] = vault
    roof["decision"] = _copy.deepcopy(ex.get("decision"))
    roof["roof_over_attic"] = bool(ex.get("roof_over_attic"))
    if ex.get("thickness"):
        roof["thickness"] = ex["thickness"]
    axis = vault.get("span_axis")
    vault["overhang_from_chord"] = axis in ("x", "y")      # the builder fits it again to the walls of the build (roof.vault_fit)
    mine = [w for w in walls or [] if top is not None and w.get("level_id") == top["id"]]
    if axis in ("x", "y") and mine:
        k = 0 if axis == "x" else 1

        def reach(ws):
            coords = [float(c[k]) for w in ws for c in (w["start"], w["end"])]
            return max(coords) - min(coords) + max([float(w.get("thickness") or 0.0) for w in ws] or [0.0])   # outer faces

        extent, used = reach(mine), [top["id"]]
        # the vault springs from the storey under the top plan when that storey is wider (an attic set back from the
        # facade under a vault that spans the whole building): its walls are under the vault too, and the vault's chord
        # fits them (the overhang within vault_overhang_max_m)
        below = [lv for lv in levels or [] if not lv.get("base_level_id") and lv["id"] != top["id"]
                 and float(lv.get("elevation") or 0.0) < float(top.get("elevation") or 0.0)]
        under = max(below, key=lambda lv: float(lv.get("elevation") or 0.0)) if below else None
        if under is not None:
            theirs = [w for w in walls or [] if w.get("level_id") == under["id"] and w.get("exterior", True)]
            if theirs and extent < reach(theirs) <= float(vault["chord_m"]) + 1e-6:
                extent, used = reach(theirs), [top["id"], under["id"]]
                roof["footprint_levels"] = list(used)
        ov = (float(vault["chord_m"]) - extent) / 2.0
        if 0.0 <= ov <= p["vault_overhang_max_m"]:
            roof["overhang"] = {"value": round(ov, 3) + 0.0, "method": "derived", "confidence": 0.7,
                                "evidence": list((ex.get("eaves_height") or {}).get("evidence") or [])[:1],
                                "note": f"the vault's chord {vault['chord_m']:.2f} m less the walls' outer extent "
                                        f"{extent:.2f} m along {axis} ({', '.join(used)}), half each side"}
            vault["overhang_m"] = roof["overhang"]["value"]
        else:
            roof["assumed"].append(f"overhang (the vault's chord {vault['chord_m']:.2f} m and the walls' extent "
                                   f"{extent:.2f} m along {axis} give {ov:.2f} m, outside 0 to "
                                   f"{p['vault_overhang_max_m']:.1f} m: the default)")
    if not roof.get("covering"):
        roof["covering_default"], roof["covering_source"] = _vault_covering(), "inferred"
        roof["assumed"].append(f"covering ({roof['covering_default']}: the vault's covering when no drawing names one)")


def _vault_covering() -> str:
    from wenart.sheets import roof_curve as RC

    return str(RC.params()["vault_covering"])


def roof_block(sheets: dict, levels: list[dict], rooms: list[dict], walls: Optional[list[dict]] = None,
               shift: Shift = (0.0, 0.0), site: Optional[dict] = None, terrace: Optional[dict] = None) -> Optional[dict]:
    """The roof over the top level, or None when neither a section nor a plan draws it (the build then makes a flat
    roof over the top level, assumed). 27 Oct 2026: a roof plan's eaves loop becomes the outline when it fits the top
    level's walls (``roof_outline_record``; ``site``: the drawn outdoor spaces a roof may reach over); the record is
    ``roof_plan_outline``."""
    heights = sheets.get("heights") or {}
    hroof = heights.get("roof") or {}
    ex = (sheets.get("exterior") or {}).get("roof")
    base = [lv for lv in levels if not lv.get("base_level_id")]
    top = max(base, key=lambda lv: lv.get("order") or 0) if base else None
    if top is not None and top.get("roof_terrace") and terrace is not None:
        # real10 (1 Nov 2026): a roof terrace floor on top: a flat roof over its stair house only (the terrace is
        # open, its edge a parapet); the section's roof lines are the parapet and the stair house, no pitched roof.
        z = round(float(top["elevation"]) + float(terrace["house_height"]), 3)
        src = terrace["sources"]["house_height"]
        ev = [dict(e) for e in (top.get("evidence") or [])[:1]]
        val = {"value": z, "method": "vector" if src == "level_mark" and ev else "assumed",
               "confidence": 0.9 if src == "level_mark" and ev else 0.0, "evidence": ev if src == "level_mark" else [],
               "note": "the stair house's roof on the roof terrace floor"
                       + (" (the section's level marks)" if src == "level_mark" else " (the level's ceiling height)")}
        return {"type": "flat", "type_source": "roof_plan", "over_level_id": top["id"], "eaves_height": val,
                "ridge_height": dict(val), "pitches_deg": [], "overhang": None, "thickness": None,
                "knee_wall": None, "profile": None, "outline": terrace["outline"], "outline_source": "roof_terrace",
                "break_line": None, "ridge_lines": [], "planes": [], "openings": [], "covering": None,
                "covering_colour": None, "covering_source": None,
                "assumed": [] if src == "level_mark" else ["stair house height (the level's ceiling height)"],
                "evidence": [e for lv in [top] for e in (lv.get("evidence") or [])[:1]],
                "roof_terrace": {"parapet_height": terrace["parapet_height"], "sources": terrace["sources"]},
                "status": "verified" if src == "level_mark" else "assumed"}
    if not ex and not hroof.get("eaves_z"):
        return None
    assumed = list((ex or {}).get("assumed") or [])
    profile = None
    axis = heights.get("cut_axis")
    if hroof.get("profile"):
        # s runs from the building's min outer wall face along the axis: the core's frame already (no shift).
        profile = {"region_id": (heights.get("section_regions") or [None])[0], "cut_axis": axis,
                   "points": [[p[0], p[1]] for p in hroof["profile"]], "method": "vector"}
        if heights.get("cut_at") is not None and axis in ("x", "y"):
            # 28 Nov 2026 (round 5b4): the section registered to the plan by its cut line: where it cuts (the sheets
            # frame less the shift across the axis; a skewed line's ends moved), for the roof's section judgement
            k = 0 if axis == "y" else 1
            profile["cut"] = {"at": round(float(heights["cut_at"]) - float(shift[k]), 4) + 0.0,
                              "flipped": heights.get("flipped")}
            if heights.get("cut_line"):
                profile["cut"]["line"] = moved(heights["cut_line"], shift)
    # A ridge read from the section: its position along the cut axis is a profile s (no shift); its ends come from
    # the roof outline (the sheets frame: shifted).
    across = (0.0, shift[1]) if axis == "x" else (shift[0], 0.0) if axis == "y" else shift
    roof = {"type": (ex or {}).get("type") or "other", "type_source": (ex or {}).get("type_source") or "assumed",
            "over_level_id": top["id"] if top else None,
            # 27 Nov 2026 (audit fix round 4, R07 c): a roof plan's own marks (the roof it draws) outrank the section's
            # profile heights when the roof plan gave the roof
            "eaves_height": (ex or {}).get("eaves_height") or hroof.get("eaves_z"),
            "ridge_height": (ex or {}).get("ridge_height") or hroof.get("ridge_z"),
            "pitches_deg": list((ex or {}).get("pitches_deg") or hroof.get("pitches_deg") or []),
            "overhang": hroof.get("overhang"),
            "thickness": hroof.get("thickness"), "knee_wall": hroof.get("knee_wall"), "profile": profile,
            "outline": moved((ex or {}).get("outline"), shift),
            "break_line": moved((ex or {}).get("break_line"), shift),
            "ridge_lines": [moved(r, across) for r in (ex or {}).get("ridge_lines") or []], "planes": [],
            "openings": [],
            "covering": (ex or {}).get("covering"), "covering_colour": None,
            "covering_source": (ex or {}).get("covering_source") if (ex or {}).get("covering") else None,
            "assumed": assumed, "evidence": list((ex or {}).get("evidence") or [])}
    if (ex or {}).get("type") == "vault" and isinstance((ex or {}).get("vault"), dict):
        _vault_fields(roof, ex, top, walls, shift, levels)
    elif (ex or {}).get("roof_over_attic"):
        roof["roof_over_attic"], roof["attic_words"] = True, list(ex.get("attic_words") or [])[:6]
        roof["assumed"].append("the roof is over an attic: " + ", ".join(w["text"] for w in roof["attic_words"][:2]) + " under its line")
    if (ex or {}).get("hip_ends"):
        # 30 Nov 2026 (the round 5c-B review, follow-up c): the ends the roof plan draws hipped, for the build
        roof["hip_ends"] = list(ex["hip_ends"])
        roof["hip_ends_source"] = dict(ex.get("hip_ends_source") or {})
    if not ex:
        roof["assumed"].append("roof type (no roof plan, elevation or plan roof lines)")
    why_not = None
    plan = (ex or {}).get("plan_outline")
    if isinstance(plan, dict) and plan.get("points") and top is not None:
        # 27 Oct 2026: the roof plan's own outline (its eaves loop, the balcony or porch it reaches over), put on the
        # top level's walls; the drawn outline of the top plan (roof_from_plan) stays first
        rec = roof_outline_record(plan, walls or [], top["id"], site, rooms, _value_of(hroof.get("overhang")), levels)
        roof["roof_plan_outline"] = rec
        if roof["outline"] is None and rec["used"]:
            roof["outline"], roof["outline_source"] = rec["points"], "roof_plan"
            roof["evidence"] = list(roof["evidence"]) + rec["evidence"]
        elif roof["outline"] is None:
            why_not = rec["reason"]
    elif (ex or {}).get("plan_outline_note"):
        why_not = ex["plan_outline_note"]
        roof["roof_plan_outline"] = {"region_id": None, "used": False, "reason": why_not, "points": None,
                                     "others": [], "evidence": []}
    if roof["outline"] is None:
        roof["assumed"].append("outline (the outer walls + overhang)" + (f": {why_not}" if why_not else ""))
    for r in rooms:
        if top is not None and r["level_id"] == top["id"] and r.get("room_type") == "balcony":
            polygon, parapets = terrace_opening(r, [w for w in walls or [] if w["level_id"] == top["id"]],
                                                roof["outline"])
            roof["openings"].append({"id": f"ro_{len(roof['openings']) + 1:03d}", "kind": "terrace", "room_id": r["id"],
                                     "polygon": polygon,
                                     "parapet_height": {"value": None, "method": "assumed", "confidence": 0.0,
                                                        "evidence": [], "note": "not drawn"},
                                     "parapet_wall_ids": parapets, "source": "derived"})
    if not roof["evidence"]:
        roof["evidence"] = [e for k in ("eaves_z", "ridge_z") for e in (hroof.get(k) or {}).get("evidence") or []][:2]
    roof["status"] = "verified" if ex and roof["type_source"] != "assumed" else "assumed"
    return roof


ROOF_TERRACE_PARAPET_M = 1.10      # real10: a roof terrace's parapet when no mark gives it (assumed)
# 4 Nov 2026 (real10, user: "Too much wall on top a little wall with handrails should have been enough"): a roof
# terrace's parapet is a low wall with a handrail on it up to the guard height (the section's mark or more)
PARAPET_LOW_M = 0.50               # the low wall ...
GUARD_TOP_M = 1.10                 # ... and the top of the handrail on it, at least


def _guarded(w: dict, top_m: float, source: str) -> None:
    """A parapet wall as a ``PARAPET_LOW_M`` low wall with a handrail on it to ``top_m`` (``guard``)."""
    w["height"] = round(min(float(w.get("height") or PARAPET_LOW_M), PARAPET_LOW_M), 3)
    w["guard"] = {"top_m": round(max(float(top_m), GUARD_TOP_M), 3), "kind": "handrail", "source": source}
HOUSE_REACH_M = 0.40               # a wall within this of the top level's rooms belongs to the stair house


def roof_terrace(b: dict, sheets: dict, warn, shift: Optional[Shift] = None) -> Optional[dict]:
    """real10 (1 Nov 2026): the top level is a roof terrace floor (``roof_terrace``): its rooms (the stair house:
    stair, lift, machine room) keep full walls under a flat roof at the stair house's height; every other wall of
    the level stands on the terrace's edge: a parapet (``height`` = the section's parapet mark, else
    ``ROOF_TERRACE_PARAPET_M`` assumed; ``parapet: true``). Returns ``{"level_id", "outline", "house_height",
    "parapet_height", "sources"}`` for the roof, or None."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    top = next((lv for lv in b.get("levels") or [] if lv.get("roof_terrace") and not lv.get("base_level_id")), None)
    if top is None:
        return None
    if roof_over_attic(sheets):
        # round S8 (14 Dec 2026, decision (d) of the roof type): the section or an elevation shows a roof over an attic:
        # the terrace plan of the top storey says that its terrace is open, never that the roof is flat; the roof is
        # built over the storey (``roof_block``), its walls stay the plan's walls (no parapet conversion)
        warn(f"roof terrace {top['id']}: the drawings show a roof over an attic "
             f"({(sheets.get('exterior') or {}).get('roof', {}).get('decision', {}).get('reason', 'a curved roof')}): "
             f"the storey keeps its walls, the roof is built over it, not a flat roof over the stair house")
        top["roof_terrace_overridden"] = {"rule": "roof_over_attic", "reason": "the section or an elevation draws the roof over an attic"}
        return None
    rt = (sheets.get("heights") or {}).get("roof_terrace") or {}
    rooms = [Polygon(r["polygon"]) for r in b.get("rooms") or [] if r["level_id"] == top["id"]
             and len(r.get("polygon") or []) >= 3]
    house = unary_union([r.buffer(HOUSE_REACH_M, join_style=2) for r in rooms]) if rooms else None
    parapet = rt.get("parapet_height")
    house_h = rt.get("house_height")
    n_par = 0
    for w in b.get("walls") or []:
        if w["level_id"] != top["id"]:
            continue
        if house is not None and LineString([w["start"], w["end"]]).within(house):
            if house_h is not None:
                w["height"] = round(float(house_h), 3)
            continue
        w["height"] = round(float(parapet if parapet is not None else ROOF_TERRACE_PARAPET_M), 3)
        w["parapet"] = True
        _guarded(w, w["height"], "section mark" if parapet is not None else "assumed")
        n_par += 1
    # 27 Nov 2026 (audit fix round 5b, R23): the terrace's own drawn edge ring (any layer) gives its slab, its rooms and
    # its parapets; the floor below's outline only where the plan draws no ring
    ring = drawn_ring(b, sheets, top, rooms, warn, shift)
    # 4 Nov 2026 (real10, user: "If nothing is built in the last floor roof etc, putting a bit parapet would be nice so
    # people on the last floor can walk safely"): the terrace plan drew only three short parapet pieces, the edge stood
    # open; where no wall of the top level stands on the edge of the floor below, a parapet is inferred along it
    edge = _edge_parapets(b, top, float(parapet if parapet is not None else ROOF_TERRACE_PARAPET_M),
                          "section mark" if parapet is not None else "assumed", ring=ring)
    if house_h is not None:
        top["ceiling_height"] = round(float(house_h), 3)
        top["ceiling_height_source"] = "section"
    outline = None
    if house is not None and not house.is_empty:
        main = max(getattr(house, "geoms", [house]), key=lambda g: g.area)
        shrunk = main.buffer(-HOUSE_REACH_M + 0.15, join_style=2)        # to the house walls' outer faces
        main = shrunk if not shrunk.is_empty else main
        outline = [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in list(main.exterior.coords)[:-1]]
    sources = {"parapet_height": "level_mark" if parapet is not None else "assumed",
               "house_height": "level_mark" if house_h is not None else "assumed"}
    n_terr = terrace_rooms(b, top)
    if n_terr:
        warn(f"roof terrace {top['id']}: the terrace round the stair house is {n_terr} outdoor room(s) 'Teras' "
             f"(balcony type, inferred: the plan titles a roof terrace floor and draws no room there)")
    if edge:
        where = "its drawn edge ring" if ring is not None else "the outer walls of the floor below"
        warn(f"roof terrace {top['id']}: {edge} parapet piece(s) inferred along the terrace's open edge ({where}), "
             f"{parapet if parapet is not None else ROOF_TERRACE_PARAPET_M:.2f} m high, so the terrace is safe to walk "
             f"on")
    warn(f"roof terrace {top['id']}: {n_par} wall(s) on the terrace's edge are parapets "
         f"{parapet if parapet is not None else ROOF_TERRACE_PARAPET_M:.2f} m high "
         f"({'section mark' if parapet is not None else 'assumed'}); the stair house "
         f"({len(rooms)} room(s)) keeps full walls under a flat roof"
         + (f" {house_h:.2f} m above the terrace (section mark)" if house_h is not None else ""))
    return {"level_id": top["id"], "outline": outline,
            "house_height": float(house_h) if house_h is not None else float(top["ceiling_height"]),
            "parapet_height": float(parapet if parapet is not None else ROOF_TERRACE_PARAPET_M), "sources": sources}


TERRACE_MIN_M2 = 4.0               # 24 Nov 2026: a roof terrace's open floor this large is an outdoor room
TERRACE_PIECE_MIN_M2 = 1.0


def terrace_rooms(b: dict, top: dict) -> int:
    """24 Nov 2026 (review of f706c8a1: real10's roof terrace was a bare slab with no room, so no finish): the floor
    of a roof terrace level outside its rooms (its slab's outline less the stair house and its walls) is outdoor room(s)
    'Teras' of the balcony type, inferred; a ring round the stair house is cut in two through the house (a room is a
    simple outline). Returns how many rooms it added (pure apart from the building)."""
    from shapely.geometry import LineString
    from shapely.ops import split, unary_union

    slab = next((sl for sl in b.get("slabs") or [] if sl.get("above_level_id") == top["id"] and not sl.get("variants")
                 and len(sl.get("outline") or []) >= 3), None)
    if slab is None:
        return 0
    floor = Polygon(slab["outline"]).buffer(0)
    mine = [r for r in b.get("rooms") or [] if r.get("level_id") == top["id"] and len(r.get("polygon") or []) >= 3]
    if any(r.get("room_type") == "balcony" for r in mine):
        return 0
    taken = unary_union([Polygon(r["polygon"]).buffer(0.15, join_style=2) for r in mine]) if mine else None
    free = floor.difference(taken) if taken is not None else floor
    if free.is_empty or free.area < TERRACE_MIN_M2:
        return 0
    pieces = []
    for g in getattr(free, "geoms", [free]):
        if g.geom_type != "Polygon":
            continue
        todo = [g]
        while todo:
            q = todo.pop()
            if not q.interiors:
                pieces.append(q)
                continue
            cx = q.interiors[0].centroid.x
            y0, y1 = q.bounds[1] - 1.0, q.bounds[3] + 1.0
            todo.extend(x for x in split(q, LineString([(cx, y0), (cx, y1)])).geoms if x.geom_type == "Polygon")
    pieces = [q for q in pieces if q.area >= TERRACE_PIECE_MIN_M2]
    ev = B.evidence(top["evidence"][0]["file"] if top.get("evidence") else "", "inferred", 0.7,
                    entity=f"outline of slab {slab['id']} less the rooms of {top['id']}",
                    region_id=top.get("region_id"), rule="roof_terrace_floor")
    for k, q in enumerate(sorted(pieces, key=lambda x: -x.area)):
        rid = f"r_{top['id']}_teras" + (f"_{k + 1}" if k else "")
        b.setdefault("rooms", []).append({
            "id": rid, "level_id": top["id"], "label": "Teras", "label_raw": None, "room_type": "balcony",
            "polygon": [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in list(q.exterior.coords)[:-1]],
            "area_computed": round(q.area, 3), "area_label": None, "has_documented_furniture": False,
            "style_override": None, "status": "unverified", "evidence": [dict(ev)], "inferred": True,
            "type_reason": "the floor of a roof terrace level outside its rooms (the plan titles a roof terrace "
                           "floor)"})
    return len(pieces)


EDGE_PARAPET_MIN_M = 0.30          # an open stretch of the terrace's edge shorter than this needs no parapet piece
EDGE_COVERED_M = 0.30              # a top-level wall this close to the edge already stands on it
EDGE_PARAPET_T_M = 0.20            # an inferred parapet's thickness (at most the outer walls')
EDGE_SIMPLIFY_M = 0.05             # the edge's jogs from outer walls of different thickness are straightened this much
EDGE_CORNER_MIN_M = 0.05           # a whole edge of the outline this short still gets its piece (the corners stay closed)
EDGE_PARALLEL_DEG = 10.0           # 28 Nov 2026 (round 5b3, C9): a drawn parapet covers the edge pieces parallel to it


def _parallel(e1, e2, tol_deg: float = EDGE_PARALLEL_DEG) -> bool:
    """Two segments run parallel within ``tol_deg`` (pure)."""
    a1 = math.atan2(e1[1][1] - e1[0][1], e1[1][0] - e1[0][0])
    a2 = math.atan2(e2[1][1] - e2[0][1], e2[1][0] - e2[0][0])
    d = abs(math.degrees(a1 - a2)) % 180.0
    return min(d, 180.0 - d) <= tol_deg


def _edge_parapets(b: dict, top: dict, height: float, source: str, ring: Optional[dict] = None) -> int:
    """4 Nov 2026: parapet walls (``parapet: true``, inferred) along the open stretches of a roof terrace's edge: the
    centre line of the outer walls of the highest level below that has walls, less where a wall of the top level
    stands within ``EDGE_COVERED_M``. 27 Nov 2026 (round 5b, R23): with the terrace's drawn edge ring (``drawn_ring``)
    the parapets stand on the ring, half its drawn thickness inside its outer face. Returns the number of pieces added
    to ``b["walls"]``."""
    import statistics
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    if ring is not None:
        t_out = float(ring.get("thickness") or EDGE_PARAPET_T_M)
        drawn_poly = ring.get("drawn_polygon") or ring["polygon"]
        edge_ring = drawn_poly.buffer(-t_out / 2.0, join_style=2)
        # 28 Nov 2026 (fix-up, GENERAL-6): a ring with no drawn inner face gives the parapets' line, not their
        # thickness: those parapets stay inferred. 28 Nov 2026 (round 5b2, SLABSOUT2-7): the parapets stand on the
        # drawn ring (round its recess too); where the floor below's outline was kept over a closed room the kept
        # part's outer edges get parapets labelled inferred (the RING-1 reason), never drawn
        n = _parapet_pieces(b, top, edge_ring, t_out, height, source, drawn=bool(ring.get("thickness")),
                            on_ring=True) if not edge_ring.is_empty else 0
        if ring.get("drawn_polygon") is not None:
            # 28 Nov 2026 (round 5b3, C9: a band round the whole drawn ring also took 0.5 m off both ends of the kept
            # edge, at the recess sides): only where the kept edge runs along a drawn parapet is it covered
            grown = ring["polygon"].buffer(-t_out / 2.0, join_style=2)
            if not grown.is_empty:
                n += _parapet_pieces(b, top, grown, t_out, height, source, start=n, along=drawn_poly,
                                     why=f"the edge of the floor below's outline kept over "
                                         f"{', '.join(r for r, _a in ring.get('kept_below') or [])} (RING-1): inferred")
        return n
    below = []
    for lv in sorted((lv for lv in b.get("levels") or [] if lv.get("order") is not None
                      and lv["order"] < (top.get("order") or 0)), key=lambda lv: -lv["order"]):
        below = [w for w in b.get("walls") or [] if w["level_id"] == lv["id"] and w["start"] != w["end"]]
        if below:
            break
    if not below:
        return 0
    u = unary_union([LineString([w["start"], w["end"]]).buffer(float(w.get("thickness") or 0.2) / 2.0, cap_style=2,
                                                                 join_style=2) for w in below])
    u = u.buffer(0.02, join_style=2).buffer(-0.02, join_style=2)
    parts = [g for g in getattr(u, "geoms", [u]) if not g.is_empty]
    if not parts:
        return 0
    filled = Polygon(max(parts, key=lambda g: Polygon(g.exterior).area).exterior)
    outer = [float(w["thickness"]) for w in below if w.get("exterior") and w.get("thickness")]
    t_out = statistics.median(outer) if outer else 0.25
    ring = filled.buffer(-t_out / 2.0, join_style=2)
    if ring.is_empty:
        return 0
    return _parapet_pieces(b, top, ring, t_out, height, source)


def _parapet_pieces(b: dict, top: dict, ring, t_out: float, height: float, source: str, drawn: bool = False,
                    on_ring: bool = False, start: int = 0, along=None, why: Optional[str] = None) -> int:
    """The parapet pieces of ``_edge_parapets`` along ``ring`` (its centre line), where no wall of the top level stands
    within ``EDGE_COVERED_M``. ``on_ring``: the line is the terrace's drawn edge ring (rule ``roof_terrace_ring``);
    ``drawn``: its thickness is drawn too (a double line: vector, verified), else the parapet stays inferred
    (28 Nov 2026, fix-up GENERAL-6). 28 Nov 2026 (round 5b3, C9): ``along``, the drawn ring's outer face: a piece of
    ``ring`` running along one of its edges (parallel within ``EDGE_PARALLEL_DEG``, up to the edge's end) is already
    built; a piece meeting it across (a recess side) runs on to it. 28 Nov 2026 (round 5b4, M4: a ring drawn 0.3-0.55 m
    inside the kept outline got a second, inferred parapet 20 cm beside the drawn one): within the band the old rule
    used, ``EDGE_COVERED_M`` plus the parapet's thickness from the outer face."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    ring = max(getattr(ring, "geoms", [ring]), key=lambda g: g.area).simplify(EDGE_SIMPLIFY_M)
    own = [LineString([w["start"], w["end"]]) for w in b.get("walls") or []
           if w["level_id"] == top["id"] and w["start"] != w["end"]
           and not (along is not None and w.get("rule") == "roof_terrace_ring")]   # the drawn ring's: ``along``
    covered = unary_union([ln.buffer(EDGE_COVERED_M) for ln in own]) if own else None
    drawn_edges = []
    if along is not None and not along.is_empty:
        g = max(getattr(along, "geoms", [along]), key=lambda x: x.area).simplify(EDGE_SIMPLIFY_M)
        q = list(g.exterior.coords)
        drawn_edges = [(p0, p1) for p0, p1 in zip(q, q[1:]) if math.dist(p0, p1) > 1e-9]
    pts = list(ring.exterior.coords)
    n = start
    for a, c in zip(pts, pts[1:]):
        seg = LineString([a, c])
        cov = covered
        par = [LineString(e).buffer(EDGE_COVERED_M + t_out, cap_style=2) for e in drawn_edges if _parallel((a, c), e)]
        if par:
            cov = unary_union(par + ([cov] if cov is not None else []))
        rest = seg.difference(cov) if cov is not None else seg
        whole = abs(rest.length - seg.length) < 1e-6
        for piece in getattr(rest, "geoms", [rest]):
            # a whole edge of the ring keeps the parapet closed round its corners; a stretch left between walls of the
            # top level needs ``EDGE_PARAPET_MIN_M``
            if piece.is_empty or piece.length < (EDGE_CORNER_MIN_M if whole else EDGE_PARAPET_MIN_M):
                continue
            (x0, y0), (x1, y1) = piece.coords[0], piece.coords[-1]
            n += 1
            b["walls"].append({
                "id": f"w_{top['id']}_edge_parapet_{n:03d}", "level_id": top["id"],
                "start": [round(x0, 4) + 0.0, round(y0, 4) + 0.0], "end": [round(x1, 4) + 0.0, round(y1, 4) + 0.0],
                "thickness": round(min(t_out, EDGE_PARAPET_T_M), 3), "height": round(min(height, PARAPET_LOW_M), 3),
                "exterior": True,
                # 19 Nov 2026 (review A3, OA3-14: RC5 counted these as major walls on no drawn line): inferred
                "status": "unverified", "parapet": True, "inferred": True,
                "guard": {"top_m": round(max(float(height), GUARD_TOP_M), 3), "kind": "handrail", "source": source},
                "evidence": [B.evidence("building.json", "inferred", 0.6, rule="roof_terrace_edge_parapet",
                                        text=(why if why else
                                              f"the terrace's drawn edge ring stands open there (no wall read on it)"
                                              if on_ring else "the terrace's edge over the outer walls of the floor "
                                                            "below stands open")
                                        + f": a {min(height, PARAPET_LOW_M):.2f} m low wall with a handrail to "
                                          f"{max(height, GUARD_TOP_M):.2f} m ({source}) so the terrace is safe to "
                                          f"walk on")]})
            if why:
                b["walls"][-1]["rule"] = "roof_terrace_ring_kept"
            if on_ring:
                b["walls"][-1]["rule"] = "roof_terrace_ring"
            if drawn:
                b["walls"][-1]["evidence"][0]["method"] = "vector"
                b["walls"][-1]["status"] = "verified"
    return n - start


RING_DIFF_M2 = 0.5                 # 27 Nov 2026 (round 5b, R23): the floor below's outline and the drawn ring differ
OPEN_BELOW_WORDS = ("ISIK", "AYDINLIK", "HAVA BACA", "LIGHT WELL", "LICHTHOF", "SAFT", "SHAFT", "BOSLUK", "GALERI")


def _frame_shift_of(b: dict, sheets: dict, region_id: Optional[str]) -> tuple[float, float]:
    """The sheets -> building frame shift (building = sheets - shift) of a region: its sheets transform's offset less
    its page's in the building JSON (pure)."""
    reg = next((r for r in sheets.get("regions") or [] if r.get("id") == region_id), None)
    tf_s = (reg or {}).get("transform_to_building")
    for doc in b.get("documents") or []:
        for pg in doc.get("pages") or []:
            tf_b = pg.get("transform_to_building")
            if pg.get("region_id") == region_id and tf_s and tf_b:
                return (round(float(tf_s[2]) - float(tf_b[2]), 6), round(float(tf_s[5]) - float(tf_b[5]), 6))
    return (0.0, 0.0)


def drawn_ring(b: dict, sheets: dict, top: dict, rooms: list, warn, shift: Optional[Shift] = None) -> Optional[dict]:
    """27 Nov 2026 (audit fix round 5b, R23): the roof terrace's own drawn edge ring (``terrace_ring.choose`` on the
    rings its plan's lines close, any layer: around the stair house, within ``terrace_ring.NEAR_M`` of the outline of the
    floor below along most of its length) becomes the outline of the slab under the terrace level (its slots and
    recesses stay open: the light well is covered but for its drawn slot, the stair recess stays open); a difference to
    the floor below's outline over ``RING_DIFF_M2`` is listed. Returns the ring record, or None (then the floor below's
    outline stays, as before)."""
    from wenart.levels import model as LMO
    from wenart.sheets import terrace_ring as TRG
    lv_s = next((lv for lv in sheets.get("levels") or [] if lv.get("id") == top["id"]), None)
    cands = (lv_s or {}).get("edge_rings") or []
    if not cands:
        return None
    ordered = sorted((lv for lv in b.get("levels") or [] if not lv.get("base_level_id")),
                     key=lambda lv: float(lv.get("elevation") or 0.0))
    i = next((k for k, lv in enumerate(ordered) if lv["id"] == top["id"]), 0)
    below = ordered[i - 1] if i > 0 else None
    pts = LMO.level_outline(b, below["id"]) if below is not None else None
    below_poly = Polygon(pts).buffer(0) if pts and len(pts) >= 3 else None
    core = [tuple(r.representative_point().coords[0]) for r in rooms]
    ring = TRG.choose(cands, below_poly, core, shift if shift is not None else
                      _frame_shift_of(b, sheets, top.get("region_id")))
    if ring is None:
        warn(f"roof terrace {top['id']}: {len(cands)} drawn ring(s) on its plan, none around the stair house along the "
             f"floor below's outline: the terrace takes the floor below's outline")
        return None
    slab = next((sl for sl in b.get("slabs") or [] if sl.get("above_level_id") == top["id"] and not sl.get("variants")),
                None)
    poly = ring["polygon"]
    # 28 Nov 2026 (fix-up, RING-1): what the ring leaves out of the floor below's outline may be open only over a void,
    # a light well, a shaft, a stair (its drawn recess) or outside the walls; over any other room the old outline stays
    # there and the room is a finding
    if slab is not None and len(slab.get("outline") or []) >= 3 and below is not None:
        from shapely.ops import unary_union
        old0 = Polygon(slab["outline"]).buffer(0)
        left = old0.difference(poly.buffer(0.01))
        keep, kept_rooms = [], []
        for part in [g for g in getattr(left, "geoms", [left]) if g.geom_type == "Polygon" and g.area >= 0.3]:
            bad = []
            for r in b.get("rooms") or []:
                if r.get("level_id") != below["id"] or len(r.get("polygon") or []) < 3:
                    continue
                rp = Polygon(r["polygon"]).buffer(0)
                a = rp.intersection(part).area
                if a < 0.1:
                    continue
                label = B.fold_ascii(str(r.get("label_raw") or r.get("label") or "")).upper()
                open_ok = r.get("room_type") in ("shaft", "stair") or B.is_void_label(r.get("label_raw")) or \
                    B.is_void_label(r.get("label")) or any(w in label for w in OPEN_BELOW_WORDS)
                if not open_ok:
                    bad.append((r["id"], round(a, 2)))
            if bad:
                keep.append(part)
                kept_rooms.extend(bad)
        if keep:
            grown = unary_union([poly.buffer(0.03, join_style=2)] + [k.buffer(0.03, join_style=2) for k in keep]) \
                .buffer(-0.03, join_style=2)
            if grown.geom_type == "MultiPolygon":
                grown = max(grown.geoms, key=lambda g: g.area)
            if grown.geom_type == "Polygon":
                poly = grown
                ring = dict(ring, polygon=poly, kept_below=kept_rooms, drawn_polygon=ring["polygon"])
            for rid, a in kept_rooms:
                warn(f"roof terrace {top['id']}: its drawn edge ring would leave {a:.2f} m2 of {rid} of {below['id']} "
                     f"open to the sky: the floor below's outline is kept there (a finding: the ring or the room is "
                     f"misread)")
    if slab is not None:
        old = Polygon(slab.get("outline") or []).buffer(0) if len(slab.get("outline") or []) >= 3 else None
        diff = old.symmetric_difference(poly).area if old is not None else poly.area
        slab["outline"] = [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in list(poly.exterior.coords)[:-1]]
        slab["outline_source"] = "roof_terrace_ring"
        slab.setdefault("evidence", []).append(B.evidence(
            top["evidence"][0]["file"] if top.get("evidence") else "", "vector", 0.9,
            entity=f"the closed ring on layer '{ring['layer']}'", region_id=top.get("region_id"),
            rule="roof_terrace_ring"))
        # the stair openings of the slab stay; any part of them outside the drawn ring is no floor anyway
        if diff > RING_DIFF_M2:
            warn(f"roof terrace {top['id']}: its drawn edge ring (layer '{ring['layer']}', {poly.area:.1f} m2, "
                 f"{ring['near_share'] * 100:.0f} % of it along the floor below's outline) and the floor below's "
                 f"outline differ by {diff:.1f} m2: the drawn ring is the terrace's slab (listed)")
    warn(f"roof terrace {top['id']}: the slab, the terrace rooms and the parapets follow its drawn edge ring on layer "
         f"'{ring['layer']}'" + (f" (a double line, {ring['thickness']:.2f} m)" if ring.get("thickness") else ""))
    return ring


def _value_of(entry) -> Optional[float]:
    v = entry.get("value") if isinstance(entry, dict) else entry
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def near_axis_polygon(pts: list) -> bool:
    """True when every edge of the closed ring ``pts`` runs within ``walls.ANGLED_DEG`` of an axis of the plan (pure): the
    edges the near-axis walls of round S2 (a facade 0.7 deg off) make of a room that lies along them; the exact test of
    ``terrace_opening`` (1e-6) no longer holds for such a room."""
    import math

    from wenart.ingest.generic import walls as GW
    for p, q in zip(pts, pts[1:] + pts[:1]):
        dx, dy = abs(q[0] - p[0]), abs(q[1] - p[1])
        if dx + dy <= 1e-9:
            continue
        if math.degrees(math.atan2(min(dx, dy), max(dx, dy))) > GW.ANGLED_DEG:
            return False
    return True


def near_axis_opening(pts: list, walls: list, reach_of) -> list:
    """The room ring ``pts`` with its vertices that lie along a bounding wall moved across it (pure): a wall *bounds* the
    room when every vertex lies on one side of its line (within 2 cm) and some vertices are within ``reach_of(wall)`` of
    it; those vertices move along the wall's own normal to its centre line (an inner wall) or its outer face (an exterior
    wall: the parapet stands on it), so the opening covers the wall's span however slanted it is. A wall that cuts the
    room (vertices on both sides: an inner edge) is not crossed."""
    import math

    shifts = [[0.0, 0.0] for _ in pts]
    for w in walls:
        (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
        length = math.hypot(x1 - x0, y1 - y0)
        if length <= 1e-9:
            continue
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        nx, ny = -uy, ux
        d = [((px - x0) * nx + (py - y0) * ny) for px, py in pts]
        t = [((px - x0) * ux + (py - y0) * uy) for px, py in pts]
        reach = reach_of(w)
        if not (all(v >= -0.02 for v in d) or all(v <= 0.02 for v in d)):
            continue
        sign = 1.0 if sum(d) >= 0 else -1.0                  # the room lies on this side of the wall
        for k, (dk, tk) in enumerate(zip(d, t)):
            if abs(dk) <= reach and -reach <= tk <= length + reach:
                over = abs(dk) + (w["thickness"] / 2.0 if w.get("exterior") else 0.0)
                shifts[k][0] -= sign * nx * over
                shifts[k][1] -= sign * ny * over
    return [[round(px + sx, 4) + 0.0, round(py + sy, 4) + 0.0] for (px, py), (sx, sy) in zip(pts, shifts)]


def terrace_opening(room: dict, walls: list[dict], outline: Optional[list]) -> tuple[list, list]:
    """A roof terrace's opening in the roof (§1.6b row 13): the room's box grown over the walls around it, to the roof
    outline across an exterior wall (its parapet) and to the centre line of an inner wall; ``(polygon,
    parapet_wall_ids)``. A room with only axis-parallel edges that is not a rectangle (real02's L-shaped terraces) moves
    the vertices on its box sides the same way (a wall along an inner edge is not crossed); any other room keeps its
    polygon (the parapets still listed)."""
    from shapely.geometry import LineString
    poly = Polygon(room["polygon"])
    b = list(poly.bounds)
    rect = abs(poly.area - (b[2] - b[0]) * (b[3] - b[1])) <= 0.01 * max(poly.area, 1e-9)
    pts = [tuple(p) for p in room["polygon"]]
    rectilinear = all(abs(p[0] - q[0]) <= 1e-6 or abs(p[1] - q[1]) <= 1e-6 for p, q in zip(pts, pts[1:] + pts[:1]))
    ob = None
    if outline:
        xs, ys = [p[0] for p in outline], [p[1] for p in outline]
        ob = (min(xs), min(ys), max(xs), max(ys))
    parapets = []
    grown = list(b)
    for w in walls:
        line = LineString([w["start"], w["end"]])
        reach = w["thickness"] / 2.0 + 0.05
        if line.distance(poly.exterior) > reach or line.intersection(poly.buffer(reach)).length < 0.5:
            continue
        (x0, y0), (x1, y1) = w["start"], w["end"]
        vertical = abs(x1 - x0) < abs(y1 - y0)
        c = (x0 + x1) / 2.0 if vertical else (y0 + y1) / 2.0
        if rect:
            side = (0 if c < b[0] + 1e-9 or abs(c - b[0]) <= reach else 2) if vertical else \
                (1 if c < b[1] + 1e-9 or abs(c - b[1]) <= reach else 3)
        else:
            lo, hi = (0, 2) if vertical else (1, 3)
            side = lo if abs(c - b[lo]) <= reach else hi if abs(c - b[hi]) <= reach else None
        if w.get("exterior"):
            parapets.append(w["id"])
        if side is None:
            continue                                     # a wall along an inner edge of the room: not crossed
        if w.get("exterior"):
            if ob is not None:
                grown[side] = ob[side]
            else:
                grown[side] = c - w["thickness"] / 2.0 if side in (0, 1) else c + w["thickness"] / 2.0
        else:
            grown[side] = c
    if not rect:
        if not rectilinear:
            if near_axis_polygon(pts):
                # 13 Dec 2026 (S2 review pass 4, real17's street terrace beside a 0.72 deg facade wall): edges within the
                # near-axis angle S2 builds walls at are axis edges; the opening grows over each wall that bounds the room
                return near_axis_opening(pts, walls, reach_of=lambda w: w["thickness"] / 2.0 + 0.05), parapets
            return [list(p) for p in room["polygon"]], parapets

        def moved(v, lo, hi):
            return grown[lo] if abs(v - b[lo]) <= 1e-6 else grown[hi] if abs(v - b[hi]) <= 1e-6 else v

        return [[round(moved(x, 0, 2), 4) + 0.0, round(moved(y, 1, 3), 4) + 0.0] for x, y in pts], parapets
    x0, y0, x1, y1 = (round(v, 4) + 0.0 for v in grown)
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], parapets


# ----------------------------------------------------------------------------------------------------------------
# Facade
# ----------------------------------------------------------------------------------------------------------------

def _outward_deg(wall: dict, union) -> Optional[float]:
    """The outward normal of an exterior wall (degrees ccw from +X): the side of its centre line outside the level's
    outer outline."""
    import math
    (x0, y0), (x1, y1) = wall["start"], wall["end"]
    length = math.hypot(x1 - x0, y1 - y0)
    if length <= 0 or union is None:
        return None
    nx, ny = -(y1 - y0) / length, (x1 - x0) / length
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    reach = wall["thickness"] / 2.0 + 0.05
    filled = Polygon(union.exterior) if getattr(union, "geom_type", None) == "Polygon" else None
    if filled is None:
        return None
    for sign in (1.0, -1.0):
        if not filled.contains(Point(mx + sign * nx * reach, my + sign * ny * reach)):
            return math.degrees(math.atan2(sign * ny, sign * nx)) % 360.0
    return None


def _angle_gap(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def plan_check(seen: dict, north_deg: Optional[float], levels: list[dict], walls: list[dict], openings: list[dict],
               unions: dict) -> Optional[dict]:
    """Openings on the plans' exterior walls facing the elevation's side (base levels) against the ones the
    elevation draws: ``{matched, missing (on the plans only), extra (on the elevation only), plan_windows,
    plan_doors}`` by count per kind; None when the side cannot be placed (a compass side without a north)."""
    normal = EX.normal_deg(seen.get("side"), north_deg)
    if normal is None:
        return None
    base = {lv["id"] for lv in levels if not lv.get("base_level_id")}
    facing = {}
    for w in walls:
        if w["level_id"] in base and w.get("exterior"):
            out = _outward_deg(w, unions.get(w["level_id"]))
            if out is not None and _angle_gap(out, normal) <= SIDE_ANGLE_DEG:
                facing[w["id"]] = w
    plan = {"window": 0, "door": 0}
    floor = {lv["id"]: lv["elevation"] for lv in levels}
    grounds = [g["z"]["value"] for g in seen.get("ground") or [] if (g.get("z") or {}).get("value") is not None]
    ground_z = min(grounds) if grounds else None
    for o in openings:
        if o.get("wall_id") in facing and o["type"] in plan:
            head = floor.get(o["level_id"], 0.0) + (o.get("sill_height") or 0.0) + (o.get("height") or 0.0)
            if ground_z is not None and head <= ground_z + MATCH_M:
                continue                          # below the ground line: an elevation does not draw it
            plan[o["type"]] += 1
    seen_n = {"window": int(seen.get("windows") or 0), "door": int(seen.get("doors") or 0)}
    matched = sum(min(plan[k], seen_n[k]) for k in plan)
    return {"matched": matched, "missing": sum(plan.values()) - matched, "extra": sum(seen_n.values()) - matched,
            "plan_windows": plan["window"], "plan_doors": plan["door"], "walls": sorted(facing)}


def _level_of_band(z_range: Optional[list], levels: list[dict]) -> Optional[str]:
    if not z_range:
        return None
    base = sorted((lv for lv in levels if not lv.get("base_level_id")), key=lambda lv: lv["elevation"])
    lo, hi = min(z_range), max(z_range)
    for k, lv in enumerate(base):
        top = base[k + 1]["elevation"] if k + 1 < len(base) else lv["elevation"] + lv["ceiling_height"]
        if lv["elevation"] - MATCH_M <= lo and hi <= top + MATCH_M:
            return lv["id"]
    return None


def facade_block(sheets: dict, walls: list[dict], warn, levels: Optional[list[dict]] = None,
                 openings: Optional[list[dict]] = None, unions: Optional[dict] = None) -> dict:
    """Drawn facade faces only (§1.6b row 12): an elevation's hatch or label on its side (``wall_id`` null = every
    outward wall face of that side; ``z_range`` in building z, null = the whole height), and one ``elevations``
    entry per elevation region with its ``plan_check``. Faces of an elevation without a side are listed, not
    written. No ``default``: the build resolves every other look."""
    ex = sheets.get("exterior") or {}
    north = (ex.get("north") or {}).get("value")
    levels = levels or []
    faces = []
    for entry in ex.get("facade") or []:
        if entry["side"] == "all":
            warn(f"facade: {entry['material']} ({entry['source']} in {entry.get('region')}) on an elevation without "
                 f"a side: not written")
            continue
        if entry["material"] == "hatched":
            # An unlabelled hatch names no material: listed (unverified), not a face.
            warn(f"facade: an unlabelled hatch on the {entry['side']} side ({entry.get('region')}, z "
                 f"{entry.get('z_range')}) names no material: not written (unverified)")
            continue
        faces.append({"side": entry["side"], "wall_id": None, "level_id": _level_of_band(entry.get("z_range"), levels),
                      "z_range": entry.get("z_range"), "material": entry["material"], "colour": entry.get("colour"),
                      "source": "elevation", "evidence": list(entry.get("evidence") or [])})
    elevations = []
    ground = (sheets.get("heights") or {}).get("ground") or []
    for seen in ex.get("openings_seen") or []:
        check = plan_check(dict(seen, ground=ground), north, levels, walls, openings or [], unions or {}) \
            if levels else None
        if check is None:
            warn(f"elevation {seen['region']} ({seen['side']}): its openings are not checked against the plans "
                 f"(the side needs the north arrow)")
        entry = {"region_id": seen["region"], "view": seen.get("view"), "view_box": seen.get("view_box"), "title": seen.get("title"), "side": seen["side"],
                 "view_bearing_deg": seen.get("view_bearing_deg"), "windows": seen["windows"],
                 "doors": seen["doors"], "positions_m": list(seen.get("positions_m") or []),
                 "plan_check": check}
        if seen.get("marks") is not None:
            # 30 Nov 2026 (round 5c-B, B4, R11): its level marks with what each marks (a storey's floor by its height),
            # its openings in the frame the printed values give (the round's review, 2)
            from wenart.sheets import elevation_data as ED
            entry["positions_m"] = [dict(p) for p in entry["positions_m"]]
            ED.calibrate_entry(entry, seen["marks"], levels)
        elevations.append(entry)
    return {"faces": faces, "elevations": elevations,
            "evidence": [e for f in faces for e in f.get("evidence") or []]}


# ----------------------------------------------------------------------------------------------------------------
# Site
# ----------------------------------------------------------------------------------------------------------------

def _ground_levels(sheets: dict, north: Optional[float]) -> list[dict]:
    """Drawn ground levels (section ground lines); sides named by compass when the north is known."""
    out = []
    for g in (sheets.get("heights") or {}).get("ground") or []:
        side, azimuth = g["side"], None
        normal = EX.LOCAL_NORMAL_DEG.get(side)
        if north is not None and normal is not None:
            side, azimuth = EX.compass_of(normal, north)
        out.append({"side": side, "azimuth_deg": azimuth, "z": g["z"]})
    return out


def _moved_site(sp: dict, shift: Shift) -> dict:
    if not (shift[0] or shift[1]) or not sp:
        return sp
    out = dict(sp, plot=moved(sp.get("plot"), shift))
    for key in ("paving", "grass", "parking"):
        out[key] = [dict(x, polygon=moved(x["polygon"], shift)) for x in sp.get(key) or []]
    out["trees"] = [dict(x, points=moved(x["points"], shift)) for x in sp.get("trees") or []]
    out["hedges"] = [dict(x, polyline=moved(x["polyline"], shift)) for x in sp.get("hedges") or []]   # M13 (T6)
    out["pools"] = [dict(x, polygon=moved(x["polygon"], shift)) for x in sp.get("pools") or []]
    out["buildings"] = [moved_copy(c, shift) for c in sp.get("buildings") or []] or sp.get("buildings")
    out["plot_walls"] = [dict(x, start=moved([x["start"]], shift)[0], end=moved([x["end"]], shift)[0])
                         for x in sp.get("plot_walls") or []]
    out["labels"] = [dict(x, point=moved([x["point"]], shift)[0] if x.get("point") else None)
                     for x in sp.get("labels") or []]
    return out


def moved_copy(copy: dict, shift: Shift) -> dict:
    """A building copy (``sheets.buildings``) in a frame moved by ``shift`` (``p' = p - shift``): its footprint moves;
    its map ``p -> R p + t`` becomes ``p' -> R p' + (t + R shift - shift)``."""
    a = math.radians(float(copy.get("rotation_deg") or 0.0))
    rs = (math.cos(a) * shift[0] - math.sin(a) * shift[1], math.sin(a) * shift[0] + math.cos(a) * shift[1])
    t = copy.get("translate") or [0.0, 0.0]
    return dict(copy, footprint=moved(copy.get("footprint"), shift),
                translate=[round(t[0] + rs[0] - shift[0], 4) + 0.0, round(t[1] + rs[1] - shift[1], 4) + 0.0])


def _surface(prefix: str, n: int, polygon: list, area_id: Optional[str], source: str, evidence: list) -> dict:
    return {"id": f"{prefix}_{n:03d}", "polygon": [list(p) for p in polygon], "z": None, "material": None,
            "colour": None, "area_id": area_id, "source": source, "build": True, "evidence": list(evidence)}


def site_block(site: dict, sheets: dict, area_kind: Callable, ground_level_id: Optional[str] = None,
               shift: Shift = (0.0, 0.0)) -> dict:
    """The M10 site additions on top of the M7 ``site`` block (mutated and returned): drawn ground levels (one
    assumed ``all 0.0`` when none is drawn), the north (null when no arrow is drawn), every area a label record
    (``build: false``) and the surfaces built from drawn outlines (``plot``, ``paving``, ``grass``, ``parking`` with
    the ``area_id`` of their label), the site plan's trees as decor; duplicates of the ground-floor plan's site
    elements within 0.1 m merge (the site plan wins, both evidences kept)."""
    ex = sheets.get("exterior") or {}
    north = ex.get("north")
    levels = _ground_levels(sheets, north["value"] if north else None)
    if not levels:
        levels = [{"side": "all", "azimuth_deg": None,
                   "z": {"value": 0.0, "method": "assumed", "confidence": 0.0, "evidence": [],
                         "note": "no ground line drawn: the ground floor's level"}}]
    zs = {round(float(lv["z"]["value"]), 3) for lv in levels if lv["z"].get("value") is not None}
    site["ground"] = {"levels": levels, "terrain": "flat" if len(zs) <= 1 else "sides", "light_wells": []}
    site["north_deg"] = north if north else None
    for key in ("paving", "grass", "parking"):
        site.setdefault(key, [])
    level_id = ground_level_id or next((a.get("level_id") for a in site.get("areas") or []), None) or "L0"

    # Site-plan labels become area records (the site plan wins over the ground-floor plan's duplicates).
    sp = _moved_site(ex.get("site") or {}, shift)
    areas = site.setdefault("areas", [])
    for lab in sp.get("labels") or []:
        if lab.get("point") is None:
            continue
        dup = next((a for a in areas if a.get("anchor") and G.distance(a["anchor"], lab["point"]) <= DUPLICATE_M
                    and area_kind(a.get("label") or "") == lab["kind"]), None)
        if dup is not None:
            dup["evidence"] = list(lab["evidence"]) + list(dup.get("evidence") or [])
            continue
        areas.append({"id": f"sa_{level_id}_{B.slugify(lab['label'])}", "level_id": level_id,
                      "label": lab["label"].capitalize(), "label_raw": lab["label"], "polygon": None,
                      "anchor": list(lab["point"]), "kind": lab["kind"], "evidence": list(lab["evidence"])})
    for a in areas:
        a["kind"] = area_kind(a.get("label") or "") or a.get("kind") or "other"
        a["build"] = False

    # Surfaces: the ground-floor plan's areas with a closed face, then the site plan's outlines with a label.
    for a in areas:
        target = AREA_TARGET.get(a["kind"])
        if target and a.get("polygon") and len(a["polygon"]) >= 3:
            site[target].append(_surface(SURFACE_PREFIX[target], len(site[target]) + 1, a["polygon"], a.get("id"),
                                         "plan", a.get("evidence") or []))
    for target in ("paving", "grass", "parking"):
        for item in sp.get(target) or []:
            label_ev = next((e for e in item["evidence"] if e.get("text")), None)
            area = next((a for a in areas if label_ev is not None and any(
                e.get("entity") == label_ev.get("entity") for e in a.get("evidence") or [])), None)
            dup = next((s for s in site[target] if Polygon(s["polygon"]).hausdorff_distance(
                Polygon(item["polygon"])) <= DUPLICATE_M), None)
            if dup is not None:
                dup["evidence"] = list(item["evidence"]) + list(dup["evidence"])
                dup["source"] = "site_plan"
                continue
            site[target].append(_surface(SURFACE_PREFIX[target], len(site[target]) + 1, item["polygon"],
                                         area["id"] if area else None, "site_plan", item["evidence"]))
    # 11 Oct 2026 (real04): the pools of the site plan and every copy of the building on the plot.
    pools = site.setdefault("pools", [])
    for k, item in enumerate(sp.get("pools") or []):
        pools.append({"id": f"pool_{k + 1:03d}", "polygon": [list(p) for p in item["polygon"]], "label": item.get("label"),
                      "depth": {"value": 1.5, "method": "assumed", "confidence": 0.0, "evidence": [],
                                "note": "no pool section drawn: a 1.5 m deep pool assumed"},
                      "source": "site_plan", "build": True, "evidence": list(item["evidence"])})
    if sp.get("buildings"):
        site["buildings"] = [dict(c) for c in sp["buildings"]]
    if sp.get("plot"):
        site["plot"] = {"id": "plot", "polygon": [list(p) for p in sp["plot"]], "z": None, "material": None,
                        "colour": None, "area_id": None, "source": "site_plan", "build": True,
                        "evidence": list(sp.get("evidence") or [])}
    walls = site.setdefault("boundary_walls", [])
    for pw in sp.get("plot_walls") or []:
        dup = next((w for w in walls if G.distance(w["start"], pw["start"]) <= DUPLICATE_M
                    and G.distance(w["end"], pw["end"]) <= DUPLICATE_M), None)
        if dup is not None:
            dup["evidence"] = list(pw["evidence"]) + list(dup.get("evidence") or [])
            continue
        walls.append({"id": f"sw_{level_id}_{len(walls) + 1:03d}", "level_id": level_id, "start": list(pw["start"]),
                      "end": list(pw["end"]), "thickness": pw["thickness"], "kind": "plot",
                      "height": {"value": None, "method": "assumed", "confidence": 0.0, "evidence": [],
                                 "note": "no elevation of the plot wall: the build assumes its height"},
                      "build": True, "evidence": list(pw["evidence"])})
    decor = site.setdefault("decor", [])
    for k, tree in enumerate(sp.get("trees") or []):
        centre = tree["points"][0]
        dup = next((d for d in decor if d.get("kind") == "tree" and G.distance(d["center"], centre) <= DUPLICATE_M),
                   None)
        if dup is not None:
            dup["evidence"] = list(tree["evidence"]) + list(dup.get("evidence") or [])
            continue
        size = round(2.0 * float(tree.get("radius_m") or 1.5), 3)
        decor.append({"id": f"sd_{level_id}_{len(decor) + 1:03d}", "level_id": level_id, "kind": "tree",
                      "center": list(centre), "size": [size, size], "build": True,
                      "evidence": list(tree["evidence"])})
    # Milestone 13 (T6, §13.2): the hedge rows of wenart.sheets.exterior.hedge_rows (their symbols are no longer
    # single trees) as site.hedges.
    if sp.get("hedges"):
        site["hedges"] = [dict(h) for h in sp["hedges"]]
    plot_walls = [w for w in site.get("boundary_walls") or [] if w.get("kind") == "plot"]
    if plot_walls and site.get("plot") is None:
        from shapely.geometry import MultiPoint
        hull = MultiPoint([tuple(p) for w in plot_walls for p in (w["start"], w["end"])]).convex_hull
        if hull.geom_type == "Polygon":
            site["plot"] = {"id": "plot", "polygon": [[round(x, 4), round(y, 4)] for x, y in
                                                      list(hull.exterior.coords)[:-1]],
                            "z": None, "material": None, "colour": None, "area_id": None, "source": "plan",
                            "build": True, "evidence": [e for w in plot_walls for e in w.get("evidence") or []][:4]}
    site.setdefault("plot", None)
    return site
