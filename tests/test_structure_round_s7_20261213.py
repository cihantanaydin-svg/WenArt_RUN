"""Structure round S7 (13 Dec 2026): a canopy is a roof over its door; an inferred outdoor rectangle stays outside the
building; a door lands on a space only through an outer wall that faces it; a space labelled as not walkable is a roof
surface (real13's diagnosis #4 and #7, tested on generated buildings: no project, layer or style word).

Before: a canopy label ('saçak', 'canopy', 'auvent' ...) was a porch with a floor (a deck, steps, railings), an inferred
rectangle reached into rooms the level's wall outline leaves out so an interior door 'landed' on it, and a terrace
whose label says nobody walks it was built as a walkable platform with a railing and an outside stair (CPU)."""
import copy

import pytest
from shapely.geometry import Polygon

from wenart.blender import outdoor_review as OR
from wenart.blender import site as S
from wenart.ingest import outdoor_checks as OC
from wenart.levels import model as M
from wenart.levels import outdoor as OD
from tests import _levels_fixture as F
from tests.test_outdoor_spaces_20261026 import _area, _box_building, _l_building, _two_levels


def _spaces(n):
    return {s["id"]: s for s in n["site"]["outdoor_spaces"]}


def _canopy(n):
    return next(s for s in n["site"]["outdoor_spaces"] if s["kind"] == "canopy")


# ------------------------------------------------------------------------------------------------ the vocabulary
@pytest.mark.parametrize("label", ["GİRİŞ SAÇAĞI", "Entrance canopy", "Vordach", "Auvent d'entrée", "Marquesina", "Pensilina", "Eaves"])
def test_a_canopy_word_names_a_canopy_in_every_language_never_a_porch_with_a_floor(label):
    sk = OD.space_kind(label)
    assert sk["kind"] == "canopy" and sk["cover"] == "roof" and sk["walkable"]


def test_a_porch_word_stays_a_porch():
    for label in ("SUNDURMA", "Front porch", "Portico"):
        assert OD.space_kind(label)["kind"] == "porch", label


@pytest.mark.parametrize("label", ["GEZİLEMEYEN TERAS", "Non-walkable terrace", "Terrasse nicht begehbar",
                                   "Balcony not accessible", "Terrasse inaccessible", "TERAS gezilemez",
                                   "TERRAZA NO TRANSITABLE", "Terrazza non praticabile"])
def test_a_not_walkable_word_marks_a_terrace_as_not_walkable_in_every_language(label):
    sk = OD.space_kind(label)
    assert sk["kind"] in ("terrace", "balcony") and sk["walkable"] is False and sk["not_walkable_word"], sk


def test_a_plain_terrace_is_walkable():
    assert OD.space_kind("TERAS")["walkable"] is True and OD.space_kind("Roof terrace")["walkable"] is True


# ------------------------------------------------------------------------------------------------ the canopy
def _canopy_building(label="GİRİŞ SAÇAĞI", at=(8.0, -1.0)):
    b = _box_building()                                      # the front door d_front on the south wall at x = 8
    b["site"]["areas"] = [_area(label, at)]
    return b


def test_a_canopy_label_is_a_roof_over_its_door_with_no_floor_deck_or_railing():
    n = M.infer_levels(_canopy_building())
    c = _canopy(n)
    assert c["kind"] == "canopy" and c["roof_only"] and c["walkable"] is False
    assert c["doors"] == [] and c["covers_doors"] == ["d_front"] and c["steps"] is None and not c["elevated"]
    roof = c["roof"]
    ys = [p[1] for p in roof["polygon"]]
    assert max(ys) == pytest.approx(-0.1, abs=0.02)                           # on the wall face
    assert min(ys) == pytest.approx(-0.1 - OD.SPACE["canopy_depth_m"], abs=0.02)   # the named default depth
    xs = [p[0] for p in roof["polygon"]]
    assert max(xs) - min(xs) == pytest.approx(1.0 + 2 * OD.SPACE["canopy_side_m"], abs=0.05)   # the door and a side each
    assert roof["posts"] == [] and c["posts"] == []                           # cantilevered
    # its slab stands over the door's head, not at the floor of its storey
    head = 2.1
    assert roof["top_z"] - roof["thickness"] >= head + OD.SPACE["canopy_head_gap_m"] - 1e-6
    assert c["canopy"]["door"] == "d_front" and "named default" in c["canopy"]["reason"]


def test_the_door_under_a_canopy_has_no_canopy_for_a_landing():
    n = M.infer_levels(_canopy_building())
    ent = {e["door_id"]: e for e in n["site"]["entrances"]}
    assert ent["d_front"].get("onto") is None


