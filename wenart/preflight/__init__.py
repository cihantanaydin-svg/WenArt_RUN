"""The CPU pre-flight of a project (7 Dec 2026, round P1; user: "We are encountering too many mistakes in every brand new
project. This is not acceptable find a way to fix", lesson UL710).

What: ``python -m wenart.preflight run --project <p> [--work W] [--blender PATH]`` (also ``--projects a,b``, ``--all-real``,
``--all``) takes a project through the CPU part of the structure pod, in the pod's order, and stops at the first stage
that fails (the stage's log tail goes into the report):

| # | stage | what runs (the pod's own functions) |
|---|---|---|
| 1 | reading | ``Orchestrator.stage_sheets`` / ``stage_pipeline`` / ``stage_pipeline_final`` (no AI answers beyond the committed seeds) |
| 2 | self_check | ``wenart.reading_check`` (RC1-RC18) and its comparison sheets |
| 3 | cpu_stages | ``Orchestrator.stage_style``, ``stage_fit`` and ``phase4`` (assets, decor with the rules, refit) |
| 4 | stair_walk | ``stair_access.fix_arrivals`` on ``building_final.json`` (the build's own first step) |
| 5 | build | ``Orchestrator.stage_build`` with ``WENART_BARE_BUILD=1`` (Blender, the structure profile's bare building) |
| 6 | topdown | ``wenart/blender/topdown.py`` per level (Cycles on the CPU at 2 samples), ``wenart.report.topdown_labels`` |
| 7 | structural | RC17 on the built building, the build's own warnings, architect findings and scene checks |

The verdict is ``ready``, ``fix before a pod run`` (every stage ran, but the reading's self-check holds a critical
finding, a stair stays open or the reading needs review) or ``crashed at <stage>``.

What it cannot cover (listed in every report, ``GPU_ONLY``): the vision servers (the AI answers to the recognition
questions, the layout of the rooms, the AI decor), the exterior renders with Cycles, the agent and every later phase.

Why: the build stage never ran off the pod, so real26's stair-row crash (R26-C) cost a pod. The pre-flight is a gate
of every round: ``python -m wenart.preflight gate`` (module ``gate``) fails when a project's verdict is worse than the
stored one (``results/preflight/latest.md``).

How: ``run_stages`` is generic (a list of ``Stage`` objects, a context, stop at the first failure); the stages are in
``wenart.preflight.stages``. Nothing here is a second pipeline: every stage calls the orchestrator's or the stage
module's own function.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

# Stage statuses: ok | warning (ran, with a note) | review (ran, but needs the user's fix before a pod) |
# failed (a crash: stops the run) | stop_review (needs review at a stage the pod stops at: stops the run) | skipped
STOPPING = ("failed", "stop_review")
VERDICT_READY = "ready"
VERDICT_FIX = "fix before a pod run"
VERDICT_CRASH = "crashed at "
# Worse is higher: ready < fix before a pod run < crashed at <stage>
GPU_ONLY = (
    "vision servers: the AI answers to the recognition and sheet questions (the committed seeds are used)",
    "layout of the rooms and the AI decor questions (the decor uses the rules)",
    "exterior views with Cycles on the GPU (the structure profile's render stage); the top-downs are Cycles on the CPU",
    "downloads of textures and library models when the machine has no route to their hosts (listed in cpu_stages)",
    "the agent, the architect's AI answers, Argus and every later phase",
)
TAIL_LINES = 40


@dataclass
class StageResult:
    status: str = "ok"
    note: str = ""
    counts: dict = field(default_factory=dict)
    images: list = field(default_factory=list)
    log_tail: str = ""


@dataclass
class Stage:
    name: str
    fn: Callable                      # fn(ctx) -> StageResult
    gpu_note: str = ""                # what of this stage cannot run here (listed in the report)


@dataclass
class Context:
    project: str
    work: Path
    blender: Optional[str] = None
    data: dict = field(default_factory=dict)      # stage -> stage data for later stages (the orchestrator, paths)

    @property
    def out(self) -> Path:
        return Path(self.work) / "outputs" / self.project

    @property
    def report_dir(self) -> Path:
        return Path(self.work) / "preflight" / self.project


def tail_of(path, lines: int = TAIL_LINES) -> str:
    """The last ``lines`` lines of a log file ('' when missing)."""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(text.splitlines()[-lines:])


def run_stages(stages: list, ctx: Context, clock: Callable[[], float] = time.monotonic) -> dict:
    """Run ``stages`` in order and stop at the first stage that fails (pure orchestration: the stages do the work).
    A stage that raises is a ``failed`` stage whose log tail is the traceback's end. Returns the report dict
    (``report``)."""
    rows: list = []
    t_all = clock()
    stopped = None
    for st in stages:
        if stopped is not None:
            rows.append({"name": st.name, "status": "not run", "seconds": 0.0,
                         "note": f"not run: stopped at {stopped}", "counts": {}, "images": [], "log_tail": ""})
            continue
        t0 = clock()
        try:
            res = st.fn(ctx)
        except Exception as exc:  # noqa: BLE001 - a crash is the finding: named with its traceback's end
            import traceback
            res = StageResult("failed", f"{type(exc).__name__}: {exc}"[:300],
                              log_tail="\n".join(traceback.format_exc().splitlines()[-TAIL_LINES:]))
        rows.append({"name": st.name, "status": res.status, "seconds": round(clock() - t0, 1), "note": res.note,
                     "counts": dict(res.counts), "images": list(res.images), "log_tail": res.log_tail})
        if res.status in STOPPING:
            stopped = st.name
    return report(ctx, rows, round(clock() - t_all, 1))


def verdict_of(rows: list, counts: Optional[dict] = None) -> tuple[str, list]:
    """``(verdict, reasons)`` of the stage rows (pure): ``crashed at <stage>`` for the first failed stage, else
    ``fix before a pod run`` when a stage needs review or the self-check holds a critical finding or a stair stays
    open, else ``ready``."""
    counts = counts or {}
    for r in rows:
        if r["status"] == "failed":
            return VERDICT_CRASH + r["name"], [f"{r['name']}: {r['note']}"]
    reasons = [f"{r['name']}: {r['note']}" for r in rows if r["status"] in ("review", "stop_review")]
    if counts.get("critical"):
        reasons.append(f"the reading's self-check holds {counts['critical']} critical finding(s)")
    if counts.get("stairs_open"):
        reasons.append(f"{counts['stairs_open']} stair(s) stay open (do not lead into both floors)")
    if counts.get("slabs_missing"):
        reasons.append(f"{counts['slabs_missing']} room(s) have no slab under them")
    return (VERDICT_FIX if reasons else VERDICT_READY), reasons


def rank(verdict: str) -> int:
    """The badness of a verdict (0 ready, 1 fix before a pod run, 2 crashed at <stage>)."""
    if verdict == VERDICT_READY:
        return 0
    if verdict == VERDICT_FIX:
        return 1
    return 2


def stage_reached(rows: list) -> str:
    """The last stage that ran (the failing one for a crash)."""
    ran = [r["name"] for r in rows if r["status"] != "not run"]
    return ran[-1] if ran else "-"


def report(ctx: Context, rows: list, seconds: float) -> dict:
    """The report dict of a run (written by ``write_report``): per-stage rows, the merged counts, the verdict."""
    counts: dict = {}
    images: list = []
    for r in rows:
        counts.update(r.get("counts") or {})
        images += r.get("images") or []
    verdict, reasons = verdict_of(rows, counts)
    return {"project": ctx.project, "verdict": verdict, "reasons": reasons, "stage_reached": stage_reached(rows),
            "seconds": seconds, "stages": rows, "counts": counts, "images": images, "gpu_only": list(GPU_ONLY)}


def write_report(ctx: Context, rep: dict) -> Path:
    """``<work>/preflight/<p>/preflight.json`` and ``preflight.md``; returns the folder."""
    d = ctx.report_dir
    d.mkdir(parents=True, exist_ok=True)
    (d / "preflight.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    c = rep["counts"]
    lines = [f"# Pre-flight: {rep['project']}", "", f"Verdict: **{rep['verdict']}** (stage reached: "
             f"{rep['stage_reached']}; {rep['seconds']:.0f} s)", ""]
    for r in rep["reasons"]:
        lines.append(f"- {r}")
    if rep["reasons"]:
        lines.append("")
    lines += ["| stage | status | seconds | note |", "|---|---|---|---|"]
    for r in rep["stages"]:
        lines.append(f"| {r['name']} | {r['status']} | {r['seconds']:.1f} | {str(r['note']).replace('|', '/')[:300]} |")
    lines += ["", "## Counts", "", "| item | n |", "|---|---|"]
    for k in COUNT_KEYS:
        if k in c:
            lines.append(f"| {k.replace('_', ' ')} | {c[k]} |")
    if rep["images"]:
        lines += ["", "## Images", ""] + [f"- {p}" for p in rep["images"]]
    for r in rep["stages"]:
        if r.get("log_tail") and r["status"] in STOPPING + ("review",):
            lines += ["", f"## Log tail of {r['name']}", "", "```", r["log_tail"], "```"]
    lines += ["", "## Not covered here (GPU-only)", ""] + [f"- {g}" for g in rep["gpu_only"]]
    (d / "preflight.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return d


COUNT_KEYS = ("levels", "walls", "rooms", "openings", "stairs", "stairs_reaching", "stairs_open", "slabs_missing",
              "completions", "topdowns", "critical", "major")


# ---------------------------------------------------------------------------------------------------- summary, gate
SUMMARY_HEAD = ("project", "verdict", "stage reached", "levels", "top-downs", "walls", "critical", "major",
                "stairs open", "slabs missing", "time")
STAGE_ORDER = ("reading", "self_check", "cpu_stages", "stair_walk", "build", "topdown", "structural")


def summary_rows(reports: list) -> list:
    """The table rows (lists of strings) of the project reports (pure)."""
    rows = []
    for r in sorted(reports, key=lambda x: x["project"]):
        c = r.get("counts") or {}
        rows.append([r["project"], r["verdict"], r["stage_reached"], str(c.get("levels", "-")),
                     str(c.get("topdowns", "-")), str(c.get("walls", "-")), str(c.get("critical", "-")), str(c.get("major", "-")),
                     str(c.get("stairs_open", "-")), str(c.get("slabs_missing", "-")),
                     f"{float(r.get('seconds') or 0):.0f} s"])
    return rows


def table_text(rows: list, title: str = "Pre-flight summary") -> str:
    """The markdown table of ``rows`` (lists of strings, pure)."""
    lines = [f"# {title}", "", "| " + " | ".join(SUMMARY_HEAD) + " |", "|" + "---|" * len(SUMMARY_HEAD)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def summary_text(reports: list, title: str = "Pre-flight summary") -> str:
    """The markdown table over the projects (pure)."""
    return table_text(summary_rows(reports), title)


def merged_text(stored: dict, reports: list, title: str = "Pre-flight summary") -> str:
    """The stored summary (``parse_summary``) with the rows of ``reports`` replaced or added (pure): a partial run keeps
    the other projects' stored rows."""
    rows = {p: [r.get(h, "-") for h in SUMMARY_HEAD] for p, r in stored.items()}
    rows.update({row[0]: row for row in summary_rows(reports)})
    return table_text([rows[p] for p in sorted(rows)], title)


