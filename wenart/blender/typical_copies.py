"""Typical floors' copies (2 Nov 2026, real10 run 20261101-233829-full; user decision of 1 Nov 2026 for real10: one flat
rendered per distinct plan, "the other typical floors are copies").

What: a level that copies a typical floor (``typical_of``, ``wenart/sheets/variants.py``) is furnished as that floor
(``furnish_typical_copies``, pure, run by ``build.prepare_once``) and its furniture and decor objects are built as linked
duplicates of the typical floor's (``copy_furniture``, bpy: object copies sharing the mesh data, raised by the levels'
height difference, ids and names moved to the copy's level, the manifest entries copied with ``typical_copy_of``).

Why: an apartment block's typical floor is read once and copied (real10: L1-L6 copies of L0). The stages furnished each
copy on its own (the model picks varied floor by floor): 1,156 pieces and 1,601 decor items, about 0.6 s each to
build, and the build was still at it after three hours. A linked duplicate costs a few milliseconds and renders the
same; the building as built says what was built.

How: ``build.main`` builds a typical floor's furniture in its own collection (``furniture_<level>`` under the level's
collection) and keeps its manifest entries, summary and scene-check report; a copy level then gets ``copy_furniture``
instead of ``furniture.create_furniture`` (a copy that cannot be made falls back to building its pieces, with a
warning). Pure helpers (``furnish_typical_copies``, ``renamer``, ``copy_entries``, ``copy_summary``) run anywhere.
"""
from __future__ import annotations

import copy as _copy
from typing import Optional



TYPICAL_FURNISHED = ("furniture", "decor")     # the lists a typical floor's copy takes from its typical floor


TYPICAL_KEEP_KEYS = ("evidence", "crop", "typical_copy_of", "attribution", "path", "file", "source_path")


def _renamed(value, rename: dict, tag: str = "", new_tag: str = ""):
    """``value`` with every string equal to a key of ``rename`` replaced, and ``tag`` read as ``new_tag`` inside every
    other string (a group id ``r_L0_mutfak``, a slot ``f_L0_101:top``, a reason); the values under
    ``TYPICAL_KEEP_KEYS`` (the evidence and its crops, file paths, attributions) are kept as they are: they name the
    real source. Dicts and lists walked; pure."""
    if isinstance(value, str):
        if value in rename:
            return rename[value]
        return value.replace(tag, new_tag) if tag and tag in value else value
    if isinstance(value, list):
        return [_renamed(v, rename, tag, new_tag) for v in value]
    if isinstance(value, dict):
        return {k: (v if k in TYPICAL_KEEP_KEYS else _renamed(v, rename, tag, new_tag)) for k, v in value.items()}
    return value


TYPICAL_FURNISH_EACH_MAX = 3   # identical floors (a typical floor and its copies) up to this many are each furnished
STAIR_TYPES = ("stair", "stairs", "staircase")      # kept on an unfurnished copy: the stair is the building's
# 26 Nov 2026 (audit rule R13, real10 run 20261126-114512-full: the top-down views of the six copied floors L1-L6 had
# empty bathrooms and kitchens, model review M7 "no toilet" / "no counter" 36 times): an unfurnished copy keeps the
# drawn fixed equipment too (``furniture.schemas.FIXED_TYPES`` and these), as linked duplicates of the typical floor's
COPY_FIXED_EXTRA = ("bidet", "urinal", "dishwasher", "oven", "hob", "cooker_hood", "sink", "dryer")


def _drawn(piece: dict) -> bool:
    return piece.get("source") == "from_documents" or piece.get("drawn_type") is not None \
        or piece.get("drawn_footprint") is not None


def copy_keeps(piece: dict) -> bool:
    """Whether an unfurnished copy keeps ``piece`` of its typical floor (pure; R13): a stair, or a piece drawn in the
    documents (``source`` from_documents, a ``drawn_type`` or ``drawn_footprint``) that is fixed equipment (sanitary
    ware, a kitchen run and its appliances: ``FIXED_TYPES`` + ``COPY_FIXED_EXTRA``) or a built-in (``design.built_in``).
    Loose furniture and decor are left out."""
    from wenart.furniture.schemas import FIXED_TYPES

    t = str(piece.get("type") or "").lower()
    if t in STAIR_TYPES:
        return True
    if not _drawn(piece):
        return False
    design = piece.get("design") if isinstance(piece.get("design"), dict) else {}
    return t in FIXED_TYPES or t in COPY_FIXED_EXTRA or bool(design.get("built_in"))


