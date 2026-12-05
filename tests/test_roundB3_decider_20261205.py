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
def test_the_round_b3_reading_rules_are_staged(monkeypatch):
    from wenart.ingest import rule_guards as RG
    monkeypatch.delenv("WENART_RULES_ON", raising=False)
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    for r in ("rb3_rc_passages", "rb3_rc_hosted", "rb3_facade_thickness", "rb3_glazed_keep", "rb3_thin_decider"):
        assert r in RG.STAGED and not RG.active(r), r
    # staged, the measured check is round B2's
    far = opening((2.0, 0.0), 0.8, "opening")
    assert RC.measures(got(BOX, [far]), got(BOX + [PART]), [BAND], None)["openings_lost"] == []


def test_review1_a_passage_beyond_the_partitions_is_kept(monkeypatch):
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    monkeypatch.setenv("WENART_RULES_ON", "rb3_rc_passages")              # staged (round B3: measured)
    far = opening((2.0, 0.0), 0.8, "opening")
    near = opening((5.3, 0.0), 0.8, "opening")            # inside the partitions' zone: read again in their gap
    m = RC.measures(got(BOX, [far, near]), got(BOX + [PART]), [BAND], None)
    assert [o[0] for o in m["openings_lost"]] == ["opening"] and m["openings_lost"][0][2] == [2.0, 0.0]
    assert RC.criteria([], [], [], None, None, got(BOX, [far]), got(BOX + [PART]), [BAND], None)["opening_lost"]
    monkeypatch.setenv("WENART_RULES_OFF", "rb3_rc_passages")
    assert RC.measures(got(BOX, [far, near]), got(BOX + [PART]), [BAND], None)["openings_lost"] == []


def test_review2_a_kept_window_keeps_its_host_wall(monkeypatch):
    monkeypatch.delenv("WENART_RULES_OFF", raising=False)
    monkeypatch.setenv("WENART_RULES_ON", "rb3_rc_hosted")                # staged (round B3: measured)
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
    monkeypatch.setenv("WENART_RULES_ON", "rb3_facade_thickness")      # staged (round B3: measured, off by default)
    walls, face = _facade_room()
    polys = [TP.wall_polygon(w) for w in walls]
    t, why = FC.facade_thickness(walls, polys, [face], TP.bridged_union(walls, []))
    assert t == pytest.approx(0.3) and "continue" in why
    new = FC.facade_wall_items(walls, [face], [], "plan.dxf", 1, units_to_m=1.0)
    top = [w for w in new if abs(w.start[1] - w.end[1]) < 0.01 and w.start[1] > 3.9]
    assert top and all(w.thickness == pytest.approx(0.3, abs=0.02) for w in top)
    assert all(w.evidence.get("thickness_touching_m") == pytest.approx(0.1) for w in top)
    monkeypatch.delenv("WENART_RULES_ON")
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


# ------------------------------------------------------------------------- F2: a glazed facade inside a closed face
def test_f2_frames_inside_a_closed_labelled_face_are_found(monkeypatch):
    from types import SimpleNamespace
    from wenart.ingest.generic import core
    from wenart.ingest.generic.model import Stroke
    walls = [wall((0, 0), (10, 0)), wall((10, 0), (10, 6)), wall((10, 6), (0, 6)), wall((0, 6), (0, 0))]
    label = SimpleNamespace(anchor=(2.0, 3.0), exterior=False, room_type="living")
    balcony = SimpleNamespace(anchor=(8.0, 3.0), exterior=False, room_type="balcony")
    # window frames across the box at x = 6 (the room's facade; the band outside closes the ring at x = 10)
    frames = [Stroke(id=f"w{k}", kind="line", pts=[(6.0 + 0.05 * k, 0.1), (6.0 + 0.05 * k, 5.9)], layer="WINDOW")
              for k in range(2)]
    assert core._glazed_inside(walls, [], [label, balcony], frames) == [(2.0, 3.0)]
    # frames in the wall's own line (its gaps) are no facade inside the face
    edge = [Stroke(id="e", kind="line", pts=[(1.0, 0.0), (4.0, 0.0)], layer="WINDOW")]
    assert core._glazed_inside(walls, [], [label], edge) == []
    # a door layer's lines are no glazed facade
    doors = [Stroke(id="d", kind="line", pts=[(6.0, 0.1), (6.0, 5.9)], layer="DOOR")]
    assert core._glazed_inside(walls, [], [label], doors) == []


