"""Round R9 (12 Dec 2026): a mirrored storey the anchors prove but the wall overlap cannot (phase 2 reasoning reader).

One section per cause of ``docs/progress.md`` "Round R9"; each test has the wrong case that failed on the code of round R8.
"""
from __future__ import annotations

import math

import pytest

import test_roundR2_reading_agent_20261209 as R2
from wenart.reading_agent import verify as VF

A0, A1 = (3.0, 2.0), (16.0, 8.0)                                # the lift and the stair of the lower storey


def mirror_up(q):
    return (20.0 - q[0] + 1.0, q[1] - 2.0)                      # the lower plan mirrored about x = 10, then moved (1, -2)


def long_lines(move=lambda q: q, n=6):
    """Parallel drawn walls, longer than the shift: the overlap of the drawn walls cannot tell a mirror from a shift (a plan the shift and the
    mirror lay on itself alike, as the half-drawn lower storey of a twin flat does)."""
    return [(move((-100.0, 2.0 * k)), move((100.0, 2.0 * k))) for k in range(n)]


def case(second=None, lower=None, upper=None, kind_of_move=mirror_up):
    lower = lower if lower is not None else long_lines()
    upper = upper if upper is not None else long_lines(kind_of_move)
    cx = R2._walls_cx(lower, upper)
    b1 = second if second is not None else kind_of_move(A1)
    done = {0: R2._anchor_verdict("p1", ["ta0", "tb0"], A0, kind_of_move(A0)), 1: R2._anchor_verdict("p2", ["ta1", "tb1"], A1, b1)}
    return cx, done


def test_cause1_two_anchors_that_lay_a_mirror_carry_it_when_the_drawn_walls_cannot_tell_it_from_the_shift():
    cx, done = case()
    VF.mirror_pairs(cx, done)
    pf = done[0]["effect"]["pair_flip"]
    assert pf["overlap_with_flip"] < pf["overlap_shift_only"] + cx.p["anchor_gain_min"], "the wall overlap alone gives no gain here"
    assert pf["applied"] is True and pf["ok"] is True and pf["kind"] == "x", pf
    assert pf["measured_by"] == "anchors" and pf["shift_gap_m"] > cx.p["anchor_m"], pf
    assert done[0]["effect"]["mirrored"] and done[1]["effect"]["mirrored"] and done[0]["verdict"] == VF.INFERRED
    assert "anchors" in done[0]["message"] and done[0]["effect"]["measured_by"] == "anchors"


def test_cause1_the_overlap_gain_stays_a_sufficient_measure_and_is_named():
    import test_roundR5_reading_agent_20261210 as R5

    cx, done = R5._mirror_case()
    VF.mirror_pairs(cx, done)
    pf = done[0]["effect"]["pair_flip"]
    assert pf["applied"] and pf["measured_by"] == "wall_overlap" and done[0]["effect"]["measured_by"] == "wall_overlap", pf


def test_cause1_a_second_anchor_off_the_reflection_by_more_than_the_residual_is_no_mirror():
    from wenart.reading_agent import params

    p = params()
    over = p["anchor_flip_residual_m"] + 0.03
    assert over < p["stacking_flip_tol_m"], "the case lies between the two named tolerances"
    b1 = mirror_up(A1)
    vb = (b1[0] - mirror_up(A0)[0], b1[1] - mirror_up(A0)[1])
    ln = math.hypot(*vb)
    cx, done = case(second=(b1[0] + vb[0] / ln * over, b1[1] + vb[1] / ln * over))
    VF.mirror_pairs(cx, done)
    pf = done[0]["effect"]["pair_flip"]
    assert pf["residual_m"] == pytest.approx(over, abs=0.005) and pf["applied"] is False and not done[0]["effect"].get("mirrored"), pf


def test_cause1_a_pure_shift_along_the_axis_is_no_mirror_the_shift_alone_lays_the_pair():
    def moved(q):
        return (q[0] + 1.0, q[1] - 2.0)

    a0, a1 = (3.0, 2.0), (3.0, 8.0)                       # a pair along the y axis: a reflection about the vertical axis maps it onto itself
    cx = R2._walls_cx(long_lines(), long_lines(moved))
    done = {0: R2._anchor_verdict("p1", ["ta0", "tb0"], a0, moved(a0)), 1: R2._anchor_verdict("p2", ["ta1", "tb1"], a1, moved(a1))}
    VF.mirror_pairs(cx, done)
    pf = done[0]["effect"]["pair_flip"]
    assert pf["kind"] == "x" and pf["applied"] is False and not done[0]["effect"].get("mirrored"), pf


