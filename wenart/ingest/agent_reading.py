"""The ingest stage reads the reasoning reader's accepted decisions (round R1, item 5; phase 2 of ``docs/roadmap_structure.md``).

What: a model outside the pipeline (an agent of a Claude Code session) proposes the reading of a project; ``wenart.reading_agent``
measures every proposal against the drawing and writes the accepted ones to ``results/reading_agent/<project>/accepted.json``
(contract ``wenart.schema.contracts.check_accepted``). This module is the pipeline's side of that file: where the sheets stage and
the ingest stage have a place for a decision, they ask it for the decisions of the agent and take them, labelled
``decided_by: agent`` with the model, the round and the reason of the proposal.

| op | where it lands | what it changes |
|---|---|---|
| ``region_class`` | the sheets stage, after the title, geometry and AI classes (``apply_classes``) | the region's class (``class_method: agent``): a region read as no plan becomes a plan or the other way |
| ``storey`` | the sheets stage, ``assign_levels`` (``user_levels``) | the level of a plan no title names (the way the brief's ``plan_levels`` do) |
| ``repeat_of`` | the same | an untitled plan takes the level of the plan it repeats |
| ``opening_type`` | the ingest's end (``apply_building``) | a built opening is retyped door, window or opening |
| ``stair_route`` | the same | a stair whose rise direction is assumed is turned to the proposed one (``stair_access.flip``: only where the flipped reading arrives) |
| ``completion`` | the same, into ``building["agent_completions"]`` read by the build's F1 slab rule | a slab forced under a room, or a room's completions vetoed (``none``) |
| ``storey_from_section`` | the sheets stage (``wenart.sheets.storeys``, the agent rung of the evidence ladder: after every drawn document, before the type default) | a storey no plan draws, copied from the top drawn plan (the typical floor the proposal names), label ``inferred``, ``reading_confidence: low`` (``mark_levels``), its pitch from the section's marks |
| ``stacking_anchor`` | the sheets stage, right after the registration (``pin_registration``, round R2) | the upper level's registration is moved by the translation that lays its anchor on the lower's, through ``sheets.register.pin_level`` (method ``agent_anchor``); an anchor the drawn walls did not measure moves nothing; the turn two anchors give is measured and RECORDED only (the ingest refuses a rotated region transform, ``pipeline._region_origin``) |
| ``line_role`` | the same (``agent_build.set_line_role``, round R2) | ``wall``: a wall on the drawn pair the wall reader left as notation; ``notation``: the wall that is only that pair is removed when no room needs it and no opening stands in it |
| ``room_add``, ``opening_add`` | the same (``agent_build``, round R2) | a room from a label text and the closed face of the walls round it; a door or window cut in the wall at a gap |
| ``finding_verdict`` | the same (``refute_finding``, round R2), read by the reading check and the loop | the finding's status becomes ``refuted_by_agent`` |
| ``keep`` | recorded only | the decision is kept in the reading's summary |

Every outcome is recorded (``applied``, ``confirmed``, ``recorded``, ``failed``, ``not_found``) in ``sheets.json`` (``agent_reading``) and
``building.json`` (``agent_reading``), never silently. A record the agent changed carries ``adjusted_by_ai`` (``by: agent``, the model,
the round, the reason, ``changed``) and an evidence entry ``method: inferred``; the drawn value stays in ``changed``.

Switch: ``p2_agent_reading`` (``rule_guards.RULES``, default on). With no file the rule reader runs as before; with the switch off
(``WENART_RULES_OFF=p2_agent_reading``) a file in the repository or the environment is ignored (a file named explicitly is read).
Where the file is looked for: the explicit path or folder, ``$WENART_READING_AGENT_DIR/<project>/``, ``<out>/reading_agent/``, then
``results/reading_agent/<project>/`` of the repository (the pod gets the repository at the current commit: that is the transport).

Pure Python, no model, no HTTP; the file is read as data.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
from typing import Optional

SWITCH = "p2_agent_reading"
ACCEPTED_NAME = "accepted.json"
ENV_DIR = "WENART_READING_AGENT_DIR"
REPO = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO / "results" / "reading_agent"
SHEET_OPS = ("region_class", "storey", "repeat_of", "storey_from_section", "stacking_anchor", "region_block")
RECORDED_OPS = ("keep",)
OUTCOMES = ("applied", "confirmed", "recorded", "failed", "not_found")

# the heights a retyped opening takes where the drawing gives none (metres; the wall height decides where lower)
RETYPE = {"door_height_m": 2.1, "window_height_m": 1.2, "window_sill_m": 0.9, "place_tol_m": 0.35, "pin_box_tol": 0.01,
          "reach_min_m": 1.0, "top_of_stair_above_share": 0.2, "elevation_pin_floors_min": 2,
          "elevation_ground_confidence": 0.7, "elevation_line_tol_m": 0.15,
          "carry_to_copies": True}   # fallback: defaults.yaml reading_agent: apply_*


def params() -> dict:
    out = dict(RETYPE)
    try:
        from wenart.reading_agent import params as P

        p = P()
        for k in out:
            for name in ("apply_" + k, k):
                if name in p:
                    out[k] = p[name]
                    break
    except Exception:  # noqa: BLE001 - the copy above is the fallback
        pass
    return out


# ------------------------------------------------------------------------------------------------------ finding the file
def candidates(project: str, out_dir=None, explicit=None) -> list:
    """The places the accepted file may stand, in order (existing or not)."""
    out = []
    if explicit:
        p = Path(explicit) if not isinstance(explicit, dict) else None
        if p is not None:
            out.append(p if p.suffix == ".json" else p / ACCEPTED_NAME)
    env = os.environ.get(ENV_DIR)
    if env:
        out += [Path(env) / project / ACCEPTED_NAME, Path(env) / ACCEPTED_NAME]
    if out_dir is not None:
        out.append(Path(out_dir) / "reading_agent" / ACCEPTED_NAME)
    out.append(RESULTS_DIR / project / ACCEPTED_NAME)
    return out


def find(project: str, out_dir=None, explicit=None) -> Optional[Path]:
    for p in candidates(project, out_dir, explicit):
        if p.is_file():
            return p
    return None


def load(project: str, out_dir=None, explicit=None, building: Optional[dict] = None, warn=None, project_dir=None) -> Optional[dict]:
    """The accepted decisions of ``project`` or None: no file, the switch off (unless named explicitly), a file of another
    project or one the contract refuses (said through ``warn``, never fatal)."""
    if isinstance(explicit, dict):
        doc = explicit
    else:
        from wenart.ingest import rule_guards as RG

        path = find(project, out_dir, explicit)
        if path is None:
            return None
        if not explicit and not RG.active("p2_agent_reading", building):
            if warn:
                warn(f"{path.as_posix()}: the reasoning reader's decisions are not read ({SWITCH} is switched off)")
            return None
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            if warn:
                warn(f"{path.as_posix()} cannot be read ({type(exc).__name__}): the rule reader runs alone")
            return None
        doc["_path"] = path.as_posix()
    from wenart.schema import contracts as C

    problems = C.check_accepted(doc)
    if doc.get("project") not in (None, project) and not problems:
        problems = [f"accepted: the file is of {doc.get('project')}, this is {project}"]
    if problems:
        if warn:
            warn(f"the reasoning reader's decisions of {project} are not used: " + "; ".join(problems[:3]))
        return None
    if warn and project_dir is not None:
        for line in drift(doc, project_dir):
            warn(line)
    return doc


def drift(doc: dict, project_dir) -> list:
    """What changed since the reader read: a document of the project that is no longer the one the reader read (its fingerprint),
    or a reading made by other code (review of 9 Dec 2026). Warnings only: a pin still has to match its region's box and title
    (``region_matches``) to be applied."""
    out = []
    was = doc.get("documents") or {}
    if was:
        from wenart.sheets import file_fingerprint

        base = Path(project_dir)
        for rel, sha in sorted(was.items()):
            f = base / rel
            if not f.is_file():
                out.append(f"the reasoning reader's decisions: the document {rel} the reader read is gone from the project")
            elif file_fingerprint(f).get("sha256") != sha:
                out.append(f"the reasoning reader's decisions: the document {rel} is not the one the reader read (its fingerprint changed)")
    commit = doc.get("reading_commit")
    if commit:
        try:
            from wenart.replay.corpus import git_head

            now = git_head(REPO)
        except Exception:  # noqa: BLE001 - no git: nothing to compare
            now = None
        if now and not (str(now).startswith(str(commit)) or str(commit).startswith(str(now))):
            out.append(f"the reasoning reader's decisions were made on a reading of commit {str(commit)[:10]}; this reading is of {str(now)[:10]}: "
                       f"each pinned region is matched by its box and title before it is applied")
    return out


def region_matches(r, e: dict, key: str = "pin") -> Optional[str]:
    """None when region ``r`` of this reading is the region the decision was measured on (the pinned box within ``pin_box_tol`` of its
    size and the same title text), else why not. ``key`` names the pin of the effect (``pin``, ``of_pin``, ``plan_pin``). A decision
    without that pin (a file of an older round) is not checked."""
    pin = e.get(key)
    if not isinstance(pin, dict):
        return None
    tol = float(params()["pin_box_tol"])
    box, mine = pin.get("box"), getattr(r, "box", None)
    if box and mine is not None:
        w = max(abs(box[2] - box[0]), abs(box[3] - box[1]), 1e-6)
        if any(abs(float(a) - float(b)) > max(tol * w, 0.01) for a, b in zip(box, mine)):
            return f"the box of {r.id} in this reading {[round(float(v), 2) for v in mine]} is not the pinned box {list(box)}"
    title = (getattr(r, "title", None) or {}).get("text")
    if pin.get("title") and str(title or "").strip() != str(pin["title"]).strip():
        return f"the title of {r.id} in this reading is {title!r}, the decision was measured on {pin['title']!r}"
    return None


def digest(pins: Optional[dict]) -> Optional[str]:
    """A fingerprint of what a stage takes from the file (the sheets stage's inputs): None without a file."""
    if not pins:
        return None
    keep = [{k: d.get(k) for k in ("id", "kind", "effect", "decided_by")} for d in pins.get("decisions") or []]
    return hashlib.sha256(json.dumps(keep, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


def tag_bindings(pins: Optional[dict]) -> dict:
    """Round S14: the reader's verdicts on the doubtful size-tag bindings, ``{"<level>:<tag entity>": <opening id> | "notation"}`` (the key
    ``tag_binding.bind`` looks a tag up by); read in the completion stage, before the bind (pure)."""
    out = {}
    for d in decisions(pins, "tag_binding"):
        e = d.get("effect") or {}
        if e.get("level") and e.get("entity"):
            out[f"{e['level']}:{e['entity']}"] = e.get("opening") if e.get("binds") == "opening" and e.get("opening") else "notation"
    return out


def opening_removals(pins: Optional[dict]) -> list:
    """Round S14 (review pass 4): the reader's ``closed`` answers on openings (``opening_type``), as ``[{"decision", "model", "round",
    "reason", "level", "place", "target", "tol"}]``: the elevation step reads them before it builds an opening from an elevation, so a
    removal holds when the reading runs again (pure)."""
    tol = float(params()["place_tol_m"])
    out = []
    for d in decisions(pins, "opening_type"):
        e = d.get("effect") or {}
        if e.get("type") == "closed" and e.get("place") and e.get("level"):
            out.append({"decision": d.get("id"), "model": d.get("model"), "round": d.get("round"), "target": e.get("target"),
                        "reason": str(d.get("reason") or d.get("message") or "the reasoning reader's decision")[:300],
                        "level": e["level"], "place": [float(e["place"][0]), float(e["place"][1])], "tol": tol})
    return out


def remove_elevation_opening(building: dict, o: dict, dec: dict) -> dict:
    """The reader answered ``closed`` on ``o``, an opening the elevation step built from an elevation alone: it is removed and its
    elevation row records the decision (``removed_by``: id, model, round, reason). Any other opening is not removed here."""
    rec = {"decision": dec.get("id"), "model": dec.get("model"), "round": dec.get("round"),
           "reason": str(dec.get("reason") or dec.get("message") or "the reasoning reader's decision")[:300]}
    building["openings"] = [x for x in building.get("openings") or [] if x.get("id") != o.get("id")]
    for r in (building.get("level_inference") or {}).get("elevation_openings") or []:
        for m in r.get("missing_in_plan") or []:
            if m.get("built") == o.get("id"):
                m.update(built=None, removed=o.get("id"), removed_by=rec,
                         not_built=f"removed by the reader's decision {rec['decision']}: {rec['reason']}")
    return outcome(dec, "applied", f"{o['id']}: built from an elevation alone, removed by the reader's 'closed' answer", {"removed": [o["id"], None]})


def tag_outcome(building: dict, dec: dict) -> dict:
    """The outcome of a ``tag_binding`` decision at the ingest's end: ``applied`` when ``size_tag_bindings`` has a row of the tag that
    ``by: agent`` decided (the opening it names, or none for a notation), ``not_found`` when no row stands for the tag in this reading."""
    e = dec.get("effect") or {}
    rows = [r for r in (building.get("level_inference") or {}).get("size_tag_bindings") or []
            if r.get("level_id") == e.get("level") and r.get("entity") == e.get("entity")]
    if not rows:
        return outcome(dec, "not_found", f"no size tag '{e.get('text')}' with entity {e.get('entity')} on {e.get('level')} in this reading")
    r = rows[0]
    if r.get("by") == "agent":
        return outcome(dec, "applied", f"the size tag '{r.get('text')}' " + (f"labels {r['opening']}" if r.get("opening") else "is a notation") + " by the reader's verdict")
    return outcome(dec, "confirmed" if r.get("opening") == e.get("opening") else "failed",
                   f"the size tag '{r.get('text')}' stays bound to {r.get('opening')} (the verdict names {e.get('opening')}): the binding could not take it")


def decisions(pins: Optional[dict], *ops) -> list:
    return [d for d in (pins or {}).get("decisions") or [] if (d.get("effect") or {}).get("op") in ops]


def outcome(dec: dict, what: str, message: str, changed: Optional[dict] = None) -> dict:
    out = {"id": dec.get("id"), "kind": dec.get("kind"), "op": (dec.get("effect") or {}).get("op"), "outcome": what,
           "message": message, "label": dec.get("label"), "decided_by": "agent", "model": dec.get("model"),
           "round": dec.get("round"), "reason": dec.get("reason")}
    if changed:
        out["changed"] = changed
    return out


def adjusted(dec: dict, rule: str, changed: dict) -> dict:
    """The ``adjusted_by_ai`` record of a thing the agent changed (contract ``check_adjusted``)."""
    out = {"by": "agent", "rule": rule, "model": dec.get("model"), "round": dec.get("round"), "decision": dec.get("id"),
           "reason": str(dec.get("reason") or dec.get("message") or "the reasoning reader's decision")[:300], "changed": changed}
    if dec.get("carried_from"):          # round S19: the decision was made on the level this one copies (``agent_carry``)
        out["carried_from"] = dec["carried_from"]
    return out


def evidence(dec: dict, rule: str) -> dict:
    out = {"file": "wenart.reading_agent", "method": "inferred" if dec.get("label") == "inferred" else "derived",
           "confidence": float(dec.get("confidence") or 0.5), "rule": rule, "model": dec.get("model"), "round": dec.get("round"),
           "note": str(dec.get("message") or dec.get("reason") or "")[:300]}
    if dec.get("carried_from"):
        out["carried_from"] = dec["carried_from"]
    return out


# ------------------------------------------------------------------------------------------------------ the sheets stage
def apply_classes(regions: list, pins: Optional[dict], warnings: list) -> list:
    """Region classes (``op: region_class``) on the sheets stage's regions after every other class decision; returns the outcomes."""
    out = []
    by_id = {r.id: r for r in regions}
    for dec in decisions(pins, "region_class"):
        e = dec["effect"]
        r = by_id.get(e.get("region"))
        if r is None:
            out.append(outcome(dec, "not_found", f"region {e.get('region')} is not in this reading of the sheets"))
            continue
        why = refused(by_id, e)
        if why:
            out.append(outcome(dec, "failed", f"refused: {why}"))
            warnings.append(f"{r.file} {r.id}: the reasoning reader's {e['op']} decision {dec['id']} is refused: {why}")
            continue
        if r.cls == e["class"]:
            out.append(outcome(dec, "confirmed", f"{r.id} is {r.cls} ({r.class_method}) already"))
            continue
        old = {"class": r.cls, "class_method": r.class_method, "class_confidence": r.class_confidence, "status": r.status}
        r.cls, r.class_method = e["class"], "agent"
        r.class_confidence = round(min(float(dec.get("confidence") or 0.5), 0.9), 2)
        r.status = "verified" if dec.get("label") == "from_documents" else "unverified"
        r.ai.append({"pass": int(dec.get("round") or 1), "model": str(dec.get("model") or "agent"), "class": e["class"],
                     "level_word": None, "variant_word": None, "confidence": r.class_confidence,
                     "reason": str(dec.get("reason") or "")[:300]})
        r.evidence.append({"file": r.file, "page": getattr(r.sheet, "page", None), "method": "ai", "confidence": r.class_confidence,
                           "model": str(dec.get("model") or "agent"), "pass": int(dec.get("round") or 1),
                           "rule": f"reading_agent_{dec.get('label')}", "text": str(dec.get("message") or "")[:200],
                           "region_id": r.id})
        warnings.append(f"{r.file} {r.id}: class {old['class']} ({old['class_method']}) -> {r.cls} by the reasoning reader "
                        f"({dec.get('model')}, round {dec.get('round')}, {dec.get('label')}): {dec.get('reason')}")
        out.append(outcome(dec, "applied", f"{r.id}: {old['class']} -> {r.cls}", {"was": old}))
    return out


def anchor_measured(effect: dict, q: dict) -> Optional[bool]:
    """``sheets.register.anchor_measured`` (the one rule, shared with the verifier)."""
    from wenart.sheets import register as RG

    return RG.anchor_measured(effect, q)


def pin_registration(plans: list, reference, outlines: dict, pins: Optional[dict], warnings: list) -> list:
    """Round R2 (9 Dec 2026, item 1): the reasoning reader's accepted ``stacking_anchor`` decisions act on the registration the sheets
    stage just made. An anchor is two drawn things (a stair, a text) of two storeys that are one place; each carries its region (matched
    by its box and title, ``region_matches``) and its place in the drawing. In the registered frames the upper one is moved onto the
    lower one (``sheets.register.pin_level``): the translation always; the turn two anchors of one pair of storeys give is recorded
    (``register.TURN_NOT_APPLIED``), never applied, until the ingest honours a rotated region transform. The lower
    storeys first, so a chain (L0-L1, then L1-L2) moves each storey on the one already placed. Only the region the anchor stands on moves (a variant plan
    of the same storey has its own registration and its own anchor). Returns the outcomes (``applied``, ``confirmed`` when the anchors lie within ``anchor_confirm_m``
    already, ``failed`` with the reason, ``recorded`` for a file with no drawn places); nothing is silent: each applied move is a
    warning with the anchors and the shift in metres."""
    import math

    from wenart.sheets import register as RG

    decs = decisions(pins, "stacking_anchor")
    if not decs:
        return []
    from wenart.reading_agent import params as RAP

    q = RAP()
    by_id = {r.id: r for r in plans}
    out: list = []
    groups: dict = {}
    for dec in decs:
        e = dec["effect"]
        a, b = e.get("anchor_a"), e.get("anchor_b")
        if not (isinstance(a, dict) and isinstance(b, dict) and a.get("at") and b.get("at")):
            out.append(outcome(dec, "recorded", "the decision names no drawn place (a file of round R1): the anchor is recorded"))
            continue
        ra, rb = by_id.get(a.get("region")), by_id.get(b.get("region"))
        why = None
        for r, anc in ((ra, a), (rb, b)):
            if r is None:
                why = f"region {anc.get('region')} is not a registered plan of this reading"
                break
            bad = region_matches(r, {"pin": anc.get("pin")})
            if bad:
                why = f"refused: {bad}"
                break
        if why is None and ra is rb:
            why = "the two anchors stand on one region"
        if why is None and (RG.building_point(ra, a["at"]) is None or RG.building_point(rb, b["at"]) is None or not rb.transform_to_building):
            why = "a region has no registration"
        if why:
            out.append(outcome(dec, "failed", why))
            warnings.append(f"the reasoning reader's stacking_anchor decision {dec['id']}: {why}")
            continue
        if e.get("superseded"):
            sup = e["superseded"]
            out.append(outcome(dec, "recorded", f"superseded by {', '.join(sup.get('by') or [])}: {sup.get('why') or 'the pins of the lower storey place it'}; "
                                                f"recorded, not applied"))
            warnings.append(f"the reasoning reader's stacking_anchor decision {dec['id']}: superseded by {', '.join(sup.get('by') or [])}: recorded, not applied")
            continue
        state, note = RG.anchor_state(None, anchor_measured(e, q), rb is reference, q, rb.id)
        if state != "applied":
            out.append(outcome(dec, state, note))
            warnings.append(f"the reasoning reader's stacking_anchor decision {dec['id']}: {note}")
            continue
        groups.setdefault(rb.id, []).append((dec, ra, rb, a, b))

    def order_of(r) -> int:
        return int((getattr(r, "level", None) or {}).get("order") or 0)

    # review of 9 Dec 2026 (B3): a region moves only after the region it rests on has moved (a chain downward, L-1 on L0 then L-2 on
    # L-1, as well as upward); the level's order only breaks ties
    # (pass 2, S4) a region anchored on a plan that follows another (``stair_layer``) rests on the plan at the end of that chain
    def follow_target(r):
        reg = r.registration or {}
        return None if r.id in groups or reg.get("method") != "stair_layer" else (reg.get("stair_layer") or {}).get("target")

    def root_of(rid):
        seen: set = set()
        cur = by_id.get(rid)
        while cur is not None and cur.id not in seen:
            seen.add(cur.id)
            nxt = follow_target(cur)
            if nxt is None:
                return cur.id
            cur = by_id.get(nxt)
        return None

    deps = {rid: {root_of(row[1].id) for row in rows} & set(groups) - {rid} for rid, rows in groups.items()}
    # round R9 (review finding 6): a pair the STACK confirmed is placed after the storey that confirms it (it is mirrored only when that one was)
    owner = {row[0]["id"]: rid for rid, rows in groups.items() for row in rows}
    for rid, rows in groups.items():
        for row in rows:
            pfd = (row[0].get("effect") or {}).get("pair_flip") or {}
            if pfd.get("measured_by") == "stack":
                deps[rid] |= {owner[c] for c in pfd.get("confirmed_with") or [] if c in owner and owner[c] != rid}
    mirrored_ids: set = set()                  # the decisions that placed a storey MIRRORED in this run
    sequence: list = []
    pending = set(groups)
    while pending:
        ready = sorted((k for k in pending if not (deps[k] & pending)), key=lambda k: (order_of(by_id[k]), k))
        if not ready:
            for rid in sorted(pending):
                for dec, *_ in groups[rid]:
                    out.append(outcome(dec, "failed", f"the anchors of {', '.join(sorted(pending))} rest on each other: no order to place them in"))
            break
        sequence.append(ready[0])
        pending.discard(ready[0])

    for rid in sequence:
        rows = groups[rid]
        rb = by_id[rid]
        # positions in the frames as they stand now (the lower storeys moved already)
        pairs = []
        for dec, ra, _, a, b in rows:
            pa, pb = RG.building_point(ra, a["at"]), RG.building_point(rb, b["at"])
            pairs.append((dec, np_pair(pa, pb), a, b))
        dec0, (pa0, pb0), a0, b0 = pairs[0]
        shift = (pa0[0] - pb0[0], pa0[1] - pb0[1])
        d_theta, pivot, note, flip_axis = 0.0, pb0, "", None
        mirror_fail = None
        used = [dec0]
        distinct = [x for x in pairs[1:] if (x[2].get("thing"), x[3].get("thing")) != (a0.get("thing"), b0.get("thing"))]
        if distinct:
            dec1, (pa1, pb1), _, _ = distinct[0]
            ang, note = RG.anchor_rotation(pa0, pb0, pa1, pb1, q)
            if ang is not None:
                # review of 9 Dec 2026 (B1): the ingest refuses a rotated region transform (``pipeline._region_origin``: the level then
                # falls back to its own frame), so a turn is never applied; the verifier's measure of it (``pair_rotation``, of THIS pair
                # of decisions only) is recorded in the note
                pr = (dec1.get("effect") or {}).get("pair_rotation") or {}
                if sorted(pr.get("with") or []) != sorted([dec0["id"], dec1["id"]]):
                    pr = {}
                note = (f"; the two anchors turn the storey {ang:+.2f} degrees ("
                        + (pr.get("why") or "not measured against the drawn walls") + f"): {RG.TURN_NOT_APPLIED}")
            # round R5 (cause 2): the two anchors may say that the storey is drawn as the MIRROR IMAGE of the one below: the verifier measured the
            # reflection on the drawn walls (``pair_flip.applied``, an x or y axis of the drawing); the axis is measured again here, in the frames as
            # they stand now, and must be the same axis
            pf = (dec1.get("effect") or {}).get("pair_flip") or {}
            if pf.get("applied") and pf.get("ok") and pf.get("kind") in ("x", "y") and sorted(pf.get("with") or []) == sorted([dec0["id"], dec1["id"]]):
                fl, fnote = RG.anchor_flip(pa0, pb0, pa1, pb1, q)
                measure = pf.get("measured_by") or "wall_overlap"
                lim = q["anchor_flip_residual_m"] if measure == "anchors" else q["stacking_flip_tol_m"]
                if fl is None:
                    mirror_fail = fnote.lstrip("; ") or "no reflection"
                elif fl["kind"] != pf["kind"]:
                    mirror_fail = f"the axis is {fl['kind'] or 'no axis of the drawing'} now, not {pf['kind']}"
                elif measure in ("anchors", "stack") and fl["snapped_residual_m"] > lim:
                    # round R9 (findings 3, 5): the measure that carried the mirror must hold in these frames, about the axis the pin applies
                    mirror_fail = (f"the second anchor lies {fl['snapped_residual_m']:.2f} m off the reflection about the axis the pin applies "
                                   f"(over {lim:.2f} m): the {measure} no longer carry it")
                elif measure == "stack" and not (pf.get("confirmed_with") and all(c in mirrored_ids for c in pf["confirmed_with"])):
                    mirror_fail = (f"the storey that confirmed it ({pf.get('confirmed_by')}, by {', '.join(pf.get('confirmed_with') or []) or 'no anchors'}) "
                                   f"was not placed mirrored in this run")
                else:
                    flip_axis = 90.0 if fl["kind"] == "x" else 0.0
                    used.append(dec1)
                    d_theta, note = 0.0, (f"; MIRRORED about the {'vertical' if fl['kind'] == 'x' else 'horizontal'} axis (the two anchors say the "
                                          f"storey is drawn as the mirror image of the one below: {pf.get('why')}; carried by {measure}; inferred)")
                    turn = float((rb.registration or {}).get("rotation_deg") or 0.0) % 360.0
                    if abs(turn - 180.0) <= 1.0:      # round R8 (cause 4): the axis is the building frame's, the page record's kind is the drawing's
                        note += (f" [the storey was registered turned 180 degrees: the mirror about the {'vertical' if fl['kind'] == 'x' else 'horizontal'} axis "
                                 f"of the building is, in the drawing's own frame, a reflection in {'y' if fl['kind'] == 'x' else 'x'} (page record `mirrored`)]")
        if mirror_fail:
            # the shift alone was refused by the verifier (it is the mirror that made the pair): the storey is NOT placed by it, and no decision is applied
            msg = (f"the mirror the verifier measured does not hold in the frames as they stand: {mirror_fail}; the storey is not moved "
                   f"(the shift alone was refused: recorded, not applied)")
            for dec, *_ in pairs:
                out.append(outcome(dec, "failed", msg))
            warnings.append(f"the reasoning reader's stacking_anchor decisions {', '.join(d[0]['id'] for d in pairs)} ({rb.id}): {msg}")
            continue
        state, why = RG.anchor_state_flipped(shift, True, False, q, rb.id, flip_axis is not None)   # a storey on its anchor already still has to be mirrored
        if state in ("failed", "confirmed"):
            for dec, *_ in pairs:
                out.append(outcome(dec, state, why))
            continue
        level_id = (rb.level or {}).get("id")
        group = [rb]                         # the region the anchor stands on; a variant of the storey is registered (and pinned) by its own anchor
        agent = {"model": dec0.get("model"), "round": dec0.get("round"), "label": dec0.get("label"),
                 "measured": anchor_measured(dec0.get("effect") or {}, q) is True,
                 "decisions": [d["id"] for d in used],
                 "anchors": [f"{x[2].get('thing')} ({x[2].get('level')}) = {x[3].get('thing')} ({x[3].get('level')})" for x in pairs[:3]],
                 "reason": str(dec0.get("reason") or "")[:300]}
        recs = [RG.pin_level(r, reference, outlines, d_theta, pivot, shift, agent, flip_axis) for r in group]
        from wenart.schema import contracts as _C

        _C.enforce([m for r in group for m in _C.check_pin_registration(r.registration, f"pin of {r.id}")], "pin registration")    # R8 review, finding 10
        # a plan the rule reader laid on this plan's stairs (``stair_layer``) stands where it does: it follows the pin
        # (unless it has an anchor of its own: that places it)
        # (pass 2, S4) and so does a plan laid on a plan that follows: the chain of followers moves with its first plan
        moved_ids = {g.id for g in group}
        followers: list = []
        grew = True
        while grew:
            grew = False
            for fo in plans:
                if fo.id not in moved_ids and fo.id not in groups and (fo.registration or {}).get("method") == "stair_layer" \
                        and ((fo.registration or {}).get("stair_layer") or {}).get("target") in moved_ids:
                    RG.follow_level(fo, outlines, shift, (fo.registration["stair_layer"]["target"]),
                                    (flip_axis, pivot) if flip_axis is not None else None)
                    moved_ids.add(fo.id)
                    followers.append({"region": fo.id, "level": (fo.level or {}).get("id")})
                    grew = True
                    warnings.append(f"registration: {fo.id} follows {fo.registration['stair_layer']['target']} (laid on its stairs), "
                                    f"moved ({shift[0]:+.3f}, {shift[1]:+.3f}) m")
        moved = ", ".join(r.id for r in group)
        warnings.append(f"registration: {moved} ({level_id}) placed by the reasoning reader ({dec0.get('model')}, round {dec0.get('round')}, "
                        f"{dec0.get('label')}; decided_by agent): anchors {'; '.join(agent['anchors'])}, moved ({shift[0]:+.3f}, {shift[1]:+.3f}) m"
                        + (f", turned {d_theta:+.3f} degrees" if abs(d_theta) > 1e-9 else "") + note)
        # round R9 (cause 3): a shift-only anchor that stands on ANOTHER lower storey than the anchor used (two upper storeys, the lower one placed
        # by its own anchors) and that the mirror placement leaves over ``anchor_confirm_m`` off is superseded: recorded, not applied
        placed = RG.Pin(shift[0], shift[1], flip_axis, pivot) if flip_axis is not None else None
        if placed is not None:
            mirrored_ids.update(d["id"] for d in used)
        superseded: dict = {}
        if placed is not None:
            for dec, (pa, pb), a, _b in pairs:
                if any(dec is u for u in used) or a.get("region") == a0.get("region"):
                    continue
                pm = RG.pin_point(placed, pb)
                gap = math.hypot(pa[0] - pm[0], pa[1] - pm[1])
                if gap > q["anchor_supersede_m"]:
                    superseded[dec["id"]] = gap
        for dec, (pa, pb), *_ in pairs:
            if dec["id"] in superseded:
                by = [d["id"] for d in used]
                out.append(outcome(dec, "recorded", f"superseded by {', '.join(by)}: {rb.id} ({level_id}) is placed MIRRORED on its lower storey; this shift-only "
                                                    f"anchor between two upper storeys leaves its two things {superseded[dec['id']]:.2f} m apart there "
                                                    f"(over {q['anchor_supersede_m']:.2f} m); recorded, not applied"))
                warnings.append(f"the reasoning reader's stacking_anchor decision {dec['id']}: superseded by {', '.join(by)} (a mirrored placement): recorded, not applied")
                continue
            changed = {"shift_m": [round(shift[0], 3), round(shift[1], 3)], "rotation_deg": round(d_theta, 4),
                       "was": recs[0].get("was"), "regions": [r.id for r in group], "level": level_id, "followers": followers}
            if flip_axis is not None:
                changed.update(mirrored=True, flip_axis_deg=flip_axis, pivot=[round(float(pivot[0]), 4), round(float(pivot[1]), 4)])
            out.append(outcome(dec, "applied", f"{rb.id} ({level_id}) moved ({shift[0]:+.2f}, {shift[1]:+.2f}) m onto its anchor"
                               + (f", turned {d_theta:+.2f} degrees" if abs(d_theta) > 1e-9 else "") + note
                               + anchor_used_note(dec, dec0, pa, pb, shift, len(pairs), q, placed, any(dec is u for u in used[1:])), changed))
    return out


def anchor_used_note(dec: dict, used: dict, pa, pb, shift, n: int, q: dict, pin=None, second: bool = False) -> str:
    """Review of 9 Dec 2026 (S1): of several anchors of one pair of storeys, the first one moves the storey; the verdict of each says
    which was used and how the other stands against the placement: ``confirmed within`` (its two things lie within ``anchor_confirm_m``
    of each other after the move) or ``differs by`` (the metres they still lie apart)."""
    if n < 2:
        return ""
    if dec is used:
        return f"; {dec['id']} is the anchor used"
    import math

    if pin is not None:                              # round R9 (cause 3): a mirrored storey is placed by the reflection AND the shift
        from wenart.sheets import register as RG

        pm = RG.pin_point(pin, pb)
        gap = math.hypot(pa[0] - pm[0], pa[1] - pm[1])
    else:
        gap = math.hypot(pa[0] - pb[0] - shift[0], pa[1] - pb[1] - shift[1])
    if second:                                       # round R9 (review finding 9): the second anchor of a mirror is used too; its distance is the residual
        return f"; {used['id']} is the anchor used; this is the second anchor of the mirror, {gap:.2f} m off the reflection"
    if gap <= q["anchor_confirm_m"]:
        return f"; {used['id']} is the anchor used; this one is confirmed within {gap:.3f} m of it"
    return f"; {used['id']} is the anchor used; this one differs by {gap:.2f} m from it"


def np_pair(pa, pb):
    return (tuple(float(v) for v in pa), tuple(float(v) for v in pb))


def refused(by_id: dict, e: dict) -> Optional[str]:
    """Why a decision is refused: a region it names (its own, the one it repeats, the typical floor, the section) is not the region
    of that id in this reading (``region_matches`` over every pin of the effect), or None."""
    for key, rkey in (("pin", "region"), ("of_pin", "of"), ("plan_pin", "repeat_plan")):
        if e.get(key) is None:
            continue
        r = by_id.get(e.get(rkey)) if key != "pin" or e.get("op") != "storey_from_section" else by_id.get(e.get("section_region"))
        if r is None:
            return f"region {e.get(rkey)} is not in this reading of the sheets"
        why = region_matches(r, e, key)
        if why:
            return why
    return None


def user_levels(regions: list, pins: Optional[dict]) -> list:
    """Entries like the brief's ``plan_levels`` for the plans the drawing gives no level word: the storeys and repeats the
    agent decided (``{"box", "level", "agent"}``; ``assign_levels`` reads them for a plan with no level title)."""
    from wenart.sheets import levels as LV

    by_id = {r.id: r for r in regions}
    out = []
    for dec in decisions(pins, "storey", "repeat_of"):
        e = dec["effect"]
        r = by_id.get(e.get("region"))
        if r is None or getattr(r, "box", None) is None or refused(by_id, e):
            continue
        if r.title and LV.level_of(str(r.title.get("text") or "")) is not None:
            continue                                                       # the drawing's own title names the level
        if e["op"] == "storey":
            name = e.get("level_name")
        else:
            other = by_id.get(e.get("of"))
            name = (other.title or {}).get("text") if other is not None and other.title else None
            if name is None or LV.level_of(str(name)) is None:
                continue
        out.append({"box": list(r.box), "level": name, "agent": dec["id"], "region": r.id})
    return out


def level_outcomes(regions: list, entries: list, pins: Optional[dict], warnings: list) -> list:
    """After ``assign_levels``: what became of each ``user_levels`` entry (the plan got its level, or it did not)."""
    out = []
    by_id = {r.id: r for r in regions}
    listed = {en["agent"]: en for en in entries}
    for dec in decisions(pins, "storey", "repeat_of"):
        e = dec["effect"]
        r = by_id.get(e.get("region"))
        if r is None:
            out.append(outcome(dec, "not_found", f"region {e.get('region')} is not in this reading of the sheets"))
        elif refused(by_id, e):
            why = refused(by_id, e)
            out.append(outcome(dec, "failed", f"refused: {why}"))
            warnings.append(f"{r.file} {r.id}: the reasoning reader's {e['op']} decision {dec['id']} is refused: {why}")
        elif dec["id"] not in listed:
            out.append(outcome(dec, "recorded", f"{r.id} has a level word in its title ({(r.title or {}).get('text')!r}): the "
                                               f"drawing decides"))
        elif getattr(r, "user_level", None) and r.level:
            r.ai.append({"pass": int(dec.get("round") or 1), "model": str(dec.get("model") or "agent"), "class": None,
                         "level_word": str(listed[dec["id"]]["level"]), "variant_word": None,
                         "confidence": float(dec.get("confidence") or 0.5), "reason": str(dec.get("reason") or "")[:300]})
            r.level.setdefault("evidence", []).append({"file": r.file, "method": "ai", "confidence": float(dec.get("confidence") or 0.5),
                                                       "model": str(dec.get("model") or "agent"), "pass": int(dec.get("round") or 1),
                                                       "rule": f"reading_agent_{e['op']}", "text": str(dec.get("message") or "")[:200],
                                                       "region_id": r.id})
            warnings.append(f"{r.file} {r.id}: level {r.level['id']} {r.level['label']} by the reasoning reader "
                            f"({dec.get('model')}, round {dec.get('round')}, {dec.get('label')}): {dec.get('reason')}")
            note = (f"; the verified elevation {e['elevation']:+.2f} m is not pinned (the level word is taken)"
                    if e.get("elevation") is not None else "")
            out.append(outcome(dec, "applied", f"{r.id} is level {r.level['id']} ({r.level['label']}){note}", {"level": r.level["id"]}))
        else:
            out.append(outcome(dec, "failed", f"{r.id}: the level word {listed[dec['id']]['level']!r} gave no level"))
    return out


def storey_decisions(pins: Optional[dict], regions: Optional[list] = None) -> list:
    """The ``storey_from_section`` decisions as the storeys' evidence ladder takes them (``wenart.sheets.storeys``: the agent
    rung): ``[{id, level_name, order, repeat_plan, section, pitch_m, message, model, round, confidence, label}]``; one whose level
    word names no order is left to ``storey_outcomes`` (failed)."""
    from wenart.sheets import levels as LV

    out = []
    by_id = {r.id: r for r in regions or []}
    for dec in decisions(pins, "storey_from_section"):
        e = dec["effect"]
        if regions is not None and refused(by_id, e):
            continue                                                       # left to ``storey_outcomes`` (failed: refused)
        order = e.get("order")
        if order is None:
            lw = LV.level_of(str(e.get("level_name") or ""))
            order = lw.order if lw is not None else None
        if order is None or order < 1:
            continue                                                       # not a storey above the ground floor
        out.append({"id": dec["id"], "level_name": e["level_name"], "order": int(order), "repeat_plan": e["repeat_plan"],
                    "section": e.get("section_region"), "pitch_m": e.get("pitch_m"), "elevation": e.get("elevation"),
                    "message": str(dec.get("message") or "")[:200], "model": dec.get("model"), "round": dec.get("round"),
                    "confidence": dec.get("confidence"), "label": dec.get("label")})
    return out


def block_decisions(pins: Optional[dict], regions: Optional[list] = None) -> list:
    """The ``region_block`` decisions as the block reading takes them (``wenart.sheets.blocks.resolve(decisions=...)``): ``[{region, block, margin,
    reason, model, round}]`` (round S15); one whose region is not the region of that id in this reading is left to ``block_outcomes`` (refused)."""
    out = []
    by_id = {r.id: r for r in regions or []}
    for dec in decisions(pins, "region_block"):
        e = dec["effect"]
        if regions is not None and refused(by_id, e):
            continue
        out.append({"region": e["region"], "block": e["block"], "margin": float(e.get("margin") or 0.5),
                    "reason": str(dec.get("message") or dec.get("reason") or "decided by the reading agent")[:200],
                    "model": dec.get("model"), "round": dec.get("round"), "decision": dec.get("id")})
    return out


def block_outcomes(pins: Optional[dict], blocks: Optional[dict], warnings: list, regions: Optional[list] = None) -> list:
    """What became of the ``region_block`` decisions (round S15): ``applied`` when the block reading took the agent's block for the plan,
    ``confirmed`` when its own evidence says the same, ``failed`` otherwise (refused region, no block table, another block by the title)."""
    rows = {x.get("region"): x for x in (blocks or {}).get("plans") or []}
    by_id = {r.id: r for r in regions or []}
    out = []
    for dec in decisions(pins, "region_block"):
        e = dec["effect"]
        why = refused(by_id, e) if regions is not None else None
        if why:
            out.append(outcome(dec, "failed", f"refused: {why}"))
            warnings.append(f"the reasoning reader's region_block decision {dec['id']} is refused: {why}")
            continue
        row = rows.get(e["region"])
        if blocks is None or row is None:
            out.append(outcome(dec, "failed", "the drawing holds no block table or the region is no plan of it in this reading"))
            continue
        if row.get("decided_by") == "agent" and row.get("block") == e["block"]:
            out.append(outcome(dec, "applied", f"{e['region']} belongs to block {e['block']} (decided by the reading agent)",
                               {"region": e["region"], "block": e["block"]}))
            warnings.append(f"plan {e['region']}: block {e['block']} by the reasoning reader ({dec.get('model')}, round {dec.get('round')}, "
                            f"{dec.get('label')}): {dec.get('reason')}")
        elif row.get("block") == e["block"]:
            out.append(outcome(dec, "confirmed", f"the block reading places {e['region']} in block {e['block']} already ({row.get('decided_by')})"))
        else:
            out.append(outcome(dec, "failed", f"the block reading keeps {e['region']} in block {row.get('block')} ({row.get('decided_by')}): "
                                              f"an agent decision decides only a plan the code left undecided"))
    return out


def storey_outcomes(pins: Optional[dict], storeys: Optional[dict], warnings: list, regions: Optional[list] = None) -> list:
    """What became of the ``storey_from_section`` decisions (``storeys.infer`` records it in ``rec["agent"]``)."""
    got = {o["id"]: o for o in (storeys or {}).get("agent") or []}
    out = []
    by_id = {r.id: r for r in regions or []}
    for dec in decisions(pins, "storey_from_section"):
        why = refused(by_id, dec["effect"]) if regions is not None else None
        if why:
            out.append(outcome(dec, "failed", f"refused: {why}"))
            warnings.append(f"the reasoning reader's storey_from_section decision {dec['id']} is refused: {why}")
            continue
        o = got.get(dec["id"])
        if o is None:
            out.append(outcome(dec, "failed", f"{dec['effect'].get('level_name')!r} names no storey above the ground floor"))
            continue
        ch = {"level": o["level"], "label": dec["effect"].get("level_name"), "from_region": dec["effect"].get("repeat_plan")} \
            if o["outcome"] == "applied" else None
        out.append(outcome(dec, o["outcome"], o["message"], ch))
        if o["outcome"] == "applied":
            warnings.append(f"storey {o['level']} '{dec['effect'].get('level_name')}': built from the typical floor "
                            f"{dec['effect'].get('repeat_plan')} by the reasoning reader ({dec.get('model')}, round {dec.get('round')}, "
                            f"{dec.get('label')}): {dec.get('reason')}")
    return out


# ------------------------------------------------------------------------------------------------------ the drawn elevation (round S13)
ELEVATION_PITCH_RULE = "elevation_storey_lines_agent"


def storeys_all_assumed(methods) -> bool:
    """The one test of whether the storey heights are only an assumption (review S13 pass 8 M1): every level's floor height has the method ``None``
    or ``assumed`` (and there is at least one). The sheets stage takes the storey lines' pitch only then (``sheets``), and ``verify`` counts a storey line
    as a change of the draft only then; each side passes the methods of its own records (``floor_z.method``; a level's ``elevation_source`` read from a
    drawing is a measured one)."""
    methods = list(methods)
    return bool(methods) and all(m in (None, "assumed") for m in methods)


def elevation_pitch(pins: Optional[dict], p: Optional[dict] = None) -> Optional[dict]:
    """The storey pitch the accepted ``elevation_feature`` storey lines give (round S13): the median of ``(z_j - z_i) / (order_j - order_i)``
    over the consecutive orders at and above the ground floor that the lines name, at least ``elevation_pin_floors_min`` levels; None
    otherwise. ``{pitch_m, orders, decisions, evidence}``; the sheets stage pins the heights that only an assumption holds to it."""
    p = p or params()
    rows = {}
    for d in decisions(pins, "elevation_feature"):
        e = d["effect"]
        if e.get("feature") == "storey_line" and e.get("order") is not None and int(e["order"]) >= 0 and e.get("z_building") is not None:
            rows[int(e["order"])] = (float(e["z_building"]), d)
    if len(rows) < p["elevation_pin_floors_min"]:
        return None
    orders = sorted(rows)
    steps = sorted((rows[b][0] - rows[a][0]) / (b - a) for a, b in zip(orders, orders[1:]) if b > a)
    if not steps:
        return None
    return {"pitch_m": round(steps[len(steps) // 2], 3), "orders": orders, "decisions": [rows[o][1]["id"] for o in orders],
            "evidence": [x for o in orders for x in (rows[o][1]["effect"].get("evidence") or [])][:8]}


def elevation_outcomes(pins: Optional[dict], pitch: Optional[dict], applied: bool, warnings: list) -> list:
    """What became of the storey lines among the ``elevation_feature`` decisions in the sheets stage (``sheets.__init__``): applied when the
    heights took the pitch, recorded otherwise (the heights were measured by a drawing, the file names too few levels)."""
    out = []
    for dec in decisions(pins, "elevation_feature"):
        if dec["effect"].get("feature") != "storey_line":
            continue
        if applied and pitch and dec["id"] in pitch["decisions"]:
            out.append(outcome(dec, "applied", f"the storey lines of the file pin the pitch {pitch['pitch_m']:.2f} m a storey "
                                               f"(levels {pitch['orders']})", {"pitch_m": pitch["pitch_m"], "orders": pitch["orders"]}))
            warnings.append(f"heights: the reasoning reader's storey lines ({', '.join(pitch['decisions'])}) pin {pitch['pitch_m']:.2f} m a storey "
                            f"({dec.get('model')}, round {dec.get('round')})")
        elif dec.get("verdict") == "accepted_from_documents" and abs(float(dec["effect"].get("delta_m") or 0.0)) <= params()["elevation_line_tol_m"]:
            out.append(outcome(dec, "confirmed", "the drawn line is the reading's floor already"))
        else:
            out.append(outcome(dec, "recorded", "the heights were measured by a drawing, or the file names too few levels to pin a pitch"))
    return out


def shape_row(dec: dict) -> dict:
    """The ``shape_deltas`` row of an accepted ``elevation_feature`` decision (contract ``check_shape_deltas``)."""
    e = dec["effect"]
    kind = {"storey_line": "storey_height", "ground_line": "ground", "roof_line": "roof", "roof_spring": "roof"}.get(e.get("feature"), e.get("feature"))
    item = e.get("item_row") or {}
    msg = f"{e.get('feature')} of the {e.get('side')} elevation ({e.get('view')}), z {e.get('z_building')} m"
    if kind == "ground" and item.get("falls_m"):
        msg += f"; the ground line steps or falls {item['falls_m']} m along the facade (levels {item['profile_z']}): a ramp or a retaining wall"
    if kind == "band":
        msg = (f"a cornice band z {item.get('z0')} to {item.get('z1')} printed ({item.get('left_m')}/{item.get('right_m')} m beyond the walls) "
               f"is drawn on the {e.get('side')} elevation")
    return {"kind": kind, "facade": e.get("side"), "level": e.get("level"), "drawn": e.get("z_building"), "built": e.get("was"),
            "delta": e.get("delta_m"), "view": e.get("view"), "region": e.get("region"), "message": msg, "evidence": e.get("evidence") or [],
            "decided_by": "agent", "decision": dec["id"], "model": dec.get("model"), "round": dec.get("round"), "label": dec.get("label"),
            "item": item}


def apply_elevation(building: dict, dec: dict, p: dict) -> dict:
    """Round S13: what an accepted ``elevation_feature`` changes in the finished reading. A storey line is the sheets stage's (heights);
    a ground line writes the drawn ground of its facade into ``site.ground.levels`` (rule ``ground_from_elevation``: the terrain model
    keeps a drawn side level over a surface of isolated marks); every other feature (roof line, parapet, balcony, set-back, band) is a
    ``shape_deltas`` row with a ``shape_gap`` finding where the build cannot yet make it (``SHAPE_BUILT``): the next round's build reads them."""
    from wenart.schema import contracts as K

    e = dec["effect"]
    feat = e.get("feature")
    bad = K.check_elevation_effect(e)
    if bad:
        return outcome(dec, "failed", bad[0])
    if feat == "storey_line":
        return outcome(dec, "recorded", "a storey line is applied in the sheets stage (the heights); it was not part of this run")
    row = shape_row(dec)
    bad = K.check_shape_deltas([row])
    if bad:
        return outcome(dec, "failed", bad[0])
    gaps = building.setdefault("shape_deltas", [])
    gaps[:] = [g for g in gaps if g.get("decision") != dec["id"]]
    gaps.append(row)
    ch = {"shape_delta": row["kind"], "facade": row["facade"]}
    if feat == "ground_line" and e.get("z_building") is not None and e.get("side") in ("north", "south", "east", "west"):
        from wenart.blender import site as S

        site = building.setdefault("site", {})
        ground = site.setdefault("ground", {})
        levels = ground.setdefault("levels", [])
        levels[:] = [x for x in levels if x.get("decision") != dec["id"] and not (x.get("rule") == GROUND_RULE and x.get("side") == e["side"])]
        entry = {"side": e["side"], "z": {"value": float(e["z_building"]), "method": "derived", "confidence": p["elevation_ground_confidence"],
                                          "note": f"the drawn ground line of the {e['side']} elevation {e.get('view')}"},
                 "rule": GROUND_RULE, "decision": dec["id"], "evidence": e.get("evidence") or [], "decided_by": "agent",
                 "inferred": True, "reason": str(dec.get("reason") or "")[:200], "model": dec.get("model"), "round": dec.get("round")}
        # review pass 2 R2: the side is measured once, in ``site.ground_frame_rect`` (the frame the terrain is built in); verify stored the row in the
        # effect, the entry stores it again (``marks_check``) and the terrain reads it, it does not measure a second time
        row = e.get("marks_check") or S.measure_ground_side(building, e["side"], float(e["z_building"]))
        decided = e.get("prefer") == "elevation"
        conflicts = building.setdefault("ground_conflicts", [])
        conflicts[:] = [g for g in conflicts if g.get("decision") != dec["id"]]
        gaps = building.setdefault("shape_gaps", [])
        gaps[:] = [g for g in gaps if not (g.get("decision") == dec["id"] and g.get("feature") == "ground_line")]
        if row is not None:
            entry["marks_check"] = row
            entry["state"] = row["state"] if row["agrees"] else "conflict"
            if row["state"] == "agrees":          # review S13 pass 4: the plan's marks confirm the line: from the documents, not inferred
                entry["inferred"] = False
                entry["reason"] = f"the drawn level marks on the {e['side']} side agree with the line (worst {row['worst_m']} m)"
            elif row["state"] == "no_marks":      # nothing contradicts it and nothing confirms it: inferred, and it confirms no side for the terrain
                entry["reason"] = "no drawn mark within reach; from the elevation's ground line only"
        if row is not None and not row["agrees"]:
            msg = (f"the {e['side']} elevation {e.get('view')} ({e.get('item')}) draws the ground at z {e['z_building']} m; the drawn level marks on that side "
                   f"{[(round(m['x'], 2), round(m['y'], 2), m['z'], m.get('id')) for m in row['marks']]} differ by up to {row['worst_m']:.2f} m (more than "
                   f"{row['tol_m']} m)")
            conflict = {"kind": "ground_conflict", "severity": "major", "facade": e["side"], "decision": dec["id"],
                        "view": e.get("view"), "elevation_id": e.get("item"), "elevation_z": float(e["z_building"]), "marks": row["marks"],
                        "mark_ids": [m["id"] for m in row["marks"] if m.get("id")], "worst_m": row["worst_m"], "default": "keep_marks",
                        "decided": decided, "message": msg + ("; the reader decided for the elevation" if decided else
                                                              ": the marks stay, the side is not replaced (answer prefer elevation to replace them)"),
                        "evidence": e.get("evidence") or []}
            gap = {"kind": "shape_gap", "severity": "major", "feature": "ground_line", "facade": e["side"], "decision": dec["id"], "message": conflict["message"]}
            bad = K.check_conflict_rows([conflict], "ground_conflict", "ground_conflicts") + K.check_shape_gaps([gap])
            if bad:
                return outcome(dec, "failed", bad[0])
            conflicts.append(conflict)
            if not decided:
                gaps.append(gap)
                ch["ground_conflict"] = {"side": e["side"], "elevation_z": e["z_building"], "worst_m": row["worst_m"]}
                return outcome(dec, "recorded", conflict["message"], ch)
            entry["decided"] = True
            entry["state"] = "decided"            # the reader decided for the elevation over the marks: the terrain takes this side's drawn ground
            ch["ground_conflict_decided"] = {"side": e["side"], "elevation_z": e["z_building"], "worst_m": row["worst_m"]}
        bad = K.check_ground_levels([entry])
        if bad:
            return outcome(dec, "failed", bad[0])
        levels.append(entry)
        ch["ground_level"] = {"side": e["side"], "z": e["z_building"]}
        # review S13 pass 5: the side's drawn ground is WRITTEN to the record (state, label) here; the terrain BUILDS it only when the plan has no mark
        # surface or once ``sides_min`` sides are confirmed (``site.drawn_ground_wins``): "applied" says it is built, "recorded" that it is only written
        surface = ground.get("surface") if isinstance(ground.get("surface"), dict) else None
        built = surface is None or len(surface.get("points") or []) < 3 or S.drawn_ground_wins(ground, S.ground_frame_rect(building))
        what = (f"the {e['side']} ground is drawn at z {e['z_building']} m ({e.get('view')}), {entry['state'] if 'state' in entry else 'written'}; "
                f"{'the reading had the plinth at ' + str(e.get('plinth_top')) if e.get('plinth_top') is not None else 'no plinth known'}")
        if not built:
            return outcome(dec, "recorded", what + f"; written to the record, not built: the terrain takes the drawn ground only once "
                                                   f"{S.ground_from_elevation_params()['sides_min']} sides are confirmed against the plan's level marks", ch)
        return outcome(dec, "applied", what + "; built into the terrain", ch)
    if feat == "roof_spring" and e.get("part", "spring") in ("spring", "eaves") and e.get("z_building") is not None \
            and isinstance(building.get("roof"), dict):
        conflict = e.get("conflict")
        if conflict and not conflict.get("decided"):
            # review S13 pass 1 R3: the drawn eaves and the elevation's spring disagree and the reader has not decided for the elevation: both
            # values are listed, the build is not changed
            msg = (f"the {e.get('view')} spring mark {conflict.get('elevation_id')} stands at z {conflict['elevation_z']} m, the roof's drawn eaves "
                   f"({conflict.get('section_source')}, {', '.join(conflict.get('section_ids') or []) or 'no id'}) at {conflict['section_z']:.2f} m "
                   f"({conflict['difference_m']:+.2f} m): the section's eaves are kept; answer roof_spring with prefer elevation to build the elevation's")
            row_c = {"kind": "roof_eaves_conflict", "severity": "major", "decision": dec["id"], "view": e.get("view"), "section_z": conflict["section_z"],
                     "section_ids": conflict.get("section_ids") or [], "elevation_z": conflict["elevation_z"], "elevation_id": conflict.get("elevation_id"),
                     "default": "keep_section", "message": msg, "evidence": e.get("evidence") or []}
            gap = {"kind": "shape_gap", "severity": "major", "feature": "roof_spring", "facade": e.get("side"), "decision": dec["id"], "message": msg}
            bad = K.check_conflict_rows([row_c], "roof_eaves_conflict", "roof_conflicts") + K.check_shape_gaps([gap])
            if bad:
                return outcome(dec, "failed", bad[0])
            rows = building.setdefault("roof_conflicts", [])
            rows[:] = [g for g in rows if g.get("decision") != dec["id"]]
            rows.append(row_c)
            gaps = building.setdefault("shape_gaps", [])
            gaps[:] = [g for g in gaps if g.get("decision") != dec["id"]]
            gaps.append(gap)
            ch["roof_eaves_conflict"] = {"section_z": conflict["section_z"], "elevation_z": conflict["elevation_z"]}
            return outcome(dec, "recorded", msg, ch)
        # the build (``blender.roof.elevation_eaves`` and the vault) takes this where the roof has no drawn eaves, or where the reader decided for it
        old = building["roof"].get("eaves_from_elevation")
        entry = {"value": float(e["z_building"]), "kind": e.get("part", "spring"), "mark": e.get("mark_text"),
                 "evidence": e.get("evidence") or [], "decided_by": "agent", "inferred": True, "decision": dec["id"],
                 "reason": str(dec.get("reason") or "")[:200], "model": dec.get("model"), "round": dec.get("round"),
                 "decided": bool(conflict and conflict.get("decided"))}
        if isinstance(old, dict) and old.get("decision") != dec["id"]:
            entry["previous"] = {k: old.get(k) for k in ("value", "kind", "mark", "decision", "decided_by") if k in old}
        bad = K.check_eaves_from_elevation(entry)
        if bad:
            return outcome(dec, "failed", bad[0])
        building["roof"]["eaves_from_elevation"] = entry
        ch["roof_eaves_from_elevation"] = e["z_building"]
        return outcome(dec, "applied", f"the roof's {e.get('part', 'spring')} is at z {e['z_building']} m ({e.get('mark_text')!r} at a drawn line of {e.get('view')}); "
                                       + ("the reader decided for it over the drawn eaves: the build takes it" if entry["decided"] else
                                          "the build takes it as the eaves where the roof has no drawn height"), ch)
    built = SHAPE_BUILT.get(feat, False)
    gaps_all = building.setdefault("shape_gaps", [])
    gaps_all[:] = [g for g in gaps_all if g.get("decision") != dec["id"]]       # a re-apply replaces the decision's gap (review pass 1 M2)
    if not built:
        gap = {"kind": "shape_gap", "severity": "minor", "feature": feat, "facade": e.get("side"),
               "decision": dec["id"], "message": f"the build cannot make a {feat} from the drawn elevation yet: {row['message']}"}
        bad = K.check_shape_gaps([gap])
        if bad:
            return outcome(dec, "failed", bad[0])
        gaps_all.append(gap)
    return outcome(dec, "recorded", f"a {feat} of the drawn elevation is recorded as a shape delta ({row['message'][:100]})", ch)


GROUND_RULE = "ground_from_elevation"
SHAPE_BUILT = {}            # a feature the build makes from a shape delta (none yet: a delta is a ``shape_gap`` finding until the build reads it)


def mark_levels(building: dict, pins: Optional[dict]) -> list:
    """``reading_confidence: low``, its reason and an ``inferred`` evidence entry on every level the agent rung of the storey
    ladder built (``level_inference.storeys.inferred``, rule ``agent``); returns the level ids."""
    storeys = (building.get("level_inference") or {}).get("storeys") or {}
    by_dec = {d["effect"].get("level_name"): d for d in decisions(pins, "storey_from_section")}
    out = []
    for item in storeys.get("inferred") or []:
        if item.get("rule") != "agent":
            continue
        lv = next((x for x in building.get("levels") or [] if x.get("id") == item.get("level_id")), None)
        if lv is None:
            continue
        dec = by_dec.get(item.get("label")) or next(iter(by_dec.values()), {})
        lv["reading_confidence"] = "low"
        reason = (f"{lv['id']} '{lv.get('label')}' is no drawn plan: the reasoning reader read it in a section and code measured it; it is "
                  f"built from the typical floor {item.get('copy_of_region')} (inferred)")
        lv["reading_review"] = list(lv.get("reading_review") or []) + [reason]
        lv.setdefault("evidence", []).append(evidence(dec, "reading_agent_storey_from_section") if dec else
                                              {"file": "wenart.reading_agent", "method": "inferred", "confidence": 0.5,
                                               "rule": "reading_agent_storey_from_section", "note": reason})
        out.append(lv["id"])
    return out


# ------------------------------------------------------------------------------------------------------ the building
def _near(level: str, place, items: list, key: str, tol: float):
    best = None
    for it in items:
        if it.get("level_id") != level:
            continue
        c = key(it)
        if not c or place is None:
            continue
        d = ((c[0] - place[0]) ** 2 + (c[1] - place[1]) ** 2) ** 0.5
        if d <= tol and (best is None or d < best[0]):
            best = (d, it)
    return best[1] if best else None


def _opening_for(building: dict, e: dict, tol: float):
    ops = building.get("openings") or []
    o = next((x for x in ops if x.get("id") == e.get("target")), None)
    place = e.get("place")
    if o is not None and (place is None or o.get("center") is None or
                          ((o["center"][0] - place[0]) ** 2 + (o["center"][1] - place[1]) ** 2) ** 0.5 <= tol):
        return o
    return _near(e.get("level"), place, ops, lambda x: x.get("center"), tol)


def retype_opening(building: dict, dec: dict, p: dict) -> dict:
    e = dec["effect"]
    o = _opening_for(building, e, p["place_tol_m"])
    if o is None:
        if e.get("type") == "closed" and any(m.get("removed_by", {}).get("decision") == dec.get("id")
                                             for r in (building.get("level_inference") or {}).get("elevation_openings") or []
                                             for m in r.get("missing_in_plan") or []):
            return outcome(dec, "confirmed", f"{e.get('target')}: the elevation step did not build it again (the reader's 'closed' answer stands)")
        if str(e.get("target") or "").startswith("gp_"):
            return outcome(dec, "recorded", f"{e.get('target')} is a gap the rule reader did not build as an opening (its gap kind is "
                                            f"decided inside the reader and is not pinned in this round): recorded for the gate")
        return outcome(dec, "not_found", f"no built opening of {e.get('level')} stands at {e.get('target')} / {e.get('place')}")
    want, have = e["type"], o.get("type")
    if want == have:
        return outcome(dec, "confirmed", f"{o['id']} is a {have} already")
    if want == "closed" and o.get("inferred") and (o.get("size_from_elevation") or {}).get("rule") == "elevation_opening_missing_in_plan":
        return remove_elevation_opening(building, o, dec)
    if want == "closed":
        return outcome(dec, "recorded", f"{o['id']}: 'closed' would remove the opening and close its wall: not pinned in this round")
    wall = next((w for w in building.get("walls") or [] if w.get("id") == o.get("wall_id")), None)
    wall_h = float((wall or {}).get("height") or 2.8)
    before = {k: o.get(k) for k in ("type", "height", "sill_height", "swing_side")}
    o["type"] = want
    if want == "window":
        o["sill_height"] = p["window_sill_m"]
        o["height"] = min(p["window_height_m"], wall_h - p["window_sill_m"])
        o["swing_side"] = None
    else:
        o["sill_height"] = 0.0
        o["height"] = min(p["door_height_m"], wall_h)
    o["assumed"] = sorted(set(o.get("assumed") or []) | {"height", "sill_height"})
    o["status"] = "unverified"
    changed = {k: [before[k], o.get(k)] for k in before if before[k] != o.get(k)}
    o["adjusted_by_ai"] = adjusted(dec, "reading_agent_opening_type", changed)
    o.setdefault("evidence", []).append(evidence(dec, "reading_agent_opening_type"))
    return outcome(dec, "applied", f"{o['id']}: {have} -> {want}", changed)


def _side(vec) -> str:
    if not vec:
        return ""
    x, y = vec[0], vec[1]
    if abs(x) >= abs(y):
        return "right" if x > 0 else "left"
    return "up" if y > 0 else "down"


OPPOSITE = {"left": "right", "right": "left", "up": "down", "down": "up"}


def _stair_piece(building: dict, e: dict, p: dict):
    stairs = [f for f in building.get("furniture") or [] if f.get("type") in ("stair", "ramp")]
    piece = next((f for f in stairs if f.get("id") == e.get("stair")), None)
    if piece is None:
        piece = _near(e.get("level"), e.get("place"), stairs, lambda x: (x.get("footprint") or {}).get("center"),
                      max(p["place_tol_m"], p["reach_min_m"]))
    return piece


def correct_treads(building: dict, dec: dict, p: dict, out: dict) -> dict:
    """Round R2 (item 2): the tread count the DRAWING gives (a stair note, numbered treads: ``effect["tread_count"]``) above what the
    stair record holds is written to ``stair["steps_drawn"]`` (the count ``stair_steps`` and the rise checks read); the piece is
    labelled ``adjusted_by_ai`` (by the agent, the model, the round, the reason; the count before in ``changed``). Only after the
    stair route itself did not fail (a failed decision changes nothing). Returns the outcome (changed when the count was written)."""
    e = dec["effect"]
    tc = e.get("tread_count")
    if not tc or out["outcome"] not in ("applied", "confirmed"):
        return out
    piece = _stair_piece(building, e, p)
    if piece is None or not isinstance(piece.get("stair"), dict):
        return out
    data = piece["stair"]
    have = int(data.get("steps_drawn") or 0)
    if int(tc["drawn"]) <= have:
        return out
    data["steps_drawn"] = int(tc["drawn"])
    changed = {"steps_drawn": [tc.get("was"), int(tc["drawn"])]}
    prior = piece.get("adjusted_by_ai") if isinstance(piece.get("adjusted_by_ai"), dict) else {}
    piece["adjusted_by_ai"] = {**prior, **adjusted(dec, "reading_agent_stair_treads", {**(prior.get("changed") or {}), **changed})}
    msg = (f"{piece['id']}: {tc['drawn']} risers from the drawing ({tc.get('source')}), the record held "
           f"{tc.get('was') or 'none drawn'} (draft count {tc.get('draft_count')})")
    return outcome(dec, "applied", (out["message"] + "; " if out["outcome"] == "applied" else "") + msg, {**(out.get("changed") or {}), **changed})


DEFAULT_CEILING_SOURCES = ("assumed_default", "assumed", "default")


def note_elevation(building: dict, dec: dict, out: dict) -> dict:
    """Round S18 (17 Dec 2026): a stair note's rise that corrects the INFERRED elevation of a level (``effect["elevation_from_note"]``, measured
    by ``verify.note_elevation``): the level's ``elevation`` is set to the note's, labelled ``adjusted_by_ai`` (by the agent, the model, the round,
    the reason; the elevation before in ``changed``) with an ``elevation_inference`` that names the stair note; the previous ``elevation_inference`` is kept as ``previous`` and ``elevation_source`` is ``stair_note``; the ceiling height of the storey
    between the ends (the lower level's, a default) follows the new storey height (its before/after in that level's own record). A level whose elevation is drawn is never moved (the verdict refused it). ``level`` None
    (both ends inferred, neither moved) changes nothing. Only after the stair route itself did not fail."""
    move = (dec.get("effect") or {}).get("elevation_from_note")
    if not move or not move.get("level") or out["outcome"] not in ("applied", "confirmed"):
        return out
    lv = next((x for x in building.get("levels") or [] if x.get("id") == move["level"]), None)
    if lv is None or lv.get("elevation") is None:
        return out
    was, now = float(lv["elevation"]), float(move["now"])
    if abs(was - now) < 1e-6:
        return out
    lv["elevation"] = round(now, 4)
    changed = {"elevation": [was, now]}
    # the storey between the two ends changes by the move; its ceiling is the lower level's record: it follows when it is a default (storey height less the slab)
    lower_id = (dec.get("effect") or {}).get("from")
    low = next((x for x in building.get("levels") or [] if x.get("id") == lower_id), None)
    if low is not None and low.get("ceiling_height_source") in DEFAULT_CEILING_SOURCES and isinstance(low.get("ceiling_height"), (int, float)):
        storey_change = -(now - was) if move["level"] == lower_id else (now - was)
        before = float(low["ceiling_height"])
        source_before = low.get("ceiling_height_source")
        low["ceiling_height"] = round(before + storey_change, 4)
        low["ceiling_height_source"] = "stair_note"
        lprior = low.get("adjusted_by_ai") if isinstance(low.get("adjusted_by_ai"), dict) else {}
        lchanged = {"ceiling_height": [before, low["ceiling_height"]], "ceiling_height_source": [source_before, "stair_note"]}
        low["adjusted_by_ai"] = {**lprior, **adjusted(dec, "reading_agent_stair_note_elevation", {**(lprior.get("changed") or {}), **lchanged})}
        if low is lv:
            changed.update(lchanged)
    prev_inf = lv.get("elevation_inference")
    lv["elevation_inference"] = {"inferred": True, "rule": "stair_note_rise", "model": dec.get("model"), "round": dec.get("round"),
                                 "note": f"{move.get('text')} (stair {(dec.get('effect') or {}).get('stair')})", "was": was,
                                 "previous": prev_inf}
    changed["elevation_source"] = [lv.get("elevation_source"), "stair_note"]
    lv["elevation_source"] = "stair_note"
    prior = lv.get("adjusted_by_ai") if isinstance(lv.get("adjusted_by_ai"), dict) else {}
    lv["adjusted_by_ai"] = {**prior, **adjusted(dec, "reading_agent_stair_note_elevation", {**(prior.get("changed") or {}), **changed})}
    return outcome(dec, "applied", (out["message"] + "; " if out["outcome"] == "applied" else "") + move.get("text", ""), {**(out.get("changed") or {}), **changed})


def top_flight(building: dict, dec: dict, p: dict) -> dict:
    """Round R2 (item 3): ``stair_route`` with ``"to": "none"`` and ``"top_of"``: this stair, drawn on its own plan, is the top flight of
    the stair from the level below. The two records become one stair from the lower level to this level: the upper drawing is not built
    (``build: false``, the mechanism of ``to_building.arrival_only``: built once, from below), the lower stair keeps its own record
    (``stair["continues_as"]``), the slab of the level above loses the opening for the upper record (an evidence entry of rule
    ``stair_ends_below`` names it, as the shell reads it); both pieces are labelled ``adjusted_by_ai`` (by the agent, the model, the
    round, the reason). Nothing is changed when either stair is not found, or when the level above holds a stair over it."""
    e = dec["effect"]
    piece = _stair_piece(building, e, p)
    if piece is None:
        return outcome(dec, "not_found", f"no stair of {e.get('level')} stands at {e.get('stair')}")
    meas = e.get("top_of_measured") or {}
    lower = next((f for f in building.get("furniture") or [] if f.get("id") == e.get("top_of") and f.get("type") in ("stair", "ramp")), None)
    if lower is None:
        lower = _near(meas.get("level"), meas.get("place"), [f for f in building.get("furniture") or [] if f.get("type") in ("stair", "ramp")],
                      lambda x: (x.get("footprint") or {}).get("center"), max(p["place_tol_m"], p["reach_min_m"]))
    if lower is None:
        return outcome(dec, "not_found", f"the lower stair {e.get('top_of')} of {meas.get('level')} is not in this reading")
    if piece.get("build") is False and (piece.get("stair") or {}).get("top_of") == lower["id"]:
        return outcome(dec, "confirmed", f"{piece['id']} is the top of {lower['id']} already")
    above = meas.get("level_above")
    if above:
        over = [f["id"] for f in building.get("furniture") or [] if f.get("type") in ("stair", "ramp") and f.get("level_id") == above
                and f is not piece and _overlap_share(f, piece) > p["top_of_stair_above_share"]]
        if over:
            return outcome(dec, "failed", f"{above} has the stair {over[0]} over {piece['id']} in this reading: it continues, it does not end on "
                                          f"{piece.get('level_id')}; nothing is changed")
    before = {"build": piece.get("build"), "top_of": (piece.get("stair") or {}).get("top_of")}
    piece["build"] = False
    data = piece.setdefault("stair", {}) if isinstance(piece.get("stair"), dict) or piece.get("stair") is None else piece["stair"]
    data["top_of"] = lower["id"]
    piece["adjusted_by_ai"] = {**(piece.get("adjusted_by_ai") if isinstance(piece.get("adjusted_by_ai"), dict) else {}),
                               **adjusted(dec, "reading_agent_stair_top_of", {"build": [before["build"], False], "top_of": [None, lower["id"]]})}
    lstair = lower.setdefault("stair", {}) if isinstance(lower.get("stair"), dict) or lower.get("stair") is None else lower["stair"]
    lstair["continues_as"] = piece["id"]
    lower["adjusted_by_ai"] = {**(lower.get("adjusted_by_ai") if isinstance(lower.get("adjusted_by_ai"), dict) else {}),
                               **adjusted(dec, "reading_agent_stair_top_of", {"continues_as": [None, piece["id"]]})}
    removed = []
    for slab in building.get("slabs") or []:
        if slab.get("above_level_id") != above:
            continue
        keep = []
        for o in slab.get("openings") or []:
            (removed if o.get("furniture_id") == piece["id"] else keep).append(o)
        slab["openings"] = keep
        if piece["id"] in (slab.get("stairs") or []):
            slab["stairs"] = [x for x in slab["stairs"] if x != piece["id"]]
        slab.setdefault("evidence", []).append({
            "file": "wenart.reading_agent", "method": "inferred", "confidence": float(dec.get("confidence") or 0.5), "entity": piece["id"],
            "rule": "stair_ends_below", "model": dec.get("model"), "round": dec.get("round"),
            "reason": f"the reasoning reader ({dec.get('model')}, round {dec.get('round')}): {piece['id']} is the top of {lower['id']} from "
                      f"{lower.get('level_id')} and {above} draws rooms over it: no opening in this slab"})
    return outcome(dec, "applied", f"{piece['id']} is the top flight of {lower['id']} ({lower.get('level_id')} to {piece.get('level_id')}): one stair, "
                                   f"this drawing is not built, {len(removed)} slab opening(s) of {above} removed",
                   {"build": [before["build"], False], "top_of": lower["id"], "openings_removed": [o.get("id") for o in removed]})


def _overlap_share(a: dict, b: dict) -> float:
    from wenart.reading_agent.verify import stair_polygon

    pa, pb = stair_polygon(a), stair_polygon(b)
    if pa is None or pb is None or pb.area <= 0:
        return 0.0
    return pa.intersection(pb).area / pb.area


def turn_stair(building: dict, dec: dict, p: dict, warn=None) -> dict:
    if (dec.get("effect") or {}).get("top_of"):
        return top_flight(building, dec, p)
    return note_elevation(building, dec, correct_treads(building, dec, p, _turn_stair(building, dec, p, warn)))


def _turn_stair(building: dict, dec: dict, p: dict, warn=None) -> dict:
    from wenart.blender import stair_access as SA

    e = dec["effect"]
    stairs = [f for f in building.get("furniture") or [] if f.get("type") in ("stair", "ramp")]
    piece = next((f for f in stairs if f.get("id") == e.get("stair")), None)
    if piece is None:
        piece = _near(e.get("level"), e.get("place"), stairs, lambda x: (x.get("footprint") or {}).get("center"),
                      max(p["place_tol_m"], p["reach_min_m"]))
    if piece is None:
        return outcome(dec, "not_found", f"no stair of {e.get('level')} stands at {e.get('stair')}")
    data = piece.get("stair") if isinstance(piece.get("stair"), dict) else {}
    have = _side(data.get("direction"))
    if have == e["climbs_toward"]:
        return outcome(dec, "confirmed", f"{piece['id']} climbs {have} already")
    if data.get("direction_assumed", True) is False:
        return outcome(dec, "failed", f"{piece['id']}: its rise direction is drawn ({data.get('direction_source') or 'an arrow or numbers'}); "
                                       f"the drawing decides")
    if OPPOSITE.get(have) != e["climbs_toward"]:
        # a turn is a half turn: only the opposite side can be reached (review of 9 Dec 2026: a sideways ask was "applied" as a flip)
        return outcome(dec, "failed", f"{piece['id']} climbs {have or 'nowhere'}; a turn gives {OPPOSITE.get(have) or 'nothing'}, not "
                                       f"{e['climbs_toward']}: the stair is left as it is")
    before = {"direction": copy.deepcopy(data.get("direction")), "direction_assumed": data.get("direction_assumed")}
    snapshot, slabs0 = copy.deepcopy(piece), building.get("slabs")        # ``flip`` changes the piece in place and replaces the slabs
    ok, text = SA.flip(building, piece, why=f"the reasoning reader ({dec.get('model')}, round {dec.get('round')}): {dec.get('reason')}",
                       rule="reading_agent_stair_route")
    data = piece.get("stair") if isinstance(piece.get("stair"), dict) else {}
    now = _side(data.get("direction"))
    if not ok:
        return outcome(dec, "failed", text)
    changed = {"direction": [before["direction"], data.get("direction")]}
    if now != e["climbs_toward"]:
        # the flip lands elsewhere than asked: put the stair back as it was (``failed`` means nothing changed); the label keeps the
        # attempt on the piece and the warning in the run's log
        piece.clear()
        piece.update(snapshot)
        building["slabs"] = slabs0
        piece["adjusted_by_ai"] = {**(piece.get("adjusted_by_ai") if isinstance(piece.get("adjusted_by_ai"), dict) else {}),
                                   **adjusted(dec, "reading_agent_stair_route", {}), "reverted": True,
                                   "tried": {"direction": [before["direction"], changed["direction"][1]], "asked": e["climbs_toward"]}}
        msg = (f"{piece['id']}: a turn would land on {now}, the reader asked {e['climbs_toward']}: the decision is not carried out, the stair "
               f"is put back as it was ({have}); the attempt stays on the piece as adjusted_by_ai (reverted): {text}")
        if warn:
            warn(f"reasoning reader {dec.get('id')} (stair_route): {msg}")
        return outcome(dec, "failed", msg)
    piece["adjusted_by_ai"] = {**(piece.get("adjusted_by_ai") if isinstance(piece.get("adjusted_by_ai"), dict) else {}),
                               **adjusted(dec, "reading_agent_stair_route", changed)}
    return outcome(dec, "applied", f"{piece['id']}: turned {have} -> {now}: {text}", {"direction": [before["direction"], data.get("direction")]})


def refute_finding(building: dict, dec: dict) -> dict:
    """Round R2 (item 5): ``finding_verdict``: a verified verdict that a finding is false or by design is kept in
    ``building["agent_reading"]["finding_verdicts"]`` (written with the building) with the evidence ids and the reason; the reading
    check (``reading_check.agent_verdicts``) gives the matching finding the status ``refuted_by_agent`` and leaves it out of its counts,
    the structure loop (``loop.mark_refuted_by_agent``) does the same for its own findings. Nothing in the reading changes."""
    e = dec["effect"]
    if not e.get("evidence"):
        return outcome(dec, "failed", "a verdict without evidence is refused")
    if not e.get("fit_rule"):
        # review of 9 Dec 2026, pass 2 (B2): only a verdict whose evidence a fit rule of the finding's kind confirmed refutes a finding; a
        # kind without a rule, or a finding that was not open, is recorded and the finding stays in the counts
        return outcome(dec, "recorded", f"{e.get('finding')}: no fit rule confirmed the evidence (a finding kind without a rule, or a finding that "
                                        f"was not open): the verdict is recorded only, the finding keeps its status and its place in the counts")
    rows = building.setdefault("agent_finding_verdicts", [])
    if any(r.get("id") == dec["id"] for r in rows):
        return outcome(dec, "confirmed", f"{e['finding']} is {e['verdict']} already")
    rows.append({"id": dec["id"], "finding": e["finding"], "source": e.get("source"), "verdict": e["verdict"], "because": e.get("because"),
                 "evidence": list(e["evidence"]), "fit_rule": e["fit_rule"], "fingerprint": e.get("fingerprint"), "status": "refuted_by_agent",
                 "decided_by": "agent",
                 "model": dec.get("model"), "round": dec.get("round"), "label": dec.get("label"), "reason": str(dec.get("reason") or "")[:300],
                 **({"waived": e["waived"]} if e.get("waived") else {})})
    return outcome(dec, "applied", f"{e['finding']} ({e.get('source')}) is {e['verdict']}: its status becomes refuted_by_agent, "
                                   f"evidence {', '.join(e['evidence'][:4])}")


from wenart.schema.contracts import STAIR_VETO_KINDS            # one definition (pass 2, S5): the contract's


def apply_door_from_twin(building: dict, dec: dict) -> dict:
    """Round R5 (cause 3): the doors of a room's twin, cut into the reading (``complete.doors``: measured again on this building, the
    reader's file gives only the room's id)."""
    from wenart.blender.complete import doors as DO
    from wenart.blender.complete import params as cparams

    room_id = (dec.get("effect") or {}).get("room") or (dec.get("effect") or {}).get("target")
    room = next((r for r in building.get("rooms") or [] if r.get("id") == room_id), None)
    if room is None:
        return outcome(dec, "not_found", f"{room_id} is no room of this reading: no door is completed")
    from wenart.ingest import rule_guards as RG
    from wenart.reading_check import sense as S

    if not RG.active("r5_door_from_twin", building):
        return outcome(dec, "failed", "the rule r5_door_from_twin is switched off for this reading (rules_off): the reader's proposal does not turn it on")
    lid = room.get("level_id")
    # the room is measured again on THIS reading (review 1.5): a room that has its way in, or needs none, gets nothing from a proposal made on another one
    lv = next((x for x in building.get("levels") or [] if x.get("id") == lid), {})
    if not S.room_needs_door(room, lv, S.room_access(building, lid, ways_in=True)[0], [sp for _, sp in S.stairs_of(building, lid)]):
        return outcome(dec, "failed", f"{room_id} has a way in already or needs none (the reading check's rule 5): no door is completed")
    found = DO.room_doors(building, room, cparams())
    rec = DO.add_doors(building, room, found)
    if rec is None:
        return outcome(dec, "failed", found["why"] or f"no door is completed for {room_id}")
    for o in building.get("openings") or []:
        if o.get("id") in rec["items"]:
            # CLAUDE.md: every AI change carries the model, the round and the reason; the rule's own evidence stays first
            o.setdefault("evidence", []).append(dict(evidence(dec, "reading_agent_door_from_twin"), reason=str(dec.get("reason") or "")[:300]))
            o["adjusted_by_ai"] = adjusted(dec, "reading_agent_door_from_twin", {"added": [None, o["id"]]})
    return outcome(dec, "applied", f"{', '.join(rec['items'])}: the doors of the twin {found['twin']} ({found['frame']}) are cut into {room['level_id']}",
                   {"openings": rec["items"], "completion": rec["id"]})


def keep_completions(building: dict, decs: list) -> list:
    """``building["agent_completions"]``: the slabs the agent forces and the vetoes it gives, read by ``wenart.blender.complete``
    (``slabs``): ``[{"id", "action": "slab"|"none", "level", "target", "kind", "items", "reason", "model", "round", "label"}]``."""
    out = []
    rows = building.setdefault("agent_completions", [])
    have = {r.get("id") for r in rows}
    for dec in decs:
        e = dec["effect"]
        stair_kinds = sorted(set(e.get("veto_kinds") or []) & set(STAIR_VETO_KINDS))
        if e.get("completion") == "none" and stair_kinds and (e.get("veto_stairs") or e.get("veto_doors")):
            # round R2 (item 4): a veto of a stair completion (or of a door's landing) is read by the build's stair completion
            # (``complete.stairs.complete_ends``, ``landings.land_door``): it is skipped, the reason goes to the build log
            stairs = {f.get("id") for f in building.get("furniture") or [] if f.get("type") in ("stair", "ramp")}
            doors = {o.get("id") for o in building.get("openings") or [] if o.get("type") == "door"}
            names = [x for x in (e.get("veto_stairs") or []) if x in stairs] + [x for x in (e.get("veto_doors") or []) if x in doors]
            if not names:
                out.append(outcome(dec, "not_found", f"{', '.join((e.get('veto_stairs') or []) + (e.get('veto_doors') or []))} is no stair or "
                                                    f"door of this reading: the veto of {', '.join(stair_kinds)} reads nothing"))
                continue
            if dec["id"] not in have:
                rows.append({"id": dec["id"], "action": "veto_completion", "level": e.get("level"), "target": e.get("target"),
                             "kinds": stair_kinds, "stairs": [x for x in names if x in stairs], "doors": [x for x in names if x in doors],
                             "vetoes": list(e.get("vetoes") or []), "model": dec.get("model"), "round": dec.get("round"),
                             "label": dec.get("label"), "reason": str(dec.get("reason") or "")[:300]})
            if not ({"slab", "slab_piece"} & set(e.get("veto_kinds") or [])):
                out.append(outcome(dec, "applied", f"the build skips the {', '.join(stair_kinds)} completion of {', '.join(names)}: "
                                                   f"read by the stair completion, the reason goes to the build log"))
                continue
        if e.get("completion") == "door_from_twin":
            out.append(apply_door_from_twin(building, dec))
            continue
        if e.get("completion") == "none":
            if not ({"slab", "slab_piece"} & set(e.get("veto_kinds") or [])):
                out.append(outcome(dec, "recorded", "the veto names no slab completion here (" + (", ".join(e.get("veto_kinds") or [])
                                                                                                   or "the planner makes none")
                                   + "): only the slab rule reads a veto in this round"))
                continue
            if e.get("target") in {lv.get("id") for lv in building.get("levels") or []}:
                out.append(outcome(dec, "failed", f"a veto names a level ({e.get('target')}): it would drop every slab of it; only a room's "
                                                  f"veto is read"))
                continue
            row = {"id": dec["id"], "action": "none", "level": e.get("level"), "target": e.get("target"),
                   "vetoes": list(e.get("vetoes") or [])}
        elif e.get("completion") in ("slab", "slab_piece"):
            row = {"id": dec["id"], "action": "slab", "level": e.get("level"), "target": e.get("target")}
        else:
            out.append(outcome(dec, "recorded", f"a {e.get('completion')} at {e.get('target')} is the build planner's rule; it is "
                                               f"recorded, the planner decides"))
            continue
        row.update(model=dec.get("model"), round=dec.get("round"), label=dec.get("label"), reason=str(dec.get("reason") or "")[:300])
        known = {r.get("id") for r in building.get("rooms") or []} | {lv.get("id") for lv in building.get("levels") or []}
        if row["target"] not in known:
            out.append(outcome(dec, "recorded", f"{row['target']} is no built room or level of this reading: the slab rule cannot take it"))
            continue
        if dec["id"] not in have:
            rows.append(row)
        out.append(outcome(dec, "applied", f"{row['action']} at {row['target']} ({row['level']}) is read by the build's slab rule"))
    return out


def pinned_shifts(outcomes: list) -> dict:
    """``{level id: (dx, dy)}``: how far this run's stacking anchors moved each level (the applied outcomes of the sheets stage). A verdict
    measured on the packet's reading holds metres of the UNPINNED frame; a level this run pinned stands that much off (review of 10 Dec 2026,
    M1), so what the verdict carries in building metres (a drawn line, a label's place, an outline) is moved with it. The ingest refuses a
    turn, so a shift is the whole transform. A plan laid on the stairs of a pinned plan (a follower, ``changed.followers``) moves with it, so
    its level is shifted too; of two regions of one level that moved, the one of the lowest region id gives the level's shift, the order
    ``verify.compose_pins`` keeps (review of 10 Dec 2026, pass 2)."""
    best: dict = {}
    for o in outcomes or []:
        ch = o.get("changed") or {}
        if not (o.get("op") == "stacking_anchor" and o.get("outcome") == "applied" and ch.get("shift_m")):
            continue
        sh = (float(ch["shift_m"][0]), float(ch["shift_m"][1]))
        if ch.get("mirrored") and ch.get("flip_axis_deg") is not None and ch.get("pivot"):
            from wenart.sheets import register as RG

            sh = RG.Pin.from_record(ch)           # review 1.2: the whole transform, the reflection too
        rows = [((ch.get("regions") or [""])[0] or "", ch.get("level"))] + [(x.get("region") or "", x.get("level")) for x in ch.get("followers") or []]
        for rid, lv in rows:
            if lv and (lv not in best or rid < best[lv][0]):
                best[lv] = (rid, sh)
    return {lv: sh for lv, (_, sh) in best.items()}


# round R4 (cause 2, review fix B1): the order is ``reading_agent.order.tier_of_effect``, the function ``verify`` sorts by too: the walls the reader
# builds first, a removal and the rest in the file's order


def apply_one(building: dict, dec: dict, p: dict, decisions=None, shifts=None, warn=None) -> Optional[dict]:
    """The outcome of ONE decision of the ingest's end, by its op (the one dispatch: ``apply_building`` and ``agent_carry`` both call it). None for a
    ``completion`` other than the hull: those are taken together by ``keep_completions`` once every other decision is in."""
    op = (dec.get("effect") or {}).get("op")
    if op == "opening_type":
        return retype_opening(building, dec, p)
    if op == "stair_route":
        return turn_stair(building, dec, p, warn)
    if op == "completion":
        if (dec.get("effect") or {}).get("completion") != "hull_wall":
            return None
        from wenart.ingest import agent_hull as AH
        from wenart.ingest import agent_build as AB

        return AH.apply_hull(building, dec, AB._p(), decisions)
    if op in ("line_role", "room_add", "opening_merge", "opening_add"):
        from wenart.ingest import agent_build as AB

        return {"line_role": lambda: AB.set_line_role(building, dec, p, decisions, shifts),
                "room_add": lambda: AB.add_room(building, dec, p, decisions, shifts),
                "opening_merge": lambda: AB.merge_openings(building, dec, p),
                "opening_add": lambda: AB.add_opening(building, dec, p, shifts)}[op]()
    if op == "outdoor_outline":
        from wenart.ingest import agent_outdoor as AO

        return AO.apply(building, dec, outcome, adjusted)
    if op == "outdoor_kind":                      # round S21: what an unlabelled strip is
        from wenart.ingest import agent_outdoor as AO

        return AO.apply_kind(building, dec, outcome, adjusted)
    if op == "finding_verdict":
        return refute_finding(building, dec)
    if op == "elevation_feature":
        return apply_elevation(building, dec, p)
    if op == "tag_binding":                       # round S14: a size tag's binding (merge of S14 and S19)
        return tag_outcome(building, dec)
    if op in RECORDED_OPS:
        what = {"stacking_anchor": "the registration of the levels is the rule reader's; the anchor is recorded",
                "keep": "the draft's answer stands"}[op]
        return outcome(dec, "recorded", what)
    if op in SHEET_OPS:
        return outcome(dec, "recorded", f"{op} is taken by the sheets stage; it was not part of this run")
    return outcome(dec, "failed", f"unknown op {op!r}")


def apply_building(building: dict, pins: Optional[dict], sheet_outcomes: Optional[list] = None, warn=None, decisions=None) -> list:
    """The building-level decisions on the finished reading (in place); returns every outcome, the sheets stage's first, and
    writes ``building["agent_reading"]``."""
    if not pins:
        return []
    p = params()
    outs = list(sheet_outcomes or [])
    seen = {o["id"] for o in outs}
    comp = []
    shifts = pinned_shifts(outs)
    # round R4 (cause 2): in dependency order, as ``verify.verify_all`` measured them: the walls the reader proposes first (a room or an opening
    # of the same file rests on them), the rest in the file's order
    from wenart.reading_agent import order as OD

    hulls = []             # round S6 (review 3): (decision, index of its outcome): the hull is applied once more after the rest of the file
    from wenart.ingest import agent_carry as AC       # round S19: a decision on a drawn level reaches the levels that copy it

    every = list(pins.get("decisions") or [])
    took: dict = {}        # hull: index of the outcome -> the clones that took its first pass
    for dec in sorted(every, key=lambda d: OD.tier_of_effect(d.get("effect") or {})):
        op = (dec.get("effect") or {}).get("op")
        if dec["id"] in seen:
            continue
        n_before = len(outs)
        try:
            out = apply_one(building, dec, p, decisions, shifts, warn)
            if out is None:                  # a completion other than the hull: one batch below (``keep_completions``)
                comp.append(dec)
            else:
                outs.append(out)
                if op == "completion":       # round S6 (cause 1): the reader's hull completion is APPLIED (it was recorded only): ``agent_hull``
                    hulls.append((dec, len(outs) - 1))
        except Exception as exc:  # noqa: BLE001 - one decision that cannot be applied never stops the reading
            outs.append(outcome(dec, "failed", f"{type(exc).__name__}: {str(exc)[:160]}"))
        if len(outs) > n_before and op in AC.CARRY_OPS and outs[-1]["outcome"] == "applied":
            try:       # round S19: the same change on every level that copies this one (a completion other than the hull is carried below)
                t = AC.carry(building, dec, outs[-1], every, p, decisions, shifts)
            except Exception as exc:  # noqa: BLE001 - a copy that cannot take it never undoes the source
                t = []
                outs[-1]["carried_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
            if t and op == "completion":
                took[len(outs) - 1] = t
    for dec, k in hulls:
        # a room a ``room_add`` of the file built is a room behind a line the first pass found none behind (``agent_hull.merge_passes``; verify does the same)
        try:
            from wenart.ingest import agent_hull as AH
            from wenart.ingest import agent_build as AB

            carried = {x: outs[k][x] for x in ("reached", "carried", "carried_detail") if x in outs[k]}
            outs[k] = AH.merge_passes(outs[k], AH.apply_hull(building, dec, AB._p(), decisions))
            outs[k].update(carried)
            for clone, entry, first in took.get(k, []):        # the copies take the second pass too, as the source did
                if entry["outcome"] not in ("applied", "confirmed"):
                    continue                                   # a copy that could not take the first pass was restored: nothing to add to
                snap = AC.snapshot(building, clone["effect"]["level"], clone.get("carried_from"))
                try:
                    merged = AH.merge_passes(first, AH.apply_hull(building, clone, AB._p(), decisions))
                except Exception as exc:  # noqa: BLE001 - the first pass of that copy stands
                    AC.restore(building, snap)
                    entry["message"] += f" (the second pass after the rooms failed: {type(exc).__name__}: {str(exc)[:120]}; undone)"
                    continue
                entry.update(outcome=merged["outcome"], message=merged["message"], **({"changed": merged["changed"]} if merged.get("changed") else {}))
            if took.get(k):
                AC.retally(outs[k])
            elif outs[k]["outcome"] == "applied" and "reached" not in outs[k]:       # built only by the second pass: carried once, after the rooms
                AC.carry(building, dec, outs[k], every, p, decisions, shifts)
        except Exception as exc:  # noqa: BLE001 - the second pass never undoes the first
            outs[k]["message"] += f" (the second pass after the rooms failed: {type(exc).__name__}: {str(exc)[:120]})"
    first_comp = len(outs)
    outs += keep_completions(building, comp)
    for dec, row in zip(comp, outs[first_comp:]):
        if row["outcome"] == "applied":
            try:
                AC.carry(building, dec, row, every, p, decisions, shifts)
            except Exception as exc:  # noqa: BLE001
                row["carried_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
    marked = mark_levels(building, pins)
    from wenart.schema import contracts as CT

    for problem in CT.check_agent_reading_outcomes(outs):       # the carried record crosses to apply's report, the gate and verify: a malformed one is said, never silent
        if warn:
            warn(f"reasoning reader outcome: {problem}")
    counts = {k: sum(1 for o in outs if o["outcome"] == k) for k in OUTCOMES}
    carried = sum(int(o.get("carried") or 0) for o in outs)
    if carried:
        counts["carried"] = carried       # round S19: the edits that reached a copy of the level a decision acts on (not outcomes of decisions)
    building["agent_reading"] = {"version": 1, "model": pins.get("model"), "round": pins.get("round"), "source": pins.get("_path"),
                                 "decided_by": "agent", "levels_marked_low": marked, "counts": counts,
                                 "decisions": outs}
    for o in outs:
        if warn and o["outcome"] in ("applied", "failed", "not_found", "recorded"):
            warn(f"reasoning reader {o['id']} ({o['op']}): {o['outcome']}: {o['message']}")
    return outs


def summary_md(outs: list) -> str:
    from wenart.ingest import agent_carry as AC

    lines = ["| decision | op | outcome | what | levels reached |", "|---|---|---|---|---|"]
    lines += [f"| {o['id']} | {o['op']} | {o['outcome']} | {str(o['message'])[:140].replace('|', '/')} | {AC.reached_text(o).replace('|', '/')} |" for o in outs]
    return "\n".join(lines) + "\n"