# ------------------------------------------------------------------------- the decider
def _model(path, coef_free=-3.0, intercept=1.0):
    import json
    m = {"features": ["x_free_ends", "x_lab_sides"], "mean": [0, 0], "std": [1, 1], "coef": [coef_free, 1.0],
         "intercept": intercept}
    path.write_text(json.dumps(m))
    return path


def test_decider_is_staged(tmp_path, monkeypatch):
    import _w7_lookalikes as G
    from wenart.ingest import rule_guards as RG
    monkeypatch.delenv("WENART_RULES_ON", raising=False)
    assert "rb3_thin_decider" in RG.STAGED and not RG.active("rb3_thin_decider")
    spec = G.LOOK_ALIKES["low_parapet_12cm"]
    walls, recs = G.w7_read(G.make(tmp_path / "p", *spec, 0.0, False, "m", True))
    assert not walls and recs and not any(k.startswith("x_") for r in recs for k in r["features"])


def test_decider_features_are_recorded_and_the_rules_decide_without_a_model(tmp_path, monkeypatch):
    import _w7_lookalikes as G
    from wenart.ingest.generic import thin_rank as TR
    monkeypatch.setenv("WENART_RULES_ON", "rb3_thin_decider")
    monkeypatch.setenv(TR.MODEL_ENV, "none")
    spec = G.LOOK_ALIKES["low_parapet_12cm"]
    walls, recs = G.w7_read(G.make(tmp_path / "p", *spec, 0.0, False, "m", True))
    assert not walls and recs and all(any(k.startswith("x_") for k in r["features"]) for r in recs)
    assert all("rb3_p" not in r["features"] for r in recs)
    monkeypatch.setenv("WENART_RULES_OFF", "rb3_thin_decider")
    walls, recs = G.w7_read(G.make(tmp_path / "q", *spec, 0.0, False, "m", True))
    assert not walls and recs and not any(k.startswith("x_") for r in recs for k in r["features"])


def test_decider_decides_in_its_order_and_reports_the_reads(tmp_path, monkeypatch):
    import _w7_lookalikes as G
    from wenart.ingest.generic import thin_rank as TR
    monkeypatch.setenv("WENART_RULES_ON", "rb3_thin_decider")
    spec = G.LOOK_ALIKES["low_parapet_12cm"]
    monkeypatch.setenv(TR.MODEL_ENV, str(_model(tmp_path / "m.json")))
    ex, built = _extract(G.make(tmp_path / "p", *spec, 0.0, False, "m", True))
    assert not built                       # the model says wall, but the pre-judge's undecided band stays the rules'
    el, up, down, opts = G.PARTITIONS["drywall_two_bedrooms_door_0"]
    ex, built = _extract(G.make(tmp_path / "w", el, up, down, opts, 0.0, False, "m", True))
    assert built
    note = [n for n in ex.notes if "RB3-DECIDER" in n]
    assert note and "read as walls" in note[-1] and "level read(s) of" in note[-1]
    recs = [r for r in ex.report.get("decisions") or [] if r.get("kind") == "thin_wall"]
    assert recs and all(r["features"].get("rb3_p", 0) >= TR.RB3_THRESHOLD for r in recs)
    # a model that says notation refuses the band the rules would build
    monkeypatch.setenv(TR.MODEL_ENV, str(_model(tmp_path / "n.json", intercept=-5.0)))
    el, up, down, opts = G.PARTITIONS["drywall_two_bedrooms_door_0"]
    ex, built = _extract(G.make(tmp_path / "d", el, up, down, opts, 0.0, False, "m", True))
    assert not built
    assert any(r["rule"] == "rb3_decider_notation" for r in ex.report.get("decisions") or []
               if r.get("kind") == "thin_wall")


