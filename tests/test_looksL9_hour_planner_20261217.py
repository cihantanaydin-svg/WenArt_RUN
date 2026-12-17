"""Looks round L9 (17 Dec 2026): the exterior view planner makes its shade test with the hour search of round L7.

Today's pod run (20261217-061333-full): real19 lost ext_1 (left/front, 21 % sunlit under the ONE project sun, azimuth 135) and ext_3
as "mostly in shade" and rendered 3 views (``exterior_views_short``, min 5), real13 lost ext_1 (looks 6 degrees off the sun); round L7
then found an hour with the sun behind the camera for every surviving view, so the dropped slots very likely had a sunlit hour too.
General rule under test: ``plan_exterior(daylight=...)`` gives each candidate view its best hour of the day (``sun_hour_search``:
the L7 ranking, the first hour that reaches ``sunlit_min_share``); a slot is dropped for shade only when no hour does and then
names the best hour tried and its share; ``build.apply_daylight`` takes the planner's hour as its first try; with daylight off the
one-sun test stays; a drawn north keeps round L5's sun (review L7 R1)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_looksL2_sun_views_20261213 import _box, _model                      # noqa: E402  (the synthetic house of round L2)

from wenart.blender import build as B                                         # noqa: E402
from wenart.blender import daylight as DL                                     # noqa: E402
from wenart.blender import exterior as E                                      # noqa: E402
from wenart.schema import contracts as K                                      # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
POD = Path(os.environ.get("WENART_POD_RENDERS") or ROOT / "runs" / "20261217-061333-full" / "results" / "renders")
STYLE = {"lighting": {"sun_azimuth_deg": 210.0, "sun_elevation_deg": 35.0, "mood": "warm daylight", "sun_strength": 3.0,
                      "mood_source": "default"}}


@pytest.fixture(scope="module")
def box():
    b = _box()
    m, plan = _model(b)
    return b, m, plan


def _sun(az, el=35.0):
    return {"azimuth_deg": float(az), "elevation_deg": float(el)}


def _day(b, cfg=None, style=STYLE):
    day = B.daylight_plan_input(style, b, None)
    return dict(day, cfg=DL.cfg_of(cfg)) if cfg else day


def _plan(box, az, daylight=None):
    b, m, plan = box
    log = {}
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=_sun(az), log=log, daylight=daylight)
    return plans, dropped, log


# ---------------------------------------------------------------------------------------------------- the numbers
def test_the_thresholds_are_named_in_the_yaml_block_and_the_module_copy_and_read_through_a_function():
    assert DEFAULTS["exterior_sun"] == E.BUILTIN
    assert DEFAULTS["exterior_sun"]["hour_search"] is True and DEFAULTS["exterior_sun"]["hour_search_max_hours"] == 17
    assert E.hour_search_params() == {"enabled": True, "max_hours": 17}
    assert E.hour_search_params({"hour_search": False, "hour_search_max_hours": 3}) == {"enabled": False, "max_hours": 3}
    assert not hasattr(E, "HOUR_SEARCH") and not hasattr(E, "HOUR_SEARCH_MAX_HOURS")             # one read path
    # one hour per half hour of 9-17 is the whole day: the cap is the day's hours, not a hidden shortcut
    assert E.hour_search_params()["max_hours"] == len(DL.sun_path(40.0)) == 17


# ---------------------------------------------------------------------------------------------------- the planner
@pytest.mark.parametrize("az", [0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0])
def test_a_slot_that_the_project_sun_leaves_in_shade_is_kept_at_the_hour_that_lights_it(box, az):
    """Before the fix the box lost one or two corner slots under every project sun (shade, or into the sun); with the hour search
    every slot has an hour that lights at least half of its building, stored on the plan and measured with its own sun."""
    b, _m, _p = box
    old, old_dropped, _ = _plan(box, az)
    assert [d for d in old_dropped if d["view"] == "corner"], "the one-sun test loses a corner slot of the box at this sun"
    plans, dropped, log = _plan(box, az, _day(b))
    assert not [d for d in dropped if d["view"] == "corner"], [d["dropped_reason"] for d in dropped]
    lost_before = {d["name"] for d in old_dropped if d["view"] == "corner"}
    assert lost_before <= {p["name"] for p in plans}
    for p in plans:
        h = p["sun_hour"]
        assert p["sun"]["status"] == "sunlit" and p["sun"]["sunlit_share"] >= E.SUNLIT_MIN_SHARE
        assert 9.0 <= h["hour"] <= 17.0 and h["hour"] == p["sun"]["hour"] and h["clock"] == p["sun"]["clock"]
        # the record is measured with the hour's sun, not with the project's
        assert p["sun"]["azimuth_deg"] == pytest.approx(h["azimuth_deg"]) and h["decided_by"] == "code" and h["inferred"] is True
        assert K.check_sun_hour(h) == []
        if p["name"] in lost_before:
            ps = h["project_sun"]
            assert ps["status"] != "sunlit" and ps["azimuth_deg"] == pytest.approx(az), (p["name"], ps)
    # the log: before and after shares per slot, the one turn of the sun path, a contract
    day = log["daylight"]
    assert K.check_exterior_sun(log) == [] and day["applied"] is True and day["latitude_deg"] == 50.0
    for name in lost_before:
        row = day["kept"][name]
        assert row["project_sun_share"] < E.SUNLIT_MIN_SHARE <= row["sunlit_share"] and row["project_sun_status"] != "sunlit"
    assert day["hours_measured"] >= day["views_searched"] > 0
    assert all("hour" in c and "project_sun_share" in c for c in log["candidates"] if c.get("status") == "sunlit")


def test_the_hours_are_those_of_round_l7_sun_behind_the_camera_and_one_turn_for_the_project(box):
    b, _m, _p = box
    plans, _d, log = _plan(box, 225.0, _day(b))
    day = log["daylight"]
    turns = {p["sun_hour"]["north_turn_deg"] for p in plans}
    offsets = {p["sun_hour"]["frame_offset_deg"] for p in plans}
    assert turns == {day["north_turn_deg"]} and offsets == {day["frame_offset_deg"]}          # one north for the project
    for p in plans:
        h = p["sun_hour"]
        assert h["feasible"] == (h["behind_deg"] <= DL.SUN_BEHIND_CAMERA_MAX_DEG + 1e-6
                                 and DL.SUN_ELEVATION_MIN_DEG <= h["elevation_deg"] <= DL.SUN_ELEVATION_MAX_DEG)
        # the hours with the sun behind the camera are measured first; a side-lit hour is taken only after every one of them was refused
        flags = [r["feasible"] for r in h["tried"]]
        assert flags == sorted(flags, reverse=True), flags
        if not h["feasible"]:
            assert not any(flags[:-1]) or all(r["status"] != "sunlit" for r in h["tried"][:-1])
    # the first hour of the ranking that is sunlit is the view's: hours before it were measured and refused
    for p in plans:
        tried = p["sun_hour"]["tried"]
        assert tried[-1]["hour"] == p["sun_hour"]["hour"] and tried[-1]["status"] == "sunlit"
        assert all(r["status"] != "sunlit" for r in tried[:-1])


def test_a_slot_that_no_hour_lights_is_dropped_with_the_best_hour_and_its_share_named(box):
    """One hour only (noon) in the day: the corners that face away from that sun at the project's one turn have no hour."""
    b, _m, _p = box
    day = _day(b, {"hour_range": [12.0, 12.0]})
    plans, dropped, _log = _plan(box, 225.0, day)
    lost = [d for d in dropped if d["view"] == "corner"]
    assert lost, "a single noon hour cannot light every corner of the box"
    for d in lost:
        best = d["best_hour_tried"]
        assert best["clock"] == "12:00" and best["hour"] == 12.0 and best["sunlit_share"] < E.SUNLIT_MIN_SHARE
        assert f"the best of the slot's {best['places']} candidate place(s): {best['candidate']} at 12:00 solar time, {best['sunlit_share']:.0%} of its building sunlit" in d["dropped_reason"]
        assert f"its default view (corner {d['corner']} A 30 degrees)" in d["dropped_reason"]       # the first figure is the default view's
        assert "none reaches 50%" in d["dropped_reason"]
    finding = E.exterior_views_finding(plans, dropped, {"exterior_views_min": 6})
    assert finding is not None and finding["kind"] == "exterior_views_short"
    for row in finding["dropped"]:
        if row["view"] == "corner":
            assert row["best_hour_tried"]["clock"] == "12:00"
    assert "at 12:00 solar time" in finding["reason"]
    assert K.check_exterior_sun(_log) == [] and set(_log["daylight"]["lost"]) == {d["name"] for d in lost}


