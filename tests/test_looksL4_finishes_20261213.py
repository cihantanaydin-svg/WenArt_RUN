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
    if below_kind == "basement":
        # merge round M2: a basement lies BELOW the street storey (a storey at or above it is none, whatever its title says):
        # the street storey is the upper one here
        levels = [{"id": "L0", "elevation": -3.0, "kind": "basement"}, {"id": "L1", "elevation": 0.0, "kind": "floor", "order": 0}]
    rooms = [{"id": "r0", "level_id": "L0", "room_type": "living", "polygon": _rect(0, 0, 20, 10)},
             {"id": "r1", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(*upper)}]
    rooms += list(extra_rooms) + list(below_rooms)
    building = {"levels": levels, "rooms": rooms, "walls": []}
    outlines = {"L0": _rect(0, 0, 20, 10), "L1": _rect(*upper)}
    slabs = {"slabs": [{"id": "sl_L0", "above_level_id": "L0", "below_level_id": None, "z_top": 0.0, "thickness": 0.2,
                        "outline": _rect(0, 0, 20, 10), "voids": []},
                       {"id": "sl_L1", "above_level_id": "L1", "below_level_id": "L0", "z_top": levels[1]["elevation"], "thickness": 0.2,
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


# ================================================================== review pass 1 (13 Dec 2026)
def test_the_exposed_roof_has_a_kind_the_top_downs_show_and_the_roof_checks_leave_alone():
    from wenart.blender import common, schemas, topdown as TD
    from wenart.vision_check import elevation as EL
    from wenart.vision_check import expected as EX

    kind = XR.KIND
    assert kind != "roof" and kind in common.KINDS and kind in schemas.WHOLE_BUILDING_KINDS and kind in EX.NON_ELEMENT_KINDS
    assert kind not in TD.HIDE_KINDS                      # the top-down hides "roof": the white band stayed in the image
    assert kind in TD.COVER_KEEP_KINDS                    # and its parapet over a floor is no cover of the room
    # the elevation check reads the object built as "roof", never a dormer, a chimney or a roof finish before it
    scene = {"objects": [{"kind": "roof", "wenart_id": "chimney_1", "z_range": [3.0, 3.4], "planes": []},
                         {"kind": "roof", "wenart_id": "roof", "z_range": [3.0, 9.0],
                          "planes": [{"points": [[0, 0, 6.0], [1, 0, 9.0]]}]}]}
    assert EL.roof_check({}, scene, None, 0.1)["built"]["ridge"] == pytest.approx(9.0)


def test_a_balcony_that_is_a_site_platform_keeps_its_deck_and_gets_no_parapet():
    building, levels, slabs, outlines = _stack()
    plain = XR.plan(building, levels, slabs, outlines)
    east_plain = next(p for p in plain["pieces"] if min(x for x, _ in p["polygon"]) > 17.0)
    building["site"] = {"platforms": [{"id": "os_L1_b", "polygon": _rect(18, 0, 20, 5), "z": 3.0, "elevated": True},
                                      {"id": "os_L0_b", "polygon": _rect(18, 5, 20, 10), "z": 0.0, "level_id": "L0"}]}
    got = XR.plan(building, levels, slabs, outlines)
    east = next(p for p in got["pieces"] if min(x for x, _ in p["polygon"]) > 17.0)
    assert east["subtracted"] == ["os_L1_b"] and "os_L1_b" in east["reason"]        # named; the L0 platform at z 0 stays out
    assert east["area_m2"] == pytest.approx(east_plain["area_m2"] / 2.0, abs=0.3)
    assert east["parapet_m"] < east_plain["parapet_m"] - 5.0                         # no parapet along the balcony's edges
    for edge in east["free_edges"]:
        assert all(y >= 4.9 for _, y in edge), edge                                  # none on the balcony half
    # the same balcony as an outdoor space with the storey's id and no height
    building["site"] = {"outdoor_spaces": [{"id": "os_b2", "polygon": _rect(18, 0, 20, 5), "level_id": "L1"}]}
    assert next(p for p in XR.plan(building, levels, slabs, outlines)["pieces"]
                if min(x for x, _ in p["polygon"]) > 17.0)["subtracted"] == ["os_b2"]
    # given with the built site's platforms
    building["site"] = {}
    got = XR.plan(building, levels, slabs, outlines, platforms=[{"id": "pf", "polygon": _rect(18, 0, 20, 5), "z": 3.05}])
    assert [p["subtracted"] for p in got["pieces"] if min(x for x, _ in p["polygon"]) > 17.0] == [["pf"]]


def test_a_roof_over_the_lower_storey_is_not_open_sky():
    building, levels, slabs, outlines = _stack()
    hip = {"equations": [(0.1, 0.0, 6.0)], "outline": _rect(-1, -1, 21, 11), "eaves_z": 6.0, "thickness": 0.2}
    got = XR.plan(building, levels, slabs, outlines, roof=hip)
    assert got["pieces"] == [] and any("roof model" in x["reason"] for x in got["left"])
    for eaves in (3.2, 3.0, 2.0):                   # a low roof (a gambrel's lower pitch) stands over the slab all the same
        low = dict(hip, eaves_z=eaves)
        got = XR.plan(building, levels, slabs, outlines, roof=low)
        assert got["pieces"] == [] and any("roof model" in x["reason"] for x in got["left"]), eaves
    opening = dict(hip, openings=[{"polygon": _rect(18, 0, 20, 10)}])   # a terrace cut into the roof is open sky again
    got = XR.plan(building, levels, slabs, outlines, roof=opening)
    assert [min(x for x, _ in p["polygon"]) > 17.0 for p in got["pieces"]] == [True]
    small = dict(hip, outline=_rect(8, 0, 12, 10))  # a roof outline that misses the strips
    assert len(XR.plan(building, levels, slabs, outlines, roof=small)["pieces"]) == 2


def test_what_the_width_filter_drops_is_listed_and_its_cuts_get_no_parapet():
    building, levels, slabs, outlines = _stack(upper=(0.0, 0.0, 19.8, 10.0))       # a 0.2 m strip
    got = XR.plan(building, levels, slabs, outlines)
    assert got["pieces"] == [] and any("narrower" in x["reason"] and "1.9" in x["reason"] for x in got["left"])
    # two blocks joined by a 0.3 m neck: the neck is dropped, the edges its cut leaves are no building edges
    rooms = [{"id": "a", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(4, 0, 8, 4.85)},
             {"id": "b", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(4, 5.15, 8, 10)},
             {"id": "c", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(12, 0, 20, 10)}]
    building, levels, slabs, outlines = _stack(extra_rooms=rooms)
    building["rooms"] = [r for r in building["rooms"] if r["id"] != "r1"]
    outlines.pop("L1")
    got = XR.plan(building, levels, slabs, outlines)
    assert len(got["pieces"]) == 2
    dropped = [x["reason"] for x in got["left"] if "narrower than 0.5 m" in x["reason"]]
    assert len(dropped) == 1 and float(dropped[0].split(" m2")[0]) >= 1.2           # the 4 m x 0.3 m neck
    west = next(p for p in got["pieces"] if max(x for x, _ in p["polygon"]) < 5.0)
    for edge in west["free_edges"]:
        assert all(x < 0.1 or y < 0.1 or y > 9.9 for x, y in edge), edge          # nothing across the cut at x = 4
    assert west["parapet_m"] == pytest.approx(10.0 + 2 * 4.0, abs=0.7)


def test_a_piece_inside_the_walls_above_with_no_free_edge_is_no_roof_unless_a_courtyard_is_recorded():
    ring = [{"id": "n", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(0, 0, 20, 3)},
            {"id": "s", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(0, 7, 20, 10)},
            {"id": "w", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(0, 3, 8, 7)},
            {"id": "e", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(12, 3, 20, 7)}]

    def stack(court=()):
        building, levels, slabs, outlines = _stack(extra_rooms=ring + list(court))
        building["rooms"] = [r for r in building["rooms"] if r["id"] != "r1"]
        outlines.pop("L1")
        return building, levels, slabs, outlines

    got = XR.plan(*stack())
    assert got["pieces"] == [] and any("no courtyard is recorded" in x["reason"] for x in got["left"])
    court = {"id": "c", "level_id": "L0", "room_type": "courtyard", "polygon": _rect(8, 3, 12, 7)}
    got = XR.plan(*stack([court]))
    assert len(got["pieces"]) == 1 and got["pieces"][0]["parapet_m"] == pytest.approx(0.0)


def test_a_frosted_or_tinted_pane_is_glass_in_a_window_and_never_frame():
    mats = [_Mat("FP_FRAME"), _Mat("material.006", transmission=0.3), _Mat("material.007", alpha=0.8),
            _Mat("material.008", transmission=0.3), _Mat("Pane_clear", transmission=1.0)]
    mats[1].node_tree.nodes[0].inputs["Roughness"] = _Sock(0.5)         # frosted and rough: satin
    mats[3].node_tree.nodes[0].inputs["Roughness"] = _Sock(0.05)        # tinted and smooth: clear
    glass, satin, finish = _Mat("scene_glass"), _Mat("satin"), _Mat("anthracite")
    shares = [0.5, 0.2, 0.1, 0.1, 0.1]
    door = OB.material_map(mats, glass, finish, shares)                 # the old thresholds: 0.3 and 0.8 are frame
    assert [m is finish for m in door] == [True, True, True, True, False]
    win = OB.material_map(mats, glass, finish, shares, frame_slots=True, satin=satin)
    assert win == [finish, satin, glass, glass, glass]
    rows = OB.slot_report(mats, win, finish, shares, frame_slots=True)
    assert [r["role"] for r in rows] == ["frame", "glass", "glass", "glass", "glass"]
    assert "satin" in rows[1]["reason"] and "clear" in rows[3]["reason"] and CT.check_library_slots(rows) == []
    assert FR.params()["frame_glass_transmission_min"] < FR.params()["glass_transmission_min"]
    assert FR.params()["frame_glass_alpha_max"] > FR.params()["glass_alpha_max"]


def test_a_hardware_word_is_a_name_token_so_block_is_no_lock():
    assert OB.hardware_named("Door_Handle.001") == ["handle"] and OB.hardware_named("DoorHandleBase") == ["handle"]
    assert OB.hardware_named("DOORHANDLE") == ["handle"]                  # a long word inside one upper-case token
    assert OB.hardware_named("Lock_plate") == ["lock"] and OB.hardware_named("Block_wall") == []
    assert OB.hardware_named("Clock") == [] and OB.hardware_named("Pulley") == []
    block = _Mat("Block_frame", metallic=1.0)
    assert OB.material_map([block], _Mat("g"), _Mat("f"), [0.01], frame_slots=True)[0].name == "f"


def test_a_free_edge_reaches_the_wall_and_a_balcony_that_takes_a_whole_strip_is_listed():
    building, levels, slabs, outlines = _stack()
    got = XR.plan(building, levels, slabs, outlines)
    for p in got["pieces"]:
        east = min(x for x, _ in p["polygon"]) > 17.0
        wall_x = 18.0 if east else 2.0
        reach = [x for edge in p["free_edges"] for x, _ in edge]
        assert (min(reach) <= wall_x) if east else (max(reach) >= wall_x)       # the parapet runs into the wall
    building["site"] = {"platforms": [{"id": "os_L1_all", "polygon": _rect(17.9, -0.5, 20.5, 10.5), "z": 3.0}]}
    got = XR.plan(building, levels, slabs, outlines)
    assert [min(x for x, _ in p["polygon"]) < 3.0 for p in got["pieces"]] == [True]
    building["site"] = {"platforms": [{"id": "os_L1_w", "polygon": _rect(-0.5, -0.5, 2.5, 10.5), "z": 3.0},
                                      {"id": "os_L1_e", "polygon": _rect(17.9, -0.5, 20.5, 10.5), "z": 3.0}]}
    got = XR.plan(building, levels, slabs, outlines)
    assert got["pieces"] == [] and any("os_L1_w" in x["reason"] and "os_L1_e" in x["reason"] for x in got["left"])


def test_a_short_hardware_word_makes_plural_and_door_part_compounds_and_never_block_or_clock():
    for name in ("doorlock", "Bolts", "lockplate", "Knobs", "Padlock", "Lock_Plate.001"):
        assert OB.hardware_named(name), name
    for name in ("Block", "Blocks", "Clock", "Unlock", "Pulley", "Block_wall", "Bolster"):
        assert OB.hardware_named(name) == [], name


def test_the_see_through_fallback_counts_a_frosted_pane_of_a_window_as_glass():
    pane = _Mat("material.006", transmission=0.3)
    assert OB.is_glass(pane, frame=True) and not OB.is_glass(pane)
