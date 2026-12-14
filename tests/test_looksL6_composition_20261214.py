"""CPU tests of looks round L6, part 2 (14 Dec 2026, user: "Terrible renders continues you need to fix them"): the composition
of an eye-level exterior view (wenart/blender/exterior.py ``composition_check``, ``_composition_moves``, ``_try``,
``_try_entrance``, ``COMPOSITION``).

Cause: real13's ext_1 and ext_2 (20261214-052813-full) had a neighbour box a third of the frame wide, nearer than the building,
behind a slat fence across the bottom of the picture; the camera stood on the pavement between a neighbour's fence and wall.
What is pinned: the thresholds are the ``exterior_composition:`` block of defaults.yaml (``neighbour_frame_share_max`` 0.15,
``foreground_depth_ratio_min`` 0.6, a fence in the lower band nearer than 10 m); a neighbour house 2 m in front of the camera
filling the frame is rejected with the reason; a neighbour at the far side that frames the building is kept; a near fence
across the lower band is rejected; ``_try`` takes the next candidate when the first breaks the rule, moves the camera along the
facade (and says so) when every candidate breaks it, drops a non-policy view and keeps a policy view with the warning when no
place is clean; an entrance view refuses such a place too. Pure Python, no Blender."""
from pathlib import Path
from types import SimpleNamespace

import math

import numpy as np
import pytest
import yaml

from wenart.blender import exterior as E
from wenart.blender import geom2d

ROOT = Path(__file__).resolve().parents[1]
AIM = (5.0, 0.0, 6.0)
BUILDING = {"walls": [], "openings": []}


def _box(m, x0, y0, x1, y1, z0, z1, label):
    v, f = geom2d.prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)
    m.add_mesh(v, f, label)


def _model(*extra):
    """A 10 x 10 x 12 m building at the origin and the ``extra`` boxes ``(x0, y0, x1, y1, z0, z1, label)``."""
    m = E.ExteriorModel()
    out = [(0, 0), (10, 0), (10, 10), (0, 10)]
    v, f = geom2d.prism(out, 0, 12)
    m.add_mesh(v, f, "building")
    m.prisms.append((out, 0.0, None, 12.0))
    m.outline = out
    m.z_range = (0.0, 12.0)
    for e in extra:
        _box(m, *e)
    return m


def _check(m, pos, lens=26.0):
    rec = E.frame_fixed(pos, AIM, E.building_points(m), lens)
    return E.composition_check(m, pos, rec["target"], lens, rec["shift_y"], AIM)


def test_the_thresholds_are_the_defaults_block_and_named():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["exterior_composition"] == E.COMPOSITION
    c = E.COMPOSITION
    assert c["neighbour_frame_share_max"] == 0.15 and c["foreground_depth_ratio_min"] == 0.6
    assert c["foreground_min_share"] == 0.03 and c["foreground_hide_max"] == 0.05
    assert c["move_budget"] == 16 and c["frontal_move_deg_max"] == 10.0 and c["move_keep_m"] == 4.0
    assert c["ring_budget"] == 24 and c["ring_refine_steps"] == 2 and c["ring_far_m"] == 12.0 and 0.0 in c["ring_angles_deg"]
    assert c["fence_lower_band_clear_m"] == 10.0 and c["move_along_m"][0] == 3.0
    assert E.LABELS["neighbour_fence"] == 8 and "neighbour_fence" in E.SHADOW_SKIP      # a fence casts no shadow, as before


def test_a_neighbour_two_metres_away_filling_the_frame_is_rejected_with_the_reason():
    m = _model((1, -22, 15, -14, 0, 8, "neighbour"))
    c = _check(m, (5.0, -24.0, 1.6))
    assert not c["ok"] and c["share"] > 0.9 and c["fence_share"] == 0.0 and c["house_share"] == c["share"]
    assert c["nearest_centre_m"] == pytest.approx(2.0, abs=0.01)
    assert any("fill" in p and "15%" in p for p in c["problems"])
    assert any("nearer than 60% of the building's" in p and "house" in p for p in c["problems"])
    assert c["score"] > 1.0 and c["why"]


def test_a_neighbour_at_the_far_side_that_frames_the_building_is_kept():
    far = _model((-16, -4, -8, 2, 0, 7, "neighbour"))
    c = _check(far, (5.0, -20.0, 1.6))
    assert c["ok"] and 0.0 < c["share"] < E.COMPOSITION["neighbour_frame_share_max"] and c["nearest_centre_m"] is None
    assert c["building_distance_m"] == pytest.approx(20.0, abs=0.5) and c["why"] is None and c["score"] == 0.0
    # with a short fence beside it, far away in the lower band: still clean
    fenced = _model((-16, -4, -8, 2, 0, 7, "neighbour"), (-16, -9, -6, -8.9, 0, 1.8, "neighbour_fence"))
    assert _check(fenced, (5.0, -20.0, 1.6))["ok"]
    t = E._try(far, BUILDING, [], "ext_1", "corner", [((5.0, -20.0, 1.6), "20 m")], AIM, lens_mm=26.0)
    assert not t.get("dropped") and t["composition"]["ok"] and t["warning"] is None and "moved" not in t["composition"]


