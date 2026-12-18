"""Record contracts (round P2, 7 Dec 2026): the shapes of the records one stage writes and a later stage reads, written once.

Why: the crashes round P1's pre-flight found were reader crashes: a stage wrote a record in a shape the next one did not
expect (R26-C: a stair row with status ``open`` and no ``reason`` killed the build; D1: ``drawn_front_deg`` None where the
locked check wanted the drawn front). A contract names the key a consumer relies on, so the writer fails (or the replay,
``python -m wenart.replay run``, which checks every stored reading and every stage output) before a pod does.

Form: a pure-Python check module, not a JSON schema, for three reasons: (1) it runs inside Blender's Python, which has no
``jsonschema`` (``stair_access`` runs in the build); (2) it states rules a schema cannot (a ``reason`` that is a non-empty
text; a key required for two of four statuses); (3) every problem is one line that names the record and the key
(``f_L0_057: drawn_front_deg: ...``), the form the replay's report and a stage's error use. The building schema
(``building.schema.json``) stays the check of the JSON's types; the contracts add what the consumers rely on beyond them.

Where the contracts are stricter than the schema (the schema stays the check of the types; these are what a consumer
reads beyond them), so a stored reading may pass the schema and still break a contract:

- an empty string: an ``adjusted_by_ai`` ``reason`` (the schema asks for the key, not for text), an evidence entry's ``file``
  and a piece's ``drawn_type`` must be non-empty text;
- ``ceiling_height <= 0`` on a level (the schema asks for a number: ``build.main`` divides and stacks with it);
- ``adjusted_by_ai`` on a wall, an opening, a decor piece or a level: the schema defines it for rooms and furniture only, the
  contracts check it on every record list (``RECORD_LISTS``) because ``locked`` and the reports read it wherever it is set;
- a stair row of ``stair_access`` (the status decides which keys are needed), the ``drawn_*`` keys of a piece (a ``None``
  where the locked check wants the drawn value).

Only contracts the code relies on are here, each with its consumer in the comment. Every ``check_*`` function returns a
list of problems (empty = holds); ``enforce`` raises ``ContractError`` with all of them.
"""
from __future__ import annotations

import os
import re
from typing import Optional

EVIDENCE_METHODS = ("vector", "raster", "ocr", "ai", "derived", "inferred")   # building.schema.json $defs/evidence
STAIR_STATUSES = ("ok", "fixed", "open", "arrives_on_floor", "not judged", "steps")   # arrives_on_floor: F1 review, a floor of its own; steps: round S18, an entrance flight that reaches no floor above
RECORD_LISTS = ("walls", "openings", "rooms", "furniture", "decor", "levels")   # the lists whose items may carry adjusted_by_ai


class ContractError(ValueError):
    """A record breaks a contract; the message lists every problem (record, key, what is wrong)."""