def kept_pieces(pieces: list) -> list:
    """The pieces of a typical floor an unfurnished copy keeps (``copy_keeps``), and the appliances built into a kept
    piece (``asset.built_in`` naming it); pure, in their order."""
    keep = {p.get("id") for p in pieces if isinstance(p, dict) and copy_keeps(p)}
    return [p for p in pieces if isinstance(p, dict) and (p.get("id") in keep or (
        isinstance(p.get("asset"), dict) and p["asset"].get("built_in") in keep))]


# Round G3, part 1 (item 4, 2 Dec 2026; real10's structure pod of 1 Dec: L0, the ground floor read from the typical plan,
# has one room fewer than L1-L6, which were furnished as L0): a floor is furnished as the typical floor only when it has
# the same rooms (``same_rooms``: as many, the same names, each area within ``SAME_ROOM_AREA`` of its twin's); when the
# typical floor itself differs from the floors that copy it while they agree among themselves, the lowest of them is
# their typical floor; a floor that differs from it is furnished on its own
SAME_ROOM_AREA = (0.5, 0.03)     # m2 and share: two rooms of one name are one room within the larger of these


def _room_rows(building: dict, level_id: str) -> list:
    rows = []
    for r in building.get("rooms") or []:
        if isinstance(r, dict) and r.get("level_id") == level_id:
            name = " ".join(str(r.get("label") or r.get("room_type") or "-").upper().split())
            rows.append((name, float(r.get("area_computed") or r.get("area") or 0.0)))
    return sorted(rows)


def same_rooms(building: dict, a: str, b: str) -> bool:
    """Whether the levels ``a`` and ``b`` have the same rooms (pure): as many, the same names, each area within
    ``SAME_ROOM_AREA`` of the room of the same name and rank on the other level."""
    ra, rb = _room_rows(building, a), _room_rows(building, b)
    if len(ra) != len(rb) or [n for n, _ in ra] != [n for n, _ in rb]:
        return False
    return all(abs(x - y) <= max(SAME_ROOM_AREA[0], SAME_ROOM_AREA[1] * max(x, y)) for (_, x), (_, y) in zip(ra, rb))


def copy_bases(building: dict) -> tuple[dict, dict]:
    """``({copy level: the level it is furnished as}, {level: why it is not a copy})`` (pure): of the levels a
    ``typical_of`` group holds (the typical floor and the levels that name it), the largest set of floors with the same
    rooms (``same_rooms``; ties: the set whose lowest floor is lowest) is the typical floor (its lowest floor) and its
    copies (G3 second fix round, C2: the majority of the identical floors, not the first floor that matches); every other
    level of the group is furnished on its own (the reason says why). Switch ``g3_copy_same_rooms`` (the code's, the
    environment's and the brief's ``rules_off``, C3): off, every level copies the floor its typical_of names."""
    from wenart.ingest import rule_guards as RG

    levels = {lv["id"]: lv for lv in building.get("levels") or [] if isinstance(lv, dict) and lv.get("id")}
    groups: dict = {}
    for lid, lv in levels.items():
        base = lv.get("typical_of")
        if base and base in levels and base != lid:
            groups.setdefault(base, []).append(lid)
    if not RG.active("g3_copy_same_rooms", building):
        # (switched off: every level copies the floor its typical_of names, as before G3)
        return {c: base for base, copies in groups.items() for c in copies}, {}
    bases, refused = {}, {}
    for base, copies in groups.items():
        members = sorted([base] + copies, key=lambda m: (float(levels[m].get("elevation") or 0.0), m))
        sets: list = []
        for m in members:
            for st in sets:
                if same_rooms(building, st[0], m) and all(same_rooms(building, o, m) for o in st[1:]):
                    st.append(m)
                    break
            else:
                sets.append([m])
        top = max(sets, key=lambda st: (len(st), -members.index(st[0])))
        typical = top[0]
        for m in members:
            if m == typical:
                continue
            if m in top:
                bases[m] = typical
            else:
                na, nb = len(_room_rows(building, m)), len(_room_rows(building, typical))
                refused[m] = (f"{m} has other rooms than its typical floor {typical} ({na} rooms against {nb}, or other "
                              f"names or areas; {len(top)} of {len(members)} floors of its group alike): furnished on "
                              f"its own, not as a copy (G3, item 4)")
    return bases, refused