def test_a_fence_across_the_lower_band_nearer_than_the_named_distance_is_rejected():
    near = _model((-30, -12, 40, -11.9, 0, 1.8, "neighbour_fence"))          # 8 m from the camera, across the frame
    c = _check(near, (5.0, -20.0, 1.6))
    assert not c["ok"] and c["fence_lower_m"] == pytest.approx(8.0, abs=0.01) and c["fence_lower_share"] >= 0.2
    assert any("fence crosses the lower part of the frame" in p for p in c["problems"])
    short = _model((-30, -12, -22, -11.9, 0, 1.8, "neighbour_fence"))        # a short run far to the left: under the share
    assert _check(short, (5.0, -20.0, 1.6))["fence_lower_share"] < 0.2
    clear = _model((-30, -5, 40, -4.9, 0, 1.8, "neighbour_fence"))           # 15 m away: beyond the named distance
    assert _check(clear, (5.0, -20.0, 1.6))["fence_lower_share"] == 0.0


def test_try_takes_the_next_candidate_when_the_first_breaks_the_rule():
    m = _model((-3, -19, 2, -15, 0, 9, "neighbour"))
    cands = [((6.0, -26.0, 1.6), "26 m"), ((6.0, -22.0, 1.6), "22 m")]
    bad = _check(m, cands[0][0])
    assert not bad["ok"] and "fill" in bad["why"] and E.view_check(m, cands[0][0], [5, 0, 1.6], 26.0, 0.0, AIM)["ok"]
    plan = E._try(m, BUILDING, [], "ext_1", "corner", cands, AIM, lens_mm=26.0)
    assert plan["placement"] == "22 m" and plan["position"][1] == -22.0 and plan["composition"]["ok"]
    assert plan["warning"].startswith("moved: 26 m: the neighbouring houses and fences fill")     # the refusal, in the plan
    assert plan["score"]["tried"] == 2


def test_when_every_candidate_breaks_it_the_camera_moves_along_the_facade_and_the_plan_says_so():
    m = _model((-8, -15, 2, -8, 0, 9, "neighbour"))
    cands = [((6.0, -22.0, 1.6), "22 m")]
    assert not _check(m, cands[0][0])["ok"]
    plan = E._try(m, BUILDING, [], "ext_1", "corner", cands, AIM, lens_mm=26.0)
    assert not plan.get("dropped") and "moved" in plan["composition"] and plan["composition"]["ok"]
    assert "along the facade" in plan["placement"] and "along the facade" in plan["warning"]
    assert "the place first chosen was refused" in plan["warning"] and "fill" in plan["warning"]
    assert plan["position"][0] > 6.0                                      # away from the neighbour on the left
    assert plan["composition"]["share"] <= E.COMPOSITION["neighbour_frame_share_max"]


def test_with_no_clean_place_a_policy_view_is_kept_with_the_warning_and_any_other_is_dropped():
    # a fence line all across the view, near: no place along the facade or in towards the building gets clear of it
    low = _model((-300, -12.0, 300, -11.9, 0, 1.8, "neighbour_fence"))
    cands = [((5.0, -22.0, 1.6), "22 m")]
    assert not _check(low, cands[0][0])["ok"]
    dropped = E._try(low, BUILDING, [], "ext_1", "corner", cands, AIM, lens_mm=26.0)
    assert dropped["dropped"] and "fence crosses the lower part of the frame" in dropped["dropped_reason"]
    kept = E._try(low, BUILDING, [], "ext_6", "frontal", cands, AIM, lens_mm=26.0, keep_best_share=True)
    assert not kept.get("dropped") and kept["composition"]["kept"] is True and not kept["composition"]["ok"]
    assert "kept although the composition is not clean" in kept["warning"] and kept["position"] == [5.0, -22.0, 1.6]
    # the aerial (not level) is never judged
    aerial = E._try(low, BUILDING, [], "ext_5", "aerial", cands, AIM, level_cam=False)
    assert "composition" not in aerial