def enforce(problems: list, what: str) -> None:
    """Raise ``ContractError`` naming ``what`` and every problem (no-op for an empty list)."""
    if problems:
        shown = "\n".join(f"  {p}" for p in problems[:40])
        more = f"\n  ... and {len(problems) - 40} more" if len(problems) > 40 else ""
        raise ContractError(f"{what}: {len(problems)} record contract problem(s):\n{shown}{more}")


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _text(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _id(rec) -> str:
    if isinstance(rec, dict):
        return str(rec.get("id") or rec.get("stair") or "?")
    return "?"


# ---------------------------------------------------------------------------------------------------- stair rows
def check_stair_row(row, where: str = "stair_access") -> list:
    """One row of ``stair_access.fix_arrivals()["stairs"]``. Consumers: ``build._stair_access_rows`` (``status``, and
    ``reason`` of a fixed or open row: a missing one killed a pod build, R26-C; ``found`` / ``change`` for the text),
    ``architect_details.stair_walks`` (``found``, ``change``, ``before`` / ``after`` of a fixed row, ``tried[].reading`` of
    an open one)."""
    if not isinstance(row, dict):
        return [f"{where}: a row is {type(row).__name__}, not a record"]
    name = f"{where} stair {row.get('stair')}"
    out = []
    if not _text(row.get("stair")):
        out.append(f"{where}: a row has no stair id (stair: {row.get('stair')!r})")
    status = row.get("status")
    if status not in STAIR_STATUSES:
        out.append(f"{name}: status {status!r} is none of {', '.join(STAIR_STATUSES)}")
        return out
    if not _text(row.get("level_id")):
        out.append(f"{name}: level_id is missing")
    if status == "steps" and not _text(row.get("found")):
        out.append(f"{name}: a steps row needs found (text), got {row.get('found')!r}")
    if status in ("fixed", "open", "arrives_on_floor"):
        if not _text(row.get("reason")):
            out.append(f"{name}: a {status} row needs a reason (text), got {row.get('reason')!r}")
        if not _text(row.get("found")):
            out.append(f"{name}: a {status} row needs found (text), got {row.get('found')!r}")
    if status == "fixed" and not _text(row.get("change")):
        out.append(f"{name}: a fixed row needs change (text), got {row.get('change')!r}")
    if status == "open":
        for i, t in enumerate(row.get("tried") or []):
            if not (isinstance(t, dict) and _text(t.get("reading"))):
                out.append(f"{name}: tried[{i}] needs a reading (text)")
    return out


def check_stair_access(result) -> list:
    """The whole ``fix_arrivals`` result: ``stairs`` a list of rows, ``fixed`` and ``open`` counts that equal the rows."""
    if not isinstance(result, dict) or not isinstance(result.get("stairs"), list):
        return ["stair_access: the result has no list of stair rows"]
    out = []
    for row in result["stairs"]:
        out += check_stair_row(row)
    for key in ("fixed", "open", "arrives_on_floor", "steps"):
        n = sum(1 for r in result["stairs"] if isinstance(r, dict) and r.get("status") == key)
        if key in ("arrives_on_floor", "steps") and key not in result:      # a result of an older writer has no such count
            continue
        if result.get(key) != n:
            out.append(f"stair_access: {key} is {result.get(key)!r}, the rows hold {n}")
    return out


# ---------------------------------------------------------------------------------------------------- inferred street
STREET_RULE = "site.inferred_street"          # looks round L3 (13 Dec 2026): wenart.blender.site.INFERRED_STREET_RULE
COMPASS_AXES = ("+x", "-x", "+y", "-y")


def _point(v) -> bool:
    return isinstance(v, (list, tuple)) and len(v) >= 2 and _num(v[0]) and _num(v[1])


def check_inferred_street(rec, where: str = "inferred street") -> list:
    """The street record ``site.street_side`` writes (``site_plan`` -> ``inferred_site`` ``street``): consumers are
    ``outside_roads`` (``edge_a`` and ``edge_b`` find the plot edge the street runs along), ``street_paths`` (the edge
    and ``direction``, the street's outside, to end the routes square), ``build_site`` (the manifest's
    ``site.inferred.street``: ``axis``, ``source``, ``opening_ids``, ``reason``) and the audit (the reason text)."""
    if not isinstance(rec, dict):
        return [f"{where}: is {type(rec).__name__}, not a record"]
    out = []
    if rec.get("rule") != STREET_RULE:
        out.append(f"{where}: rule is {rec.get('rule')!r}, not {STREET_RULE!r}")
    for key in ("edge_a", "edge_b", "direction"):
        if not _point(rec.get(key)):
            out.append(f"{where}: {key} is not a point (got {rec.get(key)!r})")
    d = rec.get("direction")
    if _point(d) and abs((d[0] ** 2 + d[1] ** 2) ** 0.5 - 1.0) > 0.01:
        out.append(f"{where}: direction {d!r} is not a unit vector")
    if rec.get("axis") not in COMPASS_AXES:
        out.append(f"{where}: axis {rec.get('axis')!r} is none of {', '.join(COMPASS_AXES)}")
    if not isinstance(rec.get("opening_ids"), list):
        out.append(f"{where}: opening_ids is not a list")
    for key in ("source", "reason", "decided_by"):
        if not _text(rec.get(key)):
            out.append(f"{where}: {key} is missing (text)")
    return out


def check_site_streets(recs, where: str = "site.streets") -> list:
    """``site.streets`` (the reading writes it, ``ingest.completion._street_records``; ``site.named_streets`` reads it;
    review pass 2 of L3, S3): the streets the drawing names, ``[{"id", "side", "name", "at", "evidence"}]``: ``side`` the
    plot side in the building frame (``+x`` ...), ``name`` the text as drawn, ``at`` where the text stands (building frame,
    metres) and ``evidence`` (file, page, layer or entity, method, confidence)."""
    if not isinstance(recs, list):
        return [f"{where}: is {type(recs).__name__}, not a list"]
    out = []
    for k, r in enumerate(recs):
        tag = f"{where}[{k}]"
        if not isinstance(r, dict):
            out.append(f"{tag}: is {type(r).__name__}, not a record")
            continue
        if r.get("side") not in COMPASS_AXES:
            out.append(f"{tag}: side {r.get('side')!r} is none of {', '.join(COMPASS_AXES)}")
        for key in ("id", "name"):
            if not _text(r.get(key)):
                out.append(f"{tag}: {key} is missing (text)")
        if not _point(r.get("at")):
            out.append(f"{tag}: at is not a point (got {r.get('at')!r})")
        ev = r.get("evidence")
        if not isinstance(ev, list) or not ev or not all(isinstance(x, dict) and x.get("method") for x in ev):
            out.append(f"{tag}: evidence is missing (a list of records with a method)")
    return out


def check_main_facade(rec, where: str = "main facade") -> list:
    """The one main-facade decision ``site.main_facade`` returns (``site_plan["main_facade"]``, ``prep["main_facade"]``):
    consumers are ``street_side`` and ``view_corridor`` (``direction``, ``decided_by``, ``source``, ``opening_ids``),
    ``build.sun_from_main_facade`` (``direction``, ``axis``), ``exterior.plan_exterior`` (``axis``, ``direction``,
    ``source``) and the exterior checks (``axis``)."""
    if not isinstance(rec, dict):
        return [f"{where}: is {type(rec).__name__}, not a record"]
    out = []
    if rec.get("axis") not in COMPASS_AXES:
        out.append(f"{where}: axis {rec.get('axis')!r} is none of {', '.join(COMPASS_AXES)}")
    if not _point(rec.get("direction")):
        out.append(f"{where}: direction is not a point (got {rec.get('direction')!r})")
    if not isinstance(rec.get("opening_ids"), list):
        out.append(f"{where}: opening_ids is not a list")
    for key in ("source", "decided_by", "reason"):
        if not _text(rec.get(key)):
            out.append(f"{where}: {key} is missing (text)")
    return out


def check_routed_path(rec, where: str = "routed path") -> list:
    """A path ``site.street_paths`` makes (an item of ``inferred["paths"]`` with ``routed`` true): consumers are the site
    plan's path areas (``polygon``), ``boundary_segments`` (the hedge's gap where the route's end meets the plot edge),
    ``place_trees`` (``polygon``, ``outward``), the manifest (``opening_ids``, ``length``, ``width``, ``route``), the exterior
    checks (``opening_ids``) and ``site_plan`` (``areas``: the legs and corner landings, straight strips ``grading`` steps)."""
    if not isinstance(rec, dict):
        return [f"{where}: is {type(rec).__name__}, not a record"]
    out = []
    ids = rec.get("opening_ids")
    if not (isinstance(ids, list) and ids and all(_text(i) for i in ids)):
        out.append(f"{where}: opening_ids is not a list of ids")
    if not (isinstance(rec.get("polygon"), list) and len(rec["polygon"]) >= 3 and all(_point(q) for q in rec["polygon"])):
        out.append(f"{where}: polygon has fewer than 3 points")
    if not (isinstance(rec.get("route"), list) and len(rec["route"]) >= 2 and all(_point(q) for q in rec["route"])):
        out.append(f"{where}: route has fewer than 2 points")
    for key in ("length", "width"):
        if not (_num(rec.get(key)) and rec[key] > 0):
            out.append(f"{where}: {key} is not a positive number (got {rec.get(key)!r})")
    if not _point(rec.get("outward")):
        out.append(f"{where}: outward is not a direction")
    if rec.get("routed") is not True:
        out.append(f"{where}: routed is not true")
    areas = rec.get("areas")
    if not (isinstance(areas, list) and areas and all(isinstance(a, dict) and _text(a.get("id")) and a.get("kind") == "path"
                                                       and isinstance(a.get("polygon"), list) and len(a["polygon"]) >= 3
                                                       for a in areas)):
        out.append(f"{where}: areas is not a list of path areas (one per leg and corner landing)")
    return out


# ---------------------------------------------------------------------------------------------------- adjusted_by_ai
def check_adjusted(rec, where: str) -> list:
    """An ``adjusted_by_ai`` record. Consumers: ``furniture.locked._changed_piece_problems`` (a piece without a ``reason``
    is refused: "adjusted_by_ai without a reason"; ``changed`` names the keys the stage changed), ``locked.merge_code_label``
    (``changed``, ``previous``), the reports (``by``, ``reason``). Project rule: every change is labelled with its reason."""
    if rec is None:
        return []
    if not isinstance(rec, dict):
        return [f"{where}: adjusted_by_ai is {type(rec).__name__}, not a record"]
    out = []
    if not _text(rec.get("reason")):
        out.append(f"{where}: adjusted_by_ai needs a reason (text), got {rec.get('reason')!r}")
    for key, kind in (("by", str), ("rule", str), ("crop", str), ("stage", str)):
        if rec.get(key) is not None and not isinstance(rec[key], kind):
            out.append(f"{where}: adjusted_by_ai.{key} is {type(rec[key]).__name__}, not {kind.__name__}")
    if rec.get("changed") is not None and not isinstance(rec["changed"], dict):
        out.append(f"{where}: adjusted_by_ai.changed is {type(rec['changed']).__name__}, not a record")
    if rec.get("previous") is not None and not isinstance(rec["previous"], list):
        out.append(f"{where}: adjusted_by_ai.previous is {type(rec['previous']).__name__}, not a list")
    if rec.get("carried_from") is not None and not _text(rec["carried_from"]):
        out.append(f"{where}: adjusted_by_ai.carried_from is {rec['carried_from']!r}, not the id of the level the decision was made on")
    return out


# ---------------------------------------------------------------------------------------------------- drawn_* keys
def _footprint_problems(fp, where: str) -> list:
    if not isinstance(fp, dict):
        return [f"{where}: is {type(fp).__name__}, not a footprint"]
    out = []
    c, s = fp.get("center"), fp.get("size")
    if not (isinstance(c, (list, tuple)) and len(c) >= 2 and all(_num(v) for v in c[:2])):
        out.append(f"{where}.center is {c!r}, not [x, y]")
    if not (isinstance(s, (list, tuple)) and len(s) >= 2 and all(_num(v) for v in s[:2])):
        out.append(f"{where}.size is {s!r}, not [width, depth]")
    if fp.get("rotation_deg") is not None and not _num(fp["rotation_deg"]):
        out.append(f"{where}.rotation_deg is {fp.get('rotation_deg')!r}, not a number")
    return out


def check_drawn_piece(piece) -> list:
    """The ``drawn_*`` keys of a furniture piece (round D1: the key present with None means "the drawing is silent", a
    missing key "not recorded yet"). Consumers: ``furniture.locked.drawn_value`` / ``_drawn_holds`` / ``drawn_silent`` (a
    value the locked check compares: a number or None for ``drawn_front_deg`` and ``drawn_height``, a text or None for
    ``drawn_type``), ``furniture.placer.drawn_piece`` (``drawn_footprint``: center, size)."""
    if not isinstance(piece, dict):
        return []
    pid = _id(piece)
    out = []
    for key in ("drawn_front_deg", "drawn_height"):
        if key in piece and piece[key] is not None and not _num(piece[key]):
            out.append(f"{pid}: {key} is {piece[key]!r}, not a number or None")
    if "drawn_type" in piece and piece["drawn_type"] is not None and not _text(piece["drawn_type"]):
        out.append(f"{pid}: drawn_type is {piece['drawn_type']!r}, not a text or None")
    if "drawn_footprint" in piece and piece["drawn_footprint"] is not None:
        out += _footprint_problems(piece["drawn_footprint"], f"{pid}: drawn_footprint")
    return out


# ---------------------------------------------------------------------------------------------------- columns
COLUMN_LABELS = ("from_documents", "inferred")


def check_column(col, where: Optional[str] = None) -> list:
    """A ``building.columns`` item (structure round S12, ``ingest.columns``). Consumers: the build (``blender.columns``
    reads ``level_id``, ``footprint`` centre, size and rotation, and ``height``: a missing key is a ``KeyError`` there),
    ``stair_access.walk_graph`` and RC17 ``column_in_the_way`` (``footprint``), the reading check's report (``label``,
    ``inference.reason``) and the project rule that every element carries its label and its evidence: ``from_documents``
    with an evidence entry that names the drawn entity, or ``inferred`` with the rule and the reason."""
    if not isinstance(col, dict):
        return [f"{where or 'column'}: a column is {type(col).__name__}, not a record"]
    name = where or f"column {_id(col)}"
    out = []
    if not _text(col.get("id")):
        out.append(f"{name}: id is {col.get('id')!r}, not a text")
    if not _text(col.get("level_id")):
        out.append(f"{name}: level_id is {col.get('level_id')!r}, not a text")
    out += _footprint_problems(col.get("footprint"), f"{name}: footprint")
    fp = col.get("footprint")
    if isinstance(fp, dict) and isinstance(fp.get("size"), (list, tuple)) and len(fp["size"]) >= 2 \
            and all(_num(v) for v in fp["size"][:2]) and not all(float(v) > 0 for v in fp["size"][:2]):
        out.append(f"{name}: footprint.size {fp['size']!r} is not positive")
    h = col.get("height")
    if not (_num(h) and float(h) > 0):
        out.append(f"{name}: height is {h!r}, not a positive number (the storey's floor-to-floor height)")
    if col.get("label") not in COLUMN_LABELS:
        out.append(f"{name}: label {col.get('label')!r} is neither from_documents nor inferred")
    out += check_evidence_list(col, name)
    ev = col.get("evidence")
    if col.get("label") == "from_documents" and isinstance(ev, list) and ev and \
            not any(isinstance(e, dict) and _text(e.get("entity")) and e.get("method") in ("vector", "raster", "ocr")
                    for e in ev):
        out.append(f"{name}: a from_documents column needs an evidence entry with the drawn entity and a drawn method")
    if col.get("label") == "inferred":
        inf = col.get("inference")
        if not (isinstance(inf, dict) and _text(inf.get("rule")) and _text(inf.get("reason"))):
            out.append(f"{name}: an inferred column needs inference.rule and inference.reason (text)")
    out += check_adjusted(col.get("adjusted_by_ai"), name)
    return out


def _rows(rows, where: str, keys: tuple, optional: bool = True) -> list:
    """A list of records that each hold the text keys ``keys`` (None allowed when ``optional``)."""
    if rows is None and optional:
        return []
    if not isinstance(rows, list):
        return [f"{where}: is {type(rows).__name__}, not a list of rows"]
    out = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            out.append(f"{where}/{i}: a row is {type(r).__name__}, not a record")
            continue
        for k in keys:
            if not _text(r.get(k)):
                out.append(f"{where}/{i}: {k} is {r.get(k)!r}, not a text")
    return out


def check_columns_record(rec, where: str = "level_inference/columns") -> list:
    """``building["level_inference"]["columns"]`` (structure round S12, review pass 1 M3; written by ``ingest.columns.apply``).
    Consumers: the reading check's report (``reading_check.column_lines``: ``levels``, ``inferred``, ``skipped``,
    ``candidates``, ``conflicts``, ``moved_pieces``, ``piece_overlaps``), the self-check. Every list of rows names the drawn
    entity (or the piece) and the reason, so the report never meets a missing key."""
    if rec is None:
        return []
    if not isinstance(rec, dict):
        return [f"{where}: is {type(rec).__name__}, not a record"]
    out = []
    if not _text(rec.get("rule")):
        out.append(f"{where}.rule is {rec.get('rule')!r}, not a text")
    if not isinstance(rec.get("items"), list):
        out.append(f"{where}.items is not a list of column ids")
    levels = rec.get("levels")
    if not (isinstance(levels, dict) and all(isinstance(v, dict) and isinstance(v.get("columns"), list)
                                             for v in levels.values())):
        out.append(f"{where}.levels is not a record of levels with a list of columns each")
    out += _rows(rec.get("inferred"), f"{where}.inferred", ("id", "level_id", "rule", "reason"))
    for key in ("skipped", "candidates", "conflicts"):
        out += _rows(rec.get(key), f"{where}.{key}", ("entity", "level_id", "reason"))
    out += _rows(rec.get("moved_pieces"), f"{where}.moved_pieces", ("piece", "level_id"))
    out += _rows(rec.get("piece_overlaps"), f"{where}.piece_overlaps", ("piece", "level_id", "reason"))
    for i, row in enumerate(rec.get("conflicts") or []):
        if isinstance(row, dict) and not (isinstance(row.get("evidence"), list) and len(row["evidence"]) >= 2):
            out.append(f"{where}.conflicts/{i}: a conflict names the evidence of both drawn things (a list of 2)")
    return out


GROUND_CUT_BAND_KEYS = ("rooms", "walls", "openings", "furniture", "symbols", "balconies")


def check_ground_cut(cut, where: str = "level_inference/storeys/ground_floor/cut") -> list:
    """The record of ``ingest.ground_floor.cut`` (structure round S12, review pass 1 M3). Consumers: the reading check's
    ``inferred_lines`` (``rooms_cut``, ``rooms_dropped``, ``windows_moved``, ``openings_dropped``, ``removed_band``) and the
    warnings of ``ground_floor.apply``. ``removed_band`` lists the ids the cut removed per kind and the ``survivors`` it
    could not (a record of lists); ``openings_dropped`` rows carry the opening's id and the reason; ``windows_moved`` rows
    carry the original and the new id and how far it moved."""
    if cut is None:
        return []
    if not isinstance(cut, dict):
        return [f"{where}: is {type(cut).__name__}, not a record"]
    out = []
    band = cut.get("removed_band")
    if band is not None:
        if not isinstance(band, dict):
            out.append(f"{where}.removed_band is {type(band).__name__}, not a record")
        else:
            for k in GROUND_CUT_BAND_KEYS:
                v = band.get(k)
                if not (isinstance(v, list) and all(_text(x) for x in v)):
                    out.append(f"{where}.removed_band.{k} is {v!r}, not a list of ids")
            sv = band.get("survivors")
            if not (isinstance(sv, dict) and all(isinstance(v, list) for v in sv.values())):
                out.append(f"{where}.removed_band.survivors is {sv!r}, not a record of lists")
    out += _rows(cut.get("openings_dropped"), f"{where}.openings_dropped", ("id", "reason"))
    moved = cut.get("windows_moved")
    if moved is not None:
        if not isinstance(moved, list):
            out.append(f"{where}.windows_moved is {type(moved).__name__}, not a list")
        else:
            for i, m in enumerate(moved):
                if not (isinstance(m, dict) and _text(m.get("from")) and _text(m.get("to"))):
                    out.append(f"{where}.windows_moved/{i}: needs from, to (ids)")
                elif "moved_m" in m and not _num(m.get("moved_m")):
                    # S12 writes moved_m (wall_id, room_id too); a reading stored before S12 (results/readings/, round P2)
                    # has none: the row is accepted, a present value must be a number
                    out.append(f"{where}.windows_moved/{i}: moved_m is {m.get('moved_m')!r}, not a number")
    return out


def check_moved_opening(o, where: Optional[str] = None) -> list:
    """An opening a ground cut moved onto the new facade (``adjusted_by_ai.rule`` ``ground_window_moved``; S12): it keeps the
    drawn window as ``drawn_footprint`` (``center``, ``size``), the reason in ``adjusted_by_ai`` and the original evidence plus
    its own entry. Consumers: the reading check (``windows_moved``), the audit's conservation check (a moved opening is not a
    lost one), ``Level.taken`` (the centre and width)."""
    if not isinstance(o, dict) or (o.get("adjusted_by_ai") or {}).get("rule") != "ground_window_moved":
        return []
    name = where or f"opening {_id(o)}"
    out = []
    if "drawn_footprint" not in o or o["drawn_footprint"] is None:
        out.append(f"{name}: a moved window keeps drawn_footprint (the drawn window's centre and size)")
    else:
        out += _footprint_problems(o["drawn_footprint"], f"{name}: drawn_footprint")
    if not (isinstance(o.get("evidence"), list) and len(o["evidence"]) >= 2):
        out.append(f"{name}: a moved window keeps the drawn evidence and adds its own entry (at least 2)")
    return out


# ---------------------------------------------------------------------------------------------------- evidence
def check_evidence_entry(ev, where: str) -> list:
    """One evidence entry. Consumers: the reports and the reading check (``file``, ``method``, ``confidence`` are read
    for every element; ``building.schema.json $defs/evidence`` requires them, Blender's Python cannot check that)."""
    if not isinstance(ev, dict):
        return [f"{where}: an evidence entry is {type(ev).__name__}, not a record"]
    out = []
    if not _text(ev.get("file")):
        out.append(f"{where}: 'file' is a required property of an evidence entry (got {ev.get('file')!r})")
    if ev.get("method") not in EVIDENCE_METHODS:
        out.append(f"{where}: method {ev.get('method')!r} is none of {', '.join(EVIDENCE_METHODS)}")
    c = ev.get("confidence")
    if not (_num(c) and 0.0 <= float(c) <= 1.0):
        out.append(f"{where}: confidence {c!r} is not a number from 0 to 1")
    if ev.get("carried_from") is not None and not _text(ev["carried_from"]):
        out.append(f"{where}: carried_from is {ev['carried_from']!r}, not the id of the level the decision was made on")
    return out + check_angled_evidence(ev, where)


def check_angled_evidence(ev, where: str) -> list:
    """S2 (13 Dec 2026): the record ``evidence["angled"]`` of a wall the wall reader builds on its drawn angle
    (``walls.angled_face_walls`` and ``walls.angled_band_walls``: the face-pair and the filled-band walls; written there, read by ``openings.at_angle`` to keep the wall out of the axis pieces; the walls of the G3 angled frames carry none and are tested by their angle):
    ``off_deg`` (the angle off the plan's axes), ``length_m``, ``drift_m`` (what an axis rectangle would drift over that
    length) as numbers and ``rule`` (text). An entry without the record is no angled wall."""
    rec = ev.get("angled") if isinstance(ev, dict) else None
    if rec is None:
        return []
    if not isinstance(rec, dict):
        return [f"{where}: 'angled' is {type(rec).__name__}, not a record"]
    out = [f"{where}: angled.{k} is {rec.get(k)!r}, not a number" for k in ("off_deg", "length_m", "drift_m")
           if not _num(rec.get(k))]
    if not _text(rec.get("rule")):
        out.append(f"{where}: angled.rule is missing")
    return out


def check_evidence_list(rec, where: str, required: bool = True) -> list:
    """A record's ``evidence`` list (a room's included): a list of entries, at least one when ``required`` (the project rule:
    every wall, door, window, room, piece and label carries evidence). Consumer: the reading check's evidence rules, the
    reports' "where it comes from" line (``evidence[0]``)."""
    ev = rec.get("evidence") if isinstance(rec, dict) else None
    if ev is None:
        return [f"{where}: evidence is missing"] if required else []
    if not isinstance(ev, list):
        return [f"{where}: evidence is {type(ev).__name__}, not a list"]
    if required and not ev:
        return [f"{where}: evidence is an empty list"]
    out = []
    for i, e in enumerate(ev):
        out += check_evidence_entry(e, f"{where}/evidence/{i}")
    return out


# ---------------------------------------------------------------------------------------------------- levels
def check_level(level, where: Optional[str] = None) -> list:
    """A level record. Consumers: the build (``level["id"]``, ``level["elevation"]``, ``level["ceiling_height"]`` are
    indexed, not read with a default: a missing key is a ``KeyError`` in ``build.main``), ``stair_access._elev`` and the
    slab plan (``elevation`` a number to sort by), ``views`` (``id``)."""
    if not isinstance(level, dict):
        return [f"{where or 'levels'}: a level is {type(level).__name__}, not a record"]
    name = where or f"level {level.get('id')}"
    out = []
    if not _text(level.get("id")):
        out.append(f"{name}: id is missing")
    for key in ("elevation", "ceiling_height"):
        if not _num(level.get(key)):
            out.append(f"{name}: {key} is {level.get(key)!r}, not a number")
    if _num(level.get("ceiling_height")) and level["ceiling_height"] <= 0:
        out.append(f"{name}: ceiling_height {level['ceiling_height']!r} is not above 0")
    if "block" in level and not (_text(level["block"]) and len(level["block"]) <= 4):
        out.append(f"{name}: block is {level['block']!r}, not the tag of a block (round S15: a project holds buildings, not storeys)")
    return out


def check_level_blocks(levels, project_blocks, where: str = "levels") -> list:
    """The ``block`` of the levels against the project's block table (round S15 review R4; written by ``sheets.blocks.tag_levels`` into the
    sheets levels and copied into the building's levels by ``sheets.to_building.level_fields``): a level that names a block names a block of
    ``project_blocks`` that is built, and every storey of the built block is tagged with it."""
    if not isinstance(project_blocks, dict):
        return []
    built = {b.get("tag") for b in project_blocks.get("blocks") or [] if b.get("built")}
    out = []
    for lv in levels or []:
        if isinstance(lv, dict) and "block" in lv and lv["block"] not in built:
            out.append(f"{where}: level {lv.get('id')} names block {lv['block']!r}, which is not a built block of the table ({sorted(built)})")
    return out


def check_draft_blocks(rec, where: str = "draft.blocks") -> list:
    """The ``blocks`` section of the reading agent's draft (round S15 review R4; ``reading_agent.draft`` copies ``tags``, ``built``, ``blocks`` and
    ``project_blocks`` of the sheets record; ``packet`` prints the block table, ``questions`` offers ``tags`` as the options of ``region_block``)."""
    if rec is None:
        return []
    if not isinstance(rec, dict):
        return [f"{where}: is {type(rec).__name__}, not a record"]
    out = []
    if not (isinstance(rec.get("tags"), list) and all(_text(t) for t in rec["tags"])):
        out.append(f"{where}: tags is not a list of block tags")
    if not isinstance(rec.get("blocks"), list):
        out.append(f"{where}: blocks is not a list")
    else:
        for i, b in enumerate(rec["blocks"]):
            if not (isinstance(b, dict) and _text(b.get("tag"))):
                out.append(f"{where}.blocks[{i}]: has no tag")
    pb = rec.get("project_blocks")
    if pb is not None and not (isinstance(pb, dict) and pb.get("rule") == "project_blocks"):
        out.append(f"{where}: project_blocks is not the project_blocks record")
    return out


# ---------------------------------------------------------------------------------------------------- completions
# round F1: the kinds the completions of wenart/blender/complete make (``kind`` of their records; checked by ``check_completion``)
COMPLETION_KINDS = ("slab", "slab_piece", "stair_continues", "stair_landing", "stair_passage", "stair_own_floor",
                    "roof_flat", "roof_default", "roof_outline", "hull_wall", "door_landing", "door_from_twin", "slab_cover",
                    "label_room", "shopfront")
# kinds only the code makes; the reasoning reader never proposes them (``reading_agent.schemas.COMPLETIONS`` leaves them out):
# round S10 the reading's own label-room completions (``wenart.ingest.label_rooms``); round S8 (review S7) the roof default,
# a rule of the build decided from the building's own evidence
CODE_COMPLETION_KINDS = ("label_room", "shopfront", "roof_default", "roof_flat")


def check_completion(rec, where: str = "completions") -> list:
    """One completion record (round F1, ``wenart.blender.complete.record``). Consumers: the build's warnings and assumed
    items (``rule``, ``reason``), the pre-flight's completeness count and the report (``kind``, ``level_id``, ``items``), the
    reading check's evidence rule (``evidence`` with ``method: inferred``). Project rule: every completion is labelled
    ``inferred`` with its reason and the rule that made it, never silently."""
    if not isinstance(rec, dict):
        return [f"{where}: a completion is {type(rec).__name__}, not a record"]
    name = f"{where} {_id(rec)}"
    out = []
    if not _text(rec.get("id")):
        out.append(f"{name}: id is missing")
    for key in ("rule", "kind", "reason"):
        if not _text(rec.get(key)):
            out.append(f"{name}: {key} is {rec.get(key)!r}, not a text")
    if _text(rec.get("kind")) and rec["kind"] not in COMPLETION_KINDS + CODE_COMPLETION_KINDS:
        out.append(f"{name}: kind {rec['kind']!r} is none of {', '.join(COMPLETION_KINDS + CODE_COMPLETION_KINDS)}")
    if rec.get("label") != "inferred" or rec.get("inferred") is not True:
        out.append(f"{name}: a completion is labelled inferred (label {rec.get('label')!r}, inferred "
                   f"{rec.get('inferred')!r})")
    if not isinstance(rec.get("items"), list):
        out.append(f"{name}: items is {type(rec.get('items')).__name__}, not a list")
    ev = rec.get("evidence")
    if not isinstance(ev, list) or not ev:
        out.append(f"{name}: evidence is missing")
    else:
        for i, e in enumerate(ev):
            out += check_evidence_entry(e, f"{name}/evidence/{i}")
        if not any(isinstance(e, dict) and e.get("method") == "inferred" for e in ev):
            out.append(f"{name}: no evidence entry of method inferred")
    return out


ROOF_SPAN_AXES = ("x", "y", None)


REPLAY_READING_ENV = "WENART_REPLAY_READING"     # set to 1 by ``wenart.replay`` (and inherited by its stage processes): the reading is a stored one


ELEVATION_ROOF_TYPES = ("none", "flat", "pitched", "curved")
ELEVATION_CLASSES = ("section", "elevation")
SHAPE_KINDS = ("total_height", "storey_height", "roof", "parapet", "balcony", "setback", "overhang", "openings", "ground", "body_width",
               "band", "shape_gap", "elevation_missing", "elevation_view", "datum", "elevation_error")
SHAPE_DELTA_KINDS = ("parapet", "balcony", "setback", "overhang", "openings", "roof", "ground", "band")
# the features of a drawn elevation the reading agent's ``elevation_feature`` proposals name (round S13; ``reading_agent.schemas``)
ELEVATION_FEATURES = ("storey_line", "ground_line", "roof_line", "roof_spring", "parapet", "balcony", "setback", "band")
ELEVATION_PREFER = ("section", "marks", "elevation")      # review S13 pass 1 R3, pass 2 R1: what a conflict of two drawn values is decided for: a roof_spring against the section (section | elevation), a ground_line against the plan marks (marks | elevation); the default is always the drawn mark or section
ROOF_SPRING_PARTS = ("spring", "eaves", "cornice")      # round S13: what a printed level mark at the roof profile is (``roof_spring``)


def check_drawn_elevation(rec, where: str = "drawn_elevation") -> list:
    """One ``drawn_elevation`` record (round S13, ``wenart.sheets.elevation_shape.read_region``; consumers: the comparison
    ``reading_check.elevation`` (RC19), the reading agent's draft rows and its verify of the elevation kinds, the storey pitch the
    heights take where no section gives them). Holds: ``id``, ``region``, a ``class`` section or elevation, a ``side`` (a text
    or None), ``mpu`` a number over 0, ``frame.offset`` and ``body.width_m`` numbers (the printed frame and the body's width),
    ``storey_lines`` rows with ``id``, ``z``, ``x0`` <= ``x1`` and evidence entities, ``floors`` ids of those rows, ``silhouette`` rows with
    ``z0`` < ``z1`` and ``x0`` <= ``x1``, a ``roof`` with a known type (a curved or pitched roof carries eaves and ridge numbers,
    eaves not above ridge), ``balconies`` and ``openings`` rows with an id and their numbers, every item an id that is unique in the
    record; a record the agent wrote carries a model and a reason in its evidence."""
    if not isinstance(rec, dict):
        return [f"{where}: a drawn elevation is {type(rec).__name__}, not a record"]
    name = f"{where} {rec.get('id')}"
    out = []
    for k in ("id", "region"):
        if not _text(rec.get(k)):
            out.append(f"{name}: {k} is {rec.get(k)!r}, not a text")
    if rec.get("class") not in ELEVATION_CLASSES:
        out.append(f"{name}: class {rec.get('class')!r} is not section or elevation")
    if rec.get("side") is not None and not _text(rec.get("side")):
        out.append(f"{name}: side is {rec.get('side')!r}, a text or None")
    if not (_num(rec.get("mpu")) and rec["mpu"] > 0):
        out.append(f"{name}: mpu is {rec.get('mpu')!r}, a number over 0")
    if not (isinstance(rec.get("frame"), dict) and _num(rec["frame"].get("offset"))):
        out.append(f"{name}: frame.offset is not a number")
    if not (isinstance(rec.get("body"), dict) and _num(rec["body"].get("width_m")) and rec["body"]["width_m"] > 0):
        out.append(f"{name}: body.width_m is not a number over 0")
    seen = set()

    def item(row, key, nums, ev_needed=True, label=""):
        w = f"{name}/{key} {row.get('id') if isinstance(row, dict) else row!r}"
        if not isinstance(row, dict):
            out.append(f"{w}: a row is {type(row).__name__}")
            return
        if not _text(row.get("id")):
            out.append(f"{w}: id is not a text")
        elif row["id"] in seen:
            out.append(f"{w}: id used twice in the record")
        seen.add(row.get("id"))
        for n in nums:
            if not _num(row.get(n)):
                out.append(f"{w}: {n} is {row.get(n)!r}, not a number")
        if ev_needed and not isinstance(row.get("evidence"), list):
            out.append(f"{w}: evidence is not a list")

    ids = []
    for r in rec.get("storey_lines") or []:
        item(r, "storey_lines", ("z", "x0", "x1"))
        if isinstance(r, dict):
            ids.append(r.get("id"))
            if _num(r.get("x0")) and _num(r.get("x1")) and r["x0"] > r["x1"]:
                out.append(f"{name}/storey_lines {r.get('id')}: x0 is over x1")
    if not isinstance(rec.get("storey_lines"), list):
        out.append(f"{name}: storey_lines is not a list")
    for f in rec.get("floors") or []:
        if f not in ids:
            out.append(f"{name}: floors names {f!r}, no storey line of the record")
    for r in rec.get("silhouette") or []:
        if not (isinstance(r, dict) and all(_num(r.get(k)) for k in ("z0", "z1", "x0", "x1")) and r["z0"] < r["z1"] and r["x0"] <= r["x1"]):
            out.append(f"{name}/silhouette: a band needs numbers with z0 under z1 and x0 not over x1 ({r!r})")
    roof = rec.get("roof")
    if not isinstance(roof, dict) or roof.get("type") not in ELEVATION_ROOF_TYPES:
        out.append(f"{name}: roof.type {roof.get('type') if isinstance(roof, dict) else roof!r} is none of {', '.join(ELEVATION_ROOF_TYPES)}")
    elif roof["type"] in ("curved", "pitched"):
        if not (_num(roof.get("eaves_z")) and _num(roof.get("ridge_z"))):
            out.append(f"{name}: a {roof['type']} roof carries eaves_z and ridge_z numbers")
        elif roof["eaves_z"] > roof["ridge_z"]:
            out.append(f"{name}: roof eaves_z is above ridge_z")
    for r in rec.get("balconies") or []:
        item(r, "balconies", ("storey_z", "x0", "x1", "width_m"))
    for r in rec.get("openings") or []:
        item(r, "openings", ("x", "width", "sill", "head"), ev_needed=False)
    par = rec.get("parapet")
    if par is not None:
        item(par, "parapet", ("top_z",), ev_needed=False)
    for r in rec.get("bands") or []:
        item(r, "bands", ("z0", "z1", "left_m", "right_m"))
        if isinstance(r, dict) and _num(r.get("z0")) and _num(r.get("z1")) and r["z0"] >= r["z1"]:
            out.append(f"{name}/bands {r.get('id')}: z0 is not under z1")
    if rec.get("method") not in ("rule_reader", "agent"):
        out.append(f"{name}: method {rec.get('method')!r} is rule_reader or agent")
    return out


def check_shape_findings(found, where: str = "shape findings") -> list:
    """The ``elevation_shape`` findings of the reading check (RC19; consumers: the report, the reading agent's gate, the
    completion's ``shape_deltas``): a ``claim`` elevation_shape, a ``kind`` of ``SHAPE_KINDS``, a ``severity`` major, minor or
    info, a message, and for a measured kind (not ``elevation_missing``, ``elevation_view``, ``datum``, ``elevation_error``) the
    ``drawn`` and ``built`` values, a ``delta`` (None where a count or a type is the difference) and a ``facade`` and ``region``."""
    out = []
    for i, f in enumerate(found or []):
        w = f"{where}[{i}]"
        if not isinstance(f, dict):
            out.append(f"{w}: a finding is {type(f).__name__}")
            continue
        if f.get("claim") != "elevation_shape":
            out.append(f"{w}: claim {f.get('claim')!r} is not elevation_shape")
        if f.get("kind") not in SHAPE_KINDS:
            out.append(f"{w}: kind {f.get('kind')!r} is none of {', '.join(SHAPE_KINDS)}")
        if f.get("severity") not in ("major", "minor", "info"):
            out.append(f"{w}: severity {f.get('severity')!r} is major, minor or info")
        if not _text(f.get("message")):
            out.append(f"{w}: message is not a text")
        if f.get("kind") in ("total_height", "storey_height", "roof", "parapet", "balcony", "setback", "overhang", "openings", "ground", "body_width"):
            if "drawn" not in f or "built" not in f or "delta" not in f:
                out.append(f"{w}: a measured finding carries drawn, built and delta")
            if not _text(f.get("facade")) or not _text(f.get("region")):
                out.append(f"{w}: a measured finding names its facade and region")
    return out


def check_elevation_effect(e, where: str = "elevation_feature") -> list:
    """The ``effect`` of an accepted ``elevation_feature`` decision (round S13; ``reading_agent.verify.v_elevation_feature`` writes it,
    ``ingest.agent_reading`` (``elevation_pitch``, ``apply_elevation``) reads it): ``op`` ``elevation_feature``, a ``feature`` of
    ``ELEVATION_FEATURES``, the ``view`` and ``region`` ids (texts), ``z_building`` a number or None, a storey line carries its level's
    ``order`` and ``was`` (the reading's floor) numbers, ``evidence`` a list."""
    if not isinstance(e, dict):
        return [f"{where}: an effect is {type(e).__name__}, not a record"]
    out = []
    if e.get("op") != "elevation_feature":
        out.append(f"{where}: op is {e.get('op')!r}, not elevation_feature")
    if e.get("feature") not in ELEVATION_FEATURES:
        out.append(f"{where}: feature {e.get('feature')!r} is none of {', '.join(ELEVATION_FEATURES)}")
    for k in ("view", "region"):
        if not _text(e.get(k)):
            out.append(f"{where}: {k} is {e.get(k)!r}, not a text")
    if e.get("z_building") is not None and not _num(e["z_building"]):
        out.append(f"{where}: z_building is {e['z_building']!r}, not a number or None")
    if e.get("feature") == "storey_line":
        for k in ("order", "was"):
            if not _num(e.get(k)):
                out.append(f"{where}: a storey line carries {k} (a number), it is {e.get(k)!r}")
    if not isinstance(e.get("evidence"), list):
        out.append(f"{where}: evidence is not a list")
    return out


def check_shape_deltas(rows, where: str = "shape_deltas") -> list:
    """The ``shape_deltas`` of a reading (what the drawn elevation gives and the model lacks; the next round's build reads them): rows
    with a ``kind`` of ``SHAPE_DELTA_KINDS``, a ``facade``, a ``message`` and an ``evidence`` list."""
    out = []
    for i, r in enumerate(rows or []):
        w = f"{where}[{i}]"
        if not isinstance(r, dict) or r.get("kind") not in SHAPE_DELTA_KINDS or not _text(r.get("message")) \
                or not isinstance(r.get("evidence"), list):
            out.append(f"{w}: a row needs a kind of {', '.join(SHAPE_DELTA_KINDS)}, a message and an evidence list ({r!r:.80})")
    return out


GROUND_FROM_ELEVATION_RULE_NAME = "ground_from_elevation"
ELEVATION_QUESTION_KINDS = ("elevation_view", "elevation_roof_conflict", "elevation_ground_conflict", "elevation_region")


def check_ground_levels(levels, where: str = "site.ground.levels") -> list:
    """The entries of ``site.ground.levels`` the drawn elevations wrote (rule ``ground_from_elevation``; writer ``ingest.agent_reading.apply_elevation``,
    consumer ``blender.site.terrain_model``; review S13 pass 1 R5): a compass ``side``, ``z`` a record with a numeric ``value``, a ``method`` and a
    ``confidence`` in 0..1, the ``decision`` id, an ``evidence`` list and ``inferred`` True. Entries of other rules are not checked here."""
    out = []
    for i, x in enumerate(levels or []):
        if not isinstance(x, dict) or x.get("rule") != GROUND_FROM_ELEVATION_RULE_NAME:
            continue
        w = f"{where}[{i}]"
        z = x.get("z")
        if x.get("side") not in ("north", "south", "east", "west"):
            out.append(f"{w}: side {x.get('side')!r} is no compass side")
        if not isinstance(z, dict) or not _num(z.get("value")) or not _text(z.get("method")) or not _num(z.get("confidence")) \
                or not 0.0 <= z["confidence"] <= 1.0:
            out.append(f"{w}: z is a record with a numeric value, a method and a confidence in 0..1 ({z!r:.60})")
        state = x.get("state")
        if not _text(x.get("decision")) or not isinstance(x.get("evidence"), list) or not isinstance(x.get("inferred"), bool) \
                or x["inferred"] == (state == "agrees"):
            out.append(f"{w}: a drawn ground level carries its decision id, an evidence list and inferred (True unless its marks confirm it: state agrees)")
        if state is not None and state not in ("agrees", "no_marks", "decided", "conflict"):
            out.append(f"{w}: state {state!r} is agrees, no_marks, decided or conflict")
        mc = x.get("marks_check")
        if mc is not None and (not isinstance(mc, dict) or not isinstance(mc.get("agrees"), bool) or not _num(mc.get("worst_m")) or not isinstance(mc.get("marks"), list)
                               or not isinstance(mc.get("rect"), list)):
            out.append(f"{w}: marks_check is the one measurement of the side against the marks (rect, marks, worst_m, agrees)")
        if "decided" in x and not isinstance(x["decided"], bool):
            out.append(f"{w}: decided is not a bool")
        if x.get("decided") and (not _text(x.get("model")) or not _text(x.get("reason")) or not _num(x.get("round")) or (mc or {}).get("agrees") is not False):
            out.append(f"{w}: a decided ground level (the reader chose it over contradicting marks) carries its model, round and reason and a marks_check that disagrees")
    return out


def check_eaves_from_elevation(ev, where: str = "roof.eaves_from_elevation") -> list:
    """``roof.eaves_from_elevation`` (writers: ``sheets.elevation_data`` and ``ingest.agent_reading.apply_elevation``; readers: ``blender.roof.elevation_eaves``
    and the vault, the audit UL592; review S13 pass 1 R5): a numeric ``value`` and a ``kind`` (a ``ROOF_SPRING_PARTS`` word or the sheets stage's own
    word), ``decided`` a bool where present (True only when the reader decided for the elevation over drawn eaves), an ``evidence`` list; the agent's entry
    (``decided_by`` agent) carries its ``decision`` id and ``inferred`` True, and ``previous`` (the value it replaced) a record."""
    if not isinstance(ev, dict):
        return [f"{where}: is {type(ev).__name__}, not a record"]
    out = []
    if not _num(ev.get("value")):
        out.append(f"{where}: value is {ev.get('value')!r}, not a number")
    if not _text(ev.get("kind")):
        out.append(f"{where}: kind is not a text")
    if "decided" in ev and not isinstance(ev["decided"], bool):
        out.append(f"{where}: decided is {ev['decided']!r}, not a bool")
    if not isinstance(ev.get("evidence", []), list):
        out.append(f"{where}: evidence is not a list")
    if ev.get("decided_by") == "agent":
        if not _text(ev.get("decision")) or ev.get("inferred") is not True:
            out.append(f"{where}: the agent's entry carries its decision id and inferred True")
        if "previous" in ev and not isinstance(ev["previous"], dict):
            out.append(f"{where}: previous is not a record")
    return out


def check_shape_gaps(rows, where: str = "shape_gaps") -> list:
    """``building.shape_gaps`` (writer ``ingest.agent_reading.apply_elevation``, reader ``reading_check.elevation.agent_gaps``; review S13 pass 1 R5): rows
    of kind ``shape_gap`` with a severity major or minor, a ``feature`` of ``ELEVATION_FEATURES``, the ``decision`` id and a ``message``."""
    out = []
    for i, r in enumerate(rows or []):
        w = f"{where}[{i}]"
        if not isinstance(r, dict) or r.get("kind") != "shape_gap" or r.get("severity") not in ("major", "minor") \
                or r.get("feature") not in ELEVATION_FEATURES or not _text(r.get("decision")) or not _text(r.get("message")):
            out.append(f"{w}: a shape gap needs kind shape_gap, a severity of major or minor, a feature of {', '.join(ELEVATION_FEATURES)}, "
                       f"a decision id and a message ({r!r:.80})")
    return out


def check_conflict_rows(rows, kind: str, where: str) -> list:
    """The conflict rows the elevation apply writes (``building.ground_conflicts``: ``ground_conflict``; ``building.roof_conflicts``: ``roof_eaves_conflict``;
    review S13 pass 1 R2, R3, R5): the ``kind``, a severity, the ``decision`` id, a ``message``, and both drawn values as numbers (``elevation_z`` and the
    marks' ``worst_m`` or the section's ``section_z``)."""
    out = []
    for i, r in enumerate(rows or []):
        w = f"{where}[{i}]"
        ok = isinstance(r, dict) and r.get("kind") == kind and r.get("severity") in ("major", "minor") and _text(r.get("decision")) \
            and _text(r.get("message")) and _num(r.get("elevation_z"))
        if ok and kind == "ground_conflict":
            ok = _num(r.get("worst_m")) and _text(r.get("facade")) and _text(r.get("elevation_id")) and r.get("default") == "keep_marks" \
                and isinstance(r.get("decided"), bool) and isinstance(r.get("mark_ids"), list) \
                and isinstance(r.get("marks"), list) and all(isinstance(m, dict) and _num(m.get("x")) and _num(m.get("y")) and _num(m.get("z")) for m in r["marks"])
        if ok and kind == "roof_eaves_conflict":
            ok = _num(r.get("section_z")) and isinstance(r.get("section_ids"), list) and r.get("default") == "keep_section"
        if not ok:
            out.append(f"{w}: a {kind} row carries its kind, severity, decision id, message, both values and the facts of its kind ({r!r:.80})")
    return out


def check_elevation_rows(rows, where: str = "draft.elevations") -> list:
    """The draft's ``elevations`` rows (writer ``reading_agent.shape.view_table``, readers: the packet, ``questions.build``; review S13 pass 1 R5): an ``id``
    and ``region`` text, ``storey_lines`` rows of an id, a ``floor`` bool and a ``z``, a ``roof`` with an id and a type, ``marks`` rows with an id and a
    value, ``roof_springs`` rows with an id and a ``z`` and ``roof_eaves_drawn`` None or a record with a numeric value and an ``ids`` list."""
    out = []
    for i, r in enumerate(rows or []):
        w = f"{where}[{i}]"
        if not isinstance(r, dict) or not _text(r.get("id")) or not _text(r.get("region")):
            out.append(f"{w}: a view row needs an id and a region")
            continue
        if not all(isinstance(s, dict) and _text(s.get("id")) and isinstance(s.get("floor"), bool) for s in r.get("storey_lines") or []):
            out.append(f"{w}: storey_lines rows need an id and a floor flag")
        if not isinstance(r.get("roof"), dict) or not _text(r["roof"].get("id")) or r["roof"].get("type") not in ELEVATION_ROOF_TYPES:
            out.append(f"{w}: roof needs an id and a type of {', '.join(ELEVATION_ROOF_TYPES)}")
        if not all(isinstance(m, dict) and _text(m.get("id")) and _num(m.get("value")) for m in r.get("marks") or []):
            out.append(f"{w}: marks rows need an id and a value")
        if not all(isinstance(m, dict) and _text(m.get("id")) and (m.get("z") is None or _num(m["z"])) for m in r.get("roof_springs") or []):
            out.append(f"{w}: roof_springs rows need an id and a z")
        gcf = r.get("ground_conflict")
        if gcf is not None and not (isinstance(gcf, dict) and _text(gcf.get("elevation_id")) and _num(gcf.get("z")) and isinstance(gcf.get("marks"), list)
                                    and isinstance(gcf.get("mark_ids"), list) and gcf.get("default") == "keep_marks"):
            out.append(f"{w}: ground_conflict is None or a record with the elevation id, z, the marks, their ids and the default keep_marks")
        e = r.get("roof_eaves_drawn")
        if e is not None and not (isinstance(e, dict) and _num(e.get("value")) and isinstance(e.get("ids"), list)):
            out.append(f"{w}: roof_eaves_drawn is None or a record with a value and an ids list")
    return out


def check_elevation_questions(qs, where: str = "questions") -> list:
    """The packet questions of the elevation kinds (``reading_agent.questions.build``; readers: the packet, the reader; review S13 pass 1 R5): a ``kind`` of
    ``ELEVATION_QUESTION_KINDS``, ``points_at`` a non-empty list of ids, an ``answer_kind``, an ``options`` list and a ``draft_answer`` record; a roof
    conflict also carries the section's and the elevation's values and ids and ``default`` keep_section."""
    out = []
    for i, q in enumerate(qs or []):
        if not isinstance(q, dict) or q.get("kind") not in ELEVATION_QUESTION_KINDS:
            continue
        w = f"{where}[{i}]"
        if not q.get("points_at") or not all(_text(x) for x in q["points_at"]) or not _text(q.get("answer_kind")) \
                or not isinstance(q.get("options"), list) or not isinstance(q.get("draft_answer"), dict):
            out.append(f"{w}: a {q.get('kind')} question needs points_at ids, an answer_kind, an options list and a draft_answer record")
        elif q["kind"] == "elevation_roof_conflict":
            da = q["draft_answer"]
            if da.get("default") != "keep_section" or not _num((da.get("section") or {}).get("z")) or not _num((da.get("elevation") or {}).get("z")) \
                    or not isinstance((da.get("section") or {}).get("ids"), list) or not _text((da.get("elevation") or {}).get("id")):
                out.append(f"{w}: a roof conflict question carries both heights, both ids and the default keep_section")
            if "roof_spring" not in q["options"]:
                out.append(f"{w}: a roof conflict question offers roof_spring")
        elif q["kind"] == "elevation_ground_conflict":
            da = q["draft_answer"]
            if da.get("default") != "keep_marks" or not _num((da.get("elevation") or {}).get("z")) or not _text((da.get("elevation") or {}).get("id")) \
                    or not isinstance(da.get("marks"), list) or not all(isinstance(m, dict) and _num(m.get("z")) for m in da["marks"]):
                out.append(f"{w}: a ground conflict question carries the elevation's height and id, the marks' heights and ids and the default keep_marks")
            if "ground_line" not in q["options"] or q["points_at"][0] != (da.get("elevation") or {}).get("id"):
                out.append(f"{w}: a ground conflict question points first at the elevation's ground line and offers ground_line")
        elif q["kind"] == "elevation_view" and "roof_spring" not in q["options"]:
            out.append(f"{w}: an elevation_view question offers roof_spring")
    return out


def check_roof_decision(roof, where: str = "roof", live: bool = False) -> list:
    """The roof's decision and vault records (round S8, review S7; consumers: ``blender.roof.derive`` (a vault's profile is the
    roof), the self-check ``reading_check.roof_findings`` (``decision``), the report): ``decision`` holds an ``order`` list of
    texts, a ``chosen`` that is one of them and a ``reason`` text; a vault holds a ``profile`` of at least 3 points ``[u, z]`` with
    ``u`` rising, ``eaves_z`` not above ``apex_z``, a ``span_axis`` x, y or null and a ``chord_m`` over 0. A roof the code made up
    (``inferred`` True, or ``type_source`` assumed with a type) carries ``inferred`` True and an ``inference`` with a rule and a
    reason: a live writer always writes this full record (pass 2, S3). The one exception is a reading stored before the round: its
    loader (``replay.corpus.load``) marks the roof ``legacy`` True, and then an inferred evidence entry with a rule and a text
    stands for the inference; a writer never writes ``legacy`` (``live``: the check at the write refuses it). Returns the
    problems (empty = holds)."""
    if roof is None:
        return []
    if not isinstance(roof, dict):
        return [f"{where}: a roof is {type(roof).__name__}, not a record"]
    out = []
    dec = roof.get("decision")
    if dec is not None:
        if not isinstance(dec, dict):
            out.append(f"{where}/decision: is {type(dec).__name__}, not a record")
        else:
            order = dec.get("order")
            if not (isinstance(order, list) and order and all(_text(x) for x in order)):
                out.append(f"{where}/decision: order {order!r} is not a list of texts")
            elif dec.get("chosen") not in order:
                out.append(f"{where}/decision: chosen {dec.get('chosen')!r} is none of the order {order}")
            if not _text(dec.get("reason")):
                out.append(f"{where}/decision: reason is {dec.get('reason')!r}, not a text")
    made_up = roof.get("inferred") is True or (roof.get("type_source") == "assumed" and roof.get("type") not in (None, "other"))
    inf = roof.get("inference")
    full = isinstance(inf, dict) and _text(inf.get("rule")) and _text(inf.get("reason"))
    if roof.get("legacy") is True:
        legacy = [e for e in roof.get("evidence") or [] if isinstance(e, dict) and e.get("method") == "inferred"
                  and _text(e.get("rule")) and (_text(e.get("text")) or _text(e.get("reason")))]
        if live and os.environ.get(REPLAY_READING_ENV) != "1":
            out.append(f"{where}: a writer never marks a roof legacy (only the loader of a stored reading does): write the full inference")
        elif made_up and not full and not legacy:
            out.append(f"{where}: a legacy roof carries an inferred evidence entry with a rule and a text")
    elif made_up:
        if roof.get("inferred") is not True:
            out.append(f"{where}: a roof of assumed type_source carries inferred True")
        if not full:
            out.append(f"{where}: an inferred roof carries an inference with a rule and a reason")
    if roof.get("type") == "vault":
        v = roof.get("vault")
        if not isinstance(v, dict):
            return out + [f"{where}: a vault roof carries a vault record"]
        prof = v.get("profile")
        if not (isinstance(prof, list) and len(prof) >= 3 and all(isinstance(p, (list, tuple)) and len(p) == 2
                                                                     and _num(p[0]) and _num(p[1]) for p in prof)):
            out.append(f"{where}/vault: profile needs at least 3 points [u, z] of numbers")
        else:
            us = [p[0] for p in prof]
            if any(b <= a for a, b in zip(us, us[1:])):
                out.append(f"{where}/vault: profile u does not rise ({us[:4]} ...)")
        if v.get("span_axis") not in ROOF_SPAN_AXES:
            out.append(f"{where}/vault: span_axis {v.get('span_axis')!r} is none of x, y, null")
        if not (_num(v.get("chord_m")) and v["chord_m"] > 0):
            out.append(f"{where}/vault: chord_m {v.get('chord_m')!r} is not above 0")
        if _num(v.get("eaves_z")) and _num(v.get("apex_z")) and v["eaves_z"] > v["apex_z"] + 1e-9:
            out.append(f"{where}/vault: eaves_z {v['eaves_z']} is above apex_z {v['apex_z']}")
        elif not (_num(v.get("eaves_z")) and _num(v.get("apex_z"))):
            out.append(f"{where}/vault: eaves_z and apex_z are numbers")
    return out


def check_roof_storey(rec, where: str = "roof_storey") -> list:
    """The ``roof_storey`` record of the storeys block (round S17; writer ``sheets.roof_storey.read``, consumers
    ``ingest.roof_storey.apply`` (builds the level of an ``inferred`` one), the self-check, the report): a status
    (inferred | from_plan | rejected | roof_space), a reason, evidence entries with a rule and a method, the printed floor mark;
    an inferred or drawn one also its floor z, rise, level id and the level under it. Returns the problems (empty = holds)."""
    from wenart.sheets import roof_storey as RSY

    return RSY.check(rec, where)


def check_roof_features(recs, where: str = "roof.roof_features") -> list:
    """The ``roof_features`` list of a roof (round S17; writer ``sheets.exterior.roof_features``, consumers the report and the
    self-check): each record has a kind (housing | dormer_group), a status (listed | built), a reason and evidence entries with
    a rule and a method; a built one a footprint. Returns the problems (empty = holds)."""
    if recs is None:
        return []
    if not isinstance(recs, list):
        return [f"{where}: is {type(recs).__name__}, not a list"]
    out = []
    for k, r in enumerate(recs):
        w = f"{where}[{k}]"
        if not isinstance(r, dict):
            out.append(f"{w}: is {type(r).__name__}, not a record")
            continue
        if r.get("kind") not in ("housing", "dormer_group"):
            out.append(f"{w}: kind {r.get('kind')!r} is none of housing, dormer_group")
        if r.get("status") not in ("listed", "built"):
            out.append(f"{w}: status {r.get('status')!r} is none of listed, built")
        if not _text(r.get("reason")):
            out.append(f"{w}: carries a reason")
        ev = r.get("evidence")
        if not (isinstance(ev, list) and ev and all(isinstance(e, dict) and _text(e.get("rule")) and _text(e.get("method")) for e in ev)):
            out.append(f"{w}: evidence is a list of entries with a rule and a method")
        if r.get("status") == "built" and not (isinstance(r.get("footprint"), list) and len(r["footprint"]) >= 3):
            out.append(f"{w}: a built feature carries its footprint (3 points or more)")
    return out


def check_completions(building) -> list:
    """The ``completions`` list of a building (absent = none made) and the completed slabs (``extra_outlines``: rings of
    points; ``completed``: the rule's records)."""
    if not isinstance(building, dict):
        return []
    out = []
    rows = building.get("completions")
    if rows is not None and not isinstance(rows, list):
        return [f"completions: is {type(rows).__name__}, not a list"]
    seen = set()
    for i, rec in enumerate(rows or []):
        out += check_completion(rec, f"completions/{i}")
        rid = rec.get("id") if isinstance(rec, dict) else None
        if rid in seen:
            out.append(f"completions/{i}: id {rid!r} is used twice")
        seen.add(rid)
    for s in building.get("slabs") or []:
        if not isinstance(s, dict):
            continue
        for k, ring in enumerate(s.get("extra_outlines") or []):
            if not (isinstance(ring, (list, tuple)) and len(ring) >= 3
                    and all(isinstance(q, (list, tuple)) and len(q) >= 2 and _num(q[0]) and _num(q[1]) for q in ring)):
                out.append(f"slab {_id(s)}: extra_outlines/{k} is not a ring of at least 3 points")
        if s.get("completed") is not None and not (isinstance(s["completed"], list)
                                                   and all(isinstance(c, dict) and _text(c.get("reason"))
                                                           for c in s["completed"])):
            out.append(f"slab {_id(s)}: completed is not a list of records with a reason")
    return out


# ----------------------------------------------------------------------------------------------- reading agent (R1)
def check_proposals(doc) -> list:
    """The proposals file of the reasoning reader (round R1, ``wenart.reading_agent.schemas``). Producer: a Claude Code session
    (outside the pipeline); consumers: ``reading_agent verify`` (every proposal measured), ``apply`` and the gate. The file is
    closed: an unknown kind or key, a missing field, a number in an answer or a coordinate anywhere is a problem (the whole file is
    refused). The rules live in ``schemas.problems``; this is the contract entry the stages call."""
    from wenart.reading_agent import schemas as SC

    return SC.problems(doc)


AGENT_VERDICTS = ("accepted_from_documents", "accepted_inferred", "rejected")
AGENT_LABELS = {"accepted_from_documents": "from_documents", "accepted_inferred": "inferred", "rejected": None}


VERDICT_ROUTES = ("completion",)       # round R8 review (P2-3): a rejected finding verdict may name the stage the finding is left to


def check_verdicts(doc) -> list:
    """``verdicts.json`` of ``reading_agent verify`` (round R1). Consumers: ``apply`` (the accepted ones, by ``effect``), the next
    round's ``feedback.md`` and the gate. Every verdict names its kind, its measurement (``message``) and its checks; an accepted
    one carries the label the project rule demands (``from_documents`` or ``inferred``) and an ``effect`` with its ``op``; a
    rejected one carries none (a rejected proposal changes nothing). A whole file refused by the format has ``rejected_whole``."""
    if not isinstance(doc, dict):
        return ["verdicts: not a record"]
    out = []
    if not _text(doc.get("project")):
        out.append("verdicts: project is missing")
    if not isinstance(doc.get("round"), int) or isinstance(doc.get("round"), bool) or doc["round"] < 1:
        out.append(f"verdicts: round is {doc.get('round')!r}, not an integer from 1")
    if not isinstance(doc.get("rejected_whole"), list):
        out.append("verdicts: rejected_whole is not a list")
    bu = doc.get("baseline_unavailable")
    if bu is not None:          # review pass 1 of round R6 (finding 3): the baseline of the anchors could not be made, with the two commits
        if not (isinstance(bu, dict) and _text(bu.get("why")) and "packet_commit" in bu and "code_commit" in bu
                and isinstance(bu.get("anchors_kept_not_measured_again"), list)):
            out.append("verdicts: baseline_unavailable lacks why, packet_commit, code_commit or anchors_kept_not_measured_again")
    cm = doc.get("commit_mismatch_allowed")
    if cm is not None and not (isinstance(cm, dict) and "packet_commit" in cm and "code_commit" in cm):
        out.append("verdicts: commit_mismatch_allowed lacks packet_commit or code_commit")
    rows = doc.get("verdicts")
    if not isinstance(rows, list):
        return out + ["verdicts: verdicts is not a list"]
    if doc.get("rejected_whole") and rows:
        out.append("verdicts: a file rejected whole holds no verdict")
    seen = set()
    for i, v in enumerate(rows):
        where = f"verdicts/{i} {_id(v)}"
        if not isinstance(v, dict):
            out.append(f"{where}: not a record")
            continue
        if not _text(v.get("id")) or v["id"] in seen:
            out.append(f"{where}: id is missing or used twice")
        seen.add(v.get("id"))
        if v.get("verdict") not in AGENT_VERDICTS:
            out.append(f"{where}: verdict {v.get('verdict')!r} is none of {', '.join(AGENT_VERDICTS)}")
            continue
        if v.get("label") != AGENT_LABELS[v["verdict"]]:
            out.append(f"{where}: label {v.get('label')!r} does not belong to {v['verdict']}")
        if not _text(v.get("message")):
            out.append(f"{where}: message (the measurement) is missing")
        if not isinstance(v.get("checks"), list) or not all(isinstance(c, dict) and _text(c.get("name")) and isinstance(c.get("ok"), bool)
                                                           for c in v["checks"]):
            out.append(f"{where}: checks is not a list of {{name, ok}}")
        if v["verdict"] == "rejected":
            if v.get("effect") is not None:
                out.append(f"{where}: a rejected proposal carries no effect")
            rt = (v.get("rejected_effect") or {}).get("route") if isinstance(v.get("rejected_effect"), dict) else None
            if rt is not None and rt not in VERDICT_ROUTES:          # round R8 review (P2-3): where a rejected finding verdict sends the finding
                out.append(f"{where}: route {rt!r} is none of {', '.join(VERDICT_ROUTES)}")
            if isinstance(v.get("checks"), list) and v["checks"] and all(c.get("ok") for c in v["checks"] if isinstance(c, dict)):
                out.append(f"{where}: rejected, and every check passed")
        else:
            if not (isinstance(v.get("effect"), dict) and _text(v["effect"].get("op"))):
                out.append(f"{where}: an accepted proposal carries an effect with its op")
            if not isinstance(v.get("changes_draft"), bool):
                out.append(f"{where}: changes_draft is not a boolean")
    return out


def check_gate(doc) -> list:
    """``gate.json`` of ``reading_agent gate`` (round R1, item 7). Consumers: the round's report and the coordinator's review of a reading
    round. A project that holds or falls carries its decisions, its loop, its self-check and its truth numbers; one not measured says why."""
    if not isinstance(doc, dict):
        return ["gate: not a record"]
    out = []
    rows = doc.get("projects")
    if not isinstance(rows, list):
        return ["gate: projects is not a list"]
    for i, r in enumerate(rows):
        where = f"gate/{i} {r.get('project') if isinstance(r, dict) else ''}"
        if not isinstance(r, dict) or not _text(r.get("project")):
            out.append(f"{where}: project is missing")
            continue
        if r.get("holds") is None:
            if not (isinstance(r.get("why"), list) and r["why"]):
                out.append(f"{where}: not measured and no reason")
            continue
        for k in ("decisions", "self_check", "loop", "truth"):
            if not isinstance(r.get(k), dict):
                out.append(f"{where}: {k} is missing")
        if r.get("holds") is False and not r.get("why"):
            out.append(f"{where}: falls and says no reason")
        pc = r.get("published")                       # round R4 (cause 8): what ``publish`` demands of a gate that holds
        if not (isinstance(pc, dict) and isinstance(pc.get("evaluated"), bool)):
            out.append(f"{where}: published (the comparison with the state the published file gives) is missing")
        elif pc["evaluated"] and pc.get("published") is not None and not isinstance(pc.get("self_check"), dict):
            out.append(f"{where}: published has no self_check numbers")
        out += check_gate_fresh(r.get("fresh"), where)
    for k, want in (("falls", False), ("holds", True)):
        listed = set(doc.get(k) or [])
        have = {r["project"] for r in rows if isinstance(r, dict) and r.get("holds") is want}
        if listed != have:
            out.append(f"gate: {k} lists {sorted(listed)}, the rows say {sorted(have)}")
    return out


def check_gate_fresh(fr, where: str) -> list:
    """The ``fresh`` record of a gate row (round R6, ``gate.fresh_compare``): the reading the pod's own path gives the file against ``apply``'s re-run.
    ``publish`` reads ``evaluated``, ``critical_fresh``, ``critical_applied`` and ``new_critical``; a record without them would make it refuse (or,
    worse, accept) for a reason nobody can see."""
    if not (isinstance(fr, dict) and isinstance(fr.get("evaluated"), bool)):
        return [f"{where}: fresh (the reading of the pod's own path) is missing or has no true or false evaluated"]
    if not fr["evaluated"]:
        return [] if _text(fr.get("note")) else [f"{where}: fresh is not evaluated and says no reason (note)"]
    out = []
    for k in ("critical_fresh", "critical_applied"):
        if not (isinstance(fr.get(k), int) and not isinstance(fr.get(k), bool) and fr[k] >= 0):
            out.append(f"{where}: fresh.{k} is {fr.get(k)!r}, not a count")
    if not isinstance(fr.get("new_critical"), list):
        out.append(f"{where}: fresh.new_critical is not a list")
    if not isinstance(fr.get("worse"), list):
        out.append(f"{where}: fresh.worse is not a list")
    return out


def check_pin_registration(reg, where: str) -> list:
    """The registration of a region the reasoning reader's pin placed (round R8 review, finding 10; written by ``sheets.register.pin_level``, read by
    ``reading_check.pinned_levels``): a mirrored pin carries ``net_reflection`` (``x``, ``y`` or None: the reflection of the DRAWING that the pin
    made, the page record's ``mirrored``) and ``pre_pin_rotation_deg`` (the turn the storey was registered with before the pin: a number or None)."""
    if not isinstance(reg, dict):
        return [f"{where}: the registration is not a record"]
    out = []
    if reg.get("mirrored"):
        if "net_reflection" not in reg or reg["net_reflection"] not in ("x", "y", None):
            out.append(f"{where}: a mirrored pin has net_reflection {reg.get('net_reflection')!r}, none of x, y or None")
        if "pre_pin_rotation_deg" not in reg or not (reg["pre_pin_rotation_deg"] is None or _num(reg["pre_pin_rotation_deg"])):
            out.append(f"{where}: a mirrored pin has pre_pin_rotation_deg {reg.get('pre_pin_rotation_deg')!r}, not a number or None")
    return out


def check_page_records(building) -> list:
    """The page records of ``documents[].pages[]`` that a reader lays the source drawing under (round R6, review pass 1): ``mirrored`` is ``x``, ``y`` or
    absent, and a mirrored page keeps the transform of the page AS THE INGEST READ IT (``page_mirror.as_built``: no reflection in it)."""
    out = []
    for d, doc in enumerate(building.get("documents") or []):
        for i, pg in enumerate(doc.get("pages") or []):
            if not isinstance(pg, dict) or pg.get("mirrored") in (None,):
                continue
            where = f"documents/{d}/pages/{i} {_id(pg)}"
            if pg["mirrored"] not in ("x", "y"):
                out.append(f"{where}: mirrored is {pg['mirrored']!r}, not x or y")
                continue
            tf = pg.get("transform_to_building")
            if not (isinstance(tf, (list, tuple)) and len(tf) == 6 and all(_num(v) for v in tf)):
                out.append(f"{where}: a mirrored page has no transform_to_building of six numbers")
            elif tf[0] * tf[4] - tf[1] * tf[3] <= 0:
                out.append(f"{where}: a mirrored page's transform_to_building reflects again (determinant {tf[0] * tf[4] - tf[1] * tf[3]:.3g}): it maps the mirrored page")
    return out


ACCEPTED_OPS = ("region_class", "storey", "repeat_of", "stacking_anchor", "line_role", "opening_type", "stair_route",
                "completion", "storey_from_section", "finding_verdict", "room_add", "opening_add", "opening_merge", "tag_binding", "keep",
                "outdoor_outline", "region_block", "outdoor_kind")


def check_accepted(doc) -> list:
    """``results/reading_agent/<project>/accepted.json`` (round R1, item 5, ``wenart.reading_agent.apply``): the proposals code
    accepted, with the effect each one asks of the pipeline. Producer: ``reading_agent apply``; consumers: ``wenart.ingest.
    agent_reading`` (the sheets stage and the ingest's end), ``wenart.sheets.storeys`` (the agent rung), replay and preflight, the
    gate. Every decision is ``decided_by: agent`` with the model, the round and the reason; its label is ``from_documents`` or
    ``inferred`` (a rejected proposal never reaches this file)."""
    if not isinstance(doc, dict):
        return ["accepted: not a record"]
    out = []
    if not _text(doc.get("project")):
        out.append("accepted: project is missing")
    if not isinstance(doc.get("round"), int) or isinstance(doc.get("round"), bool) or doc["round"] < 1:
        out.append(f"accepted: round is {doc.get('round')!r}, not an integer from 1")
    if not _text(doc.get("model")):
        out.append("accepted: model is missing")
    rows = doc.get("decisions")
    if not isinstance(rows, list):
        return out + ["accepted: decisions is not a list"]
    seen = set()
    for i, d in enumerate(rows):
        where = f"accepted/{i} {_id(d)}"
        if not isinstance(d, dict):
            out.append(f"{where}: not a record")
            continue
        if not _text(d.get("id")) or d["id"] in seen:
            out.append(f"{where}: id is missing or used twice")
        seen.add(d.get("id"))
        if d.get("decided_by") != "agent":
            out.append(f"{where}: decided_by is {d.get('decided_by')!r}, not 'agent'")
        if d.get("label") not in ("from_documents", "inferred"):
            out.append(f"{where}: label {d.get('label')!r} is neither from_documents nor inferred")
        for k in ("model", "reason", "message"):
            if not _text(d.get(k)):
                out.append(f"{where}: {k} is missing")
        if not isinstance(d.get("round"), int) or isinstance(d.get("round"), bool):
            out.append(f"{where}: round is not an integer")
        inh = d.get("inherited")                      # round R4 (cause 8): a decision of the published file that still fits
        if inh is not None and not (isinstance(inh, dict) and isinstance(inh.get("round"), int) and _text(inh.get("from"))):
            out.append(f"{where}: inherited is not {{round, from}}")
        e = d.get("effect")
        if not (isinstance(e, dict) and e.get("op") in ACCEPTED_OPS):
            out.append(f"{where}: effect.op is none of {', '.join(ACCEPTED_OPS)}")
            continue
        pt = e.get("pointed")                         # review pass 2, C8-1: what each thing pointed at was; a later round finds it again by this
        if pt is not None and not (isinstance(pt, dict) and all(isinstance(v, dict) and _text(v.get("kind")) for v in pt.values())):
            out.append(f"{where}: effect.pointed is not {{id: {{kind, level, file, at, at_m, extent_m}}}}")
        if isinstance(pt, dict) and any("made_by" in v and not _text(v["made_by"]) for v in pt.values() if isinstance(v, dict)):
            out.append(f"{where}: effect.pointed.made_by is not text (the key of the decision that made the thing, agent_build.maker_key)")
        if e.get("target_made_by") is not None and not _text(e.get("target_made_by")):
            out.append(f"{where}: effect.target_made_by is not text (the key of the decision that made the wall this one stands on)")
        ax = e.get("target_axis")
        if ax is not None and not (isinstance(ax, dict) and all(isinstance(ax.get(k), (list, tuple)) and len(ax[k]) == 2 for k in ("start", "end"))
                                   and isinstance(ax.get("thickness"), (int, float))):
            out.append(f"{where}: effect.target_axis is not {{start: [x, y], end: [x, y], thickness}} (the axis of the wall this one stands on, agent_build.target_wall_id)")
        al = e.get("alias_of")
        if al is not None and not (isinstance(al, list) and all(_text(x) and re.match(r"^i\d+_\S+$", x) for x in al)):
            out.append(f"{where}: effect.alias_of is not a list of decision keys i<round>_<id> (the standing decisions this one answers again, agent_build.made_fields)")
        need = {"region_class": ("region", "class"), "storey": ("region", "level_name"), "repeat_of": ("region", "of"),
                "opening_type": ("target", "type"), "stair_route": ("stair", "climbs_toward"), "completion": ("target", "completion"),
                "storey_from_section": ("section_region", "level_name", "repeat_plan"), "line_role": ("target", "role"),
                "finding_verdict": ("finding", "verdict", "because", "evidence"), "room_add": ("target", "level", "label", "size", "at"),
                "opening_add": ("target", "level", "type", "place"),
                "opening_merge": ("target", "targets", "level", "type", "width"),
                "tag_binding": ("level", "tag", "entity", "text", "binds"),
                "stacking_anchor": ("levels",), "keep": (),
                "outdoor_outline": ("space", "candidate", "polygon", "area_m2", "stated_m2"),
                "region_block": ("region", "block"), "outdoor_kind": ("space", "kind")}[e["op"]]
        out += [f"{where}: effect.{k} is missing" for k in need if e.get(k) in (None, "")]
        if e["op"] == "stacking_anchor":
            out += check_anchor_effect(e, where)
        if e["op"] == "line_role" and e.get("draft_role") == "wall" and e.get("was") == "wall":
            out.append(f"{where}: effect.draft_role is wall and effect.was is wall: a role label with no built wall says was: notation (``agent_build`` "
                       f"would confirm it and build nothing)")
        if e["op"] == "line_role" and e.get("glazed_wall"):
            out += check_glazed_effect(e, where)
        if e["op"] == "line_role" and (e.get("role") == "wall_extension" or e.get("extend") is not None):      # a plain wall that verify turned into an extension too
            out += check_extension_effect(e, where)
        if e["op"] == "line_role" and e.get("frame") is not None:
            out += check_frame_effect(e["frame"], where)
        if e["op"] == "line_role" and e.get("frame_unpaired") is not None:
            if e.get("frame_unpaired") is not True or e.get("frame") is None or e.get("resolved_to"):
                out.append(f"{where}: effect.frame_unpaired is {e.get('frame_unpaired')!r}: it is true only with effect.frame and no resolved_to "
                           f"(a wall built on a frame line with no wall pair beside it)")
        if e["op"] == "opening_add" and e.get("openings") is not None:
            out += check_glazed_effect(e, where)
            if not _text(e.get("wall")):
                out.append(f"{where}: effect.wall is missing (the built wall that hosts the door or window line)")
            out += check_made_host(e, where, "the wall that hosts the door or window line")
        if e["op"] == "room_add" and e.get("face") is not None:
            out += check_face_effect(e["face"], where)
        if e["op"] == "room_add" and e.get("strip") is not None:
            out += check_strip_effect(e["strip"], where)
            if not e.get("polygon"):
                out.append(f"{where}: effect.polygon is missing (the apply finds a strip of the facade by the outline the verdict closed)")
        if e["op"] == "finding_verdict":
            out += check_finding_effect(e, where)
        if e["op"] == "completion" and e.get("completion") == "none" and (set(STAIR_VETO_KINDS) & set(e.get("veto_kinds") or [])):
            out += check_veto_effect(e, where)
        if e["op"] == "stair_route" and e.get("top_of") and not (isinstance(e.get("top_of_measured"), dict) and e["top_of_measured"].get("stair")):
            out.append(f"{where}: effect.top_of_measured is missing (the lower stair's place the apply finds it by)")
        if e["op"] == "stair_route" and e.get("elevation_from_note") is not None:
            m = e["elevation_from_note"]
            if not (isinstance(m, dict) and isinstance(m.get("note_rise_m"), (int, float)) and m.get("text")
                    and (m.get("level") is None or (m.get("level") in (e.get("from"), e.get("to")) and all(isinstance(m.get(k), (int, float)) for k in ("was", "now"))))):
                out.append(f"{where}: effect.elevation_from_note needs note_rise_m and text, and, when a level moves, the level (the stair's from or to), was and now")
    return out


def _is_line(v) -> bool:
    return isinstance(v, (list, tuple)) and len(v) == 2 and all(
        isinstance(q, (list, tuple)) and len(q) >= 2 and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in q[:2]) for q in v)


