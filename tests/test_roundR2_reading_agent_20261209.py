"""Round R2 (9 Dec 2026, phase 2 of ``docs/roadmap_structure.md``): the reasoning reader's accepted proposals ACT on the reading.

Round R1 built the harness (packet, verify, apply, gate); the two real runs of the reader showed what it could not yet do: its
stacking anchors were only recorded, its riser check missed the winders, a stair that tops a lower stair could not be said, its vetoes of
stair completions were not read, a false finding could not be refuted, walls and rooms could not be added. This file tests each item of
round R2 on the synthetic projects of the harness (no pod, no model, no network), one section per item.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest
from shapely import affinity
from shapely.geometry import Polygon

from wenart.ingest import agent_reading as AGR
from wenart.ingest import pipeline as P
from wenart.reading_agent import apply as AP
from wenart.reading_agent import packet as PK
from wenart.reading_agent import verify as VF
from wenart.schema import contracts as C
from wenart.sheets import register as RG

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ROOT / "projects"
PROJECT = "synthetic-43-storey-twice"
needs_43 = pytest.mark.skipif(not (PROJECTS / PROJECT).exists(), reason=f"projects/{PROJECT} not present")


def _prop(pid, kind, points, answer, reason="the reader's reason", confidence=0.7):
    return {"id": pid, "kind": kind, "points_at": points, "answer": answer, "reason": reason, "confidence": confidence}


def _write(tmp, project, props, round_n=1, model="test reader"):
    path = Path(tmp) / f"proposals{round_n}.json"
    path.write_text(json.dumps({"model": model, "round": round_n, "project": project, "proposals": props}), encoding="utf-8")
    return path


def _jload(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ============================================================================================================ item 1
# stacking_anchor applied: an accepted anchor pins the registration of the upper level on the lower
SHIFT = (2.4, -1.1)                       # the error the test puts into the registration of L1's plan (metres)
LEVEL1_REGION = "r3"


def _shifting(orig, region_id=LEVEL1_REGION, dx=SHIFT[0], dy=SHIFT[1]):
    """``register.register`` followed by a registration error of the test's making: one plan region laid ``(dx, dy)`` m off, as
    the rule reader laid a storey off its core on the real projects (outline match instead of the stair)."""
    def wrapped(plans, reference, conflict, warnings):
        out = orig(plans, reference, conflict, warnings)
        for r in plans:
            if r.id == region_id:
                tf = list(r.transform_to_building)
                tf[2], tf[5] = tf[2] + dx, tf[5] + dy
                r.transform_to_building = tf
                reg = dict(r.registration)
                reg["shift_m"] = [reg["shift_m"][0] + dx, reg["shift_m"][1] + dy]
                reg["method"] = "outline_icp"
                reg.pop("candidates", None)
                r.registration = reg
                if r.id in out:
                    out[r.id] = affinity.translate(out[r.id], dx, dy)
        return out
    return wrapped


@pytest.fixture(scope="module")
def whole(tmp_path_factory):
    """The synthetic project read right, and read with L1's plan laid SHIFT off; a packet of the shifted reading."""
    base = tmp_path_factory.mktemp("r2_reading")
    right = base / "right"
    right.mkdir()
    P.run_project(PROJECTS / PROJECT, right, no_ai=True)
    wrong = base / "wrong"
    wrong.mkdir()
    with _registration_error():
        P.run_project(PROJECTS / PROJECT, wrong, no_ai=True)
    packet = base / "packet"
    PK.make(PROJECT, packet, reading=wrong, projects_dir=PROJECTS, loop_dir=base / "no_loop", log=lambda *_: None)
    return SimpleNamespace(base=base, right=right, wrong=wrong, packet=packet)


class _registration_error:
    """Context: the sheets stage's registration makes the test's error in it (put back in place on exit)."""

    def __enter__(self):
        self.real = RG.register
        RG.register = _shifting(self.real)
        return self

    def __exit__(self, *exc):
        RG.register = self.real
        return False


def _region(out, rid):
    sheets = _jload(Path(out) / "sheets.json")
    return next(r for r in sheets["regions"] if r["id"] == rid)


@needs_43
def test_item1_the_test_error_is_in_the_reading_and_the_rule_reader_does_not_see_it(whole):
    a, b = _region(whole.right, LEVEL1_REGION), _region(whole.wrong, LEVEL1_REGION)
    assert b["transform_to_building"][2] - a["transform_to_building"][2] == pytest.approx(SHIFT[0], abs=1e-3)
    assert b["transform_to_building"][5] - a["transform_to_building"][5] == pytest.approx(SHIFT[1], abs=1e-3)
    assert b["registration"]["method"] == "outline_icp"