def test_moves_go_along_the_facade_away_from_the_neighbours_and_in_towards_the_building():
    moves = E._composition_moves((5.0, -30.0, 1.6), AIM, {"side": -1})
    along = [(p, h) for p, h in moves if "along the facade" in h]
    inward = [(p, h) for p, h in moves if "in towards the building" in h]
    assert len(along) == 2 * len(E.COMPOSITION["move_along_m"]) and len(inward) == len(E.COMPOSITION["move_in_m"])
    (p0, h0), (p1, _h1) = along[0], along[1]
    assert p0[0] > 5.0 > p1[0] and abs(p0[0] - 5.0) == pytest.approx(3.0, abs=1e-6) and "right" in h0   # offenders left: go right
    assert all(p[1] == -30.0 for p, _ in along) and all(p[2] == 1.6 for p, _ in moves)
    assert [round(-30.0 - p[1], 3) for p, _ in inward] == [-s for s in E.COMPOSITION["move_in_m"]]
    flipped = E._composition_moves((5.0, -30.0, 1.6), AIM, {"side": 1})
    assert flipped[0][0][0] < 5.0
    assert E._composition_moves((5.0, 0.0, 1.6), AIM, {"side": 1}) == []          # standing on the aim: no move


def test_an_entrance_view_refuses_a_place_that_breaks_the_rule(monkeypatch):
    monkeypatch.setattr(E, "facade_points", lambda model: np.zeros((1, 3)))
    monkeypatch.setattr(E, "entrance_frame", lambda pos, aim, pts, lens: {
        "lens_mm": lens, "shift_y": 0.0, "target": [aim[0], aim[1], pos[2]], "warning": None, "fill": None, "fits": None})
    monkeypatch.setattr(E, "view_check", lambda model, pos, *a: dict(ok=True, why=None, building_share=0.5, blocked=0.0,
                                                                       aim_visible=True))
    monkeypatch.setattr(E, "visible_openings", lambda model, b, lv, pos, tgt, lens, s: ["d1"])
    monkeypatch.setattr(E, "sky_share", lambda model, pos, tgt, lens, s=0.0: 0.2)
    bad = {"ok": False, "why": "the neighbouring houses and fences fill 40% of the frame (> 15%)", "score": 1.7}
    monkeypatch.setattr(E, "composition_check", lambda model, pos, *a: dict(bad) if pos[0] == 8.0 else
                        {"ok": True, "why": None, "score": 0.0})
    model = SimpleNamespace(inside=lambda pos: None)
    cands = [((8.0, -8.0, 1.6), "8.0 m"), ((10.0, -10.0, 1.6), "10.0 m")]
    plan = E._try_entrance(model, {}, [], "ext_7", cands, (0.0, 0.0, 1.2), "d1")
    assert plan["position"] == [10.0, -10.0, 1.6] and "fill 40%" in plan["warning"] and plan["composition"]["ok"]
    monkeypatch.setattr(E, "composition_check", lambda model, pos, *a: dict(bad, score=2.0 if pos[0] == 8.0 else 1.0))
    plan = E._try_entrance(model, {}, [], "ext_7", cands, (0.0, 0.0, 1.2), "d1")
    assert plan["position"] == [10.0, -10.0, 1.6] and plan["composition"]["kept"] is True
    assert "kept although the composition is not clean" in plan["warning"]


def test_a_low_neighbour_at_half_the_distance_that_hides_none_of_the_building_is_kept():
    """Review 1 of round L6: the depth rule fired on a single near ray; real13's refused places had 3 to 13 near rays that
    hid 0 % of the building. Near rays count (``foreground_min_share``) and must hide the building (``foreground_hide_max``)."""
    low = _model((-6, -13, 16, -10, 0, 0.6, "neighbour"))          # a 0.6 m wall at 11 m of the building's 24 m, below its base rays
    c = _check(low, (5.0, -24.0, 1.6))
    assert c["near_rays"] >= 0.03 * 576 and c["nearest_centre_m"] == pytest.approx(11.0, abs=0.1)
    assert c["hidden_share"] == 0.0 and c["ok"] and c["why"] is None
    tall = _model((-6, -13, 16, -10, 0, 3.0, "neighbour"))         # the same, 3 m high: it hides 40 % of the building
    t = _check(tall, (5.0, -24.0, 1.6))
    assert not t["ok"] and t["hidden_share"] > E.COMPOSITION["foreground_hide_max"] and "hides" in t["why"]
    assert any("nearer than 60%" in p for p in t["problems"])
    post = _model((4.7, -13, 5.3, -12.5, 0, 3.0, "neighbour"))     # a post: a few near rays, over the building, under the share
    p = _check(post, (5.0, -24.0, 1.6))
    assert 0 < p["near_rays"] < 0.03 * 576 and p["ok"]
    rec = E.frame_fixed((5.0, -24.0, 1.6), AIM, E.building_points(post), 26.0)
    single = E.composition_check(post, (5.0, -24.0, 1.6), rec["target"], 26.0, rec["shift_y"], AIM,
                                 {"foreground_min_share": 0.0})          # one ray is enough without the named share: the old rule
    assert not single["ok"] and single["hidden_share"] > E.COMPOSITION["foreground_hide_max"]
    for rec in (c, t, p):                                          # both numbers are recorded
        assert {"near_rays", "near_share", "hidden_share"} <= set(rec)


