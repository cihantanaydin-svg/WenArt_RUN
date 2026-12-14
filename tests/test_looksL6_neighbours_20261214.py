"""CPU tests of looks round L6, part 1 (14 Dec 2026, user: "Terrible renders continues you need to fix them"): the
neighbouring houses are built like houses (wenart/blender/site.py ``neighbour_houses``, ``neighbour_house_parts``,
``neighbour_house_shell``, ``neighbour_house_openings``, ``storey_range``).

Cause: the renders of real13 and real19 (20261214-052813-full) showed grey boxes with black rectangles painted on the walls.
What is pinned: the numbers are the ``neighbour_houses:`` block of defaults.yaml; a street of a four-storey block has
neighbours of 2 to 5 storeys, a street of one or two storeys keeps 1 to 2; the type follows the storeys and falls back to the
next smaller one where the plot is too small (and says so); every house is ``inferred`` and logged with its type; a house gets
real windows (reveal, frame, glass, sill, lintel), a door with a frame, canopy and step, a plinth, and a roof with eaves,
fascia and ridge (gable) or parapet and coping (flat); the skin is closed (volume); the colours come from the style family's
palette one after the other, the cladding and the roof from the climate and the family; every slug is one the assets stage
fetches. Pure Python, no Blender."""
import json
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from wenart.blender import exterior as E
from wenart.blender import facade as FA
from wenart.blender import site as S
from wenart.style import vocabulary as V

ROOT = Path(__file__).resolve().parents[1]
FLAT = {"kind": "flat", "z": {k: 0.0 for k in S.AXES}}
OURS = [(0, 0), (15, 0), (15, 12), (0, 12)]


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


PLOT = _rect(-6, -4, 25, 36)


def _neighbours():
    drive = {"id": "drive", "kind": "parking", "polygon": [(19, -4), (24, -4), (24, 35), (-1, 35), (-1, 30), (19, 30)]}
    return S.outside_roads([drive], PLOT, _rect(-60, -60, 90, 100), OURS)["neighbours"]


def _street(own, **kw):
    return S.neighbour_houses(_neighbours(), FLAT, keep_out=[PLOT, OURS], own_storeys=own, **kw)


def _volume(v, f):
    vol = 0.0
    for face in f:
        p0 = np.asarray(v[face[0]])
        for k in range(1, len(face) - 1):
            vol += float(np.dot(p0, np.cross(np.asarray(v[face[k]]), np.asarray(v[face[k + 1]])))) / 6.0
    return vol


def test_the_numbers_are_the_defaults_blocks():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["neighbour_houses"] == json.loads(json.dumps(S.NEIGHBOUR_HOUSES))
    assert set(S.NEIGHBOUR_HOUSES["types"]) == {"detached", "block_two", "apartment"}
    assert data["neighbour_houses"]["type_order"] == S.NEIGHBOUR_TYPE_ORDER      # the fall-back order is a named number too
    assert S.NEIGHBOUR_TYPE_ORDER["apartment"] == ["apartment", "block_two", "detached"]


def test_storeys_follow_our_building():
    assert S.storey_range(4) == (2, 5)                     # the brief: a four-storey block has neighbours of 2 to 5
    assert S.storey_range(3) == (2, 4) and S.storey_range(5) == (3, 6) and S.storey_range(9) == (5, 6)
    assert S.storey_range(1) == S.storey_range(2) == S.storey_range(None) == (1, 2)
    levels = [{"id": f"L{k}", "elevation": 3.0 * k, "ceiling_height": 2.7} for k in range(4)]
    assert S.own_storeys_of(levels, 0.0) == 4              # 11.7 m over 2.9 m
    assert S.own_storeys_of([], 0.0) == 1
    assert [S.neighbour_type_for(s, k, 4) for s, k in ((5, 0), (3, 1), (2, 0), (2, 1), (1, 0))] == \
        ["apartment", "apartment", "block_two", "detached", "detached"]
    assert S.neighbour_type_for(2, 0, 2) == "detached"     # a street of low houses has no block


