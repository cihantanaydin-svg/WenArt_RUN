"""The storey count as an open point of the architect (6 Nov 2026; real21: one typical floor drawn, no count anywhere).

What: ``review(building)`` returns the architect's question N1 (``QUESTION``) about the storeys the reading inferred
(``level_inference.storeys``, ``wenart/sheets/storeys.py``): one answer on the element ``storeys`` with what was found
(the count, the rule that gave it, a guess said so), the options (``keep`` the inferred count, its ``default``, or
``storey_count`` with another count) and the question for the user; nothing when no storey was inferred.
``act_storey_count(building, key, ans, count)`` carries an answer out: the count is recorded on the building
(``level_inference.storeys.answer``); the storeys themselves are read, not built, so the next reading builds that many
(it reads the brief's ``storeys`` and the project's ``architect_answers.json`` key ``N1:storeys``).

Why: CLAUDE.md: the architect carries out the safe default of every open point and the AI architect may change a
default; the storey count of a building whose documents do not give it is such a decision, and the user must be able
to give the real number.

A count that is only a guess (the type default) names the evidence the documents miss (the ladder's empty rungs: a
section or elevation, a title listing the floors, an area table's total, a zoning text) and, when a lift is drawn,
that a lift suggests at least ``LIFT_STOREYS_MIN`` storeys: assumed (Turkish zoning rules are said to make a lift
mandatory from 4 storeys, Planlı Alanlar İmar Yönetmeliği art. 34 per a search summary; not verified from the
regulation's text in this session). The storeys it counts are read with ``reading_confidence: low``
(``completion._storeys``; the coordinator's decision of 12 Nov 2026).

How: pure; the severity is the record's (major for a type default's guess, minor for a count from the documents).
"""
from __future__ import annotations

from typing import Optional

from wenart.blender import architect_actions as AA

LIFT_STOREYS_MIN = 4            # a drawn lift suggests at least this many storeys (assumed; the module docstring)
MISSING = {"section": "a section or elevation naming the storeys", "title": "a title listing the floors",
           "area_table": "an area table with the total floor area", "zoning": "a zoning text (KAT ADEDİ, Hmax, emsal)"}


def missing_evidence(st: dict) -> list:
    """What the documents miss for the storey count (pure): the ladder's document rungs that gave no count."""
    return [MISSING[r["rung"]] for r in st.get("ladder") or [] if r.get("rung") in MISSING and r.get("count") is None]

QUESTION = {"id": "N1", "topic": "storeys",
            "question": "How many storeys does the building have? The documents draw fewer than the evidence says; the "
                        "reading inferred the rest (the top drawn plan repeats on them).",
            "why": "a block built one storey high, or two storeys too high, is the first thing the exterior views show"}


def review(building: dict) -> Optional[dict]:
    """The N1 question record (the module docstring), or None without inferred storeys."""
    st = (building.get("level_inference") or {}).get("storeys") or {}
    op = st.get("open_point") or {}
    if not op or not (st.get("inferred") or st.get("built") is False):
        return None
    q = dict(QUESTION, severity=op.get("severity") or "minor", answers=[], status="ok")
    count = int(op.get("default") or st.get("count") or 0)
    built = [i["level_id"] for i in st.get("inferred") or [] if i.get("built", True)]
    answer = st.get("answer")
    found = (f"{count} storeys from {str(st.get('rule')).replace('_', ' ')} (confidence {st.get('confidence')})"
             + (f", a guess: {st.get('guess_note')}" if st.get("guess") else "")
             + f"; inferred: {', '.join(built) or 'none'}")
    mixed = _plan_levels_of_blocks(st)
    if mixed:
        found += f"; {mixed}"
    if st.get("guess"):
        miss = missing_evidence(st)
        found += (f"; read with low confidence. The documents miss: {'; '.join(miss) or 'no count anywhere'}"
                  + (f". A lift is drawn: a lift suggests at least {LIFT_STOREYS_MIN} storeys (assumed: Turkish "
                     f"zoning rules, not verified)" if int((st.get("signals") or {}).get("lifts") or 0) > 0 else ""))
    if answer:
        q["answers"].append({"element": "storeys", "found": found, "change": f"answered: {answer['count']} storeys "
                             f"({answer.get('by')}); the next reading builds them", "open": False})
        return q
    opts = [AA.option("keep", f"keep the inferred {count} storeys")]
    opts += [AA.option("storey_count", f"{n} storeys", count=n) for n in op.get("options") or [] if n != count]
    q["answers"].append({"element": "storeys", "found": found, "change": None, "open": True, "where": None,
                         "options": opts, "default": "keep",
                         "ask": f"{op.get('question')}{('. ' + mixed[:1].upper() + mixed[1:]) if mixed else ''}. Give the real number in the brief (storeys: N) or answer "
                                f"{op.get('key')}."})
    _ground_answers(q, st)
    q["status"] = "open"
    return q


