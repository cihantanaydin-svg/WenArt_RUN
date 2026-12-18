# Milestone 16 – AI on both ends: the AI fixes the 3D model, the AI paints the photograph

Started 18 Dec 2026 on branch `ai_%90` (made from `Fable_2nd`, `c69de682`). User prompt of 18 Dec 2026.
Status and results: `docs/progress.md` (section "Milestone 16"). Pods: `docs/gpu-log.md`.

## 1. The target

Renders that look like real photographs and are about 90 % faithful to the drawings. Two tracks, both AI:

| track | where | what |
|---|---|---|
| A, the photograph | pod, open models only | an open image model paints the final image over the 3D model (materials, light, plants, sky, street, people); the building is held by depth and line control |
| B, the model | CPU, Claude Code session | an AI reviewer looks at the built 3D model next to the drawings and fixes it with typed edits that code verifies and applies; two blind judges keep or undo each edit |

The user judges the first look of each track ("go", "change" or "stop"), nothing else.

## 2. The facts behind the change (checked by a scout, 18 Dec 2026)

| fact | check | where |
|---|---|---|
| The reader gets 85 to 95 % of every project right. | confirmed | `docs/roadmap_structure.md` line 35 |
| Three months of rules, 803 lessons, rounds up to S21, renders still "terrible". | confirmed (lessons 803, highest id UL884; the Python line count is 706,333 today, not 444,000) | `wenart/blender/architect_lessons.json`, `docs/progress.md` lines 13754, 16603 |
| A frontier model reads the hard cases best: 81 %, rules 34 %, pod models 48 to 58 %. | confirmed (42 labelled items; the 81 % arms are the Claude session arms) | `results/read_bakeoff/p0/RESULTS.md` |
| The reasoning reader has typed hands (19 proposal kinds) but never sees the built 3D model. | confirmed (the packet holds drawing crops only) | `wenart/reading_agent/schemas.py` lines 25-27, `packet.py` |
| The polish was kept too weak; the phase-3 polish was built on 14 Dec and never run. | confirmed (no polish pod after 14 Dec in the GPU log) | `docs/progress.md` line 15275, `docs/gpu-log.md` |
| Nine Cycles-look rounds left flat plastic materials, an empty green plane, a cartoon site. | confirmed | `docs/progress.md` line 15275, rounds L1 (13752) to L9 (15942) |

## 3. How a session works: roles

Fable orchestrates; subagents do the jobs (`.claude/agents/`): scout (haiku), researcher (sonnet), builder (sonnet),
reviewer (opus), inspector (opus), judge (opus, blind, no CLAUDE.md), pod-watcher (haiku). At most 3 at a time; each
builder in its own worktree under `.claude/worktrees/`, made from the milestone branch. Blind judging: two judges, both
orders each, a side wins with 3 of 4 votes (`wenart/judging/`).

## 4. Budget

Up to $40 of pods in total for this milestone (the first look included), at most $10 a pod (`--over-5-ok`), inside the
day cap. Track B uses no pod.

| date | pod | purpose | minutes | cost |
|---|---|---|---|---|
| 18 Dec 2026 | `xnbb9u27c744r7` (RTX PRO 6000) | first look 1A: 15 views x 6 rungs repainted, no Blender | 17 | $0.76 |

Spent of the $40: $0.76.

## 5. Track A candidates (researcher, 18 Dec 2026)

Legend: "ns" = not stated on the card. Revisions = HF `sha` of main at check time.