def parse_summary(text: str) -> dict:
    """``{project: {"verdict", "stage reached", ...}}`` of a summary's markdown table (pure); the columns are read from
    the table's own header row, so a summary of an older layout still parses."""
    out: dict = {}
    head = None
    for line in text.splitlines():
        if not line.startswith("|") or line.startswith("|---"):
            continue
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if cells[0] == SUMMARY_HEAD[0]:
            head = cells
            continue
        if head and len(cells) >= len(head):
            out[cells[0]] = dict(zip(head, cells))
    return out


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _stage_index(name) -> int:
    return STAGE_ORDER.index(name) if name in STAGE_ORDER else -1


def gate(stored: dict, new: dict) -> tuple[list, list]:
    """``(failures, notes)`` of the new verdicts against the stored ones (pure; both ``{project: {"verdict": ...}}``):
    a failure is a verdict that got worse (``rank``), which includes every new crash and a crash at another stage; in the
    same verdict also a stage reached that moved earlier (structural -> reading) and levels or top-downs written that fell
    below the stored row (7 Dec 2026, P1 review). Notes: projects only in one of the two, improvements, a critical count
    that rose."""
    failures, notes = [], []
    for p in sorted(new):
        n = new[p]
        old = stored.get(p)
        if old is None:
            notes.append(f"{p}: not in the stored summary ({n['verdict']})")
            continue
        a, b = rank(old["verdict"]), rank(n["verdict"])
        if b > a:
            failures.append(f"{p}: {old['verdict']} -> {n['verdict']}")
        elif a > b:
            notes.append(f"{p}: better: {old['verdict']} -> {n['verdict']}")
        elif a == 2 and old["verdict"] != n["verdict"]:
            failures.append(f"{p}: {old['verdict']} -> {n['verdict']} (another crash)")
        else:
            so, sn = _stage_index(old.get("stage reached")), _stage_index(n.get("stage reached"))
            if a < 2 and so >= 0 and sn >= 0 and sn < so:
                failures.append(f"{p}: stage reached {old.get('stage reached')} -> {n.get('stage reached')} "
                                f"(same verdict: {n['verdict']})")
            for key in ("levels", "top-downs"):
                x, y = _int(old.get(key)), _int(n.get(key))
                if x is not None and y is not None and y < x:
                    failures.append(f"{p}: {key} {x} -> {y} (same verdict: {n['verdict']})")
        try:
            if int(n.get("critical")) > int(old.get("critical")):
                notes.append(f"{p}: critical findings {old.get('critical')} -> {n.get('critical')}")
        except (TypeError, ValueError):
            pass
        # round F1 (8 Dec 2026): a count that is stored and rises is a failure (the older summaries have no such column)
        for key in ("stairs open", "slabs missing"):
            x, y = _int(old.get(key)), _int(n.get(key))
            if x is not None and y is not None and y > x:
                failures.append(f"{p}: {key} {x} -> {y}")
    notes += [f"{p}: stored, not run now" for p in sorted(set(stored) - set(new))]
    return failures, notes
