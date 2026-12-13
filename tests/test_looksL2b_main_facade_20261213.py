"""CPU tests of looks round L2, part 2 (13 Dec 2026): the sun and the exterior cameras read one main facade.

Cause (diagnosis real19 item 4): ``build.prepare`` decided the main facade with the levels' outlines (real19: -y, from the outside
openings; the sun was turned 45 degrees off it: azimuth 225), ``exterior.plan_exterior`` decided it again without them (+y), so
the frontal view looked at the facade the sun leaves in shade and the corner views were framed on the other pair of facades.
Rule: ``build.main_facade_of(prep)`` is the one decision (``prep["main_facade"]``, else ``site.main_facade`` called once with the
outlines and stored); ``sun_from_main_facade`` (no north arrow) and ``plan_exterior(main=...)`` both take it; the angle is the
named ``exterior.SUN_TO_MAIN_FACADE_DEG``. With a north arrow the drawn north wins and the views follow the sun (part 1).
Pure Python, no Blender."""
import math
import os
from pathlib import Path

import pytest

from wenart.blender import build as B
from wenart.blender import exterior as E
from wenart.blender import geom2d
from wenart.blender import site as S
from tests.test_looksL2_sun_views_20261213 import _box, _model, _sun

ROOT = Path(__file__).resolve().parents[1]
POD = Path(os.environ.get("WENART_POD_RENDERS") or ROOT / "runs" / "20261213-094121-full" / "results" / "renders")


def _with_windows(axis_x):
    """The 20 x 12 box with a window on each storey of the wall at x = 20 (``axis_x``) or on the wall at y = 0."""
    b = _box()
    for k, lv in enumerate(b["levels"]):
        wall_i = 1 if axis_x else 0               # w<k>_1 runs (20,0)-(20,12); w<k>_0 runs (0,0)-(20,0)
        c = [20.0, 6.0] if axis_x else [10.0, 0.0]
        b["openings"].append({"id": f"win_{k}", "level_id": lv["id"], "wall_id": f"w{k}_{wall_i}", "type": "window",
                              "center": c, "width": 1.2, "height": 1.2, "sill_height": 0.9})
    return b


def _prep(b):
    outline, _ = geom2d.wall_outline([w for w in b["walls"] if w["level_id"] == b["levels"][0]["id"]])
    plan = S.site_plan(b, b["levels"], outline, "full")
    return {"building": b, "ground_outline": outline, "site": plan, "outlines": {lv["id"]: outline for lv in b["levels"]}}


def test_threshold_is_named_and_pinned():
    import yaml
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["exterior_sun"]["sun_to_main_facade_deg"] == E.BUILTIN["sun_to_main_facade_deg"] == E.SUN_TO_MAIN_FACADE_DEG == 45.0


@pytest.mark.parametrize("axis_x", [True, False])
def test_no_north_no_entrance_the_sun_lights_the_main_facade(axis_x):
    b = _with_windows(axis_x)
    prep = _prep(b)
    main = B.main_facade_of(prep)
    assert main["axis"] == ("+x" if axis_x else "-y") and "most outside openings" in main["source"]
    style, rule = B.sun_from_main_facade({"lighting": {"sun_azimuth_deg": 210.0, "sun_elevation_deg": 35.0}}, main, b)
    assert rule and "no north arrow" in rule["reason"]
    sun = B.exterior_sun_of(style, b)
    v = E.sun_vector(sun)
    dot = v[0] * main["direction"][0] + v[1] * main["direction"][1]
    assert dot > 0.0                                                    # the sun is on the main facade's side: it is lit
    assert math.degrees(math.acos(dot / math.hypot(v[0], v[1]))) == pytest.approx(E.SUN_TO_MAIN_FACADE_DEG, abs=1e-3)


def test_a_drawn_north_keeps_the_sun_and_the_views_follow_it():
    b = _with_windows(True)
    b["site"]["north_deg"] = {"value": 0.0, "method": "vector"}
    main = B.main_facade_of(_prep(b))
    base = {"lighting": {"sun_azimuth_deg": 210.0, "sun_elevation_deg": 35.0}}
    style, rule = B.sun_from_main_facade(base, main, b)
    assert rule is None and style is base
    m, plan = _model(b)
    sun = B.exterior_sun_of(style, b)
    plans, _d = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=sun, main=main)
    assert all(p["sun"]["offset_deg"] > E.SUN_MIN_OFFSET_DEG for p in plans if p["view"] in ("corner", "aerial"))


def test_main_facade_of_is_one_decision():
    b = _with_windows(True)
    prep = _prep(b)
    assert prep.get("main_facade") is None
    got = B.main_facade_of(prep)
    ref = S.main_facade(b, b["levels"], prep["site"]["terrain"], prep["ground_outline"], prep["outlines"])
    assert got == ref and prep["main_facade"] is got                    # stored: the second read is the same record
    other = {"axis": "+y", "direction": S.AXES["+y"], "source": "prepare", "opening_ids": []}
    prep["main_facade"] = other
    assert B.main_facade_of(prep) is other                              # what prepare stored wins
    assert B.main_facade_of({"building": b}) is None                    # nothing to decide from


def test_the_views_take_the_main_facade_the_build_gives():
    b = _box()
    m, plan = _model(b)
    ours = S.main_facade(b, b["levels"], m.terrain, m.outline)
    given = {"axis": "+x", "direction": S.AXES["+x"], "source": "given by the build", "opening_ids": []}
    assert ours["axis"] != "+x"
    plans, _d = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=_sun(225.0), main=given)
    front = next(p for p in plans if p["view"] == "frontal")
    assert front["main_facade"] == "+x" and front["side"] == S.side_of(S.AXES["+x"], 0.0, False)
    assert all(p["main_facade"] == "+x" for p in plans if p["view"] == "corner")


@pytest.mark.skipif(not (POD / "real19" / "building_built.json").exists(), reason="the pod run is not here")
def test_real19_sun_and_cameras_agree():
    """Before: the sun was turned off the build's -y and the cameras said +y (frontal view of the shaded back)."""
    import json
    b = json.loads((POD / "real19" / "building_built.json").read_text(encoding="utf-8"))
    brief = json.loads((POD / "real19" / "build_brief.json").read_text(encoding="utf-8"))
    prep = B.prepare(b, "base", brief)
    building = prep["building"]
    levels = sorted(building["levels"], key=lambda lv: float(lv["elevation"]))
    model = E.build_model(building, levels, prep["roof"], prep["site"])
    assert S.main_facade(building, levels, model.terrain, model.outline)["axis"] == "+y"       # the old second decision
    main = B.main_facade_of(prep)
    assert main["axis"] == "-y"
    style, _r = B.sun_from_main_facade({"lighting": {"sun_azimuth_deg": 210.0, "sun_elevation_deg": 35.0}}, main, building)
    sun = B.exterior_sun_of(style, building)
    plot = (prep["site"] or {}).get("plot") or []
    plans, _d = E.plan_exterior(model, building, levels, plot, variant="base", sun=sun, main=main)
    front = next(p for p in plans if p["view"] == "frontal")
    assert front["main_facade"] == "-y" and front["sun"]["status"] == "sunlit"
