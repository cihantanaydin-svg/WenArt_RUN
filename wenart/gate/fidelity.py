"""Fidelity of an AI-painted image to the building of OUR 3D model (Milestone 16, item A1, docs/milestone16.md §1).

ONE number per view, 0..1, that says whether the painted image kept the building of the model. It compares the AI image
with the render passes of the same camera (index, depth, normal), never with the drawings. The sky, the ground, plants,
neighbours, people and decor are free: they are not in the model's structure, so what the AI paints there changes nothing.

Exterior view, ``fidelity = min(lines, silhouette)``:

- ``lines``: the share of the model's structural line pixels that the AI image has within ``radius_px`` (3 px at 1920 px
  width, scaled with the width, at least 1) and with a matching direction (``angle_tol_deg``, 15). The model's lines are the
  geometry edges of the view (``wenart.views.geometry_edges``: index changes, depth jumps, normal turns) inside the building
  region (``wenart.gate.region.structure_region``: planar walls, roof planes, soffits, doors and windows and the building's
  own objects; foliage is not planar and so is dropped, furniture, decor, site parts, terrain and neighbours are dropped by
  kind) that the Cycles render itself shows as a Canny edge (a frame the render does not show cannot be asked of the painter;
  the same rule as the gate's reference edges). The AI image's edges are Canny with the gate's thresholds x 0.5 (a weaker
  edge is not lost). It is a recall, as in ``wenart.gate.edges``: lines the AI adds are free here (the gate's added-lines
  check is the one that looks at them).
- ``silhouette``: IoU of the building silhouette (the filled outline of the building region) of the model against that of
  the AI image. The AI mask comes without a GPU model: GrabCut on the image at 640 px width, seeded by the model's own mask
  (the deep inside is sure building, a ring of ``ring_frac`` of the width outside the model's silhouette is open, the rest
  is sure not building), so it follows the sky / ground boundary along the model's silhouette. A caller that has a loaded
  model passes ``mask_fn(rgb, seed_mask) -> bool mask`` (``sam_mask_fn(models)`` builds one from ``wenart.gate.models.Models``);
  the dict says which path ran (``silhouette_method``).

Interior view, ``fidelity = min(shell, furniture)`` (``shell`` alone when no piece is big):

- ``shell``: the same line share for the room shell: floor, wall and ceiling lines, window and door frames (geometry edges
  that are not on a furniture, decor or unknown object).
- ``furniture``: per big piece (kind furniture; its mask at least ``big_piece_frac`` of the view, 1.5 %) the share of its
  outline (the geometry edges on the piece's own rim, which the render shows) that the AI image has within ``loose_factor`` x
  ``radius_px`` (2 x), averaged over the pieces. Inside lines of a piece (seams, cushions) are not asked: a new fabric is free.

Chance correction (review of 18 Dec 2026): a dense texture hits most model lines by itself (radius 3 px, AI Canny x 0.5,
+-30 degrees and no run rule: 0.6 to 0.76 on a textured facade at 1920 px). So every line share is scored above chance,
``max(0, (raw - chance) / (1 - chance))``, with ``chance`` = the share of the same lines laid 7 radii aside in four diagonal
directions (mean; wrapping round the image), measured per component (per piece for the furniture). The dict keeps ``raw``,
``chance`` and the corrected ``components``; a component whose chance is over ``chance_unreliable`` (0.6) is listed in
``unreliable`` and in the notes (the number is then a weak test). A hit also counts only inside a run (``run_radii`` x radius each side, ``run_min`` of the line there hit) and the direction
tolerance is 15 degrees: both cut chance on dense texture (0.6 to 0.76 down to 0.25 on the review's textured house).
The silhouette is an IoU and needs no correction.

Everything in one dict (``fidelity``, ``components``, ``raw``, ``chance``, ``unreliable``, ``px``, ``radius_px``, ``kind``,
``pieces``...). An AI image of another aspect ratio than the render is refused (ValueError). ``write_debug``: kept lines green, lost lines red over the AI image.

CPU only (numpy, OpenCV). Existing gate code is only imported, never changed.
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from wenart import views as V
from wenart.gate import edges as E
from wenart.gate import region as R

KIND_EXTERIOR = "exterior"
KIND_INTERIOR = "interior"

DEFAULTS = {
    "radius_px_1920": 3.0,       # line match radius at 1920 px width (scaled with the width, at least 1 px)
    "loose_factor": 2.0,         # the furniture outline radius = loose_factor x radius
    "big_piece_frac": 0.015,     # a piece is big when its mask is at least this share of the view
    "min_piece_px": 20,          # fewer outline pixels than this: the piece is skipped
    "angle_tol_deg": 15.0,       # the AI edge must run within this angle of the model line (None: any direction)
    "canny_factor": 0.5,         # the AI image's Canny thresholds are the gate's x this (as wenart.gate.edges.TEST_FACTOR)
    "canny_low": 25.0,
    "canny_high": 75.0,
    "ring_frac": 0.08,           # silhouette: the open ring outside the model silhouette, share of the width
    "core_frac": 0.03,           # silhouette: the sure-building core is the model mask eroded by this share of the width
    "work_width": 640,           # silhouette: GrabCut works at this width
    "grabcut_iters": 5,
    "min_silhouette_frac": 0.01, # a building under this share of the view has no silhouette number
    "chance_shift_radii": 7.0,
    "run_radii": 2.5,            # a hit counts only inside a run: the box over the line is 2 x run_radii x radius + 1 px (0: off)
    "run_min": 0.9,              # ... and that share of the line in the box must be hit
    "chance_unreliable": 0.6,    # above this chance the number is flagged unreliable (a dense texture hits most lines)
    "aspect_tol": 0.01,          # the AI image must have the render's aspect ratio (within this share), else it is refused
}
# Object kinds that are not the building of an exterior view: free (the AI repaints them).
EXTERIOR_FREE_KINDS = ("furniture", "decor", "terrain", "atmosphere", "building_copy", "site_hedge", "site_grass",
                       "site_platform", "site_decor", "site_area", "site_pool", "site_boundary", "site_steps",
                       "site_ramp", "site_handrail", "site_wall", "wall_plate")
SHELL_FREE_KINDS = ("furniture", "decor")        # interior objects that are not the shell (unknown too, with a table)
ANGLE_BIN_DEG = 15
N_BINS = 180 // ANGLE_BIN_DEG
EDGE_KINDS_INFER_SKY = 0.05                       # a view with more sky (depth 0) than this share is an exterior


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------

def load_passes(render_dir, cam: str) -> dict:
    """``{"rgb", "index", "depth_mm", "normal", "table"}`` of one camera from ``<dir>/<cam>.png`` and its passes.

    ``table`` is the pass-index table of the scene manifest found next to the renders (same search as the gate), or None
    when there is none (then every object is of unknown kind)."""
    d = Path(render_dir)
    png = d / f"{cam}.png"
    out = {"rgb": V.read_rgb(png), "index": V.read_index(d / f"{cam}_index.png"),
           "depth_mm": V.read_depth_mm(d / f"{cam}_depth_mm.png"), "normal": V.read_normal(d / f"{cam}_normal.png"),
           "table": None}
    try:
        from wenart.gate.api import find_scene_manifest
        path = find_scene_manifest(types.SimpleNamespace(png=png))
        if path is not None:
            out["table"] = V.index_table(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError, ImportError):
        pass
    return out


def infer_kind(depth_mm) -> str:
    """exterior when the view shows sky (depth 0 over more than 5 % of it), else interior."""
    d = np.asarray(depth_mm)
    return KIND_EXTERIOR if float((d == 0).mean()) > EDGE_KINDS_INFER_SKY else KIND_INTERIOR


def params_of(given: Optional[dict] = None) -> dict:
    out = {**DEFAULTS, **(given or {})}
    unknown = set(out) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"fidelity parameters {sorted(unknown)} are none of {sorted(DEFAULTS)}")
    return out


def radius_for(width: int, p: dict) -> float:
    return max(1.0, float(p["radius_px_1920"]) * float(width) / 1920.0)


# --------------------------------------------------------------------------
# Edges and matching
# --------------------------------------------------------------------------

def _canny_with_angles(rgb, low: float, high: float) -> tuple[np.ndarray, np.ndarray]:
    """``(edge mask, angle map)``: Canny edges of the blurred grey image and their gradient orientation (deg mod 180)."""
    gray = E.blurred_gray(rgb)
    ang = E.edge_angles(gray, low, high)
    return ang != E.NO_ANGLE, ang


def _nearest_angle(edge_mask, angle) -> tuple[np.ndarray, np.ndarray]:
    """``(distance to the nearest edge pixel, angle of that pixel)`` for every pixel; inf / NO_ANGLE without any edge."""
    import cv2
    edge = np.asarray(edge_mask, dtype=bool)
    dist = E.distance_to(edge)
    if not edge.any():
        return dist, np.full(edge.shape, E.NO_ANGLE, dtype=np.uint8)
    _d, labels = cv2.distanceTransformWithLabels((~edge).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_5,
                                                 labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(edge)
    lookup = np.full(int(labels.max()) + 1, E.NO_ANGLE, dtype=np.uint8)
    lookup[labels[ys, xs]] = np.asarray(angle)[ys, xs]
    return dist, lookup[labels]


def _bins(angle) -> np.ndarray:
    a = np.asarray(angle).astype(np.int32)
    return np.where(a == E.NO_ANGLE, -1, (a % 180) // ANGLE_BIN_DEG)


def _continuous(hit, sy, sx, shape, win: int, tau: float) -> np.ndarray:
    """``hit`` kept only where the stretch of reference line around the pixel (a ``win`` x ``win`` box over the reference
    pixels) is hit for at least ``tau`` of its pixels: a line is a run, a texture hits a pixel here and there."""
    import cv2
    h, w = shape
    ref = np.zeros((h, w), np.float32)
    got = np.zeros((h, w), np.float32)
    ref[sy, sx] = 1.0
    got[sy[hit], sx[hit]] = 1.0
    k = (int(win), int(win))
    support = cv2.blur(got, k) / np.maximum(cv2.blur(ref, k), 1e-6)
    return hit & (support[sy, sx] >= float(tau))


def match_lines(ref_yx, ref_bin, test_edge, test_bin, radii: dict, tol_deg: Optional[float], shape: tuple,
                offsets=((0, 0),), run_win: int = 0, run_tau: float = 0.8) -> dict:
    """``{name: [bool hit array over the ref pixels, one per offset]}`` for each ``name -> radius`` of ``radii``.

    A reference pixel (``ref_yx`` = (ys, xs), ``ref_bin`` its direction bin) is hit when a test edge pixel with a
    direction within ``tol_deg`` lies within the radius. ``tol_deg`` None: any direction. ``offsets`` are (dy, dx) shifts
    of the reference pixels (the first, (0, 0), is the real match; the others measure chance); a shifted pixel wraps round the image.
    ``run_win`` > 0: a hit counts only inside a run (``_continuous``: ``run_tau`` of the reference line within a box of
    ``run_win`` px is hit); it is applied to the shifted sets the same way, so chance is measured with the same rule."""
    ys, xs = ref_yx
    h, w = shape
    n = len(ys)
    out = {name: [np.zeros(n, dtype=bool) for _ in offsets] for name in radii}
    if n == 0 or not np.asarray(test_edge).any():
        return out
    sy = [(ys + int(dy)) % h for dy, _dx in offsets]            # a shifted pixel wraps round the image (the texture
    sx = [(xs + int(dx)) % w for _dy, dx in offsets]            # statistics stay those of the image; no edge bias)

    def gather(dist, sel):
        for j in range(len(offsets)):
            d = dist[sy[j][sel], sx[j][sel]]
            for name, r in radii.items():
                out[name][j][sel] = d <= float(r)

    if tol_deg is None:
        gather(E.distance_to(test_edge), np.arange(n))
        return _runs(out, sy, sx, shape, run_win, run_tau)
    reach = int(np.ceil(float(tol_deg) / ANGLE_BIN_DEG))
    for k in np.unique(ref_bin):
        sel = np.flatnonzero(ref_bin == k)
        if k < 0:                                       # no direction known: any edge counts
            allowed = np.asarray(test_edge, dtype=bool)
        else:
            near = {(int(k) + d) % N_BINS for d in range(-reach, reach + 1)}
            allowed = np.isin(test_bin, list(near))
        gather(E.distance_to(allowed), sel)
    return _runs(out, sy, sx, shape, run_win, run_tau)


def _runs(out, sy, sx, shape, run_win, run_tau):
    if run_win and run_win > 1:
        for name in out:
            out[name] = [_continuous(hit, sy[j], sx[j], shape, run_win, run_tau) for j, hit in enumerate(out[name])]
    return out


def chance_offsets(radius: float, p: dict) -> tuple:
    """The shifts that measure chance: the lines laid ``chance_shift_radii`` radii aside in four diagonal directions."""
    s = int(round(float(p["chance_shift_radii"]) * radius))
    t = max(1, int(round(0.6 * s)))
    return ((0, 0), (t, s), (t, -s), (-t, s), (-t, -s))


def corrected(raw: Optional[float], chance: Optional[float]) -> Optional[float]:
    """``max(0, (raw - chance) / (1 - chance))``: the share above what a dense texture hits by chance."""
    if raw is None:
        return None
    c = 0.0 if chance is None else float(chance)
    return round(max(0.0, (float(raw) - c) / max(1.0 - c, 0.02)), 4)


def _grow(mask, r: int) -> np.ndarray:
    return E.grow(mask, r)


# --------------------------------------------------------------------------
# The model's lines
# --------------------------------------------------------------------------

def _kinds_dropped(regs: V.Regions, table, free_kinds) -> list[str]:
    drop = set(free_kinds)
    if table is not None:
        drop.add("unknown")
    return [rid for rid in regs.object_ids() if regs.kinds.get(rid) in drop]


def exterior_region(passes: dict, regs: V.Regions) -> dict:
    """``{"mask", "grown", "lines_ok", "dropped"}``: the building region of an exterior view and the allowed line area."""
    table = passes["table"]
    free = list(EXTERIOR_FREE_KINDS)
    if table is not None:
        free.append("unknown")
    p = R.control_params_of({"kinds": ["walls", "openings", "slanted", "ceiling", "objects"],
                             "drop_object_kinds": free})
    info = R.structure_region(regs, passes["index"], passes["depth_mm"], passes["normal"], p)
    dropped = np.zeros(info["mask"].shape, dtype=bool)
    for rid in _kinds_dropped(regs, table, EXTERIOR_FREE_KINDS):
        dropped |= regs.masks[rid]
    return {"mask": info["mask"], "grown": info["grown"] & ~dropped, "dropped": dropped, "info": info}


def _filled_outline(mask, close_px: int, min_px: int) -> np.ndarray:
    """The silhouette: ``mask`` closed, its outer outlines filled (holes inside are part of the building), small patches out."""
    import cv2
    m = np.asarray(mask, dtype=np.uint8)
    if close_px > 1:
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((close_px, close_px), np.uint8))
    contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = np.zeros(m.shape, dtype=np.uint8)
    keep = [c for c in contours if cv2.contourArea(c) >= min_px]
    if keep:
        cv2.fillPoly(out, keep, 1)
    return out.astype(bool)


# --------------------------------------------------------------------------
# The AI image's silhouette
# --------------------------------------------------------------------------

def grabcut_mask(rgb, seed_mask, p: Optional[dict] = None) -> tuple[Optional[np.ndarray], str]:
    """``(bool mask of the building in rgb, note)``: GrabCut seeded by the model's silhouette; mask None with the reason.

    No GPU model: the sure core is the seed eroded, the ring around the seed is open (probably not building), beyond the
    ring it is sure not building. Runs at ``work_width`` and is scaled back by nearest neighbour."""
    import cv2
    p = params_of(p)
    seed = np.asarray(seed_mask, dtype=bool)
    h, w = seed.shape
    s = min(1.0, float(p["work_width"]) / w)
    ws, hs = max(8, int(round(w * s))), max(8, int(round(h * s)))
    small = cv2.resize(np.ascontiguousarray(rgb[:, :, :3]), (ws, hs), interpolation=cv2.INTER_AREA)
    ms = cv2.resize(seed.astype(np.uint8), (ws, hs), interpolation=cv2.INTER_NEAREST) > 0
    ring = max(2, int(round(float(p["ring_frac"]) * ws)))
    core_r = max(1, int(round(float(p["core_frac"]) * ws)))
    core = E.grow(~ms, core_r)
    core = ms & ~core
    if int(core.sum()) < 50:
        core = ms & ~E.grow(~ms, 1)
    if int(core.sum()) < 20:
        return None, "silhouette_unavailable: the building is too thin for a sure core"
    near = E.grow(ms, ring)
    gc = np.full((hs, ws), cv2.GC_BGD, dtype=np.uint8)
    gc[near] = cv2.GC_PR_BGD
    gc[ms] = cv2.GC_PR_FGD
    gc[core] = cv2.GC_FGD
    if int((gc == cv2.GC_BGD).sum()) < 50:
        return None, "silhouette_unavailable: the building fills the view"
    cv2.setRNGSeed(0)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), gc, None, bgd, fgd, int(p["grabcut_iters"]),
                    cv2.GC_INIT_WITH_MASK)
    except cv2.error as exc:                       # a GMM without samples: the image has no usable colours
        return None, f"silhouette_unavailable: GrabCut failed ({str(exc).splitlines()[0][:80]})"
    fg = (gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD)
    full = cv2.resize(fg.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST) > 0
    return full, "grabcut"


def sam_mask_fn(models) -> Callable:
    """A ``mask_fn(rgb, seed_mask)`` from a loaded ``wenart.gate.models.Models``: SAM on the box of the model's silhouette.

    GPU path, optional; the CPU path (``grabcut_mask``) is the default."""
    from wenart.gate.masks import mask_box

    def fn(rgb, seed_mask):
        box = mask_box(seed_mask)
        if box is None:
            return None
        got = np.asarray(models.sam_masks(rgb, [box]))
        return np.asarray(got[0], dtype=bool) if got.shape[0] else None
    return fn


def iou_counts(a, b) -> tuple[Optional[float], dict]:
    a = np.asarray(a, dtype=bool)
    b = np.asarray(b, dtype=bool)
    inter, union = int(np.count_nonzero(a & b)), int(np.count_nonzero(a | b))
    return (None if union == 0 else inter / union), {"model": int(a.sum()), "ai": int(b.sum()), "inter": inter,
                                                    "union": union}


# --------------------------------------------------------------------------
# The measure
# --------------------------------------------------------------------------

def _share(hit) -> Optional[float]:
    return None if len(hit) == 0 else round(float(np.count_nonzero(hit)) / len(hit), 4)


def _ref_lines(lines, render_edge_dist, render_angle_near, radius: float):
    """The model's lines the render shows: ``(ys, xs, direction bin)`` of the pixels within ``radius`` of a render edge."""
    keep = np.asarray(lines, dtype=bool) & (render_edge_dist <= float(radius))
    ys, xs = np.nonzero(keep)
    return ys, xs, _bins(render_angle_near[ys, xs]), keep


