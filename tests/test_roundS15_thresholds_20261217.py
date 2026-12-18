"""Structure round S15 review R5 (17 Dec 2026): every threshold of the round is read by the code. Each test changes ONE value and shows that the
decision changes (a value pinned only by equality with its twin in defaults.yaml could be dead)."""
from __future__ import annotations

import copy

import pytest

from tests.test_roundS15_outdoor_20261217 import label, seg, west_wing_balcony
from tests.test_roundS15_reader_20261217 import BLOCKS, PROP, block_cx, candidates, cx_with, rb, space
from wenart.levels import outdoor as OD
from wenart.reading_agent import verify as VF

A = (2.0, -0.7)


def rect(stated=5.7, lines=None, **over):
    facade, ls = west_wing_balcony(with_pipe=False)
    return OD.drawn_rectangle(A, ls if lines is None else lines, facade, stated, (), "balcony", **over)


def with_value(monkeypatch, key, value):
    monkeypatch.setitem(OD.SPACE, key, value)


def test_outdoor_area_tol_decides_which_printed_area_a_drawn_rectangle_confirms(monkeypatch):
    assert rect(6.2) is not None                              # 5.7 m2 against 6.2: 8 %
    with_value(monkeypatch, "outdoor_area_tol", 0.05)
    assert rect(6.2) is None
    area = {"id": "a", "label": "BALKON", "label_raw": "BALKON", "anchor": A, "stated_area_m2": 6.2}
    facade, ls = west_wing_balcony(with_pipe=False)
    assert OD.read_outline(dict(area), ls, facade) is None or OD.read_outline(dict(area), ls, facade)["off"] > 0.05


def test_outline_candidate_band_and_outline_candidates_max_decide_what_the_reader_is_offered(monkeypatch):
    facade, ls = west_wing_balcony(with_pipe=False)
    args = (A, ls, facade, 7.0, (), "balcony")                # 5.7 m2 against 7.0: 18 % off
    assert OD.drawn_candidates(*args)
    with_value(monkeypatch, "outline_candidate_band", 0.10)
    assert OD.drawn_candidates(*args) == []
    with_value(monkeypatch, "outline_candidate_band", 0.35)
    twin = ls + [seg("b2", (0.2, -1.8), (4.0, -1.8)), seg("l2", (0.2, 0.0), (0.2, -1.8)), seg("r2", (4.0, -1.8), (4.0, -0.3))]    # a second railing line
    many = OD.drawn_candidates(A, twin, facade, 6.0, (), "balcony")
    assert len(many) >= 2
    with_value(monkeypatch, "outline_candidates_max", 1)
    assert len(OD.drawn_candidates(A, twin, facade, 6.0, (), "balcony")) == 1


def test_rect_sides_min_candidate_decides_whether_an_open_outline_is_listed(monkeypatch):
    facade, ls = west_wing_balcony(with_pipe=False)
    three = [s for s in ls if s["id"] != "r"] + [seg("stub", (4.0, -0.2), (4.0, 0.0), "WALL")]     # the east side is a stub of line only
    assert OD.drawn_candidates(A, three, facade, 5.7, (), "balcony")
    with_value(monkeypatch, "rect_sides_min_candidate", 4)
    assert OD.drawn_candidates(A, three, facade, 5.7, (), "balcony") == []


def test_rect_sides_min_decides_how_many_sides_build(monkeypatch):
    facade, ls = west_wing_balcony(with_pipe=False)
    three = [s for s in ls if s["id"] != "r"] + [seg("stub", (4.0, -0.2), (4.0, 0.0), "WALL")]
    assert rect(5.7, three) is None
    with_value(monkeypatch, "rect_sides_min", 3)
    assert rect(5.7, three) is not None, "the value is read (and a lower one would build an open outline: the review's reason for 4)"


def test_rect_side_cover_decides_when_a_side_is_drawn(monkeypatch):
    assert rect() is not None                                  # the east railing covers 80 % of its side
    with_value(monkeypatch, "rect_side_cover", 0.9)
    assert rect() is None


def test_rect_ends_cover_decides_how_much_of_a_gapped_side_must_be_drawn(monkeypatch):
    facade, ls = west_wing_balcony(with_pipe=False)
    gapped = [s for s in ls if s["id"] != "r"] + [seg("r1", (4.0, -1.5), (4.0, -1.2), "RAIL"), seg("r2", (4.0, -0.3), (4.0, 0.0), "RAIL")]
    assert rect(5.7, gapped) is not None                       # 0.6 m of 1.5 m: 40 %
    with_value(monkeypatch, "rect_ends_cover", 0.5)
    assert rect(5.7, gapped) is None


def test_rect_min_and_max_side_bound_the_rectangle(monkeypatch):
    with_value(monkeypatch, "rect_min_side_m", 2.0)
    assert rect() is None                                      # the balcony is 1.5 m deep
    with_value(monkeypatch, "rect_min_side_m", 0.6)
    with_value(monkeypatch, "rect_max_side_m", 3.0)
    assert rect() is None                                      # and 3.8 m long