def test_cause1_a_mirror_that_makes_the_drawn_walls_overlap_less_than_the_shift_is_refused():
    import test_roundR5_reading_agent_20261210 as R5

    # the upper storey is the lower one only moved by (15, -2), so the first anchor's shift lays it exactly (overlap 1.0); the second anchor stands
    # where a mirror about the vertical axis would put it: the shift leaves it far off, the mirror lays it on its partner, the walls say the shift is right
    cx = R2._walls_cx(R5._asym_house(), R5._asym_house(lambda q: (q[0] + 15.0, q[1] - 2.0)))
    b0 = (R5.A0[0] + 15.0, R5.A0[1] - 2.0)
    b1 = (b0[0] - (R5.A1[0] - R5.A0[0]), b0[1] + (R5.A1[1] - R5.A0[1]))
    done = {0: R2._anchor_verdict("p1", ["ta0", "tb0"], R5.A0, b0), 1: R2._anchor_verdict("p2", ["ta1", "tb1"], R5.A1, b1)}
    VF.mirror_pairs(cx, done)
    pf = done[0]["effect"]["pair_flip"]
    assert pf["overlap_with_flip"] < pf["overlap_shift_only"] - cx.p["anchor_overlap_drop"], pf
    assert pf["applied"] is False and not done[0]["effect"].get("mirrored"), pf


def test_cause1_the_threshold_is_named_in_the_defaults_and_in_the_builtin_set():
    from wenart.reading_agent import BUILTIN, params

    assert "anchor_flip_residual_m" in BUILTIN and params()["anchor_flip_residual_m"] == BUILTIN["anchor_flip_residual_m"]


def test_cause1_the_accepted_contract_checks_the_measure_that_carried_the_mirror():
    from wenart.schema import contracts as C

    eff = {"op": "stacking_anchor", "levels": ["L0", "L1"], "things": ["a", "b"], "shift_m": [0.0, 0.0],
           "pair_flip": {"ok": True, "applied": True, "kind": "x", "axis_deg": 90.0, "pivot": [1.0, 2.0], "measured_by": "anchors"}}
    assert not [x for x in C.check_anchor_effect(eff, "d") if "measured_by" in x]
    eff["pair_flip"]["measured_by"] = "luck"
    assert [x for x in C.check_anchor_effect(eff, "d") if "measured_by" in x]
    eff["pair_flip"]["measured_by"] = None
    assert [x for x in C.check_anchor_effect(eff, "d") if "measured_by" in x]


# ------------------------------------------------------------------------------------------------------ cause 2: a mirror the stack confirms
def stack_cx(lower, ups):
    """A source with the lower storey ``L0`` and the upper storeys ``L1``, ``L2`` ... (``ups``: lists of drawn walls in building metres)."""
    from wenart.reading_agent import BUILTIN
    from wenart.reading_agent.source import Source

    walls = []
    levels = [{"id": "L0", "order": 0, "elevation": 0.0}]
    for n, (lid, segs) in enumerate([("L0", lower)] + [(f"L{i + 1}", u) for i, u in enumerate(ups)]):
        if n:
            levels.append({"id": lid, "order": n, "elevation": 3.0 * n})
        for i, (a, b) in enumerate(segs):
            walls.append({"id": f"w_{lid}_{i + 1:03d}", "level_id": lid, "start": list(a), "end": list(b), "thickness": 0.2,
                          "evidence": [{"method": "vector", "file": "x.dxf", "entity": f"LINE:{n}:{i}"}]})
    b = {"levels": levels, "walls": walls, "rooms": [], "openings": [], "furniture": [], "level_marks": [], "documents": [], "site": {}}
    return VF.Ctx(Source("p", b, {}), {"self_check": {"findings": []}, "loop_findings": {"rows": []}, "completions": []}, [], dict(BUILTIN))


def pair_rows(upper, vid, second_b, move=mirror_up, lower="L0", a0=A0, a1=A1):
    v0 = R2._anchor_verdict(f"{vid}1", [f"ta0{vid}", f"tb0{vid}"], a0, move(a0))
    v1 = R2._anchor_verdict(f"{vid}2", [f"ta1{vid}", f"tb1{vid}"], a1, second_b)
    for v in (v0, v1):
        v["effect"]["levels"] = [lower, upper]
    return v0, v1


def off_along(q0, q1, d):
    vb = (q1[0] - q0[0], q1[1] - q0[1])
    ln = math.hypot(*vb)
    return (q1[0] + vb[0] / ln * d, q1[1] + vb[1] / ln * d)


def stack_case(sibling_residual=0.12, sibling_move=mirror_up, sibling_a1=A1):
    """L2 is mirrored by its anchors (residual nil); its sibling L1 of the same lower storey has a second anchor 0.12 m off the reflection (over
    ``anchor_flip_residual_m``, under ``stacking_flip_tol_m``) and walls that give no gain."""
    cx = stack_cx(long_lines(), [long_lines(sibling_move), long_lines(mirror_up)])
    s0, s1 = pair_rows("L1", "s", off_along(sibling_move(A0), sibling_move(sibling_a1), sibling_residual), move=sibling_move, a1=sibling_a1)
    c0, c1 = pair_rows("L2", "c", mirror_up(A1))
    return cx, {0: s0, 1: s1, 2: c0, 3: c1}


def test_cause2_a_sibling_pair_with_the_confirming_storeys_mirror_line_is_a_mirror_too_and_names_it():
    cx, done = stack_case()
    VF.mirror_pairs(cx, done)
    conf, sib = done[2]["effect"]["pair_flip"], done[0]["effect"]["pair_flip"]
    assert conf["applied"] and conf["measured_by"] == "anchors", conf
    assert sib["applied"] is True and sib["measured_by"] == "stack" and sib["confirmed_by"] == "L2", sib
    assert "L2" in done[0]["message"] and "stack" in done[0]["message"] and done[0]["effect"]["mirrored"] and done[1]["effect"]["mirrored"]
    assert done[0]["verdict"] == VF.INFERRED, "inferred, as every mirror"


