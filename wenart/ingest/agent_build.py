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

from wenart.ingest import agent_reading as AR

NON_WALL = ("notation", "frame", "stair_edge", "furniture")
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
        g = Polygon(r["polygon"])
        if not g.is_valid:
            g = g.buffer(0)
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


def cut_glazed_openings(building: dict, host: dict, ops: list, dec: dict, shifts=None, refused: Optional[list] = None) -> tuple:
    """The openings of a glazed wall (round R4, cause 4; ``verify.glazed_openings``): one per drawn size tag, in ``host``, at the tag's place
    projected on the wall, of the tag's type, width and height; the evidence is the tag's text (``entity``), as ``add_opening``'s is the gap's.
    An opening of the level that holds the place already is left (``skipped``). Returns ``(ids, skipped)``. Review S2: an opening as wide as the drawn line
    (``fills_line``, measured on the packet's reading) is clamped to the host of THIS run, between its ends (centred where the tag says, kept inside the
    wall); when the host is shorter by more than ``tag_fills_line_tol_m`` the line the tag measured is not this wall: the opening is not cut and the reason is
    appended to ``refused`` (``set_line_role`` says ``failed``). The solid margin ``build_opening_margin_m`` is the rule of a tag that does not fill its line
    (``verify.glazed_openings``); a tag that fills it has none by its own evidence."""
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
        if any(math.hypot(o["center"][0] - centre[0], o["center"][1] - centre[1]) <= float(o.get("width") or 0.0) / 2.0 + rp["place_tol_m"]
               for o in building.get("openings") or [] if o.get("level_id") == lid and o.get("center")):
            skipped.append(op.get("tag"))
            continue
        n = sum(1 for o in building.get("openings") or [] if str(o.get("id", "")).startswith(f"o_{lid}_a")) + 1
        ev = AR.evidence(dec, "reading_agent_glazed_wall")
        ev.update(entity=op.get("tag_id"), note=f"the drawn size tag {op.get('tag')!r} ({op.get('tag_id')}) beside {host['id']}: a {op['type']} of "
                                                f"{width:.2f} x {float(op['height']):.2f} m"
                                                + (f"; the tag is as wide as the drawn line ({float(op.get('tag_width') or width):.2f} m tag, {width:.2f} m line): "
                                                   f"the whole line is the opening, no solid margin" if op.get("fills_line") else "") + f"; {dec.get('reason')}")
        o = {"id": f"o_{lid}_a{n}", "type": op["type"], "level_id": lid, "wall_id": host["id"], "center": centre, "width": round(width, 3),
             "height": float(op["height"]), "sill_height": float(op["sill"]), "swing_side": None, "status": "unverified", "inferred": True,
             "size_tag": {"text": op.get("tag"), "w": width, "h": float(op["height"])}, "evidence": [ev], **made_fields(dec),
             "adjusted_by_ai": AR.adjusted(dec, "reading_agent_glazed_wall", {"added": [None, f"o_{lid}_a{n}"], "tag": op.get("tag")})}
        if op.get("assumed"):
            o["assumed"] = list(op["assumed"])
        if op.get("fills_line"):
            o["fills_line"] = True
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


def _set_line_role(building: dict, dec: dict, params: dict, decisions=None, shifts=None) -> dict:
    """The wall of a ``line_role`` decision (``set_line_role``)."""
    p = _p()
    e = dec["effect"]
    lid, role, was = e.get("level"), e.get("role"), e.get("was")
    walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
    target_id = target_wall_id(walls, e, shifts)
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
        if math.hypot(line[1][0] - line[0][0], line[1][1] - line[0][1]) <= 1e-6:
            return AR.outcome(dec, "failed", f"{e.get('target')}: the pair has no length")
        measured = bool(e["pair"]) if e.get("from_box") and "pair" in e else bool((rec.get("features") or {}).get("width"))
        width = float((rec.get("features") or {}).get("width") or p["line_wall_thickness_m"][0])
        thick = round(min(max(width, p["line_wall_thickness_m"][0]), p["line_wall_thickness_m"][1]), 3) if measured \
            else partition_thickness(building, lid, p)          # review fix S6: a single line is a partition, not the wall it meets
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
                       f"{was or 'notation'} ({rec.get('rule')}): {dec.get('reason')}")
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


def snap_gaps(lines: list, reach: float, touch: float = 1e-3) -> list:
    """The short segments that close the gaps between drawn wall lines the way the builder joins walls (round R4, cause 3): a free end of a
    line (no other line within ``touch``) is carried along its own axis to the first other line within ``reach`` (a wall that stops a few
    cm short of the wall it belongs to); no line is moved or cut, the bridges are returned. ``lines``: ``[(a, b), ...]`` in building metres;
    ``reach``: the builder's join tolerance (``wall_join_m()``) and half the walls' thickness (the builder measures to the other wall's face,
    the lines here are centre lines)."""
    from shapely.geometry import LineString, Point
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
            if any(i != k and geoms[i].distance(pt) <= touch for i in near):
                continue                                              # joined already
            ray = LineString([(px, py), (px + dx * reach, py + dy * reach)])
            best = None
            for i in near:
                if i == k:
                    continue
                hit = geoms[i].intersection(ray)
                if hit.is_empty:
                    continue
                for h in getattr(hit, "geoms", [hit]):
                    if h.geom_type == "Point":
                        d = pt.distance(h)
                        if best is None or d < best[0]:
                            best = (d, (h.x, h.y))
            if best is not None and best[0] > touch:
                out.append(((px, py), best[1]))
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


