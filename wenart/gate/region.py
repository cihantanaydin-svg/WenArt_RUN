"""The walls-and-openings region of a view (round P1, 14 Dec 2026; docs/roadmap_structure.md phase 3).

What: phase 3 turns the AI polish on strongly enough to look real, so the change gate no longer compares the whole image
(sky, ground, vegetation, furniture and people are free to change). It compares the part of the view that is the
building's structure: the walls and the openings (doors and windows). This module makes that region from the passes the
render stage already writes (object index, depth, normal) and the scene manifest's index table; numpy and OpenCV only.

How:

- openings: the object regions of kind ``door`` and ``window`` (``wenart.views.regions``; frame, leaf and glass share one
  index);
- walls: ``struct:walls`` (index-0 pixels with a near-horizontal normal) kept where the surface is planar. Foliage, hedges and
  cars have no pass index of their own either, so they land in ``struct:walls`` when their normal is horizontal; a leaf
  card cluster has a different normal at every pixel, a wall (even with a bump map) has nearly the same normal in a
  window. ``coherence`` = the length of the mean unit normal over a ``coherence_window_px`` window (1.0 = every normal the
  same); a wall pixel needs ``coherence_min``. The wall mask is then closed (``close_px``: seams, bumps) and a patch under
  ``min_component_frac`` of the view is dropped (a trunk, a post, a lamp);
- ``kinds`` also allows ``ceiling`` and ``floor`` (the same planarity filter), off by default: the ground, a terrace and a
  roof are free in phase 3;
- the region is the union, grown by ``grow_px`` (an edge pixel is marked on the nearer side of a boundary, so the outline of
  a wall or a window belongs to it).

Leaking the safe way: a tree trunk or a plot wall that passes the filter is checked like a wall (stricter than needed);
a wall that fails it (a very rough facade) is free (the polish may change it). The A/B sheets of the pod job draw the
region over the render, so a wrong region is seen. A view whose region is under ``min_share`` of the image has no
structure to hold: ``restrict`` then returns the whole-image mode and the gate decides that view as before (said in the
record, never silent).

``restrict(regs, valid, normal, params)`` is what ``wenart.gate.api.Gate.prepare`` calls: it returns the regions and the
valid mask the rest of the gate runs on, the record that goes into the gate metrics as ``structure_region``, and the grown
region mask for the debug image
(contract ``wenart.schema.contracts.check_structure_region``).
"""
from __future__ import annotations

from typing import Optional

import numpy as np

from wenart import views as V

MODE_REGION = "walls_and_openings"
MODE_WHOLE = "whole_image"
OPENING_KINDS = ("door", "window")
KINDS = ("walls", "openings", "ceiling", "floor")
# A copy of ``polish.yaml: phase3.region`` (``wenart.polish.config.PHASE3_BUILTIN``; a test pins the two equal).
BUILTIN = {"kinds": ["walls", "openings"], "coherence_min": 0.9, "coherence_window_px": 7, "close_px": 5,
           "min_component_frac": 0.002, "grow_px": 4, "min_share": 0.01}
STRUCT_OF_KIND = {"walls": V.STRUCT_WALLS, "ceiling": V.STRUCT_CEILING, "floor": V.STRUCT_FLOOR}


def params_of(given: Optional[dict] = None) -> dict:
    """``BUILTIN`` under ``given`` (a ``polish.yaml phase3.region`` dict); the kinds are checked."""
    out = {**BUILTIN, **(given or {})}
    out["kinds"] = list(out["kinds"])
    bad = [k for k in out["kinds"] if k not in KINDS]
    if bad:
        raise ValueError(f"region kinds {bad} are none of {', '.join(KINDS)}")
    return out


def normal_coherence(normal, window_px: int) -> np.ndarray:
    """float32 H x W: the length of the mean unit normal over a ``window_px`` box (1.0 = every normal the same).

    Pixels with no normal (background) count as a zero vector, so the border of a surface falls under 1.0 on its own."""
    import cv2
    nrm = np.asarray(V._float_normal(normal), dtype=np.float32)
    length = np.linalg.norm(nrm, axis=2)
    unit = nrm / np.where(length > 0, length, 1.0)[:, :, None]
    unit[length <= 0] = 0.0
    k = max(1, int(window_px))
    mean = cv2.blur(np.ascontiguousarray(unit), (k, k), borderType=cv2.BORDER_REPLICATE)
    return np.linalg.norm(mean, axis=2).astype(np.float32)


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