def test_a_canopy_label_deeper_in_front_of_its_door_gets_a_deeper_roof():
    n = M.infer_levels(_canopy_building(at=(8.0, -2.4)))
    c = _canopy(n)
    ys = [p[1] for p in c["roof"]["polygon"]]
    assert min(ys) <= -2.4 - 0.1 + 1e-6, "the label's text stands under its canopy"
    assert -0.1 - min(ys) <= OD.SPACE["canopy_depth_max_m"] + 0.02


def test_a_stated_area_gives_the_canopy_its_depth():
    b = _canopy_building()
    b["site"]["areas"] = [_area("CANOPY", (8.0, -1.0), texts=("3,00 m²",))]
    c = _canopy(M.infer_levels(b))
    assert c["area_m2"] == pytest.approx(3.0, rel=0.05)


def test_a_canopy_never_reaches_into_the_building():
    b = _canopy_building()
    n = M.infer_levels(b)
    c = _canopy(n)
    cp = Polygon(c["roof"]["polygon"])
    for r in n["rooms"]:
        assert cp.intersection(Polygon(r["polygon"])).area < 1e-6, r["id"]


def test_a_canopy_label_with_no_outer_door_in_front_of_it_is_refused_with_the_reason():
    b = _box_building()
    b["site"]["areas"] = [_area("CANOPY", (2.0, 12.0))]      # on the north side: no door there
    n = M.infer_levels(b)
    assert not n["site"]["outdoor_spaces"]
    ref = n["site"]["outdoor_spaces_refused"][0]
    assert ref["refused"]["rule"] == OC.CANOPY_RULE and "no outer door" in ref["refused"]["reason"]


def test_a_canopy_label_drawn_again_on_the_storey_above_is_the_same_canopy_seen_from_above():
    b = _two_levels()
    b["site"]["areas"] = [_area("GİRİŞ SAÇAĞI", (8.0, -1.0), level="L0"), _area("GİRİŞ SAÇAĞI", (8.0, -1.0), level="L1")]
    n = M.infer_levels(b)
    assert [s["level_id"] for s in n["site"]["outdoor_spaces"]] == ["L0"]
    ref = n["site"]["outdoor_spaces_refused"]
    assert len(ref) == 1 and ref[0]["level_id"] == "L1" and ref[0]["refused"]["rule"] == OC.CANOPY_RULE


def test_a_canopy_over_the_door_below_sits_at_the_floor_of_the_plan_it_is_drawn_on():
    b = _two_levels()
    b["site"]["areas"] = [_area("GİRİŞ SAÇAĞI", (8.0, -1.0), level="L1")]       # drawn on the first floor's plan only
    n = M.infer_levels(b)
    c = n["site"]["outdoor_spaces"][0]
    assert c["covers_doors"] == ["d_front"] and c["door_level_id"] == "L0" and c["level_id"] == "L1"
    assert c["roof"]["top_z"] == pytest.approx(3.0) and "slab of the plan the label is drawn on" in c["z_source"]


def test_a_canopy_is_a_cover_only_platform_nothing_else_is_built():
    n = M.infer_levels(_canopy_building())
    pfs = S.platforms(n["site"])
    pf = next(p for p in pfs if p["id"] == _canopy(n)["id"])
    assert pf["roof_only"] and pf["steps_edge"] is None and pf["railing_edges"] == [] and pf["edge"] == "none"
    parts = {q["part"] for q in S.platform_parts(pf, {"points": [], "kind": "flat", "z": 0.0})}
    assert parts and parts <= {"roof", "beams", "parapet"}      # a slab and, with nothing under it, a parapet: never a floor, wall, kerb, steps or railing, parts            # no slab, wall, kerb, steps or railing


def test_the_visitor_checks_ask_nothing_of_a_roof_with_no_floor():
    n = M.infer_levels(_canopy_building())
    pfs = S.platforms(n["site"])
    prep = {"site": {"platforms": pfs}}
    findings, _ = OR.review(n, prep)
    assert not [f for f in findings if _canopy(n)["id"] in str(f.get("target"))], findings


# ------------------------------------------------------------------------------------------------ not walkable
def _nonwalk_building():
    b = _l_building(label="NON-WALKABLE TERRACE")
    return b


