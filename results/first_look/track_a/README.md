# First look 1A: the AI paints the photograph (18 Dec 2026)

Pod `xnbb9u27c744r7` (RTX PRO 6000, 17 min, $0.76), job `20261218-124755-polish`, commit `1e0d822b`.
Model: Z-Image-Turbo (`f332072a`) with Z-Image-Turbo-Fun-Controlnet-Union-2.1 (`5155fc56`), 8 steps, one control image per call,
control scale 1.0, 1920x1080, seed 0. No Blender on the pod: the Cycles renders and their passes were already on the volume.

15 views: real13 `ext_1, ext_2, ext_4, ext_5, ext_7, ext_9`; real19 `ext_1, ext_2, ext_5, ext_6`; real10 interiors
`cam_r_L0_salon_1, cam_r_L0_mutfak_1, cam_r_L0_e_yatak_od_1, cam_r_L0_banyo_1, cam_r_L-1_salon_2`.

## Where to look

| folder | what |
|---|---|
| `compare/<view>_compare.jpg` | wide: the Cycles render, the AI at strength 1.0 with line control, the AI at strength 0.875 with line control |
| `sheets/<view>_first_look.jpg` | all six rungs of a view with the gate's share of kept lines under each, and the prompt |

Start with `compare/real13__ext_4_compare.jpg`, `compare/real19__ext_1_compare.jpg` and `compare/real10__cam_r_L0_salon_1_compare.jpg`.

## The six rungs (the pipeline takes one control image per call, so each strength was made twice)

"Kept lines" is the gate's measure: the share of the 3D model's edges found in the AI image within 3 px (mean and lowest view).
The gate measured only; it rejected nothing. No rung would pass the old phase-3 gate (its limit is 0.935).

| rung | strength | control | kept lines, 10 exteriors | kept lines, 5 interiors | seconds per image |
|---|---|---|---|---|---|
| a1 | 1.0 (all 8 steps, from noise) | lines | 0.86 (lowest 0.67) | 0.71 (lowest 0.35) | 8.8 |
| a2 | 1.0 | depth | 0.27 (0.11) | 0.54 (0.42) | 8.8 |
| a3 | 0.875 | lines | 0.89 (0.66) | 0.87 (0.70) | 7.8 |
| a4 | 0.875 | depth | 0.54 (0.26) | 0.62 (0.45) | 7.8 |
| a5 | 0.75 | lines | 0.90 (0.77) | 0.89 (0.76) | 6.8 |
| a6 | 0.75 | depth | 0.79 (0.60) | 0.79 (0.64) | 6.8 |

Peak VRAM 22.6 GB. The gate comparison took 0.4 s per image.

## What the pod found on the volume

`volume_inventory.json`: 14 projects with a render manifest and passes (real02, 03, 04, 06, 07, 09, 10, 13, 15, 17, 19, 20, 21, 26).
All 15 first-look views had their passes, the real10 interiors of the 2 Nov full run included.
