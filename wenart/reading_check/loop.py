"""The structure loop, CPU side (5 Dec 2026, round L1; docs/milestone15.md; user, 5 Dec 2026: "Do not focus on limited
number of projects. We need bigger general improvements. We can think on a loop that can run on several projects and
visual AI models can find the mistakes and close the loop").

What: three commands, ``python -m wenart.reading_check loop prepare|ingest|queue``, the CPU steps around one pod run of
the closed vision checks (RC15, ``critic.py``; the pod job is ``scripts/jobs/critic.sh`` with ``CRITIC_SETS=loop``).

- ``prepare --work DIR [--projects a,b]``: one critic input set named ``loop`` for every project, every check on
  (inventory, compare with the vector text, plausibility, the second look, the judge of the reading's own RC14, RC17 and
  RC18 findings), made with the existing ``critic.prepare`` (the level images, the facts, the questions, the floor texts,
  the vector text) and ``critic_judge.items_for_reading`` (the judge items on the same images, no level drawn twice). A
  project's readings are taken from DIR (a project with none is read there with the CPU reader, no AI answers). A budget
  keeps the pod short: at most ``--per-level`` calls a level (a project's pool); a project over its pool gives up
  compare questions only, a chunk at a time round-robin across its levels (every level keeps one chunk; the judge
  items, the inventory and the floor texts are never given up). The loop set is replaced as a whole by each prepare. A table: project, levels, calls, crops, estimated seconds.
- ``ingest --answers FILE --work DIR --out results/loop/<date>/``: the pod's ``answers.json`` (what ``critic ask``
  writes) becomes ``findings.json``: one record per finding with project, level, place (building metres), element ids,
  check, finding kind, trust (``models/critic_trust.json``), a close-up crop, and the reading's decision record at that
  place (``decided_by``, ``margin``, the rule). The critic's own findings are also stored as each reading's
  ``reading_check/critic.json`` (``critic.store``). A judge verdict ``reading_error`` is a finding too (the code check
  was right that something is off, and the model says the reading caused it).
- ``queue --findings FILE [--previous FILE]``: the cause queue: a fixed table (check, finding kind, decision record) ->
  cause kind (``wenart.audit.kinds``: the audit kinds where one exists, ``STRUCTURE_CAUSES`` for the structural ones),
  counts per cause and per project, the top causes with three crops each, ``queue.md`` and ``queue.json``; with
  ``--previous`` the diff by place within 0.5 m: gone, new, still there.

Why: the vision model finds, code decides. Every finding keeps its evidence (the place, the elements, the crop, the
answer's own fields) and its trust, the measured precision of its check and kind; nothing here changes the reading, the
truth files or any baseline. A cause is closed when its findings are gone and no new finding of any kind appears at the
changed places (CLAUDE.md: "findings removed" is the measure).

Status (6 Dec 2026, round L2): the loop must not report faults the reading does not have. Every finding carries a status:
``open`` (a cause a structure round can close), ``by_design`` (a rule of the reader, e.g. a service balcony, R27),
``refuted_by_code`` (the facts or the drawing's own texts say the model is wrong: a window onto a light well, a balcony
with a door, a point on blank paper whose text is drawn inside a read room, a text in a room schedule), ``unverified``
(an id the answer never names, or a point the code cannot place on the drawing) and ``stale`` (a finding of an older
reading that the current reading's facts no longer support; ``queue --current``). The model's answer is kept with its
reason; only open findings count as causes.
A listed room whose point lies on blank paper while the drawing writes that name in no room of the reading stays open at the
drawn text (``point_from_drawing`` keeps the model's point): code found the unread room itself.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import functools
import json
import math
import re
import subprocess
from pathlib import Path
from typing import Optional

REPO = Path(__file__).resolve().parents[2]
SET = "loop"
CALLS = ("plausibility", "inventory", "compare", "judge", "second")
PER_LEVEL_DEFAULT = 8              # calls a level may use (round 2: 5 a level on average, plus the judge items)
SECONDS_PER_CALL = 342.0 / 189.0   # round 2 (pod x4vgfcm85u18op): 189 calls in 342 s on the RTX PRO 6000
SETUP_S = 181 + 190                # pod 1: the setup, then the server ready (docs: results/critic/calibration.md)
POD_TARGET_MIN = 60.0              # the loop's pod stays under this (docs/milestone15.md §1)
MATCH_M = 0.5                      # the diff: a finding at the same place as an earlier one, within this many metres
DECISION_REACH_M = 0.75            # the reading's decision record nearest a finding, within this many metres
CROPS_PER_CAUSE = 3
CROP_PX = 400                      # a crop shows this many pixels of the 1600 px level image around the place ...
CROP_OUT_PX = 480                  # ... at this size, the drawing left, the model right
INFO = "info"
# round L2 (6 Dec 2026): what the code says about a finding. ``open`` stands (a fault of the reading, until a structure
# round removes it); the others are recorded and never counted as open causes: ``by_design`` (the reader decided it by
# a rule: a service balcony keeps its window), ``refuted_by_code`` (the facts of the reading the model saw hold what the
# model said was missing, or the drawing's own texts say the model's point is wrong), ``unverified`` (an element id or a
# point the code cannot find in the reading or the drawing), ``stale`` (the finding was true of an older reading; the
# current reading no longer has it)
STATUSES = ("open", "by_design", "refuted_by_code", "refuted_by_agent", "unverified", "stale")
STATUS_FIELDS = ("status", "status_reason", "refuted_by", "decided_by", "by_design", "label_check", "other_region",
                 "point_from_drawing")

# ============================================================================================ the cause table
# The fixed table (check, finding kind, decision record) -> cause kind. Rows are tried in order, the first match wins:
# ``(check, kinds, when, cause)``; ``kinds`` a tuple or "*", ``when`` the name of a predicate of ``PREDICATES`` on the
# reading's decision record at the place (None: any record or none). A cause is a key of
# ``wenart.audit.kinds.STRUCTURE_CAUSES`` or an audit kind of ``wenart.audit.kinds.KINDS``.
CAUSE_TABLE = (
    # a door above the ground with nothing in front: a gap the reader weakly called a door is an opening type fault;
    # otherwise the balcony or slab it should stand on is missing
    ("compare", ("door_into_air",), "weak_gap", "opening_type"),
    ("plausibility", ("door_into_air",), "weak_gap", "opening_type"),
    ("compare", ("door_into_air", "balcony_missing"), None, "slab"),
    ("plausibility", ("door_into_air", "balcony_no_door"), None, "slab"),
    ("inventory", ("balcony_missing",), None, "slab"),
    ("inventory", ("room_missing", "mirror_twin_missing"), None, "room_missing"),
    ("compare", ("room_missing",), None, "room_missing"),
    ("compare", ("room_not_in_drawing",), None, "room_merged"),
    ("inventory", ("stair_missing", "lift_missing"), None, "stair"),
    ("plausibility", ("stair_no_landing_door", "storey_no_stair_access"), None, "stair"),
    ("inventory", ("angled_wall_straight",), None, "wall_missing"),
    ("compare", ("angled_wall_straight",), None, "wall_missing"),
    ("inventory", ("entrance_missing",), None, "opening_missing"),
    ("inventory", ("storey_count_differs",), "reading_has_more", "storey_copy"),
    ("inventory", ("region_overlap",), None, "region_overlap"),
    ("inventory", ("storey_count_differs", "plan_not_read"), None, "level_missing"),
    ("compare", ("plan_not_read",), None, "level_missing"),
    ("compare", ("window_missing",), None, "opening_missing"),
    ("compare", ("opening_type_differs",), None, "opening_type"),
    ("compare", ("opening_not_in_drawing",), None, "opening_extra"),
    ("plausibility", ("habitable_no_window", "kitchen_no_window", "flat_no_entrance"), None, "opening_missing"),
    ("plausibility", ("bedroom_through_bathroom", "lift_door_into_flat"), None, "no_sense"),
    # the first, open call of RC15 (kept readable for an old answers file)
    ("differences", ("missing_wall",), None, "wall_missing"),
    ("differences", ("extra_wall",), None, "wall_extra"),
    ("differences", ("closed_open_air", "merged_rooms", "split_room"), None, "room_merged"),
    ("differences", ("door_as_window", "window_as_door"), None, "opening_type"),
    ("differences", ("missing_opening",), None, "opening_missing"),
    ("differences", ("extra_opening",), None, "opening_extra"),
    ("differences", ("missing_stair", "false_stair"), None, "stair"),
    ("differences", ("wrong_label",), None, "misread"),
    # the judge's reading_error verdicts: by the rule of the code finding it judged (``JUDGE_RULE_CAUSE``)
    ("judge", "*", None, "by_rule"),
)
# The rule of a judged RC14, RC17 or RC18 finding -> the cause when the judge says the reading caused it.
JUDGE_RULE_CAUSE = {
    "door_into_air": "slab", "door_to_air": "slab", "slab_beyond_walls": "slab", "slab_cover": "slab",
    "terrace_support": "slab", "twin_notch": "slab",
    "angled_wall_straight": "wall_missing", "unread_walls": "wall_missing", "scale_misread": "wall_missing",
    "wall_across_passage": "wall_extra", "wall_in_wall": "wall_extra", "wall_mass": "wall_extra",
    "stair_edge_wall": "wall_extra", "double_leaf_walls": "wall_extra", "frame_walls_and_paper_rooms": "wall_extra",
    "inferred_wall_off_facade": "wall_extra", "column_in_the_way": "wall_extra",
    "door_without_opening": "opening_missing", "no_windows": "opening_missing", "room_without_window": "opening_missing",
    "no_entrance": "opening_missing", "unnamed_exit": "opening_missing", "light_air": "opening_missing",
    "window_on_interior": "opening_extra", "party_wall_openings": "opening_extra", "openings_overlap": "opening_extra",
    "opening_off_wall": "opening_extra",
    "open_passage": "opening_type", "core_door": "opening_type", "exterior_between_rooms": "opening_type",
    "facade_recess": "room_merged", "light_well_room": "room_merged", "well_type": "room_merged",
    "label_names_larger_face": "room_merged", "room_type_area": "room_merged", "room_min_size": "room_merged",
    "light_well_size": "room_merged",
    "storeys_missing": "level_missing",
    "false_stair": "stair", "stair_stacking": "stair", "stair_missing": "stair", "storey_stair_risers": "stair",
    "narrow_landing": "stair", "stair_width": "stair", "stair_steps": "stair", "lift_doors": "stair",
    "core_continuity": "stair", "lift_required": "stair", "escape_stairs": "stair",
    "circulation": "no_sense", "core_gap": "no_sense", "corridor_width": "no_sense", "travel_distance": "no_sense",
    "mirror_twins": "room_merged", "outdoor_label_lost": "slab",
    "label_vocabulary": "misread", "entrance_door_width": "misread", "storey_height": "misread",
}
WEAK_GAP = 0.8                     # a gap decision under this rule confidence is a weak one (``weak_gap``)


def _storeys(desc: str) -> tuple:
    m = re.search(r"give (\d+) storeys.*the reading has (\d+)", desc or "")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


PREDICATES = {
    "weak_gap": lambda f, d: bool(d) and d.get("kind") == "gap_kind" and (
        d.get("decided_by") in (None, "undecided") or float(d.get("rule_confidence") or 1.0) < WEAK_GAP),
    "reading_has_more": lambda f, d: _storeys(f.get("description"))[1] > _storeys(f.get("description"))[0] > 0,
}


# Round W1 (6 Dec 2026): a finding at a place inside a wall part the reading did not build is the part's own question
# (``part_decision``), whatever else its kind says: these are the causes it replaces.
PART_CAUSES = ("room_missing", "room_merged", "opening_missing", "opening_extra", "opening_type", "slab", "stair",
               "wall_missing", "wall_extra", "level_missing")
PART_REACH_M = 0.5                 # a finding this close to a refused part's outline lies in it


def refused_part_at(building: dict, level: Optional[str], at) -> Optional[dict]:
    """The refused wall part of ``level`` (``building["wall_parts"]``, round W1) whose outline holds ``at`` (within
    ``PART_REACH_M``), else None (pure but for shapely): ``{id, part, rule, why, question, answer, decided_by,
    labels, counts}``."""
    if not level or not at or len(at) < 2:
        return None
    from shapely.geometry import Point, Polygon

    best = None
    for r in (building or {}).get("wall_parts") or []:
        if r.get("level_id") != level or len(r.get("outline") or []) < 3:
            continue
        from wenart.ingest import parts_whole as PW

        d = PW.region_of(r).distance(Point(at[0], at[1]))
        if d <= PART_REACH_M and (best is None or d < best[0]):
            best = (d, r)
    if best is None:
        return None
    d, r = best
    built_labels = sum(1 for x in (building or {}).get("rooms") or [] if x.get("level_id") == level and x.get("label_raw"))
    return {"id": r.get("id"), "part": r.get("part"), "rule": r.get("rule"), "why": r.get("why"),
            "more_labels_than_built": len(r.get("labels") or []) > built_labels, "built_labels": built_labels,
            "question": r.get("question"), "answer": r.get("answer"), "decided_by": r.get("decided_by"),
            "labels": list(r.get("labels") or [])[:20], "counts": r.get("counts"), "distance_m": round(d, 3)}


def part_decision(f: dict) -> Optional[dict]:
    """The decision record of a finding of ``reclass_parts``, in the shape of the drawing decisions (``decision_at``)."""
    p = f.get("refused_part")
    if not p:
        return None
    return {"kind": "wall_part", "id": p.get("id"), "rule": p.get("rule"), "rule_id": None,
            "decided_by": p.get("decided_by") or "rule", "margin": None, "rule_confidence": None,
            "rule_answer": "not_built", "final_answer": p.get("answer") or "not_built", "refused_part": True,
            "question": p.get("question"), "distance_m": p.get("distance_m")}


def reclass_parts(found: list, building: dict) -> list:
    """The findings whose place lies inside a wall part the reading did not build (in place; returns them): each keeps
    its kind (``checked_kind``) and carries the part (``refused_part``: id, why, the question, the brief's answer); the
    cause table then sends it to ``part_decision`` (``cause_of``). Only the causes of ``PART_CAUSES`` are re-kinded."""
    out = []
    for f in found:
        if f.get("refused_part"):
            out.append(f)
            continue
        cause = cause_of(dict(f, call=f.get("call") or f.get("check")), f.get("decision"))[0]
        if cause not in PART_CAUSES:
            continue
        p = refused_part_at(building, f.get("level_id") or f.get("level"), f.get("at") or f.get("place"))
        if p is None:
            continue
        f["checked_kind"] = f.get("kind")
        f["refused_part"] = p
        f["element_ids"] = [p["id"]] if p.get("id") else list(f.get("element_ids") or [])
        out.append(f)
    return out


def cause_of(f: dict, decision: Optional[dict] = None) -> tuple:
    """``(cause, row)`` of a finding (pure): the first row of ``CAUSE_TABLE`` whose check, kind and decision predicate
    match; ``("other", None)`` when none does (counted and listed in the queue, never dropped). ``f`` carries ``call``
    (or ``check`` ``judge``), ``kind`` and, for a judge finding, ``rule``."""
    call, kind = f.get("call") or f.get("check"), f.get("kind")
    decision = decision if decision is not None else f.get("decision")
    for i, (chk, kinds, when, cause) in enumerate(CAUSE_TABLE):
        if chk != call or (kinds != "*" and kind not in kinds):
            continue
        if when is not None and not PREDICATES[when](f, decision):
            continue
        if cause == "by_rule":
            cause = JUDGE_RULE_CAUSE.get(str(f.get("rule") or kind), "misread")
        # round W1: a place inside a wall part the reading did not build is that part's question, not a structure fault
        if cause in PART_CAUSES and (f.get("refused_part") or (decision or {}).get("refused_part")):
            cause = "part_decision"
        return cause, i
    return "other", None


# ============================================================================================ the decision record
def _seg_dist(p, a, b) -> float:
    ax, ay, bx, by = float(a[0]), float(a[1]), float(b[0]), float(b[1])
    dx, dy = bx - ax, by - ay
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / n))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def decision_at(records: list, at, reach: float = DECISION_REACH_M) -> Optional[dict]:
    """The reading's nearest decision record to ``at`` within ``reach`` metres (pure; ``decisions_<level>.json``'s
    ``records``): the distance to the record's line when it has one, else to its place; records without a place are
    skipped. ``{kind, id, rule, rule_id, decided_by, margin, rule_confidence, rule_answer, final_answer, distance_m}``."""
    if not at or len(at) < 2:
        return None
    best = None
    for r in records or []:
        if r.get("line") and len(r["line"]) == 2:
            d = _seg_dist(at, r["line"][0], r["line"][1])
        elif r.get("place"):
            d = math.dist(at, r["place"])
        else:
            continue
        if d <= reach and (best is None or d < best[0]):
            best = (d, r)
    if best is None:
        return None
    d, r = best
    return {"kind": r.get("kind"), "id": r.get("id"), "rule": r.get("rule"), "rule_id": r.get("rule_id"),
            "decided_by": r.get("decided_by"), "margin": r.get("margin"), "rule_confidence": r.get("rule_confidence"),
            "rule_answer": r.get("rule_answer"), "final_answer": r.get("final_answer"), "distance_m": round(d, 3)}


def load_decisions(reading: Path, level: Optional[str]) -> list:
    """The records of ``reading_check/decisions_<level>.json`` (an empty list when the file is absent)."""
    if not level:
        return []
    p = Path(reading) / "reading_check" / f"decisions_{re.sub(r'[^A-Za-z0-9_.-]', '_', str(level))}.json"
    if not p.is_file():
        p = Path(reading) / "reading_check" / f"decisions_{level}.json"
    if not p.is_file():
        return []
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return list(d.get("records") or []) if isinstance(d, dict) else list(d or [])


# ================================================================================================= 1. prepare
def reading_projects(work: Path, projects: Optional[list] = None) -> list:
    """The projects of a prepare (pure but for the folder listing): ``projects`` as given, else every folder of ``work``
    that holds a ``building.json``."""
    work = Path(work)
    if projects:
        return list(projects)
    return sorted(p.name for p in work.iterdir() if (p / "building.json").is_file()) if work.is_dir() else []


def _commit(folder: Path) -> Optional[str]:
    p = Path(folder) / "reading_check" / "commit.txt"
    return (p.read_text(encoding="utf-8").strip()[:12] or None) if p.is_file() else None


def _jobs(index: dict, project: Optional[str] = None) -> list:
    from wenart.reading_check import critic as CR

    jobs = CR.check_jobs(index, ("inventory", "compare", "plausibility", "judge"), [SET])
    return [j for j in jobs if project is None or j[1].get("project") == project]


def level_of_job(index: dict, job: tuple) -> Optional[str]:
    """The page level a call belongs to (pure): its entry's level; a floor text through its page entry; a judge item
    through its page level."""
    w, item, _part = job
    if w == "judge":
        return item.get("page_level") or item.get("level")
    if w == "plausibility":
        e = next((e for e in index.get("entries") or [] if e["id"] == item.get("page_entry")), None)
        return (e or {}).get("level") or item.get("level")
    return item.get("level")


def count_calls(index: dict, project: str) -> dict:
    """``{calls, crops, by_call}`` of a project's set (pure): ``crops`` = the judge's two close-ups per item plus the
    marked image of every compare chunk."""
    by: dict = {}
    for w, _it, _p in _jobs(index, project):
        by[w] = by.get(w, 0) + 1
    return {"calls": sum(by.values()), "crops": 2 * by.get("judge", 0) + by.get("compare", 0), "by_call": by}


def estimate_s(calls: int, seconds_per_call: float = SECONDS_PER_CALL) -> int:
    return int(round(calls * seconds_per_call))


def machine_findings(reading: Path, building: dict) -> dict:
    """``{page level: machine findings}`` of a reading (pure but for the file): the reading check's own findings
    (``reading_check/reading_check.json``) per level, a copy storey's counted on the page level that stands for it."""
    from wenart import reading_check as RC
    from wenart.reading_check import critic_checks as CC

    p = Path(reading) / "reading_check" / "reading_check.json"
    try:
        found = json.loads(p.read_text(encoding="utf-8")).get("findings") or [] if p.is_file() else []
    except (OSError, ValueError):
        found = []
    bfacts = CC.building_facts(building)
    page_lv = CC.page_levels(building, bfacts["levels"], set(RC.level_pages(building)))
    out: dict = {}
    for f in found:
        lv = f.get("level_id")
        lv = page_lv.get(lv) or lv
        if lv:
            out[lv] = out.get(lv, 0) + 1
    return out


