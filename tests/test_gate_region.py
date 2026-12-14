"""CPU tests of the phase-3 gate region (round P1, 14 Dec 2026, review pass 1; wenart/gate/region.py,
docs/roadmap_structure.md phase 3).

The gate holds the building's shell as drawn: walls, openings, roof planes (slanted), soffits (ceiling). Sky, ground,
vegetation, context, furniture and decor are free. A surface counts as a wall only where its depth pass is one plane
(planarity is read on the depth, not on the normal map: a bump or normal map changes the normals of a flat wall, never its
depth). Two fixtures: the synthetic room of tests/test_gate.py (fake models) and a synthetic exterior (sky depth 0, ground,
wall, pitched roof, windows, door, foliage).
"""
import json

import cv2
import numpy as np
import pytest
import yaml
from conftest import START_THRESHOLDS
from test_gate import CHAIR, DOOR, SOFA, WINDOW, FakeModels, scene_manifest, texture, write_project, write_view

from wenart import views as V
from wenart.gate import api, debug
from wenart.gate import controls as K
from wenart.gate import region as RG
from wenart.polish import config as PC
from wenart.polish import controls as CT
from wenart.schema import contracts

W, H = 960, 540
PHASE3_GATE = {}


@pytest.fixture(scope="module")
def room(tmp_path_factory):
    out = tmp_path_factory.mktemp("region") / "toy"
    data = write_project(out, W=W, H=H)
    view = V.load_views(out / "renders")["cam_a"]
    whole = api.Gate(thresholds=START_THRESHOLDS, models=FakeModels(), device="cpu")
    phase3 = api.Gate(thresholds=START_THRESHOLDS, models=FakeModels(), device="cpu")
    phase3.configure_structure(RG.BUILTIN, PHASE3_GATE)
    return {"out": out, "data": data, "view": view, "whole": whole, "phase3": phase3,
            "ref_whole": whole.prepare(view, data["rgb"]), "ref": phase3.prepare(view, data["rgb"])}


def _paint(rgb, mask, colour):
    out = rgb.copy()
    out[mask] = colour
    return out


# --------------------------------------------------------------------------
# The synthetic exterior
# --------------------------------------------------------------------------

EW, EH = 960, 540


def _exterior_arrays():
    yy, xx = np.mgrid[0:EH, 0:EW]
    idx = np.zeros((EH, EW), np.uint16)
    d = np.zeros((EH, EW))
    n = np.zeros((EH, EW, 3))
    rgb = np.zeros((EH, EW, 3))
    rgb[:] = [150, 190, 235]                                       # sky: depth 0
    g = yy >= 400
    d[g] = 12 - 6 * (yy[g] - 400) / 140
    n[g] = [0, 0, 1]
    rgb[g] = [90, 140, 70]                                         # ground
    wall = (yy >= 200) & (yy < 400) & (xx >= 250) & (xx < 710)
    d[wall] = 10
    n[wall] = [0, -1, 0]
    rgb[wall] = [225, 220, 205]
    roof = (yy >= 110) & (yy < 200) & (np.abs(xx - 480) < 240 - (200 - yy) * 1.2)   # pitched: eaves y 200, ridge y 110
    d[roof] = 10.5
    n[roof] = [0, -0.7, 0.7]
    rgb[roof] = [70, 60, 60]
    for k, x0 in enumerate((300, 420, 560)):
        w = (yy >= 240) & (yy < 300) & (xx >= x0) & (xx < x0 + 60)
        idx[w] = WINDOW if k == 0 else 0
        d[w] = 10.05
        rgb[w] = [60, 80, 100]
    door = (yy >= 320) & (yy < 400) & (xx >= 440) & (xx < 490)
    idx[door] = DOOR
    d[door] = 10.02
    n[door] = [0, -1, 0]
    rgb[door] = [110, 80, 50]
    rgb += np.random.default_rng(0).normal(0, 1.5, (EH, EW))[:, :, None]
    data = {"rgb": np.clip(rgb, 0, 255).astype(np.uint8), "index": idx, "depth_mm": V.encode_depth_mm(d),
            "normal": V.encode_normal(n, np.abs(n).sum(axis=2) > 0)}
    return data, {"wall": wall, "roof": roof, "door": door, "ground": g}


@pytest.fixture(scope="module")
def exterior(tmp_path_factory):
    out = tmp_path_factory.mktemp("exterior") / "ext"
    (out / "renders").mkdir(parents=True)
    (out / "scene").mkdir()
    data, parts = _exterior_arrays()
    entry = write_view(out / "renders", "ext_1", data)
    (out / "renders" / "render_manifest.json").write_text(json.dumps({"schema_version": "0.1", "renders": [entry]}))
    (out / "scene" / "scene_manifest.json").write_text(json.dumps(scene_manifest()))
    view = V.load_views(out / "renders")["ext_1"]
    whole = api.Gate(thresholds=START_THRESHOLDS, models=FakeModels(), device="cpu")
    phase3 = api.Gate(thresholds=START_THRESHOLDS, models=FakeModels(), device="cpu")
    phase3.configure_structure(RG.BUILTIN, PHASE3_GATE)
    return {"data": data, "parts": parts, "view": view, "whole": whole, "phase3": phase3,
            "ref_whole": whole.prepare(view, data["rgb"]), "ref": phase3.prepare(view, data["rgb"])}