def test_cause2_the_same_pair_without_a_confirming_storey_is_no_mirror():
    cx, done = stack_case()
    VF.mirror_pairs(cx, {0: done[0], 1: done[1]})
    pf = done[0]["effect"]["pair_flip"]
    assert pf["applied"] is False and not done[0]["effect"].get("mirrored"), pf


def test_cause2_a_mirror_line_that_lies_elsewhere_is_not_confirmed():
    # the sibling's first anchor stands 0.4 m further along x: its mirror line lies 0.2 m off the confirming storey's (over stacking_flip_pivot_tol_m)
    def moved(q):
        return (20.0 - q[0] + 1.4, q[1] - 2.0)

    cx, done = stack_case(sibling_move=moved)
    VF.mirror_pairs(cx, done)
    sib = done[0]["effect"]["pair_flip"]
    assert sib["applied"] is False and not sib.get("confirmed_by"), sib


def test_cause2_a_sibling_pair_along_the_axis_cannot_tell_the_mirror_from_the_shift_and_is_not_confirmed():
    cx, done = stack_case(sibling_residual=0.0, sibling_a1=(A0[0], 8.0))                  # the pair runs along the vertical axis: the shift lays it
    VF.mirror_pairs(cx, done)
    sib = done[0]["effect"]["pair_flip"]
    assert sib["shift_gap_m"] <= cx.p["anchor_m"] and sib["applied"] is False, sib


def test_cause2_another_lower_storey_is_another_stack():
    cx, done = stack_case()
    for v in (done[2], done[3]):                                    # the confirming mirror is L1 on L0 ... the sibling is L2 on L1: no common lower storey
        v["effect"]["levels"] = ["L0", "L1"]
    for v in (done[0], done[1]):
        v["effect"]["levels"] = ["L1", "L2"]
    VF.mirror_pairs(cx, done)
    assert done[0]["effect"]["pair_flip"]["applied"] is False and not done[0]["effect"]["pair_flip"].get("confirmed_by")


def test_cause2_a_confirmed_pair_confirms_no_third_one():
    def mover(dx):
        return lambda q: (20.0 - q[0] + 1.0 + dx, q[1] - 2.0)

    tol = 0.05
    near, far = mover(0.08), mover(0.16)          # the mirror lines of the maps lie 0.04 m and 0.08 m from the confirming storey's (0.04 m from each other)
    cx = stack_cx(long_lines(), [long_lines(near), long_lines(far), long_lines(mirror_up)])
    rows = {}
    for n, (up, mv) in enumerate((("L1", near), ("L2", far))):
        rows[2 * n], rows[2 * n + 1] = pair_rows(up, f"s{n}", off_along(mv(A0), mv(A1), 0.12), move=mv)
    rows[4], rows[5] = pair_rows("L3", "c", mirror_up(A1))
    assert cx.p["stacking_flip_pivot_tol_m"] == tol
    VF.mirror_pairs(cx, rows)
    got = [rows[i]["effect"]["pair_flip"] for i in (0, 2, 4)]
    assert got[0]["applied"] and got[0]["confirmed_by"] == "L3", got[0]
    assert got[1]["applied"] is False and not got[1].get("confirmed_by"), "a pair the stack confirmed confirms no other: its line is 0.08 m from the measured one"


def test_cause2_the_pivot_threshold_is_named_and_the_contract_checks_the_confirming_storey():
    from wenart.reading_agent import BUILTIN, params
    from wenart.schema import contracts as C

    assert BUILTIN["stacking_flip_pivot_tol_m"] == params()["stacking_flip_pivot_tol_m"]
    eff = {"op": "stacking_anchor", "levels": ["L0", "L1"], "things": ["a", "b"], "shift_m": [0.0, 0.0],
           "pair_flip": {"ok": True, "applied": True, "kind": "x", "axis_deg": 90.0, "pivot": [1.0, 2.0], "measured_by": "stack"}}
    assert [x for x in C.check_anchor_effect(eff, "d") if "confirm" in x]
    eff["pair_flip"]["confirmed_by"] = "L2"
    assert not [x for x in C.check_anchor_effect(eff, "d") if "confirm" in x]


# ------------------------------------------------------------------------------------------------------ cause 3: a shift-only anchor between two upper storeys
def inherited(vid, a, b, la="L1", lb="L2", verdict=None):
    """A stacking anchor inherited from the published file: measured on the unpinned reading (``frame: unpinned``), a shift only."""
    v = R2._anchor_verdict(vid, [f"ta{vid}", f"tb{vid}"], a, b)
    v["effect"]["levels"] = [la, lb]
    v["effect"]["frame"] = "unpinned"
    v["effect"]["anchor_a"], v["effect"]["anchor_b"] = {"at": list(a)}, {"at": list(b)}        # the places in the drawing (here the unpinned frame is the drawing)
    if verdict:
        v["verdict"] = verdict
    return v


