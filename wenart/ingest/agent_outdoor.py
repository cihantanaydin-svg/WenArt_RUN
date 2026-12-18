"""Apply an ``outdoor_outline`` decision of the reasoning reader to the finished reading (round S15, 17 Dec 2026, rule R5).

What: the reader chose, for an outdoor space whose built outline and printed area disagree, one of the rectangles the drawing draws round its
label (``levels.outdoor.drawn_candidates``, kept on the space as ``outline_candidates``; ``reading_agent.verify.v_outdoor_outline`` measured
the candidate against the printed area). ``apply`` puts that rectangle in as the space's outline: polygon, area, method ``strokes``, the
``outline`` record (the drawn rectangle with its edge ids and both areas, ``decided_by: agent`` with the model, the round and the reason), the
conformance record ``outdoor_area`` measured again, and ``adjusted_by_ai``. A candidate beyond the tolerance of the printed area is built and
the ``outdoor_area`` finding stays (a drawn outline is never scaled to a number).

Why: the rule reader closes a label from the strokes it reads; a railing on a layer it does not read, a symbol across the face or a facade that
lacks a wing left it with a rectangle scaled to the printed area (real13's west balconies: 3.44 m2 against 5.70 m2 printed). The reasoning reader
sees the drawing and points at the candidate that is the balcony; code decides whether the drawing and the printed area agree. No coordinate
comes from the reader: the polygon is the candidate's, resolved by code.

How: pure on the building dict (in place). The space is found by its id; a space whose polygon already is the candidate is ``confirmed``; a space
the candidate no longer fits (the id gone) is ``not_found``. The derived pieces of the space (its steps, its roof, its posts) stay as the levels
model made them: the candidate is a balcony outline, and the build reads the polygon.
"""
from __future__ import annotations

import copy
from typing import Optional


def apply(building: dict, dec: dict, outcome, adjusted) -> dict:
    """The outcome of one decision (``agent_reading.outcome``); ``adjusted`` builds the ``adjusted_by_ai`` record."""
    from wenart.levels import outdoor as OD
    from wenart.schema import contracts as CT

    e = dec.get("effect") or {}
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    sp = next((s for s in site.get("outdoor_spaces") or [] if s.get("id") == e.get("space")), None)
    if sp is None:
        return outcome(dec, "not_found", f"outdoor space {e.get('space')} is not in this reading")
    cand = next((c for c in sp.get("outline_candidates") or [] if c.get("candidate_id") == e.get("candidate")), None)
    if cand is None:
        return outcome(dec, "failed", f"outdoor space {sp['id']} lists no candidate {e.get('candidate')!r} in this reading")
    if abs(float(sp.get("area_m2") or 0.0) - float(cand["area_m2"])) <= 0.01 and sp.get("method") == "strokes":
        return outcome(dec, "confirmed", f"{sp['id']} is built on this outline already")
    was = {"area_m2": sp.get("area_m2"), "method": sp.get("method"), "polygon": copy.deepcopy(sp.get("polygon"))}
    dr = copy.deepcopy(cand.get("drawn_rectangle") or {})
    dr.update(decided_by="agent", model=dec.get("model"), round=dec.get("round"), decision=dec.get("id"), candidate=cand.get("candidate_id"))
    sp["polygon"] = copy.deepcopy(cand["polygon"])
    sp["area_m2"] = cand["area_m2"]
    sp["method"] = "strokes"
    sp["outline"] = {"layers": cand.get("layers"), "entities": cand.get("entities"), "bridges": [], "drawn_rectangle": dr,
                     "replaces": {"method": was["method"], "area_m2": was["area_m2"], "polygon": was["polygon"],
                              "reason": f"the reasoning reader chose drawn candidate {cand.get('candidate_id')} ({dec.get('model')}, round {dec.get('round')}): {dec.get('reason')}"}}
    sp["reason"] = (f"{sp.get('kind')} '{sp.get('label')}' on {sp.get('level_id')}: the outline is the rectangle the drawing draws round the label "
                    f"({cand['area_m2']:.2f} m2), chosen by the reasoning reader ({dec.get('model')}, round {dec.get('round')}): {dec.get('reason')}; "
                    f"it replaces the {was['method']} outline of {was['area_m2']} m2 (inferred)")
    chk = OD.area_check(sp)
    if chk is not None:
        sp["outdoor_area"] = chk
    sp["adjusted_by_ai"] = adjusted(dec, "outdoor_outline", {"area_m2": [was["area_m2"], sp["area_m2"]], "method": [was["method"], "strokes"]})
    sp.setdefault("evidence", []).append({"file": "", "method": "inferred", "confidence": 0.7, "rule": "reading_agent_outdoor_outline",
                                          "text": f"decision {dec.get('id')} ({dec.get('model')}, round {dec.get('round')}): {cand.get('reason')}",
                                          "model": dec.get("model"), "round": dec.get("round")})
    problems = CT.check_outdoor_space(sp, building)
    if problems:
        return outcome(dec, "failed", "the space no longer meets its contract: " + "; ".join(problems[:2]))
    return outcome(dec, "applied", f"{sp['id']}: outline {was['area_m2']} m2 -> {sp['area_m2']} m2 (the drawn rectangle {cand.get('candidate_id')})",
                   {"space": sp["id"], "area_m2": [was["area_m2"], sp["area_m2"]]})