def copy_of(building: dict) -> dict[str, str]:
    """``{copy level: the typical floor it copies}``: the one answer every reader of the typical floors uses (the
    furnishing, the build's architect keys, the AI architect's floor looks and carried decisions, the levels Argus and
    the forecast walk; G3 fix round, F6: they read ``typical_of``, so real10's L1-L6 were never looked at and L0's
    decisions were carried to floors with other rooms). ``copy_bases``; pure."""
    return copy_bases(building)[0]


def looked_levels(building: dict) -> list[str]:
    """The level ids an inspection walks: every level but a copy of a typical floor (``copy_of``; pure)."""
    copies = copy_of(building)
    return [lv.get("id") for lv in building.get("levels") or [] if isinstance(lv, dict)
            and lv.get("id") not in copies]


def _record_copies(building: dict, records: list) -> None:
    """G3 (item 4; real10: Argus conservation C1 listed the 222 pieces of the copied floors as lost after the build): the
    building as built names what each copy left out and what it took from its typical floor (``typical_copies``: one
    entry per copy level with the ids), so the stage comparison sees a record, not a loss (in place)."""
    from wenart.ingest import rule_guards as RG

    if not RG.active("g3_copy_same_rooms", building):
        return                      # (switched off: nothing new is written, C4)
    rows = [{k: v for k, v in r.items() if k in ("object", "value", "reason", "left_out", "copied", "kept_stairs",
                                                 "kept_of_typical")}
            for r in records]
    if rows:
        building["typical_copies"] = rows


def unfurnished_copies(building: dict) -> dict[str, str]:
    """``{copy level: typical floor}``: the copies left unfurnished (pure). User rule of 2 Nov 2026 ("for the buildings
    with the same exact floors more than 3 floors, we can skip the furnishing of the each exact floors, only 1 example
    floor furnishing would be enough"): when a typical floor and its copies are more than ``TYPICAL_FURNISH_EACH_MAX``
    identical floors, only the typical floor is furnished; its copies keep their stairs and nothing else."""
    groups: dict = {}
    for c, base in copy_bases(building)[0].items():
        groups.setdefault(base, []).append(c)
    return {c: base for base, copies in groups.items() if 1 + len(copies) > TYPICAL_FURNISH_EACH_MAX
            for c in copies}


