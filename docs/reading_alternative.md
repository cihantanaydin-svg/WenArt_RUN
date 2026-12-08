# A learned reader for the structure (proposal, 8 Dec 2026)

User request of 8 Dec 2026: "Deterministic code for the structure is not working out good, find a better alternative."
This document is the coordinator's diagnosis and recommendation. Nothing in it is built yet; the user decides.

## 1. Diagnosis: why the rule-based reader does not generalise

The reader (`wenart/ingest`, `wenart/sheets`, `wenart/levels`, `wenart/reading_check`) turns a drawing into walls, openings,
rooms, stairs and storeys with hand-written rules. The facts, measured on 8 Dec 2026:

| measure | value |
|---|---|
| reading code | 107,000 lines (ingest 70,716; reading_check 28,026; sheets 15,956; levels 6,357) |
| hand-tuned numeric thresholds in `wenart/ingest` | 1,358 named constants, 7,728 float literals |
| named rule switches (`rule_guards.py`) | 96, of which 24 staged off |
| reading rounds since 2 Nov 2026, each one failure class fixed by a new rule | 18 rounds, 153 commits |
| fuzz of the reading (100 seeded synthetic drawings, 7 Dec) | 44 of 100 fail, mean 93.74, worst 35.4 |
| independent bench: Swiss Dwellings, 107 buildings / 198 floors, exact truth, Turkish drafting profile | walls F1 0.75, rooms 0.77, windows 0.77, doors 0.82, stairs 0.76 (precision 0.64) |
| sealed Swiss set over the last four round checkpoints | 86.91 → 86.91: the rule rounds did not move it |
| the same real projects with layer names stripped ("zero" strip) | mean 33 to 77 per project (real06 33.1, real07 49.2, real09 52.9) |
| learned parts of Milestone 14 | gap_kind ranker: "the model changes no decision"; wall_or_notation advises only; thin-wall and stroke-role models staged off |
| training data the learned parts have | 100 user corrections (13 projects), 6 real truth files, 42 synthetic truths |

What this says:

1. **Every new project brings a new convention, and a rule per convention does not end.** The 18 rounds since 2 Nov fixed:
   a sheet frame holding several plans, bare numbers read as metres, a repeated title demoting the plan, a frame layer
   winning the wall vote, a storey drawn twice, cut-line pairs read as walls, a balcony door drawn as a window block,
   hatch islands read as holes, tile grids read as stairs, double leaves, open passages. Each fix was right and general,
   and the next project still failed on the next convention. The fuzz confirms it: of 18 conventions the generator
   knows, 4 (double wall, dimension chain, missing outer wall, sheet frame) still break the reader in combination.
2. **The reader leans on layer names and thresholds, not on the drawing.** With the names stripped the same drawings
   read at a third to three quarters. The 1,358 thresholds were each set from one case ("Thresholds from one case",
   `docs/progress.md`); a new drafting style moves past them.
3. **Geometry is not the problem; classification is.** The failures are "which lines are walls", "which rectangle is the
   plan and where is its origin", "is this ring a wall or a notation", "is this a stair or a grid", "which storey is
   this". The coordinates of the lines are exact in every DWG. The rules decide badly; they do not measure badly.
4. **The learned parts were starved, not wrong.** Milestone 14 built the right shape (code-built candidates, a learned
   decider, geometry never drawn by AI) but trained on 26 user corrections per model, so its trust gates never opened.

## 2. What exists in the open (survey of 8 Dec 2026, verified on repositories and model cards)

