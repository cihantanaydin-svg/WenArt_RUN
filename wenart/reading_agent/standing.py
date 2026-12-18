"""The standing decisions: what the project's published ``accepted.json`` already decided (round R4, cause 8).

Why: the packet of a round is made on the PINNED reading (the published decisions applied), so what a published decision answered is no
longer a question of the packet; a reader that writes only what is still open produced an ``accepted.json`` without them, and ``publish``
replaced the whole file: the project lost its stacking anchors (real19: three critical RC2, "L1, L2, L3 do not stack on L0"). Silence must
never drop a decision.

What: 1. ``standing_doc`` / ``write`` (``packet``): every decision of the published file as a standing item ``st001``... in
``standing.json`` and in ``packet.md``; the reader may veto one with a reason (proposal kind ``standing_veto``).
2. ``inheritable`` (``verify``): every standing item that is not vetoed, not answered again by the reader and still fits is verified by code
against the packet (the very check of its kind) and, when it holds, carried into the round's verdicts and so into ``accepted.json`` with the
label ``inherited`` (the round it came from); one that no longer fits is dropped with the reason (``apply.md``).
3. The gate compares the applied reading with the one the published file gives at the same commit (``gate``), and ``publish`` refuses a
file whose gate lacks that comparison.

No model, no HTTP. Pure code over files.
"""
from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Optional

from wenart.reading_agent import pointed as PT
from wenart.reading_agent.source import read_json, read_json_or_none, write_json

STANDING_NAME = "standing.json"
STANDING_VERSION = 1


def resolve_results_dir(project: str, results_dir=None) -> tuple:
    """``(folder, note)``: the folder that holds ``<project>/accepted.json`` for ``results_dir`` (None: ``results/reading_agent``). A user who passes
    ``results/`` (the folder that holds ``reading_agent/``) instead of ``results/reading_agent`` is resolved to the child when the given folder has no
    ``<project>/accepted.json`` and the child folder exists; ``note`` then says so (it is logged and printed by the commands), else None (UL877)."""
    from wenart.ingest import agent_reading as AGR

    if not results_dir:
        return AGR.RESULTS_DIR, None
    given = Path(results_dir)
    child = given / "reading_agent"
    if not (given / project / AGR.ACCEPTED_NAME).is_file() and child.is_dir():
        note = (f"the results folder {given.as_posix()} holds a reading_agent/ folder and no {project}/{AGR.ACCEPTED_NAME}: "
                f"resolved to {child.as_posix()} (name that folder, results/reading_agent, to skip this)")
        logging.getLogger(__name__).info(note)
        return child, note
    return given, None


def published_looked_at(project: str, results_dir=None) -> Path:
    """The path ``published_path`` looks at (after the resolution), for a refusal that names it."""
    from wenart.ingest import agent_reading as AGR

    return resolve_results_dir(project, results_dir)[0] / project / AGR.ACCEPTED_NAME


def published_path(project: str, results_dir=None) -> Optional[Path]:
    """The published ``accepted.json`` of ``project`` (``results/reading_agent/<project>/`` or ``results_dir/<project>/``; a ``results_dir`` that
    holds a ``reading_agent/`` folder instead is resolved to it, ``resolve_results_dir``), None when there is none."""
    p = published_looked_at(project, results_dir)
    return p if p.is_file() else None


def published_doc(project: str, results_dir=None) -> Optional[dict]:
    """The published decisions of ``project`` when the file is there and keeps its contract, else None."""
    from wenart.schema import contracts as C

    path = published_path(project, results_dir)
    doc = read_json_or_none(path) if path else None
    if not isinstance(doc, dict) or C.check_accepted(doc) or doc.get("project") not in (None, project):
        return None
    return doc


def inner_kind(d: dict) -> str:
    """What a decision answers: its kind, or for a ``question_answer`` the kind it answered as."""
    if d.get("kind") == "question_answer":
        return str((d.get("answer") or {}).get("as") or "keep")
    return str(d.get("kind"))


def origin_of(d: dict) -> dict:
    """``{"round", "id"}``: where a decision first came from (a decision inherited twice keeps its first round and id)."""
    inh = d.get("inherited") or {}
    return {"round": int(inh.get("round") or d.get("round") or 0), "id": str(inh.get("from") or d.get("id"))}


