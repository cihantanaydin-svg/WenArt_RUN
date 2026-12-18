"""``questions.json`` of a packet: one entry per thing the pipeline is unsure of.

What: ``build(src, draft, p)`` lists the questions of a reading, each with an id (``q001``...), a kind, the ids the reader may
point at, the place (the building's metres: the reader never types it, the harness uses it to draw the crop), the draft's
answer and the proposal kind that answers it:

| kind | where it comes from | answered by |
|---|---|---|
| ``line_set`` | a wall-or-notation decision with a low margin or a weak rule | ``line_role`` |
| ``gap`` | a gap decision (door, window, opening, closed) with a low margin or a weak rule | ``opening_type`` |
| ``self_check`` | a finding of the reading self-check | any kind that fixes it, or ``question_answer`` |
| ``loop_finding`` | an open finding of the structure loop (the vision model's contradiction, ``results/loop``) | any kind, or ``question_answer`` |
| ``level_low`` | a level built with ``reading_confidence: low`` | ``storey``, ``stacking_anchor``, ``repeat_of`` |
| ``stair`` | a stair with an assumed direction or turn, a finding or a completion | ``stair_route`` |
| ``completion`` | a completion the build would make (F1) | ``completion`` |
| ``size_tag`` | a size tag whose binding margin is low, whose width and its opening's drawn gap disagree, or that binds to nothing (round S14: every window tag with no opening, with the level's elevation rows attached) | ``tag_binding`` |
| ``elevation_opening`` | an opening an elevation draws and the plan has not (built, doubtful, or not built with the reason: a guessed side, two carriers, a door outside the door range; round S14) | ``opening_type`` on the built opening (door, window, or ``closed`` to remove it), or ``question_answer`` with ``as: keep`` to confirm it |
| ``region`` | a region class no title and no geometry rule decided | ``region_class`` |
| ``region_split`` | a region that holds two drawings (two different title texts, apart: a plan and a roof plan in one box) | none: recorded only (round R2) |

Why: the packet asks first what the pipeline knows it does not know, with the draft's answer and a crop, so the reader's time
goes where the rule reader is unsure; everything else in the draft it may still change by proposal.

A loop finding's point is the vision model's, never the drawing's (round R2, real19: the model's balcony, lift and stair points
lay on the title block above the plan, and the crop drew its ring there). A finding with no element and a plan kind
(``PLACE_KINDS``) gets ``place_check``: ``on_plan`` when its point lies within ``loop_place_reach_m`` of the level's plan (the hull
of its walls, rooms and outdoor spaces; a ``balcony_missing`` finding within ``loop_balcony_depth_m`` of it, a balcony being drawn outside
the walls), ``off_plan`` when it does not (the place is dropped, kept as ``place_stored``, and the
question shows its region's image instead of a ring on blank paper; round R8, cause 2: a point within ``loop_title_reach_m`` of the plan lies on its
title area, a caption or a title block beside the drawing: ``title_area: true``, it counts as on the plan, its place is kept and the ring is drawn there, the
reach test of a verdict on it is still waived), ``unknown`` when the level holds under
``loop_place_walls_min`` walls (a barely read level has no plan to test against), unless the point lies off the hull of every level
that has a plan by more than ``finding_evidence_reach_m`` (round R4, cause 5): then it is ``off_plan`` (``basis: every level's hull``).

How: pure; the order is the order of the reader's attention (critical findings, completions, stairs, low levels, major findings,
loop findings by cause, weak decisions, regions); the images are drawn for the first ``max_question_images`` questions.
"""
from __future__ import annotations

import re
from typing import Optional

from wenart.reading_agent.source import Source

ANSWER_KINDS = {"line_set": "line_role", "gap": "opening_type", "stair": "stair_route", "completion": "completion",
                "region": "region_class", "level_low": "storey", "elevation_view": "elevation_feature", "elevation_region": "region_class",
                "elevation_roof_conflict": "elevation_feature", "elevation_ground_conflict": "elevation_feature",
                "outdoor_outline": "outdoor_outline", "outdoor_kind": "outdoor_kind", "region_block": "region_block", "size_tag": "tag_binding",
                "elevation_opening": "opening_type"}
PRIORITY = ("self_check_critical", "completion", "stair", "level_low", "elevation_view", "elevation_roof_conflict", "elevation_ground_conflict", "elevation_region",
            "outdoor_outline", "outdoor_kind", "region_block", "region_split", "self_check_major", "loop_finding", "line_set", "gap", "size_tag", "elevation_opening",
            "region", "self_check_other")
