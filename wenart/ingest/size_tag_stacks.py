"""Size tags written as a stack of two numbers beside a mark (structure round S14, 17 Dec 2026).

What: ``stacked_tags(texts, p)`` reads the window sizes a plan writes as two number-only texts, the width over the height
('120' over '150', in cm), usually next to a circled mark ('P2'): the pair is one 'W/H' tag, the mark nearest to it (a code
and a type number: one to three letters, one or two digits, no tag alone) is its code. It works in the frame of the text
(a stack written along a side wall is rotated by 90 degrees), whatever the plan's transform. ``leader_candidates`` lists
the openings a drawn leader line joins a tag (or its circle) to.

Why: the generic reader's ``join_split`` joins parts only when the mark stands at the pair's end within a text height or
two, and a stored text carries no height or rotation, so on real13 only 1 of 33 plain windows got its size from its tag
(the others were built 1.20 m high on a 0.90 m sill, the glazed bays as 1.2 m ribbons). A stack of two numbers is a size
whether the mark stands above, beside or under it.

How: pure geometry on text records ``{"text", "x", "y", "height", "rotation", "layer", "entity"}`` (building metres and
degrees in the building frame). No project, layer or language word: the layer's role comes from the shared layer table,
the thresholds are the ``size_tags:`` block of ``wenart/defaults.yaml`` (``params()``; ``BUILTIN`` is its copy, pinned
by a test).
"""
from __future__ import annotations

import copy
import math
import re
from typing import Optional

from wenart.ingest import tag_grammar as TG

NUMBER_RE = re.compile(r"^\s*(\d{2,3})\s*$")
MARK_RE = re.compile(r"^\s*([A-Za-z]{1,3})\s?(\d{1,2})\s*$")

BUILTIN = {
    "stack_along_h": 0.6,            # the two numbers' centres stand this many text heights apart along the text ...
    "stack_across_h": [0.8, 2.2],    # ... and this many across it (one line over the other: the width over the height)
    "stack_angle_deg": 5.0,          # their rotations agree within this
    "stack_height_tol": 0.25,        # their text heights agree within this share
    "stack_min_cm": 30,              # each number is at least this (a stair's step numbers '15' over '16' are no size)
    "stack_max_cm": 600,             # ... and at most this
    "mark_reach_h": 4.0,             # a mark stands within this many text heights of the stack's centre
    "mark_height_ratio": 2.0,        # a mark's letters are at most this many times the numbers' height
    "bind_reach_m": 0.8,             # a tag binds to an opening within its half width plus this along the wall (read by the binding, the bay and the reader's check)
    "reader_tag_reach_m": 1.6,       # a tag the reader's own text names binds to its opening within this
    "margin_low_m": 0.30,            # two candidate openings this close in distance make the binding doubtful (a question)
    "conflict_tol_m": 0.15,          # a tag's width and the drawn gap's agree within this (read by the binding and the reader's check)
    "conflict_ratio": [0.5, 2.0],    # a tag still gives the height of a gap whose width it does not match when the two widths are within this ratio
    "leader_tag_m": 0.35,            # a leader line starts within this of the tag's mark or numbers ...
    "leader_reach_m": 0.60,          # ... and ends within this of an opening's span
    "leader_min_m": 0.15,            # a leader is at least this long ...
    "leader_max_m": 3.0,             # ... and at most this
    "bay_wall_share": 0.8,           # a tag with no opening to bind, as wide as this share of an outer wall segment, is a glazed bay of that segment
    "bay_overhang_m": 0.3,           # ... and at most this much wider than it
    "bay_max_w_cm": 600,             # a glazed bay is at most this wide
    "door_size_min_h_m": 2.0,        # an opening this high or more that stands over its wall reaches the floor (the cap cuts its head, makes up no sill)
    "wall_head_tol_m": 0.02,         # an opening's head may stand this far over its wall's top before it is a size_tag_vs_wall conflict
}


_CACHE: dict = {}


