"""``build``: items.json, truth.json, reading.json and images/ of the bake-off, deterministic and on the CPU.

What (round P0, phase 0 of docs/roadmap_structure.md): about 60 real and about 30 synthetic typed questions (the kinds
of ``schemas``) from

1. the projects the pre-flight stored as "fix before a pod run" (regions, storeys, stacking: Q1 to Q4 from the sheets
   readings of ``results/readings``);
2. the open findings of the vision loop (Q5 to Q9, a balanced sample over projects and causes);
3. the user's sparse revisions (``results/reading_truth``): labelled Q5, Q6, Q7 and Q9 items;
4. the seeded fuzz's failing projects with their exact truth (``wenart.read_bakeoff.synthetic``).

Nothing is sent anywhere; the DWG files are converted with LibreDWG as the pre-flight does (``wenart.ingest.dwg``) into
``<work>/dxf``. The same inputs give the same bytes (``items.json``, ``truth.json``, ``reading.json`` and every image).

What is committed (``results/read_bakeoff/p0``): ``items.json``, ``truth.json``, ``reading.json``, ``build_report.md`` and
``images/`` (every file of it is shown by an item). ``_work/`` (DXF conversions, the generated fuzz projects, the
thumbnails of the Q2 sheets) is never committed; ``images/`` is wiped at the start of a build, so a rebuild leaves nothing
stale. The pod never builds: it answers the committed items.
"""
from __future__ import annotations

import collections
import json
import shutil
from pathlib import Path
from typing import Optional

from wenart.read_bakeoff import builder as B
from wenart.read_bakeoff import readings as RD
from wenart.read_bakeoff import schemas as S
from wenart.read_bakeoff import selection as SEL

REPO_ROOT = Path(__file__).resolve().parents[2]
ITEMS, TRUTH, READING, REPORT = "items.json", "truth.json", "reading.json", "build_report.md"


def write_json(path: Path, data, sort_keys: bool = True) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=sort_keys) + "\n", encoding="utf-8")
    return path


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dxf_resolver(project: str, projects_dir: Path, work: Path, log=print):
    """``file name -> DXF path`` of one project: a DXF as it is, a DWG converted once with LibreDWG into
    ``<work>/dxf/<project>``; None when there is none or the converter fails (the pick is then skipped and listed)."""
    folder = Path(projects_dir) / project

    def resolve(file: Optional[str]):
        path = folder / file if file else None
        if path is None or not path.exists():
            found = sorted(folder.glob("*.dxf")) + sorted(folder.glob("*.dwg"))
            path = found[0] if found else None
        if path is None:
            return None
        if path.suffix.lower() == ".dxf":
            return path
        if path.suffix.lower() == ".dwg":
            from wenart.ingest import dwg
            try:
                conv = dwg.convert(path, Path(work) / "dxf" / project)
            except Exception as exc:                          # converter missing or failed: reported, not fatal
                log(f"  {project}: {path.name} not converted: {type(exc).__name__}: {str(exc)[:100]}")
                return None
            return conv.dxf_path
        return None
    return resolve


def load_reading(project: str, readings_dir: Path) -> Optional[RD.Reading]:
    b = Path(readings_dir) / f"{project}.json.gz"
    s = Path(readings_dir) / f"{project}.sheets.json.gz"
    if not (b.exists() and s.exists()):
        return None
    return RD.Reading(project, RD.load_json(b), RD.load_json(s))


# ------------------------------------------------------------------------------------------------------ the picks
def sheet_picks(readings: dict, fix: list) -> dict:
    """Q1 to Q4 picks of the fix projects: ``{kind: [(project, payload)]}`` (payload per kind in ``run_project``)."""
    q1, q2, q3, q4 = [], [], [], []
    for p in fix:
        r = readings.get(p)
        if r is None:
            continue
        sheets = r.sheets
        regions = {x["id"]: x for x in sheets.get("regions") or []}
        for reg in SEL.pick_regions_q1(sheets, SEL.Q1_PER_PROJECT):
            q1.append((p, reg["id"]))
        plans = [x for x in regions.values() if x.get("class") == "floor_plan" and x.get("box")]
        copies = {cp.get("region") for L in sheets.get("levels") or [] for cp in L.get("copies") or []}
        plans.sort(key=lambda x: (x["id"] not in copies, float(x.get("class_confidence") or 0.0), x["id"]))
        for reg in plans:
            if sum(1 for o in plans if o.get("sheet") == reg.get("sheet")) > 1:
                q2.append((p, reg["id"]))
                break
        pairs: list = []
        for sp in sheets.get("storey_splits") or []:
            lv = {L["id"]: L for L in sheets.get("levels") or []}
            ls = [lv[i] for i in sp.get("levels") or [] if i in lv]
            if len(ls) >= 2 and ls[0].get("base_region") in regions and ls[1].get("base_region") in regions:
                pairs.append((ls[0]["base_region"], ls[1]["base_region"], "storey split by marks"))
                c0, c1 = (ls[0].get("copies") or [{}])[0].get("region"), (ls[1].get("copies") or [{}])[0].get("region")
                if c0 in regions and c1 in regions:
                    pairs.append((c0, c1, "storey split by marks (the copy)"))
        for a, b, why in pairs:
            q3.append((p, (a, b, why)))
        lvls = sorted([L for L in sheets.get("levels") or [] if L.get("base_region") in regions],
                      key=lambda L: L.get("order", 0))
        best = None
        for lo, up in zip(lvls, lvls[1:]):
            w = B.registration_weakness(regions[up["base_region"]])
            if best is None or w > best[0]:
                best = (w, lo, up)
        if best:
            q4.append((p, (best[1]["base_region"], best[2]["base_region"], best[1]["id"], best[2]["id"])))
    return {S.Q1: SEL.balanced(q1, SEL.Q1_TOTAL, lambda c: c[0], first=fix),
            S.Q2: SEL.balanced(q2, SEL.Q2_TOTAL, lambda c: c[0], first=fix),
            S.Q3: SEL.balanced(q3, SEL.Q3_TOTAL, lambda c: c[0], first=fix),
            S.Q4: SEL.balanced(q4, SEL.Q4_TOTAL, lambda c: c[0], first=fix)}


