"""First look 1A (Milestone 16, 18 Dec 2026): the AI paints the photograph over the 3D model, at full strength.

What: ``python -m wenart.polish first_look`` repaints a list of Cycles renders that are already on the volume with the
polish models of ``polish.yaml`` (Z-Image-Turbo + Fun-Controlnet-Union-2.1) on the rungs of ``ladder_first_look``:
strength 1.0 (8 forwards, from pure noise: the picture is made from the prompt and ONE control image), 0.875 and 0.75,
each with the ``geometry`` (lines) control and with the ``depth`` control (the pipeline takes one control image per call,
see the ladder's comment in ``polish.yaml``). No Blender runs; nothing is decided: the change gate measures every attempt
(all its metrics, the share of kept lines first) and rejects nothing, no rung is "the final" (``decision:
measured_only``). The user looks at the pictures and judges the approach.

Views come as ``project:cam,cam project:cam`` (``parse_view_list``) and are made in a round-robin order over the projects
(``interleave``), so a deadline cut still leaves a spread. For every wanted view (``resolve_view``):

- ``controls_from: passes``: the render's PNG and its index / depth / normal passes are on the volume (listed in
  ``render_manifest.json`` or found by name): the normal path (the geometry control and the gate of phase 3);
- ``controls_from: render``: the passes are gone. The committed preview JPEG ``results/baseline/latest/final/<p>/
  <cam>_final_preview.jpg`` (or the volume's PNG when there is one) is the Cycles render; the lines are its Canny edges, the
  depth is the gate's own monocular depth model (``wenart/gate/models.yaml``) turned into a pseudo depth pass, and the gate's
  reference edges are the render's long Canny edges (``RenderGate``).

The first view is made rung 1 first, end to end (models, generation, gate, preview written to disk): a failure there stops
the run (fail fast), before the other views cost anything. The run honours ``WENART_DEADLINE``. It writes the inventory of
what the volume holds (``inventory``: cameras and pass counts per project folder, no document names).

Everything the run needs from outside comes through ``Deps`` so the CPU tests run it with fakes.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Optional

import numpy as np

from wenart import views as V
from wenart.polish import config as PC
from wenart.polish import controls as CT
from wenart.polish import prompt as PR
from wenart.polish import schedule as S
from wenart.polish import sizing as SZ

SCHEMA = "first_look/0.1"
MANIFEST_NAME = "first_look_manifest.json"
INVENTORY_NAME = "inventory.json"
FIRST_RUNG_NAME = "first_rung_ok.json"
COMMITTED = "results/baseline/latest"
DECISION = "measured_only"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*$")
DEFAULT_VIEW_LIST = ("real13:ext_1,ext_2,ext_4,ext_5,ext_7,ext_9 real19:ext_1,ext_2,ext_5,ext_6 "
                     "real10:cam_r_L0_salon_1,cam_r_L0_mutfak_1,cam_r_L0_e_yatak_od_1,cam_r_L0_banyo_1,cam_r_L-1_salon_2")
PASS_SUFFIXES = {"png": "", "depth_mm": "_depth_mm", "index": "_index", "normal": "_normal"}


class FirstLookError(Exception):
    """A problem with the inputs that stops the run before any GPU work."""


# --------------------------------------------------------------------------
# The view list
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class ViewSpec:
    project: str
    camera: str

    @property
    def tag(self) -> str:
        return f"{self.project}__{self.camera}"


def parse_view_list(text: str) -> list[ViewSpec]:
    """``"real13:ext_1,ext_2 real19:ext_1"`` (spaces or ``;`` between groups) -> specs in the order written, duplicates
    dropped. A name is letters, digits, ``_``, ``-`` and ``.`` (it becomes part of file names); ValueError otherwise."""
    specs: list[ViewSpec] = []
    for group in re.split(r"[\s;]+", (text or "").strip()):
        if not group:
            continue
        project, sep, cams = group.partition(":")
        if not sep or not cams:
            raise ValueError(f"view list item {group!r}: expected project:cam[,cam...]")
        if not NAME_RE.match(project):
            raise ValueError(f"view list: bad project name {project!r}")
        for cam in cams.split(","):
            if not NAME_RE.match(cam):
                raise ValueError(f"view list: bad camera name {cam!r} (project {project})")
            spec = ViewSpec(project, cam)
            if spec not in specs:
                specs.append(spec)
    if not specs:
        raise ValueError("the view list is empty")
    return specs


def interleave(specs: list[ViewSpec]) -> list[ViewSpec]:
    """Round-robin over the projects (in order of first appearance), each project's cameras in the order written."""
    queues: dict[str, list[ViewSpec]] = {}
    for s in specs:
        queues.setdefault(s.project, []).append(s)
    out: list[ViewSpec] = []
    while any(queues.values()):
        for q in queues.values():
            if q:
                out.append(q.pop(0))
    return out


