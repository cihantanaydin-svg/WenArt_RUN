"""The full-run scheduler (docs/milestone6.md §2.3, docs/milestone7.md §9.1): all stages of all projects,
batched by GPU holder.

What: ``Orchestrator(options).run()`` runs the 11 phases over the projects of
one pod, each phase over all active projects in the given order, and stops a
project at its first terminal state (``needs_review``, ``failed``,
``incomplete``):

 1. CPU: intake, pipeline (exit 4 -> ``pending``: recognition questions
    written; the stored answers of both models are copied from
    ``results/recognition/<p>/`` when they complete the set), fit (not for a
    pending project: it fits after ``pipeline_final``); style (with the photo
    terms when the stored photo answers are complete); A/B prepare part 1
    for the control project whose control renders are missing.
 2. VLM GLM session, only when some project has style photos without a GLM
    answer or recognition questions without a GLM answer: recognize (glm),
    photos (glm).
 3. VLM Qwen session, only when some project needs Qwen recognition answers,
    a layout or Qwen photo answers: recognize (qwen); pipeline_final (the
    pipeline with ``--answers``, ``--no-ai`` when an answer is still
    missing) and fit for the pending projects; photos (qwen), photo combine +
    style again for projects that got new answers, layout.
 4. CPU: assets, decor, refit (``--style``); A/B prepare part 2 (M5 files
    from git) for the control project whose control renders are missing.
 5. Blender: build, render (``--alt-look None`` for the A/B projects),
    controls; the control project's A/B build, render, camera check, control
    views and control renders when they are missing (else the M6 ones on the
    volume are reused).
 6. Diffusion: gate calibrate (a complete calibration of the same renders,
    controls and gate code is reused) -> gate validate -> polish (when the
    decision allows it) -> detect (OWLv2 on the Cycles and polished images).
 7. CPU: expected, plan crops; A/B pairs (``realism2-pairs``; ``--ab-phase
    judge``: the render pod's complete ``ab/pairs_v2.json`` is reused).
 8. VLM Qwen session: check run (``--kinds cycles,polished,controls``),
    preference, style-photo test; realism v2 (every pair set).
 9. VLM GLM session: the same.
10. CPU (always): combine (reads ``detect/``) + calibrate,
    realism2-combine, realism2-summary, report for every project (also
    needs_review and incomplete ones).
11. One copy of the small result files (``wenart.run copy``), the GPU tests
    (full profile), then ``run_manifest.json``.

Rules: a heavy stage (build, render, controls, gate, polish, detect, a
server start, any VLM stage) starts only when ``now + estimate / GPU speed <
WENART_DEADLINE`` (``wenart.run.plan.GPU_SPEED`` of the pod's GPU, 1.0 when
not measured), else the project becomes ``incomplete``; subprocess timeouts
are ``max(60, deadline - now)`` in phases 1-9 and ``max(300, deadline + 600 -
now)`` in phases 10-11 (TERM, then KILL, status ``incomplete``); a server
session starts only when some project needs it; ``--force`` ignores the
fingerprints (and passes ``--force`` to render, polish and detect); a public
out_dir without ``run/`` (an earlier job that is not ``wenart.run``) is
moved to ``$WENART_OUTPUTS_ARCHIVE`` (default ``<repo>/../outputs-archive``)
before its project starts; ``--ab-phase judge`` without ``--ab-controls``
takes the one A/B project with ``ab/control_views.json``; a project's state
counts its project stages only (the A/B stages count in the exit code on
their own); a pending project without a ``pipeline_final`` of this run ends
``incomplete``.

The A/B (realism v2, M7 §8.2): ``--ab`` names the look_alt projects
(``renders/<cam>_preview.jpg`` = AgX - Punchy vs ``<cam>_alt_preview.jpg``
= look None, rendered in this run when the project is in ``--projects``,
else taken from the volume); ``--ab-controls`` the control project (in
``--ab`` or not) whose M6 control renders (``ab/renders``, ``ab/ctl_*``,
``ab/nuisance_ev``) give the control sets.

Why: one GPU holder at a time (each vLLM server takes 90 % of the VRAM;
Blender and the polish need the GPU), as few server starts as possible (at
most 4: 3 without style photos or questions, 2 without empty rooms, photos
or questions, 2 for ``--ab-phase judge``), and a pod that the deadline cuts
resumes from the volume with the same command.

Milestone 11 (docs/milestone11.md §2, §8, §11, §17.3; ``RunOptions.orchestrator``, the default of ``python -m
wenart.run pod``; ``--no-orchestrator`` and the smoke profile keep the M10 chain above unchanged): phases 1-4 as
above (with ``agent_apply`` before refit when ``orchestrator/overrides.json`` exists: a resumed run), then the
agent block (phase 12) on ONE server session of ``check.yaml models.agent`` (0.55 of the VRAM, so Blender renders
next to it): per project round 0 (build + ``agent_previews``: every view at 960x540, 32 samples, in
``agent/previews``), the rounds of ``wenart.agent.loop.AgentLoop`` (its re-runs: ``agent_apply`` -> refit from
``building_agent.json`` -> build -> previews of the changed views only; a refit that refuses a round's edits rolls
them back), then phases 5-8 inside the block (full renders, export, controls; the server sleeps for gate / polish /
detect below 80 GB; expected; the check with the agent model alone, one pass, D8; combine with
``CHECK_MODELS=agent``) and the final round for critical findings; then phases 10 and 11. The agent stages
(``agent_apply``, ``agent_previews``, ``agent``) never decide a project's state; a failed agent server leaves the
M10 result (the check then fails as in M10).

Fix round after P4b (17 Oct 2026; lead decision 9: the late recognition questions get a second short recognition
pass, about 5 min accepted). What: after ``pipeline_final`` ends ok or warning, a project whose final
``recognition/requests.json`` lists questions that ``<out>/recognition`` does not answer for both models (questions
the first pipeline did not ask: the pipeline writes them, warns and leaves their pieces for review) gets one late
pass (``late_pass``): (a) the stored and committed answers of each model whose set they complete (no server); (b) in
an orchestrated run the open Qwen session of phase 3 asks Qwen's missing ones, and after it ``late_sessions`` starts
one session per model still missing (GLM) when the deadline allows; (c) once every answer is in, pipeline_final and
fit run again (``LATE_NOTE`` in the record) before the layout. The pass is gated on ``<out>/recognition`` being
incomplete, not on ``recognition_missing`` (which counts the committed seeds as answered). Questions left without
both answers (no session, the deadline, a server error; the M10 chain lays out in its Qwen session and asks there
only when Qwen is the one model missing) are a ``warning``
on recognize (``LATE_LEFT_NOTE``), never ``incomplete``: the project keeps its final building. Why: P4a (real02) and
P4b (real03) each ended with 6 late questions that were never asked. On real03 all six had current answers of both
models in the committed seeds, so step (a) alone completes them with no server start (about 105 s of pipeline_final
and fit); on real02 a GLM start is needed. ``wenart.run.prep`` (the M7-M10 prep pod) is not changed: the M13 runs
use this scheduler.

Pass before P5 (17 Oct 2026; review of the fix round after P4b). What: (1) a question is late only when it was not
in the round's ``requests.json`` before the first pipeline_final of the run (``ProjectRun.asked``, recorded by
``finalize``; the pipeline's own rule, ``pipeline._asked_before``): a first-round question that a failed server
(phase 2 or 3) or a recognition exit 2 left without its answers opens no late pass; (2) a recognition server that
failed in this run (``_server_errors``) is not started again by ``late_sessions`` (the pass ends with
``LATE_FAILED_NOTE``); (3) phase 3 never takes its no-server branch while a late pass is open (an orchestrated run's
late session and the agent's layout session follow), and the M10 chain ends a late pass its Qwen session cannot
complete before it counts the layout rooms (``M10_LATE_NOTE``), so its layout runs in its Qwen session and no late
GLM session starts. Why: with the late keys answered for Qwen only and no other Qwen need, the late GLM session ran
inside the no-server branch, pipeline_final and fit ran again, and the layout then failed without a server (both
chains, project failed, exit 1); after a phase-2 GLM failure the pass opened on every first-round question and
started the failed GLM server again (up to 25 min more on a GLM timeout).

Fix round after P6a (22-23 Oct 2026; pod P6a, real04; the agent track's ask). What: the agent stage's note is the
loop's wording (``wenart.agent.loop.stage_note``) and the final round for critical findings rewrites it with the
numbers after that round (``final_round``'s ``stage_note``; ``agent_note_after_final``: the record's status, steps
and seconds are kept), also when the round accepted no edit (its critics measured the final renders). Why: P6a's
stage table said "3 round(s) ... net 32 ... stop: max rounds reached" while metrics.json and the report said net 34
after the fourth (final) round.

How: every subprocess goes through ONE injectable function
``runner(cmd, env, cwd, timeout, log_path) -> rc`` (cwd = repo root, output
into ``<out>/run/logs/<stage>.log``); the clock, the server sessions, the
GPU size and name and the A/B control-view choice are injectable too, so the
CPU tests drive the whole schedule with fakes. Nothing about a private
project reaches stdout except ``<alias> <stage> <status> <seconds>s``.
"""
from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
import traceback
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable, Optional

from wenart import intake as INTAKE
from wenart.run import servers as SV
from wenart.run import stages as S
from wenart.run import state as ST
from wenart.run.projects import (PRIVATE_OUTPUTS, PRIVATE_RESULTS, PRIVATE_ROOT, REPO_ROOT, ProjectError,
                                 ProjectRef, check_alias, check_name, private_project, project_folder,
                                 public_project, upload_dir)

TIMEOUT_RC = 124                    # the runner's return code for a subprocess it stopped at its timeout
NO_DEADLINE_TIMEOUT_S = 4 * 3600.0  # bound for a subprocess when no deadline is set (session runs)
LOG_MARK = "[wenart.run]"
SELFTEST_ALIAS = "selftest-02"
# The private self-test's source: a needs_review test project (two untitled plan pages, M7 §9.1); synthetic-02 is
# a normal raster project since M7.
SELFTEST_SOURCE = "review-01"
AB_PHASES = ("all", "render", "judge")
PROFILES = ("full", "smoke", "structure")   # structure: 2 Nov 2026 (3 Nov: was missing here, the pod refused it)
PHASE_NAMES = {
    1: "cpu: intake, pipeline, fit, style",
    2: "vlm glm: recognition, style photos",
    3: "vlm qwen: recognition, pipeline_final, fit, style photos, layout, decor questions",
    4: "cpu: assets, decor, refit, A/B prepare",
    5: "blender: build, render, 3D export, controls, A/B control renders",
    6: "diffusion: gate, polish, detect",
    7: "cpu: expected, plan crops, A/B pairs",
    8: "vlm qwen: check, realism",
    9: "vlm glm: check, realism",
    10: "cpu: combine, realism summary, report",
    11: "gpu tests, run manifest",
    12: "agent (M11): previews, critic and planner rounds; inside: phases 5-8 with the agent model's one-pass check",
}
AGENT_PHASE = 12
# Fix round after P4b (lead decision 9 of 17 Oct 2026, module docstring): the late question pass.
LATE_NOTE = "late questions ({n}) answered in a second short recognition pass: pipeline_final ran again"
LATE_LEFT_NOTE = ("{n} late recognition question(s) left unanswered ({why}): their pieces stay unknown and are listed "
                  "for review")
# Pass before P5 (17 Oct 2026, module docstring): why a late pass ends in the M10 chain before its Qwen session, and
# why a model whose server failed in this run is not started again for the late questions.
M10_LATE_NOTE = "the M10 chain asks no late GLM session"
LATE_FAILED_NOTE = "server {key}: {reason} earlier in this run, not started again"
OVERRIDES_REL = f"{S.AGENT_DIR}/overrides.json"
AGENT_SLEEP_ENV = "WENART_AGENT_SLEEP"         # on | off | auto (default: sleep only below 80 GB of VRAM)
# The control renders of the control project (M6 §6.2): ab/renders plus one render folder per control set.
CONTROL_RENDER_MANIFESTS = ("ab/renders/render_manifest.json",) + tuple(
    f"ab/{name}/renders/render_manifest.json" for name in S.CONTROL_RENDERS)
# Notes that may be recorded for a private project (its records reach the session, §2.1): the intake's
# fixed needs_review reasons, which never name a file of the upload (wenart/intake.py).
PRIVATE_NOTES = (INTAKE.NOT_UPLOADED, INTAKE.COLLISION, INTAKE.ROOT_SYMLINK, INTAKE.NO_DOCUMENT,
                 INTAKE.OVER_FILE_CAP, INTAKE.OVER_PROJECT_CAP, INTAKE.UNREADABLE, INTAKE.BAD_NAME)
GPU_TEST_GROUPS = (
    # (group, interpreter attribute, [(test file, list variables that must not all be empty)])
    ("full", "py", [("tests/gpu/test_full_run.py", ("RUN_TEST_PROJECTS", "NEEDS_REVIEW_TEST_PROJECTS",
                                                    "SELFTEST_TEST_ALIAS")),
                    ("tests/gpu/test_render.py", ("RENDER_TEST_PROJECTS",)),
                    # fix round after P4a (17 Oct 2026): one camera per name, the --cameras-from records kept or
                    # dropped with a reason, agent cameras that tell their view from their pose
                    ("tests/gpu/test_camera_replay.py", ("RENDER_TEST_PROJECTS",)),
                    ("tests/gpu/test_look_m6.py", ("RENDER_TEST_PROJECTS",)),
                    ("tests/gpu/test_furnish.py", ("FURNISH_TEST_PROJECTS",)),
                    ("tests/gpu/test_check.py", ("CHECK_TEST_PROJECTS",)),
                    ("tests/gpu/test_realism.py", ("AB_TEST_PROJECTS",)),
                    ("tests/gpu/test_m9.py", ("RENDER_TEST_PROJECTS",)),            # Milestone 9: AI decor, 3D files
                    # 26 Oct 2026: the lawn's own colour through a pane, the horizon context built in Blender
                    ("tests/gpu/test_site_window_views.py", ("RENDER_TEST_PROJECTS",))]),
    ("polish", "polish_py", [("tests/gpu/test_polish.py", ("POLISH_TEST_PROJECTS", "GATE_TEST_PROJECTS")),
                             ("tests/gpu/test_polish_backend.py", ("POLISH_TEST_PROJECTS", "GATE_TEST_PROJECTS")),
                             ("tests/gpu/test_detect.py", ("DETECT_TEST_PROJECTS",))]),
)
# The prep pod's detector calibration as the integrator commits it (M7 §9.2); tests/gpu/test_detect.py reads it.
DETECT_CALIBRATION = Path("results") / "detect" / "detector_calibration.json"
TEST_LISTS = ("RUN_TEST_PROJECTS", "NEEDS_REVIEW_TEST_PROJECTS", "RENDER_TEST_PROJECTS", "FURNISH_TEST_PROJECTS",
              "CHECK_TEST_PROJECTS", "POLISH_TEST_PROJECTS", "GATE_TEST_PROJECTS", "DETECT_TEST_PROJECTS",
              "AB_TEST_PROJECTS", "AB_CONTROL_PROJECT", "SELFTEST_TEST_ALIAS")


class RunError(RuntimeError):
    """A run that cannot start (bad options)."""


# --------------------------------------------------------------------------
# The one subprocess runner
# --------------------------------------------------------------------------

def _stop_group(proc: subprocess.Popen, wait_s: float = 30.0) -> None:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                proc.send_signal(sig)
            except (ProcessLookupError, OSError):
                pass
        try:
            proc.wait(timeout=wait_s)
            return
        except subprocess.TimeoutExpired:
            continue


def group_members(pgid: int, proc_root: str = "/proc") -> list[tuple[int, str]]:
    """``[(pid, name)]`` of the live processes of process group ``pgid`` (Linux ``/proc/<pid>/stat``; empty where
    there is no ``/proc``)."""
    out = []
    root = Path(proc_root)
    if not root.is_dir():
        return out
    for d in root.iterdir():
        if not d.name.isdigit():
            continue
        try:
            stat = (d / "stat").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        head, _, tail = stat.rpartition(")")
        fields = tail.split()
        if len(fields) < 3 or fields[0] == "Z":
            continue                                  # a zombie holds nothing
        try:
            if int(fields[2]) == pgid:
                out.append((int(d.name), head.partition("(")[2]))
        except ValueError:
            continue
    return sorted(out)