def furnish_typical_copies(building: dict) -> list[dict]:
    """Every level that is a typical floor's copy (``typical_of``) furnished as its typical floor (in place; pure):
    its furniture and decor are replaced by the typical floor's, with the ids moved to the copy's level (``_<typical>_``
    read as ``_<copy>_``, an id without it gets ``@<copy>``), every reference to the typical floor's rooms, walls,
    openings, pieces and decor moved to the copy's own (``_renamed``: exact ids, and the level token inside group ids,
    slots and reasons; the evidence keeps naming the real source), ``floor_z`` raised by the levels' height difference
    and ``typical_copy_of`` naming the source item. Returns one assumed record per copy.

    2 Nov 2026 (real10 run 20261101-233829-full; user decision of 1 Nov 2026 for real10: one flat rendered per distinct
    plan, "the other typical floors are copies"): the stages furnished each typical floor on its own (the model picks
    varied floor by floor), so the build made 1,156 pieces and 1,601 decor items and was still at it after three hours;
    as copies the build makes the typical floor's pieces once and the copies as linked duplicates (``main``), and the
    building as built says what was built."""
    levels = {lv["id"]: lv for lv in building.get("levels") or [] if isinstance(lv, dict) and lv.get("id")}
    from wenart.ingest import rule_guards as RG

    noted = RG.active("g3_copy_same_rooms", building)     # (off: the records as before G3, C4)
    base_of, own = copy_bases(building)
    records = [{"object": f"level_{lid}", "field": "furnishing", "value": "own", "kind": "typical_copy",
                "parent": f"level_{lid}", "reason": why} for lid, why in sorted(own.items())]
    if not base_of:
        _record_copies(building, records)
        return records
    all_ids = {e["id"] for v in building.values() if isinstance(v, list) for e in v
               if isinstance(e, dict) and isinstance(e.get("id"), str)}
    bare = unfurnished_copies(building)
    for copy_id, base in sorted(base_of.items()):
        before = _ids_on(building, copy_id)
        if copy_id in bare:
            base_pieces = [e for e in building.get("furniture") or [] if isinstance(e, dict)
                           and e.get("level_id") == base]
            keep_src = kept_pieces(base_pieces)
            if not any(str(p.get("type") or "").lower() not in STAIR_TYPES for p in keep_src):
                # no drawn fixed equipment on the typical floor: the copy keeps its own stairs (as before)
                counts = {}
                for key in TYPICAL_FURNISHED:
                    old = building.get(key) or []
                    on = [e for e in old if isinstance(e, dict) and e.get("level_id") == copy_id]
                    keep = [e for e in on if key == "furniture" and str(e.get("type") or "").lower() in STAIR_TYPES]
                    building[key] = [e for e in old if not (isinstance(e, dict) and e.get("level_id") == copy_id)
                                     or e in keep]
                    counts[key] = {"was": len(on), "now": len(keep)}
                value, kept_ids, what = "none", [], f"its stairs kept ({counts['furniture']['now']})"
            else:
                # 26 Nov 2026 (R13): the typical floor's drawn fixed equipment, moved to the copy (ids, rooms, z) and
                # built as linked duplicates of the typical floor's objects (build: ``copy_furniture`` with ``only``);
                # the copy keeps its own stairs (as before); loose furniture and decor left out
                fixed = [p for p in keep_src if str(p.get("type") or "").lower() not in STAIR_TYPES]
                own_stairs = [e for e in building.get("furniture") or [] if isinstance(e, dict)
                              and e.get("level_id") == copy_id and str(e.get("type") or "").lower() in STAIR_TYPES]
                counts = _copy_items(building, base, copy_id, levels, all_ids, {"furniture": fixed, "decor": []})
                building["furniture"] = list(building.get("furniture") or []) + own_stairs
                counts["furniture"]["now"] += len(own_stairs)
                value, kept_ids = f"fixed as {base}", [p["id"] for p in fixed]
                what = (f"its stairs ({len(own_stairs)}) and {base}'s drawn fixed equipment kept ({len(fixed)} pieces: "
                        f"sanitary ware, kitchen runs and appliances, built-ins; linked duplicates of {base}'s)")
            n = 1 + sum(1 for b in base_of.values() if b == base)
            records.append({"object": f"level_{copy_id}", "field": "furnishing", "value": value,
                            "kind": "typical_copy", "parent": f"level_{copy_id}", "counts": counts,
                            **({"kept_of_typical": kept_ids} if kept_ids else {}),
                            "reason": (f"{copy_id} is one of {n} identical floors (a copy of the typical floor {base}, "
                                       f"typical_of): only {base} is furnished, as the example floor (user rule of 2 Nov "
                                       f"2026: more than {TYPICAL_FURNISH_EACH_MAX} identical floors, one example floor "
                                       f"furnished); its {counts['furniture']['was']} pieces and "
                                       f"{counts['decor']['was']} decor items are left out, {what}")})
            if noted:
                _note_ids(records[-1], building, copy_id, before)
            continue
        sources = {key: [e for e in building.get(key) or [] if isinstance(e, dict) and e.get("level_id") == base]
                   for key in TYPICAL_FURNISHED}
        counts = _copy_items(building, base, copy_id, levels, all_ids, sources)
        records.append({"object": f"level_{copy_id}", "field": "furnishing", "value": f"as {base}",
                        "kind": "typical_copy", "parent": f"level_{copy_id}",
                        "reason": (f"{copy_id} is a copy of the typical floor {base} (typical_of): furnished as {base} "
                                   f"({counts['furniture']['now']} pieces for the {counts['furniture']['was']} placed "
                                   f"on it, {counts['decor']['now']} decor items for {counts['decor']['was']}; one "
                                   f"flat design per typical floor, the copies built as linked duplicates)"),
                        "counts": counts})
        if noted:
            _note_ids(records[-1], building, copy_id, before)
    _record_copies(building, records)
    return records


