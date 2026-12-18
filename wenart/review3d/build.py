"""The built model for the views: the pre-flight's CPU path up to the bare Blender build (or a build of a given building
JSON, to look at the model again after edits).

``ensure_build`` returns ``{"project_out", "scene", "built", "seconds", "reused", "stages"}``:

* without ``building``: the pre-flight's own stage functions ``reading``, ``cpu_stages``, ``stair_walk`` and ``build``
  (``wenart.preflight.stages``) into ``<work>/outputs/<p>``; a finished build there is reused unless ``fresh``. The
  build is the structure profile's bare build (``WENART_BARE_BUILD=1``: no furniture, no decor, the drawn fixed
  equipment stays) and, for a view-only build, without the build's own previews (``WENART_BUILD_NO_PREVIEW=1``, the
  switch the pre-flight sets itself from 7 levels up). Not skipped, because no supported switch exists: the style, fit,
  assets, decor and refit stages (about 20 s on real19); they make ``building_final.json`` the build reads.
* with ``building`` (a ``building_final.json``-like file, e.g. after typed edits): ``python -m wenart.blender.cli
  build`` of that file into ``<work>/<p>/review3d/build`` with the same switches. The drawings come from
  ``project_out`` (default ``<work>/outputs/<p>``), which the edits do not change.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

REPO = Path(__file__).resolve().parents[2]
VIEW_STAGES = ("reading", "cpu_stages", "stair_walk", "build")


def review_dir(work, project) -> Path:
    return Path(work) / project / "review3d"


def finished(project_out: Path) -> bool:
    """A build is there and not older than the reading it stands on (a packet may read the project again at a newer commit)."""
    out = Path(project_out)
    scene = out / "scene"
    if not ((scene / "scene.blend").is_file() and (scene / "building_built.json").is_file()):
        return False
    newer = [f for f in (out / "building.json", out / "building_final.json") if f.is_file() and f.stat().st_mtime > (scene / "scene.blend").stat().st_mtime]
    return not newer


def build_env(blender: str) -> dict:
    return {"WENART_BLENDER": blender, "WENART_BARE_BUILD": "1", "WENART_PREVIEW_CPU": "1",
            "WENART_BUILD_NO_PREVIEW": "1"}


def run_preflight_path(project: str, work: Path, blender: Optional[str], fresh: bool) -> dict:
    """The pre-flight's reading, CPU stages, stair walk and build for ``project`` in ``work``."""
    from wenart import preflight as PF
    from wenart.preflight import stages as ST

    os.environ["WENART_OUTPUTS_ARCHIVE"] = str(Path(work) / "outputs-archive")
    os.environ["WENART_BUILD_NO_PREVIEW"] = "1"          # view-only build: no per-level previews
    ctx = PF.Context(project=project, work=Path(work), blender=blender)
    ctx.data["sheets"] = False
    if fresh:
        shutil.rmtree(ctx.out, ignore_errors=True)
    rep = PF.run_stages([s for s in ST.STAGES if s.name in VIEW_STAGES], ctx)
    PF.write_report(ctx, rep)
    return rep


def build_building(project: str, building: Path, work: Path, blender: str, project_out: Path, assets: Optional[Path] = None,
                   fresh: bool = False) -> Path:
    """Build ``building`` into ``<work>/<p>/review3d/build``; returns the scene folder (``RuntimeError`` on a failed build)."""
    out = review_dir(work, project) / "build"
    if fresh:
        shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    style = Path(project_out) / "style.json"
    cmd = [sys.executable, "-m", "wenart.blender.cli", "build", "--building", str(building), "--style", str(style),
           "--assets", str(assets or Path(work) / "assets"), "--out", str(out), "--preview-samples", "4",
           "--camera-policy", "search", "--brief", str(REPO / "projects" / project), "--reuse"]
    log = review_dir(work, project) / "build.log"
    with open(log, "wb") as fh:
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=str(REPO),
                            env={**os.environ, **build_env(blender), "PYTHONPATH": str(REPO)}).returncode
    if rc != 0 or not (out / "scene.blend").is_file():
        raise RuntimeError(f"the build of {building} failed (exit {rc}), see {log}")
    return out


def ensure_build(project: str, work, blender: Optional[str] = None, building=None, fresh: bool = False,
                 project_out=None) -> dict:
    from wenart.preflight import stages as ST
    from wenart.preflight import Context

    work = Path(work)
    exe = ST.blender_path(Context(project=project, work=work, blender=blender))
    if exe is None:
        raise RuntimeError(f"no Blender: give --blender or set WENART_BLENDER (default {ST.DEFAULT_BLENDER})")
    rdir = review_dir(work, project)
    rdir.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    if building:
        pout = Path(project_out or work / "outputs" / project)
        if not (pout / "style.json").is_file():
            raise RuntimeError(f"--building needs the project's output ({pout}) for its style and drawings: give --project-out")
        scene = build_building(project, Path(building), work, exe, pout, fresh=fresh)
        return {"project_out": pout, "scene": scene / "scene.blend", "built": scene / "building_built.json",
                "seconds": {"build": round(time.monotonic() - t0, 1)}, "reused": False, "stages": [], "blender": exe}
    pout = work / "outputs" / project
    if finished(pout) and not fresh:
        return {"project_out": pout, "scene": pout / "scene" / "scene.blend", "built": pout / "scene" / "building_built.json",
                "seconds": {}, "reused": True, "stages": [], "blender": exe}
    rep = run_preflight_path(project, work, exe, fresh)
    bad = [r for r in rep["stages"] if r["status"] in ("failed", "stop_review")]
    if bad or not finished(pout):
        raise RuntimeError(f"the build of {project} stopped at {bad[0]['name'] if bad else 'build'}: "
                           f"{bad[0]['note'] if bad else 'no scene.blend'}")
    secs = {r["name"]: r["seconds"] for r in rep["stages"]}
    (rdir / "build_times.json").write_text(json.dumps({"seconds": secs, "total": rep["seconds"]}, indent=1), encoding="utf-8")
    return {"project_out": pout, "scene": pout / "scene" / "scene.blend", "built": pout / "scene" / "building_built.json",
            "seconds": secs, "reused": False, "stages": rep["stages"], "blender": exe}