# the loop kinds whose object stands inside a plan: their point must lie on the plan, else the model's point is on blank paper
PLACE_KINDS = ("balcony_missing", "lift_missing", "stair_missing", "room_missing", "mirror_twin_missing")


def _prio(q: dict) -> int:
    kind = q["kind"]
    if kind == "self_check":
        sev = q["draft_answer"].get("severity")
        return PRIORITY.index("self_check_critical" if sev == "critical" else "self_check_major" if sev == "major"
                              else "self_check_other")
    return PRIORITY.index(kind)


def _place_of(src: Source, level: Optional[str], ids: list, place) -> Optional[list]:
    if isinstance(place, (list, tuple)) and len(place) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in place):
        return [round(float(place[0]), 3), round(float(place[1]), 3)]
    for i in ids:
        try:
            t = src.resolve(i)
        except Exception:  # noqa: BLE001 - an id the reading no longer holds
            continue
        if t.level and (level is None or t.level == level) and t.bcentre():
            c = t.bcentre()
            return [round(c[0], 3), round(c[1], 3)]
    return None


def every_hull_distance(src: Source, pt, walls_min: int) -> Optional[float]:
    """The distance from ``pt`` (shapely, building metres) to the nearest plan hull of the levels that HAVE a plan (``Source.plan_footprint``,
    at least ``walls_min`` walls: a barely read level's hull is a fragment, no plan to be off), or None when no level has one (round R4, cause 5)."""
    ds = []
    for lid in src.levels:
        hull, nw = src.plan_footprint(lid)
        if hull is not None and nw >= walls_min:
            ds.append(float(hull.distance(pt)))
    return min(ds) if ds else None


def place_check(src: Source, row: dict, p: dict) -> Optional[dict]:
    """Whether a loop finding's own point lies on the drawn plan (pure but for shapely): ``None`` when the finding needs no
    test (an element names it, its point was moved to a drawn text, or its kind is not a plan kind), else ``{state, distance_m}``
    with ``state`` ``on_plan`` | ``off_plan`` | ``unknown`` (the module docstring); an ``off_plan`` point within ``loop_title_reach_m`` of the plan also
    carries ``title_area: true`` (round R8, cause 2)."""
    pl = row.get("place")
    lid = row.get("level")
    if row.get("element_ids") or row.get("point_from_drawing") or row.get("kind") not in PLACE_KINDS or not lid:
        return None
    if not (isinstance(pl, (list, tuple)) and len(pl) == 2):
        return None
    hull, nw = src.plan_footprint(lid)
    from shapely.geometry import Point

    if hull is None or nw < p["loop_place_walls_min"]:
        # round R4 (cause 5): a barely read level has no plan of its own to test against, but the building's levels do: a point off the hull of
        # EVERY level by more than the evidence reach (``finding_evidence_reach_m``, a balcony's depth where that is more) lies on the plot
        # line or beside the title block, whichever level it is asked on
        d_all = every_hull_distance(src, Point(float(pl[0]), float(pl[1])), p["loop_place_walls_min"])
        if d_all is not None and hull is not None:
            # review S4: the asked level's own fragment is no plan to be off, but a point that lies ON that fragment is on something the
            # level draws: a level registered off the others must not make everything it holds "off the plan"
            d_all = min(d_all, float(hull.distance(Point(float(pl[0]), float(pl[1])))))
        reach = max(p["loop_balcony_depth_m"] if row.get("kind") == "balcony_missing" else p["loop_place_reach_m"], p["finding_evidence_reach_m"])
        if d_all is not None and d_all > reach:
            # no title_area here: this branch is taken only beyond ``finding_evidence_reach_m`` (3.0 m), over ``loop_title_reach_m`` (2.5 m)
            return {"state": "off_plan", "distance_m": round(d_all, 2), "walls": nw, "reach_m": reach, "basis": "every level's hull"}
        return {"state": "unknown", "distance_m": None, "walls": nw}
    d = float(hull.distance(Point(float(pl[0]), float(pl[1]))))
    # a balcony is drawn outside the hull of the walls: its point may lie one balcony depth off the plan (``loop_balcony_depth_m``),
    # every other plan kind within the plan reach (``loop_place_reach_m``)
    reach = p["loop_balcony_depth_m"] if row.get("kind") == "balcony_missing" else p["loop_place_reach_m"]
    out = {"state": "on_plan" if d <= reach else "off_plan", "distance_m": round(d, 2), "walls": nw, "reach_m": reach}
    if d > reach:
        out["title_area"] = d <= p["loop_title_reach_m"]            # round R8 (cause 2): the plan's title area counts as on the plan
    return out


