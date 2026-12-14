"""Merge round M3 (13 Dec 2026): a roof slab over every part of a storey that the storey above does not cover (rule
``m3_storey_cover``, ``wenart.blender.complete.slabs.storey_cover``). real13's street storey L-1 is larger than the ground floor L0,
and ``sl_L0`` is L0's own outline, so the parts of L-1 outside L0 had no slab over them (open to the sky in the renders, and
the exposed-roof pass of round L4 found nothing there to finish). CPU, pure."""
from __future__ import annotations

import copy

import pytest
import yaml

from wenart.blender import complete as CO
from wenart.blender import exposed_roof as XR
from wenart.blender import geom2d, shell
from wenart.blender.complete import slabs as CS
from wenart.schema import contracts as K


def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def ev():
    return [{"file": "t.dxf", "method": "vector", "confidence": 1.0}]


def room(rid, lid, poly, rtype="living"):
    return {"id": rid, "level_id": lid, "label": rtype, "room_type": rtype, "polygon": poly, "area_computed": 1.0,
            "has_documented_furniture": False, "status": "verified", "evidence": ev()}


def walls(lid, x0, y0, x1, y1):
    pts = rect(x0, y0, x1, y1)
    return [{"id": f"w_{lid}_{i}", "level_id": lid, "start": list(pts[i]), "end": list(pts[(i + 1) % 4]), "thickness": 0.2,
             "status": "verified", "evidence": ev()} for i in range(4)]


def slab(lid, below, box, z):
    x0, y0, x1, y1 = box
    return {"id": f"sl_{lid}", "below_level_id": below, "above_level_id": lid, "z_top": z, "thickness": 0.2,
            "thickness_source": "assumed_default", "outline": rect(x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1), "openings": [],
            "variants": [], "status": "assumed", "evidence": ev()}


def house(lower=(0, 0, 12, 6), upper=(0, 0, 10, 6), lower_kind="floor", extra_rooms=(), site=None, roof=None):
    """Two storeys: L0 (the lower one, ``lower``) and L1 (``upper``); each storey has one room that fills its box."""
    levels = [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "kind": lower_kind, "order": 0},
              {"id": "L1", "elevation": 3.0, "ceiling_height": 2.7, "kind": "floor", "order": 1}]
    if lower_kind == "basement":
        levels[0].update(elevation=-3.0, order=-1)
        levels[1].update(elevation=0.0)
    z1 = levels[1]["elevation"]
    b = {"levels": levels,
         "rooms": [room("r0", "L0", rect(*lower)), room("r1", "L1", rect(*upper))] + list(extra_rooms),
         "walls": walls("L0", *lower) + walls("L1", *upper), "openings": [], "furniture": [],
         "slabs": [slab("L0", None, lower, levels[0]["elevation"]), slab("L1", "L0", upper, z1)]}
    if site is not None:
        b["site"] = site
    if roof is not None:
        b["roof"] = roof
    return b


def run(b):
    out = {"warnings": [], "assumed": []}
    made = CO.run(b, out, "slabs")
    return [m for m in made if m["rule"] == "m3_storey_cover"], out


def exposed(b):
    slabs = shell.slab_plan(b, b["levels"], 0.2, True)
    outlines = {lv["id"]: geom2d.wall_outline([w for w in b["walls"] if w["level_id"] == lv["id"]])[0] for lv in b["levels"]}
    return XR.plan(b, b["levels"], slabs, outlines, roof=None), slabs


def slab_of(b, lid):
    return next(s for s in b["slabs"] if s["above_level_id"] == lid)


# ------------------------------------------------------------------------------------------------------ the wrong case
def test_without_the_rule_the_protruding_part_has_no_slab_and_no_roof_finish(monkeypatch):
    monkeypatch.setenv("WENART_RULES_OFF", "m3_storey_cover")
    b = house()
    made, _ = run(b)
    assert made == []
    got, slabs = exposed(b)
    assert got["pieces"] == []                                   # the part has no slab: nothing to finish (the defect)
    assert len(slabs["slabs"]) == 2 and "level_inference" not in b