def trim_project(index: dict, project: str, per_level: int, mf: dict) -> list:
    """Keep a project's calls inside ``per_level`` x its levels (in place; returns what was given up). Only compare
    questions are given up, one chunk at a time round-robin across the levels: each round the level with the most
    chunks loses its last one (a tie: the level with the most machine findings, which also has the most judge items),
    and every level keeps at least one chunk, so the levels with the fewest machine findings, where the vision model's
    recall is wanted, are not the first to lose. Judge items (the reading's own findings are judged one by one), the
    inventory and the floor texts are never given up; a project that is still over its pool with one chunk a level is
    left over it (the table says so)."""
    from wenart.reading_check import critic_checks as CC

    entries = [e for e in index.get("entries") or [] if e.get("set") == SET and e.get("project") == project
               and not e.get("judge_only")]
    pool = per_level * len(entries)
    trims: list = []
    size = lambda e: int(e.get("compare_chunk") or CC.COMPARE_CHUNK)           # noqa: E731
    chunks = lambda e: len(CC.chunks_of(e))                                    # noqa: E731
    while len(_jobs(index, project)) > pool:
        cand = [e for e in entries if chunks(e) > 1]
        if not cand:
            break
        e = max(cand, key=lambda e: (chunks(e), mf.get(e["level"], 0), e["level"]))
        keep = (chunks(e) - 1) * size(e)
        trims.append({"level": e["level"], "step": "compare_chunk", "dropped": len(e["compare"]) - keep,
                      "machine_findings": mf.get(e["level"], 0)})
        e["compare"] = e["compare"][:keep]
    return trims


