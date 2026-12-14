"""The structure region of a view (round P1, 14 Dec 2026; docs/roadmap_structure.md phase 3).

What: phase 3 turns the AI polish on strongly enough to look real, so the change gate no longer compares the whole image
(sky, ground, vegetation, furniture and people are free to change). It compares the building's shell as drawn: the walls,
the openings (doors and windows), the roof planes and the soffits. The silhouette of the shell against the sky is a wall
edge, so it is held. This module makes the region from the passes the render stage already writes (object index, depth,
normal) and the scene manifest's index table; numpy and OpenCV only.

Two regions, one planarity rule:

- the gate region (``BUILTIN``, kinds walls, openings, slanted, ceiling): what the gate compares;
- the control region (``CONTROL_BUILTIN``, kinds walls, openings, slanted, floor, ceiling, objects): what the rung-1 geometry
  control draws. It is the building, not the gate region: every planar index-0 surface in any orientation (walls, roof
  planes, slab faces, parapets, the stone base, the ground line) and every object that is not furniture, decor or unknown.
  Only the non-planar index-0 pixels (foliage) and those objects are left to the polish.

Kinds: ``walls`` (index-0, |nz| < 0.3), ``slanted`` (index-0, 0.3 <= |nz| <= 0.9: roof planes), ``floor`` (nz > 0.9: the
ground, a terrace, a slab top; the gate leaves it free because a slab top cannot be told from the ground by the passes),
``ceiling`` (nz < -0.9: soffits, slab undersides), ``openings`` (door and window objects), ``objects`` (every other object
region not in ``drop_object_kinds``, control region only).

Planarity (``planar_depth``): the surface must be a plane over a one-sided half window of ``planar_window_px`` x
``planar_window_px // 2 + 1`` (the best of four: left, right, up, down; edge-preserving). Measured on the depth pass:
inverse depth of a plane is affine in the pixel coordinates, so the residual of a local least-squares plane fit of 1/z, taken
relative to the mean 1/z, is ~0 on a wall, a roof plane or the ground, whatever its tilt, and large on foliage (leaf cards at
many depths), a hedge's edge, a depth step. The shading-normal pass is not used: the PBR normal maps of cladding and stone
(materials.py ShaderNodeNormalMap) change it at every pixel of a wall that is geometrically flat (review of round P1, a
bump-mapped base kept 2 % of its pixels under a normal-coherence rule); they do not touch depth. A half window that holds a
depth-0 (sky) pixel is not planar, so a surface keeps every row at least ``planar_window_px // 2 + 1`` px thick and ``grow_px``
(at least that band, ``params_of`` refuses less) gives back the rest of its silhouette.

A pixel that is planar only in a half window is kept only when (review of round P1, passes 3 and 4) it lies within ``band_px``
of a "core" patch (pixels whose whole ``planar_window_px`` x ``planar_window_px`` window is one plane, in a patch that passes
``min_component_frac``, read over the union of the surfaces of the region's own kinds: a fascia board between a roof plane and a
soffit has its core in them), AND its depth is within ``band_depth_rel`` of the depth range of the core pixels in its band window,
AND it is not on the far side of an occluding step (no occluder within ``planar_window_px // 2 + 1`` is nearer by more than
``STEP_DEPTH_REL``; an occluder is the nearer pixel of an adjacent pair whose depths differ by more than ``STEP_DEPTH_REL``,
as in ``V.geometry_edges``, so a plane receding at a grazing angle is no step). A cornice, a coping, a slab edge or a column lies next to its wall (the core) at the wall's depth, so it
stays; a leaf card (4 to 12 px, a plane on itself, touching cards at other depths) has no core and a crown of them is free,
as foliage is; the wall seen through the holes of a crown is behind a nearer step and a leaf 40 to 50 % in front of the facade
is out of the depth range, so a tree in front of a facade keeps no rim. Caveat: a tree within ``band_depth_rel`` (20 %) of the
facade's depth, with no step in front of the leaves, keeps a rim of at most ``band_px``. The mask is then closed
(``close_px``) and a patch under ``min_component_frac`` of the view dropped (a trunk, a post, a lamp).

Leaking the safe way: a hedge face or a plot wall that is planar is checked like a wall (stricter than needed); a wall that
is not planar (a very rough facade) is free. The kept share of ``struct:walls`` is recorded per view (``walls_kept_share``);
under ``min_walls_kept`` the runner warns. A region under ``min_share`` of the view has no structure to hold:
``restrict`` then returns the whole-image mode and the gate decides that view as before (said in the record).

``restrict(...)`` is what ``wenart.gate.api.Gate.prepare`` calls; the polish runner calls ``control_mask`` for the geometry
control. The record is the ``structure_region`` entry of the gate metrics
(contract ``wenart.schema.contracts.check_structure_region``).
"""
from __future__ import annotations

