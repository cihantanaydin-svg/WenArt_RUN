"""A renders folder holds only the run's own renders (looks round L8, 15 Dec 2026).

Why: real13 and real19 of the run of 15 Dec 2026 listed ext_1, ext_2, ext_7 (real13) and ext_1, ext_3, ext_4 (real19)
under ``dropped_stale`` ("no such camera in the scene"), yet their files lay beside today's renders under the same
names, byte-identical to the 13 / 14 Dec runs; a sheet listed them by file name and showed them as today's. The
manifest said the right thing and the folder said another.

What: the files of a camera that is no longer a view of the scene (its entry dropped: ``dropped_stale``) move into
``<renders>/stale/<camera>/`` with a ``stale.json`` (the reason, the scene hash and render key of the entry, the run
it came from when known, the files and their newest modified time). Nothing is deleted. The manifest item says where
the files went (``stale_dir``) and the contract ``wenart.schema.contracts.check_render_stale`` holds that no dropped
camera has a live file beside the renders.

How: ``stash`` moves one camera (``wenart.blender.render.RenderRun`` calls it before rendering, and at the deadline);
``sweep`` does the same for a folder whose manifest already lists items with files beside (an older run's folder; the
copy of the results and ``python -m wenart.stale_renders sweep <folder>`` call it); ``live_previews`` is the one way to
list the previews of a folder by name: it takes the manifest's ``renders`` only and never looks into ``stale/``.
Pure Python (no Blender, no numpy): it runs inside Blender's Python and in the cloud session alike.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Optional

STALE_DIR = "stale"
STALE_JSON = "stale.json"
MANIFEST = "render_manifest.json"
RUN_ID_ENV = "WENART_RUN_ID"       # the job that moves the files (``moved_by_run``); ``from_run`` only when the item names it
# The files one camera leaves in a renders folder: ``<camera>.png`` and ``<camera><suffix>`` (the same names as
# ``wenart.blender.render.RenderRun.files``; a test holds the two lists together).
CAMERA_SUFFIXES = ("_passes.exr", "_preview.jpg", "_alt_preview.jpg", "_depth.png", "_depth_mm.png", "_index.png",
                   "_normal.png")


def camera_files(folder, camera: str) -> list[Path]:
    """The files of ``camera`` directly in ``folder`` (``ext_1`` never matches ``ext_10``); sorted."""
    folder = Path(folder)
    names = [f"{camera}.png"] + [f"{camera}{s}" for s in CAMERA_SUFFIXES]
    return [folder / n for n in sorted(names) if (folder / n).is_file()]


def read_manifest(folder) -> Optional[dict]:
    try:
        data = json.loads((Path(folder) / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def live_cameras(manifest: Optional[dict], include_stale_build: bool = False) -> list[str]:
    """The cameras of the manifest's ``renders`` (the views of this run); an entry carried over from another scene
    build (``stale_build``) is no live view unless asked for."""
    out = []
    for e in (manifest or {}).get("renders") or []:
        if isinstance(e, dict) and e.get("camera") and (include_stale_build or e.get("stale_build") is None):
            out.append(e["camera"])
    return out


def dropped_cameras(manifest: Optional[dict]) -> list[str]:
    return [d["camera"] for d in (manifest or {}).get("dropped_stale") or [] if isinstance(d, dict) and d.get("camera")]


def live_previews(folder, suffix: str = "_preview.jpg") -> list[tuple[str, Path]]:
    """``[(camera, path)]`` of the previews of ``folder`` that are views of this run: with a manifest, the cameras of
    its ``renders`` (a dropped camera is never listed, a file the manifest does not name is no view); without one,
    every ``*<suffix>`` directly in the folder. ``stale/`` is never entered. Sorted by camera."""
    folder = Path(folder)
    manifest = read_manifest(folder)
    if manifest is not None and isinstance(manifest.get("renders"), list):
        cams = live_cameras(manifest)
    elif folder.is_dir():
        cams = [p.name[:-len(suffix)] for p in folder.iterdir() if p.is_file() and p.name.endswith(suffix)
                and not (suffix == "_preview.jpg" and p.name.endswith("_alt_preview.jpg"))]
    else:
        cams = []
    out = []
    for cam in sorted(set(cams)):
        p = folder / f"{cam}{suffix}"
        if p.is_file():
            out.append((cam, p))
    return out


def _utc(ts: float) -> str:
    return _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _target(folder: Path, camera: str, scene_sha256) -> Path:
    """``stale/<camera>``; when it already holds another build's files, the next free ``stale/<camera>.<n>``."""
    base = folder / STALE_DIR / camera
    n = 1
    dest = base
    while dest.exists():
        try:
            held = json.loads((dest / STALE_JSON).read_text(encoding="utf-8")).get("scene_sha256")
        except (OSError, ValueError, AttributeError):
            held = None
        if held == scene_sha256:
            return dest
        n += 1
        dest = folder / STALE_DIR / f"{camera}.{n}"
    return dest