def run_project(job: B.ProjectJob, picks: dict, log=print) -> None:
    """Render and record every pick of one project: ``picks`` ``{q1: [region ids], q2: [...], q3: [(a, b, why)], q4:
    [(lower, upper, lower level, upper level)], loop: [(kind, finding)], truth: [(kind, record)]}``."""
    regs = job.region_by_id()
    for rid in picks.get("q1", []):
        job.q1(regs[rid])
    for rid in picks.get("q2", []):
        job.q2(regs[rid])
    for a, b, why in picks.get("q3", []):
        job.q3(regs[a], regs[b], why)
    for lo, up, llv, ulv in picks.get("q4", []):
        job.q4(regs[lo], regs[up], llv, ulv)
    for kind, f in picks.get("loop", []):
        job.loop_item(kind, f)
    for kind, rec in picks.get("truth", []):
        job.truth_item(kind, rec)


def real_picks(readings: dict, fix: list, findings: list, truth_files: dict, log=print) -> dict:
    """All real picks by project (``{project: picks}``)."""
    sheet = sheet_picks(readings, fix)
    by_project: dict = collections.defaultdict(lambda: collections.defaultdict(list))
    for (p, rid) in sheet[S.Q1]:
        by_project[p]["q1"].append(rid)
    for (p, rid) in sheet[S.Q2]:
        by_project[p]["q2"].append(rid)
    for (p, pair) in sheet[S.Q3]:
        by_project[p]["q3"].append(pair)
    for (p, pair) in sheet[S.Q4]:
        by_project[p]["q4"].append(pair)
    have = set(readings)
    cands = SEL.loop_candidates(findings, allowed=have)
    tcands = SEL.truth_candidates(r for p, t in sorted(truth_files.items()) if p in have for r in SEL.truth_entries(t))
    # the projects: the fix projects and the truth's, then those with the most loop candidates, up to MAX_PROJECTS
    base = set(p for p in fix if p in have) | {r["project"] for v in tcands.values() for r in v}
    pool = collections.Counter(f["project"] for v in cands.values() for f in v if f["project"] not in base)
    keep = set(base)
    for p, _n in sorted(pool.items(), key=lambda kv: (-kv[1], kv[0])):
        if len(keep) >= SEL.MAX_PROJECTS:
            break
        keep.add(p)
    for kind, fs in cands.items():
        fs = [f for f in fs if f["project"] in keep and readings[f["project"]].frame(f["level"]) is not None]
        if kind in (S.Q6, S.Q7):                      # the ring goes on the element asked about, or the finding is dropped
            snapped = []
            for f in fs:
                place = B.snap_loop_place(kind, f, readings[f["project"]])
                if place is not None:
                    snapped.append(dict(f, place=place))
            fs = snapped
        pick = SEL.balanced(fs, SEL.LOOP_PER_KIND, lambda f: f["project"], first=fix, key=lambda f: f["id"])
        for f in pick:
            by_project[f["project"]]["loop"].append((kind, f))
    for kind, rs in tcands.items():
        rs = [r for r in rs if readings[r["project"]].frame(r["level"]) is not None]
        pick = SEL.balanced(rs, SEL.TRUTH_PER_KIND, lambda r: r["project"], first=fix, key=lambda r: str(r["entry"].get("id")))
        for r in pick:
            by_project[r["project"]]["truth"].append((kind, r))
    return {p: dict(v) for p, v in by_project.items()}