def test_a_view_lost_to_the_composition_rule_says_so_and_the_sun_log_status_is_refused_composition(monkeypatch):
    """Review 1 of round L6: a slot lost to the neighbours read as 'no sunlit view for this slot: ... looks 1.35 degrees off the
    sun', and the reasons were cut at 400 characters. ``_try`` writes ``composition_refused`` on the dropped plan, the sun
    log's candidates get the status ``refused_composition`` and the slot's reason names the composition rule."""
    from tests import test_looksL2_sun_views_20261213 as L2

    b = L2._box()
    m, plan = L2._model(b)
    refuse = {"ok": False, "why": "the neighbouring houses and fences fill 40% of the frame (> 15%)", "problems": ["x"],
              "share": 0.4, "house_share": 0.4, "fence_share": 0.0, "building_distance_m": 30.0, "nearest_centre_m": 9.0,
              "fence_lower_share": 0.0, "fence_lower_m": None, "score": 1.5, "side": 1, "near_rays": 40,
              "near_share": 0.07, "hidden_share": 0.2}
    monkeypatch.setattr(E, "composition_check", lambda *a, **k: dict(refuse))
    monkeypatch.setattr(E, "_composition_moves", lambda *a, **k: [])         # nothing to move to: the loss is the rule's
    log: dict = {}
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log=log)
    lost = [d for d in dropped if d.get("view") == "corner"]
    assert lost and not [p for p in plans if p["view"] == "corner"]
    told = [d for d in lost if d.get("composition_refused")]
    assert len(told) >= 2, "two lost slots have a sunlit refused place nearest to their corner"
    for d in told:
        assert d["dropped_reason"].startswith("no sunlit view clean of the neighbours: ")
        assert "sunlit place(s) of any corner nearest to this one, refused by the composition rule (first: the neighbouring " \
            "houses and fences fill 40%" in d["dropped_reason"]
        assert d["composition_refused"][0]["why"].startswith("the neighbouring houses")
    for d in lost:                  # a slot with no refused sunlit place of its own keeps its own reason
        if not d.get("composition_refused"):
            assert d["dropped_reason"].startswith("no sunlit view for this slot")
    # review 2 (N4): a refused place is quoted by one slot only (the lost slot whose corner is nearest to it)
    seen = [(r["candidate"], r["how"]) for d in lost for r in d.get("composition_refused") or []]
    assert len(seen) == len(set(seen)), seen
    cands = [c for c in log["candidates"] if c["status"] == "refused_composition"]
    assert cands and all(c["composition_refused"] and "composition rule" in c["outcome"] for c in cands)
    from wenart.schema import contracts as C
    assert "refused_composition" in C.SUN_VIEW_STATUSES
    rec = {"sun": {"azimuth_deg": 225.0, "elevation_deg": 35.0, "direction": [0.0, 0.0, 1.0]}, "candidates": log["candidates"],
           "kept": {k: v for k, v in log["kept"].items()}, "thresholds": log.get("thresholds") or {}}
    assert not [x for x in C.check_exterior_sun(rec) if "status" in x or "outcome" in x]


def test_a_frontal_or_elevation_view_moves_along_the_facade_only_while_it_still_looks_square_at_it():
    """Review 1 of round L6: a 12 m lateral move at 35 m turned a drawn elevation into an oblique view of 19 degrees and
    still called it the elevation view."""
    pos, aim = (5.0, -35.0, 1.6), (5.0, 0.0, 6.0)
    corner = E._composition_moves(pos, aim, {"side": -1})
    frontal = E._composition_moves(pos, aim, {"side": -1}, view="frontal")
    elevation = E._composition_moves(pos, aim, {"side": -1}, view="elevation")
    cap = E.COMPOSITION["frontal_move_deg_max"]
    for moves in (frontal, elevation):
        for (p, how) in moves:
            if "along the facade" in how:
                off = math.degrees(math.atan2(abs(p[0] - 5.0), 35.0))
                assert off <= cap + 1e-9, (how, off)
        assert [h for _p, h in moves if "in towards" in h] == [h for _p, h in corner if "in towards" in h]
    assert len([1 for _p, h in corner if "along the facade" in h]) == 8
    assert len([1 for _p, h in frontal if "along the facade" in h]) == 2 * 2      # 3 m (4.9 degrees) and 6 m (9.7) in range, 9 m (14.4) and 12 m (18.9) out, both sides
    assert max(abs(p[0] - 5.0) for p, h in frontal if "along" in h) <= 35.0 * math.tan(math.radians(cap)) + 1e-9
    short = E._composition_moves(pos, (5.0, -8.0, 6.0), {"side": 1})                  # 27 m to go: in-moves stop 4 m short
    assert all("in towards" not in h or p[1] < -8.0 - 4.0 + 1e-9 for p, h in short)


