"""Round F1 (8 Dec 2026): complete, don't refuse (phase 1 of docs/roadmap_structure.md). Items 1-4 and 6: a slab under every room,
balcony and terrace (``wenart.blender.complete.slabs``); the contracts, the switch, the pre-flight's count."""
from __future__ import annotations

import copy

import pytest
import yaml

from wenart import preflight as PF
from wenart.blender import complete as CO
from wenart.blender import shell
from wenart.blender.complete import slabs as CS
from wenart.schema import contracts as K


def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def ev():
    return [{"file": "t.dxf", "method": "vector", "confidence": 1.0}]


def room(rid, lid, poly, rtype="living", label=None):
    return {"id": rid, "level_id": lid, "label": label or rtype, "room_type": rtype, "polygon": poly,
            "area_computed": 1.0, "has_documented_furniture": False, "status": "verified", "evidence": ev()}


def wall(wid, lid, a, b):
    return {"id": wid, "level_id": lid, "start": list(a), "end": list(b), "thickness": 0.2, "status": "verified",
            "evidence": ev()}


def slab(lid, below, outline, z, openings=None):
    return {"id": f"sl_{lid}", "below_level_id": below, "above_level_id": lid, "z_top": z, "thickness": 0.2,
            "thickness_source": "assumed_default", "outline": outline, "openings": openings or [], "variants": [],
            "status": "assumed", "evidence": ev()}


def house():
    """Two storeys, 10 x 6 m; the upper slab is drawn 10 x 6, its balcony (3 x 2 m) stands outside it."""
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}, {"id": "L1", "elevation": 3.0, "ceiling_height": 2.7}],
         "rooms": [room("r0", "L0", rect(0, 0, 10, 6)), room("r1", "L1", rect(0, 0, 10, 6)),
                   room("bal", "L1", rect(2, -2, 5, 0), "balcony", "Balkon")],
         "walls": [wall(f"w{lid}{i}", lid, a, c) for lid in ("L0", "L1") for i, (a, c) in enumerate(
             [((0, 0), (10, 0)), ((10, 0), (10, 6)), ((10, 6), (0, 6)), ((0, 6), (0, 0))])],
         "openings": [], "furniture": [],
         "slabs": [slab("L0", None, rect(-0.1, -0.1, 10.1, 6.1), 0.0), slab("L1", "L0", rect(-0.1, -0.1, 10.1, 6.1), 3.0)]}
    return b


def test_balcony_off_the_slab_gets_one_and_the_record_says_why():
    b = house()
    before = copy.deepcopy(b["slabs"][1]["outline"])
    assert [g["room_id"] for g in CS.slab_gaps(b)] == ["bal"]
    out = {"warnings": [], "assumed": []}
    made = CO.run(b, out, "slabs")
    assert len(made) == 1 and made[0]["rule"] == "f1_slab_cover" and made[0]["label"] == "inferred"
    assert made[0]["level_id"] == "L1" and "bal" in made[0]["reason"]
    assert CS.slab_gaps(b) == []
    s1 = next(s for s in b["slabs"] if s["above_level_id"] == "L1")
    assert s1["outline_before"] == before                      # the drawn outline stays in the record
    assert s1["inferred"] is True and s1["completed"][0]["rooms"] == ["bal"]
    assert any(e["method"] == "inferred" and e["rule"] == "f1_slab_cover" for e in s1["evidence"])
    assert any("completion f1_slab_cover" in w for w in out["warnings"])
    assert out["assumed"][0]["kind"] == "completion" and out["completions"] == b["completions"]
    assert K.check_completions(b) == []
    assert not [s for s in b["slabs"] if s["above_level_id"] == "L0" and s.get("completed")]   # a covered level is untouched


def test_the_drawn_outline_is_never_cut():
    from shapely.geometry import Polygon

    b = house()
    old = Polygon(b["slabs"][1]["outline"])
    CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    new = Polygon(next(s for s in b["slabs"] if s["above_level_id"] == "L1")["outline"])
    assert new.buffer(1e-6).contains(old)


def test_a_second_run_makes_nothing():
    b = house()
    CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    n = len(b["completions"])
    assert CO.run(b, {"warnings": [], "assumed": []}, "slabs") == []
    assert len(b["completions"]) == n


def test_a_void_a_light_well_and_a_shaft_get_no_slab():
    b = house()
    b["rooms"] += [room("well", "L1", rect(12, 0, 14, 2), "light_well", "Aydinlik"),
                   room("v", "L1", rect(12, 3, 14, 5), "unknown", "Salon bosluk"),
                   room("sh", "L1", rect(15, 0, 16, 1), "shaft", "Asansor")]
    assert [g["room_id"] for g in CS.slab_gaps(b)] == ["bal"]
    CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    s1 = next(s for s in b["slabs"] if s["above_level_id"] == "L1")
    assert s1["completed"][0]["rooms"] == ["bal"]


def test_a_stair_well_in_the_slab_stays_open():
    b = house()
    hole = {"id": "sv_L1_001", "kind": "stair_void", "furniture_id": "f", "polygon": rect(4, 2, 6, 4), "source": "derived"}
    b["slabs"][1]["openings"] = [hole]
    b["rooms"].append(room("stairroom", "L1", rect(3.5, 1.5, 6.5, 4.5), "stair"))
    assert [g["room_id"] for g in CS.slab_gaps(b)] == ["bal"]
    CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    s1 = next(s for s in b["slabs"] if s["above_level_id"] == "L1")
    assert s1["openings"] == [hole]


def test_a_level_without_a_slab_entry_gets_one_that_covers_its_rooms():
    b = house()
    b["slabs"] = [b["slabs"][0]]                              # none under L1
    b["rooms"][2]["polygon"] = rect(2, -2, 5, 0)
    made = CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    s1 = next(s for s in b["slabs"] if s["above_level_id"] == "L1")
    assert made and s1["inferred"] and s1["below_level_id"] == "L0" and s1["z_top"] == 3.0
    assert CS.slab_gaps(b) == []
    assert K.check_completions(b) == []