def _cornice_arrays():
    """A wall under a depth-0 sky with a 6 px cornice on top of it (the thin element of review pass 2)."""
    yy, xx = np.mgrid[0:EH, 0:EW]
    d = np.zeros((EH, EW))
    n = np.zeros((EH, EW, 3))
    rgb = np.zeros((EH, EW, 3))
    rgb[:] = [150, 190, 235]
    g = yy >= 400
    d[g] = 12 - 6 * (yy[g] - 400) / 140
    n[g] = [0, 0, 1]
    rgb[g] = [90, 140, 70]
    wall = (yy >= 200) & (yy < 400) & (xx >= 250) & (xx < 710)
    d[wall] = 10
    n[wall] = [0, -1, 0]
    rgb[wall] = [225, 220, 205]
    corn = (yy >= 194) & (yy < 200) & (xx >= 246) & (xx < 714)
    d[corn] = 9.7
    n[corn] = [0, -1, 0]
    rgb[corn] = [90, 85, 80]
    rgb += np.random.default_rng(0).normal(0, 1.5, (EH, EW))[:, :, None]
    data = {"rgb": np.clip(rgb, 0, 255).astype(np.uint8), "index": np.zeros((EH, EW), np.uint16),
            "depth_mm": V.encode_depth_mm(d), "normal": V.encode_normal(n, np.abs(n).sum(axis=2) > 0)}
    return data, corn


def test_a_thin_cornice_against_the_sky_stays_in_both_regions_and_a_raised_one_is_rejected(tmp_path):
    data, corn = _cornice_arrays()
    out = tmp_path / "corn"
    (out / "renders").mkdir(parents=True)
    (out / "scene").mkdir()
    entry = write_view(out / "renders", "ext_1", data)
    (out / "renders" / "render_manifest.json").write_text(json.dumps({"schema_version": "0.1", "renders": [entry]}))
    (out / "scene" / "scene_manifest.json").write_text(json.dumps(scene_manifest()))
    view = V.load_views(out / "renders")["ext_1"]
    gate = api.Gate(thresholds=START_THRESHOLDS, models=FakeModels(), device="cpu")
    gate.configure_structure(RG.BUILTIN, PHASE3_GATE)
    ref = gate.prepare(view, data["rgb"])
    top = np.zeros_like(corn)
    top[192:197, 250:710] = True                                              # the silhouette against the sky
    edge = V.geometry_edges(data["index"], data["depth_mm"], data["normal"]) & top
    assert edge.sum() > 400
    assert (edge & ref.region_mask).sum() >= 0.98 * edge.sum()               # gate region (grown)
    regs = ref.regions
    full = V.regions(data["index"], data["depth_mm"], data["normal"], {})
    ctl = RG.control_mask(full, data["index"], data["depth_mm"], data["normal"])
    assert (edge & ctl).sum() >= 0.98 * edge.sum()                           # control region
    assert RG.planar_depth(data["depth_mm"], 7, 0.003)[195, 300:700].all()   # the cornice rows are planar on themselves
    yy, xx = np.mgrid[0:EH, 0:EW]
    img = data["rgb"].copy()
    img[corn] = [150, 190, 235]
    raised = (yy >= 184) & (yy < 190) & (xx >= 246) & (xx < 714)             # the cornice 10 px higher
    img[raised] = [90, 85, 80]
    res = gate.compare(ref, texture(img, 6))
    assert res["decision"] == "reject", res["reasons"]
    assert gate.compare(ref, texture(data["rgb"], 6))["decision"] == "accept"


def _card_crown(h=900, w=1600, count=7200, lo=4, hi=12, seed=11):
    """A wall at 12 m behind a crown of planar leaf cards of ``lo``..``hi`` px (vegetation.py: cards of 0.07 to 0.22 m), each
    at its own depth (6 to 8 m) and orientation; returns the passes, the crown mask and its inner part (12 px in)."""
    rng = np.random.default_rng(seed)
    index = np.zeros((h, w), np.uint16)
    depth = np.full((h, w), 12.0)
    normal = np.zeros((h, w, 3))
    normal[:] = [0, -1, 0]
    crown = np.zeros((h, w), bool)
    y0, y1, x0, x1 = h // 4, 3 * h // 4, w // 3, 2 * w // 3
    for _ in range(count):
        cy, cx = int(rng.integers(y0, y1)), int(rng.integers(x0, x1))
        hh, ww = (int(v) for v in rng.integers(lo, hi + 1, 2))
        ys, xs = np.mgrid[0:hh, 0:ww]
        gx, gy = rng.normal(0, 0.01, 2)
        depth[cy:cy + hh, cx:cx + ww] = rng.uniform(6.0, 8.0) + gx * xs + gy * ys     # one plane per card
        tilt = rng.normal(0, 1, 3)
        tilt[2] *= 0.25
        normal[cy:cy + hh, cx:cx + ww] = tilt / np.linalg.norm(tilt)
        crown[cy:cy + hh, cx:cx + ww] = True
    inner = crown.copy()
    inner[:y0 + 12] = inner[y1 - 12:] = False
    inner[:, :x0 + 12] = inner[:, x1 - 12:] = False
    dmm = V.encode_depth_mm(depth)
    return index, dmm, V.encode_normal(normal, np.ones((h, w), bool)), inner