def test_a_try_spends_at_most_the_move_budget_and_the_composition_check_comes_before_the_view_check(monkeypatch):
    m = _model()
    calls = {"comp": 0, "view": 0}
    real_view = E.view_check

    def comp(model, pos, *a, **k):
        calls["comp"] += 1
        return {"ok": False, "why": "stub", "problems": ["stub"], "share": 0.5, "house_share": 0.5, "fence_share": 0.0,
                "building_distance_m": 20.0, "nearest_centre_m": 5.0, "fence_lower_share": 0.0, "fence_lower_m": None,
                "score": 1.0, "side": 1, "near_rays": 50, "near_share": 0.09, "hidden_share": 0.3}

    def view(*a, **k):
        calls["view"] += 1
        return real_view(*a, **k)

    monkeypatch.setattr(E, "composition_check", comp)
    monkeypatch.setattr(E, "view_check", view)
    cands = [((5.0, -26.0, 1.6), "26 m"), ((5.0, -24.0, 1.6), "24 m")]
    out = E._try(m, BUILDING, [], "ext_1", "corner", cands, AIM, lens_mm=26.0)
    assert out["dropped"] and calls["view"] <= len(cands) + E.COMPOSITION["move_budget"]
    moved_places = calls["comp"] - len(cands)
    assert 0 < moved_places <= E.COMPOSITION["move_budget"]
    first_pass_views = calls["view"]
    # the moved places were refused by the one-cast check, so no three-cast view check ran for them
    assert first_pass_views == len(cands)
    calls.update(comp=0, view=0)
    out = E._try(m, BUILDING, [], "ext_1", "corner", cands, AIM, lens_mm=26.0, moves=False)
    assert out["dropped"] and calls["comp"] == len(cands)                      # moves=False: no moved place at all


def test_a_corner_slot_left_empty_searches_its_own_ring_up_to_the_far_pavement(monkeypatch):
    """Review 1 of round L6: the blind steps along and in conflicted with the fence rule and never reached the far side;
    a slot whose places the rule refused searches its own ring: the view's nearest and farthest distance and ``ring_far_m``
    beyond, turned round the corner by ``ring_angles_deg``."""
    from tests import test_looksL2_sun_views_20261213 as L2

    b = L2._box()
    m, plan = L2._model(b)
    real = E.composition_check
    corners = [(0, 0), (20, 0), (20, 12), (0, 12)]

    def near_pavement_is_crowded(model, pos, *a, **k):
        r = real(model, pos, *a, **k)
        if min(math.hypot(pos[0] - x, pos[1] - y) for x, y in corners) < 30.0:
            r = dict(r, ok=False, why="stub: neighbours along the near pavement", score=1.0, side=1)
        return r

    monkeypatch.setattr(E, "composition_check", near_pavement_is_crowded)
    monkeypatch.setattr(E, "eye_distances", lambda d0, dc=None: [(22.0, False)])
    log: dict = {}
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log=log)
    ringed = [p for p in plans if p.get("ring")]
    assert ringed
    for p in ringed:
        assert p["ring"]["distance_m"] == pytest.approx(22.0 + E.COMPOSITION["ring_far_m"]) and p["composition"]["ok"]
        assert p["warning"].startswith("moved: the place first chosen was refused by the composition rule (stub:")
        assert "slot's own ring" in p["lens_rule"] and "the slot's own ring" in p["placement"]
        assert p["sun"]["status"] == "sunlit" and p["sun"]["decision"].startswith("moved round the corner (")
        assert p["ring"]["places_tried"] <= E.COMPOSITION["ring_budget"]
    monkeypatch.setitem(E.COMPOSITION, "ring_budget", 0)                       # no budget, no ring: the slots stay dropped
    plans0, dropped0 = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log={})
    assert not [p for p in plans0 if p.get("ring")] and len([d for d in dropped0 if d.get("view") == "corner"]) >= len(ringed)


def test_a_replayed_exterior_camera_keeps_its_composition_record():
    """Review 1 of round L6: ``cameras.REPLAY_OPTIONAL`` had no ``composition``, so a replayed camera lost the share, the
    move and the ring it was framed with."""
    from wenart.blender import cameras as C

    assert "composition" in C.REPLAY_OPTIONAL and "ring" in C.REPLAY_OPTIONAL
    comp = {"ok": True, "share": 0.06, "moved": "moved 3 m along the facade (left) off the neighbours"}
    rec = {"name": "ext_1", "position": [1.0, -20.0, 1.6], "target": [5.0, 0.0, 1.6], "lens_mm": 35.0, "kind": "exterior",
           "view": "corner", "composition": comp, "ring": {"offset_deg": 15.0, "distance_m": 34.0, "places_tried": 3}}
    plan = C.replay_cameras({"cameras": [rec], "build_fingerprint": "x"})["plans"][0]
    assert plan["composition"] == comp and plan["ring"]["offset_deg"] == 15.0