def two_mirrored_storeys():
    """L1 and L2 are both the mirror image of L0 (the same drawing), each placed by its own pair of anchors."""
    cx = stack_cx(long_lines(), [long_lines(mirror_up), long_lines(mirror_up)])
    done = {}
    for n, up in enumerate(("L1", "L2")):
        done[2 * n], done[2 * n + 1] = pair_rows(up, f"m{n}", mirror_up(A1))
    VF.mirror_pairs(cx, done)
    VF.repin(cx, done)
    frames(cx)
    return cx, done


def frames(cx, shifts=None):
    """The packet's frame of each level: the drawing laid by the pins the published file made (``shifts``: level -> (dx, dy); none: the drawing itself)."""
    sh = shifts or {}
    cx.src.to_building = lambda lv, p: (p[0] + sh.get(lv, (0.0, 0.0))[0], p[1] + sh.get(lv, (0.0, 0.0))[1])


def test_cause3_compose_pins_names_the_anchors_that_place_each_storey():
    cx, done = two_mirrored_storeys()
    used: dict = {}
    pins = VF.compose_pins([done[k] for k in sorted(done)], cx.p, cx.src, used=used)
    assert used == {("L1", "L1"): ["m01", "m02"], ("L2", "L2"): ["m11", "m12"]} and getattr(pins["L2"], "flip_axis_deg", None) == 90.0


def test_cause3_a_shift_only_anchor_of_two_upper_storeys_that_the_mirrors_contradict_is_superseded_not_applied():
    cx, done = two_mirrored_storeys()
    a = mirror_up(A1)                                           # L1's stair, in the unpinned frame; the pins lay it on L0's
    done[4] = inherited("i1", a, (a[0] + 1.697, a[1]))          # a shift of 1.70 m that the mirrors to L0 do not say
    VF.supersede_inherited(cx, done)
    e = done[4]["effect"]
    assert e["superseded"]["by"] == ["m01", "m02", "m11", "m12"] and e["superseded"]["gap_m"] > cx.p["anchor_confirm_m"], e.get("superseded")
    assert done[4]["changes_draft"] is False and "superseded by m01, m02, m11, m12" in done[4]["message"], done[4]["message"]
    # it moves nothing: the pins do not change when it is part of the list
    before = VF.compose_pins([done[k] for k in sorted(done) if k != 4], cx.p, cx.src)
    after = VF.compose_pins([done[k] for k in sorted(done)], cx.p, cx.src)
    assert before == after


def test_cause3_an_anchor_the_pins_confirm_or_without_a_mirror_or_rejected_is_left_alone():
    cx, done = two_mirrored_storeys()
    a = mirror_up(A1)
    done[4] = inherited("i1", a, a)                                                     # the two things lie together under both pins
    done[5] = inherited("i2", a, (a[0] + 1.697, a[1]), verdict=VF.REJECTED)             # a refused one stays refused, untouched
    done[6] = inherited("i3", a, (a[0] + 1.697, a[1]), la="L0", lb="L3")                # L3 is not pinned and L0 is the reference: no mirror on either side
    VF.supersede_inherited(cx, done)
    assert not any("superseded" in done[k]["effect"] for k in (4, 5, 6)) and done[4]["changes_draft"] is True
    # no mirror anywhere: a disagreeing shift stays an ordinary anchor (the old behaviour)
    cx2 = stack_cx(long_lines(), [long_lines(), long_lines()])
    d2 = {0: inherited("i4", (1.0, 1.0), (2.7, 1.0))}
    VF.supersede_inherited(cx2, d2)
    assert "superseded" not in d2[0]["effect"]


def test_cause3_a_stale_record_of_an_earlier_round_is_measured_again():
    cx, done = two_mirrored_storeys()
    a = mirror_up(A1)
    done[4] = inherited("i1", a, a)
    done[4]["effect"]["superseded"] = {"by": ["x"], "gap_m": 9.0, "why": "old"}
    VF.supersede_inherited(cx, done)
    assert "superseded" not in done[4]["effect"]


def _apply_case(inherited_b_shift):
    from wenart.ingest import agent_reading as AGR

    from shapely.geometry import Polygon

    outline = Polygon([(0, 0), (20, 0), (20, 10), (0, 10)])
    ref = R2._fake_region("r1", [1, 0, 0, 0, 1, 0], outline, "L0", 0, "Zemin Kat")

    def upper(rid, level, order, box):
        return R2._fake_region(rid, [1, 0, 3.0, 0, 1, 1.0], outline, level, order, f"{order}. Kat", box=box)
    l1, l2 = upper("r3", "L1", 1, (60, 0, 70, 10)), upper("r4", "L2", 2, (80, 0, 90, 10))
    a0, a1 = (4.0, 3.0), (16.0, 7.0)
    b0, b1 = (23.0, 2.0), (11.0, 6.0)                              # drawing places of the upper drawing: building = drawing + (3, 1)
    pf = {"ok": True, "applied": True, "kind": "x", "axis_deg": 90.0, "pivot": [26.0, 3.0], "measured_by": "anchors", "why": "the anchors carry it"}
    decs = []
    for n, up in enumerate((l1, l2)):
        for k, (a, b) in enumerate(((a0, b0), (a1, b1))):
            d = R2._decision(f"m{n}{k}", ref, up, list(a), list(b), f"ta{n}{k}", f"tb{n}{k}")
            d["effect"]["measured"] = True
            d["effect"]["pair_flip"] = dict(pf, **{"with": [f"m{n}0", f"m{n}1"]})
            decs.append(d)
    inh = R2._decision("i1", l1, l2, list(b1), [b1[0] + inherited_b_shift, b1[1]], "tai", "tbi")
    inh["effect"]["measured"] = True
    decs.append(inh)
    out = AGR.pin_registration([ref, l1, l2], ref, {"r1": outline, "r3": outline, "r4": outline}, {"project": "x", "decisions": decs}, [])
    return {o["id"]: o for o in out}, l1, l2


