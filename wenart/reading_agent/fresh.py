"""The fresh reading a packet is made from (round R3, item 1; phase 2 of ``docs/roadmap_structure.md``).

What: ``fresh_reading(project, work)`` runs the project's own ingest at the CURRENT commit into ``<work>/outputs/<project>/`` and returns
that folder (``building.json``, ``sheets.json``, ``reading_check/decisions_<level>.json``, ``converted/``). It is the pre-flight's own
reading stage (``wenart.preflight.stages.reading``: ``Orchestrator.stage_sheets`` / ``stage_pipeline`` / ``stage_pipeline_final``), so the
packet is made of what the pod would read, not of an old stored reading.

Why: a stored reading of ``results/readings/`` has no line sets (``ls_...``), no gap decisions (``gp_...``), no wall pair records and
no ``section_floor_m`` on its RC9 findings; the reader of round R2 could not express a line role, an opening or a finding verdict on
it (``reader_reports.md``, round 2). The packet names its reading's commit and kind (``fresh`` | ``stored``).

How: ``reusable`` accepts a work folder that already holds this project's reading at the same commit (the pre-flight's own work folder:
the packet then costs nothing); otherwise the stage runs. A ``projects_dir`` other than the repository's ``projects/`` (a test's scratch
project) is read by ``wenart.ingest.pipeline.run_project``, the same ingest the stages call. No model API, no HTTP, no key.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Optional

from wenart.reading_agent.source import REPO, read_json_or_none

READING_FILES = ("building.json", "sheets.json")


class FreshReadingError(RuntimeError):
    """The project's ingest did not produce a reading (the message says which stage failed and why)."""


def head() -> Optional[str]:
    """The repository's current commit (short), the commit a fresh reading is made at."""
    from wenart.replay.corpus import git_head

    return git_head(REPO)


def reading_commit(folder) -> Optional[str]:
    """The commit a reading folder was made at (``sheets.json`` ``code_commit``), None when it says nothing."""
    doc = read_json_or_none(Path(folder) / "sheets.json") or {}
    return doc.get("code_commit") or ((read_json_or_none(Path(folder) / "building.json") or {}).get("project") or {}).get("pipeline_commit")


def same_commit(a: Optional[str], b: Optional[str]) -> bool:
    """Two short commit ids name one commit (one is the prefix of the other; an unknown one never matches)."""
    a, b = str(a or "").strip(), str(b or "").strip()
    return bool(a) and bool(b) and a != "unknown" and b != "unknown" and (a.startswith(b) or b.startswith(a))


def reusable(folder, commit: Optional[str] = None) -> bool:
    """Whether ``folder`` holds a reading (``building.json``, ``sheets.json``) made at ``commit`` (default: the current one)."""
    folder = Path(folder)
    if not all((folder / name).is_file() for name in READING_FILES):
        return False
    return same_commit(reading_commit(folder), commit if commit is not None else head())


def outputs_of(work, project: str) -> Path:
    return Path(work) / "outputs" / project


def preflight_ingest(project: str, work: Path, log: Callable = print) -> Path:
    """The pre-flight's reading stage for ``project`` into ``<work>/outputs/<project>`` (``wenart.preflight.stages.reading``)."""
    from wenart import preflight as PF
    from wenart.preflight import stages as ST

    work = Path(work)
    old = os.environ.get("WENART_OUTPUTS_ARCHIVE")
    os.environ["WENART_OUTPUTS_ARCHIVE"] = str(work / "outputs-archive")       # everything stays under the work folder
    try:
        ctx = PF.Context(project=project, work=work)
        res = ST.reading(ctx)
    finally:
        if old is None:
            os.environ.pop("WENART_OUTPUTS_ARCHIVE", None)
        else:
            os.environ["WENART_OUTPUTS_ARCHIVE"] = old
    if res.status in PF.STOPPING:
        raise FreshReadingError(f"{project}: the pre-flight's reading stage ended {res.status}: {res.note}"
                                + (f"\n{res.log_tail}" if res.log_tail else ""))
    log(f"{project}: pre-flight reading stage {res.status}: {res.note}")
    return ctx.out


def direct_ingest(project: str, work: Path, projects_dir: Path, log: Callable = print) -> Path:
    """The project's ingest (``pipeline.run_project``, no AI answers) over a project folder of ``projects_dir``."""
    from wenart.ingest import pipeline as PL

    out = outputs_of(work, project)
    out.mkdir(parents=True, exist_ok=True)
    PL.run_project(Path(projects_dir) / project, out, no_ai=True)
    log(f"{project}: ingest of {Path(projects_dir) / project} into {out}")
    return out


def fresh_reading(project: str, work, projects_dir: Optional[Path] = None, log: Callable = print,
                  ingest: Optional[Callable] = None) -> tuple:
    """``(folder, how)``: the project's reading at the current commit and how it came: ``reused`` (the work folder held one at this
    commit) or ``run``. ``ingest(project, work)`` replaces the stage (tests)."""
    work = Path(work)
    folder = outputs_of(work, project)
    if reusable(folder):
        log(f"{project}: the work folder holds this project's reading at commit {reading_commit(folder)}: reused")
        return folder, "reused"
    default_projects = projects_dir is None or Path(projects_dir).resolve() == (REPO / "projects").resolve()
    if ingest is not None:
        out = ingest(project, work)
    elif default_projects:
        out = preflight_ingest(project, work, log)
    else:
        out = direct_ingest(project, work, Path(projects_dir), log)
    out = Path(out)
    if not (out / "building.json").is_file():
        raise FreshReadingError(f"{project}: the ingest wrote no building.json into {out}")
    return out, "run"
