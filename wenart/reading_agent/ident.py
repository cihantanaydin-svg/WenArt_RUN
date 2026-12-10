"""The identity of a packet (review of 10 Dec 2026, B4): what ties a proposals file to the packet its reader looked at.

The ids of a packet (``q012``, ``sc031``, ``lf_004``) follow the sort order of one reading; a packet made from another reading (a fresh
one, another commit) numbers them again. A proposals file written against one packet and measured against another would answer the wrong
question without any error. So the packet carries a ``fingerprint`` (``packet.json``, a line of ``packet.md``) and a print per question and
per finding; the reader copies the fingerprint into the file as ``"packet": {"fingerprint": ..., "commit": ...}``; ``bind`` (called by
``verify``) refuses a file whose fingerprint is not the packet's, or, when it is given the packet the reader looked at (``--reader-packet``),
maps the question and finding ids it names by print: identical text, kind, place and points, the same question; else (the second tier,
review of 10 Dec 2026 pass 2, B2) by the same kind, level, things pointed at and draft answer AND the same drawn thing: the same place after
the two readings' level registrations are composed (``ident_place_tol_m``), or, for a question with no place, the same region box, and the
same measured extent where the question has one (``ident_extent_tol``); when exactly one pair matches both ways. Anything else stays
``<id>@gone``.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Optional

PRINT_LEN = 12
VERSION = 4      # the version of the identity formula (prints and fingerprint); it is in the fingerprint, so a formula that changes cannot be mistaken for the old one
#              4 (review pass 5): a self-check finding's element ids hold its locator (``draft.check_rows``), the ids of a finding mean more than in 3


def _h(obj) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:PRINT_LEN]


def _place(v):
    return [round(float(x), 1) for x in v] if isinstance(v, (list, tuple)) and len(v) == 2 else None


PACKET_NUMBERED = frozenset({"finding", "completion", "image", "question", "id", "loop_id", "crop"})
# the keys of a question's draft answer that name a thing by the numbering of this packet (a self-check question carries the id of its
# finding, a completion question the id of its completion): never part of an identity (review of 10 Dec 2026, round R3, cause 1)


def _stable(obj):
    """``obj`` (a draft answer) without the keys of ``PACKET_NUMBERED`` at its top level: what it says apart from where this packet numbers it.
    A drawn thing's id deeper in it (a title text of a region split) is a drawn id and stays."""
    if isinstance(obj, dict):
        return {k: v for k, v in obj.items() if k not in PACKET_NUMBERED}
    return obj


def _unnumbered(text, row) -> str:
    """A finding's message without the number its check gave the place (RC7 words ``place 4: ...``): that number follows the order of
    this reading's places, not the drawing (``reading_check.unnumbered_message``, the same rule that finds a refuted finding again)."""
    from wenart.reading_check import unnumbered_message

    return unnumbered_message(text, (row or {}).get("place"))


def question_print(q: dict, why: Optional[str] = None) -> str:
    """What makes a question the same question in another packet: its kind, level, the ids of drawn things it points at, its place, its text
    and its draft answer less the ids of this packet's numbering (never its number, its image, its finding or completion id). What a
    self-check finding is (its rule) is no part of it, since a commit may add a rule to a check: the question's text holds the finding's message,
    and ``same_question`` tests the rule apart."""
    return _h({"kind": q.get("kind"), "level": q.get("level"), "points_at": list(q.get("points_at") or []), "place": _place(q.get("place")),
               "why": q.get("why") if why is None else why, "draft_answer": _stable(q.get("draft_answer"))})


def question_loose(q: dict) -> str:
    """The question without its text and place: the same kind, level, ids pointed at and draft answer (less this packet's numbering). A second
    reading of the same drawing words the same question with other numbers (a distance, an area); this is what stays. What the finding of a
    self-check question is (its rule) is tested apart (``same_question``): a commit that adds a rule to a check must not split its identities."""
    return _h({"kind": q.get("kind"), "level": q.get("level"), "points_at": sorted(q.get("points_at") or []), "draft_answer": _stable(q.get("draft_answer"))})


