"""Round S18 (17 Dec 2026), the reader round on real26: the riser count of ``stair_route`` is the tread count of all the plans that draw the stair.

A plan draws a stair only up to its cut. A basement stair numbered 1 to 8 before its cut, whose storey is 3.10 m, was refused with "0.388 m each; a
riser is 0.14-0.22 m" while the plan above draws the same stair whole with 16 numbered treads. Review pass 3: whether the plan above draws THIS stair
is decided by where its tread numbers sit (a restart over ours, or a continuation beyond our cut), never by the riser height. No pod, no model, no network.
"""
from __future__ import annotations

import pytest
import yaml

from wenart import brief
from wenart.reading_agent import verify as VF
from wenart.reading_agent import BUILTIN
from wenart.reading_agent.source import Source
from wenart.reading_agent.source import Thing

PITCH = 0.3


def _stair(sid, lid, c, drawn):
    return {"id": sid, "level_id": lid, "type": "stair", "footprint": {"center": list(c), "size": [2.6, 2.6], "rotation_deg": 0.0},
            "stair": {"flights": [{"start": [c[0], c[1] - 1.0], "end": [c[0], c[1] + 1.0], "width": 1.2, "lines": drawn, "spacing": 0.25}],
                      "direction": [0.0, 1.0], "direction_assumed": False, "steps_drawn": drawn}}


def _row(c, ks, y=0.0, down=False, x0=-1.0):
    """The number texts ``ks`` of one flight along x from ``c``: ``(text, (x, y))`` in building metres."""
    return [(str(k), (c[0] + x0 + PITCH * (k - 1) if not down else c[0] + 1.2 - PITCH * (k - 1), c[1] + y)) for k in ks]


def _cx(upper=16, upper_center=(5.0, 5.0), rise=3.1, upper_ks=None, upper_y=0.0, upper_down=False, own_ks=range(1, 9), extra=None):
    """Two storeys ``rise`` apart; the basement-like stair (8 numbers) on L0, the plan above's stair on L1 with its numbers ``upper_ks``."""
    furniture = [_stair("f_L0_001", "L0", (5.0, 5.0), 8)]
    if upper:
        furniture.append(_stair("f_L1_001", "L1", upper_center, upper))
    levels = [{"id": "L0", "order": 0, "elevation": 0.0}, {"id": "L1", "order": 1, "elevation": rise}]
    for e in extra or []:
        levels.append(e)
    building = {"levels": levels, "walls": [], "openings": [], "rooms": [], "level_marks": [], "documents": [], "furniture": furniture}
    src = Source("p", building, {})
    texts = {"f_L0_001": _row((5.0, 5.0), own_ks)}
    if upper:
        texts["f_L1_001"] = _row(upper_center, upper_ks if upper_ks is not None else range(1, upper + 1), upper_y, upper_down)
    boxes = {sid: (c[0] - 1.3, c[1] - 1.3, c[0] + 1.3, c[1] + 1.3) for sid, c in (("f_L0_001", (5.0, 5.0)), ("f_L1_001", upper_center))}
    real = src.resolve

    def resolve(ref):
        if ref in boxes:
            t = real(ref)
            t.file, t.mpu, t.box = f"{ref}.dxf", 1.0, boxes[ref]
            return t
        return real(ref)

    def texts_in(file, box, limit=200):
        sid = file[:-4]
        return [{"id": f"TEXT:{sid}{i}", "text": s, "at": list(at), "layer": "", "height": 0.1} for i, (s, at) in enumerate(texts.get(sid, []))]

    src.resolve, src.texts_in = resolve, texts_in
    src.to_building = lambda level, p: tuple(p)
    return VF.Ctx(src, {}, [], VF.params())


def _route(cx):
    return VF.v_stair_route(cx, {"id": "s", "kind": "stair_route", "points_at": ["f_L0_001"],
                                 "answer": {"from": "L0", "to": "L1", "direction": "up"}})


def test_a_restart_over_our_numbers_takes_the_count_of_the_plan_above_that_draws_the_stair_whole():
    cx = _cx()
    got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
    assert got["risers"] == 16 and got["kind"] == "numbers" and got["upper_stair"] == "f_L1_001" and got["own_count"] == 8
    assert "16" in got["source"] and "8" in got["source"]                         # the count used and why are named
    verdict, msg, checks, effect, changes = _route(cx)
    assert verdict != VF.REJECTED, msg
    rb = next(c for c in checks if c["name"] == "riser_height")
    assert rb["ok"] and rb["value"] == pytest.approx(3.1 / 16, abs=0.001)