def measure(passes: dict, ai_rgb, kind: Optional[str] = None, params: Optional[dict] = None, cam: str = "",
            mask_fn: Optional[Callable] = None) -> dict:
    """The fidelity of ``ai_rgb`` to the model views of ``passes`` (``load_passes``). Returns the dict of the module docstring.

    ``mask_fn(rgb, seed_mask) -> bool mask`` (exterior only) replaces the GrabCut silhouette of the AI image."""
    import cv2
    p = params_of(params)
    rgb_r = np.asarray(passes["rgb"])
    h, w = rgb_r.shape[:2]
    notes: list[str] = []
    ai = np.asarray(ai_rgb)
    if ai.ndim == 2:
        ai = np.stack([ai] * 3, axis=2)
    ai = ai[:, :, :3].astype(np.uint8, copy=False)
    if abs(ai.shape[1] / ai.shape[0] - w / h) > float(p["aspect_tol"]) * (w / h):
        raise ValueError(f"the AI image is {ai.shape[1]}x{ai.shape[0]} and the render {w}x{h}: another aspect ratio "
                         f"is refused (a stretch would move every line)")
    if ai.shape[:2] != (h, w):
        notes.append(f"image_resized from {ai.shape[1]}x{ai.shape[0]} to {w}x{h}")
        ai = cv2.resize(ai, (w, h), interpolation=cv2.INTER_CUBIC if ai.shape[1] < w else cv2.INTER_AREA)
    kind_source = "given"
    if kind is None:
        kind, kind_source = infer_kind(passes["depth_mm"]), "inferred_from_sky_share"
    if kind not in (KIND_EXTERIOR, KIND_INTERIOR):
        raise ValueError(f"kind {kind!r} is neither exterior nor interior")
    radius = radius_for(w, p)
    loose = radius * float(p["loose_factor"])
    index, depth, normal, table = passes["index"], passes["depth_mm"], passes["normal"], passes["table"]
    regs = V.regions(index, depth, normal, table or {})
    if table is None:
        notes.append("no scene manifest: every object is of unknown kind")
    gfe = V.geometry_edges(index, depth, normal)

    f = float(p["canny_factor"])
    render_edge, render_ang = _canny_with_angles(rgb_r, float(p["canny_low"]), float(p["canny_high"]))
    render_dist, render_near = _nearest_angle(render_edge, render_ang)
    ai_edge, ai_ang = _canny_with_angles(ai, float(p["canny_low"]) * f, float(p["canny_high"]) * f)
    ai_bin = _bins(ai_ang)
    tol = p["angle_tol_deg"]
    offsets = chance_offsets(radius, p)

    out: dict = {"cam": cam, "kind": kind, "kind_source": kind_source, "radius_px": round(radius, 3),
                 "loose_radius_px": round(loose, 3), "image": [w, h], "params": {k: p[k] for k in sorted(p)},
                 "components": {}, "raw": {}, "chance": {}, "px": {}, "notes": notes,
                 "ai_edge_share": round(float(ai_edge.mean()), 4)}

    def share_above_chance(ys, xs, bins, radius_):
        """``(raw share, chance share, corrected, hit array)`` of the lines (ys, xs) at ``radius_``."""
        win = 0 if not p["run_radii"] else 2 * max(3, int(round(float(p["run_radii"]) * radius_))) + 1
        got = match_lines((ys, xs), bins, ai_edge, ai_bin, {"r": radius_}, tol, (h, w), offsets, win, float(p["run_min"]))["r"]
        raw = _share(got[0])
        chance = _share(np.concatenate(got[1:])) if len(ys) else None
        return raw, chance, corrected(raw, chance), got[0]

    def finish() -> None:
        """The reliability record: a component whose chance is over ``chance_unreliable`` is flagged."""
        bad = [n for n, c in out["chance"].items() if c is not None and c > float(p["chance_unreliable"])]
        out["unreliable"] = bad
        if bad:
            notes.append(f"unreliable: chance is over {p['chance_unreliable']} for {', '.join(bad)} (a dense texture hits "
                         f"most lines by itself); the number is corrected for it but is a weak test here")

    if kind == KIND_EXTERIOR:
        reg = exterior_region(passes, regs)
        lines = gfe & reg["grown"]
        ys, xs, bins, ref_mask = _ref_lines(lines, render_dist, render_near, radius)
        raw, chance, lines_share, hit = share_above_chance(ys, xs, bins, radius)
        out["raw"]["lines"], out["chance"]["lines"] = raw, chance
        out["px"].update(model_lines=int(lines.sum()), lines_ref=int(len(ys)), lines_hit=int(hit.sum()),
                         lines_lost=int(len(ys) - hit.sum()), region=int(reg["mask"].sum()))
        out["components"]["lines"] = lines_share
        if lines_share is None:
            notes.append("no model line pixel: the exterior has no structure to compare")
        close = max(3, int(round(0.004 * w)))
        min_px = int(round(0.002 * h * w))
        model_sil = _filled_outline(reg["mask"], close, min_px)
        out["px"]["silhouette_model"] = int(model_sil.sum())
        sil = None
        method = None
        ai_sil = None
        if model_sil.mean() < float(p["min_silhouette_frac"]):
            notes.append(f"silhouette not measured: the building is under {p['min_silhouette_frac']:.0%} of the view")
        else:
            if mask_fn is not None:
                got = mask_fn(ai, model_sil)
                ai_mask, why = (None, "silhouette_unavailable: mask_fn returned no mask") if got is None else (
                    np.asarray(got, dtype=bool), "mask_fn")
            else:
                ai_mask, why = grabcut_mask(ai, model_sil, p)
            if ai_mask is None:
                notes.append(why)
            else:
                method = why
                ai_sil = _filled_outline(ai_mask, close, min_px)
                sil, cnt = iou_counts(model_sil, ai_sil)
                out["px"].update(silhouette_ai=cnt["ai"], silhouette_inter=cnt["inter"], silhouette_union=cnt["union"])
        out["silhouette_method"] = method
        out["components"]["silhouette"] = None if sil is None else round(float(sil), 4)
        vals = [v for v in (lines_share, out["components"]["silhouette"]) if v is not None]
        out["fidelity"] = None if not vals else round(float(min(vals)), 4)
        finish()
        out["_debug"] = {"ref_mask": ref_mask, "hit_yx": (ys, xs), "hit": hit, "model_sil": model_sil, "ai_sil": ai_sil}
        return out

    # ---- interior
    free = set(SHELL_FREE_KINDS) | ({"unknown"} if table is not None else set())
    if table is None:
        free |= {regs.kinds[rid] for rid in regs.object_ids()}
    piece_ids = [rid for rid in regs.object_ids() if regs.kinds.get(rid) in free]
    pieces_mask = np.zeros((h, w), dtype=bool)
    for rid in piece_ids:
        pieces_mask |= regs.masks[rid]
    shell_lines = gfe & ~E.grow(pieces_mask, 1) & ~regs.background
    ys, xs, bins, ref_mask = _ref_lines(shell_lines, render_dist, render_near, radius)
    raw, chance, shell, hit = share_above_chance(ys, xs, bins, radius)
    out["raw"]["shell"], out["chance"]["shell"] = raw, chance
    out["components"]["shell"] = shell
    out["px"].update(model_lines=int(shell_lines.sum()), shell_ref=int(len(ys)), shell_hit=int(hit.sum()),
                     shell_lost=int(len(ys) - hit.sum()))
    if shell is None:
        notes.append("no shell line pixel the render shows")
    big_kinds = {"furniture"} if table is not None else free
    pieces: dict = {}
    skipped: dict = {}
    dbg_pieces = []
    for rid in sorted(piece_ids):
        if regs.kinds.get(rid) not in big_kinds:
            continue
        m = regs.masks[rid]
        if m.mean() < float(p["big_piece_frac"]):
            continue
        outline = gfe & m & ~V.erode(m, 2)
        py, px_, pb, _pm = _ref_lines(outline, render_dist, render_near, radius)
        if len(py) < int(p["min_piece_px"]):
            skipped[rid] = "no_outline_px"
            continue
        praw, pchance, pshare, ph = share_above_chance(py, px_, pb, loose)
        pieces[rid] = {"share": pshare, "raw": praw, "chance": pchance, "ref_px": int(len(py)),
                       "area_share": round(float(m.mean()), 4)}
        dbg_pieces.append((py, px_, ph))
    out["pieces"] = pieces
    out["pieces_skipped"] = skipped
    furniture = None if not pieces else round(float(np.mean([v["share"] for v in pieces.values()])), 4)
    out["components"]["furniture"] = furniture
    if pieces:
        out["raw"]["furniture"] = round(float(np.mean([v["raw"] for v in pieces.values()])), 4)
        out["chance"]["furniture"] = round(float(np.mean([v["chance"] for v in pieces.values()])), 4)
    vals = [v for v in (shell, furniture) if v is not None]
    out["fidelity"] = None if not vals else round(float(min(vals)), 4)
    if furniture is None and pieces == {} and shell is not None:
        notes.append("no big piece: the shell decides")
    finish()
    out["_debug"] = {"ref_mask": ref_mask, "hit_yx": (ys, xs), "hit": hit, "pieces": dbg_pieces}
    return out


