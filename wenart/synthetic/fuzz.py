"""Seeded fuzzing of the reading from the matrix of the drawings' conventions (7 Dec 2026, round P3).

What: ``python -m wenart.synthetic fuzz --seed S --count N --out W [--conventions a,b] [--base house|stair|upper|terrace|all]
[--jobs J]`` draws ``N`` random points of the matrix ``conventions x base plans`` (``wenart.synthetic.conventions``: every
convention the weak projects draw, each with its axes, the pairs that cannot be drawn together excluded), writes each as a
project (``W/fuzz-<S>-<k>/plan.dxf``, ``brief.yaml``, ``truth/reading_truth.json`` and ``fuzz.json``, the way
``failure_classes.generate_failure_project`` writes the weak projects), reads it with the reading stage the regression set and
the score use (``reading_check.regress.read_project``, no AI), matches the reading with the score's own matcher
(``reading_check.score.match``) against the generated truth and writes ``W/fuzz_report.md`` (a table per project, per
convention and per pair, the worst combinations) and ``W/fuzz_results.json``.

- ``--minimise <project>``: drops the conventions of a failing project one at a time while the failing kind (the worst one,
  or ``--kind``) stays, then tries the simplest base, and writes the smallest failing combination with its DXF to
  ``W/minimal/<project>-min``: a found failure becomes the next round's weak project in minutes.
- ``--gate``: compares the run with ``results/fuzz/latest.json`` (the same seed and count; per-project scores at the stored
  commit) with the reading score's own gate (``score.falls``: a project below its stored total by more than the synthetic
  tolerance, the mean below by more than the overall tolerance, a stored project no longer drawn) and fails on a new
  failing kind or a crash of a project; ``--update`` stores the run (and its report as ``results/fuzz/<date>.md``) only
  when the gate holds.
- ``--matrix``: prints the matrix (conventions, axes, bases, the pairs that cannot go together and why).

Why (user, 7 Dec 2026: "We are encountering too many mistakes in every brand new project", lesson UL710 measure 3): the
failures of a brand-new drawing come from combinations of conventions the generator knew one at a time. This command draws
the combinations on purpose, so an unseen combination breaks a test here before a brand-new project shows it. It reports;
it fixes nothing (one cause per round: what it finds is the next rounds' causes).

How: a project name is ``fuzz-<seed>-<k>`` and ``draw(seed, k)`` is a pure function of both (``random.Random`` seeded with the
text), so the same seed and count give the same projects and the same bytes. A project over ``PROJECT_SECONDS`` is listed in
the report and on the console, a run over ``BUDGET_MINUTES`` too: nothing is skipped silently. A reading that raises is a
result (``crashed``, score 0), never an abort.

What the fuzz does not see (only the pre-flight, ``wenart.preflight``, covers it): it reads with ``regress.read_project``, the
reading of the score and the regression set, and not through the orchestrator with the sheet analysis the pre-flight runs. The
outcomes of the sheet stage (a frame or a copy that stops the project at review, a sheet split) are therefore not seen here.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import random
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from wenart.synthetic import conventions as CV
from wenart.synthetic import failure_classes as FC

REPO = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO / "results" / "fuzz"
LATEST = RESULTS_DIR / "latest.json"
SEED_DEFAULT = 20261207
COUNT_DEFAULT = 100
PROJECT_SECONDS = 90.0          # a project whose reading takes longer is listed as over budget
BUDGET_MINUTES = 15.0           # the run's budget at count 100
SIZES = (1, 2, 3, 4)            # how many conventions a project draws, and how often
SIZE_WEIGHTS = (2, 4, 3, 1)
TRUTH_KIND = "fuzz_v1"
LATEST_NOTE = ("Per-project scores of the seeded fuzz (python -m wenart.synthetic fuzz --gate --seed S --count N) at the "
               "stored commit: the same seed and count draw the same projects. The gate fails when a project falls past "
               "the synthetic tolerance of the reading score, the mean falls, or a failing kind appears that the stored "
               "project did not have. --update stores it after the gate holds.")


# ------------------------------------------------------------------------------------------------------------ the draw

@dataclass
class Selection:
    name: str
    seed: int
    k: int
    base: str
    conventions: dict = field(default_factory=dict)       # {convention: {axis: value}} in ORDER

    def to_json(self) -> dict:
        return {"name": self.name, "seed": self.seed, "k": self.k, "base": self.base, "conventions": self.conventions}

    @staticmethod
    def from_json(d: dict) -> "Selection":
        return Selection(d["name"], int(d["seed"]), int(d["k"]), d["base"],
                         {n: dict(a) for n, a in d["conventions"].items()})

    def label(self, full: bool = False) -> str:
        """The conventions in one cell: the name and, unless ``full``, only the axes that are not the default."""
        parts = []
        for n in CV.ORDER:
            if n not in self.conventions:
                continue
            axes = self.conventions[n]
            default = CV.REGISTRY[n].defaults()
            shown = {a: v for a, v in axes.items() if full or default.get(a) != v}
            parts.append(n + (f"({', '.join(f'{a}={v}' for a, v in shown.items())})" if shown else ""))
        return " + ".join(parts) or "(base only)"


def name_of(seed: int, k: int) -> str:
    return f"fuzz-{seed}-{k}"


def draw(seed: int, k: int, *, base: str = "all", names: Optional[list] = None) -> Selection:
    """Point ``k`` of the matrix for ``seed`` (pure; the same arguments give the same point). ``names``: exactly these
    conventions (an error when two cannot go together or one cannot be drawn on the base), the axes still drawn."""
    rng = random.Random(f"wenart-fuzz-{seed}-{k}")
    b = rng.choice(CV.BASES) if base == "all" else base
    if b not in CV.BASES:
        raise ValueError(f"unknown base {b!r}: one of {', '.join(CV.BASES)} or all")
    if names:
        unknown = [n for n in names if n not in CV.REGISTRY]
        if unknown:
            raise ValueError(f"unknown convention(s): {', '.join(unknown)}; the matrix has {', '.join(CV.ORDER)}")
        picked = [n for n in CV.ORDER if n in set(names)]
        bad = [n for n in picked if b not in CV.REGISTRY[n].bases]
        if bad:
            raise ValueError(f"{', '.join(bad)} cannot be drawn on base {b}")
        why = CV.compatible(picked)
        if why:
            raise ValueError(f"conventions that cannot be combined: {why}")
    else:
        size = rng.choices(SIZES, SIZE_WEIGHTS)[0]
        pool = [n for n in CV.ORDER if b in CV.REGISTRY[n].bases]
        rng.shuffle(pool)
        picked = []
        for n in pool:
            if len(picked) == size:
                break
            if CV.compatible(picked + [n]) is None:
                picked.append(n)
        picked = [n for n in CV.ORDER if n in picked]
    chosen = {n: {a: rng.choice(list(vals)) for a, vals in CV.REGISTRY[n].axes.items()} for n in picked}
    return Selection(name_of(seed, k), seed, k, b, chosen)


def generate(sel: Selection, root: Path) -> FC.FailureProject:
    """Write the project of a selection (documents, brief, truth) under ``root/<name>`` and ``fuzz.json`` with the
    selection; returns the project."""
    project = CV.build(sel.name, sel.base, sel.conventions)
    FC.generate_failure_project(project, Path(root))
    (Path(root) / sel.name / "fuzz.json").write_text(json.dumps(sel.to_json(), ensure_ascii=False, indent=1) + "\n",
                                                      encoding="utf-8")
    return project


# ---------------------------------------------------------------------------------------------------------- the scoring

def kinds_of(res: dict, status: Optional[str] = None) -> dict:
    """The failing kinds of a score (``reading_check.score.match``): per element ``<w>_missed`` (truth not matched),
    ``<w>_invented`` (read, matching no truth, no negated entry) and ``<w>_absent_hit`` (a read element on a negated entry),
    as ``{kind: count}``, the names of the weak-spot hunter (``wall_invented``, ``door_missed`` ...); ``needs_review`` when the
    reading stops for review."""
    from wenart.reading_check.weak_spots import TYPE_WORD

    out: dict = {}
    for t in ("levels", "rooms", "doors", "windows", "openings", "walls", "stairs"):
        st = res.get(t) or {}
        w = TYPE_WORD.get(t, t)
        missed = int(st.get("truth", 0)) - int(st.get("matched", 0))
        hits = int(st.get("absent_hits", 0))
        invented = int(st.get("read", 0)) - int(st.get("matched", 0)) - hits
        if missed > 0:
            out[f"{w}_missed"] = missed
        if invented > 0:
            out[f"{w}_invented"] = invented
        if hits > 0:
            out[f"{w}_absent_hit"] = hits
    if status == "needs_review":
        out["needs_review"] = 1
    return out


def evaluate(sel: Selection, root: Path, readings: Path) -> dict:
    """Generate, read and score one selection: ``{name, base, conventions, total, inferred_beyond, kinds, seconds,
    error}``. The reading is the regression set's (``regress.read_project``, no AI) of the folder ``root/<name>``; the match
    is the reading score's own (``score.reading_for`` and ``score.match``) against the generated truth."""
    from wenart.reading_check import regress as RG, score as SC, truth as TR

    t0 = time.monotonic()
    rec = {"name": sel.name, "base": sel.base, "conventions": sel.conventions, "total": 0.0, "inferred_beyond": 0,
           "kinds": {}, "error": None}
    try:
        generate(sel, root)
        folder = RG.read_project(sel.name, Path(readings), projects_dir=Path(root))
        building = json.loads((folder / "building.json").read_text(encoding="utf-8"))
        truth = TR.synthetic_truth(sel.name, Path(root) / sel.name / FC.TRUTH_FILE)
        res = SC.match(truth, SC.reading_for(truth, building, sel.name), building)
        rec.update(total=float(res["total"]), inferred_beyond=int(res.get("inferred_beyond") or 0),
                   kinds=kinds_of(res, building.get("status")),
                   counts={t: [res[t]["truth"], res[t]["read"], res[t]["matched"]] for t in
                           ("levels", "rooms", "doors", "windows", "openings", "walls", "stairs") if t in res})
    except Exception as exc:                                    # a crash is a result: score 0, kind ``crashed``
        rec.update(total=0.0, kinds={"crashed": 1}, error=f"{type(exc).__name__}: {exc}"[:300])
    rec["seconds"] = round(time.monotonic() - t0, 1)
    return rec