def test_with_daylight_off_the_one_sun_test_stays(box, monkeypatch):
    b, _m, _p = box
    old, old_dropped, old_log = _plan(box, 225.0)
    # 1. the switch of round L7
    monkeypatch.setattr(DL, "ENABLED", False)
    off = B.daylight_plan_input(STYLE, b, None)
    assert off["applied"] is False and "daylight.enabled" in off["reason"]
    plans, dropped, log = _plan(box, 225.0, off)
    assert [p["name"] for p in plans] == [p["name"] for p in old] and [d["name"] for d in dropped] == [d["name"] for d in old_dropped]
    assert [p["sun"] for p in plans] == [p["sun"] for p in old] and not any("sun_hour" in p for p in plans) and "daylight" not in log
    monkeypatch.setattr(DL, "ENABLED", True)
    # 2. the planner's own switch
    monkeypatch.setitem(E.BUILTIN, "hour_search", False)
    assert B.daylight_plan_input(STYLE, b, None)["applied"] is False
    plans2, dropped2, log2 = _plan(box, 225.0, dict(B.daylight_plan_input(STYLE, b, None), applied=True))
    assert [p["sun"] for p in plans2] == [p["sun"] for p in old] and not any("sun_hour" in p for p in plans2) and "daylight" not in log2
    monkeypatch.setitem(E.BUILTIN, "hour_search", True)
    # 3. an agent's sun, a named mood with its own sun: round L7 does not time them, so the planner does not either
    assert B.daylight_plan_input(STYLE, b, {"azimuth_deg": 100.0})["applied"] is False
    assert B.daylight_plan_input(dict(STYLE, lighting=dict(STYLE["lighting"], mood="golden evening", mood_source="brief")), b, None)["applied"] is False
    # 4. without a project sun the set is chosen as before
    plans3, _d3 = E.plan_exterior(box[1], b, b["levels"], box[2]["plot"], variant="base", daylight=_day(b))
    assert not any("sun_hour" in p for p in plans3)


