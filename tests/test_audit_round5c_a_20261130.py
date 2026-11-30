"""Audit fix round 5c-A (30 Nov 2026, Milestone 14, structure): the build stage's speed (A1), the local check before a
pod (A2), multi-part roofs and the gable over a recessed terrace (A3), the site platforms the build re-plans (A4), the
attic door under the slope and the unreachable rooms of a level (A5) and the AI architect's style family (A6); then
the fixes of the round's review (D1-D5, m1-m7, at the end).

Every test is a rule for every project (CPU only, synthetic cases where possible); each one of A1-A6 fails on a21e4798,
each one of the review on 666cada1."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REAL04 = ROOT / "results" / "furniture" / "real04" / "building_agent.json"


# ------------------------------------------------------------------------------------------------ A1: build speed

def test_a1_a_stair_plan_is_made_once_and_handed_out_as_a_copy(monkeypatch):
    """A1 (lesson UL570): the same stair, heights and walls are planned once per process; every caller gets its own copy
    (one that changes its plan changes nobody else's), and the plan is the one ``_stair_plan`` makes."""
    from tests.test_blender_geometry import HALL_WALLS, real01_stair_piece
    from wenart.blender import parametric as P

    monkeypatch.setattr(P, "_STAIR_PLANS", {})
    calls = []
    real = P._stair_plan

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)
    monkeypatch.setattr(P, "_stair_plan", counted)
    piece = real01_stair_piece()
    first = P.stair_plan(piece, 2.85, 2.70, walls=HALL_WALLS)
    first["warnings"].append("changed by a caller")
    second = P.stair_plan(copy.deepcopy(piece), 2.85, 2.70, walls=copy.deepcopy(HALL_WALLS))
    assert len(calls) == 1 and second is not first
    assert "changed by a caller" not in second["warnings"]
    assert json.dumps(second, sort_keys=True, default=str) == json.dumps(real(piece, 2.85, 2.70, walls=HALL_WALLS),
                                                                          sort_keys=True, default=str)
    P.stair_plan(piece, 2.85, 2.60, walls=HALL_WALLS)                      # another ceiling: planned again
    assert len(calls) == 2


def test_a1_the_answer_free_chain_runs_only_for_an_answer_that_passed_its_checks(monkeypatch):
    """A1 (lesson UL570): with only stale stored answers (a machine answer without a signature) the replay gate needs no
    answer-free default chain (a whole default search); it is not searched and the gate is the same."""
    from wenart.blender import build as B

    b = json.loads(REAL04.read_text(encoding="utf-8"))
    b["project"]["source_folder"] = "projects/no_such_project"
    b.pop("agent_overrides", None)
    called = []
    monkeypatch.setattr(B, "raised_review", lambda *a, **k: called.append(1) or {"open": [], "rules": [],
                                                                                 "defaults": {}})
    brief = {"architect_answers": {"W2:win_L0_005": {"choice": "keep", "by": "ai", "reason": "old"}}}
    gated, _plan = B.replay_gate(b, "base", brief, None)
    gate = gated["architect_replay"]
    assert not called and gate["keys"] == ["W2:win_L0_005"] and "W2:win_L0_005" in gate["stale"]
    assert gate["admitted"] == {} and gate["waiting"] == {} and gate["why"]["unsigned"] == ["W2:win_L0_005"]


def test_a1_a_plan_never_adds_to_its_callers_merged_or_closed_openings():
    """A1 (lesson UL570; real10: the answers' merged openings were appended to the caller's ``openings_merged`` by every
    plan of the process, 124 read, 250 after the build's two searches): a plan works on its own copies of
    ``openings_merged`` and ``openings_closed``, so the planned building does not depend on the plans made before it."""
    from wenart.blender import build as B

    b = json.loads(REAL04.read_text(encoding="utf-8"))
    b["openings_merged"] = [{"id": "o_x", "merged_into": "o_y"}]
    b["openings_closed"] = [{"id": "o_z"}]
    prep = B.prepare_once(b, "base", None)
    for key in ("openings_merged", "openings_closed"):
        assert prep["building"][key] is not b[key]
        prep["building"][key].append({"id": "added by an answer"})
        assert len(b[key]) == 1


def test_a1_the_review_after_the_build_reads_the_plan_the_build_kept(tmp_path, monkeypatch):
    """A1 (lesson UL571): the build keeps the plan it built beside the scene under its fingerprint; the review after the
    build reads it (and deletes it) instead of planning again; a plan of another build is not used."""
    from wenart.blender import build as B
    from wenart.blender import cli as C
    from wenart.blender import model_review as MR

    prep = {"building": {"levels": [], "rooms": [], "walls": [], "openings": [], "furniture": []}, "whole": False,
            "open_rooms": {"r1"}, "roof": None}
    assert B.save_prep_for_review(tmp_path, prep, "fp1") is None
    got, how = B.load_prep_for_review(tmp_path, "fp2")
    assert got is None and "another build" in how and not (tmp_path / B.PREP_FILE).exists()
    B.save_prep_for_review(tmp_path, prep, "fp1")
    (tmp_path / "scene_manifest.json").write_text(json.dumps({"build_fingerprint": "fp1", "objects": []}),
                                                  encoding="utf-8")
    monkeypatch.setattr(B, "prepare", lambda *a, **k: (_ for _ in ()).throw(AssertionError("planned again")))
    seen = {}
    monkeypatch.setattr(MR, "review", lambda built, manifest, p: seen.update(p=p) or {"findings": [], "checks": {}})
    monkeypatch.setattr(MR, "report_md", lambda review, name: "")
    review = C.refresh_model_review(tmp_path / "building_final.json", tmp_path)
    assert review is not None and "the plan the build built" in review["refreshed"]
    assert seen["p"]["open_rooms"] == {"r1"} and not (tmp_path / B.PREP_FILE).exists()


# ------------------------------------------------------------------------------------------------ A2: local gate