# --------------------------------------------------------------------------
# Debug image and files
# --------------------------------------------------------------------------

def write_debug(result: dict, ai_rgb, path) -> Path:
    """JPG over the AI image: kept model lines green, lost lines red (silhouettes: model cyan, AI yellow, exterior)."""
    import cv2
    dbg = result.get("_debug") or {}
    img = np.asarray(ai_rgb)[:, :, :3].astype(np.uint8)
    h, w = result["image"][1], result["image"][0]
    if img.shape[:2] != (h, w):
        img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    canvas = (img.astype(np.float32) * 0.6).astype(np.uint8)
    layer = canvas.copy()
    thick = np.ones((3, 3), np.uint8)

    def paint(ys, xs, hit, kept_colour, lost_colour):
        m_hit = np.zeros((h, w), np.uint8)
        m_lost = np.zeros((h, w), np.uint8)
        m_hit[ys[hit], xs[hit]] = 1
        m_lost[ys[~hit], xs[~hit]] = 1
        layer[cv2.dilate(m_hit, thick) > 0] = kept_colour
        layer[cv2.dilate(m_lost, thick) > 0] = lost_colour

    for key, colour in (("model_sil", (0, 220, 220)), ("ai_sil", (240, 220, 0))):
        m = dbg.get(key)
        if m is not None:
            cnts, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(layer, cnts, -1, colour, 1)
    if "hit_yx" in dbg:
        ys, xs = dbg["hit_yx"]
        paint(ys, xs, dbg["hit"], (40, 230, 60), (240, 40, 40))
    for py, px_, ph in dbg.get("pieces") or []:
        paint(py, px_, ph, (40, 230, 60), (240, 40, 40))
    from PIL import Image
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(layer).save(path, quality=90)
    return path