def test_a_drawn_north_keeps_round_l5s_sun_unless_the_hour_is_freed(box):
    """Review L7 R1 stays: a drawn north keeps the sun, so the planner judges the views under it (the old test)."""
    b, _m, _p = box
    drawn = dict(b, site=dict(b["site"], north_deg={"value": 30.0, "method": "vector"}))
    kept = B.daylight_plan_input(STYLE, drawn, None)
    assert kept["applied"] is False and kept["north_drawn"] is True and "north is drawn" in kept["reason"]
    freed = B.daylight_plan_input(STYLE, drawn, None, {"retime_north_drawn": True})
    assert freed["applied"] is True and freed["north_drawn"] is True
    plans, _d, log = _plan(box, 225.0, freed)
    assert log["daylight"]["north_turn_deg"] == 0.0 and log["daylight"]["north_drawn"] is True       # a drawn north's frame is fixed
    assert all(p["sun_hour"]["north_turn_deg"] == 0.0 for p in plans)


def test_the_neighbour_relax_and_the_ring_measure_the_slots_own_sun(box):
    """The ring's places and the views behind a relaxed neighbour take their sun record through the same hour search."""
    b, m, plan = box
    plans, _d, _log = _plan(box, 225.0, _day(b))
    # every plan that came through ``with_sun`` (candidates, ring places, fixed views, aerial) carries its hour
    assert all(p.get("sun_hour") for p in plans if p.get("sun") and not p.get("site_view"))
    src = (ROOT / "wenart" / "blender" / "exterior.py").read_text(encoding="utf-8")
    ring = src[src.index("    def ring_plan("):src.index("    chosen: dict = {}")]
    assert "plan = with_sun(plan)" in ring and "sun_view_record" not in ring


def test_a_set_with_views_that_have_no_sun_behind_them_is_planned_again_at_the_turn_its_own_views_name(box, monkeypatch):
    """The project's one sun-path turn is first decided from the default views; the set that comes out may hold other views. Where
    some view has no hour with the sun behind it and ``best_turn`` on the set's own views names another turn, the set is planned
    once more at that turn; the second pass is kept only when it keeps no fewer views and more have the sun behind the camera."""
    b, _m, _p = box
    real = DL.best_turn
    calls = []

    def fake(views, north_deg, north_drawn, path, cfg=None):
        calls.append(sorted(views))
        return (real(views, north_deg, north_drawn, path, cfg) if len(calls) == 1 else (90.0, (-float(north_deg) + 90.0) % 360.0))

    monkeypatch.setattr(DL, "best_turn", fake)
    plans, dropped, log = _plan(box, 225.0, _day(b))
    passes = log["daylight"]["passes"]
    assert len(calls) == 2 and len(passes) == 2 and passes[1]["turn_deg"] == 90.0 and [x["kept"] for x in passes].count(True) == 1
    kept = next(x for x in passes if x["kept"])
    assert {p["sun_hour"]["north_turn_deg"] for p in plans} == {kept["turn_deg"]} == {log["daylight"]["north_turn_deg"]}
    assert passes[1]["kept"] is E.second_pass_wins(passes[0], passes[1])
    assert K.check_exterior_sun(log) == []
    # a project whose views all have the sun behind them, and a drawn north, are planned once
    calls.clear()
    monkeypatch.setattr(DL, "best_turn", real)
    _plans1, _d1, log1 = _plan(box, 225.0, _day(b, {"sun_behind_camera_max_deg": 180.0}))
    assert "passes" not in log1["daylight"] or len(log1["daylight"]["passes"]) == 1


