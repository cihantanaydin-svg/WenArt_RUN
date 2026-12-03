"""The bench scorer, second review of the bench styles (3 Dec 2026): the exact move's input checks and crash safety
(S3), the stacking reference (S4), edge-path hatches (S5), the report-only frames record (S1, S2, S7) and the scorer's
code identity in every score (the cwd trap)."""
from __future__ import annotations

import copy
import json
import math

import ezdxf
import pytest

from wenart.datasets import bench as BE
from wenart.datasets import bench_styles as BS


def _level(w: float = 18.0, h: float = 11.0) -> dict:
    segs = [((0, 0), (w, 0), 0.3), ((w, 0), (w, h), 0.3), ((w, h), (0, h), 0.3), ((0, h), (0, 0), 0.3),
            ((5, 0), (5, h), 0.12), ((11, 0), (11, h), 0.12), ((11, 5), (w, 5), 0.12), ((0, 6), (5, 6), 0.1)]
    walls = [{"start": list(a), "end": list(b), "thickness": t} for a, b, t in segs]
    doors = [{"center": list(p), "width": 0.9} for p in ((5, 2), (11, 8), (14, 5), (2.5, 6))]
    windows = [{"center": list(p), "width": 1.4} for p in ((2.5, 0), (8, 0), (15, 0), (8, h), (w, 2.5), (0, 3))]
    return {"walls": walls, "doors": doors, "windows": windows, "rooms": []}


def _case(offsets: dict, element_offsets: dict | None = None, elevations: dict | None = None):
    """Levels on one sheet; each reading level's page transform puts the reader's origin ``offsets[lid]`` off the
    truth's (a misplaced level), and its elements are read where that transform says, plus ``element_offsets[lid]``
    (elements the reader moved without its transform: an inconsistent transform)."""
    lids = sorted(offsets)
    truth = {"levels": [{"id": k, "elevation": 3.0 * i} for i, k in enumerate(lids)],
             "per_level": {k: _level() for k in lids},
             "drawing": {"units_per_metre": 100.0,
                         "plans": [{"origin_m": [10.0 + 40.0 * i, 12.0], "levels": [k]} for i, k in enumerate(lids)]}}
    pages, per = [], {}
    for i, k in enumerate(lids):
        ox, oy = 10.0 + 40.0 * i, 12.0
        dx, dy = offsets[k]
        pages.append({"level_id": k, "transform_to_building": [0.01, 0.0, -(ox + dx), 0.0, 0.01, -(oy + dy)]})
        ex, ey = (element_offsets or {}).get(k, (0.0, 0.0))
        per[k] = BE._shift_level(copy.deepcopy(truth["per_level"][k]), dx - ex, dy - ey, 0.0)
    read = {"levels": [{"id": k, "elevation": (elevations or {}).get(k, 3.0 * i)} for i, k in enumerate(lids)],
            "per_level": per}
    return truth, read, {"documents": [{"pages": pages}]}


@pytest.mark.parametrize("bad", [[0.01, 0, None, 0, 0.01, -1], [0.01, 0, float("nan"), 0, 0.01, -1],
                                 [0.01, 0, float("inf"), 0, 0.01, -1], [0.01, 0, 1, 0, -0.01, 1], [0, 0, 1, 0, 0, 1],
                                 [0.01, 0, 1], "garbage", [0.01, 0, "x", 0, 0.01, 1]])
def test_exact_move_needs_six_finite_entries_and_positive_det_s3(bad):
    truth, read, building = _case({"L0": (0.2, 0.1)})
    building["documents"][0]["pages"][0]["transform_to_building"] = bad
    assert BE.exact_moves(truth, building) == {}
    out, moves = BE.align(truth, read, building)         # never a crash: the level is voted instead
    assert out["frames"]["levels"]["L0"]["method"] == "vote"


def test_a_scorer_error_is_recorded_not_raised_s3(tmp_path):
    (tmp_path / "p" / "truth").mkdir(parents=True)
    (tmp_path / "p" / "truth" / "reading_truth.json").write_text(json.dumps({"levels": [], "per_level": {}}))
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "building.json").write_text("{not json")
    res = BE.score_safe(tmp_path / "p", tmp_path / "r")
    assert res["scorer_error"] and res["error"].startswith("scorer error:")
    assert res["scorer_identity"]["sha256"] == BE.scorer_identity()["sha256"]