@needs_43
def test_item1_verify_measures_the_shift_on_the_drawn_walls_and_carries_both_overlaps_and_the_counts(whole, tmp_path):
    path = _write(tmp_path, PROJECT, [_prop("a1", "stacking_anchor", ["f_L0_001", "f_L1_001"], {"levels": ["L0", "L1"]},
                                            "the same stair on both storeys")])
    res = VF.verify(PROJECT, whole.packet, path, tmp_path / "round1", PROJECTS)
    v = res["verdicts"][0]
    assert v["verdict"] != "rejected", v["message"]
    eff = v["effect"]
    assert eff["op"] == "stacking_anchor"
    assert eff["shift_m"] == [pytest.approx(-SHIFT[0], abs=0.02), pytest.approx(-SHIFT[1], abs=0.02)]
    ov = eff["wall_overlap"]
    assert ov["after"] > ov["before"] + 0.2                           # the shift brings the drawn walls back onto each other
    assert ov["drawn_walls"]["L1"]["drawn"] >= 4 and ov["drawn_walls"]["L0"]["drawn"] >= 4
    assert "inferred_left_out" in ov["drawn_walls"]["L1"]
    assert eff["anchor_a"]["thing"] == "f_L0_001" and eff["anchor_b"]["thing"] == "f_L1_001"
    assert eff["anchor_b"]["pin"]["box"] and len(eff["anchor_b"]["at"]) == 2
    assert "drawn_wall_overlap_does_not_fall" in [c["name"] for c in v["checks"]]
    assert "not applied" not in v["message"]                         # it is applied now, no longer recorded


def test_item1_inferred_walls_never_measure_a_registration():
    drawn = {"id": "w1", "evidence": [{"method": "vector"}]}
    derived = {"id": "w2", "evidence": [{"method": "derived"}]}
    hull = {"id": "w3", "inferred": True, "evidence": [{"method": "inferred", "rule": "hull_wall"}]}
    only_inferred_evidence = {"id": "w4", "evidence": [{"method": "inferred"}]}
    bare = {"id": "w5"}
    assert [VF.is_drawn_wall(w) for w in (drawn, derived, hull, only_inferred_evidence, bare)] == [True, True, False, False, False]


@needs_43
def test_item1_an_anchor_that_makes_the_drawn_walls_overlap_less_is_rejected_with_both_overlaps(whole, tmp_path, monkeypatch):
    """In the RIGHT reading the two stairs stack; the same pair, seen 3 m apart, would move L1 off its walls: it falls."""
    packet = tmp_path / "packet_right"
    PK.make(PROJECT, packet, reading=whole.right, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=lambda *_: None)
    path = _write(tmp_path, PROJECT, [_prop("a1", "stacking_anchor", ["f_L0_001", "f_L1_001"], {"levels": ["L0", "L1"]})])
    ok = VF.verify(PROJECT, packet, path, tmp_path / "r1", PROJECTS)["verdicts"][0]
    assert ok["verdict"] == "accepted_from_documents" and ok["changes_draft"] is False        # they stack in the right reading
    real = VF.level_centre

    def off(cx, t, level):
        c = real(cx, t, level)
        return (c[0] + 3.0, c[1]) if c and level == "L1" else c
    monkeypatch.setattr(VF, "level_centre", off)
    bad = VF.verify(PROJECT, packet, path, tmp_path / "r2", PROJECTS)["verdicts"][0]
    assert bad["verdict"] == "rejected"
    assert "falls" in bad["message"] and "drawn walls" in bad["message"]
    ov = bad["rejected_effect"]["wall_overlap"]
    assert ov["after"] < ov["before"] - VF.params()["anchor_overlap_drop"]
    assert any(c["name"] == "drawn_wall_overlap_does_not_fall" and not c["ok"] for c in bad["checks"])


