"""One binding step for the size tags of a building (27 Nov 2026, audit fix round 5a, rule R09).

What: ``bind(b, texts_by_level) -> list[dict]`` runs after the openings are read (in ``completion``, before the core
rules): every size tag of a level (``tag_grammar.parse``; never one on a dimension or axis layer, never a stair
formula) binds to exactly one opening: the nearest whose wall it faces (within the opening's half width plus
``size_tags.bind_reach_m`` along the wall and the wall's half thickness plus it across it), nearest pairs first, one
tag an opening; an opening of the tag's own kind (a door for a door-high or door-coded tag, else a window) whose width
agrees comes first, then the nearest, the width only breaking a near tie (``NEAR_TIE_M``: a door read narrower than its
tag keeps it against a window of the tag's width beside it, TAGS-3). A tag a reader already bound to an opening (its evidence holds the tag's
text) stays that opening's. A glued 'K290/210' (K2 + 90 or 2.90 m, ``tag_grammar``) binds with the reading its
opening's width agrees with; it never sets a width alone (TAGS-1). Then the tag sets, in place and logged:

- the pieces of one window it spans: two or more windows on its wall (the same wall, the extent inside it:
  GENERAL-11), end to end (gaps under ``PIECE_GAP_M``: a mullion), whose extent is the tag's width within
  ``PIECE_TOL_M``, are one opening (the others go to ``openings_merged``): one window block insert split at its mullion
  is one window;
- the width, when the opening's agrees within ``size_tags.conflict_tol_m`` (else the read gap wins and a finding says so);
- the height, when the reading assumed it or gave none (a drawn height that differs by more than
  ``HEIGHT_FINDING_M`` is a finding); a window's assumed sill follows the reader's head rule (``WINDOW_HEAD_M`` less
  the height, at the floor from ``FULL_GLASS_M``: TAGS-7), and a doorless gap with a window tag is that window, at its
  sill (never a window-high hole at the floor: TAGS-6);
- floor-level glass: a window whose tag is a French window's ('FRANSIZ PENCERE') or at least ``tag_grammar
  .FULL_HEIGHT_CM`` high has its sill at the floor (``sill_height_source`` names the tag, so the architect's W3 keeps
  it as a French window with a guard over a drop); a tag never turns a drawn window into a door (28 Nov 2026, R09
  decision): only a balcony or terrace outside it, or the opening's own evidence on a door layer or block, makes it a
  glazed door (something to step onto: no guard, the space reachable); a tag whose code or words say door does the
  same for a window of door height;
- the door's record: ``door_tags`` and an evidence entry (rule ``own_door_tag``, as before), ``size_tag`` on every
  bound opening.

Why: real15's 'CK3 260/240' glass doors were built as 1.20 m windows, its garage bay 'CK3 350/220' as two windows,
real17's '180/210 FRANSIZ PENCERE' as two 0.8 x 1.2 m windows at sill 0.90, real10's '70/150' bound to nothing: every
reader bound tags its own way, and none set the height and the type from the tag.

``_same_tag_same_type``: one tag, one product: a window among doors bound to the same coded door-high tag is a door
only where it may be one by the rule above (a balcony or terrace outside, its own door evidence), never a French window
over a drop (TAGS-5); the operation names the tag only when the tag names one (TAGS-8). ``second_leaf`` widens a door
to its tag only inside its gap: never across a wall that meets its wall or over another opening (TAGS-4).

How: pure geometry on the building JSON (``completion.Level`` for what lies on either side), no AI.
"""
from __future__ import annotations

import copy
import math
from typing import Callable, Optional

from wenart.ingest import tag_grammar as TG
from wenart.drawn import keep_drawn

# ``size_tags.bind_reach_m`` (a tag binds to an opening within its half width plus this along its wall, and the wall's half
# thickness plus this across it) and ``size_tags.conflict_tol_m`` (the tag sets the width when the read width agrees within this)
# are read through ``size_tag_stacks.params()``: one home for each number (round S14, review R4).
HEIGHT_FINDING_M = 0.30         # a drawn height this far off the tag's is a finding
HEIGHT_TOL_M = 0.02
PIECE_GAP_M = 0.25              # pieces of one window this close end to end (a mullion) ...
PIECE_TOL_M = 0.15              # ... whose extent is the tag's width within this (or ``PIECE_TOL_SHARE`` of it, the
PIECE_TOL_SHARE = 0.05          # larger: a wide glass wall's frame) are one opening
DOOR_HIGH_CM = TG.DOOR_HIGH_CM
DOOR_LIKE_MAX_W_CM = 120        # a bare tag this narrow and door-high names a door, never a window
AT_GRADE_M = 0.60               # a storey whose floor stands this close to the ground is at grade
DOOR_MAX_W_M = 3.0              # a floor-level glazed opening this wide at most is a balcony's door (a tag saying door:
#                                 any width, a garage or a glass wall)
READER_RULES = ("size_tag", "size_tag_jamb", "size_tag_leaf_door", "own_door_tag", "door_tag", "framed_window")
BAY_SIDES = ("outside", "light_well")                  # round S14 (review M4): a fixed pane could close a balcony's only door run
FACADE_SIDES = ("outside", "balcony", "light_well")   # 5a3 (A5): what lies beyond an outer wall's gap (never 'void')
DROP_SIDES = ("outside", "void", "light_well", None)  # 5a3 (B6): a drop in front of an upper storey's opening
OWN_KIND_OFF_M = 0.5            # 5a3 (B5): the tag's own kind wins a near tie only within this of the tag's width
NEAR_TIE_M = 0.15               # 28 Nov 2026 (TAGS-3): openings this much farther than a tag's nearest are a near tie,
#                                 where the width agreeing decides; a farther one never wins on its width
WINDOW_HEAD_M = 2.2             # the generic reader's head rule (``core.WINDOW_HEAD_M``): a tagged window's head ...
FULL_GLASS_M = 2.0              # ... and floor-level glass from this height (``core.FULL_GLASS_M``; TAGS-7)


def _axis(w: dict):
    (ax, ay), (bx, by) = w["start"][:2], w["end"][:2]
    length = math.hypot(bx - ax, by - ay)
    if length < 1e-9:
        return None
    return (ax, ay), ((bx - ax) / length, (by - ay) / length), length


def _local(p, axis) -> tuple[float, float]:
    (ax, ay), (ux, uy), _ = axis
    dx, dy = p[0] - ax, p[1] - ay
    return dx * ux + dy * uy, -dx * uy + dy * ux


def _reach() -> float:
    from wenart.ingest import size_tag_stacks as SS

    return float(SS.params()["bind_reach_m"])


def _agree() -> float:
    from wenart.ingest import size_tag_stacks as SS

    return float(SS.params()["conflict_tol_m"])


def facing_distance(tag_xy, o: dict, wall: dict, reach: Optional[float] = None) -> Optional[float]:
    """The distance from a tag at ``tag_xy`` to opening ``o``'s span when the tag faces the opening's wall within
    ``reach`` (module docstring), else None (pure)."""
    axis = _axis(wall) if wall else None
    c = o.get("center")
    if axis is None or not c:
        return None
    reach = _reach() if reach is None else float(reach)
    s_t, n_t = _local(tag_xy, axis)
    s_o, n_o = _local(c[:2], axis)
    half = float(o.get("width") or 0.0) / 2.0
    if abs(n_t - n_o) > float(wall.get("thickness") or 0.2) / 2.0 + reach:
        return None
    along = max(0.0, abs(s_t - s_o) - half)
    if along > reach:
        return None
    return math.hypot(along, abs(n_t - n_o))


def kind_agrees(tag: TG.SizeTag, o: dict) -> bool:
    """A tag may bind to an opening of this type (pure): a door takes a door-high tag (``DOOR_HIGH_CM``) or one whose
    code or words say door, never one that says window; a window takes no low tag that says door (a door-high one
    may make it a door); a gap takes any."""
    if o.get("type") == "door":
        return not tag.says_window and (tag.says_door or tag.h_cm >= DOOR_HIGH_CM)
    if o.get("type") == "window":
        # a bare door-high, door-wide tag ('90/210') beside a window is a door's (the generic reader's door-like tag)
        door_like = tag.bare and tag.h_cm >= DOOR_HIGH_CM and tag.w_cm <= DOOR_LIKE_MAX_W_CM
        return not (tag.says_door and tag.h_cm < DOOR_HIGH_CM) and not door_like
    return True


def own_door_evidence(o: dict) -> Optional[str]:
    """What in an opening's own evidence says door (pure; R09 decision of 28 Nov 2026): an entity on a door layer or a
    door block (never a layer that also names windows, 'KAPI-PENCERE'); None without."""
    from wenart.ingest.generic import layer_names as LN

    from wenart.blender import architect_actions as AA

    for e in o.get("evidence") or []:
        if not isinstance(e, dict) or str(e.get("method") or "vector") != "vector":
            continue
        roles = LN.layer_roles(str(e.get("layer") or ""))
        if "door" in roles and "window" not in roles and "text" not in roles:
            return f"its entity on the door layer '{e.get('layer')}'"
        for name in str(e.get("block") or e.get("block_name") or "").split("/"):
            roles = LN.layer_roles(name) if name else set()
            if "door" in roles and "window" not in roles:
                return f"its door block '{name}'"
        # 28 Nov 2026 (round 5a2, OPENINGS2-3): a block whose strokes lie mostly on a door layer (real15's sliding
        # glass door block ASFWFGWG: 32 leaves on KAPI)
        if e.get("block_roles") and AA.block_says(e) == "door":
            n = e["block_roles"]
            return (f"its block {e.get('block') or ''} drawn on a door layer ({n.get('door', 0)} of "
                    f"{sum(int(v) for v in n.values())} strokes)").replace("block  drawn", "block drawn")
    return None