def test_a2_the_local_gate_reads_plans_and_reports_a_project_without_blender(tmp_path):
    """A2 (lesson UL575): ``python -m wenart.audit.local_gate`` reads a project here with no AI answer, plans its bare
    building as the build does (the architect, the model review of the planned model, the platform check) and writes
    its report with what only the pod checks; without a Blender the build step is listed as skipped, never passed."""
    from wenart.audit import local_gate as LG

    rc = LG.main(["--projects", "synthetic-01", "--out", str(tmp_path), "--no-blender"])
    rep = json.loads((tmp_path / "local_gate.json").read_text(encoding="utf-8"))
    steps = {r["step"]: r for r in rep["steps"]}
    assert rc == 0 and all(steps[s]["status"] == "ok" for s in ("sheets", "reading", "platforms", "style", "fit",
                                                                  "plan"))
    assert steps["blender_build"]["status"] == "skipped" and "pod" in steps["blender_build"]["note"]
    assert "architect" in steps["plan"]["note"] and "review" in steps["plan"]["note"]
    assert (tmp_path / "synthetic-01" / "plan" / "building_planned.json").is_file()
    assert rep["pod_only"] and "Only the pod checks" in (tmp_path / "local_gate.md").read_text(encoding="utf-8")
    assert not (tmp_path / "synthetic-01" / "converted").exists()


# ------------------------------------------------------------------------------------------------ A6: style family

def _d9_open(review: dict) -> int:
    return sum(1 for q in review.get("questions") or [] if q["id"] == "D9"
               for a in q.get("answers") or [] if a.get("open"))


def test_a6_the_ai_architect_plans_with_the_builds_style_family(tmp_path, monkeypatch):
    """A6 (lesson UL578): the AI architect's plans (``raw_review`` / ``prep_of``) use the style family of the project's
    builds (``<project_out>/style.json``), so D9 (doors open, raised only with a family) is raised in its plan as in
    the build; without a style file the family stays unknown (as before)."""
    from wenart.agent import architect_ai as AI

    from wenart.blender import build as B

    b = json.loads(REAL04.read_text(encoding="utf-8"))
    b["project"]["source_folder"] = "projects/no_such_project"
    monkeypatch.setenv(AI.PLAN_CONTEXT_ENV, "null")             # round 5c-A review: use_seed_file sets the context
    monkeypatch.setattr(AI, "SEED_PATH", None)
    monkeypatch.setattr(AI, "STYLE_FAMILY", None, raising=False)
    monkeypatch.setattr(B, "RAISED_PATH", None)
    AI.use_seed_file(tmp_path)                                  # no style.json: no family
    without = AI.raw_review(b, None, {})
    (tmp_path / "style.json").write_text(json.dumps({"family": "modern"}), encoding="utf-8")
    AI.use_seed_file(tmp_path)
    assert AI.STYLE_FAMILY == "modern"
    with_family = AI.raw_review(b, None, {})
    assert _d9_open(without) == 0 and _d9_open(with_family) > 0


def test_a6_a_default_search_without_the_family_never_seeds_a_build_with_one():
    """A6: the seed key carries the style family (no family keeps the old key)."""
    from wenart.blender import build as B

    b = {"project": {"id": "x"}, "levels": [], "walls": []}
    assert B.seed_key(b, None, "base") == B.seed_key(b, None, "base", None)
    assert B.seed_key(b, None, "base", "modern") != B.seed_key(b, None, "base")
    assert B.seed_key(b, None, "base", "modern") != B.seed_key(b, None, "base", "classic")


# ------------------------------------------------------------------------------------------------ A3 a: roof parts

def _ring(level, pts, prefix="w"):
    return [{"id": f"{prefix}{level}_{i}", "level_id": level, "start": list(pts[i]), "end": list(pts[(i + 1) % len(pts)]),
             "thickness": 0.3, "exterior": True} for i in range(len(pts))]


L_WALLS = [(0, 0), (20, 0), (20, 18), (10, 18), (10, 9), (0, 9)]
L_EAVES = [[-0.5, -0.5], [20.5, -0.5], [20.5, 18.5], [10.5, 18.5], [10.5, 9.5], [-0.5, 9.5]]


def _l_house(outline=L_EAVES, walls=L_WALLS):
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "kind": "floor"},
                    {"id": "L1", "elevation": 3.0, "ceiling_height": 2.7, "kind": "floor"}],
         "walls": _ring("L0", walls) + _ring("L1", walls), "openings": [], "rooms": [], "furniture": []}
    roof = {"type": "gable", "over_level_id": "L1", "outline": [list(p) for p in outline],
            "eaves_height": {"value": 5.8, "method": "vector"},
            "pitches_deg": [{"value": math.degrees(math.atan(0.3)), "method": "vector"}]}
    return b, roof


def test_a3a_an_l_gable_is_one_roof_per_part_with_its_ridge_over_its_own_half_width():
    """A3 a (lessons UL561, UL572): a gable roof over an L is one pitched roof per part: each ridge over its own 5 m half
    width (7.30 m at 30 % from the 5.80 m eaves; it was one roof over the 21 x 19 m rectangle, 8.65 m), a gable where
    the outline's edge is the part's own end, a hip where the outline runs on past the end (the junction)."""
    from wenart.blender import roof as RF

    b, roof = _l_house()
    d = RF.derive(roof, b)
    assert len(d.get("parts") or []) == 2
    assert d["ridge_z"] == pytest.approx(7.30, abs=0.01)
    ends = {(p["axis"], tuple(p["ends"])) for p in d["parts"]}
    assert ends == {("s", ("gable", "hip")), ("t", ("hip", "gable"))}
    assert any("one roof per part" in n for n in d["notes"])
    m = RF.roof_model(roof, b)
    assert m["parts"] and not m["convex"]
    assert RF.top_z(m, 15.5, 4.5) == pytest.approx(7.30, abs=0.01)      # the two ridges meet
    assert RF.top_z(m, 5.0, 4.5) == pytest.approx(7.30, abs=0.01)       # the main ridge runs to its west gable
    assert RF.top_z(m, 15.5, 16.0) == pytest.approx(7.30, abs=0.01)     # the wing ridge to its north gable
    assert RF.top_z(m, 19.0, 0.0) == pytest.approx(5.8 + 0.3 * 0.5, abs=0.01)   # the hipped corner, no gable there
    # the west gable wall is cut to its gable: under the ridge at its middle, at the eaves line at its ends
    walls = [w for w in b["walls"] if w["level_id"] == "L1"]
    cut = RF.wall_cut(m, walls)
    west = next(w for w in walls if w["start"] == [0, 9] and w["end"] == [0, 0])
    mid = RF.geom2d.surface_z(RF.cut_planes_for(cut, west["id"], west, (0.0, 4.5)), 0.0, 4.5)
    assert mid > 7.0 and mid < 7.30


