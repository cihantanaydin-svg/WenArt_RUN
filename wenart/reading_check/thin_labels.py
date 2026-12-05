"""Round B (4 Dec 2026): the thin partitions' decision records of a bench reading labelled against the bench truth.

What:
- ``bench_records(project_dir, read_dir)``: every ``thin_wall`` record of a bench reading (``reading_check/
  decisions_<level>.json``) with its line moved onto the truth frame as the bench lays the level (``bench.align``) and
  its label: ``wall`` when a truth wall covers its centre line (``ranker._wall_covers_segment``: 0.15 m lateral, half
  its length overlapping), else ``notation``; ``cat`` says more: ``new`` (on a truth wall the reading missed), ``kept``
  (round B3: a band the reading built on a truth wall), ``dup`` (only on truth walls the reading matched with other
  walls), ``false`` (on no truth wall), ``no_line``, ``no_truth_level``.
- ``oracle_file(bench_dir, work_dir, out)``: the test-only oracle's labels (``ingest.generic.thin_decider``): per
  project and level ``{record id: true}`` for the ``new`` and ``kept`` candidates, ``false`` for the rest.
- ``python -m wenart.reading_check.thin_labels oracle <bench_dir> <work_dir> <out.json>`` and ``table <bench_dir>
  <work_dir> <out.jsonl>`` (every labelled record, one per line, with its project).

Why: the round's ceiling (the truth decides the candidates) and the decider's bench labels (2-fold by building).

How: the bench's own frames and matching (``datasets.bench``); pure apart from reading the files.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from wenart.datasets import bench as B
from wenart.reading_check import ranker as RK
from wenart.reading_check import truth as TR

KIND_THIN = "thin_wall"
TRUE_CATS = ("new", "kept")      # the categories that are walls for the oracle and the decider's labels


def _truth(project_dir: Path) -> dict:
    path = Path(project_dir) / "truth" / "reading_truth.json"
    return TR.synthetic_truth(Path(project_dir).name, path)


def bench_records(project_dir: Path, read_dir: Path) -> list[dict]:
    """The labelled ``thin_wall`` records of one bench reading (see the module docstring)."""
    project_dir, read_dir = Path(project_dir), Path(read_dir)
    truth = _truth(project_dir)
    b = json.loads((read_dir / "building.json").read_text(encoding="utf-8"))
    raw = TR.extract(b, project=project_dir.name)
    read, _shifts = B.align(truth, raw, b)
    material = B.truth_material(project_dir, truth)
    frames = (read.get("frames") or {}).get("levels") or {}
    t_levels = {lv["id"] for lv in truth.get("levels") or []}
    out = []
    for f in sorted(read_dir.glob("reading_check/decisions_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        lid = d.get("level_id")
        recs = [r for r in d.get("records") or [] if r.get("kind") == KIND_THIN]
        if not recs:
            continue
        if lid not in t_levels or lid not in (read.get("per_level") or {}):
            out.extend(dict(r, level_id=lid, cat="no_truth_level") for r in recs)
            continue
        moved = read["per_level"][lid] is not raw["per_level"].get(lid)
        mv = (frames.get(lid) or {}).get("move") or [0.0, 0.0, 0.0]
        tl = truth["per_level"][lid]
        tt = TR.positives(tl.get("walls") or [])
        v = B.wall_verdicts(tt, read["per_level"][lid].get("walls") or [], material.get(lid))
        matched = {i for i, _ in v["pairs"]}
        for r in recs:
            line = r.get("line")
            if not line or math.dist(line[0], line[1]) < 0.01:
                out.append(dict(r, level_id=lid, cat="no_line"))
                continue
            w = {"start": list(line[0]), "end": list(line[1]),
                 "thickness": float((r.get("features") or {}).get("width") or 0.0)}
            if moved:
                w = B._shift_level({"walls": [w]}, *mv)["walls"][0]
            a, c = w["start"], w["end"]
            cat = record_category(r, a, c, tt, matched)
            out.append(dict(r, level_id=lid, cat=cat, label="notation" if cat == "false" else "wall",
                            line_truth=[list(a), list(c)]))
    return out


def category(a, c, truth_walls: list, matched: set) -> str:
    """``new`` | ``dup`` | ``false`` of a candidate's centre line ``a``-``c`` (truth frame) against a level's truth
    walls (``matched``: the indices the reading matched; pure)."""
    cover = [i for i, t in enumerate(truth_walls) if RK._wall_covers_segment(t, a, c)]
    if not cover:
        return "false"
    return "new" if any(i not in matched for i in cover) else "dup"


def record_category(rec: dict, a, c, truth_walls: list, matched: set) -> str:
    """``category`` of a record's line; round B3 (review of B2): a band the reading built itself (``rule_answer``
    'wall') on a truth wall the reading matched is that wall: ``kept`` (a true partition), not a duplicate (pure)."""
    cat = category(a, c, truth_walls, matched)
    if cat == "dup" and rec.get("rule_answer") == "wall":
        return "kept"
    return cat


def projects(bench_dir: Path, work_dir: Path) -> list[str]:
    return sorted(p.name for p in Path(work_dir).glob("swiss-*")
                  if (p / "building.json").is_file() and (Path(bench_dir) / p.name / "truth").is_dir())


def oracle_file(bench_dir: Path, work_dir: Path, out: Path) -> dict:
    """The oracle's labels of every reading in ``work_dir`` (see the module docstring); returns the counts."""
    data, counts = {"projects": {}}, {}
    for name in projects(bench_dir, work_dir):
        try:
            recs = bench_records(Path(bench_dir) / name, Path(work_dir) / name)
        except Exception as exc:  # noqa: BLE001 - a reading the bench cannot score has no labels
            counts["error"] = counts.get("error", 0) + 1
            print(f"{name}: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        lv: dict = {}
        for r in recs:
            lv.setdefault(r["level_id"], {})[r["id"]] = lv.get(r["level_id"], {}).get(r["id"], False) \
                or r["cat"] in TRUE_CATS
            counts[r["cat"]] = counts.get(r["cat"], 0) + 1
        data["projects"][name] = lv
    Path(out).write_text(json.dumps(data, indent=0) + "\n", encoding="utf-8")
    return counts


def main(argv: list[str]) -> int:
    if len(argv) < 4 or argv[0] not in ("oracle", "table"):
        print(__doc__)
        return 2
    bench_dir, work_dir, out = Path(argv[1]), Path(argv[2]), Path(argv[3])
    if argv[0] == "oracle":
        print(json.dumps(oracle_file(bench_dir, work_dir, out)))
        return 0
    with open(out, "w", encoding="utf-8") as fh:
        for name in projects(bench_dir, work_dir):
            try:
                recs = bench_records(bench_dir / name, work_dir / name)
            except Exception as exc:  # noqa: BLE001
                print(f"{name}: {type(exc).__name__}: {exc}", file=sys.stderr)
                continue
            for r in recs:
                fh.write(json.dumps(dict(r, project=name)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