| # | Repo id | Newest rev (sha) / date | Licence, commercial, gated | Structure control | Pipeline / min diffusers | Steps / guidance (card) | VRAM @2MP | Download | Resolution | Weak points (card) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1a | Tongyi-MAI/Z-Image-Turbo | f332072aa78be7aecdf3ee76d5c247082da564a6, 2026-01-30 (= polish.yaml pin) | Apache-2.0, yes, no | none itself (text-to-image; img2img and inpaint pipelines in diffusers) | ZImagePipeline, ZImageImg2ImgPipeline; min ns (card: install from source); polish uses 0.40.0 | 9 steps (8 NFE), guidance 0.0 | "fits 16 GB" (1 MP); 2MP ns | transformer 3 shards + 3 text-enc shards + vae (total ns on API; ~25 GB bf16, my estimate, not on card) | example 1024x1024, max ns | diversity "Low"; Omni-Base / Edit not released per card |
| 1b | alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1 | 5155fc56d17821007d6f62ac192c09e0f0e72016, 2026-02-26 (= polish.yaml pin; newest, confirmed) | Apache-2.0, yes, no | Canny, HED, Depth, Pose, MLSD; Scribble (2601); Gray (2602); inpaint. Card does not document two control maps at once or a combined map (only Pose+Inpaint). Scale 0.65-1.0 | card: VideoX-Fun scripts only; diffusers ZImageControlNetPipeline + ZImageControlNetInpaintPipeline exist on main (pipeline_z_image_controlnet*.py); polish already runs them on 0.40.0 (docs/milestone5.md) | 8 steps (2602-8steps file); guidance ns | ns (lite file = 1.9 GB, "for lower-spec") | per file ns on card (lite 1.9 GB) | trained 512-1536 control images; Tile model to 2048 | 2.0/2.1 base lost some distillation -> blur; old 8-step had bright spots at high scale (fixed in 2601); needs detailed prompt |
| 2 | Qwen/Qwen-Image-Edit-2511 | 6f3ccc0b56e431dc6a0c2b2039706d7d26f22cb9, 2025-12-23 | Apache-2.0, yes, no | Multi-image input (2 in example); NO depth/edge conditioning on card; no style-reference feature; "stronger geometric reasoning" | QwenImageEditPlusPipeline; min ns (diffusers from GitHub) | 40 steps, true_cfg_scale 4.0, guidance_scale 1.0 | ns | 38 files, text enc 4 shards + transformer 5 shards (total ns on card; ~54 GB bf16 by my estimate) | ns | none listed. Structure hold would have to come from the edit prompt only |
| 2b | alibaba-pai/Qwen-Image-2512-Fun-Controlnet-Union (extra, base Qwen/Qwen-Image-2512, Apache-2.0, last mod 2025-12-31) | c21dcc372f9f52a55a6d4984cb56a0f0ac0807bc, 2026-02-13 | Apache-2.0, yes, no | Canny, HED, Depth, Pose, MLSD, Scribble, Gray, inpaint; scale 0.70-0.95; several maps at once not documented | card: VideoX-Fun only; diffusers has a Qwen-Image ControlNet pipeline but this checkpoint's loader not confirmed | steps/cfg ns | ns | ns | ns | none listed; a text-to-image control model (not an edit model) |
| 3a | black-forest-labs/FLUX.2-dev | e8af80c9dd820ab07ee4171d024f03e5c4b3024b, 2026-11-19 | FLUX non-commercial licence, no, gated auto | Reference-image editing (card is gated, 401: not read). diffusers doc page for FLUX.2 has no control text | Flux2Pipeline; min ns | ns (not readable); diffusers doc: caption_upsample_temperature 0.15 | ns; doc says "expensive on consumer hardware" | 10 text-enc + 7 transformer shards (total ns) | ns | not readable |
| 3b | alibaba-pai/FLUX.2-dev-Fun-Controlnet-Union | b3dcd7836a0e926248dac3ccba8fc0853495764b, 2026-02-13 (files: ...-Union.safetensors and -2602.safetensors) | flux-dev non-commercial, no, not gated | Canny, HED, Depth, Pose, MLSD, Scribble, Gray (2602), inpaint; scale 0.65-0.80; card says several conditions OK (Pose+Ref, Pose+Inpaint examples) | VideoX-Fun only (examples/flux2_fun/predict_t2i_control.py); no diffusers support stated | ns; 2602 is CFG-distilled | ns | ns | ns | slow with multiple images; sometimes ignores control / similarity issues; works only with bf16 base per community thread (fp8 reported broken) |
| 4a | Qwen/Qwen-Image-2.1 (exists) | d26bb61231c349cf6b7896fa83353113880e1ba3, 2026-09-30 | "other" = Qwen Research License (commercial not stated on card: LICENSE file not read), gated no | Edit + up to 10 reference images, masks / marks; no depth/edge control on card | QwenImage21Pipeline, diffusers >= 0.41.0 (release 2026-10-06), transformers >= 5.17, torch >= 2.4 | 40 steps; guidance ns | ns (cpu offload advised) | 47.4 GB repo (7B DiT) | up to 2752x1536 (16:9), 2048x2048 | none listed |
| 4a2 | Qwen/Qwen-Image-2.1-Turbo | last mod 2026-10-12 (sha not fetched), licence "other" | other | same family (card not read) | QwenImage21Pipeline | not read | | | | |
| 4b | black-forest-labs/flux-3-image-klein (exists; "FLUX 3 Image Klein") | 3b767ff9b5261d71645e2ec49d87d298d955238d, 2026-11-19 | flux-kommunity-license ("other"; commercial not verified), gated auto | Image-conditioned editing, several refs (each <1 MP), `boxes` layout control; no depth/line control in diffusers doc; card gated (401, not read) | Flux3ModularPipeline / Flux3DistilledModularPipeline, diffusers >= 0.42.0 (2026-10-23) | base 50 steps, guidance 3.5; distilled 4-16 (default 16), no CFG | ~39 GB all bf16, ~20 GB without the 9B prompt upsampler (diffusers doc) | ns (5.5B DiT + Qwen3-VL-4B + 9B upsampler) | default 1024; refs >4 MP downscaled | not readable |
| 4c | black-forest-labs/FLUX.2-klein-9B | 1498bcb8aaebb230bae82c34b02ecc4087beebac, 2026-11-19 | FLUX non-commercial, no, gated auto | editing (card not read) | Flux2KleinPipeline | ns | ns | ~53 GB repo | ns | ns |
| 4d | black-forest-labs/FLUX.2-klein-4B | e7b7dc27f91deacad38e78976d1f2b499d76a294, 2026-02-24 | Apache-2.0, yes, not gated | editing, i2i (card not read) | Flux2KleinPipeline | ns | ns | ~23.7 GB repo | ns | ns |
| 4e | HiDream-ai/HiDream-O1-Image (exists; also -Dev, -Dev-2604) | last mod 2026-06-22 (sha not fetched) | MIT, yes, no | one reference image instruction edit; multi-ref personalization; skeleton + layout conditioning; NO depth/edge | own code only (HiDream GitHub inference.py; no diffusers) | Full 50 steps cfg 5.0; Dev 28 steps cfg 0 | ns | ns | 2048x2048 max | counting weak (GenEval 0.79); flash-attn hack; avoid torch 2.9.x |
| 4f | inclusionAI/Ming-Image-0.2-Design (exists; "Ming-Image") | created 2026-11-25 | MIT, yes | none on card (text-to-image design model; no reference, no control) | own code only (Ming-Image GitHub infer.py, vLLM-Omni) | 12 steps, cfg 1.0 | 80 GiB validated | ns | 2048x2048, 2560x1440 | none listed |

