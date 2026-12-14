"""Complete, don't refuse (round F1, 8 Dec 2026; phase 1 of ``docs/roadmap_structure.md``; the founding rule "hypothesise,
then verify" of CLAUDE.md, user decision of 8 Dec 2026).

What: where the drawing is silent, the build completes the building like an architect would, and says so. Every completion
is built, labelled ``inferred`` (``inferred: true``, evidence ``method: inferred`` with the rule and the reason), listed in
``building["completions"]`` (a record per change, contract ``wenart.schema.contracts.check_completions``) and logged by the
build (warnings, assumed items). A completion never moves or deletes a drawn line the checks confirm: it adds, or grows what
it adds to (a slab outline, an inferred roof); the drawn value stays in the record (``drawn_*``, ``outline_before``).

The rules, one module each (round F1 builds them one commit at a time), every one behind a switch (``rule_guards.RULES``,
all on; ``WENART_RULES_OFF=f1_slab_cover`` or the brief's ``rules_off`` switches one off):

| # | switch | module | what it completes |
|---|---|---|---|
| 1 | ``f1_slab_cover`` | ``slabs`` | a slab under every room, balcony and terrace of every built level |
| 2 | ``f1_stair_arrival`` | ``stairs`` | an open stair: continues on the next stair, gets a landing and a passage to the main floor |
| 3 | ``f1_roof_cover`` | ``roofs`` | a flat roof over the top storey where none is read; a stored outline grows to the top storey's rooms |
| 4 | ``f1_hull_closed`` | ``hulls`` | an outer wall end that leaves an unexplained gap is closed along the line of a wall or at an L corner, never on a free diagonal |
| 6 | ``f1_door_landing`` | ``landings`` | E1's option for a drawn door of an upper storey that steps onto nothing: a landing room outside it |
| 7 | ``r5_door_from_twin`` | ``doors`` | a level that draws no interior door (its entrance doors, if any, are no interior doors): each room it cannot enter gets the way in of its twin on a level that draws doors (round R5) |
| 8 | ``m3_storey_cover`` | ``slabs`` (``storey_cover``) | a roof slab over every part of a storey that the storey above does not cover (round M3) |

Where it runs: ``build.prepare_once`` (pure, before the slabs and the roof are planned), on the variant's building the build
works on, so ``scene/building_built.json`` carries the completions; the pre-flight's ``completeness`` check
(``slabs.slab_gaps`` and the stair walk) and the replay's ``prepare_once`` consumer see the same. The reading's own
``building.json`` is not changed (the regression set and the reading score measure the reading, not its completion).

How: pure Python and shapely (Blender's Python has no PyYAML, no jsonschema: the thresholds are ``BUILTIN``, a copy of the
``complete:`` block of ``wenart/defaults.yaml`` that a test pins). No project, layer or block name anywhere; no AI.
"""
from __future__ import annotations

import copy
from typing import Optional