def apply_kind(building: dict, dec: dict, outcome, adjusted) -> dict:
    """An ``outdoor_kind`` decision (round S21, 18 Dec 2026, rule R5; ``reading_agent.verify.v_outdoor_kind`` measured it against the storey above).
    A built unlabelled strip (``strip`` on the space): ``loggia`` / ``balcony`` / ``terrace`` set the space's kind (cover ``building`` for a loggia, none
    else), its strip decision (``decided_by agent`` with the model, the round and the reason) and ``adjusted_by_ai``; ``not_outdoor`` takes the space out
    of ``site.outdoor_spaces`` and lists it on ``outdoor_spaces_refused`` with the reason (its reading row says so and is never built again). A listed
    strip answered with a kind moves to ``site.outdoor_strips`` with the ``answer``; the next levels run builds it (``levels.outdoor.strip_areas``).
    The guard stays the drawn outer line's; a roof the old kind planned is not planned again here (the next levels run does)."""
    from wenart.schema import contracts as CT

    e = dec.get("effect") or {}
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    want, ref = e.get("kind"), e.get("space")
    reason = f"the reasoning reader's decision ({dec.get('model')}, round {dec.get('round')}): {dec.get('reason')}"
    sp = next((s for s in site.get("outdoor_spaces") or [] if s.get("id") == ref), None)
    if sp is None:
        row = next((r for r in site.get("outdoor_strips_listed") or [] if r.get("id") == ref), None)
        if row is None:
            done = next((r for r in site.get("outdoor_strips") or [] if r.get("id") == ref and (r.get("answer") or {}).get("decision") == dec.get("id")), None)
            return outcome(dec, "confirmed" if done else "not_found", f"strip {ref} " + ("is answered already" if done else "is not in this reading"))
        if want not in ("loggia", "balcony", "terrace"):
            return outcome(dec, "not_found", f"listed strip {ref}: no change for {want}")
        row["answer"] = {"kind": want, "decided_by": "agent", "model": dec.get("model"), "round": dec.get("round"), "decision": dec.get("id"), "reason": dec.get("reason")}
        row.pop("why_not", None)
        row["reason"] = f"a listed strip with no outdoor furniture, named {want} by {reason}"
        row["space"] = {"built": False, "reason": "answered by the reasoning reader: built by the next levels run", "finding": "answer_pending"}
        site["outdoor_strips_listed"] = [r for r in site["outdoor_strips_listed"] if r is not row]
        site.setdefault("outdoor_strips", []).append(row)
        return outcome(dec, "applied", f"listed strip {ref} moved to the strips to build as a {want} at the next levels run", {"strip": ref, "kind": [None, want]})
    st = sp.get("strip") if isinstance(sp.get("strip"), dict) else None
    if st is None:
        return outcome(dec, "failed", f"{ref} is no unlabelled strip")
    was = sp.get("kind")
    row = next((r for r in site.get("outdoor_strips") or [] if r.get("id") == st.get("id")), None)
    if want == "not_outdoor":
        site["outdoor_spaces"] = [s for s in site["outdoor_spaces"] if s is not sp]
        site.setdefault("outdoor_spaces_refused", []).append({"area_id": sp.get("area_id"), "label": sp.get("label"), "level_id": sp.get("level_id"),
                                                                "polygon": sp.get("polygon"), "method": sp.get("method"),
                                                                "refused": {"rule": "reading_agent_outdoor_kind", "reason": f"not outdoor: {reason}"}})
        if row is not None:
            row["space"] = {"built": False, "reason": f"not outdoor: {reason}", "finding": "answer"}
        return outcome(dec, "applied", f"{ref}: the {was} built from the strip is withdrawn (not outdoor)", {"space": ref, "kind": [was, "not_outdoor"]})
    if want == was:
        # review pass 1, M3: the reasoning reader agrees with the code: the decision says so (``decided_by agent``, ``confirmed``) and the question is not asked again
        if (st.get("decision") or {}).get("decided_by") != "agent":
            st["decision"] = dict(st["decision"], decided_by="agent", confirmed=True, model=dec.get("model"), round=dec.get("round"),
                                  reason=f"{st['decision'].get('reason')}; confirmed by {reason}")
        return outcome(dec, "confirmed", f"{ref} is a {was} already: the code's reading is confirmed")
    sp["kind"], sp["cover"] = want, ("building" if want == "loggia" else None)
    st["decision"] = dict(st["decision"], kind=want, decided_by="agent", model=dec.get("model"), round=dec.get("round"),
                          reason=f"{want}: {reason}", was=was)
    sp["adjusted_by_ai"] = adjusted(dec, "outdoor_kind", {"kind": [was, want]})
    sp.setdefault("evidence", []).append({"file": "", "method": "inferred", "confidence": float(dec.get("confidence") or 0.6), "rule": "reading_agent_outdoor_kind",
                                          "text": f"decision {dec.get('id')} ({dec.get('model')}, round {dec.get('round')}): {dec.get('reason')}",
                                          "model": dec.get("model"), "round": dec.get("round")})
    problems = CT.check_outdoor_space(sp, building)
    if problems:
        sp["kind"], sp["cover"] = was, ("building" if was == "loggia" else None)
        return outcome(dec, "failed", "the space no longer meets its contract: " + "; ".join(problems[:2]))
    return outcome(dec, "applied", f"{ref}: {was} -> {want}", {"space": ref, "kind": [was, want]})