def test_an_entrance_place_that_shows_the_door_beats_a_clean_one_that_does_not(monkeypatch):
    """Review 1 of round L6: a composition-clean place without the door won over a place that broke only the composition
    rule, whose door was never measured. The door is the view's subject: the order is door + composition, door only,
    composition only."""
    monkeypatch.setattr(E, "facade_points", lambda model: np.zeros((1, 3)))
    monkeypatch.setattr(E, "entrance_frame", lambda pos, aim, pts, lens: {
        "lens_mm": lens, "shift_y": 0.0, "target": [aim[0], aim[1], pos[2]], "warning": None, "fill": None, "fits": None})
    monkeypatch.setattr(E, "view_check", lambda model, pos, *a: dict(ok=True, why=None, building_share=0.5, blocked=0.0,
                                                                       aim_visible=True))
    monkeypatch.setattr(E, "sky_share", lambda model, pos, tgt, lens, s=0.0: 0.2)
    bad = {"ok": False, "why": "the neighbouring houses and fences fill 40% of the frame (> 15%)", "score": 1.7}
    monkeypatch.setattr(E, "composition_check", lambda model, pos, *a: dict(bad) if pos[0] == 8.0 else
                        {"ok": True, "why": None, "score": 0.0})
    model = SimpleNamespace(inside=lambda pos: None)
    cands = [((8.0, -8.0, 1.6), "8.0 m"), ((10.0, -10.0, 1.6), "10.0 m")]
    door_at_8 = lambda model, b, lv, pos, tgt, lens, s: ["d1"] if pos[0] == 8.0 else ["w1"]          # noqa: E731
    monkeypatch.setattr(E, "visible_openings", door_at_8)
    plan = E._try_entrance(model, {}, [], "ext_7", cands, (0.0, 0.0, 1.2), "d1")
    assert plan["position"] == [8.0, -8.0, 1.6] and plan["composition"]["kept"] is True
    assert "kept although the composition is not clean" in plan["warning"] and "shows the door d1" in plan["warning"]
    # when the refused place does not show the door either, the clean place without it stays the first free place
    monkeypatch.setattr(E, "visible_openings", lambda model, b, lv, pos, tgt, lens, s: ["w1"])
    plan = E._try_entrance(model, {}, [], "ext_7", cands, (0.0, 0.0, 1.2), "d1")
    assert plan["position"] == [10.0, -10.0, 1.6] and "kept although" not in plan["warning"]
    assert "d1" in plan["warning"]


def test_a_search_place_where_the_building_does_not_fit_the_frame_is_refused_not_kept_with_a_warning():
    """Review 2 of round L6 (N3): the ring called ``_try`` with one place and no ``moved``, so a place where the building
    does not fit was kept with a warning; the best place of real13's band was such a place."""
    m = _model()
    close = [((5.0, -9.0, 1.6), "9 m")]                        # the 10 x 12 m building does not fit at 35 mm from 9 m
    assert not E.frame_fixed(close[0][0], AIM, E.building_points(m), 35.0)["fits"]
    kept = E._try(m, BUILDING, [], "ext_1", "corner", close, AIM, lens_mm=35.0, moves=False)
    assert not kept.get("dropped") and "does not fit the frame" in kept["warning"]
    refused = E._try(m, BUILDING, [], "ext_1", "corner", close, AIM, lens_mm=35.0, moves=False, need_fit=True)
    assert refused["dropped"] and "the building does not fit the frame from there" in refused["dropped_reason"]
    far = [((5.0, -40.0, 1.6), "40 m")]
    assert not E._try(m, BUILDING, [], "ext_1", "corner", far, AIM, lens_mm=35.0, moves=False, need_fit=True).get("dropped")


def test_the_ring_never_takes_a_place_that_does_not_fit_the_frame(monkeypatch):
    from tests import test_looksL2_sun_views_20261213 as L2

    b = L2._box()
    m, plan = L2._model(b)
    real = E.composition_check
    corners = [(0, 0), (20, 0), (20, 12), (0, 12)]
    monkeypatch.setattr(E, "composition_check", lambda model, pos, *a, **k: dict(real(model, pos, *a, **k), ok=False,
                        why="stub: the near pavement", score=1.0, side=1) if min(math.hypot(pos[0] - x, pos[1] - y)
                        for x, y in corners) < 30.0 else real(model, pos, *a, **k))
    monkeypatch.setattr(E, "eye_distances", lambda d0, dc=None: [(22.0, False)])
    real_fit = E.frame_fixed

    def never_fits(pos, aim, pts, lens):
        return dict(real_fit(pos, aim, pts, lens), fits=False)

    monkeypatch.setattr(E, "frame_fixed", never_fits)
    plans, _dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log={})
    assert not [p for p in plans if p.get("ring")]