def test_a_terrace_apart_from_the_storey_is_a_piece_of_its_own_in_the_slab_plan():
    b = house()
    b["rooms"].append(room("far", "L1", rect(20, 0, 24, 3), "terrace", "Teras"))
    CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    s1 = next(s for s in b["slabs"] if s["above_level_id"] == "L1")
    assert len(s1["extra_outlines"]) == 1 and K.check_completions(b) == []
    plan = shell.slab_plan(b, b["levels"])
    ids = [r["id"] for r in plan["slabs"]]
    assert "sl_L1" in ids and "sl_L1_x1" in ids
    extra = next(r for r in plan["slabs"] if r["id"] == "sl_L1_x1")
    assert extra["extra_of"] == "sl_L1" and extra["voids"] == [] and extra["z_top"] == 3.0
    assert plan["by_level"]["L1"]["under"]["id"] == "sl_L1"        # the level's own slab stays the one the others read
    verts, faces = shell.slab_solid(extra)
    assert verts and faces


def test_rooms_the_walls_leave_out_close_over_the_walls_between_them_into_one_piece():
    b = house()
    b["slabs"][1]["outline"] = rect(40, 40, 41, 41)           # the drawn slab belongs to nothing here
    b["rooms"] = [r for r in b["rooms"] if r["id"] != "bal"] + [room("a", "L1", rect(0, 0, 4.9, 6)), room("c", "L1", rect(5.1, 0, 10, 6))]
    CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    s1 = next(s for s in b["slabs"] if s["above_level_id"] == "L1")
    assert len(s1["extra_outlines"]) == 1                     # the old outline and one piece for the two rooms
    assert CS.slab_gaps(b) == []


def test_the_switch_turns_the_rule_off(monkeypatch):
    b = house()
    monkeypatch.setenv("WENART_RULES_OFF", "f1_slab_cover")
    assert CO.run(b, {"warnings": [], "assumed": []}, "slabs") == []
    assert [g["room_id"] for g in CS.slab_gaps(b)] == ["bal"]
    b2 = house()
    monkeypatch.delenv("WENART_RULES_OFF")
    b2["project"] = {"brief": {"rules_off": ["F1-SLAB"]}}
    assert CO.run(b2, {"warnings": [], "assumed": []}, "slabs") == []


def test_the_rule_is_on_by_default_and_registered():
    from wenart.ingest import rule_guards as RG

    assert "f1_slab_cover" in RG.RULES and "f1_slab_cover" not in RG.STAGED
    assert RG.active("f1_slab_cover", {})


def test_a_sliver_of_a_room_over_the_edge_gets_no_slab():
    b = house()
    b["rooms"].append(room("sliver", "L1", rect(10.1, 0, 10.3, 1), "bedroom"))     # 0.2 m2, under the piece minimum
    CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    s1 = next(s for s in b["slabs"] if s["above_level_id"] == "L1")
    assert s1["completed"][0]["rooms"] == ["bal"]


def test_builtin_thresholds_equal_the_defaults_yaml_block():
    data = yaml.safe_load(CO.__file__.replace("wenart/blender/complete/__init__.py", "wenart/defaults.yaml")
                          and open(CO.__file__.replace("blender/complete/__init__.py", "defaults.yaml"), encoding="utf-8").read())
    assert data["complete"] == CO.BUILTIN


def test_the_contract_names_a_completion_that_is_not_labelled():
    rec = {"id": "cp_x_001", "rule": "f1_slab_cover", "kind": "slab_piece", "level_id": "L1", "items": ["sl_L1"],
           "label": "drawn", "inferred": False, "reason": "", "evidence": []}
    problems = K.check_completion(rec)
    assert any("labelled inferred" in p for p in problems) and any("reason" in p for p in problems)
    assert any("evidence is missing" in p for p in problems)
    assert K.check_completions({"completions": "x"}) == ["completions: is str, not a list"]
    bad = {"slabs": [{"id": "s", "extra_outlines": [[[0, 0], [1, 1]]], "completed": [{"x": 1}]}]}
    assert len(K.check_completions(bad)) == 2


def test_the_preflight_counts_missing_slabs_and_the_gate_fails_when_they_rise():
    rep = {"project": "p", "verdict": "ready", "stage_reached": "structural", "seconds": 1.0,
           "counts": {"levels": 2, "topdowns": 2, "walls": 8, "critical": 0, "major": 0, "stairs_open": 0,
                      "slabs_missing": 0}}
    text = PF.summary_text([rep])
    assert "stairs open" in text and "slabs missing" in text
    new = PF.parse_summary(text)
    worse = dict(new["p"], **{"slabs missing": "2"})
    failures, _ = PF.gate(new, {"p": worse})
    assert failures == ["p: slabs missing 0 -> 2"]
    # an older stored summary without the columns never fails on them
    old = {"p": {k: v for k, v in new["p"].items() if k not in ("stairs open", "slabs missing")}}
    assert PF.gate(old, {"p": worse})[0] == []
    v, why = PF.verdict_of([], {"slabs_missing": 3})
    assert v == PF.VERDICT_FIX and any("no slab" in r for r in why)


def test_completeness_counts_the_gaps_of_a_whole_building_only():
    from wenart.preflight import stages as PS

    b = house()
    gaps, made = PS.completeness(b)
    assert len(gaps) == 1 and made == 0
    CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    gaps, made = PS.completeness(b)
    assert gaps == [] and made == 1
    single = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}], "rooms": [room("r", "L0", rect(0, 0, 3, 3))],
              "walls": [], "openings": []}
    assert PS.completeness(single)[0] == []                    # not a whole building: no slab plan, no gap


# ---------------------------------------------------------------------------------------------------- item 2: stairs
def stair_house():
    """The stair test house (tests/test_stair_access_20261027.py) with its hall cut off: no door from the hall (west) to
    the two bedrooms (east, joined by a door), so the stair arrives in a pocket."""
    from tests.test_stair_access_20261027 import _house, _room, _stair_data, _wall

    b = _house(_stair_data(assumed=False), upper_stair=True)
    b["openings"] = [o for o in b["openings"] if o["id"] != "d_hb"]
    b["rooms"] = [r for r in b["rooms"] if r["id"] != "b1"] + [_room("b1", "L1", 2.7, 0.0, 6.0, 2.5, "bedroom"),
                                                                 _room("b2", "L1", 2.7, 2.7, 6.0, 5.0, "bedroom")]
    b["walls"].append(_wall("w_L1_b", "L1", (2.6, 2.6), (6.0, 2.6)))
    b["openings"].append({"id": "d_bb", "type": "door", "level_id": "L1", "wall_id": "w_L1_b", "center": [4.5, 2.6],
                          "width": 0.9})
    return b