| approach | what it does | licence state | fit |
|---|---|---|---|
| primitive labelling on the CAD vectors (SymPoint-V2, VecFormer, DPSS on FloorPlanCAD / ArchCAD-400K) | a transformer labels every drawn line and arc (wall, door, window, stair, railing, column, text) without emitting coordinates; layer names are an input feature (+6.8 PQ); PQ 90 to 91 on FloorPlanCAD | VecFormer code Apache-2.0 but no weights; SymPoint-V2 weights without a licence (parent non-commercial); DPSS academic only; FloorPlanCAD and ArchCAD data CC BY-NC | **the right shape**: train our own weights on our own data |
| raster wall-graph detection (fpvec-lab "detect", MIT; CubiCasa5k, Raster2Seq) | wall centre-line and junction heat maps, rooms as faces; the only measured sim-to-real numbers (0.79 → 0.62 zero-shot, 0.92 to 0.97 after fine-tuning) | fpvec-lab MIT with CC BY 4.0 data; CubiCasa and Raster2Seq weights CC BY-NC | later option for scanned input; our 21 real projects are 20 DWG and 1 vector PDF |
| open-weight VLM emitting walls as JSON (FloorplanVLM) | 92.5 % outer-wall IoU, but 2 million training pairs, GRPO, weights not released | – | not credible for us |
| open-weight VLM as judge (Qwen3-VL-8B, GLM-4.6V, both already on our pods) | reads text, titles, layout and semantics well (drawing layout F1 0.91); fails at coordinates and counting (wall F1 0.47 at 1.5 cm tolerance, 0.39 exact counts) | Apache-2.0 / MIT weights | **the sheet reader**, never the geometer |
| DWG to IFC pipelines (IfcOpenShell dxf2ifc, FreeCAD BIM, CAD2CUBE) | rule-based or manual; none uses a learned model | GPL tools | nothing to take |

## 3. Recommendation: a learned reader in three parts, geometry still only from the drawing

The CLAUDE.md principle stays: the AI never draws a wall. What changes is who decides what a drawn line is.

### Part A: the primitive labeller (replaces the layer vote, the stroke roles and most wall and opening thresholds)