from typing import Optional

import numpy as np

from wenart import views as V

# Version of the code that makes the region (planarity rule, kinds, closing, growing): in the gate key of a phase-3 reference.
# Raise it with every change of how a region is computed; a change of a parameter is already in the key.
REGION_CODE_VERSION = "5"           # 1: normal-coherence planarity; 2: depth plane fit, half windows; 3: half-window pixels near a core;
                                    # 4: ... and at the core's depth, not behind a nearer step; 5: a step is an adjacent depth jump
MODE_REGION = "walls_and_openings"      # the mode name stays (stored records, contract); the kinds are in the record
MODE_WHOLE = "whole_image"
OPENING_KINDS = ("door", "window")
KINDS = ("walls", "openings", "slanted", "floor", "ceiling", "objects")
SLANTED_NZ_MIN = V.WALL_NZ_ABS_MAX      # slanted: 0.3 <= |nz| <= 0.9 (between the wall and the floor / ceiling rules)
SLANTED_NZ_MAX = V.FLOOR_NZ_MIN
# Copies of ``polish.yaml: phase3.region`` and ``phase3.control_region`` (``wenart.polish.config.PHASE3_BUILTIN``; tests pin
# the three equal).
BUILTIN = {"kinds": ["walls", "openings", "slanted", "ceiling"], "planar_window_px": 7, "planar_residual_rel": 0.003,
           "close_px": 5, "min_component_frac": 0.002, "grow_px": 4, "min_share": 0.01, "min_walls_kept": 0.5,
           # band_px (derived, not a key) = planar_window_px // 2 + planar_window_px - 1 = 9: a half-window-only pixel is kept within
           # band_px of a full-window core; band_depth_rel: and only within this share of the core's depth range
           "band_depth_rel": 0.20}
# The control region has its own, smaller ``min_component_frac``: a slab front of 8 x 400 px is 0.15 % of a 1920 x 1080 view
# and must stay (the gate's 0.2 % would drop it; a thin building edge is part of what the control holds).
CONTROL_BUILTIN = {"kinds": ["walls", "openings", "slanted", "floor", "ceiling", "objects"],
                   "drop_object_kinds": ["furniture", "decor", "unknown"], "min_component_frac": 0.0002}
STRUCT_OF_KIND = {"walls": V.STRUCT_WALLS, "ceiling": V.STRUCT_CEILING, "floor": V.STRUCT_FLOOR,
                  "slanted": V.STRUCT_SLANTED}
PARAM_KEYS = ("planar_window_px", "planar_residual_rel", "close_px", "min_component_frac", "grow_px", "min_share",
              "min_walls_kept", "band_depth_rel")
STEP_DEPTH_REL = 0.03       # the depth step that is a geometry edge: ``V.geometry_edges`` ``depth_rel`` (a test pins the two equal)


def _check_grow(out: dict) -> None:
    """The growth must give back the silhouette band the plane fit leaves: at least ``planar_window_px // 2 + 1`` px."""
    need = int(out["planar_window_px"]) // 2 + 1
    if int(out["grow_px"]) < need:
        raise ValueError(f"region grow_px {out['grow_px']} is under planar_window_px // 2 + 1 = {need}: the growth must "
                         f"cover the band the plane fit leaves at a silhouette")


def _check_band_depth(out: dict) -> None:
    """``band_depth_rel`` is a share of the core's depth range: 0 would drop every thin element, 1 or more keep every leaf."""
    if not 0.0 < float(out["band_depth_rel"]) < 1.0:
        raise ValueError(f"region band_depth_rel {out['band_depth_rel']} is not in (0, 1)")