def what_of(source: str, row: dict):
    """What a finding is beyond its check: a loop finding's ``kind``; a self-check finding's ``kind`` (the draft writes it for every row: the
    rule, else the claim of the finding, None when it has neither), for a draft that has no ``kind`` the rule or claim itself."""
    if source != "self_check":
        return row.get("kind")
    return row.get("kind") if "kind" in row else (row.get("rule") or row.get("claim"))


def _compatible(a, b) -> bool:
    """Two ``what`` agree when they are equal or one is unknown (an earlier commit's row has none)."""
    return a is None or b is None or a == b


def _words(text) -> set:
    """The words of a message: the tokens with no digit and no underscore (an id such as ``f_L0_020`` or a rule name is a name, not a word: its
    fragments inflate the share two messages have in common)."""
    return {t for t in re.findall(r"\w+", str(text or "").lower()) if "_" not in t and not any(c.isdigit() for c in t)}


def _what_agrees(a: dict, b: dict, p: dict) -> bool:
    """Do the rules of two facts agree? Both known: equal. Both unknown: yes (nothing tells them apart). One unknown (an earlier commit's row
    has no rule): the messages, less their numbers, share their words (``ident_message_words_min`` of the words of both), else the one rule may
    be another rule of the same check that happens to lie at the same place (review of 10 Dec 2026, pass 3, smaller 2)."""
    wa, wb = a.get("what"), b.get("what")
    if wa is None and wb is None:
        return True
    if wa is not None and wb is not None:
        return wa == wb
    xa, xb = _words(a.get("message")), _words(b.get("message"))
    return bool(xa and xb) and len(xa & xb) / len(xa | xb) >= p["ident_message_words_min"]


def finding_loose(source: str, row: dict) -> str:
    """The group a finding of another packet may belong to: its source, check, level (and for a loop finding its kind); the same drawn thing
    and a compatible ``what`` are tested apart (``same_finding``)."""
    return _h({"source": source, "check": row.get("check"), "kind": row.get("kind") if source != "self_check" else None, "level": row.get("level")})


def finding_print(source: str, row: dict) -> str:
    """The same for a finding of the self-check or the loop: check, a loop finding's kind (a self-check finding's rule is tested apart:
    ``same_finding``), level, message (less the number of its place), elements and
    place; never its id."""
    return _h({"source": source, "check": row.get("check"), "what": what_of(source, row) if source != "self_check" else None, "level": row.get("level"),
               "message": _unnumbered(row.get("message") or row.get("description"), row)[:300],
               "element_ids": list(row.get("element_ids") or [])[:12], "place": _place(row.get("place") or row.get("at"))})


def _point(row: dict):
    """The point a row stands at (a pair in ``place`` or ``at``), building metres of its packet's reading; None for a row of no place."""
    for k in ("place", "at"):
        v = row.get(k)
        if isinstance(v, (list, tuple)) and len(v) == 2:
            return [round(float(v[0]), 3), round(float(v[1]), 3)]
    return None


def _frames(draft: dict) -> dict:
    """``{level: {"shift": [x, y], "rot": degrees}}``: how each level of this reading was registered (the building metres of a row are
    these)."""
    out = {}
    for lv in draft.get("levels") or []:
        reg = lv.get("registration") or {}
        sh = reg.get("shift_m")
        out[lv.get("id")] = {"shift": [float(sh[0]), float(sh[1])] if isinstance(sh, (list, tuple)) and len(sh) == 2 else [0.0, 0.0],
                             "rot": float(reg.get("rotation_deg") or 0.0)}
    return out


def _regions(draft: dict) -> dict:
    """``{region id: {"file", "box" (drawing units), "m" (metres per unit)}}``: the region boxes of this reading."""
    out = {}
    for r in draft.get("regions") or []:
        box, bm = r.get("box"), r.get("box_m")
        if isinstance(box, (list, tuple)) and len(box) == 4 and isinstance(bm, (list, tuple)) and len(bm) == 2 and box[2] != box[0]:
            out[r.get("id")] = {"file": r.get("file"), "box": [float(x) for x in box], "m": abs(float(bm[0]) / (float(box[2]) - float(box[0])))}
    return out


