"""The reasoning reader's decisions that ADD or REMOVE building records on the finished reading (round R2, item 6).

What: three appliers, called by ``agent_reading.apply_building`` for the ops the harness verified (``wenart.reading_agent.verify``):

| op | what it does | when it changes nothing |
|---|---|---|
| ``line_role`` | ``wall``: a wall is built on the drawn pair the wall reader recorded as notation (its decision record: centre line, width, stroke ids); ``notation`` (or ``frame``, ``stair_edge``, ``furniture``): the wall that is only that pair is removed, with its record kept in ``building["agent_removed_walls"]`` | a wall stands there already (confirmed); a room needs the wall, an opening stands in it, or it carries more than that pair (failed: nothing is removed) |
| ``room_add`` | a room: its label from the text the reader pointed at, its outline the closed face of the level's walls round that text, its area inside the named range | a room covers the text already (confirmed); the face is gone or out of range (failed) |
| ``opening_add`` | a door or a window in the wall at a gap decision (or drawn symbol) the reader pointed at | an opening stands there already (confirmed or retyped); no wall within reach (failed) |

Every record carries its evidence (``method`` from the drawn lines or ``inferred``, the model, the round, the reason) and the label of its
decision (``from_documents`` | ``inferred``). A drawn wall the checks confirm is never removed by a notation decision. No project, layer or
block name; no model API.

Why: the harness measured these proposals in round R1 and only recorded them; the rule reader's own pair vote and room closing stay as
they are (the reading score gates them), and the agent's decisions act on its finished reading where code can check them.
"""
from __future__ import annotations

import math
from typing import Optional

from wenart import robust as RB
from wenart.ingest import agent_reading as AR

NON_WALL = ("notation", "frame", "stair_edge", "furniture")
EXACT_TOUCH_M = 1e-9                         # round R7: two lines that meet to this are one node for the polygonizer
SCHEMA_ROOM_TYPE = {"shop": "other"}        # round R4 (cause 4): a room type of the reader's list that the building schema has no enum value for


def _p() -> dict:
    from wenart.reading_agent import params

    return params()


def maker_key(dec: dict) -> Optional[str]:
    """The name a thing carries in ``made_by`` (round R10, cause 1): ``i<round>_<id>``, the decision's id in the round it was first written in. A decision
    inherited into later files is renamed by the file (``i4_p057``) and keeps its first round and id (``inherited``); a decision of the file being made has
    its own id and round (``p057``, round 4). Both read ``i4_p057``, so what a decision made is found again by the same key in every later file. A decision
    measured in memory (``verify.dry_apply``) carries the round of the packet and, when inherited, already the ``i<round>_<id>`` id. None when the round
    is not known (review C3): a bare id is no key (``contracts.check_building``)."""
    import re

    ident = str(dec.get("id") or "")
    inh = dec.get("inherited") or {}
    if isinstance(inh.get("round"), int) and inh.get("from"):
        return f"i{inh['round']}_{inh['from']}"
    if re.match(r"^i\d+_", ident):
        return ident
    rnd = dec.get("round")
    return f"i{rnd}_{ident}" if isinstance(rnd, int) and not isinstance(rnd, bool) and ident else None


def made_fields(dec: dict) -> dict:
    """What a thing a decision makes records of its maker: ``made_by`` (``maker_key``; nothing when the round is unknown) and, when the decision answers a
    standing decision of an earlier round again on the same thing (``effect.alias_of``, ``standing.inheritable``), ``made_by_alias``: the keys of the
    decisions it superseded, so a later record of the old key still finds the thing (round R10 review, S1)."""
    key = maker_key(dec)
    if not key:
        return {}
    out = {"made_by": key}
    alias = [a for a in ((dec.get("effect") or {}).get("alias_of") or []) if a and a != key]
    if alias:
        out["made_by_alias"] = list(alias)
    return out


def _seg_dist(pt, a, b) -> float:
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    n = dx * dx + dy * dy
    t = 0.0 if n <= 1e-12 else max(0.0, min(1.0, ((pt[0] - ax) * dx + (pt[1] - ay) * dy) / n))
    return math.hypot(pt[0] - (ax + t * dx), pt[1] - (ay + t * dy))


def _along(line, wall, tol: float) -> float:
    """The share of the line's length that lies within ``tol`` of the wall's centre line (sampled)."""
    (x0, y0), (x1, y1) = line[0], line[1]
    n = 12
    hits = sum(1 for i in range(n + 1) if _seg_dist((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n), wall["start"], wall["end"]) <= tol)
    return hits / float(n + 1)


def parallel(a0, a1, b0, b1, p: Optional[dict] = None) -> bool:
    """Do the segments ``a0-a1`` and ``b0-b1`` run parallel within ``line_pair_angle_deg`` (the verifier's own tolerance, ``verify.wall_pair``)? A segment with
    no length has no direction: it is not tested."""
    p = p or _p()
    ax, ay, bx, by = a1[0] - a0[0], a1[1] - a0[1], b1[0] - b0[0], b1[1] - b0[1]
    la, lb = math.hypot(ax, ay), math.hypot(bx, by)
    if la <= 1e-9 or lb <= 1e-9:
        return True
    return abs(ax * by - ay * bx) / (la * lb) <= math.sin(math.radians(float(p["line_pair_angle_deg"]))) + 1e-12


_STAND_N = 12


def _stand_samples(wall: dict, line, width: float, p: dict) -> tuple:
    """``(covered sample indices, inside count, wide, parallel)`` of ``wall`` against the sampled ``line`` (``wall_stands_on``)."""
    pad = float(p["line_wall_confirm_pad_m"])
    (ax, ay), (bx, by) = wall["start"], wall["end"]
    dx, dy = bx - ax, by - ay
    ll = dx * dx + dy * dy
    thick = float(wall.get("thickness") or 0.0)
    (x0, y0), (x1, y1) = line[0], line[1]
    wide = float(width or 0.0) <= thick + 2.0 * pad + 1e-9
    par = parallel(wall["start"], wall["end"], line[0], line[1], p)
    inside, covered = 0, set()
    for i in range(_STAND_N + 1):
        x, y = x0 + (x1 - x0) * i / _STAND_N, y0 + (y1 - y0) * i / _STAND_N
        t = ((x - ax) * dx + (y - ay) * dy) / ll if ll > 1e-12 else -1.0
        if not -1e-6 <= t <= 1.0 + 1e-6:
            continue
        inside += 1
        if _seg_dist((x, y), wall["start"], wall["end"]) <= thick / 2.0 + pad:
            covered.add(i)
    return covered, inside, wide, par


def wall_stands_on(wall: dict, line, width: float, p: Optional[dict] = None) -> dict:
    """Does the built ``wall`` stand on a drawn line set (``line``: its two end points, ``width``: the drawn pair's width)? (round R10 review, B1: ONE measure for
    the apply guard, ``verify.built_wall_on``, the removal of a wall and the dry run.) The line is sampled; a sample counts only when it projects INSIDE the
    wall's span (between its two ends; a point past an end never counts, the clamped distance of ``_along`` counted every point within the pad of an end) and lies
    within half the wall's thickness plus ``line_wall_confirm_pad_m`` of the wall's axis; the wall must also cover the line set's cross-section (the line set is
    not wider than the wall plus the pad on both sides: a 0.45 m pier does not stand on a 0.2 m wall) and run parallel to it within ``line_pair_angle_deg``
    (review S4: a slanted line across a wall stands on nothing). Returns ``inside`` (share of the line inside the span), ``covered`` (share inside the span AND
    in the band), ``overlap_m`` (length of the line that stands on the wall), ``wide``, ``parallel`` and ``stands`` (``covered`` at least
    ``line_wall_overlap_share``, ``wide`` and ``parallel``)."""
    p = p or _p()
    covered, inside, wide, par = _stand_samples(wall, line, width, p)
    n = float(_STAND_N + 1)
    cov = len(covered) / n
    length = math.hypot(line[1][0] - line[0][0], line[1][1] - line[0][1])
    return {"inside": inside / n, "covered": cov, "overlap_m": round(length * cov, 3), "wide": wide, "parallel": par,
            "stands": bool(wide and par and cov >= float(p["line_wall_overlap_share"]))}


def walls_stand_on(walls: list, line, width: float, p: Optional[dict] = None) -> dict:
    """Do the walls of a level, together, stand on a line set (round R10 review, S5)? A drawn wall split at a junction is two walls end to end on one line: each
    covers part of the line set, together they cover it. A sample is covered when ANY wall that is parallel to the line set and wide enough covers it (the
    union of ``wall_stands_on``'s samples); the line set stands when the union reaches ``line_wall_overlap_share``. Returns ``stands``, ``covered`` (the union),
    ``overlap_m`` and ``walls``: the ids of the walls that cover more than one sample, the one that covers most first (the host of a glazed wall)."""
    p = p or _p()
    union: set = set()
    own: list = []
    for w in walls:
        if not (w.get("start") and w.get("end")):
            continue
        covered, _inside, wide, par = _stand_samples(w, line, width, p)
        if wide and par and covered:
            union |= covered
            own.append((len(covered), w.get("id"), covered))
    own.sort(key=lambda r: -r[0])
    n = float(_STAND_N + 1)
    cov = len(union) / n
    length = math.hypot(line[1][0] - line[0][0], line[1][1] - line[0][1])
    ids = [i for k, i, _c in own if k > 1] or [i for _k, i, _c in own[:1]]
    stands = cov >= float(p["line_wall_overlap_share"]) and bool(own)
    return {"stands": stands, "covered": cov, "overlap_m": round(length * cov, 3), "walls": ids if stands else []}


def _record(decisions, level: str, rid) -> Optional[dict]:
    rows = (decisions or {}).get(level) or []
    return next((r for r in rows if r.get("id") == rid and (r.get("line") or r.get("place"))), None)


def _wall_length(w: dict) -> float:
    return math.hypot(w["end"][0] - w["start"][0], w["end"][1] - w["start"][1])


def room_needing(building: dict, wall: dict, p: dict) -> Optional[str]:
    """The id of a room of the wall's level whose outline runs along the wall over ``line_notation_room_share`` of its length (within
    ``line_notation_room_need_m``): that room is bounded by it, so it stays."""
    from shapely.geometry import LineString, Polygon

    seg = LineString([tuple(wall["start"]), tuple(wall["end"])])
    reach = max(p["line_notation_room_need_m"], float(wall.get("thickness") or 0.0) / 2.0 + p["line_wall_pad_m"])
    for r in building.get("rooms") or []:
        if r.get("level_id") != wall.get("level_id") or len(r.get("polygon") or []) < 3:
            continue
        g = RB.outline_polygon(r, "agent_build.room_needing")     # round D2: one valid polygon (a MultiPolygon has no exterior)
        if seg.length > 0 and g.exterior.buffer(reach).intersection(seg).length / seg.length >= p["line_notation_room_share"]:
            return r.get("id")
    return None


def _moved(pts, lid, shifts):
    """Points of the verdict's (unpinned) frame in the run's frame of level ``lid`` (``agent_reading.pinned_shifts``)."""
    from wenart.sheets import register as RG

    pin = (shifts or {}).get(lid, (0.0, 0.0))
    return [RG.pin_point(pin, q) for q in pts]          # a mirrored storey's pin carries its reflection (review 1.2): never the shift alone


def wall_join_m() -> float:
    """The wall-join tolerance of the builder (``generic.core.JOIN_MAX_M``): a free wall end this close to a wall on its own line joins it.
    The reader's walls use the same value, never a copy (round R4, cause 1)."""
    from wenart.ingest.generic import core

    return float(core.JOIN_MAX_M)


def _axis_hit(p0, d, a, b, reach: float):
    """The signed distance ``t`` along the unit direction ``d`` from ``p0`` at which the line through ``p0`` meets the segment ``a-b``
    (extended by ``reach`` at both its ends), or None when the two are parallel (within 20 degrees) or the segment is not met."""
    ex, ey = b[0] - a[0], b[1] - a[1]
    n = math.hypot(ex, ey)
    if n <= 1e-9:
        return None
    ex, ey = ex / n, ey / n
    cross = d[0] * ey - d[1] * ex
    if abs(cross) < math.sin(math.radians(20.0)):
        return None
    wx, wy = a[0] - p0[0], a[1] - p0[1]
    t = (wx * ey - wy * ex) / cross                      # p0 + t d lies on the line through a, b
    u = ((p0[0] + t * d[0] - a[0]) * ex + (p0[1] + t * d[1] - a[1]) * ey)
    if not -reach <= u <= n + reach:
        return None
    return t


def _join_openings(building: dict, lid) -> list:
    """The drawn doors and windows of a level as the builder's ``_join_clear`` reads them (``center``, ``width``)."""
    from types import SimpleNamespace

    return [SimpleNamespace(center=tuple(o["center"]), width=float(o.get("width") or 0.0), virtual=False)
            for o in building.get("openings") or [] if o.get("level_id") == lid and o.get("center")]


