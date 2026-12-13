"""CPU tests of looks round L2 (13 Dec 2026, user: "Terrible renders continues you need to fix them"): the exterior view set
is chosen with the sun (wenart/blender/exterior.py ``plan_exterior(sun=...)``, ``sun_view_record``, ``sunlit_stats``,
``CORNER_LENS_MM``; build.py ``exterior_sun_of``; contract ``check_exterior_sun``).

Cause (diagnosis R2): the corner search never looked at the sun. real19 ext_3 and real13 ext_3 stood 4-6 degrees off the sun's
azimuth and showed shade, ext_4 / ext_5 were mostly shaded, the corner views used a 26 mm lens at 14-20 m from the near corner.
What is pinned: the numbers of the rule are the ``exterior_sun:`` block of defaults.yaml; no view of a set chosen with the sun
looks within ``SUN_MIN_OFFSET_DEG`` of the sun, every kept view is sunlit except at most ``SHADED_VIEWS_MAX`` that shows a
facade no sunlit view shows; the set chosen without a sun (before) does contain a view into the sun on the same building (the
test fails before the fix); corner views take the 35 mm lens and the 26 mm only where no place at 35 mm is free; every
candidate is logged with its offset, sunlit share and why it was kept or not; the one main facade the build gives is the one the
frontal view takes. Pure Python, no Blender."""
import math
import os
from pathlib import Path

import numpy as np
import pytest

from wenart.blender import build as B
from wenart.blender import exterior as E
from wenart.blender import geom2d
from wenart.blender import site as S
from wenart.schema import contracts as K

ROOT = Path(__file__).resolve().parents[1]
POD = Path(os.environ.get("WENART_POD_RENDERS") or ROOT / "runs" / "20261213-094121-full" / "results" / "renders")


def _box(length=20.0, depth=12.0, ceiling=2.8, levels=3):
    pts = [(0, 0), (length, 0), (length, depth), (0, depth)]
    lvs = [{"id": f"L{k}", "elevation": round(k * (ceiling + 0.3), 3), "ceiling_height": ceiling} for k in range(levels)]
    walls = [{"id": f"w{k}_{i}", "level_id": lv["id"], "start": list(pts[i]), "end": list(pts[(i + 1) % 4]),
              "thickness": 0.25, "exterior": True} for k, lv in enumerate(lvs) for i in range(4)]
    site = {"ground": {"levels": [{"side": "all", "z": {"value": 0.0, "method": "vector"}}]}, "decor": [],
            "boundary_walls": []}
    return {"levels": lvs, "walls": walls, "openings": [], "rooms": [], "slabs": [], "site": site, "facade": {}}


def _model(b):
    outline, _ = geom2d.wall_outline([w for w in b["walls"] if w["level_id"] == b["levels"][0]["id"]])
    plan = S.site_plan(b, b["levels"], outline, "full")
    return E.build_model(b, b["levels"], None, plan), plan


@pytest.fixture(scope="module")
def box():
    b = _box()
    m, plan = _model(b)
    return b, m, plan


def _sun(az, el=35.0):
    return {"azimuth_deg": float(az), "elevation_deg": float(el)}


def _plan(box, sun=None, **kw):
    b, m, plan = box
    log = {}
    plans, dropped = E.plan_exterior(m, b, b["levels"], plan["plot"], variant="base", sun=sun, log=log, **kw)
    return plans, dropped, log


def _offset(p, az):
    return E.sun_offset_deg(p["position"], p["target"], E.sun_vector(_sun(az)))


# ---------------------------------------------------------------------------------------------------- the numbers
def test_builtin_is_the_defaults_block():
    import yaml
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["exterior_sun"] == E.BUILTIN
    assert E.SUN_MIN_OFFSET_DEG == 45.0 and E.SUNLIT_MIN_SHARE == 0.5 and E.SHADED_VIEWS_MAX == 0
    assert E.CORNER_LENS_MM == 35.0 and E.CORNER_LENS_RANGE_MM == (32.0, 40.0)
    assert E.EYE_LENS_MM == 26.0                      # the frontal, elevation and entrance views keep the Milestone 11 lens
    assert E.EYE_LENS_RANGE_MM == (24.0, 28.0)        # an agent's eye-level camera may use the 3/4 lens range too:
    assert [E.eye_lens_ok(x) for x in (23.0, 24.0, 28.0, 30.0, 32.0, 35.0, 40.0, 41.0)] == [False, True, True, False, True, True, True, False]