def test_the_slab_under_the_storey_above_grows_to_the_protruding_part_and_says_why():
    from shapely.geometry import Polygon

    b = house()
    old = Polygon(slab_of(b, "L1")["outline"])
    made, out = run(b)
    assert len(made) == 1 and made[0]["rule"] == "m3_storey_cover" and made[0]["kind"] == "slab_cover"
    assert made[0]["label"] == "inferred" and made[0]["level_id"] == "L0"
    s = slab_of(b, "L1")
    new = Polygon(s["outline"])
    assert new.buffer(1e-6).contains(old)                        # the drawn outline is never cut
    assert new.bounds[2] == pytest.approx(12.1, abs=0.01) and new.area > old.area + 12.0   # 2 m x 6.2 m beyond the upper slab
    assert s["outline_before"] == slab_of(house(), "L1")["outline"] and s["inferred"] is True
    assert any(e["method"] == "inferred" and e["rule"] == "m3_storey_cover" and "its roof" in e["note"] for e in s["evidence"])
    assert s["completed"][-1]["rule"] == "m3_storey_cover" and "no storey above this part of L0" in s["completed"][-1]["reason"]
    row = b["level_inference"]["storey_cover"]["built"]
    assert len(row) == 1 and row[0]["level_id"] == "L0" and row[0]["above_level_id"] == "L1" and row[0]["slab"] == "sl_L1"
    assert row[0]["method"] == "inferred" and row[0]["area_m2"] == pytest.approx(12.4, abs=0.6)
    assert row[0]["completion"] == made[0]["id"] and "the storey above (L1)" in row[0]["covered_by"]
    assert b["level_inference"]["storey_cover"]["noted"] == []
    assert any("completion m3_storey_cover" in w for w in out["warnings"])
    assert K.check_storey_cover(b) == [] and K.check_completions(b) == []
    assert CS.slab_gaps(b) == []


def test_the_exposed_roof_finds_the_part_with_a_finish_and_a_parapet_on_its_free_edges_only():
    b = house()
    run(b)
    got, slabs = exposed(b)
    assert len(got["pieces"]) == 1
    p = got["pieces"][0]
    assert p["slab_id"] == "sl_L1" and p["below_level_id"] == "L0" and p["inferred"] is True
    assert p["area_m2"] == pytest.approx(12.4, abs=0.8)          # 2 m x 6 m, less the slab's edge inset
    assert p["parapet_m"] == pytest.approx(10.0, abs=1.2)        # the three free sides (2 + 6 + 2 m); none along the upper wall
    xs = [x for e in p["free_edges"] for x, _ in e]
    assert xs and min(xs) > 9.5                                  # no parapet along the upper storey's wall (x = 10)
    assert min(x for x, _ in p["polygon"]) >= 9.9
    parts = XR.parts(p, b, {"L0": geom2d.wall_outline([w for w in b["walls"] if w["level_id"] == "L0"])[0],
                            "L1": geom2d.wall_outline([w for w in b["walls"] if w["level_id"] == "L1"])[0]})
    assert parts["cover"] is not None and parts["parapet"] is not None and parts["coping"] is not None
    assert len(slabs["slabs"]) == 2 and not got["left"]


# ------------------------------------------------------------------------------------ what covers a part instead
def test_a_terrace_of_the_storey_above_on_the_protrusion_is_the_cover():
    terrace = room("t1", "L1", rect(10, 0, 12, 6), "terrace")
    b = house(extra_rooms=[terrace])
    made, _ = run(b)
    assert made == []                                            # the floor rule floors the terrace; this adds none
    assert (b.get("level_inference") or {}).get("storey_cover", {}).get("built", []) == []
    got, _ = exposed(b)
    assert got["pieces"] == []                                   # the terrace keeps its own deck: no roof finish