def test_cause3_apply_records_a_shift_only_anchor_the_mirror_placement_contradicts():
    out, l1, l2 = _apply_case(1.697)
    assert out["i1"]["outcome"] == "recorded" and "superseded by m10, m11" in out["i1"]["message"] and "not applied" in out["i1"]["message"], out["i1"]
    assert [out[k]["outcome"] for k in ("m00", "m01", "m10", "m11")] == ["applied"] * 4
    assert l2.registration.get("mirrored") is True and l1.registration.get("mirrored") is True


def test_cause3_apply_keeps_an_anchor_the_mirror_placement_confirms():
    out, _, _ = _apply_case(0.0)
    assert out["i1"]["outcome"] == "applied" and "superseded" not in out["i1"]["message"], out["i1"]


def test_cause3_apply_records_a_decision_the_verifier_superseded():
    from wenart.ingest import agent_reading as AGR
    from shapely.geometry import Polygon

    outline = Polygon([(0, 0), (20, 0), (20, 10), (0, 10)])
    ref = R2._fake_region("r1", [1, 0, 0, 0, 1, 0], outline, "L0", 0, "Zemin Kat")
    up = R2._fake_region("r3", [1, 0, 3.0, 0, 1, 1.0], outline, "L1", 1, "1. Kat", box=(60, 0, 70, 10))
    d = R2._decision("d0", ref, up, [4.0, 3.0], [23.0, 2.0], "ta", "tb")
    d["effect"]["measured"] = True
    d["effect"]["superseded"] = {"by": ["p1", "p2"], "gap_m": 1.7, "why": "a shift only"}
    out = AGR.pin_registration([ref, up], ref, {}, {"project": "x", "decisions": [d]}, [])
    assert out[0]["outcome"] == "recorded" and "superseded by p1, p2" in out[0]["message"] and up.transform_to_building[2] == 3.0


def test_cause3_the_contract_checks_the_superseded_record():
    from wenart.schema import contracts as C

    eff = {"op": "stacking_anchor", "levels": ["L1", "L2"], "things": ["a", "b"], "shift_m": [1.0, 0.0],
           "superseded": {"by": ["p1"], "gap_m": 1.7, "why": "a shift only"}}
    assert not [x for x in C.check_anchor_effect(eff, "d") if "superseded" in x]
    for bad in ({"by": [], "gap_m": 1.7, "why": "x"}, {"by": ["p1"], "why": "x"}, "yes"):
        assert [x for x in C.check_anchor_effect(dict(eff, superseded=bad), "d") if "superseded" in x], bad


def test_cause3_the_standing_mark_that_sets_changes_draft_again_does_not_undo_the_supersession_and_the_message_is_said_once():
    cx, done = two_mirrored_storeys()
    a = mirror_up(A1)
    done[4] = inherited("i1", a, (a[0] + 1.697, a[1]))
    VF.supersede_inherited(cx, done)
    done[4]["changes_draft"] = True                              # ``standing.mark``: what changed the draft before still does
    VF.supersede_inherited(cx, done)                             # ``verify`` measures the verdicts once more after the marks
    assert done[4]["changes_draft"] is False and done[4]["message"].count("superseded by") == 1, done[4]["message"]


# ------------------------------------------------------------------------------------------------------ review pass 1 (12 Dec 2026)
def test_review1_an_inherited_anchor_that_agrees_with_the_mirror_in_the_packets_frame_is_not_superseded():
    """Finding 1: the pins are composed on the packet's frames (the published pins applied); the inherited centres are of the unpinned reading. The two
    things lie together in the packet frame; read as they stand they lie 1.7 m apart."""
    cx, done = two_mirrored_storeys()
    s1, s2 = (1.747, -2.198), (0.998, -0.675)                          # what the published file moved L1 and L2 by
    frames(cx, {"L1": s1, "L2": s2})
    p = mirror_up(A1)                                                   # both things at p in the packet frame
    a = (p[0] - s1[0], p[1] - s1[1])
    b = (p[0] - s2[0], p[1] - s2[1])                                    # the unpinned centres differ by (0.749, -1.523)
    done[4] = inherited("i1", a, b)
    VF.supersede_inherited(cx, done)
    assert "superseded" not in done[4]["effect"] and done[4]["changes_draft"] is True, done[4]["effect"].get("superseded")
    # the same anchor with its second thing really 1.7 m off in the packet frame is still superseded
    done[5] = inherited("i2", a, (b[0] + 1.7, b[1]))
    VF.supersede_inherited(cx, done)
    assert done[5]["effect"]["superseded"]["gap_m"] == pytest.approx(1.7, abs=0.05)