def test_sun_vector_and_offset():
    v = E.sun_vector(_sun(225.0, 35.0))                # azimuth clockwise from +Y: the sun lies at -x, -y
    assert v[0] < 0 and v[1] < 0 and v[2] == pytest.approx(math.sin(math.radians(35.0)))
    assert np.linalg.norm(v) == pytest.approx(1.0)
    assert E.sun_vector(None) is None
    # a camera at (-10, -10) looking at the origin looks away from the sun (it stands on the sun's side): 180 degrees
    assert E.sun_offset_deg((-10, -10, 1.5), (0, 0, 1.5), v) == pytest.approx(180.0, abs=0.01)
    assert E.sun_offset_deg((10, 10, 1.5), (0, 0, 1.5), v) == pytest.approx(0.0, abs=0.01)
    assert E.sun_offset_deg((10, -10, 1.5), (0, 0, 1.5), v) == pytest.approx(90.0, abs=0.01)


def test_cast_matches_the_cross_product_reference_and_gives_normals(box):
    """The faster component form of ``ExteriorModel.cast`` finds the same hits as the np.cross form it replaced."""
    _b, m, _plan = box
    rng = np.random.default_rng(7)
    origin = np.array([-12.0, -14.0, 1.5])
    dirs = np.array([10.0, 6.0, 4.0]) + rng.normal(0, 6.0, (200, 3)) - origin
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    lab, t, nrm = m.cast(origin, dirs, want_normals=True)
    v0, e1, e2, labs, _tops = m.arrays()
    ref_t = np.full(len(dirs), np.inf)
    ref_l = np.zeros(len(dirs), dtype=np.int32)
    for i, d in enumerate(dirs):
        p = np.cross(d[None, :], e2)
        det = np.einsum("jk,jk->j", p, e1)
        with np.errstate(divide="ignore", invalid="ignore"):
            inv = 1.0 / det
            s = origin[None, :] - v0
            u = np.einsum("jk,jk->j", p, s) * inv
            q = np.cross(s, e1)
            v = (q @ d) * inv
            tt = np.einsum("jk,jk->j", e2, q) * inv
            ok = (np.abs(det) > 1e-12) & (u >= 0) & (v >= 0) & (u + v <= 1) & (tt > 1e-6)
        tt = np.where(ok, tt, np.inf)
        j = int(np.argmin(tt))
        ref_t[i], ref_l[i] = tt[j], labs[j] if np.isfinite(tt[j]) else 0
    assert np.array_equal(lab, ref_l)
    assert np.allclose(t[np.isfinite(ref_t)], ref_t[np.isfinite(ref_t)])
    hit = np.isfinite(t)
    assert hit.any()
    assert np.allclose(np.linalg.norm(nrm[hit], axis=1), 1.0)
    assert (np.einsum("ij,ij->i", nrm[hit], dirs[hit]) <= 1e-9).all()      # every normal faces the ray
    assert (nrm[~hit] == 0).all()


# ---------------------------------------------------------------------------------------------------- the sunlit share
def test_sunlit_share_of_a_lit_and_a_shaded_corner_view(box):
    """The sun at 225 degrees lights the -x and -y facades: a view from the south-west corner is sunlit, the same
    distance from the north-east corner is all shade and looks into the sun."""
    _b, m, _p = box
    sun = _sun(225.0)
    cen = np.array([10.0, 6.0, 4.0])
    sw = np.array([-18.0, -14.0, 1.5])
    ne = np.array([38.0, 26.0, 1.5])
    lit = E.sunlit_stats(m, sw, cen, 35.0, 0.0, E.sun_vector(sun))
    dark = E.sunlit_stats(m, ne, cen, 35.0, 0.0, E.sun_vector(sun))
    assert lit["building_rays"] > 20 and lit["sunlit_share"] > 0.9
    assert dark["building_rays"] > 20 and dark["sunlit_share"] == 0.0 and dark["facing_share"] == 0.0