def planar(mask, coherence, params: dict) -> np.ndarray:
    """``mask`` where the surface is planar (coherence), closed, without the patches under the size limit."""
    h, w = np.asarray(mask).shape
    sel = np.asarray(mask, dtype=bool) & (coherence >= float(params["coherence_min"]))
    return _close_and_filter(sel, int(params["close_px"]), int(round(float(params["min_component_frac"]) * h * w))) \
        & np.asarray(mask, dtype=bool)


def structure_region(regs: V.Regions, normal, params: Optional[dict] = None) -> dict:
    """The region of one view: ``{"mask", "grown", "parts": {kind: bool mask}, "object_ids", "px": {...}}``.

    ``mask`` = the walls and openings as they are; ``grown`` = the mask grown by ``grow_px`` (what the gate keeps
    valid pixels and reference edges in); ``object_ids`` = the opening object regions (door, window)."""
    p = params_of(params)
    shape = next(iter(regs.masks.values())).shape if regs.masks else np.asarray(regs.background).shape
    parts: dict[str, np.ndarray] = {}
    coherence = None
    for kind in p["kinds"]:
        if kind == "openings":
            ids = [rid for rid in regs.object_ids() if regs.kinds.get(rid) in OPENING_KINDS]
            m = np.zeros(shape, dtype=bool)
            for rid in ids:
                m |= regs.masks[rid]
            parts[kind] = m
        else:
            base = regs.masks.get(STRUCT_OF_KIND[kind])
            if base is None:
                parts[kind] = np.zeros(shape, dtype=bool)
                continue
            if coherence is None:
                coherence = normal_coherence(normal, int(p["coherence_window_px"]))
            parts[kind] = planar(base, coherence, p)
    opening_ids = [rid for rid in regs.object_ids() if regs.kinds.get(rid) in OPENING_KINDS] \
        if "openings" in p["kinds"] else []
    mask = np.zeros(shape, dtype=bool)
    for m in parts.values():
        mask |= m
    grown = _grow(mask, int(p["grow_px"]))
    px = {"image": int(mask.size), "region": int(mask.sum()), "grown": int(grown.sum()),
          **{k: int(v.sum()) for k, v in parts.items()}}
    dropped = 0
    for kind in p["kinds"]:
        if kind != "openings" and STRUCT_OF_KIND[kind] in regs.masks:
            dropped += int(regs.masks[STRUCT_OF_KIND[kind]].sum()) - int(parts[kind].sum())
    px["dropped"] = dropped
    return {"mask": mask, "grown": grown, "parts": parts, "object_ids": opening_ids, "px": px, "params": p}


def _grow(mask, radius_px: int) -> np.ndarray:
    """``mask`` dilated by ``radius_px`` (a square window; ``wenart.gate.edges.grow``)."""
    from wenart.gate import edges
    return edges.grow(mask, radius_px)


def restrict(regs: V.Regions, valid, normal, params: Optional[dict] = None) \
        -> tuple[V.Regions, np.ndarray, dict, Optional[np.ndarray]]:
    """``(regions, valid, record, grown)`` the gate runs on in phase 3 (``grown``: the grown region mask, None in the
    whole-image mode).

    The regions keep ``struct:walls`` (cut to its planar part) and the opening objects; ``valid`` is cut to the grown region;
    ``record`` is the ``structure_region`` entry of the gate metrics (mode, shares, what was dropped). A region under
    ``min_share`` of the view returns the regions and ``valid`` unchanged with the whole-image mode and the reason."""
    p = params_of(params)
    info = structure_region(regs, normal, p)
    px = info["px"]
    share = px["grown"] / float(px["image"] or 1)
    valid = np.asarray(valid, dtype=bool)
    valid_px = int(valid.sum())
    record = {"mode": MODE_REGION, "reason": None, "kinds": list(p["kinds"]), "image_px": px["image"],
              "region_px": px["region"], "grown_px": px["grown"], "region_share": round(share, 4),
              "walls_px": px.get("walls", 0), "openings_px": px.get("openings", 0),
              "dropped_px": px["dropped"], "valid_px": valid_px,
              "valid_in_region_px": int((valid & info["grown"]).sum()), "opening_ids": list(info["object_ids"]),
              "params": {k: p[k] for k in ("coherence_min", "coherence_window_px", "close_px", "min_component_frac",
                                           "grow_px", "min_share")}}
    if share < float(p["min_share"]):
        record.update(mode=MODE_WHOLE, reason=f"region share {share:.4f} is under min_share {p['min_share']}: "
                                              f"the whole-image gate decides this view")
        return regs, valid, record, None
    keep: dict[str, np.ndarray] = {}
    kinds: dict[str, str] = {}
    for kind in p["kinds"]:
        if kind == "openings":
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
