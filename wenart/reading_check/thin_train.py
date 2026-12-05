"""Round B3 (5 Dec 2026): the thin-partition decider's training (``ingest.generic.thin_rank``, RB3-DECIDER).

What:
- ``rows(bench_dir, work_dir)``: every ``thin_wall`` decision record of a bench reading made with the decider's
  features (``x_`` keys; ``WENART_RB3_MODEL=none`` reads with the rules and records them) labelled against the bench
  truth (``thin_labels.bench_records``): a wall when its line lies on a truth wall the reading missed or the band the
  reading built there (``thin_labels.TRUE_CATS``), else notation (a duplicate of a wall already read, or on no truth
  wall); weight ``ranker.LABEL_WEIGHTS['synthetic']``. ``regression_rows(work)``: the regression projects' records
  joined with their truth by the ranker (``ranker.collect``: the user's corrections weigh 10, the synthetic truths 3).
- ``folds(names)``: the 2-fold split by building (sorted names, alternate), per bench.
- ``fit(table)``: weighted logistic regression (``ranker.fit_binary``: standardised features, ridge ``ranker.L2``,
  ``ranker.NEWTON_ITERATIONS`` Newton steps, no randomness) on a table; the model JSON ``thin_rank`` reads.
- ``thresholds(table)``: per decision group (the rules read it, the pre-judge refused it, the candidate stage refused
  it) the threshold chosen on an inner 2-fold split by building (``GROUP_PRECISION``): the decider overturns the rules
  only where its held-out answers were right that often.
- ``evaluate(model, rows)``: held-out precision and recall of the decider (its group thresholds) and of the rules
  (``rule_answer`` 'wall').
- ``python -m wenart.reading_check.thin_train table <out.json.gz> <bench_dir>:<work_dir> ...`` (the labelled table),
  ``folds <table> <out_dir>`` (the two fold models and their held-out tables), ``ship <table> [models_dir]`` (the
  model trained on all of it, written with its table).

Why: the user, 4-5 Dec 2026: "We need bigger general improvements". The decider is trained on the bench truth and the
user's corrections, never on a project id or a coordinate; the open bench is the test set (2-fold by building).

How: pure functions over lists of dicts and numpy arrays; the committed model is reproduced bit for bit from its
committed table (``fit``; the test does it).
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path
from typing import Optional

from wenart.reading_check import ranker as RK

KIND = "thin_wall"
WEIGHT_BENCH = RK.LABEL_WEIGHTS["synthetic"]
MODELS_DIR = RK.MODELS_DIR


def _labelled(rec: dict, cat: str) -> Optional[int]:
    from wenart.reading_check import thin_labels as TL
    if cat in TL.TRUE_CATS:
        return 1
    if cat in ("dup", "false"):
        return 0
    return None


def rows(bench_dir: Path, work_dir: Path, bench: str = "") -> list[dict]:
    """The labelled decider rows of one bench's readings (the module docstring)."""
    from wenart.reading_check import thin_labels as TL

    out = []
    for name in TL.projects(bench_dir, work_dir):
        try:
            recs = TL.bench_records(Path(bench_dir) / name, Path(work_dir) / name)
        except Exception as exc:  # noqa: BLE001 - a reading the bench cannot score gives no rows
            print(f"{name}: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        for r in recs:
            y = _labelled(r, r.get("cat"))
            f = {k: v for k, v in (r.get("features") or {}).items() if k.startswith("x_")}
            if y is None or not f:
                continue
            out.append({"features": f, "y": y, "weight": WEIGHT_BENCH, "project": f"{bench}/{name}",
                        "source": "synthetic", "rule_wall": r.get("rule_answer") == "wall", "rule": r.get("rule"),
                        "cat": r.get("cat")})
    return out


def regression_rows(work: Path, projects: Optional[list] = None) -> list[dict]:
    """The regression projects' thin-wall records joined with their truth by the ranker (the module docstring)."""
    labelled, _skipped = RK.collect(Path(work), projects)
    out = []
    for r in labelled:
        if r.get("kind") != KIND or r.get("label") not in ("wall", "notation"):
            continue
        f = {k: v for k, v in (r.get("features") or {}).items() if k.startswith("x_")}
        if not f:
            continue
        out.append({"features": f, "y": int(r["label"] == "wall"), "weight": float(r.get("weight") or 1.0),
                    "project": r.get("project"), "source": r.get("source"),
                    "rule_wall": r.get("rule_answer") == "wall", "rule": r.get("rule"), "cat": r.get("label")})
    return out


def table_of(rows_: list[dict]) -> dict:
    names = sorted({k for r in rows_ for k in r["features"]})
    return {"kind": KIND, "features": names,
            "rows": [[round(float(r["features"].get(n) or 0.0), 6) for n in names] for r in rows_],
            "y": [int(r["y"]) for r in rows_], "weights": [float(r["weight"]) for r in rows_],
            "projects": [r["project"] for r in rows_], "sources": [r["source"] for r in rows_],
            "rule_wall": [bool(r["rule_wall"]) for r in rows_]}


def _subset(table: dict, keep) -> dict:
    idx = [i for i, p in enumerate(table["projects"]) if keep(p)]
    out = dict(table)
    for k in ("rows", "y", "weights", "projects", "sources", "rule_wall"):
        out[k] = [table[k][i] for i in idx]
    return out


def fit(table: dict, l2: float = RK.L2, iterations: int = RK.NEWTON_ITERATIONS) -> dict:
    """The decider's model of a table (pure, deterministic; numbers rounded to ``ranker.ROUND`` decimals)."""
    import numpy as np

    names = list(table["features"])
    X = np.array(table["rows"], dtype=np.float64).reshape(len(table["rows"]), len(names))
    y = np.array(table["y"], dtype=np.float64)
    w = np.array(table["weights"], dtype=np.float64)
    mean = X.mean(axis=0) if len(X) else np.zeros(len(names))
    std = X.std(axis=0) if len(X) else np.ones(len(names))
    std = np.where(std < 1e-12, 1.0, std)
    coef, b0 = RK.fit_binary((X - mean) / std, y, w, l2=l2, iterations=iterations)
    return {"kind": KIND, "features": names, "mean": [round(float(v), RK.ROUND) for v in mean],
            "std": [round(float(v), RK.ROUND) for v in std], "coef": [round(float(v), RK.ROUND) for v in coef],
            "intercept": round(float(b0), RK.ROUND), "l2": l2, "iterations": iterations}


GROUP_PRECISION = 0.95           # a group's threshold: the smallest whose held-out precision reaches this ...
THRESHOLD_GRID = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
NEVER = 1.01                     # ... none: the decider reads no band of that group the rules refused


def _group(row: dict, names: list) -> str:
    """A table row's decision group (``thin_rank.group_of`` on its reason features)."""
    f = dict(zip(names, row))
    if f.get("x_r_passed"):
        return "passed"
    if f.get("x_r_w7_free_end") or f.get("x_r_w7_short"):
        return "candidate"
    return "judged"


def thresholds(table: dict, l2: float = RK.L2) -> dict:
    """Per decision group, the threshold chosen on an inner 2-fold split of ``table`` by building (pure): for the bands
    the candidate stage refused (``candidate``: a free end, short) the smallest of ``THRESHOLD_GRID`` whose held-out
    precision reaches ``GROUP_PRECISION`` (``NEVER`` when none does); the pre-judge's refusals (``judged``) stay the
    rules' (``NEVER``, as ``thin_rank.hard`` says); for the bands the rules read (``passed``) the largest at or under 0.5
    whose held-out refusals are right that often (0: the decider never refuses one)."""
    from wenart.ingest.generic import thin_rank as TR

    names = table["features"]
    fold = folds(table["projects"])
    held = []                                   # (group, p, y) of every row, predicted by the other fold's model
    for k in (0, 1):
        m = fit(_subset(table, lambda p, k=k: fold.get(p) == k), l2=l2)
        for row, y, proj in zip(table["rows"], table["y"], table["projects"]):
            if fold.get(proj) == 1 - k:
                held.append((_group(row, names), TR.probability(m, dict(zip(names, row))), y))
    out = {"judged": NEVER}                     # the pre-judge's refusals stay the rules' (``thin_rank.hard``)
    for g in ("candidate",):
        out[g] = NEVER
        for t in THRESHOLD_GRID:
            sel = [y for gg, p, y in held if gg == g and p >= t]
            if len(sel) >= 5 and sum(sel) / len(sel) >= GROUP_PRECISION:
                out[g] = t
                break
    out["passed"] = 0.0
    for t in sorted((t for t in THRESHOLD_GRID if t <= 0.5), reverse=True):
        sel = [y for gg, p, y in held if gg == "passed" and p < t]
        if len(sel) >= 5 and sum(1 - y for y in sel) / len(sel) >= GROUP_PRECISION:
            out["passed"] = t
            break
    return out


def evaluate(model: dict, table: dict, threshold: Optional[float] = None) -> dict:
    """Precision, recall and F1 of the decider (its group thresholds, or one ``threshold``) and of the rules (the
    pre-judge passed the band: ``x_r_passed``) on a table (pure)."""
    from wenart.ingest.generic import thin_rank as TR

    names = table["features"]
    res = {"decider": [0, 0, 0], "rules": [0, 0, 0]}          # tp, fp, fn
    for row, y, rw in zip(table["rows"], table["y"], table["rule_wall"]):
        p = TR.probability(model, dict(zip(names, row)))
        g = _group(row, names)
        if "x_r_passed" in names:
            # the rules' own answer before any decider (the pre-judge passed it), not the reading's final record
            rw = bool(dict(zip(names, row)).get("x_r_passed"))
        th = threshold if threshold is not None else float((model.get("thresholds") or {}).get(g, TR.RB3_THRESHOLD))
        for key, yes in (("decider", p >= th), ("rules", bool(rw))):
            if yes and y:
                res[key][0] += 1
            elif yes:
                res[key][1] += 1
            elif y:
                res[key][2] += 1
    out = {"n": len(table["y"]), "positives": int(sum(table["y"])),
           "thresholds": threshold if threshold is not None else model.get("thresholds")}
    for key, (tp, fp, fn) in res.items():
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        out[key] = {"tp": tp, "fp": fp, "fn": fn, "precision": round(pr, 4), "recall": round(rc, 4),
                    "f1": round(2 * pr * rc / (pr + rc), 4) if pr + rc else 0.0}
    return out


def folds(names: list) -> dict:
    """The 2-fold split by building, per bench (``bench/name``): sorted names, alternate (pure)."""
    by: dict = {}
    for n in sorted(set(names)):
        by.setdefault(n.split("/", 1)[0] if "/" in n else "", []).append(n)
    out = {}
    for _b, ns in by.items():
        for i, n in enumerate(ns):
            out[n] = i % 2
    return out


def read_table(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def write_table(path: Path, table: dict) -> None:
    with gzip.GzipFile(path, "wb", mtime=0) as fh:
        fh.write((json.dumps(table, separators=(",", ":")) + "\n").encode("utf-8"))


def explain(model: dict, top: int = 10) -> list:
    pairs = sorted(zip(model["features"], model["coef"]), key=lambda p: -abs(p[1]))
    return [(n, round(c, 3)) for n, c in pairs[:top]]


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("table", "folds", "ship", "eval"):
        print(__doc__)
        return 2
    if argv[0] == "table":
        out = Path(argv[1])
        all_rows = []
        for spec in argv[2:]:
            if spec.startswith("regress="):
                all_rows += regression_rows(Path(spec.split("=", 1)[1]))
                continue
            bench_dir, work_dir = spec.split(":", 1)
            all_rows += rows(Path(bench_dir), Path(work_dir), Path(bench_dir).name)
        t = table_of(all_rows)
        write_table(out, t)
        print(json.dumps({"rows": len(t["y"]), "positives": sum(t["y"]), "features": len(t["features"])}))
        return 0
    table = read_table(Path(argv[1]))
    if argv[0] == "folds":
        out_dir = Path(argv[2])
        out_dir.mkdir(parents=True, exist_ok=True)
        fold = folds([p for p in table["projects"] if "/" in str(p)])
        report = {}
        for k in (0, 1):
            train = _subset(table, lambda p, k=k: fold.get(p, -1) != 1 - k)    # fold k and the non-bench rows
            test = _subset(table, lambda p, k=k: fold.get(p, -1) == 1 - k)
            m = fit(train)
            m["thresholds"] = thresholds(train)
            (out_dir / f"thin_wall_fold{k}.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
            report[f"train_fold{k}_test_fold{1 - k}"] = evaluate(m, test)
            report[f"train_fold{k}_test_fold{1 - k}"]["top"] = explain(m)
        (out_dir / "folds.json").write_text(json.dumps({n: f for n, f in sorted(fold.items())}, indent=0) + "\n",
                                            encoding="utf-8")
        print(json.dumps(report, indent=1))
        return 0
    if argv[0] == "eval":
        m = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
        print(json.dumps(evaluate(m, table, float(argv[3]) if len(argv) > 3 else None), indent=1))
        return 0
    models_dir = Path(argv[2]) if len(argv) > 2 else MODELS_DIR
    m = fit(table)
    m["thresholds"] = thresholds(table)
    m["trained_on"] = {"rows": len(table["y"]), "positives": int(sum(table["y"])),
                       "benches": sorted({str(p).split("/", 1)[0] for p in table["projects"] if "/" in str(p)}),
                       "sources": {s: table["sources"].count(s) for s in sorted(set(table["sources"]))}}
    m["metrics_train"] = evaluate(m, table)
    models_dir.mkdir(parents=True, exist_ok=True)
    (models_dir / "thin_wall.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
    write_table(models_dir / "thin_wall_table.json.gz", table)
    print(json.dumps({"written": str(models_dir / "thin_wall.json"), "metrics_train": m["metrics_train"],
                      "top": explain(m)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