def test_a_stair_that_arrives_in_a_pocket_gets_a_passage_to_the_main_floor():
    from wenart.blender import stair_access as SA

    b = stair_house()
    walls = copy.deepcopy(b["walls"])
    drawn = [o["id"] for o in b["openings"]]
    res = SA.fix_arrivals(b)
    row = next(r for r in res["stairs"] if r["stair"] == "st0")
    assert row["status"] == "fixed" and res["open"] == 0 and "f1_stair_arrival" in row["reason"]
    new = [o for o in b["openings"] if o["id"] not in drawn]
    assert len(new) == 1 and new[0]["inferred"] is True and new[0]["type"] == "opening"
    assert new[0]["inference"]["rule"] == "f1_stair_arrival" and new[0]["evidence"][0]["method"] == "inferred"
    assert new[0]["wall_id"] == "w_L1_mid" and abs(new[0]["width"] - 0.9) < 1e-9
    assert b["walls"] == walls                                         # no drawn wall is moved or deleted
    assert [c["kind"] for c in b["completions"]] == ["stair_passage"] and K.check_completions(b) == []
    assert K.check_stair_access(res) == []
    again = SA.fix_arrivals(b)                                         # a second run: the stair is ok now
    assert again["open"] == 0 and next(r for r in again["stairs"] if r["stair"] == "st0")["status"] == "ok"


def test_the_stair_passage_switch_turns_the_rule_off(monkeypatch):
    from wenart.blender import stair_access as SA

    monkeypatch.setenv("WENART_RULES_OFF", "f1_stair_arrival")
    b = stair_house()
    res = SA.fix_arrivals(b)
    assert res["open"] == 1 and not b.get("completions") and len(b["openings"]) == 2


def test_no_wall_within_reach_leaves_the_stair_open_unless_its_floor_is_its_own():
    from wenart.blender import stair_access as SA
    from wenart.blender.complete import stairs as ST

    b = stair_house()
    piece = next(f for f in b["furniture"] if f["id"] == "st0")
    level = b["levels"][0]
    items = SA.planned(b, level)
    p = CO.params()
    p["stair_door_search_m"] = 0.1
    done = ST.complete_ends(copy.deepcopy(b), piece, level, items, "test", p)
    assert done["ok"] is False and done["records"] == []
    p["stair_floor_min_m2"] = 2.0                                      # the hall's floor is then a floor of its own
    b2 = copy.deepcopy(b)
    done = ST.complete_ends(b2, piece, level, SA.planned(b2, level), "test", p)
    assert done["ok"] is True and [r["kind"] for r in done["records"]] == ["stair_own_floor"]
    assert len(b2["openings"]) == len(b["openings"])                   # nothing is cut


def test_an_end_on_no_floor_gets_a_landing_room_of_type_stair():
    from wenart.blender import stair_access as SA

    b = stair_house()
    b["rooms"] = [r for r in b["rooms"] if r["id"] != "h1"]            # L1 draws nothing where the stair arrives
    res = SA.fix_arrivals(b)
    kinds = [c["kind"] for c in b.get("completions") or []]
    assert "stair_landing" in kinds
    land = next(r for r in b["rooms"] if r["id"].startswith("r_L1_stair_landing"))
    assert land["room_type"] == "stair" and land["inferred"] is True and land["evidence"][0]["method"] == "inferred"
    assert not any(r["status"] == "open" for r in res["stairs"] if r["stair"] == "st0")


def test_an_arrival_on_the_foot_of_the_next_stair_is_a_continuation(monkeypatch):
    from shapely.geometry import box
    from wenart.blender import stair_access as SA
    from wenart.blender.complete import stairs as ST

    b = stair_house()
    rec = {"ends": {"arrival": box(0.1, 3.0, 1.1, 4.0)}}
    up = [{"piece": {"id": "st9"}, "plan": {"flights": [1]}}]
    monkeypatch.setattr(SA, "planned", lambda building, level: up)
    monkeypatch.setattr(SA, "stair_area", lambda plan: box(0.1, 3.2, 1.1, 5.0))
    assert ST.continues(SA, b, b["levels"][0], rec, CO.params()) == "st9"
    monkeypatch.setattr(SA, "stair_area", lambda plan: box(3.0, 3.2, 4.0, 5.0))
    assert ST.continues(SA, b, b["levels"][0], rec, CO.params()) is None


def test_the_stair_switch_is_registered_and_on():
    from wenart.ingest import rule_guards as RG

    assert "f1_stair_arrival" in RG.RULES and "f1_stair_arrival" not in RG.STAGED
    assert RG.active("f1_stair_arrival", {})


# ---------------------------------------------------------------------------------------------------- item 3: the roof
def test_a_building_with_no_roof_read_gets_the_regions_roof_over_its_top_storey():
    """Round S8 (14 Dec 2026): never a silent flat lid; the region's convention (a hipped tile roof), labelled inferred."""
    from wenart.blender import roof as R

    b = house()
    b["roof"] = None
    out = {"warnings": [], "assumed": []}
    made = CO.run(b, out, "roof")
    assert [m["kind"] for m in made] == ["roof_default"] and made[0]["level_id"] == "L1"
    assert b["roof"]["type"] == "hip" and b["roof"]["over_level_id"] == "L1" and b["roof"]["inferred"] is True
    assert b["roof"]["evidence"][0]["method"] == "inferred" and b["roof"]["inference"]["rule"] == "f1_roof_cover"
    assert any("f1_roof_cover" in w for w in out["warnings"]) and K.check_completions(b) == []
    assert R.roof_model(b["roof"], b)["over_level_id"] == "L1"       # the roof model builds it
    assert CO.run(b, {"warnings": [], "assumed": []}, "roof") == []   # a second run makes nothing