def _evaluate_args(args) -> dict:                                  # top level: the process pool pickles it
    sel, root, readings = args
    return evaluate(Selection.from_json(sel), Path(root), Path(readings))


def run(seed: int, count: int, out: Path, *, base: str = "all", names: Optional[list] = None, jobs: int = 1,
        log: Callable = print) -> list:
    """Draw, generate, read and score ``count`` projects into ``out``; the results in the order of ``k``."""
    out = Path(out)
    root, readings = out / "projects", out / "readings"
    root.mkdir(parents=True, exist_ok=True)
    selections = [draw(seed, k, base=base, names=names) for k in range(count)]
    results: list = []
    if jobs > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for rec in pool.map(_evaluate_args, [(s.to_json(), str(root), str(readings)) for s in selections]):
                results.append(rec)
                log(f"{rec['name']}: {rec['total']:6.2f}  {rec['seconds']:5.1f} s  {', '.join(rec['kinds']) or 'ok'}")
    else:
        for sel in selections:
            rec = evaluate(sel, root, readings)
            results.append(rec)
            log(f"{rec['name']}: {rec['total']:6.2f}  {rec['seconds']:5.1f} s  {', '.join(rec['kinds']) or 'ok'}")
            shutil.rmtree(readings / sel.name / "debug", ignore_errors=True)
    return results