OUTER_LINE_CHECKS = ("confirmed", "differs", "no_written_area")


def check_outer_line(rec, where: str) -> list:
    """The ``outer_line`` record of an outdoor region closed by the drawn outer line of the slab (round S3, 13 Dec 2026;
    ``levels.outdoor._close_outer`` writes it into the reading's ``outline_inferred`` of a site area, ``levels.outdoor.outdoor_spaces``
    copies it into the space's ``outline`` record, the reports and the model review read it): ``edge_ids`` (the ids of the drawn strokes
    that close it, at least one), ``facade_m`` (how far its ring runs along the facade, above 0), ``area_check`` (``confirmed`` within the
    tolerance of the written area, ``differs`` beyond it but within the wide one, ``no_written_area``), ``gap_m`` (the widest bridged gap,
    0 or more), ``crop_box_m`` (the plan crop that shows it: ``[x0, y0, x1, y1]``, page metres, x1 > x0 and y1 > y0), ``inferred`` true
    and a ``reason`` text; ``stated_m2`` and ``off`` are numbers when ``area_check`` is not ``no_written_area``; ``area_m2`` (the drawn
    area, above 0) when present (a ``differs`` region's conflict reads it)."""
    if not isinstance(rec, dict):
        return [f"{where}: is not a record"]
    out = []
    ids = rec.get("edge_ids")
    if not (isinstance(ids, list) and ids and all(isinstance(x, str) and x for x in ids)):
        out.append(f"{where}: edge_ids is {ids!r}, not a list of the drawn strokes' ids (at least one)")
    fm = rec.get("facade_m")
    if not (_num(fm) and fm > 0):
        out.append(f"{where}: facade_m is {fm!r}, not a length above 0 along the facade")
    chk = rec.get("area_check")
    if chk not in OUTER_LINE_CHECKS:
        out.append(f"{where}: area_check is {chk!r}, not one of {OUTER_LINE_CHECKS}")
    elif chk != "no_written_area" and not (_num(rec.get("stated_m2")) and _num(rec.get("off"))):
        out.append(f"{where}: area_check {chk} needs stated_m2 and off as numbers")
    gap = rec.get("gap_m")
    if not (_num(gap) and gap >= 0):
        out.append(f"{where}: gap_m is {gap!r}, not a length of 0 or more")
    if "area_m2" in rec and not (_num(rec["area_m2"]) and rec["area_m2"] > 0):     # written from the review fix on; a stored older record has none
        out.append(f"{where}: area_m2 is {rec['area_m2']!r}, not the drawn area above 0")
    box = rec.get("crop_box_m")
    if not (isinstance(box, (list, tuple)) and len(box) == 4 and all(_num(v) for v in box) and box[2] > box[0] and box[3] > box[1]):
        out.append(f"{where}: crop_box_m is {box!r}, not [x0, y0, x1, y1] with x1 > x0 and y1 > y0")
    if rec.get("inferred") is not True:
        out.append(f"{where}: inferred is {rec.get('inferred')!r}, not true (the region is the reading's, never a drawn face)")
    if not _text(rec.get("reason")):
        out.append(f"{where}: reason is empty (what closed it and how its area stands to the written one)")
    return out


DRAWN_RECTANGLE_CHECKS = ("confirmed", "differs", "no_written_area")


