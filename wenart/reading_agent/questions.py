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
| ``region`` | a region class no title and no geometry rule decided | ``region_class`` |

Why: the packet asks first what the pipeline knows it does not know, with the draft's answer and a crop, so the reader's time
goes where the rule reader is unsure; everything else in the draft it may still change by proposal.

How: pure; the order is the order of the reader's attention (critical findings, completions, stairs, low levels, major findings,
loop findings by cause, weak decisions, regions); the images are drawn for the first ``max_question_images`` questions.
"""
from __future__ import annotations

from typing import Optional

from wenart.reading_agent.source import Source

ANSWER_KINDS = {"line_set": "line_role", "gap": "opening_type", "stair": "stair_route", "completion": "completion",
                "region": "region_class", "level_low": "storey"}
PRIORITY = ("self_check_critical", "completion", "stair", "level_low", "self_check_major", "loop_finding", "line_set", "gap",
            "region", "self_check_other")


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
        add("loop_finding", r.get("level"), list(r.get("element_ids") or []), r.get("place"),
            {"check": r.get("check"), "kind": r.get("kind"), "cause": r.get("cause")}, r.get("description") or "",
            loop_id=r.get("id"), crop=r.get("crop"))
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
    qs.sort(key=lambda q: (_prio(q), str(q["level"]), str(q["points_at"][:1]), str(q.get("why"))[:40]))
    for i, q in enumerate(qs):
        q["id"] = f"q{i + 1:03d}"
    return qs
