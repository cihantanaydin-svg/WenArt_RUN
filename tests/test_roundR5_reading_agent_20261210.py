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
    assert OD.tier_of_rec(HULL) == OD.HULL_TIER == 1.5, "round S6: no resolver: a hull completion names no drawn line, it is applied after the walls and before the rooms (and once more after them)"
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


# ------------------------------------------------------------------------------------------------------ cause 3: the doors a drawing leaves out come from the twin
def _plan(dx: float = 0.0, mirror: bool = False) -> dict:
    """Four rooms in a block 8 x 7 m (living, bedroom, kitchen, bathroom of different sizes), the walls between them; moved by ``dx``,
    mirrored about the block's vertical axis when ``mirror``."""
    def mx(x):
        return dx + (8.0 - x if mirror else x)

    def pg(*pts):
        return [[round(mx(x), 4), y] for x, y in pts]
    rooms = {"living": pg((0, 0), (4, 0), (4, 4), (0, 4)), "bedroom": pg((4, 0), (8, 0), (8, 3), (4, 3)),
             "kitchen": pg((0, 4), (4, 4), (4, 7), (0, 7)), "bathroom": pg((4, 3), (8, 3), (8, 7), (4, 7))}
    walls = {"a": ((0, 0), (8, 0)), "b": ((8, 0), (8, 7)), "c": ((8, 7), (0, 7)), "d": ((0, 7), (0, 0)), "v": ((4, 0), (4, 7)),
             "h1": ((4, 3), (8, 3)), "h2": ((0, 4), (4, 4))}
    doors = {"dv": (4, 2), "dh2": (2, 4), "dh1": (6, 3)}
    return {"rooms": rooms, "walls": {k: tuple((round(mx(x), 4), y) for x, y in v) for k, v in walls.items()},
            "doors": {k: (round(mx(x), 4), y) for k, (x, y) in doors.items()}}


def _door_building(l1_draws_a_door: bool = False, extra_room: bool = True) -> dict:
    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}], "rooms": [], "walls": [],
         "openings": [], "furniture": [], "completions": []}
    for lid, plan in (("L0", _plan()), ("L1", _plan(dx=20.0, mirror=True))):
        for kind, poly in plan["rooms"].items():
            b["rooms"].append({"id": f"r_{lid}_{kind}", "level_id": lid, "label": kind.title(), "room_type": kind, "polygon": poly})
        for wid, (s, e) in plan["walls"].items():
            b["walls"].append({"id": f"w_{lid}_{wid}", "level_id": lid, "start": list(s), "end": list(e), "thickness": 0.2})
        draws = lid == "L0" or l1_draws_a_door
        for did, at in plan["doors"].items():
            if not draws or (lid == "L1" and did != "dv"):
                continue
            wall = {"dv": "v", "dh2": "h2", "dh1": "h1"}[did]
            b["openings"].append({"id": f"d_{lid}_{did}", "type": "door", "level_id": lid, "wall_id": f"w_{lid}_{wall}", "center": list(at),
                                  "width": 0.9, "height": 2.1, "evidence": [{"file": "x.dwg", "method": "vector", "confidence": 0.9, "entity": "ARC:1"}]})
    if extra_room:
        b["rooms"].append({"id": "r_L1_study", "level_id": "L1", "label": "Study", "room_type": "bedroom",
                           "polygon": [[40.0, 0.0], [43.0, 0.0], [43.0, 3.0], [40.0, 3.0]]})
    return b


def _entered(b: dict, lid: str) -> dict:
    from wenart.reading_check import sense as S

    return S.room_access(b, lid)[0]


def test_cause3_a_room_with_no_door_on_a_level_that_draws_none_gets_the_door_of_its_twin():
    from wenart.blender.complete import doors as DO, params
    from wenart.schema import contracts as K

    b = _door_building()
    assert DO.level_draws_doors(b, "L1") == 0 and DO.level_draws_doors(b, "L0") == 3
    assert [x["level"] for x in DO.no_door_levels(b, params())] == ["L1"]
    made = DO.complete(b, params())
    assert made and all(c["kind"] == "door_from_twin" and c["label"] == "inferred" and c["level_id"] == "L1" for c in made)
    new = [o for o in b["openings"] if o["level_id"] == "L1"]
    assert len(new) == 3 and all(o["inferred"] and o["completed_by"] == DO.RULE and o["evidence"][0]["method"] == "inferred" for o in new)
    # the twin is the mirrored room: the door of the living room's east wall lands on its west wall of the mirrored plan (x = 20 + 8 - 4)
    assert any(abs(o["center"][0] - 24.0) < 1e-6 and abs(o["center"][1] - 2.0) < 1e-6 for o in new), [o["center"] for o in new]
    assert all(o["evidence"][0]["frame"] == "mirror_x" for o in new)
    access = _entered(b, "L1")
    assert all(access[f"r_L1_{k}"] for k in ("living", "bedroom", "kitchen", "bathroom"))
    assert not access["r_L1_study"]                                  # no room lies on it: no way in is invented
    assert all(K.check_completion(c) == [] for c in made)
    # run again: nothing new (the doors of this rule are no drawn doors, the rooms are entered)
    assert DO.complete(b, params()) == []


def test_cause3_a_level_that_draws_a_door_gets_none_even_when_a_room_has_none():
    from wenart.blender.complete import doors as DO, params

    b = _door_building(l1_draws_a_door=True)
    assert DO.level_draws_doors(b, "L1") == 1 and DO.no_door_levels(b, params()) == []
    n = len(b["openings"])
    assert DO.complete(b, params()) == [] and len(b["openings"]) == n
    room = next(r for r in b["rooms"] if r["id"] == "r_L1_bedroom")
    found = DO.room_doors(b, room, params())
    assert found["openings"] == [] and "draws 1 door" in found["why"]


def test_cause3_a_size_tag_a_lift_door_and_an_inferred_door_are_no_drawn_door_but_a_gap_is():
    from wenart.blender.complete import doors as DO

    tag = {"id": "t", "type": "door", "evidence": [{"method": "vector", "entity": "TEXT:1"}], "size_tag": {"text": "90/210", "w": 0.9, "h": 2.1}}
    lift = {"id": "l", "type": "door", "lift_door": True, "evidence": [{"method": "derived", "entity": "ARC:9"}]}
    guess = {"id": "g", "type": "door", "inferred": True, "evidence": [{"method": "inferred", "rule": "inferred_door"}]}
    split = {"id": "s", "type": "opening", "inferred": True, "evidence": [{"method": "inferred", "entity": "split:r1"}]}
    gap = {"id": "p", "type": "opening", "evidence": [{"method": "vector", "entity": "LINE:3"}]}
    mine = {"id": "m", "type": "door", "completed_by": DO.RULE, "evidence": [{"method": "vector", "entity": "ARC:1"}]}
    arc = {"id": "a", "type": "door", "evidence": [{"method": "vector", "entity": "ARC:1"}]}
    assert [DO.draws_door(o) for o in (tag, lift, guess, split, gap, mine, arc)] == [False, False, False, False, True, False, True]