@pytest.mark.parametrize("one,two,wins", [
    ({"views": 5, "feasible": 5}, {"views": 6, "feasible": 3}, False),      # more views, fewer with the sun behind: not kept
    ({"views": 5, "feasible": 4}, {"views": 5, "feasible": 5}, True),       # as many views, one more with the sun behind: kept
    ({"views": 5, "feasible": 4}, {"views": 4, "feasible": 6}, False),      # fewer views: not kept, however many suns behind
    ({"views": 5, "feasible": 4}, {"views": 5, "feasible": 4}, False),      # nothing gained
    ({"views": 5, "feasible": 4}, {"views": 7, "feasible": 5}, True),
])
def test_the_second_pass_is_kept_only_with_no_fewer_views_and_strictly_more_suns_behind_the_camera(one, two, wins):
    assert E.second_pass_wins(one, two) is wins


def _relax_street_and_two_passes(monkeypatch, second_feasible, relax_in):
    """The L8 street with a house that ONE pass (``relax_in``: 1 or 2) relaxes (the plot is left as garden); the other pass
    relaxes nothing. The second pass (forced by ``best_turn``) starts from the original street (``neighbour_unrelax``, as every
    ``_plan_exterior`` does). Returns the model, the log and the street state each pass left."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_looksL8_neighbour_relax_20261215 import _check, _model as street_model
    from wenart.blender import sunny as SU

    m = street_model()
    calls = []
    seen = {}

    def fake(model, building, levels, plot, variant, sun, main, log, daylight):
        calls.append(daylight.get("turn_deg"))
        n = len(calls)
        model.neighbour_unrelax()
        if n == relax_in:
            model.relax_view = f"ext_{n}"
            _c, rec = E.relax_neighbours(model, _check(model), lambda: _check(model), {"relax_steps": ["garden"]})
            assert rec is not None and rec["steps"][0]["step"] == "garden"
        seen[n] = model.street_state()
        hour = {"feasible": n == 2 and second_feasible, "north_turn_deg": float(daylight.get("turn_deg") or 0.0)}
        if log is not None:
            log["daylight"] = {"north_turn_deg": hour["north_turn_deg"]}
        return [{"name": "ext_1", "view": "corner", "sun_hour": hour, "position": [0, -30, 1.6], "target": [5, 5, 4]}], []

    monkeypatch.setattr(E, "_plan_exterior", fake)
    monkeypatch.setattr(DL, "best_turn", lambda *a, **k: (90.0, 90.0))
    monkeypatch.setattr(SU, "view_facades", lambda model, plan: [])
    day = {"applied": True, "latitude_deg": 50.0, "north_deg": 0.0, "north_drawn": False, "cfg": DL.cfg_of(None)}
    log = {}
    E.plan_exterior(m, {}, [], [], sun=_sun(225.0), log=log, daylight=day)
    assert calls == [None, 90.0]
    # the two passes really left different streets (else the test could not tell them apart)
    assert seen[1]["street"]["houses"] != seen[2]["street"]["houses"] and seen[1]["relax_log"] != seen[2]["relax_log"]
    return m, log, seen


@pytest.mark.parametrize("relax_in", [1, 2])
def test_the_street_of_the_pass_that_is_kept_stays_in_the_model(monkeypatch, relax_in):
    """Review R1: the second pass starts by undoing the relaxes the first pass kept; when the first pass wins its street comes back
    (relax_in 1), and the second pass's own relaxes go (relax_in 2: the original street is the model's, no garden)."""
    m, log, seen = _relax_street_and_two_passes(monkeypatch, second_feasible=False, relax_in=relax_in)
    assert [p["kept"] for p in log["daylight"]["passes"]] == [True, False]
    now = m.street_state()
    assert now["street"] == seen[1]["street"] and now["relax_log"] == seen[1]["relax_log"] and now["relax_original"] == seen[1]["relax_original"]
    assert (len(m.relax_log) == 1) == (relax_in == 1) and (m.neighbour_site["houses"] == []) == (relax_in == 1)
    mine = m.relax_tries[:seen[1]["tries"]] if relax_in == 1 else m.relax_tries[seen[1]["tries"]:]
    assert mine and (any(r["status"] == "kept" for r in mine) if relax_in == 1 else
                     all(r["status"] != "kept" for r in mine) and any("second planning pass was not kept" in r["reason"] for r in mine))


@pytest.mark.parametrize("relax_in", [1, 2])
def test_when_the_second_pass_is_kept_the_first_passs_tries_are_undone(monkeypatch, relax_in):
    m, log, seen = _relax_street_and_two_passes(monkeypatch, second_feasible=True, relax_in=relax_in)
    assert [p["kept"] for p in log["daylight"]["passes"]] == [False, True]
    now = m.street_state()
    assert now["street"] == seen[2]["street"] and now["relax_log"] == seen[2]["relax_log"]          # the second pass's street
    mine = m.relax_tries[:seen[1]["tries"]] if relax_in == 1 else m.relax_tries[seen[1]["tries"]:]
    assert mine and (all(r["status"] != "kept" for r in mine) and any("first planning pass was not kept" in r["reason"] for r in mine)
                     if relax_in == 1 else any(r["status"] == "kept" for r in mine))


# ---------------------------------------------------------------------------------------------------- round L7 takes the hour
def test_the_planners_hour_is_the_first_try_of_the_daylight_choice():
    views = {"a": {"facades": [{"normal_az": 180.0, "share": 1.0}], "view_az": 0.0}}
    path = DL.sun_path(50.0)
    ranked = DL.hour_candidates(0.0, views["a"]["facades"], path, 0.0)
    pick = ranked[3]["hour"]
    assert pick != ranked[0]["hour"]
    asked = []

    def accept(cand):
        asked.append(cand["hour"])
        return None

    got = DL.choose_hour(0.0, views["a"]["facades"], path, 0.0, accept=accept, first_hour=pick)
    assert got["hour"] == pick and got["planned"] is True and asked == [pick] and "exterior view planner" in got["rule"]
    # the meters refuse it: the ranking runs on, the refusal is kept
    asked.clear()
    got = DL.choose_hour(0.0, views["a"]["facades"], path, 0.0, accept=lambda c: (asked.append(c["hour"]), "shaded")[1] if c["hour"] == pick else None,
                         first_hour=pick)
    assert asked[0] == pick and got["planned"] is False and got["hour"] == ranked[0]["hour"] and got["refused"][0]["hour"] == pick
    # no planner hour: nothing changes
    assert DL.choose_hour(0.0, views["a"]["facades"], path, 0.0)["hour"] == ranked[0]["hour"]
    assert DL.choose_hour(0.0, views["a"]["facades"], path, 0.0)["planned"] is False
    # the project's turn can be fixed (one north) and the hours of a view without one are searched as before
    res = DL.choose_project(views, 0.0, False, 50.0, turn_deg=75.0, first_hours={"a": pick})
    assert res["north_turn_deg"] == 75.0 and res["frame_offset_deg"] == 75.0 and "planned" in res["views"]["a"]


def test_a_planned_hour_that_is_not_taken_or_not_in_the_ranking_leaves_a_note_and_a_warning():
    """Review R5: the plan's hour and the rendered hour never disagree silently."""
    f = [{"normal_az": 180.0, "share": 1.0}]
    path = DL.sun_path(50.0)
    ranked = DL.hour_candidates(0.0, f, path, 0.0)
    pick = ranked[3]["hour"]
    got = DL.choose_hour(0.0, f, path, 0.0, accept=lambda c: "shaded (sunlit share 0.2)" if c["hour"] == pick else None, first_hour=pick)
    assert got["planned"] is False and got["hour"] == ranked[0]["hour"]
    assert "the hour the exterior view planner chose, %s, was refused by the sunlit check (shaded (sunlit share 0.2))" % DL.clock_text(pick) \
        in got["note"] and got["planned_note"] in got["note"]
    missing = DL.choose_hour(0.0, f, path, 0.0, accept=lambda c: None, first_hour=3.0)
    assert missing["planned"] is False and "03:00, is not in the day's ranking" in missing["note"]
    # both reach the build warnings; a planned hour that stood says nothing
    ok = DL.choose_hour(0.0, f, path, 0.0, accept=lambda c: None, first_hour=pick)
    assert ok["planned_note"] is None and ok["note"] is None
    rec = {"views": {n: {"hour": h, "feasible": h["feasible"]} for n, h in (("a", got), ("b", missing), ("c", ok))}}
    warned = B.daylight_warnings(rec)
    assert len(warned) == 2 and warned[0].startswith("exterior daylight a:") and warned[1].startswith("exterior daylight b:")


