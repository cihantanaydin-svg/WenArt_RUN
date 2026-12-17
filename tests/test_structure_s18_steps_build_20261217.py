"""Structure round S18 (17 Dec 2026, diagnosis D21 row 26-3): the build plans a flight of steps at its own rise, from the outside grade to the floor.

real26's two entrance flights (7 numbered treads, 1.15 and 1.20 m) were planned as storey stairs: 3.42 m, a void in the slab above, built into the
first floor behind the shopfront. Held here, on the stored reading of real26 (after the levels model settled the rise):

(a) ``plan_stairs`` gives a flight of steps a plan at its own rise (7 risers of 0.164 / 0.171 m), no ceiling void, no shaft, ``short_run`` and
    ``steps`` on the plan, ``base_offset_m`` the lower end under the floor;
(b) the mesh starts at the grade (z -1.15) and its top tread is the floor (z 0), the handrail above it;
(c) a storey stair of the same level keeps its storey rise and its void;
(d) a short run the symbol rule read keeps its old build (risers x 0.17 m from the floor, base offset 0).
Words of no project, layer, block or language are in the code under test."""
from __future__ import annotations

import copy
import gzip
import json
from pathlib import Path

import pytest

from wenart.blender import shell
from wenart.levels import model as M
from wenart.levels import stair_rise as SR

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def real26():
    path = ROOT / "results" / "readings" / "real26.json.gz"
    if not path.is_file():
        pytest.skip("no stored reading of real26")
    return M.infer_levels(json.load(gzip.open(path, "rt", encoding="utf-8")))


@pytest.fixture(scope="module")
def items(real26):
    lv = next(x for x in real26["levels"] if x["id"] == "L0")
    return {it["piece"]["id"]: it for it in shell.plan_stairs(real26, lv, slab_void=True)}


def test_a_flight_of_steps_is_planned_at_its_own_rise_without_a_void(items):
    plan = items["f_L0_008"]["plan"]                                  # the shop's flight: no door at its head, the stair builder builds it
    assert plan["rise_m"] == pytest.approx(1.15) and plan["risers"] == 7 and plan["riser_m"] == pytest.approx(1.15 / 7)
    assert plan["short_run"] == 7 and plan["steps"]["rise_source"] == "marks" and not plan["void"]
    assert plan["base_offset_m"] == pytest.approx(-1.15) and plan["cap_z"] == plan["ceiling_z"]
    assert any(a["kind"] == "stair_steps" for a in plan["assumed"])


def test_a_flight_at_an_outside_door_is_that_entrances_steps_built_once_by_the_site(real26, items):
    ent = next(e for e in real26["site"]["entrances"] if e["door_id"] == "d_L0_004")
    st = ent["steps"]
    assert ent["solution"] == "steps" and ent["drawn_piece"] == "f_L0_007" and ent["drawn"] is True and ent["inferred"] is False
    assert (st["count"], st["source"], st["piece"]) == (7, "drawn", "f_L0_007") and st["riser"] == pytest.approx(1.2 / 7, abs=1e-3)
    assert st["tread"] == pytest.approx(0.253, abs=1e-3) and st["width"] == pytest.approx(1.2) and st["handrails"] and st["cheek_walls"]
    assert ent["landing"]["z"] == pytest.approx(0.0) and ent["landing"]["depth"] == pytest.approx(0.253, abs=1e-3)
    assert ent["rise"] == pytest.approx(1.2) and "from documents" in ent["reason"]
    item = items["f_L0_007"]                                           # the stair builder does not build it a second time
    assert item["plan"] is None and "built as the entrance steps of door d_L0_004" in item["reason"]
    assert shell.entrance_of_steps(real26, item["piece"])["door_id"] == "d_L0_004"


def test_the_site_builds_the_drawn_flights_numbers(real26):
    from wenart.blender import site as S

    ent = next(e for e in real26["site"]["entrances"] if e["door_id"] == "d_L0_004")
    out = S.record_steps({"opening_id": "d_L0_004", "record": ent, "outward": ent["outward"], "bottom": 0.0, "ground_z": ent["ground_z"],
                          "width": ent["width"]}, tuple(ent["face"]))
    assert out["risers"] == 7 and out["rise"] == pytest.approx(1.2 / 7, abs=1e-3)
    assert out["intermediate_landings"] == 0 and out["blocks"][0]["z_top"] == pytest.approx(0.0)


def test_an_entrance_override_that_drops_the_steps_leaves_the_flight_to_the_stair_builder(real26):
    b = copy.deepcopy(real26)
    ent = next(e for e in b["site"]["entrances"] if e["door_id"] == "d_L0_004")
    ent["solution"] = "none"
    f = next(x for x in b["furniture"] if x["id"] == "f_L0_007")
    assert shell.entrance_of_steps(b, f) is None
    lv = next(x for x in b["levels"] if x["id"] == "L0")
    plan = next(it for it in shell.plan_stairs(b, lv, slab_void=True) if it["piece"]["id"] == "f_L0_007")["plan"]
    assert plan["rise_m"] == pytest.approx(1.2) and plan["short_run"] == 7


def test_the_mesh_starts_at_the_grade_and_the_top_tread_is_the_floor(items):
    plan = items["f_L0_008"]["plan"]
    verts, _faces, _slots, _parts = shell.stair_mesh(plan, 0.0 + plan["base_offset_m"])
    zs = [p[2] for p in verts]
    assert min(zs) == pytest.approx(-1.15, abs=1e-3)
    assert max(p[2] for p in verts if p[2] <= 0.001) == pytest.approx(0.0, abs=1e-3) and max(zs) < 1.0


def test_a_storey_stair_of_the_same_level_keeps_its_storey_rise_and_its_void(items):
    plan = items["f_L0_006"]["plan"]
    assert plan["rise_m"] == pytest.approx(3.42) and plan["void"] and "short_run" not in plan and plan.get("base_offset_m") is None


def test_a_short_run_the_symbol_rule_read_keeps_its_build(real26):
    b = copy.deepcopy(real26)
    f = next(x for x in b["furniture"] if x["id"] == "f_L0_008")
    f["stair"].pop("rise")
    f["stair"]["short_steps"] = 3
    lv = next(x for x in b["levels"] if x["id"] == "L0")
    it = shell.short_run_stair(lv, f, [w for w in b["walls"] if w["level_id"] == "L0"])
    plan = it["plan"]
    assert shell.short_run(f) == 3 and plan["rise_m"] == pytest.approx(plan["risers"] * shell.SHORT_RUN_RISER_M)
    assert plan.get("base_offset_m") is None and "steps" not in plan
    assert SR.steps_base_offset(f) == 0.0


def test_m7_a_flight_whose_rise_differs_from_its_doors_is_listed_as_a_conflict(real26, monkeypatch):
    def clash(b):
        return [c for c in b["level_inference"]["conflicts"] if "d_L0_004" in (c.get("element_ids") or []) and "climbs" in c.get("description", "")]

    assert clash(real26) == []                                         # 1.20 m and 1.20 m: nothing to list
    monkeypatch.setattr(SR, "steps_rise", lambda piece: 2.0)
    path = ROOT / "results" / "readings" / "real26.json.gz"
    b = M.infer_levels(json.load(gzip.open(path, "rt", encoding="utf-8")))
    rows = clash(b)
    assert rows and rows[0]["element_ids"] == ["f_L0_007", "d_L0_004"] and "kept as drawn" in rows[0]["resolution"]