def select_rungs(attempts: list[dict], spec: Optional[str]) -> list[tuple[int, dict]]:
    """``[(k, rung)]``: every rung (k = its place in the ladder, from 1), or the 1-based numbers of ``spec`` ("1,2,5")."""
    numbered = list(enumerate(attempts, 1))
    if not spec or not str(spec).strip():
        return numbered
    try:
        want = [int(x) for x in re.split(r"[,\s]+", str(spec).strip()) if x]
    except ValueError as exc:
        raise ValueError(f"rungs {spec!r}: numbers expected") from exc
    bad = [k for k in want if not 1 <= k <= len(attempts)]
    if bad:
        raise ValueError(f"rungs {spec!r}: the ladder has {len(attempts)} rungs, no rung {bad}")
    return [(k, attempts[k - 1]) for k in sorted(set(want))]


# --------------------------------------------------------------------------
# The inventory of the volume
# --------------------------------------------------------------------------

def _stamp(mtime: Optional[float]) -> Optional[str]:
    return None if mtime is None else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(mtime))


def inventory(outputs_root) -> dict:
    """What the volume holds under ``outputs/``: per project folder the cameras of ``renders/render_manifest.json`` and the
    counts of ``<cam>.png``, ``*_depth_mm.png``, ``*_index.png`` and ``*_normal.png`` with the newest modification time.
    Camera and folder names only."""
    root = Path(outputs_root)
    projects: dict = {}
    if root.is_dir():
        for d in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))):
            renders = d / "renders"
            cameras: Optional[list] = None
            manifest = renders / "render_manifest.json"
            if manifest.is_file():
                try:
                    cameras = [e.get("camera") for e in json.loads(manifest.read_text(encoding="utf-8")).get("renders", [])]
                except (OSError, ValueError):
                    cameras = None
            counts = {k: 0 for k in ("png", "depth_mm", "index", "normal")}
            newest = {k: None for k in counts}
            if renders.is_dir():
                for f in renders.glob("*.png"):
                    name = f.stem
                    if name.endswith("_depth_mm"):
                        kind = "depth_mm"
                    elif name.endswith("_index"):
                        kind = "index"
                    elif name.endswith("_normal"):
                        kind = "normal"
                    elif name.endswith(("_depth", "_mask")) or "_control" in name:
                        continue
                    else:
                        kind = "png"
                    counts[kind] += 1
                    m = f.stat().st_mtime
                    if newest[kind] is None or m > newest[kind]:
                        newest[kind] = m
            projects[d.name] = {
                "cameras": cameras, "render_manifest": manifest.is_file(), "counts": counts,
                "newest": {k: _stamp(v) for k, v in newest.items()},
                "scene_manifest": (d / "scene" / "scene_manifest.json").is_file(),
                "building_final": (d / "building_final.json").is_file()}
    return {"outputs": root.name, "projects": projects, "generated_utc": _stamp(time.time())}


# --------------------------------------------------------------------------
# Pure image helpers
# --------------------------------------------------------------------------