def _drop_loop(index: dict, projects: list, keep_others: bool = False) -> dict:
    """The index without the loop set's earlier entries: a new iteration replaces the whole set; with ``keep_others``
    only those of ``projects`` (the other projects' entries stay and are counted as from an earlier prepare)."""
    ps = set(projects)
    keep = lambda x: not (x.get("set") == SET and (not keep_others or x.get("project") in ps))      # noqa: E731
    index["entries"] = [e for e in index.get("entries") or [] if keep(e)]
    index["texts"] = [t for t in index.get("texts") or [] if keep(t)]
    index["judge"] = [x for x in index.get("judge") or [] if keep(x)]
    index["readings"] = {k: v for k, v in (index.get("readings") or {}).items()
                         if not (k.startswith(f"{SET}/") and (not keep_others or v.get("project") in ps))}
    return index


def prepare(work: Path, projects: Optional[list], dest: Path, *, per_level: int = PER_LEVEL_DEFAULT,
            max_side: Optional[int] = None, keep_others: bool = False, log=print) -> dict:
    """The loop's input set (the module docstring): ``dest/index.json`` extended with set ``loop``, the images under
    ``dest/loop/<project>/``, ``dest/loop/prepare.json`` with the table. Returns the summary. The loop set is replaced as a
    whole (what the pod asks is what the table counts); ``keep_others`` keeps the entries of projects not named, counted
    as ``earlier`` rows."""
    from wenart.reading_check import critic as CR
    from wenart.reading_check import critic_checks as CC
    from wenart.reading_check import critic_judge as CJ
    from wenart.reading_check import regress as RG

    work, dest = Path(work), Path(dest)
    names = reading_projects(work, projects)
    dest.mkdir(parents=True, exist_ok=True)
    ipath = dest / "index.json"
    index = json.loads(ipath.read_text(encoding="utf-8")) if ipath.is_file() else {"entries": []}
    _drop_loop(index, names, keep_others)
    ipath.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    rows, failed = [], []
    for name in names:
        folder = work / name
        try:
            if not (folder / "building.json").is_file():
                log(f"loop prepare: {name} has no reading in {work}: reading it (no AI)")
                folder = RG.read_project(name, work)
            reading = [{"set": SET, "project": name, "tag": "current", "out_dir": str(folder), "checks": True,
                        "commit": _commit(folder), "failure_class": CR._failure_class(name)}]
            index = CR.prepare(reading, dest, **({"max_side": max_side} if max_side else {}))
            building = json.loads((folder / "building.json").read_text(encoding="utf-8"))
            entries = {e["level"]: e for e in index["entries"] if e.get("set") == SET and e.get("project") == name}
            items, _found = CJ.items_for_reading(folder, building, entries, name, set_name=SET)
            index["judge"] = [x for x in index.get("judge") or [] if not (x.get("set") == SET and x.get("project") == name)] \
                + items
            mf = machine_findings(folder, building)
            before = count_calls(index, name)
            trims = trim_project(index, name, per_level, mf)
            after = count_calls(index, name)
            rows.append({"project": name, "levels": len(entries), "calls": after["calls"], "crops": after["crops"],
                         "by_call": after["by_call"], "est_s": estimate_s(after["calls"]),
                         "calls_before_budget": before["calls"], "trimmed": trims,
                         "over_pool": bool(entries) and after["calls"] > per_level * len(entries),
                         "machine_findings": sum(mf.values()), "judge_items": len(items)})
            ipath.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            log(f"loop prepare: {name}: {len(entries)} level(s), {after['calls']} calls")
        except Exception as exc:  # noqa: BLE001 - one project that fails is listed, the others go on
            failed.append({"project": name, "error": f"{type(exc).__name__}: {str(exc)[:300]}"})
            log(f"loop prepare: {name} FAILED: {type(exc).__name__}: {str(exc)[:200]}")
    if keep_others:                                         # entries of an earlier prepare still in the set
        index = json.loads(ipath.read_text(encoding="utf-8"))
        for other in sorted({e["project"] for e in index["entries"] if e.get("set") == SET} - {r["project"] for r in rows}):
            c = count_calls(index, other)
            n = sum(1 for e in index["entries"] if e.get("set") == SET and e["project"] == other and not e.get("judge_only"))
            rows.append({"project": other, "earlier": True, "levels": n, "calls": c["calls"], "crops": c["crops"],
                         "by_call": c["by_call"], "est_s": estimate_s(c["calls"]), "calls_before_budget": c["calls"],
                         "trimmed": [], "over_pool": False})
    calls = sum(r["calls"] for r in rows)
    second = CC.SECOND_LOOK_MAX                             # at most, pod-wide
    ask_s = estimate_s(calls + second)
    summary = {"date": _dt.date.today().isoformat(), "set": SET, "per_level": per_level,
               "seconds_per_call": round(SECONDS_PER_CALL, 3), "setup_s": SETUP_S, "projects": rows, "failed": failed,
               "totals": {"levels": sum(r["levels"] for r in rows), "calls": calls, "second_look_max": second,
                          "crops": sum(r["crops"] for r in rows), "ask_s": ask_s,
                          "pod_min": round((SETUP_S + ask_s) / 60.0, 1), "target_min": POD_TARGET_MIN},
               "pod": pod_command(round((SETUP_S + ask_s) / 60.0, 1))}
    (dest / SET).mkdir(parents=True, exist_ok=True)
    (dest / SET / "prepare.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return summary


def pod_command(pod_min: float) -> str:
    """The runner line that asks the loop set (printed, never run here): the critic job with ``CRITIC_SETS=loop``; the
    max minutes are the estimate with half again as much (the day cap and the $5 action rule stay the runner's)."""
    mins = int(math.ceil(max(20.0, pod_min * 1.5) / 5.0) * 5)
    return (f"scripts/gpu_run.py run --job scripts/jobs/critic.sh --max-minutes {mins} --env CRITIC_MODELS=agent "
            f"--env CRITIC_SETS={SET} --env CRITIC_WHICH={','.join(CALLS)} --purpose "
            f"\"Milestone 15: structure loop iteration, closed vision checks on the loop set\"")


def table(summary: dict) -> str:
    """The prepare table (pure)."""
    lines = [f"{'project':<34}{'levels':>7}{'calls':>7}{'crops':>7}{'est. s':>8}  compare questions given up", "-" * 78]
    for r in summary["projects"]:
        t = sum(x["dropped"] for x in r["trimmed"])
        lines.append(f"{r['project']:<34}{r['levels']:>7}{r['calls']:>7}{r['crops']:>7}{r['est_s']:>8}  "
                     + (f"{t} on {len({x['level'] for x in r['trimmed']})} level(s)" if t else "-")
                     + (" (still over its pool)" if r.get("over_pool") else "")
                     + (" (earlier prepare)" if r.get("earlier") else ""))
    for r in summary["failed"]:
        lines.append(f"{r['project']:<34}{'FAILED':>7}  {r['error'][:60]}")
    t = summary["totals"]
    lines += ["-" * 78, f"{'all':<34}{t['levels']:>7}{t['calls']:>7}{t['crops']:>7}{estimate_s(t['calls']):>8}",
              f"second looks at most {t['second_look_max']} more; asking {t['ask_s']} s, pod about {t['pod_min']} min "
              f"with the set-up (target {t['target_min']:g} min): "
              + ("inside" if t["pod_min"] <= t["target_min"] else "OVER, lower --per-level or --projects"),
              f"pod line (not run here): {summary['pod']}"]
    return "\n".join(lines)


def _cmd_prepare(args) -> int:
    from wenart.reading_check import critic as CR

    names = [x.strip() for x in (args.projects or "").split(",") if x.strip()] or None
    summary = prepare(Path(args.work), names, Path(args.dest), per_level=args.per_level,
                      keep_others=args.keep_others)
    print(table(summary))
    return 0 if summary["projects"] and not summary["failed"] else 1


# ================================================================================================== 2. ingest
@functools.lru_cache(maxsize=6)
def _image(path: str):
    from PIL import Image

    return Image.open(path).convert("RGB")


def crop_pair(entry: dict, point: list, inputs_root: Path, dest: Path) -> Optional[Path]:
    """The drawing and the model around ``point`` (0-1 in the level image), side by side, a red ring on both
    (``dest``); None when an image is missing."""
    from PIL import ImageDraw, Image

    tiles = []
    for key in ("drawing", "model"):
        p = Path(inputs_root) / entry["folder"] / entry[key]
        if not p.is_file():
            return None
        im = _image(str(p))
        w, h = im.size
        x, y = point[0] * w, point[1] * h
        half = CROP_PX / 2.0
        box = (int(max(0, min(x - half, w - CROP_PX))), int(max(0, min(y - half, h - CROP_PX))),
               int(min(w, max(x + half, CROP_PX))), int(min(h, max(y + half, CROP_PX))))
        c = im.crop(box)
        s = CROP_OUT_PX / float(max(c.size))
        c = c.resize((max(1, int(c.size[0] * s)), max(1, int(c.size[1] * s))), Image.LANCZOS)
        d = ImageDraw.Draw(c)
        px, py = (x - box[0]) * s, (y - box[1]) * s
        d.ellipse([px - 24, py - 24, px + 24, py + 24], outline=(220, 0, 0), width=3)
        tiles.append(c)
    out = Image.new("RGB", (sum(t.size[0] for t in tiles) + 6, max(t.size[1] for t in tiles)), (255, 255, 255))
    out.paste(tiles[0], (0, 0))
    out.paste(tiles[1], (tiles[0].size[0] + 6, 0))
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.save(dest, quality=85)
    return dest


def _slug(text: str) -> str:
    """A file name of a finding id: its last 100 safe characters and a short hash (two ids never share a crop)."""
    import hashlib

    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text)[-100:] + "_" + hashlib.md5(text.encode("utf-8")).hexdigest()[:6]