def test_a_terrace_labelled_as_not_walkable_is_a_roof_surface_with_no_floor_railing_steps_or_door():
    n = M.infer_levels(_nonwalk_building())
    t = n["site"]["outdoor_spaces"][0]
    assert t["kind"] == "terrace" and t["roof_only"] and t["walkable"] is False and t["doors"] == []
    assert t["not_walkable"]["word"] and "not walkable" in t["not_walkable"]["reason"]
    roof = t["roof"]
    assert roof["covering"] == "roof" and roof["posts"] == [] and roof["open_edges"] == []
    assert roof["top_z"] == pytest.approx(t["z"]) and roof["area_m2"] == pytest.approx(t["area_m2"])
    ent = {e["door_id"]: e for e in n["site"]["entrances"]}
    assert ent["d_garden"].get("onto") is None and ent["d_side"].get("onto") is None   # it is nobody's landing
    pf = next(p for p in S.platforms(n["site"]) if p["id"] == t["id"])
    assert pf["roof_only"] and pf["steps_edge"] is None and pf["railing_edges"] == []
    assert {q["part"] for q in S.platform_parts(pf, {"points": [], "kind": "flat", "z": 0.0})} <= {"roof", "beams", "parapet"}


def test_the_same_terrace_without_the_word_is_walkable_with_its_doors_and_steps():
    n = M.infer_levels(_l_building(label="TERAS"))
    t = n["site"]["outdoor_spaces"][0]
    assert not t.get("roof_only") and sorted(t["doors"]) == ["d_garden", "d_side"]


# ------------------------------------------------------------------------------------------------ doors and rectangles
def test_an_interior_door_is_never_the_landing_of_a_space_it_stands_next_to():
    b = _l_building()
    poly = [[6.0, 3.0], [9.0, 3.0], [9.0, 4.6], [6.0, 4.6]]           # beside the inner door d_inner (7.5, 4.0)
    assert "d_inner" not in OC.doors_near(b, "L0", poly)


def test_an_outer_door_facing_the_space_is_its_landing():
    b = _l_building()
    poly = [[0.5, 2.0], [4.9, 2.0], [4.9, 3.9], [0.5, 3.9]]           # south of d_garden (3.0, 4.0) on the outer wall
    assert "d_garden" in OC.doors_near(b, "L0", poly)


def test_an_outer_door_facing_away_from_the_space_is_not_its_landing():
    b = _l_building()
    poly = [[1.0, 4.05], [5.0, 4.05], [5.0, 5.0], [1.0, 5.0]]         # inside the living room, behind d_garden
    assert "d_garden" not in OC.doors_near(b, "L0", poly)


def test_an_inferred_rectangle_never_crosses_a_room_the_wall_outline_leaves_out():
    b = _box_building()
    # a bay room drawn south of the facade, no wall round it: the level's wall outline does not hold it
    b["rooms"].append(F._room("r_bay", [(6.6, -1.6), (9.4, -1.6), (9.4, -0.2), (6.6, -0.2)], "living", label="Salon"))
    b["site"]["areas"] = [_area("VERANDA", (8.0, -2.4), texts=("9,00m²",))]
    n = M.infer_levels(b)
    v = n["site"]["outdoor_spaces"][0]
    assert v["method"].startswith("rectangle")
    bay = Polygon([(6.6, -1.6), (9.4, -1.6), (9.4, -0.2), (6.6, -0.2)])
    assert Polygon(v["polygon"]).intersection(bay).area < 1e-3, "the veranda stays outside the bay room"
    assert v["building_cut"]["cut_m2"] > 0.5 and v["building_cut"]["rule"] == OC.OUTSIDE_RULE


def test_building_cut_is_exact_on_a_generated_case():
    b = F.building()
    sp = Polygon([(4.0, 2.0), (12.0, 2.0), (12.0, 6.0), (4.0, 6.0)])
    cut, rec = OD.building_cut(sp, b, ["L0"], {"L0": [[0, 0], [10, 0], [10, 8], [0, 8]]}, always=True)
    assert rec["kept"] and cut.area == pytest.approx(2.0 * 4.0 - 0.0, abs=1.0) and cut.bounds[0] >= 9.9


def test_the_entrance_kit_adds_no_second_canopy_under_a_drawn_one():
    from wenart.blender import facade as FA

    n = M.infer_levels(_canopy_building())
    lv = n["levels"][0]
    e = {"opening_id": "d_front", "outward": (0.0, -1.0), "centre": (8.0, 0.0), "width": 1.0, "half_t": 0.1}
    face = (8.0, -0.1)
    z, why = FA.canopy_height(e, next(o for o in n["openings"] if o["id"] == "d_front"), lv, 2.1, n, n["levels"], None,
                              face)
    assert z is None and "covers the door already" in why
    plain = M.infer_levels(_box_building())
    z2, _ = FA.canopy_height(e, next(o for o in plain["openings"] if o["id"] == "d_front"), plain["levels"][0], 2.1,
                             plain, plain["levels"], None, face)
    assert z2 is not None, "without a drawn canopy the kit's own canopy stands"