def test_a3a_a_t_and_a_rectangle_with_a_small_notch():
    """A3 a: a T (a cross wing on the main part) is two parts, the wing's end on the main part hipped; a rectangle with a
    small notch (a step shallower than a wing's depth, round 5c-A review D4) keeps the one roof."""
    from wenart.blender import roof as RF

    t_walls = [(0, 0), (20, 0), (20, 11), (14, 11), (14, 19), (6, 19), (6, 11), (0, 11)]
    t_eaves = [[-0.5, -0.5], [20.5, -0.5], [20.5, 11.5], [14.5, 11.5], [14.5, 19.5], [6.5, 19.5], [6.5, 11.5],
               [-0.5, 11.5]]
    b, roof = _l_house(t_eaves, t_walls)
    d = RF.derive(roof, b)
    assert len(d["parts"]) == 2 and d["ridge_z"] == pytest.approx(5.8 + 0.3 * 6.0, abs=0.01)
    wing = next(p for p in d["parts"] if p["axis"] == "t")
    assert wing["ends"] == ["hip", "gable"]
    notch = [[-0.5, -0.5], [20.5, -0.5], [20.5, 9.5], [19.5, 9.5], [19.5, 10.5], [-0.5, 10.5]]
    b2, roof2 = _l_house(notch, [(0, 0), (20, 0), (20, 9), (19, 9), (19, 10), (0, 10)])
    assert not RF.derive(roof2, b2).get("parts")


def test_a3c_the_ends_the_roof_plan_draws_hipped_are_hipped():
    """A3 c (lesson UL574; real17's roof plan: hips to the west, east and south, the north end a gable): a rectangular
    roof whose record names its hipped ends (``hip_ends``) is built with those ends hipped down to the eaves and the
    other end of its ridge a gable."""
    from wenart.blender import roof as RF

    rect = [(0, 0), (20, 0), (20, 10), (0, 10)]
    b, roof = _l_house([[-0.5, -0.5], [20.5, -0.5], [20.5, 10.5], [-0.5, 10.5]], rect)
    plain = RF.roof_model(roof, b)
    assert RF.top_z(plain, 20.0, 5.0) == pytest.approx(5.8 + 0.3 * 5.5, abs=0.01)    # a gable at the east end
    m = RF.roof_model(dict(roof, hip_ends=["east"]), b)
    assert m.get("parts") and m["parts"][0]["ends"] == ["gable", "hip"]
    assert RF.top_z(m, 0.0, 5.0) == pytest.approx(5.8 + 0.3 * 5.5, abs=0.01)         # the west gable stays
    assert RF.top_z(m, 20.0, 5.0) == pytest.approx(5.8 + 0.3 * 0.5, abs=0.01)        # the east end hipped
    assert m["ridge_z"] == pytest.approx(plain["ridge_z"], abs=0.01)
    assert not RF.roof_model(dict(roof, hip_ends=["north"]), b).get("parts")          # no end of the ridge there


def _terrace_gable_house():
    """A 10 x 8 m attic under a gable along y (ridge at x = 5, eaves 3.30 at x = -0.5 and 10.5, 30 %), its south end
    (y = 0) a terrace cut into the roof from x = 0 to 10, 2 m deep, the terrace's facade wall a parapet."""
    walls = _ring("L1", [(0, 0), (10, 0), (10, 8), (0, 8)])
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "kind": "floor"},
                    {"id": "L1", "elevation": 3.0, "ceiling_height": 2.4, "kind": "attic"}],
         "walls": _ring("L0", [(0, 0), (10, 0), (10, 8), (0, 8)]) + walls, "openings": [], "rooms": [],
         "furniture": []}
    roof = {"type": "gable", "over_level_id": "L1", "outline": [[-0.5, -0.5], [10.5, -0.5], [10.5, 8.5], [-0.5, 8.5]],
            "eaves_height": {"value": 3.3, "method": "vector"},
            "pitches_deg": [{"value": math.degrees(math.atan(0.3)), "method": "vector"}],
            "ridge_lines": [[[5.0, -0.5], [5.0, 8.5]]],
            "openings": [{"id": "ro_1", "kind": "terrace", "room_id": "r_t",
                          "polygon": [[0.1, -0.1], [9.9, -0.1], [9.9, 2.0], [0.1, 2.0]],
                          "parapet_wall_ids": [walls[0]["id"]]}]}
    return b, roof, walls