@pytest.mark.parametrize("sizes", [(4, 12), (2, 6), (6, 16)])
def test_a_crown_of_planar_leaf_cards_is_free_in_the_gate_region_and_the_control(sizes):
    """Review of round P1, pass 3: every fragment of a leaf card is a plane on itself, and the half windows read it as one;
    cards at other depths touch, so a size filter on the plain mask kept the crown (30 to 90 % of it in the gate region and
    the control at 1920 x 1080). The foliage is left free: at most 10 % of the crown stays in either."""
    index, dmm, n8, inner = _card_crown(lo=sizes[0], hi=sizes[1])
    regs = V.regions(index, dmm, n8, {})
    gate = RG.structure_region(regs, index, dmm, n8, RG.params_of(None))["grown"]
    control = RG.control_mask(regs, index, dmm, n8)
    assert inner.sum() > 40000
    assert gate[inner].mean() <= 0.10, gate[inner].mean()
    assert control[inner].mean() <= 0.10, control[inner].mean()
    assert control[:60].mean() > 0.95 and gate[:60].mean() > 0.95            # the wall around it is held


def _rim_crown(lo, hi, layers, h=1080, w=1920, seed=5):
    """A tree crown of alpha-cut leaf cards (40 % of a card is leaf, random depth 7 to 9 m) in front of a facade at 15 m, at
    the render size (review of round P1, pass 4): the facade is seen through the holes of the crown. Returns the passes, the
    leaf mask, the crown's envelope and the distance of each pixel inside the envelope from its outline."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    index = np.zeros((h, w), np.uint16)
    depth = np.zeros((h, w))
    normal = np.zeros((h, w, 3))
    wall = (yy >= 100) & (yy < 900)
    depth[wall] = 15.0
    normal[wall] = [0, -1, 0]
    ground = yy >= 900
    depth[ground] = 30 - 25 * (yy[ground] - 900) / 180
    normal[ground] = [0, 0, 1]
    env = ((yy - 450) / 280.0) ** 2 + ((xx - 960) / 260.0) ** 2 <= 1.0
    leaf = np.zeros((h, w), bool)
    ys_, xs_ = np.nonzero(env)
    for _ in range(int(layers * env.sum() / (((lo + hi) / 2) ** 2 * 0.4))):
        i = int(rng.integers(len(ys_)))
        cy, cx = ys_[i] - hi // 2, xs_[i] - hi // 2
        hh, ww = (int(v) for v in rng.integers(lo, hi + 1, 2))
        noise = cv2.GaussianBlur(rng.random((hh, ww)).astype(np.float32), (0, 0), max(1.0, hh / 6.0))
        opaque = noise > np.quantile(noise, 0.6)
        ys, xs = np.mgrid[0:hh, 0:ww]
        gx, gy = rng.normal(0, 0.01, 2)
        sl = (slice(cy, cy + hh), slice(cx, cx + ww))
        z = rng.uniform(7.0, 9.0) + gx * xs + gy * ys
        tilt = rng.normal(0, 1, 3)
        tilt[2] *= 0.25
        tilt /= np.linalg.norm(tilt)
        depth[sl] = np.where(opaque, z, depth[sl])
        normal[sl] = np.where(opaque[..., None], tilt, normal[sl])
        leaf[sl] |= opaque
    dist = cv2.distanceTransform(env.astype(np.uint8), cv2.DIST_L2, 5)
    return index, V.encode_depth_mm(depth), V.encode_normal(normal, np.abs(normal).sum(axis=2) > 0), leaf, env, dist


@pytest.mark.parametrize("cards,layers", [((4, 12), 2.4), ((15, 30), 2.4), ((15, 30), 1.0)])
def test_a_tree_in_front_of_a_facade_keeps_no_rim_of_leaves_in_the_gate_region_or_the_control(cards, layers):
    """Review of round P1, pass 4: the facade seen through the holes of a crown is planar right up to the leaf and within
    reach of the facade's core, so the band, the closing and the growth ringed every hole and pinned the crown's edge (40 to
    85 % of the leaf pixels in the outer 16 px, in both regions). A half-window-only pixel is kept only when its depth is
    within ``band_depth_rel`` of the core's depth range and it is not behind a nearer step: at most 20 % of the leaf pixels
    4 to 16 px inside the crown's outline stay, the wall outside the crown stays held."""
    index, dmm, n8, leaf, env, dist = _rim_crown(*cards, layers)
    regs = V.regions(index, dmm, n8, {})
    gate = RG.structure_region(regs, index, dmm, n8, RG.params_of(None))["grown"]
    control = RG.control_mask(regs, index, dmm, n8)
    rim = leaf & env & (dist >= 4) & (dist < 16)
    assert rim.sum() > 3000
    assert gate[rim].mean() <= 0.20, gate[rim].mean()
    assert control[rim].mean() <= 0.20, control[rim].mean()
    far = np.zeros_like(env)
    far[150:400, 100:600] = True                                              # facade well outside the crown
    assert gate[far].mean() > 0.95 and control[far].mean() > 0.95