def _judge_findings(index: dict, answers: dict) -> tuple:
    """``(findings, counts)`` of the judge answers of set ``loop`` (pure): a ``reading_error`` verdict is a finding at
    the code finding's place; ``real_breach`` and ``unclear`` are only counted."""
    from wenart.reading_check import critic_judge as CJ

    items = {x["id"]: x for x in index.get("judge") or [] if x.get("set") == SET}
    counts = {v: 0 for v in CJ.VERDICTS}
    out = []
    for a in answers.get("answers") or []:
        it = items.get(a.get("id"))
        if it is None or a.get("which") != "judge" or not isinstance(a.get("data"), dict):
            continue
        v = a["data"].get("verdict")
        counts[v] = counts.get(v, 0) + 1
        if v != "reading_error":
            continue
        out.append({"check": "RC15", "call": "judge", "kind": str(it.get("rule") or it.get("check")),
                    "rule": it.get("rule"), "code_check": it.get("check"), "level_id": it.get("level"),
                    "project": it["project"], "set": SET, "entry": it.get("page_entry"), "image_entry": it.get("page_entry"),
                    "at": list(it["at"]), "element_ids": list(it.get("element_ids") or []), "confidence": 0.7,
                    "description": f"{it.get('message')} | the judge: reading error: {a['data'].get('reason')}",
                    "id": f"{it['id']}|judge", "model": a.get("model") or answers.get("model")})
    return out, counts


def _pick_arm(answers: dict, arm: Optional[str]) -> dict:
    from wenart.reading_check import critic as CR

    arms = CR.split_arms(answers)
    if arm is not None and arm in arms:
        return arms[arm]
    if arm is not None:
        raise SystemExit(f"loop ingest: the answers hold no arm {arm!r} (they hold {sorted(map(str, arms))})")
    if len(arms) == 1:
        return next(iter(arms.values()))
    return arms.get("1") or arms[sorted(k for k in arms if k is not None)[0]]


# ======================================================================================== the reading's outdoor areas
OUTDOOR_NOTE_CHARS = 60
SITE_AREA_REACH_M = 3.0            # a listed outdoor label this close to a site area's anchor is that area's


def _words(text) -> frozenset:
    """The words of a drawn label, folded, without the numbers and the unit of an area text ('BALKON 7,42m2')."""
    from wenart.reading_check import critic_checks as CC

    return frozenset(w for w in CC._norm_label(text).split() if not re.fullmatch(r"\d+|m2|m|m\d*", w))


def _same_label(a, b) -> bool:
    """Whether two drawn labels name the same thing: one's words are all in the other's ('ORTAK TERAS', 'TERAS')."""
    x, y = _words(a), _words(b)
    return bool(x) and bool(y) and (x <= y or y <= x)


def listed_label(f: dict) -> str:
    """The drawn label a ``room_missing`` finding names: its ``label`` field, else the quoted text of its description."""
    if f.get("label"):
        return str(f["label"])
    m = re.search(r"labels '(.+?)' here", str(f.get("description") or ""))
    return m.group(1) if m else ""


def outdoor_area_of(building: dict, f: dict) -> Optional[dict]:
    """The reading's own decision for a listed label (pure): the ``site.areas`` entry of the finding's level whose label
    (``label_raw`` or ``label``) is the listed label and whose anchor is within ``SITE_AREA_REACH_M`` of the place, the
    nearest when several have it; the listed label must itself carry an outdoor word (``levels.outdoor.space_kind``). A label the reader
    recorded as a site area (an open balcony, a terrace outside the outer walls) is an outdoor space, not a room, so a
    room the model lists there is not a missing room: it is a balcony or terrace the reading holds as an area and has
    not built (no outline, or an alternative level), or built away from the place. ``None`` when the reading has no
    such area. Round L2 (5 Dec 2026): 51 of the loop's 390 ``room_missing`` were drawn 'BALKON' / 'TERAS' labels."""
    from wenart.levels import outdoor as OD

    lab = listed_label(f)
    at = f.get("at")
    # the listed label must itself name an outdoor space (the reader's vocabulary: balkon, teras, loggia ...): a missing
    # 'MUTFAK' is no balcony because an area 'MUTFAK BALKONU' holds its words
    if not _words(lab) or not at or OD.space_kind(lab) is None:
        return None
    best = None
    for a in (building.get("site") or {}).get("areas") or []:
        if not isinstance(a, dict) or a.get("level_id") != f.get("level_id"):
            continue
        if not (_same_label(lab, a.get("label_raw")) or _same_label(lab, a.get("label"))):
            continue
        anc = a.get("anchor")
        d = math.dist(anc[:2], at) if anc and len(anc) >= 2 else 1e9
        if d > SITE_AREA_REACH_M:
            continue
        if best is None or d < best[0]:
            best = (d, a)
    if best is None:
        return None
    d, a = best
    sp = a.get("space") or {}
    return {"area_id": a.get("id"), "label": a.get("label_raw") or a.get("label"), "kind": a.get("kind"),
            "note": a.get("note"), "built": bool(sp.get("built")), "space_id": sp.get("id"),
            "reason": sp.get("reason"), "distance_m": round(d, 2) if d < 1e8 else None}