# ---------------------------------------------------------------------------------------------------- apply: the pin
@pytest.fixture(scope="module")
def pinned(whole, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("r2_pin")
    path = _write(tmp, PROJECT, [_prop("a1", "stacking_anchor", ["f_L0_001", "f_L1_001"], {"levels": ["L0", "L1"]}, "the same stair"),
                                 _prop("a2", "stacking_anchor", ["f_L0_001", "f_L1_001"], {"levels": ["L0", "L1"]}, "the same stair again")])
    vdir = tmp / "round1"
    VF.verify(PROJECT, whole.packet, path, vdir, PROJECTS)
    with _registration_error():                    # the error is in the registration the pipeline makes: the pin must undo it
        res = AP.apply(PROJECT, whole.packet, vdir / "verdicts.json", vdir / "apply", PROJECTS)
    return SimpleNamespace(res=res, out=vdir / "apply", tmp=tmp)


@needs_43
def test_item1_an_accepted_anchor_moves_the_upper_level_back_through_the_registration_code(whole, pinned):
    rr = pinned.res["rerun"]
    outs = {o["id"]: o for o in rr["outcomes"]}
    assert outs["a1"]["outcome"] == "applied", outs["a1"]
    assert outs["a2"]["outcome"] == "applied" and outs["a2"]["changed"]["shift_m"] == outs["a1"]["changed"]["shift_m"]   # the same anchor: one move
    rerun = pinned.out / "rerun"
    mine, right, wrong = _region(rerun, LEVEL1_REGION), _region(whole.right, LEVEL1_REGION), _region(whole.wrong, LEVEL1_REGION)
    assert mine["registration"]["method"] == "agent_anchor"
    for i in (2, 5):                                                  # back on the right reading's frame (the stair is the anchor)
        assert mine["transform_to_building"][i] == pytest.approx(right["transform_to_building"][i], abs=0.05)
    ag = mine["registration"]["agent"]
    assert ag["decided_by"] == "agent" and ag["model"] == "test reader" and ag["decisions"] == ["a1"]
    assert ag["shift_m"] == [pytest.approx(-SHIFT[0], abs=0.05), pytest.approx(-SHIFT[1], abs=0.05)]
    assert ag["was"]["method"] == "outline_icp" and ag["anchors"] and "f_L0_001" in ag["anchors"][0]
    assert mine["registration"]["note"] and "stacking anchor" in mine["registration"]["note"]
    assert any("placed by the reasoning reader" in w and "moved (" in w for w in _jload(rerun / "sheets.json")["warnings"])
    del wrong


@needs_43
def test_item1_the_building_takes_the_pinned_registration(whole, pinned):
    """The self-check's RC2 and every stage after the sheets read the building's page transform: it is the pinned one."""
    right = _jload(whole.right / "building.json")
    mine = _jload(pinned.out / "rerun" / "building.json")

    def tf(b):
        return next(pg["transform_to_building"] for d in b["documents"] for pg in d.get("pages") or []
                    if pg.get("region_id") == LEVEL1_REGION)
    for i in (2, 5):
        assert tf(mine)[i] == pytest.approx(tf(right)[i], abs=0.05)
    assert any(o["id"] == "a1" and o["outcome"] == "applied" for o in mine["agent_reading"]["decisions"])


# ---------------------------------------------------------------------------------------------------- pure: rotation only from two anchors
def _fake_region(rid, tf, outline, level, order, title="1. Kat", box=(0, 0, 10, 10)):
    reg = {"method": "outline_icp", "rotation_deg": 0.0, "shift_m": [tf[2], tf[5]], "residual_m": 0.5, "matched": 3}
    return SimpleNamespace(id=rid, transform_to_building=list(tf), registration=reg, level={"id": level, "order": order},
                           box=box, title={"text": title}, outline=outline)


def _decision(did, a_region, b_region, a_at, b_at, thing_a, thing_b):
    pin = lambda r: {"box": list(r.box), "title": r.title["text"], "file": "x.dxf"}      # noqa: E731
    return {"id": did, "kind": "stacking_anchor", "label": "inferred", "model": "m", "round": 1, "reason": "same stair", "message": "ok",
            "effect": {"op": "stacking_anchor", "levels": [a_region.level["id"], b_region.level["id"]],
                       "anchor_a": {"thing": thing_a, "level": a_region.level["id"], "region": a_region.id, "pin": pin(a_region), "at": a_at},
                       "anchor_b": {"thing": thing_b, "level": b_region.level["id"], "region": b_region.id, "pin": pin(b_region), "at": b_at}}}


def _pin_case(b_tf, decs_at, pair_rotation=None, measured=None, counts=None):
    ref = _fake_region("r1", [1, 0, 0, 0, 1, 0], Polygon([(0, 0), (20, 0), (20, 10), (0, 10)]), "L0", 0, "Zemin Kat")
    low = _fake_region("r2", [1, 0, 0, 0, 1, 0], None, "L0", 0, "Zemin Kat", box=(30, 0, 40, 10))
    up = _fake_region("r3", b_tf, Polygon([(0, 0), (20, 0), (20, 10), (0, 10)]), "L1", 1, "1. Kat", box=(60, 0, 70, 10))
    outlines = {"r1": ref.outline, "r3": up.outline}
    # reference drawing: unit scale, building = drawing; the upper storey's drawing is its own with its own offset in b_tf
    decs = [_decision(f"d{i}", ref, up, a, b, f"ta{i}", f"tb{i}") for i, (a, b) in enumerate(decs_at)]
    for d in decs:
        if measured is not None:
            d["effect"]["measured"] = measured
        if counts:
            d["effect"]["wall_overlap"] = {"drawn_walls": counts}
    if pair_rotation is not None:
        for d in decs:
            d["effect"]["pair_rotation"] = pair_rotation
    pins = {"project": "x", "decisions": decs}
    warnings: list = []
    del low
    out = AGR.pin_registration([ref, up], ref, outlines, pins, warnings)
    return up, ref, out, warnings, outlines


def test_item1_one_anchor_gives_a_translation_only():
    # the upper drawing sits 3 m right and 1 m up of where the lower's anchor says; the anchor at drawing (5, 5) on the storey
    up, ref, out, warnings, _ = _pin_case([1, 0, 3.0, 0, 1, 1.0], [([5.0, 5.0], [5.0, 5.0])])
    assert out[0]["outcome"] == "applied", out
    assert up.registration["method"] == "agent_anchor" and up.registration["rotation_deg"] == pytest.approx(0.0)
    assert up.transform_to_building[2] == pytest.approx(0.0, abs=1e-3) and up.transform_to_building[5] == pytest.approx(0.0, abs=1e-3)
    assert up.registration["agent"]["shift_m"] == [-3.0, -1.0] and up.registration["agent"]["was"]["method"] == "outline_icp"
    assert warnings and "decided_by agent" in warnings[0] and "(-3.000, -1.000)" in warnings[0]


def test_item1_two_anchors_far_enough_apart_record_the_turn_and_move_by_the_shift_only():
    """Review of 9 Dec 2026 (B1): the ingest refuses a rotated region transform, so the turn is never applied, even when measured ok."""
    th = math.radians(2.0)
    c, s = math.cos(th), math.sin(th)
    ok = {"ok": True, "deg": -2.0, "why": "the turn keeps the overlap", "with": ["d0", "d1"]}
    up, ref, out, warnings, _ = _pin_case([c, -s, 1.0, s, c, -2.0], [([2.0, 5.0], [2.0, 5.0]), ([10.0, 5.0], [10.0, 5.0])], pair_rotation=ok)
    assert [o["outcome"] for o in out] == ["applied", "applied"], out
    assert up.registration["agent"]["rotation_deg"] == 0.0 and up.registration["rotation_deg"] == pytest.approx(0.0)
    # the transform keeps the drawing's own turn (shift only): the off-diagonal terms are the drawing's, not undone
    assert up.transform_to_building[1] == pytest.approx(-s, abs=1e-6) and up.transform_to_building[3] == pytest.approx(s, abs=1e-6)
    assert "recorded only" in out[0]["message"] and "keeps the overlap" in out[0]["message"]
    assert any("recorded only" in w for w in warnings)


def test_item1_a_registration_that_stays_a_shift_is_one_the_ingest_accepts_and_a_turned_one_is_refused():
    from wenart.ingest import pipeline as P

    th = math.radians(2.0)
    rec = SimpleNamespace(region_id="r1", region_transform=[math.cos(th), -math.sin(th), 1.0, math.sin(th), math.cos(th), -2.0],
                          units_override=1.0, format="dxf")
    assert P._region_origin(rec)[1] == "a rotated or skewed registration"
    rec.region_transform = [1.0, 0.0, 1.0, 0.0, 1.0, -2.0]
    assert P._region_origin(rec) == ((-1.0, 2.0), None)


def test_item1_a_measure_of_another_pair_is_not_borrowed():
    th = math.radians(2.0)
    c, s = math.cos(th), math.sin(th)
    other = {"ok": True, "deg": -2.0, "why": "belongs to d7 and d8", "with": ["d7", "d8"]}
    up, _, out, _, _ = _pin_case([c, -s, 1.0, s, c, -2.0], [([2.0, 5.0], [2.0, 5.0]), ([10.0, 5.0], [10.0, 5.0])], pair_rotation=other)
    assert "belongs to d7" not in out[0]["message"] and "not measured against the drawn walls" in out[0]["message"]


def test_item1_the_turn_is_recorded_with_the_verifiers_reason_when_it_falls():
    th = math.radians(2.0)
    c, s = math.cos(th), math.sin(th)
    anchors = [([2.0, 5.0], [2.0, 5.0]), ([10.0, 5.0], [10.0, 5.0])]
    up, _, out, _, _ = _pin_case([c, -s, 1.0, s, c, -2.0], anchors)
    assert up.registration["agent"]["rotation_deg"] == 0.0 and "not measured against the drawn walls" in out[0]["message"]
    up, _, out, _, _ = _pin_case([c, -s, 1.0, s, c, -2.0], anchors,
                                 pair_rotation={"ok": False, "deg": -2.0, "with": ["d0", "d1"],
                                                "why": "the turn lowers the overlap of the drawn walls from 0.58 to 0.10"})
    assert up.registration["agent"]["rotation_deg"] == 0.0 and "lowers the overlap" in out[0]["message"]


def test_item1_a_second_anchor_too_close_or_two_different_distances_gives_no_rotation():
    up, _, out, warnings, _ = _pin_case([1, 0, 3.0, 0, 1, 1.0], [([5.0, 5.0], [5.0, 5.0]), ([5.5, 5.0], [5.5, 5.0])])
    assert out[0]["outcome"] == "applied" and up.registration["agent"]["rotation_deg"] == 0.0
    assert "no rotation" in out[0]["message"]
    # two anchors 8 m apart on the lower storey but 4 m on the upper: no rigid pair
    up2, _, out2, _, _ = _pin_case([1, 0, 3.0, 0, 1, 1.0], [([2.0, 5.0], [2.0, 5.0]), ([10.0, 5.0], [6.0, 5.0])])
    assert up2.registration["agent"]["rotation_deg"] == 0.0 and "no rigid pair" in out2[0]["message"]


def test_item1_anchors_that_already_stack_confirm_and_a_wrong_pin_or_the_reference_is_refused():
    up, _, out, _, _ = _pin_case([1, 0, 0.0, 0, 1, 0.0], [([5.0, 5.0], [5.0, 5.0])])
    assert out[0]["outcome"] == "confirmed" and up.registration["method"] == "outline_icp"
    # a region whose box is not the one the reader measured
    ref = _fake_region("r1", [1, 0, 0, 0, 1, 0], None, "L0", 0, "Zemin Kat")
    up = _fake_region("r3", [1, 0, 3, 0, 1, 1], None, "L1", 1, "1. Kat", box=(60, 0, 70, 10))
    d = _decision("d0", ref, up, [5.0, 5.0], [5.0, 5.0], "ta", "tb")
    d["effect"]["anchor_b"]["pin"]["box"] = [0, 0, 99, 99]
    got = AGR.pin_registration([ref, up], ref, {}, {"project": "x", "decisions": [d]}, [])
    assert got[0]["outcome"] == "failed" and "box" in got[0]["message"]
    # the reference never moves
    d2 = _decision("d1", up, ref, [5.0, 5.0], [5.0, 5.0], "ta", "tb")
    got = AGR.pin_registration([ref, up], ref, {}, {"project": "x", "decisions": [d2]}, [])
    assert got[0]["outcome"] == "failed" and "reference" in got[0]["message"]
    # an older file (round R1) names no drawn place: recorded
    d3 = _decision("d2", ref, up, [5.0, 5.0], [5.0, 5.0], "ta", "tb")
    d3["effect"].pop("anchor_a")
    d3["effect"].pop("anchor_b")
    assert AGR.pin_registration([ref, up], ref, {}, {"project": "x", "decisions": [d3]}, [])[0]["outcome"] == "recorded"


def test_item1_the_accepted_contract_checks_the_anchor_places():
    d = {"id": "d", "kind": "stacking_anchor", "label": "inferred", "model": "m", "round": 1, "reason": "r", "message": "m", "decided_by": "agent",
         "effect": {"op": "stacking_anchor", "levels": ["L0", "L1"],
                    "anchor_a": {"thing": "a", "region": "r1", "at": [1.0, 2.0], "pin": {}}, "anchor_b": {"thing": "b", "region": "r2", "at": [1.0, 2.0]}}}
    doc = {"project": "p", "round": 1, "model": "m", "decisions": [d]}
    assert C.check_accepted(doc) == []
    d["effect"]["anchor_b"]["at"] = "here"
    assert any("not a place" in x for x in C.check_accepted(doc))
    d["effect"].pop("anchor_b")
    assert any("anchor_b is missing" in x for x in C.check_accepted(doc))
    d["effect"].pop("anchor_a")
    assert C.check_accepted(doc) == []                                # an older file: no places, recorded by the pipeline


# ------------------------------------------------------------------------------------------- the turn is measured by the verifier
def _walls_cx(lower, upper, rooms=()):
    """A source with two storeys of drawn walls (``[(a, b), ...]`` in building metres) and a verifier context."""
    from wenart.reading_agent import BUILTIN
    from wenart.reading_agent.source import Source

    walls = []
    for lid, segs in (("L0", lower), ("L1", upper)):
        for i, (a, b) in enumerate(segs):
            walls.append({"id": f"w_{lid}_{i + 1:03d}", "level_id": lid, "start": list(a), "end": list(b), "thickness": 0.2,
                          "evidence": [{"method": "vector", "file": "x.dxf", "entity": f"LINE:{i}"}]})
    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}], "walls": walls, "rooms": list(rooms),
         "openings": [], "furniture": [], "level_marks": [], "documents": [], "site": {}}
    return VF.Ctx(Source("p", b, {}), {"self_check": {"findings": []}, "loop_findings": {"rows": []}, "completions": []}, [], dict(BUILTIN))