def test_a_platform_of_the_site_at_the_slab_top_is_the_cover():
    site = {"outdoor_spaces": [{"id": "os1", "level_id": "L1", "z": 3.0, "polygon": rect(10, 0, 12, 6), "kind": "terrace"}]}
    b = house(site=site)
    made, _ = run(b)
    assert made == [] and (b.get("level_inference") or {}).get("storey_cover", {}).get("built", []) == []


def test_a_roof_surface_with_its_own_slab_is_a_cover_one_without_gets_the_slab():
    own = {"id": "rs1", "level_id": "L1", "z": 3.0, "polygon": rect(10, 0, 12, 6), "kind": "terrace", "roof_only": True,
           "roof_surface": True, "roof": {"own_slab": True}}
    b = house(site={"outdoor_spaces": [own]})
    assert run(b)[0] == []
    carried = dict(own, roof={"own_slab": False})
    b = house(site={"outdoor_spaces": [carried]})
    made, _ = run(b)
    assert len(made) == 1 and b["level_inference"]["storey_cover"]["built"][0]["area_m2"] == pytest.approx(12.4, abs=0.6)


def test_an_open_air_room_of_the_storey_itself_is_no_roof():
    balcony = room("bl", "L0", rect(10, 0, 12, 6), "balcony")
    b = house(lower=(0, 0, 10, 6), extra_rooms=[balcony])        # the balcony lies beside the storey, drawn as a room of it
    made, _ = run(b)
    assert made == []


def test_the_roof_model_over_the_top_storey_covers_what_it_stands_over():
    roof = {"outline": rect(-0.5, -0.5, 12.5, 6.5), "openings": []}
    b = house(roof=roof)
    assert run(b)[0] == []
    b = house(roof={"outline": rect(-0.5, -0.5, 10.5, 6.5), "openings": []})        # 1.5 m of the part stays open
    made, _ = run(b)
    assert len(made) == 1 and b["level_inference"]["storey_cover"]["built"][0]["area_m2"] == pytest.approx(9.9, abs=0.5)


# ------------------------------------------------------------------------------------ what gets nothing
def test_a_fully_covered_storey_keeps_its_slabs_unchanged():
    b = house(lower=(0, 0, 10, 6))
    before = copy.deepcopy(b["slabs"])
    made, _ = run(b)
    assert made == [] and b["slabs"] == before and "storey_cover" not in (b.get("level_inference") or {})


def test_the_top_storey_gets_nothing_from_this_rule():
    b = house(lower=(0, 0, 10, 6), upper=(0, 0, 12, 6))          # the upper one is larger; the lower is fully covered
    before = copy.deepcopy(b["slabs"])
    made, _ = run(b)
    assert made == [] and b["slabs"] == before


def test_a_basement_below_the_street_gets_nothing_the_ground_covers_it():
    b = house(lower_kind="basement")
    before = copy.deepcopy(b["slabs"])
    made, _ = run(b)
    assert made == [] and b["slabs"] == before


# ------------------------------------------------------------------------------------ the thresholds
def test_a_part_under_the_area_threshold_is_noted_not_built():
    b = house(lower=(0, 0, 10.4, 0.5 + 5.5))                     # 0.4 m x 6 m = 2.4 m2: built, to compare
    assert len(run(b)[0]) == 1
    b = house(lower=(0, 0, 10.5, 6.0))                           # a 0.5 m x 6 m protrusion = 3 m2: built
    assert len(run(b)[0]) == 1
    small = rect(10, 0, 10.6, 0.3)                               # 0.18 m2 beside the upper storey: a corner nub
    b = house(lower=(0, 0, 10, 6), extra_rooms=[room("nub", "L0", small, "storage")])
    before = copy.deepcopy(b["slabs"])
    made, _ = run(b)
    assert made == [] and b["slabs"] == before
    noted = b["level_inference"]["storey_cover"]["noted"]
    assert len(noted) == 1 and noted[0]["area_m2"] == pytest.approx(0.18, abs=0.03) and "cover_min_area_m2" in noted[0]["reason"]
    assert K.check_storey_cover(b) == []