def reclass_outdoor(found: list, building: dict) -> list:
    """The ``room_missing`` findings of the inventory whose label the reading recorded as a site area, as
    ``balcony_missing`` (in place; returns them): the cause table sends that kind to ``slab``. The finding keeps its
    first kind (``checked_kind``) and carries the reading's decision (``outdoor_area``: the site area's id, its note and
    whether its outdoor space was built); its element id is the site area's."""
    out = []
    for f in found:
        if f.get("call") != "inventory" or f.get("kind") != "room_missing" or f.get("status") not in (None, "open"):
            continue                                # round L2: a point the code refuted or could not verify names no place
        a = outdoor_area_of(building, f)
        if a is None:
            continue
        f["checked_kind"] = f["kind"]
        f["kind"] = "balcony_missing"
        f["outdoor_area"] = a
        f["element_ids"] = [a["area_id"]] if a.get("area_id") else list(f.get("element_ids") or [])
        built = f"outdoor space {a['space_id']}" if a["built"] else "no outdoor space built"
        why = f": {a['reason']}" if a.get("reason") and not a["built"] else ""
        f["description"] = (f"the drawing labels '{listed_label(f)}' here; the reading recorded it as the site area "
                            f"{a['area_id']} ({built}{why}), and has none at this place")
        out.append(f)
    return out


def area_decision(f: dict) -> Optional[dict]:
    """The decision record of a finding of ``reclass_outdoor``: the reading's site area, in the shape of the drawing
    decisions (``decision_at``)."""
    a = f.get("outdoor_area")
    if not a:
        return None
    return {"kind": "site_area", "id": a.get("area_id"), "rule": str(a.get("note") or "")[:OUTDOOR_NOTE_CHARS] or None,
            "rule_id": None, "decided_by": "reader", "margin": None, "rule_confidence": None, "rule_answer": None,
            "final_answer": "outdoor space built elsewhere" if a.get("built") else "no outdoor space",
            "distance_m": a.get("distance_m"), "space_id": a.get("space_id"), "reason": a.get("reason")}


def refresh_facts(index: dict, work: Path, log=print) -> list:
    """Fill the facts of the loop entries that have none although their level has rooms in the reading (in place;
    returns ``[{project, level}]`` of the entries refreshed). Round L2 (5 Dec 2026): the first iteration's inputs were
    prepared with no facts for variant levels (real14's L0b ...: ``critic_checks.facts_for_levels`` builds them now), so
    every room the model listed on such a level read as missing. The questions asked stay as they were; only what the
    answers are checked against is rebuilt, from the reading the entry was made from."""
    from wenart.reading_check import critic_checks as CC

    todo: dict = {}
    for e in index.get("entries") or []:
        if e.get("set") == SET and not (e.get("facts") or {}).get("level") and not e.get("judge_only"):
            todo.setdefault(e["project"], []).append(e)
    done: list = []
    for project, entries in sorted(todo.items()):
        folder = Path(work) / project
        if not (folder / "building.json").is_file():
            continue
        building = json.loads((folder / "building.json").read_text(encoding="utf-8"))
        sp = folder / "sheets.json"
        sheets = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
        have = {r.get("level_id") for r in building.get("rooms") or []}
        want = {e["level"] for e in entries if e["level"] in have}
        if not want:
            continue
        facts, _pages = CC.facts_for_levels(folder, building, sheets, want)
        for e in entries:
            if e["level"] in want and facts.get(e["level"]):
                e["facts"] = facts[e["level"]]
                done.append({"project": project, "level": e["level"]})
    if done:
        log(f"loop ingest: facts rebuilt for {len(done)} level entr{'y' if len(done) == 1 else 'ies'} that had none "
            f"({', '.join(sorted({d['project'] for d in done}))})")
    return done


def reading_commit(folder: Path) -> Optional[str]:
    """The code commit a reading was made with (``sheets.json`` ``code_commit``), else None."""
    for name in ("sheets.json", "building.json"):
        p = Path(folder) / name
        if p.is_file():
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            c = d.get("code_commit") or d.get("reading_commit")
            if c:
                return str(c)
    return None


def facts_now(index: dict, work: Path, log=print) -> dict:
    """The facts of every level of every reading of the loop set, built from the readings in ``work`` with the rules of
    this commit (no page read: fast), ``{folder: {level: facts}}``, also stored in ``index["_facts_now"]`` (never
    written to a file). Round L2: the code verdicts (``critic_checks.verdict``) judge a finding against these, so a
    window onto a light well that the pod's facts did not count is counted."""
    from wenart.reading_check import critic_checks as CC

    out: dict = {}
    commits: dict = {}
    folders: dict = {}
    for e in index.get("entries") or []:
        if e.get("set") == SET and not e.get("judge_only"):
            folders.setdefault(e["folder"], (e["project"], set()))[1].add(e["level"])
    for folder, (project, levels) in sorted(folders.items()):
        d = Path(work) / project
        if not (d / "building.json").is_file():
            continue
        building = json.loads((d / "building.json").read_text(encoding="utf-8"))
        sp = d / "sheets.json"
        sheets = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
        have = {lv["id"] for lv in building.get("levels") or [] if lv.get("id")}
        facts, _p = CC.facts_for_levels(d, building, sheets, levels & have, read_pages=False)
        out[folder] = facts
        commits[folder] = reading_commit(d)
    index["_facts_now"] = out
    index["_commit_now"] = commits
    log(f"loop ingest: the facts of {sum(len(v) for v in out.values())} level(s) of {len(out)} reading(s) built with the "
        f"rules of this commit")
    return out


def named_ids(answers: dict) -> dict:
    """``{(entry id, question id): the element ids the model's answer names}`` of the plausibility answers: the ``ids`` it
    gave and every id written in its ``note``."""
    from wenart.reading_check import critic_checks as CC

    out: dict = {}
    for a in answers.get("answers") or []:
        if a.get("which") != "plausibility" or not isinstance(a.get("data"), dict):
            continue
        for x in a["data"].get("answers") or []:
            names = set(str(i).strip() for i in x.get("ids") or []) | set(CC.ID_RE.findall(str(x.get("note") or "")))
            out.setdefault((a.get("id"), x.get("q")), set()).update(names)
    return out


def check_named(found: list, answers: dict) -> int:
    """Mark ``unverified`` (in place; returns how many) the plausibility findings whose element id the model's answer text
    never names (round L2). A finding on a copy of a typical floor carries the id of the copy (``propagate_copies`` maps
    the answered storey's ids position by position): it is checked by the id the answer was about, the part of the key
    before ``@``; a copy's own id is checked against its level by ``critic_checks.verdict``."""
    named = named_ids(answers)
    n = 0
    for f in found:
        if f.get("call") != "plausibility" or f.get("status") not in (None, "open"):
            continue
        m = re.match(r"^(P\d+):([^@]+)(?:@.+)?$", str(f.get("key") or ""))
        if not m:
            continue
        qid, src = m.groups()
        got = named.get((f.get("entry"), qid))
        if got is None or f.get("kind") == "storey_no_stair_access":
            continue
        if src not in got:
            f.update({"status": "unverified", "refuted_by": None,
                      "status_reason": f"the element id {src} is not named in the model's answer to {qid}"})
            n += 1
    return n