# ----------------------------------------------------------------------------------------------------------- the report

def _sel(rec: dict) -> Selection:
    return Selection(rec["name"], 0, 0, rec["base"], rec["conventions"])


def _failing(rec: dict) -> bool:
    return bool(rec["kinds"]) or rec["total"] < 100.0


def _mean(values: list) -> float:
    return round(sum(values) / len(values), 2) if values else 0.0


def _kinds_text(rec: dict) -> str:
    if rec.get("error"):
        return "crashed: " + rec["error"]
    return ", ".join(f"{k}x{n}" if n > 1 else k for k, n in sorted(rec["kinds"].items())) or "-"


def by_convention(results: list) -> dict:
    out: dict = {}
    for rec in results:
        for n in rec["conventions"]:
            out.setdefault(n, []).append(rec)
    return out


def by_pair(results: list) -> dict:
    out: dict = {}
    for rec in results:
        names = [n for n in CV.ORDER if n in rec["conventions"]]
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                out.setdefault((a, b), []).append(rec)
    return out


def worst(results: list, n: int = 10) -> list:
    """The ``n`` lowest-scoring projects (ties: more failing kinds first, then the name), only the failing ones."""
    bad = [r for r in results if _failing(r)]
    return sorted(bad, key=lambda r: (r["total"], -sum(r["kinds"].values()), r["name"]))[:n]