def test_a_neighbouring_building_casts_a_shadow(box):
    """A tall building between the sun and a facade takes its light: the facing share stays, the shadowed share rises."""
    b, m, plan = box
    _b2, m2, _p2 = (b, E.build_model(b, b["levels"], None, plan), plan)
    sun = E.sun_vector(_sun(225.0))
    cam, tgt = np.array([4.0, -30.0, 1.5]), np.array([10.0, 0.0, 4.0])      # looking north at the sunlit -y facade
    free = E.sunlit_stats(m2, cam, tgt, 35.0, 0.0, sun)
    # a wall of another building, 40 m high, 8 m south-west of the box and across the sun's line
    verts, faces = geom2d.prism([(-9.0, -9.0), (-1.0, -17.0), (-1.0, -12.0), (-9.0, -4.0)], 0.0, 40.0)
    m2.add_mesh(verts, faces, "copy")
    shaded = E.sunlit_stats(m2, cam, tgt, 35.0, 0.0, sun)
    assert free["sunlit_share"] > 0.9 and shaded["sunlit_share"] < free["sunlit_share"] - 0.15, (free, shaded)
    assert shaded["shadowed_share"] > free["shadowed_share"]


# ---------------------------------------------------------------------------------------------------- the set
@pytest.mark.parametrize("az", [225.0, 45.0, 135.0, 315.0, 0.0, 180.0])
def test_set_chosen_with_the_sun_has_no_view_into_it(box, az):
    plans, dropped, log = _plan(box, _sun(az))
    assert plans and log["sun"]["azimuth_deg"] == pytest.approx(az)
    eye_and_aerial = [p for p in plans if p["view"] in ("corner", "aerial", "frontal", "elevation")]
    shaded = [p for p in eye_and_aerial if p["sun"]["status"] != "sunlit"]
    for p in plans:
        if p["view"] == "corner" or p["view"] == "aerial":
            assert p["sun"]["offset_deg"] > E.SUN_MIN_OFFSET_DEG, (p["name"], p["sun"])
            assert _offset(p, az) == pytest.approx(p["sun"]["offset_deg"], abs=0.5)
    assert len(shaded) <= E.SHADED_VIEWS_MAX + 1          # the frontal view of the entrance is never dropped for its light
    corner_shaded = [p for p in plans if p["view"] == "corner" and p["sun"]["status"] != "sunlit"]
    assert len(corner_shaded) <= E.SHADED_VIEWS_MAX
    for p in corner_shaded:                               # a shaded corner view shows a facade no sunlit view shows
        lit_faces = {q.get("faces") for q in plans if q["view"] == "corner" and q["sun"]["status"] == "sunlit"}
        assert p["faces"] not in lit_faces
    for p in plans:
        if p["view"] == "corner":
            assert p["sun"]["decision"]
            assert p["sun"]["sunlit_share"] >= E.SUNLIT_MIN_SHARE or p in corner_shaded
    assert len([p for p in plans if p["view"] == "corner"]) + len([d for d in dropped if d.get("view") == "corner"]) == 4
    assert len(plans) >= 4


def test_before_the_fix_the_set_has_a_view_into_the_sun(box):
    """Without a sun (the old selection) the same box has corner views that look into the sun at 225 degrees: the cause."""
    plans, _dropped, log = _plan(box, None)
    assert log == {}
    corner = [p for p in plans if p["view"] == "corner"]
    assert len(corner) == 4
    offsets = [_offset(p, 225.0) for p in corner]
    assert min(offsets) <= E.SUN_MIN_OFFSET_DEG, offsets
    stats = [E.sun_view_record(box[1], p, _sun(225.0)) for p in corner]
    assert sum(1 for s in stats if s["status"] != "sunlit") >= 2


def test_replacements_are_logged_with_the_reason(box):
    plans, _dropped, log = _plan(box, _sun(225.0))
    assert K.check_exterior_sun(log) == []
    names = {c["candidate"] for c in log["candidates"]}
    assert any(n.startswith("corner 3") or n.startswith("corner 1") for n in names)
    assert all(c["outcome"] for c in log["candidates"])
    kept = [c for c in log["candidates"] if str(c["outcome"]).startswith("kept as")]
    assert len([c for c in kept if c["candidate"].startswith("corner")]) == len([p for p in plans if p["view"] == "corner"])
    replaced = [p for p in plans if p["view"] == "corner" and "replaces" in p["sun"]]
    assert replaced and set(log["replaced"]) >= {p["name"] for p in replaced}
    for p in replaced:
        assert p["sun"]["replaces"]["why"] and "replaces the default view" in p["sun"]["decision"]
    assert log["thresholds"]["min_offset_deg"] == E.SUN_MIN_OFFSET_DEG
    assert set(log["kept"]) >= {p["name"] for p in plans if p["view"] in ("corner", "aerial", "frontal")}