def join_wall(building: dict, wall: dict, reach: Optional[float] = None) -> list:
    """Join the ends of a wall the reader built to the wall network like a drawn wall (round R4, cause 1), by the builder's own rules
    (``generic.core._short_joins``): a free end is LENGTHENED, along the wall's own axis, by at least ``JOIN_MIN_M`` and at most ``reach``
    (default ``wall_join_m()`` = ``JOIN_MAX_M``) onto the centre line of a wall it meets (a corner or a T: the wall keeps its direction), or,
    when no wall is met that way, onto the end of a wall on its own line (a collinear run); never through or beside a drawn door or window
    (``_join_clear``, ``JOIN_OPENING_CLEAR_M``), and never shortened: an end that runs past a crossing wall stays (a stub past a wall is a drawn
    thing, and trimming it opens the face the wall had). Returns the joins, ``{"end", "to", "moved_m", "how"}``; the wall is changed in place.
    Nothing is cut or removed: a T needs no split, the wall it meets keeps its record and its openings. The thickness is not touched."""
    from wenart.ingest.generic import core

    reach = wall_join_m() if reach is None else reach
    lid = wall.get("level_id")
    others = [w for w in building.get("walls") or [] if w is not wall and w.get("level_id") == lid and w.get("start") and w.get("end")]
    openings = _join_openings(building, lid)
    out = []
    pts = [list(wall["start"]), list(wall["end"])]
    ln = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
    if ln <= 1e-6:
        return out
    ux, uy = (pts[1][0] - pts[0][0]) / ln, (pts[1][1] - pts[0][1]) / ln
    for which in (0, 1):
        d = (-ux, -uy) if which == 0 else (ux, uy)            # outward along the axis
        p0 = pts[which]
        best = None
        for o in others:
            half = float(o.get("thickness") or 0.0) / 2.0
            t = _axis_hit(p0, d, o["start"], o["end"], half)
            if t is not None and core.JOIN_MIN_M <= t <= reach and (best is None or t < best[0]):
                best = (t, o, "meets")
        if best is None:
            for o in others:
                for e in (o["start"], o["end"]):
                    t = (e[0] - p0[0]) * d[0] + (e[1] - p0[1]) * d[1]
                    off = abs((e[0] - p0[0]) * d[1] - (e[1] - p0[1]) * d[0])
                    if core.JOIN_MIN_M <= t <= reach and off <= max(float(o.get("thickness") or 0.0), float(wall.get("thickness") or 0.0)) \
                            and (best is None or t < best[0]):
                        best = (t, o, "end")
        if best is None:
            continue
        t, o, how = best
        q = (p0[0] + t * d[0], p0[1] + t * d[1])
        if not core._join_clear(tuple(p0), q, openings):      # the builder refuses a join through or beside a drawn door or window
            continue
        pts[which] = [round(q[0], 4), round(q[1], 4)]
        out.append({"end": "start" if which == 0 else "end", "to": o.get("id"), "moved_m": round(t, 3), "how": how})
    wall["start"], wall["end"] = pts
    return out


