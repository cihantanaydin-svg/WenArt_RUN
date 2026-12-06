"""6 Dec 2026, round B1, review of the balcony-door convention (R27-CONV):

1. Glass is not window: a drafter's glazed balcony door ('pencere-kapi', 'camli balkon kapisi', 'glass door') is the
   balcony-door element, not the window. Only plain window words (pencere, window, fenster, fenetre, ventana) refuse the
   kind, a door word in the same name overrides a window word, the glass words and the glazing geometry roles do not
   refuse (the exclusivity test protects facade windows).
2. Exclusivity: the key of a layer-only element leaves its stroke count out, and an opening whose element cannot be found
   but whose evidence lies on the element's own layers counts as "elsewhere".
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from test_roundB1_balcony_convention_20261206 import conv, op, run, scene  # noqa: E402

from wenart.ingest import sense_rules as SR  # noqa: E402


@pytest.mark.parametrize("name", ["Glass Door 160x20", "Pencere-Kapi", "camli balkon kapisi", "Cam Kapi", "balkon tur",
                                  "porte vitree", "CAM", "Glazing 160x20"])
def test_a_glazed_balcony_door_name_does_not_make_the_element_a_window(name):
    b, drawn = scene(3, blocks=[name] * 3)
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "door" for k in range(3)), name
    assert conv(b)[0]["held"]


def test_a_plain_window_word_still_refuses_the_kind_and_each_name_is_read_alone():
    for name in ("pencere", "Window 160x20", "Fenster", "fenetre", "ventana"):
        b, drawn = scene(3, blocks=[name] * 3)
        run(b, drawn)
        assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3)), name
        assert "named a window" in conv(b)[0]["reason"]
    assert SR.plain_window_name("Pencere - 160x20") and not SR.plain_window_name("Pencere-Kapi")
    assert not SR.plain_window_name("MYD - CAM-PER") and not SR.plain_window_name("glass door")
    b, drawn = scene(3, blocks=["Glass Door"] * 3, layers=["MYD - PENCERE"] * 3)    # the layer names it a window
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3))


def test_an_opening_on_a_glass_layer_or_block_is_not_refused_but_a_window_one_is():
    b, drawn = scene(3)
    for k in range(3):
        op(b, f"win_{k}")["evidence"][0].update(layer="MYD - CAM", block="Glass Door")
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "door" for k in range(3))
    b, drawn = scene(3)
    op(b, "win_1")["evidence"][0].update(layer="MYD - PENCERE")
    run(b, drawn)
    assert op(b, "win_1")["type"] == "window" and op(b, "win_0")["type"] == "door"


def _facade_window(b, name, cx, strokes_n, layer="ALU", entity=True):
    ids = [f"INSERT:F/{name}/{j}" for j in range(strokes_n)]
    st = [{"id": i, "layer": layer, "block": None, "extent": 1.4,
           "pts": [(cx - 0.7, 0.02 * j - 0.1), (cx + 0.7, 0.02 * j - 0.1)]} for j, i in enumerate(ids)]
    ev = {"file": "plan.dxf", "method": "vector", "confidence": 0.9, "entity": ",".join(ids) if entity else "INSERT:NONE/0"}
    if not entity:
        ev["layer"] = layer
    b["openings"].append({"id": f"fw_{name}", "type": "window", "level_id": "L0", "wall_id": "w_L0_1", "center": [cx, 0.0],
                          "width": 1.4, "height": 1.2, "sill_height": 0.9, "assumed": ["height", "sill_height"],
                          "evidence": [ev]})
    return st


def test_exclusivity_leaves_the_stroke_count_out_of_the_layer_key():
    b, drawn = scene(3, blocks=[None] * 3)                                   # layer-only kind: 'layers:ALU/4'
    assert SR.element_kind(op(b, "win_0"), SR.CP.Level(b, "L0"), drawn)["key"] == "layers:ALU/4"
    for j in range(3):                                                       # facade windows of the same layer, 5 strokes
        drawn.strokes += _facade_window(b, f"a{j}", 3.0 + 3.0 * j, 5)
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3))
    [c] = conv(b)
    assert not c["held"] and c["exclusive"] == 0.5 and "also stands in 3 other opening" in c["reason"]


def test_an_unknown_opening_on_the_elements_layers_counts_as_elsewhere():
    b, drawn = scene(3, blocks=[None] * 3)
    for j in range(3):                                                       # the strokes of their evidence are not found
        _facade_window(b, f"u{j}", 3.0 + 3.0 * j, 4, entity=False)
    assert SR.element_kind(op(b, "fw_u0"), SR.CP.Level(b, "L0"), drawn) is None
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3))
    assert not conv(b)[0]["held"] and conv(b)[0]["exclusive"] == 0.5
    b, drawn = scene(3, blocks=[None] * 3)                                   # unknown openings on other layers do not count
    for j in range(3):
        _facade_window(b, f"u{j}", 3.0 + 3.0 * j, 4, layer="OTHER", entity=False)
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "door" for k in range(3)) and conv(b)[0]["held"]
