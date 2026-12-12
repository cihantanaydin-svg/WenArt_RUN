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
    near, far = mover(0.04), mover(0.08)                  # mirror lines 0.04 m and 0.08 m from the confirming storey's (and 0.04 m from each other)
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