def standing_doc(project: str, results_dir=None) -> dict:
    """``standing.json``: one item per decision of the published file, ``{id: st001, from, round, kind, op, points_at, what, label,
    decision}`` (the decision whole, so a later round verifies it without the file)."""
    pub = published_doc(project, results_dir)
    path = published_path(project, results_dir)
    items = []
    for k, d in enumerate((pub or {}).get("decisions") or [], 1):
        o = origin_of(d)
        items.append({"id": f"st{k:03d}", "from": o["id"], "round": o["round"], "kind": inner_kind(d), "op": (d.get("effect") or {}).get("op"),
                      "points_at": list(d.get("points_at") or []), "what": str(d.get("message") or "")[:200], "label": d.get("label"),
                      "decision": d})
    return {"version": STANDING_VERSION, "project": project, "published_round": (pub or {}).get("round"),
            "published_commit": (pub or {}).get("reading_commit"),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest() if path else None, "standing": items}


def write(out: Path, project: str, results_dir=None) -> dict:
    doc = standing_doc(project, results_dir)
    write_json(Path(out) / STANDING_NAME, doc)
    return doc


def load(packet, project: str, results_dir=None) -> dict:
    """The standing items of a packet: its own ``standing.json`` (what the reader saw); a packet made before this file existed reads the
    published file now."""
    doc = read_json_or_none(Path(packet) / STANDING_NAME)
    return doc if isinstance(doc, dict) and isinstance(doc.get("standing"), list) else standing_doc(project, results_dir)


def md(doc: dict) -> list:
    """The lines of ``packet.md`` that list the standing items."""
    items = doc.get("standing") or []
    if not items:
        return ["- standing decisions: none (the project has no published `accepted.json`)"]
    lines = [f"- **standing decisions: {len(items)}** (`standing.json`, the published file of round {doc.get('published_round')}). The packet is made "
             "on the reading that already has them, so their questions are gone. They STAY unless you veto one: every one that is not vetoed, "
             "not answered again by a proposal of yours and still fits the drawing (code measures it again) is carried into this round's "
             "`accepted.json` as `inherited`; a proposal of kind `standing_veto` pointing at its `st` id with a reason removes it. "
             "A veto that opens a finding (a stack that breaks) makes the round's gate fall. A standing decision on a wall, opening or room that another decision "
             "MADE (`w_L0_a3`: the third agent wall of a run) is found by that decision (`made_by`) and its place, never by the number, which follows the "
             "order of one run; the id it has now is in its message."]
    return lines


def table_md(doc: dict) -> list:
    items = doc.get("standing") or []
    if not items:
        return []
    out = ["", "## Standing decisions (the published file)", "", "| id | from | round | answers | what the drawing said |", "|---|---|---|---|---|"]
    for it in items:
        out.append(f"| {it['id']} | {it['from']} | {it['round']} | {it['kind']} ({it['op']}) {', '.join(it['points_at'])[:40]} | "
                   f"{str(it['what']).replace('|', '/')[:120]} |")
    return out


def _key(kind: str, points_at: list, answer) -> tuple:
    finding = (answer or {}).get("finding") if kind == "finding_verdict" else None
    return (kind, tuple(sorted(points_at or [])), finding)


def _finding_matches(cx, fp: dict) -> list:
    """The ids in this packet of the findings that fit the ``fingerprint`` of a published verdict (``verify.finding_print``): the same source, check,
    level, message (less its place number) and place (within ``ident_place_tol_m``), and the same element ids, else (the row names MORE elements than the
    fingerprint of an older file: a finding's locator lands in its element ids now, review pass 4, P4-1) a superset of them. When some rows have the
    very same element ids, only those are returned (review pass 5, item 1: an old fingerprint with no ids and no place is a subset of every row of its
    message, none of which it names)."""
    import math

    from wenart.reading_agent import verify as V

    if not isinstance(fp, dict):
        return []
    tol = float(cx.p.get("ident_place_tol_m", 0.5))
    want = set(fp.get("element_ids") or [])
    exact, loose = [], []
    for src_name, rows in (("self_check", (cx.draft.get("self_check") or {}).get("findings") or []),
                           ("loop", (cx.draft.get("loop_findings") or {}).get("rows") or [])):
        if src_name != fp.get("source"):
            continue
        for r in rows:
            q = V.finding_print(src_name, r)
            have = set(q.get("element_ids") or [])
            if any(q.get(k) != fp.get(k) for k in ("check", "level", "message")) or not want <= have:
                continue
            a, b = q.get("place"), fp.get("place")
            if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) == len(b) == 2 and math.hypot(a[0] - b[0], a[1] - b[1]) > tol:
                continue
            (exact if have == want else loose).append(r.get("id"))
    return exact or loose


def _finding_match(cx, fp: dict) -> Optional[str]:
    """The id in this packet of the finding a published verdict judged, None when the packet holds none or more than one fits (``_finding_matches``):
    the first of several would be a verdict on a finding it never judged."""
    found = _finding_matches(cx, fp)
    return found[0] if len(found) == 1 else None