def over_budget(results: list, seconds: float, count: int) -> list:
    """The console lines of the time budget: every project over ``PROJECT_SECONDS`` and the run over its budget (pure); the same
    facts as the report's, so that nothing about time is only in a file."""
    out = [f"over budget: {r['name']} read in {r['seconds']:.0f} s (limit {PROJECT_SECONDS:.0f} s)"
           for r in results if r["seconds"] > PROJECT_SECONDS]
    if seconds > BUDGET_MINUTES * 60 * max(count, 1) / 100:
        out.append(f"over budget: the run took {seconds:.0f} s ({seconds / 60:.1f} min; budget {BUDGET_MINUTES:.0f} min at 100 "
                   f"projects)")
    return out


def report(results: list, *, seed: int, count: int, seconds: float, commit: Optional[str] = None, date: Optional[str] = None,
           base: str = "all") -> str:
    """The report as markdown (pure)."""
    L: list = []
    failing = [r for r in results if _failing(r)]
    crashed = [r for r in results if r.get("error")]
    over = [r for r in results if r["seconds"] > PROJECT_SECONDS]
    L.append(f"# Fuzz report: seed {seed}, {count} projects" + (f", base {base}" if base != "all" else ""))
    L.append("")
    L.append(f"commit {commit or '?'}, {date or _dt.date.today().isoformat()}; the projects are drawn from the matrix of "
             f"`wenart.synthetic.conventions` ({len(CV.ORDER)} conventions x {len(CV.BASES)} base plans), read with the "
             f"regression set's reading (no AI) and scored with the reading score's matcher against the generated truth.")
    L.append("")
    L.append(f"- time: **{seconds:.0f} s** ({seconds / 60:.1f} min; budget {BUDGET_MINUTES:.0f} min at 100 projects"
             + (" -- **over budget**" if seconds > BUDGET_MINUTES * 60 * max(count, 1) / 100 else "") + ")")
    L.append(f"- mean score: **{_mean([r['total'] for r in results]):.2f}**; projects at 100 with no failing kind: "
             f"**{len(results) - len(failing)} of {len(results)}**; failing: {len(failing)}; crashed: {len(crashed)}")
    L.append(f"- projects over {PROJECT_SECONDS:.0f} s: "
             + (", ".join(f"{r['name']} ({r['seconds']:.0f} s)" for r in over) if over else "none"))
    kinds: dict = {}
    for r in results:
        for k, n in r["kinds"].items():
            kinds.setdefault(k, [0, 0])
            kinds[k][0] += 1
            kinds[k][1] += n
    L.append("- failing kinds (projects, elements): "
             + (", ".join(f"{k} ({a}, {b})" for k, (a, b) in sorted(kinds.items(), key=lambda kv: (-kv[1][0], kv[0])))
                if kinds else "none"))
    L.append("")
    L.append("## The worst 10 combinations")
    L.append("")
    L.append("| project | base | conventions (axes that are not the default) | score | failing kinds |")
    L.append("|---|---|---|---|---|")
    for r in worst(results, 10):
        L.append(f"| {r['name']} | {r['base']} | {_sel(r).label()} | {r['total']:.2f} | {_kinds_text(r)} |")
    if not failing:
        L.append("| (none) | | | | the run found nothing |")
    L.append("")
    L.append("## Per convention")
    L.append("")
    L.append("| convention | projects | mean score | failing | worst project (score) |")
    L.append("|---|---|---|---|---|")
    conv = by_convention(results)
    for n in CV.ORDER:
        rs = conv.get(n, [])
        if not rs:
            L.append(f"| {n} | 0 | - | - | not drawn |")
            continue
        w = min(rs, key=lambda r: (r["total"], r["name"]))
        L.append(f"| {n} | {len(rs)} | {_mean([r['total'] for r in rs]):.2f} | {sum(_failing(r) for r in rs)} | "
                 f"{w['name']} ({w['total']:.2f}) |")
    L.append("")
    L.append("## Per pair of conventions (pairs with a failing project; the rest scored 100)")
    L.append("")
    L.append("| pair | projects | mean score | failing | worst project (score) |")
    L.append("|---|---|---|---|---|")
    pr = by_pair(results)
    rows = [(k, v) for k, v in pr.items() if any(_failing(r) for r in v)]
    rows.sort(key=lambda kv: (_mean([r["total"] for r in kv[1]]), kv[0]))
    for (a, b), rs in rows[:40]:
        w = min(rs, key=lambda r: (r["total"], r["name"]))
        L.append(f"| {a} + {b} | {len(rs)} | {_mean([r['total'] for r in rs]):.2f} | {sum(_failing(r) for r in rs)} | "
                 f"{w['name']} ({w['total']:.2f}) |")
    if not rows:
        L.append("| (none) | | | | |")
    elif len(rows) > 40:
        L.append(f"| ... {len(rows) - 40} more pairs | | | | |")
    L.append(f"\n{len(pr)} pairs were drawn at least once, {len(CV.pairs())} pairs can be drawn together.")
    L.append("")
    L.append("## Per project")
    L.append("")
    L.append("| project | base | conventions | score | failing kinds | s |")
    L.append("|---|---|---|---|---|---|")
    for r in results:
        L.append(f"| {r['name']} | {r['base']} | {_sel(r).label()} | {r['total']:.2f} | {_kinds_text(r)} | "
                 f"{r['seconds']:.0f} |")
    return "\n".join(L) + "\n"


