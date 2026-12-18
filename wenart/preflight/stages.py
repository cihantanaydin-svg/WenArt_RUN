"""The stages of the CPU pre-flight (module ``wenart.preflight``): each one calls the orchestrator's or the stage
module's own function, so the pre-flight runs what the structure pod runs and nothing else.

``orchestrator(ctx)`` builds one ``wenart.run.scheduler.Orchestrator`` per project with the structure profile, the
outputs under ``<work>/outputs`` and no vision server; the reading, fit, style, assets, decor, refit and build stages are
its own ``stage_*`` / ``phase4`` methods (records, fingerprints, logs and commands as on the pod; a stage whose inputs
and code did not change is reused from ``<work>`` as on the pod). The layout and the AI decor questions need a vision
server: they are recorded as skipped (``structure profile``) and the decor falls back to its rules.
"""
from __future__ import annotations

import copy
import dataclasses
import json
import os
from pathlib import Path
from typing import Optional

from wenart.preflight import Context, Stage, StageResult, tail_of

DEFAULT_BLENDER = "/home/user/tools/blender/blender"
PREVIEW_MAX_LEVELS = 6       # a building of more levels builds without its own previews (5 min a level on a CPU)
PREVIEW_SAMPLES = 4          # the build's top-down previews: the smoke profile's 4 samples (S.SMOKE_PREVIEW_SAMPLES)
TOPDOWN_RES = 1000
TOPDOWN_SAMPLES = 2          # Cycles on the CPU (Blender's Workbench needs an OpenGL context: none here)
SEVERE = ("critical",)


# ------------------------------------------------------------------------------------------------ the orchestrator
def blender_path(ctx: Context) -> Optional[str]:
    """``--blender``, else ``$WENART_BLENDER``, else ``DEFAULT_BLENDER`` (None when none is an executable file)."""
    for cand in (ctx.blender, os.environ.get("WENART_BLENDER"), DEFAULT_BLENDER):
        if cand and Path(cand).is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def orchestrator(ctx: Context, runner=None):
    """The project's orchestrator (made once per context): structure profile, ``<work>/outputs``, no servers.
    ``runner`` (round P2, ``wenart.replay``): the orchestrator's command runner, default its subprocess runner; the
    replay passes one that runs the stage commands in this process."""
    if "orch" not in ctx.data:
        from wenart.run import scheduler as SC

        work = Path(ctx.work)
        opts = SC.RunOptions(projects=[ctx.project], results=work / "results", outputs=work / "outputs",
                             profile="structure", job_dir=work / "job", assets=work / "assets",
                             logs_dir=work / "logs", job_id="preflight")
        extra = {} if runner is None else {"runner": runner}
        orch = SC.Orchestrator(opts, out=lambda line: ctx.data.setdefault("log", []).append(line), **extra)
        orch.setup()
        ctx.data["orch"] = orch
        ctx.data["pr"] = orch.runs[0]
    return ctx.data["orch"], ctx.data["pr"]


def read_json(path) -> Optional[dict]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def failure_of(ctx: Context, orch, pr, stages: tuple, tolerated: tuple = ()) -> Optional[StageResult]:
    """The ``StageResult`` of the first stage of ``stages`` that ended failed, incomplete or needs_review in this run
    (None when none did; a stage in ``tolerated`` is a finding the run goes on after): its note and the tail of its
    log."""
    from wenart.run import state as ST

    for name in stages:
        rec = pr.records.get(name)
        if rec is None or rec.status not in ST.TERMINAL or name in tolerated:
            continue
        tail = tail_of(ST.log_path(pr.out, name))
        note = f"{name}: {rec.status}" + (f" ({rec.note})" if rec.note else "")
        return StageResult("stop_review" if rec.status == "needs_review" else "failed", note, log_tail=tail)
    return None


def counts_of_building(building: Optional[dict]) -> dict:
    b = building or {}
    return {"levels": len(b.get("levels") or []), "walls": len(b.get("walls") or []),
            "rooms": len(b.get("rooms") or []), "openings": len(b.get("openings") or [])}