def ingest(answers_path: Path, work: Path, out: Path, *, inputs: Optional[Path] = None, index_path: Optional[Path] = None,
           arm: Optional[str] = None, crops: bool = True, trust: Optional[dict] = None, log=print) -> dict:
    """The pod's answers as ``<out>/findings.json`` (the module docstring); each project's critic findings also stored
    in its reading under ``work`` (``critic.store``). Returns the record written."""
    from wenart.reading_check import critic as CR
    from wenart.reading_check import critic_checks as CC

    inputs = Path(inputs) if inputs else CR.INPUTS_DIR
    index = json.loads(Path(index_path).read_text(encoding="utf-8")) if index_path else CR.load_index(inputs)
    if not Path(answers_path).is_file():
        raise SystemExit(f"loop ingest: no answers file at {answers_path}")
    answers = _pick_arm(json.loads(Path(answers_path).read_text(encoding="utf-8")), arm)
    refreshed = refresh_facts(index, work, log=log)
    rebuilt = {(d["project"], d["level"]) for d in refreshed}
    facts_now(index, work, log=log)
    found = [f for f in CR.answers_to_findings(index, answers) if f.get("set") == SET]
    dropped = [f for f in found if f.get("dropped")]
    found = [f for f in found if not f.get("dropped")]
    unnamed = check_named(found, answers)
    commits = {p: reading_commit(Path(work) / p) for p in {f["project"] for f in found}}
    outdoor = 0
    for project in sorted({f["project"] for f in found}):
        bp = Path(work) / project / "building.json"
        if bp.is_file():
            outdoor += len(reclass_outdoor([f for f in found if f["project"] == project],
                                           json.loads(bp.read_text(encoding="utf-8"))))
    judged, verdicts = _judge_findings(index, answers)
    in_parts = 0
    for project in sorted({f["project"] for f in found + judged}):
        bp = Path(work) / project / "building.json"
        if bp.is_file():
            b = json.loads(bp.read_text(encoding="utf-8"))
            if b.get("wall_parts"):
                in_parts += len(reclass_parts([f for f in found + judged if f["project"] == project], b))
    trust = trust if trust is not None else CR.load_trust()
    entries = {e["id"]: e for e in index.get("entries") or []}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    work = Path(work)
    stored, not_stored, records = [], [], []
    decisions: dict = {}
    for project in sorted({f["project"] for f in found + judged}):
        mine = [f for f in found if f["project"] == project]
        folder = work / project
        if (folder / "building.json").is_file():
            p = CR.store(folder, mine, source={"answers": str(answers_path), "model": answers.get("model"),
                                               "model_key": "loop", "index": str(inputs)})
            stored.append({"project": project, "findings": len(mine), "path": str(p)})
        else:
            not_stored.append({"project": project, "reason": f"no reading in {work}"})
        by_id = {x["finding_id"]: x for x in CR.findings(folder, trust)} if (folder / "reading_check" / "critic.json").is_file() \
            else {}
        for f in mine + [j for j in judged if j["project"] == project]:
            adapted = [{"check": CR.CHECK, "call": f["call"], "kind": f["kind"], "message": "",
                        "severity": CR.severity_of(f)}]
            tr = by_id.get(f.get("id")) or CR.apply_trust(adapted, trust)[0]
            lvl = f.get("level_id")
            key = (project, lvl)
            if key not in decisions:
                decisions[key] = load_decisions(folder, lvl)
            at = f.get("at")
            dec = area_decision(f) or part_decision(f) or decision_at(decisions[key], at)
            e, pt = CC.finding_point(f, entries) if f.get("image_entry") or f.get("entry") else (None, None)
            crop = None
            if crops and e is not None and pt is not None:
                crop = crop_pair(e, pt, inputs, out / "crops" / project / f"{_slug(str(f['id']))}.jpg")
            rec = {"id": f["id"], "project": project, "level": lvl, "place": at, "element_ids": list(f.get("element_ids") or []),
                   "check": f["call"], "kind": f["kind"], "rule": f.get("rule"), "confidence": f.get("confidence"),
                   "trust": tr.get("trust"), "severity": tr.get("severity"),
                   "crop": str(crop.relative_to(out)) if crop else None, "decision": dec,
                   "description": f.get("description"), "answer": f.get("answer"), "model": f.get("model"),
                   "copies": list(f.get("copies") or []), "entry": f.get("image_entry") or f.get("entry"),
                   "facts_rebuilt": (project, lvl) in rebuilt, "reading_commit": commits.get(project)}
            rec.update({k: f[k] for k in STATUS_FIELDS if f.get(k) is not None})
            rec.setdefault("status", "open")
            if rec["status"] != "open":
                # recorded, never a fault to fix: no inventory trust is borrowed for it
                rec.update({"severity": INFO, "trust": dict(tr.get("trust") or {}, precision=None, findings=0,
                                                            note=f"{rec['status']} (round L2): {rec.get('status_reason')}")})
            if f.get("outdoor_area"):
                # a finding the reading's own site area re-kinded: no inventory trust is borrowed for it until the
                # kind is calibrated on such places
                rec.update({"checked_kind": f.get("checked_kind"), "outdoor_area": f["outdoor_area"],
                            "severity": INFO,
                            "trust": dict(tr.get("trust") or {}, precision=None, findings=0,
                                          note="re-kinded from room_missing by the reading's site area: not calibrated")})
            if f.get("refused_part"):
                # a finding inside a wall part the reading did not build: the part's own question, kept with it; no
                # inventory trust is borrowed for it
                rec.update({"checked_kind": f.get("checked_kind"), "refused_part": f["refused_part"], "severity": INFO,
                            "trust": dict(tr.get("trust") or {}, precision=None, findings=0,
                                          note="inside a wall part the reading did not build (round W1): the part's "
                                               "question, not a structure fault")})
                if f["refused_part"].get("more_labels_than_built"):
                    # the refused part holds more room labels than the built one: the reader's main-part choice may be
                    # the wrong one (the part stays the architect's question, but the finding is for review)
                    rec.update({"severity": "major", "review_reason": (
                        f"the refused wall part {f['refused_part'].get('id')} holds "
                        f"{len(f['refused_part'].get('labels') or [])} room label(s), the built part "
                        f"{f['refused_part'].get('built_labels')}: the main-part choice may be wrong")})
            rec["cause"] = cause_of(dict(rec, call=f["call"]), dec)[0]
            records.append(rec)
    res = {"date": _dt.date.today().isoformat(), "answers": str(answers_path), "index": str(index_path or inputs),
           "arm": arm, "model": answers.get("model"), "commit": _git_head(),
           "counts": {"findings": len(records), "second_look_dropped": len(dropped), "facts_rebuilt": len(refreshed),
                      "room_as_outdoor_area": outdoor, "in_refused_part": in_parts, "id_not_named": unnamed,
                      "point_from_drawing": sum(1 for r in records if r.get("point_from_drawing")),
                      "by_status": _count(records, "status"),
                      "by_check": _count(records, "check"), "by_project": _count(records, "project"),
                      "judge_verdicts": verdicts},
           "stored": stored, "not_stored": not_stored, "findings": records}
    (out / "findings.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(f"loop ingest: {len(records)} finding(s) of {len({r['project'] for r in records})} project(s) -> "
        f"{out / 'findings.json'}")
    return res


def rekind_file(findings_path: Path, work: Path, out_path: Path) -> dict:
    """The stored findings of an earlier ingest (``findings.json``) re-kinded against the readings now in ``work``
    (round W1): a finding whose place lies inside a wall part the reading did not build (``building["wall_parts"]``)
    gets the part and the cause ``part_decision``; nothing else changes (the answers need not be asked or read again).
    Writes ``out_path`` and returns the record with ``counts.in_refused_part``."""
    d = json.loads(Path(findings_path).read_text(encoding="utf-8"))
    buildings: dict = {}
    n = 0
    for rec in d.get("findings") or []:
        project = rec["project"]
        if project not in buildings:
            bp = Path(work) / project / "building.json"
            buildings[project] = json.loads(bp.read_text(encoding="utf-8")) if bp.is_file() else {}
        f = dict(rec, call=rec.get("check"), level_id=rec.get("level"), at=rec.get("place"))
        if not buildings[project].get("wall_parts") or not reclass_parts([f], buildings[project]):
            continue
        dec = part_decision(f)
        rec.update({"checked_kind": f.get("checked_kind") or rec.get("kind"), "refused_part": f["refused_part"],
                    "decision": dec, "severity": INFO, "element_ids": f["element_ids"],
                    "trust": dict(rec.get("trust") or {}, precision=None, findings=0,
                                  note="inside a wall part the reading did not build (round W1): the part's question, "
                                       "not a structure fault")})
        rec["cause"] = cause_of(dict(rec, call=rec.get("check")), dec)[0]
        n += 1
    d.setdefault("counts", {})["in_refused_part"] = n
    d["rekinded_from"] = str(findings_path)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return d


def _count(rows: list, key: str) -> dict:
    out: dict = {}
    for r in rows:
        out[str(r.get(key))] = out.get(str(r.get(key)), 0) + 1
    return dict(sorted(out.items()))


def _git_head() -> Optional[str]:
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=20).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def ingest_table(res: dict) -> str:
    c = res["counts"]
    checks = sorted(c["by_check"])
    lines = [f"{'project':<34}" + "".join(f"{k:>13}" for k in checks) + f"{'all':>6}", "-" * (40 + 13 * len(checks))]
    for p in sorted(c["by_project"]):
        mine = [f for f in res["findings"] if f["project"] == p]
        lines.append(f"{p:<34}" + "".join(f"{sum(1 for f in mine if f['check'] == k):>13}" for k in checks)
                     + f"{len(mine):>6}")
    lines.append(f"{'all':<34}" + "".join(f"{c['by_check'][k]:>13}" for k in checks) + f"{c['findings']:>6}")
    lines.append(f"second looks that dropped a finding: {c['second_look_dropped']}; judge verdicts {c['judge_verdicts']}; "
                 f"stored in {len(res['stored'])} reading(s), {len(res['not_stored'])} without a reading")
    return "\n".join(lines)


def _cmd_ingest(args) -> int:
    out = Path(args.out) if args.out else REPO / "results" / "loop" / _dt.date.today().isoformat()
    res = ingest(Path(args.answers), Path(args.work), out, inputs=Path(args.inputs) if args.inputs else None,
                 index_path=Path(args.index) if args.index else None, arm=args.arm, crops=not args.no_crops)
    print(ingest_table(res))
    return 0