def _house(move=lambda q: q):
    segs = [((0, 0), (20, 0)), ((20, 0), (20, 10)), ((20, 10), (0, 10)), ((0, 10), (0, 0)), ((10, 0), (10, 10)), ((0, 5), (20, 5))]
    return [(move(a), move(b)) for a, b in segs]


def _anchor_verdict(vid, things, a, b):
    shift = [a[0] - b[0], a[1] - b[1]]
    return {"id": vid, "kind": "stacking_anchor", "verdict": VF.INFERRED, "changes_draft": True, "message": "shifts",
            "effect": {"op": "stacking_anchor", "levels": ["L0", "L1"], "things": things, "shift_m": shift,
                       "centres_m": {"a": list(a), "b": list(b)}}}


def test_item1_a_real_turn_is_measured_and_kept_and_a_noise_turn_is_refused():
    th = math.radians(2.0)

    def turned(q):                       # the upper storey: the lower turned 2 degrees about the origin and moved (1, -2)
        return (math.cos(th) * q[0] - math.sin(th) * q[1] + 1.0, math.sin(th) * q[0] + math.cos(th) * q[1] - 2.0)

    cx = _walls_cx(_house(), _house(turned))
    a0, a1 = (2.0, 2.0), (18.0, 8.0)
    done = {0: _anchor_verdict("p1", ["ta0", "tb0"], a0, turned(a0)), 1: _anchor_verdict("p2", ["ta1", "tb1"], a1, turned(a1))}
    VF.pair_rotations(cx, done)
    pr = done[0]["effect"]["pair_rotation"]
    assert pr["ok"] is True and pr["deg"] == pytest.approx(-2.0, abs=0.01) and pr["overlap_with_turn"] > pr["overlap_shift_only"] + 0.2, pr
    assert done[1]["effect"]["pair_rotation"] is pr and "a turn of -2.00 degrees" in done[0]["message"]

    # the same pair of anchors on a storey that is only moved: the second anchor is read 0.35 m off (a drawn stair centre is not exact)
    cx2 = _walls_cx(_house(), _house(lambda q: (q[0] + 1.0, q[1] - 2.0)))
    b0, b1 = (a0[0] + 1.0, a0[1] - 2.0), (a1[0] + 1.0, a1[1] - 2.0 + 0.35)
    done2 = {0: _anchor_verdict("p1", ["ta0", "tb0"], a0, b0), 1: _anchor_verdict("p2", ["ta1", "tb1"], a1, b1)}
    VF.pair_rotations(cx2, done2)
    pr2 = done2[0]["effect"]["pair_rotation"]
    assert pr2["ok"] is False and pr2["deg"] != 0 and pr2["overlap_with_turn"] < pr2["overlap_shift_only"] - 0.02, pr2
    assert "lowers the overlap" in pr2["why"]