def check_outline_candidates(cands, where: str = "outline_candidates") -> list:
    """``outline_candidates`` of a site area and of an outdoor space (round S15 review R4; written by ``levels.outdoor.read_outline`` /
    ``drawn_candidates``, shifted by ``ingest.generic.core._shift_site``, copied by ``outdoor_spaces``; read by the reading agent's question
    (``questions``), ``verify.v_outdoor_outline`` and ``ingest.agent_outdoor.apply``): a list of at most a few records, each with a ``candidate_id``
    ``oc_<n>`` (once each), a ``polygon`` ring of at least three points, an ``area_m2`` above 0, a ``layers`` list, ``stated_m2`` and ``off`` numbers
    and the nested ``drawn_rectangle`` record (``check_drawn_rectangle``)."""
    if cands is None:
        return []
    if not isinstance(cands, list):
        return [f"{where}: is {type(cands).__name__}, not a list"]
    out, seen = [], set()
    for i, c in enumerate(cands):
        w = f"{where}[{i}]"
        if not isinstance(c, dict):
            out.append(f"{w}: is not a record")
            continue
        cid = c.get("candidate_id")
        if not (isinstance(cid, str) and re.fullmatch(r"oc_\d+", cid)) or cid in seen:
            out.append(f"{w}: candidate_id is {cid!r}, not a unique oc_<n>")
        seen.add(cid)
        poly = c.get("polygon")
        if not (isinstance(poly, list) and len(poly) >= 3 and all(isinstance(p, (list, tuple)) and len(p) == 2 and _num(p[0]) and _num(p[1]) for p in poly)):
            out.append(f"{w}: polygon is not a ring of at least three points")
        if not (_num(c.get("area_m2")) and c["area_m2"] > 0):
            out.append(f"{w}: area_m2 is {c.get('area_m2')!r}, not above 0")
        if not (_num(c.get("stated_m2")) and _num(c.get("off"))):
            out.append(f"{w}: stated_m2 and off are not numbers (a candidate exists only against a printed area)")
        if not isinstance(c.get("layers"), list):
            out.append(f"{w}: layers is not a list")
        out += check_drawn_rectangle(c.get("drawn_rectangle"), f"{w}.drawn_rectangle")
    return out


def check_drawn_rectangle(rec, where: str) -> list:
    """The ``drawn_rectangle`` record of an outdoor region read as the rectangle the drawing draws round its label (round S15, 17 Dec 2026;
    ``levels.outdoor.drawn_rectangle`` writes it into the reading's ``outline_inferred`` of a site area, ``levels.outdoor.outdoor_spaces``
    copies it into the space's ``outline`` record, the reports and the reading agent's question read it): ``edge_ids`` (the ids of the drawn
    strokes on its sides, at least one), ``sides`` (four numbers from 0 to 1: how much of each side is drawn), ``sides_drawn`` (3 or 4: a side is drawn when strokes cover enough of it or reach both its ends; 3 only for a candidate, never built) and ``open_sides`` (the indices of the sides not drawn), ``area_check`` (``confirmed``
    within ``outdoor_area_tol`` of the printed area, ``differs`` for a candidate further off, or ``no_written_area``), ``stated_m2`` and ``off`` numbers when confirmed, ``area_m2``
    above 0, ``facade_m`` (0 or more), ``crop_box_m`` (``[x0, y0, x1, y1]``, x1 > x0 and y1 > y0), ``inferred`` true and a ``reason``."""
    if not isinstance(rec, dict):
        return [f"{where}: is not a record"]
    out = []
    ids = rec.get("edge_ids")
    if not (isinstance(ids, list) and ids and all(isinstance(x, str) and x for x in ids)):
        out.append(f"{where}: edge_ids is {ids!r}, not a list of the drawn strokes' ids (at least one)")
    sides = rec.get("sides")
    if not (isinstance(sides, list) and len(sides) == 4 and all(_num(v) and 0 <= v <= 1 for v in sides)):
        out.append(f"{where}: sides is {sides!r}, not four shares from 0 to 1")
    sd = rec.get("sides_drawn")
    if not (isinstance(sd, int) and not isinstance(sd, bool) and 3 <= sd <= 4):
        out.append(f"{where}: sides_drawn is {sd!r}, not 3 or 4")
    os_ = rec.get("open_sides")
    if not (isinstance(os_, list) and len(os_) == 4 - (sd if isinstance(sd, int) else 4) and all(isinstance(k, int) and 0 <= k < 4 for k in os_)):
        out.append(f"{where}: open_sides is {os_!r}, not the indices of the sides that are not drawn")
    chk = rec.get("area_check")
    if chk not in DRAWN_RECTANGLE_CHECKS:
        out.append(f"{where}: area_check is {chk!r}, not one of {DRAWN_RECTANGLE_CHECKS}")
    elif chk in ("confirmed", "differs") and not (_num(rec.get("stated_m2")) and _num(rec.get("off"))):
        out.append(f"{where}: area_check {chk} needs stated_m2 and off as numbers")
    if not (_num(rec.get("area_m2")) and rec["area_m2"] > 0):
        out.append(f"{where}: area_m2 is {rec.get('area_m2')!r}, not the drawn area above 0")
    fm = rec.get("facade_m")
    if not (_num(fm) and fm >= 0):
        out.append(f"{where}: facade_m is {fm!r}, not a length of 0 or more")
    box = rec.get("crop_box_m")
    if not (isinstance(box, (list, tuple)) and len(box) == 4 and all(_num(v) for v in box) and box[2] > box[0] and box[3] > box[1]):
        out.append(f"{where}: crop_box_m is {box!r}, not [x0, y0, x1, y1] with x1 > x0 and y1 > y0")
    if rec.get("inferred") is not True:
        out.append(f"{where}: inferred is {rec.get('inferred')!r}, not true (the region is the reading's, never a drawn face)")
    if not _text(rec.get("reason")):
        out.append(f"{where}: reason is empty (which strokes draw it and how its area stands to the printed one)")
    return out


def check_strip_effect(strip, where: str) -> list:
    """The ``strip`` record of a ``room_add`` effect (round R7, cause 3: an open strip of the facade closed by drawn lines; ``verify.v_room_add_box``
    writes it from ``agent_build.strip_face``'s ``info``, ``agent_build.add_room`` writes it into the room's evidence): ``strokes`` (the ids of the
    drawn lines that close it, at least one), ``layers`` (their layers), ``facade_m`` (how far its ring runs along the facade wall, above 0),
    ``bridges`` (a count)."""
    if not isinstance(strip, dict):
        return [f"{where}: effect.strip is not a record"]
    out = []
    st = strip.get("strokes")
    if not (isinstance(st, list) and st and all(isinstance(x, str) and x for x in st)):
        out.append(f"{where}: effect.strip.strokes is {st!r}, not a list of the drawn lines' ids (at least one)")
    ly = strip.get("layers")
    if not (isinstance(ly, list) and all(isinstance(x, str) for x in ly)):
        out.append(f"{where}: effect.strip.layers is {ly!r}, not a list of layer names")
    fm = strip.get("facade_m")
    if not (isinstance(fm, (int, float)) and not isinstance(fm, bool) and fm > 0):
        out.append(f"{where}: effect.strip.facade_m is {fm!r}, not a length above 0 along the facade")
    br = strip.get("bridges")
    if not (isinstance(br, int) and not isinstance(br, bool) and br >= 0):
        out.append(f"{where}: effect.strip.bridges is {br!r}, not a count")
    return out


def check_face_effect(face, where: str) -> list:
    """The ``face`` record of a ``room_add`` effect (round R7, cause 1: what the face closer did to the lines; ``verify.v_room_add`` writes it
    from ``agent_build.room_face``'s ``info``, ``agent_build.add_room`` reads ``snap_m`` and writes the duplicates into the room's evidence):
    ``{"snap_m": the tolerance the verdict was measured with, "hair_bridges": n, "duplicates": [{"line": kept line, "duplicates": [line, ...]}],
    "jog_bridges": [{"end": [x, y], "to_line": line, "length_m": m}]}`` (the jog bridges that close the face, review pass 2).
    A malformed record is refused here, not left to change what the apply measures."""
    if not isinstance(face, dict):
        return [f"{where}: effect.face is not a record"]
    out = []
    sm = face.get("snap_m")
    if isinstance(sm, bool) or not isinstance(sm, (int, float)) or not 0 < sm <= 0.05:
        out.append(f"{where}: effect.face.snap_m is {sm!r}, not a tolerance in metres (0 to 0.05)")
    hb = face.get("hair_bridges")
    if hb is not None and (isinstance(hb, bool) or not isinstance(hb, int) or hb < 0):
        out.append(f"{where}: effect.face.hair_bridges is {hb!r}, not a count")
    jb = face.get("jog_bridges")
    if jb is not None:
        if not isinstance(jb, list):
            out.append(f"{where}: effect.face.jog_bridges is not a list")
        else:
            for k, j in enumerate(jb):
                if not (isinstance(j, dict) and isinstance(j.get("end"), list) and len(j["end"]) == 2 and _is_line(j.get("to_line"))
                        and isinstance(j.get("length_m"), (int, float)) and not isinstance(j.get("length_m"), bool) and j["length_m"] > 0):
                    out.append(f"{where}: effect.face.jog_bridges/{k} is not {{end: [x, y], to_line: line, length_m > 0}} (the free end, the line it was bridged to, the length)")
    rows = face.get("duplicates")
    if not isinstance(rows, list):
        return out + [f"{where}: effect.face.duplicates is not a list"]
    for k, d in enumerate(rows):
        if not (isinstance(d, dict) and _is_line(d.get("line")) and isinstance(d.get("duplicates"), list) and d["duplicates"]
                and all(_is_line(x) for x in d["duplicates"])):
            out.append(f"{where}: effect.face.duplicates/{k} is not {{line, duplicates: [line, ...]}} (the kept line and the lines drawn on it again)")
    return out


def check_frame_effect(frame, where: str) -> list:
    """The ``frame`` record of a ``line_role`` effect (round R7, cause 2: the line the reader pointed at is a door or window frame, the wall is the
    wall-layer pair beside it; ``verify.v_line_role`` writes it, ``agent_build._set_line_role`` writes it into the wall's evidence):
    ``{"ref", "entity", "layer", "role", "line"}`` (``role``: door or window)."""
    if not isinstance(frame, dict):
        return [f"{where}: effect.frame is not a record"]
    out = []
    if not _text(frame.get("layer")):
        out.append(f"{where}: effect.frame.layer is missing (the frame's own layer)")
    if frame.get("role") not in ("door", "window"):
        out.append(f"{where}: effect.frame.role is {frame.get('role')!r}, not door or window")
    if not _is_line(frame.get("line")):
        out.append(f"{where}: effect.frame.line is {frame.get('line')!r}, not [[x, y], [x, y]] (the frame line kept as evidence)")
    return out


def check_extension_effect(e: dict, where: str) -> list:
    """The effect of a ``line_role`` ``wall_extension`` (round R7, cause 1c): the wall that is extended, by how much at each end, and the drawn line it
    is extended to (``verify.v_wall_extension`` writes them, ``agent_build._extend_by_decision`` reads them). A malformed record is refused here."""
    out = []
    if not _text(e.get("wall")):
        out.append(f"{where}: effect.wall is missing (the built wall that stops short of the line)")
    ex = e.get("extend")
    if not (isinstance(ex, dict) and all(isinstance(ex.get(k), (int, float)) and not isinstance(ex.get(k), bool) and ex[k] >= 0 for k in ("start_m", "end_m"))
            and (ex["start_m"] > 0 or ex["end_m"] > 0)):
        out.append(f"{where}: effect.extend is {ex!r}, not {{start_m, end_m}} (metres, at least one above 0)")
    if not _is_line(e.get("line")):
        out.append(f"{where}: effect.line is {e.get('line')!r}, not [[x, y], [x, y]] (the drawn line the wall is extended to)")
    out += check_made_host(e, where, "the wall that is extended")
    return out


def check_made_host(e: dict, where: str, what: str) -> list:
    """A decision that acts on a wall another decision made (round R7 x R10, merge: an extension, a tag opening) names the wall by its maker
    (``effect.target_made_by``) and records its axis (``effect.target_axis``): ``agent_build.host_wall_id`` finds the wall by the maker, else at the axis
    (the S7 rule). A maker without an axis, or an axis without a maker, is refused here."""
    out = []
    if e.get("target_made_by") and not isinstance(e.get("target_axis"), dict):
        out.append(f"{where}: effect.target_made_by names the maker of {what} but effect.target_axis is missing (the place the wall is found at when its maker built nothing here)")
    if e.get("target_axis") is not None and not e.get("target_made_by"):
        out.append(f"{where}: effect.target_axis is set without effect.target_made_by ({what} is a drawn wall: its id is the drawing's)")
    return out


def check_glazed_effect(e: dict, where: str) -> list:
    """The effect of a ``line_role`` ``glazed_wall`` (round R4, cause 4, review fix S7): the openings the wall is cut with, one per drawn size tag
    (``verify.glazed_openings`` writes them, ``agent_build.cut_glazed_openings`` reads them). Producer: ``reading_agent verify``; consumer: the
    ingest's end (``agent_reading.apply_building``). A malformed entry is refused here, not left to fail in the build."""
    rows = e.get("openings")
    if not isinstance(rows, list) or not rows:
        return [f"{where}: effect.openings is missing or empty (a glazed wall is cut with one opening per drawn size tag)"]
    out = []
    for k, o in enumerate(rows):
        if not isinstance(o, dict):
            out.append(f"{where}: effect.openings/{k} is not a record")
            continue
        if o.get("type") not in ("door", "window"):
            out.append(f"{where}: effect.openings/{k}.type is {o.get('type')!r}, not door or window")
        for key in ("width", "height", "sill"):
            v = o.get(key)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 or (key != "sill" and v <= 0):
                out.append(f"{where}: effect.openings/{k}.{key} is {v!r}, not a size")
        pl = o.get("place")
        if not (isinstance(pl, (list, tuple)) and len(pl) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in pl)):
            out.append(f"{where}: effect.openings/{k}.place is {pl!r}, not [x, y]")
        if "fills_line" in o and o["fills_line"] is not True:
            out.append(f"{where}: effect.openings/{k}.fills_line is {o['fills_line']!r}, not true (a tag as wide as its line: the whole line is the opening)")
        if not _text(o.get("tag_id")) or not _text(o.get("tag")):
            out.append(f"{where}: effect.openings/{k} names no tag (tag_id, tag): the evidence of the opening")
    return out


CARRIED_OUTCOMES = ("applied", "confirmed", "recorded", "failed", "not_found", "own_decision")


def check_carried_outcome(row, where: str) -> list:
    """The outcome row of a decision that reached the levels that copy its level (round S19; writer ``ingest.agent_carry.carry``, readers
    ``reading_agent.apply`` (report, ``counts.carried``), ``reading_agent.gate`` (table), ``reading_agent.verify.apply_check``): ``reached`` starts with the
    decision's own level; ``carried`` is the number of ``carried_detail`` entries that were ``applied``; each entry names its ``level`` (never the source),
    an ``outcome`` of ``CARRIED_OUTCOMES`` and a ``message`` (an ``own_decision`` entry also the ``decision`` that holds the copy). A row without
    ``carried_detail`` carries nothing (``carried`` and ``carried_detail`` are both absent)."""
    if not isinstance(row, dict):
        return [f"{where}: not a record"]
    if "carried_detail" not in row:
        return [f"{where}: carried is set without carried_detail"] if "carried" in row else []
    out = []
    det, reached = row["carried_detail"], row.get("reached")
    if not (isinstance(reached, list) and reached and all(_text(x) for x in reached)):
        return out + [f"{where}: reached is {reached!r}, not the list of levels the decision reached (its own level first)"]
    if not (isinstance(det, list) and det):
        return out + [f"{where}: carried_detail is empty or not a list"]
    seen = set()
    for i, d in enumerate(det):
        w = f"{where}/carried_detail/{i}"
        if not (isinstance(d, dict) and _text(d.get("level")) and _text(d.get("message"))):
            out.append(f"{w}: needs a level and a message")
            continue
        if d["level"] == reached[0] or d["level"] in seen:
            out.append(f"{w}: level {d['level']!r} is the decision's own level or listed twice")
        seen.add(d["level"])
        if d.get("outcome") not in CARRIED_OUTCOMES:
            out.append(f"{w}: outcome {d.get('outcome')!r} is none of {', '.join(CARRIED_OUTCOMES)}")
        if d.get("outcome") == "own_decision" and not _text(d.get("decision")):
            out.append(f"{w}: an own_decision entry names the decision that holds the copy")
    if row.get("carried") != sum(1 for d in det if isinstance(d, dict) and d.get("outcome") == "applied"):
        out.append(f"{where}: carried is {row.get('carried')!r}, the applied entries are {sum(1 for d in det if isinstance(d, dict) and d.get('outcome') == 'applied')}")
    held = [d["level"] for d in det if isinstance(d, dict) and d.get("outcome") in ("applied", "confirmed")]
    if reached[1:] != held:
        out.append(f"{where}: reached {reached[1:]!r} is not the levels that took it {held!r}")
    return out


def check_agent_reading_outcomes(rows) -> list:
    """``building["agent_reading"]["decisions"]``: every row's carried record (``check_carried_outcome``)."""
    out = []
    for i, r in enumerate(rows or []):
        out += check_carried_outcome(r, f"agent_reading/decisions/{i}")
    return out


FINDING_VERDICT_VALUES = ("false", "by_design")
FINDING_STATUSES_AGENT = ("refuted_by_agent",)       # the status of a finding the reasoning reader refuted (rows of ``agent_finding_verdicts``)
# the statuses a structure-loop finding may carry (``wenart.reading_check.loop.STATUSES`` is pinned equal by a test)
FINDING_STATUSES = ("open", "by_design", "refuted_by_code", "refuted_by_agent", "unverified", "stale")
LINE_ROLES_NON_WALL = ("notation", "frame", "stair_edge", "furniture")          # ``agent_build.NON_WALL``
STAIR_VETO_KINDS = ("stair_own_floor", "stair_passage", "stair_continues", "stair_landing", "door_landing")   # the one definition: agent_reading and verify import it


def check_finding_effect(e: dict, where: str) -> list:
    """A ``finding_verdict`` decision (round R2, item 5; ``wenart.ingest.agent_reading.refute_findings``, read by
    ``wenart.reading_check`` and ``wenart.reading_check.loop``): the finding's id, the verdict, the reason, the evidence ids (never
    empty: a verdict without evidence is refused) and the finding's fingerprint (check, level, message, element ids, place) the
    reading check matches it by on a new reading."""
    out = []
    if e.get("verdict") not in FINDING_VERDICT_VALUES:
        out.append(f"{where}: effect.verdict is {e.get('verdict')!r}, none of {', '.join(FINDING_VERDICT_VALUES)}")
    ev = e.get("evidence")
    if not (isinstance(ev, list) and ev and all(_text(x) for x in ev)):
        out.append(f"{where}: effect.evidence is empty or not a list of ids (a verdict without evidence is refused)")
    fp = e.get("fingerprint")
    if not (isinstance(fp, dict) and _text(fp.get("check")) and _text(fp.get("message")) and fp.get("source") in ("self_check", "loop")):
        out.append(f"{where}: effect.fingerprint is missing its source, check or message (how the finding is found again)")
    out += check_waiver(e.get("waived"), f"{where}: effect")
    return out


def check_finding_verdict_row(row, where: str) -> list:
    """One verdict row, as ``agent_reading.refute_finding`` keeps it in ``building["agent_finding_verdicts"]`` and as ``reading_agent.apply``
    writes it to ``finding_verdicts.json`` (the loop reads that file): ``id``, ``finding``, ``verdict``, evidence ids (never empty) and
    the fingerprint the finding is found again by. The building's rows also carry ``status`` (``FINDING_STATUSES_AGENT``)."""
    if not isinstance(row, dict):
        return [f"{where}: not a record"]
    out = []
    for k in ("id", "finding"):
        if not _text(row.get(k)):
            out.append(f"{where}: {k} is missing")
    if row.get("verdict") not in FINDING_VERDICT_VALUES:
        out.append(f"{where}: verdict is {row.get('verdict')!r}, none of {', '.join(FINDING_VERDICT_VALUES)}")
    ev = row.get("evidence")
    if not (isinstance(ev, list) and ev and all(_text(x) for x in ev)):
        out.append(f"{where}: evidence is empty or not a list of ids")
    if not _text(row.get("fit_rule")):
        out.append(f"{where}: fit_rule is missing (a verdict refutes a finding only when the fit rule of its kind confirmed the evidence)")
    fp = row.get("fingerprint")
    if not (isinstance(fp, dict) and _text(fp.get("check")) and _text(fp.get("message")) and fp.get("source") in ("self_check", "loop")):
        out.append(f"{where}: fingerprint is missing its source, check or message")
    if "status" in row and row["status"] not in FINDING_STATUSES_AGENT:
        out.append(f"{where}: status {row['status']!r} is none of {', '.join(FINDING_STATUSES_AGENT)}")
    out += check_waiver(row.get("waived"), where)
    return out


def check_waiver(w, where: str) -> list:
    """Round R8 (cause 1): the optional ``waived`` of a verdict (``reading_agent.fit.waiver_of``): the plan's convention that explains the finding
    (the plan draws no door, no interior door), not a drawn thing that refutes it: ``{rule, reason, evidence: [ids], level}``."""
    if w is None:
        return []
    if not isinstance(w, dict):
        return [f"{where}: waived is not a record"]
    out = [f"{where}: waived.{k} is missing" for k in ("rule", "reason") if not _text(w.get(k))]
    ev = w.get("evidence")
    if not (isinstance(ev, list) and ev and all(_text(x) for x in ev)):
        out.append(f"{where}: waived.evidence is empty or not a list of ids")
    return out


def check_agent_finding_verdicts(building) -> list:
    """``building["agent_finding_verdicts"]`` (round R2, item 5; written by ``agent_reading.refute_finding``, read by
    ``reading_check.agent_verdicts``): rows of ``check_finding_verdict_row`` with a status and an ``id`` used once."""
    rows = building.get("agent_finding_verdicts")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return [f"agent_finding_verdicts: is {type(rows).__name__}, not a list"]
    out, seen = [], set()
    for i, row in enumerate(rows):
        where = f"agent_finding_verdicts/{i}"
        out += check_finding_verdict_row(row, where)
        if isinstance(row, dict):
            if row.get("status") != "refuted_by_agent":
                out.append(f"{where}: status is {row.get('status')!r}, not refuted_by_agent")
            if row.get("id") in seen:
                out.append(f"{where}: id {row.get('id')!r} is used twice")
            seen.add(row.get("id"))
    return out


def check_finding_verdicts_doc(doc) -> list:
    """``finding_verdicts.json`` (``reading_agent apply`` writes it; ``reading_check.loop.build_queue`` reads it):
    ``{project, round, model, verdicts: [row]}``."""
    if not isinstance(doc, dict):
        return ["finding_verdicts: not a record"]
    out = [f"finding_verdicts: {k} is missing" for k in ("project", "model") if not _text(doc.get(k))]
    if not isinstance(doc.get("verdicts"), list):
        return out + ["finding_verdicts: verdicts is not a list"]
    seen = set()
    for i, row in enumerate(doc["verdicts"]):
        out += check_finding_verdict_row(row, f"finding_verdicts/{i}")
        if isinstance(row, dict):
            if row.get("id") in seen:
                out.append(f"finding_verdicts/{i}: id {row.get('id')!r} is used twice")
            seen.add(row.get("id"))
    return out


def check_loop_findings(recs) -> list:
    """The structure loop's findings after the code and the reasoning reader gave them a status (``loop.build_queue``): every status is
    one of ``FINDING_STATUSES``; a finding the reasoning reader refuted names the evidence (``refuted_by``) and the verdict row."""
    out = []
    for i, r in enumerate(recs or []):
        where = f"loop finding {i} {_id(r) if isinstance(r, dict) else ''}".strip()
        if not isinstance(r, dict):
            out.append(f"{where}: not a record")
            continue
        st = r.get("status") or "open"
        if st not in FINDING_STATUSES:
            out.append(f"{where}: status {st!r} is none of {', '.join(FINDING_STATUSES)}")
        if st in FINDING_STATUSES_AGENT:
            if not (isinstance(r.get("refuted_by"), list) and r["refuted_by"]):
                out.append(f"{where}: refuted_by_agent without its evidence ids (refuted_by)")
            if not _text(r.get("agent_verdict")):
                out.append(f"{where}: refuted_by_agent without its verdict row (agent_verdict)")
    return out


def check_agent_removed_walls(building) -> list:
    """``building["agent_removed_walls"]`` (round R2, item 6; written by ``agent_build.set_line_role``): the wall that was taken out
    (a record with an id and its two ends), its new ``role`` (``LINE_ROLES_NON_WALL``) and the decision, model, round and reason."""
    rows = building.get("agent_removed_walls")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return [f"agent_removed_walls: is {type(rows).__name__}, not a list"]
    out = []
    for i, row in enumerate(rows):
        where = f"agent_removed_walls/{i}"
        if not isinstance(row, dict):
            out.append(f"{where}: not a record")
            continue
        w = row.get("wall")
        if not (isinstance(w, dict) and _text(w.get("id")) and w.get("start") and w.get("end")):
            out.append(f"{where}: wall is not the removed record (id, start, end)")
        if row.get("role") not in LINE_ROLES_NON_WALL:
            out.append(f"{where}: role {row.get('role')!r} is none of {', '.join(LINE_ROLES_NON_WALL)}")
        for k in ("decision", "reason"):
            if not _text(row.get(k)):
                out.append(f"{where}: {k} is missing")
    return out


def check_site_entrances(building) -> list:
    """``site.entrances`` of a building (review pass 3 of L3, S2): every ``door_id`` is the id of an opening of the building
    (a stage that merges, splits or drops openings rewrites the record: ``agent_build.entrances_through_merge``), and at most
    one record is the ``main`` entrance."""
    site = building.get("site") if isinstance(building, dict) else None
    recs = site.get("entrances") if isinstance(site, dict) else None
    if recs is None:
        return []
    if not isinstance(recs, list):
        return [f"site.entrances: is {type(recs).__name__}, not a list"]
    ids = {o.get("id") for o in building.get("openings") or [] if isinstance(o, dict)}
    out = []
    for k, r in enumerate(recs):
        if not isinstance(r, dict):
            out.append(f"site.entrances/{k}: is {type(r).__name__}, not a record")
        elif r.get("door_id") not in ids:
            out.append(f"site.entrances/{k}: door_id {r.get('door_id')!r} is no opening of the building")
    if sum(1 for r in recs if isinstance(r, dict) and r.get("main")) > 1:
        out.append("site.entrances: more than one record is main")
    return out


def check_agent_merged_openings(building) -> list:
    """``building["agent_merged_openings"]`` (round R3, item 5; written by ``agent_build.merge_openings``): the merged opening's id, the two
    opening records it replaced (``from``) and the decision, model, round and reason."""
    rows = building.get("agent_merged_openings")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return [f"agent_merged_openings: is {type(rows).__name__}, not a list"]
    out = []
    for i, row in enumerate(rows):
        where = f"agent_merged_openings/{i}"
        if not isinstance(row, dict):
            out.append(f"{where}: not a record")
            continue
        if not _text(row.get("opening")):
            out.append(f"{where}: opening (the merged one's id) is missing")
        if not (isinstance(row.get("from"), list) and len(row["from"]) == 2 and all(isinstance(x, dict) and _text(x.get("id")) for x in row["from"])):
            out.append(f"{where}: from is not the two replaced opening records")
        for k in ("decision", "reason"):
            if not _text(row.get(k)):
                out.append(f"{where}: {k} is missing")
    return out


def check_agent_completion_skips(building) -> list:
    """``building["agent_completion_skips"]`` (round R2, item 4; written by ``complete.stairs`` and ``complete.landings``): a completion the
    build skipped because the reasoning reader vetoed it: ``kind`` (``STAIR_VETO_KINDS``), the ``stair`` and its ``end`` or the ``door``,
    the ``veto`` row's id and the ``reason`` (what the build log says)."""
    rows = building.get("agent_completion_skips")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return [f"agent_completion_skips: is {type(rows).__name__}, not a list"]
    out = []
    for i, row in enumerate(rows):
        where = f"agent_completion_skips/{i}"
        if not isinstance(row, dict):
            out.append(f"{where}: not a record")
            continue
        if row.get("kind") not in STAIR_VETO_KINDS:
            out.append(f"{where}: kind {row.get('kind')!r} is none of {', '.join(STAIR_VETO_KINDS)}")
        if not (_text(row.get("stair")) or _text(row.get("door"))):
            out.append(f"{where}: names neither a stair nor a door")
        for k in ("veto", "reason"):
            if not _text(row.get(k)):
                out.append(f"{where}: {k} is missing")
    return out


def check_veto_effect(e: dict, where: str) -> list:
    """A veto of a stair completion (round R2, item 4; ``wenart.ingest.agent_reading.keep_completions``, read by
    ``wenart.blender.complete.stairs``): ``veto_kinds`` and the stair ids (``veto_stairs``) or door ids (``veto_doors``) it names."""
    out = []
    for key in ("veto_stairs", "veto_doors"):
        v = e.get(key)
        if v is not None and not (isinstance(v, list) and all(_text(x) for x in v)):
            out.append(f"{where}: effect.{key} is not a list of ids")
    if not (e.get("veto_stairs") or e.get("veto_doors")):
        out.append(f"{where}: a veto of a stair completion names no stair or door (effect.veto_stairs / veto_doors)")
    return out


