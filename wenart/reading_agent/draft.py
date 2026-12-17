"""The rule reader's reading summarised by id: ``draft.json`` of a packet.

What: ``build(src, check, loop_findings, completions, p)`` returns the draft the reasoning reader corrects: the regions with
their class and title, the levels with elevation, label source, registration and stacking, the walls of each level as ids with
their decisions (line sets with role, rule, decider and margin: a fresh reading holds them, a stored one lists the built walls
only), the openings, the stairs with from, to and direction, the rooms, the level marks, the self-check's findings, the loop's
open findings of the project and the completions the build would make. Every row carries the id the reader may point at.

Why: the rule reader stays the draft and the measuring instrument (docs/roadmap_structure.md §3); the reader sees what it
decided and where it was unsure, and answers by id.

How: pure reading of the files (the self-check is ``wenart.reading_check.check``, the completions
``wenart.blender.build.prepare_once``, the loop's findings ``results/loop/<date>/findings.json``).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Optional

from wenart.read_bakeoff import readings as RD
from wenart.reading_agent.source import REPO, Source, read_json, write_json

CHECK_NAME = "reading_check.json"
SEVERITY_ORDER = {"critical": 0, "major": 1, "minor": 2, "info": 3}
LOOP_ID_PREFIX = "lf_"                 # the packet id of a loop finding (round R3, item 2)


def page_side(direction) -> str:
    """The way a direction vector points on the page, in the words of the proposals (``up``, ``down``, ``left``, ``right``)."""
    return {"top": "up", "bottom": "down"}.get(RD.side_of(direction), RD.side_of(direction))


def r2(v):
    return round(float(v), 3) if isinstance(v, (int, float)) and not isinstance(v, bool) else v


# ------------------------------------------------------------------------------------------------------ the self-check
def self_check(reading_dir: Path, refresh: bool = False) -> dict:
    """The reading self-check of a reading folder (``wenart.reading_check.check``), cached in ``reading_check/reading_check.json``.
    A check that cannot run gives ``{"findings": [], "error": ...}``: the packet says so."""
    reading_dir = Path(reading_dir)
    cache = reading_dir / "reading_check" / CHECK_NAME
    if cache.is_file() and not refresh:
        try:
            return read_json(cache)
        except (OSError, ValueError):
            pass
    try:
        from wenart import reading_check as RC
        res = RC.check(reading_dir)
    except Exception as exc:  # noqa: BLE001 - a missing drawing or a reader fault: the packet is still made, with the reason
        return {"findings": [], "counts": {}, "verdict": None, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    write_json(cache, res)
    return res


# the keys of a finding that name the element it is about besides ``element_ids`` (every key ``<thing>_id`` but the level's, and these)
LOCATOR_KEYS = ("region", "plan_walls")
ELEMENT_IDS_MAX = 12            # the ids of a row; ``ident.finding_print`` and ``verify.finding_print`` cut to the same number


def locators_of(f: dict) -> list:
    """The ids a finding names beyond its ``element_ids`` (review pass 4, P4-1): its ``wall_id`` (RC5), ``room_id`` (RC3), ``region`` (RC7, RC8) and
    every other key ``<thing>_id`` that holds an id. A check that knows the element it reports must not lose it between the check and the rows:
    two findings of one check on one level are told apart by it."""
    out: list = []
    for k, v in f.items():
        if k == "level_id" or k.startswith("base_") or not (k.endswith("_id") or k in LOCATOR_KEYS):
            continue
        for x in v if isinstance(v, (list, tuple)) else [v]:
            if isinstance(x, str) and x and x not in out:
                out.append(x)
    return out


def check_rows(res: dict, limit: int = 300) -> list:
    """The findings of a check as compact rows with ids ``sc<n>`` (sorted: critical first, then by level and check)."""
    rows = []
    for i, f in enumerate(res.get("findings") or []):
        loc = locators_of(f)
        # the locator of a finding lands in its element ids, FIRST: the row holds at most ELEMENT_IDS_MAX ids and every print of a finding (``ident``,
        # ``verify.finding_print``) cuts to the same number, so the ones that locate it must be inside the cut (review pass 5, item 3)
        ids = (loc + [x for x in f.get("element_ids") or [] if x not in loc])[:ELEMENT_IDS_MAX]
        row = {"check": f.get("check"), "severity": f.get("severity"), "level": f.get("level_id"),
               "message": str(f.get("message") or "")[:300], "advisory": bool(f.get("advisory")),
               "element_ids": ids, "place": f.get("place")}
        for k in ("offset_m", "missing_m", "rule", "pieces", "section_floor_m", "other_level", "to_level", "where", "at", "text", "claim"):
            if f.get(k) is not None:
                row[k] = f[k] if k != "pieces" else f[k][:6]
        row["kind"] = f.get("rule") or f.get("claim")        # what the finding is beyond its check; the key is always there (packet identity, ``ident.what_of``)
        row["_n"] = i
        rows.append(row)
    rows.sort(key=lambda r: (SEVERITY_ORDER.get(r["severity"], 9), str(r["level"]), str(r["check"]), r["_n"]))
    for k, r in enumerate(rows[:limit]):
        r["id"] = f"sc{k + 1:03d}"
        r.pop("_n", None)
    return rows[:limit]


# ------------------------------------------------------------------------------------------------------ the loop
def latest_loop_findings(project: str, loop_dir: Optional[Path] = None) -> tuple:
    """``(findings, date, directory)``: the project's findings of the latest ``results/loop/<date>/findings.json`` (all statuses),
    ``([], None, None)`` when there is none."""
    root = Path(loop_dir) if loop_dir else REPO / "results" / "loop"
    days = sorted(d for d in root.glob("*") if (d / "findings.json").is_file()) if root.is_dir() else []
    if not days:
        return [], None, None
    d = days[-1]
    try:
        data = read_json(d / "findings.json")
    except (OSError, ValueError):
        return [], None, None
    return [f for f in data.get("findings") or [] if f.get("project") == project], d.name, d


def open_loop_findings(findings: list) -> list:
    """The loop's findings that are the reader's target: status open, and not an opinion of the judge (``check: judge``; ``loop.stale_check``
    measures no judge row against a reading). ONE function for the packet's count (``build``) and the gate's (``gate._loop``, ``gate._loop_open``):
    round R5 (cause 7) found real13 at 99 in the packet and 84 in the gate, the 15 judge rows."""
    return [f for f in findings or [] if (f.get("status") or "open") == "open" and f.get("check") != "judge"]


def judge_open_findings(findings: list) -> list:
    """The judge's opinions the loop still lists as open (``check: judge``): listed in the packet beside the target, never counted in it."""
    return [f for f in findings or [] if (f.get("status") or "open") == "open" and f.get("check") == "judge"]


