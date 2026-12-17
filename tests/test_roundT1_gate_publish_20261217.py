"""Tooling round T1 (17 Dec 2026, UL877): the gate's summary never overwrites a round's record; ``publish`` names a summary in the record's place;
``--results-dir`` may name ``results/`` (resolved to ``results/reading_agent``, logged) and a refusal names the path it looked at; the gate prints
a timestamped line per phase. The test case is the synthetic project of the R1 tests; no pod, no model, no network."""
from __future__ import annotations

import json

import pytest

from test_roundR1_apply_20261209 import (PROJECT, _prop, _round, _work, applied, packet, reading)  # noqa: F401  (fixtures)
from wenart.reading_agent import apply as AP
from wenart.reading_agent import gate as GT
from wenart.reading_agent import standing as ST
from wenart.reading_agent.__main__ import main


def _holding_round(packet, tmp_path):
    w, folder = _work(tmp_path, packet)
    vdir = _round(packet, [_prop("c1", "region_class", ["r2"], {"class": "floor_plan"})], tmp_path, n=2)
    (folder / "round2").symlink_to(vdir.resolve())
    return w, folder, vdir


def test_gate_out_equal_to_the_round_folder_keeps_the_record_and_publish_works(packet, tmp_path, capsys):
    w, folder, vdir = _holding_round(packet, tmp_path)
    rdir = folder / "round2"
    results = tmp_path / "results" / "reading_agent"
    doc = GT.gate(w, round_n=2, out=rdir)
    rec = json.loads((rdir / "gate.json").read_text(encoding="utf-8"))
    assert rec["project"] == PROJECT and rec["holds"] is True and rec["accepted_sha256"] and "projects" not in rec     # the record, not the summary
    summ = json.loads((rdir / GT.SUMMARY_NAME).read_text(encoding="utf-8"))
    assert summ["holds"] == [PROJECT] and summ["projects"]
    err = capsys.readouterr().err
    assert "its gate.json stays" in err and "gate: " in err
    for phase in ("apply.json read", "unpinned baseline", "published-state comparison", "fresh-process", "holds"):
        assert phase in err, phase                                                                                      # a timestamped line per phase
    assert AP.publish(w, PROJECT, 2, results_dir=results)["published"] == (results / PROJECT / "accepted.json").as_posix()
    assert doc["holds"] == [PROJECT]


def test_gate_out_never_overwrites_any_existing_record_of_another_round_or_project(packet, tmp_path):
    w, folder, _ = _holding_round(packet, tmp_path)
    GT.gate(w, round_n=2)
    other = tmp_path / "W" / "other" / "round6"                     # another project's / another round's record, not gated in this run
    other.mkdir(parents=True)
    rec = {"project": "other", "round": 6, "holds": True, "accepted_sha256": "abc"}
    (other / "gate.json").write_text(json.dumps(rec), encoding="utf-8")
    GT.gate(w, round_n=2, out=other)
    assert json.loads((other / "gate.json").read_text(encoding="utf-8")) == rec
    assert json.loads((other / GT.SUMMARY_NAME).read_text(encoding="utf-8"))["holds"] == [PROJECT]
    sumdir = tmp_path / "S"                                         # an older summary is replaced
    sumdir.mkdir()
    (sumdir / "gate.json").write_text(json.dumps({"projects": [], "holds": []}), encoding="utf-8")
    GT.gate(w, round_n=2, out=sumdir)
    assert json.loads((sumdir / "gate.json").read_text(encoding="utf-8"))["holds"] == [PROJECT]


def test_gate_out_in_a_folder_of_its_own_writes_both_names(packet, tmp_path):
    w, folder, _ = _holding_round(packet, tmp_path)
    out = tmp_path / "summary"
    GT.gate(w, round_n=2, out=out)
    assert (out / "gate.json").is_file() and (out / GT.SUMMARY_NAME).is_file() and (out / "gate.md").is_file()
    assert json.loads((folder / "round2" / "gate.json").read_text(encoding="utf-8"))["holds"] is True


def test_publish_says_a_summary_in_the_records_place_is_a_summary(packet, tmp_path):
    w, folder, _ = _holding_round(packet, tmp_path)
    GT.gate(w, round_n=2)
    rec = folder / "round2" / "gate.json"
    summary = {"version": 1, "work": w.as_posix(), "projects": [json.loads(rec.read_text(encoding="utf-8"))], "falls": [], "holds": [PROJECT], "not_measured": []}
    rec.write_text(json.dumps(summary), encoding="utf-8")                           # what the old `--out` collision left behind
    with pytest.raises(ValueError, match="summary document") as exc:
        AP.publish(w, PROJECT, 2, results_dir=tmp_path / "results" / "reading_agent")
    assert "FALLS" not in str(exc.value)


def test_results_dir_naming_results_is_resolved_and_a_refusal_names_the_path(packet, tmp_path, caplog, capsys):
    w, folder, _ = _holding_round(packet, tmp_path)
    results = tmp_path / "results"
    pub = results / "reading_agent"
    (pub / PROJECT).mkdir(parents=True)
    # the published folder is empty at the gate (the gate compares with "none"); results/ is then given to publish: resolved to the child
    GT.gate(w, round_n=2, results_dir=results)                                      # gate and publish resolve alike
    folder_, note = ST.resolve_results_dir(PROJECT, results)
    assert folder_ == pub and "resolved to" in note
    assert ST.resolve_results_dir(PROJECT, pub) == (pub, None)
    assert ST.published_looked_at(PROJECT, results) == pub / PROJECT / "accepted.json"
    assert main(["publish", "--work", str(w), "--project", PROJECT, "--round", "2", "--results-dir", str(results)]) == 0
    out = capsys.readouterr().out
    assert "resolved to" in out and (pub / PROJECT / "accepted.json").is_file() and not (results / PROJECT).exists()
    # the published file changed after the gate: the refusal names the path it looked at
    (pub / PROJECT / "accepted.json").write_text(json.dumps({"x": 1}), encoding="utf-8")
    with pytest.raises(ValueError) as exc:
        AP.publish(w, PROJECT, 2, results_dir=results)
    assert (pub / PROJECT / "accepted.json").as_posix() in str(exc.value) and "results/reading_agent" in str(exc.value)


def test_the_help_and_the_packet_text_name_the_folder_exactly(packet, capsys):
    with pytest.raises(SystemExit):
        main(["publish", "--help"])
    assert "results/reading_agent" in capsys.readouterr().out.replace("\n", " ")
    tools = (packet / "tools.md").read_text(encoding="utf-8")
    assert "published folder ITSELF" in tools and "gate_summary.json" in tools