def test_candidates_that_cannot_be_lit_are_not_planned(box):
    _plans, _dropped, log = _plan(box, _sun(225.0))
    tried_not = [c for c in log["candidates"] if str(c.get("outcome", "")).startswith("not tried")]
    assert tried_not and all(c["status"] == "dropped" for c in tried_not)


def test_the_aerial_is_one_view_and_is_sunlit(box):
    plans, _dropped, _log = _plan(box, _sun(225.0))
    aerial = [p for p in plans if p["view"] == "aerial" and not p.get("site_view")]
    assert len(aerial) == 1 and aerial[0]["sun"]["status"] == "sunlit"
    assert aerial[0]["sun"]["offset_deg"] > E.SUN_MIN_OFFSET_DEG


def test_without_a_sun_only_the_lens_changes(box, monkeypatch):
    """No sun: the same views as before at the new lens (positions are those of the A views at 30 degrees)."""
    plans, dropped, log = _plan(box, None)
    corner = {p["name"]: p for p in plans if p["view"] == "corner"}
    assert set(corner) == {"ext_1", "ext_2", "ext_3", "ext_4"} and not dropped
    assert all(p["orientation"] == "A" and p["angle_deg"] == 30.0 and "sun" not in p for p in corner.values())
    assert all(p["lens_mm"] == E.CORNER_LENS_MM for p in corner.values())


# ---------------------------------------------------------------------------------------------------- the lens
def test_corner_views_take_the_longer_lens_and_the_others_keep_theirs(box):
    plans, _d, _l = _plan(box, _sun(225.0))
    for p in plans:
        if p["view"] == "corner":
            assert p["lens_mm"] == E.CORNER_LENS_MM and E.CORNER_LENS_RANGE_MM[0] <= p["lens_mm"] <= E.CORNER_LENS_RANGE_MM[1]
            assert "eye-level 3/4" in p["lens_rule"]
        if p["view"] == "frontal":
            assert p["lens_mm"] == E.EYE_LENS_MM


def test_the_milestone_11_lens_stays_where_the_step_back_is_refused(box, monkeypatch):
    real = E.view_check

    def refuse_long(model, position, target, lens, shift_y, aim):
        if abs(lens - E.CORNER_LENS_MM) < 1e-6:
            return {"building_share": 0.3, "blocked": 0.9, "aim_visible": True, "ok": False,
                    "why": "90% of the view of the building is blocked by trees, the plot wall or another building",
                    "hedge_blocked": 0.0, "hedge_over": 0.0}
        return real(model, position, target, lens, shift_y, aim)

    monkeypatch.setattr(E, "view_check", refuse_long)
    plans, _d, _l = _plan(box, None)
    corner = [p for p in plans if p["view"] == "corner"]
    assert len(corner) == 4 and all(p["lens_mm"] == E.EYE_LENS_MM for p in corner)
    assert all("no place at 35 mm is free" in p["lens_rule"] for p in corner)


def test_the_agent_may_use_the_3_4_lens(box):
    b, m, plan = box
    from wenart.blender import exterior_checks as X
    out = X.eye_level_problems(None, (-14.0, -14.0, 1.6), (10.0, 6.0, 1.6), 35.0, sky=False, model=m)
    assert out == []
    assert X.eye_level_problems(None, (-14.0, -14.0, 1.6), (10.0, 6.0, 1.6), 50.0, sky=False, model=m)
    assert X.eye_level_problems(None, (-14.0, -14.0, 1.6), (10.0, 6.0, 1.6), 30.0, sky=False, model=m)


# ---------------------------------------------------------------------------------------------------- the main facade
def test_the_build_s_main_facade_is_the_one_the_views_use(box):
    b, m, plan = box
    ours = S.main_facade(b, b["levels"], m.terrain, m.outline)
    other = {"axis": "+x", "direction": S.AXES["+x"], "source": "given by the build", "opening_ids": []}
    assert ours["axis"] != "+x"
    plans, _d, log = _plan(box, _sun(225.0), main=other)
    front = next(p for p in plans if p["view"] == "frontal")
    assert front["main_facade"] == "+x" and front["side"] == S.side_of(S.AXES["+x"], 0.0, False)
    assert log["main_facade"]["axis"] == "+x"