def counts_of(items: B.Items) -> dict:
    out: dict = {}
    for k in S.KINDS:
        its = [i for i in items.items.values() if i["kind"] == k]
        out[k] = {"items": len(its),
                  "labelled": sum(1 for i in its if (items.truth.get(i["id"]) or {}).get("truth")
                                  or (items.truth.get(i["id"]) or {}).get("truth_not")),
                  "by_source": dict(sorted(collections.Counter(i["source"] for i in its).items()))}
    return out


def report_text(items: B.Items) -> str:
    c = counts_of(items)
    lines = ["# Reading bake-off: build report", "",
             "| kind | items | labelled | by source |", "|---|---|---|---|"]
    for k in S.KINDS:
        lines.append(f"| {S.KIND_NUMBER[k]} {k} | {c[k]['items']} | {c[k]['labelled']} | "
                     f"{', '.join(f'{s} {n}' for s, n in c[k]['by_source'].items()) or '-'} |")
    tot = sum(v["items"] for v in c.values())
    lab = sum(v["labelled"] for v in c.values())
    src = collections.Counter(i["source"] for i in items.items.values())
    lines += ["", f"Total {tot} items, {lab} labelled; by source: " + ", ".join(f"{s} {n}" for s, n in sorted(src.items())) + ".",
              "", "Labelled = a truth value or a forbidden value exists (an accuracy is scored). Q4 has none: it carries an "
              "anchor check against the drawing's own texts and block names, reported apart. The same synthetic element "
              "under several drawing conventions is one item.", "", f"Skipped picks: {len(items.skipped)}"]
    for s in items.skipped:
        lines.append(f"- {json.dumps(s, ensure_ascii=False, sort_keys=True)}")
    return "\n".join(lines) + "\n"


def build(out: Path, *, root: Path = REPO_ROOT, readings_dir: Optional[Path] = None, projects_dir: Optional[Path] = None,
          preflight: Optional[Path] = None, loop_findings: Optional[Path] = None, truth_dir: Optional[Path] = None,
          work: Optional[Path] = None, only: Optional[list] = None, synthetic: bool = True, fuzz_latest: Optional[Path] = None,
          fuzz_seed: int = 20261207, fuzz_items: int = 30, log=print) -> dict:
    """Make the item set in ``out``; returns the counts per kind (``counts_of``)."""
    out = Path(out)
    root = Path(root)
    readings_dir = Path(readings_dir or root / "results" / "readings")
    projects_dir = Path(projects_dir or root / "projects")
    preflight = Path(preflight or root / "results" / "preflight" / "latest.md")
    loop_findings = Path(loop_findings or root / "results" / "loop" / "2026-12-06" / "findings.json")
    truth_dir = Path(truth_dir or root / "results" / "reading_truth")
    work = Path(work or out / "_work")
    out.mkdir(parents=True, exist_ok=True)
    (out / ".gitignore").write_text("_work/\n", encoding="utf-8")
    if (out / "images").exists():
        shutil.rmtree(out / "images")
    items = B.Items()

    fix = SEL.fix_projects(preflight) if preflight.exists() else []
    findings = read_json(loop_findings)["findings"] if loop_findings.exists() else []
    truth_files = {}
    for f in sorted(truth_dir.glob("*.json")) if truth_dir.exists() else []:
        t = read_json(f)
        if t.get("source") == "user_corrections":
            truth_files[t.get("project") or f.stem] = t
    names = sorted({p.name.split(".")[0] for p in readings_dir.glob("*.json.gz")}) if readings_dir.exists() else []
    readings = {}
    for p in names:
        if only and p not in only:
            continue
        r = load_reading(p, readings_dir)
        if r is not None and (projects_dir / p).exists():
            readings[p] = r
    log(f"fix projects: {', '.join(fix) or '-'}; readings loaded: {len(readings)}")
    picks = real_picks(readings, [p for p in fix if p in readings], findings, truth_files, log)
    for p in sorted(picks):
        n = sum(len(v) for v in picks[p].values())
        log(f"{p}: {n} picks")
        job = B.ProjectJob(items, out, readings[p], dxf_resolver(p, projects_dir, work, log), log, work=work)
        try:
            run_project(job, picks[p], log)
        finally:
            job.docs.clear()
    if synthetic:
        from wenart.read_bakeoff import synthetic as SY
        SY.make_items(items, out, work=work, seed=fuzz_seed, n_items=fuzz_items, latest=fuzz_latest or
                      root / "results" / "fuzz" / "latest.json", log=log)
    write_json(out / ITEMS, {"version": 1, "items": items.sorted_items()}, sort_keys=False)   # the schemas keep their property order
    write_json(out / TRUTH, items.truth)
    write_json(out / READING, items.reading)
    (out / REPORT).write_text(report_text(items), encoding="utf-8")
    c = counts_of(items)
    log(report_text(items))
    return c
