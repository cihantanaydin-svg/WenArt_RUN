"""Round R5 (10 Dec 2026): what the readers could not say in round 4 (phase 2).

One section per cause of ``docs/progress.md`` "Round R5"; each test has the wrong case that failed on the code of round R4.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest
from shapely.geometry import Polygon

import test_roundR4_reading_agent_20261210 as R4
from wenart.ingest import agent_reading as AGR
from wenart.reading_agent import verify as VF


# ------------------------------------------------------------------------------------------------------ cause 1: a room closes from the walls of its own round
HULL = {"id": "ph", "kind": "completion", "points_at": ["ib_L0_001"], "answer": {"completion": "hull_wall"}, "reason": "the north wall is drawn", "confidence": 0.8}


def test_cause1_a_hull_wall_completion_on_a_drawn_line_is_a_wall_of_the_round_and_comes_before_the_room():
    from wenart.reading_agent import order as OD
    from wenart.reading_agent import verify as VF

    cx = R4._cx_file(R4._open_box())
    assert VF.tier_of(HULL, cx) == 1 and VF.tier_of(R4.ROOM, cx) == 2
    assert OD.tier_of_rec(HULL) == 2, "no resolver: nothing is known of what it points at, it stays in the rest (a level or a room is no line)"
    done = VF.verify_all(cx, [R4.ROOM, HULL])                      # the room is listed BEFORE the wall it rests on
    assert done[1]["verdict"] != VF.REJECTED and done[1]["effect"]["op"] == "line_role" and done[1]["effect"]["completion"] == "hull_wall", done[1]["message"]
    assert done[0]["verdict"] == VF.INFERRED and done[0]["effect"]["op"] == "room_add", done[0]["message"]
    rest = done[0]["effect"]["rests_on"]
    assert [x["proposal"] for x in rest] == ["ph"] and "rests on the accepted proposal(s) ph" in done[0]["message"]
    # the apply side agrees: the verdict's effect is a wall of a wall role (tier 1)
    assert OD.tier_of_effect(done[1]["effect"]) == 1


def test_cause1_without_that_wall_the_room_is_still_rejected_and_the_message_names_the_open_ends():
    from wenart.reading_agent import verify as VF

    alone = VF.verify_all(R4._cx_file(R4._open_box()), [R4.ROOM])
    assert alone[0]["verdict"] == VF.REJECTED and "no closed face" in alone[0]["message"]
    assert "free wall ends near the label" in alone[0]["message"], alone[0]["message"]
    assert "(0, 5)" in alone[0]["message"] and "(5, 5)" in alone[0]["message"], "the two ends the north wall would join are named"


def test_cause1_the_open_end_threshold_is_named_in_the_defaults_and_in_the_builtin_set():
    from wenart.reading_agent import BUILTIN, params

    p = params()
    for k in ("room_open_end_reach_m", "room_open_end_count"):
        assert k in BUILTIN and p[k] == BUILTIN[k]


# ------------------------------------------------------------------------------------------------------ cause 2: a storey drawn mirrored
import test_roundR2_reading_agent_20261209 as R2


def _asym_house(move=lambda q: q):
    """A plan that is NOT its own mirror image: the outer box, a full partition at x = 6 and a short one at y = 3 east of it."""
    segs = [((0, 0), (20, 0)), ((20, 0), (20, 10)), ((20, 10), (0, 10)), ((0, 10), (0, 0)), ((6, 0), (6, 10)), ((6, 3), (20, 3)), ((12, 3), (12, 10))]
    return [(move(a), move(b)) for a, b in segs]


def _mirror_up(q):
    return (20.0 - q[0] + 1.0, q[1] - 2.0)                      # the lower plan mirrored about x = 10, then moved (1, -2)


A0, A1 = (3.0, 2.0), (16.0, 8.0)                                # the lift and the stair on the lower storey


def _mirror_case(second_checks=None, second_verdict=None):
    cx = R2._walls_cx(_asym_house(), _asym_house(_mirror_up))
    v0 = R2._anchor_verdict("p1", ["ta0", "tb0"], A0, _mirror_up(A0))
    v1 = R2._anchor_verdict("p2", ["ta1", "tb1"], A1, _mirror_up(A1))
    if second_verdict:
        v1["verdict"] = second_verdict
        v1["message"] = "alone: the overlap of the drawn walls falls"
        v1["checks"] = second_checks or []
    return cx, {0: v0, 1: v1}


def test_cause2_two_anchor_pairs_that_land_on_the_wrong_side_demand_a_mirror_the_walls_measure_it():
    from wenart.sheets import register as RG

    cx, done = _mirror_case()
    VF.mirror_pairs(cx, done)
    pf = done[0]["effect"]["pair_flip"]
    assert pf["kind"] == "x" and pf["axis_deg"] == pytest.approx(90.0, abs=0.01) and pf["ok"] and pf["applied"], pf
    assert pf["overlap_with_flip"] > 0.95 and pf["overlap_with_flip"] > pf["overlap_shift_only"] + 0.2, pf
    assert done[1]["effect"]["pair_flip"] is pf and done[0]["effect"]["mirrored"] and done[1]["effect"]["mirrored"]
    assert "MIRROR IMAGE" in done[0]["message"] and "inferred" in done[0]["message"]
    # the pure rule: the reflection that lays the second pair on the first, about the axis at the mean of the two pair directions
    fl, _ = RG.anchor_flip(A0, _mirror_up(A0), A1, _mirror_up(A1), cx.p)
    assert fl["kind"] == "x" and fl["residual_m"] < 1e-6


def test_cause2_the_second_anchor_that_failed_the_wall_overlap_alone_is_accepted_as_one_half_of_the_mirror():
    cx, done = _mirror_case(second_checks=[{"name": "drawn_wall_overlap_does_not_fall", "ok": False}], second_verdict=VF.REJECTED)
    VF.mirror_pairs(cx, done)
    assert done[1]["verdict"] == VF.INFERRED and done[1]["label"] == "inferred" and done[1]["changes_draft"], done[1]
    assert any(c["name"] == "mirrored_storey_explains_it" and c["ok"] for c in done[1]["checks"])
    assert not any(c["name"] == "drawn_wall_overlap_does_not_fall" for c in done[1]["checks"])
    # a second anchor refused for another reason (a different kind of thing) is no half of a mirror
    cx2, d2 = _mirror_case(second_checks=[{"name": "same_kind_of_thing", "ok": False}], second_verdict=VF.REJECTED)
    VF.mirror_pairs(cx2, d2)
    assert d2[1]["verdict"] == VF.REJECTED and "pair_flip" not in d2[0]["effect"]


def test_cause2_one_anchor_alone_never_flips_and_a_turn_or_a_shift_is_never_read_as_a_mirror():
    cx, done = _mirror_case()
    one = {0: done[0]}
    VF.mirror_pairs(cx, one)
    VF.pair_rotations(cx, one)
    assert "pair_flip" not in one[0]["effect"] and not one[0]["effect"].get("mirrored")
    th = math.radians(2.0)

    def turned(q):
        return (math.cos(th) * q[0] - math.sin(th) * q[1] + 1.0, math.sin(th) * q[0] + math.cos(th) * q[1] - 2.0)

    cxt = R2._walls_cx(_asym_house(), _asym_house(turned))
    dt = {0: R2._anchor_verdict("p1", ["ta0", "tb0"], A0, turned(A0)), 1: R2._anchor_verdict("p2", ["ta1", "tb1"], A1, turned(A1))}
    VF.mirror_pairs(cxt, dt)
    assert dt[0]["effect"]["pair_flip"]["applied"] is False and not dt[0]["effect"].get("mirrored"), dt[0]["effect"]["pair_flip"]
    cxm = R2._walls_cx(_asym_house(), _asym_house(lambda q: (q[0] + 1.0, q[1] - 2.0)))
    dm = {0: R2._anchor_verdict("p1", ["ta0", "tb0"], A0, (A0[0] + 1, A0[1] - 2)),
          1: R2._anchor_verdict("p2", ["ta1", "tb1"], A1, (A1[0] + 1, A1[1] - 2 + 0.1))}
    VF.mirror_pairs(cxm, dm)
    assert dm[0]["effect"]["pair_flip"]["applied"] is False and not dm[0]["effect"].get("mirrored"), dm[0]["effect"]["pair_flip"]


def test_cause2_an_axis_that_is_not_the_drawings_own_is_recorded_not_applied():
    from wenart.sheets import register as RG

    cx, _ = _mirror_case()
    a0, a1 = (3.0, 2.0), (16.0, 8.0)
    F = RG.reflection_matrix(30.0)

    def refl(q):                       # the lower pair mirrored about a diagonal axis: a reflection, but no axis of the drawing
        x, y = q[0] - a0[0], q[1] - a0[1]
        return (float(F[0, 0] * x + F[0, 1] * y) + 7.0, float(F[1, 0] * x + F[1, 1] * y) + 1.0)
    fl, _ = RG.anchor_flip(a0, refl(a0), a1, refl(a1), cx.p)
    assert fl is not None and fl["kind"] is None, fl
    # two distances that differ by more than the tolerance are no rigid pair: no mirror
    none, why = RG.anchor_flip(a0, a0, a1, (a1[0] + 1.0, a1[1]), cx.p)
    assert none is None and "reflection" in why


def test_cause2_the_pin_mirrors_the_region_transform_and_records_it_as_inferred():
    from wenart.sheets import register as RG

    # the lower plan is the reference (drawing = building); the upper drawing stands 3 m right and 1 m up and is the lower's mirror image about x = 15
    a0, a1 = (4.0, 3.0), (16.0, 7.0)
    b0, b1 = (23.0, 2.0), (11.0, 6.0)                            # drawing places: building = drawing + (3, 1) = (26, 3), (14, 7)
    outline = Polygon([(0, 0), (20, 0), (20, 10), (0, 10)])
    ref = R2._fake_region("r1", [1, 0, 0, 0, 1, 0], outline, "L0", 0, "Zemin Kat")

    def upper():
        return R2._fake_region("r3", [1, 0, 3.0, 0, 1, 1.0], outline, "L1", 1, "1. Kat", box=(60, 0, 70, 10))
    pf = {"ok": True, "applied": True, "kind": "x", "axis_deg": 90.0, "pivot": [26.0, 3.0], "with": ["d0", "d1"], "why": "the mirror lifts the overlap"}

    def decs(up, flip):
        out = [R2._decision("d0", ref, up, list(a0), list(b0), "ta0", "tb0"), R2._decision("d1", ref, up, list(a1), list(b1), "ta1", "tb1")]
        for d in out:
            d["effect"]["measured"] = True
            d["effect"]["pair_flip"] = flip
        return out
    up = upper()
    out = AGR.pin_registration([ref, up], ref, {"r1": ref.outline, "r3": up.outline}, {"project": "x", "decisions": decs(up, pf)}, [])
    assert [o["outcome"] for o in out] == ["applied", "applied"], out
    assert up.transform_to_building == pytest.approx([-1.0, 0.0, 27.0, 0.0, 1.0, 1.0], abs=1e-3), up.transform_to_building
    reg = up.registration
    assert reg["mirrored"] is True and reg["inferred"] == "mirrored" and reg["flip_axis_deg"] == 90.0 and "MIRRORED" in reg["note"]
    for q, want in ((b0, a0), (b1, a1)):
        got = RG.building_point(up, q)
        assert got == pytest.approx(want, abs=1e-3), (q, got, want)
    assert out[0]["changed"]["mirrored"] is True and "MIRRORED" in out[0]["message"]
    # one anchor alone: translation only, never a mirror
    up2 = upper()
    AGR.pin_registration([ref, up2], ref, {}, {"project": "x", "decisions": decs(up2, pf)[:1]}, [])
    assert up2.transform_to_building[0] == 1.0 and not up2.registration.get("mirrored")
    # a mirror the verifier did not measure (applied false) is not applied by the second anchor either
    up3 = upper()
    AGR.pin_registration([ref, up3], ref, {}, {"project": "x", "decisions": decs(up3, dict(pf, applied=False))}, [])
    assert up3.transform_to_building[0] == 1.0 and not up3.registration.get("mirrored")


def test_cause2_the_accepted_contract_checks_the_flip_record():
    from wenart.schema import contracts as C

    d = {"id": "d", "kind": "stacking_anchor", "label": "inferred", "model": "m", "round": 1, "reason": "r", "message": "m", "decided_by": "agent",
         "effect": {"op": "stacking_anchor", "levels": ["L0", "L1"],
                    "pair_flip": {"ok": True, "applied": True, "kind": "x", "axis_deg": 90.0, "pivot": [1.0, 2.0]}}}
    doc = {"project": "p", "round": 1, "model": "m", "decisions": [d]}
    assert C.check_accepted(doc) == []
    d["effect"]["pair_flip"] = {"ok": False, "applied": True, "kind": "x", "axis_deg": 90.0, "pivot": [1.0, 2.0]}
    assert any("pair_flip" in x for x in C.check_accepted(doc))
    d["effect"]["pair_flip"] = {"ok": "yes", "applied": False}
    assert any("pair_flip" in x for x in C.check_accepted(doc))


def _plan_page(mirror=None):
    from wenart.ingest.generic import page_mirror as PM
    from wenart.ingest.generic.model import GenericPage, Stroke, TextRun

    strokes, n = [], [0]

    def line(a, b):
        n[0] += 1
        strokes.append(Stroke(id=f"ent:{n[0]}", kind="line", pts=[a, b], layer="WALLS"))

    def wall(a, b, t=0.2):
        (x0, y0), (x1, y1) = a, b
        if abs(y1 - y0) < 1e-9:
            line((x0, y0 - t / 2), (x1, y0 - t / 2))
            line((x0, y0 + t / 2), (x1, y0 + t / 2))
        else:
            line((x0 - t / 2, y0), (x0 - t / 2, y1))
            line((x0 + t / 2, y0), (x0 + t / 2, y1))
    for a, b in (((0, 0), (10, 0)), ((0, 6), (10, 6)), ((0, 0), (0, 6)), ((10, 0), (10, 6)), ((3, 0), (3, 6)), ((3, 3.5), (10, 3.5))):
        wall(a, b)
    texts = [TextRun(id="T1", text="SALON", box=(0.9, 2.5, 1.6, 2.7), height=0.2), TextRun(id="T2", text="MUTFAK", box=(5.0, 4.5, 5.8, 4.7), height=0.2),
             TextRun(id="T3", text="YATAK ODASI", box=(5.0, 1.5, 6.2, 1.7), height=0.2)]
    page = GenericPage(file="plan.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=1.0, size=(200.0, 200.0), strokes=strokes, texts=texts,
                       wall_hint_layers=("WALLS",))
    if mirror:
        PM.mirror_page(page, mirror)
    return page


def _long_walls(page):
    from wenart.ingest.generic import core

    ex = core.extract(page, "L0", "plan.dxf", no_ai=True)
    return sorted((round(min(w.start[0], w.end[0]), 2), round(min(w.start[1], w.end[1]), 2), round(max(w.start[0], w.end[0]), 2),
                   round(max(w.start[1], w.end[1]), 2)) for w in ex.walls if math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]) > 1.0)


def test_cause2_the_pipeline_reads_a_mirrored_drawing_mirrored_back_as_the_storey_below_stands():
    from wenart.ingest.generic import page_mirror as PM

    plain = _long_walls(_plan_page())
    drawn_mirrored = _plan_page("x")                            # the storey as the drawing has it: the mirror image
    assert _long_walls(drawn_mirrored) != plain, "the mirror image reads as another plan (its partition stands east, not west)"
    assert PM.mirror_page(drawn_mirrored, "x") is True           # what the pipeline does to a region whose registered transform is a reflection
    assert _long_walls(drawn_mirrored) == plain, "mirrored twice, the core reads the plan as it is drawn on the storey below"
    # an arc keeps its sense: a door swing drawn from 0 to 90 degrees about (2, 3) is, mirrored in x, 90 to 180 about (-2, 3)
    arc = PM.mirror_arc({"center": (2.0, 3.0), "radius": 0.9, "start_deg": 0.0, "end_deg": 90.0}, "x")
    assert arc["center"] == (-2.0, 3.0) and arc["start_deg"] == 90.0 and arc["end_deg"] == 180.0
    ay = PM.mirror_arc({"center": (2.0, 3.0), "radius": 0.9, "start_deg": 0.0, "end_deg": 90.0}, "y")
    assert ay["center"] == (2.0, -3.0) and ay["start_deg"] == 270.0 and ay["end_deg"] == 0.0
    # a raster page (a wall mask) is not mirrored
    raster = _plan_page()
    raster.wall_mask = object()
    assert PM.mirror_page(raster, "x") is False


def test_cause2_the_ingest_reads_a_reflected_registration_as_origin_and_mirror():
    from wenart.ingest import pipeline as PL

    rec = SimpleNamespace(region_id="r3", region_transform=[-0.01, 0.0, 27.0, 0.0, 0.01, 1.0], units_override=0.01, format="dxf")
    assert PL._region_mirror(rec) == "x" and PL._region_origin(rec) == ((-27.0, -1.0), None)
    ry = SimpleNamespace(region_id="r3", region_transform=[0.01, 0.0, 27.0, 0.0, -0.01, 1.0], units_override=0.01, format="dxf")
    assert PL._region_mirror(ry) == "y" and PL._region_origin(ry)[1] is None
    plain = SimpleNamespace(region_id="r3", region_transform=[0.01, 0.0, 27.0, 0.0, 0.01, 1.0], units_override=0.01, format="dxf")
    assert PL._region_mirror(plain) is None and PL._region_origin(plain) == ((-27.0, -1.0), None)
    turned = SimpleNamespace(region_id="r3", region_transform=[-0.01, 0.0, 27.0, 0.0, -0.01, 1.0], units_override=0.01, format="dxf")
    assert PL._region_mirror(turned) is None and PL._region_origin(turned)[0] is None and "rotated" in PL._region_origin(turned)[1]
    skew = SimpleNamespace(region_id="r3", region_transform=[-0.01, 0.002, 27.0, 0.0, 0.01, 1.0], units_override=0.01, format="dxf")
    assert PL._region_mirror(skew) is None and PL._region_origin(skew)[0] is None


def test_cause2_the_flip_thresholds_are_named_in_the_defaults_and_in_the_builtin_set():
    from wenart.reading_agent import BUILTIN, params

    p = params()
    for k in ("stacking_flip_tol_m", "stacking_flip_axis_tol_deg"):
        assert k in BUILTIN and p[k] == BUILTIN[k]