def test_the_brief_flat_or_a_parapet_or_a_terrace_top_plan_keeps_the_flat_roof():
    b = house()
    b["roof"] = None
    b["project"] = {"brief": {"values": {"roof_default": "flat"}}}
    made = CO.run(b, {"warnings": [], "assumed": []}, "roof")
    assert [m["kind"] for m in made] == ["roof_flat"] and b["roof"]["type"] == "flat" and b["roof"]["inferred"] is True
    b = house()
    b["roof"] = None
    for w in b["walls"]:
        w["parapet"] = w["level_id"] == "L1"
    made = CO.run(b, {"warnings": [], "assumed": []}, "roof")
    assert [m["kind"] for m in made] == ["roof_flat"] and "parapet" in made[0]["reason"]
    b = house()
    b["roof"] = None
    next(lv for lv in b["levels"] if lv["id"] == "L1")["roof_terrace"] = True
    assert [m["kind"] for m in CO.run(b, {"warnings": [], "assumed": []}, "roof")] == ["roof_flat"]
    b = house()
    b["roof"] = None
    b["project"] = {"brief": {"values": {"roof_default": "pitched"}}}
    next(lv for lv in b["levels"] if lv["id"] == "L1")["roof_terrace"] = True
    assert CO.run(b, {"warnings": [], "assumed": []}, "roof")[0]["kind"] == "roof_default"


def test_a_stored_roof_outline_that_leaves_top_rooms_out_grows_and_keeps_the_planes():
    b = house()
    planes = [{"id": "p1", "points": [[0, 0, 3], [8, 0, 3], [8, 6, 4], [0, 6, 4]]}]
    b["roof"] = {"type": "shed", "over_level_id": "L1", "outline": rect(0, 0, 8, 6), "planes": copy.deepcopy(planes)}
    made = CO.run(b, {"warnings": [], "assumed": []}, "roof")
    assert [m["kind"] for m in made] == ["roof_outline"] and "r1" in made[0]["items"]
    xs = [q[0] for q in b["roof"]["outline"]]
    assert max(xs) == 10 and b["roof"]["outline_before"] == rect(0, 0, 8, 6) and b["roof"]["planes"] == planes
    assert CO.run(b, {"warnings": [], "assumed": []}, "roof") == []


def test_a_roof_that_covers_its_rooms_and_a_balcony_or_shaft_off_it_change_nothing():
    b = house()
    b["roof"] = {"type": "flat", "over_level_id": "L1", "outline": rect(-0.2, -0.2, 10.2, 6.2), "planes": []}
    assert CO.run(b, {"warnings": [], "assumed": []}, "roof") == []      # the balcony is open air: no roof
    b["rooms"].append(room("sh", "L1", rect(11, 0, 12, 1), "shaft"))
    assert CO.run(b, {"warnings": [], "assumed": []}, "roof") == []


def test_the_roof_switch_turns_the_rule_off_and_is_registered(monkeypatch):
    from wenart.ingest import rule_guards as RG

    assert "f1_roof_cover" in RG.RULES and "f1_roof_cover" not in RG.STAGED and RG.active("f1_roof_cover", {})
    monkeypatch.setenv("WENART_RULES_OFF", "f1_roof_cover")
    b = house()
    b["roof"] = None
    assert CO.run(b, {"warnings": [], "assumed": []}, "roof") == [] and b["roof"] is None


# ---------------------------------------------------------------------------------------------------- item 4: the hull
def hull_house(gap=1.0):
    """One storey 10 x 6 m: its south outer wall has a gap of ``gap`` m in the middle (two walls with free ends)."""
    def w(wid, a, b):
        d = wall(wid, "L0", a, b)
        d["exterior"] = True
        d["height"] = 2.7
        return d
    x0, x1 = 5 - gap / 2, 5 + gap / 2
    return {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}],
            "rooms": [room("r0", "L0", rect(0.1, 0.1, 9.9, 5.9))],
            "walls": [w("s1", (0, 0), (x0, 0)), w("s2", (x1, 0), (10, 0)), w("e", (10, 0), (10, 6)),
                      w("n", (10, 6), (0, 6)), w("wst", (0, 6), (0, 0))],
            "openings": [], "furniture": [], "slabs": []}


def test_an_unexplained_gap_in_the_outer_hull_is_closed_with_an_inferred_wall():
    from wenart.blender.complete import hulls as HU

    b = hull_house()
    drawn = copy.deepcopy(b["walls"])
    assert [(g["wall_a"], g["wall_b"]) for g in HU.gaps(b)] == [("s1", "s2")]
    made = CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    new = [x for x in b["walls"] if x.get("inferred")]
    assert len(new) == 1 and b["walls"][:5] == drawn                 # the drawn walls are kept as they are
    assert new[0]["exterior"] is True and new[0]["thickness"] == 0.2 and new[0]["height"] == 2.7
    assert sorted(new[0]["start"] + new[0]["end"]) == [0.0, 0.0, 4.5, 5.5] or abs(new[0]["end"][0] - new[0]["start"][0]) == 1.0
    assert new[0]["evidence"][0]["method"] == "inferred" and new[0]["inference"]["rule"] == "f1_hull_closed"
    assert [m["kind"] for m in made if m["rule"] == "f1_hull_closed"] == ["hull_wall"] and K.check_completions(b) == []
    assert HU.gaps(b) == []                                           # a second run finds nothing to close


def test_a_gap_with_a_door_a_balcony_or_too_long_is_not_closed():
    from wenart.blender.complete import hulls as HU

    b = hull_house()
    b["openings"] = [{"id": "d1", "type": "door", "level_id": "L0", "wall_id": "s1", "center": [5.0, 0.0], "width": 0.9}]
    assert HU.gaps(b) == []                                           # a door symbol in the gap explains it
    b = hull_house()
    b["rooms"].append(room("bal", "L0", rect(4, -2, 6, 0), "balcony"))
    assert HU.gaps(b) == []                                           # an open-air room beside it explains it
    assert HU.gaps(hull_house(gap=3.5)) == []                         # a long open side is drawn open


def test_a_gap_whose_line_cuts_a_room_is_not_closed():
    from wenart.blender.complete import hulls as HU

    b = hull_house()
    b["rooms"] = [room("r0", "L0", rect(0.1, 0.1, 9.9, 5.9)), room("r1", "L0", rect(4.0, -0.5, 6.0, 0.5))]
    assert HU.gaps(b) == []


def test_the_hull_switch_turns_the_rule_off_and_is_registered(monkeypatch):
    from wenart.ingest import rule_guards as RG

    assert "f1_hull_closed" in RG.RULES and "f1_hull_closed" not in RG.STAGED and RG.active("f1_hull_closed", {})
    monkeypatch.setenv("WENART_RULES_OFF", "f1_hull_closed")
    b = hull_house()
    CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    assert not [x for x in b["walls"] if x.get("inferred")]