def matrix_text() -> str:
    """The matrix as markdown: conventions with axes and bases, then the pairs that cannot go together."""
    L = ["| convention | level | axes (first = the weak project's) | cites |", "|---|---|---|---|"]
    for n in CV.ORDER:
        c = CV.REGISTRY[n]
        axes = "; ".join(f"{a}: {' / '.join(str(v) for v in vals)}" for a, vals in c.axes.items()) or "none"
        bases = "" if c.bases == CV.BASES else f" (bases: {', '.join(c.bases)})"
        L.append(f"| {n} | {c.level} | {axes}{bases} | {c.cites} |")
    L += ["", "Pairs that cannot be drawn together:", ""]
    for i, a in enumerate(CV.ORDER):
        for b in CV.ORDER[i + 1:]:
            why = CV.conflict(a, b)
            if why:
                L.append(f"- {a} + {b}: {why}")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------------- the minimiser

def still_fails(rec: dict, target: Optional[str], every: Optional[set] = None) -> bool:
    """A candidate still fails when its kinds hold the ``target`` kind (``every``: all of these kinds)."""
    if every:
        return every <= set(rec["kinds"])
    return bool(rec["kinds"]) if target is None else target in rec["kinds"]


def minimise(sel: Selection, original: dict, evaluate_fn: Callable, *, kind: Optional[str] = None,
             all_kinds: bool = False, log: Callable = print) -> dict:
    """Drop the conventions of a failing project one at a time while it still fails (pure but for ``evaluate_fn(base,
    conventions) -> result``). The failure to keep is ``kind``, else the worst kind of ``original`` (the most elements,
    then the name); ``all_kinds``: every kind of the original. Then the simplest base that still fails. Returns
    ``{base, conventions, target, steps}`` (the steps: what was tried and what came of it)."""
    kinds = original["kinds"]
    if not kinds:
        raise ValueError(f"{sel.name} does not fail (score {original['total']:.2f}, no failing kind): nothing to minimise")
    every = set(kinds) if all_kinds else None
    target = kind or max(sorted(kinds), key=lambda k: kinds[k])
    if kind and kind not in kinds:
        raise ValueError(f"{sel.name} has no failing kind {kind!r}: {', '.join(sorted(kinds))}")
    current = {n: dict(a) for n, a in sel.conventions.items()}
    base = sel.base
    steps: list = []
    changed = True
    while changed:
        changed = False
        for n in [n for n in CV.ORDER if n in current]:
            trial = {k: v for k, v in current.items() if k != n}
            rec = evaluate_fn(base, trial)
            keeps = still_fails(rec, target, every)
            steps.append({"drop": n, "base": base, "kept_failing": keeps, "score": rec["total"],
                          "kinds": sorted(rec["kinds"])})
            log(f"  drop {n}: {'still fails' if keeps else 'the failure goes'} ({rec['total']:.2f}, "
                f"{', '.join(sorted(rec['kinds'])) or 'ok'})")
            if keeps:
                current = trial
                changed = True
    for b in CV.BASES:
        if b == base:
            break
        if all(b in CV.REGISTRY[n].bases for n in current):
            rec = evaluate_fn(b, current)
            keeps = still_fails(rec, target, every)
            steps.append({"base": b, "kept_failing": keeps, "score": rec["total"], "kinds": sorted(rec["kinds"])})
            log(f"  base {b}: {'still fails' if keeps else 'the failure goes'} ({rec['total']:.2f})")
            if keeps:
                base = b
                break
    return {"base": base, "conventions": current, "target": target if not every else sorted(every), "steps": steps}


