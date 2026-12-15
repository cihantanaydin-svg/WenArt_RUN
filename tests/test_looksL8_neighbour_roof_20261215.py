"""CPU tests of looks round L8, cause 3 (15 Dec 2026): the roof of an inferred neighbouring house follows its context
(wenart/blender/site.py ``neighbour_roof_context``, ``neighbour_houses(roof_context=...)``, ``_hip_solid``).

Cause (review D19, question B): the neighbour house of the 14 Dec frames had a gable or flat roof from a per-type list, whatever
the project building's roof was (a hipped tile roof). Rule: the house takes the project building's roof type when it is drawn
or decided (the S8 ``roof.decision``); when that is a vault, a shed or no roof at all it takes the region's convention (S8
``roof_default_by_region``); the covering is of the same material family; a hip roof is built with the S8 hip planes
(``roof._rect_planes``, ``roof.roof_solid``) over the footprint, with eaves, soffit and fascia; a vault is never copied; the
windows with glass are those of looks round L6. Pure Python, no Blender."""
import copy
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from wenart.blender import site as S
from wenart.blender.complete import roofs as CR

ROOT = Path(__file__).resolve().parents[1]
FLAT = {"kind": "flat", "z": {k: 0.0 for k in S.AXES}}
OURS = [(0, 0), (15, 0), (15, 12), (0, 12)]


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


PLOT = _rect(-6, -4, 25, 36)


def _neighbours():
    drive = {"id": "drive", "kind": "parking", "polygon": [(19, -4), (24, -4), (24, 35), (-1, 35), (-1, 30), (19, 30)]}
    return S.outside_roads([drive], PLOT, _rect(-60, -60, 90, 100), OURS)["neighbours"]


def _street(own, ctx, **kw):
    return S.neighbour_houses(_neighbours(), FLAT, keep_out=[PLOT, OURS], own_storeys=own, roof_context=ctx, **kw)


def _roof(typ, chosen="section", inferred=True, **kw):
    return dict({"type": typ, "inferred": inferred, "decision": {"order": [], "chosen": chosen, "reason": "x"},
                 "pitches_deg": [{"value": 25.0}], "covering": "clay tiles"}, **kw)


def _volume(v, f):
    vol = 0.0
    for face in f:
        p0 = np.asarray(v[face[0]])
        for k in range(1, len(face) - 1):
            vol += float(np.dot(p0, np.cross(np.asarray(v[face[k]]), np.asarray(v[face[k + 1]])))) / 6.0
    return vol


def test_the_new_numbers_are_the_defaults_block():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["neighbour_houses"]
    for key in ("roof_context_on", "roof_context_types", "roof_context_pitch_deg", "metal_roofs"):
        assert data[key] == json.loads(json.dumps(S.NEIGHBOUR_HOUSES[key]))


def test_a_decided_hip_roof_gives_hip_houses_that_say_where_the_roof_came_from():
    ctx = S.neighbour_roof_context({"roof": _roof("hip"), "rooms": []})
    assert ctx["type"] == "hip" and ctx["from"] == "decided" and ctx["pitch_deg"] == 25.0
    houses = _street(2, ctx)["houses"]
    assert houses
    for h in houses:
        assert h["roof"] == "hip" and h["roof_type"] == "hip" and h["roof_source"] == "context"
        assert h["roof_context"]["from"] == "decided" and h["pitch_deg"] == 25.0 and h["chimney"] is None
        assert "hip roof" in h["reason"] and h["roof_look"]["material"] in ("clay_tiles", "concrete_tiles", "slate")


def test_a_drawn_roof_is_copied_a_drawn_flat_roof_gives_flat_houses_with_the_apartment_stair_head():
    ctx = S.neighbour_roof_context({"roof": {"type": "flat", "inferred": False}, "rooms": []})
    assert ctx["type"] == "flat" and ctx["from"] == "drawn" and ctx["pitch_deg"] is None
    houses = _street(4, ctx)["houses"]
    assert {h["roof"] for h in houses} == {"flat"} and all(h["pitch_deg"] is None for h in houses)
    assert any(h["stair_head"] for h in houses if h["type"] == "apartment")
    assert all(h["roof_look"]["material"] == S.NEIGHBOUR_HOUSES["flat_roof"] for h in houses)


def test_a_vault_is_never_copied_the_region_convention_is_taken_and_says_so():
    p = copy.deepcopy(CR.roof_params())
    p["roof_default_by_region"]["default"]["type"] = "gable"          # a convention that differs from the hip default
    ctx = S.neighbour_roof_context({"roof": _roof("vault"), "rooms": []}, params=p)
    assert ctx["type"] == "gable" and ctx["from"] == "region_default" and "vault" in ctx["reason"]
    assert "not copied" in ctx["reason"] and ctx["region"] == "default"
    houses = _street(2, ctx)["houses"]
    assert {h["roof"] for h in houses} == {"gable"} and all(h["roof_source"] == "context" for h in houses)
    assert all(h["roof_context"]["from"] == "region_default" for h in houses)
    # with the shipped S8 convention (a hipped roof) a vault, a shed and no roof at all give hip
    for roof in (_roof("vault"), _roof("shed"), _roof("mansard"), None):
        got = S.neighbour_roof_context({"roof": roof, "rooms": []})
        assert got["type"] == "hip" and got["from"] == "region_default" and got["pitch_deg"] == pytest.approx(16.7, abs=0.1)


def test_the_region_default_of_the_drawings_language_decides_the_covering():
    rooms = [{"label": "salon"}, {"label": "mutfak"}, {"label": "yatak odasi"}]
    ctx = S.neighbour_roof_context({"roof": None, "rooms": rooms})
    assert ctx["region"] == "tr" and ctx["from"] == "region_default" and ctx["covering_convention"] == "clay_tiles"
    assert S._roof_slugs(["concrete_tiles", "clay_tiles", "slate"], ctx, S.NEIGHBOUR_HOUSES)[0] == "clay_tiles"
    assert "standing_seam" not in S._roof_slugs(["standing_seam", "clay_tiles"], ctx, S.NEIGHBOUR_HOUSES)