def test_review1_an_inherited_anchor_without_a_place_in_the_drawing_is_not_measured_at_all():
    cx, done = two_mirrored_storeys()
    a = mirror_up(A1)
    done[4] = inherited("i1", a, (a[0] + 1.7, a[1]))
    done[4]["effect"].pop("anchor_a"), done[4]["effect"].pop("anchor_b")
    VF.supersede_inherited(cx, done)
    assert "superseded" not in done[4]["effect"], "two frames cannot be told apart without the drawn place: nothing is superseded on a guess"


def test_review2_an_anchor_that_is_a_storeys_only_placement_is_never_superseded():
    cx = stack_cx(long_lines(), [long_lines(mirror_up), long_lines(mirror_up)])
    done = {}
    done[0], done[1] = pair_rows("L1", "m0", mirror_up(A1))             # L1 is mirrored on L0; L2 has no anchor of its own
    VF.mirror_pairs(cx, done)
    VF.repin(cx, done)
    frames(cx)
    a = mirror_up(A1)
    done[2] = inherited("i1", a, (a[0], a[1] + 3.0))
    VF.supersede_inherited(cx, done)
    assert sorted(cx.pins) == ["L1"] and "superseded" not in done[2]["effect"] and done[2]["changes_draft"] is True


def test_review3_the_residual_is_measured_about_the_axis_the_pin_applies():
    from wenart.sheets import register as RG

    def cluster(move):
        sq = [((4.5, 4.5), (5.5, 4.5)), ((5.5, 4.5), (5.5, 5.5)), ((5.5, 5.5), (4.5, 5.5)), ((4.5, 5.5), (4.5, 4.5)), ((4.5, 5.0), (5.5, 5.0)), ((5.0, 4.5), (5.0, 5.5))]
        return [(move(a), move(b)) for a, b in sq]
    th = math.radians(90.5)                                              # the true axis: within 1 degree of the drawing's own, kind x
    R = [[math.cos(2 * th), math.sin(2 * th)], [math.sin(2 * th), -math.cos(2 * th)]]

    def mirror(q):
        x, y = q[0] - 5.0, q[1] - 5.0
        return (R[0][0] * x + R[0][1] * y + 6.0, R[1][0] * x + R[1][1] * y + 3.0)
    a0, a1 = (5.0, 5.0), (30.0, 5.0)                                    # a 25 m pair: the bisector hides 2 L sin(0.5 degrees) = 0.44 m
    cx = R2._walls_cx(cluster(lambda q: q), cluster(lambda q: (q[0] + 1.0, q[1] - 2.0)))
    done = {0: R2._anchor_verdict("p1", ["ta0", "tb0"], a0, mirror(a0)), 1: R2._anchor_verdict("p2", ["ta1", "tb1"], a1, mirror(a1))}
    fl, _ = RG.anchor_flip(a0, mirror(a0), a1, mirror(a1), cx.p)
    assert fl["residual_m"] < 0.01 and fl["snapped_residual_m"] > 0.4, fl
    VF.mirror_pairs(cx, done)
    pf = done[0]["effect"]["pair_flip"]
    assert pf["residual_m"] == fl["snapped_residual_m"] and pf["applied"] is False and pf["measured_by"] is None, pf
    # the pin the verdict would give lands the second anchor exactly where the verdict says
    b1 = RG.pin_point(RG.Pin(*fl["shift"], 90.0, fl["pivot"]), mirror(a1))
    assert math.hypot(b1[0] - a1[0], b1[1] - a1[1]) == pytest.approx(fl["snapped_residual_m"], abs=0.01)


def test_review4_the_mirror_line_of_the_map_is_compared_not_the_pivots():
    def very_long(move=lambda q: q, n=6):
        return [(move((-1000.0, 2.0 * k)), move((1000.0, 2.0 * k))) for k in range(n)]

    # A: the same map for L1 and L2, but L1's first anchor is the OTHER thing: the pivots lie 13 m apart, the lines of the maps coincide
    cx = stack_cx(very_long(), [very_long(mirror_up), very_long(mirror_up)])
    s0, s1 = pair_rows("L1", "s", off_along(mirror_up(A1), mirror_up(A0), 0.12), a0=A1, a1=A0)
    c0, c1 = pair_rows("L2", "c", mirror_up(A1))
    done = {0: s0, 1: s1, 2: c0, 3: c1}
    VF.mirror_pairs(cx, done)
    sib = done[0]["effect"]["pair_flip"]
    assert sib["applied"] is True and sib["measured_by"] == "stack" and sib["confirmed_by"] == "L2" and sib["confirmed_with"] == ["c1", "c2"], sib
    # B: the same pivot, another map (the lower thing 1 m further on): the lines lie 0.5 m apart, the stack does not confirm, and says nothing of 0.000 m
    def other(q):
        return (20.0 - q[0] + 1.0, q[1] - 2.0)
    cx = stack_cx(very_long(), [very_long(other), very_long(mirror_up)])
    pb0 = mirror_up(A0)
    s0 = R2._anchor_verdict("s1", ["ta0s", "tb0s"], (A0[0] + 1.0, A0[1]), pb0)
    s1 = R2._anchor_verdict("s2", ["ta1s", "tb1s"], (A1[0] + 1.0, A1[1]), off_along(pb0, mirror_up(A1), 0.12))
    for v in (s0, s1):
        v["effect"]["levels"] = ["L0", "L1"]
    c0, c1 = pair_rows("L2", "c", mirror_up(A1))
    done = {0: s0, 1: s1, 2: c0, 3: c1}
    VF.mirror_pairs(cx, done)
    assert done[0]["effect"]["pair_flip"]["applied"] is False and not done[0]["effect"]["pair_flip"].get("confirmed_by")