def test_a_street_of_a_four_storey_block_has_neighbours_of_two_to_five_storeys():
    res = _street(4, climate="temperate", family="modern")
    houses = res["houses"]
    assert len(houses) >= 6 and res["storey_range"] == [2, 5] and res["own_storeys"] == 4
    assert {h["storeys"] for h in houses} <= {2, 3, 4, 5} and len({h["storeys"] for h in houses}) >= 3
    for h in houses:
        assert h["type"] == S.neighbour_type_for(h["storeys"], int(h["id"].split("_")[1]) - 1, 4)
        assert h["inferred"] is True and h["source"] == "inferred" and h["context"] is True
        assert h["type"] in h["reason"] or S.NEIGHBOUR_HOUSES["types"][h["type"]]["label"] in h["reason"]
        assert "inferred" in h["reason"] and "storeys" in h["type_reason"] and "4 storeys" in h["type_reason"]
        tc = S.NEIGHBOUR_HOUSES["types"][h["type"]]
        assert tc["storeys"][0] <= h["storeys"] <= tc["storeys"][1]
        assert tc["width_m"][0] - 1e-6 <= h["width_m"] <= tc["width_m"][1] + 1e-6
        assert tc["depth_m"][0] - 1e-6 <= h["depth_m"] <= tc["depth_m"][1] + 1e-6
        assert (h["roof"] == "gable") == (h["pitch_deg"] is not None) and h["roof"] in tc["roofs"]
    assert {"apartment", "block_two"} <= {h["type"] for h in houses}
    assert all(h["roof"] == "flat" for h in houses if h["type"] == "apartment")
    assert S.neighbour_houses(_neighbours(), FLAT, keep_out=[PLOT, OURS], own_storeys=4, climate="temperate",
                              family="modern") == res                                          # deterministic


def test_a_street_of_low_houses_has_detached_houses_of_one_or_two_storeys():
    houses = _street(2)["houses"]
    assert houses and {h["type"] for h in houses} == {"detached"} and {h["storeys"] for h in houses} <= {1, 2}
    assert {h["roof"] for h in houses} == {"gable", "flat"}
    assert any(h["chimney"] for h in houses if h["roof"] == "gable") and not any(h["chimney"] for h in houses
                                                                                if h["roof"] == "flat")
    unknown = _street(None)
    assert unknown["storey_range"] == [1, 2] and "not known" in unknown["houses"][0]["type_reason"]


def test_a_plot_too_small_for_the_type_gets_the_next_smaller_one_and_says_so():
    plot = {"id": "nb_small", "polygon": _rect(40, 0, 57, 26), "fence": []}       # 17 m wide: no room for a block
    res = S.neighbour_houses([plot], FLAT, keep_out=[OURS], own_storeys=4)
    (h,) = res["houses"]
    assert h["type"] == "detached" and h["storeys"] == 2
    assert h["type_reason"].startswith("wanted ") and " storeys (street range 2-5; our building has 4 storeys" in h["type_reason"]
    assert "an apartment block does not fit this plot (" in h["type_reason"] and "a a" not in h["type_reason"]
    assert "a detached house of 2 storeys (its most) is built" in h["type_reason"]     # clamped to the type, said so
    wide = {"id": "nb_wide", "polygon": _rect(40, 0, 72, 30), "fence": []}
    (h2,) = S.neighbour_houses([wide], FLAT, keep_out=[OURS], own_storeys=4)["houses"]
    assert h2["type"] == "apartment" and h2["storeys"] == 4 and "does not fit" not in h2["type_reason"]


