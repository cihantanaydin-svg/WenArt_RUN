# Final report: real26

6 views: 0 polished, 6 Cycles (gate_validation 6). Stages: render run, gate validation not_run, polish not_run, vision check not_run (calibration not_run). A polished image is final only when the gate accepted it and the vision check checked it without finding a lost or added element (§5.5). Mismatches are listed with their evidence and never auto-fixed.

## Summary

| item | value |
|---|---|
| views | 6 |
| interior / exterior views | 0 / 6 |
| variant | base |
| polished | 0 |
| Cycles | 6 (gate_validation 6) |
| confirmed mismatches on the final image | 0 in 0 view(s) |
| JSON cross-check findings (Cycles render) | 12 |
| needs_review views | 1 |
| unverified pieces in view (sum over views) | 85 |
| rooms mixing polished and Cycles | 0 |
| advisory | yes |
| advisory flags | 4 |
| exposure | -8.17 .. -4.50 EV (0 at a limit), modes auto |
| views too dark for the EV cap (lighting_dark) | 0 (0 critical, 0 major) |
| blocked views | 0 |
| window pull | 6 view(s), 0 .. 0 EV |
| interior glazing pull | - |
| camera policy | m5 6 |
| camera score (min / mean / max) | - |
| rooms by number of views | 54 with 0 |
| gate validation | not recorded |
| seconds: build / render / metering | 4.3 min / 61.1 s / 12.5 s |
| seconds: polish / gate / check | - / - / - |
| brief polish | yes (default, not in brief.yaml) |
| unit system | metric |
| side-by-side sheets | 0 |

## AI decor

137 decor items chosen by the AI (Qwen/Qwen3-VL-8B-Instruct; both passes agreeing) in 39 rooms; 229 items by the rules. The decor stage places decor only: it moves, adds and removes no furniture (the AI completion of furnished rooms has its own section, `AI completion of furnished rooms`; `furniture/<project>/decor_report.md` has every room).

## Advisory flags and open items

- polish not run (every view is the Cycles render)
- vision check not run
- exterior gate not_validated: the exterior views are the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- AI completion: 10 proposal(s) refused, reverted or not placed (listed per room)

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
| ext_1 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -5.17 | 0 | m5 blocked | D13 | 13 | no | [preview](ext_1_final_preview.jpg) [plan](ext_1_plan.jpg) |
| ext_2 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -4.50 | 0 | m5 | D25 | 25 | no | [preview](ext_2_final_preview.jpg) [plan](ext_2_plan.jpg) |
| ext_3 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.83 | 0 | m5 blocked | D14 | 14 | no | [preview](ext_3_final_preview.jpg) [plan](ext_3_plan.jpg) |
| ext_4 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.17 | 0 | m5 blocked | D7 | 7 | no | [preview](ext_4_final_preview.jpg) [plan](ext_4_plan.jpg) |
| ext_5 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.17 | 0 | m5 blocked | D12 | 12 | no | [preview](ext_5_final_preview.jpg) [plan](ext_5_plan.jpg) |
| ext_6 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -8.17 | 0 | m5 | D14 | 14 | yes | [preview](ext_6_final_preview.jpg) [plan](ext_6_plan.jpg) |

polish attempt: the polish candidate (used only when final is polished). pull EV: the window pull of the render (window panes darkened by that many EV, §5); interior: the panes of a window between two rooms, pulled k EV steps only where they clip (clip before -> as written). camera: policy (`search` = ray-cast camera search, `m5` = the fixed rules) and score. ids: D from_documents, A added_by_ai, R rule (elements in view). check: verdict (confirmed mismatches). U: unverified pieces in view.

## Views per room

| room | type | level | views | polished | Cycles | cameras |
|---|---|---|---|---|---|---|
| r_L-1_asansor_kuyusu | shaft | L-1 | 0 | 0 | 0 | - |
| r_L-1_dukkan_a_ait_eklenti | other | L-1 | 0 | 0 | 0 | - |
| r_L-1_hol | hall | L-1 | 0 | 0 | 0 | - |
| r_L-1_wc | wc | L-1 | 0 | 0 | 0 | - |
| r_L0_asansor | shaft | L0 | 0 | 0 | 0 | - |
| r_L0_dukkan | other | L0 | 0 | 0 | 0 | - |
| r_L0_dukkan_2 | other | L0 | 0 | 0 | 0 | - |
| r_L0_hol | hall | L0 | 0 | 0 | 0 | - |
| r_L0_merdiven | stair | L0 | 0 | 0 | 0 | - |
| r_L0_oda | hall | L0 | 0 | 0 | 0 | - |
| r_L0_oda_2 | unknown | L0 | 0 | 0 | 0 | - |
| r_L0_wc | wc | L0 | 0 | 0 | 0 | - |
| r_L1_asansor | shaft | L1 | 0 | 0 | 0 | - |
| r_L1_cocuk_odasi | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_ebeveyn_banyo | bathroom | L1 | 0 | 0 | 0 | - |
| r_L1_hol | hall | L1 | 0 | 0 | 0 | - |
| r_L1_hol_2 | hall | L1 | 0 | 0 | 0 | - |
| r_L1_mutfak | kitchen | L1 | 0 | 0 | 0 | - |
| r_L1_salon | living | L1 | 0 | 0 | 0 | - |
| r_L1_wc | wc | L1 | 0 | 0 | 0 | - |
| r_L1_wc_banyo | wc | L1 | 0 | 0 | 0 | - |
| r_L1_yatak_odasi | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_yatak_odasi_2 | bedroom | L1 | 0 | 0 | 0 | - |
| r_L2_asansor | shaft | L2 | 0 | 0 | 0 | - |
| r_L2_cocuk_odasi | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_ebeveyn_banyo | bathroom | L2 | 0 | 0 | 0 | - |
| r_L2_hol | hall | L2 | 0 | 0 | 0 | - |
| r_L2_hol_2 | hall | L2 | 0 | 0 | 0 | - |
| r_L2_mutfak | kitchen | L2 | 0 | 0 | 0 | - |
| r_L2_salon | living | L2 | 0 | 0 | 0 | - |
| r_L2_wc | wc | L2 | 0 | 0 | 0 | - |
| r_L2_wc_banyo | wc | L2 | 0 | 0 | 0 | - |
| r_L2_yatak_odasi | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_yatak_odasi_2 | bedroom | L2 | 0 | 0 | 0 | - |
| r_L3_asansor | shaft | L3 | 0 | 0 | 0 | - |
| r_L3_cocuk_odasi | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_ebeveyn_banyo | bathroom | L3 | 0 | 0 | 0 | - |
| r_L3_girisi | hall | L3 | 0 | 0 | 0 | - |
| r_L3_hol | hall | L3 | 0 | 0 | 0 | - |
| r_L3_hol_2 | hall | L3 | 0 | 0 | 0 | - |
| r_L3_mutfak | kitchen | L3 | 0 | 0 | 0 | - |
| r_L3_oda | hall | L3 | 0 | 0 | 0 | - |
| r_L3_salon | living | L3 | 0 | 0 | 0 | - |
| r_L3_wc | wc | L3 | 0 | 0 | 0 | - |
| r_L3_wc_banyo | wc | L3 | 0 | 0 | 0 | - |
| r_L3_yatak_odasi | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_yatak_odasi_2 | bedroom | L3 | 0 | 0 | 0 | - |
| r_L4_asansor | shaft | L4 | 0 | 0 | 0 | - |
| r_L4_attic_1 | other | L4 | 0 | 0 | 0 | - |
| r_L4_attic_2 | other | L4 | 0 | 0 | 0 | - |
| r_L4_girisi | hall | L4 | 0 | 0 | 0 | - |
| r_L4_hol | hall | L4 | 0 | 0 | 0 | - |
| r_L4_hol_2 | hall | L4 | 0 | 0 | 0 | - |
| r_L4_oda | hall | L4 | 0 | 0 | 0 | - |

