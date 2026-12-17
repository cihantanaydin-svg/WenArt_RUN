"""Where a decision pointed (round R4, review of 10 Dec 2026 pass 2, C8-1): the things a published decision names, found again by place.

Why: the ids the reading numbers itself (``o_L0_003``, ``f_L0_006``, ``ls_L1_014``, ``gp_L0_002``, ``w_...``, ``r_...``) follow the order of one
reading; a reading made again (another commit, another registration) numbers them again. A published decision carried into a new round by its
ids alone (``standing.inheritable``) points at whatever stands under that id now: "``o_L0_003`` is a window" retypes a door that has no drawn
swing, and ``v_opening_type`` has nothing against it. So a decision records what each thing it points at WAS (``effect.pointed``: kind, level,
file, place in the drawing's own frame, place in the building's metres, extent), and a round that inherits it finds the thing again the way
``ident`` finds a question again: the same kind, level and file, the same place within ``ident_place_tol_m`` and the same extent within
``standing_extent_tol``; the same id when it still stands there, else the one other thing of the kind that does; nothing, or two, and the
decision is dropped with the reason (``apply.md``). A drawn id (a text, an entity, a pixel box of the packet) is a drawn thing: it is checked
the same way. A published file from before this record (no ``pointed``) is read from what its effect holds (an anchor's ``at``, a region's
``pin``, a stair route's ``place``); a decision of a kind that retypes or builds on a numbered thing (an opening, a line, a room, a stair route, a completion on a
door, room or stair) and holds no place in the drawing's frame is dropped (it could be any thing now), unless the same file records one for the
id (an anchor's ``at``); only an op named in ``SELF_MEASURING_OPS`` (anchors, verdicts, region classes, a storey from a section, a kept answer: they measure their own thing against the packet) is kept on its id and kind.

No model, no HTTP. Pure code over the reading.
"""
from __future__ import annotations

import math
import re
from typing import Optional

from wenart.reading_agent.source import ResolveError

# the decisions that measure their own thing against the packet or the drawing when they are verified again, so an id that names another thing is
# found out by the measure: an anchor's overlap, a finding verdict's fit rule, a repeat of one region by another (the two are compared), a storey
# from a section (its text handles), a kept answer (it points at a question, not at a thing). ``region_class`` (accepts want == have with no measure) and
# ``storey`` (inferred from no title) are NOT in it: they are safe only through their recorded pin, which ``find`` compares; they always carry one and a
# region with no box is dropped (review pass 5, item 4). EVERY OTHER op needs a recorded place in the drawing's frame
# before it is built on an id again (review pass 4: the list is of the ops that measure, so a new op is strict until it is named here; pass 3, P3-1:
# a stair route on an assumed direction is "not contradicted" by any stair, a ``door_landing`` only checks that the thing is a door).
SELF_MEASURING_OPS = ("stacking_anchor", "finding_verdict", "repeat_of", "storey_from_section", "keep", "elevation_feature")
NUMBERED_KINDS = ("wall", "opening", "stair", "room", "line_set", "gap", "region", "level_mark", "outdoor_space", "site_item", "slab")
MADE_KINDS = ("wall", "opening", "room")           # the things a decision of the reader makes (``agent_build``): they carry ``made_by``
AGENT_ID = re.compile(r"_[am]\d+$")                # the ids ``agent_build`` mints for them (``w_L0_a3``, ``o_L0_m1``): numbered in the order of one run


def _extent_m(t) -> Optional[float]:
    pts = list(t.points or [])
    if t.box:
        pts += [(t.box[0], t.box[1]), (t.box[2], t.box[3])]
    if len(pts) < 2 or not t.mpu:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return round(math.hypot(max(xs) - min(xs), max(ys) - min(ys)) * float(t.mpu), 3)


