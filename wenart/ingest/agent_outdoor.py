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
