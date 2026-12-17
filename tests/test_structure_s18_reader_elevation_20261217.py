"""Round S18 (17 Dec 2026), the reader round on real03: a stair note's rise corrects an inferred storey elevation (p004, p005). No pod, no model,
no network."""
from __future__ import annotations

import pytest
import yaml

from wenart import brief
from wenart.ingest import agent_reading as AGR
from wenart.reading_agent import verify as VF
from wenart.reading_agent import BUILTIN
from wenart.reading_agent.source import Source
from wenart.schema import contracts as C

NOTE = {"risers": 20, "riser_m": 0.16, "rise_m": 3.2, "text": "M2:20x16.00/27"}


def _stair(sid, lid, c=(5.0, 5.0), formula=None, drawn=20):
    d = {"flights": [{"start": [c[0], c[1] - 1.0], "end": [c[0], c[1] + 1.0], "width": 1.2, "lines": 9, "spacing": 0.25}],
         "direction": [0.0, 1.0], "direction_assumed": False, "steps_drawn": drawn}
    if formula:
        d["formula"] = formula
    return {"id": sid, "level_id": lid, "type": "stair", "footprint": {"center": list(c), "size": [2.6, 2.6], "rotation_deg": 0.0}, "stair": d}


def _levels(lo_drawn=False, hi_drawn=False):
    lo = {"id": "L-1", "order": -1, "elevation": -4.0, "ceiling_height": 3.8, "ceiling_height_source": "assumed_default",
          "elevation_source": "level_mark" if lo_drawn else "section"}
    hi = {"id": "L0", "order": 0, "elevation": 0.0, "elevation_source": "level_mark" if hi_drawn else "section"}
    for lv, drawn in ((lo, lo_drawn), (hi, hi_drawn)):
        if not drawn:
            lv["elevation_inference"] = {"inferred": True, "rule": "dwg_block_marks"}
    return [lo, hi]


def _cx(lo_drawn=False, hi_drawn=False):
    b = {"levels": _levels(lo_drawn, hi_drawn), "walls": [], "openings": [], "rooms": [], "level_marks": [], "documents": [],
         "furniture": [_stair("f_L-1_027", "L-1", formula=NOTE)]}
    return VF.Ctx(Source("p", b, {}), {}, [], VF.params())


def _route(cx):
    return VF.v_stair_route(cx, {"id": "s", "kind": "stair_route", "points_at": ["f_L-1_027"], "answer": {"from": "L-1", "to": "L0", "direction": "up"}})


def test_a_stair_note_corrects_the_inferred_basement_elevation_and_the_route_is_accepted():
    verdict, msg, checks, effect, changed = _route(_cx())
    assert verdict == VF.INFERRED, msg
    m = effect["elevation_from_note"]
    assert m["level"] == "L-1" and m["was"] == -4.0 and m["now"] == -3.2 and m["note_rise_m"] == pytest.approx(3.2)
    assert any(c["name"] == "stair_note_sets_the_inferred_elevation" and c["ok"] for c in checks)
    dec = {"id": "p004", "kind": "stair_route", "label": "inferred", "reason": "r", "message": "m", "effect": effect, "model": "m", "round": 1,
           "confidence": 0.8, "decided_by": "agent"}
    doc = {"project": "p", "round": 1, "model": "m", "decisions": [dec]}
    assert C.check_accepted(doc) == []
    bad = dict(effect, elevation_from_note={"level": "L-1", "text": "t"})                 # a moved level with no was / now / rise
    assert any("elevation_from_note" in x for x in C.check_accepted({**doc, "decisions": [dict(dec, effect=bad)]}))


def test_when_both_elevations_are_drawn_the_note_that_contradicts_them_still_refuses():
    verdict, msg, checks, effect, changed = _route(_cx(lo_drawn=True, hi_drawn=True))
    assert verdict == VF.REJECTED and "both elevations are drawn" in msg and "elevation_from_note" not in effect


def test_one_drawn_end_is_never_moved_the_inferred_one_is():
    _, _, _, effect, _ = _route(_cx(lo_drawn=True, hi_drawn=False))               # the ground floor's elevation is the inferred one
    assert effect["elevation_from_note"]["level"] == "L0" and effect["elevation_from_note"]["now"] == pytest.approx(-0.8)


def test_the_apply_sets_the_level_labelled_and_the_ceiling_follows():
    _, _, _, effect, _ = _route(_cx())
    b = {"levels": _levels(), "furniture": [_stair("f_L-1_027", "L-1", formula=NOTE)]}
    dec = {"id": "p004", "model": "m", "round": 1, "reason": "the stair note", "effect": effect, "label": "inferred"}
    out = AGR.note_elevation(b, dec, {"outcome": "applied", "message": "x", "changed": {}})
    lv = b["levels"][0]
    assert lv["elevation"] == -3.2 and lv["ceiling_height"] == pytest.approx(3.0)
    assert lv["adjusted_by_ai"]["changed"]["elevation"] == [-4.0, -3.2] and lv["elevation_inference"]["rule"] == "stair_note_rise"
    assert out["outcome"] == "applied"
    again = AGR.note_elevation(b, dec, {"outcome": "confirmed", "message": "x"})            # the second stair of the core: nothing more to move
    assert b["levels"][0]["elevation"] == -3.2 and again["outcome"] == "confirmed"


def test_the_switch_is_a_named_value_read_by_the_code(monkeypatch, tmp_path):
    yml = yaml.safe_load(open(brief.DEFAULTS_PATH))["reading_agent"]
    for k in ("note_sets_elevation", "elevation_inferred_sources"):
        assert yml[k] == BUILTIN[k]
    d = yaml.safe_load(open(brief.DEFAULTS_PATH))
    d["reading_agent"]["note_sets_elevation"] = False
    p = tmp_path / "d.yaml"
    p.write_text(yaml.safe_dump(d))
    monkeypatch.setattr(brief, "DEFAULTS_PATH", p)
    assert _route(_cx())[0] == VF.REJECTED