# ---------------------------------------------------------------------------------------------------------- stages
READING_STAGES = ("sheets", "pipeline", "pipeline_final")
CPU_STAGES = ("style", "fit", "assets", "decor", "refit")


def reading(ctx: Context) -> StageResult:
    """The reading as the pod runs it: the sheet analysis, the pipeline and, when it wrote recognition questions, the
    committed answers and ``pipeline_final`` (no AI: the unanswered pieces stay unknown, as on a pod without a server).

    A sheet analysis that says ``needs review`` stops the pod's project; here it is a finding and the run goes on, so
    that what lies behind it (the build, the views) is seen in the same pre-flight (verdict ``fix before a pod run``).
    The run stops when the pipeline's own building needs review (the build refuses such a building) or a stage fails."""
    from wenart.run import stages as S

    orch, pr = orchestrator(ctx)
    reviews: list = []
    tolerated: list = []

    def go_on() -> None:
        if pr.terminal == "needs_review" and (read_json(pr.out / "building.json") or {}).get("status") != "needs_review":
            rec = next((r for r in pr.records.values() if r.status == "needs_review"), None)
            reviews.append(f"{rec.stage}: needs review ({rec.note})" if rec else "needs review")
            tolerated.extend([rec.stage] if rec else [])
            pr.terminal = None

    orch.stage_intake(pr)
    orch.stage_sheets(pr)
    go_on()
    if pr.active:
        orch.stage_pipeline(pr)
        go_on()
    if pr.active:
        if pr.pending:
            for key in orch.recognition_keys():          # the committed answers that complete a model's set
                if not orch.recognition_missing(pr, key):
                    orch.recognize_part(pr, key, None)
            if orch.status_of(pr, "recognize") is None:
                orch.finish(pr, "recognize", "warning", "no vision server in the pre-flight: the pieces without a "
                            "committed answer stay unknown, unverified", outputs=orch.recognition_outputs(pr))
            pr.asked = {(i["key"], i["input_sha256"]) for i in orch.recognition_items(pr, S.RECOGNITION_DIR)}
            orch.stage_pipeline_final(pr)
            go_on()
        else:
            orch.skip(pr, "recognize", "no questions")
            orch.skip(pr, "pipeline_final", "no questions")
    bad = failure_of(ctx, orch, pr, READING_STAGES, tuple(tolerated))
    if bad is not None:
        return bad
    b = read_json(pr.out / "building.json")
    counts = counts_of_building(b)
    ctx.data["reading_counts"] = counts
    note = f"{counts['levels']} level(s), {counts['walls']} wall(s), {counts['rooms']} room(s)"
    if reviews:
        return StageResult("review", note + "; " + "; ".join(reviews), counts=counts)
    return StageResult("ok", note, counts=counts)


def self_check(ctx: Context) -> StageResult:
    """``reading_check check --sheets``: the critical and major findings of the reading against its drawing."""
    from wenart import reading_check as RC

    out = Path(ctx.out)
    res = RC.check(out)
    RC.write(out, res)
    images: list = []
    note_sheets = ""
    if ctx.data.get("sheets", True):
        from wenart.reading_check import sheets as SH
        try:
            images = [str(p) for p in SH.draw(out, res) or []]
        except Exception as exc:  # noqa: BLE001 - the sheets are a view of the check, never its verdict
            note_sheets = f"; the comparison sheets failed: {type(exc).__name__}: {exc}"[:200]
    counts = res.get("counts") or {}
    crit, major = int(counts.get("critical", 0)), int(counts.get("major", 0))
    firsts = [f"{f.get('check')} {f.get('message')}"[:140] for f in res.get("findings") or []
              if f.get("severity") == "critical"][:3]
    note = f"verdict {res['verdict']}: {crit} critical, {major} major" + (": " + "; ".join(firsts) if firsts else "") \
        + note_sheets
    return StageResult("review" if crit else "ok", note, counts={"critical": crit, "major": major},
                       images=images)


PROBE_URL = "https://ambientcg.com/get?file=Concrete046_2K-JPG.zip"   # a texture download (its redirect host too; a pod reaches it)
PROBE_S = 8.0