Links
- https://huggingface.co/Tongyi-MAI/Z-Image-Turbo
- https://huggingface.co/alibaba-pai/Z-Image-Turbo-Fun-Controlnet-Union-2.1
- https://huggingface.co/Qwen/Qwen-Image-Edit-2511
- https://huggingface.co/black-forest-labs/FLUX.2-dev
- https://huggingface.co/alibaba-pai/FLUX.2-dev-Fun-Controlnet-Union
- https://huggingface.co/alibaba-pai/Qwen-Image-2512-Fun-Controlnet-Union
- https://huggingface.co/Qwen/Qwen-Image-2.1
- https://huggingface.co/black-forest-labs/flux-3-image-klein
- https://huggingface.co/black-forest-labs/FLUX.2-klein-9B , https://huggingface.co/black-forest-labs/FLUX.2-klein-4B
- https://huggingface.co/HiDream-ai/HiDream-O1-Image
- https://huggingface.co/inclusionAI/Ming-Image-0.2-Design
- https://github.com/huggingface/diffusers (releases v0.41.0, v0.42.0; docs/source/en/api/pipelines/flux3.md, z_image.md)

Existence of the names the user gave: Qwen-Image-2.1 exists; "FLUX 3 Image Klein" exists (repo is flux-3-image-klein); "Ming-Image" exists (0.1 / 0.2 Design); "HiDream-O1" exists (HiDream-O1-Image). None of the four has depth/line control on its card.