def region_splits(src: Source, draft: dict, p: dict) -> list:
    """The regions that hold two drawings (pure): per read region, the texts whose words name a drawing (``titles.class_of``:
    a plan, a roof plan, a section ...), distinct after folding, with at least ``region_split_texts_min`` of them lying at least
    ``region_split_gap_m`` apart (the region's own title is one of them). ``[{region, level, titles: [{id, text, class, at}]}]``
    with ``at`` in drawing units."""
    from wenart.sheets import titles as TT

    out = []
    for r in draft.get("regions") or []:
        if r.get("use") == "ignored" or r.get("class") not in ("floor_plan", "roof_plan") or not r.get("box"):
            continue
        try:
            texts = src.texts_in(r.get("file"), r["box"], limit=400)
        except Exception:  # noqa: BLE001 - a drawing the reader cannot open
            continue
        mpu = (src.regions.get(r["id"]) or {}).get("metres_per_unit") or p["region_mpu_default"]
        found: dict = {}
        for t in texts:
            c = TT.class_of(t["text"])
            if c is None or c[0] == "detail":
                continue
            found.setdefault(TT.fold(t["text"]), dict(t, cls=c[0]))
        rows = sorted(found.values(), key=lambda t: (-t["at"][1], t["at"][0]))
        if len(rows) < p["region_split_texts_min"]:
            continue
        gap_u = p["region_split_gap_m"] / mpu
        far = [t for t in rows if any(((t["at"][0] - u["at"][0]) ** 2 + (t["at"][1] - u["at"][1]) ** 2) ** 0.5 >= gap_u
                                      for u in rows if u is not t)]
        if len(far) < p["region_split_texts_min"]:
            continue
        out.append({"region": r["id"], "level": r.get("level"),
                    "titles": [{"id": t["id"], "text": t["text"], "class": t["cls"], "at": t["at"]} for t in far[:6]]})
    return out


STOREY_LABEL_REGIONS = ("section", "elevation")      # drawings whose tall texts are storey labels (a name and a level mark), never a plan's title


