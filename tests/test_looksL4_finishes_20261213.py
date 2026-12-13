"""Looks round L4 (13 Dec 2026; user: "Terrible renders continues you need to fix them"): a library window's every non-glass
slot takes the style's frame finish (HSSD windows carry sash and mullion as small untextured metal slots that stayed white next
to the repainted frame), the window reveal takes the frame finish, and the part of a slab no storey above stands on takes the
style's flat roof covering with a parapet (it was the slab's bare plaster: a white band round the upper storey).
CPU, pure (Blender is not needed)."""
import json
import math
from pathlib import Path

import pytest

from wenart.blender import exposed_roof as XR
from wenart.blender import facade as FA
from wenart.blender import finish_rules as FR
from wenart.blender import opening_build as OB
from wenart.schema import contracts as CT

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- a generated multi-slot window asset
class _Sock:
    def __init__(self, v):
        self.default_value = v


class _Inputs(dict):
    pass


class _Principled:
    type = "BSDF_PRINCIPLED"

    def __init__(self, metallic=0.0, transmission=0.0, alpha=1.0):
        self.inputs = _Inputs({"Metallic": _Sock(metallic), "Transmission Weight": _Sock(transmission),
                               "Alpha": _Sock(alpha)})


class _Tree:
    def __init__(self, node):
        self.nodes = [node]


class _Mat:
    def __init__(self, name, metallic=0.0, transmission=0.0, alpha=1.0):
        self.name = name
        self.use_nodes = True
        self.node_tree = _Tree(_Principled(metallic, transmission, alpha))


def _window_asset():
    """An HSSD-like window: the model's names carry no word (FP_ ...), the sash and the mullion are untextured metal slots of a
    few percent of the surface, the glass is recognised by its transmission (named like the others), the handle by its name."""
    mats = [_Mat("FP_DOORFRAME.002"),                         # 0 the frame: plain, 60 %
            _Mat("FP_DOOR.003", metallic=1.0),                # 1 the sash: metal, 3 %
            _Mat("material.004", metallic=1.0),               # 2 a mullion: metal, 2 %
            _Mat("material.005", transmission=1.0),           # 3 the pane: no word in its name, transmission 1
            _Mat("Window_Handle_metal", metallic=1.0)]        # 4 the handle: named
    shares = [0.60, 0.03, 0.02, 0.34, 0.01]
    return mats, shares


def test_every_non_glass_slot_of_a_window_takes_the_frame_finish_the_old_rule_left_two_white():
    mats, shares = _window_asset()
    glass, finish = _Mat("scene_glass"), _Mat("aluminium_anthracite")
    old = OB.material_map(mats, glass, finish, shares)
    assert [m is finish for m in old] == [True, False, False, False, False]      # sash and mullion stayed as modelled
    new = OB.material_map(mats, glass, finish, shares, frame_slots=True)
    assert new[0] is finish and new[1] is finish and new[2] is finish             # frame, sash, mullion
    assert new[3] is glass                                                        # found by its transmission, not by its index
    assert new[4] is mats[4]                                                      # a handle named so keeps its look


def test_the_slot_report_names_every_slot_its_role_and_why():
    mats, shares = _window_asset()
    glass, finish = _Mat("scene_glass"), _Mat("aluminium_anthracite")
    built = OB.material_map(mats, glass, finish, shares, frame_slots=True)
    rows = OB.slot_report(mats, built, finish, shares)
    assert [r["role"] for r in rows] == ["frame", "frame", "frame", "glass", "hardware"]
    assert [r["repainted"] for r in rows] == [True, True, True, False, False]
    assert rows[3]["slot"] == "material.005" and "transmission" in rows[3]["reason"]
    assert "handle" in rows[4]["reason"]
    assert CT.check_library_slots(rows) == []
    # the old map: the slots left white are listed as hardware, with the reason the old rule had
    old_rows = OB.slot_report(mats, OB.material_map(mats, glass, finish, shares), finish, shares)
    assert [r["role"] for r in old_rows][1:3] == ["hardware", "hardware"]
    bad = [dict(rows[3], repainted=True)]
    assert any("glass slot is repainted" in p for p in CT.check_library_slots(bad))
    assert CT.check_library_slots([]) and CT.check_library_slots([dict(rows[0], reason="")])