def _reader_tag(o: dict) -> Optional[str]:
    """The tag text a reader bound to ``o`` (its evidence), or None."""
    for e in o.get("evidence") or []:
        if not isinstance(e, dict) or e.get("rule") not in READER_RULES:
            continue
        for k in ("tag", "text"):
            v = e.get(k)
            if v and TG.parse(v) is not None:
                return str(v)
        reason = str(e.get("reason") or "")
        if "'" in reason:
            v = reason.split("'")[1]
            if TG.parse(v) is not None:
                return v
    return None


def merge_pieces(openings: list, walls: dict, tag: TG.SizeTag, tag_xy) -> Optional[tuple[dict, list]]:
    """``(host, pieces)``: the windows on one wall that the tag at ``tag_xy`` spans as one opening split at a mullion
    (module docstring), the host the piece nearest the tag; None when there are fewer than two (pure). Only pieces on
    the host's own wall run (its wall and the collinear walls joined to it end to end: GENERAL-11; ``_merge`` seats the
    opening on the run's wall that holds its middle); an ambiguous glued tag
    merges with the reading the pieces' extent agrees with (TAGS-1)."""
    if tag.ambiguous:
        for w_m in tag.widths:
            got = merge_pieces(openings, walls, tag.pick(w_m), tag_xy)
            if got is not None:
                return got
        return None
    best = None
    for o in openings:
        if o.get("type") != "window" or o.get("virtual") or not o.get("center"):
            continue
        w = walls.get(o.get("wall_id"))
        d = facing_distance(tag_xy, o, w) if w else None
        if d is not None and (best is None or d < best[0]):
            best = (d, o, w)
    if best is None:
        return None
    _d, host, wall = best
    axis = _axis(wall)
    s_tag, _n = _local(tag_xy, axis)
    _s, n_host = _local(host["center"][:2], axis)
    run, _span = wall_run(walls, wall)
    spans = []
    for o in openings:
        if o.get("type") != "window" or o.get("virtual") or not o.get("center"):
            continue
        if o.get("wall_id") not in run:
            continue                                    # GENERAL-11: a piece of a wall off the host's run is never merged
        s, n = _local(o["center"][:2], axis)
        if abs(n - n_host) > float(wall.get("thickness") or 0.2) / 2.0 + 0.05:
            continue
        half = float(o.get("width") or 0.0) / 2.0
        spans.append((s - half, s + half, o))
    spans.sort(key=lambda x: x[0])
    # the chain of pieces end to end through the host
    k = next(i for i, x in enumerate(spans) if x[2] is host)
    lo_i = hi_i = k
    while lo_i > 0 and spans[lo_i][0] - spans[lo_i - 1][1] <= PIECE_GAP_M and spans[lo_i - 1][1] <= spans[lo_i][0] + 0.05:
        lo_i -= 1
    while hi_i < len(spans) - 1 and spans[hi_i + 1][0] - spans[hi_i][1] <= PIECE_GAP_M \
            and spans[hi_i + 1][0] >= spans[hi_i][1] - 0.05:
        hi_i += 1
    # the pieces inside the tag's width around the tag's place on the wall
    chain = spans[lo_i:hi_i + 1]
    chain = [x for x in chain if x[0] >= s_tag - tag.w / 2.0 - PIECE_TOL_M - tag.w / 2.0
             and x[1] <= s_tag + tag.w / 2.0 + PIECE_TOL_M + tag.w / 2.0]
    if len(chain) < 2:
        return None
    lo, hi = min(x[0] for x in chain), max(x[1] for x in chain)
    if abs((hi - lo) - tag.w) > max(PIECE_TOL_M, PIECE_TOL_SHARE * tag.w) \
            or any(x[1] - x[0] > tag.w - 0.2 for x in chain):
        return None
    # (the merged extent is the pieces' own: a piece drawn past its wall's end, real15's garage bay, stays evidence;
    # what GENERAL-11 refuses is a piece of another wall, which the run above leaves out)
    return host, [x[2] for x in chain if x[2] is not host]


RUN_ANGLE_COS = 0.9995          # walls this parallel (about 1.8 degrees) ...
RUN_OFFSET_M = 0.05             # ... on one line within this, touching end to end within this, are one wall run


def wall_run(walls: dict, wall: dict) -> tuple[set, tuple[float, float]]:
    """The wall ids of ``wall``'s run (itself and the collinear walls joined to it end to end, transitively) and the
    run's span along ``wall``'s axis (pure)."""
    axis = _axis(wall)
    a0, _n = _local(wall["start"][:2], axis)
    a1, _n = _local(wall["end"][:2], axis)
    ids, lo, hi = {wall.get("id")}, min(a0, a1), max(a0, a1)
    cands = []
    for w in walls.values():
        if w.get("id") in ids or not w.get("start") or not w.get("end"):
            continue
        ax2 = _axis(w)
        if ax2 is None or abs(ax2[1][0] * axis[1][0] + ax2[1][1] * axis[1][1]) < RUN_ANGLE_COS:
            continue
        s0, n0 = _local(w["start"][:2], axis)
        s1, n1 = _local(w["end"][:2], axis)
        if abs(n0) > RUN_OFFSET_M or abs(n1) > RUN_OFFSET_M:
            continue
        cands.append((min(s0, s1), max(s0, s1), w.get("id")))
    grown = True
    while grown:
        grown = False
        for c0, c1, wid in cands:
            if wid not in ids and c0 <= hi + RUN_OFFSET_M and c1 >= lo - RUN_OFFSET_M:
                ids.add(wid)
                lo, hi = min(lo, c0), max(hi, c1)
                grown = True
    return ids, (lo, hi)


def _merge(b: dict, host: dict, pieces: list, wall: dict, tag: TG.SizeTag, why: str) -> None:
    """Host takes the pieces' extent (in place); the pieces go to ``openings_merged``."""
    axis = _axis(wall)
    spans = []
    for o in [host] + pieces:
        s, _n = _local(o["center"][:2], axis)
        half = float(o.get("width") or 0.0) / 2.0
        spans.append((s - half, s + half))
    lo, hi = min(a for a, _ in spans), max(c for _, c in spans)
    (ax, ay), (ux, uy), _ = axis
    _s, n = _local(host["center"][:2], axis)
    mid = (lo + hi) / 2.0
    cz = host["center"][2:] if len(host["center"]) > 2 else []
    keep_drawn(host, "width", host.get("width"))
    host["width"] = round(hi - lo, 4)
    host["center"] = [round(ax + ux * mid - uy * n, 4), round(ay + uy * mid + ux * n, 4)] + list(cz)
    walls_all = {w.get("id"): w for w in b.get("walls") or [] if w.get("level_id") == host.get("level_id")
                 and w.get("start") and w.get("end")}
    for wid in sorted(wall_run(walls_all, wall)[0]):
        w2 = walls_all.get(wid)
        s0, _n0 = _local(w2["start"][:2], axis)
        s1, _n1 = _local(w2["end"][:2], axis)
        if min(s0, s1) - 1e-6 <= mid <= max(s0, s1) + 1e-6:
            if wid != host.get("wall_id"):
                keep_drawn(host, "wall_id", host.get("wall_id"))
                host["wall_id"] = wid             # GENERAL-11: seated on the run's wall that holds its middle
            break
    ids = {o["id"] for o in pieces}
    b["openings"] = [o for o in b.get("openings") or [] if o.get("id") not in ids]
    for o in pieces:
        b.setdefault("openings_merged", []).append(dict(copy.deepcopy(o), merged_into=host["id"], corrected_by_ai={
            "by": "code", "rule": "size_tag_pieces", "evidence": [host["id"], o["id"]], "reason": why}))
    ev = host.setdefault("evidence", [])
    if isinstance(ev, list):
        ev.append({"file": _ev_file(host), "method": "vector", "confidence": 0.85, "rule": "size_tag_pieces",
                   "tag": tag.text, "note": why})