def params_of(given: Optional[dict] = None) -> dict:
    """``BUILTIN`` under ``given`` (a ``polish.yaml phase3.region`` dict); the kinds and the growth are checked."""
    out = {**BUILTIN, **(given or {})}
    out["kinds"] = list(out["kinds"])
    bad = [k for k in out["kinds"] if k not in KINDS]
    if bad:
        raise ValueError(f"region kinds {bad} are none of {', '.join(KINDS)}")
    _check_grow(out)
    _check_band_depth(out)
    return out


def control_params_of(given: Optional[dict] = None, region: Optional[dict] = None) -> dict:
    """The control region's parameters: ``CONTROL_BUILTIN`` under ``given`` (``phase3.control_region``), with the planarity,
    closing and growing parameters of the gate region ``region`` (one rule for both)."""
    out = {**params_of(region), **CONTROL_BUILTIN, **(given or {})}
    out["kinds"] = list(out["kinds"])
    out["drop_object_kinds"] = list(out["drop_object_kinds"])
    bad = [k for k in out["kinds"] if k not in KINDS]
    if bad:
        raise ValueError(f"control region kinds {bad} are none of {', '.join(KINDS)}")
    _check_grow(out)
    _check_band_depth(out)
    return out


def planar_depth(depth_mm, window_px: int, residual_rel: float, full: bool = False) -> np.ndarray:
    """bool H x W: the pixels that lie on one plane of the depth pass (see the module docstring); with ``full`` only those
    whose whole centred ``window_px`` x ``window_px`` window is one plane (the rule of review pass 2, the "core").

    Edge-preserving plane fit (review of round P1, pass 2): a pixel is planar when the best of its four one-sided half
    windows (``window_px`` x ``window_px // 2 + 1``: left, right, up, down) is one plane. A surface at least
    ``window_px // 2 + 1`` px thick (a cornice, a coping, a slab edge) so has planar rows on itself even when its far side
    is the sky or another depth, and ``grow_px`` covers the rest. A foliage patch is noisy in every half window and stays
    non-planar. The fit is a least-squares fit of the inverse depth u = 1 / z over the window (box filters of u, x, y and
    their products); a window is a plane when it has no depth-0 pixel and the residual standard deviation is at most
    ``residual_rel`` of the mean inverse depth."""
    import cv2
    z = np.asarray(depth_mm, dtype=np.float64) / 1000.0
    valid = z > 0
    u = np.where(valid, 1.0 / np.where(valid, z, 1.0), 0.0)
    h, w = z.shape
    k = max(3, int(window_px) | 1)
    half = k // 2 + 1
    xs = np.broadcast_to(np.arange(w, dtype=np.float64), (h, w))
    ys = np.broadcast_to(np.arange(h, dtype=np.float64)[:, None], (h, w))
    vf = valid.astype(np.float64)
    prods = {"u": u, "x": xs, "y": ys, "uu": u * u, "xx": xs * xs, "yy": ys * ys, "xu": xs * u, "yu": ys * u}
    prods = {n: np.ascontiguousarray(a, dtype=np.float64) for n, a in prods.items()}

    def plane_in(kw: int, kh: int, ax: int, ay: int) -> np.ndarray:
        def box(a):
            return cv2.blur(a, (kw, kh), anchor=(ax, ay), borderType=cv2.BORDER_REFLECT_101)
        full = box(vf) > 1.0 - 1e-9
        mu, mx, my = box(prods["u"]), box(prods["x"]), box(prods["y"])
        vu = box(prods["uu"]) - mu * mu
        vx = np.maximum(box(prods["xx"]) - mx * mx, 1e-9)
        vy = np.maximum(box(prods["yy"]) - my * my, 1e-9)
        cxu = box(prods["xu"]) - mx * mu
        cyu = box(prods["yu"]) - my * mu
        resid = np.sqrt(np.maximum(vu - cxu * cxu / vx - cyu * cyu / vy, 0.0))
        return full & (mu > 0) & (resid <= float(residual_rel) * mu)

    c = k // 2
    if full:
        return plane_in(k, k, c, c)
    out = plane_in(half, k, half - 1, c)                   # left: columns x-3 .. x
    out |= plane_in(half, k, 0, c)                         # right: x .. x+3
    out |= plane_in(k, half, c, half - 1)                  # up: rows y-3 .. y
    out |= plane_in(k, half, c, 0)                         # down: y .. y+3
    return out