# A copy of the ``complete:`` block of wenart/defaults.yaml (tests pin it): the code runs where PyYAML is missing.
BUILTIN = {
    "slab_tol_m": 0.05, "slab_close_m": 0.30, "slab_piece_min_m2": 0.25, "slab_room_min_m2": 0.25, "slab_thickness_m": 0.20,
    "slab_no_types": ["void", "light_well", "lightwell", "air_shaft", "shaft", "well", "atrium_void"],
    "cover_min_area_m2": 0.2, "cover_min_width_m": 0.15, "cover_rise_min_m": 0.5, "cover_tol_m": 0.05,
    "stair_continue_share": 0.50, "stair_patch_margin_m": 0.30, "stair_door_width_m": 0.90, "stair_door_height_m": 2.10,
    "stair_door_search_m": 3.0, "stair_door_step_m": 0.10, "stair_wall_gap_m": 0.10,
    "stair_floor_min_m2": 20.0, "stair_bridge_max_m": 6.0,
    "stair_probe_half_min_m": 0.15, "stair_probe_inset_m": 0.05, "stair_wall_extra_m": 0.20, "stair_wall_reach_m": 0.50,
    "stair_wall_thickness_m": 0.20, "stair_door_edge_m": 0.10,
    "roof_tol_m": 0.30, "roof_room_min_m2": 0.50,
    "hull_join_m": 0.05, "hull_gap_max_m": 3.0, "hull_open_m": 0.50, "hull_inset_m": 0.15,
    "hull_line_angle_deg": 5.0, "hull_line_tol_m": 0.10, "hull_corner_min_deg": 20.0, "hull_column_max_m": 0.45, "hull_overshoot_m": 0.50,
    "hull_back_m": 0.30, "hull_room_m": 0.60, "hull_recess_m": 0.30, "hull_label_m": 4.0, "hull_side_probe_m": 0.5, "hull_confirm_m": 0.10,
    "landing_depth_m": 1.20, "landing_side_m": 0.30, "landing_min_m2": 0.60,
    "landing_door_min_m": 0.70, "landing_door_max_m": 3.00,
    "door_twin_rooms_min": 4, "door_twin_iou_min": 0.90, "door_twin_area_tol": 0.08, "door_twin_wall_reach_m": 0.30,
    "door_twin_margin_m": 0.05, "door_twin_votes_min": 2, "door_twin_side_probe_m": 0.15, "door_twin_stair_share": 0.5, "door_twin_through_stair_m": 0.3, "door_twin_through_stair_levels": 2,
    "door_twin_private_types": ["bedroom", "bathroom", "kitchen"], "door_twin_entrance_per_flat": 1, "door_twin_partition_tol_m": 0.03, "door_twin_partition_default_m": 0.15, "door_twin_partition_range_m": [0.05, 0.4],
    "door_twin_open_air_types": ["balcony", "terrace", "loggia", "garden", "roof"],
    "door_twin_entrance_room_types": ["hall", "corridor", "entry", "vestibule", "lobby", "foyer"],
    "fallback_opening_width_m": 0.90, "fallback_wall_thickness_m": 0.20,
    # round S10 (14 Dec 2026): a labelled floor area is a room; a run of glazing bays on the street front is a shopfront
    "label_room_face_tol": 0.30, "label_room_text_tol": 0.05, "label_room_text_tol_m2": 1.0, "label_room_min_m2": 3.0, "label_room_max_m2": 800.0,
    "label_room_overlap_max": 0.2, "label_room_shop_m2": [6.0, 600.0], "label_room_no_area_m2": [6.0, 300.0],
    "shopfront_bays_min": 3, "shopfront_run_min_m": 6.0, "shopfront_wall_max_m": 0.12, "shopfront_join_m": 0.35, "shopfront_probe_m": 0.5,
    "shopfront_margin_m": 0.05, "shopfront_sill_m": 0.0, "shopfront_height_max_m": 2.8, "shopfront_head_m": 0.3, "shopfront_bay_min_m": 0.6,
}

FILE = "wenart.blender.complete"          # the ``file`` of a completion's evidence entry (no drawing: the rule)
CONFIDENCE = 0.6                          # a completion is a hypothesis the checks did not contradict, not a reading