def partition_thickness(building: dict, lid, p: dict) -> float:
    """The thickness of a wall built from a single drawn line (no pair, so no measured width): the median of the level's thin walls (at most
    ``line_partition_max_m``), else ``line_partition_default_m``. Never the thickness of the wall it meets: a partition joined to a 0.5 m wall
    is not a 0.5 m wall (its RC4 band would cover faces it does not stand on)."""
    thin = sorted(float(w["thickness"]) for w in building.get("walls") or []
                  if w.get("level_id") == lid and w.get("thickness") and float(w["thickness"]) <= p["line_partition_max_m"])
    return round(thin[len(thin) // 2], 3) if thin else float(p["line_partition_default_m"])


def opening_clash(openings, line, along: float, width: float, reach: float) -> Optional[dict]:
    """The first opening of ``openings`` (``{"center", "width"}``) that an opening of ``width`` centred ``along`` metres from the start of the wall
    ``line`` would overlap (round R7, review pass 1 finding 3): its centre stands within ``reach`` of the line and its EXTENT along the line meets
    the new opening's extent (centres are not compared: a wide neighbour whose centre is far off still overlaps). None when there is no clash. Pure."""
    (x0, y0), (x1, y1) = line[0][:2], line[1][:2]
    ln = math.hypot(x1 - x0, y1 - y0)
    if ln <= 1e-9:
        return None
    ux, uy = (x1 - x0) / ln, (y1 - y0) / ln
    for o in openings or []:
        c = o.get("center")
        if not c:
            continue
        if abs((c[0] - x0) * uy - (c[1] - y0) * ux) > reach:
            continue
        a = (c[0] - x0) * ux + (c[1] - y0) * uy
        if abs(a - along) < (float(o.get("width") or 0.0) + width) / 2.0 - 1e-6:
            return o
    return None


def cut_glazed_openings(building: dict, host: dict, ops: list, dec: dict, shifts=None, refused: Optional[list] = None,
                        rule: str = "reading_agent_glazed_wall") -> tuple:
    """The openings of a glazed wall (round R4, cause 4; ``verify.glazed_openings``): one per drawn size tag, in ``host``, at the tag's place
    projected on the wall, of the tag's type, width and height; the evidence is the tag's text (``entity``), as ``add_opening``'s is the gap's.
    An opening of the level that holds the place already is left (``skipped``). Returns ``(ids, skipped)``. Review S2: an opening as wide as the drawn line
    (``fills_line``, measured on the packet's reading) is clamped to the host of THIS run, between its ends (centred where the tag says, kept inside the
    wall); when the host is shorter by more than ``tag_fills_line_tol_m`` the line the tag measured is not this wall: the opening is not cut and the reason is
    appended to ``refused`` (``set_line_role`` says ``failed``). The solid margin ``build_opening_margin_m`` is the rule of a tag that does not fill its line
    (``verify.glazed_openings``); a tag that fills it has none by its own evidence. Round R7 (review pass 1 finding 3): an opening of the level whose EXTENT along the wall overlaps the new
    one is left (``skipped``, compared by extent, not by centres) whether or not the tag fills its line; a tag wider than the wall less the margin is left too, except a
    ``fills_line`` one (the clamp above is its rule). ``rule`` names the rule of the label (a frame tag: ``reading_agent_frame_tag``)."""
    p = _p()
    rp = AR.params()
    lid = host.get("level_id")
    (x0, y0), (x1, y1) = host["start"], host["end"]
    ln = _wall_length(host)
    if ln <= 0:
        return [], [o.get("tag") for o in ops]
    made, skipped = [], []
    for op in ops:
        at = _moved([op["place"]], lid, shifts)[0]
        t = max(0.0, min(1.0, ((at[0] - x0) * (x1 - x0) + (at[1] - y0) * (y1 - y0)) / (ln * ln)))
        centre = [round(x0 + (x1 - x0) * t, 4), round(y0 + (y1 - y0) * t, 4)]
        width = float(op["width"])
        if op.get("fills_line") and width > ln:
            if width - ln > p["tag_fills_line_tol_m"] + 1e-9:
                if refused is not None:
                    refused.append(f"{op.get('tag')}: the opening is {width:.2f} m (the whole drawn line) and {host['id']} is {ln:.2f} m between its ends "
                                   f"(more than {p['tag_fills_line_tol_m']:.2f} m shorter): the line the tag measured is not this wall")
                continue
            width = ln                                                      # within the tolerance: the opening is the wall between its ends
        if op.get("fills_line"):
            half = width / 2.0
            tt = max(half / ln, min(1.0 - half / ln, t))                    # review S2: the whole opening lies on the wall
            centre = [round(x0 + (x1 - x0) * tt, 4), round(y0 + (y1 - y0) * tt, 4)]
            t = tt
        # round R7 x R10 (merge): the margin cap is the rule of a tag that does not fill its line; a ``fills_line`` opening is clamped above (S2) and has no margin by its
        # own evidence. The clash by EXTENT along the wall (R7) applies to both
        if (not op.get("fills_line") and width > ln - p["build_opening_margin_m"]) or opening_clash(
                [o for o in building.get("openings") or [] if o.get("level_id") == lid], [host["start"], host["end"]], t * ln, width, p["opening_wall_reach_m"]) is not None:
            skipped.append(op.get("tag"))          # wider than its wall, or overlapping an opening that stands there already: left out (the verdict says so)
            continue
        n = sum(1 for o in building.get("openings") or [] if str(o.get("id", "")).startswith(f"o_{lid}_a")) + 1
        ev = AR.evidence(dec, rule)
        ev.update(entity=op.get("tag_id"), note=f"the drawn size tag {op.get('tag')!r} ({op.get('tag_id')}) beside {host['id']}: a {op['type']} of "
                                                f"{width:.2f} x {float(op['height']):.2f} m"
                                                + ((f"; the tag ({float(op.get('tag_width') or width):.2f} m) is wider than the drawn line ({width:.2f} m) and covers it: "
                                                    f"the whole line is the opening, no solid margin" if op.get("tag_wider_than_line") else
                                                    f"; the tag is as wide as the drawn line ({float(op.get('tag_width') or width):.2f} m tag, {width:.2f} m line): "
                                                    f"the whole line is the opening, no solid margin") if op.get("fills_line") else "") + f"; {dec.get('reason')}")
        o = {"id": f"o_{lid}_a{n}", "type": op["type"], "level_id": lid, "wall_id": host["id"], "center": centre, "width": round(width, 3),
             "height": float(op["height"]), "sill_height": float(op["sill"]), "swing_side": None, "status": "unverified", "inferred": True,
             "size_tag": {"text": op.get("tag"), "w": float(op.get("tag_width") or width) if op.get("tag_wider_than_line") else width, "h": float(op["height"])},
             "evidence": [ev], **made_fields(dec),
             "adjusted_by_ai": AR.adjusted(dec, rule, {"added": [None, f"o_{lid}_a{n}"], "tag": op.get("tag")})}
        if op.get("assumed"):
            o["assumed"] = list(op["assumed"])
        if op.get("fills_line"):
            o["fills_line"] = True
        if op.get("tag_wider_than_line"):
            o["tag_wider_than_line"] = True
        building.setdefault("openings", []).append(o)
        made.append(o["id"])
    return made, skipped


def set_line_role(building: dict, dec: dict, params: dict, decisions=None, shifts=None) -> dict:
    """``line_role`` applied (module docstring); a ``glazed_wall`` (``effect.openings``) also cuts its tagged openings (round R4, cause 4)."""
    out = _set_line_role(building, dec, params, decisions, shifts)
    ops = (dec.get("effect") or {}).get("openings")
    if not ops or out.get("outcome") not in ("applied", "confirmed"):
        return out
    host = next((w for w in building.get("walls") or [] if w.get("id") == (out.get("changed") or {}).get("wall")), None)
    if host is None:
        return dict(out, message=out["message"] + "; its openings are recorded: the wall it stands on is not in this reading")
    refused: list = []
    ids, skipped = cut_glazed_openings(building, host, ops, dec, shifts, refused)
    if refused and not ids and not skipped:
        return dict(AR.outcome(dec, "failed", f"{out['message']}; no opening cut: " + "; ".join(refused)), changed=out.get("changed"))
    note = (f"; cut {len(ids)} opening(s) from the drawn size tags ({', '.join(ids)})" if ids else "; no opening cut") \
        + (f", {len(skipped)} stand already ({', '.join(str(x) for x in skipped)})" if skipped else "") + (f"; not cut: {'; '.join(refused)}" if refused else "")
    changed = dict(out.get("changed") or {}, openings=ids)
    return dict(out, outcome="applied" if ids or out["outcome"] == "applied" else "confirmed", message=out["message"] + note, changed=changed)


def made_by_keys(thing: dict) -> set:
    """The keys a thing a decision made answers to: its ``made_by`` and the keys of the decisions it superseded (``made_by_alias``, round R10 review S1)."""
    return ({thing["made_by"]} if thing.get("made_by") else set()) | set(thing.get("made_by_alias") or [])


def target_wall_id(walls: list, e: dict, shifts=None) -> Optional[str]:
    """The id of the wall a ``line_role`` decision stands on (round R10, cause 1). ``a3`` is the third agent wall of a storey IN THE ORDER THIS RUN BUILT
    THEM: a run with one more wall built before it (a decision that was confirmed in another run and builds here) numbers it ``a4``. A decision on a wall
    another decision made therefore records the maker (``effect.target_made_by``, the ``made_by`` of the wall it pointed at) and is carried to the wall
    that decision made in THIS run, the one nearest the place it recorded when the maker made several. The positional ``effect.target`` is used ONLY when
    no maker is recorded. When a maker is recorded and no wall of it stands in this run (it built nothing here, or it was answered again, review B2), the wall is
    the one at the place the decision recorded (``pointed[target].at_m``, within ``ident_place_tol_m``), whatever its id; none there: None (the caller says
    ``not_found``). The positional id of a recorded maker is never used: the number may name another decision's wall."""
    mk = e.get("target_made_by")
    if not mk:
        return e.get("target")
    at = (((e.get("pointed") or {}).get(e.get("target"))) or {}).get("at_m")
    ax0 = e.get("target_axis")
    if not at and isinstance(ax0, dict) and ax0.get("start") and ax0.get("end"):
        # round R7 x R10 (merge): a decision that records the wall it acts on by its axis alone (an extension, a tag opening: ``pointed`` holds the line or the
        # frame, not the wall) is found at the middle of that axis
        at = [(ax0["start"][0] + ax0["end"][0]) / 2.0, (ax0["start"][1] + ax0["end"][1]) / 2.0]
    at = _moved([at], e.get("level"), shifts)[0] if at else None
    cands = [w for w in walls if mk in made_by_keys(w)]
    if cands:
        if len(cands) > 1 and at:
            cands.sort(key=lambda w: _seg_dist(at, w["start"], w["end"]))
        return cands[0]["id"]
    # the maker's wall is not here (round R10 review, B2, S7): the wall at the recorded place, and only a wall that is the maker's wall again: PARALLEL to the
    # axis the verdict recorded (``effect.target_axis``, within ``line_pair_angle_deg``), its span holding the recorded centre, within ``ident_place_tol_m``
    # of it, nearest first; a DRAWN wall (no maker) only when it stands on that axis by ``wall_stands_on``. Never a perpendicular or a beside wall; no axis
    # recorded or none such: None (the caller says ``not_found``)
    axis = e.get("target_axis")
    if not at or not (isinstance(axis, dict) and axis.get("start") and axis.get("end")):
        return None
    p = _p()
    a0, a1 = _moved([axis["start"], axis["end"]], e.get("level"), shifts)
    maker_line = {"start": a0, "end": a1, "thickness": float(axis.get("thickness") or 0.0)}
    tol = float(p["ident_place_tol_m"])
    near = []
    for w in walls:
        if not (w.get("start") and w.get("end")) or not parallel(w["start"], w["end"], a0, a1, p):
            continue
        dx, dy = w["end"][0] - w["start"][0], w["end"][1] - w["start"][1]
        ll = dx * dx + dy * dy
        t = ((at[0] - w["start"][0]) * dx + (at[1] - w["start"][1]) * dy) / ll if ll > 1e-12 else -1.0
        d = _seg_dist(at, w["start"], w["end"])
        if not 0.0 <= t <= 1.0 or d > tol:
            continue
        if not w.get("made_by") and not wall_stands_on(w, [a0, a1], maker_line["thickness"], p)["stands"]:
            continue
        near.append((d, w["id"]))
    return min(near)[1] if near else None


def host_wall_id(walls: list, e: dict, shifts=None) -> Optional[str]:
    """The id of the wall an extension (``line_role`` ``wall_extension``, or a ``wall`` that verify turned into one) or a tag opening (``opening_add`` with
    ``effect.openings``) acts on (round R7 x R10, merge): ``effect.wall``, the id the wall had in the packet's reading, UNLESS the wall is one a decision
    made (``effect.target_made_by``): then it is found as ``target_wall_id`` finds a wall a ``line_role`` stands on, by its maker, else by the wall at the
    place the verdict recorded (``effect.target_axis``, the S7 rule), never by the number, which follows the order one run built its agent walls in."""
    if not e.get("target_made_by"):
        return e.get("wall")
    return target_wall_id(walls, dict(e, target=e.get("wall")), shifts)


def made_wall_record(w: dict, effect: dict) -> None:
    """Write into ``effect`` what a later run needs to find the wall ``w`` again when a decision made it (round R7 x R10, merge): its maker
    (``target_made_by``) and its axis (``target_axis``); nothing for a drawn wall (its id is the drawing's)."""
    if w.get("made_by"):
        effect["target_made_by"] = str(w["made_by"])
        if w.get("start") and w.get("end"):
            effect["target_axis"] = {"start": [round(float(w["start"][0]), 4), round(float(w["start"][1]), 4)],
                                     "end": [round(float(w["end"][0]), 4), round(float(w["end"][1]), 4)],
                                     "thickness": round(float(w.get("thickness") or 0.0), 3)}


def wall_extension(wall: dict, line, p: dict, others=(), openings=()) -> Optional[dict]:
    """The extension a drawn line asks of a built wall that lies on it (round R7, cause 1c): ``{"start_m", "end_m", "overlap_m"}``, how far the line
    runs on past the wall's start and past its end (along the wall's own axis, each only when it is at least ``wall_extend_min_m``), or None when
    the wall does not lie on the line (the two are not parallel within ``line_pair_angle_deg``, the line is not within the wall's half thickness plus
    ``line_wall_confirm_pad_m`` of the wall's axis, or the wall covers less than ``line_wall_overlap_share`` of the LINE: review pass 1 finding 5, the
    proposed line lies mostly on the wall, so a 6 m line over a 1 m stub is a wall of its own, not the stub's extension) or the line ends where the
    wall ends. A proposed wall that lies mostly on an existing one is that wall, longer: it extends it, it never counts as built beside it.
    The extension stops at what stands there already (finding 4): another built wall whose footprint the extended stretch would enter, a wall crossing
    it or meeting it in a T (it stops at its near face); the near end of a built wall on the same axis, but only when the gap is under
    ``door_width_min_m`` (a gap of a door's width or more with no opening record is a door or window the reading missed: the wall is not
    extended across it); and the near edge of an opening of ``openings`` (``{"center", "width"}``): a line drawn across a door does not close it. Pure."""
    from shapely.geometry import LineString

    (sx, sy), (ex, ey) = wall["start"][:2], wall["end"][:2]
    n = math.hypot(ex - sx, ey - sy)
    (ax, ay), (bx, by) = line[0][:2], line[1][:2]
    m = math.hypot(bx - ax, by - ay)
    if n <= 1e-6 or m <= 1e-6:
        return None
    ux, uy = (ex - sx) / n, (ey - sy) / n
    if abs(ux * (by - ay) / m - uy * (bx - ax) / m) > math.sin(math.radians(p["line_pair_angle_deg"])):
        return None
    half = float(wall.get("thickness") or 0.0) / 2.0
    tol = half + p["line_wall_confirm_pad_m"]
    if any(abs((q[0] - sx) * uy - (q[1] - sy) * ux) > tol for q in ((ax, ay), (bx, by))):
        return None
    sa, sb = sorted(((ax - sx) * ux + (ay - sy) * uy, (bx - sx) * ux + (by - sy) * uy))
    overlap = min(n, sb) - max(0.0, sa)
    if overlap < p["line_wall_overlap_share"] * m:
        return None
    lo, hi = max(0.0, -sa), max(0.0, sb - n)
    eps = 1e-6
    door = float(p["door_width_min_m"])
    for o in others:                                       # what stands there already stops the extension
        if o is wall or not (o.get("start") and o.get("end")):
            continue
        t0, t1 = sorted(((o["start"][0] - sx) * ux + (o["start"][1] - sy) * uy, (o["end"][0] - sx) * ux + (o["end"][1] - sy) * uy))
        otol = tol + float(o.get("thickness") or 0.0) / 2.0
        if any(abs((q[0] - sx) * uy - (q[1] - sy) * ux) > otol for q in (o["start"], o["end"])):
            continue                                        # not on this axis
        if t1 > n + eps and t0 < n + hi:
            gap = max(0.0, t0 - n)
            hi = 0.0 if gap >= door else min(hi, gap)       # a door-wide gap with no opening record is not closed
        if t0 < -eps and t1 > -lo:
            gap = max(0.0, -t1)
            lo = 0.0 if gap >= door else min(lo, gap)
    for op in openings:
        c, w = op.get("center"), float(op.get("width") or 0.0)
        if not c:
            continue
        t = (c[0] - sx) * ux + (c[1] - sy) * uy
        if abs((c[0] - sx) * uy - (c[1] - sy) * ux) > tol + w / 2.0:
            continue
        if n - eps < t + w / 2.0 and t - w / 2.0 < n + hi:
            hi = min(hi, max(0.0, t - w / 2.0 - n))
        if t - w / 2.0 < eps and t + w / 2.0 > -lo:
            lo = min(lo, max(0.0, -(t + w / 2.0)))
    for side, reach in (("end", hi), ("start", lo)):        # a wall crossing the stretch, or meeting it in a T: stop at its near face
        if reach <= 0.0:
            continue
        d = 1.0 if side == "end" else -1.0
        base = (ex, ey) if side == "end" else (sx, sy)
        band = LineString([base, (base[0] + d * ux * reach, base[1] + d * uy * reach)]).buffer(max(half - p["wall_extend_probe_m"], p["wall_extend_probe_m"]), cap_style=2)
        for o in others:
            if o is wall or not (o.get("start") and o.get("end")):
                continue
            fp = LineString([tuple(o["start"][:2]), tuple(o["end"][:2])]).buffer(float(o.get("thickness") or 0.0) / 2.0, cap_style=2)
            hit = band.intersection(fp)
            if hit.is_empty or hit.area <= p["wall_extend_probe_m"] ** 2:
                continue
            enter = min((c[0] - base[0]) * d * ux + (c[1] - base[1]) * d * uy for c in _coords_of(hit))
            if side == "end":
                hi = min(hi, max(0.0, enter))
            else:
                lo = min(lo, max(0.0, enter))
    lo, hi = (lo if lo >= p["wall_extend_min_m"] else 0.0), (hi if hi >= p["wall_extend_min_m"] else 0.0)
    if lo <= 0.0 and hi <= 0.0:
        return None
    return {"start_m": round(lo, 4), "end_m": round(hi, 4), "overlap_m": round(overlap, 4)}


def extension_room_cut(building: dict, wall: dict, ext: dict, p: dict) -> float:
    """The largest share of the new stretch of an extension (``wall_extension``'s ``ext``) that runs inside a room of the wall's level (review pass 1
    finding 4: the apply measures what verify measured, so a verdict of an older run or a moved room cannot cut a room). Pure."""
    from shapely.geometry import LineString, Polygon

    (sx, sy), (ex, ey) = wall["start"][:2], wall["end"][:2]
    n = math.hypot(ex - sx, ey - sy)
    if n <= 1e-9:
        return 0.0
    ux, uy = (ex - sx) / n, (ey - sy) / n
    pieces = []
    if ext["start_m"] > 0:
        pieces.append(LineString([(sx - ux * ext["start_m"], sy - uy * ext["start_m"]), (sx, sy)]))
    if ext["end_m"] > 0:
        pieces.append(LineString([(ex, ey), (ex + ux * ext["end_m"], ey + uy * ext["end_m"])]))
    rooms = [Polygon(r["polygon"]) for r in building.get("rooms") or [] if r.get("level_id") == wall.get("level_id") and len(r.get("polygon") or []) >= 3]
    rooms = [g.buffer(-p["wall_extend_probe_m"]) for g in rooms if g.is_valid]
    return max((max((pc.intersection(g).length for g in rooms), default=0.0) / pc.length for pc in pieces), default=0.0)


def _coords_of(geom) -> list:
    """Every vertex of a shapely geometry (polygons, collections): what ``wall_extension`` measures an entry distance on."""
    out = []
    for g in getattr(geom, "geoms", [geom]):
        if g.geom_type == "Polygon":
            out += list(g.exterior.coords)
        elif hasattr(g, "coords"):
            out += list(g.coords)
        else:
            out += _coords_of(g)
    return out


def level_extension(building: dict, wall: dict, line, p: dict, walls: Optional[list] = None, openings: Optional[list] = None) -> Optional[dict]:
    """``wall_extension`` of ``wall`` against the other walls and the openings of its level (what verify and apply both measure). ``walls``: the walls of
    the level to measure against, when the caller holds them (verify: the walls as the draft has them, ``wall_before_extensions``); ``wall`` must be one of them.
    ``openings``: likewise the openings that stop the extension (verify: those of the draft, no opening a decision made, merge review pass 2, C1)."""
    lid = wall.get("level_id")
    return wall_extension(wall, line, p, walls if walls is not None else [w for w in building.get("walls") or [] if w.get("level_id") == lid],
                          [o for o in (openings if openings is not None else building.get("openings") or []) if o.get("level_id") == lid and o.get("center")])


def wall_before_extensions(wall: dict) -> dict:
    """The wall as the draft has it (round R7 x R10, merge review pass 1, S1, C3): a wall a decision extended carries the extension in its ``adjusted_by_ai``
    (``apply_extension``: ``changed.extended``, ``start_m`` and ``end_m``, one record per decision, the older ones in ``earlier``). The draft does not hold
    that work: the wall's ends are moved back by what every such record added, along its own axis. ``wall`` itself when no decision extended it, else a copy
    (``start`` and ``end`` moved back, the rest as it is). Pure."""
    lo = hi = 0.0
    rec, seen = wall.get("adjusted_by_ai"), 0
    while isinstance(rec, dict) and seen < 50:
        seen += 1
        x = (rec.get("changed") or {}).get("extended") if rec.get("rule") == "reading_agent_wall_extension" else None
        if isinstance(x, dict):
            lo += float(x.get("start_m") or 0.0)
            hi += float(x.get("end_m") or 0.0)
        rec = rec.get("earlier")
    if (lo <= 0.0 and hi <= 0.0) or not (wall.get("start") and wall.get("end")):
        return wall
    (sx, sy), (ex, ey) = wall["start"][:2], wall["end"][:2]
    n = math.hypot(ex - sx, ey - sy)
    if n - lo - hi <= 1e-6:
        return wall
    ux, uy = (ex - sx) / n, (ey - sy) / n
    return dict(wall, start=[round(sx + ux * lo, 4), round(sy + uy * lo, 4)], end=[round(ex - ux * hi, 4), round(ey - uy * hi, 4)])


def extend_wall(wall: dict, ext: dict) -> dict:
    """The wall's two ends moved along its own axis by ``ext`` (``wall_extension``), in place; returns ``{"before": [start, end], "after": [start, end]}``."""
    (sx, sy), (ex, ey) = wall["start"][:2], wall["end"][:2]
    n = math.hypot(ex - sx, ey - sy)
    ux, uy = (ex - sx) / n, (ey - sy) / n
    before = [list(wall["start"]), list(wall["end"])]
    wall["start"] = [round(sx - ux * ext["start_m"], 4), round(sy - uy * ext["start_m"], 4)]
    wall["end"] = [round(ex + ux * ext["end_m"], 4), round(ey + uy * ext["end_m"], 4)]
    return {"before": before, "after": [list(wall["start"]), list(wall["end"])]}


def apply_extension(building: dict, wall: dict, ext: dict, dec: dict, rec_line, was: str = "wall") -> dict:
    """The extension of ``wall`` applied (round R7, cause 1c): the wall's ends move to the drawn line's ends, its ``adjusted_by_ai`` records the
    decision, the reason, both ends before and after and the drawn line as evidence, and the wall gets one more evidence entry for the line."""
    moved = extend_wall(wall, ext)
    changed = {"extended": ext, **moved, "line": [[round(q[0], 4), round(q[1], 4)] for q in rec_line[:2]]}
    prior = wall.get("adjusted_by_ai")
    wall["adjusted_by_ai"] = AR.adjusted(dec, "reading_agent_wall_extension", changed) if not prior else dict(
        AR.adjusted(dec, "reading_agent_wall_extension", changed), earlier=prior)
    ev = AR.evidence(dec, "reading_agent_wall_extension")
    ev.update(method="vector" if (dec.get("effect") or {}).get("layer") else "inferred", entity=(dec.get("effect") or {}).get("entities"),
              layer=(dec.get("effect") or {}).get("layer"),
              note=f"the drawn line {[list(q[:2]) for q in rec_line[:2]]} runs on past the built wall by {ext['start_m']:.2f} m at its start and "
                   f"{ext['end_m']:.2f} m at its end: the wall is extended to it ({dec.get('reason')})")
    wall.setdefault("evidence", []).append(ev)
    return changed


def _set_line_role(building: dict, dec: dict, params: dict, decisions=None, shifts=None) -> dict:
    """The wall of a ``line_role`` decision (``set_line_role``)."""
    p = _p()
    e = dec["effect"]
    lid, role, was = e.get("level"), e.get("role"), e.get("was")
    walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
    if role == "wall_extension":
        return _extend_by_decision(building, dec, walls, p, decisions, shifts)
    # a ``wall`` that verify turned into an extension (``effect.extend``) names the wall it extends in ``effect.wall`` (``target`` is the drawn line)
    target_id = host_wall_id(walls, e, shifts) if e.get("extend") is not None else target_wall_id(walls, e, shifts)
    if e.get("target_made_by") and target_id is None:
        return AR.outcome(dec, "not_found", f"{e.get('target')}: no wall made by {e['target_made_by']} stands in this run and none stands at the place the "
                                            f"decision recorded (within {p['ident_place_tol_m']:.1f} m): nothing is cut or changed in another wall")
    # round R10 (cause 2): ``was: wall`` on a LINE SET (``entities`` is the one record id of the pair: a published file of before the fix, the draft's role
    # label) says what was read, not that a wall stands: the pair is built unless a wall stands on it (below). A decision on a built wall (``entities`` are
    # its evidence) has nothing to build
    unbuilt_label = was == "wall" and isinstance(e.get("entities"), str) and target_id not in {w.get("id") for w in walls}
    if role == "wall" and (was != "wall" or unbuilt_label):
        if e.get("from_box") and e.get("line"):
            # round R3 (item 6): the drawn lines the code resolved in a picture box (a pair or a single line): the verdict carries them, no
            # decision record of the wall reader is needed
            rec = {"id": e.get("entities"), "line": _moved(e["line"], lid, shifts), "layer": e.get("layer"), "rule": "drawn lines in a picture box",
                   "features": {"width": e.get("width")}}
        else:
            rec = _record(decisions, lid, e.get("entities"))
        if rec is None or not rec.get("line"):
            return AR.outcome(dec, "recorded", f"{e.get('target')}: the wall reader's pair record is not in this run (a stored reading holds "
                                              f"none); the decision is recorded")
        line = rec["line"]
        frame, unpaired = e.get("frame"), bool(e.get("frame_unpaired"))
        if not frame and not e.get("glazed_wall"):
            # round R7 (cause 2): a decision made before the frame rule (or by a reader that did not see it): the one rule (``frame_resolve``)
            fr = frame_resolve((decisions or {}).get(lid), line, rec.get("layer"), e.get("target"), rec.get("id"), p, skip=rec.get("id"))
            if fr is not None:
                frame, unpaired = fr["frame"], fr["unpaired"]
                if fr["pair"] is not None:
                    fw = fr["pair"]
                    rec = {"id": fw["id"], "line": fw["line"], "layer": fw["layer"], "rule": "wall pair beside a frame line", "features": {"width": fw["width"]}}
                    line = rec["line"]
        if math.hypot(line[1][0] - line[0][0], line[1][1] - line[0][1]) <= 1e-6:
            return AR.outcome(dec, "failed", f"{e.get('target')}: the pair has no length")
        measured = bool(e["pair"]) if e.get("from_box") and "pair" in e else bool((rec.get("features") or {}).get("width"))
        width = float((rec.get("features") or {}).get("width") or p["line_wall_thickness_m"][0])
        thick = round(min(max(width, p["line_wall_thickness_m"][0]), p["line_wall_thickness_m"][1]), 3) if measured \
            else partition_thickness(building, lid, p)          # review fix S6: a single line is a partition, not the wall it meets
        for w in sorted(walls, key=lambda x: x.get("id") != (target_id if e.get("extend") is not None else None)):   # round R7 (cause 1c): a line that runs on past the wall it lies on extends it (the wall the verdict named first)
            ext = level_extension(building, w, line, p)
            if ext:
                cut = extension_room_cut(building, w, ext, p)
                if cut >= p["line_cuts_room_share"]:
                    return AR.outcome(dec, "failed", f"{w['id']}: the stretch that would extend it to {e.get('target')} runs inside a room over {cut:.0%} of its length: not extended")
                changed = apply_extension(building, w, ext, dec, line, was)
                return AR.outcome(dec, "applied", f"{w['id']} lay on {e.get('target')} and stopped short of it: extended by {ext['start_m']:.2f} m at its "
                                                  f"start and {ext['end_m']:.2f} m at its end", {"wall": w["id"], "extended": ext, **{k: changed[k] for k in ("before", "after")}})
        on = walls_stand_on(walls, line, width, p)          # round R10 review (B1, S5): the one measure; walls end to end on the line set count together
        if on["stands"]:
            return AR.outcome(dec, "confirmed", f"{', '.join(on['walls'])} {'stands' if len(on['walls']) == 1 else 'stand together'} on {e.get('target')} already "
                                                f"({on['overlap_m']:.2f} m of the line set)", {"wall": on["walls"][0], **({"walls": on["walls"]} if len(on["walls"]) > 1 else {})})
        heights = sorted(float(w["height"]) for w in walls if w.get("height"))
        n = sum(1 for w in building.get("walls") or [] if str(w.get("id", "")).startswith(f"w_{lid}_a")) + 1
        wid = f"w_{lid}_a{n}"
        was = "notation" if was == "wall" else was
        ev = AR.evidence(dec, "reading_agent_line_role")
        # review of 9 Dec 2026 (S4): the method is where the geometry comes from: strokes drawn on a layer of the file are ``vector``
        # whatever the decision's label says (the label says how sure the reading of them is, ``inferred`` on the wall)
        ev.update(method="vector" if rec.get("layer") and rec.get("id") else "inferred", entity=rec.get("id"), layer=rec.get("layer"),
                  note=f"the drawn pair {rec.get('id')} (layer {rec.get('layer')}, {width:.2f} m apart) that the wall reader left as "
                       f"{was or 'notation'} ({rec.get('rule')}): {dec.get('reason')}"
                       + ((f"; the line {frame.get('entity')} on the frame layer {frame.get('layer')}: frame line, no wall pair within "
                           f"{p['frame_wall_reach_m']:g} m; built on the line") if unpaired else
                          (f"; the line {frame.get('entity')} on the frame layer {frame.get('layer')} ({frame.get('line')}) is the frame, kept as evidence, not the wall"
                           if frame else "")))
        if frame:
            ev["frame"] = {k: frame.get(k) for k in ("ref", "entity", "layer", "line")}
        if unpaired:
            ev["frame_unpaired"] = True                           # the self-check lists every such wall (RC7, kind frame_wall_unpaired)
        new = {"id": wid, "level_id": lid, "start": [round(line[0][0], 4), round(line[0][1], 4)], "end": [round(line[1][0], 4), round(line[1][1], 4)],
               "thickness": thick, "exterior": False, "status": "unverified", "inferred": dec.get("label") == "inferred", "evidence": [ev],
               **made_fields(dec),
               "adjusted_by_ai": AR.adjusted(dec, "reading_agent_line_role", {"role": [was, "wall"]})}
        if heights:
            new["height"] = heights[len(heights) // 2]
        # round R4 (cause 1): the wall joins the wall network like a drawn one (its ends meet the walls within the builder's join tolerance)
        joins = join_wall(building, new)
        if joins:
            new["adjusted_by_ai"]["changed"]["joined"] = joins
        building.setdefault("walls", []).append(new)
        return AR.outcome(dec, "applied", f"{wid}: a wall of {new['thickness']:.2f} m on the drawn pair {rec.get('id')} ({e.get('target')})"
                          + (f", joined at {len(joins)} end(s) to {', '.join(sorted({j['to'] for j in joins}))}" if joins else ""),
                          {"role": [was, "wall"], "wall": wid, **({"joined": joins} if joins else {})})
    if role in NON_WALL and was == "wall":
        target = next((w for w in walls if w.get("id") == target_id), None)
        if target is None:
            rec = _record(decisions, lid, e.get("entities"))
            line = (rec or {}).get("line")
            if line:
                lw = float(((rec or {}).get("features") or {}).get("width") or p["line_wall_thickness_m"][0])
                match = [w for w in walls if wall_stands_on(w, line, lw, p)["stands"]]          # review S6: the same measure as the confirmation
                target = match[0] if len(match) == 1 else None
        if target is None:
            return AR.outcome(dec, "not_found", f"no wall of {lid} stands on {e.get('target')}")
        rid = room_needing(building, target, p)
        if rid:
            return AR.outcome(dec, "failed", f"{target['id']} bounds the room {rid}: a room needs it, it stays a wall")
        on = [o["id"] for o in building.get("openings") or [] if o.get("wall_id") == target["id"]]
        if on:
            return AR.outcome(dec, "failed", f"{target['id']} carries the opening(s) {', '.join(on[:3])}: it stays a wall")
        # review of 9 Dec 2026 (S4): only the wall that is that pair is removed; a wall that runs on beyond the pair carries more
        rec = _record(decisions, lid, e.get("entities"))
        pair = (rec or {}).get("line")
        if not pair:
            return AR.outcome(dec, "recorded", f"{target['id']}: the wall reader's pair record is not in this run, so it cannot be shown that the "
                                               f"wall is only that pair; the decision is recorded")
        # review S6: a wall is removed only when it stands on that line set by the same measure as a confirmation (inside the span, across the thickness,
        # parallel), and the pair stands on the wall the other way round (the wall does not run on beyond the pair): both are logged in the removal record
        pair_w = float((rec.get("features") or {}).get("width") or p["line_wall_thickness_m"][0])
        on_pair = wall_stands_on(target, pair, pair_w, p)
        pair_on_wall = wall_stands_on({"start": pair[0], "end": pair[1], "thickness": pair_w}, [tuple(target["start"]), tuple(target["end"])],
                                      float(target.get("thickness") or 0.0), p)
        measure = {"wall_on_pair": on_pair, "pair_covers_wall": pair_on_wall}
        if not on_pair["stands"]:
            return AR.outcome(dec, "failed", f"{target['id']} does not stand on the drawn pair {rec.get('id')} (inside its span {on_pair['inside']:.0%}, covered "
                                             f"{on_pair['covered']:.0%}, across its thickness {'yes' if on_pair['wide'] else 'no'}, parallel "
                                             f"{'yes' if on_pair['parallel'] else 'no'}): a drawn wall that is not that pair is not removed")
        if not pair_on_wall["stands"]:
            return AR.outcome(dec, "failed", f"{target['id']} runs on beyond the drawn pair {rec.get('id')} (only {pair_on_wall['covered']:.0%} of it lies on the "
                                             f"pair, at least {p['line_wall_overlap_share']:.0%}): it carries more than that pair, it stays a wall")
        building["walls"] = [w for w in building["walls"] if w is not target]
        building.setdefault("agent_removed_walls", []).append({"wall": target, "role": role, "decision": dec.get("id"), "model": dec.get("model"),
                                                              "round": dec.get("round"), "label": dec.get("label"),
                                                              "reason": str(dec.get("reason") or "")[:300], "measure": measure})
        return AR.outcome(dec, "applied", f"{target['id']} is {role}, no room needs it: removed (its record is kept in agent_removed_walls)",
                          {"role": ["wall", role], "wall": target["id"]})
    return AR.outcome(dec, "confirmed", f"{target_id} is {was or 'a wall'} already: nothing to change"
                      + (f" ({e.get('target')} in the packet: the wall {e['target_made_by']} made here)" if target_id != e.get("target") else ""),
                      {"wall": target_id} if role == "wall" and target_id in {w.get("id") for w in walls} else None)


def _extend_by_decision(building: dict, dec: dict, walls: list, p: dict, decisions=None, shifts=None) -> dict:
    """A ``line_role`` ``wall_extension`` applied (round R7, cause 1c): the built wall the verdict names lies on the drawn line (the verdict's
    own line of a picture box or entity, else the wall reader's pair record) and runs short of it: its ends go to the line's ends."""
    e = dec["effect"]
    lid = e.get("level")
    line = _moved(e["line"], lid, shifts) if e.get("line") else None
    if line is None:
        rec = _record(decisions, lid, e.get("entities"))
        line = (rec or {}).get("line")
    if not line:
        return AR.outcome(dec, "recorded", f"{e.get('target')}: the drawn line is not in this run (a stored reading holds no pair records); "
                                          f"the decision is recorded")
    wid = host_wall_id(walls, e, shifts)
    w = next((x for x in walls if x.get("id") == wid), None)
    if w is None:
        if e.get("target_made_by"):
            return AR.outcome(dec, "not_found", f"{e.get('wall')}: no wall made by {e['target_made_by']} stands in this run and none stands at the place the decision "
                                                f"recorded (within {p['ident_place_tol_m']:.1f} m): nothing is extended in another wall")
        return AR.outcome(dec, "not_found", f"{e.get('wall')}: no such wall on {lid}")
    ext = level_extension(building, w, line, p)
    if ext is None:
        return AR.outcome(dec, "confirmed", f"{w['id']} reaches both ends of {e.get('target')} already (or does not lie on it): nothing to extend",
                          {"wall": w["id"]})
    cut = extension_room_cut(building, w, ext, p)
    if cut >= p["line_cuts_room_share"]:
        return AR.outcome(dec, "failed", f"{w['id']}: the stretch that would extend it to {e.get('target')} runs inside a room over {cut:.0%} of its length: not extended")
    changed = apply_extension(building, w, ext, dec, line)
    return AR.outcome(dec, "applied", f"{w['id']} extended to the drawn line {e.get('target')}: {ext['start_m']:.2f} m at its start, {ext['end_m']:.2f} m at its end",
                      {"wall": w["id"], "extended": ext, "before": changed["before"], "after": changed["after"]})


FRAME_ROLES = ("door", "window")          # the stroke roles of a door or window frame: the line is the frame, not the wall it stands in
PAIR_KINDS = ("wall_or_notation", "wall_fill", "thin_wall", "wall_join", "wall_part")      # the wall reader's decision records of a drawn line or pair


def is_frame_layer(layer) -> bool:
    """Whether a layer (a name, or the pseudo-layer of a stroke role) draws door or window frames (``layer_names.layer_role``): round R7, cause 2."""
    from wenart.ingest.generic import layer_names as LN

    return bool(layer) and LN.layer_role(layer) in FRAME_ROLES


def frame_resolve(records, line, layer, ref, entity, p: dict, skip=None, glazed: bool = False) -> Optional[dict]:
    """The one rule for a ``wall`` answered on a line (round R7, cause 2, review pass 1 finding 1), shared by the line-set path, the picture-box path
    and the apply of an older decision: None when ``layer`` is no door or window frame layer. Otherwise ``{"frame": {ref, entity, layer, role,
    line}, "pair": <``frame_wall_of``'s record or None>, "unpaired": bool}``. With a wall pair beside the frame line (within ``frame_wall_reach_m``) the
    wall is the pair and the frame line is evidence. With none, ``unpaired`` is true (unless the answer is a glazed wall, which keeps its own line):
    a frame drawn alone is a glazed or framed front, the wall is BUILT on the line itself, ``inferred``, never rejected, and the self-check lists it
    (RC7, kind ``frame_wall_unpaired``). Pure."""
    from wenart.ingest.generic import layer_names as LN

    if not is_frame_layer(layer):
        return None
    fw = frame_wall_of(records, line, p, skip=skip)
    return {"frame": {"ref": ref, "entity": entity, "layer": layer, "role": LN.layer_role(layer), "line": [[round(q[0], 4), round(q[1], 4)] for q in line[:2]]},
            "pair": fw, "unpaired": fw is None and not glazed}


def frame_unpaired_note(frame: dict, p: dict) -> str:
    """The words of a wall built on a frame line with no wall pair beside it (one text for both paths)."""
    return (f"{frame.get('ref')} lies on the {frame.get('role')} frame layer {frame.get('layer')}: frame line, no wall pair within "
            f"{p['frame_wall_reach_m']:g} m; built on the line")


def frame_wall_of(records, line, p: dict, skip=None) -> Optional[dict]:
    """The wall a door or window frame line stands in (round R7, cause 2): the nearest drawn wall-layer pair of the wall reader's decision ``records``
    (kind in ``PAIR_KINDS`` on a layer that draws walls, its ``line`` the pair's centre line, building metres) that runs parallel to ``line`` (within
    ``line_pair_angle_deg``), along at least ``line_pair_overlap_share`` of it, with its centre line within ``frame_wall_reach_m`` of it. ``skip`` is the
    frame's own entity id. Returns ``{"id", "line", "width", "layer", "distance"}`` (``id``: the pair's entity ids) or None. A line on a frame layer is the
    frame: code never builds a wall on it where the drawing shows the wall beside it. Pure."""
    from shapely.geometry import LineString

    from wenart.ingest.generic import layer_names as LN

    g = LineString([tuple(line[0][:2]), tuple(line[-1][:2])])
    if g.length <= 1e-9:
        return None
    ang = math.atan2(g.coords[-1][1] - g.coords[0][1], g.coords[-1][0] - g.coords[0][0])
    best = None
    for r in records or []:
        ln = r.get("line")
        if r.get("kind") not in PAIR_KINDS or not ln or len(ln) < 2 or r.get("id") == skip or not LN.draws_walls(r.get("layer")):
            continue
        og = LineString([tuple(ln[0][:2]), tuple(ln[-1][:2])])
        if og.length <= 1e-9:
            continue
        d = abs(math.atan2(og.coords[-1][1] - og.coords[0][1], og.coords[-1][0] - og.coords[0][0]) - ang) % math.pi
        if math.degrees(min(d, math.pi - d)) > p["line_pair_angle_deg"]:
            continue
        dist = g.distance(og)
        if dist > p["frame_wall_reach_m"] or g.intersection(og.buffer(dist + p["frame_touch_tol_m"], cap_style=2)).length / g.length < p["line_pair_overlap_share"]:
            continue
        key = (round(dist, 3), -og.length)
        if best is None or key < best[0]:
            best = (key, {"id": r.get("id"), "line": [[round(c, 4) for c in og.coords[0]], [round(c, 4) for c in og.coords[-1]]],
                          "width": (r.get("features") or {}).get("width"), "layer": r.get("layer"), "distance": round(dist, 3)})
    return best[1] if best else None


# ------------------------------------------------------------------------------------------------------ room_add
def drawn_wall_lines(records) -> list:
    """The centre lines (building metres) of the drawn pairs the wall reader recorded on a layer that draws walls (``records``: the
    decision records of one level; any role the reader gave them): the walls a drawing shows that the reading may not have built.
    Round R3 (item 5)."""
    from wenart.ingest.generic import layer_names as LN

    out = []
    for r in records or []:
        line = r.get("line")
        if r.get("kind") in ("wall_or_notation", "wall_fill", "thin_wall", "wall_join", "wall_part") and line and len(line) == 2 \
                and LN.draws_walls(r.get("layer")) and math.hypot(line[1][0] - line[0][0], line[1][1] - line[0][1]) > 1e-6:
            out.append((tuple(line[0][:2]), tuple(line[1][:2])))
    return out


def snap_tol_m(p: dict, mpu: Optional[float] = None) -> float:
    """The snap tolerance of the face closer in metres (round R7, cause 1): ``room_face_snap_units`` drawing units (the drawing's own coordinate
    resolution, ``mpu`` metres per unit) kept between ``room_face_snap_m`` (a few mm: two lines the drawing draws as one meet within that) and
    ``room_face_snap_max_m`` (no drawing's units may make two walls a hand apart one). Without ``mpu`` (a verdict of an older run, a building with
    no scale) it is ``room_face_snap_m``. Pure."""
    lo, hi = float(p["room_face_snap_m"]), float(p["room_face_snap_max_m"])
    if not mpu or mpu <= 0:
        return lo
    return min(hi, max(lo, float(p["room_face_snap_units"]) * float(mpu)))


def _seg_inside(a, b, c, d, tol: float) -> bool:
    """Whether the segment ``a-b`` lies within ``tol`` of the segment ``c-d`` (both its ends do)."""
    return _seg_dist(a, c, d) <= tol and _seg_dist(b, c, d) <= tol


def dedupe_lines(lines: list, tol: float, rank: Optional[list] = None) -> tuple:
    """``(kept, duplicates)`` (round R7, cause 1): the lines of ``lines`` (``[(a, b), ...]``, building metres) with every duplicate drawn line
    left out, a duplicate being a line that lies within ``tol`` of another, longer (or equal and earlier) line over its whole length: a wall
    drawn twice, a line drawn again on another layer. ``rank`` (one number per line, the lower the more trusted: the built wall 0, a drawn line 1)
    keeps a built wall: a wall is never dropped for a drawn line, however long. ``kept`` is the list of the indices kept (the order of
    ``lines``); ``duplicates`` is ``[{"kept": index, "dropped": [indices]}]``, one row per kept line that has duplicates: the evidence the
    caller records once. A line of no length is kept alone. Pure."""
    n = len(lines)
    rank = list(rank) if rank is not None else [0] * n
    length = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in lines]
    owner: dict = {}
    for j in range(n):
        if length[j] <= 1e-9:
            continue
        best = None
        for i in range(n):
            if i == j or length[i] <= 1e-9 or i in owner:
                continue
            if rank[j] < rank[i]:
                continue                                                       # a built wall is never the duplicate of a drawn line
            if not _seg_inside(lines[j][0], lines[j][1], lines[i][0], lines[i][1], tol):
                continue
            longer = length[i] > length[j] + 1e-9 or (abs(length[i] - length[j]) <= 1e-9 and (rank[i] < rank[j] or i < j))
            if longer and (best is None or length[i] > length[best]):
                best = i
        if best is not None:
            owner[j] = best
    root = {}
    for j in owner:
        r = owner[j]
        while r in owner:
            r = owner[r]
        root[j] = r
    rows: dict = {}
    for j, r in root.items():
        rows.setdefault(r, []).append(j)
    return [i for i in range(n) if i not in owner], [{"kept": r, "dropped": sorted(js)} for r, js in sorted(rows.items())]


def snap_gaps(lines: list, reach: float, touch: float = 1e-3, jog: float = 0.0, collinear: Optional[float] = None, jogs: Optional[list] = None,
              gap: float = 0.0, gap_bridges: Optional[list] = None) -> list:
    """The short segments that close the gaps between drawn wall lines the way the builder joins walls (round R4, cause 3): a free end of a
    line (no other line within ``touch``) is carried along its own axis to the first other line within ``reach`` (a wall that stops a few
    cm short of the wall it belongs to); no line is moved or cut, the bridges are returned. ``lines``: ``[(a, b), ...]`` in building metres;
    ``reach``: the builder's join tolerance (``wall_join_m()``) and half the walls' thickness (the builder measures to the other wall's face,
    the lines here are centre lines).

    Round R7 (cause 1): ``touch`` is the snap tolerance (``snap_tol_m``). An end that lies within it of another line but does not touch it (a line
    drawn 1 mm off the line it belongs to) is no joined end: the polygonizer sees no contact there. It gets a hair of a bridge to the nearest
    point of that line; only an end that touches exactly is joined. The caller removes the duplicates first (``dedupe_lines``): a line drawn
    twice is not 'the other line' that joins an end. ``jog`` (``room_face_jog_m``): an end that no axis ray joins but that lies within ``jog``
    of another line (two wall lines drawn a few cm apart side by side, a jog in a wall run: the axis never meets the other line) is bridged to the
    nearest point of that line.

    Review pass 1 (finding 9): a ``reach`` that adds half a wall's thickness serves a corner or a T (the ray meets the other wall's FACE); a gap on
    the same axis is measured end to end, so ``collinear`` (``wall_join_m()``, no thickness added) limits it: collinear gaps up to the join
    tolerance close, and a jog (``jog``) may bridge across a door where a wall line crosses it. Both are for room faces only, never the walls.
    ``jogs`` (a list) receives one ``{"end", "to_line", "length_m"}`` per jog bridge made (review pass 2, P2-1: the jog is recorded).

    Round S6 (cause 2): ``gap`` (``room_face_gap_m``): two FREE ends of two different lines (an end no other line touches within ``touch`` and that no bridge
    above joined: the walls of a hull that stop a few decimetres short of each other, a pier's end and a front's end) that lie within ``gap`` of each
    other are bridged end to end, each end once, the nearest pairs first. The ends are the drawn ones: no line is moved or cut. It stays below any
    door's width, so a drawn opening is never closed; ``gap_bridges`` (a list) receives one ``{"from", "to", "length_m"}`` per bridge made."""
    from shapely.geometry import LineString, Point
    from shapely.ops import nearest_points
    from shapely.strtree import STRtree

    geoms = [LineString([a, b]) for a, b in lines if math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-9]
    if len(geoms) < 2:
        return []
    tree = STRtree(geoms)
    out = []
    for k, g in enumerate(geoms):
        (ax, ay), (bx, by) = g.coords[0], g.coords[-1]
        ln = g.length
        for (px, py), (dx, dy) in (((ax, ay), ((ax - bx) / ln, (ay - by) / ln)), ((bx, by), ((bx - ax) / ln, (by - ay) / ln))):
            pt = Point(px, py)
            near = [int(i) for i in tree.query(pt.buffer(max(reach, touch)))]
            close = [(geoms[i].distance(pt), i) for i in near if i != k]
            nearest = min(close, default=None)
            if nearest is not None and nearest[0] <= EXACT_TOUCH_M:
                continue                                              # joined: the end lies on the other line
            if nearest is not None and nearest[0] <= touch:
                q = nearest_points(geoms[nearest[1]], pt)[0]          # within the snap tolerance, not touching: a hair's bridge
                out.append(((px, py), (q.x, q.y)))
                continue
            ray = LineString([(px, py), (px + dx * reach, py + dy * reach)])
            best = None
            for i in near:
                if i == k:
                    continue
                hit = geoms[i].intersection(ray)
                if hit.is_empty:
                    continue
                for h in getattr(hit, "geoms", [hit]):
                    if h.geom_type == "LineString":                   # round R7: a line on the same axis (a collinear run with a gap): its near end
                        h = Point(min(h.coords, key=lambda c: math.hypot(c[0] - px, c[1] - py)))
                        if collinear is not None and pt.distance(h) > collinear:
                            continue                                    # review pass 1: end to end, no half thickness added
                    if h.geom_type == "Point":
                        d = pt.distance(h)
                        if best is None or d < best[0]:
                            best = (d, (h.x, h.y))
            if best is not None and best[0] > touch:
                out.append(((px, py), best[1]))
            elif best is None and jog > touch and nearest is not None and nearest[0] <= jog:
                q = nearest_points(geoms[nearest[1]], pt)[0]
                out.append(((px, py), (q.x, q.y)))
                if jogs is not None:
                    tl = geoms[nearest[1]].coords
                    jogs.append({"end": [round(px, 4), round(py, 4)], "to_line": [[round(c, 4) for c in tl[0]], [round(c, 4) for c in tl[-1]]],
                                 "length_m": round(math.hypot(q.x - px, q.y - py), 4)})
    if gap > touch:
        out += _gap_between_free_ends(geoms, tree, out, touch, gap, gap_bridges)
    return out


def _gap_between_free_ends(geoms: list, tree, bridges: list, touch: float, gap: float, record: Optional[list]) -> list:
    """The bridges of ``snap_gaps``' ``gap`` rule (round S6): the nearest pairs of free ends of different lines within ``gap``."""
    from shapely.geometry import LineString, Point

    bridge_geoms = [LineString([a, b]) for a, b in bridges]
    free = []
    for k, g in enumerate(geoms):
        for q in (g.coords[0], g.coords[-1]):
            pq = Point(q)
            if any(int(i) != k and geoms[int(i)].distance(pq) <= touch for i in tree.query(pq.buffer(touch))):
                continue                                              # another line touches this end: it is joined
            if any(bg.distance(pq) <= touch for bg in bridge_geoms):
                continue                                              # a bridge above joined it
            free.append((k, q))
    pairs = sorted((math.hypot(a[1][0] - b[1][0], a[1][1] - b[1][1]), i, j) for i, a in enumerate(free) for j, b in enumerate(free)
                   if i < j and a[0] != b[0] and math.hypot(a[1][0] - b[1][0], a[1][1] - b[1][1]) <= gap)
    used: set = set()
    out = []
    for d, i, j in pairs:
        if i in used or j in used:
            continue
        used.update((i, j))
        out.append((free[i][1], free[j][1]))
        if record is not None:
            record.append({"from": [round(free[i][1][0], 4), round(free[i][1][1], 4)], "to": [round(free[j][1][0], 4), round(free[j][1][1], 4)],
                           "length_m": round(d, 4)})
    return out


def open_ends(lines: list, bridges: list, point, reach: float, count: int, subject: int = None, touch: float = 1e-3, gap_min: float = 0.0) -> list:
    """The free ends of the wall network nearest ``point`` (round R5, cause 1): ``[(x, y, distance to the point, gap to the nearest other line)]``,
    the ends of a line within ``reach`` of the point that no other line (nor bridge) touches, nearest first, at most ``count``. Only the first
    ``subject`` lines (the walls; the rest are drawn lines that may bridge them) have their ends listed. They say where a face stays open, so a
    reader that wants the room closed knows which line to point at."""
    from shapely.geometry import LineString, Point
    from shapely.strtree import STRtree

    geoms = [LineString(list(ln)) for ln in list(lines) + list(bridges) if math.hypot(ln[1][0] - ln[0][0], ln[1][1] - ln[0][1]) > 1e-9]
    if len(geoms) < 2:
        return []
    tree = STRtree(geoms)
    here = Point(point[0], point[1])
    ends = set()
    for k, g in enumerate(geoms):
        if subject is not None and k >= subject:
            break
        for q in (g.coords[0], g.coords[-1]):
            pq = Point(q)
            d = pq.distance(here)
            if d > reach:
                continue
            others = [geoms[i].distance(pq) for i in (int(j) for j in tree.query(pq.buffer(reach))) if i != k]
            if any(o <= max(touch, gap_min) for o in others):
                continue                                            # an end that sits within drawing precision of another line is joined
            ends.add((round(q[0], 2), round(q[1], 2), round(d, 2), round(min(others), 2) if others else None))
    return sorted(ends, key=lambda e: e[2])[:count]


def open_ends_note(lines: list, bridges: list, point, p: dict, subject: int = None) -> str:
    """``"; free wall ends near the label: (x, y) 1.2 m from it, 0.6 m from the next wall, ..."`` (empty when none lies within reach)."""
    try:
        ends = open_ends(lines, bridges, point, float(p["room_open_end_reach_m"]), int(p["room_open_end_count"]), subject,
                         gap_min=float(p["room_open_end_gap_min_m"]))
    except (ValueError, TypeError, KeyError):
        return ""
    if not ends:
        return ""
    return "; free wall ends near the label: " + ", ".join(
        f"({x:g}, {y:g}) {d:g} m from it" + (f", {g:g} m from the next wall" if g is not None else "") for x, y, d, g in ends)


def room_face(building: dict, lid: str, point, lo: float, hi: float, p: dict, extra_lines=(), mpu: Optional[float] = None, info: Optional[dict] = None,
              snap_m: Optional[float] = None, _walls_only: bool = False, _cut_with=()) -> tuple:
    """``(polygon ring, area, why)``: the closed face of the level's walls round ``point`` (the wall centre lines, and ``extra_lines``: the
    drawn walls the reading did not build, noded and polygonized, the face cut back by half the walls' thickness), with its area inside
    ``[lo, hi]`` m2; ``(None, None, why)`` otherwise.

    Round R7 (cause 1): the lines are deduplicated first (``dedupe_lines``: a line drawn twice never counts as the line that joins another's end,
    and the face's evidence records it once), and an end that lies within the snap tolerance (``snap_tol_m``, ``mpu`` the drawing's metres per
    unit) of another line without touching it is bridged. ``snap_m`` overrides the tolerance (apply: the verdict's own). ``info`` (a dict the caller owns) receives ``{"snap_m", "duplicates": [{"line",
    "duplicates": [line, ...]}], "hair_bridges": n}``: what the closer did to the lines, for the verdict's evidence.

    Round S6 (cause 2): two free ends within ``room_face_gap_m`` of each other are bridged (``snap_gaps`` ``gap``: a wall that stops a few decimetres short
    of the wall it belongs to; each bridge in ``info["gap_bridges"]``, the drawn ends kept), and when the walls with the drawn lines hold no closed face round the point (a
    drawn symbol's arms, a column's cross, hold the free ends apart) the gaps are bridged on the built walls alone and the drawn lines only cut the face
    (``info["built_walls_only"]``: a drawn partition or shaft still bounds it, no end moves)."""
    from shapely.geometry import LineString, Point
    from shapely.ops import polygonize, unary_union

    walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
    if not walls and not extra_lines:
        return None, None, f"{lid} has no wall to close a room with"
    thick = sorted(float(w.get("thickness") or p["build_wall_thickness_m"]) for w in walls)[len(walls) // 2] if walls else p["build_wall_thickness_m"]
    lines = [(tuple(w["start"][:2]), tuple(w["end"][:2])) for w in walls] + [(tuple(a[:2]), tuple(b[:2])) for a, b in extra_lines]
    tol = float(snap_m) if snap_m else snap_tol_m(p, mpu)           # a verdict carries the tolerance it was measured with: apply uses the same
    keep, dups = dedupe_lines(lines, tol, [0] * len(walls) + [1] * len(extra_lines))
    subject = sum(1 for i in keep if i < len(walls))
    all_lines = lines
    lines = [lines[i] for i in keep]
    jog_list: list = []
    gap_list: list = []
    bridges = snap_gaps(lines, wall_join_m() + thick / 2.0, touch=tol, jog=float(p["room_face_jog_m"]), collinear=wall_join_m(), jogs=jog_list,
                        gap=float(p.get("room_face_gap_m") or 0.0), gap_bridges=gap_list)
    if info is not None:
        info.update(snap_m=round(tol, 4), hair_bridges=sum(1 for a, b in bridges if math.hypot(b[0] - a[0], b[1] - a[1]) <= tol + 1e-9),
                    duplicates=[{"line": [[round(c, 4) for c in all_lines[d["kept"]][0]], [round(c, 4) for c in all_lines[d["kept"]][1]]],
                                 "duplicates": [[[round(c, 4) for c in all_lines[j][0]], [round(c, 4) for c in all_lines[j][1]]] for j in d["dropped"]]}
                                for d in dups][:int(p["room_face_duplicates_max"])])
    cut = [LineString([tuple(a[:2]), tuple(b[:2])]) for a, b in _cut_with]
    faces = list(polygonize(unary_union([LineString(list(ln)) for ln in lines] + [LineString(list(b)) for b in bridges] + cut)))
    pt = Point(point[0], point[1])
    hit = [f for f in faces if f.contains(pt)]
    if not hit and extra_lines and not _walls_only:
        # the ends of the drawn lines (a symbol's arm, a column's cross) can keep the free wall ends from pairing: the pairing and the bridges are made
        # on the built walls alone, and the drawn lines then only CUT the face (a drawn partition or shaft still bounds it), never move an end
        again = room_face(building, lid, point, lo, hi, p, (), mpu=mpu, info=info, snap_m=snap_m, _walls_only=True, _cut_with=extra_lines)
        if again[0] is not None:
            if info is not None:
                info["built_walls_only"] = (f"the {len(all_lines) - len(walls)} drawn wall line(s) hold no closed face round the label together with the walls' own ends; "
                                            f"the gaps of the walls are bridged on the walls alone and the drawn lines still cut the face")
            return again
    if not hit:
        return None, None, "no closed face of the walls holds the label" + open_ends_note(lines, bridges, point, p, subject)
    closed = min(hit, key=lambda f: f.area)
    if info is not None:                                  # review pass 2 (P2-1): the jog bridges that close THIS face are recorded
        info["jog_bridges"] = [j for j in jog_list if closed.exterior.distance(Point(*j["end"])) < 1e-3]
        info["gap_bridges"] = [g for g in gap_list if closed.exterior.distance(Point(*g["from"])) < 1e-3 and closed.exterior.distance(Point(*g["to"])) < 1e-3]
    face = closed.buffer(-thick / 2.0)
    if face.is_empty or face.geom_type != "Polygon":
        return None, None, "the face of the walls round the label is too thin to hold a room"
    if not lo <= face.area <= hi:
        return None, round(face.area, 3), f"the closed face round the label is {face.area:.1f} m2, outside {lo:.1f} to {hi:.1f} m2"
    ring = [[round(x, 4), round(y, 4)] for x, y in list(face.exterior.coords)[:-1]]
    return ring, round(face.area, 3), None


OUTDOOR_ROOM_TYPES = ("balcony", "porch")          # the room types of the reader's list that are open strips of the facade (the type says it, never a label)


def _outdoor_space() -> dict:
    from wenart.levels import outdoor as OUT

    return OUT.SPACE


def level_facade(building: dict, lid: str):
    """The filled outline of the level's built walls (shapely, building metres: the union of the wall bodies with the holes they close filled), None when it has no wall. Pure (round R7, cause 3)."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    parts = []
    for w in building.get("walls") or []:
        if w.get("level_id") == lid and w.get("start") and w.get("end") and tuple(w["start"][:2]) != tuple(w["end"][:2]):
            parts.append(LineString([tuple(w["start"][:2]), tuple(w["end"][:2])]).buffer(float(w.get("thickness") or _p()["build_wall_thickness_m"]) / 2.0, cap_style=2))
    if not parts:
        return None
    from shapely.geometry import Polygon

    u = unary_union(parts)
    return unary_union([Polygon(g.exterior) for g in getattr(u, "geoms", [u]) if g.geom_type == "Polygon"] or [u])


def strip_depth(poly, facade) -> float:
    """How far a strip reaches out of the facade: the largest distance of its ring's corners from the level's wall outline (round R7, review pass 1,
    finding 7). Pure."""
    from shapely.geometry import Point

    return max((float(facade.distance(Point(c))) for c in poly.exterior.coords), default=0.0)


def strip_layer_ok(layer) -> bool:
    """A drawn line may close a strip of the facade when its layer is a wall, railing, outline or unknown building layer: not one whose name says
    dimension, hatch, text, door, window, furniture, site or any other role of its own (round R7, review pass 1, finding 7), and no layer that only
    annotates (level mark, axis, section, or one no plotter prints, Defpoints; the shared layer table, round S15 review R1b). Pure."""
    from wenart.ingest.generic import layer_names as LN
    from wenart.levels import outdoor as OUT

    if OUT.layer_skipped(layer) or OUT.layer_annotation(layer):
        return False
    role = LN.name_role(layer)
    return role is None or role in LN.WALL_ROLES


def strip_face(building: dict, lid: str, point, lo: float, hi: float, p: dict, strokes: list, info: Optional[dict] = None) -> tuple:
    """``(ring, area, why)`` (round R7, cause 3): the open strip of the facade a reader names where no label is drawn (a balcony, a porch) and the
    drawing closes with its own lines on the other sides: the face round ``point`` (the box the reader pointed at is the label place) of the drawn
    ``strokes`` (``[{"id", "pts", "layer"}]``, building metres; any drawn layer that is no text, hatch or dimension: the caller filters them) and the
    OUTLINE of the level's built walls, outside that outline (``levels.outdoor._faces``: free stroke ends bridged up to ``SPACE["gap_m"]``). It counts
    only where its area is inside ``[lo, hi]`` and its ring runs along the facade for at least ``railing_facade_min_m`` (a strip is a strip of the
    facade, not a loop of lines). ``info`` receives ``{"strokes", "layers", "facade_m", "bridges"}``, the evidence. Pure; the indoor face closer
    (``room_face``) is tried first and never changes."""
    from wenart.levels import outdoor as OUT

    facade = level_facade(building, lid)
    if facade is None or facade.is_empty:
        return None, None, f"{lid} has no wall to close a strip of the facade with"
    if not strokes:
        return None, None, "no drawn line lies near the box"
    faces = OUT._faces(tuple(point[:2]), strokes, facade, OUT.SPACE["gap_m"])
    if not faces:
        return None, None, "no closed face of the drawn lines and the facade holds the box"
    need = float(OUT.SPACE["railing_facade_min_m"])
    best = None
    why = "no face of the drawn lines and the facade holds the box"
    for f in faces:
        poly = f["polygon"]
        along = float(poly.exterior.intersection(facade.buffer(p["strip_touch_tol_m"])).length)
        depth = strip_depth(poly, facade)
        if not lo <= poly.area <= hi:
            why = f"the strip of drawn lines and the facade round the box is {poly.area:.1f} m2, outside {lo:.1f} to {hi:.1f} m2"
        elif depth > float(p["strip_depth_max_m"]):
            why = f"the strip round the box reaches {depth:.1f} m out of the facade, more than {float(p['strip_depth_max_m']):g} m: it is no balcony or porch"
        elif along < need:
            why = f"the strip round the box runs {along:.2f} m along the facade, under {need:.1f} m: it is no strip of the facade"
        elif best is None or poly.area < best[0].area:
            best = (poly, along, f)
    if best is None:
        return None, None, why
    poly, along, f = best
    ring = [[round(x, 4), round(y, 4)] for x, y in list(poly.exterior.coords)[:-1]]
    if info is not None:
        by_id = {s["id"]: s for s in strokes}
        info.update(strokes=list(f["ids"]), layers=sorted({str(by_id[i].get("layer") or "") for i in f["ids"] if i in by_id}),
                    facade_m=round(along, 3), bridges=len(f["bridges"]))
    return ring, round(poly.area, 3), None


def rectangle_face(building: dict, lid: str, point, stated, rtype: str, strokes: list, info: Optional[dict] = None, p: Optional[dict] = None) -> tuple:
    """``(ring, area, why)`` (round S15, 17 Dec 2026; real13's balcony boxes the reader pointed at were refused: "no closed face of the drawn
    lines and the facade holds the box"): the rectangle the drawing draws round ``point`` (``levels.outdoor.drawn_rectangle``: strokes of every
    layer that is no annotation, ``strokes`` in building metres, and the outline of the level's built walls) when no closed face of
    ``strip_face`` holds it. With a printed area (``stated``) the rectangle is within ``outdoor_area_tol`` of it; without, a typical size of the
    kind. ``info`` receives the ``strip_face`` record (``strokes``, ``layers``, ``facade_m``, ``bridges``) plus ``rectangle: True``. Pure."""
    from shapely.geometry import Polygon

    from wenart.levels import outdoor as OUT

    facade = level_facade(building, lid)
    if facade is None or facade.is_empty:
        return None, None, f"{lid} has no wall to lean a drawn rectangle on"
    if not strokes:
        return None, None, "no drawn line lies near the box"
    rec = OUT.drawn_rectangle(tuple(point[:2]), strokes, facade, stated, (), rtype)
    if rec is None:
        return None, None, ("no rectangle of drawn lines (four sides drawn, leaning on the facade" + (f", within {OUT.SPACE['outdoor_area_tol']:.0%} of the "
                            f"printed {stated:g} m2" if stated else ", of a typical size") + ") holds the box")
    if p is not None:                       # the same bound as a strip: a balcony or porch reaches at most ``strip_depth_max_m`` out of the facade
        depth = strip_depth(Polygon(rec["polygon"]), facade)
        if depth > float(p["strip_depth_max_m"]):
            return None, None, (f"the rectangle round the box reaches {depth:.1f} m out of the facade, more than {float(p['strip_depth_max_m']):g} m: "
                                f"it is no balcony or porch")
    dr = rec["drawn_rectangle"]
    if info is not None:
        info.update(strokes=list(dr["edge_ids"]), layers=list(rec["layers"]), facade_m=max(float(dr["facade_m"]), 0.001), bridges=0, rectangle=True,
                    reason=rec["reason"])
    return rec["polygon"], rec["area_m2"], None


def strip_evidence(strip: Optional[dict]) -> str:
    """The evidence text of a strip face (round R7, cause 3), empty when the room has none."""
    if not strip:
        return ""
    return (f"; the open strip is closed by {len(strip.get('strokes') or [])} drawn line(s) ({', '.join(str(i) for i in (strip.get('strokes') or [])[:6])}; "
            f"layer {', '.join(strip.get('layers') or []) or 'none'}) and runs {strip.get('facade_m')} m along the facade wall")


def face_evidence(info: Optional[dict]) -> str:
    """The evidence text of a face the closer drew round duplicate lines (round R7, cause 1): each kept line with the lines drawn on it again,
    written once; empty when there are none."""
    rows = (info or {}).get("duplicates") or []
    out = ""
    if rows:
        out = "; duplicate drawn lines (within " + f"{(info or {}).get('snap_m', 0):g} m) recorded once: " + "; ".join(
            f"{d['line']} repeated by {len(d['duplicates'])} line(s) {d['duplicates'][:3]}" for d in rows[:4])
    return out + jog_evidence(info) + gap_evidence(info)


def gap_evidence(info: Optional[dict]) -> str:
    """The evidence text of what round S6 did to close a face: each gap between two free wall ends that was bridged (the drawn ends are kept), and
    the built-walls-only retry; empty when neither happened."""
    rows = (info or {}).get("gap_bridges") or []
    out = ""
    if rows:
        out += "; " + f"{len(rows)} gap(s) between two free wall ends bridged in the face only (the drawn ends are kept): " + ", ".join(
            f"{g['from']} to {g['to']} {g['length_m']:g} m" for g in rows[:4])
    if (info or {}).get("built_walls_only"):
        out += "; " + str(info["built_walls_only"])
    return out


def jog_evidence(info: Optional[dict]) -> str:
    """The evidence text of the jog bridges that close a face (review pass 2, P2-1): each free end, the line it was bridged to and the length; empty when none."""
    rows = (info or {}).get("jog_bridges") or []
    if not rows:
        return ""
    return "; the face is closed by " + f"{len(rows)} jog bridge(s) (a free wall end joined to the nearest line, room faces only): " + "; ".join(
        f"end {j['end']} to the line {j['to_line']}, {j['length_m']:g} m" for j in rows[:4])


def add_room(building: dict, dec: dict, params: dict, decisions=None, shifts=None) -> dict:
    """``room_add`` applied (module docstring). Round R3 (item 5): an answer by ``type`` (a picture box where no label is drawn) closes the
    face from the built and the drawn walls (``drawn_wall_lines`` of ``decisions``; the stored outline of the verdict when this run has none),
    names the room by its type (the role name, ``label_inferred``) and keeps the dimension texts of the box as evidence."""
    from shapely.geometry import Point, Polygon

    from wenart import building as B

    p = _p()
    e = dec["effect"]
    lid, at = e.get("level"), e.get("at")
    if not lid or not at:
        return AR.outcome(dec, "failed", "the label has no place in the building frame")
    at = _moved([at], lid, shifts)[0]                           # the verdict's metres are the packet's, a pinned level stands off by its pin
    rooms = [r for r in building.get("rooms") or [] if r.get("level_id") == lid and len(r.get("polygon") or []) >= 3]
    for r in rooms:
        g = Polygon(r["polygon"])
        if g.is_valid and g.contains(Point(at[0], at[1])):
            return AR.outcome(dec, "confirmed", f"{r['id']} ({r.get('label')}) covers the label of {e.get('target')} already")
    by_type = bool(e.get("by_type"))
    lo, hi = e.get("area_limits") or p[f"room_{e['size']}_m2"]
    face_info: dict = {}
    ring, area, why = room_face(building, lid, at, lo, hi, p, drawn_wall_lines((decisions or {}).get(lid)), info=face_info,
                                snap_m=(e.get('face') or {}).get('snap_m'))   # round R4 (cause 3): a label's face counts the drawn lines too; R7: the verdict's snap tolerance
    if ring is None and by_type and e.get("polygon") and not (decisions or {}).get(lid) and not e.get("strip"):
        ring, area, why = _moved(e["polygon"], lid, shifts), e.get("area_m2"), None   # a stored reading holds no pair records: the verdict's own outline
    if ring is None and by_type and e.get("strip") and e.get("polygon"):
        # round R7 (cause 3): a strip of the facade was closed by drawn lines the apply has no records of: the verdict's outline stands where the walls
        # it was closed against still stand (it runs along them) and it still lies outside the level's wall outline
        from shapely.geometry import Polygon as _P

        cand = _moved(e["polygon"], lid, shifts)
        facade = level_facade(building, lid)
        gp = _P(cand)
        if facade is not None and gp.is_valid and gp.buffer(p["strip_touch_tol_m"]).intersection(facade).length > 0 and gp.intersection(facade).area <= p["room_overlap_max"] * gp.area \
                and gp.exterior.intersection(facade.buffer(p["strip_touch_tol_m"])).length >= float(_outdoor_space()["railing_facade_min_m"]) \
                and strip_depth(gp, facade) <= float(p["strip_depth_max_m"]):
            ring, area, why = cand, e.get("area_m2"), None
        else:
            why = "the strip of the facade the verdict closed is not outside the level's walls any more, or no wall stands along it"
    if ring is None:
        return AR.outcome(dec, "failed", f"{e.get('target')}: {why}")
    g = Polygon(ring)
    for r in rooms:
        o = Polygon(r["polygon"])
        if o.is_valid and g.intersection(o).area > p["room_overlap_max"] * g.area:
            return AR.outcome(dec, "failed", f"the face round {e.get('target')} overlaps the room {r['id']}: not added")
    n = sum(1 for r in building.get("rooms") or [] if str(r.get("id", "")).startswith(f"r_{lid}_a")) + 1
    label = str(e.get("label") or "").strip()
    ev = AR.evidence(dec, "reading_agent_room")
    if by_type:
        ev.update(method="inferred", entity=e.get("target"), text=None,
                  note=f"no label is drawn in the closed face of the built and drawn walls of {lid} ({area:.1f} m2): the reader names it a "
                       f"{e.get('type')}; dimension texts in the box: {', '.join(e.get('evidence_texts') or []) or 'none'}; {dec.get('reason')}"
                       + face_evidence(face_info) + strip_evidence(e.get("strip")))
        room = {"id": f"r_{lid}_a{n}", "level_id": lid, "label": label, "label_raw": None, "room_type": SCHEMA_ROOM_TYPE.get(e["type"], e["type"]), "polygon": ring,
                "area_computed": area, "area_label": None, "status": "unverified", "inferred": True, "evidence": [ev],
                "label_inferred": {"method": "agent_type", "role": e["type"], "reason": f"no text names it: the reader named it a {e['type']} "
                                                                                       f"({dec.get('reason')})"},
                "label_role": True, "label_placeholder": None, **made_fields(dec),
                "adjusted_by_ai": AR.adjusted(dec, "reading_agent_room", {"added": [None, f"r_{lid}_a{n}"]})}
        if e["type"] in SCHEMA_ROOM_TYPE:
            room["room_use"] = e["type"]                      # the schema has no such room type: ``room_use`` says what the room is (``room_names``' dressing rooms do the same)
        room.setdefault("has_documented_furniture", False)   # the schema requires both; a room the reader adds holds no drawn furniture
        room.setdefault("style_override", None)
        building.setdefault("rooms", []).append(room)
        how = "the open strip of the drawn lines and the facade" if e.get("strip") else "the closed face of the built and drawn walls"
        return AR.outcome(dec, "applied", f"{room['id']}: a {e['type']} ({label!r}, inferred), {area:.1f} m2 on {lid} ({how})", {"room": room["id"]})
    ev.update(entity=e.get("target"), text=label, note=f"the label {label!r} ({e.get('target')}) inside the closed face of the walls of {lid}: "
                                                      f"{area:.1f} m2 ({e['size']}); {dec.get('reason')}" + face_evidence(face_info))
    room = {"id": f"r_{lid}_a{n}", "level_id": lid, "label": label.title(), "label_raw": label, "room_type": B.room_type_for(label, area),
            "polygon": ring, "area_computed": area, "area_label": None, "status": "unverified", "inferred": True, "evidence": [ev],
            **made_fields(dec),
            "adjusted_by_ai": AR.adjusted(dec, "reading_agent_room", {"added": [None, f"r_{lid}_a{n}"]})}
    room.setdefault("has_documented_furniture", False)
    room.setdefault("style_override", None)
    building.setdefault("rooms", []).append(room)
    return AR.outcome(dec, "applied", f"{room['id']}: {label!r}, {area:.1f} m2 on {lid} (the closed face round the label)", {"room": room["id"]})


# ------------------------------------------------------------------------------------------------------ opening_merge
def entrances_through_merge(building: dict, ids: list, merged: dict) -> list:
    """``site.entrances`` after two openings became one (review pass 3 of L3, S2: ``d_L-1_002`` merged into ``o_L-1_m1`` left
    the entrance record on an id that no opening has, and the next ``infer_levels`` lost its ``main`` flag): the record of a
    merged door now names the merged opening and keeps ``main`` and ``main_reason``; one record when both leaves had one
    (the main one, else the first); a merge that is no door leaves no entrance (``site.entrances_removed``, with the reason).
    Returns the ids of the records it rewrote (mutates ``building``)."""
    site = building.get("site")
    if not isinstance(site, dict) or not isinstance(site.get("entrances"), list):
        return []
    hit = [e for e in site["entrances"] if isinstance(e, dict) and e.get("door_id") in ids]
    if not hit:
        return []
    keep = next((e for e in hit if e.get("main")), hit[0])
    rest = [e for e in site["entrances"] if e not in hit]
    if merged.get("type") != "door":
        site["entrances"] = rest
        site.setdefault("entrances_removed", []).extend(
            dict(e, removed_by="opening_merge", removed_reason=f"{e.get('door_id')} merged into {merged['id']}, a "
                 f"{merged.get('type')}: no entrance") for e in hit)
        return [e.get("door_id") for e in hit]
    was = keep.get("door_id")
    keep["door_id"] = merged["id"]
    if was != merged["id"]:
        keep["merged_from"] = list(ids)
    if any(e.get("main") for e in hit):
        keep["main"] = True
        keep["main_reason"] = keep.get("main_reason") or next((e.get("main_reason") for e in hit if e.get("main_reason")), None)
    site["entrances"] = [e for e in site["entrances"] if e not in hit or e is keep]
    return [e.get("door_id") for e in hit]


def merge_openings(building: dict, dec: dict, params: dict) -> dict:
    """``opening_add`` on two openings applied (round R3, item 5): the two leaves of one wall become ONE opening of the drawn type and the
    width their size tags sum to, centred on the span both covered; the originals are removed and kept in ``building["agent_merged_openings"]``."""
    p = _p()
    e = dec["effect"]
    ids = list(e.get("targets") or [])
    ops = {o.get("id"): o for o in building.get("openings") or []}
    if any(i not in ops for i in ids):
        merged = [o for o in building.get("openings") or [] if sorted(o.get("merged_from") or []) == sorted(ids)]
        if merged:
            return AR.outcome(dec, "confirmed", f"{merged[0]['id']} is the merge of {', '.join(ids)} already")
        return AR.outcome(dec, "failed", f"{', '.join(i for i in ids if i not in ops)} is no opening of this reading: nothing to merge")
    a, b = ops[ids[0]], ops[ids[1]]
    wall = next((w for w in building.get("walls") or [] if w.get("id") == a.get("wall_id")), None)
    if wall is None or a.get("wall_id") != b.get("wall_id"):
        return AR.outcome(dec, "failed", f"{ids[0]} and {ids[1]} no longer stand in one wall of this reading")
    (x0, y0), (x1, y1) = wall["start"], wall["end"]
    ln = _wall_length(wall)
    if ln <= 0:
        return AR.outcome(dec, "failed", f"{wall.get('id')} has no length")
    ux, uy = (x1 - x0) / ln, (y1 - y0) / ln

    def along(o):
        return (o["center"][0] - x0) * ux + (o["center"][1] - y0) * uy
    lo = min(along(a) - float(a["width"]) / 2.0, along(b) - float(b["width"]) / 2.0)
    hi = max(along(a) + float(a["width"]) / 2.0, along(b) + float(b["width"]) / 2.0)
    width = float(e["width"])
    mid = (lo + hi) / 2.0
    centre = [round(x0 + ux * mid, 4), round(y0 + uy * mid, 4)]
    n = sum(1 for o in building.get("openings") or [] if str(o.get("id", "")).startswith(f"o_{e.get('level')}_m")) + 1
    ev = AR.evidence(dec, "reading_agent_opening_merge")
    ev.update(note=f"{ids[0]} and {ids[1]} stand side by side in {wall['id']} and their drawn size tags {', '.join(e.get('tags') or [])} sum to one "
                   f"{e.get('type')} of {width:.2f} m: {dec.get('reason')}")
    o = {"id": f"o_{e.get('level')}_m{n}", "type": e["type"], "level_id": e.get("level"), "wall_id": wall["id"], "center": centre, "width": round(width, 3),
         "height": max(float(a.get("height") or 0), float(b.get("height") or 0)) or None,
         "sill_height": 0.0 if e["type"] == "door" else next((x.get("sill_height") for x in (a, b) if x.get("type") == "window"), a.get("sill_height")),
         "swing_side": next((x.get("swing_side") for x in (a, b) if x.get("swing_side")), None), "status": "unverified", "inferred": True, "merged_from": ids,
         **made_fields(dec), "evidence": [ev] + [x for src in (a, b) for x in (src.get("evidence") or [])][:6],
         "adjusted_by_ai": AR.adjusted(dec, "reading_agent_opening_merge", {"merged": [ids, f"o_{e.get('level')}_m{n}"]})}
    if o["height"] is None:
        o.pop("height")
    building["openings"] = [x for x in building["openings"] if x.get("id") not in ids] + [o]
    entrances_through_merge(building, ids, o)
    building.setdefault("agent_merged_openings", []).append({"opening": o["id"], "from": [a, b], "decision": dec.get("id"), "model": dec.get("model"),
                                                            "round": dec.get("round"), "label": dec.get("label"),
                                                            "reason": str(dec.get("reason") or "")[:300]})
    return AR.outcome(dec, "applied", f"{o['id']}: one {e['type']} of {width:.2f} m from {ids[0]} and {ids[1]} in {wall['id']}",
                      {"opening": o["id"], "merged": ids})


# ------------------------------------------------------------------------------------------------------ opening_add
def add_opening(building: dict, dec: dict, params: dict, shifts=None) -> dict:
    """``opening_add`` applied (module docstring). Round R7 (cause 2): an ``opening_add`` on a drawn door or window line (``effect.openings``, the size tags
    beside it that have no opening) cuts those openings in the built wall that hosts the line (``effect.wall``), the tag as evidence, ``inferred``."""
    p = _p()
    e = dec["effect"]
    if e.get("openings"):
        lw = [w for w in building.get("walls") or [] if w.get("level_id") == e.get("level") and w.get("start") and w.get("end")]
        hid = host_wall_id(lw, e, shifts)                          # round R7 x R10 (merge): a host a decision made is found by its maker, not by its number
        host = next((w for w in lw if w.get("id") == hid), None)
        if host is None:
            if e.get("target_made_by"):
                return AR.outcome(dec, "not_found", f"{e.get('wall')}: no wall made by {e['target_made_by']} stands in this run and none stands at the place the decision "
                                                    f"recorded: the openings of {e.get('target')} are cut in no other wall")
            return AR.outcome(dec, "not_found", f"{e.get('wall')}: no such wall on {e.get('level')} to cut the openings of {e.get('target')} in")
        ids, skipped = cut_glazed_openings(building, host, e["openings"], dec, shifts, rule="reading_agent_frame_tag")
        if not ids:
            return AR.outcome(dec, "confirmed", f"{e.get('target')}: an opening stands at every drawn size tag already ({', '.join(str(x) for x in skipped)})")
        return AR.outcome(dec, "applied", f"{len(ids)} opening(s) cut in {host['id']} from the drawn size tags beside {e.get('target')} ({', '.join(ids)})"
                          + (f"; {len(skipped)} stand already" if skipped else ""), {"opening": ids[0], "openings": ids})
    lid, at, kind = e.get("level"), e.get("place"), e.get("type")
    if not lid or not at:
        return AR.outcome(dec, "failed", "the gap has no place in the building frame")
    ops = [o for o in building.get("openings") or [] if o.get("level_id") == lid and o.get("center")]
    near = min(ops, key=lambda o: math.hypot(o["center"][0] - at[0], o["center"][1] - at[1]), default=None)
    if near is not None and math.hypot(near["center"][0] - at[0], near["center"][1] - at[1]) <= AR.params()["place_tol_m"]:
        if near.get("type") == kind:
            return AR.outcome(dec, "confirmed", f"{near['id']} is a {kind} there already")
        return AR.retype_opening(building, dict(dec, effect=dict(e, op="opening_type", target=near["id"])), AR.params())
    walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
    wall = min(walls, key=lambda w: _seg_dist(at, w["start"], w["end"]), default=None)
    if wall is None or _seg_dist(at, wall["start"], wall["end"]) > float(wall.get("thickness") or p["build_wall_thickness_m"]) / 2.0 + p["opening_wall_reach_m"]:
        return AR.outcome(dec, "failed", f"no wall of {lid} lies within {p['opening_wall_reach_m']:.1f} m of {e.get('target')}: nothing to cut it in")
    (x0, y0), (x1, y1) = wall["start"], wall["end"]
    ln = _wall_length(wall)
    t = max(0.0, min(1.0, ((at[0] - x0) * (x1 - x0) + (at[1] - y0) * (y1 - y0)) / (ln * ln)))
    centre = [round(x0 + (x1 - x0) * t, 4), round(y0 + (y1 - y0) * t, 4)]
    width = float(e.get("width") or p["opening_width_door_m" if kind == "door" else "opening_width_window_m"])
    wmin = p["build_opening_width_min_m"]
    width = round(min(max(width, wmin), max(wmin, ln - p["build_opening_margin_m"])), 3)
    h = float(wall.get("height") or p["build_wall_height_m"])
    rp = AR.params()
    n = sum(1 for o in building.get("openings") or [] if str(o.get("id", "")).startswith(f"o_{lid}_a")) + 1
    ev = AR.evidence(dec, "reading_agent_opening")
    ev.update(entity=e.get("target"), note=f"the {kind} at {e.get('target')} (a gap or drawn symbol the reader pointed at): {dec.get('reason')}")
    o = {"id": f"o_{lid}_a{n}", "type": kind, "level_id": lid, "wall_id": wall["id"], "center": centre, "width": width,
         "height": min(rp["window_height_m"], h - rp["window_sill_m"]) if kind == "window" else min(rp["door_height_m"], h),
         "sill_height": rp["window_sill_m"] if kind == "window" else 0.0, "swing_side": None, "status": "unverified", "inferred": True,
         "assumed": ["height", "sill_height"] + (["width"] if not e.get("width") else []), "evidence": [ev],
         **made_fields(dec),
         "adjusted_by_ai": AR.adjusted(dec, "reading_agent_opening", {"added": [None, f"o_{lid}_a{n}"]})}
    building.setdefault("openings", []).append(o)
    return AR.outcome(dec, "applied", f"{o['id']}: a {kind} of {width:.2f} m in {wall['id']} at {e.get('target')}", {"opening": o["id"]})