A small transformer over the drawing's primitives (every line, arc, polyline segment, hatch edge, block reference, text
and dimension, in paper and model space) that gives each primitive a label and a probability: `wall_face`, `wall_hatch`,
`door_leaf`, `door_swing`, `window`, `stair_tread`, `stair_line`, `railing`, `column`, `dimension`, `text`, `grid_axis`,
`sheet_frame`, `furniture`, `sanitary`, `other`. Inputs per primitive: endpoints relative to a local window, length,
angle, line weight, colour, linetype, the layer name as hashed character n-grams (so an unseen name still helps and a
meaningless one does not hurt), the block name the same way, and attention over its neighbours within a radius. About
10 to 35 million parameters (the FloorPlanCAD models' size): it runs on the CPU in seconds per sheet, so the reading and
the pre-flight stay CPU jobs; only training needs a pod.

The existing geometry code keeps its job downstream: face lines labelled `wall_face` pair into wall rectangles, labelled
leaves and swings become doors, labelled treads become stairs, rooms stay the faces of the wall graph. The thresholds
that only existed to tell a wall line from a notation line go away; the ones that measure (snap, thickness ranges, door
widths) stay.

Training data, all ours or CC BY 4.0 (no FloorPlanCAD, CubiCasa or ArchCAD weights or data):

1. **The synthetic generator** (`wenart/synthetic`): 4 base plans × 18 conventions, 36 failure classes, seeded fuzz;
   it draws every primitive itself, so the label per primitive is free. Tens of thousands of drawings for the cost of CPU.
2. **Swiss Dwellings** (CC BY 4.0, `wenart/datasets`): 107 buildings / 201 floors already converted to DXF in the
   Turkish drafting profile with exact truth; the labels follow from matching each primitive to the truth. The sealed
   115-building set stays sealed as the test.
3. **The 21 real projects**: pseudo-labels from the current reader where it agrees with the user's corrections and the
   self-check, the user's 100 corrections at weight 10, the strip-the-names readings as the domain test. The user's
   future corrections become labels the same way (`results/reading_corrections.jsonl` stays the source of truth).

### Part B: the sheet reader (replaces the title and geometry rules of the sheets stage as the first pass)

The vision model already on the pods (Qwen3-VL-8B, with GLM-4.6V as the second pass) reads every sheet once: the
rendered sheet with its candidate regions boxed and numbered, and it answers a strict JSON schema per region: kind (floor
plan, section, elevation, site plan, detail, legend, title block, table), storey name and elevation mark, scale, north,
"a repeat of region k", "the same drawing as region k at another scale". Code verifies each answer against the drawing
(units check, title texts, stacking against the section, area texts) and keeps the rules as the fallback when the two
disagree. This is the decision class behind real26 (title repeat, frame layer), real14 (storey split), real11 and real12
(needs review), real13 and real19 (stacking): the VLM is good at exactly this and bad at coordinates, so it never gets
coordinates to decide.

### Part C: the candidate decider (the Milestone 14 ranker, fed properly)

The Milestone 14 shape stays (code builds candidates, a learned model decides, every decision logged with `decided_by`
and its margin), but the decider is trained on the same synthetic and Swiss data as Part A, with the labeller's
per-primitive embeddings as features: gap kind, double leaf or two walls, stair or grid, origin and frame when an outer
wall is missing, wall or notation. Thousands of labelled candidates instead of 26 corrections, so the trust gates open on
measured precision. The user's corrections keep their weight 10.

### What stays rule-based

Units and scale arithmetic, wall pairing geometry, room faces, stacking arithmetic, the self-check RC1 to RC18, the
evidence records, the critique loop, every code check that every AI edit must pass, the furniture solver.

## 4. Plan, cost and gates

| phase | work | where | cost | gate to continue |
|---|---|---|---|---|
| 0 | primitive dataset builder: DXF → primitive records with features; labels from the generator, from Swiss truth, from real pseudo-labels and corrections; the evaluation harness (per-kind F1 on sealed Swiss, strip-the-names on real, fuzz, score) | CPU, here | 0 | dataset sizes and label balance reported |
| 1 | train the labeller (from scratch, our data), measure | one pod, RTX PRO 6000, about 3 to 4 h | about $10 (needs `--over-5-ok`) | sealed Swiss walls F1 above 0.75 and no kind below the rules; stripped real mean above 66.8 |
| 2 | wire it behind `WENART_READER=learned`, both readers run on every project, diff per project, CPU inference | CPU, here | 0 | regress set, score gate, fuzz gate, pre-flight: no project worse; the 8 "fix" projects re-read |
| 3 | the sheet reader on all 21 projects' sheets in one pod, verified by code | one pod, about 1 h | about $3 | sheets stage: no region decided worse; real11/12/14/26 decided right |
| 4 | the candidate decider; retire the thresholds the labeller makes idle; the rule reader stays as the fallback and the reference until the learned path wins every gate for three rounds | CPU + one retraining pod | about $10 | the same gates; then `WENART_READER=learned` becomes the default |

Total GPU: 3 to 4 pods, about $25 to $35 of the $495 left; about two weeks of builder and reviewer rounds in the current
workflow (Sonnet builds one phase, Opus reviews against CLAUDE.md, the coordinator runs the gates).

## 5. Risks and how they are measured

- **Synthetic-to-real gap.** The only published number is 0.79 → 0.62 zero-shot, recovering after fine-tuning. Our
  generator draws in the measured Turkish profile and the real pseudo-labels are in the training set, but the gate is the
  measurement, not the hope: sealed Swiss and stripped real at phase 1, every real project at phase 2.
- **Explainability.** Every primitive keeps its label probability as its confidence and `decided_by: labeller`; the
  evidence records, the self-check and the user's screenshot reviews work unchanged. Nothing changes silently.
- **Licences.** Our own weights trained on our own synthetic drawings and CC BY 4.0 data. Qwen3-VL and GLM-4.6V under
  their open licences. No FloorPlanCAD, CubiCasa, ArchCAD or SymPoint weights.
- **The old reader's 107,000 lines.** They stay as the fallback and the reference for the gates; the retirement is
  gradual and measured, never a rewrite in one step.

## 6. Decisions the user is asked for

1. Go with Parts A, B and C in this order (phase 0 starts on the CPU at once; the first pod needs `--over-5-ok`).
2. CLAUDE.md change: the rule "structure independent of vision" (`g3_structure_without_vision`) becomes "geometry only
   from the drawing; a learned model may decide what a drawn line is; a VLM may decide what a region of the sheet is;
   neither gives coordinates". The AI still never draws a wall.
3. The sealed Swiss set and the strip-the-names measure become gates of every reading round, next to the score, the
   regress set, the fuzz and the pre-flight.