def check_anchor_effect(e: dict, where: str) -> list:
    """The drawn places of a ``stacking_anchor`` decision (round R2, ``wenart.ingest.agent_reading.pin_registration``): ``anchor_a``
    (the lower storey's thing) and ``anchor_b`` (the upper's), each ``{thing, level, region, pin, at}`` with the region's pin (box and
    title) and the place in the drawing's units. A file of round R1 has neither (the decision is then only recorded); one anchor
    without the other, or a place that is no pair of numbers, is a problem."""
    out = []
    if not isinstance(e.get("levels"), list) or len(e["levels"]) != 2:
        out.append(f"{where}: effect.levels is not the two level ids")
    # the turn a second anchor gives is applied only when the verifier measured it (``pair_rotation.ok`` true)
    pr = e.get("pair_rotation")
    if pr is not None and (not isinstance(pr, dict) or not isinstance(pr.get("ok"), bool)):
        out.append(f"{where}: effect.pair_rotation is not a record with a true or false ok")
    # the mirror two anchors can demand is applied only when the verifier measured it (``pair_flip.ok`` and ``applied`` true, round R5)
    pf = e.get("pair_flip")
    if pf is not None:
        if not isinstance(pf, dict) or not isinstance(pf.get("ok"), bool) or not isinstance(pf.get("applied"), bool):
            out.append(f"{where}: effect.pair_flip is not a record with a true or false ok and applied")
        elif pf["applied"] and (not pf["ok"] or pf.get("kind") not in ("x", "y") or not _num(pf.get("axis_deg"))
                                or not (isinstance(pf.get("pivot"), (list, tuple)) and len(pf["pivot"]) == 2)):
            out.append(f"{where}: effect.pair_flip is applied without a measured ok, an x or y axis and a pivot")
        if isinstance(pf, dict) and pf.get("ok") is True and pf.get("measured_by") not in (None, "anchors", "wall_overlap", "stack"):
            out.append(f"{where}: effect.pair_flip.measured_by is none of anchors, wall_overlap and stack")      # round R9 (causes 1 and 2)
        if isinstance(pf, dict) and pf.get("measured_by") == "stack" and not (isinstance(pf.get("confirmed_by"), str) and pf["confirmed_by"]):
            out.append(f"{where}: effect.pair_flip is confirmed by the stack without naming the storey that confirms it (confirmed_by)")
        if isinstance(pf, dict) and pf.get("applied") is True and pf.get("measured_by") is None and "measured_by" in pf:
            out.append(f"{where}: effect.pair_flip is applied without saying which measure carried it (measured_by)")
    if e.get("measured") is not None and not isinstance(e["measured"], bool):
        out.append(f"{where}: effect.measured is not true or false")
    # round R9 (review finding 11): the measure that carried a mirror is on the verdict too
    if e.get("measured_by") is not None and e.get("measured_by") not in ("anchors", "wall_overlap", "stack"):
        out.append(f"{where}: effect.measured_by is none of anchors, wall_overlap and stack")
    if isinstance(pf, dict) and pf.get("confirmed_with") is not None and not (isinstance(pf["confirmed_with"], list) and len(pf["confirmed_with"]) == 2
                                                                            and all(isinstance(x, str) for x in pf["confirmed_with"])):
        out.append(f"{where}: effect.pair_flip.confirmed_with is not the two ids of the confirming anchors")
    # round R9 (cause 3): a shift-only anchor that the composed pins supersede is recorded, not applied: it names the anchors that supersede it
    sp = e.get("superseded")
    if sp is not None and not (isinstance(sp, dict) and isinstance(sp.get("by"), list) and sp["by"] and all(isinstance(x, str) for x in sp["by"])
                               and isinstance(sp.get("why"), str) and _num(sp.get("gap_m"))):
        out.append(f"{where}: effect.superseded is not a record with the ids that supersede it (by), a gap in metres and the reason")
    # round R6 (review pass 1, finding 3): an anchor kept WITHOUT being measured again (its baseline could not be made) says in which frame and round it was
    # measured and that it was not measured on this packet
    if e.get("unpinned_unavailable") is not None:
        if e.get("frame") != "unpinned":
            out.append(f"{where}: effect.unpinned_unavailable without frame unpinned (the measure kept is the unpinned frame's)")
        if e.get("measured_on_this_packet") is not False:
            out.append(f"{where}: effect.measured_on_this_packet is not false on an anchor kept without a new measure")
        if e.get("measured") is True:
            sh = e.get("shift_m")
            if not (isinstance(sh, (list, tuple)) and len(sh) == 2 and all(_num(v) for v in sh)):
                out.append(f"{where}: a kept measure has no shift_m (two numbers)")
            if not isinstance(e.get("centres_m"), dict):
                out.append(f"{where}: a kept measure has no centres_m")
            mr = e.get("measured_round")
            if not (isinstance(mr, int) and not isinstance(mr, bool) and mr >= 1):
                out.append(f"{where}: a kept measure does not say the round it was made in (measured_round)")
    cm = e.get("centres_m")
    if cm is not None and not (isinstance(cm, dict) and all(isinstance(cm.get(k), (list, tuple)) and len(cm[k]) == 2
                                                           and all(_num(v) for v in cm[k]) for k in ("a", "b"))):
        out.append(f"{where}: effect.centres_m is not the two places a and b (two numbers each)")
    a, b = e.get("anchor_a"), e.get("anchor_b")
    if a is None and b is None:
        return out
    for key, anc in (("anchor_a", a), ("anchor_b", b)):
        if not isinstance(anc, dict):
            out.append(f"{where}: effect.{key} is missing (an anchor names both of its things)")
            continue
        for k in ("thing", "region"):
            if not _text(anc.get(k)):
                out.append(f"{where}: effect.{key}.{k} is missing")
        at = anc.get("at")
        if not (isinstance(at, (list, tuple)) and len(at) == 2 and all(_num(v) for v in at)):
            out.append(f"{where}: effect.{key}.at is {at!r}, not a place (two numbers)")
        if anc.get("pin") is not None and not isinstance(anc["pin"], dict):
            out.append(f"{where}: effect.{key}.pin is not a record")
    return out


# ---------------------------------------------------------------------------------------------------- storey labels
def check_storey_labels(building) -> list:
    """Round S4 (13 Dec 2026): a room named after the same room on another storey (``ingest/storey_labels.py``) carries
    ``label_inferred`` with ``method`` ``storey_twin``, the room and storey it is read from (``of``, ``of_level``), the numbers
    that matched (``iou`` in 0..1, ``hausdorff_m`` >= 0), the voting storeys (``votes``: level_id, room_id, label) and a
    ``reason``, and is ``inferred``; ``level_inference.storey_labels`` lists ``named``, ``disagree``, ``split`` (optional: named by a
    majority, the dissenting drawings in ``dissent``) and ``unnamed`` rooms (each with ``room`` and ``level_id``). Consumers:
    the report (``warnings``, ``needs_review``), ``reading_check`` (``storey_label_findings``: the disagreements and splits as
    RC6 advisory findings, and the section "Room names from other storeys" of ``inferred_lines``: named, split and unnamed
    rooms), the furniture program (it reads the room's type, which the twin gave)."""
    if not isinstance(building, dict):
        return []
    out = []
    for i, r in enumerate(building.get("rooms") or []):
        li = r.get("label_inferred") if isinstance(r, dict) else None
        if not isinstance(li, dict) or li.get("method") != "storey_twin":
            continue
        where = f"rooms/{i} {_id(r)}"
        for key in ("of", "of_level", "reason"):
            if not _text(li.get(key)):
                out.append(f"{where}: label_inferred.{key} is {li.get(key)!r}, not text (a storey_twin names its source)")
        if not (_num(li.get("iou")) and 0.0 <= li["iou"] <= 1.0):
            out.append(f"{where}: label_inferred.iou is {li.get('iou')!r}, not a number from 0 to 1")
        if not (_num(li.get("hausdorff_m")) and li["hausdorff_m"] >= 0.0):
            out.append(f"{where}: label_inferred.hausdorff_m is {li.get('hausdorff_m')!r}, not a distance")
        votes = li.get("votes")
        if not (isinstance(votes, list) and votes and all(isinstance(v, dict) and _text(v.get("level_id"))
                                                           and _text(v.get("room_id")) and _text(v.get("label")) for v in votes)):
            out.append(f"{where}: label_inferred.votes is not a list of storeys that voted (level_id, room_id, label)")
        if r.get("inferred") is not True:
            out.append(f"{where}: a room named by a storey twin is not marked inferred")
        if r.get("label_raw"):
            out.append(f"{where}: a room named by a storey twin has a label_raw (no text names it)")
    rec = (building.get("level_inference") or {}).get("storey_labels") if isinstance(building.get("level_inference"), dict) else None
    if rec is not None:
        if not isinstance(rec, dict):
            return out + [f"level_inference.storey_labels: is {type(rec).__name__}, not a record"]
        for key in ("named", "disagree", "unnamed"):
            rows = rec.get(key)
            if not (isinstance(rows, list) and all(isinstance(x, dict) and _text(x.get("room")) and _text(x.get("level_id"))
                                                   for x in rows)):
                out.append(f"level_inference.storey_labels.{key}: is not a list of rows with a room and a level_id")
        rows = rec.get("split")
        if rows is not None and not (isinstance(rows, list) and all(isinstance(x, dict) and _text(x.get("room")) and _text(x.get("level_id"))
                                                                    and isinstance(x.get("dissent"), list) and x["dissent"] for x in rows)):
            out.append("level_inference.storey_labels.split: is not a list of rows with a room, a level_id and the dissent")
    return out


# ---------------------------------------------------------------------------------------------------- outdoor spaces
OUTDOOR_RECORD_TOL_M2 = 0.01        # the overlap an inferred rectangle may keep with the rooms of its level after ``building_cut``


def _ring_ok(poly) -> bool:
    """A ring: three or more points of two numbers, with an area (shoelace; pure)."""
    if not (isinstance(poly, (list, tuple)) and len(poly) >= 3):
        return False
    if not all(isinstance(p, (list, tuple)) and len(p) == 2 and _num(p[0]) and _num(p[1]) for p in poly):
        return False
    area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    return abs(area) > 1e-9


STRIP_KINDS = ("loggia", "balcony", "terrace")      # round S21: what an unlabelled strip may be (the code decides loggia or balcony, the reasoning reader may say terrace)
STRIP_GUARDS = ("parapet", "railing")


def _line2_ok(v) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(isinstance(p, (list, tuple)) and len(p) == 2 and all(_num(c) for c in p) for p in v)


def _strip_lines_ok(rec: dict, where: str) -> list:
    out = []
    g, o = rec.get("glazing"), rec.get("outer_line")
    if not (isinstance(g, dict) and isinstance(g.get("wall"), list) and g["wall"] and _line2_ok(g.get("line"))
            and _num(g.get("window_share")) and 0 <= g["window_share"] <= 1):
        out.append(f"{where}: glazing is not {{wall: [entity ids], line: two points, window_share: 0..1}}")
    if not (isinstance(o, dict) and o.get("kind") in ("single", "double") and isinstance(o.get("entities"), list) and o["entities"]
            and _line2_ok(o.get("line")) and _num(o.get("cover")) and 0 <= o["cover"] <= 1):
        out.append(f"{where}: outer_line is not {{kind: single|double, entities, line: two points, cover: 0..1}}")
    elif (o["kind"] == "double") != _num(o.get("gap_m")):
        out.append(f"{where}: outer_line.gap_m is {o.get('gap_m')!r}: a number exactly for a double line")
    return out


def check_unlabelled_strip(rec, where: str) -> list:
    """The reading's record of one bay of an unlabelled outdoor strip (round S21, 18 Dec 2026; ``ingest.outdoor_strips.read_strips`` writes it into
    ``site.outdoor_strips`` (built bays) and ``site.outdoor_strips_listed`` (strips with no furniture and no label: never built); ``levels.outdoor``
    and the reasoning reader's question ``outdoor_kind`` read it): ``id``, a ``polygon`` that is a ring, ``area_m2`` above 0, ``glazing`` (the
    wall's entity ids, its line, ``window_share`` 0..1), ``outer_line`` (``kind`` single or double, the drawn entities, its line, ``cover`` 0..1,
    ``gap_m`` exactly for a double line), ``guard_kind`` (parapet for a double line, railing for a single), ``furniture`` (the symbols in the bay) and
    ``strip_furniture`` (in the whole strip) with a centre each, ``depth_m`` above 0, ``cell`` and ``cells`` (1 <= cell <= cells), a ``reason`` (a
    listed bay: ``why_not``) and evidence."""
    if not isinstance(rec, dict):
        return [f"{where}: is not a record"]
    out = []
    if not _text(rec.get("id")):
        out.append(f"{where}: id is missing")
    if not _ring_ok(rec.get("polygon")):
        out.append(f"{where}: polygon is not a ring")
    if not (_num(rec.get("area_m2")) and rec["area_m2"] > 0):
        out.append(f"{where}: area_m2 is {rec.get('area_m2')!r}, not above 0")
    if not (_num(rec.get("depth_m")) and rec["depth_m"] > 0):
        out.append(f"{where}: depth_m is {rec.get('depth_m')!r}, not above 0")
    out += _strip_lines_ok(rec, where)
    o = rec.get("outer_line")
    if isinstance(o, dict) and rec.get("guard_kind") != ("parapet" if o.get("kind") == "double" else "railing"):
        out.append(f"{where}: guard_kind {rec.get('guard_kind')!r} does not follow the outer line ({o.get('kind')!r}: double = parapet, single = railing)")
    for key in ("furniture", "strip_furniture"):
        v = rec.get(key)
        if not (isinstance(v, list) and all(isinstance(f, dict) and isinstance(f.get("center"), list) and len(f["center"]) == 2 for f in v)):
            out.append(f"{where}: {key} is not a list of symbols with a centre")
    c, n = rec.get("cell"), rec.get("cells")
    if not (isinstance(c, int) and isinstance(n, int) and 1 <= c <= n):
        out.append(f"{where}: cell {c!r} of {n!r} is not a bay of the strip")
    if not (_text(rec.get("reason")) or _text(rec.get("why_not"))):
        out.append(f"{where}: no reason (or why_not for a listed bay)")
    if not (isinstance(rec.get("evidence"), list) and rec["evidence"]):
        out.append(f"{where}: no evidence")
    return out


def check_strip_space(rec: dict, name: str) -> list:
    """The part of a ``site.outdoor_spaces`` record that an unlabelled strip adds (round S21): ``strip`` (rule ``unlabelled_strip``, the reading's lines, the
    ``decision`` {kind loggia|balcony|terrace, ``above`` level or None, ``above_cover`` 0..1, reason, ``decided_by`` code or agent}), ``guard`` (``kind``
    parapet or railing, ``height_m`` above 0, ``edge`` two points) and ``guard_edges`` (the segments the site builder puts it on); the space's ``kind`` is
    the decision's (an answer of the reasoning reader changes both, ``adjusted_by_ai``)."""
    out = []
    st, g = rec.get("strip"), rec.get("guard")
    if not (isinstance(st, dict) and st.get("rule") == "unlabelled_strip" and _text(st.get("id"))):
        return [f"{name}: strip is not an unlabelled_strip record"]
    out += _strip_lines_ok(st, f"{name}.strip")
    d = st.get("decision")
    if not (isinstance(d, dict) and d.get("kind") in STRIP_KINDS and _num(d.get("above_cover")) and 0 <= d["above_cover"] <= 1
            and _text(d.get("reason")) and d.get("decided_by") in ("code", "agent")):
        out.append(f"{name}: strip.decision is not {{kind, above, above_cover, reason, decided_by: code|agent}}")
    elif d["kind"] != rec.get("kind"):
        out.append(f"{name}: kind {rec.get('kind')!r} differs from the strip decision {d['kind']!r}")
    if not (isinstance(g, dict) and g.get("kind") in STRIP_GUARDS and _num(g.get("height_m")) and g["height_m"] > 0
            and _line2_ok(g.get("edge")) and _text(g.get("reason"))):
        out.append(f"{name}: guard is not {{kind: parapet|railing, height_m, edge: two points, reason}}")
    elif isinstance(st.get("outer_line"), dict) and g["kind"] != ("parapet" if st["outer_line"].get("kind") == "double" else "railing") \
            and not rec.get("adjusted_by_ai"):
        out.append(f"{name}: guard {g['kind']} does not follow the drawn outer line {st['outer_line'].get('kind')!r}")
    ge = rec.get("guard_edges")
    if not (isinstance(ge, list) and ge and all(_line2_ok(e) for e in ge)):
        out.append(f"{name}: guard_edges is not a list of segments")
    if rec.get("inferred") is not True:
        out.append(f"{name}: a strip is inferred (the drawing does not name it)")
    return out


def check_outdoor_space(rec, building=None, where: Optional[str] = None) -> list:
    """One record of ``site.outdoor_spaces`` (round S7, 13 Dec 2026; written by ``wenart.levels.outdoor.outdoor_spaces``, read
    by ``blender.site`` (the platforms), ``blender.outdoor_review`` (M10), ``blender.facade`` (the entrance canopy kit),
    ``ingest.outdoor_checks`` (R16) and ``levels.model`` (the facade gaps)). Always: ``id``, a ``kind`` of the label table
    (``outdoor.SPACE_WORDS``), a ``level_id``, a ``polygon`` that is a ring and a number ``z`` (the floor, or the roof
    top). The fields of round S7 are optional (a reading stored before it has none) and typed and consistent when set:

    - ``roof_only`` (bool): a roof and nothing else, so ``walkable`` is not true, no door lands on it (``doors`` empty), no
      ``steps``, not ``elevated`` and it has a ``roof`` record; ``walkable`` (bool);
    - ``covers_doors`` (the ids of the doors a roof covers) and ``door_level_id``: set together, a text list and a level;
    - a ``canopy`` record is ``roof_only``, never ``walkable``, with ``covers_doors`` (not empty), ``door_level_id`` and a
      ``canopy`` evidence record with its ``rule`` and ``door``;
    - ``not_walkable`` (rule, reason): a space that is ``roof_only`` and not ``walkable``;
    - ``building_cut`` (the part the building took from an inferred rectangle: ``cut_m2`` a number, ``kept`` a bool, a
      ``rule``): with the ``building`` given and shapely at hand, the outline overlaps the (indoor) rooms of its level by
      at most ``OUTDOOR_RECORD_TOL_M2``; a canopy's own ``canopy.building_cut`` the same against the rooms of its level
      and its door's;
    - ``roof_surface`` (True, on a roof only) with ``roof_support`` (``slab_under``, ``fraction``, ``owner``
      ``exposed_roof`` or ``space``, ``reason``): the roof's ``own_slab`` is False exactly when a slab lies under it."""
    if not isinstance(rec, dict):
        return [f"{where or 'outdoor_spaces'}: a record is {type(rec).__name__}"]
    name = where or f"outdoor_spaces {rec.get('id')}"
    out = []
    if not _text(rec.get("id")):
        out.append(f"{name}: id is missing")
    kinds = _outdoor_kinds()
    if kinds and rec.get("kind") not in kinds:
        out.append(f"{name}: kind {rec.get('kind')!r} is none of the label table's kinds")
    if not _text(rec.get("level_id")):
        out.append(f"{name}: level_id is missing")
    if not _ring_ok(rec.get("polygon")):
        out.append(f"{name}: polygon is not a ring (three points or more, with an area)")
    if not _num(rec.get("z")):
        out.append(f"{name}: z is {rec.get('z')!r}, not a number")
    for key in ("roof_only", "walkable"):
        if key in rec and not isinstance(rec[key], bool):
            out.append(f"{name}: {key} is {rec[key]!r}, not true or false")
    roof_only = rec.get("roof_only") is True
    if roof_only:
        if rec.get("walkable") is True:
            out.append(f"{name}: a roof only is walkable")
        if rec.get("doors"):
            out.append(f"{name}: a roof only has landing doors {rec.get('doors')!r}")
        if rec.get("steps"):
            out.append(f"{name}: a roof only has steps")
        if rec.get("elevated"):
            out.append(f"{name}: a roof only is elevated (it has no floor, railing or stair)")
        for key in ("railing", "guard", "stair"):
            if rec.get(key):
                out.append(f"{name}: a roof only has a {key}")
        if not isinstance(rec.get("roof"), dict):
            out.append(f"{name}: a roof only has no roof record")
    if "covers_doors" in rec or "door_level_id" in rec:
        cd = rec.get("covers_doors")
        if not (isinstance(cd, list) and cd and all(_text(d) for d in cd)):
            out.append(f"{name}: covers_doors is {cd!r}, not a list of door ids")
        if not _text(rec.get("door_level_id")):
            out.append(f"{name}: door_level_id is missing next to covers_doors")
    if rec.get("kind") == "canopy" and "roof_only" in rec:
        if not roof_only:
            out.append(f"{name}: a canopy is not a roof only")
        if "covers_doors" not in rec:
            out.append(f"{name}: a canopy covers no door")
        c = rec.get("canopy")
        if not (isinstance(c, dict) and _text(c.get("rule")) and _text(c.get("door"))):
            out.append(f"{name}: canopy has no rule and door")
    if rec.get("outline_candidates") is not None:     # round S15 review R4: the candidates the reasoning reader chooses from
        out += check_outline_candidates(rec["outline_candidates"], f"{name}.outline_candidates")
    if "outdoor_area" in rec:                        # round S15: the conformance with the printed area (``outdoor.area_check``)
        oa = rec["outdoor_area"]
        if not (isinstance(oa, dict) and oa.get("rule") == "outdoor_area" and oa.get("state") in ("holds", "off")
                and all(_num(oa.get(k)) for k in ("stated_m2", "built_m2", "off", "tol")) and oa.get("from") in ("drawn", "inferred")):
            out.append(f"{name}: outdoor_area is not {{rule: outdoor_area, state: holds|off, stated_m2, built_m2, off, tol, from: drawn|inferred}}")
        elif (oa["state"] == "off") != (oa["off"] > oa["tol"] + 1e-9):
            out.append(f"{name}: outdoor_area state {oa['state']} does not match off {oa['off']} against tol {oa['tol']}")
    if "strip" in rec or "guard" in rec:            # round S21: a bay of an unlabelled outdoor strip
        out += check_strip_space(rec, name)
    if "not_walkable" in rec:
        nw = rec["not_walkable"]
        if not (isinstance(nw, dict) and _text(nw.get("rule")) and _text(nw.get("reason"))):
            out.append(f"{name}: not_walkable has no rule and reason")
        if not roof_only or rec.get("walkable") is not False:
            out.append(f"{name}: not_walkable on a space that is not a roof only and not walkable")
    if "building_cut" in rec:
        bc = rec["building_cut"]
        if not (isinstance(bc, dict) and _num(bc.get("cut_m2")) and isinstance(bc.get("kept"), bool) and _text(bc.get("rule"))):
            out.append(f"{name}: building_cut has no cut_m2, kept and rule")
        elif isinstance(building, dict) and _ring_ok(rec.get("polygon")):
            over = _rooms_overlap(building, rec, [rec.get("level_id")])
            if over is not None and over > OUTDOOR_RECORD_TOL_M2:
                out.append(f"{name}: building_cut: the outline still overlaps the rooms of {rec.get('level_id')} by {over:.3f} m2 "
                           f"(an inferred outdoor rectangle never crosses the building)")
    cb = rec["canopy"].get("building_cut") if isinstance(rec.get("canopy"), dict) else None
    if isinstance(cb, dict):
        if not (_num(cb.get("cut_m2")) and isinstance(cb.get("kept"), bool)):
            out.append(f"{name}: canopy.building_cut has no cut_m2 and kept")
        elif isinstance(building, dict) and _ring_ok(rec.get("polygon")):
            lids = [x for x in (rec.get("level_id"), rec.get("door_level_id")) if x]
            over = _rooms_overlap(building, rec, lids)
            if over is not None and over > OUTDOOR_RECORD_TOL_M2:
                out.append(f"{name}: canopy.building_cut: the roof still overlaps the rooms of {', '.join(lids)} by {over:.3f} m2 "
                           f"(a canopy never reaches into the building)")
    if "roof_surface" in rec or "roof_support" in rec:
        sup = rec.get("roof_support")
        if rec.get("roof_surface") is not True or not roof_only:
            out.append(f"{name}: roof_surface is {rec.get('roof_surface')!r} on a space that is not a roof only")
        if not (isinstance(sup, dict) and isinstance(sup.get("slab_under"), bool) and _num(sup.get("fraction"))
                and sup.get("owner") in ("exposed_roof", "space") and _text(sup.get("reason"))):
            out.append(f"{name}: roof_support has no slab_under, fraction, owner and reason")
        elif isinstance(rec.get("roof"), dict) and rec["roof"].get("own_slab") is not (not sup["slab_under"]):
            out.append(f"{name}: roof.own_slab {rec['roof'].get('own_slab')!r} disagrees with roof_support.slab_under "
                       f"{sup['slab_under']!r} (one owner of the slab: coplanar faces otherwise)")
    return out


def _outdoor_kinds() -> tuple:
    try:
        from wenart.levels import outdoor as OD
        return tuple(k for k, _cover, _rx in OD.SPACE_WORDS)
    except Exception:  # noqa: BLE001 - the check runs where the levels module cannot be imported: the kind is then unchecked
        return ()


def _rooms_overlap(building: dict, rec: dict, level_ids) -> Optional[float]:
    """The area of ``rec["polygon"]`` inside the indoor rooms of ``level_ids``; None when shapely is not at hand."""
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        from wenart.levels import outdoor as OD
    except Exception:  # noqa: BLE001
        return None
    rooms = [Polygon(r["polygon"]).buffer(0) for r in building.get("rooms") or []
             if r.get("level_id") in level_ids and _ring_ok(r.get("polygon"))
             and str(r.get("room_type") or "") not in OD.OPEN_AIR_ROOM_TYPES]
    if not rooms:
        return 0.0
    return Polygon(rec["polygon"]).buffer(0).intersection(unary_union(rooms)).area


def check_outdoor_strips(building) -> list:
    """``check_unlabelled_strip`` over ``site.outdoor_strips`` and ``site.outdoor_strips_listed`` of a building (round S21), each id once per list."""
    site = building.get("site") if isinstance(building, dict) else None
    if not isinstance(site, dict):
        return []
    out = []
    for key in ("outdoor_strips", "outdoor_strips_listed"):
        rows = site.get(key)
        if not rows:
            continue
        if not isinstance(rows, list):
            out.append(f"{key}: is {type(rows).__name__}, not a list")
            continue
        seen = set()
        for i, r in enumerate(rows):
            out += check_unlabelled_strip(r, f"{key}/{i} {_id(r)}")
            if isinstance(r, dict):
                if r.get("id") in seen:
                    out.append(f"{key}/{i} {_id(r)}: id used twice")
                seen.add(r.get("id"))
    return out


def check_outdoor_spaces(building, spaces=None) -> list:
    """``check_outdoor_space`` over ``site.outdoor_spaces`` of a building (or over ``spaces``, the list a stage has just made),
    each id used once."""
    if not isinstance(building, dict):
        return []
    if spaces is None:
        spaces = (building.get("site") or {}).get("outdoor_spaces")
    if not spaces:
        return []
    if not isinstance(spaces, list):
        return [f"outdoor_spaces: is {type(spaces).__name__}, not a list"]
    out, seen = [], set()
    for i, rec in enumerate(spaces):
        out += check_outdoor_space(rec, building, f"outdoor_spaces/{i} {_id(rec)}")
        if isinstance(rec, dict):
            if rec.get("id") in seen:
                out.append(f"outdoor_spaces/{i} {_id(rec)}: id used twice")
            seen.add(rec.get("id"))
    return out


# ------------------------------------------------------------------------------------------------------ the blocks
BLOCK_DECIDED_BY = ("title", "code", "agent", "undecided")


def check_carried_texts(texts, where: str = "carried_texts") -> list:
    """The room labels a typical floor plan region carries from its copies (``sheets.json`` ``regions[].carried_texts``, written by
    ``sheets.blocks.carry_labels``, read by ``ingest.pipeline._extract_generic``): each has a text, a box in the region's own
    units, a height, the plan and the entity it comes from, method ``copy_plan``, label ``inferred`` and an evidence with the
    source plan (S1, 13 Dec 2026)."""
    out = []
    for i, c in enumerate(texts or []):
        w = f"{where}/{i}"
        if not isinstance(c, dict):
            out.append(f"{w}: not a record")
            continue
        box = c.get("box")
        if not (_text(c.get("id")) and _text(c.get("text")) and isinstance(box, list) and len(box) == 4
                and all(_num(v) for v in box) and _num(c.get("height")) and c.get("height") > 0):
            out.append(f"{w}: needs an id, a text, a box of four numbers and a height")
        if not (_text(c.get("from_region")) and _text(c.get("from_entity")) and _text(c.get("into_region"))):
            out.append(f"{w}: needs the plan and the entity it comes from and the plan it goes into")
        if c.get("method") != "copy_plan" or c.get("label") != "inferred":
            out.append(f"{w}: method copy_plan and label inferred are required")
        ev = c.get("evidence")
        if not (isinstance(ev, dict) and ev.get("method") == "inferred" and ev.get("source_plan") == c.get("from_region")):
            out.append(f"{w}: the evidence is an inferred record naming the source plan")
    return out


