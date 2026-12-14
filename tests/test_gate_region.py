"""CPU tests of the phase-3 gate region (round P1, 14 Dec 2026; wenart/gate/region.py, docs/roadmap_structure.md phase 3).

The synthetic room of tests/test_gate.py (back wall, side wall, floor, ceiling, window, door, sofa, chair) with the fake
models. Phase 3 compares the walls and the openings only: a wall or an opening that moves, or a line painted on a wall,
is rejected; the floor, the ceiling, the furniture, the sky and the ground are free to change.
"""
import cv2
import numpy as np
import pytest
import yaml
from conftest import START_THRESHOLDS
from test_gate import DOOR, SOFA, WINDOW, FakeModels, write_project, texture

from wenart import views as V
from wenart.gate import api, debug
from wenart.gate import controls as K
from wenart.gate import region as RG
from wenart.polish import config as PC
from wenart.polish import controls as CT
from wenart.schema import contracts

W, H = 960, 540
PHASE3_GATE = {"colour": {"global_max": None}}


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
# The constants
# --------------------------------------------------------------------------

def test_the_region_constants_match_in_yaml_and_module():
    cfg = yaml.safe_load(open(PC.CONFIG_PATH, encoding="utf-8"))
    assert cfg["phase3"]["region"] == RG.BUILTIN == PC.PHASE3_BUILTIN["region"]
    assert cfg["phase3"] == PC.PHASE3_BUILTIN
    assert RG.params_of({"grow_px": 9})["grow_px"] == 9
    with pytest.raises(ValueError):
        RG.params_of({"kinds": ["sky"]})


# --------------------------------------------------------------------------
# The region mask
# --------------------------------------------------------------------------

def _regions(index, normal, table=None):
    depth = np.full(index.shape, 4000, np.uint16)
    return V.regions(index, depth, normal, table or {})


def test_planar_wall_is_kept_noisy_foliage_is_dropped_and_openings_are_kept():
    h, w = 200, 300
    index = np.zeros((h, w), np.uint16)
    normal = np.zeros((h, w, 3), np.float32)
    normal[:] = [0, -1, 0]                                   # a wall facing the camera over the whole view
    rng = np.random.default_rng(3)
    leaf = rng.normal(0, 0.6, (80, 90, 3)).astype(np.float32)   # foliage: a different normal at every pixel
    leaf[..., 1] = -1.0
    normal[100:180, 190:280] = leaf / np.linalg.norm(leaf, axis=2, keepdims=True)
    index[30:90, 40:100] = 5                                 # a window
    table = {5: {"id": "win_1", "kind": "window", "name": "win_1", "room_ids": []}}
    regs = V.regions(index, np.full((h, w), 4000, np.uint16), V.encode_normal(normal, np.ones((h, w), bool)),
                     V.index_table({"objects": [{"name": "win_1", "wenart_id": "win_1", "kind": "window",
                                                 "pass_index": 5}]}))
    info = RG.structure_region(regs, V.encode_normal(normal, np.ones((h, w), bool)))
    walls, openings = info["parts"]["walls"], info["parts"]["openings"]
    assert walls[10:25, 150:250].all()                       # open wall kept
    assert not walls[110:170, 200:270].any()                 # foliage dropped
    assert openings[40:80, 50:90].all() and info["object_ids"] == ["win_1"]
    assert info["px"]["dropped"] > 2000 and info["grown"].sum() > info["mask"].sum()


def test_small_region_falls_back_to_the_whole_image_with_the_reason():
    h, w = 120, 160
    index = np.zeros((h, w), np.uint16)
    normal = np.zeros((h, w, 3), np.float32)
    normal[:] = [0, 0, 1]                                    # all floor: no wall pixel
    n8 = V.encode_normal(normal, np.ones((h, w), bool))
    regs = V.regions(index, np.full((h, w), 4000, np.uint16), n8, {})
    valid = ~regs.background & ~regs.panes
    out, valid2, rec, grown = RG.restrict(regs, valid, n8, RG.BUILTIN)
    assert rec["mode"] == RG.MODE_WHOLE and grown is None and out is regs and valid2 is valid
    assert "min_share" in rec["reason"] and rec["region_share"] < 0.01
    assert contracts.check_structure_region(rec) == []


