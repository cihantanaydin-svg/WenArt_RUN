# Final report: real13

9 views: 0 polished, 9 Cycles (gate_validation 9). Stages: render run, gate validation not_run, polish not_run, vision check not_run (calibration not_run). A polished image is final only when the gate accepted it and the vision check checked it without finding a lost or added element (§5.5). Mismatches are listed with their evidence and never auto-fixed.

## Summary

| item | value |
|---|---|
| views | 9 |
| interior / exterior views | 0 / 9 |
| variant | base |
| polished | 0 |
| Cycles | 9 (gate_validation 9) |
| confirmed mismatches on the final image | 0 in 0 view(s) |
| JSON cross-check findings (Cycles render) | 85 |
| needs_review views | 3 |
| unverified pieces in view (sum over views) | 147 |
| rooms mixing polished and Cycles | 0 |
| advisory | yes |
| advisory flags | 5 |
| exposure | -6.67 .. -6.00 EV (0 at a limit), modes auto |
| views too dark for the EV cap (lighting_dark) | 0 (0 critical, 0 major) |
| blocked views | 0 |
| window pull | 9 view(s), 0 .. 0 EV |
| interior glazing pull | - |
| camera policy | m5 9 |
| camera score (min / mean / max) | - |
| rooms by number of views | 96 with 0 |
| gate validation | not recorded |
| seconds: build / render / metering | 4.2 min / 93.7 s / 26.9 s |
| seconds: polish / gate / check | - / - / - |
| brief polish | yes (default, not in brief.yaml) |
| unit system | metric |
| side-by-side sheets | 0 |

## AI decor

259 decor items chosen by the AI (Qwen/Qwen3-VL-8B-Instruct; both passes agreeing) in 59 rooms; 425 items by the rules. The decor stage places decor only: it moves, adds and removes no furniture (the AI completion of furnished rooms has its own section, `AI completion of furnished rooms`; `furniture/<project>/decor_report.md` has every room).

## Advisory flags and open items

- polish not run (every view is the Cycles render)
- vision check not run
- camera ext_8: moved: 24.7 m in front of the south facade: the line of sight to the building ends on tree
- exterior gate not_validated: the exterior views are the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- AI completion: 39 proposal(s) refused, reverted or not placed (listed per room)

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
| ext_1 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.67 | 0 | m5 blocked | D37 | 24 | no | [preview](ext_1_final_preview.jpg) [plan](ext_1_plan.jpg) |
| ext_2 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.17 | 0 | m5 blocked | D42 | 25 | no | [preview](ext_2_final_preview.jpg) [plan](ext_2_plan.jpg) |
| ext_3 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.17 | 0 | m5 blocked | D29 | 15 | no | [preview](ext_3_final_preview.jpg) [plan](ext_3_plan.jpg) |
| ext_4 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.17 | 0 | m5 | D31 | 21 | no | [preview](ext_4_final_preview.jpg) [plan](ext_4_plan.jpg) |
| ext_5 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.17 | 0 | m5 blocked | D12 | 12 | no | [preview](ext_5_final_preview.jpg) [plan](ext_5_plan.jpg) |
| ext_6 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.17 | 0 | m5 blocked | D15 | 11 | yes | [preview](ext_6_final_preview.jpg) [plan](ext_6_plan.jpg) |
| ext_7 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.17 | 0 | m5 blocked | D10 | 10 | yes | [preview](ext_7_final_preview.jpg) [plan](ext_7_plan.jpg) |
| ext_8 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.67 | 0 | m5 blocked | D27 | 16 | no | [preview](ext_8_final_preview.jpg) [plan](ext_8_plan.jpg) |
| ext_9 | - | unknown | cycles | gate_validation | - | - | not run | not run | - | -6.00 | 0 | m5 | D23 | 13 | yes | [preview](ext_9_final_preview.jpg) [plan](ext_9_plan.jpg) |

polish attempt: the polish candidate (used only when final is polished). pull EV: the window pull of the render (window panes darkened by that many EV, §5); interior: the panes of a window between two rooms, pulled k EV steps only where they clip (clip before -> as written). camera: policy (`search` = ray-cast camera search, `m5` = the fixed rules) and score. ids: D from_documents, A added_by_ai, R rule (elements in view). check: verdict (confirmed mismatches). U: unverified pieces in view.

## Views per room

| room | type | level | views | polished | Cycles | cameras |
|---|---|---|---|---|---|---|
| r_L-1_dukkan | other | L-1 | 0 | 0 | 0 | - |
| r_L-1_hidrolik_asansor_4_kisiliktir | shaft | L-1 | 0 | 0 | 0 | - |
| r_L-1_merdiven | stair | L-1 | 0 | 0 | 0 | - |
| r_L-1_merdiven_2 | unknown | L-1 | 0 | 0 | 0 | - |
| r_L-1_merdiven_hall | hall | L-1 | 0 | 0 | 0 | - |
| r_L-2_asansor_boslugu | shaft | L-2 | 0 | 0 | 0 | - |
| r_L-2_asansor_makina_hidrolik | technical | L-2 | 0 | 0 | 0 | - |
| r_L-2_depo | storage | L-2 | 0 | 0 | 0 | - |
| r_L-2_hava_bacasi | shaft | L-2 | 0 | 0 | 0 | - |
| r_L-2_hidrafor | other | L-2 | 0 | 0 | 0 | - |
| r_L-2_merdiven | unknown | L-2 | 0 | 0 | 0 | - |
| r_L-2_oda | hall | L-2 | 0 | 0 | 0 | - |
| r_L-2_oda_2 | unknown | L-2 | 0 | 0 | 0 | - |
| r_L-2_su_deposu | storage | L-2 | 0 | 0 | 0 | - |
| r_L-2_wc | wc | L-2 | 0 | 0 | 0 | - |
| r_L-3_asansor_boslugu | shaft | L-3 | 0 | 0 | 0 | - |
| r_L-3_depo | storage | L-3 | 0 | 0 | 0 | - |
| r_L-3_hava_bacasi | shaft | L-3 | 0 | 0 | 0 | - |
| r_L-3_hava_bacasi_2 | shaft | L-3 | 0 | 0 | 0 | - |
| r_L-3_otopark | garage | L-3 | 0 | 0 | 0 | - |
| r_L0_a3 | living | L0 | 0 | 0 | 0 | - |
| r_L0_antre | hall | L0 | 0 | 0 | 0 | - |
| r_L0_antre_2 | hall | L0 | 0 | 0 | 0 | - |
| r_L0_banyo | bathroom | L0 | 0 | 0 | 0 | - |
| r_L0_banyo_2 | bathroom | L0 | 0 | 0 | 0 | - |
| r_L0_cocuk_odasi | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_cocuk_odasi_2 | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_depo | storage | L0 | 0 | 0 | 0 | - |
| r_L0_eb_yatak_odasi | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_eb_yatak_odasi_2 | bedroom | L0 | 0 | 0 | 0 | - |
| r_L0_hidrolik_asansor_4_kisiliktir | shaft | L0 | 0 | 0 | 0 | - |
| r_L0_merdiven | unknown | L0 | 0 | 0 | 0 | - |
| r_L0_merdiven_2 | unknown | L0 | 0 | 0 | 0 | - |
| r_L0_mutfak | kitchen | L0 | 0 | 0 | 0 | - |
| r_L0_mutfak_2 | kitchen | L0 | 0 | 0 | 0 | - |
| r_L0_salon | living | L0 | 0 | 0 | 0 | - |
| r_L1_a3 | living | L1 | 0 | 0 | 0 | - |
| r_L1_antre | hall | L1 | 0 | 0 | 0 | - |
| r_L1_antre_2 | hall | L1 | 0 | 0 | 0 | - |
| r_L1_banyo | bathroom | L1 | 0 | 0 | 0 | - |
| r_L1_banyo_2 | bathroom | L1 | 0 | 0 | 0 | - |
| r_L1_cocuk_odasi | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_cocuk_odasi_2 | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_depo | storage | L1 | 0 | 0 | 0 | - |
| r_L1_eb_yatak_odasi | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_eb_yatak_odasi_2 | bedroom | L1 | 0 | 0 | 0 | - |
| r_L1_hidrolik_asansor_4_kisiliktir | shaft | L1 | 0 | 0 | 0 | - |
| r_L1_mutfak | kitchen | L1 | 0 | 0 | 0 | - |
| r_L1_mutfak_2 | kitchen | L1 | 0 | 0 | 0 | - |
| r_L1_oda | unknown | L1 | 0 | 0 | 0 | - |
| r_L1_oda_2 | unknown | L1 | 0 | 0 | 0 | - |
| r_L1_salon | living | L1 | 0 | 0 | 0 | - |
| r_L2_a3 | living | L2 | 0 | 0 | 0 | - |
| r_L2_antre | hall | L2 | 0 | 0 | 0 | - |
| r_L2_antre_2 | hall | L2 | 0 | 0 | 0 | - |
| r_L2_banyo | bathroom | L2 | 0 | 0 | 0 | - |
| r_L2_banyo_2 | bathroom | L2 | 0 | 0 | 0 | - |
| r_L2_cocuk_odasi | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_cocuk_odasi_2 | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_depo | storage | L2 | 0 | 0 | 0 | - |
| r_L2_eb_yatak_odasi | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_eb_yatak_odasi_2 | bedroom | L2 | 0 | 0 | 0 | - |
| r_L2_hidrolik_asansor_4_kisiliktir | shaft | L2 | 0 | 0 | 0 | - |
| r_L2_merdiven | unknown | L2 | 0 | 0 | 0 | - |
| r_L2_merdiven_2 | unknown | L2 | 0 | 0 | 0 | - |
| r_L2_mutfak | kitchen | L2 | 0 | 0 | 0 | - |
| r_L2_mutfak_2 | kitchen | L2 | 0 | 0 | 0 | - |
| r_L2_salon | living | L2 | 0 | 0 | 0 | - |
| r_L3_a1 | living | L3 | 0 | 0 | 0 | - |
| r_L3_banyo | bathroom | L3 | 0 | 0 | 0 | - |
| r_L3_banyo_2 | bathroom | L3 | 0 | 0 | 0 | - |
| r_L3_cocuk_odasi | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_cocuk_odasi_2 | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_eb_yatak_odasi | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_eb_yatak_odasi_2 | bedroom | L3 | 0 | 0 | 0 | - |
| r_L3_hidrolik_asansor_4_kisiliktir | shaft | L3 | 0 | 0 | 0 | - |
| r_L3_hol | hall | L3 | 0 | 0 | 0 | - |
| r_L3_hol_2 | hall | L3 | 0 | 0 | 0 | - |
| r_L3_merdiven | unknown | L3 | 0 | 0 | 0 | - |
| r_L3_merdiven_2 | unknown | L3 | 0 | 0 | 0 | - |
| r_L3_mutfak | kitchen | L3 | 0 | 0 | 0 | - |
| r_L3_mutfak_2 | kitchen | L3 | 0 | 0 | 0 | - |
| r_L3_oda | stair | L3 | 0 | 0 | 0 | - |
| r_L3_oda_hall | hall | L3 | 0 | 0 | 0 | - |
| r_L3_salon | living | L3 | 0 | 0 | 0 | - |
| r_L4_asansor_mak_dair | technical | L4 | 0 | 0 | 0 | - |
| r_L4_banyo | bathroom | L4 | 0 | 0 | 0 | - |
| r_L4_banyo_2 | bathroom | L4 | 0 | 0 | 0 | - |
| r_L4_merdiven | unknown | L4 | 0 | 0 | 0 | - |
| r_L4_merdiven_2 | unknown | L4 | 0 | 0 | 0 | - |
| r_L4_oda | hall | L4 | 0 | 0 | 0 | - |
| r_L4_oda_2 | hall | L4 | 0 | 0 | 0 | - |
| r_L4_oda_3 | stair | L4 | 0 | 0 | 0 | - |
| r_L4_oda_3_hall | hall | L4 | 0 | 0 | 0 | - |
| r_L4_yatak_odasi | bedroom | L4 | 0 | 0 | 0 | - |
| r_L4_yatak_odasi_2 | bedroom | L4 | 0 | 0 | 0 | - |

Rooms without a rendered view: r_L-1_dukkan, r_L-1_hidrolik_asansor_4_kisiliktir, r_L-1_merdiven (stair core: the stair fills the room, its only camera point is inside the stair; the hall shows it (docs/milestone11.md §1.3 M5)), r_L-1_merdiven_2 (no furniture after layout and decor and 0.16 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-1_merdiven_hall (no furniture after layout and decor and 2.16 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-2_asansor_boslugu, r_L-2_asansor_makina_hidrolik (no furniture after layout and decor and 1.92 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-2_depo, r_L-2_hava_bacasi (no furniture after layout and decor and 0.47 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-2_hidrafor (no furniture after layout and decor and 1.72 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-2_merdiven (no furniture after layout and decor and 0.16 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-2_oda, r_L-2_oda_2 (no furniture after layout and decor and 0.12 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-2_su_deposu, r_L-2_wc, r_L-3_asansor_boslugu, r_L-3_depo (no furniture after layout and decor and 0.95 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-3_hava_bacasi (no furniture after layout and decor and 1.45 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-3_hava_bacasi_2 (no furniture after layout and decor and 1.45 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L-3_otopark, r_L0_a3, r_L0_antre, r_L0_antre_2, r_L0_banyo, r_L0_banyo_2, r_L0_cocuk_odasi, r_L0_cocuk_odasi_2, r_L0_depo (no furniture after layout and decor and 0.69 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L0_eb_yatak_odasi, r_L0_eb_yatak_odasi_2, r_L0_hidrolik_asansor_4_kisiliktir (no furniture after layout and decor and 2.35 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L0_merdiven (no furniture after layout and decor and 0.13 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L0_merdiven_2 (no furniture after layout and decor and 0.10 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L0_mutfak, r_L0_mutfak_2, r_L0_salon, r_L1_a3, r_L1_antre, r_L1_antre_2, r_L1_banyo, r_L1_banyo_2, r_L1_cocuk_odasi, r_L1_cocuk_odasi_2, r_L1_depo (no furniture after layout and decor and 0.69 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L1_eb_yatak_odasi, r_L1_eb_yatak_odasi_2, r_L1_hidrolik_asansor_4_kisiliktir (no furniture after layout and decor and 2.35 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L1_mutfak, r_L1_mutfak_2, r_L1_oda (no furniture after layout and decor and 0.13 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L1_oda_2 (no furniture after layout and decor and 0.10 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L1_salon, r_L2_a3, r_L2_antre, r_L2_antre_2, r_L2_banyo, r_L2_banyo_2, r_L2_cocuk_odasi, r_L2_cocuk_odasi_2, r_L2_depo (no furniture after layout and decor and 0.69 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L2_eb_yatak_odasi, r_L2_eb_yatak_odasi_2, r_L2_hidrolik_asansor_4_kisiliktir (no furniture after layout and decor and 2.35 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L2_merdiven (no furniture after layout and decor and 0.13 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L2_merdiven_2 (no furniture after layout and decor and 0.10 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L2_mutfak, r_L2_mutfak_2, r_L2_salon, r_L3_a1, r_L3_banyo, r_L3_banyo_2, r_L3_cocuk_odasi, r_L3_cocuk_odasi_2, r_L3_eb_yatak_odasi, r_L3_eb_yatak_odasi_2, r_L3_hidrolik_asansor_4_kisiliktir (no furniture after layout and decor and 2.30 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L3_hol, r_L3_hol_2, r_L3_merdiven (no furniture after layout and decor and 0.13 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L3_merdiven_2 (no furniture after layout and decor and 0.10 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L3_mutfak, r_L3_mutfak_2, r_L3_oda (stair core: the stair fills the room, its only camera point is inside the stair; the hall shows it (docs/milestone11.md §1.3 M5)), r_L3_oda_hall, r_L3_salon, r_L4_asansor_mak_dair, r_L4_banyo, r_L4_banyo_2, r_L4_merdiven (no furniture after layout and decor and 0.13 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L4_merdiven_2 (no furniture after layout and decor and 0.14 m2 < 2.5 m2: no view (docs/milestone7.md §6.2)), r_L4_oda, r_L4_oda_2, r_L4_oda_3 (stair core: the stair fills the room, its only camera point is inside the stair; the hall shows it (docs/milestone11.md §1.3 M5)), r_L4_oda_3_hall, r_L4_yatak_odasi, r_L4_yatak_odasi_2.

### Why Cycles

- ext_1: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_2: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_3: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_4: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_5: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_6: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_7: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_8: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)
- ext_9: gate_validation: exterior gate validation not_validated: the exterior views stay the Cycles render (gate/gate_calibration.json missing: gate calibrate did not run or failed)

## Mismatches (never auto-fixed)

| view | image | result | id | type | role | source | evidence | counted | notes |
|---|---|---|---|---|---|---|---|---|---|
| ext_6 | cycles | cross-check in_json_not_rendered | o_L0_003 | window | - | from_documents | real13.dwg gap:LINE:982E65,LINE:982E6F,LINE:982E71,LINE:982E59,LINE:982E5F derived 0.50; real13.dwg MTEXT:962A17+MTEXT:962A35 vector 0.90 | yes | visible 0.39, area 0.002 |
| ext_6 | cycles | cross-check in_json_not_rendered | d_L0_010 | door | - | from_documents | real13.dwg YAZI MTEXT:94E698 vector 0.90; real13.dwg ARC:94E6B6 vector 0.85; +1 more | yes | visible 0.38, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L0_011 | door | - | from_documents | real13.dwg SIVA LINE:982ED0,LINE:982ED2,LINE:982ED3 inferred 0.60; real13.dwg MTEXT:94EAF0+MTEXT:94EAEF vector 0.90 | yes | visible 0.37, area 0.000 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L0_013 | door | - | from_documents | real13.dwg SIVA LINE:982E8C,LINE:982E90 inferred 0.60 | yes | visible 0.36, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | o_L1_003 | window | - | from_documents | real13.dwg gap:LINE:98B8F1,LINE:98B8FB,LINE:98B8FD,LINE:98B903,LINE:98B909 derived 0.50; real13.dwg MTEXT:98B4D3+MTEXT:98B4F1 vector 0.90 | yes | visible 0.38, area 0.002 |
| ext_6 | cycles | cross-check in_json_not_rendered | d_L1_010 | door | - | from_documents | real13.dwg YAZI MTEXT:98B03D vector 0.90; real13.dwg ARC:98B05B vector 0.85; +1 more | yes | visible 0.39, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L1_011 | door | - | from_documents | real13.dwg SIVA LINE:98B88A,LINE:98B88C,LINE:98B88D inferred 0.60; real13.dwg MTEXT:98B2D0+MTEXT:98B2CF vector 0.90 | yes | visible 0.37, area 0.000 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L1_013 | door | - | from_documents | real13.dwg SIVA LINE:98B8D4,LINE:98B8D8 inferred 0.60 | yes | visible 0.36, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | o_L2_003 | window | - | from_documents | real13.dwg gap:LINE:98E6E4,LINE:98E6EE,LINE:98E6F0,LINE:98E6F6,LINE:98E6FC derived 0.50; real13.dwg MTEXT:98E2C6+MTEXT:98E2E4 vector 0.90 | yes | visible 0.39, area 0.002 |
| ext_6 | cycles | cross-check in_json_not_rendered | d_L2_010 | door | - | from_documents | real13.dwg YAZI MTEXT:98DE30 vector 0.90; real13.dwg ARC:98DE4E vector 0.85; +1 more | yes | visible 0.38, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L2_011 | door | - | from_documents | real13.dwg SIVA LINE:98E67D,LINE:98E67F,LINE:98E680 inferred 0.60; real13.dwg MTEXT:98E0C3+MTEXT:98E0C2 vector 0.90 | yes | visible 0.39, area 0.000 |
| ext_6 | cycles | cross-check in_json_not_rendered | o_L3_003 | window | - | from_documents | real13.dwg gap:LINE:9910A8,LINE:9910AA,LINE:9914D7,LINE:9914E1,LINE:9914E3,LINE:9910A9,LINE:9910AB,LINE:9910DC,LINE:9914E9,LINE:9914EF derived 0.50; real13.dwg MTEXT:9910B9+MTEXT:9910D7 vector 0.90 | yes | visible 0.38, area 0.002 |
| ext_6 | cycles | cross-check in_json_not_rendered | d_L3_007 | door | - | from_documents | real13.dwg YAZI MTEXT:990C23 vector 0.90; real13.dwg ARC:990C41 vector 0.85; +1 more | yes | visible 0.36, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | win_L3_016 | door | - | from_documents | real13.dwg DUVAR LINE:990A88,LINE:990A91,LINE:990ED0,LINE:990ED2,LINE:990ED4,LINE:990ED5,LINE:990ED9,LINE:990EDC,LINE:990EDE,LINE:990EE0,LINE:990EE3,LINE:990EE6,LINE:990EFE,LINE:9914BA,LINE:9914BE inferred 0.60 | yes | visible 0.37, area 0.001 |
| ext_6 | cycles | cross-check in_json_not_rendered | o_L4_001 | door | - | from_documents | real13.dwg gap:LINE:96580B,LINE:99B7D3,LINE:99B7D5,LINE:99B805,LINE:95205E,LINE:95377D,LINE:953786,LINE:953787,LINE:99B787,LINE:99B78E,LINE:99B791,LINE:99B793,LINE:99B794,LINE:99B802,LINE:99B806,LWPOLYLINE:99B80E derived 0.50; real13.dwg MTEXT:9CD8B8+MTEXT:9CD89F vector 0.90 | yes | visible 0.36, area 0.002 |
| ext_6 | cycles | cross-check in_json_not_rendered | o_L4_003 | door | - | from_documents | real13.dwg DUVAR LINE:95192C,LINE:957DC5,LINE:9657B2,LINE:9657B3,LINE:99B71B,LINE:99B75D,LINE:99B80A,LINE:9CE82B inferred 0.60 | yes | visible 0.38, area 0.002 |
| ext_6 | cycles | cross-check roof_not_rendered | roof | vault | - | building | - | yes | - |
| ext_7 | cycles | cross-check in_json_not_rendered | o_L-3_001 | door | - | from_documents | real13.dwg gap:LINE:94ED61,LINE:96B49D,LINE:9A31A2,LINE:9A31A3,LINE:9A31A4,LINE:9A31E9,LINE:9A5322,LINE:9A5326,LINE:9A8BFE,LINE:9A8BFF,LINE:94E55D,LINE:94E564,LINE:94E579,LINE:9A31A0,LINE:9A31C9,LINE:9A31CA,LINE:9A31CB,LINE:9A31CD,LINE:9A31CE,LINE:9A31CF,LINE:9A31D0,LINE:9A31D1,LINE:9A31D2,LINE:9A31D4,LINE:9A31D5,LINE:9A31DB,LINE:9A31DC,LINE:9A31DD,LINE:9A31DE,LINE:9A31DF,LINE:9A3A04,LINE:9A3A05,LINE:9A3A06,LINE:9A5324,LINE:9A5325,LINE:9A5E22,LINE:9A5E23,LINE:9A5E24,LINE:9A5E26,LINE:9A5E27,LINE:9A5E28,LINE:9A5E29,LINE:9A5E2A,LINE:9A5E2C,LINE:9A5E2D,LINE:9A5E2E,LINE:9A5E2F,LINE:9A8C3E,LINE:9A8C41,LINE:9A8C43,LINE:9AF04B,LINE:9AF050,LINE:9AF05E,LINE:9AF05F,LINE:9AF060,LINE:9AF062,LINE:9AF063,LINE:9AF064,LINE:9AF065,LINE:9AF066,LINE:9AF068,LINE:9AF1E8 derived 0.50; wenart.reading_agent derived 0.55; +1 more | yes | visible 0.35, area 0.000 |
| ext_7 | cycles | cross-check in_json_not_rendered | d_L0_010 | door | - | from_documents | real13.dwg YAZI MTEXT:94E698 vector 0.90; real13.dwg ARC:94E6B6 vector 0.85; +1 more | yes | visible 0.38, area 0.002 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L0_008 | window | - | from_documents | real13.dwg LINE:962AB7,LWPOLYLINE:962AB6 vector 0.90; real13.dwg MTEXT:985FAA+MTEXT:985FAE vector 0.90; +2 more | yes | visible 0.38, area 0.006 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L0_014 | door | - | from_documents | real13.dwg SIVA LINE:982ED0,LINE:982ED2,LINE:982ED3 inferred 0.60 | yes | visible 0.38, area 0.001 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L0_015 | window | - | from_documents | real13.dwg SIVA LINE:94E3E4,LINE:962AFB,LINE:982EC5,LINE:9C7BA4,LINE:9C7BA8,LINE:9C7BB5,LINE:982EC6,LINE:982EC8,LINE:982ECA inferred 0.60; real13.dwg MTEXT:962AD6+MTEXT:962AF4 vector 0.90; +1 more | yes | visible 0.37, area 0.001 |
| ext_7 | cycles | cross-check in_json_not_rendered | d_L1_010 | door | - | from_documents | real13.dwg YAZI MTEXT:98B03D vector 0.90; real13.dwg ARC:98B05B vector 0.85; +1 more | yes | visible 0.36, area 0.002 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L1_008 | window | - | from_documents | real13.dwg LINE:98B563,LWPOLYLINE:98B562 vector 0.90; real13.dwg MTEXT:98B9B0+MTEXT:98B9B4 vector 0.90; +2 more | yes | visible 0.38, area 0.006 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L1_014 | door | - | from_documents | real13.dwg SIVA LINE:98B88A,LINE:98B88C,LINE:98B88D inferred 0.60 | yes | visible 0.36, area 0.001 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L1_015 | window | - | from_documents | real13.dwg SIVA LINE:98AF02,LINE:98B5AF,LINE:98B89F,LINE:9C7B8A,LINE:9C7B8E,LINE:9C7B9D,LINE:98B8A0,LINE:98B8A2,LINE:98B8A4 inferred 0.60; real13.dwg MTEXT:98B586+MTEXT:98B5A4 vector 0.90; +1 more | yes | visible 0.40, area 0.001 |
| ext_7 | cycles | cross-check in_json_not_rendered | d_L2_010 | door | - | from_documents | real13.dwg YAZI MTEXT:98DE30 vector 0.90; real13.dwg ARC:98DE4E vector 0.85; +1 more | yes | visible 0.37, area 0.002 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L2_008 | window | - | from_documents | real13.dwg LINE:98E356,LWPOLYLINE:98E355 vector 0.90; real13.dwg MTEXT:98E7A3+MTEXT:98E7A7 vector 0.90; +2 more | yes | visible 0.36, area 0.006 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L2_014 | door | - | from_documents | real13.dwg SIVA LINE:98E67D,LINE:98E67F,LINE:98E680 inferred 0.60 | yes | visible 0.41, area 0.001 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L2_015 | window | - | from_documents | real13.dwg SIVA LINE:98DCF5,LINE:98E3A2,LINE:98E692,LINE:9C7C0F,LINE:9C7C13,LINE:9C7C20,LINE:98E693,LINE:98E695,LINE:98E697 inferred 0.60; real13.dwg MTEXT:98E379+MTEXT:98E397 vector 0.90; +1 more | yes | visible 0.36, area 0.001 |
| ext_7 | cycles | cross-check in_json_not_rendered | d_L3_007 | door | - | from_documents | real13.dwg YAZI MTEXT:990C23 vector 0.90; real13.dwg ARC:990C41 vector 0.85; +1 more | yes | visible 0.39, area 0.002 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L3_011 | window | - | from_documents | real13.dwg LINE:991149,LWPOLYLINE:991148 vector 0.90; real13.dwg MTEXT:991596+MTEXT:99159A vector 0.90; +2 more | yes | visible 0.37, area 0.006 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L3_017 | door | - | from_documents | real13.dwg DUVAR LINE:990AD7,LINE:990ADB,LINE:990D80,LINE:990D82,LINE:990D84,LINE:990D85,LINE:990D89,LINE:990D8C,LINE:990D8E,LINE:990D90,LINE:990D93,LINE:990D96,LINE:990DAE,LINE:991470,LINE:991472,LINE:991473 inferred 0.60 | yes | visible 0.39, area 0.001 |
| ext_7 | cycles | cross-check in_json_not_rendered | win_L3_018 | window | - | from_documents | real13.dwg LINE:990AE8,LINE:991195,LINE:991485,LINE:9C7C7A,LINE:9C7C7E,LINE:9C7C8B,LINE:990AB9,LINE:99115D,LINE:991193,LINE:991486,LINE:991488,LINE:99148A inferred 0.60; real13.dwg MTEXT:99116C+MTEXT:99118A vector 0.90; +1 more | yes | visible 0.38, area 0.001 |
| ext_7 | cycles | cross-check in_json_not_rendered | o_L4_001 | door | - | from_documents | real13.dwg gap:LINE:96580B,LINE:99B7D3,LINE:99B7D5,LINE:99B805,LINE:95205E,LINE:95377D,LINE:953786,LINE:953787,LINE:99B787,LINE:99B78E,LINE:99B791,LINE:99B793,LINE:99B794,LINE:99B802,LINE:99B806,LWPOLYLINE:99B80E derived 0.50; real13.dwg MTEXT:9CD8B8+MTEXT:9CD89F vector 0.90 | yes | visible 0.39, area 0.001 |
| ext_7 | cycles | cross-check in_json_not_rendered | o_L4_003 | door | - | from_documents | real13.dwg DUVAR LINE:95192C,LINE:957DC5,LINE:9657B2,LINE:9657B3,LINE:99B71B,LINE:99B75D,LINE:99B80A,LINE:9CE82B inferred 0.60 | yes | visible 0.38, area 0.003 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L-3_001 | window | - | from_documents | real13.dwg LINE:9AB8C5,LINE:9AB8C2,LINE:9AB8BA,LINE:9AB8C1,LINE:9AB8C0,LINE:9AB8C3,LINE:9AB8C4,LINE:9AB8ED,LINE:9AB8EC,LINE:9AB8E7,LINE:9AB8EB vector 0.90; wenart.reading_agent derived 0.75 | yes | visible 0.38, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L-3_002 | window | - | from_documents | real13.dwg LINE:9A8BF1,LINE:9A8BC4,LINE:9A8BF0,LINE:9A8BEA,LINE:9A8BEF,LINE:9A8BF2,LINE:9A8BBF,LINE:9A8BC5,LINE:9A8BC2,LINE:9A8BB8,LINE:9A8BC1 vector 0.90; real13.dwg MTEXT:9A8BD3+MTEXT:9A8BCF vector 0.90 | yes | visible 0.41, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L-2_001 | window | - | from_documents | real13.dwg LWPOLYLINE:9C6895,LINE:9C6898,LINE:9C6894,LINE:9C6899 vector 0.90 | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L-2_002 | window | - | from_documents | real13.dwg LINE:9C6AC5,LINE:9C6ADC,LINE:9C6AE8 vector 0.90; real13.dwg MTEXT:9C6ACD vector 0.90 | yes | visible 0.36, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L0_001 | window | - | from_documents | real13.dwg LWPOLYLINE:964A9C,LINE:964A9F,LINE:964A9E,LWPOLYLINE:99E0CC,LWPOLYLINE:9A102D vector 0.90; real13.dwg MTEXT:964A9B+MTEXT:964A7D vector 0.90 | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L0_002 | window | - | from_documents | real13.dwg LINE:94E954,LINE:94E953,LWPOLYLINE:94E951,LWPOLYLINE:99E0CC,LWPOLYLINE:9A102D vector 0.90; real13.dwg MTEXT:982599+MTEXT:982595 vector 0.90 | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L0_006 | door | - | from_documents | real13.dwg YAZI MTEXT:94E727 vector 0.90; real13.dwg KAPI-KASA LINE:94E742,LINE:94E743 vector 0.85; +1 more | yes | visible 0.37, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | o_L0_003 | window | - | from_documents | real13.dwg gap:LINE:982E65,LINE:982E6F,LINE:982E71,LINE:982E59,LINE:982E5F derived 0.50; real13.dwg MTEXT:962A17+MTEXT:962A35 vector 0.90 | yes | visible 0.39, area 0.000 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L0_012 | door | - | from_documents | real13.dwg YAZI MTEXT:94E864 vector 0.90; real13.dwg ARC:94E862,LINE:94E85D vector 0.95; +1 more | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L0_013 | door | - | from_documents | real13.dwg YAZI MTEXT:94EB3C vector 0.90; real13.dwg ARC:94EB3A,LINE:94EB37 vector 0.95; +1 more | yes | visible 0.40, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L0_008 | window | - | from_documents | real13.dwg LINE:962AB7,LWPOLYLINE:962AB6 vector 0.90; real13.dwg MTEXT:985FAA+MTEXT:985FAE vector 0.90; +2 more | yes | visible 0.39, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L0_009 | window | - | from_documents | real13.dwg SIVA LINE:982E9F,LINE:982EA1,LINE:982EA3,HATCH:9AF322#9,LINE:964A70,LINE:964A71,LINE:964A72,LINE:964A73,LINE:964A74,LINE:964A8F,LINE:982E9A,LINE:982EA4,LINE:982F6A,LINE:982F6C,LINE:982F6E,LINE:982F70,LINE:982DB8,LINE:982DB9,LINE:982DBB,LINE:982DBE,LINE:982DB3,LINE:982DB6,HATCH:9AF322#10,LINE:94E925,LINE:94E926,LINE:94E927,LINE:94E928,LINE:94E929,LINE:94E944,LINE:982E1E,LINE:982E1F,LINE:982E2C,LINE:982F7E,LINE:982F80,LINE:982E20,LINE:982E23,LINE:982E25,LINE:982E26 inferred 0.60; real13.dwg MTEXT:964A6B+MTEXT:964A4D vector 0.90 | yes | visible 0.39, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L0_011 | door | - | from_documents | real13.dwg SIVA LINE:982ED0,LINE:982ED2,LINE:982ED3 inferred 0.60; real13.dwg MTEXT:94EAF0+MTEXT:94EAEF vector 0.90 | yes | visible 0.39, area 0.003 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L0_015 | window | - | from_documents | real13.dwg SIVA LINE:94E3E4,LINE:962AFB,LINE:982EC5,LINE:9C7BA4,LINE:9C7BA8,LINE:9C7BB5,LINE:982EC6,LINE:982EC8,LINE:982ECA inferred 0.60; real13.dwg MTEXT:962AD6+MTEXT:962AF4 vector 0.90; +1 more | yes | visible 0.41, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L1_001 | window | - | from_documents | real13.dwg LWPOLYLINE:98B61C,LINE:98B61F,LINE:98B61E,LWPOLYLINE:9A102E vector 0.90; real13.dwg MTEXT:98B61B+MTEXT:98B5FD vector 0.90 | yes | visible 0.36, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L1_002 | window | - | from_documents | real13.dwg LINE:98B224,LINE:98B223,LWPOLYLINE:98B221,LWPOLYLINE:9A102E vector 0.90; real13.dwg MTEXT:98B79C+MTEXT:98B798 vector 0.90 | yes | visible 0.36, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L1_006 | door | - | from_documents | real13.dwg YAZI MTEXT:98B0CC vector 0.90; real13.dwg KAPI-KASA LINE:98B0E7,LINE:98B0E8 vector 0.85; +1 more | yes | visible 0.39, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | o_L1_003 | window | - | from_documents | real13.dwg gap:LINE:98B8F1,LINE:98B8FB,LINE:98B8FD,LINE:98B903,LINE:98B909 derived 0.50; real13.dwg MTEXT:98B4D3+MTEXT:98B4F1 vector 0.90 | yes | visible 0.40, area 0.000 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L1_013 | door | - | from_documents | real13.dwg YAZI MTEXT:98B319 vector 0.90; real13.dwg ARC:98B317,LINE:98B314 vector 0.95; +1 more | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L1_008 | window | - | from_documents | real13.dwg LINE:98B563,LWPOLYLINE:98B562 vector 0.90; real13.dwg MTEXT:98B9B0+MTEXT:98B9B4 vector 0.90; +2 more | yes | visible 0.38, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L1_009 | window | - | from_documents | real13.dwg SIVA LINE:98B8C3,LINE:98B8C5,LINE:98B8C7,HATCH:9AF324#9,LINE:98B5F0,LINE:98B5F1,LINE:98B5F2,LINE:98B5F3,LINE:98B5F4,LINE:98B60F,LINE:98B628,LINE:98B62A,LINE:98B62C,LINE:98B62E,LINE:98B8BE,LINE:98B8C8,LINE:98B7FF,LINE:98B800,LINE:98B802,LINE:98B805,LINE:98B7FA,LINE:98B7FD,HATCH:9AF324#10,LINE:98B1FA,LINE:98B1FB,LINE:98B1FC,LINE:98B1FD,LINE:98B1FE,LINE:98B217,LINE:98B5B8,LINE:98B5BA,LINE:98B86B,LINE:98B86C,LINE:98B879,LINE:98B86D,LINE:98B870,LINE:98B872,LINE:98B873 inferred 0.60; real13.dwg MTEXT:98B5EB+MTEXT:98B5CD vector 0.90 | yes | visible 0.38, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L1_010 | window | - | from_documents | real13.dwg SIVA LINE:98B8C3,LINE:98B8C5,LINE:98B8C7,HATCH:9AF324#9,LINE:98B5F0,LINE:98B5F1,LINE:98B5F2,LINE:98B5F3,LINE:98B5F4,LINE:98B60F,LINE:98B628,LINE:98B62A,LINE:98B62C,LINE:98B62E,LINE:98B8BE,LINE:98B8C8,LINE:98B7FF,LINE:98B800,LINE:98B802,LINE:98B805,LINE:98B7FA,LINE:98B7FD,HATCH:9AF324#10,LINE:98B1FA,LINE:98B1FB,LINE:98B1FC,LINE:98B1FD,LINE:98B1FE,LINE:98B217,LINE:98B5B8,LINE:98B5BA,LINE:98B86B,LINE:98B86C,LINE:98B879,LINE:98B86D,LINE:98B870,LINE:98B872,LINE:98B873 inferred 0.60; real13.dwg MTEXT:98B1D7+MTEXT:98B1F5 vector 0.90; +1 more | yes | visible 0.38, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L1_011 | door | - | from_documents | real13.dwg SIVA LINE:98B88A,LINE:98B88C,LINE:98B88D inferred 0.60; real13.dwg MTEXT:98B2D0+MTEXT:98B2CF vector 0.90 | yes | visible 0.36, area 0.003 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L1_015 | window | - | from_documents | real13.dwg SIVA LINE:98AF02,LINE:98B5AF,LINE:98B89F,LINE:9C7B8A,LINE:9C7B8E,LINE:9C7B9D,LINE:98B8A0,LINE:98B8A2,LINE:98B8A4 inferred 0.60; real13.dwg MTEXT:98B586+MTEXT:98B5A4 vector 0.90; +1 more | yes | visible 0.36, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L2_001 | window | - | from_documents | real13.dwg LWPOLYLINE:98E40F,LINE:98E412,LINE:98E411,LWPOLYLINE:9A102F vector 0.90; real13.dwg MTEXT:98E40E+MTEXT:98E3F0 vector 0.90 | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L2_002 | window | - | from_documents | real13.dwg LINE:98E017,LINE:98E016,LWPOLYLINE:98E014,LWPOLYLINE:9A102F vector 0.90; real13.dwg MTEXT:98E58F+MTEXT:98E58B vector 0.90 | yes | visible 0.38, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L2_006 | door | - | from_documents | real13.dwg YAZI MTEXT:98DEBF vector 0.90; real13.dwg KAPI-KASA LINE:98DEDA,LINE:98DEDB vector 0.85; +1 more | yes | visible 0.36, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | o_L2_003 | window | - | from_documents | real13.dwg gap:LINE:98E6E4,LINE:98E6EE,LINE:98E6F0,LINE:98E6F6,LINE:98E6FC derived 0.50; real13.dwg MTEXT:98E2C6+MTEXT:98E2E4 vector 0.90 | yes | visible 0.36, area 0.000 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L2_012 | door | - | from_documents | real13.dwg YAZI MTEXT:98DFBC vector 0.90; real13.dwg ARC:98DFBA,LINE:98DFB5 vector 0.95; +1 more | yes | visible 0.36, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L2_013 | door | - | from_documents | real13.dwg YAZI MTEXT:98E10C vector 0.90; real13.dwg ARC:98E10A,LINE:98E107 vector 0.95; +1 more | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L2_008 | window | - | from_documents | real13.dwg LINE:98E356,LWPOLYLINE:98E355 vector 0.90; real13.dwg MTEXT:98E7A3+MTEXT:98E7A7 vector 0.90; +2 more | yes | visible 0.37, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L2_009 | window | - | from_documents | real13.dwg SIVA LINE:98E6B6,LINE:98E6B8,LINE:98E6BA,HATCH:9AF325#9,LINE:98E3E3,LINE:98E3E4,LINE:98E3E5,LINE:98E3E6,LINE:98E3E7,LINE:98E402,LINE:98E41B,LINE:98E41D,LINE:98E41F,LINE:98E421,LINE:98E6B1,LINE:98E6BB,LINE:98E5F2,LINE:98E5F3,LINE:98E5F5,LINE:98E5F8,LINE:98E5ED,LINE:98E5F0,HATCH:9AF325#10,LINE:98DFED,LINE:98DFEE,LINE:98DFEF,LINE:98DFF0,LINE:98DFF1,LINE:98E00A,LINE:98E3AB,LINE:98E3AD,LINE:98E65E,LINE:98E65F,LINE:98E66C,LINE:98E660,LINE:98E663,LINE:98E665,LINE:98E666 inferred 0.60; real13.dwg MTEXT:98E3DE+MTEXT:98E3C0 vector 0.90 | yes | visible 0.38, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L2_010 | window | - | from_documents | real13.dwg SIVA LINE:98E6B6,LINE:98E6B8,LINE:98E6BA,HATCH:9AF325#9,LINE:98E3E3,LINE:98E3E4,LINE:98E3E5,LINE:98E3E6,LINE:98E3E7,LINE:98E402,LINE:98E41B,LINE:98E41D,LINE:98E41F,LINE:98E421,LINE:98E6B1,LINE:98E6BB,LINE:98E5F2,LINE:98E5F3,LINE:98E5F5,LINE:98E5F8,LINE:98E5ED,LINE:98E5F0,HATCH:9AF325#10,LINE:98DFED,LINE:98DFEE,LINE:98DFEF,LINE:98DFF0,LINE:98DFF1,LINE:98E00A,LINE:98E3AB,LINE:98E3AD,LINE:98E65E,LINE:98E65F,LINE:98E66C,LINE:98E660,LINE:98E663,LINE:98E665,LINE:98E666 inferred 0.60; real13.dwg MTEXT:98DFCA+MTEXT:98DFE8 vector 0.90; +1 more | yes | visible 0.38, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L2_011 | door | - | from_documents | real13.dwg SIVA LINE:98E67D,LINE:98E67F,LINE:98E680 inferred 0.60; real13.dwg MTEXT:98E0C3+MTEXT:98E0C2 vector 0.90 | yes | visible 0.40, area 0.003 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L2_015 | window | - | from_documents | real13.dwg SIVA LINE:98DCF5,LINE:98E3A2,LINE:98E692,LINE:9C7C0F,LINE:9C7C13,LINE:9C7C20,LINE:98E693,LINE:98E695,LINE:98E697 inferred 0.60; real13.dwg MTEXT:98E379+MTEXT:98E397 vector 0.90; +1 more | yes | visible 0.35, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L3_001 | window | - | from_documents | real13.dwg LINE:991204,LWPOLYLINE:991202,LINE:991205,LWPOLYLINE:9A1030 vector 0.90; real13.dwg MTEXT:991201+MTEXT:9911E3 vector 0.90 | yes | visible 0.39, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L3_002 | window | - | from_documents | real13.dwg LINE:990E0A,LINE:990E09,LWPOLYLINE:990E07,LWPOLYLINE:9A1030 vector 0.90; real13.dwg MTEXT:991382+MTEXT:99137E vector 0.90 | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L3_003 | door | - | from_documents | real13.dwg HATCH:998F40#6,LINE:990CC9,LINE:990CCD,LINE:990CCE vector 0.90; orchestrator/architect_answers.json inferred 0.60 | yes | visible 0.37, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | o_L3_003 | window | - | from_documents | real13.dwg gap:LINE:9910A8,LINE:9910AA,LINE:9914D7,LINE:9914E1,LINE:9914E3,LINE:9910A9,LINE:9910AB,LINE:9910DC,LINE:9914E9,LINE:9914EF derived 0.50; real13.dwg MTEXT:9910B9+MTEXT:9910D7 vector 0.90 | yes | visible 0.38, area 0.000 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L3_010 | door | - | from_documents | real13.dwg YAZI MTEXT:990DAF vector 0.90; real13.dwg ARC:990DAD,LINE:990DA8 vector 0.95; +1 more | yes | visible 0.38, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | d_L3_011 | door | - | from_documents | real13.dwg YAZI MTEXT:990EFF vector 0.90; real13.dwg ARC:990EFD,LINE:990EFA vector 0.95; +1 more | yes | visible 0.38, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L3_011 | window | - | from_documents | real13.dwg LINE:991149,LWPOLYLINE:991148 vector 0.90; real13.dwg MTEXT:991596+MTEXT:99159A vector 0.90; +2 more | yes | visible 0.37, area 0.002 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L3_012 | window | - | from_documents | real13.dwg LINE:990A86,LINE:990A8F,LINE:990E0C,LINE:990E0D,LINE:99120B,LINE:99120D,LINE:9914A9,LINE:9914AB,LINE:9914AD,HATCH:9AF326#9,LINE:9911D6,LINE:9911D7,LINE:9911D8,LINE:9911D9,LINE:9911DA,LINE:9911F5,LINE:99120E,LINE:991210,LINE:991212,LINE:991214,LINE:9914A4,LINE:9914AE,LINE:990A85,LINE:990A8D,LINE:990AD5,LINE:9911A5,LINE:991217,LINE:991219,LINE:9913E5,LINE:9913E6,LINE:9913E8,LINE:9913EB,LINE:990AD8,LINE:9911A3,LINE:9913E0,LINE:9913E3,HATCH:9AF326#10,LINE:990DE0,LINE:990DE1,LINE:990DE2,LINE:990DE3,LINE:990DE4,LINE:990DFD,LINE:99119E,LINE:9911A0,LINE:991451,LINE:991452,LINE:99145F,LINE:990AD6,LINE:99119B,LINE:99119D,LINE:991453,LINE:991456,LINE:991458,LINE:991459 inferred 0.60; real13.dwg MTEXT:9911D1+MTEXT:9911B3 vector 0.90 | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L3_013 | window | - | from_documents | real13.dwg LINE:990A86,LINE:990A8F,LINE:990E0C,LINE:990E0D,LINE:99120B,LINE:99120D,LINE:9914A9,LINE:9914AB,LINE:9914AD,HATCH:9AF326#9,LINE:9911D6,LINE:9911D7,LINE:9911D8,LINE:9911D9,LINE:9911DA,LINE:9911F5,LINE:99120E,LINE:991210,LINE:991212,LINE:991214,LINE:9914A4,LINE:9914AE,LINE:990A85,LINE:990A8D,LINE:990AD5,LINE:9911A5,LINE:991217,LINE:991219,LINE:9913E5,LINE:9913E6,LINE:9913E8,LINE:9913EB,LINE:990AD8,LINE:9911A3,LINE:9913E0,LINE:9913E3,HATCH:9AF326#10,LINE:990DE0,LINE:990DE1,LINE:990DE2,LINE:990DE3,LINE:990DE4,LINE:990DFD,LINE:99119E,LINE:9911A0,LINE:991451,LINE:991452,LINE:99145F,LINE:990AD6,LINE:99119B,LINE:99119D,LINE:991453,LINE:991456,LINE:991458,LINE:991459 inferred 0.60; real13.dwg MTEXT:990DBD+MTEXT:990DDB vector 0.90; +1 more | yes | visible 0.35, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L3_014 | door | - | from_documents | real13.dwg DUVAR LINE:990AD7,LINE:990ADB,LINE:990D80,LINE:990D82,LINE:990D84,LINE:990D85,LINE:990D89,LINE:990D8C,LINE:990D8E,LINE:990D90,LINE:990D93,LINE:990D96,LINE:990DAE,LINE:991470,LINE:991472,LINE:991473 inferred 0.60; real13.dwg MTEXT:990EB6+MTEXT:990EB5 vector 0.90 | yes | visible 0.37, area 0.003 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L3_018 | window | - | from_documents | real13.dwg LINE:990AE8,LINE:991195,LINE:991485,LINE:9C7C7A,LINE:9C7C7E,LINE:9C7C8B,LINE:990AB9,LINE:99115D,LINE:991193,LINE:991486,LINE:991488,LINE:99148A inferred 0.60; real13.dwg MTEXT:99116C+MTEXT:99118A vector 0.90; +1 more | yes | visible 0.37, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | win_L4_001 | window | - | from_documents | real13.dwg LINE:996B46,LINE:996B45,LWPOLYLINE:996B43 vector 0.90; real13.dwg MTEXT:996C05+MTEXT:996C01 vector 0.90 | yes | visible 0.36, area 0.001 |
| ext_9 | cycles | cross-check in_json_not_rendered | o_L4_002 | window | - | from_documents | real13.dwg DUVAR LINE:996AB6,LINE:996AB8,LINE:996ABD,LINE:996B70,LINE:996BE1,LINE:996BE3,LINE:996C0C,LINE:996C0D,LINE:996C0F,LINE:996C12,LINE:996ABF,LINE:996B6E,LINE:996C07,LINE:996C0A,HATCH:9AF345#6,LINE:996ABE,LINE:996B1C,LINE:996B1D,LINE:996B1E,LINE:996B1F,LINE:996B20,LINE:996B39,LINE:996B69,LINE:996B6B,LINE:9DE428,LINE:99B7B6,LINE:99B7BC,LINE:9DE427,LINE:96580B,LINE:996B68,LINE:99B7D3,LINE:99B7D5,LINE:99B805,LINE:9DDD2F,LINE:9DDD7B,LINE:9DDD7C inferred 0.60; real13.dwg MTEXT:996BCC+MTEXT:996BAE vector 0.90 | yes | visible 0.38, area 0.002 |
| ext_9 | cycles | cross-check roof_not_rendered | roof | vault | - | building | - | yes | - |

## Needs review

- ext_6: confirmed mismatch or cross-check finding on the Cycles render
- ext_7: confirmed mismatch or cross-check finding on the Cycles render
- ext_9: confirmed mismatch or cross-check finding on the Cycles render

## Building JSON: unverified items and conflicts

Status: ok.

Unverified items:

- w_L-2_032
- w_L-2_033
- w_L-2_034
- w_L0_068
- w_L0_069
- w_L0_070
- w_L0_072
- w_L0_074
- w_L0_076
- w_L0_077
- w_L0_078
- w_L0_081
- w_L0_083
- w_L0_084
- w_L0_086
- w_L1_068
- w_L1_069
- w_L1_070
- w_L1_072
- w_L1_074
- w_L1_076
- w_L1_077
- w_L1_078
- w_L1_081
- w_L1_083
- w_L1_084
- w_L1_086
- w_L2_068
- w_L2_069
- w_L2_070
- w_L2_072
- w_L2_074
- w_L2_076
- w_L2_077
- w_L2_078
- w_L2_081
- w_L2_083
- w_L2_084
- w_L2_086
- w_L3_073
- w_L3_074
- w_L3_075
- w_L3_077
- w_L3_079
- w_L3_080
- w_L3_081
- w_L3_083
- w_L3_084
- w_L3_085
- w_L3_086
- w_L3_088
- w_L4_051
- w_L4_052
- w_L4_053
- w_L-1_a1
- w_L-1_a2
- w_L-1_a3
- w_L-1_a4
- w_L-1_a5
- w_L-1_a6
- w_L-1_a7
- w_L-1_a8
- w_L-1_a9
- w_L-1_a10
- w_L0_a1
- w_L0_a2
- w_L0_a3
- w_L0_a4
- w_L0_a5
- w_L0_a6
- w_L1_a1
- w_L1_a2
- w_L1_a3
- w_L1_a4
- w_L1_a5
- w_L1_a6
- w_L2_a1
- w_L2_a2
- w_L2_a3
- w_L2_a4
- w_L2_a5
- w_L2_a6
- w_L3_a1
- w_L3_a2
- w_L3_a3
- w_L3_a4
- w_L3_a5
- w_L3_a6
- w_L-2_a1
- w_L0_f1_1
- w_L0_f1_2
- w_L0_f1_3
- w_L0_f1_4
- w_L1_f1_1
- w_L1_f1_2
- w_L1_f1_3
- w_L1_f1_4
- w_L2_f1_1
- w_L2_f1_2
- w_L2_f1_3
- w_L2_f1_4
- w_L3_f1_1
- w_L3_f1_2
- w_L3_f1_3
- w_L3_f1_4
- win_L-3_001
- o_L-3_001
- o_L-2_001
- d_L0_003
- o_L0_001
- o_L0_003
- win_L0_009
- win_L0_010
- win_L0_011
- win_L0_012
- win_L0_013
- win_L0_014
- win_L0_015
- d_L1_003
- o_L1_001
- o_L1_003
- win_L1_009
- win_L1_010
- win_L1_011
- win_L1_012
- win_L1_013
- win_L1_014
- win_L1_015
- o_L1_004
- d_L2_003
- o_L2_001
- o_L2_003
- win_L2_009
- win_L2_010
- win_L2_011
- win_L2_012
- win_L2_013
- win_L2_014
- win_L2_015
- o_L2_004
- o_L3_001
- o_L3_003
- win_L3_012
- win_L3_013
- win_L3_014
- win_L3_015
- win_L3_016
- win_L3_017
- win_L3_018
- d_L4_002
- o_L4_001
- o_L4_002
- o_L4_003
- o_L-1_a1
- o_L-1_a2
- o_L0_a1
- o_L0_a2
- o_L1_a1
- o_L1_a2
- o_L2_a1
- o_L2_a2
- o_L3_a1
- o_L3_a2
- o_L-1_m1
- o_L-1_s1
- o_L-1_s2
- o_L-1_s3
- o_L-1_s4
- o_L-1_s5
- o_L-1_s6
- r_L-3_hava_bacasi
- r_L-3_hava_bacasi_2
- r_L-3_depo
- r_L-2_oda
- r_L-2_su_deposu
- r_L-2_wc
- r_L-2_merdiven
- r_L-2_oda_2
- r_L-2_hava_bacasi
- r_L-1_merdiven
- r_L-1_merdiven_2
- r_L0_cocuk_odasi
- r_L0_mutfak
- r_L0_cocuk_odasi_2
- r_L0_mutfak_2
- r_L0_depo
- r_L0_antre
- r_L0_banyo
- r_L0_merdiven
- r_L0_merdiven_2
- r_L1_cocuk_odasi
- r_L1_mutfak
- r_L1_cocuk_odasi_2
- r_L1_mutfak_2
- r_L1_depo
- r_L1_antre
- r_L1_banyo
- r_L1_oda
- r_L1_oda_2
- r_L2_cocuk_odasi
- r_L2_mutfak
- r_L2_cocuk_odasi_2
- r_L2_mutfak_2
- r_L2_depo
- r_L2_antre
- r_L2_banyo
- r_L2_merdiven
- r_L2_merdiven_2
- r_L3_mutfak_2
- r_L3_banyo
- r_L3_oda
- r_L3_merdiven
- r_L3_merdiven_2
- r_L4_oda
- r_L4_oda_2
- r_L4_banyo
- r_L4_oda_3
- r_L4_merdiven
- r_L4_merdiven_2
- r_L-1_merdiven_hall
- r_L3_oda_hall
- r_L4_oda_3_hall
- r_L0_a3
- r_L1_a3
- r_L2_a3
- r_L3_a1
- r_L-1_dukkan
- f_L-3_001
- f_L-3_002
- f_L-3_003
- f_L-3_004
- f_L-3_005
- f_L-3_006
- f_L-3_008
- f_L-3_009
- f_L-3_010
- f_L-3_011
- f_L-3_012
- f_L-3_013
- f_L-3_014
- f_L-3_015
- f_L-3_016
- f_L-3_018
- f_L-3_020
- f_L-3_022
- f_L-3_023
- f_L-3_024
- f_L-3_025
- f_L-3_026
- f_L-3_027
- f_L-3_028
- f_L-3_029
- f_L-3_030
- f_L-3_031
- f_L-2_001
- f_L-2_002
- f_L-2_003
- f_L-2_004
- f_L-2_005
- f_L-2_008
- f_L-2_010
- f_L-2_011
- f_L-2_012
- f_L-2_015
- f_L-2_017
- f_L-2_018
- f_L-2_019
- f_L-2_022
- f_L-2_024
- f_L-1_002
- f_L0_004
- f_L0_005
- f_L0_009
- f_L0_010
- f_L0_011
- f_L0_013
- f_L0_014
- f_L0_016
- f_L0_017
- f_L0_018
- f_L0_019
- f_L0_020
- f_L0_021
- f_L0_022
- f_L0_023
- f_L0_028
- f_L0_034
- f_L0_035
- f_L0_038
- f_L0_039
- f_L0_042
- f_L0_046
- f_L0_047
- f_L0_049
- f_L0_050
- f_L0_052
- f_L0_053
- f_L0_054
- f_L0_055
- f_L0_056
- f_L0_057
- f_L0_059
- f_L0_060
- f_L0_061
- f_L0_063
- f_L0_064
- f_L0_066
- f_L0_067
- f_L0_068
- f_L0_070
- f_L1_004
- f_L1_005
- f_L1_009
- f_L1_010
- f_L1_011
- f_L1_013
- f_L1_014
- f_L1_016
- f_L1_017
- f_L1_018
- f_L1_019
- f_L1_020
- f_L1_021
- f_L1_022
- f_L1_023
- f_L1_028
- f_L1_034
- f_L1_035
- f_L1_038
- f_L1_039
- f_L1_042
- f_L1_046
- f_L1_047
- f_L1_049
- f_L1_050
- f_L1_052
- f_L1_053
- f_L1_054
- f_L1_055
- f_L1_056
- f_L1_057
- f_L1_059
- f_L1_060
- f_L1_061
- f_L1_063
- f_L1_064
- f_L1_066
- f_L1_067
- f_L1_068
- f_L1_070
- f_L2_004
- f_L2_005
- f_L2_009
- f_L2_010
- f_L2_011
- f_L2_013
- f_L2_014
- f_L2_016
- f_L2_017
- f_L2_018
- f_L2_019
- f_L2_020
- f_L2_021
- f_L2_022
- f_L2_023
- f_L2_028
- f_L2_034
- f_L2_035
- f_L2_038
- f_L2_039
- f_L2_042
- f_L2_046
- f_L2_047
- f_L2_049
- f_L2_050
- f_L2_052
- f_L2_053
- f_L2_054
- f_L2_055
- f_L2_056
- f_L2_057
- f_L2_059
- f_L2_060
- f_L2_061
- f_L2_063
- f_L2_064
- f_L2_066
- f_L2_067
- f_L2_068
- f_L2_070
- f_L3_003
- f_L3_004
- f_L3_005
- f_L3_011
- f_L3_012
- f_L3_013
- f_L3_014
- f_L3_015
- f_L3_016
- f_L3_017
- f_L3_018
- f_L3_023
- f_L3_027
- f_L3_028
- f_L3_029
- f_L3_030
- f_L3_032
- f_L3_033
- f_L3_034
- f_L3_039
- f_L3_040
- f_L3_041
- f_L3_043
- f_L3_044
- f_L3_045
- f_L3_048
- f_L3_049
- f_L3_051
- f_L3_052
- f_L3_053
- f_L3_054
- f_L3_056
- f_L3_058
- f_L3_059
- f_L3_061
- f_L3_062
- f_L3_063
- f_L3_064
- f_L4_008
- f_L4_010
- f_L4_011
- f_L4_012
- f_L4_013
- f_L4_014
- f_L4_017
- f_L4_018
- f_L4_021
- f_L4_022
- f_L4_023
- f_L4_024
- f_L4_025
- f_L4_026
- f_L4_027
- f_L4_028
- f_L4_029
- f_L4_030
- f_L4_031
- f_L4_034

Unverified pieces in view:

- ext_1: o_L-1_s2, o_L-1_s3, o_L-1_s4, o_L-1_s5, o_L0_a1, o_L1_a1, o_L2_a1, o_L3_a1, o_L4_002, win_L0_009, win_L0_010, win_L0_011, win_L0_013, win_L1_009, win_L1_010, win_L1_013, win_L2_009, win_L2_010, win_L2_011, win_L2_013, win_L3_012, win_L3_013, win_L3_014, win_L3_016
- ext_2: o_L-1_a1, o_L-1_a2, o_L-1_s1, o_L-1_s2, o_L-1_s3, o_L-1_s4, o_L-1_s5, o_L-1_s6, o_L4_002, win_L0_009, win_L0_010, win_L0_011, win_L0_014, win_L1_009, win_L1_010, win_L1_011, win_L1_014, win_L2_009, win_L2_010, win_L2_011, win_L2_014, win_L3_012, win_L3_013, win_L3_014, win_L3_017
- ext_3: o_L-1_a1, o_L-1_a2, o_L-1_m1, o_L0_001, o_L1_001, o_L2_001, o_L3_001, win_L0_012, win_L0_015, win_L1_012, win_L1_015, win_L2_012, win_L2_015, win_L3_015, win_L3_018
- ext_4: o_L-1_m1, o_L0_001, o_L0_003, o_L0_a1, o_L0_a2, o_L1_001, o_L1_003, o_L1_a1, o_L1_a2, o_L2_001, o_L2_003, o_L2_a1, o_L2_a2, o_L3_001, o_L3_003, o_L3_a1, o_L3_a2, win_L0_012, win_L1_012, win_L2_012, win_L3_015
- ext_5: o_L0_003, o_L0_a1, o_L0_a2, o_L1_003, o_L1_a1, o_L1_a2, o_L2_003, o_L2_a1, o_L2_a2, o_L3_003, o_L3_a1, o_L3_a2
- ext_6: o_L-1_a1, o_L-1_a2, o_L-1_s1, o_L-1_s6, win_L0_014, win_L0_015, win_L1_014, win_L1_015, win_L2_014, win_L2_015, win_L3_018
- ext_7: o_L0_003, o_L0_a1, o_L1_003, o_L1_a1, o_L2_003, o_L2_a1, o_L3_003, o_L3_a1, win_L0_013, win_L1_013
- ext_8: o_L-1_s1, o_L-1_s2, o_L-1_s3, o_L-1_s4, o_L-1_s5, o_L4_002, win_L0_009, win_L0_010, win_L0_011, win_L1_010, win_L1_011, win_L2_010, win_L2_011, win_L3_012, win_L3_013, win_L3_014
- ext_9: o_L-1_m1, o_L0_001, o_L0_a2, o_L1_001, o_L1_a2, o_L2_001, o_L2_a2, o_L3_001, o_L3_a2, win_L0_012, win_L1_012, win_L2_012, win_L3_015

Drawn pieces left for review (untyped, not built; docs/milestone12.md §4.1):

| id | kind | room | reason | crop |
|---|---|---|---|---|
| o_L0_001 | lift_shaft_gap | r_L0_hidrolik_asansor_4_kisiliktir | the opening o_L0_001 (1.80 m) in the wall of lift shaft r_L0_hidrolik_asansor_4_kisiliktir opens onto nothing read (the outside): a lift never opens to the outside; kept, the shaft or the opening is misread | - |
| o_L1_001 | lift_shaft_gap | r_L1_hidrolik_asansor_4_kisiliktir | the opening o_L1_001 (1.80 m) in the wall of lift shaft r_L1_hidrolik_asansor_4_kisiliktir opens onto nothing read (the outside): a lift never opens to the outside; kept, the shaft or the opening is misread | - |
| o_L2_001 | lift_shaft_gap | r_L2_hidrolik_asansor_4_kisiliktir | the opening o_L2_001 (1.80 m) in the wall of lift shaft r_L2_hidrolik_asansor_4_kisiliktir opens onto nothing read (the outside): a lift never opens to the outside; kept, the shaft or the opening is misread | - |
| f_L-3_001 | untyped_piece | r_L-3_otopark | drawn piece 12.57 x 8.67 m in r_L-3_otopark has no type; re-read part of an untyped cluster (cluster larger than 4.5 m): not built | - |
| f_L-3_002 | untyped_piece | r_L-3_otopark | drawn piece 11.54 x 8.64 m in r_L-3_otopark has no type; cluster larger than 4.5 m on a side: a group of drawn pieces, not built: not built | - |
| f_L-3_003 | untyped_piece | r_L-3_asansor_boslugu | drawn piece 1.54 x 1.54 m in r_L-3_asansor_boslugu has no type; fits no size-table type: not built | - |
| f_L-3_009 | untyped_piece | r_L-3_otopark | drawn piece 0.77 x 0.46 m in r_L-3_otopark has no type (AI passes: floor_lamp, not_furniture): not built | recognition/crops/sym_L-3_008_ctx.png |
| f_L-3_010 | untyped_piece | r_L-3_otopark | drawn piece 0.77 x 0.46 m in r_L-3_otopark has no type (AI passes: floor_lamp, not_furniture): not built | recognition/crops/sym_L-3_009_ctx.png |
| f_L-3_011 | untyped_piece | r_L-3_otopark | drawn piece 0.77 x 0.46 m in r_L-3_otopark has no type (AI passes: floor_lamp, not_furniture): not built | recognition/crops/sym_L-3_010_ctx.png |
| f_L-3_012 | untyped_piece | r_L-3_otopark | drawn piece 0.77 x 0.46 m in r_L-3_otopark has no type (AI passes: floor_lamp, not_furniture): not built | recognition/crops/sym_L-3_011_ctx.png |
| f_L-3_016 | untyped_piece | r_L-3_otopark | drawn piece 0.66 x 0.36 m in r_L-3_otopark has no type (AI passes: console_table, unknown): not built | recognition/crops/sym_L-3_015_ctx.png |
| f_L-3_018 | untyped_piece | r_L-3_hava_bacasi_2 | drawn piece 2.84 x 0.44 m in r_L-3_hava_bacasi_2 has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L-3_x016d3d2e was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L-3_x016d3d2e_ctx.png |
| f_L-3_020 | untyped_piece | r_L-3_hava_bacasi | drawn piece 2.84 x 0.44 m in r_L-3_hava_bacasi has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L-3_x799c5488 was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L-3_x799c5488_ctx.png |
| f_L-3_022 | untyped_piece | r_L-3_depo | drawn piece 1.84 x 0.44 m in r_L-3_depo has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L-3_xed7d7fd6 was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L-3_xed7d7fd6_ctx.png |
| f_L-3_023 | untyped_piece | r_L-3_otopark | drawn piece 0.66 x 0.36 m in r_L-3_otopark has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L-3_xb030ec45 was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L-3_xb030ec45_ctx.png |
| f_L-3_024 | untyped_piece | r_L-3_otopark | drawn piece 0.66 x 0.36 m in r_L-3_otopark has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L-3_x0f25be92 was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L-3_x0f25be92_ctx.png |
| f_L-3_025 | untyped_piece | r_L-3_otopark | drawn piece 0.66 x 0.36 m in r_L-3_otopark has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L-3_xb7c22988 was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L-3_xb7c22988_ctx.png |
| f_L-2_001 | untyped_piece | r_L-2_depo | drawn piece 17.04 x 8.64 m in r_L-2_depo has no type; cluster larger than 4.5 m on a side: a group of drawn pieces, not built: not built | - |
| f_L-2_002 | untyped_piece | r_L-2_oda | drawn piece 8.61 x 1.40 m in r_L-2_oda has no type; cluster larger than 4.5 m on a side: a group of drawn pieces, not built: not built | - |
| f_L-2_003 | untyped_piece | r_L-2_asansor_boslugu | drawn piece 1.54 x 1.54 m in r_L-2_asansor_boslugu has no type; fits no size-table type: not built | - |
| f_L-2_004 | untyped_piece | r_L-2_oda | drawn piece 3.67 x 3.00 m in r_L-2_oda has no type; re-read part of an untyped cluster (fits no size-table type): not built | - |
| f_L-2_010 | untyped_piece | r_L-2_su_deposu | drawn piece 1.19 x 1.14 m in r_L-2_su_deposu has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L-2_003_ctx.png |
| f_L-2_011 | untyped_piece | - | drawn piece 0.33 x 0.62 m in no room has no type (AI passes: toilet, wall_cabinet): not built | recognition/crops/sym_L-2_004_ctx.png |
| f_L-2_015 | untyped_piece | r_L-2_asansor_makina_hidrolik | drawn piece 1.54 x 1.14 m in r_L-2_asansor_makina_hidrolik has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L-2_008_ctx.png |
| f_L-2_018 | untyped_piece | r_L-2_depo | drawn piece 0.66 x 0.36 m in r_L-2_depo has no type (AI passes: tall_cabinet, unknown): not built | recognition/crops/sym_L-2_012_ctx.png |
| f_L-2_022 | untyped_piece | r_L-2_depo | drawn piece 0.66 x 0.36 m in r_L-2_depo has no type; re-read part of an untyped cluster (AI candidate still unknown after its answers): not built; its question sym_L-2_x4425e2d8 was not among the first reading's questions (withdrawn there, or new in this reading) and is untyped now: the run's late recognition pass asks it | recognition/crops/sym_L-2_x4425e2d8_ctx.png |
| f_L0_010 | untyped_piece | r_L0_hidrolik_asansor_4_kisiliktir | drawn piece 1.50 x 1.29 m in r_L0_hidrolik_asansor_4_kisiliktir has no type (AI passes: table_dining, unknown): not built | recognition/crops/sym_L0_003_ctx.png |
| f_L0_016 | untyped_piece | r_L0_hidrolik_asansor_4_kisiliktir | drawn piece 1.50 x 0.19 m in r_L0_hidrolik_asansor_4_kisiliktir has no type (AI passes: not_furniture, shoe_cabinet): not built | recognition/crops/sym_L0_009_ctx.png |
| f_L0_039 | untyped_piece | r_L0_antre | drawn piece 1.30 x 0.60 m in r_L0_antre has no type (AI passes: desk, table_coffee): not built | recognition/crops/sym_L0_032_ctx.png |
| f_L0_055 | untyped_piece | r_L0_depo | drawn piece 0.65 x 0.65 m in r_L0_depo has no type (AI passes: shower, table_coffee): not built | recognition/crops/sym_L0_048_ctx.png |
| f_L0_060 | untyped_piece | - | drawn piece 0.66 x 0.40 m in no room has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L0_053_ctx.png |
| f_L0_063 | untyped_piece | r_L0_mutfak | drawn piece 0.52 x 0.46 m in r_L0_mutfak has no type (AI passes: stove, unknown): not built | recognition/crops/sym_L0_056_ctx.png |
| f_L0_070 | untyped_piece | r_L0_banyo_2 | drawn piece 3.26 x 1.35 m in r_L0_banyo_2 has no type (AI passes: not_furniture, unknown); re-read part of an untyped cluster (fits no size-table type): not built | recognition/crops/sym_L0_x5f48e872_ctx.png |
| f_L1_010 | untyped_piece | r_L1_hidrolik_asansor_4_kisiliktir | drawn piece 1.50 x 1.29 m in r_L1_hidrolik_asansor_4_kisiliktir has no type (AI passes: table_dining, unknown): not built | recognition/crops/sym_L1_003_ctx.png |
| f_L1_016 | untyped_piece | r_L1_hidrolik_asansor_4_kisiliktir | drawn piece 1.50 x 0.19 m in r_L1_hidrolik_asansor_4_kisiliktir has no type (AI passes: not_furniture, shoe_cabinet): not built | recognition/crops/sym_L1_009_ctx.png |
| f_L1_039 | untyped_piece | r_L1_antre | drawn piece 1.30 x 0.60 m in r_L1_antre has no type (AI passes: desk, unknown): not built | recognition/crops/sym_L1_032_ctx.png |
| f_L1_055 | untyped_piece | r_L1_depo | drawn piece 0.65 x 0.65 m in r_L1_depo has no type (AI passes: shower, table_coffee): not built | recognition/crops/sym_L1_048_ctx.png |
| f_L1_060 | untyped_piece | - | drawn piece 0.66 x 0.40 m in no room has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L1_053_ctx.png |
| f_L1_063 | untyped_piece | r_L1_mutfak | drawn piece 0.52 x 0.46 m in r_L1_mutfak has no type (AI passes: stove, unknown): not built | recognition/crops/sym_L1_056_ctx.png |
| f_L1_070 | untyped_piece | r_L1_banyo_2 | drawn piece 3.26 x 1.35 m in r_L1_banyo_2 has no type (AI passes: not_furniture, unknown); re-read part of an untyped cluster (fits no size-table type): not built | recognition/crops/sym_L1_xed89a8b5_ctx.png |
| f_L2_010 | untyped_piece | r_L2_hidrolik_asansor_4_kisiliktir | drawn piece 1.50 x 1.29 m in r_L2_hidrolik_asansor_4_kisiliktir has no type (AI passes: table_dining, unknown): not built | recognition/crops/sym_L2_003_ctx.png |
| f_L2_016 | untyped_piece | r_L2_hidrolik_asansor_4_kisiliktir | drawn piece 1.50 x 0.19 m in r_L2_hidrolik_asansor_4_kisiliktir has no type (AI passes: not_furniture, shoe_cabinet): not built | recognition/crops/sym_L2_009_ctx.png |
| f_L2_039 | untyped_piece | r_L2_antre | drawn piece 1.30 x 0.60 m in r_L2_antre has no type (AI passes: desk, unknown): not built | recognition/crops/sym_L2_032_ctx.png |
| f_L2_055 | untyped_piece | r_L2_depo | drawn piece 0.65 x 0.65 m in r_L2_depo has no type (AI passes: shower, table_coffee): not built | recognition/crops/sym_L2_048_ctx.png |
| f_L2_060 | untyped_piece | - | drawn piece 0.66 x 0.40 m in no room has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L2_053_ctx.png |
| f_L2_063 | untyped_piece | r_L2_mutfak | drawn piece 0.52 x 0.46 m in r_L2_mutfak has no type (AI passes: stove, unknown): not built | recognition/crops/sym_L2_056_ctx.png |
| f_L2_070 | untyped_piece | r_L2_banyo_2 | drawn piece 3.26 x 1.35 m in r_L2_banyo_2 has no type (AI passes: not_furniture, unknown); re-read part of an untyped cluster (fits no size-table type): not built | recognition/crops/sym_L2_x72cb5975_ctx.png |
| f_L3_003 | untyped_piece | r_L3_hol_2 | drawn piece 3.37 x 2.91 m in r_L3_hol_2 has no type; re-read part of an untyped cluster (fits no size-table type): not built | - |
| f_L3_004 | untyped_piece | r_L3_mutfak | drawn piece 3.38 x 2.15 m in r_L3_mutfak has no type; re-read part of an untyped cluster (fits no size-table type): not built | - |
| f_L3_034 | untyped_piece | r_L3_oda | drawn piece 1.30 x 0.60 m in r_L3_oda has no type (AI passes: desk, table_coffee): not built | recognition/crops/sym_L3_025_ctx.png |
| f_L3_052 | untyped_piece | r_L3_banyo_2 | drawn piece 0.42 x 0.29 m in r_L3_banyo_2 has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L3_043_ctx.png |
| f_L3_053 | untyped_piece | - | drawn piece 0.66 x 0.40 m in no room has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L3_044_ctx.png |
| f_L3_058 | untyped_piece | r_L3_mutfak | drawn piece 0.39 x 0.30 m in r_L3_mutfak has no type (AI passes: bar_stool, wall_cabinet): not built | recognition/crops/sym_L3_049_ctx.png |
| f_L3_062 | untyped_piece | - | drawn piece 1.90 x 0.43 m in no room has no type (AI passes: console_table, not_furniture); possible group of 2 pieces: not built | recognition/crops/sym_L3_xd4203bf3_ctx.png |
| f_L4_008 | untyped_piece | r_L4_yatak_odasi | drawn piece 1.00 x 0.25 m in r_L4_yatak_odasi has no type (AI passes: console_table, unknown): not built | recognition/crops/sym_L4_001_ctx.png |
| f_L4_014 | untyped_piece | r_L4_oda_3 | drawn piece 1.30 x 0.60 m in r_L4_oda_3 has no type (AI passes: desk, table_coffee): not built | recognition/crops/sym_L4_008_ctx.png |
| f_L4_025 | untyped_piece | r_L4_yatak_odasi_2 | drawn piece 0.74 x 0.46 m in r_L4_yatak_odasi_2 has no type (AI passes: chair, nightstand): not built | recognition/crops/sym_L4_019_ctx.png |
| f_L4_027 | untyped_piece | r_L4_oda | drawn piece 0.31 x 1.02 m in r_L4_oda has no type (AI passes: bookshelf, console_table): not built | recognition/crops/sym_L4_021_ctx.png |
| f_L4_030 | untyped_piece | r_L4_banyo_2 | drawn piece 0.42 x 0.29 m in r_L4_banyo_2 has no type (AI passes: unknown, wall_cabinet): not built | recognition/crops/sym_L4_024_ctx.png |
| f_L4_031 | untyped_piece | r_L4_banyo | drawn piece 0.42 x 0.29 m in r_L4_banyo has no type (AI passes: not_furniture, unknown): not built | recognition/crops/sym_L4_025_ctx.png |

Drawn symbols read as not furniture (never built): door_arc 42, level_mark 17, other 18, text_frame 3.

Library models kept with a vision doubt (user decision 1a; the room critic and the final check look at them):

None.

Conflicts:

| id | kind | elements | description | resolution |
|---|---|---|---|---|
| c_001 | area_label_vs_computed | r_L-3_otopark | Label says 177,00 m², polygon gives 176,38 m² (0.3%) | within tolerance (8%), kept polygon from real13.dwg |
| c_002 | area_label_vs_computed | r_L-2_depo | Label says 116,00 m², polygon gives 112,58 m² (3.0%) | within tolerance (8%), kept polygon from real13.dwg |
| c_003 | area_label_vs_computed | r_L-2_hidrafor | Label says 1,80 m², polygon gives 1,72 m² (4.7%) | within tolerance (8%), kept polygon from real13.dwg |
| c_004 | area_label_vs_computed | r_L-2_su_deposu | Label says 3,80 m², polygon gives 4,57 m² (20.4%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_005 | area_label_vs_computed | r_L-2_wc | Label says 2,20 m², polygon gives 1,83 m² (17.0%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_006 | area_label_vs_computed | r_L0_cocuk_odasi | Label says 9,00 m², polygon gives 8,16 m² (9.4%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_007 | area_label_vs_computed | r_L0_mutfak | Label says 9,35 m², polygon gives 8,41 m² (10.1%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_008 | area_label_vs_computed | r_L0_cocuk_odasi_2 | Label says 10,40 m², polygon gives 9,47 m² (9.0%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_009 | area_label_vs_computed | r_L0_mutfak_2 | Label says 9,35 m², polygon gives 8,46 m² (9.5%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_010 | area_label_vs_computed | r_L0_salon | Label says 18,00 m², polygon gives 16,67 m² (7.4%) | within tolerance (8%), kept polygon from real13.dwg |
| c_011 | area_label_vs_computed | r_L0_antre | Label says 5,60 m², polygon gives 17,63 m² minus the stair 5,98 m² = 11,66 m² (108.1%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_012 | area_label_vs_computed | r_L0_banyo | Label says 2,80 m², polygon gives 1,66 m² (40.6%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_013 | area_label_vs_computed | r_L0_antre_2 | Label says 5,00 m², polygon gives 4,79 m² (4.1%) | within tolerance (8%), kept polygon from real13.dwg |
| c_014 | area_label_vs_computed | r_L0_eb_yatak_odasi | Label says 10,73 m², polygon gives 10,92 m² (1.8%) | within tolerance (8%), kept polygon from real13.dwg |
| c_015 | area_label_vs_computed | r_L0_banyo_2 | Label says 4,00 m², polygon gives 3,81 m² (4.8%) | within tolerance (8%), kept polygon from real13.dwg |
| c_016 | area_label_vs_computed | r_L0_eb_yatak_odasi_2 | Label says 12,43 m², polygon gives 12,61 m² (1.4%) | within tolerance (8%), kept polygon from real13.dwg |
| c_017 | area_label_vs_computed | r_L1_cocuk_odasi | Label says 9,00 m², polygon gives 8,16 m² (9.4%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_018 | area_label_vs_computed | r_L1_mutfak | Label says 9,35 m², polygon gives 8,41 m² (10.1%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_019 | area_label_vs_computed | r_L1_cocuk_odasi_2 | Label says 10,40 m², polygon gives 9,47 m² (9.0%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_020 | area_label_vs_computed | r_L1_mutfak_2 | Label says 9,35 m², polygon gives 8,46 m² (9.5%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_021 | area_label_vs_computed | r_L1_salon | Label says 18,00 m², polygon gives 16,67 m² (7.4%) | within tolerance (8%), kept polygon from real13.dwg |
| c_022 | area_label_vs_computed | r_L1_antre | Label says 5,60 m², polygon gives 17,63 m² minus the stair 5,15 m² = 12,48 m² (122.9%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_023 | area_label_vs_computed | r_L1_banyo | Label says 2,80 m², polygon gives 1,66 m² (40.6%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_024 | area_label_vs_computed | r_L1_antre_2 | Label says 5,00 m², polygon gives 4,79 m² (4.1%) | within tolerance (8%), kept polygon from real13.dwg |
| c_025 | area_label_vs_computed | r_L1_eb_yatak_odasi | Label says 10,73 m², polygon gives 10,92 m² (1.8%) | within tolerance (8%), kept polygon from real13.dwg |
| c_026 | area_label_vs_computed | r_L1_banyo_2 | Label says 4,00 m², polygon gives 3,81 m² (4.8%) | within tolerance (8%), kept polygon from real13.dwg |
| c_027 | area_label_vs_computed | r_L1_eb_yatak_odasi_2 | Label says 12,43 m², polygon gives 12,61 m² (1.4%) | within tolerance (8%), kept polygon from real13.dwg |
| c_028 | area_label_vs_computed | r_L2_cocuk_odasi | Label says 9,00 m², polygon gives 8,16 m² (9.4%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_029 | area_label_vs_computed | r_L2_mutfak | Label says 9,35 m², polygon gives 8,41 m² (10.1%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_030 | area_label_vs_computed | r_L2_cocuk_odasi_2 | Label says 10,40 m², polygon gives 9,47 m² (9.0%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_031 | area_label_vs_computed | r_L2_mutfak_2 | Label says 9,35 m², polygon gives 8,46 m² (9.5%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_032 | area_label_vs_computed | r_L2_salon | Label says 18,00 m², polygon gives 16,67 m² (7.4%) | within tolerance (8%), kept polygon from real13.dwg |
| c_033 | area_label_vs_computed | r_L2_antre | Label says 5,60 m², polygon gives 17,63 m² minus the stair 5,98 m² = 11,66 m² (108.1%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_034 | area_label_vs_computed | r_L2_banyo | Label says 2,80 m², polygon gives 1,66 m² (40.6%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_035 | area_label_vs_computed | r_L2_antre_2 | Label says 5,00 m², polygon gives 4,79 m² (4.1%) | within tolerance (8%), kept polygon from real13.dwg |
| c_036 | area_label_vs_computed | r_L2_eb_yatak_odasi | Label says 10,73 m², polygon gives 10,92 m² (1.8%) | within tolerance (8%), kept polygon from real13.dwg |
| c_037 | area_label_vs_computed | r_L2_banyo_2 | Label says 4,00 m², polygon gives 3,81 m² (4.8%) | within tolerance (8%), kept polygon from real13.dwg |
| c_038 | area_label_vs_computed | r_L2_eb_yatak_odasi_2 | Label says 12,43 m², polygon gives 12,61 m² (1.4%) | within tolerance (8%), kept polygon from real13.dwg |
| c_039 | area_label_vs_computed | r_L3_cocuk_odasi | Label says 7,80 m², polygon gives 7,46 m² (4.4%) | within tolerance (8%), kept polygon from real13.dwg |
| c_040 | area_label_vs_computed | r_L3_mutfak | Label says 7,18 m², polygon gives 6,83 m² (4.9%) | within tolerance (8%), kept polygon from real13.dwg |
| c_041 | area_label_vs_computed | r_L3_cocuk_odasi_2 | Label says 9,90 m², polygon gives 9,47 m² (4.4%) | within tolerance (8%), kept polygon from real13.dwg |
| c_042 | area_label_vs_computed | r_L3_mutfak_2 | Label says 9,35 m², polygon gives 8,46 m² (9.5%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_043 | area_label_vs_computed | r_L3_salon | Label says 16,00 m², polygon gives 15,34 m² (4.1%) | within tolerance (8%), kept polygon from real13.dwg |
| c_044 | area_label_vs_computed | r_L3_banyo | Label says 2,80 m², polygon gives 2,56 m² (8.5%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_045 | area_label_vs_computed | r_L3_hol_2 | Label says 5,60 m², polygon gives 7,29 m² minus the stair 1,84 m² = 5,46 m² (2.6%) | within tolerance (8%), kept polygon from real13.dwg |
| c_046 | area_label_vs_computed | r_L3_eb_yatak_odasi | Label says 10,73 m², polygon gives 10,30 m² (4.0%) | within tolerance (8%), kept polygon from real13.dwg |
| c_047 | area_label_vs_computed | r_L3_eb_yatak_odasi_2 | Label says 12,43 m², polygon gives 12,70 m² (2.2%) | within tolerance (8%), kept polygon from real13.dwg |
| c_048 | area_label_vs_computed | r_L3_banyo_2 | Label says 2,55 m², polygon gives 2,43 m² (4.6%) | within tolerance (8%), kept polygon from real13.dwg |
| c_049 | area_label_vs_computed | r_L4_yatak_odasi | Label says 9,35 m², polygon gives 9,02 m² (3.5%) | within tolerance (8%), kept polygon from real13.dwg |
| c_050 | area_label_vs_computed | r_L4_yatak_odasi_2 | Label says 13,00 m², polygon gives 12,43 m² (4.4%) | within tolerance (8%), kept polygon from real13.dwg |
| c_051 | area_label_vs_computed | r_L4_banyo | Label says 2,80 m², polygon gives 2,30 m² (17.9%) | over 8%: room marked unverified, polygon from real13.dwg kept |
| c_052 | area_label_vs_computed | r_L4_banyo_2 | Label says 4,00 m², polygon gives 3,77 m² (5.8%) | within tolerance (8%), kept polygon from real13.dwg |
| c_053 | area_label_vs_computed | r_L4_asansor_mak_dair | Label says 4,80 m², polygon gives 4,52 m² (5.8%) | within tolerance (8%), kept polygon from real13.dwg |
| c_054 | dimension_vs_measured | w_L-3_008 | real13.dwg: dimension text 3 vs measured 1.00 m (200.0%) | kept measured geometry (DWG) |
| c_055 | dimension_vs_measured | w_L-3_008 | real13.dwg: dimension text 4 vs measured 1.00 m (300.0%) | kept measured geometry (DWG) |
| c_056 | dimension_vs_measured | w_L-3_008 | real13.dwg: dimension text 5 vs measured 1.00 m (400.0%) | kept measured geometry (DWG) |
| c_057 | dimension_vs_measured | w_L-3_008 | real13.dwg: dimension text 6 vs measured 1.00 m (500.0%) | kept measured geometry (DWG) |
| c_058 | dimension_vs_measured | w_L-3_008 | real13.dwg: dimension text 8 vs measured 2.85 m (180.7%) | kept measured geometry (DWG) |
| c_059 | dimension_vs_measured | w_L-3_008 | real13.dwg: dimension text 10 vs measured 1.00 m (900.0%) | kept measured geometry (DWG) |
| c_060 | dimension_vs_measured | w_L-3_008 | real13.dwg: dimension text 12 vs measured 1.00 m (1100.0%) | kept measured geometry (DWG) |
| c_061 | dimension_vs_measured | w_L-3_008 | real13.dwg: dimension text 13 vs measured 1.00 m (1200.0%) | kept measured geometry (DWG) |
| c_062 | dimension_vs_measured | w_L-3_008 | real13.dwg: dimension text 14 vs measured 1.00 m (1300.0%) | kept measured geometry (DWG) |
| c_063 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 8 vs measured 1.15 m (595.7%) | kept measured geometry (DWG) |
| c_064 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 1 vs measured 0.95 m (5.3%) | kept measured geometry (DWG) |
| c_065 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 2 vs measured 1.00 m (100.0%) | kept measured geometry (DWG) |
| c_066 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 3 vs measured 1.00 m (200.0%) | kept measured geometry (DWG) |
| c_067 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 4 vs measured 1.00 m (300.0%) | kept measured geometry (DWG) |
| c_068 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 5 vs measured 1.00 m (400.0%) | kept measured geometry (DWG) |
| c_069 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 6 vs measured 1.00 m (500.0%) | kept measured geometry (DWG) |
| c_070 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 8 vs measured 4.99 m (60.3%) | kept measured geometry (DWG) |
| c_071 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 10 vs measured 1.00 m (900.0%) | kept measured geometry (DWG) |
| c_072 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 12 vs measured 0.95 m (1163.2%) | kept measured geometry (DWG) |
| c_073 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 13 vs measured 0.95 m (1268.4%) | kept measured geometry (DWG) |
| c_074 | dimension_vs_measured | w_L-2_016 | real13.dwg: dimension text 14 vs measured 0.95 m (1373.7%) | kept measured geometry (DWG) |
| c_075 | dimension_vs_measured | w_L-2_009 | real13.dwg: dimension text 7 vs measured 1.15 m (508.7%) | kept measured geometry (DWG) |
| c_076 | dimension_vs_measured | w_L-2_009 | real13.dwg: dimension text 6 vs measured 1.15 m (421.7%) | kept measured geometry (DWG) |
| c_077 | dimension_vs_measured | w_L-2_009 | real13.dwg: dimension text 1 vs measured 2.84 m (64.8%) | kept measured geometry (DWG) |
| c_078 | dimension_vs_measured | w_L-2_009 | real13.dwg: dimension text 2 vs measured 2.90 m (31.0%) | kept measured geometry (DWG) |
| c_079 | dimension_vs_measured | w_L-1_002 | real13.dwg: dimension text 2 vs measured 0.40 m (406.3%) | kept measured geometry (DWG) |
| c_080 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 14 vs measured 0.46 m (2936.9%) | kept measured geometry (DWG) |
| c_081 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 15 vs measured 0.46 m (3153.8%) | kept measured geometry (DWG) |
| c_082 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 6 vs measured 1.15 m (421.7%) | kept measured geometry (DWG) |
| c_083 | dimension_vs_measured | w_L-1_002 | real13.dwg: dimension text 5 vs measured 1.15 m (334.8%) | kept measured geometry (DWG) |
| c_084 | dimension_vs_measured | w_L-1_002 | real13.dwg: dimension text 4 vs measured 1.15 m (247.8%) | kept measured geometry (DWG) |
| c_085 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 2 vs measured 1.00 m (100.0%) | kept measured geometry (DWG) |
| c_086 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 3 vs measured 1.00 m (200.0%) | kept measured geometry (DWG) |
| c_087 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 4 vs measured 1.00 m (300.0%) | kept measured geometry (DWG) |
| c_088 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 5 vs measured 1.00 m (400.0%) | kept measured geometry (DWG) |
| c_089 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 6 vs measured 1.00 m (500.0%) | kept measured geometry (DWG) |
| c_090 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 8 vs measured 5.05 m (58.4%) | kept measured geometry (DWG) |
| c_091 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 9 vs measured 1.00 m (800.0%) | kept measured geometry (DWG) |
| c_092 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 10 vs measured 1.00 m (900.0%) | kept measured geometry (DWG) |
| c_093 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 12 vs measured 1.00 m (1100.0%) | kept measured geometry (DWG) |
| c_094 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 13 vs measured 1.00 m (1200.0%) | kept measured geometry (DWG) |
| c_095 | dimension_vs_measured | w_L-1_004 | real13.dwg: dimension text 14 vs measured 2.20 m (536.4%) | kept measured geometry (DWG) |
| c_096 | dimension_vs_measured | L-1 | real13.dwg: dimension text 2 vs measured 0.40 m (406.2%) | kept measured geometry (DWG) |
| c_097 | dimension_vs_measured | L0 | real13.dwg: dimension text 120 vs measured 0.51 m (23424.8%) | kept measured geometry (DWG) |
| c_098 | dimension_vs_measured | w_L0_024 | real13.dwg: dimension text 1 vs measured 1.15 m (13.0%) | kept measured geometry (DWG) |
| c_099 | dimension_vs_measured | w_L0_024 | real13.dwg: dimension text 2 vs measured 1.15 m (73.9%) | kept measured geometry (DWG) |
| c_100 | dimension_vs_measured | w_L0_035, w_L0_033 | real13.dwg: dimension text 3 vs measured 1.15 m (160.9%) | kept measured geometry (DWG) |
| c_101 | dimension_vs_measured | w_L0_035, w_L0_033 | real13.dwg: dimension text 6 vs measured 1.20 m (402.1%) | kept measured geometry (DWG) |
| c_102 | dimension_vs_measured | w_L0_035, w_L0_033 | real13.dwg: dimension text 15 vs measured 1.15 m (1204.3%) | kept measured geometry (DWG) |
| c_103 | dimension_vs_measured | w_L0_035, w_L0_033 | real13.dwg: dimension text 14 vs measured 1.15 m (1117.4%) | kept measured geometry (DWG) |
| c_104 | dimension_vs_measured | w_L0_035, w_L0_033 | real13.dwg: dimension text 55 vs measured 0.56 m (9774.3%) | kept measured geometry (DWG) |
| c_105 | dimension_vs_measured | w_L0_035, w_L0_033 | real13.dwg: dimension text 55 vs measured 0.55 m (9953.0%) | kept measured geometry (DWG) |
| c_106 | dimension_vs_measured | L1 | real13.dwg: dimension text 120 vs measured 0.51 m (23424.8%) | kept measured geometry (DWG) |
| c_107 | dimension_vs_measured | w_L1_024 | real13.dwg: dimension text 1 vs measured 1.15 m (13.0%) | kept measured geometry (DWG) |
| c_108 | dimension_vs_measured | w_L1_024 | real13.dwg: dimension text 2 vs measured 1.15 m (73.9%) | kept measured geometry (DWG) |
| c_109 | dimension_vs_measured | w_L1_035, w_L1_033 | real13.dwg: dimension text 3 vs measured 1.15 m (160.9%) | kept measured geometry (DWG) |
| c_110 | dimension_vs_measured | w_L1_035, w_L1_033 | real13.dwg: dimension text 6 vs measured 1.20 m (402.1%) | kept measured geometry (DWG) |
| c_111 | dimension_vs_measured | w_L1_035, w_L1_033 | real13.dwg: dimension text 15 vs measured 1.15 m (1204.3%) | kept measured geometry (DWG) |
| c_112 | dimension_vs_measured | w_L1_035, w_L1_033 | real13.dwg: dimension text 14 vs measured 1.15 m (1117.4%) | kept measured geometry (DWG) |
| c_113 | dimension_vs_measured | w_L1_035, w_L1_033 | real13.dwg: dimension text 55 vs measured 0.56 m (9774.3%) | kept measured geometry (DWG) |
| c_114 | dimension_vs_measured | w_L1_035, w_L1_033 | real13.dwg: dimension text 55 vs measured 0.55 m (9953.0%) | kept measured geometry (DWG) |
| c_115 | dimension_vs_measured | L2 | real13.dwg: dimension text 120 vs measured 0.51 m (23424.8%) | kept measured geometry (DWG) |
| c_116 | dimension_vs_measured | w_L2_024 | real13.dwg: dimension text 1 vs measured 1.15 m (13.0%) | kept measured geometry (DWG) |
| c_117 | dimension_vs_measured | w_L2_024 | real13.dwg: dimension text 2 vs measured 1.15 m (73.9%) | kept measured geometry (DWG) |
| c_118 | dimension_vs_measured | w_L2_035, w_L2_033 | real13.dwg: dimension text 3 vs measured 1.15 m (160.9%) | kept measured geometry (DWG) |
| c_119 | dimension_vs_measured | w_L2_035, w_L2_033 | real13.dwg: dimension text 6 vs measured 1.20 m (402.1%) | kept measured geometry (DWG) |
| c_120 | dimension_vs_measured | w_L2_035, w_L2_033 | real13.dwg: dimension text 15 vs measured 1.15 m (1204.3%) | kept measured geometry (DWG) |
| c_121 | dimension_vs_measured | w_L2_035, w_L2_033 | real13.dwg: dimension text 14 vs measured 1.15 m (1117.4%) | kept measured geometry (DWG) |
| c_122 | dimension_vs_measured | w_L2_035, w_L2_033 | real13.dwg: dimension text 55 vs measured 0.56 m (9774.3%) | kept measured geometry (DWG) |
| c_123 | dimension_vs_measured | w_L2_035, w_L2_033 | real13.dwg: dimension text 55 vs measured 0.55 m (9953.0%) | kept measured geometry (DWG) |
| c_124 | dimension_vs_measured | L3 | real13.dwg: dimension text 120 vs measured 0.51 m (23424.8%) | kept measured geometry (DWG) |
| c_125 | dimension_vs_measured | w_L3_026 | real13.dwg: dimension text 1 vs measured 1.15 m (13.0%) | kept measured geometry (DWG) |
| c_126 | dimension_vs_measured | w_L3_026 | real13.dwg: dimension text 2 vs measured 1.15 m (73.9%) | kept measured geometry (DWG) |
| c_127 | dimension_vs_measured | w_L3_039, w_L3_037 | real13.dwg: dimension text 3 vs measured 1.15 m (160.9%) | kept measured geometry (DWG) |
| c_128 | dimension_vs_measured | w_L3_039, w_L3_037 | real13.dwg: dimension text 6 vs measured 1.20 m (402.1%) | kept measured geometry (DWG) |
| c_129 | dimension_vs_measured | w_L3_039, w_L3_037 | real13.dwg: dimension text 15 vs measured 1.15 m (1204.3%) | kept measured geometry (DWG) |
| c_130 | dimension_vs_measured | w_L3_039, w_L3_037 | real13.dwg: dimension text 14 vs measured 1.15 m (1117.4%) | kept measured geometry (DWG) |
| c_131 | dimension_vs_measured | w_L3_025 | real13.dwg: dimension text 1 vs measured 1.45 m (31.0%) | kept measured geometry (DWG) |
| c_132 | dimension_vs_measured | w_L3_019 | real13.dwg: dimension text 7 vs measured 0.90 m (677.8%) | kept measured geometry (DWG) |
| c_133 | dimension_vs_measured | w_L3_019 | real13.dwg: dimension text 8 vs measured 1.45 m (451.7%) | kept measured geometry (DWG) |
| c_134 | dimension_vs_measured | w_L3_019 | real13.dwg: dimension text 9 vs measured 1.45 m (520.7%) | kept measured geometry (DWG) |
| c_135 | dimension_vs_measured | w_L3_019 | real13.dwg: dimension text 14 vs measured 1.45 m (865.6%) | kept measured geometry (DWG) |
| c_136 | dimension_vs_measured | w_L3_023 | real13.dwg: dimension text 1 vs measured 0.40 m (150.0%) | kept measured geometry (DWG) |
| c_137 | dimension_vs_measured | w_L3_014 | real13.dwg: dimension text 3 vs measured 0.60 m (400.0%) | kept measured geometry (DWG) |
| c_138 | dimension_vs_measured | w_L3_026 | real13.dwg: dimension text 6 vs measured 1.10 m (445.5%) | kept measured geometry (DWG) |
| c_139 | dimension_vs_measured | w_L3_025 | real13.dwg: dimension text 11 vs measured 0.93 m (1082.8%) | kept measured geometry (DWG) |
| c_140 | dimension_vs_measured | w_L3_025 | real13.dwg: dimension text 12 vs measured 0.94 m (1176.6%) | kept measured geometry (DWG) |
| c_141 | dimension_vs_measured | w_L3_025 | real13.dwg: dimension text 15 vs measured 0.95 m (1478.9%) | kept measured geometry (DWG) |
| c_142 | dimension_vs_measured | w_L3_039, w_L3_037 | real13.dwg: dimension text 55 vs measured 0.56 m (9774.3%) | kept measured geometry (DWG) |
| c_143 | dimension_vs_measured | w_L3_039, w_L3_037 | real13.dwg: dimension text 55 vs measured 0.55 m (9953.0%) | kept measured geometry (DWG) |
| c_144 | dimension_vs_measured | w_L4_023 | real13.dwg: dimension text 1 vs measured 1.15 m (13.0%) | kept measured geometry (DWG) |
| c_145 | dimension_vs_measured | w_L4_023 | real13.dwg: dimension text 2 vs measured 1.15 m (73.9%) | kept measured geometry (DWG) |
| c_146 | dimension_vs_measured | w_L4_029 | real13.dwg: dimension text 3 vs measured 1.15 m (160.9%) | kept measured geometry (DWG) |
| c_147 | dimension_vs_measured | w_L4_029 | real13.dwg: dimension text 6 vs measured 1.20 m (402.1%) | kept measured geometry (DWG) |
| c_148 | dimension_vs_measured | L4 | real13.dwg: dimension text 15 vs measured 1.15 m (1204.3%) | kept measured geometry (DWG) |
| c_149 | dimension_vs_measured | L4 | real13.dwg: dimension text 14 vs measured 1.15 m (1117.4%) | kept measured geometry (DWG) |
| c_150 | dimension_vs_measured | w_L4_025 | real13.dwg: dimension text 1 vs measured 1.42 m (29.6%) | kept measured geometry (DWG) |
| c_151 | dimension_vs_measured | w_L4_025 | real13.dwg: dimension text 2 vs measured 1.45 m (37.9%) | kept measured geometry (DWG) |
| c_152 | dimension_vs_measured | w_L4_019 | real13.dwg: dimension text 8 vs measured 0.85 m (841.2%) | kept measured geometry (DWG) |
| c_153 | dimension_vs_measured | w_L4_019 | real13.dwg: dimension text 10 vs measured 1.60 m (525.0%) | kept measured geometry (DWG) |
| c_154 | dimension_vs_measured | w_L4_019 | real13.dwg: dimension text 11 vs measured 1.60 m (587.5%) | kept measured geometry (DWG) |
| c_155 | dimension_vs_measured | w_L4_019 | real13.dwg: dimension text 12 vs measured 1.60 m (650.0%) | kept measured geometry (DWG) |
| c_156 | dimension_vs_measured | w_L4_019 | real13.dwg: dimension text 13 vs measured 1.00 m (1200.0%) | kept measured geometry (DWG) |
| c_157 | dimension_vs_measured | w_L4_019 | real13.dwg: dimension text 14 vs measured 1.60 m (775.1%) | kept measured geometry (DWG) |
| c_158 | dimension_vs_measured | w_L4_019 | real13.dwg: dimension text 15 vs measured 1.60 m (837.6%) | kept measured geometry (DWG) |
| c_159 | dimension_vs_measured | L4 | real13.dwg: dimension text 4 vs measured 0.60 m (566.7%) | kept measured geometry (DWG) |
| c_160 | dimension_vs_measured | w_L4_023 | real13.dwg: dimension text 15 vs measured 0.95 m (1478.9%) | kept measured geometry (DWG) |
| c_161 | dimension_vs_measured | w_L4_029 | real13.dwg: dimension text 55 vs measured 0.56 m (9774.3%) | kept measured geometry (DWG) |
| c_162 | dimension_vs_measured | w_L4_029 | real13.dwg: dimension text 55 vs measured 0.55 m (9953.0%) | kept measured geometry (DWG) |
| c_163 | outline_mismatch | L0, L-3 | Outer wall outline of 3. Bodrum Kat differs from Zemin Kat by up to 5.732 m (areas 132.07 / 201.53 m²) | unresolved: each level kept as drawn |
| c_164 | outline_mismatch | L0, L-2 | Outer wall outline of 2. Bodrum Kat differs from Zemin Kat by up to 5.484 m (areas 132.07 / 157.28 m²) | unresolved: each level kept as drawn |
| c_165 | outline_mismatch | L0, L-1 | Outer wall outline of 1. Bodrum Kat differs from Zemin Kat by up to 6.505 m (areas 132.07 / 25.34 m²) | unresolved: each level kept as drawn |
| c_166 | outline_mismatch | L0, L3 | Outer wall outline of 3. Kat differs from Zemin Kat by up to 0.077 m (areas 132.07 / 132.89 m²) | unresolved: each level kept as drawn |
| c_167 | outline_mismatch | L0, L4 | Outer wall outline of Teras Katı differs from Zemin Kat by up to 4.956 m (areas 132.07 / 72.63 m²) | unresolved: each level kept as drawn |
| c_168 | type_disagreement | f_L3_030 | f_L3_030: both AI passes typed it washbasin, but the text 'SOHBEN' written inside it names technical | the text drawn inside the piece outranks the AI passes (CLAUDE.md trust order: OCR and vector text > AI vision): the AI type is dropped, the piece is left untyped for the code rules, which read the text |
| c_169 | type_disagreement | sy_L0_006 | f_L0_043: the AI passes typed it kitchen_counter, the drawing shows a door_arc (drawn on the 'KAPI-ACILIM1', 'KAPI-ACILIM11' layer(s): door, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_170 | type_disagreement | sy_L0_007 | f_L0_044: the AI passes typed it kitchen_counter, the drawing shows a door_arc (drawn on the 'KAPI-ACILIM1', 'KAPI-ACILIM11' layer(s): door, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_171 | type_disagreement | sy_L1_006 | f_L1_043: the AI passes typed it kitchen_counter, the drawing shows a door_arc (drawn on the 'KAPI-ACILIM1', 'KAPI-ACILIM11' layer(s): door, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_172 | type_disagreement | sy_L1_007 | f_L1_044: the AI passes typed it kitchen_counter, the drawing shows a door_arc (drawn on the 'KAPI-ACILIM1', 'KAPI-ACILIM11' layer(s): door, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_173 | type_disagreement | sy_L2_006 | f_L2_043: the AI passes typed it kitchen_counter, the drawing shows a door_arc (drawn on the 'KAPI-ACILIM1', 'KAPI-ACILIM11' layer(s): door, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_174 | type_disagreement | sy_L2_007 | f_L2_044: the AI passes typed it kitchen_counter, the drawing shows a door_arc (drawn on the 'KAPI-ACILIM1', 'KAPI-ACILIM11' layer(s): door, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_175 | type_disagreement | sy_L3_003 | f_L3_036: the AI passes typed it kitchen_counter, the drawing shows a door_arc (drawn on the 'KAPI-ACILIM1', 'KAPI-ACILIM11' layer(s): door, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_176 | type_disagreement | sy_L3_005 | f_L3_046: the AI passes typed it shower, the drawing shows a door_arc (drawn on the 'KAPI-ACILIM1', 'KAPI-ACILIM11' layer(s): door, not furniture) | moved to building.symbols (trust order: vector geometry > AI) |
| c_177 | symbol_type_disagreement | f_L-3_006 | f_L-3_006: sym_L-3_002: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_178 | symbol_type_disagreement | f_L-3_009 | f_L-3_009: sym_L-3_008: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_179 | symbol_type_disagreement | f_L-3_010 | f_L-3_010: sym_L-3_009: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_180 | symbol_type_disagreement | f_L-3_011 | f_L-3_011: sym_L-3_010: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_181 | symbol_type_disagreement | f_L-3_012 | f_L-3_012: sym_L-3_011: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_182 | symbol_type_disagreement | f_L-3_016 | f_L-3_016: sym_L-3_015: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) console_table | unresolved: the drawn footprint is kept as unknown, unverified |
| c_183 | symbol_type_disagreement | f_L-2_010 | f_L-2_010: sym_L-2_003: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_184 | symbol_type_disagreement | f_L-2_011 | f_L-2_011: sym_L-2_004: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) toilet, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_185 | symbol_type_disagreement | f_L-2_012 | f_L-2_012: sym_L-2_005: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) tall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_186 | symbol_type_disagreement | f_L-2_015 | f_L-2_015: sym_L-2_008: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_187 | symbol_type_disagreement | f_L-2_016 | f_L-2_016: sym_L-2_009: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_188 | symbol_type_disagreement | f_L-2_018 | f_L-2_018: sym_L-2_012: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) tall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_189 | symbol_type_disagreement | f_L-2_019 | f_L-2_019: sym_L-2_013: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_190 | symbol_type_disagreement | f_L0_008 | f_L0_008: sym_L0_001: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_191 | symbol_type_disagreement | f_L0_009 | f_L0_009: sym_L0_002: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) floor_lamp | unresolved: the drawn footprint is kept as unknown, unverified |
| c_192 | symbol_type_disagreement | f_L0_010 | f_L0_010: sym_L0_003: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) table_dining | unresolved: the drawn footprint is kept as unknown, unverified |
| c_193 | symbol_type_disagreement | f_L0_012 | f_L0_012: sym_L0_005: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_194 | symbol_type_disagreement | f_L0_014 | f_L0_014: sym_L0_007: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) washbasin, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_195 | symbol_type_disagreement | f_L0_016 | f_L0_016: sym_L0_009: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) not_furniture, pass 2 (zai-org/GLM-4.6V-Flash) shoe_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_196 | symbol_type_disagreement | f_L0_028 | f_L0_028: sym_L0_021: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | typed table_coffee by code (ai_member): table_coffee: r_L0_salon misses it (r_L0_salon.seating (anchor f_L0_023) misses table_coffee) and the AI passes named it (pass 2 (glm)'s reason names table_coffee); ignored: bed_double, bed_single, desk (not a piece of a living room); the d; inferred, listed in the report |
| c_197 | symbol_type_disagreement | f_L0_037 | f_L0_037: sym_L0_030: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_198 | symbol_type_disagreement | f_L0_039 | f_L0_039: sym_L0_032: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) desk | unresolved: the drawn footprint is kept as unknown, unverified |
| c_199 | symbol_type_disagreement | f_L0_040 | f_L0_040: sym_L0_033: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) dresser, pass 2 (zai-org/GLM-4.6V-Flash) bench | unresolved: the drawn footprint is kept as unknown, unverified |
| c_200 | symbol_type_disagreement | f_L0_042 | f_L0_042: sym_L0_035: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) tall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_201 | symbol_type_disagreement | f_L0_045 | f_L0_045: sym_L0_038: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) bench | unresolved: the drawn footprint is kept as unknown, unverified |
| c_202 | symbol_type_disagreement | f_L0_049 | f_L0_049: sym_L0_042: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) dresser, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | typed dresser by code (not ottoman): its real product size is the nearer one to the drawn size; inferred, listed in the report (reading.tie_break) |
| c_203 | symbol_type_disagreement | f_L0_051 | f_L0_051: sym_L0_044: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) washbasin, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_204 | symbol_type_disagreement | f_L0_052 | f_L0_052: sym_L0_045: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) armchair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_205 | symbol_type_disagreement | f_L0_053 | f_L0_053: sym_L0_046: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) armchair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_206 | symbol_type_disagreement | f_L0_055 | f_L0_055: sym_L0_048: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_207 | symbol_type_disagreement | f_L0_057 | f_L0_057: sym_L0_050: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) console_table, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_208 | symbol_type_disagreement | f_L0_059 | f_L0_059: sym_L0_052: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) nightstand, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | typed ottoman by code (not nightstand): its real product size is the nearer one to the drawn size; inferred, listed in the report (reading.tie_break) |
| c_209 | symbol_type_disagreement | f_L0_060 | f_L0_060: sym_L0_053: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_210 | symbol_type_disagreement | f_L0_063 | f_L0_063: sym_L0_056: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) stove | unresolved: the drawn footprint is kept as unknown, unverified |
| c_211 | symbol_type_disagreement | f_L0_064 | f_L0_064: sym_L0_057: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_212 | symbol_type_disagreement | f_L0_066 | f_L0_066: sym_L0_059: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bar_stool, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_213 | symbol_type_disagreement | f_L0_067 | f_L0_067: sym_L0_060: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bar_stool, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_214 | symbol_type_disagreement | f_L0_070 | f_L0_070: sym_L0_x5f48e872: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_215 | symbol_type_disagreement | f_L1_008 | f_L1_008: sym_L1_001: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_216 | symbol_type_disagreement | f_L1_009 | f_L1_009: sym_L1_002: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) floor_lamp | unresolved: the drawn footprint is kept as unknown, unverified |
| c_217 | symbol_type_disagreement | f_L1_010 | f_L1_010: sym_L1_003: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) table_dining | unresolved: the drawn footprint is kept as unknown, unverified |
| c_218 | symbol_type_disagreement | f_L1_012 | f_L1_012: sym_L1_005: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_219 | symbol_type_disagreement | f_L1_014 | f_L1_014: sym_L1_007: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) washbasin, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_220 | symbol_type_disagreement | f_L1_016 | f_L1_016: sym_L1_009: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) not_furniture, pass 2 (zai-org/GLM-4.6V-Flash) shoe_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_221 | symbol_type_disagreement | f_L1_037 | f_L1_037: sym_L1_030: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_222 | symbol_type_disagreement | f_L1_039 | f_L1_039: sym_L1_032: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) desk | unresolved: the drawn footprint is kept as unknown, unverified |
| c_223 | symbol_type_disagreement | f_L1_040 | f_L1_040: sym_L1_033: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) dresser, pass 2 (zai-org/GLM-4.6V-Flash) bench | unresolved: the drawn footprint is kept as unknown, unverified |
| c_224 | symbol_type_disagreement | f_L1_042 | f_L1_042: sym_L1_035: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) tall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_225 | symbol_type_disagreement | f_L1_045 | f_L1_045: sym_L1_038: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) bench | unresolved: the drawn footprint is kept as unknown, unverified |
| c_226 | symbol_type_disagreement | f_L1_049 | f_L1_049: sym_L1_042: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) dresser, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | typed dresser by code (not ottoman): its real product size is the nearer one to the drawn size; inferred, listed in the report (reading.tie_break) |
| c_227 | symbol_type_disagreement | f_L1_051 | f_L1_051: sym_L1_044: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) washbasin, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_228 | symbol_type_disagreement | f_L1_052 | f_L1_052: sym_L1_045: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) armchair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_229 | symbol_type_disagreement | f_L1_053 | f_L1_053: sym_L1_046: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) armchair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_230 | symbol_type_disagreement | f_L1_055 | f_L1_055: sym_L1_048: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_231 | symbol_type_disagreement | f_L1_057 | f_L1_057: sym_L1_050: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) console_table, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_232 | symbol_type_disagreement | f_L1_059 | f_L1_059: sym_L1_052: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) nightstand, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | typed ottoman by code (not nightstand): its real product size is the nearer one to the drawn size; inferred, listed in the report (reading.tie_break) |
| c_233 | symbol_type_disagreement | f_L1_060 | f_L1_060: sym_L1_053: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_234 | symbol_type_disagreement | f_L1_063 | f_L1_063: sym_L1_056: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) stove | unresolved: the drawn footprint is kept as unknown, unverified |
| c_235 | symbol_type_disagreement | f_L1_064 | f_L1_064: sym_L1_057: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_236 | symbol_type_disagreement | f_L1_066 | f_L1_066: sym_L1_059: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bar_stool, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_237 | symbol_type_disagreement | f_L1_067 | f_L1_067: sym_L1_060: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bar_stool, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_238 | symbol_type_disagreement | f_L1_070 | f_L1_070: sym_L1_xed89a8b5: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_239 | symbol_type_disagreement | f_L2_008 | f_L2_008: sym_L2_001: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_240 | symbol_type_disagreement | f_L2_009 | f_L2_009: sym_L2_002: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) floor_lamp | unresolved: the drawn footprint is kept as unknown, unverified |
| c_241 | symbol_type_disagreement | f_L2_010 | f_L2_010: sym_L2_003: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) table_dining | unresolved: the drawn footprint is kept as unknown, unverified |
| c_242 | symbol_type_disagreement | f_L2_012 | f_L2_012: sym_L2_005: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_243 | symbol_type_disagreement | f_L2_014 | f_L2_014: sym_L2_007: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) washbasin, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_244 | symbol_type_disagreement | f_L2_016 | f_L2_016: sym_L2_009: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) not_furniture, pass 2 (zai-org/GLM-4.6V-Flash) shoe_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_245 | symbol_type_disagreement | f_L2_037 | f_L2_037: sym_L2_030: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_246 | symbol_type_disagreement | f_L2_039 | f_L2_039: sym_L2_032: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) desk | unresolved: the drawn footprint is kept as unknown, unverified |
| c_247 | symbol_type_disagreement | f_L2_040 | f_L2_040: sym_L2_033: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) dresser, pass 2 (zai-org/GLM-4.6V-Flash) bench | unresolved: the drawn footprint is kept as unknown, unverified |
| c_248 | symbol_type_disagreement | f_L2_042 | f_L2_042: sym_L2_035: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) tall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_249 | symbol_type_disagreement | f_L2_045 | f_L2_045: sym_L2_038: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) bench | unresolved: the drawn footprint is kept as unknown, unverified |
| c_250 | symbol_type_disagreement | f_L2_049 | f_L2_049: sym_L2_042: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) dresser, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | typed dresser by code (not ottoman): its real product size is the nearer one to the drawn size; inferred, listed in the report (reading.tie_break) |
| c_251 | symbol_type_disagreement | f_L2_051 | f_L2_051: sym_L2_044: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) washbasin, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_252 | symbol_type_disagreement | f_L2_052 | f_L2_052: sym_L2_045: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) armchair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_253 | symbol_type_disagreement | f_L2_053 | f_L2_053: sym_L2_046: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) armchair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_254 | symbol_type_disagreement | f_L2_055 | f_L2_055: sym_L2_048: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_255 | symbol_type_disagreement | f_L2_057 | f_L2_057: sym_L2_050: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) console_table, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_256 | symbol_type_disagreement | f_L2_059 | f_L2_059: sym_L2_052: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) nightstand, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | typed ottoman by code (not nightstand): its real product size is the nearer one to the drawn size; inferred, listed in the report (reading.tie_break) |
| c_257 | symbol_type_disagreement | f_L2_060 | f_L2_060: sym_L2_053: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_258 | symbol_type_disagreement | f_L2_063 | f_L2_063: sym_L2_056: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) stove | unresolved: the drawn footprint is kept as unknown, unverified |
| c_259 | symbol_type_disagreement | f_L2_064 | f_L2_064: sym_L2_057: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_260 | symbol_type_disagreement | f_L2_066 | f_L2_066: sym_L2_059: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bar_stool, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_261 | symbol_type_disagreement | f_L2_067 | f_L2_067: sym_L2_060: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bar_stool, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_262 | symbol_type_disagreement | f_L2_070 | f_L2_070: sym_L2_x72cb5975: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_263 | symbol_type_disagreement | f_L3_011 | f_L3_011: sym_L3_001: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) floor_lamp | unresolved: the drawn footprint is kept as unknown, unverified |
| c_264 | symbol_type_disagreement | f_L3_012 | f_L3_012: sym_L3_002: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) tall_cabinet, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_265 | symbol_type_disagreement | f_L3_034 | f_L3_034: sym_L3_025: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) desk | unresolved: the drawn footprint is kept as unknown, unverified |
| c_266 | symbol_type_disagreement | f_L3_035 | f_L3_035: sym_L3_026: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) armchair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_267 | symbol_type_disagreement | f_L3_037 | f_L3_037: sym_L3_028: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) armchair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_268 | symbol_type_disagreement | f_L3_039 | f_L3_039: sym_L3_030: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_269 | symbol_type_disagreement | f_L3_043 | f_L3_043: sym_L3_034: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) dresser, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | typed dresser by code (not ottoman): its real product size is the nearer one to the drawn size; inferred, listed in the report (reading.tie_break) |
| c_270 | symbol_type_disagreement | f_L3_047 | f_L3_047: sym_L3_038: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) bench | unresolved: the drawn footprint is kept as unknown, unverified |
| c_271 | symbol_type_disagreement | f_L3_048 | f_L3_048: sym_L3_039: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) side_table, pass 2 (zai-org/GLM-4.6V-Flash) armchair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_272 | symbol_type_disagreement | f_L3_051 | f_L3_051: sym_L3_042: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) nightstand, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | typed ottoman by code (not nightstand): its real product size is the nearer one to the drawn size; inferred, listed in the report (reading.tie_break) |
| c_273 | symbol_type_disagreement | f_L3_052 | f_L3_052: sym_L3_043: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_274 | symbol_type_disagreement | f_L3_053 | f_L3_053: sym_L3_044: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_275 | symbol_type_disagreement | f_L3_056 | f_L3_056: sym_L3_047: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_276 | symbol_type_disagreement | f_L3_058 | f_L3_058: sym_L3_049: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bar_stool, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_277 | symbol_type_disagreement | f_L3_059 | f_L3_059: sym_L3_050: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bar_stool, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_278 | symbol_type_disagreement | f_L3_061 | f_L3_061: sym_L3_x7293e796: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) sink_kitchen, pass 2 (zai-org/GLM-4.6V-Flash) tall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_279 | symbol_type_disagreement | f_L3_062 | f_L3_062: sym_L3_xd4203bf3: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) console_table, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_280 | symbol_type_disagreement | f_L4_008 | f_L4_008: sym_L4_001: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) console_table | unresolved: the drawn footprint is kept as unknown, unverified |
| c_281 | symbol_type_disagreement | f_L4_014 | f_L4_014: sym_L4_008: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) table_coffee, pass 2 (zai-org/GLM-4.6V-Flash) desk | unresolved: the drawn footprint is kept as unknown, unverified |
| c_282 | symbol_type_disagreement | f_L4_016 | f_L4_016: sym_L4_010: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) dresser, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | unresolved: the drawn footprint is kept as unknown, unverified |
| c_283 | symbol_type_disagreement | f_L4_019 | f_L4_019: sym_L4_013: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) bench | unresolved: the drawn footprint is kept as unknown, unverified |
| c_284 | symbol_type_disagreement | f_L4_020 | f_L4_020: sym_L4_014: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) bench | unresolved: the drawn footprint is kept as unknown, unverified |
| c_285 | symbol_type_disagreement | f_L4_021 | f_L4_021: sym_L4_015: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) washbasin, pass 2 (zai-org/GLM-4.6V-Flash) shower | unresolved: the drawn footprint is kept as unknown, unverified |
| c_286 | symbol_type_disagreement | f_L4_023 | f_L4_023: sym_L4_017: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | unresolved: the drawn footprint is kept as unknown, unverified |
| c_287 | symbol_type_disagreement | f_L4_024 | f_L4_024: sym_L4_018: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) floor_lamp, pass 2 (zai-org/GLM-4.6V-Flash) ottoman | unresolved: the drawn footprint is kept as unknown, unverified |
| c_288 | symbol_type_disagreement | f_L4_025 | f_L4_025: sym_L4_019: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) nightstand, pass 2 (zai-org/GLM-4.6V-Flash) chair | unresolved: the drawn footprint is kept as unknown, unverified |
| c_289 | symbol_type_disagreement | f_L4_027 | f_L4_027: sym_L4_021: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) bookshelf, pass 2 (zai-org/GLM-4.6V-Flash) console_table | unresolved: the drawn footprint is kept as unknown, unverified |
| c_290 | symbol_type_disagreement | f_L4_030 | f_L4_030: sym_L4_024: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) wall_cabinet | unresolved: the drawn footprint is kept as unknown, unverified |
| c_291 | symbol_type_disagreement | f_L4_031 | f_L4_031: sym_L4_025: the passes disagree: pass 1 (Qwen/Qwen3-VL-8B-Instruct) unknown, pass 2 (zai-org/GLM-4.6V-Flash) not_furniture | unresolved: the drawn footprint is kept as unknown, unverified |
| c_292 | symbol_front_disagreement | f_L-2_011 | f_L-2_011: sym_L-2_004: AI front [41.945, 311.945] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 0 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_293 | symbol_front_disagreement | f_L0_014 | f_L0_014: sym_L0_007: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 270 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_294 | symbol_front_disagreement | f_L0_015 | f_L0_015: sym_L0_008: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 270 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_295 | symbol_front_disagreement | f_L0_033 | f_L0_033: sym_L0_026: AI front [90.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) top, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_296 | symbol_front_disagreement | f_L0_036 | f_L0_036: sym_L0_029: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_297 | symbol_front_disagreement | f_L0_040 | f_L0_040: sym_L0_033: AI front [38.18, 218.18] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_298 | symbol_front_disagreement | f_L0_042 | f_L0_042: sym_L0_035: AI front [180.0] (pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_299 | symbol_front_disagreement | f_L0_043 | f_L0_043: sym_L0_036: AI front [0.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_300 | symbol_front_disagreement | f_L0_045 | f_L0_045: sym_L0_038: AI front [221.99] (pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_301 | symbol_front_disagreement | f_L0_057 | f_L0_057: sym_L0_050: AI front [90.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_302 | symbol_front_disagreement | f_L0_058 | f_L0_058: sym_L0_051: AI front [0.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_303 | symbol_front_disagreement | f_L0_059 | f_L0_059: sym_L0_052: AI front [0.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_304 | symbol_front_disagreement | f_L0_062 | f_L0_062: sym_L0_055: AI front [270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_305 | symbol_front_disagreement | f_L0_063 | f_L0_063: sym_L0_056: AI front [270.0] (pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_306 | symbol_front_disagreement | f_L1_014 | f_L1_014: sym_L1_007: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 270 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_307 | symbol_front_disagreement | f_L1_015 | f_L1_015: sym_L1_008: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 270 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_308 | symbol_front_disagreement | f_L1_033 | f_L1_033: sym_L1_026: AI front [90.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) top, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_309 | symbol_front_disagreement | f_L1_036 | f_L1_036: sym_L1_029: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_310 | symbol_front_disagreement | f_L1_040 | f_L1_040: sym_L1_033: AI front [38.18, 308.18] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_311 | symbol_front_disagreement | f_L1_042 | f_L1_042: sym_L1_035: AI front [180.0] (pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_312 | symbol_front_disagreement | f_L1_043 | f_L1_043: sym_L1_036: AI front [0.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_313 | symbol_front_disagreement | f_L1_045 | f_L1_045: sym_L1_038: AI front [221.99] (pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_314 | symbol_front_disagreement | f_L1_057 | f_L1_057: sym_L1_050: AI front [90.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_315 | symbol_front_disagreement | f_L1_058 | f_L1_058: sym_L1_051: AI front [0.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_316 | symbol_front_disagreement | f_L1_059 | f_L1_059: sym_L1_052: AI front [0.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_317 | symbol_front_disagreement | f_L1_062 | f_L1_062: sym_L1_055: AI front [270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_318 | symbol_front_disagreement | f_L1_063 | f_L1_063: sym_L1_056: AI front [0.0] (pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_319 | symbol_front_disagreement | f_L2_014 | f_L2_014: sym_L2_007: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 270 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_320 | symbol_front_disagreement | f_L2_015 | f_L2_015: sym_L2_008: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 270 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_321 | symbol_front_disagreement | f_L2_033 | f_L2_033: sym_L2_026: AI front [90.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) top, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_322 | symbol_front_disagreement | f_L2_036 | f_L2_036: sym_L2_029: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_323 | symbol_front_disagreement | f_L2_040 | f_L2_040: sym_L2_033: AI front [38.18, 218.18] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_324 | symbol_front_disagreement | f_L2_042 | f_L2_042: sym_L2_035: AI front [180.0] (pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_325 | symbol_front_disagreement | f_L2_043 | f_L2_043: sym_L2_036: AI front [0.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_326 | symbol_front_disagreement | f_L2_045 | f_L2_045: sym_L2_038: AI front [221.99] (pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_327 | symbol_front_disagreement | f_L2_057 | f_L2_057: sym_L2_050: AI front [90.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_328 | symbol_front_disagreement | f_L2_058 | f_L2_058: sym_L2_051: AI front [0.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_329 | symbol_front_disagreement | f_L2_059 | f_L2_059: sym_L2_052: AI front [0.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_330 | symbol_front_disagreement | f_L2_062 | f_L2_062: sym_L2_055: AI front [270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_331 | symbol_front_disagreement | f_L2_063 | f_L2_063: sym_L2_056: AI front [0.0] (pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_332 | symbol_front_disagreement | f_L3_012 | f_L3_012: sym_L3_002: AI front [90.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) top, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_333 | symbol_front_disagreement | f_L3_026 | f_L3_026: sym_L3_017: AI front [90.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) top, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_334 | symbol_front_disagreement | f_L3_030 | f_L3_030: sym_L3_021: AI front [0.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 270 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_335 | symbol_front_disagreement | f_L3_031 | f_L3_031: sym_L3_022: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_336 | symbol_front_disagreement | f_L3_035 | f_L3_035: sym_L3_026: AI front [180.0] (pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_337 | symbol_front_disagreement | f_L3_036 | f_L3_036: sym_L3_027: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_338 | symbol_front_disagreement | f_L3_047 | f_L3_047: sym_L3_038: AI front [138.549] (pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_339 | symbol_front_disagreement | f_L3_050 | f_L3_050: sym_L3_041: AI front [0.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_340 | symbol_front_disagreement | f_L3_051 | f_L3_051: sym_L3_042: AI front [0.0, 270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 270 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_341 | symbol_front_disagreement | f_L3_055 | f_L3_055: sym_L3_046: AI front [270.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) bottom, pass 2 (zai-org/GLM-4.6V-Flash) bottom) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_342 | symbol_front_disagreement | f_L3_061 | f_L3_061: sym_L3_x7293e796: AI front [0.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_343 | symbol_front_disagreement | f_L4_009 | f_L4_009: sym_L4_002: AI front [168.954] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_344 | symbol_front_disagreement | f_L4_019 | f_L4_019: sym_L4_013: AI front [41.451] (pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_345 | symbol_front_disagreement | f_L4_020 | f_L4_020: sym_L4_014: AI front [318.549] (pass 2 (zai-org/GLM-4.6V-Flash) right) disagrees with the drawn front 90 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_346 | symbol_front_disagreement | f_L4_021 | f_L4_021: sym_L4_015: AI front [180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left) disagrees with the drawn front 270 deg (chair faces the nearest table) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_347 | symbol_front_disagreement | f_L4_025 | f_L4_025: sym_L4_019: AI front [0.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) right, pass 2 (zai-org/GLM-4.6V-Flash) left) disagrees with the drawn front 180 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_348 | symbol_front_disagreement | f_L4_027 | f_L4_027: sym_L4_021: AI front [90.0, 180.0] (pass 1 (Qwen/Qwen3-VL-8B-Instruct) left, pass 2 (zai-org/GLM-4.6V-Flash) top) disagrees with the drawn front 0 deg (only side within 0.25 m of a wall is the back) | the drawn front is kept (trust order: vector geometry > AI suggestions) |
| c_349 | shaft_grid_mismatch | r12, r8 | sheets.json sc_001: real13.dwg r12: the lift shaft and the axis grid place the level 3.728 m apart | the lift shaft is used (user rule) |
| c_350 | size_tag_vs_gap | win_L-3_002 | win_L-3_002 is read 2.90 m wide, its size tag 'P3 200/50' says 2.00 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_351 | size_tag_vs_gap | o_L0_003 | o_L0_003 is read 2.19 m wide, its size tag 'P2 120/150' says 1.20 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_352 | size_tag_vs_wall | win_L0_006 | win_L0_006: the size tag 'K3 80/210' gives 2.10 m on a 0.90 m sill, its head 3.00 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.10 m high on a 0.00 m sill (the head at the wall's top); the size tag 'K3 80/210' is kept as evidence |
| c_353 | size_tag_vs_wall | win_L0_008 | win_L0_008: the size tag 'P5 385/270' gives 2.70 m on a 0.00 m sill, its head 2.70 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.50 m high on a 0.00 m sill (the head at the wall's top); the size tag 'P5 385/270' is kept as evidence |
| c_354 | size_tag_vs_gap | win_L0_009 | win_L0_009 is read 1.17 m wide, its size tag 'P2 150/120' says 1.50 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_355 | size_tag_vs_gap | o_L1_003 | o_L1_003 is read 2.19 m wide, its size tag 'P2 120/150' says 1.20 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_356 | size_tag_vs_wall | win_L1_006 | win_L1_006: the size tag 'K3 80/210' gives 2.10 m on a 0.90 m sill, its head 3.00 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.10 m high on a 0.00 m sill (the head at the wall's top); the size tag 'K3 80/210' is kept as evidence |
| c_357 | size_tag_vs_wall | win_L1_008 | win_L1_008: the size tag 'P5 385/270' gives 2.70 m on a 0.00 m sill, its head 2.70 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.50 m high on a 0.00 m sill (the head at the wall's top); the size tag 'P5 385/270' is kept as evidence |
| c_358 | size_tag_vs_gap | win_L1_009 | win_L1_009 is read 1.17 m wide, its size tag 'P2 150/120' says 1.50 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_359 | size_tag_vs_gap | o_L2_003 | o_L2_003 is read 2.19 m wide, its size tag 'P2 120/150' says 1.20 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_360 | size_tag_vs_wall | win_L2_006 | win_L2_006: the size tag 'K3 80/210' gives 2.10 m on a 0.90 m sill, its head 3.00 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.10 m high on a 0.00 m sill (the head at the wall's top); the size tag 'K3 80/210' is kept as evidence |
| c_361 | size_tag_vs_wall | win_L2_008 | win_L2_008: the size tag 'P5 385/270' gives 2.70 m on a 0.00 m sill, its head 2.70 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.50 m high on a 0.00 m sill (the head at the wall's top); the size tag 'P5 385/270' is kept as evidence |
| c_362 | size_tag_vs_gap | win_L2_009 | win_L2_009 is read 1.17 m wide, its size tag 'P2 150/120' says 1.50 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_363 | size_tag_vs_gap | o_L3_003 | o_L3_003 is read 2.19 m wide, its size tag 'P2 120/150' says 1.20 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_364 | size_tag_vs_wall | win_L3_004 | win_L3_004: the size tag 'K2 90/210' gives 2.10 m on a 0.90 m sill, its head 3.00 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.10 m high on a 0.00 m sill (the head at the wall's top); the size tag 'K2 90/210' is kept as evidence |
| c_365 | size_tag_vs_wall | win_L3_008 | win_L3_008: the size tag 'K3 80/210' gives 2.10 m on a 0.90 m sill, its head 3.00 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.10 m high on a 0.00 m sill (the head at the wall's top); the size tag 'K3 80/210' is kept as evidence |
| c_366 | size_tag_vs_wall | win_L3_009 | win_L3_009: the size tag 'K3 80/210' gives 2.10 m on a 0.90 m sill, its head 3.00 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.10 m high on a 0.00 m sill (the head at the wall's top); the size tag 'K3 80/210' is kept as evidence |
| c_367 | size_tag_vs_wall | win_L3_011 | win_L3_011: the size tag 'P5 385/270' gives 2.70 m on a 0.00 m sill, its head 2.70 m stands over the wall's top 2.50 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.50 m high on a 0.00 m sill (the head at the wall's top); the size tag 'P5 385/270' is kept as evidence |
| c_368 | size_tag_vs_gap | win_L3_012 | win_L3_012 is read 1.17 m wide, its size tag 'P2 150/120' says 1.50 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_369 | size_tag_vs_gap | o_L4_002 | o_L4_002 is read 2.32 m wide, its size tag 'P3 150/120' says 1.50 m | the drawn gap keeps the width, the tag gives the height and the sill |
| c_370 | size_tag_vs_wall | win_L4_003 | win_L4_003: the size tag 'K3 80/210' gives 2.10 m on a 0.90 m sill, its head 3.00 m stands over the wall's top 2.70 m (its height's source: assumed_default, an assumed number: a reader may confirm it) | built 2.10 m high on a 0.00 m sill (the head at the wall's top); the size tag 'K3 80/210' is kept as evidence |

## Sheets

The sheets stage split every sheet into drawing regions and classified them before any wall was read. 15 regions (use: exterior 2, heights 2, ignored 3, read 8). A region is read only when its class says it is a plan; everything else is ignored with its reason, never guessed.

Full analysis: [sheets_report.md](sheets_report.md).

Regions:

| region | file | class | decided by | status | level | variant | use |
|---|---|---|---|---|---|---|---|
| r1 | real13.dwg | section | title (0.99) | verified | - | - | heights |
| r2 | real13.dwg | elevation | title (0.99) | verified | - | - | exterior |
| r3 | real13.dwg | detail | title (0.99) | verified | - | - | ignored (detail drawing) |
| r4 | real13.dwg | detail | title (0.99) | verified | - | - | ignored (detail drawing) |
| r5 | real13.dwg | floor_plan | title (0.99) | verified | L-3 | base | read |
| r6 | real13.dwg | floor_plan | title (0.99) | verified | L-2 | base | read |
| r7 | real13.dwg | floor_plan | title (0.99) | verified | L-1 | base | read |
| r8 | real13.dwg | floor_plan | title (0.99) | verified | L0 | base | read |
| r9 | real13.dwg | floor_plan | title (0.99) | verified | L1 | base | read |
| r10 | real13.dwg | floor_plan | title (0.99) | verified | L2 | base | read |
| r11 | real13.dwg | floor_plan | title (0.99) | verified | L3 | base | read |
| r12 | real13.dwg | floor_plan | title (0.99) | verified | L4 | base | read |
| r13 | real13.dwg | site_plan | title (0.99) | verified | - | - | exterior |
| r14 | real13.dwg | section | title (0.99) | verified | - | - | heights |
| r15 | real13.dwg | detail | title (0.99) | verified | - | - | ignored (detail drawing) |

Levels and their alternative plans (a variant group):

| level | label | kind | base region | alternatives |
|---|---|---|---|---|
| L-3 | 3. Bodrum Kat | basement | r5 | - |
| L-2 | 2. Bodrum Kat | basement | r6 | - |
| L-1 | 1. Bodrum Kat | basement | r7 | - |
| L0 | Zemin Kat | floor | r8 | - |
| L1 | 1. Kat | floor | r9 | - |
| L2 | 2. Kat | floor | r10 | - |
| L3 | 3. Kat | floor | r11 | - |
| L4 | Teras Katı | floor | r12 | - |

Variants (the base building and one per alternative plan):

| variant | label | levels | regions |
|---|---|---|---|
| base | Base | L-3, L-2, L-1, L0, L1, L2, L3, L4 | r5, r6, r7, r8, r9, r10, r11, r12 |

Strays (entities far from every drawing, ignored): 0.

Unit check (the drawing unit against the room-area labels, the level marks and the door widths):

| file | format | metres per unit | method | checks | conflict |
|---|---|---|---|---|---|
| real13.dwg | dwg | 0.01 | unit_check | area_labels None 0.11 (46); level_marks cm 0.90 (26208); door_widths None - (0); wall_thickness None 0.36 (6027); text_height None - (2349); dimensions None 0.92 (2674) | - |

Conflicts:

| id | kind | description | resolution |
|---|---|---|---|
| sc_001 | shaft_grid_mismatch | real13.dwg r12: the lift shaft and the axis grid place the level 3.728 m apart | the lift shaft is used (user rule) |

Debug images (every region boxed and labelled with class, level and variant):

- [debug/real13_dwg_s1.jpg](debug/real13_dwg_s1.jpg)

Sheet warnings:

- real13.dwg: $INSUNITS 0 names no unit; the 2674 dimension(s) print their lengths in mm or cm and level_marks, text_height agree on cm: cm used
- the reasoning reader's decisions were made on a reading of commit e750c4d0; this reading is of c69de682: each pinned region is matched by its box and title before it is applied
- section r1: the level marks +2.50, +15.95, +2.50, +13.30, +13.30, +13.30 lie off the line of its other marks (absolute levels): left out of the storey fit
- registration: r12: the lift core fits the reference's with an RMS of 0.108 m (over 0.1 m): not used
- registration: r12 (L4) placed by the reasoning reader (Claude Opus 5.5, round 4, from_documents; decided_by agent): anchors f_L3_001 (L3) = f_L4_001 (L4); f_L3_010 (L3) = f_L4_007 (L4), moved (-2.950, +2.421) m; the two anchors turn the storey +1.19 degrees (not measured against the drawn walls): recorded only: the ingest refuses a rotated registration (pipeline._region_origin), so the level is moved by the shift alone
- the largest drawn polylines of the plans differ in size: r5 (L-3) LWPOLYLINE:9C573C on tar 21.89 x 9.20 m (closed); r6 (L-2) LWPOLYLINE:9A396F on DUVAR 3.17 x 8.70 m (open, ends 8.89 m apart); r7 (L-1) LWPOLYLINE:9CD0D5 on Defpoints 17.30 x 8.95 m (closed); r8 (L0) LWPOLYLINE:99E0CC on Defpoints 18.20 x 9.65 m (closed); r9 (L1) LWPOLYLINE:9A102E on P 18.20 x 9.20 m (closed); r10 (L2) LWPOLYLINE:9A102F on P 18.20 x 9.20 m (closed); r11 (L3) LWPOLYLINE:9A1030 on P 18.20 x 9.20 m (closed); r12 (L4) LWPOLYLINE:9DFA7D on ADAKENARI 3.49 x 2.15 m (open, ends 0.00 m apart); the registered outlines (all long strokes, columns included) give residuals r5 4.0211, r6 4.9732, r7 4.9828, r9 0.0, r10 0.0, r11 0.0, r12 0.2934 m; each level is kept as drawn
- 2 sections: heights from r1; r14 not read for heights
- section r1: its cut marks 'A' found by their geometry on r5 (no line on a cut-line layer): the cut runs along x at 8.62 m
- heights from the floor elevations the plans' titles print: L-3: floor -5.50 m (title mark) -> z -8.00 m; L-2: floor -3.00 m (title mark) -> z -5.50 m; L-1: floor -0.50 m (title mark) -> z -3.00 m; L0: floor +2.50 m (title mark) -> z +0.00 m; L1: floor +5.20 m (title mark) -> z +2.70 m; L2: floor +7.90 m (title mark) -> z +5.40 m; L3: floor +10.60 m (title mark) -> z +8.10 m; L4: floor +13.30 m (title mark) -> z +10.80 m
- datum +3.70 (the storey marks that were no storeys) replaced by the ground floor's title +2.50
- roof terrace: floor mark +14.50, parapet 0.80 m, stair house not marked (section level marks)
- heights assumed (no slab bands found in the section): ceiling 2.70 m, slab 0.20 m, floor to floor 3.00 m
- heights from the storeys the sections name at their floor marks: L-3: floor -5.50 m (section mark) -> z -9.20 m; L-2: floor -2.50 m (section mark) -> z -6.20 m; L-1: floor +0.00 m (section mark) -> z -3.70 m; L0: floor +3.70 m (section mark) -> z +0.00 m; L1: floor +6.40 m (section mark) -> z +2.70 m; L2: floor +9.10 m (section mark) -> z +5.40 m; L3: floor +11.80 m (section mark) -> z +8.10 m; L4: floor +14.20 m (section mark) -> z +10.50 m
- the section's storey marks put the ground floor at +3.70, the plans' titles at +2.50: the titles win
- site plan r13: no closed outline of the building's size (20.16 x 11.48 m) fits: not registered
- site plan r13: not registered onto the building (no outline of the building's size found): its plot, areas and trees are not used; labels listed
- roof: a segmental vault from the section r1: chord 19.40 m, rise 2.65 m, eaves +10.80, apex +13.45; spans x (section cut line); also drawn in r2
- roof: decision the section r1 draws a segmental vault (chord 19.40 m, rise 2.65 m): a roof plan is drawn inside r1, r13 (ÇATI ARASI; ÇATI EĞİMİ TONOZ; MAHYA KOTU; ÇATI EĞİMİ TONOZ; ÇATI ARASI; MAHYA), not split out as a sheet of its own: its slopes are not read, the vault's cut-outs come from the top storey's open areas; an attic word under it (ÇATI ARASI): the roof is built over the attic, a terrace plan of the top storey only says that its terrace is open
- elevation r2.east: hatch HATCH:9B11B7 lies below the ground floor's level (z -2.50 to -2.35 m): terrain or foundation, not a facade
- elevation r2.east: hatch HATCH:9B124F lies below the ground floor's level (z -2.50 to -2.35 m): terrain or foundation, not a facade
- elevation r2.east: hatch HATCH:9B16BD lies below the ground floor's level (z -5.50 to -5.35 m): terrain or foundation, not a facade
- elevation r2.east: hatch HATCH:9B16C6 lies below the ground floor's level (z -8.00 to -7.85 m): terrain or foundation, not a facade
- elevation r2.east: hatch HATCH:9B16E0 lies below the ground floor's level (z -5.50 to -5.35 m): terrain or foundation, not a facade
- elevation r2.east: hatch HATCH:9B16E9 lies below the ground floor's level (z -8.00 to -7.85 m): terrain or foundation, not a facade
- elevation r2.east: 16 of 47 opening-sized frames lie under the ground reference (z 0.00): the lowest long line is taken as the ground for the door / window choice
- elevation r2.west: hatch HATCH:9B111F lies below the ground floor's level (z -2.50 to -2.35 m): terrain or foundation, not a facade
- elevation r2.west: hatch HATCH:9B1125 lies below the ground floor's level (z -3.00 to -2.85 m): terrain or foundation, not a facade
- elevation r2.west: hatch HATCH:9B12E7 lies below the ground floor's level (z -2.50 to -2.35 m): terrain or foundation, not a facade
- elevation r2.west: hatch HATCH:9B12ED lies below the ground floor's level (z -3.00 to -2.85 m): terrain or foundation, not a facade
- elevation r2.west: hatch HATCH:9B16CF lies below the ground floor's level (z -5.50 to -5.35 m): terrain or foundation, not a facade
- elevation r2.west: hatch HATCH:9B16D8 lies below the ground floor's level (z -8.00 to -7.85 m): terrain or foundation, not a facade
- elevation r2.west: hatch HATCH:9B16F1 lies below the ground floor's level (z -5.50 to -5.35 m): terrain or foundation, not a facade
- elevation r2.west: hatch HATCH:9B16FA lies below the ground floor's level (z -8.00 to -7.85 m): terrain or foundation, not a facade
- elevation r2.south: hatch HATCH:9A29FF lies below the ground floor's level (z -2.50 to -2.35 m): terrain or foundation, not a facade
- elevation r2.south: hatch HATCH:9A890C lies below the ground floor's level (z -5.50 to -3.30 m): terrain or foundation, not a facade
- elevation r2.south: hatch HATCH:9B0CB5 lies below the ground floor's level (z -3.00 to -2.85 m): terrain or foundation, not a facade
- elevation r2.south: hatch HATCH:9B0FEF lies below the ground floor's level (z -2.50 to -2.35 m): terrain or foundation, not a facade
- elevation r2.south: hatch HATCH:9B0FF5 lies below the ground floor's level (z -3.00 to -2.85 m): terrain or foundation, not a facade
- elevation r2.south: hatch HATCH:9B1713 lies below the ground floor's level (z -5.50 to -5.35 m): terrain or foundation, not a facade
- elevation r2.south: hatch HATCH:9B171C lies below the ground floor's level (z -8.00 to -7.85 m): terrain or foundation, not a facade
- elevation r2.south: hatch HATCH:9B1725 lies below the ground floor's level (z -5.50 to -5.35 m): terrain or foundation, not a facade
- elevation r2.south: hatch HATCH:9B172E lies below the ground floor's level (z -8.00 to -7.85 m): terrain or foundation, not a facade
- elevation r2.north: hatch HATCH:9B1087 lies below the ground floor's level (z -2.50 to -2.35 m): terrain or foundation, not a facade
- elevation r2.north: hatch HATCH:9B108D lies below the ground floor's level (z -3.00 to -2.85 m): terrain or foundation, not a facade
- elevation r2.north: hatch HATCH:9B137F lies below the ground floor's level (z -2.50 to -2.35 m): terrain or foundation, not a facade
- elevation r2.north: hatch HATCH:9B1737 lies below the ground floor's level (z -5.50 to -5.35 m): terrain or foundation, not a facade
- elevation r2.north: hatch HATCH:9B1740 lies below the ground floor's level (z -8.00 to -7.85 m): terrain or foundation, not a facade
- elevation r2.north: hatch HATCH:9B174F lies below the ground floor's level (z -5.50 to -5.35 m): terrain or foundation, not a facade
- elevation r2.north: hatch HATCH:9B1758 lies below the ground floor's level (z -8.00 to -7.85 m): terrain or foundation, not a facade
- roof storey (rejected): the mark +14.20 stands 0.90 m over the floor of L4 (a storey needs at least 1.50 m)

## Building

The whole building as it was read and built: every level stacked on one frame with its slabs, the roof over the top level, the facade and the site. Each height says whether a document gave it or it was assumed (never silently).

Levels:

| level | label | kind | floor level | ceiling height | variant | region |
|---|---|---|---|---|---|---|
| L-3 | 3. Bodrum Kat | basement | -8,00 m (level_mark) | 2,30 m (assumed_default) | base | r5 |
| L-2 | 2. Bodrum Kat | basement | -5,50 m (level_mark) | 2,30 m (assumed_default) | base | r6 |
| L-1 | 1. Bodrum Kat | floor | -3,00 m (level_mark) | 2,80 m (assumed_default) | base | r7 |
| L0 | Zemin Kat | floor | 0,00 m (level_mark) | 2,50 m (assumed_default) | base | r8 |
| L1 | 1. Kat | floor | 2,70 m (level_mark) | 2,50 m (assumed_default) | base | r9 |
| L2 | 2. Kat | floor | 5,40 m (level_mark) | 2,50 m (assumed_default) | base | r10 |
| L3 | 3. Kat | floor | 8,10 m (level_mark) | 2,50 m (assumed_default) | base | r11 |
| L4 | Teras Katı | floor | 10,80 m (level_mark) | 2,70 m (assumed_default) | base | r12 |

Variants:

| variant | label | levels | rooms changed | outside changed |
|---|---|---|---|---|
| base | Base | L-3, L-2, L-1, L0, L1, L2, L3, L4 | 0 | no |

Heights (drawn = read from a document; assumed = a default, listed again under Assumed values):

| item | value | state | from | note |
|---|---|---|---|---|
| L-3 ceiling height | 2,30 m | assumed | assumed_default | - |
| L-3 floor level | -8,00 m | drawn | level_mark | - |
| L-3 floor to floor | 2,50 m | drawn | vector | the next storey's floor mark less this one |
| L-2 ceiling height | 2,30 m | assumed | assumed_default | - |
| L-2 floor level | -5,50 m | drawn | level_mark | - |
| L-2 floor to floor | 2,50 m | drawn | vector | the next storey's floor mark less this one |
| L-1 ceiling height | 2,80 m | assumed | assumed_default | - |
| L-1 floor level | -3,00 m | drawn | level_mark | - |
| L-1 floor to floor | 3,00 m | drawn | vector | the next storey's floor mark less this one |
| L0 ceiling height | 2,50 m | assumed | assumed_default | - |
| L0 floor level | 0,00 m | drawn | level_mark | - |
| L0 floor to floor | 2,70 m | drawn | vector | the next storey's floor mark less this one |
| L1 ceiling height | 2,50 m | assumed | assumed_default | - |
| L1 floor level | 2,70 m | drawn | level_mark | - |
| L1 floor to floor | 2,70 m | drawn | vector | the next storey's floor mark less this one |
| L2 ceiling height | 2,50 m | assumed | assumed_default | - |
| L2 floor level | 5,40 m | drawn | level_mark | - |
| L2 floor to floor | 2,70 m | drawn | vector | the next storey's floor mark less this one |
| L3 ceiling height | 2,50 m | assumed | assumed_default | - |
| L3 floor level | 8,10 m | drawn | level_mark | - |
| L3 floor to floor | 2,70 m | drawn | vector | the next storey's floor mark less this one |
| L4 ceiling height | 2,70 m | assumed | assumed_default | - |
| L4 floor level | 10,80 m | drawn | level_mark | - |
| L4 floor to floor | 3,00 m | assumed | assumed | the section's storey marks disagree with the plans' titles: 3.00 m (above the ceiling and slab: an assumed plenum) |
| sl_L-3 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L-2 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L-1 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L0 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L1 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L2 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L3 thickness | 0,20 m | assumed | assumed_default | - |
| sl_L4 thickness | 0,20 m | assumed | assumed_default | - |
| roof eaves height | 10,80 m | drawn | vector | the vault's ends on the drawing's printed mark |
| roof ridge height | 13,45 m | drawn | vector | the vault's apex on the drawing's printed mark |
| roof overhang | 1,24 m | drawn | derived | the vault's chord 19.40 m less the walls' outer extent 16.92 m along x (L4, L3), half each side |
| roof thickness | 0,20 m | drawn | vector | the shell's outer arc less the profile arc (concentric) |

Slabs:

| slab | carries level | top | thickness | from | stair voids | variants | status |
|---|---|---|---|---|---|---|---|
| sl_L-3 | L-3 | -8,00 m | 0,20 m | assumed_default | 0 | all | assumed |
| sl_L-2 | L-2 | -5,50 m | 0,20 m | assumed_default | 2 | all | assumed |
| sl_L-1 | L-1 | -3,00 m | 0,20 m | assumed_default | 2 | all | assumed |
| sl_L0 | L0 | 0,00 m | 0,20 m | assumed_default | 2 | all | assumed |
| sl_L1 | L1 | 2,70 m | 0,20 m | assumed_default | 2 | all | assumed |
| sl_L2 | L2 | 5,40 m | 0,20 m | assumed_default | 2 | all | assumed |
| sl_L3 | L3 | 8,10 m | 0,20 m | assumed_default | 2 | all | assumed |
| sl_L4 | L4 | 10,80 m | 0,20 m | assumed_default | 4 | all | assumed |

Roof:

- type vault (section)
- over level L4
- eaves 10,80 m (drawn)
- ridge 13,45 m (drawn)
- overhang 1,24 m (drawn)
- thickness 0,20 m (drawn)
- 0 planes, 0 opening(s)
- covering not drawn (outside look: see Exterior views)

Assumed for the roof: the vault's place along its span (the chord's centre on the footprint's centre); no north is drawn: the plan's up is read as north for the compass sides of the elevations (the facade axis that confirms the vault's span); covering (standing_seam: the vault's covering when no drawing names one); outline (the outer walls + overhang).

Facade:

| elevation | title | side | windows | doors | plan check |
|---|---|---|---|---|---|
| r2 | DOĞU  CEPHESİ  Ö: 1/50 | east | 11 | 0 | - |
| r2 | BATI  CEPHESİ  Ö: 1/50 | west | 6 | 0 | - |
| r2 | GÜNEY CEPHESİ  Ö: 1/50 | south | 28 | 2 | - |
| r2 | KUZEY   CEPHESİ  Ö: 1/50 | north | 4 | 1 | - |

Site:

- plot not drawn
- 0 paving area(s), 0 grass, 0 parking built
- 0 boundary wall(s), 48 decor item(s) built
- 21 labelled area(s), 21 recorded only (label, not built)
- terrain tin, 1 light well(s)

Levels and ground (Milestone 12):

- 33 level mark(s) read (floor 15, ground_finished 5, threshold 1, unknown 12); 17 mark symbol(s) taken out of the furniture
- datum ±0.00 = 2.50 m (drawn)
- ground from: marks; terrain tin
- plinth top -3,00 m (inferred)
- room floors off their level: r_L-2_depo -0.50 m (mark), r_L-2_oda -0.50 m (mark)

| Door | Threshold | Ground | Rise | Solution | Main |
|---|---|---|---|---|---|
| o_L-1_m1 | -3,00 m | -3,00 m | 0,00 m | none | yes |
| d_L0_012 | 0,00 m | -2,99 m | 0,00 m | lands on the balcony os_L0_balkon_2 |  |
| d_L1_012 | 2,70 m | -2,99 m | 0,00 m | lands on the balcony os_L1_balkon_2 |  |
| d_L2_012 | 5,40 m | -2,99 m | 0,00 m | lands on the balcony os_L2_balkon_2 |  |
| d_L3_010 | 8,10 m | -2,99 m | 0,00 m | lands on the balcony os_L3_balkon_2 |  |
| o_L4_001 | 10,80 m | -2,98 m | 0,00 m | lands on the terrace os_L4_teras_2 |  |
| d_L4_006 | 10,80 m | -2,98 m | 0,00 m | lands on the terrace os_L4_ortak_teras |  |
| o_L4_003 | 10,80 m | -3,73 m | 0,00 m | lands on the terrace os_L4_teras_1 |  |

Inferred (listed, CLAUDE.md evidence rules):

- ground floor: L-1: its outside door(s) d_L-1_002 stand within 1.00 m of the printed ±0.00 (-2.50 m); the doors of L0, the storey the title names, stand 2.50 m from it
- level kind L-1: L-1 (titled '1. Bodrum Kat', kind basement) stands at or above the street storey L-1: a storey at the street is no basement, whatever its title says
- outdoor space os_L0_giris_sacagi: canopy 'GİRİŞ SAÇAĞI' on L0: a roof over d_L-1_002 (L-1), 4.10 m², strokes; its top +0.00 m (the level mark(s) +2.50 at the label (the top +0.00 m), over the head of d_L-1_002 (-0.80 m)); no floor, railing or steps (inferred)
- outdoor space os_L0_gezilemeyen_teras: terrace 'GEZİLEMEYEN TERAS' on L0: 2.95 m², rectangle in the inner corner; the label 'GEZİLEMEYEN TERAS' says the terrace is not walkable: a roof surface, built as a flat roof slab at +0.00 m; no floor, railing, steps or landing door (inferred)
- outdoor space os_L0_balkon_1: balcony 'BALKON' on L0: 5.72 m² (stated 5.70 m²), strokes; floor +0.00 m (the floor of L0 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L0_balkon_2: balcony 'BALKON' on L0: 5.99 m² (stated 5.70 m²), strokes; floor +0.00 m (the threshold of the door(s) d_L0_012 that open onto it); doors d_L0_012 open onto it (it is their landing); a slab with a guard on its open edges (inferred)
- outdoor space os_L1_balkon_1: balcony 'BALKON' on L1: 5.72 m² (stated 5.70 m²), strokes; floor +2.70 m (the floor of L1 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L1_balkon_2: balcony 'BALKON' on L1: 5.99 m² (stated 5.70 m²), strokes; floor +2.70 m (the threshold of the door(s) d_L1_012 that open onto it); doors d_L1_012 open onto it (it is their landing); a slab with a guard on its open edges (inferred)
- outdoor space os_L2_balkon_1: balcony 'BALKON' on L2: 5.72 m² (stated 5.70 m²), strokes; floor +5.40 m (the floor of L2 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L2_balkon_2: balcony 'BALKON' on L2: 5.99 m² (stated 5.70 m²), strokes; floor +5.40 m (the threshold of the door(s) d_L2_012 that open onto it); doors d_L2_012 open onto it (it is their landing); a slab with a guard on its open edges (inferred)
- outdoor space os_L3_balkon_1: balcony 'BALKON' on L3: 5.68 m² (stated 5.70 m²), strokes; floor +8.10 m (the floor of L3 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L3_balkon_2: balcony 'BALKON' on L3: 5.80 m² (stated 5.70 m²), strokes; floor +8.10 m (the threshold of the door(s) d_L3_010 that open onto it); doors d_L3_010 open onto it (it is their landing); a slab with a guard on its open edges (inferred)
- outdoor space os_L4_ortak_teras: terrace 'ORTAK TERAS' on L4: 15.20 m² (stated 15.20 m²), rectangle against the facade; floor +10.80 m (the threshold of the door(s) d_L4_006 that open onto it); doors d_L4_006 open onto it (it is their landing); a slab with a guard on its open edges (inferred)
- outdoor space os_L4_teras_1: terrace 'TERAS' on L4: 6.11 m² (stated 6.00 m²), strokes; floor +10.80 m (the floor of L4 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- outdoor space os_L4_teras_2: terrace 'TERAS' on L4: 5.89 m² (stated 6.00 m²), strokes; floor +10.80 m (the floor of L4 (no door or level mark on it)); no door opens onto it; a slab with a guard on its open edges (inferred)
- site symbols: annotation: 29 drawn site symbol(s) typed annotation (drawing annotation; not built): sd_L0_001, sd_L0_002, sd_L0_003, sd_L0_004, sd_L0_005, sd_L0_006, sd_L0_007, sd_L0_008 ...
- site symbols: column: 4 drawn site symbol(s) typed column (a column; not built): sd_L0_009, sd_L0_030, sd_L0_031, sd_L0_040
- site symbols: door_symbol: 5 drawn site symbol(s) typed door_symbol (a door symbol; not built): sd_L0_012, sd_L0_013, sd_L0_029, sd_L0_032, sd_L0_037
- site symbols: furniture: 6 drawn site symbol(s) typed furniture (a furniture symbol; not built): sd_L0_018, sd_L0_019, sd_L0_020, sd_L0_021, sd_L0_022, sd_L0_023
- site symbols: unidentified: 4 drawn site symbol(s) typed unidentified (an unidentified site symbol (lines); not built): sd_L0_028, sd_L0_038, sd_L0_039, sd_L0_041
- opening o_L0_001: a gap with unreadable lines in the outside wall, 3.21 m over the ground outside and no balcony or terrace drawn there: a window (sill 0.90 m, height 1.20 m, the level's windows)
- opening o_L0_003: a gap with unreadable lines in the outside wall, 3.56 m over the ground outside and the terrace outside it (os_L0_gezilemeyen_teras) is a roof surface (round S7: its label says nobody walks it), so no door opens onto it: a window (sill 0.90 m, height 1.20 m, the level's windows)
- opening o_L1_001: a gap with unreadable lines in the outside wall, 5.91 m over the ground outside and no balcony or terrace drawn there: a window (sill 0.90 m, height 1.20 m, the level's windows)
- opening o_L1_003: a gap with unreadable lines in the outside wall, 6.26 m over the ground outside and no balcony or terrace drawn there: a window (sill 0.90 m, height 1.20 m, the level's windows)
- opening o_L2_001: a gap with unreadable lines in the outside wall, 8.61 m over the ground outside and no balcony or terrace drawn there: a window (sill 0.90 m, height 1.20 m, the level's windows)
- opening o_L2_003: a gap with unreadable lines in the outside wall, 8.96 m over the ground outside and no balcony or terrace drawn there: a window (sill 0.90 m, height 1.20 m, the level's windows)
- opening o_L3_003: a gap with unreadable lines in the outside wall, 11.66 m over the ground outside and no balcony or terrace drawn there: a window (sill 0.90 m, height 1.20 m, the level's windows)
- opening o_L4_001: a gap with unreadable lines in the outside wall onto the terrace os_L4_teras_2 ('TERAS') at its floor: its door
- opening o_L4_002: a gap with unreadable lines in the outside wall, 14.45 m over the ground outside and no balcony or terrace drawn there: a window (sill 0.90 m, height 1.20 m, the level's windows)
- opening o_L4_003: a gap with unreadable lines in the outside wall onto the terrace os_L4_teras_1 ('TERAS') at its floor: its door
- site.plinth: no SB. mark: the plinth up to the ground floor
- light_well win_L-2_002: window sill -4.60 m, ground outside -2.68 m: an open concrete light well 0.8 m deep, 1.12 m wide (no light well drawn); no sunken court: it lights r_L-2_wc (wc), no habitable room

Flagged: step and ramp numbers: secondary sources on TS 9111 (docs/milestone12.md §3.7).

## AI completion of furnished rooms (Feature 1)

Mode `furnished_rooms: complete` (assumed: furnished_rooms, furnished_rooms_keep, furnished_rooms_keep_size, render.twin_rooms). Drawn pieces keep their anchor (+-5 cm) and front (+-1 deg); the AI may change a piece's type (within the room type's types), size, height and look (it stays `from_documents`, `modified_by_ai`, with the drawn type and size recorded) and add the pieces the room type misses (`added_by_ai`, never a second main piece). Fixed equipment never changes. A change needs both AI passes.

0 change(s) applied, 8 piece(s) added, 7 wall cabinet run(s).

### Hava Bacası (r_L-3_hava_bacasi, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Hava Bacası (r_L-3_hava_bacasi_2, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Otopark (r_L-3_otopark, garage): skipped (room type garage: no furniture types to complete)

No change, no addition.

### Asansör Boşluğu (r_L-3_asansor_boslugu, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Depo (r_L-3_depo, storage): skipped (room type storage: no furniture types to complete)

No change, no addition.

### Depo (r_L-2_depo, storage): skipped (room type storage: no furniture types to complete)

No change, no addition.

### Asansör Makina Hidrolik (r_L-2_asansor_makina_hidrolik, technical): skipped (room type technical: no furniture types to complete)

No change, no addition.

### Hidrafor (r_L-2_hidrafor, other): completed (no groups for this room (other 1.7 m²: nothing))

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L-2_005

### Hol (r_L-2_oda, hall): completed

- added f_L-2_025: shoe_cabinet 0.60 x 0.25 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L-2_002, f_L-2_004, f_L-2_009

### Asansör Boşluğu (r_L-2_asansor_boslugu, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Su Deposu (r_L-2_su_deposu, storage): skipped (room type storage: no furniture types to complete)

No change, no addition.

### WC (r_L-2_wc, wc): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L-2_006, f_L-2_007, f_L-2_019

### Merdiven (r_L-1_merdiven, stair): skipped (stair room: never furnished by AI)

No change, no addition.

### Çocuk Odası (r_L0_cocuk_odasi, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_024, f_L0_025, f_L0_038, f_L0_046

### Mutfak (r_L0_mutfak, kitchen): completed

- added f_L0_078: fridge 0.60 x 0.62 (confidence -, rule)
- 1 wall cabinet run(s) over the drawn counter
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_031, f_L0_032, f_L0_063, f_L0_066

### Çocuk Odası (r_L0_cocuk_odasi_2, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed storage: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_026, f_L0_027, f_L0_035, f_L0_047

### Mutfak (r_L0_mutfak_2, kitchen): completed (nothing missing: the drawn groups are complete)

- 1 wall cabinet run(s) over the drawn counter
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_029, f_L0_030, f_L0_056, f_L0_062, f_L0_067

### Salon (r_L0_salon, living): completed (nothing to add)

- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed living_storage: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_004, f_L0_023, f_L0_033, f_L0_036, f_L0_041, f_L0_042

### Depo (r_L0_depo, storage): skipped (room type storage: no furniture types to complete)

No change, no addition.

### Antre (r_L0_antre, hall): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_001, f_L0_039, f_L0_064, f_L0_069

### Banyo (r_L0_banyo, bathroom): completed (nothing fits: bathroom_set: no candidate position fits the room)

- not placed bathroom_set: no free place passed the placer checks (no candidate position fits the room)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_006, f_L0_007, f_L0_068

### Antre (r_L0_antre_2, hall): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_057

### Eb.yatak Odası (r_L0_eb_yatak_odasi, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_011, f_L0_020, f_L0_021, f_L0_022, f_L0_049, f_L0_061

### Banyo (r_L0_banyo_2, bathroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_002, f_L0_003, f_L0_005, f_L0_013, f_L0_014, f_L0_015, f_L0_070

### Eb.yatak Odası (r_L0_eb_yatak_odasi_2, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L0_017, f_L0_018, f_L0_019, f_L0_034, f_L0_048, f_L0_058, f_L0_059

### Hidrolik Asansör 4 Kişiliktir (r_L0_hidrolik_asansor_4_kisiliktir, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Çocuk Odası (r_L1_cocuk_odasi, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_026, f_L1_027, f_L1_038, f_L1_046

### Mutfak (r_L1_mutfak, kitchen): completed

- added f_L1_078: fridge 0.60 x 0.62 (confidence -, rule)
- 1 wall cabinet run(s) over the drawn counter
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_031, f_L1_032, f_L1_063, f_L1_066

### Çocuk Odası (r_L1_cocuk_odasi_2, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed storage: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_024, f_L1_025, f_L1_034, f_L1_047

### Mutfak (r_L1_mutfak_2, kitchen): completed (nothing missing: the drawn groups are complete)

- 1 wall cabinet run(s) over the drawn counter
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_029, f_L1_030, f_L1_056, f_L1_062, f_L1_067

### Salon (r_L1_salon, living): completed (nothing to add)

- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed living_storage: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_004, f_L1_023, f_L1_033, f_L1_036, f_L1_041, f_L1_042

### Depo (r_L1_depo, storage): skipped (room type storage: no furniture types to complete)

No change, no addition.

### Antre (r_L1_antre, hall): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_001, f_L1_039, f_L1_064, f_L1_069

### Banyo (r_L1_banyo, bathroom): completed (nothing fits: bathroom_set: no candidate position fits the room)

- not placed bathroom_set: no free place passed the placer checks (no candidate position fits the room)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_006, f_L1_007, f_L1_068

### Antre (r_L1_antre_2, hall): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_057

### Eb.yatak Odası (r_L1_eb_yatak_odasi, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_011, f_L1_020, f_L1_021, f_L1_022, f_L1_049, f_L1_061

### Banyo (r_L1_banyo_2, bathroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_002, f_L1_003, f_L1_005, f_L1_013, f_L1_014, f_L1_015, f_L1_070

### Eb.yatak Odası (r_L1_eb_yatak_odasi_2, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L1_017, f_L1_018, f_L1_019, f_L1_035, f_L1_048, f_L1_058, f_L1_059

### Hidrolik Asansör 4 Kişiliktir (r_L1_hidrolik_asansor_4_kisiliktir, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Çocuk Odası (r_L2_cocuk_odasi, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_024, f_L2_025, f_L2_038, f_L2_046

### Mutfak (r_L2_mutfak, kitchen): completed

- added f_L2_078: fridge 0.60 x 0.62 (confidence -, rule)
- 1 wall cabinet run(s) over the drawn counter
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_031, f_L2_032, f_L2_063, f_L2_066

### Çocuk Odası (r_L2_cocuk_odasi_2, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed storage: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_026, f_L2_027, f_L2_035, f_L2_047

### Mutfak (r_L2_mutfak_2, kitchen): completed (nothing missing: the drawn groups are complete)

- 1 wall cabinet run(s) over the drawn counter
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_029, f_L2_030, f_L2_056, f_L2_062, f_L2_067

### Salon (r_L2_salon, living): completed (nothing to add)

- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed living_storage: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_004, f_L2_023, f_L2_033, f_L2_036, f_L2_041, f_L2_042

### Depo (r_L2_depo, storage): skipped (room type storage: no furniture types to complete)

No change, no addition.

### Antre (r_L2_antre, hall): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_001, f_L2_039, f_L2_064, f_L2_069

### Banyo (r_L2_banyo, bathroom): completed (nothing fits: bathroom_set: no candidate position fits the room)

- not placed bathroom_set: no free place passed the placer checks (no candidate position fits the room)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_006, f_L2_007, f_L2_068

### Antre (r_L2_antre_2, hall): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_057

### Eb.yatak Odası (r_L2_eb_yatak_odasi, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_011, f_L2_020, f_L2_021, f_L2_022, f_L2_049, f_L2_061

### Banyo (r_L2_banyo_2, bathroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_002, f_L2_003, f_L2_005, f_L2_013, f_L2_014, f_L2_015, f_L2_070

### Eb.yatak Odası (r_L2_eb_yatak_odasi_2, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L2_017, f_L2_018, f_L2_019, f_L2_034, f_L2_048, f_L2_058, f_L2_059

### Hidrolik Asansör 4 Kişiliktir (r_L2_hidrolik_asansor_4_kisiliktir, shaft): skipped (shaft room: never furnished by AI)

No change, no addition.

### Çocuk Odası (r_L3_cocuk_odasi, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_021, f_L3_022, f_L3_033, f_L3_040

### Mutfak (r_L3_mutfak, kitchen): completed

- added f_L3_072: fridge 0.60 x 0.65 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_004, f_L3_012, f_L3_058, f_L3_060, f_L3_061

### Çocuk Odası (r_L3_cocuk_odasi_2, bedroom): completed (nothing to add)

- not placed sleeping_double: no free place passed the placer checks (no candidate position fits the room)
- not placed work: no free place passed the placer checks (no place passes the checks)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_019, f_L3_020, f_L3_032, f_L3_041

### Mutfak (r_L3_mutfak_2, kitchen): completed (nothing missing: the drawn groups are complete)

- 1 wall cabinet run(s) over the drawn counter
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_024, f_L3_025, f_L3_049, f_L3_055, f_L3_059

### Salon (r_L3_salon, living): completed (nothing to add)

- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- not placed seating: no free place passed the placer checks (no candidate position fits the room)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_005, f_L3_018, f_L3_026, f_L3_031, f_L3_038, f_L3_039

### Hol (r_L3_hol, hall): completed

- added f_L3_074: shoe_cabinet 0.60 x 0.25 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_002

### Banyo (r_L3_banyo, bathroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_009, f_L3_029, f_L3_030

### Hol (r_L3_hol_2, hall): completed

- added f_L3_075: shoe_cabinet 0.60 x 0.25 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_003, f_L3_010

### Eb.yatak Odası (r_L3_eb_yatak_odasi, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_013, f_L3_014, f_L3_027, f_L3_043, f_L3_054, f_L3_063, f_L3_064

### Eb.yatak Odası (r_L3_eb_yatak_odasi_2, bedroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_015, f_L3_016, f_L3_017, f_L3_028, f_L3_042, f_L3_050, f_L3_051

### Merdiven (r_L3_oda, stair): skipped (stair room: never furnished by AI)

No change, no addition.

### Banyo (r_L3_banyo_2, bathroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L3_006, f_L3_045, f_L3_052

### Yatak Odası (r_L4_yatak_odasi, bedroom): completed (nothing to add)

- not placed storage: no free place passed the placer checks (no candidate position fits the room)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L4_008, f_L4_012, f_L4_013, f_L4_022, f_L4_024, f_L4_026, f_L4_029

### Yatak Odası (r_L4_yatak_odasi_2, bedroom): completed (nothing fits: storage: no candidate position fits the room)

- not placed storage: no free place passed the placer checks (no candidate position fits the room)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L4_010, f_L4_011, f_L4_015, f_L4_023, f_L4_025, f_L4_028

### Hol (r_L4_oda, hall): completed

- added f_L4_035: shoe_cabinet 0.60 x 0.25 (confidence -, rule)
- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L4_007, f_L4_027

### Hol (r_L4_oda_2, hall): completed (no groups for this room (hall 4.9 m²: nothing))

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L4_002

### Banyo (r_L4_banyo, bathroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L4_003, f_L4_005, f_L4_018, f_L4_021, f_L4_031

### Banyo (r_L4_banyo_2, bathroom): completed (nothing missing: the drawn groups are complete)

- drawn pieces that already fail a placer check as drawn (kept, never moved): f_L4_006, f_L4_017, f_L4_030

### Merdiven (r_L4_oda_3, stair): skipped (stair room: never furnished by AI)

No change, no addition.

## Exterior views

9 of 9 exterior view(s) of variant `base` rendered.

- contact sheet of `base`: [contact_exterior_base.jpg](contact_exterior_base.jpg)

Gate for the exterior polish: **not_validated** (exterior views stay the Cycles render): gate/gate_calibration.json missing: gate calibrate did not run or failed.

Views:

| view | kind | sides | region | final | roof | facade counts (advisory) | review |
|---|---|---|---|---|---|---|---|
| ext_1 | corner | left, front | - | cycles (gate_validation) | - | - | no |
| ext_2 | corner | right, front | - | cycles (gate_validation) | - | - | no |
| ext_3 | corner | right, back | - | cycles (gate_validation) | - | - | no |
| ext_4 | corner | left, back | - | cycles (gate_validation) | - | - | no |
| ext_5 | aerial | left, back | - | cycles (gate_validation) | - | - | no |
| ext_6 | elevation | east | r2 | cycles (gate_validation) | - | - | yes |
| ext_7 | elevation | west | r2 | cycles (gate_validation) | - | - | yes |
| ext_8 | elevation | south | r2 | cycles (gate_validation) | - | - | no |
| ext_9 | elevation | north | r2 | cycles (gate_validation) | - | - | yes |

Outside looks (documents > brief > style > fallback; assumed ones are also listed under Assumed values):

| slot | material | colour | source | assumed | reason |
|---|---|---|---|---|---|
| facade | render | off white | fallback | yes | facade scheme (modern): render in off white (no drawing, brief or style names the facade) |
| roof | standing_seam | - | inferred | yes | roof.covering_default: standing_seam inferred (roof inference: no drawing, brief or style names the roof covering) |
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
| real13.dwg | metric | dxf |

## Recognition (AI typing and raster labels)

Furniture type methods: ai_two_pass 22, block_name 25, group_member 4, level 5, name_text 1, rule 14, same_block 1. Recognition questions: 229; answer files: answers_glm-4.6v-flash.json, answers_qwen3-vl-8b.json. A type counts only when both passes agree and the drawn footprint fits the type's size range; otherwise the piece stays `unknown` and `unverified` with both answers, unless code types it afterwards (a twin, a group member, the size inference: the `agreed` column names the method).

AI-typed pieces:

| piece | room | type | agreed | status | built | answers |
|---|---|---|---|---|---|---|
| f_L0_015 | r_L0_banyo_2 | washbasin | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: washbasin, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: washbasin 0.90 |
| f_L0_029 | r_L0_mutfak_2 | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front left 0.90 |
| f_L0_030 | r_L0_mutfak_2 | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front left 1.00 |
| f_L0_031 | r_L0_mutfak | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front left 0.90 |
| f_L0_032 | r_L0_mutfak | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front top 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front right 1.00 |
| f_L0_062 | r_L0_mutfak_2 | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front bottom 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front bottom 0.90 |
| f_L1_015 | r_L1_banyo_2 | washbasin | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: washbasin, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: washbasin 0.90 |
| f_L1_029 | r_L1_mutfak_2 | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front left 0.90 |
| f_L1_030 | r_L1_mutfak_2 | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front left 1.00 |
| f_L1_031 | r_L1_mutfak | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front right 0.90 |
| f_L1_032 | r_L1_mutfak | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front top 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front right 1.00 |
| f_L1_062 | r_L1_mutfak_2 | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front bottom 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front bottom 0.90 |
| f_L2_015 | r_L2_banyo_2 | washbasin | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: washbasin, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: washbasin 0.90 |
| f_L2_029 | r_L2_mutfak_2 | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front left 0.90 |
| f_L2_030 | r_L2_mutfak_2 | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front left 1.00 |
| f_L2_031 | r_L2_mutfak | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front right 0.90 |
| f_L2_032 | r_L2_mutfak | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front top 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front right 1.00 |
| f_L2_062 | r_L2_mutfak_2 | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front bottom 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front bottom 0.90 |
| f_L3_024 | r_L3_mutfak_2 | kitchen_counter | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: kitchen_counter, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: kitchen_counter, front left 0.90 |
| f_L3_025 | r_L3_mutfak_2 | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front left 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front left 1.00 |
| f_L3_055 | r_L3_mutfak_2 | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front bottom 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front bottom 0.90 |
| f_L3_060 | r_L3_mutfak | stove | yes | verified | yes | pass 1 Qwen/Qwen3-VL-8B-Instruct: stove, front top 0.95; pass 2 zai-org/GLM-4.6V-Flash: stove, front right 1.00 |

## Site

The plot, paving, grass, parking and boundary walls marked built are built in the 3D scene and show in the exterior views; an area that is only a label (not built) is recorded, not built.

| id | what | detail |
|---|---|---|
| sa_L0_giris_sacagi | area 'GİRİŞ SAÇAĞI' (other) | label size -, measured - (-), built as the outdoor space os_L0_giris_sacagi (inferred) |
| sa_L0_gezilemeyen_teras | area 'GEZİLEMEYEN TERAS' (terrace) | label size -, measured - (-), built as the outdoor space os_L0_gezilemeyen_teras (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon (inferred) |
| sa_L0_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L0_balkon_2 (inferred) |
| sa_L1_giris_sacagi | area 'GİRİŞ SAÇAĞI' (other) | label size -, measured - (-), no closed outline, recorded only (not built) |
| sa_L1_gezilemeyen_teras | area 'GEZİLEMEYEN TERAS' (terrace) | label size -, measured - (-), no closed outline, recorded only (not built) |
| sa_L1_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L1_balkon (inferred) |
| sa_L1_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L1_balkon_2 (inferred) |
| sa_L2_giris_sacagi | area 'GİRİŞ SAÇAĞI' (other) | label size -, measured - (-), no closed outline, recorded only (not built) |
| sa_L2_gezilemeyen_teras | area 'GEZİLEMEYEN TERAS' (terrace) | label size -, measured - (-), no closed outline, recorded only (not built) |
| sa_L2_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L2_balkon (inferred) |
| sa_L2_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L2_balkon_2 (inferred) |
| sa_L3_giris_sacagi | area 'GİRİŞ SAÇAĞI' (other) | label size -, measured - (-), no closed outline, recorded only (not built) |
| sa_L3_gezilemeyen_teras | area 'GEZİLEMEYEN TERAS' (terrace) | label size -, measured - (-), no closed outline, recorded only (not built) |
| sa_L3_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L3_balkon (inferred) |
| sa_L3_balkon | area 'BALKON' (other) | label size -, measured - (-), built as the outdoor space os_L3_balkon_2 (inferred) |
| sa_L4_giris_sacagi | area 'GİRİŞ SAÇAĞI' (other) | label size -, measured - (-), no closed outline, recorded only (not built) |
| sa_L4_ortak_teras | area 'ORTAK TERAS' (terrace) | label size -, measured - (-), built as the outdoor space os_L4_ortak_teras (inferred) |
| sa_L4_gezilemeyen_teras | area 'GEZİLEMEYEN TERAS' (terrace) | label size -, measured - (-), no closed outline, recorded only (not built) |
| sa_L4_teras | area 'TERAS' (terrace) | label size -, measured - (-), built as the outdoor space os_L4_teras (inferred) |
| sa_L4_teras | area 'TERAS' (terrace) | label size -, measured - (-), built as the outdoor space os_L4_teras_2 (inferred) |
| - | decor | other x 48 |

## Separators

Virtual lines that split an open-plan face where two room names share it (no geometry is built; the pipeline's report.md lists the candidates it dropped):

| id | level | length | status | reason |
|---|---|---|---|---|
| o_L0_004 | L0 | 0,83 m | verified | virtual separator (end-to-nearest, 0.83 m): two room names shared one face |
| o_L1_004 | L1 | 0,83 m | unverified | virtual separator (end-to-nearest, 0.83 m): two room names shared one face |
| o_L2_004 | L2 | 0,83 m | unverified | virtual separator (end-to-nearest, 0.83 m): two room names shared one face |
| o_r_L-1_merdiven_hall | L-1 | 1,20 m | verified | virtual separator (1.20 m): the stair core's stair and the shared hall in front of it, open (no wall drawn) |
| o_r_L3_oda_hall | L3 | 3,64 m | verified | virtual separator (3.64 m): the stair core's stair and the shared hall in front of it, open (no wall drawn) |
| o_r_L4_oda_3_hall | L4 | 3,67 m | verified | virtual separator (3.67 m): the stair core's stair and the shared hall in front of it, open (no wall drawn) |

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
- L-3: ceiling height 2,30 m (assumed_default)
- L-2: ceiling height 2,30 m (assumed_default)
- L-1: ceiling height 2,80 m (assumed_default)
- L0: ceiling height 2,50 m (assumed_default)
- L1: ceiling height 2,50 m (assumed_default)
- L2: ceiling height 2,50 m (assumed_default)
- L3: ceiling height 2,50 m (assumed_default)
- L4: ceiling height 2,70 m (assumed_default)
- door height 2,10 m: 7 opening(s) (o_L-3_001, d_L-1_001, o_L1_004, o_L2_004, d_L3_001, win_L3_003 ...)
- door height 2,40 m: 8 opening(s) (win_L0_013, win_L0_014, win_L1_013, win_L1_014, win_L2_013, win_L2_014 ...)
- door position -: 5 opening(s) (d_L0_003, d_L1_003, d_L2_003, d_L3_004, d_L4_002)
- door sill height 0,00 m: 2 opening(s) (o_L1_004, o_L2_004)
- door sill height -: 20 opening(s) (o_L-3_001, win_L0_006, win_L0_011, win_L0_013, win_L0_014, win_L1_006 ...)
- opening height 2,10 m: 2 opening(s) (o_L-1_f1_1, o_L-1_f1_2)
- opening width 0,90 m: 2 opening(s) (o_L-1_f1_1, o_L-1_f1_2)
- window height 1,20 m: 11 opening(s) (win_L-3_001, win_L-2_001, o_L0_001, win_L0_007, o_L1_001, win_L1_007 ...)
- window height 2,29 m: 1 opening(s) (o_L-1_s1)
- window height 2,39 m: 1 opening(s) (o_L-1_s6)
- window height 2,50 m: 4 opening(s) (o_L-1_s2, o_L-1_s3, o_L-1_s4, o_L-1_s5)
- window sill height 0,00 m: 4 opening(s) (o_L-1_s2, o_L-1_s3, o_L-1_s4, o_L-1_s5)
- window sill height 0,11 m: 1 opening(s) (o_L-1_s6)
- window sill height 0,20 m: 1 opening(s) (o_L-1_s1)
- window sill height 0,90 m: 20 opening(s) (win_L-3_001, win_L-2_001, win_L0_001, win_L0_002, win_L0_007, win_L1_001 ...)
- f_L-3_004 (stair): void assumed (the treads are numbered 1-15 (15 numbers): 2 straight arm(s) of 5, 6 numbered treads (6, 6 riser lines), a U turn with 4 winder(s); it rises from 1 to 15 (drawn))
- f_L-2_008 (stair): void assumed (the treads are numbered 1-15 (15 numbers): 2 straight arm(s) of 5, 6 numbered treads (6, 6 riser lines), a U turn with 4 winder(s); it rises from 1 to 15 (drawn))
- f_L-2_009 (stair): void assumed (the treads are numbered 1-14 (14 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 8 winder(s); it rises from 1 to 14 (drawn))
- f_L-1_001 (stair): void assumed (the treads are numbered 1-18 (18 numbers): 4 straight arm(s) of 3, 3, 6, 3 numbered treads (3, 4, 6, 3 riser lines), 3 turns with 3 winder(s); it rises from 1 to 18 (drawn))
- f_L-1_002 (stair): void assumed (the treads are numbered 1-15 (15 numbers): 2 straight arm(s) of 5, 6 numbered treads (6, 6 riser lines), a U turn with 4 winder(s); it rises from 1 to 15 (drawn))
- f_L0_001 (stair): void assumed (no UP arrow, break line or riser text drawn: the numbered treads give the rise direction and flight order; adjusted by the numbered treads: the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn))
- f_L1_001 (stair): void assumed (no UP arrow, break line or riser text drawn: the numbered treads give the rise direction and flight order; adjusted by the numbered treads: the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn))
- f_L2_001 (stair): void assumed (no UP arrow, break line or riser text drawn: the numbered treads give the rise direction and flight order; adjusted by the numbered treads: the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn))
- f_L3_001 (stair): void assumed (no UP arrow, break line or riser text drawn: the numbered treads give the rise direction and flight order; adjusted by the numbered treads: the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn))
- f_L3_002 (stair): void assumed (no UP arrow, break line or riser text drawn: the numbered treads give the rise direction and flight order; adjusted by the numbered treads: the stair rule read 1 flight(s) of 9 line(s), risers of 0.33 m over a 3.0 m storey; the treads are numbered 1-15: the treads are numbered 1-15 (15 numbers): 2 straight arm(s) of 12, 3 numbered treads (12, 3 riser lines), a L turn with 0 winder(s); it rises from 1 to 15 (drawn))
- f_L3_010 (stair): void assumed (the treads are numbered 1-15 (15 numbers): 2 straight arm(s) of 3, 6 numbered treads (4, 6 riser lines), a U turn with 6 winder(s); it rises from 1 to 15 (drawn))
- f_L4_001 (stair): void assumed (no UP arrow, break line or riser text drawn: the numbered treads give the rise direction and flight order; adjusted by the numbered treads: the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn))
- f_L4_002 (stair): direction, turn, void assumed (no UP arrow, break line or riser text drawn: rise direction and flight order are assumed)
- f_L4_007 (stair): void assumed (the treads are numbered 1-15 (15 numbers): 2 straight arm(s) of 3, 4 numbered treads (4, 4 riser lines), a U turn with 8 winder(s); it rises from 1 to 15 (drawn))
- L4 floor to floor: 3,00 m (assumed; the section's storey marks disagree with the plans' titles: 3.00 m (above the ceiling and slab: an assumed plenum))
- sl_L-3 thickness: 0,20 m (assumed_default)
- sl_L-2 thickness: 0,20 m (assumed_default)
- sl_L-1 thickness: 0,20 m (assumed_default)
- sl_L0 thickness: 0,20 m (assumed_default)
- sl_L1 thickness: 0,20 m (assumed_default)
- sl_L2 thickness: 0,20 m (assumed_default)
- sl_L3 thickness: 0,20 m (assumed_default)
- sl_L4 thickness: 0,20 m (assumed_default)
- roof: the vault's place along its span (the chord's centre on the footprint's centre) assumed
- roof: no north is drawn: the plan's up is read as north for the compass sides of the elevations (the facade axis that confirms the vault's span) assumed
- roof: covering (standing_seam: the vault's covering when no drawing names one) assumed
- roof: outline (the outer walls + overhang) assumed
- roof covering: not drawn (the outside look decides, see below)
- site ground: flat at 0.00 m (no ground level drawn)
- outside look facade: render in off white (fallback: facade scheme (modern): render in off white (no drawing, brief or style names the facade))
- outside look roof: standing_seam (inferred: roof.covering_default: standing_seam inferred (roof inference: no drawing, brief or style names the roof covering))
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
| area_light | 1 | r_L-1_dukkan: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-1_dukkan |
| area_light | 1 | r_L-1_hidrolik_asansor_4_kisiliktir: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L-1_hidrolik_asansor_4_kisiliktir |
| area_light | 1 | r_L-1_merdiven: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-1_merdiven |
| area_light | 1 | r_L-1_merdiven_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L-1_merdiven_2 |
| area_light | 1 | r_L-1_merdiven_hall: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-1_merdiven_hall |
| area_light | 1 | r_L-2_asansor_boslugu: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L-2_asansor_boslugu |
| area_light | 1 | r_L-2_asansor_makina_hidrolik: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L-2_asansor_makina_hidrolik |
| area_light | 1 | r_L-2_depo: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-2_depo |
| area_light | 1 | r_L-2_hidrafor: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-2_hidrafor |
| area_light | 1 | r_L-2_merdiven: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L-2_merdiven |
| area_light | 1 | r_L-2_oda: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-2_oda |
| area_light | 1 | r_L-2_oda_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L-2_oda_2 |
| area_light | 1 | r_L-2_su_deposu: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-2_su_deposu |
| area_light | 1 | r_L-3_asansor_boslugu: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L-3_asansor_boslugu |
| area_light | 1 | r_L-3_depo: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L-3_depo |
| area_light | 1 | r_L0_a3: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L0_a3 |
| area_light | 1 | r_L0_antre: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_antre |
| area_light | 1 | r_L0_antre_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_antre_2 |
| area_light | 1 | r_L0_banyo: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_banyo |
| area_light | 1 | r_L0_depo: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L0_depo |
| area_light | 1 | r_L0_merdiven: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L0_merdiven |
| area_light | 1 | r_L0_merdiven_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L0_merdiven_2 |
| area_light | 1 | r_L1_a3: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L1_a3 |
| area_light | 1 | r_L1_antre: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_antre |
| area_light | 1 | r_L1_antre_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_antre_2 |
| area_light | 1 | r_L1_banyo: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_banyo |
| area_light | 1 | r_L1_depo: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L1_depo |
| area_light | 1 | r_L1_oda: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L1_oda |
| area_light | 1 | r_L1_oda_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L1_oda_2 |
| area_light | 1 | r_L2_a3: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L2_a3 |
| area_light | 1 | r_L2_antre: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_antre |
| area_light | 1 | r_L2_antre_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_antre_2 |
| area_light | 1 | r_L2_banyo: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_banyo |
| area_light | 1 | r_L2_depo: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L2_depo |
| area_light | 1 | r_L2_merdiven: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L2_merdiven |
| area_light | 1 | r_L2_merdiven_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L2_merdiven_2 |
| area_light | 1 | r_L3_a1: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L3_a1 |
| area_light | 1 | r_L3_banyo: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_banyo |
| area_light | 1 | r_L3_hidrolik_asansor_4_kisiliktir: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L3_hidrolik_asansor_4_kisiliktir |
| area_light | 1 | r_L3_hol: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_hol |
| area_light | 1 | r_L3_hol_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_hol_2 |
| area_light | 1 | r_L3_merdiven: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L3_merdiven |
| area_light | 1 | r_L3_merdiven_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L3_merdiven_2 |
| area_light | 1 | r_L3_oda: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_oda |
| area_light | 1 | r_L3_oda_hall: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L3_oda_hall |
| area_light | 1 | r_L4_banyo: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L4_banyo |
| area_light | 1 | r_L4_banyo_2: room has no window; the room's light rig (2 fixtures) carries the light instead of the invisible ceiling light | rig_r_L4_banyo_2 |
| area_light | 1 | r_L4_merdiven: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L4_merdiven |
| area_light | 1 | r_L4_merdiven_2: room has no window; soft ceiling light added (lighting mood, invisible to the camera) | light_r_L4_merdiven_2 |
| area_light | 1 | r_L4_oda: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L4_oda |
| area_light | 1 | r_L4_oda_2: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L4_oda_2 |
| area_light | 1 | r_L4_oda_3_hall: room has no window; the room's light rig (1 fixtures) carries the light instead of the invisible ceiling light | rig_r_L4_oda_3_hall |
| azimuth_deg | 1 | no north arrow: the sun 45 degrees off the main (+y) facade, so the views of it show light and shadows (docs/milestone11.md §4.1 X7; was 210) | sun |
| balustrade | 10 | one continuous balustrade per open side with newels at its turns (not drawn: assumed; modern: plate structure, glass panels under a steel handrail, steel strings (glass channel language of the house)) | furn_f_L-3_004, furn_f_L-2_008, furn_f_L-2_009 |
| bath_details | 11 | the bathroom details of the piece (UL114, UL123, UL124: LED strips, a flush plate, towels and toiletries, shower fittings) inside its own box, one mesh | furn_f_L-2_006, furn_f_L0_003, furn_f_L0_006 |
| bath_items | 14 | the floating vanity's styling (UL114 B3, UL123 B19): part of its one mesh | furn_f_L-2_007, furn_f_L0_002, furn_f_L0_007 |
| bed_front | 8 | a planting bed along the house's facade, 0.8 m deep, clear of its doors, light wells and paved strips (UL248, UL249; inferred) | landscape_bed_facade_11_1, landscape_bed_facade_14_1, landscape_bed_facade_18_1 |
| bed_planted | 1 | a bank of the terrain 14.5 m² rising 0.86 m at up to 1:1.3 (steeper than 1:4): a slope between levels, not a walking surface, never paved: a planted bank: ground cover, ornamental grasses and accent shrubs in a gravel bed (UL248, UL249; inferred) | landscape_bank_1 |
| boulder | 1 | an accent boulder half buried in the planted bank bank_1 (UL248, UL249; inferred) | landscape_boulder_bank_1_1 |
| boundary | 1 | no site plan: a low hedge on the inferred plot boundary (inferred) | site |
| canopy:o_L-1_m1 | 1 | no canopy over o_L-1_m1: the roof of os_L0_giris_sacagi (GİRİŞ SAÇAĞI) covers the door already (round S7) | facade |
| ceiling_height | 8 | building JSON: assumed_default | level_L-3, level_L-2, level_L-1 |
| center_shift | 1 | opening centre 3 mm off the centre line of w_L3_036; projected onto it | win_L3_005 |
| center_shift | 1 | opening centre 9 mm off the centre line of w_L3_037; projected onto it | o_L3_001 |
| center_shift | 1 | opening centre 9 mm off the centre line of w_L4_048; projected onto it | d_L4_006 |
| chimney | 1 | chimney of the drawn flue (text MTEXT:9C8A8D ('ASMA BACA': flue)); top 14.20 m: 0.6 m over the roof within 3 m (its highest point there 13.45 m) and 0.9 m over where it leaves the roof (13.26 m), the 3-2-10 rule of thumb | chimney_1 |
| chimney | 1 | chimney of the drawn flue (text MTEXT:9C8A8E ('ASMA BACA': flue)); top 14.00 m: 0.6 m over the roof within 3 m (its highest point there 13.39 m) and 0.9 m over where it leaves the roof (12.92 m), the 3-2-10 rule of thumb | chimney_2 |
| climate | 1 | the drawing's language (tr): the climate most of its houses stand in (a guess) (inferred; the species of trees and hedges follow it): antre, banyo, cocuk, giris, merdiven, mutfak, otopark, yatak | site |
| context | 1 | no context drawn: 243 trees of the mediterranean climate (stone_pine 79, olive 70, cypress 51, plane 43; species inferred) in groups around the site, 76-503 m from the building's centre (the exterior cameras stand within 76 m), with open fields between them so the horizon stays in view (inferred context); far tree line 458 m out (6 x the cameras' 76 m, inside 90% of the haze reach), trees 12-20 m (never under the old 12-20 m, never over 30 m; at least 1.4 deg tall from the centre where the cap allows: they break the horizon line) | site |
| cut_through | 1 | the wall overlaps w_L0_005 at its opening win_L0_001: cut through both (a facade line drawn over a thicker wall) | w_L0_003 |
| cut_through | 1 | the wall overlaps w_L0_005 at its opening win_L0_002: cut through both (a facade line drawn over a thicker wall) | w_L0_004 |
| cut_through | 1 | the wall overlaps w_L1_005 at its opening win_L1_001: cut through both (a facade line drawn over a thicker wall) | w_L1_003 |
| cut_through | 1 | the wall overlaps w_L1_005 at its opening win_L1_002: cut through both (a facade line drawn over a thicker wall) | w_L1_004 |
| cut_through | 1 | the wall overlaps w_L2_005 at its opening win_L2_001: cut through both (a facade line drawn over a thicker wall) | w_L2_003 |
| cut_through | 1 | the wall overlaps w_L2_005 at its opening win_L2_002: cut through both (a facade line drawn over a thicker wall) | w_L2_004 |
| cut_through | 1 | the wall overlaps w_L3_005 at its opening win_L3_001: cut through both (a facade line drawn over a thicker wall) | w_L3_003 |
| cut_through | 1 | the wall overlaps w_L3_005 at its opening win_L3_002: cut through both (a facade line drawn over a thicker wall) | w_L3_004 |
| cut_through | 1 | the wall overlaps w_L3_019 at its opening d_L3_004: cut through both (a facade line drawn over a thicker wall) | w_L3_020 |
| cut_through | 1 | the wall overlaps w_L3_037 at its opening o_L3_001: cut through both (a facade line drawn over a thicker wall) | w_L3_040 |
| cut_through | 1 | the wall overlaps w_L4_010 at its opening win_L4_001: cut through both (a facade line drawn over a thicker wall) | w_L4_005 |
| cut_through | 1 | the wall overlaps w_L4_019 at its opening d_L4_002: cut through both (a facade line drawn over a thicker wall) | w_L4_018 |
| cut_through | 1 | the wall overlaps w_L4_047 at its opening o_L4_001: cut through both (a facade line drawn over a thicker wall) | w_L4_048 |
| door | 1 | style profile exterior.door (assumed) | exterior |
| door_frame | 38 | every door is framed (UL122): the model's own frame; architrave on the indoor face(s) [-1, 1] | d_L-2_001, o_L-1_a2, d_L0_001 |
| door_frame | 7 | every door is framed (UL122): the model's own frame; architrave on the indoor face(s) [1] | win_L0_011, win_L1_011, win_L2_011 |
| door_handles | 3 | design detail of the documented entrance door (black handles on both faces and 3 hinges); not in the documents | o_L-1_m1_handle, d_L3_005_handle, d_L3_008_handle |
| door_handles | 2 | design detail of the documented flush door (black handles on both faces and 3 hinges); not in the documents | o_L-3_001_handle, d_L4_002_handle |
| door_handles | 16 | design detail of the documented glazed door (black handles on both faces and 3 hinges); not in the documents | d_L0_012_handle, d_L0_013_handle, win_L0_013_handle |
| door_handles | 17 | design detail of the documented sliding door (black rail and handle); not in the documents | d_L-1_001_handle, d_L0_004_handle, d_L0_005_handle |
| door_product | 1 | design detail of the documented door (the style family's door: door entrance (drawn operation sliding; the architect's entrance door (flat_entrance (UL316)); an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | d_L3_008 |
| door_product | 1 | design detail of the documented door (the style family's door: door entrance (drawn operation swing; the architect's entrance door (architect D5); an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | o_L-1_m1 |
| door_product | 1 | design detail of the documented door (the style family's door: door entrance (drawn operation swing; the architect's entrance door (flat_entrance (UL316)); an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | d_L3_005 |
| door_product | 1 | design detail of the documented door (the style family's door: door flush (drawn operation swing, assumed; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | d_L4_002 |
| door_product | 1 | design detail of the documented door (the style family's door: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | o_L-3_001 |
| door_product | 16 | design detail of the documented door (the style family's door: door glazed (drawn operation swing; a door into the living rooms: a glazed leaf brings daylight into the hall; an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light); not in the documents | d_L0_012, d_L0_013, win_L0_013 |
| door_side | 12 | sliding door: rooms on both sides or none and no swing_side; hung on the wall's right face | d_L-1_001, d_L0_005, d_L0_006 |
| door_size | 1 | D5 door sizes by role and family (wet door, modern style): the nearest door set width 1.00 m (drawn 1.06 m: no product size) | d_L4_005 |
| end_wall:vault_end_1 | 1 | the vault's end is closed by a wall 0.20 m thick from the storey's floor to the roof's underside, where no drawn wall of the storey stands along it (inferred: the drawings show the roof's profile, not the wall under it) | roof |
| end_wall:vault_end_2 | 1 | the vault's end is closed by a wall 0.20 m thick from the storey's floor to the roof's underside, where no drawn wall of the storey stands along it (inferred: the drawings show the roof's profile, not the wall under it) | roof |
| end_wall:vault_end_3 | 1 | the vault's end is closed by a wall 0.20 m thick from the storey's floor to the roof's underside, where no drawn wall of the storey stands along it (inferred: the drawings show the roof's profile, not the wall under it) | roof |
| end_wall:vault_end_4 | 1 | the vault's end is closed by a wall 0.20 m thick from the storey's floor to the roof's underside, where no drawn wall of the storey stands along it (inferred: the drawings show the roof's profile, not the wall under it) | roof |
| end_wall:vault_end_5 | 1 | the vault's end is closed by a wall 0.20 m thick from the storey's floor to the roof's underside, where no drawn wall of the storey stands along it (inferred: the drawings show the roof's profile, not the wall under it) | roof |
| end_wall:vault_end_6 | 1 | the vault's end is closed by a wall 0.20 m thick from the storey's floor to the roof's underside, where no drawn wall of the storey stands along it (inferred: the drawings show the roof's profile, not the wall under it) | roof |
| end_wall:vault_end_7 | 1 | the vault's end is closed by a wall 0.20 m thick from the storey's floor to the roof's underside, where no drawn wall of the storey stands along it (inferred: the drawings show the roof's profile, not the wall under it) | roof |
| end_wall:vault_end_8 | 1 | the vault's end is closed by a wall 0.20 m thick from the storey's floor to the roof's underside, where no drawn wall of the storey stands along it (inferred: the drawings show the roof's profile, not the wall under it) | roof |
| end_wall_skipped:springing_edge_1 | 1 | an end wall piece of 5.48 m is not built: a springing line whose skin edge stands on the floor (-0.226 m over it, at most 0.02 m): the roof meets the floor there | roof |
| end_wall_skipped:springing_edge_2 | 1 | an end wall piece of 5.82 m is not built: a springing line whose skin edge stands on the floor (-0.226 m over it, at most 0.02 m): the roof meets the floor there | roof |
| exposed_slab_roof | 1 | the part of slab sl_L0 no storey above stands on (1.5 m2 over L-1, 3.3 m of free edge): a flat roof, not drawn; the style's flat covering with a 0.30 m parapet on the free edges (looks round L4) | sl_L0_roof1 |
| fabric | 8 | style profile has no textiles slot; default fabric for sofas and chairs | furniture, furniture, furniture |
| facade | 1 | facade scheme (modern): render in off white (no drawing, brief or style names the facade) | exterior |
| facade_scheme | 1 | facade scheme (modern): stone_wall_ledgestone on L-1 (not drawn): the street storey and the storeys below take the base cladding (drawn as a basement level) | L-1 |
| facade_scheme | 1 | facade scheme (modern): stone_wall_ledgestone on L-2 (not drawn): the street storey and the storeys below take the base cladding (drawn as a basement level) | L-2 |
| facade_scheme | 1 | facade scheme (modern): stone_wall_ledgestone on L-3 (not drawn): the street storey and the storeys below take the base cladding (drawn as a basement level) | L-3 |
| facade_scheme | 1 | facade scheme (modern): wood_cladding framing the main entrance o_L-1_m1 (3.5 m wide; not drawn) | w_L-1_004 |
| facade_scheme | 1 | facade scheme (modern): wood_cladding on the top storey L4 over the rendered floors below (not drawn); the top storey L4 is its own volume (against L3, the storey below: overlap 44%, widest set-back 4.69 m; it repeats no storey below): wood_cladding | L4 |
| fascia_material | 1 | pitched roof: the eaves and verge edges are a fascia board in the gutter's aluminium_anthracite (not drawn; the roof covering stretched over a 0.2 m edge read as a paper-thin sheet) | roof |
| feature_wall | 1 | fluted panel 1.76 m wide on accent wall of r_L0_eb_yatak_odasi: the longest wall without a window (3.55 m along the room); the room's scheme panel:pale dusty blue (assumed: the modern style's accent colour pale dusty blue (the brief names no accent wall)): the room's scheme panel:pale dusty blue: the modern family's fluted panel (UL106) | feature_wall_r_L0_eb_yatak_odasi |
| feature_wall | 1 | fluted panel 3.08 m wide on accent wall of r_L1_eb_yatak_odasi_2: the longest wall without a window (3.48 m along the room); the room's scheme panel:pale muted sage (assumed: the modern style's accent colour pale dusty blue (the brief names no accent wall)): the room's scheme panel:pale muted sage: the modern family's fluted panel (UL106) | feature_wall_r_L1_eb_yatak_odasi_2 |
| feature_wall | 1 | headboard panel 1.76 m wide on accent wall of r_L1_eb_yatak_odasi: the longest wall without a window (3.55 m along the room) (the room's scheme limewash:pale taupe: a limewash texture all round (R34)): the room's scheme limewash:pale taupe: a timber headboard panel wider than the bed, a ledge on top (R32) | feature_wall_r_L1_eb_yatak_odasi |
| feature_wall | 1 | headboard panel 2.70 m wide on accent wall of r_L0_eb_yatak_odasi_2: the longest wall without a window (3.48 m along the room) (the room's scheme limewash:warm greige: a limewash texture all round (R34)): the room's scheme limewash:warm greige: a timber headboard panel wider than the bed, a ledge on top (R32) | feature_wall_r_L0_eb_yatak_odasi_2 |
| feature_wall | 1 | headboard panel 2.70 m wide on accent wall of r_L2_eb_yatak_odasi_2: the longest wall without a window (3.48 m along the room) (the room's scheme limewash:muted camel: a limewash texture all round (R34)): the room's scheme limewash:muted camel: a timber headboard panel wider than the bed, a ledge on top (R32) | feature_wall_r_L2_eb_yatak_odasi_2 |
| floor | 5 | a common area (shared hall, UL305, UL316): polished light grey marble, a lobby's floor | r_L-1_merdiven_hall_floor, r_L-1_dukkan_floor, r_L3_oda_hall_floor |
| floor | 8 | large glossy porcelain tiles: the modern family's kitchen floor (K11) | r_L0_mutfak_floor, r_L0_mutfak_2_floor, r_L1_mutfak_floor |
| floor_pattern | 26 | assumed: the modern style lays its wood_oak_light floor in herringbone (designer value, UL106) | r_L0_cocuk_odasi_floor, r_L0_cocuk_odasi_2_floor, r_L0_salon_floor |
| forecourt | 1 | no site plan: a 3.0 m paved forecourt from the main entrance o_L-1_m1 to the plot's edge, where the street comes (lesson UL252, inferred) | site |
| garden | 1 | style profile exterior.garden (assumed) | exterior |
| handrail | 10 | design detail on every stair side not against a wall; not in the documents | furn_f_L-3_004, furn_f_L-2_008, furn_f_L-2_009 |
| hedge | 5 | no site plan: a low hedge on the inferred plot boundary (inferred) | boundary_hedge_01, boundary_hedge_02, boundary_hedge_03 |
| height | 13 | door height listed as assumed in the building JSON | o_L-3_001, d_L-1_001, win_L0_013 |
| height | 7 | no height in the JSON; type height for kitchen_counter | furn_f_L0_029, furn_f_L0_031, furn_f_L1_029 |
| height | 5 | no height in the JSON; type height for stove | furn_f_L0_062, furn_f_L1_062, furn_f_L2_062 |
| height | 11 | no height in the JSON; type height for toilet | furn_f_L-2_006, furn_f_L0_003, furn_f_L0_006 |
| height | 14 | no height in the JSON; type height for washbasin | furn_f_L-2_007, furn_f_L0_002, furn_f_L0_007 |
| height | 2 | opening height listed as assumed in the building JSON | o_L-1_f1_1, o_L-1_f1_2 |
| height | 1 | opening height not in the JSON; default | o_L-2_001 |
| height | 17 | window height listed as assumed in the building JSON | win_L-3_001, win_L-2_001, o_L-1_s1 |
| inside_sill | 1 | design detail of the documented window: an inside sill 0.0775 m deep, 0.03 m proud of the wall face, in the trim look; not in the documents | win_L-2_002_inside_sill |
| inside_sill | 2 | design detail of the documented window: an inside sill 0.1225 m deep, 0.03 m proud of the wall face, in the trim look; rooms on both sides or none: the sill on the wall's right face; not in the documents | win_L-3_001_inside_sill, win_L-3_002_inside_sill |
| inside_sill | 1 | design detail of the documented window: an inside sill 0.1475 m deep, 0.03 m proud of the wall face, in the trim look; rooms on both sides or none: the sill on the wall's right face; not in the documents | win_L-2_001_inside_sill |
| inside_sill | 1 | design detail of the documented window: an inside sill 0.1525 m deep, 0.03 m proud of the wall face, in the trim look; not in the documents | win_L4_004_inside_sill |
| kit:guard_glass | 1 | glass guard in front of an opening over a drop with no balcony (not drawn) (inferred) | facade |
| kit:gutter | 1 | gutter along the eaves (a pitched roof is drawn; the gutter is not) (inferred) | facade |
| kit:railing | 1 | guard's metal (rails, posts, bars or a glass channel) in front of an opening over a drop with no balcony (not drawn) (inferred) | facade |
| kit:reveal | 1 | window reveal frame at the outer face (modern family; not drawn) (inferred); finish aluminium_anthracite: window reveal in the style's window frame finish (aluminium_anthracite): the lip of the frame, not a fixed white (looks round L4) | facade |
| kit:wall_light | 1 | wall light beside the entrance door (not drawn) (inferred) | facade |
| lawn_edge | 1 | a clean steel edge where a bed meets the lawn (180 pieces; UL248, UL249; inferred) | landscape_lawn_edges |
| leaf_state | 25 | an outside or terrace door stays closed (an open one reads as a mistake) | d_L0_012, d_L0_013, win_L0_011 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); closed: the wall beside it is too short for its slid leaf | d_L4_005 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L0_depo); ajar at 50 deg, the widest its leaf and swing are free (its leaf would run into the wall of the room it opens into); the side it opens to is assumed (no swing side drawn) | d_L0_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L1_depo); ajar at 50 deg, the widest its leaf and swing are free (its leaf would run into the wall of the room it opens into); the side it opens to is assumed (no swing side drawn) | d_L1_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L2_depo); ajar at 50 deg, the widest its leaf and swing are free (its leaf would run into the wall of the room it opens into); the side it opens to is assumed (no swing side drawn) | d_L2_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (left seen from r_L4_oda); the side it opens to is assumed (no swing side drawn) | win_L4_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (right seen from r_L0_antre_2); ajar at 20 deg, the widest its leaf and swing are free (its leaf would meet the leaf or the doorway of d_L0_007); the side it opens to is assumed (no swing side drawn) | win_L0_006 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (right seen from r_L1_antre_2); ajar at 20 deg, the widest its leaf and swing are free (its leaf would meet the leaf or the doorway of d_L1_007); the side it opens to is assumed (no swing side drawn) | win_L1_006 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (right seen from r_L2_antre_2); ajar at 20 deg, the widest its leaf and swing are free (its leaf would meet the leaf or the doorway of d_L2_007); the side it opens to is assumed (no swing side drawn) | win_L2_006 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); hinged at the jamb by the wall beside it (right seen from r_L3_hol); the side it opens to is assumed (no swing side drawn) | win_L3_008 |
| leaf_state | 1 | every interior door stands open by default (UL127; a bathroom or WC door); slid along its wall face; the side it opens to is assumed (no swing side drawn) | d_L3_012 |
| leaf_state | 1 | every interior door stands open by default (UL127; a storage room's door); closed: the wall beside it is too short for its slid leaf | d_L-1_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; a storage room's door); hinged at the jamb by the wall beside it (left seen from r_L-3_otopark); the side it opens to is assumed (no swing side drawn) | o_L-3_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; a storage room's door); hinged at the jamb by the wall beside it (left seen from r_L3_oda_hall); the side it opens to is assumed (no swing side drawn) | d_L3_006 |
| leaf_state | 1 | every interior door stands open by default (UL127; a storage room's door); hinged at the jamb by the wall beside it (left seen from r_L4_oda_3_hall); the side it opens to is assumed (no swing side drawn) | d_L4_004 |
| leaf_state | 3 | every interior door stands open by default (UL127; a storage room's door); slid along its wall face; the side it opens to is assumed (no swing side drawn) | d_L0_008, d_L1_008, d_L2_008 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L0_cocuk_odasi_2) | d_L0_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L1_cocuk_odasi_2) | d_L1_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L2_cocuk_odasi_2) | d_L2_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L3_cocuk_odasi) | d_L3_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L3_hol_2); the side it opens to is assumed (no swing side drawn) | win_L3_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L4_yatak_odasi) | d_L4_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (left seen from r_L4_yatak_odasi_2) | d_L4_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L-2_oda) | d_L-2_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L0_antre_2); the side it opens to is assumed (no swing side drawn) | d_L0_014 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L1_antre_2); the side it opens to is assumed (no swing side drawn) | d_L1_014 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L2_antre_2); the side it opens to is assumed (no swing side drawn) | d_L2_014 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); hinged at the jamb by the wall beside it (right seen from r_L3_hol); the side it opens to is assumed (no swing side drawn) | win_L3_004 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); slid along its wall face; it opens the other way, into r_L0_antre_2: its leaf cannot open into r_L0_cocuk_odasi (the wall beside it is too short for its slid leaf) | d_L0_004 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); slid along its wall face; it opens the other way, into r_L1_antre_2: its leaf cannot open into r_L1_cocuk_odasi (the wall beside it is too short for its slid leaf) | d_L1_004 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); slid along its wall face; it opens the other way, into r_L2_antre_2: its leaf cannot open into r_L2_cocuk_odasi (the wall beside it is too short for its slid leaf) | d_L2_004 |
| leaf_state | 1 | every interior door stands open by default (UL127; an inside door); slid along its wall face; it opens the other way, into r_L3_hol_2: its swing into r_L3_cocuk_odasi_2 sweeps the fixed equipment there | d_L3_004 |
| leaf_state | 3 | every interior door stands open by default (UL127; an inside door); slid along its wall face; the side it opens to is assumed (no swing side drawn) | d_L0_006, d_L1_006, d_L2_006 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); closed: its slid leaf would hit f_L0_031, f_L0_032 | d_L0_005 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); closed: its slid leaf would hit f_L1_031, f_L1_032 | d_L1_005 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); closed: its slid leaf would hit f_L2_031, f_L2_032 | d_L2_005 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L0_antre); ajar at 15 deg, the widest its leaf and swing are free (its leaf would meet the leaf or the doorway of d_L0_001); the side it opens to is assumed (no swing side drawn) | d_L0_010 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L0_antre_2) | d_L0_007 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L1_antre); ajar at 15 deg, the widest its leaf and swing are free (its leaf would meet the leaf or the doorway of d_L1_001); the side it opens to is assumed (no swing side drawn) | d_L1_010 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L1_antre_2) | d_L1_007 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L2_antre); ajar at 15 deg, the widest its leaf and swing are free (its leaf would meet the leaf or the doorway of d_L2_001); the side it opens to is assumed (no swing side drawn) | d_L2_010 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L2_antre_2) | d_L2_007 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (left seen from r_L3_hol_2); ajar at 15 deg, the widest its leaf and swing are free (its leaf would meet the leaf or the doorway of d_L3_003); the side it opens to is assumed (no swing side drawn) | d_L3_007 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L0_mutfak_2); it opens the other way, into r_L0_antre: its swing into r_L0_mutfak_2 sweeps the fixed equipment there | d_L0_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L0_salon) | d_L0_011 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L1_mutfak_2); it opens the other way, into r_L1_antre: its swing into r_L1_mutfak_2 sweeps the fixed equipment there | d_L1_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L1_salon) | d_L1_011 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L2_mutfak_2); it opens the other way, into r_L2_antre: its swing into r_L2_mutfak_2 sweeps the fixed equipment there | d_L2_001 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L2_salon) | d_L2_011 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L3_hol); it opens the other way, into r_L3_oda_hall: its swing into r_L3_hol sweeps the fixed equipment there | d_L3_005 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L3_mutfak_2); it opens the other way, into r_L3_hol_2: its swing into r_L3_mutfak_2 sweeps the fixed equipment there | d_L3_003 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L3_salon) | d_L3_009 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); slid along its wall face; it opens the other way, into r_L3_hol: its leaf cannot open into r_L3_mutfak (the wall beside it is too short for its slid leaf) | d_L3_002 |
| leaf_state | 1 | every interior door stands open by default (UL127; between day rooms); slid along its wall face; it opens the other way, into r_L3_hol_2: its leaf cannot open into r_L3_oda_hall (the wall beside it is too short for its slid leaf) | d_L3_008 |
| leaf_state | 1 | the entrance door stays closed (an open front door reads as a mistake) | o_L-1_m1 |
| left_out:door | 1 | models out of the style's look: 3dwh_171ad2acc3490673ce6fcb44: audited styles ['classic', 'modern', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_3a160c3c14f4cc8f244f2fcf: a panelled leaf: not the modern look; 3dwh_75e4b7c9cda6ad482e21c230: a panelled leaf: not the modern look; hssd_3764-1: glazing bars (the audit): the modern look wants no or few bars; hssd_4076-9: glazing bars (the audit): the modern look wants no or few bars | openings |
| left_out:entrance | 1 | models out of the style's look: 3dwh_171ad2acc3490673ce6fcb44: audited styles ['classic', 'modern', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_3a160c3c14f4cc8f244f2fcf: a panelled leaf: not the modern look; 3dwh_75e4b7c9cda6ad482e21c230: a panelled leaf: not the modern look; hssd_3764-0: glazing bars (the audit): the modern look wants no or few bars; hssd_3764-1: glazing bars (the audit): the modern look wants no or few bars; hssd_4076-9: glazing bars (the audit): the modern look wants no or few bars | openings |
| left_out:glazed_door | 1 | models out of the style's look: 3dwh_5b8d6e9c0eff7893f9fe2795: patterned glass (an image on its glass): the modern look wants clear glass; 3dwh_5e2175bedf4e725cd2760f52: glazing bars (16 lites, 4.1 per m2): the modern look wants no or few bars; 3dwh_73ccc78df8b9b5ec4219d9b8: no see-through glass; 3dwh_a5392fea8c223c7b149f9f68: audited styles ['classic', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_c5c7d6e0742ba53b5c347d2d: no see-through glass; 3dwh_f2728c908c75fedd317b9d83: glass 20% of its face (< 45%); hssd_0d1021de4ced65417a568c62e6ecf169d47b1f85: glass 23% of its face (< 45%); hssd_209-10: glazing bars (the audit): the modern look wants no or few bars | openings |
| left_out:inside_door:glazed | 1 | models out of the style's look: 3dwh_171ad2acc3490673ce6fcb44: glass 0% of its face (< 15%): not a glazed leaf; 3dwh_1f3c6cfcdfb2a7b701692f9d: glass 0% of its face (< 15%): not a glazed leaf; 3dwh_31a4f763e80370fb618fd10d: made for a bathroom / wc (its title): 12 glazed door(s) open into none (d_L0_001, d_L0_010, d_L0_011, d_L1_001); 3dwh_3befa867f6b07c735086bba4: a sliding door for a swing door; 3dwh_4555ada4db4043a2400c0747: made for a bathroom / bedroom / wc (its title): 12 glazed door(s) open into none (d_L0_001, d_L0_010, d_L0_011, d_L1_001); 3dwh_4d20a064a680662a23924bec: glass 0% of its face (< 15%): not a glazed leaf; 3dwh_50f8fafc2604c495a8f2ff6f: glass 0% of its face (< 15%): not a glazed leaf; 3dwh_54d07ce98f9345c95081fc1e: glass 0% of its face (< 15%): not a glazed leaf | openings |
| left_out:inside_door:sliding | 1 | models out of the style's look: 3dwh_07b2214948fc287e2651d776: a swing door for a drawn sliding door; 3dwh_171ad2acc3490673ce6fcb44: a swing door for a drawn sliding door; 3dwh_1f3c6cfcdfb2a7b701692f9d: a swing door for a drawn sliding door; 3dwh_31a4f763e80370fb618fd10d: made for a bathroom / wc (its title): 15 sliding door(s) open into none (d_L-1_001, d_L0_004, d_L0_005, d_L0_006); 3dwh_4555ada4db4043a2400c0747: made for a bathroom / bedroom / wc (its title): 8 sliding door(s) open into none (d_L-1_001, d_L0_005, d_L0_008, d_L1_005); 3dwh_4d20a064a680662a23924bec: a swing door for a drawn sliding door; 3dwh_50f8fafc2604c495a8f2ff6f: a swing door for a drawn sliding door; 3dwh_54d07ce98f9345c95081fc1e: a swing door for a drawn sliding door | openings |
| left_out:inside_door:solid | 1 | models out of the style's look: 3dwh_07b2214948fc287e2651d776: glass 100% of its face (> 8%): not a solid leaf; 3dwh_171ad2acc3490673ce6fcb44: audited styles ['classic', 'modern', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_31a4f763e80370fb618fd10d: made for a bathroom / wc (its title): 18 solid door(s) open into none (o_L-3_001, d_L-2_001, d_L0_002, d_L0_007); 3dwh_3befa867f6b07c735086bba4: a sliding door for a swing door; 3dwh_4555ada4db4043a2400c0747: made for a bathroom / bedroom / wc (its title): 7 solid door(s) open into none (o_L-3_001, d_L-2_001, d_L0_007, d_L1_007); 3dwh_779ae72d1a217f8a883b35b7: glass 15% of its face (> 8%): not a solid leaf; 3dwh_80ecf1763916b0e5e2bd9147: a panelled leaf: not the modern look; 3dwh_8af4cac2bbaed9252628dfb7: made for a bathroom / wc (its title): 18 solid door(s) open into none (o_L-3_001, d_L-2_001, d_L0_002, d_L0_007) | openings |
| left_out:window | 1 | models out of the style's look: 3dwh_008fc2b4ab59c1a67589cb97: no see-through glass; 3dwh_16c5fdb11c4ec7d95492a04b: glazing bars (12 lites, 3.0 per m2): the modern look wants no or few bars; 3dwh_2a2ec61614b5278cf6fe1011: no see-through glass; 3dwh_48bec799740fad36241c99d9: no see-through glass; 3dwh_4a7dc5974d3b797601e64e12: audited styles ['classic', 'rustic']: mostly classic, rustic, not the modern look; 3dwh_56f518dddfda5b3c284ddf47: no see-through glass; 3dwh_5c21a04d22581a3786ae9bef: no see-through glass; 3dwh_5faa67969eb7104b4adee381: its title says 'traditional': not the modern look | openings |
| level | 1 | canopy os_L0_giris_sacagi: a roof only, at -0.18 m: canopy 'GİRİŞ SAÇAĞI' on L0: a roof over d_L-1_002 (L-1), 4.10 m², strokes; its top +0.00 m (the level mark(s) +2.50 at the label (the top +0.00 m), over the head of d_L-1_002 (-0.80 m)); no floor, railing or steps (inferred) (12 edges) | platform_os_L0_giris_sacagi |
| level | 1 | terrace forecourt_inferred: one level at -3.00 m (level marks pin_d_L-1_002); ground -3.09..-2.91 m under it; edge: none (inferred); edges 4 face the building (its walls retain there: no wall, band or steps); its retaining wall stops at the building on edges 3 (2.03-2.21 m), 5 (0.00-0.17 m) (never through the house's wall, UL148) | platform_forecourt_inferred |
| level | 1 | terrace os_L0_balkon_1: one level at +0.00 m (the floor of L0 (no door or level mark on it)); ground -4.08..-3.84 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L0, the landing of d_L0_013, win_L0_013; elevated: a slab with a guard on its open edges | platform_os_L0_balkon_1 |
| level | 1 | terrace os_L0_balkon_2: one level at +0.00 m (the threshold of the door(s) d_L0_012 that open onto it); ground -3.04..-2.82 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L0, the landing of d_L0_012, win_L0_011, win_L0_014; elevated: a slab with a guard on its open edges | platform_os_L0_balkon_2 |
| level | 1 | terrace os_L0_gezilemeyen_teras: a roof only, at +0.00 m: terrace 'GEZİLEMEYEN TERAS' on L0: 2.95 m², rectangle in the inner corner; the label 'GEZİLEMEYEN TERAS' says the terrace is not walkable: a roof surface, built as a flat roof slab at +0.00 m; no floor, railing, steps or landing door (inferred) (8 edges) | platform_os_L0_gezilemeyen_teras |
| level | 1 | terrace os_L1_balkon_1: one level at +2.70 m (the floor of L1 (no door or level mark on it)); ground -4.08..-3.84 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_013, win_L1_013; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 5, 6, 7 (UL214) | platform_os_L1_balkon_1 |
| level | 1 | terrace os_L1_balkon_2: one level at +2.70 m (the threshold of the door(s) d_L1_012 that open onto it); ground -3.04..-2.82 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_012, win_L1_011, win_L1_014; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 2, 3, 4, 5 (UL214) | platform_os_L1_balkon_2 |
| level | 1 | terrace os_L2_balkon_1: one level at +5.40 m (the floor of L2 (no door or level mark on it)); ground -4.08..-3.84 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_013, win_L2_013; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 5, 6, 7 (UL214) | platform_os_L2_balkon_1 |
| level | 1 | terrace os_L2_balkon_2: one level at +5.40 m (the threshold of the door(s) d_L2_012 that open onto it); ground -3.04..-2.82 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_012, win_L2_011, win_L2_014; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 2, 3, 4, 5 (UL214) | platform_os_L2_balkon_2 |
| level | 1 | terrace os_L3_balkon_1: one level at +8.10 m (the floor of L3 (no door or level mark on it)); ground -4.08..-3.84 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_011, win_L3_016; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 7, 8, 9, 10 (UL214) | platform_os_L3_balkon_1 |
| level | 1 | terrace os_L3_balkon_2: one level at +8.10 m (the threshold of the door(s) d_L3_010 that open onto it); ground -3.04..-2.82 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_010, win_L3_014, win_L3_017; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 8, 9, 10, 11 (UL214) | platform_os_L3_balkon_2 |
| level | 1 | terrace os_L4_ortak_teras: one level at +10.80 m (the threshold of the door(s) d_L4_006 that open onto it); ground -3.01..-2.63 m under it; edge: none (inferred); the labelled terrace 'ORTAK TERAS' of L4, the landing of d_L4_006; elevated: a slab with a guard on its open edges | platform_os_L4_ortak_teras |
| level | 1 | terrace os_L4_teras_1: one level at +10.80 m (the floor of L4 (no door or level mark on it)); ground -3.98..-3.69 m under it; edge: none (inferred); the labelled terrace 'TERAS' of L4, the landing of o_L4_003; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 1, 2, 4, 5 (UL214) | platform_os_L4_teras_1 |
| level | 1 | terrace os_L4_teras_2: one level at +10.80 m (the floor of L4 (no door or level mark on it)); ground -3.04..-2.84 m under it; edge: none (inferred); the labelled terrace 'TERAS' of L4, the landing of o_L4_001; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 4, 5, 6, 7, 8 (UL214) | platform_os_L4_teras_2 |
| library_model | 1 | library door hssd_4141-3 ('HSSD door 4141-3 (0.91 x 2.13 m)') in 1 panel(s) of 0.90 x 1.88 m (proportions off by 11 %; the documents draw the opening, not its product); the building's one door family; modern look: audited styles ['industrial', 'modern'] name modern; frames in the style's finish | d_L4_006 |
| library_model | 1 | library door hssd_4141-3 ('HSSD door 4141-3 (0.91 x 2.13 m)') in 1 panel(s) of 1.00 x 2.10 m (proportions off by 11 %; the documents draw the opening, not its product); the building's one door family; modern look: audited styles ['industrial', 'modern'] name modern; frames in the style's finish | o_L-1_a2 |
| library_model | 1 | library door hssd_4141-9 ('HSSD door 4141-9 (1.20 x 2.20 m)') in 1 panel(s) of 1.00 x 1.88 m (proportions off by 3 %; the documents draw the opening, not its product); the building's one door family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L4_001 |
| library_model | 4 | library glazed door hssd_208-11 ('HSSD double door 208-11 (1.66 x 2.20 m)') in 1 panel(s) of 1.80 x 2.40 m (proportions off by 1 %; the documents draw the opening, not its product); the building's one glazed door family; modern look: audited styles ['industrial', 'modern'] name modern; frames in the style's finish | win_L0_011, win_L1_011, win_L2_011 |
| library_model | 1 | library glazed door hssd_208-15 ('HSSD double door 208-15 (1.40 x 2.20 m)') in 1 panel(s) of 1.40 x 2.10 m (proportions off by 5 %; the documents draw the opening, not its product); the building's one glazed door family; modern look: audited styles ['industrial', 'modern'] name modern; frames in the style's finish | o_L4_003 |
| library_model | 1 | library inside door hssd_200-32 ('HSSD door 200-32 (0.91 x 2.20 m)') in 1 panel(s) of 0.86 x 2.10 m (proportions off by 1 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L3_003 |
| library_model | 1 | library inside door hssd_200-32 ('HSSD door 200-32 (0.91 x 2.20 m)') in 1 panel(s) of 0.88 x 2.10 m (proportions off by 1 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L3_001 |
| library_model | 1 | library inside door hssd_200-32 ('HSSD door 200-32 (0.91 x 2.20 m)') in 1 panel(s) of 0.90 x 1.96 m (proportions off by 10 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L4_003 |
| library_model | 10 | library inside door hssd_200-32 ('HSSD door 200-32 (0.91 x 2.20 m)') in 1 panel(s) of 0.90 x 2.10 m (proportions off by 3 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L-2_001, d_L0_002, d_L0_014 |
| library_model | 3 | library inside door hssd_200-32 ('HSSD door 200-32 (0.91 x 2.20 m)') in 1 panel(s) of 1.00 x 2.10 m (proportions off by 15 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing, assumed; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L0_003, d_L1_003, d_L2_003 |
| library_model | 4 | library inside door hssd_200-32 ('HSSD door 200-32 (0.91 x 2.20 m)') in 1 panel(s) of 1.00 x 2.10 m (proportions off by 15 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L0_007, d_L1_007, d_L2_007 |
| library_model | 5 | library inside door hssd_200-5 ('HSSD door 200-5 (0.81 x 2.20 m)') in 1 panel(s) of 0.80 x 2.10 m (proportions off by 3 %; the documents draw the opening, not its product); the house's solid inside door family (one of 3 equal families, picked by the house's seed); not a facade family; door style flush: door flush (drawn operation swing; a horizontal leaf, an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_006, win_L1_006, win_L2_006 |
| library_model | 12 | library inside door hssd_204-6 ('HSSD door 204-6 (0.93 x 2.20 m)') in 1 panel(s) of 0.90 x 2.10 m (proportions off by 2 %; the documents draw the opening, not its product); the house's glazed inside door family (one of 2 equal families, picked by the house's seed); not a facade family; door style glazed: door glazed (drawn operation swing; a door into the living rooms: a glazed leaf brings daylight into the hall; an architrave and hinges where it is framed (the modern family's door, assumed)), style door wood_oak_light; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L0_001, d_L0_010, d_L0_011 |
| library_model | 1 | library window hssd_3753-20 ('HSSD window 3753-20 (0.48 x 1.70 m)') in 3 panel(s) of 0.78 x 2.50 m (proportions off by 11 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L-1_s3 |
| library_model | 9 | library window hssd_3753-20 ('HSSD window 3753-20 (0.48 x 1.70 m)') in 4 panel(s) of 0.38 x 1.20 m (proportions off by 11 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_001, win_L0_002, win_L1_001 |
| library_model | 4 | library window hssd_3753-20 ('HSSD window 3753-20 (0.48 x 1.70 m)') in 5 panel(s) of 0.44 x 1.50 m (proportions off by 3 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L0_003, o_L1_003, o_L2_003 |
| library_model | 1 | library window hssd_3753-20 ('HSSD window 3753-20 (0.48 x 1.70 m)') in 5 panel(s) of 0.71 x 2.50 m (proportions off by 1 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L-1_s2 |
| library_model | 1 | library window hssd_3753-20 ('HSSD window 3753-20 (0.48 x 1.70 m)') in 7 panel(s) of 0.33 x 1.20 m (proportions off by 2 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L4_002 |
| library_model | 1 | library window hssd_3753-20 ('HSSD window 3753-20 (0.48 x 1.70 m)') in 7 panel(s) of 0.70 x 2.50 m (proportions off by 1 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L-1_s4 |
| library_model | 1 | library window hssd_3753-20 ('HSSD window 3753-20 (0.48 x 1.70 m)') in 7 panel(s) of 0.71 x 2.50 m (proportions off by 1 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L-1_s5 |
| library_model | 3 | library window hssd_3753-3 ('HSSD window 3753-3 (0.80 x 0.80 m)') in 1 panel(s) of 0.50 x 0.50 m (proportions off by 0 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | d_L0_009, d_L1_009, d_L2_009 |
| library_model | 1 | library window hssd_3753-3 ('HSSD window 3753-3 (0.80 x 0.80 m)') in 1 panel(s) of 1.11 x 1.20 m (proportions off by 8 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L3_010 |
| library_model | 3 | library window hssd_3753-3 ('HSSD window 3753-3 (0.80 x 0.80 m)') in 1 panel(s) of 1.15 x 1.20 m (proportions off by 5 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_007, win_L1_007, win_L2_007 |
| library_model | 4 | library window hssd_3753-3 ('HSSD window 3753-3 (0.80 x 0.80 m)') in 1 panel(s) of 1.17 x 1.20 m (proportions off by 3 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_009, win_L1_009, win_L2_009 |
| library_model | 1 | library window hssd_3753-3 ('HSSD window 3753-3 (0.80 x 0.80 m)') in 1 panel(s) of 1.22 x 1.20 m (proportions off by 2 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L3_001 |
| library_model | 1 | library window hssd_3753-30 ('HSSD window 3753-30 (1.18 x 1.70 m)') in 1 panel(s) of 1.67 x 2.29 m (proportions off by 5 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L-1_s1 |
| library_model | 4 | library window hssd_3753-30 ('HSSD window 3753-30 (1.18 x 1.70 m)') in 3 panel(s) of 1.12 x 1.60 m (proportions off by 1 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L0_a1, o_L1_a1, o_L2_a1 |
| library_model | 21 | library window hssd_3753-6 ('HSSD window 3753-6 (1.18 x 1.50 m)') in 1 panel(s) of 1.20 x 1.50 m (proportions off by 2 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_003, win_L0_010, win_L0_012 |
| library_model | 3 | library window hssd_3753-6 ('HSSD window 3753-6 (1.18 x 1.50 m)') in 2 panel(s) of 0.90 x 1.20 m (proportions off by 5 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L0_001, o_L1_001, o_L2_001 |
| library_model | 1 | library window hssd_3753-7 ('HSSD window 3753-7 (1.00 x 2.60 m)') in 1 panel(s) of 1.11 x 2.39 m (proportions off by 21 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L-1_s6 |
| library_model | 1 | library window hssd_3753-7 ('HSSD window 3753-7 (1.00 x 2.60 m)') in 3 panel(s) of 0.68 x 1.65 m (proportions off by 8 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | o_L-1_a1 |
| library_model | 4 | library window hssd_3753-7 ('HSSD window 3753-7 (1.00 x 2.60 m)') in 4 panel(s) of 0.96 x 2.50 m (proportions off by 0 %; the documents draw the opening, not its product); the building's one window family; modern look: audited styles ['minimal', 'modern'] name modern; frames in the style's finish | win_L0_008, win_L1_008, win_L2_008 |
| main_facade | 1 | the reading marks o_L-1_m1 as the main entrance (d_L-1_002, named 'BİNA GİRİŞİ' outside the walls 0.75 m from it: the building entrance (R08, drawn)): the +y facade (decided by reading_main_entrance; one decision for the street, the sun and the exterior cameras; looks round L3; inferred) | site |
| modules | 28 | built from real product modules (docs/milestone13.md §12 D4): no audited library model fits the drawn size; the drawn footprint is kept (fit {'dw_m': 0.0, 'dd_m': 0.0, 'rel': 0.0, 'tol': 0.1, 'within_cap': True}) | furn_f_L-2_007, furn_f_L0_002, furn_f_L0_007 |
| north_deg | 1 | assumed (+Y is north: no north arrow) | sun |
| opening_model | 2 | door style entrance: no library model of that kind (the parametric door) | d_L3_005, d_L3_008 |
| opening_model | 1 | no library entrance fits 1.50 x 2.20 m: the parametric opening in the style's finish | o_L-1_m1 |
| opening_model | 11 | no library sliding inside door fits 0.90 x 2.10 m: the parametric door in the style's look | d_L0_004, d_L0_005, d_L0_006 |
| opening_model | 5 | no library sliding inside door fits 1.00 x 2.10 m: the parametric door in the style's look | d_L-1_001, d_L0_008, d_L1_008 |
| opening_model | 16 | no model of the building's door family 'HSSD door 4141-3 (0.91 x 2.13 m)' fits 0.80 x 2.40 m (or opens hinged way): the parametric opening in the style's finish keeps one door and window language | d_L0_012, d_L0_013, win_L0_013 |
| opening_model | 1 | no model of the building's door family 'HSSD door 4141-3 (0.91 x 2.13 m)' fits 0.82 x 2.10 m (or opens sliding way): the parametric opening in the style's finish keeps one door and window language | d_L3_012 |
| opening_model | 1 | no model of the building's window family 'HSSD window 3753-7 (1.00 x 2.60 m)' fits 0.50 x 1.20 m (or opens its way): the parametric opening in the style's finish keeps one door and window language | win_L4_004 |
| opening_model | 1 | no model of the house's solid inside door family 'HSSD door 200-32 (0.91 x 2.20 m)' fits 1.90 x 2.10 m: the parametric door keeps the house's door language | o_L-3_001 |
| outline | 1 | no roof outline drawn: the walls' outline (wall_union) grown by the overhang 0.32 m | roof |
| passage_lining | 3 | design detail of the documented passage: a lined reveal (jambs and head lining in the trim), no architrave (UL122); not in the documents | o_L-2_001_lining, o_L-1_f1_1_lining, o_L-1_f1_2_lining |
| path:o_L-1_m1 | 1 | a paved path from the entrance to the plot edge (inferred) | site |
| path_grading | 1 | a sloped walk: 3.8 % along (at most 1:12), laid level across (6.9 % of cross fall taken by its edges; inferred) | path_o_L-1_m1 |
| paving | 1 | style profile exterior.paving (assumed) | exterior |
| platform:forecourt_inferred | 1 | terrace forecourt_inferred: one level at -3.00 m (level marks pin_d_L-1_002); ground -3.09..-2.91 m under it; edge: none (inferred); edges 4 face the building (its walls retain there: no wall, band or steps); its retaining wall stops at the building on edges 3 (2.03-2.21 m), 5 (0.00-0.17 m) (never through the house's wall, UL148) | site |
| platform:os_L0_balkon_1 | 1 | terrace os_L0_balkon_1: one level at +0.00 m (the floor of L0 (no door or level mark on it)); ground -4.08..-3.84 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L0, the landing of d_L0_013, win_L0_013; elevated: a slab with a guard on its open edges | site |
| platform:os_L0_balkon_2 | 1 | terrace os_L0_balkon_2: one level at +0.00 m (the threshold of the door(s) d_L0_012 that open onto it); ground -3.04..-2.82 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L0, the landing of d_L0_012, win_L0_011, win_L0_014; elevated: a slab with a guard on its open edges | site |
| platform:os_L0_gezilemeyen_teras | 1 | terrace os_L0_gezilemeyen_teras: a roof only, at +0.00 m: terrace 'GEZİLEMEYEN TERAS' on L0: 2.95 m², rectangle in the inner corner; the label 'GEZİLEMEYEN TERAS' says the terrace is not walkable: a roof surface, built as a flat roof slab at +0.00 m; no floor, railing, steps or landing door (inferred) (8 edges) | site |
| platform:os_L0_giris_sacagi | 1 | canopy os_L0_giris_sacagi: a roof only, at -0.18 m: canopy 'GİRİŞ SAÇAĞI' on L0: a roof over d_L-1_002 (L-1), 4.10 m², strokes; its top +0.00 m (the level mark(s) +2.50 at the label (the top +0.00 m), over the head of d_L-1_002 (-0.80 m)); no floor, railing or steps (inferred) (12 edges) | site |
| platform:os_L1_balkon_1 | 1 | terrace os_L1_balkon_1: one level at +2.70 m (the floor of L1 (no door or level mark on it)); ground -4.08..-3.84 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_013, win_L1_013; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 5, 6, 7 (UL214) | site |
| platform:os_L1_balkon_2 | 1 | terrace os_L1_balkon_2: one level at +2.70 m (the threshold of the door(s) d_L1_012 that open onto it); ground -3.04..-2.82 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L1, the landing of d_L1_012, win_L1_011, win_L1_014; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 2, 3, 4, 5 (UL214) | site |
| platform:os_L2_balkon_1 | 1 | terrace os_L2_balkon_1: one level at +5.40 m (the floor of L2 (no door or level mark on it)); ground -4.08..-3.84 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_013, win_L2_013; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 5, 6, 7 (UL214) | site |
| platform:os_L2_balkon_2 | 1 | terrace os_L2_balkon_2: one level at +5.40 m (the threshold of the door(s) d_L2_012 that open onto it); ground -3.04..-2.82 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L2, the landing of d_L2_012, win_L2_011, win_L2_014; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 2, 3, 4, 5 (UL214) | site |
| platform:os_L3_balkon_1 | 1 | terrace os_L3_balkon_1: one level at +8.10 m (the floor of L3 (no door or level mark on it)); ground -4.08..-3.84 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_011, win_L3_016; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 7, 8, 9, 10 (UL214) | site |
| platform:os_L3_balkon_2 | 1 | terrace os_L3_balkon_2: one level at +8.10 m (the threshold of the door(s) d_L3_010 that open onto it); ground -3.04..-2.82 m under it; edge: none (inferred); the labelled balcony 'BALKON' of L3, the landing of d_L3_010, win_L3_014, win_L3_017; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 8, 9, 10, 11 (UL214) | site |
| platform:os_L4_ortak_teras | 1 | terrace os_L4_ortak_teras: one level at +10.80 m (the threshold of the door(s) d_L4_006 that open onto it); ground -3.01..-2.63 m under it; edge: none (inferred); the labelled terrace 'ORTAK TERAS' of L4, the landing of d_L4_006; elevated: a slab with a guard on its open edges | site |
| platform:os_L4_teras_1 | 1 | terrace os_L4_teras_1: one level at +10.80 m (the floor of L4 (no door or level mark on it)); ground -3.98..-3.69 m under it; edge: none (inferred); the labelled terrace 'TERAS' of L4, the landing of o_L4_003; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 1, 2, 4, 5 (UL214) | site |
| platform:os_L4_teras_2 | 1 | terrace os_L4_teras_2: one level at +10.80 m (the floor of L4 (no door or level mark on it)); ground -3.04..-2.84 m under it; edge: none (inferred); the labelled terrace 'TERAS' of L4, the landing of o_L4_001; elevated: a slab with a guard on its open edges; a crisp 0.42 m edge band on its exposed edges 4, 5, 6, 7, 8 (UL214) | site |
| plinth | 1 | plinth: a raised base from the ground up to -3.00 m (the ground floor), at least 0.15 m high; plinth band: stone_wall_ledgestone (style family modern; not drawn) | facade |
| plot | 1 | no site plan: the plot is the outline's rectangle + 6 m (inferred) | site |
| rig_bedside | 1 | no bed in r_L0_cocuk_odasi: no bedside lamps | rig_r_L0_cocuk_odasi |
| rig_bedside | 1 | no bed in r_L0_cocuk_odasi_2: no bedside lamps | rig_r_L0_cocuk_odasi_2 |
| rig_bedside | 1 | no bed in r_L0_eb_yatak_odasi: no bedside lamps | rig_r_L0_eb_yatak_odasi |
| rig_bedside | 1 | no bed in r_L0_eb_yatak_odasi_2: no bedside lamps | rig_r_L0_eb_yatak_odasi_2 |
| rig_bedside | 1 | no bed in r_L1_cocuk_odasi: no bedside lamps | rig_r_L1_cocuk_odasi |
| rig_bedside | 1 | no bed in r_L1_cocuk_odasi_2: no bedside lamps | rig_r_L1_cocuk_odasi_2 |
| rig_bedside | 1 | no bed in r_L1_eb_yatak_odasi: no bedside lamps | rig_r_L1_eb_yatak_odasi |
| rig_bedside | 1 | no bed in r_L1_eb_yatak_odasi_2: no bedside lamps | rig_r_L1_eb_yatak_odasi_2 |
| rig_bedside | 1 | no bed in r_L2_cocuk_odasi: no bedside lamps | rig_r_L2_cocuk_odasi |
| rig_bedside | 1 | no bed in r_L2_cocuk_odasi_2: no bedside lamps | rig_r_L2_cocuk_odasi_2 |
| rig_bedside | 1 | no bed in r_L2_eb_yatak_odasi: no bedside lamps | rig_r_L2_eb_yatak_odasi |
| rig_bedside | 1 | no bed in r_L2_eb_yatak_odasi_2: no bedside lamps | rig_r_L2_eb_yatak_odasi_2 |
| rig_bedside | 1 | no bed in r_L3_cocuk_odasi: no bedside lamps | rig_r_L3_cocuk_odasi |
| rig_bedside | 1 | no bed in r_L3_cocuk_odasi_2: no bedside lamps | rig_r_L3_cocuk_odasi_2 |
| rig_bedside | 1 | no bed in r_L3_eb_yatak_odasi: no bedside lamps | rig_r_L3_eb_yatak_odasi |
| rig_bedside | 1 | no bed in r_L3_eb_yatak_odasi_2: no bedside lamps | rig_r_L3_eb_yatak_odasi_2 |
| rig_bedside | 1 | no bed in r_L4_yatak_odasi: no bedside lamps | rig_r_L4_yatak_odasi |
| rig_bedside | 1 | no bed in r_L4_yatak_odasi_2: no bedside lamps | rig_r_L4_yatak_odasi_2 |
| rig_light | 1 | r_L-1_dukkan: ceiling fixture at the pole of inaccessibility of r_L-1_dukkan, 54 x 1100 lm bulbs for 450 lm/m2 over 131.2 m2 and 1 fixture(s); 59400.0 lm -> 168.48 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L-1_dukkan_ceiling_1_light |
| rig_light | 1 | r_L-1_merdiven: ceiling fixture at the pole of inaccessibility of r_L-1_merdiven, 5 x 1100 lm bulbs for 450 lm/m2 over 10.9 m2 and 1 fixture(s); 5500.0 lm -> 15.6 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L-1_merdiven_ceiling_1_light |
| rig_light | 1 | r_L-1_merdiven_hall: ceiling fixture at the pole of inaccessibility of r_L-1_merdiven_hall, 1 x 1100 lm bulbs for 450 lm/m2 over 2.2 m2 and 1 fixture(s); 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L-1_merdiven_hall_ceiling_1_light |
| rig_light | 1 | r_L-2_depo: ceiling fixture at the pole of inaccessibility of r_L-2_depo, 47 x 1100 lm bulbs for 450 lm/m2 over 112.6 m2 and 1 fixture(s); 51700.0 lm -> 146.64 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L-2_depo_ceiling_1_light |
| rig_light | 1 | r_L-2_hidrafor: ceiling fixture at the pole of inaccessibility of r_L-2_hidrafor, 1 x 1100 lm bulbs for 450 lm/m2 over 1.7 m2 and 1 fixture(s); 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L-2_hidrafor_ceiling_1_light |
| rig_light | 1 | r_L-2_oda: ceiling fixture at the pole of inaccessibility of r_L-2_oda, 5 x 1100 lm bulbs for 450 lm/m2 over 10.5 m2 and 1 fixture(s); 5500.0 lm -> 15.6 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L-2_oda_ceiling_1_light |
| rig_light | 1 | r_L-2_su_deposu: ceiling fixture at the pole of inaccessibility of r_L-2_su_deposu, 2 x 1100 lm bulbs for 450 lm/m2 over 4.6 m2 and 1 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L-2_su_deposu_ceiling_1_light |
| rig_light | 1 | r_L-2_wc: ceiling fixture at the pole of inaccessibility of r_L-2_wc; 800.0 lm -> 2.1 W radiant x gain 2.0 (ceiling fixture with an 800 lm (60 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L-2_wc_ceiling_2_light |
| rig_light | 1 | r_L-2_wc: mirror light over the washbasin f_L-2_007; 800.0 lm -> 2.1 W radiant x gain 2.0 (mirror light bar, 800 lm (60 W-equivalent); the documents say nothing about lamps) | rig_r_L-2_wc_mirror_1_light |
| rig_light | 1 | r_L-3_depo: ceiling fixture at the pole of inaccessibility of r_L-3_depo, 1 x 1100 lm bulbs for 450 lm/m2 over 1.0 m2 and 1 fixture(s); 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L-3_depo_ceiling_1_light |
| rig_light | 1 | r_L0_antre: ceiling fixture at the pole of inaccessibility of r_L0_antre, 8 x 1100 lm bulbs for 450 lm/m2 over 17.6 m2 and 1 fixture(s); 8800.0 lm -> 24.96 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_antre_ceiling_1_light |
| rig_light | 1 | r_L0_antre_2: ceiling fixture at the pole of inaccessibility of r_L0_antre_2, 2 x 1100 lm bulbs for 450 lm/m2 over 4.8 m2 and 1 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L0_antre_2_ceiling_1_light |
| rig_light | 1 | r_L0_banyo: ceiling fixture at the pole of inaccessibility of r_L0_banyo; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_banyo_ceiling_2_light |
| rig_light | 1 | r_L0_banyo: mirror light over the washbasin f_L0_007; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L0_banyo_mirror_1_light |
| rig_light | 1 | r_L0_banyo_2: ceiling fixture at the pole of inaccessibility of r_L0_banyo_2; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_banyo_2_ceiling_2_light |
| rig_light | 1 | r_L0_banyo_2: mirror light over the washbasin f_L0_002; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L0_banyo_2_mirror_1_light |
| rig_light | 1 | r_L0_depo: ceiling fixture at the pole of inaccessibility of r_L0_depo, 1 x 1100 lm bulbs for 450 lm/m2 over 0.7 m2 and 1 fixture(s); 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L0_depo_ceiling_1_light |
| rig_light | 1 | r_L0_mutfak: ceiling fixture at the pole of inaccessibility of r_L0_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_mutfak_ceiling_1_light |
| rig_light | 1 | r_L0_mutfak_2: ceiling fixture at the pole of inaccessibility of r_L0_mutfak_2; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L0_mutfak_2_ceiling_1_light |
| rig_light | 1 | r_L1_antre: ceiling fixture at the pole of inaccessibility of r_L1_antre, 8 x 1100 lm bulbs for 450 lm/m2 over 17.6 m2 and 1 fixture(s); 8800.0 lm -> 24.96 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L1_antre_ceiling_1_light |
| rig_light | 1 | r_L1_antre_2: ceiling fixture at the pole of inaccessibility of r_L1_antre_2, 2 x 1100 lm bulbs for 450 lm/m2 over 4.8 m2 and 1 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L1_antre_2_ceiling_1_light |
| rig_light | 1 | r_L1_banyo: ceiling fixture at the pole of inaccessibility of r_L1_banyo; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_banyo_ceiling_2_light |
| rig_light | 1 | r_L1_banyo: mirror light over the washbasin f_L1_007; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L1_banyo_mirror_1_light |
| rig_light | 1 | r_L1_banyo_2: ceiling fixture at the pole of inaccessibility of r_L1_banyo_2; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_banyo_2_ceiling_2_light |
| rig_light | 1 | r_L1_banyo_2: mirror light over the washbasin f_L1_002; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L1_banyo_2_mirror_1_light |
| rig_light | 1 | r_L1_depo: ceiling fixture at the pole of inaccessibility of r_L1_depo, 1 x 1100 lm bulbs for 450 lm/m2 over 0.7 m2 and 1 fixture(s); 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L1_depo_ceiling_1_light |
| rig_light | 1 | r_L1_mutfak: ceiling fixture at the pole of inaccessibility of r_L1_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_mutfak_ceiling_1_light |
| rig_light | 1 | r_L1_mutfak_2: ceiling fixture at the pole of inaccessibility of r_L1_mutfak_2; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L1_mutfak_2_ceiling_1_light |
| rig_light | 1 | r_L2_antre: ceiling fixture at the pole of inaccessibility of r_L2_antre, 8 x 1100 lm bulbs for 450 lm/m2 over 17.6 m2 and 1 fixture(s); 8800.0 lm -> 24.96 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L2_antre_ceiling_1_light |
| rig_light | 1 | r_L2_antre_2: ceiling fixture at the pole of inaccessibility of r_L2_antre_2, 2 x 1100 lm bulbs for 450 lm/m2 over 4.8 m2 and 1 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L2_antre_2_ceiling_1_light |
| rig_light | 1 | r_L2_banyo: ceiling fixture at the pole of inaccessibility of r_L2_banyo; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_banyo_ceiling_2_light |
| rig_light | 1 | r_L2_banyo: mirror light over the washbasin f_L2_007; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L2_banyo_mirror_1_light |
| rig_light | 1 | r_L2_banyo_2: ceiling fixture at the pole of inaccessibility of r_L2_banyo_2; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_banyo_2_ceiling_2_light |
| rig_light | 1 | r_L2_banyo_2: mirror light over the washbasin f_L2_002; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L2_banyo_2_mirror_1_light |
| rig_light | 1 | r_L2_depo: ceiling fixture at the pole of inaccessibility of r_L2_depo, 1 x 1100 lm bulbs for 450 lm/m2 over 0.7 m2 and 1 fixture(s); 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor (every room people walk into has a ceiling light point); the documents say nothing about lamps) | rig_r_L2_depo_ceiling_1_light |
| rig_light | 1 | r_L2_mutfak: ceiling fixture at the pole of inaccessibility of r_L2_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_mutfak_ceiling_1_light |
| rig_light | 1 | r_L2_mutfak_2: ceiling fixture at the pole of inaccessibility of r_L2_mutfak_2; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L2_mutfak_2_ceiling_1_light |
| rig_light | 1 | r_L3_banyo: ceiling fixture at the pole of inaccessibility of r_L3_banyo; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_banyo_ceiling_2_light |
| rig_light | 1 | r_L3_banyo: mirror light over the washbasin f_L3_009; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L3_banyo_mirror_1_light |
| rig_light | 1 | r_L3_banyo_2: ceiling fixture at the pole of inaccessibility of r_L3_banyo_2; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_banyo_2_ceiling_2_light |
| rig_light | 1 | r_L3_banyo_2: mirror light over the washbasin f_L3_006; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L3_banyo_2_mirror_1_light |
| rig_light | 1 | r_L3_hol: ceiling fixture at the pole of inaccessibility of r_L3_hol, 4 x 1100 lm bulbs for 450 lm/m2 over 8.4 m2 and 1 fixture(s); 4400.0 lm -> 12.48 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_hol_ceiling_1_light |
| rig_light | 1 | r_L3_hol_2: ceiling fixture at the pole of inaccessibility of r_L3_hol_2, 3 x 1100 lm bulbs for 450 lm/m2 over 7.3 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_hol_2_ceiling_1_light |
| rig_light | 1 | r_L3_mutfak: ceiling fixture at the pole of inaccessibility of r_L3_mutfak; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_mutfak_ceiling_1_light |
| rig_light | 1 | r_L3_mutfak_2: ceiling fixture at the pole of inaccessibility of r_L3_mutfak_2; 1600.0 lm -> 4.05 W radiant x gain 2.0 (ceiling fixture with a 1600 lm (100 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L3_mutfak_2_ceiling_1_light |
| rig_light | 1 | r_L3_oda: ceiling fixture at the pole of inaccessibility of r_L3_oda, 3 x 1100 lm bulbs for 450 lm/m2 over 6.0 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_oda_ceiling_1_light |
| rig_light | 2 | r_L3_oda_hall: ceiling fixture at the pole of inaccessibility of r_L3_oda_hall, 2 x 1100 lm bulbs for 450 lm/m2 over 6.2 m2 and 2 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L3_oda_hall_ceiling_1_light, rig_r_L3_oda_hall_ceiling_2_light |
| rig_light | 1 | r_L4_banyo: ceiling fixture at the pole of inaccessibility of r_L4_banyo; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L4_banyo_ceiling_2_light |
| rig_light | 1 | r_L4_banyo: mirror light over the washbasin f_L4_005; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L4_banyo_mirror_1_light |
| rig_light | 1 | r_L4_banyo_2: ceiling fixture at the pole of inaccessibility of r_L4_banyo_2; 1100.0 lm -> 3.12 W radiant x gain 2.0 (ceiling fixture with a 1100 lm (75 W-equivalent) LED bulb; the documents say nothing about lamps) | rig_r_L4_banyo_2_ceiling_2_light |
| rig_light | 1 | r_L4_banyo_2: mirror light over the washbasin f_L4_006; 1100.0 lm -> 3.12 W radiant x gain 2.0 (mirror light bar, 1100 lm (75 W-equivalent); the documents say nothing about lamps) | rig_r_L4_banyo_2_mirror_1_light |
| rig_light | 1 | r_L4_oda: ceiling fixture at the pole of inaccessibility of r_L4_oda, 3 x 1100 lm bulbs for 450 lm/m2 over 5.2 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L4_oda_ceiling_1_light |
| rig_light | 1 | r_L4_oda_2: ceiling fixture at the pole of inaccessibility of r_L4_oda_2, 3 x 1100 lm bulbs for 450 lm/m2 over 4.9 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L4_oda_2_ceiling_1_light |
| rig_light | 1 | r_L4_oda_3: ceiling fixture at the pole of inaccessibility of r_L4_oda_3, 3 x 1100 lm bulbs for 450 lm/m2 over 6.0 m2 and 1 fixture(s); 3300.0 lm -> 9.36 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L4_oda_3_ceiling_1_light |
| rig_light | 1 | r_L4_oda_3_hall: ceiling fixture at the pole of inaccessibility of r_L4_oda_3_hall, 2 x 1100 lm bulbs for 450 lm/m2 over 4.2 m2 and 1 fixture(s); 2200.0 lm -> 6.24 W radiant x gain 2.0 (ceiling fixture with 1100 lm (75 W-equivalent) LED bulbs, one per 3 m of a long hall, bulbs for 450 lm per m2 of floor; the documents say nothing about lamps) | rig_r_L4_oda_3_hall_ceiling_1_light |
| rig_strip | 1 | no kitchen_counter in r_L3_mutfak: no strip | rig_r_L3_mutfak |
| rig_strip | 1 | no wall cabinet in r_L0_mutfak: no strip under one (a bare strip would float over the counter) | rig_r_L0_mutfak |
| rig_strip | 1 | no wall cabinet in r_L0_mutfak_2: no strip under one (a bare strip would float over the counter) | rig_r_L0_mutfak_2 |
| rig_strip | 1 | no wall cabinet in r_L1_mutfak: no strip under one (a bare strip would float over the counter) | rig_r_L1_mutfak |
| rig_strip | 1 | no wall cabinet in r_L1_mutfak_2: no strip under one (a bare strip would float over the counter) | rig_r_L1_mutfak_2 |
| rig_strip | 1 | no wall cabinet in r_L2_mutfak: no strip under one (a bare strip would float over the counter) | rig_r_L2_mutfak |
| rig_strip | 1 | no wall cabinet in r_L2_mutfak_2: no strip under one (a bare strip would float over the counter) | rig_r_L2_mutfak_2 |
| rig_strip | 1 | no wall cabinet in r_L3_mutfak_2: no strip under one (a bare strip would float over the counter) | rig_r_L3_mutfak_2 |
| riser_m | 1 | derived from the level elevations (floor to floor): 2.500 m / 14 drawn risers | furn_f_L-2_009 |
| riser_m | 2 | derived from the level elevations (floor to floor): 2.500 m / 15 drawn risers | furn_f_L-3_004, furn_f_L-2_008 |
| riser_m | 2 | derived from the level elevations (floor to floor): 2.700 m / 15 drawn risers | furn_f_L3_002, furn_f_L3_010 |
| riser_m | 4 | derived from the level elevations (floor to floor): 2.700 m / 16 drawn risers | furn_f_L0_001, furn_f_L1_001, furn_f_L2_001 |
| riser_m | 1 | derived from the level elevations (floor to floor): 3.000 m / 18 drawn risers | furn_f_L-1_001 |
| road:pavement_1 | 1 | the street's pavement: 1.8 m of paving slabs behind a concrete kerb (no street drawn; lesson UL196; inferred) | site |
| road:pavement_2 | 1 | the street's pavement: 1.8 m of paving slabs behind a concrete kerb (no street drawn; lesson UL196; inferred) | site |
| road:street_1 | 1 | the street outside the plot, along the main facade's side: 6 m of carriageway between kerbs, set back 1.8 m for its pavement (no drive and no street drawn; looks round L3, UL196; inferred) | site |
| roof | 4 | listed as assumed in the building JSON | roof, roof, roof |
| roof | 1 | roof.covering_default: standing_seam inferred (roof inference: no drawing, brief or style names the roof covering) | exterior |
| roof_cutouts | 1 | a roof is not built over the open terraces of its own storey: the outline is cut by site.outdoor_spaces of the roof's level that carry no cover | roof |
| sill | 3 | outside sill 0.56 x 0.154 m, 0.04 m proud of the facade (not drawn; size assumed) | d_L0_009_sill, d_L1_009_sill, d_L2_009_sill |
| sill | 1 | outside sill 0.56 x 0.1615 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L4_004_sill |
| sill | 1 | outside sill 1.17 x 0.124 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L3_010_sill |
| sill | 3 | outside sill 1.2063 x 0.1015 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_007_sill, win_L1_007_sill, win_L2_007_sill |
| sill | 3 | outside sill 1.229 x 0.1015 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_009_sill, win_L1_009_sill, win_L2_009_sill |
| sill | 1 | outside sill 1.229 x 0.124 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L3_012_sill |
| sill | 9 | outside sill 1.26 x 0.1015 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_010_sill, win_L0_012_sill, win_L0_015_sill |
| sill | 3 | outside sill 1.26 x 0.124 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L3_013_sill, win_L3_015_sill, win_L3_018_sill |
| sill | 4 | outside sill 1.26 x 0.149 m, 0.04 m proud of the facade (not drawn; size assumed) | o_L0_a2_sill, o_L1_a2_sill, o_L2_a2_sill |
| sill | 5 | outside sill 1.26 x 0.154 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_003_sill, win_L1_003_sill, win_L2_003_sill |
| sill | 1 | outside sill 1.28 x 0.154 m, 0.04 m proud of the facade (not drawn; size assumed) | o_L3_001_sill |
| sill | 9 | outside sill 1.56 x 0.154 m, 0.04 m proud of the facade (not drawn; size assumed) | win_L0_001_sill, win_L0_002_sill, win_L1_001_sill |
| sill | 3 | outside sill 1.86 x 0.154 m, 0.04 m proud of the facade (not drawn; size assumed) | o_L0_001_sill, o_L1_001_sill, o_L2_001_sill |
| sill | 4 | outside sill 2.246 x 0.179 m, 0.04 m proud of the facade (not drawn; size assumed) | o_L0_003_sill, o_L1_003_sill, o_L2_003_sill |
| sill | 1 | outside sill 2.382 x 0.154 m, 0.04 m proud of the facade (not drawn; size assumed) | o_L4_002_sill |
| sill | 4 | outside sill 3.41 x 0.099 m, 0.04 m proud of the facade (not drawn; size assumed) | o_L0_a1_sill, o_L1_a1_sill, o_L2_a1_sill |
| sill_height | 26 | window sill_height listed as assumed in the building JSON | win_L-3_001, win_L-2_001, o_L-1_s1 |
| sill_left_out | 6 | no outside sill ledge: a fixed shopfront pane stands on the threshold | o_L-1_s1, o_L-1_s2, o_L-1_s3 |
| sill_left_out | 1 | no outside sill ledge: its sill is the ground outside | o_L-1_a1 |
| sill_left_out | 4 | no outside sill ledge: the glass runs from the floor | win_L0_008, win_L1_008, win_L2_008 |
| site | 1 | not in the brief: the default of wenart/defaults.yaml | brief |
| skirting | 85 | design detail of the room's documented walls (painted skirting board); not in the documents | skirting_r_L-3_hava_bacasi, skirting_r_L-3_hava_bacasi_2, skirting_r_L-3_otopark |
| slab | 1 | completed (inferred): 1 room(s) of L-1 lie off the slab under it (r_L-1_dukkan; 3.0 m2): the slab grows to them, 3.3 m2 added | sl_L-1 |
| slab | 1 | completed (inferred): 1 room(s) of L0 lie off the slab under it (r_L0_a3; 18.3 m2): the slab grows to them, 18.4 m2 added | sl_L0 |
| slab | 1 | completed (inferred): 1 room(s) of L1 lie off the slab under it (r_L1_a3; 18.3 m2): the slab grows to them, 18.4 m2 added | sl_L1 |
| slab | 1 | completed (inferred): 1 room(s) of L2 lie off the slab under it (r_L2_a3; 18.3 m2): the slab grows to them, 18.4 m2 added | sl_L2 |
| slab | 1 | completed (inferred): 1 room(s) of L3 lie off the slab under it (r_L3_a1; 18.3 m2): the slab grows to them, 18.4 m2 added | sl_L3 |
| slab | 1 | completed (inferred): no storey above this part of L-1: its roof (2.7 m2 of L-1 outside L0 and outside the roof surface os_L0_gezilemeyen_teras (it carries its own slab), the slab under L0, the storey above (L0)): the slab under L0 grows to it | sl_L0 |
| slab | 1 | completed (inferred): no storey above this part of L3: its roof (20.1 m2 of L3 outside L4 and outside the slab under L4, the storey above (L4)): the slab under L4 grows to it | sl_L4 |
| slab | 8 | thickness 0.2 m assumed in the building JSON | sl_L-3, sl_L-2, sl_L-1 |
| slab_band | 1 | slab band / coping: the facade material, set off in colour (not drawn) | facade |
| slab_cover | 1 | no storey above this part of L-1: its roof (2.7 m2 of L-1 outside L0 and outside the roof surface os_L0_gezilemeyen_teras (it carries its own slab), the slab under L0, the storey above (L0)): the slab under L0 grows to it | sl_L0 |
| slab_cover | 1 | no storey above this part of L3: its roof (20.1 m2 of L3 outside L4 and outside the slab under L4, the storey above (L4)): the slab under L4 grows to it | sl_L4 |
| slab_piece | 1 | 1 room(s) of L-1 lie off the slab under it (r_L-1_dukkan; 3.0 m2): the slab grows to them, 3.3 m2 added | sl_L-1 |
| slab_piece | 1 | 1 room(s) of L0 lie off the slab under it (r_L0_a3; 18.3 m2): the slab grows to them, 18.4 m2 added | sl_L0 |
| slab_piece | 1 | 1 room(s) of L1 lie off the slab under it (r_L1_a3; 18.3 m2): the slab grows to them, 18.4 m2 added | sl_L1 |
| slab_piece | 1 | 1 room(s) of L2 lie off the slab under it (r_L2_a3; 18.3 m2): the slab grows to them, 18.4 m2 added | sl_L2 |
| slab_piece | 1 | 1 room(s) of L3 lie off the slab under it (r_L3_a1; 18.3 m2): the slab grows to them, 18.4 m2 added | sl_L3 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L0_029, f_L0_030, f_L0_062 (docs/milestone11.md §1.3 M2; not drawn); cut at the opening(s) win_L0_009 | splashback_r_L0_mutfak_2 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L0_031, f_L0_032 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L0_mutfak |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L1_029, f_L1_030, f_L1_062 (docs/milestone11.md §1.3 M2; not drawn); cut at the opening(s) win_L1_009 | splashback_r_L1_mutfak_2 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L1_031, f_L1_032 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L1_mutfak |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L2_029, f_L2_030, f_L2_062 (docs/milestone11.md §1.3 M2; not drawn); cut at the opening(s) win_L2_009 | splashback_r_L2_mutfak_2 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L2_031, f_L2_032 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L2_mutfak |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L3_024, f_L3_025, f_L3_055 (docs/milestone11.md §1.3 M2; not drawn); cut at the opening(s) win_L3_012 | splashback_r_L3_mutfak_2 |
| splashback | 1 | kitchen splashback: tiles 0.6 m high from the counter top behind f_L3_060 (docs/milestone11.md §1.3 M2; not drawn) | splashback_r_L3_mutfak |
| splashback_cut | 1 | the splashback behind f_L0_062 is cut at the opening(s) win_L0_009 of its wall (a wall finish never covers an opening): 1 piece(s) left | splashback_r_L0_mutfak_2 |
| splashback_cut | 1 | the splashback behind f_L1_062 is cut at the opening(s) win_L1_009 of its wall (a wall finish never covers an opening): 1 piece(s) left | splashback_r_L1_mutfak_2 |
| splashback_cut | 1 | the splashback behind f_L2_062 is cut at the opening(s) win_L2_009 of its wall (a wall finish never covers an opening): 1 piece(s) left | splashback_r_L2_mutfak_2 |
| splashback_cut | 1 | the splashback behind f_L3_055 is cut at the opening(s) win_L3_012 of its wall (a wall finish never covers an opening): 1 piece(s) left | splashback_r_L3_mutfak_2 |
| splashback_look | 8 | the worktop's stone up the wall: the modern family's stone splashback (K5) | splashback_r_L0_mutfak, splashback_r_L0_mutfak_2, splashback_r_L1_mutfak |
| stair | 1 | no level above L4: the drawn stair lies over f_L3_001 (100% of the smaller footprint; slab opening sv_L4_001); read as its upper end, not built as a second flight | f_L4_001 |
| stair | 1 | no level above L4: the drawn stair lies over f_L3_002 (89% of the smaller footprint; slab opening sv_L4_002); read as its upper end, not built as a second flight | f_L4_002 |
| stair | 1 | no level above L4: the drawn stair lies over f_L3_010 (93% of the smaller footprint; slab opening sv_L4_003); read as its upper end, not built as a second flight | f_L4_007 |
| stair_finishes | 10 | the house's style family (H8); the documents show the stair in plan only | furn_f_L-3_004, furn_f_L-2_008, furn_f_L-2_009 |
| stair_floor | 1 | stair f_L-3_004: stair f_L-3_004 arrives on L-2 at (6.59, 7.49) into r_L-2_depo only, not the main floor of L-2 (no 0.80 m way to r_L-2_asansor_boslugu, r_L-2_asansor_makina_hidrolik, r_L-2_hidrafor, r_L-2_oda, r_L-2_su_deposu, r_L-2_wc); no wall position within 3.0 m joins its arrival floor to the main floor, and it is a floor of its own of 107 m2 (at least 20 m2): it is judged a floor of its own, not a pocket (f1_stair_arrival) | f_L-3_004 |
| stair_reading | 1 | stair f_L-1_001: stair f_L-1_001 starts on L-1 at (11.99, 7.43) into r_L-1_merdiven only, not the main floor of L-1 (no 0.80 m way to r_L-1_dukkan, r_L-1_hidrolik_asansor_4_kisiliktir, r_L-1_merdiven_hall); its start floor on L-1 is cut off from the main floor by wall w_L-1_002: a passage of 0.90 m is completed in it, 0.7 m from the stair (f1_stair_arrival) | f_L-1_001 |
| stair_reading | 1 | stair f_L-2_008: stair f_L-2_008 arrives on L-1 at (6.57, 7.53) into r_L-1_dukkan only, not the main floor of L-1 (no 0.80 m way to r_L-1_hidrolik_asansor_4_kisiliktir, r_L-1_merdiven, r_L-1_merdiven_hall); starts on L-2 at (7.79, 7.53) into r_L-2_depo only, not the main floor of L-2 (no 0.80 m way to r_L-2_asansor_boslugu, r_L-2_asansor_makina_hidrolik, r_L-2_hidrafor, r_L-2_oda, r_L-2_su_deposu, r_L-2_wc); its arrival floor on L-1 is cut off from the main floor by wall w_L-1_007: a passage of 0.90 m is completed in it, 1.8 m from the stair (f1_stair_arrival); stair f_L-2_008: stair f_L-2_008 arrives on L-1 at (6.57, 7.53) into r_L-1_dukkan only, not the main floor of L-1 (no 0.80 m way to r_L-1_hidrolik_asansor_4_kisiliktir, r_L-1_merdiven, r_L-1_merdiven_hall); starts on L-2 at (7.79, 7.53) into r_L-2_depo only, not the main floor of L-2 (no 0.80 m way to r_L-2_asansor_boslugu, r_L-2_asansor_makina_hidrolik, r_L-2_hidrafor, r_L-2_oda, r_L-2_su_deposu, r_L-2_wc); no wall position within 3.0 m joins its start floor to the main floor, and it is a floor of its own of 107 m2 (at least 20 m2): it is judged a floor of its own, not a pocket (f1_stair_arrival) | f_L-2_008 |
| stair_reading | 1 | stair f_L-2_009: its arrival lies on the foot of stair f_L-1_001: the stair continues up there (f1_stair_arrival); the foot of f_L-1_001 is judged in its own row | f_L-2_009 |
| street_side | 1 | no drive reaches the plot and no street is drawn: a 6 m street with a 1.8 m pavement on each side, 100 m each way, runs along the plot edge in front of the main facade (+y; the reading's main entrance); a path leads from it to each entrance at grade, fenced neighbouring plots with houses stand around (looks round L3; inferred) | site |
| swing_side | 1 | every interior door stands open by default (UL127; an inside door); slid along its wall face; it opens the other way, into r_L0_antre_2: its leaf cannot open into r_L0_cocuk_odasi (the wall beside it is too short for its slid leaf) | d_L0_004 |
| swing_side | 1 | every interior door stands open by default (UL127; an inside door); slid along its wall face; it opens the other way, into r_L1_antre_2: its leaf cannot open into r_L1_cocuk_odasi (the wall beside it is too short for its slid leaf) | d_L1_004 |
| swing_side | 1 | every interior door stands open by default (UL127; an inside door); slid along its wall face; it opens the other way, into r_L2_antre_2: its leaf cannot open into r_L2_cocuk_odasi (the wall beside it is too short for its slid leaf) | d_L2_004 |
| swing_side | 1 | every interior door stands open by default (UL127; an inside door); slid along its wall face; it opens the other way, into r_L3_hol_2: its swing into r_L3_cocuk_odasi_2 sweeps the fixed equipment there | d_L3_004 |
| swing_side | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L0_mutfak_2); it opens the other way, into r_L0_antre: its swing into r_L0_mutfak_2 sweeps the fixed equipment there | d_L0_001 |
| swing_side | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L1_mutfak_2); it opens the other way, into r_L1_antre: its swing into r_L1_mutfak_2 sweeps the fixed equipment there | d_L1_001 |
| swing_side | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L2_mutfak_2); it opens the other way, into r_L2_antre: its swing into r_L2_mutfak_2 sweeps the fixed equipment there | d_L2_001 |
| swing_side | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L3_hol); it opens the other way, into r_L3_oda_hall: its swing into r_L3_hol sweeps the fixed equipment there | d_L3_005 |
| swing_side | 1 | every interior door stands open by default (UL127; between day rooms); hinged at the jamb by the wall beside it (right seen from r_L3_mutfak_2); it opens the other way, into r_L3_hol_2: its swing into r_L3_mutfak_2 sweeps the fixed equipment there | d_L3_003 |
| swing_side | 1 | every interior door stands open by default (UL127; between day rooms); slid along its wall face; it opens the other way, into r_L3_hol: its leaf cannot open into r_L3_mutfak (the wall beside it is too short for its slid leaf) | d_L3_002 |
| swing_side | 1 | every interior door stands open by default (UL127; between day rooms); slid along its wall face; it opens the other way, into r_L3_hol_2: its leaf cannot open into r_L3_oda_hall (the wall beside it is too short for its slid leaf) | d_L3_008 |
| terrain | 1 | 3 ground marks and 1 entrance pins (inferred: the thresholds of the street doors): tin (largest residual 0.20 m) | site |
| threshold:o_L-1_m1 | 1 | o_L-1_m1: the documents draw its landing level (kept) | site |
| top_apron | 1 | the floor's drawn opening goes on 0.20 m past the top step: an apron in the tread finish meets the floor's edge (not drawn: assumed) | furn_f_L-1_001 |
| tree | 3 | accent of the planting, 1.0 m tall: a planting bed along the house: accent oleander (inferred; UL248, UL249) | tree_ls_bed_facade_22_1_p1, tree_ls_bed_facade_25_1_p11, tree_ls_bed_facade_39_1_p1 |
| tree | 4 | accent of the planting, 1.0 m tall: a planting bed along the house: accent privet_shrub (inferred; UL248, UL249) | tree_ls_bed_facade_11_1_p1, tree_ls_bed_facade_25_1_p1, tree_ls_bed_facade_30_1_p1 |
| tree | 2 | accent of the planting, 1.0 m tall: planted bank bank_1: accent oleander (inferred; UL248, UL249) | tree_ls_bank_1_p3, tree_ls_bank_1_p22 |
| tree | 1 | accent of the planting, 1.0 m tall: planted bank bank_1: accent privet_shrub (inferred; UL248, UL249) | tree_ls_bank_1_p7 |
| tree | 13 | grass of the planting, 0.6 m tall: a planting bed along the house: grass ornamental_grass (inferred; UL248, UL249) | tree_ls_bed_facade_11_1_p4, tree_ls_bed_facade_11_1_p5, tree_ls_bed_facade_22_1_p3 |
| tree | 11 | grass of the planting, 0.6 m tall: planted bank bank_1: grass ornamental_grass (inferred; UL248, UL249) | tree_ls_bank_1_p4, tree_ls_bank_1_p6, tree_ls_bank_1_p9 |
| tree | 27 | groundcover of the planting, 0.4 m tall: a planting bed along the house: ground cover succulent_shrub (inferred; UL248, UL249) | tree_ls_bed_facade_11_1_p2, tree_ls_bed_facade_11_1_p3, tree_ls_bed_facade_14_1_p1 |
| tree | 8 | groundcover of the planting, 0.4 m tall: planted bank bank_1: ground cover succulent_shrub (inferred; UL248, UL249) | tree_ls_bank_1_p1, tree_ls_bank_1_p2, tree_ls_bank_1_p5 |
| tree | 1 | medium tree: crown 5.0 m as drawn, 8.0 m tall (height by the crown class, assumed); species stone_pine (inferred) | tree_tree_inferred_3 |
| tree | 2 | small tree: crown 3.5 m as drawn, 5.6 m tall (height by the crown class, assumed); species olive (inferred) | tree_tree_inferred_1, tree_tree_inferred_2 |
| tree:tree_inferred_1 | 1 | no site plan: a tree that frames the windows' view (seen from 1 window(s) (o_L-1_s2), 5.9 m from the nearest); its crown keeps 2.5 m clear of every window and off their straight view within 6 m; the strict pass placed 0 of 3 (inferred, docs/milestone11.md §1.1 E11; 26 Oct 2026) | site |
| tree:tree_inferred_2 | 1 | no site plan: a tree that frames the windows' view (seen from no window); its crown keeps 2.5 m clear of every window and off their straight view within 6 m; the strict pass placed 0 of 3 (inferred, docs/milestone11.md §1.1 E11; 26 Oct 2026) | site |
| tree:tree_inferred_3 | 1 | the plot leaves no room for 3 trees: a neighbour's tree just beyond the plot edge (seen from 7 window(s) (o_L-1_s2, o_L-1_s3, win_L0_001, win_L1_001, ...), 9.6 m from the nearest; inferred context, 26 Oct 2026) | site |
| trees | 1 | inferred trees: placed 3 of 3 (92 candidates; removed by path 5, sightline 36, window 78, front 40; most by window; the framing pass (the window rule near the facade only) placed 2 of 640 candidates (removed by building 460, path 40, sightline 183, window 467, front 224); the beyond-plot pass (a neighbour's garden) placed 1 of 288 candidates (removed by path 10, sightline 124, front 130); seen from 7 of 66 windows) | site |
| under | 3 | the space under the stair lower than 2.00 m is closed by 1 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L1_001, furn_f_L2_001, furn_f_L3_001 |
| under | 1 | the space under the stair lower than 2.00 m is closed by 2 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L0_001 |
| under | 1 | the space under the stair lower than 2.00 m is closed by 2 spandrel panel(s) in its structure finish where no wall closes it; its landing (2.00 m or more over the floor) stands on 1 post(s) (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L3_002 |
| under | 1 | the space under the stair lower than 2.00 m is closed by 3 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L-1_001 |
| under | 1 | the space under the stair lower than 2.00 m is closed by 5 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L-2_009 |
| under | 1 | the space under the stair lower than 2.00 m is closed by 7 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L-3_004 |
| under | 1 | the space under the stair lower than 2.00 m is closed by 8 spandrel panel(s) in its structure finish where no wall closes it (not drawn: assumed, so the stair reads as built from below and the side) | furn_f_L3_010 |
| under_roof | 1 | its 2.10 m would reach over the sloped ceiling at its wall: lowered to its head room 1.88 m (UL128); but it loses 0.22 m of its drawn 2.10 m (more than 0.20 m): it needs a dormer, a raised roof or another place (review, UL584) | o_L4_001 |
| under_roof | 1 | its 2.10 m would reach over the sloped ceiling at its wall: lowered to its head room 1.89 m (UL128); but it loses 0.22 m of its drawn 2.10 m (more than 0.20 m): it needs a dormer, a raised roof or another place (review, UL584) | d_L4_006 |
| under_roof | 1 | its 2.10 m would reach over the sloped ceiling at its wall: lowered to its head room 1.96 m (UL128) | d_L4_003 |
| vault_end_walls | 1 | the ends of the vault are closed by a wall under its profile, from the storey's floor to the roof's underside (inferred: the drawings show the roof's profile, not the wall under it) | roof_end_walls |
| vault_registration | 1 | the chord's centre stands on the footprint's centre along the span axis (the drawings' registration of the section onto the plan is not used) | roof |
| void_guard | 1 | floor opening 0 of L-1 (f_L-2_008 comes up through it): a 1.00 m glass channel balustrade on its 2 free edge(s), 3.47 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L-1_0 |
| void_guard | 1 | floor opening 0 of L4 (f_L3_001 comes up through it): a 1.00 m glass channel balustrade on its 4 free edge(s), 3.17 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L4_0 |
| void_guard | 1 | floor opening 1 of L-2 (no stair comes up through it): a 1.00 m glass channel balustrade on its 1 free edge(s), 1.50 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L-2_1 |
| void_guard | 1 | floor opening 1 of L0 (no stair comes up through it): a 1.00 m glass channel balustrade on its 4 free edge(s), 1.53 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L0_1 |
| void_guard | 1 | floor opening 1 of L1 (no stair comes up through it): a 1.00 m glass channel balustrade on its 4 free edge(s), 1.53 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L1_1 |
| void_guard | 1 | floor opening 1 of L2 (no stair comes up through it): a 1.00 m glass channel balustrade on its 4 free edge(s), 1.53 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L2_1 |
| void_guard | 1 | floor opening 1 of L3 (no stair comes up through it): a 1.00 m glass channel balustrade on its 4 free edge(s), 1.53 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L3_1 |
| void_guard | 1 | floor opening 1 of L4 (f_L3_002 comes up through it): a 1.00 m glass channel balustrade on its 3 free edge(s), 2.01 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L4_1 |
| void_guard | 1 | floor opening 2 of L4 (f_L3_010 comes up through it): a 1.00 m glass channel balustrade on its 1 free edge(s), 1.05 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L4_2 |
| void_guard | 1 | floor opening 3 of L4 (no stair comes up through it): a 1.00 m glass channel balustrade on its 2 free edge(s), 2.24 m (not drawn: assumed; the kind follows the style, as the stair's) | void_guard_L4_3 |
| waist | 10 | the house's style (modern: plate structure, glass panels under a steel handrail, steel strings (glass channel language of the house)); the documents show the stair in plan only | furn_f_L-3_004, furn_f_L-2_008, furn_f_L-2_009 |
| wall_gap_m | 1 | the drawn shower stands 0.1 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L3_045 |
| wall_gap_m | 1 | the drawn shower stands 1.1 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L4_018 |
| wall_gap_m | 3 | the drawn shower stands 1.4 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L0_013, furn_f_L1_013, furn_f_L2_013 |
| wall_gap_m | 1 | the drawn toilet stands 1.6 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L4_003 |
| wall_gap_m | 1 | the drawn toilet stands 2.1 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L3_007 |
| wall_gap_m | 4 | the drawn toilet stands 3.1 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L0_006, furn_f_L1_006, furn_f_L2_006 |
| wall_gap_m | 1 | the drawn toilet stands 3.2 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L-2_006 |
| wall_gap_m | 4 | the drawn toilet stands 3.3 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L0_003, furn_f_L1_003, furn_f_L2_003 |
| wall_gap_m | 4 | the drawn washbasin reaches 0.1 cm into the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L0_007, furn_f_L1_007, furn_f_L2_007 |
| wall_gap_m | 1 | the drawn washbasin reaches 2.0 cm into the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L-2_007 |
| wall_gap_m | 1 | the drawn washbasin stands 0.1 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L3_006 |
| wall_gap_m | 3 | the drawn washbasin stands 2.1 cm off the wall: its made-to-measure parts (the WC's pan and flush plate, a vanity's back, the shower's fittings) are built on the wall's face; the drawn footprint stays | furn_f_L0_015, furn_f_L1_015, furn_f_L2_015 |
| wall_joint | 5 | a flight side or landing edge within 5 cm of a wall face meets it (a gap lets the light through as a slit); the drawn footprint is kept | furn_f_L-3_004, furn_f_L-2_008, furn_f_L-2_009 |
| wall_plate | 1 | inferred: a light switch beside the door d_L-2_001 into r_L-2_hidrafor, on the latch side, assumed on the side with more free wall (0.30 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L-2_hidrafor_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L-2_001 into r_L-2_oda, on the latch side, assumed on the side with more free wall (1.13 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L-2_oda_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_001 into r_L0_antre, on the latch side, assumed on the side with more free wall (0.68 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_antre_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_001 into r_L0_mutfak_2, on the latch side, assumed on the side with more free wall (0.52 m against 0.11 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_mutfak_2_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_002 into r_L0_cocuk_odasi_2, on the latch side, assumed on the side with more free wall (1.36 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_cocuk_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_003 into r_L0_banyo, on the latch side, assumed on the side with more free wall (0.21 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_banyo_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_003 into r_L0_depo, on the latch side, assumed on the side with more free wall (0.21 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_depo_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_004 into r_L0_antre_2, on the latch side, assumed on the side with more free wall (1.26 m against 0.02 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_antre_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_005 into r_L0_mutfak, on the latch side, assumed on the side with more free wall (1.20 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_mutfak_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_006 into r_L0_eb_yatak_odasi, on the latch side, assumed on the side with more free wall (2.65 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_eb_yatak_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_007 into r_L0_antre, on the latch side, assumed on the side with more free wall (1.36 m against 1.34 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_antre_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L0_011 into r_L0_salon, on the latch side, assumed on the side with more free wall (0.27 m against 0.12 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_salon_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_001 into r_L1_antre, on the latch side, assumed on the side with more free wall (0.68 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_antre_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_001 into r_L1_mutfak_2, on the latch side, assumed on the side with more free wall (0.52 m against 0.11 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_mutfak_2_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_002 into r_L1_cocuk_odasi_2, on the latch side, assumed on the side with more free wall (1.36 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_cocuk_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_003 into r_L1_banyo, on the latch side, assumed on the side with more free wall (0.21 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_banyo_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_003 into r_L1_depo, on the latch side, assumed on the side with more free wall (0.21 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_depo_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_004 into r_L1_antre_2, on the latch side, assumed on the side with more free wall (1.26 m against 0.02 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_antre_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_005 into r_L1_mutfak, on the latch side, assumed on the side with more free wall (1.20 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_mutfak_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_006 into r_L1_eb_yatak_odasi, on the latch side, assumed on the side with more free wall (2.65 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_eb_yatak_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_007 into r_L1_antre, on the latch side, assumed on the side with more free wall (1.36 m against 1.34 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_antre_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L1_011 into r_L1_salon, on the latch side, assumed on the side with more free wall (0.27 m against 0.12 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_salon_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_001 into r_L2_antre, on the latch side, assumed on the side with more free wall (0.68 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_antre_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_001 into r_L2_mutfak_2, on the latch side, assumed on the side with more free wall (0.52 m against 0.11 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_mutfak_2_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_002 into r_L2_cocuk_odasi_2, on the latch side, assumed on the side with more free wall (1.36 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_cocuk_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_003 into r_L2_banyo, on the latch side, assumed on the side with more free wall (0.21 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_banyo_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_003 into r_L2_depo, on the latch side, assumed on the side with more free wall (0.21 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_depo_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_004 into r_L2_antre_2, on the latch side, assumed on the side with more free wall (1.26 m against 0.02 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_antre_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_005 into r_L2_mutfak, on the latch side, assumed on the side with more free wall (1.20 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_mutfak_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_006 into r_L2_eb_yatak_odasi, on the latch side, assumed on the side with more free wall (2.65 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_eb_yatak_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_007 into r_L2_antre, on the latch side, assumed on the side with more free wall (1.36 m against 1.34 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_antre_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L2_011 into r_L2_salon, on the latch side, assumed on the side with more free wall (0.27 m against 0.12 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_salon_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_001 into r_L3_hol, on the latch side, assumed on the side with more free wall (1.35 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_hol_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_002 into r_L3_mutfak, on the latch side, assumed on the side with more free wall (0.81 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_mutfak_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_003 into r_L3_hol_2, on the latch side, assumed on the side with more free wall (0.40 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_hol_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_003 into r_L3_mutfak_2, on the latch side, assumed on the side with more free wall (0.53 m against 0.12 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_mutfak_2_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_004 into r_L3_cocuk_odasi_2, on the latch side, assumed on the side with more free wall (1.66 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_cocuk_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_005 into r_L3_oda_hall, on the latch side, assumed on the side with more free wall (0.97 m against 0.68 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_oda_hall_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_009 into r_L3_hol, on the latch side, assumed on the side with more free wall (0.87 m against 0.08 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_hol_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L3_009 into r_L3_salon, on the latch side, assumed on the side with more free wall (1.00 m against 0.28 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_salon_02 |
| wall_plate | 1 | inferred: a light switch beside the door d_L4_001 into r_L4_oda, on the latch side, assumed on the side with more free wall (0.11 m against 0.08 m; the documents give no hinge side), its centre 0.10 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L4_oda_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L4_001 into r_L4_yatak_odasi, on the latch side, assumed on the side with more free wall (1.49 m against 0.11 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L4_yatak_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door d_L4_003 into r_L4_oda_2, on the latch side, assumed on the side with more free wall (1.41 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L4_oda_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door win_L3_003 into r_L3_eb_yatak_odasi, on the latch side, assumed on the side with more free wall (2.37 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_eb_yatak_odasi_01 |
| wall_plate | 1 | inferred: a light switch beside the door win_L3_004 into r_L3_eb_yatak_odasi_2, on the latch side, assumed on the side with more free wall (0.28 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_eb_yatak_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch beside the door win_L3_008 into r_L3_banyo, on the latch side, assumed on the side with more free wall (0.53 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_banyo_01 |
| wall_plate | 1 | inferred: a light switch beside the door win_L4_003 into r_L4_banyo_2, on the latch side, assumed on the side with more free wall (0.30 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L4_banyo_2_01 |
| wall_plate | 1 | inferred: a light switch beside the doorless opening o_L-1_f1_1, the room's only way in, on the latch side, assumed on the side with more free wall (1.91 m against 0.01 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L-1_dukkan_01 |
| wall_plate | 1 | inferred: a light switch beside the doorless opening o_L-1_f1_2, the room's only way in, on the latch side, assumed on the side with more free wall (3.51 m against 1.11 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L-1_dukkan_02 |
| wall_plate | 1 | inferred: a light switch beside the glazed, sliding or wide outside door d_L-1_001, the room's only way in, on the latch side, assumed on the side with more free wall (0.21 m against 0.21 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L-1_merdiven_hall_01 |
| wall_plate | 1 | inferred: a light switch beside the glazed, sliding or wide outside door d_L3_012, the room's only way in, on the latch side, assumed on the side with more free wall (0.84 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_banyo_2_01 |
| wall_plate | 1 | inferred: a light switch beside the glazed, sliding or wide outside door o_L-1_m1, the room's only way in, on the latch side, assumed on the side with more free wall (1.31 m against 0.01 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L-1_merdiven_01 |
| wall_plate | 1 | inferred: a light switch beside the glazed, sliding or wide outside door o_L-3_001, the room's only way in, on the latch side, assumed on the side with more free wall (0.11 m against 0.00 m; the documents give no hinge side), its centre 0.10 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L-3_depo_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L0_013 (solid), on the latch side, assumed on the side with more free wall (0.49 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_a3_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L1_013 (solid), on the latch side, assumed on the side with more free wall (0.49 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_a3_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L2_013 (solid), on the latch side, assumed on the side with more free wall (0.49 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_a3_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L3_006 (solid), on the latch side, assumed on the side with more free wall (0.21 m against 0.17 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_oda_hall_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L3_010 (solid), on the latch side, assumed on the side with more free wall (0.10 m against 0.00 m; the documents give no hinge side), its centre 0.10 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_salon_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L3_011 (solid), on the latch side, assumed on the side with more free wall (0.49 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_a1_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door d_L4_002 (solid), on the latch side, assumed on the side with more free wall (0.56 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L4_banyo_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door o_L4_001 (solid), on the latch side, assumed on the side with more free wall (1.77 m against 0.39 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L4_yatak_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door win_L0_013 (solid), on the latch side, assumed on the side with more free wall (1.71 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L0_mutfak_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door win_L1_013 (solid), on the latch side, assumed on the side with more free wall (1.71 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L1_mutfak_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door win_L2_013 (solid), on the latch side, assumed on the side with more free wall (1.71 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L2_mutfak_2_01 |
| wall_plate | 1 | inferred: a light switch beside the outside door win_L3_016 (solid), on the latch side, assumed on the side with more free wall (1.71 m against 0.00 m; the documents give no hinge side), its centre 0.12 m from the frame, 1.05 m over the floor (a common European height) | plate_r_L3_mutfak_2_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L0_004 into r_L0_cocuk_odasi, as beside it the wall ends there (a corner or an open side), 0.14 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L0_cocuk_odasi_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L0_010 into r_L0_a3, as beside it the wall ends there (a corner or an open side), 0.12 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L0_a3_02 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L0_014 into r_L0_eb_yatak_odasi_2, as beside it the wall ends there (a corner or an open side), 0.09 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L0_eb_yatak_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L1_004 into r_L1_cocuk_odasi, as beside it the wall ends there (a corner or an open side), 0.14 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L1_cocuk_odasi_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L1_010 into r_L1_a3, as beside it the wall ends there (a corner or an open side), 0.12 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L1_a3_02 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L1_014 into r_L1_eb_yatak_odasi_2, as beside it the wall ends there (a corner or an open side), 0.09 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L1_eb_yatak_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L2_004 into r_L2_cocuk_odasi, as beside it the wall ends there (a corner or an open side), 0.14 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L2_cocuk_odasi_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L2_010 into r_L2_a3, as beside it the wall ends there (a corner or an open side), 0.12 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L2_a3_02 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L2_014 into r_L2_eb_yatak_odasi_2, as beside it the wall ends there (a corner or an open side), 0.09 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L2_eb_yatak_odasi_2_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L3_001 into r_L3_cocuk_odasi, as beside it the wall ends there (a corner or an open side), 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L3_cocuk_odasi_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L3_007 into r_L3_a1, as beside it the wall ends there (a corner or an open side), 0.12 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L3_a1_02 |
| wall_plate | 1 | inferred: a light switch on the wall next to the door d_L4_003 into r_L4_yatak_odasi_2, as beside it the wall ends there (a corner or an open side), 0.08 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L4_yatak_odasi_2_02 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L0_004 (a separator line, no wall), the room's only way in, 0.09 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L0_banyo_2_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L1_004 (a separator line, no wall), the room's only way in, 0.09 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L1_banyo_2_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the open side o_L2_004 (a separator line, no wall), the room's only way in, 0.09 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L2_banyo_2_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door d_L0_012 (solid), as beside it the glass of the door win_L0_011, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L0_salon_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door d_L1_012 (solid), as beside it the glass of the door win_L1_011, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L1_salon_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door d_L2_012 (solid), as beside it the glass of the door win_L2_011, 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L2_salon_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door d_L4_004 (solid), as beside it the wall ends there (a corner or an open side), 0.08 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L4_oda_3_hall_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door d_L4_006 (solid), as beside it the wall ends there (a corner or an open side), 0.07 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L4_oda_3_hall_02 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door win_L0_014 (solid), as beside it the wall ends there (a corner or an open side), 0.10 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L0_mutfak_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door win_L1_014 (solid), as beside it the wall ends there (a corner or an open side), 0.10 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L1_mutfak_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door win_L2_014 (solid), as beside it the wall ends there (a corner or an open side), 0.10 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L2_mutfak_01 |
| wall_plate | 1 | inferred: a light switch on the wall next to the outside door win_L3_017 (solid), as beside it the wall ends there (a corner or an open side), 0.09 m from its edge, 1.05 m over the floor (a common European height) | plate_r_L3_mutfak_01 |
| wall_plate | 1 | inferred: a power socket beside the basin f_L0_002 (no mirror hangs over it), 1.20 m over the floor, outside the bath and shower zone | plate_r_L0_banyo_2_02 |
| wall_plate | 1 | inferred: a power socket beside the basin f_L0_007 (no mirror hangs over it), 1.20 m over the floor, outside the bath and shower zone | plate_r_L0_banyo_02 |
| wall_plate | 1 | inferred: a power socket beside the basin f_L1_002 (no mirror hangs over it), 1.20 m over the floor, outside the bath and shower zone | plate_r_L1_banyo_2_02 |
| wall_plate | 1 | inferred: a power socket beside the basin f_L1_007 (no mirror hangs over it), 1.20 m over the floor, outside the bath and shower zone | plate_r_L1_banyo_02 |
| wall_plate | 1 | inferred: a power socket beside the basin f_L2_002 (no mirror hangs over it), 1.20 m over the floor, outside the bath and shower zone | plate_r_L2_banyo_2_02 |
| wall_plate | 1 | inferred: a power socket beside the basin f_L2_007 (no mirror hangs over it), 1.20 m over the floor, outside the bath and shower zone | plate_r_L2_banyo_02 |
| wall_plate | 1 | inferred: a power socket beside the basin f_L3_009 (no mirror hangs over it), 1.20 m over the floor, outside the bath and shower zone | plate_r_L3_banyo_02 |
| wall_plate | 1 | inferred: a power socket beside the basin f_L4_006 (no mirror hangs over it), 1.20 m over the floor, outside the bath and shower zone | plate_r_L4_banyo_2_02 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (1.36 m), 0.30 m over the floor | plate_r_L3_hol_03 |
| wall_plate | 3 | inferred: a power socket in the hall on its longest free wall (1.37 m), 0.30 m over the floor | plate_r_L0_antre_2_02, plate_r_L1_antre_2_02, plate_r_L2_antre_2_02 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (1.51 m), 0.30 m over the floor | plate_r_L3_oda_hall_03 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (1.67 m), 0.30 m over the floor | plate_r_L3_hol_2_02 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (1.74 m), 0.30 m over the floor | plate_r_L-1_merdiven_hall_02 |
| wall_plate | 2 | inferred: a power socket in the hall on its longest free wall (1.88 m), 0.30 m over the floor | plate_r_L4_oda_02, plate_r_L4_oda_2_02 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (2.14 m), 0.30 m over the floor | plate_r_L-2_oda_02 |
| wall_plate | 3 | inferred: a power socket in the hall on its longest free wall (2.20 m), 0.30 m over the floor | plate_r_L0_antre_03, plate_r_L1_antre_03, plate_r_L2_antre_03 |
| wall_plate | 1 | inferred: a power socket in the hall on its longest free wall (2.78 m), 0.30 m over the floor | plate_r_L4_oda_3_hall_03 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 1.08 m, 0.30 m over the floor | plate_r_L0_salon_05, plate_r_L1_salon_05, plate_r_L2_salon_05 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 1.09 m, 0.30 m over the floor | plate_r_L3_salon_05 |
| wall_plate | 4 | inferred: a power socket on a free wall stretch of 1.64 m, 0.30 m over the floor | plate_r_L0_a3_05, plate_r_L1_a3_05, plate_r_L2_a3_05 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.13 m, 0.30 m over the floor | plate_r_L3_salon_04 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.16 m, 0.30 m over the floor | plate_r_L4_yatak_odasi_2_04 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.48 m, 0.30 m over the floor | plate_r_L3_salon_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.66 m, 0.30 m over the floor | plate_r_L4_yatak_odasi_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.83 m, 0.30 m over the floor | plate_r_L3_cocuk_odasi_03 |
| wall_plate | 6 | inferred: a power socket on a free wall stretch of 2.85 m, 0.30 m over the floor | plate_r_L0_salon_03, plate_r_L0_salon_04, plate_r_L1_salon_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.93 m, 0.30 m over the floor | plate_r_L4_yatak_odasi_2_03 |
| wall_plate | 6 | inferred: a power socket on a free wall stretch of 2.95 m, 0.30 m over the floor | plate_r_L0_eb_yatak_odasi_03, plate_r_L0_eb_yatak_odasi_2_03, plate_r_L1_eb_yatak_odasi_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 2.98 m, 0.30 m over the floor | plate_r_L3_eb_yatak_odasi_03 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.00 m, 0.30 m over the floor | plate_r_L0_cocuk_odasi_03, plate_r_L1_cocuk_odasi_03, plate_r_L2_cocuk_odasi_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 3.01 m, 0.30 m over the floor | plate_r_L3_eb_yatak_odasi_2_03 |
| wall_plate | 5 | inferred: a power socket on a free wall stretch of 3.03 m, 0.30 m over the floor | plate_r_L0_a3_04, plate_r_L1_a3_04, plate_r_L2_a3_04 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 3.04 m, 0.30 m over the floor | plate_r_L3_eb_yatak_odasi_2_02 |
| wall_plate | 4 | inferred: a power socket on a free wall stretch of 3.23 m, 0.30 m over the floor | plate_r_L0_a3_03, plate_r_L1_a3_03, plate_r_L2_a3_03 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 3.28 m, 0.30 m over the floor | plate_r_L4_yatak_odasi_02 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 3.33 m, 0.30 m over the floor | plate_r_L3_eb_yatak_odasi_02 |
| wall_plate | 4 | inferred: a power socket on a free wall stretch of 3.42 m, 0.30 m over the floor | plate_r_L0_eb_yatak_odasi_2_02, plate_r_L1_eb_yatak_odasi_2_02, plate_r_L2_eb_yatak_odasi_2_02 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.50 m, 0.30 m over the floor | plate_r_L0_eb_yatak_odasi_02, plate_r_L1_eb_yatak_odasi_02, plate_r_L2_eb_yatak_odasi_02 |
| wall_plate | 6 | inferred: a power socket on a free wall stretch of 3.55 m, 0.30 m over the floor | plate_r_L0_cocuk_odasi_02, plate_r_L0_cocuk_odasi_2_03, plate_r_L1_cocuk_odasi_02 |
| wall_plate | 1 | inferred: a power socket on a free wall stretch of 3.58 m, 0.30 m over the floor | plate_r_L3_cocuk_odasi_2_02 |
| wall_plate | 3 | inferred: a power socket on a free wall stretch of 3.90 m, 0.30 m over the floor | plate_r_L0_cocuk_odasi_2_02, plate_r_L1_cocuk_odasi_2_02, plate_r_L2_cocuk_odasi_2_02 |
| wall_plate | 1 | inferred: a power socket on the wall nearest the basin f_L3_006 (no mirror hangs over it), as beside it the wall ends there (a corner or an open side), 1.20 m over the floor, outside the bath and shower zone | plate_r_L3_banyo_2_02 |
| wall_plate | 1 | inferred: a power socket on the wall nearest the basin f_L4_005 (no mirror hangs over it), as beside it the wall ends there (a corner or an open side), 1.20 m over the floor, outside the bath and shower zone | plate_r_L4_banyo_02 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L0_029 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L0_mutfak_2_03, plate_r_L0_mutfak_2_04 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L0_031 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L0_mutfak_03, plate_r_L0_mutfak_04 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L1_029 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L1_mutfak_2_03, plate_r_L1_mutfak_2_04 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L1_031 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L1_mutfak_03, plate_r_L1_mutfak_04 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L2_029 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L2_mutfak_2_03, plate_r_L2_mutfak_2_04 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L2_031 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L2_mutfak_03, plate_r_L2_mutfak_04 |
| wall_plate | 2 | inferred: a socket pair over the worktop f_L3_024 on the splashback, 0.18 m over its top (1.08 m over the floor), clear of the hob and the sink | plate_r_L3_mutfak_2_03, plate_r_L3_mutfak_2_04 |
| wet_walls | 1 | the modern family's bathroom (FAMILY_BATH): large-format stone-look porcelain 60 x 120 cm in greige on the walls, floor to ceiling (UL114 B8; the brief names no wet-room tiles) | style |
| window_handles | 3 | design detail of the documented window: a casement window of 1 pane(s), handles on the opening one(s) [0] (1 casement(s) of at most 1.2 m); not in the documents | win_L-2_001_handle, win_L-2_002_handle, win_L4_004_handle |
| window_handles | 2 | design detail of the documented window: a casement window of 3 pane(s), handles on the opening one(s) [0, 2] (a 2.90 m glazing over 2.4 m with no drawn bars: 3 casements of at most 1.2 m (real products, UL181)); not in the documents | win_L-3_001_handle, win_L-3_002_handle |
| window_pier | 1 | o_L-1_a1: its frame stood 0.39 m from its facade's corner (under the 0.40 m of solid wall a corner keeps): moved 0.01 m along its wall away from the corner (UL211, user: "This window all the way to the edge of a wall not making any sense") | o_L-1_a1 |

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
- ext_7: commercial-safe: yes
- ext_8: commercial-safe: yes
- ext_9: commercial-safe: yes

## Built below library level (Milestone 13)

59 furniture piece(s) built from a module builder or a parametric family instead of a library model: 0 library gap(s) to close with a real model, 59 made to the drawing by design (kitchen runs, stairs, fixtures; no gap).

| id | type | method | builder | room | room type | source | gap | used |
|---|---|---|---|---|---|---|---|---|
| f_L-3_004 | stair | parametric | parametric:stair | r_L-3_otopark | garage | from_documents | no (by design) | - |
| f_L-2_006 | toilet | parametric | parametric:toilet | r_L-2_wc | wc | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L-2_007 | washbasin | module | bath_set | r_L-2_wc | wc | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L-2_008 | stair | parametric | parametric:stair | r_L-2_depo | storage | from_documents | no (by design) | - |
| f_L-2_009 | stair | parametric | parametric:stair | r_L-2_oda | hall | from_documents | no (by design) | - |
| f_L-1_001 | stair | parametric | parametric:stair | r_L-1_merdiven | stair | from_documents | no (by design) | - |
| f_L0_001 | stair | parametric | parametric:stair | r_L0_antre | hall | from_documents | no (by design) | - |
| f_L0_002 | washbasin | module | bath_set | r_L0_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L0_003 | toilet | parametric | parametric:toilet | r_L0_banyo_2 | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L0_006 | toilet | parametric | parametric:toilet | r_L0_banyo | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L0_007 | washbasin | module | bath_set | r_L0_banyo | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L0_013 | shower | module | bath_set | r_L0_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L0_015 | washbasin | module | bath_set | r_L0_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L0_029 | kitchen_counter | module | kitchen_run | r_L0_mutfak_2 | kitchen | from_documents | no (by design) | - |
| f_L0_030 | stove | module | kitchen_run | r_L0_mutfak_2 | kitchen | from_documents | no (by design) | - |
| f_L0_031 | kitchen_counter | module | kitchen_run | r_L0_mutfak | kitchen | from_documents | no (by design) | - |
| f_L0_032 | stove | module | kitchen_run | r_L0_mutfak | kitchen | from_documents | no (by design) | - |
| f_L1_001 | stair | parametric | parametric:stair | r_L1_antre | hall | from_documents | no (by design) | - |
| f_L1_002 | washbasin | module | bath_set | r_L1_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L1_003 | toilet | parametric | parametric:toilet | r_L1_banyo_2 | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L1_006 | toilet | parametric | parametric:toilet | r_L1_banyo | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L1_007 | washbasin | module | bath_set | r_L1_banyo | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L1_013 | shower | module | bath_set | r_L1_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L1_015 | washbasin | module | bath_set | r_L1_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L1_029 | kitchen_counter | module | kitchen_run | r_L1_mutfak_2 | kitchen | from_documents | no (by design) | - |
| f_L1_030 | stove | module | kitchen_run | r_L1_mutfak_2 | kitchen | from_documents | no (by design) | - |
| f_L1_031 | kitchen_counter | module | kitchen_run | r_L1_mutfak | kitchen | from_documents | no (by design) | - |
| f_L1_032 | stove | module | kitchen_run | r_L1_mutfak | kitchen | from_documents | no (by design) | - |
| f_L2_001 | stair | parametric | parametric:stair | r_L2_antre | hall | from_documents | no (by design) | - |
| f_L2_002 | washbasin | module | bath_set | r_L2_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L2_003 | toilet | parametric | parametric:toilet | r_L2_banyo_2 | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L2_006 | toilet | parametric | parametric:toilet | r_L2_banyo | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L2_007 | washbasin | module | bath_set | r_L2_banyo | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L2_013 | shower | module | bath_set | r_L2_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L2_015 | washbasin | module | bath_set | r_L2_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L2_029 | kitchen_counter | module | kitchen_run | r_L2_mutfak_2 | kitchen | from_documents | no (by design) | - |
| f_L2_030 | stove | module | kitchen_run | r_L2_mutfak_2 | kitchen | from_documents | no (by design) | - |
| f_L2_031 | kitchen_counter | module | kitchen_run | r_L2_mutfak | kitchen | from_documents | no (by design) | - |
| f_L2_032 | stove | module | kitchen_run | r_L2_mutfak | kitchen | from_documents | no (by design) | - |
| f_L3_001 | stair | parametric | parametric:stair | r_L3_oda | stair | from_documents | no (by design) | - |
| f_L3_002 | stair | parametric | parametric:stair | r_L3_hol | hall | from_documents | no (by design) | - |
| f_L3_006 | washbasin | module | bath_set | r_L3_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L3_007 | toilet | parametric | parametric:toilet | r_L3_banyo_2 | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L3_008 | toilet | parametric | parametric:toilet | r_L3_banyo | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L3_009 | washbasin | module | bath_set | r_L3_banyo | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L3_010 | stair | parametric | parametric:stair | r_L3_hol_2 | hall | from_documents | no (by design) | - |
| f_L3_024 | kitchen_counter | module | kitchen_run | r_L3_mutfak_2 | kitchen | from_documents | no (by design) | - |
| f_L3_025 | stove | module | kitchen_run | r_L3_mutfak_2 | kitchen | from_documents | no (by design) | - |
| f_L3_029 | shower | module | bath_set | r_L3_banyo | bathroom | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L3_045 | shower | module | bath_set | r_L3_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L4_001 | stair | parametric | parametric:stair | r_L4_oda_3 | stair | from_documents | no (by design) | - |
| f_L4_002 | stair | parametric | parametric:stair | r_L4_oda_2 | hall | from_documents | no (by design) | - |
| f_L4_003 | toilet | parametric | parametric:toilet | r_L4_banyo | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L4_004 | toilet | parametric | parametric:toilet | r_L4_banyo_2 | bathroom | from_documents | no (by design) | our parametric wall-hung WC with its flush plate (by design) |
| f_L4_005 | washbasin | module | bath_set | r_L4_banyo | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L4_006 | washbasin | module | bath_set | r_L4_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (fluted floating vanity, by design) |
| f_L4_007 | stair | parametric | parametric:stair | r_L4_oda | hall | from_documents | no (by design) | - |
| f_L4_017 | shower | module | bath_set | r_L4_banyo_2 | bathroom | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |
| f_L4_018 | shower | module | bath_set | r_L4_banyo | bathroom | from_documents | no (by design) | module builder bath_set (walk-in shower, by design) |

## Views too dark for the EV cap (Milestone 13)

0 view(s) whose metered exposure passed the cap +3.00 EV (0 critical, 0 major: critical from 2 stops over). The render keeps the cap, so the room shows darker than metered; the agent's set_lighting raises the room's lights (docs/milestone13.md §14.3).

## Sun and sky of the exterior views (looks round L7)

Each exterior view is rendered at its own hour of the sun path (solar time, an equinox day), the sun behind the camera where the site allows it; a view whose sky missed the sunny targets was rendered again with the next sky (the kept try is named). Hours and skies are inferred (the documents draw none).

| view | hour | sun azimuth / elevation | off straight behind | sky | tries (kept) | sky as rendered |
|---|---|---|---|---|---|---|
| ext_1 | 11:30 | 228 / 49 | 9 | kloofendal_48d_partly_cloudy_puresky | 1 (1) | ok: a blue, bright sky |
| ext_2 | 09:00 | 183 / 33 | 40 | kloofendal_48d_partly_cloudy_puresky | 2 (2) | ok: a blue, bright sky |
| ext_3 | 15:30 | 304 / 28 | 95 | qwantani_puresky | 1 (1) | ok: a blue, bright sky |
| ext_4 | 15:30 | 304 / 28 | 18 | qwantani_puresky | 1 (1) | ok: a blue, bright sky |
| ext_5 | 15:30 | 304 / 28 | 6 | qwantani_puresky | 1 (1) | ok: the sky is 16% of the frame, under 20%: not judged |
| ext_6 | 09:00 | 183 / 33 | 93 | autumn_field_puresky | 2 (2) | ok: a blue, bright sky |
| ext_7 | 11:00 | 217 / 48 | 53 | kloofendal_48d_partly_cloudy_puresky | 1 (1) | ok: a blue, bright sky |
| ext_8 | 11:30 | 228 / 49 | 48 | qwantani_noon_puresky | 3 (3) | ok: a blue, bright sky |
| ext_9 | 15:30 | 304 / 28 | 56 | qwantani_puresky | 1 (1) | ok: a blue, bright sky |

ext_3: no hour of 09:00-17:00 puts the sun within 60 degrees of straight behind the camera (the view looks towards the sun's side of the sky): the nearest hour, 15:30, has the sun 95.08 degrees off straight behind the camera, 27.797 degrees up.

ext_6: no hour of 09:00-17:00 puts the sun within 60 degrees of straight behind the camera (the view looks towards the sun's side of the sky): the nearest hour, 09:00, has the sun 92.545 degrees off straight behind the camera, 32.798 degrees up; the exterior view planner found no hour of the day that is sunlit on the model; its best, 09:00, is kept as it measured it (not asked again, not searched again).

## Models and licences

| role | model | revision | licence | from |
|---|---|---|---|---|
| recognition pass 1 | Qwen/Qwen3-VL-8B-Instruct | 0c351dd01ed87e9c1b53cbc748cba10e6187ff3b | Apache-2.0 | recognition/requests.json (212 of 229 answered) |
| recognition pass 2 | zai-org/GLM-4.6V-Flash | 411bb4d77144a3f03accbf4b780f5acb8b7cde4e | MIT | recognition/requests.json (212 of 229 answered) |

Assets: textures CC0 x 33; furniture/decor models 3DWH-UNREVIEWED x 5, CC-BY-NC-4.0 x 4 (parametric meshes need no licence).

## Attribution

No CC BY or Objaverse model in this project (Poly Haven CC0 models and parametric meshes need no credit).

## Added-object detector

Not run: the vision check did not run.

## Stages

This run (`20261218-080021-full-20261218T080816Z`):

| stage | status | seconds | note |
|---|---|---|---|
| intake | skipped | 0.0 s | private only |
| sheets | ok | 63.3 s | - |
| pipeline | pending | 5.1 min | 212 recognition question(s) written (recognition/requests.json) |
| recognize | warning | 2.9 s | 17 late recognition question(s) left unanswered (the M10 chain asks no late GLM session): their pieces stay unknown and are listed for review |
| photos | skipped | 0.0 s | no style photos |
| style | ok | 0.6 s | - |
| pipeline_final | ok | 5.8 min | answers applied |
| fit | ok | 43.1 s | - |
| layout | ok | 2.0 min | - |
| decor_ask | ok | 6.0 min | - |
| assets | ok | 10.3 s | - |
| decor | ok | 3.4 min | - |
| refit | ok | 70.3 s | - |
| build | ok | 5.1 min | - |
| controls | skipped | 0.0 s | structure profile |
| export | skipped | 0.0 s | structure profile |
| render | ok | 4.0 min | - |
| detect | skipped | 0.0 s | polish off |
| gate | skipped | 0.0 s | polish off |
| polish | skipped | 0.0 s | polish off |
| expected | ok | 36.2 s | - |

The report stage itself is recorded after this report.

## Inferred and AI-changed items

| id | kind | type | room | labels | change | by (rule) | reason |
|---|---|---|---|---|---|---|---|
| f_L-2_007 | piece | washbasin | r_L-2_wc | adjusted_by_ai | - | code (reading.fixed_equipment) | misread fixed equipment (CLAUDE.md, user OK of 10 Oct 2026): through a wall: moved 0.10 m to the nearest free spot (plan crop recognition/reading/f_L-2_007_ctx.png) |
| f_L-2_008 | piece | stair | r_L-2_depo | adjusted_by_ai | - | agent (reading_agent_stair_top_of) | The small shop stair on L-1 is the arrival of the stair climbing from the depot of L-2; the ground floor has a bathroom above it and no stair. |
| f_L-1_002 | piece | stair | - | adjusted_by_ai | - | agent (reading_agent_stair_top_of) | The small shop stair on L-1 is the arrival of the stair climbing from the depot of L-2; the ground floor has a bathroom above it and no stair. |
| f_L0_001 | piece | stair | r_L0_antre | adjusted_by_ai | size 3.70 x 1.93 m -> 3.70 x 2.06 m | code (numbered_treads) | the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn) |
| f_L0_005 | piece | washbasin | r_L0_banyo_2 | inferred | - | - | drawn inside the washbasin f_L0_002 (60% or more of it): the same piece drawn twice, or a part of it (not built) |
| f_L0_013 | piece | shower | r_L0_banyo_2 | inferred | - | - | shower: r_L0_banyo_2.bathroom_set (anchor f_L0_003) misses shower\|bathtub, and the type's product range fits 0.72 x 0.71 m (the only missing member of that size); front: the free side facing the most room is the front |
| f_L0_015 | piece | washbasin | r_L0_banyo_2 | adjusted_by_ai | - | code (back_gap) | washbasin f_L0_015: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.04 m back onto the wall (plan crop recognition/crops/sym_L0_008_ctx.png) |
| f_L0_031 | piece | kitchen_counter | r_L0_mutfak | inferred | - | - | front: the free side facing the most room is the front |
| f_L0_032 | piece | stove | r_L0_mutfak | inferred | - | - | front: the free side facing the most room is the front |
| f_L0_056 | piece | fridge | r_L0_mutfak_2 | inferred | - | - | fridge: the documents name it: the text 'BUZ DOLABI' (MTEXT:9555B8) stands on the footprint (within 1.2 m, the nearest drawn piece of that size), and the type's product range fits 0.65 x 0.62 m within 40% |
| f_L0_062 | piece | stove | r_L0_mutfak_2 | adjusted_by_ai | - | architect | moved 0.43 m along its wall to the nearest free place, clear of win_L0_013 (the answer to F2:win_L0_013) (plan crop recognition/crops/sym_L0_055_ctx.png) |
| f_L1_001 | piece | stair | r_L1_antre | adjusted_by_ai | size 3.70 x 1.93 m -> 3.70 x 1.45 m | code (numbered_treads) | the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn) |
| f_L1_005 | piece | washbasin | r_L1_banyo_2 | inferred | - | - | drawn inside the washbasin f_L1_002 (60% or more of it): the same piece drawn twice, or a part of it (not built) |
| f_L1_007 | piece | washbasin | r_L1_banyo | inferred | - | - | front: standing in a corner: its long side on the wall is the back |
| f_L1_013 | piece | shower | r_L1_banyo_2 | inferred | - | - | shower: the same footprint (0.72 x 0.71 m) at the same plan position as f_L0_013 on level L0 (within 0.01 m); front: the free side facing the most room is the front |
| f_L1_015 | piece | washbasin | r_L1_banyo_2 | adjusted_by_ai | - | code (back_gap) | washbasin f_L1_015: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.04 m back onto the wall (plan crop recognition/crops/sym_L1_008_ctx.png) |
| f_L1_031 | piece | kitchen_counter | r_L1_mutfak | inferred | - | - | front: the free side facing the most room is the front |
| f_L1_032 | piece | stove | r_L1_mutfak | inferred | - | - | front: the free side facing the most room is the front |
| f_L1_056 | piece | fridge | r_L1_mutfak_2 | inferred | - | - | fridge: the same footprint (0.65 x 0.62 m) at the same plan position as f_L0_056 on level L0 (within 0.01 m) |
| f_L1_062 | piece | stove | r_L1_mutfak_2 | adjusted_by_ai | - | architect | moved 0.43 m along its wall to the nearest free place, clear of win_L1_013 (the answer to F2:win_L1_013) (plan crop recognition/crops/sym_L1_055_ctx.png) |
| f_L2_001 | piece | stair | r_L2_antre | adjusted_by_ai | size 3.70 x 1.93 m -> 3.70 x 2.06 m | code (numbered_treads) | the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn) |
| f_L2_005 | piece | washbasin | r_L2_banyo_2 | inferred | - | - | drawn inside the washbasin f_L2_002 (60% or more of it): the same piece drawn twice, or a part of it (not built) |
| f_L2_013 | piece | shower | r_L2_banyo_2 | inferred | - | - | shower: the same footprint (0.72 x 0.71 m) at the same plan position as f_L0_013 on level L0 (within 0.01 m); front: the free side facing the most room is the front |
| f_L2_015 | piece | washbasin | r_L2_banyo_2 | adjusted_by_ai | - | code (back_gap) | washbasin f_L2_015: its back stood 0.07 m off its wall, parallel to it (a drawing gap): moved 0.04 m back onto the wall (plan crop recognition/crops/sym_L2_008_ctx.png) |
| f_L2_031 | piece | kitchen_counter | r_L2_mutfak | inferred | - | - | front: the free side facing the most room is the front |
| f_L2_032 | piece | stove | r_L2_mutfak | inferred | - | - | front: the free side facing the most room is the front |
| f_L2_056 | piece | fridge | r_L2_mutfak_2 | inferred | - | - | fridge: the same footprint (0.65 x 0.62 m) at the same plan position as f_L0_056 on level L0 (within 0.01 m) |
| f_L2_062 | piece | stove | r_L2_mutfak_2 | adjusted_by_ai | - | architect | moved 0.43 m along its wall to the nearest free place, clear of win_L2_013 (the answer to F2:win_L2_013) (plan crop recognition/crops/sym_L2_055_ctx.png) |
| f_L3_001 | piece | stair | r_L3_oda | adjusted_by_ai | size 3.70 x 1.93 m -> 3.70 x 2.06 m | code (numbered_treads) | the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn) |
| f_L3_002 | piece | stair | r_L3_hol | adjusted_by_ai | size 3.20 x 2.07 m -> 0.89 x 3.27 m | code (numbered_treads) | the stair rule read 1 flight(s) of 9 line(s), risers of 0.33 m over a 3.0 m storey; the treads are numbered 1-15: the treads are numbered 1-15 (15 numbers): 2 straight arm(s) of 12, 3 numbered treads (12, 3 riser lines), a L turn with 0 winder(s); it rises from 1 to 15 (drawn) |
| f_L3_007 | piece | toilet | r_L3_banyo_2 | inferred | - | - | front: its back stands on the only side on a wall |
| f_L3_009 | piece | washbasin | r_L3_banyo | inferred | - | - | front: standing in a corner: its long side on the wall is the back |
| f_L3_029 | piece | shower | r_L3_banyo | inferred | - | - | shower: r_L3_banyo.bathroom_set (anchor f_L3_008) misses shower\|bathtub, and the type's product range fits 0.72 x 0.72 m (the only missing member of that size); front: the free side facing the most room is the front |
| f_L3_045 | piece | shower | r_L3_banyo_2 | inferred | - | - | shower: r_L3_banyo_2.bathroom_set (anchor f_L3_007) misses shower\|bathtub, and the type's product range fits 0.72 x 0.72 m (the only missing member of that size) |
| f_L3_049 | piece | fridge | r_L3_mutfak_2 | inferred | - | - | fridge: the same footprint (0.65 x 0.62 m) at the same plan position as f_L0_056 on level L0 (within 0.01 m) |
| f_L3_055 | piece | stove | r_L3_mutfak_2 | adjusted_by_ai | - | architect | moved 0.43 m along its wall to the nearest free place, clear of win_L3_016 (the answer to F2:win_L3_016) (plan crop recognition/crops/sym_L3_046_ctx.png) |
| f_L3_060 | piece | stove | r_L3_mutfak | inferred | - | - | front: its back stands on the only side on a wall |
| f_L4_001 | piece | stair | r_L4_oda_3 | adjusted_by_ai | size 3.70 x 2.00 m -> 3.70 x 1.77 m | code (numbered_treads) | the stair rule read 1 flight(s) of 5 line(s), risers of 0.60 m over a 3.0 m storey; the treads are numbered 1-16: the treads are numbered 1-16 (16 numbers): 2 straight arm(s) of 3, 3 numbered treads (4, 3 riser lines), a U turn with 10 winder(s); it rises from 1 to 16 (drawn) |
| f_L4_003 | piece | toilet | r_L4_banyo | inferred | - | - | front: standing in a corner: its short side on the wall is the back |
| f_L4_005 | piece | washbasin | r_L4_banyo | inferred | - | - | front: standing in a corner: its long side on the wall is the back |
| f_L4_017 | piece | shower | r_L4_banyo_2 | inferred | - | - | shower: the same drawn block (the same strokes (29 INSERT here, within 2%)) and footprint (0.72 x 0.72 m, within 0.01 m) as f_L3_029 (typed shower): one block, one type; front: the free side facing the most room is the front |
| f_L4_018 | piece | shower | r_L4_banyo | inferred | - | - | shower: r_L4_banyo.bathroom_set (anchor f_L4_003) misses shower\|bathtub, and the type's product range fits 0.72 x 0.71 m (the only missing member of that size); front: the free side facing the most room is the front |
| r_L-1_merdiven | room | stair | r_L-1_merdiven | inferred | - | - | - |
| r_L3_oda | room | stair | r_L3_oda | inferred | - | - | - |
| r_L4_oda_3 | room | stair | r_L4_oda_3 | inferred | - | - | - |
| r_L-1_merdiven_hall | room | hall | r_L-1_merdiven_hall | inferred | - | - | - |
| r_L3_oda_hall | room | hall | r_L3_oda_hall | inferred, corrected_by_ai | - | - | its edge stood on the false face of a wall read over w_L3_025: it reaches w_L3_025's face |
| r_L4_oda_3_hall | room | hall | r_L4_oda_3_hall | inferred | - | - | - |
| r_L0_a3 | room | living | r_L0_a3 | inferred | - | - | - |
| r_L1_a3 | room | living | r_L1_a3 | inferred | - | - | - |
| r_L2_a3 | room | living | r_L2_a3 | inferred | - | - | - |
| r_L3_a1 | room | living | r_L3_a1 | inferred | - | - | - |
| r_L-1_dukkan | room | other | r_L-1_dukkan | inferred | - | - | - |

## Warnings

- final/top_L-1_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L-1_plan_5.jpg
- final/top_L-2_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L-2_plan_5.jpg
- final/top_L-3_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L-3_plan_5.jpg
- final/top_L0_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L0_plan_5.jpg
- final/top_L1_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L1_plan_5.jpg
- final/top_L2_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L2_plan_5.jpg
- final/top_L3_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L3_plan_5.jpg
- final/top_L4_plan.jpg is from an earlier run (not part of this report): moved to final/earlier_run/top_L4_plan_5.jpg