def sig_of(t) -> dict:
    """What a thing is, in a form two readings can compare: kind, level, file, place (drawing frame and building metres), extent in metres."""
    c = t.centre()
    out: dict = {"kind": t.kind, "level": t.level, "file": t.file}
    if c is not None:
        out["at"] = [round(float(c[0]), 3), round(float(c[1]), 3)]
    if t.mpu:
        out["mpu"] = float(t.mpu)
    if t.kind in MADE_KINDS and isinstance(t.data, dict) and t.data.get("made_by"):
        out["made_by"] = str(t.data["made_by"])                  # round R10, cause 1: who made it (``agent_build.maker_key``): the id numbers it by the run
        if t.data.get("made_by_alias"):
            out["made_by_alias"] = [str(x) for x in t.data["made_by_alias"]]       # review S1: the keys of the decisions it superseded
    bc = t.bcentre()
    if bc is not None:
        out["at_m"] = [round(float(bc[0]), 3), round(float(bc[1]), 3)]
    ext = _extent_m(t)
    if ext:
        out["extent_m"] = ext
    return out


def signature(src, ref: str) -> Optional[dict]:
    try:
        return sig_of(src.resolve(ref))
    except ResolveError:
        return None
    except Exception:  # noqa: BLE001 - a thing that cannot be placed has no signature, it is never a reason to stop a verdict
        return None


def pointed(src, refs) -> dict:
    """``{ref: signature}`` of the things a proposal points at (the record ``effect.pointed`` carries into ``accepted.json``)."""
    out = {}
    for r in dict.fromkeys(refs or []):
        s = signature(src, r)
        if s:
            out[r] = s
    return out


def legacy(effect: dict) -> dict:
    """The signatures of a decision made before ``effect.pointed`` existed, as far as its effect says: ``{ref: partial signature}``. A partial
    signature without a place can only tell the kind and level apart (``agrees`` gives None for it)."""
    e = effect or {}
    out: dict = {}

    def box_sig(pin):
        b = (pin or {}).get("box")
        return {"kind": "region", "file": (pin or {}).get("file"), "at": [round((b[0] + b[2]) / 2, 3), round((b[1] + b[3]) / 2, 3)]} if b else {"kind": "region"}

    op = e.get("op")
    if op == "stacking_anchor":
        for key in ("anchor_a", "anchor_b"):
            a = e.get(key) or {}
            if a.get("thing"):
                s = {"kind": a.get("kind"), "level": a.get("level"), "file": (a.get("pin") or {}).get("file")}
                if a.get("at"):
                    s["at"] = list(a["at"])
                out[a["thing"]] = s
    elif op in ("region_class", "storey", "repeat_of"):
        if e.get("region"):
            out[e["region"]] = box_sig(e.get("pin"))
        if op == "repeat_of" and e.get("of"):
            out[e["of"]] = box_sig(e.get("of_pin"))
    elif op == "stair_route" and e.get("stair"):
        s = {"kind": "stair", "level": e.get("level")}
        if isinstance(e.get("place"), (list, tuple)) and len(e["place"]) == 2:
            s["at_m"] = [float(e["place"][0]), float(e["place"][1])]
        out[e["stair"]] = s
    elif op == "completion" and e.get("target"):
        out[e["target"]] = {"level": e.get("level")}
    elif op == "finding_verdict":
        for ref, kind in (e.get("evidence_kinds") or {}).items():
            out[ref] = {"kind": kind}
    return out


