"""Round S18 (17 Dec 2026), the reader round on real26: the riser count of ``stair_route`` is the tread count of all the plans that draw the stair.

A plan draws a stair only up to its cut. A basement stair numbered 1 to 8 before its cut, whose storey is 3.10 m, was refused with "0.388 m each; a
riser is 0.14-0.22 m" while the plan above draws the same stair whole with 16 numbered treads. No pod, no model, no network.
"""
from __future__ import annotations

import pytest
import yaml

from wenart import brief
from wenart.reading_agent import verify as VF
from wenart.reading_agent import BUILTIN
from wenart.reading_agent.source import Source


def _stair(sid, lid, c, drawn):
    return {"id": sid, "level_id": lid, "type": "stair", "footprint": {"center": list(c), "size": [2.6, 2.6], "rotation_deg": 0.0},
            "stair": {"flights": [{"start": [c[0], c[1] - 1.0], "end": [c[0], c[1] + 1.0], "width": 1.2, "lines": drawn, "spacing": 0.25}],
                      "direction": [0.0, 1.0], "direction_assumed": False, "steps_drawn": drawn}}


def _cx(upper=16, upper_center=(5.0, 5.0), rise=3.1):
    furniture = [_stair("f_L0_001", "L0", (5.0, 5.0), 8)]
    if upper:
        furniture.append(_stair("f_L1_001", "L1", upper_center, upper))
    building = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": rise}],
                "walls": [], "openings": [], "rooms": [], "level_marks": [], "documents": [], "furniture": furniture}
    return VF.Ctx(Source("p", building, {}), {}, [], VF.params())


def _route(cx):
    return VF.v_stair_route(cx, {"id": "s", "kind": "stair_route", "points_at": ["f_L0_001"],
                                 "answer": {"from": "L0", "to": "L1", "direction": "up"}})


def test_numbers_that_stop_at_the_cut_take_the_count_of_the_plan_above_that_draws_the_stair_whole():
    cx = _cx()
    got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
    assert got["risers"] == 16 and got["kind"] == "numbers" and got["upper_stair"] == "f_L1_001" and got["own_count"] == 8
    assert "16" in got["source"] and "8" in got["source"]                         # the count used and why are named
    verdict, msg, checks, effect, changes = _route(cx)
    assert verdict != VF.REJECTED, msg
    rb = next(c for c in checks if c["name"] == "riser_height")
    assert rb["ok"] and rb["value"] == pytest.approx(3.1 / 16, abs=0.001)


def test_without_a_stair_over_the_same_place_or_with_a_count_that_does_not_fit_the_veto_stands():
    for cx in (_cx(upper=0), _cx(upper_center=(20.0, 20.0)), _cx(upper=10)):       # none above, elsewhere, 0.31 m each
        got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
        assert "upper_stair" not in got and got["risers"] != 16
        assert _route(cx)[0] == VF.REJECTED


def test_the_share_is_a_named_value_read_by_the_code_and_pinned(monkeypatch, tmp_path):
    yml = yaml.safe_load(open(brief.DEFAULTS_PATH))["reading_agent"]
    assert yml["tread_upper_share"] == BUILTIN["tread_upper_share"] == 0.5
    p = tmp_path / "d.yaml"
    d = yaml.safe_load(open(brief.DEFAULTS_PATH))
    d["reading_agent"]["tread_upper_share"] = 1.01                                  # no footprint shares that much
    p.write_text(yaml.safe_dump(d))
    monkeypatch.setattr(brief, "DEFAULTS_PATH", p)
    cx = _cx()
    assert "upper_stair" not in VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)


def test_r2_in_a_stacked_core_the_next_flight_up_is_another_stair_and_the_veto_stands():
    cx = _cx()
    cx.src.stairs["f_L2_001"] = _stair("f_L2_001", "L2", (5.0, 5.0), 17)             # the core goes on up from L1: L1's stair is the flight that leaves L0
    cx.src.levels["L2"] = {"id": "L2", "order": 2, "elevation": 6.2}
    got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
    assert "upper_stair" not in got and got["risers"] != 16
    assert _route(cx)[0] == VF.REJECTED


def test_pass2_m1_the_upper_flight_that_fits_its_own_storey_is_not_ours_whatever_the_level_above_draws():
    cx = _cx(upper=17)                                                              # L0 numbers 17, the basement 8 (3.10 m)
    cx.src.levels["L2"] = {"id": "L2", "order": 2, "elevation": 6.1}                # a level over L1; no stair read on it
    got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
    assert "upper_stair" not in got and _route(cx)[0] == VF.REJECTED                # 3.0 m over 17 = 0.176 m: it climbs L1 by itself
    cx2 = _cx(upper=16)
    cx2.src.levels["L2"] = {"id": "L2", "order": 2, "elevation": 6.52}              # 3.42 m over 16 = 0.214 m: it needs both storeys' treads
    assert VF.drawn_treads(cx2, cx2.src.resolve("f_L0_001"), 3.1)["risers"] == 16


def test_pass2_m1_the_own_storey_limit_is_a_named_value_the_code_reads(monkeypatch, tmp_path):
    d = yaml.safe_load(open(brief.DEFAULTS_PATH))
    assert d["reading_agent"]["tread_own_storey_max_m"] == BUILTIN["tread_own_storey_max_m"] == 0.20
    d["reading_agent"]["tread_own_storey_max_m"] = 0.10                              # nothing fits its own storey: the count is taken again
    p = tmp_path / "d.yaml"
    p.write_text(yaml.safe_dump(d))
    monkeypatch.setattr(brief, "DEFAULTS_PATH", p)
    cx = _cx(upper=17)
    cx.src.levels["L2"] = {"id": "L2", "order": 2, "elevation": 6.1}
    assert VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)["risers"] == 17
