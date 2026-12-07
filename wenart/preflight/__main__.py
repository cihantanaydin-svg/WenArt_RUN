"""``python -m wenart.preflight run | summary | gate`` (module docstring of ``wenart.preflight``)."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from wenart import preflight as PF

REPO = Path(__file__).resolve().parents[2]
BASELINE_DIR = REPO / "results" / "reading_baseline"
STORED = REPO / "results" / "preflight" / "latest.md"
LEFT_OUT = ("real08",)                  # left out of every set, as everywhere
CHILD_TIMEOUT_S = 3 * 3600


def project_set(kind: str) -> list:
    """``real`` / ``all``: the projects of the reading regression set (``results/reading_baseline/``), real08 left out."""
    names = sorted(p.stem for p in BASELINE_DIR.glob("*.json") if p.stem not in LEFT_OUT)
    return [n for n in names if kind == "all" or n.startswith("real")]


def run_one(project: str, work: Path, blender, sheets: bool, fresh: bool) -> dict:
    """One project in this process: the stages, the report files; returns the report."""
    from wenart.preflight import stages as ST

    work = Path(work)
    ctx = PF.Context(project=project, work=work, blender=blender)
    ctx.data["sheets"] = sheets
    if fresh:
        shutil.rmtree(ctx.out, ignore_errors=True)
        shutil.rmtree(ctx.report_dir, ignore_errors=True)
    rep = PF.run_stages(ST.STAGES, ctx)
    PF.write_report(ctx, rep)
    return rep


def run_child(project: str, work: Path, blender, sheets: bool, fresh: bool) -> dict:
    """One project in its own process (a killed or crashed process is that project's crash, never the whole run's)."""
    cmd = [sys.executable, "-m", "wenart.preflight", "run", "--project", project, "--work", str(work), "--child"]
    if blender:
        cmd += ["--blender", str(blender)]
    if not sheets:
        cmd.append("--no-sheets")
    if fresh:
        cmd.append("--fresh")
    t0 = time.monotonic()
    log = Path(work) / "preflight" / project / "child.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "wb") as fh:
        try:
            rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=str(REPO), timeout=CHILD_TIMEOUT_S,
                                env={**__import__("os").environ, "PYTHONPATH": str(REPO)}).returncode
        except subprocess.TimeoutExpired:
            rc = -9
    path = Path(work) / "preflight" / project / "preflight.json"
    if path.is_file() and rc in (0, 1, 2):
        return json.loads(path.read_text(encoding="utf-8"))
    rep = {"project": project, "verdict": PF.VERDICT_CRASH + "runner", "reasons": [f"the process ended with {rc}"],
           "stage_reached": "-", "seconds": round(time.monotonic() - t0, 1), "counts": {}, "images": [],
           "gpu_only": list(PF.GPU_ONLY),
           "stages": [{"name": "runner", "status": "failed", "seconds": 0.0, "counts": {}, "images": [],
                       "note": f"the pre-flight process ended with {rc}", "log_tail": PF.tail_of(log)}]}
    ctx = PF.Context(project=project, work=Path(work))
    PF.write_report(ctx, rep)
    return rep


def reports_in(work: Path) -> list:
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((Path(work) / "preflight").glob("*/preflight.json"))]


def write_summary(reports: list, out: Path) -> str:
    text = PF.summary_text(reports)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return text


def exit_code(reports: list) -> int:
    worst = max((PF.rank(r["verdict"]) for r in reports), default=0)
    return worst


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wenart.preflight", description=PF.__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="the pre-flight of one or several projects")
    r.add_argument("--project")
    r.add_argument("--projects", help="comma separated")
    r.add_argument("--all-real", action="store_true", help="the real projects of the regression set (real08 left out)")
    r.add_argument("--all", action="store_true", help="every project of the regression set (real08 left out)")
    r.add_argument("--work", default=None, help="work folder (default: a new temporary folder)")
    r.add_argument("--blender", default=None, help="the Blender 5.2.2 binary (default $WENART_BLENDER, "
                                                   "/home/user/tools/blender/blender)")
    r.add_argument("--no-sheets", action="store_true", help="skip the self-check's comparison sheets")
    r.add_argument("--fresh", action="store_true", help="start the project from nothing (default: reuse by fingerprint)")
    r.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    s = sub.add_parser("summary", help="one table over the projects run in --work")
    s.add_argument("--work", required=True)
    s.add_argument("--out", default=None, help="the file to write (e.g. results/preflight/<date>.md)")
    g = sub.add_parser("gate", help="fail when a verdict is worse than the stored summary")
    g.add_argument("--work", required=True)
    g.add_argument("--stored", default=str(STORED))
    g.add_argument("--update", action="store_true", help="store the new summary as the latest, when the gate holds")
    g.add_argument("--force", action="store_true", help="with --update: store it although the gate fails")
    a = ap.parse_args(argv)

    if a.cmd == "run":
        names = [p.strip() for p in (a.projects or "").split(",") if p.strip()]
        if a.project:
            names.insert(0, a.project)
        if a.all_real:
            names += project_set("real")
        if a.all:
            names += project_set("all")
        names = list(dict.fromkeys(names))
        if not names:
            print("preflight run: give --project, --projects, --all-real or --all")
            return 2
        work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="preflight_"))
        print(f"preflight work folder: {work}", flush=True)
        reports = []
        for p in names:
            if len(names) == 1:
                rep = run_one(p, work, a.blender, not a.no_sheets, a.fresh)
            else:
                rep = run_child(p, work, a.blender, not a.no_sheets, a.fresh)
            reports.append(rep)
            print(f"{p}: {rep['verdict']} (stage reached: {rep['stage_reached']}, {rep['seconds']:.0f} s) -> "
                  f"{work / 'preflight' / p / 'preflight.md'}", flush=True)
        if len(names) > 1:
            print(write_summary(reports_in(work), work / "preflight" / "summary.md"))
        return exit_code(reports)
    if a.cmd == "summary":
        reps = reports_in(Path(a.work))
        text = write_summary(reps, Path(a.out)) if a.out else PF.summary_text(reps)
        print(text)
        return 0
    reps = reports_in(Path(a.work))
    stored_path = Path(a.stored)
    stored = PF.parse_summary(stored_path.read_text(encoding="utf-8")) if stored_path.is_file() else {}
    new = PF.parse_summary(PF.summary_text(reps))
    failures, notes = PF.gate(stored, new)
    for n in notes:
        print(f"note: {n}")
    for f in failures:
        print(f"WORSE: {f}")
    print(f"preflight gate: {len(new)} project(s), {len(failures)} worse" if stored else
          f"preflight gate: no stored summary at {stored_path}: nothing to compare ({len(new)} project(s))")
    if a.update and (not failures or a.force):
        stored_path.parent.mkdir(parents=True, exist_ok=True)
        stored_path.write_text(PF.merged_text(stored, reps), encoding="utf-8")
        print(f"stored: {stored_path}")
    elif a.update:
        print("not stored: the gate fails (--force stores it anyway)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