def agrees(old: dict, new: dict, p: dict) -> Optional[bool]:
    """Is ``new`` (a signature of this reading) the thing ``old`` describes? False when kind, level, file, place or extent differ; None when the
    two have no place to compare (kind and level agree); True when the place agrees (and the extent where both have one)."""
    for k in ("kind", "level", "file"):
        if old.get(k) and new.get(k) and old[k] != new[k]:
            return False
    tol = float(p.get("ident_place_tol_m", 0.5))
    d = None
    mpu = new.get("mpu") or old.get("mpu")
    if old.get("at") and new.get("at") and not mpu and old.get("file") and old.get("file") == new.get("file"):
        # no scale on either signature, but the same drawing file: the two places are compared in the drawing's own units (review 1.9: a guessed scale
        # let a pin 40 units away agree in a metre drawing); one reading of one file puts one thing at one place
        if math.hypot(old["at"][0] - new["at"][0], old["at"][1] - new["at"][1]) > float(p.get("ident_scaleless_tol_units", 0.5)):
            return False
        d = 0.0
    elif old.get("at") and new.get("at") and mpu:
        # the place is compared in the DRAWING's frame: the building's metres follow the registration of the storey, which the published pins moved
        # (the same stair is 2.8 m elsewhere in the building's frame once its anchor is pinned): ``at_m`` is kept for the reader, never compared
        d = math.hypot(old["at"][0] - new["at"][0], old["at"][1] - new["at"][1]) * float(mpu)
    if d is None:
        return None
    if d > tol:
        return False
    a, b = old.get("extent_m"), new.get("extent_m")
    if a and b and abs(a - b) > max(float(p.get("ident_extent_floor", 0.05)), float(p.get("standing_extent_tol", 0.25)) * max(a, b)):
        return False
    return True


def pool(src, kind: str) -> list:
    """The ids of one kind of numbered thing in the reading."""
    if kind == "wall":
        return list(src.walls)
    if kind == "opening":
        return list(src.openings)
    if kind == "stair":
        return list(src.stairs)
    if kind == "room":
        return list(src.rooms)
    if kind == "region":
        return list(src.regions)
    if kind == "level_mark":
        return list(src.marks)
    if kind == "outdoor_space":
        return list(src.spaces)
    if kind == "slab":
        return list(getattr(src, "slabs", {}))
    if kind == "site_item":
        return list(src.site_items)
    if kind == "line_set":
        return [ls["id"] for lv in src.levels for ls in src.line_sets(lv)]
    if kind == "gap":
        return [g["id"] for lv in src.levels for g in src.gap_decisions(lv)]
    return []


def by_maker(src, ref: str, old: dict, p: dict) -> Optional[str]:
    """Round R10 (cause 1): the id, in THIS reading, of the thing the decision ``old.made_by`` made at the place ``old`` records (kind, level, file and
    the place in the drawing's frame within ``ident_place_tol_m``; the extent is NOT compared: a wall the builder joined is longer than the line it
    was made on). One thing: its id, whatever it is called here (``w_L0_a3`` of the published file is ``w_L0_a5`` of a run that built two more agent
    walls first). None when the reading holds no thing of that maker at that place, or several do: the place logic of ``find`` goes on."""
    kind = old.get("kind") or (signature(src, ref) or {}).get("kind")
    if kind not in MADE_KINDS:
        return None
    flat = {k: v for k, v in old.items() if k not in ("extent_m", "made_by", "made_by_alias")}
    keys = {old["made_by"]} | set(old.get("made_by_alias") or [])
    hits = []
    for cid in pool(src, kind):
        s = signature(src, cid)
        if s and ({s.get("made_by")} | set(s.get("made_by_alias") or [])) & keys and agrees(flat, s, p) is not False:
            hits.append((cid, agrees(flat, s, p) is True))
    sure = [c for c, ok in hits if ok]
    return sure[0] if len(sure) == 1 else (hits[0][0] if len(hits) == 1 and not flat.get("at") else None)


