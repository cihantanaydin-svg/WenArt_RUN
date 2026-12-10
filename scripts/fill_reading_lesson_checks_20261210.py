#!/usr/bin/env python3
"""Review pass 5, item 7: name the measure of the reading lessons that have one (run once; idempotent).

A reading lesson is measured (its ``checks`` name a reading check ``RC<n>``, a gate ``gate:<name>`` or a test ``test:<file>::<test>``) or it is shown to the
reader in the packet (``architect_lessons.reading_lessons``). Only a measure that exists and says the same thing is named here; every other reading lesson
stays shown-only. A name that does not resolve stops the script and writes nothing.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wenart.blender import architect_lessons as LS  # noqa: E402

GATES = {
    "UL377": ["gate:score"],
    "UL706": ["gate:preflight"],
    "UL710": ["gate:preflight", "gate:replay", "gate:fuzz"],
    "UL712": ["gate:preflight"],
    "UL714": ["gate:replay"],
    "UL715": ["gate:fuzz"],
    "UL735": ["gate:reading_agent"],
}
TESTS = {
    "UL731": ["test_the_packet_has_every_file_of_the_brief"],
    "UL734": ["test_the_agent_rung_builds_a_storey_no_plan_draws_from_the_top_drawn_plan_and_labels_it_inferred"],
    "UL743": ["test_item5_evidence_that_fits_the_kind_refutes_and_a_near_id_that_does_not_fit_does_not"],
    "UL745": ["test_item5_a_mtext_has_a_box_and_is_indexed_with_its_text"],
    "UL746": ["test_item6_the_answer_form_names_a_box_for_a_line_role_and_a_line_for_a_hull_wall"],
    "UL748": ["test_b2_a_reworded_question_maps_only_when_its_place_is_the_same_after_the_registrations"],
    "UL749": ["test_cause1_a_wall_the_reader_built_is_no_vote_that_its_layer_draws_walls"],
    "UL750": ["test_cause2_a_room_behind_a_wall_of_the_same_file_is_accepted_alone_it_is_rejected"],
    "UL751": ["test_cause3_a_label_inside_walls_that_stop_a_few_cm_short_is_held_by_a_closed_face"],
    "UL752": ["test_cause4_a_glazed_wall_without_a_tag_beside_it_is_refused_a_far_tag_is_no_evidence"],
    "UL753": ["test_cause5_a_point_far_off_every_levels_hull_is_off_plan_even_on_a_barely_read_level"],
    "UL754": ["test_item5_a_kind_without_a_rule_is_recorded_and_refutes_nothing"],
    "UL755": ["test_cause7_a_level_the_findings_point_at_lists_every_line_set_in_pages_and_the_others_count_only"],
    "UL756": ["test_cause1_rc5_measures_a_reader_wall_against_the_lines_it_cites_and_no_other_wall_gets_them"],
    "UL757": ["test_cause6_rc9_has_one_rule_per_claim_measured_on_the_marks_z_in_the_model_frame"],
    "UL758": ["test_cause6_the_new_thresholds_are_named_in_the_defaults_and_in_the_builtin_set"],
    "UL759": ["test_cause6_a_finish_list_with_no_numbers_is_a_table_when_a_title_stands_above_it"],
    "UL760": ["test_cause6_a_low_confidence_level_is_not_refuted_by_the_room_of_one_label_it_lists"],
    "UL761": ["test_cause6_a_core_label_in_no_room_is_refuted_by_a_core_room_next_to_it_and_not_by_any_room"],
    "UL762": ["test_cause5_a_point_on_the_asked_levels_own_fragment_is_no_waiver"],
    "UL763": ["test_s9_the_packet_text_and_manifest_name_the_paged_line_sets"],
    "UL764": ["test_cause8_a_round_that_says_nothing_of_a_published_decision_still_carries_it"],
    "UL765": ["test_c81_a_thing_whose_id_changed_is_found_again_by_its_place"],
    "UL766": ["test_c82_a_refuted_finding_is_judged_again_by_its_fit_rule_the_stored_status_is_no_evidence"],
    "UL767": ["test_smaller1_the_gate_compares_the_published_state_by_identity_critical_and_major"],
    "UL768": ["test_smaller3_an_inherited_anchor_is_measured_on_the_reading_without_the_pins_and_dropped_when_its_overlap_no_longer_rises"],
    "UL769": ["test_smaller4_a_storey_height_whose_floors_stand_on_their_own_marks_is_recorded_only"],
    "UL770": ["test_cause6_an_entrance_missing_finding_needs_a_door_of_the_outer_wall_near_the_drawn_entrance"],
    "UL771": ["test_c81_the_building_frame_is_never_compared_and_a_file_lends_the_place_of_an_id_to_its_other_decisions"],
    "UL772": ["test_p31_a_legacy_stair_route_and_door_landing_on_ids_that_name_other_things_now_are_dropped"],
    "UL773": ["test_p3_smaller1_findings_that_no_element_id_tells_apart_are_counted_so_a_new_one_is_not_hidden"],
    "UL774": ["test_p32_an_anchor_that_could_not_be_measured_on_the_unpinned_reading_is_recorded_only"],
    "UL775": ["test_p34_the_ids_of_an_inherited_anchor_must_be_the_same_things_in_the_unpinned_reading"],
    "UL776": ["test_p41_a_swap_of_two_findings_that_only_their_wall_tells_apart_is_a_new_finding"],
    "UL777": ["test_p41_every_check_that_knows_its_element_carries_it_through_the_rows"],
    "UL778": ["test_p42_an_op_is_strict_unless_it_is_named_as_measuring_its_own_thing"],
    "UL780": ["test_p41_a_proposal_for_a_packet_made_before_the_locator_landed_still_names_its_finding"],
    "UL781": ["test_p5_1_an_old_fingerprint_that_fits_two_rows_is_ambiguous_and_never_the_first"],
    "UL782": ["test_p5_2_the_empty_list_leniency_is_for_a_packet_of_an_earlier_formula_only"],
    "UL783": ["test_p5_3_a_finding_with_twelve_or_more_ids_keeps_its_locator_in_every_print"],
    "UL784": ["test_p5_4_region_class_and_storey_are_strict_a_region_with_no_box_is_dropped"],
}


def find_test(name: str) -> str:
    hits = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT / "tests").glob("test_*.py")) if f"def {name}(" in f.read_text(encoding="utf-8")]
    if len(hits) != 1:
        raise SystemExit(f"{name}: found in {hits}")
    return f"test:{hits[0]}::{name}"


def main() -> int:
    path = LS.LESSONS_FILE
    data = json.loads(path.read_text(encoding="utf-8"))
    want = {k: list(v) for k, v in GATES.items()}
    for k, names in TESTS.items():
        want.setdefault(k, []).extend(find_test(n) for n in names)
    n = 0
    for x in data["lessons"]:
        if x["id"] not in want:
            continue
        if x.get("area") != LS.READING_AREA:
            raise SystemExit(f"{x['id']} is not a reading lesson")
        new = [c for c in want[x["id"]] if c not in (x.get("checks") or [])]
        if new:
            x["checks"] = list(x.get("checks") or []) + new
            n += 1
        bad = LS.reading_measure_problems(x)
        if bad:
            raise SystemExit(f"{x['id']}: {bad}")
    missing = sorted(set(want) - {x["id"] for x in data["lessons"]})
    if missing:
        raise SystemExit(f"no such lessons: {missing}")
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{n} lessons got their measures; {len(want)} named")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
