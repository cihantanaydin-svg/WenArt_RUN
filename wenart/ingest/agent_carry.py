"""A decision on a drawn level reaches the levels that copy it (round S19, 17 Dec 2026).

The problem: a plan drawn once and counted twelve times (a typical floor: the reading's ``typical_of``) is read again for every copy, so the
copy holds the same walls, openings and rooms as the drawn level. A decision of the reasoning reader that edits the drawn level
(``agent_reading.apply_building``) used to change that level only: the twelve copies kept what the rule reader built, and the reading check's
RC12 (a copy against the level it copies) raised twelve majors for ONE retyped door.

The rule (general, one place): when ``apply_building`` carries out a decision of ``CARRY_OPS`` that changed a drawn level (outcome ``applied``),
the same decision is carried out on every level that copies that level, through the same function that edited the source: the clone is the
decision with its level, and every id that holds the source level's name (``w_L0_028`` -> ``w_L3_028``), moved to the copy; the places are the
same (a copy is read from the same region: ``region_id`` equal, else nothing is carried). What it builds carries the decision's label, id, model,
round and reason and ``carried_from: <source level>`` (``adjusted_by_ai`` and the evidence entry, through ``agent_reading.adjusted`` and
``evidence``). A copy the reader decided for itself (a decision of the same op that points at the copy's own level and the same thing) keeps its
own decision: nothing is carried there, and the copy differs from its source as the reader decided. The reverse carries nowhere: a decision on a
copy's level is a decision on that level. Nothing is carried for an outcome that is not ``applied`` (a ``confirmed`` source has nothing new).

The outcome row of the decision gets ``carried`` (how many copies took it), ``reached`` (the source level and every copy that holds the result,
``applied`` or ``confirmed``) and ``carried_detail`` (one entry per copy: the outcome and its message, or ``own_decision`` with the decision's id).
Switch ``apply_carry_to_copies`` (``defaults.yaml`` ``reading_agent:``, ``agent_reading.params()``).

Not carried (by design, listed in ``docs/progress.md``): ``stair_route`` (a stair's route spans two levels: the copy's ``to`` is another level),
``storey``, ``region_class``, ``repeat_of``, ``stacking_anchor`` (the sheets stage's decisions on regions), ``finding_verdict``, ``keep``,
``elevation_feature`` (building-wide).
"""
from __future__ import annotations

import copy
import math
import re
from typing import Optional

CARRY_OPS = ("opening_type", "line_role", "room_add", "opening_add", "opening_merge", "outdoor_outline", "completion")
EXACT_KEYS = ("level", "level_id", "target")        # a value that IS the level's id moves with it (a completion's target may be the level)
_ID_CACHE: dict = {}


def enabled(p: dict) -> bool:
    return bool(p.get("carry_to_copies"))


def copies_of(building: dict, lid: str) -> list:
    """The ids of the levels that copy ``lid`` (``typical_of`` followed down, a copy of a copy included) and are read from the same region."""
    levels = {lv["id"]: lv for lv in building.get("levels") or [] if isinstance(lv, dict) and lv.get("id")}
    root = levels.get(lid)
    if root is None:
        return []
    got, frontier = [], {lid}
    grew = True
    while grew:
        grew = False
        for lv in sorted(levels.values(), key=lambda x: (x.get("order") or 0, x["id"])):
            if lv["id"] in frontier or lv["id"] == lid or lv.get("typical_of") not in frontier:
                continue
            frontier.add(lv["id"])
            grew = True
            if lv.get("region_id") == root.get("region_id"):
                got.append(lv["id"])
    return got


def source_level(building: dict, e: dict) -> Optional[str]:
    """The level a decision acts on: ``effect.level``, else the level of the building item its ``target`` (or first of ``targets``) names."""
    lid = e.get("level") or e.get("level_id")
    if lid:
        return lid
    names = [e.get("target")] + list(e.get("targets") or [])
    for key in ("openings", "walls", "rooms", "furniture"):
        for it in building.get(key) or []:
            if it.get("id") in names and it.get("level_id"):
                return it["level_id"]
    return None


def _pattern(src: str):
    if src not in _ID_CACHE:
        _ID_CACHE[src] = re.compile(rf"^([A-Za-z]+)_{re.escape(src)}_(.+)$")
    return _ID_CACHE[src]