def cap_to_wall(b: dict, o: dict, conflict: Optional[Callable] = None, source: str = "size tag") -> Optional[dict]:
    """Review R5: an opening whose head (sill + height) stands over its host wall's top is capped at the wall (the wall's own height, the
    storey's ceiling when it has none): the drawn sill stays and the height is cut; an opening of a door's size (``door_size_min_h_m``
    or more) reaches the floor and is cut at the wall's top (a sill nobody drew is never made up); the opening keeps what the ``source``
    gave in ``size_over_wall`` and a ``size_tag_vs_wall`` conflict row
    (``conflict(kind, ids, description, resolution)``) says both values. Returns the record, None when the opening fits."""
    from wenart.ingest import size_tag_stacks as SS

    wall = next((w for w in b.get("walls") or [] if w.get("id") == o.get("wall_id")), None)
    lv = next((x for x in b.get("levels") or [] if x.get("id") == o.get("level_id")), None)
    top = (wall or {}).get("height") or (lv or {}).get("ceiling_height")
    h, sill = o.get("height"), float(o.get("sill_height") or 0.0)
    if not isinstance(h, (int, float)) or isinstance(h, bool) or not isinstance(top, (int, float)) or top <= 0:
        return None
    if sill + float(h) <= float(top) + float(SS.params()["wall_head_tol_m"]):
        return None
    new_sill = 0.0 if float(h) >= float(SS.params()["door_size_min_h_m"]) else sill
    new_h = round(min(float(h), float(top) - new_sill), 3)
    if new_h <= 0:
        return None
    hsrc = (wall or {}).get("height_source") if (wall or {}).get("height") else None
    hsrc = hsrc or (lv or {}).get("ceiling_height_source") or "not recorded"
    rec = {"kind": "size_tag_vs_wall", "opening": o["id"], "wall": o.get("wall_id"), "wall_height": round(float(top), 3), "wall_height_source": hsrc,
           "source": source,
           "given_height": round(float(h), 3), "given_sill": round(sill, 3), "built_height": new_h, "built_sill": round(new_sill, 3)}
    desc = (f"{o['id']}: the {source} gives {float(h):.2f} m on a {sill:.2f} m sill, its head {sill + float(h):.2f} m stands over the wall's top "
            f"{float(top):.2f} m (its height's source: {hsrc}{', an assumed number: a reader may confirm it' if 'assumed' in str(hsrc) else ''})")
    res = f"built {new_h:.2f} m high on a {new_sill:.2f} m sill (the head at the wall's top); the {source} is kept as evidence"
    keep_drawn(o, "height", o.get("height"))
    o["height"] = new_h
    if abs(new_sill - sill) > 1e-6:
        keep_drawn(o, "sill_height", o.get("sill_height"))
        o["sill_height"] = round(new_sill, 3)
    o["size_over_wall"] = rec
    if isinstance(o.get("size_from_tag"), dict):
        o["size_from_tag"]["height_built"] = new_h
    o.setdefault("evidence", []).append({"file": _ev_file(o), "method": "inferred", "confidence": 0.7, "rule": "size_tag_vs_wall",
                                         "note": f"{desc}: {res}"})
    if conflict is not None:
        conflict("size_tag_vs_wall", [o["id"]], desc, res)
    return rec


def _ev_file(o: dict) -> str:
    return next((e.get("file") for e in o.get("evidence") or [] if isinstance(e, dict) and e.get("file")), "") or ""


def _ground_zs(b: dict) -> list[float]:
    try:
        from wenart.ingest import core_rules as CR
        return list(CR.ground_zs(b))
    except Exception:  # noqa: BLE001 - no ground known: nothing stands at grade
        return []


def _outside_kind(level, o: dict) -> list:
    """What lies on either side of ``o`` (``completion.Level.kind_at`` at both faces), [] without its wall."""
    from wenart.ingest import completion as CP

    w = level.walls.get(o.get("wall_id"))
    if w is None or not o.get("center"):
        return []
    a, u, _ = CP._axis(w)
    n = (-u[1], u[0])
    reach = float(w.get("thickness") or 0.15) / 2.0 + CP.PROBE_M
    c = o["center"]
    return [level.kind_at((c[0] + k * n[0] * reach, c[1] + k * n[1] * reach), "") for k in (1, -1)]