def _plan_levels_of_blocks(st: dict) -> str:
    """13 Dec 2026 (structure round S1, review pass 3): where the storey count is the brief's plan-level mapping (rung
    ``plan_levels``) and the drawing holds the plans of several blocks, the question says so: the count comes from a mapping that
    put plans of several blocks into one stack, no drawn rung (section, title, area table, zoning) confirms it, and which plans
    are built, which are another block and which fit no block (with the reason of each) (pure; "" otherwise)."""
    rec = st.get("blocks")
    if not isinstance(rec, dict) or st.get("rule") != "plan_levels":
        return ""
    parts = []
    for x in rec.get("plans") or []:
        if not isinstance(x, dict):
            continue
        if x.get("block") not in (None, rec.get("built")) and not x.get("shared"):
            parts.append(f"{x.get('region')} is block {x.get('block')} ({x.get('reason') or 'another block'})")
        elif x.get("built") is False:
            parts.append(f"{x.get('region')} is left out ({x.get('fit_reason') or x.get('reason') or 'fits no block'})")
    return (f"the count of {st.get('count')} comes from the brief's plan-level mapping, which put plans of several blocks "
            f"({', '.join(rec.get('tags') or [])}) into one stack; no drawn rung (section, title, area table, zoning) confirms it"
            + (f"; block {rec.get('built')} is built, " + "; ".join(parts) if parts else f"; block {rec.get('built')} is built"))


def _ground_answers(q: dict, st: dict) -> None:
    """13 Nov 2026 (R10 (4), R43): the inferred ground floor's own questions (``ground_floor.questions``: the cut to
    the footprint, the entrance hall), each an answer of N1 whose safe default keeps the inference."""
    for gq in ((st.get("ground_floor") or {}).get("questions") or []):
        q["answers"].append({"element": gq["element"], "found": gq["found"], "change": None, "open": True,
                             "where": None, "options": [AA.option("keep", gq["keep"])], "default": "keep",
                             "ask": gq["ask"]})


def act_storey_count(building: dict, key: str, ans: dict, count) -> tuple[bool, str]:
    """An answer's count recorded on the building (the module docstring); False with the reason for a bad count."""
    st = (building.get("level_inference") or {}).get("storeys")
    if not isinstance(st, dict) or not st.get("open_point"):
        return False, "no storey count to answer"
    try:
        n = int(count)
    except (TypeError, ValueError):
        return False, f"not a storey count: {count!r}"
    if not 1 <= n <= 60:
        return False, f"not a storey count: {n}"
    st["answer"] = {"count": n, "by": ans.get("by", "user"), "key": key, "reason": ans.get("reason") or ans.get("answer")}
    return True, (f"the building has {n} storeys (was {st.get('count')}): recorded; the storeys are read, so the next "
                  f"reading builds them (brief storeys: {n}, or architect_answers.json {key})")


# ------------------------------------------------------------------------------------- the block to build (round S1)
BLOCK_QUESTION = {"id": "N1b", "topic": "blocks",
                  "question": "The drawing holds the plans of two or more blocks; their plans cannot be stacked into one house. "
                              "Which block should be built?",
                  "why": "plans of two blocks stacked into one house overhang each other and show each storey's own windows"}


def review_block(building: dict) -> Optional[dict]:
    """13 Dec 2026 (structure round S1, ``wenart.sheets.blocks``): the architect's question N1b about the block the reading
    built (``level_inference.storeys.blocks``): one answer on the element ``block`` with the plans of every block, the block built
    and why, the options (``keep`` it, or ``build_block`` with another tag) and the question for the user; nothing when the drawing
    names no two blocks (pure)."""
    rec = ((building.get("level_inference") or {}).get("storeys") or {}).get("blocks")
    op = (rec or {}).get("open_point") or {}
    if not op:
        return None
    q = dict(BLOCK_QUESTION, severity=op.get("severity") or "major", answers=[], status="ok")
    plans = {b["tag"]: b["plans"] for b in rec.get("blocks") or []}
    found = (f"block {rec['built']} built by {rec['built_by']}: {rec['built_reason']}; plans "
             + "; ".join(f"block {t}: {', '.join(p)}" for t, p in plans.items())
             + (f"; not built: {', '.join(n['region'] for n in rec.get('not_built') or [])}" if rec.get("not_built") else ""))
    answer = rec.get("answer")
    if answer:
        q["answers"].append({"element": "block", "found": found, "change": f"answered: block {answer['block']} "
                             f"({answer.get('by')}); the next reading builds it", "open": False})
        return q
    opts = [AA.option("keep", f"keep block {rec['built']}")]
    opts += [AA.option("build_block", f"build block {t}", block=t) for t in op.get("options") or [] if t != rec["built"]]
    q["answers"].append({"element": "block", "found": found, "change": None, "open": True, "where": None, "options": opts,
                         "default": "keep", "ask": f"{op.get('question')}. Give the tag in the brief (blocks: {{build: X}}) or "
                                                   f"answer {op.get('key')}."})
    q["status"] = "open"
    return q


def act_build_block(building: dict, key: str, ans: dict, block) -> tuple[bool, str]:
    """An answer's block recorded on the building (``level_inference.storeys.blocks.answer``); False with the reason for a tag the
    drawing does not hold. The next reading builds it (it reads the brief's ``blocks.build`` and the project's
    ``architect_answers.json`` key ``N1b:block``)."""
    rec = ((building.get("level_inference") or {}).get("storeys") or {}).get("blocks")
    if not isinstance(rec, dict) or not rec.get("open_point"):
        return False, "no block to choose"
    if str(block) not in (rec.get("tags") or []):
        return False, f"not a block of this drawing: {block!r} (the blocks are {', '.join(rec.get('tags') or [])})"
    rec["answer"] = {"block": str(block), "by": ans.get("by", "user"), "key": key, "reason": ans.get("reason") or ans.get("answer")}
    return True, (f"block {block} is to be built (was {rec.get('built')}): recorded; the plans are read, so the next reading builds "
                  f"it (brief blocks: {{build: {block}}}, or architect_answers.json {key})")