def gpu_apps(timeout_s: float = 5.0) -> Optional[str]:
    """The processes on the GPU (``nvidia-smi --query-compute-apps``: ``pid name MiB; ...``), None without nvidia-smi
    (28 Oct 2026: the stage log names them, the slowing builds' first suspect)."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        got = subprocess.run([exe, "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=timeout_s)
    except (OSError, subprocess.SubprocessError):
        return None
    rows = [" ".join(x.strip() for x in ln.split(",")) for ln in got.stdout.splitlines() if ln.strip()]
    return "; ".join(rows) if rows else "none"


def stop_leftovers(pgid: int, wait_s: float = 10.0, proc_root: str = "/proc") -> list[tuple[int, str]]:
    """28 Oct 2026 (real06 run 154514 and real04 run 183611: every build took about 230 s / 420 s longer than the one
    before, and the previews, the replay and the refit slowed the same way): the processes a stage left running in its
    own process group after its main process ended are stopped (TERM, then KILL after ``wait_s``); the list of what
    was left, for the stage log."""
    left = group_members(pgid, proc_root)
    if not left:
        return []
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pgid, sig)
        except (ProcessLookupError, PermissionError, OSError):
            break
        end = time.time() + wait_s
        while time.time() < end and group_members(pgid, proc_root):
            time.sleep(0.2)
        if not group_members(pgid, proc_root):
            break
    return left


def subprocess_runner(cmd: list, env: dict, cwd, timeout: Optional[float], log_path) -> int:
    """Run ``cmd`` (cwd ``cwd``, env ``env``) with stdout+stderr appended to ``log_path``; its exit code,
    ``TIMEOUT_RC`` when it was stopped at ``timeout`` seconds (TERM to its process group, then KILL)."""
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "ab") as log:
        log.write(f"{LOG_MARK} {ST.utc_now()} $ {shlex.join(str(c) for c in cmd)}\n".encode("utf-8"))
        log.flush()
        try:
            proc = subprocess.Popen([str(c) for c in cmd], stdout=log, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, cwd=str(cwd), env=env, start_new_session=True)
        except OSError as exc:
            log.write(f"{LOG_MARK} cannot start: {exc}\n".encode("utf-8"))
            return 127
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _stop_group(proc)
            rc = TIMEOUT_RC
            log.write(f"{LOG_MARK} timeout after {timeout:.0f} s: stopped (TERM, then KILL)\n".encode("utf-8"))
        left = stop_leftovers(proc.pid)
        if left:
            names = ", ".join(f"{name} ({pid})" for pid, name in left[:12]) + (" ..." if len(left) > 12 else "")
            log.write(f"{LOG_MARK} {len(left)} process(es) of the stage were still running after it ended, stopped: "
                      f"{names}\n".encode("utf-8"))
        try:
            load = " ".join(f"{v:.1f}" for v in os.getloadavg())
        except OSError:
            load = "?"
        gpu = gpu_apps()
        tail = f"load average {load}" + (f"; on the GPU: {gpu}" if gpu is not None else "")
        log.write(f"{LOG_MARK} {ST.utc_now()} rc {rc} ({tail})\n".encode("utf-8"))
    return rc


def split_names(text) -> list[str]:
    """``"a b"``, ``"a,b"`` or a list -> ``["a", "b"]`` (order kept, duplicates dropped)."""
    if text is None:
        return []
    items = text if isinstance(text, (list, tuple)) else str(text).replace(",", " ").split()
    out: list[str] = []
    for item in items:
        for part in str(item).replace(",", " ").split():
            if part and part not in out:
                out.append(part)
    return out


def read_json(path) -> Optional[dict]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, (dict, list)) else None


def last_line(path) -> Optional[str]:
    try:
        lines = [ln.strip() for ln in Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
                 if ln.strip() and not ln.startswith(LOG_MARK)]
    except OSError:
        return None
    return lines[-1][:300] if lines else None


def download_failures(path) -> int:
    """Furniture pieces of a fitted building JSON whose model download failed (``asset.fallback_reason``
    ``download of <id> failed (...); parametric fallback``, ``wenart.furniture.fit.download_fitted``)."""
    data = read_json(path)
    if not isinstance(data, dict):
        return 0
    n = 0
    for piece in data.get("furniture") or []:
        asset = piece.get("asset") if isinstance(piece, dict) else None
        reason = asset.get("fallback_reason") if isinstance(asset, dict) else None
        if isinstance(reason, str) and reason.startswith(S.DOWNLOAD_FALLBACK_PREFIX):
            n += 1
    return n


def render_digest(path) -> Optional[str]:
    """sha256 of a render manifest's identity: sorted ``(camera, scene_sha256, render_key)`` of its entries and its
    ``not_rendered`` list (None when missing). The manifest's ``deadline``, ``skipped`` and ``warnings`` change on
    every run that reuses the renders."""
    data = read_json(path)
    if not isinstance(data, dict):
        return None
    entries = sorted([str(e.get(k) or "") for k in ("camera", "scene_sha256", "render_key")]
                     for e in data.get("renders") or [] if isinstance(e, dict))
    payload = [entries, sorted(str(c) for c in data.get("not_rendered") or [])]
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode("utf-8")).hexdigest()


def env_deadline() -> Optional[float]:
    text = os.environ.get("WENART_DEADLINE", "").strip()
    try:
        return float(text) if text else None
    except ValueError:
        return None


def tree_digest(folder) -> Optional[dict]:
    """``{relative path: sha256}`` of every file below ``folder`` (a symlink counts as ``"symlink"``, an empty folder
    as ``"dir"``); None when ``folder`` is not a folder. Two trees with the same digest hold the same files."""
    root = Path(folder)
    if root.is_symlink() or not root.is_dir():
        return None
    out: dict = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            out[rel] = "symlink"
        elif path.is_file():
            out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
        elif path.is_dir() and not any(path.iterdir()):
            out[rel] = "dir"
    return out


# --------------------------------------------------------------------------
# Options and per-project state
# --------------------------------------------------------------------------

def exterior_cameras(scene_manifest) -> list:
    """The names of a scene's exterior cameras (``kind`` exterior), in the manifest's order (pure; 2 Nov 2026, the
    structure profile)."""
    cams = scene_manifest.get("cameras") if isinstance(scene_manifest, dict) else None
    return [str(c["name"]) for c in cams or [] if isinstance(c, dict) and c.get("name")
            and c.get("kind") == "exterior"]


@dataclass
class RunOptions:
    projects: list = field(default_factory=list)          # public projects (full run)
    private: list = field(default_factory=list)           # private aliases (full run)
    private_selftest: bool = False                        # + selftest-02 (a private copy of review-01)
    ab: list = field(default_factory=list)                # realism A/B (look_alt) projects (M7 §8.2)
    ab_controls: Optional[str] = None                     # the control project (its M6 ab/ control renders)
    ab_phase: str = "all"                                 # all | render | judge
    results: Optional[Path] = None                        # $RESULTS
    profile: str = "full"                                 # full | smoke | structure (2 Nov 2026)
    force: frozenset = frozenset()
    vlm_url: Optional[str] = None
    repo_root: Path = REPO_ROOT
    outputs: Optional[Path] = None                        # public outputs root (default <repo>/outputs)
    private_root: Path = PRIVATE_ROOT
    private_outputs: Path = PRIVATE_OUTPUTS
    private_results: Path = PRIVATE_RESULTS
    job_dir: Optional[Path] = None                        # $WENART_JOB_DIR (default: the results' parent)
    assets: Path = Path("/workspace/assets")
    render_samples: int = 128
    deadline: Optional[float] = None
    check_models: tuple = ("qwen", "glm")
    py: str = sys.executable
    polish_py: str = "/opt/wenart/venv-polish/bin/python"
    logs_dir: Path = Path("/workspace/logs")
    job_id: str = "run"
    tests: bool = True                                    # phase 11 GPU tests (never in the smoke profile)
    # Milestone 11 (docs/milestone11.md §2, §8): the AI orchestrator. ``python -m wenart.run pod`` sets it (the
    # default; ``--no-orchestrator`` = the M10 chain); the dataclass default keeps the M10 chain for the callers
    # that build RunOptions themselves (plan, prep, the CPU tests of M6-M10).
    orchestrator: bool = False
    agent_key: str = S.AGENT_KEY                          # check.yaml models key of the agent (agent | agent_fast)
    # Milestone 13 (K4, docs/milestone13.md §3.0; the user's rule of 12 Oct 2026): 3 rounds (was 4 since 11 Oct;
    # the real04 pod ran 6 with most edits removing no finding). Passed to AgentLoop as max_rounds, so
    # wenart.agent.loop.MAX_ROUNDS = 3 and this default must agree.
    agent_rounds: int = 3
    # Milestone 13 (K8, K5): the camera replay and the white balance of the final renders as pod flags
    # (``--cameras-from PATH`` with ``{name}`` = the project, ``--cameras-extra``, ``--white-balance project|kelvin:K``);
    # None / False leave the environment path (WENART_CAMERAS_FROM / WENART_CAMERAS_EXTRA read by build.py) and the
    # brief's render.white_balance_k (stages.white_balance_of) in charge.
    cameras_from: Optional[str] = None
    cameras_extra: bool = False
    white_balance: Optional[str] = None

    @property
    def smoke(self) -> bool:
        return self.profile == "smoke"

    @property
    def structure(self) -> bool:
        """2 Nov 2026 (user: "there are big problems in the structure of the building, would it be possible that I
        will give feedback for the corrections and we only run the top down views and outside views? With a very
        short pod run?"): the structure profile: the reading, fit, layout and decor stages as usual, the build (its
        top-down plan of every floor, the architect's safe defaults), the exterior views only; no agent, no interior
        view, no export, no control set, no check, no GPU test."""
        return self.profile == "structure"


@dataclass
class ProjectRun:
    ref: ProjectRef
    full: bool = True                   # in --projects / --private (the whole run)
    ab: bool = False                    # an A/B project of this run: in --ab, or the control project
    look_alt: bool = False              # in --ab: its main renders give look_alt pairs (M7 §8.2)
    controls_needed: bool = False       # the control project whose control renders are missing: render them
    pending: bool = False               # the pipeline wrote recognition questions (exit 4, M7 §1.4)
    finalized: bool = False             # pipeline_final ran (or was reused) in this run
    records: dict = field(default_factory=dict)       # stage -> StageRecord of this run
    previous: dict = field(default_factory=dict)      # stage -> StageRecord found on the volume
    parts: dict = field(default_factory=dict)         # stage -> list of steps of this run (multi-part stages)
    terminal: Optional[str] = None
    ab_dropped: Optional[str] = None
    photos: list = field(default_factory=list)
    photos_asked: set = field(default_factory=set)    # model keys asked in this run (--force photos)
    new_photo_answers: bool = False
    terms_applied: bool = False
    layout_rooms: int = 0
    decor_rooms: Optional[int] = None    # Milestone 9: rooms the AI decor asks about (None: not counted yet)
    gate_decision: Optional[str] = None
    views: int = 0
    polish_ran: bool = False
    archived: Optional[str] = None      # where the out_dir of an earlier, non-wenart.run job was moved (§2.3)
    archive_note: Optional[str] = None  # that move, for the note of the project's first stage record of this run
    # Milestone 10 (§1.6b row 9): an alternative of ``base`` (its ref's out_dir is outputs/<p>/variants/<id>);
    # label: ``<p>/<id>`` (a private alias: ``<a>/variant-<n>``, no title text in the job log).
    variant: str = S.BASE_VARIANT
    base: Optional[ProjectRun] = None
    label: Optional[str] = None
    no_views: bool = False              # an alternative whose scene has no camera: build and export only
    agent_loop: object = None           # Milestone 11: the project's wenart.agent.loop.AgentLoop (orchestrated runs)
    # Milestone 12 (B6): round 0 measured on this pod: {"build_s", "previews_s", "views"} (the final-stage estimate)
    round0: dict = field(default_factory=dict)
    agent_model: object = None          # the agent model client of the loop (its critic calls give the call seconds)
    # Fix round after P4b (lead decision 9 of 17 Oct 2026): the late question pass of this project ("" not started,
    # "open" its questions wait for a model, "done") and how many late questions it found.
    late: str = ""
    late_keys: int = 0
    # Pass before P5 (module docstring): the (key, input_sha256) pairs of recognition/requests.json before the first
    # pipeline_final of this run (``finalize``): the questions that round asked; the late pass counts only the others.
    asked: Optional[set] = None

    @property
    def name(self) -> str:
        return self.label or self.ref.name

    @property
    def out(self) -> Path:
        return self.ref.out_dir

    @property
    def active(self) -> bool:
        return self.full and self.terminal is None and not self.no_views

    @property
    def ab_active(self) -> bool:
        return self.ab and self.ab_dropped is None


def argus_cycle_fits(loop, budget_s: float) -> bool:
    """27 Oct 2026: whether a big-loop cycle's final round still fits after Argus's cycle look of ``budget_s``: the
    loop's own deadline test (``AgentLoop.time_ok`` with ``FINAL_ROUND_SHARE``) moved ``budget_s`` later. No loop or no
    deadline: True."""
    if loop is None or getattr(loop, "deadline", None) is None:
        return True
    from wenart.agent.loop import FINAL_ROUND_SHARE
    try:
        need = float(loop.clock()) + float(budget_s) + FINAL_ROUND_SHARE * float(loop.estimate())
        return need <= float(loop.deadline) - float(loop.margin_s)
    except Exception:  # noqa: BLE001 - no estimate: let the look run (its own budget bounds it)
        return True


# --------------------------------------------------------------------------
# The orchestrator
# --------------------------------------------------------------------------

class Orchestrator:
    def __init__(self, opts: RunOptions, *, runner: Callable = subprocess_runner,
                 clock: Callable[[], float] = time.time, server_factory: Optional[Callable] = None,
                 out: Optional[Callable[[str], None]] = None, control_views: Optional[Callable] = None,
                 gpu_mem: Optional[Callable[[], int]] = None, check_models: Optional[dict] = None,
                 gpu_name: Optional[Callable[[], Optional[str]]] = None,
                 agent_model_factory: Optional[Callable] = None, server_control: Optional[Callable] = None,
                 agent_loop_kwargs: Optional[dict] = None):
        self.opts = opts
        # Milestone 11: the agent model client per project (url, project run) -> model, the sleep/wake call of the
        # agent server (url, "sleep" | "wake") -> bool and extra AgentLoop arguments (the CPU tests inject fakes).
        self.agent_model_factory = agent_model_factory
        self.server_control = server_control or SV.server_control
        self.agent_loop_kwargs = dict(agent_loop_kwargs or {})
        self.runner = runner
        self.clock = clock
        self.server_factory = server_factory
        self.out = out or (lambda line: print(line, flush=True))
        self._control_views = control_views
        self._gpu_mem = gpu_mem
        self._gpu_name = gpu_name
        self.repo_root = Path(opts.repo_root)
        self.outputs_root = Path(opts.outputs) if opts.outputs else self.repo_root / "outputs"
        self.results = Path(opts.results) if opts.results else None
        self.job_dir = Path(opts.job_dir) if opts.job_dir else (self.results.parent if self.results else None)
        self.deadline = opts.deadline
        self.models = check_models if check_models is not None else SV.check_models()
        self.tools = S.Tools(py=opts.py, polish_py=opts.polish_py, assets=Path(opts.assets),
                             render_samples=int(opts.render_samples), smoke=opts.smoke,
                             check_models=self.models, private_root=Path(opts.private_root))
        self.commit = ST.git_commit(self.repo_root)
        self.started_utc = ST.utc_now()
        self.run_id = f"{opts.job_id}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
        self.runs: list[ProjectRun] = []          # full-run projects, public then private
        self.ab_runs: list[ProjectRun] = []       # A/B projects (some also in self.runs)
        self.phases: list[dict] = []
        self.servers: list[dict] = []
        self.tests: list[dict] = []
        self.job_records: dict = {}               # job-level stages (realism_summary)
        # The A/B project with the control sets: --ab-controls, or in --ab-phase judge the one A/B project
        # whose ab/control_views.json an earlier render pod wrote (setup).
        self.ab_controls: Optional[str] = opts.ab_controls
        self._code_cache: dict = {}
        self._seqs: dict = {}                     # model key -> sequences of its server
        self._gpu: Optional[dict] = None          # {"name", "memory_mib"} of the pod's GPU (queried once)
        self._speed: Optional[dict] = None        # {"name", "speed", "matched"} (wenart.run.plan.gpu_speed)
        self._libredwg: Optional[tuple] = None    # (LibreDWG VERSION string,) once looked up
        self.phase = 0
        self.exit_code: Optional[int] = None
        # Milestone 12: one agent server session from the layout (phase 3) to the final check (phase 12)
        self._agent_stack: Optional[ExitStack] = None
        self._agent_url: Optional[str] = None
        self._agent_error: Optional[SV.ServerError] = None   # the agent server did not start (not tried again)
        # Pass before P5: the recognition servers that failed in this run (model key -> error; ``late_sessions`` does
        # not start them again for the late questions)
        self._server_errors: dict = {}
        self._layout_fallback = False                        # then the layout ran on Qwen

    # ----- small helpers -------------------------------------------------

    @property
    def any_private(self) -> bool:
        return any(pr.ref.private for pr in self.runs)

    def now(self) -> float:
        return float(self.clock())

    def can_start(self, estimate_s: float) -> bool:
        """A heavy stage starts only when ``now + estimate / GPU speed < deadline`` (§2.3; the estimates were
        measured on the RTX PRO 4500, M7 §9.3)."""
        if self.deadline is None:
            return True
        return self.now() + float(estimate_s) / self.gpu_speed() < float(self.deadline)

    def gpu_speed(self) -> float:
        """``wenart.run.plan.GPU_SPEED`` of this pod's GPU (1.0 for an unknown or unmeasured GPU and with
        ``--vlm-url``, the smoke profile on the CPU)."""
        if self._speed is None:
            from wenart.run.plan import gpu_speed   # lazy: plan imports this module
            name = None if self.opts.vlm_url else self.gpu_info().get("name")
            self._speed = gpu_speed(name)
        return float(self._speed["speed"])

    def timeout(self, late: bool = False) -> float:
        if self.deadline is None:
            return NO_DEADLINE_TIMEOUT_S
        left = float(self.deadline) - self.now()
        return max(300.0, left + 600.0) if late else max(60.0, left)

    def code(self, stage: str) -> str:
        if stage not in self._code_cache:
            self._code_cache[stage] = ST.code_hash(S.STAGES[stage].code, self.repo_root)
        return self._code_cache[stage]

    def forced(self, stage: str) -> bool:
        return stage in self.opts.force

    def child_env(self, extra: Optional[dict] = None) -> dict:
        env = dict(os.environ)
        if self.deadline is not None:
            env["WENART_DEADLINE"] = str(int(self.deadline)) if float(self.deadline).is_integer() \
                else str(self.deadline)
        env.setdefault("CHECK_MODELS", " ".join(self.opts.check_models))
        if extra:
            env.update(extra)
        return env

    def exec(self, log: Path, cmd: list, env: Optional[dict] = None, late: bool = False) -> tuple[int, float]:
        t0 = self.now()
        rc = self.runner([str(c) for c in cmd], self.child_env(env), self.repo_root, self.timeout(late), log)
        return int(rc), max(0.0, self.now() - t0)

    def say(self, pr: ProjectRun, stage: str, status: str, seconds: float, note: Optional[str]) -> None:
        line = f"{pr.name} {stage} {status} {seconds:.1f}s"
        # 2 Nov 2026 (real10 run 20261102-122729-full: "build ok 2015.2s ... 2925.3s ... 3866.1s" read as builds
        # growing from 18 to 64 min; each build took 13-18 min, the line printed the stage's running total): a stage
        # run more than once also names its last step's own time
        steps = [s for s in (getattr(pr, "parts", None) or {}).get(stage) or [] if isinstance(s, dict)]
        if len(steps) > 1 and steps[-1].get("seconds") is not None and not pr.ref.private:   # a private line: 4 words
            line += f" in all (run {len(steps)}: {float(steps[-1]['seconds']):.1f}s)"
        if note and not pr.ref.private:
            line += f": {note}"
        self.out(line)

    def previous(self, pr: ProjectRun, stage: str) -> Optional[ST.StageRecord]:
        if stage not in pr.previous:
            pr.previous[stage] = ST.read_record(pr.out, stage)
        return pr.previous[stage]

    def run_step(self, pr: ProjectRun, stage: str, step: str, cmd: list, env: Optional[dict] = None,
                 late: bool = False) -> int:
        """One command of ``stage``; the step is kept for the stage record."""
        rc, seconds = self.exec(ST.log_path(pr.out, stage), cmd, env, late)
        pr.parts.setdefault(stage, []).append({"name": step, "rc": rc, "seconds": round(seconds, 2)})
        return rc

    def private_note(self, pr: ProjectRun, note: Optional[str]) -> Optional[str]:
        """A private project's record keeps no text taken from a log (its records reach the session, §2.1):
        ``exit N: <last log line>`` becomes ``exit N (details in the stage log on the volume)``. The other
        notes are the orchestrator's own words."""
        if note is None or not pr.ref.private:
            return note
        if note.startswith("exit ") and ": " in note:
            return note.split(": ", 1)[0] + " (details in the stage log on the volume)"
        return note

    def finish(self, pr: ProjectRun, stage: str, status: str, note: Optional[str] = None, *,
               fingerprint: Optional[str] = None, inputs: Optional[dict] = None,
               outputs: Optional[list] = None, merge: bool = False, written: Optional[dict] = None) -> ST.StageRecord:
        """Write the record of ``stage`` (all steps of this run so far); ``merge`` keeps the worse of the
        status already recorded in this run and ``status`` (stages that span two model sessions)."""
        steps = list(pr.parts.get(stage, []))
        prev = pr.records.get(stage)
        if merge and prev is not None:
            status = ST.worst([prev.status, status]) or status
            if prev.note and note and prev.note != note:
                note = f"{prev.note}; {note}"
            else:
                note = note or prev.note
        if pr.archive_note and status != "skipped":
            # The earlier outputs moved aside at the start (§2.3): said once, in the first record that is not a
            # skip (a skip's note is its reason).
            note = f"{note}; {pr.archive_note}" if note else pr.archive_note
            pr.archive_note = None
        rc = next((s["rc"] for s in steps if s["rc"] != 0), steps[-1]["rc"] if steps else None)
        first = prev.started_utc if prev is not None else ST.utc_now()
        rec = ST.StageRecord(project=pr.name, stage=stage, status=status, rc=rc,
                             seconds=sum(s["seconds"] for s in steps), fingerprint=fingerprint,
                             inputs=dict(inputs or {}),
                             outputs=list(outputs if outputs is not None else S.outputs_of(stage, pr.name)),
                             started_utc=first, git_commit=self.commit, log=f"logs/{stage}.log",
                             note=self.private_note(pr, note), run_id=self.run_id, steps=steps,
                             written=dict(written or {}))
        pr.records[stage] = rec
        ST.write_record(pr.out, rec)
        self.say(pr, stage, status, rec.seconds, rec.note)
        if stage in S.PROJECT_STAGES and status in ST.TERMINAL and pr.full and pr.terminal is None:
            pr.terminal = status
        return rec

    def skip(self, pr: ProjectRun, stage: str, reason: str) -> ST.StageRecord:
        if reason not in ST.SKIP_REASONS:
            raise ValueError(f"unknown skip reason {reason!r}")
        pr.parts.pop(stage, None)
        return self.finish(pr, stage, "skipped", reason, outputs=[])

    def not_started(self, pr: ProjectRun, stage: str, what: str = "") -> ST.StageRecord:
        """The deadline did not leave time to start ``stage``: incomplete (§2.3)."""
        return self.finish(pr, stage, "incomplete", f"deadline: {what or stage} not started", merge=True)

    def status_of(self, pr: ProjectRun, stage: str) -> Optional[str]:
        rec = pr.records.get(stage)
        return rec.status if rec is not None else None

    def fp_stage(self, pr: ProjectRun, stage: str, cmd: list, inputs: list, args: Optional[list] = None,
                 late: bool = False) -> ST.StageRecord:
        """A stage with ``reuse: fingerprint`` (§1.2): reused when nothing changed, else run. fit and refit: a
        model download that failed (parametric fallback, exit 0) is a ``warning`` and never reused, so the next
        run tries the download again."""
        ins = ST.file_hashes(inputs)
        fp = ST.fingerprint(stage, S.STAGE_VERSION[stage], list(args if args is not None else cmd[1:]), ins,
                            self.code(stage))
        prev = self.previous(pr, stage)
        fitted = pr.out / S.outputs_of(stage, pr.name)[0] if stage in S.DOWNLOAD_STAGES else None
        if not self.forced(stage) and ST.reusable(prev, fp, pr.out) \
                and not (fitted is not None and download_failures(fitted)):
            return self.finish(pr, stage, "reused", fingerprint=fp, inputs=ins, outputs=prev.outputs)
        rc = self.run_step(pr, stage, stage, cmd, late=late)
        if rc == 0:
            failed = download_failures(fitted) if fitted is not None else 0
            if failed:
                return self.finish(pr, stage, "warning", f"{failed} model download(s) failed: parametric fallback",
                                   fingerprint=fp, inputs=ins)
            return self.finish(pr, stage, "ok", fingerprint=fp, inputs=ins)
        if rc == TIMEOUT_RC:
            return self.finish(pr, stage, "incomplete", "timeout", fingerprint=fp, inputs=ins)
        return self.finish(pr, stage, S.STAGES[stage].on_failure, f"exit {rc}", fingerprint=fp, inputs=ins)

    def simple_stage(self, pr: ProjectRun, stage: str, steps: list, late: bool = False) -> ST.StageRecord:
        """Run ``[(step, cmd, env)]`` in order, stopping at the first failure; ok, timeout -> incomplete,
        else the stage's failure status."""
        for step, cmd, env in steps:
            rc = self.run_step(pr, stage, step, cmd, env, late)
            if rc == TIMEOUT_RC:
                return self.finish(pr, stage, "incomplete", f"timeout in {step}")
            if rc != 0:
                return self.finish(pr, stage, S.STAGES[stage].on_failure, f"{step} exit {rc}")
        return self.finish(pr, stage, "ok")

    # ----- setup -----------------------------------------------------------

    def setup(self) -> None:
        o = self.opts
        if o.profile not in PROFILES:
            raise RunError(f"unknown profile {o.profile!r} ({' | '.join(PROFILES)})")
        if o.ab_phase not in AB_PHASES:
            raise RunError(f"unknown --ab-phase {o.ab_phase!r} (all | render | judge)")
        if o.smoke and not o.vlm_url:
            raise RunError("--profile smoke needs --vlm-url (the fake VLM server, §2.5)")
        unknown = sorted(set(o.force) - set(S.STAGES))
        if unknown:
            raise RunError(f"--force: unknown stage(s) {', '.join(unknown)} (known: {', '.join(S.STAGES)})")
        if self.results is None:
            raise RunError("--results is required")
        names = split_names(o.projects)
        aliases = split_names(o.private)
        if o.private_selftest and SELFTEST_ALIAS not in aliases:
            aliases.append(SELFTEST_ALIAS)
        ab_names = split_names(o.ab)
        if not (names or aliases or ab_names):
            raise RunError("nothing to run: give --projects, --private, --private-selftest or --ab")
        try:
            for n in names + ab_names:
                check_name(n)
        except ProjectError as exc:
            raise RunError(str(exc)) from exc
        for a in aliases:
            try:
                check_alias(a)
            except ProjectError:
                # Not echoed: a wrong alias may be the client or project name typed by mistake (§7.1).
                raise RunError(f"invalid private alias (#{aliases.index(a) + 1} of --private): use real-01, "
                               "real-02, ... (real- and 2-3 digits)") from None
        for n in names + ab_names:
            if not project_folder(n, self.repo_root).is_dir():
                raise RunError(f"no project folder projects/{n}")
        if ab_names:
            controls = o.ab_controls
            if controls:
                # M7 §8.2: the control project may be outside --ab (its M6 control renders on the volume).
                try:
                    check_name(controls)
                except ProjectError as exc:
                    raise RunError(f"--ab-controls: {exc}") from exc
                if not project_folder(controls, self.repo_root).is_dir():
                    raise RunError(f"--ab-controls: no project folder projects/{controls}")
        elif o.ab_controls:
            raise RunError("--ab-controls without --ab")
        if o.private_selftest:
            self.prepare_selftest()
        for n in names:
            ref = replace(public_project(n, self.results, self.repo_root), out_dir=self.outputs_root / n)
            self.runs.append(ProjectRun(ref))
        for a in aliases:
            try:
                ref = private_project(a, Path(o.private_root), Path(o.private_outputs), Path(o.private_results),
                                      self.repo_root)
            except ProjectError as exc:
                raise RunError(str(exc)) from exc
            self.runs.append(ProjectRun(ref))
        by_name = {pr.name: pr for pr in self.runs}
        for n in ab_names:
            pr = by_name.get(n)
            if pr is None:
                ref = replace(public_project(n, self.results, self.repo_root), out_dir=self.outputs_root / n)
                pr = ProjectRun(ref, full=False)
                by_name[n] = pr
            pr.ab = pr.look_alt = True
            self.ab_runs.append(pr)
        if ab_names and o.ab_phase == "judge" and not self.ab_controls:
            self.ab_controls = self.judge_controls(ab_names)
        if self.ab_controls and self.ab_controls not in ab_names:
            n = self.ab_controls
            pr = by_name.get(n)
            if pr is None:
                ref = replace(public_project(n, self.results, self.repo_root), out_dir=self.outputs_root / n)
                pr = ProjectRun(ref, full=False)
            pr.ab = True
            self.ab_runs.append(pr)
        for pr in self.runs + [p for p in self.ab_runs if not p.full]:
            self.archive_old_outputs(pr)
        control = self.controls_run()
        if control is not None and self.opts.ab_phase != "judge":
            missing = self.control_renders_missing(control)
            control.controls_needed = bool(missing)
            if missing:
                self.out(f"A/B controls: {control.name} has no control renders ({missing[0]} missing): they are "
                         "rendered in this run")
        for pr in self.runs + self.ab_runs:
            ST.run_dir(pr.out).mkdir(parents=True, exist_ok=True)
        if aliases and self.job_dir is not None:
            self.link_private_results(aliases)

    def judge_controls(self, ab_names: list) -> Optional[str]:
        """``--ab-phase judge`` without ``--ab-controls``: the one A/B project whose ``ab/control_views.json`` the
        render pod wrote (its control sets are judged and the summary reads them); refused when several have one."""
        found = [n for n in ab_names if (self.outputs_root / n / "ab" / "control_views.json").is_file()]
        if len(found) > 1:
            raise RunError(f"--ab-phase judge: {', '.join(found)} all have control renders (ab/control_views.json): "
                           "pass --ab-controls with the render pod's control project")
        if found:
            self.out(f"A/B controls: {found[0]} (its ab/control_views.json from the render pod; "
                     "--ab-controls not given)")
        return found[0] if found else None

    def archive_root(self) -> Path:
        """``$WENART_OUTPUTS_ARCHIVE``, else ``<repo>/../outputs-archive`` (pod: ``/workspace/outputs-archive``,
        outside the repo, so ``git clean`` in ``pod_entry.sh`` never touches it)."""
        env = os.environ.get("WENART_OUTPUTS_ARCHIVE", "").strip()
        return Path(env) if env else self.repo_root.parent / "outputs-archive"

    def archive_old_outputs(self, pr: ProjectRun) -> None:
        """§2.3: a public out_dir that exists, is not empty and has no ``run/`` folder was written by an earlier job
        that is not ``wenart.run`` (the M5 ``polish.sh`` wrote ``outputs/synthetic-01`` and ``-03``: renders of
        cameras the search no longer makes, an old polish manifest, ...). It is renamed, never deleted, to
        ``<archive root>/<name>-<UTC stamp>`` so none of its files is reused, reported or copied. Private out_dirs
        are created by ``wenart.run`` and are never moved."""
        out = pr.out
        if pr.ref.private or out.is_symlink() or not out.is_dir() or ST.run_dir(out).exists():
            return
        try:
            if not any(out.iterdir()):
                return
        except OSError:
            return
        root = self.archive_root()
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        target, n = root / f"{pr.name}-{stamp}", 2
        while target.exists() or target.is_symlink():
            target, n = root / f"{pr.name}-{stamp}-{n}", n + 1
        try:
            root.mkdir(parents=True, exist_ok=True)
            out.rename(target)
        except OSError as exc:
            pr.archive_note = (f"{S.t(out)} holds outputs of an earlier job (no run/ folder) and could not be moved "
                               f"aside ({type(exc).__name__}): its files may show up in this run")
            self.out(f"{pr.name}: {pr.archive_note}")
            return
        pr.archived = S.t(target)
        pr.archive_note = f"earlier outputs without run records moved to {pr.archived}"
        self.out(f"{pr.name}: {pr.archive_note}")

    def prepare_selftest(self) -> None:
        """``--private-selftest``: ``tests/fixtures/projects/review-01`` (two untitled plan pages: needs_review)
        copied to ``<private_root>/selftest-02``. An existing copy is kept only when it is the current source
        (the same files with the same sha256); any other (the M6 copy of synthetic-02, a changed fixture) is moved
        to ``<archive root>/selftest-02-upload-<UTC stamp>`` (never deleted) and the source is copied again."""
        source = project_folder(SELFTEST_SOURCE, self.repo_root)
        target = upload_dir(SELFTEST_ALIAS, Path(self.opts.private_root))
        if target.exists() or target.is_symlink():
            if not target.is_symlink() and tree_digest(target) == tree_digest(source):
                return
            root = self.archive_root()
            stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
            aside, n = root / f"{SELFTEST_ALIAS}-upload-{stamp}", 2
            while aside.exists() or aside.is_symlink():
                aside, n = root / f"{SELFTEST_ALIAS}-upload-{stamp}-{n}", n + 1
            root.mkdir(parents=True, exist_ok=True)
            shutil.move(str(target), str(aside))
            self.out(f"private self-test: the upload was not a copy of {SELFTEST_SOURCE} (stale): moved to "
                     f"{S.t(aside)}, copied again")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, target)

    @staticmethod
    def control_renders_missing(pr: ProjectRun) -> list:
        """The control render manifests (``CONTROL_RENDER_MANIFESTS``) the control project lacks: none when its M6
        control renders are on the volume (they are used as they are, M7 §8.2)."""
        return [rel for rel in CONTROL_RENDER_MANIFESTS if not (pr.out / rel).is_file()]

    def link_private_results(self, aliases: list) -> None:
        """``$JOB_DIR/results-private/<a>`` -> ``<private_results>/<a>`` (collected by the runner, §1.1)."""
        base = self.job_dir / "results-private"
        base.mkdir(parents=True, exist_ok=True)
        for a in aliases:
            target = Path(self.opts.private_results) / a
            target.mkdir(parents=True, exist_ok=True)
            link = base / a
            if link.is_symlink() or link.exists():
                if link.is_symlink() and Path(os.readlink(link)) == target:
                    continue
                if link.is_symlink():
                    link.unlink()
                else:
                    continue
            link.symlink_to(target, target_is_directory=True)

    # ----- phases ----------------------------------------------------------

    @contextmanager
    def phase_block(self, n: int):
        self.phase = n
        entry = {"phase": n, "name": PHASE_NAMES[n], "start_utc": ST.utc_now(), "end_utc": None, "seconds": None}
        t0 = self.now()
        self.out(f"phase {n} start: {PHASE_NAMES[n]}")
        try:
            yield entry
        finally:
            entry["end_utc"] = ST.utc_now()
            entry["seconds"] = round(self.now() - t0, 1)
            self.phases.append(entry)
            self.out(f"phase {n} end ({entry['seconds']:.0f} s)")

    def run(self) -> int:
        """All phases; the exit code (§2.1)."""
        self.setup()
        if self.opts.structure:
            # 3 Nov 2026 (user: "why there are furnitures inside in the last pod run?"): the structure profile's
            # builds are the bare building (wenart/blender/build.py BARE_ENV: drawn fixed equipment only)
            os.environ["WENART_BARE_BUILD"] = "1"
            self.out("structure profile: bare builds (no furniture, no decor; the drawn fixed equipment stays)")
        left = "no deadline" if self.deadline is None else f"{self.deadline - self.now():.0f} s to the deadline"
        self.out(f"run {self.run_id}: projects [{' '.join(pr.name for pr in self.runs)}], A/B "
                 f"[{' '.join(pr.name for pr in self.ab_runs)}] ({self.opts.ab_phase}), profile {self.opts.profile}, "
                 f"{left}")
        if self.opts.orchestrator:
            # Milestone 11 (§8): phases 1-4 as in M10, then the agent block (previews, rounds, and inside it phases
            # 5-8 on the agent server's session: final renders, gate, polish, the one-pass check), then phase 10.
            plan = [(1, self.phase1), (2, self.phase2), (3, self.phase3), (4, self.phase4),
                    (AGENT_PHASE, self.phase_agent), (10, self.phase10)]
        else:
            plan = list(enumerate([self.phase1, self.phase2, self.phase3, self.phase4, self.phase5, self.phase6,
                                   self.phase7, lambda: self.vlm_phase(8, "qwen"), lambda: self.vlm_phase(9, "glm"),
                                   self.phase10], start=1))
        try:
            for n, fn in plan:
                with self.phase_block(n):
                    fn()
        finally:
            self.close_agent_session()          # M12: the agent session opened for the layout never outlives the run
        with self.phase_block(11):
            lists = self.phase11()
        self.exit_code = self.compute_exit()
        self.write_manifests(lists, final=True)
        self.out(f"run {self.run_id} done: exit {self.exit_code}")
        return self.exit_code

    # ----- phase 1: CPU ---------------------------------------------------

    def phase1(self) -> None:
        for pr in self.runs:
            self.stage_intake(pr)
            if not pr.active:
                continue
            self.stage_sheets(pr)
            if not pr.active:
                continue
            self.stage_pipeline(pr)
            if not pr.active:
                continue
            if pr.pending:
                # The questions of the first run: the stored (or committed) answers that complete a model's set are
                # copied now; fit follows pipeline_final in phase 3 (M7 §9.1).
                for key in self.recognition_keys():
                    if not self.recognition_missing(pr, key):
                        self.recognize_part(pr, key, None)
            else:
                self.skip(pr, "recognize", "no questions")
                self.skip(pr, "pipeline_final", "no questions")
                self.stage_fit(pr)
            if not pr.active:
                continue
            self.photos_prepare(pr)
            self.stage_style(pr, terms=pr.terms_applied)
        for pr in self.ab_runs:
            if pr.full:
                continue
            if self.opts.ab_phase == "judge":
                self.skip(pr, "ab_prepare", "not in this phase")
                continue
            if pr.controls_needed:
                self.ab_prepare_part1(pr)

    def stage_fit(self, pr: ProjectRun) -> None:
        """Stage fit (the building's documented pieces; ``catalog_objaverse.json`` is merged by catalog.load, so it
        is an input too)."""
        self.fp_stage(pr, "fit", S.fit(self.tools, pr.ref),
                      [pr.out / "building.json", self.repo_root / S.CATALOG, self.repo_root / S.CATALOG_OBJAVERSE,
                       self.repo_root / S.CATALOG_LIBRARY])

    # ----- recognition (M7 §1.4, §9.1) --------------------------------------

    def recognition_keys(self) -> list:
        """The model keys that answer recognition questions in this run (both passes, ``CHECK_MODELS`` order)."""
        return [k for k in self.opts.check_models if k in self.models]

    def recognition_dir(self, pr: ProjectRun, qdir: str = S.RECOGNITION_DIR) -> Path:
        return pr.out / qdir

    def question_dirs(self, pr: ProjectRun) -> list:
        """The question folders with questions (M10 §1.6a): ``sheets`` (sheet_region) and ``recognition`` (the
        pipeline's symbol and room-label questions), in that order; both are answered in the same sessions."""
        return [q for q in S.QUESTION_DIRS if self.recognition_items(pr, q)]

    def recognition_items(self, pr: ProjectRun, qdir: str = S.RECOGNITION_DIR) -> list:
        data = read_json(self.recognition_dir(pr, qdir) / "requests.json")
        items = data.get("items") if isinstance(data, dict) else None
        return [i for i in items or [] if isinstance(i, dict) and i.get("key") and i.get("input_sha256")]

    def answers_file(self, pr: ProjectRun, key: str, qdir: str = S.RECOGNITION_DIR) -> Path:
        return self.recognition_dir(pr, qdir) / f"answers_{self.tools.model_slug(key)}.json"

    def recognition_missing(self, pr: ProjectRun, key: str, qdir: Optional[str] = None) -> list:
        """The question keys without a current, schema-valid answer of ``key`` in ``<out>/<qdir>`` or in the
        committed seeds (``results/recognition/<p>/``, M10: ``.../sheets/``): what a server would have to answer.
        ``qdir`` None: every question folder (keys of the sheets folder prefixed ``sheets:``)."""
        if qdir is None:
            out = []
            for q in S.QUESTION_DIRS:
                prefix = "" if q == S.RECOGNITION_DIR else f"{q}:"
                out += [prefix + k for k in self.recognition_missing(pr, key, q)]
            return out
        from wenart.recognition import answers as A    # lazy: jsonschema
        items = self.recognition_items(pr, qdir)
        if not items or key not in self.models:
            return [i["key"] for i in items]
        store = A.AnswerStore.for_model(self.recognition_dir(pr, qdir), key, self.models)
        seeds = S.recognition_seeds(pr.ref, self.repo_root, qdir)
        seed = None
        if seeds is not None and (seeds / store.path.name).is_file():
            seed = A.AnswerStore(seeds / store.path.name, key, store.data["slug"], self.tools.model_id(key))
        return [i["key"] for i in items if store.valid(i) is None and (seed is None or seed.valid(i) is None)]

    def recognition_complete(self, pr: ProjectRun, qdir: Optional[str] = None) -> bool:
        """Every question has a current answer of both models in ``<out>/<qdir>`` (the pipeline's own rule);
        ``qdir`` None: in every question folder."""
        from wenart.recognition import answers as A    # lazy: jsonschema
        if qdir is None:
            return all(self.recognition_complete(pr, q) for q in S.QUESTION_DIRS)
        items = self.recognition_items(pr, qdir)
        if not items:
            return True
        return A.is_complete(A.load(self.recognition_dir(pr, qdir), items, self.models))

    def recognize_part(self, pr: ProjectRun, key: str, url: Optional[str], seqs: int = 1, late: bool = False) -> None:
        """One model's answers for every question folder (``url`` None: the stored and committed answers only, no
        server). Fix round after P4b: ``late`` (the late question pass, ``late_pass``) answers the ``recognition``
        folder only, and a deadline there is a ``warning``: the project already has its final building."""
        missing = self.recognition_missing(pr, key, S.RECOGNITION_DIR if late else None) if url is not None else []
        if url is not None and not self.can_start(S.est_calls(len(missing), seqs)):
            self.finish(pr, "recognize", "warning" if late else "incomplete",
                        f"deadline: recognition ({key}{', late questions' if late else ''}) not started", merge=True,
                        outputs=self.recognition_outputs(pr))
            return
        for qdir in ([S.RECOGNITION_DIR] if late else self.question_dirs(pr)):
            seeds = S.recognition_seeds(pr.ref, self.repo_root, qdir)
            cmd = S.recognize(self.tools, pr.ref, key, url, seqs, seeds if seeds is not None and seeds.is_dir() else None,
                              qdir=qdir)
            what = "" if qdir == S.RECOGNITION_DIR else f" ({qdir})"
            step = f"{'ask' if url is not None else 'stored answers'} {key}{what}{' (late)' if late else ''}"
            rc = self.run_step(pr, "recognize", step, cmd)
            if rc == 0:
                status, note = ("ok", None) if url is not None else ("reused", None)
            elif rc in (3, TIMEOUT_RC) and late:
                status, note = "warning", f"deadline: recognition ({key}, late questions) cut"
            elif rc in (3, TIMEOUT_RC):
                status, note = "incomplete", f"deadline: recognition ({key}{what}) cut"
            else:
                status, note = ("warning", f"recognition {key}{what} exit {rc}: its unanswered "
                                f"{'regions stay decided by title and geometry' if what else 'pieces stay unknown, unverified'}")
            self.finish(pr, "recognize", status, note, merge=True, outputs=self.recognition_outputs(pr))
            if status == "incomplete":
                return

    def recognition_outputs(self, pr: ProjectRun) -> list:
        return [f"{q}/{self.answers_file(pr, k, q).name}" for q in S.QUESTION_DIRS for k in self.recognition_keys()
                if self.answers_file(pr, k, q).is_file()]

    def finalize(self, pr: ProjectRun) -> None:
        """A pending project once its answers are in (or will not come): pipeline_final, then fit (phase 3)."""
        if not pr.active or not pr.pending or pr.finalized:
            return
        if self.status_of(pr, "recognize") is None:
            # No model was asked in this run (no recognition model in CHECK_MODELS).
            self.finish(pr, "recognize", "warning", "no recognition model in CHECK_MODELS: the pieces stay unknown, "
                        "unverified", outputs=self.recognition_outputs(pr))
        # Pass before P5: the round's questions, as the pipeline reads them before it rewrites requests.json
        # (``pipeline._asked_before``); a question pipeline_final adds is late (``late_missing``).
        pr.asked = {(i["key"], i["input_sha256"]) for i in self.recognition_items(pr, S.RECOGNITION_DIR)}
        self.stage_pipeline_final(pr)
        if pr.active:
            self.stage_fit(pr)

    # ----- fix round after P4b: the late recognition questions (lead decision 9 of 17 Oct 2026) ----------------

    def late_missing(self, pr: ProjectRun) -> list:
        """The question keys of ``<out>/recognition/requests.json`` that ``<out>/recognition`` does not answer for
        every recognition model (the pipeline's rule; the committed seeds do not count here: they still have to be
        copied in). Pass before P5: only the late ones, the questions that were not in the round's requests before
        pipeline_final (``pr.asked``, the pipeline's own rule); a first-round question a failed server left without
        its answers is not late (P4b review: after a phase-2 GLM failure the pass opened on every first-round question
        and started the failed server again)."""
        from wenart.recognition import answers as A    # lazy: jsonschema
        items = self.recognition_items(pr, S.RECOGNITION_DIR)
        if pr.asked is not None:
            items = [i for i in items if (i["key"], i["input_sha256"]) not in pr.asked]
        if not items:
            return []
        loaded = A.load(self.recognition_dir(pr), items, self.models)
        return [i["key"] for i in items if not A.is_complete(loaded, [i["key"]])]

    def late_pass(self, pr: ProjectRun, key: Optional[str] = None, url: Optional[str] = None) -> None:
        """Fix round after P4b (module docstring): right after ``finalize``. When the final building's
        ``requests.json`` lists questions without both answers (questions the first pipeline did not ask: the
        pipeline writes them, warns and leaves their pieces for review), the project's late pass opens once: the
        stored and committed answers first (no server; real03's late keys are all in its committed seeds), then
        ``key``'s open session (``url``). ``late_close`` runs pipeline_final and fit again once every answer is in;
        what still waits for a model is asked by ``late_sessions``."""
        if pr.late or not pr.active or not pr.finalized or self.opts.smoke \
                or self.status_of(pr, "pipeline_final") not in ("ok", "warning"):
            return
        missing = self.late_missing(pr)
        if not missing:
            return
        pr.late, pr.late_keys = "open", len(missing)
        self.out(f"{pr.name}: {len(missing)} late recognition question(s): a second short recognition pass")
        for k in self.recognition_keys():
            if not self.recognition_missing(pr, k, S.RECOGNITION_DIR):
                self.recognize_part(pr, k, None, late=True)     # the stored / committed answers complete it
        if url is not None and self.late_asks(pr, key):
            self.recognize_part(pr, key, url, self.seqs(key), late=True)
        self.late_close(pr)

    def late_asks(self, pr: ProjectRun, key: Optional[str]) -> bool:
        """``key``'s open session answers ``pr``'s late questions: some wait for it, and either a late session of
        the other models follows (an orchestrated run, ``late_sessions``) or no other model's answer is missing (the
        M10 chain lays out in the Qwen session and starts no late GLM session)."""
        if key not in self.recognition_keys() or not pr.active or pr.late != "open" \
                or not self.recognition_missing(pr, key, S.RECOGNITION_DIR):
            return False
        if self.late_dead(pr) is not None:
            return False                        # pass before P5: a model whose server failed never completes them
        return self.layout_key() != "qwen" or not any(self.recognition_missing(pr, k, S.RECOGNITION_DIR)
                                                      for k in self.recognition_keys() if k != key)

    def late_dead(self, pr: ProjectRun) -> Optional[str]:
        """Pass before P5 (module docstring): ``LATE_FAILED_NOTE`` for the first recognition model whose answers
        ``pr``'s late pass misses and whose server failed in this run (the pass never completes), else None."""
        for k in self.recognition_keys():
            exc = self._server_errors.get(k)
            if exc is not None and self.recognition_missing(pr, k, S.RECOGNITION_DIR):
                return LATE_FAILED_NOTE.format(key=k, reason=exc.reason)
        return None

    def late_needs(self, key: str) -> list:
        """Projects whose late pass waits for an answer of ``key`` (pass before P5: and can still complete:
        ``late_dead``)."""
        if key not in self.recognition_keys():
            return []
        return [pr for pr in self.runs if pr.active and pr.late == "open"
                and self.recognition_missing(pr, key, S.RECOGNITION_DIR) and self.late_dead(pr) is None]

    def late_close(self, pr: ProjectRun, why: Optional[str] = None) -> None:
        """Every answer in: pipeline_final and fit again with them (``LATE_NOTE``). ``why`` (the pass ends without
        them): the questions stay unanswered, their pieces stay for review, a ``warning`` on recognize."""
        if pr.late != "open" or not pr.active:
            return
        if self.recognition_complete(pr, S.RECOGNITION_DIR):
            pr.late = "done"
            self.stage_pipeline_final(pr)
            if pr.active:
                self.stage_fit(pr)
        elif why is not None:
            pr.late = "done"
            left = len(self.late_missing(pr))
            self.finish(pr, "recognize", "warning", LATE_LEFT_NOTE.format(n=left, why=why), merge=True,
                        outputs=self.recognition_outputs(pr))

    def late_sessions(self) -> None:
        """The late passes that still wait for a model (orchestrated runs, after phase 3's Qwen session and before
        the agent's layout session): one session per model that some project still needs (``CHECK_MODELS`` order),
        then pipeline_final and fit again for every project whose answers are complete (``late_close``)."""
        for pr in self.runs:
            # Pass before P5: a server that failed in this run is not started again (a GLM timeout in phase 2 would
            # cost another wait of up to SERVER_WAIT_S before the same failure): the passes that need it end here.
            dead = self.late_dead(pr) if pr.active and pr.late == "open" else None
            if dead is not None:
                self.late_close(pr, dead)
        for key in self.recognition_keys():
            need = self.late_needs(key)
            if not need:
                continue

            def fail(pr, status, note):
                self.late_close(pr, note)

            cm = self.start_session(key, need, fail)
            if cm is None:
                continue
            try:
                with cm as url:
                    for pr in need:
                        if pr.active and pr.late == "open":
                            self.recognize_part(pr, key, url, self.seqs(key), late=True)
            except SV.ServerError as exc:
                self.out(f"late questions: {exc}")
                self._server_errors[key] = exc
                for pr in need:
                    self.late_close(pr, f"server {key}: {exc.reason}")
        for pr in self.runs:
            if pr.late == "open":
                self.late_close(pr, "no answer of every model")
            if pr.active and pr.finalized and pr.late == "done":
                self.layout_prepare(pr)

    def pipeline_final_inputs(self, pr: ProjectRun) -> dict:
        ins = ST.file_hashes([pr.ref.project_dir] + [self.answers_file(pr, k, q) for q in S.QUESTION_DIRS
                                                     for k in self.models])
        ins.update(self.converter_inputs())
        return ins

    def stage_pipeline_final(self, pr: ProjectRun) -> None:
        """The pipeline again with ``--answers`` (``--no-ai`` when an answer is missing, so it never exits 4; the
        smoke profile: ``--no-ai`` and no answers). Reused only while the stored ``building.json`` is the one it
        wrote (its canonical sha256 in ``written``): a re-run first pipeline overwrites it.

        Exit 4 although every answer was in (the answers opened new questions, e.g. a raster page's second-round
        symbol questions): never ``failed``; the pipeline runs once more with ``--no-ai`` (the new items stay
        unknown/unverified and are listed in its report) and the stage is a ``warning``
        (``SECOND_ROUND_NOTE``). The record keeps the first command's fingerprint; a resumed run whose
        requests.json now lists the new questions asks them in its sessions and runs pipeline_final again."""
        pr.finalized = True
        complete = self.recognition_complete(pr, S.RECOGNITION_DIR)
        smoke = self.opts.smoke
        no_ai = smoke or not complete
        cmd = S.pipeline_final(self.tools, pr.ref, answers=not smoke, no_ai=no_ai)
        ins = self.pipeline_final_inputs(pr)
        fp = ST.fingerprint("pipeline_final", S.STAGE_VERSION["pipeline_final"], cmd[1:], ins,
                            self.code("pipeline_final"))
        prev = self.previous(pr, "pipeline_final")
        building = pr.out / "building.json"
        sheet_items = self.recognition_items(pr, S.SHEETS_DIR)
        if not self.forced("pipeline_final") and ST.reusable(prev, fp, pr.out) \
                and prev.written.get("building.json") == ST.canonical_sha256(building) \
                and (not sheet_items or prev.written.get("sheets.json") == ST.canonical_sha256(pr.out / "sheets.json")):
            # M10: with sheet questions, also only while sheets.json is the answered one it wrote (a re-run sheets
            # stage writes the pre-answer version).
            self.finish(pr, "pipeline_final", "reused", fingerprint=fp, inputs=ins, outputs=prev.outputs,
                        written=prev.written)
            return
        sheets_missing = False
        if sheet_items:
            # M10 §1.5: the sheet analysis again with its sheet_region answers (or --no-ai: title text and geometry
            # decide alone), so the pipeline reads the regions the answers confirm.
            sheets_no_ai = smoke or not self.recognition_complete(pr, S.SHEETS_DIR)
            sheets_missing = sheets_no_ai and not smoke
            src = self.run_step(pr, "pipeline_final", "sheets --answers" if not sheets_no_ai else "sheets --no-ai",
                                S.sheets(self.tools, pr.ref, answers=not smoke, no_ai=sheets_no_ai))
            if src not in (0, 1):
                note = "timeout" if src == TIMEOUT_RC else f"sheets exit {src}"
                self.finish(pr, "pipeline_final", "incomplete" if src == TIMEOUT_RC else "failed", note,
                            fingerprint=fp, inputs=ins)
                return
        rc = self.run_step(pr, "pipeline_final", "pipeline_final", cmd)
        second_round = rc == S.EXIT_QUESTIONS and not no_ai
        if second_round:
            rc = self.run_step(pr, "pipeline_final", "pipeline_final --no-ai",
                               S.pipeline_final(self.tools, pr.ref, answers=not smoke, no_ai=True))
        data = read_json(building)
        status = data.get("status") if isinstance(data, dict) else None
        platforms_note = ""
        if rc == 0 and status == "ok":
            # Milestone 13 (T6, §13.3): site.platforms into the building after the levels (a step of this stage, so
            # the stored building.json is the one with them); a failure leaves the building as the pipeline wrote it.
            prc = self.run_step(pr, "pipeline_final", "site platforms", S.site_platforms(self.tools, pr.ref))
            if prc != 0:
                platforms_note = f"; site platforms exit {prc} (building without site.platforms)"
        written = {"building.json": ST.canonical_sha256(building)}
        if (pr.out / "sheets.json").is_file():
            written["sheets.json"] = ST.canonical_sha256(pr.out / "sheets.json")
        rec = {"fingerprint": fp, "inputs": ins, "written": written}
        how = ("smoke profile: --no-ai" if smoke else "answers applied" if complete
               else "--no-ai: the unanswered pieces stay unknown, unverified")
        if sheets_missing:                      # M10: as prep.do_pipeline_final, never a silent "answers applied"
            how += "; sheet answers missing: sheets --no-ai (regions decided by title and geometry)"
        if pr.late == "done" and complete and not smoke:
            how += "; " + LATE_NOTE.format(n=pr.late_keys)      # fix round after P4b: the late question pass
        if second_round and rc == 0 and status == "ok":
            self.finish(pr, "pipeline_final", "warning", S.SECOND_ROUND_NOTE + platforms_note, **rec)
        elif rc == 0 and status == "ok":
            self.finish(pr, "pipeline_final", "warning" if sheets_missing or platforms_note else "ok",
                        how + platforms_note, **rec)
        elif rc == 1 and status == "needs_review":
            self.finish(pr, "pipeline_final", "needs_review", "building needs review (report.md)", **rec)
        elif rc == TIMEOUT_RC:
            self.finish(pr, "pipeline_final", "incomplete", "timeout", **rec)
        else:
            self.finish(pr, "pipeline_final", "failed", f"exit {rc}, building status {status}", **rec)

    def converter_inputs(self) -> dict:
        """The LibreDWG ``VERSION`` string in the pipeline fingerprint (M7 §5.1; None without a binary)."""
        if self._libredwg is None:
            try:
                from wenart.ingest.dwg import libredwg_version
                self._libredwg = (libredwg_version(),)
            except Exception:  # noqa: BLE001 - recorded as unknown; the pipeline reports a broken converter itself
                self._libredwg = ("unknown",)
        return {"<LibreDWG VERSION>": self._libredwg[0]}

    def stage_intake(self, pr: ProjectRun) -> None:
        if not pr.ref.private:
            self.skip(pr, "intake", "private only")
            return
        # A missing upload goes through the intake CLI as well: it writes a fresh needs_review manifest ("not
        # uploaded") and removes an older staged copy, so neither an earlier ok intake_manifest.json nor its
        # staged documents reach the report (§7.1).
        upload = upload_dir(pr.name, Path(self.opts.private_root))
        cmd = S.intake(self.tools, pr.ref)
        # The upload's listing (path, size, mtime), never its bytes: an upload may hold GBs of files the intake
        # skips; the intake's own sha256 of the kept files drives the later stages' reuse.
        ins = {S.t(upload): ST.listing_sha256(upload)}
        fp = ST.fingerprint("intake", S.STAGE_VERSION["intake"], cmd[1:], ins, self.code("intake"))
        prev = self.previous(pr, "intake")
        if not self.forced("intake") and ST.reusable(prev, fp, pr.out):
            self.finish(pr, "intake", "reused", fingerprint=fp, inputs=ins, outputs=prev.outputs)
            return
        rc = self.run_step(pr, "intake", "stage", cmd)
        manifest = read_json(pr.out / "intake_manifest.json")
        manifest = manifest if isinstance(manifest, dict) else {}
        if rc == INTAKE.EXIT_NEEDS_REVIEW or manifest.get("status") == "needs_review":
            # Exit 4 = needs_review (wenart/intake.py). Only the intake's fixed reasons are recorded.
            reasons = [str(r) for r in manifest.get("reasons") or []]
            note = next((r for r in reasons if r in PRIVATE_NOTES), None) or "needs review (intake_manifest.json)"
            self.finish(pr, "intake", "needs_review", note, fingerprint=fp, inputs=ins)
        elif rc == 0:
            self.finish(pr, "intake", "ok", fingerprint=fp, inputs=ins)
        else:
            self.finish(pr, "intake", "failed", f"exit {rc}", fingerprint=fp, inputs=ins)

    def stage_sheets(self, pr: ProjectRun) -> None:
        """Stage sheets (M10 §1.5, §1.6a): exit 0 ok; 4 = sheet_region questions written: the project is ``pending``
        (the regions are decided by title text and geometry meanwhile, so the pipeline still runs); 1 = needs
        review (no readable plan region, no unit agreement): the project stops here with the sheets report."""
        if not pr.ref.project_dir.is_dir():
            self.finish(pr, "sheets", "failed", "no project folder")
            return
        cmd = S.sheets(self.tools, pr.ref)
        ins = ST.file_hashes([pr.ref.project_dir])
        ins.update(self.converter_inputs())
        fp = ST.fingerprint("sheets", S.STAGE_VERSION["sheets"], cmd[1:], ins, self.code("sheets"))
        prev = self.previous(pr, "sheets")
        if not self.forced("sheets") and ST.reusable(prev, fp, pr.out):
            if prev.status == "pending":
                pr.pending = True
                self.finish(pr, "sheets", "pending", self.sheets_note(pr, reused=True), fingerprint=fp, inputs=ins,
                            outputs=prev.outputs)
            elif prev.status == "needs_review":
                self.finish(pr, "sheets", "needs_review", prev.note, fingerprint=fp, inputs=ins, outputs=prev.outputs)
            else:
                self.finish(pr, "sheets", "reused", fingerprint=fp, inputs=ins, outputs=prev.outputs)
            return
        rc = self.run_step(pr, "sheets", "sheets", cmd)
        if rc == S.EXIT_QUESTIONS:
            pr.pending = True
            self.finish(pr, "sheets", "pending", self.sheets_note(pr), fingerprint=fp, inputs=ins)
        elif rc == 0:
            self.finish(pr, "sheets", "ok", fingerprint=fp, inputs=ins)
        elif rc == 1:
            self.finish(pr, "sheets", "needs_review", "sheets need review (sheets_report.md)", fingerprint=fp,
                        inputs=ins)
        elif rc == TIMEOUT_RC:
            self.finish(pr, "sheets", "incomplete", "timeout", fingerprint=fp, inputs=ins)
        else:
            self.finish(pr, "sheets", "failed", f"exit {rc}", fingerprint=fp, inputs=ins)

    def sheets_note(self, pr: ProjectRun, reused: bool = False) -> str:
        n = len(self.recognition_items(pr, S.SHEETS_DIR))
        return f"{'reused: ' if reused else ''}{n} sheet question(s) written (sheets/requests.json)"

    def stage_pipeline(self, pr: ProjectRun) -> None:
        """Stage pipeline. Exit 4 (checked first) = recognition questions written: ``pending`` (M7 §9.1); a stored
        pending record is reused as ``pending`` (pipeline_final may have rewritten the building since)."""
        if not pr.ref.project_dir.is_dir():
            self.finish(pr, "pipeline", "failed", "no project folder")
            return
        cmd = S.pipeline(self.tools, pr.ref)
        # Milestone 10: sheets.json is not hashed here. It is a function of the inputs below (project files, brief,
        # converter, the sheets code in PIPELINE_CODE), and pipeline_final rewrites it with the sheet answers, which
        # would make every resume run the first pipeline again over pipeline_final's building (as prep.py).
        ins = ST.file_hashes([pr.ref.project_dir])
        ins.update(self.converter_inputs())
        fp = ST.fingerprint("pipeline", S.STAGE_VERSION["pipeline"], cmd[1:], ins, self.code("pipeline"))
        prev = self.previous(pr, "pipeline")
        if not self.forced("pipeline") and ST.reusable(prev, fp, pr.out):
            if prev.status == "pending":
                pr.pending = True
                self.finish(pr, "pipeline", "pending", self.pending_note(pr, reused=True), fingerprint=fp,
                            inputs=ins, outputs=prev.outputs)
            else:
                self.finish(pr, "pipeline", "reused", fingerprint=fp, inputs=ins, outputs=prev.outputs)
            return
        rc = self.run_step(pr, "pipeline", "pipeline", cmd)
        building = read_json(pr.out / "building.json")
        status = building.get("status") if isinstance(building, dict) else None
        if rc == 4:
            pr.pending = True
            self.finish(pr, "pipeline", "pending", self.pending_note(pr), fingerprint=fp, inputs=ins)
        elif rc != 0 and status == "needs_review":
            self.finish(pr, "pipeline", "needs_review", "building needs review (report.md)", fingerprint=fp,
                        inputs=ins)
        elif rc == 0 and status == "ok":
            # Sheet questions pending (stage sheets) keep the project pending: pipeline_final applies their answers.
            self.finish(pr, "pipeline", "pending" if pr.pending else "ok",
                        self.pending_note(pr) if pr.pending else None, fingerprint=fp, inputs=ins)
        elif rc == TIMEOUT_RC:
            self.finish(pr, "pipeline", "incomplete", "timeout", fingerprint=fp, inputs=ins)
        else:
            self.finish(pr, "pipeline", "failed", f"exit {rc}, building status {status}", fingerprint=fp,
                        inputs=ins)

    def pending_note(self, pr: ProjectRun, reused: bool = False) -> str:
        n = len(self.recognition_items(pr))
        m = len(self.recognition_items(pr, S.SHEETS_DIR))
        sheets = f"; {m} sheet question(s) (sheets/requests.json)" if m else ""
        return f"{'reused: ' if reused else ''}{n} recognition question(s) written (recognition/requests.json){sheets}"

    def stage_style(self, pr: ProjectRun, terms: bool) -> None:
        pr.parts.pop("style", None)
        self.simple_stage(pr, "style", [("style", S.style(self.tools, pr.ref, terms=terms), None)])

    def ab_prepare_part1(self, pr: ProjectRun) -> None:
        """§6.3 AB prepare part 1: pipeline, style without photos, assets (A/B projects not in --projects)."""
        self.stage_pipeline(pr)
        if self.status_of(pr, "pipeline") in ST.GOING_ON:
            self.stage_style(pr, terms=False)
        if self.status_of(pr, "style") in ST.GOING_ON:
            self.simple_stage(pr, "assets", [("assets", S.assets(self.tools, pr.ref), None)])
        bad = [(s, self.status_of(pr, s)) for s in ("pipeline", "style")
               if self.status_of(pr, s) not in ST.GOING_ON]
        if bad:
            stage, status = bad[0]
            pr.ab_dropped = f"{stage} {status}"
            self.finish(pr, "ab_prepare", "failed", f"dropped from the A/B: {stage} {status}", outputs=[])
        else:
            self.finish(pr, "ab_prepare", "ok", outputs=[])

    # ----- style photos (stage 2) -----------------------------------------

    def photo_list(self, pr: ProjectRun) -> list:
        from wenart.brief import load_brief
        from wenart.style.photos import style_photo_paths
        try:
            brief = load_brief(pr.ref.project_dir)
        except Exception:  # noqa: BLE001 - a broken brief is the style stage's error to report
            brief = None
        return list(style_photo_paths(pr.ref.project_dir, brief)[0])

    def photo_missing(self, pr: ProjectRun, key: str) -> list:
        """The photos without a valid answer (data, no error) of ``check.yaml models.<key>.id``."""
        if self.forced("photos") and key not in pr.photos_asked:
            return list(pr.photos)
        data = read_json(pr.out / "style_photos" / "passes.json")
        calls = data.get("calls") if isinstance(data, dict) else None
        model_id = self.tools.model_id(key)
        missing = []
        for photo in pr.photos:
            try:
                sha = hashlib.sha256(Path(photo).read_bytes()).hexdigest()
            except OSError:
                missing.append(photo)
                continue
            if not any(self._valid_photo_call(c, sha, model_id) for c in calls or []):
                missing.append(photo)
        return missing

    @staticmethod
    def _valid_photo_call(call: dict, sha: str, model_id: str) -> bool:
        if not isinstance(call, dict) or call.get("sha256") != sha or call.get("error"):
            return False
        result = call.get("result") if isinstance(call.get("result"), dict) else {}
        for p in result.get("passes") or []:
            if isinstance(p, dict) and p.get("model") == model_id and isinstance(p.get("data"), dict) \
                    and not p.get("error"):
                return True
        return False

    def photos_complete(self, pr: ProjectRun) -> bool:
        return bool(pr.photos) and all(not self.photo_missing(pr, k) for k in self.opts.check_models)

    def photos_prepare(self, pr: ProjectRun) -> None:
        """Phase 1: no photos -> skipped; complete stored answers -> combine (terms for the first style)."""
        pr.photos = self.photo_list(pr)
        if not pr.photos:
            self.skip(pr, "photos", "no style photos")
            return
        if self.photos_complete(pr):
            self.apply_terms(pr, restyle=False)

    def apply_terms(self, pr: ProjectRun, restyle: bool) -> bool:
        """Photo combine; on success the next (or this, ``restyle``) style stage uses the terms."""
        rc = self.run_step(pr, "photos", "combine", S.photos_combine(self.tools, pr.ref))
        pr.terms_applied = rc == 0
        if restyle and pr.terms_applied:
            self.stage_style(pr, terms=True)
        return pr.terms_applied

    def photos_session_part(self, pr: ProjectRun, key: str, url: str, seqs: int) -> None:
        missing = self.photo_missing(pr, key)
        if not missing:
            return
        if not self.can_start(S.est_calls(len(missing), seqs)):
            self.not_started(pr, "photos", f"photos ({key})")
            return
        rc = self.run_step(pr, "photos", f"read {key}", S.photos_read(self.tools, pr.ref, key, url, missing))
        pr.photos_asked.add(key)
        if rc == TIMEOUT_RC:
            self.finish(pr, "photos", "incomplete", f"timeout reading photos ({key})", merge=True)
            return
        if len(self.photo_missing(pr, key)) < len(missing):
            pr.new_photo_answers = True

    def photos_finish(self, pr: ProjectRun) -> None:
        """End of phase 3: ok / reused when every photo has both answers, else warning (brief only)."""
        if not pr.photos or pr.terminal is not None or self.status_of(pr, "photos") == "incomplete":
            return
        if self.photos_complete(pr):
            if not pr.terms_applied:
                self.apply_terms(pr, restyle=True)
            asked = any(s["name"].startswith("read ") for s in pr.parts.get("photos", []))
            if pr.terms_applied:
                self.finish(pr, "photos", "ok" if asked else "reused")
            else:
                self.finish(pr, "photos", "warning", "photo combine failed: style from the brief only")
        else:
            missing = {k: len(self.photo_missing(pr, k)) for k in self.opts.check_models}
            text = ", ".join(f"{k} {n}" for k, n in missing.items() if n)
            self.finish(pr, "photos", "warning", f"photo answers missing ({text}): style from the brief only")

    # ----- server sessions ---------------------------------------------------

    def seqs(self, key: str = "qwen") -> int:
        """Sequences of ``key``'s server: ``servers.server_seqs(VRAM, check.yaml models.<key>.max_seqs)`` (2 with
        ``--vlm-url``)."""
        if key not in self._seqs:
            if self.opts.vlm_url:
                self._seqs[key] = 2
            else:
                self._seqs[key] = SV.server_seqs(self.gpu_info().get("memory_mib"), SV.max_seqs_of(self.models, key))
        return self._seqs[key]

    def gpu_info(self) -> dict:
        """``{"name", "memory_mib"}`` of the pod's GPU: the injected callables, else one ``nvidia-smi`` query (name
        None and 0 MiB when it fails)."""
        if self._gpu is None:
            if self._gpu_mem is not None or self._gpu_name is not None:
                self._gpu = {"name": self._gpu_name() if self._gpu_name is not None else None,
                             "memory_mib": self._gpu_mem() if self._gpu_mem is not None else 0}
            else:
                self._gpu = self.query_gpu()
        return self._gpu

    def query_gpu(self) -> dict:
        log = (self.job_dir or self.outputs_root) / "logs" / "nvidia-smi.log"
        rc, _ = self.exec(log, SV.NVIDIA_SMI_QUERY)
        if rc != 0:
            return {"name": None, "memory_mib": 0}
        try:
            text = log.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return {"name": None, "memory_mib": 0}
        lines = [ln for ln in text.splitlines() if not ln.startswith(LOG_MARK)]
        name, mem = SV.gpu_from_text("\n".join(lines[-4:]))
        return {"name": name, "memory_mib": mem}

    @contextmanager
    def session(self, key: str):
        """A server session (``--vlm-url``: the external server)."""
        stats: list = []
        try:
            if self.server_factory is not None:
                cm = self.server_factory(key, self.deadline, stats)
            elif self.opts.vlm_url:
                cm = SV.external_server(self.opts.vlm_url, key, stats=stats)
            else:
                extra = {"sleep_mode": True} if key == self.opts.agent_key and self.agent_sleep_mode() else {}
                cm = SV.server(key, self.deadline, stats=stats, seqs=self.seqs(key), **extra,
                               mem_mib=self.gpu_info().get("memory_mib") or None, logs_dir=self.opts.logs_dir,
                               job_dir=self.job_dir, private=self.any_private, clock=self.clock, out=self.out)
            with cm as url:
                yield url
        finally:
            for s in stats:
                s.update(phase=self.phase, started_utc=s.get("started_utc") or ST.utc_now())
                self.servers.append(s)

    def start_session(self, key: str, need: list, on_fail: Callable[[ProjectRun, str, str], None]):
        """``(context manager or None)``: None when the deadline leaves no time for the start (the projects in
        ``need`` are told through ``on_fail(pr, status, note)``)."""
        if not self.can_start(S.est_server(key)):
            self.out(f"deadline: no {key} server session")
            for pr in need:
                on_fail(pr, "incomplete", f"deadline: {key} server not started")
            return None
        return self.session(key)

    # ----- phase 2: GLM photos ---------------------------------------------

    def recognition_needs(self, key: str) -> list:
        """Active pending projects (not yet finalized) with questions ``key`` still has to answer."""
        if key not in self.recognition_keys():
            return []
        return [pr for pr in self.runs if pr.active and pr.pending and not pr.finalized
                and self.recognition_missing(pr, key)]

    def recognition_server_failed(self, pr: ProjectRun, key: str, exc: "SV.ServerError") -> None:
        if exc.reason == "deadline":
            self.finish(pr, "recognize", "incomplete", f"deadline: {key} server not ready", merge=True,
                        outputs=self.recognition_outputs(pr))
        else:
            self.finish(pr, "recognize", "warning", f"server {key}: {exc.reason}: its unanswered pieces stay "
                        "unknown, unverified", merge=True, outputs=self.recognition_outputs(pr))

    def phase2(self) -> None:
        need_recog = self.recognition_needs("glm")
        need_photos = [pr for pr in self.runs if pr.active and pr.photos and self.photo_missing(pr, "glm")]
        if "glm" not in self.opts.check_models or not (need_photos or need_recog):
            self.out("phase 2: no project needs a GLM recognition or photo answer: no server")
            return
        need = need_recog + [pr for pr in need_photos if pr not in need_recog]

        def fail(pr, status, note):
            if status != "incomplete":
                return
            if pr in need_recog:
                self.finish(pr, "recognize", "incomplete", note, merge=True, outputs=self.recognition_outputs(pr))
            if pr in need_photos:
                self.finish(pr, "photos", "incomplete", note, merge=True)

        cm = self.start_session("glm", need, fail)
        if cm is None:
            return
        try:
            with cm as url:
                for pr in need_recog:
                    if pr.active:
                        self.recognize_part(pr, "glm", url, self.seqs("glm"))
                for pr in need_photos:
                    if pr.active:
                        self.photos_session_part(pr, "glm", url, self.seqs("glm"))
        except SV.ServerError as exc:
            self.out(f"phase 2: {exc}")
            self._server_errors["glm"] = exc        # pass before P5: not started again for the late questions
            for pr in need_recog:
                if pr.active and "ask glm" not in [s["name"] for s in pr.parts.get("recognize", [])]:
                    self.recognition_server_failed(pr, "glm", exc)
            for pr in need_photos:
                if exc.reason == "deadline" and pr.active:
                    fail(pr, "incomplete", "deadline: glm server not ready")

    # ----- phase 3: Qwen photos + layout -----------------------------------

    def layout_needed(self, pr: ProjectRun) -> int:
        """Rooms the layout asks the model about: the empty rooms (0 when the brief switches AI furnishing off) and,
        Milestone 10 (docs/milestone10.md §2.1), the furnished rooms it completes (``furnished_rooms: complete``)."""
        building = read_json(pr.out / "building_fitted.json")
        if not isinstance(building, dict):
            return 0
        mode = ((building.get("project") or {}).get("brief") or {}).get("empty_rooms", "ai")
        from wenart.furniture.layout import empty_rooms
        n = len(empty_rooms(building)) if mode == "ai" else 0
        from wenart.furniture import complete as C
        settings = C.load_settings(pr.ref.project_dir)
        return n + sum(1 for r in C.furnished_rooms(building)
                       if C.completion_skip_reason(r, settings, building) is None)

    def layout_key(self) -> str:
        """The model of the layout and the AI decor questions: the agent model in an orchestrated run (M12 §13.3:
        the layout's ``--server`` / ``--model``; the decor questions follow the layout in the same session), else
        Qwen (the M10 chain, and the fallback when the agent server does not start)."""
        return self.opts.agent_key if self.agent_on() and not self._layout_fallback else "qwen"

    def layout_fp(self, pr: ProjectRun) -> tuple[str, dict, list]:
        key = self.layout_key()
        cmd = S.layout(self.tools, pr.ref, "<server>", key)
        args = list(cmd[1:])
        args[args.index("<server>")] = f"{self.tools.model_id(key)}@{self.tools.model_revision(key)}"
        ins = ST.file_hashes([pr.out / "building_fitted.json", pr.out / "style.json",
                              pr.ref.project_dir / "brief.yaml"])         # M10: furnished_rooms keys
        return ST.fingerprint("layout", S.STAGE_VERSION["layout"], args, ins, self.code("layout")), ins, args

    def layout_reusable(self, pr: ProjectRun) -> bool:
        fp, _ins, _args = self.layout_fp(pr)
        return not self.forced("layout") and ST.reusable(self.previous(pr, "layout"), fp, pr.out)

    def stage_layout(self, pr: ProjectRun, url: Optional[str]) -> None:
        fp, ins, _args = self.layout_fp(pr)
        prev = self.previous(pr, "layout")
        if not self.forced("layout") and ST.reusable(prev, fp, pr.out):
            self.finish(pr, "layout", "reused", fingerprint=fp, inputs=ins, outputs=prev.outputs)
            return
        if url is None:
            self.finish(pr, "layout", "failed", f"server {self.layout_key()} not available", fingerprint=fp,
                        inputs=ins)
            return
        # The layout sends its calls one at a time (2 passes per room): no division by the server's sequences.
        if not self.can_start(S.est_calls(2 * pr.layout_rooms, 1)):
            self.not_started(pr, "layout")
            return
        rc = self.run_step(pr, "layout", "layout", S.layout(self.tools, pr.ref, url, self.layout_key()))
        if rc == 0:
            self.finish(pr, "layout", "ok", fingerprint=fp, inputs=ins)
        elif rc == TIMEOUT_RC:
            self.finish(pr, "layout", "incomplete", "timeout", fingerprint=fp, inputs=ins)
        elif rc == 3:
            self.finish(pr, "layout", "failed", "exit 3: the server did not answer", fingerprint=fp, inputs=ins)
        else:
            self.finish(pr, "layout", "failed", f"exit {rc}", fingerprint=fp, inputs=ins)

    def phase3(self) -> None:
        # Photos that the GLM session just completed: the terms reach the style before any decision.
        for pr in self.runs:
            if pr.active and pr.photos and pr.new_photo_answers and not pr.terms_applied and self.photos_complete(pr):
                self.apply_terms(pr, restyle=True)
        # Pending projects whose answers are all in (or whose Qwen pass is not asked): the final building now.
        need_recog = self.recognition_needs("qwen")
        for pr in self.runs:
            if pr.active and pr.pending and pr not in need_recog:
                self.finalize(pr)
                self.late_pass(pr)              # fix round after P4b: the late questions' stored answers first
        if self.layout_key() == "qwen":
            # Pass before P5: the M10 chain lays out in its Qwen session and starts no late GLM session, so a late
            # pass that session cannot complete (another model's answer is missing) ends now: its project's layout
            # rooms are counted on its final building and the session starts only when something needs it.
            for pr in self.runs:
                if pr.active and pr.late == "open" and not self.late_asks(pr, "qwen"):
                    self.late_close(pr, M10_LATE_NOTE)
        # Fix round after P4b: a late pass that still needs Qwen asks in this phase's Qwen session (started for it
        # when nothing else needs one); a project whose late pass is open gets its layout after it.
        late_qwen = self.late_needs("qwen")
        for pr in self.runs:
            if pr.active and not (pr.pending and not pr.finalized) and pr.late != "open":
                self.layout_prepare(pr)
        need_photos = [pr for pr in self.runs if pr.active and pr.photos and "qwen" in self.opts.check_models
                       and self.photo_missing(pr, "qwen")]
        need_layout = [pr for pr in self.runs if pr.active and pr.layout_rooms and not self.layout_reusable(pr)]
        # Milestone 9: the AI decor asks after the layout, in the same session (a reused layout keeps its building).
        need_decor = [pr for pr in self.runs if pr.active and not (pr.pending and not pr.finalized)
                      and pr not in need_layout and self.decor_wanted(pr)]
        # Pass before P5: never while a late pass is open: its project's layout rooms are not counted yet (its layout
        # follows the late session; P4b review: the late GLM session ran here, then the layout failed without a
        # server).
        if not need_photos and not need_layout and not need_recog and not need_decor and not late_qwen \
                and not any(pr.active and pr.late == "open" for pr in self.runs):
            self.out("phase 3: no project needs Qwen recognition answers, a layout, a Qwen photo answer or decor "
                     "answers: no server")
            for pr in self.runs:
                if pr.active and pr.layout_rooms:
                    self.stage_layout(pr, None)
                if pr.active:
                    self.stage_decor_ask(pr, None)
                self.photos_finish(pr)
            return
        # Milestone 12 (§13.3): in an orchestrated run the layout and the decor questions use the agent model, on the
        # agent session that stays open until the final check (phase 12); Qwen keeps the recognition and the photos.
        agent_layout = self.layout_key() != "qwen"
        later = [] if agent_layout else need_layout + need_decor
        need = need_recog + [pr for pr in need_photos + later if pr not in need_recog]
        need += [pr for pr in late_qwen if pr not in need]

        def fail(pr, status, note):
            if pr in need_recog and not pr.finalized:
                self.finish(pr, "recognize", status if status == "incomplete" else "warning", note, merge=True,
                            outputs=self.recognition_outputs(pr))
            if pr in need_layout and not agent_layout:
                self.finish(pr, "layout", status, note)
            elif status == "incomplete" and pr in need_photos:
                self.finish(pr, "photos", "incomplete", note, merge=True)
            if pr in need_decor and "decor_ask" not in pr.records and not agent_layout:
                self.finish(pr, "decor_ask", "warning", f"{note}: rule decor")
            if pr in late_qwen:                 # fix round after P4b: the late questions stay unanswered
                self.late_close(pr, note)

        def layout_and_decor(url: Optional[str]) -> None:
            for pr in self.runs:
                if pr.active and pr.layout_rooms:
                    self.stage_layout(pr, url)
                if pr.active and not (pr.pending and not pr.finalized):
                    self.stage_decor_ask(pr, url)

        cm = self.start_session("qwen", need, fail) if need else None
        if cm is not None:
            try:
                with cm as url:
                    for pr in need_recog:
                        if pr.active:
                            self.recognize_part(pr, "qwen", url, self.seqs("qwen"))
                        self.finalize(pr)
                        self.late_pass(pr, "qwen", url)       # fix round after P4b: the late questions
                        if pr.active and pr.late != "open":
                            self.layout_prepare(pr)
                    for pr in late_qwen:
                        # fix round after P4b: projects finalized before the session whose late pass needs Qwen
                        if self.late_asks(pr, "qwen"):
                            self.recognize_part(pr, "qwen", url, self.seqs("qwen"), late=True)
                            self.late_close(pr)
                    if not agent_layout:
                        # The M10 chain lays out in this session: no second GLM session for the late questions.
                        for pr in self.runs:
                            self.late_close(pr, M10_LATE_NOTE)
                            if pr.active and pr.late == "done":
                                self.layout_prepare(pr)
                    for pr in need_photos:
                        if pr.active:
                            self.photos_session_part(pr, "qwen", url, self.seqs("qwen"))
                    for pr in self.runs:
                        if pr.active and pr.photos and pr.new_photo_answers and not pr.terms_applied \
                                and self.photos_complete(pr):
                            self.apply_terms(pr, restyle=True)
                    if not agent_layout:
                        layout_and_decor(url)
            except SV.ServerError as exc:
                self.out(f"phase 3: {exc}")
                self._server_errors["qwen"] = exc   # pass before P5: not started again for the late questions
                status = "incomplete" if exc.reason == "deadline" else "failed"
                for pr in need_recog:
                    if pr.active and not pr.finalized and \
                            "ask qwen" not in [s["name"] for s in pr.parts.get("recognize", [])]:
                        self.recognition_server_failed(pr, "qwen", exc)
                for pr in ([] if agent_layout else need_layout):
                    if pr.active and "layout" not in pr.records:
                        self.finish(pr, "layout", status, f"server qwen: {exc.reason}")
                for pr in ([] if agent_layout else need_decor):
                    if pr.active and "decor_ask" not in pr.records:
                        self.finish(pr, "decor_ask", "warning", f"server qwen: {exc.reason}: rule decor")
        if agent_layout:
            self.late_sessions()                # fix round after P4b: GLM (or Qwen) for the late questions
            self.agent_layout_session(layout_and_decor)
        for pr in self.runs:
            if pr.late == "open":               # fix round after P4b: no session answered them
                self.late_close(pr, "no session for them")
                if pr.active:
                    self.layout_prepare(pr)
            # Questions without a Qwen session (a server error): the final building with the answers there are.
            if pr.active and pr.pending and not pr.finalized:
                self.finalize(pr)
                if pr.active:
                    self.layout_prepare(pr)
            if pr.active and pr.layout_rooms and "layout" not in pr.records:
                self.stage_layout(pr, None)
            if pr.active and not (pr.pending and not pr.finalized) and "decor_ask" not in pr.records:
                self.stage_decor_ask(pr, None)
            self.photos_finish(pr)

    def decor_wanted(self, pr: ProjectRun) -> bool:
        """The AI decor needs the server: rooms to ask about and no reusable answers (the layout runs first)."""
        self.decor_prepare(pr)
        return bool(pr.decor_rooms) and "decor_ask" not in pr.records and not self.decor_ask_reusable(pr)

    def layout_prepare(self, pr: ProjectRun) -> None:
        """The rooms the layout furnishes, or the layout skipped (``no empty or completable room``, M10); once per project."""
        if "layout" in pr.records or pr.layout_rooms:
            return
        pr.layout_rooms = self.layout_needed(pr)
        if not pr.layout_rooms:
            self.skip(pr, "layout", "no empty or completable room")

    # ----- Milestone 9: the AI decor's questions (docs/milestone9.md §4) ---------------------------------------

    def decor_source(self, pr: ProjectRun) -> Path:
        """The building the decor reads: the layout's when it furnished rooms in this run (or reused one), else the
        fitted one (as the decor stage of phase 4)."""
        furnished = self.status_of(pr, "layout") in ("ok", "reused") or (
            pr.layout_rooms and (pr.out / "building_furnished.json").is_file() and self.layout_reusable(pr))
        return pr.out / ("building_furnished.json" if furnished else "building_fitted.json")

    def decor_rooms_needed(self, pr: ProjectRun) -> int:
        """Rooms the AI decor asks about (0: brief decor off or rules, no furnished room with a slot)."""
        building = read_json(self.decor_source(pr))
        if not isinstance(building, dict):
            return 0
        from wenart.furniture import decor_ai as DA
        if DA.decor_mode(building) != "ai":
            return 0
        style = read_json(pr.out / "style.json")
        try:
            return len(DA.room_questions(building, DA.style_text_of(style, building)))
        except Exception as exc:  # noqa: BLE001 - a broken building: the decor stage says why
            self.out(f"{pr.name} decor questions not counted: {type(exc).__name__}: {exc}")
            return 0

    def decor_ask_fp(self, pr: ProjectRun) -> tuple[str, dict, list]:
        src = self.decor_source(pr)
        key = self.layout_key()
        cmd = S.decor_ask(self.tools, pr.ref, src.name == "building_furnished.json", "<server>", key)
        args = list(cmd[1:])
        args[args.index("<server>")] = f"{self.tools.model_id(key)}@{self.tools.model_revision(key)}"
        ins = ST.file_hashes([src, pr.out / "style.json"])
        return ST.fingerprint("decor_ask", S.STAGE_VERSION["decor_ask"], args, ins, self.code("decor_ask")), ins, args

    def decor_ask_reusable(self, pr: ProjectRun) -> bool:
        fp, _ins, _args = self.decor_ask_fp(pr)
        return not self.forced("decor_ask") and ST.reusable(self.previous(pr, "decor_ask"), fp, pr.out)

    def decor_prepare(self, pr: ProjectRun) -> None:
        """Count the rooms the AI decor asks about; skipped (``no decor questions``) when there is none."""
        if "decor_ask" in pr.records or pr.decor_rooms is not None:
            return
        pr.decor_rooms = self.decor_rooms_needed(pr)
        if not pr.decor_rooms:
            self.skip(pr, "decor_ask", "no decor questions")

    def stage_decor_ask(self, pr: ProjectRun, url: Optional[str]) -> None:
        """The AI decor's two passes per room (``decor_ai ask``); without a server the stage is a warning and the
        decor stage falls back to the rules for the rooms without answers (never silently)."""
        self.decor_prepare(pr)
        if not pr.decor_rooms or "decor_ask" in pr.records:
            return
        fp, ins, _args = self.decor_ask_fp(pr)
        prev = self.previous(pr, "decor_ask")
        if not self.forced("decor_ask") and ST.reusable(prev, fp, pr.out):
            self.finish(pr, "decor_ask", "reused", fingerprint=fp, inputs=ins, outputs=prev.outputs)
            return
        if url is None:
            self.finish(pr, "decor_ask", "warning", f"server {self.layout_key()} not available: rule decor",
                        inputs=ins)
            return
        if not self.can_start(S.est_calls(2 * pr.decor_rooms, 1)):
            self.not_started(pr, "decor_ask")
            return
        src = self.decor_source(pr)
        # 27 Oct 2026 (lesson UL42): what good photos of each space in the project's style show (recipes.json), read
        # with this server before the questions that carry it; a failure leaves the built-in recipes
        rrc = self.run_step(pr, "decor_ask", "recipes",
                            S.recipes(self.tools, pr.ref, src.name == "building_furnished.json", url, self.layout_key()))
        if rrc != 0:
            self.out(f"{pr.name} recipes: exit {rrc}: the decor uses the built-in recipes")
        rc = self.run_step(pr, "decor_ask", "decor_ask",
                           S.decor_ask(self.tools, pr.ref, src.name == "building_furnished.json", url,
                                       self.layout_key()))
        if rc == 0:
            self.finish(pr, "decor_ask", "ok", fingerprint=fp, inputs=ins)
        elif rc == TIMEOUT_RC:
            self.finish(pr, "decor_ask", "incomplete", "timeout", fingerprint=fp, inputs=ins)
        elif rc == 3:
            self.finish(pr, "decor_ask", "warning", "exit 3: some calls did not reach the server: rule decor there",
                        inputs=ins)
        else:
            self.finish(pr, "decor_ask", "warning", f"exit {rc}: rule decor", inputs=ins)

    # ----- phase 4: CPU ----------------------------------------------------

    def phase4(self) -> None:
        for pr in self.runs:
            if not pr.active:
                continue
            self.simple_stage(pr, "assets", [("assets", S.assets(self.tools, pr.ref), None)])
            furnished = self.status_of(pr, "layout") in ("ok", "reused")
            src = pr.out / ("building_furnished.json" if furnished else "building_fitted.json")
            # Milestone 9: the AI decor's answers (the rules per room without them) and the style text it asked with.
            self.fp_stage(pr, "decor", S.decor(self.tools, pr.ref, furnished),
                          [src, pr.out / "style.json", pr.out / S.DECOR_ANSWERS, pr.out / "recipes.json"])
            if not pr.active:
                continue
            if self.agent_on() and (pr.out / OVERRIDES_REL).is_file():
                # Milestone 11: a resumed orchestrated run replays the accepted edits of the earlier run.
                self.stage_agent_apply(pr)
            self.stage_refit(pr)
        if self.opts.ab_phase == "judge":
            return
        for pr in self.ab_runs:
            if not pr.ab_active or not pr.controls_needed:
                continue
            if pr.full and self.status_of(pr, "style") not in ST.GOING_ON:
                pr.ab_dropped = "the project has no style"
                self.finish(pr, "ab_m5", "failed", "dropped from the A/B: the project has no style.json", outputs=[])
                continue
            self.simple_stage(pr, "ab_m5", [("ab-m5", S.ab_m5(self.tools, pr.ref), None)])
            if self.status_of(pr, "ab_m5") != "ok":
                pr.ab_dropped = "ab_m5 failed"

    def stage_refit(self, pr: ProjectRun) -> ST.StageRecord:
        """Stage refit (Milestone 10: the locked check against the pipeline's building and the layout's
        completion.json); Milestone 11: from ``building_agent.json`` once ``agent_apply`` wrote it in an orchestrated
        run (``refit_source``)."""
        furnished = self.status_of(pr, "layout") in ("ok", "reused")
        completion = furnished and (pr.out / "completion.json").is_file()
        source = self.refit_source(pr)
        return self.fp_stage(pr, "refit", S.refit(self.tools, pr.ref, completion, source),
                             [pr.out / source, pr.out / "style.json", self.repo_root / S.CATALOG,
                              self.repo_root / S.CATALOG_OBJAVERSE, self.repo_root / S.CATALOG_LIBRARY,
                              pr.out / "building.json"] + ([pr.out / "completion.json"] if completion else []))

    # ----- Milestone 11: the AI orchestrator (docs/milestone11.md §2, §8, §11, §17.3) ------------------------

    def agent_on(self) -> bool:
        """An orchestrated run (the smoke profile always keeps the M10 chain: its fake server cannot plan)."""
        return bool(self.opts.orchestrator) and not self.opts.smoke

    def check_keys(self) -> list:
        """The model keys of the final check: the agent model alone in an orchestrated run (D8: one pass, checked by
        the object-index code check of combine), else ``CHECK_MODELS``."""
        return [self.opts.agent_key] if self.agent_on() else list(self.opts.check_models)

    def check_env(self) -> Optional[dict]:
        """``CHECK_MODELS`` for combine and calibrate in an orchestrated run (the job exports ``qwen glm``)."""
        return {"CHECK_MODELS": " ".join(self.check_keys())} if self.agent_on() else None

    def refit_source(self, pr: ProjectRun) -> str:
        if self.agent_on() and self.status_of(pr, "agent_apply") in ("ok", "reused") \
                and (pr.out / S.AGENT_BUILDING).is_file():
            return S.AGENT_BUILDING
        return S.DECOR_BUILDING

    def stage_agent_apply(self, pr: ProjectRun) -> ST.StageRecord:
        return self.fp_stage(pr, "agent_apply", S.agent_apply(self.tools, pr.ref),
                             [pr.out / S.DECOR_BUILDING, pr.out / OVERRIDES_REL])

    def stage_agent_previews(self, pr: ProjectRun, cameras: Optional[list] = None) -> str:
        """The round previews (960x540, 32 samples) of ``cameras`` (all for None) into ``agent/previews``; its
        status (a failure is a warning: the loop stops, the final chain goes on)."""
        n = len(cameras) if cameras else (pr.views or self.scene_views(pr))
        if not self.can_start(S.est_previews(n)):
            self.not_started(pr, "agent_previews", "agent previews")
            return "incomplete"
        rc = self.run_step(pr, "agent_previews", "previews", S.agent_previews(self.tools, pr.ref, cameras))
        status, note = self.render_status(rc, pr.out / S.PREVIEW_DIR / "render_manifest.json")
        status = "warning" if status == "failed" else status
        what = f"{len(cameras)} view(s)" if cameras else "all views"
        self.finish(pr, "agent_previews", status, f"{what}{': ' + note if note else ''}")
        return status

    def agent_sleep_mode(self) -> bool:
        """Sleep the agent server for the gate and the polish: ``WENART_AGENT_SLEEP`` on / off, else (auto) when the
        GPU has less than 80 GB (§11: on 96 GB the agent server (0.55) and the polish fit side by side)."""
        mode = os.environ.get(AGENT_SLEEP_ENV, "auto").strip().lower()
        if mode in ("on", "1", "true", "yes"):
            return True
        if mode in ("off", "0", "false", "no") or self.opts.vlm_url:
            return False
        mem = self.gpu_info().get("memory_mib") or 0
        return 0 < mem < SV.VRAM_LARGE_MIB

    def agent_server(self, url: Optional[str], action: str) -> bool:
        if url is None or not self.agent_sleep_mode():
            return False
        ok = bool(self.server_control(url, action))
        self.out(f"agent server {action}: {'ok' if ok else 'no answer (it keeps its VRAM)'}")
        return ok

    def make_agent_model(self, url: str, pr: ProjectRun):
        """The agent model client of the served key. Fix round after P3 (16-17 Oct 2026): it gets the served key's
        context (``--max-model-len`` of its ``server_flags``, ``model.max_model_len_of``, default 32768), which the
        loop budgets every planner prompt against (P3: the building session passed 32,768 tokens); a dotted key
        (``bakeoff.<name>``) is read as the nested entry (``servers.model_entry``), as the server starts it."""
        if self.agent_model_factory is not None:
            return self.agent_model_factory(url, pr)
        from wenart.agent.model import AgentModel, max_model_len_of
        m = SV.model_entry(self.models, self.opts.agent_key) or {}
        # 29 Oct 2026 (user: "make the pod use the GPU fully"): the client sends independent calls up to the
        # server's sequences (model.map_calls)
        return AgentModel(url, str(m.get("id") or self.opts.agent_key), str(m.get("revision") or ""),
                          max_model_len=max_model_len_of(m), parallel=self.seqs(self.opts.agent_key))

    def final_estimate(self, pr: ProjectRun) -> float:
        """Seconds the final stages of ``pr`` need: the loop stops when they would not fit before the deadline - 20
        min (§8). Milestone 12 (B6: real03 run 3 estimated 34.7 min, took 19.8): from the round-0 previews measured on
        this pod (``stages.est_final_measured``: the final render scales with the preview seconds per view, the check
        with the critic's measured call seconds); without a measurement (a resumed run that reused its previews) the
        M11 estimate (``stages.est_final`` / GPU speed)."""
        views = pr.views or self.scene_views(pr)
        seqs = self.seqs(self.opts.agent_key)
        r0 = pr.round0 or {}
        if r0.get("previews_s") and r0.get("views"):
            return S.est_final_measured(views, float(r0["previews_s"]), int(r0["views"]), seqs=seqs,
                                        polish=self.polish_on(pr), gpu_speed=self.gpu_speed(),
                                        critic_call_s=self.critic_call_seconds(pr))
        return S.est_final(views, seqs, self.polish_on(pr)) / self.gpu_speed()

    @staticmethod
    def critic_call_seconds(pr: ProjectRun) -> Optional[float]:
        """Mean seconds of the agent model's successful vision calls of this project (None before the first)."""
        calls = [c for c in getattr(pr.agent_model, "calls", None) or []
                 if c.get("kind") == "critic" and not c.get("error") and c.get("seconds")]
        return sum(float(c["seconds"]) for c in calls) / len(calls) if calls else None

    # ----- Milestone 12: one agent session from the layout to the final check ------------------------------

    def open_agent_session(self, need: list, on_fail: Callable[[ProjectRun, str, str], None]) -> Optional[str]:
        """The agent server's URL: the open session (phase 3 started it for the layout), else a new one that stays
        open until ``close_agent_session`` (the end of phase 12). None when the deadline leaves no time for the
        start; ``ServerError`` when the server does not start."""
        if self._agent_url is not None:
            return self._agent_url
        if self._agent_error is not None:          # it failed in phase 3: not started twice
            raise self._agent_error
        cm = self.start_session(self.opts.agent_key, need, on_fail)
        if cm is None:
            return None
        stack = ExitStack()
        try:
            url = stack.enter_context(cm)
        except BaseException:
            stack.close()
            raise
        self._agent_stack, self._agent_url = stack, url
        return url

    def close_agent_session(self) -> None:
        stack, self._agent_stack, self._agent_url = self._agent_stack, None, None
        if stack is not None:
            stack.close()

    def agent_layout_session(self, layout_and_decor: Callable[[Optional[str]], None]) -> None:
        """Phase 3 of an orchestrated run: the layout and the decor questions on the agent server (the session stays
        open for phase 12, so the server starts once)."""
        for pr in self.runs:                    # questions without a Qwen session: the final building first
            if pr.active and pr.pending and not pr.finalized:
                self.finalize(pr)
                if pr.active:
                    self.layout_prepare(pr)
        need = [pr for pr in self.runs if pr.active and ((pr.layout_rooms and "layout" not in pr.records
                                                          and not self.layout_reusable(pr))
                                                         or (not (pr.pending and not pr.finalized)
                                                             and "decor_ask" not in pr.records
                                                             and self.decor_wanted(pr)))]
        if not need:
            return
        key = self.opts.agent_key

        def fail(pr, status, note):
            if pr.layout_rooms and "layout" not in pr.records:
                self.finish(pr, "layout", status, note)
            if "decor_ask" not in pr.records:
                self.finish(pr, "decor_ask", "warning", f"{note}: rule decor")

        try:
            url = self.open_agent_session(need, fail)
        except SV.ServerError as exc:
            self.out(f"phase 3: {exc}")
            self._agent_error = exc
            if exc.reason == "deadline":
                for pr in need:
                    if pr.active:
                        fail(pr, "incomplete", f"server {key}: {exc.reason}")
                return
            # the agent server does not start: the layout and the decor questions on Qwen (the M10 chain); phase 12
            # then leaves the M10 result without agent rounds
            self._layout_fallback = True
            self.out(f"phase 3: the layout falls back to qwen (server {key}: {exc.reason})")
            cm = self.start_session("qwen", need, fail)
            if cm is None:
                return
            try:
                with cm as qurl:
                    layout_and_decor(qurl)
            except SV.ServerError as exc2:
                for pr in need:
                    if pr.active:
                        fail(pr, "incomplete" if exc2.reason == "deadline" else "failed",
                             f"server qwen: {exc2.reason}")
            return
        if url is not None:
            layout_and_decor(url)

    def phase_agent(self) -> None:
        """Milestone 11 (§8): one agent server session for every project: round 0 (build + previews), the rounds
        (``wenart.agent.loop.AgentLoop``), then the final chain on the same session (phases 5-8: final renders,
        gate, polish, detect, expected, the one-pass check) and the final round for critical findings. Milestone 12:
        the session phase 3 opened for the layout is used (no second start); it is closed at the end."""
        bases = [pr for pr in self.runs if pr.active and pr.base is None]
        key = self.opts.agent_key

        def fail(pr, status, note):
            self.finish(pr, "agent", "incomplete" if status == "incomplete" else "warning",
                        f"{note}: the M10 result without agent rounds", outputs=[])

        try:
            try:
                url = self.open_agent_session(bases, fail) if bases else None
            except SV.ServerError as exc:
                self.out(f"agent phase: {exc}")
                for pr in bases:
                    if "agent" not in pr.records:
                        fail(pr, "incomplete" if exc.reason == "deadline" else "warning",
                             f"server {key}: {exc.reason}")
                url = None
            if url is None:
                self.close_agent_session()
                self.final_chain(None)
                return
            for pr in bases:
                if pr.active:
                    self.agent_project(pr, url)
            self.final_chain(url)
        finally:
            self.close_agent_session()

    def agent_project(self, pr: ProjectRun, url: str) -> None:
        """Round 0 (the scene and the previews of every view), then the loop (``AgentLoop.run``). 25 Oct 2026: the
        AI architect answers the architect's open questions first (``architect_round``), so round 0 builds them."""
        from wenart.agent.loop import AgentLoop
        self.architect_round(pr, url)
        self.stage_build(pr)
        if not pr.active or self.status_of(pr, "build") != "ok":
            self.finish(pr, "agent", "warning", "no scene: no agent rounds", outputs=[])
            return
        # 26 Oct 2026: the AI architect decides on the model it saw, then Argus, the auditor, on everything it found
        # (its dry re-checks carry the architect's decisions); the scene is built again once with both
        looked = self.architect_look(pr, url)
        audited = self.argus_look(pr, url)
        if looked or audited:
            self.stage_build(pr)
            if not pr.active or self.status_of(pr, "build") != "ok":
                self.finish(pr, "agent", "warning", "no scene after the architect's and Argus's decisions: no agent "
                            "rounds", outputs=[])
                return
        pr.views = self.scene_views(pr)
        previews_status = self.stage_agent_previews(pr)
        if previews_status not in ("ok", "warning") or \
                not (pr.out / S.PREVIEW_DIR / "render_manifest.json").is_file():
            self.finish(pr, "agent", "warning", "no previews: no agent rounds", outputs=[])
            return
        # M12 (B6): round 0 measured on this pod -> the final-stage estimate
        steps = pr.parts.get("agent_previews") or []
        builds = pr.parts.get("build") or []
        if previews_status == "ok" and steps:
            pr.round0 = {"previews_s": float(steps[-1]["seconds"]), "views": pr.views,
                         "build_s": float(builds[-1]["seconds"]) if builds else None}
            self.out(f"{pr.name} round 0 measured: {pr.views} preview(s) in {pr.round0['previews_s']:.0f} s")
        kwargs = dict(self.agent_loop_kwargs)
        kwargs.setdefault("workers", self.seqs(self.opts.agent_key))     # M12: parallel room sessions
        # 2 Nov 2026 (user OK: "implement the optimizations 1-3"): a round removing fewer than MIN_ROUND_REMOVED
        # findings is the last regular round (WENART_AGENT_MIN_REMOVED overrides; 0 turns the stop off)
        from wenart.agent import loop as _LP
        kwargs.setdefault("min_removed", int(os.environ.get("WENART_AGENT_MIN_REMOVED", _LP.MIN_ROUND_REMOVED)))
        pr.agent_model = self.make_agent_model(url, pr)
        loop = AgentLoop(pr.out, pr.agent_model,
                         rerun=lambda stage, views, rnd, final: self.agent_rerun(pr, stage, views, rnd, final),
                         clock=self.clock, deadline=self.deadline, final_estimate=lambda: self.final_estimate(pr),
                         reserve_s=lambda: self.big_loop_reserve(pr),
                         max_rounds=self.opts.agent_rounds, out=self.out, project=pr.name, **kwargs)
        t0 = self.now()
        try:
            summary = loop.run()
        except Exception as exc:  # noqa: BLE001 - the agent never stops the project: the M10 result stands
            self.finish(pr, "agent", "warning", f"the loop stopped: {type(exc).__name__}: {exc}", outputs=[])
            return
        pr.agent_loop = loop
        pr.parts.setdefault("agent", []).append({"name": "rounds", "rc": 0, "seconds": round(self.now() - t0, 2)})
        stop = (summary.get("stop") or {}).get("reason")
        from wenart.agent.loop import STOPS
        # Milestone 13 (K4): "findings removed" is the metric, not "edits accepted" (CLAUDE.md evidence rules). Fix
        # round after P3 (16-17 Oct 2026): summary["findings_removed"] is the measured number (the next round's
        # critics); the dry re-checks' sum is only a prediction and is named as such.
        # Integration of the fix round after P5: the prediction of the same (measured) rounds, the new findings and
        # the net (gone - new), as the stop note and the final report
        # Fix round after P6a (module docstring): the loop's wording (the final round rewrites the note with it)
        from wenart.agent.loop import stage_note
        self.finish(pr, "agent", "ok", stage_note(summary, STOPS.get(stop, stop)))

    def project_brief(self, pr: ProjectRun) -> Optional[dict]:
        try:
            from wenart.brief import load_brief
            return load_brief(pr.ref.project_dir)
        except Exception:  # noqa: BLE001 - the brief's defaults then
            return None

    def architect_look(self, pr: ProjectRun, url: str) -> bool:
        """26 Oct 2026 (user: "make the AI architect a lot more smart and let it take decisions more"): after the
        first build, the model's labelled top-down view of every floor (``topdown``) goes to the AI architect with the
        floor's open questions, the architect's major default decisions and the actions it may take of its own
        (``wenart.agent.architect_ai.look``); code checks every decision. True when it accepted one (the scene is
        built again). Never fatal. ``WENART_ARCHITECT_AI=0`` or ``WENART_ARCHITECT_LOOK=0`` skips it."""
        if os.environ.get("WENART_ARCHITECT_AI", "1") == "0" or os.environ.get("WENART_ARCHITECT_LOOK", "1") == "0" \
                or not (pr.out / "building_final.json").is_file():
            return False
        from wenart.agent import architect_ai as AI
        if not self.reserve_ok(pr, 1, "architect look", say=True):
            return False
        rc = self.run_step(pr, "agent", "topdown", S.topdown(self.tools, pr.ref))
        if rc != 0:
            self.out(f"{pr.name} topdown for the architect: exit {rc} (it decides from the facts only)")
        t0 = self.now()
        try:
            model = pr.agent_model or self.make_agent_model(url, pr)
            rec = AI.look(pr.out, model, brief=self.project_brief(pr), out=self.out,
                          time_ok=lambda: self.reserve_ok(pr, 1))
        except Exception as exc:  # noqa: BLE001 - the plan stands as the architect's defaults left it
            self.out(f"{pr.name} architect look: {type(exc).__name__}: {exc}")
            return False
        pr.parts.setdefault("agent", []).append({"name": "architect_look", "rc": 0,
                                                 "seconds": round(self.now() - t0, 2)})
        self.out(f"{pr.name} architect look: {rec['accepted']} decision(s) carried out of {rec['asked']} question(s) "
                 f"and {rec['decisions']} decision(s) of its own ({rec['confirmed']} default(s) confirmed, "
                 f"{rec['refused']} refused)")
        return rec["accepted"] > 0

    def argus_look(self, pr: ProjectRun, url: str) -> bool:
        """26 Oct 2026 (user: "we need a big smart auditor to check everything in the project ... use open weight AI
        models for this auditor, it needs to be smart, it needs to solve the problems even without me telling it"):
        after the first build, Argus (``wenart.audit.argus_ai.investigate``) runs its code lines on every record of the
        project, the agent model triages every finding, looks for what no line found, and takes the
        architect actions code accepts (each re-checked: its target finding gone, nothing new broken). True when it
        accepted one (the scene is built again). Never fatal. ``WENART_ARGUS_AI=0`` skips it."""
        if os.environ.get("WENART_ARGUS_AI", "1") == "0" or not (pr.out / "building_final.json").is_file():
            return False
        from wenart.audit import argus_ai as AX
        if not self.reserve_ok(pr, 1, "Argus", say=True):
            return False
        t0 = self.now()
        try:
            model = pr.agent_model or self.make_agent_model(url, pr)
            rec = AX.investigate(pr.out, model, brief=self.project_brief(pr), results=self.results, out=self.out,
                                 time_ok=lambda: self.reserve_ok(pr, 1))
        except Exception as exc:  # noqa: BLE001 - the run goes on with what the architect decided
            self.out(f"{pr.name} Argus: {type(exc).__name__}: {exc}")
            return False
        pr.parts.setdefault("agent", []).append({"name": "argus", "rc": 0, "seconds": round(self.now() - t0, 2)})
        self.out(f"{pr.name} Argus: score {rec['score_before']}; {rec['triaged']} finding(s) triaged, "
                 f"{len(rec['findings'])} new, {rec['accepted']} decision(s) carried out of {len(rec['decisions'])}, "
                 f"{len(rec['work'])} handed to the agent, {len(rec['guards'])} rule(s) proposed")
        return rec["accepted"] > 0

    def argus_cycle(self, pr: ProjectRun, url: str, cycle: int) -> None:
        """26 Oct 2026: Argus AI on the current state before a big-loop cycle (``argus_ai.investigate`` without the
        documents line): its triage of what is open now, its own tool calls for the cycle's round and its architect
        decisions (carried out by the round's re-build). Never fatal; ``WENART_ARGUS_AI=0`` skips it."""
        if os.environ.get("WENART_ARGUS_AI", "1") == "0" or not self.can_start(S.EST_BUILD_S * 2):
            return
        from wenart.audit import argus_ai as AX
        if not argus_cycle_fits(pr.agent_loop, AX.CYCLE_BUDGET_S):
            # 27 Oct 2026 (pod run 091638: the cycle look used its budget, then the round stopped at the deadline)
            self.out(f"{pr.name} Argus cycle {cycle}: skipped: no time for the cycle's round after Argus's look")
            return
        try:
            model = pr.agent_model or self.make_agent_model(url, pr)
            rec = AX.investigate(pr.out, model, brief=self.project_brief(pr), results=self.results, out=self.out,
                                 time_ok=lambda: self.can_start(S.EST_BUILD_S * 2), documents=False)
        except Exception as exc:  # noqa: BLE001 - the cycle goes on with the agent's own work
            self.out(f"{pr.name} Argus cycle {cycle}: {type(exc).__name__}: {exc}")
            return
        self.out(f"{pr.name} Argus cycle {cycle}: score {rec['score_before']}; {len(rec.get('actions') or [])} own "
                 f"edit(s) for the round, {rec['accepted']} decision(s) carried out, {len(rec['work'])} handed on")

    def argus_final(self, url: Optional[str]) -> None:
        """26 Oct 2026: Argus's last word on every project of the run: its code lines and report
        (``orchestrator/argus.md``), and, while time is left, Argus AI's triage and discovery of what is still open
        (no actions: nothing is built after it; its findings, rules and disputes go to the report and, once the run is
        collected, to the problem log). Never fatal."""
        from wenart.audit import argus_ai as AX
        from wenart.audit import inputs as AI_
        from wenart.audit import report as AR
        for pr in [p for p in self.runs if p.active and (p.out / "building_final.json").is_file()]:
            try:
                if url is not None and os.environ.get("WENART_ARGUS_AI", "1") != "0" and self.can_start(600):
                    model = pr.agent_model or self.make_agent_model(url, pr)
                    AX.investigate(pr.out, model, brief=self.project_brief(pr), results=self.results, out=self.out,
                                   time_ok=lambda: self.can_start(300), act_on=False)
                inp = AI_.pod(pr.out, self.results)
                rep = AR.run(inp)
                AR.write(rep, AR.out_dir(inp), AR.prevention(rep))
                sev = rep["severity"]
                self.out(f"{pr.name} Argus final: score {rep['score']}; {sev['critical']} critical, {sev['major']} "
                         f"major, {sev['minor']} minor")
            except Exception as exc:  # noqa: BLE001 - the audit is a record, never a stop
                self.out(f"{pr.name} Argus final: {type(exc).__name__}: {exc}")

    def architect_round(self, pr: ProjectRun, url: str) -> None:
        """25 Oct 2026 (user: "ai on the pod needs to be clever and able to answer the questions and make
        modifications accordingly"): the architect's open questions about ``building_final.json`` go to the agent
        model (``wenart.agent.architect_ai``); the answers code accepted are written beside the building, where the
        build reads them (``architect_actions.answers_for_build``). Never fatal: a failure leaves the questions open
        for the user. ``WENART_ARCHITECT_AI=0`` skips it."""
        if os.environ.get("WENART_ARCHITECT_AI", "1") == "0" or not (pr.out / "building_final.json").is_file():
            return
        from wenart.agent import architect_ai as AI
        if not self.reserve_ok(pr, 1, "architect AI", say=True):
            return
        brief = self.project_brief(pr)
        t0 = self.now()
        try:
            model = pr.agent_model or self.make_agent_model(url, pr)
            rec = AI.answer_open(pr.out, model, brief=brief, out=self.out,
                                 time_ok=lambda: self.reserve_ok(pr, 1))
        except Exception as exc:  # noqa: BLE001 - the questions stay open for the user
            self.out(f"{pr.name} architect AI: {type(exc).__name__}: {exc}")
            return
        pr.parts.setdefault("agent", []).append({"name": "architect", "rc": 0, "seconds": round(self.now() - t0, 2)})
        self.out(f"{pr.name} architect AI: {rec['accepted']} of {rec['asked']} open question(s) answered "
                 f"({rec['refused']} refused, {rec['ask_user']} left for the user)")
        # 25 Oct 2026: the user's lessons that no rule checks yet, judged by the AI on this building (never fatal)
        try:
            from wenart.agent import lessons as LS
            LS.review_lessons(pr.out, model, out=self.out, architect=rec.get("review"))
        except Exception as exc:  # noqa: BLE001 - the lessons stay unchecked this run
            self.out(f"{pr.name} architect lessons: {type(exc).__name__}: {exc}")

    def agent_note_after_final(self, pr: ProjectRun, note: Optional[str]) -> None:
        """Fix round after P6a (module docstring): the agent stage record of ``pr`` gets ``note`` (the loop's
        ``stage_note`` after the final round); its status, steps and seconds stay as recorded. Nothing without a
        note or a record."""
        rec = pr.records.get("agent") or ST.read_record(pr.out, "agent")
        if rec is None or not note:
            return
        rec = replace(rec, note=self.private_note(pr, note))
        pr.records["agent"] = rec
        ST.write_record(pr.out, rec)

    def rollback_round(self, pr: ProjectRun, round_no: Optional[int], why: str) -> int:
        """The accepted edits of ``round_no`` (every round when None) are taken back (a refit that refuses them would
        fail the project)."""
        from wenart.agent import overrides as OV
        ov = OV.Overrides(pr.out)
        n = 0
        for e in ov.edits:
            if (round_no is None or int(e.get("round") or 0) == int(round_no)) and (e.get("result") or {}).get("accepted"):
                e["result"].update(accepted=False, rolled_back=why)
                n += 1
        if n:
            ov.save()
        return n

    def rollback_locked(self, pr: ProjectRun, round_no: int) -> int:
        """The accepted edits (of any round; ``round_no`` is the current one) that the refit's locked check would refuse (``wenart.furniture.locked``, run on
        ``building_agent.json`` against ``building.json`` as the refit does) are rolled back; returns their number."""
        from wenart.agent import overrides as OV
        from wenart.furniture import locked
        agent_b, source = read_json(pr.out / S.AGENT_BUILDING), read_json(pr.out / "building.json")
        if not agent_b or not source:
            return 0
        completion = read_json(pr.out / "completion.json")
        try:
            problems, notes = locked.check_with_notes(source, agent_b, locked.mode_of(completion),
                                                      keep_rooms=locked.keep_rooms_of(completion))
        except Exception:  # noqa: BLE001 - the refit reports it
            return 0
        for note in notes:                       # round D1 (nothing silent): the acceptances go to the job log
            self.out(f"{pr.name}: locked check note: {note}")
        if not problems:
            return 0
        text = " ".join(problems)
        ov = OV.Overrides(pr.out)
        n = 0
        for e in ov.edits:
            res = e.get("result") or {}
            if not res.get("accepted"):         # pod G2c: the refused edit may be of an earlier round
                continue
            ids = {str(x) for x in [(e.get("args") or {}).get("piece_id"), (e.get("args") or {}).get("room_id"),
                                    *(res.get("changed_ids") or [])] if x}
            if any(i in text for i in ids):
                res.update(accepted=False, rolled_back="locked check: " + "; ".join(
                    p for p in problems if any(i in p for i in ids))[:500])
                n += 1
        if n:
            ov.save()
        return n

    def agent_rerun(self, pr: ProjectRun, stage: str, views: list, round_no: int, final: bool) -> dict:
        """The re-run of the router (§8 step 4): every routed stage of M11 restarts at ``agent_apply`` (``layout``
        too: ``relayout_room`` is done by the layout engine inside ``edit_ops``, the layout's VLM session is over;
        ``build``: the camera, material and exterior overrides reach the build through ``building_agent.json`` and
        refit), then refit, build and the changed views (previews, or full renders in the final round)."""
        t0 = self.now()
        if stage == "polish":
            return {"status": "skipped", "note": "the polish setting is used by the final stages", "seconds": 0.0}
        self.stage_agent_apply(pr)
        if self.status_of(pr, "agent_apply") not in ("ok", "reused"):
            return {"status": "failed", "note": "agent_apply failed", "seconds": round(self.now() - t0, 1)}
        # Pod G2b: a refit that refuses one edit used to roll back the whole round (and stop the loop). The locked
        # check runs here first, in-process; only the edits it names are rolled back, then apply runs again.
        partial = self.rollback_locked(pr, round_no)
        if partial:
            self.stage_agent_apply(pr)
        before = pr.terminal
        rec = self.stage_refit(pr)
        if rec.status not in ST.GOING_ON:
            n = self.rollback_round(pr, round_no, f"refit {rec.status} ({rec.note})")
            pr.terminal = before
            self.stage_agent_apply(pr)
            rec = self.stage_refit(pr)
            note = f"refit refused the round's edits: {n} edit(s) rolled back"
            if rec.status not in ST.GOING_ON:
                # Pod G2c: the refit failed again (an earlier round's edit) and the project ended without final
                # renders. The agent never leaves a project worse than the M10 chain: every edit is rolled back.
                n_all = self.rollback_round(pr, None, f"refit {rec.status} ({rec.note}): every agent edit rolled back")
                pr.terminal = before
                self.stage_agent_apply(pr)
                rec = self.stage_refit(pr)
                note += f"; refit failed again: all {n_all} agent edit(s) rolled back"
                if rec.status not in ST.GOING_ON:
                    note += "; refit still fails without agent edits"
                else:
                    pr.terminal = before
            else:
                pr.terminal = before
            return {"status": "failed", "note": note, "seconds": round(self.now() - t0, 1)}
        self.stage_build(pr)
        if self.status_of(pr, "build") != "ok":
            return {"status": "failed", "note": "build failed", "seconds": round(self.now() - t0, 1)}
        live = {c.get("name") for c in (read_json(pr.out / "scene" / "scene_manifest.json") or {}).get("cameras") or []}
        cams = [v for v in views if v in live]
        if not cams:
            return {"status": "ok", "note": "no view to render", "seconds": round(self.now() - t0, 1), "views": []}
        if final:
            self.stage_render(pr, cameras=cams)
            status = self.status_of(pr, "render") or "failed"
        else:
            status = self.stage_agent_previews(pr, cams)
        return {"status": status, "views": cams, "seconds": round(self.now() - t0, 1)}

    def final_chain(self, url: Optional[str]) -> None:
        """Phases 5-8 of an orchestrated run (the agent server stays up while Blender renders; it sleeps for the
        gate and the polish below 80 GB), then the final round for critical findings. 30 Oct 2026 (lesson UL173,
        user: "Do the 3D export only once, at the end"): every 3D export of the chain waits for its end
        (``exports_at_end``), so each scene is exported once, as it is finally built."""
        self.defer_export = True
        try:
            with self.phase_block(5):
                self.phase5()
            slept = self.agent_server(url, "sleep")
            with self.phase_block(6):
                self.phase6()
            if slept:
                self.agent_server(url, "wake")
            with self.phase_block(7):
                self.phase7()
            with self.phase_block(8):
                self.agent_check(url)
            if url is not None:
                self.final_critical_rounds(url)
                self.variants_again(url)
            # 30 Oct 2026 (real04 run 20261030-181158-full: the export waited behind Argus AI's last pass, the deadline
            # came first, the project stayed incomplete and the GPU tests got no project): the 3D exports of the final
            # scenes come before the last Argus pass, which takes the time that is left
            self.defer_export = False
            self.exports_at_end()
            if url is not None:
                self.argus_final(url)
        finally:
            self.defer_export = False
            self.exports_at_end()

    def exports_at_end(self) -> None:
        """The 3D exports the chain asked for (``stage_export`` while ``defer_export``), once each, in run order, of
        the final scenes (lesson UL173)."""
        wanted = list(getattr(self, "export_wanted", None) or [])
        self.export_wanted = []
        for pr in [r for r in self.runs if r in wanted]:
            if pr.active and self.status_of(pr, "build") == "ok":
                self.stage_export(pr)

    def variants_again(self, url: Optional[str]) -> None:
        """30 Oct 2026 (real04 run 20261029-201533-full: the GPU test ``test_ai_decor_is_built`` failed on the
        open-kitchen variant, ``dec_L0_031``): the big loop's final rounds re-run refit, build and render for the base
        project only (``agent_rerun``), so a variant built in phase 5 kept the building of before the loop (the lamp
        on f_L0_052, which the loop's re-solve of the room had replaced by f_L0_057 and handed the lamp to). After the
        loop every built variant builds again from its base's final building (``--reuse``: an unchanged variant is
        reused and nothing else runs); one whose scene changed renders all its views again and runs the stages after
        the render (``final_stages_again``), so every variant scene shows the final building."""
        for vr in [r for r in self.runs if r.base is not None and r.active and r.base.active]:
            if self.status_of(vr, "build") != "ok":
                continue
            # 1 Nov 2026 (real04 run 20261101-093151-full: built again with no time left for its render, render
            # incomplete, exit 1): a variant builds again only when its build and its render still fit; else its phase-5
            # scene and renders stay together
            deadline = getattr(self, "deadline", None)
            need = 0.0 if deadline is None else (
                (self.step_seconds(vr, "build") or S.EST_BUILD_S / self.gpu_speed())
                + (0.0 if vr.no_views else (self.step_seconds(vr, "render", max)
                                            or S.est_render(vr.views or 0) / self.gpu_speed())))
            if deadline is not None and self.now() + need > float(deadline):
                self.out(f"{vr.label or vr.name}: not built again after the big loop: its build and render "
                         f"({need / 60:.0f} min) would pass the deadline; its phase-5 scene and renders stay")
                continue
            path = vr.out / "scene" / "scene_manifest.json"
            before = (read_json(path) or {}).get("build_fingerprint")
            self.stage_build(vr)
            after = (read_json(path) or {}).get("build_fingerprint")
            if self.status_of(vr, "build") != "ok" or after == before:
                continue
            self.out(f"{vr.label or vr.name}: built again after the big loop (its base's final building changed)")
            if vr.no_views or not self.scene_views(vr):
                self.stage_export(vr)
                continue
            self.stage_render(vr)
            if vr.active and self.status_of(vr, "render") in ("ok", "incomplete"):
                self.final_stages_again(vr, url)

    def agent_check(self, url: Optional[str]) -> None:
        """Phase 8 of an orchestrated run: the M5 check with the agent model alone (one pass, D8)."""
        key = self.opts.agent_key
        checks = [pr for pr in self.runs if pr.active and self.status_of(pr, "expected") == "ok"]
        if url is None:
            for pr in checks:
                self.finish(pr, "check", "failed", f"server {key} not available", merge=True, outputs=[])
            return
        seqs = self.seqs(key)
        for pr in checks:
            if pr.active:
                self.check_part(pr, key, url, seqs)

    # 26 Oct 2026: the big loop's cycles at most (time decides first). 2 Nov 2026 (user OK: "implement the
    # optimizations 1-3"; measured: real04 1 cycle 30.64 -> 30.23 in 41 min, real06 2 cycles +0.7 / +0.3): no cycle by
    # default, the first measure (the judge's score of every final view) stays; WENART_BIG_LOOP_CYCLES turns them on
    BIG_LOOP_CYCLES = int(os.environ.get("WENART_BIG_LOOP_CYCLES", "0") or 0)
    # 27 Oct 2026 (run 180412: the agent's rounds took the time to the final stages, the big loop got no cycle; user:
    # "we need to give them time"): the regular rounds leave the big loop its first measure (the judge on every view)
    # and BIG_LOOP_RESERVE_CYCLES cycles (a final round's share of the final stages plus the cycle's own looks)
    BIG_LOOP_RESERVE_CYCLES = 1 if BIG_LOOP_CYCLES > 0 else 0
    BIG_LOOP_MEASURE_S = 600.0      # the judge scores every final view (about 30 views, two at a time)
    BIG_LOOP_CYCLE_LOOK_S = 600.0   # a cycle's Argus look and the judge on the changed views

    # 1 Nov 2026 (real04 run 20261101-093151-full: the big loop's cycle took 41 min where its start test counted about
    # 14, the round's full re-build, its own planner calls and the cycle's looks left out; the variant's build after the
    # loop then left no time for its render and the 3D exports, exit 1): a cycle starts only when its measured need AND
    # the work that must follow the loop (every variant's build, render and stages again, the 3D exports of the final
    # scenes) fit before the deadline; the regular rounds leave that work its time too
    EXPORT_DEFAULT_S = 240.0         # a 3D export without a measurement (real04: 209 s on the RTX PRO 6000; CPU-bound)
    VARIANT_STAGES_S = 300.0         # a variant's stages after its render (expected, check, combine) without a measure

    def step_seconds(self, pr, stage: str, pick=None) -> Optional[float]:
        """Seconds of the successful steps of ``stage`` (``pick``: ``max`` for the full one, default the last): this
        run's, else those of the record the run found on the volume; None without a measurement."""
        steps = [st for st in pr.parts.get(stage, []) if st.get("rc") == 0 and st.get("seconds")]
        if not steps:
            try:
                prev = self.previous(pr, stage)
            except Exception:  # noqa: BLE001 - no record: no measurement
                prev = None
            steps = [st for st in (getattr(prev, "steps", None) or []) if isinstance(st, dict)
                     and st.get("rc") == 0 and st.get("seconds")]
        if not steps:
            return None
        values = [float(st["seconds"]) for st in steps]
        return float(pick(values)) if pick is not None else values[-1]

    RESERVE_MARGIN_S = 600.0

    def build_estimate(self, pr) -> float:
        """Seconds of one build of ``pr``: measured (this run, else the run before; the longest step), else the
        forecast's rate from the building (``wenart.run.forecast.build_seconds_of``)."""
        measured = self.step_seconds(pr, "build", max)
        if measured is not None:
            return float(measured)
        try:
            from wenart.run import forecast as FC
            building = read_json(pr.out / "building_final.json")
            return float(FC.build_seconds_of(building)) if isinstance(building, dict) else 900.0
        except Exception:  # noqa: BLE001 - no estimate: 15 min (real04 10 min, real10 18 min)
            return 900.0

    def reserve_views(self, pr) -> int:
        """The views ``pr`` will render: this run's, else its scene's cameras, else the forecast's count."""
        if pr.views:
            return int(pr.views)
        views = self.scene_views(pr)
        if views:
            return int(views)
        try:
            from wenart.run import forecast as FC
            building = read_json(pr.out / "building_final.json")
            return int(FC.views_of(building)) if isinstance(building, dict) else 0
        except Exception:  # noqa: BLE001
            return 0

    def render_reserve_s(self, pr, builds: int = 1) -> float:
        """2 Nov 2026 (user: "yes, build the forecast and the render reserve"; real10 runs 20261101-233829-full and
        20261102-063705-full ended without a render: the build, then the AI architect's answers and floor look used
        the 4 h): the seconds ``pr`` still needs to render: ``builds`` builds (measured or forecast), the previews of
        round 0, the final stages (``final_estimate``, its build counted at the measured build's length) and
        ``RESERVE_MARGIN_S``. The AI architect's answers, its floor look and Argus start (and go on) only while this
        reserve still fits before the deadline (``reserve_ok``)."""
        speed = self.gpu_speed()
        views = self.reserve_views(pr)
        build = self.build_estimate(pr)
        previews = self.step_seconds(pr, "agent_previews") or S.est_previews(views) / speed
        try:
            final = float(S.est_final(views, self.seqs(self.opts.agent_key), self.polish_on(pr)) / speed) \
                if not (pr.views or self.scene_views(pr)) else float(self.final_estimate(pr))
        except Exception:  # noqa: BLE001 - no estimate: the rate of the forecast
            final = 600.0 + 14.0 * views
        final += max(0.0, build - S.EST_BUILD_S / speed)
        return max(0, int(builds)) * build + float(previews) + final + self.RESERVE_MARGIN_S

    def reserve_ok(self, pr, builds: int = 1, what: str = "", say: bool = False) -> bool:
        """True when ``render_reserve_s`` still fits before the deadline (no deadline: True); ``say`` logs a skip."""
        if self.deadline is None:
            return True
        need = self.render_reserve_s(pr, builds)
        ok = self.now() + need < float(self.deadline)
        if not ok and say:
            left = (float(self.deadline) - self.now()) / 60.0
            self.out(f"{pr.name} {what}: skipped: the render reserve needs {need / 60:.0f} min "
                     f"({builds} build(s), previews, final stages, margin) and {left:.0f} min are left")
        return ok

    def export_estimate(self, pr) -> float:
        """Seconds of a 3D export of ``pr``'s scene: measured (this run, else the run before), else EXPORT_DEFAULT_S."""
        measured = self.step_seconds(pr, "export", max)
        return measured if measured is not None else self.EXPORT_DEFAULT_S

    def after_loop_s(self, pr) -> float:
        """Seconds of the work that follows the big loop for ``pr`` (``variants_again``, ``exports_at_end``): every
        active variant builds, renders all its views and runs its stages again (a cycle changes the base's building),
        and every scene is exported once."""
        speed = self.gpu_speed()
        total = self.export_estimate(pr)
        for vr in [r for r in self.runs if r.base is pr and r.active]:
            build = self.step_seconds(vr, "build")
            render = self.step_seconds(vr, "render", max)
            total += build if build is not None else S.EST_BUILD_S / speed
            if not vr.no_views:
                total += (render if render is not None else S.est_render(vr.views or 0) / speed) \
                    + self.VARIANT_STAGES_S
            total += self.export_estimate(vr)
        return total

    def big_loop_cycle_s(self, pr) -> float:
        """Seconds one big-loop cycle needs: Argus's cycle look, the final round (the mean measured regular round:
        planner calls, apply, refit, the full build; else the measured apply, refit and build), the re-render and the
        stages of the changed views (``FINAL_ROUND_SHARE`` of the final stages) and the judge on the changed views."""
        from wenart.agent.loop import FINAL_ROUND_SHARE
        look = 0.0
        if os.environ.get("WENART_ARGUS_AI", "1") != "0":
            from wenart.audit import argus_ai as AX
            look = float(AX.CYCLE_BUDGET_S)
        rounds = [float(r["seconds"]) for r in (getattr(pr.agent_loop, "rounds", None) or [])
                  if isinstance(r, dict) and r.get("seconds")]
        if rounds:
            round_s = sum(rounds) / len(rounds)
        else:
            round_s = sum(v for v in (self.step_seconds(pr, "agent_apply"), self.step_seconds(pr, "refit"),
                                      self.step_seconds(pr, "build")) if v is not None) or S.EST_BUILD_S
        try:
            final = float(self.final_estimate(pr))
        except Exception:  # noqa: BLE001 - no estimate: the round and the looks
            final = 0.0
        return look + round_s + FINAL_ROUND_SHARE * (final + self.BIG_LOOP_MEASURE_S)

    def big_loop_cycle_fits(self, pr) -> tuple:
        """``(fits, cycle seconds, after-loop seconds)``: ``now + cycle + after <= deadline``; no deadline: fits."""
        cycle, after = self.big_loop_cycle_s(pr), self.after_loop_s(pr)
        if self.deadline is None:
            return True, cycle, after
        return self.now() + cycle + after <= float(self.deadline), cycle, after

    def big_loop_reserve(self, pr) -> float:
        """The seconds the agent's regular rounds leave for the big loop (``AgentLoop.reserve_s``) and, since 1 Nov 2026,
        for the work after it (``after_loop_s``: the variants again and the 3D exports)."""
        from wenart.agent.loop import FINAL_ROUND_SHARE
        try:
            final = float(self.final_estimate(pr))
        except Exception:  # noqa: BLE001 - no estimate: the looks alone
            final = 0.0
        try:
            after = float(self.after_loop_s(pr))
        except Exception:  # noqa: BLE001 - no estimate of the work after the loop
            after = 0.0
        return self.BIG_LOOP_MEASURE_S + self.BIG_LOOP_RESERVE_CYCLES * (FINAL_ROUND_SHARE * final
                                                                        + self.BIG_LOOP_CYCLE_LOOK_S) + after

    def final_critical_rounds(self, url: str) -> None:
        """§8 "final", since 26 Oct 2026 the big loop (user: "results are not getting better enough, need a big loop
        that fixes itself for the better"): the house is measured on its final renders (``AgentLoop.measure``: the AI
        judge scores every view 1-5 as a client would and names what costs the points, the code critic and the review
        of the model, the architect's open points: ``judge.house_score``); then, cycle after cycle while time is left:
        the final round works on the critical findings, the visitor checks' and the judge's major ones; the changed
        views are rendered again, the stages after the render run again, the changed views are judged again and the
        house measured again. A cycle that lowers the score by more than ``judge.WORSE_MARGIN`` is rolled back (its
        edits off, the views rendered again) and the loop stops; it stops too when a cycle gains less than
        ``judge.MIN_GAIN``, accepts no edit, or the time is up (``BIG_LOOP_CYCLES`` at most). Everything goes to
        ``orchestrator/big_loop.md`` and the judge's rows to ``final/rubric_per_view.json``."""
        from wenart.agent import judge as JD
        for pr in [p for p in self.runs if p.agent_loop is not None and p.active]:
            loop = pr.agent_loop
            k = int((loop.stop or {}).get("round") or 0) + 1
            rec = {"project": pr.name, "cycles": [], "stop": None, "rows": []}
            self.big_loop_topdown(pr)
            try:
                best = loop.measure(k)
            except Exception as exc:  # noqa: BLE001 - no measure: one final round as before
                self.out(f"{pr.name} big loop: the measure failed ({type(exc).__name__}: {exc}); one final round")
                best = None
            if best is not None:
                rec["cycles"].append({"cycle": 0, "score": best["score"], "verdict": "first",
                                      "note": "the final renders before the loop"})
                rec["rows"] = best["rows"]
                JD.write(pr.out, best["rows"], rec)
                self.out(f"{pr.name} big loop: score {best['score']['score']} (judge mean {best['score']['rubric']})")
            for cycle in range(1, self.BIG_LOOP_CYCLES + 1):
                fits, need, after = self.big_loop_cycle_fits(pr)
                if not fits:
                    # 1 Nov 2026 (real04 run 20261101-093151-full): no cycle that leaves the variants and the 3D
                    # exports without their time
                    rec["stop"] = (f"cycle {cycle}: time: the cycle ({need / 60:.0f} min) and the work after the loop "
                                   f"({after / 60:.0f} min: the variants again, the 3D exports) would pass the deadline")
                    break
                # 26 Oct 2026 (user: "make Argus fix everything itself, give it more power"): Argus looks again at
                # the house as it is now and decides its own edits for this cycle's round (the documents line ran
                # after the first build; the agent loop runs Argus's tool calls first in the round)
                self.argus_cycle(pr, url, cycle)
                try:
                    res = loop.final_round(k)
                except Exception as exc:  # noqa: BLE001
                    self.out(f"{pr.name} agent final round: {type(exc).__name__}")
                    rec["stop"] = f"the final round failed ({type(exc).__name__})"
                    break
                # fix round after P6a: the stage note names the numbers after the final round (accepted edits or not)
                self.agent_note_after_final(pr, res.get("stage_note"))
                if not res.get("accepted") or not res.get("rerun_from") or not res.get("views") or \
                        res.get("stop") in ("rerun_failed", "deadline"):
                    rec["stop"] = f"cycle {cycle}: {res.get('stop') or 'no edit accepted'}"
                    break
                views = list(res.get("views") or [])
                self.final_stages_again(pr, url)
                if best is None:
                    rec["stop"] = f"cycle {cycle}: no measure, one final round"
                    break
                self.big_loop_topdown(pr)
                try:
                    now = loop.measure(k + 1, only=set(views))
                except Exception as exc:  # noqa: BLE001
                    rec["stop"] = f"cycle {cycle}: the measure failed ({type(exc).__name__})"
                    break
                verdict = JD.verdict(best["score"], now["score"])
                entry = {"cycle": cycle, "score": now["score"], "verdict": verdict, "accepted": res.get("accepted"),
                         "views": len(views), "round": k}
                rec["cycles"].append(entry)
                self.out(f"{pr.name} big loop cycle {cycle}: score {best['score']['score']} -> "
                         f"{now['score']['score']} ({verdict}; judge mean {now['score']['rubric']})")
                if verdict == "worse":
                    n = self.rollback_round(pr, k, f"big loop cycle {cycle}: the house score fell from "
                                                   f"{best['score']['score']} to {now['score']['score']}")
                    back = self.agent_rerun(pr, "refit", views, k, True)
                    if back.get("status") in ("ok", "reused"):
                        self.final_stages_again(pr, url)
                    entry["note"] = f"rolled back ({n} edit(s)); views rendered again: {back.get('status')}"
                    try:
                        best = loop.measure(k + 1, only=set(views))
                    except Exception:  # noqa: BLE001 - the rows of the measure before stay
                        pass
                    rec["stop"] = f"cycle {cycle}: worse, rolled back"
                    break
                best = now
                rec["rows"] = now["rows"]
                JD.write(pr.out, now["rows"], rec)
                k += 2
                if verdict == "same":
                    rec["stop"] = f"cycle {cycle}: no gain (under {JD.MIN_GAIN})"
                    break
            else:
                rec["stop"] = f"{self.BIG_LOOP_CYCLES} cycles"
            rec["rows"] = best["rows"] if best else rec["rows"]
            JD.write(pr.out, rec["rows"], rec)
            # the inspector's report and the stage note name what the loop ended with
            self.out(f"{pr.name} big loop: stop: {rec['stop']}; "
                     f"{len([c for c in rec['cycles'] if c.get('cycle')])} cycle(s)")

    def big_loop_topdown(self, pr: ProjectRun) -> None:
        """26 Oct 2026: the model's labelled top-down views of the current scene (the inspector and the judge look
        at every room); a failure leaves the camera renders only (never a stop)."""
        rc = self.run_step(pr, "agent", "topdown", S.topdown(self.tools, pr.ref))
        if rc != 0:
            self.out(f"{pr.name} topdown for the inspector: exit {rc} (the final round uses the renders only)")

    def final_stages_again(self, pr: ProjectRun, url: str) -> None:
        """The stages after the render for the re-rendered views (each reuses its own work)."""
        self.stage_export(pr)
        slept = self.agent_server(url, "sleep")
        self.phase6_project(pr)
        if slept:
            self.agent_server(url, "wake")
        self.simple_stage(pr, "expected", [("expected", S.expected(self.tools, pr.ref), None),
                                           ("plan-crops", S.plan_crops(self.tools, pr.ref), None)])
        if self.status_of(pr, "expected") == "ok":
            self.check_part(pr, self.opts.agent_key, url, self.seqs(self.opts.agent_key))

    # ----- phase 5: Blender --------------------------------------------------

    def scene_views(self, pr: ProjectRun, scene: str = "scene") -> int:
        data = read_json(pr.out / scene / "scene_manifest.json")
        return len(data.get("cameras") or []) if isinstance(data, dict) else 0

    def build_note(self, pr: ProjectRun, scene_dir: Path, rc: int) -> str:
        line = last_line(scene_dir / "build.log") or last_line(ST.log_path(pr.out, "build"))
        return f"exit {rc}: {line}" if line else f"exit {rc}"

    def add_variant_runs(self) -> None:
        """Milestone 10 (§1.5, §1.6, §1.6b row 9): one run per alternative of a project's ``building_final.json``
        (``variants[]`` without ``base``) once its refit is done, placed right after its base project, so the
        build, render, export and every later stage run on ``outputs/<p>/variants/<id>`` like on a project."""
        from wenart.building import alternative_ids

        runs: list[ProjectRun] = []
        for pr in self.runs:
            runs.append(pr)
            if pr.base is not None or not pr.active or self.status_of(pr, "refit") not in ST.GOING_ON:
                continue
            if any(r.base is pr for r in self.runs):
                continue
            for n, vid in enumerate(alternative_ids(read_json(pr.out / "building_final.json")), 1):
                ref = replace(pr.ref, out_dir=pr.out / S.VARIANTS_DIR / vid)
                label = f"{pr.name}/variant-{n}" if pr.ref.private else f"{pr.name}/{vid}"
                runs.append(ProjectRun(ref=ref, variant=vid, base=pr, label=label))
        added = len(runs) - len(self.runs)
        self.runs = runs
        if added:
            self.out(f"variants: {added} alternative(s) after refit: "
                     f"{' '.join(r.name for r in runs if r.base is not None)}")

    def phase5(self) -> None:
        self.add_variant_runs()
        for pr in self.runs:
            if not pr.active:
                continue
            self.stage_build(pr)
            if pr.active and pr.base is not None and self.status_of(pr, "build") == "ok" \
                    and not self.scene_views(pr):
                # An alternative with no changed room and the base's outside: its 3D files only (§1.6).
                self.skip(pr, "render", "no view in this variant")
                self.stage_export(pr)
                pr.no_views = True
                continue
            if pr.active and self.opts.structure:
                # 2 Nov 2026: the structure profile renders the exterior views only (the top-down plans come with
                # the build); no export, no control set
                cams = exterior_cameras(read_json(pr.out / "scene" / "scene_manifest.json"))
                if cams:
                    self.stage_render(pr, cameras=cams)
                else:
                    self.skip(pr, "render", "structure profile: no exterior view in the scene")
                self.skip(pr, "export", "structure profile")
                self.skip(pr, "controls", "structure profile")
                continue
            if pr.active:
                self.stage_render(pr)
            if pr.active:
                self.stage_export(pr)
            if pr.active:
                self.stage_controls(pr)
        if self.opts.ab_phase == "judge":
            return
        controls = self.controls_run()
        if controls is None or not controls.ab_active:
            return
        if controls.controls_needed:
            self.ab_render_stage(controls)
            if controls.ab_active:
                self.ab_controls_stage(controls)
        else:
            note = "the M6 control renders on the volume (ab/renders, ab/ctl_*, ab/nuisance_ev) are used as they are"
            self.finish(controls, "ab_render", "reused", note, outputs=[])
            self.finish(controls, "ab_controls", "reused", note, outputs=[])

    def stage_build(self, pr: ProjectRun) -> None:
        if not self.can_start(S.EST_BUILD_S):
            self.not_started(pr, "build")
            return
        rc = self.run_step(pr, "build", "build", S.build(self.tools, pr.ref, force=self.forced("build"),
                                                          lens_mm=self.brief_lens(pr), variant=pr.variant,
                                                          base_out=pr.base.out if pr.base is not None else None,
                                                          cameras_from=self.cameras_from(pr),
                                                          cameras_extra=bool(self.opts.cameras_extra)))
        if rc == 0:
            self.finish(pr, "build", "ok")
        elif rc == TIMEOUT_RC:
            self.finish(pr, "build", "incomplete", "timeout")
        else:
            self.finish(pr, "build", "failed", self.build_note(pr, pr.out / "scene", rc))

    def render_status(self, rc: int, manifest_path: Path) -> tuple[str, Optional[str]]:
        manifest = read_json(manifest_path)
        cut = isinstance(manifest, dict) and bool(manifest.get("incomplete"))
        if rc == 3 or rc == TIMEOUT_RC or cut:
            return "incomplete", ("timeout" if rc == TIMEOUT_RC else "deadline: render cut")
        if rc != 0:
            return "failed", f"exit {rc}"
        return "ok", None

    def stage_render(self, pr: ProjectRun, cameras: Optional[list] = None) -> None:
        """Stage render; a look_alt project of the A/B also saves the alt previews (``--alt-look None``).
        ``cameras`` (Milestone 11, the final critical round): only these views."""
        pr.views = self.scene_views(pr)
        if not self.can_start(S.est_render(len(cameras) if cameras else pr.views)):
            self.not_started(pr, "render")
            return
        cmd = S.render(self.tools, pr.ref, force=self.forced("render"), alt_look=pr.look_alt, cameras=cameras,
                       white_balance=self.white_balance(pr))
        rc = self.run_step(pr, "render", "render", cmd)
        status, note = self.render_status(rc, pr.out / "renders" / "render_manifest.json")
        self.finish(pr, "render", status, note)

    def stage_export(self, pr: ProjectRun) -> None:
        """Milestone 9 (user request of 4 Oct 2026): ``<p>.blend`` (packed) and ``<p>.glb`` of the final scene in
        ``<out>/export``; a failure is a warning (the renders stand)."""
        if self.opts.smoke:
            self.skip(pr, "export", "smoke profile")
            return
        if getattr(self, "defer_export", False):
            # lesson UL173: the export of the final scene, once, at the end of the chain (exports_at_end)
            wanted = getattr(self, "export_wanted", None)
            if wanted is None:
                wanted = self.export_wanted = []
            if pr not in wanted:
                wanted.append(pr)
                self.out(f"{pr.label or pr.name}: 3D export at the end of the run (once, of the final scene)")
            return
        # 1 Nov 2026 (real04 run 20261101-093151-full: started with 91 s left on the 120 s estimate, took 209 s the run
        # before, timed out): the measured export seconds decide (a CPU-bound step: not scaled by the GPU speed)
        deadline = getattr(self, "deadline", None)
        if not self.can_start(S.EST_EXPORT_S) or (deadline is not None
                                                  and self.now() + self.export_estimate(pr) > float(deadline)):
            self.not_started(pr, "export")
            return
        rc = self.run_step(pr, "export", "export", S.export(self.tools, pr.ref, variant=pr.variant))
        if rc == 0:
            self.finish(pr, "export", "ok")
        elif rc == TIMEOUT_RC:
            self.finish(pr, "export", "incomplete", "timeout")
        else:
            self.finish(pr, "export", "warning", f"exit {rc}: no 3D files")

    def stage_controls(self, pr: ProjectRun) -> None:
        rc = self.run_step(pr, "controls", "select-controls", S.select_controls(self.tools, pr.ref))
        if rc != 0:
            status = "incomplete" if rc == TIMEOUT_RC else "warning"
            self.finish(pr, "controls", status, f"select-controls exit {rc}: the check stays advisory")
            return
        selection = read_json(pr.out / "check" / "controls.json")
        hide_sets = selection.get("hide_sets") if isinstance(selection, dict) else ""
        hide_sets = S.limit_hide_sets(hide_sets or "", S.SMOKE_CONTROL_VIEWS if self.opts.smoke else None)
        if not hide_sets:
            self.finish(pr, "controls", "ok", "no control selected")
            return
        n = len(hide_sets.split(";"))
        if not self.can_start(S.est_controls(n)):
            self.not_started(pr, "controls", "control renders")
            return
        rc = self.run_step(pr, "controls", "control renders", S.control_render(self.tools, pr.ref, hide_sets))
        if rc == 0:
            self.finish(pr, "controls", "ok")
        elif rc in (3, TIMEOUT_RC):
            self.finish(pr, "controls", "incomplete", "timeout" if rc == TIMEOUT_RC else "deadline: control renders cut")
        else:
            self.finish(pr, "controls", "warning", f"control renders exit {rc}: the check stays advisory")

    # ----- A/B renders (phase 5) ----------------------------------------------

    def controls_run(self) -> Optional[ProjectRun]:
        name = self.ab_controls
        return next((pr for pr in self.ab_runs if pr.name == name), None) if name else None

    def ab_cameras(self, pr: ProjectRun) -> Optional[list]:
        """The A/B cameras to render: all (None), or the first 2 M5 cameras in the smoke profile."""
        if not self.opts.smoke:
            return None
        from wenart.run.ab import m5_cameras
        return m5_cameras(pr.out)[:S.SMOKE_AB_CAMERAS]

    def ab_render_stage(self, pr: ProjectRun) -> None:
        stage = "ab_render"
        if not self.can_start(S.EST_BUILD_S):
            self.not_started(pr, stage, "A/B build")
            return
        rc = self.run_step(pr, stage, "build", S.ab_build(self.tools, pr.ref))
        if rc != 0:
            status = "incomplete" if rc == TIMEOUT_RC else "failed"
            self.finish(pr, stage, status, self.build_note(pr, pr.out / "ab" / "scene", rc))
            pr.ab_dropped = "A/B build failed"
            return
        cams = self.ab_cameras(pr)
        views = len(cams) if cams is not None else self.scene_views(pr, "ab/scene")
        if not self.can_start(S.est_render(views)):
            self.not_started(pr, stage, "A/B render")
            return
        rc = self.run_step(pr, stage, "render", S.ab_render(self.tools, pr.ref, cams))
        status, note = self.render_status(rc, pr.out / "ab" / "renders" / "render_manifest.json")
        if status != "ok":
            self.finish(pr, stage, status, note)
            return
        try:
            from wenart.run.ab import write_cameras_check
            result = write_cameras_check(pr.out)
        except (OSError, ValueError, KeyError) as exc:
            self.finish(pr, stage, "failed", f"camera check: {type(exc).__name__}")
            return
        self.finish(pr, stage, "ok", f"{len(result['kept'])} camera(s) kept, {len(result['dropped'])} dropped")

    def control_views(self, pr: ProjectRun, n: int) -> list:
        fn = self._control_views
        if fn is None:
            from wenart.vision_check.realism import control_views as fn
        render = read_json(pr.out / "ab" / "renders" / "render_manifest.json") or {}
        scene = read_json(pr.out / "ab" / "scene" / "scene_manifest.json") or {}
        return list(fn(render, scene, n=n))

    def ab_controls_stage(self, pr: ProjectRun) -> None:
        stage = "ab_controls"
        if self.status_of(pr, "ab_render") != "ok":
            self.finish(pr, stage, "failed", "no A/B render of the control project", outputs=[])
            return
        n = S.SMOKE_AB_CAMERAS if self.opts.smoke else S.CONTROL_VIEWS
        try:
            views = self.control_views(pr, n)
        except Exception as exc:  # noqa: BLE001 - recorded; the controls then fail, the A/B is not measurable
            self.finish(pr, stage, "failed", f"control views: {type(exc).__name__}: {exc}", outputs=[])
            return
        ST.write_json(pr.out / "ab" / "control_views.json",
                      {"schema_version": "0.1", "kind": "control_views", "views": views})
        if not views:
            self.finish(pr, stage, "failed", "no control view", outputs=[])
            return
        for variant in ("ctl_flat", "ctl_proxy"):
            if not self.can_start(S.EST_BUILD_S):
                self.not_started(pr, stage, f"{variant} build")
                return
            rc = self.run_step(pr, stage, f"build {variant}", S.ab_build(self.tools, pr.ref, variant))
            if rc != 0:
                status = "incomplete" if rc == TIMEOUT_RC else "failed"
                self.finish(pr, stage, status, f"{variant} build exit {rc}", outputs=[])
                return
        for set_name in S.CONTROL_RENDERS:
            if not self.can_start(S.est_controls(len(views))):
                self.not_started(pr, stage, f"{set_name} renders")
                return
            rc = self.run_step(pr, stage, f"render {set_name}", S.ab_control_render(self.tools, pr.ref, set_name, views))
            status, note = self.render_status(rc, pr.out / "ab" / set_name / "renders" / "render_manifest.json")
            if status != "ok":
                self.finish(pr, stage, status, f"{set_name}: {note}", outputs=[])
                return
        self.finish(pr, stage, "ok", f"{len(views)} control view(s)", outputs=[])

    # ----- phase 6: diffusion -------------------------------------------------

    def brief_lens(self, pr: ProjectRun) -> Optional[float]:
        """The brief's ``render.lens_mm`` for the build (Milestone 8), None for ``auto`` (18 / 16 mm by room)."""
        from wenart.brief import lens_mm, load_brief
        try:
            return lens_mm(load_brief(pr.ref.project_dir))
        except Exception:  # noqa: BLE001 - the style stage already reported a broken brief
            return None

    def cameras_from(self, pr: ProjectRun) -> Optional[str]:
        """Milestone 13 (K8): the camera file of the build from the pod flag ``--cameras-from`` (``{name}`` = the
        project name, as ``stages.cameras_from_env``); None leaves ``WENART_CAMERAS_FROM`` to build.py."""
        text = self.opts.cameras_from
        if not text:
            return None
        return str(text).replace("{name}", pr.name)

    def white_balance(self, pr: ProjectRun) -> str:
        """Milestone 13 (K5): the final render's ``--white-balance``: the pod flag, else the brief's
        ``render.white_balance_k`` as ``kelvin:K``, else ``project`` (``stages.white_balance_of``)."""
        from wenart.brief import load_brief
        brief = None
        if not self.opts.white_balance:
            try:
                brief = load_brief(pr.ref.project_dir)
            except Exception:  # noqa: BLE001 - the style stage already reported a broken brief
                brief = None
        return S.white_balance_of(brief, self.opts.white_balance)

    def polish_on(self, pr: ProjectRun) -> bool:
        """The brief's ``polish`` (default on); Milestone 11: off when the agent accepted ``rerun_stage polish
        {enabled: false}`` (``agent_overrides.reruns`` of the building the run built)."""
        if self.agent_on():
            src = (pr.base.out if pr.base is not None else pr.out) / S.AGENT_BUILDING
            reruns = ((read_json(src) or {}).get("agent_overrides") or {}).get("reruns") or {}
            if (reruns.get("polish") or {}).get("enabled") is False:
                return False
        # M11 pod G2: a whole orchestrated real02 run left no time for agent rounds with the gate and polish (35 min);
        # WENART_POLISH=off (the job's RUN_POLISH=off) turns the polish off for every project of a run.
        if os.environ.get("WENART_POLISH", "").strip().lower() == "off":
            return False
        from wenart.brief import load_brief, value
        try:
            return bool(value(load_brief(pr.ref.project_dir), "polish", True))
        except Exception:  # noqa: BLE001 - the style stage already reported a broken brief
            return True

    def phase3_polish(self) -> bool:
        """The polish of phase 3 (``polish.yaml phase3.enabled``, ``WENART_POLISH_PHASE3``) is on."""
        try:
            from wenart.polish import config as PC
            return PC.phase3_on(PC.load_config())
        except Exception as exc:  # noqa: BLE001 - an unreadable polish config keeps the calibrated whole-image gate
            self.out(f"phase 3 polish switch not read ({type(exc).__name__}: {exc}); the calibrated whole-image gate is used")
            return False

    def phase6(self) -> None:
        for pr in self.runs:
            if pr.active:
                self.phase6_project(pr)

    def phase6_project(self, pr: ProjectRun) -> None:
        if self.opts.smoke:
            for stage in ("gate", "polish", "detect"):
                self.skip(pr, stage, "smoke profile")
            return
        if not self.polish_on(pr):
            for stage in ("gate", "polish", "detect"):
                self.skip(pr, stage, "polish off")
            return
        if self.opts.structure and self.phase3_polish():
            # Round P1 (14 Dec 2026, phase 3 of docs/roadmap_structure.md): the structure profile renders the exterior views
            # only, so there are no control renders and the per-project calibration of the whole-image gate cannot run.
            # The polish of phase 3 holds the walls and openings with the gate's own limits (wenart.gate.region), so it
            # runs on the renders as they are; there is no check and no detect (their inputs are not made).
            self.skip(pr, "gate", "structure profile")
            status = self.status_of(pr, "render")
            if status in ("ok", "reused", "warning"):
                self.stage_polish(pr)
            elif status in (None, "skipped"):
                self.skip(pr, "polish", "structure profile: no exterior view in the scene")
            else:
                # A render that failed or is incomplete is not "no exterior view in the scene": say what happened.
                pr.parts.pop("polish", None)
                self.finish(pr, "polish", "skipped", f"render {status}: nothing to polish", outputs=[])
            self.skip(pr, "detect", "structure profile")
            return
        self.stage_gate(pr)
        if not pr.active:
            return
        if pr.gate_decision in ("ok", "flagged"):
            self.stage_polish(pr)
            if pr.active:
                self.stage_detect(pr)
        else:
            self.skip(pr, "polish", "gate not validated")
            self.skip(pr, "detect", "gate not validated")

    def gate_inputs(self, pr: ProjectRun) -> dict:
        """What a calibration depends on besides the gate code: the renders, the control selection and its hidden
        renders, the polish sweep. Render manifests are reduced to ``(camera, scene_sha256, render_key)`` per
        entry (what the render's own reuse checks): their ``deadline`` and ``skipped`` change on every pod."""
        out = pr.out
        ins = {S.t(out / "renders" / "render_manifest.json"): render_digest(out / "renders" / "render_manifest.json")}
        ins.update(ST.file_hashes([out / "check" / "controls.json", out / "polish" / "sweep" / "polish_manifest.json"]))
        for m in sorted((out / "controls").glob("hide_*/render_manifest.json")):
            ins[S.t(m)] = render_digest(m)
        return ins

    def calibration_reusable(self, pr: ProjectRun, fp: str) -> bool:
        """The stored calibration is complete and was made from the same inputs and gate code (R4: gate calibrate
        has no resume of its own; a resumed pod would pay ~150 s per project again)."""
        if self.forced("gate"):
            return False
        prev = self.previous(pr, "gate")
        if prev is None or prev.fingerprint != fp:
            return False
        if not any(s.get("name") == "calibrate" and s.get("rc") == 0 for s in prev.steps):
            return False
        cal = read_json(pr.out / "gate" / "gate_calibration.json")
        return isinstance(cal, dict) and cal.get("kind") == "gate_calibration" and cal.get("incomplete") is False \
            and isinstance(cal.get("rates"), dict)

    def variant_gate(self, pr: ProjectRun) -> None:
        """Milestone 10 (§1.6b row 9): an alternative uses its base project's gate calibration (copied into its
        ``gate`` folder, never calibrated again) and validates it; no complete base calibration -> not_validated."""
        src = pr.base.out / "gate" / "gate_calibration.json"
        cal = read_json(src)
        complete = isinstance(cal, dict) and cal.get("kind") == "gate_calibration" and cal.get("incomplete") is False
        if pr.base.gate_decision is None or not complete:
            # As stage_gate after a failed calibration: an earlier run's copy is moved aside and validate still runs,
            # so gate_validation.json says not_validated for this run (never an older 'ok'; the report and the
            # polish read the files, and Inputs.gate_dir would fall back to the base's older folder).
            own = pr.out / "gate" / "gate_calibration.json"
            if own.is_file():
                own.replace(own.with_name("gate_calibration.failed.json"))
            self.run_step(pr, "gate", "validate", S.gate_validate(self.tools, pr.ref))
            pr.gate_decision = None
            self.finish(pr, "gate", "warning", "gate decision not_validated (no calibration of the base project)",
                        outputs=[])
            return
        dst = pr.out / "gate" / "gate_calibration.json"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        rc = self.run_step(pr, "gate", "validate", S.gate_validate(self.tools, pr.ref))
        validation = read_json(pr.out / "gate" / "gate_validation.json")
        pr.gate_decision = validation.get("decision") if isinstance(validation, dict) and rc == 0 else None
        decision = pr.gate_decision or "not_validated"
        if rc == 0:
            self.finish(pr, "gate", "ok", f"gate decision {decision} (the base project's calibration)")
        elif rc == TIMEOUT_RC:
            self.finish(pr, "gate", "incomplete", "timeout in gate validate")
        else:
            self.finish(pr, "gate", "warning", f"gate decision {decision} (validate exit {rc}; the base project's "
                                               "calibration)")

    def stage_gate(self, pr: ProjectRun) -> None:
        if pr.base is not None:
            self.variant_gate(pr)
            return
        cmd = S.gate_calibrate(self.tools, pr.ref)
        ins = self.gate_inputs(pr)
        fp = ST.fingerprint("gate", S.STAGE_VERSION["gate"], cmd[1:], ins, self.code("gate"))
        cal_path = pr.out / "gate" / "gate_calibration.json"
        reused = self.calibration_reusable(pr, fp)
        if reused:
            # Never moved aside: the calibration is complete and nothing it depends on changed.
            pr.parts.setdefault("gate", []).append({"name": "calibrate", "rc": 0, "seconds": 0.0, "reused": True})
            rc = 0
        elif not self.can_start(S.EST_GATE_S):
            self.not_started(pr, "gate", "gate calibrate")
            return
        else:
            rc = self.run_step(pr, "gate", "calibrate", cmd, S.CUDA_ALLOC)
        calibration = read_json(cal_path)
        cut = isinstance(calibration, dict) and bool(calibration.get("incomplete"))
        if rc != 0 and not cut and cal_path.is_file():
            # gate calibrate has no resume: after a crash the file is an older run's or a partial one that
            # looks complete. Moved aside, so neither validate nor the report reads it (§0, §7.3).
            cal_path.replace(cal_path.with_name("gate_calibration.failed.json"))
        # Always validated, so gate_validation.json describes this run (not_validated when the calibration
        # is missing or cut) and the report never shows an older decision.
        rc2 = self.run_step(pr, "gate", "validate", S.gate_validate(self.tools, pr.ref))
        validation = read_json(pr.out / "gate" / "gate_validation.json")
        rec = {"fingerprint": fp, "inputs": ins}
        if rc == TIMEOUT_RC or cut:
            pr.gate_decision = None
            self.finish(pr, "gate", "incomplete", "timeout" if rc == TIMEOUT_RC else "deadline: calibration cut",
                        **rec)
            return
        if rc != 0:
            # No complete calibration of this run: no polish, whatever a validation file says (§0, §7.3).
            pr.gate_decision = None
            self.finish(pr, "gate", "warning", f"gate decision not_validated (calibrate exit {rc})", **rec)
            return
        pr.gate_decision = validation.get("decision") if isinstance(validation, dict) and rc2 == 0 else None
        decision = pr.gate_decision or "not_validated"
        again = " (calibration reused)" if reused else ""
        if rc2 == 0:
            self.finish(pr, "gate", "ok", f"gate decision {decision}{again}", **rec)
        else:
            self.finish(pr, "gate", "warning", f"gate decision {decision} (validate exit {rc2}){again}", **rec)

    def probe_views(self, pr: ProjectRun) -> int:
        """The exterior views of the project that make the phase-3 presumed-bad probe (one more generation each)."""
        try:
            from wenart.polish import config as PC
            cfg = PC.load_config()
            if not (PC.phase3_on(cfg) and PC.probe_attempt(cfg)):
                return 0
        except Exception:  # noqa: BLE001 - an unreadable polish config: no probe is counted
            return 0
        return len(exterior_cameras(read_json(pr.out / "scene" / "scene_manifest.json")))

    def stage_polish(self, pr: ProjectRun) -> None:
        if not self.can_start(S.est_polish(pr.views, self.probe_views(pr))):
            self.not_started(pr, "polish")
            return
        rc = self.run_step(pr, "polish", "polish", S.polish(self.tools, pr.ref, force=self.forced("polish")),
                           S.CUDA_ALLOC)
        pr.polish_ran = True
        manifest = read_json(pr.out / "polish" / "polish_manifest.json")
        if rc == TIMEOUT_RC or (isinstance(manifest, dict) and manifest.get("incomplete")):
            self.finish(pr, "polish", "incomplete", "timeout" if rc == TIMEOUT_RC else "deadline: polish cut")
        elif rc == 0:
            self.finish(pr, "polish", "ok")
        elif rc == 1:
            self.finish(pr, "polish", "warning", "exit 1: some views keep Cycles")
        else:
            self.finish(pr, "polish", "failed", f"exit {rc}")

    def stage_detect(self, pr: ProjectRun) -> None:
        """Stage detect (M7 §8.1): OWLv2 boxes of the Cycles and the chosen polished image of every polished view
        and of the control renders, read by combine. A failure is a warning (with a calibrated detector, combine
        then keeps those views' Cycles images); a deadline cut is incomplete."""
        if not self.can_start(S.est_detect(pr.views)):
            self.not_started(pr, "detect")
            return
        rc = self.run_step(pr, "detect", "detect", S.detect(self.tools, pr.ref, force=self.forced("detect")),
                           S.CUDA_ALLOC)
        manifest = read_json(pr.out / "detect" / "detect_manifest.json")
        manifest = manifest if isinstance(manifest, dict) else {}
        if rc == TIMEOUT_RC or manifest.get("incomplete"):
            self.finish(pr, "detect", "incomplete", "timeout" if rc == TIMEOUT_RC else "deadline: detection cut")
        elif rc == 0:
            self.finish(pr, "detect", "ok", f"skipped: {manifest['skipped']}" if manifest.get("skipped") else None)
        else:
            self.finish(pr, "detect", "warning", f"exit {rc}: no detection in this run")

    # ----- phase 7: CPU ----------------------------------------------------

    def phase7(self) -> None:
        for pr in self.runs:
            if pr.active:
                self.simple_stage(pr, "expected", [("expected", S.expected(self.tools, pr.ref), None),
                                                   ("plan-crops", S.plan_crops(self.tools, pr.ref), None)])
        outs = self.look_alt_outs()
        for pr in self.ab_runs:
            if not pr.ab_active:
                continue
            controls = pr.name == self.ab_controls
            stored = read_json(pr.out / "ab" / "pairs_v2.json")
            stored = stored if isinstance(stored, dict) else {}
            if not (controls or stored.get("controls")) and pr.out not in outs:
                why = ("no render of this run" if pr.full else "no renders/render_manifest.json on the volume")
                self.finish(pr, "ab_pairs", "failed", f"look_alt: {why}", outputs=[])
                pr.ab_dropped = why
                continue
            if self.opts.ab_phase == "judge" and self.pairs_complete(pr, stored, controls, outs):
                # Judge: the render pod's pairs file is kept as it is (§2.1), control sets included.
                self.finish(pr, "ab_pairs", "reused", f"ab/pairs_v2.json of the render pod ({len(stored['pairs'])} "
                            f"pairs{', controls' if stored.get('controls') else ''})")
                continue
            # A rebuild never drops the control sets a stored pairs file has (the M6 renders stay on the volume).
            controls = controls or bool(stored.get("controls"))
            self.simple_stage(pr, "ab_pairs", [("realism2-pairs", S.realism2_pairs(self.tools, pr.ref, controls, outs),
                                                None)])
            if self.status_of(pr, "ab_pairs") != "ok":
                pr.ab_dropped = "no pairs"

    def look_alt_outs(self) -> list:
        """The outputs of the look_alt projects with usable renders, in ``--ab`` order (the same
        ``--project-outs`` list for every ``realism2-pairs`` of the run): a project of ``--projects`` whose render
        stage ended ok in this run, another one whose ``renders/render_manifest.json`` is on the volume (an earlier
        run of it with ``--ab``)."""
        outs = []
        for pr in self.ab_runs:
            if not pr.look_alt or not pr.ab_active:
                continue
            if pr.full:
                usable = self.status_of(pr, "render") == "ok"
            else:
                usable = (pr.out / "renders" / "render_manifest.json").is_file()
            if usable:
                outs.append(pr.out)
        return outs

    @staticmethod
    def pairs_complete(pr: ProjectRun, stored: dict, controls: bool, outs: list) -> bool:
        """A stored ``ab/pairs_v2.json`` that the judge phase can use as it is: a v2 pairs file with pairs whose image
        files all exist, with the control sets when ``pr`` is the control project, made over the same look_alt
        projects."""
        pairs = stored.get("pairs")
        if stored.get("kind") != "realism2_pairs" or not isinstance(pairs, list) or not pairs:
            return False
        if controls and not stored.get("controls"):
            return False
        made_over = (stored.get("look_alt") or {}).get("projects")
        # realism2-pairs without --project-outs (no look_alt project in the run) takes the project alone.
        expected = sorted(Path(o).name for o in outs) if outs else [pr.out.name]
        if isinstance(made_over, list) and sorted(made_over) != expected:
            return False
        for p in pairs:
            if not isinstance(p, dict) or not p.get("a") or not p.get("b"):
                return False
            if not ((pr.out / str(p["a"])).is_file() and (pr.out / str(p["b"])).is_file()):
                return False
        return True

    # ----- phases 8 and 9: check and realism ---------------------------------

    def check_calls(self, pr: ProjectRun) -> int:
        """Rough call count of one model's check of ``pr`` (deadline estimate only): 2 per Cycles and per polished
        view, 4 per insertion control (removal and insertion, ``--kinds controls``, M7 §8.1), 1 style-photo test."""
        views = pr.views or self.scene_views(pr)
        polished = views if pr.polish_ran else 0
        selection = read_json(pr.out / "check" / "controls.json")
        hide_sets = selection.get("hide_sets") if isinstance(selection, dict) else ""
        hide_sets = S.limit_hide_sets(hide_sets or "", S.SMOKE_CONTROL_VIEWS if self.opts.smoke else None)
        controls = len(hide_sets.split(";")) if hide_sets else 0
        return 2 * views + 2 * polished + 4 * controls + (0 if pr.ref.private else 1)

    def pair_counts(self, pr: ProjectRun) -> dict:
        data = read_json(pr.out / "ab" / "pairs_v2.json")
        pairs = data.get("pairs") if isinstance(data, dict) else data
        counts: dict = {}
        for p in pairs or []:
            if isinstance(p, dict) and p.get("set"):
                counts[p["set"]] = counts.get(p["set"], 0) + 1
        return counts

    def realism_ready(self) -> list:
        if self.opts.ab_phase == "render":
            return []
        return [pr for pr in self.ab_runs if pr.ab_active and self.status_of(pr, "ab_pairs") in ("ok", "reused")]

    def answers_incomplete(self, path: Path) -> bool:
        data = read_json(path)
        return isinstance(data, dict) and bool(data.get("incomplete"))

    def vlm_phase(self, n: int, key: str) -> None:
        if self.opts.structure:                  # 2 Nov 2026: the structure profile checks no view
            self.out(f"phase {n}: structure profile: no check")
            return
        if key not in self.opts.check_models:
            self.out(f"phase {n}: model {key} not in CHECK_MODELS: no server")
            return
        checks = [pr for pr in self.runs if pr.active and self.status_of(pr, "expected") == "ok"]
        ab = self.realism_ready()
        if not checks and not ab:
            self.out(f"phase {n}: nothing to check: no {key} server")
            return

        def fail(pr, status, note):
            if pr in checks:
                self.finish(pr, "check", status, note, merge=True, outputs=[])
            if pr in ab:
                self.finish(pr, "ab_realism", status, note, merge=True, outputs=[])

        cm = self.start_session(key, checks + [pr for pr in ab if pr not in checks], fail)
        if cm is None:
            return
        try:
            with cm as url:
                seqs = self.seqs(key)
                for pr in checks:
                    if pr.active:
                        self.check_part(pr, key, url, seqs)
                for pr in ab:
                    self.realism_part(pr, key, url, seqs)
        except SV.ServerError as exc:
            self.out(f"phase {n}: {exc}")
            status = "incomplete" if exc.reason == "deadline" else "failed"
            for pr in checks + [pr for pr in ab if pr not in checks]:
                fail(pr, status, f"server {key}: {exc.reason}")

    def check_part(self, pr: ProjectRun, key: str, url: str, seqs: int) -> None:
        if not self.can_start(S.est_calls(self.check_calls(pr), seqs)):
            self.finish(pr, "check", "incomplete", f"deadline: check ({key}) not started", merge=True, outputs=[])
            return
        steps = [(f"run {key}", S.check_run(self.tools, pr.ref, key, url, seqs)),
                 (f"preference {key}", S.preference(self.tools, pr.ref, key, url, seqs))]
        if not pr.ref.private and pr.base is None:      # the style photo test once per project, not per variant
            steps.append((f"style-photo test {key}", S.style_photo_test(self.tools, pr.ref, key, url)))
        slug = self.tools.model_slug(key)
        answers = pr.out / "check" / f"answers_{slug}.json"
        status, note = "ok", None
        cut = False
        for step, cmd in steps:
            rc = self.run_step(pr, "check", step, cmd)
            # Deadline cuts are read from the answers files, whatever the exit code (§2.2), after every step that
            # writes answers_<slug>.json: run and preference share it, and a preference that asks nothing (no
            # polished view, every answer reused) rewrites it with incomplete: false.
            if not step.startswith("style-photo"):
                cut = cut or self.answers_incomplete(answers)
            if rc == TIMEOUT_RC:
                status, note = "incomplete", f"timeout in {step}"
                break
            if rc != 0:
                status, note = "failed", f"{step} exit {rc}"
                break
        cut = cut or self.answers_incomplete(answers) or self.answers_incomplete(
            pr.out / "check" / "style_photo_test.json")
        if cut and status != "incomplete":
            status, note = "incomplete", f"deadline: {key} answers incomplete"
        out = [f"check/answers_{self.tools.model_slug(k)}.json" for k in self.check_keys()]
        self.finish(pr, "check", status, note, merge=True, outputs=out)

    def realism_part(self, pr: ProjectRun, key: str, url: str, seqs: int) -> None:
        """Every pair set of ``ab/pairs_v2.json`` (realism v2, M7 §8.2): 8 calls per pair, ``null_identical`` one
        call at a time. Deadline cuts are read from ``answers_realism2_<slug>.json``."""
        counts = self.pair_counts(pr)
        if not counts:
            self.finish(pr, "ab_realism", "failed", "no pair in ab/pairs_v2.json", merge=True, outputs=[])
            return
        if not self.can_start(S.est_realism2(sum(counts.values()), counts.get(S.NULL_IDENTICAL, 0), seqs)):
            self.finish(pr, "ab_realism", "incomplete", f"deadline: realism ({key}) not started", merge=True,
                        outputs=[])
            return
        rc = self.run_step(pr, "ab_realism", f"realism2 {key}", S.realism2(self.tools, pr.ref, key, url, seqs))
        answers = pr.out / "check" / "realism" / f"answers_realism2_{self.tools.model_slug(key)}.json"
        if rc == TIMEOUT_RC or self.answers_incomplete(answers):
            self.finish(pr, "ab_realism", "incomplete", f"deadline: realism ({key}) cut", merge=True, outputs=[])
        elif rc != 0:
            self.finish(pr, "ab_realism", "failed", f"realism2 {key} exit {rc}", merge=True, outputs=[])
        else:
            self.finish(pr, "ab_realism", "ok", merge=True, outputs=[])

    # ----- phase 10: CPU, always -----------------------------------------

    def phase10(self) -> None:
        for pr in self.runs:
            if not any((pr.out / "check").glob("answers_*.json")) or "check" not in pr.records:
                continue
            env = self.check_env()
            self.simple_stage(pr, "combine", [("combine", S.combine(self.tools, pr.ref), env),
                                              ("calibrate", S.calibrate(self.tools, pr.ref), env)], late=True)
        combined = []
        if self.opts.ab_phase != "render":
            for pr in self.ab_runs:
                if not pr.ab_active or "ab_realism" not in pr.records:
                    continue
                if not any((pr.out / "check" / "realism").glob("answers_realism2_*.json")):
                    continue
                rec = self.simple_stage(pr, "ab_combine", [("realism2-combine",
                                                            S.realism2_combine(self.tools, pr.ref), None)], late=True)
                if rec.status == "ok":
                    combined.append(pr)
            if any(pr.look_alt for pr in combined):
                self.realism_summary(combined)
        # Milestone 10: the alternatives' reports first, so the base project's report reads them (Variants).
        for pr in sorted(self.runs, key=lambda r: r.base is None):
            if pr.no_views:
                self.skip(pr, "report", "no view in this variant")
                continue
            self.stage_report(pr)

    def stage_report(self, pr: ProjectRun) -> None:
        """Stage report, for every project. A project that already ended ``incomplete`` or ``failed`` before its first
        render has nothing to report (the report exits 1, ``stages.render: not_run``): a ``warning``, so the
        deadline cut stays ``incomplete`` (resumed with the same command) instead of turning into ``failed``."""
        before = pr.terminal
        t0 = time.time()
        rc = self.run_step(pr, "report", "report", S.report(self.tools, pr.ref), late=True)
        if rc == 0:
            self.finish(pr, "report", "ok")
        elif rc == TIMEOUT_RC:
            self.finish(pr, "report", "incomplete", "timeout in report")
        elif rc == 1 and before in ("incomplete", "failed") and self.report_not_rendered(pr, t0):
            self.finish(pr, "report", "warning", "no renders in this run")
        else:
            self.finish(pr, "report", S.STAGES["report"].on_failure, f"report exit {rc}")

    @staticmethod
    def report_not_rendered(pr: ProjectRun, since: float) -> bool:
        """``final/final_manifest.json`` written by this report (not an older one) says nothing was rendered."""
        path = pr.out / "final" / "final_manifest.json"
        try:
            if path.stat().st_mtime < since - 2.0:      # 2 s: coarse file system time stamps
                return False
        except OSError:
            return False
        manifest = read_json(path)
        stages = manifest.get("stages") if isinstance(manifest, dict) else None
        return isinstance(stages, dict) and stages.get("render") == "not_run"

    def realism_summary(self, combined: list) -> None:
        """``realism2-summary`` over the combined look_alt projects, with the control project's output folder when
        its combine ended ok (else no control table: the summary reports no signal)."""
        controls = self.controls_run()
        controls_out = controls.out if controls is not None and controls in combined else None
        out_dir = self.results / "realism"
        cmd = S.realism2_summary(self.tools, [pr.ref for pr in combined if pr.look_alt], controls_out, out_dir)
        log = self.results / "logs" / "realism_summary.log"
        rc, seconds = self.exec(log, cmd, late=True)
        status = "ok" if rc == 0 else ("incomplete" if rc == TIMEOUT_RC else "failed")
        note = None if rc == 0 else f"exit {rc}"
        if rc == 0 and controls_out is None:
            note = "no control project combined: the summary has no control table"
        self.job_records["realism_summary"] = {"stage": "realism_summary", "status": status, "rc": rc,
                                               "seconds": round(seconds, 1), "note": note}
        self.out(f"realism_summary {status} {seconds:.1f}s")

    # ----- phase 11: GPU tests and the run manifest -----------------------------

    @staticmethod
    def project_state(pr: ProjectRun) -> str:
        """The project's state from its project stages only: the A/B stages of a project that is also in ``--ab``
        count in the exit code on their own, not in the project's state."""
        return ST.project_state(rec for stage, rec in pr.records.items() if stage in S.PROJECT_STAGES)

    def test_lists(self) -> dict:
        public_full = [pr for pr in self.runs if not pr.ref.private and pr.base is None]   # M10: no variant runs
        state = {pr.name: self.project_state(pr) for pr in self.runs}
        ok = [pr for pr in public_full if state[pr.name] == "ok"]

        def names(items):
            return " ".join(pr.name for pr in items)

        furnish = [pr for pr in ok if self.status_of(pr, "layout") in ("ok", "reused") and self.ai_rooms(pr)]
        polish = [pr for pr in ok if self.status_of(pr, "polish") in ("ok", "reused", "warning")
                  and pr.gate_decision in ("ok", "flagged")]
        gate = [pr for pr in public_full if self.status_of(pr, "gate") not in (None, "skipped")
                and any(s["name"] == "calibrate" for s in pr.parts.get("gate", []))]
        detect = [pr for pr in ok if self.status_of(pr, "detect") in ("ok", "warning")
                  and any(s["name"] == "detect" for s in pr.parts.get("detect", []))]
        done = [pr for pr in self.ab_runs if pr.ab_active and self.status_of(pr, "ab_realism") == "ok"
                and self.status_of(pr, "ab_combine") == "ok"]
        control = self.controls_run()
        selftest = any(pr.name == SELFTEST_ALIAS for pr in self.runs) and self.opts.private_selftest
        return {"RUN_TEST_PROJECTS": names(ok),
                "NEEDS_REVIEW_TEST_PROJECTS": names(pr for pr in public_full if state[pr.name] == "needs_review"),
                "RENDER_TEST_PROJECTS": names(ok), "FURNISH_TEST_PROJECTS": names(furnish),
                "CHECK_TEST_PROJECTS": names(ok), "POLISH_TEST_PROJECTS": names(polish),
                "GATE_TEST_PROJECTS": names(gate), "DETECT_TEST_PROJECTS": names(detect),
                "AB_TEST_PROJECTS": names(pr for pr in done if pr.look_alt),
                "AB_CONTROL_PROJECT": control.name if control is not None and control in done else "",
                "SELFTEST_TEST_ALIAS": SELFTEST_ALIAS if selftest else ""}

    def ai_rooms(self, pr: ProjectRun) -> int:
        building = read_json(pr.out / "building_furnished.json")
        if not isinstance(building, dict):
            return 0
        return len({f.get("room_id") for f in building.get("furniture") or [] if f.get("source") == "added_by_ai"})

    def test_env(self, lists: dict) -> dict:
        env = dict(lists)
        env.update(WENART_OUTPUTS=str(self.outputs_root), WENART_RESULTS=str(self.results),
                   WENART_PRIVATE_RESULTS=str(self.opts.private_results),
                   # M11 pod G3: an orchestrated run's check is the agent model alone (D8), the tests check its answers
                   CHECK_MODELS=" ".join(self.check_keys()))
        if (self.repo_root / DETECT_CALIBRATION).is_file():
            env["DETECT_CALIBRATION"] = str(self.repo_root / DETECT_CALIBRATION)
        return env

    def phase11(self) -> dict:
        """The GPU tests (full profile) after a preliminary run manifest (``final: false``) that
        ``tests/gpu/test_full_run.py`` reads; the final manifest follows the tests (``run``)."""
        lists = self.test_lists()
        self.write_manifests(lists, final=False)
        self.copy_results()
        if self.opts.smoke or not self.opts.tests:
            self.out("phase 11: no GPU tests in the smoke profile" if self.opts.smoke else "phase 11: tests off")
        else:
            self.run_tests(lists)
        return lists

    def copy_results(self) -> None:
        """One full copy of every project's small files before the GPU tests: ``test_full_run.py`` reads the
        private allow-list under ``results-private/<alias>/`` and ``full.sh``'s copy loop runs only every 300 s.
        Under the job's copy lock (``WENART_COPY_LOCK``); prints only file counts (§1.1)."""
        from wenart.run import copy as CP
        # Milestone 10: a variant's files are copied with its base project (copy.copy_project).
        refs = [pr.ref for pr in self.runs if pr.base is None] + [pr.ref for pr in self.ab_runs if not pr.full]
        try:
            with CP.copy_lock(os.environ.get("WENART_COPY_LOCK")):
                counts = CP.copy_results(refs)
            self.out(CP.summary_line(counts))
        except (OSError, TimeoutError) as exc:
            self.out(f"copy before the GPU tests failed: {type(exc).__name__}")

    def run_tests(self, lists: dict) -> None:
        env = self.test_env(lists)
        for group, attr, files in GPU_TEST_GROUPS:
            chosen = [f for f, keys in files if any(lists.get(k) for k in keys)]
            entry = {"group": group, "files": chosen, "rc": None, "status": "skipped",
                     "junit": None, "seconds": 0.0}
            if not chosen:
                self.out(f"GPU tests {group}: every project list is empty: skipped")
                self.tests.append(entry)
                continue
            junit = self.results / f"junit-{group}.xml"
            cmd = [getattr(self.tools, attr), "-m", "pytest", "-m", "gpu"] + chosen + [
                "-v", "-ra", f"--junitxml={junit}"]
            if "tests/gpu/test_detect.py" in chosen and "DETECT_CALIBRATION" not in env:
                # The calibration is the prep pod's (committed as results/detect/, M7 §9.2), never this job's.
                cmd += ["--deselect", "tests/gpu/test_detect.py::test_calibration_recorded"]
                entry["note"] = f"no committed {DETECT_CALIBRATION.as_posix()}: test_calibration_recorded deselected"
            rc, seconds = self.exec(self.results / "logs" / f"pytest-{group}.log", cmd, env, late=True)
            entry.update(rc=rc, status="passed" if rc == 0 else "failed", junit=junit.name,
                         seconds=round(seconds, 1))
            self.out(f"GPU tests {group}: {entry['status']} (rc {rc}) in {seconds:.0f} s")
            self.tests.append(entry)

    def compute_exit(self) -> int:
        states = [self.project_state(pr) for pr in self.runs]
        projects_ok = all(s in ("ok", "needs_review") for s in states)
        ab_ok = True
        for pr in self.ab_runs:
            for stage, rec in pr.records.items():
                if stage in S.AB_STAGES and stage not in S.AB_NOT_COUNTED and rec.status in ("failed", "incomplete"):
                    ab_ok = False
        if any(r["status"] in ("failed", "incomplete") for r in self.job_records.values()):
            ab_ok = False
        tests_ok = all(t["status"] != "failed" for t in self.tests)
        return 0 if projects_ok and ab_ok and tests_ok else 1

    def project_entry(self, pr: ProjectRun, details: bool) -> dict:
        entry = {"name": pr.name, "private": pr.ref.private, "state": self.project_state(pr)}
        if pr.base is not None:
            entry["variant"] = pr.variant if details else None
        if details:
            entry.update(out_dir=S.t(pr.out),
                         stages=[pr.records[s].brief() for s in S.PROJECT_STAGES + S.AGENT_STAGES if s in pr.records],
                         gate_decision=pr.gate_decision, views=pr.views or None)
            if pr.archived:
                entry["archived_outputs"] = pr.archived
        variants = [r for r in self.runs if r.base is pr]
        if variants:
            # Milestone 10: the project's alternatives (their state counts in the exit code, not in the totals).
            entry["variants"] = [self.project_entry(r, details) for r in variants]
        return entry

    def ab_entry(self, pr: ProjectRun) -> dict:
        entry = {"name": pr.name, "controls": pr.name == self.ab_controls, "look_alt": pr.look_alt,
                 "controls_rendered": pr.controls_needed, "dropped": pr.ab_dropped,
                 "stages": [pr.records[s].brief() for s in S.AB_STAGES + ("pipeline", "style", "assets")
                            if s in pr.records and (s in S.AB_STAGES or not pr.full)]}
        if pr.archived and not pr.full:
            entry["archived_outputs"] = pr.archived
        return entry

    def manifest(self, lists: dict, private: bool, final: bool) -> dict:
        # Public manifest: public projects with every detail, private aliases with their state only.
        # Private manifest ($JOB_DIR/results-private/): the private projects' details.
        projects = [self.project_entry(pr, details=private or not pr.ref.private)
                    for pr in self.runs if (pr.ref.private or not private) and pr.base is None]
        states = [p["state"] for p in projects]
        data = {"schema_version": "0.1", "kind": "private_run_manifest" if private else "run_manifest",
                "run_id": self.run_id, "job": self.opts.job_id, "git_commit": self.commit,
                "profile": self.opts.profile, "deadline": self.deadline, "started_utc": self.started_utc,
                "finished_utc": ST.utc_now() if final else None, "final": final,
                "exit_code": self.exit_code if final else None, "projects": projects,
                "totals": {s: states.count(s) for s in ST.PROJECT_STATES}}
        if not private:
            data.update(ab_phase=self.opts.ab_phase, ab_controls=self.ab_controls,
                        ab=[self.ab_entry(pr) for pr in self.ab_runs],
                        realism_summary=self.job_records.get("realism_summary"),
                        phases=list(self.phases), servers=list(self.servers), tests=list(self.tests),
                        test_lists=lists, force=sorted(self.opts.force), gpu=self.gpu_entry())
        return data

    def gpu_entry(self) -> Optional[dict]:
        """The GPU the estimates were scaled for (None when no deadline or server needed it)."""
        if self._gpu is None and self._speed is None:
            return None
        entry = {"name": (self._gpu or {}).get("name"), "memory_mib": (self._gpu or {}).get("memory_mib")}
        if self._speed is not None:
            entry.update(speed=self._speed["speed"], speed_of=self._speed.get("matched"))
        entry["seqs"] = dict(self._seqs)
        return entry

    def write_manifests(self, lists: dict, final: bool) -> None:
        ST.write_json(self.results / "run_manifest.json", self.manifest(lists, private=False, final=final))
        if any(pr.ref.private for pr in self.runs) and self.job_dir is not None:
            ST.write_json(self.job_dir / "results-private" / "_run_manifest.json",
                          self.manifest(lists, private=True, final=final))


