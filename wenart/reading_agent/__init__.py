"""The reasoning reader's harness (round R1, 9 Dec 2026; phase 2 of ``docs/roadmap_structure.md``).

What: a CPU harness through which a model that runs OUTSIDE the pipeline (an agent of a Claude Code session: it reads files
and images and writes one JSON file) reads a project's drawings on top of the rule reader's draft. The harness has five
commands (``python -m wenart.reading_agent <cmd>``):

| command | what it does |
|---|---|
| ``packet`` | the reader's packet: ``packet.md``, the images, ``draft.json``, ``questions.json``, ``tools.md`` (and ``feedback.md`` from round 2) |
| ``measure`` | the reader's instrument: a distance, an area, the texts, the layers, a zoomed crop or the line sets at a place |
| ``verify`` | every proposal of ``proposals.json`` measured by code against the drawing and the self-check: accepted from the documents, accepted inferred, or rejected with the measurement |
| ``apply`` | the accepted proposals become decisions of the reader (``decided_by: agent``); the reading is derived again by the pipeline with them pinned |
| ``gate`` | the phase 2 numbers per project (the loop's open findings, the self-check findings, the decisions changed) |

Why (CLAUDE.md, "Hypothesise, then verify"; user decision of 8 Dec 2026): the rule reader gets 85 to 95 percent of a
project right and refuses to guess the rest. A reader that looks at the sheets like an architect proposes the building
(region classes, storeys, stacking, which lines are walls, stairs, completions); code measures every proposal against the
drawing's own geometry and texts. What the drawing confirms is ``from_documents``; what it does not contradict is built
and labelled ``inferred`` (with the model, the round and the reason); what it contradicts is rejected with the measurement.
The rule reader stays the draft and the measuring instrument. A proposal never moves or deletes a drawn line that the
checks confirm.

The hard rule (user, 8 Dec 2026): a pod never needs Claude or any closed model; there is no API key in the project; the
frontier model runs only in a Claude Code session, before the pod, and the pod receives a finished reading. So no module of
this package imports or calls a model API, an HTTP client or a key: the reader is a person or a session that reads
``packet.md`` and writes ``proposals.json``. A model name appears only as data (the ``model`` field of the proposals file, free
text) and in the labels.

How: ``Source`` (``source.py``) loads one reading (a stored one of ``results/readings`` or a fresh output folder) with its
drawings; every id the reader may point at (region, level, wall, opening, stair, room, level mark, line set, text or entity
handle, a pixel box on a named packet image) resolves to a drawn thing in the drawing's own frame. The model never types
coordinates. The thresholds are the ``reading_agent:`` block of ``wenart/defaults.yaml`` (``params()``).
"""
from __future__ import annotations

import copy
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PACKET_VERSION = 1
SWITCH = "p2_agent_reading"               # the rule guard (wenart.ingest.rule_guards.RULES): the pipeline reads an accepted reading
RESULTS_DIR = REPO / "results" / "reading_agent"
ACCEPTED_NAME = "accepted.json"
READING_NAME = "reading.json.gz"