def minimise_project(name: str, out: Path, *, kind: Optional[str] = None, all_kinds: bool = False,
                     log: Callable = print) -> int:
    """``--minimise <project>``: the project's ``fuzz.json`` under ``out/projects`` (or a path to it), its result in
    ``out/fuzz_results.json`` when there is one, else read again; writes ``out/minimal/<project>-min`` with the smallest
    failing combination and ``minimal.json``."""
    out = Path(out)
    root, readings = out / "projects", out / "readings"
    desc = Path(name) if Path(name).is_file() else root / name / "fuzz.json"
    if not desc.is_file():
        log(f"minimise: no {desc} (run `fuzz --out {out}` first, or name a fuzz.json)")
        return 2
    sel = Selection.from_json(json.loads(desc.read_text(encoding="utf-8")))
    original = next((r for r in json.loads((out / "fuzz_results.json").read_text(encoding="utf-8"))["projects"]
                     if r["name"] == sel.name), None) if (out / "fuzz_results.json").is_file() else None
    if original is None:
        original = evaluate(sel, root, readings)
    counter = [0]

    def ev(base: str, conventions: dict) -> dict:
        counter[0] += 1
        trial = Selection(f"{sel.name}-try{counter[0]:02d}", sel.seed, sel.k, base, conventions)
        rec = evaluate(trial, root, readings)
        shutil.rmtree(root / trial.name, ignore_errors=True)
        shutil.rmtree(readings / trial.name, ignore_errors=True)
        return rec

    log(f"minimise {sel.name}: {sel.label()} on {sel.base}; kinds {', '.join(original['kinds']) or 'none'}")
    try:
        res = minimise(sel, original, ev, kind=kind, all_kinds=all_kinds, log=log)
    except ValueError as exc:
        log(f"minimise: {exc}")
        return 2
    minimal = Selection(f"{sel.name}-min", sel.seed, sel.k, res["base"], res["conventions"])
    final = evaluate(minimal, out / "minimal", out / "minimal" / "readings")
    (out / "minimal").mkdir(parents=True, exist_ok=True)
    doc = {"project": sel.name, "base": res["base"], "conventions": res["conventions"], "target": res["target"],
           "result": {k: final[k] for k in ("total", "kinds", "error")}, "steps": res["steps"]}
    (out / "minimal" / f"{minimal.name}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(f"smallest failing combination: {res['base']} base + {minimal.label(full=True)} -> {final['total']:.2f} "
        f"({', '.join(final['kinds']) or 'ok'})\n  DXF: {out / 'minimal' / minimal.name / FC.DXF_FILE}")
    return 0