def test_a_plain_door_keeps_the_share_rule_for_its_metal():
    mats, shares = _window_asset()
    glass, finish = _Mat("scene_glass"), _Mat("wood")
    plain = OB.material_map(mats, glass, finish, shares)          # frame_slots False: a door
    assert plain[1] is mats[1] and plain[2] is mats[2]            # a small metal of a door leaf is its lock plate


def test_an_unnamed_big_metal_is_the_frame_and_a_hardware_word_in_the_name_is_hardware():
    big = _Mat("Profile", metallic=1.0)
    hinge = _Mat("Hinge_dark")
    glass, finish = _Mat("g"), _Mat("f")
    assert OB.material_map([big, hinge], glass, finish, [0.5, 0.01], frame_slots=True) == [finish, hinge]
    assert OB.is_hardware(hinge, None, by_name_only=True) and not OB.is_hardware(big, 0.01, by_name_only=True)


# ---------------------------------------------------------------- the reveal
def test_the_reveal_takes_the_style_s_window_frame_finish():
    fallback = {"material": "render", "colour": "white", "reason": "fixed"}
    style = {"family": "modern", "window_frame": {"material": "aluminium_anthracite"}}
    look = FA.reveal_look(style, fallback)
    assert look["material"] == "aluminium_anthracite" and "window frame finish" in look["reason"] and look["inferred"]
    outer = dict(style, window_frame={"material": "pvc_white", "outside": {"material": "steel_black", "colour": None}})
    assert FA.reveal_look(outer, fallback)["material"] == "steel_black"      # the reveal is the frame's outer lip
    assert FA.reveal_look({"family": "modern"}, fallback) is fallback        # no frame named: nothing to follow
    assert FA.reveal_look(None, fallback) is fallback


def _kit_building():
    return {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "order": 0}], "rooms": [],
            "walls": [{"id": "w1", "level_id": "L0", "start": [0.0, 0.0], "end": [6.0, 0.0], "thickness": 0.3,
                       "status": "verified", "evidence": []}],
            "openings": [{"id": "o1", "type": "window", "level_id": "L0", "wall_id": "w1", "center": [3.0, 0.0],
                          "width": 1.2, "height": 1.2, "sill_height": 0.9}],
            "site": {}}


def test_the_facade_kit_reveals_are_built_in_the_frame_finish():
    b = _kit_building()
    outline = [[0.0, 0.0], [6.0, 0.0], [6.0, 4.0], [0.0, 4.0]]
    style = {"family": "modern", "window_frame": {"material": "aluminium_anthracite"}}
    kit = FA.facade_kit(b, b["levels"], {"L0": outline}, outline, None, None, FA.family_rules(style), None, style)
    assert [x for x in kit["boxes"] if x["kind"] == "reveal"]
    assert kit["looks"]["reveal"]["material"] == "aluminium_anthracite"
    assert any(a["field"] == "kit:reveal" and "aluminium_anthracite" in a["reason"] for a in kit["assumed"])
    kit = FA.facade_kit(b, b["levels"], {"L0": outline}, outline, None, None, FA.family_rules(None), None, None)
    assert kit["looks"]["reveal"]["material"] == "render"                      # no style frame: the old fixed look
    own = {"reveal": {"material": "steel_black", "colour": None}}
    kit = FA.facade_kit(b, b["levels"], {"L0": outline}, outline, None, None, FA.family_rules(style), own, style)
    assert kit["looks"]["reveal"]["material"] == "steel_black"                  # the agent's slot still wins


# ---------------------------------------------------------------- the exposed flat roof
def _rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _stack(upper=(2.0, 0.0, 18.0, 10.0), extra_rooms=(), below_rooms=(), below_kind="floor"):
    levels = [{"id": "L0", "elevation": 0.0, "kind": below_kind}, {"id": "L1", "elevation": 3.0, "kind": "floor"}]
    rooms = [{"id": "r0", "level_id": "L0", "room_type": "living", "polygon": _rect(0, 0, 20, 10)},
             {"id": "r1", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(*upper)}]
    rooms += list(extra_rooms) + list(below_rooms)
    building = {"levels": levels, "rooms": rooms, "walls": []}
    outlines = {"L0": _rect(0, 0, 20, 10), "L1": _rect(*upper)}
    slabs = {"slabs": [{"id": "sl_L0", "above_level_id": "L0", "below_level_id": None, "z_top": 0.0, "thickness": 0.2,
                        "outline": _rect(0, 0, 20, 10), "voids": []},
                       {"id": "sl_L1", "above_level_id": "L1", "below_level_id": "L0", "z_top": 3.0, "thickness": 0.2,
                        "outline": _rect(0, 0, 20, 10), "voids": []}]}
    return building, levels, slabs, outlines