Rooms without a rendered view: r_L-1_asansor_kuyusu, r_L-1_dukkan_a_ait_eklenti, r_L-1_hol, r_L-1_wc, r_L0_asansor (no furniture after layout and decor and 2.47 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L0_dukkan, r_L0_dukkan_2, r_L0_hol, r_L0_merdiven (stair core: the stair fills the room, its only camera point is inside the stair; the hall shows it (docs/milestone11.md §1.3 M5)), r_L0_oda (no furniture after layout and decor and 2.29 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L0_oda_2 (no furniture after layout and decor and 1.92 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L0_wc, r_L1_asansor, r_L1_cocuk_odasi, r_L1_ebeveyn_banyo, r_L1_hol, r_L1_hol_2, r_L1_mutfak, r_L1_salon, r_L1_wc, r_L1_wc_banyo, r_L1_yatak_odasi, r_L1_yatak_odasi_2, r_L2_asansor, r_L2_cocuk_odasi, r_L2_ebeveyn_banyo, r_L2_hol, r_L2_hol_2, r_L2_mutfak, r_L2_salon, r_L2_wc, r_L2_wc_banyo, r_L2_yatak_odasi, r_L2_yatak_odasi_2, r_L3_asansor, r_L3_cocuk_odasi, r_L3_ebeveyn_banyo (no furniture after layout and decor and 0.96 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L3_girisi (no furniture after layout and decor and 2.34 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L3_hol, r_L3_hol_2 (stair core: the stair fills the room, its only camera point is inside the stair; the hall shows it (docs/milestone11.md §1.3 M5)), r_L3_mutfak, r_L3_oda, r_L3_salon, r_L3_wc, r_L3_wc_banyo, r_L3_yatak_odasi, r_L3_yatak_odasi_2, r_L4_asansor, r_L4_attic_1, r_L4_attic_2, r_L4_girisi (no furniture after layout and decor and 2.34 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L4_hol, r_L4_hol_2, r_L4_oda.

### Why Cycles

- ext_1: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_2: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_3: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_4: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_5: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_6: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)

## Mismatches (never auto-fixed)

| view | image | result | id | type | role | source | evidence | counted | notes |
|---|---|---|---|---|---|---|---|---|---|
| ext_6 | cycles | cross-check in_json_not_rendered | win_L-1_002 | window | - | from_documents | real26.dwg DUVAR-1 INSERT:A8D3/2#0,LWPOLYLINE:CBBA,LWPOLYLINE:CBBB,LWPOLYLINE:CBBC inferred 0.60; building.json inferred 0.70 | yes | visible 0.37, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L-1_003 | window | - | from_documents | real26.dwg DUVAR-1 INSERT:A8D3/2#0,LWPOLYLINE:CBBA,LWPOLYLINE:CBBB,LWPOLYLINE:CBBC inferred 0.60 | yes | visible 0.38, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | d_L0_002 | door | - | from_documents | real26.dwg frame TEXT:146DE vector 0.90; real26.dwg INSERT:146D3/4:0,INSERT:146D3/4:1 vector 0.95; +1 more | yes | visible 0.36, area 0.000 |
| ext_6 | cycles | cross-check in_json_not_rendered | o_L0_002 | window | - | from_documents | real26.dwg gap:LWPOLYLINE:14694,LWPOLYLINE:1469A,LWPOLYLINE:1469B,LWPOLYLINE:14698,LWPOLYLINE:14699 derived 0.80 | yes | visible 0.36, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L0_004 | window | - | from_documents | real26.dwg DUVAR-1 LWPOLYLINE:14756,LWPOLYLINE:14757,LWPOLYLINE:1475D inferred 0.60; building.json inferred 0.70 | yes | visible 0.38, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L0_005 | window | - | from_documents | real26.dwg DUVAR-1 LWPOLYLINE:14756,LWPOLYLINE:14757,LWPOLYLINE:1475D inferred 0.60 | yes | visible 0.37, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L1_001 | window | - | from_documents | real26.dwg INSERT:AA95/0,INSERT:AA95/11,INSERT:AA95/1,INSERT:AA95/4,INSERT:AA95/5,INSERT:AA95/10 PEN 150 150 vector 0.90; real26.dwg INSERT:AA95/12+INSERT:AA95/14 vector 0.90; +1 more | yes | visible 0.36, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L1_002 | window | - | from_documents | real26.dwg INSERT:AAF0/0,INSERT:AAF0/11,INSERT:AAF0/1,INSERT:AAF0/4,INSERT:AAF0/5,INSERT:AAF0/10 PEN 150 150 vector 0.90; real26.dwg INSERT:AAF0/12+INSERT:AAF0/14 vector 0.90; +1 more | yes | visible 0.39, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L2_001 | window | - | from_documents | real26.dwg INSERT:15283/0,INSERT:15283/11,INSERT:15283/1,INSERT:15283/4,INSERT:15283/5,INSERT:15283/10 PEN 150 150 vector 0.90; real26.dwg INSERT:15283/12+INSERT:15283/14 vector 0.90; +1 more | yes | visible 0.36, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L2_002 | window | - | from_documents | real26.dwg INSERT:152DE/0,INSERT:152DE/11,INSERT:152DE/1,INSERT:152DE/4,INSERT:152DE/5,INSERT:152DE/10 PEN 150 150 vector 0.90; real26.dwg INSERT:152DE/12+INSERT:152DE/14 vector 0.90; +1 more | yes | visible 0.37, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L3_001 | window | - | from_documents | real26.dwg INSERT:A7BE/0,INSERT:A7BE/11,INSERT:A7BE/1,INSERT:A7BE/4,INSERT:A7BE/5,INSERT:A7BE/10,LWPOLYLINE:19D49 PEN 150 150 vector 0.90; real26.dwg INSERT:A7BE/12+INSERT:A7BE/14 vector 0.90; +1 more | yes | visible 0.38, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L3_002 | window | - | from_documents | real26.dwg LWPOLYLINE:19D49,INSERT:A81F/0,INSERT:A81F/11,INSERT:A81F/1,INSERT:A81F/4,INSERT:A81F/5,INSERT:A81F/10 PEN 150 150 vector 0.90; real26.dwg INSERT:A81F/12+INSERT:A81F/14 vector 0.90; +1 more | yes | visible 0.39, area 0.001 |

## Needs review

- ext_6: confirmed mismatch or cross-check finding on the Cycles render

## Building JSON: unverified items and conflicts

Status: ok.

Unverified items:

- w_L-1_001
- w_L-1_002
- w_L-1_004
- w_L-1_005
- w_L-1_008
- w_L-1_009
- w_L-1_010
- w_L-1_011
- w_L-1_012
- w_L-1_013
- w_L-1_014
- w_L-1_015
- w_L-1_016
- w_L-1_017
- w_L-1_018
- w_L-1_019
- w_L-1_020
- w_L-1_021
- w_L0_001
- w_L0_002
- w_L0_003
- w_L0_004
- w_L0_005
- w_L0_006
- w_L0_007
- w_L0_009
- w_L0_010
- w_L0_013
- w_L0_014
- w_L0_015
- w_L0_016
- w_L0_017
- w_L0_018
- w_L0_019
- w_L0_020
- w_L0_021
- w_L0_022
- w_L0_023
- w_L0_024
- w_L0_026
- w_L0_028
- w_L0_029
- w_L0_030
- w_L0_031
- w_L0_032
- w_L0_034
- w_L0_035
- w_L0_036
- w_L0_037
- w_L0_039
- w_L0_040
- w_L0_041
- w_L0_042
- w_L0_043
- w_L0_044
- w_L0_045
- w_L0_046
- w_L0_048
- w_L1_001
- w_L1_002
- w_L1_003
- w_L1_004
- w_L1_005
- w_L1_006
- w_L1_007
- w_L1_008
- w_L1_009
- w_L1_010
- w_L1_011
- w_L1_012
- w_L1_013
- w_L1_014
- w_L1_015
- w_L1_016
- w_L1_017
- w_L1_019
- w_L1_021
- w_L1_024
- w_L1_025
- w_L1_026
- w_L1_027
- w_L1_028
- w_L1_029
- w_L1_030
- w_L1_032
- w_L1_033
- w_L1_034
- w_L1_035
- w_L1_036
- w_L1_037
- w_L1_038
- w_L1_039
- w_L1_040
- w_L1_042
- w_L1_046
- w_L1_047
- w_L2_001
- w_L2_002
- w_L2_003
- w_L2_004
- w_L2_005
- w_L2_006
- w_L2_007
- w_L2_008
- w_L2_009
- w_L2_010
- w_L2_011
- w_L2_012
- w_L2_013
- w_L2_014
- w_L2_015
- w_L2_016
- w_L2_017
- w_L2_019
- w_L2_021
- w_L2_022
- w_L2_024
- w_L2_025
- w_L2_026
- w_L2_027
- w_L2_028
- w_L2_029
- w_L2_030
- w_L2_031
- w_L2_032
- w_L2_033
- w_L2_034
- w_L2_035
- w_L2_036
- w_L2_037
- w_L2_038
- w_L2_039
- w_L2_040
- w_L2_041
- w_L2_045
- w_L2_047
- w_L3_001
- w_L3_002
- w_L3_003
- w_L3_004
- w_L3_005
- w_L3_006
- w_L3_007
- w_L3_008
- w_L3_009
- w_L3_010
- w_L3_011
- w_L3_012
- w_L3_013
- w_L3_014
- w_L3_015
- w_L3_016
- w_L3_018
- w_L3_020
- w_L3_021
- w_L3_023
- w_L3_024
- w_L3_025
- w_L3_026
- w_L3_027
- w_L3_028
- w_L3_029
- w_L3_031
- w_L3_032
- w_L3_033
- w_L3_034
- w_L3_035
- w_L3_036
- w_L3_037
- w_L3_038
- w_L3_039
- w_L3_040
- w_L4_r001
- w_L4_r002
- w_L4_r003
- w_L4_r004
- w_L4_r005
- w_L4_r006
- w_L4_r007
- w_L4_r008
- w_L4_r010
- w_L4_r011
- w_L4_r012
- w_L4_r013
- w_L4_r014
- w_L4_r015
- w_L4_r016
- w_L4_r017
- w_L4_r019
- w_L4_r020
- w_L4_r021
- w_L4_r023
- w_L4_r024
- w_L4_r025
- w_L4_r027
- w_L4_r028
- w_L4_r029
- w_L4_r031
- w_L4_r032
- w_L4_r033
- w_L4_r035
- w_L4_r036
- w_L4_r038
- w_L4_012
- w_L4_013
- w_L4_014
- w_L4_026
- w_L4_031
- w_L4_032
- w_L-1_a1
- w_L1_a1
- w_L2_a1
- win_L-1_001
- win_L-1_002
- win_L-1_003
- d_L-1_001
- win_L-1_004
- win_L-1_005
- o_L-1_001
- o_L-1_002
- o_L-1_003
- o_L0_001
- d_L0_001
- d_L0_002
- d_L0_003
- o_L0_002
- o_L0_003
- win_L0_001
- win_L0_002
- win_L0_003
- win_L0_004
- win_L0_005
- win_L0_006
- d_L0_004
- d_L0_005
- o_L0_004
- o_L0_005
- d_L1_001
- d_L1_002
- d_L1_003
- d_L1_005
- d_L1_006
- d_L1_007
- win_L1_001
- win_L1_002
- d_L1_008
- d_L1_009
- win_L1_003
- win_L1_004
- d_L1_010
- win_L1_005
- win_L1_006
- o_L1_001
- o_L1_002
- o_L1_003
- o_L1_004
- d_L2_001
- d_L2_002
- d_L2_003
- d_L2_005
- d_L2_006
- d_L2_007
- win_L2_001
- win_L2_002
- d_L2_008
- d_L2_009
- win_L2_003
- win_L2_004
- d_L2_010
- win_L2_005
- win_L2_006
- o_L2_001
- o_L2_002
- o_L2_003
- o_L2_004
- d_L3_001
- d_L3_002
- d_L3_003
- o_L3_001
- d_L3_004
- d_L3_005
- d_L3_006
- d_L3_007
- win_L3_001
- win_L3_002
- d_L3_008
- win_L3_003
- win_L3_004
- win_L3_005
- win_L3_006
- o_L3_002
- o_L3_003
- o_L3_004
- o_L3_005
- o_L3_006
- d_r_L0_asansor_lift
- d_L4_004
- r_L0_oda
- r_L0_hol
- r_L0_oda_2
- r_L0_merdiven
- r_L1_wc
- r_L1_ebeveyn_banyo
- r_L1_hol_2
- r_L2_wc
- r_L2_ebeveyn_banyo
- r_L2_hol_2
- r_L3_wc
- r_L3_hol
- r_L3_ebeveyn_banyo
- r_L3_oda
- r_L3_hol_2
- r_L4_asansor
- r_L4_girisi
- r_L4_hol
- r_L4_hol_2
- r_L4_oda
- r_L4_attic_1
- r_L4_attic_2
- f_L-1_001
- f_L-1_005
- f_L-1_006
- f_L-1_007
- f_L-1_008
- f_L-1_009
- f_L-1_010
- f_L-1_011
- f_L-1_013
- f_L-1_014
- f_L0_001
- f_L0_005
- f_L0_006
- f_L0_007
- f_L0_008
- f_L0_009
- f_L0_010
- f_L0_011
- f_L0_014
- f_L0_015
- f_L1_001
- f_L1_003
- f_L1_004
- f_L1_005
- f_L1_006
- f_L1_007
- f_L1_008
- f_L1_009
- f_L1_010
- f_L1_011
- f_L1_013
- f_L1_014
- f_L1_015
- f_L1_016
- f_L1_017
- f_L1_018
- f_L1_019
- f_L1_020
- f_L1_021
- f_L1_022
- f_L1_023
- f_L1_028
- f_L1_031
- f_L1_032
- f_L1_034
- f_L1_035
- f_L1_036
- f_L1_037
- f_L1_038
- f_L1_039
- f_L1_040
- f_L1_041
- f_L1_042
- f_L2_001
- f_L2_003
- f_L2_004
- f_L2_005
- f_L2_006
- f_L2_007
- f_L2_008
- f_L2_009
- f_L2_010
- f_L2_011
- f_L2_013
- f_L2_014
- f_L2_015
- f_L2_016
- f_L2_017
- f_L2_018
- f_L2_019
- f_L2_020
- f_L2_021
- f_L2_022
- f_L2_023
- f_L2_024
- f_L2_029
- f_L2_032
- f_L2_033
- f_L2_035
- f_L2_036
- f_L2_037
- f_L2_038
- f_L2_039
- f_L2_040
- f_L2_041
- f_L2_042
- f_L2_043
- f_L3_001
- f_L3_002
- f_L3_003
- f_L3_005
- f_L3_006
- f_L3_007
- f_L3_008
- f_L3_009
- f_L3_010
- f_L3_011
- f_L3_012
- f_L3_013
- f_L3_014
- f_L3_015
- f_L3_016
- f_L3_017
- f_L3_018
- f_L3_019
- f_L3_020
- f_L3_021
- f_L3_022
- f_L3_023
- f_L3_024
- f_L3_025
- f_L3_026
- f_L3_033
- f_L3_034
- f_L3_036
- f_L3_037
- f_L3_038

Unverified pieces in view:

- ext_1: d_L0_002, win_L0_001, win_L0_002, win_L0_003, win_L1_003, win_L1_004, win_L1_006, win_L2_003, win_L2_004, win_L2_006, win_L3_003, win_L3_004, win_L3_006
- ext_2: win_L-1_001, win_L-1_002, win_L-1_003, win_L-1_004, win_L0_001, win_L0_002, win_L0_003, win_L0_004, win_L0_005, win_L0_006, win_L1_001, win_L1_002, win_L1_003, win_L1_004, win_L1_006, win_L2_001, win_L2_002, win_L2_003, win_L2_004, win_L2_006, win_L3_001, win_L3_002, win_L3_003, win_L3_004, win_L3_006
- ext_3: d_L0_001, win_L0_002, win_L0_004, win_L0_005, win_L0_006, win_L1_001, win_L1_002, win_L1_004, win_L2_001, win_L2_002, win_L2_004, win_L3_001, win_L3_002, win_L3_004
- ext_4: win_L-1_001, win_L0_001, win_L0_002, win_L0_003, win_L1_003, win_L2_003, win_L3_003
- ext_5: d_L0_001, win_L-1_002, win_L-1_003, win_L0_004, win_L0_005, win_L0_006, win_L1_001, win_L1_002, win_L2_001, win_L2_002, win_L3_001, win_L3_002
- ext_6: d_L0_003, d_L0_005, win_L0_001, win_L0_002, win_L0_003, win_L1_003, win_L1_004, win_L1_006, win_L2_003, win_L2_004, win_L2_006, win_L3_003, win_L3_004, win_L3_006

Drawn pieces left for review (untyped, not built; docs/milestone12.md §4.1):

| id | kind | room | reason | crop |
|---|---|---|---|---|
| d_L1_008 | door_passage_blocked | - | the wall w_L1_040 stands 0.00 m off its face across its 1.76 m passage (reading): the door is cut through it | - |
| d_L1_010 | door_passage_blocked | - | the wall w_L1_015 stands 0.00 m off its face across its 1.00 m passage (reading): the door is cut through it | - |
| d_L2_008 | door_passage_blocked | - | the wall w_L2_039 stands 0.00 m off its face across its 1.76 m passage (reading): the door is cut through it | - |
| d_L2_010 | door_passage_blocked | - | the wall w_L2_015 stands 0.00 m off its face across its 1.00 m passage (reading): the door is cut through it | - |
| f_L-1_008 | untyped_piece | r_L-1_dukkan_a_ait_eklenti | drawn piece 1.61 x 0.88 m in r_L-1_dukkan_a_ait_eklenti has no type (AI passes: table_dining, unknown): not built | recognition/crops/sym_L-1_004_ctx.png |
| f_L-1_010 | untyped_piece | r_L-1_dukkan_a_ait_eklenti | drawn piece 0.52 x 2.15 m in r_L-1_dukkan_a_ait_eklenti has no type (AI passes: bench, wardrobe): not built | recognition/crops/sym_L-1_006_ctx.png |
| f_L0_010 | untyped_piece | r_L0_asansor | drawn piece 1.66 x 1.52 m in r_L0_asansor has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L0_003_ctx.png |
| f_L1_001 | untyped_piece | r_L1_mutfak | drawn piece 3.84 x 1.48 m in r_L1_mutfak has no type; re-read part of an untyped cluster (fits no size-table type): not built | - |
| f_L1_020 | untyped_piece | r_L1_asansor | drawn piece 1.63 x 1.48 m in r_L1_asansor has no type (AI passes: stair, unknown): not built | recognition/crops/sym_L1_011_ctx.png |
| f_L1_034 | untyped_piece | r_L1_wc | drawn piece 0.41 x 0.24 m in r_L1_wc has no type (AI passes: unknown, wall_cabinet): not built | recognition/crops/sym_L1_025_ctx.png |
| f_L1_035 | untyped_piece | r_L1_wc | drawn piece 0.24 x 0.41 m in r_L1_wc has no type (AI passes: unknown, wall_cabinet): not built | recognition/crops/sym_L1_026_ctx.png |
| f_L1_038 | untyped_piece | r_L1_mutfak | drawn piece 1.90 x 0.25 m in r_L1_mutfak has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L1_x833b2687 was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L1_x833b2687_ctx.png |
| f_L2_001 | untyped_piece | r_L2_mutfak | drawn piece 3.84 x 1.48 m in r_L2_mutfak has no type; re-read part of an untyped cluster (fits no size-table type): not built | - |
| f_L2_020 | untyped_piece | r_L2_mutfak | drawn piece 0.69 x 0.86 m in r_L2_mutfak has no type (AI passes: kitchen_counter, table_coffee): not built | recognition/crops/sym_L2_010_ctx.png |
| f_L2_021 | untyped_piece | r_L2_asansor | drawn piece 1.63 x 1.48 m in r_L2_asansor has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L2_012_ctx.png |
| f_L2_035 | untyped_piece | r_L2_wc | drawn piece 0.41 x 0.24 m in r_L2_wc has no type (AI passes: unknown, wall_cabinet): not built | recognition/crops/sym_L2_026_ctx.png |
| f_L2_036 | untyped_piece | r_L2_wc | drawn piece 0.24 x 0.41 m in r_L2_wc has no type (AI passes: unknown, wall_cabinet): not built | recognition/crops/sym_L2_027_ctx.png |
| f_L2_038 | untyped_piece | r_L2_mutfak | drawn piece 0.86 x 0.41 m in r_L2_mutfak has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L2_x8809b5a8 was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L2_x8809b5a8_ctx.png |
| f_L2_039 | untyped_piece | r_L2_mutfak | drawn piece 1.90 x 0.25 m in r_L2_mutfak has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L2_xfb62076c was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L2_xfb62076c_ctx.png |
| f_L3_003 | untyped_piece | r_L3_mutfak | drawn piece 3.84 x 1.48 m in r_L3_mutfak has no type; re-read part of an untyped cluster (fits no size-table type): not built | - |
| f_L3_022 | untyped_piece | r_L3_mutfak | drawn piece 0.69 x 0.86 m in r_L3_mutfak has no type (AI passes: kitchen_counter, table_coffee): not built | recognition/crops/sym_L3_009_ctx.png |
| f_L3_023 | untyped_piece | r_L3_asansor | drawn piece 1.63 x 1.48 m in r_L3_asansor has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L3_010_ctx.png |
| f_L3_036 | untyped_piece | r_L3_wc | drawn piece 0.41 x 0.24 m in r_L3_wc has no type (AI passes: unknown, wall_cabinet): not built | recognition/crops/sym_L3_024_ctx.png |
| f_L3_037 | untyped_piece | r_L3_wc | drawn piece 0.41 x 0.24 m in r_L3_wc has no type (AI passes: unknown, wall_cabinet): not built | recognition/crops/sym_L3_025_ctx.png |

Drawn symbols read as not furniture (never built): door_arc 10, level_mark 10, other 30, room_number 6, text_frame 3.

Library models kept with a vision doubt (user decision 1a; the room critic and the final check look at them):

None.

Conflicts:

| id | kind | elements | description | resolution |
|---|---|---|---|---|
| c_001 | area_label_vs_computed | r_L-1_dukkan_a_ait_eklenti | Label says 82,39 m², polygon gives 85,44 m² minus the stair 1,53 m² = 83,91 m² (1.8%) | within tolerance (8%), kept polygon from real26.dwg |
| c_002 | area_label_vs_computed | r_L-1_hol | Label says 9,71 m², polygon gives 9,84 m² (1.3%) | within tolerance (8%), kept polygon from real26.dwg |
| c_003 | area_label_vs_computed | r_L-1_wc | Label says 2,71 m², polygon gives 2,74 m² (1.1%) | within tolerance (8%), kept polygon from real26.dwg |
| c_004 | area_label_vs_computed | r_L0_dukkan | Label says 8,08 m², polygon gives 7,71 m² (4.6%) | within tolerance (8%), kept polygon from real26.dwg |
| c_005 | area_label_vs_computed | r_L0_hol | Label says 7,33 m², polygon gives 4,81 m² (34.4%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_006 | area_label_vs_computed | r_L0_asansor | Label says 2,50 m², polygon gives 2,47 m² (1.1%) | within tolerance (8%), kept polygon from real26.dwg |
| c_007 | area_label_vs_computed | r_L0_dukkan_2 | Label says 65,80 m², polygon gives 63,13 m² (4.1%) | within tolerance (8%), kept polygon from real26.dwg |
| c_008 | area_label_vs_computed | r_L0_wc | Label says 2,71 m², polygon gives 2,76 m² (1.9%) | within tolerance (8%), kept polygon from real26.dwg |
| c_009 | area_label_vs_computed | r_L1_cocuk_odasi | Label says 12,04 m², polygon gives 12,10 m² (0.5%) | within tolerance (8%), kept polygon from real26.dwg |
| c_010 | area_label_vs_computed | r_L1_yatak_odasi | Label says 13,46 m², polygon gives 13,55 m² (0.6%) | within tolerance (8%), kept polygon from real26.dwg |
| c_011 | area_label_vs_computed | r_L1_wc | Label says 1,62 m², polygon gives 2,68 m² (65.4%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_012 | area_label_vs_computed | r_L1_hol | Label says 7,74 m², polygon gives 7,67 m² (0.9%) | within tolerance (8%), kept polygon from real26.dwg |
| c_013 | area_label_vs_computed | r_L1_wc_banyo | Label says 2,63 m², polygon gives 2,64 m² (0.3%) | within tolerance (8%), kept polygon from real26.dwg |
| c_014 | area_label_vs_computed | r_L1_ebeveyn_banyo | Label says 1,62 m², polygon gives 0,96 m² (40.8%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_015 | area_label_vs_computed | r_L1_yatak_odasi_2 | Label says 19,66 m², polygon gives 19,82 m² (0.8%) | within tolerance (8%), kept polygon from real26.dwg |
| c_016 | area_label_vs_computed | r_L1_hol_2 | Label says 3,70 m², polygon gives 9,78 m² minus the stair 7,55 m² = 2,23 m² (39.7%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_017 | area_label_vs_computed | r_L1_mutfak | Label says 9,05 m², polygon gives 9,22 m² (1.9%) | within tolerance (8%), kept polygon from real26.dwg |
| c_018 | area_label_vs_computed | r_L2_salon | Label says 27,40 m², polygon gives 27,39 m² (0.0%) | within tolerance (8%), kept polygon from real26.dwg |
| c_019 | area_label_vs_computed | r_L2_cocuk_odasi | Label says 12,04 m², polygon gives 12,10 m² (0.5%) | within tolerance (8%), kept polygon from real26.dwg |
| c_020 | area_label_vs_computed | r_L2_yatak_odasi | Label says 13,46 m², polygon gives 13,55 m² (0.7%) | within tolerance (8%), kept polygon from real26.dwg |
| c_021 | area_label_vs_computed | r_L2_wc | Label says 1,62 m², polygon gives 2,68 m² (65.2%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_022 | area_label_vs_computed | r_L2_hol | Label says 7,74 m², polygon gives 7,68 m² (0.8%) | within tolerance (8%), kept polygon from real26.dwg |
| c_023 | area_label_vs_computed | r_L2_wc_banyo | Label says 2,63 m², polygon gives 2,64 m² (0.3%) | within tolerance (8%), kept polygon from real26.dwg |
| c_024 | area_label_vs_computed | r_L2_ebeveyn_banyo | Label says 1,62 m², polygon gives 0,96 m² (40.8%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_025 | area_label_vs_computed | r_L2_yatak_odasi_2 | Label says 19,66 m², polygon gives 19,81 m² (0.8%) | within tolerance (8%), kept polygon from real26.dwg |
| c_026 | area_label_vs_computed | r_L2_hol_2 | Label says 3,70 m², polygon gives 9,78 m² minus the stair 7,55 m² = 2,23 m² (39.7%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_027 | area_label_vs_computed | r_L2_mutfak | Label says 9,05 m², polygon gives 9,22 m² (1.9%) | within tolerance (8%), kept polygon from real26.dwg |
| c_028 | area_label_vs_computed | r_L3_salon | Label says 27,40 m², polygon gives 27,41 m² (0.0%) | within tolerance (8%), kept polygon from real26.dwg |
| c_029 | area_label_vs_computed | r_L3_cocuk_odasi | Label says 12,04 m², polygon gives 12,10 m² (0.5%) | within tolerance (8%), kept polygon from real26.dwg |
| c_030 | area_label_vs_computed | r_L3_yatak_odasi | Label says 13,46 m², polygon gives 13,54 m² (0.6%) | within tolerance (8%), kept polygon from real26.dwg |
| c_031 | area_label_vs_computed | r_L3_wc | Label says 1,62 m², polygon gives 2,75 m² (69.7%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_032 | area_label_vs_computed | r_L3_hol | Label says 8,91 m², polygon gives 7,75 m² (13.0%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_033 | area_label_vs_computed | r_L3_ebeveyn_banyo | Label says 1,62 m², polygon gives 0,96 m² (40.9%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_034 | area_label_vs_computed | r_L3_mutfak | Label says 9,05 m², polygon gives 9,40 m² (3.9%) | within tolerance (8%), kept polygon from real26.dwg |
| c_035 | area_label_vs_computed | r_L3_yatak_odasi_2 | Label says 15,86 m², polygon gives 16,02 m² (1.0%) | within tolerance (8%), kept polygon from real26.dwg |
| c_036 | area_label_vs_computed | r_L3_hol_2 | Label says 5,29 m², polygon gives 7,74 m² (46.4%) | over 8%: room marked unverified, polygon from real26.dwg kept |
| c_037 | dimension_vs_measured | L-1 | real26.dwg: dimension text 80 vs measured 0.81 m (1.2%) | kept measured geometry (DWG) |
| c_038 | dimension_vs_measured | w_L0_040 | real26.dwg: dimension text 4 vs measured 1.50 m (166.2%) | kept measured geometry (DWG) |
| c_039 | dimension_vs_measured | w_L0_040 | real26.dwg: dimension text 5 vs measured 1.50 m (232.5%) | kept measured geometry (DWG) |
| c_040 | dimension_vs_measured | w_L0_040 | real26.dwg: dimension text 6 vs measured 1.50 m (298.8%) | kept measured geometry (DWG) |
| c_041 | dimension_vs_measured | w_L0_040 | real26.dwg: dimension text 7 vs measured 1.51 m (365.0%) | kept measured geometry (DWG) |
| c_042 | dimension_vs_measured | w_L0_040 | real26.dwg: dimension text 150 vs measured 1.51 m (9843.7%) | kept measured geometry (DWG) |
| c_043 | dimension_vs_measured | L0 | real26.dwg: dimension text 120 vs measured 1.21 m (9780.6%) | kept measured geometry (DWG) |
| c_044 | dimension_vs_measured | w_L1_012 | real26.dwg: dimension text 1 vs measured 1.30 m (22.8%) | kept measured geometry (DWG) |
| c_045 | dimension_vs_measured | w_L2_012 | real26.dwg: dimension text 1 vs measured 1.30 m (22.8%) | kept measured geometry (DWG) |
| c_046 | dimension_vs_measured | w_L3_012 | real26.dwg: dimension text 1 vs measured 1.30 m (22.8%) | kept measured geometry (DWG) |
| c_047 | outline_mismatch | L0, L-1 | Outer wall outline of Bodrum Kat differs from Zemin Kat by up to 1.599 m (areas 105.68 / 111.98 m²) | unresolved: each level kept as drawn |
| c_048 | outline_mismatch | L0, L1 | Outer wall outline of 1. Normal Kat differs from Zemin Kat by up to 2.600 m (areas 105.68 / 124.23 m²) | unresolved: each level kept as drawn |
| c_049 | outline_mismatch | L0, L2 | Outer wall outline of 2. Normal Kat differs from Zemin Kat by up to 2.600 m (areas 105.68 / 124.23 m²) | unresolved: each level kept as drawn |
| c_050 | outline_mismatch | L0, L3 | Outer wall outline of 3. Normal Kat differs from Zemin Kat by up to 2.600 m (areas 105.68 / 124.24 m²) | unresolved: each level kept as drawn |
| c_051 | type_disagreement | sy_L0_004 | f_L0_012: the AI passes typed it floor_lamp, the drawing shows a room_number (circle 0.40 m across with the number '5' inside: a room-number tag) | moved to building.symbols (trust order: vector geometry > AI) |
| c_052 | type_disagreement | sy_L1_003 | f_L1_024: the AI passes typed it sofa, the drawing shows a other (drawn on the 'SERAMİK TARAMA' layer(s): other, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_053 | type_disagreement | sy_L1_004 | f_L1_025: the AI passes typed it sofa, the drawing shows a other (drawn on the 'SERAMİK TARAMA' layer(s): other, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_054 | type_disagreement | sy_L1_005 | f_L1_026: the AI passes typed it sofa, the drawing shows a other (drawn on the 'SERAMİK TARAMA' layer(s): other, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_055 | type_disagreement | sy_L1_009 | f_L1_033: the AI passes typed it floor_lamp, the drawing shows a room_number (circle 0.40 m across with the number '1' inside: a room-number tag) | moved to building.symbols (trust order: vector geometry > AI) |
| c_056 | type_disagreement | sy_L2_002 | f_L2_012: the AI passes typed it stove, the drawing shows a other (drawn on the 'frame§door' layer(s): door, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_057 | type_disagreement | sy_L2_003 | f_L2_025: the AI passes typed it sofa, the drawing shows a other (drawn on the 'SERAMİK TARAMA' layer(s): other, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_058 | type_disagreement | sy_L2_004 | f_L2_026: the AI passes typed it sofa, the drawing shows a other (drawn on the 'SERAMİK TARAMA' layer(s): other, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_059 | type_disagreement | sy_L2_005 | f_L2_027: the AI passes typed it sofa, the drawing shows a other (drawn on the 'SERAMİK TARAMA' layer(s): other, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_060 | type_disagreement | sy_L2_009 | f_L2_034: the AI passes typed it floor_lamp, the drawing shows a room_number (circle 0.40 m across with the number '2' inside: a room-number tag) | moved to building.symbols (trust order: vector geometry > AI) |
| c_061 | type_disagreement | sy_L3_003 | f_L3_027: the AI passes typed it sofa, the drawing shows a other (drawn on the 'SERAMİK TARAMA' layer(s): other, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_062 | type_disagreement | sy_L3_004 | f_L3_028: the AI passes typed it sofa, the drawing shows a other (drawn on the 'SERAMİK TARAMA' layer(s): other, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_063 | type_disagreement | sy_L3_005 | f_L3_029: the AI passes typed it sofa, the drawing shows a other (drawn on the 'SERAMİK TARAMA' layer(s): other, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_064 | type_disagreement | sy_L3_009 | f_L3_035: the AI passes typed it floor_lamp, the drawing shows a room_number (circle 0.40 m across with the number '3' inside: a room-number tag) | moved to building.symbols (trust order: vector geometry > AI) |
| c_065 | symbol_type_disagreement | f_L-1_008 | f_L-1_008: sym_L-1_004: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) table_dining | unresolved: the drawn footprint is kept as unknown, unverified |
| c_066 | symbol_type_disagreement | f_L-1_010 | f_L-1_010: sym_L-1_006: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bench, pass 2 (zai-org/GLM-4.6V-Flash) wardrobe | unresolved: the drawn footprint is kept as unknown, unverified |
| c_067 | symbol_type_disagreement | f_L-1_012 | f_L-1_012: sym_L-1_008: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) potted_plant | unresolved: the drawn footprint is kept as unknown, unverified |
| c_068 | symbol_type_disagreement | f_L0_010 | f_L0_010: sym_L0_003: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_069 | symbol_type_disagreement | f_L0_013 | f_L0_013: sym_L0_006: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) bar_stool | unresolved: the drawn footprint is kept as unknown, unverified |
| c_070 | symbol_type_disagreement | f_L1_012 | f_L1_012: sym_L1_001: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) stove, pass 2 (zai-org/GLM-4.6V-Flash) kitchen_counter | unresolved: the drawn footprint is kept as unknown, unverified |
| c_071 | symbol_type_disagreement | f_L1_014 | f_L1_014: sym_L1_003: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bed_double, pass 2 (zai-org/GLM-4.6V-Flash) bed_single | unresolved: the drawn footprint is kept as unknown, unverified |
| c_072 | symbol_type_disagreement | f_L1_019 | f_L1_019: sym_L1_008: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) potted_plant | unresolved: the drawn footprint is kept as unknown, unverified |
| c_073 | symbol_type_disagreement | f_L1_020 | f_L1_020: sym_L1_011: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) stair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_074 | symbol_type_disagreement | f_L1_027 | f_L1_027: sym_L1_018: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) sofa, pass 2 (zai-org/GLM-4.6V-Flash) table_coffee | unresolved: the drawn footprint is kept as unknown, unverified |
| c_075 | symbol_type_disagreement | f_L1_029 | f_L1_029: sym_L1_020: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) not_furniture, pass 2 (zai-org/GLM-4.6V-Flash) shoe_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_076 | symbol_type_disagreement | f_L1_034 | f_L1_034: sym_L1_025: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_077 | symbol_type_disagreement | f_L1_035 | f_L1_035: sym_L1_026: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_078 | symbol_type_disagreement | f_L2_014 | f_L2_014: sym_L2_003: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bed_double, pass 2 (zai-org/GLM-4.6V-Flash) bed_single | unresolved: the drawn footprint is kept as unknown, unverified |
| c_079 | symbol_type_disagreement | f_L2_016 | f_L2_016: sym_L2_005: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) nightstand, pass 2 (zai-org/GLM-4.6V-Flash) floor_lamp | unresolved: the drawn footprint is kept as unknown, unverified |
| c_080 | symbol_type_disagreement | f_L2_018 | f_L2_018: sym_L2_007: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) nightstand, pass 2 (zai-org/GLM-4.6V-Flash) floor_lamp | unresolved: the drawn footprint is kept as unknown, unverified |
| c_081 | symbol_type_disagreement | f_L2_020 | f_L2_020: sym_L2_010: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) kitchen_counter, pass 2 (zai-org/GLM-4.6V-Flash) table_coffee | unresolved: the drawn footprint is kept as unknown, unverified |
| c_082 | symbol_type_disagreement | f_L2_021 | f_L2_021: sym_L2_012: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_083 | symbol_type_disagreement | f_L2_028 | f_L2_028: sym_L2_019: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) sofa, pass 2 (zai-org/GLM-4.6V-Flash) table_coffee | unresolved: the drawn footprint is kept as unknown, unverified |
| c_084 | symbol_type_disagreement | f_L2_035 | f_L2_035: sym_L2_026: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_085 | symbol_type_disagreement | f_L2_036 | f_L2_036: sym_L2_027: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_086 | symbol_type_disagreement | f_L3_014 | f_L3_014: sym_L3_001: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bed_double, pass 2 (zai-org/GLM-4.6V-Flash) bed_single | unresolved: the drawn footprint is kept as unknown, unverified |
| c_087 | symbol_type_disagreement | f_L3_016 | f_L3_016: sym_L3_003: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) nightstand, pass 2 (zai-org/GLM-4.6V-Flash) floor_lamp | unresolved: the drawn footprint is kept as unknown, unverified |
| c_088 | symbol_type_disagreement | f_L3_019 | f_L3_019: sym_L3_006: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) potted_plant | unresolved: the drawn footprint is kept as unknown, unverified |
| c_089 | symbol_type_disagreement | f_L3_022 | f_L3_022: sym_L3_009: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) kitchen_counter, pass 2 (zai-org/GLM-4.6V-Flash) table_coffee | unresolved: the drawn footprint is kept as unknown, unverified |
| c_090 | symbol_type_disagreement | f_L3_023 | f_L3_023: sym_L3_010: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_091 | symbol_type_disagreement | f_L3_030 | f_L3_030: sym_L3_017: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) sofa, pass 2 (zai-org/GLM-4.6V-Flash) table_coffee | unresolved: the drawn footprint is kept as unknown, unverified |
| c_092 | symbol_type_disagreement | f_L3_036 | f_L3_036: sym_L3_024: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_093 | symbol_type_disagreement | f_L3_037 | f_L3_037: sym_L3_025: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_094 | other | r_L1_hol_2 | r_L1_hol_2: one face holds the room names 'Hol' and 'GİRİŞİ' | unresolved: first label kept, room unverified |
| c_095 | other | r_L2_hol_2 | r_L2_hol_2: one face holds the room names 'Hol' and 'GİRİŞİ' | unresolved: first label kept, room unverified |
| c_096 | other | r8 | sheets.json sc_003: section r8 draws 3 slab bands, the plans 5 levels | bands mapped bottom-up; unmatched levels assumed |
| c_097 | symbol_front_disagreement | f_L-1_010 | f_L-1_010: sym_L-1_006: AI front [268.5, 358.5] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 268.5 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_098 | symbol_front_disagreement | f_L-1_011 | f_L-1_011: sym_L-1_007: AI front [178.5] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 268.5 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_099 | symbol_front_disagreement | f_L0_011 | f_L0_011: sym_L0_004: AI front [178.5, 268.5] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 88.5 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_100 | symbol_front_disagreement | f_L1_012 | f_L1_012: sym_L1_001: AI front [180.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_101 | symbol_front_disagreement | f_L1_015 | f_L1_015: sym_L1_004: AI front [90.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_102 | symbol_front_disagreement | f_L1_016 | f_L1_016: sym_L1_005: AI front [111.36] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) top) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_103 | symbol_front_disagreement | f_L1_018 | f_L1_018: sym_L1_007: AI front [90.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_104 | symbol_front_disagreement | f_L1_019 | f_L1_019: sym_L1_008: AI front [114.388] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) top) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_105 | symbol_front_disagreement | f_L1_021 | f_L1_021: sym_L1_012: AI front [270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 0 deg (head = side with >= 2 small closed shapes) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_106 | symbol_front_disagreement | f_L1_028 | f_L1_028: sym_L1_019: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_107 | symbol_front_disagreement | f_L1_031 | f_L1_031: sym_L1_022: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_108 | symbol_front_disagreement | f_L1_035 | f_L1_035: sym_L1_026: AI front [90.0] (pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 180 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_109 | symbol_front_disagreement | f_L2_012 | f_L2_012: sym_L2_001: AI front [0.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_110 | symbol_front_disagreement | f_L2_015 | f_L2_015: sym_L2_004: AI front [90.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_111 | symbol_front_disagreement | f_L2_016 | f_L2_016: sym_L2_005: AI front [201.36] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_112 | symbol_front_disagreement | f_L2_018 | f_L2_018: sym_L2_007: AI front [341.959] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_113 | symbol_front_disagreement | f_L2_019 | f_L2_019: sym_L2_008: AI front [90.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_114 | symbol_front_disagreement | f_L2_022 | f_L2_022: sym_L2_013: AI front [270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 0 deg (head = side with >= 2 small closed shapes) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_115 | symbol_front_disagreement | f_L2_029 | f_L2_029: sym_L2_020: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_116 | symbol_front_disagreement | f_L2_032 | f_L2_032: sym_L2_023: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_117 | symbol_front_disagreement | f_L2_036 | f_L2_036: sym_L2_027: AI front [90.0] (pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 180 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_118 | symbol_front_disagreement | f_L3_015 | f_L3_015: sym_L3_002: AI front [90.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_119 | symbol_front_disagreement | f_L3_016 | f_L3_016: sym_L3_003: AI front [201.36] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_120 | symbol_front_disagreement | f_L3_018 | f_L3_018: sym_L3_005: AI front [90.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_121 | symbol_front_disagreement | f_L3_019 | f_L3_019: sym_L3_006: AI front [114.388] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) top) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_122 | symbol_front_disagreement | f_L3_024 | f_L3_024: sym_L3_011: AI front [270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 0 deg (head = side with >= 2 small closed shapes) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_123 | symbol_front_disagreement | f_L3_037 | f_L3_037: sym_L3_025: AI front [90.0] (pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 270 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_124 | unit_mismatch | r1, r2, r3, r4, r5, r6, r7, r8, r9, r10, r11, r12, r13, r14, r15, r16, r17 | sheets.json sc_001: real26.dwg: $INSUNITS 4 says mm, but the 296 dimension(s) print their lengths in mm or cm and area_labels, door_widths, text_height agree on cm: cm used | cm used (user decision 8 of 8 Oct 2026: >= 2 independent checks agree) |
| c_125 | repeated_title | r4, r17 | sheets.json sc_002: the title 'ZEMİN KAT PLANI' stands on r4, r17; plan features of the drawing itself: r4 (box 21.3 x 30.0 m within 0.30 m of a sibling plan, 97 wall pairs (siblings 130), 5 door swings (siblings 9)); not: r17 (r17 a schedule of areas) | plan and level base: r4; r17 class schedule (never a level);  |
| c_126 | storey_height_mismatch | L-1, L0, f_L-1_001 | L0 stands 3.10 m above L-1 (the section), but no stair of L-1 climbs that at 0.15-0.19 m a riser: f_L-1_001 (8 lines: 1.05-1.90 m) | unresolved: the section's storey kept (the floor marks (-3.10 / +0.00: 3.10 m) do not settle it) |
| c_127 | level_mark_mismatch | d_L0_001, lm_008 | d_L0_001: the landing mark +0.05(78.05) (-0.55 m) and the door's floor (+0.00 m) differ | the landing at the mark, a step at the door |

## Sheets

The sheets stage split every sheet into drawing regions and classified them before any wall was read. 17 regions (use: exterior 6, heights 3, ignored 3, read 5). A region is read only when its class says it is a plan; everything else is ignored with its reason, never guessed.

Full analysis: [sheets_report.md](sheets_report.md).

Regions:

| region | file | class | decided by | status | level | variant | use |
|---|---|---|---|---|---|---|---|
| r1 | real26.dwg | site_plan | title (0.99) | verified | - | - | exterior |
| r2 | real26.dwg | site_plan | title (0.99) | verified | - | - | exterior |
| r3 | real26.dwg | floor_plan | title (0.99) | verified | L-1 | base | read |
| r4 | real26.dwg | floor_plan | title (0.99) | verified | L0 | base | read |
| r5 | real26.dwg | floor_plan | title (0.99) | verified | L1 | base | read |
| r6 | real26.dwg | floor_plan | title (0.99) | verified | L2 | base | read |
| r7 | real26.dwg | floor_plan | title (0.99) | verified | L3 | base | read |
| r8 | real26.dwg | section | title (0.99) | verified | - | - | heights |
| r9 | real26.dwg | section | title (0.99) | verified | - | - | heights |
| r10 | real26.dwg | elevation | title (0.99) | verified | - | - | exterior |
| r11 | real26.dwg | elevation | title (0.99) | verified | - | - | exterior |
| r12 | real26.dwg | site_plan | geometry (0.70) | verified | - | - | exterior |
| r13 | real26.dwg | detail | title (0.99) | verified | - | - | ignored (detail drawing) |
| r14 | real26.dwg | site_plan | geometry (0.70) | verified | - | - | exterior |
| r15 | real26.dwg | detail | title (0.99) | verified | - | - | ignored (detail drawing) |
| r16 | real26.dwg | section | title (0.99) | verified | - | - | heights |
| r17 | real26.dwg | schedule | geometry (0.70) | verified | - | - | ignored (schedule of areas (a table: never a level, never the registration reference)) |

Levels and their alternative plans (a variant group):

| level | label | kind | base region | alternatives |
|---|---|---|---|---|
| L-1 | Bodrum Kat | basement | r3 | - |
| L0 | Zemin Kat | floor | r4 | - |
| L1 | 1. Normal Kat | floor | r5 | - |
| L2 | 2. Normal Kat | floor | r6 | - |
| L3 | 3. Normal Kat | floor | r7 | - |

Variants (the base building and one per alternative plan):

| variant | label | levels | regions |
|---|---|---|---|
| base | Base | L-1, L0, L1, L2, L3 | r3, r4, r5, r6, r7 |

Section regions (heights): r8.

Strays (entities far from every drawing, ignored): 0.

Unit check (the drawing unit against the room-area labels, the level marks and the door widths):

| file | format | metres per unit | method | checks | conflict |
|---|---|---|---|---|---|
| real26.dwg | dwg | 0.01 | unit_check | area_labels cm 0.69 (92); level_marks None 0.19 (13672); door_widths cm 0.98 (45); wall_thickness None 0.43 (5334); text_height None - (3884); dimensions None 0.83 (296) | $INSUNITS 4 says mm, but the 296 dimension(s) print their lengths in mm or cm and area_labels, door_widths, text_height agree on cm: cm used |

Conflicts:

| id | kind | description | resolution |
|---|---|---|---|
| sc_001 | unit_mismatch | real26.dwg: $INSUNITS 4 says mm, but the 296 dimension(s) print their lengths in mm or cm and area_labels, door_widths, text_height agree on cm: cm used | cm used (user decision 8 of 8 Oct 2026: >= 2 independent checks agree) |
| sc_002 | repeated_title | the title 'ZEMİN KAT PLANI' stands on r4, r17; plan features of the drawing itself: r4 (box 21.3 x 30.0 m within 0.30 m of a sibling plan, 97 wall pairs (siblings 130), 5 door swings (siblings 9)); not: r17 (r17 a schedule of areas) | plan and level base: r4; r17 class schedule (never a level);  |
| sc_003 | other | section r8 draws 3 slab bands, the plans 5 levels | bands mapped bottom-up; unmatched levels assumed |

Debug images (every region boxed and labelled with class, level and variant):

- [debug/real26_dwg_s1.jpg](debug/real26_dwg_s1.jpg)

Sheet warnings:

- real26.dwg r12: its title 'KANAL DETAYI  Ö:1/20' titles another drawing too and it carries site evidence (site_words, street_words) and does not look like the sheet's plans: the site plan (the title is a key drawing's caption)
- real26.dwg r14: its title 'KANAL DETAYI  Ö:1/20' titles another drawing too and it carries site evidence (site_words, street_words) and does not look like the sheet's plans: the site plan (the title is a key drawing's caption)
- real26.dwg r17: 'ZEMİN KAT PLANI' is a schedule of areas, not a plan: no wall test, no door swing, 70 area texts against 33 room labels; 15 wall pairs against 130 on the sheet's plans, its box is not their size (class schedule, never a level)
- the reasoning reader's decisions were made on a reading of commit 17b99983; this reading is of c69de682: each pinned region is matched by its box and title before it is applied
- section r8: the level marks +15.37, +12.78, +17.38, +11.86, +11.86, +11.86, +11.86, +11.86, +15.37, +12.78 lie off the line of its other marks (absolute levels): left out of the storey fit
- section r9: the level marks +15.37, +15.37 lie off the line of its other marks (absolute levels): left out of the storey fit
- registration: r5: the lift core fits the reference's with an RMS of 0.124 m (over 0.1 m): not used
- registration: r6: the lift core fits the reference's with an RMS of 0.131 m (over 0.1 m): not used
- registration: r7: the lift core fits the reference's with an RMS of 0.117 m (over 0.1 m): not used
- the largest drawn polylines of the plans differ in size: r3 (L-1) LWPOLYLINE:A8FD on dim_int 12.66 x 9.27 m (closed); r4 (L0) LWPOLYLINE:A2E0 on text_material 4.81 x 1.40 m (closed); r5 (L1) LWPOLYLINE:A973 on SERAMİK TARAMA 5.04 x 2.61 m (closed); r6 (L2) LWPOLYLINE:15161 on SERAMİK TARAMA 5.04 x 2.61 m (closed); r7 (L3) LWPOLYLINE:19D49 on ANTED 13.81 x 10.41 m (closed); the registered outlines (all long strokes, columns included) give residuals r3 0.1618, r5 0.0824, r6 0.0824, r7 0.0824 m; each level is kept as drawn
- sections: the reference plan r4 is drawn in a frame: the cut-axis check uses its building outline 12.67 x 9.66 m, not the frame 21.28 x 30.00 m
- 3 sections: heights from r8; r9, r16 not read for heights
- section r8: its cut marks 'A' found by their geometry on r3 (no line on a cut-line layer): the cut runs along x at 15.62 m
- section r8: 3 slab bands for 5 plan levels: the lowest 3 levels mapped bottom-up, the rest assumed
- section r8: no level mark at the ground floor's slab top: marks used as cross-checks of differences only
- section r8: 62.24 m wide, no outline extent fits; the cut line on r3 gives the axis x
- heights from the storeys the sections name at their floor marks: L-1: floor -2.50 m (section mark) -> z -3.10 m; L0: floor +0.60 m (section mark) -> z +0.00 m; L1: floor +4.02 m (section mark) -> z +3.42 m; L2: floor +6.94 m (section mark) -> z +6.34 m; L3: floor +9.86 m (section mark) -> z +9.26 m; no slab band of a slab's thickness at the floor mark of L-1, L0, L1, L2, L3: their slab thickness assumed (the bands are matched to the storeys by height, not by order)
- ground moved -8.54 m into the storey marks' frame (the section's level marks)
- roof: section r9 draws 31 slanted lines over its top slab band; a run of 2 piece(s) of 24.2 degrees spans 5.1 m, rising from +12.78 to +15.07, and the mark +16.36 (repeated, no line at it) stands 1.29 m over its high end: a pitched roof, its ridge at that mark; the margin is 0.75 m (the repeated mark +15.37 stands 0.30 m over the run and is under it: no ridge); the lowest of 2 ridge candidates is taken, the others listed (both are tuned on one project: open user decision)
- site plan r1: no closed outline of the building's size (21.28 x 30.00 m) fits: not registered
- site plan r1: not registered onto the building (no outline of the building's size found): its plot, areas and trees are not used; labels listed
- site plan r1: north arrow drawn but the site plan is not registered: north unknown
- site plan r14: no closed outline of the building's size (21.28 x 30.00 m) fits: not registered
- site plan r14: not registered onto the building (no outline of the building's size found): its plot, areas and trees are not used; labels listed
- site plan r14: north arrow drawn but the site plan is not registered: north unknown
- site plan r2: no closed outline of the building's size (21.28 x 30.00 m) fits: not registered
- site plan r2: not registered onto the building (no outline of the building's size found): its plot, areas and trees are not used; labels listed
- site plan r2: north arrow drawn but the site plan is not registered: north unknown
- site plan r12: no closed outline of the building's size (21.28 x 30.00 m) fits: not registered
- site plan r12: not registered onto the building (no outline of the building's size found): its plot, areas and trees are not used; labels listed
- site plan r12: north arrow drawn but the site plan is not registered: north unknown
- elevation r10: hatch HATCH:D8DE lies below the ground floor's level (z -7.51 to -1.15 m): terrain or foundation, not a facade
- elevation r11: no side in its title: its facade entries are listed for side 'all' (not mapped onto a side)
- elevation r11: hatch HATCH:D8E1 lies below the ground floor's level (z -7.49 to -0.60 m): terrain or foundation, not a facade
- roof storey (inferred): section r8 prints 'ÇATI A. PİYESİ' at the floor mark +12.78 (on a floor line), 2.92 m over the floor of L3, and no plan of it is read: the storey is built from the typical outline of L3 (inferred; a plan of it replaces it)
- roof features listed, not built: housing ASANSÖR VE MERDİVEN KULESİ; dormer_group r10; dormer_group r11

## Building

The whole building as it was read and built: every level stacked on one frame with its slabs, the roof over the top level, the facade and the site. Each height says whether a document gave it or it was assumed (never silently).

Levels:

| level | label | kind | floor level | ceiling height | variant | region |
|---|---|---|---|---|---|---|
| L-1 | Bodrum Kat | basement | -3,10 m (section) | 2,90 m (assumed_default) | base | r3 |
| L0 | Zemin Kat | floor | 0,00 m (section) | 3,22 m (assumed_default) | base | r4 |
| L1 | 1. Normal Kat | floor | 3,42 m (section) | 2,72 m (assumed_default) | base | r5 |
| L2 | 2. Normal Kat | floor | 6,34 m (section) | 2,72 m (assumed_default) | base | r6 |
| L3 | 3. Normal Kat | floor | 9,26 m (section) | 2,72 m (assumed_default) | base | r7 |
| L4 | Çatı Arası Piyesi | attic | 12,18 m (section) | 2,72 m (assumed_default) | base | - |

Variants:

| variant | label | levels | rooms changed | outside changed |
|---|---|---|---|---|
| base | Base | L-1, L0, L1, L2, L3 | 0 | no |

Heights (drawn = read from a document; assumed = a default, listed again under Assumed values):

| item | value | state | from | note |
|---|---|---|---|---|
| L-1 ceiling height | 2,90 m | assumed | assumed_default | - |
| L-1 floor level | -3,10 m | drawn | section | - |
| L-1 floor to floor | 3,10 m | drawn | vector | the next storey's floor mark less this one |
| L0 ceiling height | 3,22 m | assumed | assumed_default | - |
| L0 floor level | 0,00 m | drawn | section | - |
| L0 floor to floor | 3,42 m | drawn | vector | the next storey's floor mark less this one |
| L1 ceiling height | 2,72 m | assumed | assumed_default | - |
| L1 floor level | 3,42 m | drawn | section | - |
| L1 floor to floor | 2,92 m | drawn | vector | the next storey's floor mark less this one |
| L2 ceiling height | 2,72 m | assumed | assumed_default | - |
| L2 floor level | 6,34 m | drawn | section | - |
| L2 floor to floor | 2,92 m | drawn | vector | the next storey's floor mark less this one |
| L3 ceiling height | 2,72 m | assumed | assumed_default | - |
| L3 floor level | 9,26 m | drawn | section | - |
| L3 floor to floor | 2,92 m | drawn | vector | the next storey's floor mark less this one |
| L4 ceiling height | 2,72 m | assumed | assumed_default | - |
| L4 floor level | 12,18 m | drawn | section | - |
| sl_L-1 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L0 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L1 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L2 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L3 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L4 thickness | 0,20 m | assumed | assumed_default | - |
| roof eaves height | 12,18 m | drawn | vector | the printed mark +12.78 of section r9 (eaves of the sloped top) less the ground floor's +0.60 |
| roof ridge height | 15,76 m | drawn | vector | the printed mark +16.36 of section r9 (ridge of the sloped top) less the ground floor's +0.60 |

Slabs:

| slab | carries level | top | thickness | from | stair voids | variants | status |
|---|---|---|---|---|---|---|---|
| sl_L-1 | L-1 | -3,10 m | 0,20 m | assumed_default | 0 | all | assumed |
| sl_L0 | L0 | 0,00 m | 0,20 m | assumed_default | 1 | all | assumed |
| sl_L1 | L1 | 3,42 m | 0,20 m | assumed_default | 2 | all | assumed |
| sl_L2 | L2 | 6,34 m | 0,20 m | assumed_default | 1 | all | assumed |
| sl_L3 | L3 | 9,26 m | 0,20 m | assumed_default | 1 | all | assumed |
| sl_L4 | L4 | 12,18 m | 0,20 m | assumed_default | 2 | all | assumed |

Roof:

- type hip (section)
- over level L4
- eaves 12,18 m (drawn)
- ridge 15,76 m (drawn)
- 0 planes, 0 opening(s)
- covering not drawn (outside look: see Exterior views)

Assumed for the roof: hip/gable choice across the section (section r9 draws 31 slanted lines over its top slab band; a run of 2 piece(s) of 24.2 degrees spans 5.1 m, rising from +12.78 to +15.07, and the mark +16.36 (repeated, no line at it) stands 1.29 m over its high end: a pitched roof, its ridge at that mark; the margin is 0.75 m (the repeated mark +15.37 stands 0.30 m over the run and is under it: no ridge); the lowest of 2 ridge candidates is taken, the others listed (both are tuned on one project: open user decision); no roof plan read); the ridge is the lowest of the marks +16.36, +16.71 (the others are listed); outline (the outer walls + overhang); the roof stands over L4, the roof storey the sections name (inferred).

Facade:

| elevation | title | side | windows | doors | plan check |
|---|---|---|---|---|---|
| r10 | ÖN GÖRÜNÜŞ | front | 17 | 0 | matched 14, missing 2, extra 3, plan_windows 14, plan_doors 2, walls ['w_L-1_003', 'w_L-1_013', 'w_L-1_014', 'w_L-1_015', 'w_L0_005', 'w_L0_024', 'w_L0_025', 'w_L0_026', 'w_L0_027', 'w_L0_028', 'w_L0_029', 'w_L0_040', 'w_L1_002', 'w_L1_005', 'w_L1_006', 'w_L2_002', 'w_L2_005', 'w_L2_006', 'w_L3_002', 'w_L3_005', 'w_L3_006'] |
| r11 | YAN GÖRÜNÜŞ | all | 8 | 0 | - |

Site:

- plot not drawn
- 0 paving area(s), 0 grass, 0 parking built
- 0 boundary wall(s), 29 decor item(s) built
- 6 labelled area(s), 6 recorded only (label, not built)
- terrain planar, 5 light well(s)

Levels and ground (Milestone 12):

- 15 level mark(s) read (floor 10, ground_finished 4, threshold 1); 10 mark symbol(s) taken out of the furniture
- datum ±0.00 = 0.60 m (drawn)
- ground from: marks; terrain planar
- plinth top 0,00 m (inferred)

| Door | Threshold | Ground | Rise | Solution | Main |
|---|---|---|---|---|---|
| d_L0_001 | 0,00 m | -1,12 m | 0,57 m | steps (4 x 0.141 m) |  |
| d_L0_003 | 0,00 m | -1,20 m | 1,20 m | steps (7 x 0.171 m) | yes |
| d_L0_005 | 0,00 m | -1,10 m | 1,10 m | steps (7 x 0.157 m) |  |

Inferred (listed, CLAUDE.md evidence rules):

- stair f_L0_007 kind: stair f_L0_007 on L0 is a flight of 7 steps of 0.171 m (1.20 m), not a stair to the storey above: its level marks give 1.20 m, from -1.20 to +0.00 (the storey above is 3.42 m): a flight of steps to the floor it stands on, never to the storey above
- stair f_L0_008 kind: stair f_L0_008 on L0 is a flight of 7 steps of 0.164 m (1.15 m), not a stair to the storey above: its level marks give 1.15 m, from -1.15 to +0.00 (the storey above is 3.42 m): a flight of steps to the floor it stands on, never to the storey above
- outdoor space os_L1_balkon_1: balcony 'BALKON' on L1: 2.93 m² (stated 2.92 m²), strokes; floor +3.42 m (the floor of L1 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L1_balkon_2: balcony 'BALKON' on L1: 1.88 m² (stated 1.83 m²), strokes; floor +3.42 m (the floor of L1 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges; 1 post(s) (1 drawn column(s)) (inferred)
- outdoor space os_L2_balkon_1: balcony 'BALKON' on L2: 2.93 m² (stated 2.92 m²), strokes; floor +6.34 m (the floor of L2 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L2_balkon_2: balcony 'BALKON' on L2: 1.88 m² (stated 1.83 m²), strokes; floor +6.34 m (the floor of L2 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L3_balkon_1: balcony 'BALKON' on L3: 2.92 m² (stated 2.92 m²), strokes; floor +9.26 m (the floor of L3 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L3_balkon_2: balcony 'BALKON' on L3: 1.88 m² (stated 1.83 m²), strokes; floor +9.26 m (the floor of L3 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- site symbols: annotation: 1 drawn site symbol(s) typed annotation (drawing annotation; not built): sd_L0_001
- site symbols: axis_bubble: 20 drawn site symbol(s) typed axis_bubble (a structural grid bubble (the axis label), drawing annotation; not built): sd_L0_002, sd_L0_003, sd_L0_004, sd_L0_005, sd_L0_008, sd_L0_011, sd_L0_014, sd_L0_015 ...
- site symbols: column: 1 drawn site symbol(s) typed column (a column; built with os_L1_balkon_2): sd_L0_007
- site symbols: steps: 3 drawn site symbol(s) typed steps (steps; not built): sd_L0_012, sd_L0_013, sd_L0_022
- site symbols: unidentified: 4 drawn site symbol(s) typed unidentified (an unidentified site symbol (lines); not built): sd_L0_006, sd_L0_009, sd_L0_010, sd_L0_024
- opening o_L0_002: a gap with unreadable lines in the outside wall, 1.07 m over the ground outside and no balcony or terrace drawn there: a window (sill 0.90 m, height 1.20 m, the level's windows)
- entrance d_L0_001: 0.57 m above the ground (terrain (planar)): a landing and 4 riser(s) of 0.141 m, tread 0.30 m (inferred)
- entrance d_L0_003: 1.20 m above the ground (ground mark lm_012): the drawn flight f_L0_007 of 7 steps of 0.171 m, tread 0.25 m is its way up, its top tread the landing (from documents)
- entrance d_L0_005: 1.10 m above the ground (ground mark lm_010): the drawn flight f_L0_008 of 7 steps of 0.157 m, tread 0.27 m is its way up, its top tread the landing (from documents)
- site.plinth: no SB. mark: the plinth up to the ground floor
- light_well win_L-1_001: window sill -2.20 m, ground outside -1.23 m: an open concrete light well 0.8 m deep, 7.79 m wide (no light well drawn)
- light_well win_L-1_002: window sill -2.20 m, ground outside -1.13 m: an open concrete light well 0.8 m deep, 2.62 m wide (no light well drawn); no sunken court: it lights r_L-1_dukkan_a_ait_eklenti (other), no habitable room
- light_well win_L-1_003: window sill -2.20 m, ground outside -1.11 m: an open concrete light well 0.8 m deep, 2.59 m wide (no light well drawn); no sunken court: it lights r_L-1_dukkan_a_ait_eklenti (other), no habitable room
- light_well win_L-1_004: window sill -1.40 m, ground outside -1.17 m: an open concrete light well 0.8 m deep, 2.85 m wide (no light well drawn)
- light_well win_L-1_005: window sill -1.40 m, ground outside -1.12 m: an open concrete light well 0.8 m deep, 2.20 m wide (no light well drawn)

Flagged: step and ramp numbers: secondary sources on TS 9111 (docs/milestone12.md §3.7).

## AI completion of furnished rooms (Feature 1)

Mode `furnished_rooms: complete` (assumed: furnished_rooms, furnished_rooms_keep, furnished_rooms_keep_size, render.twin_rooms). Drawn pieces keep their anchor (+-5 cm) and front (+-1 deg); the AI may change a piece's type (within the room type's types), size, height and look (it stays `from_documents`, `modified_by_ai`, with the drawn type and size recorded) and add the pieces the room type misses (`added_by_ai`, never a second main piece). Fixed equipment never changes. A change needs both AI passes.

0 change(s) applied, 46 piece(s) added, 0 wall cabinet run(s).

### Dükkan'a Ait Eklenti (r_L-1_dukkan_a_ait_eklenti, other): completed

- added f_L-1_016: desk 1.00 x 0.50 (confidence -, rule)
- added f_L-1_017: office_chair 0.60 x 0.60 (confidence -, rule)
- added f_L-1_018: armchair 0.80 x 0.80 (confidence -, rule)
- added f_L-1_019: ottoman 0.50 x 0.50 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L-1_001, f_L-1_008, f_L-1_009, f_L-1_010, f_L-1_011, f_L-1_013

### Asansör Kuyusu (r_L-1_asansor_kuyusu, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### WC (r_L-1_wc, wc): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L-1_005, f_L-1_007, f_L-1_014

### Dükkan (r_L0_dukkan, other): completed

- added f_L0_017: desk 0.90 x 0.50 (confidence -, rule)
- added f_L0_018: office_chair 0.60 x 0.60 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_001

### Asansör (r_L0_asansor, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Merdiven (r_L0_merdiven, stair): skipped (stair room: never furnished by AI)

No change, no addition.

### Dükkan (r_L0_dukkan_2, other): completed

- added f_L0_019: desk 1.20 x 0.60 (confidence -, rule)
- added f_L0_020: office_chair 0.60 x 0.60 (confidence -, rule)
- added f_L0_021: armchair 0.80 x 0.80 (confidence -, rule)
- added f_L0_022: ottoman 0.50 x 0.50 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_011, f_L0_014

### WC (r_L0_wc, wc): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_005, f_L0_009, f_L0_015

### Salon (r_L1_salon, living): completed

- added f_L1_044: table_coffee 1.20 x 0.70 (confidence -, rule)
- added f_L1_045: armchair 0.80 x 0.80 (confidence -, rule)
- added f_L1_046: floor_lamp 0.40 x 0.40 (confidence -, rule)
- added f_L1_047: table_dining 0.90 x 0.70 (confidence -, rule)
- added f_L1_048: chair 0.45 x 0.45 (confidence -, rule)
- added f_L1_049: chair 0.45 x 0.45 (confidence -, rule)
- added f_L1_050: bookshelf 1.00 x 0.35 (confidence -, rule)
- added f_L1_051: potted_plant 0.45 x 0.45 (confidence -, rule)
- added f_L1_052: armchair 0.80 x 0.80 (confidence -, rule)
- added f_L1_053: ottoman 0.50 x 0.50 (confidence -, rule)

### Çocuk Odası (r_L1_cocuk_odasi, bedroom): completed

- added f_L1_054: desk 1.00 x 0.50 (confidence -, rule)
- added f_L1_055: office_chair 0.60 x 0.60 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_007, f_L1_021, f_L1_022

### Yatak Odası (r_L1_yatak_odasi, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_006, f_L1_017, f_L1_018, f_L1_019

### WC (r_L1_wc, wc): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_003, f_L1_004, f_L1_034, f_L1_035

### Wc+banyo (r_L1_wc_banyo, wc): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_008, f_L1_010, f_L1_032

### Ebeveyn Banyo (r_L1_ebeveyn_banyo, bathroom): completed (nothing fits: bathroom_set: no candidate position fits the room; bathroom_set: no candidate position fits the room)

- not placed bathroom_set: no free place passed the placer checks (no candidate position fits the room)
- not placed bathroom_set: no free place passed the placer checks (no candidate position fits the room)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_028

### Asansör (r_L1_asansor, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Yatak Odası (r_L1_yatak_odasi_2, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_005, f_L1_014, f_L1_015, f_L1_016

### Hol (r_L1_hol_2, hall): completed (no groups for this room (hall 9.8 m²: nothing))

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_011, f_L1_036, f_L1_040, f_L1_042

### Mutfak (r_L1_mutfak, kitchen): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_001, f_L1_009, f_L1_013, f_L1_037, f_L1_038, f_L1_039, f_L1_041

### Salon (r_L2_salon, living): completed

- added f_L2_045: table_coffee 1.20 x 0.70 (confidence -, rule)
- added f_L2_046: armchair 0.80 x 0.80 (confidence -, rule)
- added f_L2_047: floor_lamp 0.40 x 0.40 (confidence -, rule)
- added f_L2_048: table_dining 0.90 x 0.70 (confidence -, rule)
- added f_L2_049: chair 0.45 x 0.45 (confidence -, rule)
- added f_L2_050: chair 0.45 x 0.45 (confidence -, rule)
- added f_L2_051: bookshelf 1.00 x 0.35 (confidence -, rule)
- added f_L2_052: potted_plant 0.45 x 0.45 (confidence -, rule)
- added f_L2_053: armchair 0.80 x 0.80 (confidence -, rule)
- added f_L2_054: ottoman 0.50 x 0.50 (confidence -, rule)

### Çocuk Odası (r_L2_cocuk_odasi, bedroom): completed

- added f_L2_055: desk 1.00 x 0.50 (confidence -, rule)
- added f_L2_056: office_chair 0.60 x 0.60 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_005, f_L2_022, f_L2_023

### Yatak Odası (r_L2_yatak_odasi, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_007, f_L2_017, f_L2_018, f_L2_019

### WC (r_L2_wc, wc): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_003, f_L2_004, f_L2_035, f_L2_036

### Wc+banyo (r_L2_wc_banyo, wc): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_008, f_L2_010, f_L2_033

### Ebeveyn Banyo (r_L2_ebeveyn_banyo, bathroom): completed (nothing fits: bathroom_set: no candidate position fits the room; bathroom_set: no candidate position fits the room)

- not placed bathroom_set: no free place passed the placer checks (no candidate position fits the room)
- not placed bathroom_set: no free place passed the placer checks (no candidate position fits the room)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_029

### Asansör (r_L2_asansor, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Yatak Odası (r_L2_yatak_odasi_2, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_006, f_L2_014, f_L2_015, f_L2_016

### Hol (r_L2_hol_2, hall): completed (no groups for this room (hall 9.8 m²: nothing))

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_011, f_L2_037, f_L2_041, f_L2_043

### Mutfak (r_L2_mutfak, kitchen): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_001, f_L2_009, f_L2_013, f_L2_020, f_L2_038, f_L2_039, f_L2_040, f_L2_042

### Salon (r_L3_salon, living): completed

- added f_L3_040: table_coffee 1.20 x 0.70 (confidence -, rule)
- added f_L3_041: armchair 0.80 x 0.80 (confidence -, rule)
- added f_L3_042: floor_lamp 0.40 x 0.40 (confidence -, rule)
- added f_L3_043: table_dining 0.90 x 0.70 (confidence -, rule)
- added f_L3_044: chair 0.45 x 0.45 (confidence -, rule)
- added f_L3_045: chair 0.45 x 0.45 (confidence -, rule)
- added f_L3_046: bookshelf 1.00 x 0.35 (confidence -, rule)
- added f_L3_047: potted_plant 0.45 x 0.45 (confidence -, rule)
- added f_L3_048: armchair 0.80 x 0.80 (confidence -, rule)
- added f_L3_049: ottoman 0.50 x 0.50 (confidence -, rule)

### Çocuk Odası (r_L3_cocuk_odasi, bedroom): completed

- added f_L3_050: desk 1.00 x 0.50 (confidence -, rule)
- added f_L3_051: office_chair 0.60 x 0.60 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_009, f_L3_024, f_L3_025

### Yatak Odası (r_L3_yatak_odasi, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_007, f_L3_017, f_L3_018, f_L3_019, f_L3_038

### WC (r_L3_wc, wc): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_005, f_L3_006, f_L3_033, f_L3_036, f_L3_037

### Wc+banyo (r_L3_wc_banyo, wc): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_010, f_L3_012, f_L3_034

### Asansör (r_L3_asansor, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Mutfak (r_L3_mutfak, kitchen): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_002, f_L3_003, f_L3_011, f_L3_020, f_L3_021, f_L3_022

### Hol (r_L3_oda, hall): completed (no groups for this room (hall 3.5 m²: nothing))

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_001

### Yatak Odası (r_L3_yatak_odasi_2, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_008, f_L3_014, f_L3_015, f_L3_016

### Hol (r_L3_hol_2, hall): completed (no groups for this room (hall 7.7 m²: nothing))

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_013

## Exterior views

6 of 6 exterior view(s) of variant `base` rendered.

- contact sheet of `base`: [contact_exterior_base.jpg](contact_exterior_base.jpg)

Gate for the exterior polish: **not_validated** (exterior views stay the Cycles render): gate/gate_calibration.json missing: gate calibrate did not run or failed.

Views:

| view | kind | sides | region | final | roof | facade counts (advisory) | review |
|---|---|---|---|---|---|---|---|
| ext_1 | corner | left, front | - | cycles (gate_validation) | - | - | no |
| ext_2 | corner | right, front | - | cycles (gate_validation) | - | - | no |
| ext_3 | corner | right, front | - | cycles (gate_validation) | - | - | no |
| ext_4 | corner | left, front | - | cycles (gate_validation) | - | - | no |
| ext_5 | aerial | right, back | - | cycles (gate_validation) | - | - | no |
| ext_6 | elevation | front | r10 | cycles (gate_validation) | - | - | yes |

Outside looks (documents > brief > style > fallback; assumed ones are also listed under Assumed values):

| slot | material | colour | source | assumed | reason |
|---|---|---|---|---|---|
| facade | render | off white | fallback | yes | facade scheme (modern): render in off white (no drawing, brief or style names the facade) |
| roof | concrete_tiles | anthracite | fallback | yes | style profile exterior.roof (assumed) |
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
| real26.dwg | metric | dxf |

## Recognition (AI typing and raster labels)

Furniture type methods: ai_two_pass 6, block_name 14, group_member 2, inferred 1, level 4, rule 9. Recognition questions: 93; answer files: answers_glm-4.6v-flash.json, answers_qwen3-vl-8b.json. A type counts only when both passes agree and the drawn footprint fits the type's size range; otherwise the piece stays `unknown` and `unverified` with both answers, unless code types it afterwards (a twin, a group member, the size inference: the `agreed` column names the method).

AI-typed pieces:

| piece | room | type | agreed | status | built | answers |
|---|---|---|---|---|---|---|
| f_L1_028 | r_L1_ebeveyn_banyo | shower | yes | unverified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: shower, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: shower 0.90 |
| f_L1_031 | r_L1_wc | toilet | yes | unverified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: toilet, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: toilet, front left 0.90 |
| f_L2_029 | r_L2_ebeveyn_banyo | shower | yes | unverified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: shower, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: shower 0.90 |
| f_L2_032 | r_L2_wc | toilet | yes | unverified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: toilet, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: toilet, front left 0.90 |
| f_L3_020 | r_L3_mutfak | stair | yes | unverified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stair, front bottom 0.95; pass 2 zai-org/GLM-4.6V-Flash: stair, front left 0.90 |
| f_L3_033 | r_L3_wc | toilet | yes | unverified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: toilet, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: toilet, front left 0.90 |

## Site

The plot, paving, grass, parking and boundary walls marked built are built in the 3D scene and show in the exterior views; an area that is only a label (not built) is recorded, not built.

| id | what | detail |
|---|---|---|
| sa_L1_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L1_balkon (inferred) |
| sa_L1_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L1_balkon_2 (inferred) |
| sa_L2_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L2_balkon (inferred) |
| sa_L2_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L2_balkon_2 (inferred) |
| sa_L3_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L3_balkon (inferred) |
| sa_L3_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L3_balkon_2 (inferred) |
| - | decor | other x 29 |

## Separators

Virtual lines that split an open-plan face where two room names share it (no geometry is built; the pipeline's report.md lists the candidates it dropped):

| id | level | length | status | reason |
|---|---|---|---|---|
| o_L-1_001 | L-1 | 1,70 m | unverified | virtual separator (end-to-end, 1.70 m): two room names shared one face |
| o_L-1_002 | L-1 | 0,79 m | unverified | virtual separator (end-to-nearest, 0.79 m): two room names shared one face |
| o_L-1_003 | L-1 | 1,71 m | unverified | virtual separator (end-to-nearest, 1.71 m): two room names shared one face |
| o_L0_004 | L0 | 0,79 m | unverified | virtual separator (end-to-face, 0.79 m): two room names shared one face |
| o_L0_005 | L0 | 1,59 m | unverified | virtual separator (end-to-nearest, 1.59 m): two room names shared one face |
| o_L1_001 | L1 | 0,75 m | unverified | virtual separator (end-to-face, 0.75 m): two room names shared one face |
| o_L1_002 | L1 | 0,96 m | unverified | virtual separator (outline-edge, 0.96 m): two room names shared one face; the drawn outline of 'HOL' (7.75 m2, its printed area) |
| o_L1_003 | L1 | 1,25 m | unverified | virtual separator (end-to-nearest, 1.25 m): two room names shared one face |
| o_L1_004 | L1 | 1,67 m | unverified | virtual separator (end-to-nearest, 1.67 m): two room names shared one face |
| o_L2_001 | L2 | 0,75 m | unverified | virtual separator (end-to-face, 0.75 m): two room names shared one face |
| o_L2_002 | L2 | 0,96 m | unverified | virtual separator (outline-edge, 0.96 m): two room names shared one face; the drawn outline of 'HOL' (7.75 m2, its printed area) |
| o_L2_003 | L2 | 1,25 m | unverified | virtual separator (end-to-nearest, 1.25 m): two room names shared one face |
| o_L2_004 | L2 | 1,67 m | unverified | virtual separator (end-to-nearest, 1.67 m): two room names shared one face |
| o_L3_002 | L3 | 0,75 m | unverified | virtual separator (end-to-face, 0.75 m): two room names shared one face |
| o_L3_003 | L3 | 1,10 m | unverified | virtual separator (outline-edge, 1.10 m): two room names shared one face; the drawn outline of 'HOL' (8.92 m2, its printed area) |
| o_L3_004 | L3 | 1,21 m | unverified | virtual separator (end-to-nearest, 1.21 m): two room names shared one face |
| o_L3_005 | L3 | 1,25 m | unverified | virtual separator (end-to-nearest, 1.25 m): two room names shared one face |
| o_L3_006 | L3 | 1,70 m | unverified | virtual separator (end-to-nearest, 1.70 m): two room names shared one face |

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
- brief plan_levels: [] (default, not in brief.yaml)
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
- L-1: ceiling height 2,90 m (assumed_default)
- L0: ceiling height 3,22 m (assumed_default)
- L1: ceiling height 2,72 m (assumed_default)
- L2: ceiling height 2,72 m (assumed_default)
- L3: ceiling height 2,72 m (assumed_default)
- L4: ceiling height 2,72 m (assumed_default)
- door height 2,10 m: 3 opening(s) (d_L1_008, d_L2_008, d_L3_008)
- opening height 2,10 m: 3 opening(s) (o_L0_001, o_L3_001, o_L1_f1_1)
- opening width 0,90 m: 1 opening(s) (o_L1_f1_1)
- window height 1,20 m: 5 opening(s) (win_L-1_001, o_L0_002, win_L0_001, win_L0_002, win_L0_003)
- window height -: 8 opening(s) (win_L-1_002, win_L-1_003, win_L0_004, win_L0_005, win_L0_006, win_L1_005 ...)
- window sill height 0,90 m: 7 opening(s) (win_L-1_001, win_L0_001, win_L0_002, win_L0_003, win_L1_006, win_L2_006 ...)
- window sill height 1,70 m: 2 opening(s) (win_L-1_004, win_L-1_005)
- window sill height -: 8 opening(s) (win_L-1_002, win_L-1_003, win_L0_004, win_L0_005, win_L0_006, win_L1_005 ...)
- f_L-1_001 (stair): turn, void assumed (no UP arrow, break line or riser text drawn: the numbered treads give the rise direction and flight order; numbered treads 1-8: it rises from 1 to 8, flight(s) 1 on the numbers' riser lines, 8 treads drawn)
- f_L0_001 (stair): void assumed (no UP arrow, break line or riser text drawn: the numbered treads give the rise direction and flight order; adjusted by the numbered treads: the stair rule read 1 flight(s) of 7 line(s), risers of 0.43 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 11, 3 numbered treads (12, 3 riser lines), a L turn with 2 winder(s); it rises from 1 to 16 (drawn))
- f_L0_006 (stair): void assumed (the treads are numbered 1-19 (18 numbers): 2 straight arm(s) of 10, 3 numbered treads (11, 4 riser lines), a U turn with 5 winder(s); it rises from 1 to 19 (drawn))
- f_L0_007 (stair): void assumed (the treads are numbered 1-7 (7 numbers): 1 straight arm(s) of 7 numbered treads (7 riser lines); it rises from 1 to 7 (drawn))
- f_L0_008 (stair): void assumed (the treads are numbered 1-7 (7 numbers): 1 straight arm(s) of 7 numbered treads (7 riser lines); it rises from 1 to 7 (drawn))
- f_L1_011 (stair): void assumed (the treads are numbered 1-17 (17 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a L turn with 11 winder(s); it rises from 1 to 17 (drawn))
- f_L2_011 (stair): void assumed (the treads are numbered 1-17 (17 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a L turn with 11 winder(s); it rises from 1 to 17 (drawn))
- f_L3_001 (stair): void assumed (no UP arrow, break line or riser text drawn: the numbered treads give the rise direction and flight order; adjusted by the numbered treads: the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 8, 4 numbered treads (9, 4 riser lines), a L turn with 4 winder(s); it rises from 1 to 16 (drawn))
- f_L3_013 (stair): void assumed (the treads are numbered 1-17 (17 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a L turn with 11 winder(s); it rises from 1 to 17 (drawn))
- sl_L-1 thickness: 0,20 m (assumed_default)
- sl_L0 thickness: 0,20 m (assumed_default)
- sl_L1 thickness: 0,20 m (assumed_default)
- sl_L2 thickness: 0,20 m (assumed_default)
- sl_L3 thickness: 0,20 m (assumed_default)
- sl_L4 thickness: 0,20 m (assumed_default)
- roof: hip/gable choice across the section (section r9 draws 31 slanted lines over its top slab band; a run of 2 piece(s) of 24.2 degrees spans 5.1 m, rising from +12.78 to +15.07, and the mark +16.36 (repeated, no line at it) stands 1.29 m over its high end: a pitched roof, its ridge at that mark; the margin is 0.75 m (the repeated mark +15.37 stands 0.30 m over the run and is under it: no ridge); the lowest of 2 ridge candidates is taken, the others listed (both are tuned on one project: open user decision); no roof plan read) assumed
- roof: the ridge is the lowest of the marks +16.36, +16.71 (the others are listed) assumed
- roof: outline (the outer walls + overhang) assumed
- roof: the roof stands over L4, the roof storey the sections name (inferred) assumed
- roof covering: not drawn (the outside look decides, see below)
- site ground: flat at 0.00 m (no ground level drawn)
- outside look facade: render in off white (fallback: facade scheme (modern): render in off white (no drawing, brief or style names the facade))
- outside look roof: concrete_tiles in anthracite (fallback: style profile exterior.roof (assumed))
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
| area_light | 1 | r_L-1_asansor_kuyusu: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L-1_asansor_kuyusu |
| area_light | 1 | r_L-1_hol: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-1_hol |
| area_light | 1 | r_L-1_wc: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-1_wc |
| area_light | 1 | r_L0_asansor: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L0_asansor |
| area_light | 1 | r_L0_hol: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_hol |
| area_light | 1 | r_L0_merdiven: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_merdiven |
| area_light | 1 | r_L0_oda: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_oda |
| area_light | 1 | r_L0_oda_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L0_oda_2 |
| area_light | 1 | r_L0_wc: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_wc |
| area_light | 1 | r_L1_asansor: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L1_asansor |
| area_light | 1 | r_L1_ebeveyn_banyo: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_ebeveyn_banyo |
| area_light | 1 | r_L1_hol: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_hol |
| area_light | 1 | r_L1_hol_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_hol_2 |
| area_light | 1 | r_L1_wc: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_wc |
| area_light | 1 | r_L1_wc_banyo: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_wc_banyo |
| area_light | 1 | r_L2_asansor: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L2_asansor |
| area_light | 1 | r_L2_ebeveyn_banyo: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_ebeveyn_banyo |
| area_light | 1 | r_L2_hol: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_hol |
| area_light | 1 | r_L2_hol_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_hol_2 |
| area_light | 1 | r_L2_wc: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_wc |
| area_light | 1 | r_L2_wc_banyo: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_wc_banyo |
| area_light | 1 | r_L3_asansor: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L3_asansor |
| area_light | 1 | r_L3_ebeveyn_banyo: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_ebeveyn_banyo |
| area_light | 1 | r_L3_girisi: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_girisi |
| area_light | 1 | r_L3_hol: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_hol |
| area_light | 1 | r_L3_hol_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_hol_2 |
| area_light | 1 | r_L3_oda: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_oda |
| area_light | 1 | r_L3_wc: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_wc |
| area_light | 1 | r_L3_wc_banyo: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_wc_banyo |
| area_light | 1 | r_L4_asansor: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L4_asansor |
| area_light | 1 | r_L4_attic_1: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L4_attic_1 |
| area_light | 1 | r_L4_attic_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L4_attic_2 |
| area_light | 1 | r_L4_girisi: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L4_girisi |
| area_light | 1 | r_L4_hol: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L4_hol |
| area_light | 1 | r_L4_hol_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L4_hol_2 |
| area_light | 1 | r_L4_oda: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L4_oda |
| azimuth_deg | 1 | no north arrow: the sun 45 degrees off the main (-y) facade, so the views of it show light and shadows (docs/milestone11.md §4.1 X7; was 210) | sun |
| balustrade | 7 | one continuous balustrade per open side with newels at its turns (not drawn: assumed; modern: plate structure, glass panels under a steel handrail, steel strings (glass channel language of the house)) | furn_f_L-1_001, furn_f_L0_001, furn_f_L0_006 |
| bank:forecourt_inferred:2 | 1 | forecourt_inferred edge 2: a lawn bank of 1:3 down to the ground 0.5 m out (the ground 0.15 m under the level; a landscape architect grades the ground to the terrace where it can, no retaining wall; inferred) | site |
| bath_details | 8 | the bathroom details of the piece (UL114, UL123, UL124: LED strips, a flush plate, towels and toiletries, shower fittings) inside its own box, one mesh | furn_f_L-1_005, furn_f_L0_005, furn_f_L1_010 |
| bath_items | 3 | the floating vanity's styling (UL114 B3, UL123 B19): part of its one mesh | furn_f_L1_032, furn_f_L2_033, furn_f_L3_034 |
| bed_front | 2 | a planting bed along the house's facade, 0.8 m deep, clear of its doors, light wells and paved strips (UL248, UL249; inferred) | landscape_bed_facade_35_1, landscape_bed_facade_41_1 |
| bed_path | 4 | a planting bed beside the path, 0.6 m deep, clear of its joints and the walkways (UL248, UL249; inferred) | landscape_bed_path_d_L0_001_l_1, landscape_bed_path_d_L0_001_r_1, landscape_bed_path_d_L0_005_l_1 |
| boundary | 1 | no site plan: a low hedge on the inferred plot boundary (inferred) | site |
| canopy:d_L0_001 | 1 | no canopy over d_L0_001: r_L1_yatak_odasi_2 on the floor above reaches out over the door and shelters it (lesson UL171) | facade |
| canopy:d_L0_003 | 1 | no canopy over d_L0_003: r_L1_cocuk_odasi on the floor above reaches out over the door and shelters it (lesson UL171) | facade |
| canopy:d_L0_005 | 1 | no canopy over d_L0_005: r_L1_yatak_odasi on the floor above reaches out over the door and shelters it (lesson UL171) | facade |
| ceiling_height | 6 | building JSON: assumed_default | level_L-1, level_L0, level_L1 |
| chimney | 1 | inferred chimney (modern family: a modern pitched-roof house keeps a fireplace or a stove in its living room); no fireplace or flue drawn; over the fireplace wall w_L3_034 of the living room r_L3_salon (a solid inner wall stretch of 4.7 m with no door or window); top 16.50 m: 0.6 m over the roof within 3 m (its highest point there 15.76 m) and 0.9 m over where it leaves the roof (15.56 m), the 3-2-10 rule of thumb | chimney_1 |
| climate | 1 | the drawing's language (tr): the climate most of its houses stand in (a guess) (inferred; the species of trees and hedges follow it): banyo, cocuk, ebeveyn, merdiven, mutfak, yatak | site |
| column_design | 1 | sd_L0_007: a slender 273.0 mm round steel post on a base plate, 10.31 m tall (about 1:38); drawn a 0.81 m rect column (kept as drawn_look); the user chose slender steel posts for the house's columns (lesson UL214) | site_columns |
| context | 1 | no context drawn: 208 trees of the mediterranean climate (stone_pine 79, olive 63, cypress 38, plane 28; species inferred) in groups around the site, 64-427 m from the building's centre (the exterior cameras stand within 64 m), with open fields between them so the horizon stays in view (inferred context); far tree line 382 m out (6 x the cameras' 64 m, inside 90% of the haze reach), trees 12-20 m (never under the old 12-20 m, never over 30 m; at least 1.4 deg tall from the centre where the cap allows: they break the horizon line) | site |
| cut_through | 1 | the wall overlaps w_L0_024 at its opening win_L0_001: cut through both (a facade line drawn over a thicker wall) | w_L0_028 |
| cut_through | 1 | the wall overlaps w_L1_015 at its opening d_L1_008: cut through both (a facade line drawn over a thicker wall) | w_L1_040 |
| cut_through | 1 | the wall overlaps w_L2_015 at its opening d_L2_008: cut through both (a facade line drawn over a thicker wall) | w_L2_039 |
| door | 1 | style profile exterior.door (assumed) | exterior |
| door_frame | 1 | every door is framed (UL122): ours (the parametric door's frame round a bare leaf); architrave on the indoor face(s) [1] | d_L0_001 |
| door_frame | 25 | every door is framed (UL122): the model's own frame; architrave on the indoor face(s) [-1, 1] | d_L-1_001, d_L0_004, d_L1_001 |
| door_frame | 1 | every door is framed (UL122): the model's own frame; architrave on the indoor face(s) [1] | d_L0_003 |
| door_handles | 2 | design detail of the documented double door (black handles on both faces and 6 hinges); not in the documents | d_L1_008_handle, d_L2_008_handle |
| door_handles | 2 | design detail of the documented flush door (black handles on both faces and 3 hinges); not in the documents | d_L0_002_handle, d_L0_005_handle |
| door_handles | 1 | design detail of the documented sliding door (black rail and handle); not in the documents | d_r_L0_asansor_lift_handle |
| door_product | 2 | design detail of the documented door (the style family's door: door double (drawn operation double; the architect's double door (architect D5); a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | d_L1_008, d_L2_008 |
| door_product | 1 | design detail of the documented door (the style family's door: door flush (drawn operation swing, assumed; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | d_L0_005 |
| door_product | 1 | design detail of the documented door (the style family's door: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | d_L0_002 |
| door_side | 1 | sliding door: rooms on both sides or none and no swing_side; hung on the wall's right face | d_r_L0_asansor_lift |
| exposed_slab_roof | 1 | the part of slab sl_L1 no storey above stands on (4.6 m2 over L0, 6.2 m of free edge): a flat roof, not drawn; the style's flat covering with a 0.30 m parapet on the free edges (looks round L4) | sl_L1_roof1 |
| extra_treads | 1 | the architect (K1): the straight flight's run is longer at its foot by 9 tread(s) of its drawn going, so its risers are comfortable | furn_f_L-1_001 |
| fabric | 6 | style profile has no textiles slot; default fabric for sofas and chairs | furniture, furniture, furniture |
| facade | 1 | facade scheme (modern): render in off white (no drawing, brief or style names the facade) | exterior |
| facade_scheme | 1 | facade scheme (modern): stone_wall_ledgestone on L-1 (not drawn): the street storey and the storeys below take the base cladding (drawn as a basement level) | L-1 |
| facade_scheme | 1 | facade scheme (modern): stone_wall_ledgestone on L0 (not drawn): the street storey and the storeys below take the base cladding | L0 |
| facade_scheme | 1 | facade scheme (modern): wood_cladding framing the main entrance d_L0_003 (1.2 m wide; not drawn) | w_L0_005 |
| facade_upper_storey | 1 | the top storey L4 repeats the plan of L3 (overlap 99%, no set-back of 0.30 m): not its own volume, it keeps the facade finish of the storeys below instead of wood_cladding | L4 |
| fascia_material | 1 | pitched roof: the eaves and verge edges are a fascia board in the gutter's aluminium_anthracite (not drawn; the roof covering stretched over a 0.2 m edge read as a paper-thin sheet) | roof |
| feature_wall | 1 | headboard panel 2.48 m wide on accent wall of r_L3_yatak_odasi: the longest wall without a window (3.63 m along the room) (the room's scheme limewash:pale taupe: a limewash texture all round (R34)): the room's scheme limewash:pale taupe: a timber headboard panel wider than the bed, a ledge on top (R32) | feature_wall_r_L3_yatak_odasi |
| feature_wall | 1 | headboard panel 2.70 m wide on accent wall of r_L1_yatak_odasi_2: the longest wall without a window (5.85 m along the room) (the room's scheme limewash:warm greige: a limewash texture all round (R34)): the room's scheme limewash:warm greige: a timber headboard panel wider than the bed, a ledge on top (R32) | feature_wall_r_L1_yatak_odasi_2 |
| feature_wall | 1 | slats 2.48 m wide on accent wall of r_L1_yatak_odasi: the longest wall without a window (3.63 m along the room); the room's scheme slats:pale dusty blue (assumed: the modern style's accent colour pale dusty blue (the brief names no accent wall)): the room's scheme slats:pale dusty blue: full-height vertical wood slats over the whole free stretch (R13) | feature_wall_r_L1_yatak_odasi |
| feature_wall | 1 | slats 2.48 m wide on accent wall of r_L2_yatak_odasi: the longest wall without a window (3.63 m along the room); the room's scheme slats:pale muted sage (assumed: the modern style's accent colour pale dusty blue (the brief names no accent wall)): the room's scheme slats:pale muted sage: full-height vertical wood slats over the whole free stretch (R13) | feature_wall_r_L2_yatak_odasi |
| floor | 2 | a common area (shared hall, UL305, UL316): polished light grey marble, a lobby's floor | r_L0_dukkan_floor, r_L0_dukkan_2_floor |
| floor | 3 | large glossy porcelain tiles: the modern family's kitchen floor (K11) | r_L1_mutfak_floor, r_L2_mutfak_floor, r_L3_mutfak_floor |
| floor_pattern | 12 | assumed: the modern style lays its wood_oak_light floor in herringbone (designer value, UL106) | r_L1_salon_floor, r_L1_cocuk_odasi_floor, r_L1_yatak_odasi_floor |
| forecourt | 1 | no site plan: a 3.0 m paved forecourt from the main entrance d_L0_003 to the plot's edge, where the street comes (lesson UL252, inferred) | site |
| garden | 1 | style profile exterior.garden (assumed) | exterior |
| garden_light | 2 | a low garden light (bollard) along path path_d_L0_001, every 3.5 m beside its edge (UL248, UL249; added_by_ai; inferred); library gap: a parametric bollard | landscape_light_path_d_L0_001_1, landscape_light_path_d_L0_001_2 |
| garden_light | 2 | a low garden light (bollard) along path path_d_L0_005, every 3.5 m beside its edge (UL248, UL249; added_by_ai; inferred); library gap: a parametric bollard | landscape_light_path_d_L0_005_1, landscape_light_path_d_L0_005_2 |
| handrail | 7 | design detail on every stair side not against a wall; not in the documents | furn_f_L-1_001, furn_f_L0_001, furn_f_L0_006 |
| hedge | 7 | no site plan: a low hedge on the inferred plot boundary (inferred) | boundary_hedge_01, boundary_hedge_02, boundary_hedge_03 |
| height | 3 | door height listed as assumed in the building JSON | d_L1_008, d_L2_008, d_L3_008 |
| height | 1 | no height in the JSON; type height for kitchen_island | furn_f_L1_037 |
| height | 5 | no height in the JSON; type height for shower | furn_f_L1_008, furn_f_L1_028, furn_f_L2_008 |
| height | 3 | no height in the JSON; type height for sink_kitchen | furn_f_L1_009, furn_f_L2_009, furn_f_L3_011 |
| height | 3 | no height in the JSON; type height for stove | furn_f_L1_013, furn_f_L2_013, furn_f_L3_002 |
| height | 8 | no height in the JSON; type height for toilet | furn_f_L-1_005, furn_f_L0_005, furn_f_L1_010 |
| height | 3 | opening height listed as assumed in the building JSON | o_L0_001, o_L1_f1_1, o_L3_001 |
| height | 1 | opening height not in the JSON; default | o_L0_003 |
| height | 13 | window height listed as assumed in the building JSON | win_L-1_001, win_L-1_002, win_L-1_003 |
| kit:guard_glass | 1 | glass guard in front of an opening over a drop with no balcony (not drawn) (inferred) | facade |
| kit:gutter | 1 | gutter along the eaves (a pitched roof is drawn; the gutter is not) (inferred) | facade |
| kit:railing | 1 | guard's metal (rails, posts, bars or a glass channel) in front of an opening over a drop with no balcony (not drawn) (inferred) | facade |
| kit:reveal | 1 | window reveal frame at the outer face (modern family; not drawn) (inferred); finish aluminium_anthracite: window reveal in the style's window frame finish (aluminium_anthracite): the lip of the frame, not a fixed white (looks round L4) | facade |
| kit:wall_light | 1 | wall light beside the entrance door (not drawn) (inferred) | facade |
| lawn_edge | 1 | a clean steel edge where a bed meets the lawn (120 pieces; UL248, UL249; inferred) | landscape_lawn_edges |
| leaf_state | 5 | an outside or terrace door stays closed (an open one reads as a mistake) | d_L0_001, d_L0_002, d_L0_005 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L-1_hol); the side it opens to is assumed (no swing side drawn) | d_L-1_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L1_hol); the side it opens to is assumed (no swing side drawn) | d_L1_005 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L1_wc_banyo); the side it opens to is assumed (no swing side drawn) | d_L1_006 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L2_hol); the side it opens to is assumed (no swing side drawn) | d_L2_005 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L2_wc_banyo); the side it opens to is assumed (no swing side drawn) | d_L2_006 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L3_hol); the side it opens to is assumed (no swing side drawn) | d_L3_004 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L3_wc_banyo); the side it opens to is assumed (no swing side drawn) | d_L3_005 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (right seen from r_L0_merdiven); it opens the other way, into r_L0_wc: its swing into r_L0_merdiven sweeps the fixed equipment there | d_L0_004 |
| leaf_state | 1 | every interior door stands open by default (UL127; a storage room's door); closed: its leaf would run into the wall of the room it opens into | d_L3_008 |
| leaf_state | 1 | every interior door stands open by default (UL127; a storage room's door); closed: its slid leaf would cover o_L0_003 | d_r_L0_asansor_lift |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L1_cocuk_odasi) | d_L1_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L2_cocuk_odasi) | d_L2_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L3_cocuk_odasi) | d_L3_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L3_yatak_odasi_2) | d_L3_007 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L4_hol); the side it opens to is assumed (no swing side drawn) | d_L4_004 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L1_yatak_odasi) | d_L1_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L1_yatak_odasi_2); ajar at 80 deg, the widest its leaf and swing are free (its leaf would run into the wall of the room it opens into) | d_L1_009 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L2_yatak_odasi) | d_L2_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L2_yatak_odasi_2); ajar at 80 deg, the widest its leaf and swing are free (its leaf would run into the wall of the room it opens into) | d_L2_009 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L3_yatak_odasi) | d_L3_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L1_mutfak) | d_L1_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L2_mutfak) | d_L2_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L3_mutfak) | d_L3_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L1_salon) | d_L1_007 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L2_salon) | d_L2_007 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L3_salon) | d_L3_006 |
| leaf_state | 1 | the entrance door stays closed (an open front door reads as a mistake) | d_L0_003 |
| left_out:door | 1 | models out of the style's look: 3dwh_171ad2acc3490673ce6fcb44: audited styles ['classic', 'modern', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_3a160c3c14f4cc8f244f2fcf: a panelled leaf: not the modern look; 3dwh_75e4b7c9cda6ad482e21c230: a panelled leaf: not the modern look; hssd_3764-1: glazing bars (the audit): the modern look wants no or few bars; hssd_4076-9: glazing bars (the audit): the modern look wants no or few bars | openings |
| left_out:entrance | 1 | models out of the style's look: 3dwh_171ad2acc3490673ce6fcb44: audited styles ['classic', 'modern', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_3a160c3c14f4cc8f244f2fcf: a panelled leaf: not the modern look; 3dwh_75e4b7c9cda6ad482e21c230: a panelled leaf: not the modern look; hssd_3764-0: glazing bars (the audit): the modern look wants no or few bars; hssd_3764-1: glazing bars (the audit): the modern look wants no or few bars; hssd_4076-9: glazing bars (the audit): the modern look wants no or few bars | openings |
| left_out:inside_door:glazed | 1 | models out of the style's look: 3dwh_171ad2acc3490673ce6fcb44: glass 0% of its face (< 15%): not a glazed leaf; 3dwh_1f3c6cfcdfb2a7b701692f9d: glass 0% of its face (< 15%): not a glazed leaf; 3dwh_31a4f763e80370fb618fd10d: made for a bathroom / wc (its title): 6 glazed door(s) open into none (d_L1_003, d_L1_007, d_L2_003, d_L2_007); 3dwh_3befa867f6b07c735086bba4: a sliding door for a swing door; 3dwh_4555ada4db4043a2400c0747: made for a bathroom / bedroom / wc (its title): 6 glazed door(s) open into none (d_L1_003, d_L1_007, d_L2_003, d_L2_007); 3dwh_4d20a064a680662a23924bec: glass 0% of its face (< 15%): not a glazed leaf; 3dwh_50f8fafc2604c495a8f2ff6f: glass 0% of its face (< 15%): not a glazed leaf; 3dwh_54d07ce98f9345c95081fc1e: glass 0% of its face (< 15%): not a glazed leaf | openings |
| left_out:inside_door:sliding | 1 | models out of the style's look: 3dwh_07b2214948fc287e2651d776: a swing door for a drawn sliding door; 3dwh_171ad2acc3490673ce6fcb44: a swing door for a drawn sliding door; 3dwh_1f3c6cfcdfb2a7b701692f9d: a swing door for a drawn sliding door; 3dwh_31a4f763e80370fb618fd10d: made for a bathroom / wc (its title): 1 sliding door(s) open into none (d_r_L0_asansor_lift); 3dwh_4555ada4db4043a2400c0747: made for a bathroom / bedroom / wc (its title): 1 sliding door(s) open into none (d_r_L0_asansor_lift); 3dwh_4d20a064a680662a23924bec: a swing door for a drawn sliding door; 3dwh_50f8fafc2604c495a8f2ff6f: a swing door for a drawn sliding door; 3dwh_54d07ce98f9345c95081fc1e: a swing door for a drawn sliding door | openings |
| left_out:inside_door:solid | 1 | models out of the style's look: 3dwh_07b2214948fc287e2651d776: glass 100% of its face (> 8%): not a solid leaf; 3dwh_171ad2acc3490673ce6fcb44: audited styles ['classic', 'modern', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_31a4f763e80370fb618fd10d: made for a bathroom / wc (its title): 11 solid door(s) open into none (d_L1_001, d_L1_002, d_L1_009, d_L2_001); 3dwh_3befa867f6b07c735086bba4: a sliding door for a swing door; 3dwh_4555ada4db4043a2400c0747: made for a bathroom / bedroom / wc (its title): 2 solid door(s) open into none (d_L3_008, d_L4_004); 3dwh_779ae72d1a217f8a883b35b7: glass 15% of its face (> 8%): not a solid leaf; 3dwh_80ecf1763916b0e5e2bd9147: a panelled leaf: not the modern look; 3dwh_8af4cac2bbaed9252628dfb7: made for a bathroom / wc (its title): 11 solid door(s) open into none (d_L1_001, d_L1_002, d_L1_009, d_L2_001) | openings |
| left_out:window | 1 | models out of the style's look: 3dwh_008fc2b4ab59c1a67589cb97: no see-through glass; 3dwh_16c5fdb11c4ec7d95492a04b: glazing bars (12 lites, 3.0 per m2): the modern look wants no or few bars; 3dwh_2a2ec61614b5278cf6fe1011: no see-through glass; 3dwh_48bec799740fad36241c99d9: no see-through glass; 3dwh_4a7dc5974d3b797601e64e12: audited styles ['classic', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_56f518dddfda5b3c284ddf47: no see-through glass; 3dwh_5c21a04d22581a3786ae9bef: no see-through glass; 3dwh_5faa67969eb7104b4adee381: its title says 'traditional': not the modern look | openings |
| level | 1 | terrace forecourt_inferred: one level at -1.20 m (level marks lm_012); ground -1.34..-1.04 m under it; edge: none (inferred); edges 3, 4, 5 face the building (its walls retain there: no wall, band or steps); forecourt_inferred edge 2: a lawn bank of 1:3 down to the ground 0.5 m out (the ground 0.15 m under the level; a landscape architect grades the ground to the terrace where it can, no retaining wall; inferred) | platform_forecourt_inferred |
| level | 1 | terrace os_L1_balkon_1: one level at +3.42 m (the floor of L1 (no door or level mark on it)); ground -1.07..-1.04 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1; elevated: a slab with a guard on its open edges | platform_os_L1_balkon_1 |
| level | 1 | terrace os_L1_balkon_2: one level at +3.42 m (the floor of L1 (no door or level mark on it)); ground -1.34..-1.23 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1; elevated: a slab with a guard on its open edges | platform_os_L1_balkon_2 |
| level | 1 | terrace os_L2_balkon_1: one level at +6.34 m (the floor of L2 (no door or level mark on it)); ground -1.07..-1.04 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 12, 13 (UL214) | platform_os_L2_balkon_1 |
| level | 1 | terrace os_L2_balkon_2: one level at +6.34 m (the floor of L2 (no door or level mark on it)); ground -1.34..-1.23 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 1 (UL214) | platform_os_L2_balkon_2 |
| level | 1 | terrace os_L3_balkon_1: one level at +9.26 m (the floor of L3 (no door or level mark on it)); ground -1.07..-1.04 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 6, 7 (UL214) | platform_os_L3_balkon_1 |
| level | 1 | terrace os_L3_balkon_2: one level at +9.26 m (the floor of L3 (no door or level mark on it)); ground -1.34..-1.23 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 1 (UL214) | platform_os_L3_balkon_2 |
| library_model | 1 | library door 3dwh_54d07ce98f9345c95081fc1e ('Modern Single Door') in 1 panel(s) of 1.00 x 2.10 m (proportions off by 9 %; the documents draw the opening, not its product); the building's one door family (one of 2 equal families, picked by the house's seed); another family than the entrance's; modern look: audited styles ['modern'] name modern; its leaf not seen by the audit's opening question: after the doors it saw; frames in the style's finish | d_L0_001 |
| library_model | 1 | library entrance hssd_4141-3 ('HSSD door 4141-3 (0.91 x 2.13 m)') in 1 panel(s) of 1.00 x 2.10 m (proportions off by 11 %; the documents draw the opening, not its product); the building's one entrance family; modern look: audited styles ['industrial', 'modern'] name modern; frames in the style's finish | d_L0_003 |
| library_model | 6 | library inside door hssd_204-6 ('HSSD door 204-6 (0.93 x 2.20 m)') in 1 panel(s) of 0.90 x 2.10 m (proportions off by 2 %; the documents draw the opening, not its product); the house's glazed inside door family (one of 2 equal families, picked by the house's seed); not a facade family; door style glazed: door glazed (drawn operation swing; a door into the living rooms: a glazed leaf brings daylight into the hall; an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L1_003, d_L1_007, d_L2_003 |
| library_model | 2 | library inside door hssd_205-0 ('HSSD door 205-0 (0.98 x 2.20 m)') in 1 panel(s) of 0.80 x 2.10 m (proportions off by 17 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing, assumed; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L-1_001, d_L0_004 |
| library_model | 7 | library inside door hssd_205-0 ('HSSD door 205-0 (0.98 x 2.20 m)') in 1 panel(s) of 0.80 x 2.10 m (proportions off by 17 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L1_005, d_L1_006, d_L2_005 |
| library_model | 7 | library inside door hssd_205-0 ('HSSD door 205-0 (0.98 x 2.20 m)') in 1 panel(s) of 0.90 x 2.10 m (proportions off by 4 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L1_001, d_L1_002, d_L2_001 |
| library_model | 2 | library inside door hssd_205-0 ('HSSD door 205-0 (0.98 x 2.20 m)') in 1 panel(s) of 1.05 x 2.10 m (proportions off by 12 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L1_009, d_L2_009 |
| library_model | 1 | library inside door hssd_205-0 ('HSSD door 205-0 (0.98 x 2.20 m)') in 2 panel(s) of 0.93 x 2.10 m (proportions off by 0 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; a pair of leaves: two solid leaves of the house's solid inside door, the second mirrored; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L3_008 |
| library_model | 1 | library window hssd_218-129 ('HSSD window 218-129 (1.11 x 1.50 m)') in 2 panel(s) of 1.04 x 1.40 m (proportions off by 1 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_005 |
| library_model | 1 | library window hssd_218-129 ('HSSD window 218-129 (1.11 x 1.50 m)') in 2 panel(s) of 1.06 x 1.40 m (proportions off by 2 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_004 |
| library_model | 1 | library window hssd_218-129 ('HSSD window 218-129 (1.11 x 1.50 m)') in 7 panel(s) of 0.86 x 1.20 m (proportions off by 3 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_002 |
| library_model | 1 | library window hssd_218-145 ('HSSD window 218-145 (1.18 x 0.60 m)') in 2 panel(s) of 0.90 x 0.50 m (proportions off by 9 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L-1_005 |
| library_model | 1 | library window hssd_218-164 ('HSSD window 218-164 (1.30 x 0.60 m)') in 2 panel(s) of 1.23 x 0.50 m (proportions off by 13 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L-1_004 |
| library_model | 2 | library window hssd_218-171 ('HSSD window 218-171 (0.73 x 1.50 m)') in 1 panel(s) of 0.60 x 1.20 m (proportions off by 3 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L0_002, win_L0_006 |
| library_model | 2 | library window hssd_218-171 ('HSSD window 218-171 (0.73 x 1.50 m)') in 1 panel(s) of 0.65 x 1.20 m (proportions off by 11 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L1_005, win_L2_005 |
| library_model | 1 | library window hssd_218-171 ('HSSD window 218-171 (0.73 x 1.50 m)') in 2 panel(s) of 0.53 x 1.20 m (proportions off by 9 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_003 |
| library_model | 1 | library window hssd_218-32 ('HSSD window 218-32 (1.20 x 1.50 m)') in 1 panel(s) of 0.97 x 1.20 m (proportions off by 1 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_001 |
| library_model | 12 | library window hssd_218-32 ('HSSD window 218-32 (1.20 x 1.50 m)') in 1 panel(s) of 1.80 x 2.20 m (proportions off by 2 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L1_001, win_L1_002, win_L1_003 |
| library_model | 1 | library window hssd_218-39 ('HSSD window 218-39 (1.18 x 1.13 m)') in 6 panel(s) of 1.23 x 1.20 m (proportions off by 2 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L-1_001 |
| library_model | 1 | library window hssd_218-48 ('HSSD window 218-48 (0.96 x 1.60 m)') in 2 panel(s) of 0.69 x 1.20 m (proportions off by 3 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L3_005 |
| library_model | 3 | library window hssd_218-48 ('HSSD window 218-48 (0.96 x 1.60 m)') in 2 panel(s) of 0.75 x 1.30 m (proportions off by 4 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L1_006, win_L2_006, win_L3_006 |
| library_model | 1 | library window hssd_218-65 ('HSSD window 218-65 (0.80 x 2.00 m)') in 4 panel(s) of 0.54 x 1.40 m (proportions off by 4 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L-1_002 |
| library_model | 1 | library window hssd_218-65 ('HSSD window 218-65 (0.80 x 2.00 m)') in 4 panel(s) of 0.55 x 1.40 m (proportions off by 2 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L-1_003 |
| light_well:win_L-1_001 | 1 | window sill -2.20 m, ground outside -1.23 m: an open concrete light well 0.8 m deep, 7.79 m wide (no light well drawn) | site |
| light_well:win_L-1_002 | 1 | window sill -2.20 m, ground outside -1.14 m: an open concrete light well 0.8 m deep, 2.56 m wide (no light well drawn); no sunken court: it lights r_L-1_dukkan_a_ait_eklenti (other), no habitable room | site |
| light_well:win_L-1_003 | 1 | window sill -2.20 m, ground outside -1.11 m: an open concrete light well 0.8 m deep, 2.59 m wide (no light well drawn); no sunken court: it lights r_L-1_dukkan_a_ait_eklenti (other), no habitable room | site |
| light_well:win_L-1_004 | 1 | window sill -1.40 m, ground outside -1.17 m: an open concrete light well 0.8 m deep, 2.85 m wide (no light well drawn) | site |
| light_well:win_L-1_005 | 1 | window sill -1.40 m, ground outside -1.12 m: an open concrete light well 0.8 m deep, 2.20 m wide (no light well drawn) | site |
| main_facade | 1 | the reading marks d_L0_003 as the main entrance (d_L0_003, a 1.00 m swing door into the hall r_L0_oda: a hinged entrance door into a hall (inferred); 2 other outside door(s): d_L0_001 (tier 3), d_L0_005 (tier 4)): the -y facade (decided by reading_main_entrance; one decision for the street, the sun and the exterior cameras; looks round L3; inferred) | site |
| modules | 9 | built from real product modules (docs/milestone13.md §12 D4): no audited library model fits the drawn size; the drawn footprint is kept (fit {'dw_m': 0.0, 'dd_m': 0.0, 'rel': 0.0, 'tol': 0.1, 'within_cap': True}) | furn_f_L1_008, furn_f_L1_028, furn_f_L1_032 |
| neighbour_house:neighbour_1 | 1 | no neighbouring house on neighbour_1: the plot is too small for a house with its garden (site context; inferred) | site |
| neighbour_house:neighbour_2 | 1 | no neighbouring house on neighbour_2: the plot is too small for a house with its garden (site context; inferred) | site |
| neighbour_house:neighbour_3 | 1 | no neighbouring house on neighbour_3: the plot is too small for a house with its garden (site context; inferred) | site |
| neighbour_house:neighbour_4 | 1 | no neighbouring house on neighbour_4: the plot is too small for a house with its garden (site context; inferred) | site |
| neighbour_house:neighbour_5 | 1 | no neighbouring house on neighbour_5: the plot is too small for a house with its garden (site context; inferred) | site |
| neighbour_house:neighbour_6 | 1 | no neighbouring house on neighbour_6: the plot is too small for a house with its garden (site context; inferred) | site |
| neighbour_house:neighbour_7 | 1 | no neighbouring house on neighbour_7: the plot is too small for a house with its garden (site context; inferred) | site |
| north_deg | 1 | assumed (+Y is north: no north arrow) | sun |
| opening_model | 1 | no library sliding inside door fits 0.90 x 2.10 m: the parametric door in the style's look | d_r_L0_asansor_lift |
| opening_model | 1 | no model of the building's door family 'Modern Single Door' fits 0.60 x 2.10 m (or opens its way): the parametric opening in the style's finish keeps one door and window language | d_L0_005 |
| outline | 1 | no roof outline drawn: the walls' outline (wall_union) grown by the assumed overhang 0.50 m; 26 facade jog(s) shallower than 0.60 m closed under the eaves (one eaves line per facade) | roof |
| outline_rectangle | 1 | the 19-point outline is not a rectangle: the hip planes are derived on its smallest enclosing rectangle and cut to the outline | roof |
| passage_lining | 4 | design detail of the documented passage: a lined reveal (jambs and head lining in the trim), no architrave (UL122); not in the documents | o_L0_001_lining, o_L0_003_lining, o_L1_f1_1_lining |
| path:d_L0_001 | 1 | a paved path from the entrance to the plot edge (inferred) | site |
| path:d_L0_003 | 1 | a paved path from the entrance to the plot edge (inferred) | site |
| path:d_L0_005 | 1 | a paved path from the entrance to the plot edge (inferred) | site |
| path_grading | 1 | a sloped walk: 7.1 % along (at most 1:12), laid level across (1.7 % of cross fall taken by its edges; inferred) | path_d_L0_005 |
| path_grading | 1 | a stepped path: 12 % along is steeper than 1:12, so 1 risers of 0.120 m in 1 flight(s) (1) with level landings, treads 0.35 m, level across, stone step edges (inferred) | path_d_L0_003 |
| paving | 1 | style profile exterior.paving (assumed) | exterior |
| planter | 1 | a large planter beside the landing of entrance d_L0_001, against the facade, clear of its approach (UL248, UL249; added_by_ai; inferred); library gap: a parametric planter (no audited planter model made for outside) | landscape_planter_d_L0_001_b |
| planter | 1 | a large planter beside the landing of entrance d_L0_005, against the facade, clear of its approach (UL248, UL249; added_by_ai; inferred); library gap: a parametric planter (no audited planter model made for outside) | landscape_planter_d_L0_005_a |
| platform:forecourt_inferred | 1 | terrace forecourt_inferred: one level at -1.20 m (level marks lm_012); ground -1.34..-1.04 m under it; edge: none (inferred); edges 3, 4, 5 face the building (its walls retain there: no wall, band or steps); forecourt_inferred edge 2: a lawn bank of 1:3 down to the ground 0.5 m out (the ground 0.15 m under the level; a landscape architect grades the ground to the terrace where it can, no retaining wall; inferred) | site |
| platform:os_L1_balkon_1 | 1 | terrace os_L1_balkon_1: one level at +3.42 m (the floor of L1 (no door or level mark on it)); ground -1.07..-1.04 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1; elevated: a slab with a guard on its open edges | site |
| platform:os_L1_balkon_2 | 1 | terrace os_L1_balkon_2: one level at +3.42 m (the floor of L1 (no door or level mark on it)); ground -1.34..-1.23 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1; elevated: a slab with a guard on its open edges | site |
| platform:os_L2_balkon_1 | 1 | terrace os_L2_balkon_1: one level at +6.34 m (the floor of L2 (no door or level mark on it)); ground -1.07..-1.04 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 12, 13 (UL214) | site |
| platform:os_L2_balkon_2 | 1 | terrace os_L2_balkon_2: one level at +6.34 m (the floor of L2 (no door or level mark on it)); ground -1.34..-1.23 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 1 (UL214) | site |
| platform:os_L3_balkon_1 | 1 | terrace os_L3_balkon_1: one level at +9.26 m (the floor of L3 (no door or level mark on it)); ground -1.07..-1.04 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 6, 7 (UL214) | site |
| platform:os_L3_balkon_2 | 1 | terrace os_L3_balkon_2: one level at +9.26 m (the floor of L3 (no door or level mark on it)); ground -1.34..-1.23 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 0, 1 (UL214) | site |
| plinth | 1 | plinth: a raised base from the ground up to +0.00 m (the ground floor), at least 0.15 m high; plinth band: stone_wall_ledgestone (style family modern; not drawn) | facade |
| plot | 1 | no site plan: the plot is the outline's rectangle + 6 m (inferred) | site |
| ridge_caps | 1 | ridge and hip caps along the roof's ridges and hips (not drawn; a tiled roof has them) | roof_ridges |
| rig_bedside | 1 | no bed in r_L1_cocuk_odasi: no bedside lamps | rig_r_L1_cocuk_odasi |
| rig_bedside | 1 | no bed in r_L1_yatak_odasi: no bedside lamps | rig_r_L1_yatak_odasi |
| rig_bedside | 1 | no bed in r_L1_yatak_odasi_2: no bedside lamps | rig_r_L1_yatak_odasi_2 |
| rig_bedside | 1 | no bed in r_L2_cocuk_odasi: no bedside lamps | rig_r_L2_cocuk_odasi |
| rig_bedside | 1 | no bed in r_L2_yatak_odasi: no bedside lamps | rig_r_L2_yatak_odasi |
| rig_bedside | 1 | no bed in r_L2_yatak_odasi_2: no bedside lamps | rig_r_L2_yatak_odasi_2 |
| rig_bedside | 1 | no bed in r_L3_cocuk_odasi: no bedside lamps | rig_r_L3_cocuk_odasi |
| rig_bedside | 1 | no bed in r_L3_yatak_odasi: no bedside lamps | rig_r_L3_yatak_odasi |
| rig_bedside | 1 | no bed in r_L3_yatak_odasi_2: no bedside lamps | rig_r_L3_yatak_odasi_2 |
| rig_ceiling | 1 | ceiling fixture at (11.75, 18.39) of r_L4_oda: the ceiling over it is 1.18 m high, its bottom would be 1.07 m above the floor (< 1.55 m, camera height + headroom): no ceiling fixture, the fill light stays | rig_r_L4_oda |
| rig_ceiling | 1 | ceiling fixture at (5.21, 17.05) of r_L4_hol_2: the ceiling over it is 0.96 m high, its bottom would be 0.85 m above the floor (< 1.55 m, camera height + headroom): no ceiling fixture, the fill light stays | rig_r_L4_hol_2 |
| rig_ceiling | 1 | ceiling fixture at (9.80, 18.00) of r_L4_attic_2: the ceiling over it is 1.47 m high, its bottom would be 1.36 m above the floor (< 1.55 m, camera height + headroom): no ceiling fixture, the fill light stays | rig_r_L4_attic_2 |
| rig_light | 1 | r_L-1_dukkan_a_ait_eklenti: ceiling fixture at the pole of inaccessibility of r_L-1_dukkan_a_ait_eklenti, 35 x 1100 lm bulbs for 450 lm/m2 over 85.4 m2 and 1 fixture(s); 38500.0 lm -> 109.2 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L-1_dukkan_a_ait_eklenti_ceiling_1_light |
| rig_light | 1 | r_L-1_hol: ceiling fixture at the pole of inaccessibility of r_L-1_hol, 5 x 1100 lm bulbs for 450 lm/m2 over 9.8 m2 and 1 fixture(s); 5500.0 lm -> 15.6 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L-1_hol_ceiling_1_light |
| rig_light | 1 | r_L-1_wc: ceiling fixture at the pole of inaccessibility of r_L-1_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L-1_wc_ceiling_1_light |
| rig_light | 1 | r_L0_dukkan: ceiling fixture at the pole of inaccessibility of r_L0_dukkan, 4 x 1100 lm bulbs for 450 lm/m2 over 7.7 m2 and 1 fixture(s); 4400.0 lm -> 12.48 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L0_dukkan_ceiling_1_light |
| rig_light | 1 | r_L0_dukkan_2: ceiling fixture at the pole of inaccessibility of r_L0_dukkan_2, 26 x 1100 lm bulbs for 450 lm/m2 over 63.1 m2 and 1 fixture(s); 28600.0 lm -> 81.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L0_dukkan_2_ceiling_1_light |
| rig_light | 1 | r_L0_hol: ceiling fixture at the pole of inaccessibility of r_L0_hol, 2 x 1100 lm bulbs for 450 lm/m2 over 4.8 m2 and 1 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_hol_ceiling_1_light |
| rig_light | 1 | r_L0_merdiven: ceiling fixture at the pole of inaccessibility of r_L0_merdiven, 3 x 1100 lm bulbs for 450 lm/m2 over 5.6 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_merdiven_ceiling_1_light |
| rig_light | 1 | r_L0_oda: ceiling fixture at the pole of inaccessibility of r_L0_oda, 1 x 1100 lm bulbs for 450 lm/m2 over 2.3 m2 and 1 fixture(s); 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_oda_ceiling_1_light |
| rig_light | 1 | r_L0_wc: ceiling fixture at the pole of inaccessibility of r_L0_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_wc_ceiling_1_light |
| rig_light | 1 | r_L1_ebeveyn_banyo: ceiling fixture at the pole of inaccessibility of r_L1_ebeveyn_banyo; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_ebeveyn_banyo_ceiling_1_light |
| rig_light | 1 | r_L1_hol: ceiling fixture at the pole of inaccessibility of r_L1_hol, 4 x 1100 lm bulbs for 450 lm/m2 over 7.7 m2 and 1 fixture(s); 4400.0 lm -> 12.48 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L1_hol_ceiling_1_light |
| rig_light | 1 | r_L1_hol_2: ceiling fixture at the pole of inaccessibility of r_L1_hol_2, 5 x 1100 lm bulbs for 450 lm/m2 over 9.8 m2 and 1 fixture(s); 5500.0 lm -> 15.6 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L1_hol_2_ceiling_1_light |
| rig_light | 1 | r_L1_mutfak: ceiling fixture at the pole of inaccessibility of r_L1_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_mutfak_ceiling_1_light |
| rig_light | 1 | r_L1_wc: ceiling fixture at the pole of inaccessibility of r_L1_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_wc_ceiling_1_light |
| rig_light | 1 | r_L1_wc_banyo: ceiling fixture at the pole of inaccessibility of r_L1_wc_banyo; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_wc_banyo_ceiling_2_light |
| rig_light | 1 | r_L1_wc_banyo: mirror light over the washbasin f_L1_032; 800.0 lm -> 2.1 W radiant x gain 2.0 (mirror light bar, 800 lm (60 W-equivalent); the documents say nothing about lamps) | rig_r_L1_wc_banyo_mirror_1_light |
| rig_light | 1 | r_L2_ebeveyn_banyo: ceiling fixture at the pole of inaccessibility of r_L2_ebeveyn_banyo; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_ebeveyn_banyo_ceiling_1_light |
| rig_light | 1 | r_L2_hol: ceiling fixture at the pole of inaccessibility of r_L2_hol, 4 x 1100 lm bulbs for 450 lm/m2 over 7.7 m2 and 1 fixture(s); 4400.0 lm -> 12.48 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L2_hol_ceiling_1_light |
| rig_light | 1 | r_L2_hol_2: ceiling fixture at the pole of inaccessibility of r_L2_hol_2, 5 x 1100 lm bulbs for 450 lm/m2 over 9.8 m2 and 1 fixture(s); 5500.0 lm -> 15.6 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L2_hol_2_ceiling_1_light |
| rig_light | 1 | r_L2_mutfak: ceiling fixture at the pole of inaccessibility of r_L2_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_mutfak_ceiling_1_light |
| rig_light | 1 | r_L2_wc: ceiling fixture at the pole of inaccessibility of r_L2_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_wc_ceiling_1_light |
| rig_light | 1 | r_L2_wc_banyo: ceiling fixture at the pole of inaccessibility of r_L2_wc_banyo; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_wc_banyo_ceiling_2_light |
| rig_light | 1 | r_L2_wc_banyo: mirror light over the washbasin f_L2_033; 800.0 lm -> 2.1 W radiant x gain 2.0 (mirror light bar, 800 lm (60 W-equivalent); the documents say nothing about lamps) | rig_r_L2_wc_banyo_mirror_1_light |
| rig_light | 1 | r_L3_ebeveyn_banyo: ceiling fixture at the pole of inaccessibility of r_L3_ebeveyn_banyo; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_ebeveyn_banyo_ceiling_1_light |
| rig_light | 1 | r_L3_girisi: ceiling fixture at the pole of inaccessibility of r_L3_girisi, 1 x 1100 lm bulbs for 450 lm/m2 over 2.3 m2 and 1 fixture(s); 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_girisi_ceiling_1_light |
| rig_light | 1 | r_L3_hol: ceiling fixture at the pole of inaccessibility of r_L3_hol, 4 x 1100 lm bulbs for 450 lm/m2 over 7.8 m2 and 1 fixture(s); 4400.0 lm -> 12.48 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_hol_ceiling_1_light |
| rig_light | 1 | r_L3_hol_2: ceiling fixture at the pole of inaccessibility of r_L3_hol_2, 4 x 1100 lm bulbs for 450 lm/m2 over 7.7 m2 and 1 fixture(s); 4400.0 lm -> 12.48 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_hol_2_ceiling_1_light |
| rig_light | 1 | r_L3_mutfak: ceiling fixture at the pole of inaccessibility of r_L3_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_mutfak_ceiling_1_light |
| rig_light | 1 | r_L3_oda: ceiling fixture at the pole of inaccessibility of r_L3_oda, 2 x 1100 lm bulbs for 450 lm/m2 over 3.5 m2 and 1 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_oda_ceiling_1_light |
| rig_light | 1 | r_L3_wc: ceiling fixture at the pole of inaccessibility of r_L3_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_wc_ceiling_1_light |
| rig_light | 1 | r_L3_wc_banyo: ceiling fixture at the pole of inaccessibility of r_L3_wc_banyo; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_wc_banyo_ceiling_2_light |
| rig_light | 1 | r_L3_wc_banyo: mirror light over the washbasin f_L3_034; 800.0 lm -> 2.1 W radiant x gain 2.0 (mirror light bar, 800 lm (60 W-equivalent); the documents say nothing about lamps) | rig_r_L3_wc_banyo_mirror_1_light |
| rig_light | 1 | r_L4_attic_1: ceiling fixture at the pole of inaccessibility of r_L4_attic_1, 33 x 1100 lm bulbs for 450 lm/m2 over 78.4 m2 and 1 fixture(s); 36300.0 lm -> 102.96 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L4_attic_1_ceiling_1_light |
| rig_light | 1 | r_L4_girisi: ceiling fixture at the pole of inaccessibility of r_L4_girisi, 1 x 1100 lm bulbs for 450 lm/m2 over 2.3 m2 and 1 fixture(s); 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L4_girisi_ceiling_1_light |
| rig_light | 1 | r_L4_hol: ceiling fixture at the pole of inaccessibility of r_L4_hol, 4 x 1100 lm bulbs for 450 lm/m2 over 7.8 m2 and 1 fixture(s); 4400.0 lm -> 12.48 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L4_hol_ceiling_1_light |
| rig_mirror | 1 | no washbasin in r_L-1_wc: no mirror light | rig_r_L-1_wc |
| rig_mirror | 1 | no washbasin in r_L0_wc: no mirror light | rig_r_L0_wc |
| rig_mirror | 1 | no washbasin in r_L1_ebeveyn_banyo: no mirror light | rig_r_L1_ebeveyn_banyo |
| rig_mirror | 1 | no washbasin in r_L1_wc: no mirror light | rig_r_L1_wc |
| rig_mirror | 1 | no washbasin in r_L2_ebeveyn_banyo: no mirror light | rig_r_L2_ebeveyn_banyo |
| rig_mirror | 1 | no washbasin in r_L2_wc: no mirror light | rig_r_L2_wc |
| rig_mirror | 1 | no washbasin in r_L3_ebeveyn_banyo: no mirror light | rig_r_L3_ebeveyn_banyo |
| rig_mirror | 1 | no washbasin in r_L3_wc: no mirror light | rig_r_L3_wc |
| rig_strip | 1 | no kitchen_counter in r_L1_mutfak: no strip | rig_r_L1_mutfak |
| rig_strip | 1 | no kitchen_counter in r_L2_mutfak: no strip | rig_r_L2_mutfak |
| rig_strip | 1 | no kitchen_counter in r_L3_mutfak: no strip | rig_r_L3_mutfak |
| riser_m | 1 | derived from the level elevations (floor to floor): 2.920 m / 16 drawn risers | furn_f_L3_001 |
| riser_m | 3 | derived from the level elevations (floor to floor): 2.920 m / 17 drawn risers | furn_f_L1_011, furn_f_L2_011, furn_f_L3_013 |
| riser_m | 1 | derived from the level elevations (floor to floor): 3.100 m / 17 drawn risers | furn_f_L-1_001 |
| riser_m | 1 | derived from the level elevations (floor to floor): 3.420 m / 16 drawn risers | furn_f_L0_001 |
| riser_m | 1 | derived from the level elevations (floor to floor): 3.420 m / 19 drawn risers | furn_f_L0_006 |
| road:pavement_1 | 1 | the street's pavement: 1.8 m of paving slabs behind a concrete kerb (no street drawn; lesson UL196; inferred) | site |
| road:pavement_2 | 1 | the street's pavement: 1.8 m of paving slabs behind a concrete kerb (no street drawn; lesson UL196; inferred) | site |
| road:pavement_3 | 1 | the street's pavement: 1.8 m of paving slabs behind a concrete kerb (no street drawn; lesson UL196; inferred) | site |
| road:pavement_4 | 1 | the street's pavement: 1.8 m of paving slabs behind a concrete kerb (no street drawn; lesson UL196; inferred) | site |
| road:road_link_forecourt_inferred_1 | 1 | the drive forecourt_inferred ended 0.0 m short of the plot's edge: it runs on in its paving to the edge and across the 1.8 m pavement to the carriageway (the crossover, the kerb dropped; lessons UL162, UL196, UL198; inferred) | site |
| road:street_1 | 1 | the street outside the plot the drive joins: 6 m of carriageway between kerbs, set back 1.8 m for its pavement (no road drawn; lessons UL162, UL196; inferred) | site |
| roof | 4 | listed as assumed in the building JSON | roof, roof, roof |
| roof | 1 | style profile exterior.roof (assumed) | exterior |
| sill | 1 | outside sill 0.66 x 0.109 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_006_sill |
| sill | 1 | outside sill 0.6606 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | o_L0_002_sill |
| sill | 2 | outside sill 0.707 x 0.104 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L1_005_sill, win_L2_005_sill |
| sill | 1 | outside sill 1.0275 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_001_sill |
| sill | 1 | outside sill 1.1298 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_003_sill |
| sill | 1 | outside sill 1.45 x 0.119 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L3_005_sill |
| sill | 3 | outside sill 1.56 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L1_006_sill, win_L2_006_sill, win_L3_006_sill |
| sill | 1 | outside sill 1.86 x 0.104 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L-1_005_sill |
| sill | 1 | outside sill 2.145 x 0.104 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_005_sill |
| sill | 1 | outside sill 2.1819 x 0.109 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_004_sill |
| sill | 1 | outside sill 2.22 x 0.104 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L-1_002_sill |
| sill | 1 | outside sill 2.248 x 0.104 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L-1_003_sill |
| sill | 1 | outside sill 2.51 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L-1_004_sill |
| sill | 1 | outside sill 6.0737 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_002_sill |
| sill | 1 | outside sill 7.4538 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L-1_001_sill |
| sill_height | 17 | window sill_height listed as assumed in the building JSON | win_L-1_001, win_L-1_002, win_L-1_003 |
| sill_left_out | 12 | no outside sill ledge: the glass runs from the floor | win_L1_001, win_L1_002, win_L1_003 |
| site | 1 | not in the brief: the default of wenart/defaults.yaml | brief |
| skirting | 43 | design detail of the room's documented walls (painted skirting board); not in the documents | skirting_r_L-1_dukkan_a_ait_eklenti, skirting_r_L-1_asansor_kuyusu, skirting_r_L-1_hol |
| slab | 1 | completed (inferred): no storey above this part of L0: its roof (6.2 m2 of L0 outside L1 and outside the slab under L1, the storey above (L1), the terrace or platform os_L1_balkon_1): the slab under L1 grows to it | sl_L1 |
| slab | 6 | thickness 0.2 m assumed in the building JSON | sl_L-1, sl_L0, sl_L1 |
| slab_band | 1 | slab band / coping: the facade material, set off in colour (not drawn) | facade |
| slab_cover | 1 | no storey above this part of L0: its roof (6.2 m2 of L0 outside L1 and outside the slab under L1, the storey above (L1), the terrace or platform os_L1_balkon_1): the slab under L1 grows to it | sl_L1 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L1_009, f_L1_013 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L1_mutfak |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L2_009, f_L2_013 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L2_mutfak |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L3_002, f_L3_011 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L3_mutfak |
| splashback_look | 2 | a white marble splashback: the modern family's stone splashback over a non-stone worktop (K5) | splashback_r_L2_mutfak, splashback_r_L3_mutfak |
| splashback_look | 1 | the worktop's stone up the wall: the modern family's stone splashback (K5) | splashback_r_L1_mutfak |
| stair_finishes | 7 | the house's style family (H8); the documents show the stair in plan only | furn_f_L-1_001, furn_f_L0_001, furn_f_L0_006 |
| stair_reading | 1 | stair f_L-1_001: its arrival lies on the foot of stair f_L0_001: the stair continues up there (f1_stair_arrival); the foot of f_L0_001 is judged in its own row | f_L-1_001 |
| stair_reading | 1 | stair f_L0_001: stair f_L0_001 arrives on L1 at (9.43, 14.35) into r_L1_cocuk_odasi only, not the main floor of L1 (no 0.80 m way to r_L1_asansor, r_L1_hol, r_L1_hol_2, r_L1_mutfak, r_L1_salon, r_L1_wc_banyo, r_L1_yatak_odasi, r_L1_yatak_odasi_2); its arrival floor on L1 is cut off from the main floor by wall w_L1_035: a passage of 0.90 m is completed in it, 2.9 m from the stair (f1_stair_arrival) | f_L0_001 |
| steps:d_L0_001 | 1 | entrance door 0.57 m above the ground: a landing and 3 steps of 0.141 m (inferred) | site |
| steps:d_L0_003 | 1 | entrance door 1.20 m above the ground: a landing and 6 steps of 0.171 m (inferred) | site |
| steps:d_L0_005 | 1 | entrance door 1.10 m above the ground: a landing and 6 steps of 0.157 m (inferred) | site |
| street | 1 | no site plan: a street and its pavement pass the forecourt's end (lesson UL252, inferred) | site |
| swing_side | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (right seen from r_L0_merdiven); it opens the other way, into r_L0_wc: its swing into r_L0_merdiven sweeps the fixed equipment there | d_L0_004 |
| thickness | 1 | roof thickness not drawn | roof |
| top_apron | 1 | the floor's drawn opening goes on 0.37 m past the top step: an apron in the tread finish meets the floor's edge (not drawn: assumed) | furn_f_L-1_001 |
| tree | 2 | accent of the planting, 1.0 m tall: a planting bed along the house: accent oleander (inferred; UL248, UL249) | tree_ls_bed_facade_35_1_p1, tree_ls_bed_facade_41_1_p1 |
| tree | 1 | accent of the planting, 1.0 m tall: a planting bed along the house: accent privet_shrub (inferred; UL248, UL249) | tree_ls_bed_facade_35_1_p11 |
| tree | 5 | grass of the planting, 0.6 m tall: a planting bed along the house: grass ornamental_grass (inferred; UL248, UL249) | tree_ls_bed_facade_35_1_p3, tree_ls_bed_facade_35_1_p4, tree_ls_bed_facade_35_1_p5 |
| tree | 12 | grass of the planting, 0.6 m tall: a planting bed beside the path: grass ornamental_grass (inferred; UL248, UL249) | tree_ls_bed_path_d_L0_001_l_1_p1, tree_ls_bed_path_d_L0_001_l_1_p2, tree_ls_bed_path_d_L0_001_l_1_p3 |
| tree | 11 | groundcover of the planting, 0.4 m tall: a planting bed along the house: ground cover succulent_shrub (inferred; UL248, UL249) | tree_ls_bed_facade_35_1_p2, tree_ls_bed_facade_35_1_p6, tree_ls_bed_facade_35_1_p7 |
| tree | 10 | groundcover of the planting, 0.4 m tall: a planting bed beside the path: ground cover succulent_shrub (inferred; UL248, UL249) | tree_ls_bed_path_d_L0_001_l_1_p4, tree_ls_bed_path_d_L0_001_l_1_p5, tree_ls_bed_path_d_L0_001_r_1_p4 |
| tree | 1 | potted of the planting, 0.8 m tall: the shrub in planter_d_L0_001_b: oleander (UL248, UL249; inferred) | tree_ls_planter_d_L0_001_b_plant |
| tree | 1 | potted of the planting, 0.8 m tall: the shrub in planter_d_L0_005_a: oleander (UL248, UL249; inferred) | tree_ls_planter_d_L0_005_a_plant |
| tree | 3 | small tree: crown 3.5 m as drawn, 5.6 m tall (height by the crown class, assumed); species olive (inferred) | tree_tree_inferred_1, tree_tree_inferred_2, tree_tree_inferred_3 |
| tree:tree_inferred_1 | 1 | no site plan: a tree clear of the windows, the paths and the front garden (inferred, docs/milestone11.md §1.1 E11) | site |
| tree:tree_inferred_2 | 1 | no site plan: a tree clear of the windows, the paths and the front garden (inferred, docs/milestone11.md §1.1 E11) | site |
| tree:tree_inferred_3 | 1 | no site plan: a tree that frames the windows' view (seen from 1 window(s) (o_L0_002), 6.3 m from the nearest); its crown keeps 2.5 m clear of every window and off their straight view within 6 m; the strict pass placed 2 of 3 (inferred, docs/milestone11.md §1.1 E11; 26 Oct 2026) | site |
| trees | 1 | inferred trees: placed 3 of 3 (70 candidates; removed by path 16, sightline 36, window 48, front 30; most by window; the framing pass (the window rule near the facade only) placed 1 of 429 candidates (removed by building 306, path 98, sightline 184, window 212, front 154); seen from 1 of 30 windows) | site |
| under | 3 | the space under the stair lower than 2.00 m is closed by 1 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L0_001, furn_f_L2_011, furn_f_L3_013 |
| under | 2 | the space under the stair lower than 2.00 m is closed by 2 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L-1_001, furn_f_L3_001 |
| under | 1 | the space under the stair lower than 2.00 m is closed by 5 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L0_006 |
| void_guard | 1 | floor opening 0 of L1 (f_L0_001 comes up through it): a 1.00 m glass channel balustrade on its 3 free edge(s), 3.26 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L1_0 |
| void_guard | 1 | floor opening 0 of L4 (f_L3_001 comes up through it): a 1.00 m glass channel balustrade on its 3 free edge(s), 2.91 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L4_0 |
| void_guard | 1 | floor opening 1 of L4 (f_L3_013 comes up through it): a 1.00 m glass channel balustrade on its 3 free edge(s), 2.59 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L4_1 |
| waist | 7 | the house's style (modern: plate structure, glass panels under a steel handrail, steel strings (glass channel language of the house)); the documents show the stair in plan only | furn_f_L-1_001, furn_f_L0_001, furn_f_L0_006 |
| wall_gap_m | 1 | the drawn shower stands 4.3 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L3_010 |
| wall_gap_m | 2 | the drawn shower stands 4.5 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L1_008, furn_f_L2_008 |
| wall_gap_m | 1 | the drawn toilet reaches 0.5 cm into the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L-1_005 |
| wall_gap_m | 3 | the drawn toilet stands 0.1 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L1_010, furn_f_L2_010, furn_f_L3_012 |
| wall_gap_m | 1 | the drawn toilet stands 5.5 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L1_031 |
| wall_gap_m | 1 | the drawn toilet stands 5.6 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L2_032 |
| wall_joint | 7 | a flight side or landing edge within 5 cm of a wall face meets it (a gap lets the light through as a slit); the drawn footprint is kept | furn_f_L-1_001, furn_f_L0_001, furn_f_L0_006 |
| wall_plate | 1 | inferred: a light switch beside the door d_L-1_001 into r_L-1_hol, on the latch side, assumed on the side with more free wall (1.60 m against 0.02 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L-1_hol_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L-1_001 into r_L-1_wc, on the latch side, assumed on the side with more free wall (0.52 m against 0.04 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L-1_wc_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_004 into r_L0_wc, on the latch side, assumed on the side with more free wall (0.56 m against 0.04 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_wc_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_001 into r_L1_hol, on the latch side, assumed on the side with more free wall (0.15 m against 0.08 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_hol_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_001 into r_L1_yatak_odasi, on the latch side, assumed on the side with more free wall (2.59 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_yatak_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_002 into r_L1_cocuk_odasi, on the latch side, assumed on the side with more free wall (2.71 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_cocuk_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_003 into r_L1_hol, on the latch side, assumed on the side with more free wall (0.73 m against 0.24 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_hol_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_003 into r_L1_mutfak, on the latch side, assumed on the side with more free wall (0.73 m against 0.17 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_mutfak_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_005 into r_L1_wc, on the latch side, assumed on the side with more free wall (0.31 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_wc_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_006 into r_L1_wc_banyo, on the latch side, assumed on the side with more free wall (0.42 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_wc_banyo_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_007 into r_L1_salon, on the latch side, assumed on the side with more free wall (1.14 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_salon_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_009 into r_L1_yatak_odasi_2, on the latch side, assumed on the side with more free wall (4.80 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_yatak_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_001 into r_L2_hol, on the latch side, assumed on the side with more free wall (0.15 m against 0.08 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_hol_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_001 into r_L2_yatak_odasi, on the latch side, assumed on the side with more free wall (2.59 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_yatak_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_002 into r_L2_cocuk_odasi, on the latch side, assumed on the side with more free wall (2.71 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_cocuk_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_003 into r_L2_hol, on the latch side, assumed on the side with more free wall (0.73 m against 0.24 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_hol_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_003 into r_L2_mutfak, on the latch side, assumed on the side with more free wall (0.73 m against 0.17 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_mutfak_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_005 into r_L2_wc, on the latch side, assumed on the side with more free wall (0.31 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_wc_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_006 into r_L2_wc_banyo, on the latch side, assumed on the side with more free wall (0.42 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_wc_banyo_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_007 into r_L2_salon, on the latch side, assumed on the side with more free wall (4.95 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_salon_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_009 into r_L2_yatak_odasi_2, on the latch side, assumed on the side with more free wall (4.80 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_yatak_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_001 into r_L3_hol, on the latch side, assumed on the side with more free wall (0.15 m against 0.08 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_hol_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_001 into r_L3_yatak_odasi, on the latch side, assumed on the side with more free wall (2.59 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_yatak_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_002 into r_L3_cocuk_odasi, on the latch side, assumed on the side with more free wall (2.71 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_cocuk_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_003 into r_L3_hol, on the latch side, assumed on the side with more free wall (0.83 m against 0.73 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_hol_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_003 into r_L3_mutfak, on the latch side, assumed on the side with more free wall (0.76 m against 0.17 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_mutfak_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_004 into r_L3_wc, on the latch side, assumed on the side with more free wall (0.31 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_wc_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_005 into r_L3_wc_banyo, on the latch side, assumed on the side with more free wall (0.42 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_wc_banyo_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_006 into r_L3_salon, on the latch side, assumed on the side with more free wall (4.95 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_salon_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_007 into r_L3_oda, on the latch side, assumed on the side with more free wall (2.40 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_oda_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_007 into r_L3_yatak_odasi_2, on the latch side, assumed on the side with more free wall (2.40 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_yatak_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L4_004 into r_L4_attic_1, on the latch side, assumed on the side with more free wall (0.31 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L4_attic_1_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L4_004 into r_L4_hol, on the latch side, assumed on the side with more free wall (0.31 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L4_hol_01 |
| wall_plate | 1 | inferred: a light switch beside the glazed, sliding or wide outside door d_r_L0_asansor_lift, the room's only way in, on the latch side, assumed on the side with more free wall (0.23 m against 0.18 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_oda_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L0_001 (solid), on the latch side, assumed on the side with more free wall (0.14 m against 0.01 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_dukkan_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L0_002 (solid), on the latch side, assumed on the side with more free wall (1.03 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_dukkan_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L0_005 (solid), on the latch side, assumed on the side with more free wall (0.88 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_hol_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the doorless opening o_L0_003, the room's only way in, as beside it the wall ends there (a corner or an open side), 0.18 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L0_oda_2_02 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L-1_002 (a separator line, no wall), the room's only way in, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L-1_dukkan_a_ait_eklenti_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L1_001 (a separator line, no wall), the room's only way in, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L1_ebeveyn_banyo_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L1_002 (a separator line, no wall), the room's only way in, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L1_hol_2_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L2_001 (a separator line, no wall), the room's only way in, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L2_ebeveyn_banyo_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L2_002 (a separator line, no wall), the room's only way in, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L2_hol_2_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L3_002 (a separator line, no wall), the room's only way in, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L3_ebeveyn_banyo_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L3_003 (a separator line, no wall), the room's only way in, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L3_girisi_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door d_L0_003 (entrance), as beside it the wall ends there (a corner or an open side), 0.10 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L0_oda_01 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (1.07 m), 0.30 m over the floor | plate_r_L0_oda_02 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (1.39 m), 0.30 m over the floor | plate_r_L0_hol_02 |
| wall_plate | 2 | inferred: a power socket in the hall on its longest free wall (1.55 m), 0.30 m over the floor | plate_r_L3_girisi_02, plate_r_L4_girisi_01 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (2.41 m), 0.30 m over the floor | plate_r_L3_oda_02 |
| wall_plate | 4 | inferred: a power socket in the hall on its longest free wall (2.44 m), 0.30 m over the floor | plate_r_L1_hol_03, plate_r_L2_hol_03, plate_r_L3_hol_03 |
| wall_plate | 4 | inferred: a power socket in the hall on its longest free wall (2.66 m), 0.30 m over the floor | plate_r_L1_hol_2_02, plate_r_L2_hol_2_02, plate_r_L3_hol_2_01 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (3.41 m), 0.30 m over the floor | plate_r_L4_oda_01 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (4.31 m), 0.30 m over the floor | plate_r_L-1_hol_02 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 1.47 m, 0.30 m over the floor | plate_r_L1_salon_04, plate_r_L2_salon_04, plate_r_L3_salon_04 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 2.60 m, 0.30 m over the floor | plate_r_L1_yatak_odasi_03, plate_r_L2_yatak_odasi_03, plate_r_L3_yatak_odasi_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.68 m, 0.30 m over the floor | plate_r_L3_yatak_odasi_2_03 |
| wall_plate | 2 | inferred: a power socket on a free wall stretch of 2.80 m, 0.30 m over the floor | plate_r_L1_cocuk_odasi_03, plate_r_L1_salon_03 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.11 m, 0.30 m over the floor | plate_r_L1_yatak_odasi_02, plate_r_L2_yatak_odasi_02, plate_r_L3_yatak_odasi_02 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.12 m, 0.30 m over the floor | plate_r_L1_cocuk_odasi_02, plate_r_L2_cocuk_odasi_03, plate_r_L3_cocuk_odasi_03 |
| wall_plate | 2 | inferred: a power socket on a free wall stretch of 3.21 m, 0.30 m over the floor | plate_r_L2_cocuk_odasi_02, plate_r_L3_cocuk_odasi_02 |
| wall_plate | 2 | inferred: a power socket on a free wall stretch of 4.39 m, 0.30 m over the floor | plate_r_L1_yatak_odasi_2_03, plate_r_L2_yatak_odasi_2_03 |
| wall_plate | 2 | inferred: a power socket on a free wall stretch of 4.66 m, 0.30 m over the floor | plate_r_L3_salon_03, plate_r_L3_yatak_odasi_2_02 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 4.68 m, 0.30 m over the floor | plate_r_L2_salon_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 4.69 m, 0.30 m over the floor | plate_r_L1_salon_02 |
| wall_plate | 2 | inferred: a power socket on a free wall stretch of 4.81 m, 0.30 m over the floor | plate_r_L1_yatak_odasi_2_02, plate_r_L2_yatak_odasi_2_02 |
| wall_plate | 2 | inferred: a power socket on a free wall stretch of 4.96 m, 0.30 m over the floor | plate_r_L2_salon_02, plate_r_L3_salon_02 |
| wet_walls | 1 | the modern family's bathroom (FAMILY_BATH): large-format stone-look porcelain 60 x 120 cm in greige on the walls, floor to ceiling (UL114 B8; the brief names no wet-room tiles) | style |
| window_pier | 1 | win_L-1_001: its frame stood 0.22 m from its facade's corner (under the 0.40 m of solid wall a corner keeps): moved 0.18 m along its wall away from the corner (UL211, user: "This window all the way to the edge of a wall not making any sense") | win_L-1_001 |
| window_pier | 1 | win_L-1_002: its frame stood 0.29 m from its facade's corner (under the 0.40 m of solid wall a corner keeps): moved 0.05 m away from the corner and narrowed from its side to 2.16 m (a longer move: no) (UL211, user: "This window all the way to the edge of a wall not making any sense") | win_L-1_002 |
| window_pier | 1 | win_L0_001: its frame stood 0.19 m from its facade's corner (under the 0.40 m of solid wall a corner keeps): moved 0.05 m away from the corner and narrowed from its side to 0.97 m (a longer move: another opening within 0.10 m) (UL211, user: "This window all the way to the edge of a wall not making any sense") | win_L0_001 |
| window_pier | 1 | win_L0_004: its frame stood 0.29 m from its facade's corner (under the 0.40 m of solid wall a corner keeps): narrowed from the corner side to 2.12 m (the far jamb kept: the move could not pass) (UL211, user: "This window all the way to the edge of a wall not making any sense") | win_L0_004 |

## Rooms mixing polished and Cycles views

None.

## Commercial-safe per view (Milestone 13)

Licence mode: relaxed (building project.licence_mode). Project: commercial-safe: yes. A view is commercial-safe when no library asset in its object-index pass carries a licence flag (docs/milestone13.md §6).

- ext_1: commercial-safe: yes
- ext_2: commercial-safe: yes
- ext_3: commercial-safe: yes
- ext_4: commercial-safe: yes
- ext_5: commercial-safe: yes
- ext_6: commercial-safe: yes

## Built below library level (Milestone 13)

30 furniture piece(s) built from a module builder or a parametric family instead of a library model: 0 library gap(s) to close with a real model, 30 made to the drawing by design (kitchen runs, stairs, fixtures; no gap).

| id | type | method | builder | room | room type | source | gap | used |
|---|---|---|---|---|---|---|---|---|
| f_L-1_001 | stair | parametric | parametric:stair | r_L-1_dukkan_a_ait_eklenti | other | from_documents | no (by design) | - |
| f_L-1_005 | toilet | parametric | parametric:toilet | r_L-1_wc | wc | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L0_001 | stair | parametric | parametric:stair | r_L0_dukkan | other | from_documents | no (by design) | - |
| f_L0_005 | toilet | parametric | parametric:toilet | r_L0_wc | wc | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L0_006 | stair | parametric | parametric:stair | r_L0_merdiven | stair | from_documents | no (by design) | - |
| f_L0_007 | stair | parametric | parametric:stair | - | - | from_documents | no (by design) | - |
| f_L0_008 | stair | parametric | parametric:stair | - | - | from_documents | no (by design) | - |
| f_L1_008 | shower | module | bath_set | r_L1_wc_banyo | wc | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L1_010 | toilet | parametric | parametric:toilet | r_L1_wc_banyo | wc | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L1_011 | stair | parametric | parametric:stair | r_L1_hol_2 | hall | from_documents | no (by design) | - |
| f_L1_028 | shower | module | bath_set | r_L1_ebeveyn_banyo | bathroom | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L1_031 | toilet | parametric | parametric:toilet | r_L1_wc | wc | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L1_032 | washbasin | module | bath_set | r_L1_wc_banyo | wc | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L1_037 | kitchen_island | module | kitchen_run | r_L1_mutfak | kitchen | from_documents | no (by design) | - |
| f_L1_039 | fridge | parametric | parametric:fridge | r_L1_mutfak | kitchen | from_documents | no (by design) | our parametric fixture (by design) |
| f_L2_008 | shower | module | bath_set | r_L2_wc_banyo | wc | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L2_010 | toilet | parametric | parametric:toilet | r_L2_wc_banyo | wc | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L2_011 | stair | parametric | parametric:stair | r_L2_hol_2 | hall | from_documents | no (by design) | - |
| f_L2_029 | shower | module | bath_set | r_L2_ebeveyn_banyo | bathroom | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L2_032 | toilet | parametric | parametric:toilet | r_L2_wc | wc | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L2_033 | washbasin | module | bath_set | r_L2_wc_banyo | wc | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L2_040 | fridge | parametric | parametric:fridge | r_L2_mutfak | kitchen | from_documents | no (by design) | our parametric fixture (by design) |
| f_L3_001 | stair | parametric | parametric:stair | r_L3_oda | hall | from_documents | no (by design) | - |
| f_L3_010 | shower | module | bath_set | r_L3_wc_banyo | wc | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L3_012 | toilet | parametric | parametric:toilet | r_L3_wc_banyo | wc | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L3_013 | stair | parametric | parametric:stair | r_L3_hol_2 | hall | from_documents | no (by design) | - |
| f_L3_020 | stair | parametric | parametric:stair | r_L3_mutfak | kitchen | from_documents | no (by design) | - |
| f_L3_021 | fridge | parametric | parametric:fridge | r_L3_mutfak | kitchen | from_documents | no (by design) | our parametric fixture (by design) |
| f_L3_033 | toilet | parametric | parametric:toilet | r_L3_wc | wc | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L3_034 | washbasin | module | bath_set | r_L3_wc_banyo | wc | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |

## Views too dark for the EV cap (Milestone 13)

0 view(s) whose metered exposure passed the cap +3.00 EV (0 critical, 0 major: critical from 2 stops over). The render keeps the cap, so the room shows darker than metered; the agent's set_lighting raises the room's lights (docs/milestone13.md §14.3).

## Sun and sky of the exterior views (looks round L7)

Each exterior view is rendered at its own hour of the sun path (solar time, an equinox day), the sun behind the camera where the site allows it; a view whose sky missed the sunny targets was rendered again with the next sky (the kept try is named). Hours and skies are inferred (the documents draw none).

| view | hour | sun azimuth / elevation | off straight behind | sky | tries (kept) | sky as rendered |
|---|---|---|---|---|---|---|
| ext_1 | 15:30 | 214 / 28 | 3 | rustig_koppie_puresky | 3 (2) | missed: median 0.6932 over 0.68 (above the shoulder) |
| ext_2 | 11:00 | 127 / 48 | 17 | qwantani_noon_puresky | 3 (3) | missed: saturation 0.1503 under 0.16 (a grey or hazy sky); median 0.687 over 0.68 (above the shoulder) |
| ext_3 | 11:00 | 127 / 48 | 14 | kloofendal_48d_partly_cloudy_puresky | 1 (1) | ok: a blue, bright sky |
| ext_4 | 15:30 | 214 / 28 | 34 | qwantani_puresky | 1 (1) | ok: a blue, bright sky |
| ext_5 | 09:00 | 93 / 33 | 40 | autumn_field_puresky | 1 (1) | ok: the sky is 16% of the frame, under 20%: not judged |
| ext_6 | 15:30 | 214 / 28 | 34 | rustig_koppie_puresky | 3 (2) | missed: median 0.2792 under 0.5 (a dark sky) |

## Models and licences

| role | model | revision | licence | from |
|---|---|---|---|---|
| recognition pass 1 | Qwen/Qwen3-VL-8B-Instruct | 0c351dd01ed87e9c1b53cbc748cba10e6187ff3b | Apache-2.0 | recognition/requests.json (83 of 93 answered) |
| recognition pass 2 | zai-org/GLM-4.6V-Flash | 411bb4d77144a3f03accbf4b780f5acb8b7cde4e | MIT | recognition/requests.json (83 of 93 answered) |

Assets: textures CC0 x 34; furniture/decor models 3DWH-UNREVIEWED x 6 (parametric meshes need no licence).

## Attribution

No CC BY or Objaverse model in this project (Poly Haven CC0 models and parametric meshes need no credit).

## Added-object detector

Not run: the vision check did not run.

## Stages

This run (`20261218-080021-full-20261218T080816Z`):

| stage | status | seconds | note |
|---|---|---|---|
| intake | skipped | 0.0 s | private only |
| sheets | ok | 53.0 s | - |
| pipeline | pending | 2.4 min | 83 recognition question(s) written (recognition/requests.json) |
| photos | skipped | 0.0 s | no style photos |
| style | ok | 0.8 s | - |
| recognize | warning | 30.7 s | 10 late recognition question(s) left unanswered (the M10 chain asks no late GLM session): their pieces stay unknown and are listed for review |
| pipeline_final | ok | 2.3 min | answers applied |
| fit | ok | 15.8 s | - |
| layout | ok | 53.2 s | - |
| decor_ask | ok | 4.4 min | - |
| assets | ok | 12.4 s | - |
| decor | ok | 16.6 s | - |
| refit | ok | 39.6 s | - |
| build | ok | 4.8 min | - |
| controls | skipped | 0.0 s | structure profile |
| export | skipped | 0.0 s | structure profile |
| render | ok | 3.8 min | - |
| detect | skipped | 0.0 s | polish off |
| gate | skipped | 0.0 s | polish off |
| polish | skipped | 0.0 s | polish off |
| expected | ok | 28.5 s | - |

The report stage itself is recorded after this report.

## Inferred and AI-changed items

| id | kind | type | room | labels | change | by (rule) | reason |
|---|---|---|---|---|---|---|---|
| f_L-1_001 | piece | stair | r_L-1_dukkan_a_ait_eklenti | adjusted_by_ai | - | architect (architect K1) | a riser of 0.388 m is a drawing error (the stair is drawn with too few treads for its storey): its run is longer at its foot: 9 tread(s) of 0.20 m added at its foot (1.78 m longer run; the floor there and 0.90 m before it are free): riser 0.182 m |
| f_L0_001 | piece | stair | r_L0_dukkan | adjusted_by_ai | size 3.06 x 0.92 m -> 0.80 x 3.04 m | code (numbered_treads) | the stair rule read 1 flight(s) of 7 line(s), risers of 0.43 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 11, 3 numbered treads (12, 3 riser lines), a L turn with 2 winder(s); it rises from 1 to 16 (drawn) |
| f_L0_007 | piece | stair | - | adjusted_by_ai | - | code (s18_stair_rise) | stair f_L0_007 on L0 is a flight of 7 steps of 0.171 m (1.20 m), not a stair to the storey above: its level marks give 1.20 m, from -1.20 to +0.00 (the storey above is 3.42 m): a flight of steps to the floor it stands on, never to the storey above |
| f_L0_008 | piece | stair | - | adjusted_by_ai | - | code (s18_stair_rise) | stair f_L0_008 on L0 is a flight of 7 steps of 0.164 m (1.15 m), not a stair to the storey above: its level marks give 1.15 m, from -1.15 to +0.00 (the storey above is 3.42 m): a flight of steps to the floor it stands on, never to the storey above |
| f_L1_008 | piece | shower | r_L1_wc_banyo | inferred | - | - | front: the free side facing the most room is the front |
| f_L1_009 | piece | sink_kitchen | r_L1_mutfak | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L1_009: its back stood 0.06 m off its wall, parallel to it (a drawing gap): moved 0.04 m back onto the wall (plan crop recognition/reading/f_L1_009_ctx.png) |
| f_L1_010 | piece | toilet | r_L1_wc_banyo | inferred | - | - | front: its back stands on the only side on a wall |
| f_L1_013 | piece | stove | r_L1_mutfak | adjusted_by_ai | - | code (back_gap) | stove f_L1_013: its back stood 0.06 m off its wall, parallel to it (a drawing gap): moved 0.04 m back onto the wall (plan crop recognition/reading/f_L1_013_ctx.png) |
| f_L1_028 | piece | shower | r_L1_ebeveyn_banyo | adjusted_by_ai | - | code (reading.fixed_equipment) | misread fixed equipment (CLAUDE.md, user OK of 10 Oct 2026): through a wall: the drawn outline 0.70 x 1.06 m at 90.0 deg is no shower where it stands (a misread or merged outline): the real product 0.70 x 1.06 m seated in it, its back on a wall of the room and along it, in a corner, 62% of it on the drawn outline, clear of the other drawn fixtures and the door swings (plan crop recognition/crops/sym_L1_019_ctx.png) |
| f_L1_032 | piece | washbasin | r_L1_wc_banyo | inferred | - | - | washbasin: r_L1_wc_banyo.wc_set (anchor f_L1_008) misses washbasin, and the type's product range fits 0.65 x 0.38 m (the only missing member of that size); front: standing in a corner: its long side on the wall is the back |
| f_L1_037 | piece | kitchen_island | r_L1_mutfak | inferred | - | - | kitchen_island: the only type whose size range fits 0.89 x 0.69 m, that a kitchen room holds and whose position rule holds here |
| f_L1_039 | piece | fridge | r_L1_mutfak | inferred | - | - | fridge: r_L1_mutfak.kitchen_run (anchor f_L1_009) misses fridge, and the type's product range fits 0.95 x 0.60 m (the only missing member of that size) |
| f_L2_008 | piece | shower | r_L2_wc_banyo | inferred | - | - | front: the free side facing the most room is the front |
| f_L2_009 | piece | sink_kitchen | r_L2_mutfak | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L2_009: its back stood 0.06 m off its wall, parallel to it (a drawing gap): moved 0.04 m back onto the wall (plan crop recognition/reading/f_L2_009_ctx.png) |
| f_L2_010 | piece | toilet | r_L2_wc_banyo | inferred | - | - | front: its back stands on the only side on a wall |
| f_L2_013 | piece | stove | r_L2_mutfak | adjusted_by_ai | - | code (back_gap) | stove f_L2_013: its back stood 0.06 m off its wall, parallel to it (a drawing gap): moved 0.04 m back onto the wall (plan crop recognition/reading/f_L2_013_ctx.png) |
| f_L2_029 | piece | shower | r_L2_ebeveyn_banyo | adjusted_by_ai | - | code (reading.fixed_equipment) | misread fixed equipment (CLAUDE.md, user OK of 10 Oct 2026): through a wall: the drawn outline 0.70 x 1.06 m at 90.0 deg is no shower where it stands (a misread or merged outline): the real product 0.70 x 1.06 m seated in it, its back on a wall of the room and along it, in a corner, 62% of it on the drawn outline, clear of the other drawn fixtures and the door swings (plan crop recognition/crops/sym_L2_020_ctx.png) |
| f_L2_033 | piece | washbasin | r_L2_wc_banyo | inferred | - | - | washbasin: the same footprint (0.65 x 0.38 m) at the same plan position as f_L1_032 on level L1 (within 0.01 m); front: standing in a corner: its long side on the wall is the back |
| f_L2_040 | piece | fridge | r_L2_mutfak | inferred | - | - | fridge: the same footprint (0.95 x 0.60 m) at the same plan position as f_L1_039 on level L1 (within 0.01 m) |
| f_L3_001 | piece | stair | r_L3_oda | adjusted_by_ai | size 2.43 x 1.65 m -> 1.65 x 2.38 m | code (numbered_treads) | the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 8, 4 numbered treads (9, 4 riser lines), a L turn with 4 winder(s); it rises from 1 to 16 (drawn) |
| f_L3_002 | piece | stove | r_L3_mutfak | adjusted_by_ai | - | code (back_gap) | stove f_L3_002: its back stood 0.06 m off its wall, parallel to it (a drawing gap): moved 0.04 m back onto the wall (plan crop recognition/reading/f_L3_002_ctx.png) |
| f_L3_010 | piece | shower | r_L3_wc_banyo | inferred | - | - | front: the free side facing the most room is the front |
| f_L3_011 | piece | sink_kitchen | r_L3_mutfak | adjusted_by_ai | - | code (back_gap) | sink_kitchen f_L3_011: its back stood 0.06 m off its wall, parallel to it (a drawing gap): moved 0.04 m back onto the wall (plan crop recognition/reading/f_L3_011_ctx.png) |
| f_L3_021 | piece | fridge | r_L3_mutfak | inferred | - | - | fridge: the same footprint (0.95 x 0.60 m) at the same plan position as f_L1_039 on level L1 (within 0.01 m) |
| f_L3_033 | piece | toilet | r_L3_wc | inferred | - | - | front: its back stands on the only side on a wall |
| f_L3_034 | piece | washbasin | r_L3_wc_banyo | inferred | - | - | washbasin: the same footprint (0.65 x 0.38 m) at the same plan position as f_L1_032 on level L1 (within 0.01 m); front: standing in a corner: its long side on the wall is the back |
| r_L0_merdiven | room | stair | r_L0_merdiven | inferred | - | - | - |
| r_L4_asansor | room | shaft | r_L4_asansor | inferred | - | - | - |
| r_L4_girisi | room | hall | r_L4_girisi | inferred | - | - | - |
| r_L4_hol | room | hall | r_L4_hol | inferred | - | - | - |
| r_L4_hol_2 | room | hall | r_L4_hol_2 | inferred | - | - | - |
| r_L4_oda | room | hall | r_L4_oda | inferred | - | - | - |
| r_L4_attic_1 | room | other | r_L4_attic_1 | inferred | - | - | - |
| r_L4_attic_2 | room | other | r_L4_attic_2 | inferred | - | - | - |

## Warnings

- final/top_L-1_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L-1_plan.jpg
- final/top_L0_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L0_plan.jpg
- final/top_L1_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L1_plan.jpg
- final/top_L2_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L2_plan.jpg
- final/top_L3_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L3_plan.jpg
