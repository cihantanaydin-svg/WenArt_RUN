"""Round A2 (4 Dec 2026): the training of the stroke-role verifier (``generic.stroke_learn``) from the real projects'
own layer names (user: "train the rules on real layer names").

What: two steps, both deterministic.

1. ``table``: per real project with named layers and per floor-plan region of its reading (``sheets.json``), the
   candidates the detectors make with every layer name stripped (blocks kept): round A's motifs (decided or not), the
   relaxed generators and the block vote (``stroke_learn``); each with its features and, per member stroke, the label
   its own layer name gives (``stroke_learn.label_of``) and its length. One JSON per project.
2. ``train``: per proposed role (window, stair, sanitary, furniture, door) a binary logistic model (the Milestone 14
   ranker's ``fit_binary``) on the candidates proposing it (label: their members' majority name role is that role),
   rows thinned per project, generator and role (``ROW_CAP``); evaluation by nested leave-one-project-out (the threshold
   of each held-out project chosen on the other projects alone, by an inner leave-one-project-out, as the lowest
   probability whose stroke precision is ``TARGET`` with ``MIN_CORRECT`` right strokes) and leave-one-group-out (the
   projects of one building, ``ranker.PROJECT_GROUPS``, and of one office, ``OFFICE_GROUPS``, held out together). The
   committed model (``models/stroke_role.json``, its table ``stroke_role_table.json.gz``) is refitted on every row; its
   ``on`` list names the roles whose leave-one-project-out precision reached ``TARGET`` and that the round switched on
   (none on 4 Dec 2026).

The synthetic projects and the bench (our own generator) never enter a table: test data only.

``python -m wenart.reading_check.stroke_role_train table --reg <readings> --out <dir> <project> ...``
``python -m wenart.reading_check.stroke_role_train train --tab <dir> [--write <models dir>] [--on window,...]``
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import gzip
import json
import math
import os
import time
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402

ROLES = ("window", "stair", "sanitary", "furniture", "door")
TARGET = 0.90                 # stroke precision a role's threshold must reach on the training folds
MIN_CORRECT = 20              # ... with at least this many right strokes
ROW_CAP = 400                 # rows per (project, generator, role) kept by stride
ITERATIONS = 15
L2 = 1.0
# offices by their layer vocabulary (Jaccard of the folded layer-name sets >= .3, measured on 4 Dec 2026), held out
# together in the leave-one-group-out evaluation (a project of one office shares its conventions)
OFFICE_GROUPS = (("real06", "real07", "real09", "real10", "real11", "real14"),
                 ("real16", "real17", "real19", "real20", "real21"))


# --------------------------------------------------------------------------------------------------- the table
def _pages(reg: Path, proj: str):
    d = reg / proj
    sheets = json.loads((d / "sheets.json").read_text(encoding="utf-8"))
    dxfs = {x.stem.lower(): x for x in (d / "converted").glob("*.dxf")} if (d / "converted").is_dir() else {}
    for r in sheets.get("regions") or []:
        if r.get("class") != "floor_plan" or r.get("use") == "ignored":
            continue
        path = dxfs.get(Path(str(r.get("file") or "")).stem.lower())
        if path is not None:
            yield r, path


def _length(st, unit: float) -> float:
    if st.arc is not None:
        a = st.arc
        sw = (float(a.get("end_deg", 0)) - float(a.get("start_deg", 0))) % 360.0 or 360.0
        return float(a["radius"]) * unit * math.radians(sw)
    pts = list(st.pts) + ([st.pts[0]] if st.closed and len(st.pts) > 2 else [])
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:])) * unit


def page_rows(page, unit: float) -> tuple:
    """``(rows, totals, totals_m, dropped)`` of one page: the candidates on the page stripped of its layer names."""
    from wenart.ingest.generic import stroke_learn as SL
    from wenart.ingest.generic import stroke_roles as SR

    sts = page.strokes
    labs = [SL.label_of(st.layer) for st in sts]
    lens = [round(_length(st, unit), 4) for st in sts]
    strip = [dataclasses.replace(st, layer="0") for st in sts]
    mask = [True] * len(sts)
    view = SR._View(strip, float(unit), mask, time.monotonic() + 600)
    _roles, _poche, recs = SR._detect(view, strip, mask, float(unit), audit=True)
    ctx = SL.PageContext(view, page)
    cands = SL.motif_candidates(recs) + [c for c in SL.block_candidates(view, ctx, mask) if not c.get("skipped")] + \
        SL.extra_candidates(view, ctx, mask, recs)
    rows = []
    for c in cands:
        f = SL.group_features(ctx, c["idx"], c["role"], c.get("rec"), c["source"])
        rows.append({"role": c["role"], "source": c["source"], "gen": c.get("gen") or c["source"],
                     "decided": bool(c["rec"].get("role")) if c.get("rec") else None,
                     "features": {k: round(float(v), 5) for k, v in f.items()},
                     "members": [[i, labs[i][0], lens[i]] for i in c["idx"]]})
    totals, totals_m = collections.Counter(), collections.Counter()
    for (lab, _w), L in zip(labs, lens):
        if lab:
            totals[lab] += 1
            totals_m[lab] += L
    dropped = collections.Counter(f"{st.layer}|{w}" for st, (lab, w) in zip(sts, labs) if lab is None and w != "silent")
    return rows, dict(totals), {k: round(v, 3) for k, v in totals_m.items()}, dropped


def build_table(reg: Path, projects: list, out: Path) -> None:
    from wenart.ingest import dxf_generic as DG

    out.mkdir(parents=True, exist_ok=True)
    for proj in projects:
        res = {"project": proj, "pages": [], "dropped": collections.Counter()}
        for r, path in _pages(reg, proj):
            page = DG.read_page(path, r.get("file"), region_box=tuple(r["box"]),
                                units_to_m_override=r.get("metres_per_unit"))
            if not page.units_to_m or not page.strokes:
                continue
            rows, totals, totals_m, dropped = page_rows(page, page.units_to_m)
            res["pages"].append({"page": r["id"], "strokes": len(page.strokes), "totals": totals,
                                 "totals_m": totals_m, "rows": rows})
            res["dropped"].update(dropped)
        res["dropped"] = dict(res["dropped"].most_common(40))
        (out / f"{proj}.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        print(proj, len(res["pages"]), sum(len(p["rows"]) for p in res["pages"]), flush=True)


# --------------------------------------------------------------------------------------------------- training
def _cls(label):
    return None if label is None else label.split(":")[0]


def fold_of(project: str) -> str:
    from wenart.reading_check import ranker as RK
    return RK.group_of(project)


def group_of(project: str) -> str:
    for g in OFFICE_GROUPS:
        if project in g:
            return "+".join(g)
    return fold_of(project)


def load(tab: Path) -> tuple:
    """``(rows, totals, projects)``: every candidate row (its project, page, majority label), the labelled strokes per
    class and the projects with a page."""
    from wenart.ingest.generic import stroke_learn as SL

    rows, totals = [], collections.Counter()
    projects = set()
    for f in sorted(Path(tab).glob("real*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for pg in d["pages"]:
            projects.add(d["project"])
            for k, v in pg["totals"].items():
                totals[_cls(k)] += v
            for r in pg["rows"]:
                SL.derived_features(r["features"])
                r["project"] = d["project"]
                r["page"] = pg["page"]
                labs = collections.Counter(_cls(m[1]) for m in r["members"] if m[1])
                r["label"] = labs.most_common(1)[0][0] if labs else None
                rows.append(r)
    return rows, totals, sorted(projects)


def thin(rows: list, cap: int = ROW_CAP) -> list:
    by = collections.defaultdict(list)
    for r in rows:
        by[(r["project"], r["gen"], r["role"])].append(r)
    out = []
    for k in sorted(by):
        lst = by[k]
        if len(lst) > cap:
            stride = len(lst) / cap
            lst = [lst[int(i * stride)] for i in range(cap)]
        out.extend(lst)
    return out


def stroke_precision(rows: list, accepted: dict, role: str) -> tuple:
    """``(right, given)`` labelled strokes of the accepted candidates (each stroke once)."""
    seen = set()
    right = given = 0
    for k, r in enumerate(rows):
        if k not in accepted:
            continue
        for m in r["members"]:
            key = (r["project"], r["page"], m[0])
            c = _cls(m[1])
            if key in seen or c is None:
                continue
            seen.add(key)
            given += 1
            right += c == role
    return right, given


def train_role(rows: list, role: str, *, iterations: int = ITERATIONS, l2: float = L2, cap: int = ROW_CAP):
    """The model of one role and its evaluation (``None`` without a positive row)."""
    from wenart.reading_check import ranker as RK

    rc = [r for r in rows if r["source"] in ("motif", "gen") and r["role"] == role]
    tr = thin([r for r in rc if r["label"] is not None], cap)
    if not tr or not any(r["label"] == role for r in tr):
        return None
    names = RK.feature_names(tr)
    X = np.round(RK.design(tr, names), 6)            # the committed table's precision: the model refits bit for bit
    y = np.array([1.0 if r["label"] == role else 0.0 for r in tr])
    w = np.ones(len(tr))
    Xc = RK.design(rc, names)
    units = {"lopo": (np.array([fold_of(r["project"]) for r in tr]), np.array([fold_of(r["project"]) for r in rc])),
             "logo": (np.array([group_of(r["project"]) for r in tr]), np.array([group_of(r["project"]) for r in rc]))}

    def fit(mask):
        Xm = X[mask]
        mean = Xm.mean(axis=0)
        std = np.where(Xm.std(axis=0) < 1e-12, 1.0, Xm.std(axis=0))
        coef, b0 = RK.fit_binary((Xm - mean) / std, y[mask], w[mask], l2=l2, iterations=iterations)
        return mean, std, coef, b0

    def prob(m, idx):
        mean, std, coef, b0 = m
        return 1.0 / (1.0 + np.exp(-np.clip(((Xc[idx] - mean) / std) @ coef + b0, -35, 35)))

    def choose(oof: dict):
        best, seen, right, given = None, set(), 0, 0
        for s, k in sorted(((s, k) for k, s in oof.items()), reverse=True):
            r = rc[k]
            for m in r["members"]:
                key = (r["project"], r["page"], m[0])
                c = _cls(m[1])
                if key in seen or c is None:
                    continue
                seen.add(key)
                given += 1
                right += c == role
            if given and right / given >= TARGET and right >= MIN_CORRECT:
                best = s
        return best

    def out_of_fold(u_tr, u_rc, keep):
        oof = {}
        for q in sorted(set(u_tr[keep])):
            m2 = keep & (u_tr != q)
            if not y[m2].any():
                continue
            ids = np.where(u_rc == q)[0]
            for k, pr in zip(ids, prob(fit(m2), ids)):
                oof[int(k)] = float(pr)
        return oof

    metrics = {}
    for name, (u_tr, u_rc) in units.items():
        accepted = {}
        for unit in sorted(set(u_rc)):
            trn = u_tr != unit
            if not trn.any() or not y[trn].any():
                continue
            thr = choose(out_of_fold(u_tr, u_rc, trn))
            if thr is None:
                continue
            ids = np.where(u_rc == unit)[0]
            for k, pr in zip(ids, prob(fit(trn), ids)):
                if pr >= thr:
                    accepted[int(k)] = role
        right, given = stroke_precision(rc, accepted, role)
        metrics[name] = {"precision": right / given if given else None, "correct": int(right), "assigned": int(given)}
    thr = choose(out_of_fold(units["lopo"][0], units["lopo"][1], np.ones(len(tr), dtype=bool)))
    mean, std, coef, b0 = fit(np.ones(len(tr), dtype=bool))
    model = {"features": names, "mean": [round(float(v), RK.ROUND) for v in mean],
             "std": [round(float(v), RK.ROUND) for v in std], "coef": [round(float(v), RK.ROUND) for v in coef],
             "intercept": round(float(b0), RK.ROUND), "threshold": None if thr is None else round(float(thr), 6),
             "rows": len(tr), "positives": int(y.sum()), "lopo": metrics["lopo"], "logo": metrics["logo"]}
    table = {"rows": [[round(float(v), 6) for v in row] for row in X.tolist()], "labels": [int(v) for v in y],
             "projects": [r["project"] for r in tr], "gens": [r["gen"] for r in tr], "features": names}
    return model, table


def passes(m: dict) -> bool:
    """A role may go on only when its precision reaches ``TARGET`` with ``MIN_CORRECT`` right strokes both
    leave-one-project-out and leave-one-group-out (a building or an office held out: a model right only on its own
    office's conventions is not right on a future drawing)."""
    return m.get("threshold") is not None and all(
        (m.get(k) or {}).get("precision") is not None and m[k]["precision"] >= TARGET and m[k]["correct"] >= MIN_CORRECT
        for k in ("lopo", "logo"))


def train(tab: Path, on=(), *, iterations: int = ITERATIONS, l2: float = L2, cap: int = ROW_CAP) -> tuple:
    rows, _totals, projects = load(tab)
    models, tables = {}, {}
    for role in ROLES:
        got = train_role(rows, role, iterations=iterations, l2=l2, cap=cap)
        if got is not None:
            models[role], tables[role] = got
    refused = [r for r in on if r not in models or not passes(models[r])]
    if refused:
        print(f"refused to switch on (leave-one-project-out and leave-one-group-out precision {TARGET} not both "
              f"reached): {', '.join(refused)}")
    on = [r for r in on if r not in refused]
    model = {"kind": "stroke_role", "form": "binary per role", "roles": models, "on": list(on), "l2": l2,
             "iterations": iterations, "target_precision": TARGET, "min_correct": MIN_CORRECT, "row_cap": cap,
             "merged_fixtures": False, "trained_on": projects}
    return model, {"kind": "stroke_role", "roles": tables}


def write(model: dict, table: dict, models_dir: Path) -> None:
    from wenart.reading_check import ranker as RK

    models_dir.mkdir(parents=True, exist_ok=True)
    (models_dir / "stroke_role.json").write_text(json.dumps(model, ensure_ascii=False, indent=1) + "\n",
                                                 encoding="utf-8")
    with gzip.GzipFile(models_dir / "stroke_role_table.json.gz", "wb", mtime=0) as fh:
        fh.write((json.dumps(table, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
    RK.reset_models()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wenart.reading_check.stroke_role_train")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("table")
    t.add_argument("--reg", required=True, type=Path, help="the readings (one folder per project with sheets.json)")
    t.add_argument("--out", required=True, type=Path)
    t.add_argument("projects", nargs="+")
    r = sub.add_parser("train")
    r.add_argument("--tab", required=True, type=Path)
    r.add_argument("--write", type=Path, default=None)
    r.add_argument("--on", default="")
    args = ap.parse_args(argv)
    if args.cmd == "table":
        build_table(args.reg, args.projects, args.out)
        return 0
    on = [x for x in args.on.split(",") if x]
    model, table = train(args.tab, on)
    for role, m in model["roles"].items():
        print(f"{role}: threshold {m['threshold']}, leave-one-project-out {m['lopo']}, leave-one-group-out {m['logo']}")
    if args.write:
        write(model, table, args.write)
        print("written", args.write)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