WALL_BUILDING = ("wall", "glazed_wall")         # the answers of a ``line_role`` that build the wall on the line set


def _alias(old: dict, old_answer, twin: Optional[dict]) -> str:
    """Round R10 review (S1): the reader answers a standing decision again, on the same thing, with the same role (a ``glazed_wall`` answers the wall it builds
    too): what the new decision makes is what the old one made, so it takes over the old key. The key goes in ``twin['alias_of']`` (``verify.verdict_of``
    writes it to the effect; ``agent_build.made_fields`` to the thing as ``made_by_alias``), so a record that names the old maker finds the thing. Returns the
    text for the reason of the skip."""
    if not twin or (twin.get("kind") == "standing_veto"):
        return ""
    new_answer = (twin.get("answer") or {}).get("answer") if twin.get("kind") == "question_answer" else twin.get("answer")
    a, b = ((old_answer or {}).get("role"), (new_answer or {}).get("role")) if isinstance(old_answer, dict) and isinstance(new_answer, dict) else (old_answer, new_answer)
    same = a == b or (a in WALL_BUILDING and b in WALL_BUILDING)
    if not same:
        return ""
    from wenart.ingest import agent_build as AB

    key = AB.maker_key({"id": old.get("id"), "round": old.get("round"), "inherited": old.get("inherited")})
    keys = [k for k in [key] + list((old.get("effect") or {}).get("alias_of") or []) if k]
    have = list(twin.get("alias_of") or [])
    twin["alias_of"] = have + [k for k in keys if k not in have]
    return f" (it takes over the maker key {', '.join(keys)}: a record naming that maker finds what this decision makes)"


def inheritable(cx, standing: dict, proposals: list, vetoed: dict) -> tuple:
    """``(recs, metas, skipped)``: the standing items to verify again, as proposals (``id`` ``i<round>_<id>``) with the item each came from,
    and the items left out with the reason (vetoed by the reader, answered again by it, a finding no longer in the packet).
    ``vetoed``: ``{standing id: the veto proposal}``."""
    mine = {_key(inner_of_proposal(p), p.get("points_at"), (p.get("answer") or {}).get("answer") if p.get("kind") == "question_answer"
                 else p.get("answer")): p["id"] for p in proposals if p.get("kind") != "standing_veto"}
    taken = {p["id"] for p in proposals}
    by_id = {p["id"]: p for p in proposals}
    recs, metas, skipped = [], [], []
    known = PT.known_places([it["decision"] for it in standing.get("standing") or []])
    makers = PT.known_makers([it["decision"] for it in standing.get("standing") or []])    # round R10 (cause 1): who built what, for files that predate ``made_by``
    for it in standing.get("standing") or []:
        d = it["decision"]
        if it["id"] in vetoed:
            skipped.append({"standing": it["id"], "from": it["from"], "round": it["round"], "why": f"vetoed by the reader ({vetoed[it['id']]['id']}): "
                            f"{(vetoed[it['id']].get('answer') or {}).get('because')}", "how": "vetoed"})
            continue
        kind = it["kind"]
        ans = (d.get("answer") or {}).get("answer") if d.get("kind") == "question_answer" else d.get("answer")
        points = list(d.get("points_at") or [])
        if kind == "finding_verdict":
            found = _finding_matches(cx, (d.get("effect") or {}).get("fingerprint"))
            if len(found) != 1:
                skipped.append({"standing": it["id"], "from": it["from"], "round": it["round"], "how": "dropped",
                                "why": ("the finding it judged is not in this packet (it is gone, or changed beyond its fingerprint): nothing to judge" if not found else
                                        f"ambiguous: {len(found)} findings of this packet fit its fingerprint ({', '.join(found[:4])}) and it names none of them "
                                        f"by an element or a place: it is not carried to one of them")})
                continue
            new = found[0]
            ans = dict(ans or {}, finding=new)
        twin = mine.get(_key(kind, points, ans))
        if twin:
            skipped.append({"standing": it["id"], "from": it["from"], "round": it["round"], "how": "superseded",
                            "why": f"the reader answers it again as {twin}" + _alias(d, ans, by_id.get(twin))})
            continue
        if kind != "keep" and PT.consumed(cx.src, d):
            # round R6 (cause 3; review pass 1, finding 9): a thing it points at was consumed by a decision of the published file (a merge, a wall taken
            # out), so it is no thing of the pinned reading. The decision is measured on the reading without the agent's decisions, by its own ids
            # (``verify``), never taken as it stands: a stale merge is refused there
            rid = f"i{it['round']}_{it['from']}"[:32]
            while rid in taken:
                rid += "x"
            taken.add(rid)
            meta = {"standing": it["id"], "from": it["from"], "round": it["round"], "decision": d, "rid": rid, "kind": kind, "points": points, "moved": {},
                    "consumed": PT.consumed(cx.src, d)}
            meta["rec"] = {"id": rid, "kind": kind, "points_at": points, "answer": ans,
                           "reason": str(d.get("reason") or d.get("message") or "standing")[:300],
                           "confidence": d.get("confidence") if isinstance(d.get("confidence"), (int, float)) else 0.5,
                           **({"alias_of": list((d.get("effect") or {}).get("alias_of"))} if (d.get("effect") or {}).get("alias_of") else {})}      # review C5: a decision that took over a maker key keeps it when it is inherited
            recs.append(meta["rec"])
            metas.append(meta)
            continue
        resolved: dict = {}
        newpts, moved, why = PT.map_points(cx.src, d, cx.p, known, makers, resolved)    # review pass 2, C8-1: the things it pointed at, found again by place, not by id
        if newpts is None:
            skipped.append({"standing": it["id"], "from": it["from"], "round": it["round"], "how": "dropped",
                            "why": "what it pointed at is not found again in this reading: " + str(why)})
            continue
        points = newpts
        twin = mine.get(_key(kind, points, ans))
        if twin:
            skipped.append({"standing": it["id"], "from": it["from"], "round": it["round"], "how": "superseded",
                            "why": f"the reader answers it again as {twin}" + _alias(d, ans, by_id.get(twin))})
            continue
        rid = f"i{it['round']}_{it['from']}"[:32]
        while rid in taken:
            rid += "x"
        taken.add(rid)
        meta = {"standing": it["id"], "from": it["from"], "round": it["round"], "decision": d, "rid": rid, "kind": kind, "rec": None, "points": points, "moved": moved,
                "by_maker": resolved}
        if kind != "keep":                # a draft kept as it was has nothing to measure: the decision stands as it was (``kept_verdict``)
            meta["rec"] = {"id": rid, "kind": kind, "points_at": points, "answer": ans,
                           "reason": str(d.get("reason") or d.get("message") or "standing")[:300],
                           "confidence": d.get("confidence") if isinstance(d.get("confidence"), (int, float)) else 0.5,
                           **({"alias_of": list((d.get("effect") or {}).get("alias_of"))} if (d.get("effect") or {}).get("alias_of") else {})}      # review C5: a decision that took over a maker key keeps it when it is inherited
            recs.append(meta["rec"])
        metas.append(meta)
    return recs, metas, skipped