def test_a_fixed_view_kept_in_shade_takes_the_planners_best_hour_as_measured_and_is_not_searched_again(box, monkeypatch):
    """Review R5: a view the planner kept although no hour is sunlit has its best-share hour; round L7 does not ask the check again
    (it would refuse it), does not rank the hours the planner measured as shaded, and does not fall back to round L5's sun."""
    f = [{"normal_az": 180.0, "share": 1.0}]
    path = DL.sun_path(50.0)
    pick = DL.hour_candidates(0.0, f, path, 0.0)[5]["hour"]
    asked = []
    got = DL.choose_hour(0.0, f, path, 0.0, accept=lambda c: asked.append(c["hour"]) or "shaded", first_hour=pick, first_as_measured=True,
                         held={"azimuth_deg": 100.0, "elevation_deg": 35.0})
    assert asked == [] and got["hour"] == pick and got["planned"] is True and got["fallback"] is None and got["hour"] is not None
    assert "kept as it measured it" in got["planned_note"] and got["refused"] == []
    # through the build: a plan whose hour record says shaded
    b, m, _plan_ = box
    plans, _d, _log = _plan(box, 225.0, _day(b))
    style, elev = B.apply_sun_elevation(dict(STYLE, lighting=dict(STYLE["lighting"], sun_azimuth_deg=225.0)))
    style, sunny = B.apply_sun_modelling(m, plans, style, b)
    target = plans[0]
    target["sun_hour"] = dict(target["sun_hour"], status="shaded")
    real = E.sun_view_record
    calls = []
    monkeypatch.setattr(E, "sun_view_record", lambda model, p, sun: (calls.append(p["name"]), real(model, p, sun))[1])
    rec = B.apply_daylight(m, plans, style, b, None, dict(sunny, elevation=elev))
    h = rec["views"][target["name"]]["hour"]
    assert h["planned"] is True and h["hour"] == target["sun_hour"]["hour"] and h["fallback"] is None
    assert "kept as it measured it" in h["planned_note"]
    assert calls.count(target["name"]) == 1                      # only the record's own measure, no sunlit check, no search
    assert any(w.startswith(f"exterior daylight {target['name']}:") for w in B.daylight_warnings(rec))