def find(src, ref: str, old: Optional[dict], p: dict, strict: bool) -> tuple:
    """``(new id, how, why)``: where the thing ``ref`` was is now. ``how``: ``same`` (the id stands where it stood), ``weak`` (the id and its kind
    stand, the record holds no place to say more), ``moved`` (the id of the thing at the place now differs). ``new id`` None with the ``why``
    when nothing, or more than one thing, lies there. ``strict``: a record with no place for a numbered thing cannot say it is the same."""
    here = signature(src, ref)
    if old and old.get("made_by"):
        hit = by_maker(src, ref, old, p)
        if hit is not None:
            return hit, ("same" if hit == ref else "maker"), None
    if old is None or not old:
        if here is None:
            return None, None, f"{ref} is no thing of this reading"
        if strict and here.get("kind") in NUMBERED_KINDS:
            return None, None, (f"the published decision holds no place for {ref} (a {here['kind']}): it could be another {here['kind']} in this reading; "
                                f"answer it again")
        return ref, "weak", None
    if here is not None:
        ok = agrees(old, here, p)
        if ok is True:
            return ref, "same", None
        if ok is None:
            if strict and here.get("kind") in NUMBERED_KINDS and not old.get("at"):
                return None, None, (f"the published decision holds no place for {ref} (a {here['kind']}): it could be another {here['kind']} in this "
                                    f"reading; answer it again")
            return ref, "weak", None
    kind = old.get("kind") or (here or {}).get("kind")
    if kind not in NUMBERED_KINDS:
        where = f" at {old.get('at')}" if old.get("at") else ""
        return None, None, f"{ref} is {'not the thing' if here else 'no thing'} the decision pointed at ({kind or 'a drawn thing'}{where})"
    found = []
    for cid in pool(src, kind):
        if cid == ref:
            continue
        s = signature(src, cid)
        if s and agrees(old, s, p) is True:
            found.append(cid)
    place = old.get("at")
    if len(found) == 1:
        return found[0], "moved", None
    what = f"{ref} (a {kind}" + (f", at {place}" if place else "") + ")"
    if not found:
        return None, None, f"{what} is not in this reading: no {kind} lies at its place now" + (f" ({ref} is another {here['kind']})" if here else "")
    return None, None, f"{what} could be any of {len(found)} {kind}s at its place now ({', '.join(found[:4])}): it is not the same thing for certain"


def removed_wall_id(row) -> Optional[str]:
    """The id of the wall a row of ``building["agent_removed_walls"]`` took out: the row's ``wall`` is the removed wall's RECORD (``agent_build.set_line_role``,
    ``contracts.check_agent_removed_walls``: id, start, end), None for a row that is not of that shape."""
    w = (row or {}).get("wall") if isinstance(row, dict) else None
    return str(w["id"]) if isinstance(w, dict) and w.get("id") else None


def consumed(src, decision: dict) -> list:
    """Round R6 (cause 3, real13 ``st045``; review pass 1, finding 9): the ids a decision points at that an agent decision of the published file
    CONSUMED in the packet's reading (which holds the published decisions pinned): the two openings of a merge are one ``o_L-1_m1`` there
    (``merged_from``, ``agent_merged_openings``), a wall a ``line_role`` took out is in ``agent_removed_walls``. Such an id is no thing of the pinned
    reading, so "no opening lies at its place" is true and says nothing against the decision; it is NOT a reason to take the decision as it stands:
    it is measured on the reading WITHOUT the agent's decisions, where its things are as the drawing has them (the way the anchors are), and
    labelled honestly when that cannot be made. ``[]`` when none of its ids is consumed."""
    e = decision.get("effect") or {}
    ids = [str(x) for x in dict.fromkeys(list(e.get("targets") or []) + list(decision.get("points_at") or []))]
    b = getattr(src, "building", None) or {}
    gone = {removed_wall_id(w) for w in b.get("agent_removed_walls") or []} - {None}
    for m in b.get("agent_merged_openings") or []:
        gone |= {str(x) for x in m.get("from") or []}
    for o in b.get("openings") or []:
        gone |= {str(x) for x in o.get("merged_from") or []}
    return [i for i in ids if i in gone and not signature(src, i)]


def known_places(decisions) -> dict:
    """``{id: signature}`` of every thing the decisions of ONE published file say a place of (``effect.pointed``, else what the effect holds: an anchor's
    ``at``, a region's ``pin``): all of them name the things of the one reading the reader looked at, so a stair route that records no place of its
    stair borrows the place the file's anchor recorded for the same id. A signature with a place in the drawing's frame wins."""
    out: dict = {}
    for d in decisions or []:
        e = d.get("effect") or {}
        for ref, sig in ((e.get("pointed") if isinstance(e.get("pointed"), dict) else None) or legacy(e)).items():
            if isinstance(sig, dict) and (ref not in out or (sig.get("at") and not out[ref].get("at"))):
                out[ref] = sig
    return out