def check_blocks(rec, where: str = "blocks") -> list:
    """The record of ``wenart.sheets.blocks.resolve`` (round S1, 13 Dec 2026; ``sheets.json`` ``blocks``, ``building.json``
    ``level_inference.storeys.blocks``; None = the drawing names no two blocks). Consumers: the storeys stage (``levels_count``),
    ``reading_check`` (``block_findings``, ``inferred_lines``: ``not_built``, ``plans``, ``built``, ``open_point``), the architect's
    question N1b (``tags``, ``open_point``, ``built``) and the sheets report. Every plan carries its block, ``decided_by`` and
    margin; every plan left out names its block and the reason."""
    if rec is None:
        return []
    if not isinstance(rec, dict):
        return [f"{where}: not a record"]
    out = []
    tags = rec.get("tags")
    if not (isinstance(tags, list) and len(tags) >= 2 and all(_text(t) for t in tags)):
        out.append(f"{where}: tags {tags!r} are not a list of at least two block tags")
        tags = []
    if rec.get("built") not in tags:
        out.append(f"{where}: built {rec.get('built')!r} is none of the tags")
    if rec.get("built_by") not in ("brief", "architect", "code"):
        out.append(f"{where}: built_by {rec.get('built_by')!r} is none of brief, architect, code")
    if not _text(rec.get("built_reason")):
        out.append(f"{where}: built_reason is missing")
    if not _num(rec.get("built_margin")):
        out.append(f"{where}: built_margin is not a number")
    plans = rec.get("plans")
    if not (isinstance(plans, list) and plans):
        out.append(f"{where}: plans is not a list of plans")
        plans = []
    for i, x in enumerate(plans):
        w = f"{where}/plans/{i}"
        if not isinstance(x, dict):
            out.append(f"{w}: not a record")
            continue
        if not _text(x.get("region")):
            out.append(f"{w}: region is missing")
        if x.get("decided_by") not in BLOCK_DECIDED_BY:
            out.append(f"{w}: decided_by {x.get('decided_by')!r} is none of {', '.join(BLOCK_DECIDED_BY)}")
        shared = x.get("shared")
        if shared is not None:
            if not (isinstance(shared, list) and len(shared) >= 2 and all(_text(t) for t in shared) and x.get("block") is None
                    and x.get("decided_by") == "title"):
                out.append(f"{w}: a shared plan names two or more blocks, has no block of its own and is decided by title")
        elif (x.get("block") is None) != (x.get("decided_by") == "undecided"):
            out.append(f"{w}: block {x.get('block')!r} does not fit decided_by {x.get('decided_by')!r}")
        if x.get("block") is not None and x.get("block") not in tags:
            out.append(f"{w}: block {x.get('block')!r} is none of the tags")
        if not _num(x.get("margin")):
            out.append(f"{w}: margin is not a number")
        if not _text(x.get("reason")):
            out.append(f"{w}: reason is missing")
        if not isinstance(x.get("built"), bool):
            out.append(f"{w}: built is not true or false")
        if x.get("decided_by") == "agent" and not (_text(x.get("model")) and x.get("round") is not None):
            out.append(f"{w}: a plan the agent decided carries the model and the round")
        if x.get("fits_built") is not None and not isinstance(x.get("fits_built"), bool):
            out.append(f"{w}: fits_built is not true or false")
        if x.get("outside_built_m2") is not None and not (_num(x["outside_built_m2"]) and x["outside_built_m2"] >= 0
                                                          and _num(x.get("outside_built_share")) and _text(x.get("outside_built_reason"))):
            out.append(f"{w}: the part of a shared plan outside the built block needs its area, share and reason")
        if x.get("outside_built_unowned_m2") is not None and not (_num(x["outside_built_unowned_m2"]) and x["outside_built_unowned_m2"] > 0):
            out.append(f"{w}: the part of a shared plan that belongs to no block is a positive area")
        if x.get("kept_by") is not None and not (x.get("kept_by") in ("brief", "architect") and x.get("truth_role") == "brief_input"):
            out.append(f"{w}: a plan kept by the user's choice names who kept it (brief or architect) and is a brief input")
    for i, n in enumerate(rec.get("not_built") or []):
        if not (isinstance(n, dict) and _text(n.get("region")) and _text(n.get("block"))
                and all(t in tags or "+" in str(n.get("block")) for t in str(n.get("block")).split("+"))
                and rec.get("built") not in str(n.get("block")).split("+") and _text(n.get("reason"))):
            out.append(f"{where}/not_built/{i}: needs a region, a block other than the one built and a reason")
    regions = {x.get("region") for x in plans if isinstance(x, dict)}
    for i, m in enumerate(rec.get("merged") or []):
        if not (isinstance(m, dict) and m.get("region") in regions and m.get("into") in regions and _text(m.get("level_id"))):
            out.append(f"{where}/merged/{i}: needs a plan, the plan it repeats (both among the plans) and its level")
        fr = m.get("frame") if isinstance(m, dict) else None
        if fr is not None and not (isinstance(fr, dict) and fr.get("into") == m.get("into") and (
                _text(fr.get("reason")) or (_num(fr.get("rotation_deg")) and isinstance(fr.get("mirrored"), bool)
                                            and _point(fr.get("shift")) and _num(fr.get("mpu")) and _num(fr.get("into_mpu"))))):
            out.append(f"{where}/merged/{i}/frame: needs the plan it lies on and either a reason (no fit) or the turn, the mirror, "
                       f"the shift and both scales (round M2: the texts beside a copy are carried into that plan's frame)")
    for i, m in enumerate(rec.get("levels_moved") or []):
        if not (isinstance(m, dict) and m.get("region") in regions and _text(m.get("was")) and _text(m.get("now"))):
            out.append(f"{where}/levels_moved/{i}: needs a plan among the plans, the level it had and the level it has")
    for i, lo in enumerate(rec.get("left_out") or []):
        if not (isinstance(lo, dict) and lo.get("region") in (rec.get("undecided") or []) and _text(lo.get("level_id"))
                and _text(lo.get("reason"))):
            out.append(f"{where}/left_out/{i}: needs an undecided plan, its level and a reason")
    for r in rec.get("undecided") or []:
        if r not in regions:
            out.append(f"{where}/undecided: {r!r} is none of the plans")
    for i, b in enumerate(rec.get("blocks") or []):
        if not (isinstance(b, dict) and b.get("tag") in tags and isinstance(b.get("plans"), list)
                and all(r in regions for r in b["plans"])):
            out.append(f"{where}/blocks/{i}: needs a tag and plans that are among the plans")
    for i, t in enumerate(rec.get("typical") or []):
        rp = t.get("representative") if isinstance(t, dict) else None
        if rp is not None and not (isinstance(rp, dict) and rp.get("region") == t.get("region") and isinstance(rp.get("labelled_rooms"), dict)
                                   and isinstance(rp.get("tie"), bool) and _text(rp.get("reason"))):
            out.append(f"{where}/typical/{i}/representative: needs the region, the labelled rooms per plan, the tie flag and a reason")
        for j, c in enumerate(t.get("carried_labels") or [] if isinstance(t, dict) else []):
            if not (isinstance(c, dict) and _text(c.get("text")) and c.get("method") == "copy_plan"
                    and c.get("into_region") == t.get("region") and c.get("from_region") in (t.get("merged") or [])):
                out.append(f"{where}/typical/{i}/carried_labels/{j}: needs a text, method copy_plan, the plan it goes into and "
                           f"a merged copy it comes from")
    for i, t in enumerate(rec.get("typical") or []):
        if not (isinstance(t, dict) and _text(t.get("region")) and isinstance(t.get("orders"), list) and t["orders"]
                and _text(t.get("reason"))):
            out.append(f"{where}/typical/{i}: needs a region, the orders it stands for and a reason")
    op = rec.get("open_point")
    if not (isinstance(op, dict) and _text(op.get("key")) and op.get("default") == rec.get("built")
            and isinstance(op.get("options"), list) and _text(op.get("question"))):
        out.append(f"{where}/open_point: needs a key, the block built as its default, the options and the question")
    lc = rec.get("levels_count")
    if lc is not None and not (isinstance(lc, int) and not isinstance(lc, bool) and 1 <= lc <= 60):
        out.append(f"{where}: levels_count {lc!r} is not a storey count")
    pb = rec.get("project_blocks")
    if pb is not None:                      # round S15 (17 Dec 2026): the project's block table (``blocks.project_blocks``)
        w = f"{where}/project_blocks"
        if not (isinstance(pb, dict) and pb.get("rule") == "project_blocks" and pb.get("label") == "inferred" and pb.get("built") == rec.get("built")
                and isinstance(pb.get("blocks"), list) and isinstance(pb.get("site_plans"), list) and isinstance(pb.get("unidentified"), list)):
            out.append(f"{w}: needs rule project_blocks, label inferred, the block built, the blocks, the site plans and the unidentified plans")
        else:
            if [b.get("tag") for b in pb["blocks"] if isinstance(b, dict)] != list(tags):
                out.append(f"{w}: holds one entry per block tag")
            for i, b in enumerate(pb["blocks"]):
                pl = b.get("placement") if isinstance(b, dict) else None
                if not (isinstance(b, dict) and isinstance(b.get("plans"), list) and isinstance(b.get("storeys"), list)
                        and isinstance(b.get("built"), bool) and b["built"] == (b.get("tag") == rec.get("built"))
                        and isinstance(pl, dict) and pl.get("state") in ("not_read", "read") and _text(pl.get("reason"))
                        and (b["built"] or _text(b.get("listed")))):
                    out.append(f"{w}/blocks/{i}: needs plans, storeys, built (true for the one built block), a placement "
                               f"(state and reason) and, for a block not built, the reason it is listed")
    for i, x in enumerate(plans):
        ot = x.get("outline_table") if isinstance(x, dict) else None
        if ot is not None and not (isinstance(ot, dict) and ot.get("block") in tags and ot.get("role") in ("ground", "typical")
                                   and _num(ot.get("table_m2")) and _num(ot.get("off"))):
            out.append(f"{where}/plans/{i}/outline_table: needs a block, a role (ground or typical), the table area and the share off")
    return out


# ---------------------------------------------------------------------------------------------------- the building
def check_street_storey(building) -> list:
    """``building["level_inference"]["street_storey"]`` (round S5, 13 Dec 2026; written by ``levels.model.infer_levels``, read by
    ``levels.model.ground_level`` and so by the ground, entrance, plinth and reading checks): ``id`` and ``title_id`` the ids
    of base levels, ``changed`` a bool that is true exactly when the two differ, ``by`` one of ``title``, ``pavement``,
    ``doors``, a ``reason`` text, ``pavement_z`` a list of numbers and ``doors`` rows with an ``id``, a ``level_id`` and a
    numeric ``threshold``. A record that names a level the building does not have would make ``ground_level`` fall back
    silently."""
    li = building.get("level_inference") if isinstance(building, dict) else None
    rec = (li or {}).get("street_storey") if isinstance(li, dict) else None
    if rec is None:
        return []
    where = "level_inference/street_storey"
    if not isinstance(rec, dict):
        return [f"{where}: a record is {type(rec).__name__}"]
    out = []
    ids = {lv.get("id") for lv in building.get("levels") or [] if isinstance(lv, dict)}
    for key in ("id", "title_id"):
        if not _text(rec.get(key)) or rec.get(key) not in ids:
            out.append(f"{where}: {key} {rec.get(key)!r} is not a level of the building")
    if not isinstance(rec.get("changed"), bool) or rec.get("changed") != (rec.get("id") != rec.get("title_id")):
        out.append(f"{where}: changed {rec.get('changed')!r} must be true exactly when id and title_id differ")
    if rec.get("by") not in ("title", "pavement", "doors"):
        out.append(f"{where}: by {rec.get('by')!r} is not title, pavement or doors")
    if not _text(rec.get("reason")):
        out.append(f"{where}: reason is missing")
    if not isinstance(rec.get("pavement_z"), list) or not all(_num(z) for z in rec["pavement_z"]):
        out.append(f"{where}: pavement_z is not a list of numbers")
    for i, d in enumerate(rec.get("doors") or []):
        if not (isinstance(d, dict) and _text(d.get("id")) and _text(d.get("level_id")) and _num(d.get("threshold"))):
            out.append(f"{where}/doors/{i}: needs an id, a level_id and a numeric threshold")
    return out


ELEVATION_SOURCES = ("section", "elevation_drawing", "level_mark", "assumed_default")      # ``building.schema.json`` levels/elevation_source
ELEVATION_INFERENCE_RULES = ("dwg_block_marks", "pitch_between_marks", "elevation_storey_lines", "elevation_storey_lines_agent")   # S13: the drawn elevation's storey lines


def check_elevation_inference(building) -> list:
    """The record of how a level's elevation was gotten (round S11 review, 15 Dec 2026: ``sheets.to_building`` writes it, ``reading_check.
    level_elevation_findings`` and the report read it): per base level ``elevation_source`` (absent or one of ``ELEVATION_SOURCES``),
    ``elevation_rule`` (absent or a text, and never on an assumed default: a default has no drawing that gave it) and ``elevation_inference``
    (absent or ``{inferred: true, rule, note}`` with a rule of ``ELEVATION_INFERENCE_RULES`` and a note that is None or a text)."""
    out = []
    for i, lv in enumerate(building.get("levels") or [] if isinstance(building, dict) else []):
        if not isinstance(lv, dict):
            continue
        where = f"levels/{i} {_id(lv)}"
        src = lv.get("elevation_source")
        if src is not None and src not in ELEVATION_SOURCES:
            out.append(f"{where}: elevation_source {src!r} is not one of {', '.join(ELEVATION_SOURCES)}")
        if "elevation_rule" in lv:
            if not _text(lv["elevation_rule"]):
                out.append(f"{where}: elevation_rule {lv['elevation_rule']!r} is not a text")
            elif src == "assumed_default":
                out.append(f"{where}: elevation_rule {lv['elevation_rule']!r} on an assumed default (no drawing gave the elevation)")
        inf = lv.get("elevation_inference")
        if inf is None:
            continue
        if not isinstance(inf, dict):
            out.append(f"{where}: elevation_inference is {type(inf).__name__}, not a record")
            continue
        if inf.get("inferred") is not True:
            out.append(f"{where}: elevation_inference.inferred {inf.get('inferred')!r} is not true")
        if inf.get("rule") not in ELEVATION_INFERENCE_RULES:
            out.append(f"{where}: elevation_inference.rule {inf.get('rule')!r} is not one of {', '.join(ELEVATION_INFERENCE_RULES)}")
        if inf.get("note") is not None and not _text(inf.get("note")):
            out.append(f"{where}: elevation_inference.note {inf.get('note')!r} is not a text")
    return out


def check_level_marks_refused(building) -> list:
    """``building["level_inference"]["level_marks_refused"]`` (round S11, 15 Dec 2026; written by ``levels.model._level_elevations``,
    read by ``reading_check.level_elevation_findings`` and the report): the floor marks of a level the storeys' order refused, as rows
    with ``level_id`` (a base level of the building), ``mark_ids`` (a list of texts, the marks that lost), numeric ``value`` (what the
    marks read) and ``elevation`` (what the level keeps), ``rule`` ``storey_order``, a ``reason`` and ``kept`` ``elevation``. A refused
    mark is never silent: it is also a ``level_mark_mismatch`` conflict naming the mark and why."""
    li = building.get("level_inference") if isinstance(building, dict) else None
    rows = (li or {}).get("level_marks_refused") if isinstance(li, dict) else None
    if rows is None:
        return []
    where = "level_inference/level_marks_refused"
    if not isinstance(rows, list):
        return [f"{where}: is {type(rows).__name__}, not a list"]
    ids = {lv.get("id") for lv in building.get("levels") or [] if isinstance(lv, dict)}
    out = []
    for i, r in enumerate(rows):
        name = f"{where}/{i}"
        if not isinstance(r, dict):
            out.append(f"{name}: a row is {type(r).__name__}")
            continue
        if r.get("level_id") not in ids:
            out.append(f"{name}: level_id {r.get('level_id')!r} is not a level of the building")
        if not isinstance(r.get("mark_ids"), list) or not all(_text(m) for m in r["mark_ids"]):
            out.append(f"{name}: mark_ids is not a list of mark ids")
        for key in ("value", "elevation"):
            if not _num(r.get(key)):
                out.append(f"{name}: {key} {r.get(key)!r} is not a number")
        if r.get("rule") != "storey_order" or r.get("kept") != "elevation":
            out.append(f"{name}: rule must be storey_order and kept elevation")
        if not _text(r.get("reason")):
            out.append(f"{name}: reason is missing")
    return out


def check_storey_cover(building) -> list:
    """``building["level_inference"]["storey_cover"]`` (merge round M3, 13 Dec 2026; written by ``blender.complete.slabs.storey_cover``,
    rule ``m3_storey_cover``; read by the report and the audit): ``built`` rows (``id``, ``level_id`` and ``above_level_id`` that name
    levels of the building, ``slab`` that names a slab of the building, ``area_m2`` above 0, ``polygon`` a ring, ``covered_by`` a text
    list, ``method`` ``inferred``, a ``reason``, the ``completion`` record that made it) and ``noted`` rows (a part left without a slab:
    ``level_id``, ``area_m2``, ``polygon`` a ring, a ``reason``). A part is never silently dropped: it is built or noted."""
    li = building.get("level_inference") if isinstance(building, dict) else None
    rec = (li or {}).get("storey_cover") if isinstance(li, dict) else None
    if rec is None:
        return []
    where = "level_inference/storey_cover"
    if not isinstance(rec, dict):
        return [f"{where}: a record is {type(rec).__name__}"]
    out = []
    ids = {lv.get("id") for lv in building.get("levels") or [] if isinstance(lv, dict)}
    slabs = {s.get("id") for s in building.get("slabs") or [] if isinstance(s, dict)}
    done = {c.get("id") for c in building.get("completions") or [] if isinstance(c, dict)}
    for key in ("built", "noted"):
        if not isinstance(rec.get(key), list):
            out.append(f"{where}/{key}: is {type(rec.get(key)).__name__}, not a list")
            continue
        for i, row in enumerate(rec[key]):
            name = f"{where}/{key}/{i}"
            if not isinstance(row, dict):
                out.append(f"{name}: a row is {type(row).__name__}")
                continue
            if row.get("level_id") not in ids:
                out.append(f"{name}: level_id {row.get('level_id')!r} is not a level of the building")
            if not _num(row.get("area_m2")) or row["area_m2"] <= 0:
                out.append(f"{name}: area_m2 {row.get('area_m2')!r} is not above 0")
            if not _ring_ok(row.get("polygon")):
                out.append(f"{name}: polygon is not a ring")
            if not _text(row.get("reason")):
                out.append(f"{name}: reason is missing")
            if key == "built":
                if row.get("above_level_id") not in ids:
                    out.append(f"{name}: above_level_id {row.get('above_level_id')!r} is not a level of the building")
                if row.get("slab") not in slabs:
                    out.append(f"{name}: slab {row.get('slab')!r} is not a slab of the building")
                if row.get("method") != "inferred":
                    out.append(f"{name}: a built part is labelled inferred (method {row.get('method')!r})")
                if row.get("completion") not in done:
                    out.append(f"{name}: completion {row.get('completion')!r} is no record of completions")
                if not isinstance(row.get("covered_by"), list) or not all(_text(x) for x in row["covered_by"]):
                    out.append(f"{name}: covered_by is not a list of texts")
    return out


def check_stair_rise(building) -> list:
    """Round S18 (17 Dec 2026): ``stair["rise"]`` of every stair piece (``levels.stair_rise.rise_record``; written by the levels model, read by
    ``shell.plan_stairs`` (a flight of steps is built at ``rise_m`` from ``low``), the stair walk, RC16, the sense checks and the entrance
    planner) and the entrance that takes a flight for its steps. A record has ``kind`` ``storey`` or ``steps``, a positive ``rise_m``, a
    ``rise_source`` (``marks``, ``treads`` or ``storey_height``), ``inferred`` a boolean (never false with a ``storey_height`` source), a
    ``reason`` text, ``evidence`` a list of the ids of level marks of the building. A flight of steps has integer ``risers`` >= 1, ``riser_m``
    = ``rise_m`` / ``risers``, and ``low`` / ``high`` ends (``z`` numbers, ``high`` above ``low``, a ``mark`` that is None or a level mark's
    id); a storey stair has none of ``risers`` / ``riser_m``. ``entrance`` (a flight an outside door's entrance takes) names a door of the
    building whose ``site.entrances`` record has ``drawn_piece`` this piece. ``level_inference.stair_rise`` rows name stair pieces."""
    if not isinstance(building, dict):
        return []
    from wenart.levels import stair_rise as SR
    marks = {m.get("id") for m in building.get("level_marks") or [] if isinstance(m, dict)}
    doors = {o.get("id") for o in building.get("openings") or [] if isinstance(o, dict)}
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    entrances = {e.get("door_id"): e for e in site.get("entrances") or [] if isinstance(e, dict)}
    pieces = {f.get("id") for f in building.get("furniture") or [] if isinstance(f, dict)}
    out = []
    for f in building.get("furniture") or []:
        if not isinstance(f, dict) or f.get("type") != "stair":
            continue
        rec = SR.stair_data(f).get("rise")
        if rec is None:
            continue
        where = f"furniture {_id(f)} stair.rise"
        if not isinstance(rec, dict):
            out.append(f"{where}: is {type(rec).__name__}, not a record")
            continue
        kind = rec.get("kind")
        if kind not in SR.KINDS:
            out.append(f"{where}: kind {kind!r} is not one of {', '.join(SR.KINDS)}")
            continue
        if not _num(rec.get("rise_m")) or rec["rise_m"] <= 0:
            out.append(f"{where}: rise_m {rec.get('rise_m')!r} is not a positive number")
        if rec.get("rise_source") not in SR.RISE_SOURCES:
            out.append(f"{where}: rise_source {rec.get('rise_source')!r} is not one of {', '.join(SR.RISE_SOURCES)}")
        if not isinstance(rec.get("inferred"), bool):
            out.append(f"{where}: inferred {rec.get('inferred')!r} is not a boolean")
        elif rec.get("rise_source") == "storey_height" and rec["inferred"] is not True:
            out.append(f"{where}: a rise from the storey height is inferred, not from documents")
        if not _text(rec.get("reason")):
            out.append(f"{where}: reason is missing")
        ev = rec.get("evidence")
        if not isinstance(ev, list) or any(i not in marks for i in ev):
            out.append(f"{where}: evidence {ev!r} is not a list of level mark ids of the building")
        if kind == "steps":
            n, riser = rec.get("risers"), rec.get("riser_m")
            if not (isinstance(n, int) and not isinstance(n, bool) and n >= 1):
                out.append(f"{where}: a flight of steps needs risers (an integer of 1 or more), got {n!r}")
            elif _num(riser) and _num(rec.get("rise_m")) and abs(riser * n - rec["rise_m"]) > 0.005:
                out.append(f"{where}: riser_m {riser!r} x {n} risers is not rise_m {rec.get('rise_m')!r}")
            lo, hi = rec.get("low"), rec.get("high")
            if not (isinstance(lo, dict) and isinstance(hi, dict) and _num(lo.get("z")) and _num(hi.get("z"))):
                out.append(f"{where}: a flight of steps needs low and high ends with a z each")
            else:
                if hi["z"] <= lo["z"]:
                    out.append(f"{where}: its upper end {hi['z']!r} is not above its lower end {lo['z']!r}")
                for end in (lo, hi):
                    if end.get("mark") is not None and end.get("mark") not in marks:
                        out.append(f"{where}: end mark {end.get('mark')!r} is no level mark of the building")
        elif rec.get("risers") is not None or rec.get("riser_m") is not None:
            out.append(f"{where}: a storey stair has no risers or riser_m (its build decides them)")
        ent = rec.get("entrance")
        if ent is not None:
            if not (isinstance(ent, dict) and ent.get("door_id") in doors and _text(ent.get("reason"))):
                out.append(f"{where}: entrance {ent!r} needs a door of the building and a reason")
            elif kind != "steps":
                out.append(f"{where}: only a flight of steps is an entrance's steps")
            elif (entrances.get(ent["door_id"]) or {}).get("drawn_piece") != f.get("id"):
                out.append(f"{where}: door {ent['door_id']}'s entrance record does not take this flight (drawn_piece)")
    li = building.get("level_inference") if isinstance(building.get("level_inference"), dict) else {}
    for k, row in enumerate(li.get("stair_rise") or []):
        if not (isinstance(row, dict) and row.get("stair") in pieces and row.get("kind") in SR.KINDS and _text(row.get("reason"))):
            out.append(f"level_inference/stair_rise/{k}: needs a stair of the building, a kind and a reason")
    for door, e in entrances.items():
        if e.get("drawn_piece") is not None and e["drawn_piece"] not in pieces:
            out.append(f"site.entrances {door}: drawn_piece {e['drawn_piece']!r} is no piece of the building")
    return out


def check_building(building, live: bool = False) -> list:
    """Every contract above over a building JSON: the levels, the ``adjusted_by_ai`` of every record, the ``drawn_*`` keys
    of every piece, the evidence list of every record and the stair rows a building may carry (``stair_access``). The
    problems name the record and the key; a stage calls ``enforce(check_building(b), ...)`` when it writes. ``live``: a writer's record (``building.save``), so a roof's
    ``legacy`` mark, which only the loader of a stored reading sets, is refused (round S8 pass 3, m5)."""
    if not isinstance(building, dict):
        return ["building: not a record"]
    out = []
    for i, level in enumerate(building.get("levels") or []):
        out += check_level(level, f"levels/{i} {_id(level)}")
        out += check_evidence_list(level, f"levels/{i} {_id(level)}", required=False)
    for key in RECORD_LISTS:
        for i, rec in enumerate(building.get(key) or []):
            if not isinstance(rec, dict):
                out.append(f"{key}/{i}: a record is {type(rec).__name__}")
                continue
            where = f"{key}/{i} {_id(rec)}"
            out += check_adjusted(rec.get("adjusted_by_ai"), where)
            if "made_by" in rec and not (key in ("walls", "openings", "rooms") and _text(rec["made_by"]) and re.match(r"^i\d+_\S+$", rec["made_by"])):
                out.append(f"{where}: made_by {rec['made_by']!r} is not a decision key i<round>_<id> on a wall, opening or room (agent_build.maker_key)")
            if "made_by_alias" in rec and not (key in ("walls", "openings", "rooms") and "made_by" in rec and isinstance(rec["made_by_alias"], list)
                                               and all(_text(x) and re.match(r"^i\d+_\S+$", x) for x in rec["made_by_alias"])):
                out.append(f"{where}: made_by_alias {rec['made_by_alias']!r} is not a list of decision keys next to a made_by (agent_build.made_fields)")
            if key != "levels":
                out += check_evidence_list(rec, f"{key}/{i}", required=key != "decor")
            if key == "furniture":
                out += check_drawn_piece(rec)
    for i, col in enumerate(building.get("columns") or []):
        out += check_column(col, f"columns/{i} {_id(col)}")
    li = building.get("level_inference") if isinstance(building.get("level_inference"), dict) else {}
    out += check_columns_record(li.get("columns"))
    gf = ((li.get("storeys") or {}).get("ground_floor") or {}) if isinstance(li.get("storeys"), dict) else {}
    out += check_ground_cut(gf.get("cut") if isinstance(gf, dict) else None)
    for i, o in enumerate(building.get("openings") or []):
        out += check_moved_opening(o, f"openings/{i} {_id(o)}")
    out += check_street_storey(building)
    out += check_stair_rise(building)
    out += check_level_marks_refused(building)
    out += check_elevation_inference(building)
    out += check_storey_cover(building)
    out += check_page_records(building)
    out += check_outdoor_spaces(building)
    out += check_outdoor_strips(building)
    out += check_blocks(((building.get("level_inference") or {}).get("storeys") or {}).get("blocks"),
                        "level_inference/storeys/blocks")
    out += check_completions(building)
    out += check_roof_decision(building.get("roof"), live=live)
    out += check_agent_completions(building)
    out += check_agent_hulls(building)
    out += check_agent_finding_verdicts(building)
    out += check_agent_removed_walls(building)
    out += check_agent_merged_openings(building)
    out += check_site_entrances(building)
    out += check_agent_completion_skips(building)
    out += check_storey_labels(building)
    out += check_outline_reductions(building)
    out += check_wall_decisions(building)
    out += check_size_tag_bindings(building)
    out += check_elevation_openings(building)
    out += check_elevation_views(building)
    return out


