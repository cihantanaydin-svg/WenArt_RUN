"""What the user taught the architect (pure; 25 Oct 2026, user: "the architect should be able to ask the questions
or corrections I was asking all along the build time of this project; use AI to understand what I was asking all
along and continue to develop itself with the future requests").

What: ``architect_lessons.json`` holds every request and correction of the user as a general lesson: the user's
words, the lesson in one sentence, the question the architect asks every project, the rules that check it
(``checks``: ``architect.ORDER`` ids, or ``build`` for what the build does by itself) and its status (``rule``,
``built``, ``open``, ``process``). ``lessons()`` loads them; ``status_rows(review)`` joins them with a review's
questions (how each lesson's rules came out on this building); ``report_md`` is the section of ``architect.md``;
``prompt_text`` is what the AI architect is told the user cares about; ``add_lesson`` appends a new one (the AI
turns a request into a lesson: ``wenart.agent.lessons``).

Why: a correction the user made once must never be needed again, on any project: each becomes a rule or, until a
rule exists, a point the AI architect checks on every run and reports.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Optional

LESSONS_FILE = Path(__file__).with_name("architect_lessons.json")
STATUSES = ("rule", "built", "open", "process")
AREAS = ("facade", "roof", "site", "openings", "access", "process", "views", "daylight", "plan", "furniture",
         "decor", "terrace", "details", "library", "reading", "lighting", "cameras", "materials", "other")


def load(path: Optional[Path] = None) -> dict:
    p = Path(path or LESSONS_FILE)
    if not p.is_file():
        return {"version": 1, "lessons": []}
    return json.loads(p.read_text(encoding="utf-8"))


def lessons(path: Optional[Path] = None) -> list[dict]:
    return [x for x in load(path).get("lessons") or [] if isinstance(x, dict) and x.get("id")]


def status_rows(review_rec: Optional[dict], path: Optional[Path] = None) -> list[dict]:
    """One row per lesson: ``{"id", "lesson", "status", "checks", "result"}``; ``result`` says how its rules came out
    on this building (``ok`` / ``fixed`` / ``open`` / ``not asked``), ``build`` for what the build does itself."""
    by = {q["id"]: q for q in (review_rec or {}).get("questions") or []}
    rows = []
    for x in lessons(path):
        results = []
        for rid in x.get("checks") or []:
            if x.get("area") == READING_AREA and rid != "build":
                results.append(f"measured by {rid}")             # a reading measure, not one of the architect's questions
            elif rid == "build":
                results.append("build")
            elif rid in by:
                q = by[rid]
                c = q.get("counts") or {}
                results.append(f"{rid} {q.get('status')}" + (f" ({c.get('open', 0)} open)" if c.get("open") else ""))
            else:
                results.append(f"{rid} not asked")
        rows.append({"id": x["id"], "lesson": x.get("lesson"), "status": x.get("status"),
                     "checks": x.get("checks") or [], "result": ", ".join(results) or x.get("status")})
    return rows


def report_md(review_rec: Optional[dict], path: Optional[Path] = None) -> list[str]:
    """The ``architect.md`` section: every lesson and how its rules came out here; open lessons are named."""
    rows = status_rows(review_rec, path)
    if not rows:
        return []
    out = ["", "## What the user taught me", "",
           f"{len(rows)} lessons from the user's requests and corrections (wenart/blender/architect_lessons.json); "
           f"each is checked on every project.", "", "| Lesson | What I check | Here |", "|---|---|---|"]
    for r in rows:
        out.append(f"| {r['id']} | {r['lesson']} | {r['result']} |")
    left = [r["id"] for r in rows if r["status"] == "open"]
    if left:
        out += ["", f"Open lessons (no rule yet; the AI architect checks them): {', '.join(left)}"]
    return out


# the area of the lessons that teach the reading stage (the reading agent, its gate, the standing rule, the reading's checks): the architect of the
# furnished building never takes them (review pass 4, cause 9), the reading agent's prompt takes only them
READING_AREA = "reading"
PROMPT_LIMIT = 40
# PHRASES (never a single common word, never a round label) that name the reading stage's own things: a request that holds one is of the reading area
# when nobody gave it an area (review pass 5, item 5: "reading", "proposal", "anchor", "pinned", "gate" are words of the furnished building too: "a living
# room keeps one anchor piece", "a kitchen proposal", "pinned to the plot boundary")
READING_WORDS = ("reading agent", "reading_agent", "reasoning reader", "reading check", "reading_check", "self-check", "self check", "fit rule",
                 "standing decision", "published file", "packet identity", "stacking anchor", "pre-flight", "finding verdict", "finding_verdict",
                 "proposals file", "structure loop", "the packet", "a packet", "stored reading", "hull closure", "hull completion", "structure reader",
                 "loop finding", "line set", "findings by identity", "reader builds", "gate must compare")
# phrases the guess strips first: the furnished building's architect has a self-check of its own ("the architect's self-check lists the sofa"), which is
# not the reading's (R5 item 3: a false positive of the word "self-check")
NOT_READING_PHRASES = ("architect's self-check", "architect's self check", "architect self-check", "architect self check", "architects self-check")


# a packet COUNTED ("a packet of two towels", "packets of 12 screws") is a thing of the furnished building, not the reading agent's packet: such a phrase is taken
# out of the text before the guess (R5 review 1.4: the false positive is excluded, the phrase "the packet" stays a reading phrase)
NOT_READING_PATTERNS = (r"\bpackets? of (?:\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten|twelve|dozen|several|some|many)\b",)


def guess_area(text: str) -> str:
    """The area of a request nobody classified: ``reading`` when it holds a phrase of ``READING_WORDS`` (after the phrases of ``NOT_READING_PHRASES``
    are taken out), else ``other``. Only a guess: an area that is given (``--area``, a model's) is used as it is."""
    low = str(text or "").lower().replace("\u2019", "'")
    for ph in NOT_READING_PHRASES:
        low = low.replace(ph, " ")
    for pat in NOT_READING_PATTERNS:
        low = re.sub(pat, " ", low)
    return READING_AREA if any(w in low for w in READING_WORDS) else "other"


def is_architect_area(area: Optional[str]) -> bool:
    return str(area or "other") != READING_AREA


# a reading lesson names its measure in ``checks`` (the architect's rule ids are of the furnished building): ``RC<n>`` or ``RC<n>:<rule>`` (a reading check),
# ``gate:<name>`` (one of the round gates), ``test:<file>::<test>`` (a test of the repository); ``build`` as for every lesson. Review pass 5, item 7: a reading
# lesson is measured by one of these or shown to the reader in the packet; nothing consumed the area before.
READING_GATES = ("score", "regress", "preflight", "replay", "fuzz", "reading_agent")


def _reading_check_ids(root: Path) -> set:
    """Every reading check id the package defines: ``reading_check.CHECKS`` and the dicts of the other modules (``"RC<n>": "name"``)."""
    import re

    from wenart import reading_check as RCK

    ids = set(RCK.CHECKS)
    for f in (root / "wenart" / "reading_check").glob("*.py"):
        ids.update(re.findall(r"""["'](RC\d+)["']\s*:\s*["']""", f.read_text(encoding="utf-8")))
    return ids


def _reading_check_has_rule(root: Path, rule: str) -> bool:
    """Does the reading check package name ``rule`` (a quoted word of its sources: the ``rule`` of a finding, a constant)?"""
    import re

    pat = re.compile(r"""["']""" + re.escape(rule) + r"""["']""")
    return any(pat.search(f.read_text(encoding="utf-8")) for f in (root / "wenart" / "reading_check").glob("*.py"))


def _test_exists(f: Path, name: str) -> bool:
    """Is ``name`` a test DEFINED in the file: a function of the module or a method of a class (``Class::test``), found in the syntax tree, never by a
    text search (a comment or a string that holds ``def name(`` is no test); a parametrized id (``test[case]``) names its test; a helper nested inside a
    function is no test; the name must start with ``test``."""
    import ast

    try:
        tree = ast.parse(f.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return False
    *classes, fn = name.split("[")[0].split("::")
    if not fn.startswith("test"):
        return False
    scope = tree.body
    for cname in classes:
        cls = next((n for n in scope if isinstance(n, ast.ClassDef) and n.name == cname), None)
        if cls is None:
            return False
        scope = cls.body
    return any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == fn for n in scope)


def reading_measure_problems(x: dict, root: Optional[Path] = None) -> list:
    """What is wrong with the measures a reading lesson names (empty when every one resolves): a reading check that is not defined (or a rule it never
    names), a gate that is none of ``READING_GATES``, a test that is not defined in its file."""
    root = Path(root) if root else LESSONS_FILE.resolve().parents[2]
    out = []
    for c in x.get("checks") or []:
        c = str(c)
        if c == "build":
            continue
        if c.startswith("RC"):
            rc, sep, rule = c.partition(":")
            if rc not in _reading_check_ids(root):
                out.append(f"{c}: no such reading check")
            elif sep and (not rule or not _reading_check_has_rule(root, rule)):
                out.append(f"{c}: the reading check {rc} names no rule {rule!r}")
        elif c.startswith("gate:"):
            if c[5:] not in READING_GATES:
                out.append(f"{c}: no such gate (one of {', '.join(READING_GATES)})")
        elif c.startswith("test:"):
            path, _, name = c[5:].partition("::")
            f = root / path
            if not (f.is_file() and name and _test_exists(f, name)):
                out.append(f"{c}: no such test")
        else:
            out.append(f"{c}: not a measure of a reading lesson (RC<n>, gate:<name>, test:<file>::<test>)")
    return out


def reading_lessons(path: Optional[Path] = None, limit: Optional[int] = None) -> list:
    """The reading lessons the packet shows the reader (never ``process``): those with no measure first, newest first, then the measured ones, at most
    ``limit`` (``reading_agent`` parameter ``reading_lessons_limit``). A lesson with no measure is shown or it is nowhere."""
    if limit is None:
        from wenart.reading_agent import params

        limit = int(params()["reading_lessons_limit"])
    xs = [x for x in lessons(path) if x.get("area") == READING_AREA and x.get("status") != "process" and x.get("lesson")]
    unmeasured = sorted((x for x in xs if not x.get("checks")), key=lambda x: (str(x.get("date") or ""), x["id"]), reverse=True)
    measured = sorted((x for x in xs if x.get("checks")), key=lambda x: (str(x.get("date") or ""), x["id"]), reverse=True)
    return (unmeasured + measured)[:limit]


def prompt_text(path: Optional[Path] = None, limit: int = PROMPT_LIMIT, consumer: str = "architect") -> str:
    """The lessons as a consumer's guidance (the user's preferences, newest first).

    ``consumer`` ``architect`` (the AI architect of the furnished building): the newest ``limit`` lessons of the architect's own areas (every area but
    ``reading``; never a ``process`` lesson), chosen PER AREA, so no area that has lessons is left out: newest first across the areas, round-robin (the
    area with the newest lesson first, one lesson of each area in turn) until ``limit``. ``consumer`` ``reading`` (the reading agent): the newest
    ``limit`` lessons of the ``reading`` area. Review pass 4, cause 9: the newest 40 of all areas were 40 reading lessons, and the architect's prompt
    held no furniture, decor, terrace or site lesson."""
    if consumer == "reading":           # the reading agent's guidance is the packet's own section (``reading_lessons``: the unmeasured first)
        lines = [f"- {x['lesson']}" for x in reading_lessons(path, limit)]
        return "What the user has taught us (apply it to every choice):\n" + "\n".join(lines) if lines else ""
    xs = [x for x in lessons(path) if x.get("status") != "process" and x.get("area") != "process" and x.get("lesson")]      # how we work: no prompt takes it
    xs = [x for x in xs if is_architect_area(x.get("area"))]
    newest = lambda x: (str(x.get("date") or ""), x["id"])      # noqa: E731
    by: dict = {}
    for x in sorted(xs, key=newest, reverse=True):
        by.setdefault(x.get("area") or "other", []).append(x)
    order = sorted(by, key=lambda a: newest(by[a][0]), reverse=True)
    chosen: list = []
    depth = 0
    while len(chosen) < limit and any(len(by[a]) > depth for a in order):
        for a in order:
            if len(by[a]) > depth and len(chosen) < limit:
                chosen.append(by[a][depth])
        depth += 1
    chosen.sort(key=newest, reverse=True)
    lines = [f"- {x['lesson']}" for x in chosen]
    return "What the user has taught us (apply it to every choice):\n" + "\n".join(lines) if lines else ""


def reading_md(path: Optional[Path] = None, limit: Optional[int] = None, chars: Optional[int] = None) -> list:
    """The packet's section for the reading agent (``packet.md``): the reading lessons (``reading_lessons``), one line each, cut to ``chars``
    (``reading_lesson_chars``); ``[]`` when there are none."""
    if chars is None:
        from wenart.reading_agent import params

        chars = int(params()["reading_lesson_chars"])
    shown = reading_lessons(path, limit)
    if not shown:
        return []
    out = ["## What the user has taught us about reading", "",
           "The user's requests and corrections about how the drawings are read, how a round is gated and how a building is completed from what they say. Each stands for every "
           "project; the id names the whole text (`wenart/blender/architect_lessons.json`). A lesson that names a measure (a reading check, a gate, a test) is measured by it.", ""]
    for x in shown:
        text = " ".join(str(x["lesson"]).split())
        out.append(f"- **{x['id']}** " + (text if len(text) <= chars else text[:chars].rsplit(" ", 1)[0] + " ...") + (f" (measured by {', '.join(x['checks'])})" if x.get("checks") else ""))
    return out + [""]


def next_id(items: list[dict]) -> str:
    n = max([int(str(x["id"])[2:]) for x in items if str(x.get("id", "")).startswith("UL")
             and str(x["id"])[2:].isdigit()] or [0])
    return f"UL{n + 1:02d}"


def add_lesson(request: str, lesson: Optional[str] = None, *, area: Optional[str] = None, question: Optional[str] = None,
               checks: Optional[list] = None, status: str = "open", path: Optional[Path] = None,
               date: Optional[str] = None) -> dict:
    """Append one lesson (``lesson`` None: the request itself, ``open``) and write the file. Returns the record."""
    p = Path(path or LESSONS_FILE)
    data = load(p)
    items = data.setdefault("lessons", [])
    rec = {"id": next_id(items), "date": date or time.strftime("%Y-%m-%d", time.gmtime()),
           "area": area if area in AREAS else guess_area(f"{request} {lesson or ''}"), "status": status if status in STATUSES else "open",
           "checks": [str(c) for c in checks or []], "request": request.strip(),
           "lesson": (lesson or request).strip(), "question": (question or "").strip() or None}
    items.append(rec)
    data["updated"] = rec["date"]
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return rec