# --------------------------------------------------------------------------
# The gate
# --------------------------------------------------------------------------

def test_phase3_reference_is_cut_to_walls_and_openings(room):
    ref, whole = room["ref"], room["ref_whole"]
    assert set(ref.regions.masks) == {"struct:walls", "win_1", "d_1"}
    assert ref.region_info["mode"] == RG.MODE_REGION and 0.05 < ref.region_info["region_share"] < 0.9
    assert not (ref.valid & ~ref.region_mask).any() and not (ref.edges & ~ref.region_mask).any()
    assert ref.valid.sum() < whole.valid.sum() and ref.edges.sum() < whole.edges.sum()
    assert room["phase3"].gate_key_of(ref) if hasattr(room["phase3"], "gate_key_of") else ref.gate_key != whole.gate_key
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


def test_floor_ceiling_and_furniture_changed_outside_the_region_are_accepted(room):
    """The same edit is rejected by the whole-image gate: the test proves the region, not a lenient gate."""
    data, view = room["data"], room["view"]
    index = data["index"]
    changed = data["rgb"].copy()
    regs = room["ref_whole"].regions
    changed[regs.masks["struct:floor"]] = (40, 160, 60)      # a green floor (ground)
    changed[regs.masks["struct:ceiling"]] = (90, 130, 200)   # a blue ceiling (sky)
    changed[index == SOFA] = (200, 40, 40)                   # a recoloured sofa
    changed = texture(changed, 8)
    old = room["whole"].compare(room["ref_whole"], changed)
    assert old["decision"] == "reject"
    new = room["phase3"].compare(room["ref"], changed)
    assert new["decision"] == "accept", new["reasons"]
    assert new["metrics"]["structure_region"]["mode"] == RG.MODE_REGION


def test_the_per_pixel_colour_mean_is_withdrawn_but_the_wall_colour_keeps_its_role(room):
    gate = room["phase3"]
    assert gate.thresholds["colour"]["global_max"] is None
    assert gate.thresholds["colour"]["region_max"] == START_THRESHOLDS["colour"]["region_max"]
    assert room["whole"].thresholds["colour"]["global_max"] == START_THRESHOLDS["colour"]["global_max"]
    data, ref = room["data"], room["ref"]
    tinted = data["rgb"].astype(np.float32)
    wall = room["ref"].regions.masks["struct:walls"]
    tinted[wall] += np.array([40, -10, -50], np.float32)     # the whole wall turns yellow: a colour drift
    res = gate.compare(ref, np.clip(tinted, 0, 255).astype(np.uint8))
    assert res["decision"] == "reject"
    assert any(r["check"] in ("colour", "neutral") for r in res["reasons"])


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
    assert rec["region_share"] == room["ref"].region_info["region_share"] and rec["kinds"] == ["walls", "openings"]
    assert {"struct:walls", "win_1", "d_1"} == set(rec["compared"]["regions"])
    assert rec["compared"]["edges_ref_px"] > 0 and "win_1" in rec["compared"]["edges"]
    assert "struct:floor" not in rec["compared"]["regions"]
    assert any("walls and openings" in w for w in room["ref"].warnings)
    bad = dict(rec, mode="sky")
    assert contracts.check_structure_region(bad)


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


def test_geometry_control_is_cut_to_the_region(room):
    a = room["view"]
    index, depth, normal, rgb = a.read_index(), a.read_depth_mm(), a.read_normal(), a.read_rgb()
    full = CT.make_control("geometry", rgb, index, depth, normal)
    cut = CT.make_control("geometry", rgb, index, depth, normal, region=room["ref"].region_mask)
    assert cut.shape == full.shape and (cut > 0).sum() < (full > 0).sum()
    near = cv2.dilate(room["ref"].region_mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0   # the 2 px line width
    assert not (cut[~near] > 0).any()
    assert (full[~near] > 0).any()
    d_full = CT.make_control("depth", rgb, index, depth, normal)
    d_cut = CT.make_control("depth", rgb, index, depth, normal, region=room["ref"].region_mask)
    assert np.array_equal(d_full, d_cut)                     # the depth control stays whole