# ---------------------------------------------------------------------------------------------------------- the gate

def load_latest(path: Path = LATEST) -> Optional[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else None


def _entry(projects: dict) -> dict:
    """The score gate's shape: ``{"truth_kind", "projects": {name: {total, inferred_beyond[, error]}}}``."""
    return {"truth_kind": TRUTH_KIND,
            "projects": {n: {k: v for k, v in p.items() if k in ("total", "inferred_beyond", "error") and v is not None}
                         for n, p in projects.items()}}


def falls(stored: Optional[dict], results: list) -> list:
    """What fell against the stored run (pure): the reading score's own comparison (``score.falls``: a project below its
    stored total by more than ``GATE_PROJECT_DROP``, the mean by more than ``GATE_OVERALL_DROP``, a rise of
    ``inferred_beyond``, a stored project no longer drawn or a reading that failed) and a failing kind the stored project
    did not have."""
    from wenart.reading_check import score as SC

    if not stored:
        return []
    now = {r["name"]: r for r in results}
    was = {n: p for n, p in (stored.get("projects") or {}).items() if not p.get("error")}
    out = SC.falls(_entry(was), _entry(now), full=True)
    for n, r in sorted(now.items()):
        old = (stored.get("projects") or {}).get(n)
        if old is None or r.get("error"):
            continue
        new_kinds = sorted(set(r["kinds"]) - set(old.get("kinds") or {}))
        if new_kinds:
            out.append(f"{n}: a new failing kind: {', '.join(new_kinds)} ({_sel(r).label()} on {r['base']})")
    return out


def store(results: list, *, seed: int, count: int, seconds: float, commit: Optional[str], path: Path = LATEST) -> Path:
    doc = {"note": LATEST_NOTE, "truth_kind": TRUTH_KIND, "seed": seed, "count": count, "commit": commit,
           "date": _dt.date.today().isoformat(), "seconds": round(seconds, 1),
           "tolerance": {"project": _gate_numbers()[1], "overall": _gate_numbers()[0]},
           "projects": {r["name"]: {k: r[k] for k in ("base", "conventions", "total", "inferred_beyond", "kinds", "error")
                                    if k in r} for r in results}}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return Path(path)


def _gate_numbers() -> tuple:
    from wenart.reading_check import score as SC
    return SC.GATE_OVERALL_DROP, SC.GATE_PROJECT_DROP


# ----------------------------------------------------------------------------------------------------------- the CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wenart.synthetic fuzz", description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, default=SEED_DEFAULT)
    ap.add_argument("--count", type=int, default=COUNT_DEFAULT)
    ap.add_argument("--out", default=None, help="the work folder (default: a temporary folder)")
    ap.add_argument("--conventions", default=None, help="comma separated: draw exactly these (axes still drawn)")
    ap.add_argument("--base", default="all", help="house | stair | upper | terrace | all")
    ap.add_argument("--jobs", type=int, default=1, help="readings in parallel (default 1: the machine is shared)")
    ap.add_argument("--minimise", default=None, metavar="PROJECT", help="drop conventions of a failing project of --out")
    ap.add_argument("--kind", default=None, help="--minimise: the failing kind to keep (default: the worst)")
    ap.add_argument("--all-kinds", action="store_true", help="--minimise: keep every failing kind")
    ap.add_argument("--gate", action="store_true", help="compare with results/fuzz/latest.json (exit 1 on a fall)")
    ap.add_argument("--update", action="store_true", help="store the run as results/fuzz/latest.json when the gate holds")
    ap.add_argument("--stored", default=str(LATEST), help="the stored run the gate compares with")
    ap.add_argument("--matrix", action="store_true", help="print the matrix and exit")
    args = ap.parse_args(argv)
    if args.matrix:
        print(matrix_text())
        return 0
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="wenart_fuzz_"))
    if args.minimise:
        return minimise_project(args.minimise, out, kind=args.kind, all_kinds=args.all_kinds)
    names = [n.strip() for n in (args.conventions or "").split(",") if n.strip()] or None
    gate = bool(args.gate or args.update)
    stored = load_latest(Path(args.stored)) if gate else None
    if gate and stored and (stored.get("seed"), stored.get("count")) != (args.seed, args.count):
        print(f"gate: the stored run is seed {stored.get('seed')} count {stored.get('count')}, this run seed {args.seed} "
              f"count {args.count}: not comparable (the same seed and count draw the same projects)")
        return 2
    if gate and (names or args.base != "all"):
        print("gate: --conventions and --base change the projects; the gate compares the full matrix only")
        return 2
    t0 = time.monotonic()
    try:
        results = run(args.seed, args.count, out, base=args.base, names=names, jobs=args.jobs)
    except ValueError as exc:
        print(f"fuzz: {exc}")
        return 2
    seconds = time.monotonic() - t0
    from wenart.reading_check import truth as TR
    commit = TR.git_head()
    text = report(results, seed=args.seed, count=args.count, seconds=seconds, commit=commit, base=args.base)
    (out / "fuzz_report.md").write_text(text, encoding="utf-8")
    (out / "fuzz_results.json").write_text(json.dumps({"seed": args.seed, "count": args.count, "seconds": round(seconds, 1),
                                                       "commit": commit, "projects": results}, ensure_ascii=False,
                                                      indent=1) + "\n", encoding="utf-8")
    print(f"fuzz: {len(results)} projects in {seconds:.0f} s, mean {_mean([r['total'] for r in results]):.2f}, "
          f"{sum(_failing(r) for r in results)} failing, report {out / 'fuzz_report.md'}")
    slow = over_budget(results, seconds, args.count)
    if slow or gate:
        print("\n".join(slow) if slow else f"time: no project over {PROJECT_SECONDS:.0f} s, the run within its budget")
    bad = falls(stored, results) if gate else []
    if gate:
        if stored is None:
            print("gate: nothing stored yet (results/fuzz/latest.json)")
        print(("GATE: fell" if bad else "GATE: holds") + (" against commit " + str(stored.get("commit"))[:12] if stored else "")
              + ("\n  " + "\n  ".join(bad) if bad else ""))
    if args.update:
        if bad:
            print("fuzz: not stored, the gate fell")
        else:
            path = store(results, seed=args.seed, count=args.count, seconds=seconds, commit=commit, path=Path(args.stored))
            report_path = Path(args.stored).parent / f"{_dt.date.today().isoformat()}.md"
            report_path.write_text(text, encoding="utf-8")
            print(f"fuzz: stored {path} and {report_path}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