def unassigned_plans(src: Source, draft: dict, p: dict) -> list:
    """Round R4 (cause 7): the titled plans no level was read from (pure). A region the reading did not make a floor plan of a level (a
    section, a detail, an unclassed sheet, a plan with no level) may still hold a drawing whose own title names a plan or a roof plan
    (``titles.class_of``): that plan is in no level of the reading. ``[{region, level, titles: [{id, text, class, at}]}]`` with ``at`` in
    drawing units, one entry per region; a region that is the plan of a level is ``region_splits``'s. The fallback (a name and a level mark in
    letters taller than the region's own, no sheet word) is not asked of a section or an elevation (review S10): their storey labels are
    exactly such texts; a plan title WITH a sheet word counts wherever it stands."""
    from wenart.sheets import titles as TT

    out = []
    for r in draft.get("regions") or []:
        if r.get("class") in ("floor_plan", "roof_plan") and r.get("level"):
            continue
        if r.get("class") in ("detail", "title_block", "legend", "table", "schedule", "site_plan") or not r.get("box"):
            continue
        try:
            texts = src.texts_in(r.get("file"), r["box"], limit=p["unassigned_texts_max"])
        except Exception:  # noqa: BLE001 - a drawing the reader cannot open
            continue
        heights = sorted(float(t.get("height") or 0.0) for t in texts if t.get("height"))
        median = heights[len(heights) // 2] if heights else 0.0
        found: dict = {}
        for t in texts:
            c = TT.class_of(t["text"])
            cls = c[0] if c is not None and c[0] in ("floor_plan", "roof_plan") else None
            if cls is None and c is None and r.get("class") not in STOREY_LABEL_REGIONS and TT.marks_of(t["text"]) \
                    and len(re.findall(r"[^\W\d_]{2,}", t["text"])) >= 2 and median > 0 and float(t.get("height") or 0.0) >= p["plan_title_height_ratio"] * median:
                cls = "floor_plan"          # a title in letters much taller than the region's own: a name and a level mark, no sheet word
            if cls is None:
                continue
            found.setdefault(TT.fold(t["text"]), dict(t, cls=cls))
        rows = sorted(found.values(), key=lambda t: (-t["at"][1], t["at"][0]))
        if rows:
            out.append({"region": r["id"], "level": r.get("level"),
                        "titles": [{"id": t["id"], "text": t["text"], "class": t["cls"], "at": t["at"]} for t in rows[:6]]})
    return out


def _loop_pick(rows: list, limit: int) -> list:
    """Open loop findings, balanced over their causes (the strongest of each cause first), at most ``limit``."""
    by: dict = {}
    for r in rows:
        if (r.get("status") or "open") == "open":
            by.setdefault(str(r.get("cause")), []).append(r)
    for v in by.values():
        v.sort(key=lambda r: (-(r.get("confidence") or 0.0), str(r.get("id"))))
    out: list = []
    causes = sorted(by, key=lambda c: (-len(by[c]), c))
    i = 0
    while len(out) < limit and any(i < len(by[c]) for c in causes):
        for c in causes:
            if i < len(by[c]) and len(out) < limit:
                out.append(by[c][i])
        i += 1
    return out


def size_tag_rows(src: Source, p: dict) -> list:
    """The size-tag binding rows to ask about (round S14; ``level_inference.size_tag_bindings`` of the reading): a verdict ``doubtful`` (the
    margin to the next candidate under ``size_tags.margin_low_m``), ``width_conflict`` or ``kept_gap`` (its width and the drawn gap's
    disagree), or ``no_opening`` (a window tag that labels no opening, with or without candidates: a shop front, a bay or a notation);
    at most ``size_tag_questions_max``, the smallest margin first."""
    rows = [r for r in src.tag_rows.values() if r.get("level_id") in src.levels
            and r.get("status") in ("doubtful", "width_conflict", "kept_gap", "no_opening")]
    rows.sort(key=lambda r: (r.get("margin") if r.get("margin") is not None else 9.0, r["id"]))
    return rows[:int(p["size_tag_questions_max"])]


def elevation_rows(src: Source, p: dict) -> list:
    """The openings the elevations draw against the plan (round S14; ``level_inference.elevation_openings[].missing_in_plan``), each one
    asked: built (doubtful) or not built with its reason (a row with nothing built whose region the sheets do not hold has no place to
    point at and is not asked); at most ``elevation_questions_max``, the built ones first."""
    rows = [dict(m, region_id=m.get("region_id") or r.get("region_id"), view=m.get("view") or r.get("view"))
            for r in (src.building.get("level_inference") or {}).get("elevation_openings") or [] if isinstance(r, dict)
            for m in r.get("missing_in_plan") or [] if isinstance(m, dict) and m.get("id") and m.get("level_id") in src.levels
            and not m.get("removed_by")
            and (m.get("built") or (m.get("region_id") or r.get("region_id")) in src.regions)]
    rows.sort(key=lambda m: (0 if m.get("built") else 1, m["id"]))
    return rows[:int(p["elevation_questions_max"])]



def _reach_text(src, sp: Optional[dict], st: dict) -> str:
    """Round S21, review pass 1 (M2): what the reader needs to judge an unlabelled strip: the glazing wall carries windows only and no door of the
    level reaches the strip (``sp.doors``: the openings that open onto it), or the doors that do (a glazed door may be drawn as a window). A listed
    row has no space (``sp`` None): only the glazing is said."""
    ways = []
    for d in (sp or {}).get("doors") or []:
        o = (src.openings or {}).get(d) or {}
        if o and o.get("type") != "window":
            ways.append(f"{d} ({o.get('type')})")
    share = (st.get("glazing") or {}).get("window_share")
    wins = len((st.get("glazing") or {}).get("windows") or [])
    glazed = f"the glazing wall carries {wins} window(s) over {share * 100:.0f} % of the strip" if isinstance(share, (int, float)) else "the glazing wall carries windows"
    if sp is None:
        return f"; {glazed}"
    if ways:
        return f"; {glazed}; door(s) onto it: {', '.join(ways[:4])}"
    return (f"; {glazed} and no door or opening of the level reaches it (a window drawn for a glazed door would make it reachable: say so with the kind, "
            f"or `keep`)")

def build(src: Source, draft: dict, p: dict) -> list:
    qs: list = []

    def add(kind: str, level: Optional[str], ids: list, place, draft_answer: dict, why: str, region: Optional[str] = None,
            **extra) -> None:
        pl = _place_of(src, level, ids, place)
        rid = region or (src.level_region(level) if level else None)
        qs.append(dict({"kind": kind, "level": level, "region": rid, "points_at": [i for i in ids if i], "place": pl,
                        "draft_answer": draft_answer, "why": why, "answer_kind": ANSWER_KINDS.get(kind)}, **extra))

    # the self-check
    for f in draft["self_check"]["findings"]:
        ids = list(f.get("element_ids") or [])
        if f.get("level"):
            ids = ids + [f["level"]] if not ids else ids
        add("self_check", f.get("level"), ids, f.get("place"),
            {"check": f["check"], "severity": f["severity"], "finding": f["id"]}, f["message"], finding=f["id"],
            segments=[[list(map(float, a)), list(map(float, b))] for a, b in (f.get("pieces") or []) if a and b][:6])
    # the loop's open findings
    for r in _loop_pick(draft["loop_findings"]["rows"], p["loop_questions_max"]):
        chk = place_check(src, r, p)
        place = r.get("place")
        extra: dict = {}
        if chk:
            extra["place_check"] = chk
            if chk["state"] == "off_plan" and not chk.get("title_area"):
                extra["place_stored"] = place
                place = None
        add("loop_finding", r.get("level"), list(r.get("element_ids") or []), place,
            {"check": r.get("check"), "kind": r.get("kind"), "cause": r.get("cause")}, r.get("description") or "",
            loop_id=r.get("loop_id") or r.get("id"), finding=r.get("id"), crop=r.get("crop"), **extra)
    # weak decisions
    n = 0
    weak = []
    for lid, per in draft["per_level"].items():
        for ls in (per.get("line_sets") or {}).get("line_sets") or []:
            weak_m = ls.get("margin") is not None and ls["margin"] < p["margin_low"]
            weak_r = ls.get("rule_confidence") is not None and ls["rule_confidence"] < p["rule_confidence_low"]
            if weak_m or weak_r:
                weak.append((ls.get("margin") if ls.get("margin") is not None else 1.0, lid, ls))
        for g in per.get("gaps_low") or []:
            weak.append((g.get("margin") if g.get("margin") is not None else 1.0, lid, dict(g, _gap=True)))
    weak.sort(key=lambda t: (t[0], t[1], t[2]["id"]))
    for _m, lid, d in weak:
        if n >= p["decision_questions_max"]:
            break
        n += 1
        if d.get("_gap"):
            add("gap", lid, [d["id"]], d.get("place"),
                {"final_answer": d.get("final_answer"), "rule": d.get("rule"), "decided_by": d.get("decided_by"),
                 "margin": d.get("margin"), "width_m": d.get("width")},
                f"the gap decision {d['id']} ({d.get('rule')}: {d.get('rule_answer')}) has margin {d.get('margin')}, rule "
                f"confidence {d.get('rule_confidence')}",
                options=["door", "window", "opening", "closed"])
        else:
            wall = src.covering_wall(lid, d["place"]) if d.get("place") else None
            add("line_set", lid, [d["id"]] + ([wall] if wall else []), d.get("place"),
                {"role": d.get("role"), "rule": d.get("rule"), "decided_by": d.get("decided_by"), "margin": d.get("margin"),
                 "layer": d.get("layer")},
                f"the line set {d['id']} ({d.get('rule')}: {d.get('role')}) has margin {d.get('margin')}, rule confidence "
                f"{d.get('rule_confidence')}", options=["wall", "notation", "frame", "stair_edge", "furniture"])
    # round S14: size tags whose binding is doubtful, whose numbers conflict or that bind to nothing
    for row in size_tag_rows(src, p):
        cands = [c["opening"] for c in row.get("candidates") or []]
        add("size_tag", row["level_id"], [row["id"]] + cands[:4], row.get("at"),
            {"tag": row.get("text"), "status": row.get("status"), "opening": row.get("opening"), "margin": row.get("margin"),
             "by": row.get("by"), "elevation_rows": [m["id"] for m in elevation_rows(src, p) if m["level_id"] == row["level_id"]][:6]
             if row.get("status") == "no_opening" else None},
            f"the size tag '{row.get('text')}' ({row.get('status')}): "
            + (f"bound to {row['opening']}" if row.get("opening") else "bound to no opening")
            + (f", margin {row['margin']} m to the next candidate" if row.get("margin") is not None else "")
            + (f"; {row['conflict']['description']}" if row.get("conflict") else "")
            + f"; candidates: {', '.join(cands) or 'none'}",
            options=cands + ["notation"], tag=row["id"])
    # round S14: the openings an elevation draws and the plan has not
    for m in elevation_rows(src, p):
        ids = ([m["built"]] if m.get("built") else []) + ([m["region_id"]] if m.get("region_id") in src.regions else [])
        add("elevation_opening", m["level_id"], ids, None,
            {"elevation_row": m["id"], "kind": m.get("kind"), "built": m.get("built"), "not_built": m.get("not_built"), "width": m.get("width"),
             "sill": m.get("sill"), "head": m.get("head"), "view": m.get("view"), "orientation": m.get("orientation")},
            f"the {m.get('side')} elevation ({m.get('region_id')}{' view ' + str(m['view']) if m.get('view') else ''}) draws {m.get('kind')} "
            f"{m.get('width')} m wide over {m['level_id']} that the plan has not; "
            + (f"built as {m['built']}, doubtful" if m.get("built") else f"not built: {m.get('not_built')}"),
            elevation_row=m["id"], view=m.get("view"))
    # low levels
    for lv in draft["levels"]:
        low = lv.get("reading_confidence") == "low"
        weak_el = lv.get("elevation_source") in (None, "assumed", "default", "assumed_default") and not lv.get("registration")
        if low:
            add("level_low", lv["id"], [lv["id"], lv.get("region")], None,
                {"label": lv.get("label"), "elevation": lv.get("elevation"), "elevation_source": lv.get("elevation_source"),
                 "registration": lv.get("registration")},
                "built with reading_confidence low: " + "; ".join(lv.get("reading_review") or ["no reason recorded"])[:300],
                options=["storey", "stacking_anchor", "repeat_of"])
        elif weak_el and lv.get("label_source") not in ("title",):
            add("level_low", lv["id"], [lv["id"], lv.get("region")], None,
                {"label": lv.get("label"), "elevation": lv.get("elevation"), "elevation_source": lv.get("elevation_source"),
                 "label_source": lv.get("label_source")},
                f"the level's name comes from {lv.get('label_source')} and its elevation from {lv.get('elevation_source')}",
                options=["storey"])
    # stairs
    findings_ids = {i for f in draft["self_check"]["findings"] for i in (f.get("element_ids") or [])}
    comp_ids = {i for c in draft["completions"] for i in c.get("items") or []}
    for st in draft["stairs"]:
        why = []
        if st.get("direction_assumed"):
            why.append("its direction is assumed (no up arrow read)")
        if st.get("turn_assumed"):
            why.append("its turn is assumed")
        if st["id"] in findings_ids:
            why.append("a self-check finding names it")
        if st["id"] in comp_ids:
            why.append("a completion names it")
        if st.get("status") not in (None, "verified"):
            why.append(f"its status is {st.get('status')}")
        if why:
            add("stair", st["level"], [st["id"]], st.get("center"),
                {"from": st["from"], "to": st["to"], "climbs_toward": st["climbs_toward"], "direction": st["direction"],
                 "kind": st["kind"], "turn": st["turn"]}, "; ".join(why), options=["up", "down"])
    # completions
    for c in draft["completions"]:
        add("completion", c.get("level"), list(c.get("items") or [])[:6] or [c["id"]], None,
            {"rule": c["rule"], "kind": c["kind"], "label": c["label"]}, c["reason"], completion=c["id"])
    # round S15 (R5): an outdoor space whose built outline and printed area disagree: the drawn rectangles near the printed area are the choices
    for sid, sp in sorted(src.spaces.items()):
        cands = [c for c in sp.get("outline_candidates") or [] if isinstance(c, dict) and c.get("candidate_id")]
        if not cands:
            continue
        stated = sp.get("stated_area_m2")
        add("outdoor_outline", sp.get("level_id"), [sid], None,
            {"stated_m2": stated, "built_m2": sp.get("area_m2"), "method": sp.get("method"),
             "off": (round(abs(sp["area_m2"] - stated) / stated, 3) if stated and sp.get("area_m2") else None),
             "candidates": [{"candidate_id": c["candidate_id"], "area_m2": c["area_m2"], "off": c.get("off"),
                             "sides_drawn": (c.get("drawn_rectangle") or {}).get("sides_drawn"),
                             "edge_ids": ((c.get("drawn_rectangle") or {}).get("edge_ids") or [])[:12],
                             "crop_box_m": (c.get("drawn_rectangle") or {}).get("crop_box_m")} for c in cands]},
            f"outdoor space {sid} ('{sp.get('label')}'): the plan prints {stated} m2 and the built outline ({sp.get('method')}) is "
            f"{sp.get('area_m2')} m2; the drawing draws {len(cands)} rectangle(s) round the label: "
            + ", ".join(f"{c['candidate_id']} {c['area_m2']} m2" + (" (open side: refused by code)" if (c.get("drawn_rectangle") or {}).get("sides_drawn") != 4 else "")
                        for c in cands),
            options=[c["candidate_id"] for c in cands] + ["keep"])
    # round S21 (R5): an unlabelled strip outside a glazing wall: the space the code built from it (loggia when the storey above spans it, else
    # balcony) and the strips it listed because no outdoor furniture stands in them; the reader names the kind
    strip_site = src.building.get("site") if isinstance(src.building.get("site"), dict) else {}
    for sid, sp in sorted(src.spaces.items()):
        st = sp.get("strip")
        if not isinstance(st, dict) or (st.get("decision") or {}).get("decided_by") == "agent":
            continue
        dec = st.get("decision") or {}
        add("outdoor_kind", sp.get("level_id"), [sid], None,
            {"kind": sp.get("kind"), "above": dec.get("above"), "above_cover": dec.get("above_cover"), "guard": (sp.get("guard") or {}).get("kind"),
             "area_m2": sp.get("area_m2"), "furniture": [f.get("id") or f.get("as") for f in st.get("strip_furniture") or []][:8],
             "outer_line": (st.get("outer_line") or {}).get("kind"), "built": True},
            f"outdoor space {sid}: an unlabelled strip {sp.get('area_m2')} m2 between a glazing wall and a continuous {(st.get('outer_line') or {}).get('kind')} outer line, "
            f"{len(st.get('strip_furniture') or [])} outdoor furniture symbol(s) in the strip; the code read a {sp.get('kind')} ({dec.get('reason')})"
            + _reach_text(src, sp, st),
            options=["loggia", "balcony", "terrace", "not_outdoor", "keep"])
    for row in strip_site.get("outdoor_strips_listed") or []:
        if not isinstance(row, dict) or not row.get("id") or row.get("answer"):
            continue
        dec = row.get("decision") or {}
        add("outdoor_kind", row.get("level_id"), [row["id"]], None,
            {"kind": None, "above": dec.get("above"), "above_cover": dec.get("above_cover"), "guard": row.get("guard_kind"), "area_m2": row.get("area_m2"),
             "furniture": [], "outer_line": (row.get("outer_line") or {}).get("kind"), "built": False},
            f"strip {row['id']}: {row.get('area_m2')} m2 between a glazing wall and a continuous {(row.get('outer_line') or {}).get('kind')} outer line, closed at both ends; "
            f"{row.get('why_not')}" + _reach_text(src, None, row), options=["loggia", "balcony", "terrace", "not_outdoor", "keep"])
    # round S15 (R4): a plan whose block the code did not settle, or that is another block's than the one built (the block table is in the packet)
    bl = (src.sheets or {}).get("blocks")
    if isinstance(bl, dict):
        for row in bl.get("plans") or []:
            if not (row.get("decided_by") == "undecided" or row.get("table_vs_title") or (row.get("built") is False and row.get("block"))):
                continue
            tab = {b["tag"]: b.get("table") for b in bl.get("blocks") or []}
            add("region_block", None, [row["region"]], None,
                {"block": row.get("block"), "decided_by": row.get("decided_by"), "gross_m2": row.get("gross_m2"),
                 "outline_table": row.get("outline_table"), "table": tab, "built": bl.get("built")},
                f"plan {row['region']}: {row.get('reason')}" + (f"; {row['table_vs_title']}" if row.get("table_vs_title") else ""),
                region=row["region"], options=list(bl.get("tags") or []))
    # a region that holds two drawings: recorded only (no proposal kind answers it)
    for sp in region_splits(src, draft, p):
        add("region_split", sp["level"], [sp["region"]], None, {"titles": sp["titles"]},
            f"region {sp['region']} holds {len(sp['titles'])} drawing titles apart: "
            + "; ".join(f"{t['id']} '{t['text']}' ({t['class']})" for t in sp["titles"][:4]), region=sp["region"])
    # a titled plan in a region that is no level's plan: the reading read no level from it (round R4, cause 7)
    for up in unassigned_plans(src, draft, p):
        add("region_split", up["level"], [up["region"]], None, {"titles": up["titles"], "unassigned": True},
            f"region {up['region']} (class {next((r.get('class') for r in draft['regions'] if r['id'] == up['region']), None)}) holds the title of a "
            f"plan the reading made no level of: " + "; ".join(f"{t['id']} '{t['text']}' ({t['class']})" for t in up["titles"][:4]),
            region=up["region"])
    # round S13: every drawn elevation or section view gets its typed question (the rule reader's table is the draft the reader corrects), and
    # every region of class section, elevation or other that read no view is asked its class
    views = draft.get("elevations") or []
    for v in views[:p["elevation_views_max"]]:
        add("elevation_view", None, [v["id"]], None,
            {"side": v.get("side"), "class": v.get("class"), "width_m": v.get("width_m"), "storey_lines": [s["id"] for s in v["storey_lines"] if s["floor"]],
             "ground": (v.get("ground") or {}).get("id"), "roof": {"id": v["roof"].get("id"), "type": v["roof"].get("type")},
             "parapet": (v.get("parapet") or {}).get("id"), "balconies": [b["id"] for b in v.get("balconies") or []],
             "bands": [b["id"] for b in v.get("bands") or []], "setbacks": len(v.get("silhouette") or []), "openings": v.get("openings")},
            f"the drawn {v.get('class')} {v['id']} ({v.get('side')}, {v.get('title')!r}, {v['width_m']} m wide, heights {v['z_is']}): which "
            f"line is the floor of which level (`storey_line`), the ground line (`ground_line`), the roof's lines and type (`roof_line`), the parapet, the "
            f"balcony slabs and the cornice bands, the set-backs per storey; point at the ids of `draft.json` `elevations` or a box on the view's pictures",
            region=v["region"], options=["storey_line", "ground_line", "roof_line", "roof_spring", "parapet", "balcony", "setback", "band"])
        gc = v.get("ground_conflict")
        if gc:                                                  # review S13 pass 2 R1: a ground line that contradicts the plan's marks is the reader's question
            add("elevation_ground_conflict", None, [gc["elevation_id"]] + gc["mark_ids"][:6], None,
                {"elevation": {"z": gc["z"], "id": gc["elevation_id"]}, "marks": [{"z": m["z"], "id": m.get("id")} for m in gc["marks"]], "default": "keep_marks"},
                f"the ground line {gc['elevation_id']} of {v['id']} is at {gc['z']:.2f} m, the plan's level marks on the {gc['axis']} side stand up to "
                f"{gc['worst_m']:.2f} m away ({', '.join(str(m['z']) for m in gc['marks'])}; more than {gc['tol_m']} m): keep the marks (no answer), or answer "
                f"`ground_line` at the line with `\"prefer\": \"elevation\"` when the drawing's ground line is right",
                region=v["region"], options=["keep_marks", "ground_line"])
        eaves = v.get("roof_eaves_drawn")
        for sp in v.get("roof_springs") or []:                  # review S13 pass 1 R3: a spring mark that contradicts the drawn eaves is the reader's question
            if eaves and sp.get("z") is not None and abs(sp["z"] - eaves["value"]) > p["elevation_roof_tol_m"]:
                add("elevation_roof_conflict", None, [sp["id"]], None,
                    {"section": {"z": eaves["value"], "ids": eaves["ids"], "source": eaves["source"]},
                     "elevation": {"z": sp["z"], "id": sp["id"], "text": sp.get("text")}, "default": "keep_section"},
                    f"the roof's drawn eaves ({eaves['source']}, {', '.join(eaves['ids']) or 'no id'}) stand at {eaves['value']:.2f} m, the level mark "
                    f"{sp['id']} ({sp.get('text')!r}) of {v['id']} stands at a drawn line at {sp['z']:.2f} m: keep the section's eaves (no answer), or "
                    f"answer `roof_spring` at the mark with `\"prefer\": \"elevation\"` when the drawing's own marks say the roof springs there",
                    region=v["region"], options=["keep_section", "roof_spring"])
    seen_regions = {v["region"] for v in views}
    for r in draft["regions"]:
        if r.get("class") in ("section", "elevation", "other") and r["id"] not in seen_regions and (r.get("features") or {}).get("entities", 0) >= p["elevation_region_entities_min"] \
                and r.get("use") != "ignored":
            add("elevation_region", None, [r["id"]], None, {"class": r.get("class"), "method": r.get("class_method"), "title": r.get("title")},
                f"region {r['id']} (class {r.get('class')}) read no elevation or section view: is it a section, an elevation (which side), a "
                f"detail, a site sheet or none of these? A section has a cut line, an elevation a facade side", region=r["id"],
                options=["section", "elevation", "detail", "site_plan", "other"])
    # regions no rule decided
    for r in draft["regions"]:
        if r.get("use") == "ignored" and r.get("class") in ("detail", "title_block", "legend", "table", "schedule"):
            continue
        weak_class = r.get("class_method") not in ("title", "geometry") or (r.get("class_confidence") or 0.0) < 0.75
        if weak_class and (r.get("features") or {}).get("entities", 0) >= 20:
            add("region", r.get("level"), [r["id"]], None,
                {"class": r.get("class"), "method": r.get("class_method"), "confidence": r.get("class_confidence"),
                 "title": r.get("title")}, f"region {r['id']}: class {r.get('class')} by {r.get('class_method')} "
                f"(confidence {r.get('class_confidence')})", region=r["id"])
    from wenart.schema import contracts as K

    bad = K.check_elevation_questions(qs)
    if bad:
        raise ValueError("the elevation questions break their contract: " + "; ".join(bad[:3]))
    qs.sort(key=lambda q: (_prio(q), str(q["level"]), str(q["points_at"][:1]), str(q.get("why"))[:40]))
    for i, q in enumerate(qs):
        q["id"] = f"q{i + 1:03d}"
    return qs