def _ring_problems(ring) -> str:
    """"" for a ring of at least 3 points of two numbers each, else what is wrong."""
    if not isinstance(ring, (list, tuple)) or len(ring) < 3:
        return "a ring needs a list of at least 3 points"
    for pt in ring:
        if not (isinstance(pt, (list, tuple)) and len(pt) >= 2 and _num(pt[0]) and _num(pt[1])):
            return f"a ring point {pt!r} is not two numbers"
    return ""


def check_outline_row(x, where: str, ids=None) -> list:
    """The problems of one ``outline_reductions`` row (round D2; every field a later stage reads): ``room_id``, ``where`` and
    ``reason`` text; ``level`` sliver | part | split; ``dropped_m2`` and ``dropped_share`` numbers; ``second_rooms`` rooms of
    the building (when ``ids`` is given); ``kept_rings`` and ``dropped_rings`` lists of rings (>= 3 points of two numbers),
    ``kept_parts_m2`` as long as ``kept_rings``; ``dropped_parts`` rows with a numeric ``area_m2`` and ``width_m``;
    ``in_dropped_part`` and ``moved`` dicts of list name -> list of ids."""
    if not isinstance(x, dict):
        return [f"{where}: a row is {type(x).__name__}"]
    out = []
    if not _text(x.get("room_id")) or not _text(x.get("where")) or not _text(x.get("reason")):
        out.append(f"{where}: room_id, where and reason must be non-empty text")
    if x.get("level") not in ("sliver", "part", "split"):
        out.append(f"{where}: level {x.get('level')!r} is not sliver, part or split")
    for k in ("dropped_m2", "dropped_share"):
        if not _num(x.get(k)):
            out.append(f"{where}: {k} is not a number")
    rooms = x.get("second_rooms") or []
    if not isinstance(rooms, (list, tuple)):
        out.append(f"{where}: second_rooms is not a list")
        rooms = []
    for rid in rooms:
        if ids is not None and rid not in ids:
            out.append(f"{where}: second room {rid} is not a room of the building")
    for k in ("kept_rings", "dropped_rings"):
        rings = x.get(k)
        if rings is None:
            continue
        if not isinstance(rings, (list, tuple)):
            out.append(f"{where}: {k} is not a list of rings")
            continue
        for i, ring in enumerate(rings):
            why = _ring_problems(ring)
            if why:
                out.append(f"{where}: {k}/{i}: {why}")
    parts = x.get("kept_parts_m2")
    if parts is not None and (not isinstance(parts, (list, tuple)) or not all(_num(v) for v in parts)
                              or (isinstance(x.get("kept_rings"), (list, tuple)) and len(parts) != len(x["kept_rings"]))):
        out.append(f"{where}: kept_parts_m2 must be numbers, one per kept ring")
    dp = x.get("dropped_parts")
    if dp is not None and (not isinstance(dp, (list, tuple)) or not all(
            isinstance(d, dict) and _num(d.get("area_m2")) and _num(d.get("width_m")) for d in dp)):
        out.append(f"{where}: dropped_parts must be rows with a numeric area_m2 and width_m")
    for k in ("in_dropped_part", "moved"):
        v = x.get(k)
        if v is None:
            continue
        if k == "moved" and isinstance(v, dict) and all(isinstance(g, dict) for g in v.values()):
            continue                                  # {second room: {list: [ids]}}
        if not isinstance(v, dict) or not all(isinstance(n, str) and isinstance(g, (list, tuple)) for n, g in v.items()):
            out.append(f"{where}: {k} must be a dict of list name -> list of ids")
    return out


def check_outline_reductions(building) -> list:
    """``building["outline_reductions"]`` (round D2, 14 Dec 2026; ``robust.reduce_room``; readers: the ingest report's
    reading section and ``reading_check.outline_reduction_findings``): every row passes ``check_outline_row``."""
    rows = building.get("outline_reductions")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return ["outline_reductions: not a list"]
    ids = {r.get("id") for r in building.get("rooms") or [] if isinstance(r, dict)}
    out = []
    for i, x in enumerate(rows):
        out += check_outline_row(x, f"outline_reductions/{i}", ids)
    return out


def check_size_tag_binding_row(x, where: str) -> list:
    """One row of ``level_inference.size_tag_bindings`` (round S14, 17 Dec 2026; producer ``tag_binding.bind``; readers: the reading
    agent's packet questions (``questions.size_tag_questions``), the reading check): ``id``, ``level_id``, ``text`` non-empty text;
    ``at`` two numbers; ``stack`` a bool; ``candidates`` a list of ``{opening, distance (at least 0), width_diff (at least 0)}``;
    ``opening`` an opening id (one of the candidates, or an agent's pin) or None; ``margin`` None or a number; ``status`` one of
    ``bound`` | ``doubtful`` | ``width_conflict`` | ``kept_gap`` | ``bay`` (a glazed bay built from the tag) | ``no_opening`` | ``notation``; ``by`` None, ``nearest``, ``leader``
    or ``agent``. A bound, doubtful, width_conflict or kept_gap row names its opening; a no_opening or notation row names none."""
    if not isinstance(x, dict):
        return [f"{where}: a row is {type(x).__name__}"]
    out = []
    for k in ("id", "level_id", "text"):
        if not _text(x.get(k)):
            out.append(f"{where}: {k} must be non-empty text")
    at = x.get("at")
    if not (isinstance(at, (list, tuple)) and len(at) == 2 and all(_num(v) for v in at)):
        out.append(f"{where}: at is not two numbers")
    if not isinstance(x.get("stack"), bool):
        out.append(f"{where}: stack is not a bool")
    cands = x.get("candidates")
    if not isinstance(cands, list):
        out.append(f"{where}: candidates is not a list")
        cands = []
    for j, c in enumerate(cands):
        if not (isinstance(c, dict) and _text(c.get("opening")) and _num(c.get("distance")) and c["distance"] >= 0
                and _num(c.get("width_diff")) and c["width_diff"] >= 0):
            out.append(f"{where}/candidates/{j}: needs opening, distance >= 0 and width_diff >= 0")
    status = x.get("status")
    if status not in ("bound", "doubtful", "width_conflict", "kept_gap", "bay", "no_opening", "notation"):
        out.append(f"{where}: status {status!r} is not one of the verdicts")
    if x.get("margin") is not None and not _num(x.get("margin")):
        out.append(f"{where}: margin is neither None nor a number")
    if x.get("by") not in (None, "nearest", "leader", "agent"):
        out.append(f"{where}: by {x.get('by')!r} is not nearest, leader or agent")
    named = x.get("opening") is not None
    if status in ("bound", "doubtful", "width_conflict", "kept_gap", "bay") and not (named and _text(x.get("opening"))):
        out.append(f"{where}: a {status} row names its opening")
    if status in ("no_opening", "notation") and named:
        out.append(f"{where}: a {status} row names no opening")
    if x.get("leader") is not None and not (isinstance(x["leader"], dict) and _text(x["leader"].get("entity"))):
        out.append(f"{where}: leader names the stroke's entity")
    if x.get("by") == "leader" and not isinstance(x.get("leader"), dict):
        out.append(f"{where}: a leader binding records its stroke")
    if status == "width_conflict" and not isinstance(x.get("conflict"), dict):
        out.append(f"{where}: a width_conflict row carries its conflict record")
    return out


def check_agent_tag_bindings(building) -> list:
    """``level_inference.agent_tag_bindings`` (round S14; written by ``completion`` from the reader's verdicts, read by ``tag_binding.bind``):
    ``{"<level id>:<tag entity>": <opening id> | "notation"}``, every key and value non-empty text."""
    v = ((building.get("level_inference") or {}) if isinstance(building, dict) else {}).get("agent_tag_bindings")
    if v is None:
        return []
    if not isinstance(v, dict):
        return ["level_inference/agent_tag_bindings: not a mapping"]
    return [f"level_inference/agent_tag_bindings/{k}: needs '<level>:<entity>' and an opening id or notation"
            for k, x in v.items() if not (_text(k) and ":" in str(k) and _text(x))]


def check_size_tag_bindings(building) -> list:
    """``level_inference.size_tag_bindings`` (round S14): every row passes ``check_size_tag_binding_row`` and every ``size_from_tag``
    of an opening is a record with a text, a width and a height."""
    out = check_agent_tag_bindings(building)
    rows = ((building.get("level_inference") or {}) if isinstance(building, dict) else {}).get("size_tag_bindings")
    if rows is not None:
        if not isinstance(rows, list):
            out.append("level_inference/size_tag_bindings: not a list")
        else:
            for j, x in enumerate(rows):
                out += check_size_tag_binding_row(x, f"level_inference/size_tag_bindings/{j}")
    for i, o in enumerate((building.get("openings") or []) if isinstance(building, dict) else []):
        sow = o.get("size_over_wall") if isinstance(o, dict) else None
        if sow is not None and not (isinstance(sow, dict) and all(_num(sow.get(k)) for k in ("wall_height", "given_height", "built_height"))
                                    and sow["built_height"] <= sow["wall_height"] + 1e-6):
            out.append(f"openings/{i} {_id(o)}/size_over_wall: needs wall_height, given_height and a built_height within the wall")
        sft = o.get("size_from_tag") if isinstance(o, dict) else None
        if sft is None:
            continue
        w = f"openings/{i} {_id(o)}/size_from_tag"
        if not (isinstance(sft, dict) and _text(sft.get("text")) and _num(sft.get("width")) and _num(sft.get("height"))
                and sft["width"] > 0 and sft["height"] > 0):
            out.append(f"{w}: needs text, width and height (positive numbers)")
    return out


def check_elevation_openings(building) -> list:
    """``level_inference.elevation_openings`` (round S14, 17 Dec 2026; producer ``elevation_sizes.match``): one row per elevation view:
    ``region_id``, ``side``, ``walls`` (a list), ``plan_openings`` (an int), ``calibrated`` (a bool), ``matched`` / ``missing_in_plan``
    / ``not_drawn`` (lists); a matched entry names its ``opening``; a ``missing_in_plan`` entry has a ``kind`` of ``shopfront`` or
    ``opening_missing_in_plan``, a width, and the ``built`` opening id when one was made (or ``removed_by``: the reader's decision that removed it or kept it from being built again). Every ``size_from_elevation`` of an opening
    is a record with a height and a sill (numbers)."""
    out = []
    rows = ((building.get("level_inference") or {}) if isinstance(building, dict) else {}).get("elevation_openings")
    if rows is not None:
        if not isinstance(rows, list):
            return ["level_inference/elevation_openings: not a list"]
        for j, r in enumerate(rows):
            w = f"level_inference/elevation_openings/{j}"
            if not isinstance(r, dict):
                out.append(f"{w}: a row is {type(r).__name__}")
                continue
            if not isinstance(r.get("walls"), list) or not isinstance(r.get("plan_openings"), int) or not isinstance(r.get("calibrated"), bool):
                out.append(f"{w}: needs walls (a list), plan_openings (an int) and calibrated (a bool)")
            for k in ("matched", "missing_in_plan", "not_drawn"):
                if not isinstance(r.get(k), list):
                    out.append(f"{w}: {k} is not a list")
            for m in r.get("matched") if isinstance(r.get("matched"), list) else []:
                if not (isinstance(m, dict) and _text(m.get("opening"))):
                    out.append(f"{w}/matched: an entry names its opening")
            for m in r.get("missing_in_plan") if isinstance(r.get("missing_in_plan"), list) else []:
                if not (isinstance(m, dict) and m.get("kind") in ("shopfront", "opening_missing_in_plan") and _text(m.get("id"))):
                    out.append(f"{w}/missing_in_plan: an entry has an id and the kind shopfront or opening_missing_in_plan")
                elif m.get("built") is None and not _text(m.get("not_built")):
                    out.append(f"{w}/missing_in_plan/{m.get('id')}: an opening not built says why (not_built)")
                rb = m.get("removed_by") if isinstance(m, dict) else None
                if rb is not None and not (isinstance(rb, dict) and _text(rb.get("decision")) and _text(rb.get("reason")) and m.get("built") is None):
                    out.append(f"{w}/missing_in_plan/{m.get('id')}: removed_by is a reader's decision (decision, model, round, reason) and the row built nothing")
    for i, o in enumerate((building.get("openings") or []) if isinstance(building, dict) else []):
        sfe = o.get("size_from_elevation") if isinstance(o, dict) else None
        if sfe is not None and not (isinstance(sfe, dict) and _num(sfe.get("height")) and _num(sfe.get("sill"))):
            out.append(f"openings/{i} {_id(o)}/size_from_elevation: needs height and sill (numbers)")
    return out


def check_elevation_views(building) -> list:
    """``facade.elevations`` (round S14, review R8; producer ``to_building.facade_block``): ``region_id`` is the drawn region's id of
    ``sheets.json`` (never ``<region>.<side>``), ``view`` the side word of one titled view of that region (None for a region of one
    view), ``view_box`` None or four numbers; entries of one region each name their ``view``; ``orientation`` (set by
    ``elevation_sizes``) None or ``{decided_by, guessed (bool)}`` with ``margin`` None or a number."""
    out = []
    elevs = ((building.get("facade") or {}) if isinstance(building, dict) else {}).get("elevations")
    if not isinstance(elevs, list):
        return out
    count: dict = {}
    for e in elevs:
        if isinstance(e, dict):
            count[e.get("region_id")] = count.get(e.get("region_id"), 0) + 1
    for i, e in enumerate(elevs):
        w = f"facade/elevations/{i}"
        if not isinstance(e, dict):
            out.append(f"{w}: an entry is {type(e).__name__}")
            continue
        if not _text(e.get("region_id")):
            out.append(f"{w}: region_id must be non-empty text")
        if e.get("view") is not None and not _text(e.get("view")):
            out.append(f"{w}: view is neither None nor text")
        elif _text(e.get("view")) and str(e.get("region_id")).endswith("." + str(e["view"])):
            out.append(f"{w}: region_id {e.get('region_id')} is a view's id, not the drawn region's")
        if count.get(e.get("region_id"), 0) > 1 and not _text(e.get("view")):
            out.append(f"{w}: region {e.get('region_id')} holds several views: each entry names its view")
        vb = e.get("view_box")
        if vb is not None and not (isinstance(vb, (list, tuple)) and len(vb) == 4 and all(_num(v) for v in vb)):
            out.append(f"{w}: view_box is not four numbers")
        o = e.get("orientation")
        if o is not None and not (isinstance(o, dict) and _text(o.get("decided_by")) and isinstance(o.get("guessed"), bool)
                                  and (o.get("margin") is None or _num(o.get("margin")))):
            out.append(f"{w}: orientation needs decided_by, a bool guessed and a margin that is None or a number")
    return out