## Most promising for ~90 % structure + photoreal look (cards only)
1. Z-Image-Turbo + Union-2.1 (2602, 8 steps): only open, diffusers-runnable, Apache stack with explicit depth/canny/HED control; already pinned and run in polish; fast (8 steps), fits small VRAM. Risk: one control map per call in diffusers 0.40; card gives scale 0.65-1.0 and control trained only up to 1536 px, so 1920x1080 may need a two-stage pass.
2. Qwen-Image-2512 + Fun-Controlnet-Union (2602): Apache, depth/canny/HED, higher-capacity 20B-class base for realism; risk: card shows only VideoX-Fun code, no diffusers loader confirmed, no steps/VRAM on the card, so it needs own-code work.
3. FLUX.2-dev + Fun-Controlnet-Union-2602: card says several conditions at once and a CFG-distilled 2602 file, scale 0.65-0.80; but non-commercial licence, VideoX-Fun only, bf16 only, slow with several images, 96 GB GPU needed. Fallback instead: Qwen-Image-2.1 / Qwen-Image-Edit-2511 (multi-ref edit, Cycles render as input image) but no depth/edge control on their cards, so structure hold is unproven (prompt only).

## 6. First looks (18 Dec 2026)

### 6.1 Track A: the AI paints the photograph

Sheets: `results/first_look/track_a/` (`compare/`: Cycles, strength 1.0 and 0.875 with line control; `sheets/`: all six rungs).
Job: `scripts/jobs/polish.sh` with `POLISH_LADDER=first_look`, phase `polish` only, on renders already on the volume
(`wenart/polish/first_look.py`, `ladder_first_look` in `wenart/polish/polish.yaml`). The pipeline takes one control image
per call (diffusers 0.40.0 `ZImageControlNetPipeline`), so each strength was made once with the lines (`geometry`) and once
with the depth. Pod: 17 min, $0.76, 7 to 9 s an image, peak VRAM 22.6 GB.

| rung | strength | control | gate's kept lines, 10 exteriors (mean, lowest) | 5 interiors | what the picture shows |
|---|---|---|---|---|---|
| a1 | 1.0 | lines | 0.86, 0.67 | 0.71, 0.35 | a photograph: real street, planting, light, materials; the building kept, materials replaced |
| a3 | 0.875 | lines | 0.89, 0.66 | 0.87, 0.70 | the model's own colours and materials, clearly more real than Cycles |
| a5 | 0.75 | lines | 0.90, 0.77 | 0.89, 0.76 | a mild change |
| a2 | 1.0 | depth | 0.27, 0.11 | 0.54, 0.42 | fails: a sepia depth picture on every view |
| a4 | 0.875 | depth | 0.54, 0.26 | 0.62, 0.45 | windows lost, facade parts invented |
| a6 | 0.75 | depth | 0.79, 0.60 | 0.79, 0.64 | windows partly lost |

Findings: line control holds the building, depth control alone does not; at strength 1.0 the AI replaces the materials the
model chose (an accent wall, the balcony rails), so one style per project needs the style in the prompt and a reference
image (A3); the stored passes of two real13 views have about 37 % empty pixels, which speckle their control images.
The volume holds renders with passes of 14 projects (`results/first_look/track_a/volume_inventory.json`).

### 6.2 Track B: the AI reviews the built 3D model

Tools: `wenart/review3d/` (`views`, `inspect-pack`, `reconcile-pack`, `collect`, `round`, `settle`, `sheet`) and
`wenart/judging/` (`pairs`, `tally`). One inspector per storey and facade reads a pack (the built model beside the
drawing at the same scale, the ids an edit may point at, the building's context); one building-level inspector settles
contradictions; `python -m wenart.reading_agent verify` and `apply` check and pin the edits; the model is rebuilt; blind
judges compare before and after with the drawing. Results: `results/first_look/track_b/`.