def test_a_set_back_storey_leaves_two_exposed_strips_with_a_parapet_on_their_free_edges():
    building, levels, slabs, outlines = _stack()
    got = XR.plan(building, levels, slabs, outlines)
    assert len(got["pieces"]) == 2 and got["left"] == []
    for p in got["pieces"]:
        assert p["slab_id"] == "sl_L1" and p["level_id"] == "L1" and p["below_level_id"] == "L0" and p["inferred"]
        assert p["area_m2"] == pytest.approx(19.6, abs=0.5)          # 2 m x 10 m less the slab's edge inset
        assert p["parapet_m"] == pytest.approx(14.0, abs=0.6)        # three free sides; the wall side has none
        assert "not drawn" in p["reason"] and CT.check_exposed_roof(p) == []
    parts = XR.parts(got["pieces"][0], building, outlines)
    cover = parts["cover"]
    assert min(v[2] for v in cover[0]) == pytest.approx(3.0) and max(v[2] for v in cover[0]) == pytest.approx(3.03)
    par = parts["parapet"]
    assert max(v[2] for v in par[0]) == pytest.approx(3.0 + 0.03 + 0.30)
    # no parapet on the wall side: every parapet vertex lies on the free edges of its strip
    xs = {round(v[0], 2) for v in par[0]}
    strip_x = (0.0, 2.0) if min(v[0] for v in cover[0]) < 1.0 else (18.0, 20.0)
    wall_x = strip_x[1] if strip_x[0] == 0.0 else strip_x[0]
    near_wall = [v for v in par[0] if abs(v[0] - wall_x) < 0.5 and 0.3 < v[1] < 9.7]
    assert near_wall == []
    assert parts["coping"] is not None and max(v[2] for v in parts["coping"][0]) == pytest.approx(3.0 + 0.03 + 0.30 + 0.03)
    assert xs


def test_a_straight_stack_and_a_terrace_have_no_exposed_roof():
    building, levels, slabs, outlines = _stack(upper=(0.0, 0.0, 20.0, 10.0))
    assert XR.plan(building, levels, slabs, outlines)["pieces"] == []
    # a terrace of the storey above over one strip: it keeps its own floor, no roof finish there
    terrace = {"id": "rt", "level_id": "L1", "room_type": "terrace", "polygon": _rect(0, 0, 2, 10)}
    building, levels, slabs, outlines = _stack(extra_rooms=[terrace])
    got = XR.plan(building, levels, slabs, outlines)
    assert len(got["pieces"]) == 1 and min(x for x, _ in got["pieces"][0]["polygon"]) > 17.0
    # an open-air room of the storey below under the strip is no roof either
    below = {"id": "rb", "level_id": "L0", "room_type": "terrace", "polygon": _rect(18, 0, 20, 10)}
    building, levels, slabs, outlines = _stack(below_rooms=[below])
    assert len(XR.plan(building, levels, slabs, outlines)["pieces"]) == 1


def test_a_basement_below_and_a_sliver_are_left_and_listed():
    building, levels, slabs, outlines = _stack(below_kind="basement")
    got = XR.plan(building, levels, slabs, outlines)
    assert got["pieces"] == [] and "basement" in got["left"][0]["reason"]
    building, levels, slabs, outlines = _stack(upper=(0.0, 0.0, 19.8, 10.0))       # a 0.2 m strip: a sliver
    assert XR.plan(building, levels, slabs, outlines)["pieces"] == []


def test_the_exposed_roof_contract_names_what_is_missing():
    assert CT.check_exposed_roof({"id": "x"})
    building, levels, slabs, outlines = _stack()
    p = XR.plan(building, levels, slabs, outlines)["pieces"][0]
    assert CT.check_exposed_roof(dict(p, inferred=False))
    assert CT.check_exposed_roof(dict(p, polygon=[[0, 0]]))


def test_the_build_lays_the_style_s_flat_covering_not_a_tile_roof():
    from wenart.blender import build as B

    assert B.flat_covering({"material": "concrete_tiles"})["material"] == "gravel"
    assert B.flat_covering({"material": "standing_seam"})["material"] == "standing_seam"


# ---------------------------------------------------------------- the thresholds
def test_the_thresholds_are_one_block_in_defaults_and_in_the_module():
    import yaml

    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["finishes"] == FR.BUILTIN
    assert FR.params() == FR.BUILTIN