def identity(draft: dict, questions: list) -> dict:
    """``{"fingerprint", "reading_commit", "question_prints": {id: print}, "finding_prints": {id: print}, "question_loose", "finding_loose",
    "frames", "regions", "question_facts", "finding_facts"}`` of a packet's draft and questions. The facts are what ``same_thing`` compares."""
    rows_by_id = {}
    for r in (draft.get("self_check") or {}).get("findings") or []:
        rows_by_id[r.get("id")] = ("self_check", r)
    for r in (draft.get("loop_findings") or {}).get("rows") or []:
        rows_by_id[r.get("id")] = ("loop", r)
        if r.get("loop_id"):                                    # a row with no loop id must not become "the finding" of every question that names none
            rows_by_id.setdefault(r["loop_id"], ("loop", r))

    def about(q):
        """``(row, what, source)`` of the finding a question is about."""
        src, row = (rows_by_id.get(q.get("finding")) if q.get("finding") else None) or (None, None)
        return row, (what_of(src, row) if row is not None else None), src

    qp = {q["id"]: question_print(q, _unnumbered(q.get("why"), about(q)[0])) for q in questions if q.get("id")}
    ql = {q["id"]: question_loose(q) for q in questions if q.get("id")}
    measured = {c.get("id"): c.get("measured") for c in draft.get("completions") or []}
    qf = {q["id"]: {"place": _point(q), "region": q.get("region"), "level": q.get("level"),
                    "measured": measured.get(q.get("completion")) if q.get("kind") == "completion" else None,
                    "extent": q.get("kind") == "completion", "what": about(q)[1],
                    "rule": about(q)[1] if about(q)[2] == "self_check" else None, "message": _unnumbered(q.get("why"), about(q)[0])}
          for q in questions if q.get("id")}
    fp, fl, ff, alias = {}, {}, {}, {}
    rows = [("self_check", r) for r in (draft.get("self_check") or {}).get("findings") or []] + \
           [("loop", r) for r in (draft.get("loop_findings") or {}).get("rows") or []]
    for src, r in rows:
        if not r.get("id"):
            continue
        facts = {"place": _point(r), "elements": sorted(r.get("element_ids") or [])[:12], "level": r.get("level"), "what": what_of(src, r),
                 "rule": what_of(src, r) if src == "self_check" else None,
                 "message": _unnumbered(r.get("message") or r.get("description"), r)}
        fp[r["id"]], fl[r["id"]], ff[r["id"]] = finding_print(src, r), finding_loose(src, r), facts
        if src == "loop" and r.get("loop_id") and r["loop_id"] != r["id"]:
            alias[r["loop_id"]] = r["id"]            # the loop's own id of the row: a name of the same finding, no second finding
    whole = _h({"reading_commit": draft.get("reading_commit"), "questions": sorted((k, v, qf[k]["what"]) for k, v in qp.items()),
                "findings": sorted((k, v, ff[k]["what"]) for k, v in fp.items())})          # the rule of a row is part of the packet, not of its print
    return {"version": VERSION, "fingerprint": f"i{VERSION}-{whole}", "reading_commit": draft.get("reading_commit"), "question_prints": qp, "finding_prints": fp,
            "question_loose": ql, "finding_loose": fl, "frames": _frames(draft), "regions": _regions(draft), "question_facts": qf,
            "finding_facts": ff, "finding_alias": alias}


def _counts(folder: Path, draft: dict) -> dict:
    """The counts ``packet.make`` writes to ``packet.json`` (``counts``), measured on the folder's files; ``images`` only when ``images.json`` is there."""
    out = {"regions": len(draft.get("regions") or []), "levels": len(draft.get("levels") or []), "stairs": len(draft.get("stairs") or []),
           "completions": len(draft.get("completions") or []), "self_check_findings": len((draft.get("self_check") or {}).get("findings") or []),
           "loop_findings_open": (draft.get("loop_findings") or {}).get("open")}
    try:
        # the zoom crops the measure step appends after the packet was made are no part of the packet's images
        out["images"] = len([k for k in json.loads((folder / "images.json").read_text(encoding="utf-8")) if not str(k).startswith("zoom-")])
    except (OSError, ValueError, TypeError):
        pass
    return out