def params() -> dict:
    """The thresholds (``BUILTIN`` over ``defaults.yaml``'s ``complete:`` block where PyYAML and the file are there)."""
    out = copy.deepcopy(BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        out.update(copy.deepcopy(data.get("complete") or {}))
    except (ImportError, OSError):
        pass
    return out


def evidence(rule: str, reason: str, **extra) -> dict:
    """An evidence entry of a completion (``method: inferred``; the rule and the reason as text)."""
    out = {"file": FILE, "method": "inferred", "confidence": CONFIDENCE, "rule": rule, "note": reason}
    out.update(extra)
    return out


def record(building: dict, rule: str, kind: str, level_id: Optional[str], items: list, reason: str,
           measured: Optional[dict] = None, by: str = "complete") -> dict:
    """Add a completion record to ``building["completions"]`` and return it. ``items`` are the ids of what it made or
    changed; ``reason`` says why in one line (the build's warning and the report use it as it is)."""
    rows = building.setdefault("completions", [])
    short = rule[3:] if rule.startswith("f1_") else rule
    rec = {"id": f"cp_{short}_{len(rows) + 1:03d}", "rule": rule, "kind": kind, "level_id": level_id,
           "items": [str(i) for i in items], "label": "inferred", "inferred": True, "by": by, "reason": reason,
           "measured": dict(measured or {}), "evidence": [evidence(rule, reason)]}
    rows.append(rec)
    return rec


def log_lines(records: list) -> list:
    """The build's warning lines of the completions (``completion F1 <rule>: <reason>``)."""
    return [f"completion {r['rule']}: {r['reason']}" for r in records]


def run(vb: dict, out: dict, stage: str) -> list:
    """Run the completions of ``stage`` on the build's building ``vb`` (in place: ``vb`` is the build's own copy) and
    put their lines into ``out["warnings"]`` and ``out["assumed"]``; returns the new records. Stages (the order the build
    needs): ``slabs`` (before the slab plan: the hull first, then the slabs), ``landing_slabs`` (after the architect's answers: the landings E1's option ``door_landing`` made are logged and floored), ``roof`` (before the roof model). A crash of a rule is a warning, never a stop of the build."""
    from wenart.ingest import rule_guards as RG

    made: list = []

    def step(rule: str, fn) -> None:
        try:
            made.extend(fn(vb, params()))
        except Exception as exc:  # noqa: BLE001 - shapely's errors too: a rule that cannot run is named, the build goes on
            out["warnings"].append(f"completion {rule} could not run: {type(exc).__name__}: {exc}")

    if stage == "slabs":
        from wenart.blender.complete import hulls as HU
        from wenart.blender.complete import slabs as S

        if RG.active("f1_hull_closed", vb):
            step("f1_hull_closed", HU.complete)

        if RG.active("r5_door_from_twin", vb):
            from wenart.blender.complete import doors as DO

            step("r5_door_from_twin", DO.complete)

        if RG.active("f1_slab_cover", vb):
            step("f1_slab_cover", S.complete)

        if RG.active("m3_storey_cover", vb):
            step("m3_storey_cover", S.storey_cover)
    if stage == "landing_slabs":
        # E1's option ``door_landing`` was carried out (``architect_actions.act_door_landing``): its records are logged
        # here and the new rooms get their floor (the slab completion is idempotent)
        from wenart.blender.complete import slabs as S

        seen = {c.get("id") for c in out.get("completions") or []}
        made.extend(c for c in vb.get("completions") or [] if c.get("rule") == "f1_door_landing" and c.get("id") not in seen)
        if RG.active("f1_slab_cover", vb):
            step("f1_slab_cover", S.complete)
    if stage == "roof":
        from wenart.blender.complete import roofs as RF

        if RG.active("f1_roof_cover", vb):
            step("f1_roof_cover", RF.complete)
    for line, rec in zip(log_lines(made), made):
        out["warnings"].append(line)
        out["assumed"].append({"object": (rec["items"] or [rec["id"]])[0], "field": rec["kind"], "value": rec["rule"],
                               "reason": rec["reason"], "kind": "completion", "parent": rec["id"]})
    out["completions"] = list(vb.get("completions") or [])
    return made


def agent_vetoes(building: dict, stair_id: Optional[str] = None, door_id: Optional[str] = None) -> list:
    """The reasoning reader's accepted vetoes of stair completions (round R2, item 4: ``building["agent_completions"]``, rows of action
    ``veto_completion`` written by ``wenart.ingest.agent_reading.keep_completions``) that name this stair or this door:
    ``[{"id", "kinds", "stairs", "doors", "reason", "model", "round"}]``."""
    out = []
    for row in building.get("agent_completions") or []:
        if not isinstance(row, dict) or row.get("action") != "veto_completion":
            continue
        if (stair_id is not None and stair_id in (row.get("stairs") or [])) or (door_id is not None and door_id in (row.get("doors") or [])):
            out.append(row)
    return out


def veto_line(row: dict, what: str) -> str:
    """The build log's line of a completion the reasoning reader's veto skipped."""
    return (f"completion skipped by the reasoning reader's veto {row.get('id')} ({row.get('model')}, round {row.get('round')}): {what}: "
            f"{row.get('reason') or 'no reason given'}")


def stair_ends(vb: dict, piece: dict, level: dict, items: list, why: str) -> Optional[dict]:
    """Item 2: complete the ends of an open stair (``stairs.complete_ends``; None when the switch is off). Called by
    ``stair_access.fix_arrivals`` for a stair no other reading of its flights leads into the floors."""
    from wenart.ingest import rule_guards as RG

    if not RG.active("f1_stair_arrival", vb):
        return None
    from wenart.blender.complete import stairs as ST

    try:
        return ST.complete_ends(vb, piece, level, items, why, params())
    except Exception as exc:  # noqa: BLE001 - a rule that cannot run is named, the stair stays open
        return {"ok": False, "reason": f"completion f1_stair_arrival could not run: {type(exc).__name__}: {exc}",
                "rec": None, "records": []}