def long_edges(canny, min_px: int) -> np.ndarray:
    """Canny edge pixels (bool) that belong to an 8-connected line of at least ``min_px`` pixels."""
    import cv2
    a = np.asarray(canny, dtype=bool)
    if min_px <= 1 or not a.any():
        return a.copy()
    n, labels, stats, _ = cv2.connectedComponentsWithStats(a.astype(np.uint8), connectivity=8)
    keep = np.zeros(n, dtype=bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= int(min_px)
    return keep[labels]


def pseudo_depth_mm(disparity, near_mm: float = 1000.0, floor: float = 0.05) -> np.ndarray:
    """A uint16 millimetre depth pass from a monocular model's relative disparity (bigger = nearer): the disparity is
    normalised to 0..1 between its 2nd and 98th percentile and ``depth = near_mm / (floor + (1 - floor) * disparity)``.
    Only the order of the depths and their rough ratios mean anything (it feeds a control image and nothing metric)."""
    d = np.asarray(disparity, dtype=np.float64)
    fin = np.isfinite(d)
    if not fin.any():
        raise ValueError("pseudo_depth_mm: the disparity map has no finite value")
    lo, hi = np.percentile(d[fin], [2.0, 98.0])
    n = np.clip((np.where(fin, d, lo) - lo) / max(float(hi - lo), 1e-9), 0.0, 1.0)
    z = float(near_mm) / (float(floor) + (1.0 - float(floor)) * n)
    return np.clip(np.rint(z), 1, 65535).astype(np.uint16)


def kept_lines(metrics: Optional[dict]) -> dict:
    """The gate's share of kept lines of one comparison: ``{"edges_global", "edges_ref_px", "edges_regions": {region: share},
    "edges_region_min", "edges_region_min_id", "mode"}`` (the region values are the phase-3 building shell's regions when the
    gate compared those; ``mode`` is the structure region's mode or None)."""
    m = metrics or {}
    e = m.get("edges") if isinstance(m.get("edges"), dict) else {}
    regions = {k: v for k, v in (e.get("regions") or {}).items() if isinstance(v, (int, float))}
    lowest = min(regions.items(), key=lambda kv: kv[1]) if regions else (None, None)
    sr = m.get("structure_region") if isinstance(m.get("structure_region"), dict) else {}
    return {"edges_global": e.get("global"), "edges_ref_px": (e.get("ref_px") or {}).get("global"),
            "edges_regions": regions, "edges_region_min": lowest[1], "edges_region_min_id": lowest[0],
            "mode": sr.get("mode"), "error": e.get("error")}


# --------------------------------------------------------------------------
# Project context and view resolution
# --------------------------------------------------------------------------

def _read_json(path) -> Optional[dict]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


@dataclass
class Context:
    """What one project gives: the scene manifest, the building, the render entries and where each came from."""
    project: str
    out: Path
    render_dir: Path
    scene: dict
    building: dict
    entries: dict                      # camera -> render-manifest entry of the volume
    manifest: Optional[dict]           # the volume's render manifest
    committed_entries: dict            # camera -> entry of the committed render manifest
    sources: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    scene_path: Optional[Path] = None   # the scene manifest file the kinds (index -> element) come from

    @property
    def style_profile(self) -> dict:
        return self.scene.get("style_profile") or {}

    def camera(self, name: str) -> dict:
        return next((c for c in self.scene.get("cameras") or [] if c.get("name") == name), {})

    def entry(self, name: str) -> dict:
        return self.entries.get(name) or self.committed_entries.get(name) or {}


def load_context(project: str, outputs_root, repo_root) -> Context:
    """The project's inputs: the volume's ``outputs/<p>`` first, the repo's committed copies
    (``results/baseline/latest``) for what the volume no longer holds."""
    outputs_root, repo_root = Path(outputs_root), Path(repo_root)
    out = outputs_root / project
    committed = repo_root / COMMITTED
    warnings: list[str] = []
    sources: dict = {}
    scene_path = out / "scene" / "scene_manifest.json"
    scene = _read_json(scene_path)
    sources["scene"] = "volume"
    if scene is None:
        scene_path = committed / "renders" / project / "scene_manifest.json"
        scene = _read_json(scene_path)
        sources["scene"] = "committed"
    if scene is None:
        scene, sources["scene"], scene_path = {}, "none", None
        warnings.append(f"{project}: no scene manifest (volume or committed): prompt words fall back to 'room' / no style")
    building = None
    bpath = V.scene_building_path(scene, out) if scene else None
    candidates = [bpath, out / "building_final.json", committed / "furniture" / project / "building_final.json",
                  repo_root / "results" / "furniture" / project / "building_final.json"]
    for cand in candidates:
        if cand is not None and Path(cand).is_file():
            building = _read_json(cand)
            if building is not None:
                sources["building"] = "volume" if str(cand).startswith(str(outputs_root)) else "committed"
                break
    if building is None:
        building, sources["building"] = {}, "none"
        warnings.append(f"{project}: no building JSON: room types are unknown")
    manifest = _read_json(out / "renders" / "render_manifest.json")
    entries = {e["camera"]: e for e in (manifest or {}).get("renders", []) if e.get("camera")}
    cm = _read_json(committed / "renders" / project / "render_manifest.json")
    cmap = {e["camera"]: e for e in (cm or {}).get("renders", []) if e.get("camera")}
    return Context(project=project, out=out, render_dir=out / "renders", scene=scene, building=building, entries=entries,
                   manifest=manifest, committed_entries=cmap, sources=sources, warnings=warnings, scene_path=scene_path)


@dataclass
class Resolved:
    """One view ready to polish: a ``views.View`` and where its pixels and controls come from."""
    view: V.View
    controls_from: str                 # passes | render
    render_source: str                 # volume_manifest | volume_files | volume_png | committed_jpg
    notes: list = field(default_factory=list)
    scene_cam: dict = field(default_factory=dict)


def _png_size(path) -> tuple[int, int]:
    from PIL import Image
    with Image.open(path) as im:
        return im.size


def resolve_view(ctx: Context, camera: str, work_dir, repo_root, depth_fn: Optional[Callable], fl_cfg: dict) -> Resolved:
    """The rule for every wanted view: (a) the PNG and its passes are on the volume -> the normal path (the view is built
    from its files when ``render_manifest.json`` no longer lists it); (b) otherwise the render is the volume's PNG or the
    committed preview JPEG, and the controls are made from the render itself. FirstLookError when there is no image."""
    repo_root = Path(repo_root)
    scene_cam = ctx.camera(camera)
    level = (ctx.entry(camera).get("level_id")) or scene_cam.get("level_id")
    files = {k: ctx.render_dir / f"{camera}{suf}.png" for k, suf in PASS_SUFFIXES.items()}
    entry = ctx.entries.get(camera)
    if entry is not None:
        try:
            view = V.view_from_entry(entry, ctx.render_dir, level_id=level, manifest=ctx.manifest)
        except (V.StaleRender, KeyError, ValueError) as exc:
            entry_note = f"manifest entry unusable ({type(exc).__name__}: {exc})"
        else:
            if all(p.is_file() for p in (view.png, view.index, view.depth_mm, view.normal)):
                return Resolved(view, "passes", "volume_manifest", scene_cam=scene_cam)
            entry_note = "manifest entry lists files that are gone"
    else:
        entry_note = "not in render_manifest.json"
    if all(p.is_file() for p in files.values()):
        w, h = _png_size(files["png"])
        index = V.read_index(files["index"])
        sha = hashlib.sha256(files["png"].read_bytes()).hexdigest()
        built = {"camera": camera, "png": files["png"].name, "index_png": files["index"].name, "resolution": [w, h],
                 "room_id": ctx.entry(camera).get("room_id") or scene_cam.get("room_id"), "level_id": level,
                 "index_stats": {str(k): v for k, v in V.compute_index_stats(index).items()},
                 "files": {"depth_mm": files["depth_mm"].name, "normal": files["normal"].name},
                 "render_key": "files:" + sha[:16], "hidden": [], "plugged": []}
        view = V.view_from_entry(built, ctx.render_dir, level_id=level)
        return Resolved(view, "passes", "volume_files", notes=[f"view built from its files ({entry_note})"],
                        scene_cam=scene_cam)
    # (b) no passes: the render alone.
    if files["png"].is_file():
        src, source = files["png"], "volume_png"
    else:
        src = repo_root / COMMITTED / "final" / ctx.project / f"{camera}_final_preview.jpg"
        source = "committed_jpg"
        if not src.is_file():
            raise FirstLookError(f"{ctx.project}:{camera}: no render (no PNG on the volume, no committed preview JPEG)")
    if depth_fn is None:
        raise FirstLookError(f"{ctx.project}:{camera}: the passes are gone and no depth model is available")
    rgb = V.read_rgb(src)
    h, w = rgb.shape[:2]
    disp = np.asarray(depth_fn(rgb), dtype=np.float32)
    if disp.shape != (h, w):
        raise FirstLookError(f"{ctx.project}:{camera}: the depth model gave {disp.shape}, the render is {(h, w)}")
    pd = fl_cfg.get("pseudo_depth") or {}
    depth_mm = pseudo_depth_mm(disp, float(pd.get("near_mm", 1000.0)), float(pd.get("floor", 0.05)))
    vdir = Path(work_dir) / "render_views" / ctx.project
    vdir.mkdir(parents=True, exist_ok=True)
    png = V.write_png_rgb(vdir / f"{camera}.png", rgb)
    V.write_png16(vdir / f"{camera}_index.png", np.zeros((h, w), dtype=np.uint16))
    V.write_png16(vdir / f"{camera}_depth_mm.png", depth_mm)
    flat = np.zeros((h, w, 3), dtype=np.float64)
    flat[:] = (0.0, -1.0, 0.0)                               # every pixel a wall facing the camera: no turn edge
    V.write_png_rgb(vdir / f"{camera}_normal.png", V.encode_normal(flat, np.ones((h, w), dtype=bool)))
    view = V.View(camera=camera, room_id=ctx.entry(camera).get("room_id") or scene_cam.get("room_id"), level_id=level,
                  size=(w, h), png=Path(png), index=vdir / f"{camera}_index.png", depth_mm=vdir / f"{camera}_depth_mm.png",
                  normal=vdir / f"{camera}_normal.png", index_stats={},
                  render_key="render:" + hashlib.sha256(rgb.tobytes()).hexdigest()[:16])
    return Resolved(view, "render", source, notes=[f"no passes ({entry_note}): controls made from the render"],
                    scene_cam=scene_cam)


FULL_JPG_QUALITY = 95        # full-size rung images come back as JPEG at this quality (edges are measured on them)
PASS_FILES = ("{cam}.png", "{cam}_index.png", "{cam}_depth_mm.png", "{cam}_normal.png")


def write_full_jpg(rgb, path, quality: int = FULL_JPG_QUALITY) -> Path:
    """The image at its full size as a JPEG of ``quality`` (95: about 1 MB at 1920x1080)."""
    from PIL import Image
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.ascontiguousarray(np.asarray(rgb, dtype=np.uint8)[:, :, :3])).save(path, "JPEG", quality=int(quality))
    return path