def stash(folder, camera: str, *, reason: str, scene_sha256: Optional[str] = None, render_key: Optional[str] = None,
          from_run: Optional[str] = None) -> Optional[dict]:
    """Move the files of ``camera`` from ``folder`` into ``<folder>/stale/<camera>/`` and write its ``stale.json``.
    Returns ``{"stale_dir": "stale/<camera>", "files": [names], "from_run", "files_modified_utc"}`` for the manifest
    item, or None when the camera has no file beside the renders. Moved, never deleted."""
    folder = Path(folder)
    files = camera_files(folder, camera)
    if not files:
        return None
    dest = _target(folder, camera, scene_sha256)
    dest.mkdir(parents=True, exist_ok=True)
    newest = max(p.stat().st_mtime for p in files)
    moved_by = os.environ.get(RUN_ID_ENV) or None
    names = []
    for p in files:
        shutil.move(str(p), str(dest / p.name))
        names.append(p.name)
    old: list = []
    try:
        old = list(json.loads((dest / STALE_JSON).read_text(encoding="utf-8")).get("files") or [])
    except (OSError, ValueError, AttributeError):
        pass
    rec = {"camera": camera, "reason": reason, "scene_sha256": scene_sha256, "render_key": render_key,
           "from_run": from_run, "moved_by_run": moved_by, "files": sorted(set(old) | set(names)), "files_modified_utc": _utc(newest),
           "moved_utc": _utc(_dt.datetime.now(_dt.timezone.utc).timestamp()),
           "note": "files of a camera that is no longer a view of the scene; moved out of the renders folder so no "
                   "reader takes them for this run's renders (wenart.stale_renders); never deleted"}
    (dest / STALE_JSON).write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"stale_dir": dest.relative_to(folder).as_posix(), "files": rec["files"], "from_run": from_run, "moved_by_run": moved_by,
            "files_modified_utc": rec["files_modified_utc"]}


def stale_files(folder, item: dict) -> list[str]:
    """The names a ``dropped_stale`` item stands for now: those in its ``stale_dir``, else the ones still beside the
    renders (an item written before this round)."""
    folder = Path(folder)
    d = item.get("stale_dir")
    if d:
        p = folder / d
        return sorted(f.name for f in p.iterdir() if f.is_file() and f.name != STALE_JSON) if p.is_dir() else []
    return sorted(f.name for f in camera_files(folder, item.get("camera") or ""))


def sweep(folder) -> list[dict]:
    """Move the files that sit beside the renders of every camera the manifest lists under ``dropped_stale`` (and not
    under ``renders``) into ``stale/``, and write ``stale_dir`` into the manifest items. Returns the items moved.
    Idempotent; nothing without a manifest."""
    folder = Path(folder)
    manifest = read_manifest(folder)
    if manifest is None:
        return []
    live = set(live_cameras(manifest, include_stale_build=True))
    moved = []
    for item in manifest.get("dropped_stale") or []:
        cam = item.get("camera") if isinstance(item, dict) else None
        if not cam or cam in live:
            continue
        got = stash(folder, cam, reason=str(item.get("reason") or "dropped from the manifest"),
                    scene_sha256=item.get("scene_sha256"), render_key=item.get("render_key"))
        if got is not None:
            item.update(got)
            moved.append(item)
    if moved:
        (folder / MANIFEST).write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    return moved


def main(argv: Optional[list] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or args[0] != "sweep":
        print("usage: python -m wenart.stale_renders sweep <renders folder>", file=sys.stderr)
        return 2
    moved = sweep(args[1])
    for item in moved:
        print(f"stale_renders: {item['camera']}: {len(item['files'])} file(s) -> {item['stale_dir']}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