def _close_and_filter(mask, close_px: int, min_px: int) -> np.ndarray:
    import cv2
    m = np.asarray(mask, dtype=np.uint8)
    if close_px and close_px > 1:
        kernel = np.ones((int(close_px), int(close_px)), np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, kernel)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros(n, dtype=bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= int(min_px)
    return keep[labels]


def band_px(window_px: int) -> int:
    """How far a thin surface may lie from a full-window planar surface (a core) and still be kept: the core of a neighbour lies
    ``window_px // 2`` px inside it, and a surface of ``window_px - 1`` px (the thickest that has no full window itself) lies
    ``window_px // 2 + window_px - 1`` px from that core: 9 px for the window of 7 (a 6 px cornice; measured 0.99 of its pixels
    kept, 0.82 with 8 px, the far row then given back only by ``grow_px``). Derived from ``planar_window_px``, not a key."""
    return int(window_px) // 2 + int(window_px) - 1


def planar(mask, planar_ok, params: dict, core=None, depth=None, building=None) -> np.ndarray:
    """``mask`` where the surface is planar, closed, without the patches under the size limit.

    ``planar_ok`` is the half-window rule (a thin surface is planar on itself); ``core`` is the full-window rule, ``depth``
    the depth pass (any unit; needed with ``core``), ``building`` the union of the surfaces of the region's own kinds (the core
    is taken from it; default: ``mask`` only). With ``core`` a half-window-only pixel is kept only within ``band_px`` of
    a core patch that passes the size limit, at the core's depth (``band_depth_rel``) and not behind a nearer step (module
    docstring; review of round P1, passes 3 and 4): a cornice, a coping or a slab edge lies next to its wall, while the
    fragments of a crown of leaf cards (4 to 12 px, each a plane on itself, no full window anywhere) have no core and are
    free, and so is the facade seen through the holes of a crown."""
    h, w = np.asarray(mask).shape
    surface = np.asarray(mask, dtype=bool)
    min_px = int(round(float(params["min_component_frac"]) * h * w))
    close = int(params["close_px"])
    sel = surface & planar_ok
    if core is not None:
        import cv2
        base = _close_and_filter((surface if building is None else np.asarray(building, dtype=bool)) & core, close, min_px)
        k = 2 * band_px(int(params["planar_window_px"])) + 1
        reach = cv2.dilate(base.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
        dz = np.asarray(depth, dtype=np.float32)
        big = np.float32(1e9)
        cz_max = cv2.dilate(np.where(base, dz, 0).astype(np.float32), np.ones((k, k), np.uint8))
        cz_min = -cv2.dilate(np.where(base, -dz, -big).astype(np.float32), np.ones((k, k), np.uint8))
        tau = float(params["band_depth_rel"])
        at_depth = (dz >= cz_min * (1 - tau)) & (dz <= cz_max * (1 + tau))
        r = int(params["planar_window_px"]) // 2 + 1
        occ = np.zeros(dz.shape, dtype=bool)                   # the nearer pixel of each adjacent depth jump (an occluder)
        for a, b in (((slice(None), slice(None, -1)), (slice(None), slice(1, None))),
                     ((slice(None, -1), slice(None)), (slice(1, None), slice(None)))):
            da, db = dz[a], dz[b]
            jump = (da > 0) & (db > 0) & (np.abs(da - db) > STEP_DEPTH_REL * np.minimum(da, db))
            occ[a] |= jump & (da < db)
            occ[b] |= jump & (db < da)
        nearest = cv2.erode(np.where(occ, dz, big).astype(np.float32), np.ones((2 * r + 1, 2 * r + 1), np.uint8))
        behind = (dz > 0) & (nearest < dz * (1 - STEP_DEPTH_REL))      # on the far side of an occluding step
        sel = surface & core | (sel & reach & at_depth & ~behind)
    return _close_and_filter(sel, close, min_px) & surface


def index0_surfaces(regs: V.Regions, index, normal) -> dict[str, np.ndarray]:
    """``{"walls", "slanted", "floor", "ceiling"}``: the index-0 pixels of the view by the world normal (the first, third and
    fourth are the ``struct:`` regions of ``views.regions``; ``slanted`` is made here)."""
    nrm = V._float_normal(normal)
    zero = (np.asarray(index) == 0) & ~regs.background & V.normal_hit(nrm)
    nz = nrm[:, :, 2]
    absz = np.abs(nz)
    return {"walls": zero & (absz < V.WALL_NZ_ABS_MAX),
            "slanted": zero & (absz >= SLANTED_NZ_MIN) & (absz <= SLANTED_NZ_MAX),
            "floor": zero & (nz > V.FLOOR_NZ_MIN), "ceiling": zero & (nz < V.CEILING_NZ_MAX)}


def _grow(mask, radius_px: int) -> np.ndarray:
    """``mask`` dilated by ``radius_px`` (a square window; ``wenart.gate.edges.grow``)."""
    from wenart.gate import edges
    return edges.grow(mask, radius_px)


def _opening_ids(regs: V.Regions) -> list[str]:
    return [rid for rid in regs.object_ids() if regs.kinds.get(rid) in OPENING_KINDS]


def _object_ids(regs: V.Regions, p: dict) -> list[str]:
    drop = set(p.get("drop_object_kinds") or [])
    return [rid for rid in regs.object_ids() if regs.kinds.get(rid) not in drop]


def structure_region(regs: V.Regions, index, depth_mm, normal, params: Optional[dict] = None) -> dict:
    """The region of one view: ``{"mask", "grown", "parts": {kind: bool mask}, "object_ids", "px": {...}, "params"}``.

    ``params``: a gate-region dict (``params_of``) or a control-region dict (``control_params_of``); ``kinds`` decides.
    ``mask`` = the parts as they are; ``grown`` = the mask grown by ``grow_px`` (what the gate keeps valid pixels and
    reference edges in); ``object_ids`` = the object regions the region takes whole (doors and windows; for ``objects`` every
    object not dropped)."""
    p = {**params_of(None), **(params or {})}
    shape = np.asarray(regs.background).shape
    surfaces = index0_surfaces(regs, index, normal)
    ok = planar_depth(depth_mm, int(p["planar_window_px"]), float(p["planar_residual_rel"]))
    core = planar_depth(depth_mm, int(p["planar_window_px"]), float(p["planar_residual_rel"]), full=True)
    building = np.zeros(shape, dtype=bool)                     # the surfaces of the region's own kinds: where the core is read
    for kind in p["kinds"]:
        if kind in surfaces:
            building |= surfaces[kind]
    parts: dict[str, np.ndarray] = {}
    ids: list[str] = []
    for kind in p["kinds"]:
        if kind == "openings":
            ids += [i for i in _opening_ids(regs) if i not in ids]
            parts[kind] = np.zeros(shape, dtype=bool)
            for rid in _opening_ids(regs):
                parts[kind] |= regs.masks[rid]
        elif kind == "objects":
            got = _object_ids(regs, p)
            ids += [i for i in got if i not in ids]
            parts[kind] = np.zeros(shape, dtype=bool)
            for rid in got:
                parts[kind] |= regs.masks[rid]
        else:
            parts[kind] = planar(surfaces[kind], ok, p, core, depth_mm, building)
    mask = np.zeros(shape, dtype=bool)
    for m in parts.values():
        mask |= m
    grown = _grow(mask, int(p["grow_px"]))
    px = {"image": int(mask.size), "region": int(mask.sum()), "grown": int(grown.sum()),
          **{k: int(v.sum()) for k, v in parts.items()}}
    px["dropped"] = sum(int(surfaces[k].sum()) - int(parts[k].sum()) for k in p["kinds"] if k in surfaces)
    px["walls_total"] = int(surfaces["walls"].sum())
    return {"mask": mask, "grown": grown, "parts": parts, "object_ids": ids, "px": px, "params": p}


def control_mask(regs: V.Regions, index, depth_mm, normal, params: Optional[dict] = None,
                 region: Optional[dict] = None) -> np.ndarray:
    """The grown control-region mask (bool H x W) of a view: the building as the rung-1 geometry control draws it.

    The growth puts the outline of the kept surfaces back, which would also give back the rim of a dropped object (a sofa
    against the wall), so the masks of the dropped object kinds are cut out of the grown mask: furniture, decor and unknown
    objects are free over their whole pixels, as ``phase3.control_region`` says."""
    p = control_params_of(params, region)
    grown = structure_region(regs, index, depth_mm, normal, p)["grown"]
    if "objects" in p["kinds"]:
        keep = set(_object_ids(regs, p))
        for rid in regs.object_ids():
            if rid not in keep and regs.kinds.get(rid) in set(p["drop_object_kinds"]):
                grown = grown & ~regs.masks[rid]
    return grown


def restrict(regs: V.Regions, valid, index, depth_mm, normal, params: Optional[dict] = None) \
        -> tuple[V.Regions, np.ndarray, dict, Optional[np.ndarray]]:
    """``(regions, valid, record, grown)`` the gate runs on in phase 3 (``grown``: the grown region mask, None in the
    whole-image mode).

    The regions keep the structure ids of the gate kinds (cut to their planar part) and the opening objects; ``valid`` is cut
    to the grown region; ``record`` is the ``structure_region`` entry of the gate metrics (mode, shares, what was dropped).
    A region under ``min_share`` of the view returns the regions and ``valid`` unchanged with the whole-image mode and the
    reason."""
    p = params_of(params)
    info = structure_region(regs, index, depth_mm, normal, p)
    px = info["px"]
    share = px["grown"] / float(px["image"] or 1)
    valid = np.asarray(valid, dtype=bool)
    walls_kept = None
    if "walls" in info["parts"] and px["walls_total"]:
        walls_kept = round(px["walls"] / float(px["walls_total"]), 4)
    record = {"mode": MODE_REGION, "reason": None, "kinds": list(p["kinds"]), "image_px": px["image"],
              "region_px": px["region"], "grown_px": px["grown"], "region_share": round(share, 4),
              "walls_px": px.get("walls", 0), "openings_px": px.get("openings", 0),
              "slanted_px": px.get("slanted", 0), "ceiling_px": px.get("ceiling", 0),
              "dropped_px": px["dropped"], "valid_px": int(valid.sum()),
              "valid_in_region_px": int((valid & info["grown"]).sum()), "opening_ids": list(info["object_ids"]),
              "walls_total_px": px["walls_total"], "walls_kept_share": walls_kept,
              "params": {k: p[k] for k in PARAM_KEYS}}
    if share < float(p["min_share"]):
        record.update(mode=MODE_WHOLE, reason=f"region share {share:.4f} is under min_share {p['min_share']}: "
                                              f"the whole-image gate decides this view")
        return regs, valid, record, None
    keep: dict[str, np.ndarray] = {}
    kinds: dict[str, str] = {}
    for kind in p["kinds"]:
        if kind in ("openings", "objects"):
            continue
        rid = STRUCT_OF_KIND[kind]
        if info["parts"].get(kind) is not None and info["parts"][kind].any():
            keep[rid] = info["parts"][kind]
            kinds[rid] = V.STRUCTURE_KINDS[rid]
    for rid in info["object_ids"]:
        keep[rid] = regs.masks[rid]
        kinds[rid] = regs.kinds[rid]
    pixels = {rid: int(m.sum()) for rid, m in keep.items()}
    indices = {rid: i for rid, i in regs.indices.items() if rid in keep}
    out = V.Regions(masks=keep, kinds=kinds, pixels=pixels, background=regs.background, panes=regs.panes,
                    indices=indices)
    return out, valid & info["grown"], record, info["grown"]


def compared(metrics: dict, regs: V.Regions) -> dict:
    """What the comparison covered, from its metrics: the number of reference edge pixels and, per check, the region ids."""
    edges = metrics.get("edges") or {}
    out = {"edges_ref_px": (edges.get("ref_px") or {}).get("global")}
    for check in ("edges", "added_lines", "depth", "masks", "colour", "neutral", "features"):
        m = metrics.get(check) or {}
        out[check] = sorted((m.get("regions") or {}).keys())
    out["regions"] = sorted(regs.masks)
    return out