def bind(b: dict, texts_by_level: Optional[dict], warn: Optional[Callable] = None, conflict: Optional[Callable] = None,
         drawn_by_level: Optional[dict] = None, next_id: Optional[Callable] = None) -> list[dict]:
    """The binding step (module docstring), in place. Returns one record per bound tag
    ``{"opening", "level_id", "tag", "set": [...], "finding"?}``; the findings also go to ``warn``.

    Round S14 (17 Dec 2026): the stacked tags (two numbers one over the other, a mark beside them: ``size_tag_stacks``) bind as
    the other tags do, by their numbers or their mark, or by a drawn leader line (``drawn_by_level``: ``Drawn`` of each level);
    every tag's candidates, the margin between the nearest two and the verdict go to
    ``level_inference.size_tag_bindings`` (one row each, ``contracts.check_size_tag_binding_row``); a tag whose width and its
    opening's drawn gap disagree is a conflict row (``conflict(kind, ids, description, resolution)``: the tag wins the height,
    the drawn gap the width); a verdict the agent pinned (``level_inference.agent_tag_bindings``) decides instead."""
    from wenart.ingest import completion as CP
    from wenart.ingest import size_tag_stacks as SS

    out: list[dict] = []
    sp = SS.params()
    agree = float(sp["conflict_tol_m"])
    rows: list[dict] = []
    pins = (b.get("level_inference") or {}).get("agent_tag_bindings") or {}
    levels = {lv["id"]: lv for lv in b.get("levels") or []}
    grounds = _ground_zs(b)
    # TAGS-1: the drawing's convention for a type number glued to the width ('K2100/210' proves 'K290/210' = K2 + 90)
    conv = TG.glued_convention([t for ts in (texts_by_level or {}).values() for t in ts or []])
    for lid, texts in sorted((texts_by_level or {}).items()):
        lv = levels.get(lid)
        if lv is None:
            continue
        tags = []
        lvl_texts = texts
        # round S14: two numbers one over the other, the mark beside them (the texts' own heights and rotations), before the
        # generic joiner sees their parts
        stacks = [st for st in SS.stacked_tags(texts, sp) if TG.parse(st["text"], st.get("layer"), conv) is not None
                  and not TG.parse(st["text"], st.get("layer"), conv).ambiguous]
        if stacks:
            gone = {id(x) for st in stacks for x in st["items"]}
            texts = [t for t in texts if id(t) not in gone]
        # round R5 (cause 6): a tag written as several short texts is one tag
        joined = TG.join_split(texts or [], lambda t: t.get("text"), lambda t: (t.get("x"), t.get("y")) if t.get("x") is not None and t.get("y") is not None else (0.0, 0.0),
                               lambda t: t.get("height"), lambda t: t.get("layer"), gap=TG.TAG_JOIN_GAP_M, convention=conv)
        if joined:
            gone = {id(x) for j in joined for x in j["items"]}
            texts = [t for t in texts if id(t) not in gone] + [
                {"text": j["text"], "layer": j["layer"], "x": j["centre"][0], "y": j["centre"][1], "height": j["height"],
                 "joined": [x.get("id") or x.get("text") for x in j["items"]]} for j in joined]
        for t in texts or []:
            tg = TG.parse(t.get("text"), t.get("layer"), conv)
            if tg is not None and t.get("x") is not None and t.get("y") is not None:
                tags.append((t, tg))
        for st in stacks:
            tags.append((st, TG.parse(st["text"], st.get("layer"), conv)))
        walls = {w["id"]: w for w in b.get("walls") or [] if w.get("level_id") == lid and w.get("start")}
        ops = [o for o in b.get("openings") or [] if o.get("level_id") == lid and not o.get("virtual")
               and o.get("type") in ("door", "window", "opening") and o.get("center") and o.get("wall_id") in walls
               and not o.get("lift_door")]
        if not ops and not tags:
            continue
        # 1. the pieces of one window a tag spans
        for t, tg in tags:
            if tg.says_door and tg.h_cm < DOOR_HIGH_CM:
                continue
            got = merge_pieces([o for o in ops if o.get("id") in {x.get("id") for x in b.get("openings") or []}],
                               walls, tg, (float(t["x"]), float(t["y"])))
            if got is None:
                continue
            host, pieces = got
            why = (f"{host['id']} and {', '.join(p['id'] for p in pieces)} lie end to end in one wall gap and the "
                   f"size tag '{tg.text}' gives their extent ({tg.w:.2f} m): one opening split at its mullion")
            _merge(b, host, pieces, walls[host["wall_id"]], tg, why)
            ops = [o for o in ops if o not in pieces]
            out.append({"opening": host["id"], "level_id": lid, "tag": tg.text, "set": ["pieces"], "reason": why})
        # 2. one tag an opening, nearest facing pairs first; a reader's binding stands
        bound: dict = {}
        used_t: set = set()
        texts_of = {i: str(t.get("text") or "").strip() for i, (t, _tg) in enumerate(tags)}
        for o in ops:
            rt = _reader_tag(o)
            if rt is None:
                continue
            i = next((i for i, s in texts_of.items() if i not in used_t and s == rt.strip()
                      and facing_distance((float(tags[i][0]["x"]), float(tags[i][0]["y"])), o,
                                          walls[o["wall_id"]], float(sp["reader_tag_reach_m"])) is not None), None)
            rtag = TG.parse(rt, None, conv)
            bound[o["id"]] = (i, rtag.pick(o.get("width")) if rtag is not None else None, 0.0)
            if i is not None:
                used_t.add(i)
        pairs = []
        cand_of: dict = {}
        pinned_of: dict = {}
        leader_of: dict = {}
        leader_info: dict = {}
        decided_of: dict = {}
        drawn = (drawn_by_level or {}).get(lid)
        for i, (t, tg) in enumerate(tags):
            if i in used_t:
                continue
            key = f"{lid}:{t.get('entity') or t.get('text')}"
            pin = pins.get(key)
            if pin == "notation":
                pinned_of[i] = "notation"
                continue
            mine = []
            for o in ops:
                if o["id"] in bound or not kind_agrees(tg, o):
                    continue
                at = [(float(t["x"]), float(t["y"]))]
                if t.get("mark"):
                    at.append((float(t["mark"]["x"]), float(t["mark"]["y"])))
                ds = [x for x in (facing_distance(q, o, walls[o["wall_id"]]) for q in at) if x is not None]
                if ds:
                    wd = min(abs(float(o.get("width") or 0) - w) for w in tg.widths)
                    mine.append((min(ds), wd, o["id"]))
            decided = None
            if t.get("stack") and drawn is not None:
                # a drawn leader line from the tag (or its circle) to an opening decides before the distance does; the facing
                # candidates stay, so the margin to them is measured and logged
                info: dict = {}
                ends = _leader_ends(drawn, t, [o for o in ops if o["id"] not in bound and kind_agrees(tg, o)], walls, sp, info)
                if ends:
                    by_o = {o["id"]: o for o in ops}
                    decided = leader_of[i] = ends[0][0]
                    leader_info[i] = info.get(decided)
                    if not any(oid == decided for _d, _w, oid in mine):
                        mine.append((ends[0][1], min(abs(float(by_o[decided].get("width") or 0) - w) for w in tg.widths), decided))
            if isinstance(pin, str) and pin != "notation":
                if any(oid == pin for _d, _w, oid in mine):
                    pinned_of[i] = decided = pin
                else:
                    po = next((o for o in ops if o["id"] == pin and o["id"] not in bound), None)
                    d = facing_distance((float(t["x"]), float(t["y"])), po, walls[po["wall_id"]], float(sp["bind_reach_m"])) if po else None
                    if d is not None:
                        pinned_of[i] = decided = pin
                        mine.append((d, min(abs(float(po.get("width") or 0) - w) for w in tg.widths), pin))
            decided_of[i] = decided
            cand_of[i] = sorted(mine)
            if not mine:
                continue
            # TAGS-3: an opening of the tag's own kind whose width agrees first (real06's 'K3-100/210' is its 0.95 m
            # door's, not the nearer 1.95 m gap's); then the nearest; the width agreeing breaks only a near tie
            # (``NEAR_TIE_M``): a window of the tag's width never takes a door's tag from the door it stands at
            own = "door" if tg.says_door or (not tg.says_window and tg.h_cm >= DOOR_HIGH_CM) else "window"
            types = {o["id"]: o.get("type") for o in ops}
            src = [x for x in mine if x[2] == decided_of.get(i)] if decided_of.get(i) else mine     # a leader's or the reader's pick alone competes
            dmin = min(x[0] for x in src)
            # 28 Nov 2026 (round 5a2, OPENINGS2-1): inside a near tie the opening of the tag's own kind comes before
            # the width; the width only breaks a tie between openings of one kind (a door read 0.55 m keeps its
            # 'K1 90/210' against the 0.90 m window beside it, the tag 0.6-0.7 m off the wall)
            # 5a3 (B5): ... only while its read width lies within ``OWN_KIND_OFF_M`` of the tag's (a 2.60 m sliding
            # door read as a window keeps its 'CK3 260/240' against a 0.90 m swing door beside it)
            pairs += [(not (types[oid] == own and wd <= agree), d > dmin + NEAR_TIE_M,
                       not (types[oid] == own and wd <= OWN_KIND_OFF_M), wd > agree, d, wd, i, oid)
                      for d, wd, oid in src]
        by_id = {o["id"]: o for o in ops}
        for _kind, _far, _other, _off, d, _wd, i, oid in sorted(pairs):
            if i in used_t or oid in bound:
                continue
            used_t.add(i)
            tg = tags[i][1]
            bound[oid] = (i, tg.pick(by_id[oid].get("width")) or tg, d)
        won = {i: (oid, d) for oid, (i, _tg, d) in bound.items() if i is not None}
        level = None
        for oid, (i, tg, d) in sorted(bound.items()):
            o = by_id[oid]
            if tg is None:
                continue
            t = tags[i][0] if i is not None else {}
            if level is None:
                level = CP.Level(b, lid, lvl_texts)
            others = [dd for dd, _w, oo in cand_of.get(i, []) if oo != oid] if i is not None else []
            margin = round(min(others) - d, 3) if others else None
            by = "leader" if leader_of.get(i) == oid else "agent" if pinned_of.get(i) == oid else "nearest"
            doubtful = bool(t.get("stack")) and margin is not None and (
                margin < float(sp["margin_low_m"]) if by == "nearest" else margin < 0.0 if by == "leader" else False)
            if doubtful:
                # review R7: two openings stand about as near; the size waits for the reader's decision (a question), it is
                # not applied at the confidence of a clear binding
                rec = _doubtful(o, tg, t, d, margin)
            else:
                rec = _apply(b, o, tg, t, d, level, lv, grounds, margin=margin, params=sp, conflict=conflict)
            if rec.get("finding") and warn:
                warn(f"size tags: {rec['finding']}")
            out.append(dict(rec, level_id=lid))
            if i is not None and (t.get("stack") or not (tg.says_door or tg.h_cm >= DOOR_HIGH_CM)):
                row = _row(lid, len(rows) + 1, t, tg, cand_of.get(i, []), oid, margin, rec, sp, by=by, doubtful=doubtful)
                if by == "leader" and leader_info.get(i):
                    row["leader"] = dict(leader_info[i])
                    if o.get("size_from_tag"):
                        o["size_from_tag"]["leader"] = dict(leader_info[i])
                        o.setdefault("evidence", []).append({"file": _ev_file(o), "method": "vector", "confidence": 0.8, "rule": "size_tag_leader",
                                                             "entity": leader_info[i].get("entity"), "layer": leader_info[i].get("layer"), "tag": tg.text,
                                                             "note": f"a drawn leader line joins the size tag '{tg.text}' to this opening"})
                rows.append(row)
        for i, (t, tg) in enumerate(tags):
            if i in won:
                continue
            if tg.says_door or (tg.h_cm >= DOOR_HIGH_CM and not tg.says_window):
                continue
            bay = None
            if not cand_of.get(i) and pinned_of.get(i) != "notation":
                if level is None:
                    level = CP.Level(b, lid, lvl_texts)
                bay = _glazed_bay(b, lid, t, tg, walls, level, sp, next_id, len(rows) + 1, conflict)
                if bay is not None:
                    out.append({"opening": bay["id"], "tag": tg.text, "set": ["glazed bay"], "level_id": lid})
                    if warn:
                        warn(f"size tags: {bay['adjusted_by_ai']['reason']}")
            row = _row(lid, len(rows) + 1, t, tg, cand_of.get(i, []), bay["id"] if bay else None, None, {"set": ["glazed bay"]} if bay else None, sp,
                       by="agent" if pinned_of.get(i) == "notation" else None, notation=pinned_of.get(i) == "notation")
            if bay:
                row["status"] = "bay"
            rows.append(row)
        if not bound:
            continue
        if level is None:
            level = CP.Level(b, lid, lvl_texts)
        z = lv.get("elevation")
        at_grade = (isinstance(z, (int, float)) and any(abs(g - float(z)) <= AT_GRADE_M for g in grounds)) \
            or (lv.get("order") == 0 and not lv.get("base_level_id"))
        out += _same_tag_same_type(lid, bound, by_id, level, at_grade, b)
    if rows:
        b.setdefault("level_inference", {})["size_tag_bindings"] = rows
    return out


def _tag_wins_height(o: dict, tg: TG.SizeTag, t: dict, w: float, window_tag: bool, margin: Optional[float], params: Optional[dict]) -> bool:
    """A stacked window tag whose width and the drawn gap's disagree still gives the height of the one window it stands at (pure):
    the binding's margin is not low and the two widths are within ``conflict_ratio`` of each other (else the tag may be another
    opening's: the drawn gap is kept and the row is asked)."""
    from wenart.ingest import size_tag_stacks as SS

    p = params or SS.params()
    if not (t.get("stack") and window_tag and o.get("type") in ("window", "opening") and w > 0):
        return False
    if margin is not None and margin < float(p["margin_low_m"]):
        return False
    lo, hi = (float(x) for x in p["conflict_ratio"])
    return lo <= tg.w / w <= hi


