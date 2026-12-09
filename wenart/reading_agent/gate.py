"""``reading_agent gate --work W``: what the reasoning reader's accepted decisions did to each project (round R1, item 7).

    python -m wenart.reading_agent gate --work W [--projects a,b] [--round n] [--loop-dir D] [--out F]

``W`` holds, per project, the packet (``W/<p>/``: ``draft.json``, ``reading/``) and the rounds (``W/<p>/round<n>/apply/``: ``apply.json``
and the pinned re-run ``rerun/``, written by ``apply``). For every project with an applied round the gate measures, on CPU, with
the pipeline's own code:

| number | before | after | how |
|---|---|---|---|
| loop findings | the open findings of the project in the latest ``results/loop/<date>/findings.json`` | those still open | ``loop.stale_check``: a finding the new reading's facts contradict, and the packet's reading's did not, is ``stale`` (the loop's own refresh logic) |
| phase-2 target | | | yes when the loop's open findings fall by more than half (not measured without open findings) |
| self-check findings | the ``reading_check.json`` of the UNPINNED re-run at the same code (``<project>/unpinned/``; the packet's reading may be of older code) | the pinned re-run's ``reading_check.json`` (missing: not measured) | gone and new findings by check, level, rule and element ids; new critical or major ones fall |
| decisions changed | | | the accepted decisions, those that change the draft, and what the pipeline did with each (applied, confirmed, recorded, failed, not_found) |
| corrections of the user | the truth's score of the packet's reading | of the re-run | ``score.score_project`` on both: an entry satisfied before and not after, or a synthetic total that fell by more than ``GATE_PROJECT_DROP``, falls |

A project ``holds`` when no new critical or major self-check finding appears and no correction of the user is lost; otherwise it
``falls`` with the reasons (a worse building status counts: ``ok`` -> ``needs_review``). The gate writes ``gate.md`` (a table) and ``gate.json`` and returns a non-zero status when a project falls.
It never stores a baseline and never edits a reading.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from wenart.reading_agent.source import read_json, read_json_or_none, write_json

GATE_NAME = "gate.json"
SEVERE = ("critical", "major")
STATUS_RANK = {"ok": 0, "needs_review": 1}          # the building's status: a higher rank is worse
OFF_RULE = "p2_agent_reading"


def sha256_of(path: Path) -> Optional[str]:
    import hashlib

    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def rounds_of(folder: Path) -> list:
    out = []
    for d in sorted(Path(folder).glob("round*")):
        if d.name[5:].isdigit() and (d / "apply" / "apply.json").is_file():
            out.append(int(d.name[5:]))
    return sorted(out)


def _fkey(f: dict) -> tuple:
    return (f.get("check"), f.get("level") or f.get("level_id"), f.get("rule"), tuple(sorted(str(x) for x in f.get("element_ids") or [])))


def _self_check(before: dict, rerun: Path) -> dict:
    from wenart.reading_agent import draft as DR

    after_doc = read_json_or_none(rerun / "reading_check" / "reading_check.json")
    after = {"verdict": (after_doc or {}).get("verdict"), "counts": (after_doc or {}).get("counts") or {},
             "findings": DR.check_rows(after_doc, 10 ** 6) if after_doc else []}
    b = {_fkey(f): f for f in (before or {}).get("findings") or []}
    a = {_fkey(f): f for f in after["findings"]}
    new = [a[k] for k in a if k not in b]
    gone = [b[k] for k in b if k not in a]
    return {"before": {"verdict": (before or {}).get("verdict"), "counts": (before or {}).get("counts") or {},
                       "findings": len((before or {}).get("findings") or [])},
            "after": {"verdict": after["verdict"], "counts": after["counts"], "findings": len(after["findings"])},
            "gone": [{k: f.get(k) for k in ("id", "check", "severity", "level", "message")} for f in gone],
            "new": [{k: f.get(k) for k in ("id", "check", "severity", "level", "message")} for f in new],
            "new_severe": [f.get("id") or f.get("check") for f in new if f.get("severity") in SEVERE and not f.get("advisory")],
            "evaluated": after_doc is not None}


def _facts(folder: Path) -> dict:
    from wenart.reading_check import critic_checks as CC

    b = read_json_or_none(folder / "building.json") or {}
    sh = read_json_or_none(folder / "sheets.json") or {}
    levels = {x["id"] for x in b.get("levels") or [] if x.get("id")}
    return CC.facts_for_levels(folder, b, sh, levels, read_pages=False)[0]


def _loop(project: str, before_dir: Path, after_dir: Path, loop_dir: Optional[Path]) -> dict:
    """The loop's open findings of the project before and after (``loop.stale_check`` against the facts of both readings)."""
    from wenart.reading_agent import draft as DR
    from wenart.reading_check import loop as LP

    found, date, _ = DR.latest_loop_findings(project, loop_dir)
    opened = [f for f in found if (f.get("status") or "open") == "open" and f.get("check") != "judge"]
    out = {"evaluated": False, "date": date, "open_before": len(opened), "open_after": len(opened), "stale": [], "note": None}
    if not opened:
        out["evaluated"] = True
        out["note"] = "no open loop finding of this project" if date else "no loop findings file"
        return out
    try:
        fb, fa = _facts(before_dir), _facts(after_dir)
    except Exception as exc:  # noqa: BLE001 - facts of a reading that cannot be built say nothing
        out["note"] = f"facts not built: {type(exc).__name__}: {str(exc)[:120]}"
        return out
    out["evaluated"] = True
    for f in opened:
        lv = f.get("level")
        if LP.stale_check(f, fb.get(lv)) is not None:
            continue                                                        # the packet's reading already contradicted it
        why = LP.stale_check(f, fa.get(lv))
        if why:
            out["stale"].append({"id": f.get("id"), "level": lv, "kind": f.get("kind"), "reason": why})
    out["open_after"] = len(opened) - len(out["stale"])
    return out