def network_reachable(url: str = PROBE_URL, timeout: float = PROBE_S) -> bool:
    """True when ``url`` answers (any HTTP status) within ``timeout`` s; a refused tunnel, a DNS or a timeout error: False."""
    import urllib.error
    import urllib.request

    try:
        urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=timeout).close()
        return True
    except urllib.error.HTTPError as exc:
        return exc.code not in (403, 407)       # the agent proxy answers 403 for a host it does not allow
    except Exception:  # noqa: BLE001 - any other error: no route
        return False


def cpu_stages(ctx: Context) -> StageResult:
    """The pod's CPU stages after the reading: style, fit, assets, decor (the rules) and refit (``phase4``). On a
    machine whose network does not reach the texture host the downloads are not tried (``WENART_ASSETS_OFFLINE``,
    ``HF_HUB_OFFLINE``: they fail at once, as they fail after the tries, and the note says so): the build then uses what
    the work folder holds."""
    from wenart.assets import web

    orch, pr = orchestrator(ctx)
    if "online" not in ctx.data:
        ctx.data["online"] = network_reachable()
    offline_env = {} if ctx.data["online"] else {web.OFFLINE_ENV: "1", "HF_HUB_OFFLINE": "1"}
    keep = {k: os.environ.get(k) for k in offline_env}
    os.environ.update(offline_env)
    try:
        res = _cpu_stages(ctx, orch, pr)
    finally:
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    if offline_env and res.status in ("ok", "warning"):
        res = StageResult("warning", ("textures and library models not downloaded (no route to the asset hosts "
                                      "from here); " + res.note)[:300], counts=res.counts)
    return res


def _cpu_stages(ctx: Context, orch, pr) -> StageResult:
    orch.stage_style(pr, terms=False)
    if pr.active:
        orch.stage_fit(pr)
    if pr.active:
        orch.skip(pr, "layout", "structure profile")         # the layout needs the vision server (GPU-only)
        orch.skip(pr, "decor_ask", "structure profile")
        orch.phase4()
    bad = failure_of(ctx, orch, pr, CPU_STAGES)
    if bad is not None:
        return bad
    final = read_json(pr.out / "building_final.json")
    if final is None:
        return StageResult("failed", "refit wrote no building_final.json")
    warn = [f"{n}: {r.note}" for n, r in pr.records.items() if n in CPU_STAGES and r.status == "warning"]
    return StageResult("warning" if warn else "ok", "; ".join(warn)[:300] or "style, fit, assets, decor, refit ok")


def stair_walk(ctx: Context) -> StageResult:
    """``stair_access.fix_arrivals`` on a copy of ``building_final.json``: the walk check the build runs first. Counts
    the stairs that lead into both floors; a row the build's reader could not read (a ``fixed`` or ``open`` row with no
    reason) is named."""
    from wenart.blender import stair_access as SA

    b = read_json(ctx.out / "building_final.json")
    if b is None:
        return StageResult("failed", "no building_final.json")
    res = SA.fix_arrivals(copy.deepcopy(b))
    rows = res.get("stairs") or []
    by: dict = {}
    for r in rows:
        by[r.get("status")] = by.get(r.get("status"), 0) + 1
    reaching = by.get("ok", 0) + by.get("fixed", 0) + by.get("arrives_on_floor", 0)
    no_reason = [str(r.get("stair")) for r in rows
                 if r.get("status") in ("fixed", "open", "arrives_on_floor") and not r.get("reason")]
    counts = {"stairs": len(rows), "stairs_reaching": reaching, "stairs_open": by.get("open", 0)}
    if by.get("steps"):
        counts["stairs_steps"] = by["steps"]        # round S18: entrance flights, no stair to a floor above: never open
    note = f"{len(rows)} stair(s)" + (": " + ", ".join(f"{n} {k}" for k, n in sorted(by.items(), key=lambda kv: str(kv[0])))
                                      if rows else "")
    if no_reason:
        note += f"; row without a reason: {', '.join(no_reason)}"
    opens = [f"{r.get('stair')} ({str(r.get('reason') or r.get('found'))[:90]})" for r in rows
             if r.get("status") == "open"]
    if opens:
        note += "; open: " + "; ".join(opens[:3])
    return StageResult("review" if counts["stairs_open"] or no_reason else "ok", note, counts=counts)