def loop_rows(findings: list, limit: int = 300) -> list:
    """The loop's findings as compact rows. Round R3 (item 2): the loop's own id holds ``/``, ``#`` and ``|`` and cannot be written in a
    proposal (the id format is strict), so every row has a packet id ``lf_<nnn>`` (``id``, numbered in the packet's order) and keeps the
    loop's own as ``loop_id``; ``verify`` maps one to the other (``verify.finding_of``)."""
    rows = []
    for f in findings:
        rows.append({"id": f.get("id"), "loop_id": f.get("id"), "level": f.get("level"), "place": f.get("place"), "check": f.get("check"),
                     "kind": f.get("kind"), "cause": f.get("cause"), "status": f.get("status") or "open",
                     "description": str(f.get("description") or "")[:240], "element_ids": list(f.get("element_ids") or [])[:8],
                     "confidence": f.get("confidence"), "crop": f.get("crop"),
                     "point_from_drawing": bool(f.get("point_from_drawing"))})
    rows.sort(key=lambda r: (r["status"] != "open", str(r["level"]), str(r["cause"]), str(r["loop_id"])))
    for k, r in enumerate(rows):
        r["id"] = f"{LOOP_ID_PREFIX}{k + 1:03d}"
    return rows[:limit]


# ------------------------------------------------------------------------------------------------------ completions
def completions_of(building: dict) -> tuple:
    """``(records, note)``: the completions the build would make of this reading (``prepare_once`` on a copy; the reading is not
    changed). ``([], reason)`` when the build's planner cannot run on it."""
    try:
        from wenart.blender import build as BD
        out = BD.prepare_once(copy.deepcopy(building))
        # round S6 (review 1, B3): the records a decision of the reasoning reader wrote (``by: reading_agent``) are not what the PLANNER makes
        return [dict(c) for c in (out.get("building") or {}).get("completions") or [] if c.get("by") != "reading_agent"], None
    except Exception as exc:  # noqa: BLE001
        return [], f"the build's planner could not run on this reading: {type(exc).__name__}: {str(exc)[:160]}"


