"""Round S18 (17 Dec 2026), the reader round on real03 (p014, p015): on the top storey the upper copy of a stair is its arrival. No pod, no model,
no network."""
from __future__ import annotations

import yaml

from wenart import brief
from wenart.reading_agent import verify as VF
from wenart.reading_agent import BUILTIN
from wenart.reading_agent.source import Source


def _stair(sid, lid, c=(5.0, 5.0), drawn=17):
    return {"id": sid, "level_id": lid, "type": "stair", "footprint": {"center": list(c), "size": [2.6, 2.6], "rotation_deg": 0.0},
            "stair": {"flights": [{"start": [c[0], c[1] - 1.0], "end": [c[0], c[1] + 1.0], "width": 1.2, "lines": 9, "spacing": 0.25}],
                      "direction": [0.0, 1.0], "direction_assumed": False, "steps_drawn": drawn}}


def _top_cx(levels=2, stair_above_levels=False):
    """Stairs of the core on every storey L0..L{levels-1} at one place; no rooms drawn above anywhere."""
    lv = [{"id": f"L{i}", "order": i, "elevation": 3.0 * i} for i in range(levels)]
    b = {"levels": lv, "walls": [], "openings": [], "rooms": [], "level_marks": [], "documents": [],
         "furniture": [_stair(f"f_L{i}_027", f"L{i}", drawn=17) for i in range(levels)]}
    return VF.Ctx(Source("p", b, {}), {}, [], VF.params())


def _top(cx, top, ref, fr):
    return VF.v_stair_route(cx, {"id": "s", "kind": "stair_route", "points_at": [ref], "answer": {"from": fr, "to": "none", "direction": "up", "top_of": top}})


def test_on_the_top_storey_the_upper_copy_of_a_stair_is_its_arrival():
    cx = _top_cx(2)
    verdict, msg, checks, effect, _ = _top(cx, "f_L0_027", "f_L1_027", "L1")
    assert verdict == VF.INFERRED, msg
    assert effect["top_of_measured"]["top_storey_arrival"] and "arrival flight" in msg
    assert all(c["ok"] for c in checks if c["name"] in ("lower_stair_is_one_storey_below", "same_place", "level_above_has_rooms_over_it"))


def test_a_middle_storey_without_rooms_above_is_still_refused():
    cx = _top_cx(3)
    verdict, msg, *_ = _top(cx, "f_L0_027", "f_L1_027", "L1")
    assert verdict == VF.REJECTED


def test_the_top_storey_stair_of_another_place_or_the_wrong_storey_is_still_refused():
    cx = _top_cx(3)
    verdict, msg, *_ = _top(cx, "f_L0_027", "f_L2_027", "L2")                      # the lower stair is not the storey just below
    assert verdict == VF.REJECTED and "storey under" in msg


def test_the_top_storey_switch_is_read_by_the_code(monkeypatch, tmp_path):
    assert yaml.safe_load(open(brief.DEFAULTS_PATH))["reading_agent"]["top_of_top_storey_arrival"] is BUILTIN["top_of_top_storey_arrival"] is True
    d = yaml.safe_load(open(brief.DEFAULTS_PATH))
    d["reading_agent"]["top_of_top_storey_arrival"] = False
    p = tmp_path / "d.yaml"
    p.write_text(yaml.safe_dump(d))
    monkeypatch.setattr(brief, "DEFAULTS_PATH", p)
    assert _top(_top_cx(2), "f_L0_027", "f_L1_027", "L1")[0] == VF.REJECTED