def test_cause3_the_reader_proposes_it_for_a_room_and_code_measures_it_the_apply_cuts_the_doors_in():
    b = _door_building()
    t = SimpleNamespace(kind="room", id="r_L1_living")
    cx = SimpleNamespace(src=SimpleNamespace(building=b))
    rec = {"id": "px", "kind": "completion", "points_at": ["r_L1_living"], "answer": {"completion": "door_from_twin"}}
    verdict, msg, checks, effect, changes = VF.v_door_from_twin(cx, rec, t, [], {"op": "completion", "completion": "door_from_twin"})
    assert verdict == VF.INFERRED and changes and effect["twin"] == "r_L0_living" and effect["frame"] == "mirror_x" and effect["openings"], msg
    assert all(c["ok"] for c in checks)
    out = AGR.apply_door_from_twin(b, {"id": "px", "model": "m", "round": 1, "label": "inferred", "reason": "the plan draws no doors",
                                       "effect": {"op": "completion", "completion": "door_from_twin", "room": "r_L1_living"}})
    assert out["outcome"] == "applied" and out["changed"]["openings"], out
    assert _entered(b, "L1")["r_L1_living"]
    # a room that has a way in already, a level that draws doors, and a room with no twin are all refused
    again, *_ = VF.v_door_from_twin(cx, rec, t, [], {})
    assert again == VF.REJECTED
    cx2 = SimpleNamespace(src=SimpleNamespace(building=_door_building(l1_draws_a_door=True)))
    no, msg2, *_ = VF.v_door_from_twin(cx2, dict(rec, points_at=["r_L1_kitchen"]), SimpleNamespace(kind="room", id="r_L1_kitchen"), [], {})
    assert no == VF.REJECTED and "never completed on a plan that draws doors" in msg2
    cx3 = SimpleNamespace(src=SimpleNamespace(building=_door_building()))
    none, msg3, *_ = VF.v_door_from_twin(cx3, dict(rec, points_at=["r_L1_study"]), SimpleNamespace(kind="room", id="r_L1_study"), [], {})
    assert none == VF.REJECTED and "lies on r_L1_study" in msg3


def test_cause3_the_kind_the_switch_and_the_thresholds_are_named():
    from wenart.blender.complete import BUILTIN, params
    from wenart.ingest import rule_guards as RG
    from wenart.reading_agent import schemas as SC
    from wenart.schema import contracts as K

    assert "door_from_twin" in K.COMPLETION_KINDS and "door_from_twin" in SC.COMPLETIONS
    assert "r5_door_from_twin" in RG.RULES and RG.active("r5_door_from_twin", {})
    p = params()
    for k in ("door_twin_rooms_min", "door_twin_iou_min", "door_twin_area_tol", "door_twin_wall_reach_m", "door_twin_margin_m"):
        assert k in BUILTIN and p[k] == BUILTIN[k]


# ------------------------------------------------------------------------------------------------------ cause 4: evidence kinds the fit rules refused
def _thing(thing_kind, tid, level="L1", text=None, **data):
    from wenart.reading_agent import source as SRC

    return SRC.Thing(id=tid, kind=thing_kind, level=level, text=text, data=data)


def _fit_cx():
    from wenart.reading_agent import params as RAP

    return SimpleNamespace(p=RAP())


SHOWER = [[0.0, 0.0], [2.0, 0.0], [2.0, 2.0], [0.0, 2.0]]


def test_cause4a_a_labelled_indoor_room_of_another_type_at_the_point_says_the_missing_lift_or_balcony_is_false():
    from wenart.reading_agent import fit as FT

    cx = _fit_cx()
    shower = _thing("room", "r_L1_dus", label="Dus", label_raw="DUS", room_type="shower", polygon=SHOWER)
    for kind in ("lift_missing", "balcony_missing"):
        assert FT.fit_element_within_reach(cx, {"kind": kind, "place": [1.0, 1.0]}, shower) is None, kind
    # the wrong cases: the point is outside the room; the room has no label a text gave it; it is itself the thing the finding says is missing
    assert FT.fit_element_within_reach(cx, {"kind": "lift_missing", "place": [5.0, 1.0]}, shower) is not None
    nameless = _thing("room", "r_L1_x", label="Alan", label_role=True, room_type="unknown", polygon=SHOWER)
    assert FT.indoor_room_of_another_type(cx, {"kind": "balcony_missing", "place": [1.0, 1.0]}, nameless, "balcony_missing").startswith("the room r_L1_x carries no label")
    lift = _thing("room", "r_L1_l", label="Asansor", label_raw="ASANSOR", room_type="shaft", polygon=SHOWER)
    assert "lift or shaft" in FT.indoor_room_of_another_type(cx, {"kind": "lift_missing", "place": [1.0, 1.0]}, lift, "lift_missing")
    balcony = _thing("room", "r_L1_b", label="Balkon", label_raw="BALKON", room_type="balcony", polygon=SHOWER)
    assert "outdoor room" in FT.indoor_room_of_another_type(cx, {"kind": "balcony_missing", "place": [1.0, 1.0]}, balcony, "balcony_missing")


def test_cause4a_end_to_end_the_verdict_on_a_balcony_missing_in_a_bedroom_is_accepted_the_same_point_in_the_open_is_not():
    from tests import test_roundR3_reading_agent_20261209 as R3

    cx = R3._cx3(loop=[{"kind": "balcony_missing", "level": "L1", "place": [12.0, 2.0], "element_ids": []},
                       {"kind": "balcony_missing", "level": "L1", "place": [16.5, 2.0], "element_ids": [], "id": "loop/p/open"}])
    ids = R3._ids3(cx)
    v, msg, checks, effect, changes = R3._v3(cx, ids[R3.LOOP_ID], ["r_L1_bed"])
    assert v != "rejected" and changes and effect["fit_rule"] == "balcony_missing", msg
    v2, msg2, *_ = R3._v3(cx, ids["loop/p/open"], ["r_L1_bed"])
    assert v2 == "rejected", msg2                      # the room does not hold that point


def test_cause4b_a_balcony_without_a_door_that_is_a_canopy_is_refuted_by_the_space_that_names_it_a_canopy():
    from wenart.reading_agent import fit as FT

    cx = _fit_cx()
    row = {"kind": "balcony_no_door", "place": [1.0, 1.0], "element_ids": ["os_L0_giris_sacagi", "r_L0_roof", "os_L0_teras"]}
    canopy = _thing("outdoor_space", "os_L0_giris_sacagi", level="L0", label="GİRİŞ SAÇAĞI", kind="canopy")
    assert FT.fit_canopy(cx, row, canopy) is None
    roof = _thing("room", "r_L0_roof", level="L0", label="x", room_type="roof")
    assert FT.fit_canopy(cx, row, roof) is None
    terrace = _thing("outdoor_space", "os_L0_teras", level="L0", label="GEZİLMEYEN TERAS", kind="terrace")
    assert "names no canopy" in FT.fit_canopy(cx, row, terrace)
    assert FT.fit_canopy in FT.rules()["balcony_no_door"]       # round R8 (cause 1): with the rule for a plan that draws no door (one passing is enough)
    # review 1.3: a canopy that is not the space the finding names (a balcony beside it) and does not hold its place refutes nothing
    beside = dict(row, element_ids=["os_L0_bal"])
    assert "is not the space the finding names" in FT.fit_canopy(cx, beside, canopy)
    held = _thing("outdoor_space", "os_L0_giris_sacagi", level="L0", label="GİRİŞ SAÇAĞI", kind="canopy", polygon=[[0, 0], [3, 0], [3, 3], [0, 3]])
    assert FT.fit_canopy(cx, beside, held) is None, "a canopy outline that holds the finding's place is that space"
    far = _thing("outdoor_space", "os_L0_giris_sacagi", level="L0", label="GİRİŞ SAÇAĞI", kind="canopy", polygon=[[4, 0], [6, 0], [6, 2], [4, 2]])
    assert "does not hold its place" in FT.fit_canopy(cx, beside, far)