def test_decider_hard_rules_stay():
    from types import SimpleNamespace
    from wenart.ingest.generic import thin_rank as TR
    assert {"w7_along_material", "w7_inside_material", "w7_between_jambs", "w7_across_opening"} <= TR.HARD_REASONS
    assert not TR.OVERTURN_REASONS & TR.HARD_REASONS
    assert "w7_free_end" in TR.DECIDABLE_REASONS
    assert not TR.hard(SimpleNamespace(reason="w7_free_end", counter=None))
    assert TR.hard(SimpleNamespace(reason="w7_undecided", counter=None))       # the pre-judge's stay the rules'
    assert TR.hard(SimpleNamespace(reason="w7_no_labelled_rooms_apart", counter=None))
    assert not TR.hard(SimpleNamespace(reason=None, counter=None))
    for r in ("w7_void_edge", "g4_counter_evidence", "w7_across_opening", "w7_along_material"):
        assert TR.hard(SimpleNamespace(reason=r, counter=None)), r
    assert TR.hard(SimpleNamespace(reason="w7_free_end", counter="a stair drawn beside it"))


def test_read_budget_follows_the_level_size():
    from types import SimpleNamespace
    from wenart.ingest.generic import thin_rank as TR
    small = SimpleNamespace(strokes=[0] * 2000)
    large = SimpleNamespace(strokes=[0] * 50000)
    assert TR.read_budget(small, 4) == TR.RB3_READS_MAX
    assert TR.read_budget(large, 4) == 4
    assert 4 <= TR.read_budget(SimpleNamespace(strokes=[0] * 6000), 4) <= TR.RB3_READS_MAX


def test_probability_is_the_logistic_of_the_standardised_features():
    import math
    from wenart.ingest.generic import thin_rank as TR
    m = {"features": ["a", "b"], "mean": [1.0, 0.0], "std": [2.0, 1.0], "coef": [1.0, -0.5], "intercept": 0.25}
    z = 0.25 + 1.0 * (3.0 - 1.0) / 2.0 - 0.5 * 2.0
    assert TR.probability(m, {"a": 3.0, "b": 2.0}) == pytest.approx(1.0 / (1.0 + math.exp(-z)))
    assert TR.probability(m, {}) == pytest.approx(1.0 / (1.0 + math.exp(-(0.25 - 0.5))))


def test_the_shipped_model_is_reproduced_bit_for_bit_from_its_table():
    import json
    from wenart.reading_check import thin_train as TT
    model_p = TT.MODELS_DIR / "thin_wall.json"
    table_p = TT.MODELS_DIR / "thin_wall_table.json.gz"
    assert model_p.is_file() and table_p.is_file()
    stored = json.loads(model_p.read_text(encoding="utf-8"))
    table = TT.read_table(table_p)
    m = TT.fit(table)
    for k in ("features", "mean", "std", "coef", "intercept"):
        assert m[k] == stored[k], k
    assert TT.thresholds(table) == stored["thresholds"]
    # no project id and no coordinate among the features
    assert all(f.startswith("x_") for f in stored["features"])
    assert not any(w in f for f in stored["features"] for w in ("project", "swiss", "_x0", "_y0", "place", "center"))


def test_the_trainer_labels_and_folds():
    from wenart.reading_check import thin_train as TT
    f = TT.folds(["thin_pairs/b1", "thin_pairs/b2", "thin_pairs/b3", "lookalikes/b1", "lookalikes/b2"])
    assert f["thin_pairs/b1"] == f["lookalikes/b1"] == 0 and f["thin_pairs/b2"] == f["lookalikes/b2"] == 1
    assert TT._labelled({}, "new") == 1 and TT._labelled({}, "kept") == 1
    assert TT._labelled({}, "dup") == 0 and TT._labelled({}, "false") == 0
    assert TT._labelled({}, "no_line") is None
