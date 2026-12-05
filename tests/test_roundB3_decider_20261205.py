"""Round B3 (5 Dec 2026): the review of round B2's points, the outer-wall re-read faults (F1, F2) and the
thin-partition decider (``ingest.generic.thin_rank``, RB3-DECIDER).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from wenart.ingest.generic import room_check as RC
from wenart.ingest.generic import thin_decider as TD
from wenart.ingest.generic import thin_walls as TW
from wenart.ingest.model import OpeningItem, WallItem

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))


def wall(a, b, t=0.2, rule=None, method="vector"):
    ev = {"method": method}
    if rule:
        ev["rule"] = rule
    return WallItem(start=a, end=b, thickness=t, box=[0, 0, 0, 0], entity="e", evidence=ev)


def opening(c, w=0.9, kind="door", rot=0.0):
    return OpeningItem(kind=kind, width=w, center=c, rotation_deg=rot, box=[0, 0, 0, 0], entity="d", evidence={})


BOX = [wall((0, 0), (10, 0)), wall((10, 0), (10, 6)), wall((10, 6), (0, 6)), wall((0, 6), (0, 0))]
BAND = TW.Band(layer="A", u=(0.0, 1.0), n=(-1.0, 0.0), lo=0.1, hi=5.9, o0=-5.05, o1=-4.95, ids=["p1", "p2"])
PART = wall((5, 0.1), (5, 5.9), t=0.1, rule="w7_thin_partition")


def got(walls, ops=()):
    return {"bwalls": list(walls), "walls2": list(walls), "b_openings": list(ops)}


# ------------------------------------------------------------------------------------------ the review of B2's points
def test_review1_a_passage_beyond_the_partitions_is_kept(monkeypatch):
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    far = opening((2.0, 0.0), 0.8, "opening")
    near = opening((5.3, 0.0), 0.8, "opening")            # inside the partitions' zone: read again in their gap
    m = RC.measures(got(BOX, [far, near]), got(BOX + [PART]), [BAND], None)
    assert [o[0] for o in m["openings_lost"]] == ["opening"] and m["openings_lost"][0][2] == [2.0, 0.0]
    assert RC.criteria([], [], [], None, None, got(BOX, [far]), got(BOX + [PART]), [BAND], None)["opening_lost"]
    monkeypatch.setenv("WENART_RULES_OFF", "rb3_rc_passages")
    assert RC.measures(got(BOX, [far, near]), got(BOX + [PART]), [BAND], None)["openings_lost"] == []


def test_review2_a_kept_window_keeps_its_host_wall(monkeypatch):
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    host = wall((0, 3), (3, 3), t=0.2, rule="w4_jamb_stubs", method="inferred")
    win = opening((1.5, 3.0), 1.2, "window")
    assert RC.hosted(win, BOX + [host]) and not RC.hosted(win, BOX + [PART])
    m = RC.measures(got(BOX + [host], [win]), got(BOX + [PART], [win]), [BAND], None)
    assert m["openings_lost"] == [] and [o[0] for o in m["openings_unhosted"]] == ["window"]
    # a kept window that stood in no wall before is not refused for it
    m = RC.measures(got(BOX, [win]), got(BOX + [PART], [win]), [BAND], None)
    assert m["openings_unhosted"] == []
    monkeypatch.setenv("WENART_RULES_OFF", "rb3_rc_hosted")
    assert RC.measures(got(BOX + [host], [win]), got(BOX + [PART], [win]), [BAND], None)["openings_unhosted"] == []


def test_review3_the_g4_allowances_follow_the_g4_switches(monkeypatch):
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    on = RC.measures(got(BOX), got(BOX + [PART]), [BAND], None)["allow_m2"]
    assert on == pytest.approx(TW.W7_BEYOND_M2 + TW.G4_BEYOND_M2_PER_M * BAND.length, abs=1e-4)
    monkeypatch.setenv("WENART_RULES_OFF", "g4_thin_drafted,g4_thin_door,g4_thin_edge")
    assert RC.measures(got(BOX), got(BOX + [PART]), [BAND], None)["allow_m2"] == pytest.approx(TW.W7_BEYOND_M2)
    # a door beside the partitions moved 0.6 of its width: kept with G4 on, lost with G4 off
    d0, d1 = opening((5.6, 3.0), 1.0, "door", 90.0), opening((5.6, 3.6), 1.0, "door", 90.0)
    assert RC.measures(got(BOX, [d0]), got(BOX + [PART], [d1]), [BAND], None)["openings_lost"]
    monkeypatch.delenv("WENART_RULES_OFF")
    assert RC.measures(got(BOX, [d0]), got(BOX + [PART], [d1]), [BAND], None)["openings_lost"] == []


def test_review4_a_kept_true_band_is_a_wall_for_the_oracle():
    from wenart.reading_check import thin_labels as TL
    t = [{"start": [0.0, 0.0], "end": [0.0, 4.0], "thickness": 0.1}]
    kept = {"rule_answer": "wall"}
    refused = {"rule_answer": "notation"}
    assert TL.record_category(kept, (0, 0.2), (0, 3.8), t, {0}) == "kept"
    assert TL.record_category(refused, (0, 0.2), (0, 3.8), t, {0}) == "dup"
    assert TL.record_category(refused, (0, 0.2), (0, 3.8), t, set()) == "new"
    assert TL.record_category(kept, (3, 0.2), (3, 3.8), t, {0}) == "false"
    assert "kept" in TL.TRUE_CATS and "dup" not in TL.TRUE_CATS


def _two_bedrooms(tmp_path):
    import _w7_lookalikes as G
    el, up, down, opts = G.PARTITIONS["drywall_two_bedrooms_door_0"]
    return G, G.make(tmp_path / "two", el, up, down, opts, 0.0, False, "m", True)


def _extract(dxf):
    from wenart.ingest import dxf_generic as DG
    from wenart.ingest.generic import core
    ex = core.extract(DG.read_page(dxf, "plan.dxf"), "L0", "plan.dxf", no_ai=True)
    built = [w for w in ex.walls if (w.evidence or {}).get("rule") == "w7_thin_partition"]
    return ex, built


@pytest.mark.parametrize("off", [False, True])
def test_review5_core_uses_the_measured_verdict_and_the_switch_restores_the_old(tmp_path, monkeypatch, off):
    G, dxf = _two_bedrooms(tmp_path)
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    assert _extract(dxf)[1]                                # the partition is read with both checks as they are
    # the old check refuses, the measured one keeps: the measured verdict wins unless RB2-CHECK is off
    monkeypatch.setattr(TW, "breaks", lambda *a, **k: "made up: the old check refuses")
    monkeypatch.setattr(RC, "breaks", lambda *a, **k: None)
    if off:
        monkeypatch.setenv("WENART_RULES_OFF", "rb2_room_check")
    ex, built = _extract(dxf)
    notes = [n for n in ex.notes if "RB2-CHECK" in n]
    if off:
        assert not built and not notes
    else:
        assert built and notes and "kept by the measured room check" in notes[0]
    # and the other way round: the measured check refuses, the old one keeps
    monkeypatch.setattr(TW, "breaks", lambda *a, **k: None)
    monkeypatch.setattr(RC, "breaks", lambda *a, **k: "made up: the measured check refuses")
    assert bool(_extract(dxf)[1]) == off


@pytest.mark.parametrize("value,expect", [("", None), ("0", None), ("1", None), ("true", None), ("off", None),
                                          ("on", None), ("trace", None), ("trace.jsonl", "trace.jsonl"),
                                          ("/tmp/x/trace.txt", "/tmp/x/trace.txt")])
def test_review6_the_trace_takes_only_a_file_path(monkeypatch, value, expect):
    monkeypatch.setenv(TD.TRACE_ENV, value)
    assert TD.trace_path() == expect


@pytest.mark.parametrize("value,expect", [("", 4), ("0", 4), ("off", 4), ("OFF", 4), ("none", None), ("8", 8),
                                          ("x", 4)])
def test_review7_the_read_cap_switch(monkeypatch, value, expect):
    monkeypatch.setenv(TD.CAP_ENV, value)
    assert TD.read_cap(4) == expect


# ------------------------------------------------------------------------- F1: the facade wall's thickness
def _facade_room():
    """A room between 0.1 m partitions (left, right, bottom) whose top is a glazed facade (no wall), continued on its
    line by 0.3 m outer walls on both sides (their inner face on the facade line, y = 4.0)."""
    from shapely.geometry import Polygon
    walls = [wall((0, 0), (0, 4.15), 0.1), wall((5, 0), (5, 4.15), 0.1), wall((0, 0), (5, 0), 0.1),
             wall((-4, 4.15), (0, 4.15), 0.3), wall((5, 4.15), (9, 4.15), 0.3)]
    face = Polygon([(0.05, 0.05), (4.95, 0.05), (4.95, 4.0), (0.05, 4.0)])
    return walls, face


def test_f1_the_facade_takes_the_walls_that_continue_it(monkeypatch):
    from wenart.ingest.generic import facade as FC
    from wenart.ingest.generic import topology as TP
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    walls, face = _facade_room()
    polys = [TP.wall_polygon(w) for w in walls]
    t, why = FC.facade_thickness(walls, polys, [face], TP.bridged_union(walls, []))
    assert t == pytest.approx(0.3) and "continue" in why
    new = FC.facade_wall_items(walls, [face], [], "plan.dxf", 1, units_to_m=1.0)
    top = [w for w in new if abs(w.start[1] - w.end[1]) < 0.01 and w.start[1] > 3.9]
    assert top and all(w.thickness == pytest.approx(0.3, abs=0.02) for w in top)
    assert all(w.evidence.get("thickness_touching_m") == pytest.approx(0.1) for w in top)
    monkeypatch.setenv("WENART_RULES_OFF", "rb3_facade_thickness")
    new = FC.facade_wall_items(walls, [face], [], "plan.dxf", 1, units_to_m=1.0)
    top = [w for w in new if abs(w.start[1] - w.end[1]) < 0.01 and w.start[1] > 3.9]
    assert top and all(w.thickness == pytest.approx(0.1, abs=0.02) for w in top)


def test_f1_no_continuing_wall_takes_the_outer_walls():
    from shapely.geometry import Polygon
    from wenart.ingest.generic import facade as FC
    from wenart.ingest.generic import topology as TP
    # a 0.25 m outer shell open at the top (x 1..10); a 0.1 m partition meets the open side end-on at x = 5; no drawn
    # wall continues the room's open side within reach (the top-left stub ends 3.9 m away)
    walls = [wall((0, 0), (10, 0), 0.25), wall((0, 0), (0, 6), 0.25), wall((10, 0), (10, 6), 0.25),
             wall((0, 6), (1, 6), 0.25), wall((5, 0), (5, 6), 0.1)]
    face = Polygon([(5.05, 0.125), (9.875, 0.125), (9.875, 5.875), (5.05, 5.875)])
    polys = [TP.wall_polygon(w) for w in walls]
    t, why = FC.facade_thickness(walls, polys, [face], TP.bridged_union(walls, []))
    assert t == pytest.approx(0.25) and "outer" in why