def test_cause4c_a_label_that_names_a_duct_is_no_room_the_text_of_it_refutes_the_unbuilt_shaft_finding():
    from wenart.reading_agent import fit as FT

    cx = _fit_cx()
    row = {"kind": "core_space_unbuilt", "place": [5.3, 6.34], "level": "L-1",
           "message": "level L-1: the label 'ASMA BACA' names a lift, stair or shaft but stands in no room of the reading"}
    text = _thing("text", "TEXT:5A", level="L-1", text="ASMA BACA")
    assert FT.fit_core_room_near(cx, row, text) is None
    other = _thing("text", "TEXT:5B", level="L-1", text="DEPO")
    assert "not a room" in FT.fit_core_room_near(cx, row, other)
    # a shaft label stays a shaft: a text of its own words is no evidence of anything but itself
    shaft = dict(row, message=row["message"].replace("ASMA BACA", "SAFT"))
    assert "not a room" in FT.fit_core_room_near(cx, shaft, _thing("text", "TEXT:5C", level="L-1", text="SAFT"))


def test_cause4d_the_entrance_role_takes_the_drawings_entrance_words_as_data_and_a_canopy_is_no_entrance():
    from wenart.ingest import room_names as RN

    for text in ("BİNA GİRİŞİ", "Bina Girişi", "Giriş", "Ana GİRİŞ", "Main Entrance", "ENTRANCE"):
        assert RN.names_role(text, "porch"), text
    assert not RN.names_role("GİRİŞ SAÇAĞI", "porch") and RN.names_role("GİRİŞ SAÇAĞI", "canopy")
    assert not RN.names_role("Oturma Odası", "porch") and RN.names_role("ASMA BACA", "duct") and not RN.names_role("ŞAFT", "duct")
    assert RN.ROLE_WORDS["tr"]["porch"] and RN.ROLE_EXCLUDES["porch"] == ("canopy",)        # S10 added the excludes of its own roles (entrance, shop)


def test_cause4e_a_finish_table_of_two_rows_under_a_title_is_a_table_the_threshold_is_the_rows_besides_the_label():
    from wenart.reading_agent import BUILTIN, params

    assert BUILTIN["finding_finish_rows_min"] == 1 and params()["finding_finish_rows_min"] == 1
    assert BUILTIN["finding_inside_tol_m"] == params()["finding_inside_tol_m"] == 0.05
    # the cases themselves (two rows with a title accepted; the label and its title alone, a title no taller, no title: rejected)
    # are in test_roundR4_reading_agent_20261210.py::test_cause6_a_finish_list_with_no_numbers_is_a_table_when_a_title_stands_above_it
    import test_roundR4_reading_agent_20261210 as R4T

    cx, R3 = R4T._finish_cx(R4T._finish_texts(rows=("Hall", "Kitchen")))
    assert R3._v3(cx, "sc001", ["TEXT:1"])[0] != "rejected"
    cx0, R3 = R4T._finish_cx([x for x in R4T._finish_texts(rows=("Hall", "Kitchen")) if x["id"] != "TEXT:0"])
    assert R3._v3(cx0, "sc001", ["TEXT:1"])[0] == "rejected"


# ------------------------------------------------------------------------------------------------------ cause 5: a railing edge
def _balcony_strokes(layer="WALL", pair=False):
    """The railing of a balcony north of a building 10 x 10 m: three single lines (left, top, right) from the facade round."""
    segs = [((2.0, 10.0), (2.0, 12.5)), ((2.0, 12.5), (6.0, 12.5)), ((6.0, 12.5), (6.0, 10.0))]
    out = [{"id": f"LINE:{i}", "pts": [a, b], "layer": layer, "closed": False} for i, (a, b) in enumerate(segs)]
    if pair:     # every line drawn twice, 0.2 m apart: a wall's two faces
        out += [{"id": f"LINE:p{i}", "pts": [(a[0] + 0.2 * (1 if a[1] == b[1] else 1), a[1] + 0.2 * (1 if a[1] == b[1] else 0)),
                                           (b[0] + 0.2 * (1 if a[1] == b[1] else 1), b[1] + 0.2 * (1 if a[1] == b[1] else 0))], "layer": layer, "closed": False}
                for i, (a, b) in enumerate(segs)]
    return out


def _facade():
    from shapely.geometry import box

    return box(0.0, 0.0, 10.0, 10.0)


def _outdoor_label(text="BALKON"):
    return {"id": "sa1", "label_raw": text, "label": text, "anchor": (4.0, 11.2)}


def test_cause5_a_single_line_on_the_wall_layer_that_bounds_an_outdoor_label_closes_its_face_as_a_railing_edge():
    from wenart.levels import outdoor as OD

    rec = OD.read_outline(_outdoor_label(), _balcony_strokes(), _facade())
    assert rec is not None and rec["railing"]["inferred"] and rec["railing"]["height_m"] == OD.SPACE["railing_height_m"] == 1.0, rec
    assert rec["area_m2"] == pytest.approx(10.0, abs=0.05) and rec["inferred"] and "railing edge" in rec["reason"]
    assert rec["railing"]["facade_m"] >= OD.SPACE["railing_facade_min_m"] and len(rec["railing"]["edge_ids"]) == 3


def test_cause5_an_indoor_face_never_closes_on_a_single_line_and_neither_do_wall_pairs_or_other_layers():
    from wenart.levels import outdoor as OD

    assert OD.read_outline(_outdoor_label("SALON"), _balcony_strokes(), _facade()) is None, "an indoor label never gets here"
    assert OD.read_outline(_outdoor_label(), _balcony_strokes(layer="FURNITURE"), _facade()) is None, "a line on a layer that draws no wall"
    assert OD.read_outline(_outdoor_label(), _balcony_strokes(), None) is None, "no building outline to close the face with"
    assert OD.read_outline(_outdoor_label(), _balcony_strokes(pair=True), _facade()) is None, "a wall's two faces make a wall, no railing"
    # a stated area still closes it the old way (a layer need not be named for the space)
    stated = dict(_outdoor_label("BALKON 10 m2"), label="BALKON 10 m2")
    rec = OD.read_outline(stated, _balcony_strokes(), _facade())
    assert rec is not None and "railing" not in rec


def test_cause5_the_check_counts_the_drawn_face_of_a_closed_railing_space_as_built():
    from wenart import reading_check as RC
    from wenart.levels import outdoor as OD

    rec = OD.read_outline(_outdoor_label(), _balcony_strokes(), _facade())
    site = {"outdoor_spaces": [{"level_id": "L0", "polygon": rec["polygon"]}]}
    # the railing drawn as a pair of faces 0.3 m apart (the drafter's double line): RC4 finds it missing until a space holds it
    drawn = [((2.0, 12.5), (6.0, 12.5)), ((2.0, 12.2), (6.0, 12.2))]
    bare = RC.wall_findings(drawn, [], "L0", built=[])
    held = RC.wall_findings(drawn, [], "L0", built=RC.built_elsewhere({"site": site, "furniture": []}, "L0"))
    assert not held, held
    assert OD.SPACE["partner_gap_m"] == RC.PAIR_GAP_M and OD.SPACE["partner_overlap_m"] == RC.PAIR_OVERLAP_M
    assert bare and bare[0]["check"] == "RC4", "the same faces with nothing built there are the finding"