# --------------------------------------------------------------------------
# Entry point used by ``python -m wenart.run pod``
# --------------------------------------------------------------------------

def run_pod(opts: RunOptions, *, out: Optional[Callable[[str], None]] = None, **kwargs) -> int:
    """Run the orchestrator; every exception is caught (§1.1): with a private project in the run the
    traceback goes to ``$JOB_DIR/results-private/_logs/orchestrator.log`` and stdout only gets
    ``orchestrator error <ExceptionType>``; exit 1 (2 for bad options)."""
    out = out or (lambda line: print(line, flush=True))
    orch = None
    try:
        orch = Orchestrator(opts, out=out, **kwargs)
        return orch.run()
    except RunError as exc:
        out(f"orchestrator: {exc}")
        return 2
    except Exception as exc:  # noqa: BLE001 - the job must end with its manifests and the EXIT-trap copy
        private = bool(split_names(opts.private)) or opts.private_selftest
        if private:
            job_dir = Path(opts.job_dir) if opts.job_dir else (Path(opts.results).parent if opts.results else None)
            if job_dir is not None:
                log = job_dir / "results-private" / "_logs" / "orchestrator.log"
                log.parent.mkdir(parents=True, exist_ok=True)
                with open(log, "a", encoding="utf-8") as fh:
                    fh.write(f"[{ST.utc_now()}] {traceback.format_exc()}\n")
            out(f"orchestrator error {type(exc).__name__}")
        else:
            out(f"orchestrator error {type(exc).__name__}: {exc}")
            out(traceback.format_exc())
        if orch is not None and orch.results is not None:
            try:
                orch.exit_code = 1
                orch.write_manifests(orch.test_lists(), final=True)
            except Exception:  # noqa: BLE001 - best effort; the error above is the one that counts
                pass
        return 1
