"""Looks round L4, the top storey's cladding (13 Dec 2026; real19's top storey was walnut though it repeats the plan of L1):
the scheme's upper cladding goes on the top storey only when it is its own volume (set back from, or different from, every
storey below); a straight stack or a repeated typical floor keeps the facade finish of the storeys below. CPU, pure."""
import pytest

from wenart.audit import lessons as L
from wenart.blender import facade as FA
from wenart.blender import finish_rules as FR
from wenart.schema import contracts as CT


def _walls(lid, x0, y0, x1, y1, t=0.2):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [{"id": f"w_{lid}_{i}", "level_id": lid, "start": list(pts[i]), "end": list(pts[(i + 1) % 4]), "thickness": t,
             "status": "verified", "evidence": []} for i in range(4)]


def _house(rects):
    """``rects``: one (x0, y0, x1, y1) per storey, lowest first."""
    levels = [{"id": f"L{i}", "kind": "floor", "elevation": 3.0 * i, "height": 2.8} for i in range(len(rects))]
    walls = [w for i, r in enumerate(rects) for w in _walls(f"L{i}", *r)]
    return {"levels": levels, "walls": walls, "openings": []}


def _upper(b, outlines=None):
    return [f for f in FA.scheme_faces(b, {"family": "modern"}, b["levels"], outlines) if f.get("upper")]


def test_a_straight_stack_keeps_one_finish():
    b = _house([(0, 0, 12, 8)] * 3)
    assert _upper(b) == []
    d = FA.upper_storey(b, FA.scheme_of({"family": "modern"}), b["levels"])
    assert d["clad"] is False and d["measured"] and d["same_as"] == "L1" and d["iou"] == pytest.approx(1.0)
    assert "repeats the plan" in d["reason"] and CT.check_upper_storey(d) == []


def test_a_set_back_penthouse_gets_the_upper_finish():
    b = _house([(0, 0, 12, 8), (0, 0, 12, 8), (0, 0, 12, 5.0)])         # the top storey set back 3 m on one side
    up = _upper(b)
    assert [(f["material"], f["level_id"]) for f in up] == [("wood_cladding", "L2")]
    assert "its own volume" in up[0]["reason"]
    d = FA.upper_storey(b, FA.scheme_of({"family": "modern"}), b["levels"])
    assert d["clad"] and d["setback_m"] == pytest.approx(3.0, abs=0.05) and CT.check_upper_storey(d) == []


def test_a_small_set_back_under_the_named_distance_is_no_new_volume():
    b = _house([(0, 0, 12, 8), (0, 0, 12, 8), (0, 0.15, 12, 8)])          # 0.15 m: under upper_setback_min_m
    assert FR.params()["upper_setback_min_m"] > 0.15
    assert _upper(b) == []


def test_a_typical_floor_repeated_over_another_plan_is_not_a_penthouse():
    # real19's pattern: L1 and L3 are one plan, L2 (a wider one) between them: the top repeats L1
    b = _house([(0, 0, 21.9, 14.4), (2.4, 0, 19.7, 14.4), (1.4, 0, 21.9, 14.5), (2.4, 0, 19.7, 14.4)])
    assert _upper(b) == []
    d = FA.upper_storey(b, FA.scheme_of({"family": "modern"}), b["levels"])
    assert d["same_as"] == "L1" and not d["clad"]


def test_without_walls_the_rule_before_this_round_stands():
    b = {"levels": [{"id": f"L{i}", "kind": "floor", "elevation": 3.0 * i, "height": 2.8} for i in range(2)],
         "walls": [], "openings": []}
    d = FA.upper_storey(b, FA.scheme_of({"family": "scandinavian"}), b["levels"])
    assert d["clad"] and d["measured"] is False and "cannot be compared" in d["reason"]
    assert [f["level_id"] for f in FA.scheme_faces(b, {"family": "scandinavian"}, b["levels"]) if f.get("upper")] == ["L1"]
    assert FA.upper_storey(b, FA.scheme_of({"family": "mediterranean"}), b["levels"]) is None


def test_the_given_outlines_are_compared_before_the_walls():
    b = _house([(0, 0, 12, 8)] * 2)
    inset = {"L0": [[0, 0], [12, 0], [12, 8], [0, 8]], "L1": [[0, 0], [12, 0], [12, 4], [0, 4]]}
    assert [f["level_id"] for f in _upper(b, inset)] == ["L1"]


def test_argus_does_not_find_a_house_whose_top_storey_repeats_the_plan_left_render():
    b = {"levels": _house([(0, 0, 12, 8)] * 2)["levels"], "facade": {"faces": []}}
    look = {"object": "exterior", "field": "facade", "value": "render",
            "reason": "facade scheme (modern): render in off white (no drawing, brief or style names the facade)"}
    assert [f["check"] for f in L.one_render_facades(b, {"assumed": [look]})] == ["U26"]
    same = {"object": "L1", "field": "facade_upper_storey", "value": "same as below", "reason": "repeats L0"}
    assert L.one_render_facades(b, {"assumed": [look, same]}) == []