def _ids_on(building: dict, level_id: str) -> set:
    return {e["id"] for key in TYPICAL_FURNISHED for e in building.get(key) or []
            if isinstance(e, dict) and e.get("level_id") == level_id and isinstance(e.get("id"), str)}


def _note_ids(record: dict, building: dict, level_id: str, before: set) -> None:
    """The ids a copy level left out and took from its typical floor, and the stairs it kept (G3, item 4; in place)."""
    after = _ids_on(building, level_id)
    record["left_out"] = sorted(before - after)
    # the pieces the copy took from its typical floor (their ids moved to the copy's level, so named by the source they
    # copy: ``typical_copy_of``; C4: comparing ids alone found none)
    record["copied"] = sorted(str(e["id"]) for key in TYPICAL_FURNISHED for e in building.get(key) or []
                              if isinstance(e, dict) and e.get("level_id") == level_id and e.get("typical_copy_of"))
    record["kept_stairs"] = sorted(e["id"] for e in building.get("furniture") or [] if isinstance(e, dict)
                                   and e.get("level_id") == level_id and str(e.get("type") or "").lower() in STAIR_TYPES
                                   and isinstance(e.get("id"), str))


def _copy_items(building: dict, base: str, copy_id: str, levels: dict, all_ids: set, sources: dict) -> dict:
    """The items ``sources`` (``{key: [items of the typical floor base]}``) moved to the level ``copy_id`` in place of
    the copy's own items of those keys (in place; pure): ids moved (``_<base>_`` read as ``_<copy>_``, else
    ``@<copy>``), every reference to the typical floor's elements moved to the copy's (``_renamed``), ``floor_z`` raised
    by the levels' height difference, ``typical_copy_of`` naming the source. Returns ``{key: {"was", "now"}}``."""
    tag, new_tag = f"_{base}_", f"_{copy_id}_"
    dz = float(levels[copy_id].get("elevation") or 0.0) - float(levels[base].get("elevation") or 0.0)
    rename: dict = {}
    for key, items in building.items():
        if key in TYPICAL_FURNISHED or not isinstance(items, list):
            continue
        for e in items:
            if isinstance(e, dict) and e.get("level_id") == base and isinstance(e.get("id"), str):
                twin = e["id"].replace(tag, new_tag, 1)
                if twin != e["id"] and twin in all_ids:
                    rename[e["id"]] = twin
    for key in TYPICAL_FURNISHED:
        for e in building.get(key) or []:
            if isinstance(e, dict) and e.get("level_id") == base and isinstance(e.get("id"), str):
                rename[e["id"]] = e["id"].replace(tag, new_tag, 1) if tag in e["id"] else f"{e['id']}@{copy_id}"
    counts = {}
    for key in TYPICAL_FURNISHED:
        items = sources.get(key) or []
        old = building.get(key) or []
        dropped = [e for e in old if isinstance(e, dict) and e.get("level_id") == copy_id]
        made = []
        for e in items:
            q = _renamed(_copy.deepcopy(e), rename, tag, new_tag)
            q["level_id"] = copy_id
            q["typical_copy_of"] = e["id"]
            if q.get("floor_z") is not None:
                q["floor_z"] = round(float(q["floor_z"]) + dz, 4)
            made.append(q)
        at = next((i for i, e in enumerate(old) if isinstance(e, dict) and e.get("level_id") == copy_id),
                  len(old))
        kept = [e for e in old if not (isinstance(e, dict) and e.get("level_id") == copy_id)]
        at = sum(1 for e in old[:at] if not (isinstance(e, dict) and e.get("level_id") == copy_id))
        building[key] = kept[:at] + made + kept[at:]
        counts[key] = {"was": len(dropped), "now": len(made)}
    return counts