def test_openings_are_real_windows_with_reveal_frame_glass_sill_and_lintel():
    c = S.NEIGHBOUR_HOUSES
    for h in _street(4, climate="temperate", family="modern")["houses"][:3] + _street(2)["houses"][:3]:
        ops = S.neighbour_house_openings(h)
        windows = [o for o in ops if o["kind"] == "window"]
        doors = [o for o in ops if o["kind"] == "door"]
        assert len(doors) == 1 and doors[0]["wall"] == 0 and len(windows) >= 4 * h["storeys"]
        tc = c["types"][h["type"]]
        for o in windows:
            assert o["a1"] - o["a0"] == pytest.approx(tc["window_m"][0]) and o["z1"] - o["z0"] == pytest.approx(tc["window_m"][1])
            assert o["z1"] + c["lintel_h_m"] <= h["eave_z"] + 1e-6
        v, f, slots = S.neighbour_house_parts(h)
        n_glass = slots.count("glass")
        assert n_glass == len(windows)                                   # one pane per window
        assert slots.count("window_back") == len(ops)                    # one dark back in every reveal (windows and the door)
        assert slots.count("window") >= 24 * len(windows)               # the frame bars (4-5 boxes of 6 faces)
        assert slots.count("trim") >= 12 * len(windows)                 # a sill and a lintel (2 boxes of 6 faces) each
        assert slots.count("door") == 6 and slots.count("plinth") == 4 * 6 + 6 + 1   # the leaf; four strips, the step, the threshold face
        # the glass stands in the reveal: behind the wall plane by reveal - frame_d/2, on the front wall
        u, n, o = (np.asarray(h["axes"][k]) for k in ("u", "n", "origin"))
        depth_in = []
        for face, slot in zip(f, slots):
            if slot != "glass":
                continue
            pts = np.asarray([v[i][:2] for i in face])
            t = float(((pts.mean(axis=0) - o) @ n))
            s = float(((pts.mean(axis=0) - o) @ u))
            if abs(t - (c["reveal_m"] - c["frame_d_m"] / 2.0)) < 1e-6 and abs(s) < h["width_m"] / 2.0:
                depth_in.append(t)
        front = [w for w in windows if w["wall"] == 0]
        assert len(depth_in) == len(front) > 0
        # the glass is a hole in the wall: no wall face covers a window's centre in the wall plane
        for o_ in windows[:3]:
            assert not _covered(h, o_)


def _covered(h, op):
    """Whether a ``facade`` face of the house lies in the wall plane of ``op`` and covers the window's centre."""
    v, f, slots = S.neighbour_house_parts(h)
    world, w, d, base, eave, ground = S._house_frame(h)
    corners = ((-w / 2, 0.0), (w / 2, 0.0), (w / 2, d), (-w / 2, d))
    (s0, t0), (s1, t1) = corners[op["wall"]], corners[(op["wall"] + 1) % 4]
    p0, p1 = np.asarray(world(s0, t0)), np.asarray(world(s1, t1))
    length = float(np.linalg.norm(p1 - p0))
    e = (p1 - p0) / length
    m = np.array([e[1], -e[0]])
    centre = p0 + e * (op["a0"] + op["a1"]) / 2.0
    cz = (op["z0"] + op["z1"]) / 2.0
    for face, slot in zip(f, slots):
        if slot != "facade" or len(face) != 4:
            continue
        pts = np.asarray([v[i] for i in face])
        if not np.allclose((pts[:, :2] - p0) @ m, 0.0, atol=1e-6):        # in the wall plane
            continue
        a = (pts[:, :2] - p0) @ e
        if a.min() - 1e-6 <= (centre - p0) @ e <= a.max() + 1e-6 and pts[:, 2].min() - 1e-6 <= cz <= pts[:, 2].max() + 1e-6:
            return True
    return False


def test_wall_panels_tile_the_wall_without_the_holes():
    holes = [(1.0, 2.2, 0.9, 2.3), (4.0, 5.2, 0.9, 2.3), (2.5, 3.5, 0.0, 2.1)]
    panels = S._wall_panels(8.0, 0.0, 3.0, holes)
    area = sum((a1 - a0) * (zb - za) for a0, a1, za, zb in panels)
    assert area == pytest.approx(8.0 * 3.0 - sum((h[1] - h[0]) * (h[3] - h[2]) for h in holes))
    for a0, a1, za, zb in panels:                                       # no panel covers a hole
        for h in holes:
            assert a1 <= h[0] + 1e-9 or a0 >= h[1] - 1e-9 or zb <= h[2] + 1e-9 or za >= h[3] - 1e-9
    assert S._wall_panels(5.0, 0.0, 3.0, []) == [(0.0, 5.0, 0.0, 3.0)]


