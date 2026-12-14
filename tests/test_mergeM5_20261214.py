"""Merge round M5 (14 Dec 2026, finding 9 of the combined review): the facade scheme's base cladding covers the street storey and
every storey under it, whatever the title says. Round M2 relabelled real13's drawn basement L-1, the street storey, as a floor, and
the scheme's base cladding, which chose by ``kind == "basement"``, left it bare: the stone base covered only the underground L-3 and
L-2 and the renders showed no plinth."""
from __future__ import annotations

from wenart.blender import facade as FA
from wenart.levels import rules as LR

STREET_L1 = {"street_storey": {"id": "L-1", "title_id": "L0", "changed": True}}


def _levels():
    """real13's stack after round M2: two real basements, the drawn basement L-1 that is the street storey (relabelled), the floors."""
    return [{"id": "L-3", "elevation": -8.0, "height": 2.5, "kind": "basement", "order": -3},
            {"id": "L-2", "elevation": -5.5, "height": 2.5, "kind": "basement", "order": -2},
            {"id": "L-1", "elevation": -3.0, "height": 3.0, "kind": "floor", "drawn_kind": "basement", "order": -1},
            {"id": "L0", "elevation": 0.0, "height": 2.7, "kind": "floor", "order": 0},
            {"id": "L1", "elevation": 2.7, "height": 2.7, "kind": "floor", "order": 1},
            {"id": "L2", "elevation": 5.4, "height": 2.7, "kind": "floor", "order": 2}]


def _base_levels(levels, li, family="modern", site=None):
    b = {"walls": [], "openings": [], "site": site or {}, **({"level_inference": li} if li else {})}
    return [f["level_id"] for f in FA.scheme_faces(b, {"family": family}, levels)
            if f.get("material") == FA.scheme_of({"family": family})["base"] and not f.get("upper")]


def test_a_drawn_basement_street_storey_gets_the_base_cladding_the_storey_above_it_does_not():
    got = _base_levels(_levels(), STREET_L1)
    assert got == ["L-3", "L-2", "L-1"]                         # the street storey and everything under it
    assert "L0" not in got and "L1" not in got                  # the storeys above take the scheme's upper claddings as before


def test_a_plain_house_with_the_ground_floor_at_street_level_gets_the_base_on_the_ground_floor():
    levels = [{"id": "L0", "elevation": 0.0, "height": 3.0, "kind": "floor", "order": 0},
              {"id": "L1", "elevation": 3.0, "height": 3.0, "kind": "floor", "order": 1}]
    assert _base_levels(levels, None) == ["L0"]
    faces = FA.scheme_faces({"walls": [], "openings": [], "site": {}}, {"family": "modern"}, levels)
    base = [f for f in faces if f["level_id"] == "L0"][0]
    assert "street storey and the storeys below take the base cladding" in base["reason"]       # the log says why


def test_the_helper_is_the_rule_and_leaves_roofs_and_the_storeys_above_alone():
    lv = _levels() + [{"id": "LR", "elevation": -3.0, "kind": "roof"}]
    got = {x["id"]: LR.is_base_storey(x, lv, STREET_L1) for x in lv}
    assert got == {"L-3": True, "L-2": True, "L-1": True, "L0": False, "L1": False, "L2": False, "LR": False}
    assert LR.is_base_storey({"id": "x"}, lv, STREET_L1) is False and LR.is_base_storey(lv[0], [], None) is False
    # no street decision: the title's ground (order 0) is the street storey, the drawn basement under it takes the base too
    assert [x["id"] for x in lv if LR.is_base_storey(x, lv, None)] == ["L-3", "L-2", "L-1", "L0"]


def test_the_drawn_basement_is_still_no_storey_above_the_ground_for_the_upper_storey_rule():
    assert [x["id"] for x in FA.storeys(_levels())] == ["L0", "L1", "L2"]     # L-1 (relabelled floor, drawn basement) stays out, as before