def test_cause5_the_railing_height_is_named_in_the_defaults_and_mirrored():
    import yaml
    from pathlib import Path

    from wenart.levels import outdoor as OD

    data = yaml.safe_load((Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["levels"]["railing_height_m"] == OD.SPACE["railing_height_m"]


# ------------------------------------------------------------------------------------------------------ cause 6: a size tag written as several texts
def _parts(*specs, layer="TAGS", h=0.15):
    return [{"id": f"TEXT:{t}", "text": t, "at": [x, y], "layer": layer, "height": h} for t, x, y in specs]


def test_cause6_the_parts_of_a_split_tag_read_as_one_tag_beside_a_line_or_one_under_the_other():
    from wenart.ingest import tag_grammar as TG

    def run(rows, **kw):
        return TG.join_split(rows, lambda r: r["text"], lambda r: r["at"], lambda r: r["height"], lambda r: r["layer"], **kw)

    side = run(_parts(("P10", 3.0, 0.4), ("470", 3.5, 0.4), ("205", 4.0, 0.4)))
    assert [j["text"] for j in side] == ["P10 470/205"] and TG.parse(side[0]["text"]).w_cm == 470 and TG.parse(side[0]["text"]).h_cm == 205
    stacked = run(_parts(("P10", 3.0, 0.9), ("470", 3.0, 0.6), ("205", 3.0, 0.3)))
    assert [j["text"] for j in stacked] == ["P10 470/205"], stacked
    two = run(_parts(("470", 3.0, 0.4), ("205", 3.5, 0.4)))
    assert two == [], "review 1.1: two bare numbers side by side are no tag (no code, no separator)"
    assert [j["text"] for j in run(_parts(("P10", 3.0, 0.4), ("470", 3.5, 0.4)))] == [], "'P10/470' is no size"
    # the wrong cases: a gap wider than the join gap, parts of other heights or layers, a tag that parses alone, one part, five parts
    assert run(_parts(("P10", 3.0, 0.4), ("470", 3.5, 0.4), ("205", 5.0, 0.4))) == [], "the third part is too far, and 'P10/470' is no size"
    far = run(_parts(("P10", 3.0, 0.4), ("470", 3.5, 0.4), ("205", 6.0, 0.4)))
    assert far == [], "the gap between the boxes is wider than tag_join_gap_m"
    assert run(_parts(("470", 3.0, 0.4), ("205", 3.5, 0.4), h=0.15)[:1] + _parts(("205", 3.5, 0.4), h=0.30)) == [], "other heights"
    a, b = _parts(("470", 3.0, 0.4)), _parts(("205", 3.5, 0.4), layer="OTHER")
    assert run(a + b) == [], "other layers"
    assert run(_parts(("100/210", 3.0, 0.4), ("205", 3.5, 0.4))) == [], "a text that is a tag alone is no part"
    assert run(_parts(("470", 3.0, 0.4))) == []
    assert run(_parts(*[(str(100 + k), 3.0 + 0.5 * k, 0.4) for k in range(5)])) == [], "at most TAG_PART_MAX parts make a tag"
    # the gap is a threshold: it widens the reach
    assert [j["text"] for j in run(_parts(("P10", 3.0, 0.4), ("470", 3.5, 0.4), ("205", 5.5, 0.4)), gap=2.0)] == ["P10 470/205"]


def test_cause6_the_glazed_tags_of_a_wall_find_the_split_tag_and_the_joined_one_is_noted():
    from wenart.reading_agent import params as RAP
    from wenart.reading_agent import source as SRC
    from wenart.reading_agent import verify as VF

    rows = _parts(("P10", 3.0, 0.4), ("470", 3.5, 0.4), ("205", 4.0, 0.4))
    src = SimpleNamespace(texts_in=lambda f, b, limit=0: [dict(r) for r in rows], to_building=lambda lid, at: tuple(at))
    cx = SimpleNamespace(p=RAP(), src=src)
    t = SRC.Thing(id="ls1", kind="line_set", level="L0", file="f.dxf", mpu=1.0, box=(0.0, 0.0, 10.0, 0.2), data={})
    tags, notes = VF.glazed_tags(cx, t, ((0.0, 0.0), (10.0, 0.0)))
    assert [x["text"] for x in tags] == ["P10 470/205"] and tags[0]["tag"].w_cm == 470 and tags[0]["id"] == "TEXT:P10+TEXT:470+TEXT:205"
    assert any("several texts read as one" in n for n in notes), notes
    # the same texts a wall's length from the line are no tag of this wall
    far = SimpleNamespace(texts_in=lambda f, b, limit=0: [dict(r, at=[r["at"][0], 5.0]) for r in rows], to_building=lambda lid, at: tuple(at))
    assert VF.glazed_tags(SimpleNamespace(p=RAP(), src=far), t, ((0.0, 0.0), (10.0, 0.0)))[0] == []


def test_cause6_the_ingests_tag_readers_take_the_split_tag_too_and_the_gap_is_named():
    from wenart.ingest import tag_grammar as TG
    from wenart.ingest.generic import core
    from wenart.ingest.generic.model import TextRun
    from wenart.reading_agent import BUILTIN, params

    def run(text, cx, cy):
        w = len(text) * 0.15 * 0.6
        return TextRun(id=f"T{text}", text=text, box=(cx - w / 2, cy - 0.075, cx + w / 2, cy + 0.075), height=0.15, rotation_deg=0.0, source="dxf",
                       evidence=[{"file": "x.dwg", "method": "vector", "layer": "TAGS", "entity": f"TEXT:{text}"}])
    texts = [run("P10", 3.0, 0.4), run("470", 3.5, 0.4), run("205", 4.0, 0.4)]
    got = core.split_size_tags(texts)
    assert [t.text for t in got] == ["P10 470/205"] and [t.text for t in core.paired_size_tags(texts)] == ["P10 470/205"]
    assert TG.window_size(got[0].text, "TAGS") is not None
    dims = [TextRun(**dict(t.__dict__, evidence=[dict(t.evidence[0], layer="DIMENSIONS")])) for t in texts]
    assert core.split_size_tags(dims) == [], "a dimension layer never joins"
    assert BUILTIN["tag_join_gap_m"] == params()["tag_join_gap_m"] == TG.TAG_JOIN_GAP_M == 0.30



# ------------------------------------------------------------------------------------------------------ cause 7: one count of the loop's open findings
def _loop_rows7():
    return [{"id": "a", "status": "open", "check": "inventory", "level": "L0"}, {"id": "b", "status": "open", "check": "plausibility", "level": "L0"},
            {"id": "c", "status": "open", "check": "judge", "level": "L0"}, {"id": "d", "status": "open", "check": "judge", "level": "L1"},
            {"id": "e", "status": "refuted_by_code", "check": "inventory", "level": "L0"}, {"id": "f", "check": "compare", "level": "L1"}]


def test_cause7_the_packet_and_the_gate_count_the_loops_open_findings_with_one_function(tmp_path, monkeypatch):
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import gate as GT

    rows = _loop_rows7()
    assert [f["id"] for f in DR.open_loop_findings(rows)] == ["a", "b", "f"], "open, no judge opinion; a row with no status is open"
    assert [f["id"] for f in DR.judge_open_findings(rows)] == ["c", "d"]
    # the gate reads the stored findings through the same function: the count of the packet is the count of the gate
    monkeypatch.setattr(DR, "latest_loop_findings", lambda project, loop_dir=None: (rows, "2026-12-09", tmp_path))
    monkeypatch.setattr(GT, "_facts", lambda folder: (_ for _ in ()).throw(RuntimeError("no facts")))
    out = GT._loop("p", tmp_path, tmp_path, None)
    assert out["open_before"] == len(DR.open_loop_findings(rows)) == 3
    assert GT._loop_open("p", tmp_path, None) is None            # facts missing: not measured, never a different count
    import inspect
    src = inspect.getsource(GT)
    assert 'check") != "judge"' not in src, "the gate has no counting rule of its own"


def test_cause7_the_packets_open_field_is_the_gates_and_names_the_judges_rows_apart():
    import json
    from pathlib import Path

    from wenart.reading_agent import draft as DR

    # the stored round-4 packet of real13 (99 in the packet, 84 in the gate): 84 target rows + 15 judge rows
    p = Path("/tmp/claude-0/s/802876671724/scratchpad/p2/packets11/real13/draft.json")
    if not p.is_file():
        pytest.skip("the round-4 packet is not on this machine")
    rows = json.loads(p.read_text(encoding="utf-8"))["loop_findings"]["rows"]
    assert len(DR.open_loop_findings(rows)) == 84 and len(DR.judge_open_findings(rows)) == 15


# ------------------------------------------------------------------------------------------------------ cause 8: the carry-overs of pass 6
def test_cause8_a_pin_nine_km_away_is_no_agreement_even_when_no_signature_holds_a_scale():
    from wenart.reading_agent import params
    from wenart.reading_agent import pointed as PT

    p = params()
    old = {"kind": "region", "file": "a.dxf", "at": [0.0, 0.0]}
    assert PT.agrees(old, {"kind": "region", "file": "a.dxf", "at": [900000.0, 0.0]}, p) is False, "9 km at the default scale"
    assert PT.agrees(old, {"kind": "region", "file": "a.dxf", "at": [0.3, 0.0]}, p) is True, "0.3 units of one file"
    assert PT.agrees(old, {"kind": "region", "file": "a.dxf", "at": [40.0, 0.0]}, p) is False, "review 1.9: 40 units are 40 m in a metre drawing, never 40 cm"
    assert PT.agrees({"kind": "region", "at": [0.0, 0.0]}, {"kind": "region", "at": [900000.0, 0.0]}, p) is None, "no file, no scale: nothing to compare"


def test_cause8_the_zoom_images_of_the_measure_step_are_no_images_of_the_packet(tmp_path):
    import json

    from wenart.reading_agent import ident as ID

    (tmp_path / "images.json").write_text(json.dumps({"sheet-001": {}, "region-L0": {}, "zoom-001": {}, "zoom-002": {}}), encoding="utf-8")
    assert ID._counts(tmp_path, {})["images"] == 2


def test_cause8_the_guess_of_an_area_knows_the_readers_own_phrases_and_not_the_architects_self_check():
    from wenart.blender import architect_lessons as L

    for text in ("a packet of two towels for the bathroom", "the sheet frame of the plot is drawn", "the architect's self-check lists the sofa",
                 "the Architect’s self check lists the bed"):
        assert L.guess_area(text) == "other", text
    for text in ("the self check of the reading lists the walls", "the gate must compare the findings", "a line set is a wall or a notation",
                 "the reader builds the walls of a file first", "findings by identity are counted once"):
        assert L.guess_area(text) == "reading", text


def test_cause8_a_model_that_adds_a_reading_lesson_brings_no_architect_checks(tmp_path):
    import json

    from tests.test_lessons import MockModel
    from wenart.agent import lessons as LA

    path = tmp_path / "lessons.json"
    path.write_text(json.dumps({"version": 1, "lessons": []}), encoding="utf-8")
    rid = LA.rule_ids()[0]
    reply = {"lesson": "The reading agent's gate compares findings by identity.", "area": "reading", "question": "Does the gate compare them?", "checks": [rid]}
    rec = LA.add_with_ai("the reading agent's gate", MockModel(critic=[reply]), path=path)
    assert rec["area"] == "reading" and rec["checks"] == [] and rec["status"] == "open", rec
    other = dict(reply, lesson="Every bed has a nightstand.", area="furniture")
    rec = LA.add_with_ai("beds", MockModel(critic=[other]), path=path)
    assert rec["area"] == "furniture" and rec["checks"] == [rid]


def test_cause8_a_measure_is_a_defined_test_a_defined_check_and_a_rule_the_check_names(tmp_path):
    from wenart.blender import architect_lessons as L

    (tmp_path / "wenart" / "reading_check").mkdir(parents=True)
    (tmp_path / "wenart" / "reading_check" / "x.py").write_text('CHECKS = {"RC99": "a check"}\nRULE = "the_rule"\n', encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text('# def test_in_a_comment(\nS = "def test_in_a_string("\n\n\ndef test_real():\n    pass\n', encoding="utf-8")

    def probs(*c):
        return L.reading_measure_problems({"checks": list(c)}, root=tmp_path)

    assert probs("test:tests/test_x.py::test_real") == []
    assert probs("test:tests/test_x.py::test_in_a_comment") and probs("test:tests/test_x.py::test_in_a_string"), "a text search is no test"
    assert probs("RC99", "RC99:the_rule") == []
    assert probs("RC99:no_such_rule") and probs("RC98")


def test_cause8_every_stored_reading_lesson_is_measured_by_what_exists_and_the_retagged_ones_are_reading():
    import json

    from wenart.blender import architect_lessons as L

    xs = {x["id"]: x for x in json.loads(L.LESSONS_FILE.read_text(encoding="utf-8"))["lessons"]}
    for i in ("UL335", "UL373", "UL427", "UL428", "UL671"):
        assert xs[i]["area"] == "reading" and xs[i]["checks"], i
    assert xs["UL705"]["area"] == "process"
    assert all(L.reading_measure_problems(x) == [] for x in xs.values() if x.get("area") == "reading")
    assert len(xs["UL731"]["checks"]) >= 3 and len(xs["UL758"]["checks"]) >= 3, "named tests that only partly measured the lesson are joined by the rest"


# ------------------------------------------------------------------------------------------------------ review pass 1
def test_review1_6_the_door_rule_carries_an_audit_id_of_the_format():
    import re

    from wenart.ingest import rule_guards as RG

    pat = r"(?:A-)?R\d\d(?:-CONV)?|G[34]-[A-Z0-9]+|R1-[A-Z]+|RA2?-[A-Z]+|RB[23]?-[A-Z]+(?:-[A-Z]+)?|RC[12]B?-[A-Z]+|W1-[A-Z]+|F1-[A-Z]+"
    ids, what = RG.RULES["r5_door_from_twin"]
    assert what and all(re.fullmatch(pat, i) for i in ids), ids


def test_review1_4_the_packet_is_a_reading_phrase_and_a_counted_packet_is_not():
    from wenart.blender import architect_lessons as L

    assert L.guess_area("the packet must show everything its questions point at") == "reading"
    assert L.guess_area("the packet") == "reading" and L.guess_area("a packet shows the sheets") == "reading"
    for text in ("a packet of two towels for the bathroom", "packets of 12 screws hold the shelf", "a packet of some seeds for the garden"):
        assert L.guess_area(text) == "other", text


def test_review1_1_two_bare_numbers_side_by_side_are_no_tag_and_a_stacked_pair_is_one_tag_once():
    from wenart.ingest import tag_grammar as TG
    from wenart.ingest.generic import core
    from wenart.ingest.generic.model import TextRun
    from wenart.reading_agent import params

    def run(text, cx, cy, layer="0"):
        w = len(text) * 0.15 * 0.6
        return TextRun(id=f"T{text}@{cx},{cy}", text=text, box=(cx - w / 2, cy - 0.075, cx + w / 2, cy + 0.075), height=0.15, source="dxf",
                       evidence=[{"file": "x.dwg", "method": "vector", "layer": layer, "entity": f"TEXT:{text}"}])

    side = [run("90", 0.0, 0.0), run("210", 0.45, 0.0)]
    assert core.split_size_tags(side) == [] and core._door_evidence(side, []) == [], "two bare numbers side by side: no tag, no door evidence"
    stack = [run("150", 0.0, 0.2), run("150", 0.0, 0.0)]
    assert [t.text for t in core.paired_size_tags(stack)] == ["150/150"], "a stacked pair is one tag, once"
    coded = [run("P10", 0.0, 0.0), run("470", 0.4, 0.0), run("205", 0.8, 0.0)]
    assert [t.text for t in core.split_size_tags(coded)] == ["P10 470/205"], "the code keeps the split tag"
    # the thresholds of the grammar are named in the defaults and mirrored
    p = params()
    assert p["tag_part_max"] == TG.TAG_PART_MAX and p["tag_part_height_tol"] == TG.TAG_PART_HEIGHT_TOL
    assert p["tag_part_angle_deg"] == TG.TAG_PART_ANGLE_DEG and p["tag_part_width_per_height"] == TG.TAG_PART_WIDTH_PER_HEIGHT
    assert tuple(p["tag_part_size_cm"]) == TG.TAG_PART_SIZE_CM


def test_review1_3_the_entrance_canopy_beside_a_balcony_does_not_refute_the_balconys_no_door_finding():
    import test_roundR3_reading_agent_20261209 as R3
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    b = R3._b3()
    b["site"]["outdoor_spaces"].append({"id": "os_L0_canopy", "level_id": "L0", "kind": "canopy", "label": "GİRİŞ SAÇAĞI", "polygon": R3._sq(4, -2, 5.5, 0)})
    row = R3._loop_finding(id="loop/p/L0#bal", kind="balcony_no_door", check="sense", place=[2.0, -1.0], element_ids=["os_L0_bal"],
                           description="the balcony 'Balcony' has no door")
    draft = {"self_check": {"findings": []}, "per_level": {}, "levels": [], "stairs": [], "completions": [], "regions": [],
             "loop_findings": {"open": 1, "rows": DR.loop_rows([row])}}
    cx = VF.Ctx(Source("p", b, {}), draft, [], VF.params())
    fid = cx.draft["loop_findings"]["rows"][0]["id"]
    prop = {"id": "f", "kind": "finding_verdict", "points_at": ["os_L0_canopy"], "answer": {"finding": fid, "verdict": "false", "because": "it is a canopy"}}
    v, msg, checks, effect, changes = VF.v_finding_verdict(cx, prop)
    assert v == VF.REJECTED and "is not the space the finding names" in msg, msg
    # the canopy the finding names itself is still refuted by its own label
    b["site"]["outdoor_spaces"].append({"id": "os_L0_cano2", "level_id": "L0", "kind": "canopy", "label": "GİRİŞ SAÇAĞI", "polygon": R3._sq(8, -2, 10, 0)})
    row2 = R3._loop_finding(id="loop/p/L0#cano", kind="balcony_no_door", check="sense", place=[9.0, -1.0], element_ids=["os_L0_cano2"],
                            description="the balcony 'GİRİŞ SAÇAĞI' has no door")
    draft2 = dict(draft, loop_findings={"open": 1, "rows": DR.loop_rows([row2])})
    cx2 = VF.Ctx(Source("p", b, {}), draft2, [], VF.params())
    fid2 = cx2.draft["loop_findings"]["rows"][0]["id"]
    v2, msg2, *_ = VF.v_finding_verdict(cx2, dict(prop, points_at=["os_L0_cano2"], answer={"finding": fid2, "verdict": "false", "because": "it is a canopy"}))
    assert v2 != VF.REJECTED, msg2


def test_review1_5_a_twin_matches_in_place_and_a_door_is_cut_only_into_an_interior_wall_between_the_same_kinds():
    from wenart.blender.complete import doors as DO, params

    # a lone 4 x 3 bedroom far from the flat, its four walls outer walls: it is no twin of the block's bedroom, nothing is cut into the void
    b = _door_building(extra_room=False)
    lone = [[40.0, 0.0], [44.0, 0.0], [44.0, 3.0], [40.0, 3.0]]
    b["rooms"].append({"id": "r_L1_lone", "level_id": "L1", "label": "Bedroom", "room_type": "bedroom", "polygon": lone})
    for k, (s, e) in enumerate(zip(lone, lone[1:] + lone[:1])):
        b["walls"].append({"id": f"w_L1_out{k}", "level_id": "L1", "start": s, "end": e, "thickness": 0.2})
    DO.complete(b, params())
    assert not [o for o in b["openings"] if str(o.get("wall_id", "")).startswith("w_L1_out")]
    # even when the lone room stands where the flat's frame puts a twin, its walls are outer walls: the door would lead into the void
    b = _door_building(extra_room=False)
    bed = next(r for r in b["rooms"] if r["id"] == "r_L1_bedroom")
    b["rooms"] = [r for r in b["rooms"] if r["id"] != "r_L1_bedroom"]
    b["rooms"].append(dict(bed, id="r_L1_alone", polygon=[list(q) for q in bed["polygon"]]))
    for r in b["rooms"]:
        if r["level_id"] == "L1" and r["id"] != "r_L1_alone":
            r["room_type"] = "storage"
    found = DO.room_doors(b, next(r for r in b["rooms"] if r["id"] == "r_L1_alone"), params())
    assert all("outer wall" in x or "behind" in x or "has" in x or "kind" in x for x in found["skipped"]), found["skipped"]
    # the neighbour must be of the twin's kind: change the room behind the twin's door and the door is not carried
    b = _door_building(extra_room=False)
    for r in b["rooms"]:
        if r["level_id"] == "L1" and r["room_type"] != "bedroom":
            r["room_type"] = "storage"
    DO.complete(b, params())
    cut = [o for o in b["openings"] if o["level_id"] == "L1" and o.get("completed_by") == DO.RULE]
    assert all(o["evidence"][0].get("neighbour") for o in cut)
    full = _door_building(extra_room=False)
    DO.complete(full, params())
    assert len(cut) < len([o for o in full["openings"] if o["level_id"] == "L1" and o.get("completed_by") == DO.RULE])
    # the frame needs the flat: one room that looks like a room of the block gives no frame
    one = _door_building(extra_room=False)
    one["rooms"] = [r for r in one["rooms"] if r["level_id"] == "L0" or r["room_type"] in ("bedroom", "living")]
    one["rooms"] = [r for r in one["rooms"] if not (r["level_id"] == "L1" and r["room_type"] == "living")]
    srcs = DO.twin_sources(one, params())
    assert DO.level_frames([r for r in one["rooms"] if r["level_id"] == "L1"], srcs, params()) == {}, "one room is no flat (door_twin_votes_min)"


def test_review1_5_the_readers_doors_carry_the_model_the_round_and_the_reason_and_are_measured_on_this_reading():
    from wenart.ingest import agent_reading as AGR

    dec = {"id": "px", "model": "the-model", "round": 5, "label": "inferred", "reason": "the plan draws no doors",
           "effect": {"op": "completion", "completion": "door_from_twin", "room": "r_L1_living"}}
    b = _door_building()
    out = AGR.apply_door_from_twin(b, dec)
    cut = [o for o in b["openings"] if o["id"] in (out.get("changed") or {}).get("openings", [])]
    assert out["outcome"] == "applied" and cut
    for o in cut:
        assert any(e.get("model") == "the-model" and e.get("round") == 5 and e.get("reason") == "the plan draws no doors" for e in o["evidence"]), o["evidence"]
        assert o["adjusted_by_ai"]["model"] == "the-model" and o["adjusted_by_ai"]["round"] == 5
    again = AGR.apply_door_from_twin(b, dec)
    assert again["outcome"] == "failed" and "way in already" in again["message"], "the room is entered now: nothing more is cut"
    off = _door_building()
    off["level_inference"] = {"rules_off": ["r5_door_from_twin"]}
    got = AGR.apply_door_from_twin(off, dec)
    assert got["outcome"] == "failed" and "switched off" in got["message"] and not [o for o in off["openings"] if o["level_id"] == "L1"]


def test_review1_2_a_mirrored_storeys_pin_is_the_whole_reflection_for_the_verdicts_places_and_for_the_verifier():
    import copy

    from shapely.geometry import Polygon

    from wenart.ingest import agent_build as AB
    from wenart.sheets import register as RG

    pin = RG.Pin(-22.0, 0.0, 90.0, (26.0, 3.0))
    assert tuple(pin) == (-22.0, 0.0) and copy.deepcopy(pin).flip_axis_deg == 90.0 and copy.deepcopy(pin).pivot == (26.0, 3.0)
    # the point laid by the pin and back; a shift-only pin is the plain translation
    q = (23.0, 6.0)
    assert RG.pin_unpoint(pin, RG.pin_point(pin, q)) == pytest.approx(list(q))
    assert RG.pin_point((1.0, 2.0), (3.0, 4.0)) == [4.0, 6.0]
    assert AB._moved([q], "L1", {"L1": pin})[0] == pytest.approx(RG.pin_point(pin, q)) and AB._moved([q], "L0", {"L1": pin})[0] == [23.0, 6.0]
    # the verifier: the anchors of a mirrored pair pin the storey WITH its reflection, composed after ``mirror_pairs`` accepted them
    cx, done = _mirror_case(second_checks=[{"name": "drawn_wall_overlap_does_not_fall", "ok": False}], second_verdict=VF.REJECTED)
    VF.mirror_pairs(cx, done)
    VF.repin(cx, done)
    up = done[0]["effect"]["levels"][1]
    got = cx.pins.get(up)
    assert got is not None and getattr(got, "flip_axis_deg", None) == 90.0 and got.pivot is not None, cx.pins
    assert done[0]["verdict"] == VF.INFERRED, "the first anchor is inferred too (it carries the mirror)"
    lo = done[0]["effect"]["levels"][0]
    # a lower drawing's polygon of the upper storey laid on the lower one: the mirror image, not the shifted copy
    poly = Polygon([(0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (0.0, 2.0)])
    laid = VF.pin_geom(cx, poly, up, lo)
    shifted = VF.pin_geom(cx, poly, lo, lo)
    assert laid.bounds != shifted.bounds and laid.area == pytest.approx(poly.area)
    # no pin: the identity
    cx.pins = {}
    assert VF.pin_map(cx, up, lo)([1.0, 2.0]) == [1.0, 2.0]


def test_review1_9_a_test_id_may_name_a_class_method_or_a_parameter_and_a_nested_helper_is_no_test(tmp_path):
    from wenart.blender import architect_lessons as L

    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_y.py").write_text(
        "class TestA:\n    def test_m(self):\n        pass\n\n    def helper(self):\n        pass\n\n\n"
        "def test_outer():\n    def test_inner():\n        pass\n    pass\n", encoding="utf-8")

    def probs(c):
        return L.reading_measure_problems({"checks": [f"test:tests/test_y.py::{c}"]}, root=tmp_path)

    assert probs("TestA::test_m") == [] and probs("test_outer") == [] and probs("test_outer[case-1]") == []
    assert probs("TestA::test_none") and probs("TestB::test_m") and probs("test_inner") and probs("TestA::helper") and probs("helper")


def test_review1_9_the_railing_and_scaleless_thresholds_are_named_in_the_defaults():
    from pathlib import Path

    import yaml

    from wenart.levels import outdoor as OD
    from wenart.reading_agent import BUILTIN, params

    data = yaml.safe_load((Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    lv = data["levels"]
    assert lv["railing_facade_min_m"] == OD.SPACE["railing_facade_min_m"] and tuple(lv["partner_gap_m"]) == tuple(OD.SPACE["partner_gap_m"])
    assert lv["partner_overlap_m"] == OD.SPACE["partner_overlap_m"]
    assert BUILTIN["ident_scaleless_tol_units"] == params()["ident_scaleless_tol_units"] == 0.5


# ------------------------------------------------------------------------------------------------------ review pass 2
def _top_of_cx(upper):
    from wenart.reading_agent.source import Source
    from wenart.sheets import register as RG

    def stair(sid, lid, c):
        return {"id": sid, "level_id": lid, "type": "stair", "footprint": {"center": list(c), "size": [2.6, 2.6], "rotation_deg": 0.0},
                "stair": {"flights": [{"start": [c[0], c[1] - 1.0], "end": [c[0], c[1] + 1.0], "width": 1.2, "lines": 8, "spacing": 0.25}],
                          "direction": [0.0, 1.0], "direction_assumed": False, "steps_drawn": 17}}

    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": 3.0}, {"id": "L2", "order": 2, "elevation": 6.0}],
         "walls": [], "openings": [], "level_marks": [], "documents": [],
         "rooms": [{"id": "r_L2_001", "level_id": "L2", "room_type": "bedroom", "label": "bedroom", "polygon": [[upper[0] - 4, upper[1] - 4], [upper[0] + 4, upper[1] - 4], [upper[0] + 4, upper[1] + 4], [upper[0] - 4, upper[1] + 4]]}],
         "furniture": [stair("f_L0_001", "L0", (5.0, 5.0)), stair("f_L1_001", "L1", upper)]}
    cx = VF.Ctx(Source("p", b, {}), {}, [], VF.params())
    cx.pins = {"L1": RG.Pin(20.0, 0.0, 90.0, (0.0, 0.0))}
    return cx


_TOP_OF = {"id": "s", "kind": "stair_route", "points_at": ["f_L1_001"], "answer": {"from": "L1", "to": "none", "direction": "up", "top_of": "f_L0_001"}}


def test_review2_1_the_arrival_of_a_top_flight_goes_through_the_same_pin_as_its_footprint():
    # the mirrored pin lays the lower stair at x = 15: a stair at x = -15 is 30 m away, however near the shift-only arrival comes
    cx = _top_of_cx((-15.0, 6.0))
    v, msg, checks, effect, _ = VF.v_stair_route(cx, _TOP_OF)
    assert v == VF.REJECTED and effect["top_of_measured"]["arrival_gap_m"] > 25 and effect["top_of_measured"]["overlap_share"] == 0.0, msg
    # the stair that stands where the pin lays it is the top of the stair: accepted, and the message says what pin measured it (not a shift)
    cx2 = _top_of_cx((15.0, 5.0))
    v2, msg2, _, effect2, _ = VF.v_stair_route(cx2, _TOP_OF)
    assert v2 != VF.REJECTED, msg2
    assert "pinned registration (mirrored about the axis at 90 degrees" in msg2 and "pinned shift" not in msg2, msg2
    assert effect2["top_of_measured"]["pinned"].startswith("mirrored") and effect2["top_of_measured"]["overlap_share"] > 0.9


def test_review2_2_the_pin_applied_is_logged_as_a_record_with_its_axis_and_pivot_and_a_json_dump_cannot_lose_it():
    import json

    from wenart.sheets import register as RG

    cx = _top_of_cx((15.0, 5.0))
    rec = VF.pin_record(cx, "L1")
    assert rec == {"shift_m": [20.0, 0.0], "flip_axis_deg": 90.0, "pivot": [0.0, 0.0]} and VF.pin_record(cx, "L0") == {"shift_m": [0.0, 0.0]}
    assert "mirrored" in VF.pin_text(cx, "L0", "L1") and VF.pin_text(cx, "L0", "L0") == ""
    back = RG.Pin.from_record(json.loads(json.dumps(RG.Pin.to_record(cx.pins["L1"]))))
    assert back.flip_axis_deg == 90.0 and back.pivot == (0.0, 0.0) and tuple(back) == (20.0, 0.0)
    # the trap the record is for: a Pin dumped as it is becomes [dx, dy]
    assert json.loads(json.dumps(cx.pins["L1"])) == [20.0, 0.0]
    assert RG.Pin.from_record({"shift_m": [1.0, 2.0]}).flip_axis_deg is None


def test_review2_5_verify_refuses_door_from_twin_when_the_rule_is_switched_off_as_apply_does():
    b = _door_building()
    b["level_inference"] = {"rules_off": ["r5_door_from_twin"]}
    cx = SimpleNamespace(src=SimpleNamespace(building=b))
    rec = {"id": "px", "kind": "completion", "points_at": ["r_L1_living"], "answer": {"completion": "door_from_twin"}}
    v, msg, checks, effect, _ = VF.v_door_from_twin(cx, rec, SimpleNamespace(kind="room", id="r_L1_living"), [], {})
    assert v == VF.REJECTED and "switched off" in msg and any(c["name"] == "rule_is_on" and not c["ok"] for c in checks)
    on = SimpleNamespace(src=SimpleNamespace(building=_door_building()))
    assert VF.v_door_from_twin(on, rec, SimpleNamespace(kind="room", id="r_L1_living"), [], {})[0] != VF.REJECTED


# ------------------------------------------------------------------------------------------------------ review pass 3
def _mirrored_effect(shift):
    return {"op": "stacking_anchor", "levels": ["L0", "L1"], "shift_m": shift, "measured": True,
            "anchor_a": {"region": "R0"}, "anchor_b": {"region": "R1"}, "mirrored": True,
            "pair_flip": {"applied": True, "ok": True, "kind": "x", "pivot": [5.0, 0.0]}}


def test_review3_1_a_mirrored_storey_within_the_confirm_distance_is_still_pinned_with_its_reflection():
    from wenart.sheets import register as RG

    p = VF.params()
    for sh in ([0.01, 0.0], [0.0, 0.0], [0.04, -0.03]):                 # all within anchor_confirm_m (0.05)
        pins = VF.compose_pins([{"id": "a1", "verdict": "inferred", "effect": _mirrored_effect(sh)}], p)
        assert getattr(pins["L1"], "flip_axis_deg", None) == 90.0 and tuple(pins["L1"].pivot) == (5.0, 0.0), (sh, pins)
    # the same shift on a storey that is NOT mirrored stays "confirmed": nothing moves
    e = dict(_mirrored_effect([0.01, 0.0]), mirrored=False, pair_flip={})
    assert VF.compose_pins([{"id": "a1", "verdict": "inferred", "effect": e}], p)["L1"] == (0.0, 0.0)
    # the one shared rule: apply and verify call the same function
    assert RG.anchor_state_flipped((0.01, 0.0), True, False, p, "L1", True)[0] == "applied"
    assert RG.anchor_state_flipped((0.01, 0.0), True, False, p, "L1", False)[0] == "confirmed"
    assert RG.anchor_state_flipped((0.0, 0.0), False, False, p, "L1", True)[0] == "recorded"
    assert RG.anchor_state_flipped((0.0, 0.0), True, True, p, "L1", True)[0] == "failed"
    assert RG.anchor_state_flipped((99.0, 0.0), True, False, p, "L1", True)[0] == "failed"


def test_review3_1_apply_and_verify_use_the_one_helper_for_the_mirrored_exception():
    import inspect

    from wenart.ingest import agent_reading as AR

    assert "anchor_state_flipped" in inspect.getsource(AR.pin_registration) and "anchor_state_flipped" in inspect.getsource(VF.compose_pins)
    assert 'state == "confirmed" and flip_axis' not in inspect.getsource(AR.pin_registration)


def test_review3_2_the_arrival_words_name_the_mirror_when_only_the_lower_storey_is_mirrored():
    from wenart.reading_agent.source import Source
    from wenart.sheets import register as RG

    cx = VF.Ctx(Source("p", {"levels": [{"id": "L0"}, {"id": "L1"}], "walls": [], "rooms": [], "furniture": [], "openings": [],
                              "level_marks": [], "documents": []}, {}), {}, [], VF.params())
    cx.pins = {"L0": RG.Pin(0.0, 0.0, 90.0, (0.0, 0.0)), "L1": (2.0, 0.0)}
    t = VF.pin_text(cx, "L0", "L1")
    assert t.startswith("mirrored"), t
    msg = VF._after_pin({"pin_text": t, "shift_m": [2.0, 0.0], "pin": VF.pin_record(cx, "L1")})
    assert "pinned registration (mirrored" in msg and "pinned shift" not in msg, msg      # the upper storey's own record is a plain shift
    cx.pins = {"L1": (2.0, 0.0)}
    t2 = VF.pin_text(cx, "L0", "L1")
    assert VF._after_pin({"pin_text": t2, "shift_m": [2.0, 0.0]}) == " after the pinned shift [2.0, 0.0] m"
    assert VF._after_pin({"pin_text": "", "shift_m": [0.0, 0.0]}) == ""


def test_review3_3_the_core_continues_refusal_names_the_mirror_not_a_shift():
    from tests import test_roundR3_reading_agent_20261209 as R3
    from tests import test_roundR3_review_20261210 as RV
    from wenart.sheets import register as RG

    off = {"id": "r_L1_lift_off", "level_id": "L1", "room_type": "shaft", "label": "Lift", "polygon": R3._sq(7.9, 0, 9.9, 2)}
    cx = RV._core_cx([off])
    cx.pins = {"L1": RG.Pin(0.0, 0.0, 90.0, (0.0, 0.0))}
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L1_lift_off"])
    assert verdict == "rejected" and "mirrored about the axis" in msg and "shift +" not in msg and "shift -" not in msg, msg
    cx = RV._core_cx([off])
    cx.pins = {"L1": (-1.9, 0.0)}
    verdict, msg, *_ = R3._v3(cx, "sc001", ["r_L1_lift_off"])
    assert verdict != "rejected", msg


# ------------------------------------------------------------------------------------------------------ full tests
def test_full1_a_text_with_no_height_never_joins_and_does_not_stop_the_door_hints():
    from wenart.ingest.generic import core
    from wenart.ingest.generic.model import Stroke, TextRun

    class Bare:                                   # a bare text record: the door word, no height, no rotation
        def __init__(self, text, at):
            self.text, self.box, self.evidence = text, [at[0], at[1], at[0], at[1]], [{"layer": "kapi"}]

    bare = [Bare("P10", (0.0, 0.0)), Bare("470", (0.4, 0.0)), Bare("205", (0.8, 0.0))]
    assert core.split_size_tags(bare) == [], "a text without a height never joins"
    block = [Stroke(id="INS:7/1", kind="line", layer="0", pts=[(5.0, 5.0), (6.0, 5.0)], block="DOOR_BLK/sub")]
    hints = core._cut_line_hints([Bare("SÜRGÜ KAPI", (1.0, 2.0))], block)
    assert any("door word 'SÜRGÜ KAPI'" in w for _c, w in hints) and any("door block" in w for _c, w in hints)
    # a text that has a height still joins next to the bare ones
    w = 3 * 0.15 * 0.6
    real = [TextRun(id=f"T{s}", text=s, box=(x - w / 2, -0.075, x + w / 2, 0.075), height=0.15, rotation_deg=0.0, source="dxf",
                    evidence=[{"file": "x.dwg", "method": "vector", "layer": "TAGS", "entity": f"TEXT:{s}"}])
            for s, x in (("P10", 3.0), ("470", 3.5), ("205", 4.0))]
    assert [t.text for t in core.split_size_tags(bare + real)] == ["P10 470/205"]


def test_full2_the_railing_thresholds_have_one_source_the_builtin_params_and_the_space_table_reads_them():
    import yaml
    from pathlib import Path

    from wenart.levels import model as LMD
    from wenart.levels import outdoor as OD2

    data = yaml.safe_load((Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert {**data["levels"], **data["brief"]["levels"]} == LMD.BUILTIN_PARAMS      # the test of test_levels_model: yaml block == built-in copy
    for k in ("railing_height_m", "railing_facade_min_m", "partner_gap_m", "partner_overlap_m"):
        assert k in LMD.BUILTIN_PARAMS and k in data["levels"], k
        norm = lambda v: tuple(v) if isinstance(v, (list, tuple)) else v
        assert norm(OD2.SPACE[k]) == norm(LMD.BUILTIN_PARAMS[k]), k
    assert isinstance(OD2.SPACE["partner_gap_m"], tuple) and isinstance(LMD.BUILTIN_PARAMS["partner_gap_m"], list)