def check_wall_decision_row(x, where: str) -> list:
    """One row of ``levels[].wall_decisions`` (round R26-D, 15 Dec 2026; producer ``walls.rebuild_check`` through ``generic.core``;
    readers: ``reading_check.wall_decision_findings``, the ingest report): ``kind`` is ``angled_rebuild``, ``rule`` and ``reason``
    non-empty text, ``decided_by`` is ``code``, ``kept`` a bool that says ``answer`` (``kept`` | ``axis_only``), ``near_axis_walls``
    a count of at least 1, ``length_angled_m``, ``length_axis_m``, ``uncovered_m`` (at least 0; ``loss_share`` is it over ``length_axis_m``),
    ``loss_share``, ``max_loss_share`` numbers (the share between 0
    and 1), ``faces_angled`` and ``faces_axis`` counts. A refused rebuild (``kept`` false) holds a loss over ``max_loss_share`` or
    fewer closed faces than the axis-only walls: no refusal without its measured reason."""
    if not isinstance(x, dict):
        return [f"{where}: a row is {type(x).__name__}"]
    out = []
    if x.get("kind") != "angled_rebuild":
        out.append(f"{where}: kind {x.get('kind')!r} is not angled_rebuild")
    if not _text(x.get("rule")) or not _text(x.get("reason")):
        out.append(f"{where}: rule and reason must be non-empty text")
    if x.get("decided_by") != "code":
        out.append(f"{where}: decided_by {x.get('decided_by')!r} is not code")
    if not isinstance(x.get("kept"), bool):
        out.append(f"{where}: kept is not a bool")
    elif x.get("answer") != ("kept" if x["kept"] else "axis_only"):
        out.append(f"{where}: answer {x.get('answer')!r} does not say kept={x['kept']}")
    n = x.get("near_axis_walls")
    if not (isinstance(n, int) and not isinstance(n, bool) and n >= 1):
        out.append(f"{where}: near_axis_walls is not a count of at least 1")
    for k in ("length_angled_m", "length_axis_m", "uncovered_m", "loss_share", "max_loss_share"):
        if not _num(x.get(k)):
            out.append(f"{where}: {k} is not a number")
    if _num(x.get("uncovered_m")):
        if x["uncovered_m"] < 0.0:
            out.append(f"{where}: uncovered_m {x['uncovered_m']} is negative")
        elif _num(x.get("length_axis_m")) and _num(x.get("loss_share")) and x["length_axis_m"] > 1e-9 \
                and abs(x["uncovered_m"] / x["length_axis_m"] - x["loss_share"]) > 0.002:
            out.append(f"{where}: loss_share {x['loss_share']} is not uncovered_m {x['uncovered_m']} over length_axis_m "
                       f"{x['length_axis_m']}")
    for k in ("loss_share", "max_loss_share"):
        if _num(x.get(k)) and not 0.0 <= x[k] <= 1.0:
            out.append(f"{where}: {k} {x[k]} is not a share between 0 and 1")
    for k in ("faces_angled", "faces_axis"):
        v = x.get(k)
        if not (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            out.append(f"{where}: {k} is not a count")
    if x.get("kept") is False and not out and not (x["loss_share"] > x["max_loss_share"] or x["faces_angled"] < x["faces_axis"]):
        out.append(f"{where}: the rebuild is refused but neither the loss ({x['loss_share']}) is over {x['max_loss_share']} nor the "
                   f"closed faces fall ({x['faces_angled']} against {x['faces_axis']})")
    return out


def check_wall_decisions(building) -> list:
    """``levels[].wall_decisions`` (round R26-D): every row passes ``check_wall_decision_row``."""
    out = []
    for i, lv in enumerate(building.get("levels") or []):
        rows = lv.get("wall_decisions") if isinstance(lv, dict) else None
        if rows is None:
            continue
        if not isinstance(rows, list):
            out.append(f"levels/{i} {_id(lv)}: wall_decisions is not a list")
            continue
        for j, x in enumerate(rows):
            out += check_wall_decision_row(x, f"levels/{i} {_id(lv)}/wall_decisions/{j}")
    return out


def check_agent_hulls(building) -> list:
    """The hull closures the reasoning reader's accepted ``hull_wall`` completion made (round S6, ``wenart.ingest.agent_hull``; read by the build's
    report, the audit and the next round's packet): the ``completions`` rows with ``by: reading_agent`` name the ``decision`` (its id), the ``round`` (an
    integer) and the ``model`` key, and every wall they list in ``items`` stands in ``walls`` with a ``made_by`` key (the maker) and an evidence entry of
    the rule ``reading_agent_hull``."""
    out = []
    walls = {w.get("id"): w for w in building.get("walls") or [] if isinstance(w, dict)}
    for i, rec in enumerate(building.get("completions") or []):
        if not (isinstance(rec, dict) and rec.get("by") == "reading_agent"):
            continue
        where = f"completions/{i} {_id(rec)}"
        if not _text(rec.get("decision")):
            out.append(f"{where}: a hull the reader made names its decision")
        if not (isinstance(rec.get("round"), int) and not isinstance(rec.get("round"), bool)):
            out.append(f"{where}: round is {rec.get('round')!r}, not an integer")
        if "model" not in rec:
            out.append(f"{where}: the model key is missing (None is allowed: a measure in memory)")
        for wid in rec.get("items") or []:
            w = walls.get(wid)
            if w is None:
                out.append(f"{where}: the wall {wid} it made is not in walls")
            elif not any(isinstance(e, dict) and e.get("rule") == "reading_agent_hull" for e in w.get("evidence") or []):
                out.append(f"{where}: the wall {wid} carries no evidence of the rule reading_agent_hull")
            elif not _text(w.get("made_by")):
                out.append(f"{where}: the wall {wid} names no maker (made_by)")
    return out


def check_agent_completions(building) -> list:
    """``building["agent_completions"]`` (round R1/R2, ``agent_reading.keep_completions``; read by ``complete.slabs.agent_slabs``,
    ``complete.stairs`` and ``complete.landings``): rows of ``action`` ``slab`` or ``none`` (a ``target`` room or level) and
    ``veto_completion`` (``kinds`` and ``stairs`` / ``doors``), each with an ``id`` used once."""
    rows = building.get("agent_completions")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return [f"agent_completions: is {type(rows).__name__}, not a list"]
    out, seen = [], set()
    for i, row in enumerate(rows):
        where = f"agent_completions/{i}"
        if not isinstance(row, dict):
            out.append(f"{where}: not a record")
            continue
        if not _text(row.get("id")) or row["id"] in seen:
            out.append(f"{where}: id is missing or used twice")
        seen.add(row.get("id"))
        if row.get("action") not in ("slab", "none", "veto_completion"):
            out.append(f"{where}: action {row.get('action')!r} is none of slab, none, veto_completion")
        elif row["action"] == "veto_completion":
            if not (isinstance(row.get("kinds"), list) and row["kinds"]):
                out.append(f"{where}: a veto_completion row has no kinds")
            if not (row.get("stairs") or row.get("doors")):
                out.append(f"{where}: a veto_completion row names no stair or door")
        elif not _text(row.get("target")):
            out.append(f"{where}: target is missing")
    return out


def _rgb3(v) -> bool:
    return isinstance(v, (list, tuple)) and len(v) == 3 and all(_num(c) and c > 0 for c in v)


def check_white_balance_project(rec, where: str = "white_balance_project", require_decision: bool = True) -> list:
    """The render manifest's ``white_balance_project`` record (looks round L1, 13 Dec 2026; written by
    ``render.Look.lock_project_whitepoint``, read by ``render.load_project_whitepoint`` /
    ``previous_whitepoint_usable`` of the next render, by ``Look._view_white`` and by ``run/ab.py``): ``whitepoint`` is
    None or three positive numbers; ``source`` is text; a record that took the interior meter lists its
    ``candidates`` with the ``rejected`` reason (None or text) and says in ``decision`` which camera set the white
    point and why; ``exterior_daylight`` (the white point of the scene's own daylight that every view under the exterior
    sky takes) is None or has ``whitepoint`` (three positive numbers) and ``source`` text; ``exterior_daylight_views``
    (written with the manifest) is None or a list of names. A stored record that breaks this is metered again, not
    reused (``render.previous_whitepoint_usable``; with ``require_decision`` False, because a record of an older run has no
    ``decision`` to ask for: a record the code writes now always has one, the reuse branch included)."""
    if not isinstance(rec, dict):
        return [f"{where}: is {type(rec).__name__}, not a record"]
    out = []
    if rec.get("whitepoint") is not None and not _rgb3(rec["whitepoint"]):
        out.append(f"{where}: whitepoint {rec.get('whitepoint')!r} is not three positive numbers")
    if not _text(rec.get("source")):
        out.append(f"{where}: source is missing")
    if "candidates" in rec:
        rows = rec["candidates"]
        if not isinstance(rows, list):
            out.append(f"{where}: candidates is not a list")
        else:
            for i, c in enumerate(rows):
                if not isinstance(c, dict) or not _text(c.get("camera")):
                    out.append(f"{where}/candidates/{i}: no camera")
                elif "rejected" in c and c["rejected"] is not None and not _text(c["rejected"]):
                    out.append(f"{where}/candidates/{i}: rejected is not a reason text")
        if require_decision and rec.get("daylight_only") and not _text(rec.get("decision")):
            out.append(f"{where}: a metered record has no decision (which camera set the white point and why)")
    day = rec.get("exterior_daylight")
    if day is not None:
        if not isinstance(day, dict) or not _rgb3(day.get("whitepoint")) or not _text(day.get("source")):
            out.append(f"{where}/exterior_daylight: needs whitepoint (three positive numbers) and source text")
    views = rec.get("exterior_daylight_views")
    if views is not None and not (isinstance(views, list) and all(_text(v) for v in views)):
        out.append(f"{where}/exterior_daylight_views: is not a list of view names")
    return out


# ---------------------------------------------------------------------------------------------------- looks round L4 (13 Dec 2026)
SLOT_ROLES = ("glass", "frame", "hardware", "kept")


def check_library_slots(slots, where: str = "library_model") -> list:
    """The ``slots`` of a library window or door's ``library_model`` record (``opening_build.slot_report``, written by the build
    into the scene manifest's objects; read by the review of the run, the coordinator's measurement of which slots a rule changes:
    no stage reads them): one row per material slot with a
    non-empty ``slot`` name, a ``role`` of ``SLOT_ROLES``, ``repainted`` a bool and a non-empty ``reason``. A slot repainted is
    never ``glass`` or ``hardware``."""
    if not isinstance(slots, list) or not slots:
        return [f"{where}: slots is not a non-empty list"]
    out = []
    for i, s in enumerate(slots):
        w = f"{where}/slots/{i}"
        if not isinstance(s, dict):
            out.append(f"{w}: not a record")
            continue
        if not isinstance(s.get("slot"), str):
            out.append(f"{w}: slot name is not text")
        if s.get("role") not in SLOT_ROLES:
            out.append(f"{w}: role {s.get('role')!r} is none of {', '.join(SLOT_ROLES)}")
        if not isinstance(s.get("repainted"), bool):
            out.append(f"{w}: repainted is not a bool")
        elif s["repainted"] and s.get("role") != "frame":
            out.append(f"{w}: a {s.get('role')} slot is repainted")
        if not _text(s.get("reason")):
            out.append(f"{w}: no reason")
    return out


def check_exposed_roof(rec, where: Optional[str] = None) -> list:
    """One piece of ``exposed_roof.plan`` (read by ``exposed_roof.build``/``parts`` and the scene manifest's
    ``whole_building.exposed_roofs``): ``id``, ``slab_id``, ``level_id``, ``below_level_id`` text, ``z_top`` and ``area_m2`` > 0
    numbers, ``parapet_m`` a number >= 0, ``polygon`` a ring of at least three points, ``holes`` a list of rings, ``inferred``
    True and a ``reason``; ``free_edges`` (the lines the parapet stands on, each of at least two points) and ``subtracted``
    (the ids of the outdoor spaces taken out) are lists."""
    w = where or f"exposed_roof {_id(rec)}"
    if not isinstance(rec, dict):
        return [f"{w}: not a record"]
    out = [f"{w}: {k} is not text" for k in ("id", "slab_id", "level_id", "below_level_id") if not _text(rec.get(k))]
    if not _num(rec.get("z_top")):
        out.append(f"{w}: z_top is not a number")
    if not (_num(rec.get("area_m2")) and rec["area_m2"] > 0):
        out.append(f"{w}: area_m2 is not a positive number")
    if not (_num(rec.get("parapet_m")) and rec["parapet_m"] >= 0):
        out.append(f"{w}: parapet_m is not a number >= 0")
    ring = rec.get("polygon")
    if not (isinstance(ring, list) and len(ring) >= 3 and all(isinstance(p, (list, tuple)) and len(p) >= 2 for p in ring)):
        out.append(f"{w}: polygon is not a ring of at least three points")
    if not isinstance(rec.get("holes"), list):
        out.append(f"{w}: holes is not a list")
    edges = rec.get("free_edges")
    if not (isinstance(edges, list) and all(isinstance(e, list) and len(e) >= 2 for e in edges)):
        out.append(f"{w}: free_edges is not a list of lines of at least two points")
    if not (isinstance(rec.get("subtracted"), list) and all(isinstance(x, str) for x in rec["subtracted"])):
        out.append(f"{w}: subtracted is not a list of ids")
    if rec.get("inferred") is not True:
        out.append(f"{w}: inferred is not True (the documents draw no roof of a lower storey)")
    if not _text(rec.get("reason")):
        out.append(f"{w}: no reason")
    return out


def check_upper_storey(rec, where: str = "upper_storey") -> list:
    """The decision of ``facade.upper_storey`` (read by ``facade.scheme_faces``, the build's ``assumed`` and Argus U26): ``level_id``
    text, ``clad`` a bool, ``reason`` text; ``measured`` is True when the outlines were compared (then ``iou`` and ``setback_m`` are
    numbers)."""
    if not isinstance(rec, dict):
        return [f"{where}: not a record"]
    out = []
    if not _text(rec.get("level_id")):
        out.append(f"{where}: level_id is not text")
    if not isinstance(rec.get("clad"), bool):
        out.append(f"{where}: clad is not a bool")
    if not _text(rec.get("reason")):
        out.append(f"{where}: no reason")
    if rec.get("measured") is True:
        for k in ("iou", "setback_m"):
            if not _num(rec.get(k)):
                out.append(f"{where}: {k} is not a number although the outlines were measured")
    return out


# ---------------------------------------------------------------------------------------------------- exterior sun (looks round L2)
SUN_VIEW_STATUSES = ("sunlit", "shaded", "into_sun", "dropped", "refused_composition")   # the last: looks round L6 (review 1)


def check_exterior_sun(rec) -> list:
    """``whole_building["exterior_sun"]`` of the scene manifest (looks round L2, 13 Dec 2026; written by
    ``build.main`` from ``exterior.plan_exterior(log=...)``, read by the inspector, ``wenart.agent.inspector.exterior_sun``,
    which lists one line per kept view in ``orchestrator/inspector.md``): the ``sun`` (``azimuth_deg``
    in the building frame, ``elevation_deg``, a unit ``direction`` of three numbers), the ``thresholds``, the main facade
    the views were framed on (``main_facade.axis``), every candidate view (``candidate`` text, ``status`` one of
    ``SUN_VIEW_STATUSES`` (``refused_composition``: every place refused by the composition rule), ``outcome`` a non-empty text; a candidate that was not dropped also its ``offset_deg`` and
    ``sunlit_share``) and, per kept view, the ``kept`` decision text; optional: ``notes`` (texts: a fixed view that is shaded beyond the allowance), ``elapsed_s`` and
    ``candidates_planned`` (numbers); looks round L9: ``daylight`` (the planner's hour search: ``latitude_deg``, ``north_turn_deg``,
    ``frame_offset_deg``, ``views_searched``, ``hours_measured``, ``max_hours`` numbers, ``kept`` {camera: hour, clock, sunlit_share, status,
    project_sun_share} and ``lost`` {slot: the best hour tried}). An empty record (no sun: the set was chosen as
    before) holds."""
    if rec in (None, {}):
        return []
    if not isinstance(rec, dict):
        return [f"exterior_sun: is {type(rec).__name__}, not a record"]
    out = []
    sun = rec.get("sun")
    if not isinstance(sun, dict) or not _num(sun.get("azimuth_deg")) or not _num(sun.get("elevation_deg")):
        out.append("exterior_sun: sun needs azimuth_deg and elevation_deg as numbers")
    elif not (isinstance(sun.get("direction"), list) and len(sun["direction"]) == 3 and all(_num(c) for c in sun["direction"])):
        out.append("exterior_sun: sun.direction is not three numbers")
    th = rec.get("thresholds")
    if not isinstance(th, dict) or not all(_num(th.get(k)) for k in ("min_offset_deg", "sunlit_min_share", "shaded_views_max")):
        out.append("exterior_sun: thresholds needs min_offset_deg, sunlit_min_share and shaded_views_max as numbers")
    if not isinstance(rec.get("main_facade"), dict) or not _text(rec["main_facade"].get("axis")):
        out.append("exterior_sun: main_facade.axis is missing")
    cands = rec.get("candidates")
    if not isinstance(cands, list):
        out.append("exterior_sun: candidates is not a list")
        cands = []
    for i, c in enumerate(cands):
        where = f"exterior_sun candidates/{i}"
        if not isinstance(c, dict):
            out.append(f"{where}: not a record")
            continue
        if not _text(c.get("candidate")):
            out.append(f"{where}: candidate is missing")
        if c.get("status") not in SUN_VIEW_STATUSES:
            out.append(f"{where} {c.get('candidate')}: status {c.get('status')!r} is none of {', '.join(SUN_VIEW_STATUSES)}")
        elif c["status"] not in ("dropped", "refused_composition") and not (_num(c.get("offset_deg")) and _num(c.get("sunlit_share"))):
            out.append(f"{where} {c.get('candidate')}: offset_deg and sunlit_share are missing")
        if not _text(c.get("outcome")):
            out.append(f"{where} {c.get('candidate')}: outcome (why it was kept or not) is missing")
    kept = rec.get("kept")
    if not isinstance(kept, dict) or not all(_text(k) and _text(v) for k, v in kept.items()):
        out.append("exterior_sun: kept is not {camera name: decision text}")
    notes = rec.get("notes")
    if notes is not None and not (isinstance(notes, list) and all(_text(t) for t in notes)):
        out.append("exterior_sun: notes is not a list of texts")
    for key in ("elapsed_s", "candidates_planned", "sun_before_turn"):
        if rec.get(key) is not None and not _num(rec[key]):
            out.append(f"exterior_sun: {key} is not a number")
    # looks round L5: after a turn of the sun ``views_after_turn`` = {camera name: {offset_deg, sunlit_share, status}}
    after = rec.get("views_after_turn")
    if after is not None:
        if not isinstance(after, dict):
            out.append("exterior_sun: views_after_turn is not {camera name: record}")
        else:
            for name, v in after.items():
                if not (isinstance(v, dict) and _num(v.get("offset_deg")) and _num(v.get("sunlit_share"))
                        and v.get("status") in SUN_VIEW_STATUSES):
                    out.append(f"exterior_sun views_after_turn/{name}: offset_deg and sunlit_share need numbers, status one of "
                               f"{', '.join(SUN_VIEW_STATUSES)}")
    day = rec.get("daylight")                     # looks round L9: the planner's hour search
    if day is not None:
        if not isinstance(day, dict):
            out.append("exterior_sun: daylight is not a record")
        else:
            for key in ("latitude_deg", "north_turn_deg", "frame_offset_deg", "views_searched", "hours_measured", "max_hours"):
                if not _num(day.get(key)):
                    out.append(f"exterior_sun daylight: {key} is not a number")
            for i, ps_ in enumerate(day.get("passes") or []):          # the second pass at another turn (``exterior.plan_exterior``)
                if not (isinstance(ps_, dict) and all(_num(ps_.get(k)) for k in ("views", "with_hour", "feasible", "turn_deg"))
                        and isinstance(ps_.get("kept"), bool)):
                    out.append(f"exterior_sun daylight passes/{i}: views, with_hour, feasible, turn_deg need numbers and kept a bool")
            for name, v in (day.get("kept") or {}).items():
                if not (isinstance(v, dict) and _num(v.get("hour")) and _num(v.get("sunlit_share")) and _text(v.get("clock"))
                        and v.get("status") in SUN_VIEW_STATUSES):
                    out.append(f"exterior_sun daylight kept/{name}: hour and sunlit_share need numbers, clock text, status one of "
                               f"{', '.join(SUN_VIEW_STATUSES)}")
                elif v.get("project_sun_share") is not None and not _num(v["project_sun_share"]):
                    out.append(f"exterior_sun daylight kept/{name}: project_sun_share is not a number")
            for name, v in (day.get("lost") or {}).items():
                out += check_best_hour_tried(v, f"exterior_sun daylight lost/{name}")
    return out


def check_best_hour_tried(rec, where: str = "best_hour_tried") -> list:
    """``best_hour_tried`` of a slot the exterior planner dropped for shade (looks round L9; on the dropped camera record, in the
    ``exterior_views_short`` finding's rows and in ``exterior_sun.daylight.lost``): the best of the slot's candidate places over every
    hour measured: ``hour`` and ``sunlit_share`` numbers, ``clock`` and ``candidate`` text, ``status``, and (``places``,
    ``hours_measured``) counts."""
    if not isinstance(rec, dict):
        return [f"{where}: not a record"]
    out = [f"{where}: {k} is not a number" for k in ("hour", "sunlit_share") if not _num(rec.get(k))]
    out += [f"{where}: {k} is not text" for k in ("clock", "candidate") if not _text(rec.get(k))]
    out += [f"{where}: {k} is not a number" for k in ("places", "hours_measured") if rec.get(k) is not None and not _num(rec[k])]
    return out


def check_exterior_views_finding(rec) -> list:
    """The ``exterior_views_short`` finding (``exterior.exterior_views_finding``, ``whole_building["exterior_views"]``; None holds):
    ``kind``, ``views`` and ``min`` (numbers), ``reason`` (text) and ``dropped``, one row per dropped view with ``name`` and ``why``
    text, ``neighbour_tries`` a number and ``best_hour_tried`` None (the view was not lost to the sun's hours: the old path, a
    composition refusal) or a valid ``check_best_hour_tried`` record (looks round L9)."""
    if rec is None:
        return []
    if not isinstance(rec, dict) or rec.get("kind") != "exterior_views_short":
        return ["exterior_views: not an exterior_views_short record"]
    out = [f"exterior_views: {k} is not a number" for k in ("views", "min") if not _num(rec.get(k))]
    if not _text(rec.get("reason")):
        out.append("exterior_views: reason is not text")
    rows = rec.get("dropped")
    if not isinstance(rows, list):
        return out + ["exterior_views: dropped is not a list"]
    for i, r in enumerate(rows):
        if not (isinstance(r, dict) and _text(r.get("name")) and _text(r.get("why"))):
            out.append(f"exterior_views dropped/{i}: name and why need text")
            continue
        if r.get("best_hour_tried") is not None:
            out += check_best_hour_tried(r["best_hour_tried"], f"exterior_views dropped/{r['name']} best_hour_tried")
    return out


def check_sun_hour(rec, where: str = "sun_hour") -> list:
    """``plan["sun_hour"]`` of an exterior view (looks round L9, 17 Dec 2026; written by ``exterior.sun_hour_search`` in
    ``plan_exterior``, read by ``build.apply_daylight`` which takes its ``hour`` as the first try and its ``north_turn_deg`` as the
    project's sun-path turn): ``hour``, ``azimuth_deg``, ``elevation_deg`` (building frame), ``compass_azimuth_deg``,
    ``behind_deg``, ``sunlit_share``, ``frame_offset_deg`` and ``north_turn_deg`` numbers, ``clock`` and ``rule`` text, ``status``
    one of ``sunlit`` / ``shaded`` / ``into_sun``, ``tried`` the rows measured (each ``hour``, ``clock``, ``status``), ``project_sun``
    None or the view's record under the project sun (``sunlit_share``, ``status``), and ``inferred`` True."""
    if not isinstance(rec, dict):
        return [f"{where}: not a record"]
    out = [f"{where}: {k} is not a number" for k in ("hour", "azimuth_deg", "elevation_deg", "compass_azimuth_deg", "behind_deg",
                                                     "sunlit_share", "frame_offset_deg", "north_turn_deg") if not _num(rec.get(k))]
    out += [f"{where}: {k} is not text" for k in ("clock", "rule") if not _text(rec.get(k))]
    if rec.get("status") not in ("sunlit", "shaded", "into_sun"):
        out.append(f"{where}: status {rec.get('status')!r} is none of sunlit, shaded, into_sun")
    tried = rec.get("tried")
    if not (isinstance(tried, list) and tried and all(isinstance(r, dict) and _num(r.get("hour")) and _text(r.get("clock"))
                                                       and r.get("status") in ("sunlit", "shaded", "into_sun") for r in tried)):
        out.append(f"{where}: tried is not a list of rows with hour, clock and status")
    ps = rec.get("project_sun")
    if ps is not None and not (isinstance(ps, dict) and _num(ps.get("sunlit_share")) and ps.get("status") in ("sunlit", "shaded", "into_sun")):
        out.append(f"{where}: project_sun needs sunlit_share and a status")
    if rec.get("inferred") is not True:
        out.append(f"{where}: inferred is not True (the documents draw no hour)")
    return out


# --------------------------------------------------------------------------
# Looks round L5 (14 Dec 2026): the exterior light (sky class, sun, haze), written by build.main, read by render.py
# --------------------------------------------------------------------------

def _is_bool(v) -> bool:
    return isinstance(v, bool)


def _check_modelling_views(views, where: str) -> list:
    out = []
    if not isinstance(views, dict):
        return [f"{where}: views is not {{camera name: modelling record}}"]
    for name, v in views.items():
        if not (isinstance(v, dict) and _is_bool(v.get("ok")) and _num(v.get("modelled_share"))
                and _is_bool(v.get("camera_side")) and isinstance(v.get("facades"), list)):
            out.append(f"{where} views/{name}: needs ok and camera_side as booleans, modelled_share as a number and facades as a list")
    return out


def _check_daylight_view(name: str, v, where: str) -> list:
    """One view of a daylight record (looks round L7): ``sun`` (``azimuth_deg``, ``elevation_deg`` numbers, ``hour`` number, ``clock``
    text), ``feasible`` boolean, ``decided_by`` ``"code"``, ``inferred`` True, the ``hour`` record's ``rule`` text, a ``note`` text
    where the hour is not feasible, and ``sky`` (when present: ``candidates`` a list whose entries have ``hdri`` text,
    ``rotation_deg`` and ``score`` numbers, ``consistent`` boolean)."""
    out = []
    if not isinstance(v, dict):
        return [f"{where} daylight/{name}: is not a record"]
    sun = v.get("sun")
    held = isinstance(v.get("hour"), dict) and bool(v["hour"].get("fallback") == "north_drawn" or (
        v["hour"].get("fallback") == "refused" and isinstance(sun, dict) and sun.get("hour") is None))
    if not (isinstance(sun, dict) and _num(sun.get("azimuth_deg")) and _num(sun.get("elevation_deg"))
            and (_num(sun.get("hour")) or (held and sun.get("hour") is None)) and _text(sun.get("clock"))):
        out.append(f"{where} daylight/{name}: sun needs azimuth_deg, elevation_deg and hour (numbers; hour None only where round L5's "
                   f"sun is kept) and clock (text)")
    if not _is_bool(v.get("feasible")):
        out.append(f"{where} daylight/{name}: feasible is not a boolean")
    if v.get("decided_by") != "code" or v.get("inferred") is not True:
        out.append(f"{where} daylight/{name}: needs decided_by 'code' and inferred True")
    hour = v.get("hour")
    if not (isinstance(hour, dict) and _text(hour.get("rule"))):
        out.append(f"{where} daylight/{name}: hour needs a rule (text)")
    else:
        if hour.get("planned") is not None and not _is_bool(hour["planned"]):
            out.append(f"{where} daylight/{name}: hour.planned is not a boolean")
        if hour.get("planned_note") is not None and not (_text(hour["planned_note"]) and _text(hour.get("note"))):
            out.append(f"{where} daylight/{name}: a planned_note (the planner's hour was not taken, or is kept as measured) is text and is in the note")
        if (v.get("feasible") is False or hour.get("fallback")) and not _text(hour.get("note")):
            out.append(f"{where} daylight/{name}: an hour that does not put the sun behind the camera, or a fallback (round L5's sun kept, "
                       f"the next hour, every hour refused), needs a note (text)")
    sky = v.get("sky")
    if sky is not None:
        cands = sky.get("candidates") if isinstance(sky, dict) else None
        if not isinstance(cands, list) or not all(isinstance(c, dict) and _text(c.get("hdri")) and _num(c.get("rotation_deg"))
                                                  and _num(c.get("score")) and _is_bool(c.get("consistent")) for c in cands):
            out.append(f"{where} daylight/{name}: sky.candidates needs hdri (text), rotation_deg and score (numbers) and consistent "
                       f"(boolean) per entry")
    return out


def _check_daylight(rec, where: str, with_views: bool = True) -> list:
    """The ``daylight`` record of the exterior light (looks round L7; ``build.apply_daylight``): ``enabled`` and ``applied``
    booleans, ``reason`` text, ``inferred`` True; when applied: ``latitude_deg``, ``declination_deg`` and ``north_turn_deg``
    numbers, ``north_drawn`` boolean and ``views`` ({camera name: ``_check_daylight_view``}, unless ``with_views`` is False: the
    scene record keeps each view's record in its own ``views``); not applied: no views."""
    if rec is None:
        return []
    if not isinstance(rec, dict):
        return [f"{where}: daylight is not a record"]
    out = []
    if not (_is_bool(rec.get("enabled")) and _is_bool(rec.get("applied")) and _text(rec.get("reason"))):
        out.append(f"{where}: daylight needs enabled and applied (booleans) and reason (text)")
    if rec.get("inferred") is not True:
        out.append(f"{where}: daylight.inferred must be True")
    if rec.get("applied") is True:
        for key in ("latitude_deg", "declination_deg", "north_turn_deg"):
            if not _num(rec.get(key)):
                out.append(f"{where}: daylight.{key} is not a number")
        if not _is_bool(rec.get("north_drawn")):
            out.append(f"{where}: daylight.north_drawn is not a boolean")
        views = rec.get("views")
        if not with_views:
            pass                                   # the scene record keeps the views in its own ``views``
        elif not isinstance(views, dict):
            out.append(f"{where}: daylight.views is not {{camera name: record}}")
        else:
            for n, v in views.items():
                out += _check_daylight_view(n, v, where)
    return out


def check_daylight_applied(rec) -> list:
    """The ``exterior_light.daylight_applied`` of a view of the render manifest (looks round L7, review F11; written by
    ``render.RenderRun.render``, read by ``report.final.daylight_views``): ``candidate`` an integer, ``hdri`` text or None,
    ``rotation_deg`` a number or None, ``measured`` a record, ``meter`` (``ok`` boolean, ``reason`` text), ``tries`` a non-empty list
    (each ``try`` and ``candidate`` integers, ``score`` number, ``meter`` record), ``chosen_try`` the number of one of them,
    ``max_tries`` an integer, ``decided_by`` ``"code"``, ``inferred`` True."""
    if not isinstance(rec, dict):
        return ["daylight_applied: is not a record"]
    out = []
    if not isinstance(rec.get("candidate"), int) or isinstance(rec.get("candidate"), bool):
        out.append("daylight_applied: candidate is not an integer")
    if not ((rec.get("hdri") is None or _text(rec["hdri"])) and (rec.get("rotation_deg") is None or _num(rec["rotation_deg"]))):
        out.append("daylight_applied: hdri needs text or None and rotation_deg a number or None")
    meter = rec.get("meter")
    if not (isinstance(meter, dict) and _is_bool(meter.get("ok")) and _text(meter.get("reason"))):
        out.append("daylight_applied: meter needs ok (boolean) and reason (text)")
    tries = rec.get("tries")
    if not (isinstance(tries, list) and tries and all(isinstance(t, dict) and isinstance(t.get("try"), int) and _num(t.get("score"))
                                                     and isinstance(t.get("meter"), dict) for t in tries)):
        out.append("daylight_applied: tries needs a non-empty list of records with try (integer), score (number) and meter")
    elif rec.get("chosen_try") not in [t["try"] for t in tries]:
        out.append("daylight_applied: chosen_try is not one of the tries")
    if rec.get("decided_by") != "code" or rec.get("inferred") is not True or not isinstance(rec.get("max_tries"), int):
        out.append("daylight_applied: needs decided_by 'code', inferred True and max_tries (integer)")
    return out


def check_exterior_light(rec) -> list:
    """``whole_building["exterior_light"]`` of the scene manifest (looks round L5; written by ``build.main`` from
    ``build.apply_sun_elevation`` and ``build.apply_sun_modelling``, the source of the per-view ``exterior_light`` of the render
    manifest; not the scene manifest's ``exterior_looks``, the facade claddings): ``inferred`` True when set; ``elevation``
    (``sunny.sun_elevation``: ``elevation_deg`` number, ``changed`` boolean, ``reason`` text); ``sun`` (``azimuth_deg`` and
    ``elevation_deg`` numbers); ``turn`` (``turned`` and ``accepted`` booleans, ``from_deg`` and ``max_turn_deg`` numbers, ``reason``
    text, ``refused`` a list); ``north_drawn`` and ``agent_sun`` booleans; ``views`` ({camera name: ``ok``, ``camera_side``,
    ``modelled_share``, ``facades``}); ``ok_views`` a list of texts. An empty record (no sun, no exterior view) holds."""
    if rec in (None, {}):
        return []
    if not isinstance(rec, dict):
        return [f"exterior_light: is {type(rec).__name__}, not a record"]
    out = []
    el = rec.get("elevation")
    if el is not None and not (isinstance(el, dict) and _num(el.get("elevation_deg")) and _is_bool(el.get("changed"))
                               and _text(el.get("reason"))):
        out.append("exterior_light: elevation needs elevation_deg (number), changed (boolean) and reason (text)")
    if "sun" in rec:
        sun = rec["sun"]
        if not (isinstance(sun, dict) and _num(sun.get("azimuth_deg")) and _num(sun.get("elevation_deg"))):
            out.append("exterior_light: sun needs azimuth_deg and elevation_deg as numbers")
        turn = rec.get("turn")
        if not (isinstance(turn, dict) and _is_bool(turn.get("turned")) and _is_bool(turn.get("accepted"))
                and _num(turn.get("from_deg")) and _num(turn.get("max_turn_deg")) and _text(turn.get("reason"))
                and isinstance(turn.get("refused"), list)):
            out.append("exterior_light: turn needs turned and accepted (booleans), from_deg and max_turn_deg (numbers), "
                       "reason (text) and refused (a list)")
        for key in ("north_drawn", "agent_sun"):
            if not _is_bool(rec.get(key)):
                out.append(f"exterior_light: {key} is not a boolean")
        out += _check_modelling_views(rec.get("views"), "exterior_light")
        if not (isinstance(rec.get("ok_views"), list) and all(_text(n) for n in rec["ok_views"])):
            out.append("exterior_light: ok_views is not a list of camera names")
    out += _check_daylight(rec.get("daylight"), "exterior_light")        # looks round L7
    if rec.get("inferred") is not None and rec["inferred"] is not True:
        out.append("exterior_light: inferred must be True (the sun and the sky are inferred)")
    return out


def check_exterior_light_record(rec) -> list:
    """The build's per-scene record of the exterior light, stored as the scene property ``wenart_exterior_light`` (JSON) and read
    by ``render.exterior_light_for`` into the ``exterior_light`` of every exterior view of the render manifest (looks round L5):
    ``sky`` (``hdri`` the wanted pure sky or None, ``shown`` the sky the camera sees, ``class`` text or None, ``used`` boolean,
    ``reason`` text), ``sun`` (``inferred`` True, ``azimuth_deg``/``elevation_deg`` numbers when a sun is set, ``turn`` a record or
    None), ``views`` ({camera name: modelling record}), ``haze`` (``density_per_m`` > 0, ``reach_m`` > 0 and
    ``transmittance_over_reach`` between 0 and 1) and ``inferred`` True."""
    if not isinstance(rec, dict):
        return [f"exterior_light record: is {type(rec).__name__}, not a record"]
    out = []
    sky = rec.get("sky")
    if not (isinstance(sky, dict) and _text(sky.get("shown")) and _is_bool(sky.get("used")) and _text(sky.get("reason"))
            and (sky.get("hdri") is None or _text(sky["hdri"])) and (sky.get("class") is None or _text(sky["class"]))):
        out.append("exterior_light record: sky needs shown and reason (texts), used (boolean), hdri and class (text or None)")
    sun = rec.get("sun")
    if not isinstance(sun, dict) or sun.get("inferred") is not True:
        out.append("exterior_light record: sun is not an inferred record")
    else:
        for key in ("azimuth_deg", "elevation_deg"):
            if sun.get(key) is not None and not _num(sun[key]):
                out.append(f"exterior_light record: sun.{key} is not a number")
    out += _check_modelling_views(rec.get("views"), "exterior_light record")
    for n, v in (rec.get("views") or {}).items():             # looks round L7: each view's hour and sky candidates
        if isinstance(v, dict) and v.get("daylight") is not None:
            out += _check_daylight_view(n, v["daylight"], "exterior_light record")
    day = rec.get("daylight")
    if day is not None:
        out += _check_daylight(day, "exterior_light record", with_views=False)
    haze = rec.get("haze")
    if not (isinstance(haze, dict) and _num(haze.get("density_per_m")) and haze["density_per_m"] > 0
            and _num(haze.get("reach_m")) and haze["reach_m"] > 0 and _num(haze.get("transmittance_over_reach"))
            and 0 < haze["transmittance_over_reach"] < 1):
        out.append("exterior_light record: haze needs density_per_m and reach_m above 0 and transmittance_over_reach between 0 and 1")
    if rec.get("inferred") is not True:
        out.append("exterior_light record: inferred must be True")
    return out


# ---------------------------------------------------------------------------------------------------- polish gate region
STRUCTURE_REGION_MODES = ("walls_and_openings", "whole_image")


def check_structure_region(rec, where: str = "structure_region") -> list:
    """The ``structure_region`` entry of a gate comparison's metrics (round P1, 14 Dec 2026, phase 3: the gate compares the
    walls and openings only; ``wenart.gate.region.restrict`` writes it, ``Gate.compare`` adds ``compared``). Consumers:
    ``Gate.thresholds_for`` (``mode`` picks the limits a stored record is decided with), ``wenart.polish.runner`` (the
    manifest and the report name the region share and what was compared), ``wenart.polish.sheets`` (the A/B sheet's caption).
    A ``whole_image`` record needs the ``reason`` (the fallback is never silent)."""
    if not isinstance(rec, dict):
        return [f"{where}: is {type(rec).__name__}, not a record"]
    out = []
    mode = rec.get("mode")
    if mode not in STRUCTURE_REGION_MODES:
        out.append(f"{where}: mode {mode!r} is none of {', '.join(STRUCTURE_REGION_MODES)}")
    if mode == "whole_image" and not _text(rec.get("reason")):
        out.append(f"{where}: a whole_image record needs a reason (text), got {rec.get('reason')!r}")
    for key in ("image_px", "region_px", "grown_px", "walls_px", "openings_px", "dropped_px", "valid_px",
                "valid_in_region_px"):
        if not _num(rec.get(key)) or rec[key] < 0:
            out.append(f"{where}: {key} is not a count, got {rec.get(key)!r}")
    share = rec.get("region_share")
    if not _num(share) or not 0.0 <= share <= 1.0:
        out.append(f"{where}: region_share is not a share in 0..1, got {share!r}")
    kept = rec.get("walls_kept_share")
    if kept is not None and (not _num(kept) or not 0.0 <= kept <= 1.0):
        out.append(f"{where}: walls_kept_share is not a share in 0..1 or null, got {kept!r}")
    if not isinstance(rec.get("kinds"), list) or not rec.get("kinds"):
        out.append(f"{where}: kinds is not a non-empty list")
    comp = rec.get("compared")
    if comp is not None:
        if not isinstance(comp, dict):
            out.append(f"{where}: compared is not a record")
        else:
            for check in ("edges", "added_lines", "depth", "masks", "colour", "neutral", "features"):
                if not isinstance(comp.get(check), list):
                    out.append(f"{where}: compared.{check} is not a list of region ids")
    return out


# ---------------------------------------------------------------------------------------------------- render manifest
def check_render_stale(manifest, folder=None, where: str = "render_manifest", results: bool = False) -> list:
    """The ``dropped_stale`` list of a render manifest against the folder beside it (looks round L8, 15 Dec 2026: the
    files of dropped cameras lay beside today's renders under the same names and a sheet showed them as today's).
    Consumers: every reader that lists previews by file name (``wenart.stale_renders.live_previews``, the report sheets,
    the audit, the results copy). Holds: each item names a ``camera``, a ``reason`` and the ``files`` list; no dropped
    camera is also a live view (``renders`` without ``stale_build``); with ``folder``: no dropped camera has a live file
    beside the renders, and an item with ``stale_dir`` has that folder with its ``stale.json`` and the files it names.
    ``results`` (review pass 1, F6): the folder is a results copy, which never holds ``stale/`` (the copy takes only the
    files directly in a folder): only the live-name check is made."""
    from pathlib import Path

    from wenart import stale_renders as SR

    if not isinstance(manifest, dict):
        return [f"{where}: is {type(manifest).__name__}, not a record"]
    items = manifest.get("dropped_stale") or []
    if not isinstance(items, list):
        return [f"{where}: dropped_stale is not a list"]
    live = set(SR.live_cameras(manifest))
    out = []
    for k, item in enumerate(items):
        tag = f"{where}.dropped_stale[{k}]"
        if not isinstance(item, dict) or not _text(item.get("camera")):
            out.append(f"{tag}: has no camera name")
            continue
        cam = item["camera"]
        tag = f"{where}.dropped_stale[{cam}]"
        if not _text(item.get("reason")):
            out.append(f"{tag}: reason is missing (text)")
        if not isinstance(item.get("files"), list):
            out.append(f"{tag}: files is not a list")
        if cam in live:
            out.append(f"{tag}: the camera is also a live view in renders")
        if folder is None:
            continue
        beside = [p.name for p in SR.camera_files(folder, cam)]
        if beside and cam not in live:
            out.append(f"{tag}: {', '.join(beside)} still lie beside the renders (a stale file under a live name; "
                       f"wenart.stale_renders moves them to {SR.STALE_DIR}/{cam}/)")
        d = item.get("stale_dir")
        if d and not results:
            sd = Path(folder) / d
            if not (sd / SR.STALE_JSON).is_file():
                out.append(f"{tag}: stale_dir {d} has no {SR.STALE_JSON}")
            missing = [n for n in item.get("files") or [] if not (sd / n).is_file()]
            if missing:
                out.append(f"{tag}: {', '.join(missing)} named in files but missing from {d}")
    return out