def _score(project: str, folder: Path, tmp: Path, name: str, truth_dir: Optional[Path]) -> Optional[dict]:
    """The truth's score of one reading (a copy of its ``building.json`` in a scratch work folder, so no reading folder is written)."""
    from wenart.reading_check import score as SC

    work = tmp / name
    dst = work / project
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(folder / "building.json", dst / "building.json")
    for extra in ("sheets.json", "reading_check/commit.txt"):
        if (folder / extra).is_file():
            (dst / extra).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / extra, dst / extra)
    kw = {"truth_dir": truth_dir} if truth_dir else {}
    try:
        res = SC.score_project(project, work, **kw)
    except FileNotFoundError:
        return None
    res["_truth_kind"] = "sparse" if res.get("sparse") else "synthetic"
    return res


def _truth(project: str, before_dir: Path, after_dir: Path, tmp: Path, truth_dir: Optional[Path]) -> dict:
    from wenart.reading_check import score as SC

    out = {"measured": False, "before": None, "after": None, "lost": [], "note": None}
    try:
        b = _score(project, before_dir, tmp, "before", truth_dir)
        a = _score(project, after_dir, tmp, "after", truth_dir) if b is not None else None
    except Exception as exc:  # noqa: BLE001 - one project that cannot be scored never stops the gate
        out["note"] = f"not scored: {type(exc).__name__}: {str(exc)[:120]}"
        return out
    if b is None or a is None:
        out["note"] = "no truth file for this project: its corrections are not measured"
        return out
    out.update(measured=b.get("total") is not None, before=b.get("total"), after=a.get("total"), kind=a.get("_truth_kind"))
    if b.get("sparse"):
        out["lost"] = SC._lost(b, a)
        out["unsatisfied_after"] = a.get("unsatisfied") or []
    elif b.get("total") is not None and a.get("total") is not None and a["total"] < b["total"] - SC.GATE_PROJECT_DROP:
        out["lost"] = [f"total {b['total']} -> {a['total']} (more than {SC.GATE_PROJECT_DROP})"]
    return out


def _code_of(folder: Path) -> Optional[str]:
    return (read_json_or_none(Path(folder) / "sheets.json") or {}).get("code_commit")