def test_rect_snap_m_decides_which_lines_are_one(monkeypatch):
    facade, ls = west_wing_balcony(with_pipe=False)
    base = rect(5.7, ls)
    with_value(monkeypatch, "rect_snap_m", 0.001)
    split = [seg("b1", (0.2, -1.5), (2.0, -1.5)), seg("b2", (2.0, -1.504), (4.0, -1.504))]       # one line drawn in two pieces 0.4 mm apart
    pieces = [s for s in ls if s["id"] != "b"] + split
    assert rect(5.7, pieces) is None
    with_value(monkeypatch, "rect_snap_m", 0.03)
    assert rect(5.7, pieces) is not None and base is not None


def test_rect_lean_m_decides_how_near_the_building_the_rectangle_must_lie(monkeypatch):
    facade, ls = west_wing_balcony(with_pipe=False)
    far = [dict(s, pts=[(p[0], p[1] - 0.3) for p in s["pts"]]) for s in ls]             # all of it 0.3 m away from the facade
    assert rect(5.7, far) is not None
    with_value(monkeypatch, "rect_lean_m", 0.1)
    assert rect(5.7, far) is None


def test_rect_facade_overlap_max_decides_how_much_of_the_rectangle_may_lie_in_the_building(monkeypatch):
    facade, ls = west_wing_balcony(with_pipe=False)
    inside = [seg("top", (0.2, 0.2), (4.0, 0.2), "RAIL"), seg("l", (0.2, 0.2), (0.2, -1.5)), seg("b", (0.2, -1.5), (4.0, -1.5)),
              seg("r", (4.0, -1.5), (4.0, 0.2))]                                                # its top side 0.2 m inside the building
    assert rect(None, inside) is None, "6 % of the rectangle lies in the building (default 5 %)"
    with_value(monkeypatch, "rect_facade_overlap_max", 0.5)
    got = rect(None, inside)
    assert got is not None and got["area_m2"] == pytest.approx(6.06, abs=0.05), "the part inside (0.4 m2 of 6.46) the building is cut off"


def test_rect_finish_max_and_rect_short_lines_max_bound_the_search(monkeypatch):
    assert rect() is not None
    with_value(monkeypatch, "rect_finish_max", 0)
    assert rect() is None
    with_value(monkeypatch, "rect_finish_max", 400)
    with_value(monkeypatch, "rect_ends_cover", 0.1)            # the pieces are 20 % of their side: this test is about the search, not the cover
    facade, ls = west_wing_balcony(with_pipe=False)
    three = [s for s in ls if s["id"] != "r"] + [seg("r1", (4.0, -1.5), (4.0, -1.35)), seg("r2", (4.0, -0.15), (4.0, 0.0))]     # the east side: two short pieces (0.3 m in all)
    crowd = [seg(f"c{k}", (2.3 + 0.4 * k, -0.6), (2.3 + 0.4 * k, -0.7), "RAIL") for k in range(3)]    # 3 nearer short lines
    assert rect(5.7, three + crowd) is not None
    with_value(monkeypatch, "rect_short_lines_max", 2)
    assert rect(5.7, three + crowd) is None, "the pieces of the east side are no longer among the nearest short lines"


def test_rect_unstated_m2_decides_which_size_an_unstated_kind_may_have(monkeypatch):
    assert rect(None) is not None
    with_value(monkeypatch, "rect_unstated_m2", {"balcony": (1.5, 4.0), "porch": (1.5, 15.0), "canopy": (1.0, 30.0)})
    assert rect(None) is None


# ------------------------------------------------------------------------------------------------ the reader's values
def test_outdoor_outline_tol_and_off_max_decide_the_label_and_the_refusal():
    area, _ = candidates(6.5)
    c = area["outline_candidates"]                              # 5.7 m2 against 6.5: 12 % off
    p = VF.params()
    cx = cx_with(space(6.5, c))
    assert VF.v_outdoor_outline(cx, PROP)[0] == VF.INFERRED
    cx.p = dict(p, outdoor_outline_tol=0.15)
    assert VF.v_outdoor_outline(cx, PROP)[0] == VF.FROM_DOCUMENTS, "outdoor_outline_tol is read"
    cx.p = dict(p, outdoor_outline_off_max=0.05)
    assert VF.v_outdoor_outline(cx, PROP)[0] == VF.REJECTED, "outdoor_outline_off_max is read"


def test_region_block_tol_decides_how_exact_a_table_entry_must_be():
    cx = block_cx()
    assert VF.v_region_block(cx, rb("r3", "B"))[0] == VF.FROM_DOCUMENTS            # 206.4 against 206.0: 0.2 %
    cx.p = dict(VF.params(), region_block_tol=0.0001)
    assert VF.v_region_block(cx, rb("r3", "B"))[0] == VF.REJECTED
