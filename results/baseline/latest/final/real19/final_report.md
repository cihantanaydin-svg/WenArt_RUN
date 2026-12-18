# Final report: real19

5 views: 0 polished, 5 Cycles (gate_validation 5). Stages: render run, gate validation not_run, polish not_run, vision check not_run (calibration not_run). A polished image is final only when the gate accepted it and the vision check checked it without finding a lost or added element (§5.5). Mismatches are listed with their evidence and never auto-fixed.

## Summary

| item | value |
|---|---|
| views | 5 |
| interior / exterior views | 0 / 5 |
| variant | base |
| polished | 0 |
| Cycles | 5 (gate_validation 5) |
| confirmed mismatches on the final image | 0 in 0 view(s) |
| JSON cross-check findings (Cycles render) | 0 |
| needs_review views | 0 |
| unverified pieces in view (sum over views) | 128 |
| rooms mixing polished and Cycles | 0 |
| advisory | yes |
| advisory flags | 5 |
| exposure | -6.00 .. -4.83 EV (0 at a limit), modes auto |
| views too dark for the EV cap (lighting_dark) | 0 (0 critical, 0 major) |
| blocked views | 0 |
| window pull | 5 view(s), 0 .. 0 EV |
| interior glazing pull | - |
| camera policy | m5 5 |
| camera score (min / mean / max) | - |
| rooms by number of views | 37 with 0 |
| gate validation | not recorded |
| seconds: build / render / metering | 2.8 min / 45.9 s / 9.4 s |
| seconds: polish / gate / check | - / - / - |
| brief polish | yes (default, not in brief.yaml) |
| unit system | metric |
| side-by-side sheets | 0 |

## AI decor

387 decor items chosen by the AI (Qwen/Qwen3-VL-8B-Instruct; both passes agreeing) in 72 rooms; 421 items by the rules. The decor stage places decor only: it moves, adds and removes no furniture (the AI completion of furnished rooms has its own section, `AI completion of furnished rooms`; `furniture/<project>/decor_report.md` has every room).

- r_L0_oda_4: rules (no slot for AI decor)
- r_L0_oda_5: rules (no slot for AI decor)

## Advisory flags and open items

- polish not run (every view is the Cycles render)
- vision check not run
- 1 exterior view(s) dropped, no camera place worked: ext_3
- exterior gate not_validated: the exterior views are the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- AI completion: 1 proposal(s) refused, reverted or not placed (listed per room)

## Gate validation

Not recorded: the gate calibration and validation did not run.

### Exterior views

Exterior decision: **not_validated**. The exterior views are the Cycles render; the rooms are not affected.

| item | value |
|---|---|
| benign exterior comparisons accepted | -, 0 comparisons |
| negative exterior comparisons rejected | -, 0 comparisons |

Reasons:

- gate/gate_calibration.json missing: gate calibrate did not run or failed

## Side-by-side sheets (Cycles | polished)

None: the polish did not run in this run.

## Views

| view | room | level | final | reason | polish attempt | gate | check Cycles | check polished | preference | EV | pull EV | camera | ids D/A/R | U | review | files |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ext_1 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -5.00 | 0 | m5 blocked | D32 | 32 | no | [preview](ext_1_final_preview.jpg) [plan](ext_1_plan.jpg) |
| ext_2 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -4.83 | 0 | m5 blocked | D27 | 27 | no | [preview](ext_2_final_preview.jpg) [plan](ext_2_plan.jpg) |
| ext_4 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -5.17 | 0 | m5 blocked | D31 | 31 | no | [preview](ext_4_final_preview.jpg) [plan](ext_4_plan.jpg) |
| ext_5 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.00 | 0 | m5 | D24 | 24 | no | [preview](ext_5_final_preview.jpg) [plan](ext_5_plan.jpg) |
| ext_6 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -5.50 | 0 | m5 blocked | D14 | 14 | no | [preview](ext_6_final_preview.jpg) [plan](ext_6_plan.jpg) |

polish attempt: the polish candidate (used only when final is polished). pull EV: the window pull of the render (window panes darkened by that many EV, §5); interior: the panes of a window between two rooms, pulled k EV steps only where they clip (clip before -> as written). camera: policy (`search` = ray-cast camera search, `m5` = the fixed rules) and score. ids: D from_documents, A added_by_ai, R rule (elements in view). check: verdict (confirmed mismatches). U: unverified pieces in view.

## Views per room

| room | type | level | views | polished | Cycles | cameras |
|---|---|---|---|---|---|---|
| r_L0_antre | hall | L0 | 0 | 0 | 0 | - |
| r_L0_antre_2 | hall | L0 | 0 | 0 | 0 | - |
| r_L0_antre_3 | hall | L0 | 0 | 0 | 0 | - |
| r_L0_asansor | shaft | L0 | 0 | 0 | 0 | - |
| r_L0_banyo_wc | wc | L0 | 0 | 0 | 0 | - |
| r_L0_banyo_wc_2 | wc | L0 | 0 | 0 | 0 | - |
| r_L0_banyo_wc_3 | wc | L0 | 0 | 0 | 0 | - |
| r_L0_mutfak | hall | L0 | 0 | 0 | 0 | - |
| r_L0_mutfak_2 | kitchen | L0 | 0 | 0 | 0 | - |
| r_L0_mutfak_3 | kitchen | L0 | 0 | 0 | 0 | - |
| r_L0_oda | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_oda_2 | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_oda_3 | stair | L0 | 0 | 0 | 0 | - |
| r_L0_oda_3_hall | hall | L0 | 0 | 0 | 0 | - |
| r_L0_oda_4 | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_oda_5 | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_oda_6 | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_oda_7 | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_salon | living | L0 | 0 | 0 | 0 | - |
| r_L0_salon_2 | living | L0 | 0 | 0 | 0 | - |
| r_L0_salon_3 | living | L0 | 0 | 0 | 0 | - |
| r_L1_antre | hall | L1 | 0 | 0 | 0 | - |
| r_L1_antre_2 | hall | L1 | 0 | 0 | 0 | - |
| r_L1_antre_3 | hall | L1 | 0 | 0 | 0 | - |
| r_L1_asansor | shaft | L1 | 0 | 0 | 0 | - |
| r_L1_banyo_wc | wc | L1 | 0 | 0 | 0 | - |
| r_L1_banyo_wc_2 | wc | L1 | 0 | 0 | 0 | - |
| r_L1_banyo_wc_3 | wc | L1 | 0 | 0 | 0 | - |
| r_L1_dus | bathroom | L1 | 0 | 0 | 0 | - |
| r_L1_mutfak | kitchen | L1 | 0 | 0 | 0 | - |
| r_L1_mutfak_2 | kitchen | L1 | 0 | 0 | 0 | - |
| r_L1_mutfak_3 | kitchen | L1 | 0 | 0 | 0 | - |
| r_L1_oda | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_oda_2 | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_oda_3 | stair | L1 | 0 | 0 | 0 | - |
| r_L1_oda_3_hall | hall | L1 | 0 | 0 | 0 | - |
| r_L1_oda_4 | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_oda_5 | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_oda_6 | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_oda_7 | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_salon | living | L1 | 0 | 0 | 0 | - |
| r_L1_salon_2 | living | L1 | 0 | 0 | 0 | - |
| r_L1_salon_3 | living | L1 | 0 | 0 | 0 | - |
| r_L2_antre | hall | L2 | 0 | 0 | 0 | - |
| r_L2_antre_2 | hall | L2 | 0 | 0 | 0 | - |
| r_L2_antre_3 | hall | L2 | 0 | 0 | 0 | - |
| r_L2_asansor | shaft | L2 | 0 | 0 | 0 | - |
| r_L2_banyo_wc | wc | L2 | 0 | 0 | 0 | - |
| r_L2_banyo_wc_2 | wc | L2 | 0 | 0 | 0 | - |
| r_L2_banyo_wc_3 | wc | L2 | 0 | 0 | 0 | - |
| r_L2_dus | bathroom | L2 | 0 | 0 | 0 | - |
| r_L2_mutfak | kitchen | L2 | 0 | 0 | 0 | - |
| r_L2_mutfak_2 | kitchen | L2 | 0 | 0 | 0 | - |
| r_L2_mutfak_3 | kitchen | L2 | 0 | 0 | 0 | - |
| r_L2_oda | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_oda_2 | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_oda_3 | stair | L2 | 0 | 0 | 0 | - |
| r_L2_oda_3_hall | hall | L2 | 0 | 0 | 0 | - |
| r_L2_oda_4 | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_oda_5 | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_oda_6 | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_oda_7 | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_salon | living | L2 | 0 | 0 | 0 | - |
| r_L2_salon_2 | living | L2 | 0 | 0 | 0 | - |
| r_L2_salon_3 | living | L2 | 0 | 0 | 0 | - |
| r_L3_antre | hall | L3 | 0 | 0 | 0 | - |
| r_L3_antre_2 | hall | L3 | 0 | 0 | 0 | - |
| r_L3_antre_3 | hall | L3 | 0 | 0 | 0 | - |
| r_L3_asansor | shaft | L3 | 0 | 0 | 0 | - |
| r_L3_banyo_wc | wc | L3 | 0 | 0 | 0 | - |
| r_L3_banyo_wc_2 | wc | L3 | 0 | 0 | 0 | - |
| r_L3_banyo_wc_3 | wc | L3 | 0 | 0 | 0 | - |
| r_L3_dus | bathroom | L3 | 0 | 0 | 0 | - |
| r_L3_mutfak | kitchen | L3 | 0 | 0 | 0 | - |
| r_L3_mutfak_2 | kitchen | L3 | 0 | 0 | 0 | - |
| r_L3_mutfak_3 | kitchen | L3 | 0 | 0 | 0 | - |
| r_L3_oda | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_oda_2 | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_oda_3 | stair | L3 | 0 | 0 | 0 | - |
| r_L3_oda_3_hall | hall | L3 | 0 | 0 | 0 | - |
| r_L3_oda_4 | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_oda_5 | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_oda_6 | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_oda_7 | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_salon | living | L3 | 0 | 0 | 0 | - |
| r_L3_salon_2 | living | L3 | 0 | 0 | 0 | - |
| r_L3_salon_3 | living | L3 | 0 | 0 | 0 | - |

Rooms not rendered on purpose: r_L0_antre_3 (twin of r_L0_antre), r_L0_banyo_wc_2 (twin of r_L0_banyo_wc), r_L0_mutfak_2 (twin of r_L0_mutfak), r_L1_antre (same as r_L0_antre (typical floor)), r_L1_antre_2 (same as r_L0_antre_2 (typical floor)), r_L1_antre_3 (twin of r_L1_antre), r_L1_banyo_wc (same as r_L0_banyo_wc (typical floor)), r_L1_banyo_wc_2 (twin of r_L1_banyo_wc), r_L1_mutfak_2 (twin of r_L1_mutfak), r_L1_oda_3 (same as r_L0_oda_3 (typical floor)), r_L2_antre (same as r_L0_antre (typical floor)), r_L2_antre_2 (same as r_L0_antre_2 (typical floor)), r_L2_antre_3 (twin of r_L2_antre), r_L2_banyo_wc (same as r_L0_banyo_wc (typical floor)), r_L2_banyo_wc_2 (twin of r_L2_banyo_wc), r_L2_banyo_wc_3 (same as r_L1_banyo_wc_3 (typical floor)), r_L2_dus (same as r_L1_dus (typical floor)), r_L2_mutfak (same as r_L1_mutfak (typical floor)), r_L2_mutfak_2 (twin of r_L2_mutfak), r_L2_mutfak_3 (same as r_L1_mutfak_3 (typical floor)), r_L2_oda (same as r_L1_oda (typical floor)), r_L2_oda_2 (same as r_L1_oda_2 (typical floor)), r_L2_oda_3 (same as r_L0_oda_3 (typical floor)), r_L2_oda_4 (same as r_L1_oda_4 (typical floor)), r_L2_oda_5 (same as r_L1_oda_5 (typical floor)), r_L2_oda_6 (same as r_L1_oda_6 (typical floor)), r_L2_oda_7 (same as r_L1_oda_7 (typical floor)), r_L2_salon (same as r_L1_salon (typical floor)), r_L2_salon_2 (same as r_L1_salon_2 (typical floor)), r_L2_salon_3 (same as r_L1_salon_3 (typical floor)), r_L3_antre (same as r_L0_antre (typical floor)), r_L3_antre_2 (same as r_L0_antre_2 (typical floor)), r_L3_antre_3 (twin of r_L3_antre), r_L3_banyo_wc (same as r_L0_banyo_wc (typical floor)), r_L3_banyo_wc_2 (twin of r_L3_banyo_wc), r_L3_banyo_wc_3 (same as r_L1_banyo_wc_3 (typical floor)), r_L3_dus (same as r_L1_dus (typical floor)), r_L3_mutfak (same as r_L1_mutfak (typical floor)), r_L3_mutfak_2 (twin of r_L3_mutfak), r_L3_mutfak_3 (same as r_L1_mutfak_3 (typical floor)), r_L3_oda (same as r_L1_oda (typical floor)), r_L3_oda_2 (same as r_L1_oda_2 (typical floor)), r_L3_oda_3 (same as r_L0_oda_3 (typical floor)), r_L3_oda_4 (same as r_L1_oda_4 (typical floor)), r_L3_oda_5 (same as r_L1_oda_5 (typical floor)), r_L3_oda_6 (same as r_L1_oda_6 (typical floor)), r_L3_oda_7 (same as r_L1_oda_7 (typical floor)), r_L3_salon (same as r_L1_salon (typical floor)), r_L3_salon_2 (same as r_L1_salon_2 (typical floor)), r_L3_salon_3 (same as r_L1_salon_3 (typical floor)).

Rooms without a rendered view: r_L0_antre, r_L0_antre_2, r_L0_asansor, r_L0_banyo_wc, r_L0_banyo_wc_3, r_L0_mutfak, r_L0_mutfak_3, r_L0_oda, r_L0_oda_2, r_L0_oda_3 (stair core: the stair fills the room, its only camera point is inside the stair; the hall shows it (docs/milestone11.md §1.3 M5)), r_L0_oda_3_hall, r_L0_oda_4, r_L0_oda_5, r_L0_oda_6, r_L0_oda_7, r_L0_salon, r_L0_salon_2, r_L0_salon_3, r_L1_asansor, r_L1_banyo_wc_3, r_L1_dus (no furniture after layout and decor and 1.91 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L1_mutfak, r_L1_mutfak_3, r_L1_oda, r_L1_oda_2, r_L1_oda_3_hall, r_L1_oda_4, r_L1_oda_5, r_L1_oda_6, r_L1_oda_7, r_L1_salon, r_L1_salon_2, r_L1_salon_3, r_L2_asansor, r_L2_oda_3_hall, r_L3_asansor, r_L3_oda_3_hall.

### Why Cycles

- ext_1: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_2: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_4: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_5: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_6: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)

## Mismatches (never auto-fixed)

None.

## Needs review

None.

## Building JSON: unverified items and conflicts

Status: ok.

Unverified items:

- w_L0_057
- w_L0_058
- w_L0_059
- w_L0_060
- d_r_L0_asansor_lift
- d_r_L1_asansor_lift
- d_r_L2_asansor_lift
- d_r_L3_asansor_lift
- d_L0_003
- d_L0_004
- win_L0_001
- win_L0_002
- win_L0_003
- win_L0_004
- win_L0_005
- win_L0_006
- win_L0_007
- win_L0_008
- win_L0_009
- win_L0_010
- win_L0_011
- win_L0_012
- win_L1_001
- win_L1_002
- d_L1_003
- d_L1_004
- win_L1_003
- win_L1_004
- win_L1_005
- win_L1_006
- win_L1_007
- win_L1_008
- win_L1_009
- d_L1_005
- win_L1_010
- d_L1_006
- win_L1_011
- d_L1_007
- win_L1_012
- win_L2_001
- win_L2_002
- d_L2_003
- d_L2_004
- win_L2_003
- win_L2_004
- win_L2_005
- win_L2_006
- win_L2_007
- win_L2_008
- win_L2_009
- d_L2_005
- win_L2_010
- d_L2_006
- win_L2_011
- d_L2_007
- win_L2_012
- win_L3_001
- win_L3_002
- d_L3_003
- d_L3_004
- win_L3_003
- win_L3_004
- win_L3_005
- win_L3_006
- win_L3_007
- win_L3_008
- win_L3_009
- d_L3_005
- win_L3_010
- d_L3_006
- win_L3_011
- d_L3_007
- win_L3_012
- r_L0_oda_3
- r_L1_oda_3
- r_L2_oda_3
- r_L3_oda_3
- r_L0_oda_3_hall
- r_L1_oda_3_hall
- r_L2_oda_3_hall
- r_L3_oda_3_hall
- f_L0_001
- f_L0_005
- f_L0_008
- f_L0_010
- f_L1_001
- f_L1_005
- f_L1_008
- f_L1_010
- f_L1_012
- f_L2_001
- f_L2_005
- f_L2_008
- f_L2_010
- f_L2_012
- f_L3_001
- f_L3_005
- f_L3_008
- f_L3_010
- f_L3_012

Unverified pieces in view:

- ext_1: d_L1_006, d_L2_006, d_L3_006, win_L0_001, win_L0_003, win_L0_004, win_L0_005, win_L0_009, win_L0_010, win_L0_011, win_L1_002, win_L1_004, win_L1_005, win_L1_009, win_L1_010, win_L1_011, win_L2_001, win_L2_002, win_L2_003, win_L2_004, win_L2_005, win_L2_009, win_L2_010, win_L2_011, win_L3_001, win_L3_002, win_L3_003, win_L3_004, win_L3_005, win_L3_009, win_L3_010, win_L3_011
- ext_2: d_L0_004, d_L1_003, d_L1_004, d_L1_005, d_L2_003, d_L2_004, d_L2_005, d_L3_003, d_L3_004, d_L3_005, win_L0_002, win_L0_004, win_L0_005, win_L0_010, win_L0_011, win_L1_004, win_L1_005, win_L1_010, win_L1_011, win_L2_004, win_L2_005, win_L2_010, win_L2_011, win_L3_004, win_L3_005, win_L3_010, win_L3_011
- ext_4: win_L0_001, win_L0_003, win_L0_006, win_L0_007, win_L0_008, win_L0_009, win_L0_012, win_L1_001, win_L1_002, win_L1_003, win_L1_006, win_L1_007, win_L1_008, win_L1_009, win_L1_012, win_L2_001, win_L2_002, win_L2_003, win_L2_006, win_L2_007, win_L2_008, win_L2_009, win_L2_012, win_L3_001, win_L3_002, win_L3_003, win_L3_006, win_L3_007, win_L3_008, win_L3_009, win_L3_012
- ext_5: win_L0_003, win_L0_006, win_L0_007, win_L0_008, win_L0_009, win_L0_012, win_L1_003, win_L1_006, win_L1_007, win_L1_008, win_L1_009, win_L1_012, win_L2_003, win_L2_006, win_L2_007, win_L2_008, win_L2_009, win_L2_012, win_L3_003, win_L3_006, win_L3_007, win_L3_008, win_L3_009, win_L3_012
- ext_6: d_L0_004, d_L1_003, d_L1_004, d_L1_005, d_L1_007, d_L2_003, d_L2_004, d_L2_005, d_L2_007, d_L3_003, d_L3_004, d_L3_005, d_L3_007, win_L0_002

Drawn pieces left for review (untyped, not built; docs/milestone12.md §4.1):

| id | kind | room | reason | crop |
|---|---|---|---|---|
| f_L0_008 | untyped_piece | r_L0_asansor | drawn piece 1.63 x 1.56 m in r_L0_asansor has no type (AI passes: stair, unknown): not built | recognition/crops/sym_L0_004_ctx.png |
| f_L1_008 | untyped_piece | r_L1_asansor | drawn piece 1.63 x 1.56 m in r_L1_asansor has no type (AI passes: stair, unknown): not built | recognition/crops/sym_L0_004_ctx.png |
| f_L2_008 | untyped_piece | r_L2_asansor | drawn piece 1.63 x 1.56 m in r_L2_asansor has no type (AI passes: stair, unknown): not built | recognition/crops/sym_L0_004_ctx.png |
| f_L3_008 | untyped_piece | r_L3_asansor | drawn piece 1.63 x 1.56 m in r_L3_asansor has no type (AI passes: stair, unknown): not built | recognition/crops/sym_L0_004_ctx.png |
| ground_floor:L0 | ground_floor_inferred | - | the ground floor is not drawn: read from the typical plan and cut to the drawn footprint (Y-IMAR, 173 m2 against 172 m2 of the area table, LWPOLYLINE:77C) | - |
| entrance_hall:L0 | entrance_hall_rooms | r_L0_mutfak | the inferred entrance hall on L0 takes the flat's Mutfak (kitchen): to review (the flat keeps r_L0_antre, r_L0_mutfak_2, r_L0_salon) | - |
| entrance_hall:L0 | entrance_hall_inferred | - | the entrance hall from the street (Birey Sokağı) into the core: r_L0_mutfak (door d_L0_004); the flat's rooms left beside it: r_L0_antre, r_L0_mutfak_2, r_L0_salon | - |

Drawn symbols read as not furniture (never built): dimension_outline 4, other 4.

Library models kept with a vision doubt (user decision 1a; the room critic and the final check look at them):

None.

Conflicts:

| id | kind | elements | description | resolution |
|---|---|---|---|---|
| c_001 | area_label_vs_computed | r_L0_mutfak | Label says 10,86 m², polygon gives 10,85 m² (0.1%) | within tolerance (8%), kept polygon from real19.dwg |
| c_002 | area_label_vs_computed | r_L0_asansor | Label says 3,60 m², polygon gives 3,48 m² (3.2%) | within tolerance (8%), kept polygon from real19.dwg |
| c_003 | area_label_vs_computed | r_L0_oda_7 | Label says 11,49 m², polygon gives 11,50 m² (0.1%) | within tolerance (8%), kept polygon from real19.dwg |
| c_004 | area_label_vs_computed | r_L1_mutfak | Label says 10,86 m², polygon gives 10,85 m² (0.1%) | within tolerance (8%), kept polygon from real19.dwg |
| c_005 | area_label_vs_computed | r_L1_asansor | Label says 3,60 m², polygon gives 3,48 m² (3.2%) | within tolerance (8%), kept polygon from real19.dwg |
| c_006 | area_label_vs_computed | r_L1_oda_7 | Label says 11,49 m², polygon gives 11,50 m² (0.1%) | within tolerance (8%), kept polygon from real19.dwg |
| c_007 | area_label_vs_computed | r_L2_mutfak | Label says 10,86 m², polygon gives 10,85 m² (0.1%) | within tolerance (8%), kept polygon from real19.dwg |
| c_008 | area_label_vs_computed | r_L2_asansor | Label says 3,60 m², polygon gives 3,48 m² (3.2%) | within tolerance (8%), kept polygon from real19.dwg |
| c_009 | area_label_vs_computed | r_L2_oda_7 | Label says 11,49 m², polygon gives 11,50 m² (0.1%) | within tolerance (8%), kept polygon from real19.dwg |
| c_010 | area_label_vs_computed | r_L3_mutfak | Label says 10,86 m², polygon gives 10,85 m² (0.1%) | within tolerance (8%), kept polygon from real19.dwg |
| c_011 | area_label_vs_computed | r_L3_asansor | Label says 3,60 m², polygon gives 3,48 m² (3.2%) | within tolerance (8%), kept polygon from real19.dwg |
| c_012 | area_label_vs_computed | r_L3_oda_7 | Label says 11,49 m², polygon gives 11,50 m² (0.1%) | within tolerance (8%), kept polygon from real19.dwg |
| c_013 | area_label_vs_computed | os_L0_balkon_1 | balcony 'BALKON' on L0: the plan writes 4.27 m², the drawn outer line closes 3.20 m² (25 % off; more than 15 %); plan crop box [95.9, -49.86, 99.77, -46.06] (page metres) | kept the drawn outline (geometry > text) |
| c_014 | area_label_vs_computed | os_L0_balkon_6 | balcony 'BALKON' on L1: the plan writes 4.27 m², the drawn outer line closes 3.20 m² (25 % off; more than 15 %); plan crop box [95.9, -49.86, 99.77, -46.06] (page metres) | kept the drawn outline (geometry > text) |
| c_015 | area_label_vs_computed | os_L0_balkon_11 | balcony 'BALKON' on L2: the plan writes 4.27 m², the drawn outer line closes 3.20 m² (25 % off; more than 15 %); plan crop box [95.9, -49.86, 99.77, -46.06] (page metres) | kept the drawn outline (geometry > text) |
| c_016 | area_label_vs_computed | os_L0_balkon_16 | balcony 'BALKON' on L3: the plan writes 4.27 m², the drawn outer line closes 3.20 m² (25 % off; more than 15 %); plan crop box [95.9, -49.86, 99.77, -46.06] (page metres) | kept the drawn outline (geometry > text) |
| c_017 | dimension_vs_measured | w_L0_022 | real19.dwg: dimension text 14 vs measured 1.20 m (1066.7%) | kept measured geometry (DWG) |
| c_018 | dimension_vs_measured | w_L0_022 | real19.dwg: dimension text 15 vs measured 1.20 m (1150.0%) | kept measured geometry (DWG) |
| c_019 | dimension_vs_measured | w_L0_015 | real19.dwg: dimension text 16 vs measured 1.20 m (1233.3%) | kept measured geometry (DWG) |
| c_020 | dimension_vs_measured | w_L0_015 | real19.dwg: dimension text 17 vs measured 1.20 m (1316.7%) | kept measured geometry (DWG) |
| c_021 | symbol_type_disagreement | f_L0_008 | f_L0_008: sym_L0_004: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) stair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_022 | symbol_type_disagreement | f_L0_011 | f_L0_011: sym_L0_007: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) sofa | unresolved: the drawn footprint is kept as unknown, unverified |
| c_023 | symbol_type_disagreement | f_L0_012 | f_L0_012: sym_L0_xb5408383: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) kitchen_counter, pass 2 (zai-org/GLM-4.6V-Flash) fridge | unresolved: the drawn footprint is kept as unknown, unverified |
| c_024 | symbol_type_disagreement | f_L1_008 | f_L1_008: sym_L0_004: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) stair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_025 | symbol_type_disagreement | f_L1_011 | f_L1_011: sym_L0_007: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) sofa | unresolved: the drawn footprint is kept as unknown, unverified |
| c_026 | symbol_type_disagreement | f_L1_012 | f_L1_012: sym_L0_xb5408383: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) kitchen_counter, pass 2 (zai-org/GLM-4.6V-Flash) fridge | unresolved: the drawn footprint is kept as unknown, unverified |
| c_027 | symbol_type_disagreement | f_L2_008 | f_L2_008: sym_L0_004: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) stair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_028 | symbol_type_disagreement | f_L2_011 | f_L2_011: sym_L0_007: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) sofa | unresolved: the drawn footprint is kept as unknown, unverified |
| c_029 | symbol_type_disagreement | f_L2_012 | f_L2_012: sym_L0_xb5408383: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) kitchen_counter, pass 2 (zai-org/GLM-4.6V-Flash) fridge | unresolved: the drawn footprint is kept as unknown, unverified |
| c_030 | symbol_type_disagreement | f_L3_008 | f_L3_008: sym_L0_004: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) stair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_031 | symbol_type_disagreement | f_L3_011 | f_L3_011: sym_L0_007: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) sofa | unresolved: the drawn footprint is kept as unknown, unverified |
| c_032 | symbol_type_disagreement | f_L3_012 | f_L3_012: sym_L0_xb5408383: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) kitchen_counter, pass 2 (zai-org/GLM-4.6V-Flash) fridge | unresolved: the drawn footprint is kept as unknown, unverified |
| c_033 | other | r5 | sheets.json sc_001: the brief's plan_levels answer puts plan r5 at '2. Kat' (L2) in the house of block A, but the block evidence puts it in block B (block title on the plan) | the plan is not stacked into block A (a brief input is not truth); block B is listed for review (project_blocks), not built; the question N1b:block asks which block |
| c_034 | other | r3, r4, r5, r6 | sheets.json sc_002: the plans belong to 2 blocks (A, B) that the brief's plan_levels stack into one house; block A is built, r5 left out | block A built (block A has the most plans (2; block B 1)); the question N1b:block asks which block |

## Sheets

The sheets stage split every sheet into drawing regions and classified them before any wall was read. 6 regions (use: exterior 1, ignored 4, read 1). A region is read only when its class says it is a plan; everything else is ignored with its reason, never guessed.

Full analysis: [sheets_report.md](sheets_report.md).

Regions:

| region | file | class | decided by | status | level | variant | use |
|---|---|---|---|---|---|---|---|
| r1 | real19.dwg | site_plan | ai (0.95) | unverified | - | - | ignored (AI-only class: unverified, never read as a drawing (AI proposes, title and geometry decide)) |
| r2 | real19.dwg | site_plan | agent (0.90) | verified | - | - | exterior |
| r3 | real19.dwg | floor_plan | geometry (0.70) | verified | L0 | - | ignored (another block, not built: fits no block, it does not fit the built block A (its outline 21.97 x 14.46 m is 24 % off the nearest plan of block A (more than 10 %): it does not fit the stack); the typical floor of block A is repeated for its storey) |
| r4 | real19.dwg | floor_plan | geometry (0.70) | verified | L1 | - | ignored (repeats r6: the same block and a matching outline (one typical floor)) |
| r5 | real19.dwg | floor_plan | geometry (0.70) | verified | L2 | - | ignored (another block, not built (block B; block A is built: block A has the most plans (2; block B 1))) |
| r6 | real19.dwg | floor_plan | geometry (0.70) | verified | L0 | base | read |

Levels and their alternative plans (a variant group):

| level | label | kind | base region | alternatives |
|---|---|---|---|---|
| L0 | Zemin Kat | floor | r6 | - |
| L1 | 1. Normal Kat | floor | r6 | - |
| L2 | 2. Normal Kat | floor | r6 | - |
| L3 | 3. Normal Kat | floor | r6 | - |

Variants (the base building and one per alternative plan):

| variant | label | levels | regions |
|---|---|---|---|
| base | Base | L0, L1, L2, L3 | r6, r6, r6, r6 |

Strays (entities far from every drawing, ignored): 0.

Unit check (the drawing unit against the room-area labels, the level marks and the door widths):

| file | format | metres per unit | method | checks | conflict |
|---|---|---|---|---|---|
| real19.dwg | dwg | 0.01 | unit_check | area_labels None 0.00 (8); level_marks None - (0); door_widths cm 0.94 (16); wall_thickness None 0.49 (775); text_height None - (438); dimensions None 0.98 (161) | - |

Conflicts:

| id | kind | description | resolution |
|---|---|---|---|
| sc_001 | other | the brief's plan_levels answer puts plan r5 at '2. Kat' (L2) in the house of block A, but the block evidence puts it in block B (block title on the plan) | the plan is not stacked into block A (a brief input is not truth); block B is listed for review (project_blocks), not built; the question N1b:block asks which block |
| sc_002 | other | the plans belong to 2 blocks (A, B) that the brief's plan_levels stack into one house; block A is built, r5 left out | block A built (block A has the most plans (2; block B 1)); the question N1b:block asks which block |

Debug images (every region boxed and labelled with class, level and variant):

- [debug/real19_dwg_s1.jpg](debug/real19_dwg_s1.jpg)

Sheet warnings:

