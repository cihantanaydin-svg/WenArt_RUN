"""Round R8 (12 Dec 2026): the finding_verdict fit rules the round-5 readers lacked, the reach that follows the thing's size, the
door completion on a plan that draws its entrance doors only, RC2 on a storey turned half a circle.

Cause 1: the fit rules (``reading_agent.fit``): nothing drawn (no doors, no windows), mirror twins, no entrance.
Cause 2: reach that depends on the size of the thing, and the title area of the plan.
Cause 3: ``complete.doors`` completes from the twin flat's interior doors on a level that draws its entrance doors.
Cause 4: RC2 (``reading_check`` stacking) compares the cores of stacked storeys under the pinned transform's inverse.
"""
from __future__ import annotations

import copy

import test_roundR5_reading_agent_20261210 as R5


# ================================================================================================================ cause 3
def _entrance_only_building(common_door: bool = False) -> dict:
    """The R5 two-storey block; L1 draws no interior door but an entrance door on its outer wall (one room touches it, the wall is exterior);
    with ``common_door`` a stair hall beside the living room whose door to the living room is the flat's way in from the common space."""
    b = R5._door_building()
    for w in b["walls"]:
        if w["level_id"] == "L1" and w["id"] in ("w_L1_a", "w_L1_b", "w_L1_c", "w_L1_d"):
            w["exterior"] = True
    b["openings"].append({"id": "d_L1_front", "type": "door", "level_id": "L1", "wall_id": "w_L1_b", "center": [20.0, 1.5], "width": 1.0,
                          "height": 2.1, "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:7"}]})
    if common_door:
        hall = [[28.0, 0.0], [32.0, 0.0], [32.0, 4.0], [28.0, 4.0]]
        b["rooms"].append({"id": "r_L1_hall", "level_id": "L1", "label": "Stair", "room_type": "stair", "polygon": hall})
        b["openings"].append({"id": "d_L1_hall", "type": "door", "level_id": "L1", "wall_id": "w_L1_d", "center": [28.0, 2.0], "width": 1.0,
                              "height": 2.1, "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:8"}]})
    return b


def test_r8_cause3_a_level_that_draws_its_entrance_doors_only_gets_the_interior_doors_of_the_twin_flat():
    from wenart.blender.complete import doors as DO, params

    b = _entrance_only_building()
    assert DO.level_draws_doors(b, "L1") == 1, "the entrance door is a drawn door"
    assert DO.level_draws_interior_doors(b, "L1") == 0
    assert [x["level"] for x in DO.no_door_levels(b, params())] == ["L1"]
    made = DO.complete(b, params())
    assert made and all(c["kind"] == "door_from_twin" and c["label"] == "inferred" for c in made)
    new = [o for o in b["openings"] if o["level_id"] == "L1" and o.get("completed_by") == DO.RULE]
    assert len(new) == 3 and all(o["inferred"] and o["evidence"][0]["twin_door"] for o in new), "the twin door is the evidence"
    assert not any(o["wall_id"] in ("w_L1_a", "w_L1_b", "w_L1_c", "w_L1_d") for o in new), "never a door through an outer wall"
    access = R5._entered(b, "L1")
    assert all(access[f"r_L1_{k}"] for k in ("living", "bedroom", "kitchen", "bathroom"))
    assert DO.complete(b, params()) == [], "run again: nothing new"


def test_r8_cause3_a_door_from_the_common_space_is_an_entrance_a_drawn_interior_door_is_not():
    from wenart.blender.complete import doors as DO, params

    b = _entrance_only_building(common_door=True)
    assert DO.level_draws_doors(b, "L1") == 2 and DO.level_draws_interior_doors(b, "L1") == 0
    assert "r_L1_hall" in DO.common_rooms(b, "L1", params())
    assert [x["level"] for x in DO.no_door_levels(b, params())] == ["L1"]
    # the wrong case: the drawn door between the living room and the bedroom is a flat's own door: the drawing says where the doors are
    b2 = _entrance_only_building()
    b2["openings"].append({"id": "d_L1_dv", "type": "door", "level_id": "L1", "wall_id": "w_L1_v", "center": [24.0, 2.0], "width": 0.9,
                           "height": 2.1, "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:9"}]})
    assert DO.level_draws_interior_doors(b2, "L1") == 1 and DO.no_door_levels(b2, params()) == []
    n = len(b2["openings"])
    assert DO.complete(b2, params()) == [] and len(b2["openings"]) == n


def test_r8_cause3_a_source_level_gives_only_its_interior_doors_and_the_reader_is_refused_on_a_plan_that_draws_them():
    from wenart.blender.complete import doors as DO, params
    import test_roundR3_reading_agent_20261209 as R3  # noqa: F401  (the verify context helpers live there)

    b = _entrance_only_building()
    srcs = DO.twin_sources(b, params())
    assert {s["level"] for s in srcs} == {"L0"}, "L1 draws entrance doors only: it is no source of interior doors"
    assert not any(o["id"] == "d_L1_front" for s in srcs for o in s["doors"])


def test_r8_cause3_the_reader_is_accepted_on_a_plan_that_draws_its_entrance_doors_only_and_refused_when_an_interior_door_is_drawn():
    from types import SimpleNamespace

    from wenart.reading_agent import verify as VF

    rec = {"id": "px", "kind": "completion", "points_at": ["r_L1_living"], "answer": {"completion": "door_from_twin"}}
    t = SimpleNamespace(kind="room", id="r_L1_living")
    cx = SimpleNamespace(src=SimpleNamespace(building=_entrance_only_building()))
    verdict, msg, checks, effect, changes = VF.v_door_from_twin(cx, rec, t, [], {"op": "completion", "completion": "door_from_twin"})
    assert verdict == VF.INFERRED and changes and effect["openings"] and effect["twin"] == "r_L0_living", msg
    b2 = _entrance_only_building()
    b2["openings"].append({"id": "d_L1_dv", "type": "door", "level_id": "L1", "wall_id": "w_L1_v", "center": [24.0, 2.0], "width": 0.9, "height": 2.1,
                           "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:9"}]})
    no, msg2, *_ = VF.v_door_from_twin(SimpleNamespace(src=SimpleNamespace(building=b2)), dict(rec, points_at=["r_L1_kitchen"]),
                                       SimpleNamespace(kind="room", id="r_L1_kitchen"), [], {})
    assert no == VF.REJECTED and "interior door" in msg2