def export_passes(res: "Resolved", ctx: Context, out_dir) -> dict:
    """Copy a passes view's render PNG and its three passes, and the project's scene manifest (the file the gate and
    ``views.index_table`` read the element kinds from), to ``<out_dir>/<project>/passes/`` (the job takes that folder
    home so the fidelity measure can be calibrated on the CPU). Returns ``{"dir", "files": {name: bytes}}``."""
    import shutil
    dest = Path(out_dir) / ctx.project / "passes"
    dest.mkdir(parents=True, exist_ok=True)
    cam = res.view.camera
    files: dict = {}
    for tmpl, src in zip(PASS_FILES, (res.view.png, res.view.index, res.view.depth_mm, res.view.normal)):
        target = dest / tmpl.format(cam=cam)
        shutil.copyfile(src, target)
        files[target.name] = target.stat().st_size
    if ctx.scene_path is not None and Path(ctx.scene_path).is_file() and not (dest / "scene_manifest.json").is_file():
        shutil.copyfile(ctx.scene_path, dest / "scene_manifest.json")
        files["scene_manifest.json"] = (dest / "scene_manifest.json").stat().st_size
    return {"dir": f"{ctx.project}/passes", "files": files, "scene_source": ctx.sources.get("scene")}


# --------------------------------------------------------------------------
# The gate for a view without passes
# --------------------------------------------------------------------------