# =================================================================================================== 3. queue
def _items(path: Path) -> tuple:
    """``(items, raw)`` of a findings.json or a queue.json: ``items`` = ``[{id, project, level, place, cause, check,
    kind}]`` (a findings file gets its causes from the table)."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(d.get("findings"), list):
        its = []
        for f in d["findings"]:
            cause = cause_of(dict(f, call=f.get("check")), f.get("decision"))[0]
            its.append({"id": f["id"], "project": f["project"], "level": f.get("level"), "place": f.get("place"),
                        "cause": cause, "check": f.get("check"), "kind": f.get("kind"),
                        "status": f.get("status") or "open"})
        return its, d
    return list(d.get("items") or []), d


def diff(now: list, before: list, match_m: float = MATCH_M) -> dict:
    """Gone, new and still there between two iterations (pure): a finding matches an earlier one of the same project,
    level and cause within ``match_m`` metres (findings with no place match on the same project, level, cause, check and
    kind); each earlier finding is matched once, the nearest first. A finding whose cause changed between the two
    iterations (a changed decision record can move a place to another cause) shows as gone plus new."""
    pool = list(range(len(before)))
    still, new = [], []
    for it in now:
        best = None
        for i in pool:
            b = before[i]
            if (b["project"], b.get("level"), b["cause"]) != (it["project"], it.get("level"), it["cause"]):
                continue
            if it.get("place") and b.get("place"):
                d = math.dist(it["place"], b["place"])
            elif not it.get("place") and not b.get("place") and (b.get("check"), b.get("kind")) == (it.get("check"), it.get("kind")):
                d = 0.0
            else:
                continue
            if d <= match_m and (best is None or d < best[0]):
                best = (d, i)
        if best is None:
            new.append(it)
        else:
            pool.remove(best[1])
            still.append(it)
    gone = [before[i] for i in pool]
    return {"gone": gone, "new": new, "still": still}


def stale_check(rec: dict, facts: dict) -> Optional[str]:
    """Why an open finding no longer holds in the facts of the current reading (pure; ``None`` when it still does or the
    facts cannot tell): the code check of its kind against the current facts of its level. A plausibility finding is
    tested with ``critic_checks.verdict`` (a refutation only: an id the current reading lacks says nothing), an inventory
    or compare room or balcony finding by the current reading's room or outdoor space at its place."""
    from wenart.reading_check import critic_checks as CC

    if not facts:
        return None
    check, kind = rec.get("check"), rec.get("kind")
    if check == "plausibility":
        v = CC.verdict(dict(rec, element_ids=rec.get("element_ids") or []), facts)
        if v and v.get("status") == "refuted_by_code":
            return v.get("status_reason")
        return None
    at = rec.get("place")
    if at and check in ("inventory", "compare") and kind in ("room_missing", "plan_not_read", "balcony_missing"):
        hit = CC.room_at(facts, at, reach=0.0, outdoor=True)
        if hit is not None:
            return f"the current reading has {hit['id']} ({hit.get('label') or hit.get('type') or 'a space'}) at the place"
    return None


def mark_stale(recs: list, current: Path, log=print) -> int:
    """Mark ``stale`` (in place; returns how many) the open findings whose reading is older than the reading in
    ``current`` (the commit of ``sheets.json``) and which the code check against the current reading's facts no longer
    supports (round L2). A finding whose reading has the same commit, or whose level or id the current reading lacks, is
    never marked: only a code check against a newer reading can say a finding has gone."""
    from wenart.reading_check import critic_checks as CC

    cache: dict = {}
    n = 0
    for r in recs:
        if (r.get("status") or "open") != "open" or r.get("check") == "judge":
            continue
        project = r["project"]
        if project not in cache:
            d = Path(current) / project
            if not (d / "building.json").is_file():
                cache[project] = None
            else:
                b = json.loads((d / "building.json").read_text(encoding="utf-8"))
                sp = d / "sheets.json"
                sh = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
                lv = {x["id"] for x in b.get("levels") or [] if x.get("id")}
                cache[project] = (reading_commit(d), CC.facts_for_levels(d, b, sh, lv, read_pages=False)[0])
        got = cache[project]
        if got is None or not got[0] or got[0] == r.get("reading_commit"):
            continue
        why = stale_check(r, got[1].get(r.get("level")))
        if why:
            r.update({"status": "stale", "status_reason": f"{why} (reading {r.get('reading_commit') or '?'} -> "
                                                          f"{got[0]})", "severity": INFO})
            n += 1
    log(f"loop queue: {n} finding(s) stale against the readings in {current}")
    return n


def mark_refuted_by_agent(recs: list, rows: list) -> int:
    """Round R2 (item 5): the open findings the reasoning reader's accepted ``finding_verdict`` rows name
    (``reading_agent apply``: ``finding_verdicts.json``; ``fingerprint.source`` ``loop``, matched by the finding's id, else by its check,
    kind and level) get ``status: refuted_by_agent`` with the evidence ids and the reason; a cause counts only open findings, so they
    leave it. Returns how many were marked."""
    n = 0
    for row in rows or []:
        fp = (row or {}).get("fingerprint") or {}
        if fp.get("source") != "loop":
            continue
        for r in recs:
            if (r.get("status") or "open") != "open":
                continue
            if r.get("id") == (row.get("finding") or fp.get("id")):
                r.update({"status": "refuted_by_agent", "status_reason": f"{row.get('verdict')}: {row.get('because')}",
                          "refuted_by": list(row.get("evidence") or []), "decided_by": "agent", "agent_verdict": row.get("id")})
                n += 1
    return n


def build_queue(findings_path: Path, previous: Optional[Path] = None, *, top: int = 10,
                current: Optional[Path] = None, agent_verdicts: Optional[Path] = None) -> dict:
    """The cause queue of a findings file (pure but for the files; the module docstring). Round L2: every finding has a
    ``status`` (``STATUSES``); a cause's ``open`` count is what a structure round can close, the other statuses are listed
    beside it and never counted as open causes; with ``current`` (a folder of newer readings) the open findings that the
    current reading no longer supports are marked ``stale`` first."""
    from wenart.audit import kinds as K

    d = json.loads(Path(findings_path).read_text(encoding="utf-8"))
    recs = []
    for f in d.get("findings") or []:
        cause, row = cause_of(dict(f, call=f.get("check")), f.get("decision"))
        recs.append(dict(f, cause=cause, table_row=row, status=f.get("status") or "open"))
    if current is not None:
        mark_stale(recs, Path(current))
    if agent_verdicts is not None and Path(agent_verdicts).is_file():
        from wenart.schema import contracts as CT

        vdoc = json.loads(Path(agent_verdicts).read_text(encoding="utf-8"))
        CT.enforce(CT.check_finding_verdicts_doc(vdoc), f"finding_verdicts.json ({agent_verdicts})")
        mark_refuted_by_agent(recs, vdoc.get("verdicts") or [])
        CT.enforce(CT.check_loop_findings(recs), "the loop findings after the reasoning reader's verdicts")
    by_cause: dict = {}
    for r in recs:
        by_cause.setdefault(r["cause"], []).append(r)
    causes = []
    for cause, rs in by_cause.items():
        info = K.cause_info(cause)
        per_project = _count(rs, "project")
        dec: dict = {}
        for r in rs:
            dd = r.get("decision")
            k = f"{dd.get('kind')}:{dd.get('rule')} -> {dd.get('final_answer')} ({dd.get('decided_by')})" if dd else "no record at the place"
            dec[k] = dec.get(k, 0) + 1
        picks, seen = [], set()
        ranked = sorted([r for r in rs if r.get("crop")],
                        key=lambda r: (r["status"] != "open", r.get("severity") == INFO, -float(r.get("confidence") or 0),
                                       r["project"], r["id"]))
        for r in ranked:                                     # one per project first, so the crops are not one project's
            if r["project"] not in seen and len(picks) < CROPS_PER_CAUSE:
                seen.add(r["project"])
                picks.append(r)
        for r in ranked:
            if len(picks) >= CROPS_PER_CAUSE:
                break
            if r not in picks:
                picks.append(r)
        by_status = {k: sum(1 for r in rs if r["status"] == k) for k in STATUSES}
        causes.append({"cause": cause, "what": info["what"], "arises": info["arises"], "audit_kind": info["audit_kind"],
                       "count": len(rs), "projects": len(per_project), "per_project": per_project,
                       "open": by_status["open"], "by_status": by_status,
                       "open_projects": len({r["project"] for r in rs if r["status"] == "open"}),
                       "trusted": sum(1 for r in rs if r.get("severity") != INFO and r["status"] == "open"),
                       "by_check_kind": dict(sorted(_count([{"k": f"{r['check']}:{r['kind']}"} for r in rs], "k").items())),
                       "decisions": dict(sorted(dec.items(), key=lambda kv: -kv[1])),
                       "crops": [{"id": r["id"], "project": r["project"], "level": r.get("level"), "place": r.get("place"),
                                  "crop": r.get("crop"), "check": r["check"], "kind": r["kind"],
                                  "description": r.get("description")} for r in picks]})
    causes.sort(key=lambda c: (-c["open"], -c["count"], -c["projects"], c["cause"]))
    per_project = {}
    for r in recs:
        per_project.setdefault(r["project"], {}).setdefault(r["cause"], 0)
        per_project[r["project"]][r["cause"]] += 1
    items = [{"id": r["id"], "project": r["project"], "level": r.get("level"), "place": r.get("place"),
              "cause": r["cause"], "check": r["check"], "kind": r["kind"], "status": r["status"]} for r in recs]
    totals = {k: sum(1 for r in recs if r["status"] == k) for k in STATUSES}
    res = {"date": _dt.date.today().isoformat(), "findings_file": str(findings_path), "total": len(recs), "top": top,
           "by_status": totals, "causes": causes,
           "stale": [{"id": r["id"], "project": r["project"], "level": r.get("level"), "cause": r["cause"],
                      "kind": r["kind"], "reason": r.get("status_reason")} for r in recs if r["status"] == "stale"], "per_project": {p: dict(sorted(v.items())) for p, v in sorted(per_project.items())},
           "unmapped": _count([r for r in recs if r["table_row"] is None], "kind"), "previous": None, "items": items}
    if previous is not None:
        before, _raw = _items(previous)
        dif = diff([x for x in items if x["status"] == "open"], [x for x in before if x.get("status", "open") == "open"])
        pc: dict = {}
        for k, rows in dif.items():
            for it in rows:
                pc.setdefault(it["cause"], {"gone": 0, "new": 0, "still": 0})[k] += 1
        res["previous"] = {"file": str(previous), "before": len(before),
                           "gone": len(dif["gone"]), "new": len(dif["new"]), "still": len(dif["still"]),
                           "per_cause": dict(sorted(pc.items())), "gone_items": dif["gone"], "new_items": dif["new"]}
    return res