def of_folder(folder) -> dict:
    """The identity of the packet in a folder (its ``draft.json`` and ``questions.json``), the prints always computed from those files.

    The fingerprint stored in ``packet.json`` is trusted in one case only (review of 10 Dec 2026, B2'): a packet made before the formula had a
    version (a stored value with no ``i<VERSION>-`` prefix) whose ``packet.json`` names the same project and reading commit and the same number
    of questions as the files: that value is the folder's fingerprint (``stored`` true), the proposals written for the packet name it. A stored
    value of this formula that is not the computed one means the files changed after ``packet.json`` was written (a copied or left-over file,
    a rebuild that stopped half way): the identity carries ``stale`` (the reason) and ``bind`` refuses it. Nothing else is taken on trust."""
    f = Path(folder)
    draft = json.loads((f / "draft.json").read_text(encoding="utf-8"))
    qs = (json.loads((f / "questions.json").read_text(encoding="utf-8")) or {}).get("questions") or []
    ident = identity(draft, qs)
    try:
        pj = json.loads((f / "packet.json").read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        pj = {}
    stored = pj.get("fingerprint") if isinstance(pj, dict) else None
    if not (isinstance(stored, str) and stored) or stored == ident["fingerprint"]:
        return ident
    if stored.startswith(f"i{VERSION}-"):
        return dict(ident, stale=f"packet.json of {f} names {stored} but its files make {ident['fingerprint']}: the files changed after it was written "
                                 f"(a copied packet.json, or a rebuild that stopped half way); make the packet again")
    mine = {"project": draft.get("project"), "reading_commit": draft.get("reading_commit"), "questions": len(qs)}
    theirs = {"project": pj.get("project"), "reading_commit": pj.get("reading_commit"), "questions": (pj.get("counts") or {}).get("questions")}
    own = _counts(f, draft)
    for k, v in (pj.get("counts") or {}).items():          # every other count the legacy manifest stores is the files' own too
        if k in own and k != "questions":
            mine[k], theirs[k] = own[k], v
    if mine != theirs:
        return dict(ident, stale=f"packet.json of {f} (fingerprint {stored}, an earlier formula) is of {theirs}, its files are of {mine}: it is not this "
                                 f"packet's; make the packet again")
    return dict(ident, fingerprint=stored, computed_fingerprint=ident["fingerprint"], stored=True)


def line_md(ident: dict, commit: Optional[str]) -> str:
    """The line of ``packet.md`` that says what to copy into the proposals file."""
    return (f"- packet identity: copy `\"packet\": {{\"fingerprint\": \"{ident['fingerprint']}\", \"commit\": \"{commit or ident.get('reading_commit') or ''}\"}}` "
            f"into your proposals file (code refuses a file written for another packet: the ids of two packets do not agree)")


def _inverse(prints: dict) -> dict:
    out: dict = {}
    for k, v in prints.items():
        out.setdefault(v, []).append(k)
    return out


def _numbers(d) -> dict:
    return {k: float(v) for k, v in (d or {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)}


def _place_agrees(a: dict, b: dict, old: dict, new: dict, p: dict) -> Optional[bool]:
    """Do the places of two facts agree once the level registrations of the two readings are composed? None when one has no place."""
    if not a.get("place") or not b.get("place"):
        return None
    lv = a.get("level")
    if lv != b.get("level"):
        return False
    fo, fn = (old.get("frames") or {}).get(lv), (new.get("frames") or {}).get(lv)
    if fo and fn:
        if abs(fo["rot"] - fn["rot"]) > 1e-6:
            return False
        dx, dy = fn["shift"][0] - fo["shift"][0], fn["shift"][1] - fo["shift"][1]
    else:
        dx = dy = 0.0
    return math.hypot(a["place"][0] + dx - b["place"][0], a["place"][1] + dy - b["place"][1]) <= p["ident_place_tol_m"]


def _region_agrees(a: dict, b: dict, old: dict, new: dict, p: dict) -> bool:
    ro, rn = (old.get("regions") or {}).get(a.get("region")), (new.get("regions") or {}).get(b.get("region"))
    if not ro or not rn or ro["file"] != rn["file"]:
        return False
    tol = p["ident_place_tol_m"]
    return all(abs(x - y) * ro["m"] <= tol for x, y in zip(ro["box"], rn["box"]))


def same_question(a: dict, b: dict, old: dict, new: dict, p: dict) -> bool:
    """Two questions of the same group (kind, level, things pointed at, draft answer) are the same drawn thing: the same place, or with no place
    the same region box; and the same measured extent where the question has one (a completion): its numbers agree. A question whose
    extent one packet does not carry is not shown to be the same."""
    if not _what_agrees(a, b, p):
        return False
    where = _place_agrees(a, b, old, new, p)
    if where is False or (where is None and not _region_agrees(a, b, old, new, p)):
        return False
    if a.get("extent") or b.get("extent"):
        ma, mb = _numbers(a.get("measured")), _numbers(b.get("measured"))
        keys = sorted(set(ma) & set(mb))
        if not keys:
            return False
        for k in keys:
            if abs(ma[k] - mb[k]) > max(p["ident_extent_floor"], p["ident_extent_tol"] * max(abs(ma[k]), abs(mb[k]))):
                return False
    return True


def same_finding(a: dict, b: dict, old: dict, new: dict, p: dict) -> bool:
    """Two findings of the same group (source, check or kind, level) are the same: the same place after the registrations, else (one has no
    place) the same non-empty list of element ids, else, ONLY when ``old`` is a packet of an earlier formula (its fingerprint has not this
    ``VERSION``'s prefix: the locator of a finding landed in its element ids with version 4, review pass 4, P4-1; pass 5, item 2), the same message
    (``_unnumbered``: less the number its check gave its place, nothing else) when one of the two lists is empty. Two packets of this formula
    have the same ids for the same finding: a located finding is not an unlocated one."""
    if not _what_agrees(a, b, p):
        return False
    where = _place_agrees(a, b, old, new, p)
    if where is not None:
        return where
    ea, eb = a.get("elements"), b.get("elements")
    if ea and ea == eb:
        return True
    earlier = not str((old or {}).get("fingerprint") or "").startswith(f"i{VERSION}-")
    return earlier and (not ea or not eb) and bool(a.get("message")) and a.get("message") == b.get("message")


def bind(doc: dict, new: dict, old: Optional[dict] = None, p: Optional[dict] = None, allow_unnamed: bool = True) -> tuple:
    """``(doc, record, problems)``: the proposals ``doc`` bound to the packet whose identity is ``new``. ``old`` is the identity of the
    packet the reader looked at (given by the caller), else None. Rules:

    - the file names a fingerprint (``packet.fingerprint``); with ``old`` it must be old's (else a problem: the file and ``--reader-packet``
      are two packets); a file that names none is refused when ``allow_unnamed`` is False;
    - a file that names none and has no ``old`` is not checked (``record['checked']`` false, said in the feedback), when ``allow_unnamed``;
    - the named fingerprint equals the packet's: bound, nothing changes;
    - it differs: with ``old`` the question and finding ids of the proposals are mapped to the ids of this packet (``same_question``,
      ``same_finding``; a finding named by its question id goes through the question map); an id with no counterpart becomes ``<id>@gone``
      and is rejected by its proposal; with no ``old`` the file is refused (a problem).
    """
    if p is None:
        from wenart.reading_agent import params

        p = params()
    own = (doc.get("packet") or {}).get("fingerprint") if isinstance(doc.get("packet"), dict) else None
    for who, ident in (("this packet", new), ("--reader-packet", old)):
        if ident and ident.get("stale"):
            return doc, {"checked": False, "file_fingerprint": own, "packet_fingerprint": new["fingerprint"], "remapped": {}, "gone": []}, [
                f"{who}: {ident['stale']}"]
    if own and old and own != old["fingerprint"]:
        return doc, {"checked": True, "file_fingerprint": own, "packet_fingerprint": new["fingerprint"], "remapped": {}, "gone": [], "match": False}, [
            f"the file names packet {own} but --reader-packet is packet {old['fingerprint']}: the reader looked at one of them, not both"]
    if not own and not allow_unnamed:
        return doc, {"checked": False, "file_fingerprint": None, "packet_fingerprint": new["fingerprint"], "remapped": {}, "gone": []}, [
            "the file names no packet (no \"packet\" field): copy the packet identity line of packet.md into it, or pass --allow-unnamed-packet "
            "to take the ids as they stand"]
    named = own or (old or {}).get("fingerprint")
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

    def loose(old_id: str, old_loose: dict, new_loose: dict, old_facts: dict, new_facts: dict, test) -> Optional[str]:
        """The one id of this packet that is the same thing as ``old_id``, and that has no other id of the old packet that is the same
        thing, else None."""
        key = (old_loose or {}).get(old_id)
        a = (old_facts or {}).get(old_id)
        if not key or not a:
            return None
        cands = [i for i, k in new_loose.items() if k == key and test(a, (new_facts or {}).get(i) or {}, old, new, p)]
        if len(cands) != 1:
            return None
        back = [i for i, k in (old_loose or {}).items() if k == key and test((old_facts or {}).get(i) or {}, (new_facts or {}).get(cands[0]) or {}, old, new, p)]
        return cands[0] if back == [old_id] else None

    def mapped(old_id: str, old_prints: dict, new_inv: dict, old_loose: dict, new_loose: dict, old_facts: dict, new_facts: dict, test) -> str:
        pr = old_prints.get(old_id)
        cands = new_inv.get(pr) if pr else None
        same_old = [i for i in old_prints if old_prints[i] == pr] if pr else []
        exact = bool(cands) and len(cands) == len(same_old)       # identical prints are matched by position only when both packets hold as many
        if exact:
            a_ = (old_facts or {}).get(old_id) or {}
            b_ = (new_facts or {}).get(cands[same_old.index(old_id)]) or {}
            # two rules of a check with one message, level, elements and place are two findings (a loop finding's kind is in its print already;
            # a question about one is re-kinded when the loop is run again, the same question text stays the same question)
            exact = _compatible(a_.get("rule"), b_.get("rule"))
        if not exact:
            hit = loose(old_id, old_loose, new_loose, old_facts, new_facts, test)
            if hit:
                rec.setdefault("loose", []).append(old_id)
                rec["remapped"][old_id] = hit
                return hit
            rec["gone"].append(old_id)
            return f"{old_id}@gone"
        # ids of identical prints, as many in both packets, are taken in order (the n-th of the old packet is the n-th of the new one)
        new_id = cands[same_old.index(old_id)]
        if new_id != old_id:
            rec["remapped"][old_id] = new_id
        return new_id

    def map_q(old_id: str) -> str:
        return mapped(old_id, old["question_prints"], qmap_new, old.get("question_loose"), new.get("question_loose") or {},
                      old.get("question_facts"), new.get("question_facts"), same_question)

    def map_f(old_id: str) -> str:
        old_id = (old.get("finding_alias") or {}).get(old_id, old_id)         # the loop's id of a row names the row
        if old_id in old["question_prints"]:                      # a finding named by its question id goes through the question map first
            return map_q(old_id)
        return mapped(old_id, old["finding_prints"], fmap_new, old.get("finding_loose"), new.get("finding_loose") or {},
                      old.get("finding_facts"), new.get("finding_facts"), same_finding)

    out = json.loads(json.dumps(doc))
    for pr_ in out.get("proposals") or []:
        a = pr_.get("answer") if isinstance(pr_.get("answer"), dict) else None
        if a is None:
            continue
        if pr_.get("kind") == "question_answer" and isinstance(a.get("question"), str):
            a["question"] = map_q(a["question"])
            inner = a.get("answer") if isinstance(a.get("answer"), dict) else None
            if inner and isinstance(inner.get("finding"), str):
                inner["finding"] = map_f(inner["finding"])
        if pr_.get("kind") == "finding_verdict" and isinstance(a.get("finding"), str):
            a["finding"] = map_f(a["finding"])
    return out, rec, []