# ---------------------------------------------------------------------------------------------------- item 6: door landings
def door_house(x=7.0, width=0.9, drawn=True):
    b = house()
    evidence = ev()
    if drawn:
        evidence[0]["entity"] = "ARC:1A2B"               # a drawn swing arc: drawn door evidence
    b["openings"] = [{"id": "dd", "type": "door", "level_id": "L1", "wall_id": "wL10", "center": [x, 0.0], "width": width,
                      "status": "verified", "evidence": evidence}]
    return b


def answer_landing(b, door="dd", by="user"):
    from wenart.blender import architect_actions as AA

    return AA.apply_answers(b, {f"E1:{door}": {"option": "door_landing", "by": by}})


def test_the_build_never_lands_a_door_on_its_own_only_e1s_option_does():
    from wenart.reading_check import structure as S

    b = door_house()
    assert [f["element_ids"] for f in S.doors_into_air(b)] == [["dd"]]
    rooms0 = copy.deepcopy(b["rooms"])
    out = {"warnings": [], "assumed": []}
    made = CO.run(b, out, "slabs")
    assert not [m for m in made if m["rule"] == "f1_door_landing"] and b["rooms"] == rooms0     # nothing before E1
    rec = answer_landing(b)[0]
    assert rec["ok"] and rec["option"] == "door_landing" and b["rooms"][:len(rooms0)] == rooms0
    land = next(r for r in b["rooms"] if r["id"] == "r_L1_landing_1")
    assert land["room_type"] == "balcony" and land["inferred"] is True and land["inference"]["door"] == "dd"
    assert land["evidence"][0]["method"] == "inferred" and 1.0 < land["area_computed"] <= 1.8 * 1.2 + 1e-6
    ys = [q[1] for q in land["polygon"]]
    assert max(ys) <= -0.1 + 1e-6 and min(ys) >= -1.3 - 1e-6          # outside the wall, 1.2 m deep from its outer face
    made = CO.run(b, out, "landing_slabs")                              # logged and floored after the answers
    assert [m["kind"] for m in made if m["rule"] == "f1_door_landing"] == ["door_landing"]
    assert any("completion f1_door_landing" in w for w in out["warnings"])
    assert S.doors_into_air(b) == [] and K.check_completions(b) == []
    assert any(g["room_id"] == "r_L1_landing_1" for g in CS.slab_gaps(b)) is False   # the slab completion floored it
    assert CO.run(b, out, "landing_slabs") == []                       # idempotent


def test_a_door_without_drawn_evidence_or_outside_the_door_range_gets_no_landing_not_even_asked():
    from wenart.blender import architect_actions as AA

    for kw in (dict(drawn=False), dict(drawn=False, width=2.15), dict(width=0.45), dict(width=3.5)):
        b = door_house(**kw)
        rec = answer_landing(b)[0]
        assert not rec["ok"], kw
        assert not [r for r in b["rooms"] if r["id"].startswith("r_L1_landing")]
        assert AA.premise_refusal_door_landing(b["openings"][0]) is not None, kw
        # the AI's own pick is refused by its premise before the action
        assert AA.premise_refusal(AA.Plan(b), "E1", "door_landing", "dd", {}, {"by": "ai"}) is not None
    assert AA.premise_refusal_door_landing(door_house()["openings"][0]) is None


def test_a_door_onto_a_balcony_or_with_no_free_ground_gets_no_landing():
    b = door_house(x=3.5)                                              # the drawn balcony (x 2..5) is outside it
    rec = answer_landing(b)[0]
    assert not rec["ok"] and not [r for r in b["rooms"] if r["id"].startswith("r_L1_landing")]


def test_the_landing_switch_turns_the_rule_off_and_is_registered(monkeypatch):
    from wenart.ingest import rule_guards as RG

    assert "f1_door_landing" in RG.RULES and "f1_door_landing" not in RG.STAGED and RG.active("f1_door_landing", {})
    monkeypatch.setenv("WENART_RULES_OFF", "f1_door_landing")
    b = door_house()
    assert not answer_landing(b)[0]["ok"]
    assert not [r for r in b["rooms"] if r["id"].startswith("r_L1_landing")]


# ---- review of 8 Dec 2026: the hull closes only along a wall's line or at an L corner, never on a free diagonal
def ext_wall(wid, a, b, t=0.2):
    d = wall(wid, "L0", a, b)
    d["exterior"] = True
    d["thickness"] = t
    return d


def test_a_free_diagonal_is_never_built():
    from wenart.blender.complete import hulls as HU

    # two ends 1.5 m apart on different lines that are parallel (no crossing ahead of both, none on the other's line)
    b = {"levels": [{"id": "L0", "elevation": 0.0}], "rooms": [], "openings": [], "furniture": [],
         "walls": [ext_wall("a", (0, 0), (4, 0)), ext_wall("b", (5.2, 0.9), (9, 0.9))]}
    rej = []
    assert HU.gaps(b, rejects=rej) == [] and "free diagonal" in rej[0]["reason"]


def test_an_l_corner_closes_by_extending_both_walls_and_a_line_gap_on_the_line_of_a_wall():
    from wenart.blender.complete import hulls as HU

    b = {"levels": [{"id": "L0", "elevation": 0.0}], "openings": [], "furniture": [],
         "rooms": [room("r", "L0", rect(0.3, 0.3, 3.7, 3.7))],
         "walls": [ext_wall("a", (0, 0), (3.0, 0)), ext_wall("b", (4, 1.0), (4, 4)), ext_wall("c", (4, 4), (0, 4)),
                   ext_wall("d", (0, 4), (0, 0))]}
    g = HU.gaps(b)
    assert [(x["kind"], x["wall_a"], x["wall_b"]) for x in g] == [("corner", "a", "b")]
    assert g[0]["points"][1] == pytest.approx([4.0, 0.0])
    made = CO.run(b, {"warnings": [], "assumed": []}, "slabs")
    new = [w for w in b["walls"] if w.get("inferred")]
    assert len(new) == 2 and all(w["inference"]["kind"] == "corner" for w in new)
    assert [m["kind"] for m in made if m["rule"] == "f1_hull_closed"] == ["hull_wall"]