def test_an_inconsistent_transform_is_flagged_never_followed_s3():
    """The reader moved L1's elements 3 m without its transform: the exact move stays (the reader's own frame) and the
    level is flagged, the vote matching clearly more."""
    truth, read, building = _case({"L0": (0.0, 0.0), "L1": (0.0, 0.0)}, element_offsets={"L1": (3.0, 2.0)})
    out, moves = BE.align(truth, read, building)
    f1 = out["frames"]["levels"]["L1"]
    assert f1["method"] == "exact" and f1["exact_inconsistent"]["vote_matches"] > f1["exact_inconsistent"][
        "exact_matches"]
    assert moves["L1"]["exact_inconsistent"] and not out["frames"]["levels"]["L0"]["exact_inconsistent"]
    assert BE._matches(truth["per_level"]["L1"], out["per_level"]["L1"]) == f1["exact_inconsistent"]["exact_matches"]


def test_the_stacking_reference_is_the_move_most_levels_share_s4():
    """L0 is the misplaced level (3, 2 m), L1 and L2 agree: only L0 is listed (was: L1 and L2, against the first)."""
    truth, read, building = _case({"L0": (3.0, 2.0), "L1": (0.1, -0.2), "L2": (0.1, -0.2)})
    out, moves = BE.align(truth, read, building)
    fr = out["frames"]
    assert fr["reference_level"] in ("L1", "L2")
    assert [k for k, f in fr["levels"].items() if f["stacked_off_m"] is not None] == ["L0"]
    assert abs(moves["L0"]["stacked_off_m"] - math.hypot(2.9, 2.2)) < 1e-3
    assert "stacked_off_m" not in moves.get("L1", {}) and "stacked_off_m" not in moves.get("L2", {})


def test_no_frame_offset_for_a_level_that_did_not_move_s4():
    """L0's own move is about 0 but L1 and L2 share another: L0 is listed as stacked off, never as moved."""
    truth, read, building = _case({"L0": (0.0, 0.0), "L1": (1.0, 0.5), "L2": (1.0, 0.5)})
    out, moves = BE.align(truth, read, building)
    assert moves["L0"]["moved"] is False and moves["L0"]["stacked_off_m"] > 1.0
    assert moves["L1"]["moved"] is True and "stacked_off_m" not in moves["L1"]


def test_frames_record_counts_methods_stacking_and_elevations_s1_s2_s7():
    truth, read, building = _case({"L0": (0.0, 0.0), "L1": (0.0, 0.0), "L2": (0.8, 0.0)},
                                  elevations={"L1": 9.0})
    out, _moves = BE.align(truth, read, building)
    rec = BE.frames_record(truth, read, out["frames"])
    assert (rec["levels"], rec["exact"], rec["vote"]) == (3, 3, 0)
    assert rec["stacked_off"] == ["L2"] and rec["turned"] == []
    assert rec["elevation_checked"] == 3 and [e["level"] for e in rec["elevation_off"]] == ["L1"]
    agg = BE.aggregate({"p": {"total": 90.0, "room_types": {"matched": 0, "right": 0}, "frames": rec,
                              **{k: {"truth": 1, "read": 1, "matched": 1} for k in BE.KINDS}}})
    assert agg["frames"]["stacked_off"] == 1 and agg["frames"]["elevation_off"] == 1
    line = BE._frames_line(agg)
    assert "3 laid by the exact move" in line and "1 stacked off" in line and "1 of 3 levels read at an elevation" in line
    assert agg["mean_total"] == 90.0                    # report only: the total is untouched


def _holed_hatch_doc(edge_hole: bool):
    doc = ezdxf.new("R2010")
    h = doc.modelspace().add_hatch()
    h.paths.add_polyline_path([(0, 0), (10, 0), (10, 10), (0, 10)], is_closed=True)
    if edge_hole:
        e = h.paths.add_edge_path()
        for a, b in (((2, 2), (8, 2)), ((8, 2), (8, 8)), ((8, 8), (2, 8)), ((2, 8), (2, 2))):
            e.add_line(a, b)
    else:
        h.paths.add_polyline_path([(2, 2), (8, 2), (8, 8), (2, 8)], is_closed=True)
    return h


@pytest.mark.parametrize("edge_hole", [False, True])
def test_a_hole_given_as_an_edge_path_is_a_hole_s5(edge_hole):
    h = _holed_hatch_doc(edge_hole)
    assert BE.hatch_area(h, 1.0).area == pytest.approx(64.0)
    assert BS._hatch_geom(h, 1.0).area == pytest.approx(64.0)


def test_every_score_carries_the_scorer_identity():
    idt = BE.scorer_identity()
    assert set(idt["files"]) == set(BE.SCORER_FILES) and len(idt["sha256"]) == 16
    assert (BE.Path(idt["code_dir"]) / "wenart" / "datasets" / "bench.py").resolve() == BE.Path(BE.__file__).resolve()
    mixed = {"a": {"scorer_identity": idt}, "b": {"scorer_identity": {"sha256": "0" * 16}}, "c": {}}
    line = BE._identity_line(mixed)
    assert idt["sha256"] in line and "unstamped" in line and "WARNING" in line
    assert "WARNING" not in BE._identity_line({"a": {"scorer_identity": idt}})