def inner_of_proposal(p: dict) -> str:
    return str((p.get("answer") or {}).get("as")) if p.get("kind") == "question_answer" else str(p.get("kind"))


def kept_verdict(meta: dict) -> dict:
    """The verdict of a standing ``keep`` (the reader's earlier word that the draft was right): the decision as it stood."""
    d = meta["decision"]
    return {"id": meta["rid"], "kind": d["kind"], "points_at": list(meta.get("points") or d.get("points_at") or []), "answer": d.get("answer"),
            "reason_given": d.get("reason"), "confidence": d.get("confidence"), "verdict": d["verdict"], "label": d["label"],
            "message": d["message"], "checks": [{"name": "standing_kept", "ok": True, "value": meta["standing"], "limit": None, "note": "a kept draft"}],
            "effect": d["effect"], "changes_draft": bool(d.get("changes_draft")), "rejected_effect": None}


def mark(v: dict, meta: dict) -> dict:
    """The verdict ``v`` of a standing item, labelled ``inherited`` (the round it came from, the id it had, its standing id)."""
    d = meta["decision"]
    v["inherited"] = {"round": meta["round"], "from": meta["from"], "standing": meta["standing"], "model": d.get("model")}
    if meta.get("moved"):
        v["inherited"]["moved"] = dict(meta["moved"])                  # review pass 2, C8-1: the ids that are other ids in this reading, found again by place
    made = "".join(f" [{old} is {r['id']} in this reading: the thing {r['made_by']} made, at the place it recorded]" for old, r in (meta.get("by_maker") or {}).items())
    if v["verdict"] != "rejected":
        v["message"] = f"[inherited from round {meta['round']}, {meta['from']}]{made} " + v["message"]
        if d.get("changes_draft") and meta["kind"] != "finding_verdict":
            v["changes_draft"] = True                      # the same decision: what changed the draft before still does (a pinned anchor measures 0 m on the pinned reading)
        # a finding verdict is NOT forced (review pass 2, C8-2): it changes the draft when its own fit rule holds against this packet
        e = v.get("effect") or {}
        old = d.get("effect") or {}
        if old.get("question") and not e.get("question"):
            e["question"] = old["question"]
    return v