def test_columns_overshoots_backed_facades_recesses_and_rooms_less_gaps_stay_open():
    from wenart.blender.complete import hulls as HU

    def level(walls, rooms=None, **extra):
        b = {"levels": [{"id": "L0", "elevation": 0.0}], "openings": [], "furniture": [],
             "rooms": rooms if rooms is not None else [room("r", "L0", rect(0.2, 0.2, 9.8, 5.8))], "walls": walls}
        b.update(extra)
        return b

    base = [ext_wall("n", (10, 6), (0, 6)), ext_wall("e", (10, 0), (10, 6)), ext_wall("w", (0, 6), (0, 0))]
    gap = [ext_wall("s1", (0, 0), (4.5, 0)), ext_wall("s2", (5.5, 0), (10, 0))]
    assert len(HU.gaps(level(base + gap))) == 1                                # the plain gap on the wall's line closes
    rej = []
    assert HU.gaps(level(base + [ext_wall("s1", (0, 0), (4.5, 0)), ext_wall("s2", (5.5, 0), (5.7, 0))]), rejects=rej) == []
    assert "column or stub" in rej[0]["reason"]                                # a 0.2 m piece is a column: an open edge
    assert HU.gaps(level(base + gap + [ext_wall("f", (4.0, 0.15), (6.0, 0.15))])) == []     # a facade behind it backs it
    over = [ext_wall("s1", (0, 0), (5.3, 0)), ext_wall("x", (5.0, -1.0), (5.0, 1.0)), ext_wall("s2", (5.9, 0), (10, 0))]
    assert HU.gaps(level(base + over)) == []                                   # the tip past the crossing wall
    recess = gap + [ext_wall("r1", (4.6, 0.12), (4.6, 2.0)), ext_wall("r2", (5.4, 0.12), (5.4, 2.0))]
    assert all(g["length"] < 0.5 for g in HU.gaps(level(base + recess)))      # a drawn niche stays open (only stub joins)
    assert max(g["length"] for g in HU.gaps(level(base + gap))) == 1.0         # ... the same gap with no niche closes
    assert HU.gaps(level(base + gap, rooms=[])) == []                          # no room behind the line
    g = level(base + gap, symbols=[{"id": "sy", "kind": "door_arc", "level_id": "L0", "footprint": {"center": [5.0, 0.2]}}])
    assert HU.gaps(g) == []                                                    # the drawing's own door symbol explains it
    for rt, label in (("garage", "Garage"), ("living", "Carport"), ("living", "Otopark"), ("porch", "x")):
        b = level(base + gap, rooms=[room("r", "L0", rect(0.2, 0.2, 9.8, 5.8)), room("c", "L0", rect(4.2, -2, 5.8, 0), rt, label)])
        assert HU.gaps(b) == [], (rt, label)                                   # carport, garage, parking, porch are open air


def test_e1_offers_the_landing_for_a_drawn_door_beside_the_french_window_and_keeps_its_default():
    """Review of 8 Dec 2026: on the old real06 (26 Oct review: the doors of the upper floor over the air) E1 still asks
    d_L1_007 and d_L1_011 (drawn swing arcs), the French window with a guard stays the default, the landing is an
    option; the doors without drawn evidence (d_L1_001, 2.15 m, and the gaps) are never offered one."""
    import json
    from pathlib import Path

    from wenart.blender import build as BB

    b = json.loads((Path(__file__).parent / "fixtures" / "real06_building_20261025.json").read_text(encoding="utf-8"))
    b["project"]["source_folder"] = "projects/no_such_project"
    prep = BB.prepare(b, "base", None)
    e1 = next(q for q in prep["architect"]["questions"] if q.get("id") == "E1")
    asked = {a["element"]: a for a in e1["answers"] if a.get("options")}
    assert {"d_L1_007", "d_L1_011"} <= set(asked)
    for oid in ("d_L1_007", "d_L1_011"):
        assert [o["choice"] for o in asked[oid]["options"]] == ["french_window", "door_landing", "keep"]
        assert asked[oid]["default"] == "french_window"
    assert not [r for r in prep["building"]["rooms"] if str(r["id"]).startswith("r_L1_landing")]   # nothing on its own


def test_the_void_check_is_the_one_of_the_reading_and_the_architect():
    """Review of 8 Dec 2026 (R19: one check for voids): a bare GALERI, 'open to below', 'double height', 'vide', 'void'
    are voids (no slab under them); a lift's shaft ('ASANSOR BOSLUGU') is none; a light well or air shaft by label
    (outdoor.is_void) is one. ``slabs.is_open_to_floors`` asks ``textfold.is_void_label`` (the one ``wenart.building``
    re-exports) and ``outdoor.is_void``."""
    from wenart import building as BL
    from wenart import textfold as TF
    from wenart.blender import outdoor as OD

    assert BL.is_void_label is TF.is_void_label and BL.english_keyword_re is TF.english_keyword_re
    p = CO.params()
    for label in ("GALERİ", "Galeri Boşluğu", "Open to below", "DOUBLE HEIGHT", "Vide", "Void", "Luftraum"):
        assert CS.is_open_to_floors(room("x", "L1", rect(0, 0, 2, 2), "unknown", label), p), label
    for label in ("Salon", "Galerie", "ASANSÖR BOŞLUĞU", "Asansor"):
        assert not CS.is_open_to_floors(room("x", "L1", rect(0, 0, 2, 2), "living", label), p), label
    well = room("w", "L1", rect(0, 0, 2, 2), "other", "Aydınlık")
    assert OD.is_void(well) and CS.is_open_to_floors(well, p)


def test_a_roof_grows_to_the_union_of_the_top_rooms_not_their_convex_hull():
    """Review of 8 Dec 2026: an L-shaped storey gets no roof over the notch of its terrace."""
    from shapely.geometry import Point, Polygon

    b = house()
    b["rooms"] = [r for r in b["rooms"] if r["level_id"] != "L1"] + [
        room("a", "L1", rect(0, 0, 10, 3)), room("b", "L1", rect(0, 3, 4, 6)), room("far", "L1", rect(30, 30, 33, 33))]
    b["roof"] = {"type": "flat", "over_level_id": "L1", "outline": rect(0, 0, 8, 3), "planes": []}
    made = CO.run(b, {"warnings": [], "assumed": []}, "roof")
    assert [m["kind"] for m in made] == ["roof_outline"]
    poly = Polygon(b["roof"]["outline"])
    assert abs(poly.area - 42.0) < 0.2                                  # the L: 10 x 3 and 4 x 3 (the hull would be 48)
    assert not poly.contains(Point(9, 5)) and poly.contains(Point(2, 5)) and poly.contains(Point(9, 1))
    assert b["roof"]["outline_before"] == rect(0, 0, 8, 3)
    assert made[0]["measured"]["left_apart"] == ["far"] and "far" in made[0]["reason"]   # touches nothing: named, not joined
    assert K.check_completions(b) == []