def test_a3b_the_gable_over_a_terrace_at_the_roof_end_is_kept():
    """A3 b (lesson UL573; real17's torn gables): the parapet stretch of an outer wall at a gable end keeps the gable over
    the terrace (the wall stands again from a lintel up to the roof's underside); an eaves wall keeps its parapet."""
    from wenart.blender import roof as RF
    from wenart.blender import shell as SH

    b, roof, walls = _terrace_gable_house()
    m = RF.roof_model(roof, b)
    cuts = RF.parapet_cuts(m, b, b["levels"][1])
    south = cuts[walls[0]["id"]][0]
    assert south["z_top"] == pytest.approx(4.0) and south.get("gable_from") is not None
    assert 4.0 <= south["gable_from"] <= 3.0 + RF.GABLE_CLOSE["head_m"] + 1e-6
    assert south["gable_to"] > 4.4 and "UL573" in south["gable_reason"]
    # the wall pieces: the parapet, and the gable from the lintel up to the roof's underside
    planes = RF.underside(m)
    verts, _faces = SH.wall_pieces((0.0, 0.0), (10.0, 0.0), 0.3, 3.0, 4.0, planes, [(0.0, 10.0, 4.0)], (),
                                   [(0.0, 10.0, south["gable_from"])])
    top_mid = max(v[2] for v in verts if abs(v[0] - 5.0) < 0.01)
    assert top_mid == pytest.approx(RF.underside_z(m, 5.0, 0.0), abs=0.02)
    without, _f = SH.wall_pieces((0.0, 0.0), (10.0, 0.0), 0.3, 3.0, 4.0, planes, [(0.0, 10.0, 4.0)])
    assert max(v[2] for v in without) == pytest.approx(4.0)                      # before: the torn gable
    # an eaves wall at a terrace (the underside level along it) keeps its parapet only
    side = dict(roof, openings=[dict(roof["openings"][0], parapet_wall_ids=[walls[1]["id"]],
                                     polygon=[[8.0, 0.1], [10.1, 0.1], [10.1, 7.9], [8.0, 7.9]])])
    m2 = RF.roof_model(side, b)
    east = RF.parapet_cuts(m2, b, b["levels"][1])[walls[1]["id"]][0]
    assert east.get("gable_from") is None


# ------------------------------------------------------------------------------------------------ A5: attic door

def _attic(threshold=None):
    """An attic L1 (floor 3.00) whose sloped ceiling falls from 6.0 at x = 0 to 4.0 at x = 4 (z = 6.0 - 0.5 x), a 0.80 m
    door on a wall along y at x = 2 (ceiling 5.0 there, 2.0 m over the floor), between two rooms; ``threshold`` the
    door's threshold (the higher room floor beside it)."""
    door = {"id": "d1", "type": "door", "level_id": "L1", "wall_id": "w1", "center": [2.0, 2.0], "width": 0.8,
            "height": 2.1, "sill_height": None}
    if threshold is not None:
        door["threshold_z"] = threshold
    return {"levels": [{"id": "L1", "elevation": 3.0, "ceiling_height": 3.0,
                        "ceiling_planes": [[-0.5, 0.0, 6.0]]}],
            "walls": [{"id": "w1", "level_id": "L1", "start": [2.0, 0.0], "end": [2.0, 4.0], "thickness": 0.1}],
            "rooms": [{"id": "ra", "level_id": "L1", "polygon": [[0, 0], [2, 0], [2, 4], [0, 4]]},
                      {"id": "rb", "level_id": "L1", "polygon": [[2, 0], [4, 0], [4, 4], [2, 4]]}],
            "openings": [door], "furniture": []}


def test_a5_a_door_on_a_raised_threshold_is_measured_from_its_threshold():
    """A5 (lesson UL579; real17's d_L4_001 into the lift machine room, 1.00 m up): a door's head room under the slope is
    measured from where its frame starts (its threshold), so a door that would poke through the roof from a raised
    floor is lowered (or slid, or listed) like any other door under the slope."""
    from wenart.blender import door_states as DS

    flat = _attic()
    raised = _attic(threshold=3.5)
    w = flat["walls"][0]
    room_flat = DS.head_room(flat["openings"][0], w, flat["levels"][0])
    room_raised = DS.head_room(raised["openings"][0], w, raised["levels"][0])
    assert room_raised == pytest.approx(room_flat - 0.5, abs=1e-6)
    plan = {c["id"]: c for c in DS.plan_under_roof(raised)}
    assert "d1" in plan and plan["d1"]["height"] <= room_raised + 1e-6
    head = DS.leaf_head(raised["openings"][0], raised["levels"][0])
    assert head["top"] == pytest.approx(3.5 + 2.1)


def _two_rooms(inner_door: bool):
    walls = [{"id": "w0", "level_id": "L0", "start": [0.0, 0.0], "end": [4.0, 0.0], "thickness": 0.2},
             {"id": "w1", "level_id": "L0", "start": [4.0, 0.0], "end": [4.0, 4.0], "thickness": 0.2},
             {"id": "w2", "level_id": "L0", "start": [4.0, 4.0], "end": [0.0, 4.0], "thickness": 0.2},
             {"id": "w3", "level_id": "L0", "start": [0.0, 4.0], "end": [0.0, 0.0], "thickness": 0.2},
             {"id": "w4", "level_id": "L0", "start": [2.0, 0.0], "end": [2.0, 4.0], "thickness": 0.1}]
    openings = [{"id": "d0", "type": "door", "level_id": "L0", "wall_id": "w0", "center": [1.0, 0.0], "width": 0.9,
                 "height": 2.1}]
    if inner_door:
        openings.append({"id": "d1", "type": "door", "level_id": "L0", "wall_id": "w4", "center": [2.0, 2.0],
                         "width": 0.8, "height": 2.1})
    return {"project": {"id": "t"}, "levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}],
            "walls": walls, "openings": openings, "furniture": [],
            "rooms": [{"id": "ra", "level_id": "L0", "room_type": "hall", "polygon": [[0, 0], [2, 0], [2, 4], [0, 4]]},
                      {"id": "rb", "level_id": "L0", "room_type": "bedroom",
                       "polygon": [[2, 0], [4, 0], [4, 4], [2, 4]]}]}


def test_a5_a_room_nothing_reaches_is_a_finding_of_the_model():
    """A5 (lesson UL580; real17's r_L4_oda_2 / r_L4_oda_5 of the attic level the reading added): a room the walk from the
    entrance does not reach is a model-review finding (M7, ``unreachable``, its level named), not only an open point."""
    from wenart.blender import model_review as MR

    got, _n = MR.rooms_reached(_two_rooms(inner_door=False))
    assert [f["target"] for f in got] == ["rb"] and got[0]["metrics"]["problem"] == "unreachable"
    assert got[0]["metrics"]["level_id"] == "L0"
    assert MR.rooms_reached(_two_rooms(inner_door=True))[0] == []
    review = MR.review(_two_rooms(inner_door=False), None, None)
    assert any(f["check"] == "M7" and f["target"] == "rb" for f in review["findings"])