def test_build_apply_daylight_takes_the_planned_hour_with_no_second_search(box, monkeypatch):
    b, m, plan = box
    plans, _d, log = _plan(box, 225.0, _day(b))
    style, elev = B.apply_sun_elevation(dict(STYLE, lighting=dict(STYLE["lighting"], sun_azimuth_deg=225.0)))
    before = {p["name"]: dict(p["sun"]) for p in plans}
    style, sunny = B.apply_sun_modelling(m, plans, style, b)
    # the project sun's turn does not touch a view that has its own hour
    assert {p["name"]: p["sun"] for p in plans} == before
    sunny = dict(sunny, elevation=elev)
    calls = []
    real = E.sun_view_record

    def spy(model, p, sun):
        calls.append((p["name"], round(sun["azimuth_deg"], 3)))
        return real(model, p, sun)

    monkeypatch.setattr(E, "sun_view_record", spy)
    rec = B.apply_daylight(m, plans, style, b, None, sunny)
    assert rec["applied"] and rec["north_turn_deg"] == log["daylight"]["north_turn_deg"]
    for p in plans:
        h = rec["views"][p["name"]]["hour"]
        assert h["planned"] is True and h["hour"] == p["sun_hour"]["hour"] and h["fallback"] is None
        assert rec["views"][p["name"]]["sun"]["azimuth_deg"] == pytest.approx(p["sun_hour"]["azimuth_deg"])
        first = next(az for n, az in calls if n == p["name"])
        assert first == pytest.approx(round(p["sun_hour"]["azimuth_deg"], 3))                   # the first try is the planned hour
        # accept (the first try) and the record's own check: two measures, no search over the other hours
        assert len([1 for n, _az in calls if n == p["name"]]) == 2
    assert "took the hour the exterior view planner chose" in rec["reason"]
    # a view whose planned hour the meters refuse is retried down the ranking, and a view without a planned hour is searched
    plans2 = [dict(p) for p in plans]
    ref = plans2[0]["name"]
    monkeypatch.setattr(E, "sun_view_record", lambda model, p, sun: dict(real(model, p, sun), status="shaded", sunlit_share=0.1)
                        if p["name"] == ref and abs(sun["azimuth_deg"] - plans2[0]["sun_hour"]["azimuth_deg"]) < 1e-6 else real(model, p, sun))
    rec2 = B.apply_daylight(m, plans2, style, b, None, sunny)
    h2 = rec2["views"][ref]["hour"]
    assert h2["planned"] is False and h2["refused"][0]["hour"] == plans2[0]["sun_hour"]["hour"]
    monkeypatch.setattr(E, "sun_view_record", real)
    for p in plans2:
        p.pop("sun_hour")
    rec3 = B.apply_daylight(m, plans2, style, b, None, sunny)
    assert not any(v["hour"].get("planned") for v in rec3["views"].values())


