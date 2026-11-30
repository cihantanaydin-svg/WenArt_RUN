"""The local structure check before a pod (30 Nov 2026, round 5c-A, A2, lesson UL575; the user: the structure check pods
of real06, real10, real15 and real17 cost about 130 min, "cheaper and checked locally first").

    python -m wenart.audit.local_gate --projects real06,real10,real15,real17 [--source fresh|run] [--run runs/<job>]
                                      [--out DIR] [--blender PATH | --no-blender] [--keep]

What it runs per project, on this machine's CPU, with the code of this checkout (each step timed, its log kept; a step
that fails stops that project and the command exits 1, so the pod is not started):

1. the inputs of the build (``--source``):
   - ``fresh`` (default): the reading of ``projects/<p>`` as the pod reads it, with no AI answer (``wenart.sheets
     --no-ai``, ``wenart.ingest.pipeline --no-ai``: unanswered pieces stay unknown), the site platforms hook, the style
     and the fit; the structure run's bare build keeps only the drawn fixed equipment, so the fitted building is the
     building to build;
   - ``run``: an earlier run's furnished building (``runs/<job>/results/furniture/<p>``, the newest run that has it
     unless ``--run``): its decor answers applied and the refit with its locked check (``scripts/preflight_local.py``'s
     steps);
2. the plan (``build.prepare`` of the bare building with the brief and the style family, as the build does it in
   Blender): the planned model, the architect's decisions and open points, the site plan (its platform check), the
   model review of the planned model (every check that needs no scene) and Argus' stage conservation over the inputs
   and the planned model;
3. the Blender build (``wenart.blender.cli build``, the structure run's bare build, no textures, one preview sample,
   the camera search) when a Blender is found (``--blender``, ``$WENART_BLENDER``, the install candidates, ``PATH``):
   the scene, its manifest, the build's own model review and the review after the build;
4. Argus on the project's output folder (``python -m wenart.audit run --pod``) when the scene was built.

It writes ``local_gate.md`` and ``local_gate.json`` in ``--out`` (default ``runs/local-gate-<stamp>``, git-ignored):
per project and step the status, the minutes and the counts, and the list of what only the pod checks
(``POD_ONLY``). ``--keep`` keeps the readings' DWG conversions (deleted by default: disk).

Exit codes (round 5c-A review, D5, lesson UL583: a typo'd project name or a wrong ``--blender`` path said "ok" with
nothing checked): 0 every project read, planned, built and audited (the build and Argus left out only with an explicit
``--no-blender``); 1 FAILED, a step failed; 2 a wrong argument (no project named, a ``--blender`` that is no executable
file); 3 INCOMPLETE, nothing failed but a project was not checked (no ``projects/<p>``) or its build was skipped because
no Blender was found.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

REPO = Path(__file__).resolve().parents[2]

# What the local gate cannot check: the pod's own parts (the structure profile's stages that need the GPU, the volume's
# assets or the vision models)
POD_ONLY = (
    "the recognition answers of the vision models (the local reading leaves unanswered pieces unknown)",
    "the layout's and the decor's AI answers (a structure run builds the bare building, so only the drawn fixed "
    "equipment and the stairs matter)",
    "textures, HDRIs and the vegetation models of /workspace/assets (the local build has no textures)",
    "the exterior renders and the labelled top-down renders on the GPU (Cycles; the local build renders one-sample "
    "previews only)",
    "the vision checks of the renders (expected, check, combine)",
    "the pod's own environment: its venv, its Blender add-ons (sapling), its watchdog and the job scripts",
)
STEP_TIMEOUT_S = 5400
RC_OK, RC_FAILED, RC_ARGS, RC_INCOMPLETE = 0, 1, 2, 3


def _now() -> float:
    return time.time()


def _run(cmd: list[str], log: Path, env: Optional[dict] = None, ok_codes=(0,), timeout: int = STEP_TIMEOUT_S
         ) -> tuple[int, float]:
    t0 = _now()
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w", encoding="utf-8") as fh:
        fh.write("$ " + " ".join(cmd) + "\n")
        fh.flush()
        try:
            rc = subprocess.run(cmd, cwd=str(REPO), stdout=fh, stderr=subprocess.STDOUT, env=env,
                                timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            fh.write(f"\nTIMEOUT after {timeout} s\n")
            rc = 124
    return (0 if rc in ok_codes else rc), _now() - t0


def _tail(log: Path, n: int = 12) -> str:
    try:
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(lines[-n:])


def newest_run(project: str, runs: Path) -> Optional[Path]:
    """The newest ``runs/<job>`` whose results hold the project's furnished building (pure apart from the disk)."""
    cands = sorted((p for p in runs.glob("*") if (p / "results" / "furniture" / project /
                                                  "building_furnished.json").is_file()), reverse=True)
    return cands[0] if cands else None