def build(ctx: Context) -> StageResult:
    """The bare Blender build of the structure profile (``Orchestrator.stage_build``; ``WENART_BARE_BUILD=1``; the
    previews at the smoke profile's 4 samples on the CPU)."""
    exe = blender_path(ctx)
    if exe is None:
        return StageResult("failed", f"no Blender: give --blender or set WENART_BLENDER (default {DEFAULT_BLENDER})")
    orch, pr = orchestrator(ctx)
    keep = {k: os.environ.get(k) for k in ("WENART_BLENDER", "WENART_BARE_BUILD", "WENART_PREVIEW_CPU",
                                           "WENART_BUILD_NO_PREVIEW")}
    levels = len((read_json(pr.out / "building_final.json") or {}).get("levels") or [])
    env = {"WENART_BLENDER": exe, "WENART_BARE_BUILD": "1", "WENART_PREVIEW_CPU": "1"}
    if levels > PREVIEW_MAX_LEVELS:
        env["WENART_BUILD_NO_PREVIEW"] = "1"
    os.environ.update(env)
    tools = orch.tools
    orch.tools = dataclasses.replace(tools, smoke=True)      # S.preview_samples: 4 samples (nothing else reads it here)
    try:
        orch.stage_build(pr)
    finally:
        orch.tools = tools
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    scene = pr.out / "scene"
    bad = failure_of(ctx, orch, pr, ("build",))
    if bad is not None:
        bad.log_tail = tail_of(scene / "build.log") or bad.log_tail
        cause = [ln.strip() for ln in bad.log_tail.splitlines() if ln.strip() and not ln.startswith("---")
                 and "BUILD_EXIT" not in ln]
        if cause:
            bad.note = f"{bad.note}: {cause[-1]}"[:300]
        return bad
    man = read_json(scene / "scene_manifest.json") or {}
    if not (scene / "scene.blend").is_file():
        return StageResult("failed", "the build wrote no scene.blend", log_tail=tail_of(scene / "build.log"))
    warns = man.get("warnings") or []
    return StageResult("ok", f"scene.blend, {len(man.get('objects') or [])} object(s), {len(warns)} warning(s) "
                             f"(scene_manifest.json)" + ("; the build's own previews left out (more than "
                                                         f"{PREVIEW_MAX_LEVELS} levels)" if "WENART_BUILD_NO_PREVIEW" in env else ""))


def topdown(ctx: Context) -> StageResult:
    """The top-down view of every level (``wenart/blender/topdown.py``, the pod's export: the same cut, frame and
    covers QA, drawn by Cycles on the CPU at 2 samples) and its labels (``wenart.report.topdown_labels``, as ``scripts/jobs/full.sh``)."""
    import subprocess
    import sys

    from wenart.blender import cli as BC

    exe = blender_path(ctx)
    if exe is None:
        return StageResult("failed", "no Blender")
    out = Path(ctx.out)
    scene = out / "scene" / "scene.blend"
    if not scene.is_file():
        return StageResult("failed", "no scene.blend to take views of")
    os.environ["WENART_BLENDER"] = exe
    dest = out / "topdown"
    for old in list(dest.glob("top_*")) if dest.is_dir() else []:
        old.unlink()
    BC.run_blender(BC.HERE / "topdown.py", ["--out", str(dest), "--device", "CPU", "--samples", str(TOPDOWN_SAMPLES),
                                           "--res", str(TOPDOWN_RES)],
                   blend=str(scene), log_path=out / "topdown.log", timeout=3600)
    built = out / "scene" / "building_built.json"
    building = built if built.is_file() else out / "building_final.json"
    arch = out / "scene" / "architect.json"
    renders = out / "renders"
    cmd = [sys.executable, "-m", "wenart.report.topdown_labels", str(building), str(dest), "--out", str(renders)]
    if arch.is_file():
        cmd += ["--architect", str(arch)]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(BC.REPO_ROOT), timeout=1800,
                          env={**os.environ, "PYTHONPATH": str(BC.REPO_ROOT)})
    if proc.returncode != 0:
        return StageResult("failed", f"topdown_labels exit {proc.returncode}",
                           log_tail="\n".join((proc.stdout + proc.stderr).splitlines()[-40:]))
    plans = sorted(renders.glob("top_*_plan.jpg"))
    # the levels the scene holds (a variant level of the reading, e.g. an alternative of a storey, is not in the base
    # build and has no view)
    built = (read_json(out / "scene" / "scene_manifest.json") or {}).get("levels")
    levels = len(built) if isinstance(built, list) else ctx.data.get("reading_counts", {}).get("levels")
    qa = [f.name for f in dest.glob("top_*.frame.json") if (read_json(f) or {}).get("qa", "ok") != "ok"]
    note = f"{len(plans)} top-down view(s)" + (f" of {levels} built level(s)" if levels is not None else "")
    if qa:
        note += f"; QA failed on {', '.join(qa)}"
    short = levels is not None and len(plans) < levels
    if short:
        note += ": fewer views than levels"
    return StageResult("review" if qa or short else "ok", note, counts={"topdowns": len(plans)},
                       images=[str(p) for p in plans])