def test_a_thin_strip_is_noted_and_a_strip_beside_a_built_part_is_joined_to_it():
    b = house(lower=(0, 0, 10.1, 6))                             # 0.1 m x 6.2 m = 0.6 m2: thinner than cover_min_width_m
    made, _ = run(b)
    assert made == []
    noted = b["level_inference"]["storey_cover"]["noted"]
    assert len(noted) == 1 and "cover_min_width_m" in noted[0]["reason"]
    # a part of 2 m with a 0.1 m ledge on the next side: one slab, the ledge joined
    b = house(lower=(0, 0, 12, 6.1))
    made, _ = run(b)
    assert len(made) == 1
    assert slab_of(b, "L1")["extra_outlines"] == []


def test_the_thresholds_of_the_yaml_and_the_module_are_the_same():
    data = yaml.safe_load(open(CO.__file__.replace("__init__.py", "../../defaults.yaml")).read())["complete"]
    for key in ("cover_min_area_m2", "cover_min_width_m", "cover_rise_min_m", "cover_tol_m"):
        assert data[key] == CO.BUILTIN[key]
    assert CO.BUILTIN["cover_min_area_m2"] == 0.2 and CO.BUILTIN["cover_min_width_m"] == 0.15
    assert CO.params()["cover_min_area_m2"] == 0.2


# ------------------------------------------------------------------------------------ structure of the build
def test_a_level_without_a_slab_entry_gets_one_from_its_wall_outline_grown_over_the_storey_below():
    b = house()
    b["slabs"] = [s for s in b["slabs"] if s["above_level_id"] != "L1"]
    made, _ = run(b)
    assert len(made) == 1
    s = slab_of(b, "L1")
    assert s["id"] == "sl_L1" and s["inferred"] is True and "outline_before" not in s
    from shapely.geometry import Polygon
    assert Polygon(s["outline"]).area > 70.0                     # the upper outline plus the 2 m x 6 m part
    plan = shell.slab_plan(b, b["levels"], 0.2, True)
    assert any(r["id"] == "sl_L1" and r["above_level_id"] == "L1" for r in plan["slabs"])


def test_two_blocks_of_one_floor_are_one_storey():
    b = house()
    b["levels"].append({"id": "L1b", "elevation": 3.0, "ceiling_height": 2.7, "kind": "floor", "order": 1})
    b["rooms"].append(room("r1b", "L1b", rect(10, 0, 12, 6)))
    b["walls"] += walls("L1b", 10, 0, 12, 6)
    b["slabs"].append(slab("L1b", "L0", (10, 0, 12, 6), 3.0))
    made, _ = run(b)
    assert made == []                                           # the other block stands on the part


def test_the_contract_names_what_is_missing():
    b = house()
    run(b)
    rec = b["level_inference"]["storey_cover"]
    bad = copy.deepcopy(b)
    bad["level_inference"]["storey_cover"]["built"][0].update(slab="sl_nope", method="vector", polygon=[[0, 0]])
    got = K.check_storey_cover(bad)
    assert any("not a slab" in x for x in got) and any("inferred" in x for x in got) and any("ring" in x for x in got)
    assert K.check_storey_cover({"level_inference": {"storey_cover": {"built": 3, "noted": []}}})
    assert rec["rule"] == "m3_storey_cover"
    assert K.check_building(b) == [] or all("storey_cover" not in x for x in K.check_building(b))


def test_the_rule_runs_once_the_second_run_adds_nothing_more():
    b = house()
    run(b)
    again, _ = run(b)
    assert again == []