def room_face(building: dict, lid: str, point, lo: float, hi: float, p: dict, extra_lines=()) -> tuple:
    """``(polygon ring, area, why)``: the closed face of the level's walls round ``point`` (the wall centre lines, and ``extra_lines``: the
    drawn walls the reading did not build, noded and polygonized, the face cut back by half the walls' thickness), with its area inside
    ``[lo, hi]`` m2; ``(None, None, why)`` otherwise."""
    from shapely.geometry import LineString, Point
    from shapely.ops import polygonize, unary_union

    walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
    if not walls and not extra_lines:
        return None, None, f"{lid} has no wall to close a room with"
    thick = sorted(float(w.get("thickness") or p["build_wall_thickness_m"]) for w in walls)[len(walls) // 2] if walls else p["build_wall_thickness_m"]
    lines = [(tuple(w["start"][:2]), tuple(w["end"][:2])) for w in walls] + [(tuple(a[:2]), tuple(b[:2])) for a, b in extra_lines]
    bridges = snap_gaps(lines, wall_join_m() + thick / 2.0)
    faces = list(polygonize(unary_union([LineString(list(ln)) for ln in lines] + [LineString(list(b)) for b in bridges])))
    pt = Point(point[0], point[1])
    hit = [f for f in faces if f.contains(pt)]
    if not hit:
        return None, None, "no closed face of the walls holds the label" + open_ends_note(lines, bridges, point, p, len(walls))
    face = min(hit, key=lambda f: f.area).buffer(-thick / 2.0)
    if face.is_empty or face.geom_type != "Polygon":
        return None, None, "the face of the walls round the label is too thin to hold a room"
    if not lo <= face.area <= hi:
        return None, round(face.area, 3), f"the closed face round the label is {face.area:.1f} m2, outside {lo:.1f} to {hi:.1f} m2"
    ring = [[round(x, 4), round(y, 4)] for x, y in list(face.exterior.coords)[:-1]]
    return ring, round(face.area, 3), None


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
    ring, area, why = room_face(building, lid, at, lo, hi, p, drawn_wall_lines((decisions or {}).get(lid)))   # round R4 (cause 3): a label's face counts the drawn lines too
    if ring is None and by_type and e.get("polygon") and not (decisions or {}).get(lid):
        ring, area, why = _moved(e["polygon"], lid, shifts), e.get("area_m2"), None   # a stored reading holds no pair records: the verdict's own outline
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
                       f"{e.get('type')}; dimension texts in the box: {', '.join(e.get('evidence_texts') or []) or 'none'}; {dec.get('reason')}")
        room = {"id": f"r_{lid}_a{n}", "level_id": lid, "label": label, "label_raw": None, "room_type": SCHEMA_ROOM_TYPE.get(e["type"], e["type"]), "polygon": ring,
                "area_computed": area, "area_label": None, "status": "unverified", "inferred": True, "evidence": [ev],
                "label_inferred": {"method": "agent_type", "role": e["type"], "reason": f"no text names it: the reader named it a {e['type']} "
                                                                                       f"({dec.get('reason')})"},
                "label_role": True, "label_placeholder": None, **made_fields(dec),
                "adjusted_by_ai": AR.adjusted(dec, "reading_agent_room", {"added": [None, f"r_{lid}_a{n}"]})}
        if e["type"] in SCHEMA_ROOM_TYPE:
            room["room_use"] = e["type"]                      # the schema has no such room type: ``room_use`` says what the room is (``room_names``' dressing rooms do the same)
        building.setdefault("rooms", []).append(room)
        return AR.outcome(dec, "applied", f"{room['id']}: a {e['type']} ({label!r}, inferred), {area:.1f} m2 on {lid} (the closed face of the built "
                                          f"and drawn walls)", {"room": room["id"]})
    ev.update(entity=e.get("target"), text=label, note=f"the label {label!r} ({e.get('target')}) inside the closed face of the walls of {lid}: "
                                                      f"{area:.1f} m2 ({e['size']}); {dec.get('reason')}")
    room = {"id": f"r_{lid}_a{n}", "level_id": lid, "label": label.title(), "label_raw": label, "room_type": B.room_type_for(label, area),
            "polygon": ring, "area_computed": area, "area_label": None, "status": "unverified", "inferred": True, "evidence": [ev],
            **made_fields(dec),
            "adjusted_by_ai": AR.adjusted(dec, "reading_agent_room", {"added": [None, f"r_{lid}_a{n}"]})}
    building.setdefault("rooms", []).append(room)
    return AR.outcome(dec, "applied", f"{room['id']}: {label!r}, {area:.1f} m2 on {lid} (the closed face round the label)", {"room": room["id"]})


# ------------------------------------------------------------------------------------------------------ opening_merge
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
    building.setdefault("agent_merged_openings", []).append({"opening": o["id"], "from": [a, b], "decision": dec.get("id"), "model": dec.get("model"),
                                                            "round": dec.get("round"), "label": dec.get("label"),
                                                            "reason": str(dec.get("reason") or "")[:300]})
    return AR.outcome(dec, "applied", f"{o['id']}: one {e['type']} of {width:.2f} m from {ids[0]} and {ids[1]} in {wall['id']}",
                      {"opening": o["id"], "merged": ids})


# ------------------------------------------------------------------------------------------------------ opening_add
def add_opening(building: dict, dec: dict, params: dict) -> dict:
    """``opening_add`` applied (module docstring)."""
    p = _p()
    e = dec["effect"]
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