# ------------------------------------------------------------------------------------------------------ the rows
def region_rows(src: Source) -> list:
    rows = []
    levels_of_region = {}
    for L in src.sheets.get("levels") or []:
        for r in [L.get("base_region")] + list(L.get("secondary_regions") or []):
            if r:
                levels_of_region.setdefault(r, []).append(L["id"])
    copies = {}
    for L in src.sheets.get("levels") or []:
        for cp in L.get("copies") or []:
            copies[cp.get("region")] = {"of": cp.get("base"), "level": L["id"], "verdict": cp.get("verdict"),
                                        "overlap": [cp.get("a_on_b"), cp.get("b_on_a")]}
    for rid, r in src.regions.items():
        lv = r.get("level") or {}
        f = r.get("features") or {}
        row = {"id": rid, "file": r.get("file"), "sheet": r.get("sheet"), "class": r.get("class"),
               "class_method": r.get("class_method"), "class_confidence": r.get("class_confidence"),
               "title": ((r.get("title") or {}).get("text")), "title_id": (r.get("title") or {}).get("entity"),
               "level": lv.get("id"), "level_label": lv.get("label"), "level_method": lv.get("method"),
               "use": r.get("use"), "ignored_reason": r.get("ignored_reason"), "box": r.get("box"),
               "box_m": r.get("box_m"), "variant": r.get("variant"),
               "features": {k: f.get(k) for k in ("entities", "texts", "room_labels", "area_labels", "wall_pairs", "door_swings",
                                                  "stairs", "level_marks", "outer_walls", "north_arrow", "site_words",
                                                  "closed_rectangles", "plan_like") if k in f}}
        if rid in copies:
            row["copy"] = copies[rid]
        reg = r.get("registration")
        if reg:
            row["registration"] = {k: reg.get(k) for k in ("reference", "method", "rotation_deg", "shift_m", "residual_m",
                                                           "matched", "stairs_aligned", "grid_residual_m") if k in reg}
        if r.get("conflicts"):
            row["conflicts"] = list(r["conflicts"])
        rows.append(row)
    return rows


def level_rows(src: Source) -> list:
    rows = []
    for lv in src.reading.levels():
        sl = src.sheet_levels.get(lv["id"]) or {}
        row = {"id": lv["id"], "label": lv.get("label"), "order": lv.get("order"), "kind": lv.get("kind"),
               "elevation": lv.get("elevation"), "elevation_source": lv.get("elevation_source"),
               "elevation_rule": lv.get("elevation_rule"), "label_source": lv.get("label_source"),
               "region": lv.get("region_id"), "base_region": sl.get("base_region"), "variant": lv.get("variant"),
               "ceiling_height": lv.get("ceiling_height"), "floor_to_floor": (lv.get("floor_to_floor") or {}).get("value"),
               "reading_confidence": lv.get("reading_confidence"), "reading_review": list(lv.get("reading_review") or [])[:6],
               "typical": (sl.get("typical") or {}).get("ids") and {"ids": sl["typical"]["ids"], "inferred": sl["typical"].get("inferred")},
               "copies": [{"region": c.get("region"), "verdict": c.get("verdict")} for c in sl.get("copies") or []],
               "secondary_regions": sl.get("secondary_regions") or []}
        reg = (src.regions.get(src.level_region(lv["id"]) or "") or {}).get("registration")
        if reg:
            row["registration"] = {k: reg.get(k) for k in ("reference", "method", "rotation_deg", "shift_m", "residual_m",
                                                           "stairs_aligned", "grid_residual_m", "grid_axes") if k in reg}
        rows.append({k: v for k, v in row.items() if v not in (None, [], {})} | {"id": lv["id"]})
    return rows


def level_mark_rows(src: Source) -> list:
    return [{"id": m["id"], "level": m.get("level_id"), "value": m.get("value"), "kind": m.get("kind"), "raw": m.get("raw"),
             "status": m.get("status"), "entity": ((m.get("evidence") or [{}])[0]).get("entity")}
            for m in src.building.get("level_marks") or []]