def known_makers(decisions) -> list:
    """Round R10 (cause 1): who made what in ONE published file that predates ``made_by``: ``[{key, level, file, at, mpu}]`` of the ``line_role`` decisions
    that ask for a wall (they build one on the drawn lines they point at), at the place of those lines in the drawing's frame. A decision on a wall
    such a decision built (``w_L0_a3``) carries no ``made_by`` in its record, but the place of the wall is the place of the lines it was built on."""
    from wenart.ingest import agent_build as AB

    out = []
    for d in decisions or []:
        e = d.get("effect") or {}
        if e.get("op") != "line_role" or e.get("role") != "wall":
            continue
        rec = e.get("pointed") if isinstance(e.get("pointed"), dict) else None
        for ref, sig in (rec or {}).items():
            if isinstance(sig, dict) and sig.get("kind") in ("line_set", "image_box", "entity") and sig.get("at") and sig.get("mpu"):
                if AB.maker_key(d):
                    out.append({"key": AB.maker_key(d), "level": sig.get("level"), "file": sig.get("file"), "at": sig["at"], "mpu": sig["mpu"]})
    return out


def maker_of(ref: str, old: dict, makers: list, p: dict) -> Optional[str]:
    """The ``made_by`` of an agent-numbered thing (``w_L0_a3``) of a record that has none: the one decision of the same file whose lines lie at its place
    (same level and file, within ``ident_place_tol_m`` in the drawing's frame). None when no decision, or more than one, lies there."""
    if old.get("made_by") or not AGENT_ID.search(ref) or not old.get("at") or not old.get("mpu"):
        return None
    tol = float(p.get("ident_place_tol_m", 0.5))
    near = {m["key"] for m in makers if m["level"] == old.get("level") and m["file"] == old.get("file")
            and math.hypot(m["at"][0] - old["at"][0], m["at"][1] - old["at"][1]) * float(old["mpu"]) <= tol}
    return next(iter(near)) if len(near) == 1 else None


def map_points(src, decision: dict, p: dict, known: Optional[dict] = None, makers: Optional[list] = None, resolved: Optional[dict] = None) -> tuple:
    """``(new points_at, moved, why)`` of a published decision: every id it points at found again (``find``); ``why`` None unless the decision is
    lost (it is then dropped, with that reason). ``moved``: ``{old id: new id}`` for the ids that moved. A finding verdict's evidence is a list
    of which any fitting piece will do (the fit rule measures each against the finding): the evidence that is lost is left out and the decision
    stands while one piece is left; every other decision needs every thing it points at. Round R10 (cause 1): a thing a decision MADE is found by the
    maker (``find``: ``made_by`` of the record, or for a published file that predates it the decision of ``makers`` whose lines lie at its place) and
    its place, never by the positional id; ``resolved`` (when given) gets ``{old id: {"id", "made_by"}}`` for each, so the round can say it."""
    e = decision.get("effect") or {}
    rec = e.get("pointed") if isinstance(e.get("pointed"), dict) else None
    old = rec if rec else legacy(e)
    op = e.get("op")
    out, moved, lost = [], {}, []
    for ref in decision.get("points_at") or []:
        sig = old.get(ref)
        if (known or {}).get(ref) and not (sig or {}).get("at"):
            sig = {**known[ref], **{k: v for k, v in (sig or {}).items() if v is not None}}      # the file's own record of the same id
        if makers and isinstance(sig, dict) and not sig.get("made_by"):
            mk = maker_of(ref, sig, makers, p)
            if mk:
                sig = dict(sig, made_by=mk)
        new, _how, why = find(src, ref, sig, p, strict=op not in SELF_MEASURING_OPS)
        if new is not None and _how == "maker" and resolved is not None:
            resolved[ref] = {"id": new, "made_by": sig["made_by"]}
        if new is None:
            if op != "finding_verdict":
                return None, moved, why
            lost.append(why)
            continue
        if new != ref:
            moved[ref] = new
        out.append(new)
    if not out:
        return None, moved, "; ".join(lost[:2]) or "it points at nothing"
    return out, moved, None