# ---------------------------------------------------------------------------------------------------- the records
def test_the_hour_record_and_the_log_have_contracts_and_the_build_lines_say_what_was_decided(box):
    b, _m, _p = box
    plans, dropped, log = _plan(box, 225.0, _day(b))
    p = plans[0]
    assert K.check_sun_hour(p["sun_hour"]) == [] and K.check_sun_hour(json.loads(json.dumps(p["sun_hour"]))) == []
    bad = dict(p["sun_hour"], status="lit", tried=[])
    assert any("status" in t for t in K.check_sun_hour(bad)) and any("tried" in t for t in K.check_sun_hour(bad))
    assert K.check_sun_hour(None) and K.check_sun_hour(dict(p["sun_hour"], inferred=False))
    broken = json.loads(json.dumps(log))
    broken["daylight"]["kept"]["ext_6"]["sunlit_share"] = "x"
    assert any("daylight kept/ext_6" in t for t in K.check_exterior_sun(broken))
    lines = B.exterior_hour_lines(log["daylight"])
    assert lines[0].startswith("EXTERIOR_SUN_HOURS latitude 50") and any("under the project sun" in t for t in lines)
    assert B.exterior_hour_lines(None) == [] and B.exterior_hour_lines({"applied": False}) == []


# ---------------------------------------------------------------------------------------------------- today's pod run
def _replan(name, daylight_on):
    from wenart.blender import exterior_checks as X

    building = json.loads((POD / name / "building_built.json").read_text(encoding="utf-8"))
    brief = json.loads((POD / name / "build_brief.json").read_text(encoding="utf-8"))
    style = json.loads((POD / name / "style.json").read_text(encoding="utf-8"))
    prep = B.prepare(building, "base", brief)
    levels = X._base_levels(prep["building"])
    model = E.build_model(prep["building"], levels, prep["roof"], prep["site"])
    style, _r = B.sun_from_main_facade(style, B.main_facade_of(prep), building)
    style, _e = B.apply_sun_elevation(style, None)
    sun = B.exterior_sun_of(style, building)
    day = B.daylight_plan_input(style, building, None) if daylight_on else None
    log = {}
    plans, dropped = E.plan_exterior(model, prep["building"], levels, (prep["site"] or {}).get("plot") or [], variant=prep["variant"],
                                     sun=sun, main=B.main_facade_of(prep), log=log, daylight=day)
    return plans, dropped, log


@pytest.mark.skipif(not (POD / "real19" / "building_built.json").exists(), reason="today's pod run is not here")
def test_real19_keeps_its_left_front_corner_at_its_own_hour():
    plans, dropped, log = _replan("real19", True)
    names = {p["name"] for p in plans}
    assert {"ext_1", "ext_2", "ext_4", "ext_5", "ext_6"} <= names and len(plans) >= 5
    ext1 = next(p for p in plans if p["name"] == "ext_1")
    assert ext1["sun"]["status"] == "sunlit" and ext1["sun_hour"]["project_sun"]["sunlit_share"] == pytest.approx(0.2113, abs=0.02)
    assert E.exterior_views_finding(plans, dropped) is None and K.check_exterior_sun(log) == []
    for d in dropped:
        assert d["best_hour_tried"]["sunlit_share"] < E.SUNLIT_MIN_SHARE and "the best of the slot's" in d["dropped_reason"]
        assert "its default view (corner 3 A 30 degrees)" in d["dropped_reason"] and "17:00 solar time, 42%" in d["dropped_reason"]


@pytest.mark.skipif(not (POD / "real13" / "building_built.json").exists(), reason="today's pod run is not here")
def test_real13_keeps_its_left_front_corner_at_its_own_hour():
    plans, dropped, log = _replan("real13", True)
    assert {p["name"] for p in plans} >= {"ext_1", "ext_2", "ext_3", "ext_4", "ext_5", "ext_6"}
    assert next(p for p in plans if p["name"] == "ext_1")["sun"]["status"] == "sunlit" and K.check_exterior_sun(log) == []