def _glazed_bay(b: dict, lid: str, t: dict, tg: TG.SizeTag, walls: dict, level, sp: dict, next_id: Optional[Callable], n: int,
                conflict: Optional[Callable] = None) -> Optional[dict]:
    """Round S14: a window size tag that binds to no opening, as wide as an outer wall's run (``bay_wall_share`` of it, at most
    ``bay_overhang_m`` more, at most ``bay_max_w_cm``) and standing at it, is a glazed bay: the run is drawn as glazing lines
    between its piers and the reading made it a wall. The bay is one fixed window of the run's width and the tag's height, at the floor
    from ``FULL_GLASS_M``, ``inferred`` with the tag as evidence, ``adjusted_by_ai`` rule ``size_tag_bay`` (None when nothing fits)."""
    from wenart.ingest import completion as CP

    if tg.says_door or not tg.says_window or tg.w_cm > float(sp["bay_max_w_cm"]):
        return None
    at = (float(t["x"]), float(t["y"]))
    best = None
    for w in walls.values():
        axis = _axis(w)
        if axis is None:
            continue
        s_t, n_t = _local(at, axis)
        s0, _ = _local(w["start"][:2], axis)
        s1, _ = _local(w["end"][:2], axis)
        if abs(n_t) > float(w.get("thickness") or 0.2) / 2.0 + float(sp["bind_reach_m"]) or not min(s0, s1) - float(sp["bind_reach_m"]) <= s_t <= max(s0, s1) + float(sp["bind_reach_m"]):
            continue
        ids, (lo, hi) = wall_run(walls, w)
        if not lo - float(sp["bind_reach_m"]) <= s_t <= hi + float(sp["bind_reach_m"]):
            continue
        run = hi - lo
        if not (float(sp["bay_wall_share"]) * run <= tg.w <= run + float(sp["bay_overhang_m"])):
            continue
        if best is None or abs(n_t) < best[0]:
            best = (abs(n_t), w, axis, ids, lo, hi)
    if best is None:
        return None
    _d, w, axis, ids, lo, hi = best
    covered = [o for o in b.get("openings") or [] if o.get("level_id") == lid and o.get("wall_id") in ids and o.get("center")
               and lo - 1e-6 <= _local(o["center"][:2], axis)[0] <= hi + 1e-6]
    if covered:
        return None                                      # the run carries an opening already: the tag labels that, not a bay
    (ax, ay), (ux, uy), _l = axis
    mid = (lo + hi) / 2.0
    c = (ax + ux * mid, ay + uy * mid)
    kinds = [level.kind_at((c[0] + k * (-uy) * (float(w.get("thickness") or 0.2) / 2.0 + CP.PROBE_M), c[1] + k * ux * (float(w.get("thickness") or 0.2) / 2.0 + CP.PROBE_M)), "")
             for k in (1, -1)]
    if not (kinds.count("room") == 1 and any(k in BAY_SIDES or k is None for k in kinds)):
        return None                                      # not a facade: a room on one side only (a balcony's door run is no bay)
    width = round(min(tg.w, hi - lo), 3)
    height = round(tg.h, 3)
    floor_level = tg.floor_level or tg.h >= FULL_GLASS_M
    sill = 0.0 if floor_level else round(max(0.0, WINDOW_HEAD_M - tg.h), 3)
    oid = next_id("window", lid) if next_id else f"win_{lid}_tag{n:03d}"
    reason = (f"the size tag '{tg.text}' ({tg.w:.2f} x {tg.h:.2f} m) stands at the wall run {w['id']} ({hi - lo:.2f} m, {', '.join(sorted(map(str, ids)))}) "
              f"that holds no opening: the run is a glazed bay of the tag's size ({width:.2f} m wide, {height:.2f} m high, sill {sill:.2f} m), fixed glazing between its piers")
    o = {"id": oid, "type": "window", "level_id": lid, "wall_id": w["id"], "center": [round(c[0], 4), round(c[1], 4)], "width": width,
         "height": height, "sill_height": sill, "swing_side": None, "status": "unverified", "inferred": True, "glazed_bay": True,
         "operation": "fixed", "operation_source": "size_tag", "assumed": [], "height_source": f"size tag '{tg.text}'",
         "sill_height_source": f"size tag '{tg.text}'",
         "size_tag": dict(tg.as_dict(), entity=t.get("entity"), distance=0.0),
         "size_from_tag": {"width": round(tg.w, 3), "height": height, "sill": sill, "text": tg.text, "entities": list(t.get("entities") or [t.get("entity")]),
                           "mark": (t.get("mark") or {}).get("text"), "distance": 0.0, "margin": None, "stack": bool(t.get("stack")),
                           "rule": "size_tag_bay", "applied": ["glazed bay"], "width_from": "wall run" if width < tg.w - 0.005 else "tag"},
         "evidence": [{"file": _ev_file(w) or "tag", "method": "inferred", "confidence": 0.6, "rule": "size_tag_bay", "entity": t.get("entity"), "tag": tg.text,
                       "note": reason}],
         "adjusted_by_ai": {"by": "code", "rule": "size_tag_bay", "reason": reason, "changed": {"added": [None, oid]}}}
    b.setdefault("openings", []).append(o)
    if width < tg.w - _agree():
        # review M3: the tag's width and the wall run's disagree (the run is shorter): both values are a conflict row, the run wins
        said = f"{o['id']}: the size tag '{tg.text}' says {tg.w:.2f} m, the wall run it stands at is {width:.2f} m"
        o["size_from_tag"]["conflict"] = {"kind": "size_tag_vs_gap", "tag_width": round(tg.w, 3), "drawn_width": width}
        if conflict is not None:
            conflict("size_tag_vs_gap", [o["id"]], said, "the bay takes the wall run's width, the tag gives its height")
    cap_to_wall(b, o, conflict, f"size tag '{tg.text}'")
    return o