- real19.dwg: $INSUNITS 0 names no unit; the 161 dimension(s) print their lengths in mm or cm and door_widths, text_height agree on cm: cm used
- real19.dwg r1: class site_plan from the two AI passes only: unverified, not read
- real19.dwg r2: the AI passes disagree (floor_plan / site_plan): no class
- the reasoning reader's decisions were made on a reading of commit e750c4d0; this reading is of c69de682: each pinned region is matched by its box and title before it is applied
- real19.dwg r2: class other (none) -> site_plan by the reasoning reader (Claude Opus 5.5, round 7, from_documents): A cadastral map: parcel outlines with parcel numbers and street lines, with small copies of the two blocks; nothing of it is a storey.
- real19.dwg r3: plan without a level title: level 'Zemin Kat' from the user's brief (plan_levels)
- real19.dwg r4: plan without a level title: level '1. Kat' from the user's brief (plan_levels)
- real19.dwg r5: plan without a level title: level '2. Kat' from the user's brief (plan_levels)
- real19.dwg r6: plan without a level title: level '3. Kat' from the user's brief (plan_levels)
- real19.dwg r3: fits no block and does not fit the built block A (its outline 21.97 x 14.46 m is 24 % off the nearest plan of block A (more than 10 %): it does not fit the stack): left out, not stacked (L0 by the brief); the typical floor is repeated for it
- real19.dwg r5: the plan of block B (L2 by the brief) is another block, not built; block A is built (block A has the most plans (2; block B 1))
- block A: plan r4 (L1) repeats r6: one typical floor
- block A: r6 stands for L1, L2, L3: r4 repeats it (outlines fit within 0.15 m, 95 % inside); L2 has no plan of this block: the typical floor is repeated; L0 has no plan of this block (r3 fits no block): the typical floor is repeated (inferred)
- blocks: listed for review, not built: block B (plan(s) r5; table {'ground': 206.0, 'typical': 289.0}) is another building of the project, listed and not built: block A is built (block A has the most plans (2; block B 1)); the site plan's parcels are not matched to the blocks' outlines in this reading: no block is placed on its own parcel (a second block is built only where the site plan places it unambiguously)
- blocks: listed for review, not built: plan r3 matches no block of the area table: an unidentified block or an earlier design; it is left out, not stacked and not built (another block, not built: fits no block, it does not fit the built block A (its outline 21.97 x 14.46 m is 24 % off the nearest plan of block A (more than 10 %): it does not fit the stack); the typical floor of block A is repeated for its storey)
- blocks: the drawing holds 2 blocks (A, B); plans of different blocks are not stacked: block A is built by code (block A has the most plans (2; block B 1)), r5 (block B) not built; r3 undecided (kept); open point N1b:block
- storeys: the documents disagree on the storey count (plan_levels 4, type_default 5); plan_levels wins (trust order)
- storeys: 4 storeys from plan levels (the plans' levels (a brief input) of the built block stand for 4 storeys (the plans of the blocks that are not built do not count)); r6 stands for the storeys the documents do not draw: L0 Zemin Kat (inferred)
- sections: the reference plan r6 is drawn in a frame: the cut-axis check uses its building outline 17.76 x 14.90 m, not the frame 21.56 x 20.43 m
- heights assumed (no section drawing): ceiling 2.70 m, slab 0.20 m, floor to floor 3.00 m
- roof: the closed outline LWPOLYLINE:1228 around the top plan stands up to 4.63 m off the plan's walls (a roof's eaves at most about 1.5 m): no roof outline (R13: a sheet frame)
- site plan r2: no closed outline of the building's size (21.56 x 20.43 m) fits: not registered
- site plan r2: not registered onto the building (no outline of the building's size found): its plot, areas and trees are not used; labels listed
- no elevation drawn: facade materials and outside openings are not drawn (facade empty)

## Building

The whole building as it was read and built: every level stacked on one frame with its slabs, the roof over the top level, the facade and the site. Each height says whether a document gave it or it was assumed (never silently).

Levels:

| level | label | kind | floor level | ceiling height | variant | region |
|---|---|---|---|---|---|---|
| L0 | Zemin Kat | floor | 0,00 m (assumed_default) | 2,70 m (assumed_default) | base | r6 |
| L1 | 1. Normal Kat | floor | 3,00 m (assumed_default) | 2,70 m (assumed_default) | base | r6 |
| L2 | 2. Normal Kat | floor | 6,00 m (assumed_default) | 2,70 m (assumed_default) | base | r6 |
| L3 | 3. Normal Kat | floor | 9,00 m (assumed_default) | 2,70 m (assumed_default) | base | r6 |

Variants:

| variant | label | levels | rooms changed | outside changed |
|---|---|---|---|---|
| base | Base | L0, L1, L2, L3 | 0 | no |

Heights (drawn = read from a document; assumed = a default, listed again under Assumed values):

| item | value | state | from | note |
|---|---|---|---|---|
| L0 ceiling height | 2,70 m | assumed | assumed_default | - |
| L0 floor level | 0,00 m | assumed | assumed_default | - |
| L0 floor to floor | 3,00 m | assumed | assumed | no section drawing: 3.00 m (above the ceiling and slab: an assumed plenum) |
| L1 ceiling height | 2,70 m | assumed | assumed_default | - |
| L1 floor level | 3,00 m | assumed | assumed_default | - |
| L1 floor to floor | 3,00 m | assumed | assumed | no section drawing: 3.00 m (above the ceiling and slab: an assumed plenum) |
| L2 ceiling height | 2,70 m | assumed | assumed_default | - |
| L2 floor level | 6,00 m | assumed | assumed_default | - |
| L2 floor to floor | 3,00 m | assumed | assumed | no section drawing: 3.00 m (above the ceiling and slab: an assumed plenum) |
| L3 ceiling height | 2,70 m | assumed | assumed_default | - |
| L3 floor level | 9,00 m | assumed | assumed_default | - |
| L3 floor to floor | 3,00 m | assumed | assumed | no section drawing: 3.00 m (above the ceiling and slab: an assumed plenum) |
| sl_L0 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L1 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L2 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L3 thickness | 0,20 m | assumed | assumed_default | - |
| roof overhang | 0,50 m | assumed | assumed | the tr convention (roof_default_by_region): eaves overhang |

Slabs:

| slab | carries level | top | thickness | from | stair voids | variants | status |
|---|---|---|---|---|---|---|---|
| sl_L0 | L0 | 0,00 m | 0,20 m | assumed_default | 0 | all | assumed |
| sl_L1 | L1 | 3,00 m | 0,20 m | assumed_default | 2 | all | assumed |
| sl_L2 | L2 | 6,00 m | 0,20 m | assumed_default | 2 | all | assumed |
| sl_L3 | L3 | 9,00 m | 0,20 m | assumed_default | 1 | all | assumed |

Roof:

- type hip (assumed)
- over level L3
- overhang 0,50 m (assumed)
- pitch 16.7 deg (assumed)
- 0 planes, 0 opening(s)
- covering not drawn (outside look: see Exterior views)

Assumed for the roof: no roof evidence: the tr convention (hip roof, 30 %, 0.5 m overhang, clay_tiles); height, outline and thickness assumed.

Facade:

No facade face or elevation drawn: the outside look is resolved from the brief, the style or the defaults (see Exterior views).

Site:

- plot not drawn
- 0 paving area(s), 0 grass, 0 parking built
- 0 boundary wall(s), 0 decor item(s) built
- 20 labelled area(s), 20 recorded only (label, not built)
- ground levels: all -0,15 m (assumed)
- terrain flat, 0 light well(s)

Levels and ground (Milestone 12):

- 0 level mark(s) read (none); 0 mark symbol(s) taken out of the furniture
- ground from: D3a; terrain flat
- plinth top 0,00 m (inferred)

| Door | Threshold | Ground | Rise | Solution | Main |
|---|---|---|---|---|---|
| d_L0_004 | 0,00 m | -0,15 m | 0,15 m | steps (1 x 0.150 m) | yes |

Inferred (listed, CLAUDE.md evidence rules):

- site.ground: D3a: no ground drawn: 0.15 m under L0
- outdoor space os_L0_balkon_6: balcony 'BALKON' on L1: 3.20 m² (stated 4.27 m²), strokes; floor +3.00 m (the floor of L1 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_7: balcony 'BALKON' on L1: 2.67 m², strokes; floor +3.00 m (the floor of L1 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_8: balcony 'BALKON' on L1: 2.39 m² (stated 2.40 m²), strokes; floor +3.00 m (the floor of L1 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_9: balcony 'BALKON' on L1: 2.20 m² (stated 2.21 m²), strokes; floor +3.00 m (the floor of L1 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_10: balcony 'BALKON' on L1: 3.11 m² (stated 3.12 m²), strokes; floor +3.00 m (the floor of L1 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_11: balcony 'BALKON' on L2: 3.20 m² (stated 4.27 m²), strokes; floor +6.00 m (the floor of L2 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_12: balcony 'BALKON' on L2: 2.67 m², strokes; floor +6.00 m (the floor of L2 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_13: balcony 'BALKON' on L2: 2.39 m² (stated 2.40 m²), strokes; floor +6.00 m (the floor of L2 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_14: balcony 'BALKON' on L2: 2.20 m² (stated 2.21 m²), strokes; floor +6.00 m (the floor of L2 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_15: balcony 'BALKON' on L2: 3.11 m² (stated 3.12 m²), strokes; floor +6.00 m (the floor of L2 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_16: balcony 'BALKON' on L3: 3.20 m² (stated 4.27 m²), strokes; floor +9.00 m (the floor of L3 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_17: balcony 'BALKON' on L3: 2.67 m², strokes; floor +9.00 m (the floor of L3 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_18: balcony 'BALKON' on L3: 2.39 m² (stated 2.40 m²), strokes; floor +9.00 m (the floor of L3 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_19: balcony 'BALKON' on L3: 2.20 m² (stated 2.21 m²), strokes; floor +9.00 m (the floor of L3 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_20: balcony 'BALKON' on L3: 3.11 m² (stated 3.12 m²), strokes; floor +9.00 m (the floor of L3 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- site.plinth: no SB. mark: the plinth up to the ground floor
- L0 cantilevered balconies: the footprint (OTURUM 172 M2: 172 m2) is smaller than the typical floor (NORMAL 253 M2: 253 m2): the typical floor's balconies are left off the inferred ground floor (inferred)

Flagged: step and ramp numbers: secondary sources on TS 9111 (docs/milestone12.md §3.7).

## AI completion of furnished rooms (Feature 1)

Mode `furnished_rooms: complete` (assumed: furnished_rooms, furnished_rooms_keep, furnished_rooms_keep_size, render.twin_rooms). Drawn pieces keep their anchor (+-5 cm) and front (+-1 deg); the AI may change a piece's type (within the room type's types), size, height and look (it stays `from_documents`, `modified_by_ai`, with the drawn type and size recorded) and add the pieces the room type misses (`added_by_ai`, never a second main piece). Fixed equipment never changes. A change needs both AI passes.

0 change(s) applied, 26 piece(s) added, 3 wall cabinet run(s).

### Merdiven (r_L0_oda_3, stair): skipped (stair room: never furnished by AI)

No change, no addition.

### Asansör (r_L0_asansor, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Mutfak (r_L0_mutfak_2, kitchen): completed (nothing missing: the drawn groups are complete; partner r_L0_mutfak (twin) not used: r_L0_mutfak has no drawn furniture; completed itself)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_007, f_L0_013

### Mutfak (r_L0_mutfak_3, kitchen): completed

- added f_L0_040: stove 0.60 x 0.69 (confidence -, rule)
- added f_L0_041: fridge 0.60 x 0.69 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_004, f_L0_009, f_L0_010

### Mutfak (r_L1_mutfak, kitchen): completed

- added f_L1_066: table_dining 0.80 x 0.70 (confidence -, rule)
- added f_L1_067: chair 0.45 x 0.45 (confidence -, rule)
- added f_L1_068: chair 0.45 x 0.45 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_006, f_L1_012

### Merdiven (r_L1_oda_3, stair): skipped (stair room: never furnished by AI)

No change, no addition.

### Asansör (r_L1_asansor, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Mutfak (r_L1_mutfak_2, kitchen): mirrored (decisions of r_L1_mutfak (twin), not asked again)

- added f_L1_072: table_dining 0.80 x 0.70 (confidence -, rule, mirrored from f_L1_066)
- added f_L1_073: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_067)
- added f_L1_074: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_068)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_007, f_L1_013

### Mutfak (r_L1_mutfak_3, kitchen): completed

- added f_L1_069: stove 0.60 x 0.69 (confidence -, rule)
- added f_L1_070: fridge 0.60 x 0.62 (confidence -, rule)
- 1 wall cabinet run(s) over the drawn counter
- not placed dining: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_004, f_L1_009, f_L1_010

### Mutfak (r_L2_mutfak, kitchen): copied (decisions of r_L1_mutfak (same_as), not asked again)

- added f_L2_066: table_dining 0.80 x 0.70 (confidence -, rule, mirrored from f_L1_066)
- added f_L2_067: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_067)
- added f_L2_068: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_068)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_006, f_L2_012

### Merdiven (r_L2_oda_3, stair): skipped (stair room: never furnished by AI)

No change, no addition.

### Asansör (r_L2_asansor, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Mutfak (r_L2_mutfak_2, kitchen): copied (decisions of r_L1_mutfak_2 (same_as), not asked again)

- added f_L2_069: table_dining 0.80 x 0.70 (confidence -, rule, mirrored from f_L1_072)
- added f_L2_070: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_073)
- added f_L2_071: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_074)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_007, f_L2_013

### Mutfak (r_L2_mutfak_3, kitchen): copied (decisions of r_L1_mutfak_3 (same_as), not asked again)

- added f_L2_072: stove 0.60 x 0.69 (confidence -, rule, mirrored from f_L1_069)
- added f_L2_073: fridge 0.60 x 0.62 (confidence -, rule, mirrored from f_L1_070)
- 1 wall cabinet run(s) over the drawn counter
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_004, f_L2_009, f_L2_010

### Mutfak (r_L3_mutfak, kitchen): copied (decisions of r_L1_mutfak (same_as), not asked again)

- added f_L3_066: table_dining 0.80 x 0.70 (confidence -, rule, mirrored from f_L1_066)
- added f_L3_067: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_067)
- added f_L3_068: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_068)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_006, f_L3_012

### Merdiven (r_L3_oda_3, stair): skipped (stair room: never furnished by AI)

No change, no addition.

### Asansör (r_L3_asansor, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Mutfak (r_L3_mutfak_2, kitchen): copied (decisions of r_L1_mutfak_2 (same_as), not asked again)

- added f_L3_069: table_dining 0.80 x 0.70 (confidence -, rule, mirrored from f_L1_072)
- added f_L3_070: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_073)
- added f_L3_071: chair 0.45 x 0.45 (confidence -, rule, mirrored from f_L1_074)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_007, f_L3_013

### Mutfak (r_L3_mutfak_3, kitchen): copied (decisions of r_L1_mutfak_3 (same_as), not asked again)

- added f_L3_072: stove 0.60 x 0.69 (confidence -, rule, mirrored from f_L1_069)
- added f_L3_073: fridge 0.60 x 0.62 (confidence -, rule, mirrored from f_L1_070)
- 1 wall cabinet run(s) over the drawn counter
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_004, f_L3_009, f_L3_010

## Exterior views

5 of 5 exterior view(s) of variant `base` rendered; 1 dropped (no camera place worked).

- contact sheet of `base`: [contact_exterior_base.jpg](contact_exterior_base.jpg)

Gate for the exterior polish: **not_validated** (exterior views stay the Cycles render): gate/gate_calibration.json missing: gate calibrate did not run or failed.

Views:

| view | kind | sides | region | final | roof | facade counts (advisory) | review |
|---|---|---|---|---|---|---|---|
| ext_1 | corner | left, front | - | cycles (gate_validation) | - | - | no |
| ext_2 | corner | right, front | - | cycles (gate_validation) | - | - | no |
| ext_4 | corner | left, back | - | cycles (gate_validation) | - | - | no |
| ext_5 | aerial | left, back | - | cycles (gate_validation) | - | - | no |
| ext_6 | frontal | right | - | cycles (gate_validation) | - | - | no |

Dropped views:

| view | kind | sides | reason |
|---|---|---|---|
| ext_3 | corner | right, back | no sunlit view for this slot: its default view (corner 3 A 30 degrees) mostly in shade at every hour tried (the best, 09:00, lights 26% of its building; at least 50% is a sunlit view); no other sunlit view looks along a different line, and 0 shaded corner view(s) are allowed (only where one shows a facade no sunlit view shows); the best of the slot's 4 candidate place(s): corner 3 B 15 degrees at 17:00 solar time, 42% of its building sunlit (17 hour(s) measured there, none reaches 50%) |

Outside looks (documents > brief > style > fallback; assumed ones are also listed under Assumed values):

| slot | material | colour | source | assumed | reason |
|---|---|---|---|---|---|
| facade | render | off white | fallback | yes | facade scheme (modern): render in off white (no drawing, brief or style names the facade) |
| roof | clay_tiles | - | inferred | yes | roof.covering_default: clay_tiles inferred (f1_roof_cover: no drawing, brief or style names the roof covering) |
| window_frame | aluminium_anthracite | - | style | no | style profile exterior.window_frame |
| door | wood_oak_light | - | fallback | yes | style profile exterior.door (assumed) |
| paving | paving | grey | fallback | yes | style profile exterior.paving (assumed) |
| garden | grass | - | fallback | yes | style profile exterior.garden (assumed) |
| sill | stone | - | build | yes | exterior sill not drawn |
| light_well | concrete | - | build | yes | light well: concrete (not drawn) |
| railing | steel_brushed | - | build | yes | railing not drawn: steel rail and glass panel |
| soffit | soffit | - | build | yes | roof soffit: painted (not drawn) |
| bark | bark | - | build | yes | parametric tree |
| foliage | foliage | - | build | yes | parametric tree |
| ground | soil | - | build | yes | neutral ground (brief site: ground) |
| plot_wall | render | off white | build | yes | plot wall finish not drawn: the facade's look |

Elevation check (window and door counts and positions per facade, building JSON against the drawn elevation; built eaves and ridge against the section; deterministic):

Not run (no check manifest of this run).

## Units

Project unit system: **metric**.

| document | unit system | source kind |
|---|---|---|
| real19.dwg | metric | dxf |

## Recognition (AI typing and raster labels)

Furniture type methods: ai_two_pass 8, block_name 18, none 3, rule 8. Recognition questions: 7; answer files: answers_glm-4.6v-flash.json, answers_qwen3-vl-8b.json. A type counts only when both passes agree and the drawn footprint fits the type's size range; otherwise the piece stays `unknown` and `unverified` with both answers, unless code types it afterwards (a twin, a group member, the size inference: the `agreed` column names the method).

AI-typed pieces:

| piece | room | type | agreed | status | built | answers |
|---|---|---|---|---|---|---|
| f_L0_009 | r_L0_mutfak_3 | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front right 0.90 |
| f_L0_013 | r_L0_mutfak_2 | fridge | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: fridge, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: fridge, front top 0.90 |
| f_L1_009 | r_L1_mutfak_3 | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front right 0.90 |
| f_L1_012 | r_L1_mutfak | fridge | no (typed by none) | unverified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front bottom 0.95; pass 2 zai-org/GLM-4.6V-Flash: fridge, front right 0.90 |
| f_L1_013 | r_L1_mutfak_2 | fridge | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: fridge, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: fridge, front top 0.90 |
| f_L2_009 | r_L2_mutfak_3 | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front right 0.90 |
| f_L2_012 | r_L2_mutfak | fridge | no (typed by none) | unverified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front bottom 0.95; pass 2 zai-org/GLM-4.6V-Flash: fridge, front right 0.90 |
| f_L2_013 | r_L2_mutfak_2 | fridge | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: fridge, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: fridge, front top 0.90 |
| f_L3_009 | r_L3_mutfak_3 | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front right 0.90 |
| f_L3_012 | r_L3_mutfak | fridge | no (typed by none) | unverified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front bottom 0.95; pass 2 zai-org/GLM-4.6V-Flash: fridge, front right 0.90 |
| f_L3_013 | r_L3_mutfak_2 | fridge | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: fridge, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: fridge, front top 0.90 |

## Site

The plot, paving, grass, parking and boundary walls marked built are built in the 3D scene and show in the exterior views; an area that is only a label (not built) is recorded, not built.

| id | what | detail |
|---|---|---|
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_2 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_3 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_4 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_5 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_6 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_7 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_8 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_9 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_10 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_11 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_12 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_13 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_14 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_15 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_16 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_17 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_18 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_19 (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_20 (inferred) |

## Separators

Virtual lines that split an open-plan face where two room names share it (no geometry is built; the pipeline's report.md lists the candidates it dropped):

| id | level | length | status | reason |
|---|---|---|---|---|
| o_r_L0_oda_3_hall | L0 | 2,60 m | verified | virtual separator (2.60 m): the stair core's stair and the shared hall in front of it, open (no wall drawn) |
| o_r_L1_oda_3_hall | L1 | 2,60 m | verified | virtual separator (2.60 m): the stair core's stair and the shared hall in front of it, open (no wall drawn) |
| o_r_L2_oda_3_hall | L2 | 2,60 m | verified | virtual separator (2.60 m): the stair core's stair and the shared hall in front of it, open (no wall drawn) |
| o_r_L3_oda_3_hall | L3 | 2,60 m | verified | virtual separator (2.60 m): the stair core's stair and the shared hall in front of it, open (no wall drawn) |

## Assumed values

- style exterior facade render in warm white, roof concrete_tiles in anthracite, door as inside (wood_oak_light), paving paving in grey, garden grass from style.exterior_fallback of wenart/defaults.yaml (no word for them in the brief)
- brief empty_rooms: ai (default, not in brief.yaml)
- brief decor: True (default, not in brief.yaml)
- brief polish: True (default, not in brief.yaml)
- brief style_photos: [] (default, not in brief.yaml)
- brief ceiling_height: 2.7 (default, not in brief.yaml)
- brief slab_thickness: 0.2 (default, not in brief.yaml)
- brief furnished_rooms: complete (default, not in brief.yaml)
- brief furnished_rooms_keep: [] (default, not in brief.yaml)
- brief furnished_rooms_keep_size: False (default, not in brief.yaml)
- brief media_wall: True (default, not in brief.yaml)
- brief tv_in_bedroom: master (default, not in brief.yaml)
- brief room_fill: True (default, not in brief.yaml)
- brief variants: all (default, not in brief.yaml)
- brief failed_levels: build_marked (default, not in brief.yaml)
- brief wall_parts: [] (default, not in brief.yaml)
- brief site: full (default, not in brief.yaml)
- brief exterior.facade:  (default, not in brief.yaml)
- brief exterior.roof:  (default, not in brief.yaml)
- brief exterior.window_frame:  (default, not in brief.yaml)
- brief exterior.door:  (default, not in brief.yaml)
- brief exterior.paving:  (default, not in brief.yaml)
- brief exterior.garden:  (default, not in brief.yaml)
- brief render.views_per_room: 3 (default, not in brief.yaml)
- brief render.resolution: [1920, 1080] (default, not in brief.yaml)
- brief render.samples: 256 (default, not in brief.yaml)
- brief render.lens_mm: auto (default, not in brief.yaml)
- brief render.exterior_views: True (default, not in brief.yaml)
- brief render.twin_rooms: one (default, not in brief.yaml)
- brief markers_in_final: False (default, not in brief.yaml)
- brief roof_terraces: auto (default, not in brief.yaml)
- brief roof_default: auto (default, not in brief.yaml)
- brief site_options.front_court: auto (default, not in brief.yaml)
- brief levels.ground_rise: 0.15 (default, not in brief.yaml)
- brief levels.accessible_entrance: False (default, not in brief.yaml)
- L0: ceiling height 2,70 m (assumed_default)
- L1: level '1. Normal Kat' assumed (no level title on the page)
- L1: ceiling height 2,70 m (assumed_default)
- L2: level '2. Normal Kat' assumed (no level title on the page)
- L2: ceiling height 2,70 m (assumed_default)
- L3: level '3. Normal Kat' assumed (no level title on the page)
- L3: ceiling height 2,70 m (assumed_default)
- door height 2,20 m: 15 opening(s) (d_L1_003, d_L1_004, d_L1_005, d_L1_006, d_L1_007, d_L2_003 ...)
- door height 2,40 m: 1 opening(s) (d_L0_004)
- window height 0,60 m: 7 opening(s) (win_L0_001, win_L1_001, win_L1_002, win_L2_001, win_L2_002, win_L3_001 ...)
- window height 1,20 m: 4 opening(s) (win_L0_003, win_L1_003, win_L2_003, win_L3_003)
- window height 2,25 m: 37 opening(s) (win_L0_002, win_L0_004, win_L0_005, win_L0_006, win_L0_007, win_L0_008 ...)
- window sill height 0,20 m: 37 opening(s) (win_L0_002, win_L0_004, win_L0_005, win_L0_006, win_L0_007, win_L0_008 ...)
- window sill height 1,00 m: 4 opening(s) (win_L0_003, win_L1_003, win_L2_003, win_L3_003)
- window sill height 1,60 m: 7 opening(s) (win_L0_001, win_L1_001, win_L1_002, win_L2_001, win_L2_002, win_L3_001 ...)
- f_L0_005 (stair): void assumed (the plan of L1 draws the same stair (f_L1_005) with its landing at the north end: the half landing is there, 1.04 m deep)
- f_L0_005 (stair): riser 0,17 m (documented: the stair formula '(17X17.50Rh=290/27)')
- f_L1_005 (stair): void assumed (the plan of L2 draws the same stair (f_L2_005) with its landing at the north end: the half landing is there, 1.04 m deep)
- f_L1_005 (stair): riser 0,17 m (documented: the stair formula '(17X17.50Rh=290/27)')
- f_L2_005 (stair): void assumed (the plan of L2 draws the same stair (f_L2_005) with its landing at the north end: the half landing is there, 1.04 m deep)
- f_L2_005 (stair): riser 0,17 m (documented: the stair formula '(17X17.50Rh=290/27)')
- f_L3_005 (stair): void assumed (the plan of L2 draws the same stair (f_L2_005) with its landing at the north end: the half landing is there, 1.04 m deep)
- f_L3_005 (stair): riser 0,17 m (documented: the stair formula '(17X17.50Rh=290/27)')
- L0 floor level: 0,00 m (assumed_default)
- L0 floor to floor: 3,00 m (assumed; no section drawing: 3.00 m (above the ceiling and slab: an assumed plenum))
- L1 floor level: 3,00 m (assumed_default)
- L1 floor to floor: 3,00 m (assumed; no section drawing: 3.00 m (above the ceiling and slab: an assumed plenum))
- L2 floor level: 6,00 m (assumed_default)
- L2 floor to floor: 3,00 m (assumed; no section drawing: 3.00 m (above the ceiling and slab: an assumed plenum))
- L3 floor level: 9,00 m (assumed_default)
- L3 floor to floor: 3,00 m (assumed; no section drawing: 3.00 m (above the ceiling and slab: an assumed plenum))
- sl_L0 thickness: 0,20 m (assumed_default)
- sl_L1 thickness: 0,20 m (assumed_default)
- sl_L2 thickness: 0,20 m (assumed_default)
- sl_L3 thickness: 0,20 m (assumed_default)
- roof overhang: 0,50 m (assumed; the tr convention (roof_default_by_region): eaves overhang)
- roof: no roof evidence: the tr convention (hip roof, 30 %, 0.5 m overhang, clay_tiles); height, outline and thickness assumed assumed
- roof covering: not drawn (the outside look decides, see below)
- outside look facade: render in off white (fallback: facade scheme (modern): render in off white (no drawing, brief or style names the facade))
- outside look roof: clay_tiles (inferred: roof.covering_default: clay_tiles inferred (f1_roof_cover: no drawing, brief or style names the roof covering))
- outside look door: wood_oak_light (fallback: style profile exterior.door (assumed))
- outside look paving: paving in grey (fallback: style profile exterior.paving (assumed))
- outside look garden: grass (fallback: style profile exterior.garden (assumed))
- outside look sill: stone (build: exterior sill not drawn)
- outside look light_well: concrete (build: light well: concrete (not drawn))
- outside look railing: steel_brushed (build: railing not drawn: steel rail and glass panel)
- outside look soffit: soffit (build: roof soffit: painted (not drawn))
- outside look bark: bark (build: parametric tree)
- outside look foliage: foliage (build: parametric tree)
- outside look ground: soil (build: neutral ground (brief site: ground))
- outside look plot_wall: render in off white (build: plot wall finish not drawn: the facade's look)

Scene (build) assumptions:

| field | objects | reason | e.g. |
|---|---|---|---|
| area_light | 1 | r_L0_antre: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_antre |
| area_light | 1 | r_L0_antre_2: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_antre_2 |
| area_light | 1 | r_L0_antre_3: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_antre_3 |
| area_light | 1 | r_L0_asansor: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L0_asansor |
| area_light | 1 | r_L0_banyo_wc: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_banyo_wc |
| area_light | 1 | r_L0_banyo_wc_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_banyo_wc_2 |
| area_light | 1 | r_L0_mutfak: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_mutfak |
| area_light | 1 | r_L0_oda_3: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_oda_3 |
| area_light | 1 | r_L0_oda_3_hall: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_oda_3_hall |
| area_light | 1 | r_L1_antre: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_antre |
| area_light | 1 | r_L1_antre_2: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_antre_2 |
| area_light | 1 | r_L1_antre_3: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_antre_3 |
| area_light | 1 | r_L1_asansor: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L1_asansor |
| area_light | 1 | r_L1_banyo_wc: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_banyo_wc |
| area_light | 1 | r_L1_banyo_wc_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_banyo_wc_2 |
| area_light | 1 | r_L1_mutfak: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_mutfak |
| area_light | 1 | r_L1_mutfak_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_mutfak_2 |
| area_light | 1 | r_L1_oda_3: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_oda_3 |
| area_light | 1 | r_L1_oda_3_hall: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_oda_3_hall |
| area_light | 1 | r_L2_antre: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_antre |
| area_light | 1 | r_L2_antre_2: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_antre_2 |
| area_light | 1 | r_L2_antre_3: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_antre_3 |
| area_light | 1 | r_L2_asansor: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L2_asansor |
| area_light | 1 | r_L2_banyo_wc: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_banyo_wc |
| area_light | 1 | r_L2_banyo_wc_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_banyo_wc_2 |
| area_light | 1 | r_L2_mutfak: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_mutfak |
| area_light | 1 | r_L2_mutfak_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_mutfak_2 |
| area_light | 1 | r_L2_oda_3: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_oda_3 |
| area_light | 1 | r_L2_oda_3_hall: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_oda_3_hall |
| area_light | 1 | r_L3_antre: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_antre |
| area_light | 1 | r_L3_antre_2: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_antre_2 |
| area_light | 1 | r_L3_antre_3: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_antre_3 |
| area_light | 1 | r_L3_asansor: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L3_asansor |
| area_light | 1 | r_L3_banyo_wc: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_banyo_wc |
| area_light | 1 | r_L3_banyo_wc_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_banyo_wc_2 |
| area_light | 1 | r_L3_mutfak: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_mutfak |
| area_light | 1 | r_L3_mutfak_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_mutfak_2 |
| area_light | 1 | r_L3_oda_3: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_oda_3 |
| area_light | 1 | r_L3_oda_3_hall: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_oda_3_hall |
| azimuth_deg | 1 | no north arrow: the sun 45 degrees off the main (+x) facade, so the views of it show light and shadows (docs/milestone11.md §4.1 X7; was 210) | sun |
| balustrade | 3 | one continuous balustrade per open side with newels at its turns (not drawn: assumed; modern: plate structure, glass panels under a steel handrail, steel strings (glass channel language of the house)) | furn_f_L0_005, furn_f_L1_005, furn_f_L2_005 |
| bed_front | 13 | a planting bed along the house's facade, 0.8 m deep, clear of its doors, light wells and paved strips (UL248, UL249; inferred) | landscape_bed_facade_13_1, landscape_bed_facade_25_1, landscape_bed_facade_38_1 |
| boundary | 1 | no site plan: a low hedge on the inferred plot boundary (inferred) | site |
| ceiling_height | 4 | building JSON: assumed_default | level_L0, level_L1, level_L2 |
| chimney | 1 | inferred chimney (modern family: a modern pitched-roof house keeps a fireplace or a stove in its living room); no fireplace or flue drawn; over the fireplace wall w_L1_040 of the living room r_L1_salon_2 (a solid inner wall stretch of 5.3 m with no door or window); top 14.60 m: 0.6 m over the roof within 3 m (its highest point there 13.96 m) and 0.9 m over where it leaves the roof (13.10 m), the 3-2-10 rule of thumb | chimney_1 |
| climate | 1 | the drawing's language (tr): the climate most of its houses stand in (a guess) (inferred; the species of trees and hedges follow it): antre, banyo, merdiven, mutfak | site |
| context | 1 | no context drawn: 216 trees of the mediterranean climate (olive 70, stone_pine 70, cypress 42, plane 34; species inferred) in groups around the site, 65-438 m from the building's centre (the exterior cameras stand within 65 m), with open fields between them so the horizon stays in view (inferred context); far tree line 393 m out (6 x the cameras' 65 m, inside 90% of the haze reach), trees 12-20 m (never under the old 12-20 m, never over 30 m; at least 1.4 deg tall from the centre where the cap allows: they break the horizon line) | site |
| door | 1 | style profile exterior.door (assumed) | exterior |
| door_frame | 3 | every door is framed (UL122): ours (the parametric door's frame round a bare leaf); architrave on the indoor face(s) [-1] | d_L1_006, d_L2_006, d_L3_006 |
| door_frame | 12 | every door is framed (UL122): ours (the parametric door's frame round a bare leaf); architrave on the indoor face(s) [1] | d_L1_003, d_L1_004, d_L1_005 |
| door_frame | 1 | every door is framed (UL122): the model's own frame; architrave on the indoor face(s) [1] | d_L0_004 |
| door_handles | 8 | design detail of the documented entrance door (black handles on both faces and 3 hinges); not in the documents | d_L0_001_handle, d_L0_002_handle, d_L1_001_handle |
| door_handles | 4 | design detail of the documented sliding door (black rail and handle); not in the documents | d_r_L0_asansor_lift_handle, d_r_L1_asansor_lift_handle, d_r_L2_asansor_lift_handle |
| door_product | 8 | design detail of the documented door (the style family's door: door entrance (drawn operation swing; the architect's entrance door (flat_entrance (UL316)); an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | d_L0_001, d_L0_002, d_L1_001 |
| door_side | 4 | sliding door: rooms on both sides or none and no swing_side; hung on the wall's right face | d_r_L0_asansor_lift, d_r_L1_asansor_lift, d_r_L2_asansor_lift |
| door_size | 1 | D5 door sizes by role and family (entrance door, modern style): a pivot entrance door: 2.40 m high | d_L0_004 |
| eaves_height | 1 | no eaves height, knee wall or ridge height drawn: the eaves of a full storey (L3 is no attic): its floor 9.00 + ceiling 2.70 + slab 0.20 m | roof |
| fabric | 3 | style profile has no textiles slot; default fabric for sofas and chairs | furniture, furniture, furniture |
| facade | 1 | facade scheme (modern): render in off white (no drawing, brief or style names the facade) | exterior |
| facade_scheme | 1 | facade scheme (modern): stone_wall_ledgestone on L0 (not drawn): the street storey and the storeys below take the base cladding | L0 |
| facade_scheme | 1 | facade scheme (modern): wood_cladding framing the main entrance d_L0_004 (3.2 m wide; not drawn) | w_L0_059 |
| facade_upper_storey | 1 | the top storey L3 repeats the plan of L2 (overlap 100%, no set-back of 0.30 m): not its own volume, it keeps the facade finish of the storeys below instead of wood_cladding | L3 |
| fascia_material | 1 | pitched roof: the eaves and verge edges are a fascia board in the gutter's aluminium_anthracite (not drawn; the roof covering stretched over a 0.2 m edge read as a paper-thin sheet) | roof |
| feature_wall | 1 | fluted panel 2.51 m wide on accent wall of r_L0_oda_2: the longest wall without a window (2.51 m along the room); the room's scheme panel:pale dusty blue (assumed: the modern style's accent colour pale dusty blue (the brief names no accent wall)): the room's scheme panel:pale dusty blue: the modern family's fluted panel (UL106) | feature_wall_r_L0_oda_2 |
| feature_wall | 1 | headboard panel 2.40 m wide on accent wall of r_L0_oda_5: the longest wall without a window (2.40 m along the room) (the room's scheme limewash:warm greige: a limewash texture all round (R34)): the room's scheme limewash:warm greige: a timber headboard panel wider than the bed, a ledge on top (R32) | feature_wall_r_L0_oda_5 |
| feature_wall | 1 | headboard panel 2.70 m wide on accent wall of r_L1_oda: the longest wall without a window (4.05 m along the room) (the room's scheme limewash:pale taupe: a limewash texture all round (R34)): the room's scheme limewash:pale taupe: a timber headboard panel wider than the bed, a ledge on top (R32) | feature_wall_r_L1_oda |
| feature_wall | 1 | headboard panel 2.70 m wide on accent wall of r_L2_oda: the longest wall without a window (4.05 m along the room) (the room's scheme limewash:pale taupe: a limewash texture all round (R34)): the room's scheme limewash:pale taupe: a timber headboard panel wider than the bed, a ledge on top (R32) | feature_wall_r_L2_oda |
| feature_wall | 1 | headboard panel 2.70 m wide on accent wall of r_L3_oda: the longest wall without a window (4.05 m along the room) (the room's scheme limewash:pale taupe: a limewash texture all round (R34)): the room's scheme limewash:pale taupe: a timber headboard panel wider than the bed, a ledge on top (R32) | feature_wall_r_L3_oda |
| feature_wall | 1 | slats 2.55 m wide on accent wall of r_L0_oda: the longest wall without a window (2.55 m along the room); the room's scheme slats:pale dusty blue (assumed: the modern style's accent colour pale dusty blue (the brief names no accent wall)): the room's scheme slats:pale dusty blue: full-height vertical wood slats over the whole free stretch (R13) | feature_wall_r_L0_oda |
| floor | 5 | a common area (shared hall, UL305, UL316): polished light grey marble, a lobby's floor | r_L0_mutfak_floor, r_L0_oda_3_hall_floor, r_L1_oda_3_hall_floor |
| floor | 11 | large glossy porcelain tiles: the modern family's kitchen floor (K11) | r_L0_mutfak_2_floor, r_L0_mutfak_3_floor, r_L1_mutfak_floor |
| floor_pattern | 36 | assumed: the modern style lays its wood_oak_light floor in herringbone (designer value, UL106) | r_L0_salon_floor, r_L0_oda_floor, r_L0_oda_2_floor |
| forecourt | 1 | no site plan: a 3.2 m paved forecourt from the main entrance d_L0_004 to the plot's edge, where the street comes (lesson UL252, inferred) | site |
| furnishing | 1 | L0 has other rooms than its typical floor L1 (21 rooms against 22, or other names or areas; 3 of 4 floors of its group alike): furnished on its own, not as a copy (G3, item 4) | level_L0 |
| furnishing | 1 | L2 is a copy of the typical floor L1 (typical_of): furnished as L1 (10 pieces for the 10 placed on it, 0 decor items for 0; one flat design per typical floor, the copies built as linked duplicates) | level_L2 |
| furnishing | 1 | L3 is a copy of the typical floor L1 (typical_of): furnished as L1 (10 pieces for the 10 placed on it, 0 decor items for 0; one flat design per typical floor, the copies built as linked duplicates) | level_L3 |
| garden | 1 | style profile exterior.garden (assumed) | exterior |
| ground:all | 1 | D3a: nothing about the ground is drawn: the ground floor stands 0.15 m above it (one inferred step) | site |
| handrail | 3 | design detail on every stair side not against a wall; not in the documents | furn_f_L0_005, furn_f_L1_005, furn_f_L2_005 |
| hedge | 5 | no site plan: a low hedge on the inferred plot boundary (inferred) | boundary_hedge_01, boundary_hedge_02, boundary_hedge_03 |
| height | 16 | door height listed as assumed in the building JSON | d_L0_004, d_L1_003, d_L1_004 |
| height | 5 | no height in the JSON; type height for fridge | furn_f_L0_013, furn_f_L1_012, furn_f_L1_013 |
| height | 6 | no height in the JSON; type height for kitchen_counter | furn_f_L0_009, furn_f_L0_010, furn_f_L1_009 |
| height | 5 | no height in the JSON; type height for sink_kitchen | furn_f_L0_003, furn_f_L1_002, furn_f_L1_003 |
| height | 5 | no height in the JSON; type height for stove | furn_f_L0_007, furn_f_L1_006, furn_f_L1_007 |
| height | 48 | window height listed as assumed in the building JSON | win_L0_001, win_L0_002, win_L0_003 |
| kit:canopy | 1 | entrance canopy over the entrance door: a slim anthracite metal canopy with a deeper front fascia as its drip edge (the door is drawn; the canopy is not) (inferred) | facade |
| kit:canopy_rod | 1 | the entrance canopy's two tie rods to wall plates above it (not drawn) (inferred) | facade |
| kit:canopy_soffit | 1 | the entrance canopy's wood soffit (not drawn) (inferred) | facade |
| kit:guard_glass | 1 | glass guard in front of an opening over a drop with no balcony (not drawn) (inferred) | facade |
| kit:gutter | 1 | gutter along the eaves (a pitched roof is drawn; the gutter is not) (inferred) | facade |
| kit:railing | 1 | guard's metal (rails, posts, bars or a glass channel) in front of an opening over a drop with no balcony (not drawn) (inferred) | facade |
| kit:reveal | 1 | window reveal frame at the outer face (modern family; not drawn) (inferred); finish aluminium_anthracite: window reveal in the style's window frame finish (aluminium_anthracite): the lip of the frame, not a fixed white (looks round L4) | facade |
| kit:wall_light | 1 | wall light beside the entrance door (not drawn) (inferred) | facade |
| lawn_edge | 1 | a clean steel edge where a bed meets the lawn (117 pieces; UL248, UL249; inferred) | landscape_lawn_edges |
| leaf_state | 15 | an outside or terrace door stays closed (an open one reads as a mistake) | d_L1_003, d_L1_004, d_L1_005 |
| leaf_state | 4 | every interior door stands open by default (UL127; a storage room's door); slid along its wall face; the side it opens to is assumed (no swing side drawn) | d_r_L0_asansor_lift, d_r_L1_asansor_lift, d_r_L2_asansor_lift |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L0_antre) | d_L0_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L1_antre) | d_L1_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L2_antre) | d_L2_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L3_antre) | d_L3_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L0_antre_3) | d_L0_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L1_antre_3) | d_L1_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L2_antre_3) | d_L2_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L3_antre_3) | d_L3_001 |
| leaf_state | 1 | the entrance door stays closed (an open front door reads as a mistake) | d_L0_004 |
| left_out:door | 1 | models out of the style's look: 3dwh_171ad2acc3490673ce6fcb44: audited styles ['classic', 'modern', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_3a160c3c14f4cc8f244f2fcf: a panelled leaf: not the modern look; 3dwh_75e4b7c9cda6ad482e21c230: a panelled leaf: not the modern look; hssd_3764-1: glazing bars (the audit): the modern look wants no or few bars; hssd_4076-9: glazing bars (the audit): the modern look wants no or few bars | openings |
| left_out:entrance | 1 | models out of the style's look: 3dwh_171ad2acc3490673ce6fcb44: audited styles ['classic', 'modern', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_3a160c3c14f4cc8f244f2fcf: a panelled leaf: not the modern look; 3dwh_75e4b7c9cda6ad482e21c230: a panelled leaf: not the modern look; hssd_3764-0: glazing bars (the audit): the modern look wants no or few bars; hssd_3764-1: glazing bars (the audit): the modern look wants no or few bars; hssd_4076-9: glazing bars (the audit): the modern look wants no or few bars | openings |
| left_out:inside_door:sliding | 1 | models out of the style's look: 3dwh_07b2214948fc287e2651d776: a swing door for a drawn sliding door; 3dwh_171ad2acc3490673ce6fcb44: a swing door for a drawn sliding door; 3dwh_1f3c6cfcdfb2a7b701692f9d: a swing door for a drawn sliding door; 3dwh_31a4f763e80370fb618fd10d: made for a bathroom / wc (its title): 3 sliding door(s) open into none (d_r_L1_asansor_lift, d_r_L2_asansor_lift, d_r_L3_asansor_lift); 3dwh_4555ada4db4043a2400c0747: made for a bathroom / bedroom / wc (its title): 3 sliding door(s) open into none (d_r_L1_asansor_lift, d_r_L2_asansor_lift, d_r_L3_asansor_lift); 3dwh_4d20a064a680662a23924bec: a swing door for a drawn sliding door; 3dwh_50f8fafc2604c495a8f2ff6f: a swing door for a drawn sliding door; 3dwh_54d07ce98f9345c95081fc1e: a swing door for a drawn sliding door | openings |
| left_out:window | 1 | models out of the style's look: 3dwh_008fc2b4ab59c1a67589cb97: no see-through glass; 3dwh_16c5fdb11c4ec7d95492a04b: glazing bars (12 lites, 3.0 per m2): the modern look wants no or few bars; 3dwh_2a2ec61614b5278cf6fe1011: no see-through glass; 3dwh_48bec799740fad36241c99d9: no see-through glass; 3dwh_4a7dc5974d3b797601e64e12: audited styles ['classic', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_56f518dddfda5b3c284ddf47: no see-through glass; 3dwh_5c21a04d22581a3786ae9bef: no see-through glass; 3dwh_5faa67969eb7104b4adee381: its title says 'traditional': not the modern look | openings |
| level | 1 | terrace forecourt_inferred: one level at +0.00 m (the floor of L0 (+0.00 m): the doors d_L0_004 open onto it (a terrace takes the floor its doors and windows serve; the mean ground under it -0.15 m)); ground -0.15..-0.15 m under it; edge: none (inferred); edges 5, 6 face the building (its walls retain there: no wall, band or steps); its retaining wall stops at the building on edge 4 (2.02-2.19 m) (never through the house's wall, UL148) | platform_forecourt_inferred |
| level | 1 | terrace os_L0_balkon_10: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_005; elevated: a slab with a guard on its open edges | platform_os_L0_balkon_10 |
| level | 1 | terrace os_L0_balkon_11: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_007; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 2, 3 (UL214) | platform_os_L0_balkon_11 |
| level | 1 | terrace os_L0_balkon_12: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_004; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 3 (UL214) | platform_os_L0_balkon_12 |
| level | 1 | terrace os_L0_balkon_13: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_003; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 4, 5 (UL214) | platform_os_L0_balkon_13 |
| level | 1 | terrace os_L0_balkon_14: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_006; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 5 (UL214) | platform_os_L0_balkon_14 |
| level | 1 | terrace os_L0_balkon_15: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_005; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 5 (UL214) | platform_os_L0_balkon_15 |
| level | 1 | terrace os_L0_balkon_16: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_007; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 2, 3 (UL214) | platform_os_L0_balkon_16 |
| level | 1 | terrace os_L0_balkon_17: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_004; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 3 (UL214) | platform_os_L0_balkon_17 |
| level | 1 | terrace os_L0_balkon_18: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_003; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 4, 5 (UL214) | platform_os_L0_balkon_18 |
| level | 1 | terrace os_L0_balkon_19: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_006; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 5 (UL214) | platform_os_L0_balkon_19 |
| level | 1 | terrace os_L0_balkon_20: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_005; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 5 (UL214) | platform_os_L0_balkon_20 |
| level | 1 | terrace os_L0_balkon_6: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_007; elevated: a slab with a guard on its open edges | platform_os_L0_balkon_6 |
| level | 1 | terrace os_L0_balkon_7: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_004; elevated: a slab with a guard on its open edges | platform_os_L0_balkon_7 |
| level | 1 | terrace os_L0_balkon_8: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_003; elevated: a slab with a guard on its open edges | platform_os_L0_balkon_8 |
| level | 1 | terrace os_L0_balkon_9: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_006; elevated: a slab with a guard on its open edges | platform_os_L0_balkon_9 |
| library_model | 15 | library door 3dwh_54d07ce98f9345c95081fc1e ('Modern Single Door') in 1 panel(s) of 0.90 x 2.20 m (proportions off by 7 %; the documents draw the opening, not its product); the building's one door family; another family than the entrance's; modern look: audited styles ['modern'] name modern; its leaf not seen by the audit's opening question: after the doors it saw; frames in the style's finish | d_L1_003, d_L1_004, d_L1_005 |
| library_model | 1 | library entrance hssd_4141-9 ('HSSD door 4141-9 (1.20 x 2.20 m)') in 1 panel(s) of 1.20 x 2.40 m (proportions off by 9 %; the documents draw the opening, not its product); the building's one entrance family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L0_004 |
| library_model | 1 | library window hssd_3753-20 ('HSSD window 3753-20 (0.48 x 1.70 m)') in 2 panel(s) of 0.60 x 2.25 m (proportions off by 6 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_002 |
| library_model | 24 | library window hssd_3753-20 ('HSSD window 3753-20 (0.48 x 1.70 m)') in 2 panel(s) of 0.70 x 2.25 m (proportions off by 10 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_004, win_L0_005, win_L0_006 |
| library_model | 7 | library window hssd_3753-3 ('HSSD window 3753-3 (0.80 x 0.80 m)') in 1 panel(s) of 0.60 x 0.60 m (proportions off by 0 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_001, win_L1_001, win_L1_002 |
| library_model | 4 | library window hssd_3753-3 ('HSSD window 3753-3 (0.80 x 0.80 m)') in 1 panel(s) of 1.20 x 1.20 m (proportions off by 0 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_003, win_L1_003, win_L2_003 |
| library_model | 12 | library window hssd_3753-6 ('HSSD window 3753-6 (1.18 x 1.50 m)') in 1 panel(s) of 1.80 x 2.25 m (proportions off by 2 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_010, win_L0_011, win_L0_012 |
| main_facade | 1 | the reading marks d_L0_004 as the main entrance (the inferred building entrance into the entrance hall (R43)): the +x facade (decided by reading_main_entrance; one decision for the street, the sun and the exterior cameras; looks round L3; inferred) | site |
| modules | 6 | built from real product modules (docs/milestone13.md §12 D4): no audited library model fits the drawn size; the drawn footprint is kept (fit {'dw_m': 0.0, 'dd_m': 0.0, 'rel': 0.0, 'tol': 0.1, 'within_cap': True}) | furn_f_L0_009, furn_f_L0_010, furn_f_L1_009 |
| neighbour_house:neighbour_1_house | 1 | a neighbouring house on neighbour_1: a 4-storey apartment block (4 storeys (street range 2-5; our building has 4 storeys: its neighbours have 2 to 5), the plot's 14.0 x 11.0 m footprint) with a hip roof (the project building's roof is a hip roof (region_default, region_default)), 14.0 x 11.0 m, set back 5 m from its front (the fence edge with the gate, towards the road), render in off white and clay_tiles, windows with reveals, frames, sills and lintels, a door with a frame and a canopy, a plinth (no neighbours drawn; site context, hidden from the haze volume only; inferred) | site |
| neighbour_house:neighbour_2_house | 1 | a neighbouring house on neighbour_2: a 5-storey apartment block (5 storeys (street range 2-5; our building has 4 storeys: its neighbours have 2 to 5), the plot's 14.0 x 11.0 m footprint) with a hip roof (the project building's roof is a hip roof (region_default, region_default)), 14.0 x 11.0 m, set back 5 m from its front (the fence edge with the gate, towards the road), render in greige and clay_tiles, windows with reveals, frames, sills and lintels, a door with a frame and a canopy, a plinth (no neighbours drawn; site context, hidden from the haze volume only; inferred) | site |
| neighbour_house:neighbour_3_house | 1 | a neighbouring house on neighbour_3: a 2-storey two-storey block (2 storeys (street range 2-5; our building has 4 storeys: its neighbours have 2 to 5), the plot's 13.5 x 9.4 m footprint) with a hip roof (the project building's roof is a hip roof (region_default, region_default)), 13.5 x 9.4 m, set back 5 m from its front (the fence edge with the gate, towards the road), render in light grey and clay_tiles, windows with reveals, frames, sills and lintels, a door with a frame and a canopy, a plinth (no neighbours drawn; site context, hidden from the haze volume only; inferred) | site |
| neighbour_house:neighbour_4_house | 1 | a neighbouring house on neighbour_4: a 3-storey apartment block (3 storeys (street range 2-5; our building has 4 storeys: its neighbours have 2 to 5), the plot's 14.0 x 11.0 m footprint) with a hip roof (the project building's roof is a hip roof (region_default, region_default)), 14.0 x 11.0 m, set back 5 m from its front (the fence edge with the gate, towards the road), render in ivory and clay_tiles, windows with reveals, frames, sills and lintels, a door with a frame and a canopy, a plinth (no neighbours drawn; site context, hidden from the haze volume only; inferred) | site |
| neighbour_house:neighbour_5_house | 1 | a neighbouring house on neighbour_5: a 4-storey apartment block (4 storeys (street range 2-5; our building has 4 storeys: its neighbours have 2 to 5), the plot's 14.0 x 11.0 m footprint) with a hip roof (the project building's roof is a hip roof (region_default, region_default)), 14.0 x 11.0 m, set back 5 m from its front (the fence edge with the gate, towards the road), render in white and clay_tiles, windows with reveals, frames, sills and lintels, a door with a frame and a canopy, a plinth (no neighbours drawn; site context, hidden from the haze volume only; inferred) | site |
| neighbour_house:neighbour_6_house | 1 | a neighbouring house on neighbour_6: a 5-storey apartment block (5 storeys (street range 2-5; our building has 4 storeys: its neighbours have 2 to 5), the plot's 14.0 x 11.0 m footprint) with a hip roof (the project building's roof is a hip roof (region_default, region_default)), 14.0 x 11.0 m, set back 5 m from its front (the fence edge with the gate, towards the road), render in off white and clay_tiles, windows with reveals, frames, sills and lintels, a door with a frame and a canopy, a plinth (no neighbours drawn; site context, hidden from the haze volume only; inferred) | site |
| neighbour_house:neighbour_7_house | 1 | a neighbouring house on neighbour_7: a 2-storey two-storey block (2 storeys (street range 2-5; our building has 4 storeys: its neighbours have 2 to 5), the plot's 12.0 x 10.8 m footprint) with a hip roof (the project building's roof is a hip roof (region_default, region_default)), 12.0 x 10.8 m, set back 5 m from its front (the fence edge with the gate, towards the road), render in greige and clay_tiles, windows with reveals, frames, sills and lintels, a door with a frame and a canopy, a plinth (no neighbours drawn; site context, hidden from the haze volume only; inferred) | site |
| north_deg | 1 | assumed (+Y is north: no north arrow) | sun |
| opening_model | 1 | a sliding_pair: the parametric door (no one-leaf model) | d_r_L0_asansor_lift |
| opening_model | 8 | door style entrance: no library model of that kind (the parametric door) | d_L0_001, d_L0_002, d_L1_001 |
| opening_model | 3 | no library sliding inside door fits 0.90 x 2.10 m: the parametric door in the style's look | d_r_L1_asansor_lift, d_r_L2_asansor_lift, d_r_L3_asansor_lift |
| outline | 1 | no roof outline drawn: the walls' outline (wall_union) grown by the assumed overhang 0.50 m; 29 facade jog(s) shallower than 0.60 m closed under the eaves (one eaves line per facade) | roof |
| outline_rectangle | 1 | the 21-point outline is not a rectangle: the hip planes are derived on its smallest enclosing rectangle and cut to the outline | roof |
| passage_lining | 1 | design detail of the documented passage: a lined reveal (jambs and head lining in the trim), no architrave (UL122); not in the documents | d_L0_003_lining |
| path:d_L0_004 | 1 | a paved path from the entrance to the plot edge (inferred) | site |
| path_grading | 1 | a stepped path: 12 % along is steeper than 1:12, so 1 risers of 0.150 m in 1 flight(s) (1) with level landings, treads 0.35 m, level across, stone step edges (inferred) | path_d_L0_004 |
| paving | 1 | style profile exterior.paving (assumed) | exterior |
| platform:forecourt_inferred | 1 | terrace forecourt_inferred: one level at +0.00 m (the floor of L0 (+0.00 m): the doors d_L0_004 open onto it (a terrace takes the floor its doors and windows serve; the mean ground under it -0.15 m)); ground -0.15..-0.15 m under it; edge: none (inferred); edges 5, 6 face the building (its walls retain there: no wall, band or steps); its retaining wall stops at the building on edge 4 (2.02-2.19 m) (never through the house's wall, UL148) | site |
| platform:os_L0_balkon_10 | 1 | terrace os_L0_balkon_10: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_005; elevated: a slab with a guard on its open edges | site |
| platform:os_L0_balkon_11 | 1 | terrace os_L0_balkon_11: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_007; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 2, 3 (UL214) | site |
| platform:os_L0_balkon_12 | 1 | terrace os_L0_balkon_12: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_004; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 3 (UL214) | site |
| platform:os_L0_balkon_13 | 1 | terrace os_L0_balkon_13: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_003; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 4, 5 (UL214) | site |
| platform:os_L0_balkon_14 | 1 | terrace os_L0_balkon_14: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_006; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 5 (UL214) | site |
| platform:os_L0_balkon_15 | 1 | terrace os_L0_balkon_15: one level at +6.00 m (the floor of L2 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_005; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 5 (UL214) | site |
| platform:os_L0_balkon_16 | 1 | terrace os_L0_balkon_16: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_007; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 2, 3 (UL214) | site |
| platform:os_L0_balkon_17 | 1 | terrace os_L0_balkon_17: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_004; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 3 (UL214) | site |
| platform:os_L0_balkon_18 | 1 | terrace os_L0_balkon_18: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_003; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 4, 5 (UL214) | site |
| platform:os_L0_balkon_19 | 1 | terrace os_L0_balkon_19: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_006; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 5 (UL214) | site |
| platform:os_L0_balkon_20 | 1 | terrace os_L0_balkon_20: one level at +9.00 m (the floor of L3 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_005; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 5 (UL214) | site |
| platform:os_L0_balkon_6 | 1 | terrace os_L0_balkon_6: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_007; elevated: a slab with a guard on its open edges | site |
| platform:os_L0_balkon_7 | 1 | terrace os_L0_balkon_7: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_004; elevated: a slab with a guard on its open edges | site |
| platform:os_L0_balkon_8 | 1 | terrace os_L0_balkon_8: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_003; elevated: a slab with a guard on its open edges | site |
| platform:os_L0_balkon_9 | 1 | terrace os_L0_balkon_9: one level at +3.00 m (the floor of L1 (no door or level mark on it)); ground -0.15..-0.15 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_006; elevated: a slab with a guard on its open edges | site |
| plinth | 1 | plinth: a raised base from the ground up to +0.00 m (the ground floor), at least 0.15 m high; plinth band: stone_wall_ledgestone (style family modern; not drawn) | facade |
| plot | 1 | no site plan: the plot is the outline's rectangle + 6 m (inferred) | site |
| ridge_caps | 1 | ridge and hip caps along the roof's ridges and hips (not drawn; a tiled roof has them) | roof_ridges |
| rig_bedside | 1 | no bed in r_L0_oda: no bedside lamps | rig_r_L0_oda |
| rig_bedside | 1 | no bed in r_L0_oda_2: no bedside lamps | rig_r_L0_oda_2 |
| rig_bedside | 1 | no bed in r_L0_oda_4: no bedside lamps | rig_r_L0_oda_4 |
| rig_bedside | 1 | no bed in r_L0_oda_5: no bedside lamps | rig_r_L0_oda_5 |
| rig_bedside | 1 | no bed in r_L0_oda_6: no bedside lamps | rig_r_L0_oda_6 |
| rig_bedside | 1 | no bed in r_L0_oda_7: no bedside lamps | rig_r_L0_oda_7 |
| rig_bedside | 1 | no bed in r_L1_oda: no bedside lamps | rig_r_L1_oda |
| rig_bedside | 1 | no bed in r_L1_oda_2: no bedside lamps | rig_r_L1_oda_2 |
| rig_bedside | 1 | no bed in r_L1_oda_4: no bedside lamps | rig_r_L1_oda_4 |
| rig_bedside | 1 | no bed in r_L1_oda_5: no bedside lamps | rig_r_L1_oda_5 |
| rig_bedside | 1 | no bed in r_L1_oda_6: no bedside lamps | rig_r_L1_oda_6 |
| rig_bedside | 1 | no bed in r_L1_oda_7: no bedside lamps | rig_r_L1_oda_7 |
| rig_bedside | 1 | no bed in r_L2_oda: no bedside lamps | rig_r_L2_oda |
| rig_bedside | 1 | no bed in r_L2_oda_2: no bedside lamps | rig_r_L2_oda_2 |
| rig_bedside | 1 | no bed in r_L2_oda_4: no bedside lamps | rig_r_L2_oda_4 |
| rig_bedside | 1 | no bed in r_L2_oda_5: no bedside lamps | rig_r_L2_oda_5 |
| rig_bedside | 1 | no bed in r_L2_oda_6: no bedside lamps | rig_r_L2_oda_6 |
| rig_bedside | 1 | no bed in r_L2_oda_7: no bedside lamps | rig_r_L2_oda_7 |
| rig_bedside | 1 | no bed in r_L3_oda: no bedside lamps | rig_r_L3_oda |
| rig_bedside | 1 | no bed in r_L3_oda_2: no bedside lamps | rig_r_L3_oda_2 |
| rig_bedside | 1 | no bed in r_L3_oda_4: no bedside lamps | rig_r_L3_oda_4 |
| rig_bedside | 1 | no bed in r_L3_oda_5: no bedside lamps | rig_r_L3_oda_5 |
| rig_bedside | 1 | no bed in r_L3_oda_6: no bedside lamps | rig_r_L3_oda_6 |
| rig_bedside | 1 | no bed in r_L3_oda_7: no bedside lamps | rig_r_L3_oda_7 |
| rig_light | 1 | r_L0_antre: ceiling fixture at the pole of inaccessibility of r_L0_antre, 3 x 1100 lm bulbs for 450 lm/m2 over 5.8 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_antre_ceiling_1_light |
| rig_light | 2 | r_L0_antre_2: ceiling fixture at the pole of inaccessibility of r_L0_antre_2, 2 x 1100 lm bulbs for 450 lm/m2 over 7.1 m2 and 2 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_antre_2_ceiling_1_light, rig_r_L0_antre_2_ceiling_2_light |
| rig_light | 1 | r_L0_antre_3: ceiling fixture at the pole of inaccessibility of r_L0_antre_3, 3 x 1100 lm bulbs for 450 lm/m2 over 5.8 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_antre_3_ceiling_1_light |
| rig_light | 1 | r_L0_banyo_wc: ceiling fixture at the pole of inaccessibility of r_L0_banyo_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_banyo_wc_ceiling_1_light |
| rig_light | 1 | r_L0_banyo_wc_2: ceiling fixture at the pole of inaccessibility of r_L0_banyo_wc_2; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_banyo_wc_2_ceiling_1_light |
| rig_light | 1 | r_L0_banyo_wc_3: ceiling fixture at the pole of inaccessibility of r_L0_banyo_wc_3; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_banyo_wc_3_ceiling_1_light |
| rig_light | 1 | r_L0_mutfak: ceiling fixture at the pole of inaccessibility of r_L0_mutfak, 4 x 1100 lm bulbs for 450 lm/m2 over 9.7 m2 and 1 fixture(s); 4400.0 lm -> 12.48 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_mutfak_ceiling_1_light |
| rig_light | 1 | r_L0_mutfak_2: ceiling fixture at the pole of inaccessibility of r_L0_mutfak_2; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_mutfak_2_ceiling_1_light |
| rig_light | 1 | r_L0_mutfak_3: ceiling fixture at the pole of inaccessibility of r_L0_mutfak_3; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_mutfak_3_ceiling_1_light |
| rig_light | 1 | r_L0_oda_3: ceiling fixture at the pole of inaccessibility of r_L0_oda_3, 3 x 1100 lm bulbs for 450 lm/m2 over 5.9 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_oda_3_ceiling_1_light |
| rig_light | 1 | r_L0_oda_3_hall: ceiling fixture at the pole of inaccessibility of r_L0_oda_3_hall, 5 x 1100 lm bulbs for 450 lm/m2 over 10.1 m2 and 1 fixture(s); 5500.0 lm -> 15.6 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_oda_3_hall_ceiling_1_light |
| rig_light | 1 | r_L1_antre: ceiling fixture at the pole of inaccessibility of r_L1_antre, 3 x 1100 lm bulbs for 450 lm/m2 over 5.8 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L1_antre_ceiling_1_light |
| rig_light | 2 | r_L1_antre_2: ceiling fixture at the pole of inaccessibility of r_L1_antre_2, 2 x 1100 lm bulbs for 450 lm/m2 over 7.1 m2 and 2 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L1_antre_2_ceiling_1_light, rig_r_L1_antre_2_ceiling_2_light |
| rig_light | 1 | r_L1_antre_3: ceiling fixture at the pole of inaccessibility of r_L1_antre_3, 3 x 1100 lm bulbs for 450 lm/m2 over 5.8 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L1_antre_3_ceiling_1_light |
| rig_light | 1 | r_L1_banyo_wc: ceiling fixture at the pole of inaccessibility of r_L1_banyo_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_banyo_wc_ceiling_1_light |
| rig_light | 1 | r_L1_banyo_wc_2: ceiling fixture at the pole of inaccessibility of r_L1_banyo_wc_2; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_banyo_wc_2_ceiling_1_light |
| rig_light | 1 | r_L1_banyo_wc_3: ceiling fixture at the pole of inaccessibility of r_L1_banyo_wc_3; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_banyo_wc_3_ceiling_1_light |
| rig_light | 1 | r_L1_dus: ceiling fixture at the pole of inaccessibility of r_L1_dus; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_dus_ceiling_1_light |
| rig_light | 1 | r_L1_mutfak: ceiling fixture at the pole of inaccessibility of r_L1_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_mutfak_ceiling_1_light |
| rig_light | 1 | r_L1_mutfak_2: ceiling fixture at the pole of inaccessibility of r_L1_mutfak_2; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_mutfak_2_ceiling_1_light |
| rig_light | 1 | r_L1_mutfak_3: ceiling fixture at the pole of inaccessibility of r_L1_mutfak_3; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_mutfak_3_ceiling_1_light |
| rig_light | 1 | r_L1_oda_3: ceiling fixture at the pole of inaccessibility of r_L1_oda_3, 3 x 1100 lm bulbs for 450 lm/m2 over 5.9 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L1_oda_3_ceiling_1_light |
| rig_light | 1 | r_L1_oda_3_hall: ceiling fixture at the pole of inaccessibility of r_L1_oda_3_hall, 5 x 1100 lm bulbs for 450 lm/m2 over 10.1 m2 and 1 fixture(s); 5500.0 lm -> 15.6 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L1_oda_3_hall_ceiling_1_light |
| rig_light | 1 | r_L2_antre: ceiling fixture at the pole of inaccessibility of r_L2_antre, 3 x 1100 lm bulbs for 450 lm/m2 over 5.8 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L2_antre_ceiling_1_light |
| rig_light | 2 | r_L2_antre_2: ceiling fixture at the pole of inaccessibility of r_L2_antre_2, 2 x 1100 lm bulbs for 450 lm/m2 over 7.1 m2 and 2 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L2_antre_2_ceiling_1_light, rig_r_L2_antre_2_ceiling_2_light |
| rig_light | 1 | r_L2_antre_3: ceiling fixture at the pole of inaccessibility of r_L2_antre_3, 3 x 1100 lm bulbs for 450 lm/m2 over 5.8 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L2_antre_3_ceiling_1_light |
| rig_light | 1 | r_L2_banyo_wc: ceiling fixture at the pole of inaccessibility of r_L2_banyo_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_banyo_wc_ceiling_1_light |
| rig_light | 1 | r_L2_banyo_wc_2: ceiling fixture at the pole of inaccessibility of r_L2_banyo_wc_2; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_banyo_wc_2_ceiling_1_light |
| rig_light | 1 | r_L2_banyo_wc_3: ceiling fixture at the pole of inaccessibility of r_L2_banyo_wc_3; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_banyo_wc_3_ceiling_1_light |
| rig_light | 1 | r_L2_dus: ceiling fixture at the pole of inaccessibility of r_L2_dus; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_dus_ceiling_1_light |
| rig_light | 1 | r_L2_mutfak: ceiling fixture at the pole of inaccessibility of r_L2_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_mutfak_ceiling_1_light |
| rig_light | 1 | r_L2_mutfak_2: ceiling fixture at the pole of inaccessibility of r_L2_mutfak_2; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_mutfak_2_ceiling_1_light |
| rig_light | 1 | r_L2_mutfak_3: ceiling fixture at the pole of inaccessibility of r_L2_mutfak_3; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_mutfak_3_ceiling_1_light |
| rig_light | 1 | r_L2_oda_3: ceiling fixture at the pole of inaccessibility of r_L2_oda_3, 3 x 1100 lm bulbs for 450 lm/m2 over 5.9 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L2_oda_3_ceiling_1_light |
| rig_light | 1 | r_L2_oda_3_hall: ceiling fixture at the pole of inaccessibility of r_L2_oda_3_hall, 5 x 1100 lm bulbs for 450 lm/m2 over 10.1 m2 and 1 fixture(s); 5500.0 lm -> 15.6 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L2_oda_3_hall_ceiling_1_light |
| rig_light | 1 | r_L3_antre: ceiling fixture at the pole of inaccessibility of r_L3_antre, 3 x 1100 lm bulbs for 450 lm/m2 over 5.8 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_antre_ceiling_1_light |
| rig_light | 2 | r_L3_antre_2: ceiling fixture at the pole of inaccessibility of r_L3_antre_2, 2 x 1100 lm bulbs for 450 lm/m2 over 7.1 m2 and 2 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_antre_2_ceiling_1_light, rig_r_L3_antre_2_ceiling_2_light |
| rig_light | 1 | r_L3_antre_3: ceiling fixture at the pole of inaccessibility of r_L3_antre_3, 3 x 1100 lm bulbs for 450 lm/m2 over 5.8 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_antre_3_ceiling_1_light |
| rig_light | 1 | r_L3_banyo_wc: ceiling fixture at the pole of inaccessibility of r_L3_banyo_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_banyo_wc_ceiling_1_light |
| rig_light | 1 | r_L3_banyo_wc_2: ceiling fixture at the pole of inaccessibility of r_L3_banyo_wc_2; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_banyo_wc_2_ceiling_1_light |
| rig_light | 1 | r_L3_banyo_wc_3: ceiling fixture at the pole of inaccessibility of r_L3_banyo_wc_3; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_banyo_wc_3_ceiling_1_light |
| rig_light | 1 | r_L3_dus: ceiling fixture at the pole of inaccessibility of r_L3_dus; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_dus_ceiling_1_light |
| rig_light | 1 | r_L3_mutfak: ceiling fixture at the pole of inaccessibility of r_L3_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_mutfak_ceiling_1_light |
| rig_light | 1 | r_L3_mutfak_2: ceiling fixture at the pole of inaccessibility of r_L3_mutfak_2; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_mutfak_2_ceiling_1_light |
| rig_light | 1 | r_L3_mutfak_3: ceiling fixture at the pole of inaccessibility of r_L3_mutfak_3; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_mutfak_3_ceiling_1_light |
| rig_light | 1 | r_L3_oda_3: ceiling fixture at the pole of inaccessibility of r_L3_oda_3, 3 x 1100 lm bulbs for 450 lm/m2 over 5.9 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_oda_3_ceiling_1_light |
| rig_light | 1 | r_L3_oda_3_hall: ceiling fixture at the pole of inaccessibility of r_L3_oda_3_hall, 5 x 1100 lm bulbs for 450 lm/m2 over 10.1 m2 and 1 fixture(s); 5500.0 lm -> 15.6 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_oda_3_hall_ceiling_1_light |
| rig_mirror | 1 | no washbasin in r_L0_banyo_wc: no mirror light | rig_r_L0_banyo_wc |
| rig_mirror | 1 | no washbasin in r_L0_banyo_wc_2: no mirror light | rig_r_L0_banyo_wc_2 |
| rig_mirror | 1 | no washbasin in r_L0_banyo_wc_3: no mirror light | rig_r_L0_banyo_wc_3 |
| rig_mirror | 1 | no washbasin in r_L1_banyo_wc: no mirror light | rig_r_L1_banyo_wc |
| rig_mirror | 1 | no washbasin in r_L1_banyo_wc_2: no mirror light | rig_r_L1_banyo_wc_2 |
| rig_mirror | 1 | no washbasin in r_L1_banyo_wc_3: no mirror light | rig_r_L1_banyo_wc_3 |
| rig_mirror | 1 | no washbasin in r_L1_dus: no mirror light | rig_r_L1_dus |
| rig_mirror | 1 | no washbasin in r_L2_banyo_wc: no mirror light | rig_r_L2_banyo_wc |
| rig_mirror | 1 | no washbasin in r_L2_banyo_wc_2: no mirror light | rig_r_L2_banyo_wc_2 |
| rig_mirror | 1 | no washbasin in r_L2_banyo_wc_3: no mirror light | rig_r_L2_banyo_wc_3 |
| rig_mirror | 1 | no washbasin in r_L2_dus: no mirror light | rig_r_L2_dus |
| rig_mirror | 1 | no washbasin in r_L3_banyo_wc: no mirror light | rig_r_L3_banyo_wc |
| rig_mirror | 1 | no washbasin in r_L3_banyo_wc_2: no mirror light | rig_r_L3_banyo_wc_2 |
| rig_mirror | 1 | no washbasin in r_L3_banyo_wc_3: no mirror light | rig_r_L3_banyo_wc_3 |
| rig_mirror | 1 | no washbasin in r_L3_dus: no mirror light | rig_r_L3_dus |
| rig_strip | 1 | no kitchen_counter in r_L0_mutfak_2: no strip | rig_r_L0_mutfak_2 |
| rig_strip | 1 | no kitchen_counter in r_L1_mutfak: no strip | rig_r_L1_mutfak |
| rig_strip | 1 | no kitchen_counter in r_L1_mutfak_2: no strip | rig_r_L1_mutfak_2 |
| rig_strip | 1 | no kitchen_counter in r_L2_mutfak: no strip | rig_r_L2_mutfak |
| rig_strip | 1 | no kitchen_counter in r_L2_mutfak_2: no strip | rig_r_L2_mutfak_2 |
| rig_strip | 1 | no kitchen_counter in r_L3_mutfak: no strip | rig_r_L3_mutfak |
| rig_strip | 1 | no kitchen_counter in r_L3_mutfak_2: no strip | rig_r_L3_mutfak_2 |
| rig_strip | 1 | no wall cabinet in r_L0_mutfak_3: no strip under one (a bare strip would float over the counter) | rig_r_L0_mutfak_3 |
| rig_strip | 1 | no wall cabinet in r_L1_mutfak_3: no strip under one (a bare strip would float over the counter) | rig_r_L1_mutfak_3 |
| rig_strip | 1 | no wall cabinet in r_L2_mutfak_3: no strip under one (a bare strip would float over the counter) | rig_r_L2_mutfak_3 |
| rig_strip | 1 | no wall cabinet in r_L3_mutfak_3: no strip under one (a bare strip would float over the counter) | rig_r_L3_mutfak_3 |
| road:pavement_1 | 1 | the street's pavement: 1.8 m of paving slabs behind a concrete kerb (no street drawn; lesson UL196; inferred) | site |
| road:pavement_2 | 1 | the street's pavement: 1.8 m of paving slabs behind a concrete kerb (no street drawn; lesson UL196; inferred) | site |
| road:street_1 | 1 | the street the drawing names (Birey Sokağı, Türkü Sokağı): 6 m of carriageway between kerbs, set back 1.8 m for its pavement (from the documents, looks round L3, UL196) | site |
| roof | 1 | listed as assumed in the building JSON | roof |
| roof | 1 | roof.covering_default: clay_tiles inferred (f1_roof_cover: no drawing, brief or style names the roof covering) | exterior |
| sill | 7 | outside sill 0.66 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_001_sill, win_L1_001_sill, win_L1_002_sill |
| sill | 5 | outside sill 1.26 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_002_sill, win_L0_003_sill, win_L1_003_sill |
| sill | 24 | outside sill 1.46 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_004_sill, win_L0_005_sill, win_L0_006_sill |
| sill | 12 | outside sill 1.86 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_010_sill, win_L0_011_sill, win_L0_012_sill |
| sill_height | 48 | window sill_height listed as assumed in the building JSON | win_L0_001, win_L0_002, win_L0_003 |
| site | 1 | not in the brief: the default of wenart/defaults.yaml | brief |
| skirting | 72 | design detail of the room's documented walls (painted skirting board); not in the documents | skirting_r_L0_salon, skirting_r_L0_oda, skirting_r_L0_oda_2 |
| slab | 4 | thickness 0.2 m assumed in the building JSON | sl_L0, sl_L1, sl_L2 |
| slab_band | 1 | slab band / coping: the facade material, set off in colour (not drawn) | facade |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L0_003, f_L0_007 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L0_mutfak_2 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L0_004, f_L0_009, f_L0_010 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L0_mutfak_3 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L1_002, f_L1_006 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L1_mutfak |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L1_003, f_L1_007 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L1_mutfak_2 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L1_004, f_L1_009, f_L1_010 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L1_mutfak_3 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L2_002, f_L2_006 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L2_mutfak |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L2_003, f_L2_007 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L2_mutfak_2 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L2_004, f_L2_009, f_L2_010 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L2_mutfak_3 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L3_002, f_L3_006 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L3_mutfak |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L3_003, f_L3_007 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L3_mutfak_2 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L3_004, f_L3_009, f_L3_010 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L3_mutfak_3 |
| splashback_look | 11 | the worktop's stone up the wall: the modern family's stone splashback (K5) | splashback_r_L0_mutfak_2, splashback_r_L0_mutfak_3, splashback_r_L1_mutfak |
| stair | 1 | no level above L3: the drawn stair lies over f_L2_005 (100% of the smaller footprint; slab opening sv_L3_001); read as its upper end, not built as a second flight | f_L3_005 |
| stair_finishes | 3 | the house's style family (H8); the documents show the stair in plan only | furn_f_L0_005, furn_f_L1_005, furn_f_L2_005 |
| steps:d_L0_004 | 1 | entrance door 0.15 m above the ground: a landing and 0 steps of 0.150 m (inferred) | site |
| street_side | 1 | the drawing names the street Birey Sokağı on the +x side (file real19.dwg, page 1, layer YAZI_CADDE_SOKAK_YOL, entity TEXT:1226): a 6 m street with a 1.8 m pavement on each side runs along the plot edge there, no neighbouring plot on that side (from the documents; looks round L3) | site |
| street_side:+y | 1 | the drawing names the street Türkü Sokağı on the +y side (file real19.dwg, page 1, layer YAZI_CADDE_SOKAK_YOL, entity TEXT:1225): a 6 m street with a 1.8 m pavement on each side runs along the plot edge there, no neighbouring plot on that side (from the documents; looks round L3) | site |
| thickness | 1 | roof thickness not drawn | roof |
| tree | 3 | accent of the planting, 1.0 m tall: a planting bed along the house: accent oleander (inferred; UL248, UL249) | tree_ls_bed_facade_38_1_p1, tree_ls_bed_facade_75_1_p1, tree_ls_bed_facade_94_1_p1 |
| tree | 3 | accent of the planting, 1.0 m tall: a planting bed along the house: accent privet_shrub (inferred; UL248, UL249) | tree_ls_bed_facade_46_1_p1, tree_ls_bed_facade_90_1_p1, tree_ls_bed_facade_102_1_p1 |
| tree | 16 | grass of the planting, 0.6 m tall: a planting bed along the house: grass ornamental_grass (inferred; UL248, UL249) | tree_ls_bed_facade_13_1_p3, tree_ls_bed_facade_25_1_p3, tree_ls_bed_facade_38_1_p4 |
| tree | 26 | groundcover of the planting, 0.4 m tall: a planting bed along the house: ground cover succulent_shrub (inferred; UL248, UL249) | tree_ls_bed_facade_13_1_p1, tree_ls_bed_facade_13_1_p2, tree_ls_bed_facade_25_1_p1 |
| tree | 2 | medium tree: crown 5.0 m as drawn, 8.0 m tall (height by the crown class, assumed); species stone_pine (inferred) | tree_tree_inferred_2, tree_tree_inferred_3 |
| tree | 1 | small tree: crown 3.5 m as drawn, 5.6 m tall (height by the crown class, assumed); species olive (inferred) | tree_tree_inferred_1 |
| tree:tree_inferred_1 | 1 | no site plan: a tree that frames the windows' view (seen from 4 window(s) (win_L0_003, win_L1_003, win_L2_003, win_L3_003), 5.5 m from the nearest); its crown keeps 2.5 m clear of every window and off their straight view within 6 m; the strict pass placed 0 of 3 (inferred, docs/milestone11.md §1.1 E11; 26 Oct 2026) | site |
| tree:tree_inferred_2 | 1 | the plot leaves no room for 3 trees: a neighbour's tree just beyond the plot edge (seen from 16 window(s) (win_L0_006, win_L0_007, win_L0_008, win_L0_012, ...), 9.6 m from the nearest; inferred context, 26 Oct 2026) | site |
| tree:tree_inferred_3 | 1 | the plot leaves no room for 3 trees: a neighbour's tree just beyond the plot edge (seen from 16 window(s) (win_L0_004, win_L0_005, win_L0_010, win_L0_011, ...), 9.6 m from the nearest; inferred context, 26 Oct 2026) | site |
| trees | 1 | inferred trees: placed 3 of 3 (82 candidates; removed by path 5, sightline 36, window 63, front 30; most by window; the framing pass (the window rule near the facade only) placed 1 of 550 candidates (removed by building 405, path 29, sightline 181, window 281, front 154); the beyond-plot pass (a neighbour's garden) placed 2 of 268 candidates (removed by path 11, sightline 124, window 38, front 110); seen from 36 of 48 windows) | site |
| under | 2 | the space under the stair lower than 2.00 m is closed by 1 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L1_005, furn_f_L2_005 |
| under | 1 | the space under the stair lower than 2.00 m is closed by 3 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L0_005 |
| void_guard | 1 | floor opening 0 of L3 (f_L2_005 comes up through it): a 1.00 m glass channel balustrade on its 3 free edge(s), 4.52 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L3_0 |
| waist | 3 | the house's style (modern: plate structure, glass panels under a steel handrail, steel strings (glass channel language of the house)); the documents show the stair in plan only | furn_f_L0_005, furn_f_L1_005, furn_f_L2_005 |
| wall_joint | 3 | a flight side or landing edge within 5 cm of a wall face meets it (a gap lets the light through as a slit); the drawn footprint is kept | furn_f_L0_005, furn_f_L1_005, furn_f_L2_005 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_001 into r_L0_antre_3, on the latch side, assumed on the side with more free wall (2.01 m against 1.61 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_antre_3_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_001 into r_L0_oda_3_hall, on the latch side, assumed on the side with more free wall (0.11 m against 0.00 m; the documents give no hinge side), its centre 0.10 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_oda_3_hall_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_002 into r_L0_antre, on the latch side, assumed on the side with more free wall (1.62 m against 0.30 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_antre_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_002 into r_L0_oda_3_hall, on the latch side, assumed on the side with more free wall (0.52 m against 0.10 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_oda_3_hall_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_001 into r_L1_antre_3, on the latch side, assumed on the side with more free wall (2.01 m against 1.61 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_antre_3_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_001 into r_L1_oda_3_hall, on the latch side, assumed on the side with more free wall (0.11 m against 0.00 m; the documents give no hinge side), its centre 0.10 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_oda_3_hall_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_002 into r_L1_antre, on the latch side, assumed on the side with more free wall (1.62 m against 0.30 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_antre_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_002 into r_L1_oda_3_hall, on the latch side, assumed on the side with more free wall (0.52 m against 0.10 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_oda_3_hall_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_001 into r_L2_antre_3, on the latch side, assumed on the side with more free wall (2.01 m against 1.61 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_antre_3_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_001 into r_L2_oda_3_hall, on the latch side, assumed on the side with more free wall (0.11 m against 0.00 m; the documents give no hinge side), its centre 0.10 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_oda_3_hall_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_002 into r_L2_antre, on the latch side, assumed on the side with more free wall (1.62 m against 0.30 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_antre_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_002 into r_L2_oda_3_hall, on the latch side, assumed on the side with more free wall (0.52 m against 0.10 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_oda_3_hall_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_001 into r_L3_antre_3, on the latch side, assumed on the side with more free wall (2.01 m against 1.61 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_antre_3_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_001 into r_L3_oda_3_hall, on the latch side, assumed on the side with more free wall (0.11 m against 0.00 m; the documents give no hinge side), its centre 0.10 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_oda_3_hall_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_002 into r_L3_antre, on the latch side, assumed on the side with more free wall (1.62 m against 0.30 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_antre_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_002 into r_L3_oda_3_hall, on the latch side, assumed on the side with more free wall (0.52 m against 0.10 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_oda_3_hall_02 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L0_004 (solid), on the latch side, assumed on the side with more free wall (0.51 m against 0.50 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_mutfak_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L1_003 (solid), on the latch side, assumed on the side with more free wall (0.68 m against 0.63 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_mutfak_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L1_004 (solid), on the latch side, assumed on the side with more free wall (0.68 m against 0.63 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_mutfak_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L1_005 (solid), on the latch side, assumed on the side with more free wall (0.61 m against 0.09 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_salon_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L1_006 (solid), on the latch side, assumed on the side with more free wall (0.57 m against 0.15 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_salon_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L1_007 (solid), on the latch side, assumed on the side with more free wall (0.61 m against 0.11 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_salon_3_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L2_003 (solid), on the latch side, assumed on the side with more free wall (0.68 m against 0.63 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_mutfak_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L2_004 (solid), on the latch side, assumed on the side with more free wall (0.68 m against 0.63 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_mutfak_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L2_005 (solid), on the latch side, assumed on the side with more free wall (0.61 m against 0.09 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_salon_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L2_006 (solid), on the latch side, assumed on the side with more free wall (0.57 m against 0.15 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_salon_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L2_007 (solid), on the latch side, assumed on the side with more free wall (0.61 m against 0.11 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_salon_3_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L3_003 (solid), on the latch side, assumed on the side with more free wall (0.68 m against 0.63 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_mutfak_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L3_004 (solid), on the latch side, assumed on the side with more free wall (0.68 m against 0.63 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_mutfak_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L3_005 (solid), on the latch side, assumed on the side with more free wall (0.61 m against 0.09 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_salon_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L3_006 (solid), on the latch side, assumed on the side with more free wall (0.57 m against 0.15 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_salon_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L3_007 (solid), on the latch side, assumed on the side with more free wall (0.61 m against 0.11 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_salon_3_01 |
| wall_plate | 4 | inferred: a power socket in the hall on its longest free wall (3.47 m), 0.30 m over the floor | plate_r_L0_antre_2_01, plate_r_L1_antre_2_01, plate_r_L2_antre_2_01 |
| wall_plate | 4 | inferred: a power socket in the hall on its longest free wall (3.74 m), 0.30 m over the floor | plate_r_L0_oda_3_hall_03, plate_r_L1_oda_3_hall_03, plate_r_L2_oda_3_hall_03 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (4.49 m), 0.30 m over the floor | plate_r_L0_mutfak_02 |
| wall_plate | 8 | inferred: a power socket in the hall on its longest free wall (4.74 m), 0.30 m over the floor | plate_r_L0_antre_02, plate_r_L0_antre_3_02, plate_r_L1_antre_02 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 1.94 m, 0.30 m over the floor | plate_r_L0_salon_2_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.02 m, 0.30 m over the floor | plate_r_L0_oda_5_02 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.12 m, 0.30 m over the floor | plate_r_L0_oda_7_02 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.13 m, 0.30 m over the floor | plate_r_L0_oda_7_01 |
| wall_plate | 2 | inferred: a power socket on a free wall stretch of 2.14 m, 0.30 m over the floor | plate_r_L0_oda_2_02, plate_r_L0_oda_6_02 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 2.27 m, 0.30 m over the floor | plate_r_L0_oda_4_02, plate_r_L0_oda_6_01, plate_r_L0_salon_3_03 |
| wall_plate | 2 | inferred: a power socket on a free wall stretch of 2.34 m, 0.30 m over the floor | plate_r_L0_oda_4_01, plate_r_L0_oda_5_01 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.45 m, 0.30 m over the floor | plate_r_L0_oda_2_01 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.46 m, 0.30 m over the floor | plate_r_L0_oda_02 |
| wall_plate | 2 | inferred: a power socket on a free wall stretch of 2.49 m, 0.30 m over the floor | plate_r_L0_oda_01, plate_r_L0_salon_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.58 m, 0.30 m over the floor | plate_r_L0_salon_02 |
| wall_plate | 8 | inferred: a power socket on a free wall stretch of 2.65 m, 0.30 m over the floor | plate_r_L0_salon_2_02, plate_r_L0_salon_3_02, plate_r_L1_salon_2_04 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.81 m, 0.30 m over the floor | plate_r_L0_salon_3_01 |
| wall_plate | 4 | inferred: a power socket on a free wall stretch of 2.93 m, 0.30 m over the floor | plate_r_L0_salon_01, plate_r_L1_salon_04, plate_r_L2_salon_04 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 2.94 m, 0.30 m over the floor | plate_r_L1_salon_2_03, plate_r_L2_salon_2_03, plate_r_L3_salon_2_03 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 2.97 m, 0.30 m over the floor | plate_r_L1_oda_6_02, plate_r_L2_oda_6_02, plate_r_L3_oda_6_02 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.11 m, 0.30 m over the floor | plate_r_L1_oda_2_02, plate_r_L2_oda_2_02, plate_r_L3_oda_2_02 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.13 m, 0.30 m over the floor | plate_r_L1_oda_7_02, plate_r_L2_oda_7_02, plate_r_L3_oda_7_02 |
| wall_plate | 6 | inferred: a power socket on a free wall stretch of 3.52 m, 0.30 m over the floor | plate_r_L1_oda_5_01, plate_r_L1_oda_5_02, plate_r_L2_oda_5_01 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.62 m, 0.30 m over the floor | plate_r_L1_oda_7_01, plate_r_L2_oda_7_01, plate_r_L3_oda_7_01 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 3.71 m, 0.30 m over the floor | plate_r_L0_salon_2_01 |
| wall_plate | 12 | inferred: a power socket on a free wall stretch of 3.77 m, 0.30 m over the floor | plate_r_L1_oda_4_01, plate_r_L1_oda_4_02, plate_r_L1_oda_6_01 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.95 m, 0.30 m over the floor | plate_r_L1_oda_2_01, plate_r_L2_oda_2_01, plate_r_L3_oda_2_01 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.96 m, 0.30 m over the floor | plate_r_L1_oda_02, plate_r_L2_oda_02, plate_r_L3_oda_02 |
| wall_plate | 6 | inferred: a power socket on a free wall stretch of 3.99 m, 0.30 m over the floor | plate_r_L1_oda_01, plate_r_L1_salon_03, plate_r_L2_oda_01 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 4.08 m, 0.30 m over the floor | plate_r_L1_salon_02, plate_r_L2_salon_02, plate_r_L3_salon_02 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 4.32 m, 0.30 m over the floor | plate_r_L1_salon_3_02, plate_r_L2_salon_3_02, plate_r_L3_salon_3_02 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 5.21 m, 0.30 m over the floor | plate_r_L1_salon_2_02, plate_r_L2_salon_2_02, plate_r_L3_salon_2_02 |
| wall_plate | 1 | inferred: a socket pair over the worktop f_L0_009 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L0_mutfak_3_01 |
| wall_plate | 1 | inferred: a socket pair over the worktop f_L0_010 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L0_mutfak_3_02 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L1_009 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L1_mutfak_3_01, plate_r_L1_mutfak_3_02 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L1_010 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L1_mutfak_3_03, plate_r_L1_mutfak_3_04 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L2_009 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L2_mutfak_3_01, plate_r_L2_mutfak_3_02 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L2_010 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L2_mutfak_3_03, plate_r_L2_mutfak_3_04 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L3_009 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L3_mutfak_3_01, plate_r_L3_mutfak_3_02 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L3_010 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L3_mutfak_3_03, plate_r_L3_mutfak_3_04 |
| wet_walls | 1 | the modern family's bathroom (FAMILY_BATH): large-format stone-look porcelain 60 x 120 cm in greige on the walls, floor to ceiling (UL114 B8; the brief names no wet-room tiles) | style |

## Rooms mixing polished and Cycles views

None.

## Commercial-safe per view (Milestone 13)

Licence mode: relaxed (building project.licence_mode). Project: commercial-safe: yes. A view is commercial-safe when no library asset in its object-index pass carries a licence flag (docs/milestone13.md §6).

- ext_1: commercial-safe: yes
- ext_2: commercial-safe: yes
- ext_4: commercial-safe: yes
- ext_5: commercial-safe: yes
- ext_6: commercial-safe: yes

## Built below library level (Milestone 13)

16 furniture piece(s) built from a module builder or a parametric family instead of a library model: 0 library gap(s) to close with a real model, 16 made to the drawing by design (kitchen runs, stairs, fixtures; no gap).

| id | type | method | builder | room | room type | source | gap | used |
|---|---|---|---|---|---|---|---|---|
| f_L0_004 | sink_kitchen | module | kitchen_run | r_L0_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L0_005 | stair | parametric | parametric:stair | r_L0_oda_3 | stair | from_documents | no (by design) | - |
| f_L0_009 | kitchen_counter | module | kitchen_run | r_L0_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L0_010 | kitchen_counter | module | kitchen_run | r_L0_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L1_004 | sink_kitchen | module | kitchen_run | r_L1_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L1_005 | stair | parametric | parametric:stair | r_L1_oda_3 | stair | from_documents | no (by design) | - |
| f_L1_009 | kitchen_counter | module | kitchen_run | r_L1_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L1_010 | kitchen_counter | module | kitchen_run | r_L1_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L2_004 | sink_kitchen | module | kitchen_run | r_L2_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L2_005 | stair | parametric | parametric:stair | r_L2_oda_3 | stair | from_documents | no (by design) | - |
| f_L2_009 | kitchen_counter | module | kitchen_run | r_L2_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L2_010 | kitchen_counter | module | kitchen_run | r_L2_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L3_004 | sink_kitchen | module | kitchen_run | r_L3_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L3_005 | stair | parametric | parametric:stair | r_L3_oda_3 | stair | from_documents | no (by design) | - |
| f_L3_009 | kitchen_counter | module | kitchen_run | r_L3_mutfak_3 | kitchen | from_documents | no (by design) | - |
| f_L3_010 | kitchen_counter | module | kitchen_run | r_L3_mutfak_3 | kitchen | from_documents | no (by design) | - |

## Views too dark for the EV cap (Milestone 13)

0 view(s) whose metered exposure passed the cap +3.00 EV (0 critical, 0 major: critical from 2 stops over). The render keeps the cap, so the room shows darker than metered; the agent's set_lighting raises the room's lights (docs/milestone13.md §14.3).

## Sun and sky of the exterior views (looks round L7)

Each exterior view is rendered at its own hour of the sun path (solar time, an equinox day), the sun behind the camera where the site allows it; a view whose sky missed the sunny targets was rendered again with the next sky (the kept try is named). Hours and skies are inferred (the documents draw none).

| view | hour | sun azimuth / elevation | off straight behind | sky | tries (kept) | sky as rendered |
|---|---|---|---|---|---|---|
| ext_1 | 14:00 | 237 / 42 | 3 | kloofendal_43d_clear_puresky | 3 (3) | missed: saturation 0.1574 under 0.16 (a grey or hazy sky); median 0.6959 over 0.68 (above the shoulder) |
| ext_2 | 09:00 | 138 / 33 | 13 | qwantani_puresky | 3 (3) | missed: median 0.7231 over 0.68 (above the shoulder) |
| ext_4 | 15:00 | 252 / 33 | 52 | qwantani_puresky | 3 (3) | missed: median 0.7015 over 0.68 (above the shoulder) |
| ext_5 | 15:00 | 252 / 33 | 58 | autumn_field_puresky | 1 (1) | ok: the sky is 14% of the frame, under 20%: not judged |
| ext_6 | 09:00 | 138 / 33 | 47 | kloofendal_48d_partly_cloudy_puresky | 1 (1) | ok: a blue, bright sky |

## Models and licences

| role | model | revision | licence | from |
|---|---|---|---|---|
| recognition pass 1 | Qwen/Qwen3-VL-8B-Instruct | 0c351dd01ed87e9c1b53cbc748cba10e6187ff3b | Apache-2.0 | recognition/requests.json (7 of 7 answered); sheets/requests.json (2 of 2 answered) |
| recognition pass 2 | zai-org/GLM-4.6V-Flash | 411bb4d77144a3f03accbf4b780f5acb8b7cde4e | MIT | recognition/requests.json (7 of 7 answered); sheets/requests.json (2 of 2 answered) |

Assets: textures CC0 x 40; furniture/decor models 3DWH-UNREVIEWED x 14, CC-BY-NC-4.0 x 7 (parametric meshes need no licence).

## Attribution

No CC BY or Objaverse model in this project (Poly Haven CC0 models and parametric meshes need no credit).

## Added-object detector

Not run: the vision check did not run.

## Stages

This run (`20261218-080021-full-20261218T080816Z`):

| stage | status | seconds | note |
|---|---|---|---|
| intake | skipped | 0.0 s | private only |
| sheets | pending | 20.4 s | 2 sheet question(s) written (sheets/requests.json) |
| pipeline | pending | 31.7 s | 7 recognition question(s) written (recognition/requests.json); 2 sheet question(s) (sheets/requests.json) |
| recognize | reused | 6.1 s | - |
| photos | skipped | 0.0 s | no style photos |
| style | ok | 0.7 s | - |
| pipeline_final | ok | 52.7 s | answers applied |
| fit | ok | 7.6 s | - |
| layout | ok | 49.6 s | - |
| decor_ask | ok | 7.5 s | - |
| assets | ok | 12.6 s | - |
| decor | ok | 21.5 s | - |
| refit | ok | 49.6 s | - |
| build | ok | 3.3 min | - |
| controls | skipped | 0.0 s | structure profile |
| detect | skipped | 0.0 s | polish off |
| export | skipped | 0.0 s | structure profile |
| gate | skipped | 0.0 s | polish off |
| polish | skipped | 0.0 s | polish off |
| render | ok | 3.0 min | - |
| expected | ok | 16.4 s | - |

The report stage itself is recorded after this report.

## Inferred and AI-changed items

| id | kind | type | room | labels | change | by (rule) | reason |
|---|---|---|---|---|---|---|---|
| f_L0_003 | piece | sink_kitchen | r_L0_mutfak_2 | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L0_003: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.05 m back onto the wall (plan crop recognition/reading/f_L0_003_ctx.png) |
| f_L0_005 | piece | stair | r_L0_oda_3 | adjusted_by_ai | size 2.63 x 2.28 m -> 2.62 x 1.88 m | code (stair_upper_plan) | the plan of L1 draws the same stair (f_L1_005) with its landing at the north end: the half landing is there, 1.04 m deep |
| f_L0_009 | piece | kitchen_counter | r_L0_mutfak_3 | inferred | - | - | front: the free side facing the most room is the front |
| f_L0_010 | piece | kitchen_counter | r_L0_mutfak_3 | inferred | - | - | a 0.62 m deep strip along the wall holding f_L0_004: the counter run |
| f_L0_013 | piece | fridge | r_L0_mutfak_2 | inferred | - | - | front: the free side facing the most room is the front |
| f_L1_002 | piece | sink_kitchen | r_L1_mutfak | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L1_002: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.05 m back onto the wall (plan crop recognition/reading/f_L1_002_ctx.png) |
| f_L1_003 | piece | sink_kitchen | r_L1_mutfak_2 | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L1_003: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.05 m back onto the wall (plan crop recognition/reading/f_L1_003_ctx.png) |
| f_L1_005 | piece | stair | r_L1_oda_3 | adjusted_by_ai | size 2.63 x 2.28 m -> 2.62 x 1.88 m | code (stair_upper_plan) | the plan of L2 draws the same stair (f_L2_005) with its landing at the north end: the half landing is there, 1.04 m deep |
| f_L1_009 | piece | kitchen_counter | r_L1_mutfak_3 | inferred | - | - | front: the free side facing the most room is the front |
| f_L1_010 | piece | kitchen_counter | r_L1_mutfak_3 | inferred | - | - | a 0.62 m deep strip along the wall holding f_L1_004: the counter run |
| f_L1_012 | piece | fridge | r_L1_mutfak | inferred | - | - | type and front of f_L1_013, its mirror twin in r_L1_mutfak_2 (U16); front: the free side facing the most room is the front |
| f_L1_013 | piece | fridge | r_L1_mutfak_2 | inferred | - | - | front: the free side facing the most room is the front |
| f_L2_002 | piece | sink_kitchen | r_L2_mutfak | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L2_002: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.05 m back onto the wall (plan crop recognition/reading/f_L1_002_ctx.png) |
| f_L2_003 | piece | sink_kitchen | r_L2_mutfak_2 | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L2_003: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.05 m back onto the wall (plan crop recognition/reading/f_L1_003_ctx.png) |
| f_L2_005 | piece | stair | r_L2_oda_3 | adjusted_by_ai | size 2.63 x 2.28 m -> 2.62 x 1.88 m | code (stair_upper_plan) | the plan of L2 draws the same stair (f_L2_005) with its landing at the north end: the half landing is there, 1.04 m deep |
| f_L2_009 | piece | kitchen_counter | r_L2_mutfak_3 | inferred | - | - | front: the free side facing the most room is the front |
| f_L2_010 | piece | kitchen_counter | r_L2_mutfak_3 | inferred | - | - | a 0.62 m deep strip along the wall holding f_L2_004: the counter run |
| f_L2_012 | piece | fridge | r_L2_mutfak | inferred | - | - | type and front of f_L2_013, its mirror twin in r_L2_mutfak_2 (U16); front: the free side facing the most room is the front |
| f_L2_013 | piece | fridge | r_L2_mutfak_2 | inferred | - | - | front: the free side facing the most room is the front |
| f_L3_002 | piece | sink_kitchen | r_L3_mutfak | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L3_002: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.05 m back onto the wall (plan crop recognition/reading/f_L1_002_ctx.png) |
| f_L3_003 | piece | sink_kitchen | r_L3_mutfak_2 | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L3_003: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.05 m back onto the wall (plan crop recognition/reading/f_L1_003_ctx.png) |
| f_L3_005 | piece | stair | r_L3_oda_3 | adjusted_by_ai | size 2.63 x 2.28 m -> 2.62 x 1.88 m | code (stair_upper_plan) | the plan of L2 draws the same stair (f_L2_005) with its landing at the north end: the half landing is there, 1.04 m deep |
| f_L3_009 | piece | kitchen_counter | r_L3_mutfak_3 | inferred | - | - | front: the free side facing the most room is the front |
| f_L3_010 | piece | kitchen_counter | r_L3_mutfak_3 | inferred | - | - | a 0.62 m deep strip along the wall holding f_L3_004: the counter run |
| f_L3_012 | piece | fridge | r_L3_mutfak | inferred | - | - | type and front of f_L3_013, its mirror twin in r_L3_mutfak_2 (U16); front: the free side facing the most room is the front |
| f_L3_013 | piece | fridge | r_L3_mutfak_2 | inferred | - | - | front: the free side facing the most room is the front |
| r_L0_mutfak | room | hall | r_L0_mutfak | inferred | - | - | - |
| r_L0_oda_3 | room | stair | r_L0_oda_3 | inferred | - | - | - |
| r_L1_oda_3 | room | stair | r_L1_oda_3 | inferred | - | - | - |
| r_L2_oda_3 | room | stair | r_L2_oda_3 | inferred | - | - | - |
| r_L3_oda_3 | room | stair | r_L3_oda_3 | inferred | - | - | - |
| r_L0_oda_3_hall | room | hall | r_L0_oda_3_hall | inferred | - | - | - |
| r_L1_oda_3_hall | room | hall | r_L1_oda_3_hall | inferred | - | - | - |
| r_L2_oda_3_hall | room | hall | r_L2_oda_3_hall | inferred | - | - | - |
| r_L3_oda_3_hall | room | hall | r_L3_oda_3_hall | inferred | - | - | - |

## Warnings

- final/top_L0_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L0_plan_5.jpg
- final/top_L1_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L1_plan_5.jpg
- final/top_L2_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L2_plan_5.jpg
- final/top_L3_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L3_plan_5.jpg