def test_item1_no_turn_for_one_anchor_the_same_things_twice_or_too_few_drawn_walls():
    cx = _walls_cx(_house(), _house())
    a0 = (2.0, 2.0)
    one = {0: _anchor_verdict("p1", ["ta0", "tb0"], a0, a0)}
    VF.pair_rotations(cx, one)
    assert "pair_rotation" not in one[0]["effect"]
    twice = {0: _anchor_verdict("p1", ["ta0", "tb0"], a0, a0), 1: _anchor_verdict("p2", ["ta0", "tb0"], a0, a0)}
    VF.pair_rotations(cx, twice)
    assert "pair_rotation" not in twice[0]["effect"]
    close = {0: _anchor_verdict("p1", ["ta0", "tb0"], a0, a0), 1: _anchor_verdict("p2", ["ta1", "tb1"], (2.5, 2.0), (2.5, 2.0))}
    VF.pair_rotations(cx, close)
    assert close[0]["effect"]["pair_rotation"]["ok"] is False and "no rotation" in close[0]["effect"]["pair_rotation"]["why"]
    few = _walls_cx(_house()[:2], _house()[:2])
    th = math.radians(1.0)
    b1 = (math.cos(th) * 18 - math.sin(th) * 8, math.sin(th) * 18 + math.cos(th) * 8)
    d3 = {0: _anchor_verdict("p1", ["ta0", "tb0"], (0.0, 0.0), (0.0, 0.0)), 1: _anchor_verdict("p2", ["ta1", "tb1"], (18.0, 8.0), b1)}
    VF.pair_rotations(few, d3)
    assert d3[0]["effect"]["pair_rotation"]["ok"] is False and "too few drawn walls" in d3[0]["effect"]["pair_rotation"]["why"]