def test_exterior_sun_of_turns_the_style_azimuth_into_the_building_frame():
    b = _box()
    style = {"lighting": {"sun_azimuth_deg": 225.0, "sun_elevation_deg": 40.0}}
    assert B.exterior_sun_of(style, b) == {"azimuth_deg": 225.0, "elevation_deg": 40.0}
    b["site"]["north_deg"] = {"value": 90.0, "method": "vector"}      # +Y points east: the compass sun is 90 degrees further round
    assert B.exterior_sun_of(style, b)["azimuth_deg"] == pytest.approx(135.0)
    assert B.exterior_sun_of({}, _box()) == {"azimuth_deg": 210.0, "elevation_deg": 35.0}


# ---------------------------------------------------------------------------------------------------- views apart (pass 1 of the review)
@pytest.mark.parametrize("az", [225.0, 45.0, 135.0, 315.0, 0.0, 180.0, 100.0, 260.0])
def test_no_two_eye_level_views_look_along_one_line(box, az):
    """The ``view_apart_deg`` rule holds between a corner view and every other eye-level view, the drawn elevations and the
    frontal view included (review pass 1: it was checked between corner views only)."""
    plans, _dropped, _log = _plan(box, _sun(az))
    eye = [p for p in plans if p["view"] in ("corner", "frontal", "elevation")]
    for i, a in enumerate(eye):
        for b in eye[i + 1:]:
            if a["view"] == "corner" or b["view"] == "corner":
                assert E._view_angle_deg(a, b) >= E.VIEW_APART_DEG - 1e-6, (a["name"], b["name"], az)


@pytest.mark.parametrize("az", [225.0, 45.0, 135.0, 315.0, 0.0, 100.0])
def test_the_aerial_is_apart_from_the_eye_level_views_or_the_farthest(box, az):
    plans, _dropped, log = _plan(box, _sun(az))
    aerial = next(p for p in plans if p["view"] == "aerial" and not p.get("site_view"))
    eye = [p for p in plans if p["view"] in ("corner", "frontal", "elevation")]
    gap = min(E._view_angle_deg(aerial, v) for v in eye)
    assert aerial["sun"]["apart_deg"] == pytest.approx(gap, abs=0.1)
    lit = [c for c in log["candidates"] if c["candidate"].startswith("aerial") and c["status"] == "sunlit"]
    if any(c["apart_deg"] >= E.VIEW_APART_DEG - 1e-9 for c in lit):
        assert gap >= E.VIEW_APART_DEG - 0.1                       # a sunlit corner gives an aerial apart: it is the one kept
    else:
        assert gap >= max(c["apart_deg"] for c in lit) - 0.1       # else the farthest, and the decision says so
        assert "farthest" in log["kept"]["ext_5"]
    assert "degrees from the nearest eye-level view" in log["kept"]["ext_5"] or "farthest" in log["kept"]["ext_5"]


def test_a_fixed_view_is_one_of_the_views_the_corners_keep_apart_from(box):
    """Without the fixed views in ``taken`` the default view of a corner 30 degrees off the main facade stands within 30 degrees
    of the frontal view; with them it is replaced and the replacement is logged."""
    plans, _dropped, _log = _plan(box, _sun(225.0))
    frontal = next(p for p in plans if p["view"] == "frontal")
    for p in plans:
        if p["view"] == "corner":
            assert E._view_angle_deg(p, frontal) >= E.VIEW_APART_DEG - 1e-6, p["name"]
    plans2, _d, log2 = _plan(box, _sun(225.0), main={"axis": "+x", "direction": (1.0, 0.0), "source": "test"})
    frontal2 = next(p for p in plans2 if p["view"] == "frontal")
    assert all(E._view_angle_deg(p, frontal2) >= E.VIEW_APART_DEG - 1e-6 for p in plans2 if p["view"] == "corner")