def two_region_case(l2_extra=0.0, l1_by="anchors", with_l1_stack=False):
    """L1 and L2 on the reference storey; both drawn mirrored. ``l2_extra``: the second pair of L2 is that much longer (m)."""
    from shapely.geometry import Polygon

    outline = Polygon([(0, 0), (20, 0), (20, 10), (0, 10)])
    ref = R2._fake_region("r1", [1, 0, 0, 0, 1, 0], outline, "L0", 0, "Zemin Kat")

    def upper(rid, level, order, box):
        return R2._fake_region(rid, [1, 0, 3.0, 0, 1, 1.0], outline, level, order, f"{order}. Kat", box=box)
    l1, l2 = upper("r3", "L1", 1, (60, 0, 70, 10)), upper("r4", "L2", 2, (80, 0, 90, 10))
    a0, a1 = (4.0, 3.0), (16.0, 7.0)
    b0, b1 = (23.0, 2.0), (11.0, 6.0)
    va = (a1[0] - a0[0], a1[1] - a0[1])
    ln = math.hypot(*va)
    k = (ln + l2_extra) / ln
    b1_long = (b0[0] - va[0] * k, b0[1] + va[1] * k)
    decs = []
    for n, (up, second, by) in enumerate(((l1, b1, l1_by), (l2, b1_long, "anchors"))):
        pf = {"ok": True, "applied": True, "kind": "x", "axis_deg": 90.0, "pivot": [26.0, 3.0], "measured_by": by, "why": "carried",
              "with": [f"n{n}0", f"n{n}1"]}
        if by == "stack":
            pf.update(confirmed_by="L2", confirmed_with=["n10", "n11"])
        for k_, (a, b) in enumerate(((a0, b0), (a1, second))):
            d = R2._decision(f"n{n}{k_}", ref, up, list(a), list(b), f"ta{n}{k_}", f"tb{n}{k_}")
            d["effect"]["measured"] = True
            d["effect"]["pair_flip"] = dict(pf)
            decs.append(d)
    from wenart.ingest import agent_reading as AGR

    out = AGR.pin_registration([ref, l1, l2], ref, {"r1": outline, "r3": outline, "r4": outline}, {"project": "x", "decisions": decs}, [])
    return {o["id"]: o for o in out}, l1, l2


def test_review5_a_mirror_that_fails_at_apply_is_recorded_not_applied_and_the_storey_is_not_moved_by_the_shift_alone():
    out, l1, l2 = two_region_case(l2_extra=0.12)                         # over anchor_flip_residual_m (0.10), under stacking_flip_tol_m
    assert [out[k]["outcome"] for k in ("n10", "n11")] == ["failed", "failed"], out
    assert "not hold" in out["n11"]["message"] and "off the reflection" in out["n11"]["message"] and "recorded, not applied" in out["n11"]["message"]
    assert l2.transform_to_building == [1, 0, 3.0, 0, 1, 1.0] and not l2.registration.get("mirrored"), l2.transform_to_building
    assert l1.registration.get("mirrored") is True, "the other storey is placed as before"


def test_review6_a_stack_confirmed_pair_is_mirrored_only_when_the_confirming_storey_was_mirrored_in_the_same_run():
    out, l1, l2 = two_region_case(l1_by="stack")
    assert [out[k]["outcome"] for k in ("n00", "n01", "n10", "n11")] == ["applied"] * 4
    assert l1.registration.get("mirrored") is True and l2.registration.get("mirrored") is True
    out, l1, l2 = two_region_case(l2_extra=0.12, l1_by="stack")           # the confirming storey fails at apply
    assert [out[k]["outcome"] for k in ("n00", "n01")] == ["failed", "failed"] and "was not placed mirrored in this run" in out["n01"]["message"], out
    assert not l1.registration.get("mirrored")


def test_review7_two_mirror_pins_within_their_residuals_do_not_supersede_a_shared_thing():
    cx, done = two_mirrored_storeys()
    a = mirror_up(A1)
    done[4] = inherited("i1", a, (a[0] + 0.2, a[1]))                      # 0.2 m: the two mirrors' accepted residuals can add up to that
    done[5] = inherited("i2", a, (a[0] + 0.5, a[1]))
    VF.supersede_inherited(cx, done)
    assert "superseded" not in done[4]["effect"] and done[5]["effect"]["superseded"]["gap_m"] == pytest.approx(0.5, abs=0.01)
    from wenart.reading_agent import BUILTIN, params
    assert BUILTIN["anchor_supersede_m"] == params()["anchor_supersede_m"] >= params()["anchor_flip_residual_m"]


