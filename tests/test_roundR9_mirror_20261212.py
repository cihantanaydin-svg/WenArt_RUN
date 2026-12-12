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