def queue_md(q: dict) -> str:
    st = q.get("by_status") or {}
    lines = ["# The cause queue", "", f"Findings: {q['total']} from `{q['findings_file']}` ({q['date']}). Every finding is a place "
             "where a vision answer contradicts the reading; the model found it, code decides, the trust column is the "
             "measured precision of its check and kind (info = not trusted yet). Only `open` findings are causes a "
             "structure round can close; `by_design` (a rule of the reader), `refuted_by_code` (the facts or the drawing's "
             "own texts say the model is wrong), `unverified` (an id or a point the code cannot find) and `stale` (an "
             "older reading's finding) are recorded beside them.", "",
             "By status: " + ", ".join(f"{k} {st.get(k, 0)}" for k in STATUSES) + ".", "",
             "| cause | open | by design | refuted | unverified | stale | all | projects (open) | trusted | what it is |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for c in q["causes"]:
        b = c.get("by_status") or {}
        lines.append(f"| {c['cause']} | {c.get('open', c['count'])} | {b.get('by_design', 0)} | {b.get('refuted_by_code', 0)} "
                     f"| {b.get('unverified', 0)} | {b.get('stale', 0)} | {c['count']} | {c.get('open_projects', c['projects'])} "
                     f"| {c['trusted']} | {c['what']} |")
    projects = sorted(q["per_project"])
    names = [c["cause"] for c in q["causes"]]
    lines += ["", "## Per project", "", "| project | " + " | ".join(names) + " | all |",
              "|---|" + "---|" * (len(names) + 1)]
    for p in projects:
        row = q["per_project"][p]
        lines.append(f"| {p} | " + " | ".join(str(row.get(n, 0)) for n in names) + f" | {sum(row.values())} |")
    if q.get("unmapped"):
        lines += ["", f"Findings the table does not map (cause `other`): {q['unmapped']}"]
    for c in q["causes"][:q["top"]]:
        lines += ["", f"## {c['cause']} ({c['count']} on {c['projects']} project(s))", "", c["what"], "",
                  "| check:kind | findings |", "|---|---|"] + [f"| {k} | {v} |" for k, v in c["by_check_kind"].items()]
        lines += ["", "| the reading's decision at the place | findings |", "|---|---|"] + \
            [f"| {k} | {v} |" for k, v in list(c["decisions"].items())[:8]]
        if c["crops"]:
            lines += ["", "Crops (drawing left, model right):", ""]
            lines += [f"- `{x['crop']}`: {x['project']} {x.get('level')} at {x.get('place')}, {x['check']}:{x['kind']}"
                      for x in c["crops"]]
    p = q.get("previous")
    if p:
        lines += ["", f"## Against the previous iteration (`{p['file']}`)", "",
                  f"Before {p['before']}, now {q['total']}: gone {p['gone']}, new {p['new']}, still there {p['still']} "
                  f"(same project, level and cause, place within {MATCH_M:g} m).", "",
                  "| cause | gone | new | still there |", "|---|---|---|---|"]
        lines += [f"| {k} | {v['gone']} | {v['new']} | {v['still']} |" for k, v in p["per_cause"].items()]
    return "\n".join(lines) + "\n"


def queue_table(q: dict) -> str:
    cols = ("open", "by_design", "refuted_by_code", "unverified", "stale")
    lines = [f"{'cause':<18}{'all':>6}" + "".join(f"{c.replace('_by_code', '').replace('by_', ''):>10}" for c in cols)
             + f"{'projects':>9}{'trusted':>8}", "-" * 96]
    for c in q["causes"]:
        b = c.get("by_status") or {}
        lines.append(f"{c['cause']:<18}{c['count']:>6}" + "".join(f"{b.get(k, 0):>10}" for k in cols)
                     + f"{c.get('open_projects', c['projects']):>9}{c['trusted']:>8}")
    st = q.get("by_status") or {}
    lines.append(f"{'all':<18}{q['total']:>6}" + "".join(f"{st.get(k, 0):>10}" for k in cols))
    if q.get("previous"):
        p = q["previous"]
        lines.append(f"against the previous: gone {p['gone']}, new {p['new']}, still there {p['still']}")
    return "\n".join(lines)


def _cmd_queue(args) -> int:
    f = Path(args.findings)
    q = build_queue(f, Path(args.previous) if args.previous else None, top=args.top,
                    current=Path(args.current) if args.current else None,
                    agent_verdicts=Path(args.agent_verdicts) if args.agent_verdicts else None)
    out = Path(args.out) if args.out else f.parent
    out.mkdir(parents=True, exist_ok=True)
    (out / "queue.json").write_text(json.dumps(q, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "queue.md").write_text(queue_md(q), encoding="utf-8")
    print(queue_table(q))
    print(f"-> {out / 'queue.md'}, {out / 'queue.json'}")
    return 0


# ======================================================================================================== CLI
def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wenart.reading_check loop", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="one critic input set `loop` for every project, every check on, with a budget")
    p.add_argument("--work", required=True, help="the folder of the readings (<work>/<project>/building.json)")
    p.add_argument("--projects", default=None, help="comma separated (default: every reading in --work)")
    p.add_argument("--dest", default=None, help="the inputs folder (default results/critic/inputs)")
    p.add_argument("--keep-others", dest="keep_others", action="store_true",
                   help="keep the loop entries of projects not named (counted as an earlier prepare); default: the "
                        "whole loop set is replaced")
    p.add_argument("--per-level", dest="per_level", type=int, default=PER_LEVEL_DEFAULT,
                   help=f"calls a level may use, a project's pool (default {PER_LEVEL_DEFAULT})")
    i = sub.add_parser("ingest", help="the pod's answers as findings.json, stored in each reading")
    i.add_argument("--answers", required=True, help="the pod's answers.json (what `critic ask` writes)")
    i.add_argument("--work", required=True, help="the folder of the readings")
    i.add_argument("--out", default=None, help="results/loop/<date>/ (default today's)")
    i.add_argument("--inputs", default=None, help="the inputs folder the answers were asked with")
    i.add_argument("--index", default=None, help="the index.json the answers were asked with (default <inputs>/index.json)")
    i.add_argument("--arm", default=None, help="the arm of an answers file asked with several (default 1, else the first)")
    i.add_argument("--no-crops", dest="no_crops", action="store_true", help="no close-up images")
    r = sub.add_parser("reclass", help="re-kind a findings.json against the readings' wall parts (round W1)")
    r.add_argument("--findings", required=True)
    r.add_argument("--work", required=True, help="the folder of the readings")
    r.add_argument("--out", required=True, help="the findings.json to write")
    q = sub.add_parser("queue", help="the cause queue of a findings file, with a diff against the previous iteration")
    q.add_argument("--findings", required=True)
    q.add_argument("--previous", default=None, help="the previous iteration's findings.json or queue.json")
    q.add_argument("--out", default=None, help="where queue.md and queue.json go (default the findings' folder)")
    q.add_argument("--top", type=int, default=10, help="causes written out with crops")
    q.add_argument("--current", default=None, help="a folder of newer readings (<dir>/<project>/building.json): open "
                   "findings the current reading no longer supports are marked stale (round L2)")
    q.add_argument("--agent-verdicts", default=None, help="finding_verdicts.json of a reading_agent apply: the findings the reasoning "
                   "reader refuted with evidence are marked refuted_by_agent (round R2)")
    args = ap.parse_args(argv)
    if args.cmd == "prepare":
        from wenart.reading_check import critic as CR

        args.dest = args.dest or str(CR.INPUTS_DIR)
        return _cmd_prepare(args)
    if args.cmd == "ingest":
        return _cmd_ingest(args)
    if args.cmd == "reclass":
        res = rekind_file(Path(args.findings), Path(args.work), Path(args.out))
        print(f"loop reclass: {res['counts']['in_refused_part']} finding(s) inside a wall part not built -> {args.out}")
        return 0
    return _cmd_queue(args)


if __name__ == "__main__":
    raise SystemExit(main())
