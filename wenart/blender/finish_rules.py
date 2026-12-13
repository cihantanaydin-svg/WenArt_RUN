"""The thresholds of the exterior finishes (looks round L4, 13 Dec 2026; user: "Terrible renders continues you need to fix
them"): the frame finish of a library window, the reveal, the roof finish of an exposed flat slab and the top storey's own
cladding.

``BUILTIN`` is a copy of the ``finishes:`` block of ``wenart/defaults.yaml`` (Blender's Python has no PyYAML; a test pins the
two). ``params()`` is ``BUILTIN`` over the file where PyYAML and the file are there. Pure; no project, layer, block, language
or style word anywhere.
"""
from __future__ import annotations

import copy

BUILTIN = {
    # a library window or glazed door: every non-glass slot takes the style's frame finish; only a slot NAMED like hardware
    # (handle, hinge, lock ...) keeps its own look (a small unnamed metal slot is a sash or a mullion)
    "frame_hardware_by_name_only": True,
    # the window reveal takes the style's frame finish (a fixed white before)
    "reveal_follows_frame": True,
    # a flat slab surface under the open sky (the part of a slab no storey above stands on, no terrace): roof finish + parapet
    "exposed_min_area_m2": 1.0,          # a smaller exposed piece is a sliver of the outlines, no roof
    "exposed_min_width_m": 0.5,          # a strip narrower than this is a wall-thickness sliver
    "exposed_cover_m": 0.03,             # the thickness of the covering laid on the slab top
    "exposed_parapet_m": 0.30,           # the parapet over the covering on every free edge (none along a wall)
    "exposed_parapet_thick_m": 0.10,
    "exposed_coping_m": 0.03,            # the cap on the parapet
    "exposed_coping_over_m": 0.02,       # ... overhangs the parapet by this much on each side
    "exposed_wall_tol_m": 0.05,          # an edge this close to the storey above's outline is its wall: no parapet
    "exposed_below_reach_m": 0.30,       # the roof lies over the storey below: its outline plus this much (an eaves lip)
    "exposed_open_air_types": ["balcony", "terrace", "loggia", "garden", "roof"],   # rooms of these types under the slab are no roof
    "exposed_platform_z_tol_m": 0.15,    # a platform / outdoor space of the storey above (its level, or its floor within this of the slab top) is no roof
    "exposed_enclosed_share_max": 0.05,  # a piece with at most this share of free edge, inside the storey above's wall hull, is no roof ...
    "exposed_courtyard_types": ["light_well", "lightwell", "air_shaft", "atrium_void", "courtyard", "void"],   # ... unless a room of these types is on it
    # the top storey takes the style's upper cladding only when it is its own volume
    "upper_setback_min_m": 0.30,         # a strip of this width (either way) between its outline and a storey below's: a set-back
    "upper_iou_min": 0.95,               # ... or an overlap under this share (intersection over union): a different outline
    # glass of a library model (opening_build.is_glass): a slot with transmission over / alpha under these is glass ...
    "glass_transmission_min": 0.5,
    "glass_alpha_max": 0.7,
    # ... and in a window or glazed door (frame slots) a frosted or tinted pane reaches further: it is glass, never frame
    "frame_glass_transmission_min": 0.2,
    "frame_glass_alpha_max": 0.95,
    "frame_glass_satin_roughness_min": 0.3,   # a frosted pane at least this rough takes the satin glass
}

_CACHE: dict = {}


def value(key: str):
    """One threshold (the cached ``params()`` entry; do not mutate a list it returns)."""
    if "p" not in _CACHE:
        params()
    return _CACHE["p"][key]


def params() -> dict:
    """The thresholds (``BUILTIN`` over ``defaults.yaml``'s ``finishes:`` block where PyYAML and the file are there)."""
    if "p" in _CACHE:
        return copy.deepcopy(_CACHE["p"])
    out = copy.deepcopy(BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        out.update(copy.deepcopy(data.get("finishes") or {}))
    except (ImportError, OSError):
        pass
    _CACHE["p"] = copy.deepcopy(out)
    return out