@pytest.mark.parametrize("az", [225.0, 45.0, 135.0, 315.0, 0.0, 100.0])
def test_by_default_no_corner_view_is_shaded_and_the_slot_is_dropped_with_its_reason(box, az, monkeypatch):
    """Review pass 2: ``shaded_views_max`` is 0, a mostly shaded corner view (a dark render) is one view fewer; with 1 the
    old allowance is still there."""
    plans, dropped, log = _plan(box, _sun(az))
    assert E.SHADED_VIEWS_MAX == 0 and log["thresholds"]["shaded_views_max"] == 0
    assert all(p["sun"]["status"] == "sunlit" for p in plans if p["view"] == "corner")
    for d in dropped:
        if d.get("view") == "corner":
            assert "0 shaded corner view(s) are allowed" in d["dropped_reason"]
    monkeypatch.setattr(E, "SHADED_VIEWS_MAX", 1)
    plans1, _d1, _l1 = _plan(box, _sun(az))
    assert len([p for p in plans1 if p["view"] == "corner"]) >= len([p for p in plans if p["view"] == "corner"])


@pytest.mark.parametrize("az", [0.0, 45.0, 90.0])
def test_a_fixed_view_that_is_shaded_is_never_dropped_and_the_excess_is_logged(box, az):
    """At these suns the frontal view of the box is shaded or into the sun: it is kept, says why, and the set's note says
    that fixed views exceed ``shaded_views_max`` (0)."""
    plans, _dropped, log = _plan(box, _sun(az))
    frontal = [p for p in plans if p["view"] == "frontal"]
    assert len(frontal) == 1 and frontal[0]["sun"]["status"] != "sunlit"
    assert "never dropped for its light" in frontal[0]["sun"]["decision"] and "no sunlit view shows" not in frontal[0]["sun"]["decision"]
    assert log["kept"][frontal[0]["name"]] == frontal[0]["sun"]["decision"]
    assert log["shaded_views"] >= 1 and log["notes"] and "more than the 0 shaded" in log["notes"][0]
    assert all(p["sun"]["status"] == "sunlit" for p in plans if p["view"] == "corner")      # no corner view is shaded
    assert K.check_exterior_sun(log) == []


def test_a_sunlit_fixed_view_has_its_decision_too(box):
    plans, _dropped, log = _plan(box, _sun(225.0))
    for p in plans:
        if p["view"] in ("frontal", "elevation"):
            assert p["sun"]["status"] == "sunlit" and p["sun"]["decision"] and log["kept"][p["name"]] == p["sun"]["decision"]
    assert log["notes"] == []


def test_the_log_carries_the_time_the_count_and_short_texts(box):
    _plans, dropped, log = _plan(box, _sun(225.0))
    assert log["elapsed_s"] >= 0 and log["candidates_planned"] >= 4 and isinstance(log["notes"], list)
    for d in dropped:
        assert len(d["dropped_reason"]) < 700, d["dropped_reason"]
    assert E._first_reason("a | b | c") == "a (and 2 more)" and E._first_reason("only one") == "only one"
    assert E._first_reason("x" * 500).endswith("...") and len(E._first_reason("x" * 500)) <= 201


def test_the_inspector_lists_one_line_per_kept_view(box, tmp_path):
    import json
    from wenart.agent import inspector as INS
    _plans, _dropped, log = _plan(box, _sun(225.0))
    (tmp_path / "scene").mkdir()
    (tmp_path / "scene" / "scene_manifest.json").write_text(json.dumps({"whole_building": {"exterior_sun": log}}))
    ext = INS.exterior_sun(tmp_path)
    assert ext and set(ext["kept"]) == set(log["kept"])
    rec = {"round": 1, "counts": {"seen": 0, "visitor": 0, "fixed": 0, "handed": 0, "open": 0, "dropped": 0, "stale": 0,
                                  "architect_open": 0, "architect_open_major": 0},
           "vision": [], "code": [], "dropped": [], "architect_open": [], "model_review": None, "exterior_sun": ext}
    md = INS.report_md(rec, "p")
    assert "## The exterior views and the sun" in md and all(f"- {name}: " in md for name in log["kept"])
    assert INS.exterior_sun(tmp_path / "nowhere") is None