def _block() -> dict:
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        stamp = (str(DEFAULTS_PATH), DEFAULTS_PATH.stat().st_mtime_ns)
        if _CACHE.get("stamp") != stamp:                 # the binding asks for a number in loops: the file is read once per change
            _CACHE["stamp"], _CACHE["block"] = stamp, (yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("size_tags") or {}
        return _CACHE["block"]
    except (ImportError, OSError, ValueError):
        return {}


def params() -> dict:
    """The thresholds: ``BUILTIN`` over defaults.yaml's ``size_tags:`` block (Blender has no PyYAML and keeps the BUILTIN)."""
    out = copy.deepcopy(BUILTIN)
    out.update({k: v for k, v in _block().items() if k in BUILTIN})
    return out


def _layer_ok(layer) -> bool:
    from wenart.ingest.generic import layer_names as LN

    return LN.layer_role(layer) not in TG.NOT_TAG_ROLES if layer else True


def _frame(rot_deg: float):
    r = math.radians(rot_deg or 0.0)
    return (math.cos(r), math.sin(r)), (-math.sin(r), math.cos(r))


def stacked_tags(texts: list, p: Optional[dict] = None) -> list:
    """The stacked size tags of ``texts`` (module docstring; pure). One record per tag:
    ``{"text": 'P2 120/150' | '120/150', "w_cm", "h_cm", "x", "y" (the numbers' centre), "rotation", "height", "layer",
    "entity": 'id+id', "entities": [ids], "mark": None | {"text", "x", "y", "entity"}, "stack": True, "items": [the text
    records it consumed]}``. A number joins one
    pair at most (the nearest pairs first), a mark one pair."""
    p = p or params()
    lo, hi = float(p["stack_min_cm"]), float(p["stack_max_cm"])
    nums, marks = [], []
    for t in texts or []:
        s = str(t.get("text") or "")
        h = float(t.get("height") or 0.0)
        if h <= 0 or t.get("x") is None or t.get("y") is None or not _layer_ok(t.get("layer")):
            continue
        m = NUMBER_RE.match(s)
        if m and lo <= int(m.group(1)) <= hi:
            nums.append((t, int(m.group(1))))
            continue
        mm = MARK_RE.match(s)
        if mm and TG.parse(f"{s} 100/100", t.get("layer")) is not None:
            marks.append(t)
    a_lo, a_hi = (float(x) for x in p["stack_across_h"])
    cands = []
    for i, (a, va) in enumerate(nums):
        for b, vb in nums[i + 1:]:
            if a.get("layer") != b.get("layer"):
                continue
            if abs(((float(a.get("rotation") or 0.0) - float(b.get("rotation") or 0.0)) + 180.0) % 360.0 - 180.0) > float(p["stack_angle_deg"]):
                continue
            h = max(float(a["height"]), float(b["height"]))
            if abs(float(a["height"]) - float(b["height"])) > float(p["stack_height_tol"]) * h:
                continue
            (ux, uy), (nx, ny) = _frame(float(a.get("rotation") or 0.0))
            dx, dy = float(b["x"]) - float(a["x"]), float(b["y"]) - float(a["y"])
            along, across = dx * ux + dy * uy, dx * nx + dy * ny
            if abs(along) <= float(p["stack_along_h"]) * h and a_lo * h <= abs(across) <= a_hi * h:
                # a mirrored page (determinant < 0) turns a text's up the other way: the upper number is the lower in the building frame
                top, bot = ((b, vb), (a, va)) if (across > 0) != bool(a.get("mirrored")) else ((a, va), (b, vb))
                cands.append((math.hypot(dx, dy), top, bot))
    used, pairs = set(), []
    for _d, (top, w), (bot, hh) in sorted(cands, key=lambda c: c[0]):
        if id(top) in used or id(bot) in used:
            continue
        used.update((id(top), id(bot)))
        pairs.append((top, w, bot, hh))
    out = []
    spare = list(marks)
    for top, w, bot, hh in pairs:
        cx, cy = (float(top["x"]) + float(bot["x"])) / 2.0, (float(top["y"]) + float(bot["y"])) / 2.0
        out.append({"top": top, "bot": bot, "w": w, "h": hh, "x": cx, "y": cy})
    # the nearest mark of each pair, pairs and marks in order of their distance
    links = []
    for k, r in enumerate(out):
        h = max(float(r["top"]["height"]), float(r["bot"]["height"]))
        for m in spare:
            d = math.hypot(float(m["x"]) - r["x"], float(m["y"]) - r["y"])
            if d <= float(p["mark_reach_h"]) * h and float(m["height"]) <= float(p["mark_height_ratio"]) * h:
                links.append((d, k, id(m), m))
    taken_pair, taken_mark, mark_of = set(), set(), {}
    for d, k, mid, m in sorted(links, key=lambda x: x[0]):
        if k in taken_pair or mid in taken_mark:
            continue
        taken_pair.add(k)
        taken_mark.add(mid)
        mark_of[k] = m
    recs = []
    for k, r in enumerate(out):
        m = mark_of.get(k)
        code = re.sub(r"\s+", "", str(m.get("text"))).upper() if m is not None else None
        text = f"{code} {r['w']}/{r['h']}" if code else f"{r['w']}/{r['h']}"
        layer = r["top"].get("layer")
        if TG.parse(text, layer) is None:             # a mark whose code is no window or door code: the numbers alone
            text, code, m = f"{r['w']}/{r['h']}", None, None
        ids = [str(r["top"].get("entity") or r["top"].get("id") or r["top"].get("text")),
               str(r["bot"].get("entity") or r["bot"].get("id") or r["bot"].get("text"))]
        recs.append({"text": text, "w_cm": r["w"], "h_cm": r["h"], "x": r["x"], "y": r["y"],
                     "rotation": float(r["top"].get("rotation") or 0.0), "height": max(float(r["top"]["height"]), float(r["bot"]["height"])),
                     "layer": layer, "entity": "+".join(ids), "entities": ids, "stack": True,
                     "items": [r["top"], r["bot"]] + ([m] if m is not None else []),
                     "mark": ({"text": m.get("text"), "x": float(m["x"]), "y": float(m["y"]), "entity": m.get("entity")}
                              if m is not None else None)})
    return recs


def leader_candidates(tag: dict, segments: list, openings: list, spans: dict, p: Optional[dict] = None, info: Optional[dict] = None) -> list:
    """The openings a drawn leader line joins to ``tag`` (a record of ``stacked_tags`` or a parsed tag with ``x``, ``y`` and
    a ``height``; pure). ``segments``: ``[{"a": (x, y), "b": (x, y)}]`` building metres, the level's short strokes;
    ``spans``: ``{opening id: (polygon-free test) callable(point) -> distance to the opening's span}``. A leader starts within
    ``leader_tag_m`` of the tag's mark or numbers (a circle's edge is within a text height of its mark) and ends within
    ``leader_reach_m`` of an opening's span, ``leader_min_m`` to ``leader_max_m`` long; a stroke with both ends at the tag (the slash
    between two numbers, a bar, an underline) is no leader. ``[(opening id, distance of the end)]``,
    the nearest first. ``info`` (when given) receives ``{opening id: {"entity", "layer"}}`` of the stroke that gave each one."""
    p = p or params()
    pts = [(float(tag["x"]), float(tag["y"]))]
    if tag.get("mark"):
        pts.append((float(tag["mark"]["x"]), float(tag["mark"]["y"])))
    reach_t = float(p["leader_tag_m"]) + float(tag.get("height") or 0.0)
    out = {}
    for s in segments or []:
        a, b = tuple(s["a"]), tuple(s["b"])
        length = math.dist(a, b)
        if not float(p["leader_min_m"]) <= length <= float(p["leader_max_m"]):
            continue
        if all(min(math.dist(q, t) for t in pts) <= reach_t for q in (a, b)):
            continue                      # both ends lie at the tag: its own slash, bar or underline, not a leader
        for q, e in ((a, b), (b, a)):
            if min(math.dist(q, t) for t in pts) > reach_t:
                continue
            for o in openings:
                d = spans[o["id"]](e)
                if d is not None and d <= float(p["leader_reach_m"]) and (o["id"] not in out or d < out[o["id"]]):
                    out[o["id"]] = d
                    if info is not None:
                        info[o["id"]] = {"entity": s.get("id"), "layer": s.get("layer")}
    return sorted(out.items(), key=lambda kv: kv[1])
