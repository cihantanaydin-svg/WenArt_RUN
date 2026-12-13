"""Structure round S7, review pass 1 (13 Dec 2026): a roof only (a canopy, the roof surface of a space labelled as not
walkable) is no landing, no surface a path arrives at, no stand for plants, no apron or well platform, no hedge side
(generated buildings; no project word)."""
import copy

import pytest

from wenart.blender import facade as FA
from wenart.blender import site as S
from wenart.levels import model as M
from tests.test_outdoor_spaces_20261026 import _area, _box_building


def _rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _canopy_site():
    b = _box_building()
    b["site"]["areas"] = [_area("Entrance canopy", (8.0, -1.0))]
    n = M.infer_levels(b)
    return n, next(s for s in n["site"]["outdoor_spaces"] if s["kind"] == "canopy"), S.platforms(n["site"])


def _centre(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def test_a_roof_only_space_and_its_platform_are_no_landing():
    n, c, pfs = _canopy_site()
    pf = next(p for p in pfs if p["id"] == c["id"])
    assert c["roof_only"] and pf["roof_only"]
    probe = _centre(c["polygon"])
    assert S.landing_at(n, "L0", probe, c["z"], pfs) is None          # neither the record nor its platform
    # the same records without the mark land (the test would pass for any other reason otherwise)
    ground = copy.deepcopy(n)
    for s in ground["site"]["outdoor_spaces"]:
        s.pop("roof_only", None)
    assert S.landing_at(ground, "L0", probe, c["z"], [])["id"] == c["id"]
    assert S.landing_at(n, "L0", probe, c["z"], [dict(pf, roof_only=False)])["id"] == c["id"]


def _guard_building(roof_only):
    return {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "order": 0},
                       {"id": "L1", "elevation": 3.0, "ceiling_height": 2.7, "order": 1}],
            "rooms": [{"id": "r_L1_oda", "level_id": "L1", "room_type": "bedroom", "polygon": _rect(0, 0, 4, 4)}],
            "site": {"outdoor_spaces": [{"id": "os_roof", "kind": "terrace", "level_id": "L1", "z": 3.0,
                                         "roof_only": roof_only, "polygon": _rect(4.1, 0, 6, 4)}]}}


def test_a_door_at_the_height_of_a_roof_surface_gets_a_guard_not_a_landing():
    b = _guard_building(True)
    rec = {"opening": {"id": "d1", "type": "door", "width": 0.9}, "level": b["levels"][1], "centre": (4.05, 2.0),
           "outward": (1.0, 0.0), "bottom": 3.0, "top": 5.1, "half_t": 0.1}
    need = FA.guard_need(b, rec, lambda x, y: -0.5)
    assert need["landing"] is None and need["need"], need
    assert not FA.guard_need(_guard_building(False), rec, lambda x, y: -0.5)["need"]     # a floor: a landing, no guard


def test_a_roof_only_is_no_surface_for_paths_plants_wells_or_hedges():
    n, c, pfs = _canopy_site()
    assert S.ground_platforms(pfs) == [p for p in pfs if not p.get("roof_only")]
    # a path leaving the facade 2 m east of the door along it, 0.8 m out: it passes under the canopy (a roof 2 m up)
    stops = [{"kind": "surface", "id": pf["id"], "polygon": pf["polygon"]} for pf in S.ground_platforms(pfs)
             if not pf.get("elevated") and len(pf.get("polygon") or []) >= 3]
    end, hit = S.path_stop((11.0, -0.8), (-1.0, 0.0), 0.0, 10.0, 0.6, stops)
    assert hit is None and end == pytest.approx(10.0)
    # plants and hedges
    terrain = {"kind": "flat", "z": 0.0}
    assert "stand" not in S.stand_terrain(terrain, pfs)
    c_ = _centre(c["polygon"])
    well = {"id": "w1", "polygon": [[c_[0] - .3, c_[1] - .3], [c_[0] + .3, c_[1] - .3], [c_[0] + .3, c_[1] + .3]],
            "sill_z": 0.5, "source": "assumed"}
    kept, dropped = S.wells_on_platforms([well], pfs)
    assert dropped == [] and kept[0].get("platform_id") is None
    hedge = {"id": "h1", "polyline": [[c_[0] - 0.5, c_[1]], [c_[0] + 0.5, c_[1]]], "width_m": 0.6}
    out, assumed = S.fit_hedges([hedge], pfs, [])
    assert assumed == [] and out[0]["polyline"] == hedge["polyline"]