# A copy of the ``reading_agent:`` block of wenart/defaults.yaml (tests pin the two): the packet and the pin hook of the
# sheets stage run where PyYAML may be missing.
BUILTIN = {
    # packet: images
    "sheet_px": 2200, "crop_px": 1568, "banner_px": 34, "label_px": 22,
    "question_window_m": 6.0, "stair_pad_m": 1.5, "ring_m": 0.6, "max_question_images": 60, "region_crop_max": 80,
    # packet: which things are asked
    "margin_low": 0.45, "rule_confidence_low": 0.65, "loop_questions_max": 40, "decision_questions_max": 60,
    "loop_place_reach_m": 0.5, "loop_balcony_depth_m": 2.5, "loop_place_walls_min": 20, "region_split_texts_min": 2, "region_split_gap_m": 3.0,
    "draft_lines_max": 400, "draft_page_rows": 400, "unassigned_texts_max": 3000, "plan_title_height_ratio": 2.0, "draft_findings_max": 300,
    # measure
    "reach_m": 0.6, "line_reach_m": 0.35, "texts_max": 60, "things_max": 40, "zoom_pad_m": 0.5,
    # verify
    "plan_room_labels_min": 2, "plan_wall_pairs_min": 4, "plan_like_room_labels": 3, "plan_like_wall_pairs": 8,
    "plan_like_door_swings": 1, "repeat_size_tol": 0.03, "repeat_size_reject": 0.12, "repeat_text_min": 0.6,
    "repeat_text_reject": 0.15, "anchor_m": 0.5, "anchor_gain_min": 0.05, "wall_overlap_buffer_m": 0.12,
    "riser_min_m": 0.14, "riser_max_m": 0.22, "storey_min_m": 1.5, "storey_max_m": 6.0, "elevation_tol_m": 0.05,
    "line_bound_room_m": 0.15, "line_bound_share": 0.6, "line_pair_gap_min_m": 0.04, "line_pair_gap_max_m": 0.6,
    "line_pair_angle_deg": 3.0, "line_pair_overlap_share": 0.5, "line_cuts_room_share": 0.5, "stair_edge_reach_m": 0.6,
    "frame_edge_share": 0.04, "door_sill_max_m": 0.3, "door_width_min_m": 0.55, "door_width_max_m": 2.6,
    "window_width_min_m": 0.3, "section_marks_min": 1, "schedule_area_texts_min": 4,
    # apply (wenart.ingest.agent_reading)
    "apply_door_height_m": 2.1, "apply_window_height_m": 1.2, "apply_window_sill_m": 0.9, "apply_place_tol_m": 0.35, "apply_pin_box_tol": 0.01,
    "apply_reach_min_m": 1.0, "apply_carry_to_copies": True, "line_wall_pad_m": 0.05, "line_wall_confirm_pad_m": 0.03, "line_wall_thickness_min_m": 0.1,
    "build_wall_thickness_m": 0.2, "build_wall_height_m": 2.8, "build_opening_width_min_m": 0.6, "build_opening_margin_m": 0.2,
    "candidate_rotation_tol_deg": 0.5, "region_mpu_default": 0.01,
    "agent_storey_confidence": 0.55,
    # round S14: the size tags' bindings the reader decides
    "size_tag_questions_max": 40, "elevation_questions_max": 40,
    # completion (review of 9 Dec 2026)
    "slab_stair_overlap_m2": 0.25, "slab_well_room_share": 0.3,
    # round R2, item 1: stacking anchors act on the registration
    "anchor_overlap_drop": 0.02, "anchor_walls_min": 4, "anchor_shift_max_m": 25.0, "anchor_pair_min_m": 2.0,
    "anchor_rotation_max_deg": 5.0, "anchor_pair_length_tol": 0.03, "anchor_confirm_m": 0.05, "anchor_candidate_m": 0.5,
    # round R2, item 2: the riser check reads the drawn treads
    "tread_text_pad_m": 0.5, "tread_note_reach_m": 4.0, "tread_note_h_cm": [10.0, 25.0], "tread_note_n": [6, 30],
    "tread_numbers_min": 5, "tread_numbers_max": 40, "tread_numbers_share": 0.75, "riser_count_below": 1, "riser_count_above": 2, "tread_upper_share": 0.5, "tread_number_match_m": 0.5, "note_sets_elevation": True, "elevation_inferred_sources": ["assumed", "assumed_default", "default"], "top_of_top_storey_arrival": True,
    "rise_note_tol_m": 0.25,
    # round R2, item 3: a stair that tops a lower stair
    "line_wall_thickness_m": [0.08, 0.6], "line_partition_max_m": 0.15, "line_partition_default_m": 0.1, "line_wall_overlap_share": 0.8, "line_notation_room_need_m": 0.15,
    "line_notation_room_share": 0.3, "room_small_m2": [1.5, 9.0], "room_medium_m2": [6.0, 35.0], "room_large_m2": [25.0, 300.0],
    "room_overlap_max": 0.2, "opening_box_reach_m": 0.6, "opening_wall_reach_m": 0.5, "opening_width_door_m": 0.9,
    "opening_width_window_m": 1.2, "finding_evidence_reach_m": 3.0, "finding_evidence_min": 1, "finding_mark_tol_m": 0.05, "finding_landing_room_types": ["hall", "stair", "corridor"], "finding_critical_evidence_min": 2, "finding_piece_reach_m": 0.3, "finding_edge_reach_m": 0.3, "finding_core_reach_m": 1.0, "finding_flat_door_min_m": 0.9, "finding_flat_doors_min": 2, "finding_door_class_min_n": 3, "top_cover_roof_share": 0.9, "top_cover_core_levels": 2, "top_cover_core_share": 0.5, "finding_door_class_bin_m": 0.05, "top_cover_excluded_room_types": ["hall", "corridor", "stair", "shaft", "lift", "balcony", "terrace", "loggia", "outdoor", "roof", "garden"], "finding_entrance_over_class_m": 0.05, "finding_flat_area_min_m2": 25.0, "finding_table_rows_min": 4, "finding_table_align_m": 0.4, "finding_table_reach_m": 12.0, "finding_finish_rows_min": 1, "finding_table_title_ratio": 1.3, "finding_table_title_reach_m": 3.0, "room_area_text_tol": 0.3, "line_box_wall_min_m": 0.8, "line_box_meet_reach_m": 0.5, "finding_neighbour_reach_m": 0.7, "finding_label_box_tol_m": 0.1, "finding_text_width_per_height": 0.6, "finding_mtext_line_pitch": 1.667, "ident_place_tol_m": 0.5, "ident_extent_tol": 0.05, "ident_extent_floor": 0.05, "standing_extent_tol": 0.25, "reading_lessons_limit": 60, "reading_lesson_chars": 400, "ident_message_words_min": 0.6, "opening_merge_gap_m": 0.15, "opening_merge_width_m": [1.2, 3.0], "top_of_overlap_share": 0.5, "top_of_arrival_tol_m": 1.0, "top_of_room_share": 0.5, "top_of_stair_above_share": 0.2, "glazed_tag_reach_m": 1.0, "glazed_tag_along_m": 0.3, "tag_fills_line_tol_m": 0.1, "glazed_on_line_m": 0.3, "glazed_dup_m": 0.3, "tag_span_slack_m": 0.5, "glazed_door_max_width_m": 1.8, "glazed_open_air_m": 0.8, "glazed_tag_nearer_m": 0.05, "apply_check_pin_m": 0.05, "room_shop_m2": [6.0, 600.0],
    "room_open_end_reach_m": 6.0,
    "room_open_end_count": 6,
    "room_open_end_gap_min_m": 0.03,
    "room_face_snap_m": 0.003,
    "room_face_snap_units": 2.0,
    "room_face_snap_max_m": 0.01,
    "room_face_jog_m": 0.10,
    "room_face_gap_m": 0.35,
    "room_face_duplicates_max": 8,
    "wall_extend_probe_m": 0.01,
    "wall_extend_min_m": 0.05,
    "frame_wall_reach_m": 0.5,
    "frame_tag_reach_m": 0.3,
    "strip_reach_m": 4.0,
    "strip_depth_max_m": 3.5,
    "strip_area_m2": {"balcony": [1.5, 12.0], "porch": [1.5, 15.0]},
    "outdoor_outline_tol": 0.10,    # round S15 (R5): a candidate outline within this share of the printed area is the outline, from the documents (= levels outdoor_area_tol)
    "outdoor_outline_off_max": 0.35,   # ... within this share it is the outline and a finding (inferred); beyond it refused (= levels outline_candidate_band)
    "region_block_tol": 0.02,       # round S15 (R4): a plan's outline area within this share of an entry of the block's table confirms its block (= block_reading outline_match)
    "strip_touch_tol_m": 0.01,
    "frame_touch_tol_m": 0.001,
    "stacking_flip_tol_m": 0.15,
    "stacking_flip_axis_tol_deg": 1.0,
    "anchor_flip_residual_m": 0.10,
    "stacking_flip_pivot_tol_m": 0.05,
    "anchor_supersede_m": 0.30,
    "fresh_critical_slack": 0,
    "fresh_run_timeout_s": 7200,
    "finding_inside_tol_m": 0.05,
    "tag_join_gap_m": 0.30,
    "tag_part_max": 4,
    "tag_part_height_tol": 0.25,
    "tag_part_angle_deg": 5.0,
    "tag_part_width_per_height": 0.6,
    "tag_part_size_cm": [30, 600, 400],
    "ident_scaleless_tol_units": 0.5,
    # round R8, cause 2: the reach follows the size of the thing, and the title area of a plan counts as on it
    "finding_no_window_types": ["storage", "store", "wc", "corridor", "hall", "utility", "wardrobe", "closet", "technical"],
    "finding_face_gap_m": 0.5,
    "finding_open_air_types": ["balcony", "terrace", "loggia", "light_well", "courtyard", "void", "outdoor", "garden", "roof"],
    "finding_exterior_face_min_m": 0.6,
    "finding_reach_size_share": 0.5,
    "finding_reach_cap_m": 4.0,
    "loop_title_reach_m": 2.5,
    # round S13: the drawn elevation's features (verify ``elevation_feature``, measure ``elevation``, packet)
    "elevation_line_tol_m": 0.15, "elevation_line_min_m": 1.0, "elevation_mark_reach_m": 0.25, "elevation_ground_tol_m": 0.15,
    "elevation_roof_tol_m": 0.30, "elevation_zoom_m": 4.0, "elevation_views_max": 12, "elevation_image_px": 1800,
    "elevation_pin_floors_min": 2,
    # round S13, review pass 1 R1: a ground line is measured against the building
    "elevation_ground_plinth_tol_m": 1.5, "elevation_ground_range_pad_m": 1.0, "elevation_ground_profile_band_m": 4.0, "elevation_ground_confidence": 0.7,
    "elevation_line_pad_m": 1.5, "elevation_view_pad_m": 0.1, "elevation_picture_pad_m": 1.5, "elevation_strip_width_m": 6.0, "elevation_region_entities_min": 20,
}


def params() -> dict:
    """The thresholds (``BUILTIN`` over ``defaults.yaml``'s ``reading_agent:`` block where PyYAML and the file are there)."""
    out = copy.deepcopy(BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        out.update(copy.deepcopy(data.get("reading_agent") or {}))
    except (ImportError, OSError):
        pass
    return out