def test_house_skin_is_closed_and_the_roofs_have_their_details():
    kinds = set()
    for h in _street(4, climate="temperate", family="modern")["houses"] + _street(2)["houses"]:
        v, f, slots = S.neighbour_house_parts(h)
        zs = [p[2] for p in v]
        assert min(zs) == pytest.approx(h["base_z"], abs=1e-4) and max(zs) == pytest.approx(h["top_z"], abs=1e-4)
        body = h["width_m"] * h["depth_m"] * (h["eave_z"] - h["base_z"])
        assert _volume(v, f) > body * 0.98                              # closed and wound outwards (the roof adds)
        sv, sf, sslots = S.neighbour_house_shell(h)                      # the planner's plain massing: same outline and top
        assert max(p[2] for p in sv) <= h["top_z"] + 1e-6 and min(p[2] for p in sv) == pytest.approx(h["base_z"], abs=1e-4)
        assert set(sslots) <= {"facade", "roof", "flat_roof"} and len(sf) < len(f) / 10
        assert _volume(sv, sf) > body * 0.98
        if h["roof"] == "gable":
            assert "roof" in slots and slots.count("trim") > 12 * len(S.neighbour_house_openings(h))   # + fascia, cap
            assert ("chimney" in slots) == bool(h["chimney"])
        else:
            assert "flat_roof" in slots and "facade" in slots and "chimney" not in slots
        kinds.add((h["type"], h["roof"]))
    assert {("apartment", "flat"), ("block_two", "gable"), ("detached", "gable"), ("detached", "flat")} <= kinds


def test_a_gable_roof_has_eaves_and_the_apartment_block_a_parapet_with_coping_and_a_stair_head():
    c = S.NEIGHBOUR_HOUSES
    street = _street(4, climate="temperate", family="modern")["houses"]
    gable = next(h for h in street if h["roof"] == "gable")
    v, f, slots = S.neighbour_house_parts(gable)
    xs = [p for p, s in zip(f, slots) if s == "roof"]
    world, w, d, base, eave, _g = S._house_frame(gable)
    u, n, o = (np.asarray(gable["axes"][k]) for k in ("u", "n", "origin"))
    t_all = [float((np.asarray(v[i][:2]) - o) @ n) for face in xs for i in face]
    assert min(t_all) == pytest.approx(-c["eave_m"], abs=1e-6) and max(t_all) == pytest.approx(d + c["eave_m"], abs=1e-6)
    apt = next(h for h in street if h["type"] == "apartment")
    assert apt["stair_head"] and apt["roof"] == "flat"
    v, f, slots = S.neighbour_house_parts(apt)
    zs_trim = [v[i][2] for face, s in zip(f, slots) if s == "trim" for i in face]
    tc = c["types"]["apartment"]
    assert any(abs(z - (apt["eave_z"] + tc["parapet_m"] + c["coping_t_m"])) < 1e-6 for z in zs_trim)      # the coping
    assert max(p[2] for p in v) == pytest.approx(apt["eave_z"] + c["stair_head_m"][2] + c["coping_t_m"], abs=1e-4)


def test_colours_roofs_and_cladding_follow_the_family_and_the_climate():
    schemes = FA.FACADE_SCHEMES
    pal = S.NEIGHBOUR_HOUSES["palettes"]
    assert set(pal) == set(schemes)
    for fam, sch in schemes.items():
        assert pal[fam][0] == sch["main"][1], fam                       # the family's own facade colour first
    modern = _street(4, climate="temperate", family="modern")["houses"]
    assert len({h["facade"]["colour"] for h in modern}) >= 3 and {h["facade"]["colour"] for h in modern} <= set(pal["modern"])
    assert {h["roof_look"]["material"] for h in modern if h["roof"] == "gable"} <= set(S.NEIGHBOUR_HOUSES["family_roofs"]["modern"])
    med = _street(2, climate="mediterranean", family="mediterranean")["houses"]
    assert {h["roof_look"]["material"] for h in med if h["roof"] == "gable"} == {"clay_tiles"}
    assert {h["facade"]["material"] for h in med} == {"render"} and {h["window"]["material"] for h in med} == {"pvc_white"}
    temperate = _street(2, climate="temperate")["houses"]
    assert {h["facade"]["material"] for h in temperate} >= {"render"}
    for h in modern + med + temperate:
        assert (h["facade"]["colour"] is not None) == (h["facade"]["material"] == "render")
    slugs = {s for s, _p in S.neighbour_house_slugs()}
    for h in modern + med + temperate:
        for field in ("facade", "roof_look", "window", "trim", "plinth", "door", "chimney_look"):
            assert h[field]["material"] in slugs, (field, h[field])
    for slug in slugs:
        assert slug in V.MATERIALS or slug in V.FURNITURE_MATERIALS, slug
    assert slugs <= {s for s, _p in E.build_finish_slugs({})}