def _gate_class():
    from wenart.gate.api import Gate

    class RenderGate(Gate):
        """A ``Gate`` whose reference edges are the render's own long Canny edges (a view that has no geometry passes).

        ``prepare`` runs the normal preparation on the synthetic passes (one wall region, no index objects) and then replaces
        the reference edges: the share of kept lines is the share of the render's Canny lines (a line of at least
        ``edge_min_px`` pixels) that the test image still has within the gate's radius."""
        edge_min_px = 40

        def prepare(self, view, ref_rgb):
            from wenart.gate import edges
            ref = super().prepare(view, ref_rgb)
            if getattr(ref, "render_edges", False):
                return ref
            eth = self._th("edges")
            canny_cfg = eth.get("canny") or {}
            sigma, low, high = canny_cfg.get("sigma", 1.5), canny_cfg.get("low", 25), canny_cfg.get("high", 75)
            gray = edges.blurred_gray(ref.rgb, sigma)
            canny = edges.canny_blurred(gray, low, high)
            lines = long_edges(canny, self.edge_min_px)
            ref.geometry = lines
            ref.edges = edges.reference_edges(lines, edges.distance_to(canny), float(eth.get("radius_px", 3)), ref.valid)
            ref.match_dist = edges.distance_to(canny | lines)
            ref.edge_index = edges.edge_index(ref.edges, ref.regions, ref.regions.object_ids())
            ref.warnings.append("no geometry passes: the reference edges are the render's own long Canny edges")
            ref.render_edges = True
            return ref

    return RenderGate


def default_gates(device: str):
    """``(gate, render_gate)`` sharing one set of gate models (the gate's depth model also makes the pseudo depth)."""
    from wenart.gate.api import Gate
    from wenart.gate.models import Models
    models = Models(device=device)
    return Gate(models=models, device=device), _gate_class()(models=models, device=device)


def _default_backend(cfg: dict, device: str):
    from wenart.polish.zimage import ZImageBackend
    return ZImageBackend(cfg, device=device)


@dataclass
class Deps:
    """What the run takes from outside (None = the real thing): ``backend_factory(cfg, device)`` (the interface of
    ``wenart.polish.zimage``), ``gates_factory(device) -> (gate, render_gate)``, ``depth_fn(rgb) -> disparity``
    (default: the render gate's depth model), ``clock``, ``log``."""
    backend_factory: Optional[Callable] = None
    gates_factory: Optional[Callable] = None
    depth_fn: Optional[Callable] = None
    clock: Callable[[], float] = time.time
    log: Callable[[str], None] = print


# --------------------------------------------------------------------------
# The run
# --------------------------------------------------------------------------

def _write_json(path: Path, data: dict) -> Path:
    from wenart.polish.runner import write_json
    return write_json(path, data)