class Gate:
    def __init__(self, out: Path, blender: Optional[str], keep: bool, py: str = sys.executable):
        self.out, self.blender, self.keep, self.py = out, blender, keep, py
        self.rows: list[dict] = []

    def step(self, project: str, name: str, cmd: Optional[list[str]] = None, fn=None, env=None, ok_codes=(0,)
             ) -> bool:
        pdir = self.out / project
        log = pdir / "logs" / f"{name}.log"
        log.parent.mkdir(parents=True, exist_ok=True)        # round 5c-A review (m6): before any step writes to it
        row = {"project": project, "step": name, "status": "ok", "seconds": 0.0, "note": "", "log": str(log)}
        t0 = _now()
        try:
            if cmd is not None:
                rc, secs = _run(cmd, log, env=env, ok_codes=ok_codes)
                row["seconds"] = round(secs, 1)
                if rc:
                    row.update(status="failed", note=f"rc {rc}: " + _tail(log, 6).replace("\n", " | ")[-600:])
            else:
                note = fn(log)
                row["seconds"] = round(_now() - t0, 1)
                row["note"] = note or ""
        except Exception as exc:  # noqa: BLE001 - a failed step is reported, the gate goes on with the next project
            row.update(status="failed", seconds=round(_now() - t0, 1), note=f"{type(exc).__name__}: {exc}")
            with open(log, "a", encoding="utf-8") as fh:
                import traceback
                fh.write(traceback.format_exc())
        self.rows.append(row)
        print(f"{project:8s} {name:14s} {row['status']:7s} {row['seconds']:7.1f}s {row['note'][:160]}", flush=True)
        return row["status"] == "ok"

    def skip(self, project: str, name: str, why: str, asked: bool = False) -> None:
        """A step not run: ``asked`` when the command line asked for it (``--no-blender``), else the gate is
        INCOMPLETE (``result``)."""
        self.rows.append({"project": project, "step": name, "status": "skipped", "seconds": 0.0, "note": why,
                          "log": None, "asked": bool(asked)})
        print(f"{project:8s} {name:14s} skipped {why}", flush=True)

    def result(self) -> tuple[str, int]:
        """``(word, exit code)``: FAILED (a step failed), INCOMPLETE (a step skipped that the command line did not
        ask to skip, or no step at all), else ok (round 5c-A review, D5)."""
        if any(r["status"] == "failed" for r in self.rows):
            return "FAILED", RC_FAILED
        if not self.rows or any(r["status"] == "skipped" and not r.get("asked") for r in self.rows):
            return "INCOMPLETE", RC_INCOMPLETE
        return "ok", RC_OK

    # ------------------------------------------------------------------------------------------------ inputs
    def fresh(self, project: str, pdir: Path) -> bool:
        proj = REPO / "projects" / project
        ok = self.step(project, "sheets", [self.py, "-m", "wenart.sheets", str(proj), "--out", str(pdir), "--no-ai"],
                       ok_codes=(0, 4))
        ok = ok and self.step(project, "reading", [self.py, "-m", "wenart.ingest.pipeline", str(proj), "--out",
                                                   str(pdir), "--no-ai"])
        ok = ok and self.step(project, "platforms", [self.py, "-m", "wenart.blender.site", "platforms",
                                                     str(pdir / "building.json")])
        ok = ok and self.step(project, "style", [self.py, "-m", "wenart.style", str(proj), "--out",
                                                 str(pdir / "style.json")])
        from wenart.run import stages as S
        ok = ok and self.step(project, "fit", [self.py, "-m", "wenart.furniture.fit", str(pdir / "building.json"),
                                               "--catalog", S.CATALOG, "--out", str(pdir / "building_fitted.json"),
                                               "--assets", str(REPO / "assets")])
        if ok:
            shutil.copyfile(pdir / "building_fitted.json", pdir / "building_final.json")
        if not self.keep:
            shutil.rmtree(pdir / "converted", ignore_errors=True)
        return ok

    def from_run(self, project: str, pdir: Path, job: Path) -> bool:
        src = job / "results" / "furniture" / project
        for name in ("building.json", "style.json", "completion.json"):
            if (src / name).is_file():
                shutil.copyfile(src / name, pdir / name)
        ok = self.step(project, "decor", [self.py, "-m", "wenart.furniture.decor_ai", "apply",
                                          str(src / "building_furnished.json"), "--style", str(src / "style.json"),
                                          "--answers", str(src / "decor_ai_answers.json"), "--out",
                                          str(pdir / "building_decor.json"), "--debug", str(pdir / "decor_debug")])
        from wenart.run import stages as S
        cmd = [self.py, "-m", "wenart.furniture.fit", str(pdir / "building_decor.json"), "--catalog", S.CATALOG,
               "--out", str(pdir / "building_final.json"), "--assets", str(REPO / "assets"), "--style",
               str(src / "style.json"), "--source", str(src / "building.json")]
        if (src / "completion.json").is_file():
            cmd += ["--completion", str(src / "completion.json")]
        return ok and self.step(project, "refit", cmd)

    # ------------------------------------------------------------------------------------------------ plan
    def plan(self, project: str, pdir: Path) -> dict:
        info: dict = {}

        def run(log: Path) -> str:
            from wenart.audit import conservation as CO
            from wenart.blender import architect as AR
            from wenart.blender import architect_actions as AA
            from wenart.blender import build as B
            from wenart.blender import cli as C
            from wenart.blender import model_review as MR

            data = json.loads((pdir / "building_final.json").read_text(encoding="utf-8"))
            if data.get("status") != "ok":
                raise RuntimeError(f"building status {data.get('status')!r}: the build would refuse it")
            bare, left, kept = B.bare_building(data)
            loaded = C.load_brief_arg(str(REPO / "projects" / project))
            if loaded is not None:
                loaded = dict(loaded, architect_answers=AA.answers_for_build(pdir / "building_final.json", data,
                                                                             REPO / "projects" / project))
            brief = json.loads(json.dumps(loaded)) if loaded is not None else None
            B.RAISED_PATH = pdir / B.RAISED_FILE
            t0 = _now()
            prep = B.prepare(bare, "base", brief, style_family=B.style_family_of(pdir / "style.json"))
            info["prepare_s"] = round(_now() - t0, 1)
            planned = prep["building"]
            (pdir / "plan").mkdir(exist_ok=True)
            (pdir / "plan" / "building_planned.json").write_text(
                json.dumps(planned, indent=1, ensure_ascii=False, default=lambda v: sorted(v) if isinstance(v, set)
                           else str(v)), encoding="utf-8")
            arch = prep.get("architect") or {}
            (pdir / "plan" / "architect.json").write_text(json.dumps(arch, indent=1, ensure_ascii=False, default=str),
                                                          encoding="utf-8")
            review = MR.review(planned, None, prep)
            (pdir / "plan" / "model_review_planned.json").write_text(json.dumps(review, indent=1, default=str),
                                                                     encoding="utf-8")
            stages = [s for s in CO.load(pdir) if s[0] in ("reading", "fit", "final")]
            stages.append(("build", json.loads(json.dumps(planned, default=str))))
            cons = CO.audit(stages, None, bare=True)
            sev = {k: sum(1 for f in review["findings"] if f["severity"] == k) for k in ("critical", "major")}
            csev = {k: sum(1 for f in cons["findings"] if f["severity"] == k) for k in ("critical", "major")}
            site = prep.get("site") or {}
            pc = site.get("platform_check") or {}
            closures = 0
            roof = prep.get("roof") or {}
            over = next((lv for lv in planned.get("levels") or [] if lv.get("id") == roof.get("over_level_id")), None)
            if roof.get("equations") and over is not None:
                from wenart.blender import roof as RF
                closures = sum(1 for cs in RF.parapet_cuts(roof, planned, over).values() for c in cs
                               if c.get("gable_from") is not None)
            info["gable_closures"] = closures
            info.update(levels=len(planned.get("levels") or []), walls=len(planned.get("walls") or []),
                        openings=len(planned.get("openings") or []), rooms=len(planned.get("rooms") or []),
                        left_out=left, fixed_kept=kept, defaults=len(prep.get("architect_defaults") or {}),
                        open_points=len(AR.open_keys(arch)) if arch else 0,
                        open_major=len(AR.open_keys(arch, "major")) if arch else 0,
                        review_critical=sev["critical"], review_major=sev["major"],
                        conservation_critical=csev["critical"], conservation_major=csev["major"],
                        roof=(prep.get("roof") or {}).get("type"), roof_parts=len((prep.get("roof") or {}).get("parts")
                                                                                  or []),
                        platforms_planned=pc.get("planned"), platforms_built=pc.get("built"),
                        platforms_skipped=len(pc.get("skipped") or []), warnings=len(prep.get("warnings") or []))
            with open(log, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(info, indent=1) + "\n")
                for f in review["findings"]:
                    if f["severity"] in ("critical", "major"):
                        fh.write(f"{f['check']} {f['severity']} {f.get('target')}: {f.get('message')}\n")
                for f in cons["findings"]:
                    if f["severity"] in ("critical", "major"):
                        fh.write(f"{f['check']} {f['severity']} {f.get('target')}: {f.get('message')}\n")
            return (f"prepare {info['prepare_s']:.0f} s; {info['levels']} levels, {info['walls']} walls, "
                    f"{info['openings']} openings; architect {info['defaults']} defaults, {info['open_major']} major "
                    f"open; review {sev['critical']} critical / {sev['major']} major; conservation "
                    f"{csev['critical']} / {csev['major']}; roof {info['roof']} ({info['roof_parts']} parts, "
                    f"{closures} gable closure(s)); platforms {pc.get('planned')} planned / {pc.get('built')} built, "
                    f"{len(pc.get('skipped') or [])} skipped")
        info["ok"] = self.step(project, "plan", fn=run)
        return info

    # ------------------------------------------------------------------------------------------------ build
    def build(self, project: str, pdir: Path) -> bool:
        env = dict(os.environ, WENART_BARE_BUILD="1", WENART_BLENDER=self.blender)
        cmd = [self.py, "-m", "wenart.blender.cli", "build", "--building", str(pdir / "building_final.json"),
               "--style", str(pdir / "style.json"), "--assets", str(REPO / "assets"), "--out", str(pdir / "scene"),
               "--preview-samples", "1", "--camera-policy", "search", "--brief", str(REPO / "projects" / project),
               "--no-textures"]
        ok = self.step(project, "blender_build", cmd, env=env)
        man = pdir / "scene" / "scene_manifest.json"
        if ok and man.is_file():
            m = json.loads(man.read_text(encoding="utf-8"))
            row = self.rows[-1]
            row["note"] = (f"{len(m.get('objects') or [])} objects, phases " +
                           ", ".join(f"{k} {v:.0f}" for k, v in (m.get("phase_seconds") or {}).items() if v >= 1))
            mr = pdir / "scene" / "model_review.json"
            if mr.is_file():
                r = json.loads(mr.read_text(encoding="utf-8"))
                row["note"] += (f"; review {sum(1 for f in r['findings'] if f['severity'] == 'critical')} critical / "
                                f"{sum(1 for f in r['findings'] if f['severity'] == 'major')} major "
                                f"({r.get('refreshed') or 'Blender'})")
        return ok

    def argus(self, project: str, pdir: Path) -> bool:
        ok = self.step(project, "argus", [self.py, "-m", "wenart.audit", "run", "--pod", str(pdir), "--out",
                                          str(pdir / "argus")])
        if ok:
            last = [ln for ln in _tail(Path(self.rows[-1]["log"]), 40).splitlines() if ln.startswith("Argus ")]
            if last:
                self.rows[-1]["note"] = last[-1][:300]
        return ok

    # ------------------------------------------------------------------------------------------------ report
    def report(self, meta: dict) -> tuple[Path, Path]:
        js = self.out / "local_gate.json"
        md = self.out / "local_gate.md"
        js.write_text(json.dumps({"meta": meta, "steps": self.rows, "pod_only": list(POD_ONLY)}, indent=1),
                      encoding="utf-8")
        lines = [f"# Local structure gate ({meta['when']})", "",
                 f"Code {meta['commit']}; projects {', '.join(meta['projects'])}; source {meta['source']}; Blender "
                 f"{meta['blender'] or 'none (the build steps are skipped)'}.", "",
                 "| project | step | status | min | note |", "|---|---|---|---|---|"]
        for r in self.rows:
            note = str(r["note"]).replace("|", "/").replace("\n", " ")[:300]
            lines.append(f"| {r['project']} | {r['step']} | {r['status']} | {r['seconds'] / 60.0:.1f} | {note} |")
        failed = [r for r in self.rows if r["status"] == "failed"]
        skipped = [r for r in self.rows if r["status"] == "skipped" and not r.get("asked")]
        word, _rc = self.result()
        lines += ["", f"Result: {word} ({len(failed)} failed step(s), {len(skipped)} step(s) not checked).", "",
                  "Only the pod checks:", ""] + [f"- {p}" for p in POD_ONLY]
        md.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return md, js


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wenart.audit.local_gate", description=__doc__.split("\n\n")[0])
    ap.add_argument("--projects", required=True, help="projects, commas or spaces")
    ap.add_argument("--source", choices=("fresh", "run"), default="fresh",
                    help="fresh: read the project here with no AI answer; run: an earlier run's furnished building")
    ap.add_argument("--run", default=None, help="with --source run: runs/<job> (default: the newest run per project)")
    ap.add_argument("--out", default=None, help="output folder (default runs/local-gate-<stamp>)")
    ap.add_argument("--blender", default=None, help="the Blender binary (default $WENART_BLENDER, the candidates, PATH)")
    ap.add_argument("--no-blender", action="store_true", help="skip the Blender build and Argus on the scene")
    ap.add_argument("--keep", action="store_true", help="keep the DWG conversions of the fresh readings")
    a = ap.parse_args(argv)
    projects = [p for p in a.projects.replace(",", " ").split() if p]
    if not projects:
        ap.error("--projects names no project")
    if a.blender and not a.no_blender:
        # round 5c-A review (D5): a wrong path is an error, never a silent fall-back to another Blender or to none
        bp = Path(a.blender)
        if not bp.is_file() or not os.access(bp, os.X_OK):
            ap.error(f"--blender {a.blender}: not an executable file")
    out = Path(a.out) if a.out else REPO / "runs" / f"local-gate-{time.strftime('%Y%m%d-%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    blender = None
    if not a.no_blender:
        if a.blender:
            os.environ["WENART_BLENDER"] = a.blender
        from wenart.blender import cli as C
        blender = C.find_blender()
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO), capture_output=True,
                                text=True).stdout.strip()
    except OSError:
        commit = "?"
    gate = Gate(out, blender, a.keep)
    t0 = _now()
    for p in projects:
        pdir = out / p
        pdir.mkdir(parents=True, exist_ok=True)
        if not (REPO / "projects" / p).is_dir():
            gate.skip(p, "inputs", f"no projects/{p}: nothing checked")
            continue
        if a.source == "run":
            job = Path(a.run) if a.run else newest_run(p, REPO / "runs")
            if job is None or not (job / "results" / "furniture" / p / "building_furnished.json").is_file():
                gate.rows.append({"project": p, "step": "inputs", "status": "failed", "seconds": 0.0, "log": None,
                                  "note": "no run with results/furniture/<p>/building_furnished.json"})
                continue
            ok = gate.from_run(p, pdir, job)
        else:
            ok = gate.fresh(p, pdir)
        if not ok:
            continue
        if not gate.plan(p, pdir).get("ok"):
            continue
        if blender is None:
            if a.no_blender:
                gate.skip(p, "blender_build", "--no-blender: the scene is checked on the pod only", asked=True)
            else:
                gate.skip(p, "blender_build", "no Blender found (--blender, $WENART_BLENDER, the install candidates, "
                                              "PATH): the scene is not checked")
            continue
        if gate.build(p, pdir):
            gate.argus(p, pdir)
    meta = {"when": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "commit": commit, "projects": projects,
            "source": a.source, "blender": blender, "minutes": round((_now() - t0) / 60.0, 1)}
    md, js = gate.report(meta)
    word, rc = gate.result()
    print(f"local gate: {word} in {meta['minutes']} min ({md})")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