# ------------------------------------------------------------------------------------------------ A4: site platforms

def _pf(pid, poly, z, **kw):
    return dict({"id": pid, "kind": "terrace", "polygon": poly, "z": z}, **kw)


SQ = [[20, 0], [24, 0], [24, 4], [20, 4]]


def test_a4_every_planned_platform_is_built_or_skipped_with_its_reason():
    """A4 (lesson UL577; real15: 19 platforms in the building JSON, 13 in the scene, the six left out recorded nowhere):
    the build's re-planned platforms against the building's: a kept one at another level, a stepped band its parent no
    longer needs, a platform inside the building, one the build planned under other ids (same site area), one the build
    does not make, and one the build adds."""
    from wenart.blender import site as S

    planned = [_pf("t1", SQ, 0.0, area_id="sa1"), _pf("t1_s1", SQ, 1.1, parent="t1", area_id="sa1"),
               _pf("in", [[1, 1], [3, 1], [3, 3], [1, 3]], 0.0), _pf("t2", [[30, 0], [34, 0], [34, 4], [30, 4]], 0.0,
                                                                    area_id="sa2"),
               _pf("t3", [[40, 0], [44, 0], [44, 4], [40, 4]], 0.0)]
    built = [_pf("t1", SQ, 0.25, area_id="sa1"), _pf("t2_a", [[30, 0], [32, 0], [32, 4], [30, 4]], 0.0, area_id="sa2"),
             _pf("forecourt", [[50, 0], [54, 0], [54, 4], [50, 4]], -0.25, reason="the inferred forecourt")]
    rec = S.platform_check(planned, built, keep_out=[[[0, 0], [10, 0], [10, 10], [0, 10]]])
    why = {s["id"]: s["reason"] for s in rec["skipped"]}
    assert set(why) == {"t1_s1", "in", "t2", "t3"} and rec["kept"] == ["t1"]
    assert "stepped band of t1" in why["t1_s1"] and "by no band" in why["t1_s1"]
    assert "inside the building" in why["in"]
    assert "planned by the build as t2_a" in why["t2"]
    assert "makes no platform there" in why["t3"]
    assert [a["id"] for a in rec["added"]] == ["t2_a", "forecourt"]
    assert rec["changed"] == [{"id": "t1", "z_planned": 0.0, "z_built": 0.25}]
    assert all(s["kind"] == "platform" and S.PLATFORM_CHECK_RULE in s["reason"] for s in rec["skipped"])


def test_a4_argus_sees_the_platforms_the_build_re_planned():
    """A4: Argus (conservation C9) names the difference between the building's and the scene's platforms: minor when
    every skipped platform has the build's reason, major when one has none (it is also a C3); nothing when they agree."""
    from wenart.audit import conservation as C

    final = {"site": {"platforms": [{"id": "a"}, {"id": "b"}]}}
    obj = [{"name": "platform_a_slab", "parent": "a", "kind": "site_platform"},
           {"name": "platform_c_slab", "parent": "c", "kind": "site_platform"}]
    explained = {"objects": obj, "site": {"built": True, "platforms": [{"id": "a"}, {"id": "c"}],
                                          "not_built": [{"id": "b", "kind": "platform", "reason": "a band not needed"}],
                                          "platform_check": {"changed": []}}}
    got = C.platforms_replanned(final, explained)
    assert len(got) == 1 and got[0]["check"] == "C9" and got[0]["severity"] == "minor"
    assert got[0]["evidence"]["added"] == ["c"] and got[0]["evidence"]["skipped"] == ["b"]
    bare = dict(explained, site=dict(explained["site"], not_built=[]))
    assert C.platforms_replanned(final, bare)[0]["severity"] == "major"
    same = dict(explained, site=dict(explained["site"], platforms=[{"id": "a"}, {"id": "b"}]))
    assert C.platforms_replanned(final, same) == []
    counts = C.audit([("final", final)], explained)["counts"]
    assert counts["C9"] == 1


# ================================================================================ the review of round 5c-A (30 Nov 2026)
# Every test below fails on 666cada1 (the round before its review), except the real-chain test, which shows the A1 rule
# on the answer-free default chain as built (not patched).

def _ctx_unit(keys):
    """A check unit run in a spawned worker of ``architect_ai._parallel_units``: the plan context the worker plans with."""
    from wenart.agent import architect_ai as AI
    from wenart.blender import build as BU

    return {str(keys[0]): {"family": AI.STYLE_FAMILY, "seed": str(AI.SEED_PATH) if AI.SEED_PATH else None,
                           "raised": str(BU.RAISED_PATH) if BU.RAISED_PATH else None,
                           "key": AI._seed_key({"project": {"id": "x"}}, None)}}