class FirstLookRun:
    """One first-look run over a list of views (see the module docstring)."""

    def __init__(self, specs: list[ViewSpec], *, outputs_root="outputs", repo_root=None, out_dir=None,
                 cfg: Optional[dict] = None, ladder: str = PC.FIRST_LOOK, extra_rung: bool = False,
                 rungs: Optional[str] = None, device: str = "cuda", deadline: Optional[float] = None,
                 deps: Optional[Deps] = None, copy_passes: bool = True) -> None:
        self.specs = interleave(specs)
        self.outputs_root = Path(outputs_root).resolve()
        self.repo_root = Path(repo_root).resolve() if repo_root else V.REPO_ROOT
        self.out_dir = Path(out_dir).resolve() if out_dir else self.outputs_root / "_first_look" / "first_look"
        self.cfg = cfg if cfg is not None else PC.load_config()
        self.fl_cfg = self.cfg.get("first_look") or {}
        self.device = device
        self.deadline = deadline
        self.copy_passes = bool(copy_passes)
        d = deps or Deps()
        self.deps = Deps(d.backend_factory or _default_backend, d.gates_factory or default_gates, d.depth_fn, d.clock, d.log)
        self.log = self.deps.log
        self.steps = int(self.cfg.get("steps") or 8)
        self.seed = int(self.cfg.get("seed") or 0)
        try:
            if ladder == PC.FIRST_LOOK:
                self.attempts = PC.first_look_ladder(self.cfg, extra_rung)
            else:
                self.attempts = PC.named_ladder(self.cfg, ladder)
            self.rungs = select_rungs(self.attempts, rungs)
        except (ValueError, KeyError) as exc:
            raise FirstLookError(f"ladder: {exc}") from exc
        self.ladder = ladder
        try:
            from wenart.gate.api import load_models_config
            gate_models = load_models_config()
        except Exception:  # noqa: BLE001 - the record then lacks the gate models
            gate_models = {}
        self.models = PC.models_record(self.cfg, gate_models)
        self.items_all: list[dict] = []
        self.backend = None
        self.gate = self.render_gate = None
        self.versions: dict = {"torch": None, "diffusers": None, "device": None}
        self.items: list[dict] = []
        self.warnings: list[str] = []
        self.incomplete = False
        self.aborted: Optional[str] = None
        self.contexts: dict[str, Context] = {}
        self.started = time.time()
        self._ready = False
        self._first_done = False
        self.inventory_rec: dict = {}

    # -- small helpers -----------------------------------------------------

    def _warn(self, text: str) -> None:
        if text not in self.warnings:
            self.warnings.append(text)
            self.log(f"WARNING {text}")

    def past_deadline(self) -> bool:
        return self.deadline is not None and self.deps.clock() >= self.deadline

    def _ensure_gates(self) -> None:
        if self.gate is None:
            self.gate, self.render_gate = self.deps.gates_factory(self.device)
            self.render_gate.edge_min_px = int(self.fl_cfg.get("edge_min_px", 40))
            p3 = PC.phase3_params(self.cfg)
            configure = getattr(self.gate, "configure_structure", None)
            if callable(configure):
                configure(p3["region"], p3.get("gate") or {})
            if self.deps.depth_fn is None:
                self.deps.depth_fn = lambda rgb: self.render_gate._models().depth(rgb)

    def _ensure_backend(self) -> None:
        if self.backend is None:
            self.backend = self.deps.backend_factory(self.cfg, self.device)
            self.versions = dict(self.backend.versions())
            if hasattr(self.backend, "release_hook"):
                def release():
                    for g in (self.gate, self.render_gate):
                        fn = getattr(g, "release_gpu", None)
                        if callable(fn):
                            fn()
                self.backend.release_hook = release

    # -- prompts -----------------------------------------------------------

    def _context(self, project: str) -> Context:
        if project not in self.contexts:
            ctx = load_context(project, self.outputs_root, self.repo_root)
            for w in ctx.warnings:
                self._warn(w)
            self.contexts[project] = ctx
        return self.contexts[project]

    def _prepare_item(self, spec: ViewSpec) -> dict:
        """The prompt of a view from the project's scene manifest, the building and the render entry: no pixels needed."""
        ctx = self._context(spec.project)
        cam = ctx.camera(spec.camera)
        entry = ctx.entry(spec.camera)
        room_id = entry.get("room_id") or cam.get("room_id")
        from wenart.polish.runner import _room_types, fallback_furniture, is_exterior_camera
        lens = cam.get("lens_mm") or entry.get("lens_mm")
        item = {"spec": spec, "ctx": ctx, "kind": "exterior" if is_exterior_camera(ctx.scene, spec.camera, room_id)
                else "interior", "room_id": room_id, "record": None}
        if item["kind"] == "exterior":
            info = PR.build_exterior_prompt(ctx.style_profile, ctx.scene.get("exterior_looks"), lens, cam.get("view"),
                                            photo=True)
        else:
            table = V.index_table(ctx.scene) if ctx.scene else {}
            stats = {int(k): {"pixels": int(v["pixels"]), "box": v["box"]}
                     for k, v in (entry.get("index_stats") or {}).items()}
            w, h = (entry.get("resolution") or [1920, 1080])[:2]
            shim = SimpleNamespace(width=int(w), height=int(h), index_stats=stats, room_id=room_id)
            furniture = fallback_furniture(shim, table) if table and stats else []
            info = PR.build_prompt(ctx.style_profile, _room_types(ctx.building).get(room_id), furniture, lens, photo=True)
        for w_ in info["warnings"]:
            self._warn(f"{spec.tag}: {w_}")
        item["prompt"] = info["prompt"]
        item["prompt_info"] = {k: v for k, v in info.items() if k not in ("prompt", "warnings")}
        return item

    # -- one view ----------------------------------------------------------

    def _controls(self, res: Resolved, item: dict, rgb) -> dict:
        """``{type: (array, control_used)}`` for the control types of the selected rungs."""
        kinds = sorted({r["control"] for _, r in self.rungs if r["control"]})
        out: dict = {}
        if res.controls_from == "render":
            depth_mm = res.view.read_depth_mm()
            for kind in kinds:
                if kind == "geometry":
                    out[kind] = (CT.canny_control(rgb), "canny_of_render")
                else:
                    out[kind] = (CT.make_control(kind, rgb=rgb, depth_mm=depth_mm), "pseudo_depth_of_render"
                                 if kind == "depth" else kind)
            return out
        index, depth_mm, normal = res.view.read_index(), res.view.read_depth_mm(), res.view.read_normal()
        region = None
        if "geometry" in kinds:
            from wenart.gate import region as RG
            ctx = item["ctx"]
            table = V.index_table(ctx.scene) if ctx.scene else {}
            p3 = PC.phase3_params(self.cfg)
            regs = V.regions(index, depth_mm, normal, table)
            region = RG.control_mask(regs, index, depth_mm, normal, p3.get("control_region"), RG.params_of(p3["region"]))
        for kind in kinds:
            arr = CT.make_control(kind, rgb=rgb, index=index, depth_mm=depth_mm, normal=normal,
                                  region=region if kind == "geometry" else None)
            out[kind] = (arr, {"geometry": "geometry_passes", "depth": "depth_pass"}.get(kind, kind))
        return out

    def _process_item(self, item: dict, first: bool) -> bool:
        """Make every selected rung of one view; False when the run must stop (a failed first rung, the deadline)."""
        from wenart.polish import runner as R
        spec = item["spec"]
        rec = item["record"] = {
            "project": spec.project, "camera": spec.camera, "view_kind": item["kind"], "room_id": item["room_id"],
            "prompt": item["prompt"], "prompt_words": item["prompt_info"], "controls_from": None, "render_source": None,
            "final": None, "decision": DECISION, "attempts": [], "notes": [], "error": None, "complete": True}
        self.items.append(rec)
        try:
            res = resolve_view(item["ctx"], spec.camera, self.out_dir, self.repo_root, self.deps.depth_fn, self.fl_cfg)
        except FirstLookError as exc:
            rec["error"] = str(exc)
            rec["complete"] = False
            self._warn(str(exc))
            self.write_manifest()
            return True
        rec["controls_from"], rec["render_source"] = res.controls_from, res.render_source
        rec["notes"] += res.notes
        view = res.view
        rgb = view.read_rgb()
        rec["size"] = list(view.size)
        if res.controls_from == "passes" and self.copy_passes:
            try:
                rec["passes_copy"] = export_passes(res, item["ctx"], self.out_dir)
            except OSError as exc:
                rec["notes"].append(f"passes not copied: {exc}")
                self._warn(f"{spec.tag}: passes not copied ({exc})")
        rec["cycles_preview"] = R.write_preview(rgb, self.out_dir / f"{spec.tag}_cycles_preview.jpg").name
        controls = self._controls(res, item, rgb)
        rec["controls"] = {}
        for kind, (arr, used) in controls.items():
            name = R.write_preview(arr, self.out_dir / f"{spec.tag}_control_{kind}_preview.jpg").name
            rec["controls"][kind] = {"preview": name, "used": used}
        gate = self.gate if res.controls_from == "passes" else self.render_gate
        if res.controls_from == "passes":
            gate.scene_manifest = item["ctx"].scene or None
        ref, ref_error = None, None
        t0 = time.time()
        try:
            ref = gate.prepare(view, rgb)
        except Exception as exc:  # noqa: BLE001 - recorded: the view is still made, only not measured
            ref_error = f"gate prepare: {type(exc).__name__}: {exc}"
            rec["notes"].append(ref_error)
            self._warn(f"{spec.tag}: {ref_error}")
        rec["gate_reference_seconds"] = round(time.time() - t0, 1)
        if ref is not None and getattr(ref, "warnings", None):
            rec["gate_warnings"] = list(ref.warnings)
        for n, (k, rung) in enumerate(self.rungs):
            if self.past_deadline():
                rec["complete"] = False
                self.incomplete = True
                self._warn(f"deadline: {spec.tag} stops before rung {k}")
                self.write_manifest()
                return False
            ok = self._rung(item, res, rec, rgb, controls, gate, ref, k, rung)
            self.write_manifest()
            if first and n == 0:
                if not ok:
                    self.aborted = f"first rung failed on {spec.tag}: {rec['attempts'][-1].get('error')}"
                    return False
                _write_json(self.out_dir / FIRST_RUNG_NAME, {
                    "view": spec.tag, "rung": k, "strength": rung["strength"], "control": rung["control"],
                    "preview": rec["attempts"][-1].get("preview"), "gate_measured": bool(rec["attempts"][-1].get("gate")),
                    "seconds": rec["attempts"][-1].get("seconds"), "models_load_seconds": self.backend.stats().get("load_seconds")})
                self._first_done = True
                self.log(f"first rung ok: {spec.tag} rung {k} (models, generation, gate, preview): the rest follows")
        return True

    def _rung(self, item, res, rec, rgb, controls, gate, ref, k: int, rung: dict) -> bool:
        """One rung of one view: generate, write the PNG and the preview, measure with the gate. False on a failure."""
        from wenart.polish import runner as R
        spec = item["spec"]
        sched = S.schedule(self.steps, rung["strength"])
        arr, used = controls[rung["control"]]
        a = {"k": k, "strength": rung["strength"], "control": rung["control"], "control_used": used,
             "scale": rung["scale"], "size": rung["size"], "mode": rung["mode"], "seed": self.seed + k,
             "steps": self.steps, "forwards": sched["forwards"], "sigma0_numpy": sched["sigma0"], "seconds": None,
             "png": None, "preview": None, "gate": None, "kept_lines": None, "error": None, "panes_restored": False}
        rec["attempts"].append(a)
        try:
            self._ensure_backend()
            if not self._ready:
                prompts = list(dict.fromkeys(i["prompt"] for i in self.items_all))
                self.log(f"loading the polish models ({len(prompts)} prompts)")
                self.backend.ensure_ready(prompts)
                self._ready = True
            plan = SZ.plan_size(rung["size"], res.view.size)
            image = SZ.to_model(rgb, plan)
            control = SZ.to_model(arr, plan)
            t0 = time.time()
            out, meta = self.backend.generate(image, control, strength=rung["strength"], scale=rung["scale"],
                                              mode=rung["mode"], seed=a["seed"], steps=self.steps, prompt=item["prompt"])
            a["seconds"] = round(time.time() - t0, 2)
            a["pipeline"] = meta.get("pipeline")
            a["sigma0"] = meta.get("sigma0")
            if meta.get("forwards") is not None:
                a["forwards"] = int(meta["forwards"])
            out = SZ.from_model(out, plan)
            png, _sha = R.write_attempt_png(self.out_dir / f"{spec.tag}_a{k}.png", out)
            a["png"] = png.name
            a["preview"] = R.write_preview(out, self.out_dir / f"{spec.tag}_a{k}_preview.jpg").name
            a["full_jpg"] = write_full_jpg(out, self.out_dir / f"{spec.tag}_a{k}_full.jpg").name
        except Exception as exc:  # noqa: BLE001 - recorded; the next rung goes on
            a["error"] = f"{type(exc).__name__}: {exc}"
            self._warn(f"{spec.tag} a{k}: polish failed ({a['error']})")
            return False
        self.log(f"{spec.tag} a{k} strength {rung['strength']} {rung['control']} made in {a['seconds']} s")
        if ref is None:
            return True
        t0 = time.time()
        try:
            if self.backend is not None:
                self.backend.free_cache()
            result = gate.compare(ref, out)
        except Exception as exc:  # noqa: BLE001 - recorded; the picture exists, only the measure failed
            a["gate_error"] = f"gate: {type(exc).__name__}: {exc}"
            self._warn(f"{spec.tag} a{k}: {a['gate_error']}")
            return True
        a["gate_seconds"] = round(time.time() - t0, 1)
        a["gate"] = {"measured_only": True, "would_be_decision": result.get("decision"),
                     "reasons": list(result.get("reasons") or []), "notes": list(result.get("notes") or []),
                     "metrics": result.get("metrics") or {}, "gate_key": result.get("gate_key")}
        a["kept_lines"] = kept_lines(a["gate"]["metrics"])
        self.log(f"{spec.tag} a{k} kept lines {a['kept_lines']['edges_global']} (measured only)")
        return True

    # -- outputs -----------------------------------------------------------

    def manifest(self) -> dict:
        stats = {}
        if self.backend is not None and self._ready:
            try:
                stats = dict(self.backend.stats())
            except Exception as exc:  # noqa: BLE001
                self._warn(f"backend stats unavailable: {exc}")
        return {
            "schema": SCHEMA, "kind": "first_look", "decision": DECISION, "final": None, "ladder": self.ladder,
            "single_control": "one control image per call (diffusers 0.40.0 ZImageControlNetPipeline.control_image): "
                              "each strength is made once with the geometry (lines) control and once with the depth control",
            "attempt_list": [{"k": k, **r} for k, r in self.rungs], "models": self.models, "config": self.cfg,
            "device": self.versions.get("device"), "torch": self.versions.get("torch"),
            "diffusers": self.versions.get("diffusers"), "stats": stats,
            "seconds": round(time.time() - self.started, 1), "deadline": self.deadline, "incomplete": bool(self.incomplete),
            "aborted": self.aborted, "order": [s.tag for s in self.specs], "views": self.items,
            "inventory": self.inventory_rec, "warnings": list(self.warnings)}

    def write_manifest(self) -> dict:
        m = self.manifest()
        _write_json(self.out_dir / MANIFEST_NAME, m)
        return m

    def execute(self) -> dict:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.inventory_rec = inventory(self.outputs_root)
        _write_json(self.out_dir / INVENTORY_NAME, self.inventory_rec)
        self.items_all = [self._prepare_item(s) for s in self.specs]
        self.write_manifest()
        self._ensure_gates()
        try:
            for n, item in enumerate(self.items_all):
                if self.past_deadline():
                    self.incomplete = True
                    self._warn(f"deadline: {len(self.items_all) - n} view(s) not started")
                    break
                if not self._process_item(item, first=not self._first_done):
                    if self.aborted:
                        break
                    if self.incomplete:
                        break
        except BaseException as exc:
            self._warn(f"aborted: {type(exc).__name__}: {exc}")
            self.incomplete = True
            self.aborted = self.aborted or f"{type(exc).__name__}: {exc}"
            self.write_manifest()
            raise
        return self.write_manifest()


def has_errors(m: dict) -> bool:
    """True when the run was stopped or a view or a rung failed."""
    if m.get("aborted"):
        return True
    for v in m.get("views") or []:
        if v.get("error") or any(a.get("error") for a in v.get("attempts") or []):
            return True
    return False


def summary(m: dict) -> str:
    views = m.get("views") or []
    attempts = [a for v in views for a in v.get("attempts") or []]
    made = sum(1 for a in attempts if a.get("png"))
    text = (f"first_look: {len(views)} of {len(m.get('order') or [])} views, {made} of {len(attempts)} rungs made, "
            f"decision {m.get('decision')}")
    if m.get("incomplete"):
        text += "; INCOMPLETE (deadline)"
    if m.get("aborted"):
        text += f"; ABORTED ({m['aborted']})"
    return text