def bay_pass(b: dict, next_id: Optional[Callable] = None, warn: Optional[Callable] = None, conflict: Optional[Callable] = None) -> list[dict]:
    """Round S14: the glazed bays of the tags that bound to nothing, once every wall is in (the reasoning reader builds a wall on
    glazing lines after the size tags were bound): each ``no_opening`` row of a window tag is tried again with ``_glazed_bay``; the
    row becomes ``bay`` and names the opening it built. Returns the built openings (in place; idempotent)."""
    from wenart.ingest import completion as CP
    from wenart.ingest import size_tag_stacks as SS

    rows = ((b.get("level_inference") or {}).get("size_tag_bindings")) or []
    todo = [r for r in rows if r.get("status") == "no_opening" and not r.get("candidates") and r.get("at")]
    if not todo:
        return []
    sp = SS.params()
    out, levels = [], {}
    for r in todo:
        tg = TG.parse(r["text"], None, None)
        if tg is None or not tg.says_window:
            continue
        lid = r["level_id"]
        walls = {w["id"]: w for w in b.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")}
        if lid not in levels:
            levels[lid] = CP.Level(b, lid, [])
        t = {"x": r["at"][0], "y": r["at"][1], "entity": r.get("entity"), "stack": bool(r.get("stack")), "mark": {"text": r.get("mark")} if r.get("mark") else None}
        o = _glazed_bay(b, lid, t, tg, walls, levels[lid], sp, next_id, len(rows) + 1, conflict)
        if o is None:
            continue
        r.update(status="bay", opening=o["id"])
        out.append(o)
        if warn:
            warn(f"size tags: {o['adjusted_by_ai']['reason']}")
    return out


def _doubtful(o: dict, tg: TG.SizeTag, t: dict, d: float, margin: Optional[float]) -> dict:
    """A stacked tag the distance alone binds to ``o`` while another opening stands about as near (the margin under
    ``margin_low_m``), or a leader line takes past a nearer opening (a negative margin): nothing is applied; ``size_from_tag`` records the size it would give, ``doubtful: true``, until the reader
    decides (``agent_tag_bindings``). Review R7."""
    o["size_tag"] = dict(tg.as_dict(), entity=t.get("entity"), distance=round(float(d), 3))
    o["size_from_tag"] = {"width": round(tg.w, 3), "height": round(tg.h, 3), "sill": None, "text": tg.text,
                          "entities": list(t.get("entities") or [t.get("entity")]), "mark": (t.get("mark") or {}).get("text"),
                          "distance": round(float(d), 3), "margin": margin, "stack": True, "rule": "size_tag_stack", "applied": [],
                          "width_from": "gap", "doubtful": True}
    finding = (f"{o['id']}: the size tag '{tg.text}' stands {d:.2f} m from it and "
               f"{'only %.2f m nearer than' % margin if margin >= 0 else 'a leader line takes it past'} another opening: "
               f"doubtful, its size is not applied until the reader decides")
    return {"opening": o["id"], "tag": tg.text, "set": [], "finding": finding, "doubtful": True}


def _row(lid: str, n: int, t: dict, tg: TG.SizeTag, cands: list, oid: Optional[str], margin: Optional[float], rec: Optional[dict],
         sp: dict, by: Optional[str] = None, notation: bool = False, doubtful: bool = False) -> dict:
    """One ``level_inference.size_tag_bindings`` row (``contracts.check_size_tag_binding_row``): the tag, every candidate opening
    with its distance and width difference, the one it bound to, the margin to the next candidate and the verdict:
    ``bound`` | ``doubtful`` (the margin under ``margin_low_m``) | ``width_conflict`` (the tag's width and the drawn gap's
    disagree: the tag wins the height) | ``kept_gap`` (the drawn gap kept, nothing set) | ``no_opening`` | ``notation`` (the
    agent's verdict that the tag labels no opening)."""
    if notation:
        status = "notation"
    elif oid is None:
        status = "no_opening"
    elif rec is not None and rec.get("conflict"):
        status = "width_conflict"
    elif doubtful:
        status = "doubtful"
    elif rec is not None and not rec.get("set") and rec.get("finding"):
        status = "kept_gap"
    else:
        status = "bound"
    row = {"id": f"stag_{lid}_{n:03d}", "level_id": lid, "text": tg.text, "entity": t.get("entity"),
           "at": [round(float(t["x"]), 3), round(float(t["y"]), 3)], "stack": bool(t.get("stack")),
           "mark": (t.get("mark") or {}).get("text") if t.get("mark") else None,
           "candidates": [{"opening": oo, "distance": round(float(d), 3), "width_diff": round(float(wd), 3)} for d, wd, oo in cands],
           "opening": oid, "margin": margin, "status": status, "by": by}
    if rec is not None and rec.get("conflict"):
        row["conflict"] = rec["conflict"]
    return row


def _leader_ends(drawn, t: dict, ops: list, walls: dict, sp: dict, info: Optional[dict] = None) -> list:
    """The openings a drawn leader line joins to tag ``t`` (``size_tag_stacks.leader_candidates``) on the level's strokes
    (``drawn_strokes.Drawn``): only strokes on a text-role layer or on the tag's own layer count (a leader is written with its
    text; a stroke on a layer of unknown role may be any drawn line). ``[(opening id, distance)]``; ``info`` receives each
    one's stroke (entity, layer)."""
    from shapely.geometry import Point

    from wenart.ingest import size_tag_stacks as SS
    from wenart.ingest.generic import layer_names as LN

    if not ops:
        return []
    poly = Point(float(t["x"]), float(t["y"])).buffer(float(sp["leader_max_m"]) + float(sp["leader_tag_m"]))
    segs = [s for s in drawn.segments(poly) if LN.layer_role(s.get("layer")) == "text" or (t.get("layer") and s.get("layer") == t.get("layer"))]
    spans = {}
    for o in ops:
        axis = _axis(walls[o["wall_id"]])
        spans[o["id"]] = (lambda q, o=o, axis=axis: _span_distance(q, o, axis))
    return SS.leader_candidates(t, segs, ops, spans, sp, info)


def _span_distance(q, o: dict, axis) -> Optional[float]:
    """The distance from point ``q`` to opening ``o``'s span along its wall (the segment of its width centred on its centre
    on the wall's axis), None without a wall axis."""
    if not axis:
        return None
    (ax, ay), (ux, uy), _l = axis
    c = o["center"]
    half = float(o.get("width") or 0.0) / 2.0
    p0, p1 = (c[0] - ux * half, c[1] - uy * half), (c[0] + ux * half, c[1] + uy * half)
    vx, vy = p1[0] - p0[0], p1[1] - p0[1]
    n2 = vx * vx + vy * vy
    f = 0.0 if n2 < 1e-12 else max(0.0, min(1.0, ((q[0] - p0[0]) * vx + (q[1] - p0[1]) * vy) / n2))
    return math.hypot(q[0] - (p0[0] + f * vx), q[1] - (p0[1] + f * vy))


SPACE_PROBE_M = 0.30            # a door opens onto an outdoor space when this far past its face lies on it


def space_doors(b: dict) -> list[dict]:
    """The outdoor spaces' door lists after the doors the tags (and the core rules) made (in place): a door of a level
    whose probe past one face lies on an outdoor space of that level (within ``SPACE_PROBE_M``) is one of the space's
    doors (its landing). Returns ``[{"space", "door"}]`` for the doors added."""
    from shapely.geometry import Point, Polygon

    out = []
    walls = {w["id"]: w for w in b.get("walls") or [] if w.get("start") and w.get("end")}
    spaces = [s for s in ((b.get("site") or {}).get("outdoor_spaces") or []) if len(s.get("polygon") or []) >= 3]
    for o in b.get("openings") or []:
        if o.get("type") != "door" or o.get("virtual") or not o.get("center") or o.get("wall_id") not in walls:
            continue
        w = walls[o["wall_id"]]
        axis = _axis(w)
        if axis is None:
            continue
        (_ax, _ay), (ux, uy), _l = axis
        reach = float(w.get("thickness") or 0.2) / 2.0 + SPACE_PROBE_M
        c = o["center"]
        for s in spaces:
            if s.get("level_id") != o.get("level_id") or o["id"] in (s.get("doors") or []):
                continue
            poly = Polygon([tuple(p[:2]) for p in s["polygon"]]).buffer(0.05)
            if any(poly.contains(Point(c[0] - k * uy * reach, c[1] + k * ux * reach)) for k in (1, -1)):
                s.setdefault("doors", []).append(o["id"])
                out.append({"space": s.get("id"), "door": o["id"]})
    return out


def _garage_bay(level, o: dict) -> bool:
    """The opening joins a garage room (``blender.site.room_role``) to the outside and a car passes it
    (``twins.GARAGE_DOOR_MIN_M``)."""
    from wenart.blender import site as S
    from wenart.ingest import completion as CP
    from wenart.ingest.twins import GARAGE_DOOR_MIN_M

    w = level.walls.get(o.get("wall_id"))
    if w is None or not o.get("center") or float(o.get("width") or 0.0) < GARAGE_DOOR_MIN_M - 1e-6:
        return False
    a, u, _l = CP._axis(w)
    reach = float(w.get("thickness") or 0.15) / 2.0 + CP.PROBE_M
    t = (o["center"][0] - a[0]) * u[0] + (o["center"][1] - a[1]) * u[1]
    c = (a[0] + u[0] * t, a[1] + u[1] * t)          # on the wall's axis (a bay drawn on the wall's face)
    rooms = [level.room_at((c[0] - k * u[1] * reach, c[1] + k * u[0] * reach)) for k in (1, -1)]
    return any(S.room_role(r) == "garage" for r in rooms if r is not None)


def _door_may(level, o: dict, tg: TG.SizeTag, at_grade: bool = False) -> Optional[str]:
    """Where a window may become a door by its tag (R09 decision of 28 Nov 2026): a balcony or terrace outside it, or
    its own evidence saying door; a garage's bay a car passes, at grade (the room's use); a window nothing draws as a
    window (no window layer, block, frame lines or window tag: ``architect_actions.window_evidence``) also with a tag
    saying door at grade or between two rooms. None otherwise: a drawn window stays a window, a French window over a
    drop too."""
    kinds = _outside_kind(level, o)
    if "room" in kinds and "balcony" in kinds and (tg.w <= DOOR_MAX_W_M or tg.says_door):
        return "a balcony or terrace"
    # 28 Nov 2026 (round 5a2, OPENINGS2-2): over a drop with no outdoor space (an upper storey, the outside or a void in
    # front) neither its own door evidence nor the next room makes a door: a French window at sill 0 with a guard
    drop = not at_grade and any(k in DROP_SIDES for k in kinds or [None])     # 5a3 (B6): a light well too
    why = own_door_evidence(o) if not drop else None
    if why:
        return f"where {why} says door"
    if at_grade and "outside" in kinds and _garage_bay(level, o):
        # the garage's vehicle opening (``twins.garage_doors``: a garage's opening a car passes is its door), the
        # pieces of one bay merged by their tag; the room's use says door, not the tag
        return "the garage's drive at grade (a car passes it)"
    from wenart.blender import architect_actions as AA

    if tg.says_door and AA.window_evidence(o) is None:
        if "room" in kinds and kinds.count("outside") == 1 and at_grade:
            return "the ground at grade (nothing draws it as a window)"
        if kinds.count("room") == 2 and not drop:
            return "the next room (nothing draws it as a window)"
    return None


def _same_tag_same_type(lid: str, bound: dict, by_id: dict, level=None, at_grade: bool = False,
                        b: Optional[dict] = None) -> list[dict]:
    """One tag, one product (in place): the openings of a level bound to the same door-high tag that says door or is
    floor-level ('CK3 350/220' on both garage bays) are one type; a window among doors of that tag is a door where it
    may be one (``_door_may``: a balcony or terrace outside, its own door evidence; TAGS-5 / GENERAL-6), never a French
    window over a drop."""
    out = []
    groups: dict = {}
    for oid, (_i, tg, _d) in bound.items():
        # a product code or words name one product; a bare 'W/H' only a size many doors share
        if tg is not None and not tg.bare and (tg.says_door or tg.floor_level) and tg.h_cm >= DOOR_HIGH_CM:
            groups.setdefault((tg.code, tg.number, tg.w_cm, tg.h_cm), []).append(by_id[oid])
    for _key, members in sorted(groups.items()):
        doors = [o for o in members if o.get("type") == "door"]
        if not doors:
            continue
        for o in members:
            if o.get("type") != "window" or abs(float(o.get("width") or 0.0) - _key[2] / 100.0) > _agree():
                continue                                  # a window the tag does not fit stays as read (a finding)
            if o.get("french_window") or level is None:
                continue                                  # TAGS-5: floor-level glass over a drop stays a window
            onto = _door_may(level, o, bound[o["id"]][1], at_grade)
            if onto is None:
                continue                                  # R09: a drawn window stays a window
            st = o.get("size_tag") or {}
            why = (f"{o['id']} carries the size tag '{st.get('text')}' as the door(s) "
                   f"{', '.join(x['id'] for x in doors)} do and opens onto {onto}: one tag, one product, a door")
            from wenart.ingest import rule_guards as RG
            if b is not None and RG.blocked("size_tag_door", b, {"level_id": lid, "opening": o["id"], "why": why}):
                continue
            tg = bound[o["id"]][1]
            if tg.operation:
                op, src = tg.operation, "size_tag"        # TAGS-8: the tag names the operation
            elif o.get("operation"):
                op, src = o.get("operation"), o.get("operation_source") or "assumed"
            elif doors[0].get("operation"):
                op, src = doors[0].get("operation"), doors[0].get("operation_source") or "assumed"
            else:
                op, src = "swing", "assumed"
            o.update(drawn_type=o.get("drawn_type") or "window", type="door", sill_height=None,
                     glazed=bool(o.get("glazed") or st.get("glazed")), operation=op, operation_source=src,
                     adjusted_by_ai={"by": "code", "rule": "size_tag_same_type", "reason": why,
                                     "changed": {"type": "window", "sill_height": o.get("sill_height")}})
            for k in ("french_window", "sill_height_source"):
                o.pop(k, None)
            out.append({"opening": o["id"], "level_id": lid, "tag": st.get("text"), "set": ["type door"],
                        "reason": why})
    return out


SECOND_LEAF_MAX_M = 1.0         # a door narrower than its tag by at most this ...
SECOND_LEAF_NEAR_M = 0.6        # ... with a door leaf symbol this close to its wall, beside it in the tag's span


def second_leaf(b: dict, level, o: dict, tg: TG.SizeTag) -> Optional[dict]:
    """``{"id", "center"}``: the second, smaller leaf of an unequal double door (pure): ``o`` is narrower than its tag
    by more than ``size_tags.conflict_tol_m`` and at most ``SECOND_LEAF_MAX_M``, a door leaf symbol (``symbols`` kind door_arc, or
    a door-layer piece of the door's own drawn entity) stands within ``SECOND_LEAF_NEAR_M`` of its wall beside it, inside
    the tag's width, and the widened door stays on its wall and clear of the wall's other openings. ``center`` is the
    widened door's; None otherwise."""
    w = float(o.get("width") or 0.0)
    if tg.ambiguous or not _agree() < tg.w - w <= SECOND_LEAF_MAX_M:
        return None                                     # TAGS-1: an ambiguous glued tag never sets a width alone
    wall = level.walls.get(o.get("wall_id"))
    axis = _axis(wall) if wall else None
    if axis is None or not o.get("center"):
        return None
    s_o, n_o = _local(o["center"][:2], axis)
    lo, hi = s_o - w / 2.0, s_o + w / 2.0
    rest = tg.w - w
    base = {":".join(str(x).strip().split(":")[:2]) + ":" for e in o.get("evidence") or [] if isinstance(e, dict)
            for x in str(e.get("entity") or "").split(",") if str(x).count(":") >= 2}
    # TAGS-4: an arc another opening's evidence holds is that opening's leaf
    others = {str(x).strip().upper() for x2 in level.openings if x2 is not o
              for e in x2.get("evidence") or [] if isinstance(e, dict)
              for x in str(e.get("entity") or "").split(",") if str(x).strip()}
    cands = []
    for s in b.get("symbols") or []:
        if s.get("level_id") != o.get("level_id") or s.get("kind") != "door_arc":
            continue
        if any(str(x).strip().upper() in others for e in s.get("evidence") or [] if isinstance(e, dict)
               for x in str(e.get("entity") or "").split(",") if str(x).strip()):
            continue
        c = (s.get("footprint") or {}).get("center")
        if not c:
            continue
        sa, sn = _local(c[:2], axis)
        own = any(str(e.get("entity") or "").startswith(tuple(base)) for e in s.get("evidence") or []
                  if isinstance(e, dict)) if base else False
        if abs(sn - n_o) > float(wall.get("thickness") or 0.2) / 2.0 + SECOND_LEAF_NEAR_M and not own:
            continue
        if hi - 0.05 <= sa <= hi + rest + 0.05:
            nlo, nhi = lo, hi + rest
        elif lo - rest - 0.05 <= sa <= lo + 0.05:
            nlo, nhi = lo - rest, hi
        else:
            continue
        cands.append((abs(sa - (nlo + nhi) / 2.0), nlo, nhi, s))
    # the side whose leaf lies nearest the widened door's middle first (never the list's order alone)
    for _k, nlo, nhi, s in sorted(cands, key=lambda x: (x[0], str(x[3].get("id")))):
        a0, _n = _local(wall["start"][:2], axis)
        a1, _n = _local(wall["end"][:2], axis)
        wa, wb = min(a0, a1), max(a0, a1)
        if tg.w > wb - wa + 0.05:
            continue                                    # the door would leave its wall
        if nlo < wa:                                    # the larger leaf read off-centre in the gap: the door keeps
            nlo, nhi = wa, wa + tg.w                    # to its wall
        elif nhi > wb:
            nlo, nhi = wb - tg.w, wb
        if _span_blocked(level, o, wall, axis, nlo, nhi, n_o):
            continue
        (ax, ay), (ux, uy), _l = axis
        mid = (nlo + nhi) / 2.0
        cz = list(o["center"][2:])
        return {"id": s.get("id"), "center": [round(ax + ux * mid - uy * n_o, 4), round(ay + uy * mid + ux * n_o, 4)]
                + cz}
    return None


def _span_blocked(level, o: dict, wall: dict, axis, nlo: float, nhi: float, n_o: float) -> bool:
    """TAGS-4: the widened span ``nlo``..``nhi`` along ``wall`` crosses another wall that meets it, or another opening
    on any wall stands in it (pure)."""
    from shapely.geometry import LineString, Point

    (ax, ay), (ux, uy), _l = axis
    th = float(wall.get("thickness") or 0.2) / 2.0
    band = LineString([(ax + ux * (nlo + 0.03) - uy * n_o, ay + uy * (nlo + 0.03) + ux * n_o),
                       (ax + ux * (nhi - 0.03) - uy * n_o, ay + uy * (nhi - 0.03) + ux * n_o)])
    for w2 in level.walls.values():
        if w2 is wall or w2.get("id") == wall.get("id") or not w2.get("start") or not w2.get("end"):
            continue
        a2 = _axis(w2)
        if a2 is None or abs(a2[1][0] * ux + a2[1][1] * uy) > 0.97:
            continue                                    # a piece of the same run (collinear) or parallel
        seg = LineString([tuple(w2["start"][:2]), tuple(w2["end"][:2])])
        if seg.distance(band) <= float(w2.get("thickness") or 0.1) / 2.0 + 0.01 \
                and band.buffer(th).intersection(seg).length > 0.0:
            return True
    for x in level.openings:
        if x is o or not x.get("center") or x.get("virtual"):
            continue
        r = float(x.get("width") or 0.0) / 2.0
        if x.get("wall_id") == o.get("wall_id"):
            xs, _xn = _local(x["center"][:2], axis)
            if abs(xs - (nlo + nhi) / 2.0) < (nhi - nlo) / 2.0 + r - 0.02:
                return True
        else:
            # S2 review (13 Dec 2026, real17's double door set back in a porch whose 2.1 m mouth is an opening on the
            # facade a metre in front of it): an opening on another wall blocks the widened span only where its own
            # span (along its own wall) reaches it, never by a circle of its half-width around its centre
            wx = level.walls.get(x.get("wall_id"))
            ax2 = _axis(wx) if wx else None
            if ax2 is not None:
                (bx, by), (vx, vy), _l2 = ax2
                cx, cy = x["center"][:2]
                span = LineString([(cx - vx * r, cy - vy * r), (cx + vx * r, cy + vy * r)])
                if span.distance(band) < th + float(wx.get("thickness") or 0.2) / 2.0:
                    return True
            elif band.distance(Point(x["center"][:2])) < max(r - 0.02, 0.05) + th:
                return True
    return False


def _apply(b: dict, o: dict, tg: TG.SizeTag, t: dict, d: float, level, lv: dict, grounds: list, margin: Optional[float] = None,
           params: Optional[dict] = None, conflict: Optional[Callable] = None) -> dict:
    """What the bound tag ``tg`` sets on opening ``o`` (module docstring), in place; its record."""
    done, finding, conflict_row = [], None, None
    window_tag = tg.says_window or (not tg.says_door and tg.h_cm < DOOR_HIGH_CM)
    # 28 Nov 2026 (round 5a2, OPENINGS2-7; 5a3, A5): a window tag types only a gap in an outer wall (one side a room,
    # the other the outside, a drawn balcony or terrace, or a light well); an interior passage (two rooms, or a room and
    # a void inside the outline) keeps its type and its size, with a finding
    gap_sides = _outside_kind(level, o) if o.get("type") == "opening" else []
    facade_gap = gap_sides.count("room") == 1 and any(k in FACADE_SIDES for k in gap_sides)
    if o.get("type") == "opening" and window_tag and not facade_gap:
        between = ("between two rooms" if gap_sides.count("room") == 2 else
                   "inside the outline (" + ", ".join(str(k) for k in gap_sides) + ")")
        return {"opening": o["id"], "tag": tg.text, "set": [],
                "finding": f"{o['id']} is a doorless passage {between} with the window size tag '{tg.text}' at it: "
                           f"kept as a passage, its size as read (a window tag types only a gap in an outer or a light "
                           f"well's wall)"}
    o["size_tag"] = dict(tg.as_dict(), entity=t.get("entity"), distance=round(float(d), 3))
    w = float(o.get("width") or 0.0)
    if abs(w - tg.w) <= _agree():
        if abs(w - tg.w) > 0.005:
            keep_drawn(o, "width", o.get("width"))
            o["width"] = round(tg.w, 4)
            done.append("width")
    elif o.get("type") == "door" and second_leaf(b, level, o, tg) is not None:
        leaf = second_leaf(b, level, o, tg)
        why = (f"{o['id']}: read {w:.2f} m wide from its larger leaf; its size tag '{tg.text}' gives {tg.w:.2f} m and "
               f"the second, smaller leaf {leaf['id']} is drawn in the same gap: one unequal double door")
        keep_drawn(o, "width", o.get("width"))
        o.update(width=round(tg.w, 4), center=leaf["center"], operation="double", operation_source="size_tag",
                 leaves=[round(w, 3), round(tg.w - w, 3)])
        o["adjusted_by_ai"] = {"by": "code", "rule": "size_tag_double_leaf", "reason": why,
                               "changed": {"width": w, "operation": "swing"}}
        done.append("width (unequal double door)")
    elif _tag_wins_height(o, tg, t, w, window_tag, margin, params):
        # round S14: a stacked tag beside one window whose width the drawn gap does not match (a bay drawn wider or narrower
        # than its written size): the drawn gap keeps the width, the tag gives the height (a conflict row says both)
        says = " or ".join(f"{x:.2f} m" for x in tg.widths)
        conflict_row = {"kind": "size_tag_vs_gap", "tag": tg.text, "opening": o["id"], "drawn_width": round(w, 3),
                        "tag_width": round(tg.w, 3),
                        "description": (f"{o['id']} is read {w:.2f} m wide, its size tag '{tg.text}' says {says}"),
                        "resolution": "the drawn gap keeps the width, the tag gives the height and the sill"}
        finding = f"{conflict_row['description']}: {conflict_row['resolution']}"
        if conflict is not None:
            conflict(conflict_row["kind"], [o["id"]], conflict_row["description"], conflict_row["resolution"])
    else:
        # the read gap wins: the tag is recorded and the disagreement is a finding; it sets nothing else (a tag that
        # does not fit the opening may be another opening's)
        says = " or ".join(f"{x:.2f} m" for x in tg.widths)
        finding = (f"{o['id']} is read {w:.2f} m wide, its size tag '{tg.text}' says {says}: the read gap is "
                   f"kept")
        return {"opening": o["id"], "tag": tg.text, "set": [], "finding": finding}
    listed = list(o.get("assumed") or []) if isinstance(o.get("assumed"), (list, tuple)) else []
    h = o.get("height")
    h = float(h) if isinstance(h, (int, float)) and not isinstance(h, bool) else None
    if h is None or "height" in listed:
        if h is None or abs(h - tg.h) > HEIGHT_TOL_M:
            keep_drawn(o, "height", o.get("height"))
            o["height"] = round(tg.h, 4)
            done.append("height")
        o["assumed"] = [f for f in listed if f != "height"]
        listed = o["assumed"]
    elif abs(h - tg.h) > HEIGHT_FINDING_M and not finding:
        finding = f"{o['id']} is drawn {h:.2f} m high, its size tag '{tg.text}' says {tg.h:.2f} m"
    if "height" in done or (h is not None and abs(h - tg.h) <= HEIGHT_TOL_M):
        o["height_source"] = o.get("height_source") or f"size tag '{tg.text}'"
    if o.get("type") == "opening" and window_tag and "height" in done and facade_gap:
        # TAGS-6 / GENERAL-12: a window tag on a doorless gap: the gap is that window, at its sill (never a
        # window-high hole at the floor)
        why = (f"{o['id']}: a doorless gap with the window size tag '{tg.text}' ({tg.w:.2f} x {tg.h:.2f} m) at it: "
               f"that window, at the sill of the reader's head rule")
        o.update(drawn_type=o.get("drawn_type") or "opening", type="window",
                 adjusted_by_ai={"by": "code", "rule": "size_tag_gap_window", "reason": why,
                                 "changed": {"type": "opening"}})
        keep_drawn(o, "sill_height", o.get("sill_height"))
        o["sill_height"] = None
        done.append("type window")
    if o.get("type") == "window" and "height" in done and not tg.floor_level and \
            (o.get("sill_height") is None or "sill_height" in listed):
        # TAGS-7: the reader's head rule: the head at ``WINDOW_HEAD_M``, the sill below it (floor-level glass from
        # ``FULL_GLASS_M``)
        sill = 0.0 if tg.h >= FULL_GLASS_M else round(max(0.0, WINDOW_HEAD_M - tg.h), 3)
        if o.get("sill_height") is None or abs(float(o.get("sill_height") or 0.0) - sill) > HEIGHT_TOL_M:
            keep_drawn(o, "sill_height", o.get("sill_height"))
            o["sill_height"] = sill
            done.append("sill (head rule)")
        o["sill_height_source"] = (f"size tag '{tg.text}': the head at {WINDOW_HEAD_M:.2f} m, the sill below it"
                                   if sill > 0 else f"size tag '{tg.text}': floor-level glass")
        o["assumed"] = [f for f in listed if f != "sill_height"]
        listed = o["assumed"]
    if o.get("type") == "window" and (tg.floor_level or (tg.says_door and tg.h_cm >= DOOR_HIGH_CM)):
        kinds = _outside_kind(level, o)
        # 28 Nov 2026 (R09 decision; TAGS-3, TAGS-5, GENERAL-2, GENERAL-6): a tag never turns a drawn window into a
        # door, at grade or between two rooms neither; only a balcony or terrace outside it or its own door evidence
        z = lv.get("elevation")
        at_grade = isinstance(z, (int, float)) and any(abs(g - float(z)) <= AT_GRADE_M for g in grounds)
        # a tag saying door on the ground storey (order 0) stands at grade whatever ground the reading has
        at_grade = at_grade or (lv.get("order") == 0 and not lv.get("base_level_id"))
        onto = _door_may(level, o, tg, at_grade)
        if onto is not None and not ("room" in kinds and "balcony" in kinds) and not tg.says_door:
            onto = None                              # floor-level glass with door evidence but no door tag: as read
        why = ""
        if onto is not None:
            why = (f"{o['id']}: its size tag '{tg.text}' gives a floor-level "
                   f"{'door' if tg.says_door else 'glazed opening'} ({tg.w:.2f} x {tg.h:.2f} m) onto {onto}: a "
                   f"glazed door")
            if not onto.startswith("a balcony"):
                why = why.replace(f" onto {onto}: ", f" {onto}: ")
            from wenart.ingest import rule_guards as RG
            if RG.blocked("size_tag_door", b, {"level_id": lv.get("id"), "opening": o["id"], "why": why}):
                onto = None                          # ENTRANCES-13: the rule switched off or guarded
        if onto is not None:
            o.update(drawn_type=o.get("drawn_type") or "window", type="door", sill_height=None, glazed=True,
                     operation=tg.operation or o.get("operation") or "swing",
                     operation_source="size_tag" if tg.operation else "assumed",
                     adjusted_by_ai={"by": "code", "rule": "size_tag_door", "reason": why,
                                     "changed": {"type": "window", "sill_height": o.get("sill_height")}})
            done.append("type door")
        elif any(k in ("outside", "light_well", "balcony", "void") for k in kinds) or not kinds:
            if o.get("sill_height") is None or float(o.get("sill_height") or 0.0) > 0.0:
                keep_drawn(o, "sill_height", o.get("sill_height"))
                o["sill_height"] = 0.0
                done.append("sill 0 (French window)")
            o["sill_height_source"] = f"size tag '{tg.text}'"
            o["french_window"] = True
            o["assumed"] = [f for f in listed if f != "sill_height"]
    if o.get("type") == "door" and tg.h_cm >= DOOR_HIGH_CM and not tg.says_window:
        o["door_tags"] = [tg.text]
    ev = o.setdefault("evidence", [])
    if isinstance(ev, list) and not any(isinstance(e, dict) and e.get("rule") in ("own_door_tag", "size_tag_bound")
                                        for e in ev):
        rule = "own_door_tag" if o.get("type") == "door" else "size_tag_bound"
        ev.append({"file": _ev_file(o), "method": "vector", "confidence": 0.9, "rule": rule,
                   "entity": t.get("entity"), "tag": tg.text,
                   "note": f"its size tag '{tg.text}' {d:.2f} m from its span" + (f"; set: {', '.join(done)}"
                                                                                  if done else "")})
    o["size_from_tag"] = {"width": round(tg.w, 3), "height": round(tg.h, 3),
                          "sill": o.get("sill_height") if any(x.startswith("sill") for x in done) else None,
                          "text": tg.text, "entities": list(t.get("entities") or [t.get("entity")]), "mark": (t.get("mark") or {}).get("text"),
                          "distance": round(float(d), 3), "margin": margin, "stack": bool(t.get("stack")),
                          "rule": "size_tag_stack" if t.get("stack") else "size_tag", "applied": list(done),
                          "width_from": "gap" if conflict_row else "tag"}
    over = cap_to_wall(b, o, conflict, f"size tag '{tg.text}'") if any(x.startswith(("height", "sill")) for x in done) else None
    if over:
        done.append("height capped at the wall")
        finding = finding or f"{o['id']}: the size tag '{tg.text}' stands over the wall's top: built {over['built_height']:.2f} m high"
    rec = {"opening": o["id"], "tag": tg.text, "set": done}
    if conflict_row:
        rec["conflict"] = conflict_row
    if finding:
        rec["finding"] = finding
    return rec
