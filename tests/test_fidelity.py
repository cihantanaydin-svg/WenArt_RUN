"""CPU tests of the fidelity number (Milestone 16 A1, ``wenart.gate.fidelity``).

Small synthetic passes: a box building (front wall, side wall, hip roof, windows, a door) on a sky / ground background, and
the room of ``test_gate.build_room`` with a sofa. The unchanged render scores high; a repainted sky, ground and trees beside
the building keep the number; a 12 px shift, a removed window row and an added storey drop it; a re-textured sofa keeps the
interior number, a removed or moved sofa drops it.
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

from wenart import views as V
from wenart.gate import fidelity as F
from wenart.gate.__main__ import main as gate_main

from test_gate import build_room, scene_manifest

ROOT = Path(__file__).resolve().parents[1]
W, H = 960, 540
WALL, SIDE, ROOF, WINDOW, DOOR = 0, 0, 0, 21, 22
TABLE = {WINDOW: {"wenart_id": "win_1", "kind": "window", "type": None, "room_id": None, "room_ids": []},
         DOOR: {"wenart_id": "d_1", "kind": "door", "type": None, "room_id": None, "room_ids": []}}


def _poly(pts):
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32)], 1)
    return m > 0


def build_house(storeys=2, win_rows=3, dx=0, dy=0, cols=5):
    """``(passes, rgb)`` of a box house: front wall (depth 20 m), a receding side wall, a hip roof, a window grid, a door.

    ``dx`` / ``dy`` move the whole building; the horizon and the ground stay. Depths are exact planes (1/z affine)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    inv = np.zeros((H, W))
    normal = np.zeros((H, W, 3))
    rgb = np.zeros((H, W, 3), np.float64)
    index = np.zeros((H, W), np.uint16)
    rgb[:] = (170, 200, 235)                                        # sky (depth 0)
    horizon, base = 300, 387
    ground = yy >= horizon
    inv[ground] = 1 / 65 + 0.0004 * (yy[ground] - horizon)
    normal[ground], rgb[ground] = [0, 0, 1], (112, 126, 96)
    x0, x1, x2 = 200 + dx, 640 + dx, 760 + dx
    top = base - 75 * storeys + dy
    bot = base + dy
    front = _poly([(x0, top), (x1, top), (x1, bot), (x0, bot)])
    inv[front], normal[front], rgb[front] = 1 / 20, [0, -1, 0], (196, 176, 152)
    # side wall receding to the right: 1/z falls with x
    side = _poly([(x1, top), (x2, top + 10), (x2, bot - 8), (x1, bot)])
    inv[side] = 1 / 20 - 0.00015 * (xx[side] - x1)
    normal[side], rgb[side] = [1, 0, 0], (146, 128, 110)
    roof = _poly([(x0, top), (x1, top), (x1 - 40, top - 45), (x0 + 40, top - 45)])
    inv[roof] = 1 / 20 - 0.0007 * (top - yy[roof])
    normal[roof], rgb[roof] = [0, -0.6, 0.8], (92, 70, 70)
    nrm = np.linalg.norm(normal, axis=2)
    normal[nrm > 0] /= nrm[nrm > 0][:, None]
    depth_m = np.where(inv > 0, 1 / np.where(inv > 0, inv, 1), 0.0)
    # windows: a grid on the front wall, rows from the top storey down; a door at the bottom left
    ww, wh = 36, 26
    rows = [top + 14 + r * 34 for r in range(win_rows)]
    for r_i, y in enumerate(rows):
        for c in range(cols):
            x = x0 + 40 + c * ((x1 - x0 - 80 - ww) // (cols - 1))
            win = (xx >= x) & (xx < x + ww) & (yy >= y) & (yy < y + wh)
            index[win], depth_m[win], normal[win], rgb[win] = WINDOW, 20.04, [0, -1, 0], (244, 244, 244)
            pane = (xx >= x + 4) & (xx < x + ww - 4) & (yy >= y + 4) & (yy < y + wh - 4)
            rgb[pane] = (120, 160, 210)
    door = (xx >= x0 + 168) & (xx < x0 + 196) & (yy >= bot - 64) & (yy < bot)
    index[door], depth_m[door], normal[door], rgb[door] = DOOR, 20.03, [0, -1, 0], (110, 80, 56)
    passes = {"rgb": np.clip(np.rint(rgb), 0, 255).astype(np.uint8), "index": index, "depth_mm": V.encode_depth_mm(depth_m),
              "normal": V.encode_normal(normal, np.abs(normal).sum(axis=2) > 0), "table": dict(TABLE)}
    return passes, passes["rgb"].copy()


def repaint(passes, trees=True, seed=0):
    """The house image with another sky (gradient + clouds), another ground (grass noise), re-textured walls and trees beside."""
    rng = np.random.default_rng(seed)
    rgb = passes["rgb"].astype(np.float32).copy()
    depth = passes["depth_mm"]
    index = passes["index"]
    sky = depth == 0
    yy = np.linspace(0, 1, H)[:, None]
    blur = lambda a, s: cv2.GaussianBlur(a.astype(np.float32), (0, 0), s)
    clouds = blur(rng.normal(0, 1, (H, W)), 12) * 40
    sky_rgb = np.stack([90 + 90 * yy + clouds, 130 + 80 * yy + clouds, 200 + 40 * yy + clouds], axis=2).clip(0, 255)
    rgb[sky] = sky_rgb[np.broadcast_to(sky, sky.shape)]
    nrm = V.decode_normal(passes["normal"])
    gnd = (depth > 0) & (index == 0) & (nrm[:, :, 2] > 0.9)
    grass = np.stack([60 + blur(rng.normal(0, 1, (H, W)), 1.0) * 40] * 3, axis=2)
    grass = grass * np.array([0.9, 1.5, 0.6]) + np.array([20, 20, 0])
    rgb[gnd] = grass[gnd].clip(0, 255)
    wall = (depth > 0) & (index == 0) & ~gnd
    tex = blur(rng.normal(0, 1, (H, W)), 0.8) * 7
    rgb[wall] = (rgb[wall] * 0.93 + 6 + tex[wall][:, None]).clip(0, 255)
    if trees:
        for cx, cy, r in ((90, 330, 70), (40, 250, 45), (870, 320, 60), (930, 240, 40)):
            yg, xg = np.mgrid[0:H, 0:W]
            blob = (xg - cx) ** 2 + (yg - cy) ** 2 < r * r
            leaves = np.stack([40 + blur(rng.normal(0, 1, (H, W)), 1.5) * 60] * 3, axis=2) * np.array([0.6, 1.4, 0.4])
            rgb[blob] = leaves[blob].clip(0, 255)
            rgb[(xg > cx - 6) & (xg < cx + 6) & (yg >= cy) & (yg < cy + r + 30)] = (70, 50, 40)
    return np.clip(rgb, 0, 255).astype(np.uint8)


@pytest.fixture(scope="module")
def house():
    return build_house()


@pytest.fixture(scope="module")
def base(house):
    passes, rgb = house
    return F.measure(passes, rgb, kind="exterior", cam="house")


def test_exterior_unchanged_render_scores_high(base):
    assert base["fidelity"] >= 0.97
    assert base["components"]["lines"] >= 0.97 and base["components"]["silhouette"] >= 0.97
    assert base["silhouette_method"] == "grabcut"
    assert base["px"]["lines_ref"] > 1500 and base["px"]["lines_hit"] <= base["px"]["lines_ref"]
    assert base["radius_px"] == 1.5 and base["kind"] == "exterior"
    assert 0.0 <= base["chance"]["lines"] < 0.3 and base["raw"]["lines"] == 1.0 and base["unreliable"] == []


def test_exterior_free_things_do_not_lower_it(house):
    passes, _ = house
    got = F.measure(passes, repaint(passes), kind="exterior")
    assert got["fidelity"] >= 0.9, got["components"]
    # sky / ground alone, and trees alone
    got2 = F.measure(passes, repaint(passes, trees=False), kind="exterior")
    assert got2["fidelity"] >= 0.9, got2["components"]


@pytest.mark.parametrize("dx,dy", [(12, 0), (0, 12), (12, 12)])
def test_exterior_shifted_building_drops(house, dx, dy):
    passes, _ = house
    _p, shifted = build_house(dx=dx, dy=dy)
    got = F.measure(passes, shifted, kind="exterior")
    assert got["fidelity"] < 0.8, got["components"]


def test_exterior_removed_window_row_drops(house):
    passes, _ = house
    _p, fewer = build_house(win_rows=2)
    got = F.measure(passes, fewer, kind="exterior")
    assert got["fidelity"] < 0.85, got["components"]
    assert got["components"]["silhouette"] >= 0.95            # the outline is the same; the lines carry it


def test_exterior_added_storey_drops_silhouette(house):
    passes, _ = house
    _p, taller = build_house(storeys=3)
    got = F.measure(passes, taller, kind="exterior")
    assert got["components"]["silhouette"] < 0.85, got["components"]
    assert got["fidelity"] < 0.85


def test_exterior_mask_fn_path_and_resize(house):
    passes, rgb = house
    seen = {}

    def fn(img, seed):
        seen["shape"] = img.shape
        return seed.copy()
    got = F.measure(passes, rgb, kind="exterior", mask_fn=fn)
    assert got["silhouette_method"] == "mask_fn" and got["components"]["silhouette"] >= 0.97
    small = cv2.resize(rgb, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    got = F.measure(passes, small, kind="exterior")
    assert any("image_resized" in n for n in got["notes"]) and got["fidelity"] > 0.8


# --------------------------------------------------------------------------
# 1920 px with a dense texture on the building (review of 18 Dec 2026: texture hits most lines by chance; the number is
# scored above chance and a line must be a run)
# --------------------------------------------------------------------------

def _up(passes, k=2):
    out = dict(passes)
    for key in ("rgb", "index", "depth_mm", "normal"):
        a = passes[key]
        out[key] = cv2.resize(a, (a.shape[1] * k, a.shape[0] * k), interpolation=cv2.INTER_NEAREST)
    return out


@pytest.fixture(scope="module")
def hd():
    passes, _ = build_house()
    passes = _up(passes)
    nrm = V.decode_normal(passes["normal"])
    building = (passes["depth_mm"] > 0) & ~((passes["index"] == 0) & (nrm[:, :, 2] > 0.9))
    return passes, building


def _noise(shape, seed=1):
    rng = np.random.default_rng(seed)
    return cv2.GaussianBlur(rng.normal(0, 1, shape).astype(np.float32), (0, 0), 0.7)[..., None] * 60


def _textured(img, building, seed=1):
    a = img.astype(np.float32)
    a[building] += _noise(img.shape[:2], seed)[building]
    return a.clip(0, 255).astype(np.uint8)


def _hd_measure(passes, img):
    got = F.measure(passes, img, kind="exterior")
    assert got["image"] == [1920, 1080] and got["radius_px"] == 3.0
    return got


def test_hd_texture_on_the_kept_building_keeps_the_number(hd):
    passes, building = hd
    flat = _hd_measure(passes, passes["rgb"])
    got = _hd_measure(passes, _textured(passes["rgb"], building))
    assert flat["fidelity"] >= 0.97 and got["fidelity"] >= 0.9, got
    assert got["chance"]["lines"] > flat["chance"]["lines"] and got["raw"]["lines"] >= 0.98   # the texture hits more by itself; the lines are there


def test_hd_texture_hides_nothing_removed(hd):
    passes, building = hd
    wall = np.array([196, 176, 152], np.uint8)
    no_win = passes["rgb"].copy()
    no_win[passes["index"] > 0] = wall                                       # all windows and the door gone
    got = _hd_measure(passes, _textured(no_win, building))
    assert got["fidelity"] < 0.9 and got["raw"]["lines"] > got["components"]["lines"], got   # raw alone would be higher
    _p, fewer = build_house(win_rows=2)
    fewer = cv2.resize(fewer, (1920, 1080), interpolation=cv2.INTER_NEAREST)
    got = _hd_measure(passes, _textured(fewer, building))
    assert got["fidelity"] < 0.9, got
    got = _hd_measure(passes, _textured(fewer, building, seed=2))
    assert got["fidelity"] < 0.9, got


def test_hd_building_painted_over_with_foliage_drops(hd):
    passes, building = hd
    rng = np.random.default_rng(3)
    g = cv2.GaussianBlur(rng.normal(0, 1, (1080, 1920)).astype(np.float32), (0, 0), 1.5) * 60
    leaves = (np.stack([40 + g] * 3, axis=2) * np.array([0.6, 1.4, 0.4])).clip(0, 255).astype(np.uint8)
    img = passes["rgb"].copy()
    img[building] = leaves[building]
    got = _hd_measure(passes, img)
    assert got["fidelity"] < 0.9, got


def test_chance_correction_and_unreliable_flag():
    assert F.corrected(1.0, 0.76) == 1.0 and F.corrected(0.76, 0.76) == 0.0 and F.corrected(0.5, 0.76) == 0.0
    assert F.corrected(0.88, 0.0) == 0.88 and F.corrected(None, 0.3) is None
    assert F.corrected(0.9, 0.5) == 0.8


def test_other_aspect_ratio_is_refused(house):
    passes, rgb = house
    with pytest.raises(ValueError, match="aspect"):
        F.measure(passes, cv2.resize(rgb, (W, H * 2)), kind="exterior")


def test_kind_is_inferred_from_the_sky(house):
    passes, _ = house
    assert F.infer_kind(passes["depth_mm"]) == "exterior"
    room = build_room()
    assert F.infer_kind(room["depth_mm"]) == "interior"


# --------------------------------------------------------------------------
# Interior
# --------------------------------------------------------------------------

def room_passes(**kw):
    room = build_room(**kw)
    table = V.index_table(scene_manifest())
    return {"rgb": room["rgb"], "index": room["index"], "depth_mm": room["depth_mm"], "normal": room["normal"],
            "table": table}, room


@pytest.fixture(scope="module")
def room():
    return room_passes()


def test_interior_unchanged_scores_high(room):
    passes, r = room
    got = F.measure(passes, r["rgb"], kind="interior", cam="cam_a")
    assert got["fidelity"] >= 0.97, got
    assert got["components"]["shell"] >= 0.97 and got["components"]["furniture"] >= 0.97
    assert "f_1" in got["pieces"]                                  # the sofa is a big piece
    assert got["radius_px"] == 1.0 and got["loose_radius_px"] == 2.0


def test_interior_retextured_sofa_keeps_it(room):
    passes, r = room
    ai = r["rgb"].copy()
    sofa = passes["index"] == 12
    yy, xx = np.mgrid[0:ai.shape[0], 0:ai.shape[1]]
    stripes = ((xx // 6) % 2)[:, :, None]
    ai[sofa] = np.where(stripes, np.array([150, 70, 60]), np.array([120, 40, 40]))[sofa]
    got = F.measure(passes, ai, kind="interior")
    assert got["fidelity"] >= 0.9, got["components"]


def test_interior_removed_or_moved_sofa_drops(room):
    passes, r = room
    gone = build_room(sofa=False)["rgb"]
    got = F.measure(passes, gone, kind="interior")
    assert got["fidelity"] < 0.8, got["components"]
    # moved: the sofa pixels pasted 40 px to the right over the sofa-less room
    sofa = passes["index"] == 12
    moved = gone.copy()
    ys, xs = np.nonzero(sofa)
    moved[ys, np.clip(xs + 40, 0, moved.shape[1] - 1)] = r["rgb"][ys, xs]
    got = F.measure(passes, moved, kind="interior")
    assert got["fidelity"] < 0.8, got["components"]


def test_interior_without_big_piece_uses_the_shell():
    passes, r = room_passes(sofa=False, chair=False)
    got = F.measure(passes, r["rgb"], kind="interior")
    assert got["components"]["furniture"] is None and got["fidelity"] == got["components"]["shell"] >= 0.97


# --------------------------------------------------------------------------
# Files, CLI, debug
# --------------------------------------------------------------------------

def _write_passes(d: Path, cam, passes):
    V.write_png_rgb(d / f"{cam}.png", passes["rgb"])
    V.write_png16(d / f"{cam}_index.png", passes["index"])
    V.write_png16(d / f"{cam}_depth_mm.png", passes["depth_mm"])
    V.write_png_rgb(d / f"{cam}_normal.png", passes["normal"])


def test_cli_and_debug(tmp_path, house, capsys):
    passes, rgb = house
    d = tmp_path / "renders"
    d.mkdir()
    _write_passes(d, "cam_h", passes)
    ai = tmp_path / "ai.png"
    V.write_png_rgb(ai, repaint(passes))
    out = tmp_path / "dbg" / "d.jpg"
    code = gate_main(["fidelity", "--render-dir", str(d), "--image", str(ai), "--cam", "cam_h", "--debug", str(out),
                      "--json", str(tmp_path / "f.json"), "--min", "0.5"])
    text = capsys.readouterr().out
    assert code == 0 and text.startswith("FIDELITY cam_h exterior")
    doc = json.loads((tmp_path / "f.json").read_text())
    assert doc["fidelity"] >= 0.9 and "lines" in doc["components"] and "_debug" not in doc
    img = cv2.imread(str(out))
    assert img is not None and img.shape[:2] == (H, W)
    assert gate_main(["fidelity", "--render-dir", str(d), "--image", str(ai), "--cam", "cam_h", "--min", "0.9999"]) == 1


def test_parameters_are_checked():
    with pytest.raises(ValueError):
        F.params_of({"nonsense": 1})