def test_item1_the_contract_checks_the_turn_record_and_the_centres():
    d = {"id": "d", "kind": "stacking_anchor", "label": "inferred", "model": "m", "round": 1, "reason": "r", "message": "m", "decided_by": "agent",
         "effect": {"op": "stacking_anchor", "levels": ["L0", "L1"], "pair_rotation": {"ok": True}, "centres_m": {"a": [1.0, 2.0], "b": [1.0, 2.5]},
                    "anchor_a": {"thing": "a", "region": "r1", "at": [1.0, 2.0], "pin": {}}, "anchor_b": {"thing": "b", "region": "r2", "at": [1.0, 2.0]}}}
    doc = {"project": "p", "round": 1, "model": "m", "decisions": [d]}
    assert C.check_accepted(doc) == []
    d["effect"]["pair_rotation"] = {"ok": "yes"}
    d["effect"]["centres_m"] = {"a": [1.0], "b": [1.0, 2.5]}
    got = C.check_accepted(doc)
    assert any("pair_rotation" in x for x in got) and any("centres_m" in x for x in got), got


def test_item1_an_anchor_that_comes_as_a_question_answer_is_measured_like_any_other():
    assert VF.is_anchor_rec({"kind": "stacking_anchor"}) and VF.is_anchor_rec({"kind": "question_answer", "answer": {"as": "stacking_anchor"}})
    assert not VF.is_anchor_rec({"kind": "question_answer", "answer": {"as": "keep"}}) and not VF.is_anchor_rec({"kind": "storey"})
    th = math.radians(2.0)

    def turned(q):
        return (math.cos(th) * q[0] - math.sin(th) * q[1] + 1.0, math.sin(th) * q[0] + math.cos(th) * q[1] - 2.0)

    cx = _walls_cx(_house(), _house(turned))
    a0, a1 = (2.0, 2.0), (18.0, 8.0)
    done = {0: dict(_anchor_verdict("p1", ["ta0", "tb0"], a0, turned(a0)), kind="question_answer"),
            1: dict(_anchor_verdict("p2", ["ta1", "tb1"], a1, turned(a1)), kind="stacking_anchor")}
    VF.pair_rotations(cx, done)
    assert done[0]["effect"]["pair_rotation"]["ok"] is True


def test_review_b3_a_downward_chain_is_pinned_from_the_level_it_rests_on_and_a_stair_layer_plan_follows():
    """L-1 rests on L0 (the reference), L-2 rests on L-1: L-2 must move after L-1 (its order is lower, so a sort by level order puts it
    first). A plan the rule reader laid on the stairs of L-1 (``stair_layer``) follows L-1's pin."""
    box = {"r1": (0, 0, 10, 10), "r2": (30, 0, 40, 10), "r3": (60, 0, 70, 10), "r4": (90, 0, 100, 10)}
    ref = _fake_region("r1", [1, 0, 0, 0, 1, 0], None, "L0", 0, "Zemin Kat", box=box["r1"])
    mid = _fake_region("r2", [1, 0, 2.0, 0, 1, 0.0], None, "L-1", -1, "Bodrum", box=box["r2"])
    low = _fake_region("r3", [1, 0, 5.0, 0, 1, 1.0], None, "L-2", -2, "2. Bodrum", box=box["r3"])
    fol = _fake_region("r4", [1, 0, 7.0, 0, 1, 3.0], Polygon([(0, 0), (4, 0), (4, 4), (0, 4)]), "L-1b", -1, "Bodrum 2", box=box["r4"])
    fol.registration = {"method": "stair_layer", "rotation_deg": 0.0, "shift_m": [7.0, 3.0], "residual_m": 0.5, "matched": 3,
                        "stair_layer": {"target": "r2", "share": 0.9, "second": 0.1, "points": 40}}
    d0 = _decision("d0", ref, mid, [5.0, 5.0], [5.0, 5.0], "ta0", "tb0")      # r2 is 2 m right of where the reference's anchor says
    d1 = _decision("d1", mid, low, [8.0, 8.0], [8.0, 8.0], "ta1", "tb1")      # r3 rests on r2
    pins = {"project": "x", "decisions": [d1, d0]}                           # the order of the file is the wrong way round too
    warnings: list = []
    outlines = {"r4": fol.outline}
    out = AGR.pin_registration([ref, mid, low, fol], ref, outlines, pins, warnings)
    assert {o["outcome"] for o in out} == {"applied"}, out
    assert mid.transform_to_building[2] == pytest.approx(0.0) and mid.transform_to_building[5] == pytest.approx(0.0)
    # r3's anchor (8, 8) lands on r2's anchor (8, 8) of the MOVED frame: the shift is (-5, -1), not (-3, -1)
    assert low.transform_to_building[2] == pytest.approx(0.0) and low.transform_to_building[5] == pytest.approx(0.0)
    assert fol.transform_to_building[2] == pytest.approx(5.0) and fol.transform_to_building[5] == pytest.approx(3.0)
    assert fol.registration["followed"]["target"] == "r2" and fol.registration["method"] == "stair_layer"
    assert outlines["r4"].bounds[0] == pytest.approx(-2.0)
    assert any("r4 follows r2" in w for w in warnings)