def test_the_covering_keeps_the_material_family_of_the_project_roof():
    metal = S.neighbour_roof_context({"roof": _roof("gable", covering="standing seam zinc"), "rooms": []})
    assert metal["covering_kind"] == "metal"
    tiled = S.neighbour_roof_context({"roof": _roof("gable", covering="clay tiles"), "rooms": []})
    assert tiled["covering_kind"] == "tiled"
    for ctx, ok in ((metal, lambda m: m == "standing_seam"), (tiled, lambda m: m != "standing_seam")):
        for h in _street(2, ctx, family="modern minimal")["houses"]:             # that family's first look is standing_seam
            assert ok(h["roof_look"]["material"]), (ctx["covering_kind"], h["roof_look"])


def test_without_a_context_the_per_type_roof_list_stays_and_the_record_says_default():
    houses = _street(2, None)["houses"]
    assert {h["roof"] for h in houses} <= {"gable", "flat"} and all(h["roof_source"] == "default" for h in houses)
    assert all(h["roof_context"] is None and h["roof_type"] == h["roof"] for h in houses)
    assert S.neighbour_roof_context({"roof": _roof("hip")}, cfg={"roof_context_on": False}) is None


def test_the_hip_house_is_built_from_the_s8_hip_planes_closed_with_no_gable_triangle():
    ctx = S.neighbour_roof_context({"roof": _roof("hip"), "rooms": []})
    c = S.NEIGHBOUR_HOUSES
    for h in _street(2, ctx)["houses"] + _street(4, ctx)["houses"]:
        v, f, slots = S.neighbour_house_parts(h)
        zs = [p[2] for p in v]
        assert max(zs) == pytest.approx(h["top_z"], abs=1e-4) and min(zs) == pytest.approx(h["base_z"], abs=1e-4)
        tan_p = np.tan(np.radians(h["pitch_deg"]))
        assert h["top_z"] == pytest.approx(h["eave_z"] + min(h["width_m"], h["depth_m"]) / 2.0 * tan_p, abs=1e-3)
        body = h["width_m"] * h["depth_m"] * (h["eave_z"] - h["base_z"])
        assert _volume(v, f) > body * 0.98
        assert "roof" in slots and "chimney" not in slots and "flat_roof" not in slots
        assert "glass" in slots and "window" in slots and "window_back" in slots     # the L6 windows with glass stay
        # no wall face rises over the eaves (a hip roof has no gable triangle)
        assert all(max(v[i][2] for i in face) <= h["eave_z"] + 1e-6 for face, s in zip(f, slots) if s == "facade")
        # the eaves overhang by eave_m: the roof reaches e beyond the footprint along the front normal
        n, o = np.asarray(h["axes"]["n"]), np.asarray(h["axes"]["origin"])
        t_roof = [float((np.asarray(v[i][:2]) - o) @ n) for face, s in zip(f, slots) if s == "roof" for i in face]
        assert min(t_roof) == pytest.approx(-c["eave_m"], abs=1e-3)
        sv, sf, sslots = S.neighbour_house_shell(h)                      # the planner's massing: same outline and top
        assert max(p[2] for p in sv) == pytest.approx(h["top_z"], abs=1e-4) and "flat_roof" not in sslots
        assert _volume(sv, sf) > body * 0.98 and len(sf) < len(f) / 10


def test_resizing_a_hip_house_keeps_its_roof_and_follows_its_top():
    ctx = S.neighbour_roof_context({"roof": _roof("hip"), "rooms": []})
    h = _street(2, ctx)["houses"][0]
    small = S.house_resized(h, FLAT, h["width_m"] * 0.7, h["depth_m"] * 0.7)
    assert small["roof"] == "hip" and small["roof_source"] == "context"
    tan_p = np.tan(np.radians(small["pitch_deg"]))
    assert small["top_z"] == pytest.approx(small["eave_z"] + min(small["width_m"], small["depth_m"]) / 2.0 * tan_p, abs=1e-3)
    assert max(p[2] for p in S.neighbour_house_parts(small)[0]) == pytest.approx(small["top_z"], abs=1e-4)


def test_site_plan_hands_the_building_s_roof_to_the_neighbour_houses():
    from tests.test_looksL3_street_20261213 import house, plan_of

    b = house()
    b["roof"] = _roof("hip")
    houses = plan_of(b)["neighbour_houses"]["houses"]
    assert houses and all(h["roof"] == "hip" and h["roof_source"] == "context" for h in houses)
    assert all(h["roof_context"]["from"] == "decided" for h in houses)
    b2 = house()
    b2["roof"] = _roof("vault")
    again = plan_of(b2)["neighbour_houses"]["houses"]
    assert again and all(h["roof_context"]["from"] == "region_default" for h in again)


def test_the_region_default_s_own_covering_decides_the_material_family():
    # review pass 1, F12: no hard-coded "tiled"
    p = copy.deepcopy(CR.roof_params())
    p["roof_default_by_region"]["default"]["covering"] = "standing_seam"
    ctx = S.neighbour_roof_context({"roof": None, "rooms": []}, params=p)
    assert ctx["from"] == "region_default" and ctx["covering_kind"] == "metal"
    for h in _street(2, ctx, family="modern minimal")["houses"]:
        assert h["roof_look"]["material"] == "standing_seam" or h["roof"] == "flat"
    assert S.neighbour_roof_context({"roof": None, "rooms": []})["covering_kind"] == "tiled"