def test_a_continuation_beyond_our_cut_takes_the_count_too():
    cx = _cx(upper_ks=range(9, 17))                                                # the plan above numbers 9 to 16 on from our 8
    got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
    assert got["risers"] == 16 and got["upper_stair"] == "f_L1_001"


def test_the_stacked_core_is_refused_even_when_the_count_fits_its_own_storey_at_a_normal_riser():
    # the plan above draws its OWN flight, numbered 1 to 17 elsewhere on the footprint (0.201 m a riser over its 3.42 m storey); no stair is read above it
    cx = _cx(upper=17, upper_y=0.9, upper_down=True, extra=[{"id": "L2", "order": 2, "elevation": 3.1 + 3.42}])
    got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
    assert "upper_stair" not in got and got["risers"] != 17
    assert _route(cx)[0] == VF.REJECTED
    cx16 = _cx(upper=16, upper_y=0.9, upper_down=True, extra=[{"id": "L2", "order": 2, "elevation": 3.1 + 3.42}])      # 0.214 m: the same refusal
    assert "upper_stair" not in VF.drawn_treads(cx16, cx16.src.resolve("f_L0_001"), 3.1)


def test_without_numbers_to_compare_or_a_stair_over_the_same_place_or_with_a_count_that_does_not_fit_the_veto_stands():
    for cx in (_cx(upper=0), _cx(upper_center=(20.0, 20.0)), _cx(upper=10), _cx(own_ks=[])):       # none above, elsewhere, 0.31 m each, no numbers read
        got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
        assert "upper_stair" not in got and got["risers"] != 16
        assert _route(cx)[0] == VF.REJECTED


def test_in_a_stacked_core_the_next_flight_up_is_another_stair_and_the_veto_stands():
    cx = _cx(extra=[{"id": "L2", "order": 2, "elevation": 6.2}])
    cx.src.stairs["f_L2_001"] = _stair("f_L2_001", "L2", (5.0, 5.0), 17)             # the core goes on up from L1: L1's stair is the flight that leaves L0
    got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
    assert "upper_stair" not in got and got["risers"] != 16
    assert _route(cx)[0] == VF.REJECTED


def test_the_share_is_a_named_value_read_by_the_code_and_pinned(monkeypatch, tmp_path):
    yml = yaml.safe_load(open(brief.DEFAULTS_PATH))["reading_agent"]
    assert yml["tread_upper_share"] == BUILTIN["tread_upper_share"] == 0.5
    assert "tread_own_storey_max_m" not in yml and "tread_own_storey_max_m" not in BUILTIN       # pass 3: the riser height decides nothing here
    p = tmp_path / "d.yaml"
    d = yaml.safe_load(open(brief.DEFAULTS_PATH))
    d["reading_agent"]["tread_upper_share"] = 1.01                                  # no footprint shares that much
    p.write_text(yaml.safe_dump(d))
    monkeypatch.setattr(brief, "DEFAULTS_PATH", p)
    cx = _cx()
    assert "upper_stair" not in VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)


def test_pass4_the_number_match_distance_is_its_own_named_value_pinned_and_read_by_the_code(monkeypatch, tmp_path):
    yml = yaml.safe_load(open(brief.DEFAULTS_PATH))["reading_agent"]
    assert yml["tread_number_match_m"] == BUILTIN["tread_number_match_m"] == 0.5
    cx = _cx()
    assert VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)["risers"] == 16          # the restart case: numbers on the same places
    cx = _cx(upper_y=0.3)                                                                # the plan above's numbers lie 0.3 m off ours
    assert VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)["risers"] == 16          # inside 0.5 m
    d = yaml.safe_load(open(brief.DEFAULTS_PATH))
    d["reading_agent"]["tread_number_match_m"] = 0.1
    p = tmp_path / "d.yaml"
    p.write_text(yaml.safe_dump(d))
    monkeypatch.setattr(brief, "DEFAULTS_PATH", p)
    cx = _cx(upper_y=0.3)
    got = VF.drawn_treads(cx, cx.src.resolve("f_L0_001"), 3.1)
    assert "upper_stair" not in got and _route(cx)[0] == VF.REJECTED                       # outside 0.1 m: not one stair any more