def public(result: dict) -> dict:
    """The result without the debug arrays (what goes to JSON)."""
    return {k: v for k, v in result.items() if not k.startswith("_")}


def run(render_dir, image, cam: str, kind: Optional[str] = None, debug=None, params: Optional[dict] = None,
        mask_fn: Optional[Callable] = None) -> dict:
    """Load the passes of ``cam`` from ``render_dir``, the AI image from ``image``, measure, write the debug JPG."""
    passes = load_passes(render_dir, cam)
    ai = V.read_rgb(image)
    result = measure(passes, ai, kind=kind, params=params, cam=cam, mask_fn=mask_fn)
    if debug:
        write_debug(result, ai, debug)
    return result


def add_arguments(parser) -> None:
    parser.add_argument("--render-dir", required=True, help="folder with <cam>.png and its _index/_depth_mm/_normal passes")
    parser.add_argument("--image", required=True, help="the AI image (resized to the render when the size differs)")
    parser.add_argument("--cam", required=True)
    parser.add_argument("--kind", choices=(KIND_EXTERIOR, KIND_INTERIOR), default=None,
                        help="default: exterior when the view shows sky, else interior")
    parser.add_argument("--debug", default=None, help="write the debug JPEG here (kept lines green, lost red)")
    parser.add_argument("--json", default=None, help="write the result JSON here")
    parser.add_argument("--min", type=float, default=None, help="exit 1 when the fidelity is under this (default: exit 0)")


def run_from_args(args) -> int:
    try:
        result = run(args.render_dir, args.image, args.cam, kind=args.kind, debug=args.debug)
    except ValueError as exc:
        print(f"gate fidelity: {exc}", file=sys.stderr)
        return 2
    doc = public(result)
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    comps = " ".join(f"{k} {v}" for k, v in doc["components"].items())
    chance = " ".join(f"{k} {v}" for k, v in doc["chance"].items())
    print(f"FIDELITY {args.cam} {doc['kind']} {doc['fidelity']} ({comps}; chance {chance}; radius {doc['radius_px']} px)")
    for n in doc["notes"]:
        print(f"  note {n}")
    if args.min is not None and (doc["fidelity"] is None or doc["fidelity"] < args.min):
        return 1
    return 0
