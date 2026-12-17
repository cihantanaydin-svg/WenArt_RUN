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
A copy that cannot take the decision is left as it was: the keys a clone can edit are snapshotted before each clone and restored when the outcome
is not ``applied`` (a failed check, an exception), and a clone that still names an item of the source level (an id that holds no level name), or
whose edit lands on another level, is recorded ``failed`` and undone: a copy counts as reached only when the edit lies on that copy.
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
TEXT_KEYS = ("layer", "layers", "entities", "entity", "text", "texts", "why", "note", "message", "reason", "because", "label", "tag", "tag_id", "file", "block")
SNAPSHOT_LISTS = ("walls", "openings", "rooms", "furniture", "agent_completions", "agent_merged_openings", "openings_merged")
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
        _ID_CACHE[src] = re.compile(rf"^((?:[A-Za-z]+_)+){re.escape(src)}_(.+)$")        # w_L0_028, w_r_L0_oda_1_cars2_3
    return _ID_CACHE[src]


def swap(value, src: str, dst: str, key: Optional[str] = None):
    """``value`` with the building ids of ``src`` moved to ``dst``: a string ``<prefix words>_<src>_<rest>`` (``w_L0_028``, ``w_r_L0_oda_1``) and, under
    ``EXACT_KEYS``, a string equal to ``src``; dict keys too (``pointed``). Only id fields move: a key of ``TEXT_KEYS`` (the drawing's layers and entities,
    prose) keeps its string whatever its shape."""
    if isinstance(value, str):
        if key in TEXT_KEYS:
            return value
        if key in EXACT_KEYS and value == src:
            return dst
        m = _pattern(src).match(value)
        return f"{m.group(1)}{dst}_{m.group(2)}" if m else value
    if isinstance(value, dict):
        return {swap(k, src, dst): swap(v, src, dst, k if isinstance(k, str) else None) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [swap(v, src, dst, key) for v in value]
    return value


def _strings(value, key=None):
    """Every string of a record that is an id field (not under ``TEXT_KEYS``)."""
    if isinstance(value, str):
        if key not in TEXT_KEYS:
            yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            if isinstance(k, str):
                yield k
            yield from _strings(v, k if isinstance(k, str) else None)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _strings(v, key)


def clone_for(dec: dict, src: str, dst: str) -> dict:
    clone = copy.deepcopy(dec)
    clone["effect"] = swap(dec["effect"], src, dst)
    clone["carried_from"] = src
    return clone


def own_decision(clone: dict, decisions: list, dst: str, tol: float) -> Optional[str]:
    """The id of a decision of the file that is the copy's own for the same thing: the same op, its level ``dst``, and the same target, or (when either
    names no target) a place within ``tol`` of the clone's. Two decisions that name different targets are two things, however near their places."""
    ce = clone["effect"]
    for d in decisions:
        oe = d.get("effect") or {}
        if d.get("id") == clone.get("id") or oe.get("op") != ce.get("op") or (oe.get("level") or oe.get("level_id")) != dst:
            continue
        if ce.get("target") is not None and oe.get("target") is not None:
            if oe["target"] == ce["target"]:
                return d.get("id")
            continue
        a, b = ce.get("place"), oe.get("place")
        if a and b and math.hypot(a[0] - b[0], a[1] - b[1]) <= tol:
            return d.get("id")
    return None


def apply_clone(building: dict, clone: dict, p: dict, decisions=None, shifts=None) -> dict:
    """The clone through the function that edits the source (``agent_reading.apply_one``, the one dispatch)."""
    from wenart.ingest import agent_reading as AR

    out = AR.apply_one(building, clone, p, decisions, shifts)
    if out is not None:
        return out
    # a completion other than the hull: the slab rows (``keep_completions``); a row has an id used once
    orig = clone["id"]
    clone = dict(clone, id=f"{orig}@{clone['effect'].get('level') or clone['effect'].get('target')}")
    rows_before = len(building.get("agent_completions") or [])
    out = AR.keep_completions(building, [clone])[0]
    for row in (building.get("agent_completions") or [])[rows_before:]:
        row.update(decision=orig, carried_from=clone["carried_from"])
    return dict(out, id=orig)


def item_levels(building: dict) -> dict:
    """``{id: level id}`` of every walls, openings, rooms, furniture piece and outdoor space of the reading."""
    out = {}
    for key in ("walls", "openings", "rooms", "furniture"):
        for it in building.get(key) or []:
            if isinstance(it, dict) and it.get("id") and it.get("level_id"):
                out[it["id"]] = it["level_id"]
    for sp in ((building.get("site") or {}).get("outdoor_spaces") or []) if isinstance(building.get("site"), dict) else []:
        if isinstance(sp, dict) and sp.get("id") and sp.get("level_id"):
            out[sp["id"]] = sp["level_id"]
    return out


def unmoved(building: dict, effect: dict, src: str, levels: Optional[dict] = None) -> list:
    """The ids the swapped effect names that still lie on ``src``: an id that holds no level name (``o_1``), which the lookups by id would find on
    the SOURCE level."""
    levels = levels if levels is not None else item_levels(building)
    return sorted({x for x in _strings(effect) if levels.get(x) == src})


def _ids_of(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _ids_of(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _ids_of(v)


def snapshot(building: dict, *levels: str) -> dict:
    """What a clone on a copy can edit: the item lists (their order, and the items of the given levels, deep: the copy and the level it was carried
    from, where a wrong edit lands), the site, the completion rows."""
    snap = {"lists": {}, "site": copy.deepcopy(building.get("site")) if "site" in building else None, "has_site": "site" in building}
    for key in SNAPSHOT_LISTS:
        lst = building.get(key)
        if isinstance(lst, list):
            snap["lists"][key] = (lst, list(lst), [(it, copy.deepcopy(it)) for it in lst if isinstance(it, dict) and (it.get("level_id") in levels or key in ("agent_completions",))])
    return snap


def restore(building: dict, snap: dict) -> None:
    for key, (lst, refs, saved) in snap["lists"].items():
        lst[:] = refs
        building[key] = lst
        for it, was in saved:
            it.clear()
            it.update(was)
    if snap["has_site"]:
        site = building.get("site")
        if isinstance(site, dict) and isinstance(snap["site"], dict):
            site.clear()
            site.update(snap["site"])


def carry(building: dict, dec: dict, row: dict, decisions_of_file: list, p: dict, decisions=None, shifts=None) -> list:
    """Carry the applied decision ``dec`` (outcome ``row``) to the levels that copy its level; fills ``carried``, ``reached`` and ``carried_detail``
    of ``row``. Returns the clones that took it, as ``(clone, detail entry, outcome)`` (the hull's second pass needs them). A copy that cannot take
    it is restored to what it was (``snapshot``) and recorded ``failed`` with the reason."""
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
        stuck = unmoved(building, clone["effect"], src)
        if stuck:
            r = {"outcome": "failed", "message": f"{', '.join(stuck)} {'is' if len(stuck) == 1 else 'are'} not level-scoped (the id holds no level name): the decision "
                                                 f"cannot be moved to {dst}; nothing is changed there"}
        else:
            snap = snapshot(building, dst, src)
            try:
                r = apply_clone(building, clone, p, decisions, shifts)
                levels = item_levels(building)
                off = sorted({x for x in _ids_of(r.get("changed") or {}) if levels.get(x) not in (None, dst)})
                if off and r["outcome"] in ("applied", "confirmed"):
                    r = {"outcome": "failed", "message": f"the edit landed on {', '.join(off)}, not on {dst}: undone"}
            except Exception as exc:  # noqa: BLE001 - one copy that cannot take it never stops the others
                r = {"outcome": "failed", "message": f"{type(exc).__name__}: {str(exc)[:160]}: undone"}
            if r["outcome"] != "applied":
                restore(building, snap)           # a copy is changed completely or not at all
        entry = {"level": dst, "outcome": r["outcome"], "message": r["message"], **({"changed": r["changed"]} if r.get("changed") and r["outcome"] == "applied" else {})}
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