def test_the_ring_distances_are_the_sorted_nearest_middle_farthest_and_the_far_pavement():
    """Review 2 of round L6 (N2): ``eye_distances`` is not sorted ([d0, d0+2, d0+4, d0-1.5, ...]), so ``dists[len // 2]`` was
    d0 - 1.5, not the middle: real13 tried 29.0 and 30.5 m and never 34.5 m."""
    unsorted = [30.5, 32.5, 34.5, 29.0, 36.5, 39.5, 42.5]           # real13's corner 2 (d0 30.5)
    assert E.ring_distances(unsorted) == [29.0, 34.5, 42.5, 54.5]
    assert E.ring_distances([20.0]) == [20.0, 32.0]
    assert E.ring_distances(unsorted, {"ring_far_m": 6.0}) == [29.0, 34.5, 42.5, 48.5]


def _band_world(monkeypatch, lo=246.0, hi=249.0):
    """The box of the L2 tests with a stub world round corner 1 (0, 0): every place outside its south-west quarter is refused by
    the composition rule; inside it the rule refuses the places under ``lo`` degrees (as seen from the corner), the places over
    ``hi`` are clean but shaded, the band between them is clean and sunlit. Returns (building, model, plan)."""
    from tests import test_looksL2_sun_views_20261213 as L2

    b = L2._box()
    m, plan = L2._model(b)
    real_comp, real_sun = E.composition_check, E.sun_view_record

    def theta(pos):
        return math.degrees(math.atan2(pos[1], pos[0])) % 360.0

    def comp(model, pos, *a, **k):
        r = real_comp(model, pos, *a, **k)
        sw = pos[0] < 0.0 and pos[1] < 0.0
        if not sw or theta(pos) < lo:
            r = dict(r, ok=False, why="stub: a neighbour fills the frame", score=1.0, side=1)
        return r

    def sun(model, plan_, sun_):
        r = real_sun(model, plan_, sun_)
        if theta(plan_["position"]) > hi:
            r = dict(r, status="shaded", sunlit_share=0.3)
        else:
            r = dict(r, status="sunlit", sunlit_share=0.7)
        return r

    monkeypatch.setattr(E, "composition_check", comp)
    monkeypatch.setattr(E, "sun_view_record", sun)
    monkeypatch.setattr(E, "eye_distances", lambda d0, dc=None: [(22.0, False)])
    return b, m, plan, L2


def test_a_place_between_a_refused_and_a_shaded_neighbour_is_found_by_bisection(monkeypatch):
    """Review 2 of round L6 (N1): real13's only clean sunlit band at corner 2 is 3 degrees wide, between a place refused by the
    composition rule (neighbour_3 fills the frame) and a place that is shaded; the 10-degree steps landed on both sides."""
    b, m, plan, L2 = _band_world(monkeypatch)
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log={})
    ring = [p for p in plans if p.get("ring") and p["name"] == "ext_1"]
    assert ring, [d["dropped_reason"][:80] for d in dropped]
    p = ring[0]
    assert p["ring"]["offset_deg"] == pytest.approx(7.5) and p["ring"]["places_tried"] <= E.COMPOSITION["ring_budget"]
    assert 246.0 <= math.degrees(math.atan2(p["position"][1], p["position"][0])) % 360.0 <= 249.0
    # without the bisection (no steps) the coarse angles step over the band and the slot stays dropped
    monkeypatch.setitem(E.COMPOSITION, "ring_refine_steps", 0)
    plans0, dropped0 = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log={})
    assert not [q for q in plans0 if q.get("ring")] and any(d["name"] == "ext_1" for d in dropped0)
    # a refused place beside another refused place is no pair: nothing is bisected, nothing is spent on it
    monkeypatch.setitem(E.COMPOSITION, "ring_refine_steps", 2)
    b2, m2, plan2, _l2 = _band_world(monkeypatch, lo=300.0, hi=400.0)           # the whole quarter is refused
    plans2, _d2 = E.plan_exterior(m2, b2, b2["levels"], plan2["plot"], variant="base", sun=L2._sun(225.0), log={})
    assert not [q for q in plans2 if q.get("ring")]