def renamer(base: str, copy_id: str):
    """``(name_of, id_of)``: an object name and an element id of the typical floor ``base`` moved to ``copy_id`` (pure):
    the level token ``_<base>_`` read as ``_<copy>_``; a name without it gets ``@<copy>`` (an id without it is kept)."""
    tag, new_tag = f"_{base}_", f"_{copy_id}_"

    def name_of(name: str) -> str:
        return name.replace(tag, new_tag) if tag in name else f"{name}@{copy_id}"

    def id_of(value):
        return value.replace(tag, new_tag) if isinstance(value, str) and tag in value else value
    return name_of, id_of


def _raise_z(rec: dict, dz: float) -> None:
    for key in ("center",):
        v = rec.get(key)
        if isinstance(v, list) and len(v) == 3 and isinstance(v[2], (int, float)):
            v[2] = round(float(v[2]) + dz, 5)
    box = rec.get("box3d")
    if isinstance(box, dict):
        _raise_z(box, dz)


def copy_entries(entries: list, name_map: dict, base: str, copy_id: str, dz: float) -> list[dict]:
    """The manifest entries of the typical floor's furniture and decor objects for the copy (pure): only the entries of
    objects that were copied (``name_map``: source name -> copy name), every string with the level token moved
    (``_renamed``; the evidence, files and attributions kept), the 3D centres raised by ``dz``, ``level_id`` the
    copy's and ``typical_copy_of`` the source object."""
    tag, new_tag = f"_{base}_", f"_{copy_id}_"
    out = []
    for e in entries:
        if not isinstance(e, dict) or e.get("name") not in name_map:
            continue
        q = _renamed(_copy.deepcopy(e), {}, tag, new_tag)
        q["name"] = name_map[e["name"]]
        q["level_id"] = copy_id
        q["typical_copy_of"] = e["name"]
        _raise_z(q, dz)
        out.append(q)
    return out


def copy_summary(summary: dict, base: str, copy_id: str, objects: dict, only=None) -> dict:
    """The furniture summary of the copy (pure): the typical floor's, its ids moved, ``objects`` the copy's objects,
    the timings left out (they are the source's), ``typical_copy_of`` the typical floor. With ``only`` (the typical
    floor's piece ids an unfurnished copy keeps, R13) the counts are the copy's: its pieces, no decor, the fallbacks
    and pieces not built of those pieces only."""
    tag, new_tag = f"_{base}_", f"_{copy_id}_"
    s = {k: v for k, v in summary.items() if k not in ("objects", "slowest")}
    if only is not None:
        keep = set(only)
        s = {k: v for k, v in s.items() if k not in ("by_method", "bedding", "decor_skipped", "dressed_beds")}
        s["fallbacks"] = [x for x in summary.get("fallbacks") or [] if isinstance(x, dict) and x.get("id") in keep]
        s["not_built"] = [x for x in summary.get("not_built") or [] if isinstance(x, dict) and x.get("id") in keep]
        # review of 26 Nov 2026: no decor is copied, and only the kept pieces' built-in records belong to the copy
        # (a built-in is kept, ``copy_fixed``); the typical floor's others named hosts the copy lacks
        s["decor_not_rested"] = []
        s["built_in"] = [x for x in summary.get("built_in") or [] if isinstance(x, dict) and x.get("id") in keep]
        s["pieces"], s["decor"], s["proxies"] = len(objects), 0, 0
        s["fixed_only"] = True
    s = _renamed(_copy.deepcopy(s), {}, tag, new_tag)
    s["objects"] = objects
    s["typical_copy_of"] = base
    return s


