"""``reading_agent apply``: the accepted proposals become pinned decisions, and the pipeline's stages run again with them
(round R1, item 5; phase 2 of ``docs/roadmap_structure.md``).

    python -m wenart.reading_agent apply --project P --packet W/P --verdicts W/P/round1/verdicts.json --out W/P/round1/apply
                                         [--no-rerun] [--projects-dir D]
    python -m wenart.reading_agent publish --work W --project P [--round n]

What it does
  1. reads ``verdicts.json`` (contract ``check_verdicts``) and keeps every proposal code accepted (``accepted_from_documents``,
     ``accepted_inferred``); a rejected one changes nothing;
  2. writes ``accepted.json`` (contract ``check_accepted``): one decision per accepted proposal, ``decided_by: agent`` with the
     model, the round and the reason, the label (``from_documents`` or ``inferred``) and the ``effect`` the pipeline takes;
  3. unless ``--no-rerun``: runs the ingest (``pipeline.run_project``, which runs the sheets stage) into ``<out>/rerun`` with the
     decisions pinned (``agent_pins``) and writes ``apply.md`` / ``apply.json``: what each decision became in the pipeline
     (``applied``, ``confirmed``, ``recorded``, ``failed``, ``not_found``) and the reading's self-check before (the packet's draft)
     and after;
  4. ``publish`` (a separate step, review of 9 Dec 2026): copies ``accepted.json`` to ``results/reading_agent/<project>/accepted.json``,
     where the pipeline (a pod run, replay, preflight) finds it, and only when the gate of that round (``gate``, which writes
     ``round<n>/gate.json``) holds for exactly that file: not run, not measured, fallen or another ``accepted.json`` refuses it.
     ``apply`` itself never touches ``results/``. The stored reading in ``results/readings/`` is never overwritten.

Pure Python, no model, no HTTP. ``apply`` never edits a reading by hand: every effect is the pipeline's own code taking the decision
(``wenart.ingest.agent_reading``).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional

from wenart.reading_agent.source import read_json, read_json_or_none, write_json

ACCEPTED_NAME = "accepted.json"
ACCEPTED_VERSION = 1
APPLY_NAME = "apply.json"


def decisions_of(verdicts: dict) -> list:
    """The accepted proposals of a ``verdicts.json`` as pinned decisions."""
    out = []
    for v in verdicts.get("verdicts") or []:
        if v.get("verdict") == "rejected" or (v.get("effect") or {}).get("op") == "standing_veto":
            continue                     # a veto is no decision to pin: it stops one from being inherited (``accepted_doc``: ``vetoed``)
        row = {"id": v["id"], "kind": v["kind"], "points_at": list(v.get("points_at") or []), "answer": v.get("answer"),
               "reason": str(v.get("reason_given") or v.get("message") or ""), "message": v["message"],
               "confidence": v.get("confidence"), "label": v["label"], "verdict": v["verdict"],
               "effect": v["effect"], "changes_draft": bool(v.get("changes_draft")), "decided_by": "agent",
               "model": verdicts.get("model") or "reader", "round": verdicts["round"]}
        inh = v.get("inherited")
        if inh:                          # round R4 (cause 8): a decision of the published file that still fits: the round and model it came from
            row.update(round=int(inh["round"]), model=inh.get("model") or row["model"],
                       inherited={"round": int(inh["round"]), "from": inh["from"], "standing": inh.get("standing"),
                                  "confirmed_in": verdicts["round"], **({"moved": inh["moved"]} if inh.get("moved") else {})})
        out.append(row)
    return out


def accepted_doc(verdicts: dict, packet: Optional[Path] = None) -> dict:
    rows = decisions_of(verdicts)
    stand = verdicts.get("standing") or {}
    vetoed = [{"standing": (v.get("effect") or {}).get("standing"), "from": (v.get("effect") or {}).get("target"), "round": (v.get("effect") or {}).get("round"),
               "proposal": v["id"], "because": (v.get("effect") or {}).get("because")}
              for v in verdicts.get("verdicts") or [] if v.get("verdict") != "rejected" and (v.get("effect") or {}).get("op") == "standing_veto"]
    return {"version": ACCEPTED_VERSION, "project": verdicts["project"], "round": verdicts["round"],
            "model": verdicts.get("model") or "reader", "reading_commit": verdicts.get("reading_commit"),
            "documents": verdicts.get("documents") or {}, "packet_source": verdicts.get("packet_source"), "decided_by": "agent", "decisions": rows,
            "rejected": [{"id": v["id"], "kind": v["kind"], "message": v["message"]}
                         for v in verdicts.get("verdicts") or [] if v.get("verdict") == "rejected" and not v.get("inherited")],
            "vetoed": vetoed, "dropped_inherited": list(stand.get("skipped") or []),
            "counts": {"accepted": len(rows), "from_documents": sum(1 for r in rows if r["label"] == "from_documents"),
                       "inferred": sum(1 for r in rows if r["label"] == "inferred"),
                       "inherited": sum(1 for r in rows if r.get("inherited")), "vetoed": len(vetoed),
                       "dropped_inherited": len(stand.get("skipped") or []),
                       "changes_draft": sum(1 for r in rows if r["changes_draft"]),
                       "rejected": sum(1 for v in verdicts.get("verdicts") or [] if v.get("verdict") == "rejected" and not v.get("inherited"))}}


def finding_verdict_rows(doc: dict) -> list:
    """The rows of ``finding_verdicts.json`` (what the structure loop reads): the accepted ``finding_verdict`` decisions that a fit rule of
    the finding's kind confirmed (``effect.fit_rule``) and that changed the draft. A verdict without a rule (a finding kind that has none, a
    finding that was not open) is recorded in ``accepted.json`` and refutes nothing (review of 9 Dec 2026, pass 2, B2). Round R3 (item 2): the
    ``finding`` of a loop finding is the LOOP's own id (with ``/``, ``#`` and ``|``), mapped from the packet id or question id the reader
    named (``verify.finding_of``); the structure loop matches it (``loop.mark_refuted_by_agent``)."""
    out = []
    for d in doc["decisions"]:
        e = d["effect"]
        if e.get("op") != "finding_verdict" or not e.get("fit_rule") or not d.get("changes_draft"):
            continue
        row = {"id": d["id"], "finding": e.get("loop_id") or e["finding"], "verdict": e["verdict"], "because": e.get("because"),
               "evidence": e["evidence"], "fingerprint": e.get("fingerprint"), "model": d.get("model"), "round": d.get("round"), "fit_rule": e["fit_rule"]}
        if e.get("waived"):
            row["waived"] = e["waived"]            # round R8 (cause 1): the plan's convention that explains the finding
        out.append(row)
    return out


def self_check_of(doc: Optional[dict]) -> dict:
    doc = doc or {}
    rows = doc.get("findings") or []
    out = {"verdict": doc.get("verdict"), "counts": doc.get("counts") or {},
           "findings": sum(1 for f in rows if f.get("status") != "refuted_by_agent")}       # round R2 (item 5): a refuted finding is no finding
    if any(f.get("status") == "refuted_by_agent" for f in rows):
        out["refuted_by_agent"] = sum(1 for f in rows if f.get("status") == "refuted_by_agent")
    return out


def rerun(project: str, doc: dict, out: Path, projects_dir: Optional[Path] = None) -> dict:
    """The ingest (with its sheets stage) over the project folder with ``doc`` pinned, into ``out``; the outcomes of every decision."""
    from wenart.ingest import agent_reading as AGR
    from wenart.ingest import pipeline as PL

    pd = (Path(projects_dir) if projects_dir else Path("projects")) / project
    out.mkdir(parents=True, exist_ok=True)
    building, build = PL.run_project(pd, out, no_ai=True, agent_pins=doc)
    reading = building.get("agent_reading") or {}
    sheets = read_json_or_none(out / "sheets.json") or {}
    after = self_check_of(read_json_or_none(out / "reading_check" / "reading_check.json"))
    return {"building_status": building.get("status"), "outcomes": reading.get("decisions") or [], "counts": reading.get("counts") or {},
            "sheet_outcomes": (sheets.get("agent_reading") or {}).get("outcomes") or [], "self_check_after": after,
            "agent_completions": building.get("agent_completions") or [], "summary": AGR.summary_md(reading.get("decisions") or [])}


def apply(project: str, packet, verdicts, out, projects_dir: Optional[Path] = None, do_rerun: bool = True) -> dict:
    """Write ``accepted.json``, run the stages again with it and report (never writes ``results/``: see ``publish``)."""
    from wenart.schema import contracts as C

    packet, out = Path(packet), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    vd = read_json(Path(verdicts))
    problems = C.check_verdicts(vd)
    if problems:
        raise ValueError("verdicts.json is not a valid record: " + "; ".join(problems[:3]))
    if vd["project"] != project:
        raise ValueError(f"verdicts.json is of {vd['project']}, this is {project}")
    if vd.get("rejected_whole"):
        raise ValueError("the proposals file was rejected whole: nothing to apply")
    doc = accepted_doc(vd, packet)
    problems = C.check_accepted(doc)
    if problems:
        raise ValueError("the accepted decisions break their contract: " + "; ".join(problems[:3]))
    write_json(out / ACCEPTED_NAME, doc)
    verdict_rows = finding_verdict_rows(doc)
    if verdict_rows:            # round R2 (item 5): what the structure loop reads (``loop.mark_refuted_by_agent``)
        vdoc = {"project": project, "round": doc["round"], "model": doc["model"], "verdicts": verdict_rows}
        C.enforce(C.check_finding_verdicts_doc(vdoc), "finding_verdicts.json")
        write_json(out / "finding_verdicts.json", vdoc)
    routed = [{"id": v["id"], "kind": v["kind"], "route": v["rejected_effect"]["route"], "message": v["message"]}
              for v in vd.get("verdicts") or [] if v.get("verdict") == "rejected" and (v.get("rejected_effect") or {}).get("route")]
    res = {"project": project, "round": doc["round"], "model": doc["model"], "counts": doc["counts"], "routed": routed,
           "accepted": (out / ACCEPTED_NAME).as_posix(), "rerun": None,
           "baseline_unavailable": vd.get("baseline_unavailable")}
    draft = read_json_or_none(packet / "draft.json") or {}
    res["self_check_before"] = self_check_of(draft.get("self_check"))
    if do_rerun and doc["decisions"]:
        res["rerun"] = rerun(project, doc, out / "rerun", projects_dir)
    write_json(out / APPLY_NAME, res)
    (out / "apply.md").write_text(apply_md(res, doc), encoding="utf-8")
    return res


def publish(work, project: str, round_n: Optional[int] = None, results_dir: Optional[Path] = None) -> dict:
    """Copy the ``accepted.json`` of a round to ``results/reading_agent/<project>/`` when that round's gate holds for exactly this
    file; raises ``ValueError`` with the reason otherwise (nothing is copied)."""
    from wenart.reading_agent import gate as GT

    folder = Path(work) / project
    rounds = GT.rounds_of(folder)
    n = round_n or (rounds[-1] if rounds else None)
    if n is None or n not in rounds:
        raise ValueError(f"no applied round {round_n or ''} in {folder.as_posix()} (run `apply` first)")
    src = folder / f"round{n}" / "apply" / ACCEPTED_NAME
    gate_file = folder / f"round{n}" / GT.GATE_NAME
    gate = read_json(gate_file) if gate_file.is_file() else None
    if not gate:
        raise ValueError(f"round {n} has no gate result (run `gate --work {Path(work).as_posix()}` first): nothing is published")
    if isinstance(gate.get("holds"), list) or isinstance(gate.get("projects"), list):      # UL877: the gate's SUMMARY stands where the record belongs
        raise ValueError(f"{gate_file.as_posix()} is the gate's summary document (keys projects/holds/falls), not the record of round {n} of {project} "
                         f"(it was written there by `gate --out` pointing at the round folder, an older gate): run `gate --work "
                         f"{Path(work).as_posix()} --projects {project} --round {n}` again without --out {gate_file.parent.as_posix()}; nothing is published")
    if gate.get("holds") is not True:
        why = "; ".join(gate.get("why") or []) or "the gate did not hold"
        raise ValueError(f"the gate of round {n} says {'not measured' if gate.get('holds') is None else 'it FALLS'}: {why}")
    if (gate.get("self_check") or {}).get("evaluated") is not True:
        raise ValueError(f"the gate of round {n} did not evaluate the self-check")
    if gate.get("accepted_sha256") != GT.sha256_of(src):
        raise ValueError(f"the gate of round {n} was run on another accepted.json than this one: run the gate again")
    # round R4 (cause 8): the gate must have compared the applied state with the state the published file gives at the same commit, and that
    # file must be the one it compared with (a round that drops a published decision is seen only there)
    from wenart.reading_agent import standing as ST

    cmp_ = gate.get("published")
    if not (isinstance(cmp_, dict) and cmp_.get("evaluated") is True):
        raise ValueError(f"the gate of round {n} lacks the comparison with the published state (run the gate again at this code): nothing is published")
    results_dir, note = _resolve(project, results_dir)
    now = ST.published_path(project, results_dir)
    was = (cmp_.get("published") or {}).get("sha256")
    if (now is not None) != (cmp_.get("published") is not None) or (now is not None and GT.sha256_of(now) != was):
        looked = ST.published_looked_at(project, results_dir).as_posix()
        raise ValueError(f"the published accepted.json of {project} ({looked}: {'there is none' if now is None else 'sha256 differs'}) is not the one the "
                         f"gate of round {n} compared with ({'none' if cmp_.get('published') is None else 'a file with sha256 ' + str(was)[:12]}): "
                         f"run the gate again with the same --results-dir (the folder results/reading_agent itself)")
    # round R6 (cause 1): the gate must have read this very file the way the pod reads it (fresh processes) and found no more critical
    # self-check findings than ``apply``'s re-run: a file whose reading depends on the process that made it is not published
    fresh = gate.get("fresh")
    if not (isinstance(fresh, dict) and fresh.get("evaluated") is True):
        raise ValueError(f"the gate of round {n} lacks the reading of the pod's own path (fresh processes; run the gate again at this code): nothing is published")
    from wenart.reading_agent import params as RAP

    if int(fresh.get("critical_fresh") or 0) > int(fresh.get("critical_applied") or 0) + int(RAP()["fresh_critical_slack"]) or fresh.get("new_critical"):
        raise ValueError(f"the reading of the pod's own path has {fresh.get('critical_fresh')} critical self-check finding(s), apply's re-run "
                         f"{fresh.get('critical_applied')}: the file reads differently by the process that reads it; nothing is published")
    from wenart.ingest import agent_reading as AGR

    target = (Path(results_dir) if results_dir else AGR.RESULTS_DIR) / project
    target.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, target / ACCEPTED_NAME)
    out = {"project": project, "round": n, "published": (target / ACCEPTED_NAME).as_posix()}
    if note:
        out["resolved"] = note
    return out


def _resolve(project: str, results_dir):
    from wenart.reading_agent import standing as ST

    folder, note = ST.resolve_results_dir(project, results_dir)
    return (folder if results_dir else None), note


def apply_md(res: dict, doc: dict) -> str:
    c = res["counts"]
    lines = [f"# Apply: {res['project']}, round {res['round']} ({res['model']})", "",
             f"{c['accepted']} accepted ({c['from_documents']} from_documents, {c['inferred']} inferred, {c['changes_draft']} change the "
             f"draft), {c['rejected']} rejected (they change nothing).", ""]
    if res.get("baseline_unavailable"):          # review pass 1 of round R6 (finding 3): said in the report, with the two commits
        from wenart.reading_agent import verify as VF

        lines += VF.baseline_feedback_md(res["baseline_unavailable"]).strip("\n").split("\n") + [""]
    if c.get("inherited") or c.get("vetoed") or c.get("dropped_inherited"):
        lines.append(f"Standing decisions of the published file: {c.get('inherited', 0)} inherited (measured again against the packet), "
                     f"{c.get('vetoed', 0)} vetoed by the reader, {c.get('dropped_inherited', 0)} left out (below). The counts above include the inherited ones.")
        lines.append("")
        for x in doc.get("dropped_inherited") or []:
            lines.append(f"- {x['standing']} ({x['from']}, round {x['round']}) {x['how']}: {str(x['why'])[:220]}")
        if doc.get("dropped_inherited"):
            lines.append("")
    if res.get("routed"):                        # review of R8 (P2-3): rejected with a route: the finding stays open and goes to that stage
        lines += ["", f"## Rejected and left to another stage ({len(res['routed'])})", ""]
        lines += [f"- {x['id']} ({x['kind']}) route {x['route']}: {str(x['message'])[:200]}" for x in res["routed"]] + [""]
    lines.append("Nothing is published: run `gate`, and `publish` when the gate holds.")
    lines.append("")
    rr = res.get("rerun")
    if rr is None:
        lines.append("The stages were not run again (`--no-rerun`, or nothing accepted).")
        return "\n".join(lines) + "\n"
    oc = rr["counts"]
    lines += [f"The ingest ran again with the decisions pinned: building status `{rr['building_status']}`; outcomes "
              + ", ".join(f"{k} {v}" for k, v in oc.items() if v) + ".", ""]
    reach = [o for o in rr.get("outcomes") or [] if o.get("carried_detail")]
    if reach:          # round S19: a decision on a drawn level reaches the levels that copy it (``carried`` counts the edits, below the levels each reached)
        lines += [f"{sum(int(o.get('carried') or 0) for o in reach)} edit(s) were carried from a drawn level to the levels that copy it "
                  f"(`carried`; the levels each decision reached are in the last column of the table below).", ""]
    b, a = res["self_check_before"], rr["self_check_after"]
    lines += ["| self-check | before (the draft) | after (this run) |", "|---|---|---|",
              f"| verdict | {b.get('verdict')} | {a.get('verdict')} |", f"| findings | {b.get('findings')} | {a.get('findings')} |", ""]
    lines.append(rr["summary"])
    rest = [d for d in doc.get("decisions") or [] if (d.get("effect") or {}).get("rests_on")]
    if rest:                       # round R4 (cause 2, review fix S2): what each decision rested on is in the report, not only in verdicts.json
        lines += ["", "## Decisions that rest on an earlier accepted one", "", "| decision | op | rests on (proposal: wall) | without it |", "|---|---|---|---|"]
        for d in rest:
            e = d["effect"]
            on = "; ".join(f"{x['proposal']}: {x.get('wall')}" for x in e["rests_on"])
            lines.append(f"| {d['id']} | {e.get('op')} | {on} | {str(e['rests_on'][0].get('clean'))[:120].replace('|', '/')} |")
    return "\n".join(lines) + "\n"