def test_a_place_refused_by_the_quick_composition_check_is_never_kept_without_the_view_check(monkeypatch):
    """Review 2 of round L6 (N6): with ``cheap_first`` a refused place had no view check yet; ``keep_best_share`` could keep it
    unchecked. Now it gets the view check before it is kept, and a place the view check refuses is dropped."""
    low = _model((-300, -12.0, 300, -11.9, 0, 1.8, "neighbour_fence"))
    cands = [((5.0, -22.0, 1.6), "22 m")]
    seen = []
    real = E.view_check

    def spy(*a, **k):
        r = real(*a, **k)
        seen.append(r["ok"])
        return r

    monkeypatch.setattr(E, "view_check", spy)
    kept = E._try(low, BUILDING, [], "ext_6", "frontal", cands, AIM, lens_mm=26.0, keep_best_share=True, moves=False,
                  cheap_first=True)
    assert not kept.get("dropped") and kept["composition"]["kept"] is True and seen == [True]
    monkeypatch.setattr(E, "view_check", lambda *a, **k: {"ok": False, "why": "stub: the building is hidden",
                                                          "building_share": 0.0})
    dropped = E._try(low, BUILDING, [], "ext_6", "frontal", cands, AIM, lens_mm=26.0, keep_best_share=True, moves=False,
                     cheap_first=True)
    assert dropped["dropped"] and "stub: the building is hidden" in dropped["dropped_reason"]


def _refusing_near_corner(monkeypatch, k_refused):
    """The L2 box with the composition rule refusing every place whose nearest building corner is corner ``k_refused`` + 1.
    Returns (building, model, plan, L2, corners, nearest)."""
    from tests import test_looksL2_sun_views_20261213 as L2

    b = L2._box()
    m, plan = L2._model(b)
    cs = geom2d.rectangle_corners(E._rect(m))

    def nearest(pos):
        return min(range(4), key=lambda k: math.hypot(cs[k][0] - pos[0], cs[k][1] - pos[1]))

    real = E.composition_check
    refuse = {"ok": False, "why": "stub: a neighbour fills the frame", "problems": ["x"], "share": 0.4, "house_share": 0.4,
              "fence_share": 0.0, "building_distance_m": 30.0, "nearest_centre_m": 9.0, "fence_lower_share": 0.0,
              "fence_lower_m": None, "score": 1.5, "side": 1, "near_rays": 40, "near_share": 0.07, "hidden_share": 0.2}
    monkeypatch.setattr(E, "composition_check",
                        lambda model, pos, *a, **kw: dict(refuse) if nearest(pos) == k_refused else real(model, pos, *a, **kw))
    monkeypatch.setattr(E, "_composition_moves", lambda *a, **kw: [])
    return b, m, plan, L2, cs, nearest


def test_a_lost_slot_quotes_only_the_refused_places_whose_nearest_corner_is_its_own(monkeypatch):
    """Review 3 of round L6 (P2): the places were given to the nearest of the LOST slots, so on real13 ext_1 (corner 1, into the
    sun) quoted two places of corner 3, a kept slot's corner, as 'of any corner nearest to this one'. A place is quoted only
    by the slot whose corner is its nearest of all four; the other lost slots keep their own reason."""
    b, m, plan, L2, cs, nearest = _refusing_near_corner(monkeypatch, 0)           # corner 1's places are refused ...
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log={})
    corner_kept = {p["name"] for p in plans if p["view"] == "corner"}
    lost = [d for d in dropped if d.get("view") == "corner"]
    assert "ext_1" in corner_kept and {d["name"] for d in lost} == {"ext_3", "ext_4"}    # ... and corner 1's slot is kept
    for d in lost:                  # corners 3 and 4 are lost to the sun: nothing of corner 1 is theirs to quote
        assert not d.get("composition_refused"), d["composition_refused"]
        assert d["dropped_reason"].startswith("no sunlit view for this slot")
    # a lost slot still quotes the places nearest to its own corner
    b, m, plan, L2, cs, nearest = _refusing_near_corner(monkeypatch, 3)
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log={})
    ext4 = [d for d in dropped if d["name"] == "ext_4"][0]
    assert ext4["composition_refused"] and all(nearest(r["position"]) == 3 for r in ext4["composition_refused"])
    assert ext4["dropped_reason"].startswith("no sunlit view clean of the neighbours: ")


def test_a_refused_place_that_looks_along_a_kept_views_line_is_not_quoted(monkeypatch):
    """Review 3 of round L6 (P1): the ``apart`` rule of ``composition_refusals``: a place that looks within the apart angle of a
    view that was kept would not have given the slot a new view, so it is not what the slot lost."""
    b, m, plan, L2, cs, nearest = _refusing_near_corner(monkeypatch, 3)
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log={})
    assert [p for p in plans if p["view"] == "frontal"]                      # a kept view exists
    assert [d for d in dropped if d.get("composition_refused")]              # and, apart from it, places are quoted
    real = E._view_angle_deg
    monkeypatch.setattr(E, "_view_angle_deg", lambda a, c: 0.0)               # every place looks along the kept views' lines
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=L2._sun(225.0), log={})
    assert not [d for d in dropped if d.get("composition_refused")]
    assert real is not E._view_angle_deg
