"""``python -m wenart.replay run``: the consumers (``wenart.replay.consumers.STEPS``) over the corpus, one process per
project when ``--jobs`` is more than 1 (each project in its own process, as the pre-flight does), the report files and
the summary."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import time
import traceback
from pathlib import Path
from typing import Optional

from wenart.replay import (BAD, BUDGET_S, FAILED, KNOWN, OK, SKIPPED, STOPPING, STOPS_AT_REVIEW, WARNING, REPO, Result,
                           apply_known, crash, known_findings)
from wenart.replay import consumers as CO
from wenart.replay import corpus as C

PROJECT_BUDGET_S = 600.0         # a project over this is listed in the summary (never skipped silently)


def _row(name: str, res: Result, seconds: float) -> dict:
    return {"name": name, "status": res.status, "seconds": round(seconds, 2), "note": res.note,
            "counts": dict(res.counts), "problems": list(res.problems), "error": res.error}


def replay_project(project: str, work: Path, corpus: Path = C.CORPUS_DIR, repo: Path = REPO, deep: bool = False,
                   known: Optional[list] = None, bare: bool = False) -> dict:
    """The consumers of ``CO.STEPS`` over one corpus project, in this process; the report (also written to
    ``<work>/replay/<project>/replay.json|md``). ``deep`` / ``bare``: the steps ``--deep`` and ``--bare`` turn on."""
    work = Path(work)
    from wenart.schema import contracts as K

    keep = {k: os.environ.get(k) for k in (*CO.OFFLINE_ENV, "WENART_OUTPUTS_ARCHIVE", K.REPLAY_READING_ENV)}
    os.environ.update(CO.OFFLINE_ENV)
    os.environ[K.REPLAY_READING_ENV] = "1"        # a stored reading carries the loader's legacy mark through the stages' saves
    os.environ["WENART_OUTPUTS_ARCHIVE"] = str(work / "outputs-archive")
    t_all = time.monotonic()
    rows: list = []
    stop = None
    try:
        shutil.rmtree(work / "outputs" / project, ignore_errors=True)
        try:
            reading, sheets = C.load(project, repo, corpus)
        except (OSError, ValueError) as exc:
            reading = sheets = None
            rows.append(_row("corpus", crash(exc), 0.0))
        if reading is not None:
            ctx = CO.Ctx(project, work, repo, reading, sheets, deep=deep, corpus=corpus, bare=bare)
            ctx.rows = rows
            for step in CO.STEPS:
                if (step.opt == "deep" and not deep) or (step.opt == "bare" and not bare):
                    continue
                run_step(ctx, step)
            stop = ctx.data.get("stop")
    finally:
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    used = apply_known(project, rows, known if known is not None else known_findings(corpus))
    report = {"project": project, "seconds": round(time.monotonic() - t_all, 1), "consumers": rows,
              "known_used": [{k: u.get(k) for k in ("project", "consumer", "match")} for u in used],
              "status": project_status(rows, stop), "stops_at_review": stop}
    write_report(report, work / "replay" / project)
    return report


def run_step(ctx: "CO.Ctx", step: "CO.Step") -> None:
    """One step: skipped when a step it needs did not run clean or the reading stops the pod; a crash is a failure."""
    rows = ctx.rows
    stop = ctx.data.get("stop")
    for name in step.names:
        if any(r["name"] == name for r in rows):
            return
    why = stop if stop and step.name != "reading_contract" else None
    for need in step.needs:
        if why is None and (ctx.status_of(need) in STOPPING or ctx.status_of(need) is None):
            why = f"needs {need}: {ctx.status_of(need) or 'not run'}"
    if why is not None:
        rows.extend(_row(n, Result(SKIPPED, why), 0.0) for n in step.names)
        return
    t0 = time.monotonic()
    printed = io.StringIO()                  # what the pod's functions print goes to the row, not to the terminal
    from wenart.schema import contracts as K

    was = os.environ.get(K.REPLAY_READING_ENV)
    os.environ[K.REPLAY_READING_ENV] = "1"        # the stored reading carries the loader's legacy mark through the stage's saves
    try:
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
            out = step.fn(ctx)
    except Exception as exc:  # noqa: BLE001 - a consumer that raises is the finding
        row = _row(step.name, crash(exc), time.monotonic() - t0)
        row["output"] = printed.getvalue()[-1500:]
        rows.append(row)
        rows.extend(_row(n, Result(SKIPPED, f"{step.name} crashed"), 0.0) for n in step.names[1:])
        return
    finally:
        if was is None:
            os.environ.pop(K.REPLAY_READING_ENV, None)
        else:
            os.environ[K.REPLAY_READING_ENV] = was
    spent = time.monotonic() - t0
    pairs = [(step.name, out)] if isinstance(out, Result) else list(out)
    for name, res in pairs:
        own = res.counts.pop("record_seconds", None)       # a stage of the orchestrator's phase4: its record's time
        row = _row(name, res, own if own is not None else (spent if name == step.names[0] else 0.0))
        row["output"] = printed.getvalue()[-1500:] if name == step.names[0] else ""
        rows.append(row)


def project_status(rows: list, stop: Optional[str] = None) -> str:
    """failed > stops at review > known > ok. A reading that needs review is neither ok nor failed: the pod stops there
    (``stop`` is the reason the reading consumer set), so every later consumer is skipped; it does not fail the run."""
    if any(r["status"] == FAILED for r in rows):
        return FAILED
    if stop:
        return STOPS_AT_REVIEW
    if any(r["status"] == KNOWN for r in rows):
        return KNOWN
    return OK


def counts_of(rows: list) -> dict:
    out = {OK: 0, WARNING: 0, KNOWN: 0, FAILED: 0, SKIPPED: 0}
    for r in rows:
        out[r["status"]] = out.get(r["status"], 0) + 1
    return out


# ------------------------------------------------------------------------------------------------ the files
def write_report(report: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "replay.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (folder / "replay.md").write_text(project_md(report), encoding="utf-8")


def project_md(report: dict) -> str:
    c = counts_of(report["consumers"])
    lines = [f"# Replay of {report['project']}: {report['status']}", "",
             f"{report['seconds']} s; " + ", ".join(f"{n} {k}" for k, n in c.items() if n), "",
             "| consumer | status | seconds | note |", "|---|---|---|---|"]
    if report.get("stops_at_review"):
        lines[2:2] = [f"Stops at review: {report['stops_at_review']}", ""]
    for r in report["consumers"]:
        lines.append(f"| {r['name']} | {r['status']} | {r['seconds']} | {str(r['note'])[:160].replace('|', '/')} |")
    for r in report["consumers"]:
        if r["status"] not in (FAILED, KNOWN):
            continue
        lines += ["", f"## {r['name']}: {r['status']}", "", r["note"], ""]
        for p in r["problems"][:30]:
            lines.append(f"- {p}")
        if len(r["problems"]) > 30:
            lines.append(f"- ... and {len(r['problems']) - 30} more")
        if r.get("output"):
            lines += ["", "What it printed (tail):", "", "```", r["output"].strip(), "```"]
        err = r.get("error")
        if err:
            if err.get("record"):
                rec = err["record"]
                lines += ["", f"The record it was reading: `{rec['variable']}` {rec['id']} in {rec['frame']}", "",
                          "```json", rec["record"], "```"]
            lines += ["", "```", (err.get("traceback") or "").strip()[-3000:], "```"]
    return "\n".join(lines) + "\n"


def summary_md(reports: list, stale: list, seconds: float, jobs: int, budget: float = BUDGET_S) -> str:
    names = []
    for rep in reports:
        for r in rep["consumers"]:
            if r["name"] not in names:
                names.append(r["name"])
    lines = ["# Replay summary", "",
             f"{len(reports)} project(s), {seconds:.0f} s on {jobs} job(s) (budget {budget:.0f} s)", "",
             "| project | verdict | ok | warning | known | failed | skipped | seconds |", "|---|---|---|---|---|---|---|---|"]
    for rep in sorted(reports, key=lambda r: r["project"]):
        c = counts_of(rep["consumers"])
        lines.append(f"| {rep['project']} | {rep['status']} | {c[OK]} | {c[WARNING]} | {c[KNOWN]} | {c[FAILED]} | "
                     f"{c[SKIPPED]} | {rep['seconds']} |")
    over = [r for r in reports if r["seconds"] > PROJECT_BUDGET_S]
    if over:
        lines += ["", "Over the per-project budget (" + f"{PROJECT_BUDGET_S:.0f} s): " +
                  ", ".join(f"{r['project']} ({r['seconds']} s)" for r in over)]
    stops = [rep for rep in reports if rep.get("stops_at_review")]
    if stops:
        lines += ["", "## Stops at review (the reading needs review: the pod stops there, the later consumers are skipped)", ""]
        for rep in sorted(stops, key=lambda r: r["project"]):
            lines.append(f"- {rep['project']}: {rep['stops_at_review']}")
    bad = [(rep["project"], r) for rep in reports for r in rep["consumers"] if r["status"] == FAILED]
    if bad:
        lines += ["", "## Failures", ""]
        for p, r in bad:
            lines.append(f"- {p} {r['name']}: {r['note']}")
    known = [(rep["project"], r) for rep in reports for r in rep["consumers"] if r["status"] == KNOWN]
    if known:
        lines += ["", "## Known findings (results/readings/known.json)", ""]
        for p, r in known:
            lines.append(f"- {p} {r['name']}: {r['note'][:300]}")
    if stale:
        lines += ["", "## Stale known findings (no longer shown: remove them from known.json)", ""]
        for s in stale:
            lines.append(f"- {s.get('project')} {s.get('consumer')}: {s.get('match')}")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------------------------------------ the whole run
def _worker(args: tuple) -> dict:
    project, work, corpus, repo, deep, known, bare = args
    try:
        return replay_project(project, Path(work), Path(corpus), Path(repo), deep, known, bare)
    except Exception as exc:  # noqa: BLE001 - the worker never dies silently
        rep = {"project": project, "seconds": 0.0, "status": FAILED, "known_used": [],
               "consumers": [_row("replay", crash(exc), 0.0)]}
        write_report(rep, Path(work) / "replay" / project)
        return rep


def run(projects: Optional[list] = None, work: Optional[Path] = None, corpus: Path = C.CORPUS_DIR, repo: Path = REPO,
        jobs: int = 1, deep: bool = False, bare: bool = False, out=print) -> dict:
    """Replay ``projects`` (default: the whole corpus); ``{"reports", "stale", "seconds", "failed", "summary"}``."""
    work = Path(work) if work else default_work()
    names = list(projects) if projects else C.projects(corpus)
    unknown = [n for n in names if not C.building_path(n, corpus).is_file()]
    if unknown:
        raise SystemExit(f"not in the corpus ({corpus}): {', '.join(unknown)}")
    known = known_findings(corpus)
    names.sort(key=lambda n: -C.building_path(n, corpus).stat().st_size)      # the big ones start first (the long pole)
    t0 = time.monotonic()
    args = [(n, str(work), str(corpus), str(repo), deep, known, bare) for n in names]
    reports: list = []
    if jobs <= 1 or len(names) <= 1:
        for a in args:
            reports.append(_worker(a))
            out(f"{a[0]}: {reports[-1]['status']} in {reports[-1]['seconds']} s")
    else:
        import multiprocessing
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(max_workers=jobs, mp_context=multiprocessing.get_context("spawn"),
                                 max_tasks_per_child=1) as pool:
            for rep in pool.map(_worker, args):
                reports.append(rep)
                out(f"{rep['project']}: {rep['status']} in {rep['seconds']} s")
    seconds = time.monotonic() - t0
    used = {(u["project"], u["consumer"], u["match"]) for rep in reports for u in rep["known_used"]}
    stale = [k for k in known if k.get("project") in names and (k["project"], k["consumer"], k["match"]) not in used]
    summary = summary_md(reports, stale, seconds, jobs)
    (work / "replay").mkdir(parents=True, exist_ok=True)
    (work / "replay" / "summary.md").write_text(summary, encoding="utf-8")
    (work / "replay" / "summary.json").write_text(json.dumps(
        {"seconds": round(seconds, 1), "jobs": jobs, "deep": deep, "bare": bare, "stale_known": stale,
         "projects": {r["project"]: {"status": r["status"], "seconds": r["seconds"],
                                     "counts": counts_of(r["consumers"]),
                                     "stops_at_review": r.get("stops_at_review")} for r in reports}},
        indent=1) + "\n", encoding="utf-8")
    failed = [r["project"] for r in reports if r["status"] == FAILED]
    return {"reports": reports, "stale": stale, "seconds": seconds, "failed": failed, "summary": summary,
            "work": work}


def default_work() -> Path:
    """Under the session's scratch area when the environment names one (``$WENART_PREFLIGHT_WORK``, ``$CLAUDE_SCRATCHPAD``),
    else ``<repo>/outputs/replay/`` (git-ignored); never a bare folder in the system's temporary directory."""
    import tempfile

    env = (os.environ.get("WENART_PREFLIGHT_WORK") or os.environ.get("CLAUDE_SCRATCHPAD") or "").strip()
    root = Path(env) / "replay_work" if env else REPO / "outputs" / "replay"
    root.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%dT%H%M%S_"), dir=str(root)))