def test_a_stair_judged_a_floor_of_its_own_is_no_fix_it_has_its_own_status(monkeypatch):
    from wenart.blender import architect_details as AD
    from wenart.blender import build as BB
    from wenart.blender import stair_access as SA

    p = CO.params()
    p["stair_door_search_m"] = 0.1                                      # no wall position within reach ...
    p["stair_floor_min_m2"] = 2.0                                       # ... and the hall's floor is large enough
    monkeypatch.setattr(CO, "params", lambda: dict(p))
    b = stair_house()
    res = SA.fix_arrivals(b)
    row = next(r for r in res["stairs"] if r["stair"] == "st0")
    assert row["status"] == "arrives_on_floor" and row["change"] is None
    assert "a floor of its own of" in row["reason"] and "m2" in row["reason"] and row["completed"]
    assert res["fixed"] == 0 and res["open"] == 0 and res["arrives_on_floor"] == 1
    assert K.check_stair_access(res) == [] and [c["kind"] for c in b["completions"]] == ["stair_own_floor"]
    out = {"stair_access": res, "warnings": [], "assumed": []}
    BB._stair_access_rows(out)
    assert any("a floor of its own" in w for w in out["warnings"]) and out["assumed"][0]["field"] == "stair_floor"
    q = AD.stair_walks({"stair_access": res})
    assert q["answers"][0]["element"] == "st0" and not q["answers"][0].get("open") and not q["answers"][0].get("change")
    bad = dict(res, stairs=[dict(row, reason="")])
    assert any("needs a reason" in x for x in K.check_stair_access(bad))


def test_the_contract_checks_the_kind_against_the_kinds_the_completions_make():
    """Review of 8 Dec 2026: ``COMPLETION_KINDS`` lists the real kinds and ``check_completion`` checks ``kind`` against it."""
    import pathlib
    import re
    from pathlib import Path

    from wenart.ingest import label_rooms as LR

    rec = {"id": "cp_x_001", "rule": "f1_slab_cover", "kind": "a_made_up_kind", "level_id": "L1", "items": ["sl_L1"],
           "label": "inferred", "inferred": True, "reason": "r", "evidence": [{"file": "x", "method": "inferred",
                                                                            "confidence": 1.0, "rule": "f1_slab_cover"}]}
    assert any("a_made_up_kind" in p and "none of" in p for p in K.check_completion(rec))
    assert not any("none of" in p for p in K.check_completion(dict(rec, kind="hull_wall")))
    src = "\n".join(p.read_text(encoding="utf-8") for p in sorted(Path(CO.__file__).parent.glob("*.py")))
    made = set(re.findall(r'record\([^,()]+, RULE, "([a-z_]+)"', src)) | set(re.findall(r'\("(stair_[a-z_]+)", \[', src))
    assert made and made <= set(K.COMPLETION_KINDS), made - set(K.COMPLETION_KINDS)
    assert {"roof_flat", "roof_default"} <= made, made        # review S7: the roof kinds are literals the scan sees (a variable hid them)
    assert {"slab", "slab_piece", "stair_continues", "stair_landing", "stair_passage", "stair_own_floor", "roof_flat",
            "roof_default", "roof_outline", "hull_wall", "door_landing", "door_from_twin", "slab_cover"} <= set(K.COMPLETION_KINDS)
    # merge M8 (15 Dec 2026): the list holds the kinds the build's completions make plus the code-only kinds of the
    # reading's own completions (round S10, ``wenart.ingest.label_rooms``: label_room, shopfront); nothing else
    lr = pathlib.Path(LR.__file__).read_text(encoding="utf-8")
    assert {"label_room", "shopfront"} <= set(re.findall(r'"(label_room|shopfront)"', lr))
    assert set(K.COMPLETION_KINDS) == {"slab", "slab_piece", "stair_continues", "stair_landing", "stair_passage",
                                       "stair_own_floor", "roof_flat", "roof_default", "roof_outline", "hull_wall",
                                       "door_landing", "door_from_twin", "slab_cover", "label_room", "shopfront"}
    assert set(K.CODE_COMPLETION_KINDS) <= set(K.COMPLETION_KINDS)


def test_the_blender_stages_fingerprint_the_reading_check_structure_module_the_landings_import():
    """Review of 8 Dec 2026: ``complete/landings.py`` imports ``reading_check.structure``; a change in it must change the
    fingerprint of the stages that build (BLENDER_CODE)."""
    from pathlib import Path

    from wenart.run import stages as S
    from wenart.run import state as ST

    root = Path(__file__).resolve().parent.parent
    for name in ("build", "render", "export"):
        covered = {p.relative_to(root).as_posix() for p in ST._code_files(S.STAGES[name].code, root)}
        assert "wenart/reading_check/structure.py" in covered, name
        assert {"wenart/textfold.py", "wenart/ingest/rule_guards.py", "wenart/blender/complete/landings.py"} <= covered


def test_argus_names_the_completion_lines_a_kind_of_their_own():
    """Review of 8 Dec 2026: the build's completion lines are kind ``completion``, not other / info; a rule that could
    not run is still a failed step."""
    from wenart.audit import kinds as AK
    from wenart.audit import process as AP

    b = house()
    out = {"warnings": [], "assumed": []}
    CO.run(b, out, "slabs")
    lines = [w for w in out["warnings"] if w.startswith("completion f1_")]
    assert lines
    for line in lines:
        rule, sev, kind, meaning = AP.classify(line)
        assert (rule, kind) == ("completion", "completion") and kind in AK.KINDS and meaning
    assert AP.classify("completion f1_hull_closed could not run: ValueError: x")[0] == "failed"
    assert AK.KINDS["completion"]["guards"] and AK.cause_info("completion")["audit_kind"] == "completion"