def test_review_b3_anchors_that_rest_on_each_other_are_refused():
    a = _fake_region("r2", [1, 0, 2.0, 0, 1, 0.0], None, "L1", 1, "1. Kat", box=(30, 0, 40, 10))
    b = _fake_region("r3", [1, 0, 5.0, 0, 1, 1.0], None, "L2", 2, "2. Kat", box=(60, 0, 70, 10))
    ref = _fake_region("r1", [1, 0, 0, 0, 1, 0], None, "L0", 0, "Zemin Kat", box=(0, 0, 10, 10))
    pins = {"project": "x", "decisions": [_decision("d0", a, b, [1.0, 1.0], [1.0, 1.0], "t0", "t1"),
                                          _decision("d1", b, a, [1.0, 1.0], [1.0, 1.0], "t2", "t3")]}
    out = AGR.pin_registration([ref, a, b], ref, {}, pins, [])
    assert {o["outcome"] for o in out} == {"failed"} and "rest on each other" in out[0]["message"]


# ---------------------------------------------------------------------------------------------------- review of 9 Dec 2026: S1 anchors
def _room_anchor_cx(lower, upper, shift):
    """Two storeys of drawn walls and one room on each (centres 5, 5 and 5 + shift): the anchor is the pair of rooms."""
    sq = lambda x, y: [[x - 2, y - 2], [x + 2, y - 2], [x + 2, y + 2], [x - 2, y + 2]]      # noqa: E731
    return _walls_cx(lower, upper, [{"id": "r_L0_001", "level_id": "L0", "room_type": "stair", "label": "A", "polygon": sq(5.0, 5.0)},
                                    {"id": "r_L1_001", "level_id": "L1", "room_type": "stair", "label": "A",
                                     "polygon": sq(5.0 + shift[0], 5.0 + shift[1])}])


def _room_anchor(cx):
    return VF.v_stacking_anchor(cx, {"id": "a", "kind": "stacking_anchor", "points_at": ["r_L0_001", "r_L1_001"],
                                     "answer": {"levels": ["L0", "L1"]}})


def test_review_s1_a_measured_shift_without_gain_that_no_other_placement_agrees_with_is_rejected():
    far = _house(lambda q: (q[0] + 100.0, q[1]))                       # the upper walls lie nowhere near the lower: no shift of 3 m measures
    verdict, msg, checks, effect, _ = _room_anchor(_room_anchor_cx(_house(), far, (3.0, 0.0)))
    assert verdict == VF.REJECTED and "none of the other placements agrees" in msg, msg
    assert effect["measured"] is True
    assert not next(c for c in checks if c["name"] == "a_measure_supports_the_shift")["ok"]
    # the same shift that does lift the overlap stays an inference (it is measured, nothing else agrees)
    verdict, msg, _, effect, _ = _room_anchor(_room_anchor_cx(_house(), _house(lambda q: (q[0] + 3.0, q[1])), (3.0, 0.0)))
    assert verdict == VF.INFERRED and effect["measured"] is True and effect["wall_overlap"]["after"] > effect["wall_overlap"]["before"] + 0.2


def test_review_s1_with_too_few_drawn_walls_the_verdict_says_not_measured_and_the_pin_is_not_applied():
    few = _house()[:2]
    verdict, msg, _, effect, changes = _room_anchor(_room_anchor_cx(few, few, (3.0, 0.0)))
    assert verdict == VF.INFERRED and effect["measured"] is False and "too few to measure" in msg and changes is True
    up, ref, out, warnings, _ = _pin_case([1, 0, 3.0, 0, 1, 1.0], [([5.0, 5.0], [5.0, 5.0])], measured=False)
    assert out[0]["outcome"] == "recorded" and "not measured" in out[0]["message"], out
    assert up.registration["method"] == "outline_icp" and up.transform_to_building[2] == 3.0          # nothing moved
    assert any("not measured" in w for w in warnings)
    # a decision of an earlier round says nothing about it: it is applied, but the registration does not count as measured
    up, _, out, _, _ = _pin_case([1, 0, 3.0, 0, 1, 1.0], [([5.0, 5.0], [5.0, 5.0])])
    assert out[0]["outcome"] == "applied" and up.registration["agent"]["measured"] is False
    # drawn wall counts without the flag are read against anchor_walls_min
    up, _, out, _, _ = _pin_case([1, 0, 3.0, 0, 1, 1.0], [([5.0, 5.0], [5.0, 5.0])],
                                 counts={"L0": {"drawn": 12}, "L1": {"drawn": 2}})
    assert out[0]["outcome"] == "recorded"
    up, _, out, _, _ = _pin_case([1, 0, 3.0, 0, 1, 1.0], [([5.0, 5.0], [5.0, 5.0])], measured=True)
    assert out[0]["outcome"] == "applied" and up.registration["agent"]["measured"] is True