def unpinned_reading(folder: Path, project: str, rerun: Path, projects_dir: Optional[Path] = None) -> tuple:
    """The "before" of the gate: the ingest of the project WITHOUT the agent's decisions, at the same code as the pinned re-run
    (``<project>/unpinned/`` or ``unpinned_run/``, reused only while its commit equals the re-run's; the packet's reading may be of
    older code, so its numbers would mix the code's change with the agent's). Returns ``(folder, how)``; raises ``ValueError`` when no
    baseline of the re-run's code exists (the gate then says "not measured")."""
    want = _code_of(rerun)
    if not want:
        raise ValueError("the pinned re-run does not say which code made it (no code_commit in its sheets.json): a baseline cannot be "
                         "matched to it")
    for name in ("unpinned", "unpinned_run"):
        d = Path(folder) / name
        if (d / "building.json").is_file() and _code_of(d) == want:
            return d, "kept"
    dest = Path(folder) / "unpinned"
    if dest.is_symlink() or (dest / "building.json").is_file():
        dest = Path(folder) / "unpinned_run"                                  # never overwrite a baseline somebody else made
    import os

    from wenart.ingest import pipeline as PL

    old = os.environ.get("WENART_RULES_OFF")
    os.environ["WENART_RULES_OFF"] = ",".join(x for x in (old, OFF_RULE) if x)
    try:
        PL.run_project((Path(projects_dir) if projects_dir else Path("projects")) / project, dest, no_ai=True)
    finally:
        if old is None:
            os.environ.pop("WENART_RULES_OFF", None)
        else:
            os.environ["WENART_RULES_OFF"] = old
    if _code_of(dest) != want:
        raise ValueError(f"the baseline ran at commit {_code_of(dest)}, the pinned re-run at {want}: the two are not of the same code")
    return dest, "run"


def _status(folder: Path) -> Optional[str]:
    return (read_json_or_none(Path(folder) / "building.json") or {}).get("status")


def gate_project(work: Path, project: str, round_n: Optional[int] = None, loop_dir: Optional[Path] = None,
                 truth_dir: Optional[Path] = None, tmp: Optional[Path] = None, projects_dir: Optional[Path] = None) -> dict:
    folder = Path(work) / project
    rounds = rounds_of(folder)
    if not rounds:
        return {"project": project, "holds": None, "why": ["no applied round (run `apply` first)"]}
    n = round_n or rounds[-1]
    rdir = folder / f"round{n}" / "apply"
    res = read_json_or_none(rdir / "apply.json") or {}
    row = {"project": project, "round": n, "model": res.get("model"), "counts": res.get("counts") or {}, "why": []}
    rr = res.get("rerun")
    if not rr:
        row.update(holds=None, why=["the stages were not run again (no accepted decision, or --no-rerun)"])
        return row
    rerun = rdir / "rerun"
    row["decisions"] = {"accepted": row["counts"].get("accepted"), "changes_draft": row["counts"].get("changes_draft"),
                        "outcomes": rr.get("counts") or {}}
    if not (rerun / "reading_check" / "reading_check.json").is_file():
        row.update(holds=None, why=["the re-run wrote no reading_check.json: its self-check is not measured, so the round is not judged"])
        return row
    try:
        before, how = unpinned_reading(folder, project, rerun, projects_dir)
    except Exception as exc:  # noqa: BLE001 - no baseline, no judgement
        row.update(holds=None, why=[f"the unpinned baseline could not be made: {type(exc).__name__}: {str(exc)[:160]}"])
        return row
    row["baseline"] = {"folder": before.as_posix(), "how": how, "code": _code_of(before), "rerun_code": _code_of(rerun)}
    before_check = read_json_or_none(before / "reading_check" / "reading_check.json")
    if before_check is None:
        row.update(holds=None, why=["the unpinned baseline wrote no reading_check.json: nothing to compare the self-check with"])
        return row
    from wenart.reading_agent import draft as DR

    row["self_check"] = _self_check({"verdict": before_check.get("verdict"), "counts": before_check.get("counts"),
                                     "findings": DR.check_rows(before_check, 10 ** 6)}, rerun)
    with tempfile.TemporaryDirectory(prefix="reading_gate_") as t:
        t = Path(tmp or t)
        row["loop"] = _loop(project, before, rerun, loop_dir)
        row["truth"] = _truth(project, before, rerun, t, truth_dir)
    sb, sa = _status(before), _status(rerun)
    row["building_status"] = {"before": sb, "after": sa, "worse": STATUS_RANK.get(sa, 0) > STATUS_RANK.get(sb, 0)}
    lp = row["loop"]
    row["loop"]["target_met"] = (lp["open_after"] < lp["open_before"] / 2.0) if lp.get("evaluated") and lp.get("open_before") else None
    if row["building_status"]["worse"]:
        row["why"].append(f"the building status is worse: {sb} -> {sa}")
    if row["self_check"]["new_severe"]:
        row["why"].append("new critical or major self-check finding(s): " + ", ".join(map(str, row["self_check"]["new_severe"])))
    if row["truth"]["lost"]:
        row["why"].append("a correction of the user no longer holds: " + "; ".join(row["truth"]["lost"]))
    row["holds"] = not row["why"]
    row["accepted_sha256"] = sha256_of(rdir / "accepted.json")
    return row