def test_review_d1_spawned_check_workers_plan_with_the_parents_context(tmp_path, monkeypatch):
    """D1 (lesson UL576; the reviewer's spawn probe: the parent planned with "modern" and its seed, a spawned check worker
    with no family and another seed key): the AI architect's parallel checks hand their spawned workers the parent's
    plan context (style family, seed file, chain file); a worker started without it reads the one its parent left in the
    environment. A real spawn pool."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor

    from wenart.agent import architect_ai as AI
    from wenart.blender import build as B

    monkeypatch.setenv(AI.PLAN_CONTEXT_ENV, "null")
    monkeypatch.setattr(AI, "SEED_PATH", None)
    monkeypatch.setattr(AI, "STYLE_FAMILY", None, raising=False)
    monkeypatch.setattr(B, "RAISED_PATH", None)
    (tmp_path / "style.json").write_text(json.dumps({"family": "modern"}), encoding="utf-8")
    AI.use_seed_file(tmp_path)
    parent = {"family": "modern", "seed": str(tmp_path / B.SEED_FILE), "raised": str(tmp_path / B.RAISED_FILE),
              "key": AI._seed_key({"project": {"id": "x"}}, None)}
    monkeypatch.setattr(AI, "_par_unit", _ctx_unit)
    got = AI._parallel_units([["u1"]], {"project": {"id": "x"}}, None, {}, {}, (), workers=1)
    assert got["u1"] == parent
    with ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn"), initializer=AI._par_init,
                             initargs=({"project": {"id": "x"}}, None, {}, {}, (), {})) as ex:
        assert list(ex.map(_ctx_unit, [["u2"]]))[0]["u2"] == parent


L_EAVES_FULL = [[-0.5, -0.5], [20.5, -0.5], [20.5, 18.5], [9.5, 18.5], [9.5, 9.5], [-0.5, 9.5]]


def _l_attic(kind="attic", rtype="gable"):
    """The reviewer's attic probe: an L whose top level L1 (floor 3.00, flat ceiling 2.50 over it) lies under a 40 % roof
    whose eaves stand 0.90 m over its floor, one room over the whole L."""
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "kind": "floor"},
                    {"id": "L1", "elevation": 3.0, "ceiling_height": 2.5, "kind": kind}],
         "walls": _ring("L0", L_WALLS) + _ring("L1", L_WALLS), "openings": [], "furniture": [],
         "rooms": [{"id": "r1", "level_id": "L1", "room_type": "hall", "polygon": [list(p) for p in L_WALLS]}]}
    roof = {"type": rtype, "over_level_id": "L1", "outline": [list(p) for p in L_EAVES_FULL],
            "eaves_height": {"value": 3.9, "method": "vector"},
            "pitches_deg": [{"value": math.degrees(math.atan(0.4)), "method": "vector"}]}
    return b, roof


def test_review_d2_an_attic_under_an_l_keeps_one_roof_and_its_sloped_ceilings_with_a_critical_finding():
    """D2 (lesson UL582; the reviewer's attic probe: the L attic got a flat ceiling at 5.50 m through a roof underside at
    4.03 m): sloped ceilings follow one convex roof only, so an attic under a roof of parts keeps the one roof over the
    outline (its ceiling planes set), recorded as ``parts_refused`` and a critical M31 finding; a flat ceiling left
    through a stepped hip roof is an M31 finding too; a full storey whose ceiling stays under the parts keeps them."""
    from wenart.blender import model_review as MR
    from wenart.blender import roof as RF

    b, roof = _l_attic()
    d = RF.derive(roof, b)
    assert not d.get("parts") and d["parts_refused"]["level_id"] == "L1" and d["parts_refused"]["attic"]
    assert d["parts_refused"]["underside"] < d["parts_refused"]["flat"] - 1.0
    m = RF.roof_model(roof, b)
    assert m["convex"] and m["parts_refused"] and RF.ceiling_planes(m, b["levels"][1])
    found = MR.roof_ceiling_findings(m)
    assert [(f["severity"], f["metrics"]["problem"]) for f in found] == [("critical", "roof_parts_refused")]
    hip = RF.roof_model(dict(roof, type="hip"), b)                          # a stepped hip: its parts stay
    assert hip.get("parts") and hip["ceiling_clash"]["level_id"] == "L1"
    found = MR.roof_ceiling_findings(hip)
    assert [(f["severity"], f["metrics"]["problem"]) for f in found] == [("critical", "flat_ceiling_through_roof")]
    full, full_roof = _l_house()                                            # a full storey under the parts
    assert RF.derive(full_roof, full).get("parts") and "parts_refused" not in RF.derive(full_roof, full)


def test_review_d3_a_drawn_ridge_line_sets_only_the_part_it_lies_in():
    """D3 (lesson UL581; the reviewer's ridge probe: the main ridge drawn on to the far gable half covered the wing, so it
    turned the wing's ridge along the main and the roof rose to 8.65 m): a drawn ridge line votes for the one part it
    lies in most; the wing keeps its own direction (7.45 m over its 5.5 m half width) and the end of the main the drawn
    ridge reaches is a gable."""
    from wenart.blender import roof as RF

    b, roof = _l_house(L_EAVES_FULL)
    roof["ridge_lines"] = [[[-0.5, 4.5], [20.5, 4.5]]]
    d = RF.derive(roof, b)
    parts = {("main" if p["frame"][1] - p["frame"][0] > 15 else "wing"): p for p in d["parts"]}
    assert parts["wing"]["axis"] == "t" and d["ridge_z"] == pytest.approx(5.8 + 0.3 * 5.5, abs=0.01)
    assert parts["main"]["axis"] == "s" and parts["main"]["ends"] == ["gable", "gable"]
    frames = [p["frame"] for p in d["parts"]]
    votes = RF.ridge_votes(frames, (1.0, 0.0), roof["ridge_lines"])
    assert list(votes) == [frames.index(parts["main"]["frame"])]


def test_review_d4_a_notch_or_a_recess_keeps_the_one_roof_and_its_drawn_gables():
    """D4 (lesson UL581; the reviewer's probes: a 2.5 x 1.2 m corner notch made crossing gables, an entrance recess hipped
    the drawn west gable from 7.45 down to 5.95 m): only a wing that stands out a wing's depth past the largest part
    splits the roof; a notch or a recess keeps the one roof and its gable ends."""
    from wenart.blender import roof as RF

    notch_walls = [(0, 0), (10, 0), (10, 6.8), (7.5, 6.8), (7.5, 8), (0, 8)]
    notch = [[-0.5, -0.5], [10.5, -0.5], [10.5, 7.3], [8.0, 7.3], [8.0, 8.5], [-0.5, 8.5]]
    b, roof = _l_house(notch, notch_walls)
    d = RF.derive(roof, b)
    assert not d.get("parts") and d["ridge_z"] == pytest.approx(5.8 + 0.3 * 4.5, abs=0.01)
    recess_walls = [(0, 0), (4, 0), (4, 2), (8, 2), (8, 0), (12, 0), (12, 10), (0, 10)]
    recess = [[-0.5, -0.5], [4.5, -0.5], [4.5, 1.5], [7.5, 1.5], [7.5, -0.5], [12.5, -0.5], [12.5, 10.5], [-0.5, 10.5]]
    b, roof = _l_house(recess, recess_walls)
    m = RF.roof_model(roof, b)
    assert not m.get("parts") and RF.top_z(m, 0.0, 5.0) == pytest.approx(5.8 + 0.3 * 5.5, abs=0.01)
    rects = RF.maximal_rectangles(recess, (1.0, 0.0))
    assert max(RF.wing_steps(rects)) < RF.MULTI_PARTS["wing_depth_m"]
    b, roof = _l_house()                                                    # a real wing still splits
    assert len(RF.derive(roof, b)["parts"]) == 2


def test_review_m3_m7_an_other_roof_lists_its_gables_and_a_courtyard_slit_is_closed():
    """m3: a roof of type 'other' built as parts lists its "built as gables" assumption. m7: a courtyard drawn as one
    loop with a 1 cm slit is four wings, with no hip at the slit (the roof runs on over it)."""
    from wenart.blender import roof as RF

    b, roof = _l_house()
    d = RF.derive(dict(roof, type="other"), b)
    assert d.get("parts") and any(a["field"] == "type" and a["value"] == "gable" for a in d["assumed"])
    ring = [(0, 0), (20, 0), (20, 20), (0, 20), (0, 10.005), (6, 10.005), (6, 14), (14, 14), (14, 6), (6, 6),
            (6, 9.995), (0, 9.995)]
    layout = RF.multi_part_layout(ring, (1.0, 0.0))
    assert layout is not None and len(layout) == 4
    b, roof = _l_house([list(p) for p in ring], ring)
    m = RF.roof_model(roof, b)
    assert len(m["parts"]) == 4
    zs = [RF.top_z(m, 3.0, y) for y in (9.0, 10.0, 11.0)]
    assert max(zs) - min(zs) < 0.01


def test_review_m1_m2_the_gable_closes_only_under_the_roof_and_leaves_no_slot():
    """m1 (lesson UL581): a gable over a terrace is closed only where the roof still covers the verge just outside the
    wall (a terrace cut over the whole gable end, overhang and all, keeps its parapet only; one cut over part of it
    gets the closure over the rest). m2: an opening under the lintel lower than 0.40 m is closed down to the parapet;
    a real loggia (a high roof over a narrow terrace) keeps its open band."""
    from wenart.blender import roof as RF

    b, roof, walls = _terrace_gable_house()
    level, wid = b["levels"][1], walls[0]["id"]

    def cut(**over):
        r = dict(roof, **{k: v for k, v in over.items() if k != "polygon"})
        r["openings"] = [dict(roof["openings"][0], polygon=over["polygon"])]
        return RF.parapet_cuts(RF.roof_model(r, b), b, level)[wid][0]

    whole = cut(polygon=[[-0.6, -0.6], [10.6, -0.6], [10.6, 2.0], [-0.6, 2.0]])
    assert whole.get("gable_from") is None
    part = cut(polygon=[[-0.6, -0.6], [4.0, -0.6], [4.0, -0.1], [9.9, -0.1], [9.9, 2.0], [-0.6, 2.0]])
    assert part["gable_from"] is not None and part["gable_t0"] == pytest.approx(0.40, abs=0.02)
    assert part["gable_t1"] == pytest.approx(part["t1"])
    for x0 in (3.6, 3.8, 3.9):
        c = cut(polygon=[[x0, -0.1], [10 - x0, -0.1], [10 - x0, 2.0], [x0, 2.0]])
        assert c["gable_from"] == pytest.approx(c["z_top"])
    steep = cut(polygon=[[3.0, -0.1], [7.0, -0.1], [7.0, 2.0], [3.0, 2.0]],
                pitches_deg=[{"value": 45.0, "method": "vector"}])
    assert steep["gable_from"] - steep["z_top"] >= RF.GABLE_CLOSE["open_min_m"]


def test_review_m4_the_kept_plan_records_shapely_and_is_planned_again_when_it_differs(tmp_path, monkeypatch):
    """m4 (lesson UL576): the plan the build keeps records whether it was made with shapely; the review after the build
    plans again when its own Python differs (or the record is missing)."""
    import pickle

    from wenart.blender import build as B

    prep = {"building": {"levels": []}, "whole": False, "roof": None}
    monkeypatch.setattr(B, "shapely_available", lambda: True)
    B.save_prep_for_review(tmp_path, prep, "fp1")
    monkeypatch.setattr(B, "shapely_available", lambda: False)
    got, how = B.load_prep_for_review(tmp_path, "fp1")
    assert got is None and "planned again" in how and "with shapely" in how
    B.save_prep_for_review(tmp_path, prep, "fp1")
    got, how = B.load_prep_for_review(tmp_path, "fp1")
    assert got == prep
    (tmp_path / B.PREP_FILE).write_bytes(pickle.dumps({"fingerprint": "fp1", "prep": prep}, protocol=4))
    got, how = B.load_prep_for_review(tmp_path, "fp1")
    assert got is None and "no shapely record" in how


def _slope_door(x, drawn=True, rooms=("hall", "hall")):
    """A wall along y at ``x`` under a ceiling falling along x (z = 6.0 - 0.5 x, flat at 5.5), a 2.10 m door on it
    (drawn, or a default height) between two rooms of the given types; its head room is 2.925 - 0.5 x."""
    door = {"id": "d1", "type": "door", "level_id": "L1", "wall_id": "w1", "center": [x, 2.0], "width": 0.8,
            "height": 2.1, "assumed": [] if drawn else ["height"]}
    return {"levels": [{"id": "L1", "elevation": 3.0, "ceiling_height": 2.5,
                        "ceiling_planes": [[-0.5, 0.0, 6.0], [0.0, 0.0, 5.5]]}],
            "walls": [{"id": "w1", "level_id": "L1", "start": [x, 0.0], "end": [x, 6.0], "thickness": 0.1}],
            "rooms": [{"id": "ra", "level_id": "L1", "room_type": rooms[0],
                       "polygon": [[x - 3, 0], [x, 0], [x, 6], [x - 3, 6]]},
                      {"id": "rb", "level_id": "L1", "room_type": rooms[1],
                       "polygon": [[x, 0], [x + 3, 0], [x + 3, 6], [x, 6]]}],
            "openings": [door], "furniture": [], "decor": []}


def test_review_m5_a_door_cut_far_below_its_drawn_height_or_its_rooms_minimum_is_a_finding():
    """m5 (lesson UL584; real17's drawn 2.10 m door cut to 1.62 m as "fits", no finding): a door lowered under the slope
    fits only while it stays usable: a drawn door loses at most 0.20 m, no door falls under its rooms' minimum (1.80 m
    for a room people stay in); otherwise it is a finding (fits False, M31)."""
    from wenart.blender import door_states as DS
    from wenart.blender import under_roof as UR

    def plan(b):
        return {c["id"]: c for c in DS.plan_under_roof(b)}["d1"]

    small = plan(_slope_door(2.0))                                          # 1.925 m: 0.175 m lower, a hall
    assert small["fits"] and small["height"] == pytest.approx(1.925, abs=1e-3)
    b = _slope_door(2.4)                                                    # 1.725 m: 0.375 m under its drawn 2.10
    c = plan(b)
    assert not c["fits"] and c["height"] == pytest.approx(1.725, abs=1e-3) and "loses 0.38 m" in c["reason"]
    DS.apply_under_roof(b)
    probs = UR.door_problems(b)
    assert [p["target"] for p in probs] == ["d1"] and "1.60 m" in probs[0]["message"]
    assert plan(_slope_door(2.4, drawn=False))["fits"]                      # a default height, two halls
    lived = plan(_slope_door(2.4, drawn=False, rooms=("living", "hall")))
    assert not lived["fits"] and lived["min_m"] == pytest.approx(1.80) and "1.80 m its rooms need" in lived["reason"]


def test_review_d5_m6_the_local_gate_never_says_ok_when_it_checked_nothing(tmp_path, monkeypatch):
    """D5 (lesson UL583): a typo'd project or a build skipped because no Blender was found make the gate INCOMPLETE (exit
    3), a ``--blender`` that is no executable file is refused (exit 2), only an explicit ``--no-blender`` skips the build
    and still exits 0. m6: a step that fails before its log exists is reported as failed, not a crash."""
    from wenart.audit import local_gate as LG
    from wenart.blender import cli as C

    monkeypatch.delenv("WENART_BLENDER", raising=False)
    rc = LG.main(["--projects", "no_such_project_x", "--out", str(tmp_path / "a"), "--no-blender"])
    assert rc == LG.RC_INCOMPLETE and "INCOMPLETE" in (tmp_path / "a" / "local_gate.md").read_text(encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        LG.main(["--projects", "synthetic-01", "--out", str(tmp_path / "b"), "--blender", str(tmp_path / "nope")])
    assert exc.value.code == LG.RC_ARGS and not (tmp_path / "b").exists()
    monkeypatch.setattr(LG.Gate, "fresh", lambda self, p, pdir: True)
    monkeypatch.setattr(LG.Gate, "plan", lambda self, p, pdir: {"ok": True})
    monkeypatch.setattr(C, "find_blender", lambda: None)
    assert LG.main(["--projects", "synthetic-01", "--out", str(tmp_path / "c")]) == LG.RC_INCOMPLETE
    assert LG.main(["--projects", "synthetic-01", "--out", str(tmp_path / "d"), "--no-blender"]) == LG.RC_OK
    gate = LG.Gate(tmp_path / "e", None, False)
    assert gate.step("p", "x", fn=lambda log: 1 / 0) is False
    assert gate.rows[-1]["status"] == "failed" and "ZeroDivisionError" in gate.rows[-1]["note"]


def test_review_the_replay_gate_runs_the_real_answer_free_chain(monkeypatch):
    """The A1 rule on the real answer-free default chain (not patched): with an answer that passed its checks the chain
    is searched once; the user's answer whose question it raises is admitted, the user's answer whose question it does
    not raise waits (not raised), and the machine answer without a signature is stale for the same reason as when the
    chain is not searched (A1's first test)."""
    from wenart.blender import build as B

    b = json.loads(REAL04.read_text(encoding="utf-8"))
    b["project"]["source_folder"] = "projects/no_such_project"
    b.pop("agent_overrides", None)
    monkeypatch.setattr(B, "RAISED_PATH", None)
    monkeypatch.setattr(B, "_RAISED", {})
    real, calls = B.raised_review, []
    monkeypatch.setattr(B, "raised_review", lambda *a, **k: calls.append(1) or real(*a, **k))
    user = {"choice": "move_window_to_outer_wall", "option": "move_window_to_outer_wall",
            "params": {"room_id": "r_L0_yatak_odasi_4"}, "by": "user", "reason": "the user's answer"}
    brief = {"architect_answers": {"W2:win_L0_005": user,
                                   "W2:win_L0_001": {"choice": "keep", "by": "user", "reason": "the user's answer"},
                                   "W2:win_L0_006": {"choice": "keep", "by": "ai", "reason": "old"}}}
    gated, plan = B.replay_gate(b, "base", brief, None)
    gate = gated["architect_replay"]
    assert len(calls) == 1 and plan is not None
    chain = next(iter(B._RAISED.values()))
    assert "W2:win_L0_005" in chain["open"] and "W2:win_L0_001" not in chain["open"]
    assert gate["admitted"] == {"W2:win_L0_005": "win_L0_005"}
    assert gate["why"]["not_raised"] == ["W2:win_L0_001"] and gate["why"]["unsigned"] == ["W2:win_L0_006"]
    assert "W2:win_L0_006" in gate["stale"] and "W2:win_L0_001" in gate["stale"]
