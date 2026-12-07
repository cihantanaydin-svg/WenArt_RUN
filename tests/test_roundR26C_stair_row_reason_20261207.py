"""Round R26-C (7 Dec 2026): a stair row without a reason killed a pod build (KeyError 'reason' in the build's reader
of ``stair_access.fix_arrivals``). Every open or fixed row carries a reason; the reader never dies on a missing key."""
from __future__ import annotations

from test_audit_round5b_20261127 import _room, _rect, _slab_case

from wenart.blender import build as B
from wenart.blender import stair_access as SA

ROW_KEYS = {"stair", "level_id", "up_level_id", "status", "change", "found"}


def _blocked_building():
    """Two levels, one stair under a bedroom of the level above: its opening would stand wholly in that room."""
    b, _warns = _slab_case([_room("r_L1_bed", "L1", _rect(0, 0, 4, 6), "bedroom"),
                            _room("r_L1_hall", "L1", _rect(4, 0, 8, 6), "hall")])
    return b


def test_open_row_of_a_stair_that_does_not_stack_has_a_reason():
    rows = SA.fix_arrivals(_blocked_building())["stairs"]
    assert [(r["stair"], r["status"]) for r in rows] == [("f_L0_1", "open")]
    assert rows[0]["reason"] and "needs review" in rows[0]["reason"]
    assert "cannot be reached" in rows[0]["found"]


def test_every_row_has_the_documented_keys():
    out = SA.fix_arrivals(_blocked_building())
    assert out["open"] == 1 and out["fixed"] == 0
    for r in out["stairs"]:
        assert ROW_KEYS <= set(r)
        if r["status"] in ("open", "fixed"):
            assert r["reason"]
    # the stair that stacks gives an ok row with its found text
    b, _w = _slab_case([_room("r_L1_hall", "L1", _rect(0, 0, 8, 6), "hall")])
    ok = SA.fix_arrivals(b)["stairs"]
    assert ok and all(ROW_KEYS <= set(r) for r in ok)
    assert all(r["reason"] for r in ok if r["status"] in ("open", "fixed"))


def test_the_build_reader_warns_and_goes_on_for_a_row_without_a_reason():
    out = {"warnings": [], "assumed": [],
           "stair_access": {"stairs": [
               {"stair": "f_x", "status": "open", "found": "stair f_x: cut off"},
               {"stair": "f_y", "status": "fixed", "change": "the upper plan: moved", "found": "was cut off"},
               {"stair": "f_z", "status": "ok", "found": "fine"}]}}
    B._stair_access_rows(out)                       # no exception
    w = out["warnings"]
    assert any("f_x" in x and "no reason" in x for x in w)
    assert any("f_y" in x and "no reason" in x for x in w)
    assert "architect K4: stair f_x: cut off; stair f_x: cut off" in w    # the found text stands in
    out2 = {"warnings": [], "assumed": [], "stair_access": {"stairs": [{"stair": "f_w", "status": "open"}]}}
    B._stair_access_rows(out2)                      # neither reason nor found: no repeated text
    assert "architect K4: stair f_w; no reason recorded" in out2["warnings"]
    assert [a["object"] for a in out["assumed"]] == ["f_y"]
    assert out["assumed"][0]["reason"] == "was cut off"


def test_the_build_reader_keeps_the_reason_when_it_is_there():
    out = {"warnings": [], "assumed": [],
           "stair_access": {"stairs": [{"stair": "f_x", "status": "open", "found": "F", "reason": "R"}]}}
    B._stair_access_rows(out)
    assert out["warnings"] == ["architect K4: F; R"]
    B._stair_access_rows({"warnings": [], "assumed": []})       # no stair_access key at all


def test_the_build_reader_warns_for_a_row_with_no_status_or_an_unknown_one():
    out = {"warnings": [], "assumed": [],
           "stair_access": {"stairs": [{"stair": "f_a"}, {"stair": "f_b", "status": "weird"},
                                       {"stair": "f_c", "status": "ok"}, {"stair": "f_d", "status": "not judged"}]}}
    B._stair_access_rows(out)
    assert out["warnings"] == ["stair access: row of stair f_a has status None: not read",
                               "stair access: row of stair f_b has status 'weird': not read"]


def test_prepare_once_of_a_whole_building_reads_the_blocked_stair_row_and_goes_on():
    """The path that crashed the pod: ``prepare_once`` (pure, no Blender needed) of a whole building runs
    ``fix_arrivals`` and the build's reader of its rows; the stair that does not stack is a K4 warning with its reason."""
    out = B.prepare_once(_blocked_building())
    assert out["whole"] and out["stair_access"]["open"] == 1
    k4 = [w for w in out["warnings"] if w.startswith("architect K4: stair f_L0_1:")]
    assert len(k4) == 1 and "needs review" in k4[0]