def test_a_thin_fascia_between_a_slanted_roof_and_a_soffit_stays_in_the_gate_region():
    """Review of round P1, pass 4: the core is taken from the union of the region's own kinds, so a 5 px fascia board (walls)
    between a roof plane (slanted) and a 6 px soffit (ceiling), with no wall core within the band, keeps its edges."""
    h, w = 1080, 1920
    yy, xx = np.mgrid[0:h, 0:w]
    index = np.zeros((h, w), np.uint16)
    depth = np.zeros((h, w))
    normal = np.zeros((h, w, 3))
    cols = (xx >= 300) & (xx < 1600)
    roof = cols & (yy >= 200) & (yy < 380)
    depth[roof] = 20.0 - 0.01 * (yy[roof] - 200)
    normal[roof] = [0, -np.sqrt(0.5), np.sqrt(0.5)]
    fascia = cols & (yy >= 380) & (yy < 385)
    depth[fascia] = 18.0
    normal[fascia] = [0, -1, 0]
    soffit = cols & (yy >= 385) & (yy < 391)
    depth[soffit] = 18.3 + 0.02 * (yy[soffit] - 385)
    normal[soffit] = [0, 0, -1]
    wall = cols & (yy >= 391) & (yy < 900)
    depth[wall] = 19.0
    normal[wall] = [0, -1, 0]
    ground = yy >= 900
    depth[ground] = 30 - 10 * (yy[ground] - 900) / 180
    normal[ground] = [0, 0, 1]
    dmm = V.encode_depth_mm(depth)
    n8 = V.encode_normal(normal, np.abs(normal).sum(axis=2) > 0)
    regs = V.regions(index, dmm, n8, {})
    edge = V.geometry_edges(index, dmm, n8) & (cv2.dilate(fascia.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    assert edge.sum() > 1000
    gate = RG.structure_region(regs, index, dmm, n8, RG.params_of(None))["grown"]
    control = RG.control_mask(regs, index, dmm, n8)
    assert (edge & gate).sum() >= 0.99 * edge.sum(), (edge & gate).sum() / edge.sum()
    assert (edge & control).sum() >= 0.99 * edge.sum()


def test_a_thin_cornice_on_a_receding_facade_is_not_behind_a_step():
    """Review of round P1, pass 5: depth falls steadily along a facade seen at a grazing angle; that is no occluding step, so
    the 6 px cornice on top of it (against the sky) keeps its edges in the gate region and the control (0.949 when the nearest
    depth of any pixel in the window counted as an occluder)."""
    h, w = 1080, 1920
    yy, xx = np.mgrid[0:h, 0:w]
    index = np.zeros((h, w), np.uint16)
    depth = np.zeros((h, w))
    normal = np.zeros((h, w, 3))
    cols = (xx >= 300) & (xx < 800)
    inv = 1 / 8.0 + (1 / 60.0 - 1 / 8.0) * (xx - 300) / 500.0              # 8 m to 60 m over 500 px
    wall = cols & (yy >= 300) & (yy < 900)
    depth[wall] = 1 / inv[wall]
    normal[wall] = [0.7, -0.7, 0]
    cornice = cols & (yy >= 294) & (yy < 300)
    depth[cornice] = 0.97 / inv[cornice]
    normal[cornice] = [0.7, -0.7, 0]
    ground = yy >= 900
    depth[ground] = 30 - 25 * (yy[ground] - 900) / 180
    normal[ground] = [0, 0, 1]
    dmm = V.encode_depth_mm(depth)
    n8 = V.encode_normal(normal, np.abs(normal).sum(axis=2) > 0)
    regs = V.regions(index, dmm, n8, {})
    edge = V.geometry_edges(index, dmm, n8) & (cv2.dilate(cornice.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    assert edge.sum() > 400
    gate = RG.structure_region(regs, index, dmm, n8, RG.params_of(None))["grown"]
    control = RG.control_mask(regs, index, dmm, n8)
    assert (edge & gate).sum() >= 0.99 * edge.sum(), (edge & gate).sum() / edge.sum()
    assert (edge & control).sum() >= 0.99 * edge.sum(), (edge & control).sum() / edge.sum()


def test_band_depth_rel_is_range_checked():
    for bad in (0, -0.1, 1, 1.5):
        with pytest.raises(ValueError, match="band_depth_rel"):
            RG.params_of({"band_depth_rel": bad})
        with pytest.raises(ValueError, match="band_depth_rel"):
            RG.control_params_of({"band_depth_rel": bad})
    assert RG.params_of({"band_depth_rel": 0.5})["band_depth_rel"] == 0.5


def test_the_band_follows_from_the_window_a_core_patch_reaches_the_far_row_of_a_thin_surface():
    """A full-window core lies ``window // 2`` px inside its neighbour, so a surface of ``window - 1`` px (no core of its own)
    lies up to ``window // 2 + window - 1`` px from the core: 9 px for the window of 7 (review of round P1, pass 4)."""
    assert RG.band_px(7) == 9
    assert RG.band_px(5) == 6


def test_the_band_depth_tolerance_is_named_and_the_step_is_the_geometry_edge_depth_rel():
    import inspect
    assert RG.BUILTIN["band_depth_rel"] == 0.20 == PC.PHASE3_BUILTIN["region"]["band_depth_rel"]
    assert RG.params_of({"band_depth_rel": 0.1})["band_depth_rel"] == 0.1
    assert RG.STEP_DEPTH_REL == inspect.signature(V.geometry_edges).parameters["depth_rel"].default
    assert RG.REGION_CODE_VERSION == "5"


def test_the_growth_must_cover_the_band_the_plane_fit_leaves():
    with pytest.raises(ValueError, match="grow_px"):
        RG.params_of({"grow_px": 3})
    with pytest.raises(ValueError, match="grow_px"):
        RG.control_params_of({"grow_px": 2})
    assert RG.params_of({"planar_window_px": 5, "grow_px": 3})["grow_px"] == 3
    assert RG.CONTROL_BUILTIN["min_component_frac"] < RG.BUILTIN["min_component_frac"]
    assert RG.control_params_of()["min_component_frac"] == RG.CONTROL_BUILTIN["min_component_frac"]


def test_the_exterior_region_holds_the_shell_and_leaves_sky_and_ground_free(exterior):
    ref, parts = exterior["ref"], exterior["parts"]
    assert ref.region_info["mode"] == RG.MODE_REGION
    assert (ref.region_mask & parts["roof"]).any()                           # the roof planes belong to the building
    assert (ref.regions.masks["struct:slanted"] & parts["roof"]).sum() > 0.9 * parts["roof"].sum()
    assert not (ref.region_mask & parts["ground"])[430:, :].any()            # the ground is free
    assert not ref.region_mask[:100, :].any()                                # the sky is free


def test_a_wall_foot_moved_15_px_is_rejected(exterior):
    base, parts = exterior["data"]["rgb"], exterior["parts"]
    img = base.copy()
    yy, xx = np.mgrid[0:EH, 0:EW]
    img[(yy >= 400) & (yy < 415) & (xx >= 250) & (xx < 710)] = [225, 220, 205]    # the wall runs 15 px further down
    res = exterior["phase3"].compare(exterior["ref"], texture(img, 6))
    assert res["decision"] == "reject", res["reasons"]


def test_ground_re_textured_and_sky_recoloured_is_accepted(exterior):
    base, parts = exterior["data"]["rgb"], exterior["parts"]
    img = base.copy()
    img[parts["ground"]] = (150, 130, 90)                                    # gravel instead of lawn
    img[:100, :] = (235, 150, 120)                                           # a sunset sky above the roof
    img = texture(img, 8)
    assert exterior["whole"].compare(exterior["ref_whole"], img)["decision"] == "reject"
    res = exterior["phase3"].compare(exterior["ref"], img)
    assert res["decision"] == "accept", res["reasons"]


def test_a_texture_pass_is_accepted(exterior):
    res = exterior["phase3"].compare(exterior["ref"], texture(exterior["data"]["rgb"], 6))
    assert res["decision"] == "accept", res["reasons"]


@pytest.mark.parametrize("name", ["flat_roof", "one_more_storey", "bigger_roof"])
def test_a_redrawn_roof_is_rejected(exterior, name):
    """Decision of the review: the roof is part of the building, so the gate holds its plane and its silhouette."""
    base, parts = exterior["data"]["rgb"], exterior["parts"]
    yy, xx = np.mgrid[0:EH, 0:EW]
    img = base.copy()
    if name == "flat_roof":
        img[parts["roof"]] = [150, 190, 235]
        img[(yy >= 185) & (yy < 200) & (xx >= 250) & (xx < 710)] = [80, 80, 80]
    elif name == "one_more_storey":
        img[(yy >= 110) & (yy < 200) & (xx >= 250) & (xx < 710)] = [225, 220, 205]
        img[(yy >= 130) & (yy < 180) & (xx >= 300) & (xx < 360)] = [60, 80, 100]
    else:
        bigger = (yy >= 60) & (yy < 200) & (np.abs(xx - 480) < 300 - (200 - yy) * 1.2)
        img[bigger & ~parts["wall"]] = [70, 60, 60]
    res = exterior["phase3"].compare(exterior["ref"], texture(img, 6))
    assert res["decision"] == "reject", res["reasons"]


# --------------------------------------------------------------------------
# The constants
# --------------------------------------------------------------------------

def test_the_region_constants_match_in_yaml_and_module():
    cfg = yaml.safe_load(open(PC.CONFIG_PATH, encoding="utf-8"))
    assert cfg["phase3"]["region"] == RG.BUILTIN == PC.PHASE3_BUILTIN["region"]
    assert cfg["phase3"]["control_region"] == RG.CONTROL_BUILTIN == PC.PHASE3_BUILTIN["control_region"]
    assert cfg["phase3"] == PC.PHASE3_BUILTIN
    assert cfg["phase3"]["gate"] == {} == PC.PHASE3_BUILTIN["gate"]          # colour.global_max is NOT withdrawn
    assert RG.BUILTIN["kinds"] == ["walls", "openings", "slanted", "ceiling"]
    assert RG.params_of({"grow_px": 9})["grow_px"] == 9
    assert RG.control_params_of({"drop_object_kinds": ["decor"]})["drop_object_kinds"] == ["decor"]
    with pytest.raises(ValueError):
        RG.params_of({"kinds": ["sky"]})
    with pytest.raises(ValueError):
        RG.control_params_of({"kinds": ["sky"]})


# --------------------------------------------------------------------------
# The region mask
# --------------------------------------------------------------------------

def _scene(normal_of=None, depth_of=None, h=200, w=300):
    """A wall facing the camera over the whole view, a window, and a patch of foliage (random normals AND random depth)."""
    index = np.zeros((h, w), np.uint16)
    normal = np.zeros((h, w, 3), np.float32)
    normal[:] = [0, -1, 0]
    depth = np.full((h, w), 4000, np.uint16)
    rng = np.random.default_rng(3)
    leaf = rng.normal(0, 0.6, (80, 90, 3)).astype(np.float32)
    leaf[..., 1] = -1.0
    normal[100:180, 190:280] = leaf / np.linalg.norm(leaf, axis=2, keepdims=True)
    depth[100:180, 190:280] = (3000 + rng.integers(0, 400, (80, 90))).astype(np.uint16)
    index[30:90, 40:100] = 5
    if normal_of is not None:
        normal = normal_of(normal)
    n8 = V.encode_normal(normal, np.ones((h, w), bool))
    regs = V.regions(index, depth, n8, V.index_table({"objects": [{"name": "win_1", "wenart_id": "win_1",
                                                                  "kind": "window", "pass_index": 5}]}))
    return regs, index, depth, n8


def test_planar_wall_is_kept_noisy_foliage_is_dropped_and_openings_are_kept():
    regs, index, depth, n8 = _scene()
    info = RG.structure_region(regs, index, depth, n8)
    walls, openings = info["parts"]["walls"], info["parts"]["openings"]
    assert walls[10:25, 150:250].all()                       # open wall kept
    assert not walls[110:170, 200:270].any()                 # foliage dropped
    assert openings[40:80, 50:90].all() and info["object_ids"] == ["win_1"]
    assert info["px"]["dropped"] > 2000 and info["grown"].sum() > info["mask"].sum()


def test_a_spatially_correlated_35_degree_normal_map_does_not_drop_the_wall():
    """Finding 3 of the review: a bump or normal map on a flat wall tilts the normals up to 35 degrees; the depth of the
    wall stays one plane, so the wall stays in the region (planarity is read on the depth pass)."""
    def bumpy(normal):
        h, w = normal.shape[:2]
        rng = np.random.default_rng(7)
        field = cv2.GaussianBlur(rng.normal(0, 1, (h, w, 2)).astype(np.float32), (0, 0), 3)
        field = field / (np.abs(field).max() or 1.0) * np.tan(np.radians(35.0))
        out = normal.copy()
        tilt = np.stack([field[..., 0], np.full((h, w), -1.0, np.float32), field[..., 1]], axis=2)
        out[:90] = (tilt / np.linalg.norm(tilt, axis=2, keepdims=True))[:90]
        return out
    regs, index, depth, n8 = _scene(normal_of=bumpy)
    info = RG.structure_region(regs, index, depth, n8)
    wall_top = info["parts"]["walls"][:90]
    surface = RG.index0_surfaces(regs, index, n8)["walls"][:90]
    assert surface.sum() > 10000 and wall_top.sum() >= 0.9 * surface.sum()
    assert not info["parts"]["walls"][110:170, 200:270].any()                # the foliage (depth noise) is still dropped


def test_planar_depth_reads_a_slanted_plane_as_one_plane_and_a_step_as_not():
    h, w = 80, 120
    yy, xx = np.mgrid[0:h, 0:w]
    u = 0.2 + 0.0004 * xx + 0.0002 * yy                                      # inverse depth of a tilted plane
    ok = RG.planar_depth(np.round(1000.0 / u).astype(np.uint16), 7, 0.003)
    assert ok[5:-5, 5:-5].mean() > 0.98
    step = np.full((h, w), 4000, np.uint16)
    step[:, 60:] = 4300
    ok = RG.planar_depth(step, 7, 0.003)
    assert ok[:, :50].all() and ok[:, 70:].all()                             # each side of a step is a plane (edge-preserving)
    assert RG.planar_depth(step, 7, 0.003)[:, 56:64].all()                   # ... up to the step itself
    stripe = np.full((h, w), 4000, np.uint16)
    stripe[:, 60:62] = 4300                                                  # a 2 px stripe: thinner than the half window
    assert not RG.planar_depth(stripe, 7, 0.003)[:, 60:62].any()
    thick = np.full((h, w), 4000, np.uint16)
    thick[:, 60:66] = 4300                                                   # a 6 px stripe: planar on itself
    assert RG.planar_depth(thick, 7, 0.003)[10:70, 61:65].all()
    hole = np.full((h, w), 4000, np.uint16)
    hole[40, 60] = 0
    ok = RG.planar_depth(hole, 7, 0.003)
    assert not ok[40, 60] and ok[38:43, 58:63].sum() == 24                   # a depth-0 pixel is no plane; its neighbours are


def test_slanted_surfaces_are_their_own_kind():
    regs, index, depth, n8 = _scene(normal_of=lambda n: np.where(np.arange(n.shape[0])[:, None, None] < 60,
                                                                  np.array([0, -0.7, 0.7], np.float32), n))
    surf = RG.index0_surfaces(regs, index, n8)
    assert surf["slanted"][:28].all() and not surf["slanted"][95:, :150].any()
    info = RG.structure_region(regs, index, depth, n8)
    assert info["parts"]["slanted"][8:26, 10:290].all() and "slanted" in RG.KINDS


def test_small_region_falls_back_to_the_whole_image_with_the_reason():
    h, w = 120, 160
    index = np.zeros((h, w), np.uint16)
    normal = np.zeros((h, w, 3), np.float32)
    normal[:] = [0, 0, 1]                                    # all floor: no wall pixel
    n8 = V.encode_normal(normal, np.ones((h, w), bool))
    depth = np.full((h, w), 4000, np.uint16)
    regs = V.regions(index, depth, n8, {})
    valid = ~regs.background & ~regs.panes
    out, valid2, rec, grown = RG.restrict(regs, valid, index, depth, n8, RG.BUILTIN)
    assert rec["mode"] == RG.MODE_WHOLE and grown is None and out is regs and valid2 is valid
    assert "min_share" in rec["reason"] and rec["region_share"] < 0.01
    assert contracts.check_structure_region(rec) == []


def test_the_control_region_keeps_the_building_and_drops_foliage():
    regs, index, depth, n8 = _scene()
    mask = RG.control_mask(regs, index, depth, n8)
    assert mask[10:25, 150:250].all() and mask[40:80, 50:90].all()           # wall and window
    assert not mask[115:165, 205:265].any()                                  # foliage
    floor_regs, f_index, f_depth, f_n8 = _scene(normal_of=lambda n: np.broadcast_to(np.array([0, 0, 1], np.float32),
                                                                                     n.shape).copy())
    assert RG.control_mask(floor_regs, f_index, f_depth, f_n8)[130:160, 20:100].all() is np.True_   # slabs and ground line


def test_the_record_counts_every_pixel_class_and_the_kept_wall_share():
    regs, index, depth, n8 = _scene()
    valid = ~regs.background & ~regs.panes
    out, v2, rec, grown = RG.restrict(regs, valid, index, depth, n8, RG.BUILTIN)
    assert contracts.check_structure_region(rec) == []
    assert rec["dropped_px"] > 0 and rec["grown_px"] >= rec["region_px"] and rec["valid_in_region_px"] <= rec["valid_px"]
    assert 0.5 < rec["walls_kept_share"] < 1.0 and rec["walls_total_px"] > rec["walls_px"]
    bad = dict(rec, walls_kept_share=1.5)
    assert contracts.check_structure_region(bad)
    assert contracts.check_structure_region({k: v for k, v in rec.items() if k != "dropped_px"})


# --------------------------------------------------------------------------
# The gate
# --------------------------------------------------------------------------

def test_phase3_reference_is_cut_to_the_shell(room):
    ref, whole = room["ref"], room["ref_whole"]
    assert set(ref.regions.masks) == {"struct:walls", "struct:ceiling", "win_1", "d_1"}
    assert ref.region_info["mode"] == RG.MODE_REGION and 0.05 < ref.region_info["region_share"] < 0.9
    assert not (ref.valid & ~ref.region_mask).any() and not (ref.edges & ~ref.region_mask).any()
    assert ref.valid.sum() < whole.valid.sum() and ref.edges.sum() < whole.edges.sum()
    assert ref.gate_key != whole.gate_key                    # the region changes the key: no stored verdict is reused


def test_a_line_painted_on_a_wall_inside_the_region_is_rejected(room):
    gate, ref, data = room["phase3"], room["ref"], room["data"]
    x0, y0, x1, y1 = data["boxes"]["wall"]
    framed = data["rgb"].copy()
    cv2.rectangle(framed, (x0 + 200, y0 + 30), (x0 + 360, y0 + 130), (120, 100, 80), 3)
    res = gate.compare(ref, framed)
    assert res["decision"] == "reject"
    assert any(r["check"] == "added_lines" and r["region"] == "struct:walls" for r in res["reasons"])
    rec = res["metrics"]["structure_region"]
    assert rec["mode"] == RG.MODE_REGION and "struct:walls" in rec["compared"]["added_lines"]


def test_a_window_moved_past_the_limit_inside_the_region_is_rejected(room):
    gate, ref, data = room["phase3"], room["ref"], room["data"]
    shifted = texture(K.shift_object(data["rgb"], data["index"], data["depth_mm"], WINDOW, 25), 6)
    res = gate.compare(ref, shifted)
    assert res["decision"] == "reject"
    assert any(r["check"] == "edges" and r["region"] == "win_1" for r in res["reasons"])


def test_floor_and_furniture_changed_outside_the_region_are_accepted(room):
    """The same edit is rejected by the whole-image gate: the test proves the region, not a lenient gate."""
    data = room["data"]
    index = data["index"]
    changed = data["rgb"].copy()
    regs = room["ref_whole"].regions
    changed[regs.masks["struct:floor"]] = (40, 160, 60)      # a green floor (ground; slab tops are free)
    changed[index == SOFA] = (200, 40, 40)                   # a recoloured sofa
    changed = texture(changed, 8)
    old = room["whole"].compare(room["ref_whole"], changed)
    assert old["decision"] == "reject"
    new = room["phase3"].compare(room["ref"], changed)
    assert new["decision"] == "accept", new["reasons"]
    assert new["metrics"]["structure_region"]["mode"] == RG.MODE_REGION


def test_a_recoloured_ceiling_is_held_it_is_a_soffit_of_the_shell(room):
    data = room["data"]
    changed = data["rgb"].copy()
    changed[room["ref_whole"].regions.masks["struct:ceiling"]] = (90, 130, 200)
    res = room["phase3"].compare(room["ref"], texture(changed, 8))
    assert res["decision"] == "reject"
    assert any(r["region"] in ("struct:ceiling", "global") for r in res["reasons"])


def test_the_per_pixel_colour_mean_is_not_withdrawn_and_the_wall_colour_keeps_its_role(room):
    gate = room["phase3"]
    assert gate.thresholds["colour"]["global_max"] == START_THRESHOLDS["colour"]["global_max"]
    assert gate.thresholds == gate.base_thresholds or gate.thresholds["colour"] == gate.base_thresholds["colour"]
    assert gate.thresholds["colour"]["region_max"] == START_THRESHOLDS["colour"]["region_max"]
    data, ref = room["data"], room["ref"]
    tinted = data["rgb"].astype(np.float32)
    wall = room["ref"].regions.masks["struct:walls"]
    tinted[wall] += np.array([40, -10, -50], np.float32)     # the whole wall turns yellow: a colour drift
    res = gate.compare(ref, np.clip(tinted, 0, 255).astype(np.uint8))
    assert res["decision"] == "reject"
    assert any(r["check"] in ("colour", "neutral") for r in res["reasons"])


def test_the_gate_key_holds_the_region_code_version(room, monkeypatch):
    key = room["ref"].gate_key
    info = {"depth": {"repo": "r", "revision": "1"}}
    th = room["phase3"].base_thresholds
    region = dict(RG.BUILTIN)
    a = api.make_gate_key("abc", info, th, region)
    monkeypatch.setattr(RG, "REGION_CODE_VERSION", "other")
    assert api.make_gate_key("abc", info, th, region) != a                   # a new region code: no stored verdict is reused
    assert api.make_gate_key("abc", info, th) == api.make_gate_key("abc", info, th, None)   # the whole-image key is unchanged
    assert key != room["ref_whole"].gate_key


def test_thresholds_for_follows_the_mode_of_the_record(room):
    gate = room["phase3"]
    assert gate.thresholds_for({"structure_region": {"mode": RG.MODE_REGION}}) is gate.thresholds
    assert gate.thresholds_for({"structure_region": {"mode": RG.MODE_WHOLE}}) is gate.base_thresholds
    assert gate.thresholds_for({}) is gate.base_thresholds and gate.thresholds_for(None) is gate.base_thresholds
    assert room["whole"].thresholds_for({"structure_region": {"mode": RG.MODE_REGION}}) is room["whole"].base_thresholds


def test_the_verdict_record_names_the_region_share_and_what_was_compared(room):
    res = room["phase3"].compare(room["ref"], texture(room["data"]["rgb"], 6))
    rec = res["metrics"]["structure_region"]
    assert contracts.check_structure_region(rec) == []
    assert rec["region_share"] == room["ref"].region_info["region_share"]
    assert rec["kinds"] == ["walls", "openings", "slanted", "ceiling"]
    assert {"struct:walls", "struct:ceiling", "win_1", "d_1"} == set(rec["compared"]["regions"])
    assert rec["compared"]["edges_ref_px"] > 0 and "win_1" in rec["compared"]["edges"]
    assert "struct:floor" not in rec["compared"]["regions"]
    assert any("building's shell" in w for w in room["ref"].warnings)
    bad = dict(rec, mode="sky")
    assert contracts.check_structure_region(bad)


def test_compare_enforces_the_record_contract(room):
    """Finding 5: a malformed per-view record stops the comparison (``Gate.compare`` calls ``check_structure_region``)."""
    import copy
    ref = copy.copy(room["ref"])
    ref.region_info = dict(ref.region_info, region_px=-1)
    with pytest.raises(contracts.ContractError):
        room["phase3"].compare(ref, texture(room["data"]["rgb"], 6))


def test_a_low_kept_wall_share_is_warned(room):
    gate = api.Gate(thresholds=START_THRESHOLDS, models=FakeModels(), device="cpu")
    gate.configure_structure({**RG.BUILTIN, "min_walls_kept": 1.01}, PHASE3_GATE)
    ref = gate.prepare(room["view"], room["data"]["rgb"])
    assert any("walls" in w and "kept" in w for w in ref.warnings), ref.warnings


def test_the_debug_image_writes_the_region_overlay(room, tmp_path):
    gate, ref = room["phase3"], room["ref"]
    test = texture(room["data"]["rgb"], 6)
    res = gate.compare(ref, test)
    path = gate.write_debug(ref, test, res, tmp_path / "cam_a_a1_gate.jpg")
    overlay = tmp_path / "cam_a_a1_gate_overlay.jpg"
    assert path.is_file() and overlay.is_file() and overlay.stat().st_size <= debug.MAX_BYTES
    # the whole-image gate writes no overlay
    res2 = room["whole"].compare(room["ref_whole"], test)
    room["whole"].write_debug(room["ref_whole"], test, res2, tmp_path / "w_gate.jpg")
    assert not (tmp_path / "w_gate_overlay.jpg").exists()


def test_geometry_control_is_cut_to_the_building(room):
    a = room["view"]
    index, depth, normal, rgb = a.read_index(), a.read_depth_mm(), a.read_normal(), a.read_rgb()
    regs = room["ref_whole"].regions
    mask = RG.control_mask(regs, index, depth, normal)
    full = CT.make_control("geometry", rgb, index, depth, normal)
    cut = CT.make_control("geometry", rgb, index, depth, normal, region=mask)
    assert cut.shape == full.shape and (cut > 0).sum() < (full > 0).sum()
    near = cv2.dilate(mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0   # the 2 px line width
    assert not (cut[~near] > 0).any()
    for obj in (SOFA, CHAIR):                                # furniture is free over its pixels, not only inside its outline
        on = index == obj
        assert not mask[on].any() and (full[on] > 0).sum() > 100
        assert (cut[on] > 0).sum() < 0.25 * (full[on] > 0).sum(), obj   # only the 2 px line width of the kept wall is left
    d_full = CT.make_control("depth", rgb, index, depth, normal)
    d_cut = CT.make_control("depth", rgb, index, depth, normal, region=mask)
    assert np.array_equal(d_full, d_cut)                     # the depth control stays whole


def test_the_exterior_control_keeps_the_roof_outline_and_the_wall_ground_line_and_drops_foliage():
    data, parts = _exterior_arrays()
    index, depth, n8 = data["index"], data["depth_mm"], data["normal"]
    rng = np.random.default_rng(5)
    tree = (slice(250, 330), slice(120, 200))                                 # foliage in the ground area: random depth
    depth = depth.copy()
    n8 = n8.copy()
    depth[tree] = (4000 + rng.integers(0, 600, (80, 80))).astype(np.uint16)
    leaf = rng.normal(0, 0.8, (80, 80, 3)).astype(np.float32)
    n8[tree] = V.encode_normal(leaf / np.linalg.norm(leaf, axis=2, keepdims=True), np.ones((80, 80), bool))
    regs = V.regions(index, depth, n8, V.index_table(scene_manifest()))
    mask = RG.control_mask(regs, index, depth, n8)
    full = CT.make_control("geometry", None, index, depth, n8)[..., 0] > 0
    cut = CT.make_control("geometry", None, index, depth, n8, region=mask)[..., 0] > 0
    assert full[108:114, 400:560].sum() > 0 and cut[108:114, 400:560].sum() > 0.8 * full[108:114, 400:560].sum()   # ridge
    assert cut[396:404, 260:700].sum() > 0.8 * full[396:404, 260:700].sum()                                       # wall foot
    assert cut[tree].sum() < 0.2 * full[tree].sum()                                                               # foliage
