"""The identity of a packet (review of 10 Dec 2026, B4): what ties a proposals file to the packet its reader looked at.

The ids of a packet (``q012``, ``sc031``, ``lf_004``) follow the sort order of one reading; a packet made from another reading (a fresh
one, another commit) numbers them again. A proposals file written against one packet and measured against another would answer the wrong
question without any error. So the packet carries a ``fingerprint`` (``packet.json``, a line of ``packet.md``) and a print per question and
per finding; the reader copies the fingerprint into the file as ``"packet": {"fingerprint": ..., "commit": ...}``; ``bind`` (called by
``verify``) refuses a file whose fingerprint is not the packet's, or, when it is given the packet the reader looked at (``--reader-packet``),
maps the question and finding ids it names by print: identical text, kind, place and points, the same question.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Optional

PRINT_LEN = 12


def _h(obj) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:PRINT_LEN]


def _place(v):
    return [round(float(x), 1) for x in v] if isinstance(v, (list, tuple)) and len(v) == 2 else None


def question_print(q: dict) -> str:
    """What makes a question the same question in another packet: its kind, level, the ids it points at, its place, its text and its draft
    answer (never its number, its image or its finding id)."""
    return _h({"kind": q.get("kind"), "level": q.get("level"), "points_at": list(q.get("points_at") or []), "place": _place(q.get("place")),
               "why": q.get("why"), "draft_answer": q.get("draft_answer")})


def finding_print(source: str, row: dict) -> str:
    """The same for a finding of the self-check or the loop: its check or kind, level, message, elements and place."""
    return _h({"source": source, "check": row.get("check") or row.get("kind"), "level": row.get("level"),
               "message": str(row.get("message") or row.get("description") or "")[:300], "element_ids": list(row.get("element_ids") or [])[:12],
               "place": _place(row.get("place") or row.get("at"))})


def identity(draft: dict, questions: list) -> dict:
    """``{"fingerprint", "reading_commit", "question_prints": {id: print}, "finding_prints": {id: print}}`` of a packet's draft and questions."""
    qp = {q["id"]: question_print(q) for q in questions if q.get("id")}
    fp = {}
    for r in (draft.get("self_check") or {}).get("findings") or []:
        if r.get("id"):
            fp[r["id"]] = finding_print("self_check", r)
    for r in (draft.get("loop_findings") or {}).get("rows") or []:
        if r.get("id"):
            fp[r["id"]] = finding_print("loop", r)
            if r.get("loop_id"):
                fp.setdefault(r["loop_id"], fp[r["id"]])
    whole = _h({"reading_commit": draft.get("reading_commit"), "questions": sorted(qp.values()), "findings": sorted(fp.values())})
    return {"fingerprint": whole, "reading_commit": draft.get("reading_commit"), "question_prints": qp, "finding_prints": fp}


def of_folder(folder) -> dict:
    """The identity of the packet in a folder (its ``draft.json`` and ``questions.json``)."""
    f = Path(folder)
    draft = json.loads((f / "draft.json").read_text(encoding="utf-8"))
    qs = (json.loads((f / "questions.json").read_text(encoding="utf-8")) or {}).get("questions") or []
    return identity(draft, qs)


def line_md(ident: dict, commit: Optional[str]) -> str:
    """The line of ``packet.md`` that says what to copy into the proposals file."""
    return (f"- packet identity: copy `\"packet\": {{\"fingerprint\": \"{ident['fingerprint']}\", \"commit\": \"{commit or ident.get('reading_commit') or ''}\"}}` "
            f"into your proposals file (code refuses a file written for another packet: the ids of two packets do not agree)")


def _inverse(prints: dict) -> dict:
    out: dict = {}
    for k, v in prints.items():
        out.setdefault(v, []).append(k)
    return out


def bind(doc: dict, new: dict, old: Optional[dict] = None) -> tuple:
    """``(doc, record, problems)``: the proposals ``doc`` bound to the packet whose identity is ``new``. ``old`` is the identity of the
    packet the reader looked at (given by the caller), else None. Rules:

    - the file names a fingerprint (``packet.fingerprint``) or ``old`` gives one; it equals the packet's: bound, nothing changes;
    - it differs: with ``old`` the question and finding ids of the proposals are mapped by print to the ids of this packet (an id whose print
      is not in this packet becomes ``<id>@gone`` and is rejected by its proposal); with no ``old`` the file is refused (a problem);
    - neither names one: not checked (``record['checked']`` false, said in the feedback).
    """
    named = ((doc.get("packet") or {}).get("fingerprint") if isinstance(doc.get("packet"), dict) else None) or (old or {}).get("fingerprint")
    rec = {"checked": bool(named), "file_fingerprint": named, "packet_fingerprint": new["fingerprint"], "remapped": {}, "gone": []}
    if not named:
        rec["why"] = "the file names no packet (no \"packet\" field, no --reader-packet): the ids are taken as they stand"
        return doc, rec, []
    if named == new["fingerprint"]:
        rec["match"] = True
        return doc, rec, []
    rec["match"] = False
    if old is None:
        return doc, rec, [f"the file was written for packet {named}, this packet is {new['fingerprint']} (reading commit "
                          f"{new.get('reading_commit')}): the question and finding ids of the two do not agree. Write the file against this "
                          f"packet, or give the packet the reader looked at (--reader-packet) so that the ids are mapped by their text"]
    qmap_new, fmap_new = _inverse(new["question_prints"]), _inverse(new["finding_prints"])
    used: dict = {}

    def mapped(old_id: str, old_prints: dict, new_inv: dict, key: str) -> str:
        pr = old_prints.get(old_id)
        cands = new_inv.get(pr) if pr else None
        if not cands:
            rec["gone"].append(old_id)
            return f"{old_id}@gone"
        # ids of identical prints are taken in order (the n-th identical question of the old packet is the n-th of the new one)
        same_old = [i for i in old_prints if old_prints[i] == pr]
        k = same_old.index(old_id) if old_id in same_old else 0
        new_id = cands[min(k, len(cands) - 1)]
        used[(key, old_id)] = new_id
        if new_id != old_id:
            rec["remapped"][old_id] = new_id
        return new_id

    out = json.loads(json.dumps(doc))
    for p in out.get("proposals") or []:
        a = p.get("answer") if isinstance(p.get("answer"), dict) else None
        if a is None:
            continue
        if p.get("kind") == "question_answer" and isinstance(a.get("question"), str):
            a["question"] = mapped(a["question"], old["question_prints"], qmap_new, "q")
            inner = a.get("answer") if isinstance(a.get("answer"), dict) else None
            if inner and isinstance(inner.get("finding"), str):
                inner["finding"] = mapped(inner["finding"], old["finding_prints"], fmap_new, "f")
        if p.get("kind") == "finding_verdict" and isinstance(a.get("finding"), str):
            a["finding"] = mapped(a["finding"], old["finding_prints"], fmap_new, "f")
    return out, rec, []