def test_review_s1_a_registration_holds_for_an_agent_anchor_only_when_it_was_measured():
    from wenart.ingest import pipeline as P

    base = {"method": "agent_anchor", "residual_m": 4.0}
    assert P.registration_holds(dict(base, agent={"measured": True})) is True
    assert P.registration_holds(dict(base, agent={"measured": False})) is False        # falls to the residual of a placed level
    assert P.registration_holds(dict(base)) is False
    assert P.registration_holds(dict(base, residual_m=0.4)) is True                    # a small residual holds as for any placed level
    assert P.registration_holds({"method": "reference"}) is True


def test_review_s1_of_two_anchors_the_verdict_says_which_was_used_and_how_the_other_stands():
    # the second anchor lies 0.02 m off the first one's placement: confirmed within; a third one 1.5 m off: differs by
    up, _, out, _, _ = _pin_case([1, 0, 3.0, 0, 1, 1.0], [([5.0, 5.0], [5.0, 5.0]), ([8.0, 5.0], [8.0, 5.02]), ([2.0, 5.0], [2.0, 6.5])])
    assert [o["outcome"] for o in out] == ["applied"] * 3
    assert "d0 is the anchor used" in out[0]["message"]
    assert "d0 is the anchor used" in out[1]["message"] and "confirmed within 0.020 m" in out[1]["message"], out[1]["message"]
    assert "differs by 1.50 m" in out[2]["message"], out[2]["message"]
    # one anchor: nothing to say about the others
    _, _, one, _, _ = _pin_case([1, 0, 3.0, 0, 1, 1.0], [([5.0, 5.0], [5.0, 5.0])])
    assert "anchor used" not in one[0]["message"]


def test_review_s1_the_contract_checks_the_measured_flag():
    d = {"id": "d", "kind": "stacking_anchor", "label": "inferred", "model": "m", "round": 1, "reason": "r", "message": "m", "decided_by": "agent",
         "effect": {"op": "stacking_anchor", "levels": ["L0", "L1"], "measured": "yes"}}
    assert any("effect.measured" in x for x in C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [d]}))
    d["effect"]["measured"] = False
    assert C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [d]}) == []


def test_review_p2_s4_an_anchor_on_a_follower_waits_for_it_and_a_follower_of_a_follower_moves():
    box = {"r1": (0, 0, 10, 10), "r2": (30, 0, 40, 10), "r4": (90, 0, 100, 10), "r5": (120, 0, 130, 10), "r6": (150, 0, 160, 10)}
    ref = _fake_region("r1", [1, 0, 0, 0, 1, 0], None, "L0", 0, "Zemin Kat", box=box["r1"])
    mid = _fake_region("r2", [1, 0, 2.0, 0, 1, 0.0], None, "L1", 1, "1. Kat", box=box["r2"])
    fol = _fake_region("r4", [1, 0, 7.0, 0, 1, 3.0], None, "L1b", 1, "1. Kat B", box=box["r4"])
    fol.registration = {"method": "stair_layer", "rotation_deg": 0.0, "shift_m": [7.0, 3.0], "residual_m": 0.5, "matched": 3,
                        "stair_layer": {"target": "r2", "share": 0.9, "second": 0.1, "points": 40}}
    top = _fake_region("r5", [1, 0, 10.0, 0, 1, 10.0], None, "L2", 2, "2. Kat", box=box["r5"])
    fol2 = _fake_region("r6", [1, 0, 9.0, 0, 1, 5.0], None, "L1c", 1, "1. Kat C", box=box["r6"])
    fol2.registration = {"method": "stair_layer", "rotation_deg": 0.0, "shift_m": [9.0, 5.0], "residual_m": 0.5, "matched": 3,
                         "stair_layer": {"target": "r4", "share": 0.9, "second": 0.1, "points": 40}}
    d0 = _decision("d0", ref, mid, [5.0, 5.0], [5.0, 5.0], "ta0", "tb0")       # r2 moves by (-2, 0)
    d2 = _decision("d2", fol, top, [3.0, 3.0], [3.0, 3.0], "ta2", "tb2")       # r5 rests on r4, which follows r2
    warnings: list = []
    out = AGR.pin_registration([ref, mid, fol, top, fol2], ref, {}, {"project": "x", "decisions": [d2, d0]}, warnings)
    assert {o["outcome"] for o in out} == {"applied"}, out
    # r4 stands at (5, 3) after following r2; r5's anchor (3, 3) in the drawing of r4 is at (8, 6): r5 (10, 10) + (3, 3) = (13, 13) moves by (-5, -7)
    assert fol.transform_to_building[2] == pytest.approx(5.0) and fol.transform_to_building[5] == pytest.approx(3.0)
    assert top.transform_to_building[2] == pytest.approx(5.0) and top.transform_to_building[5] == pytest.approx(3.0)
    # the plan laid on the follower follows too
    assert fol2.transform_to_building[2] == pytest.approx(7.0) and fol2.transform_to_building[5] == pytest.approx(5.0)
    assert fol2.registration["followed"]["target"] == "r4" and any("r6 follows r4" in w for w in warnings)