# ---------------------------------------------------------------------------------------------------- the contract
def test_contract_of_the_record():
    _p, _d, log = None, None, {
        "sun": {"azimuth_deg": 225.0, "elevation_deg": 35.0, "direction": [-0.5, -0.5, 0.57]},
        "thresholds": {"min_offset_deg": 45.0, "sunlit_min_share": 0.5, "shaded_views_max": 1},
        "main_facade": {"axis": "-y"}, "kept": {"ext_1": "sunlit: 90%"},
        "candidates": [{"candidate": "corner 1 A 30 degrees", "status": "sunlit", "offset_deg": 170.0,
                        "sunlit_share": 0.9, "outcome": "kept as ext_1"},
                       {"candidate": "corner 3 A 30 degrees", "status": "dropped", "outcome": "refused: inside the tree"}]}
    assert K.check_exterior_sun(log) == [] and K.check_exterior_sun({}) == [] and K.check_exterior_sun(None) == []
    bad = dict(log, candidates=[{"candidate": "x", "status": "weird", "outcome": ""}], kept={"ext_1": ""})
    problems = K.check_exterior_sun(bad)
    assert any("status" in p for p in problems) and any("outcome" in p for p in problems) and any("kept" in p for p in problems)
    with pytest.raises(K.ContractError):
        K.enforce(problems, "exterior_sun")


# ---------------------------------------------------------------------------------------------------- the real projects
@pytest.mark.skipif(not (POD / "real19" / "building_built.json").exists(), reason="the pod run is not here")
def test_real19_set_before_and_after():
    """real19 of pod 9cptbj0ife95m0: ext_3 stood 6.4 degrees off the sun (a view into it), ext_4 and ext_2 showed mostly
    shade; chosen with the sun there is no corner view within 45 degrees of it and one shaded view at most."""
    import json
    b = json.loads((POD / "real19" / "building_built.json").read_text(encoding="utf-8"))
    brief = json.loads((POD / "real19" / "build_brief.json").read_text(encoding="utf-8"))
    prep = B.prepare(b, "base", brief)
    building = prep["building"]
    levels = sorted(building["levels"], key=lambda lv: float(lv["elevation"]))
    model = E.build_model(building, levels, prep["roof"], prep["site"])
    plot = (prep["site"] or {}).get("plot") or []
    style, _rule = B.sun_from_main_facade({"lighting": {"sun_azimuth_deg": 210.0, "sun_elevation_deg": 35.0}},
                                          prep.get("main_facade"), building)
    sun = B.exterior_sun_of(style, building)
    assert sun["azimuth_deg"] == pytest.approx(225.0)
    before, _ = E.plan_exterior(model, building, levels, plot, variant="base")
    recs = [E.sun_view_record(model, p, sun) for p in before if p["view"] == "corner"]
    assert any(r["status"] == "into_sun" for r in recs) and sum(r["status"] != "sunlit" for r in recs) >= 2
    log = {}
    after, _dropped = E.plan_exterior(model, building, levels, plot, variant="base", sun=sun,
                                      main=prep.get("main_facade"), log=log)
    corner = [p for p in after if p["view"] == "corner"]
    assert all(p["sun"]["offset_deg"] > E.SUN_MIN_OFFSET_DEG for p in corner)
    assert sum(p["sun"]["status"] != "sunlit" for p in corner) == 0 and E.SHADED_VIEWS_MAX == 0
    assert sorted(p["name"] for p in after if p["view"] in ("corner", "aerial", "frontal") and not p.get("site_view")) == \
        ["ext_1", "ext_2", "ext_5", "ext_6"]
    assert {p["name"]: p["sun"]["status"] for p in after if p["view"] == "frontal"} == {"ext_6": "sunlit"}
    assert next(p for p in after if p["view"] == "frontal")["main_facade"] == prep["main_facade"]["axis"]
    assert K.check_exterior_sun(log) == []
    # review pass 1: on real19 ext_2 stood 29.3 degrees from the frontal view; no corner view is within 30 degrees of an
    # eye-level view now, and the aerial (only corner 1 is sunlit) carries its gap with the decision that says so
    eye = [p for p in after if p["view"] in ("corner", "frontal", "elevation")]
    for i, a in enumerate(eye):
        for b in eye[i + 1:]:
            if "corner" in (a["view"], b["view"]):
                assert E._view_angle_deg(a, b) >= E.VIEW_APART_DEG - 1e-6, (a["name"], b["name"])
    aerial = next(p for p in after if p["view"] == "aerial" and not p.get("site_view"))
    assert aerial["sun"]["status"] == "sunlit" and "apart_deg" in aerial["sun"] and log["elapsed_s"] > 0
