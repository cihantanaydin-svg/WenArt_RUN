# The cause queue

Findings: 1428 from `results/loop/2026-12-05/findings.json` (2026-12-05). Every finding is a place where a vision answer contradicts the reading; the model found it, code decides, the trust column is the measured precision of its check and kind (info = not trusted yet).

| cause | findings | projects | trusted | what it is |
|---|---|---|---|---|
| slab | 334 | 18 | 25 | a balcony, terrace or floor slab missing, open to the sky or standing on nothing, or a door above the ground with nothing to step onto |
| level_missing | 290 | 16 | 0 | a level the drawing has that the reading left out or did not read (a plan outside the walls, fewer storeys than the texts say) |
| opening_missing | 198 | 14 | 160 | a drawn door or window the reading lacks (a gap closed by the wall's lines, a cut-line opening or sliding leaf not read) |
| stair | 182 | 27 | 0 | a stair or lift core missed, false or misread, or a storey no stair reaches |
| room_missing | 93 | 11 | 80 | a drawn room (a labelled place) with no room in the reading |
| room_merged | 76 | 15 | 0 | rooms merged, split or invented: the room count or shape differs from the drawing (an open-air space closed into a room, two rooms read as one, a room where the drawing has none) |
| no_sense | 65 | 10 | 0 | the model makes no sense to a visitor (a door into the air, a basin at knee height, stairs running into each other, a railing across a door) |
| opening_type | 62 | 11 | 56 | an opening read as another type than drawn (a door as a window, a window as a door, a plain gap as a door) |
| wall_extra | 42 | 14 | 0 | a wall the reading built where the drawing has none (a line inside a wall, a frame, a double leaf, a stair edge, a wall over a passage) |
| opening_extra | 42 | 13 | 0 | a door, window or opening in the reading where the drawing draws a plain wall |
| wall_missing | 36 | 6 | 7 | a wall the drawing has that the reading did not build (a pair of lines dropped as notation, a wall left at an angle or straight, walls of an unread storey) |
| misread | 8 | 3 | 0 | the reading typed, sized or placed something wrong (armchairs read as tables with chairs, a vanity read as a kitchen counter) |

## Per project

| project | slab | level_missing | opening_missing | stair | room_missing | room_merged | no_sense | opening_type | wall_extra | opening_extra | wall_missing | misread | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| real02 | 6 | 0 | 6 | 2 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 17 |
| real03 | 104 | 1 | 0 | 2 | 0 | 8 | 0 | 0 | 1 | 0 | 0 | 0 | 116 |
| real04 | 5 | 0 | 8 | 2 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 18 |
| real06 | 0 | 14 | 0 | 0 | 0 | 1 | 0 | 5 | 1 | 2 | 0 | 0 | 23 |
| real07 | 1 | 4 | 1 | 4 | 1 | 1 | 0 | 0 | 3 | 4 | 0 | 0 | 19 |
| real09 | 6 | 29 | 0 | 7 | 0 | 9 | 0 | 1 | 0 | 0 | 0 | 0 | 52 |
| real10 | 10 | 5 | 0 | 26 | 4 | 11 | 9 | 0 | 0 | 11 | 0 | 0 | 76 |
| real11 | 38 | 29 | 2 | 23 | 5 | 21 | 3 | 11 | 6 | 1 | 15 | 0 | 154 |
| real13 | 23 | 79 | 1 | 20 | 10 | 6 | 9 | 9 | 1 | 1 | 10 | 0 | 169 |
| real14 | 85 | 15 | 2 | 21 | 13 | 6 | 14 | 7 | 4 | 3 | 0 | 1 | 171 |
| real15 | 7 | 24 | 5 | 0 | 6 | 1 | 0 | 6 | 3 | 1 | 0 | 0 | 53 |
| real16 | 14 | 2 | 43 | 15 | 36 | 2 | 3 | 0 | 0 | 0 | 0 | 0 | 115 |
| real17 | 8 | 42 | 21 | 15 | 2 | 5 | 4 | 1 | 6 | 2 | 0 | 2 | 108 |
| real18 | 4 | 32 | 17 | 9 | 4 | 2 | 0 | 19 | 6 | 9 | 0 | 0 | 102 |
| real19 | 16 | 10 | 11 | 5 | 0 | 0 | 9 | 0 | 0 | 0 | 4 | 0 | 55 |
| real20 | 1 | 0 | 10 | 10 | 0 | 1 | 5 | 0 | 1 | 0 | 2 | 5 | 35 |
| real21 | 4 | 0 | 70 | 3 | 0 | 1 | 8 | 0 | 7 | 0 | 0 | 0 | 93 |
| synthetic-01 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| synthetic-03 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| synthetic-04 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-05 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| synthetic-07 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| synthetic-10-glazed-facade | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
| synthetic-12-mirrored-halves | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| synthetic-13-typical-floor | 0 | 2 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| synthetic-14-elevation-title | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 11 |
| synthetic-16-open-recess | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| synthetic-17-garage-lift | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-18-sheet-frame | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-20-glazed-corner | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 2 |
| synthetic-21-parapet | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-22-curved-stair | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-24-sliding-windows | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| synthetic-29-upper-floor-door | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| synthetic-30-fire-stair | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 7 |
| synthetic-32-sliding-window-tag | 0 | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 4 |
| synthetic-34-open-passage | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 3 |
| synthetic-35-grille-slot | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| synthetic-37-narrow-door | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |

## slab (334 on 18 project(s))

a balcony, terrace or floor slab missing, open to the sky or standing on nothing, or a door above the ground with nothing to step onto

| check:kind | findings |
|---|---|
| compare:balcony_missing | 4 |
| compare:door_into_air | 3 |
| inventory:balcony_missing | 152 |
| judge:door_into_air | 3 |
| judge:door_to_air | 1 |
| judge:slab_beyond_walls | 15 |
| judge:twin_notch | 3 |
| plausibility:balcony_no_door | 131 |
| plausibility:door_into_air | 22 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 164 |
| site_area:open balcony outside the outer walls (no walls drawn around  -> no outdoor space (reader) | 41 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 34 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 29 |
| wall_or_notation:notation_layer -> notation (rule) | 15 |
| wall_or_notation:wide_band -> notation (rule) | 8 |
| gap_kind:door_swing_arc -> door (rule) | 8 |
| site_area:open balcony outside the outer walls (no walls drawn around  -> outdoor space built elsewhere (reader) | 8 |

Crops (drawing left, model right):

- `crops/real13/loop_real13_L1_compare_q19_fb4d80.jpg`: real13 L1 at [5.547, 5.921], compare:door_into_air
- `crops/real10/loop_real10_L-1_text_plausibility_P8_d_L-1_001_c5a2f9.jpg`: real10 L-1 at [11.19, 1.915], plausibility:door_into_air
- `crops/real11/loop_real11_L-1_text_plausibility_P8_d_L-1_014_c86720.jpg`: real11 L-1 at [20.13, 12.48], plausibility:door_into_air

## level_missing (290 on 16 project(s))

a level the drawing has that the reading left out or did not read (a plan outside the walls, fewer storeys than the texts say)

| check:kind | findings |
|---|---|
| inventory:plan_not_read | 284 |
| inventory:storey_count_differs | 4 |
| judge:storeys_missing | 2 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 244 |
| wall_or_notation:notation_layer -> notation (rule) | 30 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 13 |
| wall_or_notation:layer_not_chosen_undecided -> notation (rule) | 1 |
| wall_or_notation:wall_chosen_layer -> notation (rule) | 1 |
| thin_wall:w7_no_labelled_rooms_apart -> notation (rule) | 1 |

Crops (drawing left, model right):

- `crops/real03/loop_real03_L0_inventory_room_missing_0_e0f033.jpg`: real03 L0 at [-5.303, 14.657], inventory:plan_not_read
- `crops/real06/loop_real06_L0_inventory_room_missing_0_b808d3.jpg`: real06 L0 at [-2.085, 16.458], inventory:plan_not_read
- `crops/real07/loop_real07_L1_inventory_room_missing_2_6ab83c.jpg`: real07 L1 at [10.865, -3.112], inventory:plan_not_read

## opening_missing (198 on 14 project(s))

a drawn door or window the reading lacks (a gap closed by the wall's lines, a cut-line opening or sliding leaf not read)

| check:kind | findings |
|---|---|
| inventory:entrance_missing | 7 |
| judge:light_air | 21 |
| judge:room_without_window | 4 |
| plausibility:flat_no_entrance | 6 |
| plausibility:habitable_no_window | 118 |
| plausibility:kitchen_no_window | 42 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 113 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 36 |
| wall_or_notation:wide_band -> notation (rule) | 19 |
| gap_kind:open_wide -> open (rule) | 14 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 4 |
| wall_or_notation:tread_run -> notation (rule) | 3 |
| wall_or_notation:notation_layer -> notation (rule) | 2 |
| wall_or_notation:secondary_cap -> notation (rule) | 2 |

Crops (drawing left, model right):

- `crops/real02/loop_real02_L0_text_plausibility_P1_r_L0_yatak_odasi_3_f8bce9.jpg`: real02 L0 at [1.709, 9.472], plausibility:habitable_no_window
- `crops/real04/loop_real04_L0_text_plausibility_P1_r_L0_yatak_odasi_3_b3214c.jpg`: real04 L0 at [1.709, 9.472], plausibility:habitable_no_window
- `crops/real07/loop_real07_L1_text_plausibility_P1_r_L1_yatak_od_3_9745a9.jpg`: real07 L1 at [9.642, 9.64], plausibility:habitable_no_window

## stair (182 on 27 project(s))

a stair or lift core missed, false or misread, or a storey no stair reaches

| check:kind | findings |
|---|---|
| inventory:lift_missing | 28 |
| inventory:stair_missing | 89 |
| judge:false_stair | 2 |
| judge:stair_steps | 1 |
| judge:stair_width | 4 |
| judge:storey_stair_risers | 6 |
| plausibility:stair_no_landing_door | 23 |
| plausibility:storey_no_stair_access | 29 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 85 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 28 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 17 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 15 |
| wall_or_notation:notation_layer -> notation (rule) | 13 |
| wall_or_notation:tread_run -> notation (rule) | 9 |
| wall_or_notation:wide_band -> notation (rule) | 4 |
| wall_or_notation:wall_document_layer -> wall (rule) | 2 |

Crops (drawing left, model right):

- `crops/real03/loop_real03_L0_inventory_stair_missing_1_56b4dc.jpg`: real03 L0 at [8.504, 10.046], inventory:stair_missing
- `crops/real02/loop_real02_RC14_storey_stair_risers_L-1_L-1_L0_f_L-1_019_f_L-1_020_judge_7bd2fb.jpg`: real02 L-1 at [6.06, 8.64], judge:storey_stair_risers
- `crops/real04/loop_real04_RC14_storey_stair_risers_L-1_L-1_L0_f_L-1_019_f_L-1_020_judge_012e84.jpg`: real04 L-1 at [6.06, 8.64], judge:storey_stair_risers

## room_missing (93 on 11 project(s))

a drawn room (a labelled place) with no room in the reading

| check:kind | findings |
|---|---|
| compare:room_missing | 24 |
| inventory:mirror_twin_missing | 13 |
| inventory:room_missing | 56 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 27 |
| wall_or_notation:notation_layer -> notation (rule) | 18 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 18 |
| wall_or_notation:wide_band -> notation (rule) | 13 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 6 |
| gap_kind:open_wide -> open (rule) | 4 |
| wall_or_notation:layer_not_chosen_undecided -> notation (rule) | 2 |
| wall_or_notation:wall_chosen_layer -> notation (rule) | 2 |

Crops (drawing left, model right):

- `crops/real13/loop_real13_L-1_inventory_room_missing_1_d5dc3f.jpg`: real13 L-1 at [5.258, 6.314], inventory:room_missing
- `crops/real14/loop_real14_L7b_inventory_room_missing_0_54a61b.jpg`: real14 L7b at [0.888, 13.803], inventory:room_missing
- `crops/real15/loop_real15_L1_inventory_room_missing_12_d4df97.jpg`: real15 L1 at [0.321, 4.73], inventory:room_missing

## room_merged (76 on 15 project(s))

rooms merged, split or invented: the room count or shape differs from the drawing (an open-air space closed into a room, two rooms read as one, a room where the drawing has none)

| check:kind | findings |
|---|---|
| compare:room_not_in_drawing | 7 |
| judge:label_names_larger_face | 3 |
| judge:light_well_room | 2 |
| judge:light_well_size | 9 |
| judge:mirror_twins | 35 |
| judge:room_min_size | 10 |
| judge:room_type_area | 10 |

| the reading's decision at the place | findings |
|---|---|
| wall_or_notation:layer_not_chosen -> notation (rule) | 19 |
| wall_or_notation:notation_layer -> notation (rule) | 14 |
| no record at the place | 12 |
| gap_kind:open_wide -> open (rule) | 9 |
| wall_or_notation:wide_band -> notation (rule) | 8 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 4 |
| wall_or_notation:layer_not_chosen_undecided -> notation (rule) | 2 |
| gap_kind:doorless -> dropped (rule) | 1 |

Crops (drawing left, model right):

- `crops/real06/loop_real06_L0_compare_q7_eafedf.jpg`: real06 L0 at [4.675, 12.3], compare:room_not_in_drawing
- `crops/real09/loop_real09_L2_compare_q12_851f85.jpg`: real09 L2 at [10.631, 5.609], compare:room_not_in_drawing
- `crops/real13/loop_real13_L4_compare_q1_11b1b8.jpg`: real13 L4 at [15.097, 8.814], compare:room_not_in_drawing

## no_sense (65 on 10 project(s))

the model makes no sense to a visitor (a door into the air, a basin at knee height, stairs running into each other, a railing across a door)

| check:kind | findings |
|---|---|
| judge:circulation | 15 |
| plausibility:bedroom_through_bathroom | 6 |
| plausibility:lift_door_into_flat | 44 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 28 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 9 |
| gap_kind:door_swing_arc -> door (rule) | 5 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 4 |
| gap_kind:unclassified -> dropped (rule) | 3 |
| wall_or_notation:wide_band -> notation (rule) | 3 |
| gap_kind:doorless -> dropped (rule) | 3 |
| gap_kind:unclassified -> door (rule) | 2 |

Crops (drawing left, model right):

- `crops/real11/loop_real11_L0_text_plausibility_P5_d_r_L0_dus_2_lift_lift_01d177.jpg`: real11 L0 at [11.979, 9.955], plausibility:lift_door_into_flat
- `crops/real13/loop_real13_RC14_circulation_L-2_r_L-2_wc_judge_8f6cdf.jpg`: real13 L-2 at [17.71, 9.17], judge:circulation
- `crops/real14/loop_real14_RC14_circulation_L1_r_L1_c_yat_od_2_judge_aff7a5.jpg`: real14 L1 at [4.95, 16.5], judge:circulation

## opening_type (62 on 11 project(s))

an opening read as another type than drawn (a door as a window, a window as a door, a plain gap as a door)

| check:kind | findings |
|---|---|
| compare:opening_type_differs | 49 |
| judge:core_door | 6 |
| plausibility:door_into_air | 7 |

| the reading's decision at the place | findings |
|---|---|
| gap_kind:unclassified -> opening (rule) | 16 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 9 |
| gap_kind:end_gap_open -> opening (rule) | 6 |
| gap_kind:doorless -> opening (rule) | 5 |
| gap_kind:door_swing_arc -> door (rule) | 3 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 3 |
| gap_kind:unclassified -> door (rule) | 3 |
| gap_kind:door_sliding_leaf -> door (rule) | 2 |

Crops (drawing left, model right):

- `crops/real06/loop_real06_L0_compare_q9_c2abfc.jpg`: real06 L0 at [6.325, 0.325], compare:opening_type_differs
- `crops/real09/loop_real09_L-1_compare_q14_4e3b5e.jpg`: real09 L-1 at [10.63, 2.03], compare:opening_type_differs
- `crops/real13/loop_real13_L1_compare_q37_7d39dd.jpg`: real13 L1 at [7.845, 6.713], compare:opening_type_differs

## wall_extra (42 on 14 project(s))

a wall the reading built where the drawing has none (a line inside a wall, a frame, a double leaf, a stair edge, a wall over a passage)

| check:kind | findings |
|---|---|
| judge:inferred_wall_off_facade | 20 |
| judge:wall_across_passage | 18 |
| judge:wall_mass | 4 |

| the reading's decision at the place | findings |
|---|---|
| no record at the place | 7 |
| wall_or_notation:wall_chosen_layer -> notation (rule) | 6 |
| wall_or_notation:layer_not_chosen -> wall (rule) | 5 |
| gap_kind:unclassified -> opening (rule) | 5 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 5 |
| gap_kind:doorless -> opening (rule) | 4 |
| wall_or_notation:notation_layer -> notation (rule) | 2 |
| thin_wall:w7_no_labelled_rooms_apart -> wall (rule) | 2 |

Crops (drawing left, model right):

- `crops/real03/loop_real03_RC14_wall_mass_L0_r_L0_oda_9_judge_d52cc4.jpg`: real03 L0 at [10.25, 7.7], judge:wall_mass
- `crops/real06/loop_real06_RC14_wall_across_passage_L0_w_L0_012_o_L0_002_r_L0_antre_r_L0_salon_judge_b08436.jpg`: real06 L0 at [5.62, 9.28], judge:wall_across_passage
- `crops/real07/loop_real07_RC14_wall_across_passage_L0_w_L0_018_o_L0_004_r_L0_antre_r_L0_yasam_alani_judge_022bd8.jpg`: real07 L0 at [10.64, 5.74], judge:wall_across_passage

## opening_extra (42 on 13 project(s))

a door, window or opening in the reading where the drawing draws a plain wall

| check:kind | findings |
|---|---|
| compare:opening_not_in_drawing | 21 |
| judge:opening_off_wall | 8 |
| judge:openings_overlap | 13 |

| the reading's decision at the place | findings |
|---|---|
| gap_kind:unclassified -> opening (rule) | 8 |
| wall_or_notation:wall_chosen_layer -> wall (rule) | 6 |
| wall_or_notation:layer_not_chosen -> notation (rule) | 6 |
| wall_or_notation:tread_run -> notation (rule) | 4 |
| gap_kind:doorless -> opening (rule) | 3 |
| wall_or_notation:secondary_cap -> wall (rule) | 2 |
| no record at the place | 2 |
| opening_wall:w4_refused -> notation (rule) | 2 |

Crops (drawing left, model right):

- `crops/real02/loop_real02_L-1_compare_q11_1bad4c.jpg`: real02 L-1 at [3.93, 7.508], compare:opening_not_in_drawing
- `crops/real04/loop_real04_L-1_compare_q11_9e92ef.jpg`: real04 L-1 at [3.93, 7.508], compare:opening_not_in_drawing
- `crops/real06/loop_real06_L0_compare_q8_6d7ff3.jpg`: real06 L0 at [8.526, 10.288], compare:opening_not_in_drawing