def test_the_stair_passage_thresholds_are_named_in_the_complete_block_not_literals():
    """Review of 8 Dec 2026: the wall probe's literals of ``complete/stairs._passage`` live in ``defaults.yaml``."""
    import re
    from pathlib import Path

    src = (Path(CO.__file__).parent / "stairs.py").read_text(encoding="utf-8")
    body = src[src.index("def _passage("):src.index("def own_floor(")]
    names = ("stair_probe_half_min_m", "stair_probe_inset_m", "stair_wall_extra_m", "stair_wall_reach_m",
             "stair_wall_thickness_m", "stair_door_edge_m")
    block = yaml.safe_load(open(Path(CO.__file__).parent.parent.parent / "defaults.yaml", encoding="utf-8"))["complete"]
    for n in names:
        assert n in CO.BUILTIN and n in block and f'p["{n}"]' in body, n
    assert not re.search(r"[-+*/<>] *0\.\d+\b", re.sub(r'p\["[a-z_0-9]+"\]', "", body)), "a numeric literal is left in _passage"


def test_a_passage_cut_in_a_drawn_wall_is_also_a_k4_question_named_with_the_wall():
    """Review of 8 Dec 2026: a confirmed line that changes is at least a question. The passage stays (the wall is never moved
    or deleted), K4 asks about it with the wall's id, its safe default is to keep it, and the log holds the wall id."""
    from wenart.blender import architect as AR
    from wenart.blender import architect_actions as AA
    from wenart.blender import architect_details as AD
    from wenart.blender import stair_access as SA

    b = stair_house()
    walls = copy.deepcopy(b["walls"])
    res = SA.fix_arrivals(b)
    row = next(r for r in res["stairs"] if r["stair"] == "st0")
    assert row["status"] == "fixed" and row["passages"] == [{"opening": row["passages"][0]["opening"], "wall": "w_L1_mid",
                                                              "width": 0.9}]
    assert b["walls"] == walls
    assert b["completions"][0]["measured"] == {"stair": "st0", "wall": "w_L1_mid"}
    q = AD.stair_walks({"stair_access": res})
    asked = [a for a in q["answers"] if a.get("open")]
    assert [a["element"] for a in asked] == ["w_L1_mid"] and "w_L1_mid" in asked[0]["found"] + asked[0]["ask"]
    assert [o["choice"] for o in asked[0]["options"]] == ["keep"] and asked[0]["default"] == "keep" and q["status"] == "open"
    assert any(a["element"] == "st0" and a["change"] for a in q["answers"])           # the stair's own answer stays
    got = AR.defaults_of({"questions": [dict(q, id="K4")]}, {})                         # the architect answers it: keep
    assert got["K4:w_L1_mid"]["option"] == "keep" and got["K4:w_L1_mid"]["by"] == "architect"
    plan = AA.Plan(b)
    assert AA.resolve_how(plan, "w_L1_mid", None) == ("w_L1_mid", "id")


def test_a_near_miss_l_corner_is_a_corner_not_a_chamfer_and_a_line_is_an_angle_not_a_length():
    """Second review of 8 Dec 2026: ``line`` is tested by angle (``hull_line_angle_deg``), a 0.08 m side on a 0.15 m gap is
    no line; ``corner`` wins whenever both are found; a ``line`` closure lies on wall A's line to the foot of B's end."""
    from wenart.blender.complete import hulls as HU

    def box(bx, by):
        return {"levels": [{"id": "L0", "elevation": 0.0}], "openings": [], "furniture": [],
                "rooms": [room("r", "L0", rect(0.3, 0.3, 2.9, 3.7))],
                "walls": [ext_wall("a", (0, 0), (3.0, 0)), ext_wall("b", (bx, by), (3.15, 4.0)), ext_wall("c", (3.15, 4), (0, 4)),
                          ext_wall("d", (0, 4), (0, 0))]}

    g = HU.gaps(box(3.15, 0.08))                 # the old absolute 0.10 m test took the 0.17 m chamfer (28 degrees off the line)
    assert [(x["kind"], x["wall_a"], x["wall_b"]) for x in g] == [("corner", "a", "b")]
    assert g[0]["points"][1] == pytest.approx([3.15, 0.0]) and g[0]["length"] == pytest.approx(0.23)
    p = CO.params()
    assert p["hull_line_angle_deg"] == 5.0 and "hull_short_m" not in p
    # a wall's own line: B's end 0.05 m off the line 1.5 m ahead (1.9 degrees): the wall goes on to the foot of B's end
    line = HU._closures({"id": "a"}, (3.0, 0.0), (1.0, 0.0), {"id": "b"}, (4.5, 0.05), (-1.0, 0.0), p)
    assert [(k, pts[-1]) for k, pts, _ in line] == [("line", [4.5, 0.0])]
    # both found: the corner is the one taken (walls at 45 degrees cross ahead of both ends while B's end is near A's line)
    both = HU._closures({"id": "a"}, (3.0, 0.0), (1.0, 0.0), {"id": "b"}, (3.4, 0.01), (0.0, -1.0), p)
    assert sorted(k for k, _, _ in both) == ["corner", "line"]


def test_the_room_behind_and_the_recess_checks_apply_to_a_short_closure_too():
    from wenart.blender.complete import hulls as HU

    base = [ext_wall("n", (10, 6), (0, 6)), ext_wall("e", (10, 0), (10, 6)), ext_wall("w", (0, 6), (0, 0))]
    short = [ext_wall("s1", (0, 0), (4.9, 0)), ext_wall("s2", (5.1, 0), (10, 0))]        # a 0.2 m gap
    levels = [{"id": "L0", "elevation": 0.0}]
    room_in = [room("r", "L0", rect(0.2, 0.2, 9.8, 5.8))]
    ok = {"levels": levels, "openings": [], "furniture": [], "rooms": room_in, "walls": base + short}
    assert len(HU.gaps(ok)) == 1
    assert HU.gaps(dict(ok, rooms=[])) == []                                              # no room behind a 0.2 m closure
    recess = short + [ext_wall("r1", (5.0, 0.12), (5.0, 2.0))]                            # a niche's side wall ends at it
    assert HU.gaps(dict(ok, walls=base + recess)) == []


def test_k4_asks_about_a_passage_only_in_a_drawn_wall():
    from wenart.blender import stair_access as SA

    b = stair_house()
    for w in b["walls"]:
        if w["id"] == "w_L1_mid":
            w["inferred"] = True                                                              # a wall the build itself made
    res = SA.fix_arrivals(b)
    row = next(r for r in res["stairs"] if r["stair"] == "st0")
    assert row["status"] == "fixed" and row["passages"] == []