def structural(ctx: Context) -> StageResult:
    """The structural checks on the built scene that need no GPU: RC17 on the built building, and what the build wrote
    of its own checks (warnings, the architect's findings, the scene checks S1-S6)."""
    from wenart.reading_check import structure as RS

    out = Path(ctx.out)
    scene = out / "scene"
    built = read_json(scene / "building_built.json") or read_json(out / "building_final.json")
    if built is None:
        return StageResult("failed", "no built building")
    finds = RS.findings(built)
    sev: dict = {}
    for f in finds:
        sev[f["severity"]] = sev.get(f["severity"], 0) + 1
    man = read_json(scene / "scene_manifest.json") or {}
    arch = read_json(scene / "architect.json") or {}
    checks = read_json(scene / "checks" / "scene.json") or {}
    viol = len((checks.get("violations") or [])) if isinstance(checks, dict) else 0
    parts = [f"RC17 on the built building: " + (", ".join(f"{n} {k}" for k, n in sorted(sev.items())) or "no finding"),
             f"{len(man.get('warnings') or [])} build warning(s)", f"{viol} scene-check violation(s)"]
    if arch:
        parts.append(f"architect.json: {len(arch.get('findings') or arch.get('items') or [])} item(s)")
    crit = [f"{f['rule']} {f.get('level_id')}: {f['message']}"[:140] for f in finds if f["severity"] in SEVERE]
    # round F1 (8 Dec 2026): the completeness of the built building: a room with no slab under it is a missing slab
    gaps, made = completeness(built)
    parts.append(f"{len(gaps)} room(s) with no slab under them, {made} completion(s) made")
    gap_text = [f"{g['room_id']} on {g['level_id']} ({g['off_m2']} m2 off the slab)" for g in gaps[:3]]
    note = "; ".join(parts) + (": " + "; ".join(crit[:3]) if crit else "") \
        + ("; no slab: " + ", ".join(gap_text) if gaps else "")
    return StageResult("review" if crit or gaps else "ok", note,
                       counts={"slabs_missing": len(gaps), "completions": made})


def completeness(built: dict) -> tuple:
    """``(slab gaps, completions made)`` of a built building (round F1): ``wenart.blender.complete.slabs.slab_gaps`` (the
    rooms whose floor lies outside every slab piece of their level; none for a building that is not whole) and the length
    of ``building["completions"]``."""
    from wenart.blender import build as BB
    from wenart.blender.complete import slabs as CS

    if not BB.is_whole_building(built):
        return [], len(built.get("completions") or [])
    return CS.slab_gaps(built), len(built.get("completions") or [])


STAGES = [
    Stage("reading", reading, "the AI answers to the recognition and sheet questions are not asked"),
    Stage("self_check", self_check),
    Stage("cpu_stages", cpu_stages, "layout and AI decor need the vision servers"),
    Stage("stair_walk", stair_walk),
    Stage("build", build),
    Stage("topdown", topdown, "Cycles on the CPU at 2 samples instead of the pod's GPU render"),
    Stage("structural", structural),
]