def test_the_audit_reads_the_build_line_of_the_rule_as_a_completion_not_as_an_unknown_warning():
    from wenart.audit import process as AP

    b = house()
    _, out = run(b)
    lines = [w for w in out["warnings"] if w.startswith("completion m3_")]
    assert lines
    for line in lines:
        assert AP.classify(line)[:3] == ("completion", "info", "completion")
    assert AP.classify("completion m3_storey_cover could not run: ValueError: x")[0] == "failed"


def test_a_roof_surface_on_another_floor_is_no_cover_and_the_record_names_only_what_lies_near_the_part():
    far = {"id": "rs9", "level_id": "L7", "z": 21.0, "polygon": rect(10, 0, 12, 6), "kind": "terrace", "roof_only": True,
           "roof_surface": True, "roof": {"own_slab": True}}
    elsewhere = {"id": "os_far", "level_id": "L1", "z": 3.0, "polygon": rect(-30, -30, -28, -28), "kind": "terrace"}
    b = house(site={"outdoor_spaces": [far, elsewhere]})
    made, _ = run(b)
    assert len(made) == 1                                       # the surface of another floor covers nothing here
    row = b["level_inference"]["storey_cover"]["built"][0]
    assert "the storey above (L1)" in row["covered_by"] and not any("rs9" in x or "os_far" in x for x in row["covered_by"])


# ------------------------------------------------------------------------------------ round M4: a void is no floor
def test_a_void_room_of_the_storey_above_is_no_cover_the_part_under_it_gets_its_slab():
    # review of struct-S2 (pass 5, S1): the upper storey's eaves void must not read as a floor over the lower storey
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    for kind, covered in (("living", False), ("terrace", False), ("void", True)):
        b = house(lower=(0, 0, 12, 6), upper=(0, 0, 10, 6), extra_rooms=[room("r_strip", "L1", rect(10, 0, 12, 6), kind)])
        made, _ = run(b)
        s = slab_of(b, "L1")
        cov = unary_union([Polygon(s["outline"])] + [Polygon(x) for x in s.get("extra_outlines") or []])
        strip = Polygon(rect(10, 0, 12, 6))
        assert cov.intersection(strip).area / strip.area > 0.95, kind          # every kind ends with a slab under the strip
        if covered:
            assert len(made) == 1 and made[0]["rule"] == "m3_storey_cover", kind  # the void: this rule made it
            assert b["level_inference"]["storey_cover"]["built"][0]["area_m2"] == pytest.approx(12.4, abs=0.8)
        else:
            assert all(m["rule"] != "m3_storey_cover" for m in made), kind        # a floor room: the floor rule's slab


def test_a_light_well_that_runs_through_both_storeys_stays_open_and_gets_no_cover():
    for upper_kind, lower_kind in (("void", "light_well"), ("light_well", "light_well"), ("air_shaft", "shaft")):
        b = house(lower=(0, 0, 12, 6), upper=(0, 0, 10, 6),
                  extra_rooms=[room("w1", "L1", rect(10, 0, 12, 6), upper_kind), room("w0", "L0", rect(10, 0, 12, 6), lower_kind)])
        made, _ = run(b)
        assert all(m["rule"] != "m3_storey_cover" for m in made), (upper_kind, lower_kind)
        assert [r for r in (b.get("level_inference") or {}).get("storey_cover", {}).get("built", [])] == []


def test_a_void_inside_the_slab_of_the_storey_above_changes_nothing():
    # real17: the void of L4 lies over L3's floor and under sl_L4 (the slab from L4's walls): nothing is built
    b = house(lower=(0, 0, 10, 6), upper=(0, 0, 10, 6), extra_rooms=[room("v", "L1", rect(2, 0, 6, 6), "void")])
    before = copy.deepcopy(b["slabs"])
    made, _ = run(b)
    assert all(m["rule"] != "m3_storey_cover" for m in made)
    assert [s for s in b["slabs"] if s["above_level_id"] == "L1"][0]["outline"] == before[1]["outline"]