def wall_rows(src: Source, level: str, limit: int) -> dict:
    walls = src.reading.of_level("walls", level)
    rows = []
    for w in walls:
        inferred = any((e.get("method") == "inferred") for e in w.get("evidence") or [])
        rows.append([w["id"], r2(w["start"][0]), r2(w["start"][1]), r2(w["end"][0]), r2(w["end"][1]),
                     r2(w.get("thickness")), "inferred" if inferred else (w.get("status") or "")])
    out = {"count": len(walls), "walls": rows[:limit], "columns": ["id", "x0", "y0", "x1", "y1", "thickness", "status"]}
    if len(rows) > limit:
        out["walls_not_listed"] = len(rows) - limit
    return out


def line_set_rows(src: Source, level: str, limit: int, page_rows: int = 0) -> dict:
    """The level's line sets, the least sure first: ``limit`` of them in the draft. With ``page_rows`` (the levels the findings and
    questions point at, round R4 cause 7) the rest is listed too, in pages of that many rows (``_pages``: file name -> rows, the packet
    writer puts them under ``draft_pages/`` and the level's ``pages`` names them): the reader reads every line set it is asked to judge
    and never learns that some were counted only."""
    sets = src.line_sets(level)
    if not sets:
        return {}
    rows = []
    for ls in sets:
        rows.append({"id": ls["id"], "layer": ls.get("layer"), "role": ls.get("role"), "rule": ls.get("rule"),
                     "decided_by": ls.get("decided_by"), "margin": r2(ls.get("margin")),
                     "rule_confidence": ls.get("rule_confidence"), "length_m": r2(ls.get("length")),
                     "place": ls.get("place"), "entity": ls.get("entity")})
    rows.sort(key=lambda r: (r["margin"] is None, r["margin"] if r["margin"] is not None else 1.0, r["id"]))
    out = {"count": len(rows), "by_role": {}, "line_sets": rows[:limit]}
    for r in rows:
        out["by_role"][str(r["role"])] = out["by_role"].get(str(r["role"]), 0) + 1
    if len(rows) > limit and page_rows > 0:
        rest = rows[limit:]
        out["pages"], out["_pages"] = [], {}
        for k in range(0, len(rest), page_rows):
            name = f"draft_pages/{level}_line_sets_{k // page_rows + 1}.json"
            out["_pages"][name] = {"level": level, "columns_of": "per_level.line_sets.line_sets", "line_sets": rest[k:k + page_rows]}
            out["pages"].append({"file": name, "rows": len(rest[k:k + page_rows])})
    elif len(rows) > limit:
        out["not_listed"] = len(rows) - limit
    return out


def asked_levels(check_rows_: list, loop_rows_: list, levels: list) -> set:
    """The levels the reader is asked about: those of the self-check's findings, of the loop's open findings, and the levels built with low
    reading confidence (round R4, cause 7)."""
    out = {r.get("level") for r in list(check_rows_) + list(loop_rows_) if r.get("level")}
    out |= {lv["id"] for lv in levels if lv.get("reading_confidence") == "low"}
    return out


def opening_rows(src: Source, level: str) -> list:
    return [[o["id"], o.get("type"), o.get("wall_id"), r2((o.get("center") or [None, None])[0]),
             r2((o.get("center") or [None, None])[1]), r2(o.get("width")), o.get("status")]
            for o in src.reading.of_level("openings", level)]


def room_rows(src: Source, level: str) -> list:
    return [[r["id"], r.get("label"), r.get("room_type"), r2(r.get("area_computed")), r2(r.get("area_label"))]
            for r in src.reading.of_level("rooms", level)]


def stair_rows(src: Source) -> list:
    rows = []
    for sid, f in sorted(src.stairs.items()):
        st = f.get("stair") or {}
        lid = f.get("level_id")
        fp = f.get("footprint") or {}
        direction = st.get("direction")
        rows.append({"id": sid, "level": lid, "from": lid, "to": src.next_level(lid) if lid else None, "type": f.get("type"),
                     "kind": RD.stair_kind_of(f), "direction": [r2(direction[0]), r2(direction[1])] if direction else None,
                     "climbs_toward": page_side(direction), "direction_assumed": st.get("direction_assumed"),
                     "turn": st.get("turn"), "turn_assumed": st.get("turn_assumed"), "flights": len(st.get("flights") or []),
                     "landing": bool(st.get("landing")), "center": [r2(v) for v in (fp.get("center") or [])],
                     "size": [r2(v) for v in (fp.get("size") or [])], "status": f.get("status"),
                     "source": f.get("source"), "reason": str(st.get("reason") or "")[:200]})
    return rows