def swap(value, src: str, dst: str, key: Optional[str] = None):
    """``value`` with the building ids of ``src`` moved to ``dst``: a string ``<prefix>_<src>_<rest>`` (``w_L0_028``) and, under ``EXACT_KEYS``, a
    string equal to ``src``; dict keys too (``pointed``). A drawing's own text (a layer, an entity) never has that shape and stays."""
    if isinstance(value, str):
        if key in EXACT_KEYS and value == src:
            return dst
        m = _pattern(src).match(value)
        return f"{m.group(1)}_{dst}_{m.group(2)}" if m else value
    if isinstance(value, dict):
        return {swap(k, src, dst): swap(v, src, dst, k if isinstance(k, str) else None) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [swap(v, src, dst, key) for v in value]
    return value


def clone_for(dec: dict, src: str, dst: str) -> dict:
    clone = copy.deepcopy(dec)
    clone["effect"] = swap(dec["effect"], src, dst)
    clone["carried_from"] = src
    return clone


def own_decision(clone: dict, decisions: list, dst: str, tol: float) -> Optional[str]:
    """The id of a decision of the file that is the copy's own for the same thing: the same op, its level ``dst``, and the same target or a place
    within ``tol`` of the clone's."""
    ce = clone["effect"]
    for d in decisions:
        oe = d.get("effect") or {}
        if d.get("id") == clone.get("id") or oe.get("op") != ce.get("op") or (oe.get("level") or oe.get("level_id")) != dst:
            continue
        if ce.get("target") is not None and oe.get("target") == ce.get("target"):
            return d.get("id")
        a, b = ce.get("place"), oe.get("place")
        if a and b and math.hypot(a[0] - b[0], a[1] - b[1]) <= tol:
            return d.get("id")
    return None


def apply_clone(building: dict, clone: dict, p: dict, decisions=None, shifts=None) -> dict:
    """The clone through the function that edits the source (the same dispatch ``agent_reading.apply_building`` makes)."""
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH
    from wenart.ingest import agent_outdoor as AO
    from wenart.ingest import agent_reading as AR

    e = clone["effect"]
    op = e.get("op")
    if op == "opening_type":
        return AR.retype_opening(building, clone, p)
    if op == "line_role":
        return AB.set_line_role(building, clone, p, decisions, shifts)
    if op == "room_add":
        return AB.add_room(building, clone, p, decisions, shifts)
    if op == "opening_add":
        return AB.add_opening(building, clone, p, shifts)
    if op == "opening_merge":
        return AB.merge_openings(building, clone, p)
    if op == "outdoor_outline":
        return AO.apply(building, clone, AR.outcome, AR.adjusted)
    if op == "completion" and e.get("completion") == "hull_wall":
        return AH.apply_hull(building, clone, AB._p(), decisions)
    if op == "completion":
        clone = dict(clone, id=f"{clone['id']}@{e.get('level') or e.get('target')}")      # a row of ``agent_completions`` has an id used once
        rows_before = len(building.get("agent_completions") or [])
        out = AR.keep_completions(building, [clone])[0]
        for row in (building.get("agent_completions") or [])[rows_before:]:
            row.update(decision=clone["id"].split("@")[0], carried_from=clone["carried_from"])
        return dict(out, id=clone["id"].split("@")[0])
    return AR.outcome(clone, "failed", f"{op} is not carried to copies")


def carry(building: dict, dec: dict, row: dict, decisions_of_file: list, p: dict, decisions=None, shifts=None) -> list:
    """Carry the applied decision ``dec`` (outcome ``row``) to the levels that copy its level; fills ``carried``, ``reached`` and ``carried_detail``
    of ``row``. Returns the clones that took it, as ``(clone, detail entry)`` (the hull's second pass needs them)."""
    e = dec.get("effect") or {}
    src = source_level(building, e)
    if not enabled(p) or e.get("op") not in CARRY_OPS or row.get("outcome") != "applied" or not src:
        return []
    dsts = copies_of(building, src)
    row["reached"] = [src]
    if not dsts:
        return []
    detail, took = [], []
    for dst in dsts:
        clone = clone_for(dec, src, dst)
        own = own_decision(clone, decisions_of_file, dst, float(p["place_tol_m"]))
        if own:
            detail.append({"level": dst, "outcome": "own_decision", "decision": own,
                           "message": f"{dst} keeps the decision {own} the reader made for it"})
            continue
        try:
            r = apply_clone(building, clone, p, decisions, shifts)
        except Exception as exc:  # noqa: BLE001 - one copy that cannot take it never stops the others
            r = {"outcome": "failed", "message": f"{type(exc).__name__}: {str(exc)[:160]}"}
        entry = {"level": dst, "outcome": r["outcome"], "message": r["message"], **({"changed": r["changed"]} if r.get("changed") else {})}
        detail.append(entry)
        took.append((clone, entry, r))
    _tally(row, detail)
    return took


def _tally(row: dict, detail: list) -> None:
    row["carried_detail"] = detail
    row["carried"] = sum(1 for d in detail if d["outcome"] == "applied")
    row["reached"] = [row["reached"][0]] + [d["level"] for d in detail if d["outcome"] in ("applied", "confirmed")]


def retally(row: dict) -> None:
    _tally(row, row.get("carried_detail") or [])


def reached_text(row: dict) -> str:
    """For the reports: which levels a decision reached."""
    r = row.get("reached") or []
    if len(r) < 2 and not row.get("carried_detail"):
        return r[0] if r else ""
    text = f"{r[0]} + {len(r) - 1} cop{'y' if len(r) == 2 else 'ies'} ({', '.join(r[1:])})" if len(r) > 1 else f"{r[0]} only"
    own = [d["level"] for d in row.get("carried_detail") or [] if d["outcome"] == "own_decision"]
    left = [d["level"] for d in row.get("carried_detail") or [] if d["outcome"] not in ("applied", "confirmed", "own_decision")]
    return text + (f"; own decision: {', '.join(own)}" if own else "") + (f"; not reached: {', '.join(left)}" if left else "")