def test_every_look_has_a_material_and_the_glass_is_the_builds_glass():
    houses = _street(4, climate="temperate", family="modern")["houses"]
    looks = S.neighbour_house_looks(houses)
    keys = [k for k, _ in looks]
    assert keys[:7] == ["render|off white", "concrete_exposed|", "aluminium_anthracite|", "lacquer_dark|", "render|white",
                        "wood_oak_natural|", "brick_red|"]          # the fixed street: facade, roof, frames, dark back, trim, door, chimney
    assert len(keys) == len(set(keys)) and not any(k.startswith("glass|") for k in keys)
    for h in houses:
        assert h["glass"]["material"] == "glass"


def test_the_exterior_model_takes_the_plain_massing_and_the_fence_label():
    res = S.neighbour_houses(_neighbours(), FLAT, keep_out=[PLOT, OURS], own_storeys=4)
    roads = S.outside_roads([{"id": "drive", "kind": "parking",
                              "polygon": [(19, -4), (24, -4), (24, 35), (-1, 35), (-1, 30), (19, 30)]}], PLOT,
                            _rect(-60, -60, 90, 100), OURS)
    plan = {"terrain": FLAT, "extent": _rect(-60, -60, 90, 100), "outline": OURS, "copy_holes": [], "plot_walls": [],
            "inferred": {}, "platforms": [], "hedges": [], "trees": [], "neighbour_houses": res,
            "neighbours": roads["neighbours"]}
    m = E.build_model({"walls": []}, [], None, plan)
    codes = set(m.labels)
    assert E.LABELS["neighbour"] in codes and E.LABELS["neighbour_fence"] in codes
    assert E.LABELS["plot_wall"] not in codes                           # a neighbour's fence is no plot wall any more
    tris = sum(len(face) - 2 for h in res["houses"] for face in S.neighbour_house_shell(h)[1])
    assert m.labels.count(E.LABELS["neighbour"]) == tris                # the model holds the plain massing (cheap casts)
    detail = sum(len(face) - 2 for h in res["houses"] for face in S.neighbour_house_parts(h)[1])
    assert tris < detail / 10


def test_the_dark_back_behind_the_glass_is_never_the_white_frame_look():
    """Review 1 of round L6: the back took the frame material, so a family with white PVC frames got blank white windows."""
    for family in ("scandinavian", "classic", "rustic", "mediterranean"):
        houses = _street(4, climate="temperate", family=family)["houses"]
        assert all(h["window"]["material"] == "pvc_white" for h in houses)
        for h in houses:
            assert h["window_back"] == {"material": "lacquer_dark", "colour": None}
        looks = dict(S.neighbour_house_looks(houses))
        assert "lacquer_dark|" in looks and "pvc_white|" in looks
        slots = S.neighbour_house_parts(houses[0])[2]
        assert "window_back" in slots
        slot_looks = S.neighbour_slot_looks(houses[0])
        assert slot_looks["window"]["material"] == "pvc_white" and slot_looks["window_back"]["material"] == "lacquer_dark"
        assert set(slots) - {"glass"} <= set(slot_looks)                  # every slot of the parts has a look
    assert ("lacquer_dark", "neighbour_window_back") in S.neighbour_house_slugs()