def test_review8_9_the_notes_say_each_thing_once_and_the_second_anchor_of_a_mirror_is_not_a_disagreement():
    out, l1, l2 = two_region_case()
    assert "second anchor of the mirror" in out["n01"]["message"] and "differs by" not in out["n01"]["message"], out["n01"]["message"]
    from wenart.ingest import agent_reading as AGR
    from shapely.geometry import Polygon

    outline = Polygon([(0, 0), (20, 0), (20, 10), (0, 10)])
    ref = R2._fake_region("r1", [1, 0, 0, 0, 1, 0], outline, "L0", 0, "Zemin Kat")
    up = R2._fake_region("r3", [1, 0, 3.0, 0, 1, 1.0], outline, "L1", 1, "1. Kat", box=(60, 0, 70, 10))
    d = R2._decision("d0", ref, up, [4.0, 3.0], [23.0, 2.0], "ta", "tb")
    d["effect"]["measured"] = True
    d["effect"]["superseded"] = {"by": ["p1"], "gap_m": 1.7, "why": "a shift only"}
    got = AGR.pin_registration([ref, up], ref, {}, {"project": "x", "decisions": [d]}, [])[0]["message"]
    assert got.count("recorded, not applied") == 1, got


def test_review10_a_record_that_the_second_run_removes_takes_its_text_and_its_changes_draft_with_it():
    cx, done = two_mirrored_storeys()
    a = mirror_up(A1)
    done[4] = inherited("i1", a, (a[0] + 1.7, a[1]))
    VF.supersede_inherited(cx, done)
    assert done[4]["changes_draft"] is False and "superseded by" in done[4]["message"]
    done[4]["effect"]["anchor_b"]["at"] = list(a)                         # the effect was replaced in between: the two things lie together now
    VF.supersede_inherited(cx, done)
    assert "superseded" not in done[4]["effect"] and done[4]["changes_draft"] is True and "superseded by" not in done[4]["message"], done[4]["message"]


def test_review11_the_contract_checks_the_verdicts_measure_and_the_confirming_anchors():
    from wenart.schema import contracts as C

    eff = {"op": "stacking_anchor", "levels": ["L0", "L1"], "things": ["a", "b"], "shift_m": [0.0, 0.0], "measured_by": "anchors",
           "pair_flip": {"ok": True, "applied": True, "kind": "x", "axis_deg": 90.0, "pivot": [1.0, 2.0], "measured_by": "stack", "confirmed_by": "L2",
                         "confirmed_with": ["p1", "p2"]}}
    assert not [x for x in C.check_anchor_effect(eff, "d") if "measured_by" in x or "confirmed_with" in x]
    assert [x for x in C.check_anchor_effect(dict(eff, measured_by="luck"), "d") if "measured_by" in x]
    bad = dict(eff, pair_flip=dict(eff["pair_flip"], confirmed_with=["p1"]))
    assert [x for x in C.check_anchor_effect(bad, "d") if "confirmed_with" in x]


def test_review_p1_an_anchor_on_a_variant_region_of_a_level_is_never_superseded_on_the_levels_placement():
    """A level of two regions (its main plan r2 and a variant plan r2v of the same storey): the variant is placed by its own anchors, in its own transform."""
    cx = stack_cx(long_lines(), [long_lines(mirror_up), long_lines(mirror_up)])
    done = {}
    for n, (up, rg) in enumerate((("L1", "r1"), ("L2", "r2"))):
        done[2 * n], done[2 * n + 1] = pair_rows(up, f"m{n}", mirror_up(A1))
        for v in (done[2 * n], done[2 * n + 1]):
            v["effect"]["anchor_a"], v["effect"]["anchor_b"] = {"region": "r0"}, {"region": rg}
    VF.mirror_pairs(cx, done)
    VF.repin(cx, done)
    frames(cx)
    cx.src.level_region = lambda lv: {"L0": "r0", "L1": "r1", "L2": "r2"}.get(lv)
    used = {}
    VF.compose_pins([done[k] for k in sorted(done)], cx.p, cx.src, used=used)
    assert sorted(used) == [("L1", "r1"), ("L2", "r2")], used
    a = mirror_up(A1)
    far = (a[0] + 3.0, a[1])
    done[4] = inherited("i_main", a, far)                                   # the main region r2 is placed by other anchors: contradicted, superseded
    done[4]["effect"]["anchor_a"], done[4]["effect"]["anchor_b"] = {"region": "r1", "at": list(a)}, {"region": "r2", "at": list(far)}
    done[5] = inherited("i_variant", a, far)                                # r2v is not placed by any anchor of this file: this one is its only placement
    done[5]["effect"]["anchor_a"], done[5]["effect"]["anchor_b"] = {"region": "r1", "at": list(a)}, {"region": "r2v", "at": list(far)}
    VF.supersede_inherited(cx, done)
    assert done[4]["effect"].get("superseded") and "superseded" not in done[5]["effect"] and done[5]["changes_draft"] is True