def conflict_rows(src: Source) -> list:
    rows = []
    for c in (src.sheets.get("conflicts") or []) + (src.building.get("conflicts") or []):
        rows.append({"id": c.get("id"), "kind": c.get("kind"), "regions": c.get("regions"),
                     "description": str(c.get("description") or "")[:240], "resolution": str(c.get("resolution") or "")[:160]})
    return rows[:60]


def elevation_rows(src: Source) -> list:
    """The drawn elevation and section views the rule reader measured (round S13; ``reading_agent.shape.view_table``): per view its storey
    lines, ground line, roof, parapet, balconies, cornice bands, silhouette bands and level marks, each with the id a proposal points at."""
    from wenart.reading_agent import shape as SH

    from wenart.schema import contracts as K

    rows = [SH.view_table(r, src) for r in src.elevations().values()]
    bad = K.check_elevation_rows(rows)
    if bad:
        raise ValueError("the draft's elevation rows break their contract: " + "; ".join(bad[:3]))
    return rows


def build(src: Source, check: dict, loop: list, completions: list, p: dict, loop_date: Optional[str] = None,
          completions_note: Optional[str] = None, source_kind: str = "stored") -> dict:
    """The draft (the module docstring)."""
    levels = {}
    check_r = check_rows(check, p["draft_findings_max"])
    loop_r = loop_rows(loop, p["draft_findings_max"])
    asked = asked_levels(check_r, loop_r, level_rows(src))
    pages = {}
    for lv in src.reading.levels():
        lid = lv["id"]
        ls_rows = line_set_rows(src, lid, p["draft_lines_max"], p["draft_page_rows"] if lid in asked else 0)
        pages.update(ls_rows.pop("_pages", None) or {})
        levels[lid] = {"walls": wall_rows(src, lid, p["draft_lines_max"]), "line_sets": ls_rows,
                       "openings": opening_rows(src, lid), "rooms": room_rows(src, lid),
                       "gaps_low": [g for g in src.gap_decisions(lid)
                                    if (g.get("margin") is not None and g["margin"] < p["margin_low"])
                                    or (g.get("rule_confidence") is not None and g["rule_confidence"] < p["rule_confidence_low"])][:80]}
    storeys = src.sheets.get("storeys") or {}
    from wenart.schema import contracts as CT

    if isinstance(src.sheets.get("blocks"), dict):
        CT.enforce(CT.check_draft_blocks({k: src.sheets["blocks"].get(k) for k in ("tags", "built", "blocks", "project_blocks")}), "the draft's block table")
    return {"project": src.project, "source": source_kind, "version": 1,
            "reading_commit": src.sheets.get("code_commit") or (src.building.get("project") or {}).get("pipeline_commit"),
            "status": src.building.get("status"),
            "documents": {i["file"]: i["sha256"] for i in src.sheets.get("inputs") or [] if i.get("sha256")},
            "columns": {"walls": ["id", "x0", "y0", "x1", "y1", "thickness", "status"],
                        "openings": ["id", "type", "wall", "x", "y", "width", "status"],
                        "rooms": ["id", "label", "room_type", "area_m2", "area_label_m2"]},
            "regions": region_rows(src), "elevations": elevation_rows(src), "levels": level_rows(src), "level_marks": level_mark_rows(src),
            "storeys": {k: storeys.get(k) for k in ("count", "rule", "drawn", "note", "inferred") if storeys.get(k) not in (None, [])},
            "storey_splits": src.sheets.get("storey_splits") or [], "conflicts": conflict_rows(src),
            **({"blocks": {k: src.sheets["blocks"].get(k) for k in ("tags", "built", "blocks", "project_blocks")}}
               if isinstance(src.sheets.get("blocks"), dict) else {}),          # round S15 (R4): the block table the packet shows
            "per_level": levels, "stairs": stair_rows(src),
            "self_check": {"verdict": check.get("verdict"), "counts": check.get("counts"), "error": check.get("error"),
                           "findings": check_r},
            "loop_findings": {"date": loop_date, "open": len(open_loop_findings(loop)), "open_judge": len(judge_open_findings(loop)),
                              "rows": loop_r},
            "completions": [{"id": c.get("id"), "rule": c.get("rule"), "kind": c.get("kind"), "level": c.get("level_id"),
                             "items": list(c.get("items") or [])[:12], "reason": str(c.get("reason") or "")[:240],
                             "label": c.get("label"), "measured": c.get("measured") or None} for c in completions],
            "completions_note": completions_note, "_pages": pages}