def gate(work, projects: Optional[list] = None, round_n: Optional[int] = None, loop_dir=None, truth_dir=None, out=None,
         projects_dir=None) -> dict:
    work = Path(work)
    names = projects or sorted(p.name for p in work.glob("*") if (p / "packet.json").is_file())
    rows = [gate_project(work, p, round_n, Path(loop_dir) if loop_dir else None, Path(truth_dir) if truth_dir else None,
                         projects_dir=Path(projects_dir) if projects_dir else None) for p in names]
    doc = {"version": 1, "work": work.as_posix(), "projects": rows,
           "falls": [r["project"] for r in rows if r.get("holds") is False],
           "holds": [r["project"] for r in rows if r.get("holds")], "not_measured": [r["project"] for r in rows if r.get("holds") is None]}
    for r in rows:
        if r.get("round"):
            write_json(work / r["project"] / f"round{r['round']}" / GATE_NAME, r)       # what ``apply.publish`` reads
    dest = Path(out) if out else work
    dest.mkdir(parents=True, exist_ok=True)
    write_json(dest / GATE_NAME, doc)
    (dest / "gate.md").write_text(table_md(doc), encoding="utf-8")
    return doc


def _counts(c: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in (c or {}).items() if v) or "none"


def table_md(doc: dict) -> str:
    lines = ["# Reading agent gate", "",
             "| project | round | accepted | changes draft | outcomes | loop open before -> after | phase-2 target (loop open findings fall by "
             "more than half) | self-check findings before -> after (new / gone) | building status | user corrections before -> after | "
             "verdict |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in doc["projects"]:
        if r.get("holds") is None:
            lines.append(f"| {r['project']} | | | | | | | | | | not measured: {'; '.join(r['why'])} |")
            continue
        d, sc, lp, tr = r["decisions"], r["self_check"], r["loop"], r["truth"]
        loop = f"{lp['open_before']} -> {lp['open_after']}" + (f" ({len(lp['stale'])} stale)" if lp["stale"] else "") \
            if lp["evaluated"] else f"not evaluated ({lp.get('note')})"
        truth = f"{tr['before']} -> {tr['after']}" + (f"; lost {', '.join(tr['lost'])}" if tr["lost"] else "") if tr["measured"] \
            else f"not measured ({tr.get('note')})"
        met = {True: "yes", False: "no", None: "not measured"}[lp.get("target_met")]
        bs = r.get("building_status") or {}
        lines.append(f"| {r['project']} | {r['round']} | {d['accepted']} | {d['changes_draft']} | {_counts(d['outcomes'])} | {loop} | {met} | "
                     f"{sc['before']['findings']} -> {sc['after']['findings']} ({len(sc['new'])} / {len(sc['gone'])}) | "
                     f"{bs.get('before')} -> {bs.get('after')} | {truth} | "
                     f"{'holds' if r['holds'] else 'FALLS: ' + '; '.join(r['why'])} |")
    lines += ["", f"holds: {', '.join(doc['holds']) or 'none'}; falls: {', '.join(doc['falls']) or 'none'}; "
                  f"not measured: {', '.join(doc['not_measured']) or 'none'}", ""]
    return "\n".join(lines)
