"""``python -m wenart.review3d collect``: the inspectors' answer files become ONE strict proposals file.

An inspector (a vision-model subagent) answers one JSON text per view: ``{"view", "differences", "proposals", "no_edit"}``
(``brief.md`` of ``inspect-pack``; a difference names its proposals in ``proposal_ids``). The orchestrator saves it as ``<answers>/<view id>.json``; a code fence or text around
the JSON is tolerated. ``collect``:

* drops a proposal that breaks the reading agent's strict format (``schemas.proposal_problems``): it goes to
  ``no_edit.json`` with the reason, so one bad line never makes ``verify`` reject the whole file;
* drops duplicates: the same kind and ``points_at`` from two views is one proposal (kept from the first view in the
  order of the view ids; both views are recorded in ``sources``);
* gives every proposal a unique id (``v001``, ``v002``, ...) and writes ``F`` for ``python -m wenart.reading_agent verify``
  (model, round, project and the packet identity of ``<work>/<project>/packet.json``), ``F.sources.json`` (proposal id ->
  views, the difference text, the inspector's own id) and ``no_edit.json`` next to ``F``.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from wenart.reading_agent import schemas as SC


def parse_answer(text: str) -> dict:
    """The answer object of an inspector's text (a code fence or words around the JSON are tolerated); ``ValueError`` when none."""
    text = text.strip()
    cands = [text] + [m.group(1).strip() for m in re.finditer(r"```(?:json|JSON)?\s*(.*?)```", text, re.S)]
    dec = json.JSONDecoder()
    for t in cands:
        try:
            v = json.loads(t)
            if isinstance(v, dict):
                return v
        except ValueError:
            pass
        for i, ch in enumerate(t):
            if ch == "{":
                try:
                    v, _end = dec.raw_decode(t[i:])
                except ValueError:
                    continue
                if isinstance(v, dict) and ("proposals" in v or "differences" in v or "view" in v):
                    return v
    raise ValueError("no JSON object with proposals found")


def dedupe_key(p: dict) -> str:
    return json.dumps([p.get("kind"), sorted(map(str, p.get("points_at") or []))], ensure_ascii=False)


def collect_answers(answers: dict, project: str, round_n: int, model: str, packet: Optional[dict] = None, prefix: str = "v") -> tuple:
    """``(proposals_doc, sources, no_edit)`` of ``answers`` (``{view id: answer text or dict}``; pure)."""
    seen: dict = {}                     # dedupe key -> proposal id
    out: list = []
    sources: dict = {}
    no_edit: list = []
    for view in sorted(answers):
        ans = answers[view]
        if isinstance(ans, str):
            try:
                ans = parse_answer(ans)
            except ValueError as exc:
                no_edit.append({"view": view, "what": "the answer could not be read", "reason": str(exc)})
                continue
        diffs = {str(pid): d for d in ans.get("differences") or [] if isinstance(d, dict) for pid in d.get("proposal_ids") or []}
        for ne in ans.get("no_edit") or []:
            no_edit.append(dict(ne, view=view) if isinstance(ne, dict) else {"view": view, "what": str(ne)})
        for i, p in enumerate(ans.get("proposals") or []):
            where = f"{view}.proposals[{i}]"
            bad = SC.proposal_problems(p, where)
            if bad:
                no_edit.append({"view": view, "what": f"proposal {p.get('id') if isinstance(p, dict) else i} refused by the format check",
                                "reason": "; ".join(bad[:3]), "proposal": p})
                continue
            key = dedupe_key(p)
            diff = diffs.get(str(p.get("id")))
            if key in seen:
                src = sources[seen[key]]
                if view not in src["views"]:
                    src["views"].append(view)
                    src["duplicates"].append({"view": view, "inspector_id": p["id"], "reason": p["reason"]})
                    if not src["difference"] and diff:
                        src["difference"], src["severity"] = diff.get("what"), diff.get("severity")
                continue
            pid = f"{prefix}{len(out) + 1:03d}"
            seen[key] = pid
            out.append(dict(p, id=pid))
            sources[pid] = {"views": [view], "inspector_id": p["id"], "kind": p["kind"], "points_at": list(p["points_at"]),
                            "difference": (diff or {}).get("what"), "severity": (diff or {}).get("severity"),
                            "duplicates": []}
    doc = {"model": model, "round": round_n, "project": project}
    if packet:
        doc["packet"] = {"fingerprint": packet.get("fingerprint"), "commit": packet.get("code_commit") or packet.get("commit")}
    doc["proposals"] = out
    return doc, sources, no_edit


def collect(project: str, work, answers_dir, out, model: str, round_n: int = 1) -> dict:
    """Read ``<answers_dir>/<view id>.json`` files and write ``out`` (+ ``.sources.json``, ``no_edit.json``); returns the counts."""
    answers = {f.stem: f.read_text(encoding="utf-8") for f in sorted(Path(answers_dir).glob("*.json"))}
    pj = Path(work) / project / "packet.json"
    packet = json.loads(pj.read_text(encoding="utf-8")) if pj.is_file() else None
    doc, sources, no_edit = collect_answers(answers, project, round_n, model, packet)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    Path(str(out) + ".sources.json").write_text(json.dumps(sources, indent=1, ensure_ascii=False), encoding="utf-8")
    (out.parent / "no_edit.json").write_text(json.dumps(no_edit, indent=1, ensure_ascii=False), encoding="utf-8")
    found = SC.problems(doc)
    return {"answers": len(answers), "proposals": len(doc["proposals"]), "no_edit": len(no_edit), "format_problems": found}
