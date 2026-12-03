"""The bench scorer, third review of the bench styles (3 Dec 2026): the run's reader started with the scorer's code and
stamped, a fuller identity computed once at import, the mixed-code warnings, unusable page transforms and the stacking
tie (report only)."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from wenart.datasets import bench as BE
from wenart.ingest import pipeline as PL

from test_bench_scorer_fix2_20261203 import _case  # noqa: E402


def test_the_run_starts_its_reader_with_this_code(tmp_path, monkeypatch):
    seen = {}

    def fake_run(args, **kw):
        seen["args"], seen["env"] = args, kw.get("env") or {}
        raise subprocess.CalledProcessError(1, args)
    (tmp_path / "b" / "p" / "truth").mkdir(parents=True)
    (tmp_path / "b" / "p" / "truth" / "reading_truth.json").write_text("{}")
    monkeypatch.setattr(BE.subprocess, "run", fake_run)
    BE.run(tmp_path / "b", tmp_path / "w")
    assert seen["args"][1:4] == ["-P", "-m", "wenart.datasets.bench"]
    code = str(Path(BE.__file__).resolve().parents[2])
    assert seen["env"]["PYTHONPATH"].split(os.pathsep)[0] == code and seen["env"]["PYTHONSAFEPATH"] == "1"
    res = json.loads((tmp_path / "w" / "p" / "bench_score.json").read_text())
    assert res["error"] and res["scorer_identity"]["sha256"] == BE.scorer_identity()["sha256"]   # a failure stamped


def test_read_stamps_the_reader_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(PL, "run_project", lambda *a, **k: None)
    BE.read_one(tmp_path / "p", tmp_path / "out")
    rid = json.loads((tmp_path / "out" / BE.READER_IDENTITY_FILE).read_text())
    assert rid["tree_sha256"] == BE.scorer_identity()["tree_sha256"] and rid["code_dir"]


def test_identity_is_fuller_and_fixed_at_import():
    idt = BE.scorer_identity()
    assert {"textfold.py", "ingest/room_names.py", "building.py"} <= set(idt["files"])
    assert set(idt["versions"]) >= {"ezdxf", "shapely", "python"} and len(idt["tree_sha256"]) == 16
    assert idt == BE._IDENTITY                           # computed once, at import, from the loaded sources


def test_an_untracked_copy_has_no_commit(tmp_path):
    repo = tmp_path / "repo"
    pkg = repo / "wenart"
    for f in BE.SCORER_FILES:
        (pkg / f).parent.mkdir(parents=True, exist_ok=True)
        (pkg / f).write_text(f"# {f}\n")
    (repo / "README").write_text("x\n")
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@e")
    for args in (["init", "-q"], ["add", "README"], ["commit", "-q", "-m", "r"]):
        subprocess.run(["git", "-C", str(repo)] + args, check=True, capture_output=True, env=env)
    idt = BE.code_identity(pkg)
    assert idt["commit"] is None and idt["files_differ_from_commit"] is True


def test_identity_warnings_count_scored_results_only():
    me = BE.scorer_identity()
    good = {"scorer_identity": me, "reader_identity": {"tree_sha256": me["tree_sha256"]}}
    failed = {"error": "TimeoutExpired", "scorer_identity": me}
    assert "WARNING" not in BE._identity_line({"a": good, "b": failed, "c": {"error": "old failure"}})
    other = {"scorer_identity": dict(me, sha256="0" * 16)}
    assert "scored by other code" in BE._identity_line({"a": good, "b": other})
    assert "unstamped" in BE._identity_line({"a": good, "b": {}})
    reader = {"scorer_identity": me, "reader_identity": {"tree_sha256": "f" * 16}}
    assert "read by other code" in BE._identity_line({"a": good, "b": reader})


@pytest.mark.parametrize("bad", [[0.01, 0, None, 0, 0.01, -1], [0.01, 0, 1, 0, -0.01, 1], "x"])
def test_an_unusable_transform_is_listed_not_a_missing_one(bad):
    truth, read, building = _case({"L0": (0.0, 0.0), "L1": (0.0, 0.0), "L2": (0.0, 0.0)})
    pages = building["documents"][0]["pages"]
    pages[1]["transform_to_building"] = bad
    del pages[2]["transform_to_building"]                # missing: no transform at all, never listed
    out, _moves = BE.align(truth, read, building)
    assert out["frames"]["transform_unusable"] == ["L1"]
    rec = BE.frames_record(truth, read, out["frames"])
    assert rec["transform_unusable"] == ["L1"] and rec["vote"] == 2
    agg = BE.aggregate({"p": {"total": 1.0, "room_types": {"matched": 0, "right": 0}, "frames": rec,
                              **{k: {"truth": 1, "read": 1, "matched": 1} for k in BE.KINDS}}})
    assert "1 whose page transform exists but cannot be used" in BE._frames_line(agg)


def test_on_a_tie_the_reference_is_the_move_nearest_zero():
    """Two levels at (1, 1) and two at the truth frame: the two off it are listed, not the two on it."""
    truth, read, building = _case({"L0": (1.0, 1.0), "L1": (1.0, 1.0), "L2": (0.0, 0.0), "L3": (0.0, 0.0)})
    out, moves = BE.align(truth, read, building)
    fr = out["frames"]
    assert fr["reference_level"] == "L2" and fr["levels_disagree"] == []
    assert sorted(k for k, f in fr["levels"].items() if f["stacked_off_m"] is not None) == ["L0", "L1"]


def test_two_levels_that_disagree_blame_neither():
    truth, read, building = _case({"L0": (1.0, 0.5), "L1": (0.0, 0.0)})
    out, moves = BE.align(truth, read, building)
    assert out["frames"]["levels_disagree"] == ["L0", "L1"] and out["frames"]["reference_level"] is None
    assert all("stacked_off_m" not in m for m in moves.values())
