"""Round R3 (9 Dec 2026; phase 2 of docs/roadmap_structure.md): the reader on a fresh reading.

Items: 1 the packet runs on a fresh reading by default; 2 finding ids the reader can point at; 3 fit rules for the finding kinds the readers
met; 4 the arrival and same-place checks after the pins; 5 rooms and openings the reader sees (MTEXT, labels, room_add from an image box,
the merge of two openings); 6 line_role on an image box and the hull_wall completion that names a line. The test case is the synthetic
project of the earlier rounds (``synthetic-43-storey-twice``), read by the pipeline's own stages; no pod, no model, no network.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from wenart import reading_agent as RA
from wenart.ingest import pipeline as P
from wenart.reading_agent import fresh as FR
from wenart.reading_agent import packet as PK
from wenart.reading_agent import source as SR

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "synthetic-43-storey-twice"
PROJECTS = ROOT / "projects"
pytestmark = pytest.mark.skipif(not (PROJECTS / PROJECT).exists(), reason=f"projects/{PROJECT} not present")


@pytest.fixture(scope="module")
def reading(tmp_path_factory):
    """The fresh reading of the synthetic project (the pipeline's own stages, no AI answers)."""
    out = tmp_path_factory.mktemp("r3reading") / PROJECT
    out.mkdir(parents=True)
    P.run_project(PROJECTS / PROJECT, out, no_ai=True)
    return out


def quiet(*_a, **_k) -> None:
    return None


# ----------------------------------------------------------------------------------------------- item 1: a fresh reading
def test_item1_same_commit_is_a_prefix_match_and_unknown_never_matches():
    assert FR.same_commit("acd95e6d", "acd95e6") and FR.same_commit("acd95e6", "acd95e6d")
    assert not FR.same_commit("acd95e6d", "88937128")
    assert not FR.same_commit(None, "acd95e6d") and not FR.same_commit("unknown", "unknown") and not FR.same_commit("", "")


def test_item1_a_work_folder_is_reused_only_at_the_same_commit(reading, tmp_path):
    work = tmp_path / "w"
    shutil.copytree(reading, FR.outputs_of(work, PROJECT))
    sheets = FR.outputs_of(work, PROJECT) / "sheets.json"
    doc = json.loads(sheets.read_text(encoding="utf-8"))
    doc["code_commit"] = "aaaaaaaa"
    sheets.write_text(json.dumps(doc), encoding="utf-8")
    assert FR.reusable(FR.outputs_of(work, PROJECT), "aaaaaaaa") and not FR.reusable(FR.outputs_of(work, PROJECT), "bbbbbbbb")
    assert not FR.reusable(tmp_path / "nothing", "aaaaaaaa"), "no reading in the folder"
    calls: list = []

    def ingest(project, w):
        calls.append(project)
        return reading
    doc["code_commit"] = FR.head() or "unknown"
    sheets.write_text(json.dumps(doc), encoding="utf-8")
    if FR.head():
        folder, how = FR.fresh_reading(PROJECT, work, PROJECTS, log=quiet, ingest=ingest)
        assert how == "reused" and not calls and folder == FR.outputs_of(work, PROJECT)
    doc["code_commit"] = "ffffffff"
    sheets.write_text(json.dumps(doc), encoding="utf-8")
    folder, how = FR.fresh_reading(PROJECT, work, PROJECTS, log=quiet, ingest=ingest)
    assert how == "run" and calls == [PROJECT], "another commit: the ingest runs"


def test_item1_the_packet_runs_on_a_fresh_reading_by_default_and_names_it(reading, tmp_path):
    out = tmp_path / PROJECT
    m = PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w",
                ingest=lambda project, w: reading)
    assert m["source"] == "fresh" and m["reading_kind"] == "fresh" and "the project's own ingest" in m["reading_how"]
    assert any((out / "reading" / "reading_check").glob("decisions_*.json")), "the decisions files of a fresh reading"
    draft = json.loads((out / "draft.json").read_text(encoding="utf-8"))
    assert draft["source"] == "fresh" and any(per["line_sets"].get("count") for per in draft["per_level"].values()), "line sets"
    assert "(fresh: " in (out / "packet.md").read_text(encoding="utf-8") and "STORED reading" not in (out / "packet.md").read_text(encoding="utf-8")


def test_item1_a_named_reading_is_used_and_the_stored_one_only_with_stored(reading, tmp_path):
    called: list = []
    out = tmp_path / "named"
    out.mkdir()
    rdir, kind, how = PK.materialise_reading(PROJECT, out, reading, ingest=lambda *a: called.append(a))
    assert kind == "fresh" and "--reading" in how and not called
    out2 = tmp_path / "stored"
    out2.mkdir()
    rdir, kind, how = PK.materialise_reading("synthetic-01", out2, None, stored=True, ingest=lambda *a: called.append(a))
    assert kind == "stored" and "results/readings" in how and not called
    assert (rdir / "building.json").is_file() and not list((rdir / "reading_check").glob("decisions_*.json")) if (rdir / "reading_check").is_dir() else True


def test_item1_a_stored_packet_says_so_and_a_later_round_keeps_the_reading(reading, tmp_path):
    out = tmp_path / PROJECT
    calls: list = []
    PK.make(PROJECT, out, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet, work=tmp_path / "w",
            ingest=lambda project, w: reading)
    (out / "round1").mkdir()
    (out / "round1" / "feedback.md").write_text("# feedback\n", encoding="utf-8")
    m = PK.make(PROJECT, out, round_n=2, projects_dir=PROJECTS, loop_dir=tmp_path / "no_loop", log=quiet,
                ingest=lambda *a: calls.append(a) or reading)
    assert not calls and m["source"] == "fresh" and "kept" in m["reading_how"], "round 2 reads the same reading again"
    stored = tmp_path / "stored"
    stored.mkdir()
    shutil.copytree(out / "reading", stored / "reading")
    for f in (stored / "reading" / "reading_check").glob("decisions_*.json"):
        f.unlink()
    rdir, kind, how = PK.materialise_reading(PROJECT, stored, None, round_n=2)
    assert kind == "stored"


def test_item1_the_cli_has_stored_and_work_and_refuses_both_readings():
    from wenart.reading_agent import __main__ as M

    assert M.main(["packet", "--project", PROJECT, "--out", "/nonexistent/x", "--stored", "--reading", "/tmp/x"]) == 2