def objects_under(objs: list, roots: list) -> list:
    """The objects of ``objs`` that are one of ``roots`` or under one of them (their parent chain reaches a root);
    pure on anything with ``name`` and ``parent`` (R13: an unfurnished copy duplicates only its kept pieces)."""
    names = {getattr(r, "name", None) for r in roots if r is not None}
    out = []
    for ob in objs:
        cur, hit = ob, False
        while cur is not None:
            if getattr(cur, "name", None) in names:
                hit = True
                break
            cur = getattr(cur, "parent", None)
        if hit:
            out.append(ob)
    return out


MODIFIER_OBJECT_ATTRS = ("object", "offset_object", "mirror_object", "start_cap", "end_cap", "curve", "target",
                         "origin")


def copy_furniture(src: dict, level: dict, parent_collection, manifest_objects: list, only=None) -> dict:
    """The typical floor's furniture and decor objects (``src``: ``{"level", "collection", "entries", "summary"}``)
    duplicated for the copy ``level`` (bpy): every object of the source collection (nested ones too) copied with its
    data shared, parents and modifier or constraint targets inside the set pointed at the copies, the roots raised by
    the levels' height difference, the string properties (``wenart_id`` ...) moved to the copy's level; the copies go
    in ``furniture_<level>`` under ``parent_collection``. The manifest entries are added; returns ``{"summary",
    "collection", "objects"}``. With ``only`` (26 Nov 2026, R13: an unfurnished copy's stairs and drawn fixed
    equipment) only the objects of those pieces of the typical floor (``summary["objects"]``) and what hangs under them
    are duplicated."""
    import bpy
    from mathutils import Matrix

    base = src["level"]["id"]
    copy_id = level["id"]
    dz = float(level.get("elevation") or 0.0) - float(src["level"].get("elevation") or 0.0)
    name_of, id_of = renamer(base, copy_id)
    dst = bpy.data.collections.new(f"furniture_{copy_id}")
    parent_collection.children.link(dst)
    bpy.context.view_layer.update()
    objs = list(src["collection"].all_objects)
    if only is not None:
        src_objects = src["summary"].get("objects") or {}
        objs = objects_under(objs, [src_objects.get(pid) for pid in only])
    made: dict = {}
    for ob in objs:
        new = ob.copy()
        new.name = name_of(ob.name)
        dst.objects.link(new)
        made[ob.name] = new
    shift = Matrix.Translation((0.0, 0.0, dz))
    for ob in objs:
        new = made[ob.name]
        if ob.parent is not None and ob.parent.name in made:
            new.parent = made[ob.parent.name]            # the local transform (basis, parent inverse) is kept
        elif ob.parent is None:
            new.matrix_basis = shift @ ob.matrix_basis
        else:
            new.matrix_world = shift @ ob.matrix_world
        for key in list(new.keys()):
            value = new[key]
            if isinstance(value, str):
                new[key] = id_of(value)
        for mod in new.modifiers:
            for attr in MODIFIER_OBJECT_ATTRS:
                target = getattr(mod, attr, None)
                if target is not None and getattr(target, "name", None) in made:
                    try:
                        setattr(mod, attr, made[target.name])
                    except (AttributeError, TypeError):
                        pass
        for con in new.constraints:
            target = getattr(con, "target", None)
            if target is not None and getattr(target, "name", None) in made:
                con.target = made[target.name]
    name_map = {k: v.name for k, v in made.items()}
    manifest_objects.extend(copy_entries(src["entries"], name_map, base, copy_id, dz))
    objects = {id_of(pid): made[ob.name] for pid, ob in (src["summary"].get("objects") or {}).items()
               if getattr(ob, "name", None) in made and (only is None or pid in only)}
    return {"summary": copy_summary(src["summary"], base, copy_id, objects, only), "collection": dst,
            "objects": len(made)}


def copy_scene_report(report: Optional[dict], base: str, copy_id: str) -> dict:
    """The scene-check report of a copy (pure): the typical floor's, its ids moved, ``typical_copy_of`` the typical
    floor (the copy's objects are the same meshes at the same places one storey up)."""
    tag, new_tag = f"_{base}_", f"_{copy_id}_"
    rep = _renamed(_copy.deepcopy(report or {}), {}, tag, new_tag)
    rep["typical_copy_of"] = base
    return rep