def test_planned_and_best_hour_tried_have_contracts(box):
    b, _m, _p = box
    plans, dropped, log = _plan(box, 225.0, _day(b, {"hour_range": [12.0, 12.0]}))
    lost = [d for d in dropped if d.get("best_hour_tried")]
    assert lost and all(K.check_best_hour_tried(d["best_hour_tried"]) == [] for d in lost)
    finding = E.exterior_views_finding(plans, dropped, {"exterior_views_min": 6})
    assert K.check_exterior_views_finding(finding) == [] and K.check_exterior_views_finding(None) == []
    assert K.check_exterior_views_finding(json.loads(json.dumps(finding))) == []
    bad = json.loads(json.dumps(finding))
    next(r for r in bad["dropped"] if r.get("best_hour_tried"))["best_hour_tried"]["sunlit_share"] = "x"
    assert any("sunlit_share is not a number" in t for t in K.check_exterior_views_finding(bad))
    assert K.check_best_hour_tried(None) and K.check_best_hour_tried({"hour": 12.0})
    # the old path: rows with best_hour_tried None hold
    old_plans, old_dropped, _l = _plan(box, 225.0)
    f2 = E.exterior_views_finding(old_plans, old_dropped, {"exterior_views_min": 7})
    assert f2 is not None and all(r["best_hour_tried"] is None for r in f2["dropped"]) and K.check_exterior_views_finding(f2) == []
    # the daylight record: planned is a boolean, a planned_note comes with the note
    plans2, _d2, _l2 = _plan(box, 225.0, _day(b))
    style, elev = B.apply_sun_elevation(dict(STYLE, lighting=dict(STYLE["lighting"], sun_azimuth_deg=225.0)))
    style, sunny = B.apply_sun_modelling(box[1], plans2, style, b)
    rec = B.apply_daylight(box[1], plans2, style, b, None, dict(sunny, elevation=elev))
    name = next(iter(rec["views"]))
    assert K.check_exterior_light(dict(sunny, elevation=elev, daylight=rec)) == []
    broken = json.loads(json.dumps(rec, default=str))
    broken["views"][name]["hour"]["planned"] = "yes"
    assert any("planned is not a boolean" in t for t in K.check_exterior_light(dict(sunny, elevation=elev, daylight=broken)))
    broken = json.loads(json.dumps(rec, default=str))
    broken["views"][name]["hour"]["planned_note"] = "x"
    broken["views"][name]["hour"]["note"] = None
    assert any("planned_note" in t for t in K.check_exterior_light(dict(sunny, elevation=elev, daylight=broken)))


def test_when_every_hour_is_refused_and_round_l5s_sun_is_kept_the_note_names_the_planners_hour():
    """Pass 2 M1: the plan's hour and the rendered sun are linked in the note and the warning on this path too."""
    f = [{"normal_az": 180.0, "share": 1.0}]
    path = DL.sun_path(50.0)
    ranked = DL.hour_candidates(0.0, f, path, 0.0)
    pick = ranked[3]["hour"]
    held = {"azimuth_deg": 100.0, "elevation_deg": 35.0}
    got = DL.choose_hour(0.0, f, path, 0.0, accept=lambda c: "shaded", first_hour=pick, held=held)
    assert got["fallback"] == "refused" and got["hour"] is None and got["planned"] is False
    assert got["planned_note"] and f"the first hour tried was the one the exterior view planner chose, {DL.clock_text(pick)}" in got["planned_note"]
    assert "the fallback sun is round L5's" in got["note"] and "round L5's sun is kept" in got["note"]
    rec = {"views": {"a": {"hour": got, "feasible": got["feasible"]}}}
    assert B.daylight_warnings(rec) and "planner chose" in B.daylight_warnings(rec)[0]
    assert any("planner chose" in t for t in B.daylight_lines({"applied": True, "latitude_deg": 50.0, "latitude_source": "x", "north_drawn": True,
                                                              "north_turn_deg": 0.0, "reason": "r", "views": {"a": {"hour": got}}}))
    # a planned hour missing from the ranking on the same path
    miss = DL.choose_hour(0.0, f, path, 0.0, accept=lambda c: "shaded", first_hour=3.0, held=held)
    assert "03:00, is not in the day's ranking" in miss["note"] and miss["planned_note"]
    # no planner hour: nothing is added
    none = DL.choose_hour(0.0, f, path, 0.0, accept=lambda c: "shaded", held=held)
    assert none["planned_note"] is None and "planner" not in none["note"]


def test_the_daylight_contract_reports_every_problem_of_a_record_not_only_the_first(box):
    b, m, _p = box
    plans, _d, _l = _plan(box, 225.0, _day(b))
    style, elev = B.apply_sun_elevation(dict(STYLE, lighting=dict(STYLE["lighting"], sun_azimuth_deg=225.0)))
    style, sunny = B.apply_sun_modelling(m, plans, style, b)
    rec = B.apply_daylight(m, plans, style, b, None, dict(sunny, elevation=elev))
    name = next(iter(rec["views"]))
    broken = json.loads(json.dumps(rec, default=str))
    h = broken["views"][name]["hour"]
    h["planned"] = "yes"                      # problem 1
    h["planned_note"] = "x"                   # problem 2: a planned_note with no note
    h["note"] = None
    h["fallback"] = "next_hour"               # problem 3: a fallback needs a note
    problems = K.check_exterior_light(dict(sunny, elevation=elev, daylight=broken))
    assert any("planned is not a boolean" in t for t in problems)
    assert any("planned_note" in t and "is in the note" in t for t in problems)
    assert any("needs a note" in t for t in problems)
