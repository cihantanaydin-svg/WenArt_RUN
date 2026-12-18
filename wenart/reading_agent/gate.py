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
| decisions changed | | | the accepted decisions, those that change the draft, and what the pipeline did with each (applied, confirmed, recorded, failed, not_found); `carried n` counts the edits a decision made on the levels that copy its level (round S19), with the levels each decision reached |
| published state (round R4, cause 8) | the reading the project's PUBLISHED ``accepted.json`` gives at the same commit (``<project>/published_run/``) | the pinned re-run | the self-check's critical count and verdict may not get worse and the loop's open findings may not rise; a round that drops a published decision falls here |
| fresh-process reading (round R6, cause 1) | the pinned re-run (made inside ``apply``'s process) | the reading the POD's own path gives the same file: the pre-flight's own reading and self-check stages (``python -m wenart.preflight reading``: intake, sheets, pipeline, the committed recognition answers, ``pipeline_final``, the self-check) in a fresh process, the file found as the pipeline finds a published one (``<project>/round<n>/fresh/``) | the critical count may not be higher than the re-run's (plus ``fresh_critical_slack``), and no critical finding may be new against it; publish refuses a file this measure did not hold for |
| corrections of the user | the truth's score of the packet's reading | of the re-run | ``score.score_project`` on both: an entry satisfied before and not after, or a synthetic total that fell by more than ``GATE_PROJECT_DROP``, falls |

A project ``holds`` when no new critical or major self-check finding appears and no correction of the user is lost; otherwise it
``falls`` with the reasons (a worse building status counts: ``ok`` -> ``needs_review``). The gate writes ``gate.md`` (a table) and ``gate.json`` and returns a non-zero status when a project falls.
It never stores a baseline and never edits a reading.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from wenart.reading_agent.source import read_json, read_json_or_none, write_json

GATE_NAME = "gate.json"                     # the per-project record of a round: W/<project>/round<n>/gate.json (what ``apply.publish`` reads)
SUMMARY_NAME = "gate_summary.json"          # the summary of one gate run (keys projects/holds/falls/not_measured); never a per-project record (UL877)
SEVERE = ("critical", "major")
STATUS_RANK = {"ok": 0, "needs_review": 1}          # the building's status: a higher rank is worse
OFF_RULE = "p2_agent_reading"


def say(msg: str, t0: Optional[float] = None) -> None:
    """A progress line with a timestamp (stderr, flushed): the gate of a big project runs more than an hour (real13: 75 minutes), and a long run
    must be visible phase by phase. ``t0`` (a ``time.monotonic()``) adds the seconds the phase took."""
    import time

    took = f" ({time.monotonic() - t0:.0f} s)" if t0 is not None else ""
    print(f"[{time.strftime('%H:%M:%S')}] gate: {msg}{took}", file=sys.stderr, flush=True)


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
    """What a finding is, apart from where its reading numbers it: check, level, rule, element ids (the locator of the finding lands there:
    ``draft.check_rows``) and its message less every number (the place, an area, a count: they follow the reading) but the ids it names (a drawn
    wall is numbered the same in both readings: both are of one commit). Findings of one key are told apart by ``_diff`` (review pass 3, smaller 1;
    pass 4, P4-1)."""
    import re

    # a number of the message follows the reading (a place, an area, a count), an id does not: the two readings are of one commit, a drawn wall
    # is numbered the same in both (review pass 4, P4-1: ``w_L0_005`` and ``w_L0_007`` were both "w_L _" and a swap hid a new finding)
    parts = re.split(r"(\b[a-z]{1,4}_[\w-]*\d[\w-]*)", str(f.get("message") or ""))
    words = " ".join(" ".join(re.sub(r"[\d.,:;+/()\[\]'-]+", " ", t).split()) if i % 2 == 0 else t for i, t in enumerate(parts)).strip()
    words = " ".join(words.split())
    return (f.get("check"), f.get("level") or f.get("level_id"), f.get("rule"), tuple(sorted(str(x) for x in f.get("element_ids") or [])), words[:160])


def _same_place(a: dict, b: dict) -> bool:
    pa, pb = a.get("place"), b.get("place")
    if isinstance(pa, (list, tuple)) and isinstance(pb, (list, tuple)) and len(pa) == len(pb) == 2:
        return abs(pa[0] - pb[0]) < 0.01 and abs(pa[1] - pb[1]) < 0.01
    return pa == pb


def _diff(before: list, after: list) -> tuple:
    """``(new, gone)`` findings of two readings, each finding its own: the key (``_fkey``) is shared by findings that no element id tells apart
    (five RC5 majors on one level), so a key counts its findings: the applied reading's findings beyond the published ones are new (those at a place
    the other reading has no finding of that key at come first), and the other way round for gone. One new finding is never hidden by an old one
    of its key (review pass 3, smaller 1). What still cannot be told apart is what no id and no place locates: a swap of two such findings
    is the one thing it cannot see (pass 4, P4-1: the locator is carried through ``draft.check_rows``, so a finding that knows its element has it)."""
    groups_b: dict = {}
    groups_a: dict = {}
    for f in before:
        groups_b.setdefault(_fkey(f), []).append(f)
    for f in after:
        groups_a.setdefault(_fkey(f), []).append(f)

    def excess(mine: list, other: list) -> list:
        n = len(mine) - len(other)
        if n <= 0:
            return []
        left = list(other)
        unmatched = []
        for f in mine:
            hit = next((g for g in left if _same_place(f, g)), None)
            if hit is None:
                unmatched.append(f)
            else:
                left.remove(hit)
        rest = [f for f in mine if f not in unmatched]
        return (unmatched + rest)[:n]
    new, gone = [], []
    for k in set(groups_a) | set(groups_b):
        new += excess(groups_a.get(k, []), groups_b.get(k, []))
        gone += excess(groups_b.get(k, []), groups_a.get(k, []))
    return new, gone


def _self_check(before: dict, rerun: Path) -> dict:
    from wenart.reading_agent import draft as DR

    after_doc = read_json_or_none(rerun / "reading_check" / "reading_check.json")
    after = {"verdict": (after_doc or {}).get("verdict"), "counts": (after_doc or {}).get("counts") or {},
             "findings": DR.check_rows(after_doc, 10 ** 6) if after_doc else []}
    new, gone = _diff((before or {}).get("findings") or [], after["findings"])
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
    opened = DR.open_loop_findings(found)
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


def _loop_open(project: str, folder: Path, loop_dir: Optional[Path]) -> Optional[int]:
    """How many of the loop's open findings of the project the reading in ``folder`` does not contradict (``loop.stale_check`` against its
    facts); None when that cannot be measured."""
    from wenart.reading_agent import draft as DR
    from wenart.reading_check import loop as LP

    found, _date, _ = DR.latest_loop_findings(project, loop_dir)
    opened = DR.open_loop_findings(found)
    if not opened:
        return 0
    try:
        facts = _facts(folder)
    except Exception:  # noqa: BLE001 - facts of a reading that cannot be built say nothing
        return None
    return sum(1 for f in opened if LP.stale_check(f, facts.get(f.get("level"))) is None)


def published_run(folder: Path, project: str, rerun: Path, pub: dict, projects_dir: Optional[Path] = None) -> tuple:
    """The reading the PUBLISHED decisions give at the commit of the pinned re-run (``<project>/published_run/``, reused while its commit and
    the pins' hash are the same). Returns ``(folder, how)``; raises when it cannot be made."""
    import hashlib

    want = _code_of(rerun)
    sig = hashlib.sha256(json.dumps(pub, sort_keys=True, default=str).encode("utf-8")).hexdigest()
    dest = Path(folder) / "published_run"
    mark = dest / "pins.sha256"
    if (dest / "building.json").is_file() and _code_of(dest) == want and mark.is_file() and mark.read_text(encoding="utf-8").strip() == sig:
        return dest, "kept"
    from wenart.ingest import pipeline as PL

    shutil.rmtree(dest, ignore_errors=True)
    PL.run_project((Path(projects_dir) if projects_dir else Path("projects")) / project, dest, no_ai=True, agent_pins=pub)
    if _code_of(dest) != want:
        raise ValueError(f"the published state ran at commit {_code_of(dest)}, the pinned re-run at {want}: the two are not of the same code")
    mark.write_text(sig, encoding="utf-8")
    return dest, "run"


def published_compare(folder: Path, project: str, rerun: Path, loop_dir: Optional[Path] = None, projects_dir: Optional[Path] = None,
                      results_dir=None) -> dict:
    """Round R4 (cause 8): the applied reading against the reading the project's PUBLISHED file gives at the same commit. The self-check's
    critical count and verdict may not get worse and the loop's open findings may not rise: a round that silently drops a published decision
    (the stacking anchors) makes the self-check fall here, where the unpinned baseline (which has none of them either) sees nothing.
    ``evaluated`` is False when it could not be measured (the round is then not judged); a project with no published file has nothing to
    compare with (``published`` None, evaluated)."""
    from wenart.reading_agent import standing as ST

    pub = ST.published_doc(project, results_dir)
    if pub is None:
        return {"evaluated": True, "published": None, "worse": [], "note": "the project has no published accepted.json: nothing to compare with"}
    path = ST.published_path(project, results_dir)
    out = {"evaluated": False, "published": {"round": pub.get("round"), "decisions": len(pub.get("decisions") or []), "sha256": sha256_of(path)}, "worse": []}
    try:
        run, how = published_run(folder, project, rerun, pub, projects_dir)
    except Exception as exc:  # noqa: BLE001 - no published state, no judgement
        out["note"] = f"the published state could not be made: {type(exc).__name__}: {str(exc)[:160]}"
        return out
    pc = read_json_or_none(run / "reading_check" / "reading_check.json")
    ac = read_json_or_none(rerun / "reading_check" / "reading_check.json")
    if pc is None or ac is None:
        out["note"] = "the published state or the re-run wrote no reading_check.json"
        return out
    cp, ca = int((pc.get("counts") or {}).get("critical") or 0), int((ac.get("counts") or {}).get("critical") or 0)
    from wenart.reading_agent import draft as DR

    # review pass 2 (smaller 1): by IDENTITY, not by count. A critical finding that is new against the published state falls the round even when
    # another one is gone, and so does a new major one (a veto or a dropped decision that opens RC4 again): the same test as the baseline's ``new_severe``
    new_all, _gone = _diff(DR.check_rows(pc, 10 ** 6), DR.check_rows(ac, 10 ** 6))
    new_sev = [f for f in new_all if f.get("severity") in SEVERE and not f.get("advisory")]
    new_crit = [f for f in new_sev if f.get("severity") == "critical"]
    lp, la = _loop_open(project, run, loop_dir), _loop_open(project, rerun, loop_dir)
    out.update(evaluated=True, folder=run.as_posix(), how=how, code=_code_of(run),
               self_check={"verdict_published": pc.get("verdict"), "verdict_applied": ac.get("verdict"), "critical_published": cp, "critical_applied": ca,
                           "new_critical": [{k: f.get(k) for k in ("id", "check", "level", "message")} for f in new_crit],
                           "new_severe": [{k: f.get(k) for k in ("id", "check", "severity", "level", "message")} for f in new_sev]},
               loop={"open_published": lp, "open_applied": la})
    if new_sev:
        out["worse"].append(f"new self-check finding(s) against the published state: {len(new_crit)} critical, {len(new_sev) - len(new_crit)} major "
                            f"(the applied reading has {ca} critical, the published state {cp}): "
                            + "; ".join(f"{f.get('check')} {f.get('level') or ''} {str(f.get('message'))[:90]}" for f in new_sev[:3]))
    elif ca > cp:
        out["worse"].append(f"the applied reading has {ca} critical self-check finding(s), the published state {cp}")
    if pc.get("verdict") == "ready" and ac.get("verdict") != "ready":
        out["worse"].append(f"the self-check verdict falls from {pc.get('verdict')} to {ac.get('verdict')} against the published state")
    if lp is not None and la is not None and la > lp:
        out["worse"].append(f"the loop's open findings rise from {lp} (published state) to {la}")
    return out


def fresh_run(folder: Path, project: str, accepted: Path, rerun: Path, projects_dir: Optional[Path] = None, round_n: Optional[int] = None) -> tuple:
    """Round R6 (cause 1, lesson of the 11 Dec 2026 round 5 of real19: the same ``accepted.json`` gave a ready reading inside ``apply`` and 3
    critical findings in the pre-flight): the reading the pod's own path gives ``accepted``, made by the pre-flight's own stage functions (review
    pass 1, finding 8) in a process of its own: ``python -m wenart.preflight reading`` runs ``stages.reading`` (intake, sheets, pipeline, the
    committed recognition answers of ``results/recognition/<project>`` and ``pipeline_final`` when the pipeline wrote questions: the stage commands
    each in a process of theirs, as on the pod) and ``stages.self_check``, with the file found the way the pipeline finds a published one
    (``$WENART_READING_AGENT_DIR/<project>/accepted.json``). ``apply`` runs the stages inside one process, where the page cache, module state and
    in-memory objects of the first stage reach the next; the pod does not. Kept (``<project>/round<n>/fresh/``, the reading in ``outputs/<project>``)
    while its commit and the file's hash are the same. Returns ``(reading folder, how)``; raises when it cannot be made."""
    import hashlib

    from wenart.ingest import agent_reading as AGR

    want = _code_of(rerun)
    sig = hashlib.sha256(Path(accepted).read_bytes()).hexdigest()
    work = Path(folder) / (f"round{round_n}" if round_n else "") / "fresh"
    dest = work / "outputs" / project
    mark = work / "accepted.sha256"
    if (dest / "building.json").is_file() and _code_of(dest) == want and mark.is_file() and mark.read_text(encoding="utf-8").strip() == sig:
        return dest, "kept"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    pd = Path(projects_dir) if projects_dir else AGR.REPO / "projects"
    from wenart.reading_agent import params as RAP

    limit = float(RAP()["fresh_run_timeout_s"])
    with tempfile.TemporaryDirectory(prefix="reading_fresh_") as t:
        (Path(t) / project).mkdir()
        shutil.copyfile(accepted, Path(t) / project / AGR.ACCEPTED_NAME)
        env = dict(os.environ, **{AGR.ENV_DIR: t, "PYTHONPATH": str(AGR.REPO)})
        cp = subprocess.run([sys.executable, "-m", "wenart.preflight", "reading", "--project", project, "--work", work.as_posix(),
                             "--projects-dir", pd.as_posix()], cwd=AGR.REPO, env=env, timeout=limit,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        (work / "preflight_reading.log").write_text(cp.stdout or "", encoding="utf-8")
        if cp.returncode != 0 or not (dest / "reading_check" / "reading_check.json").is_file():
            raise ValueError(f"the pre-flight's reading stages exited {cp.returncode} in the fresh process: {(cp.stdout or '')[-300:]}")
    if _code_of(dest) != want:
        raise ValueError(f"the fresh reading ran at commit {_code_of(dest)}, the pinned re-run at {want}: the two are not of the same code")
    mark.write_text(sig, encoding="utf-8")
    return dest, "run"


def fresh_compare(folder: Path, project: str, accepted: Path, rerun: Path, projects_dir: Optional[Path] = None, round_n: Optional[int] = None) -> dict:
    """Round R6 (cause 1): the pinned re-run against the reading of the pod's own path (``fresh_run``). The fresh reading may not have more critical
    self-check findings than the re-run (``fresh_critical_slack`` more at most), and none may be new by identity: a file whose reading depends on the
    process that made it is not published. ``evaluated`` is False when it could not be measured (the round is then not judged)."""
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import params as RAP

    out = {"evaluated": False, "worse": []}
    try:
        run, how = fresh_run(folder, project, accepted, rerun, projects_dir, round_n)
    except Exception as exc:  # noqa: BLE001 - no fresh reading, no judgement
        out["note"] = f"the fresh-process reading could not be made: {type(exc).__name__}: {str(exc)[:200]}"
        return out
    fc = read_json_or_none(run / "reading_check" / "reading_check.json")
    ac = read_json_or_none(rerun / "reading_check" / "reading_check.json")
    if fc is None or ac is None:
        out["note"] = "the fresh reading or the re-run wrote no reading_check.json"
        return out
    cf, ca = int((fc.get("counts") or {}).get("critical") or 0), int((ac.get("counts") or {}).get("critical") or 0)
    new_all, _gone = _diff(DR.check_rows(ac, 10 ** 6), DR.check_rows(fc, 10 ** 6))
    new_crit = [f for f in new_all if f.get("severity") == "critical" and not f.get("advisory")]
    slack = int(RAP()["fresh_critical_slack"])
    out.update(evaluated=True, folder=run.as_posix(), how=how, code=_code_of(run), critical_fresh=cf, critical_applied=ca,
               verdict_fresh=fc.get("verdict"), verdict_applied=ac.get("verdict"),
               new_critical=[{k: f.get(k) for k in ("id", "check", "level", "message")} for f in new_crit], slack=slack)
    if cf > ca + slack or new_crit:
        out["worse"].append(f"the reading of the pod's own path (fresh processes) has {cf} critical self-check finding(s), the pinned re-run {ca}"
                            + (": " + "; ".join(f"{f.get('check')} {f.get('level') or ''} {str(f.get('message'))[:90]}" for f in new_crit[:3]) if new_crit else "")
                            + ": the file reads differently by the process that reads it")
    return out


def _status(folder: Path) -> Optional[str]:
    return (read_json_or_none(Path(folder) / "building.json") or {}).get("status")


def gate_project(work: Path, project: str, round_n: Optional[int] = None, loop_dir: Optional[Path] = None,
                 truth_dir: Optional[Path] = None, tmp: Optional[Path] = None, projects_dir: Optional[Path] = None, results_dir=None) -> dict:
    import time

    folder = Path(work) / project
    rounds = rounds_of(folder)
    if not rounds:
        return {"project": project, "holds": None, "why": ["no applied round (run `apply` first)"]}
    n = round_n or rounds[-1]
    rdir = folder / f"round{n}" / "apply"
    tm = time.monotonic()
    res = read_json_or_none(rdir / "apply.json") or {}
    say(f"{project} round {n}: packet and apply.json read; next the unpinned baseline", tm)
    row = {"project": project, "round": n, "model": res.get("model"), "counts": res.get("counts") or {}, "why": []}
    rr = res.get("rerun")
    if not rr:
        row.update(holds=None, why=["the stages were not run again (no accepted decision, or --no-rerun)"])
        return row
    rerun = rdir / "rerun"
    row["decisions"] = {"accepted": row["counts"].get("accepted"), "changes_draft": row["counts"].get("changes_draft"),
                        "outcomes": rr.get("counts") or {}}
    reached = {o["id"]: o["reached"] for o in rr.get("outcomes") or [] if o.get("carried_detail") and o.get("reached")}
    if reached:                    # round S19: the levels each decision reached (a decision on a drawn level carried to the levels that copy it)
        row["decisions"]["reached"] = reached
    if not (rerun / "reading_check" / "reading_check.json").is_file():
        row.update(holds=None, why=["the re-run wrote no reading_check.json: its self-check is not measured, so the round is not judged"])
        return row
    tm = time.monotonic()
    try:
        before, how = unpinned_reading(folder, project, rerun, projects_dir)
        say(f"{project}: unpinned baseline ready ({how})", tm)
    except Exception as exc:  # noqa: BLE001 - no baseline, no judgement
        row.update(holds=None, why=[f"the unpinned baseline could not be made: {type(exc).__name__}: {str(exc)[:160]}"])
        return row
    row["baseline"] = {"folder": before.as_posix(), "how": how, "code": _code_of(before), "rerun_code": _code_of(rerun)}
    before_check = read_json_or_none(before / "reading_check" / "reading_check.json")
    if before_check is None:
        row.update(holds=None, why=["the unpinned baseline wrote no reading_check.json: nothing to compare the self-check with"])
        return row
    from wenart.reading_agent import draft as DR

    tm = time.monotonic()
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
    say(f"{project}: self-check, loop and user corrections compared; next the published state (re-run of the published file)", tm)
    tm = time.monotonic()
    row["published"] = published_compare(folder, project, rerun, loop_dir, projects_dir, results_dir)       # round R4 (cause 8)
    say(f"{project}: published-state comparison done (evaluated {row['published'].get('evaluated')})", tm)
    if not row["published"]["evaluated"]:
        row.update(holds=None, why=row["why"] + ["the applied state was not compared with the published state: " + str(row["published"].get("note"))])
        row["accepted_sha256"] = sha256_of(rdir / "accepted.json")
        return row
    row["why"] += row["published"]["worse"]
    say(f"{project}: next the fresh-process reading (the pod's own path; the longest phase on a big project)")
    tm = time.monotonic()
    row["fresh"] = fresh_compare(folder, project, rdir / "accepted.json", rerun, projects_dir, n)             # round R6 (cause 1)
    say(f"{project}: fresh-process comparison done (evaluated {row['fresh'].get('evaluated')})", tm)
    if not row["fresh"]["evaluated"]:
        row.update(holds=None, why=row["why"] + ["the applied state was not compared with the reading of the pod's own path: " + str(row["fresh"].get("note"))])
        row["accepted_sha256"] = sha256_of(rdir / "accepted.json")
        return row
    row["why"] += row["fresh"]["worse"]
    row["holds"] = not row["why"]
    say(f"{project}: round {n} {'holds' if row['holds'] else 'FALLS'}")
    row["accepted_sha256"] = sha256_of(rdir / "accepted.json")
    return row


def gate(work, projects: Optional[list] = None, round_n: Optional[int] = None, loop_dir=None, truth_dir=None, out=None,
         projects_dir=None, results_dir=None) -> dict:
    work = Path(work)
    names = projects or sorted(p.name for p in work.glob("*") if (p / "packet.json").is_file())
    rows = [gate_project(work, p, round_n, Path(loop_dir) if loop_dir else None, Path(truth_dir) if truth_dir else None,
                         projects_dir=Path(projects_dir) if projects_dir else None, results_dir=results_dir) for p in names]
    doc = {"version": 1, "work": work.as_posix(), "projects": rows,
           "falls": [r["project"] for r in rows if r.get("holds") is False],
           "holds": [r["project"] for r in rows if r.get("holds")], "not_measured": [r["project"] for r in rows if r.get("holds") is None]}
    for r in rows:
        if r.get("round"):
            write_json(work / r["project"] / f"round{r['round']}" / GATE_NAME, r)       # what ``apply.publish`` reads
    dest = Path(out) if out else work
    dest.mkdir(parents=True, exist_ok=True)
    write_json(dest / SUMMARY_NAME, doc)
    # UL877: the summary is ``gate.json`` of the out folder only where that is not a per-project record: ``--out`` pointing at a round folder
    # (W/<p>/round<n>) once overwrote the record and ``publish`` then read the summary. The summary is always ``gate_summary.json`` too.
    held = read_json_or_none(dest / GATE_NAME) if (dest / GATE_NAME).is_file() else None
    if isinstance(held, dict) and "project" in held and "projects" not in held:             # ANY per-project record, whatever project or round
        say(f"--out {dest.as_posix()} holds the gate record of {held.get('project')} round {held.get('round')}: its gate.json stays; "
            f"the summary is {SUMMARY_NAME} (use a folder of its own for --out)")
    else:
        write_json(dest / GATE_NAME, doc)
    (dest / "gate.md").write_text(table_md(doc), encoding="utf-8")
    return doc


def _counts(c: dict, reached: Optional[dict] = None) -> str:
    text = ", ".join(f"{k} {v}" for k, v in (c or {}).items() if v) or "none"
    if reached:        # ``carried n`` alone does not say where: every decision that reached a copy lists its levels
        text += " (reached: " + "; ".join(f"{i} {', '.join(lv)}" for i, lv in sorted(reached.items())) + ")"
    return text


def table_md(doc: dict) -> str:
    lines = ["# Reading agent gate", "",
             "| project | round | accepted | changes draft | outcomes | loop open before -> after | phase-2 target (loop open findings fall by "
             "more than half) | self-check findings before -> after (new / gone) | building status | user corrections before -> after | "
             "against the published state (critical, loop open) | verdict |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in doc["projects"]:
        if r.get("holds") is None:
            lines.append(f"| {r['project']} | | | | | | | | | | | not measured: {'; '.join(r['why'])} |")
            continue
        d, sc, lp, tr = r["decisions"], r["self_check"], r["loop"], r["truth"]
        loop = f"{lp['open_before']} -> {lp['open_after']}" + (f" ({len(lp['stale'])} stale)" if lp["stale"] else "") \
            if lp["evaluated"] else f"not evaluated ({lp.get('note')})"
        truth = f"{tr['before']} -> {tr['after']}" + (f"; lost {', '.join(tr['lost'])}" if tr["lost"] else "") if tr["measured"] \
            else f"not measured ({tr.get('note')})"
        met = {True: "yes", False: "no", None: "not measured"}[lp.get("target_met")]
        bs = r.get("building_status") or {}
        pb = r.get("published") or {}
        pub = ("no published file" if pb.get("published") is None else
               f"{pb['self_check']['critical_published']} -> {pb['self_check']['critical_applied']}, {pb['loop']['open_published']} -> {pb['loop']['open_applied']}"
               ) if pb.get("evaluated") else "not compared"
        fr = r.get("fresh") or {}
        pub += (f"; fresh process {fr['critical_fresh']} critical vs re-run {fr['critical_applied']}" if fr.get("evaluated") else "")
        lines.append(f"| {r['project']} | {r['round']} | {d['accepted']} | {d['changes_draft']} | {_counts(d['outcomes'], d.get('reached'))} | {loop} | {met} | "
                     f"{sc['before']['findings']} -> {sc['after']['findings']} ({len(sc['new'])} / {len(sc['gone'])}) | "
                     f"{bs.get('before')} -> {bs.get('after')} | {truth} | {pub} | "
                     f"{'holds' if r['holds'] else 'FALLS: ' + '; '.join(r['why'])} |")
    lines += ["", f"holds: {', '.join(doc['holds']) or 'none'}; falls: {', '.join(doc['falls']) or 'none'}; "
                  f"not measured: {', '.join(doc['not_measured']) or 'none'}", ""]
    return "\n".join(lines)