def test_the_plinth_is_four_strips_outside_the_walls_and_no_face_lies_in_the_door_reveal_floor():
    """Review 1 of round L6: the plinth prism's top covered the footprint and was coplanar with the door's reveal floor."""
    c = S.NEIGHBOUR_HOUSES
    h = _street(4)["houses"][0]
    v, f, slots = S.neighbour_house_parts(h)
    world_pts = np.asarray([(x, y) for x, y, _z in v])
    u, n, o = (np.asarray(h["axes"][k]) for k in ("u", "n", "origin"))
    top = h["ground_z"] + c["plinth_m"]
    for face, slot in zip(f, slots):
        zs = [v[i][2] for i in face]
        if slot != "plinth" or max(zs) - min(zs) > 1e-9 or abs(zs[0] - top) > 1e-9:
            continue
        k = c["plinth_inset_m"] + 1e-6                   # a strip reaches plinth_inset_m into the wall line, no more
        inside = [abs(float((world_pts[i] - o) @ u)) < h["width_m"] / 2 - k and
                  k < float((world_pts[i] - o) @ n) < h["depth_m"] - k for i in face]
        if any(inside):                                 # only the door's threshold lies in the wall's depth, and no wider than the door
            assert len(face) == 4
            ss = [float((world_pts[i] - o) @ u) for i in face]
            assert max(ss) - min(ss) == pytest.approx(c["door_m"][0])
    door = [op for op in S.neighbour_house_openings(h) if op["kind"] == "door"][0]
    floors = [face for face, slot in zip(f, slots) if all(abs(v[i][2] - door["z0"]) < 1e-9 for i in face) and slot == "facade"]
    assert floors == []                                 # the door's reveal floor is the plinth look, nothing coplanar of another look


def test_the_object_is_hidden_from_the_rays_the_house_records_carry_not_from_a_second_list(monkeypatch):
    """Review 2 of round L6 (N5): ``build_neighbour_houses`` hid ``NEIGHBOUR_HOUSES["hidden_rays"]`` while each house record
    carried the list of the cfg it was made with; the record and the object could differ. Now the object is hidden from the
    union of the records' lists (the module's list when no house carries one), and the build record lists what was hidden."""
    import sys
    import types

    cfg = dict(S.NEIGHBOUR_HOUSES, hidden_rays=["visible_volume_scatter", "visible_glossy"])
    houses = S.neighbour_houses(_neighbours(), FLAT, keep_out=[PLOT, OURS], own_storeys=4, cfg=cfg)["houses"]
    assert houses and all(h["hidden_rays"] == ["visible_volume_scatter", "visible_glossy"] for h in houses)
    assert S.neighbour_hidden_rays(houses) == ["visible_volume_scatter", "visible_glossy"]
    assert S.neighbour_hidden_rays([dict(houses[0], hidden_rays=["visible_glossy"]), dict(houses[0])]) == \
        ["visible_glossy", "visible_volume_scatter"]
    assert S.neighbour_hidden_rays([{"id": "x"}]) == list(S.NEIGHBOUR_HOUSES["hidden_rays"])
    # review 3 (P3): records that all carry an empty list mean "hide from nothing", not the module list
    assert S.neighbour_hidden_rays([dict(houses[0], hidden_rays=[]), dict(houses[0], hidden_rays=[])]) == []
    assert S.neighbour_hidden_rays([dict(houses[0], hidden_rays=[]), dict(houses[0])]) == ["visible_volume_scatter", "visible_glossy"]

    class Ob(dict):
        visible_volume_scatter = True
        visible_glossy = True
        visible_shadow = True
        name = S.NEIGHBOUR_HOUSES_NAME

    stub = types.SimpleNamespace(new_mesh_object=lambda *a, **k: Ob())
    monkeypatch.setitem(sys.modules, "wenart.blender.common", stub)
    import wenart.blender as pkg
    monkeypatch.setattr(pkg, "common", stub, raising=False)
    looks = S.neighbour_house_looks(houses)
    rec = S.build_neighbour_houses(houses, None, lambda look: look, lambda *a, **k: None, glass=object())
    assert rec["built"], rec.get("error")
    assert rec["hidden_rays"] == ["visible_volume_scatter", "visible_glossy"] and looks
