# The cause queue

Findings: 1472 from `results/loop/2026-12-06/findings.json` (2026-12-06). Every finding is a place where a vision answer contradicts the reading; the model found it, code decides, the trust column is the measured precision of its check and kind (info = not trusted yet). Only `open` findings are causes a structure round can close; `by_design` (a rule of the reader), `refuted_by_code` (the facts or the drawing's own texts say the model is wrong), `unverified` (an id or a point the code cannot find) and `stale` (an older reading's finding) are recorded beside them.

By status: open 918, by_design 106, refuted_by_code 409, unverified 39, stale 0.

| cause | open | by design | refuted | unverified | stale | all | projects (open) | trusted | what it is |
|---|---|---|---|---|---|---|---|---|---|
| slab | 275 | 106 | 40 | 0 | 0 | 421 | 19 | 24 | a balcony, terrace or floor slab missing, open to the sky or standing on nothing, or a door above the ground with nothing to step onto |
| stair | 207 | 0 | 0 | 0 | 0 | 207 | 27 | 0 | a stair or lift core missed, false or misread, or a storey no stair reaches |
| opening_type | 84 | 0 | 0 | 0 | 0 | 84 | 14 | 78 | an opening read as another type than drawn (a door as a window, a window as a door, a plain gap as a door) |
| room_merged | 72 | 0 | 0 | 0 | 0 | 72 | 12 | 0 | rooms merged, split or invented: the room count or shape differs from the drawing (an open-air space closed into a room, two rooms read as one, a room where the drawing has none) |
| no_sense | 62 | 0 | 0 | 0 | 0 | 62 | 10 | 0 | the model makes no sense to a visitor (a door into the air, a basin at knee height, stairs running into each other, a railing across a door) |
| room_missing | 47 | 0 | 58 | 7 | 0 | 112 | 8 | 42 | a drawn room (a labelled place) with no room in the reading |
| wall_missing | 43 | 0 | 0 | 0 | 0 | 43 | 6 | 14 | a wall the drawing has that the reading did not build (a pair of lines dropped as notation, a wall left at an angle or straight, walls of an unread storey) |
| opening_missing | 39 | 0 | 45 | 0 | 0 | 84 | 12 | 22 | a drawn door or window the reading lacks (a gap closed by the wall's lines, a cut-line opening or sliding leaf not read) |
| opening_extra | 35 | 0 | 0 | 0 | 0 | 35 | 12 | 0 | a door, window or opening in the reading where the drawing draws a plain wall |
| wall_extra | 21 | 0 | 0 | 0 | 0 | 21 | 8 | 0 | a wall the reading built where the drawing has none (a line inside a wall, a frame, a double leaf, a stair edge, a wall over a passage) |
| part_decision | 19 | 0 | 0 | 27 | 0 | 46 | 1 | 0 | a finding that lies inside a wall part the reading itself decided is not this floor (a repeat far away, another drawing, a frame or a table: rule R1, an open question to the architect); the part is not built at all, so what the model counts there is not a fault of the reading but the part's own question |
| level_missing | 13 | 0 | 266 | 5 | 0 | 284 | 6 | 0 | a level the drawing has that the reading left out or did not read (a plan outside the walls, fewer storeys than the texts say) |
| misread | 1 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | the reading typed, sized or placed something wrong (armchairs read as tables with chairs, a vanity read as a kitchen counter) |

## Per project

| project | slab | stair | opening_type | room_merged | no_sense | room_missing | wall_missing | opening_missing | opening_extra | wall_extra | part_decision | level_missing | misread | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| real02 | 7 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 15 |
| real03 | 114 | 14 | 0 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 40 | 0 | 178 |
| real04 | 7 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 14 |
| real06 | 3 | 6 | 3 | 1 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 12 | 0 | 27 |
| real07 | 2 | 1 | 0 | 1 | 0 | 2 | 0 | 2 | 3 | 3 | 0 | 4 | 0 | 18 |
| real09 | 9 | 6 | 1 | 6 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 19 | 0 | 42 |
| real10 | 11 | 19 | 0 | 11 | 10 | 6 | 0 | 0 | 10 | 0 | 0 | 5 | 0 | 72 |
| real11 | 54 | 29 | 11 | 21 | 4 | 37 | 22 | 2 | 2 | 6 | 0 | 33 | 0 | 221 |
| real13 | 31 | 23 | 9 | 9 | 9 | 19 | 6 | 2 | 1 | 1 | 0 | 50 | 0 | 160 |
| real14 | 134 | 37 | 24 | 7 | 18 | 15 | 3 | 3 | 7 | 4 | 0 | 15 | 1 | 268 |
| real15 | 3 | 0 | 6 | 1 | 0 | 1 | 0 | 4 | 1 | 3 | 0 | 12 | 0 | 31 |
| real16 | 5 | 13 | 0 | 3 | 3 | 0 | 4 | 9 | 0 | 0 | 46 | 6 | 0 | 89 |
| real17 | 5 | 12 | 1 | 1 | 4 | 10 | 0 | 8 | 0 | 2 | 0 | 36 | 0 | 79 |
| real18 | 6 | 7 | 19 | 2 | 1 | 4 | 0 | 13 | 2 | 0 | 0 | 28 | 0 | 82 |
| real19 | 20 | 6 | 0 | 0 | 4 | 10 | 0 | 9 | 0 | 0 | 0 | 22 | 0 | 71 |
| real20 | 2 | 9 | 0 | 0 | 5 | 3 | 2 | 4 | 0 | 0 | 0 | 1 | 0 | 26 |
| real21 | 5 | 3 | 0 | 0 | 4 | 0 | 0 | 26 | 0 | 0 | 0 | 0 | 0 | 38 |
| synthetic-01 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-03 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| synthetic-05 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| synthetic-12-mirrored-halves | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| synthetic-13-typical-floor | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 2 |
| synthetic-16-open-recess | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-17-garage-lift | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-20-glazed-corner | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-21-parapet | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-22-curved-stair | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-24-sliding-windows | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-29-upper-floor-door | 1 | 2 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| synthetic-30-fire-stair | 0 | 2 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| synthetic-32-sliding-window-tag | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-34-open-passage | 0 | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 4 |
| synthetic-35-grille-slot | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-37-narrow-door | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-39-partial-windows | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-41-balcony-doors | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| synthetic-42-balcony-mixed | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |

## slab (421 on 19 project(s))

a balcony, terrace or floor slab missing, open to the sky or standing on nothing, or a door above the ground with nothing to step onto

| check:kind | findings |
|---|---|
| compare:balcony_missing | 33 |
| compare:door_into_air | 21 |
| inventory:balcony_missing | 188 |
| judge:door_into_air | 3 |
| judge:slab_beyond_walls | 15 |
| judge:twin_notch | 6 |
| plausibility:balcony_no_door | 132 |
| plausibility:door_into_air | 23 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 192 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 78 |
| site_area:open balcony outside the outer walls (no walls drawn around  -> no outdoor space (reader) | 40 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 27 |
| wall_or_notation:notation_layer -> notation (rule) | 19 |
| gap_kind:door_swing_arc -> door (rule) | 18 |
| site_area:open balcony outside the outer walls (no walls drawn around  -> outdoor space built elsewhere (reader) | 15 |
| wall_or_notation:wide_band -> notation (rule) | 8 |

Crops (drawing left, model right):

- `crops/real13/loop_real13_L1_compare_q19_fb4d80.jpg`: real13 L1 at [5.547, 5.921], compare:door_into_air
- `crops/real14/loop_real14_L1b_compare_q19_c31aa1.jpg`: real14 L1b at [0.442, 18.575], compare:door_into_air
- `crops/real11/loop_real11_L1_inventory_room_missing_1_5898c4.jpg`: real11 L1 at [10.571, 17.422], inventory:balcony_missing

## stair (207 on 27 project(s))

a stair or lift core missed, false or misread, or a storey no stair reaches

| check:kind | findings |
|---|---|
| inventory:lift_missing | 29 |
| inventory:stair_missing | 112 |
| judge:stair_width | 2 |
| judge:storey_stair_risers | 4 |
| plausibility:stair_no_landing_door | 20 |
| plausibility:storey_no_stair_access | 40 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 104 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 27 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 19 |
| wall_or_notation:notation_layer -> notation (rule) | 19 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 18 |
| wall_or_notation:layer_not_chosen_undecided -> notation (rule) | 5 |
| wall_or_notation:wide_band -> notation (rule) | 4 |
| gap_kind:door_swing_arc -> door (rule) | 2 |

Crops (drawing left, model right):

- `crops/real02/loop_real02_RC14_storey_stair_risers_L-1_L-1_L0_f_L-1_019_f_L-1_020_judge_7bd2fb.jpg`: real02 L-1 at [6.06, 8.64], judge:storey_stair_risers
- `crops/real03/loop_real03_L0_inventory_stair_missing_40_3d3411.jpg`: real03 L0 at [-5.723, 10.046], inventory:stair_missing
- `crops/real04/loop_real04_RC14_storey_stair_risers_L-1_L-1_L0_f_L-1_019_f_L-1_020_judge_012e84.jpg`: real04 L-1 at [6.06, 8.64], judge:storey_stair_risers

## opening_type (84 on 14 project(s))

an opening read as another type than drawn (a door as a window, a window as a door, a plain gap as a door)

| check:kind | findings |
|---|---|
| compare:opening_type_differs | 70 |
| judge:core_door | 6 |
| plausibility:door_into_air | 8 |

| the reading's decision at the place | findings |
|---|---|
| gap_kind:unclassified -> opening (rule) | 17 |
| gap_kind:end_gap_open -> opening (rule) | 10 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 8 |
| gap_kind:doorless -> opening (rule) | 7 |
| wall_or_notation:wide_band -> notation (rule) | 5 |
| gap_kind:end_gap_open -> open (rule) | 3 |
| gap_kind:door_swing_arc -> door (rule) | 3 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 3 |

Crops (drawing left, model right):

- `crops/real06/loop_real06_L0_compare_q18_0ae64b.jpg`: real06 L0 at [5.625, 9.275], compare:opening_type_differs
- `crops/real11/loop_real11_L-1_compare_q19_ecd502.jpg`: real11 L-1 at [4.13, 1.33], compare:opening_type_differs
- `crops/real13/loop_real13_L0_compare_q21_4c5cb4.jpg`: real13 L0 at [16.48, 2.103], compare:opening_type_differs

## room_merged (72 on 12 project(s))

rooms merged, split or invented: the room count or shape differs from the drawing (an open-air space closed into a room, two rooms read as one, a room where the drawing has none)

| check:kind | findings |
|---|---|
| compare:room_not_in_drawing | 9 |
| judge:light_well_room | 2 |
| judge:light_well_size | 8 |
| judge:mirror_twins | 34 |
| judge:room_min_size | 11 |
| judge:room_type_area | 8 |

| the reading's decision at the place | findings |
|---|---|
| wall_or_notation:layer_not_chosen -> notation (rule) | 21 |
| wall_or_notation:notation_layer -> notation (rule) | 14 |
| gap_kind:open_wide -> open (rule) | 10 |
| no record at the place | 8 |
| wall_or_notation:wide_band -> notation (rule) | 7 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 3 |
| wall_or_notation:layer_not_chosen_undecided -> notation (rule) | 2 |
| gap_kind:doorless -> dropped (rule) | 1 |

Crops (drawing left, model right):

- `crops/real03/loop_real03_RC14_mirror_twins_L0_r_L0_banyo_3_judge_67f021.jpg`: real03 L0 at [12.35, 4.3], judge:mirror_twins
- `crops/real07/loop_real07_RC18_light_well_size_L1_r_L1_hava_bacasi_judge_522215.jpg`: real07 L1 at [13.29, 6.04], judge:light_well_size
- `crops/real09/loop_real09_RC14_mirror_twins_L0_r_L0_mutfak_r_L0_oda_judge_7f108c.jpg`: real09 L0 at [6.28, 2.83], judge:mirror_twins

## no_sense (62 on 10 project(s))

the model makes no sense to a visitor (a door into the air, a basin at knee height, stairs running into each other, a railing across a door)

| check:kind | findings |
|---|---|
| judge:circulation | 10 |
| plausibility:bedroom_through_bathroom | 10 |
| plausibility:lift_door_into_flat | 42 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 19 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 10 |
| gap_kind:door_swing_arc -> door (rule) | 5 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 5 |
| gap_kind:doorless -> dropped (rule) | 5 |
| gap_kind:unclassified -> dropped (rule) | 4 |
| gap_kind:unclassified -> door (rule) | 3 |
| wall_or_notation:wide_band -> notation (rule) | 3 |

Crops (drawing left, model right):

- `crops/real11/loop_real11_L0_text_plausibility_P5_d_r_L0_dus_2_lift_lift_01d177.jpg`: real11 L0 at [11.979, 9.955], plausibility:lift_door_into_flat
- `crops/real13/loop_real13_RC14_circulation_L-2_r_L-2_wc_judge_8f6cdf.jpg`: real13 L-2 at [17.71, 9.17], judge:circulation
- `crops/real14/loop_real14_RC14_circulation_L1_r_L1_c_yat_od_2_judge_aff7a5.jpg`: real14 L1 at [4.95, 16.5], judge:circulation

## room_missing (112 on 13 project(s))

a drawn room (a labelled place) with no room in the reading

| check:kind | findings |
|---|---|
| compare:room_missing | 11 |
| inventory:mirror_twin_missing | 5 |
| inventory:room_missing | 96 |

| the reading's decision at the place | findings |
|---|---|
| wall_or_notation:layer_not_chosen -> notation (rule) | 31 |
| no record at the place | 28 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 28 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 8 |
| wall_or_notation:notation_layer -> notation (rule) | 7 |
| wall_or_notation:wall_chosen_layer -> notation (rule) | 3 |
| wall_or_notation:wide_band -> wall (rule) | 3 |
| wall_or_notation:secondary_cap -> wall (rule) | 1 |

Crops (drawing left, model right):

- `crops/real14/loop_real14_L7_inventory_room_missing_13_ef688b.jpg`: real14 L7 at [7.166, 3.585], inventory:room_missing
- `crops/real18/loop_real18_L-2_inventory_room_missing_0_c7392f.jpg`: real18 L-2 at [11.563, -0.843], inventory:room_missing
- `crops/real13/loop_real13_L-1_inventory_room_missing_0_54cca9.jpg`: real13 L-1 at [10.624, 4.998], inventory:room_missing

## wall_missing (43 on 6 project(s))

a wall the drawing has that the reading did not build (a pair of lines dropped as notation, a wall left at an angle or straight, walls of an unread storey)

| check:kind | findings |
|---|---|
| compare:angled_wall_straight | 14 |
| inventory:angled_wall_straight | 29 |

| the reading's decision at the place | findings |
|---|---|
| wall_or_notation:notation_layer -> notation (rule) | 14 |
| no record at the place | 12 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 6 |
| wall_join:x5_step_kept -> wall (rule) | 3 |
| thin_wall:w7_free_end -> notation (rule) | 3 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 2 |
| wall_or_notation:layer_not_chosen_undecided -> notation (rule) | 2 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 1 |

Crops (drawing left, model right):

- `crops/real11/loop_real11_L0_compare_q17_593285.jpg`: real11 L0 at [9.906, 12.83], compare:angled_wall_straight
- `crops/real14/loop_real14_L0b_compare_q17_c0d76f.jpg`: real14 L0b at [16.719, 6.853], compare:angled_wall_straight
- `crops/real16/loop_real16_L0_compare_q17_f49ce2.jpg`: real16 L0 at [99.347, 34.455], compare:angled_wall_straight

## opening_missing (84 on 13 project(s))

a drawn door or window the reading lacks (a gap closed by the wall's lines, a cut-line opening or sliding leaf not read)

| check:kind | findings |
|---|---|
| inventory:entrance_missing | 9 |
| judge:light_air | 1 |
| plausibility:flat_no_entrance | 7 |
| plausibility:habitable_no_window | 34 |
| plausibility:kitchen_no_window | 33 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 54 |
| wall_or_notation:wide_band -> notation (rule) | 10 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 7 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 4 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 3 |
| wall_or_notation:tread_run -> notation (rule) | 3 |
| wall_or_notation:layer_not_chosen_undecided -> notation (rule) | 1 |
| wall_or_notation:notation_layer -> notation (rule) | 1 |

Crops (drawing left, model right):

- `crops/real17/loop_real17_L4_text_plausibility_P1_r_L4_oda_4_6fb70e.jpg`: real17 L4 at [16.939, 17.603], plausibility:habitable_no_window
- `crops/real18/loop_real18_L-1_text_plausibility_P1_r_L-1_mutfak_6ee017.jpg`: real18 L-1 at [6.251, 1.325], plausibility:habitable_no_window
- `crops/real19/loop_real19_L2_text_plausibility_P1_r_L2_oda_4_1c0613.jpg`: real19 L2 at [2.964, 8.516], plausibility:habitable_no_window

## opening_extra (35 on 12 project(s))

a door, window or opening in the reading where the drawing draws a plain wall

| check:kind | findings |
|---|---|
| compare:opening_not_in_drawing | 20 |
| judge:opening_off_wall | 8 |
| judge:openings_overlap | 7 |

| the reading's decision at the place | findings |
|---|---|
| gap_kind:unclassified -> opening (rule) | 6 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 4 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 3 |
| gap_kind:doorless -> opening (rule) | 3 |
| gap_kind:end_gap_open -> opening (rule) | 3 |
| wall_or_notation:tread_run -> notation (rule) | 2 |
| wall_or_notation:secondary_cap -> wall (rule) | 2 |
| opening_wall:w4_refused -> notation (rule) | 2 |

Crops (drawing left, model right):

- `crops/real02/loop_real02_L1_compare_q9_fbe28a.jpg`: real02 L1 at [7.596, 7.518], compare:opening_not_in_drawing
- `crops/real04/loop_real04_L1_compare_q9_4944fc.jpg`: real04 L1 at [7.596, 7.518], compare:opening_not_in_drawing
- `crops/real06/loop_real06_L0_compare_q19_cbd20d.jpg`: real06 L0 at [3.475, 10.325], compare:opening_not_in_drawing

## wall_extra (21 on 8 project(s))

a wall the reading built where the drawing has none (a line inside a wall, a frame, a double leaf, a stair edge, a wall over a passage)

| check:kind | findings |
|---|---|
| judge:inferred_wall_off_facade | 12 |
| judge:wall_across_passage | 5 |
| judge:wall_mass | 4 |

| the reading's decision at the place | findings |
|---|---|
| wall_or_notation:wall_chosen_layer -> notation (rule) | 6 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 4 |
| gap_kind:unclassified -> opening (rule) | 3 |
| wall_or_notation:notation_layer -> notation (rule) | 2 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 1 |
| wall_or_notation:tread_run -> notation (rule) | 1 |
| wall_or_notation:layer_not_chosen_undecided -> notation (rule) | 1 |
| wall_or_notation:secondary_pair -> wall (rule) | 1 |

Crops (drawing left, model right):

- `crops/real03/loop_real03_RC14_wall_mass_L0_r_L0_oda_9_judge_d52cc4.jpg`: real03 L0 at [10.25, 7.7], judge:wall_mass
- `crops/real06/loop_real06_RC14_wall_across_passage_L0_w_L0_012_o_L0_002_r_L0_antre_r_L0_salon_judge_b08436.jpg`: real06 L0 at [5.62, 9.28], judge:wall_across_passage
- `crops/real07/loop_real07_RC14_wall_across_passage_L0_w_L0_018_o_L0_004_r_L0_antre_r_L0_yasam_alani_judge_022bd8.jpg`: real07 L0 at [10.64, 5.74], judge:wall_across_passage

## Against the previous iteration (`results/loop/2026-12-05/findings.json`)

Before 1428, now 1472: gone 873, new 363, still there 555 (same project, level and cause, place within 0.5 m).

| cause | gone | new | still there |
|---|---|---|---|
| level_missing | 286 | 9 | 4 |
| misread | 7 | 0 | 1 |
| no_sense | 15 | 12 | 50 |
| opening_extra | 12 | 5 | 30 |
| opening_missing | 167 | 8 | 31 |
| opening_type | 3 | 25 | 59 |
| part_decision | 0 | 19 | 0 |
| room_merged | 12 | 8 | 64 |
| room_missing | 81 | 35 | 12 |
| slab | 186 | 127 | 148 |
| stair | 68 | 93 | 114 |
| wall_extra | 21 | 0 | 21 |
| wall_missing | 15 | 22 | 21 |
