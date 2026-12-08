"""Which questions the bake-off asks (pure: lists in, lists out; nothing is rendered here).

What: the picks of every source, balanced across projects so that no project fills a question kind:

- ``fix_projects``: the projects the pre-flight stored as ``fix before a pod run`` (``results/preflight/latest.md``);
- ``loop_findings``: the open findings of the vision loop of the causes the bake-off asks about, one question kind per
  cause (``CAUSE_KIND``), the decision the reader logged for a line set or a gap decides between Q5 and Q6;
- ``truth_entries``: the user's sparse revisions (``results/reading_truth/<p>.json``): a present entry is a positive
  label, an absent one (the user removed it) a negative one;
- ``balanced``: a round robin over the projects, fix projects first.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Callable, Iterable, Optional, Sequence

from wenart.read_bakeoff import schemas as S

FIX_VERDICT = "fix before a pod run"
LOOP_CAUSES = ("slab", "stair", "opening_type", "room_merged", "room_missing", "wall_missing", "level_missing")
CAUSE_KIND = {"slab": S.Q8, "stair": S.Q7, "opening_type": S.Q6, "room_merged": S.Q9, "room_missing": S.Q9,
              "wall_missing": S.Q5}
LINE_DECISIONS = ("wall_or_notation", "thin_wall", "wall_join")

# How many real items of each kind (the brief: about 60 real in all).
LOOP_PER_KIND = 5
TRUTH_PER_KIND = 3
Q1_TOTAL, Q1_PER_PROJECT = 12, 2
Q2_TOTAL = 6
Q3_TOTAL = 4
Q4_TOTAL = 6
MAX_PROJECTS = 12


def slug(text: str, n: int = 6) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:n]


def fix_projects(preflight_md: Path) -> list:
    """The projects of the pre-flight summary table whose verdict is ``fix before a pod run``."""
    out = []
    for line in Path(preflight_md).read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[1] == FIX_VERDICT and cells[0] not in ("project", "---"):
            out.append(cells[0])
    return sorted(out)


def balanced(cands: Sequence, n: int, project_of: Callable, first: Sequence[str] = (), key: Optional[Callable] = None) -> list:
    """Round robin over the projects (those named in ``first`` before the others, then by name), the candidates of one
    project in ``key`` order, until ``n`` are taken."""
    by: dict = {}
    for c in cands:
        by.setdefault(project_of(c), []).append(c)
    for v in by.values():
        v.sort(key=key) if key else None
    order = [p for p in first if p in by] + sorted(p for p in by if p not in first)
    out: list = []
    i = 0
    while len(out) < n and any(by[p] for p in order):
        p = order[i % len(order)]
        if by[p]:
            out.append(by[p].pop(0))
        i += 1
    return out


def loop_kind(finding: dict) -> Optional[str]:
    """The question kind of an open loop finding: a logged decision on a line set is a Q5, on a gap a Q6; else the kind of
    its cause (slab Q8, stair Q7, opening type Q6, rooms Q9); None for a cause not asked about."""
    cause = finding.get("cause")
    if cause not in CAUSE_KIND:
        return None
    dec = finding.get("decision") or {}
    if dec.get("kind") in LINE_DECISIONS and dec.get("id") and "/" not in str(dec.get("id")):
        return S.Q5 if cause != "opening_type" else S.Q6
    return CAUSE_KIND[cause]


def loop_candidates(findings: Iterable[dict], allowed: Optional[set] = None) -> dict:
    """Open findings of the asked causes by question kind. A finding of cause wall_missing needs the reader's logged line
    decision (Q5); a Q5 from any other cause only when the decision names plain DXF handles."""
    by: dict = {k: [] for k in (S.Q5, S.Q6, S.Q7, S.Q8, S.Q9)}
    for f in findings:
        if f.get("status") != "open" or not f.get("place") or not f.get("project"):
            continue
        if allowed is not None and f["project"] not in allowed:
            continue
        k = loop_kind(f)
        if k is None:
            continue
        dec = f.get("decision") or {}
        if f.get("cause") == "wall_missing" and k != S.Q5:
            continue
        if k == S.Q5 and not (dec.get("id") and "/" not in str(dec["id"])):
            continue                                     # a line question needs the logged line set to highlight
        by[k].append(f)
    return by


def truth_entries(truth: dict) -> list:
    """The positive and negative labels of one project's sparse truth file as flat records ``{kind, level, entry,
    present}`` (kinds doors, windows, openings, stairs, rooms, walls)."""
    out = []
    for lv, d in sorted((truth.get("per_level") or {}).items()):
        for kind, arr in sorted(d.items()):
            for e in arr:
                out.append({"project": truth.get("project"), "level": lv, "kind": kind, "entry": e,
                            "present": not e.get("absent")})
    return out


TRUTH_KIND = {"doors": S.Q6, "windows": S.Q6, "openings": S.Q6, "stairs": S.Q7, "rooms": S.Q9, "walls": S.Q5}


def truth_candidates(records: Iterable[dict]) -> dict:
    """Truth records by question kind; only entries the item can be labelled from: a door, window or opening (present
    or absent), a stair with a drawn turn, a present room with a label, a wall segment with both ends."""
    by: dict = {k: [] for k in (S.Q5, S.Q6, S.Q7, S.Q9)}
    for r in records:
        k = TRUTH_KIND.get(r["kind"])
        e = r["entry"]
        if k is None:
            continue
        if k == S.Q6 and not e.get("center"):
            continue
        if k == S.Q7 and not (r["present"] and e.get("center") and str(e.get("turn") or "").upper() in ("U", "L")):
            continue
        if k == S.Q9 and not (r["present"] and e.get("polygon") and e.get("label")):
            continue
        if k == S.Q5 and not (e.get("start") and e.get("end")):
            continue
        by[k].append(r)
    return by


def title_key(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().upper())


def pick_regions_q1(sheets: dict, n: int) -> list:
    """Up to ``n`` regions of one project for Q1: one of each class the reader gave, least confident first."""
    regs = [r for r in sheets.get("regions") or [] if r.get("box")]
    regs.sort(key=lambda r: (float(r.get("class_confidence") or 0.0), r["id"]))
    out: list = []
    seen: set = set()
    for r in regs:
        if r.get("class") not in seen:
            out.append(r)
            seen.add(r.get("class"))
        if len(out) == n:
            return out
    for r in regs:
        if r not in out and len(out) < n:
            out.append(r)
    return out
